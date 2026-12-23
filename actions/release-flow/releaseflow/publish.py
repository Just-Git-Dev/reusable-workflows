"""H4: publish ONE repo's draft release and prove its deploy went live.

The workflow runs one job per repo in `order()` sequence, each with its own freshly minted
token; this module does the per-repo work. Before the only irreversible write (PATCH
draft:false) it re-asserts everything the draft stage established -- exactly one release with
the tag, still a draft, the tag is an ANNOTATED tag object peeling to the manifest sha -- so
a tag moved or a draft edited between stages is refused, not shipped. After the PATCH it
re-reads and re-asserts. If that post-check fails the deploy may already be running (the
release event fires on publish), so the status says so and nothing is ever PATCHed back.

A service in dispatch mode (services.json `start: dispatch`) has no release-event run: after the
PATCH and the re-read this module starts the deploy workflow itself, once, follows the run id
that call returned, and requires the run to hold a successful `live-commit <sha>` job. A second
attempt of the job (finish_repo) sends no PATCH; it takes the deploy run of the published
Release, or starts one when there is none. After the PATCH every failure is a status.

Statuses:
  published+live             PATCHed, Deploy run succeeded, (image kind) health matched, (download kind) every asset uploaded
  published-deploy-failed    PATCHed; Deploy run failed/timed out, health never matched or an asset is missing
  published-postcheck-failed PATCHed; the re-read disagreed. Deploy MAY BE LIVE: investigate
                             (dispatch mode: no deploy was started by this attempt; also a
                             PATCH without an answer and a Release that does not read public)
  published-not-started      dispatch mode only: the Release is public and no deploy was started
  not published              refused or failed before/at the PATCH; the draft is untouched
"""

from __future__ import annotations

import re
from typing import NamedTuple
from urllib.parse import quote

import config
import deploystart
import gh

LIVE = "published+live"
DEPLOY_FAILED = "published-deploy-failed"
POSTCHECK_FAILED = "published-postcheck-failed"
NOT_PUBLISHED = "not published"
NOT_STARTED = "published-not-started"
DEFAULT_HEALTH = config.DEFAULT_HEALTH

POLL_S = 15
HEALTH_TRIES = 6
HEALTH_WAIT_S = 10
MAX_CONSECUTIVE_READ_ERRORS = 5     # polling GETs: HTTP 5xx / network errors in a row before stopping
MAX_DEPLOY_RETRIES = 2              # H7: 3 attempts in total (docs/release-flow.md cites this)
RETRYABLE = ("failure", "cancelled", "timed_out")
API_TIMEOUT_S = 30                  # urllib_transport default
HEALTH_TIMEOUT_S = 15               # http_get_json default
# One repo's publish step runs in one job (timeout-minutes: 55 in release-publish.yml, sized
# under the 60 min lifetime of the App installation token minted for the job). The Deploy wait
# is NOT a fixed per-attempt figure: a Deploy that runs its own Tests job first can take far
# longer than the 10 min measured for a bare one (n=59). So the wait gets whatever the job can
# spare, as ONE SHARED deadline across the first wait and every rerun (retries x a fixed wait
# could outlive the job). Budget = job timeout - SAFETY_MARGIN_S (job setup, summary, clock
# skew) - the proof loop's worst case - the last poll's overshoot (one sleep + one API call)
# - one more API call of spare, so publish.py always exits with a
# clear status before GitHub kills the job. The proof is the health loop (image: HTTP calls)
# or the asset loop (download: API calls), whichever is longer.
JOB_TIMEOUT_S = 55 * 60             # keep equal to timeout-minutes of the publish-N jobs
SAFETY_MARGIN_S = 5 * 60
MIN_RERUN_S = 10 * 60               # budget a rerun needs: the measured bare Deploy max (n=59)
MAX_PUBLISH_SLOTS = 6               # the shared workflow has 6 publish jobs; `order` refuses more
_WAITS_S = (HEALTH_TRIES - 1) * HEALTH_WAIT_S
_HEALTH_WORST_S = HEALTH_TRIES * HEALTH_TIMEOUT_S + _WAITS_S
_ASSETS_WORST_S = HEALTH_TRIES * API_TIMEOUT_S + _WAITS_S
_PROOF_WORST_S = max(_HEALTH_WORST_S, _ASSETS_WORST_S)
# Total Deploy wait across all attempts (2695 s, ~45 min); the last poll may overshoot it by
# POLL_S + API_TIMEOUT_S; the second API_TIMEOUT_S is spare margin (a rerun always starts
# at least MIN_RERUN_S before the deadline, so its POST never overshoots it).
DEPLOY_TIMEOUT_S = JOB_TIMEOUT_S - SAFETY_MARGIN_S - _PROOF_WORST_S - POLL_S - 2 * API_TIMEOUT_S
WORST_CASE_S = DEPLOY_TIMEOUT_S + POLL_S + 2 * API_TIMEOUT_S + _PROOF_WORST_S   # 50 min, < 55


