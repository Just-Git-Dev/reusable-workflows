#!/usr/bin/env python3
"""Step-body tests for bootstrap-pubsub.yml (docs/bootstrap-pubsub.md, "Test cases" 1 to 45).

Each `run:` body is extracted as shipped and run under `bash -eo pipefail` in a scratch dir with a fake
`gcloud` and a fake `curl` on PATH. Both are one small fake of Google Pub/Sub: they keep topics,
subscriptions and access policies in a state file, apply the writes they are given, log every call, and can
be told to fail. So a second run really sees what the first one wrote.

Usage:  .scratch/w2b/venv/bin/python tests/run_bootstrap_pubsub_tests.py
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = "bootstrap-pubsub.yml"
DOC_PAGE = ROOT / "docs" / "bootstrap-pubsub.md"
S_PATH, S_VALIDATE, S_CONVERGE = ("Check the manifest path", "Validate the inputs and the manifest", "Converge Pub/Sub")
PROJECT = "proj-stage"
NUMBER = "424242424242"
SA = f"pubsub-provisioner@{PROJECT}.iam.gserviceaccount.com"
PUB, SUB = "roles/pubsub.publisher", "roles/pubsub.subscriber"
MANIFEST = "deploy/pubsub.yaml"
URLS = {"worker": "https://worker-abc.example.run.app"}
FAILURES = []
RAN = 0
FORBIDDEN_SEEN = []

# What the fake gcloud imitates, one row each: the rule or the text, where it comes from, and whether a real run showed it.
GOOGLE_RULES = [
    ("a subscription create or update that sets a dead-letter topic is refused unless the caller may publish to that topic",
     "Google's pages 'Dead-letter topics' and 'Access control', read 2026-12-19", "seen in a real run (create)"),
    ("the refusal text of a create: 'ERROR: Failed to create subscription [...]: Principal initiating the request does not have "
     "pubsub.topics.publish permission on the requested dead letter topic (or the topic may not exist). This command is authenticated as ...'",
     "the log of a real failed run, names replaced", "seen in a real run"),
    ("the refusal text of an update: '(gcloud.pubsub.subscriptions.update) PERMISSION_DENIED: Principal initiating the request does not have "
     "pubsub.topics.publish permission on the requested dead letter topic ...'",
     "inferred: gcloud's update raises the HTTP error and the service words the message", "assumed, not seen"),
    ("a grant to the caller needs time before a subscription write accepts it (the dead_lag_each knob)",
     "Google says IAM changes usually apply within minutes", "assumed, not measured"),
]

STUB = r'''#!/usr/bin/env python3
import json, os, sys, urllib.parse
D = os.environ["STUB_DIR"]
who = os.path.basename(sys.argv[0])
args = sys.argv[1:]
S = json.load(open(D + "/state.json"))
def save():
    json.dump(S, open(D + "/state.json", "w"))
def log(rec):
    with open(D + "/calls.log", "a") as f:
        f.write(json.dumps(rec) + "\n")
def die(msg, rc=1):
    sys.stderr.write(msg + "\n")
    sys.exit(rc)

def short(r):
    return r.split("/")[-1]

if who == "gcloud":
    log({"tool": "gcloud", "args": args})
    flags, pos = {}, []
    for a in args:
        if a.startswith("--"):
            k, _, v = a[2:].partition("=")
            flags[k] = v
        else:
            pos.append(a)
    key = " ".join(pos)
    for k, v in S.get("fail", {}).items():
        if key.startswith(k):
            die(v.get("stderr", ""), v.get("rc", 1))
    P = flags.get("project", "")
    if key == "auth print-access-token":
        print("tok-SECRET-123")
    elif pos[:2] == ["projects", "describe"]:
        print(S["project_number"])
    elif pos[:2] in (["pubsub", "topics"], ["pubsub", "subscriptions"]):
        kind = pos[1]
        store = S["topics" if kind == "topics" else "subs"]
        verb, name = pos[2], pos[3]
        ok = {"describe": {"project", "format"},
              "create": {"project", "message-retention-duration"} if kind == "topics" else
              {"project", "topic", "push-endpoint", "push-auth-service-account", "push-auth-token-audience",
               "enable-message-ordering", "ack-deadline", "message-retention-duration", "expiration-period",
               "min-retry-delay", "max-retry-delay", "dead-letter-topic", "max-delivery-attempts"},
              "update": {"project", "message-retention-duration", "clear-message-retention-duration"} if kind == "topics" else
              {"project", "push-endpoint", "push-auth-service-account", "push-auth-token-audience", "ack-deadline",
               "message-retention-duration", "expiration-period", "min-retry-delay", "max-retry-delay",
               "clear-retry-policy", "dead-letter-topic", "max-delivery-attempts", "clear-dead-letter-policy"}}
        if verb not in ok:
            save()
            sys.exit(0)
        bad = set(flags) - ok[verb]
        if bad:
            die("ERROR: unrecognized arguments: " + ",".join(sorted(bad)), 2)
        if verb == "describe":
            if name not in store:
                die(f"ERROR: (gcloud.pubsub.{kind}.describe) NOT_FOUND: Resource not found (resource={name}).")
            print(json.dumps(store[name]))
        else:
            if verb == "create" and name in store:
                die("ERROR: ALREADY_EXISTS")
            if verb == "update" and name not in store:
                die("ERROR: NOT_FOUND")
            if kind == "subscriptions" and verb in ("create", "update") and "dead-letter-topic" in flags:
                dl = short(flags["dead-letter-topic"])
                caller = S.get("caller", "")
                held = S["policies"].get("topics/" + dl, {}).get("bindings", [])
                may = "pubsub.topics.publish" in S["perm_project"] or any(
                    b.get("role") == "roles/pubsub.publisher" and "serviceAccount:" + caller in b.get("members", []) for b in held)
                if S.get("deny_text"):
                    die(S["deny_text"])
                if S.get("dl_rule", True):
                    seen = S.setdefault("dead_seen", {})
                    lag = may and seen.get(name, 0) < S.get("dead_lag_each", 0)
                    if lag:
                        seen[name] = seen.get(name, 0) + 1
                        save()
                    if lag or not may:
                        what = "Principal initiating the request does not have pubsub.topics.publish permission on the requested dead letter topic (or the topic may not exist)."
                        if verb == "create":
                            sys.stderr.write(f"ERROR: Failed to create subscription [projects/{P}/subscriptions/{name}]: {what} This command is authenticated as {caller} using the credentials in credentials.json, specified by the [auth/credential_file_override] property.\n")
                            die(f"ERROR: (gcloud.pubsub.subscriptions.create) Failed to create the following: [{name}].")
                        die("ERROR: (gcloud.pubsub.subscriptions.update) PERMISSION_DENIED: " + what)
            if (kind + " " + verb) in S.get("swallow", []):
                sys.exit(0)
            if verb == "create":
                store[name] = {"name": f"projects/{P}/{kind}/{name}"}
                if kind == "subscriptions":
                    store[name].update({"pushConfig": {}, "ackDeadlineSeconds": 10,
                                        "messageRetentionDuration": "604800s", "expirationPolicy": {"ttl": "2678400s"}})
            o = store[name]
            if "message-retention-duration" in flags:
                o["messageRetentionDuration"] = flags["message-retention-duration"]
            if "clear-message-retention-duration" in flags:
                o.pop("messageRetentionDuration", None)
            if "topic" in flags:
                o["topic"] = f"projects/{P}/topics/{flags['topic']}"
            if "enable-message-ordering" in flags:
                o["enableMessageOrdering"] = True
            if "ack-deadline" in flags:
                o["ackDeadlineSeconds"] = int(flags["ack-deadline"])
            if flags.get("expiration-period") == "never":
                o["expirationPolicy"] = {}
            if "push-endpoint" in flags or "push-auth-service-account" in flags or "push-auth-token-audience" in flags:
                pc = {"pushEndpoint": flags["push-endpoint"]}
                if "push-auth-service-account" in flags:
                    pc["oidcToken"] = {"serviceAccountEmail": flags["push-auth-service-account"]}
                    if "push-auth-token-audience" in flags:
                        pc["oidcToken"]["audience"] = flags["push-auth-token-audience"]
                o["pushConfig"] = pc
            if "min-retry-delay" in flags or "max-retry-delay" in flags:
                o["retryPolicy"] = {"minimumBackoff": flags["min-retry-delay"], "maximumBackoff": flags["max-retry-delay"]}
            if "clear-retry-policy" in flags:
                o.pop("retryPolicy", None)
            if "dead-letter-topic" in flags:
                o["deadLetterPolicy"] = {"deadLetterTopic": flags["dead-letter-topic"],
                                         "maxDeliveryAttempts": int(flags["max-delivery-attempts"])}
            if "clear-dead-letter-policy" in flags:
                o.pop("deadLetterPolicy", None)
            save()
    else:
        pass
    sys.exit(0)

# curl
method, out, data, url, wfmt = "GET", None, None, None, None
i = 0
while i < len(args):
    a = args[i]
    if a == "-X":
        method = args[i + 1]; i += 2
    elif a == "-o":
        out = args[i + 1]; i += 2
    elif a == "-w":
        wfmt = args[i + 1]; i += 2
    elif a in ("-m", "--max-time"):
        i += 2
    elif a == "-H":
        h = args[i + 1]
        if h.startswith("@"):
            assert "tok-SECRET-123" in open(h[1:]).read(), "token header missing"
        i += 2
    elif a == "--data-binary":
        v = args[i + 1]
        data = open(v[1:]).read() if v.startswith("@") else v
        i += 2
    elif a.startswith("-"):
        i += 1
    else:
        url = a; i += 1
log({"tool": "curl", "method": method, "url": url, "body": data, "argv": args})
def reply(code, body):
    if out:
        open(out, "w").write(json.dumps(body))
    sys.stdout.write(str(code))
    sys.exit(0)
for k, code in S.get("http", {}).items():
    if k in url:
        reply(code, {"error": {"code": code, "message": "injected failure", "status": "X"}})
base = url.split("?")[0]
if base.endswith(":testIamPermissions"):
    req = json.loads(data)["permissions"]
    if "/projects/-/serviceAccounts/" in base:
        email = base.split("/serviceAccounts/")[1].split(":")[0]
        have = S["perm_actas"].get(email, ["iam.serviceAccounts.actAs"])
    else:
        have = S["perm_project"]
    reply(200, {"permissions": [p for p in req if p in have]})
if ":getIamPolicy" in base or ":setIamPolicy" in base:
    res = base.split("/v1/projects/")[1].split(":")[0]            # P/topics/NAME
    _, kind, name = res.split("/")
    name = urllib.parse.unquote(name)                             # the server decodes the address once
    store = S["topics" if kind == "topics" else "subs"]
    if name not in store:
        reply(404, {"error": {"code": 404, "message": "Resource not found", "status": "NOT_FOUND"}})
    pk = f"{kind}/{name}"
    cur = S["policies"].get(pk, {"etag": "ACAB"})
    if ":getIamPolicy" in base:
        pol = json.loads(json.dumps(cur))
        if "requestedPolicyVersion=3" not in url:
            for b in pol.get("bindings", []):
                b.pop("condition", None)
        else:
            pol["version"] = 3
        for g in S.get("glitch", []):
            if g["match"] not in url:
                continue
            seen = S.setdefault("gl_seen", {})
            n = seen.get(g["match"] + g["mode"], 0)
            seen[g["match"] + g["mode"]] = n + 1
            save()
            if n < g.get("skip", 0):
                continue
            if g["mode"] == "cut":                  # the headers arrived, the body did not: curl exits 18
                sys.stdout.write("200")
                sys.exit(18)
            if g["mode"] == "empty":                # 200 and an empty body
                open(out, "w").write("")
                sys.stdout.write("200")
                sys.exit(0)
            if g["mode"] == "noetag":
                pol.pop("etag", None)
            if g["mode"] == "setbind":              # the answer has `bindings` of a shape Google never sends
                pol["bindings"] = g["value"]
            if g["mode"] == "cond":
                pol.setdefault("bindings", []).append({"role": "roles/pubsub.publisher", "members": ["user:late@example.com"],
                                                       "condition": {"title": "t", "expression": "true"}})
        reply(200, pol)
    new = json.loads(data)["policy"]
    if "etag" in new and new["etag"] != cur["etag"]:     # no etag = overwrite, as the real service does
        reply(409, {"error": {"code": 409, "message": "concurrent policy changes", "status": "ABORTED"}})
    old = {m for b in cur.get("bindings", []) for m in b.get("members", [])}
    for b in new.get("bindings", []):
        for m in b.get("members", []):
            if m in old or not m.startswith("serviceAccount:"):
                continue
            em = m.split(":", 1)[1]
            if S.get("unknown", {}).get(em, 0) > 0:
                S["unknown"][em] -= 1
                rv = S.get("rival")                  # another writer changes the policy right after this refusal
                if rv and not rv.get("done"):
                    rv["done"] = True
                    cp = S["policies"].setdefault(pk, {"etag": "ACAB"})
                    cp.setdefault("bindings", []).append({"role": rv["role"], "members": [rv["member"]]})
                    cp["etag"] = "RIVAL"
                save()
                reply(400, {"error": {"code": 400, "message": f"Service account {em} does not exist.",
                                      "status": "INVALID_ARGUMENT"}})
    if S.get("set_error"):
        reply(S["set_error"]["code"], {"error": {"message": S["set_error"]["message"]}})
    if not S.get("swallow_policy"):
        S["counter"] = S.get("counter", 0) + 1
        new["etag"] = f"E{S['counter']}"
        if S.get("cond_after"):
            new.setdefault("bindings", []).append({"role": "roles/pubsub.publisher", "members": ["user:late@example.com"],
                                                   "condition": {"title": "t", "expression": "true"}})
        S["policies"][pk] = new
    save()
    reply(200, new)
reply(404, {"error": {"message": "no such route"}})
'''


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {str(detail)[:600]}")


DOC = yaml.safe_load((ROOT / ".github" / "workflows" / WORKFLOW).read_text())
ON = DOC.get(True) or DOC.get("on")
JOB = next(iter(DOC["jobs"].values()))
STEPS = JOB["steps"]


def step(name):
    return next((s for s in STEPS if s.get("name") == name), None)


def body(name):
    s = step(name)
    if s is None or "run" not in s:
        raise SystemExit(f"step '{name}' not found in {WORKFLOW}")
    return s["run"]


def sa(name, project=PROJECT):
    return f"{name}@{project}.iam.gserviceaccount.com"


def agent(number=NUMBER):
    return f"service-{number}@gcp-sa-pubsub.iam.gserviceaccount.com"


FULL = {
    "version": 1,
    "topics": [
        {"name": "orders.poke", "publishers": ["api-run"], "message_retention": "1h"},
        {"name": "orders.poke.dead", "message_retention": "7d"},
        {"name": "order.created", "publishers": ["worker-run"]},
        {"name": "order.cancelled", "publishers": ["worker-run"]},
    ],
    "subscriptions": [
        {"name": "worker-orders-poke", "topic": "orders.poke",
         "push": {"service": "worker", "path": "/pubsub/poke", "signer": "pubsub-push", "audience": "service_url"},
         "ordering": True, "ack_deadline_seconds": 60, "message_retention": "1h",
         "retry": {"min_backoff": "10s", "max_backoff": "600s"},
         "dead_letter": {"topic": "orders.poke.dead", "max_delivery_attempts": 5}},
        {"name": "orders-poke-dead-review", "topic": "orders.poke.dead",
         "pull": {"subscribers": ["worker-run"]}, "message_retention": "7d"},
    ],
}


def mf(**over):
    m = json.loads(json.dumps(FULL))
    m.update(over)
    return m


def dump(m):
    return m if isinstance(m, str) else yaml.safe_dump(m, sort_keys=False)


def secs(s):
    return int(s[:-1]) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[s[-1]]


class World:
    """One fake project: its state file, and a scratch checkout. run() can be called again on the same one."""

    def __init__(self, project=PROJECT, number=NUMBER, urls=None):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        for d in ("bin", "stub", "work", "rt"):
            (t / d).mkdir()
        for tool in ("gcloud", "curl"):
            (t / "bin" / tool).write_text(STUB)
            (t / "bin" / tool).chmod(0o755)
        self.t, self.project, self.urls = t, project, urls if urls is not None else URLS
        self.state = {"project_number": number, "topics": {}, "subs": {}, "policies": {}, "perm_project": PERMS,
                      "perm_actas": {}, "unknown": {}, "fail": {}, "http": {}, "caller": SA, "dl_rule": True}
        self.save()

    def save(self):
        (self.t / "stub" / "state.json").write_text(json.dumps(self.state))

    def load(self):
        self.state = json.loads((self.t / "stub" / "state.json").read_text())
        return self.state

    def env(self, extra=None):
        e = dict(os.environ)
        e.update({"PATH": f"{self.t / 'bin'}:{Path(sys.executable).parent}:{e['PATH']}", "STUB_DIR": str(self.t / "stub"),
                  "RUNNER_TEMP": str(self.t / "rt"), "GITHUB_OUTPUT": str(self.t / "out.txt"),
                  "GITHUB_STEP_SUMMARY": str(self.t / "summary.md"), "MANIFEST_PATH": MANIFEST,
                  "GCP_PROJECT": self.project, "SERVICE_URLS": json.dumps(self.urls), "SERVICE_ACCOUNT": SA,
                  "DRY_RUN": "false", "PUBSUB_RETRY_SLEEP_SECONDS": "0", "CHECKOUT_REF": ""})
        e.update(extra or {})
        return {k: v for k, v in e.items() if v is not None}       # a value of None removes the variable

    def run(self, manifest=None, dry=False, env=None, steps=(S_PATH, S_VALIDATE, S_CONVERGE), keep_manifest=False, mutate=None, timeout=None):
        """Run the steps in order, stop at the first failure. Returns rc, out, calls, outputs, summary.
        mutate: a function from the converge python to a changed one (the in-suite mutants); timeout: seconds per step."""
        work = self.t / "work"
        rel = (env or {}).get("MANIFEST_PATH", MANIFEST)
        mp = Path(work / (rel if rel and not rel.startswith("/") and ".." not in rel else MANIFEST))
        if manifest is not None and not keep_manifest:
            mp.parent.mkdir(parents=True, exist_ok=True)
            mp.write_text(dump(manifest))
        for f in ("calls.log", "../out.txt", "../summary.md"):
            p = self.t / "stub" / f
            if p.exists():
                p.unlink()
        e = self.env(dict(env or {}, DRY_RUN="true" if dry else "false"))
        out, rc = "", 0
        for n in steps:
            b = body(n)
            if mutate and n == S_CONVERGE:
                b = mutated(b, mutate)
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", b],
                               capture_output=True, text=True, env=e, cwd=work, timeout=timeout)
            out += p.stdout + p.stderr
            rc = p.returncode
            if rc != 0:
                break
        log = self.t / "stub" / "calls.log"
        calls = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
        o = self.t / "out.txt"
        outputs = dict(l.split("=", 1) for l in o.read_text().splitlines() if "=" in l) if o.exists() else {}
        s = self.t / "summary.md"
        for c in calls:
            if forbidden(c):
                FORBIDDEN_SEEN.append(c)
        self.load()
        return {"rc": rc, "out": out, "calls": calls, "outputs": outputs,
                "summary": s.read_text() if s.exists() else ""}


PERMS = ["pubsub.topics.create", "pubsub.topics.get", "pubsub.topics.update", "pubsub.topics.attachSubscription",
         "pubsub.topics.getIamPolicy", "pubsub.topics.setIamPolicy", "pubsub.subscriptions.create",
         "pubsub.subscriptions.get", "pubsub.subscriptions.update", "pubsub.subscriptions.getIamPolicy",
         "pubsub.subscriptions.setIamPolicy", "resourcemanager.projects.get"]


def forbidden(c):
    """Anything the workflow must never do (case 9)."""
    if c["tool"] == "gcloud":
        a = c["args"]
        if a[:1] == ["auth"]:
            return False
        if a[:2] == ["projects", "describe"]:
            return False
        if a[:2] == ["pubsub", "topics"] or a[:2] == ["pubsub", "subscriptions"]:
            return a[2] not in ("describe", "create", "update")
        return True
    u = c["url"]
    if u.endswith(":testIamPermissions") or ":getIamPolicy" in u:
        return False
    if ":setIamPolicy" in u:
        return not re.match(r"https://pubsub\.googleapis\.com/v1/projects/[^/]+/(topics|subscriptions)/[^/:]+:setIamPolicy$", u)
    return True


def is_write(c):
    if c["tool"] == "gcloud":
        return c["args"][:2] in (["pubsub", "topics"], ["pubsub", "subscriptions"]) and c["args"][2] in ("create", "update")
    return ":setIamPolicy" in c["url"]


def writes(r):
    return [c for c in r["calls"] if is_write(c)]


def wdesc(c):
    if c["tool"] == "gcloud":
        a = c["args"]
        return f"{a[1]} {a[2]} {a[3]}"
    return "policy " + c["url"].split("/projects/")[1].split(":")[0].split("/", 1)[1]


def policy_members(w, key, role):
    p = w.state["policies"].get(key, {})
    return sorted(m for b in p.get("bindings", []) if b["role"] == role for m in b["members"])


def mk_topic(w, name, retention=None, **extra):
    t = {"name": f"projects/{w.project}/topics/{name}"}
    if retention:
        t["messageRetentionDuration"] = f"{secs(retention)}s"
    t.update(extra)
    w.state["topics"][name] = t


def mk_sub(w, name, topic, push=None, ordering=False, ack=10, retention="7d", retry=None, dead=None, **extra):
    s = {"name": f"projects/{w.project}/subscriptions/{name}", "topic": f"projects/{w.project}/topics/{topic}",
         "ackDeadlineSeconds": ack, "messageRetentionDuration": f"{secs(retention)}s", "expirationPolicy": {},
         "pushConfig": {}}
    if ordering:
        s["enableMessageOrdering"] = True
    if push:
        s["pushConfig"] = push
    if retry:
        s["retryPolicy"] = {"minimumBackoff": retry[0], "maximumBackoff": retry[1]}
    if dead:
        s["deadLetterPolicy"] = {"deadLetterTopic": f"projects/{w.project}/topics/{dead[0]}", "maxDeliveryAttempts": dead[1]}
    s.update(extra)
    w.state["subs"][name] = s


def mk_policy(w, key, role, members, extra_bindings=None):
    b = [{"role": role, "members": members}] + (extra_bindings or [])
    w.state["policies"][key] = {"bindings": b, "etag": "X0"}


def converged(project=PROJECT, number=NUMBER, urls=None, manifest=None):
    """A world a first real run on an empty project has left behind."""
    w = World(project, number, urls)
    w.state["dl_rule"] = False        # the seed is not a test of Google's dead-letter rule; the run after it is
    w.save()
    r = w.run(manifest or FULL)
    assert r["rc"] == 0, r["out"]
    w.state["dl_rule"] = True
    w.save()
    return w


def lines(r):
    return r["out"].splitlines()


def has_line(r, text):
    return any(l == text for l in lines(r))


def err_for(r, msg):
    return any(l.startswith(f"::error::{MANIFEST}: ") and msg in l for l in lines(r))


# ----------------------------------------------------------------------------------------------- wiring
def wiring():
    inputs = ON["workflow_call"]["inputs"]
    want = {"gcp_project": (True, None), "wif_provider": (True, None), "service_account": (True, None),
            "manifest_path": (False, "deploy/pubsub.yaml"), "checkout_ref": (False, ""),
            "service_urls": (False, "{}"), "environment": (False, ""), "dry_run": (False, True)}
    for k, (req, dflt) in want.items():
        i = inputs.get(k, {})
        check(f"input {k}: required={req}, default {dflt!r}", bool(i) and bool(i.get("required")) == req and i.get("default") == dflt, i)
    check("dry_run is a boolean, the rest are strings", inputs["dry_run"]["type"] == "boolean"
          and all(inputs[k]["type"] == "string" for k in want if k != "dry_run"))
    check("no secrets", not ON["workflow_call"].get("secrets"))
    outs = ON["workflow_call"].get("outputs", {})
    check("outputs changed and pending", set(outs) == {"changed", "pending"}, outs)
    check("job limit is 65 minutes (39 holds the sum)", JOB.get("timeout-minutes") == 65, JOB.get("timeout-minutes"))
    c = DOC.get("concurrency", {})
    check("concurrency group per project, no cancel", c.get("group") == "bootstrap-pubsub-${{ inputs.gcp_project }}"
          and c.get("cancel-in-progress") is False, c)
    check("job environment: the exact form of the page",
          JOB.get("environment") == "${{ inputs.environment != '' && inputs.environment || null }}", JOB.get("environment"))
    check("job permissions: contents read, id-token write", JOB.get("permissions") == {"contents": "read", "id-token": "write"}, JOB.get("permissions"))
    check("workflow permissions: contents read", DOC.get("permissions") == {"contents": "read"}, DOC.get("permissions"))
    for s in STEPS:
        r = s.get("run")
        if r is not None:
            check(f"no expression inside the run block of '{s.get('name')}'", "${{" not in r, r[:200])
    check("every run step declares shell: bash (job default or step)",
          JOB.get("defaults", {}).get("run", {}).get("shell") == "bash" or all(s.get("shell") == "bash" for s in STEPS if "run" in s))
    names = [s.get("name") or s.get("uses", "") for s in STEPS]
    iv, ia = names.index(S_VALIDATE), next(i for i, s in enumerate(STEPS) if "google-github-actions/auth@" in s.get("uses", ""))
    check("manifest is validated before the login", iv < ia, names)
    check("the path check comes before the checkout",
          names.index(S_PATH) < next(i for i, s in enumerate(STEPS) if "actions/checkout@" in s.get("uses", "")), names)
    for s in STEPS:
        u = s.get("uses")
        if u:
            check(f"action pinned to a full SHA: {u[:48]}", re.search(r"@[0-9a-f]{40}( |$)", u) is not None, u)
    co = next(s for s in STEPS if "actions/checkout@" in s.get("uses", ""))
    check("checkout: only the manifest, the chosen ref, no persisted credentials",
          co["with"].get("sparse-checkout") == "${{ inputs.manifest_path }}"
          and co["with"].get("ref") == "${{ inputs.checkout_ref }}"
          and co["with"].get("persist-credentials") is False, co["with"])
    check("converge step has id 'converge' (outputs)", step(S_CONVERGE).get("id") == "converge")
    check("job outputs read the converge step", JOB["outputs"] == {"changed": "${{ steps.converge.outputs.changed }}",
                                                                  "pending": "${{ steps.converge.outputs.pending }}"}, JOB.get("outputs"))
    env = step(S_CONVERGE).get("env", {})
    check("converge gets project, account and dry_run through env", {"GCP_PROJECT", "SERVICE_ACCOUNT", "DRY_RUN"} <= set(env), env)
    env = step(S_VALIDATE).get("env", {})
    check("validate gets path, project, urls and dry_run through env", {"MANIFEST_PATH", "GCP_PROJECT", "SERVICE_URLS", "DRY_RUN"} <= set(env), env)


# ------------------------------------------------------------------------------------- cases 1 to 4, 16
def empty_cases():
    w = World()
    r = w.run(FULL)
    check("1: empty project, rc 0", r["rc"] == 0, r["out"])
    order = [wdesc(c) for c in writes(r)]
    want = ["topics create orders.poke", "topics create orders.poke.dead", "topics create order.created",
            "topics create order.cancelled",
            "policy topics/orders.poke", "policy topics/orders.poke.dead", "policy topics/orders.poke.dead", "policy topics/order.created",
            "policy topics/order.cancelled",
            "subscriptions create worker-orders-poke", "subscriptions create orders-poke-dead-review",
            "policy subscriptions/worker-orders-poke", "policy subscriptions/orders-poke-dead-review"]
    check("1: writes in the order of step 7", order == want, order)
    check("1: topics and subscriptions exist", set(w.state["topics"]) == {t["name"] for t in FULL["topics"]}
          and set(w.state["subs"]) == {"worker-orders-poke", "orders-poke-dead-review"}, w.state["subs"].keys())
    check("1: publisher grants hold the derived accounts and Google's agent",
          policy_members(w, "topics/orders.poke", PUB) == [f"serviceAccount:{sa('api-run')}"]
          and policy_members(w, "topics/orders.poke.dead", PUB) == sorted([f"serviceAccount:{SA}", f"serviceAccount:{agent()}"])
          and policy_members(w, "subscriptions/worker-orders-poke", SUB) == [f"serviceAccount:{agent()}"]
          and policy_members(w, "subscriptions/orders-poke-dead-review", SUB) == [f"serviceAccount:{sa('worker-run')}"],
          w.state["policies"])
    s = w.state["subs"]["worker-orders-poke"]
    check("1: the push subscription is signed, with the service URL as audience, never expires, ordered",
          s["pushConfig"] == {"pushEndpoint": "https://worker-abc.example.run.app/pubsub/poke",
                              "oidcToken": {"serviceAccountEmail": sa("pubsub-push"), "audience": "https://worker-abc.example.run.app"}}
          and s["expirationPolicy"] == {} and s["enableMessageOrdering"] is True and s["ackDeadlineSeconds"] == 60
          and s["retryPolicy"] == {"minimumBackoff": "10s", "maximumBackoff": "600s"}
          and s["deadLetterPolicy"]["maxDeliveryAttempts"] == 5, s)
    check("1: changed=true, pending=0", r["outputs"].get("changed") == "true" and r["outputs"].get("pending") == "0", r["outputs"])
    check("1: the read-back line", has_line(r, "read back: 4 topics, 2 subscriptions, 7 grants match the manifest"), r["out"][-500:])
    check("1: created/granted lines and the summary", "created topic orders.poke" in r["out"]
          and f"granted {PUB} on topic orders.poke to api-run" in r["out"] and "created topic orders.poke" in r["summary"], r["out"])
    check("the token is never printed", "tok-SECRET" not in r["out"] + r["summary"])
    first = [c for c in r["calls"] if not (c["tool"] == "gcloud" and c["args"][:1] == ["auth"])][0]
    check("3 (page step 3): the first call after the token is a permission check",
          first["tool"] == "curl" and first["url"].endswith(":testIamPermissions"), first)
    pm = [i for i, c in enumerate(r["calls"]) if c["tool"] == "gcloud" and c["args"][:2] == ["projects", "describe"]]
    check("the project number is read (a dead letter exists), once for the plan and once for the read-back", len(pm) == 2, pm)

    # 3: second run, nothing to write
    r2 = w.run(FULL)
    check("3: second run, rc 0, no write call", r2["rc"] == 0 and not writes(r2), (r2["rc"], [wdesc(c) for c in writes(r2)], r2["out"][-400:]))
    check("3: changed=false", r2["outputs"].get("changed") == "false", r2["outputs"])
    check("3: nothing to do is said", "0 to create, 0 to update, 0 to grant, 0 not in the manifest" in r2["out"], r2["out"][-400:])

    # 4: dry run from empty
    w4 = World()
    r4 = w4.run(FULL, dry=True)
    wl = [l for l in lines(r4) if l.startswith("would ") and not l.startswith("would update") or l.startswith("would update")]
    check("4: dry run, rc 0, no write call", r4["rc"] == 0 and not writes(r4), (r4["rc"], r4["out"][-400:]))
    check("4: pending equals the number of would lines and counts all 13", r4["outputs"].get("pending") == str(len(wl)) == "13", (r4["outputs"], len(wl)))
    check("4: changed is false on a dry run", r4["outputs"].get("changed") == "false", r4["outputs"])
    check("4: header says dry run", "plan for proj-stage from deploy/pubsub.yaml (dry run)" in r4["out"], r4["out"][:300])
    check("4: nothing was created", not w4.state["topics"] and not w4.state["subs"])

    # 2: some topics exist
    w2 = World()
    mk_topic(w2, "orders.poke", "1h")
    mk_topic(w2, "order.created")
    mk_policy(w2, "topics/order.created", PUB, [f"serviceAccount:{sa('worker-run')}"])
    w2.save()
    r2 = w2.run(FULL)
    created = [wdesc(c) for c in writes(r2) if c["tool"] == "gcloud" and c["args"][2] == "create" and c["args"][1] == "topics"]
    check("2: only the missing topics are created", r2["rc"] == 0 and created == ["topics create orders.poke.dead", "topics create order.cancelled"], created)
    check("2: the existing topic's grant is not rewritten", "policy topics/order.created" not in [wdesc(c) for c in writes(r2)])

    # 16: another project, another URL: only accounts, agent, endpoints change
    w16 = World("proj-prod2", "999999999999", {"worker": "https://worker-xyz.example.run.app"})
    sa16 = sa("pubsub-provisioner", "proj-prod2")        # a login of its own project, so the run's own grant normalises too
    w16.state["caller"] = sa16
    w16.save()
    r16 = w16.run(FULL, env={"SERVICE_ACCOUNT": sa16})

    def norm(r, proj, num, host):
        t = json.dumps([{k: v for k, v in c.items() if k != "argv"} for c in r["calls"] if is_write(c)])   # argv holds temp paths
        return t.replace(proj, "PROJ").replace(f"service-{num}", "service-NUM").replace(host, "HOST")
    a, b = norm(r, PROJECT, NUMBER, "worker-abc"), norm(r16, "proj-prod2", "999999999999", "worker-xyz")
    a = re.sub(r"E\d+", "E", a)
    b = re.sub(r"E\d+", "E", b)
    check("16: the same manifest on another project writes the same, modulo project, agent and URL", r16["rc"] == 0 and a == b,
          (r16["rc"], r16["out"][-300:]))


def doc_example():
    """The dry-run output of the page, line for line."""
    proj = "my-project-staging"
    w = World(proj, NUMBER, {"worker": "https://worker-abc.example.run.app"})
    mk_topic(w, "orders.poke.dead", "7d")
    mk_topic(w, "order.created")
    mk_topic(w, "order.cancelled")
    mk_policy(w, "topics/order.created", PUB, [f"serviceAccount:{sa('worker-run', proj)}"])
    mk_policy(w, "topics/order.cancelled", PUB, [f"serviceAccount:{sa('worker-run', proj)}"])
    mk_sub(w, "orders-poke-dead-review", "orders.poke.dead", retention="1d")
    mk_policy(w, "subscriptions/orders-poke-dead-review", SUB, [f"serviceAccount:{sa('worker-run', proj)}"])
    w.save()
    r = w.run(FULL, dry=True)
    text = DOC_PAGE.read_text()
    block = re.search(r"## Dry-run output.*?```text\n(.*?)```", text, re.S).group(1).splitlines()
    got = lines(r)
    check("doc example: rc 0 and no write", r["rc"] == 0 and not writes(r), r["out"][-500:])
    for l in block:
        check(f"doc example line: {l[:70]}", l in got, "\n".join(got[:30]))
    pos = [got.index(l) for l in block if l in got]
    check("doc example: the lines come in the page's order", pos == sorted(pos), pos)
    check("doc example: summary holds the same lines", all(l in r["summary"] for l in block), r["summary"][:300])
    check("doc example: pending is 7", r["outputs"].get("pending") == "7", r["outputs"])


# ---------------------------------------------------------------------------------------- case 5, 6, 23
def validation_cases():
    def case(name, manifest=None, msg=None, env=None, keep=False, raw=None, urls=None):
        w = World(urls=urls) if urls is not None else World()
        if raw is not None:
            p = w.t / "work" / MANIFEST
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(raw)
            keep = True
        r = w.run(manifest, env=env, keep_manifest=keep, dry=True)
        ok = r["rc"] == 1 and not r["calls"] and msg in r["out"] and "::error::" in r["out"]
        check(f"5: {name}", ok, (r["rc"], len(r["calls"]), r["out"][:400]))
        return r

    def with_topic(**kw):
        m = mf()
        m["topics"][0].update(kw)
        return m

    def with_sub(i=0, **kw):
        m = mf()
        m["subscriptions"][i].update(kw)
        return m

    def with_push(**kw):
        m = mf()
        m["subscriptions"][0]["push"].update(kw)
        return m

    def e(name, manifest, msg, **k):
        r = case(name, manifest, msg, **k)
        return r

    pre = f"::error::{MANIFEST}: "
    r = case("file not found", None, "not found in the checkout")
    check("5: the line starts with ::error:: and the manifest path", any(l.startswith(pre) for l in lines(r)), r["out"])
    case("not a mapping", None, "is not a YAML mapping", raw="- a\n- b\n")
    case("scalar document", None, "is not a YAML mapping", raw="just text\n")
    case("version 2", mf(version=2), "version must be 1")
    case("version as a string", mf(version="1"), "version must be 1")
    case("version missing", {k: v for k, v in FULL.items() if k != "version"}, "version is required")
    case("topics missing", {"version": 1}, "topics is required")
    case("topics empty", mf(topics=[]), "topics")
    case("topics not a list", mf(topics={"name": "x"}), "topics must be a list")
    case("unknown top-level key", mf(extra=1), "unknown key 'extra'")
    case("6: a role: key on a topic", with_topic(role="roles/owner"), "unknown key 'role'")
    case("6: a members: key on a topic", with_topic(members=["user:a@b.c"]), "unknown key 'members'")
    case("6: a members: key on a subscription", with_sub(members=["x"]), "unknown key 'members'")
    case("unknown key in push", with_push(role="x"), "unknown key 'role'")
    m = mf(); m["subscriptions"][1]["pull"]["role"] = "x"
    case("unknown key in pull", m, "unknown key 'role'")
    m = mf(); m["subscriptions"][0]["retry"]["x"] = 1
    case("unknown key in retry", m, "unknown key 'x'")
    m = mf(); m["subscriptions"][0]["dead_letter"]["x"] = 1
    case("unknown key in dead_letter", m, "unknown key 'x'")
    m = mf(); del m["topics"][0]["name"]
    case("topic name required", m, "name is required")
    m = mf(); del m["subscriptions"][0]["topic"]
    case("subscription topic required", m, "topic is required")
    m = mf(); del m["subscriptions"][0]["push"]["service"]
    case("push.service required", m, "service is required")
    case("publishers not a list", with_topic(publishers="api-run"), "publishers must be a list")
    case("ordering not a boolean", with_sub(ordering="yes"), "ordering must be a boolean")
    case("duplicate YAML key", None, "duplicate key 'name'",
         raw="version: 1\ntopics:\n  - name: orders.poke\n    name: orders.other\n")
    case("duplicate YAML key at top", None, "duplicate key 'version'", raw="version: 1\nversion: 1\ntopics:\n  - name: abc\n")
    for bad in ("ab", "goog-topic", "1abc", "a b c"):
        case(f"bad topic id {bad!r}", with_topic(name=bad), f"'{bad}' is not a valid id")
    case("bad subscription id", with_sub(name="x"), "'x' is not a valid id")
    m = mf(); m["topics"][1]["name"] = "orders.poke"
    case("duplicate topic name", m, "duplicate name")
    m = mf(); m["subscriptions"][1]["name"] = "worker-orders-poke"
    case("duplicate subscription name", m, "duplicate name")
    case("account with a project", with_topic(publishers=["api-run@proj.iam.gserviceaccount.com"]),
         "is not an account name: write the part before the @, with no project")
    case("account too short", with_topic(publishers=["abc"]), "'abc' is not an account name")
    case("duplicate account", with_topic(publishers=["api-run", "api-run"]), "duplicate account 'api-run'")
    case("bad signer", with_push(signer="Push"), "'Push' is not an account name")
    m = mf(); m["subscriptions"][1]["pull"]["subscribers"] = ["worker-run", "worker-run"]
    case("duplicate subscriber", m, "duplicate account 'worker-run'")
    m = mf(); m["subscriptions"][1]["push"] = {"service": "worker", "path": "/x", "signer": "pubsub-push"}
    case("push and pull together", m, "needs exactly one of push or pull")
    m = mf(); del m["subscriptions"][1]["pull"]
    case("neither push nor pull", m, "needs exactly one of push or pull")
    case("undeclared topic", with_sub(1, topic="nope"), "topic 'nope' is not declared in topics")
    m = mf(); m["subscriptions"][0]["dead_letter"]["topic"] = "nope"
    case("undeclared dead-letter topic", m, "topic 'nope' is not declared in topics")
    m = mf(); m["subscriptions"][0]["dead_letter"]["topic"] = "orders.poke"
    case("dead-letter to its own topic", m, "a subscription cannot dead-letter to its own topic")
    case("ack below range", with_sub(ack_deadline_seconds=5), "ack_deadline_seconds must be between 10 and 600")
    case("ack above range", with_sub(ack_deadline_seconds=601), "ack_deadline_seconds must be between 10 and 600")
    case("23: ack_deadline_seconds: true", with_sub(ack_deadline_seconds=True), "ack_deadline_seconds must be a whole number")
    case("ack as a float", with_sub(ack_deadline_seconds=10.5), "ack_deadline_seconds must be a whole number")
    case("retention below range", with_topic(message_retention="5m"), "message_retention must be between 10m and 31d")
    case("retention above range", with_topic(message_retention="32d"), "message_retention must be between 10m and 31d")
    case("retention without a unit", with_topic(message_retention=3600), "message_retention must be a whole number")
    case("retention with a bad unit", with_topic(message_retention="1w"), "message_retention must be a whole number")
    case("subscription retention range", with_sub(message_retention="9m"), "message_retention must be between 10m and 31d")
    m = mf(); m["subscriptions"][0]["retry"]["max_backoff"] = "601s"
    case("backoff above range", m, "max_backoff must be between 0s and 600s")
    m = mf(); m["subscriptions"][0]["retry"] = {"min_backoff": "100s", "max_backoff": "50s"}
    case("min backoff above max", m, "min_backoff must not be greater than max_backoff")
    m = mf(); m["subscriptions"][0]["dead_letter"]["max_delivery_attempts"] = 4
    case("attempts below range", m, "max_delivery_attempts must be between 5 and 100")
    m = mf(); m["subscriptions"][0]["dead_letter"]["max_delivery_attempts"] = True
    case("attempts true", m, "max_delivery_attempts must be a whole number")
    case("path without a slash", with_push(path="worker"), "'worker' is not a path")
    case("path with a space", with_push(path="/a b"), "'/a b' is not a path")
    case("audience other value", with_push(audience="x"), "audience must be service_url or endpoint")
    case("service without a URL", with_push(service="ghost"), "service 'ghost' has no URL in the service_urls input")
    # inputs
    ok = {"service_urls must be a JSON object of service name to URL"}
    for n, v in (("a list", "[]"), ("not JSON", "not json"), ("repeated key", '{"worker": "https://a.example.com", "worker": "https://b.example.com"}')):
        r = case(f"23: service_urls {n}", mf(), "::error::service_urls must be a JSON object of service name to URL", env={"SERVICE_URLS": v})
    r = case("23: service_urls bad key", mf(), "::error::service_urls: 'Bad_Key' is not a service name",
             env={"SERVICE_URLS": json.dumps({"worker": URLS["worker"], "Bad_Key": URLS["worker"]})})
    for v in ("http://w.example.com", "https://w.example.com/", "https://w.example.com/x", "https://w.example.com?a=b", "https://", "worker"):
        case(f"23: service_urls value {v!r}", mf(), f"::error::service_urls.worker: '{v}' must be https:// and a host, nothing after it",
             env={"SERVICE_URLS": json.dumps({"worker": v})})
    for v in ("", "/abs/pubsub.yaml", "a/../b.yaml", ".."):
        r = case(f"23: manifest_path {v!r}", mf(), f"::error::manifest_path '{v}' must be a relative path without ..", env={"MANIFEST_PATH": v})
    for v in ("Bad", "x", "has_underscore", "-bad-project"):
        case(f"23: gcp_project {v!r}", mf(), f"::error::gcp_project '{v}' is not a project id", env={"GCP_PROJECT": v})
    # all problems at once
    m = mf(version=3)
    m["topics"][2]["name"] = "ab"
    m["subscriptions"][0]["ack_deadline_seconds"] = 1
    w = World()
    r = w.run(m, dry=True)
    n = [l for l in lines(r) if l.startswith("::error::")]
    check("5: three mistakes print three lines", r["rc"] == 1 and len(n) == 3 and not r["calls"], (len(n), r["out"]))
    check("5: a line names the item", any("subscriptions[0] (worker-orders-poke)" in l for l in n) and any("topics[2] (ab)" in l for l in n), n)
    # a manifest in another place
    w = World()
    r = w.run(FULL, dry=True, env={"MANIFEST_PATH": "ops/other.yaml"})
    check("a manifest_path other than the default is read", r["rc"] == 0 and "from ops/other.yaml" in r["out"], r["out"][:300])
    # warnings and notices
    m = mf(); m["subscriptions"] = [m["subscriptions"][0]]
    r = World().run(m, dry=True)
    check("warning: a dead-letter topic nobody reads", r["rc"] == 0 and "::warning::topic orders.poke.dead receives dead letters but no subscription keeps them" in r["out"], r["out"][:600])
    r = World().run(FULL, dry=True, env={"SERVICE_URLS": json.dumps(dict(URLS, other="https://o.example.com"))})
    check("notice: an unused service_urls key is ignored", r["rc"] == 0 and "::notice::" in r["out"] and "other" in r["out"], r["out"][:400])
    r = World().run(FULL, dry=True, env={"DRY_RUN": "maybe"}, keep_manifest=False)
    # (DRY_RUN is forced by run(); a bad value is tested through the step directly)
    w = World()
    (w.t / "work" / "deploy").mkdir(parents=True)
    (w.t / "work" / MANIFEST).write_text(dump(FULL))
    e = w.env({"DRY_RUN": "maybe"})
    p = subprocess.run(["bash", "-eo", "pipefail", "-c", body(S_VALIDATE)], capture_output=True, text=True, env=e, cwd=w.t / "work")
    check("23: dry_run other than true/false is refused", p.returncode == 1 and "dry_run" in p.stdout + p.stderr, p.stdout + p.stderr)
    r = w.run(FULL, dry=True, steps=(S_VALIDATE,))
    check("the validate step alone makes no call and writes the normalized plan input", r["rc"] == 0 and not r["calls"]
          and (w.t / "rt").exists() and any((w.t / "rt").iterdir()), r["out"])


# ------------------------------------------------------------------------------------------ case 7
def exec_source():
    b = body(S_CONVERGE)
    m = re.search(r"python3 - <<'PY'\n(.*?)\nPY\n", b, re.S)
    return m.group(1) if m else None


def closed_list_cases():
    src = exec_source()
    check("7: the converge step holds its python inline", src is not None)
    if src is None:
        return
    w = converged()
    w.state["topics"].pop("order.created")
    w.state["policies"].pop("topics/order.created")
    w.save()
    for label, bad in (
            ("another role", {"role": "roles/owner", "member": f"serviceAccount:{sa('api-run')}"}),
            ("a member not derived from the manifest", {"role": PUB, "member": "user:evil@example.com"}),
            ("allUsers", {"role": PUB, "member": "allUsers"}),
            ("an account of another project", {"role": PUB, "member": f"serviceAccount:{sa('api-run', 'other-project')}"}),
            ("a subscriber role on a topic grant by name of another account", {"role": SUB, "member": "group:g@example.com"})):
        e = w.env({"DRY_RUN": "false"})
        r0 = w.run(FULL, steps=(S_VALIDATE,))
        old = dict(os.environ)
        os.environ.update(e)
        ns = {"__name__": "pubsub_under_test"}
        exec(compile(src, "converge", "exec"), ns)
        orig = ns["build_plan"]

        def tampered(*a, _o=orig, _b=bad, **k):
            plan = _o(*a, **k)
            plan.append({"kind": "grant", "action": "grant", "resource": ("topic", "order.created"), "role": _b["role"],
                         "member": _b["member"], "text": "would grant bad", "name": "bad"})
            return plan
        ns["build_plan"] = tampered
        buf = io.StringIO()
        rc = 0
        calls_before = len((w.t / "stub" / "calls.log").read_text().splitlines()) if (w.t / "stub" / "calls.log").exists() else 0
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                try:
                    ns["main"]()
                except SystemExit as x:
                    rc = x.code or 0
        finally:
            os.environ.clear()
            os.environ.update(old)
        log = [json.loads(l) for l in (w.t / "stub" / "calls.log").read_text().splitlines()][calls_before:] if (w.t / "stub" / "calls.log").exists() else []
        check(f"7: {label} is refused with the closed-list message, rc 1",
              rc == 1 and f"refusing to grant {bad['role']} to {bad['member']}: not in the closed list" in buf.getvalue(), (rc, buf.getvalue()[-400:]))
        check(f"7: {label}: no write call before the refusal", not any(is_write(c) for c in log), [wdesc(c) for c in log if is_write(c)])


# ------------------------------------------------------------------------------------ cases 8, 9, 10
def policy_cases():
    w = converged()
    pol = w.state["policies"]["topics/orders.poke"]
    pol["bindings"][0]["members"] += ["user:bob@example.com"]
    pol["bindings"].append({"role": "roles/pubsub.viewer", "members": ["user:viewer@example.com"]})
    pol["bindings"].append({"role": "roles/pubsub.admin", "members": ["group:ops@example.com"]})
    w.state["policies"]["subscriptions/orders-poke-dead-review"]["bindings"][0]["members"] += ["user:carol@example.com"]
    w.save()
    r = w.run(FULL)
    check("8: a publisher not in the manifest is reported", r["rc"] == 0 and "::warning::" in r["out"]
          and "user:bob@example.com" in r["out"] and "user:carol@example.com" in r["out"], r["out"])
    check("8: counted in the summary line", "2 not in the manifest" in r["out"], r["out"][-300:])
    check("8: no policy write at all (nothing to add)", not writes(r), [wdesc(c) for c in writes(r)])
    # now a real add on the same policy keeps everything it does not own
    w.state["policies"]["topics/orders.poke"]["bindings"][0]["members"].remove(f"serviceAccount:{sa('api-run')}")
    etag0 = w.state["policies"]["topics/orders.poke"]["etag"]
    w.save()
    r = w.run(FULL)
    got = w.state["policies"]["topics/orders.poke"]["bindings"]
    pubm = sorted(m for b in got if b["role"] == PUB for m in b["members"])
    check("8: a grant adds one member and keeps bob and the other roles",
          pubm == sorted([f"serviceAccount:{sa('api-run')}", "user:bob@example.com"])
          and any(b["role"] == "roles/pubsub.viewer" and b["members"] == ["user:viewer@example.com"] for b in got)
          and any(b["role"] == "roles/pubsub.admin" for b in got), got)
    wr = [c for c in writes(r)]
    body_ = json.loads(wr[0]["body"])["policy"] if wr else {}
    check("8: the write carries the etag it read", len(wr) == 1 and body_.get("etag") == etag0, (etag0, wr))
    # 9 (nothing forbidden is ever called) is checked at the end of main over FORBIDDEN_SEEN


def permission_cases():
    w = World()
    w.state["perm_project"] = [p for p in PERMS if p != "pubsub.topics.setIamPolicy"]
    w.save()
    r = w.run(FULL)
    check("10: a missing project permission stops the run", r["rc"] == 1
          and f"::error::{SA} lacks pubsub.topics.setIamPolicy on project {PROJECT}. Nothing was written." in r["out"], r["out"])
    check("10: no write and no pubsub read before it", not writes(r) and not any(c["tool"] == "gcloud" and c["args"][:1] == ["pubsub"] for c in r["calls"]), r["calls"])
    w = World()
    w.state["perm_actas"] = {sa("pubsub-push"): []}
    w.save()
    r = w.run(FULL)
    check("10: a missing act-as on the signer stops the run", r["rc"] == 1
          and f"::error::{SA} lacks iam.serviceAccounts.actAs on service account {sa('pubsub-push')}. Nothing was written." in r["out"], r["out"])
    check("10: no write", not writes(r))
    for code in (403, 500):
        w = World()
        w.state["http"] = {":testIamPermissions": code}
        w.save()
        r = w.run(FULL)
        check(f"10: a permission answer of {code} stops with 'could not check'", r["rc"] == 1
              and f"could not check project {PROJECT} (HTTP {code}). Nothing was written." in r["out"] and not writes(r), r["out"])
    w = World()
    w.state["http"] = {"serviceAccounts/": 500}
    w.save()
    r = w.run(FULL)
    check("10: the same for the signer's act-as", r["rc"] == 1 and f"could not check service account {sa('pubsub-push')} (HTTP 500). Nothing was written." in r["out"], r["out"])
    # 19: no permission to read the project number
    w = World()
    w.state["perm_project"] = [p for p in PERMS if p != "resourcemanager.projects.get"]
    w.save()
    r = w.run(FULL)
    asked = [c for c in r["calls"] if c["tool"] == "gcloud" and c["args"][:2] == ["projects", "describe"]]
    check("19: no permission to read the project: stops in step 3, number never asked", r["rc"] == 1
          and "lacks resourcemanager.projects.get" in r["out"] and not asked and not writes(r), (r["out"], asked))
    # no dead letter: the project number is not needed
    m = mf(); m["subscriptions"][0].pop("dead_letter"); m["subscriptions"][0].pop("retry")
    r = World().run(m, dry=True)
    asked = [c for c in r["calls"] if c["tool"] == "gcloud" and c["args"][:2] == ["projects", "describe"]]
    check("no dead letter: the project number is not read", r["rc"] == 0 and not asked, r["out"][:300])


# ------------------------------------------------------------------------------------- cases 11, 20, 21
def read_cases():
    for label, fail, msg in (
            ("topic read fails with PERMISSION_DENIED", {"pubsub topics describe orders.poke": {"stderr": "ERROR: PERMISSION_DENIED: no", "rc": 1}},
             "could not read topic orders.poke. Nothing was written."),
            ("topic read fails with no text", {"pubsub topics describe orders.poke": {"stderr": "", "rc": 1}},
             "could not read topic orders.poke. Nothing was written."),
            ("subscription read fails (UNAVAILABLE)", {"pubsub subscriptions describe worker-orders-poke": {"stderr": "ERROR: UNAVAILABLE", "rc": 1}},
             "could not read subscription worker-orders-poke. Nothing was written."),
            ("project number read fails", {"projects describe": {"stderr": "ERROR: PERMISSION_DENIED", "rc": 1}},
             "could not read project proj-stage. Nothing was written.")):
        w = World()
        w.state["fail"] = fail
        w.save()
        r = w.run(FULL)
        check(f"11/20: {label}", r["rc"] == 1 and msg in r["out"] and not writes(r), (r["rc"], r["out"][-400:]))
    w = World()
    w.state["fail"] = {"pubsub topics describe orders.poke": {"stderr": "ERROR: PERMISSION_DENIED: nope", "rc": 1}}
    w.save()
    r = w.run(FULL)
    check("20: Google's error text follows the message", "PERMISSION_DENIED: nope" in r["out"], r["out"])
    w = World()
    w.state["fail"] = {"pubsub topics describe orders.poke": {"stderr": "ERROR: NOT_FOUND: x", "rc": 2}}
    w.save()
    r = w.run(FULL, dry=True)
    check("20: NOT_FOUND with another non-zero exit code still means create", r["rc"] == 0 and "would create topic orders.poke " in r["out"], r["out"][-300:])
    # a policy read failing
    w = converged()
    w.state["http"] = {"topics/order.created:getIamPolicy": 500}
    w.save()
    r = w.run(FULL)
    check("11: a failed access-policy read stops the run", r["rc"] == 1 and "could not read" in r["out"] and "order.created" in r["out"]
          and "Nothing was written." in r["out"] and not writes(r), (r["rc"], r["out"][-400:]))
    w.state["http"] = {"topics/order.created:getIamPolicy": 404}
    w.save()
    r = w.run(FULL)
    check("11: a 404 on a policy of an existing topic is not 'empty'", r["rc"] == 1 and not writes(r), r["out"][-300:])
    # 21
    for label, extra, feat in (
            ("a conditional line", [{"role": PUB, "members": ["user:x@example.com"], "condition": {"title": "t", "expression": "true"}}], "a conditional line"),
            ("a _withcond_ role", [{"role": "roles/pubsub.publisher_withcond_abc", "members": ["user:x@example.com"]}], "_withcond_")):
        w = converged()
        w.state["policies"]["topics/orders.poke"]["bindings"] += extra
        w.save()
        r = w.run(FULL)
        check(f"21: {label} on a declared topic is refused", r["rc"] == 1 and "topic orders.poke" in r["out"] and feat in r["out"]
              and "which this workflow does not manage" in r["out"] and not writes(r), (r["rc"], r["out"][-400:]))
        w.state["policies"]["topics/orders.poke"]["bindings"] = w.state["policies"]["topics/orders.poke"]["bindings"][:-1]
        w.state["policies"]["subscriptions/orders-poke-dead-review"]["bindings"] += extra
        w.save()
        r = w.run(FULL)
        check(f"21: {label} on a declared subscription is refused", r["rc"] == 1 and "subscription orders-poke-dead-review" in r["out"] and feat in r["out"] and not writes(r), r["out"][-300:])
    w = converged()
    r = w.run(FULL)
    gets = [c["url"] for c in r["calls"] if c["tool"] == "curl" and ":getIamPolicy" in c["url"]]
    check("21: every policy read asks for version 3", len(gets) == 6 and all("options.requestedPolicyVersion=3" in u for u in gets), gets)


# ------------------------------------------------------------------------------------- cases 12, 24
def fixed_cases():
    unwanted = {
        "ordering": (lambda s: s.pop("enableMessageOrdering", None) if False else s.update(enableMessageOrdering=False),
                     "subscription worker-orders-poke: ordering is false and the manifest says true. This cannot be changed in place. Add a subscription under a new name, then delete the old one by hand."),
    }
    w = converged()
    w.state["subs"]["worker-orders-poke"]["enableMessageOrdering"] = False
    w.save()
    r = w.run(FULL)
    check("12: live ordering differs", r["rc"] == 1 and unwanted["ordering"][1] in r["out"] and not writes(r), (r["rc"], r["out"][-500:]))
    w = converged()
    w.state["subs"]["worker-orders-poke"]["topic"] = f"projects/{PROJECT}/topics/order.created"
    w.save()
    r = w.run(FULL)
    check("12: live topic differs", r["rc"] == 1 and "subscription worker-orders-poke: topic is order.created and the manifest says orders.poke. This cannot be changed in place." in r["out"] and not writes(r), r["out"][-500:])
    w = converged()
    w.state["subs"]["orders-poke-dead-review"]["pushConfig"] = {"pushEndpoint": "https://x.example.com/p"}
    w.save()
    r = w.run(FULL)
    check("12: live push where the manifest says pull", r["rc"] == 1 and "subscription orders-poke-dead-review: delivery is push and the manifest says pull. This cannot be changed in place." in r["out"] and not writes(r), r["out"][-500:])
    w = converged()
    w.state["subs"]["worker-orders-poke"]["pushConfig"] = {}
    w.save()
    r = w.run(FULL)
    check("12: live pull where the manifest says push", r["rc"] == 1 and "subscription worker-orders-poke: delivery is pull and the manifest says push." in r["out"] and not writes(r), r["out"][-500:])
    w = converged()
    w.state["subs"]["worker-orders-poke"]["enableMessageOrdering"] = False
    w.state["subs"]["orders-poke-dead-review"]["topic"] = f"projects/{PROJECT}/topics/order.created"
    w.save()
    r = w.run(FULL)
    check("12: every refusal is printed, not only the first", r["rc"] == 1 and "ordering is false" in r["out"] and "topic is order.created" in r["out"], r["out"][-500:])
    feats = [("filter", {"filter": "attributes.x = \"y\""}, "a message filter"),
             ("messageTransforms", {"messageTransforms": [{"javascriptUdf": {}}]}, "message transforms"),
             ("noWrapper", {"pushConfig": "NOWRAP"}, "unwrapped push"),
             ("bigqueryConfig", {"bigqueryConfig": {"table": "t"}}, "export to BigQuery"),
             ("cloudStorageConfig", {"cloudStorageConfig": {"bucket": "b"}}, "export to Cloud Storage"),
             ("bigtableConfig", {"bigtableConfig": {"table": "t"}}, "export to Bigtable"),
             ("exactly-once", {"enableExactlyOnceDelivery": True}, "exactly-once delivery"),
             ("detached", {"detached": True}, "a detached subscription")]
    for n, upd, feat in feats:
        w = converged()
        s = w.state["subs"]["worker-orders-poke"]
        if upd.get("pushConfig") == "NOWRAP":
            s["pushConfig"]["noWrapper"] = {"writeMetadata": True}
        else:
            s.update(upd)
        w.save()
        r = w.run(FULL)
        check(f"12: unsupported feature {n}", r["rc"] == 1 and f"subscription worker-orders-poke uses {feat}, which this workflow does not manage" in r["out"] and not writes(r), r["out"][-400:])
    for n, upd, feat in (("schema", {"schemaSettings": {"schema": "projects/p/schemas/s"}}, "a schema"),
                         ("encryption key", {"kmsKeyName": "projects/p/locations/l/keyRings/r/cryptoKeys/k"}, "its own encryption key"),
                         ("ingestion", {"ingestionDataSourceSettings": {"awsKinesis": {}}}, "an ingestion source")):
        w = converged()
        w.state["topics"]["orders.poke"].update(upd)
        w.save()
        r = w.run(FULL)
        check(f"24: topic with {n} is refused", r["rc"] == 1 and f"topic orders.poke uses {feat}, which this workflow does not manage" in r["out"] and not writes(r), r["out"][-400:])
    w = converged()
    w.state["topics"]["orders.poke"]["labels"] = {"team": "x"}
    w.state["subs"]["worker-orders-poke"]["labels"] = {"team": "x"}
    w.state["subs"]["worker-orders-poke"]["retainAckedMessages"] = True
    w.state["policies"]["topics/orders.poke"]["bindings"].append({"role": "roles/pubsub.editor", "members": ["group:g@example.com"]})
    w.save()
    r = w.run(FULL)
    check("24: labels, keep-acknowledged and another role are kept and not mentioned", r["rc"] == 0 and not writes(r)
          and "label" not in r["out"].lower() and "retainAcked" not in r["out"] and "g@example.com" not in r["out"] and "0 not in the manifest" in r["out"], r["out"][-500:])
    w = converged()
    w.state["subs"]["worker-orders-poke"]["expirationPolicy"] = {"ttl": "2678400s"}
    w.save()
    r = w.run(FULL, dry=True)
    check("a subscription with the default 31-day expiry is converged to never", r["rc"] == 0 and "would update subscription worker-orders-poke" in r["out"] and "expiration" in r["out"], r["out"][-400:])
    r = w.run(FULL)
    check("... with --expiration-period=never", any("--expiration-period=never" in c["args"] for c in writes(r) if c["tool"] == "gcloud") and w.state["subs"]["worker-orders-poke"]["expirationPolicy"] == {}, [c for c in writes(r)])


# ------------------------------------------------------------------------------------------ case 13
def clear_cases():
    w = converged()
    m = mf()
    m["subscriptions"][0].pop("dead_letter")
    m["subscriptions"][0].pop("retry")
    m["topics"][0].pop("message_retention")
    r = w.run(m, dry=True)
    check("13: dry run shows each as would update with the old and new value", r["rc"] == 0 and not writes(r)
          and "would update topic orders.poke (message_retention 1h -> not set)" in r["out"]
          and "would update subscription worker-orders-poke (retry 10s-600s -> none, dead_letter orders.poke.dead x5 -> none)" in r["out"], r["out"][-800:])
    r = w.run(m)
    args = [c["args"] for c in writes(r) if c["tool"] == "gcloud"]
    check("13: topic retention cleared with --clear-message-retention-duration",
          any(a[:4] == ["pubsub", "topics", "update", "orders.poke"] and "--clear-message-retention-duration" in a for a in args), args)
    check("13: retry and dead letter cleared", any("--clear-retry-policy" in a and "--clear-dead-letter-policy" in a for a in args), args)
    s = w.state["subs"]["worker-orders-poke"]
    check("13: the live settings are gone", "retryPolicy" not in s and "deadLetterPolicy" not in s and "messageRetentionDuration" not in w.state["topics"]["orders.poke"], s)
    check("13: read-back matches", r["rc"] == 0 and "read back:" in r["out"], r["out"][-300:])
    check("13: the grants of Google's agent and of the own account stay (not in the manifest, kept, both reported)",
          all(f"::warning::topic orders.poke.dead: {m} holds {PUB} but is not in the manifest" in r["out"] for m in (f"serviceAccount:{SA}", f"serviceAccount:{agent()}")) and
          policy_members(w, "topics/orders.poke.dead", PUB) == sorted([f"serviceAccount:{SA}", f"serviceAccount:{agent()}"]), r["out"][-500:])


# ------------------------------------------------------------------------------------------ case 14, 22
def wait_cases():
    ar = sa("api-run")

    def prog(r):
        return [l for l in lines(r) if l.startswith("waiting for ")]
    w = World()
    w.state["unknown"] = {ar: 10**6}
    w.save()
    r = w.run(FULL)
    tries = [c for c in writes(r) if c["tool"] == "curl"]
    check("14: 22 tries on 'does not exist'", len(tries) == 22 and r["rc"] == 1, (len(tries), r["rc"]))
    p = prog(r)
    check("14: 7 progress lines, on tries 1, 4, 7, 10, 13, 16 and 19",
          [re.search(r"try (\d+) of", l).group(1) for l in p] == ["1", "4", "7", "10", "13", "16", "19"], p)
    check("14: the progress line text", p and p[0] == f"waiting for {ar}: the member is not known yet (try 1 of 22, next in 20 s)", p[:1])
    check("14: the last message names the member, the tries and the wait",
          f"{ar} is still unknown after 22 tries, 20 s apart (7 minutes). A new account can need longer: re-run." in r["out"], r["out"][-400:])
    check("14: nothing after the failed grant is written", not any(wdesc(c).startswith("subscriptions create") for c in writes(r)))
    w = World()
    w.state["unknown"] = {ar: 4}
    w.save()
    r = w.run(FULL)
    check("14: accepted on try 5: two progress lines and the run goes on", r["rc"] == 0 and len(prog(r)) == 2 and w.state["policies"].get("topics/orders.poke"), (r["rc"], prog(r)))
    check("14: that grant took 5 tries", len([c for c in writes(r) if wdesc(c) == "policy topics/orders.poke"]) == 5)
    w = World()
    w.state["set_error"] = {"code": 403, "message": "Permission denied on resource"}
    w.save()
    r = w.run(FULL)
    tries = [c for c in writes(r) if c["tool"] == "curl"]
    check("14: another error is not retried", r["rc"] == 1 and len(tries) == 1 and not prog(r) and "Permission denied" in r["out"], (len(tries), r["out"][-300:]))
    check("14: the retry sleep comes from PUBSUB_RETRY_SLEEP_SECONDS (tests ran it at 0)", "sleep" in body(S_CONVERGE) and "PUBSUB_RETRY_SLEEP_SECONDS" in body(S_CONVERGE))
    # 22
    ag = agent()
    w = World()
    w.state["unknown"] = {ag: 10**6}
    w.save()
    r = w.run(FULL)
    check("22: Google's agent unknown after 22 tries gives the identity-create command",
          r["rc"] == 1 and f"Google's Pub/Sub agent {ag} does not exist in {PROJECT}. Re-running may not create it. An owner runs: "
          f"gcloud beta services identity create --service=pubsub.googleapis.com --project={PROJECT}. Then re-run." in r["out"], r["out"][-500:])
    check("22: and not the 're-run' message of an app account", "is still unknown" not in r["out"])
    check("22: 22 tries were made", len([c for c in writes(r) if c["tool"] == "curl"]) == 22 + 2, len([c for c in writes(r) if c["tool"] == "curl"]))


# ---------------------------------------------------------------------------------------- case 15
def readback_cases():
    w = World()
    w.state["swallow_policy"] = True
    w.state["perm_project"] = PERMS + ["pubsub.topics.publish"]        # else the fake refuses the create and the run never reaches the read-back
    w.save()
    r = w.run(FULL)
    check("15: a read-back that differs fails the run", r["rc"] == 1 and "::error::read-back differs from the manifest: " in r["out"]
          and f"{PUB} on topic orders.poke to api-run" in r["out"], r["out"][-600:])
    w = converged()
    w.state["subs"]["worker-orders-poke"]["ackDeadlineSeconds"] = 30
    w.state["swallow"] = ["subscriptions update"]
    w.save()
    r = w.run(FULL)
    check("15: an update that did not take is named", r["rc"] == 1 and "read-back differs from the manifest: " in r["out"] and "subscription worker-orders-poke" in r["out"], r["out"][-600:])


# --------------------------------------------------------------------------------------- 17, 18
def signer_cases():
    P1 = "worker-orders-poke"
    base_push = {"pushEndpoint": "https://worker-abc.example.run.app/pubsub/poke",
                 "oidcToken": {"serviceAccountEmail": sa("pubsub-push"), "audience": "https://worker-abc.example.run.app"}}
    old_in = sa("old-push")
    old_out = "old-push@my-other-project.iam.gserviceaccount.com"
    variants = [
        ("signer of another account in the project", {"oidcToken": {"serviceAccountEmail": old_in, "audience": base_push["oidcToken"]["audience"]}},
         "would update subscription worker-orders-poke (signer old-push -> pubsub-push)", "::warning::subscription worker-orders-poke: the signer changes. The service 'worker' must already accept pubsub-push, or pushes fail from now on."),
        ("signer from another project", {"oidcToken": {"serviceAccountEmail": old_out, "audience": base_push["oidcToken"]["audience"]}},
         f"would update subscription worker-orders-poke (signer {old_out} -> pubsub-push)", "::warning::subscription worker-orders-poke: the signer changes."),
        ("no signer", {"oidcToken": None}, "would update subscription worker-orders-poke (signer none -> pubsub-push)", "::warning::subscription worker-orders-poke: the signer changes."),
        ("another audience", {"oidcToken": {"serviceAccountEmail": sa("pubsub-push"), "audience": "https://other.example.com"}},
         "would update subscription worker-orders-poke (audience https://other.example.com -> https://worker-abc.example.run.app)",
         "::warning::subscription worker-orders-poke: the audience changes. The service 'worker' must already accept pubsub-push, or pushes fail from now on."),
        ("another endpoint", {"pushEndpoint": "https://worker-abc.example.run.app/old/path"},
         "would update subscription worker-orders-poke (endpoint https://worker-abc.example.run.app/old/path -> https://worker-abc.example.run.app/pubsub/poke)",
         "::warning::subscription worker-orders-poke: the endpoint changes."),
    ]
    for n, change, line, warn in variants:
        w = converged()
        pc = json.loads(json.dumps(base_push))
        for k, v in change.items():
            if v is None:
                pc.pop(k)
            else:
                pc[k] = v
        w.state["subs"][P1]["pushConfig"] = pc
        w.save()
        r = w.run(FULL, dry=True)
        wl = [l for l in lines(r) if l.startswith("would update subscription " + P1)]
        check(f"17: dry run, {n}: no write, one would-update line, the warning, pending 1",
              r["rc"] == 0 and not writes(r) and wl == [line] and warn in r["out"] and r["outputs"].get("pending") == "1",
              (r["rc"], wl, r["out"][-500:], r["outputs"]))
        r = w.run(FULL)
        ups = [c["args"] for c in writes(r) if c["tool"] == "gcloud" and c["args"][:3] == ["pubsub", "subscriptions", "update"]]
        want = {"--push-endpoint=https://worker-abc.example.run.app/pubsub/poke", f"--push-auth-service-account={sa('pubsub-push')}",
                "--push-auth-token-audience=https://worker-abc.example.run.app"}
        check(f"17: real run, {n}: one update with endpoint, signer and audience, read-back matches",
              r["rc"] == 0 and len(writes(r)) == 1 and len(ups) == 1 and want <= set(ups[0]) and "read back:" in r["out"], (r["rc"], ups, r["out"][-300:]))
    # 18: group flags
    w = converged()
    w.state["subs"][P1]["retryPolicy"] = {"minimumBackoff": "20s", "maximumBackoff": "600s"}
    w.save()
    r = w.run(FULL)
    ups = [c["args"] for c in writes(r)]
    check("18: a changed retry passes both of its flags", len(ups) == 1 and "--min-retry-delay=10s" in ups[0] and "--max-retry-delay=600s" in ups[0]
          and not any(a.startswith("--push") or a.startswith("--dead-letter") for a in ups[0]), ups)
    w = converged()
    w.state["subs"][P1]["deadLetterPolicy"]["maxDeliveryAttempts"] = 9
    w.save()
    r = w.run(FULL)
    ups = [c["args"] for c in writes(r)]
    check("18: a changed dead_letter passes the topic and the attempts", len(ups) == 1 and f"--dead-letter-topic=projects/{PROJECT}/topics/orders.poke.dead" in ups[0]
          and "--max-delivery-attempts=5" in ups[0], ups)
    w = converged()
    w.state["subs"][P1]["pushConfig"]["pushEndpoint"] = "https://worker-abc.example.run.app/old"
    w.save()
    r = w.run(FULL)
    ups = [c["args"] for c in writes(r)]
    check("18: a changed endpoint passes the endpoint, the signer and the audience", len(ups) == 1 and sum(a.startswith("--push-") for a in ups[0]) == 3, ups)
    w = converged()
    w.state["subs"][P1]["ackDeadlineSeconds"] = 30
    w.save()
    r = w.run(FULL)
    ups = [c["args"] for c in writes(r)]
    check("a changed ack deadline passes only that flag (no push group)", len(ups) == 1 and "--ack-deadline=60" in ups[0] and not any(a.startswith("--push") for a in ups[0]), ups)
    # defaults: a manifest without ack/retention/audience equals a live subscription with the defaults
    m = mf()
    m["subscriptions"][0] = {"name": "worker-orders-poke", "topic": "orders.poke",
                             "push": {"service": "worker", "path": "/pubsub/poke", "signer": "pubsub-push"}}
    m["subscriptions"][1] = {"name": "orders-poke-dead-review", "topic": "orders.poke.dead", "pull": {}}
    w = World()
    r = w.run(m)
    r = w.run(m)
    check("defaults: a second run on a manifest with defaults writes nothing", r["rc"] == 0 and not writes(r), r["out"][-300:])
    s = w.state["subs"]["worker-orders-poke"]
    check("defaults: ack 10, retention 7d, audience the service URL, no retry, no dead letter",
          s["ackDeadlineSeconds"] == 10 and s["messageRetentionDuration"] == "604800s" and "retryPolicy" not in s and "deadLetterPolicy" not in s
          and s["pushConfig"]["oidcToken"]["audience"] == "https://worker-abc.example.run.app", s)
    m["subscriptions"][0]["push"]["audience"] = "endpoint"
    w2 = World()
    w2.run(m)
    check("audience: endpoint is the full push endpoint", w2.state["subs"]["worker-orders-poke"]["pushConfig"]["oidcToken"]["audience"]
          == "https://worker-abc.example.run.app/pubsub/poke", w2.state["subs"]["worker-orders-poke"])
    # two spellings of one length are equal
    w = converged()
    m = mf()
    m["topics"][0]["message_retention"] = "60m"
    r = w.run(m)
    check("60m equals 1h: no write", r["rc"] == 0 and not writes(r), r["out"][-300:])


# ---------------------------------------------------------------------------------- cases 25 to 31 (review fixes)
OTHER_PUB = "serviceAccount:other-app@other-proj.iam.gserviceaccount.com"
OP = "topics/orders.poke"


def shared_policy_world():
    """orders.poke is live with another app as publisher and an ops group as admin; api-run is missing (a grant is due)."""
    w = converged()
    w.state["policies"][OP] = {"etag": "X7", "bindings": [
        {"role": PUB, "members": [OTHER_PUB]},
        {"role": "roles/pubsub.admin", "members": ["group:ops@example.com"]}]}
    w.save()
    return w


def policy_writes(r):
    return [c for c in writes(r) if c["tool"] == "curl"]


def cut_read_cases():
    for mode in ("cut", "empty", "noetag"):
        for skip, where in ((0, "the plan read"), (1, "the read just before the grant")):
            w = shared_policy_world()
            before = json.dumps(w.state["policies"][OP], sort_keys=True)
            w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": mode, "skip": skip}]
            w.state["gl_seen"] = {}
            w.save()
            r = w.run(FULL)
            check(f"25: {mode} at {where}: the run fails, names the policy, and writes nothing",
                  r["rc"] == 1 and "could not read the access policy of topic orders.poke" in r["out"] and not writes(r),
                  (r["rc"], r["out"][-400:], [wdesc(c) for c in writes(r)]))
            check(f"25: {mode} at {where}: the other publisher and the admin group are still there",
                  json.dumps(w.state["policies"][OP], sort_keys=True) == before, w.state["policies"][OP])
            check(f"25: {mode} at {where}: no 'match the manifest' line", "match the manifest" not in r["out"], r["out"][-300:])
    w = shared_policy_world()
    w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "cut", "skip": 0}]
    w.state["gl_seen"] = {}
    w.save()
    r = w.run(FULL)
    check("25: a cut-off answer is reported as HTTP 0", "(HTTP 0)" in r["out"], r["out"][-300:])
    w = shared_policy_world()
    w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "empty", "skip": 0}]
    w.state["gl_seen"] = {}
    w.save()
    r = w.run(FULL)
    check("25: a 200 with an empty body is a failed read (HTTP 200, no data), not an empty policy",
          r["rc"] == 1 and "access policy of topic orders.poke (HTTP 200)" in r["out"] and "no etag" not in r["out"], r["out"][-300:])
    w = shared_policy_world()
    w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "noetag", "skip": 0}]
    w.state["gl_seen"] = {}
    w.save()
    r = w.run(FULL)
    check("25: a policy without an etag is named as such", "no etag" in r["out"], r["out"][-300:])
    # the stub overwrites like the real service when a write has no etag: the tests above would show the loss
    w = shared_policy_world()
    r = w.run(FULL)
    got = w.state["policies"][OP]["bindings"]
    check("25: the happy path keeps the other publisher and the admin group, and sends the etag it read",
          r["rc"] == 0 and any(b["role"] == PUB and OTHER_PUB in b["members"] for b in got)
          and any(b["role"] == "roles/pubsub.admin" for b in got)
          and [json.loads(c["body"])["policy"].get("etag") for c in policy_writes(r)] == ["X7"], (r["out"][-300:], got))


def grant_edge_cases():
    # S9 / M13: a live policy that has other bindings but none for our role
    w = converged()
    w.state["policies"][OP] = {"etag": "X8", "bindings": [
        {"role": "roles/pubsub.viewer", "members": ["user:viewer@example.com"]},
        {"role": "roles/pubsub.admin", "members": ["group:ops@example.com"]}]}
    w.save()
    r = w.run(FULL)
    got = w.state["policies"][OP]["bindings"]
    check("27: a grant on a policy with only other roles keeps them", r["rc"] == 0
          and {b["role"] for b in got} == {PUB, "roles/pubsub.viewer", "roles/pubsub.admin"}, (r["out"][-300:], got))
    # a condition that appears between the plan read and the grant (M02)
    w = converged()
    w.state["policies"][OP]["bindings"][0]["members"].remove(f"serviceAccount:{sa('api-run')}")
    w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "cond", "skip": 1}]
    w.state["gl_seen"] = {}
    w.save()
    r = w.run(FULL)
    check("30: a condition that appears before the grant stops the grant", r["rc"] == 1 and not writes(r)
          and "uses a conditional line" in r["out"], (r["out"][-300:], [wdesc(c) for c in writes(r)]))
    # the read-back refuses what the first read refuses (M18)
    w = converged()
    w.state["policies"][OP]["bindings"][0]["members"].remove(f"serviceAccount:{sa('api-run')}")
    w.state["cond_after"] = True
    w.save()
    r = w.run(FULL)
    check("30: the read-back finds a conditional line the write left", r["rc"] == 1
          and "read-back differs from the manifest" in r["out"] and "conditional line" in r["out"], r["out"][-400:])
    # 409 (M03): fails at once, a re-run converges
    w = converged()
    w.state["policies"][OP]["bindings"][0]["members"].remove(f"serviceAccount:{sa('api-run')}")
    w.state["set_error"] = {"code": 409, "message": "concurrent policy changes"}
    w.save()
    r = w.run(FULL)
    check("29: a 409 fails at once, is not retried and is not a success", r["rc"] == 1 and len(policy_writes(r)) == 1
          and "(HTTP 409)" in r["out"] and "read back:" not in r["out"], (r["rc"], r["out"][-300:]))
    w.state["set_error"] = None
    w.save()
    r = w.run(FULL)
    check("29: the re-run after a 409 converges", r["rc"] == 0 and len(policy_writes(r)) == 1
          and f"serviceAccount:{sa('api-run')}" in policy_members(w, OP, PUB), r["out"][-300:])
    # S7: Google names another member as unknown
    w = converged()
    w.state["policies"][OP]["bindings"][0]["members"].remove(f"serviceAccount:{sa('api-run')}")
    w.state["set_error"] = {"code": 400, "message": "Service account old-gone@x.iam.gserviceaccount.com does not exist."}
    w.save()
    r = w.run(FULL)
    check("29: 'does not exist' about another member: no wait, Google's text is printed",
          r["rc"] == 1 and len(policy_writes(r)) == 1 and "waiting for" not in r["out"]
          and "old-gone@x.iam.gserviceaccount.com does not exist" in r["out"] and "is still unknown" not in r["out"], r["out"][-400:])
    # S7: Google's last text ends the wait message
    w = World()
    w.state["unknown"] = {sa("api-run"): 10**6}
    w.save()
    r = w.run(FULL)
    check("29: the wait message ends with Google's text", r["rc"] == 1
          and f"Service account {sa('api-run')} does not exist." in r["out"].split("is still unknown")[-1], r["out"][-400:])
    # M04 / M05: the real run waits 20 s between tries (sleep is replaced, the value is logged)
    w = World()
    site = w.t / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text(
        "import os, time\n_p = os.environ.get('SLEEP_LOG')\nif _p:\n    time.sleep = lambda n: open(_p, 'a').write(str(n) + '\\n')\n")
    w.state["unknown"] = {sa("api-run"): 3}
    w.save()
    log = w.t / "sleeps.txt"
    r = w.run(FULL, env={"PYTHONPATH": str(site), "SLEEP_LOG": str(log), "PUBSUB_RETRY_SLEEP_SECONDS": None})
    got = log.read_text().split() if log.exists() else []
    check("29: with no override, the wait is 20 seconds, once per failed try", r["rc"] == 0 and got == ["20", "20", "20"], (got, r["out"][-200:]))


def listing_cases():
    # S1: unwrapped push whose noWrapper is an empty object
    w = converged()
    w.state["subs"]["worker-orders-poke"]["pushConfig"]["noWrapper"] = {}
    w.save()
    r = w.run(FULL)
    check("26: noWrapper as an empty object is unwrapped push and is refused", r["rc"] == 1 and not writes(r)
          and "subscription worker-orders-poke uses unwrapped push, which this workflow does not manage" in r["out"], r["out"][-300:])
    # S2: a topic of another project with the same id
    w = converged()
    w.state["subs"]["worker-orders-poke"]["topic"] = "projects/old-project/topics/orders.poke"
    w.save()
    r = w.run(FULL)
    check("26: a subscription on another project's topic of the same id is refused, with the full path", r["rc"] == 1 and not writes(r)
          and "topic is projects/old-project/topics/orders.poke and the manifest says orders.poke" in r["out"], r["out"][-300:])
    w = converged()
    w.state["subs"]["worker-orders-poke"]["deadLetterPolicy"]["deadLetterTopic"] = "projects/other-proj/topics/orders.poke.dead"
    w.save()
    r = w.run(FULL, dry=True)
    check("26: dead-lettering to another project's topic of the same id is an update", r["rc"] == 0 and r["outputs"].get("pending") == "1"
          and "dead_letter projects/other-proj/topics/orders.poke.dead x5 -> orders.poke.dead x5" in r["out"], r["out"][-400:])
    # S4: a percent sign in an id is encoded in the address
    m = mf()
    m["topics"][2]["name"] = "orders%2Epoke2"
    m["subscriptions"] = []
    w = World()
    r = w.run(m)
    urls = [c["url"] for c in r["calls"] if c["tool"] == "curl" and "orders" in c["url"] and "poke2" in c["url"]]
    check("26: a % in an id is encoded again in the policy address, and the grant lands on that topic",
          r["rc"] == 0 and urls and all("/topics/orders%252Epoke2:" in u for u in urls)
          and policy_members(w, "topics/orders%2Epoke2", PUB) == [f"serviceAccount:{sa('worker-run')}"], (r["out"][-300:], urls))
    # S5: a subscriber on a topic, a publisher on a subscription
    w = converged()
    w.state["policies"][OP]["bindings"].append({"role": SUB, "members": ["allUsers"]})
    w.state["policies"]["subscriptions/orders-poke-dead-review"]["bindings"].append({"role": PUB, "members": ["user:eve@example.com"]})
    w.save()
    r = w.run(FULL)
    check("27: a subscriber on a topic and a publisher on a subscription are reported and kept",
          r["rc"] == 0 and not writes(r) and "::warning::topic orders.poke: allUsers holds roles/pubsub.subscriber but is not in the manifest" in r["out"]
          and "::warning::subscription orders-poke-dead-review: user:eve@example.com holds roles/pubsub.publisher but is not in the manifest" in r["out"]
          and "2 not in the manifest" in r["out"], r["out"][-500:])


def message_cases():
    # S3: after a write, a failed read does not say nothing was written
    for label, match, skip in (("a read before a grant", "topics/order.cancelled:getIamPolicy", 0),
                               ("the read-back", "subscriptions/orders-poke-dead-review:getIamPolicy", 1)):
        w = World()
        w.state["glitch"] = [{"match": match, "mode": "cut", "skip": skip}]
        w.state["gl_seen"] = {}
        w.save()
        r = w.run(FULL)
        check(f"28: {label} fails after writes: 'Earlier writes stay', never 'Nothing was written.'", r["rc"] == 1 and writes(r)
              and "Earlier writes stay; re-run to pick up where it stopped." in r["out"] and "Nothing was written." not in r["out"], r["out"][-500:])
    w = World()
    w.state["fail"] = {"projects describe": {"stderr": "ERROR: PERMISSION_DENIED", "rc": 1}}
    w.save()
    r = w.run(FULL)
    check("28: a failed read before any write still says 'Nothing was written.'", r["rc"] == 1 and "Nothing was written." in r["out"], r["out"][-300:])
    # S6: the old value is in the log before the write, with a query string cut off
    w = converged()
    w.state["subs"]["worker-orders-poke"]["pushConfig"]["pushEndpoint"] = "https://worker-abc.example.run.app/old?token=SECRET9"
    w.state["fail"] = {"pubsub subscriptions update": {"stderr": "ERROR: boom", "rc": 1}}
    w.save()
    r = w.run(FULL)
    want = ("will update subscription worker-orders-poke (endpoint https://worker-abc.example.run.app/old?... -> "
            "https://worker-abc.example.run.app/pubsub/poke)")
    check("28: a real run prints the old and the new value before the write, even when the write fails", r["rc"] == 1
          and want in lines(r), r["out"][-500:])
    check("28: the query string of the old endpoint is in no log line and not in the summary", "SECRET9" not in r["out"] and "SECRET9" not in r["summary"], r["out"][-300:])
    w.state["fail"] = {}
    w.save()
    r = w.run(FULL)
    ls = lines(r)
    check("28: the 'will' line comes before the 'updated' line", want in ls and any(l.startswith("updated subscription worker-orders-poke") for l in ls)
          and ls.index(want) < next(i for i, l in enumerate(ls) if l.startswith("updated subscription worker-orders-poke")), r["out"][-500:])
    # minor: NOT_FOUND inside a topic name is not "not found"
    m = mf()
    m["topics"][0]["name"] = "NOT_FOUND.events"
    m["subscriptions"] = []
    w = World()
    w.state["fail"] = {"pubsub topics describe NOT_FOUND.events": {"stderr": "ERROR: (gcloud.pubsub.topics.describe) PERMISSION_DENIED: no access to topic NOT_FOUND.events", "rc": 1}}
    w.save()
    r = w.run(m, dry=True)
    check("20: the word NOT_FOUND inside a topic name does not mean 'create'", r["rc"] == 1 and "would create topic NOT_FOUND.events" not in r["out"]
          and "could not read topic NOT_FOUND.events" in r["out"], r["out"][-300:])


def secret_cases():
    for label, fail in (("a good run", {}), ("a failed run", {"topics/order.created:getIamPolicy": 500})):
        w = converged() if fail else World()
        w.state["http"] = fail
        w.save()
        r = w.run(FULL)
        argv = json.dumps([c.get("argv") for c in r["calls"] if c["tool"] == "curl"])
        left = [p.name for p in (w.t / "rt").iterdir() if p.name.startswith("pubsub-hdr-")]
        check(f"30: {label}: the token is in no curl argument, no output line and no summary",
              "tok-SECRET-123" not in argv and "tok-SECRET-123" not in r["out"] and "tok-SECRET-123" not in r["summary"], argv[:200])
        check(f"30: {label}: the token file is removed", not left, left)
        check(f"30: {label}: curl was called (so the checks above looked at something)", len([c for c in r["calls"] if c["tool"] == "curl"]) > 3, len(r["calls"]))


def input_cases():
    def one(name, raw=None, manifest=None, msg="is not valid YAML"):
        w = World()
        if raw is not None:
            p = w.t / "work" / MANIFEST
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(raw)
        r = w.run(manifest, dry=True, keep_manifest=raw is not None)
        check(f"31: {name}", r["rc"] == 1 and not r["calls"] and "Traceback" not in r["out"] and msg in r["out"] and "::error::" in r["out"],
              (r["rc"], r["out"][:300]))
    m = mf()
    m["topics"][0]["name"] = "orders.poke\n"
    one("a trailing newline in a topic id", manifest=m, msg="'orders.poke ' is not a valid id")
    one("a list used as a key", raw="version: 1\ntopics:\n  - name: abc\n? [a, b]\n: c\n")
    one("an impossible date", raw="version: 1\ntopics:\n  - name: abc\nwhen: 2020-13-45\n")
    one("very deep nesting", raw="version: 1\nx: " + "[" * 4000 + "\n")
    one("a number with a leading zero", raw=dump(FULL).replace("ack_deadline_seconds: 60", "ack_deadline_seconds: 0100"))


# ---------------------------------------------------------------------------------------- v8.2.0 fixes
def grant_world():
    """A live topic with another publisher and an admin group, and a grant due for api-run."""
    w = shared_policy_world()
    w.state["policies"][OP]["bindings"][0]["members"] = [OTHER_PUB]
    w.save()
    return w


def fix_cases():
    ar = sa("api-run")
    # 1. a new topic: the policy answers exactly {"etag": "ACAB"}, and the grant carries that etag
    w = World()
    r = w.run(FULL)
    sent = [json.loads(c["body"])["policy"] for c in policy_writes(r)]
    check("W4-1: a new topic's policy answers {\"etag\": \"ACAB\"}: the run completes and the first grant sends that etag",
          r["rc"] == 0 and sent and sent[0].get("etag") == "ACAB" and sent[0]["bindings"] == [{"role": PUB, "members": [f"serviceAccount:{ar}"]}],
          (r["rc"], sent[:1], r["out"][-200:]))
    # 2. a second writer between try 1 and try 2 of a refused grant
    w = grant_world()
    w.state["unknown"] = {ar: 1}
    w.state["rival"] = {"role": PUB, "member": "serviceAccount:rival@other-proj.iam.gserviceaccount.com"}
    w.save()
    r = w.run(FULL)
    pw = policy_writes(r)
    mem = policy_members(w, OP, PUB)
    check("W4-2: a writer between try 1 and try 2: the second try gets 409 and fails, no third try",
          r["rc"] == 1 and len(pw) == 2 and "(HTTP 409)" in r["out"], (r["rc"], len(pw), r["out"][-300:]))
    check("W4-2: the other writer's line stays, and the grant is not written over it",
          "serviceAccount:rival@other-proj.iam.gserviceaccount.com" in mem and OTHER_PUB in mem and f"serviceAccount:{ar}" not in mem, mem)
    check("W4-2: both tries send the etag of the first read", [json.loads(c["body"])["policy"].get("etag") for c in pw] == ["X7", "X7"],
          [json.loads(c["body"])["policy"].get("etag") for c in pw])
    # 3. the address is matched as a whole
    for other in (f"my-{ar}", f"x.{ar}", f"{ar}x"):
        w = grant_world()
        w.state["set_error"] = {"code": 400, "message": f"Service account {other} does not exist."}
        w.save()
        r = w.run(FULL)
        check(f"W4-3: 'does not exist' about {other} is another member: no wait, no blame",
              r["rc"] == 1 and len(policy_writes(r)) == 1 and "waiting for" not in r["out"] and "is still unknown" not in r["out"],
              (len(policy_writes(r)), r["out"][-300:]))
    for text in (f"Service account {ar} does not exist.",
                 f"Service account {ar}: does not exist (name 'projects/-/serviceAccounts/{ar}')."):
        w = grant_world()
        w.state["set_error"] = {"code": 400, "message": text}
        w.save()
        r = w.run(FULL)
        check("W4-3: the member's own address, alone or between other words, still waits 22 tries",
              len(policy_writes(r)) == 22 and "is still unknown" in r["out"], (len(policy_writes(r)), r["out"][-200:]))
    # 4. the job's time limit and the token: case 39 (dead_letter_cases) holds the sum
    check("W4-4: a caller cannot set the limit today (no timeout input)", not any("timeout" in k for k in ON["workflow_call"]["inputs"]),
          list(ON["workflow_call"]["inputs"]))
    # 5. "Earlier writes stay" only when something was written
    w = grant_world()
    w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "cut", "skip": 1}]
    w.state["gl_seen"] = {}
    w.save()
    r = w.run(FULL)
    check("W4-5: the first write is a grant whose read fails: 0 writes, so 'Nothing was written.'",
          r["rc"] == 1 and "Earlier writes stay" not in r["out"] and "Nothing was written." in r["out"], r["out"][-300:])
    w = World()
    w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "cut", "skip": 0}]
    w.state["gl_seen"] = {}
    w.save()
    r = w.run(FULL)
    check("W4-5: after the topics were created, the same failed read says 'Earlier writes stay'",
          r["rc"] == 1 and len(writes(r)) == 4 and "Earlier writes stay" in r["out"] and "Nothing was written." not in r["out"],
          (len(writes(r)), r["out"][-300:]))
    # 6. `changed`
    w = World()
    w.state["set_error"] = {"code": 403, "message": "Permission denied on resource"}
    w.save()
    r = w.run(FULL)
    check("W4-6: a run that wrote topics and then failed says changed=true", r["rc"] == 1 and r["outputs"].get("changed") == "true", r["outputs"])
    w = grant_world()
    w.state["set_error"] = {"code": 403, "message": "Permission denied on resource"}
    w.save()
    r = w.run(FULL)
    check("W4-6: a failed first policy write (nothing applied) does not say changed=true", r["rc"] == 1 and r["outputs"].get("changed") != "true", r["outputs"])
    w = World()
    r = w.run(FULL)
    check("W4-6: a good run says changed=true", r["outputs"].get("changed") == "true", r["outputs"])
    r = w.run(FULL)
    check("W4-6: the re-run says changed=false", r["outputs"].get("changed") == "false", r["outputs"])
    r = World().run(FULL, dry=True)
    check("W4-6: a dry run says changed=false", r["outputs"].get("changed") == "false", r["outputs"])
    # 6b. `bindings` of a shape Google never sends
    bad = {"null": None, "an object": {"role": PUB}, "text": "roles", "a number": 3, "a line that is text": ["x"],
           "a line without members": [{"role": PUB}], "members that are text": [{"role": PUB, "members": "a"}],
           "a line with members null": [{"role": PUB, "members": None}], "a line with no role": [{"members": []}]}
    for what, val in bad.items():
        for skip, where in ((0, "the plan read"), (1, "the read before the grant")):
            w = grant_world()
            before = json.dumps(w.state["policies"][OP], sort_keys=True)
            w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "setbind", "value": val, "skip": skip}]
            w.state["gl_seen"] = {}
            w.save()
            r = w.run(FULL)
            check(f"W4-6b: bindings {what} at {where}: an ::error:: line, no traceback, nothing written",
                  r["rc"] == 1 and "::error::" in r["out"] and "Traceback" not in r["out"] and not writes(r)
                  and json.dumps(w.state["policies"][OP], sort_keys=True) == before,
                  (r["rc"], r["out"][-300:], [wdesc(c) for c in writes(r)]))
    w = grant_world()
    w.state["glitch"] = [{"match": f"{OP}:getIamPolicy", "mode": "setbind", "value": [], "skip": 0}]
    w.state["gl_seen"] = {}
    w.save()
    r = w.run(FULL)
    check("W4-6b: an empty list of bindings is read as a policy with no lines", "Traceback" not in r["out"] and "bindings" not in r["out"], r["out"][-200:])


# ------------------------------------------------------------------------------------ cases 33 to 45 (dead letter)
# The workflow's own account may not publish to a dead-letter topic unless it is granted that: Google refuses a
# subscription whose dead-letter topic the caller may not publish to. The fake gcloud above now enforces that rule.
OWN_NAME = "this workflow's own account"
OWN = f"serviceAccount:{SA}"
OWN_SHORT = SA.split("@")[0]        # the same account, as a manifest's publishers would name it
DEAD = "orders.poke.dead"
DEAD_TRIES = 7
GOOGLE_SENTENCE = "does not have pubsub.topics.publish permission on the requested dead letter topic"
FINAL_MSG = ("could not create subscription worker-orders-poke: Google still refuses its dead-letter topic orders.poke.dead after 7 tries in total "
             "in this run, 20 s apart (2 minutes). Most often the new publisher grant on that topic has not applied yet: re-run. If the re-run ends the same "
             "way, the cause is something else: read Google's text. Earlier writes stay.")
HAND_FIX = (f"This is the workflow's own grant: without it Google refuses the dead-letter topic. An owner can run: gcloud pubsub topics "
            f"add-iam-policy-binding {DEAD} --project={PROJECT} --member={OWN} --role={PUB}. Then re-run.")


class MutantMissing(Exception):
    pass


def py_of(b):
    m = re.search(r"python3 - <<'PY'\n(.*?)\nPY\n", b, re.S)
    return m


def inserter(name, line):
    """One line put right after the 'def <name>(...):' line of the converge source; the def must be there exactly once."""
    def go(src):
        pat = re.compile(r"^def " + re.escape(name) + r"\(.*\):[ \t]*$", re.M)
        if len(pat.findall(src)) != 1:
            raise MutantMissing(name)
        return pat.sub(lambda m: m.group(0) + "\n    " + line, src, count=1)
    return go


def mutated(b, fn):
    m = py_of(b)
    return b[:m.start(1)] + fn(m.group(1)) + b[m.end(1):]


def sub_calls(r, verb, name):
    return [c for c in r["calls"] if c["tool"] == "gcloud" and c["args"][:4] == ["pubsub", "subscriptions", verb, name]]


def dead_wait(sub, n, topic=DEAD):
    return (f"waiting for Google to apply the publisher grant on dead-letter topic {topic}: subscription {sub} was refused "
            f"(try {n} of {DEAD_TRIES}, next in 20 s)")


def waits_of(r):
    return [l for l in lines(r) if l.startswith("waiting for Google")]


def limit_of(mutate):
    return 120 if mutate else None


def s33(mutate=None):
    w = World()
    r = w.run(FULL, mutate=mutate, timeout=limit_of(mutate))
    own_in = sorted(k for k, p in w.state["policies"].items() for b in p.get("bindings", []) if OWN in b.get("members", []))
    idx = {}
    for i, c in enumerate(r["calls"]):
        if c["tool"] == "curl" and ":setIamPolicy" in c["url"] and "topics/" + DEAD + ":" in c["url"]:
            idx.setdefault("own", i) if OWN in (c["body"] or "") else None
            idx.setdefault("agent", i) if agent() in (c["body"] or "") else None
        if c["tool"] == "gcloud" and c["args"][:4] == ["pubsub", "subscriptions", "create", "worker-orders-poke"]:
            idx.setdefault("sub", i)
    ordered = "own" in idx and "sub" in idx and idx["own"] < idx["sub"] and ("agent" not in idx or idx["own"] < idx["agent"])
    cond = (r["rc"] == 0 and own_in == ["topics/" + DEAD] and ordered
            and has_line(r, "read back: 4 topics, 2 subscriptions, 7 grants match the manifest"))
    return cond, (r["rc"], own_in, idx, r["out"][-400:])


def s34(mutate=None):
    w = converged()
    r = w.run(FULL, mutate=mutate, timeout=limit_of(mutate))
    unchanged = [l for l in lines(r) if l.startswith("unchanged grant") and l.endswith("to " + OWN_NAME) and DEAD in l]
    cond = (r["rc"] == 0 and not writes(r) and r["outputs"].get("changed") == "false" and len(unchanged) == 1
            and not any("::warning::" in l and SA in l for l in lines(r)) and "0 not in the manifest" in r["out"])
    return cond, (r["rc"], unchanged, [wdesc(c) for c in writes(r)], r["out"][-400:])


def s35(mutate=None):
    w = World()
    w.state["dead_lag_each"] = 3
    w.save()
    r = w.run(FULL, mutate=mutate, timeout=limit_of(mutate))
    creates = sub_calls(r, "create", "worker-orders-poke")
    first = [l for l in lines(r) if GOOGLE_SENTENCE in l]
    cond = (r["rc"] == 0 and len(creates) == 4 and waits_of(r) == [dead_wait("worker-orders-poke", n) for n in (1, 2, 3)]
            and len(first) == 1)
    return cond, (r["rc"], len(creates), waits_of(r), len(first), r["out"][-400:])


def s36(mutate=None):
    # (a) refused for good: 7 calls, 6 waiting lines, the final message, the next subscription is never tried
    w = World()
    w.state["dead_lag_each"] = 10 ** 6
    w.save()
    r = w.run(FULL, mutate=mutate, timeout=limit_of(mutate))
    creates = sub_calls(r, "create", "worker-orders-poke")
    a = (r["rc"] == 1 and len(creates) == DEAD_TRIES and waits_of(r) == [dead_wait("worker-orders-poke", n) for n in range(1, 7)]
         and FINAL_MSG in r["out"] and r["outputs"].get("changed") == "true" and not sub_calls(r, "create", "orders-poke-dead-review"))
    # (b) two dead-letter subscriptions share the one budget of the run
    m = mf()
    m["subscriptions"][1]["dead_letter"] = {"topic": "order.created", "max_delivery_attempts": 5}
    w2 = World()
    w2.state["dead_lag_each"] = 4
    w2.save()
    r2 = w2.run(m, mutate=mutate, timeout=limit_of(mutate))
    c1, c2 = sub_calls(r2, "create", "worker-orders-poke"), sub_calls(r2, "create", "orders-poke-dead-review")
    # the second is refused 3 times only: the message must say the 7 are the total of the run
    total_msg = ("could not create subscription orders-poke-dead-review: Google still refuses its dead-letter topic order.created "
                 "after 7 tries in total in this run, 20 s apart (2 minutes).")
    b = r2["rc"] == 1 and len(c1) == 5 and len(c2) == 3 and total_msg in r2["out"]
    return a and b, ("a", r["rc"], len(creates), waits_of(r)[:2], r["out"][-300:], "b", r2["rc"], len(c1), len(c2), r2["out"][-300:])


def s37(mutate=None):
    m0 = mf()
    m0["subscriptions"][0].pop("dead_letter")
    w = World()
    r0 = w.run(m0)
    w.state["dead_lag_each"] = 1
    w.save()
    r = w.run(FULL, mutate=mutate, timeout=limit_of(mutate))
    ups = sub_calls(r, "update", "worker-orders-poke")
    flags = all(any(a.startswith("--dead-letter-topic=") for a in u["args"]) and any(a.startswith("--max-delivery-attempts=") for a in u["args"])
                for u in ups)
    cond = (r0["rc"] == 0 and r["rc"] == 0 and len(ups) == 2 and flags and OWN in policy_members(w, "topics/" + DEAD, PUB))
    return cond, (r0["rc"], r["rc"], len(ups), r["out"][-400:])


def refused_grant(code, manifest, topic, mutate):
    """A run whose policy write on `topic` is answered with `code`."""
    w = World()
    w.state["http"] = {"topics/" + topic + ":setIamPolicy": code}
    w.save()
    return w.run(manifest, mutate=mutate, timeout=limit_of(mutate))


def s38(mutate=None):
    r = refused_grant(403, FULL, DEAD, mutate)
    pw = [c for c in writes(r) if wdesc(c) == "policy topics/" + DEAD]
    cond = (r["rc"] == 1 and len(pw) == 1 and HAND_FIX in r["out"] and not any(wdesc(c).startswith("subscriptions") for c in writes(r)))
    bad = [] if cond else [("403", r["rc"], len(pw), r["out"][-500:])]
    # the account is also declared under publishers: still its own grant, so still the hand fix
    declared = mf()
    next(t for t in declared["topics"] if t["name"] == DEAD)["publishers"] = [OWN_SHORT]
    r = refused_grant(403, declared, DEAD, mutate)
    if not (r["rc"] == 1 and HAND_FIX in r["out"]):
        bad.append(("403, declared", r["rc"], r["out"][-500:]))
    # anything but a 403 is not a missing right: a re-run is the step, and no owner is asked
    for code in (409, 401, 500, 0):
        r = refused_grant(code, FULL, DEAD, mutate)
        if not (r["rc"] == 1 and f"(HTTP {code})" in r["out"] and "re-run to pick up" in r["out"] and "An owner can run" not in r["out"]):
            bad.append((code, r["rc"], r["out"][-500:]))
    # the own account on a topic that is no dead-letter topic is an ordinary publisher grant
    plain = mf()
    plain["topics"][0]["publishers"] = [OWN_SHORT]
    r = refused_grant(403, plain, plain["topics"][0]["name"], mutate)
    if not (r["rc"] == 1 and "(HTTP 403)" in r["out"] and "An owner can run" not in r["out"]):
        bad.append(("403, not a dead-letter topic", r["rc"], r["out"][-500:]))
    return not bad, bad


def s41(mutate=None):
    odd = "not-an-address"
    w = World()
    w.state["perm_project"] = PERMS + ["pubsub.topics.publish"]
    w.save()
    r = w.run(FULL, env={"SERVICE_ACCOUNT": odd}, mutate=mutate, timeout=limit_of(mutate))
    note = (f"::notice::service_account '{odd}' is not a service account address, so this run gives itself no roles/pubsub.publisher "
            f"on dead-letter topics. Google must already let it publish there.")
    m = mf()
    m["subscriptions"][0].pop("dead_letter")
    w2 = World()
    r2 = w2.run(m, env={"SERVICE_ACCOUNT": odd}, mutate=mutate, timeout=limit_of(mutate))
    cond = (r["rc"] == 0 and has_line(r, note) and OWN_NAME not in r["out"] and r2["rc"] == 0 and "is not a service account address" not in r2["out"])
    return cond, (r["rc"], r["out"][-400:], r2["rc"], r2["out"][-200:])


def s42(mutate=None):
    other = "prov@other-proj.iam.gserviceaccount.com"
    w = World()
    w.state["caller"] = other
    w.save()
    r = w.run(FULL, env={"SERVICE_ACCOUNT": other}, mutate=mutate, timeout=limit_of(mutate))
    cond = r["rc"] == 0 and f"serviceAccount:{other}" in policy_members(w, "topics/" + DEAD, PUB)
    return cond, (r["rc"], policy_members(w, "topics/" + DEAD, PUB), r["out"][-400:])


def tampered_runs(src, items):
    """exec the converge python with a plan that holds one extra, bad grant: rc, output and the writes made."""
    out = []
    for bad in items:
        w = converged()
        w.run(FULL, steps=(S_VALIDATE,))
        e = w.env({"DRY_RUN": "false"})
        old = dict(os.environ)
        os.environ.update(e)
        ns = {"__name__": "pubsub_under_test"}
        exec(compile(src, "converge", "exec"), ns)
        orig = ns["build_plan"]

        def with_bad(*a, _o=orig, _b=bad, **k):
            plan = _o(*a, **k)
            plan.append(dict(_b))
            return plan
        ns["build_plan"] = with_bad
        buf, rc = io.StringIO(), 0
        before = len((w.t / "stub" / "calls.log").read_text().splitlines()) if (w.t / "stub" / "calls.log").exists() else 0
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                try:
                    ns["main"]()
                except SystemExit as x:
                    rc = x.code or 0
        finally:
            os.environ.clear()
            os.environ.update(old)
        log = [json.loads(l) for l in (w.t / "stub" / "calls.log").read_text().splitlines()][before:] if (w.t / "stub" / "calls.log").exists() else []
        out.append((bad, rc, buf.getvalue(), [wdesc(c) for c in log if is_write(c)]))
    return out


def s43(mutate=None):
    src = exec_source()
    if src is None:
        return False, "no inline python"
    if mutate:
        src = mutate(src)

    def item(kind, name, role):
        return {"kind": "grant", "action": "grant", "resource": (kind, name), "role": role, "member": OWN, "who": OWN_NAME,
                "text": "would grant bad", "name": "bad"}
    items = [item("topic", "order.created", PUB), item("topic", DEAD, SUB), item("subscription", "worker-orders-poke", PUB)]
    res = tampered_runs(src, items)
    cond = all(rc == 1 and f"refusing to grant {b['role']} to {OWN}: not in the closed list" in text and not wr for b, rc, text, wr in res)
    return cond, [(b["resource"], b["role"], rc, text[-200:], wr) for b, rc, text, wr in res]


def s44(mutate=None):
    m = mf()
    m["topics"][1]["publishers"] = ["pubsub-provisioner"]
    w = World()
    r = w.run(m, mutate=mutate, timeout=limit_of(mutate))
    mine = [l for l in lines(r) if l == f"granted {PUB} on topic {DEAD} to pubsub-provisioner"]
    members = policy_members(w, "topics/" + DEAD, PUB)
    r2 = w.run(m, mutate=mutate, timeout=limit_of(mutate))
    cond = (r["rc"] == 0 and len(mine) == 1 and OWN_NAME not in r["out"] and members == sorted([OWN, f"serviceAccount:{agent()}"])
            and r2["rc"] == 0 and not writes(r2) and not any("::warning::" in l and SA in l for l in lines(r2)))
    return cond, (r["rc"], mine, members, r2["rc"], [wdesc(c) for c in writes(r2)], r["out"][-300:])


def s45(mutate=None):
    # (a) a dead-letter create fails with another text: one call, today's message
    w = World()
    w.state["deny_text"] = "ERROR: (gcloud.pubsub.subscriptions.create) INVALID_ARGUMENT: the request is invalid"
    w.save()
    ra = w.run(FULL, mutate=mutate, timeout=limit_of(mutate))
    a = (ra["rc"] == 1 and len(sub_calls(ra, "create", "worker-orders-poke")) == 1 and not waits_of(ra)
         and "could not create subscription worker-orders-poke." in ra["out"])
    # (b) no dead letter on the subscription, Google's dead-letter sentence anyway: one call
    m = mf()
    m["subscriptions"][0].pop("dead_letter")
    w = World()
    w.state["fail"] = {"pubsub subscriptions create worker-orders-poke": {
        "stderr": f"ERROR: Failed to create subscription [x]: Principal initiating the request {GOOGLE_SENTENCE} (or the topic may not exist).", "rc": 1}}
    w.save()
    rb = w.run(m, mutate=mutate, timeout=limit_of(mutate))
    b = (rb["rc"] == 1 and len(sub_calls(rb, "create", "worker-orders-poke")) == 1 and not waits_of(rb)
         and "could not create subscription worker-orders-poke." in rb["out"])
    # (c) the login is not an address and Google refuses: one call
    w = World()
    rc_ = w.run(FULL, env={"SERVICE_ACCOUNT": "not-an-address"}, mutate=mutate, timeout=limit_of(mutate))
    c = (rc_["rc"] == 1 and len(sub_calls(rc_, "create", "worker-orders-poke")) == 1 and not waits_of(rc_)
         and "could not create subscription worker-orders-poke." in rc_["out"])
    return a and b and c, (a, ra["out"][-200:], b, rb["out"][-200:], c, rc_["out"][-200:])


def s46(mutate=None):
    """Two accounts run the workflow on one project: the second is told the first's grant may be another run's."""
    other = "prov-b@" + PROJECT + ".iam.gserviceaccount.com"
    w = converged()
    mk_policy(w, "topics/order.created", PUB, policy_members(w, "topics/order.created", PUB) + ["serviceAccount:stray@other.iam.gserviceaccount.com"])
    w.save()
    r = w.run(FULL, env={"SERVICE_ACCOUNT": other}, dry=True, mutate=mutate, timeout=limit_of(mutate))
    hint = "It may be another account that runs this workflow: if that account still runs it, keep the grant. Otherwise remove it by hand."
    on_dead = [l for l in lines(r) if l.startswith("::warning::topic " + DEAD) and OWN in l]
    off_dead = [l for l in lines(r) if l.startswith("::warning::topic order.created") and "stray@" in l]
    cond = (r["rc"] == 0 and len(on_dead) == 1 and on_dead[0].endswith(hint) and len(off_dead) == 1
            and off_dead[0].endswith("It is left as it is: remove it by hand.") and "2 not in the manifest" in r["out"])
    return cond, (r["rc"], on_dead, off_dead, r["out"][-400:])


def is_perm_parity(page, head, code_perms, perms=PERMS):
    """The page's grants table names the own account, the workflow header names it, and the 12 permissions agree (no publish)."""
    row = any(l.startswith("|") and "dead_letter.topic" in l and "own account" in l for l in page.splitlines())
    blk = re.search(r"## Required IAM.*?```text\n(.*?)```", page, re.S)
    listed = blk.group(1).split() if blk else []
    return (row and "own account" in head and len(listed) == 12 and set(listed) == set(code_perms) == set(perms)
            and "pubsub.topics.publish" not in listed)


