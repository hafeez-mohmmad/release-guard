"""Path to Deploy: which fixes bring a release down to an automatic deploy.

Uses the same scoring rules as the agent. No AI, so it cannot invent numbers.
"""
from scoring import Release, rule_score

TARGET = 30  # highest score that deploys without approval


def options(r: Release):
    """Possible fixes: (description, fields that the fix would change)."""
    found = []
    if r.coverage < 80:
        found.append(("Add tests to reach 80% coverage", {"coverage": 80}))
    if not r.quality_gate_passed:
        found.append(("Pass the SonarQube quality gate", {"quality_gate_passed": True}))
    if r.high:
        found.append((f"Fix {r.high} high finding(s)", {"high": 0}))
    if r.medium or r.misconfigurations:
        found.append(("Fix medium findings and misconfigurations",
                      {"medium": 0, "misconfigurations": 0}))
    if r.lines_changed >= 100:
        found.append(("Split into changes under 100 lines", {"lines_changed": 99}))
    return found


def path_to_deploy(r: Release, recent_failures: int = 0, llm_points: int = 0):
    """Return {"steps": [...], "score": predicted score, "reachable": bool}."""
    steps = []

    # Blockers come first: all of them must be fixed
    blockers = [
        (not r.tests_passed, "Make the failing tests pass", {"tests_passed": True}),
        (r.critical, f"Fix {r.critical} critical finding(s)", {"critical": 0}),
        (r.secrets, "Remove the secret and replace that key", {"secrets": 0}),
    ]
    for present, text, change in blockers:
        if present:
            r = r.model_copy(update=change)
            steps.append(text)

    def total(release):
        return min(rule_score(release, recent_failures)[0] + llm_points, 100)

    # Then take the fix that saves the most points, until it can deploy
    while total(r) > TARGET:
        choices = [(total(r.model_copy(update=c)), text, c) for text, c in options(r)]
        best = min(choices, key=lambda x: x[0], default=None)
        if best is None or best[0] >= total(r):
            break
        r = r.model_copy(update=best[2])
        steps.append(f"{best[1]} (score becomes about {best[0]})")

    return {"steps": steps, "score": total(r), "reachable": total(r) <= TARGET}
