#!/usr/bin/env python3
"""Release gate: the commit about to be tagged must carry a green `all green` check-run.

ci.yml's `all-green` job (name: "all green") aggregates every required CI job, so its conclusion on
the exact commit is the one fact a release needs. Polls the check-runs API (needs `checks: read`)
until that check-run is completed, up to a deadline, then passes only on conclusion `success`.
Fails on: no check-run of that name (never skipped, never "assumed ok"), still running at the
deadline, any other conclusion, an API error. Always says how many check-runs it examined.

The deadline is 15 min: main's slowest CI job took 269 s (2026-12-14), so this is ~3x that, enough
for a queued runner or a re-run, short enough that a stuck CI does not hold a release for long.

Usage:  GH_TOKEN=... python3 scripts/check_release_green.py --repo OWNER/REPO --sha <40-hex>
"""
import argparse
import json
import re
import subprocess
import sys
import time

CHECK_NAME = "all green"
DEADLINE_SECONDS = 900
INTERVAL_SECONDS = 15


def gh_fetch(repo):
    """Return a fetch(sha) -> list of check-run dicts, via `gh api` (all pages)."""
    def fetch(sha):
        p = subprocess.run(
            ["gh", "api", "--paginate", f"repos/{repo}/commits/{sha}/check-runs?per_page=100",
             "--jq", ".check_runs[]"],
            capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"gh api failed (rc {p.returncode}): {p.stderr.strip()}")
        return [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
    return fetch


def wait_for_green(sha, fetch, deadline, interval, sleep=time.sleep, clock=time.monotonic):
    """0 only when the newest `all green` check-run on sha completed with success."""
    start = clock()
    while True:
        try:
            runs = fetch(sha)
        except Exception as e:  # any fetch error blocks the release
            print(f"release-green: cannot read check-runs for {sha}: {e}", file=sys.stderr)
            return 1
        named = [r for r in runs if r.get("name") == CHECK_NAME]
        note = f"examined {len(runs)} check-run(s) on {sha}"
        if named:
            newest = max(named, key=lambda r: r.get("id", 0))  # a re-run adds a newer one
            if newest.get("status") == "completed":
                if newest.get("conclusion") == "success":
                    print(f"release-green: {note}; '{CHECK_NAME}' succeeded")
                    return 0
                print(f"release-green: {note}; '{CHECK_NAME}' concluded "
                      f"{newest.get('conclusion')!r}, not success", file=sys.stderr)
                return 1
            state = f"'{CHECK_NAME}' is {newest.get('status')}"
        else:
            state = f"no check-run named '{CHECK_NAME}' yet"
        if clock() - start >= deadline:
            print(f"release-green: {note}; {state} at the {deadline}s deadline", file=sys.stderr)
            return 1
        print(f"release-green: {note}; {state}; waiting")
        sleep(interval)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--deadline", type=int, default=DEADLINE_SECONDS)
    ap.add_argument("--interval", type=int, default=INTERVAL_SECONDS)
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.sha):
        print(f"release-green: --sha must be a full 40-hex commit, got {a.sha!r}", file=sys.stderr)
        return 1
    return wait_for_green(a.sha, gh_fetch(a.repo), a.deadline, a.interval)


if __name__ == "__main__":
    sys.exit(main())
