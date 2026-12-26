"""One HTML file with every answer and verdict. It opens without a server and can be sent around."""

import json
from importlib import resources
from pathlib import Path

from perjury import stats
from perjury.compare import compare
from perjury.run import JUDGE, Row
from perjury.suite import Suite, SuiteError
from perjury.trial import LABELS, Labels, trial


def write_report(
    file: Path,
    suite: Suite,
    name: str,
    rows: list[Row],
    against: str | None = None,
    before: list[Row] | None = None,
) -> None:
    labels = Labels(suite.folder / LABELS)
    cases = {case.id: case for case in suite.cases}
    checks = list(rows[0].results) if rows else []
    data = {
        "name": name,
        "against": against,
        "checks": [_check(check, rows) for check in checks],
        "changes": [_change(c) for c in compare(before, rows)] if before else [],
        "trial": _trial(rows, labels) if JUDGE in checks else None,
        "rows": [
            {
                "case": row.case,
                "question": cases[row.case].question,
                "source": cases[row.case].source,
                "answer": row.answer,
                "error": row.error,
                "seconds": row.seconds,
                "label": labels.get(row),
                "results": {n: [r.passed, r.why, r.score] for n, r in row.results.items()},
            }
            for row in rows
            if row.case in cases
        ],
    }
    page = resources.files("perjury").joinpath("report.html").read_text("utf-8")
    # "</script>" inside an answer would end the script early.
    text = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(page.replace("/*DATA*/null", text), "utf-8")


def _check(name: str, rows: list[Row]) -> dict:
    passed, cases = sum(row.results[name].passed for row in rows), len({row.case for row in rows})
    return {"name": name, **_span(stats.share(passed * cases / len(rows), cases))}


def _change(c) -> dict:
    return {
        "check": c.check, "verdict": c.verdict, "p": c.p, "broken": c.broken, "fixed": c.fixed,
        "visible": c.change.visible, "before": c.before.value, "after": c.after.value, **_span(c.change.difference),
    }  # fmt: skip


def _trial(rows: list[Row], labels: Labels) -> dict | None:
    try:
        found = trial(rows, labels)
    except SuiteError:  # Too few labels: the page then says how to add some
        return None
    a = found.agreement
    return {
        "labels": a.good + a.bad,
        "kappa": a.kappa,
        "passesGood": _span(a.passes_good) if a.good else None,
        "catchesBad": _span(a.catches_bad) if a.bad else None,
        "judgeSays": _span(found.judge_says),
        "peopleWouldSay": _span(found.people_would_say),
    }


def _span(e: stats.Estimate) -> dict:
    return {"value": round(e.value, 4), "low": round(e.low, 4), "high": round(e.high, 4)}
