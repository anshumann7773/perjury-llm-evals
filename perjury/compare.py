"""Is the new version really worse, or was it luck?"""

from dataclasses import dataclass

from perjury import stats
from perjury.run import Row, by_case

SURE = 0.05


@dataclass(frozen=True)
class Comparison:
    check: str
    before: stats.Estimate
    after: stats.Estimate
    change: stats.Change
    p: float
    """Corrected for the number of checks compared."""
    broken: list[str]
    fixed: list[str]

    @property
    def verdict(self) -> str:
        if self.p < SURE:
            return "worse" if self.change.difference.value < 0 else "better"
        return "can't tell"


def compare(before: list[Row], after: list[Row]) -> list[Comparison]:
    """One comparison per check that both runs have, on the cases that both runs have."""
    names = [n for n in before[0].results if n in after[0].results] if before and after else []
    parts = {}
    for name in names:
        old, new = by_case(before, name), by_case(after, name)
        shared = [case for case in old if case in new]
        repeats = min((min(len(old[c]), len(new[c])) for c in shared), default=0)
        if repeats:
            parts[name] = {c: (old[c][:repeats], new[c][:repeats]) for c in shared}
    changes = {n: stats.paired(*zip(*pairs.values())) for n, pairs in parts.items()}
    corrected = stats.holm({n: c.p for n, c in changes.items()})
    return [
        Comparison(
            check=name,
            before=_share([old for old, _ in pairs.values()]),
            after=_share([new for _, new in pairs.values()]),
            change=changes[name],
            p=corrected[name],
            broken=[c for c, (old, new) in pairs.items() if sum(new) < sum(old)],
            fixed=[c for c, (old, new) in pairs.items() if sum(new) > sum(old)],
        )
        for name, pairs in parts.items()
    ]


def _share(cases: list[list[bool]]) -> stats.Estimate:
    """Repeats of one question are not new evidence, so the interval counts questions."""
    return stats.share(sum(sum(c) / len(c) for c in cases), len(cases))
