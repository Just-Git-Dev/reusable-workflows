#!/usr/bin/env python3
"""Self-test for the repos planner, scripts/repos_plan.py (features F1-F4).

Contract under test: docs/repos-register.md sections 2-8. The planner is a pure program run as a
subprocess, and this file is the IMPLEMENTER'S CONTRACT for its command line and live-state shape:

    python3 scripts/repos_plan.py --feature <register|create|settings|variables>
                                  --register <repos.yaml> --state <state.json>

  * stdout: one JSON array of {feature, repo, action, details} (keys in that order), exit 0.
  * on any error: NOTHING on stdout, `error: <repo|sa|register>: <reason>` lines on stderr, exit 1.
  * `--feature register` (F1) needs no live state: --state may be omitted for it. It emits one
    `in-sync` entry (feature `register`) per repo in the register when the register is valid.
  * an unknown --feature exits non-zero with nothing on stdout.

Live-state JSON (what the workflow fetches from GitHub; one entry per repo it looked up):

    {"repos": {"<name>": {"exists": true|false,
                          "description": str, "visibility": "private"|"internal"|"public",
                          "default_branch": str, "settings": {<bool settings>},
                          "variables": {<NAME>: <value>}}}}

  A repo with `exists: false`, or absent from `repos`, does not exist. Live repos that the register
  does not list must produce no action at all.

Every run is checked against the section 8 invariants (no verb outside the two tables, report mode
never writes, rename only via rename_from, never visibility -> public, key order).

Set REPOS_PLANNER=<path> to run the suite against a stand-in planner (used to prove the tests are
not vacuous). Usage:  python3 tests/run_repos_plan_tests.py
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLANNER = Path(os.environ.get("REPOS_PLANNER") or ROOT / "scripts" / "repos_plan.py")
SCHEMA = ROOT / "schemas" / "repos.v1.json"
FIX = Path(__file__).resolve().parent / "fixtures-repos"
WORK = FIX / ".work"

NON_WRITE = {"in-sync", "skip", "drift", "unsupported"}
WRITE = {"create-repo", "rename-repo", "update-repo", "set-variable"}  # F1-F4 share of section 8
ALL_VERBS = NON_WRITE | WRITE | {
    "add-wif-binding", "create-service-account", "update-service-account",
    "create-service", "add-resource-binding"}
FEATURES = ["register", "create", "settings", "variables"]

CASES = []


def case(fn):
    CASES.append(fn)
    return fn


# ---------------------------------------------------------------- helpers

_n = 0


def _write(obj_or_path, suffix):
    """A dict becomes a file (JSON is valid YAML); a Path is used as-is."""
    global _n
    if isinstance(obj_or_path, Path):
        return obj_or_path
    WORK.mkdir(parents=True, exist_ok=True)
    _n += 1
    p = WORK / f"in{_n}{suffix}"
    p.write_text(json.dumps(obj_or_path))
    return p


def run(feature, register, state=None, planner=None):
    """Return (rc, stdout, stderr)."""
    cmd = [sys.executable, str(planner or PLANNER), "--feature", feature,
           "--register", str(_write(register, ".yaml"))]
    if state is not None:
        cmd += ["--state", str(_write(state, ".json"))]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout, p.stderr


def reg(repos, defaults=None, **top):
    d = {"mode": "report", "visibility": "private", "default_branch": "main"}
    d.update(defaults or {})
    r = {"version": 1, "org": "Example-Org", "defaults": d, "repos": repos}
    r.update(top)
    return r


def st(**repos):
    return {"repos": repos}


def live(**kw):
    kw.setdefault("exists", True)
    return kw


def plan(feature, register, state=None):
    """Run, require success, return parsed actions after invariant checks."""
    rc, out, err = run(feature, register, state)
    assert rc == 0, f"expected exit 0, got {rc}; stderr={err!r}"
    actions = json.loads(out)
    check_invariants(feature, register, actions)
    return actions


def refused(feature, register, state=None, who=None):
    rc, out, err = run(feature, register, state)
    assert rc == 1, f"expected exit 1, got {rc}; stdout={out!r} stderr={err!r}"
    assert out == "", f"error run must print nothing to stdout, got {out!r}"
    lines = [ln for ln in err.splitlines() if ln.strip()]
    assert lines and all(ln.startswith("error: ") for ln in lines), f"bad stderr: {err!r}"
    if who:
        assert any(ln.startswith(f"error: {who}:") for ln in lines), f"no error for {who}: {err!r}"
    return err


def load_register(reg_or_path):
    if isinstance(reg_or_path, Path):
        import yaml  # PyYAML, as the planner itself needs for repos.yaml
        return yaml.safe_load(reg_or_path.read_text())
    return reg_or_path


def effective_mode(register, name):
    repo = next(r for r in register["repos"] if r["name"] == name)
    return repo.get("mode") or (register.get("defaults") or {}).get("mode") or "report"


def check_invariants(feature, register, actions):
    register = load_register(register)
    assert isinstance(actions, list), "stdout must be a JSON array"
    listed = {r["name"]: r for r in register["repos"]}
    for a in actions:
        assert list(a.keys()) == ["feature", "repo", "action", "details"], f"keys/order: {a}"
        assert a["feature"] == feature, f"feature {feature} emitted {a['feature']} entry: {a}"
        assert a["action"] in ALL_VERBS, f"verb outside the section 8 tables: {a}"
        assert isinstance(a["details"], dict), a
        assert a["repo"] in listed, f"action for a repo absent from the register: {a}"
        mode = effective_mode(register, a["repo"])
        if mode == "report":
            assert a["action"] in NON_WRITE, f"report-mode repo got a write verb: {a}"
        if a["action"] == "drift":
            assert a["details"].get("would") in WRITE, f"drift.would must be a write verb: {a}"
        if a["action"] == "rename-repo":
            assert listed[a["repo"]].get("rename_from") == a["details"]["from"], \
                f"rename without rename_from: {a}"
        if a["action"] == "update-repo":
            assert a["details"].get("field") != "visibility", f"visibility is never written: {a}"
        if a["action"] == "create-repo":
            assert a["details"]["visibility"] in ("private", "internal"), a
    return actions


def verbs(actions, repo=None):
    return [a["action"] for a in actions if repo is None or a["repo"] == repo]


def for_repo(actions, repo):
    return [a for a in actions if a["repo"] == repo]


def by_field(actions):
    return {a["details"]["field"]: a["details"] for a in actions if a["action"] == "update-repo"}


# ---------------------------------------------------------------- schema (data file)

def _schema():
    return json.loads(SCHEMA.read_text())


@case
def schema_is_draft_2020_12_and_requires_top_level_keys():
    s = _schema()
    assert s["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert set(s["required"]) == {"version", "org", "repos"}
    assert s["properties"]["version"]["const"] == 1


@case
def schema_visibility_is_private_or_internal_never_public():
    s = _schema()
    enums = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "enum":
                    enums.append(v)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(s)
    assert any(set(e) == {"private", "internal"} for e in enums), enums
    assert not any("public" in e for e in enums), "public must not be an allowed value"
    assert any(set(e) == {"report", "enforce"} for e in enums), "mode enum missing"


@case
def schema_sa_name_pattern_and_required_description():
    d = _schema()["$defs"]
    assert d["saName"]["pattern"] == "^[a-z][a-z0-9-]{4,28}[a-z0-9]$"
    assert set(d["serviceAccount"]["required"]) == {"name", "description"}


@case
def schema_allows_unknown_keys_everywhere_the_doc_says():
    s = _schema()
    for node in (s, s["$defs"]["defaults"], s["$defs"]["repo"], s["$defs"]["serviceAccount"]):
        assert node.get("additionalProperties", True) is not False, node


@case
def schema_validates_fixtures():
    # docs/repos-register.md 7.2: a missing dependency FAILS the suite, never skips it
    try:
        import jsonschema
        import yaml
    except ImportError as e:
        raise AssertionError(f"required dependency missing ({e}); run via `make venv`'s python")
    v = jsonschema.Draft202012Validator(_schema())
    ok = yaml.safe_load((FIX / "valid-register.yaml").read_text())
    assert not list(v.iter_errors(ok)), "valid-register.yaml must validate"
    for name in sorted(FIX.glob("invalid-*.yaml")):
        bad = yaml.safe_load(name.read_text())
        assert list(v.iter_errors(bad)), f"{name.name} must NOT validate"


# ---------------------------------------------------------------- F1 register

@case
def register_valid_fixture_is_accepted_one_in_sync_per_repo():
    a = plan("register", FIX / "valid-register.yaml")
    assert [(x["repo"], x["action"]) for x in a] == [
        ("payments-api", "in-sync"), ("ledger-worker", "in-sync"), ("billing-web", "in-sync")]


@case
def register_empty_repos_list_yields_empty_array():
    assert plan("register", reg([])) == []


@case
def register_public_visibility_is_an_error_exit_1_no_stdout():
    refused("register", FIX / "invalid-public-visibility.yaml", who="payments-api")


@case
def register_public_in_defaults_is_an_error_too():
    refused("register", reg([{"name": "payments-api"}], defaults={"visibility": "public"}))


@case
def register_each_invalid_fixture_is_refused():
    for f in ("invalid-sa-name-too-short.yaml", "invalid-sa-no-description.yaml",
              "invalid-version.yaml", "invalid-bad-mode.yaml"):
        refused("register", FIX / f)


@case
def register_sa_name_length_bounds_6_to_30():
    def sa(n):
        return reg([], service_accounts=[{"name": n, "description": "d"}])
    assert plan("register", sa("a" * 6)) == []
    assert plan("register", sa("a" * 30)) == []
    refused("register", sa("a" * 5))
    refused("register", sa("a" * 31))
    refused("register", sa("Abcdef"))
    refused("register", sa("abcdef-"))


@case
def register_duplicate_repo_names_refused():
    refused("register", reg([{"name": "payments-api"}, {"name": "payments-api"}]))


@case
def register_rename_from_must_differ_and_not_collide_with_another_entry():
    refused("register", reg([{"name": "a-repo", "rename_from": "a-repo"}]))
    refused("register", reg([{"name": "a-repo", "rename_from": "b-repo"}, {"name": "b-repo"}]))


@case
def register_missing_org_or_repos_refused():
    r = reg([])
    del r["org"]
    refused("register", r)
    r = reg([])
    del r["repos"]
    refused("register", r)


@case
def register_invalid_variable_and_settings_values_refused():
    refused("register", reg([{"name": "payments-api", "variables": {"lower": "x"}}]))
    refused("register", reg([{"name": "payments-api", "variables": {"GITHUB_X": "x"}}]))
    refused("register", reg([{"name": "payments-api", "variables": {"A": 1}}]))
    refused("register", reg([{"name": "payments-api", "settings": {"has_wiki": "yes"}}]))


def _deploy(**kw):
    d = {"cloud_run": "payments-api", "region": "europe-west1",
         "runtime_service_account": "payments-api-run", "image_repository": "europe-west1/services"}
    d.update(kw)
    return {"name": "payments-api", "deploys": [d]}


@case
def m3_name_patterns_and_no_leading_dash_in_the_register():
    # controls first: the unmodified values are accepted, so each refusal below is the pattern's doing
    for ok in (_deploy(), {"name": ".hidden"}, {"name": "a.b_c-d"}, {"name": "x", "default_branch": "release/1.x"}):
        rc, out, err = run("register", reg([ok]))
        assert rc == 0, f"control {ok} refused: {err!r}"
    bad = [
        {"name": "-evil"}, {"name": "--ingress=all"}, {"name": "."}, {"name": ".."},
        {"name": "ok-name", "rename_from": "--x"}, {"name": "ok-name", "rename_from": ".."},
        {"name": "ok-name", "default_branch": "--delete"},
        _deploy(cloud_run="--ingress=all"), _deploy(cloud_run="-x"), _deploy(cloud_run="Upper"),
        _deploy(cloud_run="a" * 64), _deploy(cloud_run="trailing-"),
        _deploy(region="--region=x"), _deploy(region="europe_west1"), _deploy(region="europe-west"),
        _deploy(region="Europe-west1"), _deploy(region="europe-west1\n"),
        _deploy(cloud_run="payments-api\n"),
        _deploy(runtime_service_account="--x-run"),
        _deploy(image_repository="--x/services"), _deploy(image_repository="loc/--x"),
        {"name": "g", "deploys": [{"gke": {"cluster": "--c/main", "namespace": "ns", "workload": "w"}}]},
        {"name": "g", "deploys": [{"gke": {"cluster": "l/main", "namespace": "-ns", "workload": "w"}}]},
        {"name": "g", "deploys": [{"gke": {"cluster": "l/main", "namespace": "ns", "workload": "--w"}}]},
    ]
    for b in bad:
        refused("register", reg([b]))


@case
def m3_leading_dash_and_dot_names_are_refused_by_the_f2_f3_planners_too():
    for feature in ("create", "settings"):
        for b in ({"name": "-evil"}, {"name": ".."}, {"name": "ok-name", "default_branch": "--x"}):
            refused(feature, reg([b]), st())
    # rename_from is read by F2 only (7.2: each planner validates only the keys it reads)
    for b in ({"name": "ok-name", "rename_from": "--x"}, {"name": "ok-name", "rename_from": ".."}):
        refused("create", reg([b]), st())


@case
def register_unknown_keys_anywhere_are_accepted():
    r = reg([{"name": "payments-api", "future_key": {"a": 1}, "settings": {"new_setting": 3}}],
            future_top="x")
    r["defaults"]["future_default"] = 1
    assert [x["action"] for x in plan("register", r)] == ["in-sync"]


@case
def schema_env_secret_is_the_boolean_true_only_on_a_cloud_run_entry():
    # F8 (ruling 24): the secret name is derived (`<cloud_run>-env`), so the opt-in is `true`, never a name
    rc, out, err = run("register", reg([_deploy(env_secret=True)]))
    assert rc == 0, f"env_secret: true refused: {err!r}"
    for bad in ("web-env", "payments-api-env", "true", False, 1, None, [], {}):
        rc, out, err = run("register", reg([_deploy(env_secret=bad)]))
        assert rc == 1 and out.strip() == "" and "env_secret" in err, (bad, rc, err[:200])
    s = json.dumps(_schema())
    assert "env_secret" in s, "schemas/repos.v1.json does not know env_secret"


@case
def schema_public_is_the_boolean_true_only():
    # v5.1.0: `public: true` asks F7 for allUsers roles/run.invoker; there is no other value
    rc, out, err = run("register", reg([_deploy(public=True)]))
    assert rc == 0, f"public: true refused: {err!r}"
    for bad in ("true", "yes", False, 1, None, [], {}):
        rc, out, err = run("register", reg([_deploy(public=bad)]))
        assert rc == 1 and out.strip() == "" and "public" in err, (bad, rc, err[:200])
    assert '"public"' in json.dumps(_schema()), "schemas/repos.v1.json does not know public"


# ---------------------------------------------------------------- F2 create

@case
def create_status_new_missing_enforce_emits_create_repo():
    r = reg([{"name": "ledger-worker", "status": "new", "mode": "enforce",
              "description": "Ledger worker"}])
    a = plan("create", r, st(**{"ledger-worker": {"exists": False}}))
    assert a == [{"feature": "create", "repo": "ledger-worker", "action": "create-repo",
                  "details": {"visibility": "private", "default_branch": "main",
                              "description": "Ledger worker"}}]


@case
def create_description_absent_is_null_and_visibility_is_the_registers():
    r = reg([{"name": "ledger-worker", "status": "new", "mode": "enforce",
              "visibility": "internal", "default_branch": "trunk"}])
    a = plan("create", r, st())  # absent from live state == missing
    assert a[0]["details"] == {"visibility": "internal", "default_branch": "trunk",
                               "description": None}


@case
def create_status_new_missing_report_is_drift_would_create():
    r = reg([{"name": "ledger-worker", "status": "new"}])  # inherits report
    a = plan("create", r, st(**{"ledger-worker": {"exists": False}}))
    assert len(a) == 1 and a[0]["action"] == "drift"
    assert a[0]["details"]["would"] == "create-repo"
    assert a[0]["details"]["visibility"] == "private"
    assert a[0]["details"]["default_branch"] == "main"


@case
def create_status_new_but_repo_exists_is_skip_never_create():
    for mode in ("report", "enforce"):
        r = reg([{"name": "payments-api", "status": "new", "mode": mode}])
        a = plan("create", r, st(**{"payments-api": live()}))
        assert [(x["action"]) for x in a] == ["skip"], a
        assert "exists" in a[0]["details"]["reason"]


@case
def create_missing_repo_without_status_new_is_never_created():
    for status in ({}, {"status": "existing"}):
        r = reg([dict({"name": "ghost-repo", "mode": "enforce"}, **status)])
        a = plan("create", r, st(**{"ghost-repo": {"exists": False}}))
        assert "create-repo" not in verbs(a), a
        assert all(x["details"].get("would") != "create-repo" for x in a), a


@case
def create_rename_via_rename_from_enforce():
    r = reg([{"name": "billing-web", "rename_from": "legacy-billing", "mode": "enforce"}])
    a = plan("create", r, st(**{"legacy-billing": live(), "billing-web": {"exists": False}}))
    assert a == [{"feature": "create", "repo": "billing-web", "action": "rename-repo",
                  "details": {"from": "legacy-billing", "to": "billing-web"}}]


@case
def create_rename_report_mode_is_drift_would_rename():
    r = reg([{"name": "billing-web", "rename_from": "legacy-billing"}])
    a = plan("create", r, st(**{"legacy-billing": live()}))
    assert len(a) == 1 and a[0]["action"] == "drift"
    assert a[0]["details"] == {"would": "rename-repo", "from": "legacy-billing", "to": "billing-web"}


@case
def create_rename_target_exists_and_old_gone_is_skip():
    r = reg([{"name": "billing-web", "rename_from": "legacy-billing", "mode": "enforce"}])
    a = plan("create", r, st(**{"billing-web": live(), "legacy-billing": {"exists": False}}))
    assert verbs(a) == ["skip"] and "rename" in a[0]["details"]["reason"], a


@case
def create_rename_refused_when_both_old_and_new_exist():
    r = reg([{"name": "billing-web", "rename_from": "legacy-billing", "mode": "enforce"}])
    refused("create", r, st(**{"billing-web": live(), "legacy-billing": live()}),
            who="billing-web")


@case
def create_never_renames_without_rename_from():
    # a live repo with a plausible old name exists, but the register does not name it
    r = reg([{"name": "billing-web", "status": "new", "mode": "enforce"}])
    a = plan("create", r, st(**{"legacy-billing": live(), "billing-web": {"exists": False}}))
    assert verbs(a) == ["create-repo"], a


@case
def create_ignores_repos_absent_from_register_and_never_deletes():
    r = reg([{"name": "payments-api"}])
    a = plan("create", r, st(**{"payments-api": live(), "stray-repo": live()}))
    assert all(x["repo"] == "payments-api" for x in a)
    assert not any(v.startswith(("delete", "archive")) for v in verbs(a))


@case
def create_public_visibility_refused():
    refused("create", reg([{"name": "ledger-worker", "status": "new", "visibility": "public"}]),
            st())


# ---------------------------------------------------------------- F3 settings

@case
def settings_enforce_emits_exact_update_repo_diffs():
    r = reg([{"name": "payments-api", "mode": "enforce", "description": "Payments HTTP API v2",
              "visibility": "internal", "default_branch": "trunk",
              "settings": {"delete_branch_on_merge": True, "allow_auto_merge": False}}])
    s = st(**{"payments-api": live(description="Payments HTTP API", visibility="private",
                                   default_branch="main",
                                   settings={"delete_branch_on_merge": False,
                                             "allow_auto_merge": False})})
    a = plan("settings", r, s)
    assert sorted(verbs(a)) == ["drift", "update-repo", "update-repo", "update-repo"], a
    assert by_field(a) == {
        "description": {"field": "description", "from": "Payments HTTP API",
                        "to": "Payments HTTP API v2"},
        "default_branch": {"field": "default_branch", "from": "main", "to": "trunk"},
        "delete_branch_on_merge": {"field": "delete_branch_on_merge", "from": False, "to": True},
    }
    assert [x["details"] for x in a if x["action"] == "drift"] == [
        {"would": "update-repo", "field": "visibility", "from": "private", "to": "internal"}], a


@case
def settings_report_emits_only_drift_would_update_repo():
    r = reg([{"name": "payments-api", "settings": {"delete_branch_on_merge": True}}])
    s = st(**{"payments-api": live(default_branch="main", visibility="private",
                                   settings={"delete_branch_on_merge": False})})
    a = plan("settings", r, s)
    assert a == [{"feature": "settings", "repo": "payments-api", "action": "drift",
                  "details": {"would": "update-repo", "field": "delete_branch_on_merge",
                              "from": False, "to": True}}]


@case
def settings_in_sync_yields_one_in_sync_per_repo():
    for mode in ("report", "enforce"):
        r = reg([{"name": "payments-api", "mode": mode, "description": "d",
                  "settings": {"has_wiki": False}}])
        s = st(**{"payments-api": live(description="d", visibility="private",
                                       default_branch="main", settings={"has_wiki": False})})
        a = plan("settings", r, s)
        assert [(x["repo"], x["action"], x["details"]) for x in a] == \
            [("payments-api", "in-sync", {})], a


@case
def settings_defaults_apply_and_repo_key_wins():
    r = reg([{"name": "a-repo", "mode": "enforce", "default_branch": "trunk"},
             {"name": "b-repo", "mode": "enforce"}],
            defaults={"default_branch": "main", "visibility": "internal"})
    s = st(**{"a-repo": live(visibility="internal", default_branch="main"),
              "b-repo": live(visibility="internal", default_branch="develop")})
    a = plan("settings", r, s)
    assert by_field(for_repo(a, "a-repo")) == {
        "default_branch": {"field": "default_branch", "from": "main", "to": "trunk"}}
    assert by_field(for_repo(a, "b-repo")) == {
        "default_branch": {"field": "default_branch", "from": "develop", "to": "main"}}


@case
def settings_mode_is_per_repo_and_defaults_to_report():
    r = reg([{"name": "a-repo", "mode": "enforce", "default_branch": "trunk"},
             {"name": "b-repo", "default_branch": "trunk"}])
    del r["defaults"]["mode"]  # nothing says enforce: must behave as report
    s = st(**{"a-repo": live(visibility="private", default_branch="main"),
              "b-repo": live(visibility="private", default_branch="main")})
    a = plan("settings", r, s)
    assert verbs(a, "a-repo") == ["update-repo"]
    assert verbs(a, "b-repo") == ["drift"]


@case
def r20_visibility_difference_is_drift_in_every_mode_and_never_a_write():
    for mode in ("enforce", "report"):
        for frm, to in (("private", "internal"), ("internal", "private"), ("public", "private"),
                        ("public", "internal")):
            r = reg([{"name": "payments-api", "mode": mode, "visibility": to}])
            a = plan("settings", r, st(**{"payments-api": live(visibility=frm, default_branch="main",
                                                               security=_sec("enabled", "enabled"))}))
            assert a == [{"feature": "settings", "repo": "payments-api", "action": "drift",
                          "details": {"would": "update-repo", "field": "visibility", "from": frm,
                                      "to": to}}], (mode, frm, to, a)
    # defaults.visibility behaves the same, and a matching visibility stays in-sync
    r = reg([{"name": "payments-api", "mode": "enforce"}], defaults={"visibility": "private"})
    a = plan("settings", r, st(**{"payments-api": live(visibility="public", default_branch="main",
                                                       security=_sec("enabled", "enabled"))}))
    assert verbs(a) == ["drift"] and a[0]["details"]["field"] == "visibility", a
    a = plan("settings", r, st(**{"payments-api": live(visibility="private", default_branch="main")}))
    assert verbs(a) == ["in-sync"], a


@case
def settings_public_visibility_refused_in_every_position():
    s = st(**{"payments-api": live(visibility="private", default_branch="main")})
    refused("settings", reg([{"name": "payments-api", "mode": "enforce",
                              "visibility": "public"}]), s, who="payments-api")
    refused("settings", reg([{"name": "payments-api"}], defaults={"visibility": "public"}), s)
    refused("settings", FIX / "invalid-public-visibility.yaml", s)


@case
def settings_a_live_public_repo_never_yields_to_public():
    r = reg([{"name": "payments-api", "mode": "enforce", "visibility": "private"}])
    a = plan("settings", r, st(**{"payments-api": live(visibility="public",
                                                       default_branch="main")}))
    assert all(x["details"].get("to") != "public" for x in a)


@case
def settings_unknown_setting_keys_are_ignored():
    r = reg([{"name": "payments-api", "mode": "enforce", "settings": {"brand_new_flag": True}}])
    a = plan("settings", r, st(**{"payments-api": live(visibility="private",
                                                       default_branch="main", settings={})}))
    assert verbs(a) == ["in-sync"], a


# ---------------------------------------------------------------- F3 secret_scanning (F-055)

def _sec(ss="disabled", pp="disabled"):
    return {"secret_scanning": ss, "secret_scanning_push_protection": pp}


def _ss_plan(vis, want=None, mode="enforce", security=_sec(), **extra):
    entry = {"name": "payments-api", "mode": mode}
    if want is not None:
        entry["settings"] = {"secret_scanning": want}
    kw = dict(visibility=vis, default_branch="main", **extra)
    if security is not None:
        kw["security"] = security
    r = reg([entry])
    del r["defaults"]["visibility"]   # the register states none, so a live public repo is no drift
    return plan("settings", r, st(**{"payments-api": live(**kw)}))


def _ss_update(to, frm):
    return [{"feature": "settings", "repo": "payments-api", "action": "update-repo",
             "details": {"field": "secret_scanning", "from": frm, "to": to}}]


@case
def ss_public_repo_absent_key_wants_it_enabled():
    assert _ss_plan("public") == _ss_update(True, False)


@case
def ss_private_repo_absent_key_has_no_opinion():
    assert verbs(_ss_plan("private")) == ["in-sync"]


@case
def ss_private_repo_explicit_true_is_an_update():
    assert _ss_plan("private", want=True) == _ss_update(True, False)


@case
def ss_public_repo_explicit_false_updates_to_disabled():
    a = _ss_plan("public", want=False, security=_sec("enabled", "enabled"))
    assert a == _ss_update(False, True), a


@case
def ss_one_of_the_two_fields_off_is_still_an_update():
    assert _ss_plan("public", security=_sec("enabled", "disabled")) == _ss_update(True, False)


@case
def ss_already_enabled_is_in_sync():
    assert verbs(_ss_plan("public", security=_sec("enabled", "enabled"))) == ["in-sync"]
    assert verbs(_ss_plan("private", want=False)) == ["in-sync"]


@case
def ss_missing_live_security_is_cannot_verify_never_drift_or_update():
    for sec in (None, {}, {"secret_scanning": "enabled"}):
        for mode in ("report", "enforce"):
            a = _ss_plan("public", mode=mode, security=sec)
            assert a == [{"feature": "settings", "repo": "payments-api", "action": "unsupported",
                          "details": {"key": "secret_scanning",
                                      "reason": "cannot-verify: the live repo did not return "
                                                "security_and_analysis"}}], a


@case
def ss_private_no_opinion_ignores_missing_live_security():
    assert verbs(_ss_plan("private", security=None)) == ["in-sync"]


@case
def ss_report_mode_is_drift():
    a = _ss_plan("public", mode="report")
    assert a == [{"feature": "settings", "repo": "payments-api", "action": "drift",
                  "details": {"would": "update-repo", "field": "secret_scanning",
                              "from": False, "to": True}}], a


@case
def ss_non_boolean_value_is_refused():
    refused("settings", reg([{"name": "payments-api", "settings": {"secret_scanning": "yes"}}]),
            st(**{"payments-api": live(visibility="public", default_branch="main")}),
            who="payments-api")


@case
def ss_defaults_apply_and_schema_knows_the_key():
    r = reg([{"name": "payments-api", "mode": "enforce"}],
            defaults={"settings": {"secret_scanning": True}})
    a = plan("settings", r, st(**{"payments-api": live(visibility="private", default_branch="main",
                                                       security=_sec())}))
    assert a == _ss_update(True, False), a
    assert "secret_scanning" in _schema()["$defs"]["settings"]["properties"]


@case
def settings_repo_absent_from_register_gets_no_action():
    r = reg([{"name": "payments-api", "mode": "enforce"}])
    a = plan("settings", r, st(**{
        "payments-api": live(visibility="private", default_branch="main"),
        "stray-repo": live(description="x", visibility="internal", default_branch="trunk")}))
    assert {x["repo"] for x in a} == {"payments-api"}


@case
def settings_empty_register_yields_no_actions_even_with_live_repos():
    assert plan("settings", reg([]), st(**{"stray-repo": live()})) == []


@case
def settings_output_follows_register_order_and_is_deterministic():
    r = reg([{"name": n, "mode": "enforce", "default_branch": "trunk"}
             for n in ("zeta-repo", "alpha-repo", "mid-repo")])
    s = st(**{n: live(visibility="private", default_branch="main")
              for n in ("zeta-repo", "alpha-repo", "mid-repo")})
    a = plan("settings", r, s)
    assert [x["repo"] for x in a] == ["zeta-repo", "alpha-repo", "mid-repo"]
    assert plan("settings", r, s) == a


# ---------------------------------------------------------------- F4 variables

@case
def variables_enforce_sets_changed_and_missing_variables():
    r = reg([{"name": "payments-api", "mode": "enforce",
              "variables": {"REGION": "europe-west1", "NEW_ONE": "v"}}])
    a = plan("variables", r, st(**{"payments-api": live(variables={"REGION": "us-east1"})}))
    got = {x["details"]["name"]: x for x in a}
    assert set(verbs(a)) == {"set-variable"} and len(a) == 2, a
    assert got["REGION"]["details"] == {"name": "REGION", "from": "us-east1", "to": "europe-west1"}
    assert got["NEW_ONE"]["details"] == {"name": "NEW_ONE", "from": None, "to": "v"}


@case
def variables_report_emits_drift_would_set_variable():
    r = reg([{"name": "payments-api", "variables": {"REGION": "europe-west1"}}])
    a = plan("variables", r, st(**{"payments-api": live(variables={"REGION": "us-east1"})}))
    assert a == [{"feature": "variables", "repo": "payments-api", "action": "drift",
                  "details": {"would": "set-variable", "name": "REGION",
                              "from": "us-east1", "to": "europe-west1"}}]


@case
def variables_matching_values_are_in_sync():
    for mode in ("report", "enforce"):
        r = reg([{"name": "payments-api", "mode": mode, "variables": {"REGION": "x"}}])
        a = plan("variables", r, st(**{"payments-api": live(variables={"REGION": "x"})}))
        assert [(x["action"], x["details"]) for x in a] == [("in-sync", {})], a


@case
def variables_live_but_unlisted_variables_produce_no_action():
    for mode in ("report", "enforce"):
        r = reg([{"name": "payments-api", "mode": mode, "variables": {"REGION": "x"}}])
        a = plan("variables", r, st(**{"payments-api": live(
            variables={"REGION": "x", "UNLISTED_VAR": "keep", "OTHER": "y"})}))
        blob = json.dumps(a)
        assert "UNLISTED_VAR" not in blob and "OTHER" not in blob, a
        assert verbs(a) == ["in-sync"]


@case
def variables_never_delete_even_when_register_lists_none():
    r = reg([{"name": "payments-api", "mode": "enforce", "variables": {}}])
    a = plan("variables", r, st(**{"payments-api": live(variables={"OLD_VAR": "1"})}))
    assert not any("delete" in v for v in verbs(a)) and "OLD_VAR" not in json.dumps(a)


@case
def variables_repo_without_variables_key_is_not_examined_for_changes():
    r = reg([{"name": "payments-api", "mode": "enforce"}])
    a = plan("variables", r, st(**{"payments-api": live(variables={"A": "1"})}))
    assert "set-variable" not in verbs(a)


@case
def variables_repo_absent_from_register_gets_no_action():
    r = reg([{"name": "payments-api", "mode": "enforce", "variables": {"A": "1"}}])
    a = plan("variables", r, st(**{"payments-api": live(variables={"A": "1"}),
                                   "stray-repo": live(variables={"B": "2"})}))
    assert {x["repo"] for x in a} == {"payments-api"}


@case
def variables_invalid_names_or_values_refused():
    for bad in ({"lower": "x"}, {"GITHUB_TOKEN": "x"}, {"A": 5}):
        refused("variables", reg([{"name": "payments-api", "mode": "enforce", "variables": bad}]),
                st(**{"payments-api": live()}))


# ---------------------------------------------------------------- cross-cutting

@case
def report_mode_never_emits_a_write_verb_across_all_features():
    r = reg([
        {"name": "payments-api", "description": "new", "default_branch": "trunk",
         "variables": {"REGION": "z"}, "settings": {"has_wiki": True}},
        {"name": "ledger-worker", "status": "new"},
        {"name": "billing-web", "rename_from": "legacy-billing"}])
    s = st(**{"payments-api": live(description="old", visibility="private",
                                   default_branch="main", settings={"has_wiki": False},
                                   variables={"REGION": "a"}),
              "ledger-worker": {"exists": False}, "legacy-billing": live()})
    seen = 0
    for f in FEATURES:
        a = plan(f, r, s)  # invariants assert report => non-write
        seen += len(a)
        assert not (set(verbs(a)) & WRITE), (f, a)
    assert seen > 0


@case
def feature_selection_each_feature_reads_only_its_own_keys():
    # only `settings` is broken -> variables/create succeed; only `variables` broken -> settings ok
    s = st(**{"payments-api": live(visibility="private", default_branch="main")})
    broken_settings = reg([{"name": "payments-api", "settings": {"has_wiki": "yes"},
                            "variables": {"A": "1"}}])
    refused("settings", broken_settings, s)
    plan("variables", broken_settings, s)
    plan("create", broken_settings, s)
    broken_vars = reg([{"name": "payments-api", "settings": {"has_wiki": True},
                        "variables": {"bad": "1"}}])
    refused("variables", broken_vars, s)
    plan("settings", broken_vars, s)
    plan("create", broken_vars, s)


@case
def feature_selection_actions_never_leak_into_another_feature():
    s = FIX / "state-basic.json"
    r = FIX / "valid-register.yaml"
    for f in FEATURES:
        for x in plan(f, r, None if f == "register" else s):
            assert x["feature"] == f, x


@case
def feature_selection_unknown_feature_is_rejected_with_no_stdout():
    rc, out, _ = run("wif-link", reg([]), st())
    assert rc != 0 and out == "", (rc, out)
    rc, out, _ = run("delete-everything", reg([]), st())
    assert rc != 0 and out == "", (rc, out)


@case
def r21_a_deployable_belongs_to_exactly_one_repo():
    # M2: two repos naming the same cloud_run is refused (validate_core) by F1-F4 here; F5, F6 and F7
    # call the same validate_core and pin it in their own suites
    a = {"name": "api", "deploys": [{"cloud_run": "payments-api", "region": "europe-west1"}]}
    b = {"name": "web", "deploys": [{"cloud_run": "payments-api", "region": "europe-west1"}]}
    for feature in ("register", "create", "settings"):
        err = refused(feature, reg([a, b]), st())
        assert "payments-api" in err and "api" in err and "web" in err, (feature, err)
    # controls: distinct deployables, and gke entries (no cloud_run name), are accepted
    c = {"name": "web", "deploys": [{"cloud_run": "web", "region": "europe-west1"}]}
    rc, out, err = run("register", reg([a, c]))
    assert rc == 0, err
    g1 = {"name": "g1", "deploys": [{"gke": {"cluster": "l/main", "namespace": "ns", "workload": "w"}}]}
    g2 = {"name": "g2", "deploys": [{"gke": {"cluster": "l/main", "namespace": "ns", "workload": "w"}}]}
    rc, out, err = run("register", reg([g1, g2]))
    assert rc == 0, err


@case
def r21_runtime_service_account_is_optional_in_the_schema():
    d = {"cloud_run": "payments-api", "region": "europe-west1"}
    rc, out, err = run("register", reg([{"name": "payments-api", "deploys": [d]}]))
    assert rc == 0, err
    # still pattern-checked when present (M3), and region stays required
    refused("register", reg([{"name": "payments-api", "deploys": [dict(d, runtime_service_account="--x-run")]}]))
    refused("register", reg([{"name": "payments-api", "deploys": [{"cloud_run": "payments-api"}]}]))


@case
def feature_selection_f5_to_f7_keys_are_ignored_by_f1_to_f4():
    r = reg([{"name": "payments-api", "mode": "enforce",
              "gcp": {"service_accounts": ["payments-api-deployer"]},
              "deploys": [{"cloud_run": "payments-api", "region": "europe-west1",
                           "runtime_service_account": "payments-api-run"}]}],
            service_accounts=[{"name": "payments-api-deployer", "description": "d"}])
    s = st(**{"payments-api": live(visibility="private", default_branch="main")})
    for f in ("create", "settings", "variables"):
        assert verbs(plan(f, r, s)) == ["in-sync"], f


@case
def unknown_keys_do_not_change_the_plan():
    base = [{"name": "payments-api", "mode": "enforce", "default_branch": "trunk"}]
    noisy = [{"name": "payments-api", "mode": "enforce", "default_branch": "trunk",
              "kind": "go-service", "future": {"x": [1, 2]}, "labels": ["a"]}]
    s = st(**{"payments-api": live(visibility="private", default_branch="main")})
    for f in ("create", "settings", "variables"):
        assert plan(f, reg(noisy, future_top=1), s) == plan(f, reg(base), s), f


@case
def repo_removed_from_register_is_unmanaged_no_delete_archive_or_reset():
    s = st(**{"payments-api": live(visibility="private", default_branch="main"),
              "removed-repo": live(description="still there", visibility="internal",
                                   default_branch="trunk", variables={"A": "1"})})
    r = reg([{"name": "payments-api", "mode": "enforce"}])
    for f in FEATURES:
        a = plan(f, r, None if f == "register" else s)
        assert "removed-repo" not in json.dumps(a), (f, a)


@case
def error_runs_print_nothing_even_when_other_repos_are_fine():
    # one bad repo among good ones: no partial plan
    r = reg([{"name": "good-repo", "mode": "enforce", "default_branch": "trunk"},
             {"name": "bad-repo", "visibility": "public"}])
    s = st(**{"good-repo": live(visibility="private", default_branch="main"),
              "bad-repo": live(visibility="private", default_branch="main")})
    refused("settings", r, s, who="bad-repo")


@case
def planner_script_exists_and_is_python():
    assert PLANNER.is_file(), f"{PLANNER} does not exist yet"


# ---------------------------------------------------------------- accounts: project-owned (§12)
# Cases 1-4 of docs/repos-register.md §12.9: the shared validator, the marker helpers, the schema.

sys.path.insert(0, str(ROOT / "scripts"))
MODE_FIX = FIX.parent / "fixtures-mode-sa"


def mode_reg(**over):
    """The §12.2 example register (two services), valid in the mode; `over` replaces top-level keys."""
    import copy
    r = {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce", "accounts": "project-owned"},
         "service_accounts": [
             {"name": "payments-api-run", "description": "Cloud Run runtime identity of payments-api"},
             {"name": "payments-api-deployer", "description": "CI deployer for payments-api only"},
             {"name": "ledger-worker-run", "description": "Cloud Run runtime identity of ledger-worker"},
             {"name": "ledger-worker-deployer", "description": "CI deployer for ledger-worker only"}],
         "repos": [
             {"name": "payments-api", "gcp": {"service_accounts": ["payments-api-deployer"]},
              "deploys": [{"cloud_run": "payments-api", "region": "europe-west1", "public": True,
                           "also_deployed_by": ["shared-releaser"]}]},
             {"name": "ledger-worker", "gcp": {"service_accounts": ["ledger-worker-deployer"]},
              "deploys": [{"cloud_run": "ledger-worker", "region": "europe-west1",
                           "invokers": ["payments-api-run"], "also_deployed_by": ["shared-releaser"]}]}]}
    r = copy.deepcopy(r)
    r.update(over)
    return r


def mode_errors(register):
    import repos_plan
    try:
        repos_plan.validate_accounts_mode(register)
    except repos_plan.PlanError as e:
        return e.errors
    return []


def expect_lines(register, *want):
    got = mode_errors(register)
    assert got == list(want), f"want {list(want)!r}, got {got!r}"


def with_deploy(**keys):
    """The example, with `keys` set on payments-api's deploy entry (None removes a key)."""
    r = mode_reg()
    dep = r["repos"][0]["deploys"][0]
    for k, v in keys.items():
        if v is None:
            dep.pop(k, None)
        else:
            dep[k] = v
    return r


