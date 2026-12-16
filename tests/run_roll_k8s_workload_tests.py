#!/usr/bin/env python3
"""Behaviour tests for the Kubernetes rollout step: the coming composite action
`actions/roll-k8s-workload` (scripts validate.sh, roll-kubectl.sh, roll-helm.sh, lib.sh).

Specs, in order of authority: plans/2026-12-15-gke-rollout-wait.md Part 1, then Part 3 sections 0, 2
and 3 (env names, message fragments, the exact health tests), then Part 2 sections 2.7, 4.2-4.11 and
5.0-5.1. The user-facing spec is docs/roll-k8s-workload.md; case comments cite it by heading.

Which body runs: while `actions/roll-k8s-workload/action.yml` is absent, TODAY's inline "Roll workload
(kubectl|helm)" step of deploy-gke-service.yml (red by behaviour, not by a missing file). Once the
action exists, its scripts run BY PATH (under `bash -c` they cannot find `lib.sh`), the way the
composite step's own `exec bash "$GITHUB_ACTION_PATH/<script>"` line does. Cases 12-13 always read the
four workflow files. A case that cannot run before the action exists FAILS with a reason, never skips.

No cluster is contacted. `kubectl`, `helm`, `timeout`, `sleep` and `date` are stubs on PATH:
  - `kubectl` and `helm` log every call (arguments, clock, size of the output so far) to a calls file
    and answer from a small WORLD (the Deployment, the Helm revisions) that their own change commands
    mutate, so a case does not depend on how many reads a script makes. `patch --type=json` applies
    the JSON patch for real, `test` ops included, so a wrong or stale test is rejected like the server.
  - the clock is fake: `date +%s` reads a file, `sleep N` and a failing `rollout status` (which advances
    it by its `--timeout`) move it. The scripts may use only these two (not $SECONDS/$EPOCHSECONDS).
The stub machinery has its own self-checks (SELF) that pass with no action present.

Needs bash >= 4.4 (macOS /bin/bash is 3.2: the runner refuses it). Run under Docker, e.g.
  docker run --rm --init -v "$PWD":/w -w /w rkw-d1:local python3 tests/run_roll_k8s_workload_tests.py

Usage:  python3 tests/run_roll_k8s_workload_tests.py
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from action_steps import job_steps  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
# RKW_ACTION_DIR is only for checking this harness against a throwaway reference script (the builder's
# .scratch/ notes say how); CI never sets it.
ACTION = Path(os.environ.get("RKW_ACTION_DIR") or ROOT / "actions" / "roll-k8s-workload")
WORKFLOWS = ["deploy-gke-service", "promote-image", "deploy-cluster-keyed", "rollback-service"]
INLINE = {  # today's step names, per workflow (plan 5.1): (workflow, job, kubectl step, helm step)
    "deploy-gke-service": ("deploy", "Roll workload (kubectl)", "Roll workload (helm)"),
    "deploy-cluster-keyed": ("deploy", "Roll workload (kubectl)", "Roll workload (helm)"),
    "promote-image": ("promote", "Roll GKE (kubectl)", "Roll GKE (helm)"),
    "rollback-service": ("rollback", "Roll GKE (kubectl)", "Roll GKE (helm)"),
}
SCRIPT = {"validate": "validate.sh", "kubectl": "roll-kubectl.sh", "helm": "roll-helm.sh"}
ALL_STATES = ["rolled-out", "unchanged", "no-replicas", "cron-updated", "not-waited", "dry-run",
              "superseded", "failed", "paused", "unverified", "undone", "undo-unsettled",
              "undo-failed", "refused"]
T0 = 1_000_000_000  # the fake clock's first reading
ACTION_PRESENT = (ACTION / "action.yml").exists()

CHECKS = 0
RUNS = 0
FAILURES = []
STATES_SEEN = set()

# ------------------------------------------------------------------------------------------------
# Argument parsing, shared by the stubs (pasted into them) and by the assertions.
# ------------------------------------------------------------------------------------------------
PARSE_SRC = r'''
VALUE_FLAGS = {"-n", "--namespace", "-o", "--output", "-p", "--patch", "--type", "-l", "--selector",
               "--timeout", "--field-selector", "--sort-by", "--context", "--kubeconfig",
               "--request-timeout", "--chunk-size", "-c", "--container", "--limit", "--max",
               "--kube-context", "--kube-apiserver", "--kube-token", "--kube-as-user",
               "--kube-as-group", "--kube-ca-file", "--kube-tls-server-name", "--values", "-f",
               "--set", "--set-string", "--version", "--revision", "--description"}


def parse(args):
    pos, flags, i = [], {}, 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and "=" in a:
            k, v = a.split("=", 1)
            flags[k] = v
        elif a in VALUE_FLAGS and i + 1 < len(args):
            flags[a] = args[i + 1]
            i += 1
        elif a.startswith("-") and len(a) > 1:
            flags[a] = True
        else:
            pos.append(a)
        i += 1
    return pos, flags


def kind_of(word):
    k = word.split("/")[0].lower().split(".")[0]
    return {"deployments": "deployment", "deploy": "deployment", "replicasets": "rs",
            "replicaset": "rs", "pods": "pod", "po": "pod", "events": "event", "ev": "event",
            "cronjobs": "cronjob", "cj": "cronjob"}.get(k, k)
'''
exec(PARSE_SRC)  # defines parse(), kind_of() for the assertions

PRELUDE = '''#!/usr/bin/env python3
import json, os, subprocess, sys
D = os.environ["STUB_DIR"]
''' + PARSE_SRC + r'''

def _p(n):
    return os.path.join(D, n)


def jl(n, default=None):
    return json.load(open(_p(n))) if os.path.exists(_p(n)) else default


def jw(n, o):
    json.dump(o, open(_p(n), "w"))


def clock():
    return int(open(_p("clock")).read())


def set_clock(v):
    open(_p("clock"), "w").write(str(int(v)))


def counter(name, inc=True):
    c = jl("counters.json", {})
    if inc:
        c[name] = c.get(name, 0) + 1
        jw("counters.json", c)
    return c.get(name, 0)


def phase():
    return open(_p("phase")).read() if os.path.exists(_p("phase")) else "before"


def log(cmd, args):
    out = os.environ.get("STUB_OUT", "")
    size = os.path.getsize(out) if out and os.path.exists(out) else 0
    with open(_p("calls.jsonl"), "a") as f:
        f.write(json.dumps({"cmd": cmd, "args": args, "clock": clock(), "out_size": size}) + "\\n")


def unhandled(msg):
    open(_p("unhandled.txt"), "a").write(msg + "\\n")
    sys.stderr.write("stub: unhandled " + msg + "\\n")
    sys.exit(2)
'''.replace("\\\\n", "\\n")

JSONPATCH_SRC = r'''
def _tok(path):
    return [t.replace("~1", "/").replace("~0", "~") for t in path.split("/")[1:]]


def _walk(doc, toks):
    for t in toks:
        doc = doc[int(t)] if isinstance(doc, list) else doc[t]
    return doc


def apply_patch(doc, ops):
    doc = json.loads(json.dumps(doc))
    for op in ops:
        toks = _tok(op["path"])
        if op["op"] == "test":
            try:
                got = _walk(doc, toks)
            except (KeyError, IndexError, ValueError):
                raise ValueError("testing value %s failed: path missing" % op["path"])
            if got != op["value"]:
                raise ValueError("testing value %s failed: test failed" % op["path"])
            continue
        parent = _walk(doc, toks[:-1])
        last = toks[-1]
        if isinstance(parent, list):
            if op["op"] == "add":
                parent.append(op["value"]) if last == "-" else parent.insert(int(last), op["value"])
            elif op["op"] == "replace":
                parent[int(last)] = op["value"]
            elif op["op"] == "remove":
                del parent[int(last)]
            else:
                raise ValueError("unsupported op " + op["op"])
        else:
            if op["op"] in ("add", "replace"):
                if op["op"] == "replace" and last not in parent:
                    raise ValueError("replace of a missing path " + op["path"])
                parent[last] = op["value"]
            elif op["op"] == "remove":
                del parent[last]
            else:
                raise ValueError("unsupported op " + op["op"])
    return doc
'''

KUBECTL_STUB = PRELUDE + JSONPATCH_SRC + r'''
import re
args = sys.argv[1:]
log("kubectl", args)
cfg = jl("cfg.json", {})
pos, flags = parse(args)
fmt = flags.get("-o") or flags.get("--output")
dry = bool(flags.get("--dry-run"))
verb = pos[0] if pos else ""


def render(dep):
    d = json.loads(json.dumps(dep))
    st = cfg.get("status_by_phase", {}).get(phase(), {})
    if phase() == "changed" and cfg.get("changed_seq"):  # the status changes from read to read
        seq = cfg["changed_seq"]
        st = seq[min(counter("get_changed"), len(seq)) - 1]
    st = json.dumps(st)
    d["status"] = json.loads(st.replace('"@gen"', str(d["metadata"]["generation"])))
    d["status"].setdefault("conditions", []).extend(cfg.get("extra_conditions", []))
    return d


def conts(obj):
    spec = obj["spec"]["template"]["spec"] if "template" in obj["spec"] else \
        obj["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    return spec


def emit(obj):
    print(json.dumps(obj))


def name_of(p):
    return p.split("/", 1)[1] if "/" in p else (pos[2] if len(pos) > 2 else "")


if verb == "get":
    kind = kind_of(pos[1]) if len(pos) > 1 else ""
    if kind == "deployment":
        if cfg.get("dep_missing"):
            sys.stderr.write('Error from server (NotFound): deployments.apps "x" not found\n')
            sys.exit(1)
        f = cfg.get("get_fail")
        if f and (f["when"] == "always" or (f["when"] == "before_change" and phase() == "before")
                  or (f["when"] == "after_status" and counter("status_wait", False) > 0)
                  or (f["when"] == "after_patch" and counter("patch", False) > 0)):
            counter("get_failed")
            sys.stderr.write("Error from server: etcdserver: request timed out\n")
            sys.exit(1)
        counter("get_dep")
        emit(render(jl("dep.json")))
    elif kind == "cronjob":
        obj = jl("cron.json")
        if cfg.get("cron_get_image"):  # somebody else replaced the image after this run's change
            next(c for c in conts(obj)["containers"] if c["name"] == cfg["svc"])["image"] = cfg["cron_get_image"]
        emit(obj)
    elif kind in ("rs", "pod", "event"):
        if cfg.get("diag_fail"):
            sys.stderr.write('Error from server (Forbidden): %s is forbidden\n' % kind)
            sys.exit(1)
        emit({"apiVersion": "v1", "kind": "List", "items": cfg.get(kind, [])})
    else:
        unhandled("get " + " ".join(args))
elif verb == "set" and len(pos) > 2 and pos[1] in ("image", "env"):
    kind = kind_of(pos[2])
    obj = jl("cron.json") if kind == "cronjob" else jl("dep.json")
    spec = conts(obj)
    changed = False
    if pos[1] == "image":
        if cfg.get("set_image_err"):
            sys.stderr.write(cfg["set_image_err"] + "\n")
            sys.exit(1)
        for pair in pos[3:]:
            c, img = pair.split("=", 1)
            img = cfg.get("rewrite", {}).get(img, img)
            for cont in spec.get("containers", []) + spec.get("initContainers", []):
                if cont["name"] == c and cont["image"] != img:
                    cont["image"] = img
                    changed = True
        bump = cfg.get("set_image_bump", 1)
    else:
        if cfg.get("set_env_rc") and not cfg.get("set_env_applies"):
            sys.stderr.write("error: the server could not set env\n")
            sys.exit(cfg["set_env_rc"])
        for pair in pos[3:]:
            k, v = pair.split("=", 1)
            for cont in spec.get("containers", []) + spec.get("initContainers", []):
                env = cont.setdefault("env", [])
                for e in env:
                    if e["name"] == k:
                        if e.get("value") != v or "valueFrom" in e:
                            e.pop("valueFrom", None)
                            e["value"] = v
                            changed = True
                        break
                else:
                    env.append({"name": k, "value": v})
                    changed = True
        bump = cfg.get("set_env_bump", 1)
    if changed and not dry:
        if kind != "cronjob":
            obj["metadata"]["generation"] += bump
            open(_p("phase"), "w").write("changed")
        jw("cron.json" if kind == "cronjob" else "dep.json", obj)
    if cfg.get("set_env_rc") and pos[1] == "env":
        sys.stderr.write("error: the server answered after applying the change\n")
        sys.exit(cfg["set_env_rc"])
    if changed:
        if fmt == "json":
            emit(render(obj) if kind != "cronjob" else obj)
        else:
            print("%s/%s %s updated" % (kind, name_of(pos[2]), pos[1]))
elif verb == "patch":
    n = counter("patch")
    seq = cfg.get("patch", ["ok"])
    e = seq[min(n, len(seq)) - 1]
    obj = jl("dep.json")
    if isinstance(e, dict) and "reject_after_change" in e:
        for cont in conts(obj)["containers"]:
            if cont["name"] == cfg.get("svc"):
                cont["image"] = e["reject_after_change"]["image"]
        obj["metadata"]["generation"] += 1
        jw("dep.json", obj)
        sys.stderr.write("error: testing value /spec/template/spec/containers/0/image failed: test failed\n")
        sys.exit(1)
    if e == "reject":
        sys.stderr.write(cfg.get("patch_err",
                                 "Error from server (InternalError): the server could not apply the patch") + "\n")
        sys.exit(1)
    body = flags.get("-p") or flags.get("--patch")
    if e == "apply_then_fail":  # the server applied the patch, the client got an error
        new = apply_patch(obj, json.loads(body))
        new["metadata"]["generation"] += 1
        jw("dep.json", new)
        counter("patch_ok")
        open(_p("phase"), "w").write("patched")
        sys.stderr.write("error: unexpected EOF while reading the response\n")
        sys.exit(1)
    try:
        ops = json.loads(body)
        new = apply_patch(obj, ops)
    except ValueError as ex:
        sys.stderr.write("error: %s\n" % ex)
        sys.exit(1)
    counter("patch_ok")
    new["metadata"]["generation"] += 1
    jw("dep.json", new)
    open(_p("phase"), "w").write("patched")
    emit(render(new)) if fmt == "json" else print("deployment.apps/x patched")
elif verb == "annotate":
    if cfg.get("annotate_err"):
        sys.stderr.write(cfg["annotate_err"] + "\n")
        sys.exit(1)
    obj =jl("cron.json") if kind_of(pos[1]) == "cronjob" else jl("dep.json")
    for kv in pos[2:]:
        if "=" in kv and not dry:
            k, v = kv.split("=", 1)
            obj["metadata"].setdefault("annotations", {})[k] = v
    if kind_of(pos[1]) != "cronjob":
        jw("dep.json", obj)
    print("%s annotated" % pos[1])
elif verb == "rollout" and len(pos) > 1 and pos[1] == "status":
    key = "settle" if counter("patch_ok", False) > 0 else "wait"
    n = counter("status_" + key)
    if key == "wait" and n == 1 and cfg.get("on_status"):
        obj = jl("dep.json")
        for cont in conts(obj)["containers"]:
            if cont["name"] == cfg.get("svc"):
                cont["image"] = cfg["on_status"]["image"]
        obj["metadata"]["generation"] += 1
        jw("dep.json", obj)
    seq = cfg.get("status", {}).get(key) or [{"rc": 0}]
    e = seq[min(n, len(seq)) - 1]
    secs = flags.get("--timeout")
    m = re.match(r"^(\d+)s?$", str(secs)) if secs else None
    secs = int(m.group(1)) if m else 0
    at = e.get("healthy_at")  # the rollout is complete from this second on: a call that reaches it passes
    if at is not None and clock() + secs >= at:
        set_clock(max(clock(), at))
        print('deployment "x" successfully rolled out')
        sys.exit(0)
    adv = e.get("advance")
    set_clock(clock() + (secs if adv == "timeout" else int(adv or 0)))
    if e.get("rc", 0) == 0:
        print('deployment "x" successfully rolled out')
    else:
        sys.stderr.write(e.get("out", "error: timed out waiting for the condition") + "\n")
    sys.exit(e.get("rc", 0))
elif verb in ("describe", "auth", "version", "config", "api-resources", "logs"):
    open(_p("forbidden-or-extra.txt"), "a").write(" ".join(args) + "\n")
    print("")
else:
    unhandled(" ".join(args))
'''

HELM_STUB = PRELUDE + r'''
args = sys.argv[1:]
log("helm", args)
cfg = jl("cfg.json", {})
pos, flags = parse(args)
verb = pos[0] if pos else ""
revs = jl("revs.json", [])
fmt = flags.get("-o") or flags.get("--output")
if verb == "history":
    n = counter("history")
    if cfg.get("hist_advance"):  # a slow API: every history call takes this many seconds
        set_clock(clock() + cfg["hist_advance"])
    h = cfg.get("hist_fail")
    up = counter("upgrade", False) > 0
    if h and (h["when"] == "always" or (h["when"] == "after_upgrade" and up)):
        sys.stderr.write(h["text"] + "\n")
        sys.exit(1)
    if not revs:
        sys.stderr.write("Error: release: not found\n")
        sys.exit(1)
    print(json.dumps([{"revision": r["revision"], "updated": "2026-12-15T10:00:00Z",
                       "status": r["status"], "chart": "app-1.0.0", "app_version": "1",
                       "description": "x"} for r in revs]))
elif verb == "upgrade":
    n = counter("upgrade")
    seq = cfg.get("upgrade", [{"rc": 0, "rev": "deployed"}])
    e = seq[min(n, len(seq)) - 1]
    if e.get("rev") and "--dry-run" not in args:
        new = (max([r["revision"] for r in revs]) if revs else 0) + 1
        if e["rev"] == "deployed":
            for r in revs:
                if r["status"] == "deployed":
                    r["status"] = "superseded"
        revs.append({"revision": new, "status": e["rev"]})
        if e.get("concurrent"):
            for r in revs:
                if r["status"] == "deployed":
                    r["status"] = "superseded"
            revs.append({"revision": new + 1, "status": "deployed"})
        jw("revs.json", revs)
    if e.get("rc", 0) == 0:
        if "--dry-run" in args and cfg.get("dry_stdout"):
            print(cfg["dry_stdout"])
        print('Release "x" has been upgraded. Happy Helming!')
    else:
        sys.stderr.write(e.get("err", "Error: UPGRADE FAILED: timed out waiting for the condition") + "\n")
    sys.exit(e.get("rc", 0))
elif verb == "status":
    counter("status")
    cur = revs[-1] if revs else {"revision": 0, "status": "unknown"}
    if fmt == "json":
        print(json.dumps({"name": pos[1], "version": cur["revision"],
                          "info": {"status": cur["status"], "notes": "NOTES: password=S3CRET-HELM-NOTES"}}))
    else:
        print("NAME: x\nSTATUS: %s\nNOTES:\npassword=S3CRET-HELM-NOTES" % cur["status"])
elif verb == "rollback":
    print("Rollback was a success! Happy Helming!")
else:
    unhandled(" ".join(args))
'''

TIMEOUT_STUB = PRELUDE + r'''
args = sys.argv[1:]
log("timeout", args)
cfg = jl("cfg.json", {})
i = 0
while i < len(args) and args[i].startswith("-"):
    i += 2 if args[i] in ("-s", "-k", "--signal", "--kill-after") else 1
cmd = args[i + 1:]
rc = subprocess.call(cmd)
sys.exit(cfg.get("timeout_rc", rc))
'''

SLEEP_STUB = PRELUDE + r'''
args = sys.argv[1:]
log("sleep", args)
secs = int(float(str(args[0]).rstrip("smh") or 0)) if args else 0
set_clock(clock() + secs)
'''

DATE_STUB = PRELUDE + r'''
args = sys.argv[1:]
if [a for a in args if a != "-u"] == ["+%s"]:
    print(clock())
else:
    os.execv(os.environ["REAL_DATE"], [os.environ["REAL_DATE"]] + args)
'''


# ------------------------------------------------------------------------------------------------
# Fixtures: a Deployment, statuses, a CronJob.
# ------------------------------------------------------------------------------------------------
def deployment(svc="api", image="reg/api:v1", replicas=3, app_old=None, paused=False, pad=0):
    env_side = [{"name": "APP_VERSION", "value": app_old}] if app_old is not None else []
    env_svc = [{"name": "FOO", "value": "1"}] + env_side
    return {
        "apiVersion": "apps/v1", "kind": "Deployment",
        "metadata": {"name": svc, "namespace": "prod", "generation": 7,
                     "annotations": {"pad": "x" * pad} if pad else {}},
        "spec": {"replicas": replicas, "paused": paused,
                 "selector": {"matchLabels": {"app": svc}},
                 "template": {"spec": {
                     # the named container is NOT first: a script that patches containers/0 is wrong
                     "containers": [{"name": "sidecar", "image": "side:1", "env": list(env_side)},
                                    {"name": svc, "image": image, "env": env_svc}],
                     "initContainers": [{"name": "init", "image": "init:1",
                                         "env": [{"name": "FOO", "value": "1"}]}]}}},
    }


def cronjob(svc="api", image="reg/api:v1"):
    return {"apiVersion": "batch/v1", "kind": "CronJob",
            "metadata": {"name": svc, "namespace": "prod", "annotations": {}},
            "spec": {"jobTemplate": {"spec": {"template": {"spec": {"containers": [
                {"name": "sidecar", "image": "side:1"}, {"name": svc, "image": image}]}}}}}}


def _conds(avail=("True", "MinimumReplicasAvailable"), prog=("True", "NewReplicaSetAvailable"),
           pmsg='ReplicaSet "api-2" has successfully progressed.'):
    return [{"type": "Available", "status": avail[0], "reason": avail[1],
             "message": "Deployment availability"},
            {"type": "Progressing", "status": prog[0], "reason": prog[1], "message": pmsg}]


def status(mode, rep=3):
    """A Deployment status; "@gen" becomes the object's current generation when it is read."""
    s = {"observedGeneration": "@gen", "replicas": rep, "updatedReplicas": rep,
         "readyReplicas": rep, "availableReplicas": rep}
    dl = ("False", "ProgressDeadlineExceeded")
    msg = 'ReplicaSet "api-2" has timed out progressing. DEADLINE-OK'
    if mode == "good":
        s["conditions"] = _conds()
    elif mode == "bad":  # a rollout under way: new pods not up, old pods serve
        s.update(replicas=rep + 1, updatedReplicas=1, readyReplicas=rep, availableReplicas=rep)
        s["conditions"] = _conds(prog=("True", "ReplicaSetUpdated"), pmsg="progressing")
    elif mode == "bad_deadline":  # the same, and the controller gave up
        s.update(replicas=rep + 1, updatedReplicas=1, readyReplicas=rep, availableReplicas=rep)
        s["conditions"] = _conds(prog=dl, pmsg=msg)
    elif mode == "not_ready":  # already failing before the run: 1 of rep ready
        s.update(readyReplicas=1, availableReplicas=1)
        s["conditions"] = _conds(avail=("False", "MinimumReplicasUnavailable"),
                                 prog=("True", "ReplicaSetUpdated"), pmsg="progressing")
    elif mode == "deadline_complete":  # counts complete, but a missed deadline is on the object
        s["conditions"] = _conds(prog=dl, pmsg=msg)
    elif mode == "unavail_ok":  # one unavailable pod, Available true (P3 section 3 item 3: healthy)
        s.update(readyReplicas=rep - 1, availableReplicas=rep - 1, unavailableReplicas=1)
        s["conditions"] = _conds()
    elif mode == "scaling":  # a scale-up under way: spec.replicas is above the status counts
        s["conditions"] = _conds()
    else:
        raise ValueError(mode)
    return s


