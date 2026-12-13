#!/usr/bin/env python3
"""Reject `uses: owner/repo@ref` where ref is not a 40-char hex SHA, under the given dirs.
(This repo's own refs additionally need `# vX.Y.Z` equal to the file's WORKFLOW_VERSION.)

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
# This repo's own composite actions and reusable workflows must be pinned as
# `@<40 lowercase hex> # vX.Y.Z`, where vX.Y.Z equals the file's WORKFLOW_VERSION stamp. Rule: DECISIONS.md
# 2026-12-12 "Own inner calls and checkouts are SHA-stamped at release: supersedes tag-only pinning;
# owner answers Q1-Q8" (it supersedes the 2026-10-21 and R15 tag-only exemptions and the 2026-12-10
# "Own actions and workflows are pinned by exact tag only"). stamp_version.py writes the SHA at release.
# The comment must equal the stamp so a Dependabot bump of the comment alone, or a stale copy, fails
# (the 2026-12-10 RCA: a SHA pin that no sweep rewrote shipped an old check-release-gate). A file with
# no stamp cannot carry an own ref at all. Everything else (tag, short or uppercase SHA, branch) fails.
OWN_ACTION = re.compile(r'Just-Git-Dev/reusable-workflows/'
                        r'(actions/[A-Za-z0-9][A-Za-z0-9._-]*|\.github/workflows/[A-Za-z0-9][A-Za-z0-9._-]*\.ya?ml)$')
OWN_SHA = re.compile(r'[0-9a-f]{40}\s+#\s*(?P<ver>v\d+\.\d+\.\d+)\s*$')
STAMP = re.compile(r'^\s+WORKFLOW_VERSION:\s*(?P<ver>v\d+\.\d+\.\d+)\s*$', re.M)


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
        text = f.read_text(encoding="utf-8")
        st = STAMP.search(text)
        stamp = st.group("ver") if st else None
        for n, line in enumerate(text.splitlines(), 1):
            m = USES.match(line)
            if not m:
                continue
            uses += 1
            ref = line[m.start("ref"):]
            if OWN_ACTION.match(m.group("target")):
                om = OWN_SHA.match(ref)
                if not (om and stamp and om.group("ver") == stamp):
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
        print("::error::This repo's own actions/workflows must be pinned as @<40-hex sha> # vX.Y.Z "
              "with vX.Y.Z equal to the file's WORKFLOW_VERSION (stamp_version.py writes it at release).")
    if bad or own_bad:
        return 1
    print(f"All third-party action references are SHA-pinned "
          f"(examined {uses} uses: lines in {len(files)} files).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
