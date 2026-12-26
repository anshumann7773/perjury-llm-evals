"""The `perjury` command."""

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from perjury import stats
from perjury.compare import compare
from perjury.label import serve
from perjury.models import ModelError
from perjury.report import write_report
from perjury.run import JUDGE, Row, load, rate, run, save
from perjury.suite import Suite, SuiteError
from perjury.trial import LABELS, Labels, LieTest, lie_test, sample, trial


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perjury", description="Test an AI product, and the judge that tests it.")
    parser.add_argument("--suite", type=Path, default=Path("perjury.yaml"), help="default: perjury.yaml")
    commands = parser.add_subparsers(dest="command", required=True)

    one = commands.add_parser("run", help="ask every question and check the answers")
    one.add_argument("name", help="a name for this run, such as main or new-prompt")
    one.add_argument("--answers", type=Path, metavar="FILE", help="check these recorded answers instead of asking")
    one.add_argument("--workers", type=int, default=4, help="questions asked at the same time")
    one.set_defaults(do=do_run)

    one = commands.add_parser("compare", help="did the new version get worse? exits with 1 if it did")
    one.add_argument("before")
    one.add_argument("after")
    one.set_defaults(do=do_compare)

    one = commands.add_parser("label", help="read answers yourself, in the browser")
    one.add_argument("name")
    one.add_argument("--count", type=int, default=50)
    one.add_argument("--port", type=int, default=8321)
    one.set_defaults(do=do_label)

    one = commands.add_parser("trial", help="compare the judge with your labels")
    one.add_argument("name")
    one.set_defaults(do=do_trial)

    one = commands.add_parser("lies", help="plant lies in right answers and see which checks notice")
    one.add_argument("--least", type=float, metavar="SHARE", help="exit with 1 if fewer lies are caught, e.g. 0.9")
    one.set_defaults(do=do_lies)

    one = commands.add_parser("report", help="write a page with every answer and verdict")
    one.add_argument("name")
    one.add_argument("--against", metavar="NAME", help="also show what changed since this run")
    one.set_defaults(do=do_report)

    args = parser.parse_args(argv)
    try:
        return args.do(Suite.load(args.suite), args)
    except (SuiteError, ModelError) as problem:
        print(f"perjury: {problem}", file=sys.stderr)
        return 2


def run_file(suite: Suite, name: str) -> Path:
    if not re.fullmatch(r"[\w.-]+", name):
        raise SuiteError(f"{name!r} can't be a run name, use letters, digits, dots and dashes")
    return suite.store / "runs" / f"{name}.jsonl"


def read_run(suite: Suite, name: str) -> list[Row]:
    file = run_file(suite, name)
    if not file.exists():
        there = ", ".join(sorted(f.stem for f in file.parent.glob("*.jsonl"))) or "none yet"
        raise SuiteError(f"there is no run called {name!r}. Runs: {there}")
    return load(file)


def do_run(suite: Suite, args: argparse.Namespace) -> int:
    file = run_file(suite, args.name)
    total, done = len(suite.cases) * suite.repeat, 0

    def watch(row: Row) -> None:
        nonlocal done
        done += 1
        if sys.stderr.isatty():
            print(f"\r{done}/{total}", end="", file=sys.stderr, flush=True)

    rows = rate(suite, args.answers, args.workers) if args.answers else run(suite, args.workers, watch)
    if sys.stderr.isatty():
        print("\r", end="", file=sys.stderr)
    save(rows, file)
    cases = len({row.case for row in rows})
    print(f"{args.name}: {cases} questions" + (f", {len(rows) // cases} times each" if len(rows) > cases else ""))
    for name in rows[0].results if rows else []:
        passed = [row.results[name].passed for row in rows]
        print(f"  {name:<20}{stats.share(sum(passed) * cases / len(rows), cases)}")
    if errors := [row for row in rows if row.error]:
        print(f"  the system failed on {len(errors)}, the first time with: {errors[0].error}")
    if suite.judge:
        print(f"The judge is a model too. Check it with: perjury label {args.name}, then perjury trial {args.name}")
    return 0


