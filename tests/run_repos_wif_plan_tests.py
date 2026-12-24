#!/usr/bin/env python3
"""Red tests for the F5 planner `scripts/repos_wif_plan.py` (docs/repos-register.md §6 F5, §8).

IMPLEMENTER'S CONTRACT (the parts docs §7/§8 leave to the feature's fixtures):

  python3 scripts/repos_wif_plan.py --feature wif-link --register <repos.yaml> --state <state.json>

  state.json = {
    "project_number": "123456789",          # GCP project NUMBER (string), for the principalSet
    "pool": "example-pool",                 # workload identity pool id
    "service_accounts": {                   # keyed by SA account-id (the register's SA name)
      "<sa-name>": {"exists": true|false,
                    "policy": {"etag": "...", "bindings": [{"role": "...", "members": ["..."]}]}}
    }
  }
  A name absent from `service_accounts`, or with exists=false, is a missing SA -> error.

  Output / error / exit code: exactly docs §8 (stdout JSON array; on error empty stdout,
  `error: <sa-or-repo>: <reason>` lines on stderr, exit 1). Mode per repo = repo.mode, else
  defaults.mode, else `report`. A repo with >=1 write/drift action emits no `in-sync`; a repo whose
  SAs are all linked emits exactly one `in-sync`.

NOT COVERED (docs §8 is silent): what to do with a binding that is on the SA but not in the
register. §5.8 forbids removing it, §8 has no verb to report it. Raised to the owner as a question.

Test env: PLANNER=<path> overrides the planner script (used to prove the suite fails vs a `[]` stub).
Registers are written as JSON (valid YAML 1.2).

Usage:  python3 tests/run_repos_wif_plan_tests.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures-repos-wif"
PLANNER = Path(os.environ.get("PLANNER") or ROOT / "scripts" / "repos_wif_plan.py")

ROLE = "roles/iam.workloadIdentityUser"
POOL = "example-pool"
NUM = "123456789"
ALLOWED_VERBS = {"add-wif-binding", "in-sync", "skip", "drift", "unregistered-binding"}


def member(repo, org="Example-Org", pool=POOL, num=NUM):
    return ("principalSet://iam.googleapis.com/projects/%s/locations/global/"
            "workloadIdentityPools/%s/attribute.repository/%s/%s" % (num, pool, org, repo))


def register(repos, mode="enforce", **extra):
    reg = {"version": 1, "org": "Example-Org", "defaults": {"mode": mode}, "repos": repos}
    reg.update(extra)
    return reg


def repo(name, sas, **extra):
    """A repo entry linking `sas`. Unless `deploys` is given, each `<d>-deployer` is backed by a
    `cloud_run: d` deploy of the repo's own (the F5 own-deployer rule); use raw() to skip that."""
    r = {"name": name, "gcp": {"service_accounts": sas}}
    r["deploys"] = [{"cloud_run": s[:-len("-deployer")]} for s in sas if s.endswith("-deployer")]
    r.update(extra)
    return r


def raw(name, sas, **extra):
    r = {"name": name, "gcp": {"service_accounts": sas}}
    r.update(extra)
    return r


def sa(bindings=None, exists=True):
    return {"exists": exists, "policy": {"etag": "BwXXXX", "bindings": bindings or []}}


def state(sas, number=NUM, pool=POOL):
    return {"project_number": number, "pool": pool, "service_accounts": sas}


def add(r, s, mem=None):
    return {"feature": "wif-link", "repo": r, "action": "add-wif-binding",
            "details": {"service_account": s, "role": ROLE, "member": mem or member(r)}}


def drift(r, s, mem=None):
    return {"feature": "wif-link", "repo": r, "action": "drift",
            "details": {"would": "add-wif-binding", "service_account": s, "role": ROLE,
                        "member": mem or member(r)}}


def insync(r):
    return {"feature": "wif-link", "repo": r, "action": "in-sync", "details": {}}


def unreg(r, s, role, m):
    return {"feature": "wif-link", "repo": r, "action": "unregistered-binding",
            "details": {"service_account": s, "role": role, "member": m}}


