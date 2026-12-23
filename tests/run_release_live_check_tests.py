#!/usr/bin/env python3
"""Self-test for .github/workflows/release-live-check.yml and the revision label of deploy-cloud-run.yml
(plans/2026-12-23-release-publish-starts-deploy.md, sections 3.4, 3.9 and 4.1; tests T60 to T64 and T66).

The workflow's `run:` steps are executed, with `env:` and `if:` evaluated from its own expressions, against
a stubbed `gcloud` and a fake registry. The registry is the Docker Registry HTTP API v2 of Artifact
Registry (manifests and blobs); it answers both `curl` and Python's `urllib`. Every call is logged.
`uses:` steps (sign-in, gcloud setup) are not run; T60 reads the sign-in step and its place from the file.

The inputs are those of build decision B4, in ARGS and SERVICE_ARGS below.

Usage:  python3 tests/run_release_live_check_tests.py     (PyYAML and jq needed)
"""
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import traceback
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_deploy_split_tests import ENV_EXPR, _str, ev  # noqa: E402  the expression evaluator, the Environment

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows" / "release-live-check.yml"
DEPLOY_YML = ROOT / ".github" / "workflows" / "deploy-cloud-run.yml"
LABEL = "org.opencontainers.image.revision"

SHA, OTHER_SHA = "a" * 40, "b" * 40
IMG, OTHER_IMG = "sha256:" + "1" * 64, "sha256:" + "2" * 64
CHILD, ATTEST = "sha256:" + "3" * 64, "sha256:" + "4" * 64
CONFIG, ATTEST_CONFIG = "sha256:" + "5" * 64, "sha256:" + "6" * 64
OTHER_CHILD, OTHER_CONFIG = "sha256:" + "7" * 64, "sha256:" + "8" * 64
HOST, PATH_ = "asia-southeast1-docker.pkg.dev", "p-reg/backend/api"

# The names of build decision B4. image_path is <region>-docker.pkg.dev/<project>/<repo>/<name>.
ARGS = dict(commit=SHA, image_digest=IMG, image_path=f"{HOST}/{PATH_}",
            service_account="release@p-run.iam.gserviceaccount.com",
            wif_provider="projects/1/locations/global/workloadIdentityPools/p/providers/x",
            github_environment="production")
SERVICE_ARGS = dict(service="svc", gcp_project="p-run", gcp_region="asia-southeast1")

# What a manifest request has to accept, or the registry answers with another form of the image.
MANIFEST_TYPES = ["application/vnd.oci.image.index.v1+json",
                  "application/vnd.docker.distribution.manifest.list.v2+json",
                  "application/vnd.oci.image.manifest.v1+json",
                  "application/vnd.docker.distribution.manifest.v2+json"]

FAILURES = []

