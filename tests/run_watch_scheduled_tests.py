#!/usr/bin/env python3
"""Self-test for .github/workflows/watch-scheduled.yml (docs/watch-scheduled.md, "Test cases", W1 to W31).

The workflow's two `run:` steps are executed under `bash -eo pipefail`, with `env:` evaluated from the
workflow's own expressions, against a fake `gh` first on PATH. The fake keeps a repository in one WORLD
file, runs the shipped `--jq` texts with the real jq, page by page, logs every call, and lets a write
change the world. `NOW` (epoch seconds) is the clock.

Every case that gets through all reads asserts the exit code, the `verdict:` line of each file, the summary
line with its nine numbers and the exact list of write calls. A case that ends on a bad input or a failed
read has no verdict and no summary line: it asserts the exit code, the error line and the write calls.

Usage:  python3 tests/run_watch_scheduled_tests.py     (PyYAML and jq needed)
"""
import calendar
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from urllib.parse import quote

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_deploy_split_tests import _str, ev  # noqa: E402  the expression evaluator

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows" / "watch-scheduled.yml"
DOC = ROOT / "docs" / "watch-scheduled.md"

REPO = "o/r"
BOT = "github-actions[bot]"
RUN_URL = "https://github.example/o/r/actions/runs/42"
DIR = ".github/workflows/"
DAILY = "23 5 * * *"
FOOT = (f"Reported by {RUN_URL}. The watch comments here while the problem lasts and closes the issue "
        "when a scheduled run is green again.")
SELF_MARK = "<!-- watch-scheduled:v1 workflow=self -->"
SELF_TEXT = (f"The watch run {RUN_URL} failed: scheduled workflows were not checked in that run, or a notice "
             "could not be written. Read its log. Until a watch run is green again, a failed or missing "
             "scheduled run may go unreported.")
SELF_GREEN = f"The watch ran green again: {RUN_URL}. Closing."
SUMMARY = re.compile(r"^watched (\d+) workflows: (\d+) with a problem, (\d+) green, (\d+) without a verdict; "
                     r"issues opened (\d+), commented (\d+), closed (\d+); write failures (\d+); "
                     r"merge time unread (\d+)$", re.M)
VERDICT = re.compile(r"^verdict: (.+) (disabled|unreadable|failed|stuck|missed|green|no-verdict) (\S+)$", re.M)

FAILURES = []

FAKE_GH = r'''
import json, os, subprocess, sys, time
from urllib.parse import parse_qs, unquote, urlsplit

def main(argv):
    with open(os.environ["CALLS"], "a") as f:
        f.write(json.dumps(argv) + "\n")
    w = json.load(open(os.environ["WORLD"]))
    assert argv[0] == "api", argv
    paginate, jq, method, fields, raw, path, i = False, None, "GET", [], False, None, 1
    while i < len(argv):
        a = argv[i]
        if a == "--paginate":
            paginate = True
        elif a == "--jq":
            jq, i = argv[i + 1], i + 1
        elif a == "-H":
            raw, i = raw or "raw" in argv[i + 1], i + 1
        elif a == "-X":
            method, i = argv[i + 1], i + 1
        elif a in ("-f", "-F"):
            fields.append(argv[i + 1])
            i += 1
        elif path is None and not a.startswith("-"):
            path = a
        else:
            sys.exit("fake gh: unknown argument " + a)
        i += 1
    url = urlsplit(path)
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    parts = url.path.split("/")
    if parts[0] != "repos" or "/".join(parts[1:3]) != w["repo"]:
        sys.exit("fake gh: another repository: " + path)
    rest = [unquote(p) for p in parts[3:]]

    key = None
    if method == "GET":
        if not rest:
            key = "R1"
        elif rest == ["actions", "workflows"]:
            key = "R2"
        elif rest == ["contents", ".github", "workflows"]:
            key = "R3"
        elif rest[:1] == ["contents"]:
            key = "R4"
        elif rest[:2] == ["actions", "workflows"] and rest[3:] == ["runs"]:
            key = "R5"
        elif rest == ["commits"]:
            key = "R6"
        elif rest[:1] == ["commits"] and rest[2:] == ["pulls"]:
            key = "R7"
        elif rest == ["issues"]:
            key = "R8"
        elif rest[:1] == ["issues"] and rest[2:] == ["comments"]:
            key = "R9"
    elif method == "POST" and rest == ["issues"]:
        key = "open"
    elif method == "POST" and rest[:1] == ["issues"] and rest[2:] == ["comments"]:
        key = "comment"
    elif method == "PATCH" and rest[:1] == ["issues"] and len(rest) == 2:
        key = "close"
    if key is None:
        sys.exit("fake gh: unknown call " + method + " " + path)

    known = {"R2": "per_page", "R3": "ref", "R4": "ref", "R5": "event per_page", "R6": "path sha per_page",
             "R8": "state per_page", "R9": "per_page"}
    if set(q) - set(known.get(key, "").split()):
        sys.exit("fake gh: a query filter it does not honour: " + path)

    counts = w.setdefault("counts", {})
    counts[key] = counts.get(key, 0) + 1
    def save():
        json.dump(w, open(os.environ["WORLD"], "w"))
    save()
    if key in w.get("sleep", {}):
        time.sleep(w["sleep"][key])
    fail = w.get("fail", {})
    code = fail.get(key) or fail.get("%s#%d" % (key, counts[key]))
    if code:
        sys.stderr.write("gh: boom (HTTP 500)\n")
        sys.exit(code)

    f = {}
    for field in fields:
        k, v = field.split("=", 1)
        if k == "assignees[]":
            f.setdefault("assignees", []).append(v)
        else:
            f[k] = v
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(os.environ["NOW"])))
    pages = None
    if key == "R1":
        data = {"default_branch": w["branch"]}
    elif key == "R2":
        pages, wrap = w["entries"], lambda p: {"total_count": len(w["entries"]), "workflows": p}
    elif key in ("R3", "R4"):
        if q.get("ref") != w["branch"]:
            sys.exit("fake gh: not the default branch: " + path)
        if key == "R3":
            data = [{"type": "file", "path": p} for p in w["files"]] + [{"type": "dir", "path": p} for p in w["dirs"]]
        else:
            text = w["files"].get("/".join(rest[1:]))
            if text is None or not raw:
                sys.exit("fake gh: 404 " + path)
            sys.stdout.write(text)
            return
    elif key == "R5":
        runs = [r for r in w["runs"].get(rest[2], []) if r["event"] == q.get("event", r["event"])]
        runs.sort(key=lambda r: r["created_at"], reverse=True)
        pages, wrap = runs, lambda p: {"total_count": len(runs), "workflow_runs": p}
    elif key == "R6":
        if q.get("sha") != w["branch"]:
            sys.exit("fake gh: not the default branch: " + path)
        c = w["commits"].get(q["path"])
        data = [{"sha": c["sha"], "commit": {"committer": {"date": c["date"]}}}] if c else []
    elif key == "R7":
        data = w["pulls"].get(rest[1], [])
    elif key == "R8":
        wanted = q.get("state", "open")  # GitHub's default
        opened = [{k: v for k, v in i.items() if k != "comments"} for i in w["issues"]
                  if wanted in ("all", i["state"])]
        pages, wrap = opened, lambda p: p
    elif key == "R9":
        issue = [i for i in w["issues"] if i["number"] == int(rest[1])][0]
        pages, wrap = issue["comments"], lambda p: p
    elif key == "open":
        if w.get("refuse_assignees") and f.get("assignees"):
            sys.stderr.write("gh: Validation Failed (HTTP 422)\n")
            sys.exit(1)
        number = max([i["number"] for i in w["issues"]] + [0]) + 1
        got = [] if w.get("drop_assignees") else f.get("assignees", [])
        issue = {"number": number, "state": "open", "title": f["title"], "body": f["body"], "created_at": now,
                 "user": {"login": "github-actions[bot]"}, "comments": []}
        w["issues"].append(issue)
        save()
        data = {"number": number, "assignees": [{"login": a} for a in got]}
    else:
        issue = [i for i in w["issues"] if i["number"] == int(rest[1])][0]
        if key == "comment":
            issue["comments"].append({"user": {"login": "github-actions[bot]"}, "body": f["body"]})
        else:
            issue["state"] = f["state"]
        save()
        data = {"number": issue["number"]}

    if pages is None:
        out = [data]
    else:
        n = int(q.get("per_page", 30))
        out = [wrap(pages[s:s + n]) for s in range(0, max(len(pages), 1), n)]
        if not paginate:
            out = out[:1]
    for page in out:
        if jq is None:
            print(json.dumps(page))
        else:
            sys.stdout.flush()
            p = subprocess.run(["jq", "-rc", jq], input=json.dumps(page), text=True)
            if p.returncode:
                sys.exit(p.returncode)

main(sys.argv[1:])
'''

