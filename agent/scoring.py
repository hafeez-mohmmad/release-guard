"""Release risk scoring: fixed rules first, then a small LLM adjustment."""
from fnmatch import fnmatch

from pydantic import BaseModel, Field

# Changes to these files can affect security or how the app is deployed
SENSITIVE = ["*Dockerfile", "*Jenkinsfile", "*docker-compose*.yml", "terraform/*",
             "k8s/*", "*requirements*.txt", "*.env*", "*auth*"]
MIGRATIONS = ["*migrations/*", "*.sql"]


class Release(BaseModel):
    """Facts about one release. Required fields have no default on purpose."""
    tests_passed: bool
    secrets: int = Field(ge=0)
    critical: int = Field(ge=0)
    high: int = Field(ge=0)
    medium: int = Field(ge=0)
    misconfigurations: int = Field(ge=0)
    coverage: float = Field(ge=0, le=100)
    quality_gate_passed: bool
    lines_changed: int = Field(ge=0)
    changed_files: list[str]


def matches(files, patterns):
    return any(fnmatch(f, p) for f in files for p in patterns)


def rule_score(r: Release, recent_failures: int = 0):
    """Return (score 0-100, list of reasons)."""
    # Hard stops: straight to 100
    stops = []
    if not r.tests_passed:
        stops.append("Tests failed: 100")
    if r.critical:
        stops.append("Critical finding: 100")
    if r.secrets:
        stops.append("Secret found: 100")
    if stops:
        return 100, stops

    lines = r.lines_changed
    rules = [
        ("Coverage", 25 if r.coverage < 60 else 15 if r.coverage < 80 else 0),
        ("Quality gate failed", 0 if r.quality_gate_passed else 25),
        ("High findings", min(r.high * 10, 30)),
        ("Medium and misconfigurations", min((r.medium + r.misconfigurations) * 2, 10)),
        ("Change size", 15 if lines > 500 else 5 if lines >= 100 else 0),
        ("Sensitive files", 20 if matches(r.changed_files, SENSITIVE) else 0),
        ("Database migration", 20 if matches(r.changed_files, MIGRATIONS) else 0),
        ("Recent failed releases", min(recent_failures * 10, 20)),
    ]
    reasons = [f"{name}: {points}" for name, points in rules if points]
    return min(sum(points for _, points in rules), 100), reasons


def final_result(base: int, llm_points: int | None):
    """Add the LLM's points (0-20). None means the LLM call failed."""
    score = min(base + max(0, min(llm_points or 0, 20)), 100)
    if score >= 70:
        decision = "block"
    elif score >= 31 or llm_points is None:
        decision = "approval"
    else:
        decision = "deploy"
    return score, decision
