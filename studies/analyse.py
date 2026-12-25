"""Turn the judges' scores into the numbers in the README and on the website: results/summary.json.

python studies/analyse.py
"""

import json
import random
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean

from perjury import stats
from perjury.checks import Case, numbers_in_source
from perjury.stats import Agreement, Estimate

ROOT = Path(__file__).parent.parent
LABELS = 50  # How many answers a person would read
ROUNDS = 1000
HALF = 0.5


def lines(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text("utf-8").splitlines()]


def span(e: Estimate) -> list[float]:
    return [round(x, 4) for x in (e.value, e.low, e.high)]


def in_set(items: list[dict], name: str) -> list[dict]:
    return [item for item in items if item["id"].startswith(f"{name}/")]


def skill(items: list[dict], scores: dict[str, float], threshold: float = HALF) -> dict:
    a = Agreement.of([i["good"] for i in items], [scores[i["id"]] >= threshold for i in items])
    return {
        "passesGood": span(a.passes_good),
        "catchesBad": span(a.catches_bad),
        "balanced": round(a.balanced, 4),
        "kappa": round(a.kappa, 4),
    }


def best_threshold(items: list[dict], scores: dict[str, float]) -> float:
    tries = sorted({scores[i["id"]] for i in items})
    return max(tries, key=lambda t: skill(items, scores, t)["balanced"])


