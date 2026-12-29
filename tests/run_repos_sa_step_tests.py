#!/usr/bin/env python3
"""Step-body tests for repos-service-accounts.yml (F6) in the mode `accounts: project-owned` and
with `report_only` (docs/repos-service-accounts.md; cases 10 and 19 to 23 of docs/repos-register.md 12.9).

Each `run:` body is extracted as shipped and run under `bash -eo pipefail` in a scratch dir, with a stub
`gcloud` on PATH (it logs argv and answers `iam service-accounts list` from list.json) and the repo
linked as `.repos-src`, the way the workflow checks the planner out. The existing apply cases of
tests/run_repos_apply_step_tests.py stay as they are: they run with plan.json alone, which is the
"no owned.json = today's check" proof.

Usage:  python3 tests/run_repos_sa_step_tests.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures-mode-sa"
WORKFLOW = "repos-service-accounts.yml"
FETCH, PLAN, REPORT = "Fetch live state", "Plan", "Report"
APPLY = "Apply (create/update service accounts only, in order)"
LAST = "Fail on a finding (report_only)"
SEP = "\x1f"
PROJECT = "example-proj"
ADMIN = f"repo-admin@{PROJECT}.iam.gserviceaccount.com"
MK = "[project-owned] "
FAILURES = []
RAN = 0

STUB = """#!/bin/bash
{ printf '%s\\x1f' "$(basename "$0")" "$@"; echo; } >> "$STUB_DIR/calls.log"
if [ "$1 $2 $3" = "iam service-accounts list" ]; then
  [ -n "${LIST_FAIL:-}" ] && { echo "$LIST_FAIL" >&2; exit 1; }
  cat "$STUB_DIR/list.json"
fi
exit 0
"""


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {detail}")


DOC = yaml.safe_load((ROOT / ".github" / "workflows" / WORKFLOW).read_text())
STEPS = DOC["jobs"]["service-accounts"]["steps"]


def step(name):
    for s in STEPS:
        if s.get("name") == name:
            return s
    return None


def body(name):
    s = step(name)
    if s is None:
        raise SystemExit(f"step '{name}' not found in {WORKFLOW}")
    return s["run"]


def run_step(name, files=None, env=None, live=None):
    """Run a step body; return rc, output (stdout+stderr), stub calls, and the work dir's files as text."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for d in ("bin", "stub", "work"):
            (tmp / d).mkdir()
        (tmp / "bin" / "gcloud").write_text(STUB)
        (tmp / "bin" / "gcloud").chmod(0o755)
        work = tmp / "work"
        (work / ".repos-src").symlink_to(ROOT)
        (tmp / "stub" / "list.json").write_text(json.dumps(live if live is not None else []))
        for fn, content in (files or {}).items():
            (work / fn).write_text(content if isinstance(content, str) else json.dumps(content))
        e = dict(os.environ)
        e.update({"PATH": f"{tmp / 'bin'}:{Path(sys.executable).parent}:{e['PATH']}", "STUB_DIR": str(tmp / "stub"),
                  "RUNNER_TEMP": str(work), "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"),
                  "PROJECT_ID": PROJECT, "REGISTER": "repos.yaml", "SERVICE_ACCOUNT": ADMIN, "REPORT_ONLY": "false"})
        e.update(env or {})
        if step(name) is None:
            return {"rc": -1, "out": f"step '{name}' not found in {WORKFLOW}", "stdout": "", "stderr": "", "calls": [],
                    "summary": "", "files": {}}
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body(name)],
                           capture_output=True, text=True, env=e, cwd=work)
        log = tmp / "stub" / "calls.log"
        calls = [l.split(SEP)[:-1] for l in log.read_text().splitlines()] if log.exists() else []
        summ = (tmp / "summary.md").read_text() if (tmp / "summary.md").exists() else ""
        return {"rc": p.returncode, "out": p.stdout + p.stderr, "stdout": p.stdout, "stderr": p.stderr,
                "calls": calls, "summary": summ,
                "files": {x.name: x.read_text() for x in work.iterdir() if x.is_file()}}


def acct(name, desc=None, display=None, project=PROJECT):
    a = {"email": f"{name}@{project}.iam.gserviceaccount.com"}
    if desc is not None:
        a["description"] = desc
    if display is not None:
        a["displayName"] = display
    return a


