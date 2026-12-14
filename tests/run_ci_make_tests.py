#!/usr/bin/env python3
"""`ci.yml` and the Makefile's check lists must agree, by construction (owner rule 2026-12-14).

Local checks used to be retyped by hand and drifted from `ci.yml` (in the sibling provisioning
repo four PR runs went red on 2026-10-19 for checks the local run skipped). The fix is one
definition per check: a make target. So every `run:` step in ci.yml must be `make <target>`
(CI-only plumbing, the pinned tool installers named `install pinned ...`, is the one named
exception), every such target must be listed in the Makefile's `CHECKS` (= PREPUSH_CHECKS +
CI_ONLY_CHECKS, derived), and every CHECK must be called by ci.yml. The pre-push hook runs only
the fast checks (`make prepush` = PREPUSH_CHECKS then LOCAL_CHECKS); the suites run in CI. The
`all-green` aggregator job and the local secret scanner are pinned here too; the aggregator needs
every job except the few named in `NON_GATING`, each of which has a gating twin. The pinned tool
versions in the installer steps must equal the Makefile's, because `make tools` refuses a local
tool of a different version.

Usage:  python3 tests/run_ci_make_tests.py     (PyYAML needed)
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import held as held_marker  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CI_YML = os.path.join(ROOT, ".github", "workflows", "ci.yml")
MAKEFILE = os.path.join(ROOT, "Makefile")
PARITY = os.path.join(ROOT, ".workflow-preflight.json")
PINS = os.path.join(ROOT, "scripts", "secret_scan_pins.json")
NEEDS_GREEN = os.path.join(ROOT, "scripts", "check_needs_green.py")
PLUMBING_PREFIX = "install pinned "
MAKE_STEP = re.compile(r"make ([\w-]+)")
AGGREGATOR = "all-green"
# Checker self-tests the hook may reach, each only through its own checker's recipe (§4.3 item 4).
ALLOWED_SELFTESTS = {
    "tests/run_pinned_actions_tests.py": {"pinned"},
    "tests/run_zizmor_excessive_permissions_tests.py": {"zizmor"},
    "scripts/test_check_names.py": {"names"},
}
# Jobs `all-green` deliberately does not need. An entry may drop a PLATFORM, never a CHECK: its twin
# is a gating job that runs the same make targets. Lives here, not in .workflow-preflight.json,
# because the parity config rejects unknown keys.
NON_GATING = {
    "preflight-suite-macos": {
        "twin": "preflight-suite",
        "reason": "owner decision 2026-12-14, option B: hosted macOS runners were not assigned "
                  "twice in one hour and blocked a merge; the same suite gates on ubuntu-latest",
    },
}
SUITE_REF = re.compile(r"(?<![\w./-])(tests/[\w./-]+|scripts/test_[\w./-]+)")


def run_steps():
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    steps = [s for job in wf["jobs"].values() for s in job["steps"] if "run" in s]
    assert steps, "ci.yml has no run: steps; the parser is looking in the wrong place"
    return steps


def makefile_text():
    assert os.path.exists(MAKEFILE), "no Makefile"
    with open(MAKEFILE, encoding="utf-8") as fh:
        return fh.read()


def make_var(text, name):
    """A scalar pin (a version). Lists come from make_list(), never from this."""
    m = re.search(rf"^{name}\s*[:?]?=\s*(\S+)", text, re.M)
    assert m, f"Makefile does not define {name}"
    return m.group(1)


def make_list(name, root=ROOT):
    """The words of a Makefile variable, as make itself expands them (no regex on the text)."""
    cmd = ["make", "-s", "-C", root, "--eval", "print-%: ; @echo $($*)", f"print-{name}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    ver = subprocess.run(["make", "--version"], capture_output=True, text=True).stdout.splitlines()
    ver = ver[0] if ver else "`make --version` printed nothing"
    assert r.returncode == 0, (f"`make --eval ... print-{name}` failed (rc {r.returncode}); this "
                               f"helper needs a make with --eval ({ver}): {r.stderr.strip()[:200]}")
    words = r.stdout.split()
    assert words, f"Makefile variable {name} is undefined or empty (make said {r.stderr.strip()[:200]!r})"
    return words


def checks():
    return make_list("CHECKS")


def ci_only():
    return make_list("CI_ONLY_CHECKS")


def prepush_checks():
    return make_list("PREPUSH_CHECKS")


def local_checks():
    return make_list("LOCAL_CHECKS")


def parity_jobs():
    with open(PARITY, encoding="utf-8") as fh:
        return json.load(fh)["jobs"]


def ci_jobs():
    with open(CI_YML, encoding="utf-8") as fh:
        return yaml.safe_load(fh)["jobs"]


def job_make_targets(job):
    return [m.group(1) for s in job.get("steps", []) if "run" in s
            for m in [MAKE_STEP.fullmatch(s["run"].strip())] if m]


def _needs_list(job):
    needs = job.get("needs")
    return [needs] if isinstance(needs, str) else list(needs or [])


def aggregator_problems(jobs, non_gating, aggregator=AGGREGATOR):
    """One line per problem, each naming the job, for the rule "the aggregator needs every job but
    the named non-gating ones, and each of those has a gating twin" (empty list = the rule holds)."""
    problems = []
    agg = jobs.get(aggregator)
    if not agg:
        return [f"ci.yml has no job `{aggregator}`"]
    for name in non_gating:
        if name == aggregator:
            problems.append(f"{name}: the aggregator itself is on the non-gating list")
        elif name not in jobs:
            problems.append(f"{name}: non-gating entry is not a job id in ci.yml (stale entry)")
    needs = _needs_list(agg)
    dupes = sorted({n for n in needs if needs.count(n) > 1})
    if dupes:
        problems.append(f"{aggregator}.needs lists {dupes} more than once")
    expected = {j for j in jobs if j != aggregator and j not in non_gating}
    for j in sorted(expected - set(needs)):
        problems.append(f"{j}: missing from {aggregator}.needs and not on the non-gating list")
    for j in sorted(set(needs) - expected):
        problems.append(f"{j}: in {aggregator}.needs but non-gating or unknown (extra)")
    for name, entry in non_gating.items():
        job = jobs.get(name)
        if job is None:
            continue
        reason = entry.get("reason", "")
        if len(reason) < 20 or not re.search(r"\d{4}-\d{2}-\d{2}", reason):
            problems.append(f"{name}: reason needs 20+ characters and a YYYY-MM-DD date: {reason!r}")
        twin = entry.get("twin")
        targets = job_make_targets(job)
        if not targets:
            problems.append(f"{name}: non-gating job runs no make target")
        if twin not in jobs:
            problems.append(f"{name}: twin {twin!r} is not a job")
        elif twin in non_gating:
            problems.append(f"{name}: twin {twin!r} is itself non-gating")
        else:
            if twin not in needs:
                problems.append(f"{name}: twin {twin!r} is not in {aggregator}.needs")
            missing = sorted(set(targets) - set(job_make_targets(jobs[twin])))
            if missing:
                problems.append(f"{name}: twin {twin!r} does not run make {missing}")
        for key in ("continue-on-error", "if"):
            if key in job:
                problems.append(f"{name}: non-gating job has job-level `{key}` (red must stay red)")
            for i, step in enumerate(job.get("steps", [])):
                if key in step:
                    problems.append(f"{name}: step {i + 1} has `{key}` (red must stay red)")
    for j, job in jobs.items():
        if j == aggregator or j in non_gating:
            continue
        for n in _needs_list(job):
            if n in non_gating:
                problems.append(f"{j}: needs non-gating job {n}, so {aggregator} waits for it")
    return problems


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