def run(reg, st, tmp, reg_is_path=False, extra=()):
    d = Path(tmp)
    rp, sp = d / "repos.yaml", d / "state.json"
    if reg_is_path:
        rp, sp = reg, st
    else:
        rp.write_text(json.dumps(reg))
        sp.write_text(json.dumps(st))
    p = subprocess.run(
        [sys.executable, str(PLANNER), "--feature", "wif-link", "--register", str(rp),
         "--state", str(sp), *extra], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


FAILURES = []
COUNT = [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    if not ok:
        FAILURES.append("%s: %s" % (name, detail))


def plan(name, reg, st, extra=()):
    """Run expecting success; return the parsed action list or None."""
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(reg, st, t, extra=extra)
    if rc != 0:
        check(name, False, "exit %d, stderr=%r" % (rc, err[:200]))
        return None
    try:
        acts = json.loads(out)
    except ValueError:
        check(name, False, "stdout is not JSON: %r" % out[:200])
        return None
    return acts


def expect(name, reg, st, want, extra=()):
    acts = plan(name, reg, st, extra)
    if acts is not None:
        check(name, acts == want, "got %s" % json.dumps(acts))
    return acts


def expect_error(name, reg, st, needle, extra=()):
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(reg, st, t, extra=extra)
    lines = [ln for ln in err.splitlines() if ln.strip()]
    check(name + " (exit 1)", rc == 1, "exit %d" % rc)
    check(name + " (no stdout)", out.strip() == "", "stdout=%r" % out[:100])
    check(name + " (stderr format)", bool(lines) and all(ln.startswith("error: ") for ln in lines),
          "stderr=%r" % err[:200])
    check(name + " (names culprit)", needle in err, "stderr=%r" % err[:200])


# ---------------------------------------------------------------- test sign-in accounts (register section 13)
#
# The planner, the Fetch and Apply step bodies (as shipped, with a stub gcloud) and the Report step.

WORKFLOW = ROOT / ".github" / "workflows" / "repos-wif-link.yml"
PROJECT = "example-proj"
ADMIN = "repo-admin@%s.iam.gserviceaccount.com" % PROJECT
MK = "[project-owned] "
T_ = "api-tester"
DEP = "api-deployer"
PREFIX = ("principal://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/subject/repo:"
          % (NUM, POOL))
TEXT_SIGN = "sign-in line(s) on a test sign-in account that are not its one subject; nothing applied"
TEXT_DEPLOYER = "binding(s) on a service account that is not a <deployable>-deployer; nothing applied"
TEXT_RM = ("removal(s) of a sign-in line that is not a test sign-in account's own replaced or retired subject; "
           "nothing applied")
RM_VERB = "remove-wif-binding"


def subject(repo_name="project", env="e2e", pool=POOL, num=NUM):
    return ("principal://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/"
            "subject/repo:Example-Org/%s:environment:%s" % (num, pool, repo_name, env))


def treg(signin="live", mode="enforce", default="enforce", link_deployer=False, extra_repos=()):
    """A register in the mode: repo api-repo deploys `api`. signin: "live", "retired" or None (no key)."""
    dep = {"cloud_run": "api", "region": "europe-west1", "env_secret": True}
    if signin:
        dep["test_signin"] = dict({"repo": "project", "environment": "e2e"},
                                  **({"retire": True} if signin == "retired" else {}))
    r = {"name": "api-repo", "deploys": [dep]}
    if mode:
        r["mode"] = mode
    if link_deployer:
        r["gcp"] = {"service_accounts": [DEP]}
    repos = [r, *extra_repos]
    names = [d["cloud_run"] for x in repos for d in x.get("deploys") or []]
    return {"version": 1, "org": "Example-Org", "defaults": {"mode": default, "accounts": "project-owned"},
            "service_accounts": [{"name": "%s-%s" % (d, k), "description": "d"}
                                 for d in names for k in ("run", "deployer")],
            "repos": repos}


def tsa(*bindings, desc=MK + "x", exists=True):
    if not exists:
        return {"exists": False}
    return {"exists": True, "description": desc, "policy": {"etag": "e", "bindings": list(bindings)}}


def wif(*members, role=ROLE):
    return {"role": role, "members": list(members)}


def tstate(**tester):
    """api-deployer (marked, no line) plus the given accounts; keys use _ for -."""
    sas = {DEP: tsa()}
    sas.update({k.replace("_", "-"): v for k, v in tester.items()})
    return state(sas)


def tadd(member_=None, r="api-repo", s=T_):
    return add(r, s, member_ or subject())


def tdrift(would, member_, r="api-repo", s=T_):
    return {"feature": "wif-link", "repo": r, "action": "drift",
            "details": {"would": would, "service_account": s, "role": ROLE, "member": member_}}


def trm(member_, r="api-repo", s=T_):
    return {"feature": "wif-link", "repo": r, "action": RM_VERB,
            "details": {"service_account": s, "role": ROLE, "member": member_}}


def tester_plan_cases():
    want = subject()
    # add, and its mode: that of the repo that holds the key, never of the sign-in repo or of gcp.service_accounts
    expect("tester: missing line -> add", treg(), tstate(api_tester=tsa()), [tadd()])
    expect("tester: line present -> in-sync", treg(), tstate(api_tester=tsa(wif(want))), [insync("api-repo")])
    expect("tester: repo mode enforce over default report (no gcp.service_accounts)",
           treg(default="report"), tstate(api_tester=tsa()), [tadd()])
    expect("tester: repo mode report over default enforce",
           treg(mode="report"), tstate(api_tester=tsa()), [tdrift("add-wif-binding", want)])
    expect("tester: the sign-in repo's enforce does not count",
           treg(mode="report", extra_repos=[{"name": "project", "mode": "enforce"}]),
           tstate(api_tester=tsa()), [tdrift("add-wif-binding", want)])
    expect("tester: --report-only never a write verb", treg(), tstate(api_tester=tsa()),
           [tdrift("add-wif-binding", want)], extra=["--report-only"])

    # every other line is reported and never written
    for label, b in [("whole repo", wif(member("project"))),
                     ("other role", wif(want, role="roles/iam.serviceAccountTokenCreator")),
                     ("other pool", wif(subject(pool="p2"))),
                     ("other project number", wif(subject(num="999"))),
                     ("a person", wif("user:a@example.com"))]:
        bad = unreg("api-repo", T_, b["role"], b["members"][0])
        expect("tester: %s beside the wanted line -> reported only" % label, treg(),
               tstate(api_tester=tsa(wif(want), b) if b["role"] != ROLE else tsa(wif(want, *b["members"]))), [bad])
        expect("tester: %s alone -> add and report" % label, treg(), tstate(api_tester=tsa(b)), [tadd(), bad])

    # repo or environment changed: add the new line, then remove the old subject line of this pool
    old_env, old_repo = subject(env="staging"), subject(repo_name="old-repo")
    expect("tester: changed environment and repo -> add first, then remove", treg(),
           tstate(api_tester=tsa(wif(old_env, old_repo, subject(pool="p2")))),
           [tadd(), trm(old_env), trm(old_repo), unreg("api-repo", T_, ROLE, subject(pool="p2"))])
    expect("tester: changed, report -> two drifts", treg(mode="report"), tstate(api_tester=tsa(wif(old_env))),
           [tdrift("add-wif-binding", want), tdrift(RM_VERB, old_env)])

    # retired
    ret = tstate(api_tester=tsa(wif(want, old_env, member("project"))))
    expect("tester retired: every subject line of this pool removed, without prune", treg("retired"), ret,
           [trm(want), trm(old_env), unreg("api-repo", T_, ROLE, member("project"))])
    expect("tester live, same lines: the wanted one is not removed", treg(), ret,
           [trm(old_env), unreg("api-repo", T_, ROLE, member("project"))])
    expect("tester retired, report -> drift", treg("retired", mode="report"), tstate(api_tester=tsa(wif(want))),
           [tdrift(RM_VERB, want)])
    expect("tester retired, no line -> in-sync", treg("retired"), tstate(api_tester=tsa()), [insync("api-repo")])
    for label, st in (("absent from state", tstate()), ("exists false", tstate(api_tester=tsa(exists=False)))):
        expect("tester retired and deleted (%s) -> in-sync, exit 0" % label, treg("retired"), st,
               [insync("api-repo")])
        expect_error("tester live and missing (%s)" % label, treg(), st,
                     "error: api-tester: service account does not exist (F5 never creates one; use F6)")

    # unmarked: refused live or retired, in both modes
    for signin in ("live", "retired"):
        for extra in ([], ["--report-only"]):
            expect_error("tester unmarked, %s %s" % (signin, extra), treg(signin),
                         tstate(api_tester=tsa(desc="someone's")),
                         "error: api-tester: not marked [project-owned]: F5 links only accounts that F6 created",
                         extra=extra)

    # key removed: reported, nothing removed
    expect("key removed: marked tester is unregistered-binding, no removal", treg(None),
           tstate(api_tester=tsa(wif(want, member("project")))),
           [unreg("api-repo", T_, ROLE, want), unreg("api-repo", T_, ROLE, member("project"))])
    expect("marked tester of no deployable -> repo null", treg(None), tstate(gone_tester=tsa(wif(want))),
           [unreg(None, "gone-tester", ROLE, want)])
    expect("key removed, no line -> nothing", treg(None), tstate(api_tester=tsa()), [])
    expect("unmarked non-derived -tester is not examined", treg(None),
           tstate(api_tester=tsa(wif(want), desc="theirs")), [])

    # a service whose own name ends -tester is not a tester account
    web = {"name": "web", "gcp": {"service_accounts": ["web-tester-deployer"]},
           "deploys": [{"cloud_run": "web-tester", "region": "europe-west1"}]}
    old = wif(member("web"), subject())
    expect("service named x-tester: its deployer is a deployer (principalSet, nothing removed)",
           treg(None, extra_repos=[web]), tstate(web_tester_deployer=tsa(wif(subject()))),
           [add("web", "web-tester-deployer"), unreg("web", "web-tester-deployer", ROLE, subject())])
    expect("service named x-tester: a linked deployer is in-sync beside reported lines only",
           treg(None, extra_repos=[web]), tstate(web_tester_deployer=tsa(old)),
           [unreg("web", "web-tester-deployer", ROLE, subject())])


def owned(name, reg, st):
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(reg, st, t, extra=["--owned"])
    if rc != 0:
        check(name, False, "exit %d %r" % (rc, err[:300]))
        return None
    return json.loads(out)


def tester_owned_cases():
    two = {"name": "two", "deploys": [
        {"cloud_run": "ledger", "region": "europe-west1", "env_secret": True,
         "test_signin": {"repo": "project", "environment": "e2e", "retire": True}},
        {"cloud_run": "gone", "region": "europe-west1", "env_secret": True,
         "test_signin": {"repo": "project", "environment": "e2e", "retire": True}}]}
    st = tstate(api_tester=tsa(wif(subject(env="old"))), ledger_tester=tsa(), ledger_deployer=tsa(), gone_deployer=tsa(),
                orphan_tester=tsa(wif(subject())))
    got = owned("owned.json: testers", treg(link_deployer=True, extra_repos=[two]), st)
    want = {"links": {
        DEP: {"marked": True, "members": [member("api-repo")]},
        T_: {"marked": True, "tester": True, "retired": False, "members": [subject()]},
        "ledger-tester": {"marked": True, "tester": True, "retired": True, "members": []}}}
    check("owned.json: the settled shape; no deleted retired tester, no orphan", got == want, json.dumps(got))


# ---- the step bodies, as shipped

STUB = """#!/bin/bash
{ printf '%s\\x1f' "$@"; echo; } >> "$STUB_DIR/calls.log"
if [ "$3" = "list" ]; then
  cat "$STUB_DIR/list.json"
elif [ "$3" = "get-iam-policy" ]; then
  n="${4%%@*}"
  k=$(( $(cat "$STUB_DIR/reads" 2>/dev/null || echo 0) + 1 )); echo "$k" > "$STUB_DIR/reads"
  if [ -f "$STUB_DIR/read-$k" ]; then
    if [ "$(cat "$STUB_DIR/read-$k")" = "FAIL" ]; then echo "ERROR: PERMISSION_DENIED: no" >&2; exit 1; fi
    cat "$STUB_DIR/read-$k"
  elif [ -f "$STUB_DIR/pol-$n.json" ]; then cat "$STUB_DIR/pol-$n.json"; else echo '{"etag": "e"}'; fi
elif [ -n "${WRITE_FAIL:-}" ]; then
  echo "$WRITE_FAIL" >&2; exit 1
fi
exit 0
"""


def step_body(prefix):
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["wif-link"]["steps"]
    return next((s["run"] for s in steps if s.get("name", "").startswith(prefix)),
                "echo 'no step %s'; exit 97" % prefix.replace("'", ""))


def run_step(prefix, files, env=None, live=(), pols=None, reads=None):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for d in ("bin", "stub", "work"):
            (t / d).mkdir()
        (t / "bin" / "gcloud").write_text(STUB)
        (t / "bin" / "gcloud").chmod(0o755)
        work = t / "work"
        (work / ".repos-src").symlink_to(ROOT)
        (t / "stub" / "list.json").write_text(json.dumps(list(live)))
        for n, pol in (pols or {}).items():
            (t / "stub" / ("pol-%s.json" % n)).write_text(json.dumps(pol))
        for i, pol in enumerate(reads or []):                       # the i-th get-iam-policy of the step
            (t / "stub" / ("read-%d" % (i + 1))).write_text(pol if isinstance(pol, str) else json.dumps(pol))
        for fn, content in files.items():
            (work / fn).write_text(content if isinstance(content, str) else json.dumps(content))
        e = dict(os.environ)
        e.update({"PATH": "%s:%s:%s" % (t / "bin", Path(sys.executable).parent, e["PATH"]), "STUB_DIR": str(t / "stub"),
                  "PROJECT_ID": PROJECT, "POOL": POOL, "PROJECT_NUMBER": NUM, "REGISTER": "repos.yaml",
                  "SERVICE_ACCOUNT": ADMIN, "REPORT_ONLY": "false", "GITHUB_STEP_SUMMARY": str(t / "sum.md"),
                  "REPOS_RETRY_SLEEP_SECONDS": "0"})
        e.update(env or {})
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step_body(prefix)],
                           capture_output=True, text=True, env=e, cwd=work)
        log = t / "stub" / "calls.log"
        calls = [ln.split("\x1f")[:-1] for ln in log.read_text().splitlines()] if log.exists() else []
        return {"rc": p.returncode, "out": p.stdout + p.stderr, "calls": calls,
                "summary": (t / "sum.md").read_text() if (t / "sum.md").exists() else "",
                "state": (work / "state.json").read_text() if (work / "state.json").exists() else None,
                "files": {x.name: x.read_text() for x in work.iterdir() if x.is_file()}}


