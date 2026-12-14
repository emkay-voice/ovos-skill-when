"""Which of the skill's own intents does each golden utterance match? (padacioso)

    python tools/overlap.py
"""
import json
from pathlib import Path

from padacioso import IntentContainer

ROOT = Path(__file__).resolve().parents[1]


def main():
  for folder in sorted((ROOT / "locale").iterdir()):
      box = IntentContainer()
      for f in folder.glob("*.intent"):
          box.add_intent(f.stem, [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()])
      rows = [json.loads(l) for l in (ROOT / f"test/end2end/golden_utterances_{folder.name}.jsonl")
              .read_text(encoding="utf-8").splitlines() if l.strip()]
      for row in rows:
          got = sorted({m["name"] for m in box.calc_intents(row["utterance"].lower())})
          want = row["intent_label"].removesuffix(".intent")
          flag = "OK " if got == [want] else ("MIX" if want in got else "BAD")
          if flag != "OK ":
              print(flag, folder.name, row["utterance"], "->", got, "want", want)


if __name__ == "__main__":
    main()
