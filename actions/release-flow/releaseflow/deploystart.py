"""The plan stage's static checks for the services whose deploy release-publish starts itself
(`deploy_workflow: {file, start: dispatch}`), so a badly wired deploy workflow is refused before
anything is public.

Where a second deploy could come from, a file is read in the copy GitHub would use for the
trigger: `release` and a tag push run the file of the TAGGED commit, `workflow_run` and a start by
hand the file of the base branch. A file that cannot be read or parsed fails closed. Not seen: a
workflow that deploys by its own script or starts the deploy workflow through the API, and a
person who starts a deploy by hand.

For a service that keeps the string form (the release event starts its deploy) there is only a
warning, when the tagged deploy file does not start on that event. Reads only.
"""

from __future__ import annotations

import base64
import re
from urllib.parse import quote

import ci
import gh

WORKFLOW_DIR = ".github/workflows"
ACTION = "actions/release-source"
SOURCE_USES = re.compile(r"[^./][^/]*/[^/]+/actions/release-source@.+")
SHARED_USES = r"[^./][^/]*/[^/]+/\.github/workflows/{}@.+"   # another repo's copy, never a local one
BUILD_USES = re.compile(SHARED_USES.format(r"deploy-cloud-run\.yml"))
LIVE_USES = re.compile(SHARED_USES.format(r"release-live-check\.yml"))
SOURCE_OUTPUTS = ("commit", "image_tag", "mode")
# With any of these in an `if`, success() included, GitHub no longer adds its own success().
STATUS_CALL = re.compile(r"\b(?:always|failure|cancelled|success)\s*\(", re.I)
SUCCESS = r"(?i:success)\s*\(\s*\)"
TAG_EXPR = r"\$\{\{\s*inputs\.tag\s*\}\}"
FORMAT_TITLE = (r"\$\{\{\s*inputs\.tag\s*&&\s*format\(\s*'((?:[^']|'')*)'\s*,\s*inputs\.tag\s*\)"
                r"\s*\|\|.*\}\}")


class _Unreadable(Exception):
    pass


def _get(reader, base, path, ref, at):
    status, data = reader.get(f"{base}/contents/{quote(path)}?ref={ref}")
    if not 200 <= status < 300:
        raise _Unreadable(f"cannot read {path} at {at} (HTTP {status})")
    return status, data


def _read(reader, base, path, ref, at):
    """The parsed workflow file. A bare `on:` stays the key "on"."""
    status, data = _get(reader, base, path, ref, at)
    if not isinstance(data, dict) or data.get("encoding") != "base64":
        raise _Unreadable(f"cannot read {path} at {at} (HTTP {status})")
    try:
        doc = ci.load_yaml(base64.b64decode(data["content"]).decode("utf-8", "replace"))
    except ci.TriggerError as e:
        why = str(e) if isinstance(e.__cause__, ImportError) else "is not valid YAML"
        raise _Unreadable(f"{path} at {at} {why}") from e
    return doc if isinstance(doc, dict) else {}


def _other_files(reader, base, deploy_file, ref, at):
    status, data = _get(reader, base, WORKFLOW_DIR, ref, at)
    if not isinstance(data, list):
        raise _Unreadable(f"cannot read {WORKFLOW_DIR} at {at} (HTTP {status})")
    return [f["name"] for f in data if f.get("type") == "file"
            and f["name"].endswith((".yml", ".yaml")) and f["name"] != deploy_file]


def _triggers(doc):
    on = doc.get("on")
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {name: None for name in on if isinstance(name, str)}
    return on if isinstance(on, dict) else {}


def _fires_for_tag(push):
    """Can this `on.push` value start a run for a tag? Only a `branches` filter without a tag
    filter rules it out."""
    return not isinstance(push, dict) or "branches" not in push \
        or bool({"tags", "tags-ignore"} & set(push))


def _jobs(doc):
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict):
        return {}
    return {name: job for name, job in jobs.items() if isinstance(job, dict)}


def _uses(job):
    value = job.get("uses")
    return value if isinstance(value, str) else ""


def _with(job):
    value = job.get("with")
    return value if isinstance(value, dict) else {}


def _needs(job):
    """The jobs `job` lists in its own `needs`."""
    needs = job.get("needs") or []
    return [needs] if isinstance(needs, str) else needs


def _ancestors(jobs, name):
    """Every job `name` needs, directly or through other jobs."""
    seen, todo = set(), [name]
    while todo:
        for n in _needs(jobs.get(todo.pop(), {})):
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return seen


def _can_sign_in(doc, job):
    perms = job["permissions"] if "permissions" in job else doc.get("permissions")
    return perms == "write-all" or (isinstance(perms, dict) and perms.get("id-token") == "write")