def has_target(text, t):
    return re.search(rf"^{re.escape(t)}\s*:(?!=)", text, re.M) is not None


def test_every_check_step_is_a_make_target_listed_in_checks():
    text = makefile_text()
    listed = checks()
    called = targets_called()
    assert called, "no make steps found in ci.yml"
    missing = [t for t in called if t not in listed]
    assert not missing, (f"ci.yml calls {missing}, which are not in CHECKS={listed} "
                         "(PREPUSH_CHECKS + CI_ONLY_CHECKS)")
    for t in called:
        assert has_target(text, t), f"no Makefile target {t!r}"


def test_checks_runs_nothing_ci_does_not():
    extra = [t for t in checks() if t not in targets_called()]
    assert not extra, f"CHECKS lists {extra}, which ci.yml never calls"


def test_the_three_lists_are_disjoint_and_checks_is_their_union():
    pre, ci, loc, chk = prepush_checks(), ci_only(), local_checks(), checks()
    print(f"  lists: PREPUSH_CHECKS={len(pre)} CI_ONLY_CHECKS={len(ci)} LOCAL_CHECKS={len(loc)} "
          f"CHECKS={len(chk)}")
    for a, b, an, bn in ((pre, ci, "PREPUSH_CHECKS", "CI_ONLY_CHECKS"),
                         (pre, loc, "PREPUSH_CHECKS", "LOCAL_CHECKS"),
                         (ci, loc, "CI_ONLY_CHECKS", "LOCAL_CHECKS")):
        assert not set(a) & set(b), f"{an} and {bn} share {sorted(set(a) & set(b))}"
    for name, lst in (("PREPUSH_CHECKS", pre), ("CI_ONLY_CHECKS", ci), ("LOCAL_CHECKS", loc)):
        assert len(lst) == len(set(lst)), f"{name} repeats a target"
    assert len(chk) == len(pre) + len(ci), (len(chk), len(pre), len(ci))
    assert set(chk) == set(pre) | set(ci), "CHECKS is not PREPUSH_CHECKS + CI_ONLY_CHECKS"
    assert not set(loc) & set(chk), "LOCAL_CHECKS is laptop-only and must stay out of CHECKS"


