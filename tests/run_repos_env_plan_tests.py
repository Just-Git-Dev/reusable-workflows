#!/usr/bin/env python3
"""Fixture tests for the F9 environments planner, scripts/repos_env_plan.py.

Contract: docs/repos-register.md §3 (the `environments:` key), §7.1 (F9 live state), §8 (action
list) and docs/repos-environments.md. Invocation:

    python3 scripts/repos_env_plan.py --feature environments --register <repos.yaml> --state <state.json>

(env REPOS_ENV_PLANNER overrides the script path.) The register fixture is JSON in a .yaml file.

State JSON: {"repos": {"<repo>": {"exists": bool, "environments": {"<env>":
  {"custom_branch_policies": bool, "policies": [{"name": str, "type": "branch"|"tag"}]}}}}}

Pinned here (the doc leaves them to the fixtures):
  * verbs: create-environment, add-branch-policy, remove-branch-policy, in-sync,
    unmanaged-environment, drift (report mode); NO other verb, and never one that deletes an
    environment or writes a secret/variable/reviewer;
  * a missing environment yields create-environment first, then one add-branch-policy per listed
    pattern; a policy is the pair (name, type), so the right name with the wrong type is one
    remove plus one add;
  * a repo with no `environments:` key is not examined: no action at all;
  * an error (repo `exists: false`, malformed register) prints nothing to stdout, one
    `error: <repo>: ...` line to stderr, exit 1.

Usage:  python3 tests/run_repos_env_plan_tests.py
"""

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLANNER = Path(os.environ.get("REPOS_ENV_PLANNER", ROOT / "scripts" / "repos_env_plan.py"))
FIX = Path(__file__).resolve().parent / "fixtures-repos-env"

ALLOWED = {"create-environment", "add-branch-policy", "remove-branch-policy", "in-sync",
           "unmanaged-environment", "drift", "skip", "unsupported"}
WRITE = {"create-environment", "add-branch-policy", "remove-branch-policy"}


def load_register():
    return json.loads((FIX / "repos.yaml").read_text())


def load_state():
    return json.loads((FIX / "state-base.json").read_text())


def repo(reg, name):
    return next(r for r in reg["repos"] if r["name"] == name)


def run(reg, state, feature="environments", extra=()):
    assert PLANNER.is_file(), "planner %s does not exist" % PLANNER.name
    with tempfile.TemporaryDirectory(dir=str(ROOT / ".scratch") if (ROOT / ".scratch").is_dir() else None) as d:
        rp, sp = Path(d) / "repos.yaml", Path(d) / "state.json"
        rp.write_text(json.dumps(reg))
        sp.write_text(json.dumps(state))
        p = subprocess.run([sys.executable, str(PLANNER), "--feature", feature,
                            "--register", str(rp), "--state", str(sp)] + list(extra),
                           capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def plan(reg, state):
    rc, out, err = run(reg, state)
    assert rc == 0, "rc=%d stderr=%s" % (rc, err.strip()[:300])
    try:
        acts = json.loads(out)
    except ValueError:
        raise AssertionError("stdout is not JSON: %r" % out[:200])
    assert isinstance(acts, list), "stdout is not an array"
    for a in acts:
        assert list(a.keys()) == ["feature", "repo", "action", "details"], "bad keys %s" % list(a)
        assert a["feature"] == "environments", "feature %r" % a["feature"]
        assert a["action"] in ALLOWED, "verb outside the contract: %s" % a["action"]
    return acts


def of(acts, name):
    return [a for a in acts if a["repo"] == name]


def shape(acts):
    return [(a["action"], a["details"]) for a in acts]


def pol(env, name, typ="branch"):
    return {"environment": env, "name": name, "type": typ}


def refused(reg, state, who):
    rc, out, err = run(reg, state)
    assert rc == 1, "rc=%s (want 1) stderr=%s" % (rc, err.strip()[:200])
    assert out.strip() == "", "stdout must be empty on error: %r" % out[:100]
    assert err.startswith("error: ") or "\nerror: " in err, err[:200]
    assert who in err, "error does not name %r: %s" % (who, err[:200])


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def everything_as_listed_is_in_sync_and_unlisted_repo_is_not_examined():
    acts = plan(load_register(), load_state())
    for name in ("svc-a", "svc-b"):
        mine = of(acts, name)
        assert mine and all(a["action"] == "in-sync" for a in mine), shape(mine)
    assert of(acts, "web") == [], "a repo with no environments: key must yield no action"


@case
def missing_environment_is_created_then_each_pattern_added():
    st = load_state()
    del st["repos"]["svc-a"]["environments"]["stage"]
    mine = of(plan(load_register(), st), "svc-a")
    s = shape([a for a in mine if a["action"] != "in-sync"])
    assert s[0] == ("create-environment", {"environment": "stage"}), s
    assert sorted(map(json.dumps, s[1:])) == sorted(map(json.dumps, [
        ("add-branch-policy", pol("stage", "main")),
        ("add-branch-policy", pol("stage", "v*", "tag"))])), s
    assert len(s) == 3, s


@case
def missing_pattern_on_existing_environment_is_added():
    st = load_state()
    st["repos"]["svc-b"]["environments"]["prod"]["policies"] = []
    mine = of(plan(load_register(), st), "svc-b")
    assert shape(mine) == [("add-branch-policy", pol("prod", "main"))], shape(mine)


@case
def custom_policies_off_still_adds_the_missing_pattern_with_no_extra_verb():
    st = load_state()
    e = st["repos"]["svc-b"]["environments"]["prod"]
    e["custom_branch_policies"] = False
    e["policies"] = []
    mine = of(plan(load_register(), st), "svc-b")
    assert ("add-branch-policy", pol("prod", "main")) in shape(mine), shape(mine)
    assert not any(a["action"] == "in-sync" for a in mine), shape(mine)


@case
def tag_policy_is_added_with_type_tag():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"name": "rel", "tags": ["v*"]}]
    mine = of(plan(reg, load_state()), "svc-b")
    s = shape(mine)
    assert s[0] == ("create-environment", {"environment": "rel"}), s
    assert ("add-branch-policy", pol("rel", "v*", "tag")) in s, s
    assert not any(d.get("type") == "branch" for a, d in s if a == "add-branch-policy"), s


