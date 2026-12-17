#!/usr/bin/env python3
"""Step-body tests for cleanup-gar-images.yml, v8.2.0: the strict read of running images and
`live_image_projects` (docs/cleanup-gar-images.md, "Test cases for v8.2.0", cases 1 to 17).

The real `run:` bodies are taken from the workflow YAML and run under `bash -eo pipefail` with a stub `gcloud`
and a stub `curl` on PATH. Both stubs log every call and answer from a scenario file. The plan step runs on
the digests the collecting step wrote. Case 1 compares with tests/fixtures-cleanup-live/v810-result.json: the
digests and the delete plan that the UNCHANGED v8.1.0 workflow made from tests/fixtures-cleanup-live/world.json.

Usage:  python3 tests/run_cleanup_live_projects_tests.py
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures-cleanup-live"
WORKFLOW = Path(os.environ.get("CLEANUP_WORKFLOW") or ROOT / ".github" / "workflows" / "cleanup-gar-images.yml")
# The plan counts age_days from "now". The saved v8.1.0 plan was made with a clock between 2026-12-16 10:00 and
# 2026-12-17 10:00 UTC, so the test fixes the clock at this moment.
FROZEN_NOW = "2026-12-16T12:00:00+00:00"
VALIDATE = "Validate live_image_projects"
COLLECT = "Collect live image digests (all Services + Jobs)"
PLAN = "Compute delete-set (all images in repo)"
FAILURES = []
RAN = 0


def D(name):
    """A digest of the shape Google returns: sha256: plus 64 lower-case hex digits. The fixtures use readable names;
    this makes one digest of each."""
    return "sha256:" + hashlib.sha256(name.encode()).hexdigest()



WORLD = json.loads((FIX / "world.json").read_text())
V810 = json.loads((FIX / "v810-result.json").read_text())
R = WORLD["repo_path"]
PROJECT, REGION, SA = WORLD["project"], WORLD["region"], WORLD["service_account"]
SLOT_DIGESTS_REPO = R

GCLOUD = """#!__PY__
import json, os, sys
S = json.load(open(os.environ["STUB_DIR"] + "/scenario.json"))
a = sys.argv[1:]
with open(os.environ["STUB_DIR"] + "/calls.log", "a") as fh:
    fh.write(json.dumps({"tool": "gcloud", "argv": a,
                         "override": os.environ.get("CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE", "")}) + "\\n")
if a[:2] == ["auth", "print-access-token"]:
    ov = os.environ.get("CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE", "")
    who = os.path.basename(ov) if ov else "main"
    if who in S.get("token_fail", []):
        sys.stderr.write("token error for " + who + "\\n"); sys.exit(1)
    print("tok-" + who)
elif a[:1] == ["run"]:
    # what v8.1.0's step asked: `run services|jobs list|describe`, read from the first page of the scenario
    flags = dict(x[2:].split("=", 1) for x in a if x.startswith("--") and "=" in x)
    kind = a[1]
    items = S["pages"][flags["project"] + "/" + flags["region"] + "/" + kind + "/"]["body"].get("items", [])
    if a[2] == "list":
        print("\\n".join(i["metadata"]["name"] for i in items))
    else:
        i = [x for x in items if x["metadata"]["name"] == a[3]][0]
        sp = i["spec"]["template"]["spec"] if kind == "services" else i["spec"]["template"]["spec"]["template"]["spec"]
        print(sp["containers"][0].get("image", ""))
elif a[:4] == ["artifacts", "docker", "images", "describe"]:
    d = S["tags"].get(a[4])
    if d is None:
        sys.stderr.write("NOT_FOUND: Image " + a[4] + " not found\\n"); sys.exit(1)
    if S.get("gcloud_eats_stdin"):
        sys.stdin.read()
    print(d)
sys.exit(0)
"""

CURL = """#!__PY__
import json, os, sys
S = json.load(open(os.environ["STUB_DIR"] + "/scenario.json"))
a = sys.argv[1:]
cfg = sys.stdin.read() if "-K" in a else ""
out = a[a.index("-o") + 1] if "-o" in a else None
url = [x for x in a if x.startswith("http")][-1]
log = os.environ["STUB_DIR"] + "/calls.log"
before = sum(1 for ln in open(log) if json.loads(ln).get("url") == url) if os.path.exists(log) else 0
with open(log, "a") as fh:
    fh.write(json.dumps({"tool": "curl", "argv": a, "url": url, "cfg": cfg}) + "\\n")
rest = url.split("://", 1)[1]
host, path = rest.split("/", 1)
region = host.split("-run.googleapis.com")[0]
import urllib.parse
path, _, q = path.partition("?")
parts = path.split("/")
proj, kind = parts[-2], parts[-1]
tok = urllib.parse.parse_qs(q).get("continue", [""])[0]
key = "/".join([proj, region, kind, tok])
group = {"services": "serving.knative.dev", "revisions": "serving.knative.dev", "jobs": "run.googleapis.com"}.get(kind)
ent = S["pages"].get(key)
if isinstance(ent, dict) and "seq" in ent:  # a different answer for each read of the same page
    ent = ent["seq"][min(before, len(ent["seq"]) - 1)]
if parts[:4] != ["apis", group, "v1", "namespaces"]:
    ent = {"code": 404, "body": {"error": {"message": "wrong API path " + path}}}
if ent is None:
    ent = {"code": 404, "body": {"error": {"message": "no page for " + key}}}
if ent.get("curl_fail"):
    sys.stderr.write(ent["curl_fail"] + "\\n"); sys.exit(7)
body = ent["body"] if isinstance(ent["body"], str) else json.dumps(ent["body"])
if out:
    open(out, "w").write(body)
sys.stdout.write(str(ent["code"]))
if ent.get("exit_after"):
    sys.exit(ent["exit_after"])
"""


REAL_JQ = shutil.which("jq")
# The real jq, except that with STUB_JQ_DROP=1 the program that builds the rows loses its last row.
JQ = """#!/bin/bash
if [ "${STUB_JQ_DROP:-}" = 1 ] && [[ " $* " == *" --arg kind "* ]]; then
  __JQ__ "$@" | sed '$d'
  exit "${PIPESTATUS[0]}"
