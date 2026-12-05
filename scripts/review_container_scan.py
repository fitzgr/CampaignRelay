"""Print every high/critical finding and enforce the container scan threshold."""

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    results = report["Results"]
    if not {result["Class"] for result in results} >= {"os-pkgs", "lang-pkgs"}:
        raise SystemExit("Scan must include both OS and application packages.")

    critical = high = fixable_high = 0
    for result in results:
        for finding in result.get("Vulnerabilities") or []:
            severity = finding["Severity"]
            if severity not in {"HIGH", "CRITICAL"}:
                continue
            fixed = finding.get("FixedVersion")
            print(
                f"{severity} {finding['VulnerabilityID']} {finding['PkgName']} "
                f"{finding['InstalledVersion']} (fix: {fixed or 'none reported'})"
            )
            critical += severity == "CRITICAL"
            high += severity == "HIGH"
            fixable_high += severity == "HIGH" and bool(fixed)
    print(f"Critical: {critical} | High: {high} | Fixable high: {fixable_high}")
    return int(bool(critical or fixable_high))


if __name__ == "__main__":
    raise SystemExit(main())