def _is_expr(value, ref):
    """Is `value` exactly the expression ${{ ref }}?"""
    return isinstance(value, str) and re.fullmatch(
        r"\$\{\{\s*" + re.escape(ref) + r"\s*\}\}", value.strip()) is not None


def _split(expr, op):
    """`expr` cut at each `op` that is outside parentheses and quoted text."""
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(expr):
        c = expr[i]
        if c == "'":
            quoted = not quoted
        elif not quoted and c in "()":
            depth += 1 if c == "(" else -1
        elif not quoted and not depth and expr.startswith(op, i):
            parts.append(expr[start:i])
            i += len(op)
            start = i
            continue
        i += 1
    return parts + [expr[start:]]


def _enclosed(expr):
    """Is `expr` one parenthesis pair around everything else?"""
    if not (expr.startswith("(") and expr.endswith(")")):
        return False
    depth, quoted = 0, False
    for i, c in enumerate(expr):
        if c == "'":
            quoted = not quoted
        elif not quoted and c in "()":
            depth += 1 if c == "(" else -1
            if not depth:
                return i == len(expr) - 1
    return False


def _requires(expr, term):
    """Is `expr` false whenever the comparison `term` (a regex) is? Any `||` says no."""
    expr = expr.strip()
    if len(_split(expr, "||")) > 1:
        return False
    parts = _split(expr, "&&")
    if len(parts) > 1:
        return any(_requires(p, term) for p in parts)
    if _enclosed(expr):
        return _requires(expr[1:-1], term)
    return re.fullmatch(term, expr) is not None


def _demands(job, term):
    """Does the job's `if` demand `term`? With text outside one ${{ }} GitHub reads the whole
    value as a string, which is always true, so it demands nothing."""
    cond = job.get("if")
    if not isinstance(cond, str):
        return False
    cond = cond.strip()
    if cond.startswith("${{") and cond.endswith("}}"):
        cond = cond[3:-2]
    return "${{" not in cond and _requires(cond, term)


def _release_only(job, source):
    return _demands(job, rf"needs\.{re.escape(source)}\.outputs\.mode\s*==\s*'release'")


def _input_failures(on):
    """The dispatch inputs: tag and commit are there, and nothing else is required."""
    dispatch = on.get("workflow_dispatch")
    inputs = dispatch.get("inputs") if isinstance(dispatch, dict) else None
    inputs = inputs if isinstance(inputs, dict) else {}
    out = [f" has no workflow_dispatch input '{n}'" for n in ("tag", "commit") if n not in inputs]
    out += [f" requires the workflow_dispatch input '{n}'; release-publish sends only tag and "
            "commit" for n, spec in inputs.items()
            if n not in ("tag", "commit") and isinstance(spec, dict)
            and str(spec.get("required")).lower() == "true"]
    return out


def _source_step(jobs):
    """-> (the source job's name, its release-source step), or (None, None)."""
    return next(((name, step) for name, job in jobs.items()
                 for step in job.get("steps") or []
                 if isinstance(step, dict)
                 and SOURCE_USES.fullmatch(str(step.get("uses") or ""))
                 and _is_expr(_with(step).get("tag"), "inputs.tag")
                 and _is_expr(_with(step).get("commit"), "inputs.commit")), (None, None))


