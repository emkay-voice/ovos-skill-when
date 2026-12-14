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

"""Rules for when something happens – the small everyday ones.

    "when Sofie comes home, remind her to take the dog out"
    "next time the front door opens and it's after 6 pm, turn on the hallway light"

One thing that happens, conditions joined with "and", one action, once
("next time") or every time. No "or", no brackets, no chains: if Emkay can't
read a rule back in one sentence it belongs in Emkay Blocks.

The skill knows no devices or people. A *source* (the home, the network
scanner …) understands its part of the sentence:

    ovos.when.trigger.parse   {token, lang, candidates: [text, …]}
      -> ovos.when.trigger.parse.response
         {token, source, index, trigger, describe}     the candidate it reads
    ovos.when.condition.parse {token, lang, text}
      -> ovos.when.condition.parse.response {token, source, condition, describe}
    ovos.when.watch   {rule_id, source, trigger}        start watching
    ovos.when.unwatch {rule_id, source}
    ovos.when.triggered {rule_id}                       it happened (on the change)
    ovos.when.condition.check {token, source, condition}
      -> ovos.when.condition.check.response {token, ok}

Time conditions ("after 6 pm", "in the evening", "on weekdays") are read
here with chronologia; "not" is never an operator – "the light is off" is
a state its source understands.
"""
import re
from datetime import datetime, time
from pathlib import Path

from .understand import short


def split_sentence(text, words):
    """(trigger part, action part, once) – or None when it isn't a rule.

    The action may come first ("turn on the light when the door opens") or
    last ("when the door opens then turn on the light"). Without a "then"
    the action part is left empty: the trigger candidates decide where it
    starts (see candidates())."""
    t = " ".join((text or "").lower().replace(",", " , ").split())
    once = False
    lead = None
    for phrase, is_once in [(p, True) for p in words["next_time"]] + \
                           [(p, False) for p in words["every_time"]] + \
                           [(p, False) for p in words["when"]]:
        if t.startswith(phrase + " "):
            lead, once = phrase, is_once
            break
    if lead is not None:
        rest = t[len(lead):].strip()
        for then in [","] + words["then"]:
            m = re.search(rf"(^|\s){re.escape(then)}(\s|$)", rest)
            if m and m.start() > 0:
                return rest[:m.start()].strip(" ,"), rest[m.end():].strip(" ,"), once
        return rest.strip(" ,"), "", once
    for phrase, is_once in [(p, True) for p in words["next_time"]] + \
                           [(p, False) for p in words["every_time"]] + \
                           [(p, False) for p in words["when"]]:
        m = re.search(rf"\s{re.escape(phrase)}\s", t)
        if m:
            return t[m.end():].strip(" ,"), t[:m.start()].strip(" ,"), is_once
    return None


def candidates(when_part, action_part, and_words):
    """The ways the sentence can be split: [(trigger, [conditions], action)].

    With a known action, the when-part is split on "and": the first piece is
    what happens, the rest are conditions. Without one ("when Sofie comes
    home remind her …"), every split point is a candidate, shortest trigger
    first – the source that reads one decides."""
    pieces = _split_and(when_part, and_words)
    if action_part:
        return [(pieces[0], pieces[1:], action_part)]
    out = []
    words = when_part.split()
    for i in range(2, len(words)):
        head, tail = " ".join(words[:i]), " ".join(words[i:])
        parts = _split_and(head, and_words)
        out.append((parts[0], parts[1:], tail))
    return out


def _split_and(text, and_words):
    pattern = r"\s(?:" + "|".join(re.escape(a) for a in and_words) + r")\s"
    return [p.strip() for p in re.split(pattern, f" {text} ".strip()) if p.strip()]


# -- time conditions ------------------------------------------------------------

def _voc(lang, name):
    """A chronologia vocabulary list, so 'after' and 'before' are its words."""
    try:
        import chronologia
        p = Path(chronologia.__file__).parent / "locale" / short(lang) / f"{name}.voc"
        return [w.strip().lower() for w in p.read_text(encoding="utf-8").splitlines()
                if w.strip() and not w.startswith("#")]
    except Exception:
        return []


def _clock(text, lang, now):
    from ovos_date_parser import extract_datetime
    found = extract_datetime(text, short(lang), now.replace(hour=0, minute=0))
    return found[0].time() if found and found[0] else None