@case
def extra_policy_on_a_listed_environment_is_removed():
    st = load_state()
    st["repos"]["svc-b"]["environments"]["prod"]["policies"].append({"name": "dev", "type": "branch"})
    mine = of(plan(load_register(), st), "svc-b")
    assert shape(mine) == [("remove-branch-policy", pol("prod", "dev"))], shape(mine)


@case
def right_name_wrong_type_is_one_remove_and_one_add():
    st = load_state()
    st["repos"]["svc-b"]["environments"]["prod"]["policies"] = [{"name": "main", "type": "tag"}]
    s = shape(of(plan(load_register(), st), "svc-b"))
    assert sorted(map(json.dumps, s)) == sorted(map(json.dumps, [
        ("remove-branch-policy", pol("prod", "main", "tag")),
        ("add-branch-policy", pol("prod", "main", "branch"))])), s


@case
def unmanaged_environment_is_reported_and_left_alone():
    st = load_state()
    st["repos"]["svc-b"]["environments"]["scratch"] = {"custom_branch_policies": False, "policies": []}
    mine = of(plan(load_register(), st), "svc-b")
    un = [a for a in mine if a["action"] == "unmanaged-environment"]
    assert len(un) == 1 and un[0]["details"] == {"environment": "scratch"}, shape(mine)
    assert not [a for a in mine if a["details"].get("environment") == "scratch"
                and a["action"] != "unmanaged-environment"], "an unmanaged environment was acted on"


@case
def unmanaged_environment_is_reported_in_report_mode_too():
    reg = load_register()
    repo(reg, "svc-b")["mode"] = "report"
    st = load_state()
    st["repos"]["svc-b"]["environments"]["scratch"] = {"custom_branch_policies": False, "policies": []}
    mine = of(plan(reg, st), "svc-b")
    assert ("unmanaged-environment", {"environment": "scratch"}) in shape(mine), shape(mine)


@case
def report_mode_yields_only_non_write_verbs_with_drift():
    reg = load_register()
    repo(reg, "svc-a")["mode"] = "report"
    st = load_state()
    del st["repos"]["svc-a"]["environments"]["stage"]
    st["repos"]["svc-a"]["environments"]["prod"]["policies"].append({"name": "dev", "type": "branch"})
    mine = of(plan(reg, st), "svc-a")
    assert not [a for a in mine if a["action"] in WRITE], "write verb in report mode: %s" % shape(mine)
    drifts = [a["details"] for a in mine if a["action"] == "drift"]
    assert {"would": "create-environment", "environment": "stage"} in drifts, drifts
    assert dict(would="remove-branch-policy", **pol("prod", "dev")) in drifts, drifts
    assert dict(would="add-branch-policy", **pol("stage", "main")) in drifts, drifts