def s40(mutate=None):
    page = DOC_PAGE.read_text()
    head = "\n".join((ROOT / ".github" / "workflows" / WORKFLOW).read_text().splitlines()[:25])
    src = exec_source() or ""
    m = re.search(r"PROJECT_PERMS = \[(.*?)\]", src, re.S)
    code = re.findall(r'"([a-z.A-Z]+)"', m.group(1)) if m else []
    return is_perm_parity(page, head, code), (len(code), "own account" in head)


def limit_case():
    big = {"version": 1,
           "topics": [{"name": f"t{i:02d}", "publishers": ["api-run"]} for i in range(25)],
           "subscriptions": [{"name": f"s{i:02d}", "topic": f"t{i:02d}", "pull": {"subscribers": ["worker-run"]},
                              "dead_letter": {"topic": f"t{(i + 1) % 25:02d}", "max_delivery_attempts": 5}} for i in range(25)]}
    w = World()
    r = w.run(big)
    n_g = len([c for c in r["calls"] if c["tool"] == "gcloud"])
    n_c = len([c for c in r["calls"] if c["tool"] == "curl"])
    waits = 6 * 21 * 20
    extra = 6 * 21
    dead_wait_s = 6 * 20 + 6 * 3
    total = waits + n_g * 3 + n_c + extra + dead_wait_s
    limit = JOB["timeout-minutes"]
    page = DOC_PAGE.read_text()
    tail = page.split(f"`timeout-minutes` is {limit}")[1][:1200] if f"`timeout-minutes` is {limit}" in page else ""
    old_style = waits + n_g * 3 + n_c + extra + 21 * 20 + 21 * 3          # 22 tries of 20 s would not fit the token
    states = (str(total) in page or f"{total:,}" in page or f"{total // 60} min" in page)
    cond = (r["rc"] == 0 and n_g > 100 and total <= 3600 and total + 180 <= limit * 60 and total + 180 > 3600 and old_style > 3600
            and states and "HTTP 401" in page and "cut off" in tail and "re-run" in tail)
    check("39: the job limit and the token hold the worst case (25 + 25, every subscription dead-letters): "
          f"{n_g} gcloud calls at 3 s, {n_c + extra} REST calls at 1 s, six member waits, six dead-letter waits = {total} s of 3600; "
          f"with the set-up {total + 180} s against timeout-minutes {limit}", cond,
          (r["rc"], n_g, n_c, total, limit, states, "HTTP 401" in page, r["out"][-300:]))


