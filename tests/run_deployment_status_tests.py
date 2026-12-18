#!/usr/bin/env python3
"""Record GitHub Deployment step: the status description must fit GitHub's 140-character limit.

The real step body is read from each workflow (deploy-cloud-run, deploy-gke-service, promote-image,
rollback-service) and run under `bash -e -o pipefail` against a stub `gh` that refuses a deployment
status description over 140 characters with a 422, as the GitHub API does. The Deployment's own
description is not limited that way and keeps the full text.

Cases per workflow: 141, 140 and 139 characters (cut to 140, never more), multibyte text (cut at a
character, never invalid), a refused status (the reason is printed, no "recorded" line, exit 0), an API
answer that tries to inject a workflow command or leak the token (neutralised).

Usage:  python3 tests/run_deployment_status_tests.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
STEP = "Record GitHub Deployment"
TOKEN = "ghs_TESTTOKEN0123456789"
DASH = "\N{EM DASH}"
# workflow -> the status description the step builds for IMAGE (REASON empty)
PREFIX = {"deploy-cloud-run": "deploy ", "deploy-gke-service": "deploy ",
          "promote-image": "promote ", "rollback-service": "rollback to "}
CASES = 0
FAILURES = []

STUB_GH = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
d = os.environ["STUB_DIR"]
mode = open(d + "/mode").read().strip()
if a[1].endswith("/deployments"):
    body = json.loads(sys.stdin.read())
    json.dump(body, open(d + "/created.json", "w"))
    print(7)
    sys.exit(0)
desc = None
for x in a:
    if x.startswith("description="):
        desc = x[len("description="):]
if mode == "fail":
    sys.stderr.write(os.environ.get("STUB_ERR", "boom"))
    sys.exit(1)
if len(desc) > 140:
    sys.stdout.write(json.dumps({"message": "Validation Failed", "errors": [{"resource": "DeploymentStatus",
                     "code": "custom", "field": "description", "message": "description is too long (maximum is 140 characters)"}]}))
    sys.stderr.write("gh: Validation Failed (HTTP 422)\n")
    sys.exit(1)
open(d + "/status.txt", "w", encoding="utf-8").write(desc)
'''


def ck(name, ok, detail=""):
    global CASES
    CASES += 1
    if ok:
        print("ok   " + name)
    else:
        FAILURES.append(name)
        print("FAIL " + name + (": " + str(detail)[:300] if detail else ""))


def step_body(wf):
    doc = yaml.safe_load((WF / (wf + ".yml")).read_text())
    for job in doc["jobs"].values():
        for s in job["steps"]:
            if str(s.get("name", "")).startswith(STEP):
                return s["run"]
    raise SystemExit("no '%s' step in %s" % (STEP, wf))


def run(wf, image, reason="", mode="limit", err=None):
    """Run the step body; return (rc, output, created deployment body, status description or None)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        gh = tmp / "bin" / "gh"
        gh.write_text(STUB_GH)
        gh.chmod(0o755)
        (tmp / "mode").write_text(mode)
        env = {"PATH": str(tmp / "bin") + os.pathsep + os.environ["PATH"], "HOME": str(tmp), "STUB_DIR": str(tmp),
               "GH_TOKEN": TOKEN, "REPO": "o/r", "COMMIT": "abc123", "ENVIRONMENT": "stage", "IMAGE": image,
               "REASON": reason, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
        if err is not None:
            env["STUB_ERR"] = err
        p = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", step_body(wf)], env=env, cwd=tmp,
                           capture_output=True)
        out = (p.stdout + p.stderr).decode("utf-8", "replace")
        created = json.loads((tmp / "created.json").read_text()) if (tmp / "created.json").exists() else None
        st = (tmp / "status.txt").read_bytes() if (tmp / "status.txt").exists() else None
        return p.returncode, out, created, st


def main():
    for wf, prefix in PREFIX.items():
        for total in (141, 140, 139):
            image = "x" * (total - len(prefix))
            rc, out, created, st = run(wf, image)
            want = prefix + image
            got = st.decode("utf-8") if st is not None else None
            ck("%s %d chars: exit 0" % (wf, total), rc == 0, out)
            ck("%s %d chars: the status is recorded, at most 140 characters" % (wf, total),
               got is not None and len(got) <= 140, out)
            ck("%s %d chars: the status is the description, cut only past 140" % (wf, total),
               got == want[:140], "got %r" % got)
            ck("%s %d chars: 'recorded GitHub Deployment' printed" % (wf, total),
               "recorded GitHub Deployment #7" in out, out)
            ck("%s %d chars: the Deployment keeps the full description" % (wf, total),
               created is not None and created["description"] == want, created and created["description"])
        # multibyte: 100 em dashes = 100 characters but 300 bytes; the cut must leave valid text
        if wf == "rollback-service":
            rc, out, created, st = run(wf, "i", reason=DASH * 100)
        else:
            rc, out, created, st = run(wf, DASH * 100)
        try:
            got = st.decode("utf-8") if st is not None else None
        except UnicodeDecodeError:
            got = None
        ck("%s multibyte: status recorded, valid UTF-8, at most 140 characters" % wf,
           rc == 0 and got is not None and len(got) <= 140 and len(got.encode("utf-8")) <= 140, (rc, st, out))
        # a refused status: reason printed, no 'recorded' line, exit 0
        rc, out, created, st = run(wf, "img", mode="fail", err="gh: Validation Failed (HTTP 422)")
        ck("%s refused status: exit 0 (the deploy already happened)" % wf, rc == 0, out)
        ck("%s refused status: the warning says why" % wf,
           "status update failed" in out and "Validation Failed (HTTP 422)" in out, out)
        ck("%s refused status: no 'recorded GitHub Deployment' line" % wf,
           "recorded GitHub Deployment" not in out, out)
        # an API answer that injects commands and echoes the token
        evil = "bad\n::error::injected\r\n::set-output name=a::b\n:::stop-commands::x token=" + TOKEN + " " + "z" * 600
        rc, out, created, st = run(wf, "img", mode="fail", err=evil)
        lines = out.splitlines()
        ck("%s injection: exit 0 and no 'recorded' line" % wf,
           rc == 0 and "recorded GitHub Deployment" not in out, out)
        ck("%s injection: only our own ::warning:: starts a workflow command" % wf,
           all((not l.startswith("::")) or l.startswith("::warning::deployment #7") for l in lines), lines)
        ck("%s injection: the answer is one line, with no carriage return" % wf,
           "\r" not in out and len(lines) == 1 and "status update failed" in out, lines)
        ck("%s injection: no '::' inside the quoted answer" % wf,
           all("::" not in l.split("failed:", 1)[-1] for l in lines), lines)
        ck("%s injection: the token is never printed" % wf, TOKEN not in out, out)
        ck("%s injection: the answer is shortened" % wf, len(out) < 500, len(out))
    print("\n%d cases, %d failed" % (CASES, len(FAILURES)))
    for f in FAILURES:
        print("  FAILED: " + f)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