def act(action, details):
    return {"feature": "service-accounts", "repo": None, "action": action, "details": details}


MODE_REG = (FIX / "register-mode.yaml").read_text()
OFF_REG = (FIX / "register-off.yaml").read_text()
OWNED = ["ledger-worker-deployer", "ledger-worker-run", "payments-api-deployer", "payments-api-run"]
DEP_D = "CI deployer for payments-api only (owner: payments team, 2026-12-16)"
WARN_OFF = "::warning::%s is marked [project-owned] but the register cannot be read or does not set defaults.accounts: project-owned"
WARN_UNREG = ("::warning::%s is marked [project-owned] but the register does not list it: add it to the "
              "register, or have a person delete it")


def wiring():
    inputs = DOC[True]["workflow_call"]["inputs"] if True in DOC else DOC["on"]["workflow_call"]["inputs"]
    ro = inputs.get("report_only")
    check("input report_only: boolean, default false, not required",
          ro is not None and ro.get("type") == "boolean" and ro.get("default") is False and not ro.get("required"), ro)
    check("the job limit stays 30 minutes", DOC["jobs"]["service-accounts"]["timeout-minutes"] == 30)
    steps = [s.get("name") for s in STEPS]
    check("the last step is 'Fail on a finding (report_only)'", steps[-1] == LAST, steps)
    for n in (APPLY, LAST):
        s = step(n)
        check(f"'{n}' has an if on report_only", s is not None and "report_only" in str(s.get("if", "")), s and s.get("if"))
    check("Apply is skipped by report_only, the last step runs only with it",
          (step(APPLY) or {}).get("if") == "${{ !inputs.report_only }}"
          and (step(LAST) or {}).get("if") == "${{ inputs.report_only }}", (step(APPLY) or {}).get("if"))
    for n in (FETCH, PLAN):
        check(f"'{n}' runs no inline python (the caller's checkout would reach sys.path)",
              "python3 -c" not in body(n) and "python -c" not in body(n) and "python3 -" not in body(n).replace(".repos-src", ""),
              body(n)[:200])
    for s in STEPS:
        r = s.get("run")
        check(f"no expression inside the run block of '{s.get('name')}'", r is None or "${{" not in r, r)
    for n in (FETCH, PLAN, REPORT):
        env = (step(n) or {}).get("env", {})
        check(f"'{n}' gets REPORT_ONLY through env", "REPORT_ONLY" in env, env)
    check("'Fetch live state' gets the workflow's own account through env", "SERVICE_ACCOUNT" in (step(FETCH) or {}).get("env", {}))


