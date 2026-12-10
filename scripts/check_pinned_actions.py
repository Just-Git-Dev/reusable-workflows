#!/usr/bin/env python3
"""Reject `uses: owner/repo@ref` where ref is not a 40-char hex SHA, under the given dirs.

This was an inline `grep -rnP` in ci.yml. BSD grep (macOS) has no -P, so the same line run
locally errored and the step still reported success; a regex in Python behaves identically
on every machine. Local (`./...`) refs are excluded by `[^./]`. Prints how many files and
`uses:` lines it examined and fails when it examined none.

Usage: check_pinned_actions.py [DIR ...]   (default: .github/workflows actions)
"""
import pathlib
import re
import sys

USES = re.compile(r'^\s*(-\s*)?uses:\s*(?P<target>[^./][^@]+)@(?P<ref>\S*)')
SHA = re.compile(r'[0-9a-f]{40}\s*($|#)')
# This repo's own composite actions may be pinned to an exact release tag (owner ruling,
# 2026-10-21): a wrapper workflow cannot SHA-pin an action that first exists in its own release
# commit, and stamp_version.py sweeps this exact form at release. Nothing looser is exempt.
# Owner ruling R15, 2026-12-05: the same exact-tag form is accepted for this repo's own reusable
# workflows (`.github/workflows/<name>.yml`); env-up chains several, and a commit SHA cannot work
# because the release stamp rewrites the tag in the same commit. A branch or moving tag still fails.
OWN_ACTION = re.compile(r'Just-Git-Dev/reusable-workflows/'
                        r'(actions/[A-Za-z0-9][A-Za-z0-9._-]*|\.github/workflows/[A-Za-z0-9][A-Za-z0-9._-]*\.ya?ml)$')
# 2026-12-10: the exact tag is REQUIRED for our own refs; a SHA fails. stamp_version.py sweeps only
# the tag form, so a SHA pin silently keeps an old copy: release-plan.yml shipped v6.8.1 still
# calling check-release-gate v6.4.1 (e13d4ab), without the gate fix that v6.8.1 released.
OWN_TAG = re.compile(r'v\d+\.\d+\.\d+\s*($|#)')


def main(argv):
    roots = [pathlib.Path(a) for a in (argv[1:] or [".github/workflows", "actions"])]
    missing = [str(r) for r in roots if not r.exists()]
    if missing:
        print(f"::error::path(s) not found: {', '.join(missing)}; a missing root must not pass silently")
        return 1
    files = []
    for root in roots:
        files += list(root.rglob("*.yml")) + list(root.rglob("*.yaml"))
    files.sort()
    bad, own_bad, uses = [], [], 0
    for f in files:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            m = USES.match(line)
            if not m:
                continue
            uses += 1
            ref = line[m.start("ref"):]
            if OWN_ACTION.match(m.group("target")):
                if not OWN_TAG.match(ref):
                    own_bad.append(f"{f}:{n}:{line.strip()}")
                continue
            if not SHA.match(ref):
                bad.append(f"{f}:{n}:{line.strip()}")
    if not files or not uses:
        print(f"::error::examined {len(files)} files / {uses} uses: lines under "
              f"{', '.join(map(str, roots))}; expected some")
        return 1
    if bad:
        print("\n".join(bad))
        print("::error::Third-party actions must be pinned to a full commit SHA.")
    if own_bad:
        print("\n".join(own_bad))
        print("::error::This repo's own actions/workflows must be pinned to an exact vX.Y.Z tag "
              "(stamp_version.py sweeps it at release; a SHA keeps an old copy).")
    if bad or own_bad:
        return 1
    print(f"All third-party action references are SHA-pinned "
          f"(examined {uses} uses: lines in {len(files)} files).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