# ------------------------------------------------------------------------------------------------
# Check bookkeeping and the result object.
# ------------------------------------------------------------------------------------------------
def ck(label, ok, detail=""):
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILURES.append(label)
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f"  -- {detail}"))
    return ok


def norm(text):
    """Message text compared without markdown marks, case or runs of blanks."""
    return re.sub(r"\s+", " ", text.replace("*", "").replace("`", "")).lower()


class Result:
    def __init__(self):
        self.rc = None
        self.out = ""
        self.calls = []
        self.outputs = {}
        self.summary = ""
        self.dep = None
        self.revs = []
        self.unhandled = ""
        self.extra = ""
        self.final_clock = T0
        self.absent = ""   # non-empty: the case could not run; the reason
        self.leftover = []  # files the script left in its TMPDIR

    state = property(lambda s: s.outputs.get("state"))
    verified = property(lambda s: s.outputs.get("verified"))

    def has(self, frag):
        return norm(frag) in norm(self.out)

    def label(self, c):
        """A short label for a kubectl call: `get deployment`, `set image`, `rollout status`..."""
        pos, _ = parse(c["args"])
        if not pos:
            return ""
        if pos[0] in ("set", "rollout") and len(pos) > 1:
            return f"{pos[0]} {pos[1]}"
        if pos[0] == "get" and len(pos) > 1:
            return f"get {kind_of(pos[1])}"
        return pos[0]

    def kc(self, hide_diag=True):
        out = [(self.label(c), c) for c in self.calls if c["cmd"] == "kubectl"]
        if hide_diag:
            out = [x for x in out if x[0] not in ("get rs", "get pod", "get event")]
        return out

    def verbs(self, hide_diag=True):
        return [l for l, _ in self.kc(hide_diag)]

    def n(self, label):
        return self.verbs().count(label)

    def of(self, cmd, verb=None):
        r = []
        for c in self.calls:
            if c["cmd"] != cmd:
                continue
            pos, _ = parse(c["args"])
            if verb is None or (pos and pos[0] == verb):
                r.append(c)
        return r

    def idx(self, pred):
        for i, c in enumerate(self.calls):
            if pred(c):
                return i
        return -1

    def patch_ops(self):
        for c in self.of("kubectl", "patch"):
            _, fl = parse(c["args"])
            return json.loads(fl.get("-p") or fl.get("--patch"))
        return None


def parse_outputs(path):
    out = {}
    if not path.exists():
        return out
    lines = path.read_text().splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^([^=<]+)<<(.+)$", lines[i])
        if m:
            buf, i = [], i + 1
            while i < len(lines) and lines[i] != m.group(2):
                buf.append(lines[i])
                i += 1
            out[m.group(1)] = "\n".join(buf)
        elif "=" in lines[i]:
            k, v = lines[i].split("=", 1)
            out[k] = v
        i += 1
    return out


def real_bash_ok():
    r = subprocess.run(["bash", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'],
                       capture_output=True, text=True)
    major, minor = (int(x) for x in r.stdout.split())
    ver = subprocess.run(["bash", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    print("bash:", ver)
    return (major, minor) >= (4, 4)


def inline_body(wf, method):
    job, kstep, hstep = INLINE[wf]
    name = kstep if method == "kubectl" else hstep
    for st in job_steps(WF / f"{wf}.yml", job):
        if st.get("name") == name and "run" in st:
            return st["run"]
    raise SystemExit(f"today's step '{name}' not found in {wf}.yml:{job}")


def execute(env, cfg, *, method="kubectl", mode="roll", wf="deploy-gke-service", dep=None, cron=None,
            revs=None, elapsed=180):
    """Run one step body (or script) once against a fresh sandbox and collect everything."""
    global RUNS
    RUNS += 1
    res = Result()
    tmpbase = ROOT / ".scratch" / "rkw-tmp"
    tmpbase.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmpbase) as tmp:
        tmp = Path(tmp)
        sd = tmp / "stub"
        bd = tmp / "bin"
        sd.mkdir()
        bd.mkdir()
        real_date = shutil.which("date")
        for name, src in (("kubectl", KUBECTL_STUB), ("helm", HELM_STUB), ("timeout", TIMEOUT_STUB),
                          ("sleep", SLEEP_STUB), ("date", DATE_STUB)):
            (bd / name).write_text(src)
            (bd / name).chmod(0o755)
        (sd / "clock").write_text(str(T0))
        (sd / "cfg.json").write_text(json.dumps(cfg))
        if dep is not None:
            (sd / "dep.json").write_text(json.dumps(dep))
        if cron is not None:
            (sd / "cron.json").write_text(json.dumps(cron))
        (sd / "revs.json").write_text(json.dumps(revs or []))
        outfile = tmp / "combined.txt"
        tmpd = tmp / "tmpd"
        tmpd.mkdir()
        e = dict(os.environ)
        e.update({"PATH": f"{bd}:{e['PATH']}", "STUB_DIR": str(sd), "STUB_OUT": str(outfile),
                  "REAL_DATE": real_date, "GITHUB_OUTPUT": str(tmp / "gh-out.txt"),
                  "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"), "GITHUB_ENV": str(tmp / "gh-env.txt"),
                  "GITHUB_ACTION_PATH": str(ACTION), "STARTED_AT": str(T0 - elapsed),
                  "TMPDIR": str(tmpd)})
        e.update({k: str(v) for k, v in env.items()})
        if ACTION_PRESENT:
            script = SCRIPT["validate"] if mode == "validate" else SCRIPT[method]
            cmd = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
                   f'exec bash "$GITHUB_ACTION_PATH/{script}"']
        elif mode == "validate":
            res.absent = ("actions/roll-k8s-workload/action.yml does not exist: no `mode: validate` "
                          "step exists today, so this case cannot run")
            return res
        else:
            cmd = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", inline_body(wf, method)]
        e["MODE"] = mode
        with open(outfile, "w") as fh:
            try:
                p = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=e, cwd=tmp, timeout=90)
                res.rc = p.returncode
            except subprocess.TimeoutExpired:
                res.rc = 124
                res.absent = ""
                fh.write("\nRUNNER: script still running after 90 s (a real hang or a wait on a clock "
                         "that never moves)\n")
        res.out = outfile.read_text()
        res.leftover = sorted(os.listdir(tmpd))
        cj = sd / "calls.jsonl"
        res.calls = [json.loads(l) for l in cj.read_text().splitlines()] if cj.exists() else []
        res.outputs = parse_outputs(tmp / "gh-out.txt")
        res.summary = (tmp / "summary.md").read_text() if (tmp / "summary.md").exists() else ""
        res.dep = json.loads((sd / "dep.json").read_text()) if dep is not None else None
        res.revs = json.loads((sd / "revs.json").read_text())
        res.unhandled = (sd / "unhandled.txt").read_text() if (sd / "unhandled.txt").exists() else ""
        res.extra = (sd / "forbidden-or-extra.txt").read_text() if \
            (sd / "forbidden-or-extra.txt").exists() else ""
        res.final_clock = int((sd / "clock").read_text())
    if res.state:
        STATES_SEEN.add(res.state)
    return res


def K(*, image="reg/api:v2", old="reg/api:v1", app_version="", app_old=None, replicas=3, wait=300,
      undo=True, dry=False, cron=False, commit="abc123", op="deploy", jtm=15, elapsed=180,
      before="good", changed="good", patched="good", st_wait=None, st_settle=None, on_status=None,
      rewrite=None, set_image_bump=1, set_env_rc=0, set_env_applies=True, patch=None, get_fail=None,
      paused=False, dep_missing=False, events=None, pods=None, rs=None, extra_conditions=None,
      cron_old=None, spec_replicas=None, wf="deploy-gke-service", svc="api", stat_rep=None, app_init=None,
      pad=0, set_image_err=None, annotate_err=None, changed_seq=None, patch_err=None):
    """A kubectl-path scenario. before/changed/patched name a status() mode for the Deployment while
    it is untouched / after this run changed it / after the undo's patch."""
    spec_rep = replicas if spec_replicas is None else spec_replicas
    rep = replicas if stat_rep is None else stat_rep
    dep = deployment(svc, old, spec_rep, app_old, paused, pad)
    if app_init is not None:
        dep["spec"]["template"]["spec"]["initContainers"][0]["env"].append({"name": "APP_VERSION", "value": app_init})
    cfgd = {"svc": svc, "status_by_phase": {"before": status(before, rep), "changed": status(changed, rep),
                                             "patched": status(patched, rep)},
            "status": {}, "rewrite": rewrite or {}, "set_image_bump": set_image_bump,
            "set_env_rc": set_env_rc, "set_env_applies": set_env_applies, "dep_missing": dep_missing}
    if st_wait:
        cfgd["status"]["wait"] = st_wait
    if st_settle:
        cfgd["status"]["settle"] = st_settle
    for k, v in (("on_status", on_status), ("patch", patch), ("get_fail", get_fail), ("event", events),
                 ("set_image_err", set_image_err), ("annotate_err", annotate_err),
                 ("changed_seq", changed_seq), ("patch_err", patch_err),
                 ("pod", pods), ("rs", rs), ("extra_conditions", extra_conditions)):
        if v is not None:
            cfgd[k] = v
    env = {"IMAGE": image, "SVC": svc, "NS": "prod", "WORKLOAD_TYPE": "cron" if cron else "deployment",
           "APP_VERSION": app_version, "COMMIT": commit, "DRY_RUN": "true" if dry else "false",
           "DEPLOY_METHOD": "kubectl", "OPERATION": op, "ROLLOUT_TIMEOUT_SECONDS": wait,
           "UNDO_ON_FAILURE": "true" if undo else "false", "JOB_TIMEOUT_MINUTES": jtm}
    cron_obj = cronjob(svc, old) if cron else None
    if cron and cron_old:
        cfgd["cron_old"] = cron_old
    return execute(env, cfgd, method="kubectl", wf=wf, dep=None if cron else dep, cron=cron_obj,
                   elapsed=elapsed)


FAIL_FULL = [{"rc": 1, "advance": "timeout", "out": "error: timed out waiting for the condition"}]


