"""The skill end to end, on a fake bus: making a plan, running it, hearing it,
changing it."""
from datetime import datetime

from ovos_bus_client.message import Message

from conftest import answer_probe, fire, sent

HOME = {"intent_name": "ovos-skill-home.emkay-voice:turn_on.intent", "intent_service": "padatious_high",
        "skill_id": "ovos-skill-home.emkay-voice", "device": "varmen i bilen"}
WEATHER = {"intent_name": "ovos-skill-weather.openvoiceos:current.intent", "intent_service": "padacioso",
           "skill_id": "ovos-skill-weather.openvoiceos"}


def say(skill, text, intent="plan.intent", lang="da-DK", **data):
    skill._test_lang = lang
    handler = {"plan.intent": skill.handle_plan, "list.intent": skill.handle_list_intent,
               "cancel.intent": skill.handle_cancel, "skip.intent": skill.handle_skip,
               "move.intent": skill.handle_move, "cancel_all.intent": skill.handle_cancel_all}[intent]
    handler(Message(intent, {"utterance": text, "lang": lang, **data}))


def make(skill, text, match, lang="da-DK"):
    say(skill, text, lang=lang)
    answer_probe(skill, match)
    fire(skill, next(n for n in skill.timers if n.startswith("prepare-")))   # no skill prepared it
    return list(skill.plans.items.values())[-1]


def test_matched_now_and_kept(skill):
    say(skill, "tænd for varmen i bilen om en time")
    probe = sent(skill, "intent.service.intent.get")[-1]
    assert probe.data["utterance"] == "tænd for varmen i bilen"
    assert skill.skill_id in probe.context["session"]["blacklisted_skills"]
    answer_probe(skill, HOME)
    assert sent(skill, "ovos.when.prepare")[-1].data["skill_id"] == "ovos-skill-home.emkay-voice"
    fire(skill, next(n for n in skill.timers if n.startswith("prepare-")))
    plan = list(skill.plans.items.values())[0]
    assert plan["message"]["type"] == "ovos-skill-home.emkay-voice:turn_on.intent"
    assert plan["message"]["data"]["device"] == "varmen i bilen"
    assert skill.said[-1].endswith("tænd for varmen i bilen.") and "i dag klokken" in skill.said[-1]
    assert f"run-{plan['id']}" in skill.timers


def test_run_sends_the_kept_intent(skill):
    plan = make(skill, "tænd for varmen i bilen om en time", HOME)
    fire(skill, f"run-{plan['id']}")
    done = sent(skill, "ovos-skill-home.emkay-voice:turn_on.intent")[-1]
    assert done.data["device"] == "varmen i bilen"
    assert done.context["destination"] == ["ovos-skill-home.emkay-voice"]
    assert sent(skill, "ovos.when.done")
    assert skill.plans.get(plan["id"]) is None            # once: gone afterwards


def test_a_skill_may_prepare_it(skill):
    say(skill, "tænd for varmen i bilen om en time")
    answer_probe(skill, HOME)
    token = sent(skill, "ovos.when.prepare")[-1].data["token"]
    skill.bus.emit(Message("ovos.when.prepare.response", {
        "token": token, "describe": "tænde varmen i bilen",
        "message": {"type": "ovos.home.set", "data": {"target": {"devices": ["ha:car"]}, "set": {"on": True}}}}))
    plan = list(skill.plans.items.values())[0]
    assert plan["message"]["type"] == "ovos.home.set" and plan["describe"] == "tænde varmen i bilen"
    fire(skill, f"run-{plan['id']}")
    assert sent(skill, "ovos.home.set")[-1].data["set"] == {"on": True}


def test_nothing_takes_it(skill):
    say(skill, "flyv til månen klokken 8")
    answer_probe(skill, None)
    assert "Det kan jeg ikke" in skill.said[-1] and not skill.plans.items


def test_alarms_keep_their_own_time(skill):
    say(skill, "sæt en alarm klokken 7")
    answer_probe(skill, {"intent_name": "ovos-skill-alerts.openvoiceos:alarm.intent",
                         "intent_service": "padatious", "skill_id": "ovos-skill-alerts.openvoiceos"})
    handed = sent(skill, "recognizer_loop:utterance")[-1]
    assert handed.data["utterances"] == ["sæt en alarm klokken 7"]
    assert f"{skill.skill_id}:plan.intent" in handed.context["session"]["blacklisted_intents"]
    assert not skill.plans.items


