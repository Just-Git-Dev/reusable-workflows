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
import os
import re
import subprocess
import sys
import tempfile

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import held as held_marker  # noqa: E402

ROOT =os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CI_YML = os.path.join(ROOT, ".github", "workflows", "ci.yml")
MAKEFILE = os.path.join(ROOT, "Makefile")
PLUMBING_PREFIX = "install pinned "
MAKE_STEP = re.compile(r"make ([\w-]+)")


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
    """CI_ONLY_CHECKS: targets ci.yml calls that `make ci` deliberately does not (owner rule
    2026-12-14: a public repo runs its test suites in GitHub CI, not on the laptop)."""
    m = re.search(r"^CI_ONLY_CHECKS\s*:?=\s*(.*)$", text, re.M)
    return m.group(1).split() if m else []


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
    listed = checks(text)
    called = targets_called()
    assert called, "no make steps found in ci.yml"
    missing = [t for t in called if t not in listed and t not in ci_only(text)]
    assert not missing, (f"ci.yml calls {missing}, which `make ci` does not run (CHECKS={listed}) "
                         f"and which are not declared in CI_ONLY_CHECKS={ci_only(text)}")
    for t in called:
        assert re.search(rf"^{re.escape(t)}\s*:", text, re.M), f"no Makefile target {t!r}"


def test_make_ci_runs_nothing_ci_does_not():
    extra = [t for t in checks(makefile_text()) if t not in targets_called()]
    assert not extra, f"`make ci` runs {extra}, which ci.yml never calls"


def test_ci_only_targets_are_called_by_ci_waived_and_kept_out_of_make_ci():
    """A CI-only target is the one way a ci.yml job may stay out of `make ci`, and only whole:
    ci.yml calls it, it is not in ALL_CHECKS (the pre-push hook runs those), and the preflight
    config waives its job as `ci-only` with a reason naming `make <target>` as the local run."""
    import json
    text = makefile_text()
    only = ci_only(text)
    all_checks = checks(text) + make_var(text, "LOCAL_CHECKS").split()
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    with open(os.path.join(ROOT, ".workflow-preflight.json"), encoding="utf-8") as fh:
        jobs = json.load(fh)["jobs"]
    assert only, "CI_ONLY_CHECKS is empty or missing: nothing to examine"
    for t in only:
        assert t not in all_checks, f"CI-only target {t!r} is also in `make ci`; drop one"
        assert t in targets_called(), f"CI_ONLY_CHECKS lists {t!r}, which ci.yml never calls"
        assert re.search(rf"^{re.escape(t)}\s*:", text, re.M), f"no Makefile target {t!r}"
        job_ids = []
        for jid, job in wf["jobs"].items():
            for s in job["steps"]:
                m = MAKE_STEP.fullmatch(s.get("run", "").strip())
                if m and m.group(1) == t:
                    job_ids.append(jid)
        assert job_ids, f"no ci.yml job runs `make {t}`"
        for jid in job_ids:
            e = jobs.get(f"ci.yml:{jid}")
            assert e and e.get("waiver") == "ci-only", \
                f"ci.yml:{jid} (runs `make {t}`) needs a `waiver: ci-only` in .workflow-preflight.json"
            assert f"make {t}" in e.get("reason", ""), \
                f"the waiver for ci.yml:{jid} must name `make {t}` as the on-demand local run"


def test_pinned_tool_versions_match_the_makefile():
    text = makefile_text()
    with open(CI_YML, encoding="utf-8") as fh:
        raw = fh.read()
    for var, pat in (("SHELLCHECK_VERSION", r"SC_VERSION:\s*v{v}\b"),
                     ("ACTIONLINT_VERSION", r"AL_VERSION:\s*{v}\b"),
                     ("PROMTOOL_VERSION", r"PROM_VERSION:\s*{v}\b"),
                     ("ZIZMOR_VERSION", r"ZZ_VERSION:\s*{v}\b")):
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


