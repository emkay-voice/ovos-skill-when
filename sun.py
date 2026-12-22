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

"""The sun as a source: "when the sun goes down", "half an hour before
sunrise", "… and it is dark".

Sunrise and sunset are a calculation from where the device is – no home, no
hub, no internet – so this source lives in the skill itself. The sunrise
equation (as NOAA and Wikipedia give it) is good to about a minute, which is
plenty for turning on a lamp. Times are local and naive, like the rest of the
skill's (in ``zone``).

The sun goes up and down at the official horizon (-0.833°); it gets dark and
light at civil twilight (-6°), which is also what "it is dark" means.
"""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta
from typing import Optional

SOURCE = "sun"


def zone():
    """The time zone the clock on the wall shows: the machine's, unless the skill says where OVOS is."""
    return None


#: how far below the horizon the sun's centre is, per event
HORIZON = {"sunrise": -0.833, "sunset": -0.833, "dawn": -6.0, "dusk": -6.0}
RISING = {"sunrise": True, "dawn": True, "sunset": False, "dusk": False}


#: OVOS' shipped location (Lawrence, Kansas) – what a device has that was never told where it is
DEFAULT_PLACE = (38.971669, -95.23525)


def is_default_place(lat: float, lon: float, utcoffset) -> bool:
    """OVOS' default location on a device whose clock isn't in Kansas: not set.
    (Someone in Lawrence keeps their sunsets – their clock is on Central time.)"""
    if (round(lat, 4), round(lon, 4)) != (round(DEFAULT_PLACE[0], 4), round(DEFAULT_PLACE[1], 4)):
        return False
    hours = utcoffset.total_seconds() / 3600 if utcoffset is not None else 0
    return hours not in (-6.0, -5.0)


def _sin(d):
    return math.sin(math.radians(d))


def _cos(d):
    return math.cos(math.radians(d))


def event_time(day: date, event: str, lat: float, lon: float) -> Optional[datetime]:
    """When `event` happens on `day` (local, naive) – None when the sun doesn't
    cross that line that day (midsummer night in the north, midwinter day)."""
    jd_noon = day.toordinal() + 1721424.5 + 0.5          # Julian date at 12:00 UTC
    n = round(jd_noon - 2451545.0 + 0.0008)
    j_star = n - lon / 360.0
    m = (357.5291 + 0.98560028 * j_star) % 360
    c = 1.9148 * _sin(m) + 0.02 * _sin(2 * m) + 0.0003 * _sin(3 * m)
    lam = (m + c + 180 + 102.9372) % 360
    transit = 2451545.0 + j_star + 0.0053 * _sin(m) - 0.0069 * _sin(2 * lam)
    sin_d = _sin(lam) * _sin(23.4397)
    cos_d = math.cos(math.asin(sin_d))
    cos_w = (_sin(HORIZON[event]) - _sin(lat) * sin_d) / (_cos(lat) * cos_d)
    if not -1.0 <= cos_w <= 1.0:
        return None
    w = math.degrees(math.acos(cos_w))
    jd = transit - w / 360.0 if RISING[event] else transit + w / 360.0
    return datetime.fromtimestamp((jd - 2440587.5) * 86400.0, zone()).replace(microsecond=0, tzinfo=None)


def next_time(event: str, offset: int, after: datetime, lat: float, lon: float) -> Optional[datetime]:
    """The first `event` (+ `offset` seconds) later than `after`."""
    for i in range(-1, 370):
        t = event_time(after.date() + timedelta(days=i), event, lat, lon)
        if t is not None:
            t += timedelta(seconds=offset)
            if t > after:
                return t
    return None


def is_dark(now: datetime, lat: float, lon: float) -> bool:
    """Is it dark now – between civil dusk and civil dawn?"""
    dawn = event_time(now.date(), "dawn", lat, lon)
    dusk = event_time(now.date(), "dusk", lat, lon)
    if dawn is None or dusk is None:
        # no twilight line crossed today: dark all day if the sun stays low at noon
        return _elevation_at_noon(now.date(), lat, lon) < HORIZON["dusk"]
    return now < dawn or now >= dusk


def _elevation_at_noon(day: date, lat: float, lon: float) -> float:
    jd_noon = day.toordinal() + 1721424.5 + 0.5
    n = round(jd_noon - 2451545.0 + 0.0008)
    m = (357.5291 + 0.98560028 * (n - lon / 360.0)) % 360
    c = 1.9148 * _sin(m) + 0.02 * _sin(2 * m) + 0.0003 * _sin(3 * m)
    lam = (m + c + 180 + 102.9372) % 360
    decl = math.degrees(math.asin(_sin(lam) * _sin(23.4397)))
    return 90.0 - abs(lat - decl)


# -- the words ----------------------------------------------------------------------

def _pattern(line: str) -> re.Pattern:
    parts = []
    for w in line.lower().split():
        parts.append(r"(?P<d>.+?)" if w == "{d}" else re.escape(w))
    return re.compile(r"^\s*" + r"\s+".join(parts) + r"\s*$")


def _norm(text: str) -> str:
    return " ".join((text or "").lower().replace(",", " ").split()).strip(" .!?")


def read_trigger(text: str, words: dict, duration) -> Optional[dict]:
    """{"event", "offset"} for "the sun goes down", "half an hour before sunset" …
    `words` is the sun part of when.json, `duration(text) -> seconds or None`."""
    t = _norm(text)
    pairs = sorted(((ev, line) for ev, lines in words.get("triggers", {}).items() for line in lines),
                   key=lambda p: -len(p[1].split()))
    for ev, line in pairs:
        m = _pattern(line).match(t)
        if not m:
            continue
        event, sign = ev, 0
        for prefix, s in (("before_", -1), ("after_", 1)):
            if ev.startswith(prefix):
                event, sign = ev[len(prefix):], s
        if sign == 0:
            return {"event": event, "offset": 0}
        seconds = duration(m.group("d"))
        if seconds:
            return {"event": event, "offset": sign * int(seconds)}
    return None


def read_condition(text: str, words: dict) -> Optional[dict]:
    """{"dark": True/False} for "it is dark", "it is light" …"""
    t = _norm(text)
    for kind, lines in words.get("conditions", {}).items():
        if t in (_norm(line) for line in lines):
            return {"dark": kind == "dark"}
    return None


def split(text: str, words: dict, then_words: list) -> list[tuple[str, str]]:
    """[(trigger, action)] for a rule with no "when" in it: "half an hour after
    sunset turn on the light", "turn on the light an hour before sunrise".
    Every way the sentence could split is given; the duration decides."""
    tokens = _norm(text).split()
    then = {w.lower() for w in then_words}
    lines = [line for lines in words.get("triggers", {}).values() for line in lines if "{d}" in line]
    out = []
    for i in range(1, len(tokens)):
        head, tail = " ".join(tokens[:i]), tokens[i:]
        if tail and tail[0] in then:
            tail = tail[1:]
        if tail and any(_pattern(line).match(head) for line in lines):
            out.append((head, " ".join(tail)))
        rest = " ".join(tokens[i:])
        if any(_pattern(line).match(rest) for line in lines):
            out.append((rest, " ".join(tokens[:i])))
    return out
