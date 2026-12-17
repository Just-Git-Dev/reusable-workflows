#!/usr/bin/env python3
"""The config-manifest artifact is named per target, and its upload overwrites.

Why this exists: `deploy-cloud-run` and `cloud-run-update` both uploaded the artifact as the fixed name
`config-manifest`, with no `overwrite`. One caller run that calls them twice (two services, or an update
plus a deploy) made the second upload fail, because an artifact name is unique within a run
(actions/upload-artifact fails on an existing name unless `overwrite: true`). By then the service is
live, so the job went red and the caller's later jobs were skipped.

The name is rendered here from the workflow's own `name:` expression, for given inputs, and compared:
different targets must differ, and only identical targets may share a name. `overwrite: true` is what
lets the same target twice (or "Re-run failed jobs") replace the artifact instead of failing.

Usage:  python3 tests/run_manifest_artifact_name_tests.py
"""

import itertools
import os
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = Path(os.environ.get("MANIFEST_TEST_WORKFLOWS") or ROOT / ".github" / "workflows")   # an override lets a mutation run on a copy
FAILURES = []
CASES = 0
UPLOAD = "Upload config manifest"
# The characters actions/upload-artifact (the @actions/artifact bundled in it) refuses in a name.
BAD = set('"\\/:<>|*?\r\n')


def check(name, cond, detail=""):
    global CASES
    CASES += 1
    if cond:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name} {detail}"[:400])
        FAILURES.append(name)


def upload_step(wf, job):
    d = yaml.safe_load((WF / wf).read_text())
    for s in d["jobs"][job]["steps"]:
        if s.get("name") == UPLOAD:
            return s
    return {}


def render(expr, inputs):
    """Fill `${{ inputs.x }}` into the text. Anything else in an expression is left in, so the result
    carries a `${{` and the check for 'fully rendered' fails: the name must be plain text and inputs."""
    return re.sub(r"\$\{\{\s*inputs\.([a-z_]+)\s*\}\}", lambda m: str(inputs[m.group(1)]), str(expr))


def name_for(wf, job, **inputs):
    return render(upload_step(wf, job).get("with", {}).get("name", ""), inputs)


T = dict(gcp_project="p-one", gcp_region="asia-southeast1", service="api")
DEPLOY = ("deploy-cloud-run.yml", "deploy")
UPDATE = ("cloud-run-update.yml", "update")


def main():
    print("steps")
    for wf, job in (DEPLOY, UPDATE):
        s = upload_step(wf, job)
        w = s.get("with", {})
        check(f"{wf}: the upload step exists", bool(s))
        check(f"{wf}: overwrite is true", w.get("overwrite") is True, w.get("overwrite"))
        check(f"{wf}: the file is still config-manifest.json",
              str(w.get("path", "")).endswith("/config-manifest.json"), w.get("path"))
        n = name_for(wf, job, **T)
        check(f"{wf}: the name renders from plain text and inputs only", "${{" not in n and n != "", n)
        check(f"{wf}: the name has no character the upload action refuses", not (set(n) & BAD), n)

    print("the upload step is pinned in full")
    for (wf, job), kind in ((DEPLOY, "deploy"), (UPDATE, "update")):
        steps = yaml.safe_load((WF / wf).read_text())["jobs"][job]["steps"]
        ups = [s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
        check(f"{wf}: exactly one upload-artifact step in the job", len(ups) == 1, len(ups))
        s = upload_step(wf, job)
        check(f"{wf}: the step's if is the manifest step's success",
              s.get("if") == "${{ steps.manifest.conclusion == 'success' }}", s.get("if"))
        want_with = {
            "name": f"config-manifest-{kind}-${{{{ inputs.gcp_project }}}}-${{{{ inputs.gcp_region }}}}-${{{{ inputs.service }}}}",
            "path": "${{ runner.temp }}/config-manifest.json",
            "overwrite": True,
            "retention-days": "${{ inputs.manifest_retention_days }}",
        }
        check(f"{wf}: the with keys and values are exactly these", s.get("with") == want_with, s.get("with"))
    up_d, up_u = upload_step(*DEPLOY).get("uses", ""), upload_step(*UPDATE).get("uses", "")
    check("both steps use the same SHA-pinned upload-artifact",
          up_d == up_u and re.fullmatch(r"actions/upload-artifact@[0-9a-f]{40}", up_d) is not None, (up_d, up_u))

    print("name shape")
    check("deploy name", name_for(*DEPLOY, **T) == "config-manifest-deploy-p-one-asia-southeast1-api",
          name_for(*DEPLOY, **T))
    check("update name", name_for(*UPDATE, **T) == "config-manifest-update-p-one-asia-southeast1-api",
          name_for(*UPDATE, **T))

    print("different targets differ")
    base = {"deploy": name_for(*DEPLOY, **T), "update": name_for(*UPDATE, **T)}
    check("two services differ (deploy)", name_for(*DEPLOY, **dict(T, service="web")) != base["deploy"])
    check("two services differ (update)", name_for(*UPDATE, **dict(T, service="web")) != base["update"])
    check("two regions differ (deploy)", name_for(*DEPLOY, **dict(T, gcp_region="us-central1")) != base["deploy"])
    check("two regions differ (update)", name_for(*UPDATE, **dict(T, gcp_region="us-central1")) != base["update"])
    check("two projects differ (deploy)", name_for(*DEPLOY, **dict(T, gcp_project="p-two")) != base["deploy"])
    check("two projects differ (update)", name_for(*UPDATE, **dict(T, gcp_project="p-two")) != base["update"])
    check("update and deploy of one service differ", base["update"] != base["deploy"])

    print("only identical targets share a name")
    projects, regions, services = ("p-one", "p-two"), ("asia-southeast1", "us-central1"), ("api", "web")
    seen = {}
    for (wf, job), p, r, s in itertools.product((DEPLOY, UPDATE), projects, regions, services):
        key = (job, p, r, s)
        seen.setdefault(name_for(wf, job, gcp_project=p, gcp_region=r, service=s), []).append(key)
    check("every one of 16 targets has its own name (16 examined)", len(seen) == 16 and all(len(v) == 1 for v in seen.values()),
          {k: v for k, v in seen.items() if len(v) > 1})
    check("the same target renders the same name", name_for(*DEPLOY, **T) == name_for(*DEPLOY, **dict(T)))

    if FAILURES:
        print(f"\n{len(FAILURES)} of {CASES} cases failed")
        return 1
    print(f"\nall {CASES} manifest-artifact-name cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
