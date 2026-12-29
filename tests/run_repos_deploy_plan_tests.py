#!/usr/bin/env python3
"""Fixture tests for the F7 deploy-scope planner, scripts/repos_deploy_plan.py.

Output contract: docs/repos-register.md §8 (action list) and §6 F7. This file pins the F7
parts the doc leaves to "the fixtures", so it is the implementer's contract:

  Invocation   python3 scripts/repos_deploy_plan.py --feature deploy-scope \
                   --register <repos.yaml> --state <state.json>
               (env REPOS_DEPLOY_PLANNER overrides the script path; used only to prove the
               suite is not vacuous against a stub.) The register fixture is JSON written to a
               .yaml file (JSON is valid YAML), so these tests need no YAML library.

  State JSON   {
                 "project_id": "example-proj",
                 "cloud_run_jobs": {"<job>": {"service_account": "<email>", "iam": [POLICY]}},  # mode only
                 "cloud_run_services": {"<service>": {"iam": [POLICY]}},   # absent key = missing
                 "service_accounts":   {"<sa name>":  {"iam": [POLICY]}},  # runtime SAs
                 "gar_repositories":   {"<location>/<repo>": {"iam": [POLICY]}},
               }
               POLICY = {"role": "roles/..", "members": ["serviceAccount:..", ..]}
  Flags        --repo-admin-sa-email <email> is REQUIRED (the repo-admin SA; missing -> rc 2, no
               stdout). --protected-service-accounts no longer exists (unknown flag -> rc 2).
  Ruling 21    F7 writes NO service-account policy. The runtime SA is DERIVED: `<d>-run`
               (`runtime_service_account` optional; if present it must equal `<d>-run`, else
               `error: <repo>: ...` rc 1). F7 only READS `<d>-run`'s policy and reports
               needs-jgd{resource_type, resource (runtime SA email), role serviceAccountUser,
               member, needs: "deployed_by: <d>-deployer" | "act_as: repo-admin"} in BOTH modes
               when the line is not live (act_as only while the service is still to be created).
  Jobs         mode only. Order per repo: the starter's act-as lines go with the other act-as lines, the run.job
               line after the service entries, unregistered-binding last. job-missing{job, region, reason} in BOTH
               modes while the Job is not live.
  Names        deployer SA = "<deployable>-deployer" (deployable = Cloud Run service name, or
               GKE workload). member = "serviceAccount:<sa>@<project_id>.iam.gserviceaccount.com".
               add-resource-binding.resource: run.service -> service name;
               artifactregistry.repository ->
               "<location>/<repo>" (the register's image_repository). GKE has no cluster-level IAM,
               so there is no container.cluster resource_type.
  Order        per deployable: create-service, run.developer on the service,
               artifactregistry.writer, then needs-jgd lines. A run.service binding's details also carry
               "region" (the register's region; no live lookup is ever needed).
  GKE          ruling 19: a `gke` entry yields exactly one unsupported{"key": "gke", "reason"} in
               BOTH modes and nothing else (no apply-k8s-rbac verb exists, no cluster state is
               read).
  Mode         repo.mode, else defaults.mode, else "report". Report mode: drift{would:<verb>,
               ...that verb's details}.
  No legacy    F7 reads no project-level IAM: there is no legacy-grant verb and no project_roles.
  Errors       deployer name > 30 chars -> `error: <repo>: ...` on stderr, empty stdout, rc 1.

Usage:  python3 tests/run_repos_deploy_plan_tests.py
"""

import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLANNER = Path(os.environ.get("REPOS_DEPLOY_PLANNER", ROOT / "scripts" / "repos_deploy_plan.py"))
FIX = Path(__file__).resolve().parent / "fixtures-repos-deploy"

WRITE_VERBS = {"create-service", "add-resource-binding"}
NON_WRITE = {"in-sync", "skip", "drift", "unsupported", "needs-jgd"}
RUN_DEV = "roles/run.developer"
SA_USER = "roles/iam.serviceAccountUser"
GAR_W = "roles/artifactregistry.writer"
SUFFIX = ".iam.gserviceaccount.com"
ADMIN_EMAIL = "repo-admin@example-proj.iam.gserviceaccount.com"


def member(sa):
    return "serviceAccount:%s@example-proj%s" % (sa, SUFFIX)


def email(sa):
    return "%s@example-proj%s" % (sa, SUFFIX)


def load_register():
    return json.loads((FIX / "repos.yaml").read_text())


def load_state():
    return json.loads((FIX / "state-base.json").read_text())


def repo(reg, name):
    return next(r for r in reg["repos"] if r["name"] == name)


