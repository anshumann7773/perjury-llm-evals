"""Put every question to the system, check each answer, and write everything down."""

import json
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

from perjury.checks import Case
from perjury.suite import Suite, SuiteError, read_lines

JUDGE = "judge"


@dataclass(frozen=True)
class Result:
    passed: bool
    why: str = ""
    score: float | None = None


@dataclass(frozen=True)
class Row:
    case: str
    repeat: int
    answer: str
    seconds: float
    error: str = ""
    results: dict[str, Result] = field(default_factory=dict)


def run(suite: Suite, workers: int = 4, watch: Callable[[Row], None] = lambda row: None) -> list[Row]:
    if suite.ask is None:
        raise SuiteError("the suite names no 'system'. Add one, or give recorded answers with --answers")
    jobs = [(case, repeat) for case in suite.cases for repeat in range(suite.repeat)]

    def one(job: tuple[Case, int]) -> Row:
        case, repeat = job
        start = time.perf_counter()
        try:
            answer, error = suite.ask(case), ""
        except Exception as problem:  # A crash of the system under test is a result, not the end of the run
            answer, error = "", str(problem) or type(problem).__name__
        seconds = time.perf_counter() - start
        results = no_answer(suite, error) if error else check(suite, case, answer)
        row = Row(case.id, repeat, answer, round(seconds, 3), error, results)
        watch(row)
        return row

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, jobs))


def rate(suite: Suite, file: Path, workers: int = 4) -> list[Row]:
    """Check answers that were written down earlier. Questions without one are left out."""
    cases = {case.id: case for case in suite.cases}
    written = read_lines(file)
    if strange := [str(row.get("id")) for row in written if str(row.get("id")) not in cases or "answer" not in row]:
        raise SuiteError(f"{file.name}: no such question, or no answer, for id {', '.join(strange[:5])}")

    def one(row: dict) -> Row:
        case = cases[str(row["id"])]
        return Row(case.id, 0, row["answer"], row.get("seconds", 0.0), "", check(suite, case, row["answer"]))

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, written))


def no_answer(suite: Suite, error: str) -> dict[str, Result]:
    """A crash fails every check. An empty answer would pass those that only look for bad content."""
    failed = Result(False, f"the system failed: {error}")
    return {name: failed for name in (*suite.checks, *([JUDGE] if suite.judge else []))}


def check(suite: Suite, case: Case, answer: str) -> dict[str, Result]:
    results = {}
    for name, find_problem in suite.checks.items():
        problem = find_problem(case, answer)
        results[name] = Result(not problem, problem)
    if suite.judge:
        if answer.strip():
            verdict = suite.judge(case.question, answer, case.source)
            results[JUDGE] = Result(verdict.passed, score=round(verdict.score, 4))
        else:
            results[JUDGE] = Result(False, "no answer", 0.0)
    return results


def save(rows: Iterable[Row], file: Path) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps(asdict(row), ensure_ascii=False) + "\n" for row in rows), "utf-8")


def load(file: Path) -> list[Row]:
    return [
        Row(**{**row, "results": {name: Result(**r) for name, r in row["results"].items()}}) for row in read_lines(file)
    ]


def by_case(rows: list[Row], check: str) -> dict[str, list[bool]]:
    found: dict[str, list[bool]] = {}
    for row in rows:
        if check in row.results:
            found.setdefault(row.case, []).append(row.results[check].passed)
    return found