# --------------------------------------------------------------------------
# time and the world


def at(month, day, clock="00:00", year=2026):
    h, m = clock.split(":")
    return calendar.timegm((year, month, day, int(h), int(m), 0))


def D(day, clock="00:00"):
    """June 2026; June 1 is a Monday."""
    return at(6, day, clock)


NOW = D(10, "09:00")


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def utc(t):
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(t))


def a_run(rid, created, conclusion="success", status="completed", started=None, attempt=1, event="schedule"):
    return {"id": rid, "created_at": iso(created), "run_started_at": iso(started) if started else None,
            "run_attempt": attempt, "status": status, "conclusion": conclusion if status == "completed" else None,
            "event": event, "html_url": url(rid)}


def url(rid):
    return f"https://github.example/o/r/actions/runs/{rid}"


def text_of(*crons, tz=None):
    out = "name: x\non:\n  schedule:\n"
    for c in crons:
        out += f"    - cron: '{c}'\n" + (f"      timezone: '{tz}'\n" if tz else "")
    return out + "jobs: {}\n"


def world(*workflows, **extra):
    w = {"repo": REPO, "branch": "main", "entries": [], "files": {}, "dirs": [], "runs": {}, "commits": {},
         "pulls": {}, "issues": []}
    for n, (name, spec) in enumerate(workflows, 100):
        path = DIR + name
        w["files"][path] = spec.get("text") or text_of(spec.get("cron", DAILY))
        if spec.get("state", "active") is not None:
            w["entries"].append({"id": n, "path": path, "state": spec.get("state", "active")})
        w["runs"][str(n)] = spec.get("runs", [])
        w["commits"][path] = {"sha": f"sha{n}", "date": iso(spec.get("changed", D(1)))}
    w.update(extra)
    return w


def wf(name, **spec):
    return name, spec


def green(name, rid=1, **spec):
    return wf(name, runs=[a_run(rid, D(10, "05:23"))], **spec)


def failed(name, rid=2, **spec):
    return wf(name, runs=[a_run(rid, D(10, "05:23"), "failure")], **spec)


def mark(name):
    return f"<!-- watch-scheduled:v1 workflow={quote(DIR + name, safe='/')} -->"


def report(kind, fact, after, when):
    return f"<!-- watch-scheduled:v1 report kind={kind} fact={fact} after={after} at={when} -->"


def note(line, kind, fact, after, when=NOW):
    return f"{line}\n\n{FOOT}\n\n{report(kind, fact, after, when)}"


def l_failed(name, rid, started, conclusion="failure", attempt=1):
    return (f"The scheduled run {url(rid)} of `{name}` ended as {conclusion} (attempt {attempt}, "
            f"started {utc(started)}).")


def l_stuck(name, rid, started, status="queued"):
    return (f"The scheduled run {url(rid)} of `{name}` has not finished since {utc(started)} (status {status}). "
            "It may be waiting for a runner or for an approval.")


def l_missed(name, since, crons, due, grace=120):
    return (f"No scheduled run of `{name}` has started since {since}. Its schedule ({crons}) was due at "
            f"{utc(due)} and the watch allows {grace} minutes.")


def l_green(name, rid):
    return f"Green again: the scheduled run {url(rid)} of `{name}` ended as success. Closing."


def l_off(name, state):
    return (f"GitHub reports `{name}` as {state}, so its schedule does not fire. If that is intended, add the "
            "file to the watch's exclude input.")


def l_unwatched(name):
    return f"`{name}` is no longer watched (removed, excluded or without a schedule). Closing."


def issue(number, name, kind="failed", fact="2.1", after=D(10, "05:23"), when=D(10, "08:00"), comments=(),
          user=BOT, body=None, created=D(10, "08:00")):
    head = SELF_MARK if name == "self" else mark(name)
    return {"number": number, "state": "open", "user": {"login": user}, "created_at": iso(created),
            "title": "t", "body": body or f"{head}\n\nx\n\n{report(kind, fact, after, when)}",
            "comments": [{"user": {"login": u}, "body": b} for u, b in comments]}


def opened(name, line, kind, fact, after, when=NOW, assignees=(), title=None):
    fields = {"title": title or f"Scheduled workflow {name} needs attention",
              "body": f"{mark(name)}\n\n{note(line, kind, fact, after, when)}"}
    if assignees:
        fields["assignees[]"] = list(assignees)
    return ("POST", f"repos/{REPO}/issues", fields)


def commented(number, body):
    return ("POST", f"repos/{REPO}/issues/{number}/comments", {"body": body})


def closed(number, reason="completed"):
    return ("PATCH", f"repos/{REPO}/issues/{number}", {"state": "closed", "state_reason": reason})


# --------------------------------------------------------------------------
# running the shipped steps


def workflow():
    assert WF.is_file(), "step not found: not implemented yet (.github/workflows/watch-scheduled.yml)"
    return yaml.safe_load(WF.read_text())


def declared(doc):
    return (doc.get("on") or doc.get(True))["workflow_call"]["inputs"]


def steps_of(doc):
    jobs = list(doc["jobs"].values())
    assert len(jobs) == 1, f"the workflow has {len(jobs)} jobs, expected one"
    return jobs[0]["steps"]


def writes_of(calls):
    out = []
    for c in calls:
        if "-X" not in c:
            continue
        method = c[c.index("-X") + 1]
        path = next(a for a in c[1:] if a.startswith("repos/"))
        fields = {}
        for i, a in enumerate(c):
            if a in ("-f", "-F"):
                k, v = c[i + 1].split("=", 1)
                if k == "assignees[]":
                    fields.setdefault(k, []).append(v)
                else:
                    fields[k] = v
        out.append((method, path, fields))
    return out