@case
def mode_accounts_mode_is_true_only_for_the_exact_string():
    import repos_plan
    f = repos_plan.accounts_mode
    assert f(mode_reg()) is True
    for bad in (mode_reg(defaults={"mode": "enforce"}), mode_reg(defaults={"accounts": "Project-Owned"}),
                mode_reg(defaults={"accounts": True}), mode_reg(defaults="x"), mode_reg(defaults=None),
                [], "text", None, 7, {"defaults": {"accounts": ["project-owned"]}}):
        assert f(bad) is False, f"accounts_mode({bad!r}) must be False and must not raise"


@case
def mode_example_register_passes_f1_and_the_validator():
    assert mode_errors(mode_reg()) == []
    plan("register", mode_reg())
    import yaml
    assert mode_errors(yaml.safe_load((MODE_FIX / "register-mode.yaml").read_text())) == []


@case
def mode_off_register_without_the_keys_is_not_judged():
    r = mode_reg(defaults={"mode": "enforce"}, service_accounts=[{"name": "whatever-run", "description": "x" * 900}])
    r["repos"][0]["deploys"][0].pop("also_deployed_by")
    r["repos"][1]["deploys"][0].pop("invokers")
    r["repos"][1]["deploys"][0].pop("also_deployed_by")
    assert mode_errors(r) == []