def fetch_cases():
    live = [acct("repo-admin", "admin"), acct("payments-api-run", MK + "x", "Pay"), acct("bare"),
            acct("foreign", "d", "D", project="another-proj")]
    # off: today's command and today's state shape (every account of the list)
    r = run_step(FETCH, {"repos.yaml": OFF_REG}, live=live)
    state = json.loads(r["files"].get("state.json", "null") or "null")
    check("fetch off: rc 0", r["rc"] == 0, r["out"])
    check("fetch off: today's one command", r["calls"] == [["gcloud", "iam", "service-accounts", "list",
                                                            f"--project={PROJECT}", "--format=json"]], r["calls"])
    check("fetch off: today's state shape, every listed account",
          state == {"service_accounts": [
              {"name": "repo-admin", "description": "admin", "display_name": ""},
              {"name": "payments-api-run", "description": MK + "x", "display_name": "Pay"},
              {"name": "bare", "description": "", "display_name": ""},
              {"name": "foreign", "description": "d", "display_name": "D"}]}, state)
    check("fetch off: a normal run is silent about a marked account", "::warning" not in r["out"], r["out"])
    check("fetch off: today's progress line", "live state written: 4 service account(s)" in r["out"], r["out"])
    r = run_step(FETCH, {"repos.yaml": "{ not: [yaml"}, live=live)
    check("fetch, register unreadable: counts as off", r["rc"] == 0 and len(r["calls"]) == 1, r["out"])

    # on: the account list through repos_wait, this project only, must hold the workflow's own account
    r = run_step(FETCH, {"repos.yaml": MODE_REG}, live=live)
    state = json.loads(r["files"].get("state.json", "null") or "null")
    check("fetch mode: rc 0, one list call", r["rc"] == 0 and len(r["calls"]) == 1, (r["rc"], r["out"]))
    check("fetch mode: state.json holds this project's accounts only, today's shape",
          state == {"service_accounts": [
              {"name": "repo-admin", "description": "admin", "display_name": ""},
              {"name": "payments-api-run", "description": MK + "x", "display_name": "Pay"},
              {"name": "bare", "description": "", "display_name": ""}]}, state)
    r = run_step(FETCH, {"repos.yaml": MODE_REG}, live=[acct("bare")])
    check("fetch mode: a list without the workflow's own account fails",
          r["rc"] == 1 and f"error: register: the live account list of {PROJECT} does not hold {ADMIN}: the read cannot be trusted"
          in r["out"], (r["rc"], r["out"]))
    r = run_step(FETCH, {"repos.yaml": MODE_REG}, live=[acct("bare")], env={"LIST_FAIL": "ERROR: denied"})
    check("fetch mode: a refused list fails with Google's text, one call",
          r["rc"] == 1 and "gcloud iam service-accounts list failed" in r["out"] and "denied" in r["out"] and len(r["calls"]) == 1, r["out"])

    # 23: report_only without the mode warns once per marked account; exit code unchanged
    r = run_step(FETCH, {"repos.yaml": OFF_REG}, live=live, env={"REPORT_ONLY": "true"})
    check("fetch off + report_only + a marked account: one warning, rc 0",
          r["rc"] == 0 and r["out"].count("::warning") == 1 and WARN_OFF % "payments-api-run" in r["out"], r["out"])
    r = run_step(FETCH, {"repos.yaml": "{ not: [yaml"}, live=live, env={"REPORT_ONLY": "true"})
    check("fetch report_only, register unreadable: the warning still shows", WARN_OFF % "payments-api-run" in r["out"] and r["rc"] == 0, r["out"])
    r = run_step(FETCH, {"repos.yaml": MODE_REG}, live=live, env={"REPORT_ONLY": "true"})
    check("fetch mode + report_only: no such warning (the plan reports it)", "::warning" not in r["out"], r["out"])
    r = run_step(FETCH, {"repos.yaml": OFF_REG}, live=[acct("repo-admin", "admin")], env={"REPORT_ONLY": "true"})
    check("fetch off + report_only, nothing marked: silent", "::warning" not in r["out"], r["out"])


def plan_cases():
    r = run_step(PLAN, {"repos.yaml": MODE_REG, "state.json": {"service_accounts": []}})
    owned = json.loads(r["files"].get("owned.json", "null") or "null")
    plan = json.loads(r["files"].get("plan.json", "null") or "null")
    check("plan mode: rc 0", r["rc"] == 0, r["out"])
    check("plan mode: owned.json is the sorted names of every cloud_run, from the register", owned == {"names": OWNED}, owned)
    check("plan mode: four creates with the marker", plan is not None and len(plan) == 4 and
          all(a["action"] == "create-service-account" and a["details"]["description"].startswith(MK) for a in plan), plan)
    r = run_step(PLAN, {"repos.yaml": OFF_REG, "state.json": json.loads((FIX / "state-off.json").read_text())})
    check("plan off: owned.json is {}", json.loads(r["files"].get("owned.json", "null") or "null") == {}, r["files"].get("owned.json"))
    check("plan off: today's plan", json.loads(r["files"].get("plan.json", "null") or "null") ==
          json.loads((FIX / "off-expected.json").read_text()), r["out"])
    r = run_step(PLAN, {"repos.yaml": MODE_REG, "state.json": {"service_accounts": []}}, env={"REPORT_ONLY": "true"})
    plan = json.loads(r["files"].get("plan.json", "null") or "null")
    check("plan report_only: drift only, never a write verb",
          r["rc"] == 0 and plan and all(a["action"] == "drift" for a in plan), (r["rc"], plan))
    r = run_step(PLAN, {"repos.yaml": MODE_REG, "state.json": {"service_accounts": [{"name": "payments-api-run", "description": "plain", "display_name": ""}]}})
    check("plan mode: an unmarked account refuses, no plan written to a usable end",
          r["rc"] != 0 and "is not marked [project-owned]" in r["out"], (r["rc"], r["out"]))