def run(w, now=NOW, step=0, env=None, ref=f"{REPO}/{DIR}watch.yml@refs/heads/main", **inputs):
    """Run one step of the workflow in the world `w`, which the writes change."""
    doc = workflow()
    given = {k: v.get("default", "") for k, v in declared(doc).items()}
    given.update(inputs)
    gh = {"repository": REPO, "server_url": "https://github.example", "run_id": "42", "token": "t"}
    the_step = steps_of(doc)[step]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        (tmp / "gh.py").write_text(FAKE_GH)
        for name, body in (("gh", f'exec "{sys.executable}" "{tmp / "gh.py"}" "$@"'),
                           ("python3", f'exec "{sys.executable}" "$@"')):
            p = tmp / "bin" / name
            p.write_text(f"#!/bin/sh\n{body}\n")
            p.chmod(0o755)
        (tmp / "world.json").write_text(json.dumps(w))
        (tmp / "calls").write_text("")
        e = dict(os.environ)
        for k in ("GH_CALL_TIMEOUT", "GH_BUDGET"):
            e.pop(k, None)
        e.update(PATH=f"{tmp / 'bin'}:{e['PATH']}", WORLD=str(tmp / "world.json"), CALLS=str(tmp / "calls"),
                 GITHUB_STEP_SUMMARY=str(tmp / "summary"), GITHUB_WORKFLOW_REF=ref, NOW=str(now))
        for k, v in (the_step.get("env") or {}).items():  # one expression at a time: ev reads "a }}/${{ b" as one
            e[k] = re.sub(r"\$\{\{.*?\}\}", lambda m: _str(ev(m.group(0), given, {}, gh)), str(v))
        e.update(env or {})
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", the_step["run"]],
                           capture_output=True, text=True, env=e, cwd=tmp, timeout=120)
        w.clear()
        w.update(json.loads((tmp / "world.json").read_text()))
        w.pop("counts", None)
        out = p.stdout + p.stderr
        calls = [json.loads(x) for x in (tmp / "calls").read_text().splitlines()]
        return {"rc": p.returncode, "out": out, "calls": calls, "writes": writes_of(calls),
                "summary": (tmp / "summary").read_text() if (tmp / "summary").exists() else "",
                "errors": [x for x in out.splitlines() if x.startswith("::error::")],
                "warnings": [x for x in out.splitlines() if x.startswith("::warning::")]}


def check(label, got, want, r=None):
    if got != want:
        extra = f"\n     output: {r['out'][-900:]}" if r else ""
        FAILURES.append(f"{label}\n     got: {got!r}\n    want: {want!r}{extra}")


def expect(label, r, verdicts, numbers, writes, rc=0):
    """The four assertions of a run that got through all reads."""
    check(f"{label}: exit code", r["rc"], rc, r)
    check(f"{label}: verdict lines", {f: f"{v} {fact}" for f, v, fact in VERDICT.findall(r["out"])}, verdicts, r)
    found = [tuple(int(n) for n in m) for m in SUMMARY.findall(r["out"])]
    check(f"{label}: summary line", found, [numbers], r)
    check(f"{label}: write calls", r["writes"], writes, r)


def stops(label, r, errors, writes=()):
    """A run that ends on a bad input or a failed read."""
    check(f"{label}: exit code", r["rc"], 1, r)
    check(f"{label}: error lines", r["errors"], errors, r)
    check(f"{label}: write calls", r["writes"], list(writes), r)
    check(f"{label}: no verdict and no summary line", (VERDICT.findall(r["out"]), SUMMARY.findall(r["out"])),
          ([], []), r)


# --------------------------------------------------------------------------


def w01_shape():
    doc = workflow()
    check("the inputs", {k: (v.get("type"), v.get("default"), v.get("required", False))
                         for k, v in declared(doc).items()},
          {"exclude": ("string", "", False), "grace_minutes": ("number", 120, False),
           "assignees": ("string", "", False), "dry_run": ("boolean", False, False)})
    trigger = doc.get("on") or doc.get(True)
    check("workflow_call only", list(trigger), ["workflow_call"])
    check("no outputs", sorted(trigger["workflow_call"]), ["inputs"])
    check("top-level permissions", doc.get("permissions"), {"contents": "read"})
    check("concurrency", doc.get("concurrency"),
          {"group": "watch-scheduled-${{ github.repository }}", "cancel-in-progress": False})
    check("a WORKFLOW_VERSION stamp", bool(re.match(r"v\d+\.\d+\.\d+$", (doc.get("env") or {}).get("WORKFLOW_VERSION", ""))), True)
    check("one job, watch", list(doc["jobs"]), ["watch"])
    job = doc["jobs"]["watch"]
    check("the job's permissions", job.get("permissions"),
          {"actions": "read", "contents": "read", "issues": "write", "pull-requests": "read"})
    check("job keys", sorted(job), ["name", "permissions", "runs-on", "steps", "timeout-minutes"])
    check("job name, runner, limit", (job.get("name"), job.get("runs-on"), job.get("timeout-minutes")),
          ("watch scheduled workflows", "ubuntu-latest", 10))
    steps = job["steps"]
    check("the steps", [s.get("name") for s in steps], ["Watch scheduled workflows", "Report a failed watch"])
    check("no step has uses:", [s for s in steps if "uses" in s], [])
    check("every step is bash", [s.get("shell") for s in steps], ["bash", "bash"])
    check("no expression inside a run body", [s["name"] for s in steps if "${{" in s.get("run", "")], [])
    check("step ids and conditions", [(s.get("id"), s.get("if")) for s in steps],
          [("watch", None), (None, "${{ failure() }}")])
    check("step 1 env", sorted(steps[0].get("env") or {}),
          ["ASSIGNEES", "DRY_RUN", "EXCLUDE", "GH_TOKEN", "GRACE_MINUTES", "REPO", "RUN_URL"])
    check("step 2 env", sorted(steps[1].get("env") or {}), ["ASSIGNEES", "DRY_RUN", "GH_TOKEN", "REPO", "RUN_URL"])
    check("no secret", "secrets." in WF.read_text(), False)


def w02_conclusions():
    bad = ["failure", "cancelled", "timed_out", "startup_failure", "action_required", "stale"]
    names = [f"c{n}.yml" for n in range(9)]
    conclusions = bad + ["success", "skipped", "neutral"]
    w = world(*[wf(n, runs=[a_run(10 + i, D(10, "05:23"), c, started=D(10, "05:25"))])
                for i, (n, c) in enumerate(zip(names, conclusions))])
    verdicts = {n: f"failed {10 + i}.1" for i, n in enumerate(names[:6])}
    verdicts.update({"c6.yml": "green 16", "c7.yml": "no-verdict -", "c8.yml": "no-verdict -"})
    r = run(w)
    expect("each conclusion", r, verdicts, (9, 6, 1, 2, 6, 0, 0, 0, 0),
           [opened(n, l_failed(n, 10 + i, D(10, "05:25"), c), "failed", f"{10 + i}.1", D(10, "05:25"))
            for i, (n, c) in enumerate(zip(names[:6], bad))])
    check("the step summary holds the verdict lines", "verdict: c0.yml failed 10.1" in r["summary"], True, r)
    check("the step summary holds the summary line", bool(SUMMARY.search(r["summary"])), True, r)


def w03_running_after_a_failure():
    w = world(wf("a.yml", runs=[a_run(3, D(10, "05:23"), status="in_progress"), a_run(2, D(9, "05:23"), "failure")]))
    expect("N runs, L failed", run(w, now=D(10, "06:23")), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(9, "05:23")), "failed", "2.1", D(9, "05:23"), D(10, "06:23"))])


