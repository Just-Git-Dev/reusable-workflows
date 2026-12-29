#!/usr/bin/env python3
"""Red tests for the F6 planner `scripts/repos_sa_plan.py` (docs/repos-register.md §6 F6, §3, §8).

IMPLEMENTER'S CONTRACT (the parts docs §7/§8 leave to the feature's fixtures):

  python3 scripts/repos_sa_plan.py --feature service-accounts --register <repos.yaml> --state <state.json>

  state.json = {"service_accounts": [{"name": "<account-id>", "description": "...",
                                      "display_name": "..."}]}      # SAs that exist live

  Output / error / exit code: exactly docs §8 (stdout JSON array; on error empty stdout,
  `error: <sa>: <reason>` lines on stderr, exit 1, no partial plan). Every action has repo null.
  Mode per SA = the SA entry's `mode`, else defaults.mode, else `report`. A register with no
  `service_accounts` (or an empty list) yields `[]`.
  Fields are compared only when the register states them; an SA with no `display_name` in the
  register is never reported as drifting on display_name (these tests avoid depending on any
  default for a create without display_name beyond `description` being present).

Test env: PLANNER=<path> overrides the planner script (used to prove the suite fails vs a `[]` stub).
Registers are written as JSON (valid YAML 1.2).

Usage:  python3 tests/run_repos_sa_plan_tests.py
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures-repos-sa"
PLANNER = Path(os.environ.get("PLANNER") or ROOT / "scripts" / "repos_sa_plan.py")

ALLOWED_VERBS = {"create-service-account", "update-service-account", "in-sync", "skip", "drift"}
DESC = "CI deployer for payments-api only (owner: payments team)"


def register(sas, mode="enforce", **extra):
    """F6 creates only `<d>-deployer` for a `cloud_run: d` the register deploys, so each `-deployer`
    entry is backed by a repo of its own unless `repos` is given."""
    backing = [{"name": "repo-" + s["name"][:-len("-deployer")],
                "deploys": [{"cloud_run": s["name"][:-len("-deployer")], "region": "europe-west1"}]}
               for s in sas if isinstance(s.get("name"), str) and s["name"].endswith("-deployer")
               and s["name"] != "-deployer"]
    reg = {"version": 1, "org": "Example-Org", "defaults": {"mode": mode},
           "service_accounts": sas, "repos": backing}
    reg.update(extra)
    return reg


def entry(name, description=DESC, display_name="Payments deployer", **extra):
    e = {"name": name, "description": description}
    if display_name is not None:
        e["display_name"] = display_name
    e.update(extra)
    return e


def live(name, description=DESC, display_name="Payments deployer"):
    return {"name": name, "description": description, "display_name": display_name}


def state(*sas):
    return {"service_accounts": list(sas)}


def act(action, **details):
    return {"feature": "service-accounts", "repo": None, "action": action, "details": details}


def create(name, description=DESC, display_name="Payments deployer"):
    return act("create-service-account", name=name, display_name=display_name,
               description=description)


def update(name, field, old, new):
    return act("update-service-account", name=name, field=field, **{"from": old, "to": new})


def drift(would, **details):
    return act("drift", would=would, **details)


def insync(name=None):
    return act("in-sync")


def run(reg, st, tmp, paths=False, extra=()):
    d = Path(tmp)
    rp, sp = d / "repos.yaml", d / "state.json"
    if paths:
        rp, sp = reg, st
    else:
        rp.write_text(json.dumps(reg))
        sp.write_text(json.dumps(st))
    p = subprocess.run(
        [sys.executable, str(PLANNER), "--feature", "service-accounts", "--register", str(rp),
         "--state", str(sp), *extra], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


FAILURES = []
COUNT = [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    if not ok:
        FAILURES.append("%s: %s" % (name, detail))


def plan(name, reg, st, extra=()):
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(reg, st, t, extra=extra)
    if rc != 0:
        check(name, False, "exit %d, stderr=%r" % (rc, err[:200]))
        return None
    try:
        return json.loads(out)
    except ValueError:
        check(name, False, "stdout is not JSON: %r" % out[:200])
        return None


def key(a):
    return json.dumps(a, sort_keys=True)


def expect(name, reg, st, want, ordered=True, extra=()):
    acts = plan(name, reg, st, extra)
    if acts is not None:
        ok = acts == want if ordered else sorted(map(key, acts)) == sorted(map(key, want))
        check(name, ok, "got %s" % json.dumps(acts))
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


MODE_FIX = Path(__file__).resolve().parent / "fixtures-mode-sa"
MK = "[project-owned] "
RUN_D = "Cloud Run runtime identity of payments-api (owner: payments team, 2026-12-16)"
DEP_D = "CI deployer for payments-api only (owner: payments team, 2026-12-16)"
PR, PD, LR, LD = "payments-api-run", "payments-api-deployer", "ledger-worker-run", "ledger-worker-deployer"


def mode_register(mode="enforce", **extra):
    """The account side of the §12.2 example: both services, both accounts each, the mode on."""
    sas = [{"name": PR, "description": RUN_D}, {"name": PD, "description": DEP_D},
           {"name": LR, "description": "runtime of ledger-worker"}, {"name": LD, "description": "deployer of ledger-worker"}]
    repos = [{"name": d, "deploys": [{"cloud_run": d, "region": "europe-west1"}]}
             for d in ("payments-api", "ledger-worker")]
    reg = {"version": 1, "org": "Example-Org", "defaults": {"mode": mode, "accounts": "project-owned"},
           "service_accounts": sas, "repos": repos}
    reg.update(extra)
    return reg


def mlive(name, desc, display_name=None):
    return live(name, MK + desc if desc is not None else desc, display_name if display_name is not None else name)


def mode_creates():
    return [act("create-service-account", name=n, display_name=n, description=MK + d)
            for n, d in ((PR, RUN_D), (PD, DEP_D), (LR, "runtime of ledger-worker"), (LD, "deployer of ledger-worker"))]


def full_state():
    return state(mlive(PR, RUN_D), mlive(PD, DEP_D), mlive(LR, "runtime of ledger-worker"),
                 mlive(LD, "deployer of ledger-worker"))


def mode_checks():
    # off is today: the saved v8.1.0 result on a register with no key (a marked stray account is not reported)
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(MODE_FIX / "register-off.yaml", MODE_FIX / "state-off.json", t, True)
    want = json.loads((MODE_FIX / "off-expected.json").read_text())
    check("off: today's plan, byte for byte as parsed", rc == 0 and json.loads(out or "null") == want, "rc=%d %r" % (rc, err[:200]))
    expect_error("off: a <d>-run entry is refused with today's text",
                 register([entry("payments-api-run")], repos=mode_register()["repos"]), state(),
                 "payments-api-run is not a project SA")

    # 7: created with the marker in the mode, refused off
    expect("mode: all four created, marker first, register order", mode_register(), state(), mode_creates())
    expect("mode: report mode drifts instead", mode_register("report"), state(),
           [drift("create-service-account", name=a["details"]["name"], display_name=a["details"]["display_name"],
                  description=a["details"]["description"]) for a in mode_creates()])
    expect("mode: a stated display_name is compared, an unstated one is not",
           mode_register(service_accounts=[{"name": PR, "description": RUN_D, "display_name": "Pay runtime"},
                                           {"name": PD, "description": DEP_D}, {"name": LR, "description": "r"},
                                           {"name": LD, "description": "d"}]), full_state(),
           [update(PR, "display_name", PR, "Pay runtime"), insync(), update(LR, "description", MK + "runtime of ledger-worker", MK + "r"),
            update(LD, "description", MK + "deployer of ledger-worker", MK + "d")])
    expect("mode: marked and matching is in-sync", mode_register(), full_state(), [insync()] * 4)
    expect("mode: update carries the full descriptions, marker included",
           mode_register(), state(mlive(PR, "old text"), mlive(PD, DEP_D), mlive(LR, "runtime of ledger-worker"),
                                  mlive(LD, "deployer of ledger-worker")),
           [update(PR, "description", MK + "old text", MK + RUN_D), insync(), insync(), insync()])

    # 8: an unmarked account of a registered name refuses the whole run
    msg = ("%s: an account of this name already exists and is not marked [project-owned]: F6 never adopts an "
           "account. Rename the service in the register, have the account's owner delete it first, or put the "
           "marker back if F6 made it")
    for mode in ("enforce", "report"):
        for desc in ("plain", "[project-owned]no-space", "[Project-Owned] x", ""):
            expect_error("mode: unmarked %r refuses the run (%s)" % (desc, mode), mode_register(mode),
                         state(live(PR, desc, PR)), msg % PR)
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(mode_register(), state(live(LD, "plain", LD)), t)
    check("mode: refusal is exactly one line, no plan", rc == 1 and out == "" and err.strip() == "error: " + msg % LD,
          "rc=%d out=%r err=%r" % (rc, out, err))

    # 9: a marked account the register does not list
    extra = [mlive("zeta-aaaa-run", "zeta"), live("plain-aaaa-run", "not ours", "x"), mlive("alpha-aaaa-run", "alpha")]
    unreg = [act("unregistered-account", service_account="alpha-aaaa-run", description=MK + "alpha"),
             act("unregistered-account", service_account="zeta-aaaa-run", description=MK + "zeta")]
    for mode in ("enforce", "report"):
        expect("mode: unregistered marked accounts, sorted, after the entries (%s)" % mode, mode_register(mode),
               state(*(full_state()["service_accounts"] + extra)), [insync()] * 4 + unreg)
    expect("mode: an empty register still reports them",
           mode_register(service_accounts=[], repos=[]), state(*extra), unreg)

    # 19: a second run on the finished state plans no write
    first = plan("mode: first run", mode_register(), state())
    done = state(*[live(a["details"]["name"], a["details"]["description"], a["details"]["display_name"]) for a in first or []])
    expect("mode: second run on the finished state is all in-sync", mode_register(), done, [insync()] * 4)

    # 20-22: --report-only
    ro = ("--report-only",)
    expect("report-only: enforce register plans drift only", mode_register(), state(), [
        drift("create-service-account", name=a["details"]["name"], display_name=a["details"]["display_name"],
              description=a["details"]["description"]) for a in mode_creates()], extra=ro)
    expect("report-only: in sync is in-sync", mode_register(), full_state(), [insync()] * 4, extra=ro)
    expect("report-only: an update is a drift",
           mode_register(), state(mlive(PR, "old"), mlive(PD, DEP_D), mlive(LR, "runtime of ledger-worker"),
                                  mlive(LD, "deployer of ledger-worker")),
           [drift("update-service-account", name=PR, field="description", **{"from": MK + "old", "to": MK + RUN_D}),
            insync(), insync(), insync()], extra=ro)
    import yaml
    expect("report-only: off, today's drift", yaml.safe_load((MODE_FIX / "register-off.yaml").read_text()),
           json.loads((MODE_FIX / "state-off.json").read_text()),
           [drift("update-service-account", name=PD, field="description", **{"from": "old text", "to": DEP_D}),
            drift("create-service-account", name=LD, display_name=LD,
                  description="CI deployer for ledger-worker only (owner: payments team, 2026-12-16)")], extra=ro)
    expect_error("report-only: an unmarked account still refuses", mode_register(), state(live(PR, "plain", PR)),
                 msg % PR, extra=ro)

    # review S5: a YAML block text ends in a newline that the apply step cannot carry; in the mode it is
    # compared and written without it, so a second run plans nothing (case 19). Off stays v8.1.0.
    block = DEP_D + "\n"
    blk = mode_register(service_accounts=[{"name": PR, "description": RUN_D + "\n\n"},
                                          {"name": PD, "description": block}, {"name": LR, "description": "r"},
                                          {"name": LD, "description": "d"}])
    expect("mode: a description with a trailing newline is created without it", blk, state(),
           [act("create-service-account", name=PR, display_name=PR, description=MK + RUN_D),
            act("create-service-account", name=PD, display_name=PD, description=MK + DEP_D),
            act("create-service-account", name=LR, display_name=LR, description=MK + "r"),
            act("create-service-account", name=LD, display_name=LD, description=MK + "d")])
    expect("mode: live text without the newline is in sync (second run, case 19)", blk,
           state(mlive(PR, RUN_D), mlive(PD, DEP_D), mlive(LR, "r"), mlive(LD, "d")), [insync()] * 4)
    expect("mode: an update compares and writes without the newline", blk,
           state(mlive(PR, "old"), mlive(PD, DEP_D), mlive(LR, "r"), mlive(LD, "d")),
           [update(PR, "description", MK + "old", MK + RUN_D), insync(), insync(), insync()])
    expect("off: the newline still plans an update, as in v8.1.0",
           register([entry(PD, description=DEP_D + "\n")]), state(live(PD, DEP_D)),
           [update(PD, "description", DEP_D, DEP_D + "\n")])

    # the shared rules apply from F6, and the old name rule is not used in the mode
    expect_error("mode: rule 8 from F6", mode_register(service_accounts=mode_register()["service_accounts"] +
                                                       [{"name": "repo-admin", "description": "x"}]), state(),
                 "repo-admin: not the runtime or deploy account of a cloud_run in the register")
    expect_error("mode: rule 7 from F6", mode_register(service_accounts=mode_register()["service_accounts"][:3]), state(),
                 "ledger-worker-deployer: missing from service_accounts")


TESTER = "payments-api-tester"
TD = "Test sign-in account of payments-api (standard kind test_signin; derived by the register, do not edit)"


def tester_register(mode="enforce", retire=False, repo_mode=None, signin=True, **extra):
    """mode_register with `test_signin` on payments-api (docs/repos-register.md section 13)."""
    reg = mode_register(mode, **extra)
    api = reg["repos"][0]
    if signin:
        ts = {"repo": "project", "environment": "e2e"}
        if retire:
            ts["retire"] = True
        api["deploys"][0].update(env_secret=True, test_signin=ts)
    if repo_mode:
        api["mode"] = repo_mode
    return reg


def with_tester(desc=TD, marked=True):
    return state(*(full_state()["service_accounts"] + [live(TESTER, MK + desc if marked else desc, TESTER)]))


def tester_create():
    return act("create-service-account", name=TESTER, display_name=TESTER, description=MK + TD)


def retired_entry(desc=MK + TD):
    return act("retired-account", service_account=TESTER, description=desc)


def tester_checks():
    four = [insync()] * 4
    ro = ("--report-only",)
    drift_create = drift("create-service-account", name=TESTER, display_name=TESTER, description=MK + TD)

    # live
    expect("tester: missing -> create with the exact description, after the listed accounts",
           tester_register(), full_state(), four + [tester_create()])
    expect("tester: correct one is in-sync", tester_register(), with_tester(), four + [insync()])
    expect("tester: a wrong description is updated", tester_register(), with_tester("old"),
           four + [update(TESTER, "description", MK + "old", MK + TD)])
    expect("tester: report-only wrong description is a drift", tester_register(), with_tester("old"),
           four + [drift("update-service-account", name=TESTER, field="description",
                         **{"from": MK + "old", "to": MK + TD})], extra=ro)
    expect("tester: display_name is not compared", tester_register(),
           state(*(full_state()["service_accounts"] + [live(TESTER, MK + TD, "Something else")])), four + [insync()])
    expect("tester: report-only never writes", tester_register(), full_state(), four + [drift_create], extra=ro)

    # the mode is the one of the repo whose deploys holds the key; the sign-in repo plays no part
    expect("tester: the declaring repo in report gets a drift, the listed accounts do not change",
           tester_register(repo_mode="report"), full_state(), four + [drift_create])
    reg = tester_register("report", repo_mode="enforce")
    reg["repos"].append({"name": "project", "mode": "report"})
    acts = plan("tester: declaring repo enforce", reg, state())
    check("tester: the declaring repo in enforce creates it, whatever defaults and the sign-in repo say",
          acts is not None and acts[-1] == tester_create() and [a["action"] for a in acts[:4]] == ["drift"] * 4, acts)

    # not marked: refused, live or retired
    msg = ("error: %s: an account of this name already exists and is not marked [project-owned]: F6 never adopts an "
           "account. Rename the service in the register, have the account's owner delete it first, or put the "
           "marker back if F6 made it" % TESTER)
    for mode in ("enforce", "report"):
        for retire in (False, True):
            for extra in ((), ro):
                with tempfile.TemporaryDirectory() as t:
                    rc, out, err = run(tester_register(mode, retire=retire), with_tester(marked=False), t, extra=extra)
                check("tester: unmarked refused (%s, retire=%s, %s)" % (mode, retire, extra),
                      rc == 1 and out == "" and err.strip() == msg, "rc=%d out=%r err=%r" % (rc, out, err))

    # retired
    for mode in ("enforce", "report"):
        for extra in ((), ro):
            label = " (%s, %s)" % (mode, extra)
            expect("tester: retired and live -> retired-account only" + label, tester_register(mode, retire=True),
                   with_tester(), four + [retired_entry()], extra=extra)
            expect("tester: retired with another description -> retired-account only" + label,
                   tester_register(mode, retire=True), with_tester("old"), four + [retired_entry(MK + "old")],
                   extra=extra)
            expect("tester: retired and absent -> in-sync, nothing created" + label,
                   tester_register(mode, retire=True), full_state(), four + [insync()], extra=extra)

    # key removed
    for mode in ("enforce", "report"):
        expect("tester: key removed -> unregistered-account (%s)" % mode, tester_register(mode, signin=False),
               with_tester(), four + [act("unregistered-account", service_account=TESTER, description=MK + TD)])

    # the static fixture: a live and a retired tester
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(FIXTURES / "register-tester.yaml", FIXTURES / "state-empty.json", t, True)
    want = json.loads((FIXTURES / "expected-tester.json").read_text()) if (FIXTURES / "expected-tester.json").exists() else None
    check("tester golden fixture", rc == 0 and json.loads(out or "null") == want,
          "rc=%d out=%r err=%r" % (rc, out[:300], err[:300]))


STARTER = "nightly-sweep-invoker"
SD = "Starter account of Cloud Run job nightly-sweep (standard kind starter; derived by the register, do not edit)"


def job_register(mode="enforce", starter=True, job="nightly-sweep", **extra):
    """mode_register with one `cloud_run_job` entry on payments-api."""
    reg = mode_register(mode, **extra)
    e = {"cloud_run_job": job, "region": "europe-west1", "runs_as": "payments-api"}
    if starter:
        e["starter"] = {"attached_by": ["payments-api-run"]}
    reg["repos"][0]["deploys"].append(e)
    return reg


def with_starter(marked=True):
    return state(*(full_state()["service_accounts"] + [live(STARTER, MK + SD if marked else SD, STARTER)]))


def starter_checks():
    four = [insync()] * 4
    expect("starter-created-marked", job_register(), full_state(),
           four + [act("create-service-account", name=STARTER, display_name=STARTER, description=MK + SD)])
    expect("starter-report-is-drift", job_register("report"), full_state(),
           four + [drift("create-service-account", name=STARTER, display_name=STARTER, description=MK + SD)])
    expect("starter-live-marked-in-sync", job_register(), with_starter(), four + [insync()])
    for mode in ("enforce", "report"):
        expect_error("starter-live-unmarked-refused (%s)" % mode, job_register(mode), with_starter(marked=False),
                     "%s: an account of this name already exists and is not marked [project-owned]: F6 never adopts "
                     "an account" % STARTER)
    expect("starter-key-removed-reports-unregistered-account", job_register(starter=False), with_starter(),
           four + [act("unregistered-account", service_account=STARTER, description=MK + SD)])


FIXTURE = Path(__file__).resolve().parent / "fixtures-handover" / "handover-cases.json"
FIXTURE_SHA256 = "b15ec2bc3590eac8e936e3a66fa68111af7373bd5310a9390c9402c4373442a4"


def fixture_register(case):
    """A mode register in enforce whose one service gives the case's account name, the entry carrying its texts."""
    d = case["name"].rsplit("-", 1)[0]
    sas = [{"name": n, "description": "the other account of " + d} for n in (d + "-run", d + "-deployer")]
    for e in sas:
        if e["name"] == case["name"]:
            e["description"] = case["description"]
            if case["display_name"] is not None:
                e["display_name"] = case["display_name"]
    reg = mode_register(service_accounts=sas)
    reg["repos"] = [{"name": d, "deploys": [{"cloud_run": d, "region": "europe-west1"}]}]
    return reg