fi
exec __JQ__ "$@"
"""


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {detail}")


DOC = yaml.safe_load(WORKFLOW.read_text())
STEPS = DOC["jobs"]["cleanup"]["steps"]


def step(name):
    for s in STEPS:
        if s.get("name") == name:
            return s
    return None


def body(name):
    s = step(name)
    return None if s is None else s["run"]


def plan_source():
    sh = body(PLAN)
    marker = "<<'PY' | tee /tmp/delete-plan.json\n"
    start = sh.index(marker) + len(marker)
    src = sh[start:sh.index("\nPY\n", start)] + "\n"
    clock = "now = datetime.now(timezone.utc)"
    assert src.count(clock) == 1, "the plan's clock line moved: update the test"
    return src.replace(clock, f'now = datetime.fromisoformat("{FROZEN_NOW}")')


# ---- scenario builders ----
def svc(name, image, extra=None):
    cs = [{"image": image}] + (extra or [])
    return {"metadata": {"name": name}, "spec": {"template": {"spec": {"containers": cs}}}}


def job(name, image):
    return {"metadata": {"name": name}, "spec": {"template": {"spec": {"template": {"spec": {"containers": [
        {"image": image}] if image else [{}]}}}}}}


def svc_noimg(name):
    return {"metadata": {"name": name}, "spec": {"template": {"spec": {"containers": [{}]}}}}


def lst(items, cont=None, kind="ServiceList", **more):
    # The shape real answers have (read live 2026-12-17 for an empty list): apiVersion, a selfLink, and no
    # `items` key when the list is empty.
    api = "run.googleapis.com/v1" if kind == "JobList" else "serving.knative.dev/v1"
    b = {"kind": kind, "apiVersion": api, "metadata": {"selfLink": "/apis/" + api + "/namespaces/x/list"}}
    if items:
        b["items"] = items
    if cont:
        b["metadata"]["continue"] = cont
    b.update(more)
    return {"code": 200, "body": b}


def jlst(items, cont=None, **more):
    return lst(items, cont, kind="JobList", **more)


def err(code=403, msg="Permission denied"):
    return {"code": code, "body": {"error": {"code": code, "message": msg}}}


def main_pages(svcs=None, jobs=None, project=PROJECT, region=REGION):
    svcs = WORLD["main"]["services"] if svcs is None else svcs
    jobs = WORLD["main"]["jobs"] if jobs is None else jobs
    return {f"{project}/{region}/services/": lst([svc(s["name"], s["image"]) for s in svcs]),
            f"{project}/{region}/jobs/": jlst([job(j["name"], j["image"]) for j in jobs])}


def scenario(pages=None, tags=None, token_fail=None):
    return {"pages": pages if pages is not None else main_pages(), "tags": tags if tags is not None else WORLD["tags"],
            "token_fail": token_fail or []}


def slot_env(i, project, region, sa, allow_empty="false"):
    return {f"SLOT_{i}_PROJECT": project, f"SLOT_{i}_REGION": region, f"SLOT_{i}_SA": sa,
            f"SLOT_{i}_ALLOW_EMPTY": allow_empty}


def stage_pages(svcs, jobs, project="proj-stage", region=REGION):
    return {f"{project}/{region}/services/": lst([svc(n, i) for n, i in svcs]),
            f"{project}/{region}/jobs/": jlst([job(n, i) for n, i in jobs])}


def run_sh(name, scn, env=None, creds=(), stub_cred=True, sh=None):
    """Run one step body. `creds`: slot numbers whose credentials file exists (non-empty)."""
    sh = sh if sh is not None else body(name)
    if sh is None:
        return {"rc": -1, "out": f"step '{name}' not found", "calls": [], "digests": None, "summary": "", "outputs": "",
                "dir": None}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        for tool, src in (("gcloud", GCLOUD), ("curl", CURL), ("jq", JQ)):
            (tmp / "bin" / tool).write_text(src.replace("__PY__", sys.executable).replace("__JQ__", REAL_JQ))
            (tmp / "bin" / tool).chmod(0o755)
        (tmp / "scenario.json").write_text(json.dumps(scn))
        e = dict(os.environ)
        e.update({"PATH": f"{tmp / 'bin'}:{e['PATH']}", "STUB_DIR": str(tmp), "REPO_PATH": R, "GCP_PROJECT": PROJECT,
                  "GCP_REGION": REGION, "SERVICE_ACCOUNT": SA, "LIVE_DIGESTS_FILE": str(tmp / "live.txt"),
                  "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"), "GITHUB_OUTPUT": str(tmp / "outputs.txt"),
                  "RUNNER_TEMP": str(tmp)})
        for n in (1, 2, 3):
            for k in ("PROJECT", "REGION", "SA", "ALLOW_EMPTY", "CRED"):
                e.pop(f"SLOT_{n}_{k}", None)
        for n in creds:
            f = tmp / f"cred-{n}.json"
            f.write_text("{}")
            e[f"SLOT_{n}_CRED"] = str(f)
        e.update(env or {})
        for n in (1, 2, 3):  # a slot in use with no file given: point at a path that does not exist
            if f"SLOT_{n}_PROJECT" in e and f"SLOT_{n}_CRED" not in e:
                e[f"SLOT_{n}_CRED"] = str(tmp / f"cred-{n}.json")
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", sh], env=e, capture_output=True, text=True, cwd=tmp)
        calls = []
        if (tmp / "calls.log").exists():
            calls = [json.loads(ln) for ln in (tmp / "calls.log").read_text().splitlines()]
        rd = lambda f: (tmp / f).read_text() if (tmp / f).exists() else ""
        digests = sorted(rd("live.txt").split()) if (tmp / "live.txt").exists() else None
        return {"rc": p.returncode, "out": p.stdout + p.stderr, "stdout": p.stdout, "calls": calls, "digests": digests,
                "summary": rd("summary.md"), "outputs": rd("outputs.txt"), "dir": tmp}


def run_plan(digests):
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "plan.py").write_text(plan_source())
        (td / "images.json").write_text(json.dumps(WORLD["images"]))
        (td / "children.json").write_text("{}")
        (td / "live.txt").write_text("\n".join(digests) + "\n")
        e = dict(os.environ, REPO_PATH=R, KEEP_SEMVER_COUNT="5", RELEASE_TAG_PATTERN=r"^v\d+\.\d+\.\d+$",
                 BUILD_RETENTION_RELEASES="2", GRACE_PERIOD_DAYS="0", KEEP_TAGS="latest,buildcache",
                 KEEP_TAG_PREFIXES="hotfix-,rc-,debug-", ALLOW_INERT_IMAGES="", PLAN_FIXTURE=str(td / "images.json"),
                 LIVE_DIGESTS_FILE=str(td / "live.txt"), CHILD_MAP_FILE=str(td / "children.json"))
        p = subprocess.run([sys.executable, str(td / "plan.py")], env=e, capture_output=True, text=True)
        return json.loads(p.stdout) if p.returncode == 0 else None


def err_line(project, region, what, sa=SA):
    return f"::error::could not read running images in {project}/{region}: {what} (as {sa}). Nothing was deleted."


def count_errs(out):
    return sum(1 for ln in out.splitlines() if ln.startswith("::error::could not read running images"))


def failed_clean(name, r):
    check(f"{name}: exit 1", r["rc"] == 1, f"rc={r['rc']}\n{r['out'][-400:]}")


# ---------------------------------------------------------------- case 1
def case1():
    r = run_sh(COLLECT, scenario())
    check("1 everything readable: exit 0", r["rc"] == 0, r["out"][-400:])
    check("1 digests are the ones v8.1.0 collected", r["digests"] == V810["live_digests"],
          f"{r['digests']} vs {V810['live_digests']}")
    plan = run_plan(r["digests"] or [])
    check("1 delete plan is identical to the saved v8.1.0 plan", plan == V810["plan"], str(plan)[:300])
    check("1 delete set is the saved one",
          plan is not None and sorted(i["image"] for i in plan["to_delete"])
          == sorted(i["image"] for i in V810["plan"]["to_delete"]))
    check("1 empty extra list: no step summary written (same summary as v8.1.0)", r["summary"] == "", r["summary"])
    check("1 empty extra list: one token read, with the main login",
          [c.get("override") for c in r["calls"] if c["tool"] == "gcloud" and c["argv"][:2] == ["auth", "print-access-token"]]
          == [""])
    check("1 unlock and delete steps cannot run after a failed collect",
          all("always()" not in str(step(n).get("if", "")) and "failure()" not in str(step(n).get("if", ""))
              for n in ("Unlock immutable tags", "Execute deletions")))


# ---------------------------------------------------------------- case 2, 3
def case2_3():
    for what, kind, other in (("the list of services", "services", "jobs"), ("the list of jobs", "jobs", "services")):
        pages = main_pages()
        pages[f"{PROJECT}/{REGION}/{kind}/"] = err()
        r = run_sh(COLLECT, scenario(pages))
        failed_clean(f"2 {kind} list fails", r)
        check(f"2 {kind} list fails: message names the list and the account", err_line(PROJECT, REGION, what) in r["out"],
              r["out"][-500:])
        check(f"2 {kind} list fails: only one message", count_errs(r["out"]) == 1, r["out"][-500:])
        check(f"2 {kind} list fails: Google's error shown", "Permission denied" in r["out"])
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/services/"] = err(403, "Cloud Run Admin API has not been used in project")
    pages[f"{PROJECT}/{REGION}/jobs/"] = err(403, "Cloud Run Admin API has not been used in project")
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("3 both lists fail", r)
    check("3 both lists fail: two messages", count_errs(r["out"]) == 2, r["out"][-500:])
    check("3 both lists fail: both named",
          err_line(PROJECT, REGION, "the list of services") in r["out"] and err_line(PROJECT, REGION, "the list of jobs") in r["out"])
    check("3 both lists fail: Google's error is shown", "Cloud Run Admin API has not been used" in r["out"])
    check("3 both lists fail: no digests claimed", "No live digests resolved" not in r["out"])
    # empty output with a failed exit status, and unparsable output
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/jobs/"] = {"curl_fail": "curl: (7) Failed to connect", "code": 0, "body": ""}
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("3 curl fails with no output", r)
    check("3 curl fails: names the job list and shows the error",
          err_line(PROJECT, REGION, "the list of jobs") in r["out"] and "Failed to connect" in r["out"], r["out"][-400:])
    for label, ent in (("not JSON", {"code": 200, "body": "<html>oops</html>"}),
                       ("a JSON object with no kind", {"code": 200, "body": {"items": []}}),
                       ("a JSON list", {"code": 200, "body": []}),
                       ("empty body", {"code": 200, "body": ""})):
        pages = main_pages()
        pages[f"{PROJECT}/{REGION}/services/"] = ent
        r = run_sh(COLLECT, scenario(pages))
        failed_clean(f"3 services answer is {label}", r)
        check(f"3 services answer is {label}: named", err_line(PROJECT, REGION, "the list of services") in r["out"], r["out"][-300:])


# ---------------------------------------------------------------- case 4, 5
def case4_5():
    a = f"{R}/api:{'f' * 40}"
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-one", f"{R}/api:v2.0.0")], cont="tok1")
    pages[f"{PROJECT}/{REGION}/services/tok1"] = lst([svc("svc-two", a)])
    r = run_sh(COLLECT, scenario(pages))
    check("4 two pages: exit 0", r["rc"] == 0, r["out"][-400:])
    check("4 two pages: the image only page 2 holds is kept", r["digests"] is not None and D("build-extra") in r["digests"],
          str(r["digests"]))
    urls = [c["url"] for c in r["calls"] if c["tool"] == "curl" and "/services" in c["url"]]
    check("4 two pages: second call carries continue=<token>", len(urls) == 2 and urls[1].endswith("?continue=tok1"), str(urls))
    check("4 two pages: the token travels in a config on stdin, not on the command line",
          all("tok-main" not in " ".join(c["argv"]) for c in r["calls"] if c["tool"] == "curl")
          and all("tok-main" in c["cfg"] for c in r["calls"] if c["tool"] == "curl"))
    # page 2 fails
    pages2 = dict(pages)
    pages2[f"{PROJECT}/{REGION}/services/tok1"] = err(500, "Internal error")
    r = run_sh(COLLECT, scenario(pages2))
    failed_clean("5 page 2 fails", r)
    check("5 page 2 fails: named", err_line(PROJECT, REGION, "the list of services") in r["out"] and "Internal error" in r["out"])
    # the same token twice
    pages3 = dict(pages)
    pages3[f"{PROJECT}/{REGION}/services/tok1"] = lst([svc("svc-two", a)], cont="tok1")
    r = run_sh(COLLECT, scenario(pages3))
    failed_clean("5 same token twice", r)
    check("5 same token twice: named", err_line(PROJECT, REGION, "the list of services") in r["out"])
    # unreachable not empty
    pages4 = main_pages()
    pages4[f"{PROJECT}/{REGION}/jobs/"] = jlst([], unreachable=["europe-west1"])
    r = run_sh(COLLECT, scenario(pages4))
    failed_clean("5 unreachable is not empty", r)
    check("5 unreachable: named, with the place", err_line(PROJECT, REGION, "the list of jobs") in r["out"] and "europe-west1" in r["out"])
    pages5 = main_pages()
    pages5[f"{PROJECT}/{REGION}/jobs/"] = jlst([], unreachable=[])
    check("5 an empty unreachable list is fine", run_sh(COLLECT, scenario(pages5))["rc"] == 0)


# ---------------------------------------------------------------- case 6, 7, 8, 9, 10
def case6_10():
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-api", f"{R}/api:v2.0.0"), svc_noimg("svc-bare")])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("6 service with no image", r)
    check("6 service with no image: named", err_line(PROJECT, REGION, "service svc-bare") in r["out"], r["out"][-400:])
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/jobs/"] = jlst([job("job-bare", "")])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("6 job with no image", r)
    check("6 job with no image: named", err_line(PROJECT, REGION, "job job-bare") in r["out"], r["out"][-400:])
    # 7
    bad = f"{R}/api:gone"
    pages = main_pages(svcs=[{"name": "svc-x", "image": bad}], jobs=[{"name": "job-y", "image": bad}])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("7 tag does not resolve", r)
    check("7 service and image named", err_line(PROJECT, REGION, f"service svc-x, image {bad}") in r["out"], r["out"][-500:])
    check("7 job and image named", err_line(PROJECT, REGION, f"job job-y, image {bad}") in r["out"])
    check("7 the registry's own error is shown", "NOT_FOUND" in r["out"])
    # 8: other repo skipped; every container is read since v8.2.0 (cases 24)
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-a", f"{R}/api:v2.0.0", extra=[{"image": f"{R}/api:{'f' * 40}"}]),
                                                  svc("svc-o", "other-docker.pkg.dev/x/y/z:1")])
    r = run_sh(COLLECT, scenario(pages))
    check("8 other repository: skipped, exit 0", r["rc"] == 0 and "skip (other repo): service/svc-o" in r["out"], r["out"][-300:])
    check("8 every container's image is read since v8.2.0 (was: only the first)",
          r["digests"] == sorted([D("rel2"), D("build-extra")]), str(r["digests"]))
    # 9
    r = run_sh(COLLECT, scenario(main_pages(jobs=[])))
    check("9 services and no jobs: passes", r["rc"] == 0, r["out"][-300:])
    r = run_sh(COLLECT, scenario(main_pages(svcs=[])))
    check("9 jobs and no services: passes", r["rc"] == 0, r["out"][-300:])
    r = run_sh(COLLECT, scenario(main_pages(svcs=[], jobs=[])))
    failed_clean("9 no services and no jobs", r)
    check("9 no services and no jobs: says so", f"::error::No live digests resolved for {R}. Aborting for safety." in r["out"])
    check("9 no read problem was claimed", count_errs(r["out"]) == 0)
    # 10
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc_noimg("svc-bare"), svc("svc-x", bad)])
    pages[f"{PROJECT}/{REGION}/jobs/"] = err()
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("10 three problems at once", r)
    check("10 three lines", count_errs(r["out"]) == 3, r["out"][-600:])


# ---------------------------------------------------------------- case 11
VALID = {"project": "proj-stage", "wif_provider": "projects/1/locations/global/workloadIdentityPools/p/providers/q",
         "service_account": "cleaner@proj-stage.iam.gserviceaccount.com"}
PFX = "::error::live_image_projects: "


def validate(value):
    return run_sh(VALIDATE, scenario(), env={"LIVE_IMAGE_PROJECTS": value if isinstance(value, str) else json.dumps(value)})


def case11():
    table = [
        ("not a JSON list: text", "nope", "not a JSON list"),
        ("not a JSON list: object", {"a": 1}, "not a JSON list"),
        ("4 entries", [dict(VALID, project=f"p{i}") for i in range(4)], "4 entries, at most 3"),
        ("entry not an object", [1], "entry 1 is not an object"),
        ("unknown key", [dict(VALID, colour="red")], "entry 1: unknown key 'colour'"),
        ("missing key", [{k: v for k, v in VALID.items() if k != "wif_provider"}], "entry 1: wif_provider must be a non-empty string"),
        ("empty key", [dict(VALID, service_account="")], "entry 1: service_account must be a non-empty string"),
        ("not text", [dict(VALID, project=5)], "entry 1: project must be a non-empty string"),
        ("region not text", [dict(VALID, region=["x"])], "entry 1: region must be a non-empty string"),
        ("allow_empty", [dict(VALID, allow_empty="yes")], "entry 1: allow_empty must be true or false"),
        ("same twice", [dict(VALID, region="r1"), dict(VALID, region="r1")], "entry 2: proj-stage/r1 is listed twice"),
        ("same twice, default region", [dict(VALID), dict(VALID, region=REGION)], f"entry 2: proj-stage/{REGION} is listed twice"),
        ("gcp_project itself", [dict(VALID, project=PROJECT)], f"entry 1: {PROJECT}/{REGION} is already read as gcp_project"),
    ]
    for name, val, msg in table:
        r = validate(val)
        failed_clean(f"11 {name}", r)
        check(f"11 {name}: message", PFX + msg in r["out"].splitlines(), r["out"][-400:])
        check(f"11 {name}: no login or Google call before it", r["calls"] == [])
        check(f"11 {name}: no slot output", "project_1=" not in r["outputs"])
    r = validate([1, dict(VALID, colour="x"), dict(VALID, allow_empty=1)])
    check("11 every problem is printed, then the run stops", r["rc"] == 1 and sum(1 for ln in r["out"].splitlines() if ln.startswith(PFX)) == 3,
          r["out"])
    # the same project in two regions is fine
    r = validate([dict(VALID, region="r1"), dict(VALID, region="r2")])
    check("11 one project in two regions: fine", r["rc"] == 0, r["out"])
    # a project in another region than gcp_project is fine
    check("11 gcp_project in another region: fine", validate([dict(VALID, project=PROJECT, region="other-1")])["rc"] == 0)
    for empty in ("", "[]", "  "):
        r = validate(empty)
        check(f"11 empty ({empty!r}): passes, no slot", r["rc"] == 0 and "project_1=" not in r["outputs"], r["out"])
    r = validate([dict(VALID, allow_empty=True)])
    o = dict(ln.split("=", 1) for ln in r["outputs"].splitlines() if "=" in ln)
    check("11 good entry: slot outputs set, region defaults to gcp_region",
          o.get("project_1") == "proj-stage" and o.get("region_1") == REGION and o.get("provider_1") == VALID["wif_provider"]
          and o.get("sa_1") == VALID["service_account"] and o.get("allow_empty_1") == "true", str(o))
    r = validate([dict(VALID, project="a\nb")])
    check("11 a newline in a value is refused (no output injection)", r["rc"] == 1 and "project_1=" not in r["outputs"], r["out"])
    names = [s.get("name") for s in STEPS]
    first_auth = next((i for i, s in enumerate(STEPS) if str(s.get("uses", "")).startswith("google-github-actions/auth@")), None)
    check("11 the check comes before any login", VALIDATE in names and first_auth is not None and names.index(VALIDATE) < first_auth,
          str(names[:6]))


# ---------------------------------------------------------------- case 12 to 16
STAGE_IMG = f"{R}/api:{'f' * 40}"


def case12_16():
    env1 = slot_env(1, "proj-stage", REGION, "stage-sa@proj-stage.iam.gserviceaccount.com")
    pages = main_pages()
    pages.update(stage_pages([("stg-api", STAGE_IMG)], [("stg-job", f"{R}/web@{D('webdig')}")]))
    r = run_sh(COLLECT, scenario(pages), env=env1, creds=(1,))
    check("12 extra project: exit 0", r["rc"] == 0, r["out"][-400:])
    check("12 the image only the listed project runs is kept", r["digests"] is not None and D("build-extra") in r["digests"],
          str(r["digests"]))
    plan = run_plan(r["digests"] or [])
    gone = sorted(i["image"] for i in plan["to_delete"]) if plan else None
    check("12 and the plan does not delete it", plan is not None and f"api@{D('build-extra')}" not in gone, str(gone))
    check("12 summary names every project read, with services, jobs, images",
          "### Projects read for running images" in r["summary"]
          and f"- `{PROJECT}` ({REGION}): 3 service(s), 1 job(s), 3 image(s) from this repository" in r["summary"]
          and f"- `proj-stage` ({REGION}): 1 service(s), 1 job(s), 2 image(s) from this repository" in r["summary"], r["summary"])
    # 16
    toks = [c for c in r["calls"] if c["tool"] == "gcloud" and c["argv"][:2] == ["auth", "print-access-token"]]
    check("16 main read with the main login, listed project with its slot's file",
          [os.path.basename(c["override"]) if c["override"] else "" for c in toks] == ["", "cred-1.json"], str(toks))
    cfgs = [c["cfg"] for c in r["calls"] if c["tool"] == "curl" and "proj-stage" in c["url"]]
    check("16 the listed project's calls use its slot token", cfgs and all("tok-cred-1.json" in x for x in cfgs), str(cfgs))
    desc = [c for c in r["calls"] if c["tool"] == "gcloud" and c["argv"][:2] == ["artifacts", "docker"]]
    check("16 tags are resolved with the main login", desc and all(c["override"] == "" for c in desc), str(desc))
    r = run_sh(COLLECT, scenario(pages), env=env1, creds=())
    failed_clean("16 slot in use with no credentials file", r)
    check("16 no call with the main login", not [c for c in r["calls"] if c["tool"] == "gcloud"] and not
          [c for c in r["calls"] if c["tool"] == "curl"], str(r["calls"]))
    check("16 the missing file is named", "proj-stage" in r["out"] and "credentials" in r["out"], r["out"][-300:])
    emp = run_sh(COLLECT, scenario(pages), env=env1, creds=())
    d = emp["dir"]
    # a file that is empty counts as missing
    with tempfile.TemporaryDirectory() as t2:
        f = Path(t2) / "cred-1.json"
        f.write_text("")
        r = run_sh(COLLECT, scenario(pages), env=dict(env1, SLOT_1_CRED=str(f)))
        failed_clean("16 empty credentials file", r)
        check("16 empty file: no call at all", r["calls"] == [], str(r["calls"]))
    # 13
    empty_pages = main_pages()
    empty_pages.update(stage_pages([], []))
    r = run_sh(COLLECT, scenario(empty_pages), env=env1, creds=(1,))
    failed_clean("13 listed project is empty", r)
    msg = ('::error::proj-stage/asia-southeast1 was read and has 0 services and 0 jobs. Check the region. If nothing is '
           'deployed there yet, set "allow_empty": true on its entry. Nothing was deleted.')
    check("13 empty: names project and region", msg in r["out"].splitlines(), r["out"][-500:])
    r = run_sh(COLLECT, scenario(empty_pages), env=dict(env1, SLOT_1_ALLOW_EMPTY="true"), creds=(1,))
    check("13 allow_empty: passes with a warning", r["rc"] == 0 and
          "::warning::proj-stage/asia-southeast1 has 0 services and 0 jobs (allow_empty)." in r["out"].splitlines(), r["out"][-400:])
    check("13 allow_empty: digests collected, the plan can be made", r["digests"] == V810["live_digests"], str(r["digests"]))
    pages_one = main_pages()
    pages_one.update(stage_pages([("stg-api", STAGE_IMG)], []))
    r = run_sh(COLLECT, scenario(pages_one), env=dict(env1, SLOT_1_ALLOW_EMPTY="true"), creds=(1,))
    check("13 allow_empty with one service: a notice", r["rc"] == 0 and
          "::notice::proj-stage/asia-southeast1 is no longer empty: remove allow_empty." in r["out"].splitlines()
          and "has 0 services" not in r["out"], r["out"][-400:])
    r = run_sh(COLLECT, scenario(pages_one), env=env1, creds=(1,))
    check("13 not allow_empty with services: no notice", r["rc"] == 0 and "no longer empty" not in r["out"])
    # 14
    for ae in ("false", "true"):
        pg = main_pages()
        pg[f"proj-stage/{REGION}/services/"] = err(403, "Cloud Run Admin API has not been used")
        pg[f"proj-stage/{REGION}/jobs/"] = jlst([])
        r = run_sh(COLLECT, scenario(pg), env=dict(env1, SLOT_1_ALLOW_EMPTY=ae), creds=(1,))
        failed_clean(f"14 listed project's list fails (allow_empty={ae})", r)
        check(f"14 (allow_empty={ae}) named with that project's account",
              err_line("proj-stage", REGION, "the list of services", sa="stage-sa@proj-stage.iam.gserviceaccount.com") in r["out"],
              r["out"][-400:])
        check(f"14 (allow_empty={ae}) no 'allow_empty' excuse printed", "has 0 services and 0 jobs" not in r["out"])
    pg = main_pages()
    pg.update(stage_pages([], []))
    pg[f"proj-stage/{REGION}/jobs/"] = err()
    r = run_sh(COLLECT, scenario(pg), env=env1, creds=(1,))
    check("14 a failed read is not reported as an empty project", "was read and has 0 services" not in r["out"], r["out"][-400:])
    check("14 token failure for a slot is a read failure",
          run_sh(COLLECT, scenario(pages, token_fail=["cred-1.json"]), env=env1, creds=(1,))["rc"] == 1)
    # 15
    pg = main_pages(svcs=[{"name": "svc-o", "image": "other-docker.pkg.dev/x/y/z:1"}], jobs=[])
    pg.update(stage_pages([("stg-api", STAGE_IMG)], []))
    r = run_sh(COLLECT, scenario(pg), env=env1, creds=(1,))
    failed_clean("15 gcp_project has no live image, the listed one has", r)
    check("15 still 'No live digests resolved'", f"::error::No live digests resolved for {R}. Aborting for safety." in r["out"])
    # three slots, different regions
    env3 = {}
    pg = main_pages()
    for n, (p, rg) in enumerate((("proj-a", "r1"), ("proj-a", "r2"), ("proj-b", REGION)), 1):
        env3.update(slot_env(n, p, rg, f"sa{n}@{p}.iam.gserviceaccount.com"))
        pg.update(stage_pages([(f"s{n}", f"{R}/web@{D('webdig')}")], [], project=p, region=rg))
        pg[f"{p}/{rg}/jobs/"] = jlst([])
    r = run_sh(COLLECT, scenario(pg), env=env3, creds=(1, 2, 3))
    check("12 three listed projects are all read and all named", r["rc"] == 0 and r["summary"].count("- `") == 4, r["summary"] + r["out"][-300:])
    check("12 every slot read with its own file",
          sorted({os.path.basename(c["override"]) for c in r["calls"] if c["tool"] == "gcloud" and c["override"]})
          == ["cred-1.json", "cred-2.json", "cred-3.json"])


# ---------------------------------------------------------------- case 17
def case17():
    auths = [s for s in STEPS if str(s.get("uses", "")).startswith("google-github-actions/auth@")]
    check("17 main login plus three slot logins", len(auths) == 4, str(len(auths)))
    main = auths[0]
    auths = auths + [{"uses": "", "with": {}}] * (4 - len(auths))  # missing slots fail their own checks below
    check("17 main login is the unchanged default", "if" not in main and "export_environment_variables" not in main.get("with", {}))
    for n, a in enumerate(auths[1:], 1):
        cond = str(a.get("if", ""))
        check(f"17 slot {n} login is skipped when its entry is absent", f"outputs.project_{n}" in cond and "!=" in cond, cond)
        check(f"17 slot {n} login does not become the default",
              str(a.get("with", {}).get("export_environment_variables")).lower() == "false", str(a.get("with")))
        check(f"17 slot {n} is pinned like the main login", a["uses"] == main["uses"], a["uses"])
    names = [s.get("name") for s in STEPS]
    check("17 the main login comes before the slot logins", auths[1] in STEPS and STEPS.index(main) < STEPS.index(auths[1]))
    check("17 the logins come before the collecting step", auths[3] in STEPS and STEPS.index(auths[3]) < names.index(COLLECT))
    last = [s for s in STEPS if "credential" in str(s.get("name", "")).lower() and s.get("run")]
    check("17 a clean-up step runs under always()", last and all("always()" in str(s.get("if", "")) for s in last), str(last))
    if last:
        check("17 the clean-up step comes after the collecting step", names.index(last[-1]["name"]) > names.index(COLLECT))
        sh = last[-1]["run"]
        with tempfile.TemporaryDirectory() as t:
            fs = [Path(t) / f"c{n}.json" for n in (1, 2, 3)]
            for f in fs[:2]:
                f.write_text("{}")
            e = dict(os.environ)
            for n, f in enumerate(fs, 1):
                e[f"SLOT_{n}_CRED"] = str(f)
            p = subprocess.run(["bash", "-eo", "pipefail", "-c", sh], env=e, capture_output=True, text=True)
            check("17 clean-up deletes the credentials files, a missing one is no error", p.returncode == 0 and not any(f.exists() for f in fs),
                  p.stderr)
            e2 = {k: v for k, v in os.environ.items() if not k.startswith("SLOT_")}
            check("17 clean-up with no slots in use passes",
                  subprocess.run(["bash", "-eo", "pipefail", "-c", sh], env=e2, capture_output=True, text=True).returncode == 0)
    check("17 workflow input exists, default empty",
          DOC[True]["workflow_call"]["inputs"].get("live_image_projects", {}).get("default") == "")
    col = step(COLLECT)
    check("17 slot data reach the collecting step through env", col is not None and "SLOT_1_CRED" in col.get("env", {})
          and "SLOT_3_PROJECT" in col.get("env", {}), str(col and col.get("env")))
    check("17 every run block declares shell: bash (job default)", DOC["jobs"]["cleanup"]["defaults"]["run"]["shell"] == "bash")
    check("17 no expression inside the new run bodies",
          all("${{" not in (body(n) or "") for n in (VALIDATE, COLLECT)))


# ---------------------------------------------------------------- cases 18 to 23 (review fixes)
def case18():
    auths = [s for s in STEPS if str(s.get("uses", "")).startswith("google-github-actions/auth@")]
    check("18 main login passes project_id from gcp_project",
          auths and auths[0].get("with", {}).get("project_id") == "${{ inputs.gcp_project }}", str(auths and auths[0].get("with")))
    col = step(COLLECT)
    check("18 the collecting step sets GCP_PROJECT in its own env (an exported value cannot override it)",
          col is not None and col.get("env", {}).get("GCP_PROJECT") == "${{ inputs.gcp_project }}", str(col and col.get("env")))


def bad_answers():
    wrong = {"services": "JobList", "jobs": "ServiceList"}
    for kind, what in (("services", "the list of services"), ("jobs", "the list of jobs")):
        right = "ServiceList" if kind == "services" else "JobList"
        table = [
            ("a Status body", {"code": 200, "body": {"kind": "Status", "status": "Failure", "code": 403}}),
            ("the right kind with an error", {"code": 200, "body": {"kind": right, "error": {"message": "denied"}}}),
            ("the other list's kind", {"code": 200, "body": {"kind": wrong[kind], "items": [], "metadata": {}}}),
            ("the name JobsList, which no real answer uses", {"code": 200, "body": {"kind": "JobsList", "items": [], "metadata": {}}}),
            ("items that is an object", {"code": 200, "body": {"kind": right, "items": {}, "metadata": {}}}),
            ("items that is text", {"code": 200, "body": {"kind": right, "items": "x"}}),
            ("items that is null", {"code": 200, "body": {"kind": right, "items": None}}),
            ("metadata that is text", {"code": 200, "body": {"kind": right, "items": [], "metadata": "x"}}),
            ("a continue that is a number", {"code": 200, "body": {"kind": right, "items": [], "metadata": {"continue": 5}}}),
            ("a 403 whose body looks like a good list", {"code": 403, "body": {"kind": right, "items": [], "metadata": {}}}),
            ("a 500 whose body looks like a good list", {"code": 500, "body": {"kind": right, "items": [], "metadata": {}}}),
            ("a 200 written, then curl exits non-zero", {"code": 200, "exit_after": 18,
                                                          "body": {"kind": right, "items": [], "metadata": {}}}),
            ("a 200 with an empty body", {"code": 200, "body": ""}),
        ]
        for label, ent in table:
            pages = main_pages()
            pages[f"{PROJECT}/{REGION}/{kind}/"] = ent
            r = run_sh(COLLECT, scenario(pages))
            failed_clean(f"19 {kind}: {label}", r)
            check(f"19 {kind}: {label}: named", err_line(PROJECT, REGION, what) in r["out"], r["out"][-300:])
            if ent["code"] == 200 and ent["body"] != "" and not ent.get("exit_after"):
                check(f"19 {kind}: {label}: refused as the wrong answer, not by a later step",
                      f"the answer is not the {right} that was asked for" in r["out"], r["out"][-300:])
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/services/"] = {"code": 403, "body": {"kind": "ServiceList", "items": [], "metadata": {}}}
    r = run_sh(COLLECT, scenario(pages))
    check("19 a 403 shows the HTTP code", "HTTP 403" in r["out"], r["out"][-300:])
    # a list that is empty and has no items key at all is still a good list
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/jobs/"] = {"code": 200, "body": {"kind": "JobList", "metadata": {}}}
    check("19 a good list with no items key passes", run_sh(COLLECT, scenario(pages))["rc"] == 0)


def odd_entries():
    tag_a, tag_b = f"{R}/api:v2.0.0", f"{R}/api:{'f' * 40}"
    odd_name = svc("x", tag_a)
    odd_name["metadata"]["name"] = {"a": 1}
    for label, first in (("a name that is an object", odd_name),
                         ("a metadata that is text", {"metadata": "oops", "spec": svc("x", tag_a)["spec"]}),
                         ("a name that is a number", dict(svc("x", tag_a), metadata={"name": 7}))):
        pages = main_pages(svcs=[], jobs=[])
        pages[f"{PROJECT}/{REGION}/services/"] = lst([first, svc("svc-after", tag_b)])
        r = run_sh(COLLECT, scenario(pages))
        check(f"20 {label}: the entry after it is still read", "live: service/svc-after" in r["out"], r["out"][-400:])
        check(f"20 {label}: its own image is kept", r["rc"] == 0 and D("rel2") in (r["digests"] or []), r["out"][-300:])
        check(f"20 {label}: the later image is kept", D("build-extra") in (r["digests"] or []))
    bad_spec = {"metadata": {"name": "svc-odd"}, "spec": "text"}
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([bad_spec, svc("svc-after", tag_b)])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("20 a spec that is text", r)
    check("20 a spec that is text: named, and the entry after it is still read",
          err_line(PROJECT, REGION, "service svc-odd") in r["out"] and "live: service/svc-after" in r["out"], r["out"][-400:])
    # a gcloud that reads standard input must not eat the entries after it
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("s1", tag_a), svc("s2", tag_b), svc("s3", f"{R}/web:v1.1.0")])
    scn = scenario(pages)
    scn["gcloud_eats_stdin"] = True
    r = run_sh(COLLECT, scn)
    check("20 a gcloud that reads stdin does not hide later entries",
          r["rc"] == 0 and all(f"live: service/s{i}" in r["out"] for i in (1, 2, 3)), r["out"][-400:])
    # rows lost between the list and the loop: the run fails and says how many
    r = run_sh(COLLECT, scenario(main_pages()), env={"STUB_JQ_DROP": "1"})
    failed_clean("20 a row lost between the list and the loop", r)
    check("20 a lost row: named, with the counts", err_line(PROJECT, REGION, "the list of services") in r["out"]
          and "2 of 3 entries could be read" in r["out"], r["out"][-400:])


def three_slots():
    cols = step(COLLECT).get("env", {})
    steps_by_id = {s.get("id"): s for s in STEPS if s.get("id")}
    for n in (1, 2, 3):
        lg = steps_by_id.get(f"login_{n}", {"with": {}, "if": ""})
        check(f"21 login {n} uses slot {n}'s provider and account",
              lg["with"].get("workload_identity_provider") == f"${{{{ steps.lip.outputs.provider_{n} }}}}"
              and lg["with"].get("service_account") == f"${{{{ steps.lip.outputs.sa_{n} }}}}", str(lg["with"]))
        check(f"21 login {n} runs on slot {n}'s project only", f"outputs.project_{n} " in str(lg["if"]), str(lg["if"]))
        for k, src in (("PROJECT", f"steps.lip.outputs.project_{n}"), ("REGION", f"steps.lip.outputs.region_{n}"),
                       ("SA", f"steps.lip.outputs.sa_{n}"), ("ALLOW_EMPTY", f"steps.lip.outputs.allow_empty_{n}"),
                       ("CRED", f"steps.login_{n}.outputs.credentials_file_path")):
            check(f"21 SLOT_{n}_{k} comes from slot {n}", cols.get(f"SLOT_{n}_{k}") == "${{ " + src + " }}", str(cols.get(f"SLOT_{n}_{k}")))
    slots = (("proj-a", "r1"), ("proj-a", "r2"), ("proj-b", REGION))
    sas = {n: f"sa{n}@{p}.iam.gserviceaccount.com" for n, (p, _) in enumerate(slots, 1)}

    def build(empty=(), allow=(), fail=None):
        env, pg = {}, main_pages()
        for n, (p, rg) in enumerate(slots, 1):
            env.update(slot_env(n, p, rg, sas[n], "true" if n in allow else "false"))
            items = [] if n in empty else [(f"s{n}", f"{R}/web@{D(f"slot{n}dig")}")]
            pg.update(stage_pages(items, [], project=p, region=rg))
            pg[f"{p}/{rg}/jobs/"] = jlst([])
            if fail == n:
                pg[f"{p}/{rg}/services/"] = err()
        return env, pg

    env, pg = build()
    r = run_sh(COLLECT, scenario(pg), env=env, creds=(1, 2, 3))
    check("21 three slots: every slot's image is kept",
          r["rc"] == 0 and all(D(f"slot{n}dig") in (r["digests"] or []) for n in (1, 2, 3)), r["out"][-300:])
    for n, (p, rg) in enumerate(slots, 1):
        mine = [c for c in r["calls"] if c["tool"] == "curl" and f"//{rg}-run.googleapis.com" in c["url"] and f"/namespaces/{p}/" in c["url"]]
        check(f"21 slot {n}: read at its own project and region, with its own token",
              len(mine) == 2 and all(f"tok-cred-{n}.json" in c["cfg"] for c in mine), str(mine))
        check(f"21 slot {n}: named in the summary", f"- `{p}` ({rg}): 1 service(s), 0 job(s), 1 image(s)" in r["summary"], r["summary"])
        env_f, pg_f = build(fail=n)
        rf = run_sh(COLLECT, scenario(pg_f), env=env_f, creds=(1, 2, 3))
        failed_clean(f"21 slot {n} list fails", rf)
        check(f"21 slot {n} list fails: its own account and project/region",
              err_line(p, rg, "the list of services", sa=sas[n]) in rf["out"] and count_errs(rf["out"]) == 1, rf["out"][-400:])
        env_e, pg_e = build(empty=(n,), allow=(n,))
        re_ = run_sh(COLLECT, scenario(pg_e), env=env_e, creds=(1, 2, 3))
        check(f"21 slot {n} empty with its own allow_empty: passes",
              re_["rc"] == 0 and f"::warning::{p}/{rg} has 0 services and 0 jobs (allow_empty)." in re_["out"], re_["out"][-300:])
        others = tuple(m for m in (1, 2, 3) if m != n)
        env_o, pg_o = build(empty=(n,), allow=others)
        ro = run_sh(COLLECT, scenario(pg_o), env=env_o, creds=(1, 2, 3))
        failed_clean(f"21 slot {n} empty, allow_empty on the other slots only", ro)
        check(f"21 slot {n} empty: names its own project and region", f"::error::{p}/{rg} was read and has 0 services" in ro["out"],
              ro["out"][-300:])
    # the validation step: three entries, every output compared
    ent = [dict(VALID, project="proj-a", region="r1", wif_provider="prov-1", service_account="sa1@proj-a.iam.gserviceaccount.com"),
           dict(VALID, project="proj-a", region="r2", wif_provider="prov-2", service_account="sa2@proj-a.iam.gserviceaccount.com",
                allow_empty=True),
           dict(VALID, project="proj-b", wif_provider="prov-3", service_account="sa3@proj-b.iam.gserviceaccount.com")]
    r = validate(ent)
    got = dict(ln.split("=", 1) for ln in r["outputs"].splitlines() if "=" in ln)
    want = {"count": "3",
            "project_1": "proj-a", "region_1": "r1", "provider_1": "prov-1", "sa_1": "sa1@proj-a.iam.gserviceaccount.com", "allow_empty_1": "false",
            "project_2": "proj-a", "region_2": "r2", "provider_2": "prov-2", "sa_2": "sa2@proj-a.iam.gserviceaccount.com", "allow_empty_2": "true",
            "project_3": "proj-b", "region_3": REGION, "provider_3": "prov-3", "sa_3": "sa3@proj-b.iam.gserviceaccount.com", "allow_empty_3": "false"}
    check("21 three entries: every output of every slot is its own", r["rc"] == 0 and got == want, f"{got}\n{r['out']}")


def other_reads():
    # 22: the continue token is URL-encoded; page 1's image is kept too
    tok = "t&k+1="
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-one", f"{R}/api:v2.0.0")], cont=tok)
    pages[f"{PROJECT}/{REGION}/services/{tok}"] = lst([svc("svc-two", f"{R}/api:{'f' * 40}")])
    r = run_sh(COLLECT, scenario(pages))
    check("22 a token with & + = is sent URL-encoded and page 2 is read", r["rc"] == 0 and D("build-extra") in (r["digests"] or []),
          r["out"][-300:])
    check("22 the image only page 1 holds is kept too", D("rel2") in (r["digests"] or []), str(r["digests"]))
    # 22: a registry answer with no digest
    tags = dict(WORLD["tags"])
    tags[f"{R}/api:v2.0.0"] = ""
    r = run_sh(COLLECT, scenario(tags=tags))
    failed_clean("22 the registry answers with no digest", r)
    check("22 no digest: named, with the reason", "the registry answered without a digest" in r["out"]
          and err_line(PROJECT, REGION, f"service svc-api, image {R}/api:v2.0.0") in r["out"], r["out"][-400:])
    # 23: Google's text cannot act as a workflow command
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/services/"] = err(403, "denied\n::error::fake\n::set-output name=x::y")
    r = run_sh(COLLECT, scenario(pages))
    lines = r["out"].splitlines()
    ours = next((i for i, ln in enumerate(lines) if ln.startswith("::error::could not read running images")), None)
    fake = next((i for i, ln in enumerate(lines) if ln == "::error::fake"), None)
    start = next((i for i, ln in enumerate(lines) if ln.startswith("::stop-commands::")), None)
    token = lines[start].split("::stop-commands::", 1)[1] if start is not None else None
    end = next((i for i, ln in enumerate(lines) if token and ln == f"::{token}::"), None)
    check("23 Google's text sits between stop-commands and its resume line",
          None not in (ours, fake, start, end) and ours < start < fake < end and len(token) >= 16, "\n".join(lines[:12]))


# ---------------------------------------------------------------- cases 24 to 33 (every container, every revision)
def rev(name, containers, statuses=None, image_digest=None):
    """A revision as Google returns it. containers: [(name or None, image)]. statuses: [(name or None, digest ref)]."""
    cs = [dict({"image": img}, **({"name": n} if n else {})) for n, img in containers]
    st = {}
    if statuses is not None:
        st["containerStatuses"] = [dict({"imageDigest": d}, **({"name": n} if n else {})) for n, d in statuses]
    if image_digest:
        st["imageDigest"] = image_digest
    return {"metadata": {"name": name}, "spec": {"containers": cs}, "status": st}


def rlst(items, cont=None, **more):
    return lst(items, cont, kind="RevisionList", **more)


def svc_t(name, image, status=None, spec=None, ready=None, extra=None):
    """A service with traffic. status / spec: lists of traffic entries; ready: status.latestReadyRevisionName."""
    s = svc(name, image, extra)
    s["status"] = {}
    if status is not None:
        s["status"]["traffic"] = status
    if ready is not None:
        s["status"]["latestReadyRevisionName"] = ready
    if spec is not None:
        s["spec"]["traffic"] = spec
    return s


def dref(pkg, name):
    return f"{R}/{pkg}@{D(name)}"


def with_services(items, revisions=None, rev_pages=None):
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst(items)
    if revisions is not None:
        pages[f"{PROJECT}/{REGION}/revisions/"] = rlst(revisions)
    if rev_pages:
        pages.update(rev_pages)
    return pages


def calls_to(r, kind):
    return [c["url"] for c in r["calls"] if c["tool"] == "curl" and c["url"].split("?")[0].endswith("/" + kind)]


def every_container():
    tag_a, tag_b = f"{R}/api:v2.0.0", f"{R}/api:{'f' * 40}"
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-a", tag_a, extra=[{"image": tag_b}, {"image": "other-docker.pkg.dev/x/y/z:1"}])])
    r = run_sh(COLLECT, scenario(pages))
    check("24 a service with three containers: both images of this repository are kept, the other is skipped",
          r["rc"] == 0 and r["digests"] == sorted([D("rel2"), D("build-extra")]) and "skip (other repo): service/svc-a" in r["out"], r["out"][-300:])
    pages = main_pages(svcs=[{"name": "svc-api", "image": tag_a}], jobs=[])
    j = job("job-two", f"{R}/api:{'e' * 40}")
    j["spec"]["template"]["spec"]["template"]["spec"]["containers"].append({"image": tag_b})
    pages[f"{PROJECT}/{REGION}/jobs/"] = jlst([j])
    r = run_sh(COLLECT, scenario(pages))
    check("24 a job with two containers: the second image is kept", r["rc"] == 0 and D("build-extra") in (r["digests"] or []), r["out"][-300:])
    s = svc("svc-b", tag_a, extra=[{}])
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([s])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("24 a second container with no image", r)
    check("24 a second container with no image: the service is named", err_line(PROJECT, REGION, "service svc-b") in r["out"], r["out"][-300:])
    j2 = job("job-three", f"{R}/api:{'e' * 40}")
    j2["spec"]["template"]["spec"]["template"]["spec"]["containers"].append({})
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/jobs/"] = jlst([j2])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("24 a job's second container with no image", r)
    check("24 a job's second container with no image: the job is named", err_line(PROJECT, REGION, "job job-three") in r["out"], r["out"][-300:])
    # a service with two entries and the count in the summary stays one service
    env1 = slot_env(1, "proj-stage", REGION, "stage-sa@proj-stage.iam.gserviceaccount.com")
    pages = main_pages()
    pages.update(stage_pages([("stg-api", STAGE_IMG)], []))
    pages[f"proj-stage/{REGION}/services/"] = lst([svc("stg-api", STAGE_IMG, extra=[{"image": tag_a}])])
    r = run_sh(COLLECT, scenario(pages), env=env1, creds=(1,))
    check("24 the summary counts services, not containers",
          f"- `proj-stage` ({REGION}): 1 service(s), 0 job(s), 2 image(s) from this repository" in r["summary"], r["summary"])


def revisions_with_traffic():
    old, new = dref("api", "build-old"), dref("api", "build-extra")
    tmpl = f"{R}/api:v2.0.0"
    # 25 traffic on an older revision after a rollback: the template runs rel2, traffic is on the older revision
    s = svc_t("svc-api", tmpl, status=[{"revisionName": "r-old", "percent": 100, "latestRevision": False}], ready="r-new")
    pages = with_services([s], [rev("r-old", [(None, old)], image_digest=old), rev("r-new", [(None, tmpl)], image_digest=dref("api", "rel2"))])
    r = run_sh(COLLECT, scenario(pages))
    check("25 traffic on an older revision: its image is kept", r["rc"] == 0 and D("build-old") in (r["digests"] or []), r["out"][-300:])
    plan = run_plan(r["digests"] or [])
    check("25 and the plan does not delete it", plan is not None and f"api@{D('build-old')}" not in [i["image"] for i in plan["to_delete"]])
    # a split, and spec.traffic with a 0 percent tag
    s = svc_t("svc-api", tmpl, status=[{"revisionName": "r-a", "percent": 60}, {"revisionName": "r-b", "percent": 40}],
              spec=[{"revisionName": "r-tag", "percent": 0, "tag": "canary"}, {"latestRevision": True, "percent": 100}])
    pages = with_services([s], [rev("r-a", [(None, dref("api", "build-old"))], image_digest=dref("api", "build-old")),
                                rev("r-b", [(None, dref("web", "webdig"))], image_digest=dref("web", "webdig")),
                                rev("r-tag", [(None, new)], image_digest=new)])
    r = run_sh(COLLECT, scenario(pages))
    check("25 a split and a 0 percent tag in spec.traffic: all three images are kept",
          r["rc"] == 0 and {D("build-old"), D("webdig"), D("build-extra")} <= set(r["digests"] or []), r["out"][-300:])
    # latestReadyRevisionName with no traffic entry for it, and a latestRevision entry with no name
    s = svc_t("svc-api", tmpl, status=[{"latestRevision": True, "percent": 100}], ready="r-ready")
    pages = with_services([s], [rev("r-ready", [(None, new)], image_digest=new)])
    r = run_sh(COLLECT, scenario(pages))
    check("25 latestReadyRevisionName is protected, and an entry with no revisionName is no error",
          r["rc"] == 0 and D("build-extra") in (r["digests"] or []), r["out"][-300:])
    # a revision named twice (status and spec, and by two services) is protected and read once
    s2 = svc_t("svc-b", f"{R}/web@{D('webdig')}", status=[{"revisionName": "r-ready", "percent": 100}])
    pages = with_services([s, s2], [rev("r-ready", [(None, new)], image_digest=new)])
    r = run_sh(COLLECT, scenario(pages))
    check("25 a revision named by two services: fine", r["rc"] == 0 and len(calls_to(r, "revisions")) == 1, r["out"][-300:])
    # 26 one call; none without a name; none without a service; a second page
    check("26 one revisions call for the whole project", len(calls_to(r, "revisions")) == 1 and len(calls_to(r, "services")) == 1, str(r["calls"]))
    r = run_sh(COLLECT, scenario())
    check("26 no service names a revision: the list is not read", r["rc"] == 0 and calls_to(r, "revisions") == [], str(calls_to(r, "revisions")))
    r = run_sh(COLLECT, scenario(main_pages(svcs=[])))
    check("26 no service at all: the list is not read", r["rc"] == 0 and calls_to(r, "revisions") == [], str(calls_to(r, "revisions")))
    s = svc_t("svc-api", tmpl, status=[{"revisionName": "r-p2", "percent": 100}, {"revisionName": "r-p1", "percent": 0}])
    pages = with_services([s])
    pages[f"{PROJECT}/{REGION}/revisions/"] = rlst([rev("r-p1", [(None, old)], image_digest=old)], cont="rt1")
    pages[f"{PROJECT}/{REGION}/revisions/rt1"] = rlst([rev("r-p2", [(None, new)], image_digest=new)])
    r = run_sh(COLLECT, scenario(pages))
    urls = calls_to(r, "revisions")
    check("26 revisions on two pages: both images kept, second call carries the token",
          r["rc"] == 0 and {D("build-old"), D("build-extra")} <= set(r["digests"] or []) and len(urls) == 2 and urls[1].endswith("?continue=rt1"), str(urls))
    # a listed project's revisions are read with its own token
    env1 = slot_env(1, "proj-stage", REGION, "stage-sa@proj-stage.iam.gserviceaccount.com")
    pages = main_pages()
    pages[f"proj-stage/{REGION}/services/"] = lst([svc_t("stg-api", STAGE_IMG, status=[{"revisionName": "r-s", "percent": 100}])])
    pages[f"proj-stage/{REGION}/jobs/"] = jlst([])
    pages[f"proj-stage/{REGION}/revisions/"] = rlst([rev("r-s", [(None, dref("web", "webdig"))], image_digest=dref("web", "webdig"))])
    r = run_sh(COLLECT, scenario(pages), env=env1, creds=(1,))
    cfgs = [c["cfg"] for c in r["calls"] if c["tool"] == "curl" and c["url"].endswith("/proj-stage/revisions")]
    check("26 a listed project's revisions are read with its slot's token", r["rc"] == 0 and len(cfgs) == 1 and "tok-cred-1.json" in cfgs[0], str(cfgs))
    # 27 a named revision missing
    s = svc_t("svc-api", tmpl, status=[{"revisionName": "r-late", "percent": 100}])
    present = rev("r-late", [(None, new)], image_digest=new)
    pages = with_services([s])
    pages[f"{PROJECT}/{REGION}/revisions/"] = {"seq": [rlst([]), rlst([present])]}
    r = run_sh(COLLECT, scenario(pages))
    check("27 missing at first, there on the second read: kept, services and revisions read twice",
          r["rc"] == 0 and D("build-extra") in (r["digests"] or []) and len(calls_to(r, "revisions")) == 2 and len(calls_to(r, "services")) == 2, r["out"][-300:])
    pages[f"{PROJECT}/{REGION}/revisions/"] = rlst([])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("27 still missing after the second read", r)
    check("27 still missing: the revision and the service are named, both lists read exactly twice",
          err_line(PROJECT, REGION, "revision r-late of service svc-api") in r["out"] and count_errs(r["out"]) == 1
          and len(calls_to(r, "revisions")) == 2 and len(calls_to(r, "services")) == 2, r["out"][-400:])
    # the second read of the services shows the revision is no longer named (a deploy in between)
    pages = with_services([s])
    pages[f"{PROJECT}/{REGION}/services/"] = {"seq": [lst([s]), lst([svc_t("svc-api", tmpl, status=[{"revisionName": "r-x", "percent": 100}])])]}
    pages[f"{PROJECT}/{REGION}/revisions/"] = {"seq": [rlst([]), rlst([rev("r-x", [(None, old)], image_digest=old)])]}
    r = run_sh(COLLECT, scenario(pages))
    check("27 a deploy between the reads: what the second read names is used", r["rc"] == 0 and D("build-old") in (r["digests"] or []), r["out"][-300:])
    # 28 the revisions list is read as strictly as the others
    s = svc_t("svc-api", tmpl, status=[{"revisionName": "r-a", "percent": 100}])
    for label, ent in (("fails", err()), ("is the wrong kind", {"code": 200, "body": {"kind": "ServiceList", "items": []}}),
                       ("has an unreachable", rlst([], unreachable=["x"])), ("has items that is text", {"code": 200, "body": {"kind": "RevisionList", "items": "x"}})):
        pages = with_services([s])
        pages[f"{PROJECT}/{REGION}/revisions/"] = ent
        r = run_sh(COLLECT, scenario(pages))
        failed_clean(f"28 the revisions list {label}", r)
        check(f"28 the revisions list {label}: named", err_line(PROJECT, REGION, "the list of revisions") in r["out"], r["out"][-300:])
    for label, st in (("a revisionName that is a number", {"revisionName": 5, "percent": 100}), ("a revisionName that is an object", {"revisionName": {"a": 1}})):
        pages = with_services([svc_t("svc-api", tmpl, status=[st])], [])
        r = run_sh(COLLECT, scenario(pages))
        failed_clean(f"28 {label}", r)
        check(f"28 {label}: named", err_line(PROJECT, REGION, "the revisions named by the services") in r["out"], r["out"][-300:])
    for label, sv in (("traffic that is text", svc_t("svc-api", tmpl, status="x")),
                      ("a latestReadyRevisionName that is a list", svc_t("svc-api", tmpl, ready=["x"]))):
        r = run_sh(COLLECT, scenario(with_services([sv], [])))
        failed_clean(f"28 {label}", r)


def revision_digests():
    tmpl = f"{R}/web@{D('webdig')}"
    tag_a, tag_b = f"{R}/api:v2.0.0", f"{R}/web:v1.1.0"

    def one(revision, name="r1"):
        s = svc_t("svc-api", tmpl, status=[{"revisionName": name, "percent": 100}])
        return run_sh(COLLECT, scenario(with_services([s], [revision])))

    r = one(rev("r1", [(None, tag_a)], statuses=[(None, dref("api", "build-old"))]))
    check("29 union: the status digest AND the spec's resolved tag are both kept",
          r["rc"] == 0 and {D("build-old"), D("rel2")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [("a", tag_a), ("b", tag_b)], statuses=[("b", dref("api", "build-extra")), ("a", dref("api", "build-old"))]))
    check("29 two containers: every status digest and every spec reference is kept",
          r["rc"] == 0 and {D("build-old"), D("build-extra"), D("rel2"), D("web-rel2")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [(None, tag_a)], image_digest=dref("api", "build-old")))
    check("29 one unnamed container: status.imageDigest and the spec's tag are both kept",
          r["rc"] == 0 and {D("build-old"), D("rel2")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [(None, tag_a), (None, tag_b)], image_digest=dref("api", "build-old")))
    check("29 two unnamed containers: status.imageDigest is kept and both spec images are resolved",
          r["rc"] == 0 and {D("rel2"), D("web-rel2"), D("build-old")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [(None, tag_a)]))
    check("29 no digest in the answer: the spec's image is resolved", r["rc"] == 0 and D("rel2") in r["digests"], r["out"][-300:])
    r = one(rev("r1", [("a", tag_a)], statuses=[("a", dref("api", "build-old")), ("side", dref("api", "build-extra"))]))
    check("29 a status entry whose container is not in the spec is kept too", r["rc"] == 0 and {D("build-old"), D("build-extra")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [(None, tag_a)], statuses=[(None, "other-docker.pkg.dev/x/y/z@" + D("zz"))]))
    check("29 a status digest of another repository is skipped, and our spec reference is kept",
          r["rc"] == 0 and "skip (other repo): revision/r1" in r["out"] and D("zz") not in r["digests"] and D("rel2") in r["digests"], r["out"][-300:])
    # B1/S1 of the final review: the union of everything that can name an image
    old, tagm = D("really-running"), f"{R}/api:main"
    mv = scenario(with_services([svc_t("svc-api", tmpl, status=[{"revisionName": "r1", "percent": 100}])], [rev("r1", [("app-1", tagm)], image_digest=f"{R}/api@{old}")]),
                  tags=dict(WORLD["tags"], **{tagm: D("tag-moved")}))
    r = run_sh(COLLECT, mv)
    check("29 one NAMED container, tag moved, only status.imageDigest: the running digest and the moved tag are kept",
          r["rc"] == 0 and {old, D("tag-moved")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [("a", tag_a), ("b", tag_b)], image_digest=dref("api", "build-old")))
    check("29 two named containers with only imageDigest: it is kept, and each container's spec reference too",
          r["rc"] == 0 and {D("build-old"), D("rel2"), D("web-rel2")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [("a", f"{R}/api:gone"), ("b", tag_b)], image_digest=dref("api", "build-old")))
    failed_clean("29 two named containers, only imageDigest, a spec tag that does not resolve: a problem (no digest of its own)", r)
    r = one(rev("r1", [("a", f"{R}/api:gone")], statuses=[("a", dref("api", "build-old"))]))
    check("29 a spec tag that does not resolve is fine when the container has its own status digest",
          r["rc"] == 0 and D("build-old") in r["digests"] and "does not resolve" in r["out"], r["out"][-300:])
    r = one(rev("r1", [(None, f"{R}/api:gone")], image_digest=dref("api", "build-old")))
    check("29 the same for one unnamed container and status.imageDigest", r["rc"] == 0 and D("build-old") in r["digests"], r["out"][-300:])
    r = one(rev("r1", [("a", f"{R}/api@{D('index')}")], statuses=[("a", dref("api", "child"))]))
    check("29 spec = index digest, status = child digest: both kept", r["rc"] == 0 and {D("index"), D("child")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [("a", f"{R}/api@{D('index')}")], statuses=[("a", f"mirror.gcr.io/x/api@{D('index')}")]))
    check("29 status digest under another path: the spec's digest in our repository is still kept", r["rc"] == 0 and D("index") in r["digests"], r["out"][-300:])
    r = one(rev("r1", [("a", tag_a)], statuses=[("a", D("bare"))]))
    check("29 a bare sha256 status digest counts for this repository", r["rc"] == 0 and {D("bare"), D("rel2")} <= set(r["digests"]), r["out"][-300:])
    r = one(rev("r1", [("a", tag_a)], image_digest=D("bare2")))
    check("29 a bare status.imageDigest counts too", r["rc"] == 0 and D("bare2") in r["digests"], r["out"][-300:])
    for label, dg in (("a form that is not known", "latest"), ("a short bare digest", "sha256:abc"), ("a path with a short digest", f"{R}/api@sha256:abc")):
        r = one(rev("r1", [("a", tag_a)], statuses=[("a", dg)]))
        failed_clean(f"29 a status digest in {label}", r)
        check(f"29 a status digest in {label}: the revision is named", "revision r1 of service svc-api" in r["out"], r["out"][-300:])
    r = one(rev("r1", [("a", tag_a)], statuses=[("a", 5)]))
    failed_clean("29 a status digest that is not text", r)
    # round 3
    gone = f"{R}/api:gone"
    r = one(rev("r1", [("a", gone)], statuses=[("a", f"mirror.gcr.io/x/api@{D('foreign')}")]))
    failed_clean("30a a foreign status digest does not excuse an unreadable tag of ours", r)
    check("30a no false note about a recorded status digest", "its status digest is recorded" not in r["out"], r["out"][-300:])
    r = one(rev("r1", [("a", gone)], image_digest=f"mirror.gcr.io/x/api@{D('foreign')}"))
    failed_clean("30a the same with a foreign status.imageDigest", r)
    r = one(rev("r1", [("a", gone)], statuses=[("a", D("bare-own"))]))
    check("30a a bare status digest does excuse it (and the note is true)", r["rc"] == 0 and "does not resolve; its status digest is recorded" in r["out"], r["out"][-300:])
    for label, val in (("an object", {"a": 1}), ("text", "x"), ("a number", 3)):
        rv = rev("r1", [("a", tag_a)])
        rv["status"]["containerStatuses"] = val
        r = one(rv)
        failed_clean(f"30b containerStatuses is {label}", r)
        check(f"30b containerStatuses is {label}: named", "could not read running images" in r["out"], r["out"][-300:])
    rv = rev("r1", [("a", tag_a)])
    rv["status"]["containerStatuses"] = None
    check("30b containerStatuses null: fine", one(rv)["rc"] == 0)
    check("30b containerStatuses absent: fine", one(rev("r1", [("a", tag_a)]))["rc"] == 0)
    r = one(rev("r1", [("a", tag_a)], statuses=[("a", "")]))
    check("30d imageDigest of the empty text is absent, not an unknown form", r["rc"] == 0 and D("rel2") in r["digests"], r["out"][-300:])
    r = one(rev("r1", [("a", gone)], statuses=[("a", "")]))
    failed_clean("30d an empty imageDigest is no digest of its own: the dead tag is a problem", r)
    r = one(rev("r1", [(None, tag_a)], image_digest=""))
    check("30d status.imageDigest of the empty text is absent", r["rc"] == 0 and D("rel2") in r["digests"], r["out"][-300:])
    # 30e two named containers: the dead tag has its own status digest, the other container does not
    r = one(rev("r1", [("a", gone), ("b", gone)], statuses=[("a", dref("api", "build-old"))]))
    failed_clean("30e two named containers, only a has a status digest: b's dead tag is a problem", r)
    r = one(rev("r1", [("a", gone), ("b", tag_a)], statuses=[("a", dref("api", "build-old"))]))
    check("30e a is excused by its own digest, b is resolved", r["rc"] == 0 and {D("build-old"), D("rel2")} <= set(r["digests"]), r["out"][-300:])
    # 30c a bare digest of a container that names another repository is kept, and is not counted as live for the stop
    s = svc_t("svc-ext", "other-docker.pkg.dev/x/y/z:1", status=[{"revisionName": "r1", "percent": 100}])
    pg = main_pages(svcs=[], jobs=[])
    pg[f"{PROJECT}/{REGION}/services/"] = lst([s])
    pg[f"{PROJECT}/{REGION}/revisions/"] = rlst([rev("r1", [("a", "other-docker.pkg.dev/x/y/z:1")], statuses=[("a", D("bare-foreign"))])])
    r = run_sh(COLLECT, scenario(pg))
    failed_clean("30c a bare digest of a foreign container does not count for the stop", r)
    check("30c the stop says so, and the digest is still protected",
          f"::error::No live digests resolved for {R}. Aborting for safety." in r["out"] and D("bare-foreign") in (r["digests"] or []), r["out"][-300:])
    # M1: a reference without a slash has no host
    r = run_sh(COLLECT, scenario(main_pages(svcs=[{"name": "svc-api", "image": f"{R}/api:v2.0.0"}, {"name": "cache", "image": "redis:7-Alpine"}], jobs=[])))
    check("29 redis:7-Alpine (no host, a capital in the tag) is skipped as another repository", r["rc"] == 0 and "skip (other repo): service/cache" in r["out"], r["out"][-300:])
    r = run_sh(COLLECT, scenario(main_pages(svcs=[{"name": "svc-api", "image": f"{R}/api:v2.0.0"}, {"name": "cache", "image": "Library/redis:7"}], jobs=[])))
    check("29 a namespace with a capital and no dot is no host either", r["rc"] == 0, r["out"][-300:])

    r = one(rev("r1", [(None, "")]))
    failed_clean("29 a revision container with no image and no digest", r)
    check("29 a revision container with no image and no digest: named", err_line(PROJECT, REGION, "revision r1 of service svc-api") in r["out"], r["out"][-300:])
    r = one(rev("r1", [(None, f"{R}/api:gone")]))
    failed_clean("29 a revision whose tag does not resolve", r)
    check("29 a revision whose tag does not resolve: named with the image",
          err_line(PROJECT, REGION, f"revision r1 of service svc-api, image {R}/api:gone") in r["out"] and "NOT_FOUND" in r["out"], r["out"][-300:])
    r = one(rev("r1", [(None, tag_a)], statuses=[(None, f"{R}/api@sha256:abc")]))
    failed_clean("29 a revision digest that is not sha256 plus 64 hex", r)


# Random worlds: what v8.1.0's step keeps is kept now, and for the simple world the plan is the same.
# The collecting step of the v8.1.0 release, taken from the tag (`git show v8.1.0:.github/workflows/cleanup-gar-images.yml`).
# Only its scratch path is changed, so that it writes where the test says.
OLD_COLLECT = (FIX / "collect-v8.1.0.sh").read_text().replace("/tmp/live-digests.txt", "$LIVE_DIGESTS_FILE")
TAGS = {"api:v2.0.0": "rel2", "api:" + "e" * 40: "build-old", "api:" + "f" * 40: "build-extra", "web:v1.1.0": "web-rel2"}
POOL = ["rel2", "build-old", "build-extra", "web-rel2", "webdig", "web-dead"]


def digest_ref(img):
    """What Google reports for an image of this repository: path@digest, the digest the image resolves to."""
    if "@" in img:
        return img
    return f"{img.rsplit(':', 1)[0]}@{D(TAGS[img[len(R) + 1:]])}"


def random_image(rnd):
    if rnd.random() < 0.5:
        return f"{R}/{rnd.choice(list(TAGS))}"
    return dref(rnd.choice(["api", "web"]), rnd.choice(POOL))


def random_world(rnd, simple):
    pages, svcs = main_pages(svcs=[], jobs=[]), []
    first = f"{R}/api:v2.0.0"
    revs = []
    for i in range(rnd.randint(1, 3)):
        imgs = [first if i == 0 else random_image(rnd)] + ([] if simple else [random_image(rnd) for _ in range(rnd.randint(0, 2))])
        names = [f"r{i}-{k}" for k in range(rnd.randint(1, 3))]
        newest = names[-1]
        if simple:
            traffic = [{"revisionName": newest, "percent": 100}]
            revs.append(rev(newest, [(None, imgs[0])], image_digest=digest_ref(imgs[0])))
            s = svc_t(f"s{i}", imgs[0], status=traffic, ready=newest)
        else:
            named = rnd.sample(names, rnd.randint(0, len(names)))
            for n in names:
                ims = [random_image(rnd) for _ in range(rnd.randint(1, 2))]
                revs.append(rev(n, [(f"c{k}", im) for k, im in enumerate(ims)],
                                statuses=[(f"c{k}", dref("api", rnd.choice(POOL))) for k, _ in enumerate(ims)] if rnd.random() < 0.7 else None))
            s = svc_t(f"s{i}", imgs[0], status=[{"revisionName": n, "percent": 10} for n in named] or None,
                      spec=[{"latestRevision": True, "percent": 100}], ready=rnd.choice(names + [None]), extra=[{"image": x} for x in imgs[1:]])
            if not s["status"].get("traffic"):
                s["status"].pop("traffic", None)
        svcs.append(s)
    pages[f"{PROJECT}/{REGION}/services/"] = lst(svcs)
    pages[f"{PROJECT}/{REGION}/revisions/"] = rlst(revs)
    jobs = [job(f"j{k}", random_image(rnd)) for k in range(rnd.randint(0, 2))]
    pages[f"{PROJECT}/{REGION}/jobs/"] = jlst(jobs)
    tags = {f"{R}/{t}": D(d) for t, d in TAGS.items()}
    return scenario(pages, tags=tags)


def random_worlds():
    import random
    rnd = random.Random(20261217)
    bad, same, ran = [], 0, 0
    for n in range(60):
        simple = n % 2 == 0
        scn = random_world(rnd, simple)
        old = run_sh(COLLECT, scn, sh=OLD_COLLECT)
        new = run_sh(COLLECT, scn)
        ran += 1
        if old["rc"] != 0 or new["rc"] != 0 or not set(old["digests"]) <= set(new["digests"]):
            bad.append((n, old["rc"], new["rc"], old["out"][-200:], new["out"][-300:]))
        elif simple and old["digests"] == new["digests"] and run_plan(old["digests"]) == run_plan(new["digests"]):
            same += 1
    check("30 60 random worlds: both steps run, and v8.1.0's live set is inside the new one", ran == 60 and not bad, str(bad[:2]))
    check("30 30 simple worlds (one container, traffic on the newest revision): same digests and the same delete plan", same == 30, f"{same} of 30")


def pages_and_keys():
    ent = [dict(VALID)]
    raw = '[{"project": "proj-a", "project": "proj-b", "wif_provider": "w", "service_account": "s@x"}]'
    r = validate(raw)
    failed_clean("31 a key written twice", r)
    check("31 a key written twice: the entry and the key are named", PFX + "entry 1: repeated key 'project'" in r["out"].splitlines(), r["out"][-300:])
    check("31 a key written twice: no slot output", "project_1=" not in r["outputs"])
    raw2 = '[{"project": "proj-a", "wif_provider": "w", "service_account": "s@x"}, {"project": "proj-b", "region": "r", "region": "q", "wif_provider": "w", "service_account": "s@x"}]'
    r = validate(raw2)
    check("31 the second entry's repeated key is named with its number", PFX + "entry 2: repeated key 'region'" in r["out"].splitlines(), r["out"][-300:])
    # 32 jobs on two pages
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-api", f"{R}/api:v2.0.0")])
    pages[f"{PROJECT}/{REGION}/jobs/"] = jlst([job("job-one", f"{R}/api:v2.0.0")], cont="jt1")
    pages[f"{PROJECT}/{REGION}/jobs/jt1"] = jlst([job("job-two", f"{R}/api:{'f' * 40}")])
    r = run_sh(COLLECT, scenario(pages))
    urls = calls_to(r, "jobs")
    check("32 jobs on two pages: the image only page 2 holds is kept, the second call carries the token",
          r["rc"] == 0 and D("build-extra") in (r["digests"] or []) and len(urls) == 2 and urls[1].endswith("?continue=jt1"), str(urls) + r["out"][-200:])
    pages[f"{PROJECT}/{REGION}/jobs/jt1"] = err(500, "Internal error")
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("32 jobs page 2 fails", r)
    check("32 jobs page 2 fails: named", err_line(PROJECT, REGION, "the list of jobs") in r["out"])
    # 33 the shape of digests and images
    tag = f"{R}/api:v2.0.0"
    odd_digests = {"short": "sha256:abc", "upper case": "sha256:" + "A" * 64, "too long": "sha256:" + "a" * 65, "other algorithm": "sha512:" + "a" * 64}
    for label, dg in odd_digests.items():
        tags = dict(WORLD["tags"])
        tags[tag] = dg
        r = run_sh(COLLECT, scenario(tags=tags))
        failed_clean(f"33 the registry answers a digest that is {label}", r)
        check(f"33 {label}: named", err_line(PROJECT, REGION, f"service svc-api, image {tag}") in r["out"], r["out"][-300:])
    for label, img in (("a short digest in the image", f"{R}/api@sha256:abc"), ("an upper-case digest in the image", f"{R}/api@sha256:{'A' * 64}"),
                       ("a space in the image", f"{R}/api:v2.0.0 x"), ("a leading space", f" {R}/api:v2.0.0"), ("a tab", f"{R}/api:v2\t.0.0"),
                       ("a trailing newline", f"{R}/api:v2.0.0\n"), ("a capital letter in the host", "Asia-southeast1-docker.pkg.dev/proj-main/backend/api:v2.0.0"),
                       ("a capital letter in the host of another repository", "Other-docker.pkg.dev/x/y/z:1")):
        pages = main_pages(svcs=[{"name": "svc-api", "image": img}], jobs=[])
        r = run_sh(COLLECT, scenario(pages))
        failed_clean(f"33 {label}", r)
        check(f"33 {label}: the run says it could not read the service", "could not read running images in" in r["out"] and "service svc-api" in r["out"], r["out"][-300:])
    # the same checks apply to a revision's digest and image
    s = svc_t("svc-api", tag, status=[{"revisionName": "r1", "percent": 100}])
    r = run_sh(COLLECT, scenario(with_services([s], [rev("r1", [(None, f"{R}/api@sha256:abc")])])))
    failed_clean("33 a revision's image with a short digest", r)
    r = run_sh(COLLECT, scenario(with_services([s], [rev("r1", [(None, f"{R}/api:v2.0.0 x")])])))
    failed_clean("33 a revision's image with a space", r)
    # unreachable: any type but a list stops the run
    for label, val in (("true", True), ("null", None), ("text", "x"), ("an object", {"a": 1}), ("a number", 0)):
        pages = main_pages()
        pages[f"{PROJECT}/{REGION}/jobs/"] = jlst([], unreachable=val)
        r = run_sh(COLLECT, scenario(pages))
        failed_clean(f"33 unreachable is {label}", r)
        check(f"33 unreachable is {label}: named", err_line(PROJECT, REGION, "the list of jobs") in r["out"], r["out"][-300:])


def main():
    for fn in (case1, case2_3, case4_5, case6_10, case11, case12_16, case17, case18, bad_answers, odd_entries, three_slots,
               other_reads, every_container, revisions_with_traffic, revision_digests, random_worlds, pages_and_keys):
        fn()
    print(f"{RAN} checks run, {len(FAILURES)} failed")
    if RAN == 0 or FAILURES:
        sys.exit(1)


if __name__ == "__main__":
    main()
