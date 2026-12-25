"""Rate every answer with LettuceDetect, a small model that does nothing but look for unsupported words.

It was trained on RAGTruth's training split, so on RAGTruth it has a home advantage. The other sets are new to it.
"""

import json

from judge_all import ROOT, SCORES
from lettucedetect.models.inference import HallucinationDetector

NAME = "lettucedetect-large"
MODEL = "KRLabsOrg/lettucedect-large-modernbert-en-v1"


def main() -> None:
    file = SCORES / f"{NAME}.jsonl"
    if file.exists():
        return
    detector = HallucinationDetector(method="transformer", model_path=MODEL)
    items = [json.loads(line) for line in (ROOT / "data/items.jsonl").read_text("utf-8").splitlines()]
    rows = []
    for n, item in enumerate(items, 1):
        words = detector.predict(
            context=[item["source"]], question=item["question"], answer=item["answer"], output_format="tokens"
        )
        # One unsupported word is enough to make the answer wrong.
        doubt = max((float(word["prob"]) for word in words), default=0.0)
        rows.append({"id": item["id"], "score": round(1 - doubt, 5)})
        if n % 500 == 0:
            print(f"{NAME}: {n} of {len(items)}", flush=True)
    SCORES.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps(row) + "\n" for row in rows))


if __name__ == "__main__":
    main()
