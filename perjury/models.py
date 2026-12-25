"""Talk to any chat model that speaks the OpenAI format: OpenAI, Ollama, llama.cpp, vLLM and most gateways."""

import hashlib
import json
import math
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

BUSY = {408, 429, 500, 502, 503, 504}
WAITS = (1, 4, 15)


class ModelError(RuntimeError):
    """The model could not be asked. The message says what to do."""


@dataclass(frozen=True)
class Reply:
    text: str
    choices: list[dict[str, float]] = field(default_factory=list)
    """For each written token, the likeliest alternatives and their chances. Empty if the server hides them."""


class Model:
    """A chat model whose replies are kept on disk, so asking the same thing twice is free."""

    def __init__(
        self,
        name: str,
        url: str = "http://localhost:11434/v1",
        key_env: str = "OPENAI_API_KEY",
        options: dict | None = None,
        cache: Path | None = None,
        timeout: float = 300,
    ):
        self.name = name
        self.url = url.rstrip("/")
        self.options = options or {}
        self.cache = Cache(cache) if cache else None
        key = os.environ.get(key_env, "")
        self.http = httpx.Client(timeout=timeout, headers={"Authorization": f"Bearer {key}"} if key else {})

    def ask(self, messages: list[dict[str, str]], max_tokens: int = 512, odds: bool = False) -> Reply:
        body = {
            "model": self.name,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0,
            **({"logprobs": True, "top_logprobs": 20} if odds else {}),
            **self.options,
        }
        if self.cache and (kept := self.cache.get(body)):
            return Reply(**kept)
        choice = self._post(body)["choices"][0]
        reply = Reply(choice["message"].get("content") or "", _odds(choice.get("logprobs")))
        if self.cache:
            self.cache.put(body, {"text": reply.text, "choices": reply.choices})
        return reply

    def _post(self, body: dict) -> dict:
        for wait in (*WAITS, None):
            try:
                response = self.http.post(f"{self.url}/chat/completions", json=body)
                if response.status_code not in BUSY:
                    break
                problem = f"it answered with error {response.status_code}"
            except httpx.TransportError as error:
                problem = type(error).__name__
            if wait is None:
                raise ModelError(f"{self.name} at {self.url} can't be reached ({problem}). Is it running?")
            time.sleep(wait)
        if response.is_error:
            raise ModelError(f"{self.name} refused the request ({response.status_code}): {response.text[:300]}")
        return response.json()


def _odds(logprobs: dict | None) -> list[dict[str, float]]:
    tokens = (logprobs or {}).get("content") or []
    return [{o["token"]: math.exp(o["logprob"]) for o in t.get("top_logprobs") or []} for t in tokens]


class Cache:
    """One JSON line per reply. A line cut off by a crash is skipped, not fatal."""

    def __init__(self, file: Path):
        self.file = file
        self.lock = threading.Lock()
        self.kept: dict[str, dict] = {}
        if file.exists():
            text = file.read_text("utf-8")
            if text and not text.endswith("\n"):
                with file.open("a", encoding="utf-8") as out:
                    out.write("\n")  # Otherwise the next reply would be glued to the broken line
            for line in text.splitlines():
                try:
                    row = json.loads(line)
                    self.kept[row["key"]] = row["reply"]
                except (json.JSONDecodeError, KeyError):
                    continue

    @staticmethod
    def key(body: dict) -> str:
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:24]

    def get(self, body: dict) -> dict | None:
        return self.kept.get(self.key(body))

    def put(self, body: dict, reply: dict) -> None:
        key = self.key(body)
        with self.lock:
            self.kept[key] = reply
            self.file.parent.mkdir(parents=True, exist_ok=True)
            with self.file.open("a", encoding="utf-8") as out:
                out.write(json.dumps({"key": key, "reply": reply}) + "\n")