class PublishResult(NamedTuple):
    status: str
    detail: str


class _Stop(Exception):
    pass


class StillDraft(Exception):
    """A second attempt found the Release unpublished: it is refused, a re-run never publishes."""


def order(cfg, entries):
    listed = {e.repo for e in entries}
    return [s.repo for s in cfg.services if s.repo in listed]


def _transient(ex):
    """A read that may succeed on the next poll: a network error (status 0) or HTTP 5xx."""
    return ex.status == 0 or ex.status >= 500


def _poll_get(reader, path, errors, last=None, missing_ok=False):
    """One polling GET -> (body, consecutive_errors). A transient failure counts as one more
    empty poll (body None); MAX_CONSECUTIVE_READ_ERRORS in a row, or any 4xx, raises. Only
    idempotent polling reads go through here -- writes and the one-shot checks never retry.
    `missing_ok` counts a 404 as transient too: a run just started may not be readable yet
    (a consumer release hit one HTTP 504 on the runs list and the whole publish stopped)."""
    try:
        body = reader.get_ok(path)
    except gh.GitHubError as ex:
        retry = _transient(ex) or (missing_ok and ex.status == 404)
        if not retry or errors + 1 >= MAX_CONSECUTIVE_READ_ERRORS:
            raise
        if last is not None:
            last["status"] = ex.status       # the caller names it if it gives up
        return None, errors + 1
    if last is not None:
        last.pop("status", None)
    return body, 0


def _peels_to(reader, base, tag, sha, get=None):
    """The tag ref must be an annotated tag object whose target is commit `sha`."""
    get = get or reader.get_ok
    ref = get(f"{base}/git/ref/tags/{tag}")
    obj = ref.get("object") or {}
    if obj.get("type") != "tag":
        raise _Stop(f"tag {tag} is not an annotated tag (object type {obj.get('type')!r})")
    target = get(f"{base}/git/tags/{obj['sha']}").get("object") or {}
    if target.get("type") != "commit" or target.get("sha") != sha:
        raise _Stop(f"tag {tag} peels to {target.get('sha')!r}, manifest sha is {sha}")


def _find_draft(reader, base, tag):
    matches = [r for r in reader.paginate(f"{base}/releases") if r.get("tag_name") == tag]
    if len(matches) != 1:
        raise _Stop(f"expected exactly one release tagged {tag}, found {len(matches)}")
    rel = reader.get_ok(f"{base}/releases/{matches[0]['id']}")
    if rel.get("tag_name") != tag or rel.get("draft") is not True:
        raise _Stop(f"release {matches[0]['id']} is not a draft for {tag}")
    return rel


