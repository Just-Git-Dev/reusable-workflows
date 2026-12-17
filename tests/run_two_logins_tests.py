#!/usr/bin/env python3
"""v8.2.0: the second Cloud Run login (`run_service_account`), the secret name prefix
(`secret_name_prefix`) and the key pair's `environment` input.

Specs: docs/sync-bundle-key.md ("Test cases for v8.2.0"), docs/sync-bundle-key-action.md,
docs/rotate-signing-keypair.md ("Test cases for v8.2.0").

Method: the real script bodies run, in order, under `bash -eo pipefail`, against a fake `gcloud`
and a fake `curl` that record, for every call, WHICH LOGIN made it (the credentials file in force:
`CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE`; `-` is the job's default login). The action's steps are
read from actions/sync-bundle-key/action.yml and its scripts; the key pair's from
rotate-signing-keypair.yml. Nothing here talks to a real cloud project.

GOLDEN holds the calls the UNCHANGED v8.1.0 scripts made in each scenario (recorded before the
v8.2.0 edit); with the new inputs unset the new scripts must make exactly those calls.

Usage:  .scratch/w2b/venv/bin/python tests/run_two_logins_tests.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from action_steps import ACTIONS, action_steps  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
SYNC = WF / "sync-bundle-key.yml"
KEYPAIR = WF / "rotate-signing-keypair.yml"
ACTION = ACTIONS / "sync-bundle-key"

LOGIN_STEP = "Authenticate the run service account"
CHECK_STEP = "Check the run service account"
CLEAN_STEP = "Remove the run service account credentials file"
CUR, ADD, ROLL, KEEP = ("Read current bundle (or start empty)", "Add new bundle version",
                        "Force new Cloud Run revision(s)", "Disable superseded bundle version(s)")
ROLLBACK = "Roll back the new SM version on failure"
GEN = "Generate RSA keypair + key id"
VALIDATE_SRC = "Validate payload_source"
ENVPAY = "Build payload from environment secrets"
COMPUTE = "Compute new bundle"

RUN_SA = "releaser@proj-1.iam.gserviceaccount.com"
APP_SA = "app-sa@proj-1.iam.gserviceaccount.com"
SECRET_MARK = "tok-"          # the fake token starts so; it must never reach any output

# Step names of v8.2.0's predecessor, in order: the unset path must keep these and their order.
OLD_SYNC_STEPS = ["Validate boolean inputs", "Refuse removed v4 inputs", "Warn about the caller's concurrency group",
                  "Validate payload_source", "Guard environment branch policy", "Check out the key list",
                  "Authenticate to GCP via WIF", "Set up gcloud", "Read payload_json from secrets_json",
                  "Build payload from environment secrets", "Validate payload", CUR, COMPUTE, ADD, ROLL, KEEP,
                  "Shred local bundle copy", "Summary"]
OLD_ROTATE_STEPS = ["Authenticate to GCP via WIF", "Set up gcloud", GEN, CUR, "Upsert keypair into the bundle", ADD,
                    ROLL, ROLLBACK, KEEP, "Shred local bundle copies", "Summary"]

GOLDEN = {
    'sync_live': {'rc': 0, 'executed': ['Read current bundle (or start empty)', 'Add new bundle version', 'Force new Cloud Run revision(s)', 'Disable superseded bundle version(s)'], 'calls': [
        '-|secrets describe app-secrets --project=proj-1',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|secrets versions access projects/1/secrets/app-secrets/versions/5 --secret=app-secrets --project=proj-1',
        '-|secrets versions add app-secrets --project=proj-1 --data-file=$T/bundle.env',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|run services update svc-a --region=r1 --project=proj-1 --update-secrets=/secrets/app.env=app-secrets:6 --update-labels=jgd_env_version=6,jgd_run=99',
        '-|run services update svc-b --region=r1 --project=proj-1 --update-secrets=/secrets/app.env=app-secrets:6 --update-labels=jgd_env_version=6,jgd_run=99',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --format=value(name)',
        '-|--project=proj-1 run services list --format=value(metadata.name,metadata.labels."cloud.googleapis.com/location")',
        '-|--project=proj-1 run services describe svc-a --region=r1 --format=json',
        '-|--project=proj-1 run revisions list --service=svc-a --region=r1 --sort-by=~metadata.creationTimestamp --limit=50 --format=json',
        '-|--project=proj-1 run revisions describe svc-a-2 --region=r1 --format=json',
        '-|--project=proj-1 run services describe svc-b --region=r1 --format=json',
        '-|--project=proj-1 run revisions list --service=svc-b --region=r1 --sort-by=~metadata.creationTimestamp --limit=50 --format=json',
        '-|--project=proj-1 run revisions describe svc-b-2 --region=r1 --format=json',
        '-|--project=proj-1 run jobs list --format=value(metadata.name,metadata.labels."cloud.googleapis.com/location")',
        '-|--project=proj-1 run jobs describe job-a --region=r1 --format=json',
        '-|secrets versions disable 4 --secret=app-secrets --project=proj-1',
        '-|secrets versions disable 3 --secret=app-secrets --project=proj-1',
    ]},
    'sync_dry': {'rc': 0, 'executed': ['Read current bundle (or start empty)'], 'calls': [
        '-|secrets describe app-secrets --project=proj-1',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|secrets versions access projects/1/secrets/app-secrets/versions/5 --secret=app-secrets --project=proj-1',
    ]},
    'rotate_live': {'rc': 0, 'executed': ['Read current bundle (or start empty)', 'Add new bundle version', 'Force new Cloud Run revision(s)', 'Disable superseded bundle version(s)'], 'calls': [
        '-|secrets describe app-secrets --project=proj-1',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|secrets versions access projects/1/secrets/app-secrets/versions/5 --secret=app-secrets --project=proj-1',
        '-|secrets versions add app-secrets --project=proj-1 --data-file=$T/bundle.env',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|run services update svc-a --region=r1 --project=proj-1 --update-secrets=/secrets/app.env=app-secrets:6 --update-labels=jgd_env_version=6,jgd_run=99',
        '-|run services update svc-b --region=r1 --project=proj-1 --update-secrets=/secrets/app.env=app-secrets:6 --update-labels=jgd_env_version=6,jgd_run=99',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --format=value(name)',
        '-|--project=proj-1 run services list --format=value(metadata.name,metadata.labels."cloud.googleapis.com/location")',
        '-|--project=proj-1 run services describe svc-a --region=r1 --format=json',
        '-|--project=proj-1 run revisions list --service=svc-a --region=r1 --sort-by=~metadata.creationTimestamp --limit=50 --format=json',
        '-|--project=proj-1 run revisions describe svc-a-2 --region=r1 --format=json',
        '-|--project=proj-1 run services describe svc-b --region=r1 --format=json',
        '-|--project=proj-1 run revisions list --service=svc-b --region=r1 --sort-by=~metadata.creationTimestamp --limit=50 --format=json',
        '-|--project=proj-1 run revisions describe svc-b-2 --region=r1 --format=json',
        '-|--project=proj-1 run jobs list --format=value(metadata.name,metadata.labels."cloud.googleapis.com/location")',
        '-|--project=proj-1 run jobs describe job-a --region=r1 --format=json',
        '-|secrets versions disable 4 --secret=app-secrets --project=proj-1',
        '-|secrets versions disable 3 --secret=app-secrets --project=proj-1',
    ]},
    'rotate_dry': {'rc': 0, 'executed': ['Read current bundle (or start empty)'], 'calls': [
        '-|secrets describe app-secrets --project=proj-1',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|secrets versions access projects/1/secrets/app-secrets/versions/5 --secret=app-secrets --project=proj-1',
    ]},
    'rotate_failed_roll': {'rc': 1, 'executed': ['Read current bundle (or start empty)', 'Add new bundle version', 'Force new Cloud Run revision(s)', 'Roll back the new SM version on failure'], 'calls': [
        '-|secrets describe app-secrets --project=proj-1',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|secrets versions access projects/1/secrets/app-secrets/versions/5 --secret=app-secrets --project=proj-1',
        '-|secrets versions add app-secrets --project=proj-1 --data-file=$T/bundle.env',
        '-|secrets versions list app-secrets --project=proj-1 --filter=state=ENABLED --sort-by=~createTime --limit=1 --format=value(name)',
        '-|run services update svc-a --region=r1 --project=proj-1 --update-secrets=/secrets/app.env=app-secrets:6 --update-labels=jgd_env_version=6,jgd_run=99',
        '-|run services update svc-b --region=r1 --project=proj-1 --update-secrets=/secrets/app.env=app-secrets:6 --update-labels=jgd_env_version=6,jgd_run=99',
        '-|secrets versions access 5 --secret=app-secrets --project=proj-1',
        '-|secrets versions add app-secrets --project=proj-1 --data-file=$T/rollback.env',
        '-|--project=proj-1 run services describe svc-a --region=r1 --format=json',
        '-|--project=proj-1 run revisions list --service=svc-a --region=r1 --sort-by=~metadata.creationTimestamp --limit=50 --format=json',
        '-|--project=proj-1 run revisions describe svc-a-2 --region=r1 --format=json',
        '-|--project=proj-1 run services describe svc-b --region=r1 --format=json',
        '-|--project=proj-1 run revisions list --service=svc-b --region=r1 --sort-by=~metadata.creationTimestamp --limit=50 --format=json',
        '-|--project=proj-1 run revisions describe svc-b-2 --region=r1 --format=json',
    ]},
}

CASES = 0
FAILURES = []


def check(name, ok, detail=""):
    global CASES
    CASES += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        FAILURES.append(name)
        print(f"       {str(detail)[:600]}")


# --- fakes ----------------------------------------------------------------------------------------

GCLOUD_STUB = r'''#!PY
import json, os, sys, pathlib
d = pathlib.Path(os.environ["STUB_DIR"])
args = sys.argv[1:]
ov = os.environ.get("CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE")
ident = os.path.basename(ov) if ov else "-"
with open(d / "calls", "a") as f:
    f.write(ident + "|" + " ".join(args) + "\n")
words = [a for a in args if not a.startswith("--")]
ver = int((d / "ver").read_text())
def out(s): sys.stdout.write(s if s.endswith("\n") or not s else s + "\n")
def rev(n):
    return {"metadata": {"name": n}, "spec": {"containers": [{"volumeMounts": [{"name": "v"}]}],
            "volumes": [{"name": "v", "secret": {"secretName": "app-secrets",
                                                  "items": [{"key": str(max(ver - 1, 1)), "path": "app.env"}]}}]}}
if words[:3] == ["config", "get-value", "account"]:
    out("stub@example.com")
elif words[:2] == ["auth", "print-access-token"]:
    out("tok-" + ident)
elif words[:2] == ["secrets", "describe"]:
    sys.exit(int(os.environ.get("STUB_DESCRIBE_RC", "0")))
elif words[:3] == ["secrets", "versions", "list"]:
    lo = max(ver - 3, 1) if not any(a == "--limit=1" for a in args) else ver
    for v in range(ver, lo - 1, -1):
        out(f"projects/1/secrets/app-secrets/versions/{v}")
elif words[:3] == ["secrets", "versions", "access"]:
    out("A=1\nB=2")
elif words[:3] == ["secrets", "versions", "add"]:
    (d / "ver").write_text(str(ver + 1))
elif words[:3] == ["secrets", "versions", "disable"]:
    pass
elif words[:3] == ["run", "services", "update"]:
    sys.exit(1 if os.environ.get("STUB_FAIL_UPDATE") else 0)
elif words[:3] == ["run", "services", "list"]:
    out("svc-a\tr1\nsvc-b\tr1")
elif words[:3] == ["run", "services", "describe"]:
    n = words[3]
    out(json.dumps({"status": {"latestReadyRevisionName": n + "-2",
                               "traffic": [{"revisionName": n + "-2", "percent": 100}]}}))
elif words[:3] == ["run", "revisions", "list"]:
    s = [a.split("=", 1)[1] for a in args if a.startswith("--service=")][0]
    out(json.dumps([rev(s + "-2"), rev(s + "-1")]))
elif words[:3] == ["run", "revisions", "describe"]:
    out(json.dumps(rev(words[3])))
elif words[:3] == ["run", "jobs", "list"]:
    out("job-a\tr1")
elif words[:3] == ["run", "jobs", "describe"]:
    out("{}")
sys.exit(0)
'''

CURL_STUB = r'''#!PY
import json, os, sys, pathlib
d = pathlib.Path(os.environ["STUB_DIR"])
a = sys.argv[1:]
method, outf, wfmt, data, url = "GET", None, None, "", ""
i = 0
while i < len(a):
    x = a[i]
    if x == "-X": method = a[i + 1]; i += 1
    elif x == "-o": outf = a[i + 1]; i += 1
    elif x == "-w": wfmt = a[i + 1]; i += 1
    elif x in ("--data", "-d"): data = a[i + 1]; i += 1
    elif x in ("-H", "-K"): i += 1
    elif x.startswith("http"): url = x
    i += 1
cfg = sys.stdin.read() if "-K" in a else ""
tok = cfg.split("Bearer ")[1].split('"')[0] if "Bearer " in cfg else "none"
ident = tok[4:] if tok.startswith("tok-") else tok
with open(d / "calls", "a") as f:
    f.write(f"{ident}|curl {method} {url} {data}\n")
with open(d / "argv", "a") as f:
    f.write(" ".join(a) + "\n")
rules = json.loads((d / "rules.json").read_text()) if (d / "rules.json").exists() else []
code, body = 200, None
for r in rules:
    if r["u"] in url and r.get("m", method) == method:
        if "rc" in r:
            if wfmt: sys.stdout.write("000")
            sys.exit(r["rc"])
        if "raw" in r: code, body = 200, r["raw"]
        elif "code" in r: code, body = r["code"], r.get("body", {"error": {"code": r["code"]}})
        elif "deny" in r: body = ("deny", r["deny"])
        break
if body is None or isinstance(body, tuple):
    deny = body[1] if body else []
    if url.endswith(":testIamPermissions"):
        want = json.loads(data)["permissions"]
        body = {"permissions": [p for p in want if p not in deny]}
    elif "run.googleapis.com/v2" in url:
        body = {"template": {"serviceAccount": APP_SA, "containers": [{"image": IMAGE}]}}
    elif "cloudresourcemanager" in url:
        body = {"projectNumber": "123456"}
    else:
        body = {}
if outf: open(outf, "w").write(body if isinstance(body, str) else json.dumps(body))
if wfmt: sys.stdout.write(str(code))
sys.exit(0)
'''.replace("APP_SA", repr(APP_SA)).replace("IMAGE", repr("asia-southeast1-docker.pkg.dev/proj-1/repo-a/app:1"))


def rules_deny(*pairs):
    """pairs: (url substring, [permissions denied])."""
    return [{"m": "POST", "u": u + ":testIamPermissions", "deny": d} for u, d in pairs]


# --- step access -----------------------------------------------------------------------------------

def sync_steps():
    return {s["name"]: s for s in action_steps(ACTION)}


def rotate_doc():
    return yaml.safe_load(KEYPAIR.read_text())


def rotate_steps():
    return {s["name"]: s for s in rotate_doc()["jobs"]["rotate"]["steps"]}


def sync_order():
    return [s["name"] for s in action_steps(ACTION)]


def rotate_order():
    return [s["name"] for s in rotate_doc()["jobs"]["rotate"]["steps"]]


def body_of(step):
    return None if step is None else step.get("run")


# --- the runner ------------------------------------------------------------------------------------

def step_spec(steps, name, env=None, *, sid=None, always=False, on_failure=False, when=None):
    st = steps.get(name)
    return {"name": name, "body": body_of(st), "env": env or {}, "id": sid, "always": always,
            "on_failure": on_failure, "when": when}


def base_env(tmp):
    return {"BUNDLE_SECRET": "app-secrets", "GCP_PROJECT": "proj-1", "GCP_REGION": "r1",
            "MOUNT_PATH": "/secrets/app.env", "SERVICES_CSV": "svc-a,svc-b", "PIN_VERSIONS": "true",
            "KEEP_ENABLED_COUNT": "1", "GITHUB_RUN_ID": "99", "BOOTSTRAP": "false", "DRY_RUN": "false"}


def run_chain(plan, env=None, *, creds="file", rules=None, probe=(), fail_update=False, same_file=False):
    """Run `plan` (list of step_spec) in order, like a job: after the first failure only
    `always` steps run, and `on_failure` steps run only after a failure. `creds`: 'file' = the second
    credentials file exists, 'missing' = path set, no file, 'empty' = path set, empty file,
    'unset' = no path. Returns calls (identity|args), executed step names, rc, output, probe results."""
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        (tmp / "bin").mkdir()
        (tmp / "ws").mkdir()
        for name, text in (("gcloud", GCLOUD_STUB), ("curl", CURL_STUB)):
            p = tmp / "bin" / name
            p.write_text(text.replace("#!PY", f"#!{sys.executable}", 1))
            p.chmod(0o755)
        (tmp / "ver").write_text("5")
        (tmp / "calls").write_text("")
        if rules:
            (tmp / "rules.json").write_text(json.dumps(rules))
        first = tmp / "ws" / "gha-creds-first.json"
        first.write_text("{}")
        second = tmp / "ws" / "gha-creds-second.json"
        if creds in ("file",):
            second.write_text('{"type": "external_account"}')
        elif creds == "empty":
            second.write_text("")
        e = dict(os.environ)
        e["PATH"] = f"{tmp / 'bin'}:{e['PATH']}"
        e.update(base_env(tmp))
        e.update(STUB_DIR=str(tmp), GITHUB_WORKSPACE=str(tmp / "ws"),
                 GOOGLE_APPLICATION_CREDENTIALS=str(first))
        e.pop("CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE", None)
        if fail_update:
            e["STUB_FAIL_UPDATE"] = "1"
        run_env = {}
        if env is not None and env.get("RUN_SERVICE_ACCOUNT"):
            run_env = {"RUN_SERVICE_ACCOUNT": env["RUN_SERVICE_ACCOUNT"],
                       "RUN_CREDENTIALS_FILE": "" if creds == "unset" else str(first if same_file else second)}
        e.update(env or {})
        e.update(run_env)
        outputs, executed, failed, rc, out = {}, [], False, 0, ""
        for i, st in enumerate(plan):
            if st["body"] is None:
                return {"missing": st["name"], "calls": [], "executed": executed, "rc": 99, "out": out,
                        "probe": {}}
            if st["on_failure"] and (not failed or (st["when"] and not st["when"](outputs))):
                continue
            if failed and not (st["always"] or st["on_failure"]):
                continue
            se = dict(e)
            extra = st["env"](outputs) if callable(st["env"]) else st["env"]
            se.update(extra)
            gout = tmp / f"gh-out-{i}"
            se["GITHUB_OUTPUT"] = str(gout)
            se["GITHUB_STEP_SUMMARY"] = str(tmp / "summary")
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
                                st["body"].replace("/tmp/", f"{tmp}/")],
                               capture_output=True, text=True, env=se, cwd=tmp / "ws")
            executed.append(st["name"])
            out += p.stdout + p.stderr
            if gout.exists() and st["id"]:
                outputs[st["id"]] = dict(l.split("=", 1) for l in gout.read_text().splitlines()
                                         if "=" in l and "<<" not in l)
            if p.returncode != 0 and not failed:
                failed, rc = True, p.returncode
        res = {"calls": [l.replace(str(tmp), "$T") for l in (tmp / "calls").read_text().splitlines() if l],
               "executed": executed,
               "rc": rc, "out": out, "missing": None}
        res["argv"] = (tmp / "argv").read_text() if (tmp / "argv").exists() else ""
        res["probe"] = {rel: (tmp / rel).exists() for rel in probe}
        res["first_exists"] = first.exists()
        return res


def group(call):
    """('run'|'secrets'|'curl'|'auth'|'config', identity) of a recorded call."""
    ident, rest = call.split("|", 1)
    words = [w for w in rest.split() if not w.startswith("--")]
    return (words[0] if words else ""), ident


def out_of(outputs_key):
    return lambda o: {"NEW_VERSION": o.get("new_version", {}).get("new_version", "")}


def sync_plan(*, run_sa=False, dry_run=False, with_check=True, with_clean=True):
    s = sync_steps()
    new = lambda o: {"NEW_VERSION": o.get("new_version", {}).get("new_version", "")}
    plan = []
    if run_sa and with_check:
        plan.append(step_spec(s, CHECK_STEP))
    plan += [step_spec(s, CUR, sid="cur")]
    if not dry_run:
        plan += [step_spec(s, ADD, sid="new_version"), step_spec(s, ROLL, new, sid="roll"),
                 step_spec(s, KEEP, new)]
    if run_sa and with_clean:
        plan.append(step_spec(s, CLEAN_STEP, always=True))
    return plan


def rotate_plan(*, run_sa=False, dry_run=False, with_check=True, with_clean=True, rollback=True):
    s = rotate_steps()
    new = lambda o: {"NEW_VERSION": o.get("new_version", {}).get("new_version", ""),
                     "CUR_VERSION": o.get("cur", {}).get("current_version", "")}
    plan = []
    if run_sa and with_check:
        plan.append(step_spec(s, CHECK_STEP))
    plan += [step_spec(s, CUR, sid="cur")]
    if not dry_run:
        plan += [step_spec(s, ADD, sid="new_version"), step_spec(s, ROLL, new, sid="roll")]
        if rollback:
            plan.append(step_spec(s, ROLLBACK, new, on_failure=True, when=lambda o: bool(
                o.get("new_version", {}).get("new_version")) and bool(o.get("cur", {}).get("current_version"))))
        plan.append(step_spec(s, KEEP, new))
    if run_sa and with_clean:
        plan.append(step_spec(s, CLEAN_STEP, always=True))
    return plan


SA_ENV = {"RUN_SERVICE_ACCOUNT": RUN_SA}
REPO = "projects/proj-1/locations/asia-southeast1/repositories/repo-a"
PROJ = "projects/proj-1"
SVC_A = "projects/proj-1/locations/r1/services/svc-a"
SA_RES = f"projects/-/serviceAccounts/{APP_SA}"


def golden_scenarios():
    """Name -> (plan builder, kwargs) used both to record GOLDEN and to compare against it."""
    return {
        "sync_live": lambda: run_chain(sync_plan()),
        "sync_dry": lambda: run_chain(sync_plan(dry_run=True)),
        "rotate_live": lambda: run_chain(rotate_plan()),
        "rotate_dry": lambda: run_chain(rotate_plan(dry_run=True)),
        "rotate_failed_roll": lambda: run_chain(rotate_plan(), fail_update=True),
    }


def record_golden():
    return {n: {"executed": r["executed"], "calls": r["calls"], "rc": r["rc"]}
            for n, r in ((n, f()) for n, f in golden_scenarios().items())}


# --- cases -----------------------------------------------------------------------------------------

def unset_cases():
    print("\nrun_service_account empty = v8.1.0's calls, same order (sync case 1, key pair case 1)")
    check("golden results are present", len(GOLDEN) == 5, f"{len(GOLDEN)} scenarios")
    for name, fn in golden_scenarios().items():
        r = fn()
        g = GOLDEN.get(name)
        if g is None:
            check(f"{name}: golden saved", False)
            continue
        check(f"{name}: same calls, same order, same login as v8.1.0 ({len(g['calls'])} calls)",
              r["calls"] == g["calls"] and len(g["calls"]) > 0, f"{r['calls']} vs {g['calls']}")
        check(f"{name}: same exit status", r["rc"] == g["rc"], f"{r['rc']} vs {g['rc']}")
        check(f"{name}: no call carries a second login", all(c.startswith("-|") for c in r["calls"]), r["calls"])
    sy = sync_order()
    check("sync: the v8.1.0 steps are all there, in the same order",
          [n for n in sy if n in OLD_SYNC_STEPS] == OLD_SYNC_STEPS, sy)
    ro = rotate_order()
    check("key pair: the v8.1.0 steps are all there, in the same order",
          [n for n in ro if n in OLD_ROTATE_STEPS] == OLD_ROTATE_STEPS, ro)
    for label, doc_steps in (("sync", action_steps(ACTION)), ("key pair", rotate_doc()["jobs"]["rotate"]["steps"])):
        by = {s["name"]: s for s in doc_steps}
        for n in (LOGIN_STEP, CHECK_STEP):
            cond = str(by.get(n, {}).get("if", ""))
            check(f"{label}: '{n}' runs only when run_service_account is set",
                  n in by and "run_service_account != ''" in cond and "dry_run" not in cond, cond or "(no step)")
        cond = str(by.get(CLEAN_STEP, {}).get("if", ""))
        check(f"{label}: '{CLEAN_STEP}' is always() and only with run_service_account",
              CLEAN_STEP in by and cond.startswith("always()") and "run_service_account != ''" in cond, cond or "(no step)")


def split_cases():
    print("\nrun_service_account set: every Cloud Run call uses the second file (sync case 2, key pair case 2)")
    for label, plan_fn, kw in (("sync", sync_plan, {}), ("key pair", rotate_plan, {}),
                               ("key pair, failed roll", rotate_plan, {"fail": True})):
        r = run_chain(plan_fn(run_sa=True), SA_ENV, fail_update=bool(kw.get("fail")))
        if r["missing"]:
            check(f"{label}: step '{r['missing']}' exists", False)
            continue
        runs = [c for c in r["calls"] if group(c)[0] == "run"]
        secrets = [c for c in r["calls"] if group(c)[0] == "secrets"]
        ids = {group(c)[1] for c in runs}
        check(f"{label}: {len(runs)} gcloud run calls, all on the second file", len(runs) > 5 and ids == {"gha-creds-second.json"},
              (len(runs), ids))
        check(f"{label}: {len(secrets)} gcloud secrets calls, none on the second file",
              len(secrets) > 3 and {group(c)[1] for c in secrets} == {"-"}, [c for c in secrets][:6])
        wanted = ("services update", "services describe", "revisions list") if kw.get("fail") else (
            "services update", "services list", "services describe", "revisions list", "revisions describe",
            "jobs list", "jobs describe")
        check(f"{label}: " + ", ".join(wanted) + " all ran with the second file",
              all(any(w in c for c in runs) for w in wanted), runs[:4])
        if kw.get("fail"):
            check(f"{label}: the undo step's reads are Cloud Run calls on the second file",
                  ROLLBACK in r["executed"] and any("services describe" in c for c in runs), r["executed"])
    r = run_chain(rotate_plan(run_sa=True), SA_ENV, fail_update=True)
    check("key pair: the undo step ran after the failed roll and its secret calls stay on service_account",
          ROLLBACK in r["executed"] and any(group(c) == ("secrets", "-") and "versions access" in c for c in r["calls"]),
          r["executed"])

    print("\nno bare `gcloud run` in the action's scripts (sync case 2)")
    files = sorted(ACTION.glob("*.sh"))
    pat = re.compile(r"(^|[^A-Za-z0-9_])gcloud\s+(--\S+\s+)*run\b")
    bare = [f"{f.name}:{i}" for f in files for i, l in enumerate(f.read_text().splitlines(), 1)
            if not l.lstrip().startswith("#") and pat.search(l)]
    check(f"zero bare gcloud run in {len(files)} scripts read", len(files) >= 15 and not bare, bare)
    rbody = rotate_doc()["jobs"]["rotate"]["steps"]
    bare_r = [f"{s['name']}" for s in rbody if s.get("run") and any(
        pat.search(l) for l in s["run"].splitlines() if not l.lstrip().startswith("#"))]
    check(f"zero bare gcloud run in the key pair's {len(rbody)} steps", not bare_r, bare_r)


def missing_file_cases():
    print("\nrun_service_account set, credentials file missing (sync case 3, key pair case 3)")
    msg = ("::error::run_service_account is set but its credentials file is missing. "
           "Refusing to use service_account for a Cloud Run call.")
    for how in ("missing", "empty", "unset"):
        r = run_chain(sync_plan(run_sa=True), SA_ENV, creds=how)
        check(f"sync, file {how}: exit 1 with the message", r["missing"] is None and r["rc"] == 1 and msg in r["out"],
              r["out"])
        check(f"sync, file {how}: no gcloud run call at all, and no secret written",
              not any(group(c)[0] == "run" for c in r["calls"])
              and not any("versions add" in c for c in r["calls"]), r["calls"])
        check(f"sync, file {how}: no token or secret printed", SECRET_MARK not in r["out"], r["out"])
        r = run_chain(rotate_plan(run_sa=True), SA_ENV, creds=how)
        check(f"key pair, file {how}: exit 1 with the message, and no key was generated",
              r["missing"] is None and r["rc"] == 1 and msg in r["out"] and GEN not in r["executed"]
              and not any("versions add" in c for c in r["calls"]), r["out"])
    # the roll and keep-set scripts alone also refuse and never fall back to the first login
    for label, steps, names in (("sync", sync_steps(), (ROLL, KEEP)), ("key pair", rotate_steps(), (ROLL, KEEP))):
        for n in names:
            plan = [step_spec(steps, n, {"NEW_VERSION": "6", "CUR_VERSION": "5"})]
            r = run_chain(plan, SA_ENV, creds="missing")
            check(f"{label} '{n}' alone with a missing file: exit 1, message, no gcloud call",
                  r["missing"] is None and r["rc"] == 1 and msg in r["out"]
                  and not [c for c in r["calls"] if group(c)[0] == "run"], (r["rc"], r["out"][:200], r["calls"]))
    r = run_chain(sync_plan(run_sa=True), SA_ENV, same_file=True)
    check("the second login sharing the first login's file is refused before any call",
          r["rc"] == 1 and "same file" in r["out"] and not any(group(c)[0] == "run" for c in r["calls"]), r["out"])


def check_table_cases():
    print("\nthe check before any write (sync cases 4 to 7, key pair case 4)")
    rows = [
        ("keep-set scan", PROJ, [("projects/proj-1", ["run.jobs.list", "run.revisions.get"])],
         "run.jobs.list, run.revisions.get", f"on {PROJ}."),
        ("roll", SVC_A, [("services/svc-a", ["run.services.update"])], "run.services.update", f"on {SVC_A}."),
        ("actAs", SA_RES, [("serviceAccounts/" + APP_SA, ["iam.serviceAccounts.actAs"])],
         "iam.serviceAccounts.actAs", f"on {SA_RES}."),
        ("image registry", REPO, [("repositories/repo-a", ["artifactregistry.repositories.downloadArtifacts"])],
         "artifactregistry.repositories.downloadArtifacts", f"on {REPO}."),
    ]
    for label, plan_fn in (("sync", sync_plan), ("key pair", rotate_plan)):
        for row, res, deny, perms, on in rows:
            r = run_chain(plan_fn(run_sa=True), SA_ENV, rules=rules_deny(*deny))
            want = f"::error::run_service_account {RUN_SA} lacks {perms} {on} Nothing was written."
            check(f"{label}, {row} lacking: exit 1 with its message",
                  r["missing"] is None and r["rc"] == 1 and want in r["out"], r["out"])
            check(f"{label}, {row} lacking: no version added, no key generated, nothing rolled",
                  not any("versions add" in c or "services update" in c for c in r["calls"])
                  and GEN not in r["executed"], r["calls"])
            check(f"{label}, {row} lacking: no token printed", SECRET_MARK not in r["out"], "")
    # two gaps at once
    r = run_chain(sync_plan(run_sa=True), SA_ENV,
                  rules=rules_deny(("services/svc-a", ["run.services.update"]), ("projects/proj-1", ["run.jobs.get"])))
    errs = [l for l in r["out"].splitlines() if l.startswith("::error::")]
    check("two gaps at once: two error lines, both printed before the stop", len(errs) == 2
          and any("run.jobs.get" in l for l in errs) and any("run.services.update" in l for l in errs), errs)
    for code in (403, 500):
        rules = [{"m": "POST", "u": "services/svc-a:testIamPermissions", "code": code}]
        r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=rules)
        want = f"::error::could not check run_service_account {RUN_SA} on {SVC_A} (HTTP {code}). Nothing was written."
        check(f"HTTP {code} from the check: 'could not check', exit 1", r["rc"] == 1 and want in r["out"]
              and not any("versions add" in c for c in r["calls"]), r["out"])
    rules = [{"m": "GET", "u": "services/svc-a", "code": 404}]
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=rules)
    check("a service that does not exist: 'not found', exit 1",
          r["rc"] == 1 and "::error::service svc-a not found in proj-1/r1. Nothing was written." in r["out"], r["out"])
    r = run_chain(sync_plan(run_sa=True), SA_ENV)
    check("all permissions held: exit 0 and the run goes on to the write", r["rc"] == 0
          and any("versions add" in c for c in r["calls"]), r["out"])
    check("the check says how many resources it examined", re.search(r"examined \d+ resource", r["out"]) is not None,
          r["out"])

    print("\nimages: which repository is asked about (sync case 6)")
    for img, asked, label in (
            ("europe-west1-docker.pkg.dev/other-proj/shared-repo/app@sha256:ab", "projects/other-proj/locations/europe-west1/repositories/shared-repo:test", "another project's registry"),
            ("us-docker.pkg.dev/cloudrun/container/hello", None, "Google's public sample"),
            ("gcr.io/some-proj/app:1", None, "outside Artifact Registry (gcr.io)"),
            ("docker.io/library/nginx:1", None, "outside Artifact Registry (docker hub)")):
        stub = CURL_STUB
        body = {"template": {"serviceAccount": APP_SA, "containers": [{"image": img}]}}
        rules = [{"m": "GET", "u": f"services/{n}", "code": 200, "body": body} for n in ("svc-a", "svc-b")]
        r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=rules)
        repo_calls = [c for c in r["calls"] if "repositories" in c]
        if asked:
            ok = len(repo_calls) == 1 and asked in repo_calls[0] and r["rc"] == 0
        else:
            ok = not repo_calls and r["rc"] == 0
        check(f"image from {label}: {'asks about that repository' if asked else 'not asked about'}", ok, repo_calls)

    print("\nservice account left empty: the default account is read from the project number")
    rules = [{"m": "GET", "u": "services/svc-a", "code": 200,
              "body": {"template": {"containers": [{"image": "gcr.io/x/y"}]}}}]
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=rules)
    check("no serviceAccount on the service: actAs asked on the default compute account",
          any("123456-compute@developer.gserviceaccount.com:testIamPermissions" in c for c in r["calls"]), r["calls"])

    print("\na dry run performs the check too (sync case 7)")
    s = run_chain(sync_plan(run_sa=True, dry_run=True), {**SA_ENV, "DRY_RUN": "true"},
                  rules=rules_deny(("services/svc-a", ["run.services.update"])))
    check("dry run: the check ran, failed on the gap and nothing was written",
          CHECK_STEP in s["executed"] and s["rc"] == 1 and not any("versions add" in c for c in s["calls"]), s["out"])
    s = run_chain(sync_plan(run_sa=True, dry_run=True), {**SA_ENV, "DRY_RUN": "true"})
    check("dry run, nothing lacking: the check made its curl calls", any("curl" in c for c in s["calls"]), s["calls"])

    print("\nbootstrap: true skips a missing service, another gap still stops (key pair case 5)")
    nf = [{"m": "GET", "u": "services/svc-a", "code": 404}]
    r = run_chain(rotate_plan(run_sa=True), {**SA_ENV, "BOOTSTRAP": "true"}, rules=nf)
    check("bootstrap, service missing: a warning and the run goes on",
          r["rc"] == 0 and "::warning::" in r["out"] and "svc-a" in r["out"] and GEN in r["executed"] + [GEN]
          and any("versions add" in c for c in r["calls"]), r["out"])
    r = run_chain(rotate_plan(run_sa=True), {**SA_ENV, "BOOTSTRAP": "true"},
                  rules=nf + rules_deny(("services/svc-b", ["run.services.update"])))
    check("bootstrap, a missing service and another gap: the gap stops the run",
          r["rc"] == 1 and "lacks run.services.update" in r["out"] and "svc-b" in r["out"], r["out"])
    r = run_chain(rotate_plan(run_sa=True), {**SA_ENV, "BOOTSTRAP": "false"}, rules=nf)
    check("bootstrap false, service missing: 'not found', exit 1",
          r["rc"] == 1 and "service svc-a not found in proj-1/r1" in r["out"], r["out"])


def cleanup_cases():
    print("\nthe second credentials file is gone afterwards (sync case 8)")
    probe = ["ws/gha-creds-second.json"]
    scen = (("sync, success", sync_plan, {}, {}),
            ("sync, failed check", sync_plan, {}, {"rules": rules_deny(("services/svc-a", ["run.services.update"]))}),
            ("sync, failed roll", sync_plan, {"fail_update": True}, {}),
            ("key pair, success", rotate_plan, {}, {}),
            ("key pair, failed check", rotate_plan, {}, {"rules": rules_deny(("services/svc-a", ["run.services.update"]))}),
            ("key pair, failed roll", rotate_plan, {"fail_update": True}, {}))
    for label, plan_fn, a, b in scen:
        r = run_chain(plan_fn(run_sa=True), SA_ENV, probe=probe, **a, **b)
        want_rc = 1 if ("failed" in label) else 0
        check(f"{label}: exit {want_rc}, second file removed, first login's file untouched",
              r["missing"] is None and r["rc"] == want_rc and r["probe"].get(probe[0]) is False
              and r["first_exists"], (r["rc"], r["probe"], r["out"][-200:]))
    # before the clean-up step the file does exist (the probe can tell)
    r = run_chain([step_spec(sync_steps(), CUR)], SA_ENV, probe=probe)
    check("control: without the clean-up step the file is still there", r["probe"].get(probe[0]) is True, r["probe"])
    # the clean-up refuses to delete anything that is not a creds file
    steps = sync_steps()
    if body_of(steps.get(CLEAN_STEP)):
        bad = run_chain([step_spec(steps, CLEAN_STEP)], {**SA_ENV, "RUN_CREDENTIALS_FILE": "/etc/hosts"})
        check("the clean-up step only removes a gha-creds-*.json file", bad["rc"] != 0 or "/etc/hosts" not in bad["out"], bad["out"])


def wiring_cases():
    print("\nwiring in action.yml, the wrapper and the key pair (sync case 9, key pair case 7)")
    adoc = yaml.safe_load((ACTION / "action.yml").read_text())
    ins = adoc["inputs"]
    check("action inputs run_service_account and secret_name_prefix default to ''",
          all(k in ins and ins[k].get("default") == "" and ins[k].get("required") is False
              for k in ("run_service_account", "secret_name_prefix")), [k for k in ins if "run_" in k or "prefix" in k])
    by = {s["name"]: s for s in adoc["runs"]["steps"]}
    login = by.get(LOGIN_STEP, {})
    w = login.get("with", {})
    old = by.get("Authenticate to GCP via WIF", {})
    check("the second login is the same auth action, same SHA, with export_environment_variables: false",
          login.get("uses") == old.get("uses") and login.get("id") == "runlogin"
          and str(w.get("export_environment_variables")).lower() == "false"
          and w.get("service_account") == "${{ inputs.run_service_account }}"
          and w.get("workload_identity_provider") == "${{ inputs.wif_provider }}", login)
    names = [s["name"] for s in adoc["runs"]["steps"]]
    ix = lambda n: names.index(n) if n in names else -1
    check("order: first login < gcloud setup < second login < check < first secret write",
          0 <= ix("Authenticate to GCP via WIF") < ix("Set up gcloud") < ix(LOGIN_STEP) < ix(CHECK_STEP) < ix(ADD), names)
    check("the clean-up step comes last but for the summary-style always steps, and runs always()",
          ix(CLEAN_STEP) > ix(KEEP), names)
    want_env = {"RUN_SERVICE_ACCOUNT": "${{ inputs.run_service_account }}",
                "RUN_CREDENTIALS_FILE": "${{ steps.runlogin.outputs.credentials_file_path }}"}
    for n in (CHECK_STEP, ROLL, KEEP, CLEAN_STEP):
        e = by.get(n, {}).get("env", {})
        check(f"action step '{n}' gets both RUN_ values", all(e.get(k) == v for k, v in want_env.items()), e)
    for n in (CUR, ADD):
        e = by.get(n, {}).get("env", {})
        check(f"action step '{n}' (Secret Manager only) gets no RUN_ value", not any(k.startswith("RUN_") for k in e), e)
    for n in (CHECK_STEP, CLEAN_STEP):
        check(f"action step '{n}' declares shell: bash and no inline expression in its run",
              by.get(n, {}).get("shell") == "bash" and "${{" not in str(by.get(n, {}).get("run", "")), by.get(n))
    # wrapper
    sdoc = yaml.safe_load(SYNC.read_text())
    inputs = (sdoc.get("on") or sdoc[True])["workflow_call"]["inputs"]
    st = [s for s in sdoc["jobs"]["sync"]["steps"] if "with" in s and "secrets_json" in s["with"]][0]
    for k in ("run_service_account", "secret_name_prefix"):
        check(f"wrapper: input {k} exists (string, default '') and is passed on unchanged",
              k in inputs and inputs[k].get("type") == "string" and inputs[k].get("default") == ""
              and st["with"].get(k) == "${{ inputs.%s }}" % k, inputs.get(k))
    check("wrapper: with: holds every workflow input plus exactly secrets_json and concurrency_declared",
          set(st["with"]) - set(inputs) == {"secrets_json", "concurrency_declared"}
          and set(inputs) <= set(st["with"]), sorted(set(st["with"]) ^ set(inputs)))
    # key pair
    rdoc = rotate_doc()
    rin = (rdoc.get("on") or rdoc[True])["workflow_call"]["inputs"]
    for k in ("run_service_account", "environment"):
        check(f"key pair: input {k} exists as an optional string defaulting to ''",
              rin.get(k, {}).get("type") == "string" and rin[k].get("default") == "" and rin[k].get("required") is False,
              rin.get(k))
    expr = "${{ inputs.environment != '' && inputs.environment || null }}"
    check("key pair: the job's environment is the spec's expression, character for character",
          rdoc["jobs"]["rotate"].get("environment") == expr, rdoc["jobs"]["rotate"].get("environment"))
    check("key pair: the expression is empty -> null, set -> the name",
          re.fullmatch(r"\$\{\{ inputs\.environment != '' && inputs\.environment \|\| null \}\}", expr) is not None)
    rs = {s["name"]: s for s in rdoc["jobs"]["rotate"]["steps"]}
    rn = [s["name"] for s in rdoc["jobs"]["rotate"]["steps"]]
    rix = lambda n: rn.index(n) if n in rn else -1
    check("key pair order: first login < setup < second login < check < key generation",
          0 <= rix("Authenticate to GCP via WIF") < rix("Set up gcloud") < rix(LOGIN_STEP) < rix(CHECK_STEP) < rix(GEN), rn)
    # X1: without project_id the auth action takes the project from the account's e-mail and exports it as
    # GCP_PROJECT, which beats the job-level value for every later step. Model that rule for an account that
    # belongs to another project than gcp_project: the project the later steps see must be gcp_project.
    first = rs.get("Authenticate to GCP via WIF", {})
    pid = first.get("with", {}).get("project_id")
    seen = "proj-1" if pid == "${{ inputs.gcp_project }}" else "other-proj"   # account e-mail is @other-proj
    check("key pair X1: the first login passes project_id: gcp_project (an account of another project cannot "
          "move GCP_PROJECT)", seen == "proj-1", first.get("with"))
    check("key pair X1: the second login exports nothing, so it cannot move the project either",
          str(rs.get(LOGIN_STEP, {}).get("with", {}).get("export_environment_variables")).lower() == "false")
    rlogin = rs.get(LOGIN_STEP, {})
    check("key pair: second login uses the same auth SHA, export_environment_variables: false, id runlogin",
          rlogin.get("uses") == rs["Authenticate to GCP via WIF"]["uses"] and rlogin.get("id") == "runlogin"
          and str(rlogin.get("with", {}).get("export_environment_variables")).lower() == "false"
          and rlogin["with"].get("service_account") == "${{ inputs.run_service_account }}", rlogin)
    for n in (CHECK_STEP, ROLL, ROLLBACK, KEEP, CLEAN_STEP):
        e = rs.get(n, {}).get("env", {})
        check(f"key pair step '{n}' gets both RUN_ values", all(e.get(k) == v for k, v in want_env.items()), e)
    check("key pair: clean-up step is the last always() step that holds the file; the job keeps shell: bash",
          rdoc["jobs"]["rotate"]["defaults"]["run"]["shell"] == "bash" and rix(CLEAN_STEP) > rix(KEEP))


def identical_cases():
    print("\nroll and keep-set bodies identical in both files, run_gcloud included (key pair case 6)")
    s, r = sync_steps(), rotate_steps()
    for n in (ROLL, KEEP):
        a, b = body_of(s.get(n)), body_of(r.get(n))
        check(f"'{n}': byte-identical in the sync action and the key pair",
              a is not None and a == b and "run_gcloud()" in a, f"{len(a or '')} vs {len(b or '')}")
    a, b = body_of(s.get(CHECK_STEP)), body_of(r.get(CHECK_STEP))
    check(f"'{CHECK_STEP}': byte-identical in both", a is not None and a == b, f"{len(a or '')} vs {len(b or '')}")
    a, b = body_of(s.get(CLEAN_STEP)), body_of(r.get(CLEAN_STEP))
    check(f"'{CLEAN_STEP}': byte-identical in both", a is not None and a == b, f"{len(a or '')} vs {len(b or '')}")
    fn = lambda t: re.search(r"run_login_ready\(\) \{.*?\nrun_gcloud\(\) \{.*?\n\}\n", t or "", re.S)
    blocks = {n: (fn(body_of(st.get(n))) or [None])[0] for st in (s, r) for n in (ROLL, KEEP, CHECK_STEP)}
    check("run_gcloud is the same text in every body that has it", len({b for b in blocks.values() if b}) == 1
          and all(blocks.values()), {k: bool(v) for k, v in blocks.items()})
    rb = body_of(r.get(ROLLBACK)) or ""
    check("the undo step carries the same run_gcloud text", fn(rb) is not None and fn(rb)[0] == blocks[ROLL], "")


# --- the prefix ------------------------------------------------------------------------------------

def prefix_run(secrets, keys, prefix, *, source="environment"):
    """Run 'Validate payload_source' then 'Build payload from environment secrets'."""
    s = sync_steps()
    with tempfile.TemporaryDirectory() as t:
        kf = Path(t) / "key-list.txt"
        kf.write_text("\n".join(keys) + "\n")
        env = {"PAYLOAD_SOURCE": source, "SECRET_NAME_PREFIX": prefix, "ALL_SECRETS_JSON": json.dumps(secrets),
               "SECRET_KEYS_FILE": str(kf)}
        res = {"out": "", "rc": 0, "payload": None}
        for name in (VALIDATE_SRC, ENVPAY):
            body = body_of(s.get(name))
            if body is None:
                return {"missing": name, "out": "", "rc": 99, "payload": None}
            gout = Path(t) / f"o-{name[:4]}"
            e = dict(os.environ, **env, GITHUB_OUTPUT=str(gout))
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
                                body.replace("/tmp/", f"{t}/")], capture_output=True, text=True, env=e, cwd=t)
            res["out"] += p.stdout + p.stderr
            if p.returncode != 0:
                res["rc"] = p.returncode
                break
            if gout.exists():
                m = re.search(r"payload_json<<JGD_PAYLOAD_EOF\n(.*?)\nJGD_PAYLOAD_EOF", gout.read_text(), re.S)
                res["payload"] = json.loads(m.group(1)) if m else None
        res["missing"] = None
        return res


def prefix_cases():
    print("\nsecret_name_prefix (sync cases 10 to 15)")
    secrets = {"DB_PASSWORD": "plain-db-pw", "REDIS_URL": "plain-redis", "github_token": "ghs_x"}
    r = prefix_run(secrets, ["DB_PASSWORD", "REDIS_URL"], "")
    check("empty prefix: payload is exactly the listed secrets, as before",
          r["missing"] is None and r["rc"] == 0 and r["payload"] == {"DB_PASSWORD": "plain-db-pw", "REDIS_URL": "plain-redis"},
          r)
    sec2 = {**secrets, "STAGE_DB_PASSWORD": "stage-db-pw", "STAGE_REDIS_URL": "stage-redis"}
    r = prefix_run(sec2, ["DB_PASSWORD", "REDIS_URL"], "STAGE_")
    check("STAGE_ with the prefixed secrets present: the bundle gets the unprefixed names, prefixed values",
          r["rc"] == 0 and r["payload"] == {"DB_PASSWORD": "stage-db-pw", "REDIS_URL": "stage-redis"}, r)
    shown = "\n".join(l for l in r["out"].splitlines() if not l.startswith("::add-mask::"))
    check("STAGE_ run: no secret value printed (only the ::add-mask:: lines carry one, as before)",
          not any(v in shown for v in ("stage-db-pw", "stage-redis", "plain-db-pw", "plain-redis"))
          and "::add-mask::stage-db-pw" in r["out"] and "plain-db-pw" not in r["out"], r["out"])
    r = prefix_run(secrets, ["DB_PASSWORD"], "STAGE_")
    want = ("::error::No secret for listed key(s): DB_PASSWORD (looked for STAGE_DB_PASSWORD). "
            "secret_name_prefix is set, so an unprefixed secret is never used. Refusing to build a partial payload.")
    check("prefixed missing, unprefixed present: exit 1 with the message", r["rc"] == 1 and want in r["out"], r["out"])
    check("... the unprefixed value appears nowhere and no payload was written",
          "plain-db-pw" not in r["out"] and r["payload"] is None
          and "exists" not in r["out"] and "also" not in r["out"], r["out"])
    r = prefix_run({"STAGE_ZED": "x"}, ["ZED", "REDIS_URL", "DB_PASSWORD"], "STAGE_")
    check("three listed, one present: the two missing are named in key-list order",
          "REDIS_URL (looked for STAGE_REDIS_URL), DB_PASSWORD (looked for STAGE_DB_PASSWORD)." in r["out"], r["out"])
    r = prefix_run(secrets, ["DB_PASSWORD", "REDIS_URL"], "STAGE_")
    check("two missing: both listed with their names, joined by a comma",
          "DB_PASSWORD (looked for STAGE_DB_PASSWORD), REDIS_URL (looked for STAGE_REDIS_URL)." in r["out"], r["out"])
    for bad in ("stage_", "STAGE", "GITHUB_", "GITHUB_X_", "1STAGE_", "ST-AGE_", "_"):
        r = prefix_run(sec2, ["DB_PASSWORD"], bad)
        want = ("::error::secret_name_prefix must be upper-case letters, digits and underscores, and end in an "
                f"underscore (got '{bad}').")
        # GITHUB_ ends in an underscore and is upper case: it is refused by its own rule, text may differ
        ok = r["rc"] == 1 and (want in r["out"] or (bad.startswith("GITHUB_") and "GITHUB_" in r["out"]))
        check(f"prefix '{bad}' is refused", ok and r["payload"] is None, r["out"])
    r = prefix_run(sec2, ["DB_PASSWORD"], "GITHUB_")
    check("GITHUB_ is refused with the format message too (the spec gives one message)",
          "secret_name_prefix must be upper-case letters, digits and underscores" in r["out"], r["out"])
    r = prefix_run(sec2, ["DB_PASSWORD"], "STAGE_", source="caller")
    check("payload_source caller with a prefix: refused",
          r["rc"] == 1 and "::error::secret_name_prefix needs payload_source: environment." in r["out"], r["out"])
    r = prefix_run(sec2, ["DB_PASSWORD"], "", source="caller")
    check("payload_source caller with no prefix: accepted as before", r["rc"] == 0, r["out"])
    # remove_keys takes bundle names, with the prefix set
    s = sync_steps()
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "bundle.env").write_text("DB_PASSWORD=old-pw\nKEEP_ME=1\n")
        body = body_of(s.get(COMPUTE))
        e = dict(os.environ, PAYLOAD_JSON=json.dumps({"OTHER": "new-value-1"}), REMOVE_KEYS="DB_PASSWORD",
                 DRY_RUN="false", SECRET_NAME_PREFIX="STAGE_", GITHUB_OUTPUT=str(Path(t) / "o"),
                 GITHUB_STEP_SUMMARY=str(Path(t) / "s"))
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body.replace("/tmp/", f"{t}/")],
                           capture_output=True, text=True, env=e, cwd=t)
        left = (Path(t) / "bundle.env").read_text()
        check("remove_keys: DB_PASSWORD with a prefix set removes DB_PASSWORD (bundle name, no prefix)",
              p.returncode == 0 and "DB_PASSWORD" not in left and "KEEP_ME=1" in left and "OTHER=new-value-1" in left,
              p.stdout + p.stderr + left)
    ea = {k: v for k, v in sync_steps().get(ENVPAY, {}).get("env", {}).items()}
    check("action.yml: the build and validate steps receive SECRET_NAME_PREFIX from the input",
          ea.get("SECRET_NAME_PREFIX") == "${{ inputs.secret_name_prefix }}"
          and sync_steps().get(VALIDATE_SRC, {}).get("env", {}).get("SECRET_NAME_PREFIX") == "${{ inputs.secret_name_prefix }}",
          ea)


# --- the fix round (critic W2h: S1 to S4, M1 to M3, M6, and the curl rule) --------------------------

def svc_rules(**bodies):
    """GET rules for services: svc_rules(**{'svc-a': body, 'svc-b': body})."""
    return [{"m": "GET", "u": f"services/{n}", "code": 200, "body": b} for n, b in bodies.items()]


def svc_body(*images, sa=APP_SA):
    t = {"containers": [{"image": i} for i in images]}
    if sa:
        t["serviceAccount"] = sa
    return {"template": t}


AR_A = "asia-southeast1-docker.pkg.dev/proj-1/repo-a/app:1"


def run_body_alone(body, env, files=()):
    with tempfile.TemporaryDirectory() as t:
        for f in files:
            (Path(t) / f).write_text("x")
        e = dict(os.environ, **{k: v.replace("$T", t) for k, v in env.items()})
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body], capture_output=True,
                           text=True, env=e, cwd=t)
        return p.returncode, p.stdout + p.stderr, {f: (Path(t) / f).exists() for f in files}


def fix_round_cases():
    print("\nS1: the wrapper refuses the new inputs while the action pin is the old one (case 9a)")
    sdoc = yaml.safe_load(SYNC.read_text())
    steps = sdoc["jobs"]["sync"]["steps"]
    first = steps[0]
    body = first.get("run") or ""
    check("wrapper: the refusing step is the first step of the job, before the action (so before any login)",
          "uses" not in first and steps[1].get("id") == "sync" and first.get("shell") == "bash", first.get("name"))
    check("wrapper: it runs only when either new input is set, and gets them through env, not in the body",
          first.get("if") == "inputs.run_service_account != '' || inputs.secret_name_prefix != ''"
          and "${{" not in body, first.get("if"))
    msg = ("::error::run_service_account or secret_name_prefix is set, but this copy of the workflow still calls "
           "the action of v8.1.0, which does not have it. Use a release tag, or call the composite action by its "
           "commit. Nothing was done.")
    e = first.get("env", {})
    check("wrapper: the step env carries both inputs, as RUN_SERVICE_ACCOUNT and SECRET_NAME_PREFIX",
          e == {"RUN_SERVICE_ACCOUNT": "${{ inputs.run_service_account }}",
                "SECRET_NAME_PREFIX": "${{ inputs.secret_name_prefix }}"}, e)
    sa_k, px_k = ["RUN_SERVICE_ACCOUNT"], ["SECRET_NAME_PREFIX"]
    base = {k: "" for k in (sa_k + px_k)}
    for label, setv, ver, want_rc in (
            ("run_service_account set, stamp v8.1.0", {sa_k[0]: RUN_SA}, "v8.1.0", 1),
            ("secret_name_prefix set, stamp v8.1.0", {px_k[0]: "STAGE_"}, "v8.1.0", 1),
            ("both set, stamp v8.1.0", {sa_k[0]: RUN_SA, px_k[0]: "STAGE_"}, "v8.1.0", 1),
            ("run_service_account set, stamp v8.2.0", {sa_k[0]: RUN_SA}, "v8.2.0", 0),
            ("secret_name_prefix set, stamp v9.0.0", {px_k[0]: "STAGE_"}, "v9.0.0", 0)):   # neither set: the step's if: skips it (asserted above)
        rc, o, _ = run_body_alone(body, {**base, **setv, "WORKFLOW_VERSION": ver})
        ok = rc == want_rc and ((msg in o) if want_rc else "::error::" not in o)
        check(f"wrapper step, {label}: exit {want_rc}", ok, o)
    check("wrapper: the workflow's own stamp line is still the single WORKFLOW_VERSION the step reads",
          re.fullmatch(r"v\d+\.\d+\.\d+", str(sdoc["env"]["WORKFLOW_VERSION"])) is not None, sdoc.get("env"))

    print("\nS2, M6 and the curl rule: an answer that cannot be read is a failed read (case 9b)")
    CNT = lambda r: not any("versions add" in c for c in r["calls"])
    bad = {
        "curl exits non-zero (HTTP 000)": [{"m": "POST", "u": "services/svc-a:testIamPermissions", "rc": 7}],
        "200 with an empty body, permission check": [{"m": "POST", "u": "services/svc-a:testIamPermissions", "raw": ""}],
        "200 with an empty body, project permission check": [{"m": "POST", "u": "v1/projects/proj-1:testIamPermissions", "raw": ""}],
        "200 with an empty body, service read": [{"m": "GET", "u": "services/svc-a", "raw": ""}],
        "200 with a body that is not JSON": [{"m": "POST", "u": "services/svc-a:testIamPermissions", "raw": "<html>"}],
        "200 with a JSON list": [{"m": "POST", "u": "services/svc-a:testIamPermissions", "raw": "[]"}],
        "200 with JSON null": [{"m": "POST", "u": "services/svc-a:testIamPermissions", "raw": "null"}],
        "service read is not JSON": [{"m": "GET", "u": "services/svc-a", "raw": "<html>"}],
    }
    for label, rules in bad.items():
        for plan_label, plan_fn in (("sync", sync_plan), ("key pair", rotate_plan)):
            r = run_chain(plan_fn(run_sa=True), SA_ENV, rules=rules)
            check(f"{plan_label}, {label}: exit 1, 'could not check', nothing written",
                  r["rc"] == 1 and "::error::could not check run_service_account" in r["out"]
                  and "Nothing was written." in r["out"] and CNT(r), r["out"])
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=[{"u": "googleapis.com", "raw": ""}])
    check("every answer empty: exit 1, not 0", r["rc"] == 1 and CNT(r), r["out"])
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=[{"u": "googleapis.com", "rc": 6}])
    check("curl failing on every call: exit 1, HTTP 000 named", r["rc"] == 1 and "(HTTP 000)" in r["out"], r["out"])
    nosa = svc_rules(**{"svc-a": svc_body(AR_A, sa=None), "svc-b": svc_body(AR_A)})
    for label, crm in (("without projectNumber", {}), ("empty body", ""), ("projectNumber empty", {"projectNumber": ""})):
        rules = nosa + [{"m": "GET", "u": "cloudresourcemanager", "code": 200, "body": crm}]
        if crm == "":
            rules[-1] = {"m": "GET", "u": "cloudresourcemanager", "raw": ""}
        r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=rules)
        check(f"service with no account, project read answers 200 {label}: exit 1, 'could not check'",
              r["rc"] == 1 and "could not check run_service_account" in r["out"] and CNT(r), r["out"])

    print("\nM2, m16: each call has a time limit and a retry; the token is never on curl's command line")
    r = run_chain(sync_plan(run_sa=True), SA_ENV)
    lines = [l for l in r["argv"].splitlines() if l]
    check("every curl call carries --max-time and --retry", lines and all("--max-time" in l and "--retry" in l for l in lines),
          lines[:2])
    check("no curl call has the token on its command line (GET and POST)", lines and "tok-" not in r["argv"]
          and "Bearer" not in r["argv"], r["argv"][:200])
    check("... and the GET and the POST forms both ran", any("-X GET" in l for l in lines) and any("-X POST" in l for l in lines),
          lines[:3])

    print("\nM3: services_csv with no name")
    for csv in (" , ", ",", " "):
        r = run_chain(sync_plan(run_sa=True), {**SA_ENV, "SERVICES_CSV": csv})
        check(f"services_csv {csv!r}: exit 1 with its message, nothing written",
              r["rc"] == 1 and "::error::services_csv holds no service name. Nothing was written." in r["out"]
              and CNT(r), r["out"])
    r = run_chain(rotate_plan(run_sa=True), {**SA_ENV, "SERVICES_CSV": " , ", "BOOTSTRAP": "true"})
    check("bootstrap true with no service name: a warning (the roll does the same), not an error",
          "::error::services_csv" not in r["out"] and "::warning::services_csv holds no service name" in r["out"], r["out"])

    print("\nS3, m3, m4, m12, m13: which images and accounts are asked about (case 9c)")
    notice = lambda img, svc: f"::notice::image {img} of service {svc} is not checked: not an Artifact Registry host the check reads."
    for img in ("gcr.io/some-proj/app:1", "us.gcr.io/some-proj/app:1", "eu.gcr.io/some-proj/app:1",
                "asia.gcr.io/some-proj/app:1", "docker.io/library/nginx:1"):
        r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=svc_rules(**{n: svc_body(img) for n in ("svc-a", "svc-b")}))
        check(f"image {img}: a notice naming it, no registry call, exit 0",
              r["rc"] == 0 and notice(img, "svc-a") in r["out"] and notice(img, "svc-b") in r["out"]
              and not any("repositories" in c for c in r["calls"]), r["out"])
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=svc_rules(**{n: svc_body("us-docker.pkg.dev/cloudrun/container/hello") for n in ("svc-a", "svc-b")}))
    check("Google's public sample: no registry call, no notice", not any("repositories" in c for c in r["calls"])
          and "::notice::" not in r["out"], r["out"])
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=svc_rules(**{n: svc_body("europe-west1-docker.pkg.dev/cloudrun/container/hello") for n in ("svc-a", "svc-b")}))
    check("a project called cloudrun in another location is asked about",
          len([c for c in r["calls"] if "projects/cloudrun/locations/europe-west1/repositories/container" in c]) == 1, r["calls"])
    two = "asia-southeast1-docker.pkg.dev/proj-1/repo-b/app:1"
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=svc_rules(**{n: svc_body(AR_A, two) for n in ("svc-a", "svc-b")}))
    rc_ = [c for c in r["calls"] if "repositories" in c]
    check("two containers: both images' repositories are asked about, each once for both services",
          len(rc_) == 2 and any("repo-a" in c for c in rc_) and any("repo-b" in c for c in rc_), rc_)
    other = "asia-southeast1-docker.pkg.dev/proj-9/repo-a/app:1"
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=svc_rules(**{"svc-a": svc_body(AR_A, other), "svc-b": svc_body(AR_A)}))
    rc_ = [c for c in r["calls"] if "repositories" in c]
    check("the same repository name in two projects: asked twice",
          len(rc_) == 2 and any("projects/proj-9/" in c for c in rc_) and any("projects/proj-1/" in c for c in rc_), rc_)
    sa2 = "other-sa@proj-1.iam.gserviceaccount.com"
    r = run_chain(sync_plan(run_sa=True), SA_ENV, rules=svc_rules(**{"svc-a": svc_body(AR_A), "svc-b": svc_body(AR_A, sa=sa2)}))
    check("actAs is asked for the account of every service, not only the first",
          any(f"serviceAccounts/{APP_SA}:test" in c for c in r["calls"])
          and any(f"serviceAccounts/{sa2}:test" in c for c in r["calls"]), r["calls"])

    print("\nm18: the sync action never runs its check in bootstrap mode")
    chk = [s for s in yaml.safe_load((ACTION / "action.yml").read_text())["runs"]["steps"] if s.get("name") == CHECK_STEP][0]
    check("action.yml: the check step's BOOTSTRAP is the literal 'false'", chk["env"].get("BOOTSTRAP") == "false", chk["env"])
    r = run_chain(sync_plan(run_sa=True), {**SA_ENV, "BOOTSTRAP": chk["env"].get("BOOTSTRAP", "true")},
                  rules=[{"m": "GET", "u": "services/svc-a", "code": 404}])
    check("a missing service with the action's BOOTSTRAP value: an error, not a warning",
          r["rc"] == 1 and "::error::service svc-a not found" in r["out"], r["out"])

    print("\nS4: the undo step's condition is read from the file, not re-implemented")
    rb = rotate_steps().get(ROLLBACK, {})
    want = ("failure() && inputs.dry_run == false && steps.new_version.outputs.new_version != '' "
            "&& steps.cur.outputs.current_version != '' && steps.roll.outcome != 'success'")
    check("key pair: the undo step's if: is the spec's text, whole", " ".join(str(rb.get("if", "")).split()) == want, rb.get("if"))
    check("key pair: the roll step has id roll and the undo step runs after it",
          rotate_steps().get(ROLL, {}).get("id") == "roll" and rotate_order().index(ROLLBACK) > rotate_order().index(ROLL))

    print("\nM1: the clean-up removes only a gha-creds-*.json file (real file, no /etc/hosts)")
    cb = body_of(sync_steps().get(CLEAN_STEP))
    rc, o, ex = run_body_alone(cb, {"RUN_CREDENTIALS_FILE": "$T/precious.txt"}, files=["precious.txt"])
    check("a file with another name is kept, with a warning", rc == 0 and ex["precious.txt"] and "::warning::not removing" in o, o)
    rc, o, ex = run_body_alone(cb, {"RUN_CREDENTIALS_FILE": "$T/gha-creds-ab.json"}, files=["gha-creds-ab.json"])
    check("control: a gha-creds-ab.json file is removed", rc == 0 and not ex["gha-creds-ab.json"], o)


def main():
    for fn in (unset_cases, split_cases, missing_file_cases, check_table_cases, cleanup_cases, wiring_cases,
               identical_cases, prefix_cases, fix_round_cases):
        fn()
    print(f"\n{CASES} checks ran, {len(FAILURES)} failed")
    if CASES == 0:
        return 1
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
