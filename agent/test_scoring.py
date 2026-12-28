"""Tests for the scoring rules."""
import pytest

from scoring import Release, final_result, rule_score


def release(**changes):
    """A clean release, with any fields overridden."""
    clean = dict(tests_passed=True, secrets=0, critical=0, high=0, medium=0,
                 misconfigurations=0, coverage=90, quality_gate_passed=True,
                 lines_changed=10, changed_files=["app/main.py"])
    return Release(**{**clean, **changes})


def test_clean_release_scores_zero():
    assert rule_score(release()) == (0, [])


@pytest.mark.parametrize("change", [{"tests_passed": False}, {"critical": 1}, {"secrets": 1}])
def test_hard_stops(change):
    assert rule_score(release(**change))[0] == 100


@pytest.mark.parametrize("change, points", [
    ({"coverage": 59.9}, 25), ({"coverage": 60}, 15), ({"coverage": 80}, 0),
    ({"quality_gate_passed": False}, 25),
    ({"high": 2}, 20), ({"high": 9}, 30),
    ({"medium": 2, "misconfigurations": 1}, 6), ({"medium": 50}, 10),
    ({"lines_changed": 99}, 0), ({"lines_changed": 100}, 5),
    ({"lines_changed": 500}, 5), ({"lines_changed": 501}, 15),
    ({"changed_files": ["app/Dockerfile"]}, 20),
    ({"changed_files": ["agent/migrations/001.py"]}, 20),
])
def test_each_rule(change, points):
    assert rule_score(release(**change))[0] == points


def test_recent_failures_are_capped():
    assert rule_score(release(), recent_failures=1)[0] == 10
    assert rule_score(release(), recent_failures=5)[0] == 20


@pytest.mark.parametrize("base, llm, expected", [
    (30, 0, (30, "deploy")), (31, 0, (31, "approval")),
    (69, 0, (69, "approval")), (70, 0, (70, "block")),
    (10, 99, (30, "deploy")), (10, -50, (10, "deploy")),
    (0, None, (0, "approval")), (90, None, (90, "block")),
])
def test_final_result(base, llm, expected):
    assert final_result(base, llm) == expected