def time_condition(text, lang, now):
    """{"kind": "time", "days": [0..6]?, "from": "HH:MM"?, "to": "HH:MM"?} or None.

    "after 6 pm", "before 10", "between 7 and 9", "in the evening",
    "on weekdays" – what chronologia and ovos-date-parser read."""
    t = " ".join((text or "").lower().split())
    if not t:
        return None
    from chronologia import extract_recurrence, extract_timespan
    try:
        rec = extract_recurrence(t, short(lang), now)
    except Exception:
        rec = None
    if rec and "BYDAY=" in rec[0].to_string() and "BYHOUR" not in rec[0].to_string() and not rec[1].strip():
        order = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
        days = re.search(r"BYDAY=([A-Z,0-9+-]+)", rec[0].to_string()).group(1).split(",")
        return {"kind": "time", "days": sorted(order.index(d[-2:]) for d in days)}
    for word in sorted(_voc(lang, "marker_after"), key=len, reverse=True):
        if t.startswith(word + " "):
            at = _clock(t[len(word):], lang, now)
            if at:
                return {"kind": "time", "from": at.strftime("%H:%M")}
    for word in sorted(_voc(lang, "marker_before"), key=len, reverse=True):
        if t.startswith(word + " "):
            at = _clock(t[len(word):], lang, now)
            if at:
                return {"kind": "time", "to": at.strftime("%H:%M")}
    try:
        span = extract_timespan(t, short(lang), now)
    except Exception:
        span = None
    if span and span[0] is not None and hasattr(span[0], "start_datetime"):
        start, end = span[0].start_datetime, span[0].end_datetime
        if end - start <= (datetime(2000, 1, 2) - datetime(2000, 1, 1)):
            to = "24:00" if end.time() == time(0, 0) else end.strftime("%H:%M")
            if end.minute == 1:      # chronologia's minute-wide end ("until 9" -> 9:01)
                to = end.replace(minute=0).strftime("%H:%M")
            return {"kind": "time", "from": start.strftime("%H:%M"), "to": to}
    return None


def time_holds(cond, now):
    if "days" in cond and now.weekday() not in cond["days"]:
        return False
    clock = now.strftime("%H:%M")
    start, end = cond.get("from", "00:00"), cond.get("to", "24:00")
    if start <= end:
        return start <= clock < end
    return clock >= start or clock < end      # over midnight ("at night")


# -- what the skill does itself: reminding and saying --------------------------------

def _norm(text):
    return " ".join((text or "").lower().replace(",", " ").split()).strip(" .!?")


def _template(line):
    parts = []
    for w in line.lower().split():
        if w == "{who}":
            parts.append(r"(?P<who>\S+(?:\s\S+)?)")      # a name of one or two words
        elif w == "{what}":
            parts.append(r"(?P<what>.+)")
        else:
            parts.append(re.escape(w))
    return re.compile("^" + r"\s+".join(parts) + "$")


def own_action(text, words):
    """The plain actions the skill does itself, so a rule needs no other skill:

        "say it", "tell me"                          -> {"say": True}
        "remind her to take the dog out"             -> {"remind": "take the dog out", "who": "her", "style": "remind_to"}
        "remind me of the bins"                      -> {"remind": "the bins", "who": None, "style": "remind_of"}
        "tell Sofie that dinner is ready"            -> {"remind": "dinner is ready", "who": "sofie", "style": "tell_that"}

    None when it is something for another skill."""
    t = _norm(text)
    if t in {_norm(w) for w in words.get("say_it", [])}:
        return {"say": True}
    me = {_norm(w) for w in words.get("me", [])}
    for style in ("remind_to", "remind_of", "tell_that"):
        for line in sorted(words.get(style, []), key=len, reverse=True):
            m = _template(line).match(t)
            if m:
                who = (m.groupdict().get("who") or "").strip() or None
                if who in me:
                    who = None
                return {"remind": m.group("what").strip(), "who": who, "style": style}
    return None


def own_line(action, data, words):
    """(say key, values) for an own action when the rule fires. `data` is what
    the source sent with ovos.when.triggered: a person's "name", a ready "say"."""
    if action.get("say"):
        return ("said", {"text": data.get("say") or ""})
    who = action.get("who")
    if who and who in {_norm(w) for w in words.get("pronouns", [])}:
        who = None
        name = data.get("name")
    else:
        name = who
    if name:
        name = name[:1].upper() + name[1:]
    style = action["style"]
    key = {"remind_to": "remind_to", "remind_of": "remind_of", "tell_that": "tell_that"}[style]
    return (key + ("_named" if name else ""), {"name": name or "", "what": action["remind"]})


# -- "the evening before …" ---------------------------------------------------------------

def before_options(text, words):
    """Rules whose trigger is the time before something ("the evening before
    the bins are collected"), which have no "when" word to start them:

        "the evening before the bins are collected then tell me"
        "tell me the evening before the bins are collected"

    -> [(trigger, [conditions], action)], the trigger kept whole for its source."""
    t = " ".join((text or "").lower().replace(",", " , ").split())
    tokens = t.split()
    at = None
    for phrase in sorted((w.lower() for w in words.get("before", [])), key=len, reverse=True):
        m = re.search(rf"\s{re.escape(phrase)}\s", f" {t} ")
        if m:
            at = len(t[:m.start()].split())       # the token where "before" starts
            break
    if not at:
        return []
    for then in [","] + words["then"]:
        m = re.search(rf"\s{re.escape(then)}\s", f" {t} ")
        if m and m.start() > 0 and m.start() - 1 > len(" ".join(tokens[:at])):
            when_part = t[:m.start() - 1].strip(" ,")
            action = t[m.end() - 1:].strip(" ,")
            pieces = _split_and(when_part, words["and"])
            return [(pieces[0], pieces[1:], action)] if action else []
    # action first: the offset is a few words before "before"
    return [(" ".join(tokens[j:]).strip(" ,"), [], " ".join(tokens[:j]).strip(" ,"))
            for j in range(max(1, at - 4), at)]