def report_cases():
    plan = [act("in-sync", {}), act("drift", {"would": "create-service-account", "name": "a-bbbb-deployer"}),
            act("unregistered-account", {"service_account": "zeta-aaaa-run", "description": MK + "z"}),
            act("unregistered-account", {"service_account": "alpha-aaaa-run", "description": MK + "a"})]
    st = {"service_accounts": [{"name": n, "description": "", "display_name": ""} for n in ("a", "b", "c", "d", "e")]}
    files = {"repos.yaml": MODE_REG, "plan.json": plan, "state.json": st}
    r = run_step(REPORT, files)
    first = r["summary"].splitlines()[2] if len(r["summary"].splitlines()) > 2 else ""
    check("report normal: today's first line, N is the register's entries", first == "Examined **4** service account(s); **4** plan entr(ies).", r["summary"])
    check("report: a warning per unregistered account, in plan order, rc 0",
          r["rc"] == 0 and [l for l in r["out"].splitlines() if l.startswith("::warning")] ==
          [WARN_UNREG % "zeta-aaaa-run", WARN_UNREG % "alpha-aaaa-run"], r["out"])
    r = run_step(REPORT, files, env={"REPORT_ONLY": "true"})
    first = r["summary"].splitlines()[2] if len(r["summary"].splitlines()) > 2 else ""
    check("report_only: the replaced first line, N registered, M live, D differences, X extra",
          first == "Examined **4** registered and **5** live service account(s); report_only: **1** difference(s), **2** extra.",
          r["summary"])
    check("report_only: the table follows as today", "| action | details |" in r["summary"] and "| drift |" in r["summary"], r["summary"])
    r = run_step(REPORT, {"repos.yaml": OFF_REG, "plan.json": json.loads((FIX / "off-expected.json").read_text()), "state.json": st})
    check("report off: unchanged line and no warning", (r["summary"].splitlines() + ["", "", ""])[2] == "Examined **2** service account(s); **2** plan entr(ies)."
          and "::warning" not in r["out"], (r["summary"], r["out"]))
    # one account with a description and a display name that both differ counts as 2 differences
    two = [act("drift", {"would": "update-service-account", "name": "x-aaaa-run", "field": "description"}),
           act("drift", {"would": "update-service-account", "name": "x-aaaa-run", "field": "display_name"})]
    r = run_step(REPORT, {"repos.yaml": MODE_REG, "plan.json": two, "state.json": st}, env={"REPORT_ONLY": "true"})
    check("report_only: two drift entries of one account are 2 differences", "**2** difference(s), **0** extra." in r["summary"], r["summary"])