@case
def mode_falls_back_to_defaults_then_report():
    reg = load_register()
    del reg["defaults"]
    st = load_state()
    del st["repos"]["svc-b"]["environments"]["prod"]
    mine = of(plan(reg, st), "svc-b")
    assert mine and not [a for a in mine if a["action"] in WRITE], shape(mine)
    assert any(a["action"] == "drift" for a in mine), shape(mine)


@case
def no_delete_verb_ever_even_when_register_drops_every_environment():
    reg = load_register()
    for r in reg["repos"]:
        r["environments"] = [{"name": "keep-one", "branches": ["main"]}] if r["name"] == "svc-b" else r.get("environments", [])
    repo(reg, "svc-a")["environments"] = [{"name": "only", "branches": ["main"]}]
    for mode in ("enforce", "report"):
        for r in reg["repos"]:
            r["mode"] = mode
        acts = plan(reg, load_state())
        for a in acts:
            blob = json.dumps(a).lower()
            for bad in ("delete", "secret", "variable", "reviewer", "wait"):
                assert bad not in a["action"].lower(), "forbidden verb %s" % a["action"]
        un = {(a["repo"], a["details"]["environment"]) for a in acts if a["action"] == "unmanaged-environment"}
        assert ("svc-a", "prod") in un and ("svc-a", "stage") in un, un


@case
def repo_that_does_not_exist_refuses_the_whole_run():
    st = load_state()
    st["repos"]["svc-b"] = {"exists": False}
    refused(load_register(), st, "svc-b")


@case
def repo_not_in_the_register_yields_no_action():
    st = load_state()
    st["repos"]["stranger"] = {"exists": True, "environments": {
        "prod": {"custom_branch_policies": False, "policies": []}}}
    acts = plan(load_register(), st)
    assert of(acts, "stranger") == [], shape(of(acts, "stranger"))


@case
def malformed_register_environment_with_neither_branches_nor_tags_is_refused():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"name": "prod"}]
    refused(reg, load_state(), "svc-b")


@case
def malformed_register_duplicate_environment_name_in_a_repo_is_refused():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"name": "prod", "branches": ["main"]},
                                        {"name": "prod", "branches": ["dev"]}]
    refused(reg, load_state(), "svc-b")
    same = {"name": "prod", "branches": ["main"]}       # a YAML alias gives one object twice
    errors = []
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import repos_env_plan
    assert repos_env_plan.validate_repo({"name": "x", "environments": [same, same]}, errors) is None
    assert errors == ["error: x: environment prod is listed twice"], errors


@case
def malformed_register_two_environments_that_differ_only_in_letter_case_are_refused():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"name": "prod", "branches": ["main"]},
                                        {"name": "Prod", "tags": ["v*"]}]
    refused(reg, load_state(), "svc-b")
    err = run(reg, load_state())[2]
    assert "environment Prod is listed twice: GitHub does not tell it from prod" in err, err


@case
def f9_write_steps_are_gated_on_report_only():
    steps = {s.get("name"): s for j in yaml.safe_load((Path(__file__).resolve().parents[1] / ".github" / "workflows"
             / "repos-environments.yml").read_text())["jobs"].values() for s in j.get("steps", [])}
    for name in ("Mint App token (administration:write)", "Apply the write actions in order"):
        assert steps[name]["if"].startswith("${{ !inputs.report_only && "), (name, steps[name]["if"])


@case
def malformed_register_environment_without_name_is_refused():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"branches": ["main"]}]
    refused(reg, load_state(), "svc-b")


@case
def malformed_register_empty_pattern_is_refused():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"name": "prod", "branches": [""]}]
    refused(reg, load_state(), "svc-b")


@case
def malformed_register_bad_environment_name_is_refused():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"name": "-rf prod", "branches": ["main"]}]
    refused(reg, load_state(), "svc-b")


@case
def one_bad_repo_means_no_partial_plan():
    reg = load_register()
    repo(reg, "svc-b")["environments"] = [{"name": "prod"}]
    st = load_state()
    del st["repos"]["svc-a"]["environments"]["stage"]      # svc-a alone would plan writes
    refused(reg, st, "svc-b")


@case
def required_reviewers_and_secrets_are_not_register_keys():
    reg = load_register()
    repo(reg, "svc-b")["environments"][0].update(
        {"reviewers": ["someone"], "wait_timer": 30, "secrets": {"X": "y"}})
    acts = plan(reg, load_state())
    assert shape(of(acts, "svc-b")) == [("in-sync", {})], shape(of(acts, "svc-b"))


