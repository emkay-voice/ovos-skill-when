"""Shared fixtures. The package is installed (pip install -e .), so it is
imported as ovos_skill_when."""
import itertools
import json
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

_TMP = tempfile.mkdtemp(prefix="when-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")
# local times (the sun's) as in Denmark, wherever the tests run
os.environ["TZ"] = "Europe/Copenhagen"
time.tzset()

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]
#: Monday 14 December 2026, 19:40
NOW = datetime(2026, 12, 14, 19, 40)
_ids = itertools.count(1)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@pytest.fixture
def skill():
    from ovos_utils.fakebus import FakeBus
    from ovos_skill_when import WhenSkill
    WhenSkill.__del__ = lambda self: None
    WhenSkill.lang = property(lambda self: getattr(self, "_test_lang", "en-US"),
                              lambda self, value: setattr(self, "_test_lang", value))
    bus = FakeBus()
    bus.sent = []
    original_emit = bus.emit

    def emit(message):
        bus.sent.append(message)
        return original_emit(message)
    bus.emit = emit
    s = WhenSkill(bus=bus, skill_id=f"ovos-skill-when.test{next(_ids)}")
    s.now = NOW
    s._clock = lambda: s.now
    s.plans.clock = s._clock
    s.plans.clear()
    s.said = []
    s.speak = lambda text, *a, **k: s.said.append(text)
    s.timers = {}
    # OVOS stands where the tests do; kept as the clock on the wall shows it
    from dateutil.tz import gettz
    import ovos_skill_when
    ovos_skill_when.get_config_tz = lambda: gettz(os.environ["TZ"])
    s.instants = {}

    def schedule(handler, when, data=None, name=None, **k):
        s.instants[name] = when
        s.timers[name] = (when.astimezone(gettz(os.environ["TZ"])).replace(tzinfo=None) if when.tzinfo else when, handler, data)
    s.schedule_event = schedule
    s.cancel_scheduled_event = lambda name: s.timers.pop(name, None)
    s.shown = []
    import ovos_skill_when.screen as screen
    screen._show = lambda skill, svg, title: skill.shown.append(title)
    yield s
    s.shutdown()


def sent(skill, msg_type):
    return [m for m in skill.bus.sent if m.msg_type == msg_type]


def answer_probe(skill, intent=None):
    """Play ovos-core: answer the last 'who takes this?' question."""
    from ovos_bus_client.message import Message
    probe = sent(skill, "intent.service.intent.get")[-1]
    skill.bus.emit(probe.reply("intent.service.intent.reply", {"intent": intent, "utterance": probe.data["utterance"]}))
    return probe


def fire(skill, name):
    """Run what was scheduled under `name`, as the event scheduler would."""
    from ovos_bus_client.message import Message
    when, handler, data = skill.timers.pop(name)
    if name.startswith("run-"):     # timeouts are real time; only runs move the test's clock
        skill.now = when
    handler(Message("scheduled", data or {}))
    return when