# One program answers gcloud and curl; sitecustomize routes urllib to the same registry.
FAKES = r'''
import json, os, sys

def world():
    return json.load(open(os.environ["WORLD"]))

def log(*words):
    with open(os.environ["CALLS"], "a") as f:
        f.write(" ".join(words) + "\n")

def registry(method, url):
    log("registry", method, url)
    w = world()
    if w.get("registry_status"):
        return w["registry_status"], {"errors": [{"message": "boom"}]}
    prefix = "https://%s/v2/%s/" % (w["host"], w["path"])
    if url.startswith(prefix):
        kind, _, digest = url[len(prefix):].partition("/")
        body = w.get(kind, {}).get(digest)
        if body is not None:
            return 200, body
    return 404, {"errors": [{"message": "not found"}]}

def dig(obj, path):
    for part in path.split("."):
        obj = obj.get(part, "") if isinstance(obj, dict) else ""
    return obj if isinstance(obj, str) else json.dumps(obj)

def gcloud(args):
    log("gcloud", *args)
    words, fmt, i = [], "json", 0
    while i < len(args):
        a = args[i]
        if a.startswith("--format="):
            fmt = a.split("=", 1)[1]
        elif a == "--format":
            fmt, i = args[i + 1], i + 1
        elif a in ("--project", "--region", "--platform", "--location"):
            i += 1
        elif not a.startswith("-"):
            words.append(a)
        i += 1
    if words[:2] in (["auth", "print-access-token"], ["auth", "configure-docker"]):
        print("stub-token")
        return 0
    w = world()
    obj = None
    if words[:3] == ["run", "services", "describe"] and words[3] == "svc" and not w.get("service_fail"):
        obj = w["service"]
    elif words[:3] == ["run", "revisions", "describe"] and not w.get("revision_fail"):
        obj = w["revisions"].get(words[3])
    elif words[:3] == ["run", "revisions", "list"] and not w.get("revision_fail"):
        obj = list(w["revisions"].values())
    if obj is None:
        sys.stderr.write("ERROR: (gcloud) PERMISSION_DENIED or not found\n")
        return 1
    if fmt.startswith("value("):
        print("\t".join(dig(obj, p.strip()) for p in fmt[6:-1].split(",")))
    else:
        print(json.dumps(obj))
    return 0

def curl(args):
    url, method, out, write, fail, i = None, "GET", None, None, False, 0
    while i < len(args):
        a = args[i]
        if a.startswith("http"):
            url = a
        elif a in ("-X", "--request"):
            method, i = args[i + 1], i + 1
        elif a in ("-H", "--header", "--max-time", "--retry", "--retry-delay", "--connect-timeout", "-u"):
            i += 1
        elif a in ("-d", "--data", "--data-raw", "-F"):
            method, i = "POST", i + 1
        elif a.startswith("--"):
            if a.startswith("--fail"):
                fail = True
            elif a == "--output":
                out, i = args[i + 1], i + 1
            elif a == "--write-out":
                write, i = args[i + 1], i + 1
        elif a.startswith("-"):
            fail = fail or "f" in a
            if a.endswith("o"):
                out, i = args[i + 1], i + 1
            elif a.endswith("w"):
                write, i = args[i + 1], i + 1
        i += 1
    status, body = registry(method, url)
    text = json.dumps(body)
    failed = fail and status >= 400
    if not failed:
        if out and out != "-":
            open(out, "w").write(text)
        else:
            sys.stdout.write(text)
    if write:
        sys.stdout.write(write.replace("%{http_code}", str(status)).replace("\\n", "\n"))
    if failed:
        sys.stderr.write("curl: (22) The requested URL returned error: %d\n" % status)
        return 22
    return 0
'''

SITECUSTOMIZE = r'''
import io, json, os, urllib.error, urllib.request
import stubfakes

def _urlopen(req, *a, **k):
    url = req if isinstance(req, str) else req.full_url
    method = "GET" if isinstance(req, str) else req.get_method()
    status, body = stubfakes.registry(method, url)
    data = io.BytesIO(json.dumps(body).encode())
    if status >= 400:
        raise urllib.error.HTTPError(url, status, "error", {}, data)
    data.status, data.headers = status, {}
    data.getcode = lambda: status
    return data

urllib.request.urlopen = _urlopen
'''

# --------------------------------------------------------------------------
# the fake cloud


def image(commit, labels=True):
    return {"config": {"Labels": {LABEL: commit} if labels and commit else {"maintainer": "acme"}}}