def w04_hand_started_runs_are_not_read():
    w = world(wf("a.yml", runs=[a_run(9, D(10, "08:00"), event="workflow_dispatch"),
                                a_run(2, D(10, "05:23"), "failure")]))
    r = run(w)
    expect("a green dispatch is newer", r, {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))])
    runs_calls = [a for c in r["calls"] for a in c if a.startswith("repos/") and "/runs" in a]
    check("the runs call", runs_calls, [f"repos/{REPO}/actions/workflows/100/runs?event=schedule&per_page=100"], r)
    check("no call asks for dispatch runs", [c for c in r["calls"] if "workflow_dispatch" in " ".join(c)], [], r)


def w05_switched_off():
    w = world(green("a.yml", state="disabled_manually"), green("b.yml", state="disabled_inactivity"),
              green("c.yml", state=None), green("d.yml", state="disabled_fork"))
    b = ("GitHub reports `b.yml` as disabled_inactivity, so its schedule does not fire. GitHub switches a schedule "
         "off after 60 days without activity in a public repository. Switch it on again: `gh workflow enable b.yml`")
    c = ("GitHub lists no workflow for `c.yml`, so its schedule does not fire. The file may be new, or GitHub may "
         "have refused it.")
    expect("states", run(w), {"a.yml": "disabled disabled_manually", "b.yml": "disabled disabled_inactivity",
                              "c.yml": "disabled unlisted", "d.yml": "disabled disabled_fork"},
           (4, 4, 0, 0, 4, 0, 0, 0, 0),
           [opened("a.yml", l_off("a.yml", "disabled_manually"), "disabled", "disabled_manually", NOW),
            opened("b.yml", b, "disabled", "disabled_inactivity", NOW),
            opened("c.yml", c, "disabled", "unlisted", NOW),
            opened("d.yml", l_off("d.yml", "disabled_fork"), "disabled", "disabled_fork", NOW)])


def w06_listed_but_not_on_the_branch():
    w = world(green("a.yml"), issues=[issue(7, "gone2.yml")])
    for n in (1, 2, 3):
        w["entries"].append({"id": 500 + n, "path": f"{DIR}gone{n}.yml", "state": "active"})
    r = run(w)
    expect("ghost entries", r, {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 1, 1, 0, 0),
           [commented(7, l_unwatched("gone2.yml")), closed(7)])
    check("no file or runs call names them",
          [a for c in r["calls"] for a in c
           if "/contents/" in a and "gone" in a or re.search(r"/workflows/50\d/", a)], [], r)


def w07_candidates_from_the_directory():
    w = world(green("a.yaml"), dirs=[DIR + "sub.yml"])
    r = run(w)
    expect(".yaml and a directory", r, {"a.yaml": "green 1"}, (1, 0, 1, 0, 0, 0, 0, 0, 0), [])
    check("the directory entry is not read", [a for c in r["calls"] for a in c if "sub.yml" in a], [], r)


def w08_missed():
    crons = f"`{DAILY}`"
    w = world(wf("a.yml", runs=[a_run(5, D(8, "05:40"))]))
    expect("two days old", run(w), {"a.yml": "missed 5"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_missed("a.yml", utc(D(8, "05:40")), crons, D(10, "05:23")),
                   "missed", "5", D(10, "05:23"))])
    w = world(wf("a.yml", runs=[a_run(5, D(10, "05:40"))]))
    expect("fired today", run(w), {"a.yml": "green 5"}, (1, 0, 1, 0, 0, 0, 0, 0, 0), [])
    w = world(wf("a.yml", runs=[a_run(5, D(9, "05:40"))]))
    expect("within the grace of today's time", run(w, now=D(10, "06:00")), {"a.yml": "green 5"},
           (1, 0, 1, 0, 0, 0, 0, 0, 0), [])
    w = world(wf("a.yml"))
    expect("never ran", run(w), {"a.yml": "missed none"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_missed("a.yml", f"it landed on main ({utc(D(1))})", crons, D(10, "05:23")),
                   "missed", "none", D(10, "05:23"))])


def w09_merge_time():
    merged = {"sha100": [{"merged_at": iso(D(10, "07:00")), "base": {"ref": "main"}},
                         {"merged_at": None, "base": {"ref": "main"}}]}
    line = l_missed("a.yml", f"it landed on main ({utc(D(2))})", f"`{DAILY}`", D(10, "05:23"))
    write = [opened("a.yml", line, "missed", "none", D(10, "05:23"))]
    expect("merged two hours ago", run(world(wf("a.yml", changed=D(2)), pulls=merged)), {"a.yml": "no-verdict -"},
           (1, 0, 0, 1, 0, 0, 0, 0, 0), [])
    expect("the merge time cannot be read", run(world(wf("a.yml", changed=D(2)), pulls=merged, fail={"R7": 1})),
           {"a.yml": "missed none"}, (1, 1, 0, 0, 1, 0, 0, 0, 1), write)
    expect("a direct push", run(world(wf("a.yml", changed=D(2)))), {"a.yml": "missed none"},
           (1, 1, 0, 0, 1, 0, 0, 0, 0), write)
    other = {"sha100": [{"merged_at": iso(D(10, "07:00")), "base": {"ref": "dev"}}]}
    expect("merged into another branch", run(world(wf("a.yml", changed=D(2)), pulls=other)),
           {"a.yml": "missed none"}, (1, 1, 0, 0, 1, 0, 0, 0, 0), write)


def w10_a_later_change_does_not_reset():
    w = world(wf("a.yml", runs=[a_run(5, D(8, "05:40"))], changed=D(10, "08:00")))
    expect("changed after T", run(w), {"a.yml": "missed 5"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_missed("a.yml", utc(D(8, "05:40")), f"`{DAILY}`", D(10, "05:23")),
                   "missed", "5", D(10, "05:23"))])


def due(label, crons, due_at, now=NOW, tz=None):
    old = at(1, 1, year=2025)
    w = world(wf("a.yml", text=text_of(*crons, tz=tz), runs=[a_run(5, old)]))
    r = run(w, now=now)
    shown = ", ".join(f"`{c}`" + (f" in `{tz}`" if tz else "") for c in crons)
    expect(label, r, {"a.yml": "missed 5"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_missed("a.yml", utc(old), shown, due_at), "missed", "5", due_at, now)])


def w11_cron_table():
    for cron, t in (("17 6 * * 1", D(8, "06:17")), ("17 3 3 * *", D(3, "03:17")), ("*/15 * * * *", D(10, "07:00")),
                    ("20/15 * * * *", D(10, "06:50")), ("0 6,18 * * *", D(10, "06:00")),
                    ("10 1-10/3 * * *", D(10, "04:10")), ("0 9 * * 1-5", D(9, "09:00")),
                    ("0 3 * * MON", D(8, "03:00")), ("0 3 * * mon", D(8, "03:00")),
                    ("0 0 1 JAN *", at(1, 1)), ("0 0 13 * 5", D(5)), ("0 0 1 1 *", at(1, 1))):
        due(cron, [cron], t)
    due("two entries", ["0 3 * * 1", "0 4 * * 2"], D(9, "04:00"))
    w = world(wf("a.yml", cron="0 0 29 2 *", runs=[a_run(5, at(1, 1, year=2025))]))
    expect("nothing due in 366 days", run(w), {"a.yml": "green 5"}, (1, 0, 1, 0, 0, 0, 0, 0, 0), [])