def test_not_a_time_after_all_goes_to_the_others(skill):
    say(skill, "fortæl om dinosaurer")
    assert sent(skill, "recognizer_loop:utterance")[-1].data["utterances"] == ["fortæl om dinosaurer"]
    assert not sent(skill, "intent.service.intent.get")


def test_an_answer_from_the_pipeline_is_asked_again(skill):
    plan = make(skill, "hvad er højden på Mount Everest klokken 8",
                {"intent_name": "common_query.question", "intent_service": "common_qa",
                 "skill_id": "ovos.common_query.pipeline"})
    assert plan["replay"]
    fire(skill, f"run-{plan['id']}")
    asked = sent(skill, "recognizer_loop:utterance")[-1]
    assert asked.data["utterances"] == ["hvad er højden på Mount Everest"]


def test_every_weekday_runs_again(skill):
    plan = make(skill, "tell me the weather every day at 7", WEATHER, lang="en-US")
    assert "every day at" in skill.said[-1]
    first = fire(skill, f"run-{plan['id']}")
    assert first == datetime(2026, 12, 15, 7, 0)
    assert skill.plans.get(plan["id"])["last"] == "2026-12-15T07:00"
    assert skill.timers[f"run-{plan['id']}"][0] == datetime(2026, 12, 16, 7, 0)


def test_hear_what_is_planned(skill):
    make(skill, "tænd for varmen i bilen om en time", HOME)
    say(skill, "hvad har du planlagt", intent="list.intent")
    assert skill.said[-1].startswith("Der er én ting planlagt.") and "varmen i bilen" in skill.said[-1]
    assert skill.shown


def test_cancel_by_words(skill):
    make(skill, "tænd for varmen i bilen om en time", HOME)
    make(skill, "fortæl mig vejret klokken 8", WEATHER)
    say(skill, "aflys varmen i bilen", intent="cancel.intent", plan="varmen i bilen")
    assert [p["command"] for p in skill.plans.items.values()] == ["fortæl mig vejret"]
    assert skill.said[-1] == "Okay, aflyst: tænd for varmen i bilen."


def test_cancel_something_else_goes_to_the_others(skill):
    make(skill, "tænd for varmen i bilen om en time", HOME)
    say(skill, "aflys timeren", intent="cancel.intent", plan="timeren")
    assert sent(skill, "recognizer_loop:utterance")[-1].data["utterances"] == ["aflys timeren"]
    assert len(skill.plans.items) == 1


def test_cancel_all_asks_first(skill):
    make(skill, "tænd for varmen i bilen om en time", HOME)
    say(skill, "aflys alle planer", intent="cancel_all.intent")
    assert "alle 1 planer" in skill.said[-1]
    assert skill.converse(Message("", {"utterances": ["ja"], "lang": "da-DK"}))
    assert not skill.plans.items


def test_skip_tomorrow_and_move_just_today(skill):
    plan = make(skill, "tell me the weather every day at 7", WEATHER, lang="en-US")
    say(skill, "skip it tomorrow", intent="skip.intent", lang="en-US", plan="it")
    assert skill.timers[f"run-{plan['id']}"][0] == datetime(2026, 12, 16, 7, 0)
    say(skill, "move it to 6:30 tomorrow", intent="move.intent", lang="en-US", plan="it", when="6:30 the day after tomorrow")
    assert skill.timers[f"run-{plan['id']}"][0] == datetime(2026, 12, 16, 6, 30)
    assert skill.plans.get(plan["id"])["rrule"] == "FREQ=DAILY;BYHOUR=7"


def test_panel_add_answers_when_made(skill):
    skill.bus.emit(Message("ovos.when.add", {"utterance": "turn on the light at 8", "lang": "en-US"}))
    answer_probe(skill, HOME)
    fire(skill, next(n for n in skill.timers if n.startswith("prepare-")))
    reply = sent(skill, "ovos.when.add.response")[-1]
    assert reply.data["ok"] and reply.data["plan"]["title"] == "turn on the light"


def test_catch_up_after_being_off(skill):
    plan = make(skill, "tell me the weather every day at 7", WEATHER, lang="en-US")
    skill.plans.update(plan["id"], last="2026-12-14T19:40")
    skill.now = datetime(2026, 12, 15, 7, 5)          # back on, five minutes late: still done
    skill._catch_up()
    assert sent(skill, "ovos-skill-weather.openvoiceos:current.intent")
    skill.now = datetime(2026, 12, 17, 12, 0)         # back on much later: told as missed
    skill._catch_up()
    assert skill.said[-1].startswith("I was off, so I missed")


