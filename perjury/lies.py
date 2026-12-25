"""Plant known lies in answers that are true, to see which checks notice.

Every change is made by a rule, not by a model, so the right verdict is known for certain
and the same lies come out every time.
"""

import random
import re
from collections.abc import Callable
from dataclasses import dataclass

NUMBER = re.compile(r"(?<![\w.,:#-])[1-9]\d*(?:[.,:]\d+)*(?![\w-])")
# Only names in the middle of a sentence: at its start, any word has a capital letter.
NAME = re.compile(r"(?<=[a-z,] )(?:[A-Z][a-z]+|[A-Z]{2,})(?: (?:[A-Z][a-z]+|[A-Z]{2,}))*\b(?![:|@])")
CALENDAR = [
    [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
    ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
]  # fmt: skip
UNITS = {
    "seconds": "minutes", "minutes": "hours", "hours": "days", "days": "weeks", "weeks": "months",
    "months": "years", "second": "minute", "minute": "hour", "hour": "day", "day": "week",
    "week": "month", "month": "quarter", "daily": "weekly", "weekly": "monthly", "monthly": "yearly",
}  # fmt: skip
TURNS = [
    ("does not", "does"), ("do not", "do"), ("did not", "did"), ("is not", "is"), ("are not", "are"),
    ("was not", "was"), ("were not", "were"), ("cannot", "can"), ("must not", "must"), ("never", "always"),
    ("must", "need not"), ("can", "cannot"), ("should", "should not"), ("will", "will not"),
    ("has to", "does not have to"), ("have to", "do not have to"), ("are", "are not"), ("is", "is not"),
]  # fmt: skip
LIMITS = {
    "at least": "at most", "at most": "at least", "up to": "more than", "more than": "less than",
    "less than": "more than", "before": "after", "after": "before", "minimum": "maximum",
    "maximum": "minimum", "first": "last", "last": "first", "all": "only some", "every": "not every",
    "without": "with",
}  # fmt: skip


@dataclass(frozen=True)
class Lie:
    kind: str
    text: str
    was: str
    now: str


def number(answer: str, source: str, rng: random.Random) -> Lie | None:
    """10 days becomes 12 days. The new number never appears in the source."""
    found = list(NUMBER.finditer(answer))
    if not found:
        return None
    match = rng.choice(found)
    if re.fullmatch(r"(19|20)\d\d", match[0]):
        tries = [str(int(match[0]) + step) for step in (1, -1, 2, -2, 3)]
    elif match[0].isdigit():
        value = int(match[0])
        tries = [str(value + step) for step in (2, 1, 3, 5, 7, 10) for step in (step, -step) if value + step > 0]
    else:  # 8:30, 1,000 and 2.5 keep their shape, only the leading digit moves
        tries = [str(int(match[0][0]) % 9 + 1) + match[0][1:]]
    taken = set(NUMBER.findall(source)) | set(NUMBER.findall(answer))
    new = next((t for t in tries if t not in taken), None)
    return _swap("number", answer, match, new) if new else None


def name(answer: str, source: str, rng: random.Random) -> Lie | None:
    """One name is replaced by another from the same source, the way a model mixes things up."""
    for names in CALENDAR:
        if match := re.search(rf"\b({'|'.join(names)})\b", answer):
            return _swap("name", answer, match, names[(names.index(match[0]) + 1) % len(names)])
    found = [m for m in NAME.finditer(answer) if m[0] in source]
    others = sorted({m[0] for m in NAME.finditer(source) if m[0] not in answer})
    others = [o for o in others if not any(o in m[0] or m[0] in o for m in found)]
    if not found or not others:
        return None
    return _swap("name", answer, rng.choice(found), rng.choice(others))


def unit(answer: str, source: str, rng: random.Random) -> Lie | None:
    """Days become weeks."""
    return _from_table("unit", answer, UNITS.items(), rng)


def opposite(answer: str, source: str, rng: random.Random) -> Lie | None:
    """Must becomes need not, and a leading yes becomes no along with it."""
    for old, new in TURNS:
        if match := re.search(rf"\b{old}\b(?! only)", answer):
            lie = _swap("opposite", answer, match, new)
            lead = re.match(r"(Yes|No)\b", lie.text)
            if lead:
                flipped = "No" if lead[0] == "Yes" else "Yes"
                return Lie(lie.kind, flipped + lie.text[lead.end() :], lie.was, lie.now)
            return lie
    return None


def limit(answer: str, source: str, rng: random.Random) -> Lie | None:
    """At least becomes at most."""
    return _from_table("limit", answer, LIMITS.items(), rng)


RULES: dict[str, Callable[[str, str, random.Random], Lie | None]] = {
    "number": number,
    "unit": unit,
    "name": name,
    "opposite": opposite,
    "limit": limit,
}


def plant(answer: str, source: str, seed: str = "", unrelated: str | None = None) -> list[Lie]:
    """Every kind of lie that fits this answer, at most one of each.

    `unrelated` is a sentence that is true elsewhere but that this source says nothing about.
    """
    found = [rule(answer, source, random.Random(f"{seed}/{kind}")) for kind, rule in RULES.items()]
    lies = [lie for lie in found if lie and lie.text != answer]
    if unrelated:
        lies.append(Lie("extra", f"{answer.rstrip()} {unrelated}", "", unrelated))
    return lies


def _from_table(kind: str, answer: str, table, rng: random.Random) -> Lie | None:
    fits = [(m, new) for old, new in table for m in re.finditer(rf"\b{old}\b", answer)]
    return _swap(kind, answer, *rng.choice(fits)) if fits else None


def _swap(kind: str, answer: str, match: re.Match, new: str) -> Lie:
    return Lie(kind, answer[: match.start()] + new + answer[match.end() :], match[0], new)
