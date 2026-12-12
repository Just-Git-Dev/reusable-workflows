#!/usr/bin/env python3
"""Cases for scripts/check_pinned_actions.py: third-party refs need a SHA; this repo's own
composite actions and workflows MUST be pinned as @<40 lowercase hex> + `# vX.Y.Z` equal to the
file's WORKFLOW_VERSION (plan 2026-12-12-sha-stamp-inner-pins 5.4; the release stamp writes the
SHA). An exact tag form, no stamp, or a comment that differs from the stamp fails."""
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_pinned_actions.py"
SHA = "a" * 40

STAMP = "v4.1.0"   # the fixture's WORKFLOW_VERSION line
OWN = "Just-Git-Dev/reusable-workflows"

CASES = [
    # (name, uses line, expected rc[, stamp: fixture WORKFLOW_VERSION, default STAMP, None = none])
    ("third-party SHA passes", f"uses: actions/checkout@{SHA} # v5.0.0", 0),
    ("third-party tag fails", "uses: actions/checkout@v5", 1),
    ("third-party SHA passes in a file with no stamp", f"uses: actions/checkout@{SHA} # v5.0.0", 0, None),
    # Flipped 2026-12-12 (plan 5.4): an own ref passes only as @<40 lowercase hex> + `# vX.Y.Z`
    # equal to the file's WORKFLOW_VERSION; the release stamp now writes the SHA.
    ("own action SHA with the stamp's comment passes",
     f"uses: {OWN}/actions/sync-bundle-key@{SHA} # {STAMP}", 0),
    ("own reusable WORKFLOW SHA with the stamp's comment passes",
     f"uses: {OWN}/.github/workflows/x.yml@{SHA} # {STAMP}", 0),
    ("own action exact tag fails (flipped: SHA form is now required)",
     f"uses: {OWN}/actions/sync-bundle-key@v4.1.0", 1),
    ("own reusable WORKFLOW exact tag fails (flipped: SHA form is now required)",
     f"uses: {OWN}/.github/workflows/x.yml@v4.1.0", 1),
    ("own action SHA in a file with no stamp fails",
     f"uses: {OWN}/actions/sync-bundle-key@{SHA} # {STAMP}", 1, None),
    ("own action SHA with a comment newer than the stamp fails (Dependabot guard)",
     f"uses: {OWN}/actions/sync-bundle-key@{SHA} # v4.2.0", 1),
    ("own action SHA with an older comment fails",
     f"uses: {OWN}/actions/check-release-gate@{SHA} # v3.7.0", 1),
    ("own reusable WORKFLOW SHA with a newer comment fails",
     f"uses: {OWN}/.github/workflows/x.yml@{SHA} # v4.2.0", 1),
    ("own action SHA with no comment fails",
     f"uses: {OWN}/actions/sync-bundle-key@{SHA}", 1),
    ("own action short SHA fails",
     f"uses: {OWN}/actions/sync-bundle-key@{'a' * 7} # {STAMP}", 1),
    ("own action uppercase SHA fails",
     f"uses: {OWN}/actions/sync-bundle-key@{'A' * 40} # {STAMP}", 1),
    ("own action partial tag fails",
     f"uses: {OWN}/actions/sync-bundle-key@v4", 1),
    ("own action branch fails",
     f"uses: {OWN}/actions/sync-bundle-key@main", 1),
    ("own action pre-release tag fails",
     f"uses: {OWN}/actions/sync-bundle-key@v4.1.0-rc1", 1),
    ("own reusable WORKFLOW branch fails",
     f"uses: {OWN}/.github/workflows/x.yml@main", 1),
    ("own reusable WORKFLOW partial tag fails",
     f"uses: {OWN}/.github/workflows/x.yml@v4", 1),
    ("own reusable WORKFLOW non-yml path fails",
     f"uses: {OWN}/.github/workflows/x.sh@v4.1.0", 1),
    ("dot-dot action name fails",
     f"uses: {OWN}/actions/..@v4.1.0", 1),
    ("look-alike org fails",
     "uses: Just-Git-Dev-evil/reusable-workflows/actions/sync-bundle-key@v4.1.0", 1),
]


def run(line, stamp=STAMP):
    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d:
        p = pathlib.Path(d) / "w.yml"
        head = f"env:\n  WORKFLOW_VERSION: {stamp}\n" if stamp else ""
        p.write_text(f"{head}jobs:\n  j:\n    steps:\n      - {line}\n", encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), d], capture_output=True, text=True)


def main():
    failed = 0
    for name, line, want, *rest in CASES:
        r = run(line, *rest)
        ok = r.returncode == want
        failed += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {name} (rc={r.returncode}, want {want})")
    # Plan 6: dependabot must leave own refs to the release stamp.
    dep = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    ok = re.search(r"ignore:[\s\S]*dependency-name:\s*[\"']?Just-Git-Dev/reusable-workflows/\*", dep) is not None
    failed += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} dependabot.yml ignores own refs (dependency-name {OWN}/*)")
    print(f"{len(CASES) + 1} cases ran, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