def apply_cases():
    mk = lambda n, d=None: act("create-service-account", {"name": n, "display_name": n, "description": d if d is not None else MK + "x"})
    upd = lambda n, f, to: act("update-service-account", {"name": n, "field": f, "from": "o", "to": to})
    owned = {"names": OWNED}
    bad_today = "refusing %d write(s) on a service account that is not a <deployable>-deployer; nothing applied"
    bad_owned = ("::error::refusing %d write(s) on an account the register does not own, or with a description "
                 "that lacks the marker; nothing applied")

    plan = [mk("payments-api-run"), mk("payments-api-deployer"), upd("ledger-worker-run", "description", MK + "new"),
            upd("ledger-worker-deployer", "display_name", "Plain display name"), act("in-sync", {})]
    r = run_step(APPLY, {"plan.json": plan, "owned.json": owned})
    check("apply with owned.json: marked writes on owned names pass, in order, display name needs no marker",
          r["rc"] == 0 and [c[1:4] for c in r["calls"]] == [["iam", "service-accounts", "create"], ["iam", "service-accounts", "create"],
                                                          ["iam", "service-accounts", "update"], ["iam", "service-accounts", "update"]],
          (r["rc"], r["out"], r["calls"]))
    check("apply: the marked description reaches gcloud as one argument",
          ["--description=" + MK + "x"] == [a for a in (r["calls"] or [[]])[0] if a.startswith("--description")], r["calls"][:1])
    for label, p, n in (("a name outside owned.json", [mk("payments-api-deployer"), mk("other-aaaa-deployer")], 1),
                        ("a -run name outside owned.json", [mk("other-aaaa-run")], 1),
                        ("a create without the marker", [mk("payments-api-run"), mk("payments-api-deployer", "no marker")], 1),
                        ("an update of the description without the marker", [upd("payments-api-run", "description", "plain")], 1),
                        ("two bad writes", [mk("other-aaaa-run"), mk("payments-api-run", "plain"), mk("payments-api-deployer")], 2)):
        r = run_step(APPLY, {"plan.json": p, "owned.json": owned})
        check(f"apply refuses the whole plan: {label}", r["rc"] != 0 and r["calls"] == [] and bad_owned % n in r["out"], (r["rc"], r["calls"], r["out"]))
    # no file, or no names in it: today's check decides, today's message
    for label, files in (("no owned.json", {}), ("owned.json {}", {"owned.json": {}})):
        r = run_step(APPLY, dict({"plan.json": [mk("payments-api-run")]}, **files))
        check(f"apply, {label}: a -run write is refused with today's text",
              r["rc"] != 0 and r["calls"] == [] and "::error::" + bad_today % 1 in r["out"], (r["rc"], r["out"]))
        r = run_step(APPLY, dict({"plan.json": [mk("payments-api-deployer", DEP_D)]}, **files))
        check(f"apply, {label}: a -deployer write passes without the marker", r["rc"] == 0 and len(r["calls"]) == 1, (r["rc"], r["out"]))
    # M5: a file that is there but unreadable is an error, never "off"
    for label, content in (("not JSON", "{broken"), ("empty", ""), ("a list", "[]"), ("names is a string", {"names": "payments-api-run"})):
        r = run_step(APPLY, {"plan.json": [mk("payments-api-deployer", DEP_D)], "owned.json": content})
        check(f"M5 apply: owned.json {label} stops the run, no write",
              r["rc"] != 0 and r["calls"] == [] and "owned.json cannot be read" in r["out"], (r["rc"], r["calls"], r["out"]))


def owned_and_poison_cases():
    # review S3: owned.json comes from the register, not from the plan: with every account already there
    # the plan holds no create, and the four names must still be written
    synced = {"service_accounts": [
        {"name": "payments-api-run", "description": MK + "Cloud Run runtime identity of payments-api (owner: payments team, 2026-12-16)", "display_name": ""},
        {"name": "payments-api-deployer", "description": MK + DEP_D, "display_name": ""},
        {"name": "ledger-worker-run", "description": MK + "Cloud Run runtime identity of ledger-worker (owner: payments team, 2026-12-16)", "display_name": ""},
        {"name": "ledger-worker-deployer", "description": MK + "CI deployer for ledger-worker only (owner: payments team, 2026-12-16)", "display_name": ""}]}
    r = run_step(PLAN, {"repos.yaml": MODE_REG, "state.json": synced})
    plan = json.loads(r["files"].get("plan.json", "null") or "null")
    check("plan mode, accounts exist: no create in the plan", r["rc"] == 0 and plan and all(a["action"] != "create-service-account" for a in plan), (r["rc"], plan))
    check("plan mode, accounts exist: owned.json still holds the four names (from the register, not the plan)",
          json.loads(r["files"].get("owned.json", "null") or "null") == {"names": OWNED}, r["files"].get("owned.json"))

    # review M6: the marker's trailing space counts: "[project-owned]x" is not marked, so no warning
    r = run_step(FETCH, {"repos.yaml": OFF_REG}, live=[acct("repo-admin", "admin"), acct("no-space-aaaa-run", "[project-owned]x")],
                 env={"REPORT_ONLY": "true"})
    check("fetch off + report_only: a description without the marker's space is not marked", r["rc"] == 0 and "::warning" not in r["out"], r["out"])

    # review S2: a root file named like a standard module in the caller's checkout changes nothing, in both layouts
    poison = {n: 'raise RuntimeError("the caller\'s file was imported")\n' for n in ("json.py", "argparse.py", "pathlib.py", "re.py")}
    live = [acct("repo-admin", "admin"), acct("payments-api-run", MK + "x", "Pay")]
    cases = (("fetch off", FETCH, {"repos.yaml": OFF_REG}, {"REPORT_ONLY": "true"}),
             ("fetch mode", FETCH, {"repos.yaml": MODE_REG}, {}),
             ("plan off", PLAN, {"repos.yaml": OFF_REG, "state.json": json.loads((FIX / "state-off.json").read_text())}, {}),
             ("plan mode", PLAN, {"repos.yaml": MODE_REG, "state.json": {"service_accounts": []}}, {}))
    for label, name, files, env in cases:
        clean = run_step(name, files, env=env, live=live)
        dirty = run_step(name, dict(files, **poison), env=env, live=live)
        keep = lambda x: {k: v for k, v in x["files"].items() if k in ("state.json", "plan.json", "owned.json")}
        check(f"poisoned root files, {label}: the clean run succeeds", clean["rc"] == 0 and keep(clean), clean["out"])
        check(f"poisoned root files, {label}: same rc, same files, same gcloud calls, same output",
              dirty["rc"] == clean["rc"] and keep(dirty) == keep(clean) and dirty["calls"] == clean["calls"]
              and dirty["out"] == clean["out"], (dirty["rc"], dirty["out"][-300:]))


