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

from ovos_bus_client.message import Message
from ovos_workshop.decorators import intent_handler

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
        for msg_type, handler in (("trigger.parse.response", self.handle_trigger_parsed),
                                  ("condition.parse.response", self.handle_condition_parsed),
                                  ("triggered", self.handle_triggered),
                                  ("condition.check.response", self.handle_condition_checked),
                                  ("source.ready", self.handle_source_ready)):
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
            first = job["options"][0][0] if job["options"] else job["said"]
            return self._say("no_source", lang, trigger=first)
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
        self.bus.emit(Message(BUS + "watch", {"rule_id": rule["id"], "source": rule["trigger"]["source"],
                                              "trigger": rule["trigger"]["trigger"]}))

    def _unwatch(self, rule):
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
                self.speak(text)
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
