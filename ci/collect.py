"""Turn build reports into the evidence JSON that the risk agent scores.

A missing or broken report stops the script: it must never count as "no problems".
"""
import argparse
import json
import subprocess
import xml.etree.ElementTree as ET


def tests_passed(junit_file):
    suites = list(ET.parse(junit_file).getroot().iter("testsuite"))
    total = sum(int(s.get("tests", 0)) for s in suites)
    bad = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    return total > 0 and bad == 0          # zero tests is not a pass


def coverage_percent(coverage_file):
    rate = ET.parse(coverage_file).getroot().attrib["line-rate"]
    return round(float(rate) * 100, 1)


def gate_passed(gate_file):
    with open(gate_file) as f:
        return json.load(f)["projectStatus"]["status"] == "OK"


def count_findings(report_files):
    """Count Trivy findings. Each one lands in exactly one group."""
    secrets, vulns, misconfigs = set(), {}, {}
    for name in report_files:
        with open(name) as f:
            report = json.load(f)
        if "SchemaVersion" not in report:
            raise SystemExit(f"{name} is not a Trivy report")
        for result in report.get("Results") or []:
            target = result.get("Target")
            for s in result.get("Secrets") or []:
                secrets.add((target, s.get("RuleID"), s.get("StartLine")))
            for v in result.get("Vulnerabilities") or []:
                # the same CVE in two reports counts once
                vulns[(v["VulnerabilityID"], v.get("PkgName"))] = v["Severity"]
            for m in result.get("Misconfigurations") or []:
                if m.get("Status") == "FAIL":
                    line = m.get("CauseMetadata", {}).get("StartLine")
                    misconfigs[(target, m["ID"], line)] = m["Severity"]

    every = list(vulns.values()) + list(misconfigs.values())
    return {
        "secrets": len(secrets),
        "critical": every.count("CRITICAL"),
        "high": every.count("HIGH"),
        "medium": list(vulns.values()).count("MEDIUM"),
        # misconfigurations that are not already counted as critical or high
        "misconfigurations": sum(s not in ("CRITICAL", "HIGH") for s in misconfigs.values()),
    }


def finding_details(report_files, limit=10):
    """The worst findings with file and line. Secret values are never copied."""
    found = []
    for name in report_files:
        with open(name) as f:
            report = json.load(f)
        for result in report.get("Results") or []:
            file = result.get("Target", "")
            for s in result.get("Secrets") or []:
                found.append(dict(kind="secret", severity=s.get("Severity", "HIGH"), file=file,
                                  line=s.get("StartLine", 0), title=s.get("Title", "Secret"),
                                  fix="Remove it from the code and replace the key.", code=""))
            for v in result.get("Vulnerabilities") or []:
                new = v.get("FixedVersion")
                found.append(dict(
                    kind="vulnerability", severity=v["Severity"], file=file, line=0,
                    title=f"{v.get('PkgName')} {v.get('InstalledVersion')}: {v['VulnerabilityID']}",
                    fix=f"Upgrade to {new}" if new else "No fixed version listed.", code=""))
            for m in result.get("Misconfigurations") or []:
                if m.get("Status") == "FAIL":
                    cause = m.get("CauseMetadata", {})
                    lines = (cause.get("Code") or {}).get("Lines") or []
                    found.append(dict(
                        kind="misconfiguration", severity=m["Severity"], file=file,
                        line=cause.get("StartLine", 0), title=m.get("Title", m["ID"])[:300],
                        fix=m.get("Resolution", "")[:500],
                        code="\n".join(x.get("Content", "") for x in lines)[:800]))
    order = ["CRITICAL", "HIGH", "MEDIUM"]
    found = [f for f in found if f["kind"] == "secret" or f["severity"] in order]
    found.sort(key=lambda f: order.index(f["severity"]) if f["severity"] in order else 0)
    return found[:limit]


def git_changes(base):
    """Lines changed and file names between the base commit and HEAD."""
    out = subprocess.run(["git", "diff", "--numstat", "--no-renames", "-z", base, "HEAD"],
                         check=True, capture_output=True, text=True).stdout
    lines, files = 0, []
    for record in filter(None, out.split("\0")):
        added, deleted, path = record.split("\t", 2)
        files.append(path)
        if added != "-":                   # binary files have no line count
            lines += int(added) + int(deleted)
    return lines, files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", required=True)
    p.add_argument("--junit", required=True)
    p.add_argument("--coverage", required=True)
    p.add_argument("--gate", required=True, help="SonarQube quality gate JSON")
    p.add_argument("--trivy", required=True, nargs="+", help="one or more JSON reports")
    p.add_argument("--base", default="HEAD~1", help="commit to compare with")
    p.add_argument("--out", default="evidence.json")
    args = p.parse_args()

    lines, files = git_changes(args.base)
    evidence = {
        "version": args.version,
        "tests_passed": tests_passed(args.junit),
        **count_findings(args.trivy),
        "coverage": coverage_percent(args.coverage),
        "quality_gate_passed": gate_passed(args.gate),
        "lines_changed": lines,
        "changed_files": files,
        "findings": finding_details(args.trivy),
    }
    with open(args.out, "w") as f:
        json.dump(evidence, f, indent=2)
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
