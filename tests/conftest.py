"""A stand-in for a model server, so that the tests need no model and no network."""

import json
import math
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class FakeModel:
    """Says yes unless the answer contains a word from `lies`. Counts how often it is asked."""

    def __init__(self):
        self.lies, self.asked, self.fail_first, self.odds = ["wrong"], 0, 0, True
        self.bodies = []

    def reply(self, body: dict) -> dict:
        text = body["messages"][-1]["content"]
        answer = text.split("<answer>")[-1].split("</answer>")[0]
        yes = 0.1 if any(lie in answer for lie in self.lies) else 0.9
        word = "Yes" if yes > 0.5 else "No"
        tokens = [{"token": t, "logprob": math.log(p)} for t, p in (("Yes", yes), ("No", 1 - yes))]
        tokens.sort(key=lambda t: -t["logprob"])
        logprobs = {"content": [{"token": word, "top_logprobs": tokens}]} if self.odds else None
        return {"choices": [{"message": {"content": word}, "logprobs": logprobs}]}


@pytest.fixture
def fake():
    model = FakeModel()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            model.asked += 1
            model.bodies.append(body)
            busy = model.asked <= model.fail_first
            data = b"busy" if busy else json.dumps(model.reply(body)).encode()
            self.send_response(503 if busy else 200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    model.url = f"http://127.0.0.1:{server.server_port}/v1"
    yield model
    server.shutdown()


@pytest.fixture
def project(tmp_path, fake):
    """A small suite: 20 questions, a program that answers them, and a judge."""
    cases = [
        {
            "id": str(i),
            "question": f"How long is step {i}?",
            "source": f"Step {i} takes {i + 40} days.",
            "answer": f"It takes {i + 40} days.",
            "expect": str(i + 40),
        }
        for i in range(20)
    ]
    write(tmp_path / "cases.jsonl", cases)
    (tmp_path / "bot.py").write_text(
        "import json, sys\n"
        "question = json.load(sys.stdin)['question']\n"
        "rows = [json.loads(line) for line in open('answers.jsonl')]\n"
        "print(next(r['answer'] for r in rows if question == f\"How long is step {r['id']}?\"))\n"
    )
    answer(tmp_path, {})
    (tmp_path / "perjury.yaml").write_text(
        "cases: cases.jsonl\n"
        "system:\n  command: python3 bot.py\n"
        "checks: [expected, numbers_in_source, {max_words: 10}]\n"
        f"judge:\n  model: fake\n  url: {fake.url}\n"
    )
    return tmp_path


def write(file, rows):
    file.write_text("".join(json.dumps(row) + "\n" for row in rows))


def answer(folder, wrong: dict[int, str]) -> None:
    """Right answers, apart from the ones in `wrong`."""
    write(
        folder / "answers.jsonl",
        [{"id": str(i), "answer": wrong.get(i, f"It takes {i + 40} days.")} for i in range(20)],
    )
