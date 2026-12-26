"""Read a suite: the questions, the AI system that answers them, and the checks."""

import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx
import yaml

from perjury import checks
from perjury.checks import Case, Check
from perjury.judge import QUESTION, STYLES, Judge
from perjury.models import Model

FOLDER = ".perjury"
KEYS = {"cases", "system", "checks", "judge", "repeat"}
JUDGE_KEYS = {"model", "url", "key_env", "options", "timeout"}


class SuiteError(ValueError):
    """Something in the suite file is wrong. The message says what."""


@dataclass(frozen=True)
class Suite:
    folder: Path
    cases: list[Case]
    checks: dict[str, Check]
    judge: Judge | None
    ask: Callable[[Case], str] | None
    repeat: int = 1

    @property
    def store(self) -> Path:
        return self.folder / FOLDER

    @classmethod
    def load(cls, file: Path) -> "Suite":
        if not file.exists():
            raise SuiteError(f"{file} does not exist")
        try:
            config = yaml.safe_load(file.read_text("utf-8")) or {}
        except yaml.YAMLError as error:
            raise SuiteError(f"{file.name} is not valid YAML: {error}") from None
        if not isinstance(config, dict):
            raise SuiteError(f"{file.name} needs settings such as 'cases: questions.jsonl'")
        if unknown := set(config) - KEYS:
            raise SuiteError(f"{file.name}: unknown setting {', '.join(sorted(unknown))}")
        if "cases" not in config:
            raise SuiteError(f"{file.name}: 'cases' is missing, it names the file with the questions")
        folder = file.parent
        judge = config.get("judge")
        return cls(
            folder=folder,
            cases=read_cases(folder / config["cases"]),
            checks=read_checks(config.get("checks") or []),
            judge=read_judge(judge, folder) if judge else None,
            ask=read_system(config["system"], folder) if config.get("system") else None,
            repeat=int(config.get("repeat", 1)),
        )


def read_cases(file: Path) -> list[Case]:
    cases = []
    for i, row in enumerate(read_lines(file), 1):
        if "question" not in row:
            raise SuiteError(f"{file.name}, line {i}: a case needs a question")
        try:
            re.compile(row.get("expect") or "")
        except re.error as error:
            raise SuiteError(f"{file.name}, line {i}: 'expect' is not a valid pattern: {error}") from None
        known = {k: row[k] for k in ("question", "source", "expect", "answer") if row.get(k)}
        cases.append(Case(id=str(row.get("id", i)), tags=tuple(row.get("tags", ())), **known))
    if len({c.id for c in cases}) < len(cases):
        raise SuiteError(f"{file.name}: two cases have the same id")
    return cases


def read_lines(file: Path) -> list[dict]:
    if not file.exists():
        raise SuiteError(f"{file} does not exist")
    rows = []
    for i, line in enumerate(file.read_text("utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise SuiteError(f"{file.name}, line {i} is not valid JSON: {error}") from None
    return rows


def read_checks(entries: list) -> dict[str, Check]:
    found: dict[str, Check] = {}
    for entry in entries:
        name, value = next(iter(entry.items())) if isinstance(entry, dict) else (entry, None)
        if name in checks.PLAIN:
            found[name] = checks.PLAIN[name]
        elif name in checks.WITH_VALUE and value is not None:
            found[name] = checks.WITH_VALUE[name](value)
        else:
            known = ", ".join([*checks.PLAIN, *(f"{n}: ..." for n in checks.WITH_VALUE)])
            raise SuiteError(f"unknown check {name!r}. There are: {known}")
    return found


def read_judge(config: dict, folder: Path) -> Judge:
    config = dict(config)
    prompt, style = config.pop("prompt", QUESTION), config.pop("style", "plain")
    threshold = float(config.pop("threshold", 0.5))
    if "model" not in config:
        raise SuiteError("the judge needs a model")
    if unknown := set(config) - JUDGE_KEYS:
        raise SuiteError(f"judge: unknown setting {', '.join(sorted(unknown))}")
    if style not in STYLES:
        raise SuiteError(f"judge: unknown style {style!r}, use {' or '.join(STYLES)}")
    model = Model(config.pop("model"), cache=folder / FOLDER / "cache.jsonl", **config)
    return Judge(model, prompt, style, threshold)


def read_system(config: dict, folder: Path) -> Callable[[Case], str]:
    """The AI product under test: a command or a web address."""
    kind, value = next(iter(config.items()))
    if kind == "command":
        return lambda case: _command(value, folder, case)
    if kind == "url":
        return lambda case: _url(value, case)
    raise SuiteError(f"unknown system {kind!r}, use command or url")


def _command(command: str, folder: Path, case: Case) -> str:
    """The question and source arrive as JSON on standard input, the answer is what it prints."""
    done = subprocess.run(command, shell=True, cwd=folder, input=_request(case), capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else "the command failed")
    return done.stdout.strip()


def _url(url: str, case: Case) -> str:
    response = httpx.post(url, content=_request(case), headers={"Content-Type": "application/json"}, timeout=300)
    response.raise_for_status()
    return response.json()["answer"]


def _request(case: Case) -> str:
    return json.dumps({"question": case.question, "source": case.source})