def test_version_sweep_job_checks_out_full_history():
    """R3 compares each pinned SHA with the tag or HEAD: a shallow clone cannot answer (CANNOT-VERIFY)."""
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    steps = wf["jobs"]["version-sweep"]["steps"]
    co = [s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@")]
    assert len(co) == 1, [s.get("uses") for s in steps]
    assert str(co[0].get("with", {}).get("fetch-depth")) == "0", \
        f"version-sweep checkout is shallow: {co[0].get('with')}"


def test_lint_job_checks_out_full_history():
    """The lint job runs `make preflight`, whose own-pin verifier (`make version-sweep`) is CANNOT-VERIFY
    on a shallow clone; and persist-credentials stays false."""
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    steps = wf["jobs"]["lint"]["steps"]
    co = [s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@")]
    assert len(co) == 1, [s.get("uses") for s in steps]
    with_ = co[0].get("with", {})
    assert str(with_.get("fetch-depth")) == "0", f"lint checkout is shallow: {with_}"
    assert with_.get("persist-credentials") is False, f"lint checkout persists credentials: {with_}"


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


RELEASE_YML = os.path.join(ROOT, ".github", "workflows", "release.yml")


def target_recipe(text, target):
    """The recipe lines of one Makefile target (up to the next unindented line)."""
    m = re.search(rf"^{re.escape(target)}\s*:[^\n]*\n((?:\t[^\n]*\n|[ \t]*\n)*)", text, re.M)
    assert m, f"no Makefile target {target!r}"
    return m.group(1)


def make_ci_runs_file(path):
    """True when a target listed in CHECKS runs `path` (the file's name appears in its recipe)."""
    text = makefile_text()
    return any(path in target_recipe(text, t) for t in checks(text))


def workflow_make_calls(path):
    with open(path, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    return [m.group(1) for job in wf["jobs"].values() for s in job.get("steps", []) if "run" in s
            for m in MAKE_STEP.finditer(s["run"])]


def test_make_ci_and_ci_yml_run_catalog_pin():
    """Pin, green today (R5): `catalog` is a target of `make ci`, and ci.yml runs it."""
    assert "catalog" in checks(makefile_text()), "`make ci` does not run catalog"
    assert "catalog" in targets_called(), "ci.yml does not run `make catalog`"


def test_preconditions_tests_run_under_a_target_of_make_ci():
    """R5, unheld (C9, 1): red until PR-5's Makefile line, green with it."""
    assert make_ci_runs_file("tests/run_preconditions_tests.py"), \
        "no target of `make ci` runs tests/run_preconditions_tests.py"


@held_marker.held("I4")
def test_make_ci_ci_yml_and_release_yml_each_run_catalog_and_contract_drift():
    """R5, held until I4: contract-drift exists nowhere yet and release.yml runs neither target."""
    ci = checks(makefile_text())
    for t in ("catalog", "contract-drift"):
        assert t in ci, f"`make ci` does not run {t}"
        assert t in targets_called(), f"ci.yml does not run `make {t}`"
        assert t in workflow_make_calls(RELEASE_YML), f"release.yml does not run `make {t}`"


@held_marker.held("I4")
def test_contract_drift_tests_are_in_make_ci():
    """R5, held until I4: the drift test file comes with R3 (C1)."""
    assert make_ci_runs_file("tests/run_contract_drift_tests.py"), \
        "no target of `make ci` runs tests/run_contract_drift_tests.py"


@held_marker.held("I4")
def test_ci_yml_has_the_preconditions_selftest_job():
    """R5, held until I4: the job runs the helper in mode inputs and in mode one and asserts the answers."""
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    job = wf["jobs"].get("preconditions-selftest")
    assert job, "ci.yml has no job `preconditions-selftest`"
    steps = job["steps"]
    uses = [(i, s) for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("./actions/preconditions")]

    def later(i, sid, *needles):
        return any(all(n in (str(s.get("run", "")) + str(s.get("if", ""))) for n in (f"steps.{sid}.outputs", *needles))
                   for s in steps[i + 1:])

    inp = [(i, s) for i, s in uses if (s.get("with") or {}).get("mode") == "inputs"]
    one = [(i, s) for i, s in uses if (s.get("with") or {}).get("mode") == "one"]
    assert inp and one, "the job must run ./actions/preconditions in mode inputs and in mode one"
    i, s = inp[0]
    assert later(i, s["id"], "results", "examined"), "no later step asserts examined >= 1 from the inputs step"
    i, s = one[0]
    assert later(i, s["id"], ".result", "skipped") and later(i, s["id"], ".http"), \
        "no later step asserts result == skipped and an empty http from the one step"


def test_held_marker_counts_held_red_and_fails_green_and_expired():
    def red():
        assert False, "still red"

    def green():
        pass

    def wrap(fn):  # a fresh function each time: the marker is an attribute of the function
        return lambda: fn()

    units = ("unit-x",)
    fails, helds, lines = [], [], []
    held_marker.run_test("r", held_marker.held("unit-x")(wrap(red)), fails, helds, lines.append, units)
    assert helds == [("r", "unit-x")] and not fails, (helds, fails)
    held_marker.run_test("g", held_marker.held("unit-x")(wrap(green)), fails, helds, lines.append, units)
    assert fails == ["g"] and "remove the marker" in lines[-1], (fails, lines)
    fails, helds, lines = [], [], []
    held_marker.run_test("e", held_marker.held("gone")(wrap(red)), fails, helds, lines.append, units)
    assert fails == ["e"] and not helds, (fails, helds)
    fails, helds, lines = [], [], []
    held_marker.run_test("p", red, fails, helds, lines.append, units)
    assert fails == ["p"] and not helds and lines == ["  FAIL p: still red"], (fails, lines)
    assert held_marker.summary_suffix([]) == "", "no held: the summary stays byte for byte"


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    assert tests, "no tests collected"
    fails, helds = [], []
    for name, fn in tests:
        held_marker.run_test(name, fn, fails, helds)
    passed = len(tests) - len(fails) - len(helds)
    for line in held_marker.held_lines(helds):
        print(line)
    print(f"ci make targets: {passed} of {len(tests)} passed{held_marker.summary_suffix(helds)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