def dead_letter_cases():
    def case(name, scenario):
        try:
            cond, detail = scenario()
        except MutantMissing as e:
            cond, detail = False, f"missing {e}"
        except Exception:
            import traceback
            cond, detail = False, traceback.format_exc()[-500:]
        check(name, cond, detail)
    case("33: empty project with a dead_letter converges under Google's rule", s33)
    case("34: second run writes nothing and does not warn about itself", s34)
    case("35: refused three times, then accepted", s35)
    case("36: one budget of 7 tries for the whole run", s36)
    case("37: an update that sets a dead letter gets the grant and the wait", s37)
    case("38: Google refuses the own grant: stop with the hand fix", s38)
    try:
        limit_case()
    except Exception:
        import traceback
        check("39: the job limit and the token hold the worst case", False, traceback.format_exc()[-500:])
    case("40: the page, the header and the code name the same grants and the same 12 permissions", s40)
    case("41: a login that is not an account address: notice, no grant, no stop", s41)
    case("42: a provisioner of another project is granted as given", s42)
    case("43: the own account is refused anywhere else", s43)
    case("44: the provisioner listed under publishers is one grant, not two", s44)
    case("45: nothing else is retried", s45)
    case("46: another account's grant on a dead-letter topic is not to be removed unasked", s46)
    # the parity check can fail: a page without the row, a 13th permission
    good_page = ("| `roles/pubsub.publisher` | a topic named by a `dead_letter.topic` | this workflow's own account |\n"
                 "## Required IAM\n```text\n" + "\n".join(PERMS) + "\n```\n")
    check("40: self-test: the parity check passes a page that is right", is_perm_parity(good_page, "its own account", PERMS))
    check("40: self-test: a page without the own-account row fails it", not is_perm_parity(good_page.split("\n", 1)[1], "its own account", PERMS))
    check("40: self-test: a 13th permission fails it", not is_perm_parity(good_page.replace("## Required IAM\n```text\n", "## Required IAM\n```text\npubsub.topics.publish\n"), "its own account", PERMS))


