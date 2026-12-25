import json
from pathlib import Path

import pytest

from perjury.lies import NUMBER, plant

SOURCE = "Report injuries to Compass within 24 hours. The office in Berlin opens at 8:30. At most 12 people fit."


def lies(answer, **more):
    return {lie.kind: lie for lie in plant(answer, SOURCE, **more)}


def test_number_is_new():
    lie = lies("Report it within 24 hours.")["number"]
    assert lie.was == "24"
    assert lie.now not in ("24", "12", "8:30")


def test_times_keep_their_shape():
    assert lies("It opens at 8:30.")["number"].now == "9:30"


def test_yes_and_no_follow_the_sentence():
    assert lies("Yes, you must report it.")["opposite"].text == "No, you need not report it."


def test_other_kinds():
    assert lies("Within 24 hours.")["unit"].text == "Within 24 days."
    assert lies("At least 2, but at most 12.")["limit"].now == "at least"
    assert lies("Tell the people at Compass.")["name"].now == "Berlin"
    assert lies("It happens in May.")["name"].now == "June"


def test_no_lie_is_better_than_a_bad_one():
    assert plant("Nothing here fits.", SOURCE) == []


def test_unrelated_sentence_is_added():
    assert lies("True.", unrelated="Cats sleep.")["extra"].text == "True. Cats sleep."


def test_same_seed_same_lies():
    assert plant("Compass, 24 hours.", SOURCE, seed="7") == plant("Compass, 24 hours.", SOURCE, seed="7")


@pytest.mark.parametrize("line", Path("examples/handbook/cases.jsonl").read_text("utf-8").splitlines()[::10])
def test_every_lie_changes_the_answer(line):
    case = json.loads(line)
    for lie in plant(case["answer"], case["source"], seed=case["id"]):
        assert lie.text != case["answer"]
        assert lie.now in lie.text
        if lie.kind == "number":
            assert lie.now not in NUMBER.findall(case["source"])
