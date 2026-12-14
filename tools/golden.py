"""Writes test/end2end/golden_utterances_<lang>.jsonl from each language's
skill.json examples (each example says which intent it starts) and the
"cancel all" intent. Machine generated rows say so.

    python tools/golden.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_ID = "ovos-skill-when.emkay-voice"
# the examples, in order, per shape of the list in tools/texts.py / texts_more.py
LONG = ["plan", "plan", "plan", "plan", "list", "cancel", "skip", "move"]
SHORT = ["plan", "plan", "plan", "list", "cancel", "skip"]
SOURCES_EXAMPLES = {
    "en-US": ["what can you keep an eye on"],
    "da-DK": ["hvad kan du holde øje med"],
}
RULE_EXAMPLES = {
    "en-US": ["when the front door opens then turn on the light in the hallway",
              "half an hour after sunset turn on the light in the living room"],
    "da-DK": ["når hoveddøren åbner så tænd lyset i gangen",
              "en halv time efter solnedgang så tænd lyset i stuen"],
}


def main():
    for folder in sorted((ROOT / "locale").iterdir()):
        lang = folder.name
        examples = json.loads((folder / "skill.json").read_text(encoding="utf-8"))["examples"]
        labels = LONG if len(examples) == len(LONG) else SHORT
        rows = [{"utterance": e.rstrip("?"), "lang": lang, "skill_id": SKILL_ID, "intent_label": f"{i}.intent"}
                for e, i in zip(examples, labels)]
        for example in SOURCES_EXAMPLES.get(lang, []):
            rows.append({"utterance": example, "lang": lang, "skill_id": SKILL_ID,
                         "intent_label": "sources.intent"})
        for example in RULE_EXAMPLES.get(lang, []):
            rows.append({"utterance": example, "lang": lang, "skill_id": SKILL_ID,
                         "intent_label": "rule.intent"})
        first = (folder / "cancel_all.intent").read_text(encoding="utf-8").splitlines()[0]
        rows.append({"utterance": first, "lang": lang, "skill_id": SKILL_ID, "intent_label": "cancel_all.intent"})
        if lang not in ("en-US", "da-DK"):
            for row in rows:
                row["machine_generated"] = True
        out = ROOT / "test" / "end2end" / f"golden_utterances_{lang}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(lang, len(rows))


if __name__ == "__main__":
    main()
