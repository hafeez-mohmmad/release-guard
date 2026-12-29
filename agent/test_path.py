"""Tests for Path to Deploy."""
from path import path_to_deploy
from test_scoring import release


def test_clean_release_needs_nothing():
    assert path_to_deploy(release()) == {"steps": [], "score": 0, "reachable": True}


def test_biggest_fix_comes_first_and_stops_at_target():
    result = path_to_deploy(release(high=5, coverage=50, medium=2))
    assert result["steps"][0].startswith("Fix 5 high")
    assert len(result["steps"]) == 1 and result["score"] == 29


def test_blockers_are_always_listed():
    assert len(path_to_deploy(release(secrets=1, critical=2))["steps"]) == 2


def test_unfixable_risk_is_reported_honestly():
    result = path_to_deploy(release(changed_files=["k8s/a.yaml", "db.sql"]))
    assert result == {"steps": [], "score": 40, "reachable": False}
