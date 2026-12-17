#!/usr/bin/env python3
"""F8 (repos-secrets.yml, scripts/repos_secrets_plan.py) in the mode `accounts: project-owned` and with `report_only`
(docs/repos-secrets.md "In the mode", docs/repos-register.md 12.9 cases 18 to 22, plus the wait of 12.5).

The planner is run as shipped. Each `run:` body of the workflow is extracted as shipped and run under
`bash -eo pipefail` in a scratch dir with a stub `gcloud` (logs argv; answers the account list, `secrets describe`,
`secrets get-iam-policy`; `secrets add-iam-policy-binding` fails with ADD_FAIL when set) and the repo linked as
`.repos-src`. The retry sleep is 0 (REPOS_RETRY_SLEEP_SECONDS); the messages still say 20 s.
W2C_ROOT=<dir> runs the suite against another checkout (the red run against the unchanged files).

Usage:  python3 tests/run_repos_mode_secrets_tests.py
"""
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
ADMIN = f"repo-admin@{PROJECT}.iam.gserviceaccount.com"
MK = "[project-owned] "
FAILURES = []
RAN = 0

STUB = """#!%s
import json, os, sys
d = os.environ["STUB_DIR"]
a = sys.argv[1:]
open(d + "/calls.log", "a").write(chr(31).join(["gcloud"] + a) + chr(31) + "\\n")
if a[:3] == ["iam", "service-accounts", "list"]:
    print(open(d + "/list.json").read())
elif a[:3] == ["iam", "service-accounts", "describe"]:
    if os.environ.get("DESC_DENIED"):
        sys.stderr.write("ERROR: PERMISSION_DENIED: Permission 'iam.serviceAccounts.get' denied on resource (or it may not exist).\\n"); sys.exit(1)
    live = json.load(open(d + "/list.json"))
    if any(x["email"] == a[3] for x in live):
        print("{}")
    else:
        sys.stderr.write("NOT_FOUND: not found\\n"); sys.exit(1)
elif a[:2] == ["secrets", "describe"]:
    sec = json.load(open(d + "/secrets.json"))
    if a[2] in sec:
        if not os.environ.get("DESC_EMPTY"):
            print("{}")
    else:
        sys.stderr.write("NOT_FOUND: Secret not found\\n"); sys.exit(1)
elif a[:2] == ["secrets", "get-iam-policy"]:
    ans = os.environ.get("POL_ANSWER")
    if ans == "empty":
        pass
    elif ans == "noetag":
        print("{}")
    elif ans == "acab":
        print('{"etag":"ACAB"}')
    else:
        print(json.dumps({"etag": "e", "bindings": json.load(open(d + "/secrets.json"))[a[2]]}))
elif a[:2] == ["secrets", "remove-iam-policy-binding"] and os.environ.get("REMOVE_FAIL"):
    sys.stderr.write(os.environ["REMOVE_FAIL"] + "\\n"); sys.exit(1)
elif a[:2] == ["secrets", "add-iam-policy-binding"] and os.environ.get("ADD_FAIL"):
    sys.stderr.write(os.environ["ADD_FAIL"] + "\\n"); sys.exit(1)
"""


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {str(detail)[:700]}")