def w12_timezone():
    ny = "America/New_York"
    due("January", ["30 5 * * 1-5"], at(1, 14, "10:30"), at(1, 14, "18:00"), ny)
    due("July", ["30 5 * * 1-5"], at(7, 15, "09:30"), at(7, 15, "18:00"), ny)
    due("the skipped hour", ["30 2 * * *"], at(3, 8, "07:00"), at(3, 8, "12:00"), ny)
    due("the repeated hour: the first 01:30", ["30 1 * * *"], at(11, 1, "05:30"), at(11, 1, "12:00"), ny)


def yaml_line(text):
    try:
        yaml.safe_load(text)
    except yaml.MarkedYAMLError as exc:
        return exc.problem_mark.line + 1
    raise AssertionError("the text is valid YAML")


def w13_unreadable():
    broken = "on:\n  schedule:\n    - cron: [SECRETTEXT\njobs: {}\n"
    cases = [("a.yml", {"text": broken}, "yaml",
              f"The watch could not read `a.yml`: it is not valid YAML (line {yaml_line(broken)}). "
              "It is reported, not skipped."),
             ("b.yml", {"text": "on: \x01\n"}, "yaml",
              "The watch could not read `b.yml`: it is not valid YAML (line ?). It is reported, not skipped.")]
    for name, cron, code, why, shown in (
            ("c.yml", "0 0 0 * * *", "cron-fields", "does not have five fields", None),
            ("d.yml", "@daily", "cron-fields", "does not have five fields", "?daily"),
            ("e.yml", "61 * * * *", "cron-value", "holds a value it does not know", None),
            ("f.yml", "0 0 * * 7", "cron-value", "holds a value it does not know", None),
            ("g.yml", "*/0 * * * *", "cron-value", "holds a value it does not know", None),
            ("h.yml", "0 0 * --> @team", "cron-value", "holds a value it does not know", "0 0 * --? ?team")):
        cases.append((name, {"cron": cron}, code, f"The watch could not read a schedule of `{name}`: "
                      f"`{shown or cron}` {why}. It is reported, not skipped."))
    cases.append(("i.yml", {"text": text_of(DAILY, tz="Mars/Olympus")}, "timezone",
                  "The watch could not read a schedule of `i.yml`: the timezone `Mars/Olympus` is not known. "
                  "It is reported, not skipped."))
    cases.append(("j.yml", {"text": text_of(DAILY, "@weekly")}, "cron-fields",
                  "The watch could not read a schedule of `j.yml`: `?weekly` does not have five fields. "
                  "It is reported, not skipped."))
    w = world(*[wf(n, runs=[a_run(1, D(10, "05:23"))], **spec) for n, spec, _, _ in cases])
    r = run(w)
    expect("unreadable", r, {n: f"unreadable {code}" for n, _, code, _ in cases},
           (len(cases), len(cases), 0, 0, len(cases), 0, 0, 0, 0),
           [opened(n, line, "unreadable", code, NOW) for n, _, code, line in cases])
    check("none of the file's text is copied", [f for _, _, f in r["writes"] if "SECRETTEXT" in f.get("body", "")], [], r)


def w14_stuck():
    def stuck_world(status="queued", last="success"):
        return world(wf("a.yml", runs=[a_run(3, D(9, "05:23"), status=status), a_run(2, D(8, "05:23"), last)]))

    expect("queued for 25 hours", run(stuck_world(), now=D(10, "06:23")), {"a.yml": "stuck 3.1"},
           (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_stuck("a.yml", 3, D(9, "05:23")), "stuck", "3.1", D(9, "05:23"), D(10, "06:23"))])
    expect("23 hours", run(stuck_world(), now=D(10, "04:23")), {"a.yml": "green 2"},
           (1, 0, 1, 0, 0, 0, 0, 0, 0), [])
    expect("an earlier row wins", run(stuck_world("waiting", "failure"), now=D(10, "06:23")), {"a.yml": "failed 2.1"},
           (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(8, "05:23")), "failed", "2.1", D(8, "05:23"), D(10, "06:23"))])
    queued = [a_run(10 + day, D(day, "05:23"), status="queued") for day in range(8, 13)]
    for label, before in (("five daily runs queued since Monday", [a_run(2, D(7, "05:23"))]),
                          ("five queued and no finished run", [])):
        w = world(wf("a.yml", runs=queued + before))
        expect(label, run(w, now=D(12, "09:00")), {"a.yml": "stuck 18.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
               [opened("a.yml", l_stuck("a.yml", 18, D(8, "05:23")), "stuck", "18.1", D(8, "05:23"), D(12, "09:00"))])


def w15_one_issue():
    w = world(failed("a.yml"))
    line = l_failed("a.yml", 2, D(10, "05:23"))
    expect("first run", run(w), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", line, "failed", "2.1", D(10, "05:23"))])
    for label, now in (("again, same world", NOW), ("22 h 59 min later", NOW + 23 * 3600 - 60)):
        expect(label, run(w, now=now), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 0, 0), [])
    later = NOW + 23 * 3600
    expect("23 hours later", run(w, now=later), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 1, 0, 0, 0),
           [commented(1, note(line, "failed", "2.1", D(10, "05:23"), later))])
    w["runs"]["100"].append(a_run(4, D(11, "05:23"), "failure"))
    expect("a new failed run", run(w, now=later + 60), {"a.yml": "failed 4.1"}, (1, 1, 0, 0, 0, 1, 0, 0, 0),
           [commented(1, note(l_failed("a.yml", 4, D(11, "05:23")), "failed", "4.1", D(11, "05:23"), later + 60))])


def w16_not_closed_on_an_older_run():
    none = (1, 0, 0, 1, 0, 0, 0, 0, 0)
    w = world(wf("a.yml", runs=[a_run(2, D(9, "05:23"), status="in_progress", started=D(10, "03:00"), attempt=2),
                                a_run(1, D(8, "05:23"))]),
              issues=[issue(1, "a.yml", "failed", "2.1", D(9, "05:23"), D(9, "17:00"))])
    expect("the failed run is re-running", run(w, now=D(10, "04:00")), {"a.yml": "no-verdict -"}, none, [])
    w = world(wf("a.yml", runs=[a_run(3, D(10, "08:00"), status="in_progress"), a_run(1, D(8, "05:23"))]),
              issues=[issue(1, "a.yml", "missed", "1", D(10, "05:23"))])
    expect("missed, the next run is going", run(w), {"a.yml": "no-verdict -"}, none, [])
    w = world(wf("a.yml", runs=[a_run(1, D(10, "05:23"))]),
              issues=[issue(1, "a.yml", "disabled", "disabled_manually", D(10, "17:17"), D(10, "17:17"))])
    expect("switched off and on between two fires", run(w, now=D(11, "04:00")), {"a.yml": "no-verdict -"}, none, [])


def w17_closed_on_a_newer_run():
    def closes(label, runs, kind, fact, after, rid, comments=(), writes=None):
        w = world(wf("a.yml", runs=runs), issues=[issue(1, "a.yml", kind, fact, after, D(9, "17:00"), comments)])
        if writes is None:
            writes = [commented(1, note(l_green("a.yml", rid), "green", rid, 0)), closed(1)]
        expect(label, run(w), {"a.yml": f"green {rid}"},
               (1, 0, 1, 0, 0, len(writes) - 1, 1, 0, 0), writes)

    closes("a green re-run", [a_run(2, D(10, "05:23"), started=D(10, "08:00"), attempt=2)],
           "failed", "2.1", D(10, "05:23"), 2)
    closes("the stuck run finished", [a_run(3, D(10, "05:23"))], "stuck", "3.1", D(10, "05:23"), 3)
    closes("a later run", [a_run(4, D(10, "05:23")), a_run(2, D(9, "05:23"), "failure")],
           "failed", "2.1", D(9, "05:23"), 4)
    closes("an earlier close failed", [a_run(4, D(10, "05:23"))], "failed", "2.1", D(9, "05:23"), 4,
           comments=[(BOT, report("green", 4, 0, D(10, "08:00")))], writes=[closed(1)])


