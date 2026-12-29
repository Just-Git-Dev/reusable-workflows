#!/usr/bin/env python3
"""Self-test for scripts/repos_derive.py (docs/repos-register.md section 13): the accounts the register
derives from `test_signin`, and the deployer pairs and the listed-Environment check of section 14. Usage:  python3 tests/run_repos_derive_tests.py
"""

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures-repos"
sys.path.insert(0, str(ROOT / "scripts"))

CASES = []


def case(fn):
    CASES.append(fn)
    return fn


def derive(reg):
    import repos_derive
    return repos_derive.derive(reg)


def valid():
    import yaml
    return yaml.safe_load((FIX / "testsignin-valid.yaml").read_text())


def description(d):
    return f"Test sign-in account of {d} (standard kind test_signin; derived by the register, do not edit)"


@case
def one_record_per_test_signin_in_register_order():
    assert derive(valid()) == [
        {"name": "api-tester", "service": "api", "declared_in": "api", "sign_in_repo": "project",
         "environment": "e2e", "retired": False, "mode": "enforce", "description": description("api")},
        {"name": "ledger-tester", "service": "ledger", "declared_in": "ledger", "sign_in_repo": "ledger",
         "environment": "stage.e2e_1-x", "retired": True, "mode": "report", "description": description("ledger")}]


@case
def mode_is_the_holding_repo_then_defaults_then_report():
    r = valid()
    del r["defaults"]["mode"]
    assert [t["mode"] for t in derive(r)] == ["report", "report"]
    r["repos"][0]["mode"] = "enforce"
    assert [t["mode"] for t in derive(r)] == ["enforce", "report"]
    # the sign-in repo gives no mode, even when it is in the register
    r = valid()
    r["repos"].append({"name": "project", "mode": "report"})
    assert derive(r)[0]["mode"] == "enforce"


@case
def nothing_without_the_mode_or_without_the_key():
    r = valid()
    del r["defaults"]["accounts"]
    assert derive(r) == []
    r = valid()
    for repo in r["repos"]:
        for dep in repo["deploys"]:
            dep.pop("test_signin", None)
    assert derive(r) == []


@case
def two_regions_with_one_key_give_exactly_one_record():
    r = valid()
    r["repos"][0]["deploys"].append({"cloud_run": "api", "region": "us-central1", "env_secret": True})
    assert [t["name"] for t in derive(r)] == ["api-tester", "ledger-tester"]


@case
def derive_does_not_change_the_register():
    r = valid()
    before = copy.deepcopy(r)
    derive(r)
    assert r == before


@case
def the_description_fits_the_marker():
    got = derive(valid())
    assert got
    for t in got:
        assert len(("[project-owned] " + t["description"]).encode()) <= 256


# ---------------------------------------------------------------- section 14: one sign-in Environment

CASE_TABLE = FIX.parent / "fixtures-main-only" / "cases.json"


def pairs_reg(environment=None):
    """Two services outside the mode; payments-api is linked, ledger-worker (two regions) is not."""
    r = {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce"},
         "repos": [
             {"name": "payments-api", "gcp": {"service_accounts": ["payments-api-deployer"]},
              "deploys": [{"cloud_run": "payments-api", "region": "europe-west1"}]},
             {"name": "ledger-worker", "mode": "report",
              "deploys": [{"cloud_run": "ledger-worker", "region": "europe-west1"},
                          {"gke": {"cluster": "a/b", "namespace": "ns", "workload": "w"}},
                          {"cloud_run": "ledger-worker", "region": "europe-west4"}]}]}
    if environment is not None:
        r["defaults"]["environment"] = environment
    return r


def env_reg(environments, **repo):
    return {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce"},
            "repos": [dict({"name": "payments-api", "environments": environments}, **repo)]}


def fact(register, org="Example-Org", repo="payments-api", env="stage"):
    import repos_derive
    return repos_derive.environment_fact(register, org, repo, env)


@case
def deployer_pairs_derived_outside_the_mode():
    import repos_derive
    r = pairs_reg("stage")
    before = copy.deepcopy(r)
    assert derive(r) == []
    assert repos_derive.derive_deployers(r) == [
        {"name": "payments-api-deployer", "service": "payments-api", "repo": "payments-api",
         "environment": "stage", "linked": True, "mode": "enforce"},
        {"name": "ledger-worker-deployer", "service": "ledger-worker", "repo": "ledger-worker",
         "environment": "stage", "linked": False, "mode": "report"}]
    assert r == before
    assert [p["environment"] for p in repos_derive.derive_deployers(pairs_reg())] == [None, None]
    del r["defaults"]["mode"]
    assert [p["mode"] for p in repos_derive.derive_deployers(r)] == ["report", "report"]
    r = pairs_reg()
    r["defaults"]["accounts"] = "project-owned"
    assert [p["name"] for p in repos_derive.derive_deployers(r)] == ["payments-api-deployer",
                                                                    "ledger-worker-deployer"]