class Workflow:
    def __init__(self):
        self.doc = yaml.safe_load((ROOT / ".github" / "workflows" / "repos-secrets.yml").read_text())
        self.steps = self.doc["jobs"]["secrets"]["steps"]

    def step(self, name):
        return next((s for s in self.steps if s.get("name") == name), None)

    def run(self, name, files=None, env=None, live=None, secrets=None):
        s = self.step(name)
        if s is None:
            return {"rc": -1, "out": f"step '{name}' not found", "calls": [], "summary": "", "files": {}}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for d in ("bin", "stub", "work"):
                (tmp / d).mkdir()
            (tmp / "bin" / "gcloud").write_text(STUB % sys.executable)
            (tmp / "bin" / "gcloud").chmod(0o755)
            work = tmp / "work"
            (work / ".repos-src").symlink_to(ROOT)
            (tmp / "stub" / "list.json").write_text(json.dumps(live if live is not None else []))
            (tmp / "stub" / "secrets.json").write_text(json.dumps(secrets or {}))
            for fn, content in (files or {}).items():
                (work / fn).write_text(content if isinstance(content, str) else json.dumps(content))
            e = dict(os.environ)
            e.update({"PATH": f"{tmp / 'bin'}:{Path(sys.executable).parent}:{e['PATH']}", "STUB_DIR": str(tmp / "stub"),
                      "RUNNER_TEMP": str(work), "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"),
                      "PROJECT_ID": PROJECT, "REGISTER": "repos.yaml", "SERVICE_ACCOUNT": ADMIN, "REPORT_ONLY": "false",
                      "PRUNE": "false", "REPLICATION": "automatic", "REPOS_RETRY_SLEEP_SECONDS": "0"})
            e.update(env or {})
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", s["run"]],
                               capture_output=True, text=True, env=e, cwd=work)
            log = tmp / "stub" / "calls.log"
            calls = [l.split(SEP)[:-1] for l in log.read_text().splitlines()] if log.exists() else []
            summ = (tmp / "summary.md").read_text() if (tmp / "summary.md").exists() else ""
            return {"rc": p.returncode, "out": p.stdout + p.stderr, "calls": calls, "summary": summ,
                    "files": {x.name: x.read_text() for x in work.iterdir() if x.is_file()}}


def plan(reg_text, state, extra=()):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "r.yaml").write_text(reg_text)
        (Path(d) / "s.json").write_text(json.dumps(state))
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "repos_secrets_plan.py"), "--feature", "secrets",
                            "--register", str(Path(d) / "r.yaml"), "--state", str(Path(d) / "s.json"), *extra],
                           capture_output=True, text=True)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None), p.stderr


def acct(name, desc=None):
    a = {"email": f"{name}@{PROJECT}.iam.gserviceaccount.com"}
    if desc is not None:
        a["description"] = desc
    return a


def sa(n):
    return f"serviceAccount:{n}@{PROJECT}.iam.gserviceaccount.com"


MODE_REG = (FIX / "secrets-register-mode.yaml").read_text()
_off = yaml.safe_load(MODE_REG)
del _off["defaults"]["accounts"], _off["service_accounts"]
for _r in _off["repos"]:
    for _d in _r["deploys"]:
        _d.pop("also_deployed_by", None)
        _d.pop("invokers", None)
OFF_REG = yaml.safe_dump(_off)
NAMES = ["payments-api-run", "payments-api-deployer", "ledger-worker-run", "ledger-worker-deployer"]
LIVE = [acct(n, MK + "x") for n in NAMES] + [acct("repo-admin", "the admin")]
ACC = "roles/secretmanager.secretAccessor"
VM, VW = "roles/secretmanager.secretVersionManager", "roles/secretmanager.viewer"


def policy(d, extra=()):
    return [{"role": ACC, "members": [sa(d + "-run"), sa(d + "-deployer")]},
            {"role": VM, "members": [sa(d + "-deployer")]}, {"role": VW, "members": [sa(d + "-deployer")]},
            *extra]


EXTRA = {"role": "roles/secretmanager.secretAccessor", "members": ["user:someone@example.com"]}
SECRETS_OK = {"payments-api-env": policy("payments-api"), "ledger-worker-env": policy("ledger-worker")}
SECRETS_EXTRA = {"payments-api-env": policy("payments-api", [EXTRA]), "ledger-worker-env": policy("ledger-worker")}


def pstate(run_present=True, secrets=None, desc=MK + "x"):
    # in the mode the fetch step passes each account's description (S4); off, the value is ignored
    accts = {n: {"description": desc} for n in NAMES if run_present or n != "payments-api-run"}
    return {"project_id": PROJECT, "service_accounts": accts, "secrets": secrets or {}}