@case
def unknown_feature_exits_nonzero_with_nothing_on_stdout():
    rc, out, err = run(load_register(), load_state(), feature="no-such-feature")
    assert rc != 0 and out.strip() == "", (rc, out[:100])


@case
def same_input_same_output():
    st = load_state()
    del st["repos"]["svc-a"]["environments"]["stage"]
    a = run(load_register(), copy.deepcopy(st))
    b = run(load_register(), copy.deepcopy(st))
    assert a[0] == 0 and a == b, (a[0], b[0])


# ---------------------------------------------------------------- main_only (register section 14.5)

CASE_TABLE = Path(__file__).resolve().parent / "fixtures-main-only" / "cases.json"
WORKFLOW = ROOT / ".github" / "workflows" / "repos-environments.yml"


def one_repo(entry, default_branch=None, **extra):
    r = dict({"name": "svc", "environments": [entry]}, **extra)
    if default_branch:
        r["default_branch"] = default_branch
    return {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce"}, "repos": [r]}


def one_state(env, policies):
    envs = {} if policies is None else {env: {"custom_branch_policies": True, "policies": policies}}
    return {"repos": {"svc": {"exists": True, "environments": envs}}}


def brk(env, default, kind, pattern, repo_name="svc"):
    return ("error: %s: environment %s: main_only allows only the default branch %s: remove the %s rule %s"
            % (repo_name, env, default, kind, pattern))


@case
def main_only_refuses_tags_and_every_branch_but_the_default():
    reg = one_repo({"name": "prod", "branches": ["main", "release/*", "mai*"], "tags": ["v*"], "main_only": True})
    rc, out, err = run(reg, one_state("prod", None))
    assert rc == 1 and out == "", (rc, out, err)
    want = [brk("prod", "main", "branch", "release/*"), brk("prod", "main", "branch", "mai*"),
            brk("prod", "main", "tag", "v*")]
    assert err.splitlines() == want, err
    # the default branch's name is the register's: the repo's, else defaults'
    reg = one_repo({"name": "prod", "branches": ["trunk", "main"], "main_only": True}, default_branch="trunk")
    rc, out, err = run(reg, one_state("prod", None))
    assert rc == 1 and err.splitlines() == [brk("prod", "trunk", "branch", "main")], (rc, err)
    reg = one_repo({"name": "prod", "branches": ["trunk"], "main_only": True})
    reg["defaults"]["default_branch"] = "trunk"
    plan(reg, one_state("prod", None))


@case
def main_only_key_accepted_outside_the_mode():
    for flag in (True, False):
        reg = one_repo({"name": "prod", "branches": ["main"], "main_only": flag})
        assert "accounts" not in reg["defaults"]
        acts = plan(reg, one_state("prod", [{"name": "main", "type": "branch"}]))
        assert shape(acts) == [("in-sync", {})], shape(acts)
    plan(one_repo({"name": "prod", "branches": ["main"], "tags": ["v*"], "main_only": False}),
         one_state("prod", None))
    for bad in ("yes", None, 1):
        rc, out, err = run(one_repo({"name": "prod", "branches": ["main"], "main_only": bad}),
                           one_state("prod", None))
        assert rc == 1 and out == "" and err.splitlines() == [
            "error: svc: environment prod: main_only must be true or false"], (bad, rc, err)


@case
def main_only_case_table_validator_column():
    cases = json.loads(CASE_TABLE.read_text())["cases"]
    examined, bad = 0, []
    for c in cases:
        entry, want = c["entry"], c["expect"]
        env = entry["name"]
        reg = one_repo(entry, default_branch=c["default_branch"])
        reg["repos"][0]["environments"].extend(c.get("beside", []))
        rc, out, err = run(reg, one_state(env, None))
        assert rc in (0, 1) and "Traceback" not in err, (c["id"], rc, err)
        got = "accept" if rc == 0 else "refuse"
        got_live = None
        if c["live"] is not None:
            rc, out, err = run(reg, one_state(env, c["live"]), extra=["--report-only"])
            assert rc in (0, 1) and "Traceback" not in err and "usage:" not in err, (c["id"], rc, err)
            drifts = [a for a in json.loads(out) if a["action"] == "drift"] if rc == 0 else []
            got_live = "pass" if rc == 0 and not drifts else "fail"
            if c["id"] == "live-tag-under-clean-entry":
                assert rc == 0 and [a["details"].get("widened") for a in drifts] == [True], (rc, drifts)
                assert err.splitlines() == [
                    "::error::svc: Environment prod is main_only, but its live rule holds the tag rule v*"], err
        if (got, got_live) != (want["f9"], want["f9_live"]):
            bad.append((c["id"], got, got_live))
        examined += 1
    print("     main_only case table, f9 and f9_live: %d of %d" % (examined, len(cases)))
    assert examined == len(cases) == 14, "%d of %d examined" % (examined, len(cases))
    assert not bad, bad


# ---------------------------------------------------------------- report_only, run through the shipped steps

# A fake `gh`: answers from fake.json {"<path without query>": [page, ...]}; a page {"fail": text} fails that
# page. Without --paginate only the first page is served. A path it does not know is a 404.
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
here = os.environ["FAKE_DIR"]
args = sys.argv[1:]
with open(os.path.join(here, "calls.log"), "a") as f:
    f.write(json.dumps(args) + "\n")
if "-X" in args or "-f" in args or "--input" in args:
    sys.exit(0)
path = args[1].split("?")[0]
pages = json.load(open(os.path.join(here, "fake.json"))).get(path, [{"fail": "gh: Not Found (HTTP 404)"}])
if "--paginate" not in args:
    pages = pages[:1]
for page in pages:
    if isinstance(page, dict) and "fail" in page:
        sys.stderr.write(page["fail"] + "\n")
        sys.exit(1)
    text = json.dumps(page)
    if "--jq" in args:
        p = subprocess.run(["jq", "-c", args[args.index("--jq") + 1]], input=text, capture_output=True, text=True)
        if p.returncode:
            sys.exit(p.returncode)
        sys.stdout.write(p.stdout)
    else:
        sys.stdout.write(text)
'''


def expression(expr, ctx):
    """Evaluate the little of the Actions expression language this workflow uses."""
    py = expr.strip()
    if py.startswith("${{"):
        py = py[3:-2]
    py = py.replace("&&", " and ").replace("||", " or ")
    py = re.sub(r"!(?!=)", " not ", py)
    py = re.sub(r"\b(inputs|secrets|steps|github|env)((?:\.[A-Za-z0-9_-]+)+)",
                lambda m: "look(%r)" % (m.group(1) + m.group(2)), py)
    return eval(py.strip(), {"look": lambda k: ctx.get(k, "")})


class Run:
    pass


def workflow(reg, fake, report_only=True, client_id="Iv23liExample"):
    """Run the shipped job's run steps in order, as a runner would, with a fake gh. A `uses` step is not run;
    the mint steps that would run are recorded."""
    doc = yaml.safe_load(WORKFLOW.read_text())
    on = doc.get("on") or doc.get(True)
    inputs = {k: v.get("default", "") for k, v in on["workflow_call"]["inputs"].items()}
    assert "report_only" in inputs, "the workflow has no report_only input"
    inputs.update(report_only=report_only, client_id=client_id)
    ctx = {"inputs.%s" % k: v for k, v in inputs.items()}
    ctx.update({"secrets.app_key": "k" if client_id else "", "secrets.github-token": "" if client_id else "t",
                "github.ref": "refs/heads/main"})
    res = Run()
    res.rc, res.log, res.mints, res.ran = 0, "", [], []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for d in ("bin", "fake", "work", "temp"):
            (tmp / d).mkdir()
        (tmp / "bin" / "gh").write_text(FAKE_GH)
        (tmp / "bin" / "gh").chmod(0o755)
        (tmp / "fake" / "fake.json").write_text(json.dumps(fake))
        (tmp / "work" / "repos.yaml").write_text(json.dumps(reg))
        (tmp / "work" / ".repos-src").symlink_to(ROOT)
        summary = tmp / "summary.md"
        summary.write_text("")
        for i, step in enumerate(doc["jobs"]["repos"]["steps"]):
            if "if" in step and not expression(str(step["if"]), ctx):
                continue
            sid = step.get("id")
            if "uses" in step:
                if "create-github-app-token" in step["uses"]:
                    res.mints.append((sid, step["with"], {k: ctx.get(k, "") for k in ("steps.reg.outputs.repos",
                                      "steps.targets.outputs.targets")}))
                    ctx["steps.%s.outputs.token" % sid] = "token-" + sid
                continue
            if step["name"] == "Install the pinned planner dependencies":
                continue
            env = dict(os.environ, FAKE_DIR=str(tmp / "fake"), RUNNER_TEMP=str(tmp / "temp"),
                       GITHUB_OUTPUT=str(tmp / ("out%d" % i)), GITHUB_STEP_SUMMARY=str(summary),
                       PATH="%s%s%s%s%s" % (tmp / "bin", os.pathsep, Path(sys.executable).parent, os.pathsep,
                                            os.environ["PATH"]))
            for k, v in (step.get("env") or {}).items():
                value = re.sub(r"\$\{\{(.*?)\}\}", lambda m: _text(expression(m.group(1), ctx)), str(v))
                env[k] = value
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
                               capture_output=True, text=True, env=env, cwd=tmp / "work")
            res.ran.append(step["name"])
            res.log += p.stdout + p.stderr
            out = tmp / ("out%d" % i)
            if sid and out.exists():
                for line in out.read_text().splitlines():
                    k, _, v = line.partition("=")
                    ctx["steps.%s.outputs.%s" % (sid, k)] = v
            if p.returncode:
                res.rc = p.returncode
                break
        res.summary = summary.read_text()
        calls = tmp / "fake" / "calls.log"
        res.calls = [json.loads(x) for x in calls.read_text().splitlines()] if calls.exists() else []
        plan_file = tmp / "temp" / "plan.json"
        res.plan = json.loads(plan_file.read_text()) if plan_file.exists() and plan_file.stat().st_size else None
    res.changes = ctx.get("steps.changes.outputs.changes")
    return res


def _text(value):
    return ("true" if value else "false") if isinstance(value, bool) else str(value)


ORG_API = "repos/Example-Org/"


def fake_repo(name, envs=None, collaborators=None, teams=None):
    """envs: {env name: [(pattern, type), ...]}. collaborators / teams: lists of pages."""
    envs = envs or {}
    out = {ORG_API + name: [{"name": name}],
           ORG_API + name + "/environments": [{"environments": [
               {"name": e, "deployment_branch_policy": {"custom_branch_policies": True}} for e in envs]}]}
    for e, rules in envs.items():
        out[ORG_API + name + "/environments/%s/deployment-branch-policies" % e] = [
            {"branch_policies": [{"id": i, "name": n, "type": t} for i, (n, t) in enumerate(rules)]}]
    if collaborators is not None:
        out[ORG_API + name + "/collaborators"] = collaborators
    if teams is not None:
        out[ORG_API + name + "/teams"] = teams
    return out


def person(login, level):
    """A collaborator entry; level is admin, maintain, push, triage or pull."""
    order = ["pull", "triage", "push", "maintain", "admin"]
    return {"login": login, "permissions": {p: order.index(p) <= order.index(level) for p in order}}


def team(slug, level):
    return {"slug": slug, "permission": level}


def writes_made(res):
    return [c for c in res.calls if "-X" in c or "-f" in c or "--input" in c]


def lines(text, start):
    return [x for x in text.splitlines() if x.startswith(start)]


PROD = {"name": "prod", "branches": ["main"]}


def assert_read_only(res):
    assert writes_made(res) == [], writes_made(res)
    for sid, w, _ in res.mints:
        assert "write" not in [v for k, v in w.items() if k.startswith("permission-")], (sid, w)
    assert "Apply the write actions in order" not in res.ran, res.ran


@case
def f9_report_only_writes_nothing_and_fails_on_a_widened_rule():
    reg = one_repo(dict(PROD, main_only=True))
    wide = fake_repo("svc", {"prod": [("main", "branch"), ("v*", "tag")]})
    res = workflow(reg, wide)
    assert res.rc == 1, (res.rc, res.log)
    assert res.ran[-1] == "Fail on a finding (report_only)", (res.ran, res.log)
    assert_read_only(res)
    assert [m[0] for m in res.mints] == ["app-ro"], res.mints
    assert shape(res.plan) == [("drift", dict(would="remove-branch-policy", widened=True,
                                              **pol("prod", "v*", "tag")))], res.plan
    assert lines(res.summary, "Examined") == [
        "Examined **1** repo(s) and **1** environment(s); **0** write action(s) in the plan; "
        "report_only: **1** difference(s), **1** widened."], res.summary
    assert lines(res.summary, "Writers") == [
        "Writers: no repo carries a writers key; nothing was compared."], res.summary
    assert "::error::report_only: 1 difference(s), 1 widened; writers: 0 unlisted, 0 missing" in res.log, res.log
    assert "::error::svc: Environment prod is main_only, but its live rule holds the tag rule v*" in res.log
    assert res.changes == "[]", res.changes
    # in sync: green
    res = workflow(reg, fake_repo("svc", {"prod": [("main", "branch")]}))
    assert res.rc == 0 and res.changes == "[]", (res.rc, res.log)
    assert "0** difference(s), **0** widened." in res.summary, res.summary
    # a narrower rule still fails, with nothing widened
    two = one_repo({"name": "prod", "branches": ["main", "dev"]})
    res = workflow(two, fake_repo("svc", {"prod": [("main", "branch")]}))
    assert res.rc == 1, res.log
    assert "::error::report_only: 1 difference(s), 0 widened; writers: 0 unlisted, 0 missing" in res.log, res.log
    # a missing Environment: D 2, W 1. A rule with custom policies off: only the first add is widened
    res = workflow(one_repo(PROD), fake_repo("svc"))
    assert res.rc == 1 and "report_only: 2 difference(s), 1 widened" in res.log, res.log
    assert [a["details"].get("widened") for a in res.plan] == [True, None], res.plan
    assert "report_only: **2** difference(s), **1** widened." in res.summary, res.summary
    off = fake_repo("svc", {"prod": []})
    off[ORG_API + "svc/environments"] = [{"environments": [{"name": "prod", "deployment_branch_policy": None}]}]
    res = workflow(two, off)
    assert [a["details"].get("widened") for a in res.plan] == [True, None], res.plan
    # an unlisted Environment is reported and is not a failure
    res = workflow(one_repo(PROD), fake_repo("svc", {"prod": [("main", "branch")], "old": []}))
    assert res.rc == 0 and ("unmanaged-environment", {"environment": "old"}) in shape(res.plan), res.log
    assert "Examined **1** repo(s) and **1** environment(s)" in res.summary, res.summary
    # report_only lowers only: without it the same register and state write, with no widened key
    res = workflow(reg, wide, report_only=False)
    assert res.rc == 0 and len(writes_made(res)) == 1, (res.log, res.calls)
    assert [m[0] for m in res.mints] == ["app-ro", "app-rw"], res.mints
    assert shape(res.plan) == [("remove-branch-policy", pol("prod", "v*", "tag"))], res.plan
    assert "report_only" not in res.summary and "Writers" not in res.summary, res.summary


def writers_register(writers, environments=True):
    reg = one_repo(PROD)
    if not environments:
        del reg["repos"][0]["environments"]
    reg["repos"][0]["writers"] = writers
    reg["defaults"]["accounts"] = "project-owned"
    return reg


IN_SYNC = {"prod": [("main", "branch")]}


@case
def f9_report_only_reports_an_unlisted_writer():
    reg = writers_register(["Alice", "bob", "Example-Org/platform", "Example-Org/ops"])
    fake = fake_repo("svc", IN_SYNC,
                     # carol is on the second page; alice is a member of the team too; dave only reads
                     collaborators=[[person("alice", "admin"), person("dave", "triage")],
                                    [person("carol", "push"), person("erin", "pull")]],
                     teams=[[team("Platform", "push"), team("readers", "pull")], [team("extra", "maintain")]])
    res = workflow(reg, fake)
    assert res.rc == 1, res.log
    assert_read_only(res)
    got = shape(res.plan)
    assert got == [
        ("in-sync", {}),
        ("unlisted-writer", {"writer": "carol", "kind": "person", "permission": "push"}),
        ("unlisted-writer", {"writer": "Example-Org/extra", "kind": "team", "permission": "maintain"}),
        ("listed-writer-missing", {"writer": "bob", "kind": "person"}),
        ("listed-writer-missing", {"writer": "Example-Org/ops", "kind": "team"})], got
    for line in ("::error::svc: the person carol can push (push) and is not in writers",
                 "::error::svc: the team Example-Org/extra can push (maintain) and is not in writers",
                 "::error::svc: the person bob is in writers and cannot push",
                 "::error::svc: the team Example-Org/ops is in writers and cannot push",
                 "::error::report_only: 0 difference(s), 0 widened; writers: 2 unlisted, 2 missing"):
        assert line in res.log.splitlines(), (line, res.log)
    assert lines(res.summary, "Writers") == ["Writers: compared **1** repo(s); **2** unlisted, **2** missing."]
    reads = [c[1] for c in res.calls if "collaborators" in c[1] or c[1].endswith("/teams")]
    assert reads == [ORG_API + "svc/collaborators?affiliation=direct", ORG_API + "svc/teams"], reads
    # the token for these reads asks for administration: read, for the repos with the key too
    assert [m[0] for m in res.mints] == ["app-ro-writers"], res.mints
    assert res.mints[0][1]["permission-administration"] == "read", res.mints
    # a register whose only F9 key is writers is examined, and an empty list is an answer
    only = writers_register([], environments=False)
    res = workflow(only, fake_repo("svc", collaborators=[[]], teams=[[]]))
    assert res.rc == 0, res.log
    assert res.mints[0][2]["steps.reg.outputs.repos"] == "svc", res.mints
    assert lines(res.summary, "Writers") == ["Writers: compared **1** repo(s); **0** unlisted, **0** missing."]
    assert "Examined **0** repo(s) and **0** environment(s)" in res.summary, res.summary
    res = workflow(writers_register(["alice"], environments=False),
                   fake_repo("svc", collaborators=[[]], teams=[[]]))
    assert res.rc == 1 and "writers: 0 unlisted, 1 missing" in res.log, res.log
    # the caller's token instead of the App
    res = workflow(only, fake_repo("svc", collaborators=[[]], teams=[[]]), client_id="")
    assert res.rc == 0 and res.mints == [], res.log
    # without report_only, a writers-only register is the failure it is today, and nothing reads writers
    res = workflow(only, fake_repo("svc"), report_only=False)
    assert res.rc == 1 and "nothing to examine" in res.log, res.log


@case
def f9_report_only_fails_on_a_refused_writers_read():
    reg = writers_register(["alice"])
    ok_c, ok_t = [[person("alice", "push")]], [[]]
    broken = []
    for code in ("gh: Forbidden (HTTP 403)", "gh: Not Found (HTTP 404)"):
        broken.append((code, [{"fail": code}], ok_t))
        broken.append((code, ok_c, [{"fail": code}]))
    broken.append(("HTTP 502", ok_c + [{"fail": "gh: Bad Gateway (HTTP 502)"}], ok_t))
    broken.append(("HTTP 502", ok_c, [[team("platform", "push")], {"fail": "gh: Bad Gateway (HTTP 502)"}]))
    # an answer that cannot be judged
    broken.append(("", [[{"permissions": {"push": True}}]], ok_t))
    broken.append(("", [[{"login": "mallory"}]], ok_t))
    broken.append(("", ok_c, [[{"permission": "push"}]]))
    broken.append(("", ok_c, [[{"slug": "platform"}]]))
    broken.append(("", [{"message": "unexpected"}], ok_t))
    broken.append(("", [], ok_t))
    for text, collaborators, teams in broken:
        res = workflow(reg, fake_repo("svc", IN_SYNC, collaborators=collaborators, teams=teams))
        assert res.rc == 1 and res.plan is None, (text, collaborators, teams, res.rc, res.log)
        errs = [x for x in res.log.splitlines() if x.startswith("::error::")]
        assert len(errs) == 1, errs
        assert errs[0].startswith("::error::Example-Org/svc: the writers could not be read (") \
            and errs[0].endswith("): nothing was compared, and this is not a pass. The token must be able to list "
                                 "the repo's collaborators and teams (docs/repos-environments.md, report_only)"), errs
        assert text in errs[0], (text, errs)
        assert "unlisted" not in res.log + res.summary, res.log + res.summary
    assert len(broken) == 12
    # the planner too: state with no writers read is never zero writers
    state = one_state("prod", [{"name": "main", "type": "branch"}])
    rc, out, err = run(reg, state, extra=["--report-only"])
    assert rc == 1 and out == "" and "writers were not read" in err, (rc, out, err)


@case
def f9_report_only_compares_nothing_without_a_writers_key():
    res = workflow(one_repo(PROD), fake_repo("svc", IN_SYNC))
    assert res.rc == 0, res.log
    assert not [c for c in res.calls if "collaborators" in c[1] or c[1].endswith("/teams")], res.calls
    assert lines(res.summary, "Writers") == ["Writers: no repo carries a writers key; nothing was compared."]
    assert [m[0] for m in res.mints] == ["app-ro"], res.mints
    assert "permission-administration" not in res.mints[0][1], res.mints
    # without report_only a writers key is not compared either
    res = workflow(writers_register(["alice"]), fake_repo("svc", IN_SYNC), report_only=False)
    assert res.rc == 0, res.log
    assert not [c for c in res.calls if "collaborators" in c[1] or c[1].endswith("/teams")], res.calls
    assert [m[0] for m in res.mints] == ["app-ro"], res.mints


def main():
    failed = 0
    for fn in CASES:
        try:
            fn()
            print("ok   %s" % fn.__name__)
        except AssertionError as e:
            failed += 1
            print("FAIL %s: %s" % (fn.__name__, str(e)[:300]))
        except Exception as e:
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(e).__name__, str(e)[:300]))
    print("%d cases run, %d failed" % (len(CASES), failed))
    return 1 if failed or not CASES else 0


if __name__ == "__main__":
    sys.exit(main())
