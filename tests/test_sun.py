"""The sun as a source – in the skill itself, no home and no internet."""
from datetime import date, datetime

from ovos_bus_client.message import Message

from conftest import LANGS, ROOT, answer_probe, fire, load, sent
from ovos_skill_when import sun
from test_rules import LIGHT

CPH = (55.676, 12.568)
TROMSO = (69.65, 18.96)
DA = load(ROOT / "locale/da-DK/when.json")["words"]["sun"]


def minutes(t):
    return t.hour * 60 + t.minute


# -- the calculation ----------------------------------------------------------------

def test_copenhagen_midwinter_and_midsummer():
    # the almanac: 14 Dec 08:33 / 15:37, 21 Jun 04:25 / 21:57 (local time)
    assert abs(minutes(sun.event_time(date(2026, 12, 14), "sunrise", *CPH)) - minutes(datetime(1, 1, 1, 8, 33))) <= 3
    assert abs(minutes(sun.event_time(date(2026, 12, 14), "sunset", *CPH)) - minutes(datetime(1, 1, 1, 15, 37))) <= 3
    assert abs(minutes(sun.event_time(date(2026, 6, 21), "sunrise", *CPH)) - minutes(datetime(1, 1, 1, 4, 25))) <= 3
    assert abs(minutes(sun.event_time(date(2026, 6, 21), "sunset", *CPH)) - minutes(datetime(1, 1, 1, 21, 57))) <= 3


def test_where_the_sun_does_not_set():
    assert sun.event_time(date(2026, 6, 21), "sunset", *TROMSO) is None
    assert sun.event_time(date(2026, 12, 14), "sunrise", *TROMSO) is None
    assert sun.is_dark(datetime(2026, 6, 21, 0, 30), *TROMSO) is False
    nxt = sun.next_time("sunset", 0, datetime(2026, 6, 21, 12, 0), *TROMSO)
    assert nxt.month == 7                                     # the first sunset after midnight sun


def test_dark_and_light():
    assert sun.is_dark(datetime(2026, 12, 14, 22, 0), *CPH)
    assert not sun.is_dark(datetime(2026, 12, 14, 12, 0), *CPH)
    assert sun.is_dark(datetime(2026, 12, 14, 7, 0), *CPH)


# -- the words ----------------------------------------------------------------------

def test_every_language_has_the_sun():
    for lang in LANGS:
        words = load(ROOT / f"locale/{lang}/when.json")["words"]["sun"]
        assert set(words["triggers"]) == {"sunset", "sunrise", "dusk", "dawn", "before_sunset", "after_sunset",
                                          "before_sunrise", "after_sunrise"}, lang
        assert words["conditions"]["dark"] and words["conditions"]["light"] and words["examples"], lang
        assert load(ROOT / f"locale/{lang}/when.json")["say"]["no_place"], lang


def test_reading_triggers_and_conditions():
    half = {"en halv time": 1800}.get
    assert sun.read_trigger("solen går ned", DA, half) == {"event": "sunset", "offset": 0}
    assert sun.read_trigger("det bliver mørkt", DA, half) == {"event": "dusk", "offset": 0}
    assert sun.read_trigger("en halv time før solnedgang", DA, half) == {"event": "sunset", "offset": -1800}
    assert sun.read_trigger("en halv time efter solopgang", DA, half) == {"event": "sunrise", "offset": 1800}
    assert sun.read_trigger("hoveddøren åbner", DA, half) is None
    assert sun.read_condition("det er mørkt", DA) == {"dark": True}
    assert sun.read_condition("det er lyst udenfor", DA) == {"dark": False}
    assert sun.split("en halv time efter solnedgang så tænd lyset", DA, ["så"])[0] == \
        ("en halv time efter solnedgang", "tænd lyset")
    assert ("en halv time før solopgang", "tænd lyset") in sun.split("tænd lyset en halv time før solopgang", DA, ["så"])


