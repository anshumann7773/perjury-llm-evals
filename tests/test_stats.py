import random
from math import comb, isclose

import pytest

from perjury import stats
from perjury.stats import Agreement


def test_share_is_never_certain():
    assert stats.share(20, 20).low == pytest.approx(0.839, abs=0.001)
    assert stats.share(0, 0).high == 1


def test_sign_flip_equals_mcnemar_with_one_repeat():
    fixed, broken = 3, 11
    exact = 2 * sum(comb(14, k) for k in range(fixed + 1)) / 2**14
    assert isclose(stats.sign_flip([1] * fixed + [-1] * broken + [0] * 50), exact)


def test_nothing_changed_is_not_proof_of_nothing():
    same = [[True]] * 20
    change = stats.paired(same, same)
    assert change.p == 1
    assert change.difference.low < 0 < change.difference.high


def test_paired_counts_and_direction():
    before = [[True, True]] * 10
    after = [[True, False]] * 6 + [[True, True]] * 4
    change = stats.paired(before, after)
    assert (change.fixed, change.broken) == (0, 6)
    assert change.difference.value == pytest.approx(-0.3)
    assert change.p == pytest.approx(2 / 2**6)


def test_paired_refuses_uneven_input():
    with pytest.raises(ValueError):
        stats.paired([[True]], [[True, False]])


def test_holm():
    assert stats.holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_smaller_drops_need_more_cases():
    assert stats.cases_needed(0.10, 0.2) == 155
    assert stats.cases_needed(0.05, 0.2) > 4 * 150


def test_agreement():
    people = [True] * 8 + [False] * 2
    always_yes = Agreement.of(people, [True] * 10)
    assert always_yes.balanced == 0.5
    assert always_yes.kappa == 0
    assert Agreement.of(people, people).kappa == 1


def test_correction_undoes_known_errors():
    # 70% good answers, seen by a judge that passes 90% of good ones and 40% of bad ones
    trial = Agreement(good_passed=900, good=1000, bad_caught=600, bad=1000)
    assert stats.corrected_share(7500, 10000, trial).value == pytest.approx(0.7, abs=0.01)


def test_a_coin_flip_judge_gets_no_correction():
    assert stats.corrected_share(50, 100, Agreement(50, 100, 50, 100)) is None


@pytest.mark.parametrize("truth", [0.6, 0.9])
@pytest.mark.parametrize("skill", [0.5, 0.9])
def test_intervals_hold_the_truth_about_95_times_in_100(truth, skill):
    rng = random.Random(1)

    def judged(good):
        return good if rng.random() < skill else rng.random() < 0.5

    hits, rounds = 0, 600
    for _ in range(rounds):
        people = [rng.random() < truth for _ in range(60)]
        judge = [judged(p) for p in people]
        rest = [judged(rng.random() < truth) for _ in range(300)]
        found = stats.helped_share(people, judge, rest)
        hits += found.low <= truth <= found.high
    assert hits / rounds > 0.92
