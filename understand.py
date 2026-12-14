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

"""Splitting a sentence into *what* and *when*.

The skill reads no dates itself: chronologia reads a repeat ("every weekday
at 7" -> an RFC 5545 rule) and ovos-date-parser reads a single time ("in an
hour", "at half past eight", "tomorrow at 7"). Both give back the rest of
the sentence – that is the command. Words they don't read belong in their
vocabulary, not here.
"""
import re
from datetime import datetime

#: what is left of a time phrase at the edges of the command, per language
#: ("kl" after "kl 6.30"); taken off before the command is matched
LEFTOVERS = {
    "da": {"kl", "klokken", "og", "så"}, "en": {"at", "and", "then", "o'clock"},
    "sv": {"kl", "klockan", "och", "så"}, "nb": {"kl", "klokka", "klokken", "og", "så"},
    "de": {"um", "uhr", "und", "dann"}, "nl": {"om", "uur", "en", "dan"},
    "fr": {"à", "heures", "heure", "et", "puis"}, "es": {"a", "las", "la", "y", "luego"},
    "it": {"alle", "alla", "e", "poi"}, "pt": {"às", "à", "e", "depois"},
    "ca": {"a", "les", "la", "i", "després"}, "gl": {"ás", "á", "e", "despois"},
    "eu": {"eta", "gero"},
}
_PUNCT = re.compile(r"[,;:!?]+")


def short(lang: str) -> str:
    return (lang or "en").split("-")[0].lower()


def clean_command(rest: str, lang: str) -> str:
    """The command, without stray words of the time phrase at its edges."""
    words = _PUNCT.sub(" ", rest or "").split()
    drop = LEFTOVERS.get(short(lang), set())
    while words and words[0].lower().strip(".") in drop:
        words.pop(0)
    while words and words[-1].lower().strip(".") in drop:
        words.pop()
    return " ".join(words).strip(" .")


def _has_clock(text: str) -> bool:
    return bool(re.search(r"\d", text))


def understand(text: str, lang: str, now: datetime):
    """What and when in `text`.

    Returns one of
      {"kind": "repeat", "rrule": "FREQ=...;BYHOUR=7", "command": "..."}
      {"kind": "once", "at": datetime, "command": "..."}
      {"kind": "no_time", "command": "..."}   a repeat without a clock
      None                                   no time in it at all
    """
    code = short(lang)
    try:
        from chronologia import extract_recurrence
        found = extract_recurrence(text, code, now)
    except Exception:  # a parser that trips must not take the skill down
        found = None
    if found:
        rule, rest = found[0], (found[1] if len(found) > 1 else "")
        rrule = rule.to_string()
        if "UNTIL=" not in rrule and "COUNT=" not in rrule:
            command = clean_command(rest, lang)
            if "BYHOUR=" not in rrule:
                return {"kind": "no_time", "command": command}
            return {"kind": "repeat", "rrule": rrule, "command": command}
    try:
        from ovos_date_parser import extract_datetime
        found = extract_datetime(text, code, now)
    except Exception:
        found = None
    if not found:
        return None
    at, rest = found[0], found[1]
    if at is None:
        return None
    at = at.replace(tzinfo=None, second=0, microsecond=0)
    command = clean_command(rest, lang)
    if at <= now:
        return None
    # a day without a clock ("tomorrow") comes back at midnight
    # ("in an hour" said at 23:00 is midnight too, so only far-off midnights)
    if (at.hour == 0 and at.minute == 0 and not _has_clock(text)
            and (at - now).total_seconds() > 2 * 3600):
        return {"kind": "no_time", "command": command}
    return {"kind": "once", "at": at, "command": command}