@case
def mode_rule1_wrong_accounts_value_one_line_and_rule2_not_judged():
    line = "error: register: defaults.accounts must be project-owned (omit the key for the default layout)"
    for val in ("other", "", 1, True, ["project-owned"], "project-owned\n"):
        r = mode_reg(defaults={"mode": "enforce", "accounts": val})
        assert mode_errors(r) == [line], (val, mode_errors(r))
    refused("register", mode_reg(defaults={"accounts": "other"}), who="register")


@case
def mode_rule2_keys_without_the_mode():
    r = mode_reg(defaults={"mode": "enforce"})
    expect_lines(r,
                 "error: payments-api: deploys[0].also_deployed_by needs defaults.accounts: project-owned",
                 "error: ledger-worker: deploys[0].invokers needs defaults.accounts: project-owned",
                 "error: ledger-worker: deploys[0].also_deployed_by needs defaults.accounts: project-owned")
    err = refused("register", r, who="payments-api")
    assert "also_deployed_by needs defaults.accounts: project-owned" in err


@case
def mode_rule3_key_on_an_entry_without_cloud_run():
    r = mode_reg()
    r["repos"][0]["deploys"].append({"gke": {"cluster": "a/b", "namespace": "ns", "workload": "w"},
                                     "invokers": ["shared-releaser"]})
    expect_lines(r, "error: payments-api: deploys[1].invokers belongs to a cloud_run entry")