def last_cases():
    ins = act("in-sync", {})
    dr = act("drift", {"would": "create-service-account", "name": "a-bbbb-deployer"})
    un = act("unregistered-account", {"service_account": "z-aaaa-run", "description": MK})
    r = run_step(LAST, {"plan.json": [ins, ins]})
    check("last step: nothing found, rc 0", r["rc"] == 0 and "::error" not in r["out"], r["out"])
    r = run_step(LAST, {"plan.json": [dr, dr, un, ins]})
    check("last step: findings, rc 1, D and X in the message", r["rc"] == 1 and "::error::report_only: 2 difference(s), 1 extra" in r["out"], (r["rc"], r["out"]))
    r = run_step(LAST, {"plan.json": [un]})
    check("last step: an extra account alone fails", r["rc"] == 1 and "::error::report_only: 0 difference(s), 1 extra" in r["out"], r["out"])
    r = run_step(LAST, {"plan.json": [dr]})
    check("last step: a drift alone fails", r["rc"] == 1 and "::error::report_only: 1 difference(s), 0 extra" in r["out"], r["out"])
    r = run_step(LAST, {"plan.json": []})
    check("last step: an empty plan, rc 0", r["rc"] == 0, r["out"])


TESTER = "payments-api-tester"
OLD_TESTER = "ledger-worker-tester"
TD = "Test sign-in account of payments-api (standard kind test_signin; derived by the register, do not edit)"
WARN_RETIRED = "::warning::%s is retired and still exists: have a person delete it, then remove test_signin from the register"


def tester_reg():
    """MODE_REG with a live tester on payments-api and a retired one on ledger-worker."""
    reg = yaml.safe_load(MODE_REG)
    for r in reg["repos"]:
        for d in r.get("deploys") or []:
            ts = {"repo": "project", "environment": "e2e"}
            if d["cloud_run"] == "ledger-worker":
                ts["retire"] = True
            d.update(env_secret=True, test_signin=ts)
    return yaml.safe_dump(reg, sort_keys=False)


