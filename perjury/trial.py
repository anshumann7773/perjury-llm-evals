"""Put the judge on trial: how often does it agree with people, and what do its verdicts hide?"""

import json
import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from perjury import stats
from perjury.lies import plant
from perjury.run import JUDGE, Row, check
from perjury.suite import Suite, SuiteError, read_lines

LABELS = "labels.jsonl"


class Labels:
    """What people said about answers. Kept by answer text, so a label survives into the next run."""

    def __init__(self, file: Path):
        self.file = file
        self.good = {(r["case"], r["answer"]): r["good"] for r in read_lines(file)} if file.exists() else {}

    def get(self, row: Row) -> bool | None:
        return self.good.get((row.case, row.answer))

    def add(self, case: str, answer: str, good: bool) -> None:
        self.good[case, answer] = good
        with self.file.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"case": case, "answer": answer, "good": good}, ensure_ascii=False) + "\n")


def sample(rows: list[Row], count: int, seed: int = 0) -> list[Row]:
    """The answers to read. The same ones each time, and chosen blindly: picking the interesting
    ones would make every number that rests on the labels wrong."""
    unique = {(row.case, row.answer): row for row in rows if row.answer.strip()}
    order = random.Random(seed).sample(sorted(unique), len(unique))
    return [unique[key] for key in order[:count]]


def blindly_read(rows: list[Row], labels: Labels) -> set[tuple[str, str]]:
    """The labelled answers that count as a random sample: the start of the order that `sample` draws.

    Labels from an earlier run also fit this one where the answer stayed the same. Those answers are
    not a random choice, so they only count where the draw reaches them. One in ten may be skipped.
    """
    order = [(row.case, row.answer) for row in sample(rows, len(rows))]
    read, end = 0, 0
    for i, key in enumerate(order, 1):
        read += key in labels.good
        if read >= 0.9 * i:
            end = i
    return {key for key in order[:end] if key in labels.good}


@dataclass(frozen=True)
class Trial:
    agreement: stats.Agreement
    judge_says: stats.Estimate
    people_would_say: stats.Estimate
    labels_alone: stats.Estimate
    disagreements: list[Row]


def trial(rows: list[Row], labels: Labels) -> Trial:
    judged = [row for row in rows if JUDGE in row.results]
    if not judged:
        raise SuiteError("this run has no judge verdicts, add a 'judge' to the suite")
    counted = blindly_read(judged, labels)
    seen = [row for row in judged if (row.case, row.answer) in counted]
    if len(seen) < 10:
        raise SuiteError(f"only {len(seen)} answers of this run have a human label, 10 is the least and 50 is better")
    people = [bool(labels.get(row)) for row in seen]
    judge = [row.results[JUDGE].passed for row in seen]
    rest = [row for row in judged if (row.case, row.answer) not in counted]
    return Trial(
        agreement=stats.Agreement.of(people, judge),
        judge_says=stats.share(sum(r.results[JUDGE].passed for r in judged), len(judged)),
        people_would_say=stats.helped_share(people, [_score(r) for r in seen], [_score(r) for r in rest]),
        labels_alone=stats.share(sum(people), len(people)),
        disagreements=[row for row, p, j in zip(seen, people, judge) if p != j],
    )


def _score(row: Row) -> float:
    result = row.results[JUDGE]
    return result.score if result.score is not None else float(result.passed)


@dataclass(frozen=True)
class Planted:
    kind: str
    case: str
    text: str
    was: str
    now: str
    caught_by: list[str]


@dataclass(frozen=True)
class LieTest:
    checks: list[str]
    planted: list[Planted]
    false_alarms: dict[str, stats.Estimate]
    """How often each check objects to the true answers. A check that objects to everything catches every lie."""

    def caught(self, check: str, kind: str | None = None) -> stats.Estimate:
        lies = [p for p in self.planted if kind in (None, p.kind)]
        return stats.share(sum(check in p.caught_by for p in lies), len(lies))

    def kinds(self) -> list[str]:
        return list(Counter(p.kind for p in self.planted))

    def missed(self) -> list[Planted]:
        return [p for p in self.planted if not p.caught_by]


def lie_test(suite: Suite) -> LieTest:
    cases = [case for case in suite.cases if case.answer]
    if not cases:
        raise SuiteError("planting lies needs cases with a known right 'answer'")
    alarms: Counter[str] = Counter()
    names: list[str] = []
    planted = []
    for i, case in enumerate(cases):
        truth = check(suite, case, case.answer)
        names = list(truth)
        alarms.update(name for name, result in truth.items() if not result.passed)
        # A sentence that is true for another question, and that this source doesn't mention.
        other = cases[(i + len(cases) // 2) % len(cases)] if len(cases) > 1 else None
        for lie in plant(case.answer, case.source, seed=case.id, unrelated=other.answer if other else None):
            caught = [name for name, result in check(suite, case, lie.text).items() if not result.passed]
            planted.append(Planted(lie.kind, case.id, lie.text, lie.was, lie.now, caught))
    return LieTest(names, planted, {name: stats.share(alarms[name], len(cases)) for name in names})
