"""Every language has every text, with the same {fields}, and the files OVOS reads."""
import json
import re

from conftest import LANGS, ROOT, load

FIELD = re.compile(r"\{(\w+)\}")
INTENTS = ["plan", "list", "cancel", "cancel_all", "skip", "move", "rule"]
#: the slots the code reads from each intent
SLOTS = {"plan": set(), "cancel": {"plan"}, "skip": {"plan"}, "move": {"when"}, "rule": {"trigger"}}


def fields(value):
    texts = value if isinstance(value, list) else [value]
    return [set(FIELD.findall(t)) for t in texts]


def test_languages_are_emkays():
    want = load(ROOT.parent / "design" / "languages.json") if (ROOT.parent / "design" / "languages.json").exists() \
        else None
    assert LANGS == ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES",
                     "it-IT", "nb-NO", "nl-NL", "pt-BR", "pt-PT", "sv-SE"]
    if isinstance(want, list):
        assert set(LANGS) == set(want)


def test_every_language_has_every_text():
    en = load(ROOT / "locale/en-US/when.json")
    panel = load(ROOT / "locale/en-US/controlpanel.json")
    for lang in LANGS:
        texts = load(ROOT / f"locale/{lang}/when.json")
        assert set(texts["say"]) == set(en["say"]), lang
        for key in ("it", "when", "then", "next_time", "every_time", "and", "or"):
            assert texts["words"][key], (lang, key)
        for key, value in en["say"].items():
            want = fields(value)[0]
            assert all(f == want for f in fields(texts["say"][key])), (lang, key)
        assert set(load(ROOT / f"locale/{lang}/controlpanel.json")) == set(panel), lang
        for voc in ("yes", "no"):
            assert (ROOT / f"locale/{lang}/{voc}.voc").read_text(encoding="utf-8").strip(), (lang, voc)
        for intent in INTENTS:
            lines = [l for l in (ROOT / f"locale/{lang}/{intent}.intent").read_text(encoding="utf-8").split("\n")
                     if l.strip()]
            assert lines, (lang, intent)
            for slot in SLOTS.get(intent, set()):
                assert any("{" + slot + "}" in l for l in lines), (lang, intent, slot)
        skill = load(ROOT / f"locale/{lang}/skill.json")
        assert skill["skill_id"] == "ovos-skill-when.emkay-voice" and skill["examples"]
        assert "emkay" in skill["tags"]


def test_panel_page_names_its_texts():
    page = load(ROOT / "controlpanel.json")
    keys = set(re.findall(r'"(when\.[a-z_]+)"', json.dumps(page)))
    assert keys <= set(load(ROOT / "locale/en-US/controlpanel.json"))


def test_golden_utterances():
    for lang in LANGS:
        rows = [json.loads(l) for l in (ROOT / f"test/end2end/golden_utterances_{lang}.jsonl")
                .read_text(encoding="utf-8").splitlines() if l.strip()]
        assert {r["intent_label"] for r in rows} >= {f"{i}.intent" for i in ("plan", "list", "cancel")}, lang
