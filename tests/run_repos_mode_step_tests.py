#!/usr/bin/env python3
"""Step-body tests for F5 (repos-wif-link.yml), F7 (repos-deploy-scope.yml) and F8 (repos-secrets.yml) in the mode
`accounts: project-owned` and with `report_only` (docs/repos-register.md 12.9, cases 11 to 22).

Each `run:` body is extracted as shipped and run under `bash -eo pipefail` in a scratch dir, with a stub `gcloud` on
PATH (it logs argv, answers `iam service-accounts list` from list.json and `get-iam-policy <email>` from
pol-<name>.json) and the repo linked as `.repos-src`, the way the workflow checks the planner out. The sleep of the
propagation wait is 0 here (REPOS_RETRY_SLEEP_SECONDS); the messages still say 20 s.

This file holds the F5 cases; F7 and F8 are added by the same file as their units land (see .scratch/w2c-remaining.md).
W2C_ROOT=<dir> runs the suite against another checkout of the repo (the red run against the unchanged files).

Usage:  python3 tests/run_repos_mode_step_tests.py
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("W2C_ROOT") or Path(__file__).resolve().parent.parent)
FIX = Path(__file__).resolve().parent / "fixtures-mode-access"
SEP = "\x1f"
PROJECT = "example-proj"
ADMIN = f"repo-admin@{PROJECT}.iam.gserviceaccount.com"
MK = "[project-owned] "
POOL, NUM = "example-pool", "123456789"
FAILURES = []
RAN = 0

STUB = """#!/bin/bash
{ printf '%s\\x1f' "$(basename "$0")" "$@"; echo; } >> "$STUB_DIR/calls.log"
if [ "$1 $2 $3" = "iam service-accounts list" ]; then
  [ -n "${LIST_FAIL:-}" ] && { echo "$LIST_FAIL" >&2; exit 1; }
  cat "$STUB_DIR/list.json"
elif [ "$1 $2 $3" = "iam service-accounts get-iam-policy" ]; then
  n="${4%%@*}"
  [ -n "${POL_EMPTY:-}" ] && exit 0
  [ -n "${POL_DENIED:-}" ] && { echo "ERROR: (gcloud.iam.service-accounts.get-iam-policy) PERMISSION_DENIED: Permission 'iam.serviceAccounts.getIamPolicy' denied on resource (or it may not exist)." >&2; exit 1; }
  [ -n "${POL_FAIL:-}" ] && { echo "ERROR: NOT_FOUND: Service account $n not found" >&2; exit 1; }
  if [ -f "$STUB_DIR/pol-$n.json" ]; then cat "$STUB_DIR/pol-$n.json"; else echo '{"etag": "e"}'; fi
elif [ "$1 $2 $3" = "iam service-accounts add-iam-policy-binding" ]; then
  [ -n "${ADD_FAIL:-}" ] && { echo "$ADD_FAIL" >&2; exit 1; }
fi
exit 0
"""


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {str(detail)[:600]}")


class Workflow:
    def __init__(self, filename, job):
        self.doc = yaml.safe_load((ROOT / ".github" / "workflows" / filename).read_text())
        self.steps = self.doc["jobs"][job]["steps"]
        self.name = filename

    def step(self, name):
        return next((s for s in self.steps if s.get("name") == name), None)

    def run(self, name, files=None, env=None, live=None, pols=None):
        """Run a step body; rc, output, stub calls, summary and the work dir's files as text."""
        s = self.step(name)
        if s is None:
            return {"rc": -1, "out": f"step '{name}' not found in {self.name}", "calls": [], "summary": "", "files": {}}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for d in ("bin", "stub", "work"):
                (tmp / d).mkdir()
            (tmp / "bin" / "gcloud").write_text(STUB)
            (tmp / "bin" / "gcloud").chmod(0o755)
            work = tmp / "work"
            (work / ".repos-src").symlink_to(ROOT)
            (tmp / "stub" / "list.json").write_text(json.dumps(live if live is not None else []))
            for n, pol in (pols or {}).items():
                (tmp / "stub" / f"pol-{n}.json").write_text(json.dumps(pol))
            for fn, content in (files or {}).items():
                (work / fn).write_text(content if isinstance(content, str) else json.dumps(content))
            e = dict(os.environ)
            e.update({"PATH": f"{tmp / 'bin'}:{Path(sys.executable).parent}:{e['PATH']}", "STUB_DIR": str(tmp / "stub"),
                      "RUNNER_TEMP": str(work), "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"),
                      "PROJECT_ID": PROJECT, "REGISTER": "repos.yaml", "SERVICE_ACCOUNT": ADMIN, "REPORT_ONLY": "false",
                      "POOL": POOL, "PROJECT_NUMBER": NUM, "REPOS_RETRY_SLEEP_SECONDS": "0"})
            e.update(env or {})
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", s["run"]],
                               capture_output=True, text=True, env=e, cwd=work)
            log = tmp / "stub" / "calls.log"
            calls = [l.split(SEP)[:-1] for l in log.read_text().splitlines()] if log.exists() else []
            summ = (tmp / "summary.md").read_text() if (tmp / "summary.md").exists() else ""
            return {"rc": p.returncode, "out": p.stdout + p.stderr, "calls": calls, "summary": summ,
                    "files": {x.name: x.read_text() for x in work.iterdir() if x.is_file()}}


