#!/usr/bin/env python3
"""Tests for `docker_hub_fallback` (docs/deploy-cloud-run.md "When Docker Hub is failing"; plan
plans/2026-12-17-docker-hub-fallback.md section 3), in the three workflows that build an image:
deploy-cloud-run.yml, deploy-gke-service.yml, deploy-cluster-keyed.yml.

T1 the input is declared            T4 the buildkitd config is valid TOML and narrow
T2 the first Buildx setup may fail  T5 the warning step: one ::warning:: line, one summary line
   softly, only when asked          T6 the three workflows and ci.yml's job agree
T3 the mirror setup follows and is
   conditional
G1 one build, G2 no step reads the Buildx steps' outputs (guards: green before and after).
(T7, `catalog.json` lists the input, is `make catalog`.)

Every check prints how many workflows it examined and fails unless that is 3. A missing key never
compares equal to another missing key: presence is asserted first.

Usage:  python3 tests/run_docker_hub_fallback_tests.py
        HUB_TESTS_WORKFLOWS=<dir> python3 ...   # the same checks on a copy of the three files
"""
import os
import re
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_step_tests import _run_body, extract_step  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WF = Path(os.environ.get("HUB_TESTS_WORKFLOWS") or ROOT / ".github" / "workflows")
DOC = ROOT / "docs" / "deploy-cloud-run.md"
WORKFLOWS = ["deploy-cloud-run.yml", "deploy-gke-service.yml", "deploy-cluster-keyed.yml"]

BUILDX = "docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069"
MIRROR = "Set up Buildx from mirror.gcr.io (first setup failed)"
WARN = "Warn that the Docker Hub mirror was used"
FAILED = "${{ steps.buildx.outcome == 'failure' }}"
SOFT = "${{ inputs.docker_hub_fallback }}"
# the `if:` of the first setup step at v8.2.0; the two callers without one have none
FIRST_IF = {"deploy-cloud-run.yml": "${{ inputs.image == '' && steps.reuse.outputs.reuse != 'true' }}"}
DRIVER_OPTS = "image=mirror.gcr.io/moby/buildkit:buildx-stable-1"
DIGEST_EXPR = ("${{ steps.reuse.outputs.digest || steps.verify.outputs.digest || "
               "(!inputs.dry_run && steps.build.outputs.digest) || '' }}")


class _Missing:
    """A key that is not there: equal only to itself, never to another absent key's None."""

    def __repr__(self):
        return "<absent>"


MISSING = _Missing()

FAILURES = []


def report(tid, ok, examined, detail, want=None):
    """One line per test: id, verdict, how many workflows it examined, and the reason."""
    want = len(WORKFLOWS) if want is None else want
    ok = ok and examined == want
    if examined != want:
        detail = f"examined {examined} of {want} workflows; {detail}"
    print(f"{'ok  ' if ok else 'FAIL'} {tid}  (examined {examined} of {want} workflows)"
          + ("" if ok else f"\n       {str(detail)[:600]}"))
    if not ok:
        FAILURES.append(tid)


_CACHE = {}


def load(name):
    if name not in _CACHE:
        p = WF / name
        _CACHE[name] = (yaml.safe_load(p.read_text()), p.read_text())
    return _CACHE[name]


def inputs_of(doc):
    on = doc.get("on") or doc.get(True)
    return on["workflow_call"]["inputs"]


def steps_of(doc, job="deploy"):
    return doc["jobs"][job]["steps"]


def plain_buildx(steps):
    """Indexes of the setup-buildx steps that have no `with:` (the first one, as today)."""
    return [i for i, s in enumerate(steps)
            if str(s.get("uses", "")).startswith("docker/setup-buildx-action") and "with" not in s]


def first_and_next(name, job="deploy"):
    """(steps, index of the plain setup step or None, the step after it or None)."""
    steps = steps_of(load(name)[0], job)
    idx = plain_buildx(steps)
    i = idx[0] if len(idx) == 1 else None
    nxt = steps[i + 1] if i is not None and i + 1 < len(steps) else None
    return steps, i, nxt


def mirror_step(name, job="deploy"):
    steps, i, nxt = first_and_next(name, job)
    return nxt if nxt is not None and nxt.get("name") == MIRROR else None


def each(fn):
    """Run fn(name) over the workflows; fn returns None when fine, else a reason. -> (examined, reasons)."""
    reasons, n = [], 0
    for name in WORKFLOWS:
        try:
            r = fn(name)
        except (KeyError, TypeError, IndexError) as e:
            r = f"{type(e).__name__}: {e}"
        n += 1
        if r:
            reasons.append(f"{name}: {r}")
    return n, reasons


