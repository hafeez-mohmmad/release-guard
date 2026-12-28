"""Tests for the graph, using a fake LLM (no AWS calls)."""
import pytest

import agent
from test_scoring import release


def test_llm_points_are_added(monkeypatch):
    monkeypatch.setattr(agent, "ask_llm", lambda _: '{"points": 7, "reason": "x"}')
    result = agent.assess(release())
    assert (result["score"], result["decision"]) == (7, "deploy")


@pytest.mark.parametrize("answer", ["not json", '{"reason": "no points"}', ""])
def test_bad_answer_requires_approval(monkeypatch, answer):
    monkeypatch.setattr(agent, "ask_llm", lambda _: answer)
    assert agent.assess(release())["decision"] == "approval"


def test_llm_error_never_unblocks(monkeypatch):
    def fail(_):
        raise TimeoutError

    monkeypatch.setattr(agent, "ask_llm", fail)
    assert agent.assess(release(secrets=1))["decision"] == "block"
