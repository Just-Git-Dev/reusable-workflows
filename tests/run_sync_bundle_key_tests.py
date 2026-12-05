#!/usr/bin/env python3
"""read-current-bundle.sh (actions/sync-bundle-key): how the first `gcloud secrets describe`
failure is classified.

Bug (consumer report, 2026-12-04): any describe failure read as "does not exist", so a caller SA
without IAM on the bundle was sent looking for a missing secret. Spec: PERMISSION_DENIED names the
secret, the active account, "permission denied" and the repos-secrets (F8) hint; NOT_FOUND keeps
"does not exist"; anything else passes gcloud's stderr through verbatim; stderr is only read to
classify, never mixed into data.

Usage:  python3 tests/run_sync_bundle_key_tests.py
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "actions" / "sync-bundle-key" / "read-current-bundle.sh"
SA = "stage-deployer@proj.iam.gserviceaccount.com"
CASES = 0
FAILURES = []


def check(name, ok, detail=""):
    global CASES
    CASES += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        FAILURES.append(name)
        print(f"       {detail}")


def run(describe, versions=""):
    """describe: shell snippet run when `secrets describe` is called (may write stderr / exit)."""
    gcloud = f'''#!/usr/bin/env bash
case "$*" in
  "config get-value account"*|"auth list"*) echo "{SA}"; exit 0 ;;
  "secrets describe"*) {describe} ;;
  "secrets versions list"*) echo "WARNING: noisy" >&2; echo "{versions}"; exit 0 ;;
  "secrets versions access"*) echo "K=V"; exit 0 ;;
esac
exit 0
'''
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        g = tmp / "bin" / "gcloud"
        g.write_text(gcloud)
        g.chmod(0o755)
        e = dict(os.environ, PATH=f"{tmp}/bin:{os.environ['PATH']}", BUNDLE_SECRET="stage-env",
                 GCP_PROJECT="proj", GITHUB_OUTPUT=str(tmp / "out"))
        body = SCRIPT.read_text().replace("/tmp/", f"{tmp}/")
        p = subprocess.run(["bash", "--noprofile", "--norc", "-c", body],
                           capture_output=True, text=True, env=e, cwd=tmp)
        b = tmp / "bundle.env"
        o = tmp / "out"
        return {"rc": p.returncode, "out": p.stdout + p.stderr,
                "bundle": b.read_text() if b.exists() else None,
                "outputs": o.read_text() if o.exists() else ""}


def main():
    print("\nread-current-bundle.sh · describe failure classification")
    r = run('echo "ERROR: (gcloud.secrets.describe) PERMISSION_DENIED: Permission denied on resource" >&2; exit 1')
    low = r["out"].lower()
    check("PERMISSION_DENIED: non-zero", r["rc"] != 0, r["out"])
    check("PERMISSION_DENIED: names the secret", "stage-env" in r["out"], r["out"])
    check("PERMISSION_DENIED: names the active account", SA in r["out"], r["out"])
    check("PERMISSION_DENIED: says permission denied", "permission denied" in low, r["out"])
    check("PERMISSION_DENIED: repos-secrets F8 hint",
          "repos-secrets" in r["out"] and "F8" in r["out"] and "docs/repos-secrets.md" in r["out"], r["out"])
    check("PERMISSION_DENIED: not mis-reported as missing", "does not exist" not in low, r["out"])

    r = run('echo "ERROR: HTTP 403 forbidden" >&2; exit 1')
    check("HTTP 403 classified as permission denied", "permission denied" in r["out"].lower(), r["out"])

    r = run('echo "ERROR: (gcloud.secrets.describe) NOT_FOUND: Secret [x] not found" >&2; exit 1')
    check("NOT_FOUND: non-zero", r["rc"] != 0, r["out"])
    check("NOT_FOUND: 'does not exist' message kept",
          "Secret stage-env does not exist in proj. Create it first." in r["out"], r["out"])
    check("NOT_FOUND: not called permission denied", "permission denied" not in r["out"].lower(), r["out"])

    # A project NUMBER containing "403" must not read as an HTTP 403.
    r = run('echo "ERROR: (gcloud.secrets.describe) NOT_FOUND: Secret [projects/814031/secrets/x] not found" >&2; exit 1')
    check("NOT_FOUND with 403 in project number: 'does not exist'",
          "does not exist" in r["out"] and "permission denied" not in r["out"].lower(), r["out"])

    r = run('echo "ERROR: (gcloud.secrets.describe) UNAVAILABLE: backend flake" >&2; exit 1')
    check("other error: non-zero", r["rc"] != 0, r["out"])
    check("other error: stderr verbatim", "UNAVAILABLE: backend flake" in r["out"], r["out"])
    check("other error: not mis-classified",
          "does not exist" not in r["out"] and "permission denied" not in r["out"].lower(), r["out"])

    r = run('echo "WARNING: stderr noise" >&2; exit 0', versions="7")
    check("success: rc 0", r["rc"] == 0, r["out"])
    check("success: bundle read", r["bundle"] == "K=V\n", repr(r["bundle"]))
    check("success: output set", "current_version=7" in r["outputs"], r["outputs"])
    r = run("exit 0", versions="")
    check("success, no enabled version: empty bundle", r["rc"] == 0 and r["bundle"] == "", r["out"])

    print(f"\n{CASES} cases ran, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
