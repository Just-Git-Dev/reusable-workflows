#!/usr/bin/env python3
"""Tests for scripts/repos_wait.py, the one helper for the propagation waits of the mode
`accounts: project-owned` (docs/repos-register.md section 12.5, cases 5 and 6 of 12.9).

A stub program stands in for `gcloud` and for the wrapped command: it answers from a scenario list
(one {rc, out, err} per call, the last one repeating) and counts its calls. REPOS_RETRY_SLEEP_SECONDS=0
keeps the runs instant. Streams matter here, so every case looks at stdout and stderr apart.

Usage:  python3 tests/run_repos_wait_tests.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WAIT = Path(os.environ.get("REPOS_WAIT_PATH") or ROOT / "scripts" / "repos_wait.py")   # a mutated copy, for mutation runs
FAILURES = []
RAN = 0

STUB = """#!/usr/bin/env python3
import json, os, sys
d = os.environ["STUB_DIR"]
n = int(open(d + "/count").read()) if os.path.exists(d + "/count") else 0
open(d + "/count", "w").write(str(n + 1))
with open(d + "/argv.log", "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
scn = json.load(open(d + "/scenario.json"))
s = scn[min(n, len(scn) - 1)]
sys.stdout.write(s.get("out", ""))
sys.stderr.write(s.get("err", ""))
sys.exit(s.get("rc", 0))
"""

PROJECT = "example-proj"
ADMIN = f"repo-admin@{PROJECT}.iam.gserviceaccount.com"
RUN_EMAIL = f"payments-api-run@{PROJECT}.iam.gserviceaccount.com"
SHARED_EMAIL = f"shared-releaser@{PROJECT}.iam.gserviceaccount.com"
NOT_FOUND = {"rc": 1, "err": "ERROR: (gcloud.iam) NOT_FOUND: Unknown service account\n"}
OK = {"rc": 0, "out": '{"etag": "BwXx"}\n', "err": "Updated IAM policy\n"}
FINAL_TAIL = ("A new account or grant can take minutes to be honoured by Google (propagation). "
              "Run this again: it continues where it stopped.")


class Missing(dict):
    """What jl() gives for output that is not JSON: every lookup works and nothing equals real data."""
    def __missing__(self, key):
        return Missing()


def jl(text):
    try:
        return json.loads(text)
    except ValueError:
        return Missing()


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {detail}")


class Env:
    """A scratch dir with the stub installed as `gcloud` and as `cmd`."""

    def __init__(self, scenario):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        (t / "bin").mkdir()
        (t / "stub").mkdir()
        for n in ("gcloud", "cmd"):
            (t / "bin" / n).write_text(STUB)
            (t / "bin" / n).chmod(0o755)
        (t / "stub" / "scenario.json").write_text(json.dumps(scenario))
        self.env = dict(os.environ, PATH=f"{t / 'bin'}:{os.environ['PATH']}", STUB_DIR=str(t / "stub"),
                        REPOS_RETRY_SLEEP_SECONDS="0")
        self.t = t

    def calls(self):
        f = self.t / "stub" / "argv.log"
        return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []

    def close(self):
        self.tmp.cleanup()


def run_cli(scenario, *args, env_extra=None):
    e = Env(scenario)
    try:
        for k, v in (env_extra or {}).items():
            e.env.pop(k, None) if v is None else e.env.__setitem__(k, v)
        p = subprocess.run([sys.executable, str(WAIT), *args], capture_output=True, text=True, env=e.env, timeout=60)
        return p.returncode, p.stdout, p.stderr, e.calls()
    finally:
        e.close()


DRIVER = """
import json, os, sys
sys.path.insert(0, os.environ["SCRIPTS"])
import repos_wait
fn = os.environ["FN"]
if fn == "list":
    r = repos_wait.list_accounts("example-proj", os.environ["MUST_HOLD"])
elif fn == "read":
    r = [repos_wait.read_account(["cmd", "iam", "service-accounts", "describe", e], "example-proj", e)[0]
         for e in json.loads(os.environ["NAMES"])]
else:
    r = repos_wait.wait_for_accounts("example-proj", os.environ["MUST_HOLD"], json.loads(os.environ["NAMES"]),
                                     wait=os.environ.get("WAIT", "1") == "1")
print(json.dumps(r, sort_keys=True))
"""


def run_fn(scenario, fn, must_hold=ADMIN, names=None, wait=True):
    e = Env(scenario)
    try:
        e.env.update(SCRIPTS=str(WAIT.parent), FN=fn, MUST_HOLD=must_hold, NAMES=json.dumps(names or []),
                     WAIT="1" if wait else "0")
        p = subprocess.run([sys.executable, "-c", DRIVER], capture_output=True, text=True, env=e.env, timeout=60)
        return p.returncode, p.stdout, p.stderr, e.calls()
    finally:
        e.close()


def progress(email, reason, tries):
    return [f"waiting for {email}: {reason} (try {n} of 22, next in 20 s)" for n in tries]


def final(email, reason):
    return (f"::error::{email}: still refused after 22 tries, 20 s apart (7 minutes): {reason}. {FINAL_TAIL}")


R_RUN = "the account is not found (has F6 created it?)"
R_OTHER = "the account is not found (the access-provisioning side declares it)"
R_INVOKER = ("the account is not found (a job's own starter: has F6 created it? a shared account: the "
             "access-provisioning side declares it)")
R_BOTH = "the account is not found (has F6 created it?), or repo-admin lacks the permission for this call"


def cases():
    cmd = ["--", "cmd", "iam", "service-accounts", "get-iam-policy", RUN_EMAIL]
    w1 = ["run", "--for", "W1", "--email", RUN_EMAIL]

    # accepted on try 1: no progress line, its output as it was
    rc, out, err, calls = run_cli([OK], *w1, *cmd)
    check("W1 accepted on try 1: rc 0", rc == 0, (rc, err))
    check("W1 accepted on try 1: stdout is the command's", out == OK["out"], out)
    check("W1 accepted on try 1: one call, no progress line", len(calls) == 1 and "waiting for" not in err, (calls, err))
    check("W1 accepted on try 1: stderr is the command's", err == OK["err"], err)

    # accepted on try 5: progress after tries 1 and 4, stdout parses as JSON, progress only on stderr
    rc, out, err, calls = run_cli([NOT_FOUND] * 4 + [OK], *w1, *cmd)
    check("accepted on try 5: rc 0, 5 calls", rc == 0 and len(calls) == 5, (rc, len(calls), err))
    check("accepted on try 5: exactly two progress lines, the exact text",
          [l for l in err.splitlines() if l.startswith("waiting")] == progress(RUN_EMAIL, R_RUN, (1, 4)), err)
    check("accepted on try 5: stdout parses as JSON and holds nothing else", jl(out) == {"etag": "BwXx"}, out)
    check("accepted on try 5: the accepted attempt's stderr follows the progress lines",
          (err.splitlines() or [""])[-1] == "Updated IAM policy", err)
    check("accepted on try 5: a refused attempt's text is not shown", "Unknown service account" not in err, err)

    # never accepted: 22 calls, 7 progress lines, the final message, Google's last text, rc 1
    rc, out, err, calls = run_cli([NOT_FOUND], *w1, *cmd)
    lines = err.splitlines()
    check("never accepted: rc 1, nothing on stdout, 22 calls", rc == 1 and out == "" and len(calls) == 22, (rc, out, len(calls)))
    check("never accepted: 7 progress lines after tries 1,4,7,10,13,16,19",
          [l for l in lines if l.startswith("waiting")] == progress(RUN_EMAIL, R_RUN, (1, 4, 7, 10, 13, 16, 19)), err)
    check("never accepted: the final message, then Google's last text on the next line",
          lines[-2:] == [final(RUN_EMAIL, R_RUN), NOT_FOUND["err"].rstrip("\n")], lines[-3:])
    check("never accepted: the sleep variable does not change the message", "20 s apart (7 minutes)" in err, err)

    # another error: one call, its text and its own exit code, nothing on stdout
    rc, out, err, calls = run_cli([{"rc": 3, "out": "partial", "err": "ERROR: boom\n"}], *w1, *cmd)
    check("other error: 1 call, its exit code, its text", rc == 3 and len(calls) == 1 and "ERROR: boom" in err, (rc, calls, err))
    check("other error: nothing on stdout, no progress line", out == "" and "waiting for" not in err, (out, err))

    # a W3 text under --for W1 is not retried; W3 under --for W3 is
    w3text = {"rc": 1, "err": "ERROR: Permission 'iam.serviceaccounts.actAs' denied on service account\n"}
    rc, out, err, calls = run_cli([w3text], *w1, *cmd)
    check("W3 text under --for W1: not retried, own exit code", rc == 1 and len(calls) == 1, (rc, len(calls), err))
    rc, out, err, calls = run_cli([w3text, w3text, OK], "run", "--for", "W3", "--email", RUN_EMAIL, "--", "cmd", "run", "deploy")
    check("W3: refused twice then accepted: rc 0, 3 calls", rc == 0 and len(calls) == 3, (rc, len(calls), err))
    check("W3: progress line names the account and the reason",
          progress(RUN_EMAIL, "repo-admin may not act as it yet", (1,))[0] in err, err)

    # W2: the member's email and "does not exist"; needs --member
    w2text = {"rc": 1, "err": f"ERROR: Service account {SHARED_EMAIL} does not exist.\n"}
    rc, out, err, calls = run_cli([w2text, w2text, OK], "run", "--for", "W2", "--email", RUN_EMAIL, "--member", SHARED_EMAIL,
                                  "--", "cmd", "add-iam-policy-binding")
    check("W2: refused twice then accepted", rc == 0 and len(calls) == 3, (rc, len(calls), err))
    check("W2: progress names the member", progress(SHARED_EMAIL, "the member is not known yet", (1,))[0] in err, err)
    rc, out, err, calls = run_cli([w2text], "run", "--for", "W2", "--email", RUN_EMAIL, "--", "cmd", "x")
    check("W2 without --member: exit 2, nothing run", rc == 2 and calls == [], (rc, calls))
    rc, out, err, calls = run_cli([w2text], "run", "--for", "W1", "--email", RUN_EMAIL, "--member", SHARED_EMAIL, "--", "cmd", "x")
    check("W2 text under --for W1 only: not retried", rc == 1 and len(calls) == 1, (rc, len(calls)))
    rc, out, err, calls = run_cli([w2text], "run", "--for", "W2", "--email", RUN_EMAIL, "--member", SHARED_EMAIL, "--", "cmd", "x")
    check("W2 never accepted: 22 calls, final message names the member",
          rc == 1 and len(calls) == 22 and final(SHARED_EMAIL, "the member is not known yet") in err, (rc, len(calls), err[-300:]))

    # a bad command line exits 2 and runs nothing
    rc, out, err, calls = run_cli([OK], "run", "--email", RUN_EMAIL, "--", "cmd")
    check("no --for: exit 2, nothing run", rc == 2 and calls == [], (rc, calls))
    rc, out, err, calls = run_cli([OK], "run", "--for", "W9", "--email", RUN_EMAIL, "--", "cmd")
    check("unknown --for: exit 2", rc == 2 and calls == [], (rc, calls))
    rc, out, err, calls = run_cli([OK], "run", "--for", "W1", "--", "cmd")
    check("no --email: exit 2", rc == 2 and calls == [], (rc, calls))

    # a text that fits two rows is named by the first of W3, W2, W1
    both = {"rc": 1, "err": f"NOT_FOUND: iam.serviceaccounts.actas and {SHARED_EMAIL} does not exist\n"}
    rc, out, err, calls = run_cli([both, OK], "run", "--for", "W1", "--for", "W2", "--for", "W3", "--email", RUN_EMAIL,
                                  "--member", SHARED_EMAIL, "--", "cmd", "x")
    check("two rows fit: W3 is named", progress(RUN_EMAIL, "repo-admin may not act as it yet", (1,))[0] in err, err)

    # the reason of W1 follows the account's name and the last text
    other = f"github-releaser@{PROJECT}.iam.gserviceaccount.com"
    rc, out, err, calls = run_cli([NOT_FOUND], "run", "--for", "W1", "--email", other, "--", "cmd", "x")
    check("W1, an account of the access side", final(other, R_OTHER) in err, err[-300:])
    deployer = f"payments-api-deployer@{PROJECT}.iam.gserviceaccount.com"
    rc, out, err, calls = run_cli([NOT_FOUND], "run", "--for", "W1", "--email", deployer, "--", "cmd", "x")
    check("W1, a -deployer account", final(deployer, R_RUN) in err, err[-300:])
    starter = f"nightly-sweep-invoker@{PROJECT}.iam.gserviceaccount.com"
    rc, out, err, calls = run_cli([NOT_FOUND], "run", "--for", "W1", "--email", starter, "--", "cmd", "x")
    check("W1, a -invoker account: the text names both sides", final(starter, R_INVOKER) in err, err[-300:])
    tester = f"payments-api-tester@{PROJECT}.iam.gserviceaccount.com"
    rc, out, err, calls = run_cli([NOT_FOUND], "run", "--for", "W1", "--email", tester, "--", "cmd", "x")
    check("W1, a -tester account (F6 creates it)", final(tester, R_RUN) in err, err[-300:])
    denied = {"rc": 1, "err": "ERROR: PERMISSION_DENIED: Permission denied on resource (or it may not exist).\n"}
    rc, out, err, calls = run_cli([denied], *w1, *cmd)
    check("may not exist: 22 tries, the message names both causes, Google's text follows",
          rc == 1 and len(calls) == 22 and final(RUN_EMAIL, R_BOTH) in err and "(or it may not exist)" in (err.splitlines() or [""])[-1],
          (rc, len(calls), err[-400:]))
    rc, out, err, calls = run_cli([denied], "run", "--for", "W1", "--email", other, "--", "cmd", "x")
    check("may not exist beats the name rule", final(other, R_BOTH) in err, err[-300:])

    # numbers
    rc, out, err, _ = run_cli([OK], "numbers", env_extra={"REPOS_RETRY_SLEEP_SECONDS": None})
    check("numbers: 22 20", rc == 0 and out == "22 20\n", (rc, out))
    rc, out, err, _ = run_cli([OK], "numbers", env_extra={"REPOS_RETRY_SLEEP_SECONDS": "0"})
    check("numbers: the second number follows the variable", out == "22 0\n", out)

    # list_accounts
    acct = lambda n, d=None, dn=None, dom=PROJECT: dict({"email": f"{n}@{dom}.iam.gserviceaccount.com"},
                                                        **({"description": d} if d is not None else {}),
                                                        **({"displayName": dn} if dn is not None else {}))
    good = [acct("repo-admin"), acct("payments-api-run", "[project-owned] x", "Pay"), acct("bare"),
            acct("other-proj-acct", "d", "D", dom="another-proj")]
    rc, out, err, calls = run_fn([{"rc": 0, "out": json.dumps(good)}], "list")
    check("list_accounts: description and display name, '' for a missing field, other project left out",
          rc == 0 and jl(out) == {"repo-admin": {"description": "", "display_name": ""},
                                          "payments-api-run": {"description": "[project-owned] x", "display_name": "Pay"},
                                          "bare": {"description": "", "display_name": ""}}, (rc, out, err))
    check("list_accounts: one gcloud list call for this project", len(calls) == 1 and calls[0][:3] == ["iam", "service-accounts", "list"]
          and f"--project={PROJECT}" in calls[0] and "--format=json" in calls[0], calls)
    trust = f"error: register: the live account list of {PROJECT} does not hold {ADMIN}: the read cannot be trusted"
    for label, body in (("must_hold missing", json.dumps([acct("bare")])), ("empty answer", "[]"),
                        ("only another project", json.dumps([acct("repo-admin", dom="another-proj")]))):
        rc, out, err, calls = run_fn([{"rc": 0, "out": body}], "list")
        check(f"list_accounts, {label}: exit 1 with the text", rc == 1 and trust in err and out == "" and len(calls) == 1, (rc, err))
    rc, out, err, calls = run_fn([{"rc": 1, "err": "ERROR: (gcloud.iam) PERMISSION_DENIED: nope\n"}], "list")
    check("list_accounts, gcloud refused: its own text, exit 1, never waits",
          rc == 1 and "error: register: gcloud iam service-accounts list failed: " in err and "PERMISSION_DENIED: nope" in err
          and len(calls) == 1, (rc, err, len(calls)))

    # wait_for_accounts
    have = json.dumps([acct("repo-admin"), acct("payments-api-run", "d", "n")])
    miss = json.dumps([acct("repo-admin")])
    rc, out, err, calls = run_fn([{"rc": 0, "out": have}], "wait", names=["payments-api-run"])
    check("wait_for_accounts: present at once, no line, one read", rc == 0 and len(calls) == 1 and "waiting" not in err, (rc, err))
    rc, out, err, calls = run_fn([{"rc": 0, "out": miss}] * 4 + [{"rc": 0, "out": have}], "wait", names=["payments-api-run"])
    check("wait_for_accounts: found on round 5: 5 reads, one progress line a minute",
          rc == 0 and len(calls) == 5 and err.count("waiting for") == 2 and jl(out)["payments-api-run"]["description"] == "d",
          (rc, len(calls), err))
    rc, out, err, calls = run_fn([{"rc": 0, "out": miss}], "wait", names=["payments-api-run", "ledger-worker-run"])
    a, b = RUN_EMAIL, f"ledger-worker-run@{PROJECT}.iam.gserviceaccount.com"
    check("wait_for_accounts: two missing: 22 reads, 14 progress lines, two final lines in the order asked",
          rc == 1 and len(calls) == 22 and err.count("waiting for") == 14 and out == "", (rc, len(calls), err.count("waiting for")))
    check("wait_for_accounts: the final lines", final(a, R_RUN) in err and final(b, R_RUN) in err
          and err.index(final(a, R_RUN)) < err.index(final(b, R_RUN)), err[-400:])
    rc, out, err, calls = run_fn([{"rc": 0, "out": miss}], "wait", names=["payments-api-run"], wait=False)
    check("wait_for_accounts(wait=False): one read, returns what it found, exit 0",
          rc == 0 and len(calls) == 1 and "payments-api-run" not in jl(out) and "repo-admin" in jl(out), (rc, out, err))
    rc, out, err, calls = run_fn([{"rc": 0, "out": "[]"}], "wait", names=["payments-api-run"])
    check("wait_for_accounts: an untrusted list fails at once", rc == 1 and len(calls) == 1 and "cannot be trusted" in err, (rc, err))


SLEEP_DRIVER = """
import json, os, sys
sys.path.insert(0, os.environ["SCRIPTS"])
import repos_wait
rec = []
repos_wait.time.sleep = rec.append
kind = os.environ["KIND"]
rc = 0
try:
    if kind == "run":
        rc = repos_wait.main(json.loads(os.environ["ARGV"]))
    else:
        repos_wait.wait_for_accounts("example-proj", os.environ["MUST_HOLD"], iter(json.loads(os.environ["NAMES"])),
                                     wait=os.environ.get("WAIT", "1") == "1")
except SystemExit as e:
    rc = e.code
open(os.environ["REC"], "w").write(json.dumps(rec))
sys.exit(rc or 0)
"""


def run_sleeps(scenario, kind, argv=None, names=None, wait=True):
    """Run with time.sleep patched and the sleep variable UNSET; return (rc, the recorded sleeps, stderr)."""
    e = Env(scenario)
    try:
        e.env.pop("REPOS_RETRY_SLEEP_SECONDS", None)
        rec = e.t / "rec.json"
        e.env.update(SCRIPTS=str(WAIT.parent), KIND=kind, ARGV=json.dumps(argv or []), MUST_HOLD=ADMIN,
                     NAMES=json.dumps(names or []), WAIT="1" if wait else "0", REC=str(rec))
        p = subprocess.run([sys.executable, "-c", SLEEP_DRIVER], capture_output=True, text=True, env=e.env, timeout=60)
        return p.returncode, (json.loads(rec.read_text()) if rec.exists() else None), p.stderr
    finally:
        e.close()


def more_cases():
    """Review S4, M1, M2, M6 and the shell form of list_accounts."""
    cmdline = ["run", "--for", "W1", "--email", RUN_EMAIL, "--", "cmd", "x"]
    # S4: the helper really sleeps 20 s between tries: 21 sleeps, none when accepted at once or not waiting
    rc, rec, err = run_sleeps([NOT_FOUND], "run", cmdline)
    check("sleeps: never accepted = 21 sleeps of 20 s (7 minutes)", rc == 1 and rec == [20.0] * 21, (rc, rec))
    rc, rec, err = run_sleeps([OK], "run", cmdline)
    check("sleeps: accepted on try 1 = no sleep", rc == 0 and rec == [], (rc, rec))
    rc, rec, err = run_sleeps([NOT_FOUND] * 4 + [OK], "run", cmdline)
    check("sleeps: accepted on try 5 = 4 sleeps", rc == 0 and rec == [20.0] * 4, (rc, rec))
    miss = json.dumps([{"email": ADMIN}])
    rc, rec, err = run_sleeps([{"rc": 0, "out": miss}], "wait", names=["payments-api-run"])
    check("sleeps: wait_for_accounts never found = 21 sleeps of 20 s", rc == 1 and rec == [20.0] * 21, (rc, rec))
    rc, rec, err = run_sleeps([{"rc": 0, "out": miss}], "wait", names=["payments-api-run"], wait=False)
    check("sleeps: wait=False never sleeps", rc == 0 and rec == [], (rc, rec))

    # M1: a generator passed as `names` is used up in round 1; the helper must still wait for the account
    have = json.dumps([{"email": ADMIN}, {"email": RUN_EMAIL}])
    rc, rec, err = run_sleeps([{"rc": 0, "out": miss}, {"rc": 0, "out": miss}, {"rc": 0, "out": have}], "wait",
                              names=["payments-api-run"])
    check("a generator as names: waits for the account, then returns", rc == 0 and len(rec) == 2, (rc, rec, err))

    # M2: a command that is not installed is one line and exit 127, never a traceback
    rc, out, err, calls = run_cli([OK], "run", "--for", "W1", "--email", RUN_EMAIL, "--", "no-such-command-here", "x")
    check("missing command: one line, exit 127, no traceback",
          rc == 127 and out == "" and "Traceback" not in err and err.startswith("error: register: cannot run no-such-command-here: ")
          and len(err.strip().splitlines()) == 1, (rc, err))

    # M6: one case for each surviving mutation
    other_member = f"someone-else@{PROJECT}.iam.gserviceaccount.com"
    w2text = {"rc": 1, "err": f"ERROR: Service account {other_member} does not exist.\n"}
    rc, out, err, calls = run_cli([w2text], "run", "--for", "W2", "--email", RUN_EMAIL, "--member", SHARED_EMAIL, "--", "cmd", "x")
    check("W2 needs the member's own email in the text: another account's text is not retried",
          rc == 1 and len(calls) == 1, (rc, len(calls)))
    both = {"rc": 1, "err": f"NOT_FOUND: {SHARED_EMAIL} does not exist\n"}
    rc, out, err, calls = run_cli([both, OK], "run", "--for", "W1", "--for", "W2", "--email", RUN_EMAIL, "--member", SHARED_EMAIL,
                                  "--", "cmd", "x")
    check("W2 is named before W1 when both fit", progress(SHARED_EMAIL, "the member is not known yet", (1,))[0] in err, err)
    noisy = {"rc": 1, "out": "PARTIAL STDOUT", "err": NOT_FOUND["err"]}
    rc, out, err, calls = run_cli([noisy], *["run", "--for", "W1", "--email", RUN_EMAIL, "--", "cmd", "x"])
    check("never accepted: the last refused attempt's stdout is not shown", rc == 1 and out == "", (rc, out))
    rc, out, err, calls = run_fn([{"rc": 0, "out": '{"email": "x"}'}], "list")
    check("list_accounts: an answer that is not a JSON list fails with the gcloud text",
          rc == 1 and "error: register: gcloud iam service-accounts list failed: " in err and "Traceback" not in err, (rc, err))
    rc, out, err, calls = run_fn([{"rc": 0, "out": "not json at all"}], "list")
    check("list_accounts: an answer that is not JSON fails with the gcloud text", rc == 1 and "Traceback" not in err, (rc, err))

    # the shell form: list-accounts
    acct = lambda n, d=None, dn=None: dict({"email": f"{n}@{PROJECT}.iam.gserviceaccount.com"},
                                           **({"description": d} if d is not None else {}),
                                           **({"displayName": dn} if dn is not None else {}))
    good = json.dumps([acct("repo-admin"), acct("payments-api-run", "[project-owned] x", "Pay")])
    args = ["list-accounts", "--project", PROJECT, "--must-hold", ADMIN]
    rc, out, err, calls = run_cli([{"rc": 0, "out": good, "err": "gcloud noise\n"}], *args)
    check("list-accounts: the map as JSON on stdout, exit 0, nothing of gcloud's stderr on stdout",
          rc == 0 and json.loads(out) == {"repo-admin": {"description": "", "display_name": ""},
                                          "payments-api-run": {"description": "[project-owned] x", "display_name": "Pay"}}
          and len(calls) == 1 and f"--project={PROJECT}" in calls[0], (rc, out, err))
    trust = f"error: register: the live account list of {PROJECT} does not hold {ADMIN}: the read cannot be trusted"
    rc, out, err, calls = run_cli([{"rc": 0, "out": json.dumps([acct("bare")])}], *args)
    check("list-accounts: a list without must-hold: stderr text, exit 1, empty stdout", rc == 1 and trust in err and out == "", (rc, out, err))
    rc, out, err, calls = run_cli([{"rc": 1, "err": "ERROR: denied\n"}], *args)
    check("list-accounts: a refused call: its text, exit 1, one call",
          rc == 1 and "gcloud iam service-accounts list failed: ERROR: denied" in err and len(calls) == 1 and out == "", (rc, err))
    rc, out, err, calls = run_cli([OK], "list-accounts", "--project", PROJECT)
    check("list-accounts: no --must-hold is a wrong command line, exit 2, nothing run", rc == 2 and calls == [], (rc, calls))
    rc, out, err, calls = run_cli([OK], "list-accounts", "--must-hold", ADMIN)
    check("list-accounts: no --project is a wrong command line, exit 2", rc == 2 and calls == [], (rc, calls))


DENIED = {"rc": 1, "err": ("ERROR: (gcloud.iam.service-accounts.describe) PERMISSION_DENIED: Permission "
                            "'iam.serviceAccounts.get' denied on resource (or it may not exist). This command is "
                            "authenticated as repo-admin\n")}
NF_DESCRIBE = {"rc": 1, "err": "ERROR: (gcloud.iam.service-accounts.describe) NOT_FOUND: Unknown service account\n"}
LIST_FAILED = {"rc": 1, "err": "ERROR: (gcloud.iam.service-accounts.list) PERMISSION_DENIED: no list for you\n"}


def accounts_json(*names):
    return json.dumps([{"email": f"{n}@{PROJECT}.iam.gserviceaccount.com"} for n in names])


def read_account_cases():
    """docs/repos-register.md 12.5a: a denied read of ONE account is settled by the account list."""
    ra = ["read-account", "--project", PROJECT, "--email", RUN_EMAIL, "--", "cmd", "iam", "service-accounts", "describe", RUN_EMAIL]
    LIST_OTHER = {"rc": 0, "out": accounts_json("repo-admin", "other")}
    LIST_HOLDS = {"rc": 0, "out": accounts_json("repo-admin", "payments-api-run")}
    LIST_EMPTY = {"rc": 0, "out": "[]"}
    # a good answer, a NOT_FOUND
    rc, out, err, calls = run_cli([OK], *ra)
    check("read-account: a good answer is used, exit 0, one call", rc == 0 and out == OK["out"] and len(calls) == 1, (rc, out, calls))
    rc, out, err, calls = run_cli([NF_DESCRIBE], *ra)
    check("read-account: NOT_FOUND is missing: exit 4, no list read", rc == 4 and out == "" and len(calls) == 1 and "NOT_FOUND" in err, (rc, err, calls))
    # PERMISSION_DENIED + list holds it: a real fault, the original error
    rc, out, err, calls = run_cli([DENIED, LIST_HOLDS], *ra)
    check("read-account: denied and the list holds the account: exit 1, the original error",
          rc == 1 and DENIED["err"].strip() in err and len(calls) == 2 and calls[1][:3] == ["iam", "service-accounts", "list"], (rc, err, calls))
    # PERMISSION_DENIED + non-empty list without it: missing
    rc, out, err, calls = run_cli([DENIED, LIST_OTHER], *ra)
    check("read-account: denied and a non-empty list without it: missing, exit 4, two calls",
          rc == 4 and "NOT_FOUND" in err and RUN_EMAIL in err and len(calls) == 2, (rc, err, calls))
    check("read-account: the list is asked for the project of the account", len(calls) > 1 and f"--project={PROJECT}" in calls[1], calls)
    # empty list: ask again
    rc, out, err, calls = run_cli([DENIED, LIST_EMPTY, DENIED, NF_DESCRIBE], *ra)
    check("read-account: denied, empty list, then NOT_FOUND: missing", rc == 4 and len(calls) == 4, (rc, err, calls))
    rc, out, err, calls = run_cli([DENIED, LIST_EMPTY, DENIED, OK], *ra)
    check("read-account: denied, empty list, then a good answer: the answer is used",
          rc == 0 and out == OK["out"] and len(calls) == 4, (rc, out, calls))
    rc, out, err, calls = run_cli([DENIED, LIST_EMPTY, DENIED], *ra)
    reads = [c for c in calls if c[:3] != ["iam", "service-accounts", "list"]]
    check("read-account: denied every time: 10 reads in all (the first counts) and one list read, exit 1, the original error",
          rc == 1 and len(reads) == 10 and len(calls) == 11 and DENIED["err"].strip() in err, (rc, len(reads), len(calls), err))
    rc, out, err, calls = run_cli([DENIED, LIST_EMPTY, DENIED, DENIED, DENIED, DENIED, DENIED, DENIED, DENIED, DENIED, NF_DESCRIBE], *ra)
    check("read-account: the tenth read can still say NOT_FOUND; there is no eleventh", rc == 4 and len(calls) == 11, (rc, len(calls)))
    # the list cannot be read
    rc, out, err, calls = run_cli([DENIED, LIST_FAILED], *ra)
    check("read-account: denied and the list cannot be read: exit 1, both errors shown",
          rc == 1 and "PERMISSION_DENIED: Permission 'iam.serviceAccounts.get'" in err and "no list for you" in err and len(calls) == 2, (rc, err, calls))
    rc, out, err, calls = run_cli([DENIED, {"rc": 0, "out": "not json"}], *ra)
    check("read-account: denied and the list is not JSON: exit 1, both errors, no traceback",
          rc == 1 and "Traceback" not in err and "get' denied" in err and "not a JSON list" in err, (rc, err))
    rc, out, err, calls = run_cli([DENIED, {"rc": 0, "out": '{"a": 1}'}], *ra)
    check("read-account: denied and the list is an object, not a list: a failed list read", rc == 1 and "not a JSON list" in err, (rc, err))
    # rules 3 and 4: nothing else is "missing"
    maybe = {"rc": 1, "err": "ERROR: something odd (or it may not exist)\n"}
    rc, out, err, calls = run_cli([maybe, LIST_OTHER], *ra)
    check("read-account: 'may not exist' without PERMISSION_DENIED is a hard stop, no list read",
          rc == 1 and len(calls) == 1 and "may not exist" in err, (rc, err, calls))
    rc, out, err, calls = run_cli([{"rc": 1, "err": "ERROR: UNAVAILABLE: try later\n"}, LIST_OTHER], *ra)
    check("read-account: any other error is a hard stop with its text, no list read", rc == 1 and len(calls) == 1 and "UNAVAILABLE" in err, (rc, err, calls))
    rc, out, err, calls = run_cli([{"rc": 1, "err": "ERROR: NOT_FOUND: Unknown service account\nERROR: PERMISSION_DENIED x\n"}], *ra)
    check("read-account: NOT_FOUND wins when both words are in the text", rc == 4, (rc, err))
    # the command line
    rc, out, err, calls = run_cli([OK], "read-account", "--project", PROJECT, "--email", RUN_EMAIL)
    check("read-account: no command is a wrong command line, exit 2, nothing run", rc == 2 and calls == [], (rc, calls))
    # several accounts, mixed answers, both orders: each decided on its own
    emails = [f"{n}@{PROJECT}.iam.gserviceaccount.com" for n in ("a-run", "b-run", "c-run", "d-run", "e-run")]
    scenario = [NF_DESCRIBE,                                 # a: NOT_FOUND
                DENIED, LIST_OTHER,                          # b: denied, the list lacks it
                DENIED, LIST_EMPTY, DENIED, NF_DESCRIBE,     # c: denied, empty list, then NOT_FOUND
                OK,                                          # d: a live one
                DENIED, LIST_OTHER]                          # e: denied, the list lacks it
    rc, out, err, calls = run_fn(scenario, "read", names=emails)
    check("read-account: five accounts, mixed answers, each decided alone", rc == 0 and json.loads(out) == ["missing"] * 3 + ["ok", "missing"], (rc, out, err))
    scenario = [DENIED, LIST_OTHER, NF_DESCRIBE, DENIED, LIST_HOLDS]
    rc, out, err, calls = run_fn(scenario, "read", names=emails[:2] + [RUN_EMAIL])
    check("read-account: denied-first then NOT_FOUND, then a real fault", rc == 0 and json.loads(out) == ["missing", "missing", "error"], (rc, out, err))


def main():
    if not WAIT.is_file():
        check("scripts/repos_wait.py exists", False, f"{WAIT} is missing")
    else:
        cases()
        more_cases()
        read_account_cases()
    print(f"repos_wait: {RAN} checks, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
