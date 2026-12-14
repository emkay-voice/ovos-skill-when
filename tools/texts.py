"""The skill's texts in every language, written out to locale/<lang>/.

    python tools/texts.py

English and Danish are the source; the rest live in tools/texts_more.py
(machine translated, see design's languages guide). Edit here, run, commit
the locale files – the tests check that every language has every text.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEXTS = {
    "en-US": {
        "say": {
            "and": "and",
            "every_day": "every day at {time}",
            "every_weekday": "every weekday at {time}",
            "every_weekend": "every weekend at {time}",
            "every_days": "every {days} at {time}",
            "repeating": "regularly at {time}",
            "today_at": "today at {time}",
            "day_at": "{day} at {time}",
            "planned": ["Okay – {when}: {command}.", "Got it – {when}: {command}."],
            "no_when": "I didn't catch when.",
            "no_what": "What should I do then?",
            "need_time": "At what time? Say it with a time – like every day at 7.",
            "cant": "I can't do that – not later either: {command}.",
            "doing": "As planned: {command}.",
            "missed": "I was off, so I missed: {commands}.",
            "nothing": "Nothing is planned.",
            "item": "{when}: {command}",
            "list_one": "One thing is planned. {items}.",
            "list_many": "{count} things are planned. {items}.",
            "list_more": "And {count} more – see them in the control panel.",
            "which": "Which one? I have: {items}.",
            "cancelled": "Okay, cancelled: {command}.",
            "confirm_all": "Cancel all {count} plans?",
            "cancelled_all": "All plans are cancelled.",
            "kept": "Okay, I'll keep them.",
            "skipped": "Okay – not {when}: {command}.",
            "moved": "Moved – {when}: {command}.",
            "screen_title": "Planned",
            "screen_empty": "Nothing planned",
            "screen_done": "As planned",
        },
        "words": {"it": ["it", "that", "this", "them", "that one"]},
    },
    "da-DK": {
        "say": {
            "and": "og",
            "every_day": "hver dag klokken {time}",
            "every_weekday": "hver hverdag klokken {time}",
            "every_weekend": "hver weekend klokken {time}",
            "every_days": "hver {days} klokken {time}",
            "repeating": "fast klokken {time}",
            "today_at": "i dag klokken {time}",
            "day_at": "{day} klokken {time}",
            "planned": ["Okay – {when}: {command}.", "Klaret – {when}: {command}."],
            "no_when": "Jeg fangede ikke hvornår.",
            "no_what": "Hvad skal jeg så gøre?",
            "need_time": "Hvad tid? Sig det med et klokkeslæt – fx hver dag klokken 7.",
            "cant": "Det kan jeg ikke – heller ikke senere: {command}.",
            "doing": "Som aftalt: {command}.",
            "missed": "Jeg var slukket, så jeg nåede ikke: {commands}.",
            "nothing": "Der er ikke noget planlagt.",
            "item": "{when}: {command}",
            "list_one": "Der er én ting planlagt. {items}.",
            "list_many": "Der er {count} ting planlagt. {items}.",
            "list_more": "Og {count} til – se dem i kontrolpanelet.",
            "which": "Hvilken? Jeg har: {items}.",
            "cancelled": "Okay, aflyst: {command}.",
            "confirm_all": "Skal jeg aflyse alle {count} planer?",
            "cancelled_all": "Alle planer er aflyst.",
            "kept": "Okay, de bliver.",
            "skipped": "Okay – ikke {when}: {command}.",
            "moved": "Flyttet – {when}: {command}.",
            "screen_title": "Planlagt",
            "screen_empty": "Intet planlagt",
            "screen_done": "Som aftalt",
        },
        "words": {"it": ["den", "det", "dem", "denne", "dette", "den der"]},
    },
}

INTENTS = {
    "en-US": {
        "plan": [
            "{command} in {duration}", "in {duration} {command}",
            "{command} at {time}", "at {time} {command}",
            "{command} (today|tonight|tomorrow|tomorrow morning) at {time}",
            "(today|tonight|tomorrow|tomorrow morning) at {time} {command}",
            "{command} on {day} at {time}", "on {day} at {time} {command}",
            "{command} every {repeat}", "every {repeat} {command}",
            "{command} on (weekdays|weekends) at {time}", "on (weekdays|weekends) at {time} {command}",
            "{command} (half|quarter) (past|to) {time}",
        ],
        "list": ["what have you planned", "what is planned", "what's planned", "what are the plans",
                 "show the plans", "show me what's planned", "list the plans", "what are you going to do later"],
        "cancel": ["cancel {plan}", "cancel the plan to {plan}", "forget the plan to {plan}",
                   "don't {plan} after all", "delete the plan to {plan}"],
        "cancel_all": ["cancel all plans", "cancel all the plans", "delete all plans", "forget all plans",
                       "cancel everything planned"],
        "skip": ["skip {plan}", "skip {plan} (tomorrow|today|next time)", "skip it (tomorrow|today|next time)",
                 "not {plan} (tomorrow|today|next time)"],
        "move": ["move {plan} to {when}", "change {plan} to {when}", "make {plan} {when} instead",
                 "move it to {when}"],
    },
    "da-DK": {
        "plan": [
            "{command} om {duration}", "om {duration} {command}",
            "{command} (klokken|kl) {time}", "(klokken|kl) {time} {command}",
            "{command} (i dag|i aften|i morgen|i morgen tidlig) (klokken|kl) {time}",
            "(i dag|i aften|i morgen|i morgen tidlig) (klokken|kl) {time} {command}",
            "{command} på {day} (klokken|kl) {time}", "på {day} (klokken|kl) {time} {command}",
            "{command} (hver|hvert) {repeat}", "(hver|hvert) {repeat} {command}",
            "{command} (halv|kvart over|kvart i) {time}",
        ],
        "list": ["hvad har du planlagt", "hvad er planlagt", "hvilke planer har du", "vis planerne",
                 "vis hvad der er planlagt", "hvad skal du gøre senere", "hvad har vi planlagt"],
        "cancel": ["aflys {plan}", "aflys planen om at {plan}", "glem planen om at {plan}",
                   "slet planen om at {plan}", "lad være med at {plan} alligevel"],
        "cancel_all": ["aflys alle planer", "aflys alle planerne", "slet alle planer", "glem alle planer",
                       "aflys alt der er planlagt"],
        "skip": ["spring {plan} over", "spring {plan} over (i morgen|i dag|næste gang)",
                 "spring den over (i morgen|i dag|næste gang)", "ikke {plan} (i morgen|i dag|næste gang)"],
        "move": ["flyt {plan} til {when}", "ryk {plan} til {when}", "ændr {plan} til {when}",
                 "flyt den til {when}"],
    },
}

YES_NO = {
    "en-US": (["yes", "yeah", "yep", "sure", "do it", "please do", "okay"],
              ["no", "nope", "don't", "keep them", "never mind"]),
    "da-DK": (["ja", "jo", "gerne", "gør det", "ja tak", "okay"],
              ["nej", "lad være", "behold dem", "glem det", "nej tak"]),
}


PANEL = {
    "en-US": {
        "when.title": "Planned",
        "when.intro": "What you've asked to have done later – once, every weekday at 7, or on the days you choose. Say \"what have you planned?\" to hear it.",
        "when.planned": "Coming up",
        "when.planned_empty": "Nothing yet. Say for example \"turn on the light in the kitchen every weekday at 6:30\".",
        "when.skip": "Skip the next one",
        "when.skipped": "Skipped.",
        "when.cancel": "Cancel",
        "when.cancelled": "Cancelled.",
        "when.add": "Plan something",
        "when.utterance": "What and when",
        "when.utterance_hint": "As you would say it – \"tell me the weather every weekday at 7\".",
        "when.add_button": "Plan it",
        "when.settings": "Settings",
        "when.show": "Show the plans on the screen",
        "when.show_hint": "And a short note when one has been done.",
        "when.say_before": "Say \"As planned\" before doing it",
        "when.say_before_hint": "Otherwise it is just done, as if you had asked right then.",
    },
    "da-DK": {
        "when.title": "Planlagt",
        "when.intro": "Det, du har bedt om at få gjort senere – én gang, hver hverdag klokken 7 eller på de dage, du vælger. Sig »hvad har du planlagt?« for at høre det.",
        "when.planned": "Det næste",
        "when.planned_empty": "Intet endnu. Sig fx »tænd lyset i køkkenet hver hverdag klokken halv syv«.",
        "when.skip": "Spring den næste over",
        "when.skipped": "Sprunget over.",
        "when.cancel": "Aflys",
        "when.cancelled": "Aflyst.",
        "when.add": "Planlæg noget",
        "when.utterance": "Hvad og hvornår",
        "when.utterance_hint": "Som du ville sige det – »fortæl mig vejret hver hverdag klokken 7«.",
        "when.add_button": "Planlæg det",
        "when.settings": "Indstillinger",
        "when.show": "Vis planerne på skærmen",
        "when.show_hint": "Og en kort besked, når en er gjort.",
        "when.say_before": "Sig »Som aftalt« før det gøres",
        "when.say_before_hint": "Ellers bliver det bare gjort, som hvis du havde spurgt lige da.",
    },
}

SKILL = {
    "en-US": {
        "name": "Planned",
        "description": "Say it now, have it done later: anything you can ask, in an hour, at 7 or every weekday – \"turn on the heat in the car in an hour\". Ask what's planned, cancel, skip or move it.",
        "examples": [
            "turn on the heat in the car in an hour",
            "tell me the weather every weekday at 7",
            "set the living room to 21 degrees at 8",
            "play the radio on Saturday at 9",
            "what have you planned?",
            "cancel the heat in the car",
            "skip it tomorrow",
            "move it to half past eight",
        ],
        "tags": ["emkay", "plans", "later", "routines", "scheduling", "smart home"],
    },
    "da-DK": {
        "name": "Planlagt",
        "description": "Sig det nu, få det gjort senere: alt, du kan spørge om, om en time, klokken 7 eller hver hverdag – »tænd for varmen i bilen om en time«. Spørg hvad der er planlagt, aflys, spring over eller flyt det.",
        "examples": [
            "tænd for varmen i bilen om en time",
            "fortæl mig vejret hver hverdag klokken 7",
            "sæt stuen til 21 grader klokken 8",
            "spil radio på lørdag klokken 9",
            "hvad har du planlagt?",
            "aflys varmen i bilen",
            "spring den over i morgen",
            "flyt den til halv ni",
        ],
        "tags": ["emkay", "planer", "senere", "rutiner", "smart home"],
    },
}
SKILL_COMMON = {
    "skill_id": "ovos-skill-when.emkay-voice",
    "source": "https://github.com/emkay-voice/ovos-skill-when",
    "package_name": "ovos-skill-when",
    "pip_spec": "ovos-skill-when",
    "license": "Apache-2.0",
    "author": "emkay-voice",
    "icon": "https://raw.githubusercontent.com/emkay-voice/ovos-skill-when/main/icon.png",
}


def write(lang, texts, intents, yes_no, panel=None, skill=None):
    folder = ROOT / "locale" / lang
    folder.mkdir(parents=True, exist_ok=True)
    if panel:
        (folder / "controlpanel.json").write_text(json.dumps(panel, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")
    if skill:
        meta = {k: SKILL_COMMON[k] for k in ("skill_id", "source", "package_name", "pip_spec", "license", "author")}
        meta.update({"name": skill["name"], "description": skill["description"], "examples": skill["examples"],
                     "tags": skill["tags"], "icon": SKILL_COMMON["icon"]})
        (folder / "skill.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / "when.json").write_text(json.dumps(texts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, lines in intents.items():
        (folder / f"{name}.intent").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / "yes.voc").write_text("\n".join(yes_no[0]) + "\n", encoding="utf-8")
    (folder / "no.voc").write_text("\n".join(yes_no[1]) + "\n", encoding="utf-8")


def main():
    texts, intents, yes_no, panel, skill = dict(TEXTS), dict(INTENTS), dict(YES_NO), dict(PANEL), dict(SKILL)
    try:
        import texts_more
        texts.update(texts_more.TEXTS)
        intents.update(texts_more.INTENTS)
        yes_no.update(texts_more.YES_NO)
        panel.update(texts_more.PANEL)
        skill.update(texts_more.SKILL)
    except ImportError:
        pass
    import texts_rules
    for lang, (rule_say, rule_words, rule_intent) in texts_rules.RULES.items():
        texts[lang] = {"say": {**texts[lang]["say"], **rule_say}, "words": {**texts[lang]["words"], **rule_words}}
        intents[lang] = {**intents[lang], "rule": rule_intent}
    import texts_own
    for lang, (own_say, own_words) in texts_own.OWN.items():
        texts[lang] = {"say": {**texts[lang]["say"], **own_say}, "words": {**texts[lang]["words"], **own_words}}
        intents[lang] = {**intents[lang],
                         "rule": intents[lang]["rule"] + texts_own.before_lines(own_words, texts[lang]["words"]["then"])}
    import texts_sun
    for lang, (sun_say, sun_words) in texts_sun.SUN.items():
        texts[lang] = {"say": {**texts[lang]["say"], **sun_say}, "words": {**texts[lang]["words"], **sun_words}}
        intents[lang] = {**intents[lang], "rule": intents[lang]["rule"] + texts_sun.rule_lines(
            sun_words["sun"], texts[lang]["words"]["offsets"], texts[lang]["words"]["then"])}
    import texts_describe
    for lang, (describe_say, sources_intent) in texts_describe.DESCRIBE.items():
        texts[lang] = {**texts[lang], "say": {**texts[lang]["say"], **describe_say}}
        intents[lang] = {**intents[lang], "sources": sources_intent}
    import durations
    for lang in intents:
        intents[lang] = {**intents[lang], "plan": durations.expand(lang, intents[lang]["plan"])}
    for lang in texts:
        write(lang, texts[lang], intents[lang], yes_no[lang], panel.get(lang), skill.get(lang))
        print(lang)


if __name__ == "__main__":
    main()