def _expressions(value, key=None):
    """The expression texts anywhere in a job: each ${{ }}, and an `if` as a whole."""
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _expressions(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _expressions(v)
    elif isinstance(value, str):
        yield from [value] if key == "if" else re.findall(r"\$\{\{(.*?)\}\}", value, re.S)


def _outputs_read(job, source):
    """The source job's outputs `job` reads; "" stands for the `outputs` object as a whole."""
    ref = re.compile(rf"\bneeds\.{re.escape(source)}\.outputs\b(?:\.([\w-]+))?")
    return {name for expr in _expressions(job) for name in ref.findall(expr)}


def _passed_on(job, step, name):
    """Does the source job declare the action's output `name`?"""
    outputs = job.get("outputs")
    value = outputs.get(name) if isinstance(outputs, dict) else None
    if name == "image_tag":  # no check rests on it, and a build may use a tag of its own
        return value is not None
    return _is_expr(value, f"steps.{step.get('id')}.outputs.{name}")


def _output_failures(jobs, source, step):
    """GitHub fills needs.<job> only for a job's direct needs; anything else reads as empty."""
    out = []
    for name, job in jobs.items():
        read = _outputs_read(job, source) if name != source else set()
        if read and source not in _needs(job):
            out.append(f": job {name} reads needs.{source}.outputs but does not list {source} "
                       "in its own needs")
        out += [f": job {source} does not pass on the output {o} of {ACTION}, which job {name} "
                "reads" for o in SOURCE_OUTPUTS
                if o in read and not _passed_on(jobs[source], step, o)]
        out += [f": job {source} declares no output {o}, which job {name} reads"
                for o in sorted(read - {"", *SOURCE_OUTPUTS})
                if o not in (jobs[source].get("outputs") or {})]
    return out


def _refusal_failures(doc, jobs, source, step):
    """The ways a release goes on although release-source refused it."""
    out = [f": job {name} can sign in and would run even when {source} refused"
           for name, job in jobs.items()
           if name != source and _can_sign_in(doc, job)
           and STATUS_CALL.search(str(job.get("if")))
           and not _release_only(job, source) and not _demands(job, SUCCESS)]
    if "if" in step or any(x.get("continue-on-error", False) is not False
                           for x in (step, jobs[source])):
        out.append(f": job {source} can end green although {ACTION} refused")
    return out


def _live_check_failures(jobs, source):
    checks = {name: job for name, job in jobs.items()
              if LIVE_USES.fullmatch(_uses(job))
              and any(_is_expr(_with(job).get("commit"), ref)
                      for ref in ("inputs.commit", f"needs.{source}.outputs.commit"))}
    first = {name for name, job in checks.items() if not _with(job).get("service")}
    if any(_with(job).get("service") and first & _ancestors(jobs, name)
           for name, job in checks.items()):
        return []
    return [": release-live-check.yml must be called twice with inputs.commit: once without a "
            "service, and once with a service by a job that needs the first call, directly or "
            "through other jobs"]


def _push_failures(jobs, push, source):
    out = [f" has a push trigger, and job {name} would run on a push: every job except "
           f"{source} and a call of deploy-cloud-run.yml with build_only: true needs if: "
           f"needs.{source}.outputs.mode == 'release'" for name, job in jobs.items()
           if name != source and not _release_only(job, source)
           and not (BUILD_USES.fullmatch(_uses(job)) and _with(job).get("build_only") is True)]
    if _fires_for_tag(push):
        out.append(" has a push trigger that can fire for a tag")
    return out


def _wiring_failures(doc):
    """The jobs of the deploy file -> the tail of each failure line."""
    jobs, on = _jobs(doc), _triggers(doc)
    source, step = _source_step(jobs)
    if source is None:
        # every other rule is about the source job, so there is nothing more to check
        return [f" does not run {ACTION} with inputs.tag and inputs.commit"]
    out = [f": job {name} can sign in but does not need job {source}, directly or through "
           "other jobs" for name, job in jobs.items()
           if name != source and _can_sign_in(doc, job) and source not in _ancestors(jobs, name)]
    out += _output_failures(jobs, source, step)
    out += _refusal_failures(doc, jobs, source, step)
    out += _live_check_failures(jobs, source)
    if "push" in on:
        out += _push_failures(jobs, on["push"], source)
    return out


def _title(run_name, tag):
    """The run's title for `tag`, or None when `run-name` has neither documented form."""
    if not isinstance(run_name, str):
        return None
    text = run_name.strip()
    around = re.split(TAG_EXPR, text)
    if len(around) == 2 and not any("${{" in part for part in around):
        return tag.join(around)
    match = re.fullmatch(FORMAT_TITLE, text, re.S)
    if match is None or text.count("${{") != 1:
        return None
    return re.sub(r"\{\{|\}\}|\{0\}", lambda m: tag if m[0] == "{0}" else m[0][0],
                  match[1].replace("''", "'"))


def tag_run_failure(reader, base, repo, wf, tag, sha):
    """None, or why: a run of the deploy workflow `wf` already exists on the tag ref."""
    data = reader.get_ok(f"{base}/actions/workflows/{wf}/runs?head_sha={sha}&per_page=100")
    for run in data.get("workflow_runs", []):
        if run.get("head_branch") == tag:
            return (f"{repo}: run {run.get('id')} of {wf} already ran on the tag ref {tag} "
                    f"(event {run.get('event')}); a repo in dispatch mode must not start its "
                    "deploy from a tag")
    return None


def _local_calls(doc, owner, repo):
    """The names of the repo's own workflow files that `doc` calls."""
    call = re.compile(rf"(?:\./|(?i:{re.escape(f'{owner}/{repo}/')}))"
                      rf"{re.escape(WORKFLOW_DIR)}/([^/@]+)(?:@.+)?")
    matches = (call.fullmatch(_uses(job)) for job in _jobs(doc).values())
    return {match[1] for match in matches if match}


def _reaching(calls, target):
    """The files of `calls` (name -> called names) that reach `target`, directly or through
    other files."""
    found = {target}
    while True:
        more = {name for name, called in calls.items() if called & found} - found
        if not more:
            return found - {target}
        found |= more


def _starting_events(doc, tagged):
    """The triggers of `doc` that publishing a release fires, in the copy of this ref."""
    on = _triggers(doc)
    if not tagged:
        return [e for e in ("workflow_run",) if e in on]
    events = [e for e in ("release",) if e in on]
    return events + (["push"] if "push" in on and _fires_for_tag(on["push"]) else [])


def _second_deploy_failures(reader, base, cfg, svc, entry):
    """Other workflow files that would start the deploy workflow once the release is public."""
    wf, out = svc.deploy_workflow, []
    for ref, at in ((entry.sha, entry.sha[:8]), (cfg.base_branch, cfg.base_branch)):
        try:
            names = _other_files(reader, base, wf, ref, at)
        except _Unreadable as e:
            out.append(f"{svc.repo}: {e}")
            continue
        docs = {}
        for name in names:
            try:
                docs[name] = _read(reader, base, f"{WORKFLOW_DIR}/{name}", ref, at)
            except _Unreadable as e:
                out.append(f"{svc.repo}: {e}")
        reaching = _reaching({name: _local_calls(doc, cfg.owner, svc.repo)
                              for name, doc in docs.items()}, wf)
        out += [f"{svc.repo}: {name} at {at} starts on {event} and calls {wf}; publishing "
                "would start a second deploy" for name, doc in docs.items() if name in reaching
                for event in _starting_events(doc, ref == entry.sha)]
    return out


def _dispatch_failures(reader, cfg, svc, entry):
    base, repo, wf = f"repos/{cfg.owner}/{svc.repo}", svc.repo, svc.deploy_workflow
    branch, path, out = cfg.base_branch, f"{WORKFLOW_DIR}/{wf}", []
    default = reader.get_ok(base).get("default_branch")
    if default != branch:
        out.append(f"{repo}: base_branch {branch} is not the repo's default branch {default}; "
                   "GitHub starts a workflow by hand only when its file is on the default branch")
    for ref, at, event in ((entry.sha, entry.sha[:8], "release"),
                           (branch, branch, "workflow_run")):
        try:
            doc = _read(reader, base, path, ref, at)
        except _Unreadable as e:
            out.append(f"{repo}: {e}")
            continue
        if event in _triggers(doc):
            out.append(f"{repo}: {wf} at {at} still starts on {event}; publishing would start "
                       "a second deploy")
        if ref != branch:
            continue
        on_main = f"{repo}: {wf} on {branch}"
        out += [on_main + tail for tail in _input_failures(_triggers(doc))]
        title = cfg.deploy_run_name.replace("{tag}", entry.version)
        if _title(doc.get("run-name"), entry.version) != title:
            out.append(f"{on_main} does not build run-name from inputs.tag (the title must be "
                       f'"{cfg.deploy_run_name}")')
        out += [on_main + tail for tail in _wiring_failures(doc)]
        state = reader.get_ok(f"{base}/actions/workflows/{wf}").get("state")
        if state != "active":
            out.append(f"{repo}: {wf} is {state}, not active")
    ran = tag_run_failure(reader, base, repo, wf, entry.version, entry.sha)
    if ran:
        out.append(ran)
    return out + _second_deploy_failures(reader, base, cfg, svc, entry)


def _release_warning(reader, cfg, svc, entry):
    """None, or the warning for a service in release mode. It never fails the plan."""
    wf, at = svc.deploy_workflow, entry.sha[:8]
    try:
        doc = _read(reader, f"repos/{cfg.owner}/{svc.repo}", f"{WORKFLOW_DIR}/{wf}",
                    entry.sha, at)
    except (_Unreadable, gh.GitHubError) as e:
        return f"{svc.repo}: could not check that {wf} starts on the release event: {e}"
    if "release" in _triggers(doc):
        return None
    return (f"{svc.repo}: {wf} at {at} does not start on the release event, but the config "
            "still has the string form: the publish would wait about 45 minutes for a run that "
            "never comes. Write the object form first.")


def check(reader, cfg, entries):
    """-> (failures, warnings, number of services in dispatch mode examined)."""
    failures, warnings, examined = [], [], 0
    for entry in entries:
        svc = cfg.service(entry.repo)
        if svc is None:
            continue  # not a deployable service: `validate` judges the manifest
        if svc.start != "dispatch":
            warning = _release_warning(reader, cfg, svc, entry)
            warnings += [warning] if warning else []
            continue
        examined += 1
        try:
            failures += _dispatch_failures(reader, cfg, svc, entry)
        except gh.GitHubError as e:  # a read that failed is never a pass
            failures.append(f"{svc.repo}: {e}")
    return failures, warnings, examined