@case
def mode_rule4_value_shapes_print_as_json():
    tail = "want a non-empty list of unique short service account names"
    pub = " (public: true is the only way to let anyone call a service)"
    for key, val, shown, extra in (
            ("invokers", [], "[]", ""), ("invokers", "shared-releaser", '"shared-releaser"', ""),
            ("invokers", ["shared-releaser", "shared-releaser"], '"shared-releaser"', ""),
            ("invokers", ["ok-name-aa", "allUsers"], '"allUsers"', pub),
            ("invokers", ["allAuthenticatedUsers"], '"allAuthenticatedUsers"', pub),
            ("invokers", ["a@b.iam.gserviceaccount.com"], '"a@b.iam.gserviceaccount.com"', ""),
            ("invokers", ["serviceAccount:shared-releaser"], '"serviceAccount:shared-releaser"', ""),
            ("invokers", ["shared-releaser\n"], '"shared-releaser\\n"', ""),
            ("also_deployed_by", [], "[]", ""), ("also_deployed_by", {"a": 1}, '{"a": 1}', "")):
        r = with_deploy(**{key: val})
        r["repos"][0]["deploys"][0].pop("public")
        want = f"error: payments-api: deploys[0].{key} holds {shown}: {tail}{extra}"
        got = [l for l in mode_errors(r) if f".{key} holds" in l]
        assert got == [want], (key, val, got)
    # one line per key, and rules 5 and 11 skip a key that failed rule 4
    r = with_deploy(invokers=["x"], also_deployed_by="repo-admin")
    r["repos"][0]["deploys"][0].pop("public")
    got = mode_errors(r)
    assert not any("holds repo-admin" in l or "not in service_accounts" in l for l in got), got