@case
def key_on_one_entry_beats_the_default_for_the_whole_service():
    import repos_derive
    for default in ("stage", None):
        r = pairs_reg(default)
        r["repos"][1]["deploys"][2]["environment"] = "prod"      # the second region only
        got = [(p["service"], p["environment"]) for p in repos_derive.derive_deployers(r)]
        assert got == [("payments-api", default), ("ledger-worker", "prod")], got


@case
def environment_fact_states():
    main = {"name": "stage", "branches": ["main"]}
    assert fact(env_reg([main])) == "ok"
    assert fact(env_reg([{"name": "stage", "tags": ["v*"]}])) == "ok"
    assert fact(dict(env_reg([main]), org="Other-Org")) == "other-org"
    assert fact(dict(env_reg([main]), org="Other-Org"), repo="absent") == "other-org"
    assert fact(env_reg([main]), repo="absent") == "repo-absent"
    for envs in ([{"name": "prod", "branches": ["main"]}], [], None):
        assert fact(env_reg(envs, mode="report")) == "not-listed", envs
    assert fact(env_reg([{"name": "stage", "branches": []}], mode="report")) == "report"
    r = env_reg([main])
    del r["defaults"]["mode"]
    assert fact(r) == "report"
    r["repos"][0]["mode"] = "enforce"
    assert fact(r) == "ok"
    no_rule = (
        [{"name": "stage", "branches": []}],
        [{"name": "stage"}],
        ["stage"],
        [{"name": "stage", "branches": "main"}],
        [main, {"name": "prod"}],                                             # a broken entry beside it
        [main, "prod"],
        [dict(main, main_only="yes")],
        [dict(main, main_only=None)],
        [main, {"name": "prod", "branches": ["main"], "main_only": 1}],
        [main, {"name": "prod", "branches": ["main"], "tags": ["v*"], "main_only": True}],
        [{"name": "stage", "branches": ["*"]}, {"name": "prod"}],             # no-rule before match-all
    )
    for envs in no_rule:
        assert fact(env_reg(envs)) == "no-rule", envs
    for rule in ({"branches": ["*"]}, {"branches": ["main", "**/*"]}, {"tags": ["?"]}):
        assert fact(env_reg([dict(rule, name="stage")])) == "match-all", rule
    # another repo's mistake changes nothing
    r = env_reg([main])
    r["repos"].append({"name": "ledger-worker", "environments": [{"name": "stage"}]})
    assert fact(r) == "ok"


@case
def environment_fact_reports_a_tag_rule_on_a_main_only_entry():
    import repos_derive
    tagged = {"name": "stage", "branches": ["main"], "tags": ["v*"], "main_only": True}
    assert fact(env_reg([tagged])) == "tag-rule"
    assert fact(env_reg([tagged, {"name": "prod"}])) == "tag-rule"            # judged before no-rule
    assert fact(env_reg([tagged], mode="report")) == "report"
    assert fact(env_reg([{"name": "stage", "branches": ["main", "release/*"], "main_only": True}])) == "tag-rule"
    assert fact(env_reg([{"name": "stage", "branches": ["*"], "main_only": True}])) == "tag-rule"
    rule = [("v*", "tag"), ("trunk", "branch"), ("main", "branch"), ("trunk", "tag"), ("mai*", "branch")]
    repo = {"name": "payments-api", "default_branch": "trunk"}
    breaks = repos_derive.main_only_breaks
    assert breaks({}, repo, rule) == [("v*", "tag"), ("main", "branch"), ("trunk", "tag"), ("mai*", "branch")]
    assert breaks({"defaults": {"default_branch": "trunk"}}, {"name": "x"}, [("trunk", "branch")]) == []
    assert breaks({}, {"name": "x"}, [("main", "branch")]) == []
    assert breaks(None, {"name": "x"}, [("main", "branch")]) == []


