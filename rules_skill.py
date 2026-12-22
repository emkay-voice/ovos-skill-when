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

"""The skill's half of rules: making one from what was said, watching it
through its source, and doing it when it happens and the conditions hold.
See rules.py for the bus contract the sources answer."""
import uuid
from datetime import datetime, timedelta

from ovos_bus_client.message import Message
from ovos_workshop.decorators import intent_handler

from . import sun
from .rules import (before_options, candidates, own_action, own_line, split_sentence,
                    time_condition, time_holds)

BUS = "ovos.when."
#: how long sources have to say they read a trigger or a condition, or answer a check
SOURCE_WAIT = 1.5
#: more conditions than this is a job for Emkay Blocks
MAX_CONDITIONS = 3


class RulesMixin:

    def _init_rules(self):
        self._rule_jobs = {}     # token -> a rule being made
        self._checks = {}        # token -> a rule waiting for its conditions
        self._describing = {}    # token -> "what can you wait for?" collecting examples
        for msg_type, handler in (("trigger.parse.response", self.handle_trigger_parsed),
                                  ("condition.parse.response", self.handle_condition_parsed),
                                  ("triggered", self.handle_triggered),
                                  ("condition.check.response", self.handle_condition_checked),
                                  ("source.ready", self.handle_source_ready),
                                  ("sources.describe.response", self.handle_sources_described)):
            self.add_event(BUS + msg_type, handler)

    def _words(self, lang):
        return self._texts(lang)["words"]

    # -- making a rule ------------------------------------------------------------

    @intent_handler("rule.intent")
    def handle_rule(self, message):
        utterance = message.data.get("utterance", "")
        lang = message.data.get("lang") or self.lang
        words = self._words(lang)
        split = split_sentence(utterance, words)
        if split is None:
            # "the evening before the bins are collected, tell me"
            options, once, when_part = before_options(utterance, words), False, utterance
            # "half an hour after sunset turn on the light"
            options += [(t, [], a) for t, a in sun.split(utterance, words["sun"], words["then"])]
            if not options:
                return self._handover(utterance, message, lang, intent="rule.intent")
        else:
            when_part, action_part, once = split
            options = candidates(when_part, action_part, words["and"])
        if any(f" {w} " in f" {when_part.lower()} " for w in words["or"]):
            return self._say("too_much", lang)
        if not options:
            return self._say("no_what", lang)
        if any(len(conds) > MAX_CONDITIONS for _, conds, _ in options):
            return self._say("too_much", lang)
        token = uuid.uuid4().hex[:10]
        self._rule_jobs[token] = {"message": message, "lang": lang, "once": once, "options": options,
                                  "said": utterance, "answers": [], "stage": "trigger"}
        self.bus.emit(Message(BUS + "trigger.parse",
                              {"token": token, "lang": lang, "candidates": [o[0] for o in options]},
                              self._context(message, ovos_when=token)))
        self._sun_answers(self._rule_jobs[token])
        self._later(SOURCE_WAIT, self._triggers_heard, {"token": token}, f"trigger-{token}")

    def handle_trigger_parsed(self, message):
        job = self._rule_jobs.get(message.data.get("token"))
        if job and job["stage"] == "trigger" and message.data.get("trigger") is not None:
            job["answers"].append(dict(message.data))

    def _triggers_heard(self, message):
        token = message.data.get("token")
        job = self._rule_jobs.get(token)
        if not job or job["stage"] != "trigger":
            return
        lang = job["lang"]
        usable = [a for a in job["answers"] if 0 <= int(a.get("index", 0)) < len(job["options"])
                  and job["options"][int(a.get("index", 0))][2]]
        if not usable:
            self._rule_jobs.pop(token, None)
            if job.get("sun_without_place"):
                return self._say("no_place", lang)
            first = job["options"][0][0] if job["options"] else job["said"]
            self._say("no_source", lang, trigger=first)
            # … and what it can keep an eye on instead
            return self._describe(lang, "also_examples", job["message"])
        # the longest trigger a source read wins ("Sofie comes home", not "Sofie comes")
        best = max(usable, key=lambda a: len(job["options"][int(a.get("index", 0))][0]))
        trigger_text, conditions, action = job["options"][int(best.get("index", 0))]
        job["trigger"] = {"source": best["source"], "trigger": best["trigger"],
                          "describe": best.get("describe") or trigger_text}
        job["action"] = action
        job["conditions"] = []
        job["pending_conditions"] = {}
        now = self._now()
        for text in conditions:
            cond = time_condition(text, lang, now)
            if cond is None:
                cond = self._sun_condition(text, lang)
                if cond == "no_place":
                    self._rule_jobs.pop(token, None)
                    return self._say("no_place", lang)
            if cond is not None:
                cond["describe"] = text
                job["conditions"].append(cond)
            else:
                job["pending_conditions"][text] = None
        if not job["pending_conditions"]:
            return self._rule_command(token)
        job["stage"] = "conditions"
        for text in job["pending_conditions"]:
            self.bus.emit(Message(BUS + "condition.parse", {"token": token, "lang": lang, "text": text},
                                  self._context(job["message"], ovos_when=token)))
        self._later(SOURCE_WAIT, self._conditions_heard, {"token": token}, f"conditions-{token}")

    def handle_condition_parsed(self, message):
        job = self._rule_jobs.get(message.data.get("token"))
        text = message.data.get("text")
        if job and job["stage"] == "conditions" and text in job["pending_conditions"] \
                and message.data.get("condition") is not None and job["pending_conditions"][text] is None:
            job["pending_conditions"][text] = {"kind": "source", "source": message.data.get("source"),
                                               "condition": message.data["condition"],
                                               "describe": message.data.get("describe") or text}

    def _conditions_heard(self, message):
        token = message.data.get("token")
        job = self._rule_jobs.get(token)
        if not job or job["stage"] != "conditions":
            return
        missing = [t for t, c in job["pending_conditions"].items() if c is None]
        if missing:
            self._rule_jobs.pop(token, None)
            return self._say("no_condition", job["lang"], condition=missing[0])
        job["conditions"] += list(job["pending_conditions"].values())
        self._rule_command(token)

    def _rule_command(self, token):
        """The action goes the same way as a plan's command: matched now,
        prepared by its skill, then kept."""
        job = self._rule_jobs.pop(token)
        plan = {"said": job["said"], "command": job["action"], "lang": job["lang"], "kind": "rule",
                "trigger": job["trigger"], "conditions": job["conditions"], "once": job["once"]}
        own = own_action(job["action"], self._words(job["lang"]))
        if own is not None:
            # reminding and saying: done by this skill itself, no other skill to ask
            plan["own"] = own
            self._pending[token] = {"plan": plan, "message": job["message"], "reply": None, "stage": "own"}
            return self._finish(token)
        self._probe(plan, job["message"], reply=None)

    # -- watching and doing ---------------------------------------------------------

    def _watch(self, rule):
        if rule["trigger"]["source"] == sun.SOURCE:
            return self._sun_watch(rule)
        self.bus.emit(Message(BUS + "watch", {"rule_id": rule["id"], "source": rule["trigger"]["source"],
                                              "trigger": rule["trigger"]["trigger"]}))

    def _unwatch(self, rule):
        if rule["trigger"]["source"] == sun.SOURCE:
            return self.cancel_scheduled_event(f"sun-{rule['id']}")
        self.bus.emit(Message(BUS + "unwatch", {"rule_id": rule["id"], "source": rule["trigger"]["source"]}))

    def handle_source_ready(self, message):
        """A source (re)started: tell it again what to watch."""
        source = message.data.get("source")
        for rule in self.plans.rules():
            if rule["trigger"]["source"] == source:
                self._watch(rule)

    def handle_triggered(self, message):
        rule = self.plans.get(message.data.get("rule_id"))
        if rule is None or rule["kind"] != "rule":
            return
        now = self._now()
        if not all(time_holds(c, now) for c in rule["conditions"] if c["kind"] == "time"):
            return
        place = self._place()
        if any(c["kind"] == "sun" and (place is None or sun.is_dark(now, *place) != c["dark"])
               for c in rule["conditions"]):
            return
        happened = dict(message.data)
        asks = [c for c in rule["conditions"] if c["kind"] == "source"]
        if not asks:
            return self._rule_fires(rule, happened)
        token = uuid.uuid4().hex[:10]
        self._checks[token] = {"rule_id": rule["id"], "left": len(asks), "ok": True, "happened": happened}
        for c in asks:
            self.bus.emit(Message(BUS + "condition.check",
                                  {"token": token, "source": c["source"], "condition": c["condition"]}))
        self._later(SOURCE_WAIT, self._checks_timeout, {"token": token}, f"check-{token}")

    def handle_condition_checked(self, message):
        token = message.data.get("token")
        check = self._checks.get(token)
        if not check:
            return
        check["ok"] = check["ok"] and bool(message.data.get("ok"))
        check["left"] -= 1
        if check["left"] <= 0:
            self._checks.pop(token)
            self.cancel_scheduled_event(f"check-{token}")
            rule = self.plans.get(check["rule_id"])
            if check["ok"] and rule:
                self._rule_fires(rule, check.get("happened") or {})

    def _checks_timeout(self, message):
        # a condition nobody answered for does not hold
        self._checks.pop(message.data.get("token"), None)

    def _rule_fires(self, rule, happened=None):
        happened = happened or {}
        if rule.get("own"):
            lang = rule.get("lang") or self.lang
            key, values = own_line(rule["own"], happened, self._words(lang))
            text = self._line(key, lang, **values).strip()
            if text:
                self._tell(rule, text)
            self.bus.emit(Message(BUS + "done", {"plan": self._row(rule)}))
        else:
            self._do(rule)
        if rule.get("once"):
            self._unwatch(rule)
            self.plans.remove(rule["id"])
        else:
            from .plans import iso
            self.plans.update(rule["id"], last=iso(self._now()))
        self._changed(show=False)

    def _rule_text(self, rule, lang=None):
        """'every time Sofie comes home and it's after 6 pm'"""
        parts = [rule["trigger"]["describe"]] + [c.get("describe", "") for c in rule.get("conditions", [])]
        text = f" {self._line('and', lang)} ".join(p for p in parts if p)
        return self._line("rule_once" if rule.get("once") else "rule_every", lang, trigger=text)

    # -- the sun: a source in the skill itself (sun.py) --------------------------------

    def _place(self):
        """(latitude, longitude) of this device, or None when it isn't set."""
        loc = getattr(self, "location", None) or {}
        coord = loc.get("coordinate") or {}
        lat, lon = coord.get("latitude"), coord.get("longitude")
        if lat is None or lon is None:
            return None
        if sun.is_default_place(float(lat), float(lon), datetime.now().astimezone().utcoffset()):
            return None
        return float(lat), float(lon)

    def _duration(self, text, lang):
        """Seconds for "half an hour" – only when that's all the text is."""
        from ovos_date_parser import extract_duration
        try:
            d, rest = extract_duration(text, lang=lang)
        except Exception:
            return None
        return d.total_seconds() if d and not (rest or "").strip() else None

    def _sun_said(self, utterance, lang):
        words = self._words(lang)
        return any(sun.read_trigger(t, words.get("sun", {}), lambda d: self._duration(d, lang))
                   for t, _ in sun.split(utterance, words.get("sun", {}), words["then"]))

    def _sun_answers(self, job):
        """The sun answers trigger.parse like any source – just without the bus."""
        words = self._words(job["lang"]).get("sun", {})
        for i, (text, _, _) in enumerate(job["options"]):
            got = sun.read_trigger(text, words, lambda d: self._duration(d, job["lang"]))
            if got is None:
                continue
            if self._place() is None:
                job["sun_without_place"] = True
                continue
            job["answers"].append({"source": sun.SOURCE, "index": i, "trigger": got, "describe": text})

    def _sun_condition(self, text, lang):
        got = sun.read_condition(text, self._words(lang).get("sun", {}))
        if got is None:
            return None
        if self._place() is None:
            return "no_place"
        return {"kind": "sun", **got}

    def _sun_watch(self, rule, after=None):
        name = f"sun-{rule['id']}"
        self.cancel_scheduled_event(name)
        place = self._place()
        if place is None:
            return
        trig = rule["trigger"]["trigger"]
        when = sun.next_time(trig["event"], int(trig.get("offset", 0)), after or self._now(), *place)
        if when is not None:
            self.schedule_event(self._sun_due, self._instant(when), data={"rule_id": rule["id"], "at": when.isoformat()}, name=name)

    def _sun_due(self, message):
        rule_id = message.data.get("rule_id")
        self.handle_triggered(Message(BUS + "triggered", {"rule_id": rule_id}))
        rule = self.plans.get(rule_id)
        if rule is not None:
            at = datetime.fromisoformat(message.data["at"]) if message.data.get("at") else self._now()
            self._sun_watch(rule, after=max(at, self._now()) + timedelta(minutes=1))

    # -- "what can you wait for?": the sources introduce themselves ---------------------

    @intent_handler("sources.intent")
    def handle_sources(self, message):
        self._describe(message.data.get("lang") or self.lang, "examples", message)

    def _describe(self, lang, key, message=None):
        """Ask every source for a few examples in `lang`; say one of each."""
        token = uuid.uuid4().hex[:10]
        own = self._words(lang).get("sun", {}).get("examples", []) if self._place() is not None else []
        self._describing[token] = {"lang": lang, "key": key, "sources": [], "own": own}
        msg = Message(BUS + "sources.describe", {"token": token, "lang": lang})
        self.bus.emit(msg if message is None else Message(msg.msg_type, msg.data, self._context(message)))
        self._later(SOURCE_WAIT, self._described, {"token": token}, f"describe-{token}")

    def handle_sources_described(self, message):
        job = self._describing.get(message.data.get("token"))
        if job is not None and message.data.get("examples"):
            job["sources"].append({"source": message.data.get("source"), "name": message.data.get("name"),
                                   "examples": list(message.data["examples"])})

    def _described(self, message):
        job = self._describing.pop(message.data.get("token"), None)
        if job is None:
            return
        examples = [s["examples"][0] for s in sorted(job["sources"], key=lambda s: str(s["source"]))]
        examples += job["own"][:1]
        if not examples:
            if job["key"] == "examples":
                self._say("only_time", job["lang"])
            return
        self._say(job["key"], job["lang"], list=self._join(examples, job["lang"]))