@case
def mode_rule5_also_deployed_by_names_only_shared_accounts():
    for name in ("repo-admin", "other-svc-run", "other-svc-deployer", "payments-api-deployer"):
        r = with_deploy(also_deployed_by=[name])
        expect_lines(r, f"error: payments-api: deploys[0].also_deployed_by holds {name}: name only a "
                        "shared deploy account the access-provisioning side declares")


@case
def mode_rule6_public_and_invokers_together():
    r = with_deploy(invokers=["shared-releaser"])
    expect_lines(r, "error: payments-api: deploys[0] has both public: true and invokers: anyone may "
                    "already call a public service, drop one")


@case
def mode_rule7_missing_run_or_deployer_account():
    r = mode_reg()
    r["service_accounts"] = [s for s in r["service_accounts"] if s["name"] not in ("ledger-worker-run",
                                                                                   "payments-api-deployer")]
    tail = ("missing from service_accounts: in accounts: project-owned the register declares "
            "<d>-run and <d>-deployer for every cloud_run")
    expect_lines(r, f"error: payments-api-deployer: {tail}", f"error: ledger-worker-run: {tail}")


@case
def mode_rule8_a_name_that_is_nobodys_runtime_or_deploy_account():
    for extra in ("repo-admin", "stray-aaaa-run", "payments-api-env", "ledger-worker-deployer-x"):
        r = mode_reg()
        r["service_accounts"].append({"name": extra, "description": "x"})
        expect_lines(r, f"error: {extra}: not the runtime or deploy account of a cloud_run in the register")


@case
def mode_rule9_description_counts_bytes():
    def with_desc(d):
        r = mode_reg()
        r["service_accounts"][0]["description"] = d
        return r
    assert mode_errors(with_desc("a" * 240)) == []
    want = ("error: payments-api-run: description is 241 bytes, the limit is 240 in accounts: "
            "project-owned (Google allows 256 and the marker takes 16)")
    expect_lines(with_desc("a" * 241), want)
    wide = "é" * 41 + "a" * 159
    assert len(wide) == 200 and len(wide.encode()) == 241
    expect_lines(with_desc(wide), want)


@case
def mode_rule10_description_must_not_carry_the_marker():
    r = mode_reg()
    r["service_accounts"][1]["description"] = "[project-owned] CI deployer"
    expect_lines(r, "error: payments-api-deployer: description must not start with [project-owned]: "
                    "F6 adds the marker")


@case
def mode_rule11_invoker_run_account_must_be_registered():
    r = mode_reg()
    r["service_accounts"] = [s for s in r["service_accounts"] if s["name"] != "payments-api-run"]
    r["repos"][1]["deploys"][0]["invokers"] = ["payments-api-run", "payments-api-deployer", "shared-releaser"]
    expect_lines(r,
                 "error: payments-api-run: missing from service_accounts: in accounts: project-owned the "
                 "register declares <d>-run and <d>-deployer for every cloud_run",
                 "error: ledger-worker: deploys[0].invokers holds payments-api-run, which is not in service_accounts")


@case
def mode_every_broken_rule_is_listed_in_table_order_then_register_order():
    r = with_deploy(invokers=["shared-releaser"])                    # rule 6
    r["service_accounts"][0]["description"] = "a" * 241              # rule 9
    r["service_accounts"][2]["description"] = "a" * 250              # rule 9, later in register order
    r["service_accounts"].append({"name": "stray-aaaa-run", "description": "x"})        # rule 8
    got = mode_errors(r)
    assert [l.split(":")[1].strip() for l in got] == ["payments-api", "stray-aaaa-run", "payments-api-run",
                                                      "ledger-worker-run"], got


@case
def mode_validate_never_raises_on_odd_shapes_and_skips_them():
    for odd in (mode_reg(repos="x"), mode_reg(repos=[None, {"name": "a", "deploys": "x"}], service_accounts=[]),
                mode_reg(service_accounts=[{"description": "x"}, 5, None], repos=[]),
                mode_reg(service_accounts="x")):
        mode_errors(odd)


@case
def mode_f6_and_f1_cli_refuse_with_the_shared_text():
    r = with_deploy(also_deployed_by=["repo-admin"])
    for feature, state in (("register", None), ("service-accounts", {"service_accounts": []})):
        rc, out, err = run_any(feature, r, state)
        assert rc == 1 and out == "", (feature, rc, out, err)
        assert "deploys[0].also_deployed_by holds repo-admin" in err, (feature, err)


def run_any(feature, register, state):
    sa = ROOT / "scripts" / "repos_sa_plan.py"
    if feature == "service-accounts":
        cmd = [sys.executable, str(sa), "--feature", feature, "--register", str(_write(register, ".yaml")),
               "--state", str(_write(state, ".json"))]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout, p.stderr
    return run(feature, register, state)


@case
def mode_marker_helpers():
    import repos_protected as rp
    assert rp.PROJECT_OWNED_MARKER == "[project-owned] " and len(rp.PROJECT_OWNED_MARKER) == 16
    assert rp.is_marked("[project-owned] CI deployer") is True
    assert rp.is_marked("[project-owned] ") is True
    for bad in ("[project-owned]x", "[Project-Owned] x", " [project-owned] x", "x [project-owned] ", "",
                None, 7, b"[project-owned] x", ["[project-owned] "]):
        assert rp.is_marked(bad) is False, bad
    assert rp.is_project_owned_name("payments-api-run", {"payments-api"}) is True
    assert rp.is_project_owned_name("payments-api-deployer", {"payments-api"}) is True
    for name in ("repo-admin", "other-run", "payments-api-env", "payments-api-run\n", None, 3):
        assert rp.is_project_owned_name(name, {"payments-api"}) is False, name
    # F5 relies on this staying "ends in -deployer": a runtime account stays refused, in the mode too
    assert rp.is_project_sa("payments-api-run") is False
    assert rp.is_project_sa("payments-api-deployer") is True


@case
def mode_schema_states_the_three_keys():
    s = json.loads(SCHEMA.read_text())
    assert s["$defs"]["defaults"]["properties"]["accounts"] == {"const": "project-owned"}, \
        s["$defs"]["defaults"]["properties"].get("accounts")
    cr = s["$defs"]["deploy"]["oneOf"][0]["properties"]
    for key in ("also_deployed_by", "invokers"):
        node = cr[key]
        if "$ref" in node:
            node = s["$defs"][node["$ref"].rsplit("/", 1)[1]]
        assert node["type"] == "array" and node["minItems"] == 1 and node["uniqueItems"] is True, cr.get(key)
        assert "saName" in json.dumps(node), node


@case
def mode_rule4_null_and_non_string_members_are_refused_not_a_crash():
    """Review S1: `invokers:` left empty, `[null]` and any non-string member give rule 4's text."""
    tail = "want a non-empty list of unique short service account names"
    for key in ("invokers", "also_deployed_by"):
        for val, shown in ((None, "null"), ([None], "null"), ([1], "1"), ([{"a": 1}], '{"a": 1}'),
                           ([["x"]], '["x"]'), ([True], "true"), (["good-name-aa", None], "null")):
            r = with_deploy(**{key: val}) if val is not None else mode_reg()
            if val is None:
                r["repos"][0]["deploys"][0][key] = None
            r["repos"][0]["deploys"][0].pop("public")
            want = f"error: payments-api: deploys[0].{key} holds {shown}: {tail}"
            got = [l for l in mode_errors(r) if f".{key} holds" in l]
            assert got == [want], (key, val, got)
    # every caller of the validator: F1 and F6 print the line and exit 1, with no traceback
    r = with_deploy(invokers=[None])
    r["repos"][0]["deploys"][0].pop("public")
    for feature, state in (("register", None), ("service-accounts", {"service_accounts": []})):
        rc, out, err = run_any(feature, r, state)
        assert rc == 1 and out == "" and "Traceback" not in err, (feature, rc, err)
        assert "deploys[0].invokers holds null: want a non-empty list" in err, (feature, err)
    r["repos"][0]["deploys"][0]["also_deployed_by"] = None
    rc, out, err = run_any("register", r, None)
    assert rc == 1 and "Traceback" not in err and "also_deployed_by holds null" in err, err


@case
def mode_validator_survives_a_date_key_and_a_lone_surrogate():
    """Review M4: a mapping with a date key, and a description with a lone surrogate, give lines, not a crash."""
    import datetime
    r = with_deploy(invokers={datetime.date(2026, 1, 1): 1})
    r["repos"][0]["deploys"][0].pop("public")
    assert any("deploys[0].invokers holds" in l for l in mode_errors(r)), mode_errors(r)
    r = mode_reg()
    r["service_accounts"][0]["description"] = "bad \ud800 text"
    mode_errors(r)
    r["service_accounts"][0]["description"] = "[project-owned] \ud800"
    assert any("must not start with [project-owned]" in l for l in mode_errors(r))


