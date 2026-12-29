#!/usr/bin/env python3
"""Tests for the optional `github_environment` input of promote-image and rollback-service (each docs page,
"Running in a GitHub Environment") and for promote-image's `image_digest` output.

G1-G5 the input, the job-level `environment:` expression and what it gives; G6 the concurrency keys are
unchanged; G7-G8 the output and the step that reads it; G9 the equal-names refusal (promote-image only);
G10 the docs; G11 which shared workflows still sign in to Google with no Environment.

Every counted check prints how many items it examined and fails on another number. Step bodies run under
`bash -eo pipefail` against a stub `gcloud`.

Usage:  python3 tests/run_promote_rollback_environment_tests.py
"""
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_deploy_split_tests import ENV_EXPR, ev  # noqa: E402  the expression and its evaluator

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
TARGETS = {"promote-image": "promote", "rollback-service": "rollback"}
AUTH = "google-github-actions/auth@"
RESOLVE, RETAG, READ = "Resolve + validate tags", "Retag (server-side, no rebuild)", "Read the promoted digest"
GKE_AUTH = "Authenticate to GKE cluster (key-based)"
DIGEST = "sha256:" + "a" * 64
SRC_DIGEST = "sha256:" + "b" * 64
IMAGE, SOURCE = "h/p/r/api:v1.2.3", "h/p/r/api:abc123"
# the two keys of v8.9.0: this change must not move who waits for whom
KEYS = {
    "promote-image": "deploy-${{ inputs.gar_project }}-${{ inputs.image_name }}-"
                     "${{ inputs.environment != '' && inputs.environment || inputs.target_tag }}",
    "rollback-service": "deploy-${{ inputs.gar_project }}-${{ inputs.image_name }}-${{ inputs.environment }}",
}
# shared workflows that sign in to Google in a job with no Environment (TODO.md); shrink it, never grow it unseen
NO_ENVIRONMENT = ["cloud-run-update.yml/update", "deploy-cluster-keyed.yml/deploy",
                  "deploy-gke-service.yml/deploy", "manage-config-secrets.yml/manage"]
FAILURES = []


def check(label, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {label}" + ("" if ok else f"  {str(detail)[:600]}"))
    if not ok:
        FAILURES.append(label)


def doc(name):
    return yaml.safe_load((WF / f"{name}.yml").read_text())


def call(d):
    # PyYAML reads the key `on` as the boolean True
    return d.get("on", d.get(True))["workflow_call"]


def job_of(name):
    return doc(name)["jobs"][TARGETS[name]]


def steps(name):
    return job_of(name)["steps"]


def step(name, title):
    return next((s for s in steps(name) if s.get("name") == title), None)


def signs_in(job):
    return any(str(s.get("uses", "")).startswith(AUTH) for s in job.get("steps", []))


def run_body(body, env, gcloud="exit 0"):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        calls, out = tmp / "calls", tmp / "out"
        calls.write_text("")
        out.write_text("")
        g = tmp / "bin" / "gcloud"
        g.write_text(f'#!/usr/bin/env bash\necho "$*" >> {calls}\n{gcloud}\n')
        g.chmod(0o755)
        e = dict(os.environ, **env)
        e.update(PATH=f"{tmp}/bin:{os.environ['PATH']}", GITHUB_OUTPUT=str(out),
                 GITHUB_STEP_SUMMARY=str(tmp / "summary"))
        started = time.monotonic()
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
                           capture_output=True, text=True, env=e, cwd=tmp, timeout=60)
        return {"rc": p.returncode, "out": p.stdout + p.stderr, "calls": calls.read_text().splitlines(),
                "outputs": out.read_text().splitlines(), "seconds": time.monotonic() - started}