def H(*, revs=None, extra="", wait=300, jtm=15, elapsed=180, dry=False, upgrade=None, hist_fail=None,
      timeout_rc=None, op="deploy", chart="chart/app", values="", wf="deploy-gke-service",
      hist_advance=0, dry_stdout=""):
    """A helm-path scenario. revs: [(revision, status)] present before the run (empty = no release)."""
    cfgd = {"upgrade": upgrade or [{"rc": 0, "rev": "deployed"}], "hist_advance": hist_advance,
            "dry_stdout": dry_stdout}
    if hist_fail:
        cfgd["hist_fail"] = hist_fail
    if timeout_rc is not None:
        cfgd["timeout_rc"] = timeout_rc
    env = {"IMAGE": "reg/api:v2", "RELEASE": "api", "CHART": chart, "NS": "prod", "VALUES": values,
           "EXTRA": extra, "DRY_RUN": "true" if dry else "false", "DEPLOY_METHOD": "helm",
           "SVC": "api", "OPERATION": op, "ROLLOUT_TIMEOUT_SECONDS": wait, "JOB_TIMEOUT_MINUTES": jtm,
           "UNDO_ON_FAILURE": "true", "COMMIT": ""}
    rv = [{"revision": r, "status": s} for r, s in (revs or [])]
    return execute(env, cfgd, method="helm", wf=wf, revs=rv, elapsed=elapsed)


def V(**env):
    """A `mode: validate` run (needs the action)."""
    base = {"DEPLOY_METHOD": "kubectl", "WORKLOAD_TYPE": "deployment", "CHART": "",
            "ROLLOUT_TIMEOUT_SECONDS": "300", "UNDO_ON_FAILURE": "true", "OPERATION": "deploy",
            "JOB_TIMEOUT_MINUTES": "15", "HELM_CHART": "", "DRY_RUN": "false", "NS": "prod", "SVC": "api",
            "EXTRA": ""}
    base.update(env)
    base.setdefault("RELEASE", base["SVC"])  # action.yml's rule: helm_release, else svc_name (case P1 reads it)
    return execute(base, {}, mode="validate")


def ran(label, r):
    """Fail (with the reason) a case whose script could not run at all."""
    if r.absent:
        ck(label + " [could not run]", False, r.absent)
        return False
    return True


# ------------------------------------------------------------------------------------------------
# Reusable assertions.
# ------------------------------------------------------------------------------------------------
def no_forbidden(label, r):
    """Section 4.6/4.7: no pre-check, no `describe`, no zero or missing --timeout, sleeps within the
    time left, no helm rollback, no plain helm status, never an unhandled stub call."""
    bad = []
    if r.unhandled:
        bad.append("stub did not understand: " + r.unhandled.strip())
    for c in r.calls:
        pos, fl = parse(c["args"])
        if c["cmd"] == "kubectl" and pos and pos[0] in ("auth", "describe"):
            bad.append("kubectl " + pos[0] + " is not allowed (4.6/4.7)")
        if c["cmd"] == "kubectl" and pos[:2] == ["rollout", "status"]:
            t = str(fl.get("--timeout", ""))
            if not re.match(r"^[1-9]\d*s$", t):
                bad.append(f"rollout status --timeout must be a positive number of seconds, got '{t}'")
        if c["cmd"] == "helm" and pos and pos[0] == "rollback":
            bad.append("helm rollback was run")
        if c["cmd"] == "helm" and pos and pos[0] == "status" and fl.get("-o") != "json" \
                and fl.get("--output") != "json":
            bad.append("plain helm status was run")
        if c["cmd"] == "helm" and str(fl.get("--timeout", "x")) in ("0", "0s"):
            bad.append("helm --timeout is zero")
        if c["cmd"] == "timeout" and c["args"][:4] == ["-s", "INT", "-k", "20"] and \
                c["args"][4] in ("0", "0s"):
            bad.append("timeout 0 means no limit")
    if "S3CRET-HELM-NOTES" in r.out:
        bad.append("the Helm NOTES text reached the log")
    ck(f"{label}: nothing forbidden (no pre-check, no describe, no zero timeout, no helm rollback)",
       not bad, "; ".join(bad))


def check_outputs(label, r, state, verified=None):
    ck(f"{label}: state={state}", r.state == state, f"state is {r.state!r}, rc={r.rc}, "
       f"calls={r.verbs()}")
    if verified is not None:
        ck(f"{label}: verified={verified}", r.verified == verified, f"verified is {r.verified!r}")


def frag(label, r, *frags):
    for f in frags:
        ck(f"{label}: message has '{f}'", r.has(f), "output tail: " + norm(r.out)[-300:])


def sleeps_ok(label, r, wait_end):
    """No sleep is longer than the time left to the wait's deadline."""
    bad = []
    for c in r.calls:
        if c["cmd"] == "sleep" and c["clock"] < wait_end:
            n = int(float(str(c["args"][0]).rstrip("s")))
            if n > wait_end - c["clock"]:
                bad.append(f"sleep {n} with {wait_end - c['clock']} s left")
    ck(f"{label}: no sleep longer than the time left", not bad, "; ".join(bad))


# ------------------------------------------------------------------------------------------------
# SELF: the stub machinery, checked directly (these pass with no action present).
# ------------------------------------------------------------------------------------------------
def selfchecks():
    (ROOT / ".scratch").mkdir(exist_ok=True)  # absent on a fresh checkout (CI)
    print("\n== SELF: stub and fake-clock machinery")
    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch") as tmp:
        tmp = Path(tmp)
        sd = tmp / "s"
        bd = tmp / "b"
        sd.mkdir()
        bd.mkdir()
        for name, src in (("kubectl", KUBECTL_STUB), ("helm", HELM_STUB), ("timeout", TIMEOUT_STUB),
                          ("sleep", SLEEP_STUB), ("date", DATE_STUB)):
            (bd / name).write_text(src)
            (bd / name).chmod(0o755)
        (sd / "clock").write_text("100")
        dep = deployment("api", "reg/api:v1", 3, "1.0")
        cfgd = {"svc": "api", "status_by_phase": {"before": status("good"), "changed": status("bad"),
                                                    "patched": status("good")},
                "status": {"wait": [{"rc": 1, "advance": 2}, {"rc": 0}]}}
        (sd / "cfg.json").write_text(json.dumps(cfgd))
        (sd / "dep.json").write_text(json.dumps(dep))
        (sd / "revs.json").write_text(json.dumps([{"revision": 4, "status": "deployed"}]))
        e = dict(os.environ, PATH=f"{bd}:{os.environ['PATH']}", STUB_DIR=str(sd),
                 REAL_DATE=shutil.which("date"))

        def sh(cmdline):
            p = subprocess.run(["bash", "-c", cmdline], capture_output=True, text=True, env=e)
            return p.returncode, p.stdout, p.stderr

        rc, out, _ = sh("date +%s")
        ck("SELF date +%s reads the fake clock", (rc, out.strip()) == (0, "100"), out)
        rc, out, _ = sh("sleep 7; date +%s")
        ck("SELF sleep N advances the clock by N", out.strip() == "107", out)
        rc, out, _ = sh("date -u +%Y >/dev/null; date +%Y")
        ck("SELF other date formats reach the real date", re.match(r"^\d{4}$", out.strip()) is not None, out)
        rc, out, _ = sh("kubectl get deployment/api -n prod -o json")
        o = json.loads(out)
        ck("SELF get returns the world with the status of the 'before' phase",
           rc == 0 and o["status"]["observedGeneration"] == 7 and o["status"]["availableReplicas"] == 3, out[:200])
        rc, out, _ = sh("kubectl set image deployment/api api=reg/api:v2 -n prod -o json")
        o = json.loads(out)
        img = [c["image"] for c in o["spec"]["template"]["spec"]["containers"] if c["name"] == "api"]
        ck("SELF set image changes only the named container and bumps generation by 1",
           img == ["reg/api:v2"] and o["metadata"]["generation"] == 8 and
           o["spec"]["template"]["spec"]["containers"][0]["image"] == "side:1", out[:200])
        rc, out, _ = sh("kubectl set image deployment/api api=reg/api:v2 -n prod -o json")
        ck("SELF set image prints nothing when nothing changes", (rc, out) == (0, ""), out[:100])
        rc, out, _ = sh("kubectl set env deployment/api APP_VERSION=2.0 -n prod -o json")
        o = json.loads(out)
        names = [[e2["value"] for e2 in c.get("env", []) if e2["name"] == "APP_VERSION"]
                 for c in o["spec"]["template"]["spec"]["containers"] + o["spec"]["template"]["spec"]["initContainers"]]
        ck("SELF set env reaches every container and init container", names == [["2.0"], ["2.0"], ["2.0"]]
           and o["metadata"]["generation"] == 9, str(names))
        ck("SELF get now reads the 'changed' phase (incomplete)",
           json.loads(sh("kubectl get deployment/api")[1])["status"]["updatedReplicas"] == 1)
        bad = [{"op": "test", "path": "/spec/template/spec/containers/1/image", "value": "WRONG"},
               {"op": "replace", "path": "/spec/template/spec/containers/1/image", "value": "reg/api:v1"}]
        rc, out, err = sh(f"kubectl patch deployment/api --type=json -p '{json.dumps(bad)}'")
        ck("SELF a failing JSON-patch test rejects the whole patch (rc 1, world untouched)",
           rc == 1 and "test failed" in err and json.loads((sd / "dep.json").read_text())
           ["spec"]["template"]["spec"]["containers"][1]["image"] == "reg/api:v2", err)
        good = [{"op": "test", "path": "/spec/template/spec/containers/1/image", "value": "reg/api:v2"},
                {"op": "replace", "path": "/spec/template/spec/containers/1/image", "value": "reg/api:v1"},
                {"op": "remove", "path": "/spec/template/spec/initContainers/0/env/1"}]
        rc, out, err = sh(f"kubectl patch deployment/api --type=json -p '{json.dumps(good)}'")
        w = json.loads((sd / "dep.json").read_text())
        ck("SELF a passing JSON patch applies replace and remove and moves to phase 'patched'",
           rc == 0 and w["spec"]["template"]["spec"]["containers"][1]["image"] == "reg/api:v1"
           and len(w["spec"]["template"]["spec"]["initContainers"][0]["env"]) == 1
           and (sd / "phase").read_text() == "patched", err)
        rc1, _, err1 = sh("kubectl rollout status deployment/api --timeout=40s")
        ck("SELF rollout status: after a patch the 'settle' sequence applies (default rc 0)", rc1 == 0, err1)
        (sd / "counters.json").write_text(json.dumps({"patch_ok": 1}))
        c0 = int(sh("date +%s")[1])
        cfgd["status"] = {"settle": [{"rc": 1, "advance": "timeout"}, {"rc": 0}]}
        (sd / "cfg.json").write_text(json.dumps(cfgd))
        rc2, _, err2 = sh("kubectl rollout status deployment/api --timeout=40s")
        ck("SELF a failing rollout status with advance=timeout moves the clock by its --timeout",
           rc2 == 1 and "timed out" in err2 and int(sh("date +%s")[1]) - c0 == 40, f"rc={rc2} {err2}")
        rc3, _, _ = sh("kubectl rollout status deployment/api --timeout=40s")
        ck("SELF the sequence's second entry is rc 0, and the last entry repeats",
           rc3 == 0 and sh("kubectl rollout status deployment/api --timeout=1s")[0] == 0)
        rc, out, err = sh("kubectl frobnicate x")
        ck("SELF an unknown kubectl call is recorded as unhandled (rc 2)",
           rc == 2 and "frobnicate" in (sd / "unhandled.txt").read_text())
        rc, out, _ = sh("helm history api --namespace prod -o json")
        ck("SELF helm history lists the world", rc == 0 and json.loads(out)[0]["revision"] == 4, out)
        rc, out, _ = sh("helm upgrade --install api chart --namespace prod; helm history api -o json")
        h = json.loads(out.split("\n", 1)[1])
        ck("SELF helm upgrade adds a deployed revision and supersedes the old one",
           [(x["revision"], x["status"]) for x in h] == [(4, "superseded"), (5, "deployed")], out)
        rc, out, _ = sh("timeout -s INT -k 20 280 helm status api -o json")
        ck("SELF timeout stub skips its options and runs the command",
           rc == 0 and json.loads(out)["version"] == 5, out)
        calls = [json.loads(l) for l in (sd / "calls.jsonl").read_text().splitlines()]
        ck("SELF every call is logged with its arguments",
           any(c["cmd"] == "timeout" and c["args"][:4] == ["-s", "INT", "-k", "20"] for c in calls))
        pos, fl = parse(["rollout", "status", "deployment/api", "--timeout=300s", "--namespace", "prod"])
        ck("SELF the argument parser takes both flag forms",
           pos == ["rollout", "status", "deployment/api"] and fl["--timeout"] == "300s" and fl["--namespace"] == "prod")


# ------------------------------------------------------------------------------------------------
# The cases.
# ------------------------------------------------------------------------------------------------
def case_1():
    print("\n== case 1: healthy rollout [Results: Healthy rollout; kubectl path steps 1-9]")
    r = K(app_version="2.0", app_old="1.0",
          pods=[{"metadata": {"name": f"p{i}"}, "status": {"phase": "Running", "containerStatuses": [
              {"name": "api", "ready": True, "restartCount": 0,
               "imageID": "docker-pullable://reg/api@sha256:" + "d" * 64}]}} for i in (1, 2)])
    if not ran("case 1", r):
        return
    want = ["get deployment", "set image", "set env", "rollout status", "get deployment", "annotate"]
    ck("1 calls are get, set image, set env, rollout status, get, one annotate", r.verbs() == want,
       f"{r.verbs()}")
    rs = r.of("kubectl", "rollout")
    # H3: each call gets min(time left, 30) s; the total wait is still 300 s (see case H3)
    ck("1 rollout status ... --timeout=30s", rs and parse(rs[0]["args"])[1].get("--timeout") == "30s",
       str([c["args"] for c in rs]))
    ck("1 rc 0", r.rc == 0, f"rc={r.rc}")
    check_outputs("1", r, "rolled-out", "true")
    ck("1 outputs previous_image is the earlier image", r.outputs.get("previous_image") == "reg/api:v1",
       str(r.outputs))
    ck("1 outputs image is the image read back", r.outputs.get("image") == "reg/api:v2", str(r.outputs))
    ck("1 image_digest set when two ready pods agree (4.9)",
       r.outputs.get("image_digest") == "sha256:" + "d" * 64, str(r.outputs))
    ck("1 annotate names the commit", any("jgd.dev/commit=abc123" in a for c in r.of("kubectl", "annotate")
                                           for a in c["args"]))
    ck("1 outputs hold no key called undone (4.9)", "undone" not in r.outputs, str(r.outputs))
    ck("1 waited_seconds is written", "waited_seconds" in r.outputs, str(r.outputs))
    no_forbidden("1", r)


def case_2():
    print("\n== case 2: the wait fails for the full time, undo_on_failure=false [kubectl rule 1; Results]")
    r = K(undo=False, changed="bad", st_wait=FAIL_FULL)
    if not ran("case 2", r):
        return
    print(f"     observed against this body: rc={r.rc} calls={r.verbs()}")
    ck("2 rc is non-zero (the run is red)", r.rc not in (0, None), f"rc={r.rc}")
    ck("2 no annotate", r.n("annotate") == 0, f"calls={r.verbs()}")
    ck("2 no patch", r.n("patch") == 0)
    ck("2 a rollout status was run", r.n("rollout status") >= 1, f"calls={r.verbs()}")
    check_outputs("2", r, "failed", "false")
    frag("2", r, "NOT put back: undo_on_failure is false")
    ck("2 the by-hand command is printed, without APP_VERSION restore",
       r.has("kubectl -n prod set image deployment/api api=reg/api:v1") and
       r.has("That command does not restore APP_VERSION."), norm(r.out)[-300:])
    no_forbidden("2", r)


def case_3():
    print("\n== case 3: overtaken [kubectl step 6 row b]")
    for label, stw, chg in (("wait passes", None, "good"), ("wait fails", FAIL_FULL, "bad")):
        r = K(on_status={"image": "reg/api:OTHER"}, st_wait=stw, changed=chg)
        if not ran("case 3 " + label, r):
            return
        ck(f"3 ({label}) rc non-zero", r.rc not in (0, None), f"rc={r.rc} calls={r.verbs()}")
        ck(f"3 ({label}) no annotate, no patch", r.n("annotate") == 0 and r.n("patch") == 0,
           f"calls={r.verbs()}")
        check_outputs(f"3 ({label})", r, "superseded", "false")
        frag(f"3 ({label})", r, "another change replaced this run's image", "reg/api:v2", "reg/api:OTHER",
             "This run's commit is not live. Nothing was written and nothing was undone.")


def case_4():
    print("\n== case 4: the wait fails but the status shows complete [kubectl step 6 row d]")
    r = K(changed="good", st_wait=FAIL_FULL)
    if not ran("case 4", r):
        return
    ck("4 rc non-zero, no patch, no annotate", r.rc not in (0, None) and r.n("patch") == 0
       and r.n("annotate") == 0, f"rc={r.rc} calls={r.verbs()}")
    check_outputs("4", r, "unverified", "false")
    frag("4", r, "the wait could not confirm the rollout, but the Deployment reports it complete",
         "list", "watch", "Nothing was undone")
    r = K(changed="bad", st_wait=FAIL_FULL, get_fail={"when": "after_status"})
    ck("4b same state when the read after the wait fails three times: unverified, no patch",
       r.state == "unverified" and r.n("patch") == 0 and r.rc not in (0, None),
       f"state={r.state} rc={r.rc} calls={r.verbs()}")
    ck("4b the read was tried three times", r.n("get deployment") >= 3 + 1, f"calls={r.verbs()}")
    no_forbidden("4", r)