def acct(name, desc=None):
    a = {"email": f"{name}@{PROJECT}.iam.gserviceaccount.com"}
    if desc is not None:
        a["description"] = desc
    return a


def member(repo):
    return ("principalSet://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/"
            "attribute.repository/Example-Org/%s" % (NUM, POOL, repo))


MODE_REG = (FIX / "register-mode.yaml").read_text()
_off = yaml.safe_load(MODE_REG)
del _off["defaults"]["accounts"], _off["service_accounts"]
for _r in _off["repos"]:
    for _d in _r["deploys"]:
        _d.pop("also_deployed_by", None)
        _d.pop("invokers", None)
OFF_REG = yaml.safe_dump(_off)
ALL = ["payments-api-run", "payments-api-deployer", "ledger-worker-run", "ledger-worker-deployer", "repo-admin"]
LIVE = [acct(n, MK + "x") for n in ALL[:4]] + [acct("repo-admin", "the admin")]
PAY, LED = "payments-api-deployer", "ledger-worker-deployer"
UNREG = {"role": "roles/iam.workloadIdentityUser", "members": ["user:someone@example.com"]}


def state(pay_desc=MK + "x", led_desc=MK + "x", pay_bind=None, led_bind=None, exists=True):
    def sa(d, b):
        return {"exists": exists, "description": d, "policy": {"etag": "e", "bindings": b or []}}
    return {"project_number": NUM, "pool": POOL, "service_accounts": {PAY: sa(pay_desc, pay_bind), LED: sa(led_desc, led_bind)}}


LINK = {"role": "roles/iam.workloadIdentityUser", "members": [member("payments-api")]}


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