def tester_cases():
    reg = tester_reg()
    st = {"service_accounts": [{"name": OLD_TESTER, "description": MK + "old", "display_name": ""}]}
    r = run_step(PLAN, {"repos.yaml": reg, "state.json": st})
    owned = json.loads(r["files"].get("owned.json", "null") or "null")
    plan = json.loads(r["files"].get("plan.json", "null") or "null") or []
    check("tester plan: owned.json holds the live tester and not the retired one",
          r["rc"] == 0 and owned == {"names": sorted(OWNED + [TESTER])}, (r["out"], owned))
    check("tester plan: a create for the live one, retired-account for the other",
          [a["details"]["name"] for a in plan if a["action"] == "create-service-account"][-1:] == [TESTER]
          and plan[-1:] == [act("retired-account", {"service_account": OLD_TESTER, "description": MK + "old"})], plan)
    r2 = run_step(APPLY, {"plan.json": plan, "owned.json": owned})
    check("tester apply: the planned writes pass the second check, the retired account gets none",
          r2["rc"] == 0 and len(r2["calls"]) == 5 and r2["calls"][-1][4] == TESTER
          and not any(OLD_TESTER in a for c in r2["calls"] for a in c), (r2["rc"], r2["out"], r2["calls"]))
    create = act("create-service-account", {"name": OLD_TESTER, "display_name": OLD_TESTER, "description": MK + "x"})
    r2 = run_step(APPLY, {"plan.json": [create], "owned.json": owned})
    check("tester apply: a write on a retired tester is refused, nothing applied",
          r2["rc"] != 0 and r2["calls"] == [] and "an account the register does not own" in r2["out"], (r2["rc"], r2["out"]))

    ret = act("retired-account", {"service_account": OLD_TESTER, "description": MK + "old"})
    files = {"repos.yaml": reg, "plan.json": [act("in-sync", {}), ret], "state.json": st}
    for ro, first in (("false", "Examined **6** service account(s); **2** plan entr(ies)."),
                      ("true", "Examined **6** registered and **1** live service account(s); report_only: **0** difference(s), **0** extra.")):
        r = run_step(REPORT, files, env={"REPORT_ONLY": ro})
        check(f"tester report (report_only={ro}): N counts the listed and the test_signin entries, live or retired",
              r["rc"] == 0 and (r["summary"].splitlines() + ["", "", ""])[2] == first, (r["out"], r["summary"]))
        check(f"tester report (report_only={ro}): one retired warning",
              [l for l in r["out"].splitlines() if l.startswith("::warning")] == [WARN_RETIRED % OLD_TESTER], r["out"])
    r = run_step(LAST, {"plan.json": [ret]})
    check("tester last step: a retired account alone is not a finding", r["rc"] == 0 and "::error" not in r["out"], r["out"])


STARTER = "nightly-sweep-invoker"
SD = "Starter account of Cloud Run job nightly-sweep (standard kind starter; derived by the register, do not edit)"


def starter_reg():
    """MODE_REG with one Cloud Run job that has a starter, on payments-api."""
    reg = yaml.safe_load(MODE_REG)
    reg["repos"][0]["deploys"].append({"cloud_run_job": "nightly-sweep", "region": "europe-west1",
                                       "runs_as": "payments-api", "starter": {"attached_by": ["payments-api-run"]}})
    return yaml.safe_dump(reg, sort_keys=False)


def starter_cases():
    reg = starter_reg()
    st = {"service_accounts": []}
    r = run_step(PLAN, {"repos.yaml": reg, "state.json": st})
    owned = json.loads(r["files"].get("owned.json", "null") or "null")
    plan = json.loads(r["files"].get("plan.json", "null") or "null") or []
    check("starter plan: owned.json holds the derived starter",
          r["rc"] == 0 and owned == {"names": sorted(OWNED + [STARTER])}, (r["out"], owned))
    r2 = run_step(APPLY, {"plan.json": plan, "owned.json": owned})
    made = [c for c in r2["calls"] if c[4] == STARTER]
    check("starter apply: the second check lets it through; created marked, with its own name as display name",
          r2["rc"] == 0 and made == [["gcloud", "iam", "service-accounts", "create", STARTER,
                                      f"--project={PROJECT}", f"--display-name={STARTER}", f"--description={MK}{SD}",
                                      "--quiet"]], (r2["rc"], r2["out"], r2["calls"]))
    for ro, first in (("false", "Examined **5** service account(s); **1** plan entr(ies)."),
                      ("true", "Examined **5** registered and **0** live service account(s); report_only: **0** difference(s), **0** extra.")):
        r = run_step(REPORT, {"repos.yaml": reg, "plan.json": [act("in-sync", {})], "state.json": st}, env={"REPORT_ONLY": ro})
        check(f"starter report (report_only={ro}): N counts the derived starter",
              r["rc"] == 0 and (r["summary"].splitlines() + ["", "", ""])[2] == first, (r["out"], r["summary"]))


def main():
    wiring()
    for fn in (fetch_cases, plan_cases, report_cases, apply_cases, last_cases, owned_and_poison_cases,
               tester_cases, starter_cases):
        try:
            fn()
        except (SystemExit, Exception) as e:
            check(fn.__name__, False, str(e))
    print(f"repos_sa_step: {RAN} checks, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