def manifest(config):
    return {"schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {"digest": config}, "layers": []}


def index(*children):
    return {"schemaVersion": 2, "mediaType": "application/vnd.oci.image.index.v1+json",
            "manifests": [{"digest": d, "platform": {"os": o, "architecture": a}} for d, o, a in children]}


def revision(name, digest):
    ref = f"{HOST}/{PATH_}@{digest}"
    return {"metadata": {"name": name}, "spec": {"containers": [{"image": ref}]}, "status": {"imageDigest": ref}}


def world(*, commit=SHA, labels=True, kind="plain", traffic=None, revisions=None, latest="rev-1", **fail):
    w = {"host": HOST, "path": PATH_, "blobs": {CONFIG: image(commit, labels), ATTEST_CONFIG: {"config": {}}}}
    if kind == "plain":
        w["manifests"] = {IMG: manifest(CONFIG)}
    else:
        kids = [(ATTEST, "unknown", "unknown")]
        kids.append((CHILD, "linux", "arm64" if kind == "arm-only" else "amd64"))
        w["manifests"] = {IMG: index(*kids), CHILD: manifest(CONFIG), ATTEST: manifest(ATTEST_CONFIG)}
        if kind.startswith("two-amd64"):  # a second linux/amd64 child, labelled with OTHER_CHILD_COMMIT
            w["manifests"][IMG] = index(*kids, (OTHER_CHILD, "linux", "amd64"))
            w["manifests"][OTHER_CHILD] = manifest(OTHER_CONFIG)
            w["blobs"][OTHER_CONFIG] = image(SHA if kind == "two-amd64-same" else OTHER_SHA)
    w["revisions"] = {n: revision(n, d) for n, d in (revisions or {"rev-1": IMG}).items()}
    w["service"] = {"metadata": {"name": "svc"},
                    "status": {"latestReadyRevisionName": latest, "latestCreatedRevisionName": latest,
                               "traffic": traffic or [{"revisionName": "rev-1", "percent": 100}]}}
    w.update(fail)
    return w


def workflow():
    assert WF.is_file(), f"{WF.relative_to(ROOT)} does not exist"
    return yaml.safe_load(WF.read_text())


def declared(doc):
    return (doc.get("on") or doc.get(True))["workflow_call"]["inputs"]


def the_job(doc):
    jobs = list(doc["jobs"].values())
    assert len(jobs) == 1, f"the workflow has {len(jobs)} jobs, expected one"
    return jobs[0]


def inputs_for(doc, service, **over):
    given = {**ARGS, **(SERVICE_ARGS if service else {}), **over}
    missing = sorted(set(given) - set(declared(doc)))
    assert not missing, f"release-live-check.yml does not declare the input(s) {missing}"
    out = {k: v.get("default", "") for k, v in declared(doc).items()}
    out.update(given)
    needed = sorted(k for k, v in declared(doc).items() if v.get("required") and k not in given)
    assert not needed, f"release-live-check.yml requires input(s) the test does not give: {needed}"
    return out


def run(w, service=True, site=None, **over):
    doc = workflow()
    job = the_job(doc)
    inputs = inputs_for(doc, service, **over)
    gh = {"repository": "acme/api", "sha": "f" * 40, "ref": "refs/heads/main"}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        bin_, py = tmp / "bin", tmp / "py"
        bin_.mkdir()
        py.mkdir()
        (py / "stubfakes.py").write_text(FAKES)
        (py / "sitecustomize.py").write_text(site or SITECUSTOMIZE)
        for name in ("gcloud", "curl"):
            p = bin_ / name
            p.write_text(f"#!{sys.executable}\nimport sys, stubfakes\nsys.exit(stubfakes.{name}(sys.argv[1:]))\n")
            p.chmod(0o755)
        (tmp / "world.json").write_text(json.dumps(w))
        (tmp / "calls").write_text("")
        base = dict(os.environ)
        base.update(PATH=f"{bin_}:{base['PATH']}", PYTHONPATH=str(py), WORLD=str(tmp / "world.json"),
                    CALLS=str(tmp / "calls"), RUNNER_TEMP=str(tmp), GITHUB_WORKSPACE=str(tmp),
                    GITHUB_STEP_SUMMARY=str(tmp / "summary"), GITHUB_REPOSITORY="acme/api", no_proxy="*")
        for k, v in {**(doc.get("env") or {}), **(job.get("env") or {})}.items():
            base[k] = _str(ev(v, inputs, {}, gh))
        steps, rc, out, n_run, first_call = {}, 0, "", 0, None
        for n, step in enumerate(job["steps"]):
            if "run" not in step:
                continue
            cond = step.get("if")
            if cond is not None:
                cond = str(cond) if "${{" in str(cond) else "${{ %s }}" % cond
                if not ev(cond, inputs, steps, gh):
                    continue
            env = dict(base)
            env.update({k: _str(ev(v, inputs, steps, gh)) for k, v in (step.get("env") or {}).items()})
            outfile, envfile = tmp / f"out{n}", tmp / f"env{n}"
            env.update(GITHUB_OUTPUT=str(outfile), GITHUB_ENV=str(envfile))
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
                                _str(ev(step["run"], inputs, steps, gh))],
                               capture_output=True, text=True, env=env, cwd=tmp)
            n_run += 1
            out += p.stdout + p.stderr
            if first_call is None and (tmp / "calls").read_text():
                first_call = n
            for f, into in ((outfile, steps.setdefault(step.get("id") or f"_{n}", {})), (envfile, base)):
                if f.exists():
                    into.update(dict(l.split("=", 1) for l in f.read_text().splitlines() if "=" in l))
            if p.returncode != 0:
                rc = p.returncode
                break
        assert n_run, "the workflow ran no step"
        return {"rc": rc, "out": out, "calls": (tmp / "calls").read_text().splitlines(),
                "first_call": first_call}