def _wait_run(reader, base, svc, entry, clock, sleep, deadline, run_id=None, after_attempt=0,
              title=None):
    """Poll until THE deploy run is completed -> that run dict. Stops at `deadline`, a clock()
    value shared by every attempt of one deploy (DEPLOY_TIMEOUT_S after publish_repo began).

    The run is matched strictly: event release, head_branch the tag, head_sha the manifest
    sha, display_title exactly the deploy_run_name template with the tag filled in (set by the
    deploy workflow's run-name; default `Deploy <tag>`). Two matches are
    ambiguous and stop the publish. After a rerun, `completed` is ignored until run_attempt
    exceeds `after_attempt` (GitHub can still list the old failed attempt for a moment).
    """
    tag = entry.version
    title = title or f"Deploy {tag}"
    path = f"{base}/actions/workflows/{svc.deploy_workflow}/runs?event=release&per_page=30"
    errors = 0
    while True:
        body, errors = _poll_get(reader, path, errors)
        mine = [] if body is None else [
            r for r in body.get("workflow_runs", [])
            if r.get("event") == "release" and r.get("head_branch") == tag
            and r.get("head_sha") == entry.sha and r.get("display_title") == title
            and (run_id is None or r.get("id") == run_id)]
        if len(mine) > 1:
            raise _Stop(f"ambiguous: {len(mine)} deploy runs match {tag} at {entry.sha}: "
                        f"{sorted(r.get('id') for r in mine)}")
        if mine and mine[0].get("status") == "completed" \
                and (mine[0].get("run_attempt") or 1) > after_attempt:
            return mine[0]
        if clock() >= deadline:
            raise _Stop(f"timed out after {DEPLOY_TIMEOUT_S // 60} min (the job's budget, "
                        f"all attempts together) waiting for the "
                        f"{svc.deploy_workflow} run on {tag}"
                        + (f" (run {run_id}, waiting for attempt {after_attempt + 1}; "
                           "it may still finish)" if run_id else ""))
        sleep(POLL_S)


def _deploy(reader, writer, cfg, base, svc, entry, clock, sleep, deadline):
    """Wait for the deploy run; rerun its failed jobs up to MAX_DEPLOY_RETRIES times."""
    title = cfg.deploy_run_name.replace("{tag}", entry.version)

    def wait(run_id=None, after_attempt=0):
        return _wait_run(reader, base, svc, entry, clock, sleep, deadline, run_id,
                         after_attempt, title)

    _rerun_until_green(writer, cfg, entry, wait(), wait, clock, deadline)


def _rerun_until_green(writer, cfg, entry, run, wait, clock, deadline):
    """`run` is completed; `wait(run_id, after_attempt)` returns it completed again."""
    for retry in range(MAX_DEPLOY_RETRIES + 1):
        if run.get("conclusion") == "success":
            return
        if run.get("conclusion") not in RETRYABLE or retry == MAX_DEPLOY_RETRIES:
            why = "not retryable" if retry < MAX_DEPLOY_RETRIES else "retries exhausted"
            raise _Stop(f"Deploy run {run['id']} concluded {run.get('conclusion')!r} after "
                        f"{retry + 1} attempts ({why})" if retry else
                        f"Deploy run {run['id']} concluded {run.get('conclusion')!r} "
                        f"after 1 attempt ({why})")
        attempt = run.get("run_attempt") or 1
        left = deadline - clock()
        if left < MIN_RERUN_S:   # a rerun abandoned mid-flight may still go live
            raise _Stop(f"Deploy run {run['id']} concluded {run.get('conclusion')!r}; not re-run: "
                        f"{int(left)} s left of the job's {DEPLOY_TIMEOUT_S // 60} min budget")
        try:
            writer.rerun_failed(cfg.owner, entry.repo, run["id"])
        except (gh.GitHubError, gh.Refused) as ex:
            raise _Stop(f"rerun of failed deploy run {run['id']} refused: {ex}") from ex
        run = wait(run["id"], attempt)


def _dig(body, path):
    """The value at a dotted path inside nested JSON objects, or None."""
    for key in path.split("."):
        if not isinstance(body, dict):
            return None
        body = body.get(key)
    return body


def _check_health(svc, health_get, sleep, release=None):
    """`release` (tag, commit): the health response must also carry the commit at
    svc.commit_path, in the SAME response that reports healthy."""
    path, expect = svc.health or DEFAULT_HEALTH
    last = "no response"
    other = None    # (commit,) reported by the last healthy response, when it is not `commit`
    for i in range(HEALTH_TRIES):
        status, body = health_get(svc.health_url)
        got = _dig(body, path)
        other = None
        if status == 200 and got == expect:
            if release is None or _dig(body, svc.commit_path) == release[1]:
                return
            other = (_dig(body, svc.commit_path),)
        last = f"HTTP {status}, {path}={got!r}"
        if i < HEALTH_TRIES - 1:
            sleep(HEALTH_WAIT_S)
    if other:
        raise _Stop(f"the service reports commit {other[0]} at {svc.health_url} after "
                    f"{HEALTH_TRIES} tries; release {release[0]} is commit {release[1]}")
    raise _Stop(f"health {svc.health_url} never reported {path}={expect!r} ({last})")