def test_ci_only_targets_are_called_by_ci_waived_and_kept_out_of_the_hook():
    """A CI-only target is the one way a ci.yml job may stay out of the hook, and only whole:
    ci.yml calls it, it is not in PREPUSH_CHECKS or LOCAL_CHECKS (`make prepush` runs those), and
    the preflight config waives its job as `ci-only` with a reason naming `make <target>` as the
    on-demand local run."""
    text = makefile_text()
    only = ci_only()
    hook = prepush_checks() + local_checks()
    wf = {"jobs": ci_jobs()}
    jobs = parity_jobs()
    assert only, "CI_ONLY_CHECKS is empty or missing: nothing to examine"
    for t in only:
        assert t not in hook, f"CI-only target {t!r} is also run by the hook; drop one"
        assert t in targets_called(), f"CI_ONLY_CHECKS lists {t!r}, which ci.yml never calls"
        assert has_target(text, t), f"no Makefile target {t!r}"
        job_ids = [jid for jid, job in wf["jobs"].items() if t in job_make_targets(job)]
        assert job_ids, f"no ci.yml job runs `make {t}`"
        for jid in job_ids:
            e = jobs.get(f"ci.yml:{jid}")
            assert e and e.get("waiver") == "ci-only", \
                f"ci.yml:{jid} (runs `make {t}`) needs a `waiver: ci-only` in .workflow-preflight.json"
            assert f"make {t}" in e.get("reason", ""), \
                f"the waiver for ci.yml:{jid} must name `make {t}` as the on-demand local run"


def test_hook_set_is_exactly_the_jobs_the_parity_config_marks_local():
    """The hook's set has no second hand-typed list: PREPUSH_CHECKS == the make targets of the ci.yml
    jobs whose parity entry is `local`; every other job is waived `ci-only` with a reason (>= 20
    chars) naming its `make` target(s); no job mixes the two kinds."""
    pre = set(prepush_checks())
    jobs, parity = ci_jobs(), parity_jobs()
    local_targets, n_local, n_waived = set(), 0, 0
    for jid, job in jobs.items():
        e = parity.get(f"ci.yml:{jid}")
        assert e, f".workflow-preflight.json has no entry for ci.yml:{jid}"
        targets = set(job_make_targets(job))
        if "local" in e:
            n_local += 1
            assert targets <= pre, f"local job {jid} runs {sorted(targets - pre)}, not in PREPUSH_CHECKS"
            local_targets |= targets
        else:
            n_waived += 1
            assert e.get("waiver") == "ci-only", f"ci.yml:{jid} is neither local nor waived ci-only: {e}"
            reason = e.get("reason", "")
            assert len(reason) >= 20, f"ci.yml:{jid} waiver reason is shorter than 20 chars"
            if not targets:
                assert "runs no make target" in reason, \
                    f"waived job {jid} runs no make target: its reason must say \"runs no make target\""
            assert not targets & pre, f"waived job {jid} runs a hook check: {sorted(targets & pre)}"
            for t in targets:
                assert f"make {t}" in reason, f"the waiver for ci.yml:{jid} must name `make {t}`"
    print(f"  parity: {len(jobs)} jobs, {n_local} local, {n_waived} waived ci-only")
    assert local_targets == pre, (f"PREPUSH_CHECKS differs from the local jobs' targets: "
                                  f"only in list {sorted(pre - local_targets)}, "
                                  f"only in jobs {sorted(local_targets - pre)}")


