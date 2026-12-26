"""The commands from start to end, on a small project with a stand-in judge."""

import json
import threading
from pathlib import Path

import httpx
import pytest
from conftest import answer, write

from perjury.cli import main, read_run
from perjury.label import make_server
from perjury.run import Result, Row
from perjury.suite import Suite
from perjury.trial import LABELS, Labels, blindly_read, sample


@pytest.fixture
def perjury(project, capsys):
    def command(*args):
        code = main(["--suite", str(project / "perjury.yaml"), *args])
        captured = capsys.readouterr()
        return code, captured.out + captured.err

    return command


def test_run_and_compare(perjury, project):
    assert perjury("run", "old")[0] == 0
    answer(project, {i: "It takes 99 wrong days." for i in range(8)})
    perjury("run", "new")
    code, text = perjury("compare", "old", "new")
    assert code == 1
    assert "worse" in text
    assert "judge broke on: 0, 1, 2" in text
    assert perjury("compare", "new", "old")[0] == 0


def test_small_change_is_not_called_worse(perjury, project):
    perjury("run", "old")
    answer(project, {3: "It takes 99 wrong days."})
    perjury("run", "new")
    code, text = perjury("compare", "old", "new")
    assert code == 0
    assert "can't tell" in text
    assert "can only show a change of" in text


def test_a_crashing_system_is_a_result(perjury, project):
    config = (
        (project / "perjury.yaml").read_text().replace("command: python3 bot.py", "command: 'echo oh no >&2; exit 3'")
    )
    (project / "perjury.yaml").write_text(config)
    code, text = perjury("run", "broken")
    assert code == 0
    assert "failed on 20, the first time with: oh no" in text
    assert "numbers_in_source   0%" in text  # An empty answer holds no wrong number, but it is no pass either
    assert "judge               0%" in text


def test_command_gets_the_question(perjury, project):
    script = "python3 -c 'import json,sys; print(json.load(sys.stdin)[\"source\"])'"
    config = (project / "perjury.yaml").read_text().replace("command: python3 bot.py", f"command: {json.dumps(script)}")
    (project / "perjury.yaml").write_text(config)
    perjury("run", "echo")
    rows = read_run(Suite.load(project / "perjury.yaml"), "echo")
    assert rows[2].answer == "Step 2 takes 42 days."


def test_label_in_the_browser_then_trial(perjury, project):
    answer(project, {i: "It takes 99 wrong days." for i in range(5)} | {5: "It takes a while."})
    perjury("run", "main")
    code, text = perjury("trial", "main")
    assert code == 2
    assert "only 0 answers of this run have a human label" in text

    suite = Suite.load(project / "perjury.yaml")
    rows, labels = sample(read_run(suite, "main"), 50), Labels(project / LABELS)
    server = make_server(suite, rows, labels, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    shown = httpx.get(f"{url}/answers").json()
    assert "judge" not in json.dumps(shown)
    for i, row in enumerate(shown):
        assert httpx.post(
            f"{url}/label",
            json={"index": i, "good": row["answer"].endswith("days.") and "99" not in row["answer"]},
        ).is_success
    assert httpx.post(f"{url}/label", content="x", headers={"Content-Type": "text/plain"}).status_code == 404
    server.shutdown()

    code, text = perjury("trial", "main")
    assert code == 0
    assert "against 20 human labels" in text
    assert "It takes a while." in text


def test_a_trial_without_bad_answers_says_what_it_cannot_know(perjury, project):
    perjury("run", "main")
    labels = Labels(project / LABELS)
    for row in read_run(Suite.load(project / "perjury.yaml"), "main"):
        labels.add(row.case, row.answer, True)
    assert "catches bad answers   unknown" in perjury("trial", "main")[1]
    page = Path(perjury("report", "main")[1].strip()).read_text()
    assert '"catchesBad": null' in page


def test_lies(perjury):
    code, text = perjury("lies", "--least", "0.5")
    assert code == 1 or "caught by at least one check" in text
    assert "number" in text
    assert "false alarms" in text
    assert perjury("lies", "--least", "1")[0] == 1


def test_report_is_safe_against_html_in_answers(perjury, project):
    answer(project, {0: "</script><script>alert(1)</script>"})
    perjury("run", "main")
    code, text = perjury("report", "main", "--against", "main")
    page = Path(text.strip()).read_text()
    assert code == 0
    assert "</script><script>alert" not in page
    assert "/*DATA*/" not in page


@pytest.mark.parametrize("name", ["../evil", "a b", ""])
def test_run_names_stay_in_their_folder(perjury, name):
    assert perjury("run", name)[0] == 2


def test_mistakes_are_explained(perjury, project):
    assert "Runs: none yet" in perjury("trial", "nope")[1]
    (project / "perjury.yaml").write_text("cases: cases.jsonl\nsytem: {}\n")
    assert "unknown setting sytem" in perjury("run", "x")[1]
    (project / "cases.jsonl").write_text('{"question": "a"}\n{oops\n')
    (project / "perjury.yaml").write_text("cases: cases.jsonl\n")
    assert "line 2 is not valid JSON" in perjury("run", "x")[1]
    (project / "cases.jsonl").write_text('{"question": "a", "expect": "(b"}\n')
    assert "'expect' is not a valid pattern" in perjury("run", "x")[1]
    (project / "perjury.yaml").write_text("cases: [oops\n")
    assert "is not valid YAML" in perjury("run", "x")[1]
    write(project / "cases.jsonl", [{"question": "a"}])
    (project / "perjury.yaml").write_text("cases: cases.jsonl\njudge: {model: a, modle: b}\n")
    assert "judge: unknown setting modle" in perjury("run", "x")[1]


def test_recorded_answers(perjury, project):
    code, text = perjury("run", "old", "--answers", str(project / "answers.jsonl"))
    assert code == 0
    assert "old: 20 questions" in text
    (project / "answers.jsonl").write_text('{"id": "77", "answer": "x"}')
    assert "no such question" in perjury("run", "old", "--answers", str(project / "answers.jsonl"))[1]


def test_repeats_do_not_count_as_new_questions(perjury, project):
    with (project / "perjury.yaml").open("a") as out:
        out.write("repeat: 3\n")
    assert "100% (84% to 100%)" in perjury("run", "main")[1]


def test_labels_kept_from_an_earlier_run_do_not_pass_for_a_random_sample(tmp_path):
    rows = [Row(str(i), 0, f"answer {i}", 0.0, "", {"judge": Result(True, score=0.9)}) for i in range(100)]
    order, labels = sample(rows, 100), Labels(tmp_path / LABELS)
    for row in order[60:90]:  # Read last time, and unchanged since
        labels.add(row.case, row.answer, True)
    assert blindly_read(rows, labels) == set()
    for row in order[:20]:
        labels.add(row.case, row.answer, True)
    assert blindly_read(rows, labels) == {(row.case, row.answer) for row in order[:20]}
