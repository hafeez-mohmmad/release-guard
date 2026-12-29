"""Write reports/outcome.json: how a release ended and, if it failed, why."""
import json
import os
import subprocess
import sys

HINTS = {
    "error-rate": "More than 2% of requests failed. Check the new pods' logs and FAIL_RATE.",
    "p95-latency": "Requests were slower than 500 ms. Check slow code and CPU limits.",
}


def failed_checks(runs, since):
    """Describe failed checks in the newest analysis run started after `since`."""
    new = [r for r in runs if r["metadata"]["creationTimestamp"] >= since]
    if not new:
        return ""
    latest = max(new, key=lambda r: r["metadata"]["creationTimestamp"])
    found = []
    for m in latest.get("status", {}).get("metricResults", []):
        if m.get("phase") in ("Failed", "Error", "Inconclusive"):
            last = (m.get("measurements") or [{}])[-1]
            value = last.get("value") or last.get("message") or "no data"
            found.append(f"{m['name']} measured {value}. {HINTS.get(m['name'], '')}")
    return " ".join(found)


def reason():
    since = os.getenv("CANARY_START")
    if since:
        try:
            out = subprocess.run(["kubectl", "-n", "production", "get", "analysisrun", "-o", "json"],
                                 check=True, capture_output=True, text=True, timeout=60).stdout
            checks = failed_checks(json.loads(out)["items"], since)
            if checks:
                return checks
        except Exception as error:
            print(f"Could not read the analysis: {error}")
    stage = os.getenv("CURRENT_STAGE", "an earlier stage")
    return f"Failed during {stage}. No failed health check was found; see the Jenkins log."


if __name__ == "__main__":
    result = {"outcome": sys.argv[1]}
    if sys.argv[1] == "failed":
        result["reason"] = reason()[:600]
    with open("reports/outcome.json", "w") as f:
        json.dump(result, f)