def make_db_prereqs():
    """Prerequisite graph from make's own database (`make -pqRr`): target -> set of prerequisites."""
    r = subprocess.run(["make", "-s", "-C", ROOT, "-pqRr"], capture_output=True, text=True)
    graph = {}
    for line in r.stdout.splitlines():
        m = re.match(r"^([\w][\w.-]*)\s*:(?!=)\s*(.*)$", line)
        if m:
            deps = m.group(2).split("|")[0].split()
            graph.setdefault(m.group(1), set()).update(deps)
    assert graph, f"`make -pqRr` listed no rules (rc {r.returncode}): {r.stderr[:200]}"
    return graph


def test_nothing_the_hook_can_reach_runs_a_suite():
    """Method: reachability comes from make's own rule database (`make -pqRr`) plus `$(MAKE) x` calls
    inside recipes; the recipe text a root runs comes from `make -n -B <root>` (make expands the
    variables and lists the prerequisites' recipes, nothing executes). Roots: PREPUSH_CHECKS,
    LOCAL_CHECKS and the target named by `self_callee.verifier`."""
    text = makefile_text()
    with open(PARITY, encoding="utf-8") as fh:
        verifier = json.load(fh)["self_callee"]["verifier"].split()[-1]
    roots = prepush_checks() + local_checks() + [verifier]
    graph = make_db_prereqs()
    for root in roots:
        assert root in graph or has_target(text, root), f"no Makefile target {root!r}"
    seen, stack = set(), list(roots)
    while stack:
        t = stack.pop()
        if t in seen:
            continue
        seen.add(t)
        stack.extend(graph.get(t, ()))
        if has_target(text, t):
            body = re.search(rf"^{re.escape(t)}\s*:[^\n]*\n((?:\t[^\n]*\n|[ \t]*\n)*)", text, re.M).group(1)
            stack.extend(m for m in re.findall(r"\$\(MAKE\)(?:\s+-\S+)*\s+([a-z][\w-]*)", body))
    for root in roots:
        r = subprocess.run(["make", "-n", "-B", "-C", ROOT, root], capture_output=True, text=True)
        assert r.returncode == 0, f"`make -n -B {root}` failed: {r.stderr.strip()[:200]}"
        for ref in sorted(set(SUITE_REF.findall(r.stdout))):
            assert ref in ALLOWED_SELFTESTS, \
                f"the hook reaches {ref} through `make {root}`: a suite must not run in the pre-push hook"
            assert root in ALLOWED_SELFTESTS[ref], \
                f"{ref} may only run from its own checker's recipe {sorted(ALLOWED_SELFTESTS[ref])}, not `make {root}`"
    extra = (seen & set(ci_only())) - {verifier}
    assert not extra, f"the hook reaches CI-only targets {sorted(extra)}; only the verifier {verifier!r} may be"
    print(f"  walked {len(seen)} targets reachable from {len(roots)} roots (verifier {verifier})")


def test_prepush_runs_both_lists_and_make_ci_is_a_stub_naming_it():
    text = makefile_text()
    m = re.search(r"^prepush\s*:[^\n]*\n((?:\t[^\n]*\n|[ \t]*\n)*)", text, re.M)
    assert m, "no Makefile target 'prepush'"
    assert "$(PREPUSH_CHECKS) $(LOCAL_CHECKS)" in m.group(1), \
        "the prepush recipe must iterate `$(PREPUSH_CHECKS) $(LOCAL_CHECKS)`"
    dry = subprocess.run(["make", "-n", "-C", ROOT, "ci"], capture_output=True, text=True)
    assert "make prepush" in dry.stdout and "$(MAKE)" not in m.group(1) + dry.stdout and \
        "ALL_CHECKS" not in dry.stdout, f"`make ci` is not the retired stub yet: {dry.stdout[:200]!r}"
    r = subprocess.run(["make", "-C", ROOT, "ci"], capture_output=True, text=True)
    assert r.returncode != 0, "`make ci` must exit non-zero (retired)"
    assert "make prepush" in r.stdout + r.stderr, "the `make ci` message must name `make prepush`"


