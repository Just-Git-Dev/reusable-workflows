#!/usr/bin/env python3
"""Step-body tests for ensure-firebase-auth.yml (docs/ensure-firebase-auth.md, "Test cases" 1-19).

Each `run:` body is taken from the workflow as shipped and run under `bash -eo pipefail` in a scratch
dir with a stub `gcloud` (prints a fake access token, logs argv) and a stub `curl` (a small fake of the
Google APIs: it reads curl's own `--config -` text from standard input, logs method, URL and argv only,
applies a PATCH to its state, and answers from a per-test state file). Nothing leaves the machine.

Secret handling is checked the way the page states it: every captured byte (both steps' output, the
step summary, the job outputs, every logged command line) is searched for each test number and code.
The one exemption is a `::add-mask::<value>` line: it is how the runner is TOLD to mask a value, so it
carries the value by construction (same exemption as tests/run_ensure_turnstile_tests.py).

Usage:  python3 tests/run_ensure_firebase_auth_tests.py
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

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = "ensure-firebase-auth.yml"
VALIDATE = "Validate inputs and the test-number secret"
ENSURE = "Ensure the sign-in settings"
P = "demo-proj-staging"
SA = f"auth-admin@{P}.iam.gserviceaccount.com"
TOKEN = "ya29.FAKE-ACCESS-TOKEN-0451"
CLIENT_SECRET = "OAUTH-CLIENT-SECRET-zz81"
APP_ID = "1:111222333444:web:aaa111"
PERMS = ["firebase.projects.get", "firebase.clients.get", "firebase.clients.list",
         "firebaseauth.configs.get", "firebaseauth.configs.update"]
NUMS = {"+16505550100": "482916", "+16505550101": "735204"}
FAILURES = []
RAN = 0

STUB_GCLOUD = """#!/bin/bash
printf '%s\\x1f' "gcloud" "$@" >> "$STUB_DIR/argv.log"; echo >> "$STUB_DIR/argv.log"
if [ "$1 $2" = "auth print-access-token" ]; then echo "$FAKE_TOKEN"; fi
exit 0
"""

STUB_CURL = r'''#!/usr/bin/env python3
import json, os, re, sys, urllib.parse
a = sys.argv[1:]
sd = os.environ["STUB_DIR"]
with open(sd + "/argv.log", "a") as f:
    f.write("\x1f".join(["curl"] + a) + "\n")
cfg = sys.stdin.read()
method, out, url = "GET", None, a[-1]
for i, x in enumerate(a):
    if x in ("--request", "-X"):
        method = a[i + 1]
    if x in ("--output", "-o"):
        out = a[i + 1]
def unesc(s):
    r, i = "", 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            r += {"t": "\t", "n": "\n", "r": "\r", "v": "\v"}.get(s[i + 1], s[i + 1]); i += 2
        else:
            r += s[i]; i += 1
    return r
hdrs, body = [], None
for line in cfg.splitlines():
    m = re.match(r'^(\S+)\s*=\s*"(.*)"$', line)
    if not m:
        continue
    if m.group(1) == "header":
        hdrs.append(unesc(m.group(2)))
    if m.group(1) in ("data-binary", "data"):
        body = json.loads(unesc(m.group(2)))
st = json.load(open(sd + "/state.json"))
path, _, query = url.partition("?")
q = urllib.parse.parse_qs(query)
with open(sd + "/calls.log", "a") as f:
    f.write(json.dumps({"method": method, "url": url}) + "\n")
if body is not None:
    with open(sd + "/bodies.log", "a") as f:
        f.write(json.dumps({"method": method, "url": url, "body": body}) + "\n")

def answer(code, doc):
    if out:
        open(out, "w").write("" if doc == "@EMPTY" else json.dumps(doc))
    sys.stdout.write(str(code))
    json.dump(st, open(sd + "/state.json", "w"))
    sys.exit(0)

if "Authorization: Bearer " + os.environ["FAKE_TOKEN"] not in hdrs:
    answer(401, {"error": {"status": "UNAUTHENTICATED"}})
for o in st.get("overrides", []):
    if o["method"] == method and o["contains"] in url:
        when = o.get("after_patch")
        if when is None or when == bool(st.get("patched")):
            if o.get("transport"):
                sys.stderr.write("curl: (28) CURL-ERR-TEXT-55 Operation timed out\n")
                sys.exit(28)
            answer(o["code"], o["body"])
base = "https://firebase.googleapis.com/v1beta1/projects/" + st["project_id"]
idt = "https://identitytoolkit.googleapis.com/v2/projects/" + st["project_id"]
if method == "POST" and path.endswith(":testIamPermissions"):
    answer(200, {"permissions": st["perms"]})
if method == "GET" and path == base:
    answer(200, {"projectId": st["project_id"]})
if method == "GET" and path == base + "/webApps":
    i = int(q["pageToken"][0][1:]) if "pageToken" in q else 0
    pages = st["pages"]
    doc = dict(pages[i])
    if i + 1 < len(pages):
        doc["nextPageToken"] = "p%d" % (i + 1)
    answer(200, doc)
m = re.match(re.escape(base) + r"/webApps/([^/]+)/config$", path)
if method == "GET" and m:
    answer(200, st["app_configs"][m.group(1)])
if method == "GET" and path == idt + "/config":
    answer(200, st["config"])
if method == "GET" and path == idt + "/defaultSupportedIdpConfigs/google.com":
    answer(200, st["google"])
if method == "PATCH" and path == idt + "/config":
    st["patched"] = True
    mode = st.get("patch_mode", "apply")
    if mode != "noop":
        cfgd = st["config"]
        for field in q["updateMask"][0].split(","):
            if field == "authorizedDomains":
                cfgd["authorizedDomains"] = body["authorizedDomains"]
            elif field == "signIn.phoneNumber.testPhoneNumbers":
                cfgd.setdefault("signIn", {}).setdefault("phoneNumber", {})["testPhoneNumbers"] = \
                    body["signIn"]["phoneNumber"]["testPhoneNumbers"]
            elif field == "smsRegionConfig":
                regs = body["smsRegionConfig"]["allowlistOnly"]["allowedRegions"]
                if mode == "sms_empty_obj" and not regs:
                    cfgd["smsRegionConfig"] = {"allowlistOnly": {}}
                elif mode == "sms_allow_by_default":
                    cfgd["smsRegionConfig"] = {"allowByDefault": {"disallowedRegions": []}}
                else:
                    cfgd["smsRegionConfig"] = body["smsRegionConfig"]
    if mode == "wrong_code":
        for n in st["config"]["signIn"]["phoneNumber"]["testPhoneNumbers"]:
            st["config"]["signIn"]["phoneNumber"]["testPhoneNumbers"][n] = "000000"
    answer(200, st["config"])
answer(404, {"error": {"status": "NOT_FOUND", "message": "stub has no route for " + method + " " + url}})
'''


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {str(detail)[:600]}")


DOC = yaml.safe_load((ROOT / ".github" / "workflows" / WORKFLOW).read_text())
JOB = DOC["jobs"]["ensure"]
STEPS = JOB["steps"]


def step(name):
    for s in STEPS:
        if s.get("name") == name:
            return s
    raise SystemExit(f"step '{name}' not found in {WORKFLOW}")


def synced_config(nums=None, domains=("stage-app.example.com",), regions=()):
    nums = NUMS if nums is None else nums
    return {"authorizedDomains": sorted(list(domains) + [f"{P}.firebaseapp.com"]),
            "signIn": {"phoneNumber": {"enabled": True, "testPhoneNumbers": dict(nums)}},
            "smsRegionConfig": {"allowlistOnly": {"allowedRegions": list(regions)}}}


def drifted_config():
    return {"authorizedDomains": ["localhost", f"{P}.firebaseapp.com"],
            "signIn": {"phoneNumber": {"enabled": True, "testPhoneNumbers": {}}}}


def web_app(app_id=APP_ID, name="demo-web", state="ACTIVE"):
    return {"appId": app_id, "displayName": name, "state": state}


def app_cfg(app_id=APP_ID, sender="111222333444", key="AIzaFakeKey-123"):
    return {"projectId": P, "appId": app_id, "apiKey": key, "authDomain": f"{P}.firebaseapp.com",
            "messagingSenderId": sender}


def base_state(**kw):
    st = {"project_id": P, "perms": list(PERMS), "pages": [{"apps": [web_app()]}],
          "app_configs": {APP_ID: app_cfg()}, "config": drifted_config(),
          "google": {"enabled": True, "clientId": "cid", "clientSecret": CLIENT_SECRET}, "overrides": []}
    st.update(kw)
    return st


def base_env(**kw):
    e = {"GCP_PROJECT": P, "SERVICE_ACCOUNT": SA, "AUTHORIZED_DOMAINS": "stage-app.example.com",
         "SMS_ALLOWED_REGIONS": "", "WEB_APP_NAME": "", "REQUIRED_PROVIDERS": "",
         "ALLOW_NO_TEST_NUMBERS": "false", "DRY_RUN": "false", "TEST_PHONE_NUMBERS": json.dumps(NUMS)}
    e.update(kw)
    return e


def run(env=None, state=None, secret_values=None, only_validate=False):
    """Run the validate step, then (when it passes) the ensure step, in one scratch dir.
    Returns a dict: rc, out (validate+ensure stdout and stderr), outputs, summary, calls, bodies, argv, all."""
    env = env if env is not None else base_env()
    state = state if state is not None else base_state()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for d in ("bin", "stub", "work", "rt", "tmpd"):
            (tmp / d).mkdir()
        (tmp / "bin" / "gcloud").write_text(STUB_GCLOUD)
        (tmp / "bin" / "curl").write_text(STUB_CURL)
        for n in ("gcloud", "curl"):
            (tmp / "bin" / n).chmod(0o755)
        (tmp / "stub" / "state.json").write_text(json.dumps(state))
        e = dict(os.environ)
        e.update({"PATH": f"{tmp / 'bin'}:{Path(sys.executable).parent}:{e['PATH']}", "STUB_DIR": str(tmp / "stub"),
                  "FAKE_TOKEN": TOKEN, "RUNNER_TEMP": str(tmp / "rt"), "TMPDIR": str(tmp / "tmpd"),
                  "GITHUB_OUTPUT": str(tmp / "output.txt"), "GITHUB_STEP_SUMMARY": str(tmp / "summary.md")})
        e.update(env)
        out, rc = "", None
        input_file = tmp / "rt" / "firebase-auth-input.json"
        input_mode = None
        for name in (VALIDATE,) if only_validate else (VALIDATE, ENSURE):
            # a step sees only the env it declares: the last step is not given the secret
            ee = dict(e)
            if name == ENSURE and "TEST_PHONE_NUMBERS" not in step(name).get("env", {}):
                ee.pop("TEST_PHONE_NUMBERS", None)
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step(name)["run"]],
                               capture_output=True, text=True, env=ee, cwd=tmp / "work")
            out += p.stdout + p.stderr
            rc = p.returncode
            if name == VALIDATE and input_file.exists():
                input_mode = oct(input_file.stat().st_mode & 0o777)
            if rc != 0:
                break
        cleanup = None
        if only_validate or rc != 0:
            # a step marked always() runs whatever happened before (login failed, run cancelled, step failed)
            for s_ in STEPS:
                if s_.get("if") == "always()" and s_.get("run"):
                    cleanup = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", s_["run"]],
                                             capture_output=True, text=True, env=e, cwd=tmp / "work")
        rd = lambda n: (tmp / n).read_text() if (tmp / n).exists() else ""
        outputs = dict(l.split("=", 1) for l in rd("output.txt").splitlines() if "=" in l)
        calls = [json.loads(l) for l in rd("stub/calls.log").splitlines()]
        bodies = [json.loads(l) for l in rd("stub/bodies.log").splitlines()]
        argv = rd("stub/argv.log")
        files = "".join(f.read_text() for f in (tmp / "work").rglob("*") if f.is_file())
        left = [f for d in ("rt", "tmpd", "work") for f in (tmp / d).rglob("*") if f.is_file()]
        leftover = "".join(f.read_text() for f in left)
        shown = "\n".join(l for l in out.splitlines() if not l.startswith("::add-mask::"))
        allout = "\n".join([shown, rd("summary.md"), rd("output.txt"), argv, files])
        return {"rc": rc, "out": out, "input_mode": input_mode, "left": [str(f.relative_to(tmp)) for f in left],
                "leftover": leftover, "cleanup": cleanup, "dirs_left": [str(f.relative_to(tmp)) for f in (tmp / "tmpd").iterdir()],
                 "shown": shown, "outputs": outputs, "summary": rd("summary.md"),
                "calls": calls, "bodies": bodies, "argv": argv, "all": allout,
                "masks": [l[len("::add-mask::"):] for l in out.splitlines() if l.startswith("::add-mask::")],
                "patches": [c for c in calls if c["method"] == "PATCH"],
                "pbody": next((b["body"] for b in bodies if b["method"] == "PATCH"), None)}


def mask_of(r):
    return set(re.search(r"updateMask=([^&]+)", r["patches"][0]["url"]).group(1).split(","))


def secrets_absent(name, r, nums=None):
    nums = NUMS if nums is None else nums
    for v in list(nums) + list(nums.values()):
        check(f"{name}: '{v[:4]}...' appears nowhere", v not in r["all"], r["all"][:300])


M_DOM, M_PHONE, M_SMS = "authorizedDomains", "signIn.phoneNumber.testPhoneNumbers", "smsRegionConfig"


def test_wiring():
    steps = [s.get("name") for s in STEPS]
    check("order: validate, auth, gcloud, ensure, remove the input file",
          steps == [VALIDATE, "Authenticate to GCP via WIF", "Set up gcloud", ENSURE, "Remove the input file"], steps)
    check("job environment is the exact form of the page",
          JOB.get("environment") == "${{ inputs.environment != '' && inputs.environment || null }}", JOB.get("environment"))
    check("concurrency group, no cancel", DOC["concurrency"] == {"group": "ensure-firebase-auth-${{ inputs.gcp_project }}",
                                                               "cancel-in-progress": False}, DOC.get("concurrency"))
    check("job has id-token write", JOB["permissions"].get("id-token") == "write")
    check("secret test_phone_numbers is optional",
          DOC[True]["workflow_call"]["secrets"]["test_phone_numbers"].get("required") is False)
    ins = DOC[True]["workflow_call"]["inputs"]
    check("dry_run defaults true", ins["dry_run"]["default"] is True)
    check("allow_no_test_numbers defaults false", ins["allow_no_test_numbers"]["default"] is False)
    check("environment defaults empty", ins["environment"]["default"] == "")
    for s in STEPS:
        r = s.get("run")
        if r is not None:
            check(f"no expression inside the run block of '{s['name']}'", "${{" not in r)
            check(f"'{s['name']}' declares shell: bash", s.get("shell") == "bash")
    for n in (VALIDATE, ENSURE):
        env = step(n).get("env", {})
        check(f"'{n}' passes inputs through env",
              env.get("GCP_PROJECT") == "${{ inputs.gcp_project }}", env)
    env = step(VALIDATE).get("env", {})
    check(f"'{VALIDATE}' passes the secret through env", env.get("TEST_PHONE_NUMBERS") == "${{ secrets.test_phone_numbers }}", env)
    # G1: the secret reaches the first step only; gcloud and curl of the last step never inherit it
    check("the last step is not given the secret", "TEST_PHONE_NUMBERS" not in step(ENSURE).get("env", {})
          and "secrets." not in json.dumps(step(ENSURE)), step(ENSURE).get("env"))
    check("the secret is named in exactly one step",
          sum("secrets.test_phone_numbers" in json.dumps(s) for s in STEPS) == 1)
    alw = [s for s in STEPS if s.get("if") == "always()"]
    check("one final always() step removes the input file", len(alw) == 1 and STEPS[-1] is alw[0]
          and "firebase-auth-input.json" in alw[0].get("run", "") and "rm " in alw[0]["run"], alw)
    check("ensure step takes dry_run through env", step(ENSURE).get("env", {}).get("DRY_RUN") == "${{ inputs.dry_run }}")
    outs = JOB["outputs"]
    check("job outputs come from the ensure step",
          all(str(outs.get(k, "")).startswith("${{ steps.ensure.outputs.") for k in
              ("api_key", "auth_domain", "project_id", "app_id", "messaging_sender_id", "changed")), outs)


def test_1_to_4():
    r = run()
    check("1: ok", r["rc"] == 0, r["out"])
    check("1: exactly one PATCH", len(r["patches"]) == 1, r["calls"])
    if r["patches"]:
        check("1: mask names the three", mask_of(r) == {M_DOM, M_PHONE, M_SMS}, r["patches"])
        check("1: read-back GET follows the PATCH",
              r["calls"][-1]["method"] == "GET" and r["calls"][-1]["url"].endswith("/config")
              and r["calls"].index(r["patches"][0]) < len(r["calls"]) - 1, r["calls"])
        b = r["pbody"]
        check("1: body holds only the three settings",
              set(b) == {"authorizedDomains", "signIn", "smsRegionConfig"} and set(b["signIn"]["phoneNumber"]) == {"testPhoneNumbers"}, b)
        check("1: domains = listed + firebaseapp.com, localhost gone",
              sorted(b["authorizedDomains"]) == sorted(["stage-app.example.com", f"{P}.firebaseapp.com"]), b)
    check("1: changed=true", r["outputs"].get("changed") == "true", r["outputs"])
    check("1: read back: 3 settings match", "read back: 3 settings match" in r["out"], r["out"])
    # 2: one setting differs, each of three
    for label, mod, want in (
            ("domains", lambda c: c.__setitem__("authorizedDomains", [f"{P}.firebaseapp.com"]), M_DOM),
            ("phone numbers", lambda c: c["signIn"]["phoneNumber"].__setitem__("testPhoneNumbers", {"+16505550100": "482916"}), M_PHONE),
            ("sms", lambda c: c.__setitem__("smsRegionConfig", {"allowByDefault": {}}), M_SMS)):
        c = synced_config()
        mod(c)
        r = run(state=base_state(config=c))
        check(f"2: {label} differs: one PATCH", len(r["patches"]) == 1 and r["rc"] == 0, (r["calls"], r["out"]))
        if r["patches"]:
            check(f"2: {label} differs: mask is only that one", mask_of(r) == {want}, r["patches"])
    # 3: nothing differs
    r = run(state=base_state(config=synced_config()))
    check("3: in sync: ok", r["rc"] == 0, r["out"])
    check("3: no PATCH", not r["patches"], r["calls"])
    check("3: changed=false", r["outputs"].get("changed") == "false", r["outputs"])
    check("3: counts examined (3 settings)", "3 settings" in r["out"] or "unchanged" in r["out"], r["out"])
    # 3b: order does not matter
    c = synced_config(domains=("b.example.com", "a.example.com"))
    c["authorizedDomains"].reverse()
    r = run(env=base_env(AUTHORIZED_DOMAINS="a.example.com b.example.com"), state=base_state(config=c))
    check("3: lists compare as sets", not r["patches"] and r["rc"] == 0, r["out"])
    # 4: dry run
    r = run(env=base_env(DRY_RUN="true"))
    check("4: dry run ok", r["rc"] == 0, r["out"])
    check("4: no PATCH", not r["patches"], r["calls"])
    check("4: outputs still set", r["outputs"].get("api_key") == "AIzaFakeKey-123"
          and r["outputs"].get("app_id") == APP_ID and r["outputs"].get("changed") == "false"
          and r["outputs"].get("auth_domain") == f"{P}.firebaseapp.com" and r["outputs"].get("project_id") == P
          and r["outputs"].get("messaging_sender_id") == "111222333444", r["outputs"])
    check("4: header says dry run", f"plan for {P} (dry run)" in r["out"] and "web app: demo-web" in r["out"], r["out"])
    secrets_absent("4", r)


def test_5_6_console_rows():
    row_project = (f"::error::{P} has no Firebase project. Open https://console.firebase.google.com → Add project → "
                   f"choose {P} → accept the terms, then re-run.")
    row_auth = (f"::error::Firebase Authentication is not started in {P}. Open "
                f"https://console.firebase.google.com/project/{P}/authentication → Get started, then re-run.")
    row_noapp = (f"::error::{P} has no Firebase web app. Open https://console.firebase.google.com/project/{P}/settings/general"
                 f" → Your apps → Web (</>) → register one, then re-run.")
    cases = [
        ("no Firebase project", base_state(overrides=[{"method": "GET", "contains": f"v1beta1/projects/{P}", "code": 404,
                                                       "body": {"error": {"status": "NOT_FOUND"}}}]),
         {}, row_project, "no-apps-read"),
        ("authentication not started", base_state(overrides=[{"method": "GET", "contains": "v2/projects", "code": 404,
                                                              "body": {"error": {"status": "NOT_FOUND"}}}]),
         {}, row_auth, None),
        ("no web app", base_state(pages=[{}]), {}, row_noapp, None),
        ("only deleted apps", base_state(pages=[{"apps": [web_app(state="DELETED")]}]), {}, row_noapp, None),
        ("several web apps", base_state(pages=[{"apps": [web_app(), web_app("1:2:web:bbb", "demo-admin")]}]), {},
         f"::error::{P} has 2 web apps: demo-web, demo-admin. Set web_app_name to one of them.", None),
        ("no app with that name", base_state(), {"WEB_APP_NAME": "nope"},
         f"::error::0 web apps are named 'nope' in {P}. Found: demo-web.", None),
        ("two apps with that name", base_state(pages=[{"apps": [web_app(), web_app("1:2:web:bbb", "demo-web")]}]),
         {"WEB_APP_NAME": "demo-web"}, f"::error::2 web apps are named 'demo-web' in {P}. Found: demo-web, demo-web.", None),
        ("google provider off", base_state(google={"enabled": False}), {"REQUIRED_PROVIDERS": "google.com,phone"},
         f"::error::sign-in provider google.com is off in {P}. Open https://console.firebase.google.com/project/{P}"
         f"/authentication/providers → Google → Enable, then re-run.", None),
        ("phone provider off", base_state(config={**drifted_config(), "signIn": {"phoneNumber": {"enabled": False}}}),
         {"REQUIRED_PROVIDERS": "phone"},
         f"::error::sign-in provider phone is off in {P}. Open https://console.firebase.google.com/project/{P}"
         f"/authentication/providers → Phone → Enable, then re-run.", None),
    ]
    for label, st, env, msg, _ in cases:
        for dry in ("false", "true"):
            r = run(env=base_env(DRY_RUN=dry, **env), state=st)
            check(f"5: {label} (dry_run={dry}): exit 1", r["rc"] == 1, r["out"])
            check(f"5: {label} (dry_run={dry}): message", msg in r["out"].splitlines(), r["out"])
            check(f"5: {label} (dry_run={dry}): no write", not r["patches"], r["calls"])
    r = run(env=base_env(WEB_APP_NAME="demo-web", DRY_RUN="true"))
    check("5: web_app_name with one match is used", r["rc"] == 0 and r["outputs"].get("app_id") == APP_ID, r["out"])
    # 6: deleted do not count; a second page does
    r = run(env=base_env(DRY_RUN="true"),
            state=base_state(pages=[{"apps": [web_app("1:9:web:old", "demo-old", "DELETED"), web_app()]}]))
    check("6: a deleted app does not count (one live app is chosen)", r["rc"] == 0 and r["outputs"].get("app_id") == APP_ID, r["out"])
    r = run(env=base_env(DRY_RUN="true"),
            state=base_state(pages=[{"apps": [web_app("1:9:web:old", "demo-old", "DELETED")]}, {"apps": [web_app()]}]))
    check("6: an app on the second page counts", r["rc"] == 0 and r["outputs"].get("app_id") == APP_ID, r["out"])
    r = run(env=base_env(DRY_RUN="true"),
            state=base_state(pages=[{"apps": [web_app()]}, {"apps": [web_app("1:2:web:bbb", "demo-admin")]}]))
    check("6: two live apps over two pages are 'several'", r["rc"] == 1 and "has 2 web apps" in r["out"], r["out"])


def test_7_no_secret_anywhere():
    r = run()
    secrets_absent("7 success", r)
    r = run(env=base_env(DRY_RUN="true"))
    secrets_absent("7 dry-run difference", r)
    bad = dict(NUMS)
    bad["+16505550102"] = "12345"       # bad code
    bad["not-a-number"] = "654321"      # bad number (code still must not print)
    r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps(bad)))
    check("7: bad entry refused", r["rc"] == 1, r["out"])
    secrets_absent("7 bad entry", r, {**NUMS, "not-a-number": "654321", "+16505550102": "12345"})
    echo = {"error": {"status": "INVALID_ARGUMENT", "message": "bad request " + json.dumps(
        {"signIn": {"phoneNumber": {"testPhoneNumbers": NUMS}}})}}
    r = run(state=base_state(overrides=[{"method": "PATCH", "contains": "/config", "code": 400, "body": echo}]))
    check("7: Google error echo: exit 1", r["rc"] == 1, r["out"])
    secrets_absent("7 Google error echo", r)
    # masked before anything else: the first output lines are the masks, and every value is masked
    r = run()
    first = r["out"].splitlines()[:6]
    check("7: every number and code is masked, first", all(x.startswith("::add-mask::") for x in first[:4])
          and {l[12:] for l in first[:4]} == set(NUMS) | set(NUMS.values()), first)
    # the token and the secret never reach a command line
    check("7: access token not in any command line", TOKEN not in r["argv"] and TOKEN not in r["all"], r["argv"][:200])
    check("7: the run did log command lines (examined)", "curl" in r["argv"] and "gcloud" in r["argv"], r["argv"][:200])
    check("7: the token reached curl (its stdin config): no 401 stopped the run", len(r["calls"]) >= 6, r["calls"])
    check("7: no 401 (token arrived) so the run passed", r["rc"] == 0, r["out"])


def test_8_secret_states():
    msg = ("::error::test_phone_numbers is empty. If it lives in a GitHub environment, pass it by name and set "
           "'environment'. To remove every test number on purpose, set allow_no_test_numbers: true.")
    for label, val in (("empty", ""), ("blank", "  \n"), ("empty object", "{}")):
        r = run(env=base_env(TEST_PHONE_NUMBERS=val))
        check(f"8: {label} secret refused", r["rc"] == 1 and msg in r["out"].splitlines(), r["out"])
        check(f"8: {label} secret: no call, no login", not r["calls"] and "gcloud" not in r["argv"], r["calls"])
    live = synced_config()
    r = run(env=base_env(TEST_PHONE_NUMBERS="", ALLOW_NO_TEST_NUMBERS="true"), state=base_state(config=live))
    check("8: allow_no_test_numbers: ok", r["rc"] == 0, r["out"])
    check("8: live numbers removed by one PATCH", len(r["patches"]) == 1 and mask_of(r) == {M_PHONE}, r["patches"])
    if r["pbody"]:
        check("8: the PATCH sends an empty number map",
              r["pbody"]["signIn"]["phoneNumber"]["testPhoneNumbers"] == {}, r["pbody"])
    secrets_absent("8 removal", r)
    r = run(env=base_env(ALLOW_NO_TEST_NUMBERS="true"))
    check("8: both set refused", r["rc"] == 1 and
          "::error::test_phone_numbers is set and allow_no_test_numbers is true: choose one." in r["out"].splitlines(), r["out"])
    check("8: both set: no call", not r["calls"], r["calls"])


def test_9_secret_shapes():
    eleven = {f"+1650555{i:04d}": "123456" for i in range(11)}
    r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps(eleven)))
    check("9: 11 entries refused", r["rc"] == 1 and "::error::test_phone_numbers has 11 entries, at most 10" in r["out"].splitlines(), r["out"])
    check("9: 11 entries: no call", not r["calls"], r["calls"])
    ok10 = {f"+1650555{i:04d}": f"90000{i}" for i in range(10)}
    r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps(ok10), DRY_RUN="true"))
    check("9: 10 entries accepted", r["rc"] == 0, r["out"])
    r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps({"+16505550100": "482916", "16505550101": "735204", "+0123": "111111"})))
    check("9: bad number named by position", r["rc"] == 1
          and r["out"].count("not a phone number in +<country><number> form") == 2
          and "::error::test_phone_numbers entry 2: not a phone number in +<country><number> form" in r["out"]
          and "::error::test_phone_numbers entry 3: not a phone number in +<country><number> form" in r["out"], r["out"])
    for label, code in (("short", "12345"), ("letters", "12345a"), ("not text", 123456), ("null", None), ("padded", "1234567")):
        r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps({"+16505550100": "482916", "+16505550101": code})))
        check(f"9: bad code ({label}) named by position", r["rc"] == 1 and
              "::error::test_phone_numbers entry 2: the code must be 6 digits, in quotes" in r["out"].splitlines(), r["out"])
        check(f"9: bad code ({label}): no call", not r["calls"], r["calls"])
    r = run(env=base_env(TEST_PHONE_NUMBERS='{"+16505550100": "482916", "+16505550100": "735204"}'))
    check("9: repeated JSON key refused, position 2", r["rc"] == 1 and
          "::error::test_phone_numbers entry 2: this number is listed twice" in r["out"].splitlines(), r["out"])
    for label, val in (("not JSON", "+16505550100=482916"), ("array", '["+16505550100"]'), ("string", '"x"')):
        r = run(env=base_env(TEST_PHONE_NUMBERS=val))
        check(f"9: {label} refused", r["rc"] == 1 and
              "::error::test_phone_numbers is not a JSON object of number to code" in r["out"].splitlines(), r["out"])
        check(f"9: {label}: the value is not echoed", val not in r["shown"], r["shown"])
        check(f"9: {label}: no call", not r["calls"], r["calls"])


def test_10_sms():
    r = run(env=base_env(), state=base_state(config=synced_config(regions=())))
    # live is in sync here (allowlistOnly with []), so nothing to write
    check("10: allowlistOnly [] live is 'none': no PATCH", r["rc"] == 0 and not r["patches"], r["out"])
    c = synced_config()
    del c["smsRegionConfig"]
    r = run(state=base_state(config=c))
    check("10: no policy live is a difference: updated", r["rc"] == 0 and len(r["patches"]) == 1 and mask_of(r) == {M_SMS}, r["out"])
    if r["pbody"]:
        check("10: PATCH sets {allowlistOnly:{allowedRegions:[]}}",
              r["pbody"]["smsRegionConfig"] == {"allowlistOnly": {"allowedRegions": []}}, r["pbody"])
    check("10: plan line 'not set -> none'", "would update SMS regions: not set -> none" in run(env=base_env(DRY_RUN="true"), state=base_state(config=c))["out"])
    r = run(state=base_state(config=c, patch_mode="sms_empty_obj"))
    check("10: read back as {allowlistOnly:{}} passes", r["rc"] == 0 and "read back: 3 settings match" in r["out"], r["out"])
    r = run(state=base_state(config=c, patch_mode="sms_allow_by_default"))
    check("10: read back as allowByDefault fails", r["rc"] == 1 and "::error::read-back differs: SMS regions" in r["out"].splitlines(), r["out"])
    check("10: that run reports changed=true (it wrote)", r["outputs"].get("changed") == "true", r["outputs"])
    # regions list
    r = run(env=base_env(SMS_ALLOWED_REGIONS="IN, SG"), state=base_state(config=synced_config(regions=())))
    check("10: regions IN,SG are written", len(r["patches"]) == 1 and mask_of(r) == {M_SMS}
          and set(r["pbody"]["smsRegionConfig"]["allowlistOnly"]["allowedRegions"]) == {"IN", "SG"}, r["out"])
    r = run(env=base_env(SMS_ALLOWED_REGIONS="SG,IN"), state=base_state(config=synced_config(regions=("IN", "SG"))))
    check("10: regions compare as sets", r["rc"] == 0 and not r["patches"], r["out"])


def test_11_to_14():
    r = run(env=base_env(DRY_RUN="true"))
    check("11: localhost removed, shown", "would update authorized domains: + stage-app.example.com, - localhost" in r["out"], r["out"])
    r = run(env=base_env(DRY_RUN="true", AUTHORIZED_DOMAINS="localhost stage-app.example.com"))
    check("11: localhost listed is kept", "- localhost" not in r["out"], r["out"])
    r = run()
    check("11: the PATCH removes localhost", r["pbody"] and "localhost" not in r["pbody"]["authorizedDomains"], r["pbody"])
    # 12: the Google provider answer
    r = run(env=base_env(REQUIRED_PROVIDERS="google.com,phone"))
    check("12: provider checked and ok", r["rc"] == 0, r["out"])
    check("12: Google calls made (provider read)", any("defaultSupportedIdpConfigs/google.com" in c["url"] for c in r["calls"]), r["calls"])
    check("12: the OAuth client secret appears nowhere", CLIENT_SECRET not in r["all"], r["all"][:300])
    r = run(env=base_env(REQUIRED_PROVIDERS="google.com", DRY_RUN="true"), state=base_state(google={"enabled": False, "clientSecret": CLIENT_SECRET}))
    check("12: client secret absent on the failing path too", CLIENT_SECRET not in r["all"], r["all"][:300])
    r = run(env=base_env(), state=base_state())
    check("12: not read when not required", not any("/defaultSupportedIdpConfigs" in c["url"] for c in r["calls"]), r["calls"])
    # 13: permissions
    for label, perms in (("one missing", PERMS[:-1]), ("all missing", [])):
        r = run(state=base_state(perms=perms))
        missing = [p for p in PERMS if p not in perms]
        check(f"13: {label}: exit 1 with message", r["rc"] == 1 and
              f"::error::{SA} lacks {', '.join(missing)} on project {P}. Nothing was written." in r["out"].splitlines(), r["out"])
        check(f"13: {label}: only the permission check ran", len(r["calls"]) == 1 and not r["patches"], r["calls"])
    r = run(state=base_state(overrides=[{"method": "POST", "contains": "testIamPermissions", "code": 403,
                                         "body": {"error": {"status": "PERMISSION_DENIED"}}}]))
    check("13: permission answer 403: message", r["rc"] == 1 and
          f"::error::could not check {SA} on project {P} (HTTP 403). Nothing was written." in r["out"].splitlines(), r["out"])
    check("13: permission answer 403: no further call", len(r["calls"]) == 1, r["calls"])
    r = run(state=base_state(overrides=[{"method": "POST", "contains": "testIamPermissions", "code": 200, "body": {"x": 1}}]))
    check("13: a 200 without the permissions field is 'lacks'", r["rc"] == 1 and "lacks" in r["out"] and not r["patches"], r["out"])
    # 14: read-back differs
    r = run(state=base_state(patch_mode="noop"))
    check("14: read-back differs: exit 1", r["rc"] == 1, r["out"])
    check("14: names every setting that differs",
          "::error::read-back differs: authorized domains, test phone numbers, SMS regions" in r["out"].splitlines(), r["out"])
    secrets_absent("14", r)
    c = synced_config(nums={})
    r = run(state=base_state(config={**c, "authorizedDomains": c["authorizedDomains"]}, patch_mode="noop"))
    check("14: one differing setting is named alone", "::error::read-back differs: test phone numbers" in r["out"].splitlines(), r["out"])


def test_15_output_collision():
    for label, st, nums, name in (
            ("messaging_sender_id", base_state(app_configs={APP_ID: app_cfg(sender="777888999000")}),
             {"+16505550100": "777888", "+16505550101": "735204"}, "messaging_sender_id"),
            ("app_id", base_state(app_configs={APP_ID: app_cfg()}), {"+16505550100": "482916", "+16505550101": "111222"}, "app_id")):
        for dry in ("false", "true"):
            r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps(nums), DRY_RUN=dry), state=st)
            check(f"15: code inside {label} (dry_run={dry}): exit 1", r["rc"] == 1, r["out"])
            check(f"15: message names the output",
                  f"::error::a test code also occurs in output {name}: choose another code. Nothing was written." in r["out"].splitlines(), r["out"])
            check(f"15: no PATCH (dry_run={dry})", not r["patches"], r["calls"])
            for v in list(nums.values()) + [APP_ID, "111222333444"]:
                check(f"15: {label}: '{v[:4]}' not shown", v not in r["shown"], r["shown"])
    r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps({"+16505550100": "999000", "+16505550101": "735204"}), DRY_RUN="true"),
            state=base_state(app_configs={APP_ID: app_cfg(sender="999000111")}))
    check("15: another code in another output is caught too", r["rc"] == 1 and "output messaging_sender_id" in r["out"], r["out"])


def test_16_messages():
    def refuse(label, env_kw, lines):
        r = run(env=base_env(**env_kw))
        check(f"16: {label}: exit 1", r["rc"] == 1, r["out"])
        for ln in lines:
            check(f"16: {label}: '{ln[:50]}'", ln in r["out"].splitlines(), r["out"])
        check(f"16: {label}: no login and no call", not r["calls"] and "gcloud" not in r["argv"], (r["calls"], r["argv"]))
        return r
    refuse("bad project", {"GCP_PROJECT": "Bad_Project"}, ["::error::gcp_project 'Bad_Project' is not a project id"])
    refuse("empty domains", {"AUTHORIZED_DOMAINS": " , \n"}, ["::error::authorized_domains is empty"])
    refuse("bad region", {"SMS_ALLOWED_REGIONS": "in"},
           ["::error::sms_allowed_regions: 'in' is not a two-letter region code in upper case"])
    refuse("bad region (3 letters)", {"SMS_ALLOWED_REGIONS": "IND"},
           ["::error::sms_allowed_regions: 'IND' is not a two-letter region code in upper case"])
    refuse("unknown provider", {"REQUIRED_PROVIDERS": "google.com,github.com"},
           ["::error::required_providers: 'github.com' is not google.com or phone"])
    r = refuse("two bad domains and a bad region", {"AUTHORIZED_DOMAINS": "https://a.example.com b.example.com:8080 ok.example.com",
                                                  "SMS_ALLOWED_REGIONS": "IN,xx"},
               ["::error::authorized_domains: 'https://a.example.com' is not a lower-case hostname (no scheme, port, path or *)",
                "::error::authorized_domains: 'b.example.com:8080' is not a lower-case hostname (no scheme, port, path or *)",
                "::error::sms_allowed_regions: 'xx' is not a two-letter region code in upper case"])
    check("16: three lines in one run", len([l for l in r["out"].splitlines() if l.startswith("::error::")]) == 3, r["out"])
    for bad in ("*.example.com", "a.example.com/x", "-a.example.com", "a..example.com"):
        r = run(env=base_env(AUTHORIZED_DOMAINS=bad))
        check(f"16: domain '{bad}' refused", r["rc"] == 1 and "is not a lower-case hostname" in r["out"], r["out"])
    r = run(env=base_env(AUTHORIZED_DOMAINS="a.example.com,b.example.com\nlocalhost", DRY_RUN="true"))
    check("16: commas, spaces and new lines separate domains", r["rc"] == 0, r["out"])
    # second table
    r = run(state=base_state(overrides=[{"method": "GET", "contains": "v2/projects", "code": 500,
                                         "body": {"error": {"status": "INTERNAL"}}}]))
    check("16: other read fails", r["rc"] == 1 and
          "::error::could not read the sign-in settings (HTTP 500, INTERNAL). Nothing was written." in r["out"].splitlines(), r["out"])
    check("16: other read fails: no write", not r["patches"], r["calls"])
    r = run(state=base_state(overrides=[{"method": "GET", "contains": "/webApps", "code": 503,
                                         "body": {"error": {"status": "UNAVAILABLE"}}}]))
    check("16: web app list read fails", "::error::could not read the web apps (HTTP 503, UNAVAILABLE). Nothing was written." in r["out"].splitlines(), r["out"])
    r = run(state=base_state(overrides=[{"method": "GET", "contains": f"v1beta1/projects/{P}", "code": 403,
                                         "body": {"error": {"status": "PERMISSION_DENIED"}}}]))
    check("16: Firebase project read fails (not 404)", "::error::could not read the Firebase project (HTTP 403, PERMISSION_DENIED). Nothing was written." in r["out"].splitlines(), r["out"])
    r = run(state=base_state(overrides=[{"method": "GET", "contains": "v2/projects", "code": 503, "after_patch": True,
                                         "body": {"error": {"status": "UNAVAILABLE"}}}]))
    check("16: read-back itself fails", r["rc"] == 1 and
          "::error::updated, but could not read the settings back (HTTP 503). Re-run to check." in r["out"].splitlines(), r["out"])
    check("16: read-back failure: the write did happen, changed=true", len(r["patches"]) == 1 and r["outputs"].get("changed") == "true", r["outputs"])


def test_17_uppercase():
    r = run(env=base_env(AUTHORIZED_DOMAINS="Stage-App.example.com"))
    check("17: upper case refused, not lowered", r["rc"] == 1 and
          "::error::authorized_domains: 'Stage-App.example.com' is not a lower-case hostname (no scheme, port, path or *)" in r["out"].splitlines(), r["out"])
    check("17: no call", not r["calls"], r["calls"])


def test_18_allow_by_default():
    c = synced_config()
    c["smsRegionConfig"] = {"allowByDefault": {"disallowedRegions": ["CN", "RU"]}}
    r = run(env=base_env(DRY_RUN="true"), state=base_state(config=c))
    check("18: plan line", "would update SMS regions: every region except 2 -> none" in r["out"].splitlines(), r["out"])
    r = run(state=base_state(config=c))
    check("18: the PATCH sets none", r["rc"] == 0 and r["pbody"] and
          r["pbody"]["smsRegionConfig"] == {"allowlistOnly": {"allowedRegions": []}}, r["out"])
    c["smsRegionConfig"] = {"allowByDefault": {}}
    r = run(env=base_env(DRY_RUN="true"), state=base_state(config=c))
    check("18: blocks none", "would update SMS regions: every region -> none" in r["out"].splitlines(), r["out"])
    c = synced_config()
    r = run(env=base_env(DRY_RUN="true"), state=base_state(config=c))
    check("18: unchanged lines are counts only",
          f"unchanged test phone numbers: 2" in r["out"] and "unchanged SMS regions" in r["out"], r["out"])
    c["signIn"]["phoneNumber"]["testPhoneNumbers"] = {"+16505550100": "482916"}
    r = run(env=base_env(DRY_RUN="true"), state=base_state(config=c))
    check("18: counts differ line", "would update test phone numbers: 1 live, 2 wanted" in r["out"], r["out"])
    c["signIn"]["phoneNumber"]["testPhoneNumbers"] = {"+16505550100": "482916", "+16505550101": "000000"}
    r = run(env=base_env(DRY_RUN="true"), state=base_state(config=c))
    check("18: entries differ line", "would update test phone numbers: 2, entries differ" in r["out"], r["out"])
    secrets_absent("18", r, {**NUMS, "+16505550101": "000000"})


def test_19_failed_patch():
    body = {"error": {"status": "INVALID_ARGUMENT", "message": "ECHO-OF-REQUEST-BODY-77"}, "echo": NUMS}
    r = run(state=base_state(overrides=[{"method": "PATCH", "contains": "/config", "code": 400, "body": body}]))
    check("19: exit 1", r["rc"] == 1, r["out"])
    check("19: code and status shown",
          "::error::could not update the sign-in settings (HTTP 400, INVALID_ARGUMENT). Re-running is safe." in r["out"].splitlines(), r["out"])
    check("19: changed=false", r["outputs"].get("changed") == "false", r["outputs"])
    check("19: the response body appears nowhere", "ECHO-OF-REQUEST-BODY-77" not in r["all"], r["all"][:300])
    secrets_absent("19", r)


def test_20_lost_patch_answer():
    for label, ov in (("no answer (timeout)", {"transport": True}), ("500", {"code": 500, "body": {"error": {"status": "INTERNAL"}}}),
                      ("503", {"code": 503, "body": {"error": {"status": "UNAVAILABLE"}}})):
        r = run(state=base_state(overrides=[dict({"method": "PATCH", "contains": "/config"}, **ov)]))
        check(f"20: PATCH {label}: exit 1", r["rc"] == 1 and len(r["patches"]) == 1, r["out"])
        check(f"20: PATCH {label}: changed is true (Google may have applied it)", r["outputs"].get("changed") == "true", r["outputs"])
        check(f"20: PATCH {label}: says re-running is safe", "Re-running is safe." in r["out"], r["out"])
    r = run(state=base_state(overrides=[{"method": "PATCH", "contains": "/config", "code": 403, "body": {"error": {"status": "PERMISSION_DENIED"}}}]))
    check("20: PATCH 403 (refused, nothing written): changed stays false", r["rc"] == 1 and r["outputs"].get("changed") == "false", r["outputs"])


READS = [("permission check", "POST", ":testIamPermissions", None, {}),
         ("Firebase project", "GET", "/v1beta1/projects/%s" % P, None, {}),
         ("web apps", "GET", "/webApps?pageSize", None, {}),
         ("web app config", "GET", "/webApps/%s/config" % APP_ID, None, {}),
         ("sign-in settings", "GET", "/v2/projects/%s/config" % P, False, {}),
         ("Google provider", "GET", "defaultSupportedIdpConfigs/google.com", None, {"REQUIRED_PROVIDERS": "google.com"}),
         ("read-back", "GET", "/v2/projects/%s/config" % P, True, {})]


def test_21_failed_read_is_not_empty():
    for what, method, frag, after, extra in READS:
        for label, ov in (("curl exits non-zero", {"transport": True}), ("200 with an empty body", {"code": 200, "body": "@EMPTY"})):
            o = {"method": method, "contains": frag}
            if after is not None:
                o["after_patch"] = after
            r = run(env=base_env(**extra), state=base_state(overrides=[dict(o, **ov)]))
            check(f"21: {what}, {label}: exit 1 with a could-not message, not an unexpected error",
                  r["rc"] == 1 and "::error::" in r["out"] and "could not" in r["out"] and "unexpected" not in r["out"], r["out"])
            check(f"21: {what}, {label}: {'the PATCH was sent' if after else 'no PATCH'}",
                  len(r["patches"]) == (1 if after else 0), r["patches"])


def test_22_readback_compares_codes():
    r = run(state=base_state(patch_mode="wrong_code"))
    check("22: same count, wrong code after the write: exit 1, test phone numbers named",
          r["rc"] == 1 and "::error::read-back differs: " in r["out"] and "test phone numbers" in r["out"], r["out"])
    secrets_absent("22", r)


def test_23_google_provider_errors():
    for code, body in ((403, {"error": {"status": "PERMISSION_DENIED"}}), (500, {"error": {"status": "INTERNAL"}}),
                       (200, "@EMPTY")):
        r = run(env=base_env(REQUIRED_PROVIDERS="google.com"),
                state=base_state(overrides=[{"method": "GET", "contains": "google.com", "code": code, "body": body}]))
        check(f"23: Google provider answers {code}: exit 1, could not read, not 'off'",
              r["rc"] == 1 and "::error::could not read the Google provider (HTTP %d, " % code in r["out"]
              and "is off" not in r["out"] and r["patches"] == [], r["out"])
    r = run(env=base_env(REQUIRED_PROVIDERS="google.com"),
            state=base_state(overrides=[{"method": "GET", "contains": "google.com", "code": 404, "body": {"error": {"status": "NOT_FOUND"}}}]))
    check("23: Google provider answers 404: it is off", r["rc"] == 1 and "sign-in provider google.com is off" in r["out"], r["out"])


CRASH = {"signIn": "x", "authorizedDomains": []}


def test_24_files():
    r = run()
    check("24: the input file has mode 600", r["input_mode"] == "0o600", r["input_mode"])
    check("24: success: no file left in the run folder, RUNNER_TEMP or the work folder", r["left"] == [], r["left"])
    check("24: success: the work folder is gone", r["dirs_left"] == [], r["dirs_left"])
    bad = {"method": "PATCH", "contains": "/config", "code": 400, "body": {"error": {"status": "INVALID_ARGUMENT"}}}
    for label, r in (("failed run", run(state=base_state(overrides=[bad]))), ("crash", run(state=base_state(config=CRASH))),
                     ("dry run", run(env=base_env(DRY_RUN="true")))):
        check(f"24: {label}: no file left", r["left"] == [] and r["dirs_left"] == [], (r["left"], r["dirs_left"]))
        for v in list(NUMS) + list(NUMS.values()):
            check(f"24: {label}: '{v[:4]}...' is in no file left", v not in r["leftover"])
    r = run(only_validate=True)
    check("24: the login failed after the first step: the always() step removes the file",
          r["left"] == [] and r["cleanup"] is not None and r["cleanup"].returncode == 0, (r["left"], r["cleanup"]))
    r = run(env=base_env(TEST_PHONE_NUMBERS=json.dumps({"+16505550100": "12345"})))
    check("24: refused secret: no file written", r["rc"] == 1 and r["left"] == [], r["left"])


def test_24b_work_folder():
    r = run()
    check("24: every answer is written to RUNNER_TEMP/firebase-auth-work/response.json",
          "/rt/firebase-auth-work/response.json" in r["argv"] and "/tmpd/" not in r["argv"], r["argv"][:300])
    final = next(s_ for s_ in STEPS if s_.get("if") == "always()" and s_.get("run"))
    with tempfile.TemporaryDirectory() as tmp:
        rt = Path(tmp) / "rt"
        (rt / "firebase-auth-work").mkdir(parents=True)
        (rt / "firebase-auth-work" / "response.json").write_text('{"clientSecret": "LEFT-BY-A-KILLED-STEP"}')
        (rt / "firebase-auth-input.json").write_text("{}")
        env = dict(os.environ)
        env["RUNNER_TEMP"] = str(rt)
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", final["run"]],
                           capture_output=True, text=True, env=env, cwd=tmp)
        left = [str(f.relative_to(rt)) for f in rt.rglob("*")]
        check("24: a step killed with an answer on disk: the final always() step removes the work folder and the input file",
              p.returncode == 0 and left == [], (p.returncode, left))


def test_25_error_text():
    r = run(state=base_state(config=CRASH))
    check("25: unexpected error: only the type name, exact line",
          "::error::unexpected AttributeError. Re-running is safe." in r["out"].splitlines(), r["out"])
    check("25: unexpected error: the exception's own text is not printed",
          "attribute" not in r["all"] and "has no" not in r["all"], r["all"][:300])
    r = run(state=base_state(overrides=[{"method": "GET", "contains": "/webApps?pageSize", "transport": True}]))
    check("25: curl's own error text is not printed", "CURL-ERR-TEXT-55" not in r["all"] and "timed out" not in r["all"], r["all"][:300])
    check("25: the failure is still named", "::error::could not read the web apps (HTTP 000, UNKNOWN)" in r["out"], r["out"])


def main():
    test_wiring()
    test_1_to_4()
    test_5_6_console_rows()
    test_7_no_secret_anywhere()
    test_8_secret_states()
    test_9_secret_shapes()
    test_10_sms()
    test_11_to_14()
    test_15_output_collision()
    test_16_messages()
    test_17_uppercase()
    test_18_allow_by_default()
    test_19_failed_patch()
    test_20_lost_patch_answer()
    test_21_failed_read_is_not_empty()
    test_22_readback_compares_codes()
    test_23_google_provider_errors()
    test_24_files()
    test_24b_work_folder()
    test_25_error_text()
    print(f"ensure-firebase-auth: {RAN} checks run, {len(FAILURES)} failed")
    if RAN == 0 or FAILURES:
        sys.exit(1)


main()