def do_compare(suite: Suite, args: argparse.Namespace) -> int:
    results = compare(read_run(suite, args.before), read_run(suite, args.after))
    if not results:
        raise SuiteError("the two runs have no check and question in common")
    print(f"{'':<20}{args.before:>10}{args.after:>12}   change (95% sure)          verdict")
    for r in results:
        d = r.change.difference
        span = f"{d.value:+.0%} ({d.low:+.0%} to {d.high:+.0%})"
        print(f"{r.check:<20}{r.before.value:>10.0%}{r.after.value:>12.0%}   {span:<27}{r.verdict}, p = {r.p:.2g}")
    if len(results) > 1:
        print(f"The p-values are corrected for comparing {len(results)} checks at once, the ranges are not.")
    for r in results:
        if r.verdict == "can't tell":
            print(f"{r.check}: this many questions can only show a change of {r.change.visible:.0%} or more")
        if r.broken:
            print(f"{r.check} broke on: {', '.join(r.broken[:10])}{' ...' if len(r.broken) > 10 else ''}")
    return int(any(r.verdict == "worse" for r in results))


def do_label(suite: Suite, args: argparse.Namespace) -> int:
    rows = sample(read_run(suite, args.name), args.count)
    serve(suite, rows, Labels(suite.folder / LABELS), args.port)
    return 0


def do_trial(suite: Suite, args: argparse.Namespace) -> int:
    result = trial(read_run(suite, args.name), Labels(suite.folder / LABELS))
    a = result.agreement
    print(f"The judge against {a.good + a.bad} human labels")
    print(f"  passes good answers   {a.passes_good if a.good else 'unknown, none of the labelled answers is good'}")
    print(f"  catches bad answers   {a.catches_bad if a.bad else 'unknown, none of the labelled answers is bad'}")
    print(f"  kappa                 {a.kappa:.2f}  (0 is guessing, 1 is full agreement)")
    print(f"Share of good answers in {args.name}")
    print(f"  the judge says        {result.judge_says}")
    print(f"  your labels alone     {result.labels_alone}")
    print(f"  both together         {result.people_would_say}")
    for row in result.disagreements[:5]:
        said = "good" if row.results[JUDGE].passed else "bad"
        print(f"  the judge called this {said}, you didn't: {' '.join(row.answer.split())[:100]}")
    return 0


def do_lies(suite: Suite, args: argparse.Namespace) -> int:
    result = lie_test(suite)
    print_lies(result)
    caught = 1 - len(result.missed()) / len(result.planted) if result.planted else 0.0
    print(f"{caught:.0%} of the lies were caught by at least one check")
    for lie in result.missed()[:5]:
        print(f"  nobody noticed ({lie.kind}): {lie.text[:110]}")
    return int(args.least is not None and caught < args.least)


def print_lies(result: LieTest) -> None:
    width = max(12, *(len(name) + 2 for name in result.checks))
    print(f"{'lies caught':<16}{'planted':>8}" + "".join(f"{name:>{width}}" for name in result.checks))
    for kind in result.kinds():
        count = sum(p.kind == kind for p in result.planted)
        shares = "".join(f"{result.caught(name, kind).value:>{width}.0%}" for name in result.checks)
        print(f"{kind:<16}{count:>8}{shares}")
    alarms = "".join(f"{result.false_alarms[name].value:>{width}.0%}" for name in result.checks)
    print(f"{'false alarms':<16}{'':>8}{alarms}")


def do_report(suite: Suite, args: argparse.Namespace) -> int:
    before = read_run(suite, args.against) if args.against else None
    file = suite.store / f"{args.name}.html"
    write_report(file, suite, args.name, read_run(suite, args.name), args.against, before)
    print(file)
    return 0


if __name__ == "__main__":
    sys.exit(main())