@case
def mode_accounts_mode_option_prints_the_mode_and_never_fails():
    sa = ROOT / "scripts" / "repos_plan.py"

    def probe(register):
        p = subprocess.run([sys.executable, str(sa), "--accounts-mode", "--register", str(register)],
                           capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout, p.stderr
    assert probe(_write(mode_reg(), ".yaml")) == (0, "project-owned\n", "")
    assert probe(_write(mode_reg(defaults={"mode": "enforce"}), ".yaml")) == (0, "\n", "")
    assert probe(_write(mode_reg(defaults={"accounts": "other"}), ".yaml")) == (0, "\n", "")
    bad = WORK / "broken.yaml"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text("{ not: [yaml")
    assert probe(bad) == (0, "\n", ""), probe(bad)
    assert probe(WORK / "missing.yaml") == (0, "\n", "")
    bad.write_bytes(b"\xff\xfe\x00 not utf-8")
    assert probe(bad) == (0, "\n", "")
    for odd in ([], "text", 7):
        assert probe(_write(odd, ".yaml")) == (0, "\n", ""), odd


@case
def mode_owned_names_option_is_the_register_not_the_plan():
    sa = ROOT / "scripts" / "repos_plan.py"

    def owned(register):
        p = subprocess.run([sys.executable, str(sa), "--owned-names", "--register", str(_write(register, ".yaml"))],
                           capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout, p.stderr
    rc, out, err = owned(mode_reg())
    assert rc == 0 and json.loads(out) == {"names": ["ledger-worker-deployer", "ledger-worker-run",
                                                      "payments-api-deployer", "payments-api-run"]}, (rc, out, err)
    rc, out, err = owned(mode_reg(defaults={"mode": "enforce"}))
    assert rc == 0 and json.loads(out) == {}, (rc, out)
    rc, out, err = owned(with_deploy(invokers=["x"]))
    assert rc == 1 and out == "" and "deploys[0].invokers holds" in err, (rc, out, err)


@case
def mode_wait_helper_exists():
    assert (ROOT / "scripts" / "repos_wait.py").is_file()


# ---------------------------------------------------------------- test_signin (§13; rules 2, 3 and 12-19 of §12.2)

def ts_reg(ts=None, **keys):
    """One service in the mode; `ts` is the entry's test_signin, `keys` set (None removes) other entry keys."""
    dep = {"cloud_run": "api", "region": "europe-west1", "env_secret": True,
           "test_signin": {"repo": "project", "environment": "e2e"} if ts is None else ts}
    for k, v in keys.items():
        if v is None:
            dep.pop(k, None)
        else:
            dep[k] = v
    return {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce", "accounts": "project-owned"},
            "service_accounts": [{"name": "api-run", "description": "runtime"},
                                 {"name": "api-deployer", "description": "deployer"}],
            "repos": [{"name": "api", "deploys": [dep]}]}


def fixture_lines(name, *want):
    import yaml
    path = FIX / name
    expect_lines(yaml.safe_load(path.read_text()), *want)
    err = refused("register", path)
    assert err.splitlines() == list(want), f"{name}: F1 prints {err!r}"


def ts_shape_line(shown):
    return (f"error: api: deploys[0].test_signin holds {shown}: "
            "want {repo: <a repo of this org>, environment: <its GitHub Environment>}")


@case
def signin_valid_fixture_passes_f1_and_the_validator():
    import yaml
    path = FIX / "testsignin-valid.yaml"
    assert mode_errors(yaml.safe_load(path.read_text())) == []
    assert [x["repo"] for x in plan("register", path)] == ["api", "ledger", "web"]


@case
def signin_rule2_key_without_the_mode():
    r = ts_reg()
    r["defaults"] = {"mode": "enforce"}
    line = "error: api: deploys[0].test_signin needs defaults.accounts: project-owned"
    expect_lines(r, line)
    assert line in refused("register", r)


@case
def signin_rule3_entry_without_cloud_run():
    r = ts_reg()
    r["repos"][0]["deploys"].append({"gke": {"cluster": "a/b", "namespace": "ns", "workload": "w"},
                                     "test_signin": {"repo": "project", "environment": "e2e"}})
    expect_lines(r, "error: api: deploys[1].test_signin belongs to a cloud_run entry")
    # rules 12 and 14 still run there; 13, 15 and 16 are skipped, they need <d>
    r["repos"][0]["deploys"][1]["test_signin"] = {"repo": "project", "retire": "yes"}
    expect_lines(r, "error: api: deploys[1].test_signin belongs to a cloud_run entry",
                 'error: api: deploys[1].test_signin holds {"repo": "project", "retire": "yes"}: '
                 "want {repo: <a repo of this org>, environment: <its GitHub Environment>}",
                 "error: api: deploys[1].test_signin.retire must be true (omit the key for a live account)")


@case
def signin_rule12_fixture():
    fixture_lines("testsignin-rule12.yaml", ts_shape_line('{"repo": "project"}'))


@case
def signin_rule12_every_wrong_shape_and_its_accepted_twin():
    ok = {"repo": "project", "environment": "e2e"}
    assert mode_errors(ts_reg(ok)) == []
    for bad in (True, "e2e", [], {}, {"environment": "e2e"}, dict(ok, extra=1), dict(ok, repo=7),
                dict(ok, repo="-x"), dict(ok, repo=".."), dict(ok, repo="org/project"), dict(ok, repo="project" + chr(10)),
                dict(ok, environment=None), dict(ok, environment="-x"), dict(ok, environment="a b"),
                dict(ok, environment="e2e" + chr(10)), dict(ok, environment="a" * 101), dict(ok, environment="a/b")):
        got = mode_errors(ts_reg(bad))
        assert got[:1] == [ts_shape_line(json.dumps(bad))], (bad, got)
    r = ts_reg()
    r["repos"][0]["deploys"][0]["test_signin"] = None
    expect_lines(r, ts_shape_line("null"))
    assert mode_errors(ts_reg(dict(ok, environment="a" * 79))) == []


@case
def signin_rule13_fixture_and_env_secret_must_be_true():
    line = "error: api: deploys[0].test_signin needs env_secret: true: the account exists only to read api-env"
    fixture_lines("testsignin-rule13.yaml", line)
    for bad in (False, "true", 1):
        assert line in mode_errors(ts_reg(env_secret=bad)), bad
    expect_lines(ts_reg({"repo": "project", "environment": "e2e", "retire": True}, env_secret=None), line)


@case
def signin_rule14_fixture_retire_must_be_the_boolean_true():
    line = "error: api: deploys[0].test_signin.retire must be true (omit the key for a live account)"
    fixture_lines("testsignin-rule14.yaml", line)
    for bad in (None, "true", 1, 0, []):
        expect_lines(ts_reg({"repo": "project", "environment": "e2e", "retire": bad}), line)
    assert mode_errors(ts_reg({"repo": "project", "environment": "e2e", "retire": True})) == []


@case
def signin_rule15_fixture_derived_id_length():
    fixture_lines("testsignin-rule15.yaml", "error: api: a-service-name-of-24-chr-tester is 31 characters; "
                                            "a derived account id must be 6-30")
    r = ts_reg()                                        # the accepted twin: exactly 30
    d = "a" * 23
    r["repos"][0]["deploys"][0]["cloud_run"] = d
    r["service_accounts"] = [{"name": f"{d}-run", "description": "x"}, {"name": f"{d}-deployer", "description": "x"}]
    assert mode_errors(r) == []


@case
def signin_rule16_fixture_subject_bytes():
    fixture_lines("testsignin-rule16.yaml", "error: api: the sign-in subject is 128 bytes, Google allows 127: "
                                            "shorten the Environment name")
    env = "e" * (127 - len("repo:Example-Org/project:environment:"))
    assert mode_errors(ts_reg({"repo": "project", "environment": env})) == []


@case
def signin_rule17_fixture_tester_is_never_hand_listed():
    text = "api-tester is a standard account, derived from test_signin; remove this line"
    fixture_lines("testsignin-rule17.yaml", f"error: api-tester: {text}", f"error: api: {text}")
    # no entry derives it: rule 8 too, and rule 17 comes after it
    r = ts_reg()
    del r["repos"][0]["deploys"][0]["test_signin"]
    r["service_accounts"].append({"name": "api-tester", "description": "x"})
    expect_lines(r, "error: api-tester: not the runtime or deploy account of a cloud_run in the register",
                 f"error: api-tester: {text}")


@case
def signin_rule18_fixture_tester_gets_nothing_else():
    tail = "a test sign-in account reads one secret and nothing else"
    fixture_lines("testsignin-rule18.yaml", f"error: api: deploys[0].also_deployed_by holds api-tester: {tail}",
                  f"error: api: deploys[0].invokers holds other-tester: {tail}")
    assert mode_errors(ts_reg(also_deployed_by=["shared-releaser"], invokers=["tester-caller"])) == []


@case
def signin_rule19_one_test_signin_per_service():
    line = ("error: api: deploys[1].test_signin is a second one for api, which deploys[0] already has: "
            "keep the key on one entry")

    def two(second):
        r = ts_reg()
        dep = {"cloud_run": "api", "region": "us-central1", "env_secret": True}
        if second is not None:
            dep["test_signin"] = second
        r["repos"][0]["deploys"].append(dep)
        return r
    for second in ({"repo": "project", "environment": "e2e"}, {"repo": "other", "environment": "stage"},
                   {"repo": "project", "environment": "e2e", "retire": True}):
        expect_lines(two(second), line)
        assert refused("register", two(second)).splitlines() == [line]
    assert mode_errors(two(None)) == []                  # two regions, one entry carries the key
    plan("register", two(None))


@case
def signin_rule4_does_not_judge_test_signin():
    got = mode_errors(ts_reg(["x"]))
    assert got == [ts_shape_line('["x"]')], got


@case
def signin_odd_shapes_never_crash_the_validator():
    import datetime
    for ts in ({datetime.date(2026, 1, 1): 1}, {"repo": ["a"], "environment": {"b": 1}},
               {"repo": "project", "environment": chr(0xd800)}):
        assert mode_errors(ts_reg(ts)), ts
    r = ts_reg()
    r["org"] = 7
    r["repos"][0]["deploys"][0]["cloud_run"] = ""
    mode_errors(r)


@case
def signin_project_owned_name_accepts_tester_only_with_test_signin():
    import repos_protected as rp
    assert rp.is_project_owned_name("api-tester", {"api", "web"}) is False
    assert rp.is_project_owned_name("api-tester", {"api", "web"}, {"api"}) is True
    assert rp.is_project_owned_name("web-tester", {"api", "web"}, {"api"}) is False
    assert rp.is_project_owned_name("api-run", {"api"}, {"api"}) is True
    assert rp.is_project_sa("api-tester") is False


@case
def signin_owned_names_lists_live_testers_and_leaves_out_retired_ones():
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "repos_plan.py"), "--owned-names",
                        "--register", str(FIX / "testsignin-valid.yaml")], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout) == {"names": ["api-deployer", "api-run", "api-tester", "ledger-deployer",
                                              "ledger-run", "web-deployer", "web-run"]}, p.stdout


