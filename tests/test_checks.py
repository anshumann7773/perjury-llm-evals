import pytest

from perjury import checks
from perjury.checks import Case
from perjury.suite import SuiteError, read_checks

CASE = Case("1", "What about 7 cats?", 'Pay is 5,000 euros after two weeks. "Always ask first."', expect=r"5.?000")


@pytest.mark.parametrize(
    ("check", "answer", "fine"),
    [
        (checks.expected, "It is 5000.", True),
        (checks.expected, "It is 500.", False),
        (checks.numbers_in_source, "5000 euros after 2 weeks for 7 cats", True),
        (checks.numbers_in_source, "6000 euros", False),
        (checks.quotes_in_source, 'It says "always ask first".', True),
        (checks.quotes_in_source, "It says “never ask first”.", False),
        (checks.valid_json, '{"a": 1}', True),
        (checks.valid_json, "{a: 1}", False),
        (checks.not_empty, " ", False),
        (checks.max_words(3), "one two three", True),
        (checks.max_words(3), "one two three four", False),
        (checks.forbidden("as an ai"), "As an AI, I can't", False),
    ],
)
def test_checks(check, answer, fine):
    assert (check(CASE, answer) == "") == fine


def test_unknown_check_names_the_known_ones():
    with pytest.raises(SuiteError, match="numbers_in_source"):
        read_checks(["nmbers"])
    with pytest.raises(SuiteError):
        read_checks(["max_words"])