def g1_to_g5():
    want = {"type": "string", "required": False, "default": ""}
    for name in TARGETS:
        inp = call(doc(name))["inputs"].get("github_environment")
        got = {k: (inp or {}).get(k) for k in want}
        check(f"G1 {name}: input github_environment is a string, not required, default ''", got == want, inp)
        expr = job_of(name).get("environment")
        check(f"G2 {name}: the job's `environment:` is deploy-cloud-run's, character for character",
              expr == ENV_EXPR, repr(expr))
        if expr is None:
            check(f"G3 {name}: what the job's expression gives", False, "the job has no environment key")
            continue
        check(f"G3 {name}: unset gives null", ev(expr, {"github_environment": ""}) is None)
        for n in ("production", 'st"a\\ge'):
            got = ev(expr, {"github_environment": n})
            check(f"G3 {name}: {n!r} gives an object with the name and no GitHub deployment",
                  got == {"name": n, "deployment": False}, got)
    jobs = [(name, j) for name in TARGETS for j in doc(name)["jobs"].values()
            if signs_in(j) or "secrets." in yaml.safe_dump(j)]
    bad = [name for name, j in jobs if j.get("environment") != ENV_EXPR]
    check(f"G4 every job that signs in or reads a secret is in the Environment (examined {len(jobs)}, expected 2)",
          len(jobs) == 2 and not bad, bad)
    holders = [j for j in doc("rollback-service")["jobs"].values()
               if {"Guard revision bundle pin", "Shift traffic to revision"} <= {s.get("name") for s in j["steps"]}]
    check(f"G5 rollback-service: the to_revision job is in the Environment (examined {len(holders)}, expected 1)",
          len(holders) == 1 and holders[0].get("environment") == ENV_EXPR)


def g6():
    for name, key in KEYS.items():
        c = doc(name)["concurrency"]
        check(f"G6 {name}: the concurrency block is unchanged",
              c == {"group": key, "cancel-in-progress": False}, c)


def g7():
    d = doc("promote-image")
    outs = call(d)["outputs"]
    check("G7 workflow output image_digest is the job's",
          outs.get("image_digest", {}).get("value") == "${{ jobs.promote.outputs.image_digest }}", outs)
    jo = job_of("promote-image")["outputs"]
    check("G7 job output image_digest comes from the digest step",
          jo.get("image_digest") == "${{ steps.digest.outputs.digest }}", jo)
    check("G7 output image is unchanged", outs["image"]["value"] == "${{ jobs.promote.outputs.image }}"
          and jo["image"] == "${{ steps.ref.outputs.image }}", (outs["image"], jo))


def g8():
    s = step("promote-image", READ)
    if s is None:
        check(f"G8 step {READ!r} exists", False, "step not found")
        return
    names = [x.get("name") for x in steps("promote-image")]
    i = names.index(READ)
    check("G8e id digest, no `if:`, after the retag and before the GKE sign-in",
          s.get("id") == "digest" and "if" not in s and names[i - 1:i + 2] == [RETAG, READ, GKE_AUTH],
          (s.get("id"), s.get("if"), names[i - 1:i + 2]))
    want_env = {"IMAGE": "${{ steps.ref.outputs.image }}", "SOURCE": "${{ steps.ref.outputs.source }}",
                "DRY_RUN": "${{ inputs.dry_run }}"}
    check("G8e the step's env is wired", s.get("env") == want_env, s.get("env"))
    body = s["run"]
    check("G8e the read is limited to 60 seconds", 'timeout "${DIGEST_TIMEOUT:-60}" gcloud ' in body, body)
    env = {"IMAGE": IMAGE, "SOURCE": SOURCE, "DRY_RUN": "false"}
    answer = f'case "$*" in *{IMAGE}*) echo {DIGEST} ;; *{SOURCE}*) echo {SRC_DIGEST} ;; esac'
    for label, dry, ref, digest in (("G8a a real run reads the TARGET ref", "false", IMAGE, DIGEST),
                                    ("G8b a dry run reads the SOURCE ref", "true", SOURCE, SRC_DIGEST)):
        r = run_body(body, dict(env, DRY_RUN=dry), answer)
        check(label, r["rc"] == 0 and r["outputs"] == [f"digest={digest}"] and len(r["calls"]) == 1
              and ref in r["calls"][0].split() and "::warning::" not in r["out"], r)
    warning = f"::warning::could not read the digest of {IMAGE}: the image_digest output is empty"
    for label, stub, extra in (("G8c a failing read", "echo denied >&2; exit 1", {}),
                               ("G8c a read that never answers", "exec sleep 30", {"DIGEST_TIMEOUT": "1"}),
                               ("G8d a short digest", "echo sha256:abc", {}),
                               ("G8d an empty answer", "exit 0", {})):
        r = run_body(body, dict(env, **extra), stub)
        check(f"{label}: exit 0, the warning, an empty digest", r["rc"] == 0 and warning in r["out"].splitlines()
              and r["outputs"] == ["digest="] and r["seconds"] < 20, r)


