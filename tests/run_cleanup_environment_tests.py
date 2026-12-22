#!/usr/bin/env python3
"""Tests for the optional `environment` input of nine workflows (each docs page, "Running in an
environment"): cleanup-gar-images, cleanup-cloud-run-revisions, cleanup-secret-versions,
retire-gar-packages, service-alerts, validate-alerts, bootstrap-dashboards, verify-metrics-arrival,
neon-backup.

E1 each workflow declares `environment`: type string, not required, default ''.
E2 every job that requests a GCP login (a google-github-actions/auth step) sets the job-level
   `environment:` to exactly the expression below, so '' means no environment at all.
E3 each workflow has at least one such job (a guard against a check that examines nothing).

Every check prints how many items it examined and fails unless that is the expected number.

Usage:  python3 tests/run_cleanup_environment_tests.py
        CLEANUP_ENV_WORKFLOWS=<dir> python3 ...   # the same checks on a copy of the nine files
"""
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = Path(os.environ.get("CLEANUP_ENV_WORKFLOWS") or ROOT / ".github" / "workflows")
WORKFLOWS = ["cleanup-gar-images.yml", "cleanup-cloud-run-revisions.yml",
             "cleanup-secret-versions.yml", "retire-gar-packages.yml", "service-alerts.yml",
             "validate-alerts.yml", "bootstrap-dashboards.yml", "verify-metrics-arrival.yml", "neon-backup.yml"]
AUTH = "google-github-actions/auth@"
EXPR = "${{ inputs.environment != '' && inputs.environment || null }}"
FAILURES = []


def load(name):
    doc = yaml.safe_load((WF / name).read_text())
    # PyYAML reads the key `on` as the boolean True
    on = doc.get("on", doc.get(True))
    return on["workflow_call"]["inputs"], doc["jobs"]


def login_jobs(jobs):
    return {n: j for n, j in jobs.items()
            if any(str(s.get("uses", "")).startswith(AUTH) for s in j.get("steps", []))}


def report(label, ok, examined, expected, detail=""):
    if examined != expected:
        ok, detail = False, f"examined {examined}, expected {expected}. {detail}"
    print(f"  {'PASS' if ok else 'FAIL'}  {label} (examined {examined})" + (f"  {detail}" if detail and not ok else ""))
    if not ok:
        FAILURES.append(label)


def e1():
    bad = []
    for w in WORKFLOWS:
        inp = load(w)[0].get("environment")
        want = {"type": "string", "required": False, "default": ""}
        got = {k: (inp or {}).get(k) for k in want}
        if inp is None or got != want:
            bad.append(f"{w}: {got if inp else 'input missing'}")
    report("E1 `environment` is a string input, not required, default ''", not bad, len(WORKFLOWS), 9, "; ".join(bad))


def e2():
    bad, n = [], 0
    for w in WORKFLOWS:
        for name, job in login_jobs(load(w)[1]).items():
            n += 1
            if job.get("environment") != EXPR:
                bad.append(f"{w} job {name}: {job.get('environment')!r}")
    report("E2 every job with a GCP login sets the environment expression", not bad, n, 9, "; ".join(bad))


def e3():
    empty = [w for w in WORKFLOWS if not login_jobs(load(w)[1])]
    report("E3 each workflow has a job with a GCP login", not empty, len(WORKFLOWS) - len(empty), 9, ", ".join(empty))


def main():
    print(f"cleanup environment tests on {WF}")
    for t in (e1, e2, e3):
        t()
    if FAILURES:
        print(f"\n{len(FAILURES)} FAILED: {', '.join(x.split()[0] for x in FAILURES)}")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
