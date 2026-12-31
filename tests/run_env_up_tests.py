#!/usr/bin/env python3
"""env-up (docs/env-up.md "Test cases"): the doctor scripts, the verdict script and the workflow
structure.

The check logic lives in scripts under actions/env-up/ (doctor-github.sh, doctor-gcp.sh,
verdict.sh, register_facts.py). Each test runs a script under `bash -eo pipefail` with stub
`gcloud`, `gh`, `curl` and `dig` on PATH. A stub logs every call to a file and answers from a
per-test table (first matching entry wins); tests prepend overrides to a table in which every
prerequisite is present.

Usage:  python3 tests/run_env_up_tests.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
ACT = ROOT / "actions" / "env-up"
WORKFLOW = ROOT / ".github" / "workflows" / "env-up.yml"
CASES = 0
FAILURES = []

STUB = r'''#!__PY__
import json, os, sys
tool = os.path.basename(sys.argv[0])
args = sys.argv[1:]
line = tool + " " + " ".join(args)
body = ""
shown = []
i = 0
while i < len(args):
    if args[i] == "-d" and i + 1 < len(args):
        body = args[i + 1]
        i += 2
        continue
    shown.append(args[i])
    i += 1
with open(os.environ["STUB_LOG"], "a") as f:
    f.write(tool + " " + " ".join(shown) + "\n")
    if body:
        f.write("body " + body + "\n")
line = tool + " " + " ".join(shown)
if os.environ.get("STUB_EAT_STDIN") == "1":
    sys.stdin.read()    # a real CLI may read its stdin: a loop's own list must not be there
# strict gh (V6): only an entry with "x", equal to the whole call, answers; any other call fails
strict = tool == "gh" and os.environ.get("STUB_STRICT_GH") == "1"
for e in json.load(open(os.environ["STUB_TABLE"])):
    if strict:
        hit = e.get("x") == line
    else:
        hit = "m" in e and (e["m"] in line or (e["m"] == "testIamPermissions" and "testIamPermissions" in " ".join(args)))
    if hit:
        out = e.get("out", "")
        if "seq" in e:
            # the n-th match answers seq[n] (the last one from then on): a state that changes per round
            cf = os.environ["STUB_LOG"] + ".cnt" + "".join(c for c in e["m"] if c.isalnum())
            n = int(open(cf).read()) if os.path.exists(cf) else 0
            open(cf, "w").write(str(n + 1))
            out = e["seq"][min(n, len(e["seq"]) - 1)]
        if out.startswith("@ALLOW"):
            asked = json.loads(body)["permissions"]
            drop = out.split("-MINUS:")[1].split(",") if "-MINUS:" in out else []
            out = json.dumps({"permissions": [p for p in asked if p not in drop]})
        sys.stdout.write(out)
        if tool == "curl" and "-w" in args:
            sys.stdout.write("\n%s" % e.get("http", 200))
        sys.stderr.write(e.get("err", ""))
        sys.exit(e.get("rc", 0))
if strict:
    sys.stderr.write("stub gh: unexpected call: %s\n" % line)
    sys.exit(97)
sys.exit(0)
'''

SA = "repo-admin@proj.iam.gserviceaccount.com"
DM = "domain-mapper@proj.iam.gserviceaccount.com"
PERMS_B4 = ("iam.serviceAccounts.create", "run.operations.get")
POLICY = json.dumps({"bindings": [{"role": "roles/iam.serviceAccountUser", "members": [
    "serviceAccount:" + SA,
    "serviceAccount:api-deployer@proj.iam.gserviceaccount.com",
    "serviceAccount:issuer-deployer@proj.iam.gserviceaccount.com"]}]})
MAPPINGS = "auth.stage.example.dev issuer europe-west1\n\n# comment\napi.stage.example.dev api europe-west1\n"


def check(name, ok, detail=""):
    global CASES
    CASES += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        FAILURES.append(name)
        print(f"       {str(detail)[:600]}")


def register(**kw):
    reg = {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce"},
           "repos": [
               {"name": "root", "environments": [{"name": "stage", "branches": ["main"]}]},
               {"name": "api", "environments": [{"name": "stage", "branches": ["main"]}],
                "deploys": [{"cloud_run": "api", "region": "europe-west1", "env_secret": True,
                             "runtime_service_account": "api-run"}]},
               {"name": "ui", "environments": [{"name": "stage", "branches": ["main"]}],
                "deploys": [{"cloud_run": "issuer", "region": "europe-west1",
                             "runtime_service_account": "issuer-run"}]}]}
    for k, v in kw.items():
        reg[k] = v
    return reg


BASE_TABLE = [
    {"m": "gcloud auth print-access-token", "out": "SA-TOKEN\n"},
    {"m": "get-iam-policy", "out": POLICY},
    {"m": "testIamPermissions", "out": "@ALLOW"},
    {"m": "authorizeddomains", "out": json.dumps({"domains": [{"id": "example.dev"}]})},
    {"m": "-t CNAME", "out": "ghs.googlehosted.com.\n"},
    {"m": "deployment-branch-policies", "out": '["main:branch"]\n'},
]

GH_ENV = {
    "GITHUB_REF": "refs/heads/main", "GITHUB_REPOSITORY": "Example-Org/root", "ENV_NAME": "stage",
    "CALLER_ENV": "repo-admin", "PROJECT_NUMBER": "123456789012", "POOL": "github",
    "DOMAIN_MAPPINGS": MAPPINGS, "DM_SA": DM, "CLIENT_ID": "Iv1.abc", "CRED_GITHUB_TOKEN": "",
    "TS_NAME": "login-stage", "TS_DOMAINS": "stage.example.dev", "TS_SECRET_REPO": "api",
    "TS_SITEKEY_REPO": "ui", "TS_SITEKEY_VAR": "STAGE_SITE_KEY", "TS_ACCOUNT": "acct1",
    "REGISTER": "repos.yaml", "REPOS_SRC": str(ROOT),
}
PROVIDER = "projects/123456789012/locations/global/workloadIdentityPools/github/providers/github"
GCP_ENV = {
    "PROJECT_ID": "proj", "SA": SA, "DM_SA": DM, "ENV_NAME": "stage", "REGISTER": "repos.yaml",
    "WIF_OUTCOME": "success", "DM_WIF_OUTCOME": "success", "DM_TOKEN": "DM-TOKEN",
    "POOL": "github", "PROJECT_NUMBER": "123456789012", "DOMAIN_MAPPINGS": MAPPINGS,
    "WORKLOAD_IDENTITY_PROVIDER": PROVIDER,
    "DNS_RESOLVER": "1.1.1.1", "CLIENT_ID": "Iv1.abc", "APP_KEY": "k", "CRED_GITHUB_TOKEN": "",
    "TS_NAME": "login-stage", "CF_TURNSTILE_TOKEN": "t", "TS_ACCOUNT": "acct1",
}
VERDICT_ENV = {"PROJECT_ID": "proj", "REGISTER": "repos.yaml", "ENV_NAME": "stage"}


def run(script, env, overrides=(), reg=None, raw_register=None, deploy_reg=None):
    """Run actions/env-up/<script> with stubs. Returns dict(rc, out, err, log).

    deploy_reg (D3, v6.7.0): a dict is written to repos.deploy.yaml, a str is written raw, False
    leaves the file absent; in all three cases DEPLOY_REGISTER=repos.deploy.yaml. None: no second
    register, DEPLOY_REGISTER unset (the one-register caller)."""
    if deploy_reg is not None:
        env = dict(env, DEPLOY_REGISTER="repos.deploy.yaml")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        py = sys.executable
        for tool in ("gcloud", "gh", "curl", "dig"):
            p = tmp / "bin" / tool
            p.write_text(STUB.replace("__PY__", py))
            p.chmod(0o755)
        (tmp / "table.json").write_text(json.dumps(list(overrides) + BASE_TABLE))
        if raw_register is None:
            (tmp / "repos.yaml").write_text(json.dumps(reg or register()))
        elif raw_register is not False:
            (tmp / "repos.yaml").write_text(raw_register)
        if isinstance(deploy_reg, dict):
            (tmp / "repos.deploy.yaml").write_text(json.dumps(deploy_reg))
        elif isinstance(deploy_reg, str):
            (tmp / "repos.deploy.yaml").write_text(deploy_reg)
        e = dict(os.environ, PATH=f"{tmp}/bin:{Path(sys.executable).parent}:{os.environ['PATH']}", STUB_LOG=str(tmp / "log"),
                 STUB_TABLE=str(tmp / "table.json"), GITHUB_STEP_SUMMARY=str(tmp / "summary"))
        e.update(env)
        s = ACT / script
        if not s.exists():
            return {"rc": 99, "out": "", "err": f"missing {s}", "log": "", "summary": ""}
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", str(s)],
                           capture_output=True, text=True, env=e, cwd=tmp)
        log = (tmp / "log").read_text() if (tmp / "log").exists() else ""
        summ = (tmp / "summary").read_text() if (tmp / "summary").exists() else ""
        return {"rc": p.returncode, "out": p.stdout, "err": p.stderr, "log": log, "summary": summ}


def gh(overrides=(), env=None, **kw):
    return run("doctor-github.sh", dict(GH_ENV, **(env or {})), overrides, **kw)


def gcp(overrides=(), env=None, **kw):
    return run("doctor-gcp.sh", dict(GCP_ENV, **(env or {})), overrides, **kw)


def verdict(overrides=(), env=None, **kw):
    return run("verdict.sh", dict(VERDICT_ENV, **(env or {})), overrides, **kw)


def errors(r):
    return [l for l in (r["out"] + r["err"]).splitlines() if l.startswith("::error::")]


def fails(name, r, check_id, fragment):
    errs = errors(r)
    ok = (r["rc"] == 1 and len(errs) == 1 and f"{check_id} " in errs[0] and fragment in errs[0])
    check(f"{name}: {check_id} fails once with its fix", ok, f"rc={r['rc']} errs={errs} err={r['err']}")
    return errs


def no_writes(log):
    body_less = [l for l in log.splitlines() if not l.startswith("body ")]
    bad = [l for l in body_less
           if re.search(r"\b(create|add-iam-policy-binding|set-iam-policy|set|-X PUT)\b", l)
           or ("-X POST" in l and "testIamPermissions" not in l)]
    return not bad, bad


def nf(n):
    return re.search(r"doctor: (\d+) checks passed", n)


def not_called(log, fragment):
    return fragment not in log


def doctor_cases():
    print("doctor: all present")
    r = gh()
    m = nf(r["out"])
    check("1a doctor-github all present: rc 0, 'doctor: 6 checks passed' (A1-A4, A5a, A5b)",
          r["rc"] == 0 and m and m.group(1) == "6", f"rc={r['rc']} {r['out']} {r['err']}")
    check("1b doctor-github writes nothing", no_writes(r["log"])[0], no_writes(r["log"])[1])
    r = gcp()
    m = nf(r["out"])
    check("1c doctor-gcp all present: rc 0, 'doctor: 11 checks passed'",
          r["rc"] == 0 and m and m.group(1) == "11", f"rc={r['rc']} {r['out']} {r['err']}")
    check("1d doctor-gcp writes nothing (only testIamPermissions POSTs)", no_writes(r["log"])[0],
          no_writes(r["log"])[1])

    print("doctor: one prerequisite missing per check")
    fails("2", gh(env={"GITHUB_REF": "refs/heads/x"}), "A1", "dispatch env-up from `main`")
    for label, env in (("env=repo-admin", {"ENV_NAME": "repo-admin"}),
                       ("env=release", {"ENV_NAME": "release"}),
                       ("env bad chars", {"ENV_NAME": "Stage_1"}),
                       ("project_number letters", {"PROJECT_NUMBER": "12a"}),
                       ("pool too short", {"POOL": "ab"}),
                       ("mapping line with 2 fields", {"DOMAIN_MAPPINGS": "a.example.dev issuer"}),
                       ("mappings without DM", {"DM_SA": ""}),
                       ("DM without mappings", {"DOMAIN_MAPPINGS": ""}),
                       ("half the turnstile inputs", {"TS_DOMAINS": ""}),
                       ("caller environment not repo-admin", {"CALLER_ENV": "prod"}),
                       ("both credential modes", {"CRED_GITHUB_TOKEN": "tok"}),
                       ("no credential mode", {"CLIENT_ID": ""})):
        fails("2/11 A2 " + label, gh(env=env), "A2", "fix input `")
    fails("2 A3 missing", gh([{"m": "environments/repo-admin", "rc": 1, "err": "gh: Not Found (HTTP 404)"}]),
          "A3", "RELEASE_APP_KEY")
    errs = fails("4 A3 two policies", gh([{"m": "deployment-branch-policies",
                                           "out": '["main:branch","release/*:branch"]\n'}]),
                 "A3", "RELEASE_APP_KEY")
    r = gh([{"m": "environments/repo-admin", "rc": 1, "err": "HTTP 403: Resource not accessible"}])
    check("A3 a 403 is CANNOT-VERIFY, never 'missing'",
          r["rc"] == 1 and "CANNOT-VERIFY" in (r["out"] + r["err"]) and "does not exist" not in (r["out"] + r["err"]),
          r["out"] + r["err"])
    fails("2 A4 register missing", gh(raw_register=False), "A4", "fix `repos.yaml`")
    fails("2 A4 register invalid", gh(reg=register(version=2)), "A4", "fix `repos.yaml`")
    reg = register()
    reg["repos"][2]["environments"] = [{"name": "prod", "branches": ["main"]}]
    fails("2 A5a no repo lists env", gh(reg=dict(reg, repos=[reg["repos"][2]])), "A5a", "add `stage` to `environments`")
    reg = register(defaults={"mode": "report"})
    reg["repos"][0]["mode"] = "enforce"
    e = fails("5 A5a deploys repo in report (inherited; A5a judged first)", gh(reg=reg), "A5a", "register PR")
    check("5 A5a names the repo", e and "api" in e[0], e)
    reg = register()
    reg["repos"].append({"name": "docs", "environments": [{"name": "stage", "branches": ["main"]}], "mode": "report"})
    e = fails("5 A5a env-listing repo without deploys in report", gh(reg=reg), "A5a", "register PR")
    check("5 A5a names docs", e and "docs" in e[0], e)
    reg = register()
    reg["repos"][2]["environments"] = [{"name": "prod", "branches": ["main"]}]
    e = fails("5 A5a sitekey repo lacks env", gh(reg=reg), "A5a", "add `stage` to `environments`")
    check("5 A5a names ui", e and "ui" in e[0], e)
    reg = register(defaults={"mode": "report"})
    for rp in reg["repos"]:
        rp["mode"] = "enforce"
    fails("5 A5b F6 unit (defaults.mode) in report", gh(reg=reg), "A5b", "register PR")

    fails("2 B1 app_key empty", gcp(env={"APP_KEY": ""}), "B1", "app_key")
    fails("2 B1 both modes", gcp(env={"CRED_GITHUB_TOKEN": "tok"}), "B1", "app_key")
    fails("2 B2", gcp(env={"WIF_OUTCOME": "failure"}), "B2", "Provision")
    fails("2 B2 empty token", gcp([{"m": "gcloud auth print-access-token", "out": ""}]), "B2", "Provision")
    r = gcp([{"m": "run services describe api", "rc": 1, "err": "ERROR: SERVICE_DISABLED run.googleapis.com"}])
    fails("6 B3", r, "B3", "baseline.apis")
    check("6 B3 ran its three probes, no testIamPermissions",
          "iam service-accounts describe api-run@" in r["log"] and "run services describe api" in r["log"]
          and "secrets describe api-env" in r["log"] and "testIamPermissions" not in r["log"], r["log"])
    r = gcp([{"m": "secrets describe api-env", "rc": 1,
              "err": "Secret Manager API has not been used in project 1 before"}])
    fails("6 B3 'has not been used'", r, "B3", "baseline.apis")
    r = gcp([{"m": "run services describe api", "rc": 1, "err": "NOT_FOUND"}])
    check("B3 NOT_FOUND on a probe is not an API failure", "B3" not in " ".join(errors(r)), errors(r))
    r = gcp([{"m": "testIamPermissions", "out": "@ALLOW-MINUS:run.operations.get"}])
    fails("2 B4", r, "B4", "repoAdmin")
    check("B4 names the missing permission", "run.operations.get" in " ".join(errors(r)), errors(r))
    fails("2 B5", gcp([{"m": "service-accounts describe issuer-run", "rc": 1, "err": "NOT_FOUND"}]),
          "B5", "declare `issuer-run`")
    r = gcp([{"m": "service-accounts describe issuer-run", "rc": 1, "err": "PERMISSION_DENIED: no"}])
    fails("7 B5 denied", r, "B5", "")
    check("7 B5 denied is CANNOT-VERIFY, never 'does not exist'",
          "CANNOT-VERIFY" in " ".join(errors(r)) and "does not exist" not in " ".join(errors(r)), errors(r))
    # 12.5a: a denied read of one account is settled by the project's account list
    den = {"m": "service-accounts describe issuer-run", "rc": 1,
           "err": "ERROR: PERMISSION_DENIED: Permission 'iam.serviceAccounts.get' denied on resource (or it may not exist)."}
    fails("12.5a B5 denied, the list lacks the account: missing", gcp([den, {"m": "service-accounts list", "out": json.dumps(
        [{"email": SA}])}]), "B5", "declare `issuer-run`")
    r = gcp([den, {"m": "service-accounts list", "out": json.dumps([{"email": SA}, {"email": "issuer-run@proj.iam.gserviceaccount.com"}])}])
    check("12.5a B5 denied, the list holds the account: CANNOT-VERIFY with the original text",
          "CANNOT-VERIFY" in " ".join(errors(r)) and "PERMISSION_DENIED" in " ".join(errors(r)) and "does not exist" not in " ".join(errors(r)), errors(r))
    r = gcp([den, {"m": "service-accounts list", "rc": 1, "err": "ERROR: NOT_FOUND: the project was not found"}])
    check("12.5a B5 denied, the list fails with a not-found text: CANNOT-VERIFY, never 'does not exist'",
          "CANNOT-VERIFY" in " ".join(errors(r)) and "does not exist in" not in " ".join(errors(r)), errors(r))
    r = gcp([den, {"m": "service-accounts list", "rc": 1, "err": "ERROR: list denied"}])
    check("12.5a B5 denied, the list cannot be read: CANNOT-VERIFY with both errors",
          "CANNOT-VERIFY" in " ".join(errors(r)) and "PERMISSION_DENIED" in " ".join(errors(r)) and "list denied" in " ".join(errors(r)), errors(r))
    nf_svc = {"m": "run services describe issuer", "rc": 1, "err": "NOT_FOUND"}
    lacking = {"m": "get-iam-policy issuer-run", "out": '{"bindings":[]}'}
    fails("2/8 B6 service missing, policy lacks SA", gcp([nf_svc, lacking]), "B6", "act_as: repo-admin")
    r = gcp([lacking])
    check("8 B6 service present, policy lacks SA -> passes", r["rc"] == 0, r["out"] + r["err"])
    r = gcp([nf_svc])
    check("8 B6 service missing, policy has SA -> passes", r["rc"] == 0, r["out"] + r["err"])
    # Real gcloud stderr for an absent Cloud Run service (a consumer's env-up run, 2026-12-10):
    # gcloud run says "Cannot find service [X]", never NOT_FOUND. It must read as missing.
    real_nf_svc = {"m": "run services describe issuer", "rc": 1,
                   "err": "ERROR: (gcloud.run.services.describe) Cannot find service [issuer]."}
    r = gcp([real_nf_svc])
    check("8 B6 real gcloud 'Cannot find service' wording is missing, not CANNOT-VERIFY",
          r["rc"] == 0 and "CANNOT-VERIFY" not in r["out"] + r["err"], r["out"] + r["err"])
    fails("2/8 B6 real wording, policy lacks SA", gcp([real_nf_svc, lacking]), "B6", "act_as: repo-admin")
    fails("2 B7 wrong pool name", gcp(env={"POOL": "other-pool"}), "B7",
          "input `pool` is `other-pool` but the sign-in provider is in pool `github`")
    fails("2 B7 wrong project number", gcp(env={"PROJECT_NUMBER": "999999999999"}), "B7",
          "input `project_number` is `999999999999` but the sign-in provider is in project `123456789012`")
    for label, path in (("no provider", PROVIDER.split("/providers/")[0]),
                        ("project id, not number", PROVIDER.replace("123456789012", "proj")),
                        ("full resource URL", "//iam.googleapis.com/" + PROVIDER),
                        ("extra segment", PROVIDER + "/x"),
                        ("other location", PROVIDER.replace("/global/", "/eu/")),
                        ("empty", "")):
        fails("9 B7 provider path " + label, gcp(env={"WORKLOAD_IDENTITY_PROVIDER": path}), "B7",
              f"`workload_identity_provider` is `{path}`, not `projects/<number>/")
    r = gcp()
    check("9 B7 a matching provider path passes and asks Google for no pool",
          r["rc"] == 0 and "ok   B7" in r["out"] and "workload-identity-pools" not in r["log"], r["out"] + r["log"])
    fails("2 B8 login", gcp(env={"DM_WIF_OUTCOME": "failure"}), "B8", "domainMapper")
    fails("2 B8 permissions", gcp_dm_perm(), "B8", "domainMapper")
    fails("2 B9", gcp([{"m": "authorizeddomains", "out": '{"domains":[{"id":"other.dev"}]}'}]), "B9", "Search Console")
    fails("2 B10", gcp([{"m": "-t CNAME", "out": "other.example.net.\n"}]), "B10", "ghs.googlehosted.com")
    r = gcp([{"m": "-t CNAME", "out": "other.example.net.\n"}])
    check("10 B10 names the wrong host", "other.example.net" in " ".join(errors(r)), errors(r))
    r = gcp([{"m": "-t CNAME", "out": "GHS.GoogleHosted.com.\n"}])
    check("10 B10 case and dot normalised", r["rc"] == 0, r["out"] + r["err"])
    r = gcp([{"m": "-t CNAME", "out": ""}, {"m": "-t A", "out": "104.1.1.1\n"}])
    fails("10 B10 A records only", r, "B10", "proxied")
    fails("2 B11 token", gcp(env={"CF_TURNSTILE_TOKEN": ""}), "B11", "Turnstile token profile")
    fails("2 B11 account", gcp(env={"TS_ACCOUNT": ""}), "B11", "Turnstile token profile")

    print("doctor: ordering, optional steps, secrets")
    r = gcp([{"m": "service-accounts describe issuer-run", "rc": 1, "err": "NOT_FOUND"},
             {"m": "-t CNAME", "out": "other.example.net.\n"}])
    errs = errors(r)
    check("3 B5 and B10 missing -> B5 only", len(errs) == 1 and "B5 " in errs[0], errs)
    check("3 no check after B5 ran", "ok   B7" not in r["out"] and "dig" not in r["log"], r["out"] + r["log"])
    r = gcp(env={"DOMAIN_MAPPINGS": "", "DM_SA": ""})
    check("11 no mappings: B8-B10 skipped and listed, B8-B10 never called",
          r["rc"] == 0 and "skipped" in r["out"] and all(x in r["out"] for x in ("B8", "B9", "B10"))
          and "dig" not in r["log"] and "authorizeddomains" not in r["log"] and nf(r["out"]).group(1) == "8",
          r["out"] + r["err"])
    r = gcp(env={"TS_NAME": "", "CF_TURNSTILE_TOKEN": "", "TS_ACCOUNT": ""})
    check("11 no widget: B11 skipped and listed", r["rc"] == 0 and "B11" in r["out"] and "skipped" in r["out"]
          and nf(r["out"]).group(1) == "10", r["out"] + r["err"])
    r = gh(env={"DOMAIN_MAPPINGS": "", "DM_SA": "", "TS_NAME": "", "TS_DOMAINS": "", "TS_SECRET_REPO": "",
                "TS_SITEKEY_REPO": "", "TS_SITEKEY_VAR": "", "TS_ACCOUNT": ""})
    check("11 doctor-github with both optional steps off passes", r["rc"] == 0, r["out"] + r["err"])

    r = gcp([{"m": "testIamPermissions", "out": "@ALLOW"}])
    bodies = [l for l in r["log"].splitlines() if l.startswith("body ")]
    posts = [i for i, l in enumerate(r["log"].splitlines()) if "testIamPermissions" in l]
    lines = r["log"].splitlines()
    if len(posts) < 2:
        check("11a two testIamPermissions calls (B4, B8)", False, r["log"])
        return
    b4 = json.loads(lines[posts[0] + 1][5:])["permissions"]
    b8 = json.loads(lines[posts[1] + 1][5:])["permissions"]
    check("11a B4 asks no run.domainmappings.*", not any("domainmappings" in p for p in b4), b4)
    check("11a B8 asks exactly the four mapping permissions",
          sorted(b8) == sorted(["run.domainmappings.create", "run.domainmappings.get",
                                "run.authorizeddomains.list", "run.services.get"]), b8)
    check("11a B4 uses SA's token, B8 DM's", "Bearer SA-TOKEN" in lines[posts[0]] and "Bearer DM-TOKEN" in lines[posts[1]],
          lines[posts[0]] + lines[posts[1]])
    ad = [l for l in lines if l.startswith("curl") and "authorizeddomains" in l]
    check("11a B9 GET carries DM's token", ad and all("Bearer DM-TOKEN" in l for l in ad), ad)

    marker = "MARKER-s3cr3t-value"
    out = ""
    for r in (gcp(env={"APP_KEY": marker, "CF_TURNSTILE_TOKEN": marker}),
              gh(env={"CRED_GITHUB_TOKEN": "", "CLIENT_ID": "Iv1.abc"}),
              gcp([{"m": "-t CNAME", "out": "x.\n"}], env={"APP_KEY": marker, "CF_TURNSTILE_TOKEN": marker})):
        out += r["out"] + r["err"] + r["log"]
    check("12 no secret value reaches stdout, stderr or the stub log", marker not in out, out[:300])


def gcp_dm_perm():
    """B8 permission check: a DM-token call lacking a mapping permission. The stub answers by
    request body, so drop the permission for every testIamPermissions call; B4 passes because
    B4 does not ask for it."""
    return gcp([{"m": "testIamPermissions", "out": "@ALLOW-MINUS:run.domainmappings.create"}])


def env_register(**kw):
    """The environment register of a two-register project (D3): `environments` only, no
    `deploys`, no `service_accounts`, no `defaults` (each repo carries its own mode)."""
    reg = {"version": 1, "org": "Example-Org", "repos": [
        {"name": n, "mode": "enforce", "environments": [{"name": "stage", "branches": ["main"]}]}
        for n in ("root", "api", "ui")]}
    reg.update(kw)
    return reg


def deploy_register(**kw):
    """The deploy register of a two-register project (D3): `deploys` and `service_accounts`,
    `defaults.mode: enforce`, no `environments`."""
    reg = {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce"},
           "service_accounts": [{"name": "api-deployer", "description": "deploys api"}],
           "repos": [
               {"name": "api", "deploys": [{"cloud_run": "api", "region": "europe-west1", "env_secret": True,
                                            "runtime_service_account": "api-run"}]},
               {"name": "ui", "deploys": [{"cloud_run": "issuer", "region": "europe-west1",
                                           "runtime_service_account": "issuer-run"}]}]}
    reg.update(kw)
    return reg


def two_register_cases():
    print("two registers (D3, deploy_register_path)")
    r = gh(reg=env_register(), deploy_reg=deploy_register())
    m = nf(r["out"])
    check("5a split registers pass doctor-github: rc 0, 6 checks passed",
          r["rc"] == 0 and m and m.group(1) == "6", f"rc={r['rc']} {r['out']} {r['err']}")
    e = errors(gh(reg=env_register()))
    check("5a non-vacuous: the environment register alone fails A5b (F6 resolves to report)",
          len(e) == 1 and "A5b " in e[0], e)
    e = errors(gh(reg=deploy_register()))
    check("5a non-vacuous: the deploy register alone fails A5a (no repo lists stage)",
          len(e) == 1 and "A5a " in e[0], e)

    reg = env_register()
    reg["repos"][2]["mode"] = "report"
    e = fails("5a A5a env-register repo in report, deploy register fine",
              gh(reg=reg, deploy_reg=deploy_register()), "A5a", "register PR")
    check("5a A5a names ui", e and "ui" in e[0], e)
    reg = env_register()
    reg["repos"][2]["environments"] = [{"name": "prod", "branches": ["main"]}]
    fails("5a A5a Turnstile sitekey repo lacks stage in the env register",
          gh(reg=reg, deploy_reg=deploy_register()), "A5a", "add `stage` to `environments`")
    dreg = deploy_register()
    dreg["repos"][0]["mode"] = "report"
    e = fails("5a A5b deploys repo in report in the deploy register",
              gh(reg=env_register(), deploy_reg=dreg), "A5b", "register PR")
    check("5a A5b names api", e and "api" in e[0], e)
    dreg = deploy_register(defaults={"mode": "report"})
    for rp in dreg["repos"]:
        rp["mode"] = "enforce"
    fails("5a A5b F6 in report in the deploy register",
          gh(reg=env_register(), deploy_reg=dreg), "A5b", "F6")
    fails("5a A4 deploy register missing", gh(reg=env_register(), deploy_reg=False), "A4", "repos.deploy.yaml")
    fails("5a A4 deploy register invalid", gh(reg=env_register(), deploy_reg=deploy_register(version=2)),
          "A4", "repos.deploy.yaml")
    r = gh(env={"DEPLOY_REGISTER": ""})
    check("5a empty DEPLOY_REGISTER = one register: rc 0, 6 checks passed",
          r["rc"] == 0 and nf(r["out"]) and nf(r["out"]).group(1) == "6", r["out"] + r["err"])

    r = gcp(reg=env_register(), deploy_reg=deploy_register())
    check("5a doctor-gcp reads services from the deploy register: 11 checks, issuer-run probed",
          r["rc"] == 0 and nf(r["out"]) and nf(r["out"]).group(1) == "11"
          and "service-accounts describe issuer-run" in r["log"], r["out"] + r["err"])
    fails("5a B5 fails on a runtime account only the deploy register lists",
          gcp([{"m": "service-accounts describe issuer-run", "rc": 1, "err": "NOT_FOUND"}],
              reg=env_register(), deploy_reg=deploy_register()), "B5", "issuer-run")
    r = verdict([{"m": "secrets describe api-env", "rc": 1, "err": "NOT_FOUND"}],
                reg=env_register(), deploy_reg=deploy_register())
    e = errors(r)
    check("5a verdict reads the deploy register: V4 on api-env", r["rc"] == 1 and e and "V4 " in e[0], e)


def verdict_cases():
    print("verdict")
    r = verdict()
    check("13 verdict all present: rc 0, no write", r["rc"] == 0 and no_writes(r["log"])[0], r["out"] + r["err"])
    check("13 verdict summary says what is next", "sign-in" in r["summary"] + r["out"], r["summary"] + r["out"])
    r = verdict([{"m": "get-iam-policy issuer-run", "out": '{"bindings":[]}'}])
    errs = errors(r)
    check("14 deployed_by missing -> V2 with the re-run Provision fix",
          r["rc"] == 1 and len(errs) == 1 and "V2 " in errs[0] and "Provision for `proj`" in errs[0], errs)
    r = verdict([{"m": "service-accounts describe api-deployer", "rc": 1, "err": "NOT_FOUND"}])
    errs = errors(r)
    check("V1 deployer missing", r["rc"] == 1 and len(errs) == 1 and "V1 " in errs[0] and "f6 job log" in errs[0], errs)
    r = verdict([{"m": "run services describe issuer", "rc": 1, "err": "NOT_FOUND"}])
    errs = errors(r)
    check("V3 service missing", r["rc"] == 1 and "V3 " in errs[0] and "F7" in errs[0], errs)
    r = verdict([{"m": "run services describe issuer", "rc": 1,
                  "err": "ERROR: (gcloud.run.services.describe) Cannot find service [issuer]."}])
    errs = errors(r)
    check("V3 real gcloud 'Cannot find service' wording -> does not exist",
          r["rc"] == 1 and errs and "V3 " in errs[0] and "does not exist" in errs[0], errs)
    r = verdict([{"m": "secrets describe api-env", "rc": 1, "err": "NOT_FOUND"}])
    errs = errors(r)
    check("V4 secret missing", r["rc"] == 1 and "V4 " in errs[0] and "f8 job log" in errs[0], errs)
    r = verdict([{"m": "secrets describe issuer-env", "rc": 1, "err": "NOT_FOUND"}])
    check("V4 skips a deploy without env_secret", r["rc"] == 0, r["out"] + r["err"])


def rows(*pairs):
    return json.dumps([{"repo": r, "action": a, "environment": e} for r, a, e in pairs])


def changes_cases():
    print("verdict: F9 changes outside the target environment (D3)")
    head = "Changes outside the target environment (F9)"
    for name, val in (("unset", None), ("empty string", ""), ("[]", "[]")):
        r = verdict(env={} if val is None else {"F9_CHANGES": val})
        check(f"20 no changes ({name}): rc 0, one line, no heading",
              r["rc"] == 0 and "No changes outside `stage`." in r["summary"] and head not in r["summary"],
              r["summary"] + r["err"])
    r = verdict(env={"F9_CHANGES": rows(("api", "create-environment", "stage"), ("api", "add-branch-policy", "stage"))})
    check("20 only target-environment changes: not listed, one-line none",
          r["rc"] == 0 and "No changes outside `stage`." in r["summary"] and "create-environment" not in r["summary"]
          and head not in r["summary"], r["summary"] + r["err"])
    r = verdict(env={"F9_CHANGES": rows(("api", "create-environment", "stage"), ("web", "remove-branch-policy", "prod"),
                                        ("api", "add-branch-policy", "prod"))})
    s = r["summary"]
    check("20 mixed: only the out-of-target rows listed under the heading",
          r["rc"] == 0 and head in s and "web" in s and "remove-branch-policy" in s and "add-branch-policy" in s
          and "create-environment" not in s and "No changes outside" not in s, s + r["err"])
    check("20 mixed: each listed row names repo, environment and action",
          bool(re.search(r"web.*prod.*remove-branch-policy|web.*remove-branch-policy.*prod", s)), s)
    for name, val in (("not JSON", "{oops"), ("an object", '{"repo":"a"}'),
                      ("row missing environment", '[{"repo":"a","action":"create-environment"}]'),
                      ("non-string field", '[{"repo":"a","action":"x","environment":3}]')):
        r = verdict(env={"F9_CHANGES": val})
        errs = errors(r)
        check(f"20 malformed ({name}): verdict fails naming the problem",
              r["rc"] == 1 and len(errs) == 1 and "changes" in errs[0], (r["rc"], errs))


def f9_changes_cases():
    print("F9 output: changes")
    f9 = ROOT / ".github" / "workflows" / "repos-environments.yml"
    doc = yaml.safe_load(f9.read_text())
    on = doc.get("on", doc.get(True))
    out = on["workflow_call"].get("outputs", {}).get("changes")
    steps = doc["jobs"]["repos"].get("steps", [])
    step = next((s for s in steps if s.get("id") == "changes"), None)
    check("21 F9 declares workflow_call output changes from the repos job",
          bool(out) and "jobs.repos.outputs.changes" in out.get("value", "")
          and "changes" in doc["jobs"]["repos"].get("outputs", {}), out)
    check("21 F9 has a step id changes",
          step is not None and "run" in step)
    if step is None:
        return
    w = lambda r, a, **d: {"repo": r, "action": a, "details": d}
    plans = {
        "no writes": ([w("a", "in-sync", environment="stage")], []),
        "empty plan": ([], []),
        "writes": ([w("a", "create-environment", environment="stage"),
                    w("a", "add-branch-policy", environment="stage", name="main", type="branch"),
                    w("b", "remove-branch-policy", environment="prod", name="x", type="branch"),
                    w("b", "unmanaged-environment", environment="old")],
                   [{"repo": "a", "action": "create-environment", "environment": "stage"},
                    {"repo": "a", "action": "add-branch-policy", "environment": "stage"},
                    {"repo": "b", "action": "remove-branch-policy", "environment": "prod"}]),
    }
    for name, (plan, want) in plans.items():
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "plan.json").write_text(json.dumps(plan))
            e = dict(os.environ, RUNNER_TEMP=str(tmp), GITHUB_OUTPUT=str(tmp / "out"))
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
                               capture_output=True, text=True, env=e, cwd=tmp)
            o = (tmp / "out").read_text() if (tmp / "out").exists() else ""
            m = re.search(r"^changes=(.*)$", o, re.M)
            got = json.loads(m.group(1)) if m else None
            check(f"21 F9 changes ({name}) = the write actions only", p.returncode == 0 and got == want, (p.stderr, o))


def structure_cases():
    print("structure")
    if not WORKFLOW.exists():
        check("env-up.yml exists", False, str(WORKFLOW))
        return
    text = WORKFLOW.read_text()
    doc = yaml.safe_load(text)
    jobs = doc["jobs"]
    on = doc.get("on", doc.get(True))
    wc = on["workflow_call"]
    order = ["doctor-github", "doctor-gcp", "f9-environments", "f6-service-accounts", "f5-wif-link",
             "f7-deploy-scope", "f8-secrets", "domain-mappings", "turnstile", "verdict"]
    need = lambda j: jobs[j].get("needs") if isinstance(jobs[j].get("needs"), list) else [jobs[j].get("needs")]
    check("15 jobs are exactly the spec's ten", list(jobs) == order, list(jobs))
    check("15 needs chain follows the order (verdict also needs f9, 18b)",
          all(need(order[i]) == [order[i - 1]] for i in range(1, len(order) - 1)) and "needs" not in jobs[order[0]]
          and sorted(need("verdict")) == ["f9-environments", "turnstile"],
          {j: jobs[j].get("needs") for j in jobs})
    uses = {j: v["uses"] for j, v in jobs.items() if "uses" in v}
    import stamp_version
    ver = re.search(r"WORKFLOW_VERSION:\s*(v\d+\.\d+\.\d+)", text).group(1)
    # Own nested refs are `@<40 hex>  # <WORKFLOW_VERSION>` (the stamp writes them); a tag name fails.
    pat = re.compile(r"^Just-Git-Dev/reusable-workflows/\.github/workflows/[A-Za-z0-9._-]+\.yml@([0-9a-f]{40})$")
    raw_uses = {m.group(1): m.group(2) for m in re.finditer(r"^\s+uses: (\S+@\S+)(.*)$", text, re.M)}
    want = {"f9-environments": "repos-environments", "f6-service-accounts": "repos-service-accounts",
            "f5-wif-link": "repos-wif-link", "f7-deploy-scope": "repos-deploy-scope", "f8-secrets": "repos-secrets",
            "domain-mappings": "cloud-run-domain-mapping", "turnstile": "ensure-turnstile"}
    check("16 seven nested uses: of the right workflows", set(uses) == set(want)
          and all(f"/{want[j]}.yml@" in u for j, u in uses.items()), uses)
    check("16 each nested pin is a full SHA whose raw-line comment is the stamp",
          all(pat.match(u) and re.fullmatch(rf"\s+#\s+{re.escape(ver)}\s*", raw_uses.get(u, "")) for u in uses.values()),
          (ver, uses, raw_uses))
    sha_stamp = re.search(r"^  WORKFLOW_SOURCE_SHA: ([0-9a-f]{40}) +# (v\d+\.\d+\.\d+)$", text, re.M)
    check("16 WORKFLOW_SOURCE_SHA is stamped beside WORKFLOW_VERSION", bool(sha_stamp) and sha_stamp.group(2) == ver,
          sha_stamp)
    own_co = [s for j in jobs.values() for s in j.get("steps", [])
              if (s.get("with") or {}).get("repository") == "Just-Git-Dev/reusable-workflows"]
    check("16 every checkout of this repo reads WORKFLOW_SOURCE_SHA (3 of them)",
          len(own_co) == 3 and all(s["with"].get("ref") == "${{ env.WORKFLOW_SOURCE_SHA }}" for s in own_co),
          [s.get("with") for s in own_co])
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "stamp_version.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    check("16 stamp_version.py --check passes", r.returncode == 0, r.stdout + r.stderr)
    check("17 no secrets: inherit", not re.search(r"secrets:\s*inherit", text))
    check("17 F8 prune false or omitted", jobs["f8-secrets"].get("with", {}).get("prune", False) is False)
    check("17 no input named mode/prune/dry_run", not {"mode", "prune", "dry_run"} & set(wc["inputs"]), list(wc["inputs"]))
    check("17 mapping and turnstile pass dry_run: false literally",
          all(jobs[j]["with"].get("dry_run") is False for j in ("domain-mappings", "turnstile")))
    check("17 mappings authenticate as the domain-mapper SA",
          jobs["domain-mappings"]["with"]["service_account"] == "${{ inputs.domain_mapper_service_account }}"
          and "inputs.service_account" not in json.dumps(jobs["domain-mappings"]["with"]).replace(
              "domain_mapper_service_account", ""))
    check("18 doctor-github has no environment", "environment" not in jobs["doctor-github"])
    check("18 doctor-gcp and verdict use the environment input",
          all(jobs[j].get("environment") == "${{ inputs.environment }}" for j in ("doctor-gcp", "verdict")))
    check("18 uses: jobs have no environment key and pass the input",
          all("environment" not in jobs[j] and jobs[j]["with"].get("environment") == "${{ inputs.environment }}"
              for j in uses))
    base = "!failure() && !cancelled()"
    check("18a if: of domain-mappings, turnstile, verdict",
          jobs["domain-mappings"]["if"] == "${{ %s && inputs.domain_mappings != '' }}" % base
          and jobs["turnstile"]["if"] == "${{ %s && inputs.turnstile_widget_name != '' }}" % base
          and jobs["verdict"]["if"] == "${{ %s }}" % base,
          {j: jobs[j].get("if") for j in ("domain-mappings", "turnstile", "verdict")})
    vstep = next(s for s in jobs["verdict"]["steps"] if s.get("name", "").startswith("Verdict"))
    dstep = next(s for s in jobs["doctor-gcp"]["steps"] if s.get("name", "").startswith("Doctor"))
    check("9 B7 the doctor-gcp step gets the provider path of the sign-in through env:",
          dstep["env"].get("WORKLOAD_IDENTITY_PROVIDER") == "${{ inputs.workload_identity_provider }}", dstep["env"])
    check("18b verdict step gets F9_CHANGES from the f9 output through env:",
          vstep["env"].get("F9_CHANGES") == "${{ needs.f9-environments.outputs.changes }}", vstep["env"])
    check("19 no cloudflare.com and no DNS secret",
          "cloudflare.com" not in text and not re.search(r"secrets\.\w*dns", text, re.I))
    check("concurrency group env-up-<env>, no cancel",
          doc.get("concurrency", {}).get("cancel-in-progress") is False
          and "env-up-" in str(doc.get("concurrency", {}).get("group")), doc.get("concurrency"))
    dri = wc["inputs"].get("deploy_register_path", {})
    check("20 deploy_register_path is optional, default ''",
          dri.get("required", False) is False and dri.get("default") == "" and dri.get("type") == "string", dri)
    fb = "${{ inputs.deploy_register_path || inputs.register_path }}"
    check("20 F6/F5/F7/F8 pass the deploy register with the register_path fallback",
          all(jobs[j]["with"].get("register_path") == fb
              for j in ("f6-service-accounts", "f5-wif-link", "f7-deploy-scope", "f8-secrets")),
          {j: jobs[j]["with"].get("register_path") for j in ("f6-service-accounts", "f5-wif-link",
                                                             "f7-deploy-scope", "f8-secrets")})
    check("20 F9 still gets register_path", jobs["f9-environments"]["with"].get("register") == "${{ inputs.register_path }}",
          jobs["f9-environments"]["with"].get("register"))
    envs = {j: [s.get("env", {}) for s in jobs[j]["steps"] if "REGISTER" in s.get("env", {})]
            for j in ("doctor-github", "doctor-gcp", "verdict")}
    check("20 doctor-github, doctor-gcp, verdict get REGISTER and DEPLOY_REGISTER through env:",
          all(v and all(e.get("REGISTER") == "${{ inputs.register_path }}"
                        and e.get("DEPLOY_REGISTER") == "${{ inputs.deploy_register_path }}" for e in v)
              for v in envs.values()), envs)
    runs = [s for j in jobs.values() for s in j.get("steps", []) if "run" in s]
    check("every run: body takes values through env:, never ${{ }}",
          all("${{" not in s["run"] for s in runs), [s["run"] for s in runs if "${{" in s["run"]])


# ---- mode `accounts: project-owned` (docs/env-up.md D10, cases 21 to 28) ----

MARK = "[project-owned] runtime account"
DOM = "iam.gserviceaccount.com"
CREATOR_FIX = "roles/iam.serviceAccountCreator"
# what the unchanged scripts print for the default layout (saved before the mode was added)
GOLDEN_GCP_OUT = "".join(f"ok   B{i}\n" for i in range(1, 12)) + "doctor: 11 checks passed\n"
GOLDEN_VERDICT_OUT = (
    "verdict: 0 deployer(s): 0 limited, 0 waiting for the prune, 0 with another sign-in line, 0 open, "
    "0 key without a link, 0 with a tag rule\n"
    "verdict: every deployer, deployed_by line, service and secret is present in proj\n"
    "Next (the runbook): the owner's hand steps (the sign-in client, whose id goes into Environment `stage` as a "
    "variable; third-party secret values into Environment `stage`), then the app's sync, provision and deploy.\n")
GOLDEN_B4 = ("::error::B4 SA lacks: iam.serviceAccounts.create. Fix: access-provisioning repo: the `repoAdmin` role "
             "lacks iam.serviceAccounts.create: change its role file (`bootstrap/roles/org/repoAdmin.yaml`, plus the "
             "matching `exemptPermissions_repoAdmin` list in `bootstrap/roles/roles.yaml` and that repo's "
             "role-definition test), then the org owner applies it with `bootstrap/manage-roles.sh`\n")
GOLDEN_V2 = ("::error::V2 `issuer-deployer` may not act as `issuer-run` (no deployed_by line). Fix: access-provisioning "
             "repo: re-run its Provision for `proj` now that F6 created `issuer-deployer`, then re-run env-up\n")


def po_register(also=("shared-releaser",), invokers=("shared-caller", "issuer-run")):
    reg = register(defaults={"mode": "enforce", "accounts": "project-owned"})
    if also:
        reg["repos"][1]["deploys"][0]["also_deployed_by"] = list(also)
    if invokers:
        reg["repos"][2]["deploys"][0]["invokers"] = list(invokers)
    return reg


def acct(name, desc=MARK):
    return {"email": f"{name}@proj.{DOM}", "displayName": name, "description": desc}


ALL_NAMES = ("api-run", "api-deployer", "issuer-run", "issuer-deployer", "shared-releaser", "shared-caller")


def acct_list(names=ALL_NAMES, desc=None):
    return json.dumps([acct("repo-admin", "")] + [acct(n, (desc or {}).get(n, MARK)) for n in names])


def policy(*members):
    return json.dumps({"bindings": [{"role": "roles/iam.serviceAccountUser",
                                     "members": ["serviceAccount:" + m for m in members]}]})


API_POLICY = policy(SA, f"api-deployer@proj.{DOM}", f"shared-releaser@proj.{DOM}")
ISSUER_POLICY = policy(SA, f"issuer-deployer@proj.{DOM}")
PO_ENV = {"SA": SA, "REPOS_RETRY_SLEEP_SECONDS": "0"}


def po_gcp(overrides=(), reg=None, env=None, **kw):
    table = list(overrides) + [{"m": "service-accounts list", "out": acct_list()}]
    return gcp(table, env=dict(PO_ENV, **(env or {})), reg=reg or po_register(), **kw)


def po_verdict(overrides=(), reg=None, env=None, **kw):
    table = list(overrides) + [{"m": "service-accounts list", "out": acct_list()},
                               {"m": "get-iam-policy api-run", "out": API_POLICY},
                               {"m": "get-iam-policy issuer-run", "out": ISSUER_POLICY}]
    return verdict(table, env=dict(PO_ENV, **(env or {})), reg=reg or po_register(), **kw)


def in_order(text, *parts):
    at = [text.find(p) for p in parts]
    return -1 not in at and at == sorted(at)


def count(log, fragment):
    return sum(1 for l in log.splitlines() if fragment in l)


def one_error(name, r, check_id, *fragments):
    errs = errors(r)
    ok = r["rc"] == 1 and len(errs) == 1 and f"{check_id} " in errs[0] and all(f in errs[0] for f in fragments)
    check(name, ok, f"rc={r['rc']} errs={errs} err={r['err']}")
    return errs


def facts(cmd, reg, *extra):
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "r.yaml"
        f.write_text(json.dumps(reg))
        p = subprocess.run([sys.executable, "-I", str(ACT / "register_facts.py"), cmd, str(f), *extra],
                           capture_output=True, text=True)
        return p.returncode, p.stdout


def mode_off_cases():
    print("project-owned: the key absent (case 21)")
    r = gcp(env={"SA": SA})
    check("21 doctor-gcp without the key: the exact output of today",
          r["rc"] == 0 and r["out"] == GOLDEN_GCP_OUT and r["err"] == "", f"{r['out']!r} {r['err']!r}")
    check("21 doctor-gcp without the key: no B12, no B13, no list read, no list permission asked",
          not re.search(r"B1[23]", r["out"] + r["log"]) and not_called(r["log"], "service-accounts list")
          and not_called(r["log"], "iam.serviceAccounts.list") and "skipped" not in r["out"], r["log"])
    r = gcp([{"m": "testIamPermissions", "out": "@ALLOW-MINUS:iam.serviceAccounts.create"}], env={"SA": SA})
    check("21 B4 without the key: the exact line of today", r["rc"] == 1 and r["out"].endswith(GOLDEN_B4), r["out"])
    r = verdict(env={"SA": SA})
    check("21 verdict without the key: the exact output of today, no list read",
          r["rc"] == 0 and r["out"] == GOLDEN_VERDICT_OUT and not_called(r["log"], "service-accounts list"),
          f"{r['out']!r} {r['log']}")
    r = verdict([{"m": "get-iam-policy issuer-run", "out": '{"bindings":[]}'}], env={"SA": SA})
    check("21 verdict V2 without the key: the exact line of today, one policy read per service",
          r["rc"] == 1 and r["out"] == GOLDEN_V2 and count(r["log"], "get-iam-policy") == 2, f"{r['out']!r} {r['log']}")
    reg = register(defaults={"mode": "enforce", "accounts": "Project-owned"})
    check("21 a key that is not exactly project-owned does not turn the mode on",
          facts("accounts", reg) == (0, ""), facts("accounts", reg))


def facts_cases():
    print("project-owned: register_facts.py (D10 'Register facts')")
    check("accounts prints project-owned", facts("accounts", po_register()) == (0, "project-owned\n"),
          facts("accounts", po_register()))
    check("accounts prints nothing without the key", facts("accounts", register()) == (0, ""),
          facts("accounts", register()))
    reg = po_register(also=("shared-releaser", "other-releaser"))
    check("act-as prints one `<d> <account>` line per also_deployed_by name",
          facts("act-as", reg) == (0, "api shared-releaser\napi other-releaser\n"), facts("act-as", reg))
    check("act-as prints nothing when no entry has also_deployed_by", facts("act-as", register()) == (0, ""),
          facts("act-as", register()))
    reg = po_register(also=("zz-releaser", "shared-releaser", "api-run"),
                      invokers=("shared-releaser", "x-deployer", "aa-caller"))
    check("outside-accounts: sorted, unique, none ending -run or -deployer",
          facts("outside-accounts", reg) == (0, "aa-caller\nshared-releaser\nzz-releaser\n"),
          facts("outside-accounts", reg))
    check("outside-accounts prints nothing and exits 0 when there is none",
          facts("outside-accounts", register()) == (0, ""), facts("outside-accounts", register()))
    check("services is unchanged in the mode",
          facts("services", po_register()) == (0, "api europe-west1 1 0\nissuer europe-west1 0 0\n"),
          facts("services", po_register()))
    rc, out = facts("accounts", {"defaults": "x"})
    check("accounts on a register of the wrong shape never says project-owned", rc == 0 and out == "", (rc, out))


def job_facts_cases():
    print("project-owned: a cloud_run_job entry changes no register fact (env-up checks no starter or Job line)")
    without = ts_register(also=("shared-releaser",), invokers=("shared-caller", "issuer-run"))
    for repo in without["repos"][1:]:
        repo["gcp"] = {"service_accounts": [repo["deploys"][0]["cloud_run"] + "-deployer"]}
        repo["deploys"][0]["environment"] = "stage"
    with_job = json.loads(json.dumps(without))
    with_job["repos"][2]["deploys"].append({
        "cloud_run_job": "nightly-sweep", "region": "europe-west1", "runs_as": "issuer",
        "starter": {"attached_by": ["sweep-caller", "issuer-run"], "overrides": True}})
    sys.path.insert(0, str(ROOT / "scripts"))
    import repos_plan
    for r in (without, with_job):
        repos_plan.validate_core(r)
        repos_plan.validate_accounts_mode(r)
    env_reg = env_register()
    answer = json.dumps({"branch_policies": [{"name": "v*", "type": "tag"}]})

    def every(reg):
        with tempfile.TemporaryDirectory() as tmp:
            r, e = Path(tmp) / "r.yaml", Path(tmp) / "env.yaml"
            r.write_text(json.dumps(reg))
            e.write_text(json.dumps(env_reg))
            out = {}
            for cmd, args in (("services", [r]), ("accounts", [r]), ("act-as", [r]), ("outside-accounts", [r]),
                              ("test-signin", [r, e]), ("deployer-signin", [r, e]), ("live-rule", [e, "api"]),
                              ("org", [r]), ("a5", [e, r, "stage", "api", "ui"])):
                p = subprocess.run([sys.executable, "-I", str(ACT / "register_facts.py"), cmd, *map(str, args)],
                                   input=answer, capture_output=True, text=True)
                out[cmd] = (p.returncode, p.stdout, p.stderr)
            return out

    a, b = every(without), every(with_job)
    # a5 prints nothing when both registers pass, every other subcommand must have something to compare
    empty = [c for c, v in a.items() if c != "a5" and not v[1]]
    check(f"job facts: all {len(a)} subcommands ran on the register without the entry, none empty but a5",
          len(a) == 9 and not empty and all(v[0] == 0 for v in a.values()), (empty, a))
    for cmd in a:
        check(f"job facts: {cmd} prints the same bytes with one cloud_run_job entry", a[cmd] == b[cmd], (a[cmd], b[cmd]))


def mode_doctor_cases():
    print("project-owned: the doctor (cases 22 to 25)")
    empty = [{"m": "service-accounts list", "out": acct_list(("shared-releaser", "shared-caller"))},
             {"m": "service-accounts describe", "rc": 1, "err": "ERROR: NOT_FOUND: Unknown service account"},
             {"m": "run services describe", "rc": 1, "err": "ERROR: Cannot find service [api]"},
             {"m": "secrets describe", "rc": 1, "err": "ERROR: NOT_FOUND: Secret not found"}]
    r = gcp(empty, env=PO_ENV, reg=po_register())
    check("22 empty project: the doctor passes",
          r["rc"] == 0 and "ok   B12" in r["out"] and "ok   B13" in r["out"], f"rc={r['rc']} {r['out']} {r['err']}")
    check("22 prints `doctor: skipped (accounts: project-owned): B5 B6` and the two skip lines",
          "doctor: skipped (accounts: project-owned): B5 B6" in r["out"]
          and "skip B5 (accounts: project-owned)" in r["out"] and "skip B6 (accounts: project-owned)" in r["out"]
          and "ok   B5" not in r["out"] and "ok   B6" not in r["out"], r["out"])
    check("22 the stub log holds no get-iam-policy on a <d>-run", not_called(r["log"], "get-iam-policy"), r["log"])
    check("22 the step summary carries the skipped line too",
          "(accounts: project-owned): B5 B6" in r["summary"], r["summary"])
    check("22 the doctor writes nothing", no_writes(r["log"])[0], no_writes(r["log"])[1])
    r = po_gcp()
    check("22 everything present: rc 0, B12 and B13 ok",
          r["rc"] == 0 and "ok   B12" in r["out"] and "ok   B13" in r["out"], f"{r['out']} {r['err']}")

    def unmarked(**d):
        return [{"m": "service-accounts list", "out": acct_list(desc=d)}]

    r = po_gcp(unmarked(**{"api-run": ""}))
    one_error("23 B12: api-run without the marker fails naming it", r, "B12",
              "`api-run` already exists in `proj` and is not marked `[project-owned]`", "F6 never adopts an account")
    check("23 B12: one list read and no B12 describe", count(r["log"], "service-accounts list") == 1
          and count(r["log"], "describe issuer") == 0 and count(r["log"], "describe api-deployer") == 0, r["log"])
    r = po_gcp(unmarked(**{"issuer-deployer": ""}))
    one_error("23 B12: issuer-deployer without the marker fails naming it", r, "B12", "`issuer-deployer` already exists")
    r = po_gcp(unmarked(**{"api-run": "[project-owned]x"}))
    one_error("23 B12: `[project-owned]x` (no space) fails", r, "B12", "`api-run`")
    r = po_gcp(unmarked(**{"api-deployer": "[Project-owned] x"}))
    one_error("23 B12: `[Project-owned] x` fails", r, "B12", "`api-deployer`")
    r = po_gcp(unmarked(**{"api-run": "[project-owned] "}))
    check("23 B12: the marker with its space alone is enough", r["rc"] == 0, f"{r['out']} {r['err']}")
    r = po_gcp([{"m": "service-accounts list", "rc": 1, "err": "ERROR: PERMISSION_DENIED: no list"}])
    one_error("23 B12: the list read is refused: CANNOT-VERIFY with the creator fix", r, "B12",
              "CANNOT-VERIFY the accounts of proj", CREATOR_FIX)
    r = po_gcp([{"m": "service-accounts list", "out": acct_list().replace("repo-admin@", "other@")}])
    one_error("23 B12: the list does not hold SA: CANNOT-VERIFY with the creator fix", r, "B12",
              "CANNOT-VERIFY the accounts of proj", CREATOR_FIX)
    r = po_gcp([{"m": "service-accounts list", "out": "not json"}])
    one_error("23 B12: an answer that is not a list: CANNOT-VERIFY", r, "B12", "CANNOT-VERIFY the accounts of proj")
    r = po_gcp([{"m": "service-accounts list", "out": ""}])
    one_error("23 B12: an empty answer is never 'no account taken'", r, "B12", "CANNOT-VERIFY the accounts of proj")
    r = po_gcp([{"m": "service-accounts list", "out": acct_list(("shared-releaser", "shared-caller"))}])
    check("23 B12: a new name (not in the list) passes", r["rc"] == 0 and "ok   B12" in r["out"], r["out"])
    r = po_gcp([{"m": "service-accounts list", "out": acct_list(("shared-releaser", "shared-caller"))},
                {"m": "service-accounts describe api-run", "rc": 1,
                 "err": "ERROR: PERMISSION_DENIED: Permission denied (or it may not exist)"}])
    check("23a a recently deleted <d>-run: not in the list, describe says PERMISSION_DENIED: B3 and B12 pass",
          r["rc"] == 0 and "ok   B3" in r["out"] and "ok   B12" in r["out"], f"{r['out']} {r['err']}")

    short = ("api-run", "api-deployer", "issuer-run", "issuer-deployer")
    r = po_gcp([{"m": "service-accounts list", "out": acct_list(short + ("shared-caller",))}])
    one_error("24 B13: an also_deployed_by name not in the list fails naming it", r, "B13",
              "`shared-releaser` does not exist in `proj`", "`also_deployed_by` or `invokers`", "start env-up again")
    check("24 B13: no wait, no second read", count(r["log"], "service-accounts list") == 1, r["log"])
    r = po_gcp([{"m": "service-accounts list", "out": acct_list(short + ("shared-releaser",))}])
    one_error("24 B13: an invokers name not in the list fails naming it", r, "B13", "`shared-caller`")
    r = po_gcp(reg=po_register(also=(), invokers=("issuer-run",)),
               overrides=[{"m": "service-accounts list", "out": acct_list(("api-run", "api-deployer", "issuer-deployer"))}])
    check("24 an invokers name ending -run is not asked; no outside name: `skip B13 (no input)`",
          r["rc"] == 0 and "skip B13 (no input)" in r["out"] and "skip B5 (accounts: project-owned)" in r["out"]
          and "doctor: skipped (no input): B13" in r["out"], f"{r['out']} {r['err']}")

    r = po_gcp()
    check("25 B4 in the mode asks iam.serviceAccounts.list", "iam.serviceAccounts.list" in r["log"], r["log"])
    for perm in ("iam.serviceAccounts.list", "iam.serviceAccounts.create", "iam.serviceAccounts.get"):
        r = po_gcp([{"m": "testIamPermissions", "out": "@ALLOW-MINUS:" + perm}])
        one_error(f"25 B4: {perm} missing: the creator fix", r, "B4", "SA lacks: " + perm, CREATOR_FIX)
        check(f"25 B4: {perm} missing: no repoAdmin role text", "manage-roles.sh" not in r["out"], r["out"])
    r = po_gcp([{"m": "testIamPermissions", "out": "@ALLOW-MINUS:run.services.create"}])
    errs = one_error("25 B4: run.services.create missing: today's fix naming only it", r, "B4",
                     "the `repoAdmin` role lacks run.services.create", "manage-roles.sh")
    check("25 B4: ... and no creator fix", errs and CREATOR_FIX not in errs[0], errs)
    r = po_gcp([{"m": "testIamPermissions", "out": "@ALLOW-MINUS:run.services.create,iam.serviceAccounts.list"}])
    errs = one_error("25 B4: both missing: one error line with both fixes", r, "B4",
                     CREATOR_FIX, "; and ", "the `repoAdmin` role lacks run.services.create")
    check("25 B4: the creator fix first; the other fix names only run.services.create",
          bool(errs) and in_order(errs[0], CREATOR_FIX, "; and ", "the `repoAdmin` role lacks")
          and "lacks run.services.create:" in errs[0], errs)

    print("project-owned: two registers (case 27)")
    r = gcp([{"m": "service-accounts list", "out": acct_list()}], env=PO_ENV, reg=register(), deploy_reg=po_register())
    check("27 the key in the deploy register turns the mode on",
          r["rc"] == 0 and "ok   B12" in r["out"] and "skipped (accounts: project-owned)" in r["out"],
          f"{r['out']} {r['err']}")
    r = gcp(env=PO_ENV, reg=po_register(), deploy_reg=register())
    check("27 the key only in the environment register does not",
          r["rc"] == 0 and r["out"] == GOLDEN_GCP_OUT and not_called(r["log"], "service-accounts list"),
          f"{r['out']} {r['log']}")
    r = gcp(env=PO_ENV, reg=po_register(), deploy_reg=False)
    check("27 an unreadable deploy register is a failure, never 'the mode is off'",
          r["rc"] != 0 and "B12" not in r["out"], r["out"] + r["err"])
    r = verdict([{"m": "service-accounts list", "out": acct_list()}, {"m": "get-iam-policy api-run", "out": API_POLICY},
                 {"m": "get-iam-policy issuer-run", "out": ISSUER_POLICY}],
                env=PO_ENV, reg=register(), deploy_reg=po_register())
    check("27 verdict: the key in the deploy register turns the mode on",
          r["rc"] == 0 and "every account, act-as line" in r["out"], r["out"] + r["err"])
    r = verdict(env=PO_ENV, reg=po_register(), deploy_reg=register())
    check("27 verdict: the key only in the environment register does not",
          r["rc"] == 0 and r["out"] == GOLDEN_VERDICT_OUT, r["out"])


def mode_verdict_cases():
    print("project-owned: the verdict (cases 26, 26a)")

    def clean(r):
        return "access-provisioning" not in r["out"] + r["err"] + r["summary"]

    r = po_verdict()
    check("26 all lines present: rc 0 and the closing line", r["rc"] == 0 and
          "verdict: every account, act-as line, service and secret is present in proj" in r["out"],
          f"{r['out']} {r['err']}")
    check("26 one list read, one policy read per service, no writes",
          count(r["log"], "service-accounts list") == 1 and count(r["log"], "get-iam-policy") == 2
          and no_writes(r["log"])[0], r["log"])
    check("26 no text holds access-provisioning", clean(r), r["out"])
    for label, pol, who in (("SA", policy(f"api-deployer@proj.{DOM}", f"shared-releaser@proj.{DOM}"), SA),
                            ("the deployer", policy(SA, f"shared-releaser@proj.{DOM}"), "api-deployer"),
                            ("an also_deployed_by account", policy(SA, f"api-deployer@proj.{DOM}"), "shared-releaser")):
        r = po_verdict([{"m": "get-iam-policy api-run", "out": pol}])
        one_error(f"26 the line for {label} missing: V2 naming it", r, "V2", f"`{who}` may not act as `api-run`",
                  "F7 did not write it: read the f7 job log, then re-run env-up")
        check("26 ... after 22 rounds, no text holds access-provisioning",
              count(r["log"], "get-iam-policy api-run") == 22 and clean(r), r["log"])
    r = po_verdict([{"m": "service-accounts list",
                     "out": acct_list(("api-run", "api-deployer", "issuer-deployer", "shared-releaser", "shared-caller"))}])
    one_error("26 <d>-run missing from the list: V1", r, "V1", "`issuer-run` does not exist in `proj`",
              "F6 did not create it: read the f6 job log")
    check("26 ... 22 rounds, one list read each, then one error",
          count(r["log"], "service-accounts list") == 22 and clean(r), r["log"])
    r = po_verdict([{"m": "service-accounts list", "out": acct_list(desc={"issuer-run": ""})}])
    one_error("26 unmarked: V1 with the marker text", r, "V1",
              "`issuer-run` exists in `proj` but is not marked `[project-owned]`", "the marker went away after the f6 job")
    check("26 ... and no wait: one list read", count(r["log"], "service-accounts list") == 1 and clean(r), r["log"])
    r = po_verdict([{"m": "service-accounts list",
                     "out": acct_list(("api-run", "api-deployer", "shared-releaser", "shared-caller"), desc={"api-run": ""})}])
    one_error("26 unmarked with another account missing: still at once, no wait", r, "V1",
              "`api-run` exists in `proj` but is not marked")
    check("26 ... one list read", count(r["log"], "service-accounts list") == 1, r["log"])
    r = po_verdict([{"m": "get-iam-policy api-run", "rc": 1, "err": "ERROR: PERMISSION_DENIED: no"}])
    one_error("26 the policy read refused: V2 CANNOT-VERIFY at once", r, "V2", "CANNOT-VERIFY the policy of api-run",
              "F7 did not write it: read the f7 job log, then re-run env-up")
    check("26 ... one read of it, no wait", count(r["log"], "get-iam-policy api-run") == 1 and clean(r), r["log"])
    r = po_verdict([{"m": "service-accounts list", "rc": 1, "err": "ERROR: PERMISSION_DENIED: no"}])
    one_error("26 the list read refused: V1 CANNOT-VERIFY, no wait", r, "V1", "CANNOT-VERIFY the accounts of proj",
              "read the f6 job log, then re-run env-up")
    check("26 ... one list read", count(r["log"], "service-accounts list") == 1 and clean(r), r["log"])
    r = po_verdict([{"m": "service-accounts list", "out": acct_list().replace("repo-admin@", "other@")}])
    one_error("26 the list does not hold SA: V1 CANNOT-VERIFY", r, "V1", "CANNOT-VERIFY the accounts of proj")
    r = po_verdict([{"m": "service-accounts list", "out": ""}])
    one_error("26 an empty list answer is never 'nothing there'", r, "V1", "CANNOT-VERIFY the accounts of proj")
    r = po_verdict(env={"SA": ""})
    one_error("26 SA empty in the step env: V1 CANNOT-VERIFY, no read", r, "V1", "SA")
    r = po_verdict([{"m": "run services describe issuer", "rc": 1, "err": "ERROR: Cannot find service [issuer]"}])
    one_error("26 V3 in the mode: the f7 text", r, "V3", "`issuer`",
              "F7 did not create `issuer`: read the f7 job log, then re-run env-up")
    check("26 ... no access-provisioning", clean(r), r["out"])
    r = po_verdict([{"m": "secrets describe api-env", "rc": 1, "err": "NOT_FOUND"}])
    one_error("26 V4 in the mode: unchanged text", r, "V4", "api-env", "F8 did not create it: read the f8 job log")

    def act(n):
        return f"waiting for api-run: shared-releaser may not act as it yet (try {n} of 22, next in 20 s)"

    def progress(r):
        return [l for l in r["err"].splitlines() if l.startswith("waiting for")]

    r = po_verdict([{"m": "get-iam-policy api-run", "seq": [policy(SA, f"api-deployer@proj.{DOM}")] * 4 + [API_POLICY]}])
    check("26a the line appears in round 5: rc 0", r["rc"] == 0 and "every account, act-as line" in r["out"],
          f"{r['out']} {r['err']}")
    check("26a ... two progress lines (tries 1 and 4) with the act-as text and `20 s`",
          progress(r) == [act(1), act(4)], progress(r))
    check("26a ... five policy reads of api-run, one of issuer-run (it was complete in round 1)",
          count(r["log"], "get-iam-policy api-run") == 5 and count(r["log"], "get-iam-policy issuer-run") == 1, r["log"])
    r = po_verdict([{"m": "get-iam-policy api-run", "out": policy(SA, f"api-deployer@proj.{DOM}")}])
    errs = errors(r)
    check("26a never appears: 22 rounds, one V2 error, a progress line a minute (tries 1,4,...,19)",
          r["rc"] == 1 and count(r["log"], "get-iam-policy api-run") == 22 and len(errs) == 1 and "V2 " in errs[0]
          and progress(r) == [act(n) for n in range(1, 20, 3)], f"{errs} {progress(r)}")
    late_list = acct_list(("api-run", "api-deployer", "issuer-run", "shared-releaser", "shared-caller"))
    r = po_verdict([{"m": "service-accounts list", "out": late_list},
                    {"m": "get-iam-policy api-run", "out": policy(SA, f"api-deployer@proj.{DOM}")}])
    errs = errors(r)
    gap = [f"waiting for issuer-deployer@proj.{DOM}: the account is not found (has F6 created it?) "
           f"(try {n} of 22, next in 20 s)" for n in range(1, 20, 3)]
    check("26a V1 and V2 both late: 22 rounds, one line a minute naming the V1 gap, the V1 error",
          r["rc"] == 1 and count(r["log"], "service-accounts list") == 22 and progress(r) == gap
          and len(errs) == 1 and "V1 " in errs[0] and "`issuer-deployer` does not exist" in errs[0], f"{errs} {progress(r)}")
    r = po_verdict([{"m": "service-accounts list", "seq": [late_list] * 2 + [acct_list()]},
                    {"m": "get-iam-policy api-run", "seq": [policy(SA)] * 3 + [API_POLICY]}])
    check("26a the account comes in round 3, the line in round 4: ends as soon as both hold (rc 0, 4 list reads)",
          r["rc"] == 0 and count(r["log"], "service-accounts list") == 4, f"{r['out']} {r['err']} {r['log']}")


def mode_structure_cases():
    print("project-owned: the workflow (case 28)")
    text = WORKFLOW.read_text()
    jobs = yaml.safe_load(text)["jobs"]
    check("28 verdict has timeout-minutes: 30", jobs["verdict"].get("timeout-minutes") == 30,
          jobs["verdict"].get("timeout-minutes"))
    check("28 doctor-github (10) and doctor-gcp (15) keep their limits",
          jobs["doctor-github"].get("timeout-minutes") == 10 and jobs["doctor-gcp"].get("timeout-minutes") == 15)
    vstep = next(s for s in jobs["verdict"]["steps"] if s.get("name", "").startswith("Verdict"))
    check("28 the verdict step has SA in its env, from inputs.service_account",
          vstep["env"].get("SA") == "${{ inputs.service_account }}", vstep["env"])
    check("28 no call passes report_only", "report_only" not in text)
    order = ["doctor-github", "doctor-gcp", "f9-environments", "f6-service-accounts", "f5-wif-link", "f7-deploy-scope",
            "f8-secrets", "domain-mappings", "turnstile", "verdict"]

    def need(j):
        n = jobs[j].get("needs")
        return n if isinstance(n, list) else [n]

    check("28 the order by needs: is the one of case 15", list(jobs) == order
          and all(need(order[i]) == [order[i - 1]] for i in range(1, len(order) - 1))
          and sorted(need("verdict")) == ["f9-environments", "turnstile"], {j: jobs[j].get("needs") for j in jobs})


# ---- the test sign-in account (`test_signin`, docs/env-up.md cases 29 to 33) ----

def ts_register(repo="root", env="e2e", retire=False, ui=None, **kw):
    """po_register with test_signin on `api` (and, with `ui`, a second one on `issuer`)."""
    reg = po_register(**kw)
    # the testers are derived only from a register the validator accepts, so this one declares its accounts
    reg["service_accounts"] = [{"name": n, "description": n} for n in ALL_NAMES if not n.startswith("shared-")]
    ts = {"repo": repo, "environment": env}
    if retire:
        ts["retire"] = True
    reg["repos"][1]["deploys"][0]["test_signin"] = ts
    if ui:
        reg["repos"][2]["deploys"][0].update(env_secret=True, test_signin=ui)
    return reg


TS_NAMES = ALL_NAMES + ("api-tester",)
ENV_CALL = "gh api repos/Example-Org/root/environments/e2e"
RULE_CALL = ENV_CALL + "/deployment-branch-policies?per_page=100"
CUSTOM = json.dumps({"name": "e2e", "deployment_branch_policy": {"protected_branches": False,
                                                               "custom_branch_policies": True}})


def rules(*kinds):
    return json.dumps({"total_count": len(kinds),
                       "branch_policies": [{"name": "main" if k == "branch" else "v*", "type": k} for k in kinds]})


def ts_verdict(overrides=(), reg=None, names=TS_NAMES, env_out=CUSTOM, rule_out=None, env=None, **kw):
    table = list(overrides) + [{"m": "service-accounts list", "out": acct_list(names)},
                               {"x": ENV_CALL, "out": env_out},
                               {"x": RULE_CALL, "out": rules("branch") if rule_out is None else rule_out}]
    e = {"GITHUB_REPOSITORY": "Example-Org/root", "STUB_STRICT_GH": "1"}
    e.update(env or {})
    return po_verdict(table, env=e, reg=reg or ts_register(), **kw)


def gh_calls(r):
    return [l for l in r["log"].splitlines() if l.startswith("gh ")]


def counted(n, m):
    return f"verdict: {n} test sign-in Environment(s) checked, {m} retired pair(s) not read\n"


def test_signin_doctor_cases():
    print("test sign-in: doctor B12 (case 30)")
    for label, retire in (("a live", False), ("a retired", True)):
        reg = ts_register(retire=retire)
        r = po_gcp([{"m": "service-accounts list", "out": acct_list(TS_NAMES, desc={"api-tester": ""})}], reg=reg)
        one_error(f"30 B12: {label} tester without the marker fails naming it", r, "B12",
                  "`api-tester` already exists in `proj` and is not marked `[project-owned]`",
                  "F6 never adopts an account")
        r = po_gcp([{"m": "service-accounts list", "out": acct_list(TS_NAMES)}], reg=reg)
        check(f"30 B12: {label} tester with the marker passes", r["rc"] == 0 and "ok   B12" in r["out"],
              f"{r['out']} {r['err']}")
        r = po_gcp(reg=reg)
        check(f"30 B12: {label} tester not in the list passes", r["rc"] == 0 and "ok   B12" in r["out"],
              f"{r['out']} {r['err']}")
    r = po_gcp([{"m": "service-accounts list", "out": acct_list(TS_NAMES, desc={"api-tester": ""})}],
               reg=register(), deploy_reg=ts_register())
    one_error("30 B12: the testers come from the deploy register", r, "B12", "`api-tester`")
    r = po_gcp([{"m": "service-accounts list", "out": acct_list(TS_NAMES, desc={"api-tester": ""})}])
    check("30 B12: without test_signin a `-tester` of that name is not looked at", r["rc"] == 0, r["out"] + r["err"])


def test_signin_verdict_cases():
    print("test sign-in: verdict V1 (case 30)")
    r = ts_verdict(names=ALL_NAMES)
    one_error("30 V1: a live tester that is missing is waited for, then fails", r, "V1",
              "`api-tester` does not exist in `proj`", "F6 did not create it: read the f6 job log")
    check("30 ... 22 list reads, a progress line naming the tester, no Environment read",
          count(r["log"], "service-accounts list") == 22 and "waiting for api-tester@proj." in r["err"]
          and not gh_calls(r), r["err"])
    r = ts_verdict(names=ALL_NAMES, reg=ts_register(retire=True))
    check("30 V1: a retired tester that is missing passes", r["rc"] == 0 and
          count(r["log"], "service-accounts list") == 1, f"{r['out']} {r['err']}")
    r = ts_verdict([{"m": "service-accounts list", "out": acct_list(TS_NAMES, desc={"api-tester": ""})}])
    one_error("30 V1: a live tester without the marker fails at once", r, "V1",
              "`api-tester` exists in `proj` but is not marked `[project-owned]`")
    check("30 ... one list read", count(r["log"], "service-accounts list") == 1, r["log"])
    r = ts_verdict([{"m": "service-accounts list", "out": acct_list(TS_NAMES, desc={"api-tester": ""})}],
                   reg=ts_register(retire=True))
    check("30 V1: a retired tester without the marker is not V1's", r["rc"] == 0, f"{r['out']} {r['err']}")

    print("test sign-in: V6, the caller (case 31)")
    missing_fix = ("Fix: create Environment e2e on Example-Org/root with a branch or tag rule, then re-run env-up")
    rule_text = "::error::V6 root: Environment e2e has no branch or tag rule: any branch could sign in as api-tester. " \
                "Fix: add a branch or tag rule to Environment e2e of Example-Org/root, then re-run env-up"
    r = ts_verdict()
    check("31 one branch rule passes, with the count line before the closing line",
          r["rc"] == 0 and in_order(r["out"], counted(1, 0), "verdict: every account, act-as line"),
          f"{r['out']} {r['err']}")
    check("31 ... exactly the two reads, no write", gh_calls(r) == [ENV_CALL, RULE_CALL]
          and no_writes(r["log"])[0], r["log"])
    r = ts_verdict(rule_out=rules("tag"))
    check("31 one tag rule passes", r["rc"] == 0 and counted(1, 0) in r["out"], f"{r['out']} {r['err']}")
    r = ts_verdict([{"x": ENV_CALL, "rc": 1, "err": "gh: Not Found (HTTP 404)"}])
    errs = errors(r)
    check("31 HTTP 404: the exact does-not-exist line",
          r["rc"] == 1 and errs == ["::error::V6 root: Environment e2e does not exist: a job that names it would "
                                    "create it with no rule, and any branch could sign in as api-tester. "
                                    + missing_fix], errs)
    check("31 ... no count line, no closing line", "verdict:" not in r["out"], r["out"])
    for label, kw in (("no deployment_branch_policy", {"env_out": json.dumps({"deployment_branch_policy": None})}),
                      ("protected branches only", {"env_out": json.dumps({"deployment_branch_policy": {
                          "protected_branches": True, "custom_branch_policies": False}})}),
                      ("an empty policy list", {"rule_out": rules()})):
        r = ts_verdict(**kw)
        check(f"31 {label}: the no-rule line", r["rc"] == 1 and errors(r) == [rule_text], f"{errors(r)} {r['err']}")
    fix = ("Fix: the verdict reads it with GITHUB_TOKEN, as check A3 does: see that the caller grants actions: read, "
           "then re-run env-up")
    head = "::error::V6 CANNOT-VERIFY Environment e2e on Example-Org/root: "
    for call, label in ((ENV_CALL, "the Environment"), (RULE_CALL, "the policies")):
        for code in ((403, 500) if call == ENV_CALL else (403, 404, 500)):
            r = ts_verdict([{"x": call, "rc": 1, "err": f"gh: nope\n(HTTP {code})"}])
            check(f"31 HTTP {code} on {label}: CANNOT-VERIFY, never a pass",
                  r["rc"] == 1 and errors(r) == [f"{head}gh: nope (HTTP {code}). {fix}"], f"{errors(r)} {r['err']}")
    for label, kw in (("an Environment answer that is not JSON", {"env_out": "<html>"}),
                      ("an empty Environment answer", {"env_out": ""}),
                      ("a policy answer without branch_policies", {"rule_out": "{}"}),
                      ("an empty policy answer", {"rule_out": ""})):
        r = ts_verdict(**kw)
        check(f"31 {label}: CANNOT-VERIFY", r["rc"] == 1 and len(errors(r)) == 1 and errors(r)[0].startswith(head),
              f"{errors(r)} {r['err']}")

    print("test sign-in: V6, a rule that matches every branch (case 31a)")
    def policies(*entries):
        return json.dumps({"total_count": len(entries), "branch_policies": list(entries)})

    def branch(name):
        return {"name": name, "type": "branch"}

    def tag(name):
        return {"name": name, "type": "tag"}

    kinds = {"branch": "branches", "tag": "tags"}

    def wide_line(name, kind):
        return (f"::error::V6 root: Environment e2e has the {kind} rule `{name}`, which names no {kind} (only *, ? and /): "
                f"any {kind} of that shape could sign in as api-tester. Fix: replace the {kind} rule `{name}` of "
                f"Environment e2e of Example-Org/root with the {kinds[kind]} that may sign in, then re-run env-up")

    wide_names = ("*", "**", "**/*", "*/*", "*/**/*", "?", "??", "?*", "?*/?")
    for kind, rule in (("branch", branch), ("tag", tag)):
        for name in wide_names:
            r = ts_verdict(rule_out=policies(rule(name)))
            check(f"31a the {kind} rule {name} is refused", r["rc"] == 1 and errors(r) == [wide_line(name, kind)]
                  and "verdict:" not in r["out"], f"{errors(r)} {r['out']}")
        r = ts_verdict(rule_out=policies(branch("main"), rule("*")))
        check(f"31a a match-all {kind} rule beside a named one is refused",
              r["rc"] == 1 and errors(r) == [wide_line("*", kind)], errors(r))
        for name in ("main", "release/*", "v*", "*-stable", "release/**/*", "v?", "[ab]*"):
            r = ts_verdict(rule_out=policies(rule(name)))
            check(f"31a accepted twin: the {kind} rule {name} passes", r["rc"] == 0 and counted(1, 0) in r["out"],
                  f"{r['out']} {r['err']}")
    not_whole = f"{head}the list of deployment branch policies is not whole. {fix}"
    for label, extra, entries in (("larger than the list", {"total_count": 2}, [branch("main")]),
                                  ("larger than an empty list", {"total_count": 1}, []),
                                  ("missing", {}, [branch("main")]),
                                  ("a string", {"total_count": "1"}, [branch("main")]),
                                  ("null", {"total_count": None}, [branch("main")])):
        r = ts_verdict(rule_out=json.dumps(dict(extra, branch_policies=entries)))
        check(f"31a total_count {label}: CANNOT-VERIFY", r["rc"] == 1 and errors(r) == [not_whole],
              f"{errors(r)} {r['out']}")
    r = ts_verdict(rule_out=policies(*[branch(f"release/{n}") for n in range(100)]))
    check("31a 100 rules, all read by one call, pass", r["rc"] == 0 and gh_calls(r) == [ENV_CALL, RULE_CALL],
          f"{r['out']} {r['err']}")
    for label, entry in (("null", None), ("an empty object", {}), ("a string", "x"), ("no type", {"name": "main"}),
                         ("no name", {"type": "branch"}), ("a name that is not a string", {"name": 1, "type": "branch"}),
                         ("an empty name", {"name": "", "type": "branch"})):
        for where, entries in (("alone", (entry,)), ("beside a good one", (branch("main"), entry))):
            r = ts_verdict(rule_out=policies(*entries))
            check(f"31a a policy entry that is {label}, {where}: CANNOT-VERIFY",
                  r["rc"] == 1 and errors(r) == [f"{head}a deployment branch policy has no name or no type. {fix}"],
                  f"{errors(r)} {r['out']}")

    print("test sign-in: V6, another repository (case 32)")
    other = ts_register(repo="api")
    r = ts_verdict(reg=other)
    one_error("32 not listed (the repo lists only stage)", r, "V6",
              "api: Environment e2e is not in repos.yaml: list it there, so that its rule is written and read. "
              "Fix: add e2e under environments of api in repos.yaml, with branches or tags, then re-run env-up")
    r = ts_verdict(reg=ts_register(repo="elsewhere"))
    one_error("32 a repo that is not in the register at all", r, "V6", "elsewhere: Environment e2e is not in repos.yaml")

    def env_reg(mode=None, default="enforce", entry="e2e"):
        reg = env_register(defaults={"mode": default})
        reg["repos"][1].pop("mode")
        if mode:
            reg["repos"][1]["mode"] = mode
        reg["repos"][1]["environments"] = [entry]
        return reg

    for label, ereg in (("its own mode", env_reg(mode="report")), ("defaults.mode", env_reg(default="report")),
                        ("no mode at all", env_reg(default=None))):
        r = ts_verdict(reg=ereg, deploy_reg=other)
        one_error(f"32 listed, in report by {label}", r, "V6",
                  "api: Environment e2e is listed in repos.yaml, but api is in report there: F9 wrote no rule in "
                  "this run. Fix: switch api to enforce by a register PR (repos-register.md section 4), "
                  "then re-run env-up")
    for label, ereg in (("a string entry", env_reg(mode="enforce", default="report")),
                        ("a mapping entry", env_reg(entry={"name": "e2e", "tags": ["v*"]}))):
        r = ts_verdict(reg=ereg, deploy_reg=other)
        check(f"32 listed and in enforce ({label}) passes, no read of GitHub",
              r["rc"] == 0 and counted(1, 0) in r["out"] and not gh_calls(r), f"{r['out']} {r['err']}")
    def listed(**rule):
        return env_reg(entry=dict({"name": "e2e"}, **rule))

    for kind, key, other_name in (("branch", "branches", "main"), ("tag", "tags", "v*")):
        for name in ("*", "**", "**/*", "??", "?*/?"):
            for names in ([name], [other_name, name]):
                r = ts_verdict(reg=listed(**{key: names}), deploy_reg=other)
                one_error(f"32a another repository, {key} {names} in the register F9 read: refused", r, "V6",
                          f"api: Environment e2e is listed in repos.yaml with the {kind} rule `{name}`, which names no "
                          f"{kind} (only *, ? and /): any {kind} of that shape could sign in as api-tester. Fix: replace "
                          f"`{name}` under {key} of e2e of api in repos.yaml with the {key} that may sign in, then "
                          "re-run env-up: F9 removes the old rule")
    for label, ereg in (("main, release/* and v*", listed(branches=["main", "release/*", "v*"])),
                        ("tags main, release/* and v*", listed(tags=["main", "release/*", "v*"])),
                        ("a named branch and a named tag", listed(branches=["main"], tags=["v*"]))):
        r = ts_verdict(reg=ereg, deploy_reg=other)
        check(f"32a accepted twin: {label} passes", r["rc"] == 0 and counted(1, 0) in r["out"],
              f"{r['out']} {r['err']}")
    foreign = env_reg()
    foreign["org"] = "Other-Org"
    r = ts_verdict(reg=foreign, deploy_reg=other)
    one_error("32b the register F9 read is for another org: its same-named repository does not count", r, "V6",
              "api: Environment e2e: repos.yaml is for the org Other-Org, not Example-Org: what it lists says nothing "
              "about Example-Org/api. Fix: point register_path at a register of Example-Org that lists e2e under "
              "environments of api, then re-run env-up")
    foreign = env_register()
    foreign["org"] = "Other-Org"
    r = ts_verdict(reg=foreign, deploy_reg=ts_register())
    check("32b accepted twin: the caller's own repository is read from GitHub, whatever the other register's org",
          r["rc"] == 0 and gh_calls(r) == [ENV_CALL, RULE_CALL], f"{r['out']} {r['err']}")
    r = ts_verdict(env={"GITHUB_REPOSITORY": "example-org/root"})
    one_error("32 the caller is matched exactly: another case is another repository", r, "V6", "is not in repos.yaml")
    check("32 ... and is not read", not gh_calls(r), r["log"])

    print("test sign-in: V6, retired and order (case 33)")
    r = ts_verdict(reg=ts_register(retire=True))
    check("33 a retired pair is not read and is counted", r["rc"] == 0 and counted(0, 1) in r["out"]
          and not gh_calls(r), f"{r['out']} {r['err']}")
    reg = ts_register(retire=True, ui={"repo": "root", "environment": "e2e"})
    r = ts_verdict(reg=reg, names=ALL_NAMES + ("issuer-tester",))
    check("33 one live, one retired", r["rc"] == 0 and counted(1, 1) in r["out"]
          and gh_calls(r) == [ENV_CALL, RULE_CALL], f"{r['out']} {r['err']}")
    reg = ts_register(repo="api", ui={"repo": "root", "environment": "e2e"})
    r = ts_verdict(reg=reg, names=TS_NAMES + ("issuer-tester",))
    one_error("33 register order: the first gap ends the run", r, "V6", "api: Environment e2e is not in")
    check("33 ... the second pair is not read", not gh_calls(r), r["log"])
    r = ts_verdict(env={"F9_CHANGES": "{"})
    one_error("33 V5 runs before V6", r, "V5", "malformed")
    check("33 ... no Environment read", not gh_calls(r), r["log"])

    print("test sign-in: no key (case 29)")
    r = ts_verdict(reg=po_register())
    check("29 no test_signin: no V6, no count line, no gh call",
          r["rc"] == 0 and "V6" not in r["out"] + r["err"] and "test sign-in" not in r["out"] + r["err"] + r["summary"]
          and not gh_calls(r), f"{r['out']} {r['err']} {r['log']}")


def test_signin_structure_cases():
    print("test sign-in: the workflow")
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    check("the verdict job has contents: read, actions: read, id-token: write and nothing else",
          jobs["verdict"].get("permissions") == {"contents": "read", "actions": "read", "id-token": "write"},
          jobs["verdict"].get("permissions"))
    vstep = next(s for s in jobs["verdict"]["steps"] if s.get("name", "").startswith("Verdict"))
    check("the verdict step has GH_TOKEN: github.token", vstep["env"].get("GH_TOKEN") == "${{ github.token }}",
          vstep["env"])
    named = {j: v.get("environment") for j, v in jobs.items() if "environment" in v}
    check("no job names any Environment but the environment input",
          all(v == "${{ inputs.environment }}" for v in named.values()), named)
    docs = (ROOT / "docs" / "env-up.md").read_text()
    caller = docs.split("## Caller example", 1)[1].split("jobs:", 1)[0]
    check("the documented caller permissions include actions: read", "  actions: read\n" in caller, caller)


def project_owned_cases():
    test_signin_doctor_cases()
    test_signin_verdict_cases()
    test_signin_structure_cases()
    mode_off_cases()
    facts_cases()
    job_facts_cases()
    mode_doctor_cases()
    mode_verdict_cases()
    mode_structure_cases()


# ---- the deployer's Environment check (docs/env-up.md "The deployer's Environment check", repos-register.md 14) ----

POOL_PATH = "//iam.googleapis.com/projects/123456789012/locations/global/workloadIdentityPools/github/"
DEPLOYER_ENV = {"SA": SA, "PROJECT_NUMBER": "123456789012", "POOL": "github",
                "GITHUB_REPOSITORY": "Example-Org/root", "REPOS_RETRY_SLEEP_SECONDS": "0"}
CASE_TABLE = ROOT / "tests" / "fixtures-main-only" / "cases.json"


def subject_line(repo="api", env="stage", org="Example-Org"):
    return f"principal:{POOL_PATH}subject/repo:{org}/{repo}:environment:{env}"


def whole_line(repo="api"):
    return f"principalSet:{POOL_PATH}attribute.repository/Example-Org/{repo}"


def wif(*members):
    return json.dumps({"bindings": [{"role": "roles/iam.workloadIdentityUser", "members": list(members)}]})


def entry(name="stage", **kw):
    return dict({"name": name, "branches": ["main"]}, **kw)


def pair_repo(name="api", service="api", env="stage", environments=None, linked=True, **kw):
    """One repo with one cloud_run service; `env` None is a service without the key."""
    dep = {"cloud_run": service, "region": "europe-west1", "runtime_service_account": f"{service}-run"}
    if env is not None:
        dep["environment"] = env
    repo = {"name": name, "environments": [entry(env or "stage")] if environments is None else environments,
            "deploys": [dep]}
    if linked:
        repo["gcp"] = {"service_accounts": [f"{service}-deployer"]}
    repo.update(kw)
    return repo


def pairs_register(*repos, **kw):
    reg = {"version": 1, "org": "Example-Org", "defaults": {"mode": "enforce"},
           "repos": list(repos) or [pair_repo()]}
    reg.update(kw)
    return reg


def dverdict(policies=None, reg=None, overrides=(), env=None, live=None, live_env="stage", live_repo="api", **kw):
    """The verdict with one policy per deployer (`policies`: service -> members; default the subject line of
    `api` only). `live`: the rule GitHub holds for the calling repo, which then is `live_repo`."""
    table = list(overrides)
    for service, members in (policies if policies is not None else {"api": [subject_line()]}).items():
        table.append({"m": f"get-iam-policy {service}-deployer@", "out": wif(*members)})
    e = dict(DEPLOYER_ENV)
    if live is not None:
        call = f"gh api repos/Example-Org/{live_repo}/environments/{live_env}"
        table += [{"x": call, "out": CUSTOM},
                  {"x": call + "/deployment-branch-policies?per_page=100",
                   "out": json.dumps({"total_count": len(live), "branch_policies": live})}]
        e.update({"GITHUB_REPOSITORY": f"Example-Org/{live_repo}", "STUB_STRICT_GH": "1"})
    e.update(env or {})
    return verdict(table, env=e, reg=reg or pairs_register(), **kw)


def count_line(d=0, limited=0, waiting=0, another=0, open_=0, unlinked=0, tags=0):
    return (f"verdict: {d} deployer(s): {limited} limited, {waiting} waiting for the prune, {another} with another "
            f"sign-in line, {open_} open, {unlinked} key without a link, {tags} with a tag rule")


def passes_with(name, r, **counts):
    line = count_line(**counts)
    check(name, r["rc"] == 0 and line in r["out"].splitlines() and not errors(r),
          f"rc={r['rc']} want={line} out={r['out']} err={r['err']}")


def v6_covers_every_deployer_pair():
    print("deployer: every pair")
    reg = pairs_register(pair_repo(), pair_repo("ui", "issuer"))
    ui = subject_line("ui")
    r = dverdict({"api": [subject_line()], "issuer": [ui]}, reg)
    passes_with("v6_covers_every_deployer_pair: two pairs, both limited", r, d=2, limited=2)
    check("v6_covers_every_deployer_pair: one policy read per deployer, no write",
          count(r["log"], "get-iam-policy api-deployer@") == 1 and count(r["log"], "get-iam-policy issuer-deployer@") == 1
          and no_writes(r["log"])[0], r["log"])
    r = dverdict({"api": [subject_line()], "issuer": [whole_line("ui")]}, reg)
    one_error("v6_covers_every_deployer_pair: the second pair without its subject line fails", r, "V6",
              "issuer-deployer has no sign-in line for Environment stage of Example-Org/ui. "
              "Fix: F5 did not write it: read the f5 job log, then re-run env-up")
    r = dverdict({"api": [subject_line(env="prod")], "issuer": [ui]}, reg)
    one_error("v6_covers_every_deployer_pair: an old subject line is not this pair's", r, "V6",
              "api-deployer has no sign-in line")
    r = dverdict(reg=reg, overrides=[{"m": "get-iam-policy api-deployer@", "rc": 1, "err": "INTERNAL: boom"}])
    one_error("v6_covers_every_deployer_pair: a failed policy read is CANNOT-VERIFY", r, "V6",
              "CANNOT-VERIFY the policy of `api-deployer`", "Fix: read the f5 job log, then re-run env-up")


def v6_a_read_never_eats_the_list():
    print("deployer: a CLI that reads its stdin")
    reg = pairs_register(pair_repo(), pair_repo("ui", "issuer"))
    r = dverdict({"api": [subject_line()], "issuer": [subject_line("ui")]}, reg, env={"STUB_EAT_STDIN": "1"})
    passes_with("v6_a_read_never_eats_the_list: gcloud", r, d=2, limited=2)
    two = pair_repo()
    two["deploys"].append(dict(two["deploys"][0], cloud_run="issuer", runtime_service_account="issuer-run"))
    two["gcp"]["service_accounts"].append("issuer-deployer")
    r = dverdict({"api": [subject_line()], "issuer": [subject_line()]}, pairs_register(two),
                 live=[{"name": "main", "type": "branch"}], env={"STUB_EAT_STDIN": "1"})
    passes_with("v6_a_read_never_eats_the_list: gh and gcloud", r, d=2, limited=2)


def v6_deployer_pairs_examined_outside_the_mode():
    print("deployer: outside the mode, and in it")
    r = dverdict()
    check("v6_deployer_pairs_examined_outside_the_mode: the line is in the log, before the closing line",
          r["rc"] == 0 and in_order(r["out"], count_line(1, limited=1), "verdict: every deployer, deployed_by line"),
          f"{r['out']} {r['err']}")
    check("v6_deployer_pairs_examined_outside_the_mode: the policy was read",
          count(r["log"], "get-iam-policy api-deployer@") == 1, r["log"])
    reg = ts_register()
    reg["repos"][1]["gcp"] = {"service_accounts": ["api-deployer"]}
    reg["repos"][1]["deploys"][0]["environment"] = "stage"
    r = ts_verdict([{"m": "get-iam-policy api-deployer@", "out": wif(subject_line())}], reg=reg, env=DEPLOYER_ENV | {
        "GITHUB_REPOSITORY": "Example-Org/root"})
    check("v6_deployer_pairs_examined_outside_the_mode: in the mode it follows the test sign-in count line",
          r["rc"] == 0 and in_order(r["out"], counted(1, 0), count_line(1, limited=1),
                                    "verdict: every account, act-as line"), f"{r['out']} {r['err']}")


def v6_deployer_environment_not_listed_fails():
    print("deployer: not listed")
    listed = "Fix: add stage under environments of api in repos.yaml, with branches or tags, then re-run env-up"
    text = "api: Environment stage is not in repos.yaml: list it there, so that its rule is written and read"
    r = dverdict(reg=pairs_register(pair_repo(environments=[entry("prod")])))
    one_error("v6_deployer_environment_not_listed_fails: another Environment only", r, "V6", text, listed)
    check("v6_deployer_environment_not_listed_fails: the policy is not read",
          count(r["log"], "get-iam-policy api-deployer@") == 0, r["log"])
    r = dverdict(deploy_reg=pairs_register(), reg=pairs_register(pair_repo("ui", "issuer")))
    one_error("v6_deployer_environment_not_listed_fails: the repo is not in the register F9 read", r, "V6", text, listed)
    r = dverdict(deploy_reg=pairs_register(), reg=pairs_register(org="Other-Org"))
    one_error("v6_deployer_environment_not_listed_fails: a register of another org", r, "V6",
              "repos.yaml is for the org Other-Org, not Example-Org")
    r = dverdict(reg=pairs_register(pair_repo(environments=[entry("prod")])), live=[])
    one_error("v6_deployer_environment_not_listed_fails: the calling repo is judged by the register too", r, "V6", text)


def v6_deployer_environment_without_a_rule_fails():
    print("deployer: no rule")
    r = dverdict(reg=pairs_register(pair_repo(environments=[entry(branches=[])])))
    one_error("v6_deployer_environment_without_a_rule_fails: no rule in the register", r, "V6",
              "api: the environments list of api is refused in repos.yaml: environment stage needs at least one of "
              "branches or tags: no rule of it can be trusted, and any branch could sign in as api-deployer. "
              "Fix: correct environments of api in repos.yaml, then re-run env-up")
    r = dverdict(reg=pairs_register(pair_repo(environments=[entry(), entry("prod", main_only="yes")])))
    one_error("v6_deployer_environment_without_a_rule_fails: a main_only that is not a boolean", r, "V6",
              "environment prod: main_only must be true or false")
    r = dverdict(reg=pairs_register(pair_repo(
        environments=[entry(), entry("prod", tags=["v*"], main_only=True)])))
    one_error("v6_deployer_environment_without_a_rule_fails: another entry breaks main_only", r, "V6",
              "environment prod: main_only allows only the default branch main: remove the tag rule v*")
    r = dverdict(reg=pairs_register(pair_repo(environments=[entry(branches=["**/*"])])))
    one_error("v6_deployer_environment_without_a_rule_fails: a rule that names nothing", r, "V6",
              "api: Environment stage is listed in repos.yaml with the branch rule `**/*`, which names no branch",
              "could sign in as api-deployer", "F9 removes the old rule")
    for label, out, text in (
            ("the live Environment does not exist", None, "api: Environment stage does not exist"),
            ("the live Environment has no rule", [], "api: Environment stage has no branch or tag rule: any branch could "
                                                     "sign in as api-deployer"),
            ("the live rule names nothing", [{"name": "*", "type": "tag"}],
             "api: Environment stage has the tag rule `*`, which names no tag")):
        missing_env = [] if out is not None else [
            {"x": "gh api repos/Example-Org/api/environments/stage", "rc": 1, "err": "gh: Not Found (HTTP 404)"}]
        r = dverdict(live=out or [], overrides=missing_env)
        one_error(f"v6_deployer_environment_without_a_rule_fails: {label}", r, "V6", text)


def v6_deployer_repo_in_report_mode_fails():
    print("deployer: report")
    for label, reg in (("its own mode", pairs_register(pair_repo(mode="report"))),
                       ("the default mode", pairs_register(defaults={}))):
        r = dverdict(reg=reg)
        one_error(f"v6_deployer_repo_in_report_mode_fails: {label}", r, "V6",
                  "api: Environment stage is listed in repos.yaml, but api is in report there: F9 wrote no rule in "
                  "this run", "Fix: switch api to enforce by a register PR")


def v6_open_deployer_is_counted_not_failed():
    print("deployer: open")
    reg = pairs_register(pair_repo(env=None))
    r = dverdict({}, reg)
    passes_with("v6_open_deployer_is_counted_not_failed: exit 0", r, d=1, open_=1)
    check("v6_open_deployer_is_counted_not_failed: no annotation, nothing of it read, the line in the summary",
          "::" not in r["out"] + r["err"] and count(r["log"], "get-iam-policy api-deployer@") == 0
          and count_line(1, open_=1) in r["summary"].splitlines(), f"{r['out']} {r['log']} {r['summary']}")
    r = dverdict({}, pairs_register(pair_repo(env=None, linked=False)))
    passes_with("v6_open_deployer_is_counted_not_failed: no key and not listed is not counted", r)


def v6_whole_repo_line_live_counts_as_waiting():
    print("deployer: waiting for the prune")
    for label, other in (("the whole-repo line", whole_line()), ("an old subject line", subject_line(env="prod"))):
        r = dverdict({"api": [subject_line(), other]})
        passes_with(f"v6_whole_repo_line_live_counts_as_waiting: {label}: P, not limited", r, d=1, waiting=1)
    r = dverdict({"api": [subject_line(), whole_line("elsewhere"), whole_line()]})
    passes_with("v6_whole_repo_line_live_counts_as_waiting: P wins over another line", r, d=1, waiting=1)


def v6_key_without_a_link_is_counted():
    print("deployer: key without a link")
    r = dverdict({}, pairs_register(pair_repo(linked=False)))
    passes_with("v6_key_without_a_link_is_counted: U", r, d=1, unlinked=1)
    check("v6_key_without_a_link_is_counted: its policy is not read",
          count(r["log"], "get-iam-policy api-deployer@") == 0, r["log"])


def v6_another_sign_in_line_has_its_own_count():
    print("deployer: another sign-in line")
    others = (("another repository's whole-repo line", whole_line("elsewhere")),
              ("another repository's subject line", subject_line("elsewhere")),
              ("a repository whose name starts with this one's", whole_line("api-two")),
              ("the whole pool", f"principalSet:{POOL_PATH}*"),
              ("this repository in the id form", subject_line("api@42")))
    for label, other in others:
        r = dverdict({"api": [subject_line(), other]})
        passes_with(f"v6_another_sign_in_line_has_its_own_count: {label}: A, never P or L", r, d=1, another=1)
    elsewhere = whole_line("elsewhere").replace("/workloadIdentityPools/github/", "/workloadIdentityPools/other/")
    r = dverdict({"api": [subject_line(), elsewhere, "serviceAccount:" + SA]})
    passes_with("v6_another_sign_in_line_has_its_own_count: a line of another pool is not read into it", r,
                d=1, limited=1)
    reg = pairs_register(pair_repo(), pair_repo("ui", "issuer"), pair_repo("ledger", "worker"),
                         pair_repo("open", "open", env=None), pair_repo("loose", "loose", linked=False))
    deployed_by = [{"m": f"get-iam-policy {s}-run@", "out": policy(f"{s}-deployer@proj.{DOM}")}
                   for s in ("worker", "open", "loose")]
    r = dverdict({"api": [subject_line()], "issuer": [subject_line("ui"), whole_line("ui")],
                  "worker": [subject_line("ledger"), whole_line()]}, reg, overrides=deployed_by)
    passes_with("v6_another_sign_in_line_has_its_own_count: D is the sum of its parts", r,
                d=5, limited=1, waiting=1, another=1, open_=1, unlinked=1)
    check("v6_another_sign_in_line_has_its_own_count: the count line is one line of the job summary",
          count_line(5, 1, 1, 1, 1, 1) in r["summary"].splitlines(), r["summary"])


def v6_tag_rule_counted_not_failed():
    print("deployer: a tag rule without main_only")
    reg = pairs_register(pair_repo(environments=[entry(tags=["v*"])]))
    r = dverdict(reg=reg)
    passes_with("v6_tag_rule_counted_not_failed: another repository: the register's tags", r, d=1, limited=1, tags=1)
    r = dverdict({"api": [subject_line(), whole_line()]}, reg)
    passes_with("v6_tag_rule_counted_not_failed: counted beside P", r, d=1, waiting=1, tags=1)
    r = dverdict(live=[{"name": "main", "type": "branch"}, {"name": "v*", "type": "tag"}])
    passes_with("v6_tag_rule_counted_not_failed: the calling repo: the live rule", r, d=1, limited=1, tags=1)
    r = dverdict(reg=reg, live=[{"name": "main", "type": "branch"}])
    passes_with("v6_tag_rule_counted_not_failed: the calling repo with no live tag is not counted", r, d=1, limited=1)


def v6_tag_rule_fails_when_main_only():
    print("deployer: main_only")
    r = dverdict(reg=pairs_register(pair_repo(environments=[entry(tags=["v*"], main_only=True)])))
    one_error("v6_tag_rule_fails_when_main_only: the register's tag", r, "V6",
              "api: Environment stage is main_only in repos.yaml, but lists the tag rule `v*`: only the default "
              "branch main may sign in as api-deployer. Fix: remove `v*` under tags of stage of api in repos.yaml, "
              "then re-run env-up")
    reg = pairs_register(pair_repo(environments=[entry(main_only=True)]))
    for label, extra, kind in (("a live tag rule", {"name": "v*", "type": "tag"}, "tag"),
                               ("a second live branch", {"name": "release/*", "type": "branch"}, "branch")):
        r = dverdict(reg=reg, live=[{"name": "main", "type": "branch"}, extra])
        one_error(f"v6_tag_rule_fails_when_main_only: {label}", r, "V6",
                  f"api: Environment stage is main_only in repos.yaml, but its live rule holds the {kind} rule "
                  f"`{extra['name']}`: only the default branch main may sign in as api-deployer. Fix: remove the {kind} "
                  f"rule `{extra['name']}` from Environment stage of Example-Org/api, then re-run env-up")


def main_only_case_table_v6_column():
    print("deployer: the shared case table, V6 column")
    cases = json.loads(CASE_TABLE.read_text())["cases"]
    examined, wrong = 0, []
    for c in cases:
        kw = {} if c["default_branch"] is None else {"default_branch": c["default_branch"]}
        env = c["entry"]["name"]
        r = dverdict({"api": [subject_line(env=env)]},
                     pairs_register(pair_repo(env=env, environments=[c["entry"], *c.get("beside", [])], **kw)),
                     live=c["live"], live_env=env)
        examined += 1
        if c["expect"]["v6"] == "pass":
            ok = r["rc"] == 0 and count_line(1, limited=1, tags=int(c["expect"]["tag_counted"])) in r["out"]
        else:
            errs = errors(r)
            ok = r["rc"] == 1 and len(errs) == 1 and errs[0].startswith("::error::V6 ") and "CANNOT-VERIFY" not in errs[0]
        if not ok:
            wrong.append((c["id"], r["rc"], errors(r), r["out"][-200:], r["err"][-200:]))
    print(f"main_only_case_table_v6_column: examined {examined} of {len(cases)} cases")
    check(f"main_only_case_table_v6_column: examined {examined} of {len(cases)}",
          examined == len(cases) == 14 and not wrong, wrong)


def deployer_structure_cases():
    print("deployer: the workflow")
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    vstep = next(s for s in jobs["verdict"]["steps"] if s.get("name", "").startswith("Verdict"))
    check("the verdict step gets the project number and the pool through env:",
          vstep["env"].get("PROJECT_NUMBER") == "${{ inputs.project_number }}"
          and vstep["env"].get("POOL") == "${{ inputs.pool }}", vstep["env"])
    f5 = jobs["f5-wif-link"]["with"]
    check("F5 is handed the register F9 reads, and never prune",
          f5.get("environments_register_path") == "${{ inputs.register_path }}" and "prune" not in f5, f5)


def deployer_cases():
    for fn in (v6_covers_every_deployer_pair, v6_a_read_never_eats_the_list, v6_deployer_pairs_examined_outside_the_mode,
               v6_deployer_environment_not_listed_fails, v6_deployer_environment_without_a_rule_fails,
               v6_deployer_repo_in_report_mode_fails, v6_open_deployer_is_counted_not_failed,
               v6_whole_repo_line_live_counts_as_waiting, v6_key_without_a_link_is_counted,
               v6_another_sign_in_line_has_its_own_count, v6_tag_rule_counted_not_failed,
               v6_tag_rule_fails_when_main_only, main_only_case_table_v6_column, deployer_structure_cases):
        fn()


def probe_cases():
    """probe_permissions, the testIamPermissions probe under `testperms`, sourced from a copy of
    actions/env-up alone: the doctor needs no other action beside it."""
    curl = ('#!/usr/bin/env bash\nprintf "%s\\n" "$@" >> "$LOG"\n'
            '[ -z "${FAIL:-}" ] || exit 7\nprintf "%s\\n%s" "$BODY" "$CODE"\n')
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copytree(ACT, tmp / "env-up")
        (tmp / "curl").write_text(curl)
        (tmp / "curl").chmod(0o755)

        def probe(body="{}", code="200", fail=""):
            log = tmp / "curl.log"
            log.write_text("")
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}", LOG=str(log), BODY=body, CODE=code, FAIL=fail)
            p = subprocess.run(["bash", "-c", '. "$1"; rc=0; probe_permissions tok https://x.invalid/p a.get b.get >"$2" || rc=$?\n'
                                'echo "$rc|$TP_HTTP|$TP_ERR"', "-", str(tmp / "env-up" / "lib.sh"), str(tmp / "out")],
                               capture_output=True, text=True, env=env)
            out = tmp / "out"
            return p.stdout.strip(), out.read_text().strip() if out.exists() else "", log.read_text(), p.stderr

        st, missing, log, err = probe('{"permissions": ["a.get"]}')
        check("probe: a 200 prints the permissions not granted", (st, missing) == ("0|200|", "b.get"), (st, missing, err))
        check("probe: it POSTs the permissions, with the token as a bearer header",
              all(s in log for s in ("-X\nPOST", "Authorization: Bearer tok", '{"permissions":["a.get","b.get"]}')), log)
        st, missing, _, err = probe('{"permissions": ["a.get", "b.get"]}')
        check("probe: all granted prints nothing", (st, missing) == ("0|200|", ""), (st, missing, err))
        st, _, _, err = probe('{"error": "a.get b.get"}', "403")
        check("probe: a non-200 returns 1 with the status and the body as the reason",
              st == '1|403|HTTP 403: {"error": "a.get b.get"}', (st, err))
        st, _, _, err = probe(fail="1")
        check("probe: a curl failure returns 2 with no status", st == "2||curl failed", (st, err))
        for body in ("<html>", "[]", '{"permissions": "a.get"}'):
            st, _, _, err = probe(body)
            check(f"probe: a 200 that is not the expected JSON ({body}) returns 1",
                  st == "1|200|HTTP 200: the answer is not the expected JSON", (st, err))


def main():
    probe_cases()
    doctor_cases()
    two_register_cases()
    verdict_cases()
    changes_cases()
    f9_changes_cases()
    structure_cases()
    project_owned_cases()
    deployer_cases()
    print(f"\n{CASES} checks, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