def _check_assets(reader, base, release_id, svc, sleep):
    """kind download: the published Release must carry every configured asset, state uploaded."""
    missing = list(svc.assets)
    errors = 0
    last = {}
    for i in range(HEALTH_TRIES):
        rel, errors = _poll_get(reader, f"{base}/releases/{release_id}", errors, last)
        if rel is not None:
            have = {a.get("name") for a in rel.get("assets") or []
                    if isinstance(a, dict) and a.get("state") == "uploaded"}
            missing = [a for a in svc.assets if a not in have]
            if not missing:
                return
        if i < HEALTH_TRIES - 1:
            sleep(HEALTH_WAIT_S)
    note = f" (last read: HTTP {last['status']})" if last.get("status") else ""
    raise _Stop(f"release asset(s) missing or not in state 'uploaded' after "
                f"{HEALTH_TRIES} tries{note}: {', '.join(missing)}")


def publish_repo(reader, writer, cfg, entry, health_get, clock, sleep):
    # The shared Deploy deadline starts here, so the pre-deploy reads (draft, tag, PATCH) spend
    # the same budget instead of eating the safety margin.
    deadline = clock() + DEPLOY_TIMEOUT_S
    svc = cfg.service(entry.repo)
    if svc is None:
        return PublishResult(NOT_PUBLISHED, f"{entry.repo} is not in services.json")
    base = f"repos/{cfg.owner}/{entry.repo}"
    tag = entry.version
    try:
        rel = _find_draft(reader, base, tag)
        _peels_to(reader, base, tag, entry.sha)
    except (_Stop, gh.GitHubError) as ex:
        return PublishResult(NOT_PUBLISHED, str(ex))
    if svc.start == "dispatch":
        return _publish_and_start(reader, writer, cfg, base, svc, entry, rel, health_get, clock,
                                  sleep, deadline)
    try:
        writer.publish_release(cfg.owner, entry.repo, rel["id"])
    except (gh.GitHubError, gh.Refused) as ex:
        return PublishResult(NOT_PUBLISHED, f"PATCH failed: {ex} (re-check the release state)")
    try:
        again = reader.get_ok(f"{base}/releases/{rel['id']}")
        if again.get("tag_name") != tag or again.get("draft") is not False:
            raise _Stop(f"after PATCH release has tag_name={again.get('tag_name')!r} "
                        f"draft={again.get('draft')!r}")
        _peels_to(reader, base, tag, entry.sha)
    except (_Stop, gh.GitHubError) as ex:
        return PublishResult(POSTCHECK_FAILED,
                             f"{ex}. The deploy may already be live; investigate. Nothing "
                             "was reverted.")
    try:
        _deploy(reader, writer, cfg, base, svc, entry, clock, sleep, deadline)
        if svc.kind == "image":
            _check_health(svc, health_get, sleep)
        elif svc.kind == "download":
            _check_assets(reader, base, rel["id"], svc, sleep)
    except (_Stop, gh.GitHubError) as ex:
        return PublishResult(DEPLOY_FAILED, str(ex))
    return PublishResult(LIVE, "")


# -- dispatch mode: release-publish starts the deploy ---------------------------------------

_VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")


def _why(ex):
    """The text of a failure; an exception nobody expected is named by its type too."""
    if isinstance(ex, (_Stop, gh.GitHubError, gh.Refused)):
        return str(ex)
    return f"{type(ex).__name__}: {ex}"


