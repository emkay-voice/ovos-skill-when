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

"""The plans: what was said, what to do, and when – kept in one JSON file.

A plan is a plain dict, so it goes on the bus and into the control panel as
it is:

    id         short id
    said       the whole sentence, as it was said
    command    the part that is done ("turn on the heat in the car")
    lang       the language it was said in
    kind       "once", "repeat" or "rule" (when something happens)
    at         once: when (ISO, local time)
    rrule      repeat: an RFC 5545 rule with the clock in it (chronologia)
    skip       repeat: runs that are left out (ISO), "skip it tomorrow"
    moved      repeat: {"from": ISO, "to": ISO} – one run moved, "just today"
    message    what is sent at the time: {"type", "data"} – the intent that
               was matched when it was said, or what the skill prepared
    replay     True when there is no message to keep (an answer from the
               pipeline): the sentence is asked again at the time
    skill_id   who answers
    describe   what the skill said it will do, when it prepared it
    last       repeat: the last run (ISO)
    created    when it was made (ISO)
    trigger    rule: {"source", "trigger", "describe"} – what happens
    conditions rule: [{"kind": "time", …} | {"kind": "source", "source",
               "condition", "describe"}] – all must hold ("and")
    once       rule: True for "next time" – gone after it has run

Times are naive local datetimes, as the user says them.
"""
import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

#: a run this late is still done when the device comes back; later than
#: this it is told as missed instead
GRACE = timedelta(minutes=15)


def iso(dt: datetime) -> str:
    return dt.replace(second=0, microsecond=0).isoformat(timespec="minutes")


def parse(text: str) -> datetime:
    return datetime.fromisoformat(text)


def occurrences_after(rrule: str, after: datetime, count: int = 8):
    """The rule's runs after `after`, oldest first."""
    from chronologia import AstroDate, occurrences, parse_rrule
    rule = parse_rrule(rrule)
    start = AstroDate(after.year, after.month, after.day)
    out = []
    for span in occurrences(rule, start, count=count + 8):
        when = span.start_datetime if hasattr(span, "start_datetime") else span.start.to_datetime()
        when = when.replace(tzinfo=None)
        if when > after:
            out.append(when)
            if len(out) >= count:
                break
    return out


def next_run(plan: dict, after: datetime):
    """When the plan runs next, strictly after `after` – or None (a rule
    runs when something happens, not at a time)."""
    if plan["kind"] == "rule":
        return None
    if plan["kind"] == "once":
        at = parse(plan["at"])
        return at if at > after else None
    skip = set(plan.get("skip") or [])
    moved = plan.get("moved") or {}
    if moved:
        skip.add(moved["from"])
    for when in occurrences_after(plan["rrule"], after, count=len(skip) + 2):
        if iso(when) not in skip:
            regular = when
            break
    else:
        regular = None
    if moved:
        to = parse(moved["to"])
        if to > after and (regular is None or to < regular):
            return to
    return regular


def due_since(plan: dict, since: datetime, now: datetime):
    """The run that should have happened after `since` and by `now` – the
    newest one – or None."""
    if plan["kind"] == "rule":
        return None
    if plan["kind"] == "once":
        at = parse(plan["at"])
        return at if since < at <= now else None
    found = None
    cursor = since
    while True:
        nxt = next_run(plan, cursor)
        if nxt is None or nxt > now:
            return found
        found, cursor = nxt, nxt


class Plans:
    """The plans, kept in `<folder>/plans.json`."""

    def __init__(self, folder, clock=datetime.now):
        self.path = Path(folder) / "plans.json"
        self.clock = clock
        self.items = {}
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.items = {p["id"]: p for p in data.get("plans", []) if p.get("id")}
        except (OSError, ValueError):
            self.items = {}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"plans": list(self.items.values())}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.path)

    def add(self, plan: dict) -> dict:
        plan = dict(plan)
        plan.setdefault("id", uuid.uuid4().hex[:8])
        plan.setdefault("created", iso(self.clock()))
        self.items[plan["id"]] = plan
        self.save()
        return plan

    def get(self, plan_id):
        return self.items.get(plan_id)

    def remove(self, plan_id):
        plan = self.items.pop(plan_id, None)
        if plan is not None:
            self.save()
        return plan

    def clear(self):
        gone = list(self.items.values())
        self.items = {}
        self.save()
        return gone

    def update(self, plan_id, **changes):
        plan = self.items.get(plan_id)
        if plan is None:
            return None
        for key, value in changes.items():
            if value is None:
                plan.pop(key, None)
            else:
                plan[key] = value
        self.save()
        return plan

    def upcoming(self, now=None):
        """(next run, plan) for every plan that still runs, soonest first."""
        now = now or self.clock()
        out = []
        for plan in self.items.values():
            when = next_run(plan, now)
            if when is not None:
                out.append((when, plan))
        out.sort(key=lambda pair: pair[0])
        return out

    def rules(self):
        """The rules (when something happens), oldest first."""
        return sorted((p for p in self.items.values() if p["kind"] == "rule"), key=lambda p: p.get("created", ""))

    # -- changing one run -----------------------------------------------------

    def skip_next(self, plan_id, now=None):
        """Leave out the next run. A one-off plan is simply removed."""
        now = now or self.clock()
        plan = self.items.get(plan_id)
        if plan is None:
            return None
        if plan["kind"] == "once":
            return self.remove(plan_id)
        when = next_run(plan, now)
        if when is None:
            return plan
        moved = plan.get("moved")
        if moved and moved["to"] == iso(when):
            plan.pop("moved")
        else:
            plan["skip"] = sorted(set(plan.get("skip") or []) | {iso(when)})
        self.save()
        return plan

    def move_next(self, plan_id, to: datetime, now=None):
        """Move only the next run to `to` ("just today"). A one-off plan
        simply gets the new time."""
        now = now or self.clock()
        plan = self.items.get(plan_id)
        if plan is None:
            return None
        if plan["kind"] == "once":
            plan["at"] = iso(to)
        else:
            plan.pop("moved", None)
            regular = next_run(plan, now)
            if regular is None:
                return plan
            plan["moved"] = {"from": iso(regular), "to": iso(to)}
        self.save()
        return plan

    def tidy(self, now=None):
        """Forget skips and moves that are in the past."""
        now = now or self.clock()
        changed = False
        for plan in self.items.values():
            skip = [s for s in plan.get("skip") or [] if parse(s) > now - GRACE]
            if skip != (plan.get("skip") or []):
                plan["skip"] = skip
                changed = True
            moved = plan.get("moved")
            if moved and parse(moved["to"]) < now - GRACE and parse(moved["from"]) < now - GRACE:
                plan.pop("moved")
                changed = True
        if changed:
            self.save()