def check(label, got, want, ctx=None):
    if got != want:
        extra = f"\n     output: {ctx['out'][-600:]}\n     calls: {ctx['calls'][-6:]}" if ctx else ""
        FAILURES.append(f"{label}\n     got: {got!r}\n    want: {want!r}{extra}")


def fails_with(label, r, *texts):
    check(f"{label}: the job fails", r["rc"] != 0, True, r)
    for t in texts:
        check(f"{label}: says {t!r}", t in r["out"], True, r)


def writes(calls):
    """Calls that are not a read: a registry request that is not GET or HEAD, or another gcloud verb."""
    bad = []
    for c in calls:
        words = c.split()
        if words[0] == "registry":
            if words[1] not in ("GET", "HEAD"):
                bad.append(c)
        elif not ({"describe", "list", "print-access-token", "configure-docker"} & set(words)):
            bad.append(c)
    return bad


def service_reads(r):
    return [c for c in r["calls"] if c.startswith("gcloud") and " run " in c]


NOT_PROVEN = "): not proven, so not live"

# --------------------------------------------------------------------------


def t60_live_happy_path_and_shape():
    for kind in ("plain", "index"):
        r = run(world(kind=kind))
        check(f"{kind}: exit 0", r["rc"], 0, r)
        check(f"{kind}: the manifest was read at the input digest",
              any(c.startswith("registry GET") and c.endswith("/manifests/" + IMG) for c in r["calls"]), True, r)
        check(f"{kind}: the service was read", bool(service_reads(r)), True, r)
        check(f"{kind}: only reads", writes(r["calls"]), [], r)
        check(f"{kind}: the log names the linux/amd64 child of an index",
              f"index {IMG}: linux/amd64 image is {CHILD}" in r["out"], kind == "index", r)
    r = run(world(traffic=[{"revisionName": "rev-1", "percent": 100},
                           {"revisionName": "rev-0", "percent": 0, "tag": "old"}],
                  revisions={"rev-1": IMG, "rev-0": OTHER_IMG}))
    check("a tagged target at 0 percent on an older revision: passes", r["rc"], 0, r)

    doc = workflow()
    job = the_job(doc)
    for service, want in ((True, f"live-commit {SHA}"), (False, f"image-commit {SHA}")):
        inputs = inputs_for(doc, service)
        name = re.sub(r"\$\{\{.*?\}\}", lambda m: _str(ev(m.group(0), inputs)), job.get("name", ""))
        check(f"job name, service={service}", name, want)
    check("the inputs", sorted(declared(doc)), sorted({**ARGS, **SERVICE_ARGS}))
    check("the image input is a string", declared(doc).get("image_digest", {}).get("type"), "string")
    check("the job's Environment is deploy-cloud-run.yml's expression over inputs.github_environment",
          job.get("environment"), ENV_EXPR)
    check("the job's permissions", job.get("permissions", doc.get("permissions")),
          {"id-token": "write", "contents": "read"})
    sign_in = [i for i, s in enumerate(job["steps"])
               if s.get("uses", "").startswith("google-github-actions/auth@")]
    check("one sign-in step (google-github-actions/auth)", len(sign_in), 1)
    for service in (True, False):
        inputs = inputs_for(doc, service)
        first_call = run(world(), service)["first_call"]
        for i in sign_in[:1]:
            step = job["steps"][i]
            got = {k: _str(ev(v, inputs)) for k, v in (step.get("with") or {}).items()}
            check(f"sign-in gets wif_provider, service={service}",
                  got.get("workload_identity_provider"), ARGS["wif_provider"])
            check(f"sign-in gets service_account, service={service}",
                  got.get("service_account"), ARGS["service_account"])
            cond = str(step.get("if", "true"))
            cond = cond if "${{" in cond else "${{ %s }}" % cond
            check(f"sign-in is not skipped, service={service}", bool(ev(cond, inputs)), True)
            check(f"sign-in comes before the first step that reads, service={service}",
                  first_call is not None and i < first_call, True)
    uses = [s["uses"] for s in job["steps"] if "uses" in s]
    check("every third-party action is pinned by sha",
          [u for u in uses if not u.startswith("./") and not re.search(r"@[0-9a-f]{40}$", u)], [])
    check("no inputs expression inside a run body",
          [s.get("name") for s in job["steps"]
           if any("inputs." in e for e in re.findall(r"\$\{\{(.*?)\}\}", s.get("run", ""), re.S))], [])


