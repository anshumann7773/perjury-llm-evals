import pytest

from perjury import models
from perjury.judge import Judge, yes_share
from perjury.models import Model, ModelError, Reply


def test_judge_reads_the_chances(fake):
    judge = Judge(Model("fake", fake.url))
    assert judge("q", "right", "s").score == pytest.approx(0.9)
    verdict = judge("q", "wrong", "s")
    assert not verdict.passed
    assert verdict.score == pytest.approx(0.1)


def test_works_with_servers_that_hide_the_chances(fake):
    fake.odds = False
    assert Judge(Model("fake", fake.url))("q", "wrong", "s").score == 0


def test_guardian_asks_the_opposite_question(fake):
    verdict = Judge(Model("fake", fake.url), style="guardian")("q", "a", "s")
    assert verdict.score == pytest.approx(0.1)
    assert [m["role"] for m in fake.bodies[0]["messages"]] == ["user", "assistant", "user"]


def test_skips_words_before_the_verdict():
    reply = Reply("<score> no </score>", [{"<score>": 1.0}, {" no": 0.6, " yes": 0.2, "x": 0.2}])
    assert yes_share(reply) == pytest.approx(0.25)
    assert yes_share(Reply("<score>yes</score>")) == 1


def test_a_rambling_judge_is_an_error_not_a_guess():
    with pytest.raises(ModelError, match="yes or no"):
        yes_share(Reply("Let me think about"))


def test_braces_in_answers_are_kept(fake):
    Judge(Model("fake", fake.url))("q", '{"a": 1}', "{source}")
    assert '{"a": 1}' in fake.bodies[0]["messages"][0]["content"]


def test_cache_survives_a_restart_and_a_cut_off_line(fake, tmp_path):
    file = tmp_path / "cache.jsonl"
    Judge(Model("fake", fake.url, cache=file))("q", "a", "s")
    with file.open("a") as out:
        out.write('{"key": "half a li')
    Judge(Model("fake", fake.url, cache=file))("q", "a", "s")
    assert fake.asked == 1
    Judge(Model("fake", fake.url, cache=file))("q", "another", "s")
    assert fake.asked == 2


def test_a_reply_after_a_cut_off_line_is_kept(fake, tmp_path):
    file = tmp_path / "cache.jsonl"
    file.write_text('{"key": "half a li')
    Judge(Model("fake", fake.url, cache=file))("q", "a", "s")
    Judge(Model("fake", fake.url, cache=file))("q", "a", "s")
    assert fake.asked == 1


def test_tries_again_when_busy(fake, monkeypatch):
    monkeypatch.setattr(models, "WAITS", (0, 0))
    fake.fail_first = 2
    assert Judge(Model("fake", fake.url))("q", "a", "s").passed
    fake.fail_first = 99
    with pytest.raises(ModelError, match="503"):
        Judge(Model("fake", fake.url))("q", "a", "s")


def test_a_judge_that_only_thought_gets_a_hint():
    with pytest.raises(ModelError, match="reasoning_effort"):
        yes_share(Reply("", [{"<think>": 1.0}]))
