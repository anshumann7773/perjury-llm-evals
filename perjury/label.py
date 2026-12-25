"""A small local page where a person reads answers and says good or bad."""

import json
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources

from perjury.run import Row
from perjury.suite import Suite
from perjury.trial import Labels


class Page(BaseHTTPRequestHandler):
    def __init__(self, *args, suite: Suite, rows: list[Row], labels: Labels, **kwargs):
        self.suite, self.rows, self.labels = suite, rows, labels
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(resources.files("perjury").joinpath("label.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/answers":
            self._send(json.dumps(self._answers()).encode(), "application/json")
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        # Other websites can't send JSON here without the browser asking first, so they can't add labels.
        if self.path != "/label" or self.headers.get("Content-Type") != "application/json":
            self.send_error(404)
            return
        sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        row = self.rows[int(sent["index"])]
        self.labels.add(row.case, row.answer, bool(sent["good"]))
        self._send(b"{}", "application/json")

    def _answers(self) -> list[dict]:
        """What the page shows. The judge's opinion is left out on purpose: people drift towards it."""
        cases = {case.id: case for case in self.suite.cases}
        return [
            {
                "question": cases[row.case].question,
                "source": cases[row.case].source,
                "answer": row.answer,
                "good": self.labels.get(row),
            }
            for row in self.rows
            if row.case in cases
        ]

    def _send(self, body: bytes, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


def make_server(suite: Suite, rows: list[Row], labels: Labels, port: int) -> ThreadingHTTPServer:
    known = {case.id for case in suite.cases}
    rows = [row for row in rows if row.case in known]
    return ThreadingHTTPServer(("127.0.0.1", port), partial(Page, suite=suite, rows=rows, labels=labels))


def serve(suite: Suite, rows: list[Row], labels: Labels, port: int) -> None:
    server = make_server(suite, rows, labels, port)
    print(f"Open http://localhost:{server.server_port} and read {len(rows)} answers. Ctrl+C when you are done.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        done = sum(labels.get(row) is not None for row in rows)
        print(f"\n{done} of {len(rows)} labelled, kept in {labels.file}")
    finally:
        server.server_close()
