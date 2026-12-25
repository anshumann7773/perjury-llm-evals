"""Checks that need no AI: fast, free, and the same every time.

Each takes a case and the answer to it, and returns the problem it found, or an empty string.
"""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

Check = Callable[["Case", str], str]

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12",
}  # fmt: skip


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    source: str = ""
    expect: str = ""
    """A pattern the answer has to contain."""
    answer: str = ""
    """An answer known to be right. `perjury lies` damages it."""
    tags: tuple[str, ...] = field(default=())


def expected(case: Case, answer: str) -> str:
    """The answer contains the pattern written with the case."""
    if not case.expect or re.search(case.expect, answer, re.IGNORECASE):
        return ""
    return f"does not contain {case.expect!r}"


def numbers_in_source(case: Case, answer: str) -> str:
    """Every number in the answer also stands in the source or the question."""
    known = _numbers(f"{case.source} {case.question}")
    made_up = [n for n in NUMBER.findall(answer) if not _numbers(n) <= known]
    return f"not in the source: {', '.join(made_up)}" if made_up else ""


def quotes_in_source(case: Case, answer: str) -> str:
    """Whatever the answer puts in quotation marks is copied word for word."""
    source = _plain(case.source)
    made_up = [q for q in re.findall(r"[\"“]([^\"“”]{3,})[\"”]", answer) if _plain(q) not in source]
    return f"not a real quote: {made_up[0]!r}" if made_up else ""


def valid_json(case: Case, answer: str) -> str:
    try:
        json.loads(answer)
    except json.JSONDecodeError as error:
        return f"not valid JSON: {error}"
    return ""


def not_empty(case: Case, answer: str) -> str:
    return "" if answer.strip() else "no answer"


def max_words(limit: int) -> Check:
    def check(case: Case, answer: str) -> str:
        count = len(answer.split())
        return f"{count} words, the limit is {limit}" if count > limit else ""

    return check


def forbidden(pattern: str) -> Check:
    wanted = re.compile(pattern, re.IGNORECASE)

    def check(case: Case, answer: str) -> str:
        found = wanted.search(answer)
        return f"contains {found[0]!r}" if found else ""

    return check


PLAIN: dict[str, Check] = {
    "expected": expected,
    "numbers_in_source": numbers_in_source,
    "quotes_in_source": quotes_in_source,
    "valid_json": valid_json,
    "not_empty": not_empty,
}
WITH_VALUE: dict[str, Callable[..., Check]] = {"max_words": max_words, "forbidden": forbidden}


def _numbers(text: str) -> set[str]:
    """Numbers in one spelling: 5,000 is 5000, two is 2, 03 is 3."""
    found = set()
    for number in NUMBER.findall(text):
        number = re.sub(r",(?=\d{3}\b)", "", number)
        found.add(number.lstrip("0") or "0")
    return found | {WORDS[w] for w in re.findall(r"[a-z]+", text.lower()) if w in WORDS}


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))
