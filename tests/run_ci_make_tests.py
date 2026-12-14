#!/usr/bin/env python3
"""`ci.yml` and `make ci` must be the same set of checks, by construction.

Local checks used to be retyped by hand and drifted from `ci.yml` (in the sibling provisioning
repo four PR runs went red on 2026-10-19 for checks the local run skipped). The fix is one
definition per check: a make target. So every `run:` step in ci.yml must be `make <target>`
(CI-only plumbing, the pinned tool installers named `install pinned ...`, is the one named
exception), every such target must be listed in the Makefile's `CHECKS` (exactly what `make ci`
runs), and every CHECK must be called by ci.yml. The pinned tool versions in the installer steps
must equal the Makefile's, because `make tools` refuses a local tool of a different version.

Usage:  python3 tests/run_ci_make_tests.py     (PyYAML needed)
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CI_YML = os.path.join(ROOT, ".github", "workflows", "ci.yml")
MAKEFILE = os.path.join(ROOT, "Makefile")
PLUMBING_PREFIX = "install pinned "
MAKE_STEP = re.compile(r"make ([\w-]+)")
NEEDS_GREEN = os.path.join(ROOT, "scripts", "check_needs_green.py")
AGGREGATOR = "all-green"


def run_steps():
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    steps = [s for job in wf["jobs"].values() for s in job["steps"] if "run" in s]
    assert steps, "ci.yml has no run: steps; the parser is looking in the wrong place"
    return steps


def makefile_text():
    assert os.path.exists(MAKEFILE), "no Makefile: `make ci` does not exist yet"
    with open(MAKEFILE, encoding="utf-8") as fh:
        return fh.read()


def make_var(text, name):
    m = re.search(rf"^{name}\s*[:?]?=\s*(\S+)", text, re.M)
    assert m, f"Makefile does not define {name}"
    return m.group(1)


def checks(text):
    m = re.search(r"^CHECKS\s*:?=\s*((?:.*\\\n)*.*)$", text, re.M)
    assert m, "Makefile has no CHECKS list (the targets `make ci` runs)"
    return m.group(1).replace("\\\n", " ").split()


def ci_only(text):
    """Targets only ci.yml calls (`make ci` must not run them: they need CI's environment)."""
    m = re.search(r"^CI_ONLY_CHECKS\s*:?=\s*((?:.*\\\n)*.*)$", text, re.M)
    assert m, "Makefile has no CI_ONLY_CHECKS list (targets only ci.yml calls)"
    return m.group(1).replace("\\\n", " ").split()


def ci_jobs():
    with open(CI_YML, encoding="utf-8") as fh:
        return yaml.safe_load(fh)["jobs"]


def targets_called():
    called = []
    for step in run_steps():
        name = step.get("name", "")
        body = step["run"].strip()
        m = MAKE_STEP.fullmatch(body)
        if m:
            called.append(m.group(1))
        elif not name.startswith(PLUMBING_PREFIX):
            raise AssertionError(
                f"ci.yml step {name or body.splitlines()[0]!r} is not `make <target>`; "
                "move the check into the Makefile (or name it 'install pinned ...' if it is "
                "only a pinned-tool installer)")
    return called


def test_every_check_step_is_a_make_target_listed_in_make_ci():
    text = makefile_text()
    listed = checks(text) + ci_only(text)
    called = targets_called()
    assert called, "no make steps found in ci.yml"
    missing = [t for t in called if t not in listed]
    assert not missing, f"ci.yml calls {missing}, which `make ci` does not run (CHECKS={listed})"
    for t in called:
        assert re.search(rf"^{re.escape(t)}\s*:", text, re.M), f"no Makefile target {t!r}"


def test_make_ci_runs_nothing_ci_does_not():
    extra = [t for t in checks(makefile_text()) if t not in targets_called()]
    assert not extra, f"`make ci` runs {extra}, which ci.yml never calls"


def test_aggregator_job_needs_every_other_job_and_runs_make_needs_green():
    jobs = ci_jobs()
    agg = jobs.get(AGGREGATOR)
    assert agg, f"ci.yml has no job `{AGGREGATOR}`"
    others = {j for j in jobs if j != AGGREGATOR}
    needs = agg.get("needs")
    needs = [needs] if isinstance(needs, str) else (needs or [])
    assert set(needs) == others and len(needs) == len(others), \
        f"{AGGREGATOR}.needs differs from the other jobs: missing {sorted(others - set(needs))}, " \
        f"extra {sorted(set(needs) - others)}"
    assert str(agg.get("if", "")).strip().strip("${} ") == "always()", \
        f"{AGGREGATOR} needs `if: always()` (a skipped aggregator reads green): {agg.get('if')!r}"
    steps = agg["steps"]
    assert len(steps) == 2, f"{AGGREGATOR} must have exactly two steps (checkout, make needs-green): {len(steps)}"
    pin = re.search(r"uses:\s*(actions/checkout@[0-9a-f]{40})\b", open(CI_YML, encoding="utf-8").read())
    assert pin, "ci.yml has no SHA-pinned actions/checkout"
    assert steps[0].get("uses") == pin.group(1), \
        f"{AGGREGATOR} step 1 must be {pin.group(1)} (full SHA): {steps[0].get('uses')!r}"
    assert (steps[0].get("with") or {}).get("persist-credentials") is False, \
        f"{AGGREGATOR} checkout needs `persist-credentials: false`: {steps[0].get('with')}"
    run = [s for s in steps[1:] if "run" in s]
    assert len(run) == 1, f"{AGGREGATOR} step 2 must be a run"
    assert run[0]["run"].strip() == "make needs-green", f"{AGGREGATOR} runs {run[0]['run']!r}"
    assert (run[0].get("env") or {}).get("NEEDS_JSON") == "${{ toJSON(needs) }}", \
        f"{AGGREGATOR} must pass NEEDS_JSON: ${{{{ toJSON(needs) }}}} through env: {run[0].get('env')}"


def test_ci_runs_on_pushes_to_release_branches_so_a_release_commit_has_all_green():
    # release.yml refuses to tag a commit whose `all green` check is not green. A release commit lands on
    # release/v<N> by a merge, so CI must run on pushes there, or that commit never gets the check.
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    on = wf.get("on", wf.get(True)) or {}  # PyYAML reads the bare key `on` as True
    branches = (on.get("push") or {}).get("branches") or []
    assert "main" in branches, f"ci.yml push.branches lost main: {branches}"
    assert "release/v*" in branches, f"ci.yml push.branches must include 'release/v*': {branches}"


def test_needs_green_is_ci_only_and_make_ci_does_not_run_it():
    text = makefile_text()
    assert "needs-green" in ci_only(text), "needs-green is not in CI_ONLY_CHECKS"
    assert "needs-green" not in checks(text), "`make ci` would run needs-green (no NEEDS_JSON locally)"


def run_needs_green(needs_json):
    assert os.path.exists(NEEDS_GREEN), "scripts/check_needs_green.py does not exist"
    env = {k: v for k, v in os.environ.items() if k != "NEEDS_JSON"}
    if needs_json is not None:
        env["NEEDS_JSON"] = needs_json
    r = subprocess.run([sys.executable, NEEDS_GREEN], capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def test_needs_green_checker_fails_closed_and_names_the_job():
    rc, out = run_needs_green(None)
    assert rc == 1, f"no NEEDS_JSON must exit 1, got {rc}: {out[:200]}"
    rc, out = run_needs_green("not json")
    assert rc == 1, f"unparseable NEEDS_JSON must exit 1, got {rc}: {out[:200]}"
    rc, out = run_needs_green("{}")
    assert rc == 1 and "examined 0 jobs" in out, f"`{{}}` must exit 1 'examined 0 jobs': {rc} {out[:200]}"
    for bad in ("failure", "cancelled", "skipped"):
        rc, out = run_needs_green(json.dumps({"a": {"result": "success"}, "b-job": {"result": bad}}))
        assert rc == 1, f"result {bad!r} must exit 1, got {rc}"
        assert "b-job" in out and bad in out, f"output must name the job and its result {bad!r}: {out[:200]}"
        assert not re.search(r"\ba\b.*(failure|cancelled|skipped)", out), f"the green job was blamed: {out[:200]}"
    rc, out = run_needs_green(json.dumps({"a": {"result": "success"}, "b": {"result": "success"},
                                          "c": {"result": "success"}}))
    assert rc == 0 and "all green: 3 of 3 jobs succeeded" in out, f"all success must pass: {rc} {out[:200]}"


def test_pinned_tool_versions_match_the_makefile():
    text = makefile_text()
    with open(CI_YML, encoding="utf-8") as fh:
        raw = fh.read()
    for var, pat in (("SHELLCHECK_VERSION", r"SC_VERSION:\s*v{v}\b"),
                     ("ACTIONLINT_VERSION", r"AL_VERSION:\s*{v}\b"),
                     ("PROMTOOL_VERSION", r"PROM_VERSION:\s*{v}\b")):
        v = make_var(text, var)
        assert re.search(pat.format(v=re.escape(v)), raw), \
            f"ci.yml pin differs from Makefile {var}={v}"


def test_in_each_job_pinned_installers_come_before_every_make_step():
    """A tool installed after the `make` step that needs it is a red first CI run, not a design."""
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    examined = 0
    for jname, job in wf["jobs"].items():
        seen_make = None
        for step in job["steps"]:
            if "run" not in step:
                continue
            examined += 1
            if MAKE_STEP.fullmatch(step["run"].strip()):
                seen_make = seen_make or step["run"].strip()
            elif step.get("name", "").startswith(PLUMBING_PREFIX) and seen_make:
                raise AssertionError(
                    f"job {jname}: {step['name']!r} comes after `{seen_make}`; install first")
    assert examined, "no run: steps examined"


def test_every_run_step_gets_bash_with_pipefail():
    """The per-job `defaults: run: shell: bash` went away with the inline commands; keep one."""
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    assert wf.get("defaults", {}).get("run", {}).get("shell") == "bash", \
        "ci.yml needs a top-level `defaults: run: shell: bash` (GitHub's implicit shell has no pipefail)"


def test_pinned_promtool_is_fetchable_and_checksummed_per_platform():
    text = makefile_text()
    with open(CI_YML, encoding="utf-8") as fh:
        raw = fh.read()
    m = re.search(r"PROM_SHA256:\s*([0-9a-f]{64})", raw)
    assert m, "ci.yml has no PROM_SHA256"
    for plat in ("darwin-arm64", "darwin-amd64", "linux-amd64"):
        assert re.search(rf"{plat}\s*=\s*[0-9a-f]{{64}}", text) or re.search(
            rf"{plat}[^\n]*[0-9a-f]{{64}}", text), f"Makefile has no sha256 for promtool {plat}"
    assert m.group(1) in text, "Makefile's linux-amd64 promtool sha256 differs from ci.yml PROM_SHA256"
    assert ".tools" in text, "Makefile does not fetch promtool into .tools/"


def test_version_sweep_expands_expect_in_the_shell_not_in_make():
    text = makefile_text()
    assert "$(EXPECT)" not in text.split("version-sweep:")[1].split("\n\n")[0], \
        "EXPECT is make-expanded into a shell string (injection); use `export EXPECT` and \"$$EXPECT\""


def test_pinned_check_fails_on_a_missing_path():
    script = os.path.join(ROOT, "scripts", "check_pinned_actions.py")
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "a.yml"), "w", encoding="utf-8") as fh:
            fh.write("jobs:\n  a:\n    steps:\n      - uses: actions/checkout@" + "a" * 40 + "\n")
        ok = subprocess.run([sys.executable, script, d], capture_output=True, text=True)
        bad = subprocess.run([sys.executable, script, d, os.path.join(d, "no-such-dir")],
                             capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout
    assert bad.returncode == 1 and "no-such-dir" in bad.stdout, bad.stdout


def test_checker_catches_a_retyped_step():
    """Self-test: a raw command step is not a make step, and CHECKS parses continuations."""
    assert MAKE_STEP.fullmatch("python3 -m pytest tests/ -q") is None
    assert checks("CHECKS := a b \\\n  c\nfoo:\n") == ["a", "b", "c"]


def test_pinned_check_flags_a_mutable_ref_and_a_sha_passes():
    """The check ran as `grep -rnP`, which BSD grep lacks: locally it errored and passed."""
    script = os.path.join(ROOT, "scripts", "check_pinned_actions.py")
    with tempfile.TemporaryDirectory() as d:
        wf = os.path.join(d, "a.yml")

        def run(line):
            with open(wf, "w", encoding="utf-8") as fh:
                fh.write(f"jobs:\n  a:\n    steps:\n      {line}\n")
            return subprocess.run([sys.executable, script, d], capture_output=True, text=True)

        assert run("- uses: actions/checkout@v4").returncode == 1
        assert run("- uses: actions/checkout@" + "a" * 40 + " # v5").returncode == 0
        assert run("- uses: ./local-action").returncode == 1   # examined nothing third-party


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    assert tests, "no tests collected"
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  ok   {name}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL {name}: {e}")
    print(f"ci make targets: {len(tests) - failed} of {len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