def case_5():
    print("\n== case 5: replicas 0; unchanged; paused; unreadable [Results; step 1]")
    r = K(replicas=0)
    if not ran("case 5", r):
        return
    check_outputs("5a replicas 0", r, "no-replicas", "false")
    ck("5a green, annotate written", r.rc == 0 and r.n("annotate") == 1, f"rc={r.rc} calls={r.verbs()}")
    frag("5a", r, "no pod was started; this image is unproven")
    r = K(image="reg/api:v1", old="reg/api:v1")
    check_outputs("5b unchanged", r, "unchanged", "true")
    ck("5b green, annotate written", r.rc == 0 and r.n("annotate") == 1, f"rc={r.rc} calls={r.verbs()}")
    frag("5b", r, "the image reference did not change; no rollout was started")
    r = K(paused=True)
    ck("5c paused with a wait: red, no set image, no annotate", r.rc not in (0, None) and
       r.n("set image") == 0 and r.n("annotate") == 0, f"rc={r.rc} calls={r.verbs()}")
    check_outputs("5c paused", r, "paused", "false")
    frag("5c", r, "is paused, so the change could never roll out", "Nothing was changed.",
         "kubectl -n prod rollout resume deployment/api")
    r = K(paused=True, wait=0)
    ck("5d paused with rollout_timeout_seconds=0: not refused, no first get, set image runs",
       r.rc == 0 and r.n("get deployment") == 0 and r.n("set image") == 1,
       f"rc={r.rc} calls={r.verbs()}")
    check_outputs("5d", r, "not-waited", "false")
    r = K(get_fail={"when": "always"})
    ck("5e unreadable first get: no set image, red", r.n("set image") == 0 and r.rc not in (0, None),
       f"rc={r.rc} calls={r.verbs()}")
    check_outputs("5e", r, "refused", "false")
    ck("5e it tried three times", r.n("get deployment") == 3 or len(r.of("kubectl", "get")) == 3,
       f"calls={r.verbs()}")
    frag("5e", r, "the workload could not be read; nothing was changed")
    r = K(dep_missing=True)
    ck("5f a Deployment that does not exist fails at once: failed, nothing changed",
       r.state == "failed" and r.n("set image") == 0 and r.rc not in (0, None) and r.has("nothing was changed"),
       f"state={r.state} calls={r.verbs()}")


def case_6():
    print("\n== case 6: CronJob [kubectl step 4; section 2.6]")
    r = K(cron=True)
    if not ran("case 6", r):
        return
    ck("6 no rollout status, no patch", r.n("rollout status") == 0 and r.n("patch") == 0,
       f"calls={r.verbs()}")
    v = r.verbs()
    ck("6 read-back of the CronJob after set image",
       "set image" in v and "get cronjob" in v[v.index("set image"):], f"calls={v}")
    check_outputs("6", r, "cron-updated", "false")
    ck("6 green, one annotate", r.rc == 0 and r.n("annotate") == 1, f"rc={r.rc}")
    # another image: the read-back finds that a different image replaced it
    r2 = execute({"IMAGE": "reg/api:v2", "SVC": "api", "NS": "prod", "WORKLOAD_TYPE": "cron",
                  "APP_VERSION": "", "COMMIT": "abc", "DRY_RUN": "false", "DEPLOY_METHOD": "kubectl",
                  "OPERATION": "deploy", "ROLLOUT_TIMEOUT_SECONDS": 300, "UNDO_ON_FAILURE": "true",
                  "JOB_TIMEOUT_MINUTES": 15},
                 {"svc": "api", "cron_get_image": "reg/api:OTHER"}, cron=cronjob("api", "reg/api:v1"))
    ck("6b a different image on read-back: red, no annotate", r2.rc not in (0, None) and r2.n("annotate") == 0,
       f"rc={r2.rc} calls={r2.verbs()}")
    check_outputs("6b", r2, "superseded", "false")
    # a webhook stores the tag as a digest: the stored form is this run's image, so the run is green
    stored = "reg/api@sha256:" + "c" * 64
    r3 = K(cron=True, rewrite={"reg/api:v2": stored})
    ck("6c a webhook rewrote the tag to a digest: green, one annotate", r3.rc == 0 and r3.n("annotate") == 1,
       f"rc={r3.rc} calls={r3.verbs()}")
    check_outputs("6c", r3, "cron-updated", "false")
    no_forbidden("6", r)


def case_7():
    print("\n== case 7: dry_run and rollout_timeout_seconds=0 [Results]")
    r = K(dry=True)
    if not ran("case 7", r):
        return
    ck("7a dry_run: no wait, no patch, one annotate", r.n("rollout status") == 0 and r.n("patch") == 0
       and r.n("annotate") == 1, f"calls={r.verbs()}")
    ck("7a dry_run: every change command carries --dry-run=client",
       all(parse(c["args"])[1].get("--dry-run") == "client" for l, c in r.kc()
           if l in ("set image", "set env", "annotate")), str(r.verbs()))
    check_outputs("7a", r, "dry-run", "false")
    r = K(wait=0)
    ck("7b wait 0: no rollout status, no patch, one annotate, no first get",
       r.n("rollout status") == 0 and r.n("patch") == 0 and r.n("annotate") == 1
       and r.n("get deployment") == 0, f"calls={r.verbs()}")
    check_outputs("7b", r, "not-waited", "false")
    frag("7b", r, "rollout not verified", "rollout_timeout_seconds is 0")
    ck("7b green", r.rc == 0, f"rc={r.rc}")


def case_8():
    print("\n== case 8: the time budget [Timeouts and the time budget]")
    r = K()  # 15-minute job, 180 s used: budget 660, wait 300
    if not ran("case 8", r):
        return
    t = [parse(c["args"])[1].get("--timeout") for c in r.of("kubectl", "rollout")]
    # H3: the first call asks for min(time left, 30) s; the whole-wait totals are proven in case H3
    ck("8a defaults (15 min job, 3 min used): first call asks for 30 s", t[:1] == ["30s"], str(t))
    r = K(jtm=20, elapsed=1000)
    t = [parse(c["args"])[1].get("--timeout") for c in r.of("kubectl", "rollout")]
    ck("8b 20-minute job, 1000 s used: the first call asks for 30 s", t[:1] == ["30s"], str(t))
    ck("8b a warning names both numbers", re.search(r"::warning::.*300.*140|::warning::.*140.*300", r.out)
       is not None, norm(r.out)[-300:])
    r = K(jtm=1, elapsed=0)
    t = [parse(c["args"])[1].get("--timeout") for c in r.of("kubectl", "rollout")]
    ck("8c kubectl with no budget left still waits 10 s", t[:1] == ["10s"] and r.state == "rolled-out",
       f"{t} state={r.state}")
    ck("8c with a warning", "::warning::" in r.out, norm(r.out)[-200:])
    r = H(jtm=1, elapsed=0)
    ck("8d Helm with under 30 s: no helm upgrade", len(r.of("helm", "upgrade")) == 0,
       f"calls={[c['cmd'] + ' ' + ' '.join(c['args'][:2]) for c in r.calls]}")
    check_outputs("8d", r, "refused", "false")
    ck("8d red, 'raise timeout_minutes'", r.rc not in (0, None) and r.has("raise timeout_minutes"),
       norm(r.out)[-200:])
    r = H(jtm=1, elapsed=0, dry=True)
    ck("8e Helm under dry_run is not refused", len(r.of("helm", "upgrade")) == 1 and r.rc == 0,
       f"rc={r.rc} state={r.state}")
    r = H(jtm=1, elapsed=0, wait=0)
    ck("8f Helm with rollout_timeout_seconds=0 is not refused", len(r.of("helm", "upgrade")) == 1
       and r.rc == 0, f"rc={r.rc} state={r.state}")
    r = H(jtm=1, elapsed=0, extra="--wait=false")
    ck("8g Helm with the caller's --wait=false is not refused", len(r.of("helm", "upgrade")) == 1
       and r.rc == 0, f"rc={r.rc} state={r.state}")
    # sleeps never exceed the time left; no --timeout is zero (blips for the whole wait)
    r = K(wait=8, undo=False, changed="bad",
          st_wait=[{"rc": 1, "advance": 0, "out": "error: transient"}])
    ck("8h blips for the whole 8 s wait end red and finish", r.rc not in (0, None), f"rc={r.rc}")
    sleeps_ok("8h", r, T0 + 8)
    no_forbidden("8h", r)
    ck("8h the wait did not end before its 8 s were used (no early failure)", r.final_clock >= T0 + 8,
       f"clock moved {r.final_clock - T0} s")


def helm_calls(r):
    return [c for c in r.calls if c["cmd"] == "helm"]


def case_9():
    print("\n== case 9: the Helm path [Helm path steps 1-5]")
    r = H(revs=[(5, "deployed")], extra="--timeout 15m --atomic")
    if not ran("case 9", r):
        return
    up = r.of("helm", "upgrade")
    a = up[0]["args"] if up else []
    ck("9 the action's --timeout comes last and wins", len(a) >= 2 and a[-2] == "--timeout"
       and re.match(r"^\d+s$", a[-1]) is not None, f"args tail {a[-3:]}")
    ck("9 a caller --timeout produces a warning that it is ignored and names rollout_timeout_seconds",
       re.search(r"::warning::[^\n]*--timeout[^\n]*ignored[^\n]*rollout_timeout_seconds|"
                 r"::warning::[^\n]*rollout_timeout_seconds[^\n]*ignored", r.out) is not None,
       norm(r.out)[-300:])
    tm = r.of("timeout")
    ck("9 the command runs under `timeout -s INT -k 20 <budget>`", tm and tm[0]["args"][:4] ==
       ["-s", "INT", "-k", "20"] and tm[0]["args"][5] == "helm", str(tm[:1]))
    ck("9 `--wait` is added once", a.count("--wait") == 1, str(a))
    no_forbidden("9", r)
    r = H(extra="--wait=hookOnly")
    ck("9b --wait=hookOnly: not-waited, verified false, warning, no second --wait",
       r.state == "not-waited" and r.verified == "false" and "::warning::" in r.out
       and (r.of("helm", "upgrade") and not any(x == "--wait" for x in r.of("helm", "upgrade")[0]["args"])),
       f"state={r.state}")
    r = H(extra="--wait=false")
    ck("9b --wait=false: not-waited, verified false", r.state == "not-waited" and r.verified == "false",
       f"state={r.state}")
    frag("9b", r, "rollout not verified", "--wait=false")
    r = H(extra="--wait=legacy", revs=[(1, "deployed")])
    ck("9b --wait=legacy waits: rolled-out, verified", r.state == "rolled-out" and r.verified == "true",
       f"state={r.state}")
    up = r.of("helm", "upgrade")
    ck("9b --wait=legacy: no extra --wait added", bool(up) and not any(x == "--wait" for x in up[0]["args"]),
       str(up[0]["args"] if up else "no helm upgrade call"))
    r = H(dry=True)
    ck("9a dry_run: --dry-run, no --wait, no outer limit", r.of("helm", "upgrade") and
       "--dry-run" in r.of("helm", "upgrade")[0]["args"] and "--wait" not in r.of("helm", "upgrade")[0]["args"]
       and not r.of("timeout"), str(r.calls[:3]))
    r = H(wait=0)
    ck("9a wait 0: today's command (no --wait, no outer limit), not-waited, warning",
       r.of("helm", "upgrade") and "--wait" not in r.of("helm", "upgrade")[0]["args"] and not r.of("timeout")
       and r.state == "not-waited" and "::warning::" in r.out, f"state={r.state}")
    frag("9a", r, "rollout not verified", "rollout_timeout_seconds is 0")
    no_forbidden("9a", r)


def case_9c():
    print("\n== case 9c: a busy release [Helm step 3]")
    busy = {"rc": 1, "err": "Error: UPGRADE FAILED: another operation (install/upgrade/rollback) is in progress"}
    r = H(revs=[(5, "deployed")], upgrade=[busy, busy, {"rc": 0, "rev": "deployed"}])
    if not ran("case 9c", r):
        return
    seq = []
    for c in r.calls:
        if c["cmd"] == "helm":
            seq.append(c["args"][0])
        elif c["cmd"] == "sleep" and c["args"] == ["10"]:
            seq.append("sleep10")
    ck("9c history, (upgrade, sleep 10, history) twice, then upgrade, history", seq == [
        "history", "upgrade", "sleep10", "history", "upgrade", "sleep10", "history", "upgrade", "history"],
       str(seq))
    check_outputs("9c", r, "rolled-out", "true")
    r = H(revs=[(5, "deployed")], upgrade=[busy], jtm=3, elapsed=0)
    ck("9c never works: red, state refused", r.rc not in (0, None) and r.state == "refused", f"state={r.state}")
    frag("9c", r, "another Helm operation on api is still in progress", "Nothing was changed.",
         "helm history")
    ck("9c the retries stop while 30 s of budget remain", r.final_clock - T0 <= 3 * 60 - 60 - 30 + 15,
       f"clock moved {r.final_clock - T0}")
    ck("9c more than three upgrade attempts were made before giving up", len(r.of("helm", "upgrade")) > 3,
       f"{len(r.of('helm', 'upgrade'))} attempts")
    no_forbidden("9c", r)


def case_9d():
    print("\n== case 9d: a hook slower than the budget [Timeouts: Helm is bounded from outside]")
    r = H(revs=[(5, "deployed")], jtm=6, elapsed=20, wait=300,
          upgrade=[{"rc": 1, "rev": "failed", "err": "Error: UPGRADE FAILED: context canceled"}],
          timeout_rc=124)
    if not ran("case 9d", r):
        return
    tm = r.of("timeout")
    up = r.of("helm", "upgrade")
    ck("9d timeout gets 280 (360 - 20 - 60)", tm and re.match(r"^280s?$", tm[0]["args"][4] if len(tm[0]["args"]) > 4 else ""),
       str(tm[:1]))
    ck("9d --timeout is 280s", up and up[0]["args"][-2:] == ["--timeout", "280s"], str(up[:1] and up[0]["args"][-3:]))
    ck("9d timeout returned 124: red", r.rc not in (0, None), f"rc={r.rc}")
    check_outputs("9d", r, "failed", "false")
    frag("9d", r, "NOT rolled back. To go back: helm rollback api 5 --namespace prod --wait")
    no_forbidden("9d", r)


def case_9e():
    print("\n== case 9e: every helm history/status carries --namespace and the caller's connection flags")
    for form, extra in (("--flag value", "--kube-context ctxA --kubeconfig /k/config"),
                        ("--flag=value", "--kube-context=ctxA --kubeconfig=/k/config")):
        r = H(revs=[(5, "deployed")], extra=extra,
              upgrade=[{"rc": 1, "rev": "failed", "err": "Error: UPGRADE FAILED: timed out"}])
        if not ran("case 9e", r):
            return
        reads = [c for c in r.calls if c["cmd"] == "helm" and c["args"][0] in ("history", "status")]
        bad = []
        for c in reads:
            pos, fl = parse(c["args"])
            if fl.get("--namespace", fl.get("-n")) != "prod":
                bad.append(f"{c['args'][0]} lacks --namespace prod")
            if fl.get("--kube-context") != "ctxA":
                bad.append(f"{c['args'][0]} lacks --kube-context ctxA")
            if fl.get("--kubeconfig") != "/k/config":
                bad.append(f"{c['args'][0]} lacks --kubeconfig")
        ck(f"9e ({form}) {len(reads)} helm history/status calls all carry namespace and connection flags",
           reads and not bad, "; ".join(bad) or "no history/status call was made")
        ck(f"9e ({form}) helm status is the json form and the NOTES text never printed",
           all(parse(c["args"])[1].get("-o") == "json" or parse(c["args"])[1].get("--output") == "json"
               for c in r.of("helm", "status")) and "S3CRET-HELM-NOTES" not in r.out, norm(r.out)[-200:])


def case_9f():
    print("\n== case 9f: first install versus an unreadable history [Helm step 2]")
    r = H(revs=[])
    if not ran("case 9f", r):
        return
    check_outputs("9f 'release: not found' is a first install", r, "rolled-out", "true")
    r = H(revs=[(5, "deployed")], hist_fail={"when": "always", "text": "Error: Kubernetes cluster unreachable"})
    ck("9f any other failed read is not a first install: unverified", r.state == "unverified"
       and r.rc not in (0, None), f"state={r.state} rc={r.rc}")
    ck("9f it warned and went on to upgrade", "::warning::" in r.out and len(r.of("helm", "upgrade")) == 1,
       norm(r.out)[-200:])
    ck("9f the history was read three times before it was given up", len(r.of("helm", "history")) >= 3,
       f"{len(r.of('helm', 'history'))} reads")
    frag("9f", r, "helm upgrade succeeded but the release history could not be read, so this run "
                  "cannot confirm its revision is live")
    r = H(revs=[(5, "deployed")], hist_fail={"when": "after_upgrade", "text": "Error: boom"})
    ck("9f history unreadable after the upgrade: unverified", r.state == "unverified", f"state={r.state}")


