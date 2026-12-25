"""The arithmetic behind every verdict. No dependencies, so each formula can be read here."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil, sqrt

Z = 1.959964  # 95% confidence
Z_POWER = 0.841621  # 80% chance of noticing a real change


@dataclass(frozen=True)
class Estimate:
    value: float
    low: float
    high: float

    def __str__(self) -> str:
        return f"{self.value:.0%} ({self.low:.0%} to {self.high:.0%})"


def _estimate(value: float, half: float, floor: float = 0.0) -> Estimate:
    def clip(x: float) -> float:
        return min(1.0, max(floor, x))

    return Estimate(clip(value), clip(value - half), clip(value + half))


def share(passed: float, total: int) -> Estimate:
    """A pass rate with its Wilson interval, which stays honest at 0% and 100%."""
    if not total:
        return Estimate(0.0, 0.0, 1.0)
    p = passed / total
    middle = (p + Z**2 / (2 * total)) / (1 + Z**2 / total)
    half = Z * sqrt(p * (1 - p) / total + Z**2 / (4 * total**2)) / (1 + Z**2 / total)
    return Estimate(p, max(0.0, middle - half), min(1.0, middle + half))


@dataclass(frozen=True)
class Change:
    difference: Estimate
    p: float
    fixed: int
    broken: int
    visible: float
    """The smallest change that this many cases would notice four times out of five."""


def paired(before: Sequence[Sequence[bool]], after: Sequence[Sequence[bool]]) -> Change:
    """Compare two versions on the same cases. Each case holds one result per repeat.

    The p-value is an exact sign-flip test: if the versions were equally good, each case's
    difference could just as well have had the other sign. With one repeat this is McNemar's test.
    """
    repeats = {len(r) for r in (*before, *after)}
    if len(before) != len(after) or len(repeats) != 1:
        raise ValueError("both versions need the same cases, each with the same number of repeats")
    repeat = repeats.pop()
    steps = [sum(new) - sum(old) for old, new in zip(before, after)]
    n = len(steps)

    # Agresti and Min: two imaginary cases keep the interval from collapsing when nothing changed.
    shares = [s / repeat for s in steps]
    middle = sum(shares) / (n + 2)
    spread = (sum(s * s for s in shares) + 1) / (n + 2) - middle**2
    return Change(
        difference=Estimate(sum(shares) / n, *_ends(middle, Z * sqrt(spread / (n + 2)))),
        p=sign_flip(steps),
        fixed=sum(s > 0 for s in steps),
        broken=sum(s < 0 for s in steps),
        visible=min(1.0, (Z + Z_POWER) * sqrt(spread / n)),
    )


def _ends(middle: float, half: float) -> tuple[float, float]:
    return max(-1.0, middle - half), min(1.0, middle + half)


def sign_flip(steps: Sequence[int]) -> float:
    """Chance of a total at least this far from zero if every step had a random sign."""
    odds = {0: 1.0}
    for step in filter(None, steps):
        grown: dict[int, float] = {}
        for total, chance in odds.items():
            for new in (total + step, total - step):
                grown[new] = grown.get(new, 0.0) + chance / 2
        odds = grown
    seen = abs(sum(steps))
    return min(1.0, sum(chance for total, chance in odds.items() if abs(total) >= seen))


def holm(p_values: dict[str, float]) -> dict[str, float]:
    """Correct for asking several questions at once: twenty checks would find one 'change' by luck."""
    corrected, highest = {}, 0.0
    for i, (name, p) in enumerate(sorted(p_values.items(), key=lambda item: item[1])):
        highest = max(highest, min(1.0, p * (len(p_values) - i)))
        corrected[name] = highest
    return corrected


def cases_needed(drop: float, disagreement: float) -> int:
    """How many cases it takes to notice a drop, when `disagreement` of them flip either way."""
    disagreement = max(disagreement, drop)
    return ceil((Z * sqrt(disagreement) + Z_POWER * sqrt(disagreement - drop**2)) ** 2 / drop**2)


@dataclass(frozen=True)
class Agreement:
    """How a judge's verdicts compare with people's, on the same answers."""

    good_passed: int
    good: int
    bad_caught: int
    bad: int

    @classmethod
    def of(cls, people: Sequence[bool], judge: Sequence[bool]) -> "Agreement":
        pairs = list(zip(people, judge))
        return cls(
            good_passed=sum(p and j for p, j in pairs),
            good=sum(people),
            bad_caught=sum(not p and not j for p, j in pairs),
            bad=len(pairs) - sum(people),
        )

    @property
    def passes_good(self) -> Estimate:
        return share(self.good_passed, self.good)

    @property
    def catches_bad(self) -> Estimate:
        return share(self.bad_caught, self.bad)

    @property
    def balanced(self) -> float:
        """0.5 is a coin flip, 1 is a perfect judge, whatever the mix of good and bad answers."""
        return (self.passes_good.value + self.catches_bad.value) / 2

    @property
    def kappa(self) -> float:
        """Agreement beyond what guessing with the same habits would give."""
        n = self.good + self.bad
        passed = self.good_passed + self.bad - self.bad_caught
        seen = (self.good_passed + self.bad_caught) / n
        luck = (self.good * passed + self.bad * (n - passed)) / n**2
        return (seen - luck) / (1 - luck) if luck < 1 else 0.0


def corrected_share(judge_passed: int, judged: int, trial: Agreement) -> Estimate | None:
    """The pass rate people would give, worked out from the judge's known error rates.

    Rogan and Gladen 1978, with the interval of Lee et al. 2025 (arXiv 2511.21140). Holds when the
    judge errs as often here as in the trial. None if the judge is no better than a coin.
    """
    n = judged + Z**2
    p = (judge_passed + Z**2 / 2) / n
    q1 = (trial.good_passed + 1) / (trial.good + 2)
    q0 = (trial.bad_caught + 1) / (trial.bad + 2)
    skill = q0 + q1 - 1
    if skill <= 0.05:
        return None
    value = min(1.0, max(0.0, (p + q0 - 1) / skill))
    v1 = q1 * (1 - q1) / (trial.good + 2)
    v0 = q0 * (1 - q0) / (trial.bad + 2)
    spread = p * (1 - p) / n + (1 - value) ** 2 * v0 + value**2 * v1
    return _estimate(value, Z * sqrt(spread) / skill)


def helped_share(people: Sequence[bool], judge: Sequence[float], judge_elsewhere: Sequence[float]) -> Estimate:
    """The pass rate from a few human labels, sharpened by a judge that read everything.

    Prediction-powered inference with a tuned weight (Angelopoulos et al. 2023, arXiv 2311.01453).
    The labelled answers must be a random sample of the same product's answers. A useless judge
    gets a weight near zero, and what remains is the human labels alone.
    """
    n, m = len(people), len(judge_elsewhere)
    mean_people, mean_judge = sum(people) / n, sum(judge) / n
    everything = [*judge, *judge_elsewhere]
    middle = sum(everything) / len(everything)
    spread = sum((j - middle) ** 2 for j in everything) / len(everything)
    together = sum((p - mean_people) * (j - mean_judge) for p, j in zip(people, judge)) / n
    weight = min(1.0, max(0.0, together / (spread * (1 + n / m)))) if m and spread else 0.0

    elsewhere = sum(judge_elsewhere) / m if m else mean_judge
    value = mean_people + weight * (elsewhere - mean_judge)
    # Two imaginary successes and failures, for the same reason as in `paired`.
    left = [p - weight * j for p, j in zip(people, judge)]
    centre = sum(left) / n
    residual = (sum((x - centre) ** 2 for x in left) + 1) / (n + 4)
    variance = residual / (n + 4) + (weight**2 * spread / m if m else 0)
    return _estimate(value, Z * sqrt(variance))