def sec_state(secrets):
    st = pstate()
    st["secrets"] = {k: {"iam": v} for k, v in secrets.items()}
    return st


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


def main():
    wf = Workflow()
    F, P, R, A = "Fetch live state", "Plan", "Report", "Apply (secrets and their policy lines only, in order)"
    L = "Fail on a finding (report_only)"

    # ---- planner, in the mode
    rc, out, err = plan(MODE_REG, pstate(run_present=False))
    check("P1 mode: a missing <d>-run is the 'run F6' error, exit 1, nothing planned (case 18)",
          rc == 1 and out is None and "error: payments-api: service account payments-api-run does not exist: run F6 "
          "(repos-service-accounts) first" in err and "needs-jgd" not in err, (rc, err))
    rc, out, err = plan(OFF_REG, pstate(run_present=False))
    check("P2 off: a missing <d>-run is still needs-jgd, exit 0",
          rc == 0 and any(a["action"] == "needs-jgd" for a in out), (rc, out, err))
    st = sec_state(SECRETS_EXTRA)
    rc, out, err = plan(MODE_REG, st)
    check("P3 mode, enforce: an extra line is drift{would: remove-secret-binding}, never a write",
          rc == 0 and [a for a in out if a["action"] == "drift"][0]["details"]["would"] == "remove-secret-binding"
          and not [a for a in out if a["action"] == "remove-secret-binding"], (rc, out))
    rc, out, err = plan(MODE_REG, st, ["--prune"])
    check("P4 mode, enforce with prune: the extra line is removed",
          rc == 0 and len([a for a in out if a["action"] == "remove-secret-binding"]) == 1, (rc, out))
    rc, out, err = plan(MODE_REG, st, ["--prune", "--report-only"])
    check("P5 --report-only ignores prune: drift only, no write verb",
          rc == 0 and not [a for a in out if a["action"] in ("remove-secret-binding", "create-secret", "add-secret-binding")]
          and len([a for a in out if a["action"] == "drift"]) == 1, (rc, out))
    rc, out, err = plan(MODE_REG, pstate())
    check("P6 without --report-only an enforce register still plans create-secret (today's behaviour)",
          rc == 0 and [a for a in out if a["action"] == "create-secret"], (rc, out))
    rc, out, err = plan(MODE_REG, pstate(), ["--report-only"])
    check("P7 --report-only: create-secret and add-secret-binding become drift",
          rc == 0 and {a["details"]["would"] for a in out if a["action"] == "drift"} == {"create-secret", "add-secret-binding"}
          and not [a for a in out if a["action"] in ("create-secret", "add-secret-binding")], (rc, out))
    rc, out, err = plan(OFF_REG, pstate(), ["--report-only"])
    check("P8 --report-only works off the mode too, no write verb",
          rc == 0 and not [a for a in out if a["action"] in ("create-secret", "add-secret-binding")], (rc, out))
    bad = MODE_REG.replace("accounts: project-owned", "accounts: other")
    rc, out, err = plan(bad, pstate())
    check("P9 the mode's rules are checked: a wrong defaults.accounts refuses the register",
          rc == 1 and out is None and "defaults.accounts must be project-owned" in err, (rc, err))
    rc, out, err = plan(MODE_REG, sec_state(SECRETS_OK))
    check("P10 mode: everything as wanted is in-sync, twice (case 19)",
          rc == 0 and [a["action"] for a in out] == ["in-sync", "in-sync"], (rc, out))

    # ---- S4: an account that is not marked is refused, before any write
    want_err = "is not marked [project-owned]: F8 writes no policy for an account that F6 did not create"
    for who in ("payments-api-run", "payments-api-deployer"):
        st = pstate()
        st["service_accounts"][who] = {"description": "made by the access side"}
        rc, out, err = plan(MODE_REG, st)
        check(f"S4 mode: an unmarked {who} gives exit 1 with the F7 text, nothing planned",
              rc == 1 and out is None and f"{who} {want_err}" in err and err.lstrip().startswith("error: "), (rc, err))
    st = pstate()
    st["service_accounts"]["ledger-worker-deployer"] = {}
    rc, out, err = plan(MODE_REG, st, ["--report-only"])
    check("S4 mode: a state without a description is not marked, report_only too",
          rc == 1 and out is None and "ledger-worker-deployer " + want_err in err, (rc, err))
    rc, out, err = plan(OFF_REG, pstate(desc="x"))
    check("S4 off: the marker is not looked at", rc == 0 and out, (rc, err))
    unm = [acct(n, "x") for n in NAMES] + [acct("repo-admin", "the admin")]
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=unm, secrets={})
    r2 = wf.run(P, {"repos.yaml": MODE_REG, "state.json": r["files"].get("state.json", "{}")})
    check("S4 workflow alone (no F6 before it): four unmarked accounts, Plan exit 1, no plan, no gcloud write",
          r["rc"] == 0 and r2["rc"] == 1 and want_err in r2["out"] and not r2["calls"], (r["rc"], r2["rc"], r2["out"][-300:]))
    st = json.loads(r["files"]["state.json"])
    check("S4 fetch mode: the state carries each account's description",
          all(st["service_accounts"][n].get("description") == "x" for n in NAMES), st)

    for i, (label, text) in enumerate(S2_CASES):
        r = wf.run(F, {"repos.yaml": s2_register(MODE_REG, i)}, live=LIVE, secrets=SECRETS_OK)
        check(f"S2 F8 fetch: {label}: exit 1 with the rule's text, no read, no wait, no traceback",
              r["rc"] == 1 and text in r["out"] and not r["calls"] and "Traceback" not in r["out"]
              and "state.json" not in r["files"], (r["rc"], r["out"][-300:], r["calls"][:2]))

    # ---- M1: a policy answer needs an etag
    for label, env in (("a policy {}", {"POL_ANSWER": "noetag"}), ("an empty policy answer", {"POL_ANSWER": "empty"}),
                       ("an empty `secrets describe` answer", {"DESC_EMPTY": "1"})):
        r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, secrets=SECRETS_OK, env=env)
        check(f"M1 F8 fetch mode: {label} is a failed read, no state.json", r["rc"] == 1 and "state.json" not in r["files"]
              and "Traceback" not in r["out"] and "error: " in r["out"], (r["rc"], r["out"][-300:]))
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, secrets=SECRETS_OK, env={"POL_ANSWER": "acab"})
    st = json.loads(r["files"].get("state.json") or "{}")
    check("M1 F8 fetch mode: {\"etag\":\"ACAB\"} is 'no lines'", r["rc"] == 0
          and all(v == {"iam": []} for v in st["secrets"].values()) and st["secrets"], (r["rc"], r["out"][-300:], st))
    r = wf.run(F, {"repos.yaml": OFF_REG}, live=[], secrets=SECRETS_OK, env={"POL_ANSWER": "noetag"})
    check("M1 F8 fetch off: a policy {} reads as before, exit 0", r["rc"] == 0, r["out"][-300:])

    # ---- fetch, in the mode
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, secrets=SECRETS_EXTRA)
    st = json.loads(r["files"].get("state.json", "{}"))
    check("F1 fetch mode: one account list, no per-account describe, exit 0",
          r["rc"] == 0 and sum(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]) == 1
          and not any(c[1:4] == ["iam", "service-accounts", "describe"] for c in r["calls"]), r["out"])
    check("F2 fetch mode: state holds the four accounts and both secrets with their lines",
          sorted(st.get("service_accounts", {})) == sorted(NAMES) and len(st["secrets"]["payments-api-env"]["iam"]) == 4, st)
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE[:-1], secrets=SECRETS_OK)
    check("F3 fetch mode: a list without repo-admin cannot be trusted, nothing written",
          r["rc"] == 1 and f"does not hold {ADMIN}" in r["out"] and "state.json" not in r["files"], r["out"])
    missing = [a for a in LIVE if not a["email"].startswith("payments-api-run@")]
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=missing, secrets=SECRETS_OK)
    check("F4 fetch mode: a <d>-run F6 did not create waits 22 tries, then the propagation message (W1)",
          r["rc"] == 1 and sum(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]) == 22
          and f"::error::payments-api-run@{PROJECT}.iam.gserviceaccount.com: still refused after 22 tries, 20 s apart"
          in r["out"], r["out"])
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=missing, secrets=SECRETS_OK, env={"REPORT_ONLY": "true"})
    check("F5 fetch report_only never waits (case 22): one read, the account is left out of the state, exit 0",
          r["rc"] == 0 and sum(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"]) == 1
          and "payments-api-run" not in json.loads(r["files"]["state.json"])["service_accounts"], r["out"])
    cond = {"payments-api-env": policy("payments-api", [{"role": ACC, "members": ["user:a@example.com"],
                                                         "condition": {"title": "t", "expression": "true"}}])}
    r = wf.run(F, {"repos.yaml": MODE_REG}, live=LIVE, secrets=cond)
    check("F6 fetch mode: a condition on the secret's policy stops the run, nothing written",
          r["rc"] == 1 and "error: payments-api-env: the policy carries an IAM condition; repos-secrets cannot manage "
          "conditional bindings, nothing was changed" in r["out"] and "state.json" not in r["files"], r["out"])
    # ---- fetch, off: today's reads
    r = wf.run(F, {"repos.yaml": OFF_REG}, live=LIVE, secrets=SECRETS_OK)
    check("F7 fetch off: a describe per account, no list, no wait, state as today",
          r["rc"] == 0 and not any(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"])
          and sum(c[1:4] == ["iam", "service-accounts", "describe"] for c in r["calls"]) == 4
          and sorted(json.loads(r["files"]["state.json"])["service_accounts"]) == sorted(NAMES), r["out"])
    r = wf.run(F, {"repos.yaml": OFF_REG}, live=missing, secrets=SECRETS_OK)
    check("F8 fetch off: a missing <d>-run is left out of the state (needs-jgd later), exit 0, no wait",
          r["rc"] == 0 and "payments-api-run" not in json.loads(r["files"]["state.json"])["service_accounts"], r["out"])
    # off: a denied read of one account is settled by the account list (docs/repos-register.md 12.5a)
    r = wf.run(F, {"repos.yaml": OFF_REG}, live=[acct("repo-admin"), acct("other")], secrets=SECRETS_OK, env={"DESC_DENIED": "1"})
    check("F8 fetch off: denied on missing accounts, the list lacks them: treated as missing, exit 0, the list was read",
          r["rc"] == 0 and any(c[1:4] == ["iam", "service-accounts", "list"] for c in r["calls"])
          and json.loads(r["files"]["state.json"])["service_accounts"] == {}, (r["rc"], r["out"][-300:]))
    r = wf.run(F, {"repos.yaml": OFF_REG}, live=LIVE, secrets=SECRETS_OK, env={"DESC_DENIED": "1"})
    check("F8 fetch off: denied on a listed account: stops with Google's text, no state",
          r["rc"] == 1 and "PERMISSION_DENIED" in r["out"] and "state.json" not in r["files"], (r["rc"], r["out"][-300:]))

    # ---- plan step
    r = wf.run(P, {"repos.yaml": MODE_REG, "state.json": sec_state(SECRETS_EXTRA)}, env={"REPORT_ONLY": "true", "PRUNE": "true"})
    pj = json.loads(r["files"].get("plan.json", "[]"))
    check("S1 plan step: report_only passes --report-only, so prune is ignored and no write verb is planned (case 20)",
          r["rc"] == 0 and pj and not [a for a in pj if a["action"] in ("remove-secret-binding", "create-secret", "add-secret-binding")], r["out"])
    r = wf.run(P, {"repos.yaml": MODE_REG, "state.json": sec_state(SECRETS_EXTRA)}, env={"PRUNE": "true"})
    pj = json.loads(r["files"].get("plan.json", "[]"))
    check("S2 plan step: without report_only, prune still removes the extra line",
          r["rc"] == 0 and len([a for a in pj if a["action"] == "remove-secret-binding"]) == 1, r["out"])

    # ---- report step
    def rep(reg, secrets, env=None, prune=False):
        st = sec_state(secrets)
        p = wf.run(P, {"repos.yaml": reg, "state.json": st}, env=dict(env or {}, PRUNE="true" if prune else "false"))
        return wf.run(R, {"repos.yaml": reg, "state.json": st, "plan.json": p["files"]["plan.json"], "mode.txt": p["files"]["mode.txt"]},
                      env=dict(env or {}, PRUNE="true" if prune else "false"))
    r = rep(MODE_REG, SECRETS_EXTRA)
    lines = r["summary"].splitlines()
    check("R1 report mode: today's first line, then Examined N secret(s); M extra policy line(s) (case 18)",
          "Examined **2** repo(s)" in r["summary"] and "Examined **2** secret(s); **1** extra policy line(s)." in r["summary"]
          and "report_only" not in r["summary"], r["summary"])
    check("R2 report mode: the extra line is a run warning",
          "::warning::payments-api: payments-api-env: extra line" in r["out"], r["out"])
    r = rep(MODE_REG, SECRETS_EXTRA, prune=True)
    check("R3 report mode: M counts a line prune removes in the same run (case 18)",
          "Examined **2** secret(s); **1** extra policy line(s)." in r["summary"], r["summary"])
    r = rep(MODE_REG, SECRETS_OK)
    check("R4 report mode: N=2 M=0 when nothing is extra, so 'none' is told from 'not looked at'",
          "Examined **2** secret(s); **0** extra policy line(s)." in r["summary"], r["summary"])
    r = rep(OFF_REG, SECRETS_EXTRA)
    check("R5 report off: no Examined-secret(s) line, today's first line",
          "secret(s)" not in r["summary"] and "Examined **2** repo(s); **" in r["summary"]
          and "report_only" not in r["summary"], r["summary"])
    r = rep(MODE_REG, SECRETS_EXTRA, env={"REPORT_ONLY": "true"})
    check("R6 report_only: the first line ends with the two numbers (case 20)",
          re.search(r"plan entr\(ies\)\. Prune: false; report_only: \*\*1\*\* difference\(s\), \*\*0\*\* extra\.", r["summary"]), r["summary"])
    r = rep(OFF_REG, SECRETS_EXTRA, env={"REPORT_ONLY": "true"})
    check("R7 report_only off the mode: the same suffix, no secrets line",
          "report_only: **1** difference(s), **0** extra." in r["summary"] and "secret(s)" not in r["summary"], r["summary"])

    # ---- the last step
    def last(reg, secrets, env=None):
        st = sec_state(secrets)
        p = wf.run(P, {"repos.yaml": reg, "state.json": st}, env={"REPORT_ONLY": "true"})
        return wf.run(L, {"repos.yaml": reg, "plan.json": p["files"]["plan.json"]}, env=env)
    r = last(MODE_REG, SECRETS_EXTRA)
    check("L1 an extra line alone gives exit 1 and the report_only error (cases 20, 21)",
          r["rc"] == 1 and "::error::report_only: 1 difference(s), 0 extra" in r["out"], r["out"])
    r = last(MODE_REG, SECRETS_OK)
    check("L2 in sync gives exit 0", r["rc"] == 0, r["out"])
    r = last(OFF_REG, SECRETS_EXTRA)
    check("L3 off the mode a drift also fails the run", r["rc"] == 1 and "1 difference(s)" in r["out"], r["out"])
    sj = wf.step(L)
    check("L4 the last step runs only with report_only, the apply step only without",
          sj is not None and "inputs.report_only" in str(sj.get("if")) and "!" not in str(sj.get("if"))
          and "!inputs.report_only" in str((wf.step(A) or {}).get("if", "")).replace(" ", ""), (sj, wf.step(A)))

    # ---- apply: the wait on a policy line (W2)
    add_plan = [{"feature": "secrets", "repo": "payments-api", "action": "add-secret-binding",
                 "details": {"secret": "payments-api-env", "role": ACC, "member": sa("payments-api-run")}}]
    refused = f"ERROR: Principal {sa('payments-api-run')[len('serviceAccount:'):]} does not exist (member not found)"
    r = wf.run(A, {"repos.yaml": MODE_REG, "plan.json": add_plan, "mode.txt": "project-owned\n"}, env={"ADD_FAIL": refused})
    adds = [c for c in r["calls"] if c[1:3] == ["secrets", "add-iam-policy-binding"]]
    check("A1 apply mode: a member not known yet (W2) is tried 22 times, then the job fails with the propagation message",
          r["rc"] == 1 and len(adds) == 22 and "still refused after 22 tries, 20 s apart" in r["out"], (r["rc"], len(adds), r["out"]))
    r = wf.run(A, {"repos.yaml": MODE_REG, "plan.json": add_plan, "mode.txt": "project-owned\n"})
    check("A2 apply mode: an accepted line is added once, exit 0",
          r["rc"] == 0 and len([c for c in r["calls"] if c[1:3] == ["secrets", "add-iam-policy-binding"]]) == 1, r["out"])
    r = wf.run(A, {"repos.yaml": OFF_REG, "plan.json": add_plan, "mode.txt": "\n"}, env={"ADD_FAIL": refused})
    adds = [c for c in r["calls"] if c[1:3] == ["secrets", "add-iam-policy-binding"]]
    check("A3 apply off: the refusal is not waited for, one call, exit 1 as today", r["rc"] == 1 and len(adds) == 1, (r["rc"], len(adds), r["out"]))

    rm_plan = [{"feature": "secrets", "repo": "payments-api", "action": "remove-secret-binding",
                "details": {"secret": "payments-api-env", "role": ACC, "member": "user:someone@example.com"}}]
    refused_rm = "ERROR: Principal user:someone@example.com does not exist (member not found)"
    r = wf.run(A, {"repos.yaml": MODE_REG, "plan.json": rm_plan, "mode.txt": "project-owned\n"},
               env={"REMOVE_FAIL": refused_rm, "PRUNE": "true"})
    rms = [c for c in r["calls"] if c[1:3] == ["secrets", "remove-iam-policy-binding"]]
    check("S5 F8 apply mode: a removal is never waited for: one call, exit 1, no propagation message",
          r["rc"] == 1 and len(rms) == 1 and "tries" not in r["out"], (r["rc"], len(rms), r["out"][-300:]))

    # ---- every inline interpreter isolates the caller's checkout
    inline = [(s.get("name"), m) for s in wf.steps for m in re.findall(r"python3 (-\S*)", s.get("run", "")) if m in ("-", "-c")]
    check("I1 every inline `python3 -` or `python3 -c` carries -I (it would be `python3 -I -`)",
          not inline and not [1 for s in wf.steps if re.search(r"python3 -c\b", s.get("run", ""))], inline)
    fs = wf.step(F)
    check("I2 the fetch step runs python3 -I and puts .repos-src/scripts on sys.path", fs is not None
          and "python3 -I -" in fs["run"] and ".repos-src" in fs["run"] and "sys.path.insert" in fs["run"], fs)

    print(f"{RAN} checks, {len(FAILURES)} failed")
    if FAILURES or RAN == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