def f5():
    wf = Workflow("repos-wif-link.yml", "wif-link")
    F, P, R = "Fetch live state", "Plan", "Report"
    A, L = "Apply (add sign-in lines, remove a tester's old line, in order)", "Fail on a finding (report_only)"

    # ---- S2: a mistake in the register is met before any read or wait
    for i, (label, text) in enumerate(S2_CASES):
        r = wf.run(F, {"repos.yaml": s2_register(MODE_REG, i)}, live=LIVE)
        check(f"S2 F5 fetch: {label}: exit 1 with the rule's text, no read, no wait, no traceback",
              r["rc"] == 1 and text in r["out"] and not r["calls"] and "Traceback" not in r["out"]
              and "state.json" not in r["files"], (r["rc"], r["out"][-300:], r["calls"][:2]))

    # ---- fetch, in the mode
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE)
    st = json.loads(r["files"].get("state.json", "{}"))
    check("F5 fetch: mode reads the list once and both deployers' policies, exit 0",
          r["rc"] == 0 and sum(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]) == 1
          and sum(c[1:4] == ["iam", "service-accounts", "get-iam-policy"] for c in r["calls"]) == 2, r["out"])
    check("F5 fetch: state holds the description and the unlinked deployer",
          st.get("service_accounts", {}).get(LED, {}).get("description") == MK + "x"
          and st["service_accounts"][PAY]["exists"] is True, st)
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE,
               pols={PAY: {"etag": "e", "bindings": [{"role": "roles/iam.workloadIdentityUser", "members": ["user:a@example.com"],
                                                       "condition": {"title": "t", "expression": "true"}}]}})
    check("F5 fetch: a condition on a deployer stops the run, nothing written",
          r["rc"] == 1 and "error: payments-api-deployer: the policy carries an IAM condition; repos-wif-link cannot manage "
          "conditional bindings, nothing was changed" in r["out"] and "state.json" not in r["files"], r["out"])
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, env={"POL_EMPTY": "1"})
    check("F5 fetch: an empty policy answer is an error, never 'no bindings'",
          r["rc"] == 1 and "state.json" not in r["files"], r["out"])
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, pols={PAY: {}})
    check("M1 F5 fetch: a policy answer without an etag ({}) is a failed read, never 'no bindings'",
          r["rc"] == 1 and "state.json" not in r["files"] and "no readable policy" in r["out"], r["out"])
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, pols={PAY: {"etag": "ACAB"}, LED: {"etag": "ACAB"}})
    st = json.loads(r["files"].get("state.json") or "{}")
    check("M1 F5 fetch: {\"etag\":\"ACAB\"} is 'no lines': the state holds the account with no bindings",
          r["rc"] == 0 and st["service_accounts"][PAY]["policy"] == {"etag": "ACAB", "bindings": []}, r["out"])
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE[:-1])
    check("F5 fetch: the list without repo-admin cannot be trusted",
          r["rc"] == 1 and f"does not hold {ADMIN}" in r["out"], r["out"])
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=[a for a in LIVE if not a["email"].startswith(LED)])
    check("F5 fetch: a deployer F6 did not create waits 22 tries, then the propagation message",
          r["rc"] == 1 and sum(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]) == 22
          and f"::error::{LED}@{PROJECT}.iam.gserviceaccount.com: still refused after 22 tries, 20 s apart" in r["out"], r["out"])
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=[a for a in LIVE if not a["email"].startswith(LED)],
               env={"REPORT_ONLY": "true"})
    check("F5 fetch: report_only never waits (case 22): one read, the account is absent from the state",
          sum(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]) == 1
          and json.loads(r["files"]["state.json"])["service_accounts"][LED] == {"exists": False}, r["out"])
    # a policy that is not readable yet is waited for (W1) in a normal run, never in report_only (S5)
    reads = lambda r: [c for c in r["calls"] if c[1:4] == ["iam", "service-accounts", "get-iam-policy"]]
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, env={"POL_FAIL": "1"})
    check("S5 F5 fetch: an account policy not readable yet is read 22 times (W1), then the propagation message, exit 1",
          r["rc"] == 1 and len(reads(r)) == 22 and "still refused after 22 tries, 20 s apart" in r["out"], (r["rc"], len(reads(r)), r["out"][-300:]))
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, env={"POL_FAIL": "1", "REPORT_ONLY": "true"})
    check("S5 F5 fetch report_only: the same unreadable policy is read once, never waited for, exit 1",
          r["rc"] == 1 and len(reads(r)) == 1 and "tries" not in r["out"], (r["rc"], len(reads(r)), r["out"][-300:]))
    # ---- fetch, off: today's reads
    r = wf.run(F, {"repos.yaml": OFF_REG}, pols={PAY: {"etag": "e", "bindings": [
        {"role": "roles/x", "members": ["user:a@example.com"], "condition": {"title": "t"}}]}})
    check("F5 fetch off: no list, no condition look, no new line, exit 0",
          r["rc"] == 0 and not any(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"])
          and "condition" not in r["out"] and "waiting" not in r["out"], r["out"])
    # ---- fetch, off: a denied read of one account is settled by the list (12.5a)
    denied = {"POL_DENIED": "1"}
    r = wf.run(F, {"repos.yaml": OFF_REG}, live=[acct("repo-admin"), acct("other")], env=denied)
    check("F5 fetch off: denied on a missing account, the list lacks it: missing, exit 0",
          r["rc"] == 0 and '"exists": false' in r["files"].get("state.json", "")
          and any(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]), (r["rc"], r["out"][-300:]))
    r = wf.run(F, {"repos.yaml": OFF_REG}, live=LIVE, env=denied)
    check("F5 fetch off: denied on an account the list holds: a real fault, exit 1, Google's text",
          r["rc"] == 1 and "PERMISSION_DENIED" in r["out"], (r["rc"], r["out"][-300:]))

    # ---- plan
    def plan(reg, st, ro=False):
        return wf.run(P, {"repos.yaml": reg, "state.json": st}, env={"REPORT_ONLY": "true" if ro else "false"})
    r = plan(MODE_REG, state(pay_desc="someone else's"))
    check("F5 plan: an unmarked deployer is refused, exit 1, no plan (case 13)",
          r["rc"] == 1 and "error: payments-api-deployer: not marked [project-owned]: F5 links only accounts that F6 created"
          in r["out"], r["out"])
    r = plan(MODE_REG, state(led_desc="not ours"))
    check("F5 plan: an unmarked deployer that no repo links is refused too",
          r["rc"] == 1 and "error: ledger-worker-deployer: not marked [project-owned]" in r["out"], r["out"])
    r = plan(MODE_REG, state(exists=False))
    check("F5 plan: a missing deployer is the planner's 'does not exist' error",
          r["rc"] == 1 and "service account does not exist" in r["out"], r["out"])
    r = plan(MODE_REG, state(pay_bind=[LINK], led_bind=[UNREG]))
    p = json.loads(r["files"].get("plan.json", "[]"))
    check("F5 plan: an extra line on an unlinked deployer is one unregistered-binding of the repo that deploys it, "
          "exit 0, and that repo gets no in-sync (case 14)",
          r["rc"] == 0 and [(a["repo"], a["action"]) for a in p] == [("payments-api", "in-sync"), ("ledger-worker", "unregistered-binding")]
          and p[1]["details"]["service_account"] == LED, r["out"] + json.dumps(p))
    r = plan(MODE_REG, state(pay_bind=[LINK]))
    p = json.loads(r["files"].get("plan.json", "[]"))
    check("F5 plan: second run on the finished state plans no write (case 19)",
          r["rc"] == 0 and [a["action"] for a in p] == ["in-sync"], r["out"])
    check("F5 plan: owned.json holds the links, the marker and the members",
          json.loads(r["files"].get("owned.json", "null")) ==
          {"links": {PAY: {"marked": True, "members": [member("payments-api")]}}}, r["files"].get("owned.json"))
    r = plan(OFF_REG, state(pay_desc="plain", led_desc="plain"))
    check("F5 plan off: owned.json is {} and an unregistered line on a plain account is not asked for",
          json.loads(r["files"].get("owned.json", "null")) == {} and r["rc"] == 0, r["out"])
    r = plan(MODE_REG, state(), ro=True)
    p = json.loads(r["files"].get("plan.json", "[]"))
    check("F5 plan report_only: an enforce register plans a drift, never a write verb (case 20)",
          [a["action"] for a in p if a["repo"] == "payments-api"] == ["drift"]
          and not any(a["action"] == "add-wif-binding" for a in p), r["out"])

    # ---- apply
    wr = {"feature": "wif-link", "repo": "payments-api", "action": "add-wif-binding",
          "details": {"service_account": PAY, "role": "roles/iam.workloadIdentityUser", "member": member("payments-api")}}
    own = {"links": {PAY: {"marked": True, "members": [member("payments-api")]}}}

    def apply(plan_json, owned, env=None):
        files = {"plan.json": plan_json}
        if owned is not None:
            files["owned.json"] = owned
        return wf.run(A, files, env=env)

    def writes(r):
        return [c for c in r["calls"] if c[1:4] == ["iam", "service-accounts", "add-iam-policy-binding"]]
    r = apply([wr], own)
    check("F5 apply: a link the register asks for, on a marked account, is written once",
          r["rc"] == 0 and len(writes(r)) == 1, r["out"])
    r = apply([wr], own, env={"ADD_FAIL": "ERROR: NOT_FOUND: Service account x does not exist"})
    check("F5 apply: a write refused as not found is tried 22 times (W1), then the propagation message, exit 1",
          r["rc"] == 1 and len(writes(r)) == 22 and "still refused after 22 tries, 20 s apart" in r["out"], r["out"])
    refuse = "refusing 1 login link(s) that the register does not ask for, or on an account without the marker; nothing applied"
    for label, o in (("a link not in owned.json", {"links": {PAY: {"marked": True, "members": [member("other")]}}}),
                     ("an unmarked account", {"links": {PAY: {"marked": False, "members": [member("payments-api")]}}}),
                     ("an empty links", {"links": {}})):
        r = apply([wr], o)
        check(f"F5 apply: {label} refuses the whole plan, no call (case 16)", r["rc"] == 1 and refuse in r["out"]
              and not r["calls"], r["out"])
    r = apply([wr], "not json{")
    check("F5 apply: an unreadable owned.json is an error, nothing applied", r["rc"] == 1 and not r["calls"], r["out"])
    r = apply([wr], {})
    check("F5 apply: owned.json without links = today's checks only", r["rc"] == 0 and len(writes(r)) == 1, r["out"])
    r = apply([wr], None)
    check("F5 apply: no owned.json = today's checks only", r["rc"] == 0 and len(writes(r)) == 1, r["out"])
    bad = dict(wr, details=dict(wr["details"], service_account="payments-api-run"))
    r = apply([bad], own)
    check("F5 apply: today's -deployer check still runs first in the mode", r["rc"] == 1 and "not a <deployable>-deployer" in r["out"]
            and not r["calls"], r["out"])

    # ---- report and the last step
    plan_ro = [{"feature": "wif-link", "repo": "a", "action": "drift", "details": {"would": "add-wif-binding"}},
               {"feature": "wif-link", "repo": "a", "action": "unregistered-binding", "details": {}}]
    r = wf.run(R, {"plan.json": plan_ro}, env={"REPORT_ONLY": "true"})
    check("F5 report_only: the first line ends with the two numbers",
          "Examined **1** repo(s); **2** plan entr(ies); report_only: **1** difference(s), **1** extra." in r["summary"], r["summary"])
    r = wf.run(R, {"plan.json": plan_ro})
    check("F5 report without report_only: today's first line",
          "Examined **1** repo(s); **2** plan entr(ies).\n" in r["summary"] and "report_only" not in r["summary"], r["summary"])
    clean = [{"feature": "wif-link", "repo": "a", "action": "in-sync", "details": {}}]
    extra = [{"feature": "wif-link", "repo": "a", "action": "unregistered-binding", "details": {}}]
    drift = [{"feature": "wif-link", "repo": "a", "action": "drift", "details": {}}]
    for label, pl, reg, rc in (("in sync", clean, MODE_REG, 0), ("a drift", drift, OFF_REG, 1),
                               ("an extra line in the mode", extra, MODE_REG, 1), ("an extra line off", extra, OFF_REG, 0)):
        r = wf.run(L, {"plan.json": pl, "repos.yaml": reg})
        check(f"F5 last step: {label} gives exit {rc} (cases 20, 21)", r["rc"] == rc, r["out"])
    r = wf.run(L, {"plan.json": drift, "repos.yaml": OFF_REG})
    check("F5 last step: the error text", "::error::report_only: 1 difference(s), 0 extra" in r["out"], r["out"])
    check("F5: the last step and the apply step are conditioned on report_only",
          (wf.step(L) or {}).get("if") == "${{ inputs.report_only }}"
          and (wf.step(A) or {}).get("if") == "${{ !inputs.report_only }}")