def test_a_skill_may_ask_first(skill):
    say(skill, "tænd lyset om en time")
    answer_probe(skill, HOME)
    token = sent(skill, "ovos.when.prepare")[-1].data["token"]
    skill.bus.emit(Message("ovos.when.prepare.response", {"token": token, "wait": True}))
    when, _, _ = skill.timers[f"prepare-{token}"]
    assert (when - datetime.now()).total_seconds() > 20
    skill.bus.emit(Message("ovos.when.prepare.response", {"token": token, "refuse": "Jeg kan ikke finde lyset."}))
    assert skill.said[-1] == "Jeg kan ikke finde lyset." and not skill.plans.items


def test_ovos_core_is_told(skill):
    """ovos-core gives a sentence only to a skill that says it wants it: a plain skill's answer is always no."""
    make(skill, "tænd for varmen i bilen om en time", HOME)
    say(skill, "aflys alle planer", intent="cancel_all.intent")

    def asked(utterance):
        """Both ways ovos-core asks: to all, and (ovos-workshop before 9) to each skill."""
        heard.clear()
        for ping in ("ovos.converse.ping", f"{skill.skill_id}.converse.ping"):
            skill.bus.emit(Message(ping, {"utterances": [utterance], "lang": "da-DK"}, {"session": {
                "session_id": "kitchen", "converse_handlers": [{"skill_id": skill.skill_id, "activated_at": 9e9}]}}))
        assert heard, "no answer"
        return any(heard)
    heard = []

    def pong(m):
        m = m if hasattr(m, "data") else Message.deserialize(m)
        heard.append(m.data.get("result", m.data.get("can_handle")))
    skill.bus.on("ovos.converse.pong", pong)
    skill.bus.on("skill.converse.pong", pong)
    assert asked("ja") is True
    assert asked("hvad er klokken") is False
    assert asked("ja") is False          # the question was over: nothing is cancelled by a later yes


def test_where_it_was_said(skill):
    """In a house with several devices: done and said where it was asked for, long after the session is gone."""
    from ovos_workshop.skills import OVOSSkill
    kitchen = {"source": "Kitchen::abc", "session": {"session_id": "abc", "site_id": "emkay-kitchen", "lang": "en-US"}}
    skill.settings["say_before"] = True
    skill._test_lang = "en-US"
    skill.handle_plan(Message("plan.intent", {"utterance": "turn on the heat in an hour", "lang": "en-US"}, kitchen))
    answer_probe(skill, HOME)
    fire(skill, next(n for n in skill.timers if n.startswith("prepare-")))
    plan = list(skill.plans.items.values())[-1]
    assert plan["site_id"] == "emkay-kitchen"
    skill.speak = lambda text: OVOSSkill.speak(skill, text)
    fire(skill, f"run-{plan['id']}")
    done = sent(skill, HOME["intent_name"])[-1]
    assert done.context["session"]["site_id"] == "emkay-kitchen"
    assert done.context["session"]["session_id"] not in ("abc", "default")
    said = (sent(skill, "speak") + sent(skill, "ovos.utterance.speak"))[-1]     # its name differs with the workshop
    assert said.context["session"]["site_id"] == "emkay-kitchen"


def test_said_to_the_device_itself(skill):
    plan = make(skill, "tænd for varmen i bilen om en time", HOME)
    assert "site_id" not in plan
    fire(skill, f"run-{plan['id']}")
    assert "session_id" not in sent(skill, HOME["intent_name"])[-1].context["session"]      # as before


def test_the_clock_is_where_ovos_is(skill, monkeypatch):
    """A container is on UTC while the house is in Copenhagen: "in an hour" is an hour from now, not at once."""
    from datetime import timezone, timedelta
    from dateutil.tz import gettz
    import ovos_skill_when as when
    monkeypatch.setattr(when, "get_config_tz", lambda: gettz("Asia/Tokyo"))
    monkeypatch.setattr(when, "now_local", lambda: datetime.now(gettz("Asia/Tokyo")))
    del skill._clock
    skill.plans.clock = skill._now
    plan = make(skill, "tænd for varmen i bilen om en time", HOME)
    at = skill.instants[f"run-{plan['id']}"]
    assert abs((at - datetime.now(timezone.utc)) - timedelta(hours=1)) < timedelta(minutes=2)