def case_9g_h_i():
    print("\n== case 9g-9i: confirm, supersede, forbidden, recovery command [Helm steps 4-5]")
    r = H(revs=[(5, "deployed")])
    if not ran("case 9g", r):
        return
    check_outputs("9g rc 0, history shows L+1 deployed", r, "rolled-out", "true")
    ck("9g the history was read again after the upgrade", r.idx(lambda c: c["cmd"] == "helm" and c["args"][0] == "history" and
       c is not r.of("helm", "history")[0]) > r.idx(lambda c: c["cmd"] == "helm" and c["args"][0] == "upgrade"),
       str([c["args"][0] for c in helm_calls(r)]))
    r = H(revs=[(5, "deployed")], upgrade=[{"rc": 0, "rev": "deployed", "concurrent": True}])
    ck("9g a newer revision: superseded, red", r.state == "superseded" and r.rc not in (0, None)
       and r.verified == "false", f"state={r.state} rc={r.rc}")
    frag("9g", r, "a newer revision 7 of api replaced this run's revision 6",
         "This run's commit is not live. Nothing was undone.")
    r = H(revs=[(5, "deployed")], upgrade=[{"rc": 1, "rev": "failed", "err":
          'Error: UPGRADE FAILED: pods is forbidden: User "x" cannot list resource "replicasets" in API group "apps"'}])
    check_outputs("9h rc 1 with 'forbidden' and revision L+1 present", r, "unverified", "false")
    frag("9h", r, "Helm applied revision 6 of api but was not allowed to check it".replace(" of api", ""),
         "read access to every kind in the chart, including ReplicaSets")
    # 9i recovery command
    r = H(revs=[(5, "deployed")], upgrade=[{"rc": 1, "rev": "failed"}])
    check_outputs("9i failed", r, "failed", "false")
    frag("9i (5 deployed, 6 failed)", r, "NOT rolled back. To go back: helm rollback api 5 --namespace prod --wait",
         "That command is not run for you. It can itself stop halfway and leave the release pending-rollback; "
         "if it does, run it again.")
    ck("9i the revision status word and number are printed, no plain helm status",
       r.has("failed") and not [c for c in r.of("helm", "status") if parse(c["args"])[1].get("-o") != "json"],
       norm(r.out)[-200:])
    r = H(revs=[(4, "superseded"), (5, "superseded")], upgrade=[{"rc": 1, "rev": "failed"}])
    frag("9i (4 superseded, 5 superseded, 6 failed)", r, "helm rollback api 5 --namespace prod --wait", "superseded")
    r = H(revs=[], upgrade=[{"rc": 1, "rev": "failed"}])
    frag("9i (no earlier revision)", r, "there is no earlier release to go back to. Fix the chart or the image and "
         "re-run; the next run upgrades over the failed release")
    ck("9i (no earlier revision) no helm rollback command is printed", "helm rollback api" not in norm(r.out),
       norm(r.out)[-200:])
    r = H(revs=[(5, "deployed")], upgrade=[{"rc": 1, "err": "Error: INSTALLATION FAILED: chart not found"}])
    frag("9i (no new revision)", r, "Helm created no new revision. Nothing was changed.")
    ck("9i (no new revision) no rollback command is printed", "helm rollback" not in norm(r.out),
       norm(r.out)[-200:])
    r = H(revs=[(5, "deployed")], extra="--kube-context c --kube-token TOK3N-SECRET",
          upgrade=[{"rc": 1, "rev": "failed"}])
    ck("9i the printed command carries --kube-context c and never the token",
       r.has("helm rollback api 5 --namespace prod --kube-context c --wait") or
       (r.has("--kube-context c") and r.has("helm rollback")), norm(r.out)[-250:])
    ck("9i the token never reaches the log", "TOK3N-SECRET" not in r.out, "the kube token was printed")
    ck("9i every Helm read carried the token (so it can read) but no output printed it",
       all("TOK3N-SECRET" in " ".join(c["args"]) for c in r.of("helm", "history")), "history lacks the token")
    no_forbidden("9i", r)


def case_10():
    print("\n== case 10: diagnostics print safe text and never secret text [What a failure prints]")
    S = "S3CRET"
    ev = [("Unhealthy", f"Liveness probe failed: {S}"), ("FailedPostStartHook", f"hook output {S}"),
          ("FailedCreate", f"Error creating: {S}"), ("Failed", f"Error: {S} boom"),
          ("FailedScheduling", "0/3 nodes are available: SCHED-OK"),
          ("Failed", "Failed to pull image \"reg/api:v2\": PULL-OK")]
    events = [{"type": "Warning", "reason": a, "message": b, "involvedObject": {"kind": "Pod", "name": "p1"},
               "lastTimestamp": "2026-12-15T10:00:00Z"} for a, b in ev]
    pods = [{"metadata": {"name": "p1"}, "status": {"phase": "Running", "containerStatuses": [
        {"name": "api", "ready": False, "restartCount": 4,
         "state": {"waiting": {"reason": "CrashLoopBackOff", "message": "back-off restarting CRASH-OK"}},
         "lastState": {"terminated": {"reason": "Error", "exitCode": 1}}}]}},
        {"metadata": {"name": "p2"}, "status": {"phase": "Pending", "containerStatuses": [
            {"name": "api", "ready": False, "restartCount": 0,
             "state": {"waiting": {"reason": "PostStartHookError", "message": f"hook failed: {S}"}}}]}}]
    conds = [{"type": "ReplicaFailure", "status": "True", "reason": "FailedCreate",
              "message": f"pods is forbidden: {S}"}]
    r = K(undo=False, changed="bad_deadline", st_wait=FAIL_FULL, events=events, pods=pods,
          extra_conditions=conds, rs=[{"metadata": {"name": "api-2"}, "status": {"replicas": 1, "readyReplicas": 0}}])
    if not ran("case 10", r):
        return
    ck("10 the marker string S3CRET never reaches the output (events, waiting message, condition)",
       S not in r.out, "S3CRET appeared in the output")
    ck("10 the reason is still printed for a withheld message", "Unhealthy" in r.out and "FailedPostStartHook" in r.out
       and "FailedCreate" in r.out and "PostStartHookError" in r.out, norm(r.out)[-300:])
    ck("10 a withheld message says so", r.has("message withheld; read it in the cluster"), norm(r.out)[-200:])
    ck("10 FailedScheduling message is printed", "SCHED-OK" in r.out, norm(r.out)[-300:])
    ck("10 a Failed event starting 'Failed to pull image' is printed", "PULL-OK" in r.out, norm(r.out)[-300:])
    ck("10 a CrashLoopBackOff waiting message is printed", "CRASH-OK" in r.out, norm(r.out)[-300:])
    ck("10 a ProgressDeadlineExceeded condition message is printed", "DEADLINE-OK" in r.out, norm(r.out)[-300:])
    ck("10 pod name, phase and restart count are printed", "p1" in r.out and "Running" in r.out and
       re.search(r"restart\w*\W+4|4\W+restart", r.out, re.I) is not None, norm(r.out)[-300:])
    ck("10 one closing ::error:: with the workload and state",
       re.search(r"::error::[^\n]*prod/api[^\n]*", r.out) is not None, norm(r.out)[-200:])
    no_forbidden("10", r)


def case_11():
    print("\n== case 11: outputs and the step summary [Outputs; step summary]")
    r = K()
    if not ran("case 11", r):
        return
    for k in ("state", "verified", "image", "previous_image", "waited_seconds"):
        ck(f"11 output {k} is written", k in r.outputs, str(r.outputs))
    ck("11 the step summary has a '### Rollout' heading and a bullet each for the five values",
       "### Rollout" in r.summary and all(re.search(rf"^[-*] .*{k}", r.summary, re.M)
                                           for k in ("state", "verified", "image", "previous_image", "waited_seconds")),
       r.summary[:300])
    r = K(undo=False, changed="bad", st_wait=FAIL_FULL)
    ck("11 outputs are written on a failing exit path too", r.state == "failed" and "verified" in r.outputs,
       str(r.outputs))


def case_11_states():
    print("\n== case 11 (all states): every state of 4.9 was written on its exit path by some case")
    missing = [s for s in ALL_STATES if s not in STATES_SEEN]
    ck(f"11 states written across the cases: {len(STATES_SEEN & set(ALL_STATES))} of {len(ALL_STATES)}",
       not missing, "never written: " + ", ".join(missing))


# ---- case 12: wiring --------------------------------------------------------------------------
PIN = "Just-Git-Dev/reusable-workflows/actions/" + "roll-k8s-workload" + "@"  # built from parts
BUILD_STEPS = ("Build & push image", "Retag (server-side, no rebuild)")


def wf_steps(name):
    doc = yaml.safe_load((WF / f"{name}.yml").read_text())
    return doc, doc["jobs"][INLINE[name][0]]["steps"]


def case_12():
    print("\n== case 12: wiring of the four workflows [Part 2 5.1 case 12; Part 3 section 0 item 2]")
    n = 0
    for name in WORKFLOWS:
        n += 1
        doc, steps = wf_steps(name)
        calls = [(i, s) for i, s in enumerate(steps) if str(s.get("uses", "")).startswith(PIN)]
        val = [(i, s) for i, s in calls if (s.get("with") or {}).get("mode") == "validate"]
        roll = [(i, s) for i, s in calls if (s.get("with") or {}).get("mode") == "roll"]
        ck(f"12 {name}: calls roll-k8s-workload with mode validate and mode roll",
           bool(val) and bool(roll), f"{len(val)} validate and {len(roll)} roll calls to the action")
        first_build = min([i for i, s in enumerate(steps) if s.get("name") in BUILD_STEPS] or [10**6])
        first_roll = min([i for i, _ in roll] or [10**6])
        ck(f"12 {name}: the validate call comes before the first build, push or retag step",
           bool(val) and val[0][0] < min(first_build, first_roll), f"validate at {val[0][0] if val else None}, "
           f"first build/retag at {first_build}, first roll at {first_roll}")
        withs = " ".join(json.dumps(s.get("with") or {}) for _, s in roll)
        ck(f"12 {name}: roll covers both methods (an expression of inputs.deploy_method, or both literals)",
           "inputs.deploy_method" in withs or ("kubectl" in withs and "helm" in withs),
           f"with: {withs[:200]}")
        marker = [i for i, s in enumerate(steps) if "Record GitHub Deployment" in str(s.get("name"))]
        if marker:
            cond = str(steps[marker[0]].get("if", ""))
            ck(f"12 {name}: the marker step comes after the roll call", bool(roll) and marker[0] > roll[-1][0],
               f"marker at {marker[0]}, roll at {[i for i, _ in roll]}")
            ck(f"12 {name}: the marker's if: has none of always(), failure(), cancelled()",
               not re.search(r"always\(\)|failure\(\)|cancelled\(\)", cond), cond)
        else:
            ck(f"12 {name}: no marker step in this workflow (examined, nothing to order)", True)
        ck(f"12 {name}: no continue-on-error on a call of the action",
           not any("continue-on-error" in s for _, s in calls) and bool(calls), "no action call to examine"
           if not calls else "a call has continue-on-error")
        inputs = doc[True]["workflow_call"]["inputs"] if True in doc else doc["on"]["workflow_call"]["inputs"]
        t, u = inputs.get("rollout_timeout_seconds"), inputs.get("undo_on_failure")
        ck(f"12 {name}: input rollout_timeout_seconds is a number with default 300",
           bool(t) and t.get("type") == "number" and str(t.get("default")) == "300", str(t))
        ck(f"12 {name}: input undo_on_failure is a boolean with default true",
           bool(u) and u.get("type") == "boolean" and u.get("default") is True, str(u))
        ck(f"12 {name}: both inputs reach the action", "inputs.rollout_timeout_seconds" in withs and
           "inputs.undo_on_failure" in withs, f"with: {withs[:200]}")
        has_rb = "rollback" in withs and '"operation"' in withs
        want_rb = name == "rollback-service"
        ck(f"12 {name}: `operation: rollback` is passed " + ("here and only here" if want_rb else "nowhere"),
           has_rb == want_rb, f"operation passed={has_rb}")
    ck("12 examined four workflow files", n == 4, f"{n}")
    # the action's own steps: a single exec line each, no continue-on-error, ids per Part 3 section 3
    if not ACTION_PRESENT:
        ck("12 action.yml: each action step is a single `exec bash \"$GITHUB_ACTION_PATH/<script>\"` line",
           False, "actions/roll-k8s-workload/action.yml does not exist yet")
        return
    adoc = yaml.safe_load((ACTION / "action.yml").read_text())
    steps = adoc["runs"]["steps"]
    pat = re.compile(r'^exec bash "\$GITHUB_ACTION_PATH/[A-Za-z0-9._-]+\.sh"\s*$')
    bad = [s.get("name") for s in steps if "run" in s and not pat.match(s["run"].strip())]
    ck("12 action.yml: each action step is a single `exec bash \"$GITHUB_ACTION_PATH/<script>\"` line",
       steps and not bad, f"steps that are not: {bad}")
    ck("12 action.yml: three steps with ids validate, kubectl, helm",
       [s.get("id") for s in steps] == ["validate", "kubectl", "helm"], str([s.get("id") for s in steps]))
    ck("12 action.yml: no continue-on-error", not any("continue-on-error" in s for s in steps))
    ins = adoc.get("inputs", {})
    req = sorted(k for k, v in ins.items() if v.get("required"))
    ck("12 action.yml: only `mode` is required", req == ["mode"], str(req))
    ck("12 action.yml: input `operation` exists, default deploy", str((ins.get("operation") or {}).get("default")) == "deploy",
       str(ins.get("operation")))
    ck("12 action.yml: shell: bash on every run step", all(s.get("shell") == "bash" for s in steps if "run" in s))


def case_13():
    print("\n== case 13: the runner counts what it examined and fails on zero")
    ck("13 at least one case ran", RUNS > 0, f"{RUNS} scripts executed")
    ck("13 all four workflow files exist", all((WF / f"{w}.yml").exists() for w in WORKFLOWS))


# ---- case 14: the undo ------------------------------------------------------------------------
BYHAND = "kubectl -n prod set image deployment/api api=reg/api:v1"
NOT_RESTORE = "That command does not restore APP_VERSION."


def stored_values(dep):
    return {c["name"]: c for c in dep["spec"]["template"]["spec"]["containers"] +
            dep["spec"]["template"]["spec"]["initContainers"]}


def after_patch(r):
    v = r.verbs()
    return v[v.index("patch"):] if "patch" in v else []


def case_14a():
    print("\n== case 14a: everything holds, the undo runs [The request; What is restored]")
    r = K(app_version="2.0", app_old="1.0", changed="bad", patched="good", st_wait=FAIL_FULL,
          events=[{"type": "Warning", "reason": "FailedScheduling", "message": "0/3 nodes", "involvedObject": {"kind": "Pod", "name": "p"}}],
          pods=[{"metadata": {"name": "p"}, "status": {"phase": "Pending"}}])
    if not ran("case 14a", r):
        return
    want = ["get deployment", "set image", "set env", "rollout status", "get deployment", "patch",
            "rollout status", "get deployment"]
    # H3: the wait is several short rollout status calls, each followed by a read; collapse the repeats
    joined = re.sub(r"(rollout status, get deployment)(, \1)+", r"\1", ", ".join(r.verbs()))
    ck("14a calls: get, set image, set env, rollout status, get, [diagnostics], one patch, rollout status, get",
       joined == ", ".join(want), f"{r.verbs()}")
    ck("14a exactly one patch --type=json", len(r.of("kubectl", "patch")) == 1 and
       parse(r.of("kubectl", "patch")[0]["args"])[1].get("--type") == "json", str(r.of("kubectl", "patch")))
    ops = r.patch_ops() or []
    dgs = r.idx(lambda c: c["cmd"] == "kubectl" and r.label(c) in ("get pod", "get event", "get rs"))
    pt = r.idx(lambda c: c["cmd"] == "kubectl" and r.label(c) == "patch")
    ck("14a the diagnostics precede the patch", 0 <= dgs < pt, f"diagnostics at {dgs}, patch at {pt}")
    # each replace/remove is guarded by an earlier test of the same path; container names are tested
    guarded = all(any(o2["op"] == "test" and o2["path"] == o["path"] for o2 in ops[:i])
                  for i, o in enumerate(ops) if o["op"] != "test")
    ck("14a every restoring op is preceded by a test of the same path", ops and guarded, json.dumps(ops)[:400])
    ck("14a the container name `api` is tested", any(o["op"] == "test" and o["path"].endswith("/name")
                                                   and o["value"] == "api" for o in ops), json.dumps(ops)[:300])
    ck("14a the image is tested as stored and restored", any(o["op"] == "test" and o["path"].endswith("/image")
                                                           and o["value"] == "reg/api:v2" for o in ops) and
       any(o["op"] == "replace" and o["path"].endswith("/image") and o["value"] == "reg/api:v1" for o in ops),
       json.dumps(ops)[:300])
    envtests = [o for o in ops if o["op"] == "test" and re.search(r"/env/\d+$", o["path"])]
    ck("14a each APP_VERSION entry (two containers and an init container) is tested", len(envtests) == 3 and
       all(o["value"] == {"name": "APP_VERSION", "value": "2.0"} for o in envtests), json.dumps(envtests))
    ck("14a an entry that did not exist before is removed",
       sum(1 for o in ops if o["op"] == "remove") == 1 and "/initContainers/0/env/" in
       [o for o in ops if o["op"] == "remove"][0]["path"] if ops else False, json.dumps(ops)[:300])
    ck("14a one patch is one request: the patch is a single non-empty JSON array", bool(ops) and isinstance(ops, list),
       f"patch ops: {ops}")
    check_outputs("14a", r, "undone", "false")
    ck("14a rc non-zero, no annotate", r.rc not in (0, None) and r.n("annotate") == 0, f"rc={r.rc}")
    ck("14a image output is the earlier image", r.outputs.get("image") == "reg/api:v1", str(r.outputs))
    if r.dep:
        sv = stored_values(r.dep)
        before = stored_values(deployment("api", "reg/api:v1", 3, "1.0"))
        same = all(sv[k]["image"] == before[k]["image"] for k in before) and \
            all(sv[k].get("env") == before[k].get("env") for k in before)
        ck("14a the workload holds the before values again (images and every env)", same,
           json.dumps([sv[k] for k in sv])[:300])
    frag("14a", r, "was put back to reg/api:v1 and is healthy again",
         "no Deployment record and no annotation were written")
    no_forbidden("14a", r)


