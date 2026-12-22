# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""When – say it now, have it done later.

"Turn on the heat in the car in an hour", "tell me the weather every weekday
at 7", "play the radio on Saturday at 9": anything the assistant can do when
you ask, it can do at a time you choose, once or again and again. For the
user there is no difference between a lamp, a speaker and the weather.

How:

1. chronologia (a repeat) or ovos-date-parser (one time) splits the sentence
   into *when* and the rest – the command.
2. The command is matched now (`intent.service.intent.get`), so "I can't do
   that" comes now, not at 7. Something that owns time itself (alarms,
   timers, reminders) simply gets the whole sentence instead.
3. The matched skill may prepare it (`ovos.when.prepare`): ovos-skill-home
   finds the lamp now and gives back a ready `ovos.home.set`. A skill that
   doesn't answer is kept as matched.
4. At the time the kept intent message is sent, and the same skill answers
   as if it had just been asked. An answer from the pipeline (common query,
   persona) has no intent to keep: the sentence is asked again.

"What have you planned?", "cancel the heat in the car", "skip it tomorrow"
and "move it to half past 8" change what's planned; the screen and the
control panel show it. Made for Emkay, works on any OpenVoiceOS.

No threads of its own and nothing that waits for the bus: Emkay runs in a
browser (Pyodide), where neither works. Times are kept with the event
scheduler (`schedule_event`), which Emkay drives on its event loop.
"""
import random
import re
import uuid
from datetime import datetime, timedelta, timezone

from ovos_bus_client.message import Message
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_utils.time import get_config_tz, now_local
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills.converse import ConversationalSkill

from . import screen, sun
from .plans import GRACE, Plans, iso, next_run, parse, due_since
from .rules_skill import RulesMixin
from .understand import understand, short

BUS = "ovos.when."
DEFAULTS = {
    "show": True,          # the plans and a note when one ran, on the screen
    "say_before": False,   # "As planned: …" before a plan is done
    # skills that keep time themselves get the whole sentence instead
    "time_owners": ["ovos-skill-alerts.openvoiceos", "skill-ovos-timer.openvoiceos",
                    "ovos-skill-timer.openvoiceos", "ovos-skill-alarm.openvoiceos"],
}
#: pipelines whose match is a skill's own intent – that message is kept;
#: anything else (common query, persona …) is asked again at the time
INTENT_PIPELINES = ("padatious", "padacioso", "adapt", "m2v", "ocp", "model2vec", "regex", "keyword")
#: stages left out when we ask "who takes this?"
NOT_PROBED = ["converse", "stop", "fallback"]
#: how long a skill has to prepare its command, and the core to answer
PREPARE_WAIT = 1.5
#: … and how long when it says it is asking the user first ({"wait": true})
PREPARE_ASKING = 30
PROBE_WAIT = 8
#: "yes" to "cancel all plans?" is heard this long after the question
CONFIRM_WINDOW = 30
WORD = re.compile(r"\w+", re.UNICODE)


def words(text):
    return {w for w in WORD.findall((text or "").lower()) if len(w) > 1}


class WhenSkill(RulesMixin, ConversationalSkill):

    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    # -- start ------------------------------------------------------------------

    def initialize(self):
        sun.zone = lambda: get_config_tz()
        self.plans = Plans(self.file_system.path, clock=self._now)
        self._pending = {}      # token -> a plan being made (probe / prepare)
        self._confirm = None    # {"until": datetime} while "cancel all?" waits
        self._last_id = None    # the plan "it" means
        for msg_type, handler in (("add", self.handle_add),
                                  ("list", self.handle_list),
                                  ("plans", self.handle_panel_plans),
                                  ("cancel", self.handle_bus_cancel),
                                  ("skip", self.handle_bus_skip),
                                  ("prepare.response", self.handle_prepared)):
            self.add_event(BUS + msg_type, handler)
        self.add_event("intent.service.intent.reply", self.handle_probe_reply)
        self._catch_up()
        self._init_rules()

    def _now(self):
        """The time where OVOS is (its location), as a clock on the wall shows it. The machine's own clock may be
        another one: a container is on UTC, and "in an hour" would then be at once."""
        if hasattr(self, "_clock"):
            return self._clock()
        return now_local().replace(second=0, microsecond=0, tzinfo=None)

    @staticmethod
    def _instant(when):
        """A time on that clock as a point in time, for the scheduler."""
        return when if when.tzinfo else when.replace(tzinfo=get_config_tz())

    def _setting(self, key):
        return self.settings.get(key, DEFAULTS[key])

    # -- texts ------------------------------------------------------------------

    def _texts(self, lang=None):
        return self.resources.load_json_file("when.json") if lang is None else \
            self.load_lang(lang=lang).load_json_file("when.json")

    def _line(self, key, lang=None, **values):
        text = self._texts(lang)["say"][key]
        if isinstance(text, list):
            text = random.choice(text)
        return text.format(**values)

    def _say(self, key, lang=None, **values):
        self.speak(self._line(key, lang, **values))

    def _join(self, items, lang=None):
        items = [i for i in items if i]
        if len(items) < 2:
            return "".join(items)
        return ", ".join(items[:-1]) + f" {self._line('and', lang)} " + items[-1]

    # -- saying when ------------------------------------------------------------

    def _when_text(self, plan, at=None, lang=None, speech=True):
        """'tomorrow at half past six', 'every weekday at 7' – for speech or the screen."""
        from ovos_date_parser import nice_date, nice_time, nice_weekday
        code = short(lang or plan.get("lang") or self.lang)
        now = self._now()
        if plan["kind"] == "repeat" and at is None:
            at = next_run(plan, now) or now
            clock = nice_time(at, code, speech=speech, use_24hour=True) if speech else at.strftime("%H:%M")
            days = re.search(r"BYDAY=([A-Z,0-9+-]+)", plan["rrule"])
            names = days.group(1).split(",") if days else []
            plain = [n[-2:] for n in names]
            if "FREQ=DAILY" in plan["rrule"] or set(plain) == {"MO", "TU", "WE", "TH", "FR", "SA", "SU"}:
                return self._line("every_day", lang, time=clock)
            if set(plain) == {"MO", "TU", "WE", "TH", "FR"}:
                return self._line("every_weekday", lang, time=clock)
            if set(plain) == {"SA", "SU"}:
                return self._line("every_weekend", lang, time=clock)
            if plain and "FREQ=WEEKLY" in plan["rrule"]:
                order = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
                monday = now - timedelta(days=now.weekday())
                day_names = [nice_weekday(monday + timedelta(days=order.index(d)), code).lower()
                             for d in order if d in plain]
                return self._line("every_days", lang, days=self._join(day_names, lang), time=clock)
            return self._line("repeating", lang, time=clock)
        at = at or (parse(plan["at"]) if plan["kind"] == "once" else next_run(plan, now))
        clock = nice_time(at, code, speech=speech, use_24hour=True) if speech else at.strftime("%H:%M")
        if at.date() == now.date():
            return self._line("today_at", lang, time=clock)
        day = nice_date(at, code, now=now)
        if (at.date() - now.date()).days < 7:
            day = day if (at.date() - now.date()).days == 1 else nice_weekday(at, code).lower()
        return self._line("day_at", lang, day=day, time=clock)

    def _forget(self, plan):
        """Stop a plan or rule from running, and drop it."""
        self.cancel_scheduled_event(f"run-{plan['id']}")
        if plan["kind"] == "rule":
            self._unwatch(plan)
        self.plans.remove(plan["id"])

    def _what(self, plan):
        return plan.get("describe") or plan.get("command") or plan.get("said", "")

    # -- making a plan ----------------------------------------------------------

    @intent_handler("plan.intent")
    def handle_plan(self, message):
        utterance = message.data.get("utterance", "")
        lang = message.data.get("lang") or self.lang
        if self._sun_said(utterance, lang):
            # "turn on the light an hour before sunrise" is a rule, not a plan in an hour
            return self.handle_rule(message)
        self._make(utterance, message, reply=None)

    def handle_add(self, message):
        """ovos.when.add {utterance} – from the control panel or another skill.
        Answered when the plan is made: {ok, plan} or {ok: false, error, text}."""
        text = (message.data.get("utterance") or "").strip()
        if not text:
            self.bus.emit(message.response({"ok": False, "error": "empty"}))
            return
        self._make(text, message, reply=message)

    def _make(self, utterance, message, reply):
        lang = message.data.get("lang") or self.lang
        now = self._now()
        found = understand(utterance, lang, now)
        if found is None:
            # not a time after all – give the sentence to whoever else takes it
            return self._fail(reply, "no_when", lang, handover=(utterance, message))
        if not found["command"]:
            return self._fail(reply, "no_what", lang)
        if found["kind"] == "no_time":
            return self._fail(reply, "need_time", lang)
        plan = {"said": utterance, "command": found["command"], "lang": lang, "kind": found["kind"]}
        if found["kind"] == "once":
            plan["at"] = iso(found["at"])
        else:
            plan["rrule"] = found["rrule"]
        self._probe(plan, message, reply)

    def _probe(self, plan, message, reply):
        """Ask the core who takes the command; the answer comes to
        handle_probe_reply."""
        token = uuid.uuid4().hex[:10]
        self._pending[token] = {"plan": plan, "message": message, "reply": reply, "stage": "probe"}
        context = self._context(message, ovos_when=token)
        self.bus.emit(Message("intent.service.intent.get",
                              {"utterance": plan["command"], "lang": plan["lang"], "exclude_pipeline": NOT_PROBED},
                              context))
        self._later(PROBE_WAIT, self._probe_timeout, {"token": token}, f"probe-{token}")

    def _context(self, message, intent=None, **extra):
        """The message's context, with this skill – or just one of its
        intents – left out of matching."""
        context = dict(message.context or {})
        session = dict(context.get("session") or {})
        if intent:
            key, value = "blacklisted_intents", f"{self.skill_id}:{intent}"
        else:
            key, value = "blacklisted_skills", self.skill_id
        left_out = list(session.get(key) or [])
        if value not in left_out:
            left_out.append(value)
        session[key] = left_out
        context["session"] = session
        context.update(extra)
        return context

    def handle_probe_reply(self, message):
        token = (message.context or {}).get("ovos_when")
        job = self._pending.get(token)
        if not job or job["stage"] != "probe":
            return
        self.cancel_scheduled_event(f"probe-{token}")
        match = message.data.get("intent")
        plan = job["plan"]
        if not match or match.get("skill_id") == self.skill_id:
            self._pending.pop(token, None)
            return self._fail(job["reply"], "cant", plan["lang"], command=plan["command"])
        skill_id = match.get("skill_id")
        if skill_id in self._setting("time_owners") and plan["kind"] != "rule":
            # alarms, timers and reminders keep their own time
            self._pending.pop(token, None)
            return self._handover(plan["said"], job["message"], plan["lang"])
        plan["skill_id"] = skill_id
        service = str(match.get("intent_service") or "")
        if any(p in service for p in INTENT_PIPELINES) and match.get("intent_name"):
            data = {k: v for k, v in match.items()
                    if k not in ("intent_name", "intent_service", "skill_id", "handler")}
            plan["message"] = {"type": match["intent_name"], "data": data}
        else:
            plan["replay"] = True
        job["stage"] = "prepare"
        self.bus.emit(Message(BUS + "prepare",
                              {"token": token, "skill_id": skill_id, "utterance": plan["command"],
                               "lang": plan["lang"], "kind": plan["kind"],
                               "message": plan.get("message")},
                              self._context(job["message"], ovos_when=token)))
        self._later(PREPARE_WAIT, self._prepare_timeout, {"token": token}, f"prepare-{token}")

    def handle_prepared(self, message):
        """ovos.when.prepare.response {token, message?, describe?, refuse?}"""
        token = message.data.get("token") or (message.context or {}).get("ovos_when")
        job = self._pending.get(token)
        if not job or job["stage"] != "prepare":
            return
        self.cancel_scheduled_event(f"prepare-{token}")
        if message.data.get("wait") and not any(message.data.get(k) for k in ("message", "describe", "refuse")):
            # the skill asks the user something first ("the ceiling lamp or the floor lamp?")
            self._later(PREPARE_ASKING, self._prepare_timeout, {"token": token}, f"prepare-{token}")
            return
        plan = job["plan"]
        if message.data.get("refuse"):
            self._pending.pop(token, None)
            if job["reply"] is None:
                self.speak(message.data["refuse"])
            else:
                self.bus.emit(job["reply"].response({"ok": False, "error": "refused",
                                                     "text": message.data["refuse"]}))
            return
        if message.data.get("message"):
            plan["message"] = message.data["message"]
            plan.pop("replay", None)
        if message.data.get("describe"):
            plan["describe"] = message.data["describe"]
        if message.data.get("quiet_if_empty"):
            plan["quiet_if_empty"] = True
        self._finish(token)

    def _probe_timeout(self, message):
        job = self._pending.pop(message.data.get("token"), None)
        if job and job["stage"] == "probe":
            self._fail(job["reply"], "cant", job["plan"]["lang"], command=job["plan"]["command"])

    def _prepare_timeout(self, message):
        token = message.data.get("token")
        job = self._pending.get(token)
        if job and job["stage"] == "prepare":
            self._finish(token)

    @staticmethod
    def _site(message):
        """Where it was said, when that was another device (a satellite): its own site, which stays when its
        session is long gone. None for this device itself, the "default" session."""
        session = (message.context or {}).get("session") if message is not None else None
        if not isinstance(session, dict) or session.get("session_id", "default") == "default":
            return None
        site = session.get("site_id")
        return site if site and site != "unknown" else None

    def _there(self, plan, **session):
        """The session for what is done or said at the time: the place it was asked for in, so "the light" is
        that room's, and a house with several devices knows which one to say it on."""
        # a session of its own: one without an id is taken for this device's, and loses the site
        site = {"session_id": f"when-{plan['id']}", "site_id": plan["site_id"]} if plan.get("site_id") else {}
        return {"lang": plan.get("lang") or self.lang, **site, **session}

    def _tell(self, plan, text):
        """Say something about a plan, where it was asked for."""
        self._speak_for(Message(BUS + "run", {}, {"source": self.skill_id, "session": self._there(plan)}), text)

    def _speak_for(self, message, text):
        """speak() takes its context from the message among its callers' arguments: this one."""
        self.speak(text)

    def _finish(self, token):
        job = self._pending.pop(token)
        site = self._site(job["message"])
        if site:
            job["plan"]["site_id"] = site
        plan = self.plans.add(job["plan"])
        self._last_id = plan["id"]
        self._schedule(plan)
        when = self._rule_text(plan, plan["lang"]) if plan["kind"] == "rule" else self._when_text(plan)
        if job["reply"] is not None:
            self.bus.emit(job["reply"].response({"ok": True, "plan": self._row(plan),
                                                 "text": self._line("planned", plan["lang"], when=when,
                                                                    command=self._what(plan))}))
        else:
            self._say("planned", plan["lang"], when=when, command=self._what(plan))
        self._changed(show=job["reply"] is None)

    def _fail(self, reply, key, lang, handover=None, **values):
        if handover is not None and reply is None:
            return self._handover(handover[0], handover[1], lang)
        text = self._line(key, lang, **values)
        if reply is None:
            self.speak(text)
        else:
            self.bus.emit(reply.response({"ok": False, "error": key, "text": text}))

    def _handover(self, utterance, message, lang, intent="plan.intent"):
        """Give the whole sentence to whoever else takes it – everyone but
        the intent that let it go (the skill's other intents may still want
        it: "cancel all plans" is not a plan)."""
        self.bus.emit(Message("recognizer_loop:utterance", {"utterances": [utterance], "lang": lang},
                              self._context(message, intent=intent)))

    # -- running a plan ---------------------------------------------------------

    def _later(self, seconds, handler, data, name):
        self.schedule_event(handler, datetime.now(timezone.utc) + timedelta(seconds=seconds), data=data, name=name)

    def _schedule(self, plan, now=None):
        if plan["kind"] == "rule":
            self._watch(plan)
            return None
        self.cancel_scheduled_event(f"run-{plan['id']}")
        when = next_run(plan, now or self._now())
        if when is None:
            return None
        self.schedule_event(self._run, self._instant(when), data={"id": plan["id"], "at": iso(when)}, name=f"run-{plan['id']}")
        return when

    def _run(self, message):
        plan = self.plans.get(message.data.get("id"))
        if plan is None:
            return
        self._do(plan)
        self._after_run(plan, parse(message.data.get("at") or iso(self._now())))

    def _do(self, plan):
        lang = plan.get("lang") or self.lang
        if self._setting("say_before"):
            self._tell(plan, self._line("doing", lang, command=self._what(plan)))
        context = {"source": self.skill_id, "lang": lang, "ovos_when_plan": plan["id"],
                   "ovos_when": {"plan": plan["id"], "quiet_if_empty": bool(plan.get("quiet_if_empty"))},
                   "session": self._there(plan)}
        if plan.get("message") and not plan.get("replay"):
            data = dict(plan["message"].get("data") or {})
            data.setdefault("lang", lang)
            data.setdefault("utterance", plan["command"])
            if plan.get("skill_id"):
                context["destination"] = [plan["skill_id"]]
            self.bus.emit(Message(plan["message"]["type"], data, context))
        else:
            self.bus.emit(Message("recognizer_loop:utterance",
                                  {"utterances": [plan["command"]], "lang": lang},
                                  {**context, "session": self._there(plan, blacklisted_skills=[self.skill_id])}))
        self.bus.emit(Message(BUS + "done", {"plan": self._row(plan)}))
        if self._setting("show"):
            screen.show_done(self, self._what(plan))

    def _after_run(self, plan, at):
        if plan["kind"] == "once":
            self.plans.remove(plan["id"])
        else:
            moved = plan.get("moved")
            if moved and moved["to"] == iso(at):
                plan.pop("moved")
            self.plans.update(plan["id"], last=iso(at))
            self._schedule(plan, now=at)
        self.plans.tidy(self._now())
        self._changed(show=False)

    def _catch_up(self):
        """At start: do what is only just late, tell what was missed, and
        schedule the rest."""
        now = self._now()
        missed = []
        for plan in list(self.plans.items.values()):
            since = parse(plan.get("last") or plan.get("created") or iso(now - timedelta(days=1)))
            due = due_since(plan, since, now)
            if due is not None:
                if now - due <= GRACE:
                    self._do(plan)
                else:
                    missed.append(plan)
                    self.bus.emit(Message(BUS + "failed", {"plan": self._row(plan), "error": "missed"}))
                self._after_run(plan, due)
                if plan["kind"] == "once":
                    continue
            if plan["id"] in self.plans.items:
                self._schedule(plan, now)
        for site in dict.fromkeys(p.get("site_id") for p in missed):
            there = [p for p in missed if p.get("site_id") == site]
            lang = there[0].get("lang") or self.lang
            self._tell(there[0], self._line("missed", lang, commands=self._join([self._what(p) for p in there], lang)))

    # -- hearing and seeing what's planned -------------------------------------

    @intent_handler("list.intent")
    def handle_list_intent(self, message):
        lang = message.data.get("lang") or self.lang
        upcoming = self.plans.upcoming(self._now())
        rules = self.plans.rules()
        if not upcoming and not rules:
            self._say("nothing", lang)
            return
        items = [self._line("item", lang, when=self._when_text(p, lang=lang), command=self._what(p))
                 for _, p in upcoming[:5]]
        items += [self._line("item", lang, when=self._rule_text(r, lang), command=self._what(r))
                  for r in rules[:max(0, 5 - len(items))]]
        upcoming = upcoming + [(None, r) for r in rules]
        key = "list_one" if len(upcoming) == 1 else "list_many"
        self._say(key, lang, count=len(upcoming), items=self._join(items, lang))
        if len(upcoming) > 5:
            self._say("list_more", lang, count=len(upcoming) - 5)
        self._last_id = upcoming[0][1]["id"]
        if self._setting("show"):
            screen.show_plans(self, upcoming, lang)

    def handle_list(self, message):
        """ovos.when.list -> {plans: [...]} for other skills and the house."""
        self.bus.emit(message.response({"plans": self._rows()}))

    def handle_panel_plans(self, message):
        self.bus.emit(message.response({"items": self._rows()}))

    def _rows(self):
        return [self._row(p, w) for w, p in self.plans.upcoming(self._now())] + \
            [self._row(r) for r in self.plans.rules()]

    def _row(self, plan, when=None):
        if plan["kind"] == "rule":
            return {"id": plan["id"], "title": self._what(plan), "said": plan.get("said", ""),
                    "text": self._rule_text(plan, plan.get("lang")), "next": None, "kind": "rule",
                    "skill_id": plan.get("skill_id"), "rrule": None}
        when = when or next_run(plan, self._now())
        return {"id": plan["id"], "title": self._what(plan), "said": plan.get("said", ""),
                "text": self._when_text(plan, lang=plan.get("lang"), speech=False) if when else "",
                "next": iso(when) if when else None, "kind": plan["kind"],
                "skill_id": plan.get("skill_id"), "rrule": plan.get("rrule")}

    def _changed(self, show=False):
        upcoming = self.plans.upcoming(self._now())
        self.bus.emit(Message(BUS + "changed", {"plans": self._rows()}))
        if show and self._setting("show"):
            screen.show_plans(self, upcoming + [(None, r) for r in self.plans.rules()], self.lang)

    # -- changing what's planned ------------------------------------------------

    def _find(self, said, lang):
        """The plan the user means: 'it' is the last one talked about; else the
        one whose words fit best. (plan, ambiguous)"""
        upcoming = self.plans.upcoming(self._now()) + [(None, r) for r in self.plans.rules()]
        if not upcoming:
            return None, False
        said = (said or "").strip().lower()
        pronouns = set(self._texts(lang)["words"]["it"])
        if not said or said in pronouns:
            plan = self.plans.get(self._last_id) if self._last_id else None
            if plan is None and len(upcoming) == 1:
                plan = upcoming[0][1]
            return plan, plan is None
        wanted = words(said)
        scored = sorted(((len(wanted & words(self._what(p) + " " + p.get("command", "") + " " +
                                             (p.get("trigger") or {}).get("describe", ""))), i, p)
                         for i, (w, p) in enumerate(upcoming)), key=lambda t: (-t[0], t[1]))
        if not scored or scored[0][0] == 0:
            return None, False
        if len(scored) > 1 and scored[1][0] == scored[0][0]:
            return None, True
        return scored[0][2], False

    def _which(self, lang):
        items = [self._what(p) for _, p in self.plans.upcoming(self._now())[:4]]
        self._say("which", lang, items=self._join(items, lang))

    @intent_handler("cancel.intent")
    def handle_cancel(self, message):
        lang = message.data.get("lang") or self.lang
        plan, unsure = self._find(message.data.get("plan"), lang)
        if plan is None:
            if unsure:
                return self._which(lang)
            # not ours ("cancel the timer") – let the others have it
            return self._handover(message.data.get("utterance", ""), message, lang, intent="cancel.intent")
        self._forget(plan)
        self._say("cancelled", lang, command=self._what(plan))
        self._changed(show=True)

    @intent_handler("cancel_all.intent")
    def handle_cancel_all(self, message):
        lang = message.data.get("lang") or self.lang
        count = len(self.plans.items)
        if not count:
            self._say("nothing", lang)
            return
        self._confirm = {"until": datetime.now() + timedelta(seconds=CONFIRM_WINDOW), "lang": lang}
        self.speak(self._line("confirm_all", lang, count=count), expect_response=True)

    def can_converse(self, message=None):
        """Only a yes or a no to "cancel all of them?". Anything else is for others, and the question is over."""
        if not self._confirm or message is None:
            return False
        said = (message.data.get("utterances") or [""])[0]
        lang = self._confirm["lang"]
        if datetime.now() <= self._confirm["until"] and any(self.voc_match(said, v, lang=lang) for v in ("yes", "no")):
            return True
        self._confirm = None
        return False

    def converse(self, message=None):
        if not self._confirm or datetime.now() > self._confirm["until"]:
            self._confirm = None
            return False
        utterance = (message.data.get("utterances") or [""])[0] if message else ""
        lang = self._confirm["lang"]
        if self.voc_match(utterance, "yes", lang=lang):
            self._confirm = None
            for plan in list(self.plans.items.values()):
                self._forget(plan)
            self._say("cancelled_all", lang)
            self._changed(show=True)
            return True
        if self.voc_match(utterance, "no", lang=lang):
            self._confirm = None
            self._say("kept", lang)
            return True
        self._confirm = None
        return False

    @intent_handler("skip.intent")
    def handle_skip(self, message):
        lang = message.data.get("lang") or self.lang
        plan, unsure = self._find(message.data.get("plan"), lang)
        if plan is None:
            return self._which(lang) if unsure or self.plans.items else self._say("nothing", lang)
        when = next_run(plan, self._now())
        self.plans.skip_next(plan["id"], self._now())
        if plan["id"] in self.plans.items:
            self._schedule(self.plans.get(plan["id"]))
            self._say("skipped", lang, command=self._what(plan),
                      when=self._when_text(plan, at=when, lang=lang))
        else:
            self.cancel_scheduled_event(f"run-{plan['id']}")
            self._say("cancelled", lang, command=self._what(plan))
        self._last_id = plan["id"]
        self._changed(show=True)

    @intent_handler("move.intent")
    def handle_move(self, message):
        lang = message.data.get("lang") or self.lang
        plan, unsure = self._find(message.data.get("plan"), lang)
        if plan is None:
            return self._which(lang) if unsure or self.plans.items else self._say("nothing", lang)
        found = understand(message.data.get("when") or "", lang, self._now())
        if not found or found["kind"] == "no_time":
            return self._say("no_when", lang)
        if found["kind"] == "repeat":
            self.plans.update(plan["id"], rrule=found["rrule"], kind="repeat", at=None, moved=None, skip=None)
        else:
            self.plans.move_next(plan["id"], found["at"], self._now())
        plan = self.plans.get(plan["id"])
        self._schedule(plan)
        self._last_id = plan["id"]
        at = found.get("at")
        self._say("moved", lang, command=self._what(plan), when=self._when_text(plan, at=at, lang=lang))
        self._changed(show=True)

    def handle_bus_cancel(self, message):
        plan = self.plans.get(message.data.get("id"))
        if plan:
            self._forget(plan)
            self._changed()
        self.bus.emit(message.response({"ok": bool(plan)}))

    def handle_bus_skip(self, message):
        plan = self.plans.skip_next(message.data.get("id"), self._now())
        if plan and plan["id"] in self.plans.items:
            self._schedule(plan)
        elif plan:
            self.cancel_scheduled_event(f"run-{plan['id']}")
        self._changed()
        self.bus.emit(message.response({"ok": bool(plan)}))

    def stop(self):
        return False