def apply(plan_json, own, env=None):
    files = {"plan.json": plan_json}
    if own is not None:
        files["owned.json"] = own
    return run_step("Apply (", files, env=env)


def gcall(verb, s, m):
    return ["iam", "service-accounts", verb + "-iam-policy-binding", "%s@%s.iam.gserviceaccount.com" % (s, PROJECT),
            "--member=" + m, "--role=" + ROLE, "--project=" + PROJECT, "--quiet"]


def entry(members, retired=False, marked=True, tester=True):
    return {"marked": marked, "tester": tester, "retired": retired, "members": members}


def tester_apply_cases():
    want, old = subject(), subject(env="staging")
    live_own = {"links": {T_: entry([want]), DEP: {"marked": True, "members": [member("api-repo")]}}}
    ret_own = {"links": {T_: entry([], retired=True)}}
    good = tadd()
    add_call, rm_call = gcall("add", T_, want), gcall("remove", T_, old)

    def refused(name, plan_json, own, text, env=None):
        r = apply(plan_json, own, env)
        check("apply refuses: " + name, r["rc"] != 0 and text in r["out"] and r["calls"] == [],
              (r["rc"], r["out"][-300:], r["calls"]))

    r = apply([good], live_own)
    check("apply: the one subject line of a tester is written", r["rc"] == 0 and r["calls"] == [add_call],
          (r["out"], r["calls"]))
    for label, m in (("whole-repo member", member("project")), ("another environment", old),
                     ("another pool", subject(pool="p2")), ("a person", "user:a@example.com")):
        refused("add of %s on a tester" % label, [tadd(m)], live_own, "refusing 1 " + TEXT_SIGN)
    refused("add on a retired tester", [good], ret_own, "refusing 1 " + TEXT_SIGN)
    refused("a wanted member that is not this pool's prefix", [tadd(member("project"))],
            {"links": {T_: entry([member("project")])}}, "refusing 1 " + TEXT_SIGN)
    for label, own in (("no owned.json", None), ("owned.json without links", {}), ("an empty links", {"links": {}}),
                       ("an entry without tester", {"links": {T_: {"marked": True, "members": [want]}}}),
                       ("tester false", {"links": {T_: entry([want], tester=False)}})):
        refused("add on a -tester, %s" % label, [good], own, "refusing 1 " + TEXT_DEPLOYER)
    refused("an unmarked tester entry", [good], {"links": {T_: entry([want], marked=False)}},
            "or on an account without the marker")

    # removals
    r = apply([good, trm(old)], live_own)
    check("apply: add, then remove the old subject line",
          r["rc"] == 0 and r["calls"] == [add_call, rm_call], (r["out"], r["calls"]))
    r = apply([good, trm(old)], live_own, env={"WRITE_FAIL": "ERROR: boom"})
    check("apply: a failed add stops before the removal", r["rc"] != 0 and r["calls"] == [add_call], r["calls"])
    r = apply([trm(want), trm(old)], ret_own)
    check("apply: a retired tester's subject lines are removed",
          r["rc"] == 0 and r["calls"] == [gcall("remove", T_, want), rm_call], (r["out"], r["calls"]))
    refused("the same two removals without retire", [trm(want), trm(old)], live_own, "refusing 1 " + TEXT_RM)
    gone = ("ERROR: (gcloud.iam.service-accounts.remove-iam-policy-binding) Policy binding with the specified "
            "principal, role, and condition not found!")
    said = "%s@%s.iam.gserviceaccount.com: the sign-in line is already removed" % (T_, PROJECT)
    r = apply([trm(old), trm(want)], ret_own, env={"WRITE_FAIL": gone})
    check("apply: a removal of a line that is already gone is done: one try each, logged, the run goes on",
          r["rc"] == 0 and r["calls"] == [rm_call, gcall("remove", T_, want)] and r["out"].count(said) == 2
          and "waiting" not in r["out"], (r["rc"], len(r["calls"]), r["out"][-400:]))
    r = apply([good], live_own, env={"WRITE_FAIL": gone})
    check("apply: the same text on an add keeps its meaning (W1, 22 tries, exit 1)",
          r["rc"] == 1 and r["calls"] == [add_call] * 22 and "already removed" not in r["out"],
          (r["rc"], len(r["calls"]), r["out"][-300:]))
    r = apply([good, trm(old)], live_own)
    check("apply: an add logs its line as before, a removal has its own text",
          r["rc"] == 0 and ("add-wif-binding %s <- %s\n" % (T_, want)) in r["out"]
          and ("remove-wif-binding %s: %s\n" % (T_, old)) in r["out"], r["out"])

    # without test_signin: what F5 prints is what it printed before the key existed
    one, two = member("one"), member("two")
    plain = [{"feature": "wif-link", "repo": "a", "action": "add-wif-binding",
              "details": {"service_account": n, "role": ROLE, "member": m}}
             for n, m in (("one-aa-deployer", one), ("two-bb-deployer", two))]
    r = apply(plain, None)
    check("no key: the apply log is exactly the old one",
          r["rc"] == 0 and r["out"] == "write actions to apply: 2\nadd-wif-binding one-aa-deployer <- %s\n"
          "add-wif-binding two-bb-deployer <- %s\n" % (one, two)
          and r["calls"] == [gcall("add", "one-aa-deployer", one), gcall("add", "two-bb-deployer", two)], r["out"])
    r = run_step("Report", {"plan.json": plain})
    check("no key: the report's log and summary are exactly the old ones",
          r["rc"] == 0 and r["out"] == ""
          and r["summary"] == "## repos-wif-link\n\nExamined **1** repo(s); **2** plan entr(ies).\n\n"
          "| repo | action | details |\n|---|---|---|\n" + "".join(
              "| a | add-wif-binding | `%s` |\n" % json.dumps(a["details"], separators=(",", ":")) for a in plain),
          (r["out"], r["summary"]))

    r = apply([trm(old)], live_own, env={"WRITE_FAIL": "ERROR: NOT_FOUND: Service account x does not exist"})
    check("apply: a removal waits like an addition (W1, 22 tries)",
          r["rc"] == 1 and r["calls"] == [rm_call] * 22, (r["rc"], len(r["calls"]), r["out"][-300:]))

    owner_role = trm(old)
    owner_role["details"]["role"] = "roles/owner"
    for label, bad, own in (
            ("a line of another pool", trm(subject(env="staging", pool="p2")), live_own),
            ("a line of another project number", trm(subject(env="staging", num="999")), live_own),
            ("another role", owner_role, live_own),
            ("the wanted line of a live tester", trm(want), live_own),
            ("a whole-repo line", trm(member("project")), ret_own),
            ("a person", trm("user:a@example.com"), ret_own),
            ("a deployer's line", trm(old, s=DEP), live_own),
            ("an account not in owned.json", trm(old, s="other-tester"), live_own),
            ("no owned.json", trm(old), None),
            ("owned.json without links", trm(old), {}),
            ("an unmarked tester", trm(old), {"links": {T_: entry([], retired=True, marked=False)}}),
            ("tester false", trm(old), {"links": {T_: entry([], retired=True, tester=False)}}),
            ("an entry without members", trm(old), {"links": {T_: {"marked": True, "tester": True}}})):
        refused("removal of " + label, [good, bad] if own is live_own else [bad], own, "refusing 1 " + TEXT_RM)
    # the prefix comes from the workflow's inputs, not from the plan or owned.json
    refused("a removal when the pool input differs", [trm(old)], ret_own, "refusing 1 " + TEXT_RM, env={"POOL": "p2"})
    refused("a removal when the project number input differs", [trm(old)], ret_own, "refusing 1 " + TEXT_RM,
            env={"PROJECT_NUMBER": "999"})
    refused("an unknown verb beside a good removal", [trm(old), dict(good, action="set-iam-policy")], ret_own,
            "outside the allow-list")
    r = apply([tdrift("add-wif-binding", want), tdrift(RM_VERB, old)], live_own)
    check("apply: report mode writes and removes nothing", r["rc"] == 0 and r["calls"] == [], r["calls"])

    # plan -> owned.json -> apply, on one register and state
    st = tstate(api_tester=tsa(wif(want)))
    removal = plan("retire: plan", treg("retired"), st)
    check("retire: plans the removal", removal == [trm(want)], removal)
    r = apply(removal, owned("retire: owned", treg("retired"), st))
    check("retire: the apply step accepts it", r["rc"] == 0 and r["calls"] == [gcall("remove", T_, want)], r["out"])
    refused("the retired plan against the live register's owned.json", removal or [], owned("o", treg(), st),
            "refusing 1 " + TEXT_RM)


