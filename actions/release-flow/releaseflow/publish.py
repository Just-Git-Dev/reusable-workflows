"""H4: publish ONE repo's draft release and prove its deploy went live.

The workflow runs one job per repo in `order()` sequence, each with its own freshly minted
token; this module does the per-repo work. Before the only irreversible write (PATCH
draft:false) it re-asserts everything the draft stage established -- exactly one release with
the tag, still a draft, the tag is an ANNOTATED tag object peeling to the manifest sha -- so
a tag moved or a draft edited between stages is refused, not shipped. After the PATCH it
re-reads and re-asserts. If that post-check fails the deploy may already be running (the
release event fires on publish), so the status says so and nothing is ever PATCHed back.

Statuses:
  published+live             PATCHed, Deploy run succeeded, (image kind) health matched, (download kind) every asset uploaded
  published-deploy-failed    PATCHed; Deploy run failed/timed out, health never matched or an asset is missing
  published-postcheck-failed PATCHed; the re-read disagreed. Deploy MAY BE LIVE: investigate
  not published              refused or failed before/at the PATCH; the draft is untouched
"""

from __future__ import annotations

from typing import NamedTuple

import config
import gh

LIVE = "published+live"
DEPLOY_FAILED = "published-deploy-failed"
POSTCHECK_FAILED = "published-postcheck-failed"
NOT_PUBLISHED = "not published"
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


def order(cfg, entries):
    listed = {e.repo for e in entries}
    return [s.repo for s in cfg.services if s.repo in listed]


def _transient(ex):
    """A read that may succeed on the next poll: a network error (status 0) or HTTP 5xx."""
    return ex.status == 0 or ex.status >= 500


def _poll_get(reader, path, errors, last=None):
    """One polling GET -> (body, consecutive_errors). A transient failure counts as one more
    empty poll (body None); MAX_CONSECUTIVE_READ_ERRORS in a row, or any 4xx, raises. Only
    idempotent polling reads go through here -- writes and the one-shot checks never retry
    (a consumer release hit one HTTP 504 on the runs list and the whole publish stopped)."""
    try:
        body = reader.get_ok(path)
    except gh.GitHubError as ex:
        if not _transient(ex) or errors + 1 >= MAX_CONSECUTIVE_READ_ERRORS:
            raise
        if last is not None:
            last["status"] = ex.status       # the caller names it if it gives up
        return None, errors + 1
    if last is not None:
        last.pop("status", None)
    return body, 0


def _peels_to(reader, base, tag, sha):
    """The tag ref must be an annotated tag object whose target is commit `sha`."""
    ref = reader.get_ok(f"{base}/git/ref/tags/{tag}")
    obj = ref.get("object") or {}
    if obj.get("type") != "tag":
        raise _Stop(f"tag {tag} is not an annotated tag (object type {obj.get('type')!r})")
    target = reader.get_ok(f"{base}/git/tags/{obj['sha']}").get("object") or {}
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
    run = _wait_run(reader, base, svc, entry, clock, sleep, deadline, title=title)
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
        run = _wait_run(reader, base, svc, entry, clock, sleep, deadline, run["id"], attempt,
                        title)


def _dig(body, path):
    """The value at a dotted path inside nested JSON objects, or None."""
    for key in path.split("."):
        if not isinstance(body, dict):
            return None
        body = body.get(key)
    return body


def _check_health(svc, health_get, sleep):
    path, expect = svc.health or DEFAULT_HEALTH
    last = "no response"
    for i in range(HEALTH_TRIES):
        status, body = health_get(svc.health_url)
        got = _dig(body, path)
        if status == 200 and got == expect:
            return
        last = f"HTTP {status}, {path}={got!r}"
        if i < HEALTH_TRIES - 1:
            sleep(HEALTH_WAIT_S)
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