def test_parity_local_gate_is_make_prepush():
    with open(PARITY, encoding="utf-8") as fh:
        gate = json.load(fh).get("local_gate")
    assert gate == "make prepush", f".workflow-preflight.json local_gate is {gate!r}"


def test_aggregator_needs_every_job_but_the_named_non_gating_ones_and_runs_make_needs_green():
    jobs = ci_jobs()
    agg = jobs.get(AGGREGATOR)
    assert agg, f"ci.yml has no job `{AGGREGATOR}`"
    problems = aggregator_problems(jobs, NON_GATING)
    assert not problems, f"{AGGREGATOR} gate: " + "; ".join(problems)
    print(f"  examined {len(jobs)} jobs: {len(_needs_list(agg))} needed, {len(NON_GATING)} non-gating, "
          f"1 aggregator")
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


def _toy_jobs():
    return {
        "lint": {"steps": [{"run": "make lint"}]},
        "suite": {"steps": [{"run": "make suite"}]},
        "suite-mac": {"steps": [{"run": "make suite"}]},
        AGGREGATOR: {"needs": ["lint", "suite"]},
    }


_TOY_NG = {"suite-mac": {"twin": "suite", "reason": "owner decision 2026-12-14, runner capacity"}}


def test_aggregator_check_catches_a_job_left_out_and_a_bad_allowlist_entry():
    """Self-test of `aggregator_problems`: each made-up break must be reported, naming the job."""
    import copy
    assert aggregator_problems(_toy_jobs(), _TOY_NG) == [], "the clean made-up case reported problems"

    def broken(label, mutate_jobs=None, mutate_ng=None, names=None):
        jobs, ng = _toy_jobs(), copy.deepcopy(_TOY_NG)
        if mutate_jobs:
            mutate_jobs(jobs)
        if mutate_ng:
            mutate_ng(ng)
        found = aggregator_problems(jobs, ng)
        assert found, f"{label}: no problem reported"
        assert any(names in line for line in found), f"{label}: no problem names {names!r}: {found}"
        return 1

    n = 0
    n += broken("job left out of needs", lambda j: j[AGGREGATOR].update(needs=["lint"]), names="suite")
    n += broken("new job added, not needed", lambda j: j.update({"zz-new-job": {"steps": []}}),
                names="zz-new-job")
    n += broken("non-gating job in needs", lambda j: j[AGGREGATOR].update(needs=["lint", "suite", "suite-mac"]),
                names="suite-mac")
    n += broken("duplicate need", lambda j: j[AGGREGATOR].update(needs=["lint", "suite", "suite"]),
                names="suite")
    n += broken("stale allowlist entry", mutate_ng=lambda g: g.update({"gone": dict(g["suite-mac"])}),
                names="gone")
    n += broken("aggregator on the allowlist", mutate_ng=lambda g: g.update({AGGREGATOR: dict(g["suite-mac"])}),
                names=AGGREGATOR)
    n += broken("short reason", mutate_ng=lambda g: g["suite-mac"].update(reason="2026-12-14"),
                names="suite-mac")
    n += broken("reason without a date", mutate_ng=lambda g: g["suite-mac"].update(reason="a long reason with no date"),
                names="suite-mac")
    n += broken("missing twin", mutate_ng=lambda g: g["suite-mac"].update(twin="nope"), names="suite-mac")
    n += broken("twin is non-gating", mutate_ng=lambda g: g.update({"lint": {"twin": "suite", "reason": g["suite-mac"]["reason"]}}),
                names="lint")
    n += broken("twin not needed", lambda j: j[AGGREGATOR].update(needs=["lint"]), names="twin")
    n += broken("twin lacks the make target", lambda j: j["suite"].update(steps=[{"run": "make other"}]),
                names="suite-mac")
    n += broken("non-gating runs no make target", lambda j: j["suite-mac"].update(steps=[{"run": "echo hi"}]),
                names="suite-mac")
    n += broken("job-level continue-on-error", lambda j: j["suite-mac"].update({"continue-on-error": True}),
                names="continue-on-error")
    n += broken("job-level if", lambda j: j["suite-mac"].update({"if": "false"}), names="`if`")
    n += broken("step-level continue-on-error",
                lambda j: j["suite-mac"].update(steps=[{"run": "make suite", "continue-on-error": True}]),
                names="continue-on-error")
    n += broken("step-level if",
                lambda j: j["suite-mac"].update(steps=[{"run": "make suite", "if": "runner.os != 'macOS'"}]),
                names="`if`")
    n += broken("gating job needs a non-gating one", lambda j: j["lint"].update(needs=["suite-mac"]),
                names="lint")
    # The real job list: a job added, and a real id dropped from a copy of the real needs.
    real = ci_jobs()
    added = dict(real)
    added["zz-new-job"] = {"steps": [{"run": "make zz"}]}
    assert any("zz-new-job" in line for line in aggregator_problems(added, NON_GATING)), \
        "a job added to the real ci.yml was not reported missing"
    n += 1
    dropped = copy.deepcopy(real)
    victim = _needs_list(dropped[AGGREGATOR])[0]
    dropped[AGGREGATOR]["needs"] = _needs_list(dropped[AGGREGATOR])[1:]
    assert any(victim in line for line in aggregator_problems(dropped, NON_GATING)), \
        f"real job {victim} dropped from needs was not reported"
    n += 1
    print(f"  ran {n} mutations, each reported")