def _get(reader, path, clock, sleep, deadline, kind=dict):
    """A JSON object (or a list, `kind`), read with the polling tolerance, inside the shared
    deadline."""
    errors, last = 0, {}
    while True:
        body, errors = _poll_get(reader, path, errors, last)
        if not errors:
            if not isinstance(body, kind):
                raise gh.GitHubError(f"GET {path}: the answer is not a JSON "
                                     f"{'object' if kind is dict else 'list'}")
            return body
        if clock() >= deadline:
            raise gh.GitHubError(f"GET {path}: HTTP {last['status']}", last["status"])
        sleep(POLL_S)


def _releases(reader, base, clock, sleep, deadline):
    """Every release of the repo, each page read with the polling tolerance."""
    releases = []
    for page in range(1, 201):
        found = _get(reader, f"{base}/releases?per_page=100&page={page}", clock, sleep, deadline,
                     list)
        if not found:
            return releases
        releases.extend(found)
    raise gh.GitHubError(f"GET {base}/releases: more than 200 pages")


def _not_started(cfg, svc, entry, reason):
    tag, wf, branch = entry.version, svc.deploy_workflow, cfg.base_branch
    return PublishResult(NOT_STARTED, (
        f"the Release {tag} is public and no deploy was started: {reason}. To finish, within 7 "
        "days re-run the FAILED jobs of this run (not all jobs): the re-run sends no publish "
        f"and starts {wf} on {branch} only if no deploy run for {tag} exists. Or, at any time, "
        f"start {wf} on {branch} by hand with tag {tag} and commit {entry.sha}, unless a newer "
        "version has been released since. If later services of this release are still drafts, "
        "the re-run ends red for them: they go into a new release PR."))


def _not_confirmed(cfg, entry, reason):
    title = cfg.deploy_run_name.replace("{tag}", entry.version)
    return PublishResult(DEPLOY_FAILED, (
        f"deploy start not confirmed: {reason}. A deploy run may have started. Nothing was "
        "re-sent. To finish, re-run the FAILED jobs of this run within 7 days: it takes the run "
        "if there is one and starts one if there is none. Later, look for a run titled "
        f'"{title}" before starting one by hand.'))


def _disagrees(reason):
    return PublishResult(POSTCHECK_FAILED, f"{reason}. No deploy was started, and a re-run will "
                                           "not start one while this holds.")


def _publish_and_start(reader, writer, cfg, base, svc, entry, rel, health_get, clock, sleep,
                       deadline):
    """Dispatch mode from the draft checks on: PATCH once, re-read, start the deploy."""
    tag, path = entry.version, f"{base}/releases/{rel['id']}"
    try:
        why = deploystart.tag_run_failure(reader, base, entry.repo, svc.deploy_workflow, tag,
                                          entry.sha)
    except gh.GitHubError as ex:
        why = str(ex)
    if why:
        return PublishResult(NOT_PUBLISHED, why)

    def get(p):
        return _get(reader, p, clock, sleep, deadline)

    try:
        writer.publish_release(cfg.owner, entry.repo, rel["id"])
    except Exception as ex:
        status = getattr(ex, "status", 0)
        if isinstance(ex, gh.Refused) or 400 <= status < 500:
            return PublishResult(NOT_PUBLISHED,
                                 f"PATCH failed: {ex} (re-check the release state)")
        # no answer: the publish may have taken effect, and is never sent again
        try:
            seen = None if get(path).get("draft") is False else "draft"
        except Exception as read:
            seen = f"HTTP {read.status}" if isinstance(read, gh.GitHubError) else _why(read)
        if seen:
            return PublishResult(POSTCHECK_FAILED, (
                f"the publish got no answer ({_why(ex)}) and the Release does not read as public "
                f"({seen}): it is not known whether {tag} is public. No deploy was started. "
                "Re-run the FAILED jobs of this run: it reads the Release and finishes or "
                "refuses."))
    try:
        again = get(path)
        if again.get("tag_name") != tag or again.get("draft") is not False:
            raise _Stop(f"after PATCH release has tag_name={again.get('tag_name')!r} "
                        f"draft={again.get('draft')!r}")
        _peels_to(reader, base, tag, entry.sha, get)
    except _Stop as ex:
        return _disagrees(ex)
    except gh.GitHubError as ex:
        if _transient(ex):
            return _not_started(cfg, svc, entry, ex)
        return _disagrees(ex)
    except Exception as ex:
        return _not_started(cfg, svc, entry, _why(ex))
    return _start(reader, writer, cfg, base, svc, entry, health_get, clock, sleep, deadline)