def case_14b():
    print("\n== case 14b: the image as stored differs from the image as typed [This run's image]")
    stored = "reg/api@sha256:" + "a" * 64
    r = K(rewrite={"reg/api:v2": stored})
    if not ran("case 14b", r):
        return
    check_outputs("14b healthy", r, "rolled-out", "true")
    ck("14b the healthy image output is the stored form", r.outputs.get("image") == stored, str(r.outputs))
    r = K(rewrite={"reg/api:v2": stored}, changed="bad", st_wait=FAIL_FULL)
    ops = r.patch_ops() or []
    ck("14b failing: the patch tests the stored form", any(o["op"] == "test" and o["path"].endswith("/image")
                                                          and o["value"] == stored for o in ops), json.dumps(ops)[:300])
    check_outputs("14b failing", r, "undone", "false")


def case_14c_d_e():
    print("\n== case 14c-e: the patch is rejected / the settle check fails [Edge: undo steps 7-8]")
    r = K(changed="bad", st_wait=FAIL_FULL, patch=[{"reject_after_change": {"image": "reg/api:OTHER"}}])
    if not ran("case 14c", r):
        return
    check_outputs("14c rejected, next get shows another image", r, "superseded", "false")
    ck("14c one patch call, red, no annotate", len(r.of("kubectl", "patch")) == 1 and r.rc not in (0, None)
       and r.n("annotate") == 0, f"patches={len(r.of('kubectl', 'patch'))}")
    frag("14c", r, "another change replaced this run's values just before the undo; nothing was undone")
    r = K(app_version="2.0", app_old="1.0", changed="bad", st_wait=FAIL_FULL, patch=["reject"])
    check_outputs("14d rejected, still this run's image", r, "undo-failed", "false")
    ck("14d one retry from a fresh read: two patch calls", len(r.of("kubectl", "patch")) == 2,
       f"{len(r.of('kubectl', 'patch'))} patch calls; {r.verbs()}")
    ck("14d a get came between the two patches", "get deployment" in after_patch(r)[:3], str(r.verbs()))
    frag("14d", r, "and the undo was not applied", "The workload still has reg/api:v2", BYHAND, NOT_RESTORE)
    frag("14d (H5) the message names the patch's own exit status, not the re-read's", r,
         "kubectl patch exited 1 twice")
    r = K(changed="bad", patched="bad", st_wait=FAIL_FULL, st_settle=FAIL_FULL)
    check_outputs("14e settle check fails for the full time", r, "undo-unsettled", "false")
    ck("14e the settle check is the loop: it ran, then the run went red", r.verbs().count("rollout status") >= 2
       and r.rc not in (0, None), f"{r.verbs()}")
    frag("14e", r, "were put back, but the workload was not seen healthy within")
    no_forbidden("14e", r)
    # a 60-minute job with a 60 s wait: the settle check may not use up the rest of the job
    r = K(changed="bad", patched="bad", wait=60, jtm=60, st_wait=FAIL_FULL, st_settle=FAIL_FULL)
    check_outputs("14e2 settle check, plenty of job time left", r, "undo-unsettled", "false")
    ck("14e2 the settle check waits at most rollout_timeout_seconds, not the rest of the job",
       "patch" in r.verbs() and r.final_clock - T0 <= 60 + 60 + 20, f"clock moved {r.final_clock - T0}")


def case_14f():
    print("\n== case 14f: rule 2, healthy before the run [Healthy before the run; rule 2]")
    for mode, label in (("not_ready", "incomplete rollout"), ("deadline_complete", "ProgressDeadlineExceeded")):
        r = K(before=mode, changed="bad", st_wait=FAIL_FULL)
        if not ran("case 14f", r):
            return
        ck(f"14f ({label}) no patch", r.n("patch") == 0, f"{r.verbs()}")
        check_outputs(f"14f ({label})", r, "failed", "false")
        frag(f"14f ({label})", r, "already not healthy before this run began",
             "so there is no working version to put back. Nothing was put back.")
        ck(f"14f ({label}) no by-hand command at all", "set image deployment/api" not in norm(r.out),
           norm(r.out)[-300:])
    r = K(before="not_ready", changed="bad", st_wait=FAIL_FULL)
    frag("14f the message gives n of m ready (readyReplicas of spec.replicas)", r, "(1 of 3 ready)")
    # the undo DOES run: one unavailable pod with Available true; a scale-up in progress
    r = K(before="unavail_ok", changed="bad", st_wait=FAIL_FULL)
    check_outputs("14f one unavailable pod, Available true: healthy before, undo runs", r, "undone", "false")
    ck("14f ... one patch", r.n("patch") == 1, f"{r.verbs()}")
    r = K(before="scaling", changed="bad", st_wait=FAIL_FULL, spec_replicas=5, stat_rep=3)
    check_outputs("14f a scale-up in progress: healthy before, undo runs", r, "undone", "false")
    ck("14f ... one patch", r.n("patch") == 1, f"{r.verbs()}")


def case_14g_h():
    print("\n== case 14g-h: rule 5, an API blip and a new deadline [Wait, and keep waiting]")
    r = K(changed="good", st_wait=[{"rc": 1, "advance": 0, "out": "error: Get https://x: EOF"}, {"rc": 0}])
    if not ran("case 14g", r):
        return
    ck("14g two rollout status calls", r.n("rollout status") == 2, f"{r.verbs()}")
    ck("14g no patch, no early failure", r.n("patch") == 0 and r.rc == 0, f"rc={r.rc} {r.verbs()}")
    check_outputs("14g", r, "rolled-out", "true")
    sleeps = [c for c in r.calls if c["cmd"] == "sleep" and c["clock"] >= T0]
    ck("14g it slept 5 s between the two calls", any(c["args"] == ["5"] for c in sleeps), str(sleeps))
    r = K(changed="bad_deadline", st_wait=[{"rc": 1, "advance": 2, "out": 'error: deployment "api" exceeded its progress deadline'}])
    ck("14h a new ProgressDeadlineExceeded ends the wait early: one wait call, then the undo",
       r.verbs().count("rollout status") == 2 and r.n("patch") == 1, f"{r.verbs()}")
    check_outputs("14h", r, "undone", "false")
    ck("14h it did not wait out the 300 s", r.final_clock - T0 < 100, f"clock moved {r.final_clock - T0}")
    # settle: an old deadline condition can still be there just after the patch; the loop must go on
    r = K(changed="bad_deadline", patched="deadline_complete",
          st_wait=[{"rc": 1, "advance": 2, "out": "error: exceeded its progress deadline"}],
          st_settle=[{"rc": 1, "advance": 1, "out": "error: exceeded its progress deadline"}, {"rc": 0}])
    check_outputs("14h2 settle: the old deadline condition is still there, then passes", r, "undone", "false")
    ck("14h2 two settle calls after the patch", after_patch(r).count("rollout status") == 2, f"{r.verbs()}")


def case_14i():
    print("\n== case 14i: rule 5, a shortened wait [Timeouts: a cut wait never leads to an undo]")
    r = K(jtm=20, elapsed=1000, changed="bad", st_wait=FAIL_FULL)
    if not ran("case 14i", r):
        return
    ck("14i no patch, red", r.n("patch") == 0 and r.rc not in (0, None), f"{r.verbs()}")
    check_outputs("14i", r, "failed", "false")
    frag("14i", r, "the wait was cut from 300 s to 140 s by timeout_minutes: 20", "nothing was put back")
    ck("14i the by-hand command is printed", r.has(BYHAND), norm(r.out)[-300:])


def case_14j():
    print("\n== case 14j: rule 3, another change at the same time [Only this run changed the Deployment]")
    r = K(set_image_bump=2, changed="bad", st_wait=FAIL_FULL)
    if not ran("case 14j", r):
        return
    ck("14j generation two above the first get: no patch", r.n("patch") == 0, f"{r.verbs()}")
    check_outputs("14j", r, "failed", "false")
    frag("14j", r, "Another change reached the Deployment at the same time as this run's, so this run cannot "
         "tell its own change apart. Nothing was put back.")
    r = K(app_version="2.0", app_old="1.0", set_env_rc=1, set_env_applies=True, changed="bad", st_wait=FAIL_FULL)
    v = r.verbs()
    ck("14j set env exits 1: the Deployment is read again before anything is reported, no patch",
       "set env" in v and v[v.index("set env") + 1:].count("get deployment") >= 1 and r.n("patch") == 0
       and r.rc not in (0, None), f"{v}")
    check_outputs("14j set env failed", r, "failed", "false")
    frag("14j set env failed", r, "failed. The workload now has", "Nothing was put back, because this run "
         "cannot prove which change is its own")
    ck("14j set env failed: no annotate", r.n("annotate") == 0, f"{v}")


def case_14k():
    print("\n== case 14k: rule 4, a re-used tag [The earlier version can be named]")
    r = K(image="reg/api:v1", old="reg/api:v1", app_version="2.0", app_old="1.0", changed="bad", st_wait=FAIL_FULL)
    if not ran("case 14k", r):
        return
    ck("14k same tag, new APP_VERSION: no patch", r.n("patch") == 0, f"{r.verbs()}")
    check_outputs("14k", r, "failed", "false")
    frag("14k", r, "The image reference did not change (a re-used tag); putting back a reference cannot put back "
         "the earlier content. Nothing was put back.")
    ck("14k no by-hand command (it would set the image it already has)", "set image deployment/api" not in norm(r.out),
       norm(r.out)[-300:])
    dg = "reg/api@sha256:" + "b" * 64
    r = K(image=dg, old=dg, app_version="2.0", app_old="1.0", changed="bad", st_wait=FAIL_FULL)
    check_outputs("14k same digest reference, new APP_VERSION: the undo runs", r, "undone", "false")
    ops = r.patch_ops() or []
    ck("14k the patch holds the APP_VERSION entries and no image change",
       bool(ops) and not any(o["op"] != "test" and o["path"].endswith("/image") for o in ops), json.dumps(ops)[:300])
    ck("14k the patch still tests the image it does not change (somebody else may have rolled another one)",
       any(o["op"] == "test" and o["path"].endswith("/image") and o.get("value") == dg for o in ops),
       json.dumps(ops)[:300])


def case_14l():
    print("\n== case 14l: the by-hand notice before the wait [step 4]")
    r = K(app_version="2.0", app_old="1.0")
    if not ran("case 14l", r):
        return
    first = r.of("kubectl", "rollout")[0]["out_size"] if r.of("kubectl", "rollout") else 0
    pre = norm(r.out.encode()[:first].decode(errors="ignore"))
    ck("14l healthy before: the notice with the command is printed before the first rollout status",
       "if this run is cancelled while waiting, nothing is put back" in pre and norm(BYHAND) in pre
       and norm(NOT_RESTORE) in pre, "text before the wait: " + pre[-300:])
    r = K(before="not_ready", changed="good")
    first = r.of("kubectl", "rollout")[0]["out_size"] if r.of("kubectl", "rollout") else 0
    pre = norm(r.out.encode()[:first].decode(errors="ignore"))
    ck("14l not healthy before: the notice says nothing is put back on a cancel, without the command",
       "nothing is put back" in pre and "set image deployment/api" not in pre, "text before the wait: " + pre[-300:])


def case_14m():
    print("\n== case 14m: rollback-service mapping [rollback-service; Part 3 section 0 item 2]")
    v1, v2 = "reg/api:v1-target", "reg/api:v2-live"
    r = K(image=v1, old=v2, op="rollback", wf="rollback-service", before="not_ready", changed="bad", st_wait=FAIL_FULL)
    if not ran("case 14m", r):
        return
    ck("14m rule 2: no patch", r.n("patch") == 0, f"{r.verbs()}")
    frag("14m rule 2", r, f"The workload is on the rollback target {v1}, which did not start. The version before it "
         f"({v2}) was already failing, so there is no working version to put back. Nothing was put back.")
    ck("14m rule 2: no by-hand command", "set image deployment/api" not in norm(r.out), norm(r.out)[-300:])
    r = K(image=v1, old=v2, op="rollback", wf="rollback-service", changed="bad", st_wait=FAIL_FULL)
    check_outputs("14m undone", r, "undone", "false")
    frag("14m undone", r, f"The rollback target {v1} did not start. The workload was put back to {v2}, the version "
         "this rollback was meant to replace. It is NOT on the rollback target.")


def case_14n_o_p():
    print("\n== case 14n-p: a blip in the settle check; APP_VERSION unset; APP_VERSION unchanged")
    r = K(changed="bad", st_wait=FAIL_FULL, st_settle=[{"rc": 1, "advance": 0, "out": "error: transient"}, {"rc": 0}])
    if not ran("case 14n", r):
        return
    check_outputs("14n one API blip in the settle check, then a pass", r, "undone", "false")
    ck("14n two rollout status calls after the patch", after_patch(r).count("rollout status") == 2, f"{r.verbs()}")
    r = K(app_version="", changed="bad", st_wait=FAIL_FULL)
    ops = r.patch_ops() or []
    ck("14o APP_VERSION unset: the patch holds only the image (name test, image test, image replace)",
       bool(ops) and not any("/env/" in o["path"] for o in ops) and
       any(o["op"] == "replace" and o["path"].endswith("/image") for o in ops), json.dumps(ops)[:300])
    check_outputs("14o", r, "undone", "false")
    r = K(app_version="1.0", app_old="1.0", app_init="1.0", changed="bad", st_wait=FAIL_FULL)
    ops = r.patch_ops() or []
    ck("14p APP_VERSION set but equal to the old value (set env prints nothing): no env entry in the patch",
       bool(ops) and not any("/env/" in o["path"] for o in ops), json.dumps(ops)[:300])
    check_outputs("14p rule 3 still holds: the undo runs", r, "undone", "false")


def case_validate():
    print("\n== validate: `mode: validate` [validate.sh; Part 3 section 3 items 2 and 6]")
    r = V()
    if not ran("validate", r):
        return
    ck("validate: good inputs pass and output started_at", r.rc == 0 and re.match(r"^\d+$", r.outputs.get("started_at", "")),
       f"rc={r.rc} outputs={r.outputs}")
    ck("validate: started_at is the fake clock", r.outputs.get("started_at") == str(T0), str(r.outputs))
    ck("validate: workload_type `cron` is accepted (the workflows' own value)", V(WORKLOAD_TYPE="cron").rc == 0)
    for label, kw in (("workload_type cronjob", {"WORKLOAD_TYPE": "cronjob"}),
                      ("deploy_method flux", {"DEPLOY_METHOD": "flux"}),
                      ("rollout_timeout_seconds -1", {"ROLLOUT_TIMEOUT_SECONDS": "-1"}),
                      ("rollout_timeout_seconds 1.5", {"ROLLOUT_TIMEOUT_SECONDS": "1.5"}),
                      ("rollout_timeout_seconds abc", {"ROLLOUT_TIMEOUT_SECONDS": "abc"}),
                      ("undo_on_failure maybe", {"UNDO_ON_FAILURE": "maybe"}),
                      ("operation bogus", {"OPERATION": "bogus"}),
                      ("helm without a chart", {"DEPLOY_METHOD": "helm", "CHART": ""})):
        rr = V(**kw)
        ck(f"validate: refuses {label}", rr.rc not in (0, None), f"rc={rr.rc}")
    ck("validate: workload_type is not checked under helm (as today)", V(DEPLOY_METHOD="helm", WORKLOAD_TYPE="whatever",
                                                                       CHART="c").rc == 0)
    ck("validate: operation rollback is accepted", V(OPERATION="rollback").rc == 0)