def t61_live_another_digest_or_split_traffic():
    def l1(rev):
        return f"the revision {rev} that serves svc runs {OTHER_IMG}; the image of commit {SHA} is {IMG}"

    fails_with("another digest", run(world(revisions={"rev-1": OTHER_IMG})), l1("rev-1"))
    split = world(traffic=[{"revisionName": "rev-1", "percent": 50}, {"revisionName": "rev-2", "percent": 50}],
                  revisions={"rev-1": IMG, "rev-2": IMG})
    fails_with("split traffic", run(split), "svc does not serve all traffic from one revision")
    half = world(traffic=[{"revisionName": "rev-1", "percent": 50}])  # the right image, but not all traffic
    fails_with("one entry below 100 percent", run(half), "svc does not serve all traffic from one revision")
    pinned = world(traffic=[{"revisionName": "rev-1", "percent": 100}],
                   revisions={"rev-1": OTHER_IMG, "rev-2": IMG}, latest="rev-2")
    fails_with("newest revision ready and right, traffic on an older one", run(pinned), l1("rev-1"))


def t62_live_label_missing_or_another_commit():
    for service in (True, False):
        r = run(world(commit=OTHER_SHA), service)
        fails_with(f"another commit, service={service}", r,
                   f"carries revision '{OTHER_SHA}', not commit {SHA}", IMG)
        r = run(world(labels=False), service)
        fails_with(f"no label, service={service}", r, f"carries no {LABEL} label", IMG)


def t63_live_read_errors_fail_closed():
    for label, fail in (("registry", {"registry_status": 500}), ("service", {"service_fail": True}),
                        ("revision", {"revision_fail": True})):
        r = run(world(**fail))
        fails_with(f"{label} cannot be read", r, "could not read ", NOT_PROVEN)
        check(f"{label}: only reads", writes(r["calls"]), [], r)


def t64_build_writes_the_revision_label():
    doc = yaml.safe_load(DEPLOY_YML.read_text())
    steps = doc["jobs"]["deploy"]["steps"]
    build = next((s for s in steps if s.get("name") == "Build & push image"), None)
    assert build is not None, "deploy-cloud-run.yml has no step 'Build & push image'"
    labels = (build.get("with") or {}).get("labels", "")
    got = _str(ev(labels, {}, {"commit": {"sha": SHA}}, {"sha": OTHER_SHA}))
    check("the build passes the revision label from the checked-out commit, not github.sha",
          f"{LABEL}={SHA}" in got.splitlines(), True, {"out": f"labels: {labels!r}", "calls": []})
    ids = [s.get("id") for s in steps]
    check("the commit is read before the build", ids.index("commit") < steps.index(build), True)


def t66_live_image_only_call():
    r = run(world(), service=False)
    check("label is the commit: exit 0", r["rc"], 0, r)
    check("no read of any service", service_reads(r), [], r)
    check("the image was read", any(c.startswith("registry GET") for c in r["calls"]), True, r)
    fails_with("no label", run(world(labels=False), service=False), f"carries no {LABEL} label")
    fails_with("another commit", run(world(commit=OTHER_SHA), service=False),
               f"carries revision '{OTHER_SHA}', not commit {SHA}")
    fails_with("an index without a linux/amd64 child", run(world(kind="arm-only"), service=False),
               "could not read ", NOT_PROVEN)
    # exactly one linux/amd64 child: with two, the label of the first says nothing about the other
    for kind in ("two-amd64", "two-amd64-same"):
        for service in (True, False):
            fails_with(f"{kind}, service={service}", run(world(kind=kind), service),
                       "could not read the image (its index has 2 linux/amd64 images", NOT_PROVEN)
    # anything but sha256:<64 hex> stops before the registry is asked: a tag can move between the calls (B11)
    for bad in ("", "v1.4.0", f"{HOST}/{PATH_}@{IMG}", "sha256:" + "1" * 63, "sha256:" + "1" * 65,
                "sha256:" + "g" * 64, "1" * 64):
        for service in (True, False):
            r = run(world(), service, image_digest=bad)
            label = f"image_digest {bad!r}, service={service}"
            fails_with(label, r, f"could not read the image (image_digest '{bad}' is not sha256:<64 hex>"
                                 + NOT_PROVEN)
            check(f"{label}: no registry read", [c for c in r["calls"] if c.startswith("registry")], [], r)