def _start(reader, writer, cfg, base, svc, entry, health_get, clock, sleep, deadline):
    """Send the dispatch, once, and follow the run it made."""
    try:
        run_id = writer.dispatch(cfg.owner, entry.repo, svc.deploy_workflow, cfg.base_branch,
                                 entry.version, entry.sha)
    except gh.Refused as ex:
        return _not_started(cfg, svc, entry, ex)
    except gh.GitHubError as ex:
        if not 400 <= ex.status < 500:
            return _not_confirmed(cfg, entry, ex)
        hint = {
            403: f"the token lacks Actions write on {entry.repo}",
            404: f"{svc.deploy_workflow} is not on {cfg.base_branch}, or the token cannot see "
                 f"{entry.repo}",
            422: f"{svc.deploy_workflow} on {cfg.base_branch} does not accept workflow_dispatch "
                 "with the inputs 'tag' and 'commit', or is disabled",
        }.get(ex.status)
        return _not_started(cfg, svc, entry, f"{ex}. {hint}" if hint else ex)
    except Exception as ex:
        return _not_confirmed(cfg, entry, _why(ex))
    return _follow(reader, writer, cfg, base, svc, entry, run_id, health_get, clock, sleep,
                   deadline)


def _wait_run_id(reader, base, cfg, svc, entry, run_id, clock, sleep, deadline, after_attempt=0):
    """Poll run `run_id` until it is completed -> that run dict. It must be a dispatch from the
    base branch and, once completed, carry the title of this tag."""
    title = cfg.deploy_run_name.replace("{tag}", entry.version)
    errors = 0
    while True:
        run, errors = _poll_get(reader, f"{base}/actions/runs/{run_id}", errors, missing_ok=True)
        if run is not None:
            done = run.get("status") == "completed" \
                and (run.get("run_attempt") or 1) > after_attempt
            if run.get("event") != "workflow_dispatch" \
                    or run.get("head_branch") != cfg.base_branch \
                    or (done and run.get("display_title") != title):
                raise _Stop(f"run {run_id} is not the deploy of {entry.version} from "
                            f"{cfg.base_branch}: event={run.get('event')}, "
                            f"branch={run.get('head_branch')}, title={run.get('display_title')}")
            if done:
                return run
        if clock() >= deadline:
            raise _Stop(f"timed out after {DEPLOY_TIMEOUT_S // 60} min (the job's budget, "
                        f"all attempts together) waiting for the {svc.deploy_workflow} run "
                        f"{run_id}"
                        + (f" (waiting for attempt {after_attempt + 1}; it may still finish)"
                           if after_attempt else ""))
        sleep(POLL_S)


def _check_live_job(reader, base, run_id, sha, clock, sleep, deadline):
    """The run must hold a successful job that proved commit `sha` live. A second attempt's
    default list still holds the jobs that were not run again."""
    jobs = []
    for page in range(1, 201):
        body = _get(reader, f"{base}/actions/runs/{run_id}/jobs?per_page=100&page={page}",
                    clock, sleep, deadline)
        found = body.get("jobs") or []
        jobs.extend(found)
        total = body.get("total_count")
        if not found or (total is not None and len(jobs) >= total):
            break
    proof = f"live-commit {sha}"
    if any(str(j.get("name")).endswith(proof) and j.get("conclusion") == "success"
           for j in jobs):
        return
    names = ", ".join(str(j.get("name")) for j in jobs) or "none"
    raise _Stop(f"run {run_id} ended green but holds no successful job '{proof}' (found: "
                f"{names}): the deploy run did not prove that the live revision runs the image "
                "of this commit")