@case
def signin_schema_states_the_key():
    import jsonschema
    s = _schema()
    assert s["$defs"]["deploy"]["oneOf"][0]["properties"].get("test_signin"), "schema has no test_signin"
    v = jsonschema.Draft202012Validator(s)
    assert not list(v.iter_errors(ts_reg({"repo": "project", "environment": "e2e", "retire": True})))
    for bad in ("x", {"repo": "project"}, {"repo": "project", "environment": "e2e", "extra": 1},
                {"repo": "project", "environment": "e2e", "retire": False}, {"repo": "-x", "environment": "e2e"}):
        assert list(v.iter_errors(ts_reg(bad))), bad


@case
def signin_doc_example_of_section_13_passes_schema_and_validator():
    import re
    import textwrap
    import jsonschema
    import yaml
    doc = (ROOT / "docs" / "repos-register.md").read_text()
    section = doc[doc.index(chr(10) + "## 13. Test sign-in accounts"):]
    block = re.search("```yaml(.*?)```", section, re.S).group(1)
    r = ts_reg()
    r["repos"][0]["deploys"] = yaml.safe_load(textwrap.dedent(block))["deploys"]
    assert "test_signin" in r["repos"][0]["deploys"][0]
    assert not list(jsonschema.Draft202012Validator(_schema()).iter_errors(r))
    assert mode_errors(r) == []
    plan("register", r)


# ---------------------------------------------------------------- one sign-in Environment (§14; rules E1-E4, 2 and 20)

def open_reg(**defaults):
    """The §12.2 register as a project outside the mode writes it: no account keys."""
    r = mode_reg(defaults=dict({"mode": "enforce"}, **defaults))
    del r["service_accounts"]
    for repo in r["repos"]:
        for dep in repo["deploys"]:
            dep.pop("also_deployed_by", None)
            dep.pop("invokers", None)
    return r


def both_layouts():
    """Fresh registers, one without the mode and one in it, valid before the caller changes them."""
    return (("open", open_reg()), ("mode", mode_reg()))


def env_line(where, shown, who="register"):
    return f"error: {who}: {where}.environment holds {shown}: want the name of a GitHub Environment"


def e2_line(i, a, j, b, d="ledger-worker"):
    return (f"error: {d}: deploys[{i}].environment holds {a}, but deploys[{j}] says {b} for the same service {d}: "
            f"{d}-deployer signs in from one Environment")


def regions(register, *values):
    """ledger-worker listed once per value, in that many regions; None is an entry without the key."""
    base = register["repos"][1]["deploys"][0]
    out = []
    for n, v in enumerate(values):
        dep = dict(base, region=f"europe-west{n + 1}")
        if v is not None:
            dep["environment"] = v
        out.append(dep)
    register["repos"][1]["deploys"] = out
    return register


@case
def environment_key_accepted_outside_the_mode():
    import jsonschema
    r = open_reg(environment="stage")
    r["repos"][0]["deploys"][0]["environment"] = "prod"
    r["repos"][0]["environments"] = [{"name": "prod", "branches": ["main"], "main_only": True}]
    assert mode_errors(r) == []
    plan("register", r)
    d = _schema()["$defs"]
    ref = {"$ref": "#/$defs/envName"}
    assert d["defaults"]["properties"].get("environment") == ref, "schema: defaults.environment"
    assert d["deploy"]["oneOf"][0]["properties"].get("environment") == ref, "schema: cloud_run environment"
    assert d["environment"]["properties"].get("main_only") == {"type": "boolean"}, "schema: main_only"
    v = jsonschema.Draft202012Validator(_schema())
    assert not list(v.iter_errors(r))
    r["repos"][0]["environments"][0]["main_only"] = "yes"
    err = refused("register", r, who="payments-api")
    assert "repos.0.environments.0.main_only: 'yes' is not of type 'boolean'" in err, err


@case
def other_new_keys_still_refused_outside_the_mode():
    values = {"also_deployed_by": ["shared-releaser"], "invokers": ["shared-releaser"],
              "test_signin": {"repo": "project", "environment": "e2e"}}
    for key, val in values.items():
        r = open_reg()
        r["repos"][0]["deploys"][0][key] = val
        expect_lines(r, f"error: payments-api: deploys[0].{key} needs defaults.accounts: project-owned")
    r = open_reg()
    r["repos"][0]["writers"] = ["alice"]
    expect_lines(r, "error: payments-api: writers needs defaults.accounts: project-owned")
    refused("register", r, who="payments-api")
    r["defaults"]["accounts"] = "other"                                       # rule 1 broken: rule 2 not judged
    expect_lines(r, "error: register: defaults.accounts must be project-owned (omit the key for the default layout)")


@case
def environment_rules_run_before_the_early_return():
    r = open_reg(environment="my stage")
    line = env_line("defaults", '"my stage"')
    expect_lines(r, line)
    assert refused("register", r).splitlines() == [line]
    wif = ROOT / "scripts" / "repos_wif_plan.py"
    p = subprocess.run([sys.executable, str(wif), "--feature", "wif-link", "--register", str(_write(r, ".yaml")),
                        "--state", str(_write({}, ".json"))], capture_output=True, text=True, timeout=60)
    assert p.returncode == 1 and p.stdout == "" and p.stderr.splitlines() == [line], (p.returncode, p.stderr)
    # their lines come after rule 2's, in the order E1, E4, E2, E3
    r = regions(open_reg(), "stage", "prod")
    r["repos"][0]["deploys"][0]["environment"] = "e" * 100
    r["repos"][0]["deploys"].append({"gke": {"cluster": "a/b", "namespace": "ns", "workload": "w"},
                                     "environment": "stage"})
    r["defaults"]["environment"] = "-x"
    r["repos"][1]["writers"] = []
    over = len("repo:Example-Org/payments-api:environment:") + 100
    tail = [env_line("defaults", '"-x"'),
            "error: payments-api: deploys[1].environment belongs to a cloud_run entry",
            e2_line(1, "prod", 0, "stage"),
            f"error: payments-api: the sign-in subject is {over} bytes, Google allows 127: "
            "shorten the Environment name"]
    expect_lines(r, "error: ledger-worker: writers needs defaults.accounts: project-owned", *tail)
    # in the mode they come before rule 3's
    r = mode_reg()
    r["repos"][0]["deploys"].append({"gke": {"cluster": "a/b", "namespace": "ns", "workload": "w"},
                                     "environment": "my stage", "invokers": ["shared-releaser"]})
    expect_lines(r, env_line("deploys[1]", '"my stage"', "payments-api"),
                 "error: payments-api: deploys[1].environment belongs to a cloud_run entry",
                 "error: payments-api: deploys[1].invokers belongs to a cloud_run entry")


@case
def environment_pattern_rule():
    bad = (("my stage", '"my stage"'), ("", '""'), (None, "null"), (5, "5"), (["stage"], '["stage"]'),
           ("-stage", '"-stage"'), ("stage\n", '"stage\\n"'), ("e" * 101, '"' + "e" * 101 + '"'))
    for val, shown in bad:
        for layout, r in both_layouts():
            r["defaults"]["environment"] = val
            expect_lines(r, env_line("defaults", shown))
        for layout, r in both_layouts():
            r["repos"][0]["deploys"][0]["environment"] = val
            expect_lines(r, env_line("deploys[0]", shown, "payments-api"))
    for good in ("stage", "Stage.e2e_1-x", "9"):
        for layout, r in both_layouts():
            r["defaults"]["environment"] = good
            r["repos"][0]["deploys"][0]["environment"] = good
            assert mode_errors(r) == [], (layout, good)
    # E4: the key on an entry without cloud_run
    for layout, r in both_layouts():
        r["repos"][1]["deploys"].append({"gke": {"cluster": "a/b", "namespace": "ns", "workload": "w"},
                                         "environment": "stage"})
        expect_lines(r, "error: ledger-worker: deploys[1].environment belongs to a cloud_run entry")


@case
def two_entries_one_service_different_environment_refused():
    for layout, r in both_layouts():
        expect_lines(regions(r, "stage", "prod"), e2_line(1, "prod", 0, "stage"))
    for layout, r in both_layouts():
        expect_lines(regions(r, None, "stage", "prod", "stage", "qa"),
                     e2_line(2, "prod", 1, "stage"), e2_line(4, "qa", 1, "stage"))
    for values in (("stage", "stage"), (None, "stage"), ("stage", None)):
        for layout, r in both_layouts():
            r["defaults"]["environment"] = "prod"
            assert mode_errors(regions(r, *values)) == [], (layout, values)
    # one mistake gives one line: a name E1 refuses is not looked at again
    for layout, r in both_layouts():
        expect_lines(regions(r, "my stage", "prod"), env_line("deploys[0]", '"my stage"', "ledger-worker"))


@case
def deployer_subject_over_127_bytes_refused():
    fits = "e" * (127 - len("repo:Example-Org/payments-api:environment:"))
    line = ("error: payments-api: the sign-in subject is 128 bytes, Google allows 127: "
            "shorten the Environment name")
    for layout, r in both_layouts():
        r["repos"][0]["deploys"][0]["environment"] = fits
        assert mode_errors(r) == [], (layout, mode_errors(r))
        r["repos"][0]["deploys"][0]["environment"] = fits + "e"
        expect_lines(r, line)
    # the resolved default, once per service, linked or not
    r = open_reg(environment=fits + "e")
    r["repos"] = r["repos"][:1]
    del r["repos"][0]["gcp"]
    r["repos"][0]["deploys"].append({"cloud_run": "payments-api", "region": "us-central1"})
    expect_lines(r, line)
    r["repos"][0]["deploys"][1]["environment"] = "stage"                      # the service no longer uses the default
    assert mode_errors(r) == [], mode_errors(r)