# -- the skill ----------------------------------------------------------------------

def make(skill, text):
    skill._test_lang = "da-DK"
    skill.handle_rule(Message("rule.intent", {"utterance": text, "lang": "da-DK"}))
    token = sent(skill, "ovos.when.trigger.parse")[-1].data["token"]
    fire(skill, f"trigger-{token}")
    if sent(skill, "intent.service.intent.get"):
        answer_probe(skill, LIGHT)
        fire(skill, next(n for n in skill.timers if n.startswith("prepare-")))
    return skill.plans.rules()[-1] if skill.plans.rules() else None


def test_when_the_sun_goes_down(skill):
    skill._place = lambda: CPH
    rule = make(skill, "når solen går ned så tænd lyset i gangen")
    assert rule["trigger"]["source"] == "sun"
    assert not sent(skill, "ovos.when.watch")                 # nobody on the bus is asked to watch
    when, _, _ = skill.timers[f"sun-{rule['id']}"]
    assert when.date() == date(2026, 12, 15) and when.hour == 15     # 19:40 now: tomorrow's sunset
    skill.now = when
    fire(skill, f"sun-{rule['id']}")
    assert sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")
    again, _, _ = skill.timers[f"sun-{rule['id']}"]
    assert again.date() == date(2026, 12, 16)                 # and then the day after


def test_half_an_hour_before_sunrise_without_when(skill):
    skill._place = lambda: CPH
    rule = make(skill, "en halv time før solopgang så tænd lyset i gangen")
    assert rule["trigger"]["trigger"] == {"event": "sunrise", "offset": -1800}
    when, _, _ = skill.timers[f"sun-{rule['id']}"]
    assert (when.hour, when.minute) in ((8, 1), (8, 2), (8, 3), (8, 4))


def test_it_is_dark_is_a_condition(skill):
    skill._place = lambda: CPH
    skill.handle_rule(Message("rule.intent", {"utterance": "når hoveddøren åbner og det er mørkt så tænd lyset i gangen",
                                              "lang": "da-DK"}))
    ask = sent(skill, "ovos.when.trigger.parse")[-1]
    skill.bus.emit(Message("ovos.when.trigger.parse.response", {"token": ask.data["token"], "source": "home",
                                                                 "index": 0, "trigger": {"event": "door"}}))
    fire(skill, f"trigger-{ask.data['token']}")
    answer_probe(skill, LIGHT)
    fire(skill, next(n for n in skill.timers if n.startswith("prepare-")))
    rule = skill.plans.rules()[-1]
    assert rule["conditions"] == [{"kind": "sun", "dark": True, "describe": "det er mørkt"}]
    skill.now = datetime(2026, 12, 15, 12, 0)
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    assert not sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")
    skill.now = datetime(2026, 12, 15, 21, 0)
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    assert sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")


def test_no_place_is_said(skill):
    skill._place = lambda: None
    assert make(skill, "når solen går ned så tænd lyset i gangen") is None
    assert skill.said[-1].startswith("Jeg ved ikke, hvor jeg er")


def test_an_hour_before_sunrise_is_not_a_plan_in_an_hour(skill):
    skill._place = lambda: CPH
    skill._test_lang = "da-DK"
    skill.handle_plan(Message("plan.intent", {"utterance": "tænd lyset en halv time før solopgang", "lang": "da-DK"}))
    ask = sent(skill, "ovos.when.trigger.parse")[-1]
    assert "en halv time før solopgang" in ask.data["candidates"]


def test_ovos_default_location_is_not_a_place():
    from datetime import timedelta
    assert sun.is_default_place(38.971669, -95.23525, timedelta(hours=1))         # a Danish clock: never set
    assert not sun.is_default_place(38.971669, -95.23525, timedelta(hours=-6))    # really in Kansas
    assert not sun.is_default_place(*CPH, timedelta(hours=1))
