#!/usr/bin/env python3
"""Self-test for actions/release-source: what a release deploy may check out
(plans/2026-12-23-release-publish-starts-deploy.md, sections 3.9, 4.1 and 4.3; tests T52 to T59, T68).

The action's own `run:` steps are executed, with their `env:` evaluated from the action's expressions,
against a `gh` stub that serves fixture JSON. The stub answers 404 for any path it has no fixture for,
and logs every call. The action's outputs are read through its own `outputs:` mapping.

The action takes no branch input: the branch is the repository's default branch,
`github.event.repository.default_branch` (build decision B5). The tests give it in the event payload, "main"
unless a case says otherwise.

Usage:  python3 tests/run_release_source_tests.py     (PyYAML and jq needed)
"""
import json
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_deploy_split_tests import Ctx, _str, ev  # noqa: E402  the expression evaluator

ROOT = Path(__file__).resolve().parent.parent
ACTION_DIR = ROOT / "actions" / "release-source"
ACTION = ACTION_DIR / "action.yml"

REPO = "acme/api"
TAG = "v1.0.0"
SHA = "a" * 40        # the released commit
HEAD = "b" * 40       # the head of main
OTHER = "d" * 40
TAG_OBJ = "c" * 40    # the annotated tag object

FAILURES = []

GH_STUB = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
args = sys.argv[1:]
with open(os.environ["GH_LOG"], "a") as f:
    f.write(json.dumps(args) + "\n")
if not args or args[0] != "api":
    sys.stderr.write("stub: only `gh api` is supported\n"); sys.exit(2)
path, jq, i = None, None, 1
while i < len(args):
    a = args[i]
    if a in ("-q", "--jq"):
        jq = args[i + 1]; i += 2; continue
    if a in ("-H", "--header", "-X", "--method", "-f", "-F"):
        i += 2; continue
    if not a.startswith("-"):
        path = a
    i += 1
key = path.split("?", 1)[0].lstrip("/")
fx = json.load(open(os.environ["GH_FIXTURES"])).get(key)
status = 404 if fx is None else fx.get("status", 200)
body = {"message": "Not Found"} if fx is None else fx.get("body", {})
if status >= 400:
    print(json.dumps(body))
    sys.stderr.write("gh: Error (HTTP %d)\n" % status); sys.exit(1)
if jq:
    p = subprocess.run(["jq", "-r", jq], input=json.dumps(body), capture_output=True, text=True)
    sys.stdout.write(p.stdout); sys.stderr.write(p.stderr); sys.exit(p.returncode)
