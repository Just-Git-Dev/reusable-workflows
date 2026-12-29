#!/usr/bin/env python3
"""F7 (scripts/repos_deploy_plan.py, .github/workflows/repos-deploy-scope.yml) in the mode `accounts: project-owned` and
with `report_only` (docs/repos-deploy-scope.md "In the mode", docs/repos-register.md 12.4, 12.5, 12.8 and cases 11 to 22).

Two halves. The planner is run as a command on a register and a state. The workflow's `run:` bodies are taken from the YAML
as shipped and run under `bash -eo pipefail` in a scratch dir with a stub `gcloud` (it logs argv, answers the list, the
policies and the services from files) and the repo linked as `.repos-src`. REPOS_RETRY_SLEEP_SECONDS=0 here.
Names are invented. W2C_ROOT=<dir> runs the suite against another checkout (the red run against the unchanged files).

Usage:  python3 tests/run_repos_mode_deploy_tests.py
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

ROOT = Path(os.environ.get("W2C_ROOT") or Path(__file__).resolve().parent.parent)
FIX = Path(__file__).resolve().parent / "fixtures-mode-access"
SEP = "\x1f"
PROJECT = "example-proj"
DOM = f"{PROJECT}.iam.gserviceaccount.com"
ADMIN = f"repo-admin@{DOM}"
MK = "[project-owned] "
FAILURES = []
RAN = 0

STUB = """#!/bin/bash
{ printf '%s\\x1f' "$(basename "$0")" "$@"; echo; } >> "$STUB_DIR/calls.log"
k="$1 $2 $3"
if [ "$k" = "iam service-accounts list" ]; then
  [ -n "${LIST_FAIL:-}" ] && { echo "$LIST_FAIL" >&2; exit 1; }
  cat "$STUB_DIR/list.json"
elif [ "$k" = "iam service-accounts get-iam-policy" ]; then
  n="${4%%@*}"
  [ -n "${POL_DENIED:-}" ] && { echo "ERROR: (gcloud.iam.service-accounts.get-iam-policy) PERMISSION_DENIED: Permission 'iam.serviceAccounts.getIamPolicy' denied on resource (or it may not exist)." >&2; exit 1; }
  [ -n "${POL_FAIL:-}" ] && { echo "ERROR: NOT_FOUND: Service account $n not found" >&2; exit 1; }
  if [ -f "$STUB_DIR/pol-$n.json" ]; then cat "$STUB_DIR/pol-$n.json"; else echo '{"etag": "e"}'; fi