def tester_fetch_report_cases():
    def acct(n, d=MK + "x"):
        return {"email": "%s@%s.iam.gserviceaccount.com" % (n, PROJECT), "description": d}

    base = [acct("api-deployer"), acct("repo-admin", "admin")]

    def fetch(reg, live, **kw):
        r = run_step("Fetch live state", {"repos.yaml": reg}, live=live, **kw)
        r["sas"] = json.loads(r["state"] or "{}").get("service_accounts", {})
        r["read"] = sorted(c[3].split("@")[0] for c in r["calls"] if c[2] == "get-iam-policy")
        r["lists"] = sum(c[2] == "list" for c in r["calls"])
        return r

    r = fetch(treg(), base + [acct(T_), acct("gone-tester"), acct("theirs-tester", "theirs")],
              pols={T_: {"etag": "e", "bindings": [wif(subject())]}})
    check("fetch: reads the derived tester and a marked orphan, not an unmarked stranger",
          r["rc"] == 0 and r["read"] == ["api-deployer", T_, "gone-tester"] and "theirs-tester" not in r["sas"]
          and r["sas"][T_]["policy"]["bindings"] == [wif(subject())], (r["rc"], r["read"], r["out"][-300:]))
    r = fetch(treg(), base)
    check("fetch: a live tester that is missing is waited for, then 'has F6 created it?'",
          r["rc"] == 1 and r["lists"] == 22 and "has F6 created it?" in r["out"], (r["lists"], r["out"][-300:]))
    r = fetch(treg(), base, env={"REPORT_ONLY": "true"})
    check("fetch: report_only does not wait for it", r["rc"] == 0 and r["lists"] == 1
          and r["sas"].get(T_) == {"exists": False}, (r["rc"], r["lists"], r["out"][-300:]))
    r = fetch(treg("retired"), base)
    check("fetch: a retired tester that is deleted is not waited for",
          r["rc"] == 0 and r["lists"] == 1 and r["sas"].get(T_) == {"exists": False}, (r["lists"], r["out"][-300:]))
    r = fetch(treg("retired"), base + [acct(T_)])
    check("fetch: a retired tester that exists is read", r["rc"] == 0 and T_ in r["read"], r["out"][-300:])
    r = fetch(treg(), base + [acct(T_, "theirs")])
    check("fetch: an unmarked derived tester reaches the planner with its description",
          r["rc"] == 0 and r["sas"].get(T_, {}).get("description") == "theirs", (r["sas"], r["out"][-300:]))
    r = fetch(treg(), base + [acct(T_)], pols={T_: {"etag": "e", "bindings": [
        dict(wif(subject()), condition={"title": "t"})]}})
    check("fetch: a condition on a tester stops the run",
          r["rc"] == 1 and "error: api-tester: the policy carries an IAM condition" in r["out"]
          and r["state"] is None, r["out"][-300:])

    r = run_step("Report", {"plan.json": [unreg(None, "gone-tester", ROLE, subject()), insync("api-repo")]})
    check("report: a null repo is not counted as a repo examined",
          r["rc"] == 0 and "Examined **1** repo(s); **2** plan" in r["summary"], r["summary"])


# ---------------------------------------------------------------- one Environment per deployer (register section 14)

K = "payments-api"
D = "payments-api-deployer"
WHOLE = member(K)
SUB = subject(K, "stage")
OWN_PREFIX = PREFIX + "Example-Org/payments-api:"
TEXT_DADD = "sign-in line(s) on a deployer that are not the one line the register asks for; nothing applied"
TEXT_DRM = ("removal(s) of a deployer's sign-in line: a removal needs prune: true, the wanted line live, and a line "
            "of its own repo that is not the wanted one; nothing applied")
COND_ERR = ("error: payments-api-deployer: the policy carries an IAM condition; repos-wif-link cannot manage "
            "conditional bindings, nothing was changed")
CASES = Path(__file__).resolve().parent / "fixtures-main-only" / "cases.json"
_UNSET = object()


def krepo(env="stage", envs=_UNSET, **extra):
    """payments-api, its one service and its deployer; env None = no `environment` key."""
    dep = {"cloud_run": K, "region": "europe-west1"}
    if env:
        dep["environment"] = env
    r = {"name": K, "gcp": {"service_accounts": [D]}, "deploys": [dep],
         "environments": [{"name": env or "stage", "branches": ["main"]}] if envs is _UNSET else envs}
    r.update(extra)
    return r


def kreg(env="stage", envs=_UNSET, mode="enforce", **extra):
    return register([krepo(env, envs, **extra)], mode=mode)


def kst(*members):
    return state({D: sa([wif(*members)] if members else [])})


def kadd(m=SUB):
    return add(K, D, m)


def krm(m=WHOLE, r=K, s=D):
    return {"feature": "wif-link", "repo": r, "action": RM_VERB,
            "details": {"service_account": s, "role": ROLE, "member": m}}


def kdrm(m=WHOLE):
    return {"feature": "wif-link", "repo": K, "action": "drift",
            "details": {"would": RM_VERB, "service_account": D, "role": ROLE, "member": m}}


def nl(fact, env="stage", r=K, s=D):
    return {"feature": "wif-link", "repo": r, "action": "environment-not-listed",
            "details": {"service_account": s, "environment": env, "fact": fact}}


def dentry(**over):
    e = {"repo": K, "subject": SUB, "whole_repo": WHOLE, "own_prefix": OWN_PREFIX, "fact": "ok", "wanted": SUB,
         "wanted_live": True, "marked": None}
    e.update(over)
    return e


def down(**over):
    return {"deployers": {D: dentry(**over)}}


def pol(*members):
    return {"etag": "e", "bindings": [wif(*members)] if members else []}


def pipeline(reg, st, ro=False, env=None, files=None):
    """The Plan step as shipped on a register and a state; its result holds plan.json and owned.json."""
    e = {"REPORT_ONLY": "true" if ro else "false"}
    e.update(env or {})
    return run_step("Plan", dict({"repos.yaml": reg, "state.json": st}, **(files or {})), env=e)


def after_plan(prefix, p, reg, ro=False, env=None):
    files = {n: p["files"].get(n, "") for n in ("plan.json", "owned.json")}
    files["repos.yaml"] = reg
    e = {"REPORT_ONLY": "true" if ro else "false", "ENVIRONMENTS_REGISTER": "repos.yaml"}
    e.update(env or {})
    return run_step(prefix, files, env=e)


def napply(name, plan_json, own, text, prune="true", env=None):
    r = apply(plan_json, own, dict({"PRUNE": prune}, **(env or {})))
    check(name, r["rc"] != 0 and text in r["out"] and r["calls"] == [], (r["rc"], r["out"][-300:], r["calls"]))


def writes(r):
    return [c for c in r["calls"] if c[2].endswith("-iam-policy-binding")]


def with_env_file(fn):
    """Run fn with the flags naming a separate, enforce register F9 reads (the pair's own repo may be `report`)."""
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "env.yaml"
        p.write_text(json.dumps(kreg()))
        fn(["--environments-register", str(p)])


def mreg(env="stage"):
    reg = treg(signin=None, link_deployer=True)
    reg["repos"][0]["deploys"][0]["environment"] = env
    reg["repos"][0]["environments"] = [{"name": env, "branches": ["main"]}]
    return reg


def deployer_subject_member_planned():
    n = "deployer_subject_member_planned"
    want = subject("api-repo", "stage")
    expect(n + ": in the mode", mreg(), tstate(), [add("api-repo", DEP, want)])
    expect(n + ": in the mode, live -> in-sync", mreg(), state({DEP: tsa(wif(want))}), [insync("api-repo")])


def deployer_subject_member_planned_outside_the_mode():
    n = "deployer_subject_member_planned_outside_the_mode"
    expect(n, kreg(), kst(), [kadd()])
    with_env_file(lambda f: expect(n + ": report", kreg(mode="report"), kst(), [drift(K, D, SUB)], extra=f))
    expect(n + ": one register in report: F9 writes no rule there", kreg(mode="report"), kst(), [nl("report")])
    expect(n + ": --report-only", kreg(), kst(), [drift(K, D, SUB)], extra=["--report-only"])
    reg = kreg(env=None)
    reg["defaults"]["environment"] = "stage"
    expect(n + ": defaults.environment", reg, kst(), [kadd()])
    expect(n + ": second run is in-sync", kreg(), kst(SUB), [insync(K)])