def deployer_environment_cases():
    """The fetch, plan, first and last steps for a deployer with one Environment (register section 14)."""
    wf = Workflow("repos-wif-link.yml", "wif-link")
    F, P, L = "Fetch live state", "Plan", "Fail on a finding (report_only)"
    first = "Refuse unless repo-admin on the main branch"
    ok = {"ENVIRONMENT": "repo-admin", "REF": "refs/heads/main", "REGISTER_PATH": "repos.yaml"}
    for value in ("../x.yaml", "/etc/x", "a b"):
        r = wf.run(first, env=dict(ok, ENVIRONMENTS_REGISTER_PATH=value))
        check(f"F5 first step: environments_register_path {value!r} is refused",
              r["rc"] == 1 and f"::error::environments_register_path '{value}' is not a plain relative path" in r["out"],
              (r["rc"], r["out"]))
    for value in ("", "root/repos.yaml"):
        r = wf.run(first, env=dict(ok, ENVIRONMENTS_REGISTER_PATH=value))
        check(f"F5 first step: environments_register_path {value!r} passes", r["rc"] == 0, r["out"])
    step = wf.step(first) or {}
    check("F5 first step: the input reaches it, before the checkout",
          (step.get("env") or {}).get("ENVIRONMENTS_REGISTER_PATH") == "${{ inputs.environments_register_path }}"
          and wf.steps[0].get("name") == first, step.get("env"))
    on = wf.doc.get("on") or wf.doc.get(True)
    inp = on["workflow_call"]["inputs"].get("environments_register_path", {})
    check("F5 input environments_register_path: an optional string, empty by default",
          inp.get("type") == "string" and inp.get("default") == "" and inp.get("required") is False, inp)
    env = (wf.step(P) or {}).get("env") or {}
    check("F5 plan step: prune and environments_register_path are wired",
          env.get("PRUNE") == "${{ inputs.prune }}"
          and env.get("ENVIRONMENTS_REGISTER_PATH") == "${{ inputs.environments_register_path }}", env)

    reg = yaml.safe_load(OFF_REG)
    reg["defaults"]["environment"] = "stage"
    reg["defaults"]["mode"] = "enforce"
    for x in reg["repos"]:
        x["mode"] = "enforce"
        x["environments"] = [{"name": "stage", "branches": ["main"]}]
    keyed = yaml.safe_dump(reg)
    r = wf.run(F, {"repos.yaml": OFF_REG}, pols={PAY: {"etag": "e", "bindings": [
        {"role": "roles/x", "members": ["user:a@example.com"], "condition": {"title": "t"}}]}})
    st = json.loads(r["files"].get("state.json") or "{}")
    check("F5 fetch off: a condition is recorded on the account's entry",
          st.get("service_accounts", {}).get(PAY, {}).get("conditional") is True, st)
    subject = ("principal://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/subject/"
               "repo:Example-Org/payments-api:environment:stage" % (NUM, POOL))
    live = state(pay_bind=[LINK, {"role": LINK["role"], "members": [subject]}])
    for prune, verb in (("true", "remove-wif-binding"), ("false", "drift")):
        r = wf.run(P, {"repos.yaml": keyed, "state.json": live}, env={"PRUNE": prune})
        p = json.loads(r["files"].get("plan.json") or "[]")
        check(f"F5 plan step: prune {prune} plans {verb} for the whole-repo line",
              r["rc"] == 0 and [a["action"] for a in p if a["details"].get("service_account") == PAY] == [verb], r["out"])
        own = json.loads(r["files"].get("owned.json") or "{}")
        check(f"F5 plan step: owned.json holds the deployers map (prune {prune})",
              own.get("deployers", {}).get(PAY, {}).get("wanted") == subject and "links" not in own, own)
    other = yaml.safe_load(keyed)
    for x in other["repos"]:
        x["environments"] = []
    r = wf.run(P, {"repos.yaml": keyed, "state.json": live, "env.yaml": yaml.safe_dump(other)},
               env={"ENVIRONMENTS_REGISTER_PATH": "env.yaml"})
    p = json.loads(r["files"].get("plan.json") or "[]")
    own = json.loads(r["files"].get("owned.json") or "{}")
    check("F5 plan step: the environments register is read by the plan and by owned.json",
          r["rc"] == 0 and any(a["action"] == "environment-not-listed" for a in p)
          and own.get("deployers", {}).get(PAY, {}).get("fact") == "not-listed", (r["out"], own))
    for label, content, why in (("missing", None, "the file does not exist"), ("broken", "a: [", "not valid YAML"),
                                ("a list", "- a\n", "not a mapping")):
        files = {"repos.yaml": keyed, "state.json": live}
        if content is not None:
            files["env.yaml"] = content
        r = wf.run(P, files, env={"ENVIRONMENTS_REGISTER_PATH": "env.yaml"})
        check(f"F5 plan step: an environments register that is {label} gives its text and no plan",
              r["rc"] == 1 and f"error: register: environments_register_path env.yaml: {why}" in r["out"]
              and not r["files"].get("plan.json") and "owned.json" not in r["files"], (r["rc"], r["out"]))

    r = wf.run(P, {"repos.yaml": keyed, "state.json": live}, env={"PRUNE": "false"})
    r = wf.run("Report", {"plan.json": r["files"].get("plan.json") or "[]",
                          "owned.json": r["files"].get("owned.json") or "{}"})
    check("F5 report: the summary lists every account of the map with subject, fact and wanted_live",
          f"| {PAY} | `{subject}` | ok | true |" in r["summary"], r["summary"])

    plan_json = [{"feature": "wif-link", "repo": "payments-api", "action": "unregistered-binding",
                  "details": {"service_account": PAY, "role": LINK["role"], "member": "user:a@example.com"}}]
    env = {"REPORT_ONLY": "true"}
    r = wf.run(L, {"repos.yaml": OFF_REG, "plan.json": plan_json}, env=env)
    check("F5 last step: a missing owned.json counts as no map", r["rc"] == 0, (r["rc"], r["out"]))
    for label, own, rc in (("on a map account", {"deployers": {PAY: {}}}, 1),
                           ("on another account", {"deployers": {LED: {}}}, 0), ("an empty owned.json", {}, 0)):
        r = wf.run(L, {"repos.yaml": OFF_REG, "plan.json": plan_json, "owned.json": own}, env=env)
        check(f"F5 last step off: an extra line {label}: exit {rc}", r["rc"] == rc
              and ("::error::report_only: 0 difference(s), 1 extra" in r["out"]) is bool(rc), (r["rc"], r["out"]))


