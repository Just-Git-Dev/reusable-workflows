#!/usr/bin/env python3
"""actions/preconditions (docs/preconditions.md, docs/workflow-contract.md section 3): the run-time helper.

`check.sh` runs under `bash -eo pipefail` with stub `curl`, `gcloud` and `sleep` first on PATH. The curl
stub logs every call (URL and body) and answers from a per-test table; the sleep stub logs its
arguments and returns at once (the fake clock). Outputs are read THROUGH `action.yml`, never straight
from the GITHUB_OUTPUT file: each declared output's `value:` is followed to the inner step that ran
`check.sh`, and the value that step wrote is taken.

Usage:  python3 tests/run_preconditions_tests.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ACT = ROOT / "actions" / "preconditions"
FIX = ROOT / "tests" / "fixtures" / "preconditions"
CASES = 0
FAILURES = []

STUB = r'''#!__PY__
import json, os, sys
tool = os.path.basename(sys.argv[0])
args = sys.argv[1:]
rec = {"tool": tool, "args": args}
body = ""
if tool == "curl":
    for i, a in enumerate(args):
        if a == "-d" and i + 1 < len(args):
            body = args[i + 1]
    rec["url"] = args[-1]
    rec["body"] = body
with open(os.environ["STUB_LOG"], "a") as f:
    f.write(json.dumps(rec) + "\n")
if tool == "sleep":
    sys.exit(0)
if tool == "gcloud":
    if os.environ.get("STUB_NO_TOKEN"):
        sys.exit(1)
    sys.stdout.write("tok-a\n")
    sys.exit(0)
ncall = sum(1 for ln in open(os.environ["STUB_LOG"]) if '"tool": "curl"' in ln)
for e in json.load(open(os.environ["STUB_TABLE"])):
    if e.get("call", ncall) != ncall:
        continue
    if e.get("m", "") in rec["url"] + " " + body:
        sys.stdout.write(e.get("out", ""))
        if "-w" in args:
            sys.stdout.write("\n%s" % e.get("http", 200))
        sys.stderr.write(e.get("err", ""))
        sys.exit(e.get("rc", 0))
asked = json.loads(body)["permissions"]
sys.stdout.write(json.dumps({"permissions": asked}))
if "-w" in args:
    sys.stdout.write("\n200")
'''

PERM = "secretmanager.versions.access"
ANSWERS = {
    "granted": None,
    "missing": {"out": '{"permissions": []}', "http": 200},
    "bad-403": {"out": '{"error": {"message": "permission ' + PERM + ' denied"}}', "http": 403},
    "bad-503": {"out": "unavailable", "http": 503},
    "bad-nonjson": {"out": "not json at all", "http": 200},
    "no-transport": {"out": "", "rc": 6, "err": "curl: (6) Could not resolve host"},
}
SUMMARY = re.compile(r"preconditions: examined (\d+) entries \((\d+) checked, (\d+) trial, (\d+) declared only, "
                     r"(\d+) skipped by when\), (\d+) left to a mode: one step, (\d+) missing, (\d+) cannot-verify, "
                     r"mode=(\w+)")
INPUTS_SUMMARY = re.compile(r"preconditions: examined (\d+) inputs with rules \((\d+) violated\), mode=(\w+)")
BASE_INPUTS = {"project": "proj-a", "service_account": "sa-a", "gcp_project": "proj-a", "dry_run": True,
               "policy": "enforce", "label": "x", "tag": "v1", "mode": "a"}
URL = "https://example.invalid/v1/projects/{p}/secrets/{n}:testIamPermissions"


def check(name, ok, detail=""):
    global CASES
    CASES += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        print(f"       {str(detail)[-600:]}")
        FAILURES.append(name)


def action_outputs():
    """{declared output name: (inner step id, inner output name)} read from action.yml."""
    doc = yaml.safe_load((ACT / "action.yml").read_text())
    got = {}
    for name, spec in (doc.get("outputs") or {}).items():
        m = re.fullmatch(r"\$\{\{\s*steps\.([\w-]+)\.outputs\.([\w-]+)\s*\}\}", str(spec.get("value", "")))
        got[name] = m.groups() if m else None
    return doc, got


class R:
    pass


def run(workflow, mode, identity="sa", eid="", check_="", reason="", inputs=None, answers=None, contracts=None,
        no_token=False, bash_env=None):
    """Run check.sh with exactly the PC_* names. `answers` is a list of table entries (first match wins)."""
    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d:
        d = Path(d)
        bindir = d / "bin"
        bindir.mkdir()
        for tool in ("curl", "gcloud", "sleep"):
            p = bindir / tool
            p.write_text(STUB.replace("__PY__", sys.executable))
            p.chmod(0o755)
        (d / "table.json").write_text(json.dumps(answers or []))
        (d / "log").write_text("")
        out_file = d / "out"
        out_file.write_text("")
        env = {"PATH": f"{bindir}:{os.environ['PATH']}", "STUB_LOG": str(d / "log"), "STUB_TABLE": str(d / "table.json"),
               "GITHUB_OUTPUT": str(out_file), "HOME": str(d), "TMPDIR": str(d),
               "PC_WORKFLOW": workflow, "PC_MODE": mode, "PC_IDENTITY": identity, "PC_ID": eid, "PC_CHECK": check_,
               "PC_REASON": reason, "PC_INPUTS": json.dumps(dict(BASE_INPUTS, **(inputs or {}))),
               "PC_CONTRACTS_PATH": str(contracts or FIX / "contracts.json")}
        if no_token:
            env["STUB_NO_TOKEN"] = "1"
        env.update(bash_env or {})
        p = subprocess.run(["bash", "-eo", "pipefail", str(ACT / "check.sh")], env=env, capture_output=True,
                           text=True, timeout=60)
        r = R()
        r.rc, r.out = p.returncode, p.stdout + p.stderr
        log = [json.loads(ln) for ln in (d / "log").read_text().splitlines() if ln.strip()]
        r.calls = [x for x in log if x["tool"] == "curl"]
        r.sleeps = [x["args"] for x in log if x["tool"] == "sleep"]
        r.written = {}
        for ln in out_file.read_text().splitlines():
            k, _, v = ln.partition("=")
            if k:
                r.written[k] = v
        r.outs = through_action(r.written)
        m = SUMMARY.search(r.out)
        r.sum = dict(zip("N C T D S W M V".split(), map(int, m.groups()[:8]))) | {"mode": m.group(9)} if m else None
        mi = INPUTS_SUMMARY.search(r.out)
        r.isum = {"N": int(mi.group(1)), "K": int(mi.group(2)), "mode": mi.group(3)} if mi else None
        return r


def through_action(written):
    """What a workflow step would read: each declared output, via its `value:`, from what the inner step wrote."""
    _doc, decl = action_outputs()
    return {n: (written.get(v[1]) if v else None) for n, v in decl.items()}


def entries(r):
    try:
        return json.loads(r.outs.get("results") or "")["entries"]
    except (ValueError, KeyError, TypeError):
        return None


def url(n="NAME", p="proj-a"):
    return URL.format(p=p, n=n)


def table_for(name):
    a = ANSWERS[name]
    return [dict(a, m="")] if a else []


def lint_text(text):
    """Section 10's fixture lint: a 12-digit number or a service-account email other than the placeholders."""
    bad = []
    if re.search(r"(?<!\d)\d{12}(?!\d)", text):
        bad.append("12-digit number")
    for m in re.finditer(r"[\w.-]+@[\w.-]+\.iam\.gserviceaccount\.com", text):
        if m.group(0) != "sa-a@proj-a.iam.gserviceaccount.com":
            bad.append("service-account email")
    return bad