def whole_repo_line_kept_without_prune():
    n = "whole_repo_line_kept_without_prune"
    expect(n, kreg(), kst(WHOLE, SUB), [kdrm()])
    expect(n + ": add first, then the difference", kreg(), kst(WHOLE, "user:a@example.com"),
           [kadd(), kdrm(), unreg(K, D, ROLE, "user:a@example.com")])


def whole_repo_line_removed_with_prune():
    n = "whole_repo_line_removed_with_prune"
    expect(n, kreg(), kst(WHOLE, SUB), [krm()], extra=["--prune"])
    with_env_file(lambda f: expect(n + ": report never writes", kreg(mode="report"), kst(WHOLE, SUB), [kdrm()],
                                   extra=f + ["--prune"]))
    expect(n + ": --report-only never writes", kreg(), kst(WHOLE, SUB), [kdrm()], extra=["--prune", "--report-only"])


def prune_waits_for_a_live_subject_line():
    expect("prune_waits_for_a_live_subject_line", kreg(), kst(WHOLE), [kadd(), kdrm()], extra=["--prune"])


def environment_changed():
    n = "environment_changed"
    old = subject(K, "prod")
    expect(n + ": add, the old line waits", kreg(), kst(old), [kadd(), kdrm(old)], extra=["--prune"])
    expect(n + ": without prune", kreg(), kst(old, SUB), [kdrm(old)])
    expect(n + ": with prune", kreg(), kst(old, SUB), [krm(old)], extra=["--prune"])


def key_removed_subject_line_pruned():
    n = "key_removed_subject_line_pruned"
    reg = kreg(env=None)
    expect(n + ": the whole-repo line comes back first", reg, kst(SUB), [add(K, D), kdrm(SUB)], extra=["--prune"])
    expect(n + ": without prune", reg, kst(SUB, WHOLE), [kdrm(SUB)])
    expect(n + ": with prune", reg, kst(SUB, WHOLE), [krm(SUB)], extra=["--prune"])
    got = owned(n + ": owned", reg, kst(SUB, WHOLE))
    check(n + ": the account is in the map, the whole-repo line wanted",
          got == down(subject=None, fact=None, wanted=WHOLE), got)


def prune_never_removes_a_line_of_another_repo():
    n = "prune_never_removes_a_line_of_another_repo"
    others = [subject("payments-api-2", "stage"), member("payments-api-2"), subject("ledger", "stage"),
              subject(K, "stage", pool="p2"), PREFIX + "Example-Org@1/payments-api@2:environment:stage"]
    expect(n, kreg(), kst(SUB, *others), [unreg(K, D, ROLE, m) for m in others], extra=["--prune"])
    for m in others:
        napply(n + ": the apply step refuses " + m[-60:], [krm(m)], down(), "refusing 1 " + TEXT_DRM)
    reg = kreg(env=None)
    theirs = subject("ledger", "stage")
    expect(n + ": no key, another repo's subject line is only reported", reg, kst(WHOLE, theirs),
           [unreg(K, D, ROLE, theirs)], extra=["--prune"])
    check(n + ": and does not put the account into the map", owned(n, reg, kst(WHOLE, theirs)) == {}, "")


def subject_line_not_planned_for_an_unlisted_environment():
    n = "subject_line_not_planned_for_an_unlisted_environment"
    reg = kreg(envs=[{"name": "prod", "branches": ["main"]}])
    expect(n, reg, kst(), [nl("not-listed")])
    expect(n + ": report mode too", kreg(mode="report"), kst(), [nl("report")])


def prune_plans_nothing_for_an_unlisted_environment():
    n = "prune_plans_nothing_for_an_unlisted_environment"
    reg = kreg(envs=[])
    expect(n, reg, kst(WHOLE, SUB), [nl("not-listed")], extra=["--prune"])
    expect(n + ": an extra line is still reported", reg, kst(WHOLE, "user:a@example.com"),
           [nl("not-listed"), unreg(K, D, ROLE, "user:a@example.com")], extra=["--prune"])
    got = owned(n + ": owned", reg, kst(WHOLE, SUB))
    check(n + ": nothing is wanted", got == down(fact="not-listed", wanted=None, wanted_live=False), got)


def owned_check_covers_deployers_outside_the_mode():
    n = "owned_check_covers_deployers_outside_the_mode"
    got = owned(n, kreg(), kst(WHOLE))
    check(n + ": deployers, and no links", got == down(wanted_live=False), got)
    want = subject("api-repo", "stage")
    got = owned(n + ": mode", mreg(), state({DEP: tsa(wif(want))}))
    check(n + ": in the mode links holds the wanted line and marked is set",
          got is not None and got["links"] == {DEP: {"marked": True, "members": [want]}}
          and got["deployers"][DEP]["marked"] is True and got["deployers"][DEP]["wanted"] == want, got)
    reg = mreg()
    reg["repos"][0]["environments"] = []
    got = owned(n + ": mode, not listed", reg, state({DEP: tsa()}))
    check(n + ": in the mode an unlisted Environment gives no members",
          got is not None and got["links"] == {DEP: {"marked": True, "members": []}}, got)


def raw_out(reg, st, extra=()):
    with tempfile.TemporaryDirectory() as t:
        return run(reg, st, t, extra=extra)


def no_environment_key_same_plan_as_today():
    n = "no_environment_key_same_plan_as_today"
    theirs = subject("ledger", "stage")
    reg = kreg(env=None)
    for label, st, plan_want in (("missing line", kst(), [add(K, D)]), ("linked", kst(WHOLE), [insync(K)]),
                                 ("another repo's subject line", kst(WHOLE, theirs), [unreg(K, D, ROLE, theirs)])):
        for extra in ([], ["--prune"]):
            with tempfile.TemporaryDirectory() as t:
                (Path(t) / "env.yaml").write_text(json.dumps(reg))
                for more in (extra, extra + ["--environments-register", str(Path(t) / "env.yaml")]):
                    for flags, want in ((more, plan_want), (more + ["--owned"], {})):
                        rc, out, err = raw_out(reg, st, flags)
                        check("%s: %s %s" % (n, label, flags[:1]), rc == 0 and out == json.dumps(want) + "\n",
                              (rc, out, err[:200]))
    mode = treg(signin=None, link_deployer=True)
    rc, out, err = raw_out(mode, state({DEP: tsa()}), ["--owned", "--prune"])
    check(n + ": in the mode owned.json holds links only",
          out == json.dumps({"links": {DEP: {"marked": True, "members": [member("api-repo")]}}}) + "\n", (out, err))
    rep = run_step("Report", {"plan.json": [], "owned.json": {}})
    check(n + ": the summary has no deployer table", "| deployer |" not in rep["summary"], rep["summary"])


def environments_register_is_the_one_read():
    """environment_fact reads the register F9 reads; a bad file is an error, never 'the repo is absent'."""
    n = "direct_run_environments_register"
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "env.yaml"
        flags = ["--environments-register", str(p)]
        p.write_text(json.dumps(kreg(envs=[{"name": "prod", "branches": ["main"]}])))
        expect(n + ": its environments lists win", kreg(), kst(), [nl("not-listed")], extra=flags)
        p.write_text(json.dumps(kreg()))
        expect(n + ": listed there", kreg(envs=[]), kst(), [kadd()], extra=flags)
        for text, why in ((None, "the file does not exist"), ("a: [", "not valid YAML"), ("- a\n", "not a mapping"),
                          ("", "not a mapping")):
            p.unlink(missing_ok=True)
            if text is not None:
                p.write_text(text)
            expect_error("%s: %s (%r)" % (n, why, text), kreg(env=None), kst(),
                         "error: register: environments_register_path %s: %s" % (p, why), extra=flags)


def direct_run_refuses_an_environment_with_no_rule():
    n = "direct_run_refuses_an_environment_with_no_rule"
    for label, envs, fact in (("empty branches", [{"name": "stage", "branches": []}], "no-rule"),
                              ("no rule key", [{"name": "stage"}], "no-rule"),
                              ("a string entry", ["stage"], "no-rule"),
                              ("open to every ref", [{"name": "stage", "branches": ["*"]}], "match-all")):
        reg = kreg(envs=envs)
        expect("%s: %s" % (n, label), reg, kst(WHOLE), [nl(fact)], extra=["--prune"])
    reg = kreg(envs=[{"name": "stage"}])
    p = pipeline(reg, kst(WHOLE))
    r = after_plan("Fail on an Environment", p, reg)
    check(n + ": the run stops", r["rc"] == 1 and "::error::environment-not-listed: 1 deployer(s); nothing applied"
          in r["out"], (r["rc"], r["out"]))


