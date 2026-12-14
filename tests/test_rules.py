"""Rules – when something happens – with a fake source on the bus."""
from datetime import datetime

from ovos_bus_client.message import Message

from conftest import NOW, ROOT, answer_probe, fire, load, sent
from ovos_skill_when.rules import candidates, split_sentence, time_condition, time_holds

DA = load(ROOT / "locale/da-DK/when.json")["words"]
EN = load(ROOT / "locale/en-US/when.json")["words"]
LIGHT = {"intent_name": "ovos-skill-home.emkay-voice:turn_on.intent", "intent_service": "padatious_high",
         "skill_id": "ovos-skill-home.emkay-voice", "device": "lyset i gangen"}


# -- reading the sentence ----------------------------------------------------------

def test_split_with_then():
    assert split_sentence("når hoveddøren åbner og det er efter klokken 18 så tænd lyset i gangen", DA) == \
        ("hoveddøren åbner og det er efter klokken 18", "tænd lyset i gangen", False)


def test_split_action_first_and_next_time():
    assert split_sentence("mind Sofie om hunden næste gang hun kommer hjem", DA) == \
        ("hun kommer hjem", "mind sofie om hunden", True)


def test_split_without_then_leaves_the_split_to_the_sources():
    when, action, once = split_sentence("when Sofie comes home remind her to take the dog out", EN)
    assert action == "" and not once
    options = candidates(when, action, EN["and"])
    assert ("sofie comes home", [], "remind her to take the dog out") in options


def test_not_a_rule():
    assert split_sentence("tænd lyset i køkkenet", DA) is None


def test_conditions_are_split_on_and():
    assert candidates("hoveddøren åbner og det er efter klokken 18 og ingen er hjemme", "tænd lyset", DA["and"]) == \
        [("hoveddøren åbner", ["det er efter klokken 18", "ingen er hjemme"], "tænd lyset")]


# -- time conditions -----------------------------------------------------------------

def test_evening_and_weekdays():
    evening = time_condition("om aftenen", "da-DK", NOW)
    assert evening["from"] == "18:00" and evening["to"] == "24:00"
    assert time_holds(evening, datetime(2026, 12, 14, 19, 0)) and not time_holds(evening, datetime(2026, 12, 14, 9, 0))
    weekdays = time_condition("on weekdays", "en-US", NOW)
    assert weekdays["days"] == [0, 1, 2, 3, 4]
    assert not time_holds(weekdays, datetime(2026, 12, 19, 12, 0))     # a Saturday


def test_after_and_before():
    after = time_condition("after 6 pm", "en-US", NOW)
    assert after == {"kind": "time", "from": "18:00"}
    assert time_condition("efter klokken 18", "da-DK", NOW) == {"kind": "time", "from": "18:00"}
    assert time_condition("before 10 pm", "en-US", NOW)["to"] in ("22:00", "22:01")


# -- the skill, with a fake source -----------------------------------------------------

def source_answers(skill, understands, source="home"):
    """Play a source: read the trigger candidates it understands."""
    ask = sent(skill, "ovos.when.trigger.parse")[-1]
    for i, text in enumerate(ask.data["candidates"]):
        if text in understands:
            skill.bus.emit(Message("ovos.when.trigger.parse.response",
                                   {"token": ask.data["token"], "source": source, "index": i,
                                    "trigger": {"event": text}, "describe": text}))
    fire(skill, f"trigger-{ask.data['token']}")


def make_rule(skill, text, understands, lang="da-DK", condition_answers=None):
    skill._test_lang = lang
    skill.handle_rule(Message("rule.intent", {"utterance": text, "lang": lang}))
    source_answers(skill, understands)
    if condition_answers is not None:
        for ask in sent(skill, "ovos.when.condition.parse"):
            if ask.data["text"] in condition_answers:
                skill.bus.emit(Message("ovos.when.condition.parse.response",
                                       {"token": ask.data["token"], "text": ask.data["text"], "source": "home",
                                        "condition": condition_answers[ask.data["text"]]}))
        names = [n for n in skill.timers if n.startswith("conditions-")]
        if names:
            fire(skill, names[0])
    answer_probe(skill, LIGHT)
    fire(skill, next(n for n in skill.timers if n.startswith("prepare-")))
    return skill.plans.rules()[-1] if skill.plans.rules() else None