def w18_failed_reads():
    base = world(green("a.yml"), wf("b.yml"), issues=[issue(7, "a.yml")])
    for key, what in (("R1", "the default branch"), ("R2", "the list of workflows"),
                      ("R3", "the files in .github/workflows"), ("R4", "a.yml"), ("R5", "the runs of a.yml"),
                      ("R6", "the newest commit of b.yml"), ("R8", "the open issues"),
                      ("R9", "the comments of issue #7")):
        r = run(dict(base, fail={key: 1}))
        stops(f"{key} fails", r, [f"::error::could not read {what} (gh exit 1): not checked, so not green"])


def w19_failed_writes():
    names = ["a.yml", "b.yml", "c.yml"]

    def three(kind):
        spec = green if kind == "green" else failed
        return [spec(n, rid=2) for n in names]

    line = {n: l_failed(n, 2, D(10, "05:23")) for n in names}
    w = world(*three("failed"), fail={"open#2": 1})
    r = run(w)
    expect("the second open fails", r, {n: "failed 2.1" for n in names}, (3, 3, 0, 0, 2, 0, 0, 1, 0),
           [opened(n, line[n], "failed", "2.1", D(10, "05:23")) for n in names], rc=1)
    check("the error line", r["errors"], ["::error::could not open an issue for b.yml (gh exit 1)"], r)
    firsts = [i for i, c in enumerate(r["calls"]) if "-X" in c]
    check("all reads come before the first write", all("-X" in c for c in r["calls"][firsts[0]:]), True, r)

    old = [issue(n, name, when=D(9, "08:00")) for n, name in enumerate(names, 1)]
    w = world(*three("failed"), issues=old, fail={"comment#2": 1})
    r = run(w)
    expect("the second comment fails", r, {n: "failed 2.1" for n in names}, (3, 3, 0, 0, 0, 2, 0, 1, 0),
           [commented(i, note(line[n], "failed", "2.1", D(10, "05:23"))) for i, n in enumerate(names, 1)], rc=1)
    check("the error line", r["errors"], ["::error::could not comment on #2 for b.yml (gh exit 1)"], r)

    old = [issue(n, name, "failed", "9.1", D(9, "05:23"), D(9, "08:00")) for n, name in enumerate(names, 1)]
    w = world(*three("green"), issues=old, fail={"close#2": 1})
    r = run(w)
    writes = []
    for i, n in enumerate(names, 1):
        writes += [commented(i, note(l_green(n, 2), "green", 2, 0)), closed(i)]
    expect("the second close fails", r, {n: "green 2" for n in names}, (3, 0, 3, 0, 0, 3, 2, 1, 0), writes, rc=1)
    check("the error line", r["errors"], ["::error::could not close #2 for b.yml (gh exit 1)"], r)


def w20_assignees():
    line = l_failed("a.yml", 2, D(10, "05:23"))
    v, plain = {"a.yml": "failed 2.1"}, opened("a.yml", line, "failed", "2.1", D(10, "05:23"))
    both = opened("a.yml", line, "failed", "2.1", D(10, "05:23"), assignees=("al", "Bo-2"))
    ok = (1, 1, 0, 0, 1, 0, 0, 0, 0)
    expect("sent", run(world(failed("a.yml")), assignees="al,\n Bo-2 ,"), v, ok, [both])
    r = run(world(failed("a.yml"), refuse_assignees=True), assignees="al,Bo-2")
    expect("refused", r, v, ok, [both, plain])
    check("the warning", r["warnings"], ["::warning::could not open the issue for a.yml with assignees al, Bo-2; opened without"], r)
    r = run(world(failed("a.yml"), fail={"open": 1}))
    expect("no assignees, refused", r, v, (1, 1, 0, 0, 0, 0, 0, 1, 0), [plain], rc=1)
    r = run(world(failed("a.yml"), drop_assignees=True), assignees="al,Bo-2")
    expect("dropped silently", r, v, ok, [both])
    check("the warning names them", r["warnings"], ["::warning::al, Bo-2 could not be assigned to #1"], r)
    r = run(world(failed("a.yml")), assignees="a b")
    stops("not a login", r, ["::error::assignees holds 'a b', which is not a GitHub login"])
    check("nothing was read", r["calls"], [], r)


def w21_only_the_bot_counts():
    line = l_failed("a.yml", 2, D(10, "05:23"))
    theirs = issue(5, "a.yml", user="stranger")
    r = run(world(failed("a.yml"), issues=[theirs]))
    expect("a stranger's issue", r, {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", line, "failed", "2.1", D(10, "05:23"))])
    check("its comments are not read", [a for c in r["calls"] for a in c if "issues/5" in a], [], r)
    old = D(9, "08:00")
    write = [commented(1, note(line, "failed", "2.1", D(10, "05:23")))]
    for label, comment in (("a stranger's report line", ("stranger", report("failed", "2.1", D(10, "05:23"), NOW - 3600))),
                           ("a report from the future", (BOT, report("failed", "2.1", D(10, "05:23"), NOW + 100)))):
        w = world(failed("a.yml"), issues=[issue(1, "a.yml", when=old, comments=[comment])])
        expect(label, run(w), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 1, 0, 0, 0), write)


def w22_duplicates():
    w = world(failed("a.yml"), issues=[issue(4, "a.yml"), issue(3, "a.yml", when=D(9, "08:00"))])
    expect("two issues for one file", run(w), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 2, 1, 0, 0),
           [commented(3, note(l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))),
            commented(4, "Duplicate of #3."), closed(4, "not_planned")])
    w = world(green("a.yml"), issues=[issue(7, "self"), issue(9, "self")])
    expect("two self issues", run(w), {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 2, 2, 0, 0),
           [commented(9, "Duplicate of #7."), closed(9, "not_planned"), commented(7, SELF_GREEN), closed(7)])
    w = world(green("a.yml"), issues=[issue(3, "gone.yml"), issue(4, "gone.yml")])
    expect("duplicates of a file no longer watched", run(w), {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 2, 2, 0, 0),
           [commented(4, "Duplicate of #3."), closed(4, "not_planned"), commented(3, l_unwatched("gone.yml")), closed(3)])


def w23_the_caller_itself():
    w = world(failed("watch.yml"), green("a.yml"), issues=[issue(7, "self")])
    r = run(w)
    expect("the caller is left out", r, {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 1, 1, 0, 0),
           [commented(7, SELF_GREEN), closed(7)])
    check("no warning", r["warnings"], [], r)
    r = run(world(failed("watch.yml")), ref="something-else")
    expect("the caller is not known", r, {"watch.yml": "failed 2.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("watch.yml", l_failed("watch.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))])
    check("the warning", r["warnings"], ["::warning::could not tell which workflow called the watch; it is watched like the others"], r)