# The real urllib, redirects included. Only the scheme and host of the registry are swapped for a local
# server, and any other address is refused, so nothing here can reach a network.
LOCAL_SITE = r'''
import urllib.request

_Request = urllib.request.Request

class Request(_Request):
    def __init__(self, url, *a, **k):
        url = url.replace("https://@HOST@/", "@REGISTRY@/")
        if not url.startswith("http://127.0.0.1:"):
            raise RuntimeError("the test does not reach " + url)
        super().__init__(url, *a, **k)

urllib.request.Request = Request
'''


def serve(handle):
    """A server on a free local port; handle(path, headers) returns (status, headers, body)."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            status, headers, body = handle(self.path, self.headers)
            self.send_response(status)
            for k, v in dict(headers, **{"Content-Length": str(len(body))}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def t80_live_token_goes_to_the_registry_only():
    for code in (301, 302, 303, 307):
        w = world(kind="index")
        registry, storage = [], []  # (path, headers) of every request each server got

        def stored(path, headers):
            storage.append((path, headers))
            return 200, {}, json.dumps(w["blobs"][path.rsplit("/", 1)[-1]]).encode()

        def answer(path, headers):
            registry.append((path, headers))
            if headers.get("Authorization") != "Bearer stub-token":
                return 401, {}, b"{}"
            prefix, kind, digest = path.rsplit("/", 2)
            if prefix != f"/v2/{PATH_}":
                return 404, {}, b"{}"
            if kind == "blobs":
                return code, {"Location": f"{storage_url}/blob/{digest}"}, b""
            return 200, {}, json.dumps(w["manifests"][digest]).encode()

        storage_server, storage_url = serve(stored)
        registry_server, registry_url = serve(answer)
        try:
            r = run(w, False, site=LOCAL_SITE.replace("@HOST@", HOST).replace("@REGISTRY@", registry_url))
        finally:
            for server in (registry_server, storage_server):
                server.shutdown()
                server.server_close()
        check(f"{code}: exit 0 with a registry that wants the token", r["rc"], 0, r)
        check(f"{code}: the blob read was followed to the second server", len(storage), 1, r)
        check(f"{code}: the second server got no Authorization header",
              [h.get("Authorization") for _, h in storage if h.get("Authorization")], [], r)
        manifests = [h.get("Accept", "") for p, h in registry if "/manifests/" in p]
        check(f"{code}: the index and its child were asked for", len(manifests), 2, r)
        for accept in manifests:
            check(f"{code}: the manifest request accepts both index and both image types",
                  sorted(accept.split(",")), sorted(MANIFEST_TYPES), r)


def t81_live_refuses_another_registry_host_or_no_place():
    good = f"{HOST}/{PATH_}"
    for bad in (f"evil.example/x-docker.pkg.dev/{PATH_}", f"{HOST}@evil.example/{PATH_}", good + "\n",
                f"{good}:v1.4.0", f"{good}@{IMG}"):
        for service in (True, False):
            r = run(world(), service, image_path=bad)
            label = f"image_path {bad!r}, service={service}"
            fails_with(label, r, "could not read the image (image_path '",
                       "is not <region>-docker.pkg.dev/<project>/<repo>/<name>", NOT_PROVEN)
            check(f"{label}: no token asked for, nothing read", r["calls"], [], r)
    for missing in ("gcp_project", "gcp_region"):
        r = run(world(), **{missing: ""})
        fails_with(f"service without {missing}", r,
                   "could not read the service (gcp_project or gcp_region is empty" + NOT_PROVEN)
        check(f"service without {missing}: no read of any service", service_reads(r), [], r)


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("t") and k[1:3].isdigit()]
    red = 0
    for t in tests:
        before = len(FAILURES)
        try:
            t()
        except Exception as exc:  # one broken or missing piece must not hide the other tests
            FAILURES.append(f"{t.__name__}: {type(exc).__name__}: {exc}"
                            + ("" if isinstance(exc, AssertionError) else "\n" + traceback.format_exc()))
        new = FAILURES[before:]
        red += bool(new)
        print(f"{'RED  ' if new else 'GREEN'} {t.__name__}")
        for f in new[:3]:
            print(f"  - {f}")
        if len(new) > 3:
            print(f"  - ... and {len(new) - 3} more")
    print(f"\n{len(tests)} release-live-check test(s) examined, {red} red.")
    return 1 if red or not tests else 0


if __name__ == "__main__":
    sys.exit(main())