def report_only_fails_on_environment_not_listed():
    n = "report_only_fails_on_environment_not_listed"
    reg = kreg(envs=[])
    for ro in (True, False):
        p = pipeline(reg, kst(SUB), ro=ro)
        r = after_plan("Fail on an Environment", p, reg, ro=ro)
        check("%s: report_only %s" % (n, ro), r["rc"] == 1 and r["out"] ==
              "::error::payments-api: Environment stage of payments-api-deployer is not-listed in repos.yaml\n"
              "::error::environment-not-listed: 1 deployer(s); nothing applied\n", (r["rc"], r["out"]))
    p = pipeline(kreg(), kst(SUB))
    r = after_plan("Fail on an Environment", p, kreg())
    check(n + ": a listed Environment passes, silently", r["rc"] == 0 and r["out"] == "", (r["rc"], r["out"]))
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["wif-link"]["steps"]
    names = [s.get("name", "") for s in steps]
    step = next((s for s in steps if s.get("name") == "Fail on an Environment that is not listed"), {})
    check(n + ": the step sits between Report and Apply, with no if:",
          step != {} and "if" not in step
          and names.index("Report") + 1 == names.index("Fail on an Environment that is not listed")
          and names[names.index("Report") + 2].startswith("Apply ("), names)
    check(n + ": it names the register that was read", (step.get("env") or {}).get("ENVIRONMENTS_REGISTER")
          == "${{ inputs.environments_register_path || inputs.register_path }}", step.get("env"))


def report_only_fails_on_an_extra_line_of_a_paired_deployer():
    n = "report_only_fails_on_an_extra_line_of_a_paired_deployer"
    other = {"name": "ledger", "gcp": {"service_accounts": ["ledger-deployer"]}, "deploys": [{"cloud_run": "ledger"}]}
    reg = register([krepo(), other])
    person = "user:a@example.com"
    for label, mine, rc, text in (("paired", [SUB, person], 1, "report_only: 0 difference(s), 2 extra"),
                                  ("unpaired only", [SUB], 0, "")):
        st = state({D: sa([wif(*mine)]), "ledger-deployer": sa([wif(member("ledger"), person)])})
        p = pipeline(reg, st, ro=True)
        r = after_plan("Fail on a finding", p, reg, ro=True)
        check("%s: %s" % (n, label), r["rc"] == rc and text in r["out"], (r["rc"], r["out"]))


def conditional_policy_refused_on_a_paired_deployer_outside_the_mode():
    n = "conditional_policy_refused_on_a_paired_deployer_outside_the_mode"
    st = kst(SUB)
    st["service_accounts"][D]["conditional"] = True
    expect_error(n, kreg(), st, COND_ERR)
    expect_error(n + ": --owned", kreg(), st, COND_ERR, extra=["--owned"])
    expect(n + ": an account outside the map is planned as before", kreg(env=None),
           {**st, "service_accounts": {D: dict(st["service_accounts"][D],
                                               policy={"etag": "e", "bindings": [wif(WHOLE)]})}}, [insync(K)])
    cond = dict(wif(SUB), condition={"title": "t"})
    for label, b, has in (("conditional", cond, True), ("plain", wif(SUB), False)):
        r = run_step("Fetch live state", {"repos.yaml": kreg()}, pols={D: {"etag": "e", "bindings": [b]}})
        got = json.loads(r["state"] or "{}").get("service_accounts", {}).get(D, {})
        check("%s: the fetch step records it (%s)" % (n, label),
              r["rc"] == 0 and got.get("exists") is True and ("conditional" in got) is has
              and got.get("conditional", False) is has, (r["out"], got))


def f5_fails_on_a_tag_rule_of_a_main_only_environment():
    n = "f5_fails_on_a_tag_rule_of_a_main_only_environment"
    reg = kreg(envs=[{"name": "stage", "branches": ["main"], "tags": ["v*"], "main_only": True}])
    for ro in (False, True):
        p = pipeline(reg, kst(WHOLE), ro=ro)
        check("%s: plan, report_only %s" % (n, ro), json.loads(p["files"].get("plan.json") or "null")
              == [nl("tag-rule")], p["out"])
        r = after_plan("Fail on an Environment", p, reg, ro=ro)
        check("%s: the run fails, report_only %s" % (n, ro), r["rc"] == 1 and "is tag-rule in repos.yaml" in r["out"],
              (r["rc"], r["out"]))


def main_only_case_table_f5_column():
    n = "main_only_case_table_f5_column"
    cases = json.loads(CASES.read_text())["cases"]
    examined = 0
    for c in cases:
        extra = {"default_branch": c["default_branch"]} if c["default_branch"] else {}
        env, fact = c["entry"]["name"], c["expect"]["fact"]
        reg = kreg(env=env, envs=[c["entry"], *c.get("beside", [])], **extra)
        want = [add(K, D, subject(K, env))] if fact == "ok" else [nl(fact, env=env)]
        expect("%s: %s" % (n, c["id"]), reg, kst(), want)
        examined += 1
    print("%s: examined %d of %d cases" % (n, examined, len(cases)))
    check(n + ": every case examined", examined == len(cases) and examined == 14, (examined, len(cases)))


def apply_refuses_removal_of_a_line_from_another_pool():
    n = "apply_refuses_removal_of_a_line_from_another_pool"
    r = run_step("Apply (", {"plan.json": [krm()], "owned.json": down()}, env={"PRUNE": "true"}, pols={D: pol(SUB)})
    check(n + ": the good removal of this pool passes", r["rc"] == 0, r["out"])
    for m in (member(K, pool="p2"), subject(K, "prod", pool="p2"), member(K, num="999"), subject(K, "prod", num="999")):
        napply(n + ": " + m[-80:], [krm(m)], down(), "refusing 1 " + TEXT_DRM)
    napply(n + ": the pool input differs", [krm()], down(), "refusing 1 " + TEXT_DRM, env={"POOL": "p2"})
    napply(n + ": the project number input differs", [krm()], down(), "refusing 1 " + TEXT_DRM,
           env={"PROJECT_NUMBER": "999"})


def apply_refuses_an_own_prefix_that_is_not_the_repos():
    n = "apply_refuses_an_own_prefix_that_is_not_the_repos"
    victim = subject("ledger", "stage")
    for label, over, m in (
            ("the bare pool prefix", {"own_prefix": PREFIX}, victim),
            ("ends in <org>/", {"own_prefix": PREFIX + "Example-Org/"}, victim),
            ("another repo's prefix", {"own_prefix": PREFIX + "Example-Org/ledger:"}, victim),
            ("another repo's whole-repo line", {"whole_repo": member("ledger")}, member("ledger")),
            ("both another repo's", {"whole_repo": member("ledger"),
                                     "own_prefix": PREFIX + "Example-Org/ledger:"}, victim),
            ("no colon at the end", {"own_prefix": PREFIX + "Example-Org/payments-api"},
             subject("payments-api-2", "stage")),
            ("whole_repo of the whole pool", {"whole_repo": WHOLE.split("Example-Org/")[0]}, victim),
            ("a repo with a slash", {"repo": "Example-Org/payments-api"}, WHOLE),
            ("an empty org", {"whole_repo": member(K, org=""), "own_prefix": PREFIX + "/payments-api:"},
             member(K, org="")),
            ("a colon in the org", {"whole_repo": member(K, org="a:b"), "own_prefix": PREFIX + "a:b/payments-api:"},
             member(K, org="a:b"))):
        napply("%s: %s" % (n, label), [krm(m)], down(**over), "refusing 1 " + TEXT_DRM)
        napply("%s: %s, beside a good add" % (n, label), [kadd(), krm(m)], down(**over), "refusing 1 " + TEXT_DRM)


def apply_fails_when_the_wanted_line_is_gone_after_the_last_removal():
    n = "apply_fails_when_the_wanted_line_is_gone_after_the_last_removal"
    old = subject(K, "prod")
    email = "%s@%s.iam.gserviceaccount.com" % (D, PROJECT)
    both = [gcall("remove", D, WHOLE), gcall("remove", D, old)]
    env = {"PRUNE": "true"}

    def go(reads):
        r = run_step("Apply (", {"plan.json": [krm(), krm(old)], "owned.json": down()}, env=env, reads=reads)
        r["reads"] = sum(c[2] == "get-iam-policy" for c in r["calls"])
        return r

    r = go([pol(SUB), pol(SUB), pol(SUB)])
    check(n + ": read before each removal and once after the last, in order",
          r["rc"] == 0 and writes(r) == both and [c[2] for c in r["calls"]] ==
          ["get-iam-policy", "remove-iam-policy-binding", "get-iam-policy", "remove-iam-policy-binding",
           "get-iam-policy"], (r["rc"], r["out"], r["calls"]))
    check(n + ": each removal is logged", ("remove-wif-binding %s: %s\n" % (D, WHOLE)) in r["out"], r["out"])
    r = go([pol(SUB), pol(SUB), pol()])
    check(n + ": gone after the last removal",
          r["rc"] == 1 and writes(r) == both and "::error::%s: the wanted sign-in line is not live after the last "
          "removal; a run in enforce adds it again" % email in r["out"], (r["rc"], r["out"]))
    for label, third in (("refused", "FAIL"), ("no etag", {}), ("empty", "")):
        r = go([pol(SUB), pol(SUB), third])
        check("%s: the last read %s" % (n, label), r["rc"] == 1 and writes(r) == both
              and "::error::%s: the policy could not be read after the last removal (" % email in r["out"],
              (r["rc"], r["out"]))
    r = go([pol(SUB), pol(WHOLE)])
    check(n + ": gone before the second removal, nothing more is removed",
          r["rc"] == 1 and writes(r) == both[:1] and "::error::%s: the wanted sign-in line is no longer live; "
          "nothing more is removed" % email in r["out"], (r["rc"], r["out"]))