def w24_the_found_set():
    w = world(wf("a.yml", text="on: {schedule: [{cron: '23 5 * * *'}]}\n", runs=[a_run(1, D(10, "05:23"))]),
              wf("b.yml", text="on: [push]\n"), wf("c.yml", text="on: push\n"),
              wf("d.yml", text="on:\n  workflow_dispatch: {}\n"), failed("e.yml"))
    r = run(w, exclude="e.yml,\nnope.yml")
    expect("found", r, {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 0, 0, 0, 0), [])
    check("the warning", r["warnings"], ["::warning::exclude names nope.yml, which is not in .github/workflows on main"], r)
    nothing = "::error::nothing to watch: no workflow besides the watch itself has a schedule on main"
    r = run(world(failed("watch.yml"), issues=[issue(8, "self")]))
    expect("only the caller", r, {}, (0, 0, 0, 0, 0, 0, 0, 0, 0), [], rc=1)
    check("the error", r["errors"], [nothing], r)
    r = run(world(failed("watch.yml"), issues=[issue(3, "gone.yml")]))
    expect("the only watched file was deleted", r, {}, (0, 0, 0, 0, 0, 1, 1, 0, 0),
           [commented(3, l_unwatched("gone.yml")), closed(3)], rc=1)
    check("the error", r["errors"], [nothing], r)


def w25_excluded_with_an_open_issue():
    w = world(green("a.yml"), failed("b.yml"), issues=[issue(3, "b.yml")])
    expect("excluded", run(w, exclude="b.yml"), {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 1, 1, 0, 0),
           [commented(3, l_unwatched("b.yml")), closed(3)])


def w26_own_repo_and_encoding():
    w = world(failed("a b.yml"), failed("@team.yml"), branch="rel&'x")
    r = run(w)
    expect("odd names", r, {"a b.yml": "failed 2.1", "@team.yml": "failed 2.1"}, (2, 2, 0, 0, 2, 0, 0, 0, 0),
           [opened("?team.yml", l_failed("?team.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"),
                   title="Scheduled workflow @team.yml needs attention")[:2] + (
                       {"title": "Scheduled workflow @team.yml needs attention",
                        "body": mark("@team.yml") + "\n\n" + note(l_failed("?team.yml", 2, D(10, "05:23")),
                                                                  "failed", "2.1", D(10, "05:23"))},),
            opened("a b.yml", l_failed("a b.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))])
    check("some calls were made", len(r["calls"]) > 0, True, r)
    paths = [a for c in r["calls"] for a in c if a.startswith("repos/")]
    check("every call has one path, in the calling repo",
          (len(paths), [p for p in paths if not re.match(r"repos/o/r([/?]|$)", p)]), (len(r["calls"]), []), r)
    check("no -F", [c for c in r["calls"] if "-F" in c], [], r)
    check("the file path is encoded",
          f"repos/{REPO}/contents/.github/workflows/a%20b.yml?ref=rel%26%27x" in paths, True, r)
    check("the marker is encoded", any("workflow=.github/workflows/a%20b.yml -->" in f.get("body", "")
                                       for _, _, f in r["writes"]), True, r)


def w27_dry_run():
    w = world(failed("a.yml"), green("b.yml"), green("c.yml", state="disabled_manually"),
              issues=[issue(4, "b.yml", "failed", "9.1", D(9, "05:23"))])
    r = run(w, dry_run=True)
    expect("dry run", r, {"a.yml": "failed 2.1", "b.yml": "green 1", "c.yml": "disabled disabled_manually"},
           (3, 2, 1, 0, 0, 0, 0, 0, 0), [])
    check("four lines", [x for x in r["out"].splitlines() if x.startswith("DRY RUN")],
          ["DRY RUN - would open an issue for a.yml: failed", "DRY RUN - would comment on #4 for b.yml: green",
           "DRY RUN - would close #4 for b.yml: green", "DRY RUN - would open an issue for c.yml: disabled"], r)


def w28_bad_input():
    for bad in ("-1", "1441", "abc", "1.5"):
        r = run(world(green("a.yml")), grace_minutes=bad)
        stops(f"grace_minutes {bad}", r, [f"::error::grace_minutes must be a whole number from 0 to 1440 (got '{bad}')"])
        check(f"grace_minutes {bad}: no call of any kind", r["calls"], [], r)


def w29_pagination():
    w = world(green("a.yml", state="disabled_manually"))
    ghosts = [{"id": 1000 + n, "path": f"{DIR}gone{n}.yml", "state": "active"} for n in range(149)]
    w["entries"] = ghosts + w["entries"]
    expect("the entry is on page 2", run(w), {"a.yml": "disabled disabled_manually"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_off("a.yml", "disabled_manually"), "disabled", "disabled_manually", NOW)])
    others = [issue(n, "a.yml", user="stranger") for n in range(1, 150)]
    w = world(failed("a.yml"), issues=others + [issue(150, "a.yml")])
    expect("the issue is on page 2", run(w), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 0, 0), [])
    comments = [(BOT, report("missed", "none", 1, D(9) + n)) for n in range(149)]
    comments.append((BOT, report("failed", "2.1", D(10, "05:23"), D(10, "08:00"))))
    w = world(failed("a.yml"), issues=[issue(1, "a.yml", when=D(8), comments=comments)])
    expect("the newest report is on page 2", run(w), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 0, 0), [])


def w30_report_a_failed_watch():
    new = ("POST", f"repos/{REPO}/issues", {"title": "The scheduled-workflow watch failed",
                                          "body": f"{SELF_MARK}\n\n{SELF_TEXT}"})
    theirs = issue(5, "self", user="stranger")
    pr = dict(issue(6, "self"), pull_request={})
    r = run(world(issues=[theirs, pr, issue(8, "a.yml")]), step=1)
    check("none open: exit", r["rc"], 0, r)
    check("none open: opens it", r["writes"], [new], r)
    r = run(world(issues=[issue(9, "self"), issue(7, "self")]), step=1)
    check("open: exit", r["rc"], 0, r)
    check("open: comments on the lowest", r["writes"], [commented(7, SELF_TEXT)], r)
    for key in ("R8", "open"):
        r = run(world(fail={key: 1}), step=1)
        check(f"gh fails at {key}: the step fails", r["rc"] != 0, True, r)
    with_names = ("POST", new[1], dict(new[2], **{"assignees[]": ["al", "bo"]}))
    r = run(world(refuse_assignees=True), step=1, assignees="al, bo\n")
    check("assignees refused: exit", r["rc"], 0, r)
    check("assignees refused: sent again without", r["writes"], [with_names, new], r)
    r = run(world(), step=1, dry_run=True)
    check("dry run: exit and writes", (r["rc"], r["writes"]), (0, []), r)
    check("dry run: the line", "DRY RUN - would report the failed watch" in r["out"].splitlines(), True, r)


def w31_docs():
    assert DOC.is_file(), "docs/watch-scheduled.md does not exist"
    text = " ".join(DOC.read_text().split())
    for name in ("exclude", "grace_minutes", "assignees", "dry_run"):
        check(f"the input {name}", f"`{name}`" in text, True)
    for perm in ("actions: read", "contents: read", "issues: write", "pull-requests: read"):
        check(f"the permission {perm}", perm in text, True)
    check("one caller per repository", "one caller per repository" in text.lower(), True)
    check("the section", "## What it cannot see" in DOC.read_text(), True)
    limits = " ".join(DOC.read_text().split("## What it cannot see")[-1].split("\n## ")[0].split())
    points = ("The watch itself never starts", "The watch fails and cannot write", "A notice nobody receives",
              "Green but doing nothing", "Jobs outside GitHub Actions", "Delay",
              "What happens between two watch runs", "A run that waits less than 24 hours",
              "A schedule that is removed", "False \"missed\" notices", "includes replaced",
              "Hand-started runs are not read", "repeated hour in autumn", "One caller per repository",
              "more often than every 15 minutes", "stays open until its next")
    check("the limits", [p for p in points if p not in limits], [])
    check("fourteen numbered points", len(re.findall(r"^\d+\. ", DOC.read_text().split("## What it cannot see")[-1]
                                                     .split("\n## ")[0], re.M)), 14)


def w11_a_star_with_a_step_counts_as_a_star():
    due("a day of month with a step", ["0 3 */2 * 1"], D(1, "03:00"))
    due("a weekday with a step", ["0 3 10 * */2"], at(5, 10, "03:00"))


def w11_a_search_of_almost_a_year():
    due("the first of September, asked in June", ["0 0 1 9 *"], at(9, 1, year=2025))


def w08_missed_looks_at_when_the_schedule_fired():
    w = world(wf("a.yml", runs=[a_run(5, D(8, "05:23"), started=D(10, "08:00"), attempt=2)]))
    expect("an old run re-run today", run(w), {"a.yml": "missed 5"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_missed("a.yml", utc(D(8, "05:23")), f"`{DAILY}`", D(10, "05:23")),
                   "missed", "5", D(10, "05:23"))])


