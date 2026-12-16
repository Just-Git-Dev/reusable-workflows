#!/usr/bin/env python3
"""Step-body tests for cleanup-gar-images.yml, v8.2.0: the strict read of running images and
`live_image_projects` (docs/cleanup-gar-images.md, "Test cases for v8.2.0", cases 1 to 17).

The real `run:` bodies are taken from the workflow YAML and run under `bash -eo pipefail` with a stub `gcloud`
and a stub `curl` on PATH. Both stubs log every call and answer from a scenario file. The plan step runs on
the digests the collecting step wrote. Case 1 compares with tests/fixtures-cleanup-live/v810-result.json: the
digests and the delete plan that the UNCHANGED v8.1.0 workflow made from tests/fixtures-cleanup-live/world.json.

Usage:  python3 tests/run_cleanup_live_projects_tests.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures-cleanup-live"
WORKFLOW = ROOT / ".github" / "workflows" / "cleanup-gar-images.yml"
VALIDATE = "Validate live_image_projects"
COLLECT = "Collect live image digests (all Services + Jobs)"
PLAN = "Compute delete-set (all images in repo)"
FAILURES = []
RAN = 0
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
elif a[:4] == ["artifacts", "docker", "images", "describe"]:
    d = S["tags"].get(a[4])
    if d is None:
        sys.stderr.write("NOT_FOUND: Image " + a[4] + " not found\\n"); sys.exit(1)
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
with open(os.environ["STUB_DIR"] + "/calls.log", "a") as fh:
    fh.write(json.dumps({"tool": "curl", "argv": a, "url": url, "cfg": cfg}) + "\\n")
rest = url.split("://", 1)[1]
host, path = rest.split("/", 1)
region = host.split("-run.googleapis.com")[0]
path, _, q = path.partition("?")
parts = path.split("/")
proj, kind = parts[-2], parts[-1]
tok = q.split("continue=", 1)[1] if "continue=" in q else ""
key = "/".join([proj, region, kind, tok])
ent = S["pages"].get(key)
if ent is None:
    ent = {"code": 404, "body": {"error": {"message": "no page for " + key}}}
if ent.get("curl_fail"):
    sys.stderr.write(ent["curl_fail"] + "\\n"); sys.exit(7)
body = ent["body"] if isinstance(ent["body"], str) else json.dumps(ent["body"])
if out:
    open(out, "w").write(body)
sys.stdout.write(str(ent["code"]))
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
    return sh[start:sh.index("\nPY\n", start)] + "\n"


# ---- scenario builders ----
def svc(name, image, extra=None):
    cs = [{"image": image}] + (extra or [])
    return {"metadata": {"name": name}, "spec": {"template": {"spec": {"containers": cs}}}}


def job(name, image):
    return {"metadata": {"name": name}, "spec": {"template": {"spec": {"template": {"spec": {"containers": [
        {"image": image}] if image else [{}]}}}}}}


def svc_noimg(name):
    return {"metadata": {"name": name}, "spec": {"template": {"spec": {"containers": [{}]}}}}


def lst(items, cont=None, **more):
    b = {"kind": "ServiceList", "items": items, "metadata": {}}
    if cont:
        b["metadata"]["continue"] = cont
    b.update(more)
    return {"code": 200, "body": b}


def err(code=403, msg="Permission denied"):
    return {"code": code, "body": {"error": {"code": code, "message": msg}}}


def main_pages(svcs=None, jobs=None, project=PROJECT, region=REGION):
    svcs = WORLD["main"]["services"] if svcs is None else svcs
    jobs = WORLD["main"]["jobs"] if jobs is None else jobs
    return {f"{project}/{region}/services/": lst([svc(s["name"], s["image"]) for s in svcs]),
            f"{project}/{region}/jobs/": lst([job(j["name"], j["image"]) for j in jobs])}


def scenario(pages=None, tags=None, token_fail=None):
    return {"pages": pages if pages is not None else main_pages(), "tags": tags if tags is not None else WORLD["tags"],
            "token_fail": token_fail or []}


def slot_env(i, project, region, sa, allow_empty="false"):
    return {f"SLOT_{i}_PROJECT": project, f"SLOT_{i}_REGION": region, f"SLOT_{i}_SA": sa,
            f"SLOT_{i}_ALLOW_EMPTY": allow_empty}


def stage_pages(svcs, jobs, project="proj-stage", region=REGION):
    return {f"{project}/{region}/services/": lst([svc(n, i) for n, i in svcs]),
            f"{project}/{region}/jobs/": lst([job(n, i) for n, i in jobs])}


def run_sh(name, scn, env=None, creds=(), stub_cred=True):
    """Run one step body. `creds`: slot numbers whose credentials file exists (non-empty)."""
    sh = body(name)
    if sh is None:
        return {"rc": -1, "out": f"step '{name}' not found", "calls": [], "digests": None, "summary": "", "outputs": "",
                "dir": None}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        for tool, src in (("gcloud", GCLOUD), ("curl", CURL)):
            (tmp / "bin" / tool).write_text(src.replace("__PY__", sys.executable))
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
    check("4 two pages: the image only page 2 holds is kept", r["digests"] is not None and "sha256:build-extra" in r["digests"],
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
    pages4[f"{PROJECT}/{REGION}/jobs/"] = lst([], unreachable=["europe-west1"])
    r = run_sh(COLLECT, scenario(pages4))
    failed_clean("5 unreachable is not empty", r)
    check("5 unreachable: named, with the place", err_line(PROJECT, REGION, "the list of jobs") in r["out"] and "europe-west1" in r["out"])
    pages5 = main_pages()
    pages5[f"{PROJECT}/{REGION}/jobs/"] = lst([], unreachable=[])
    check("5 an empty unreachable list is fine", run_sh(COLLECT, scenario(pages5))["rc"] == 0)


# ---------------------------------------------------------------- case 6, 7, 8, 9, 10
def case6_10():
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-api", f"{R}/api:v2.0.0"), svc_noimg("svc-bare")])
    r = run_sh(COLLECT, scenario(pages))
    failed_clean("6 service with no image", r)
    check("6 service with no image: named", err_line(PROJECT, REGION, "service svc-bare") in r["out"], r["out"][-400:])
    pages = main_pages()
    pages[f"{PROJECT}/{REGION}/jobs/"] = lst([job("job-bare", "")])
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
    # 8: other repo skipped, only the first container read
    pages = main_pages(svcs=[], jobs=[])
    pages[f"{PROJECT}/{REGION}/services/"] = lst([svc("svc-a", f"{R}/api:v2.0.0", extra=[{"image": f"{R}/api:{'f' * 40}"}]),
                                                  svc("svc-o", "other-docker.pkg.dev/x/y/z:1")])
    r = run_sh(COLLECT, scenario(pages))
    check("8 other repository: skipped, exit 0", r["rc"] == 0 and "skip (other repo): service/svc-o" in r["out"], r["out"][-300:])
    check("8 only the first container's image is read (documented limit)", r["digests"] == ["sha256:rel2"], str(r["digests"]))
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
    pages.update(stage_pages([("stg-api", STAGE_IMG)], [("stg-job", f"{R}/web@sha256:webdig")]))
    r = run_sh(COLLECT, scenario(pages), env=env1, creds=(1,))
    check("12 extra project: exit 0", r["rc"] == 0, r["out"][-400:])
    check("12 the image only the listed project runs is kept", r["digests"] is not None and "sha256:build-extra" in r["digests"],
          str(r["digests"]))
    plan = run_plan(r["digests"] or [])
    gone = sorted(i["image"] for i in plan["to_delete"]) if plan else None
    check("12 and the plan does not delete it", plan is not None and "api@sha256:build-extra" not in gone, str(gone))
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
        pg[f"proj-stage/{REGION}/jobs/"] = lst([])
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
        pg.update(stage_pages([(f"s{n}", f"{R}/web@sha256:webdig")], [], project=p, region=rg))
        pg[f"{p}/{rg}/jobs/"] = lst([])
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


def main():
    for fn in (case1, case2_3, case4_5, case6_10, case11, case12_16, case17):
        fn()
    print(f"{RAN} checks run, {len(FAILURES)} failed")
    if RAN == 0 or FAILURES:
        sys.exit(1)


if __name__ == "__main__":
    main()