# Each mutant puts one line into the converge python and runs the scenarios that must now fail. A target that is not
# in the workflow yet is one FAIL line, and the rest of the suite goes on.
MUTANTS = [
    ("A: own_member returns None", [("own_member", "return None")], [s33, s34]),
    ("B: sets_dead returns None", [("sets_dead", "return None")], [s35]),
    ("C: a budget of tries per write", [("gcloud_write", 'STATE["dead_tries"] = 0')], [s36]),
    ("D: sets_dead ignores an update", [("sets_dead", 'if it["action"] != "create": return None')], [s37]),
    ("E: write_grant skips the own account", [("write_grant", 'if it["member"] == own_member(): return')], [s38]),
    ("F: own_member takes any text", [("own_member", 'return "serviceAccount:" + SERVICE_ACCOUNT')], [s41, s45]),
    ("G: own_member rebuilt with gcp_project", [("own_member", 'return "serviceAccount:" + SERVICE_ACCOUNT.split("@")[0] + "@" + PROJECT + ".iam.gserviceaccount.com"')], [s42]),
    ("H: the closed list also allows the own account", [("check_plan", "allowed = set(allowed) | {own_member()}"), ("own_member", "pass")], [s43]),
    ("I: with_own adds the account twice", [("with_own", "return wanted + [own]")], [s44]),
    ("J: dead_refused is always true", [("dead_refused", "return True")], [s45]),
    ("K: sets_dead is always the dead-letter topic", [("sets_dead", 'return "orders.poke.dead"')], [s45]),
]