def case_roll_inputs():
    print("\n== roll mode: required inputs [Part 3 section 3 item 2]")
    for label, kw in (("namespace", {"NS": ""}), ("svc_name", {"SVC": ""}), ("image", {"IMAGE": ""})):
        env = {"IMAGE": "reg/api:v2", "SVC": "api", "NS": "prod", "WORKLOAD_TYPE": "deployment",
               "DEPLOY_METHOD": "kubectl", "ROLLOUT_TIMEOUT_SECONDS": 300, "UNDO_ON_FAILURE": "true",
               "JOB_TIMEOUT_MINUTES": 15, "DRY_RUN": "false", "COMMIT": "", "APP_VERSION": "", "OPERATION": "deploy"}
        env.update(kw)
        if not ACTION_PRESENT:
            ck(f"roll: an empty {label} is refused before any kubectl call", False,
               "actions/roll-k8s-workload/action.yml does not exist yet")
            continue
        r = execute(env, {"svc": "api"}, dep=deployment("api"))
        ck(f"roll: an empty {label} is refused before any kubectl call", r.rc not in (0, None) and not r.of("kubectl"),
           f"rc={r.rc} calls={r.verbs()}")


# ---- unit H: the critic's twelve findings ------------------------------------------------------------
BUSY = {"rc": 1, "err": "Error: UPGRADE FAILED: another operation (install/upgrade/rollback) is in progress"}


def h_reads(r):
    return [c for c in r.calls if c["cmd"] == "helm" and c["args"][0] in ("history", "status")]


def case_h1():
    print("\n== case H1: helm_extra_args is split as the command line splits it; wait and namespace flags")
    r = H(revs=[(5, "deployed")], extra="--set replicas=2\n--wait=false")
    if not ran("case H1", r):
        return
    check_outputs("H1 --wait=false on line 2", r, "not-waited", "false")
    for label, extra in (("newline", "--set replicas=2\n--kube-context ctxA"),
                         ("tab", "--set\treplicas=2\t--kube-context\tctxA")):
        r = H(revs=[(5, "deployed")], extra=extra, upgrade=[{"rc": 1, "rev": "failed"}])
        reads = h_reads(r)
        ck(f"H1 ({label}) --kube-context reaches every Helm read ({len(reads)} reads)",
           bool(reads) and all(parse(c["args"])[1].get("--kube-context") == "ctxA" for c in reads),
           str([c["args"] for c in reads][:2]))
        frag(f"H1 ({label})", r, "helm rollback api 5 --namespace prod --kube-context ctxA --wait")
    r = H(revs=[(5, "deployed")], extra="--wait=0")
    check_outputs("H1 --wait=0", r, "refused", "false")
    ck("H1 --wait=0: no helm call at all", not r.calls, f"{[c['cmd'] for c in r.calls]}")
    frag("H1 --wait=0", r, "Nothing was changed")
    for extra in ("--namespace x", "-n x", "--namespace=x", "-nx", "--set a=b\n-n x"):
        r = H(revs=[(5, "deployed")], extra=extra)
        ck(f"H1 {extra!r} is refused before any change", r.state == "refused" and not r.of("helm", "upgrade")
           and r.rc not in (0, None), f"state={r.state} calls={[c['cmd'] for c in r.calls]}")
    r = H(extra="--wait=0", wait=0)
    ck("H1 --wait=0 with rollout_timeout_seconds 0 is not refused (the action does not wait)",
       r.state == "not-waited", f"state={r.state}")
    r = H(extra="--namespace x", dry=True)
    ck("H1 --namespace under dry_run is not refused (the action does not wait)", r.state == "dry-run",
       f"state={r.state}")


def case_h2():
    print("\n== case H2: what the run may say about new revisions after a failed upgrade")
    fail = [{"rc": 1, "err": "Error: UPGRADE FAILED: timed out"}]
    r = H(revs=[(5, "deployed")], upgrade=fail, hist_fail={"when": "after_upgrade", "text": "Error: boom"})
    if not ran("case H2", r):
        return
    check_outputs("H2a history unreadable after the failure", r, "failed", "false")
    ck("H2a never claims 'no new revision'", not r.has("Helm created no new revision"), norm(r.out)[-250:])
    frag("H2a", r, "could not tell whether Helm created a new revision",
         "See the recovery command above; nothing was rolled back", "helm history api --namespace prod")
    r = H(revs=[], upgrade=fail)
    check_outputs("H2b first install failed, release gone", r, "failed", "false")
    frag("H2b", r, "the first install of api failed and no release remains. There is no earlier release to go back to.")
    ck("H2b no recovery command", "helm rollback api" not in norm(r.out), norm(r.out)[-200:])
    r = H(revs=[(5, "deployed")], upgrade=fail, hist_fail={"when": "after_upgrade", "text": "Error: release: not found"})
    check_outputs("H2c 'release: not found' after a failure with L above 0", r, "failed", "false")
    frag("H2c", r, "could not tell whether Helm created a new revision")
    ck("H2c not the first-install sentence", not r.has("no release remains"), norm(r.out)[-200:])
    forb = [{"rc": 1, "rev": "failed", "err": 'Error: UPGRADE FAILED: replicasets is forbidden: User "x" cannot list'}]
    r = H(revs=[(5, "deployed")], upgrade=forb, hist_fail={"when": "always", "text": "Error: Kubernetes cluster unreachable"})
    check_outputs("H2d forbidden, L unknown and history unreadable", r, "failed", "false")
    ck("H2d never prints a revision number from an unknown L", not r.has("revision 0") and not r.has("Helm applied revision"),
       norm(r.out)[-250:])
    r = H(revs=[(5, "deployed")], upgrade=forb)
    check_outputs("H2e forbidden and revision L+1 seen", r, "unverified", "false")
    frag("H2e", r, "Helm applied revision 6")
    for label, kw in (("rollout_timeout_seconds 0", {"wait": 0}), ("--wait=false", {"extra": "--wait=false"})):
        r = H(revs=[(5, "deployed")], upgrade=[BUSY], **kw)
        check_outputs(f"H2f busy release with {label}", r, "refused", "false")
        frag(f"H2f ({label})", r, "another Helm operation on api is still in progress", "Nothing was changed.")
        ck(f"H2f ({label}) one upgrade only", len(r.of("helm", "upgrade")) == 1, f"{len(r.of('helm', 'upgrade'))}")


def case_h3():
    print("\n== case H3: short rollout status calls; a rollout seen complete is never undone")
    r = K(undo=False, changed="bad", st_wait=FAIL_FULL)
    if not ran("case H3", r):
        return
    t = [int(str(parse(c["args"])[1].get("--timeout")).rstrip("s")) for c in r.of("kubectl", "rollout")]
    ck("H3 every call asks for between 1 and 30 s, the first for 30", bool(t) and max(t) <= 30 and min(t) >= 1
       and t[0] == 30, str(t))
    ck("H3 the fake clock proves the whole wait is still 300 s", r.final_clock == T0 + 300,
       f"clock moved {r.final_clock - T0}")
    r = K(jtm=20, elapsed=1000, undo=False, changed="bad", st_wait=FAIL_FULL)
    ck("H3 a cut wait is still the cut total (140 s)", r.final_clock == T0 + 140, f"clock moved {r.final_clock - T0}")
    r = K(wait=45, undo=False, changed="bad", st_wait=FAIL_FULL)
    t = [int(str(parse(c["args"])[1].get("--timeout")).rstrip("s")) for c in r.of("kubectl", "rollout")]
    ck("H3 a 45 s wait: 30 s, then the time left", t[:2] == [30, 10] and r.final_clock == T0 + 45, f"{t} {r.final_clock - T0}")
    # healthy from the first read, one pod unavailable at the end: seen complete, so no undo
    # the object printed by `set image` is the first read of the changed phase, so "good" is listed twice
    r = K(changed_seq=[status("good"), status("good"), status("bad")], st_wait=FAIL_FULL)
    check_outputs("H3 seen complete during the wait, incomplete at the end", r, "unverified", "false")
    ck("H3 no patch, no annotate", r.n("patch") == 0 and r.n("annotate") == 0, f"{r.verbs()}")
    frag("H3", r, "the wait could not confirm the rollout, but the Deployment reports it complete",
         "It was seen complete during the wait.", "Nothing was undone")
    r = K(changed_seq=[status("bad")], st_wait=FAIL_FULL)
    check_outputs("H3 never seen complete: still undone", r, "undone", "false")
    r = K(changed="good", st_wait=FAIL_FULL)
    frag("H3 complete at the end too", r, "It was seen complete during the wait.")
    r = K(on_status={"image": "reg/api:OTHER"}, changed="good", st_wait=FAIL_FULL)
    check_outputs("H3 another image: superseded, not unverified", r, "superseded", "false")


def case_h4():
    print("\n== case H4: kubectl's own error line is printed")
    r = K(set_image_err='error: unable to find container named "api"')
    if not ran("case H4", r):
        return
    check_outputs("H4 set image fails", r, "failed", "false")
    frag("H4 set image", r, 'kubectl set image: error: unable to find container named "api"')
    r = K(app_version="2.0", app_old="1.0", set_env_rc=1)
    frag("H4 set env", r, "kubectl set env: error: the server answered after applying the change")
    r = K(annotate_err="Error from server (Forbidden): cannot patch annotations")
    check_outputs("H4 annotate fails", r, "unverified", "false")
    frag("H4 annotate", r, "kubectl annotate: Error from server (Forbidden): cannot patch annotations")
    r = K(get_fail={"when": "always"})
    frag("H4 get deployment", r, "kubectl get deployment: Error from server: etcdserver: request timed out")
    r = K(changed="bad", st_wait=FAIL_FULL, patch=["reject"])
    frag("H4 patch", r, "kubectl patch: Error from server (InternalError): the server could not apply the patch")
    r = K(changed="bad", st_wait=FAIL_FULL, patch=["reject"],
          patch_err="::error::INJECTED first line\nsecond line SECRET-LINE\nlast line ::warning::INJECTED")
    frag("H4 a patch error of three lines", r, "kubectl patch: last line : :warning: :INJECTED")
    ck("H4 only the last line is printed", "first line" not in r.out and "SECRET-LINE" not in r.out,
       norm(r.out)[-300:])
    ck("H4 no raw '::' from kubectl's text", "::INJECTED" not in r.out and "::warning::INJECTED" not in r.out,
       norm(r.out)[-300:])
    r = K(set_image_err="")
    ck("H4 empty stderr: no empty 'kubectl set image:' line", r.state == "rolled-out" and
       not re.search(r"kubectl set image: *$", r.out, re.M), f"state={r.state}")


def case_h5_h6():
    print("\n== case H5-H6: the patch's own status; a patch that took effect is an applied undo")
    r = K(changed="bad", st_wait=FAIL_FULL, patch=["reject"])
    if not ran("case H5", r):
        return
    frag("H5 two failed patches", r, "kubectl patch exited 1 twice")
    r = K(changed="bad", st_wait=FAIL_FULL, patch=["reject"], get_fail={"when": "after_patch"})
    check_outputs("H5 patch failed and the workload cannot be read", r, "undo-failed", "false")
    frag("H5", r, "kubectl patch exited 1 and the workload could not be read")
    r = K(app_version="2.0", app_old="1.0", changed="bad", patched="good", st_wait=FAIL_FULL, patch=["apply_then_fail"])
    check_outputs("H6 the patch applied, the client got an error", r, "undone", "false")
    ck("H6 one patch call only, then the settle check", len(r.of("kubectl", "patch")) == 1 and
       after_patch(r).count("rollout status") >= 1, f"{r.verbs()}")
    ck("H6 not reported as another change", not r.has("another change replaced"), norm(r.out)[-250:])
    frag("H6", r, "was put back to reg/api:v1 and is healthy again")
    ck("H6 the workload holds the before values (image and APP_VERSION)", r.dep is not None and
       all(stored_values(r.dep)[k].get(f) == stored_values(deployment("api", "reg/api:v1", 3, "1.0"))[k].get(f)
           for k in ("api", "sidecar", "init") for f in ("image", "env")),
       str(stored_values(r.dep)) if r.dep else "no Deployment")
    # Another change put only the image back; APP_VERSION still holds this run's value.
    r = K(app_version="2.0", app_old="1.0", changed="bad", patched="good", st_wait=FAIL_FULL,
          patch=[{"reject_after_change": {"image": "reg/api:v1"}}])
    ck("H6 the earlier image with this run's APP_VERSION is not an applied undo", r.state == "superseded"
       and r.rc not in (0, None), f"state={r.state} rc={r.rc}")


def case_h7():
    print("\n== case H7: the 30 s floor is checked before every helm upgrade that waits")
    r = H(revs=[(5, "deployed")], jtm=3, elapsed=0, hist_advance=95)
    if not ran("case H7", r):
        return
    check_outputs("H7 the history read used the time", r, "refused", "false")
    ck("H7 no helm upgrade, no zero or negative timeout", not r.of("helm", "upgrade") and not r.of("timeout"),
       f"{[c['cmd'] for c in r.calls]}")
    frag("H7", r, "less than 30 s of the job's time is left for helm upgrade; raise timeout_minutes",
         "Nothing was changed")
    r = H(revs=[(5, "deployed")], jtm=3, elapsed=0, hist_advance=70, upgrade=[BUSY, {"rc": 0, "rev": "deployed"}])
    check_outputs("H7 busy, then the read after the sleep used the time", r, "refused", "false")
    ck("H7 only the first upgrade ran", len(r.of("helm", "upgrade")) == 1, f"{len(r.of('helm', 'upgrade'))}")
    frag("H7", r, "another Helm operation on api is still in progress")
    no_forbidden("H7", r)
    for c in r.of("timeout"):
        ck("H7 every outer timeout is at least 30", int(c["args"][4].rstrip("s")) >= 30, str(c["args"]))


def case_h8():
    print("\n== case H8: a dry run prints Helm's stdout between stop-commands lines; a real run does not")
    man = "kind: Secret\n::error::boom\n::set-output name=x::y"
    r = H(dry=True, dry_stdout=man)
    if not ran("case H8", r):
        return
    m = re.search(r"^::stop-commands::([0-9a-f]{16,})$", r.out, re.M)
    ck("H8 a stop-commands line with a random token", m is not None, norm(r.out)[-250:])
    if m:
        tok = m.group(1)
        a, b = r.out.index(m.group(0)), r.out.find(f"::{tok}::")
        inner = r.out[a:b]
        ck("H8 the manifest lines sit between the stop line and the resume line",
           b > a and "kind: Secret" in inner and "::error::boom" in inner and "::set-output" in inner, r.out[-300:])
        ck("H8 the token is not guessable: two runs differ", re.search(r"^::stop-commands::(\S+)$",
           H(dry=True, dry_stdout=man).out, re.M).group(1) != tok)
    check_outputs("H8", r, "dry-run", "false")
    r = H(revs=[(5, "deployed")])
    ck("H8 a real run never prints Helm's stdout", "Happy Helming" not in r.out and "stop-commands" not in r.out,
       norm(r.out)[-200:])


def case_h9():
    print("\n== case H9: JSON larger than one argument (128 KiB) goes through files")
    pods = [{"metadata": {"name": f"p{i}", "annotations": {"pad": "x" * 8000}}, "status": {"phase": "Running"}}
            for i in range(18)]
    ev = [{"type": "Warning", "reason": "FailedScheduling", "message": "0/3 nodes SCHED-OK",
           "involvedObject": {"kind": "Pod", "name": "p3"}, "lastTimestamp": "2026-12-15T10:00:00Z"}]
    r = K(undo=False, changed="bad", st_wait=FAIL_FULL, pods=pods, events=ev)
    if not ran("case H9", r):
        return
    ck("H9 more than 128 KiB of pods JSON: the event line is still printed", "SCHED-OK" in r.out, norm(r.out)[-250:])
    ck("H9 finish removed every temp file (pods run)", r.leftover == [], str(r.leftover))
    r = K(changed="bad", patched="good", st_wait=FAIL_FULL, pad=140000)
    check_outputs("H9 a Deployment over 128 KiB: the undo patch is built and applied", r, "undone", "false")
    ck("H9 one patch", r.n("patch") == 1, f"{r.verbs()}")
    ck("H9 finish removed every temp file", r.leftover == [], str(r.leftover))