def w14_a_waiting_run_older_than_a_finished_one():
    w = world(wf("a.yml", runs=[a_run(6, D(10, "05:23")), a_run(3, D(8, "05:23"), status="waiting")]))
    expect("overtaken by a green run", run(w), {"a.yml": "green 6"}, (1, 0, 1, 0, 0, 0, 0, 0, 0), [])


def w14_stuck_counts_from_the_latest_attempt():
    w = world(wf("a.yml", cron="23 5 * * 1", runs=[
        a_run(3, D(8, "05:23"), status="in_progress", started=D(10, "08:00"), attempt=2)]))
    expect("re-run an hour ago", run(w), {"a.yml": "no-verdict -"}, (1, 0, 0, 1, 0, 0, 0, 0, 0), [])


def w15_a_closed_issue_is_not_the_open_one():
    by_hand = dict(issue(1, "a.yml"), state="closed")
    expect("closed by hand while it lasts", run(world(failed("a.yml"), issues=[by_hand])), {"a.yml": "failed 2.1"},
           (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))])


def w16_an_issue_with_no_report_line_dates_from_its_creation():
    w = world(green("a.yml"), issues=[issue(1, "a.yml", body=mark("a.yml") + "\n\nedited by hand")])
    expect("younger than the green run", run(w), {"a.yml": "no-verdict -"}, (1, 0, 0, 1, 0, 0, 0, 0, 0), [])


def w19_no_close_after_a_failed_comment():
    w = world(green("a.yml"), issues=[issue(1, "a.yml")], fail={"comment": 1})
    expect("a repair", run(w), {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 0, 0, 1, 0),
           [commented(1, note(l_green("a.yml", 1), "green", 1, 0))], rc=1)
    w = world(failed("a.yml"), issues=[issue(3, "a.yml"), issue(4, "a.yml")], fail={"comment": 1})
    expect("a duplicate", run(w), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 1, 0),
           [commented(4, "Duplicate of #3.")], rc=1)


def w19_the_self_issue_stays_open_after_a_failed_write():
    w = world(failed("a.yml"), issues=[issue(7, "self")], fail={"open": 1})
    expect("a failed open", run(w), {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 1, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))], rc=1)


def w20_no_second_open_after_a_timeout():
    r = run(world(failed("a.yml"), sleep={"open": 30}), env={"GH_CALL_TIMEOUT": "5"}, assignees="al")
    expect("GitHub may have made the first", r, {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 1, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"), assignees=("al",))],
           rc=1)


def w21_the_marker_is_the_first_line():
    quoted = [issue(5, "a.yml", body="Quoting:\n" + mark("a.yml")), issue(6, "a.yml", body="See " + mark("a.yml"))]
    r = run(world(failed("a.yml"), issues=quoted))
    expect("a quoted marker", r, {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))])


def w21_a_pull_request_is_not_an_issue():
    pr = dict(issue(5, "a.yml"), pull_request={})
    expect("a pull request with the marker", run(world(failed("a.yml"), issues=[pr])), {"a.yml": "failed 2.1"},
           (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))])


def w23_a_caller_with_an_at_in_its_name():
    r = run(world(failed("w@x.yml"), green("a.yml")), ref=f"{REPO}/{DIR}w@x.yml@refs/heads/main")
    expect("left out", r, {"a.yml": "green 1"}, (1, 0, 1, 0, 0, 0, 0, 0, 0), [])


def w26_an_encoded_marker_is_found_again():
    w = world(failed("a b.yml"), issues=[issue(1, "a b.yml")])
    expect("its open issue", run(w), {"a b.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 0, 0), [])


def w26_a_unicode_line_separator_in_a_name():
    name, shown = "a" + chr(0x2028) + "b.yml", "a?b.yml"
    line = l_failed(shown, 2, D(10, "05:23"))
    r = run(world(failed(name)))
    expect("one file", r, {name: "failed 2.1"}, (1, 1, 0, 0, 1, 0, 0, 0, 0),
           [("POST", f"repos/{REPO}/issues", {"title": f"Scheduled workflow {name} needs attention",
                                             "body": f"{mark(name)}\n\n{note(line, 'failed', '2.1', D(10, '05:23'))}"})])


def s02_a_hanging_call():
    r = run(world(green("a.yml"), sleep={"R2": 30}), env={"GH_CALL_TIMEOUT": "5"})
    stops("one call hangs", r, ["::error::could not read the list of workflows (gh exit 124): not checked, so not green"])
    r = run(world(green("a.yml"), sleep={"R1": 2}), env={"GH_BUDGET": "1"})
    stops("the time is up", r, ["::error::could not read the list of workflows (gh exit 124): not checked, so not green"])
    check("no further call is made", len(r["calls"]), 1, r)
    r = run(world(failed("a.yml"), sleep={"open": 30}), env={"GH_CALL_TIMEOUT": "5"})
    expect("a write hangs", r, {"a.yml": "failed 2.1"}, (1, 1, 0, 0, 0, 0, 0, 1, 0),
           [opened("a.yml", l_failed("a.yml", 2, D(10, "05:23")), "failed", "2.1", D(10, "05:23"))], rc=1)


def main():
    cases = [v for k, v in sorted(globals().items()) if re.match(r"[ws]\d\d_", k)]
    red = 0
    for case in cases:
        before = len(FAILURES)
        try:
            case()
        except Exception as exc:  # one broken or missing piece must not hide the other cases
            FAILURES.append(f"{case.__name__}: {type(exc).__name__}: {exc}"
                            + ("" if isinstance(exc, AssertionError) else "\n" + traceback.format_exc()))
        new = FAILURES[before:]
        red += bool(new)
        print(f"{'RED  ' if new else 'GREEN'} {case.__name__}")
        for f in new[:3]:
            print(f"  - {f}")
        if len(new) > 3:
            print(f"  - ... and {len(new) - 3} more")
    print(f"\n{len(cases)} watch-scheduled case(s) examined, {red} red.")
    return 1 if red or not cases else 0


if __name__ == "__main__":
    sys.exit(main())