def apply_refuses_a_whole_repo_add_on_a_paired_deployer():
    n = "apply_refuses_a_whole_repo_add_on_a_paired_deployer"
    for label, m in (("whole repo", WHOLE), ("another environment", subject(K, "prod")),
                     ("another repo", subject("ledger", "stage"))):
        napply("%s: %s" % (n, label), [kadd(m)], down(), "refusing 1 " + TEXT_DADD)
    napply(n + ": nothing wanted", [kadd()], down(fact="not-listed", wanted=None, wanted_live=False),
           "refusing 1 " + TEXT_DADD)
    r = apply([kadd()], down(wanted_live=False), {"PRUNE": "false"})
    check(n + ": the wanted line is written", r["rc"] == 0 and r["calls"] == [gcall("add", D, SUB)], r["out"])
    r = apply([add(K, D)], down(subject=None, fact=None, wanted=WHOLE), {"PRUNE": "false"})
    check(n + ": the way back adds the whole-repo line", r["rc"] == 0 and r["calls"] == [gcall("add", D, WHOLE)],
          r["out"])


def apply_refuses_removal_when_prune_input_is_false():
    n = "apply_refuses_removal_when_prune_input_is_false"
    for prune in ("false", "", "True", "yes"):
        napply("%s: PRUNE=%r" % (n, prune), [krm()], down(), "refusing 1 " + TEXT_DRM, prune=prune)
    for label, over, bad in (("the wanted line not live", {"wanted_live": False}, krm()),
                             ("nothing wanted", {"wanted": None}, krm()),
                             ("the wanted line itself", {}, krm(SUB))):
        napply("%s: %s" % (n, label), [bad], down(**over), "refusing 1 " + TEXT_DRM)
    other = krm()
    other["details"]["role"] = "roles/owner"
    napply(n + ": another role", [other], down(), "refusing 1 " + TEXT_DRM)
    own = dict(down(marked=False), links={D: {"marked": False, "members": [SUB]}})
    napply(n + ": in the mode an unmarked account", [krm()], own, "refusing 1 " + TEXT_DRM)
    doc = yaml.safe_load(WORKFLOW.read_text())
    inp = (doc.get("on") or doc.get(True))["workflow_call"]["inputs"].get("prune", {})
    step = next(s for s in doc["jobs"]["wif-link"]["steps"] if s.get("name", "").startswith("Apply ("))
    check(n + ": the input is a boolean, off by default, and reaches the step",
          inp.get("type") == "boolean" and inp.get("default") is False
          and (step.get("env") or {}).get("PRUNE") == "${{ inputs.prune }}", (inp, step.get("env")))


def apply_refuses_deployer_removal_without_owned_deployers():
    n = "apply_refuses_deployer_removal_without_owned_deployers"
    for label, own in (("no owned.json", None), ("{}", {}), ("links only", {"links": {}}),
                       ("another account", {"deployers": {"ledger-deployer": dentry()}})):
        napply("%s: %s" % (n, label), [krm()], own, "refusing 1 " + TEXT_RM)


def deployer_apply_from_the_planner():
    """plan -> owned.json -> apply on one register and state, in both layouts."""
    n = "deployer_subject_member_planned: plan to apply"
    for reg, st, s, r_, want, whole in (
            (kreg(), kst(WHOLE, SUB), D, K, SUB, WHOLE),
            (mreg(), state({DEP: tsa(wif(member("api-repo"), subject("api-repo", "stage")))}), DEP, "api-repo",
             subject("api-repo", "stage"), member("api-repo"))):
        acts = plan(n, reg, st, ["--prune"])
        check(n + ": the removal is planned", acts == [krm(whole, r=r_, s=s)], acts)
        r = run_step("Apply (", {"plan.json": acts or [], "owned.json": owned(n, reg, st)},
                     env={"PRUNE": "true"}, pols={s: pol(want)})
        check(n + ": the apply step accepts it", r["rc"] == 0 and writes(r) == [gcall("remove", s, whole)], r["out"])


def deployer_cases():
    for t in (deployer_subject_member_planned, deployer_subject_member_planned_outside_the_mode,
              whole_repo_line_kept_without_prune, whole_repo_line_removed_with_prune,
              apply_refuses_removal_of_a_line_from_another_pool, apply_refuses_an_own_prefix_that_is_not_the_repos,
              apply_fails_when_the_wanted_line_is_gone_after_the_last_removal,
              prune_never_removes_a_line_of_another_repo, subject_line_not_planned_for_an_unlisted_environment,
              prune_plans_nothing_for_an_unlisted_environment, owned_check_covers_deployers_outside_the_mode,
              no_environment_key_same_plan_as_today, prune_waits_for_a_live_subject_line, environment_changed,
              key_removed_subject_line_pruned, apply_refuses_a_whole_repo_add_on_a_paired_deployer,
              apply_refuses_removal_when_prune_input_is_false,
              apply_refuses_deployer_removal_without_owned_deployers,
              direct_run_refuses_an_environment_with_no_rule, report_only_fails_on_environment_not_listed,
              report_only_fails_on_an_extra_line_of_a_paired_deployer,
              conditional_policy_refused_on_a_paired_deployer_outside_the_mode,
              f5_fails_on_a_tag_rule_of_a_main_only_environment, main_only_case_table_f5_column,
              environments_register_is_the_one_read, deployer_apply_from_the_planner):
        try:
            t()
        except Exception as e:                                  # a broken case is a failure, not a stopped suite
            check(t.__name__, False, "%s: %s" % (type(e).__name__, str(e)[:200]))