print(json.dumps(body))
'''


def fixtures(*, tag_type="tag", tag_commit=SHA, status="behind", commits=(SHA,), branch="main"):
    """A repo whose default branch is at HEAD, with one tag, TAG, and a compare answer for each commit."""
    ref_obj = {"type": "tag", "sha": TAG_OBJ} if tag_type == "tag" else {"type": "commit", "sha": tag_commit}
    fx = {
        f"repos/{REPO}/git/ref/tags/{TAG}": {"body": {"ref": f"refs/tags/{TAG}", "object": ref_obj}},
        f"repos/{REPO}/git/tags/{TAG_OBJ}": {"body": {"sha": TAG_OBJ, "tag": TAG,
                                                      "object": {"type": "commit", "sha": tag_commit}}},
        f"repos/{REPO}/git/ref/heads/{branch}": {"body": {"ref": f"refs/heads/{branch}",
                                                      "object": {"type": "commit", "sha": HEAD}}},
    }
    for c in commits:
        st = "identical" if c == HEAD else status
        fx[f"repos/{REPO}/compare/{HEAD}...{c}"] = {"body": {"status": st}}
    return fx


def action():
    assert ACTION.is_file(), f"{ACTION.relative_to(ROOT)} does not exist"
    return yaml.safe_load(ACTION.read_text())


def run(fx=None, *, tag=TAG, commit=SHA, event="workflow_dispatch", ref=None, sha=HEAD, branch="main"):
    ref = ref or f"refs/heads/{branch}"
    doc = action()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        bin_ = tmp / "bin"
        bin_.mkdir()
        (bin_ / "gh").write_text(GH_STUB)
        (bin_ / "gh").chmod(0o755)
        (tmp / "fx.json").write_text(json.dumps(fx or {}))
        ref_name = ref.split("/", 2)[-1]
        ref_type = "tag" if ref.startswith("refs/tags/") else "branch"
        gh = {"event_name": event, "ref": ref, "ref_name": ref_name, "ref_type": ref_type, "sha": sha,
              "repository": REPO, "token": "stub-token", "action_path": str(ACTION_DIR),
              "event": Ctx({"repository": Ctx({"default_branch": branch})})}
        inputs = {k: _str(ev((v or {}).get("default", ""), {}, gh=gh)) for k, v in (doc.get("inputs") or {}).items()}
        for name in ("tag", "commit"):
            assert name in inputs, f"the action has no input '{name}'"
        inputs.update(tag=tag, commit=commit)

        base = dict(os.environ)
        for k in [k for k in base if k.startswith(("GITHUB_", "GH_", "INPUT_"))]:
            del base[k]
        base.update({
            "PATH": f"{bin_}:{base['PATH']}", "GH_FIXTURES": str(tmp / "fx.json"), "GH_LOG": str(tmp / "gh.log"),
            "GITHUB_EVENT_NAME": event, "GITHUB_REF": ref, "GITHUB_REF_NAME": ref_name,
            "GITHUB_REF_TYPE": ref_type, "GITHUB_SHA": sha, "GITHUB_REPOSITORY": REPO,
            "GITHUB_ACTION_PATH": str(ACTION_DIR), "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"),
        })
        steps, rc, out, n_run = {}, 0, "", 0
        for n, step in enumerate(doc["runs"]["steps"]):
            if "run" not in step:
                continue
            cond = step.get("if")
            if cond is not None:
                cond = str(cond) if "${{" in str(cond) else "${{ %s }}" % cond
                if not ev(cond, inputs, steps, gh):
                    continue
            env = dict(base)
            env.update({k: _str(ev(v, inputs, steps, gh)) for k, v in (step.get("env") or {}).items()})
            outfile = tmp / f"out{n}"
            env["GITHUB_OUTPUT"] = str(outfile)
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
                                _str(ev(step["run"], inputs, steps, gh))],
                               capture_output=True, text=True, env=env, cwd=tmp)
            n_run += 1
            out += p.stdout + p.stderr
            if outfile.exists() and step.get("id"):
                steps[step["id"]] = dict(l.split("=", 1) for l in outfile.read_text().splitlines() if "=" in l)
            if p.returncode != 0:
                rc = p.returncode
                break
        assert n_run, "the action ran no step"
        outputs = {}
        if rc == 0:
            outputs = {k: _str(ev(v["value"], inputs, steps, gh)) for k, v in (doc.get("outputs") or {}).items()}
        log = tmp / "gh.log"
        calls = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
        paths = [next((a for a in c[1:] if a.lstrip("/").startswith("repos/")), "").split("?")[0].lstrip("/")
                 for c in calls]
        return {"rc": rc, "out": out, "outputs": outputs, "calls": calls, "paths": paths,
                "pwned": (tmp / "pwned").exists()}


def check(label, got, want, ctx=None):
    if got != want:
        extra = f"\n     output: {ctx['out'][-600:]}" if ctx else ""
        FAILURES.append(f"{label}\n     got: {got!r}\n    want: {want!r}{extra}")


def refused(label, r, text):
    check(f"{label}: exit 1", r["rc"], 1, r)
    check(f"{label}: says {text!r}", text in r["out"], True, r)


# --------------------------------------------------------------------------


def t52_source_happy_path():
    for label, commit in (("behind the head", SHA), ("the head itself", HEAD)):
        r = run(fixtures(tag_commit=commit, commits=(commit,)), commit=commit)
        check(f"{label}: exit 0", r["rc"], 0, r)
        check(f"{label}: outputs", r["outputs"],
              {"commit": commit, "image_tag": "sha-" + commit[:12], "mode": "release"}, r)


def t53_source_input_shape():
    for bad in ("main", "v1.2", "1.2.3", "v1.2.3 x", "v1.2.3$(touch pwned)", ""):
        r = run(fixtures(), tag=bad)
        refused(f"tag {bad!r}", r, f"tag '{bad}' is not vX.Y.Z")
        check(f"tag {bad!r}: no request", r["calls"], [], r)
        check(f"tag {bad!r}: nothing in it was executed", r["pwned"], False, r)
    for bad in ("a" * 39, "A" * 40):
        r = run(fixtures(), commit=bad)
        refused(f"commit {bad!r}", r, f"commit '{bad}' is not a 40-character sha")
        check(f"commit {bad!r}: no request", r["calls"], [], r)


def t54_source_run_ref():
    for ref in ("refs/tags/v1.0.0", "refs/heads/feature", "refs/tags/main"):
        r = run(fixtures(), ref=ref)
        refused(ref, r, f"this run is on '{ref}'; a release deploy starts from refs/heads/main")


def t54_source_default_branch_not_main():
    r = run(fixtures(branch="trunk"), branch="trunk")
    check("trunk: exit 0", r["rc"], 0, r)
    check("trunk: outputs", r["outputs"], {"commit": SHA, "image_tag": "sha-" + SHA[:12], "mode": "release"}, r)
    check("trunk: the head is read from refs/heads/trunk",
          f"repos/{REPO}/git/ref/heads/trunk" in r["paths"], True, r)
    refused("main when the default is trunk", run(fixtures(branch="trunk"), branch="trunk", ref="refs/heads/main"),
            "this run is on 'refs/heads/main'; a release deploy starts from refs/heads/trunk")
    refused("trunk, commit not on it", run(fixtures(branch="trunk", status="diverged"), branch="trunk"),
            f"commit {SHA} of tag {TAG} is not on trunk")
    r = run(event="push", tag="", commit="", branch="trunk")
    check("push to trunk: exit 0", r["rc"], 0, r)
    check("push to trunk: mode", r["outputs"].get("mode"), "build", r)
    refused("schedule on trunk", run(event="schedule", branch="trunk"), "a build by a push to trunk")


def t55_source_tag_missing():
    fx = fixtures()
    del fx[f"repos/{REPO}/git/ref/tags/{TAG}"]
    refused("404", run(fx), f"tag {TAG} does not exist")
    # every read the action makes: a failed one stops the run with its HTTP status (B12)
    for what, path in (("tag ref", f"git/ref/tags/{TAG}"), ("tag object", f"git/tags/{TAG_OBJ}"),
                       ("branch head", "git/ref/heads/main"), ("compare", f"compare/{HEAD}...{SHA}")):
        fx = fixtures()
        key = f"repos/{REPO}/{path}"
        assert key in fx, f"no fixture for {key}"
        fx[key] = {"status": 500, "body": {"message": "boom"}}
        r = run(fx)
        check(f"500 on the {what}: it was asked", key in r["paths"], True, r)
        check(f"500 on the {what}: fails", r["rc"] != 0, True, r)
        check(f"500 on the {what}: names the status", "500" in r["out"], True, r)
        check(f"500 on the {what}: is not reported as a verdict on the tag or the commit",
              [t for t in ("does not exist", "is not an annotated tag", "is not on main", "not the commit")
               if t in r["out"]], [], r)


def t56_source_tag_lightweight():
    refused("lightweight", run(fixtures(tag_type="commit")), f"tag {TAG} is not an annotated tag")


def t57_source_commit_not_on_branch():
    for status in ("ahead", "diverged"):
        r = run(fixtures(status=status))
        refused(status, r, f"commit {SHA} of tag {TAG} is not on main")
        check(f"{status}: the head is read from refs/heads/main",
              f"repos/{REPO}/git/ref/heads/main" in r["paths"], True, r)
        check(f"{status}: compare is asked with the head's sha",
              [p for p in r["paths"] if "/compare/" in p], [f"repos/{REPO}/compare/{HEAD}...{SHA}"], r)
    # only "behind" and "identical" mean "on the branch" (B12)
    for status in ("", "unrelated"):
        refused(f"compare status {status!r}", run(fixtures(status=status)),
                f"commit {SHA} of tag {TAG} is not on main")


def t58_source_tag_is_another_commit():
    r = run(fixtures(tag_commit=OTHER, commits=(SHA, OTHER)))
    refused("another commit", r, f"tag {TAG} is commit {OTHER}, not the commit {SHA} this run was started for")


def t59_source_action_shape():
    doc = action()
    check("composite", doc["runs"]["using"], "composite")
    steps = doc["runs"]["steps"]
    runs = [s for s in steps if "run" in s]
    check("has a run step", bool(runs), True)
    for s in runs:
        check("run step has shell: bash", s.get("shell"), "bash")
        check("no inputs expression inside run", "inputs." in "".join(
            part.split("}}")[0] for part in s["run"].split("${{")[1:]), False)
    check("no third-party uses", [s["uses"] for s in steps if "uses" in s
                                  and not s["uses"].startswith(("./", "Just-Git-Dev/reusable-workflows/"))], [])
    check("outputs", sorted(doc.get("outputs") or {}), ["commit", "image_tag", "mode"])


def t68_source_push_run_is_build_mode():
    pushed = "e" * 40
    r = run(event="push", tag="", commit="", sha=pushed)
    check("push to main: exit 0", r["rc"], 0, r)
    check("push to main: outputs", r["outputs"],
          {"commit": pushed, "image_tag": "sha-" + pushed[:12], "mode": "build"}, r)
    check("push to main: no request", r["calls"], [], r)
    for ref in ("refs/tags/v1.0.0", "refs/heads/feature"):
        refused(f"push on {ref}", run(event="push", tag="", commit="", ref=ref),
                f"this run is on '{ref}'; a release deploy starts from refs/heads/main")
    for event in ("release", "schedule", "workflow_run", "pull_request"):
        refused(event, run(fixtures(), event=event),
                f"this run was started by '{event}'; a release deploy is started by workflow_dispatch, "
                "a build by a push to main")


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("t") and k[1:3].isdigit()]
    red = 0
    for t in tests:
        before = len(FAILURES)
        try:
            t()
        except Exception as exc:  # one broken or missing piece must not hide the other tests
            FAILURES.append(f"{t.__name__}: {type(exc).__name__}: {exc}"
                            + ("" if isinstance(exc, AssertionError) else "\n" + traceback.format_exc()))
        new = FAILURES[before:]
        red += bool(new)
        print(f"{'RED  ' if new else 'GREEN'} {t.__name__}")
        for f in new[:3]:
            print(f"  - {f}")
        if len(new) > 3:
            print(f"  - ... and {len(new) - 3} more")
    print(f"\n{len(tests)} release-source test(s) examined, {red} red.")
    return 1 if red or not tests else 0


if __name__ == "__main__":
    sys.exit(main())