def fixture_state(case):
    """Both accounts of the service live and marked, the case's one with the fixture's live texts."""
    d = case["name"].rsplit("-", 1)[0]
    mine = live(case["name"], case.get("live_description"), case.get("live_display_name") or "anything")
    other = [mlive(n, "the other account of " + d) for n in (d + "-run", d + "-deployer") if n != case["name"]]
    return state(mine, *other)


def fixture_checks():
    try:
        raw = FIXTURE.read_bytes()
    except OSError as e:
        check("handover-fixture-checksum", False, str(e))
        return
    check("handover-fixture-checksum", hashlib.sha256(raw).hexdigest() == FIXTURE_SHA256,
          hashlib.sha256(raw).hexdigest())
    cases = json.loads(raw)["cases"]
    seen = set()
    for c in cases:
        name = "handover-fixture-%s" % c["id"]
        if "refused_bytes" in c:
            seen.add("refused")
            expect_error(name + "-refused", fixture_register(c), state(),
                         "description is %d bytes, the limit is 240" % c["refused_bytes"])
        elif c["handover"] == "withdrawn":
            seen.add("withdrawn")
            expect(name + "-in-sync", register([entry(c["name"], c["description"], display_name=c["display_name"])]),
                   fixture_state(c), [insync()])
        elif "job" in c:
            seen.add("job")
            reg = job_register(job=c["job"])
            st = state(*(full_state()["service_accounts"] + [live(c["name"], c["live_description"], c["name"])]))
            expect(name + "-in-sync", reg, st, [insync()] * 5)
        else:
            seen.add("plain")
            expect(name + "-in-sync", fixture_register(c), fixture_state(c), [insync()] * 2)
    check("handover-fixture-every-kind-of-case", len(cases) == 8 and seen == {"plain", "job", "refused", "withdrawn"},
          "%d cases, %s" % (len(cases), sorted(seen)))