def mutation_cases():
    src = exec_source()
    seen = len(FORBIDDEN_SEEN)
    for label, edits, scenarios in MUTANTS:
        try:
            if src is None:
                raise MutantMissing("the converge python")
            for name, _ in edits:
                inserter(name, "pass")(src)
        except MutantMissing as e:
            check(f"mutation target missing: {e.args[0]} (mutant {label})", False, "the def line is not in the converge step exactly once")
            continue

        def mutate(s, _e=edits):
            for name, line in _e:
                s = inserter(name, line)(s)
            return s
        try:
            held = []
            for sc in scenarios:
                try:
                    cond, detail = sc(mutate=mutate)
                except subprocess.TimeoutExpired:
                    cond, detail = False, "timed out"
                held.append(cond)
            check(f"mutation caught: {label}", not all(held), f"the scenarios still pass with the mutant: {[s.__name__ for s in scenarios]}")
        except Exception:
            import traceback
            check(f"mutation caught: {label}", False, "the mutant scenario crashed: " + traceback.format_exc()[-400:])
    del FORBIDDEN_SEEN[seen:]


def main():
    wiring()
    for fn in (empty_cases, doc_example, validation_cases, closed_list_cases, policy_cases, permission_cases, read_cases,
               fixed_cases, clear_cases, wait_cases, readback_cases, signer_cases, cut_read_cases, grant_edge_cases,
               listing_cases, message_cases, secret_cases, input_cases, fix_cases, dead_letter_cases, mutation_cases):
        try:
            fn()
        except (SystemExit, Exception) as e:
            import traceback
            check(fn.__name__, False, traceback.format_exc()[-700:])
    check("9: no scenario called a delete, a publish, a pull, a project-level policy write or anything else outside the list",
          not FORBIDDEN_SEEN, FORBIDDEN_SEEN[:3])
    print(f"bootstrap_pubsub: {RAN} checks, {len(FAILURES)} failed")
    if RAN == 0:
        return 1
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