def test_macos_preflight_job_is_the_linux_job_on_another_runner():
    jobs = ci_jobs()
    lin, mac = jobs.get("preflight-suite"), jobs.get("preflight-suite-macos")
    assert lin and mac, f"ci.yml needs both preflight-suite and preflight-suite-macos: {sorted(jobs)}"
    for key in ("name", "runs-on", "timeout-minutes", "permissions", "steps"):
        assert lin.get(key) == mac.get(key), f"preflight jobs differ in `{key}`"
    assert lin["runs-on"] == "${{ matrix.os }}", f"runs-on is {lin['runs-on']!r}"
    for job, os_name in ((lin, "ubuntu-latest"), (mac, "macos-latest")):
        include = job["strategy"]["matrix"]["include"]
        assert len(include) == 1 and include[0]["os"] == os_name, \
            f"{os_name} job must have a one-entry matrix for it: {include}"


def test_ci_runs_on_pushes_to_release_branches_so_a_release_commit_has_all_green():
    # release.yml refuses to tag a commit whose `all green` check is not green. A release commit lands on
    # release/v<N> by a merge, so CI must run on pushes there, or that commit never gets the check. A new
    # release line is cut from main, so main's ci.yml must carry the trigger too.
    with open(CI_YML, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    on = wf.get("on", wf.get(True)) or {}  # PyYAML reads the bare key `on` as True
    branches = (on.get("push") or {}).get("branches") or []
    assert "main" in branches, f"ci.yml push.branches lost main: {branches}"
    assert "release/v*" in branches, f"ci.yml push.branches must include 'release/v*': {branches}"


def test_needs_green_is_ci_only_with_a_waived_parity_entry():
    assert "needs-green" in ci_only(), "needs-green is not in CI_ONLY_CHECKS"
    assert "needs-green" not in prepush_checks() + local_checks(), "needs-green is reachable from the hook"
    e = parity_jobs().get(f"ci.yml:{AGGREGATOR}")
    assert e and e.get("waiver") == "ci-only" and "make needs-green" in e.get("reason", ""), \
        f"ci.yml:{AGGREGATOR} needs a ci-only waiver naming `make needs-green`: {e}"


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


def test_secrets_is_laptop_only_and_runs_the_vendored_scanner_not_a_suite():
    assert "secrets" in local_checks(), "secrets is not in LOCAL_CHECKS"
    assert "secrets" not in prepush_checks() + ci_only(), "secrets is also in another list"
    text = makefile_text()
    m = re.search(r"^secrets\s*:([^\n]*)\n((?:\t[^\n]*\n|[ \t]*\n)*)", text, re.M)
    assert m, "no Makefile target 'secrets'"
    assert "tools-gitleaks" in m.group(1).split(), "`secrets` needs the prerequisite tools-gitleaks"
    assert "scripts/check_secrets.py" in m.group(2), "the secrets recipe does not run scripts/check_secrets.py"
    assert not SUITE_REF.findall(m.group(2).replace("scripts/check_secrets.py", "")), \
        "the secrets recipe runs a test file"
    assert has_target(text, "tools-gitleaks"), "no Makefile target 'tools-gitleaks'"


def test_gitleaks_pin_in_ci_equals_the_vendored_pins_file():
    assert os.path.exists(PINS), "scripts/secret_scan_pins.json does not exist"
    with open(PINS, encoding="utf-8") as fh:
        pins = json.load(fh)
    job = ci_jobs().get("secrets-selftest")
    assert job, "ci.yml has no job `secrets-selftest`"
    step = [s for s in job["steps"] if s.get("name") == "install pinned gitleaks"]
    assert len(step) == 1, "secrets-selftest needs exactly one step named `install pinned gitleaks`"
    env = step[0].get("env") or {}
    assert env.get("GITLEAKS_VERSION") == pins["version"], \
        f"ci.yml GITLEAKS_VERSION {env.get('GITLEAKS_VERSION')!r} != pins {pins['version']!r}"
    assert env.get("GITLEAKS_SHA256") == pins["sha256"]["linux_x64"], \
        "ci.yml GITLEAKS_SHA256 differs from the pins file linux_x64"


def test_secrets_selftest_is_ci_only_runs_the_scanner_tests_and_stays_off_the_hook():
    assert "secrets-selftest" in ci_only(), "secrets-selftest is not in CI_ONLY_CHECKS"
    e = parity_jobs().get("ci.yml:secrets-selftest")
    assert e and e.get("waiver") == "ci-only" and "make secrets-selftest" in e.get("reason", ""), \
        f"ci.yml:secrets-selftest needs a ci-only waiver naming `make secrets-selftest`: {e}"
    job = ci_jobs().get("secrets-selftest")
    assert job and "secrets-selftest" in job_make_targets(job), "the job does not run `make secrets-selftest`"
    text = makefile_text()
    m = re.search(r"^secrets-selftest\s*:[^\n]*\n((?:\t[^\n]*\n|[ \t]*\n)*)", text, re.M)
    assert m and "scripts/test_check_secrets.py" in m.group(1), \
        "the secrets-selftest recipe does not run scripts/test_check_secrets.py"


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
    """Self-test: a raw command step is not a make step, and the list helper expands through make
    (a continuation line, a derived list) and refuses an undefined or empty variable."""
    assert MAKE_STEP.fullmatch("python3 -m pytest tests/ -q") is None
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "Makefile"), "w", encoding="utf-8") as fh:
            fh.write("A := a b \\\n  c\nB := x\nC := $(A) $(B)\nE :=\nfoo:\n\t@true\n")
        assert make_list("A", d) == ["a", "b", "c"]
        assert make_list("C", d) == ["a", "b", "c", "x"]
        for name in ("E", "NOPE"):
            try:
                make_list(name, d)
            except AssertionError:
                continue
            raise AssertionError(f"make_list accepted the empty or undefined variable {name}")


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