def t1():
    def f(name):
        i = inputs_of(load(name)[0]).get("docker_hub_fallback", MISSING)
        if i is MISSING:
            return "input docker_hub_fallback is not declared"
        if not (i.get("type") == "boolean" and i.get("required") is not True and i.get("default") is True):
            return f"want boolean, not required, default true; got {i}"
    n, r = each(f)
    report("T1 the input is declared: boolean, optional, default true", not r, n, "; ".join(r))


def t2():
    def f(name):
        steps, i, _ = first_and_next(name)
        if i is None:
            return f"want exactly one setup-buildx step without `with:`, found {len(plain_buildx(steps))}"
        s = steps[i]
        bad = []
        if s.get("id") != "buildx":
            bad.append(f"id is {s.get('id', MISSING)!r}, want 'buildx'")
        if s.get("continue-on-error", MISSING) != SOFT:
            bad.append(f"continue-on-error is {s.get('continue-on-error', MISSING)!r}, want {SOFT!r}")
        if s.get("uses") != BUILDX:
            bad.append(f"uses {s.get('uses')!r}")
        want_if = FIRST_IF.get(name, MISSING)
        if s.get("if", MISSING) != want_if:
            bad.append(f"if is {s.get('if', MISSING)!r}, want {want_if!r} (v8.2.0)")
        return "; ".join(bad) or None
    n, r = each(f)
    report("T2 the first setup may fail softly, only when asked", not r, n, "; ".join(r))


def t3():
    def f(name):
        steps, i, nxt = first_and_next(name)
        if i is None:
            return "no single plain setup-buildx step to follow"
        if nxt is None:
            return "no step follows the first setup-buildx step"
        bad = []
        if nxt.get("uses") != BUILDX:
            bad.append(f"next step uses {nxt.get('uses', MISSING)!r}, want {BUILDX}")
        if nxt.get("name") != MIRROR:
            bad.append(f"next step is named {nxt.get('name', MISSING)!r}, want {MIRROR!r}")
        if nxt.get("id") != "buildx_mirror":
            bad.append(f"id is {nxt.get('id', MISSING)!r}, want 'buildx_mirror'")
        if nxt.get("if", MISSING) != FAILED:
            bad.append(f"if is {nxt.get('if', MISSING)!r}, want {FAILED!r}")
        if "continue-on-error" in nxt:
            bad.append("the mirror step must not set continue-on-error")
        if (nxt.get("with") or {}).get("driver-opts", MISSING) != DRIVER_OPTS:
            bad.append(f"driver-opts is {(nxt.get('with') or {}).get('driver-opts', MISSING)!r}, want {DRIVER_OPTS!r}")
        return "; ".join(bad) or None
    n, r = each(f)
    report("T3 the mirror setup follows and is conditional", not r, n, "; ".join(r))


def t4():
    try:
        import tomllib
    except ImportError:
        report("T4 the buildkitd config is valid and narrow", False, 0, "tomllib needs Python 3.11+")
        return
    want = {"registry": {"docker.io": {"mirrors": ["mirror.gcr.io"]}}}

    def f(name):
        s = mirror_step(name)
        if s is None:
            return "the mirror step is absent (see T3)"
        cfg = (s.get("with") or {}).get("buildkitd-config-inline", MISSING)
        if cfg is MISSING:
            return "buildkitd-config-inline is not set"
        try:
            got = tomllib.loads(cfg)
        except tomllib.TOMLDecodeError as e:
            return f"not valid TOML: {e}"
        if got != want:
            return f"parses to {got}, want {want}"
    n, r = each(f)
    report("T4 the buildkitd config is valid TOML and narrow (docker.io -> mirror.gcr.io only)", not r, n, "; ".join(r))


def doc_warning():
    """The ::warning:: line of docs/deploy-cloud-run.md, section 'When Docker Hub is failing'."""
    text = DOC.read_text()
    sec = text.split("## When Docker Hub is failing", 1)[1]
    m = re.search(r"^(::warning::.*)$", sec, re.M)
    return m.group(1) if m else None