def outside_mode_checks():
    """A register without the mode never strips the marker from a live account."""
    reg = register([entry("payments-api-deployer"), entry("ledger-api-deployer")])
    marked = state(live("payments-api-deployer", MK + DESC), live("ledger-api-deployer"))
    msg = ("error: payments-api-deployer: the live account is marked [project-owned] but the register does not set "
           "defaults.accounts: project-owned: F6 does not remove the marker. Set the key, or have the "
           "access-provisioning side withdraw the hand-over")
    for how, r, extra in (("enforce", reg, ()), ("report", dict(reg, defaults={"mode": "report"}), ()),
                          ("report-only", reg, ("--report-only",))):
        with tempfile.TemporaryDirectory() as t:
            rc, out, err = run(r, marked, t, extra=extra)
        check("marked-deployer-outside-the-mode-refused (%s)" % how, rc == 1 and out == "" and err.strip() == msg,
              "rc=%d out=%r err=%r" % (rc, out[:120], err[:200]))
    expect("unmarked-deployer-outside-the-mode-unchanged", reg,
           state(live("payments-api-deployer", "old text"), live("ledger-api-deployer")),
           [update("payments-api-deployer", "description", "old text", DESC), insync()])


def main():
    N = "payments-api-deployer"

    # 1. golden static fixture
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(FIXTURES / "register.yaml", FIXTURES / "state-empty.json", t, True)
    want = json.loads((FIXTURES / "expected-create.json").read_text())
    check("golden fixture", rc == 0 and json.loads(out or "null") == want,
          "rc=%d out=%r err=%r" % (rc, out[:200], err[:200]))

    # 2. create only the missing ones, in register order
    expect("create missing", register([entry(N)]), state(), [create(N)])
    expect("create only the missing",
           register([entry("one-aa-deployer"), entry("two-bb-deployer"), entry("three-cc-deployer")]),
           state(live("two-bb-deployer")),
           [create("one-aa-deployer"), insync(), create("three-cc-deployer")])

    # 2b. display_name defaults to the SA name on create only (docs 7.2); compared only when stated
    expect("create: display_name defaults to name", register([entry(N, display_name=None)]),
           state(), [create(N, display_name=N)])
    expect("no display_name in register -> never drift on it", register([entry(N, display_name=None)]),
           state(live(N, display_name="whatever")), [insync()])

    # 3. in-sync
    expect("existing in sync", register([entry(N)]), state(live(N)), [insync()])

    # 4. description / display_name differ -> update (enforce)
    expect("description differs", register([entry(N)]), state(live(N, description="old")),
           [update(N, "description", "old", DESC)])
    expect("display_name differs", register([entry(N)]), state(live(N, display_name="old")),
           [update(N, "display_name", "old", "Payments deployer")])
    expect("both differ", register([entry(N)]),
           state(live(N, description="old d", display_name="old n")),
           [update(N, "description", "old d", DESC),
            update(N, "display_name", "old n", "Payments deployer")], ordered=False)

    # 5. report mode -> drift only, never a write
    expect("report: missing -> drift", register([entry(N)], mode="report"), state(),
           [drift("create-service-account", name=N, display_name="Payments deployer",
                  description=DESC)])
    expect("report: differs -> drift", register([entry(N)], mode="report"),
           state(live(N, description="old")),
           [drift("update-service-account", name=N, field="description", **{"from": "old", "to": DESC})])
    expect("report: in sync", register([entry(N)], mode="report"), state(live(N)), [insync()])
    expect("entry mode overrides default", register(
        [entry("one-aa-deployer", mode="enforce"), entry("two-bb-deployer")], mode="report"), state(),
        [create("one-aa-deployer"),
         drift("create-service-account", name="two-bb-deployer", display_name="Payments deployer",
               description=DESC)])
    reg = register([entry(N)])
    del reg["defaults"]
    expect("mode defaults to report", reg, state(),
           [drift("create-service-account", name=N, display_name="Payments deployer",
                  description=DESC)])

    # 6. name validation (6-30 chars, ^[a-z][a-z0-9-]*$, no trailing hyphen) -> error
    for label, name in [
        ("5 chars", "abcde"), ("31 chars", "a" * 31), ("uppercase", "Payments-deployer"),
        ("leading digit", "1payments-deployer"), ("underscore", "payments_deployer"),
        ("trailing hyphen", "payments-deployer-"), ("empty", ""), ("dot", "payments.deployer"),
    ]:
        expect_error("bad name: " + label, register([entry(name)]), state(), name or "service_accounts")
    # boundaries are accepted
    expect("10 chars ok", register([entry("a-deployer")]), state(), [create("a-deployer")])
    expect("30 chars ok", register([entry("a" * 21 + "-deployer")]), state(), [create("a" * 21 + "-deployer")])

    # 7. description required (missing, empty) and bounded
    e = entry(N)
    del e["description"]
    expect_error("missing description", register([e]), state(), N)
    expect_error("empty description", register([entry(N, description="")]), state(), N)
    expect_error("description > 256", register([entry(N, description="x" * 257)]), state(), N)
    expect_error("display_name > 100", register([entry(N, display_name="x" * 101)]), state(), N)

    # 8. no partial plan: one bad entry refuses the whole run
    expect_error("no partial plan", register([entry("one-aa-deployer"), entry("BAD")]), state(), "BAD")

    # 9. an SA that exists live but is not in the register -> no action at all
    expect("unlisted live SA untouched", register([entry(N)]),
           state(live(N), live("legacy-zz-deployer", description="who knows")), [insync()])
    expect("empty register list", register([]), state(live("legacy-zz-deployer")), [])
    reg = register([])
    del reg["service_accounts"]
    expect("no service_accounts key", reg, state(live("legacy-zz-deployer")), [])
    expect("removed from register -> no action", register([entry("one-aa-deployer")]),
           state(live("one-aa-deployer"), live(N)), [insync()])

    # 10. NEVER list: no delete / key / role verbs, repo is always null, exact keys
    for mode in ("enforce", "report"):
        acts = plan("never-list " + mode,
                    register([entry("one-aa-deployer"), entry("two-bb-deployer"), entry("three-cc-deployer")],
                             mode=mode),
                    state(live("two-bb-deployer", description="old"), live("legacy-zz-deployer")))
        if acts is None:
            continue
        check("never verbs " + mode, all(a["action"] in ALLOWED_VERBS for a in acts), json.dumps(acts))
        blob = json.dumps(acts).lower()
        check("never delete/key/role " + mode,
              not any(w in blob for w in ("delete", "key", "role", "iam", "binding", "member")), blob)
        check("never legacy touched " + mode, "legacy-zz-deployer" not in blob, blob)
        check("repo null + feature " + mode,
              all(a["repo"] is None and a["feature"] == "service-accounts" for a in acts), blob)
        check("exact keys " + mode,
              all(list(a) == ["feature", "repo", "action", "details"] for a in acts), blob)
        if mode == "report":
            check("report only non-write", all(a["action"] in {"drift", "in-sync", "skip"}
                                               for a in acts), blob)

    # 11. unknown keys are ignored (at every level), repos are not this feature's business
    e = entry(N, future_key={"x": 1})
    reg = register([e], something_new=[1], repos=[{"name": "payments-api", "gcp": {"service_accounts": ["nope-nope"]},
                                                  "deploys": [{"cloud_run": "payments-api", "region": "europe-west1"}]}])
    expect("unknown keys ignored", reg, state(live(N)), [insync()])

    # 12. determinism, bad version
    reg = register([entry("one-aa-deployer"), entry("two-bb-deployer")])
    a1, a2 = plan("determinism 1", reg, state()), plan("determinism 2", reg, state())
    check("determinism", a1 is not None and a1 == a2)
    bad = register([entry(N)])
    bad["version"] = 2
    expect_error("version != 1", bad, state(), "register")

    # 13. ruling 21: F6 creates/updates only `<d>-deployer` SAs and never adopts any other name
    # (so repo-admin, github-releaser and every JGD-declared SA are refused by name, in both modes).
    for mode in ("enforce", "report"):
        expect_error("not a project SA: repo-admin create (" + mode + ")",
                     register([entry("one-aa-deployer"), entry("repo-admin")], mode=mode), state(),
                     "repo-admin is not a project SA")
        expect_error("not a project SA: repo-admin update (" + mode + ")",
                     register([entry("repo-admin", description="changed")], mode=mode),
                     state(live("repo-admin")), "repo-admin is not a project SA")
        expect_error("never adopt an existing non-deployer SA (" + mode + ")",
                     register([entry("github-releaser")], mode=mode), state(live("github-releaser")),
                     "github-releaser is not a project SA")
        expect_error("a runtime SA is JGD's (" + mode + ")",
                     register([entry("payments-api-run")], mode=mode), state(),
                     "payments-api-run is not a project SA")
    # review 3: only `<d>-deployer` for a deployable the register has, never any `*-deployer`
    for mode in ("enforce", "report"):
        expect_error("deployer of no deployable (" + mode + ")",
                     register([entry("github-deployer")], mode=mode, repos=[]), state(),
                     "github-deployer")
        expect_error("deployer of another repo's name only (" + mode + ")",
                     register([entry("github-deployer")], mode=mode,
                              repos=[{"name": "github", "deploys": [{"cloud_run": "payments-api",
                                                                      "region": "europe-west1"}]}]),
                     state(live("github-deployer")), "github-deployer")
    expect("deployer of a registered deployable ok", register([entry("github-deployer")], repos=[
        {"name": "gh", "deploys": [{"cloud_run": "github", "region": "europe-west1"}]}]),
        state(), [create("github-deployer")])
    # review 1: F6 enforces deployable uniqueness (same check as F1-F4, F5, F7)
    expect_error("dup deployable across repos", register([entry(N)], repos=[
        {"name": "a", "deploys": [{"cloud_run": "payments-api", "region": "europe-west1"}]},
        {"name": "b", "deploys": [{"cloud_run": "payments-api", "region": "europe-west1"}]}]),
        state(), "belongs to exactly one repo")
    # review 8: a trailing newline is not part of a valid name
    expect_error("trailing newline", register([entry(N + "\n")], repos=[
        {"name": "a", "deploys": [{"cloud_run": "payments-api", "region": "europe-west1"}]}]),
        state(), "service_accounts")
    # owner ruling 2026-10-20: the `--protected-service-accounts` flag is gone (argparse exit 2)
    with tempfile.TemporaryDirectory() as t:
        rc, out, err = run(register([entry("one-aa-deployer")]), state(), t,
                           extra=["--protected-service-accounts", ""])
    check("removed flag is rejected", rc == 2 and out.strip() == "", "rc=%d out=%r" % (rc, out[:80]))

    mode_checks()
    tester_checks()
    starter_checks()
    fixture_checks()
    outside_mode_checks()

    print("repos_sa_plan: %d checks, %d failed" % (COUNT[0], len(FAILURES)))
    for f in FAILURES:
        print("  FAIL " + f)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
