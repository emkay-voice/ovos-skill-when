"""What can you wait for? – the sources introduce themselves."""
from ovos_bus_client.message import Message

from conftest import LANGS, ROOT, fire, load, sent

CPH = (55.676, 12.568)


def ask(skill, lang="da-DK"):
    skill._test_lang = lang
    skill.handle_sources(Message("sources.intent", {"lang": lang}))
    return sent(skill, "ovos.when.sources.describe")[-1]


def answer(skill, asked, source, *examples):
    skill.bus.emit(Message("ovos.when.sources.describe.response",
                           {"token": asked.data["token"], "source": source, "examples": list(examples)}))


def test_one_example_from_each_source_and_the_sun(skill):
    skill._place = lambda: CPH
    asked = ask(skill)
    assert asked.data["lang"] == "da-DK"
    answer(skill, asked, "home", "når hoveddøren åbner", "når det bliver koldere end 18 grader i stuen")
    answer(skill, asked, "network-scanner", "når Sofie kommer hjem")
    fire(skill, f"describe-{asked.data['token']}")
    assert skill.said[-1] == ("Jeg kan holde øje med ting som: når hoveddøren åbner, når Sofie kommer hjem "
                              "og når solen går ned.")


def test_a_source_we_dont_know_shows_up(skill):
    skill._place = lambda: None
    asked = ask(skill, "en-US")
    answer(skill, asked, "someone-elses-skill", "when the washing machine is done")
    fire(skill, f"describe-{asked.data['token']}")
    assert skill.said[-1] == "I can keep an eye on things like: when the washing machine is done."


def test_nothing_to_keep_an_eye_on(skill):
    skill._place = lambda: None
    asked = ask(skill)
    fire(skill, f"describe-{asked.data['token']}")
    assert skill.said[-1].startswith("Lige nu kan jeg gøre ting på et tidspunkt")


def test_not_understood_says_what_it_can(skill):
    skill._place = lambda: CPH
    skill._test_lang = "da-DK"
    skill.handle_rule(Message("rule.intent", {"utterance": "når vaskemaskinen er færdig så sig det", "lang": "da-DK"}))
    token = sent(skill, "ovos.when.trigger.parse")[-1].data["token"]
    fire(skill, f"trigger-{token}")
    assert skill.said[-1].startswith("Det kan jeg ikke holde øje med")
    asked = sent(skill, "ovos.when.sources.describe")[-1]
    fire(skill, f"describe-{asked.data['token']}")
    assert skill.said[-1] == "Jeg kan holde øje med ting som: når solen går ned."


def test_every_language_can_ask():
    for lang in LANGS:
        assert (ROOT / f"locale/{lang}/sources.intent").read_text().strip(), lang
        say = load(ROOT / f"locale/{lang}/when.json")["say"]
        assert "{list}" in say["examples"] and say["only_time"], lang