def run(reg, state, extra=(), admin=ADMIN_EMAIL):
    with tempfile.TemporaryDirectory(dir=str(ROOT / ".scratch") if (ROOT / ".scratch").is_dir() else None) as d:
        rp, sp = Path(d) / "repos.yaml", Path(d) / "state.json"
        rp.write_text(json.dumps(reg))
        sp.write_text(json.dumps(state))
        p = subprocess.run(
            [sys.executable, str(PLANNER), "--feature", "deploy-scope",
             "--register", str(rp), "--state", str(sp)]
            + (["--repo-admin-sa-email", admin] if admin else []) + list(extra),
            capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def plan(reg, state):
    """Return the parsed action list, or raise AssertionError with context."""
    rc, out, err = run(reg, state)
    assert rc == 0, "rc=%d stderr=%s" % (rc, err.strip()[:300])
    try:
        acts = json.loads(out)
    except ValueError:
        raise AssertionError("stdout is not JSON: %r" % out[:200])
    assert isinstance(acts, list), "stdout is not an array"
    for a in acts:
        assert list(a.keys()) == ["feature", "repo", "action", "details"], "bad keys %s" % list(a)
        assert a["feature"] == "deploy-scope", "feature %r" % a["feature"]
    return acts


def of(acts, name):
    return [a for a in acts if a["repo"] == name]


def shape(acts):
    return [(a["action"], a["details"]) for a in acts]


def binding(rtype, res, role, mem, region="europe-west1"):
    d = {"resource_type": rtype, "resource": res, "role": role, "member": mem}
    if rtype == "run.service":
        d["region"] = region
    return ("add-resource-binding", d)


def run_bindings(svc, runtime, sa, gar="europe-west1/services"):
    # ruling 21: F7 writes NO service-account policy, so no iam.serviceAccount binding appears here
    m = member(sa)
    return [binding("run.service", svc, RUN_DEV, m),
            binding("artifactregistry.repository", gar, GAR_W, m)]


def needs_jgd(runtime, line, mem):
    return ("needs-jgd", {"resource_type": "iam.serviceAccount", "resource": email(runtime),
                          "role": SA_USER, "member": mem, "needs": line})


def needs_deployed_by(runtime, sa):
    return needs_jgd(runtime, "deployed_by: " + sa, member(sa))


def needs_act_as(runtime):
    return needs_jgd(runtime, "act_as: repo-admin", "serviceAccount:" + ADMIN_EMAIL)


def create(svc, runtime, region="europe-west1"):
    return ("create-service", {"service": svc, "region": region,
                               "runtime_service_account": runtime, "image": "placeholder"})


def fully_bound_state():
    st = load_state()
    st["cloud_run_services"]["payments-api"] = {"iam": [
        {"role": RUN_DEV, "members": [member("payments-api-deployer")]}]}
    st["cloud_run_services"]["ledger-worker"] = {"iam": [
        {"role": RUN_DEV, "members": [member("ledger-worker-deployer")]}]}
    for rt, sa in (("payments-api-run", "payments-api-deployer"),
                   ("ledger-worker-run", "ledger-worker-deployer")):
        st["service_accounts"][rt] = {"iam": [{"role": SA_USER, "members": [
            member(sa), "serviceAccount:" + ADMIN_EMAIL]}]}
    st["gar_repositories"]["europe-west1/services"] = {"iam": [{"role": GAR_W, "members": [
        member("payments-api-deployer"), member("ledger-worker-deployer")]}]}
    return st


# --------------------------------------------------------------------------- cases
CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def missing_service_is_created_then_bound():
    acts = of(plan(load_register(), load_state()), "payments-api")
    exp = [create("payments-api", "payments-api-run")] + run_bindings(
        "payments-api", "payments-api-run", "payments-api-deployer") + [
        needs_deployed_by("payments-api-run", "payments-api-deployer")]
    assert shape(acts) == exp, "got %s" % json.dumps(shape(acts))


@case
def create_comes_before_every_binding():
    acts = of(plan(load_register(), load_state()), "payments-api")
    names = [a["action"] for a in acts]
    assert names[0] == "create-service" and names.count("create-service") == 1, names
    assert names.index("create-service") < names.index("add-resource-binding"), names


@case
def existing_service_is_not_recreated():
    acts = of(plan(load_register(), load_state()), "ledger-worker")
    assert shape(acts) == run_bindings(
        "ledger-worker", "ledger-worker-run", "ledger-worker-deployer") + [
        needs_deployed_by("ledger-worker-run", "ledger-worker-deployer")], json.dumps(shape(acts))


@case
def partially_bound_adds_only_the_missing_bindings():
    st = load_state()
    st["cloud_run_services"]["ledger-worker"]["iam"] = [
        {"role": RUN_DEV, "members": [member("ledger-worker-deployer")]}]
    acts = of(plan(load_register(), st), "ledger-worker")
    exp = run_bindings("ledger-worker", "ledger-worker-run", "ledger-worker-deployer")[1:] + [
        needs_deployed_by("ledger-worker-run", "ledger-worker-deployer")]
    assert shape(acts) == exp, json.dumps(shape(acts))


@case
def run_developer_only_on_the_service_never_project_level():
    acts = plan(load_register(), load_state())
    for a in acts:
        if a["action"] != "add-resource-binding":
            continue
        d = a["details"]
        assert d["resource_type"] in {"run.service", "artifactregistry.repository"}, d
        if d["role"] == RUN_DEV:
            assert d["resource_type"] == "run.service", d
    devs = [a for a in acts if a["action"] == "add-resource-binding" and a["details"]["role"] == RUN_DEV]
    assert len(devs) == 2, "expected one run.developer per Cloud Run deployable, got %d" % len(devs)


@case
def r21_f7_writes_no_service_account_policy_in_any_state():
    # ruling 21: the runtime SA's policy has exactly one writer (JGD). F7 may only READ it.
    for st in (load_state(), fully_bound_state()):
        for mode in ("enforce", "report"):
            reg = load_register()
            reg["defaults"]["mode"] = mode
            for a in plan(reg, st):
                d = a["details"]
                assert d.get("resource_type") != "iam.serviceAccount" or a["action"] == "needs-jgd", a
                assert d.get("would") != "add-resource-binding" or d["resource_type"] != "iam.serviceAccount", a


@case
def r21_runtime_sa_deployed_by_line_missing_is_needs_jgd_in_both_modes():
    for mode in ("enforce", "report"):
        reg = load_register()
        reg["defaults"]["mode"] = mode
        got = shape(of(plan(reg, load_state()), "ledger-worker"))
        assert needs_deployed_by("ledger-worker-run", "ledger-worker-deployer") in got, got
        assert "add-resource-binding" not in [g[0] for g in got if g[1].get("resource_type") == "iam.serviceAccount"], got


@case
def r21_deployed_by_line_live_means_no_needs_jgd():
    st = load_state()
    st["service_accounts"]["ledger-worker-run"]["iam"] = [
        {"role": SA_USER, "members": [member("ledger-worker-deployer"), "serviceAccount:" + ADMIN_EMAIL]}]
    got = shape(of(plan(load_register(), st), "ledger-worker"))
    assert got == run_bindings("ledger-worker", "ledger-worker-run", "ledger-worker-deployer"), got
    # another role or another member does not count as live
    st["service_accounts"]["ledger-worker-run"]["iam"] = [
        {"role": "roles/iam.serviceAccountTokenCreator", "members": [member("ledger-worker-deployer")]},
        {"role": SA_USER, "members": [member("someone-else-aa")]}]
    got = shape(of(plan(load_register(), st), "ledger-worker"))
    assert needs_deployed_by("ledger-worker-run", "ledger-worker-deployer") in got, got


@case
def r21_runtime_sa_absent_from_state_is_needs_jgd_not_an_error():
    st = load_state()
    st["service_accounts"].pop("ledger-worker-run")
    got = shape(of(plan(load_register(), st), "ledger-worker"))
    assert needs_deployed_by("ledger-worker-run", "ledger-worker-deployer") in got, got


@case
def r21_act_as_for_repo_admin_is_reported_only_when_creating_a_service():
    # existing service (ledger-worker): repo-admin act_as is not needed, so never reported
    got = shape(of(plan(load_register(), load_state()), "ledger-worker"))
    assert needs_act_as("ledger-worker-run") not in got, got
    # new service (payments-api): reported until the line is live; then gone
    st = load_state()
    st["service_accounts"]["payments-api-run"]["iam"] = [
        {"role": SA_USER, "members": ["serviceAccount:" + ADMIN_EMAIL]}]
    got = shape(of(plan(load_register(), st), "payments-api"))
    assert needs_act_as("payments-api-run") not in got and needs_deployed_by(
        "payments-api-run", "payments-api-deployer") in got, got


@case
def r21_new_service_with_act_as_not_live_plans_only_needs_jgd_in_both_modes():
    # review F2: `gcloud run deploy --service-account=<d>-run` needs repo-admin's act_as on it. While
    # that line is not live (SA present without it, or SA absent) nothing may be created or bound.
    absent = load_state()
    absent["service_accounts"].pop("payments-api-run")
    present = load_state()
    present["service_accounts"]["payments-api-run"]["iam"] = [
        {"role": SA_USER, "members": [member("someone-else-aa")]}]
    for label, st in (("sa absent", absent), ("sa without act_as", present)):
        for mode in ("enforce", "report"):
            reg = load_register()
            reg["defaults"]["mode"] = mode
            got = shape(of(plan(reg, st), "payments-api"))
            exp = [needs_act_as("payments-api-run"),
                   needs_deployed_by("payments-api-run", "payments-api-deployer")]
            assert got == exp, "%s/%s: %s" % (label, mode, json.dumps(got))


@case
def r21_new_service_with_act_as_live_is_created_then_bound():
    st = load_state()
    st["service_accounts"]["payments-api-run"]["iam"] = [
        {"role": SA_USER, "members": ["serviceAccount:" + ADMIN_EMAIL]}]
    for mode in ("enforce", "report"):
        reg = load_register()
        reg["defaults"]["mode"] = mode
        verbs = [g[0] if mode == "enforce" else g[1].get("would", g[0])
                 for g in shape(of(plan(reg, st), "payments-api"))]
        assert verbs[0] == "create-service" and "add-resource-binding" in verbs, verbs
        assert "needs-jgd" in verbs, verbs         # deployed_by is still outstanding


def _expect_planner_error(mutate, needle):
    reg = load_register()
    mutate(repo(reg, "payments-api")["deploys"][0])
    rc, out, err = run(reg, load_state())
    lines = [ln for ln in err.splitlines() if ln.strip()]
    assert rc == 1 and out.strip() == "", (rc, out[:100], err[:200])
    assert lines and all(ln.startswith("error: ") for ln in lines) and needle in err, err[:300]


@case
def r21_derived_ids_outside_gcp_length_are_an_early_error():
    # review 5: `a-run` is 5 chars (GCP minimum 6): JGD could never declare it
    def one_char(d):
        d["cloud_run"] = "a"
        d.pop("runtime_service_account", None)
    _expect_planner_error(one_char, "a-run")
    # `<d>-deployer` over 30 chars
    _expect_planner_error(lambda d: d.update({"cloud_run": "x" * 22, "runtime_service_account": "x" * 22 + "-run"}),
                          "-deployer")


@case
def artifact_registry_writer_on_the_image_repository():
    acts = of(plan(load_register(), load_state()), "payments-api")
    w = [a["details"] for a in acts if a["action"] == "add-resource-binding"
         and a["details"]["role"] == GAR_W]
    assert w == [{"resource_type": "artifactregistry.repository", "resource": "europe-west1/services",
                  "role": GAR_W, "member": member("payments-api-deployer")}], w


@case
def cross_service_isolation_each_deployer_only_its_own_service():
    st = load_state()
    # the other repo's deployer already sits on payments-api's runtime SA: it is not payments-api's line
    st["service_accounts"]["payments-api-run"]["iam"] = [
        {"role": SA_USER, "members": [member("ledger-worker-deployer"), "serviceAccount:" + ADMIN_EMAIL]}]
    acts = plan(load_register(), st)
    mine = [a for a in of(acts, "payments-api") if a["action"] == "add-resource-binding"]
    assert mine and all(a["details"]["member"] == member("payments-api-deployer") for a in mine), mine
    assert not any(a["details"]["resource"] == "ledger-worker" for a in mine), mine
    assert needs_deployed_by("payments-api-run", "payments-api-deployer") in shape(of(acts, "payments-api"))
    theirs = [a for a in of(acts, "ledger-worker") if a["action"] == "add-resource-binding"]
    assert theirs and all(a["details"]["member"] == member("ledger-worker-deployer") for a in theirs), theirs
    assert not any(a["details"]["resource"] == "payments-api" for a in theirs), theirs
    assert not any(email("payments-api-run") == a["details"]["resource"] for a in of(acts, "ledger-worker")), acts


@case
def already_bound_is_in_sync():
    acts = plan(load_register(), fully_bound_state())
    for name in ("payments-api", "ledger-worker"):
        assert shape(of(acts, name)) == [("in-sync", {})], (name, json.dumps(shape(of(acts, name))))


@case
def m3_unvalidated_values_never_reach_a_plan():
    cases = [("cloud_run", "--ingress=all"), ("cloud_run", "-x"), ("cloud_run", "Upper_Case"),
             ("region", "--region=us"), ("region", "europe_west1"),
             ("runtime_service_account", "--x-run"), ("image_repository", "--x/y")]
    for key, bad in cases:
        reg = load_register()
        repo(reg, "payments-api")["deploys"][0][key] = bad
        for mode in ("enforce", "report"):
            reg["defaults"]["mode"] = mode
            rc, out, err = run(reg, load_state())
            assert rc == 1 and out.strip() == "", (key, bad, mode, rc, out[:100])
            assert "error: " in err and ("does not match" in err or "is not valid" in err), (key, bad, err[:300])
    reg = load_register()
    reg["repos"][0]["name"] = "-evil"
    rc, out, err = run(reg, load_state())
    assert rc == 1 and out.strip() == "", (rc, out[:100])
    reg = load_register()
    reg["version"] = 2
    rc, out, err = run(reg, load_state())
    assert rc == 1 and out.strip() == "" and "error: register:" in err, (rc, err[:200])


@case
def r19_gke_entry_is_unsupported_in_both_modes_and_nothing_else():
    for mode in ("enforce", "report"):
        reg = load_register()
        reg["defaults"]["mode"] = mode
        got = shape(of(plan(reg, load_state()), "batch-runner"))
        assert len(got) == 1 and got[0][0] == "unsupported", (mode, got)
        d = got[0][1]
        assert d["key"] == "gke" and isinstance(d["reason"], str) and "GKE" in d["reason"], d
        assert set(d) == {"key", "reason"}, d
    blob = json.dumps(plan(load_register(), load_state()))
    for bad in ("apply-k8s-rbac", "container.developer", "clusterViewer", "legacy-grant"):
        assert bad not in blob, bad


@case
def r19_gke_needs_no_cluster_or_project_state():
    st = load_state()
    st.pop("gke_clusters", None)
    st.pop("project_roles", None)
    got = shape(of(plan(load_register(), st), "batch-runner"))
    assert got[0][0] == "unsupported", got


@case
def region_comes_from_the_register_for_existing_and_new_services():
    reg = load_register()
    repo(reg, "ledger-worker")["deploys"][0]["region"] = "us-central1"      # existing service
    repo(reg, "payments-api")["deploys"][0]["region"] = "asia-east1"        # missing service
    acts = plan(reg, load_state())
    got = {a["details"]["resource"]: a["details"].get("region") for a in acts
           if a["action"] == "add-resource-binding" and a["details"]["resource_type"] == "run.service"}
    assert got == {"ledger-worker": "us-central1", "payments-api": "asia-east1"}, got
    for a in acts:
        if a["action"] == "add-resource-binding" and a["details"]["resource_type"] != "run.service":
            assert "region" not in a["details"], a


@case
def report_mode_emits_only_drift_legacy_and_in_sync():
    reg = load_register()
    reg["defaults"]["mode"] = "report"
    acts = plan(reg, load_state())
    assert acts, "no actions"
    assert {a["action"] for a in acts} <= {"drift", "in-sync", "unsupported", "needs-jgd"}, {a["action"] for a in acts}
    pay = of(acts, "payments-api")
    exp = [("drift", dict(would=v, **d)) for v, d in
           [create("payments-api", "payments-api-run")] + run_bindings(
               "payments-api", "payments-api-run", "payments-api-deployer")] + [
        needs_deployed_by("payments-api-run", "payments-api-deployer")]
    assert shape(pay) == exp, json.dumps(shape(pay))


@case
def report_mode_default_when_no_mode_set():
    reg = load_register()
    reg["defaults"].pop("mode")
    acts = plan(reg, load_state())
    assert acts and {a["action"] for a in acts} <= {"drift", "in-sync", "unsupported", "needs-jgd"}


@case
def report_mode_in_sync_when_bound():
    reg = load_register()
    reg["defaults"]["mode"] = "report"
    acts = plan(reg, fully_bound_state())
    assert [shape(of(acts, n)) for n in ("payments-api", "ledger-worker")] == [[("in-sync", {})]] * 2


@case
def per_repo_mode_overrides_default():
    reg = load_register()
    repo(reg, "ledger-worker")["mode"] = "report"
    acts = plan(reg, load_state())
    assert {a["action"] for a in of(acts, "ledger-worker")} == {"drift", "needs-jgd"}
    assert "create-service" in {a["action"] for a in of(acts, "payments-api")}


@case
def deployer_name_over_30_chars_is_an_error_with_no_partial_plan():
    reg = load_register()
    d = repo(reg, "payments-api")["deploys"][0]
    d["cloud_run"] = "payments-processing-service"      # 27 + "-deployer" = 36
    rc, out, err = run(reg, load_state())
    assert rc == 1, "rc=%d" % rc
    assert out.strip() == "", "stdout must be empty on error, got %r" % out[:100]
    assert err.startswith("error: payments-api:"), err[:200]


@case
def deployer_name_of_exactly_30_chars_is_accepted():
    reg, st = load_register(), load_state()
    svc = "a" * 21                                       # 21 + 9 = 30
    st["service_accounts"][svc + "-run"] = {"iam": [{"role": SA_USER, "members": ["serviceAccount:" + ADMIN_EMAIL]}]}
    repo(reg, "payments-api")["deploys"][0]["cloud_run"] = svc
    repo(reg, "payments-api")["deploys"][0]["runtime_service_account"] = svc + "-run"
    repo(reg, "payments-api")["gcp"]["service_accounts"] = [svc + "-deployer"]
    acts = of(plan(reg, st), "payments-api")
    assert acts[0]["action"] == "create-service" and acts[0]["details"]["service"] == svc, acts[:2]
    assert member(svc + "-deployer") in json.dumps(acts)


@case
def repo_absent_from_register_gets_no_action():
    reg = load_register()
    reg["repos"] = [r for r in reg["repos"] if r["name"] != "ledger-worker"]
    st = load_state()                                    # ledger-worker still live in state
    acts = plan(reg, st)
    assert of(acts, "ledger-worker") == [] and "ledger-worker" not in json.dumps(acts), acts
    assert of(acts, "payments-api"), "listed repos still planned"


@case
def removed_deploy_entry_plans_nothing_for_it_and_removes_nothing():
    reg, st = load_register(), fully_bound_state()
    repo(reg, "payments-api")["deploys"] = []
    acts = of(plan(reg, st), "payments-api")
    assert {a["action"] for a in acts} <= {"in-sync", "skip"}, json.dumps(shape(acts))
    assert acts, "an examined repo must yield at least one entry"


@case
def unknown_keys_are_ignored():
    reg = load_register()
    repo(reg, "payments-api")["frobnicate"] = {"x": 1}
    repo(reg, "payments-api")["deploys"][0]["future_key"] = "y"
    reg["something_new"] = True
    base = plan(load_register(), load_state())
    assert base and plan(reg, load_state()) == base


@case
def never_list_no_delete_key_or_project_verbs_ever():
    st = fully_bound_state()
    for s in (load_state(), st):
        acts = plan(load_register(), s)
        assert acts, "empty plan"
        for a in acts:
            assert a["action"] in WRITE_VERBS | NON_WRITE, "verb outside the contract: %s" % a["action"]
            for bad in ("delete", "remove", "archive", "key-create", "public"):
                assert bad not in a["action"], a
            if a["action"] == "add-resource-binding":
                assert a["details"]["resource_type"] != "project", a
                assert "projects/" not in a["details"]["resource"], a


@case
def same_input_same_output():
    a = run(load_register(), load_state())
    b = run(load_register(), load_state())
    assert a == b and a[0] == 0 and json.loads(a[1]), a


@case
def every_repo_examined_yields_an_entry():
    acts = plan(load_register(), load_state())
    assert {a["repo"] for a in acts} == {"payments-api", "ledger-worker", "batch-runner"}


@case
def r21_runtime_sa_is_derived_when_the_key_is_absent():
    # runtime_service_account is optional: absent means `<d>-run`, and the plan is identical
    base = plan(load_register(), load_state())
    reg = load_register()
    for r in reg["repos"]:
        for d in r["deploys"]:
            d.pop("runtime_service_account", None)
    assert plan(reg, load_state()) == base


@case
def r21_runtime_sa_present_must_equal_the_derived_name():
    # M2: `api` can never point its service at another runtime identity, protected or not
    for rt in ("ledger-worker-run", "repo-admin", "github-releaser", "payments-api-deployer", "payments-api-runner"):
        for mode in ("enforce", "report"):
            reg = load_register()
            reg["defaults"]["mode"] = mode
            repo(reg, "payments-api")["deploys"][0]["runtime_service_account"] = rt
            rc, out, err = run(reg, load_state())
            assert rc == 1 and out.strip() == "", (rt, mode, rc, out[:100])
            assert err.startswith("error: payments-api:") and "payments-api-run" in err and rt in err, err[:300]
            assert "ledger-worker:" not in err, "no partial plan: %s" % err[:200]


@case
def r21_second_deployable_in_one_repo_gets_its_own_derived_runtime_sa():
    reg, st = load_register(), load_state()
    d = repo(reg, "payments-api")["deploys"]
    d.append({"cloud_run": "payments-batch", "region": "europe-west1"})
    repo(reg, "payments-api")["gcp"]["service_accounts"].append("payments-batch-deployer")
    st["service_accounts"]["payments-batch-run"] = {"iam": []}
    got = shape(of(plan(reg, st), "payments-api"))
    assert needs_deployed_by("payments-batch-run", "payments-batch-deployer") in got, got
    assert needs_deployed_by("payments-api-run", "payments-api-deployer") in got, got


@case
def r21_f7_refuses_a_deployable_under_two_repos():
    reg = load_register()
    repo(reg, "ledger-worker")["deploys"][0]["cloud_run"] = "payments-api"
    repo(reg, "ledger-worker")["deploys"][0]["runtime_service_account"] = "payments-api-run"
    rc, out, err = run(reg, load_state())
    assert rc == 1 and out.strip() == "", (rc, out[:100])
    assert "payments-api" in err and "ledger-worker" in err, err[:300]


@case
def removed_protected_flag_is_rejected_and_no_workflow_declares_the_input():
    # owner ruling 2026-10-20: the deprecated flag and workflow input are gone
    rc, out, err = run(load_register(), load_state(), extra=("--protected-service-accounts", ""))
    assert rc == 2 and out.strip() == "", (rc, out[:100])
    for wf in ("repos-wif-link", "repos-service-accounts", "repos-deploy-scope"):
        text = (ROOT / ".github" / "workflows" / (wf + ".yml")).read_text()
        assert "protected_service_accounts" not in text.lower().replace("-", "_"), wf
        assert "PROTECTED_SERVICE_ACCOUNTS" not in text, wf


@case
def repo_admin_sa_email_flag_is_required():
    rc, out, err = run(load_register(), load_state(), admin="")
    assert rc != 0 and out.strip() == "", (rc, out[:100])


# --------------------------------------------------------------- public: true (v5.1.0)
INVOKER = "roles/run.invoker"


def public_register(mode="enforce"):
    reg = load_register()
    reg["defaults"]["mode"] = mode
    repo(reg, "ledger-worker")["deploys"][0]["public"] = True
    return reg


def invoker_binding(svc="ledger-worker"):
    return binding("run.service", svc, INVOKER, "allUsers")


def remove_public_drift(svc="ledger-worker"):
    return ("drift", {"would": "remove-public-invoker", "resource_type": "run.service",
                      "resource": svc, "region": "europe-west1", "role": INVOKER,
                      "member": "allUsers",
                      "reason": "the service is public but its register entry has no `public: true`; "
                                "F7 never removes a grant: remove allUsers roles/run.invoker by hand "
                                "or add `public: true`"})


@case
def public_true_without_invoker_adds_one_allusers_invoker_binding():
    acts = of(plan(public_register(), fully_bound_state()), "ledger-worker")
    assert shape(acts) == [invoker_binding()], json.dumps(shape(acts))


@case
def public_true_with_invoker_held_is_in_sync():
    st = fully_bound_state()
    st["cloud_run_services"]["ledger-worker"]["iam"].append({"role": INVOKER, "members": ["allUsers"]})
    acts = of(plan(public_register(), st), "ledger-worker")
    assert shape(acts) == [("in-sync", {})], json.dumps(shape(acts))


@case
def public_true_on_a_new_service_binds_after_create():
    st = load_state()
    reg = load_register()
    reg["defaults"]["mode"] = "enforce"
    repo(reg, "payments-api")["deploys"][0]["public"] = True
    got = shape(of(plan(reg, st), "payments-api"))
    exp = [create("payments-api", "payments-api-run"),
           binding("run.service", "payments-api", RUN_DEV, member("payments-api-deployer")),
           invoker_binding("payments-api"),
           binding("artifactregistry.repository", "europe-west1/services", GAR_W,
                   member("payments-api-deployer")),
           needs_deployed_by("payments-api-run", "payments-api-deployer")]
    assert got == exp, json.dumps(got)


@case
def public_absent_never_plans_an_allusers_binding():
    for st in (load_state(), fully_bound_state()):
        for mode in ("enforce", "report"):
            reg = load_register()
            reg["defaults"]["mode"] = mode
            for a in plan(reg, st):
                assert "allUsers" not in json.dumps(a), a


@case
def public_true_is_gated_by_ready_like_every_binding():
    st = load_state()
    st["service_accounts"].pop("payments-api-run")
    for mode in ("enforce", "report"):
        reg = load_register()
        reg["defaults"]["mode"] = mode
        repo(reg, "payments-api")["deploys"][0]["public"] = True
        got = shape(of(plan(reg, st), "payments-api"))
        assert got == [needs_act_as("payments-api-run"),
                       needs_deployed_by("payments-api-run", "payments-api-deployer")], (mode, got)


@case
def public_true_in_report_mode_is_drift():
    acts = of(plan(public_register("report"), fully_bound_state()), "ledger-worker")
    v, d = invoker_binding()
    assert shape(acts) == [("drift", dict(would=v, **d))], json.dumps(shape(acts))


@case
def q1_public_service_without_public_true_is_drift_in_every_mode_never_a_write():
    # owner Q1 (2026-10-23): F7 never removes; it reports the service is public but the register
    # says private, and a person removes the grant
    st = fully_bound_state()
    st["cloud_run_services"]["ledger-worker"]["iam"].append({"role": INVOKER, "members": ["allUsers"]})
    for mode in ("enforce", "report"):
        reg = load_register()
        reg["defaults"]["mode"] = mode
        acts = of(plan(reg, st), "ledger-worker")
        assert shape(acts) == [remove_public_drift()], (mode, json.dumps(shape(acts)))
        assert not [a for a in acts if a["action"] in WRITE_VERBS], (mode, acts)


@case
def public_never_list_still_holds():
    st = fully_bound_state()
    st["cloud_run_services"]["payments-api"]["iam"].append({"role": INVOKER, "members": ["allUsers"]})
    for mode in ("enforce", "report"):
        for a in plan(public_register(mode), st):
            assert a["action"] in WRITE_VERBS | NON_WRITE, a
            for bad in ("delete", "remove", "archive", "key-create", "public"):
                assert bad not in a["action"], a
            if a["action"] == "add-resource-binding" and a["details"]["member"] == "allUsers":
                assert (a["details"]["resource_type"], a["details"]["role"]) == ("run.service", INVOKER), a


# --------------------------------------------------------------------------- cloud_run_job
JOB, STARTER, SHARED = "nightly-sweep", "nightly-sweep-invoker", "shared-releaser"
EXEC, EXEC_OVER = "roles/run.jobsExecutor", "roles/run.jobsExecutorWithOverrides"
MARK = "[project-owned] "


def job_register(mode="enforce", starter=True, overrides=True, job=True):
    """A register in the mode: one service, and one Job that runs as its account."""
    deploys = [{"cloud_run": "payments-api", "region": "europe-west1"}]
    if job:
        e = {"cloud_run_job": JOB, "region": "europe-west1", "runs_as": "payments-api"}
        if starter:
            e["starter"] = {"attached_by": [SHARED, "payments-api-run"]}
            if overrides:
                e["starter"]["overrides"] = True
        deploys.append(e)
    return {"version": 1, "org": "Example-Org", "defaults": {"mode": mode, "accounts": "project-owned"},
            "service_accounts": [{"name": "payments-api-run", "description": "runtime of payments-api"},
                                 {"name": "payments-api-deployer", "description": "deployer of payments-api"}],
            "repos": [{"name": "payments-api", "deploys": deploys}]}


def policy(role, *members):
    return {"role": role, "members": list(members)}


def account(*iam, marked=True):
    return {"exists": True, "description": (MARK if marked else "") + "an account", "iam": list(iam)}


def job_state(job_iam=(), starter_iam=(), runs_as="payments-api-run", job=True):
    """The service side is complete, so whatever is planned belongs to the Job."""
    st = {"project_id": "example-proj",
          "cloud_run_services": {"payments-api": {"iam": [policy(RUN_DEV, member("payments-api-deployer"))]}},
          "service_accounts": {
              "payments-api-run": account(policy(SA_USER, "serviceAccount:" + ADMIN_EMAIL,
                                                 member("payments-api-deployer"))),
              "payments-api-deployer": account(), SHARED: account(marked=False), STARTER: account(*starter_iam)}}
    if job:
        st["cloud_run_jobs"] = {JOB: {"service_account": email(runs_as), "iam": list(job_iam)}}
    return st


def act_as_line(name):
    return ("add-resource-binding", {"resource_type": "iam.serviceAccount", "resource": email(STARTER),
                                     "role": SA_USER, "member": member(name)})


def job_line(role=EXEC_OVER):
    return ("add-resource-binding", {"resource_type": "run.job", "resource": JOB, "region": "europe-west1",
                                     "role": role, "member": member(STARTER)})


def job_extra(role, mem):
    return ("unregistered-binding", {"resource_type": "run.job", "resource": JOB, "region": "europe-west1",
                                     "role": role, "member": mem})


ATTACHED = (act_as_line(SHARED), act_as_line("payments-api-run"))
STARTER_HELD = (policy(SA_USER, member(SHARED), member("payments-api-run")),)
JOB_HELD = (policy(EXEC_OVER, member(STARTER)),)
MISSING = ("job-missing", {"job": JOB, "region": "europe-west1",
                           "reason": "the Job does not exist yet: the project's own deploy creates it; run "
                                     "repos-deploy-scope again afterwards"})


def assert_job_plan(reg, st, *want):
    got = shape(plan(reg, st))
    assert got == list(want), "got %s" % json.dumps(got)


def assert_refused(reg, st, line):
    rc, out, err = run(reg, st)
    assert (rc, out, err.splitlines()) == (1, "", [line]), "rc=%d out=%r err=%r" % (rc, out[:200], err[:400])


@case
def job_both_lines_planned():
    assert_job_plan(job_register(), job_state(), *ATTACHED, job_line())


@case
def job_plain_start_role():
    assert_job_plan(job_register(overrides=False), job_state(), *ATTACHED, job_line(EXEC))


@case
def job_in_sync():
    assert_job_plan(job_register(), job_state(JOB_HELD, STARTER_HELD), ("in-sync", {}))


@case
def job_missing():
    assert_job_plan(job_register(), job_state(job=False), *ATTACHED, MISSING)


@case
def job_report_mode_is_drift():
    want = [("drift", dict(would=v, **d)) for v, d in ATTACHED + (job_line(),)]
    assert_job_plan(job_register("report"), job_state(), *want)
    assert_job_plan(job_register("report"), job_state(job=False), *want[:2], MISSING)


@case
def job_extra_line_on_job():
    other = member("ledger-api-run")
    assert_job_plan(job_register(), job_state([policy("roles/run.invoker", other)] + list(JOB_HELD)),
                    *ATTACHED, job_extra("roles/run.invoker", other))


@case
def job_extra_line_on_starter():
    who = "principalSet://iam.googleapis.com/projects/1/locations/global/workloadIdentityPools/p/*"
    held = STARTER_HELD + (policy("roles/iam.workloadIdentityUser", who),)
    assert_job_plan(job_register(), job_state(JOB_HELD, held),
                    ("unregistered-binding", {"resource_type": "iam.serviceAccount", "resource": email(STARTER),
                                              "role": "roles/iam.workloadIdentityUser", "member": who}))


@case
def job_other_executor_role_is_extra():
    assert_job_plan(job_register(overrides=False), job_state(JOB_HELD, STARTER_HELD),
                    job_line(EXEC), job_extra(EXEC_OVER, member(STARTER)))


@case
def job_second_account_with_the_same_role_is_extra():
    other = member("ledger-api-run")
    assert_job_plan(job_register(), job_state([policy(EXEC_OVER, member(STARTER), other)], STARTER_HELD),
                    job_extra(EXEC_OVER, other))


def starter_extra(role, mem):
    return ("unregistered-binding", {"resource_type": "iam.serviceAccount", "resource": email(STARTER),
                                     "role": role, "member": mem})


@case
def job_stranger_on_starter_is_extra():
    other = member("ledger-api-run")
    assert_job_plan(job_register(), job_state(JOB_HELD, STARTER_HELD + (policy(SA_USER, other),)),
                    starter_extra(SA_USER, other))


@case
def job_attached_account_with_another_role_is_extra():
    role = "roles/iam.serviceAccountTokenCreator"
    assert_job_plan(job_register(), job_state(JOB_HELD, STARTER_HELD + (policy(role, member(SHARED)),)),
                    starter_extra(role, member(SHARED)))


@case
def job_owned_state_reads_the_marker():
    # the CLI refuses an unmarked account before it gets here, so the second check is asked directly
    sys.path.insert(0, str(ROOT / "scripts"))
    import repos_deploy_plan
    st = job_state()
    st["service_accounts"][STARTER] = account(marked=False)
    own = repos_deploy_plan.owned_state(job_register(), st, ADMIN_EMAIL)
    assert own["act_as"][STARTER]["marked"] is False and own["act_as"]["payments-api-run"]["marked"] is True, own


@case
def job_without_starter_reports_every_line():
    assert_job_plan(job_register(starter=False), job_state(JOB_HELD), job_extra(EXEC_OVER, member(STARTER)))


@case
def job_runs_as_another_account_refused():
    for starter in (True, False):
        assert_refused(job_register(starter=starter), job_state(runs_as="ledger-api-run"),
                       "error: payments-api: Cloud Run job %s runs as %s, the register says payments-api-run: F7 "
                       "writes no line for a Job that runs as another account" % (JOB, email("ledger-api-run")))


@case
def job_starter_missing_refused():
    st = job_state()
    del st["service_accounts"][STARTER]
    assert_refused(job_register(), st, "error: payments-api: service account %s does not exist: run F6 "
                                       "(repos-service-accounts) first" % STARTER)


@case
def job_starter_unmarked_refused():
    st = job_state()
    st["service_accounts"][STARTER] = account(marked=False)
    assert_refused(job_register(), st, "error: payments-api: %s is not marked [project-owned]: F7 writes no policy "
                                       "for an account that F6 did not create" % STARTER)


@case
def job_attached_outside_account_missing_refused():
    st = job_state()
    del st["service_accounts"][SHARED]
    assert_refused(job_register(), st, "error: payments-api: %s does not exist in example-proj: the "
                                       "access-provisioning side declares it (starter.attached_by of %s)"
                                       % (SHARED, JOB))


@case
def job_owned_state():
    def owned(reg):
        rc, out, err = run(reg, job_state(), extra=["--owned"])
        assert rc == 0, err
        return json.loads(out)
    service = {"marked": True, "members": ["serviceAccount:" + ADMIN_EMAIL, member("payments-api-deployer")]}
    assert owned(job_register()) == {
        "act_as": {"payments-api-run": service,
                   STARTER: {"marked": True, "members": [member(SHARED), member("payments-api-run")]}},
        "invokers": {},
        "jobs": {JOB: {"role": EXEC_OVER, "member": member(STARTER), "region": "europe-west1"}}}
    assert owned(job_register(starter=False)) == {"act_as": {"payments-api-run": service}, "invokers": {}, "jobs": {}}
    assert owned(job_register(job=False)) == {"act_as": {"payments-api-run": service}, "invokers": {}}
    elsewhere = job_register()
    elsewhere["repos"][0]["deploys"][1]["region"] = "us-central1"
    assert owned(elsewhere)["jobs"][JOB]["region"] == "us-central1"


@case
def job_other_planners_ignore_the_entry():
    def register(job):
        r = job_register(job=job)
        r["repos"][0]["deploys"][0]["env_secret"] = True
        r["repos"][0]["environments"] = [{"name": "prod", "branches": ["main"]}]
        r["repos"][0]["gcp"] = {"service_accounts": ["payments-api-deployer"]}
        return r
    deployer = {"exists": True, "description": MARK + "deployer of payments-api", "iam": []}
    states = {
        "repos_wif_plan.py": ("wif-link", {"project_number": "1", "pool": "github",
                                           "service_accounts": {"payments-api-deployer": deployer}}),
        "repos_secrets_plan.py": ("secrets", {"project_id": "example-proj", "secrets": {},
                                              "service_accounts": {"payments-api-deployer": deployer,
                                                                   "payments-api-run": account()}}),
        "repos_env_plan.py": ("environments", {"repos": {"payments-api": {"exists": True, "environments": {}}}})}
    for script, (feature, st) in states.items():
        results = []
        with tempfile.TemporaryDirectory() as d:
            for job in (True, False):
                rp, sp = Path(d) / "repos.yaml", Path(d) / "state.json"
                rp.write_text(json.dumps(register(job)))
                sp.write_text(json.dumps(st))
                p = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--feature", feature,
                                    "--register", str(rp), "--state", str(sp)], capture_output=True, text=True)
                results.append((p.returncode, p.stdout))
        assert results[0] == results[1], "%s: %r" % (script, results)
        assert results[0][0] == 0 and json.loads(results[0][1]), "%s planned nothing: %r %s" % (script, results, p.stderr)


def main():
    failed = 0
    for fn in CASES:
        try:
            fn()
            print("ok   %s" % fn.__name__)
        except AssertionError as e:
            failed += 1
            print("FAIL %s: %s" % (fn.__name__, str(e)[:400]))
        except Exception as e:                           # planner missing, crash in test, ...
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(e).__name__, str(e)[:400]))
    print("%d cases run, %d failed" % (len(CASES), failed))
    return 1 if failed or not CASES else 0


if __name__ == "__main__":
    sys.exit(main())