def checks_run_file(path):
    """True when a target listed in CHECKS runs `path` (the file's name appears in its recipe)."""
    text = makefile_text()
    return any(path in target_recipe(text, t) for t in checks())


def workflow_make_calls(path):
    with open(path, encoding="utf-8") as fh:
        wf = yaml.safe_load(fh)
    return [m.group(1) for job in wf["jobs"].values() for s in job.get("steps", []) if "run" in s
            for m in MAKE_STEP.finditer(s["run"])]


def test_checks_and_ci_yml_run_catalog_pin():
    """Pin, green today (R5): `catalog` is a target of CHECKS, and ci.yml runs it."""
    assert "catalog" in checks(), "CHECKS does not list catalog"
    assert "catalog" in targets_called(), "ci.yml does not run `make catalog`"


def test_preconditions_tests_run_under_a_target_of_checks():
    """R5, unheld (C9, 1): red until PR-5's Makefile line, green with it."""
    assert checks_run_file("tests/run_preconditions_tests.py"), \
        "no target of CHECKS runs tests/run_preconditions_tests.py"


@held_marker.held("I4")
def test_checks_ci_yml_and_release_yml_each_run_catalog_and_contract_drift():
    """R5, held until I4: contract-drift exists nowhere yet and release.yml runs neither target."""
    ci = checks()
    for t in ("catalog", "contract-drift"):
        assert t in ci, f"CHECKS does not list {t}"
        assert t in targets_called(), f"ci.yml does not run `make {t}`"
        assert t in workflow_make_calls(RELEASE_YML), f"release.yml does not run `make {t}`"


@held_marker.held("I4")
def test_contract_drift_tests_are_in_checks():
    """R5, held until I4: the drift test file comes with R3 (C1)."""
    assert checks_run_file("tests/run_contract_drift_tests.py"), \
        "no target of CHECKS runs tests/run_contract_drift_tests.py"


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