def s3_cases():
    """S3: the caller's checkout (the working directory) never feeds code into the install step or the F6 Report."""
    import re
    files = ("repos-service-accounts.yml", "repos-wif-link.yml", "repos-deploy-scope.yml", "repos-secrets.yml")
    for fn in files:
        doc = yaml.safe_load((ROOT / ".github" / "workflows" / fn).read_text())
        runs = [(s.get("name"), s.get("run") or "") for j in doc["jobs"].values() for s in j["steps"]]
        bad = [(n, l.strip()) for n, body in runs for l in body.splitlines()
               if re.search(r"python3 -m venv|python\" -m pip|python3 -c", l)]
        check(f"S3 {fn}: python3 -m venv, -m pip and python3 -c all run with -I", not bad, bad)
    # behaviour: root files named like the modules the install step imports are not run, and the venv still works
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        work = t / "work"
        work.mkdir()
        for mod in ("venv", "pip", "logging", "yaml"):
            (work / f"{mod}.py").write_text(f"open({str(t / ('ran-' + mod))!r}, 'w').write('x')\nraise SystemExit(7)\n")
        e = dict(os.environ)
        e["RUNNER_TEMP"] = str(t)
        steps = yaml.safe_load((ROOT / ".github" / "workflows" / "repos-wif-link.yml").read_text())["jobs"]["wif-link"]["steps"]
        step = next(s for s in steps if s.get("name") == "Install the pinned planner dependencies")
        lines = step["run"].splitlines()
        body = "\n".join(l for l in lines if "-m venv" in l or l.strip().startswith("set -")) + \
            '\n"$RUNNER_TEMP/venv/bin/python" -I -m pip --version\n"$RUNNER_TEMP/venv/bin/python" -I -c "import sys; print(sys.prefix)"\n'
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body], capture_output=True, text=True,
                           env=e, cwd=work)
        check("S3 a venv made with -I works (pip and python run from it)", p.returncode == 0 and str(t / "venv") in p.stdout,
              (p.returncode, p.stdout[-200:], p.stderr[-300:]))
        check("S3 a root venv.py, pip.py, logging.py or yaml.py of the caller is not run by the install step",
              not list(t.glob("ran-*")), [x.name for x in t.glob("ran-*")])
        # the F6 Report step, with a root yaml.py of the caller
        steps = yaml.safe_load((ROOT / ".github" / "workflows" / "repos-service-accounts.yml").read_text())[
            "jobs"]["service-accounts"]["steps"]
        rep = next(s for s in steps if s.get("name") == "Report")
        (work / "repos.yaml").write_text("version: 1\nservice_accounts: []\n")
        (work / "plan.json").write_text("[]")
        (work / "state.json").write_text('{"service_accounts": {}}')
        e.update({"REGISTER": "repos.yaml", "REPORT_ONLY": "false", "GITHUB_STEP_SUMMARY": str(t / "sum.md"),
                  "PATH": str(Path(sys.executable).parent) + ":" + e["PATH"]})
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", rep["run"]], capture_output=True,
                           text=True, env=e, cwd=work)
        check("S3 F6 Report: a root yaml.py of the caller is not run, the step ends 0", p.returncode == 0
              and not (t / "ran-yaml").exists(), (p.returncode, p.stderr[-300:]))


def main():
    f5()
    deployer_environment_cases()
    s3_cases()
    print(f"repos_mode_step: {RAN} checks, {len(FAILURES)} failed")
    for f in FAILURES:
        print("  FAIL " + f)
    return 1 if FAILURES or RAN == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