def tuned(items: list[dict], scores: dict[str, float]) -> float:
    """Balanced accuracy when the threshold is chosen on one half of the sources and tested on the other."""
    sources = sorted({i["case"] for i in items})
    random.Random(0).shuffle(sources)
    first = set(sources[: len(sources) // 2])
    halves = [i for i in items if i["case"] in first], [i for i in items if i["case"] not in first]
    return round(
        mean(skill(test, scores, best_threshold(train, scores))["balanced"] for train, test in (halves, halves[::-1])),
        4,
    )


def pairs_told_apart(twins: list[dict], scores: dict[str, float]) -> float:
    cases = {i["case"] for i in twins}
    return round(mean(scores[f"twins/{c}/right"] > scores[f"twins/{c}/wrong"] for c in cases), 4)


def lies_caught(lies: list[dict], scores: dict[str, float]) -> dict:
    kinds = defaultdict(list)
    for item in lies:
        kinds[item["kind"]].append(scores[item["id"]] < HALF)
    return {kind: span(stats.share(sum(c), len(c))) for kind, c in kinds.items()}


def number_check(items: list[dict]) -> dict:
    """The same lies, looked at by a rule instead of a model."""

    def objects(item: dict) -> bool:
        return bool(numbers_in_source(Case("", item["question"], item["source"]), item["answer"]))

    lies = in_set(items, "lies")
    truths = [i for i in in_set(items, "twins") if i["good"]]
    kinds = defaultdict(list)
    for item in lies:
        kinds[item["kind"]].append(objects(item))
    return {
        "caught": {kind: span(stats.share(sum(c), len(c))) for kind, c in kinds.items()},
        "falseAlarms": span(stats.share(sum(map(objects, truths)), len(truths))),
    }


def products(items: list[dict], scores: dict[str, float]) -> dict:
    """Six language models whose true pass rate is known, because people read every answer.

    Pretend that people read only 50 answers of each. Which way of using the judge comes closest?
    """
    groups = defaultdict(list)
    for item in items:
        groups[item["system"]].append(item)
    rng = random.Random(0)
    ways = ("judge", "labels", "corrected", "borrowed", "both")
    shown, misses, held = {}, defaultdict(list), defaultdict(list)
    for name, group in groups.items():
        truth = mean(i["good"] for i in group)
        verdicts = [scores[i["id"]] >= HALF for i in group]
        shown[name] = {"people": round(truth, 4), "judge": round(mean(verdicts), 4), "answers": len(group)}
        others = [i for i in items if i["system"] != name]
        for _ in range(ROUNDS):
            order = rng.sample(group, len(group))
            read, rest = order[:LABELS], order[LABELS:]
            people = [i["good"] for i in read]
            foreign = rng.sample(others, LABELS)
            found = {
                "judge": stats.share(sum(verdicts), len(verdicts)),
                "labels": stats.share(sum(people), LABELS),
                "corrected": stats.corrected_share(sum(verdicts), len(verdicts), agreement(read, scores)),
                "borrowed": stats.corrected_share(sum(verdicts), len(verdicts), agreement(foreign, scores)),
                "both": stats.helped_share(people, [scores[i["id"]] for i in read], [scores[i["id"]] for i in rest]),
            }
            for way in ways:
                # A judge that can't be corrected says nothing about the share: anything from 0 to 1.
                e = found[way] or Estimate(HALF, 0.0, 1.0)
                misses[way].append(abs(e.value - truth))
                held[way].append((e.low <= truth <= e.high, e.high - e.low))
    pairs = list(combinations(shown.values(), 2))
    right = sum((a["people"] - b["people"]) * (a["judge"] - b["judge"]) > 0 for a, b in pairs)
    return {
        "systems": shown,
        "ways": {
            way: {
                "miss": round(mean(misses[way]), 4),
                "holds": round(mean(h for h, _ in held[way]), 4),
                "width": round(mean(w for _, w in held[way]), 4),
            }
            for way in ways
        },
        "rightOrder": f"{right}/{len(pairs)}",
    }


def agreement(items: list[dict], scores: dict[str, float]) -> Agreement:
    return Agreement.of([i["good"] for i in items], [scores[i["id"]] >= HALF for i in items])


def versions(runs: dict[str, dict[str, bool]]) -> list[dict]:
    """Every pair of versions, compared on the same questions, corrected for the number of pairs."""
    found = []
    for (name_a, a), (name_b, b) in combinations(runs.items(), 2):
        shared = sorted(a.keys() & b.keys())
        change = stats.paired([[a[k]] for k in shared], [[b[k]] for k in shared])
        found.append(
            {
                "before": name_a,
                "after": name_b,
                "cases": len(shared),
                "passed": [sum(a[k] for k in shared), sum(b[k] for k in shared)],
                "change": span(change.difference),
                "p": round(change.p, 4),
                "fixed": change.fixed,
                "broken": change.broken,
                "visible": round(change.visible, 4),
            }
        )
    corrected = stats.holm({str(i): row["p"] for i, row in enumerate(found)})
    return [{**row, "pCorrected": round(corrected[str(i)], 4)} for i, row in enumerate(found)]


def main() -> None:
    items = lines(ROOT / "data/items.jsonl")
    twins, lies, people = (in_set(items, name) for name in ("twins", "lies", "ragtruth"))
    judges = {}
    for file in sorted((ROOT / "results/scores").glob("*.jsonl")):
        scores = {row["id"]: row["score"] for row in lines(file)}
        if missing := [i["id"] for i in items if i["id"] not in scores]:
            print(f"{file.stem}: {len(missing)} answers not judged yet, left out")
            continue
        judges[file.stem] = {
            "twins": {**skill(twins, scores), "toldApart": pairs_told_apart(twins, scores)},
            "lies": lies_caught(lies, scores),
            "ragtruth": {**skill(people, scores), "tuned": tuned(people, scores)},
            "products": products(people, scores),
        }
    rag = {
        f.stem: {r["id"]: r["right"] for r in lines(f)}
        for f in sorted((ROOT / "examples/handbook/answers").glob("*.jsonl"))
    }
    agents = {
        f.stem: {r["id"]: r["solved"] for r in lines(f)} for f in sorted((ROOT / "examples/nightshift").glob("*.jsonl"))
    }
    summary = {
        "sizes": {name: len(in_set(items, name)) for name in ("twins", "lies", "ragtruth")},
        "judges": judges,
        "numberCheck": number_check(items),
        "rag": versions(rag),
        "agents": versions(agents),
        "casesNeeded": {f"{drop:.0%}": stats.cases_needed(drop, 0.2) for drop in (0.02, 0.05, 0.1, 0.15, 0.2)},
    }
    (ROOT / "results/summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "judges"}, indent=1))
    for name, j in judges.items():
        t, r, w = j["twins"], j["ragtruth"], j["products"]["ways"]
        print(f"{name:<26} twins {t['balanced']:.2f}  people {r['balanced']:.2f} (tuned {r['tuned']:.2f})", end="  ")
        print("  ".join(f"{way} {v['miss']:.3f}/{v['holds']:.0%}" for way, v in w.items()))


if __name__ == "__main__":
    main()
