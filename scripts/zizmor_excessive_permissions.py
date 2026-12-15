#!/usr/bin/env python3
"""Make zizmor's `excessive-permissions` rule an ACTIVE gate for the workflows and actions.

zizmor's default persona (`regular`) hides this rule, so `make zizmor` alone reports nothing even
for `permissions: write-all` (checked with zizmor 1.31.1). zizmor has no per-rule persona, so this
runs it a second time with `--persona pedantic` and keeps ONLY `excessive-permissions` findings that
the policy in zizmor.yml does not ignore. Every other pedantic rule is dropped on purpose: a new
finding of another rule can neither fail the build nor add noise here.

A positive control runs first: the two fixtures in tests/fixtures/zizmor-excessive-permissions/
(`write-all` at workflow level, and on the job; both `on: workflow_call`) must BOTH be reported.
If either is not, the gate is inactive and this exits 1, never "no findings".

Usage:  python3 scripts/zizmor_excessive_permissions.py [--root DIR]
Exit:   0 clean, 1 findings or inactive control, 2 zizmor could not run.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

RULE = "excessive-permissions"
FIXTURES = ("workflow-level.yml", "job-level.yml")


def run_zizmor(args, cwd, rule=RULE, no_ignores=False):
    """Return (findings for `rule`, number of inputs zizmor completed). Ignored findings are left out
    unless `no_ignores`."""
    # --strict-collection: zizmor otherwise SKIPS a file it cannot parse (a WARN, rc 0), leaving it unaudited.
    cmd = ["zizmor", "--offline", "--no-progress", "--no-exit-codes", "--strict-collection",
           "--persona", "pedantic", "--config", "zizmor.yml", "--format", "json",
           *(["--no-ignores"] if no_ignores else []), *args]
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        print(f"zizmor failed (rc={p.returncode}): {p.stderr.strip()[:400]}", file=sys.stderr)
        sys.exit(2)
    try:
        findings = json.loads(p.stdout)
    except ValueError:
        print(f"zizmor printed no JSON: {p.stdout[:200]!r} {p.stderr[:200]!r}", file=sys.stderr)
        sys.exit(2)
    examined = len(set(re.findall(r"completed (\S+)", p.stderr)))
    hits = [f for f in findings if f["ident"] == rule and (no_ignores or not f.get("ignored"))]
    return hits, examined


def count_inputs(root):
    """Workflow and action files on disk, counted independently of zizmor."""
    wf = [p for ext in ("yml", "yaml") for p in (root / ".github" / "workflows").glob(f"*.{ext}")]
    act = [p for ext in ("yml", "yaml") for p in (root / "actions").glob(f"*/action.{ext}")]
    return len(wf) + len(act)


def where(f):
    s = f["locations"][0]["symbolic"]
    return f"{s['key']['Local']['verbatim_path']}: {s['annotation']}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root).resolve()

    fx = root / "tests" / "fixtures" / "zizmor-excessive-permissions"
    missing = []
    for name in FIXTURES:
        path = fx / name
        if not path.is_file():
            print(f"{RULE}: control fixture {path} is missing")
            return 1
        hits, examined = run_zizmor([str(path)], root)
        if examined != 1 or not hits:
            missing.append(f"{name} (examined {examined}, reported {len(hits)})")
    if missing:
        print(f"{RULE}: the gate is INACTIVE: positive control not reported for " + "; ".join(missing))
        return 1

    # Every run, fixtures included, passes `--config zizmor.yml` (see run_zizmor), so a `disable` or a
    # blanket waiver of this rule in the policy silences the control and fails the gate.
    hits, examined = run_zizmor([".github/workflows", "actions"], root)
    found = count_inputs(root)
    if examined == 0 or examined != found:
        print(f"{RULE}: zizmor examined {examined} files but {found} workflow and action files exist; "
              "refusing to call that clean")
        return 1
    for f in hits:
        print(f"  {where(f)}")
    print(f"{RULE}: examined {examined} files, {len(hits)} findings; "
          f"positive control reported both fixtures ({', '.join(FIXTURES)})")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