def test_rule_is_made_and_watched(skill):
    rule = make_rule(skill, "når hoveddøren åbner så tænd lyset i gangen", {"hoveddøren åbner"})
    assert rule["trigger"]["source"] == "home" and rule["message"]["type"].endswith("turn_on.intent")
    watch = sent(skill, "ovos.when.watch")[-1]
    assert watch.data == {"rule_id": rule["id"], "source": "home", "trigger": {"event": "hoveddøren åbner"}}
    assert skill.said[-1].endswith("– hver gang hoveddøren åbner: tænd lyset i gangen.")


def test_it_happens_and_it_is_done(skill):
    rule = make_rule(skill, "når hoveddøren åbner så tænd lyset i gangen", {"hoveddøren åbner"})
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    assert sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")
    assert skill.plans.get(rule["id"])          # every time: it stays


def test_next_time_is_once(skill):
    rule = make_rule(skill, "næste gang hoveddøren åbner så tænd lyset i gangen", {"hoveddøren åbner"})
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    assert skill.plans.get(rule["id"]) is None
    assert sent(skill, "ovos.when.unwatch")


def test_time_condition_is_checked_when_it_happens(skill):
    rule = make_rule(skill, "når hoveddøren åbner og det er om aftenen så tænd lyset i gangen",
                     {"hoveddøren åbner"})
    assert rule["conditions"][0]["from"] == "18:00"
    skill.now = datetime(2026, 12, 15, 9, 0)
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    assert not sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")
    skill.now = datetime(2026, 12, 15, 19, 0)
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    assert sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")


def test_a_source_condition_is_asked_when_it_happens(skill):
    rule = make_rule(skill, "når hoveddøren åbner og lyset er slukket så tænd lyset i gangen",
                     {"hoveddøren åbner"}, condition_answers={"lyset er slukket": {"device": "x", "on": False}})
    assert rule["conditions"][0]["kind"] == "source"
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    check = sent(skill, "ovos.when.condition.check")[-1]
    skill.bus.emit(Message("ovos.when.condition.check.response", {"token": check.data["token"], "ok": False}))
    assert not sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")
    skill.bus.emit(Message("ovos.when.triggered", {"rule_id": rule["id"]}))
    check = sent(skill, "ovos.when.condition.check")[-1]
    skill.bus.emit(Message("ovos.when.condition.check.response", {"token": check.data["token"], "ok": True}))
    assert sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")


def test_nobody_can_watch_it(skill):
    skill._test_lang = "da-DK"
    skill.handle_rule(Message("rule.intent", {"utterance": "når månen er fuld så tænd lyset", "lang": "da-DK"}))
    source_answers(skill, set())
    assert skill.said[-1] == "Det kan jeg ikke holde øje med: månen er fuld."


def test_or_is_for_blocks(skill):
    skill._test_lang = "da-DK"
    skill.handle_rule(Message("rule.intent", {"utterance": "når døren åbner eller vinduet åbner så tænd lyset",
                                              "lang": "da-DK"}))
    assert "Emkay Blocks" in skill.said[-1]


def test_rules_are_listed_and_cancelled(skill):
    make_rule(skill, "når hoveddøren åbner så tænd lyset i gangen", {"hoveddøren åbner"})
    skill.handle_list_intent(Message("list.intent", {"lang": "da-DK"}))
    assert "hver gang hoveddøren åbner" in skill.said[-1]
    skill.handle_cancel(Message("cancel.intent", {"lang": "da-DK", "plan": "hoveddøren", "utterance": "aflys hoveddøren"}))
    assert not skill.plans.rules() and sent(skill, "ovos.when.unwatch")


def test_a_restarted_source_is_told_again(skill):
    rule = make_rule(skill, "når hoveddøren åbner så tænd lyset i gangen", {"hoveddøren åbner"})
    before = len(sent(skill, "ovos.when.watch"))
    skill.bus.emit(Message("ovos.when.source.ready", {"source": "home"}))
    assert len(sent(skill, "ovos.when.watch")) == before + 1