def case_h10():
    print("\n== case H10: a failed dry run; the caller's --atomic")
    r = H(revs=[(5, "deployed")], dry=True, upgrade=[{"rc": 1, "err": "Error: INSTALLATION FAILED: chart not found"}])
    if not ran("case H10", r):
        return
    check_outputs("H10 failed dry run", r, "failed", "false")
    frag("H10", r, "helm upgrade --dry-run failed. Nothing was changed.", "chart not found")
    ck("H10 no recovery command, no diagnostics, no 'revision 0'", "helm rollback" not in norm(r.out)
       and "diagnostics" not in norm(r.out) and "revision 0" not in norm(r.out) and not r.of("helm", "status"),
       norm(r.out)[-250:])
    note = "helm_extra_args asks Helm to roll back by itself; check helm history api --namespace prod to see what is live."
    for flag in ("--atomic", "--atomic=true", "--rollback-on-failure", "--rollback-on-failure=true"):
        r = H(revs=[(5, "deployed")], extra=flag, upgrade=[{"rc": 1, "rev": "failed"}])
        ck(f"H10 {flag}: neither 'NOT rolled back' nor 'nothing was rolled back'",
           not r.has("not rolled back") and not r.has("nothing was rolled back"), norm(r.out)[-300:])
        frag(f"H10 {flag}", r, note)
    r = H(revs=[(5, "deployed")], extra="--atomic", upgrade=[{"rc": 1, "rev": "failed"}],
          hist_fail={"when": "after_upgrade", "text": "Error: boom"})
    ck("H10 --atomic with an unreadable history: same", not r.has("not rolled back")
       and not r.has("nothing was rolled back") and r.has(note), norm(r.out)[-300:])
    r = H(revs=[(5, "deployed")], upgrade=[{"rc": 1, "rev": "failed"}])
    frag("H10 without --atomic the old words stay", r, "NOT rolled back. To go back:",
         "nothing was rolled back")


def case_h11_h12():
    print("\n== case H11-H12: validate checks dry_run, namespace and svc_name")
    if not ACTION_PRESENT:
        ck("H11 validate needs the action", False, "no action")
        return
    for v in ("True", "1", "yes", ""):
        ck(f"H11 dry_run {v!r} is refused", V(DRY_RUN=v).rc not in (0, None))
    ck("H11 dry_run true and false pass", V(DRY_RUN="true").rc == 0 and V(DRY_RUN="false").rc == 0)
    ck("H11 helm: dry_run 'True' is refused too", V(DEPLOY_METHOD="helm", CHART="c", DRY_RUN="True").rc not in (0, None))
    ck("H12 an empty namespace is refused in mode validate", V(NS="").rc not in (0, None))
    ck("H12 an empty svc_name is refused in mode validate (kubectl)", V(SVC="").rc not in (0, None))
    ck("H12 helm: an empty namespace is refused", V(DEPLOY_METHOD="helm", CHART="c", NS="").rc not in (0, None))
    ck("H12 helm: an empty svc_name is allowed when the release is named",
       V(DEPLOY_METHOD="helm", CHART="c", SVC="", RELEASE="rel").rc == 0)
    for name in WORKFLOWS:
        _, steps = wf_steps(name)
        val = [s for s in steps if str(s.get("uses", "")).startswith(PIN) and (s.get("with") or {}).get("mode") == "validate"]
        w = (val[0].get("with") or {}) if val else {}
        ck(f"H12 {name}: the validate step passes namespace and svc_name", "namespace" in w and "svc_name" in w, str(w))


# ---- unit P: the second review's findings (v8.0.1) -----------------------------------------------------
def action_env(step_id, with_):
    """The env a step of action.yml gives its script for these inputs, read from action.yml itself, so a
    value the script needs but the action does not pass is seen here."""
    doc = yaml.safe_load((ACTION / "action.yml").read_text())
    vals = {k: str(v.get("default", "")) for k, v in doc["inputs"].items()}
    vals.update({k: str(v) for k, v in with_.items()})
    step = next(s for s in doc["runs"]["steps"] if s.get("id") == step_id)
    env = {}
    for k, expr in step["env"].items():
        one = re.fullmatch(r"\$\{\{ inputs\.(\w+) \}\}", expr)
        alt = re.fullmatch(r"\$\{\{ inputs\.(\w+) != '' && inputs\.\1 \|\| inputs\.(\w+) \}\}", expr)
        if one:
            env[k] = vals[one.group(1)]
        elif alt:
            env[k] = vals[alt.group(1)] or vals[alt.group(2)]
        else:
            raise SystemExit(f"action.yml {step_id}.env.{k}: expression not understood: {expr}")
    return env


def AV(**with_):
    """`mode: validate` through action.yml's own env block."""
    return execute(action_env("validate", {"mode": "validate", **with_}), {}, mode="validate")


def case_p1():
    print("\n== case P1: mode validate refuses what mode roll would refuse in helm_extra_args")
    base = {"deploy_method": "helm", "helm_chart": "c", "namespace": "prod", "svc_name": "api"}
    ck("P1 good helm inputs pass", AV(**base, helm_extra_args="--set a=b --timeout 5m").rc == 0)
    for extra in ("--namespace prod", "--namespace=prod", "-n prod", "-nprod", "--set a=b\n-n prod",
                  "--wait=0", "--wait=maybe"):
        r = AV(**base, helm_extra_args=extra)
        ck(f"P1 {extra!r} is refused, one ::error:: line, no started_at", r.rc not in (0, None)
           and r.out.count("::error::") == 1 and "started_at" not in r.outputs, f"rc={r.rc} out={r.out[-200:]}")
        ck(f"P1 {extra!r}: allowed with dry_run true (the action does not wait)",
           AV(**base, helm_extra_args=extra, dry_run="true").rc == 0)
        ck(f"P1 {extra!r}: allowed with rollout_timeout_seconds 0",
           AV(**base, helm_extra_args=extra, rollout_timeout_seconds="0").rc == 0)
    no_name = {**base, "svc_name": ""}
    r = AV(**no_name)
    ck("P1 helm_release and svc_name both empty: refused", r.rc not in (0, None), f"rc={r.rc}")
    frag("P1 no release name", r, "helm_release")
    ck("P1 helm_release set, svc_name empty: passes", AV(**no_name, helm_release="rel").rc == 0)
    ck("P1 kubectl ignores helm_extra_args", AV(namespace="prod", svc_name="api", helm_extra_args="--wait=0").rc == 0)
    cwd_star = AV(**base, helm_extra_args="--set a=*")
    ck("P1 a '*' in helm_extra_args is not expanded and passes", cwd_star.rc == 0, cwd_star.out[-200:])
    for name in WORKFLOWS:
        _, steps = wf_steps(name)
        w = {m: next((s["with"] for s in steps if str(s.get("uses", "")).startswith(PIN)
                      and (s.get("with") or {}).get("mode") == m), {}) for m in ("validate", "roll")}
        for k in ("helm_release", "helm_extra_args", "dry_run"):
            ck(f"P1 {name}: the validate step passes {k}, the same value as the roll step",
               bool(w["validate"].get(k)) and w["validate"].get(k) == w["roll"].get(k),
               f"{w['validate'].get(k)} vs {w['roll'].get(k)}")


def case_p2():
    print("\n== case P2: the usage example of docs/roll-k8s-workload.md works as written")
    text = (ROOT / "docs" / "roll-k8s-workload.md").read_text()
    steps = yaml.safe_load(re.search(r"```yaml\n(.*?)```", text, re.S).group(1))
    ck("P2 the example has two steps: validate, then roll", [s["with"]["mode"] for s in steps] == ["validate", "roll"],
       str(steps))
    v, roll = steps
    r = AV(**{k: x for k, x in v["with"].items() if k != "mode"})
    ck("P2 the validate step passes", r.rc == 0, r.out[-200:])
    ck("P2 started_at is read from the validate step's own id",
       roll["with"].get("started_at") == "${{ steps.%s.outputs.started_at }}" % v.get("id"),
       f"id={v.get('id')} started_at={roll['with'].get('started_at')}")
    known = set(yaml.safe_load((ACTION / "action.yml").read_text())["inputs"])
    ck("P2 every input in the example exists in action.yml", set(v["with"]) | set(roll["with"]) <= known,
       str((set(v["with"]) | set(roll["with"])) - known))


def case_p3():
    print("\n== case P3: a busy release without a known budget is retried for rollout_timeout_seconds at most")
    for label, kw in (("no job_timeout_minutes", {"jtm": ""}),):
        r = H(revs=[(5, "deployed")], upgrade=[BUSY], wait=120, **kw)
        check_outputs(f"P3 {label}", r, "refused", "false")
        ck(f"P3 {label}: it retried, and stopped within 120 s", len(r.of("helm", "upgrade")) > 3 and
           r.final_clock - T0 <= 120, f"{len(r.of('helm', 'upgrade'))} upgrades, {r.final_clock - T0} s")
        frag(f"P3 {label}", r, "another Helm operation on api is still in progress")
    r = H(revs=[(5, "deployed")], upgrade=[BUSY, BUSY, {"rc": 0, "rev": "deployed"}], wait=120, jtm="")
    check_outputs("P3 the other operation ends in time", r, "rolled-out", "true")


def case_p4():
    print("\n== case P4: the last seconds of a wait are asked, not slept away")
    r = K(wait=420, jtm=60, changed="good", st_wait=[{"rc": 1, "advance": "timeout", "healthy_at": T0 + 417}])
    check_outputs("P4 healthy at 417 s of 420", r, "rolled-out", "true")
    ck("P4 the total is not longer than 420 s", r.final_clock <= T0 + 420, f"{r.final_clock - T0}")
    r = K(wait=420, jtm=60, undo=False, changed="bad", st_wait=FAIL_FULL)
    ck("P4 never healthy: the total is still 420 s", r.final_clock == T0 + 420, f"{r.final_clock - T0}")
    t = [int(str(parse(c["args"])[1].get("--timeout")).rstrip("s")) for c in r.of("kubectl", "rollout")]
    ck("P4 the last call asks for the 2 s that are left", t[-1] == 2, str(t))
    sleeps_ok("P4", r, T0 + 420)
    quick = [{"rc": 1, "advance": 0, "out": "error: the server is busy"}]
    r = K(wait=12, jtm=60, undo=False, changed="bad", st_wait=quick)
    ck("P4 calls that fail at once: the whole 12 s are used, no busy loop", r.final_clock == T0 + 12 and
       len(r.of("kubectl", "rollout")) <= 6, f"{len(r.of('kubectl', 'rollout'))} calls, {r.final_clock - T0} s")
    r = K(wait=420, jtm=60, changed="bad", patched="bad", st_wait=FAIL_FULL,
          st_settle=[{"rc": 1, "advance": "timeout", "healthy_at": T0 + 837}])
    check_outputs("P4 the settle check: healthy at 417 s of 420", r, "undone", "false")


def case_p5():
    print("\n== case P5: only a refused read means 'applied but not allowed to check'")
    def f(text, extra=""):
        return H(revs=[(5, "deployed")], extra=extra, upgrade=[{"rc": 1, "rev": "failed", "err":
                                                               "Error: UPGRADE FAILED: " + text}])
    who = 'is forbidden: User "x" cannot %s resource "%s" in API group "apps" in the namespace "prod"'
    for verb in ("get", "list", "watch"):
        r = f("replicasets.apps " + who % (verb, "replicasets"))
        check_outputs(f"P5 cannot {verb}", r, "unverified", "false")
    for verb in ("create", "patch", "update", "delete"):
        r = f('ingresses "api" ' + who % (verb, "ingresses"))
        check_outputs(f"P5 cannot {verb}", r, "failed", "false")
        ck(f"P5 cannot {verb}: no claim that Helm applied the revision", not r.has("Helm applied revision"),
           norm(r.out)[-250:])
    r = f("replicasets.apps " + who % ("list", "replicasets") + '; ingresses "api" ' + who % ("create", "ingresses"))
    check_outputs("P5 a refused read and a refused write", r, "failed", "false")
    r = f('could not get information about the resource Ingress "api" in namespace "prod": ingresses "api" ' +
          who % ("get", "ingresses"))
    check_outputs("P5 the read just before the apply was refused", r, "failed", "false")
    for hook, state in (("pre-upgrade", "failed"), ("pre-install", "failed"), ("post-upgrade", "unverified")):
        r = f(f"{hook} hooks failed: jobs.batch " + who % ("list", "jobs"))
        check_outputs(f"P5 {hook} hooks failed on a refused read", r, state, "false")
    r = f('pods "api" is forbidden: exceeded quota: q')
    check_outputs("P5 a quota refusal", r, "failed", "false")
    r = f("replicasets.apps " + who % ("list", "replicasets"), extra="--atomic")
    check_outputs("P5 a refused read with --atomic", r, "unverified", "false")
    last = [x for x in r.out.splitlines() if x.startswith("::error::")][-1:]
    ck("P5 --atomic: the closing line says Helm may have rolled back",
       bool(last) and norm("helm_extra_args asks Helm to roll back by itself") in norm(last[0]), str(last))


def case_p6():
    print("\n== case P6: every true spelling of --atomic and --rollback-on-failure")
    note = "helm_extra_args asks Helm to roll back by itself"
    fail = [{"rc": 1, "rev": "failed"}]
    for flag in ("--atomic", "--rollback-on-failure"):
        for v in ("1", "t", "T", "true", "TRUE", "True"):
            r = H(revs=[(5, "deployed")], extra=f"{flag}={v}", upgrade=fail)
            ck(f"P6 {flag}={v}", r.has(note) and not r.has("rolled back.") and not r.has("not rolled back"),
               norm(r.out)[-250:])
        for v in ("0", "f", "F", "false", "FALSE", "False"):
            r = H(revs=[(5, "deployed")], extra=f"{flag} {flag}={v}", upgrade=fail)
            ck(f"P6 {flag} then {flag}={v}: off again", not r.has(note) and r.has("NOT rolled back"),
               norm(r.out)[-250:])


def case_p7():
    print("\n== case P7: an undo request that failed, with no read after it, is unknown")
    for label, patch in (("applied", ["apply_then_fail"]), ("rejected", ["reject"])):
        r = K(changed="bad", st_wait=FAIL_FULL, patch=patch, get_fail={"when": "after_patch"})
        check_outputs(f"P7 {label}", r, "undo-failed", "false")
        frag(f"P7 {label}", r, "unknown whether the undo was applied",
             "kubectl patch exited 1 and the workload could not be read", BYHAND)
        ck(f"P7 {label}: no claim about what the workload holds", not r.has("the undo was not applied")
           and not r.has("still has") and not r.has("the workload holds reg/api"), norm(r.out)[-350:])
        ck(f"P7 {label}: output image is empty", r.outputs.get("image") == "", str(r.outputs))


def case_p10():
    print("\n== case P10: dry_run true is never turned into a real upgrade by helm_extra_args")
    base = {"deploy_method": "helm", "helm_chart": "c", "namespace": "prod", "svc_name": "api", "dry_run": "true"}
    for v in ("none", "false", "0", "f", "", "unset", "maybe"):
        extra = f"--set a=b --dry-run={v}"
        r = H(dry=True, extra=extra)
        check_outputs(f"P10 --dry-run={v}", r, "refused", "false")
        ck(f"P10 --dry-run={v}: no helm upgrade", not r.of("helm", "upgrade"), str(r.calls[:2]))
        ck(f"P10 --dry-run={v}: refused in mode validate too", AV(**base, helm_extra_args=extra).rc not in (0, None))
    for flag in ("--dry-run", "--dry-run=client", "--dry-run=server", "--dry-run=true"):
        r = H(dry=True, extra=flag)
        check_outputs(f"P10 {flag} is still a dry run", r, "dry-run", "false")
        ck(f"P10 {flag}: passes mode validate", AV(**base, helm_extra_args=flag).rc == 0)


def main():
    sys.stdout.reconfigure(line_buffering=True)
    print("run_roll_k8s_workload_tests: " + ("against actions/roll-k8s-workload scripts" if ACTION_PRESENT
                                              else "against TODAY's inline bodies (the action is absent)"))
    if not real_bash_ok():
        print("REFUSED: bash is older than 4.4 (macOS /bin/bash is 3.2). Run under Docker, e.g.\n"
              '  docker run --rm --init -v "$PWD":/w -w /w rkw-d1:local python3 tests/run_roll_k8s_workload_tests.py')
        return 2
    selfchecks()
    for fn in (case_1, case_2, case_3, case_4, case_5, case_6, case_7, case_8, case_9, case_9c, case_9d,
               case_9e, case_9f, case_9g_h_i, case_10, case_11, case_12, case_14a, case_14b, case_14c_d_e,
               case_14f, case_14g_h, case_14i, case_14j, case_14k, case_14l, case_14m, case_14n_o_p,
               case_validate, case_roll_inputs, case_h1, case_h2, case_h3, case_h4, case_h5_h6, case_h7,
               case_h8, case_h9, case_h10, case_h11_h12, case_p1, case_p2, case_p3, case_p4, case_p5, case_p6,
               case_p7, case_p10):
        fn()
    case_11_states()
    case_13()
    nfail = len(FAILURES)
    print(f"\nexamined {RUNS} script executions in {CHECKS} checks across {len(WORKFLOWS)} workflows; "
          f"{nfail} failed")
    if RUNS == 0 or CHECKS == 0:
        print("FAIL: nothing was examined")
        return 1
    return 1 if nfail else 0


if __name__ == "__main__":
    sys.exit(main())