elif [ "$k" = "run services describe" ]; then
  if [ "${DESCRIBE_ANSWER:-}" = "empty" ]; then exit 0; fi
  if [ "${DESCRIBE_ANSWER:-}" = "proxy" ]; then echo "404: Not Found" >&2; exit 1; fi
  if [ "${DESCRIBE_ANSWER:-}" = "denied" ]; then echo "ERROR: Permission denied on resource" >&2; exit 1; fi
  if [ "${DESCRIBE_ANSWER:-}" = "appear" ]; then
    n=$(cat "$STUB_DIR/describe.count" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB_DIR/describe.count"
    if [ "$n" -ge 2 ]; then echo '{"name": "x"}'; exit 0; fi
  fi
  if [ "${DESCRIBE_ANSWER:-}" = "late" ]; then
    n=$(cat "$STUB_DIR/describe.count" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB_DIR/describe.count"
    if [ "$n" -ge 1 ]; then echo '{"name": "x"}'; exit 0; fi
  fi
  if [ -f "$STUB_DIR/svc-$4.json" ]; then echo '{}'; else echo "ERROR: Cannot find service [$4]" >&2; exit 1; fi
elif [ "$k" = "run services get-iam-policy" ]; then
  if [ -f "$STUB_DIR/svcpol-$4.json" ]; then cat "$STUB_DIR/svcpol-$4.json"; else echo '{"etag": "e"}'; fi
elif [ "$k" = "run jobs describe" ]; then
  [ -n "${JOB_DENIED:-}" ] && { echo "ERROR: (gcloud.run.jobs.describe) PERMISSION_DENIED: Permission 'run.jobs.get' denied" >&2; exit 1; }
  [ -n "${JOB_ERR:-}" ] && { echo "$JOB_ERR" >&2; exit 1; }
  if [ -f "$STUB_DIR/job-$4.json" ]; then cat "$STUB_DIR/job-$4.json"; else echo "ERROR: (gcloud.run.jobs.describe) Cannot find job [$4]" >&2; exit 1; fi
elif [ "$k" = "run jobs add-iam-policy-binding" ]; then
  n=$(cat "$STUB_DIR/jobbind.count" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB_DIR/jobbind.count"
  if [ "$n" -le "${JOB_BIND_FAIL_N:-0}" ]; then
    echo "ERROR: Service account nightly-sweep-invoker@example-proj.iam.gserviceaccount.com does not exist." >&2; exit 1
  fi
elif [ "$k" = "run jobs get-iam-policy" ]; then
  if [ -f "$STUB_DIR/jobpol-$4.json" ]; then cat "$STUB_DIR/jobpol-$4.json"; else echo '{"etag": "e"}'; fi
elif [ "$k" = "artifacts repositories get-iam-policy" ]; then
  if [ -f "$STUB_DIR/gar-$4.json" ]; then cat "$STUB_DIR/gar-$4.json"; else echo '{"etag": "e"}'; fi
elif [ "$1 $2" = "run deploy" ]; then
  n=$(cat "$STUB_DIR/deploy.count" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB_DIR/deploy.count"
  if [ "$n" -le "${DEPLOY_FAIL_N:-0}" ]; then echo "ERROR: Permission 'iam.serviceaccounts.actAs' denied on service account x" >&2; exit 1; fi
fi
exit 0
"""


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {str(detail)[:700]}")


class Workflow:
    def __init__(self):
        self.doc = yaml.safe_load((ROOT / ".github" / "workflows" / "repos-deploy-scope.yml").read_text())
        self.job = self.doc["jobs"]["deploy-scope"]
        self.steps = self.job["steps"]

    def step(self, name):
        return next((s for s in self.steps if s.get("name") == name), None)

    def run(self, name, files=None, env=None, live=None, stubs=None):
        s = self.step(name)
        if s is None:
            return {"rc": -1, "out": f"step '{name}' not found", "calls": [], "summary": "", "files": {}}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for d in ("bin", "stub", "work"):
                (tmp / d).mkdir()
            (tmp / "bin" / "gcloud").write_text(STUB)
            (tmp / "bin" / "gcloud").chmod(0o755)
            work = tmp / "work"
            (work / ".repos-src").symlink_to(ROOT)
            (tmp / "stub" / "list.json").write_text(json.dumps(live if live is not None else []))
            for fn, content in (stubs or {}).items():
                (tmp / "stub" / fn).write_text(content if isinstance(content, str) else json.dumps(content))
            for fn, content in (files or {}).items():
                (work / fn).write_text(content if isinstance(content, str) else json.dumps(content))
            e = dict(os.environ)
            e.update({"PATH": f"{tmp / 'bin'}:{Path(sys.executable).parent}:{e['PATH']}", "STUB_DIR": str(tmp / "stub"),
                      "RUNNER_TEMP": str(work), "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"),
                      "PROJECT_ID": PROJECT, "REGISTER": "repos.yaml", "SERVICE_ACCOUNT": ADMIN,
                      "REPO_ADMIN_SA_EMAIL": ADMIN, "REPORT_ONLY": "false", "REPOS_RETRY_SLEEP_SECONDS": "0",
                      "PLACEHOLDER_IMAGE": "example.invalid/hello"})
            e.update(env or {})
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", s["run"]],
                               capture_output=True, text=True, env=e, cwd=work)
            log = tmp / "stub" / "calls.log"
            calls = [l.split(SEP)[:-1] for l in log.read_text().splitlines()] if log.exists() else []
            summ = (tmp / "summary.md").read_text() if (tmp / "summary.md").exists() else ""
            return {"rc": p.returncode, "out": p.stdout + p.stderr, "calls": calls, "summary": summ,
                    "files": {x.name: x.read_text() for x in work.iterdir() if x.is_file()}}


def acct(name, desc=None):
    a = {"email": f"{name}@{DOM}"}
    if desc is not None:
        a["description"] = desc
    return a


def m(name):
    return f"serviceAccount:{name}@{DOM}"


MODE_REG = (FIX / "deploy-register.yaml").read_text()
OFF_REG = (FIX / "deploy-off-register.yaml").read_text()
PAY, LED = "payments-api", "ledger-worker"
ADM_M, SH_M = m("repo-admin"), m("shared-releaser")
LIVE = [acct(f"{d}-{k}", MK + "x") for d in (PAY, LED) for k in ("run", "deployer")] + \
       [acct("repo-admin", "the admin"), acct("shared-releaser", "x")]


def reg(f=None):
    r = yaml.safe_load(MODE_REG)
    if f:
        f(r)
    return yaml.safe_dump(r)


def accounts(desc=None, missing=(), unmarked=()):
    out = {}
    for n in ("payments-api-run", "payments-api-deployer", "ledger-worker-run", "ledger-worker-deployer", "shared-releaser"):
        if n in missing:
            out[n] = {"exists": False}
            continue
        d = "x" if n == "shared-releaser" or n in unmarked else MK + "x"
        out[n] = {"exists": True, "description": d}
        if n.endswith("-run"):
            out[n]["iam"] = []
    return out


def pol(role, *members):
    return {"role": role, "members": list(members)}


SAU, DEVR, INV = "roles/iam.serviceAccountUser", "roles/run.developer", "roles/run.invoker"


def finished():
    """The state after case 11 was applied: nothing is missing."""
    s = {"project_id": PROJECT, "cloud_run_services": {}, "gar_repositories": {}, "service_accounts": accounts()}
    for d in (PAY, LED):
        s["service_accounts"][f"{d}-run"]["iam"] = [pol(SAU, ADM_M, m(f"{d}-deployer"), SH_M)]
    s["cloud_run_services"][PAY] = {"iam": [pol(DEVR, m("payments-api-deployer")), pol(INV, "allUsers")]}
    s["cloud_run_services"][LED] = {"iam": [pol(DEVR, m("ledger-worker-deployer")), pol(INV, m("payments-api-run"))]}
    return s


def empty():
    s = finished()
    s["cloud_run_services"] = {}
    for d in (PAY, LED):
        s["service_accounts"][f"{d}-run"]["iam"] = []
    return s


def plan(register, state, *flags):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "r.yaml").write_text(register)
        (t / "s.json").write_text(json.dumps(state))
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "repos_deploy_plan.py"), "--feature", "deploy-scope",
                            "--register", str(t / "r.yaml"), "--state", str(t / "s.json"),
                            "--repo-admin-sa-email", ADMIN, *flags], capture_output=True, text=True, cwd=t)
    try:
        out = json.loads(p.stdout) if p.stdout.strip() else None
    except ValueError:
        out = None
    return p.returncode, out, p.stderr, p.stdout


def sig(a):
    d = a["details"]
    return (a["repo"], a["action"], d.get("resource", d.get("service", d.get("would", ""))).split("@")[0],
            d.get("role", ""), d.get("member", "").split("@")[0].replace("serviceAccount:", ""))


def planner_cases():
    # case 11: from empty, all act-as lines of both services first, then per service; three act-as lines with also_deployed_by
    rc, out, err, _ = plan(MODE_REG, empty())
    got = [sig(a) for a in out or []]
    want = [(PAY, "add-resource-binding", "payments-api-run", SAU, "repo-admin"),
            (PAY, "add-resource-binding", "payments-api-run", SAU, "payments-api-deployer"),
            (PAY, "add-resource-binding", "payments-api-run", SAU, "shared-releaser"),
            (LED, "add-resource-binding", "ledger-worker-run", SAU, "repo-admin"),
            (LED, "add-resource-binding", "ledger-worker-run", SAU, "ledger-worker-deployer"),
            (LED, "add-resource-binding", "ledger-worker-run", SAU, "shared-releaser"),
            (PAY, "create-service", PAY, "", ""),
            (PAY, "add-resource-binding", PAY, DEVR, "payments-api-deployer"),
            (PAY, "add-resource-binding", PAY, INV, "allUsers"),
            (LED, "create-service", LED, "", ""),
            (LED, "add-resource-binding", LED, DEVR, "ledger-worker-deployer"),
            (LED, "add-resource-binding", LED, INV, "payments-api-run")]
    check("11 from empty: act-as lines of all services first, then the service, developer, caller", rc == 0 and got == want, (rc, err, got))
    check("11 no needs-jgd in the mode", rc == 0 and not any(a["action"] == "needs-jgd" for a in out or []), out)
    check("11 act-as line carries the existing verb and shape",
          rc == 0 and out[0]["details"] == {"resource_type": "iam.serviceAccount", "resource": f"payments-api-run@{DOM}",
                                            "role": SAU, "member": ADM_M}, out and out[0])
    # case 12: no image_repository = no registry line and no registry read; invokers never allUsers
    check("12 no image_repository: no registry action", rc == 0 and not any(
        a["details"].get("resource_type") == "artifactregistry.repository" for a in out or []))
    check("12 invokers give one caller line per name, never allUsers", rc == 0 and [
        a for a in out if a["repo"] == LED and a["details"].get("role") == INV] and all(
        a["details"]["member"] == m("payments-api-run") for a in out if a["repo"] == LED and a["details"].get("role") == INV))
    rc2, out2, _, _ = plan(reg(lambda r: r["repos"][0]["deploys"][0].update(image_repository="europe-west1/example-repo")),
                           empty())
    gar = [a for a in out2 or [] if a["details"].get("resource_type") == "artifactregistry.repository"]
    check("12 image_repository gives the registry writer for the deployer", rc2 == 0 and len(gar) == 1 and gar[0]["details"][
        "member"] == m("payments-api-deployer"), out2)
    # case 13: unmarked / missing accounts refuse with no plan
    for label, st, text in [
        ("unmarked deployer", dict(unmarked=("payments-api-deployer",)),
         "error: payments-api: payments-api-deployer is not marked [project-owned]: F7 writes no policy for an account that F6 did not create"),
        ("unmarked runtime", dict(unmarked=("ledger-worker-run",)),
         "error: ledger-worker: ledger-worker-run is not marked [project-owned]: F7 writes no policy for an account that F6 did not create"),
        ("missing runtime", dict(missing=("payments-api-run",)),
         "error: payments-api: service account payments-api-run does not exist: run F6 (repos-service-accounts) first"),
        ("missing outside account", dict(missing=("shared-releaser",)),
         f"error: payments-api: shared-releaser does not exist in {PROJECT}: the access-provisioning side declares it (also_deployed_by of payments-api)"),
        ("missing invoker that is not a register account", None, None)]:
        if st is None:
            continue
        s = empty()
        s["service_accounts"] = accounts(**st)
        rc3, out3, err3, so3 = plan(MODE_REG, s)
        check(f"13 {label}: exit 1, no plan, the text", rc3 == 1 and so3.strip() == "" and text in err3, (rc3, err3, so3))
    # case 14: extra lines are reported after the repo's own actions, account first, then service
    s = finished()
    s["service_accounts"]["payments-api-run"]["iam"].append(pol("roles/iam.serviceAccountTokenCreator", "user:x@example.com"))
    s["cloud_run_services"][PAY]["iam"].append(pol("roles/run.admin", m("someone-else")))
    rc4, out4, err4, _ = plan(MODE_REG, s)
    extra = [a for a in out4 or [] if a["action"] == "unregistered-binding"]
    check("14 an extra line on <d>-run and one on the service: one unregistered-binding each, account first",
          rc4 == 0 and [(a["details"]["resource_type"], a["details"]["role"], a["details"]["member"]) for a in extra] == [
              ("iam.serviceAccount", "roles/iam.serviceAccountTokenCreator", "user:x@example.com"),
              ("run.service", "roles/run.admin", m("someone-else"))] and all(a["repo"] == PAY for a in extra), out4)
    check("14 the service's extra line names its region", rc4 == 0 and extra and extra[1]["details"].get("region") == "europe-west1", extra)
    check("14 a repo with an unregistered-binding gets no in-sync", rc4 == 0 and not any(
        a["action"] == "in-sync" and a["repo"] == PAY for a in out4) and any(a["action"] == "in-sync" and a["repo"] == LED for a in out4), out4)
    s = finished()
    s["service_accounts"]["ledger-worker-run"]["iam"] = []
    rc5, out5, _, _ = plan(MODE_REG, s)
    check("14 a repo whose only entry is an act-as line gets no in-sync", rc5 == 0 and [a["action"] for a in out5 if a["repo"] == LED] == [
        "add-resource-binding"] * 3 and sum(1 for a in out5 if a["repo"] == LED) == 3, out5)
    s = finished()
    s["cloud_run_services"][LED]["iam"].append(pol(INV, "allUsers"))
    rc6, out6, _, _ = plan(MODE_REG, s)
    check("14 a public service without public: true: remove-public-invoker once, not also an extra line", rc6 == 0 and sum(
        1 for a in out6 if a["action"] == "drift" and a["details"].get("would") == "remove-public-invoker") == 1 and not any(
        a["action"] == "unregistered-binding" for a in out6), out6)
    # case 19: the finished state plans no write
    rc7, out7, _, _ = plan(MODE_REG, finished())
    check("19 a second run on the finished state: only in-sync", rc7 == 0 and [a["action"] for a in out7] == ["in-sync", "in-sync"], out7)
    # report mode: the act-as lines are drift, never a write verb; --report-only turns enforce into report
    rc8, out8, _, _ = plan(MODE_REG, empty(), "--report-only")
    check("20 --report-only on an enforce register: no write verb, drift with the verb as `would`", rc8 == 0 and out8 and not any(
        a["action"] in ("create-service", "add-resource-binding") for a in out8) and all(a["action"] == "drift" for a in out8), out8)
    rc9, out9, _, _ = plan(reg(lambda r: r["defaults"].update(mode="report")), empty())
    check("11 in report mode the act-as lines are drift", rc9 == 0 and out9[0]["action"] == "drift" and out9[0]["details"]["would"] == "add-resource-binding", out9)
    # the second check before writing
    rc10, out10, _, _ = plan(MODE_REG, finished(), "--owned")
    check("owned.json: act-as members from the register, marked from the live description, invokers per service",
          rc10 == 0 and out10 == {"act_as": {"payments-api-run": {"marked": True, "members": [ADM_M, m("payments-api-deployer"), SH_M]},
                                             "ledger-worker-run": {"marked": True, "members": [ADM_M, m("ledger-worker-deployer"), SH_M]}},
                                  "invokers": {"ledger-worker": [m("payments-api-run")]}}, out10)
    s = finished()
    s["service_accounts"] = accounts(unmarked=("ledger-worker-run",))
    s["service_accounts"]["ledger-worker-run"]["iam"] = []
    rc11, out11, _, _ = plan(MODE_REG, s, "--owned")
    check("owned.json: refuses an unmarked account like the plan does", rc11 == 1, (rc11, out11))
    rc12, out12, _, _ = plan(OFF_REG, json.loads((FIX / "deploy-off-state.json").read_text()), "--owned")
    check("owned.json is {} without the mode", rc12 == 0 and out12 == {}, (rc12, out12))
    # off: today's output, saved from the unchanged planner
    rc13, out13, _, so13 = plan(OFF_REG, json.loads((FIX / "deploy-off-state.json").read_text()))
    check("off: the plan equals the one saved from the unchanged planner", rc13 == 0 and out13 == json.loads(
        (FIX / "deploy-off-plan.json").read_text()), so13[:300])
    rc14, out14, _, _ = plan(OFF_REG, json.loads((FIX / "deploy-off-state.json").read_text()), "--report-only")
    check("off + --report-only: no write verb", rc14 == 0 and not any(a["action"] in ("create-service", "add-resource-binding") for a in out14 or []), out14)
    # rules of 12.2 refuse for F7 as well
    rc15, _, err15, _ = plan(reg(lambda r: r["service_accounts"].pop()), empty())
    check("12.2 rule 7 refuses for F7 (a missing <d>-deployer)", rc15 == 1 and "ledger-worker-deployer" in err15, err15)


FETCH, PLAN, REPORT = "Fetch live state", "Plan", "Report"
APPLY, LAST = "Apply (write actions, in order)", "Fail on a finding (report_only)"


def fetch_stubs(extra=None):
    s = {f"svc-{PAY}.json": {}, f"svc-{LED}.json": {}}
    s.update(extra or {})
    return s


def step_cases():
    wf = Workflow()
    check("timeout-minutes is 60", wf.job.get("timeout-minutes") == 60, wf.job.get("timeout-minutes"))
    bad = [(s.get("name"), l) for s in wf.steps for l in (s.get("run") or "").splitlines() if re.search(r"python3 (-c|-)(\s|$)", l)]
    check("every inline python3 - and python3 -c runs with -I", not bad, bad)
    check("the fetch step is a python3 -I - heredoc", "python3 -I - <<" in (wf.step(FETCH) or {}).get("run", ""))
    inputs = wf.doc[True]["workflow_call"]["inputs"] if True in wf.doc else wf.doc["on"]["workflow_call"]["inputs"]
    check("report_only is a boolean input, default false", inputs.get("report_only", {}).get("type") == "boolean"
          and inputs["report_only"].get("default") is False, inputs.get("report_only"))
    check("Apply is skipped with report_only", "report_only" in str((wf.step(APPLY) or {}).get("if", "")), (wf.step(APPLY) or {}).get("if"))
    check("the last step runs only with report_only", "inputs.report_only" in str((wf.step(LAST) or {}).get("if", "")))

    # fetch, in the mode
    pols = {"pol-payments-api-run.json": {"etag": "e", "bindings": [pol(SAU, ADM_M)]}, "pol-ledger-worker-run.json": {"etag": "e"}}
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs(pols))
    st = json.loads(r["files"].get("state.json") or "{}")
    lists = [c for c in r["calls"] if c[1:4] == ["iam", "service-accounts", "list"]]
    check("fetch in the mode: rc 0, state.json written", r["rc"] == 0 and st, r["out"])
    check("fetch in the mode: one account list, no describe per account", len(lists) == 1 and not any(
        c[1:4] == ["iam", "service-accounts", "describe"] for c in r["calls"]), r["calls"])
    sas = st.get("service_accounts") or {}
    check("fetch in the mode: every account the register names has exists and description",
          set(sas) == {"payments-api-run", "payments-api-deployer", "ledger-worker-run", "ledger-worker-deployer", "shared-releaser"}
          and all(v.get("exists") is True for v in sas.values()) and sas["payments-api-run"]["description"] == MK + "x"
          and sas["shared-releaser"]["description"] == "x", sas)
    check("fetch in the mode: iam only for <d>-run", sas.get("payments-api-run", {}).get("iam") == [{"role": SAU, "members": [ADM_M]}]
          and "iam" not in sas.get("payments-api-deployer", {}) and sas.get("ledger-worker-run", {}).get("iam") == [], sas)
    check("fetch in the mode: the service policies are read", st.get("cloud_run_services", {}).get(PAY) == {"iam": []}, st)
    # a missing account in a normal run: waits, one list per try, then fails with propagation
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=[a for a in LIVE if "ledger-worker-run@" not in a["email"]], stubs=fetch_stubs())
    check("17 fetch: a missing account is waited for (22 reads) and ends with the propagation message", r["rc"] == 1 and sum(
        1 for c in r["calls"] if c[1:4] == ["iam", "service-accounts", "list"]) == 22 and "still refused after 22 tries" in r["out"], r["out"][-400:])
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, env={"REPORT_ONLY": "true"}, live=[a for a in LIVE if "ledger-worker-run@" not in a["email"]],
               stubs=fetch_stubs())
    st = json.loads(r["files"].get("state.json") or "{}")
    check("22 report_only: no wait, one read; the state says the account is missing", sum(
        1 for c in r["calls"] if c[1:4] == ["iam", "service-accounts", "list"]) == 1 and r["rc"] == 0 and st.get("service_accounts", {}).get(
        "ledger-worker-run") == {"exists": False}, r["out"][-300:])
    r2 = wf.run(PLAN, files={"repos.yaml": MODE_REG, "state.json": st}, env={"REPORT_ONLY": "true"})
    check("22 report_only: the Plan step then ends 1 on the missing account", r2["rc"] == 1 and "run F6" in r2["out"], r2["out"][-300:])
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=[a for a in LIVE if a["email"].startswith("repo-admin") is False], stubs=fetch_stubs())
    check("fetch: an account list without repo-admin cannot be trusted", r["rc"] == 1 and "does not hold" in r["out"], r["out"][-300:])
    # IAM conditions (case 15)
    cond = {"etag": "e", "bindings": [{"role": SAU, "members": [ADM_M], "condition": {"title": "t", "expression": "true"}}]}
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs({"pol-payments-api-run.json": cond}))
    check("15 a condition on <d>-run: exit 1 with the text, before the plan", r["rc"] == 1 and (
        "error: payments-api-run: the policy carries an IAM condition; repos-deploy-scope cannot manage conditional bindings, "
        "nothing was changed") in r["out"], r["out"][-400:])
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs({f"svcpol-{LED}.json": {"etag": "e", "bindings": [
        {"role": DEVR, "members": [m("x")], "condition": {"title": "t", "expression": "true"}}]}}))
    check("15 a condition on the service: exit 1 with the text", r["rc"] == 1 and (
        "error: ledger-worker: the policy carries an IAM condition; repos-deploy-scope cannot manage conditional bindings, "
        "nothing was changed") in r["out"], r["out"][-400:])
    gar_reg = reg(lambda x: x["repos"][0]["deploys"][0].update(image_repository="europe-west1/example-repo"))
    gcond = {"etag": "e", "bindings": [{"role": "roles/artifactregistry.writer", "members": [ADM_M], "condition": {"title": "t", "expression": "true"}}]}
    r = wf.run(FETCH, files={"repos.yaml": gar_reg}, live=LIVE, stubs=fetch_stubs({"gar-example-repo.json": gcond}))
    check("15 a condition on a registry: a warning, the run goes on", r["rc"] == 0 and (
        "::warning::europe-west1/example-repo: the policy carries an IAM condition; repos-deploy-scope reads a conditional line as if it had no condition"
    ) in r["out"], r["out"][-400:])
    r = wf.run(FETCH, files={"repos.yaml": OFF_REG}, live=[], stubs=fetch_stubs({"gar-example-repo.json": gcond,
              "pol-payments-api-run.json": cond}))
    check("15 off: no list call, no condition look, no warning", r["rc"] == 0 and "condition" not in r["out"] and not any(
        c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]), r["out"][-300:])
    # off: a denied read of one account is settled by the account list (docs/repos-register.md 12.5a)
    den = {"POL_DENIED": "1"}
    r = wf.run(FETCH, files={"repos.yaml": OFF_REG}, live=[acct("repo-admin"), acct("other")], stubs=fetch_stubs(), env=den)
    check("F7 fetch off: denied on a missing account, the list lacks it: treated as missing, exit 0, the list was read",
          r["rc"] == 0 and any(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"])
          and json.loads(r["files"]["state.json"])["service_accounts"].get("payments-api-run") == {}, (r["rc"], r["out"][-300:]))
    r = wf.run(FETCH, files={"repos.yaml": OFF_REG}, live=LIVE, stubs=fetch_stubs(), env=den)
    check("F7 fetch off: denied on a listed account: stops with Google's text, no state",
          r["rc"] == 1 and "PERMISSION_DENIED" in r["out"] and "state.json" not in r["files"], (r["rc"], r["out"][-300:]))
    # plan step: owned.json and public.json
    sfile = finished()
    r = wf.run(PLAN, files={"repos.yaml": MODE_REG, "state.json": sfile})
    own = json.loads(r["files"].get("owned.json") or "null")
    check("Plan in the mode writes owned.json from the register", r["rc"] == 0 and isinstance(own, dict) and set(own) == {"act_as", "invokers"}, r["out"][-300:])
    check("Plan keeps public.json as today", r["rc"] == 0 and json.loads(r["files"].get("public.json") or "null") == [PAY], r["files"].get("public.json"))
    r = wf.run(PLAN, files={"repos.yaml": OFF_REG, "state.json": json.loads((FIX / "deploy-off-state.json").read_text())})
    check("Plan off writes owned.json as {}", r["rc"] == 0 and json.loads(r["files"].get("owned.json") or "null") == {}, r["out"][-300:])
    check("Plan off: plan.json equals the saved one", r["rc"] == 0 and json.loads(r["files"].get("plan.json") or "null") == json.loads(
        (FIX / "deploy-off-plan.json").read_text()), r["out"][-300:])
    # report: first line, warnings
    s = finished()
    s["service_accounts"]["payments-api-run"]["iam"].append(pol("roles/iam.serviceAccountTokenCreator", "user:x@example.com"))
    s["service_accounts"]["ledger-worker-run"]["iam"] = []
    rcp, p_out, _, so = plan(MODE_REG, s, "--report-only")
    r = wf.run(REPORT, files={"plan.json": so}, env={"REPORT_ONLY": "true"})
    diffs = sum(1 for a in (p_out or []) if a["action"] == "drift")
    check("20 Report with report_only: the first line ends with the two numbers", r["rc"] == 0 and (
        f"; report_only: **{diffs}** difference(s), **1** extra.") in r["summary"] and r["summary"].splitlines()[2].startswith(
        "Examined **2** repo(s); **"), r["summary"][:400])
    check("14 Report warns on an extra line", "::warning::payments-api: payments-api-run@" in r["out"] and
          "has a line the register does not list: roles/iam.serviceAccountTokenCreator user:x@example.com" in r["out"], r["out"][-400:])
    r = wf.run(REPORT, files={"plan.json": so}, env={"REPORT_ONLY": "false"})
    check("20 Report without report_only: today's first line", r["rc"] == 0 and "report_only" not in r["summary"] and (
        "Examined **2** repo(s); **%d** plan entr(ies).\n" % len(p_out or [])) in r["summary"], r["summary"][:300])
    # last step
    r = wf.run(LAST, files={"plan.json": so, "repos.yaml": MODE_REG}, env={"REPORT_ONLY": "true"})
    check("20 last step: a difference ends 1 with the numbers", r["rc"] == 1 and f"::error::report_only: {diffs} difference(s), 1 extra" in r["out"], r["out"])
    _, _, _, so_ok = plan(MODE_REG, finished(), "--report-only")
    r = wf.run(LAST, files={"plan.json": so_ok, "repos.yaml": MODE_REG}, env={"REPORT_ONLY": "true"})
    check("20 last step: in sync ends 0", r["rc"] == 0, r["out"])
    s = finished()
    s["cloud_run_services"][PAY]["iam"].append(pol("roles/run.admin", m("someone-else")))
    _, _, _, so_x = plan(MODE_REG, s, "--report-only")
    r = wf.run(LAST, files={"plan.json": so_x, "repos.yaml": MODE_REG}, env={"REPORT_ONLY": "true"})
    check("21 in the mode an extra line alone ends 1", r["rc"] == 1 and "0 difference(s), 1 extra" in r["out"], r["out"])
    r = wf.run(LAST, files={"plan.json": so_x, "repos.yaml": OFF_REG}, env={"REPORT_ONLY": "true"})
    check("21 off: an extra line alone ends 0", r["rc"] == 0, r["out"])
    # apply
    def line(action, **d):
        return {"feature": "deploy-scope", "repo": PAY, "action": action, "details": d}

    def bind(rtype, res, role, mem, **k):
        return line("add-resource-binding", resource_type=rtype, resource=res, role=role, member=mem, **k)
    act_as = bind("iam.serviceAccount", f"payments-api-run@{DOM}", SAU, ADM_M)
    create = line("create-service", service=PAY, region="europe-west1", runtime_service_account="payments-api-run", image="placeholder")
    inv = bind("run.service", LED, INV, m("payments-api-run"), region="europe-west1")
    dev = bind("run.service", PAY, DEVR, m("payments-api-deployer"), region="europe-west1")
    owned = {"act_as": {"payments-api-run": {"marked": True, "members": [ADM_M, m("payments-api-deployer"), SH_M]}},
             "invokers": {LED: [m("payments-api-run")]}}

    def ap(plan_, own=None, env=None, files=None):
        f = {"plan.json": json.dumps(plan_), "public.json": "[]"}
        if own is not None:
            f["owned.json"] = json.dumps(own)
        f.update(files or {})
        return wf.run(APPLY, files=f, env=env)

    def writes(r):
        return [c for c in r["calls"] if c[0] == "gcloud" or True]
    refuse = "::error::refusing %d act-as, caller or Job line(s) that the register does not ask for, or on an account without the marker; nothing applied"
    r = ap([act_as, create, dev, inv], owned)
    kinds = [" ".join(c[1:4]) for c in r["calls"]]
    check("16 apply: act-as line, deploy, bindings run in plan order", r["rc"] == 0 and kinds == [
        "iam service-accounts add-iam-policy-binding", "run services describe", "run deploy " + PAY,
        "run services add-iam-policy-binding", "run services add-iam-policy-binding"], (r["rc"], kinds, r["out"][-300:]))
    bad_member = bind("iam.serviceAccount", f"payments-api-run@{DOM}", SAU, m("intruder"))
    for label, plan_, own in [("a member not in owned.json", [bad_member], owned),
                              ("an unmarked target", [act_as], {"act_as": {"payments-api-run": {"marked": False, "members": [ADM_M]}}, "invokers": {}}),
                              ("an account not in owned.json", [bind("iam.serviceAccount", f"other-run@{DOM}", SAU, ADM_M)], owned),
                              ("a role other than serviceAccountUser", [bind("iam.serviceAccount", f"payments-api-run@{DOM}",
                                                                              "roles/iam.serviceAccountTokenCreator", ADM_M)], owned),
                              ("no owned.json", [act_as], None), ("owned.json {}", [act_as], {}),
                              ("a caller not in invokers", [bind("run.service", LED, INV, m("intruder"), region="europe-west1")], owned),
                              ("a caller line with no owned.json", [inv], None)]:
        r = ap(plan_ + [dev], own)
        check(f"16 apply refuses the whole plan: {label}", r["rc"] == 1 and (refuse % 1) in r["out"] and not r["calls"], (r["rc"], r["out"][-300:], r["calls"]))
    r = ap([dev, bind("run.service", PAY, INV, "allUsers", region="europe-west1")], {}, files={"public.json": json.dumps([PAY])})
    check("16 off, owned.json {}: today's checks decide, an allUsers line on a public service passes", r["rc"] == 0 and len(r["calls"]) == 2, (r["rc"], r["out"][-300:]))
    r = ap([bind("run.service", PAY, INV, "allUsers", region="europe-west1")], owned)
    check("16 apply: allUsers on a service that is not public: true is still refused", r["rc"] == 1 and "allUsers" in r["out"] and not r["calls"], r["out"][-300:])
    r = ap([create], owned, env={"DEPLOY_FAIL_N": "2"})
    deploys = [c for c in r["calls"] if c[1:3] == ["run", "deploy"]]
    check("17 gcloud run deploy refused twice with the act-as text, then accepted: one service, exit 0", r["rc"] == 0 and len(deploys) == 3, (r["rc"], len(deploys), r["out"][-300:]))
    r = ap([create], owned, env={"DEPLOY_FAIL_N": "99"})
    check("17 refused every time: 22 tries, then the propagation message", r["rc"] == 1 and len([c for c in r["calls"] if c[1:3] == ["run", "deploy"]]) == 22
          and "still refused after 22 tries" in r["out"], r["out"][-300:])
    r = ap([create], owned, env={"DEPLOY_FAIL_N": "5", "DESCRIBE_ANSWER": "appear"})
    check("M3 a service that appears between try 1 and try 2 is not overwritten: one deploy, a describe before each try, exit 1",
          r["rc"] == 1 and len([c for c in r["calls"] if c[1:3] == ["run", "deploy"]]) == 1
          and len([c for c in r["calls"] if c[1:3] == ["run", "services"]]) == 2 and "exists now" in r["out"], (r["rc"], r["out"][-300:], r["calls"]))
    r = ap([create], {}, env={"DEPLOY_FAIL_N": "1"})
    check("17 off: no wait, the first refusal ends the job", r["rc"] != 0 and len([c for c in r["calls"] if c[1:3] == ["run", "deploy"]]) == 1, r["out"][-300:])
    r = ap([act_as], owned, env={"STUB_DIR_NOOP": "1"})
    check("the act-as line is written on the account with the deployer-side flags", r["rc"] == 0 and any(
        c[1:4] == ["iam", "service-accounts", "add-iam-policy-binding"] and c[4] == f"payments-api-run@{DOM}"
        and f"--member={ADM_M}" in c and f"--role={SAU}" in c for c in r["calls"]), r["calls"])


S2_CASES = [
    ("also_deployed_by: [null]", "deploys[0].also_deployed_by holds null: want a non-empty list"),
    ("invokers: [allUsers]", "public: true is the only way to let anyone call a service"),
    ("a <d>-run missing from service_accounts (rule 7)", "-run: missing from service_accounts"),
]


def s2_register(text, i):
    """S2: the same register, broken in one way that a rule of the mode names."""
    r = yaml.safe_load(text)
    deps = [d for x in r["repos"] for d in x["deploys"] if "cloud_run" in d]
    if i == 0:
        deps[0]["also_deployed_by"] = [None]
    elif i == 1:
        deps[-1].pop("public", None)
        deps[-1]["invokers"] = ["allUsers"]
    else:
        first = next(s for s in r["service_accounts"] if s["name"].endswith("-run"))
        r["service_accounts"].remove(first)
    return yaml.safe_dump(r)


def s1_cases():
    """S1 (docs/repos-deploy-scope.md "When is a service missing?"): only `Cannot find service` means missing."""
    wf = Workflow()
    for label, regtxt, live in (("mode", MODE_REG, LIVE), ("off", OFF_REG, [])):
        for ans, what in (("empty", "exit 0 and an empty answer"), ("proxy", "a proxy's 404: Not Found"),
                          ("denied", "a permission error")):
            r = wf.run(FETCH, files={"repos.yaml": regtxt}, live=live, stubs=fetch_stubs(), env={"DESCRIBE_ANSWER": ans})
            check(f"S1 fetch {label}: {what} is a failed read, no state.json", r["rc"] == 1 and "state.json" not in r["files"]
                  and "run services describe" in r["out"], (r["rc"], r["out"][-300:]))
        r = wf.run(FETCH, files={"repos.yaml": regtxt}, live=live, stubs={})
        st = json.loads(r["files"].get("state.json") or "{}")
        check(f"S1 fetch {label}: `Cannot find service` is a missing service", r["rc"] == 0 and st.get("cloud_run_services") == {}, r["out"][-300:])
    for i, (label, text) in enumerate(S2_CASES):
        r = wf.run(FETCH, files={"repos.yaml": s2_register(MODE_REG, i)}, live=LIVE, stubs=fetch_stubs())
        check(f"S2 F7 fetch: {label}: exit 1 with the rule's text, no read, no wait, no traceback",
              r["rc"] == 1 and text in r["out"] and not r["calls"] and "Traceback" not in r["out"]
              and "state.json" not in r["files"], (r["rc"], r["out"][-300:], r["calls"][:2]))
    create = {"feature": "deploy-scope", "repo": PAY, "action": "create-service", "details": {
        "service": PAY, "region": "europe-west1", "runtime_service_account": "payments-api-run", "image": "placeholder"}}
    for label, own in (("off", {}), ("mode", {"act_as": {}, "invokers": {}})):
        f = {"plan.json": json.dumps([create]), "public.json": "[]", "owned.json": json.dumps(own)}
        r = wf.run(APPLY, files=f)
        kinds = [" ".join(c[1:4]) for c in r["calls"]]
        check(f"S1 apply {label}: describe right before the deploy, then one deploy", r["rc"] == 0 and kinds == [
            "run services describe", "run deploy " + PAY], (r["rc"], kinds, r["out"][-300:]))
        r = wf.run(APPLY, files=f, env={"DESCRIBE_ANSWER": "late"})
        check(f"S1 apply {label}: the service exists by then: stop, no deploy", r["rc"] == 1 and not any(
            c[1:3] == ["run", "deploy"] for c in r["calls"]) and "exists" in r["out"], (r["rc"], r["out"][-300:]))
        for ans in ("empty", "proxy", "denied"):
            r = wf.run(APPLY, files=f, env={"DESCRIBE_ANSWER": ans})
            check(f"S1 apply {label}: a failed describe ({ans}) stops, no deploy", r["rc"] == 1 and not any(
                c[1:3] == ["run", "deploy"] for c in r["calls"]), (r["rc"], r["out"][-300:]))


def m1_cases():
    """M1 (docs/repos-register.md 12.4): in the mode a policy answer with no etag, or empty, is a failed read."""
    wf = Workflow()
    for label, stubs in (("an account policy {}", {"pol-payments-api-run.json": {}}),
                         ("an account policy, empty", {"pol-payments-api-run.json": ""}),
                         ("a service policy {}", {f"svcpol-{LED}.json": {}}),
                         ("a service policy, empty", {f"svcpol-{LED}.json": ""})):
        r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs(stubs))
        check(f"M1 F7 fetch mode: {label} is a failed read, no state.json", r["rc"] == 1 and "state.json" not in r["files"]
              and "Traceback" not in r["out"] and "error: " in r["out"], (r["rc"], r["out"][-300:]))
    ok = {"pol-payments-api-run.json": {"etag": "ACAB"}, f"svcpol-{LED}.json": {"etag": "ACAB"}}
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs(ok))
    st = json.loads(r["files"].get("state.json") or "{}")
    check("M1 F7 fetch mode: {\"etag\":\"ACAB\"} is 'no lines'", r["rc"] == 0
          and st["service_accounts"]["payments-api-run"]["iam"] == [] and st["cloud_run_services"][LED]["iam"] == [], r["out"][-300:])
    r = wf.run(FETCH, files={"repos.yaml": OFF_REG}, live=[], stubs=fetch_stubs({f"svcpol-{LED}.json": {}}))
    check("M1 F7 fetch off: a service policy {} reads as before, exit 0", r["rc"] == 0, r["out"][-300:])


def s5_cases():
    """S5: one test per mutation that survived the review."""
    wf = Workflow()
    reads = lambda r: [c for c in r["calls"] if c[1:4] == ["iam", "service-accounts", "get-iam-policy"]]
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs(), env={"POL_FAIL": "1"})
    check("S5 F7 fetch: an account policy not readable yet is read 22 times (W1), then the propagation message, exit 1",
          r["rc"] == 1 and len(reads(r)) == 22 and "still refused after 22 tries, 20 s apart" in r["out"], (r["rc"], len(reads(r)), r["out"][-300:]))
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs(), env={"POL_FAIL": "1", "REPORT_ONLY": "true"})
    check("S5 F7 fetch report_only: the same unreadable policy is read once, never waited for, exit 1",
          r["rc"] == 1 and len(reads(r)) == 1 and "tries" not in r["out"], (r["rc"], len(reads(r)), r["out"][-300:]))
    r = wf.run(FETCH, files={"repos.yaml": MODE_REG}, live=LIVE, stubs=fetch_stubs({"pol-payments-api-run.json": ""}))
    check("S5 F7 fetch: an empty account policy answer is not 'no lines': exit 1, no state.json, no plan could add lines",
          r["rc"] == 1 and "state.json" not in r["files"] and "gave no readable policy" in r["out"], (r["rc"], r["out"][-300:]))
    s = finished()
    s["cloud_run_services"][LED]["iam"].append(pol(INV, "allAuthenticatedUsers"))
    rc, out, _, _ = plan(MODE_REG, s)
    extra = [a for a in out or [] if a["action"] == "unregistered-binding"]
    check("S5 F7 plan: allAuthenticatedUsers as a caller is reported as an unregistered-binding, not skipped",
          rc == 0 and len(extra) == 1 and extra[0]["details"]["member"] == "allAuthenticatedUsers"
          and not any(a["action"] == "drift" and a["details"].get("would") == "remove-public-invoker" for a in out), out)


JOB, STARTER = "nightly-sweep", "nightly-sweep-invoker"
EXEC, EXEC_OVER = "roles/run.jobsExecutor", "roles/run.jobsExecutorWithOverrides"
STARTER_M = m(STARTER)
JOB_LIVE = LIVE + [acct(STARTER, MK + "x")]


def job_reg(f=None):
    """MODE_REG plus one Job with a starter, running as payments-api-run."""
    def add(r):
        r["repos"][0]["deploys"].append({"cloud_run_job": JOB, "region": "europe-west1", "runs_as": PAY, "starter": {
            "attached_by": ["shared-releaser", "payments-api-run"], "overrides": True}})
        if f:
            f(r)
    return reg(add)


def job_doc(runs_as="payments-api-run"):
    return {"spec": {"template": {"spec": {"template": {"spec": {"serviceAccountName": f"{runs_as}@{DOM}"}}}}}}


def policy_doc(*bindings):
    return {"etag": "e", "bindings": list(bindings)}


def synced_stubs(job=True, job_extra=(), extra=None):
    """Every line the register asks for is live, the Job's and its starter's too."""
    s = fetch_stubs({f"pol-{d}-run.json": policy_doc(pol(SAU, ADM_M, m(f"{d}-deployer"), SH_M)) for d in (PAY, LED)})
    s[f"svcpol-{PAY}.json"] = policy_doc(pol(DEVR, m("payments-api-deployer")), pol(INV, "allUsers"))
    s[f"svcpol-{LED}.json"] = policy_doc(pol(DEVR, m("ledger-worker-deployer")), pol(INV, m("payments-api-run")))
    s[f"pol-{STARTER}.json"] = policy_doc(pol(SAU, SH_M, m("payments-api-run")))
    if job:
        s[f"job-{JOB}.json"] = job_doc()
        s[f"jobpol-{JOB}.json"] = policy_doc(pol(EXEC_OVER, STARTER_M), *job_extra)
    s.update(extra or {})
    return s


def calls_of(r, *head):
    return [c for c in r["calls"] if c[1:1 + len(head)] == list(head)]


def job_fetch_cases():
    wf = Workflow()

    def fetch(register, stubs, live=JOB_LIVE, env=None):
        r = wf.run(FETCH, files={"repos.yaml": register}, live=live, stubs=stubs, env=env)
        r["state"] = json.loads(r["files"].get("state.json") or "{}")
        return r

    r = fetch(job_reg(), synced_stubs())
    describes, pols = calls_of(r, "run", "jobs", "describe"), calls_of(r, "run", "jobs", "get-iam-policy")
    where = [JOB, "--region", "europe-west1", "--project", PROJECT, "--format=json"]
    check("job-fetch-reads-describe-and-policy: one describe, one get-iam-policy, no list, the state holds the key",
          r["rc"] == 0 and [c[4:] for c in describes] == [where] and [c[4:] for c in pols] == [where]
          and not calls_of(r, "run", "jobs", "list") and r["state"].get("cloud_run_jobs") == {JOB: {
              "service_account": f"payments-api-run@{DOM}", "iam": [pol(EXEC_OVER, STARTER_M)]}},
          (r["rc"], r["out"][-300:], r["state"].get("cloud_run_jobs")))
    check("job-fetch: the starter is read as <d>-run is, the summary line counts the Jobs",
          r["state"].get("service_accounts", {}).get(STARTER) == {
              "exists": True, "description": MK + "x", "iam": [pol(SAU, SH_M, m("payments-api-run"))]}
          and ", 1 Cloud Run job(s)" in r["out"], (r["state"].get("service_accounts", {}).get(STARTER), r["out"][-300:]))

    def only_attached(x):
        for repo in x["repos"]:
            repo["deploys"][0].pop("also_deployed_by")
    register = job_reg(only_attached)
    r = fetch(register, synced_stubs())
    shared = r["state"].get("service_accounts", {}).get("shared-releaser", {})
    r2 = wf.run(PLAN, files={"repos.yaml": register, "state.json": r["state"]})
    check("job-fetch-reads-attached-accounts: an account named only in attached_by is in the state, the plan exits 0",
          r["rc"] == 0 and shared.get("exists") is True and r2["rc"] == 0, (r["rc"], shared, r2["rc"], r2["out"][-300:]))

    r = fetch(job_reg(), synced_stubs(job=False))
    r2 = wf.run(PLAN, files={"repos.yaml": job_reg(), "state.json": r["state"]})
    plan_ = json.loads(r2["files"].get("plan.json") or "[]")
    check("job-fetch-missing-job: no key for the Job, no policy read, the plan has job-missing, exit 0",
          r["rc"] == 0 and r["state"].get("cloud_run_jobs") == {} and not calls_of(r, "run", "jobs", "get-iam-policy")
          and r2["rc"] == 0 and [a["details"]["job"] for a in plan_ if a["action"] == "job-missing"] == [JOB],
          (r["rc"], r["out"][-300:], r2["rc"], plan_))

    r = fetch(job_reg(), synced_stubs(), env={"JOB_DENIED": "1"})
    check("job-fetch-describe-denied-fails: exit 1 with the text, nothing written", r["rc"] == 1 and (
        f"error: register: gcloud run jobs describe {JOB} failed: ERROR: (gcloud.run.jobs.describe) PERMISSION_DENIED"
    ) in r["out"] and "state.json" not in r["files"], (r["rc"], r["out"][-300:]))
    other = "ERROR: (gcloud.run.jobs.describe) NOT_FOUND: Resource 'projects/example-proj' was not found"
    r = fetch(job_reg(), synced_stubs(), env={"JOB_ERR": other})
    check("job-fetch: another 'not found' text is an error, not a missing Job", r["rc"] == 1 and (
        f"error: register: gcloud run jobs describe {JOB} failed: {other}") in r["out"]
        and "state.json" not in r["files"], (r["rc"], r["out"][-300:]))
    for label, answer in (("empty", ""), ("not JSON", "x"), ("a list", "[]"), ("no account", {"spec": {"template": {}}})):
        r = fetch(job_reg(), synced_stubs(extra={f"job-{JOB}.json": answer}))
        check(f"job-fetch: a describe answer that is {label} is a failed read", r["rc"] == 1 and (
            f"error: register: gcloud run jobs describe {JOB} gave no readable answer; nothing was changed") in r["out"]
            and "state.json" not in r["files"] and "Traceback" not in r["out"], (r["rc"], r["out"][-300:]))
    for label, answer in (("{}", {}), ("empty", "")):
        r = fetch(job_reg(), synced_stubs(extra={f"jobpol-{JOB}.json": answer}))
        check(f"job-fetch: a Job policy {label} is a failed read", r["rc"] == 1 and (
            f"error: register: gcloud run jobs get-iam-policy {JOB} gave no readable policy") in r["out"]
            and "state.json" not in r["files"], (r["rc"], r["out"][-300:]))

    cond = {"role": EXEC, "members": [STARTER_M], "condition": {"title": "t", "expression": "true"}}
    for label, name, stub in (("the Job's policy", JOB, f"jobpol-{JOB}.json"),
                              ("the starter's policy", STARTER, f"pol-{STARTER}.json")):
        r = fetch(job_reg(), synced_stubs(extra={stub: policy_doc(cond)}))
        check(f"job-fetch-condition-stops: {label}", r["rc"] == 1 and (
            f"error: {name}: the policy carries an IAM condition; repos-deploy-scope cannot manage conditional bindings, "
            "nothing was changed") in r["out"] and "state.json" not in r["files"], (r["rc"], r["out"][-300:]))

    r = fetch(MODE_REG, synced_stubs(), live=LIVE)
    check("no-job-entry-no-new-call: no run jobs call, no cloud_run_jobs key, today's summary line",
          r["rc"] == 0 and not calls_of(r, "run", "jobs") and "cloud_run_jobs" not in r["state"]
          and "Cloud Run job" not in r["out"], (r["rc"], r["out"][-300:]))


def job_line(role=EXEC_OVER, member=STARTER_M, rtype="run.job"):
    return {"feature": "deploy-scope", "repo": PAY, "action": "add-resource-binding", "details": {
        "resource_type": rtype, "resource": JOB, "region": "europe-west1", "role": role, "member": member}}


def job_state(job=True):
    """The service side is finished; the Job is live with no line, its starter has none."""
    s = finished()
    s["service_accounts"][STARTER] = {"exists": True, "description": MK + "x", "iam": []}
    if job:
        s["cloud_run_jobs"] = {JOB: {"service_account": f"payments-api-run@{DOM}", "iam": []}}
    else:
        s["cloud_run_jobs"] = {}
    return s


def job_apply_cases():
    wf = Workflow()
    r = wf.run(PLAN, files={"repos.yaml": job_reg(), "state.json": job_state()})
    files = {n: r["files"].get(n, "") for n in ("plan.json", "owned.json", "public.json")}
    owned = json.loads(files["owned.json"] or "{}")
    r = wf.run(APPLY, files=files)
    act_as = [["iam", "service-accounts", "add-iam-policy-binding", f"{STARTER}@{DOM}", f"--member={who}", f"--role={SAU}",
               f"--project={PROJECT}", "--quiet"] for who in (SH_M, m("payments-api-run"))]
    bound = ["run", "jobs", "add-iam-policy-binding", JOB, "--region=europe-west1", f"--member={STARTER_M}",
             f"--role={EXEC_OVER}", f"--project={PROJECT}", "--quiet"]
    check("job-apply-writes-both-lines-in-order: the act-as lines on the starter, then the line on the Job",
          r["rc"] == 0 and [c[1:] for c in r["calls"]] == act_as + [bound], (r["rc"], r["calls"], r["out"][-300:]))

    def ap(plan_, own=owned):
        f = {"plan.json": json.dumps(plan_), "public.json": "[]"}
        if own is not None:
            f["owned.json"] = json.dumps(own)
        return wf.run(APPLY, files=f)
    refuse = ("::error::refusing 1 act-as, caller or Job line(s) that the register does not ask for, or on an account "
              "without the marker; nothing applied")
    r = wf.run(APPLY, files=files, env={"JOB_BIND_FAIL_N": "2"})
    check("job-apply-waits-for-the-starter: a member not known yet is retried on the Job line",
          r["rc"] == 0 and len(calls_of(r, "run", "jobs", "add-iam-policy-binding")) == 3, (r["rc"], r["out"][-300:]))
    moved = job_line()
    moved["details"]["region"] = "us-central1"
    r = ap([moved])
    check("job-apply-refuses-a-line-the-register-does-not-ask-for: another region",
          r["rc"] == 1 and refuse in r["out"] and not r["calls"], (r["rc"], r["out"][-300:], r["calls"]))
    other_job = job_line()
    other_job["details"]["resource"] = "other-job"
    for label, plan_, own in (("another member", [job_line(member=m("intruder"))], owned),
                              ("another role", [job_line(EXEC)], owned), ("another Job", [other_job], owned),
                              ("owned.json without jobs", [job_line()], {"act_as": {}, "invokers": {}}),
                              ("no owned.json", [job_line()], None)):
        r = ap(plan_, own)
        check(f"job-apply-refuses-a-line-the-register-does-not-ask-for: {label}",
              r["rc"] == 1 and refuse in r["out"] and not r["calls"], (r["rc"], r["out"][-300:], r["calls"]))
    badbind = "::error::refusing 1 binding(s) outside the role/resource allow-list; nothing applied"
    bad_region, bad_name = job_line(), job_line()
    bad_region["details"]["region"] = "--all"
    bad_name["details"]["resource"] = "--all"
    for label, line_ in (("roles/run.developer", job_line("roles/run.developer")), ("allUsers", job_line(member="allUsers")),
                         ("a malformed region", bad_region), ("a malformed name", bad_name)):
        r = ap([line_])
        check(f"job-apply-refuses-a-role-outside-the-allow-list: {label}",
              r["rc"] == 1 and badbind in r["out"] and not r["calls"], (r["rc"], r["out"][-300:], r["calls"]))

    missing = {"feature": "deploy-scope", "repo": PAY, "action": "job-missing",
               "details": {"job": JOB, "region": "europe-west1", "reason": "r"}}
    notice = (f"::notice::Cloud Run job {JOB} does not exist yet; its starter line is written by the next run after "
              "the first deploy")
    r = ap([missing])
    check("job-missing writes nothing and prints one notice line", r["rc"] == 0 and not r["calls"]
          and [l for l in r["out"].splitlines() if l.startswith("::notice")] == [notice], (r["rc"], r["out"][-300:]))
    for ro in ("false", "true"):
        r = wf.run(REPORT, files={"plan.json": json.dumps([missing])}, env={"REPORT_ONLY": ro})
        warning = (f"::warning::{PAY}: Cloud Run job {JOB} was not found in europe-west1; no line is written on it "
                   "until a run finds it")
        check(f"Report (report_only={ro}) warns once per missing Job, with its region, and stays green",
              r["rc"] == 0 and [l for l in r["out"].splitlines() if l.startswith("::warning")] == [warning],
              (r["rc"], r["out"]))
        check(f"Report (report_only={ro}) names the number of missing Jobs",
              r["rc"] == 0 and "**1** Cloud Run job(s) do not exist yet." in r["summary"], (r["rc"], r["summary"]))

    def report_only(stubs):
        files, calls = {"repos.yaml": job_reg()}, []
        for step in (FETCH, PLAN, REPORT, LAST):
            r = wf.run(step, files=files, live=JOB_LIVE, stubs=stubs, env={"REPORT_ONLY": "true"})
            calls += r["calls"]
            files.update({n: v for n, v in r["files"].items() if n.endswith(".json") or n == "repos.yaml"})
            if r["rc"] != 0:
                break
        writes = [c for c in calls if any(a.startswith("add-") or a == "deploy" for a in c)]
        return step, r, writes, json.loads(files.get("plan.json") or "[]")

    step, r, writes, _ = report_only(synced_stubs(job_extra=[pol("roles/run.invoker", m("someone-else"))]))
    check("job-report-only-fails-on-an-extra-line: no write call, the last step exits 1 and names 1 extra",
          step == LAST and r["rc"] == 1 and "0 difference(s), 1 extra" in r["out"] and not writes,
          (step, r["rc"], r["out"][-300:], writes))
    step, r, writes, plan_ = report_only(synced_stubs(job=False))
    check("job-report-only-passes-when-the-job-is-missing: exit 0",
          step == LAST and r["rc"] == 0 and not writes and any(a["action"] == "job-missing" for a in plan_),
          (step, r["rc"], r["out"][-300:], plan_))


def main():
    job_apply_cases()
    job_fetch_cases()
    planner_cases()
    m1_cases()
    s5_cases()
    step_cases()
    s1_cases()
    print(f"{RAN} checks run, {len(FAILURES)} failed")
    return 1 if FAILURES or RAN == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