def main():
    D = "payments-api-deployer"

    # 1. golden static fixture (the doc example)
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(FIXTURES / "register.yaml", FIXTURES / "state-missing.json", t, True)
    want = json.loads((FIXTURES / "expected-missing.json").read_text())
    check("golden fixture", rc == 0 and json.loads(out or "null") == want,
          "rc=%d out=%r err=%r" % (rc, out[:200], err[:200]))

    # 2. missing pair -> add; pool and number come from the state
    expect("missing pair -> add", register([repo("payments-api", [D])]),
           state({D: sa()}), [add("payments-api", D)])
    expect("pool/number are inputs", register([repo("payments-api", [D])]),
           state({D: sa()}, number="987654321", pool="other-pool"),
           [add("payments-api", D, member("payments-api", num="987654321", pool="other-pool"))])

    # 3. already linked -> in-sync (only one in-sync per repo even with two SAs)
    linked = [{"role": ROLE, "members": [member("payments-api")]}]
    expect("linked -> in-sync", register([repo("payments-api", [D])]),
           state({D: sa(linked)}), [insync("payments-api")])
    expect("two linked SAs -> one in-sync", register([repo("payments-api", [D, "ledger-run-deployer"])]),
           state({D: sa(linked), "ledger-run-deployer": sa(linked)}), [insync("payments-api")])

    # 4. linked among several members of the role
    many = [{"role": ROLE, "members": [member("other-repo"), member("payments-api")]}]
    expect("linked among many members", register([repo("payments-api", [D])]),
           state({D: sa(many)}), [unreg("payments-api", D, ROLE, member("other-repo"))])
    only = [{"role": ROLE, "members": [member("payments-api")]}]
    expect("linked, nothing else -> in-sync", register([repo("payments-api", [D])]),
           state({D: sa(only)}), [insync("payments-api")])

    # 5. partial: one SA linked, one not -> only the missing pair, no in-sync
    expect("partial link", register([repo("payments-api", [D, "ledger-run-deployer"])]),
           state({D: sa(linked), "ledger-run-deployer": sa()}), [add("payments-api", "ledger-run-deployer")])

    # 6. near-misses are NOT linked: other role, other repo, other org, other pool
    for label, b in [
        ("other role", [{"role": "roles/iam.serviceAccountTokenCreator",
                         "members": [member("payments-api")]}]),
        ("other repo", [{"role": ROLE, "members": [member("payments-api2")]}]),
        ("other org", [{"role": ROLE, "members": [member("payments-api", org="Other-Org")]}]),
        ("other pool", [{"role": ROLE, "members": [member("payments-api", pool="p2")]}]),
    ]:
        # the near-miss binding is itself unregistered: reported after the repo's add
        expect("near-miss: " + label, register([repo("payments-api", [D])]),
               state({D: sa(b)}),
               [add("payments-api", D),
                unreg("payments-api", D, b[0]["role"], b[0]["members"][0])])

    # 7. same SA for two repos; register order across repos and SAs
    # (a deployable belongs to exactly one repo, so no two repos can link the same `<d>-deployer`)
    reg = register([repo("repo-b", ["two-x-deployer", "ledger-deployer"]), repo("repo-a", [D])])
    expect("order = register order", reg,
           state({D: sa(), "two-x-deployer": sa(), "ledger-deployer": sa()}),
           [add("repo-b", "two-x-deployer"), add("repo-b", "ledger-deployer"), add("repo-a", D)])

    # ruling 21 review F1: F5 enforces deployable uniqueness (the same check as F1-F4 and F7)
    expect_error("dup deployable across repos",
                 register([repo("web", ["web-deployer"]),
                           raw("evil", ["web-deployer"], deploys=[{"cloud_run": "web"}])]),
                 state({"web-deployer": sa()}), "belongs to exactly one repo")
    # a non-string cloud_run is a clean error line, not a traceback (review 7)
    expect_error("list-valued cloud_run",
                 register([raw("web", ["web-deployer"], deploys=[{"cloud_run": ["web"]}])]),
                 state({"web-deployer": sa()}), "web")
    # a trailing newline is not a valid SA name (review 8)
    expect_error("SA name with a trailing newline",
                 register([repo("payments-api", [D + "\n"])]), state({D: sa()}), "payments-api")

    # 8. missing SA -> error, whole run refused (no partial plan), exists=false and absent
    expect_error("SA exists=false", register([repo("payments-api", [D])]),
                 state({D: sa(exists=False)}), D)
    expect_error("SA absent from state", register([repo("payments-api", [D])]), state({}), D)
    expect_error("no partial plan", register([repo("repo-a", [D]), repo("repo-b", ["ghost-deployer"])]),
                 state({D: sa()}), "ghost-deployer")

    # 9. report mode -> drift only; per-repo mode override; default mode is report
    expect("report -> drift", register([repo("payments-api", [D])], mode="report"),
           state({D: sa()}), [drift("payments-api", D)])
    expect("repo mode overrides default",
           register([repo("repo-a", [D], mode="enforce"), repo("repo-b", ["ledger-deployer"])], mode="report"),
           state({D: sa(), "ledger-deployer": sa()}), [add("repo-a", D), drift("repo-b", "ledger-deployer")])
    reg = register([repo("payments-api", [D])])
    del reg["defaults"]
    expect("mode defaults to report", reg, state({D: sa()}), [drift("payments-api", D)])
    expect("report + linked -> in-sync", register([repo("payments-api", [D])], mode="report"),
           state({D: sa(linked)}), [insync("payments-api")])

    # 10. NEVER list: no removal, no other role, nothing for repos not in the register
    stale = [
        {"role": ROLE, "members": [member("old-repo"), member("payments-api")]},
        {"role": "roles/iam.serviceAccountUser", "members": ["user:someone@example.com"]},
    ]
    for mode in ("enforce", "report"):
        acts = plan("never-list " + mode,
                    register([repo("payments-api", [D]), repo("ledger-worker", ["ledger-deployer"])], mode=mode),
                    state({D: sa(stale), "ledger-deployer": sa()}))
        if acts is None:
            continue
        check("never-list verbs " + mode, all(a.get("action") in ALLOWED_VERBS for a in acts),
              json.dumps(acts))
        check("never-list no remove " + mode,
              not any("remove" in json.dumps(a).lower() or "delete" in json.dumps(a).lower()
                      for a in acts), json.dumps(acts))
        check("never-list role " + mode,
              all(a["details"].get("role", ROLE) == ROLE for a in acts
                  if a["action"] in ("add-wif-binding", "drift")), json.dumps(acts))
        check("never-list no project grant " + mode,
              not any(a["details"].get("scope") == "project" or
                      a["details"].get("resource_type") == "project" for a in acts),
              json.dumps(acts))
        check("never-list unlisted repo " + mode,
              {a["repo"] for a in acts} <= {"payments-api", "ledger-worker"}, json.dumps(acts))
        check("never-list exact keys " + mode,
              all(list(a) == ["feature", "repo", "action", "details"] for a in acts),
              json.dumps(acts))
    expect("repo removed from register -> no action for it",
           register([repo("payments-api", [D])]), state({D: sa(linked)}), [insync("payments-api")])

    # 10b. unregistered-binding (docs 7.2): any binding on a registered SA that the register does
    # not list is reported (both modes), never removed. Attached to the first repo listing the SA,
    # after that repo's other actions, in policy order; it suppresses that repo's in-sync.
    def ub(r, role, m):
        return unreg(r, D, role, m)
    UB = [ub("payments-api", ROLE, member("old-repo")),
          ub("payments-api", "roles/iam.serviceAccountUser", "user:someone@example.com")]
    expect("unregistered bindings (enforce)",
           register([repo("payments-api", [D]), repo("ledger-worker", ["ledger-deployer"])]),
           state({D: sa(stale), "ledger-deployer": sa()}),
           UB + [add("ledger-worker", "ledger-deployer")])
    expect("unregistered bindings (report)",
           register([repo("payments-api", [D]), repo("ledger-worker", ["ledger-deployer"])], mode="report"),
           state({D: sa(stale), "ledger-deployer": sa()}), UB + [drift("ledger-worker", "ledger-deployer")])
    expect("unregistered binding on an SA no repo lists is not examined",
           register([repo("payments-api", [D])]), state({D: sa(linked), "other-xx-deployer": sa(stale)}),
           [insync("payments-api")])

    # 11. unknown keys ignored at every level, and repos without our key are not our business
    reg = register([repo("payments-api", [D], future_key={"x": 1}, kind="go-service")],
                   something_new=[1, 2])
    reg["defaults"]["future_default"] = True
    expect("unknown keys ignored", reg, state({D: sa()}), [add("payments-api", D)])

    # 12. determinism
    reg, st = register([repo("repo-a", [D, "two-x-deployer"])]), state({D: sa(), "two-x-deployer": sa()})
    a1, a2 = plan("determinism 1", reg, st), plan("determinism 2", reg, st)
    check("determinism", a1 is not None and a1 == a2)

    # 13. bad register -> error naming the register
    bad = register([repo("payments-api", [D])])
    bad["version"] = 2
    expect_error("version != 1", bad, state({D: sa()}), "register")

    # 14. ruling 21 (one writer per SA policy): repo R may link only `<d>-deployer` for d in R's own
    # `deploys:`. Anything else is refused whole (no partial plan), in report and enforce alike.
    for mode in ("enforce", "report"):
        st = state({D: sa(), "repo-admin": sa(), "github-releaser": sa(), "ledger-worker-deployer": sa()})
        expect_error("not a project SA: repo-admin (" + mode + ")",
                     register([repo("payments-api", [D]), raw("project", ["repo-admin"])], mode=mode), st,
                     "repo-admin is not a project SA")
        expect_error("not a project SA: github-releaser (" + mode + ")",
                     register([raw("payments-api", ["github-releaser"])], mode=mode), st,
                     "github-releaser is not a project SA: ask JGD (wif_repos)")
        expect_error("not a project SA even when it does not exist live (" + mode + ")",
                     register([raw("p", ["repo-admin"])], mode=mode), state({}), "not a project SA")
        expect_error("another repo's deployer (" + mode + ")",
                     register([repo("payments-api", [D]), raw("api", ["ledger-worker-deployer"],
                               deploys=[{"cloud_run": "api"}])], mode=mode), st,
                     "ledger-worker-deployer is not a deployer of a deployable of api")
        expect_error("deployer with no deploys at all (" + mode + ")",
                     register([raw("payments-api", [D])], mode=mode), st,
                     "payments-api-deployer is not a deployer of a deployable of payments-api")
    # a gke-only deploys list gives no cloud_run deployable to link
    expect_error("gke deploy is not a deployable", register([raw(
        "payments-api", [D], deploys=[{"gke": {"cluster": "l/main", "namespace": "ns",
                                                "workload": "payments-api"}}])]),
        state({D: sa()}), "not a deployer of a deployable of payments-api")
    # owner ruling 2026-10-20: the `--protected-service-accounts` flag is gone (argparse exit 2)
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(register([repo("payments-api", [D])]), state({D: sa()}), t,
                           extra=["--protected-service-accounts", ""])
    check("removed flag is rejected", rc == 2 and out.strip() == "", "rc=%d out=%r" % (rc, out[:80]))

    # 15. is_project_sa: the suffix rule shared by F5-F7
    sys.path.insert(0, str(ROOT / "scripts"))
    import repos_protected
    for name, want in [("payments-api-deployer", True), ("a-deployer", True), ("repo-admin", False),
                       ("github-releaser", False), ("deployer", False), ("-deployer", False),
                       ("payments-api-deployer-x", False), ("Payments-deployer", False),
                       ("1pay-deployer", False), ("payments-api-run", False), ("", False), (None, False)]:
        check("is_project_sa(%r)" % (name,), repos_protected.is_project_sa(name) is want)


    tester_plan_cases()
    tester_owned_cases()
    tester_apply_cases()
    tester_fetch_report_cases()
    deployer_cases()

    print("repos_wif_plan: %d checks, %d failed" % (COUNT[0], len(FAILURES)))
    for f in FAILURES:
        print("  FAIL " + f)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