@case
def main_only_case_table_fact_column():
    rows = json.loads(CASE_TABLE.read_text())["cases"]
    ids = [c["id"] for c in rows]
    assert len(ids) == len(set(ids)), ids
    assert set(ids) >= {
        "main-alone", "main-and-tag", "tag-alone", "second-branch", "default-not-main-alone",
        "default-not-main-beside-main", "tag-without-the-key", "key-false-with-tag", "key-with-empty-branches",
        "live-clean", "live-tag-under-clean-entry", "entry-tag-live-clean", "other-case-with-tag",
        "other-case-without-the-key"}, ids
    examined, wrong = 0, []
    for c in rows:
        assert set(c) - {"beside"} == {"id", "default_branch", "entry", "live", "expect"}, c["id"]
        assert set(c["expect"]) == {"f9", "f9_live", "fact", "v6", "tag_counted"}, c["id"]
        assert (c["expect"]["f9_live"] is None) == (c["live"] is None), c["id"]
        repo = {} if c["default_branch"] is None else {"default_branch": c["default_branch"]}
        got = fact(env_reg([c["entry"], *c.get("beside", [])], **repo), env=c["entry"]["name"])
        examined += 1
        if got != c["expect"]["fact"]:
            wrong.append((c["id"], got, c["expect"]["fact"]))
    print(f"main_only_case_table_fact_column: examined {examined} of {len(rows)} cases")
    assert examined == len(rows) and examined > 0
    assert not wrong, wrong


# ------------------------------------------------------------------ derived starters (cloud_run_job)

def starters(reg):
    import repos_derive
    return repos_derive.derive_starters(reg)


def job_register():
    """The valid register in the mode, with two Jobs on the first repo that has a cloud_run: one with a starter,
    one without."""
    r = valid()
    r["defaults"]["accounts"] = "project-owned"
    repo = next(x for x in r["repos"] if x["name"] == "api")
    repo["deploys"] += [
        {"cloud_run_job": "nightly-sweep", "region": "europe-west1", "runs_as": "api",
         "starter": {"overrides": True, "attached_by": ["shared-releaser", "api-run"]}},
        {"cloud_run_job": "month-close", "region": "europe-west1", "runs_as": "api"}]
    return r


@case
def starters_empty_outside_the_mode():
    r = job_register()
    del r["defaults"]["accounts"]
    assert starters(r) == []


@case
def starters_one_per_entry_with_starter():
    r = job_register()
    assert starters(r) == [
        {"name": "nightly-sweep-invoker", "job": "nightly-sweep", "region": "europe-west1", "runs_as": "api",
         "declared_in": "api", "overrides": True, "attached_by": ["shared-releaser", "api-run"], "mode": "enforce",
         "description": "Starter account of Cloud Run job nightly-sweep (standard kind starter; derived by the "
                        "register, do not edit)"}]
    del r["repos"][[x["name"] for x in r["repos"]].index("api")]["deploys"][-2]["starter"]["overrides"]
    assert starters(r)[0]["overrides"] is False


@case
def derive_unchanged_by_job_entries():
    with_jobs = job_register()
    without = copy.deepcopy(with_jobs)
    for x in without["repos"]:
        x["deploys"] = [d for d in x.get("deploys") or [] if "cloud_run_job" not in d]
    assert derive(with_jobs) == derive(without) and derive(without)


@case
def starter_description_is_the_fixtures():
    fixture = json.loads((FIX.parent / "fixtures-handover" / "handover-cases.json").read_text())
    want = next(c for c in fixture["cases"] if c["id"] == "derived-starter")
    r = job_register()
    repo = next(x for x in r["repos"] if x["name"] == "api")
    repo["deploys"][-2]["cloud_run_job"] = want["job"]
    got = starters(r)[0]
    assert (got["name"], got["description"]) == (want["name"], want["description"])


@case
def starter_takes_its_repos_mode():
    r = job_register()
    r["defaults"]["mode"] = "enforce"
    for repo in r["repos"]:
        repo["mode"] = "report"
    got = [s["mode"] for s in starters(r)]
    assert got and set(got) == {"report"}, got


def main():
    failed = []
    for fn in CASES:
        try:
            fn()
        except AssertionError as e:
            failed.append((fn.__name__, str(e)[:300]))
        except Exception as e:
            failed.append((fn.__name__, f"{type(e).__name__}: {str(e)[:300]}"))
    for name, why in failed:
        print(f"FAIL {name}: {why}")
    print(f"repos_derive: examined {len(CASES)} cases: {len(CASES) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed or not CASES else 0


if __name__ == "__main__":
    sys.exit(main())