def main():
    # ---- action.yml: the three outputs, followed to the inner step ----
    doc, decl = action_outputs()
    check("action.yml declares exactly the outputs result, http and results",
          sorted(decl) == ["http", "result", "results"], sorted(decl))
    inner = {s.get("id"): s for s in doc["runs"]["steps"]}
    check("every output's value: names a step that exists and runs check.sh",
          all(v and v[0] in inner and "check.sh" in inner[v[0]].get("run", "") and v[1] == n for n, v in decl.items()), decl)
    r = run("default-warn", "requires", answers=[])
    check("check.sh writes only names that action.yml maps to an output (positive control: it wrote something)",
          bool(r.written) and set(r.written) <= {v[1] for v in decl.values() if v}, (r.written, r.out))
    check("the results output is one line of JSON holding every entry id",
          entries(r) is not None and list(entries(r)) == ["x-read"], (r.outs, r.out))

    # ---- the section 3 table ----
    def cell(wf, answer, setting, reason="", **kw):
        return run(wf, "requires", answers=table_for(answer), check_=setting, reason=reason, **kw)

    for answer in ("granted", "missing", "bad-403", "bad-503", "bad-nonjson", "no-transport"):
        for setting in ("warn", "strict"):
            r = cell("m-plain-fail", answer, setting)
            if answer == "granted":
                check(f"plain, fail: granted under {setting}: exit 0, C=1 M=0 V=0",
                      r.rc == 0 and r.sum and (r.sum["C"], r.sum["M"], r.sum["V"]) == (1, 0, 0), (r.rc, r.out))
            elif answer == "missing":
                want = "::warning::precondition x-read: " + PERM + " is not granted on projects/proj-a/secrets/NAME"
                if setting == "warn":
                    check("plain, fail: missing under warn: warning, exit 0, M=1",
                          r.rc == 0 and want in r.out and r.sum and r.sum["M"] == 1, (r.rc, r.out))
                else:
                    check("plain, fail: missing under strict: stop before any write, M=1",
                          r.rc == 1 and "::error::precondition x-read: " + PERM + " is not granted on projects/proj-a/secrets/NAME; nothing was changed" in r.out
                          and r.sum and r.sum["M"] == 1, (r.rc, r.out))
            else:
                want = f"::warning::precondition x-read: CANNOT-VERIFY {PERM} on projects/proj-a/secrets/NAME ({answer.split('-', 1)[0] + '-answer' if answer.startswith('bad') else answer}, http="
                check(f"plain, fail: {answer} under {setting}: CANNOT-VERIFY warning, exit 0, V=1",
                      r.rc == 0 and want in r.out and r.sum and (r.sum["V"], r.sum["M"]) == (1, 0), (r.rc, want, r.out))
    for answer in ("missing", "bad-403", "bad-503", "bad-nonjson", "no-transport"):
        for setting, reason in (("warn", "why"), ("strict", "")):
            r = cell("m-guard-fail", answer, setting, reason)
            check(f"guard, fail: {answer} under {setting}: stop, nothing was changed",
                  r.rc == 1 and "::error::precondition x-read:" in r.out and "nothing was changed" in r.out, (r.rc, r.out))
        r = cell("m-guard-degrade", answer, "strict")
        if answer == "no-transport":
            check("guard, degrade: no-transport: stop", r.rc == 1 and "nothing was changed" in r.out, (r.rc, r.out))
        else:
            check(f"guard, degrade: {answer}: degrade with a warning, exit 0",
                  r.rc == 0 and "::warning::precondition x-read: " in r.out and "degraded" in r.out, (r.rc, r.out))
        r = cell("m-plain-degrade", answer, "strict")
        check(f"non-guard degrade: {answer}: degrade with a warning, exit 0"
              + (", CANNOT-VERIFY, treated as missing" if answer == "no-transport" else ""),
              r.rc == 0 and "::warning::precondition x-read: " in r.out and "degraded" in r.out
              and (answer != "no-transport" or ("CANNOT-VERIFY" in r.out and "treated as missing" in r.out)), (r.rc, r.out))
    for wf in ("m-report", "m-report-guard"):
        for answer in ANSWERS:
            for setting in ("warn", "strict"):
                r = run(wf, "one", eid="x-read", answers=table_for(answer), check_=setting, reason="why")
                want = {"granted": "granted", "missing": "missing", "bad-403": "bad-answer", "bad-503": "bad-answer",
                        "bad-nonjson": "bad-answer", "no-transport": "no-transport"}[answer]
                check(f"report ({wf}): {answer} under {setting}: exit 0, result {want}, one notice, no warning",
                      r.rc == 0 and r.outs.get("result") == want and f"::notice::precondition x-read: result={want} http=" in r.out
                      and "::warning::" not in r.out and "::error::" not in r.out, (r.rc, r.outs, r.out))
    r = run("m-recovery", "requires", answers=table_for("missing"), check_="strict")
    check("a recovery workflow under strict with a missing permission: warning, exit 0, M=1, mode=recovery, one probe",
          r.rc == 0 and "::warning::" in r.out and r.sum and r.sum["M"] == 1 and r.sum["mode"] == "recovery" and len(r.calls) == 1,
          (r.rc, r.out, len(r.calls)))
    r = run("m-recovery", "requires", answers=table_for("bad-503"), check_="strict")
    check("a recovery workflow under strict with a bad answer: CANNOT-VERIFY, exit 0, V=1",
          r.rc == 0 and "CANNOT-VERIFY" in r.out and r.sum and r.sum["V"] == 1, (r.rc, r.out))

    # ---- one-off rows ----
    r = run("m-plain-fail", "one", eid="x-read", answers=[{"m": "", "out": '{"permissions": []}', "http": 403}], check_="warn")
    check("a 403 whose body names the permission is bad-answer, never granted",
          r.outs.get("result") == "bad-answer" and r.outs.get("http") == "403", (r.outs, r.out))
    r = run("m-plain-fail", "one", eid="x-read", answers=[{"m": "", "out": '{"error": {"message": "' + PERM + ' not found"}}', "http": 404}], check_="warn")
    check("HTTP 404: 'the resource does not exist', and the result is bad-answer",
          "::warning::precondition x-read: the resource does not exist (http=404): projects/proj-a/secrets/NAME" in r.out
          and r.outs.get("result") == "bad-answer", (r.outs, r.out))
    r = run("m-trial", "requires", answers=table_for("missing"), check_="strict")
    check("trial type: the exact notice line, no warning, no stop, T=1",
          r.rc == 0 and "::notice::precondition-trial: id=x-read type=trial-t http=200 asked=1 granted=-" in r.out
          and "::warning::" not in r.out and r.sum and (r.sum["T"], r.sum["C"], r.sum["M"]) == (1, 0, 0), (r.rc, r.out))
    r = run("m-trial", "requires", answers=table_for("granted"), check_="warn")
    check("trial type, granted: the notice names the permission",
          f"::notice::precondition-trial: id=x-read type=trial-t http=200 asked=1 granted={PERM}" in r.out, r.out)

    # ---- one-mode outputs ----
    r = run("m-plain-fail", "one", eid="x-read", answers=table_for("granted"), check_="warn")
    check("mode one sets result and http, and results too",
          r.outs.get("result") == "granted" and r.outs.get("http") == "200" and (entries(r) or {}).get("x-read", {}).get("result") == "granted", (r.outs, r.out))
    r = run("m-plain-fail", "requires", answers=table_for("granted"), check_="warn")
    check("mode requires leaves result and http empty and sets results",
          r.outs.get("result") == "" and r.outs.get("http") == "" and entries(r) is not None, (r.outs, r.out))

    # ---- when ----
    r = run("m-when", "requires", inputs={"dry_run": True}, answers=table_for("granted"), check_="warn")
    check("when false: skipped, S=1 while the other entry is checked (C=1), one probe",
          r.rc == 0 and r.sum and (r.sum["S"], r.sum["C"]) == (1, 1) and len(r.calls) == 1
          and (entries(r) or {}).get("w-skip", {}).get("status") == "skipped", (r.rc, r.sum, r.out))
    r = run("m-when", "requires", inputs={"dry_run": False}, answers=table_for("granted"), check_="warn")
    check("when true: both checked, C=2", r.sum and (r.sum["S"], r.sum["C"]) == (0, 2), (r.sum, r.out))
    r = run("m-when", "one", eid="w-skip", inputs={"dry_run": True}, check_="warn")
    check("mode one on an entry whose when is false: result skipped, http empty, no probe",
          r.rc == 0 and r.outs.get("result") == "skipped" and r.outs.get("http") == "" and not r.calls, (r.rc, r.outs, r.out))
    r = run("m-when", "requires", inputs={"dry_run": "false"}, check_="warn")
    check("when with a string where the literal is boolean: error naming the input and both types, 0 probes",
          r.rc != 0 and "input 'dry_run' is string where the when literal is boolean" in r.out and not r.calls, (r.rc, r.out))
    r = run("m-when", "requires", inputs={"dry_run": None}, check_="warn")
    check("when with an input the caller does not hold: error naming the input, 0 probes",
          r.rc != 0 and "has a when on input 'dry_run', which the caller's inputs do not hold" in r.out and not r.calls, (r.rc, r.out))
    r = run("m-when-list", "requires", inputs={"mode": "b"}, answers=table_for("granted"), check_="warn")
    check("when with a list: any one element matches", r.sum and (r.sum["S"], r.sum["C"]) == (0, 2), (r.sum, r.out))
    r = run("m-when-list", "requires", inputs={"mode": "z"}, answers=table_for("granted"), check_="warn")
    check("when with a list: no element matches, skipped", r.sum and (r.sum["S"], r.sum["C"]) == (1, 1), (r.sum, r.out))

    # ---- identities, selection, template ----
    r = run("m-two-ids", "requires", identity="a", answers=table_for("granted"), check_="warn")
    r2 = run("m-two-ids", "requires", identity="b", answers=table_for("granted"), check_="warn")
    check("two identities: each call's C equals its own entry count",
          r.sum and r2.sum and (r.sum["C"], r2.sum["C"]) == (2, 1) and len(r.calls) == 2 and len(r2.calls) == 1, (r.sum, r2.sum))
    r = run("m-report", "requires", answers=table_for("granted"), check_="warn")
    check("a report entry is not picked up by mode requires and counts in W; the plain one is checked",
          r.sum and (r.sum["C"], r.sum["W"]) == (1, 1) and len(r.calls) == 1, (r.sum, r.out))
    r = run("m-plain-fail", "requires", inputs={"project": "proj-x"}, answers=table_for("granted"), check_="warn")
    check("the URL is filled from the inputs JSON", r.calls and r.calls[0]["url"] == url(p="proj-x"), r.calls)
    check("the probe is a POST naming the permission, with the token as a bearer header",
          r.calls and json.loads(r.calls[0]["body"]) == {"permissions": [PERM]} and "Authorization: Bearer tok-a" in r.calls[0]["args"], r.calls)
    r = run("m-plain-fail", "requires", no_token=True, check_="warn")
    check("no access token: error, 0 probes",
          r.rc != 0 and "::error::preconditions: gcloud holds no access token" in r.out and not r.calls, (r.rc, r.out))

    # ---- retry under strict ----
    # only a granted re-ask may replace a proven missing: a later flake never turns a stop into a warning
    for later in ("no-transport", "bad-503"):
        tbl = [dict(ANSWERS["missing"], m="", call=1), dict(ANSWERS[later], m="")]
        r = run("m-plain-fail", "requires", answers=tbl, check_="strict")
        res = (entries(r) or {}).get("x-read", {}).get("result")
        check(f"strict re-ask: missing then {later} stays missing and stops (exit 1, result missing)",
              r.rc == 1 and res == "missing", (r.rc, res, r.out))
    tbl = [dict(ANSWERS["missing"], m="", call=1)]
    r = run("m-plain-fail", "requires", answers=tbl, check_="strict")
    check("strict re-ask: missing then granted passes after 2 probes",
          r.rc == 0 and len(r.calls) == 2, (r.rc, len(r.calls), r.out))
    # action.yml execs check.sh by path, so the committed mode must be executable
    modes = subprocess.run(["git", "ls-files", "-s", "actions/preconditions"], cwd=ROOT, capture_output=True, text=True).stdout
    check("actions/preconditions/check.sh is committed 100755 (action.yml execs it by path)",
          any(ln.startswith("100755") and ln.endswith("/check.sh") for ln in modes.splitlines()), modes)
    r = cell("m-plain-fail", "missing", "strict")
    check("strict retry: exactly 4 probe calls and three sleep 20, then the stop",
          r.rc == 1 and len(r.calls) == 4 and r.sleeps == [["20"]] * 3, (r.rc, len(r.calls), r.sleeps))
    r = cell("m-plain-fail", "granted", "strict")
    check("strict, granted: 1 probe, no sleep", r.rc == 0 and len(r.calls) == 1 and not r.sleeps, (r.rc, r.calls, r.sleeps))
    r = cell("m-plain-fail", "bad-503", "strict")
    check("strict: a bad answer is not re-asked", r.rc == 0 and len(r.calls) == 1 and not r.sleeps, (r.rc, r.calls, r.sleeps))
    r = cell("m-plain-fail", "missing", "warn")
    check("warn: a missing answer is not re-asked", len(r.calls) == 1 and not r.sleeps, (r.calls, r.sleeps))

    # ---- errors ----
    r = run("no-such-workflow", "requires", check_="warn")
    check("unknown workflow is an error naming it",
          r.rc != 0 and "::error::preconditions: unknown workflow 'no-such-workflow' (not in contracts.json)" in r.out, (r.rc, r.out))
    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d:
        bad = Path(d) / "c.json"
        bad.write_text(json.dumps({"schema": 2, "probe_types": {}, "workflows": {"default-warn": {}}, "actions": {}}))
        r = run("default-warn", "requires", contracts=bad, check_="warn")
        check("a schema the helper does not know is an error",
              r.rc != 0 and "::error::preconditions: contracts.json schema '2' is not supported (this helper reads schema 1)" in r.out and not r.calls, (r.rc, r.out))
    r = run("default-warn", "bogus", check_="warn")
    check("an unknown mode is an error", r.rc != 0 and "::error::preconditions: unknown mode 'bogus' (inputs, requires or one)" in r.out, (r.rc, r.out))
    r = run("default-warn", "requires", identity="", check_="warn")
    check("mode requires with no identity is an error",
          r.rc != 0 and "::error::preconditions: PC_IDENTITY is required in mode requires" in r.out and not r.calls, (r.rc, r.out))
    r = run("m-no-rules", "inputs", identity="", check_="warn")
    check("mode inputs on a workflow with no input rules is the zero-entries error",
          r.rc != 0 and "::error::preconditions: the step selects zero entries to check (workflow 'm-no-rules', mode inputs, identity '')" in r.out,
          (r.rc, r.out))

    # ---- input rules ----
    r = run("m-inputs", "inputs", inputs={"service_account": "sa-a", "policy": "bogus"}, check_="warn")
    check("mode inputs: two inputs with rules, examined 2, keyed by input name, one violated; warn continues",
          r.rc == 0 and r.isum == {"N": 2, "K": 1, "mode": "warn"} and (entries(r) or {}).get("policy", {}).get("result") == "violated"
          and (entries(r) or {}).get("service_account", {}).get("result") == "ok" and sorted(entries(r) or {}) == ["policy", "service_account"]
          and "::warning::input policy: 'bogus' is not one of enforce, preserve, unlock" in r.out
          and "preconditions: examined 2 inputs with rules (1 violated), mode=warn" in r.out, (r.rc, r.out, r.outs))
    r = run("m-inputs", "inputs", inputs={"service_account": "sa-a", "policy": "bogus"}, check_="strict")
    check("mode inputs: a violated one_of under strict is a stop",
          r.rc == 1 and "::error::input policy: 'bogus' is not one of enforce, preserve, unlock" in r.out, (r.rc, r.out))
    r = run("m-inputs", "inputs", inputs={"service_account": "", "policy": "enforce"}, check_="warn")
    check("mode inputs: non_empty on an identity input is a stop under warn",
          r.rc == 1 and "::error::input service_account: must not be empty" in r.out, (r.rc, r.out))
    r = run("m-inputs-other", "inputs", inputs={"label": "", "tag": "v1"}, check_="warn")
    check("mode inputs: non_empty on another input is a warning under warn, and the pattern holds for v1",
          r.rc == 0 and "::warning::input label: must not be empty" in r.out and r.isum == {"N": 3, "K": 1, "mode": "warn"}, (r.rc, r.out))
    r = run("m-inputs-other", "inputs", inputs={"label": "", "tag": "v1"}, check_="strict")
    check("mode inputs: non_empty on another input is a stop under strict", r.rc == 1 and "::error::input label: must not be empty" in r.out, (r.rc, r.out))
    r = run("m-inputs-other", "inputs", inputs={"label": "x", "tag": "x1"}, check_="warn")
    check("mode inputs: a pattern is matched against the whole value",
          r.rc == 0 and "::warning::input tag: 'x1' does not match v[0-9]+" in r.out, (r.rc, r.out))

    # ---- C7.1: own entries only (P1-P7) ----
    r = run("caller", "requires", identity="sa", answers=[], check_="warn")
    check("P1 caller: mode requires checks only the caller's own entry (C=1), no probe for the callee's permission",
          r.rc == 0 and "examined 1 entries (1 checked" in r.out and list(entries(r) or {}) == ["own-read"]
          and len(r.calls) == 1 and "secretmanager.versions.list" in r.calls[0]["body"] and PERM not in r.calls[0]["body"], (r.rc, r.out, r.calls))
    r = run("callee", "requires", identity="service_account", answers=[], check_="warn", inputs={"gcp_project": "proj-q"})
    check("P2 callee: mode requires under the callee's stem checks the callee's entry, URL filled from the callee's input names",
          r.rc == 0 and r.sum and r.sum["C"] == 1 and list(entries(r) or {}) == ["bundle-read"]
          and r.calls and "proj-q" in r.calls[0]["url"] and "BUNDLE" in r.calls[0]["url"], (r.rc, r.out, r.calls))
    r = run("chain", "requires", identity="sa", check_="warn")
    ok = run("caller", "requires", identity="sa", check_="warn")
    check("P3 caller with requires []: the zero-entries error naming it, 0 probes; the same call on caller exits 0 with C=1",
          r.rc != 0 and "::error::preconditions: the step selects zero entries to check (workflow 'chain', mode requires, identity 'sa')" in r.out
          and not r.calls and ok.rc == 0 and ok.sum and ok.sum["C"] == 1, (r.rc, r.out, ok.out))
    r = run("caller", "one", eid="bundle-read", check_="warn")
    ok = run("caller", "one", eid="own-read", check_="warn")
    check("P4 caller: mode one naming a callee's id is the unknown-id error, 0 probes; own-read is granted",
          r.rc != 0 and "::error::preconditions: workflow 'caller' has no entry with id 'bundle-read'" in r.out and not r.calls
          and ok.rc == 0 and ok.outs.get("result") == "granted", (r.rc, r.out, ok.outs))
    dup = FIX / "contracts-duplicate-id.json"
    res = [run("dup", "requires", identity="sa", contracts=dup, check_="warn"),
           run("dup", "one", eid="x", contracts=dup, check_="warn"),
           run("dup", "one", eid="y", contracts=dup, check_="warn")]
    ok = run("ok", "requires", identity="sa", contracts=dup, check_="warn")
    check("P5 a duplicate id is the helper's error before any probe, in requires, in one with x and in one with y; ok works",
          all(x.rc != 0 and "::error::preconditions: workflow 'dup' lists the id 'x' more than once" in x.out and not x.calls for x in res)
          and ok.rc == 0 and ok.sum and ok.sum["C"] == 1, ([(x.rc, x.out) for x in res], ok.out))
    r = run("mixed-w", "requires", identity="a", answers=[], check_="warn")
    check("P6 mixed-w: W counts only the named identity's when_state and report entries; the log names a's, not b's",
          r.rc == 0 and r.sum and (r.sum["C"], r.sum["W"]) == (1, 1) and "a-state" in r.out and "b-report" not in r.out, (r.rc, r.out))
    r = run("mixed-declared", "requires", identity="a", check_="warn")
    ok = run("mixed-declared", "requires", identity="b", answers=[], check_="warn")
    check("P7 mixed-declared: identity a (declared only) is the zero-entries error, 0 probes; b exits 0 with C=1 and D=1",
          r.rc != 0 and "the step selects zero entries to check (workflow 'mixed-declared', mode requires, identity 'a')" in r.out and not r.calls
          and ok.rc == 0 and ok.sum and (ok.sum["C"], ok.sum["D"]) == (1, 1), (r.rc, r.out, ok.out))

    # ---- C7.2: default_check (P8-P12) ----
    r = run("default-strict", "requires", check_="warn", reason="")
    ok = run("default-strict", "requires", check_="warn", reason="why", answers=[])
    check("P8 default strict, check warn, empty reason: stops before any probe; with a reason exits 0, C=1, mode=warn",
          r.rc != 0 and "::error::preconditions: precondition_check is warn but the default of 'default-strict' is strict: precondition_check_reason must say why" in r.out
          and not r.calls and ok.rc == 0 and ok.sum and ok.sum["C"] == 1 and ok.sum["mode"] == "warn", (r.rc, r.out, ok.out))
    r = run("default-warn", "requires", check_="warn", reason="", answers=[])
    check("P9 default warn, check warn, empty reason: exits 0 and checks", r.rc == 0 and r.sum and r.sum["C"] == 1 and r.sum["mode"] == "warn", (r.rc, r.out))
    rs = run("default-strict", "requires", check_="", answers=table_for("missing"))
    rw = run("default-warn", "requires", check_="", answers=table_for("missing"))
    check("P10 an empty check uses default_check: strict stops with mode=strict, warn warns with M=1 mode=warn",
          rs.rc == 1 and rs.sum and rs.sum["mode"] == "strict" and rw.rc == 0 and rw.out.count("::warning::") == 1
          and rw.sum and (rw.sum["M"], rw.sum["mode"]) == (1, "warn"), (rs.rc, rs.out, rw.rc, rw.out))
    r = run("default-warn", "requires", check_="loud")
    check("P11 a check value other than empty, warn or strict is an error naming it, 0 probes",
          r.rc != 0 and "::error::preconditions: check must be empty, warn or strict (got 'loud')" in r.out and not r.calls, (r.rc, r.out))
    r = run("no-default", "requires", check_="warn", answers=[])
    ok = run("default-warn", "requires", check_="warn", answers=[])
    check("P12 a workflow with no default_check is an error naming it, 0 probes; default-warn exits 0 with C=1",
          r.rc != 0 and "::error::preconditions: workflow 'no-default' has no default_check in contracts.json" in r.out and not r.calls
          and ok.rc == 0 and ok.sum and ok.sum["C"] == 1, (r.rc, r.out, ok.out))

    # ---- summary text ----
    r = run("mixed-declared", "requires", identity="b", answers=[], check_="warn")
    check("the last line is the summary, with every count",
          (r.out.strip().splitlines() or [""])[-1] =="preconditions: examined 2 entries (1 checked, 0 trial, 1 declared only, 0 skipped by when), "
          "0 left to a mode: one step, 0 missing, 0 cannot-verify, mode=warn", r.out)

    # ---- fixture lint (section 10) ----
    folders = [ROOT / "tests" / "fixtures" / "contract", FIX, ROOT / "tests" / "fixtures" / "drift"]
    read = 0
    bad = []
    for folder in folders:
        if not folder.is_dir():
            if folder.name == "drift":
                print(f"  skipped {folder.relative_to(ROOT)} (absent until R3)")
                continue
            bad.append(f"{folder.name}: missing")
            continue
        files = [p for p in folder.rglob("*") if p.is_file()]
        if not files:
            bad.append(f"{folder.name}: no files")
        for p in files:
            read += 1
            bad += [f"{p.name}: {b}" for b in lint_text(p.read_text())]
    check(f"the fixture lint reads the folders, examined {read} files, finds nothing", read > 0 and not bad, bad)
    check("the fixture lint rejects a 12-digit number and a foreign service-account email, and accepts the placeholders",
          lint_text("project 123456789012") == ["12-digit number"]
          and lint_text("real-sa@some-proj.iam.gserviceaccount.com") == ["service-account email"]
          and lint_text("sa-a@proj-a.iam.gserviceaccount.com proj-a 42") == [], "")

    print(f"\n{CASES} cases, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  FAILED: {f}")
    return 1 if FAILURES or CASES == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
