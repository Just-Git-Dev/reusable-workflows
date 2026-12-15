#!/usr/bin/env python3
"""Tests for unit X1: the Google credentials file must not sit in the Docker build context.

The auth action writes gha-creds-<random>.json into $GITHUB_WORKSPACE, which is the build context.
(1) Wiring, over every workflow: in a job where the auth action is followed by an image build
    (docker/build-push-action, or `docker build` / `docker buildx build` in a run: body), the move
    step stands directly after the auth step, wired with CREDS_FILE: ${{ env.GOOGLE_GHA_CREDS_PATH }}.
(2) Behaviour: the shipped step body (extracted from the YAML) is run under `bash -eo pipefail`
    with a fake file in a fake workspace.

Usage:  python3 tests/run_creds_out_of_context_tests.py
"""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WFDIR = ROOT / ".github" / "workflows"
MOVE_STEP = "Move the Google credentials file out of the workspace"
AUTH_USES = "google-github-actions/auth@"
BUILD_RUN = re.compile(r"\bdocker\s+(buildx\s+build|build)\b")

FAILURES = []
CASES = 0


def check(name, cond, detail=""):
    global CASES
    CASES += 1
    if cond:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name} {detail}"[:400])
        FAILURES.append(name)


def is_build(step):
    if "docker/build-push-action@" in str(step.get("uses", "")):
        return True
    return bool(BUILD_RUN.search(step.get("run", "") or ""))


def wiring():
    workflows = auth_jobs = build_jobs = 0
    moves = {}
    for wf in sorted(WFDIR.glob("*.yml")):
        workflows += 1
        jobs = (yaml.safe_load(wf.read_text()) or {}).get("jobs") or {}
        for jname, job in jobs.items():
            steps = job.get("steps") or []
            auth = [i for i, s in enumerate(steps) if AUTH_USES in str(s.get("uses", ""))]
            if not auth:
                continue
            auth_jobs += 1
            builds = [i for i, s in enumerate(steps) if is_build(s) and i > auth[0]]
            if not builds:
                continue
            build_jobs += 1
            label = f"{wf.name}:{jname}"
            between = [s for s in steps[auth[0] + 1:builds[0]] if s.get("name") == MOVE_STEP]
            check(f"{label}: move step between auth and build", len(between) == 1)
            nxt = steps[auth[0] + 1] if auth[0] + 1 < len(steps) else {}
            check(f"{label}: move step directly after auth", nxt.get("name") == MOVE_STEP)
            if between:
                s = between[0]
                check(f"{label}: CREDS_FILE wired from GOOGLE_GHA_CREDS_PATH",
                      (s.get("env") or {}).get("CREDS_FILE") == "${{ env.GOOGLE_GHA_CREDS_PATH }}")
                check(f"{label}: move step uses shell: bash", s.get("shell") == "bash")
                moves[label] = s.get("run")
    print(f"examined {workflows} workflows, {auth_jobs} jobs with the auth action, "
          f"{build_jobs} with a later build")
    check("at least one job with auth followed by a build", build_jobs > 0)
    return moves


def run_body(body, creds_name):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ws, rt = tmp / "ws", tmp / "runner_temp"
        ws.mkdir()
        rt.mkdir()
        genv = tmp / "github_env"
        genv.write_text("")
        env = {"PATH": os.environ["PATH"], "RUNNER_TEMP": str(rt), "GITHUB_ENV": str(genv)}
        if creds_name:
            f = ws / creds_name
            f.write_text("{}")
            env["CREDS_FILE"] = str(f)
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", body], env=env, cwd=ws,
                           capture_output=True, text=True)
        return (p.returncode, sorted(x.name for x in ws.iterdir()),
                sorted(x.name for x in rt.iterdir()), genv.read_text().splitlines(), str(rt))


def behaviour(label, body):
    name = "gha-creds-abc123.json"
    rc, ws, rt, lines, rtdir = run_body(body, name)
    check(f"{label}: exits 0", rc == 0)
    check(f"{label}: no gha-creds-*.json left in workspace",
          not [n for n in ws if n.startswith("gha-creds-")], str(ws))
    check(f"{label}: file now in RUNNER_TEMP", rt == [name], str(rt))
    dest = f"{rtdir}/{name}"
    want = {f"GOOGLE_GHA_CREDS_PATH={dest}", f"GOOGLE_APPLICATION_CREDENTIALS={dest}",
            f"CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE={dest}"}
    check(f"{label}: three env lines", len(lines) == 3 and set(lines) == want, str(lines))
    rc, ws, rt, lines, _ = run_body(body, None)
    check(f"{label}: unset var exits 0, changes nothing", rc == 0 and not ws and not rt and not lines)


def main():
    moves = wiring()
    for label, body in moves.items():
        behaviour(label, body or "false")
    print(f"examined {CASES} cases, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