@case
def writers_item_form():
    def with_writers(value):
        r = mode_reg()
        r["repos"][0]["writers"] = value
        return r

    def line(shown):
        return (f"error: payments-api: writers holds {shown}: want a list of unique GitHub logins and "
                "<org>/<team-slug> teams")
    for good in (["alice"], ["alice", "Example-Org/platform"], ["a", "Example-Org/p.q_r-1"], []):
        assert mode_errors(with_writers(good)) == [], (good, mode_errors(with_writers(good)))
    plan("register", with_writers(["alice", "Example-Org/platform"]))
    for val, shown in ((["alice", "Alice"], '"Alice"'),
                       (["Example-Org/platform", "Example-Org/platform"], '"Example-Org/platform"'),
                       (["Other-Org/platform"], '"Other-Org/platform"'),
                       (["Example-Org/Platform"], '"Example-Org/Platform"'),
                       (["Example-Org/"], '"Example-Org/"'),
                       (["-alice"], '"-alice"'), (["alice\n"], '"alice\\n"'), (["a" * 40], '"' + "a" * 40 + '"'),
                       ([None], "null"), ([7, "alice"], "7"),
                       ("alice", '"alice"'), (None, "null"), ({"a": 1}, '{"a": 1}')):
        expect_lines(with_writers(val), line(shown))


# ------------------------------------------------------------------ cloud_run_job: schema

def schema_errors(ref, value):
    """The errors of `value` against one definition. The validator rules run before the schema and would refuse
    these registers first, so the schema is asked directly."""
    import jsonschema
    defs = json.loads(SCHEMA.read_text())["$defs"]
    assert ref in defs, f"$defs.{ref} does not exist"
    return list(jsonschema.Draft202012Validator({"$ref": f"#/$defs/{ref}", "$defs": defs}).iter_errors(value))


def job_entry(**over):
    """A `cloud_run_job` deploys entry; a key set to None is removed."""
    e = {"cloud_run_job": "nightly-sweep", "region": "europe-west1", "runs_as": "payments-api",
         "starter": {"overrides": True, "attached_by": ["shared-releaser", "payments-api-run"]}}
    e.update(over)
    return {k: v for k, v in e.items() if v is not None}


@case
def schema_job_entry_accepted():
    assert schema_errors("jobStarter", job_entry()["starter"]) == []
    assert schema_errors("deploy", job_entry()) == []


@case
def schema_job_and_service_in_one_entry_refused():
    assert schema_errors("deploy", job_entry()) == []
    assert schema_errors("deploy", job_entry(cloud_run="payments-api"))


@case
def schema_starter_unknown_key_refused():
    assert schema_errors("jobStarter", {"attached_by": ["payments-api-run"]}) == []
    assert schema_errors("jobStarter", {"attached_by": ["payments-api-run"], "extra": 1})


@case
def schema_starter_without_attached_by_refused():
    assert schema_errors("jobStarter", {"overrides": True, "attached_by": ["payments-api-run"]}) == []
    assert schema_errors("jobStarter", {"overrides": True})


# ------------------------------------------------------------------ cloud_run_job: validator rules J1-J9

def job_reg(*entries, **over):
    """The example with `entries` (one valid job entry by default) added to payments-api's deploys."""
    r = mode_reg(**over)
    r["repos"][0]["deploys"].extend(entries or [job_entry()])
    return r


def job_refused(register, *want):
    """Exit 1 through the planner, and exactly these lines."""
    got = refused("register", register).splitlines()
    assert got == [f"error: {w}" for w in want], f"want {list(want)!r}, got {got!r}"


def job_starter(**over):
    s = {"attached_by": ["payments-api-run"]}
    s.update(over)
    return job_entry(starter=s)


@case
def job_valid_register_passes():
    assert mode_errors(job_reg()) == []
    plan("register", job_reg())
    plan("register", job_reg(job_entry(starter=None)))


@case
def job_J1():
    r = job_reg(defaults={"mode": "enforce"})
    for entry in (r["repos"][0]["deploys"][0], r["repos"][1]["deploys"][0]):
        for key in ("also_deployed_by", "invokers"):
            entry.pop(key, None)
    job_refused(r, "payments-api: deploys[1].cloud_run_job needs defaults.accounts: project-owned")


@case
def job_J2():
    for bad in ("Nightly", "nightly-sweep\n", 7):
        job_refused(job_reg(job_entry(cloud_run_job=bad, starter=None)),
                    "payments-api: deploys[1].cloud_run_job must be a Cloud Run job name")


@case
def job_J3():
    r = job_reg()
    r["repos"][1]["deploys"].append(job_entry(starter=None))
    job_refused(r, "ledger-worker: cloud_run_job nightly-sweep is also declared by payments-api: a Job belongs to "
                   "exactly one entry")


@case
def job_J4():
    for bad, shown in (("reports-api", '"reports-api"'), (["payments-api"], '["payments-api"]')):
        job_refused(job_reg(job_entry(runs_as=bad)),
                    f"payments-api: deploys[1].runs_as holds {shown}: want the cloud_run name of a service in this "
                    "register (the Job runs as its <name>-run account)")


@case
def job_J5():
    for bad, shown in (("x", '"x"'), ({"attached_by": ["payments-api-run"], "extra": 1},
                                      '{"attached_by": ["payments-api-run"], "extra": 1}')):
        job_refused(job_reg(job_entry(starter=bad)),
                    f"payments-api: deploys[1].starter holds {shown}: want {{attached_by: [...]}} and optionally "
                    "overrides: true")


@case
def job_J6():
    for bad in (False, "true", 1):
        job_refused(job_reg(job_starter(overrides=bad)),
                    "payments-api: deploys[1].starter.overrides must be true (a plain start omits the key)")


@case
def job_J7():
    for bad, shown in (([], "[]"), (None, "null"), (["allUsers"], '"allUsers"'),
                       (["payments-api-run", "payments-api-run"], '"payments-api-run"')):
        job_refused(job_reg(job_starter(attached_by=bad)),
                    f"payments-api: deploys[1].starter.attached_by holds {shown}: want a non-empty list of unique "
                    "short service account names")


@case
def job_J8():
    for bad in ("repo-admin", "ledger-worker-deployer", "payments-api-tester", "nightly-sweep-invoker"):
        job_refused(job_reg(job_starter(attached_by=[bad])),
                    f"payments-api: deploys[1].starter.attached_by holds {bad}: name a <d>-run account of this "
                    "register or a shared account the access-provisioning side declares")


@case
def job_J8b():
    job_refused(job_reg(job_starter(attached_by=["reports-api-run"])),
                "payments-api: deploys[1].starter.attached_by holds reports-api-run, which is not in service_accounts")


@case
def job_J9():
    job = "a" * 23
    job_refused(job_reg(job_entry(cloud_run_job=job)),
                f"payments-api: deploys[1].cloud_run_job {job}: the starter account {job}-invoker is 31 chars, "
                "must be 6-30")
    assert mode_errors(job_reg(job_entry(cloud_run_job="a" * 22))) == []
    assert mode_errors(job_reg(job_entry(cloud_run_job=job, starter=None))) == []


@case
def job_J9b():
    r = mode_reg()
    r["repos"][0]["deploys"][0].update(runs_as="payments-api", starter={"attached_by": ["payments-api-run"]})
    job_refused(r, "payments-api: deploys[0].runs_as belongs to a cloud_run_job entry",
                "payments-api: deploys[0].starter belongs to a cloud_run_job entry")


@case
def job_rules_reported_in_order():
    job_refused(job_reg(job_entry(runs_as="reports-api", starter={"attached_by": []})),
                'payments-api: deploys[1].runs_as holds "reports-api": want the cloud_run name of a service in this '
                "register (the Job runs as its <name>-run account)",
                "payments-api: deploys[1].starter.attached_by holds []: want a non-empty list of unique short service "
                "account names")


@case
def rule8_listed_starter_refused():
    r = job_reg()
    r["service_accounts"].append({"name": "nightly-sweep-invoker", "description": "listed by hand"})
    job_refused(r, "nightly-sweep-invoker: not the runtime or deploy account of a cloud_run in the register")


@case
def owned_names_hold_the_starter():
    cmd = [sys.executable, str(PLANNER), "--owned-names", "--register", str(_write(job_reg(), ".yaml"))]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    assert "nightly-sweep-invoker" in json.loads(p.stdout)["names"], p.stdout


@case
def rule18_starter_is_no_deploy_account():
    r = job_reg()
    r["repos"][0]["deploys"][0]["also_deployed_by"] = ["nightly-sweep-invoker"]
    job_refused(r, "payments-api: deploys[0].also_deployed_by holds nightly-sweep-invoker: a starter account starts one "
                   "Cloud Run job and nothing else")


@case
def rule18_starter_is_no_caller():
    r = job_reg()
    r["repos"][1]["deploys"][0]["invokers"] = ["nightly-sweep-invoker"]
    job_refused(r, "ledger-worker: deploys[0].invokers holds nightly-sweep-invoker: a starter account starts one "
                   "Cloud Run job and nothing else")


@case
def rule18_shared_invoker_name_passes():
    for register in (mode_reg(), job_reg()):            # no job entry, and another job's
        register["repos"][0]["deploys"][0]["also_deployed_by"] = ["scheduler-invoker"]
        register["repos"][1]["deploys"][0]["invokers"] = ["scheduler-invoker"]
        assert mode_errors(register) == []
        plan("register", register)


@case
def job_entry_service_keys_refused():
    values = {"env_secret": True, "public": True, "image_repository": "europe-west1/example-repo",
              "runtime_service_account": "payments-api-run", "environment": "stage"}
    for key, value in values.items():
        job_refused(job_reg(job_entry(**{key: value})), f"payments-api: deploys[1].{key} belongs to a cloud_run entry")


@case
def job_entry_misspelt_key_refused():
    bad = job_entry(starter=None, startr={"attached_by": ["payments-api-run"]})
    assert schema_errors("deploy", job_entry(starter=None)) == []
    assert schema_errors("deploy", bad)
    assert "startr" in refused("register", job_reg(bad))


@case
def job_J11_gke_refused():
    gke = {"cluster": "europe-west1/main", "namespace": "apps", "workload": "nightly-sweep"}
    job_refused(job_reg(job_entry(gke=gke)), "payments-api: deploys[1].gke belongs to a gke entry")


@case
def job_J12_region_needed():
    job_refused(job_reg(job_entry(region=None)), "payments-api: deploys[1].cloud_run_job nightly-sweep needs region")


@case
def job_J12_region_shape():
    for bad in ("--flags-file=x", "europe-west1 ", "Europe-West1", "europe"):
        assert mode_errors(job_reg(job_entry(region=bad))) == [
            "error: payments-api: deploys[1].region must look like europe-west1"], bad


# ---------------------------------------------------------------- runner

def main():
    shutil.rmtree(WORK, ignore_errors=True)
    failed = []
    try:
        for fn in CASES:
            try:
                fn()
            except AssertionError as e:
                failed.append((fn.__name__, str(e)[:300]))
            except Exception as e:  # missing planner, bad JSON, timeouts
                failed.append((fn.__name__, f"{type(e).__name__}: {str(e)[:300]}"))
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    for name, why in failed:
        print(f"FAIL {name}: {why}")
    print(f"examined {len(CASES)} cases against {PLANNER}: "
          f"{len(CASES) - len(failed)} passed, {len(failed)} failed")
    if not CASES:
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
