"""Build the website's data: web/data.json, from the scores and results/summary.json.

    python studies/site.py

Which rounds the game may show is decided by a rule, not by hand: short sources, one lie in two,
and among the lies the ones that fooled at least one judge get half of the places.
"""

import json
import random
from pathlib import Path

ROOT = Path(__file__).parent.parent
LONGEST = 900  # Characters of source a visitor should have to read
ROUNDS = 80


def lines(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text("utf-8").splitlines()]


def rounds(items: list[dict], scores: dict[str, dict[str, float]]) -> list[dict]:
    pages = {c["id"]: c["page"] for c in lines(ROOT / "examples/handbook/cases.jsonl")}
    fits = [i for i in items if i["id"].startswith(("twins/", "lies/")) and len(i["source"]) <= LONGEST]
    fits = [i for i in fits if i.get("kind") != "extra"]  # Too easy to spot: the subject changes
    random.Random(7).shuffle(fits)

    def fooled(item: dict) -> bool:
        return any((s[item["id"]] >= 0.5) != item["good"] for s in scores.values())

    chosen, used = [], set()

    def take(pool: list[dict], count: int) -> None:
        for item in pool:
            if count and item["case"] not in used:  # Never show the same source twice
                used.add(item["case"])
                chosen.append(item)
                count -= 1

    lies, truths = [i for i in fits if not i["good"]], [i for i in fits if i["good"]]
    take([i for i in lies if fooled(i)], ROUNDS // 4)
    take(lies, ROUNDS // 2 - len(chosen))
    take(truths, ROUNDS // 2)
    right = {c["id"]: c["answer"] for c in lines(ROOT / "examples/handbook/cases.jsonl")}
    return [
        {
            "id": i["id"],
            "question": i["question"],
            "source": i["source"],
            "page": pages[i["case"]],
            "answer": i["answer"],
            "good": i["good"],
            "kind": i.get("kind", ""),
            "was": i.get("was", ""),
            "now": i.get("now", ""),
            "truth": right[i["case"]],
            "scores": [round(s[i["id"]], 3) for s in scores.values()],
        }
        for i in chosen
    ]


def main() -> None:
    summary = json.loads((ROOT / "results/summary.json").read_text())
    items = lines(ROOT / "data/items.jsonl")
    ranked = sorted(summary["judges"], key=lambda name: -summary["judges"][name]["ragtruth"]["balanced"])
    scores = {name: {r["id"]: r["score"] for r in lines(ROOT / f"results/scores/{name}.jsonl")} for name in ranked}
    data = {"judges": ranked, "rounds": rounds(items, scores), "summary": summary}
    (ROOT / "web/data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"{len(data['rounds'])} rounds, {len(ranked)} judges")


if __name__ == "__main__":
    main()