def t5():
    warning = doc_warning()
    if warning is None:
        report("T5 the warning step says what happened", False, 0, f"no ::warning:: line in {DOC.name}")
        return

    def f(name):
        steps = steps_of(load(name)[0])
        try:
            body = extract_step(WF / name, "deploy", WARN)
        except SystemExit as e:
            return f"cannot run it: {e}"
        w = next(s for s in steps if s.get("name") == WARN)
        bad = []
        k = steps.index(w)
        if k == 0 or steps[k - 1].get("name") != MIRROR:
            bad.append(f"not directly after {MIRROR!r}")
        if w.get("if", MISSING) != FAILED:
            bad.append(f"if is {w.get('if', MISSING)!r}, want {FAILED!r}")
        if w.get("shell") != "bash":
            bad.append(f"shell is {w.get('shell', MISSING)!r}, want 'bash'")
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / "summary.md"
            r = _run_body(body, {"GITHUB_STEP_SUMMARY": summary})
            lines = [l for l in r["out"].splitlines() if l.startswith("::warning")]
            sumlines = [l for l in (summary.read_text().splitlines() if summary.exists() else []) if l.strip()]
        if r["rc"] != 0:
            bad.append(f"exit {r['rc']}")
        if lines != [warning]:
            bad.append(f"::warning:: lines {lines}, want exactly [{warning!r}]")
        if len(sumlines) != 1 or "mirror.gcr.io" not in sumlines[0] or warning[len("::warning::"):] not in sumlines[0]:
            bad.append(f"summary lines {sumlines}, want one line with the same text")
        return "; ".join(bad) or None
    n, r = each(f)
    report("T5 the warning step: exit 0, one ::warning:: (the docs' text), one summary line", not r, n, "; ".join(r))


def t6():
    keys = ("first uses", "mirror uses", "mirror with", "mirror if")
    found, rows = 0, {}
    # the three callers' job `deploy`, and ci.yml's job `hub-outage-live` (its literal continue-on-error and
    # its missing warning step are differences on purpose and are not compared)
    jobs = [(name, "deploy") for name in WORKFLOWS] + [("ci.yml", "hub-outage-live")]
    for name, job in jobs:
        try:
            steps, i, _ = first_and_next(name, job)
            m = mirror_step(name, job)
        except (KeyError, TypeError):
            continue
        if i is None or m is None:
            continue
        found += 1
        rows[name] = (steps[i].get("uses"), m.get("uses"), m.get("with"), m.get("if"))
    if found != len(jobs):
        report("T6 the three workflows and ci.yml agree", False, found, f"{found} of {len(jobs)} found", len(jobs))
        return
    bad = [f"{k} differs: {[r[j] for r in rows.values()]}" for j, k in enumerate(keys)
           if len({repr(r[j]) for r in rows.values()}) != 1]
    report("T6 the three workflows and ci.yml agree (both uses, the mirror's with and if)", not bad, found,
           "; ".join(bad), len(jobs))


def g1():
    def f(name):
        doc, raw = load(name)
        builds = [s for s in steps_of(doc) if str(s.get("uses", "")).startswith("docker/build-push-action")]
        bad = []
        if len(builds) != 1:
            return f"want exactly one build-push-action step, found {len(builds)}"
        if "continue-on-error" in builds[0]:
            bad.append("the build step has continue-on-error")
        steps = steps_of(doc)
        setups = [i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("docker/setup-buildx-action")]
        if len(setups) != 2:
            bad.append(f"want exactly two setup-buildx steps, found {len(setups)}")
        b = steps.index(builds[0])
        if any(i > b for i in setups):
            bad.append("a setup-buildx step comes after the build")
        want_if = FIRST_IF.get(name, MISSING)  # the build runs on the same condition as v8.2.0, never on a Buildx outcome
        if builds[0].get("if", MISSING) != want_if:
            bad.append(f"the build step's if is {builds[0].get('if', MISSING)!r}, want {want_if!r}")
        if name == "deploy-cloud-run.yml":
            if builds[0].get("id") != "build":
                bad.append(f"build id is {builds[0].get('id', MISSING)!r}")
            if DIGEST_EXPR not in raw:
                bad.append("the DIGEST expression is gone")
        return "; ".join(bad) or None
    n, r = each(f)
    report("G1 guard: one build, no continue-on-error, its if as before, two setup steps before it, cloud-run keeps id build and DIGEST", not r, n, "; ".join(r))


def g2():
    def f(name):
        raw = load(name)[1]
        hits = [h for h in ("steps.buildx.outputs", "steps.buildx_mirror.outputs") if h in raw]
        return f"reads {hits}" if hits else None
    n, r = each(f)
    report("G2 guard: no step reads the Buildx steps' outputs", not r, n, "; ".join(r))


def main():
    print(f"docker_hub_fallback tests on {WF}")
    for t in (t1, t2, t3, t4, t5, t6, g1, g2):
        t()
    if FAILURES:
        print(f"\n{len(FAILURES)} FAILED: {', '.join(x.split()[0] for x in FAILURES)}")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