def _follow(reader, writer, cfg, base, svc, entry, run_id, health_get, clock, sleep, deadline):
    """Wait for run `run_id`, re-run its failed jobs as usual, then prove what is live."""
    def wait(rid, after_attempt=0):
        return _wait_run_id(reader, base, cfg, svc, entry, rid, clock, sleep, deadline,
                            after_attempt)

    try:
        _rerun_until_green(writer, cfg, entry, wait(run_id), wait, clock, deadline)
        _check_live_job(reader, base, run_id, entry.sha, clock, sleep, deadline)
        _check_health(svc, health_get, sleep,
                      (entry.version, entry.sha) if svc.commit_path else None)
    except Exception as ex:
        return PublishResult(DEPLOY_FAILED, _why(ex))
    return PublishResult(LIVE, "")


def _dispatch_runs(reader, base, cfg, svc, since, clock, sleep, deadline):
    """Every run of the deploy workflow started by hand or by API on the base branch since
    `since`."""
    path = (f"{base}/actions/workflows/{svc.deploy_workflow}/runs?event=workflow_dispatch"
            f"&branch={quote(cfg.base_branch, safe='')}&created={quote('>=' + since, safe=':')}")
    runs = []
    for page in range(1, 201):
        found = _get(reader, f"{path}&per_page=100&page={page}", clock, sleep,
                     deadline)["workflow_runs"]
        if not found:
            break
        runs.extend(found)
    return runs


def finish_repo(reader, writer, cfg, entry, health_get, clock, sleep):
    """A second attempt, dispatch mode only. Sends no publish. Raises StillDraft when the
    Release is not public."""
    deadline = clock() + DEPLOY_TIMEOUT_S
    svc = cfg.service(entry.repo)
    base = f"repos/{cfg.owner}/{entry.repo}"
    tag = entry.version

    def get(p):
        return _get(reader, p, clock, sleep, deadline)

    try:
        releases = _releases(reader, base, clock, sleep, deadline)
        matches = [r for r in releases if r.get("tag_name") == tag]
        if len(matches) != 1:
            raise _Stop(f"expected exactly one release tagged {tag}, found {len(matches)}")
        if matches[0].get("draft") is not False:
            raise StillDraft(tag)
        since = matches[0].get("published_at")
        if not since:
            raise _Stop(f"the release tagged {tag} has no published_at")
        _peels_to(reader, base, tag, entry.sha, get)
        # versions compare as numbers, not as text
        public = [(tuple(map(int, m.groups())), m[0]) for m in
                  (_VERSION.fullmatch(r.get("tag_name") or "") for r in releases
                   if r.get("draft") is False) if m]
        mine = tuple(map(int, _VERSION.fullmatch(tag).groups()))
    except StillDraft:
        raise
    except _Stop as ex:
        return _disagrees(ex)
    except Exception as ex:
        # a 4xx is an answer; anything else leaves open what an earlier attempt started
        if isinstance(ex, gh.GitHubError) and not _transient(ex):
            return _disagrees(ex)
        return _not_confirmed(cfg, entry, _why(ex))
    if public and max(public)[0] > mine:
        return PublishResult(DEPLOY_FAILED, (
            f"release {max(public)[1]} of {entry.repo} is public and newer than {tag}; starting "
            f"{tag} now would put an older version live. Nothing was started."))
    try:
        runs = _dispatch_runs(reader, base, cfg, svc, since, clock, sleep, deadline)
        if not runs:
            run_id = None
        elif len(runs) == 1 and (
                runs[0].get("status") != "completed"
                or runs[0].get("display_title") == cfg.deploy_run_name.replace("{tag}", tag)):
            run_id = runs[0]["id"]
        else:
            ids = ", ".join(str(i) for i in sorted(r["id"] for r in runs))
            return PublishResult(DEPLOY_FAILED, (
                f"{len(runs)} runs of {svc.deploy_workflow} were started on {cfg.base_branch} "
                f"since {tag} was published ({ids}); none was started now. Check them; start "
                f"the deploy by hand only if none is for {tag}."))
    except Exception as ex:
        return _not_confirmed(cfg, entry, _why(ex))
    if run_id is None:
        return _start(reader, writer, cfg, base, svc, entry, health_get, clock, sleep, deadline)
    return _follow(reader, writer, cfg, base, svc, entry, run_id, health_get, clock, sleep,
                   deadline)