def g9():
    s = step("promote-image", RESOLVE)
    base = {"REGION": "r", "IN_REGISTRY": "", "GAR_PROJECT": "p", "GAR_REPO": "repo", "IMAGE_NAME": "api",
            "SOURCE_TAG": "abc", "IN_TARGET": "v1.2.3", "REQUIRE_SEMVER": "true", "WAIT_SECONDS": "0",
            "TIMEOUT_MINUTES": "15"}
    msg = ("::error::environment and github_environment are both 'Stage'. Forward-only would read GitHub's own "
           "deployments as live. Use another label for environment.")
    r = run_body(s["run"], dict(base, GH_ENVIRONMENT="stage", ENVIRONMENT="Stage", ENFORCE_FORWARD_ONLY="true"))
    check("G9a equal names under forward-only are refused, whatever the letter case",
          r["rc"] == 1 and msg in r["out"].splitlines() and not r["outputs"], r)
    for label, gh, label_env, forward in (("forward-only off", "stage", "Stage", "false"),
                                          ("different labels", "stage", "api-stage", "true"),
                                          ("no github_environment", "", "stage", "true")):
        r = run_body(s["run"], dict(base, GH_ENVIRONMENT=gh, ENVIRONMENT=label_env, ENFORCE_FORWARD_ONLY=forward))
        check(f"G9b passes: {label}", r["rc"] == 0 and "github_environment" not in r["out"]
              and "image=r-docker.pkg.dev/p/repo/api:v1.2.3" in r["outputs"], r)
    want = {"GH_ENVIRONMENT": "${{ inputs.github_environment }}", "ENVIRONMENT": "${{ inputs.environment }}",
            "ENFORCE_FORWARD_ONLY": "${{ inputs.enforce_forward_only }}"}
    got = {k: s["env"].get(k) for k in want}
    check("G9c the step's env wires the three inputs", got == want, got)
    bodies = [str(x.get("run", "")) for x in steps("rollback-service")]
    check(f"G9d rollback-service has no such refusal (examined {len(bodies)} steps)",
          len(bodies) > 0 and not any("are both" in b for b in bodies))


def joined(path):
    """The page as one line: quote markers dropped and whitespace joined, so a wrapped sentence still matches."""
    return " ".join(re.sub(r"(?m)^>[ \t]?", "", (ROOT / "docs" / path).read_text()).split())


def g10():
    stale = ["cannot run in a GitHub Environment", "cannot run in an Environment",
             "is not offered in an Environment",
             "`rollback-service`, `promote-image` and `cloud-run-update` cannot"]
    pages = ["promote-image.md", "rollback-service.md", "deploy-cloud-run.md", "release-source.md"]
    found = [f"{p}: {f}" for p in pages for f in stale if f in joined(p)]
    check(f"G10 no page still says it cannot (examined {len(pages)} pages)", not found, found)
    check("G10 cloud-run-update is still named as unable",
          "`cloud-run-update` cannot" in joined("deploy-cloud-run.md"))
    for p in pages[:2]:
        raw, text = (ROOT / "docs" / p).read_text(), joined(p)
        check(f"G10 {p}: the input row", re.search(r"(?m)^\| `github_environment` \|", raw) is not None)
        check(f"G10 {p}: the section", "\n## Running in a GitHub Environment\n" in raw)
        check(f"G10 {p}: says the subject form is not verified for newer repositories, and where to print it",
              "not verified" in text and "created after 2026-07-15" in text
              and "deploy-cloud-run.md#the-sign-in-subject-is-printed-and-can-be-required" in text)
        check(f"G10 {p}: says reviewers and wait timers need a plan on a private repository",
              "Required reviewers and wait timers" in text and "private repositor" in text)
    check("G10 promote-image.md names image_digest", "`image_digest`" in joined("promote-image.md"))


def g11():
    seen, login, without = 0, 0, []
    for path in sorted(WF.glob("*.yml")):
        d = yaml.safe_load(path.read_text())
        on = d.get("on", d.get(True))
        if not isinstance(on, dict) or "workflow_call" not in on:
            continue
        seen += 1
        for name, job in d["jobs"].items():
            if signs_in(job):
                login += 1
                if "environment" not in job:
                    without.append(f"{path.name}/{name}")
    check(f"G11 the jobs that sign in with no Environment are exactly the known ones "
          f"(examined {seen} workflows, {login} sign-in jobs)",
          seen >= 51 and login >= 30 and sorted(without) == NO_ENVIRONMENT, without)


def main():
    for t in (g1_to_g5, g6, g7, g8, g9, g10, g11):
        t()
    if FAILURES:
        print(f"\n{len(FAILURES)} FAILED")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
