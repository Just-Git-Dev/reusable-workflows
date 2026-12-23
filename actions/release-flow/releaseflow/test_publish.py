"""Tests for publish.py and guard.py (merge guard, concurrency)."""

import copy
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import gh  # noqa: E402
import guard  # noqa: E402
import manifest  # noqa: E402
import publish  # noqa: E402
import report  # noqa: E402
from fake_github import (ALLOWED, CFG_DICT, OWNER, PUBLISHED_AT, FakeClock,  # noqa: E402
                         FakeGitHub, SHA_A, SHA_B, SHA_C, job)
from test_cli import call, tmpdir  # noqa: E402

CFG = config.from_dict(CFG_DICT)
OK = [("in_progress", None), ("completed", "success")]


def world(deploys=OK):
    f = FakeGitHub()
    ents = {}
    for repo, ver, sha in (("core", "v0.132.0", SHA_A), ("gateway", "v0.38.0", SHA_B),
                           ("web", "v0.55.0", SHA_C)):
        r = f.repo(repo)
        r.stage_draft(ver, sha)
        r.deploy_script = deploys
        ents[repo] = manifest.Entry(repo, ver, sha)
    return f, ents


class Health:
    def __init__(self, *bodies):
        self.bodies, self.calls = list(bodies), []

    def __call__(self, url):
        self.calls.append(url)
        b = self.bodies[min(len(self.calls) - 1, len(self.bodies) - 1)]
        return 200, b


UP = {"data": {"status": "UP"}}
DEGRADED = {"data": {"status": "DEGRADED"}}


def run(f, ent, health=None, clock=None):
    clock = clock or FakeClock()
    res = publish.publish_repo(gh.Reader(f), gh.Writer(f), CFG, ent,
                               health or Health(UP), clock, clock.sleep)
    return res, clock


class PublishRepoTests(unittest.TestCase):
    def test_happy_image(self):
        f, e = world()
        h = Health(UP)
        res, _ = run(f, e["core"], h)
        self.assertEqual(res.status, publish.LIVE, res.detail)
        patches = [w for w in f.writes() if w[0] == "PATCH"]
        self.assertEqual(len(patches), 1)
        self.assertEqual(patches[0][2], {"draft": False})
        self.assertEqual(h.calls, ["https://auth.example/health"])
        self.assertFalse(f.repo("core").releases[0]["draft"])

    def test_pages_has_no_health_check(self):
        f, e = world()
        h = Health(DEGRADED)
        res, _ = run(f, e["web"], h)
        self.assertEqual(res.status, publish.LIVE)
        self.assertEqual(h.calls, [])

    def test_tag_moved_refuses_before_patch(self):
        f, e = world()
        r = f.repo("core")
        r.tag_objects[r.refs["v0.132.0"]["sha"]] = "d" * 40
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.NOT_PUBLISHED)
        self.assertIn("sha", res.detail)
        self.assertEqual(f.writes(), [])

    def test_lightweight_tag_refused(self):
        f, e = world()
        f.repo("core").refs["v0.132.0"] = {"type": "commit", "sha": SHA_A}
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.NOT_PUBLISHED)
        self.assertEqual(f.writes(), [])

    def test_already_published_refused(self):
        f, e = world()
        f.repo("core").releases[0]["draft"] = False
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.NOT_PUBLISHED)
        self.assertEqual(f.writes(), [])

    def test_no_release_or_two_releases_refused(self):
        f, e = world()
        f.repo("core").releases.clear()
        self.assertEqual(run(f, e["core"])[0].status, publish.NOT_PUBLISHED)
        f, e = world()
        f.repo("core").add_release("v0.132.0", draft=True)
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.NOT_PUBLISHED)
        self.assertEqual(f.writes(), [])

    def test_missing_tag_ref_refused(self):
        f, e = world()
        del f.repo("core").refs["v0.132.0"]
        self.assertEqual(run(f, e["core"])[0].status, publish.NOT_PUBLISHED)
        self.assertEqual(f.writes(), [])

    def test_tag_name_changed_after_patch(self):
        f, e = world()
        f.repo("core").after_patch = lambda repo, rel: rel.update(tag_name="v9.9.9")
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.POSTCHECK_FAILED)
        self.assertIn("investigate", res.detail)
        self.assertEqual([w[0] for w in f.writes()], ["PATCH"])  # never PATCHes back

    def test_tag_moved_after_patch(self):
        f, e = world()

        def move(repo, rel):
            repo.tag_objects[repo.refs["v0.132.0"]["sha"]] = "d" * 40
        f.repo("core").after_patch = move
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.POSTCHECK_FAILED)
        self.assertEqual([w[0] for w in f.writes()], ["PATCH"])

    def test_still_draft_after_patch(self):
        f, e = world()
        f.repo("core").after_patch = lambda repo, rel: rel.update(draft=True)
        self.assertEqual(run(f, e["core"])[0].status, publish.POSTCHECK_FAILED)

    def test_patch_http_error_is_not_published(self):
        f, e = world()
        f.fail.append(("PATCH", "releases/", 422))
        self.assertEqual(run(f, e["core"])[0].status, publish.NOT_PUBLISHED)

    def test_deploy_failure(self):
        f, e = world(deploys=[("completed", "failure")])
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("failure", res.detail)

    def test_deploy_timeout(self):
        f, e = world(deploys=[("in_progress", None)])
        res, clock = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("timed out", res.detail)
        self.assertGreaterEqual(clock.now, publish.DEPLOY_TIMEOUT_S)
        self.assertLess(clock.now, publish.DEPLOY_TIMEOUT_S + publish.POLL_S + 60)
        # the deadline leaves room for the proof and a safety margin inside the 55 min job
        self.assertLess(clock.now, 55 * 60 - publish.SAFETY_MARGIN_S)

    def test_slow_deploy_past_15_minutes_is_success(self):
        # F-058: a Deploy that runs its own Tests job first takes > 15 min and still succeeds
        f, e = world(deploys=[("in_progress", None)] * 90 + [("completed", "success")])
        res, clock = run(f, e["core"])
        self.assertEqual(res.status, publish.LIVE, res.detail)
        self.assertGreater(clock.now, 20 * 60)

    def test_deadline_is_shared_across_rerun_attempts(self):
        # a failure after a long wait, then a hanging rerun: the rerun gets only the time left
        f, e = world()
        f.repo("core").deploy_script = (
            [("in_progress", None)] * 100 + [("completed", "failure")]
            + [("in_progress", None)] * 10**4)
        res, clock = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("timed out", res.detail)
        self.assertLess(clock.now, publish.DEPLOY_TIMEOUT_S + publish.POLL_S + 60)
        # the rerun path really ran (else this passes vacuously), and only once
        self.assertEqual(len(self.reruns(f)), 1)
        self.assertGreater(clock.now, 100 * publish.POLL_S)
        self.assertIn("waiting for attempt 2", res.detail)

    def test_no_rerun_is_started_with_too_little_budget_left(self):
        # a failure seen ~30 s before the deadline must not start a rerun that would be
        # abandoned (and may then go live while the release is reported failed)
        n = int((publish.DEPLOY_TIMEOUT_S - 30) // publish.POLL_S)
        f, e = world()
        f.repo("core").deploy_script = (
            [("in_progress", None)] * n + [("completed", "failure")]
            + [("in_progress", None)] * 10**4)
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertEqual(self.reruns(f), [])
        self.assertIn("not re-run", res.detail)

    def test_deploy_run_never_appears_times_out(self):
        f, e = world(deploys=None)
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("timed out", res.detail)

    def test_other_branch_run_not_matched(self):
        # the fake always includes a failed main-branch run; it must be ignored
        f, e = world()
        self.assertEqual(run(f, e["web"])[0].status, publish.LIVE)

    def reruns(self, f):
        return [w for w in f.writes() if "rerun-failed-jobs" in w[1]]

    def test_max_retries_constant(self):
        self.assertEqual(publish.MAX_DEPLOY_RETRIES, 2)
        self.assertEqual(publish.MIN_RERUN_S, 10 * 60)   # docs/release-flow.md cites 10 min

    def test_failed_deploy_is_rerun_once_then_live(self):
        f, e = world(deploys=[("completed", "failure"), ("in_progress", None),
                              ("completed", "success")])
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.LIVE, res.detail)
        rr = self.reruns(f)
        self.assertEqual(len(rr), 1)
        self.assertTrue(rr[0][1].endswith("/actions/runs/2/rerun-failed-jobs"))  # THAT run id
        self.assertIsNone(rr[0][2])

    def test_cancelled_and_timed_out_are_retried(self):
        for concl in ("cancelled", "timed_out"):
            f, e = world(deploys=[("completed", concl), ("completed", "success")])
            self.assertEqual(run(f, e["core"])[0].status, publish.LIVE, concl)
            self.assertEqual(len(self.reruns(f)), 1)

    def test_other_conclusions_are_not_retried(self):
        f, e = world(deploys=[("completed", "skipped")])
        self.assertEqual(run(f, e["core"])[0].status, publish.DEPLOY_FAILED)
        self.assertEqual(self.reruns(f), [])

    def test_exactly_three_attempts_then_failed_with_count(self):
        f, e = world(deploys=[("completed", "failure")])
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertEqual(len(self.reruns(f)), 2)
        self.assertIn("3 attempts", res.detail)

    def test_stale_attempt_after_rerun_is_not_rerun_again(self):
        f, e = world(deploys=[("completed", "failure"), ("completed", "success")])
        f.repo("core").stale_after_rerun = 3  # old failed attempt still listed for 3 polls
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.LIVE, res.detail)
        self.assertEqual(len(self.reruns(f)), 1)

    def test_rerun_http_error_fails(self):
        f, e = world(deploys=[("completed", "failure")])
        f.fail.append(("POST", "rerun-failed-jobs", 403))
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("403", res.detail)

    def test_strict_run_match(self):
        base = {"id": 7, "head_branch": "v0.132.0", "head_sha": SHA_A, "event": "release",
                "display_title": "Deploy v0.132.0", "run_attempt": 1,
                "status": "completed", "conclusion": "success"}
        for change in ({"head_sha": SHA_B}, {"display_title": "Deploy v0.132.0 hotfix"},
                       {"event": "workflow_dispatch"}, {"head_branch": "main"},
                       {"display_title": "Deploy DRYRUN v0.132.0"}):
            f, e = world(deploys=None)
            # only a non-matching run exists: must time out, not accept it
            f.repo("core").extra_runs = [{**base, **change}]
            res, _ = run(f, e["core"])
            self.assertEqual(res.status, publish.DEPLOY_FAILED, change)
            self.assertIn("timed out", res.detail, change)

    def test_two_matching_runs_are_ambiguous(self):
        f, e = world()
        f.repo("core").extra_runs = [{
            "id": 9, "head_branch": "v0.132.0", "head_sha": SHA_A, "event": "release",
            "display_title": "Deploy v0.132.0", "run_attempt": 1, "status": "completed",
            "conclusion": "success"}]
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("ambiguous", res.detail)
        self.assertEqual(self.reruns(f), [])

    def test_worst_case_duration_fits_the_55_minute_job(self):
        f, e = world(deploys=[("in_progress", None)])
        # worst case: a failure, then a rerun that hangs; the one shared deadline ends the wait
        # (a timeout is not retried), so the whole step stays inside the job timeout
        f.repo("core").deploy_script = (
            [("completed", "failure")] + [("in_progress", None)] * 10**4)
        res, clock = run(f, e["core"], Health(DEGRADED))
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertLess(clock.now, 55 * 60)
        self.assertLess(publish.WORST_CASE_S, 55 * 60)

    def test_health_degraded_fails_after_retries(self):
        f, e = world()
        h = Health(DEGRADED)
        res, _ = run(f, e["core"], h)
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("DEGRADED", res.detail)
        self.assertGreater(len(h.calls), 1)

    def test_health_recovers_within_retries(self):
        f, e = world()
        res, _ = run(f, e["core"], Health(DEGRADED, DEGRADED, UP))
        self.assertEqual(res.status, publish.LIVE)

    def test_health_malformed_body_fails(self):
        f, e = world()
        res, _ = run(f, e["core"], Health({"status": "UP"}))  # no data.status
        self.assertEqual(res.status, publish.DEPLOY_FAILED)


class PollReadErrorTests(unittest.TestCase):
    """Read errors while polling are retried (docs/release-flow.md Stage 4): a consumer
    release hit one HTTP 504 on the runs list and the whole publish stopped."""

    RUNS = r"actions/workflows/.*/runs"

    def reruns(self, f):
        return [w for w in f.writes() if "rerun-failed-jobs" in w[1]]

    def runs_gets(self, f):
        return [r for r in f.requests if re.search(self.RUNS, r[1])]

    def test_one_504_on_runs_list_then_live(self):
        f, e = world()
        f.fail.append(("GET", self.RUNS, 504))
        res, clock = run(f, e["core"])
        self.assertEqual(res.status, publish.LIVE, res.detail)
        self.assertIn(publish.POLL_S, clock.sleeps)

    def test_one_network_error_then_live(self):
        f, e = world()
        f.fail.append(("GET", self.RUNS, 0))
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.LIVE, res.detail)

    def test_five_consecutive_504_stop_with_status_in_detail(self):
        f, e = world()
        f.fail.extend([("GET", self.RUNS, 504)] * 5)
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("504", res.detail)
        self.assertEqual(publish.MAX_CONSECUTIVE_READ_ERRORS, 5)
        self.assertEqual(len(self.runs_gets(f)), 5)

    def test_four_504_then_success_is_live(self):
        f, e = world()
        f.fail.extend([("GET", self.RUNS, 504)] * 4)
        self.assertEqual(run(f, e["core"])[0].status, publish.LIVE)

    def test_error_counter_resets_on_success(self):
        # 4 errors, an OK poll (run still in_progress), 4 more errors: never 5 in a row
        f, e = world()
        calls = {"n": 0}

        def flaky(method, path, body=None):
            if method == "GET" and re.search(self.RUNS, path):
                calls["n"] += 1
                if calls["n"] in (1, 2, 3, 4, 6, 7, 8, 9):
                    return 504, {"message": "injected"}
            return f(method, path, body)

        clock = FakeClock()
        res = publish.publish_repo(gh.Reader(flaky), gh.Writer(f), CFG, e["core"], Health(UP),
                                   clock, clock.sleep)
        self.assertEqual(res.status, publish.LIVE, res.detail)

    def test_404_on_runs_list_is_not_retried(self):
        f, e = world()
        f.fail.append(("GET", self.RUNS, 404))
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("404", res.detail)
        self.assertEqual(len(self.runs_gets(f)), 1)

    def test_patch_502_is_not_retried(self):
        f, e = world()
        f.fail.append(("PATCH", "releases/", 502))
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.NOT_PUBLISHED)
        self.assertEqual(len([w for w in f.requests if w[0] == "PATCH"]), 1)

    def test_rerun_502_is_not_retried(self):
        f, e = world(deploys=[("completed", "failure")])
        f.fail.append(("POST", "rerun-failed-jobs", 502))
        res, _ = run(f, e["core"])
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("502", res.detail)
        self.assertEqual(len(self.reruns(f)), 1)

    def test_asset_poll_503_once_then_live(self):
        d = copy.deepcopy(CFG_DICT)
        d["services"].append({"repo": "desktop", "kind": "download", "order": 9,
                              "deploy_workflow": "deploy.yml", "assets": ["Setup.msi"],
                              "ci": [{"workflow": "gate.yml"}]})
        cfg = config.from_dict(d)
        f = FakeGitHub()
        r = f.repo("desktop")
        rel = r.stage_draft("v1.0.0", SHA_A)
        rel["assets"] = [{"name": "Setup.msi", "state": "uploaded"}]
        r.deploy_script = OK
        ent = manifest.Entry("desktop", "v1.0.0", SHA_A)
        seen = {"n": 0}

        def flaky(method, path, body=None):
            # GETs of the release: draft check (1), post-PATCH re-read (2), asset poll (3)
            if method == "GET" and re.search(r"/releases/\d+$", path):
                seen["n"] += 1
                if seen["n"] == 3:
                    return 503, {"message": "injected"}
            return f(method, path, body)

        clock = FakeClock()
        res = publish.publish_repo(gh.Reader(flaky), gh.Writer(f), cfg, ent, Health(UP),
                                   clock, clock.sleep)
        self.assertEqual(res.status, publish.LIVE, res.detail)
        self.assertEqual(seen["n"], 4)
        self.assertIn(publish.HEALTH_WAIT_S, clock.sleeps)

    def test_asset_stop_names_last_http_status_when_final_poll_errored(self):
        d = copy.deepcopy(CFG_DICT)
        d["services"].append({"repo": "desktop", "kind": "download", "order": 9,
                              "deploy_workflow": "deploy.yml", "assets": ["Setup.msi"],
                              "ci": [{"workflow": "gate.yml"}]})
        cfg = config.from_dict(d)
        f = FakeGitHub()
        r = f.repo("desktop")
        rel = r.stage_draft("v1.0.0", SHA_A)
        rel["assets"] = [{"name": "Setup.msi", "state": "starter"}]   # never uploaded
        r.deploy_script = OK
        ent = manifest.Entry("desktop", "v1.0.0", SHA_A)
        seen = {"n": 0}

        def flaky(method, path, body=None):
            # release GETs: draft check (1), post-PATCH re-read (2), then the asset polls 3..8;
            # every even one errors, so the 6th (final) poll is a 503
            if method == "GET" and re.search(r"/releases/\d+$", path):
                seen["n"] += 1
                if seen["n"] > 2 and seen["n"] % 2 == 0:
                    return 503, {"message": "injected"}
            return f(method, path, body)

        clock = FakeClock()
        res = publish.publish_repo(gh.Reader(flaky), gh.Writer(f), cfg, ent, Health(UP),
                                   clock, clock.sleep)
        self.assertNotEqual(res.status, publish.LIVE)
        self.assertIn(f"after {publish.HEALTH_TRIES} tries (last read: HTTP 503)", res.detail)
        self.assertIn("Setup.msi", res.detail)

    def test_retried_polls_never_extend_past_the_deadline(self):
        f, e = world(deploys=[("in_progress", None)])
        n = {"i": 0}

        def flaky(method, path, body=None):
            if method == "GET" and re.search(self.RUNS, path):
                n["i"] += 1
                if n["i"] % 2:  # every other poll errors: never 5 in a row
                    return 504, {"message": "injected"}
            return f(method, path, body)

        clock = FakeClock()
        res = publish.publish_repo(gh.Reader(flaky), gh.Writer(f), CFG, e["core"], Health(UP),
                                   clock, clock.sleep)
        self.assertEqual(res.status, publish.DEPLOY_FAILED)
        self.assertIn("timed out", res.detail)
        self.assertLess(clock.now, publish.DEPLOY_TIMEOUT_S + publish.POLL_S + 1)
        self.assertEqual(set(clock.sleeps), {publish.POLL_S})


class OrderTests(unittest.TestCase):
    def test_config_order_listed_only(self):
        es = [manifest.Entry("web", "v1.0.0", SHA_A), manifest.Entry("core", "v1.0.0", SHA_B)]
        self.assertEqual(publish.order(CFG, es), ["core", "web"])


class GuardTests(unittest.TestCase):
    ROOT = "consumer-a-org/project"

    def fake(self):
        f = FakeGitHub()
        f.repos["project"] = f.repo("project")
        return f, f.repo("project")

    def pr(self, **kw):
        base = {"number": 7, "merged_at": "2026-10-09T00:00:00Z", "base": {"ref": "main"},
                "head": {"sha": SHA_B}}
        base.update(kw)
        return base

    def good(self):
        f, p = self.fake()
        p.pulls[SHA_A] = [self.pr()]
        p.check_runs[SHA_B] = [self.check(55)]
        p.suite_runs = {55: [{"path": ".github/workflows/release-pr.yml"}]}
        return f, p

    def check(self, suite, slug="github-actions", name="release-pr", conclusion="success"):
        return {"name": name, "status": "completed", "conclusion": conclusion,
                "app": {"slug": slug}, "check_suite": {"id": suite}}

    def test_same_named_check_from_another_app_or_workflow_is_refused(self):
        f, p = self.good()
        p.check_runs[SHA_B] = [self.check(55, slug="some-other-app")]
        with self.assertRaises(guard.GuardError) as cm:
            self.merge(f)
        self.assertIn("github-actions", str(cm.exception))
        # a genuine one alongside a spoofed one is still refused
        p.check_runs[SHA_B] = [self.check(55), self.check(55, slug="evil")]
        with self.assertRaises(guard.GuardError):
            self.merge(f)
        # same app, same name, but produced by a different workflow file
        f, p = self.good()
        p.suite_runs = {55: [{"path": ".github/workflows/evil.yml"}]}
        with self.assertRaises(guard.GuardError) as cm:
            self.merge(f)
        self.assertIn("release-pr.yml", str(cm.exception))
        # suite that maps to no workflow run at all
        p.suite_runs = {55: []}
        with self.assertRaises(guard.GuardError):
            self.merge(f)
        # check run without app / suite fields
        p.check_runs[SHA_B] = [{"name": "release-pr", "conclusion": "success"}]
        with self.assertRaises(guard.GuardError):
            self.merge(f)

    def merge(self, f):
        clock = FakeClock()  # a direct push waits out the link-lag window; not for real
        return guard.check_merge(gh.Reader(f), self.ROOT, SHA_A, "release-pr",
                                 sleep=clock.sleep, clock=clock)

    def test_ok(self):
        f, _ = self.good()
        self.assertEqual(self.merge(f), 7)

    def test_failures(self):
        f, p = self.good()
        p.pulls[SHA_A] = []
        with self.assertRaises(guard.GuardError):
            self.merge(f)
        p.pulls[SHA_A] = [self.pr(), self.pr(number=8)]
        with self.assertRaises(guard.GuardError):
            self.merge(f)
        p.pulls[SHA_A] = [self.pr(merged_at=None)]
        with self.assertRaises(guard.GuardError):
            self.merge(f)
        p.pulls[SHA_A] = [self.pr(base={"ref": "dev"})]
        with self.assertRaises(guard.GuardError):
            self.merge(f)

    def test_check_not_success(self):
        for runs in ([], [self.check(55, name="other")],
                     [self.check(55, conclusion="failure")],
                     [self.check(55, conclusion=None)],
                     [self.check(55), self.check(55, conclusion="failure")]):
            f, p = self.good()
            p.check_runs[SHA_B] = runs
            with self.assertRaises(guard.GuardError, msg=str(runs)):
                self.merge(f)

    def test_concurrent(self):
        f, p = self.fake()
        p.wf_runs = [{"id": 5, "status": "in_progress"}, {"id": 6, "status": "completed"}]
        guard.concurrent(gh.Reader(f), self.ROOT, "release.yml", 5)  # only itself: fine
        for st in ("queued", "in_progress", "waiting", "pending"):
            p.wf_runs = [{"id": 5, "status": "in_progress"}, {"id": 9, "status": st}]
            with self.assertRaises(guard.GuardError, msg=st):
                guard.concurrent(gh.Reader(f), self.ROOT, "release.yml", 5)


# -- dispatch mode: release-publish starts the deploy itself --------------------------------
# These go through the command (release_flow.main), so they depend on the config form, the
# exit code and the printed status, not on the signature of publish_repo or of the Writer.

TAG = "v0.132.0"
CORE = f"repos/{OWNER}/core"
DISPATCHES = f"{CORE}/actions/workflows/deploy.yml/dispatches"
BODY = {"ref": "main", "inputs": {"tag": TAG, "commit": SHA_A}, "return_run_details": True}
NOT_STARTED = "published-not-started"

N1_HEAD = f"the Release {TAG} is public and no deploy was started: "
N1_TAIL = (
    ". To finish, within 7 days re-run the FAILED jobs of this run (not all jobs): the re-run "
    f"sends no publish and starts deploy.yml on main only if no deploy run for {TAG} exists. "
    f"Or, at any time, start deploy.yml on main by hand with tag {TAG} and commit {SHA_A}, "
    "unless a newer version has been released since. If later services of this release are "
    "still drafts, the re-run ends red for them: they go into a new release PR.")
D2_HEAD = "deploy start not confirmed: "
D2_TAIL = (
    ". A deploy run may have started. Nothing was re-sent. To finish, re-run the FAILED jobs "
    "of this run within 7 days: it takes the run if there is one and starts one if there is "
    f'none. Later, look for a run titled "Deploy {TAG}" before starting one by hand.')
N2_TAIL = ". No deploy was started, and a re-run will not start one while this holds."
RERUN_REFUSAL = ("refusing to publish: GITHUB_RUN_ATTEMPT is '2', not '1' "
                 "(a re-run never publishes)")


def d3(rid, event="workflow_dispatch", branch="main", title=f"Deploy {TAG}"):
    return (f"run {rid} is not the deploy of {TAG} from main: event={event}, "
            f"branch={branch}, title={title}")


def up(commit, status="UP"):
    return {"data": {"status": status, "commit": commit}}


def dispatch_world():
    """core with a staged draft. No release-event run ever appears (deploy_script None), so
    only a run that the publish started itself can make it live."""
    f = FakeGitHub()
    r = f.repo("core")
    r.stage_draft(TAG, SHA_A)
    r.deploy_script = None
    # a repo that also builds on push has this run; it is not a run on the tag ref
    r.add_tag_run(TAG, SHA_A, n=3).update(head_branch="main", display_title="Build main")
    return f, r


def rerun_world():
    """The same after a first attempt that published the Release."""
    f, r = dispatch_world()
    r.releases[0].update(draft=False, published_at=PUBLISHED_AT)
    for older in ("v0.131.0", "v0.99.0"):   # v0.99.0 sorts above TAG as text
        r.add_release(older)
    return f, r


def add_unrelated_runs(r):
    """Runs of deploy.yml since the publish that are not a deploy from main: a push build on
    main and a dispatch on another branch."""
    r.add_run(TAG, SHA_A, event="push", display_title="Build main")
    r.add_run(TAG, SHA_A, head_branch="other")


class Outcome:
    def __init__(self, rc, out, err, clock):
        self.rc, self.err, self.clock = rc, err, clock
        res = json.loads(out) if out.strip() else {}
        self.status, self.detail = res.get("status"), res.get("detail", "")

    def __str__(self):
        return f"rc={self.rc} status={self.status!r} detail={self.detail!r} err={self.err!r}"


def command(f, attempt="1", health=None, start="dispatch", commit_path=None):
    """`release-flow publish` of core; `start` None keeps the string form of deploy_workflow."""
    cfg = copy.deepcopy(CFG_DICT)
    if start:
        form = {"file": "deploy.yml", "start": start}
        if commit_path:
            form["commit"] = {"path": commit_path}
        cfg["services"][0]["deploy_workflow"] = form
    clock = FakeClock()
    deps = {"transport": f, "health_get": health or Health(UP), "clock": clock,
            "sleep": clock.sleep}
    env = {"RELEASE_FLOW_READ_TOKEN": "r", "RELEASE_FLOW_WRITE_TOKEN": "w",
           "GITHUB_RUN_ATTEMPT": attempt}
    with tmpdir() as d:
        man, conf = Path(d) / "m.yaml", Path(d) / "services.json"
        man.write_text(f"services:\n  - {{repo: core, version: {TAG}, sha: {SHA_A}}}\n")
        conf.write_text(json.dumps(cfg))
        rc, out, err = call(["publish", str(man), "--repo", "core", "--config", str(conf),
                             "--allowed", ",".join(ALLOWED)], env, deps)
    return Outcome(rc, out, err, clock)


class DispatchCase(unittest.TestCase):
    def assertStatus(self, res, status):
        self.assertEqual(res.status, status, str(res))
        self.assertEqual(res.rc, 0 if status == publish.LIVE else 1, str(res))

    def assertWrapped(self, text, head, tail):
        """`text` is head + a reason + tail -> the reason."""
        self.assertTrue(text.startswith(head), f"{text!r} does not start with {head!r}")
        self.assertTrue(text.endswith(tail), f"{text!r} does not end with {tail!r}")
        return text[len(head):len(text) - len(tail)]

    def patches(self, f):
        return [w for w in f.writes() if w[0] == "PATCH"]

    def dispatches(self, f):
        return [w for w in f.writes() if w[1].endswith("/dispatches")]

    def reruns(self, f):
        return [w for w in f.writes() if w[1].endswith("/rerun-failed-jobs")]

    def gets(self, f, rx):
        return [r[1] for r in f.requests if r[0] == "GET" and re.search(rx, r[1])]

    def only_run(self, r):
        self.assertEqual(len(r.runs), 1, f"expected one dispatched run, got {sorted(r.runs)}")
        return next(iter(r.runs))


class DispatchPublishTests(DispatchCase):
    def test_dispatch_happy_image(self):  # T12
        f, r = dispatch_world()
        r.dispatch_jobs = [job(f"deploy / live-commit {SHA_A}")]
        res = command(f)
        self.assertStatus(res, publish.LIVE)
        self.assertEqual(f.writes(), [
            ("PATCH", f"{CORE}/releases/{r.releases[0]['id']}", {"draft": False}),
            ("POST", DISPATCHES, BODY)])
        jobs = self.gets(f, rf"/actions/runs/{self.only_run(r)}/jobs")
        self.assertTrue(jobs, "the run's jobs list was not read")
        self.assertIn("per_page=100", jobs[0])
        self.assertNotIn("filter=", "".join(jobs))

    def test_dispatch_reads_its_own_run_not_a_lookalike(self):  # T13
        f, r = dispatch_world()
        other = r.add_run(TAG, SHA_A, script=[("completed", "failure")])
        r.dispatch_script = [("in_progress", None)] * 3 + OK[-1:]
        res = command(f)
        self.assertStatus(res, publish.LIVE)
        mine = max(r.runs)
        self.assertNotEqual(mine, other)
        self.assertEqual(len(self.gets(f, rf"/actions/runs/{mine}$")), 4)
        self.assertEqual(self.gets(f, rf"/actions/runs/{other}\b"), [])
        self.assertEqual(self.reruns(f), [])

    def test_dispatch_4xx_is_published_not_started(self):  # T14
        hints = {403: "the token lacks Actions write on core",
                 404: "deploy.yml is not on main, or the token cannot see core",
                 422: "deploy.yml on main does not accept workflow_dispatch with the inputs "
                      "'tag' and 'commit', or is disabled"}
        for code, hint in hints.items():
            with self.subTest(code=code):
                f, _ = dispatch_world()
                f.fail_next("POST", r"/dispatches$", code)
                res = command(f)
                self.assertStatus(res, NOT_STARTED)
                self.assertEqual(res.detail,
                                 f"{N1_HEAD}POST {DISPATCHES}: HTTP {code}. {hint}{N1_TAIL}")
                self.assertEqual(len(self.dispatches(f)), 1)
        for code in (401, 429):   # no hint: the reason ends after the code
            with self.subTest(code=code):
                f, _ = dispatch_world()
                f.fail_next("POST", r"/dispatches$", code)
                res = command(f)
                self.assertStatus(res, NOT_STARTED)
                self.assertEqual(res.detail,
                                 f"{N1_HEAD}POST {DISPATCHES}: HTTP {code}{N1_TAIL}")
                self.assertEqual(len(self.dispatches(f)), 1)

    def test_dispatch_5xx_or_network_error_is_unconfirmed_and_never_resent(self):  # T15
        for how in (500, 502, 0, "answer lost"):
            with self.subTest(how=how):
                f, _ = dispatch_world()
                if how == "answer lost":
                    f.lose_answer("POST", r"/dispatches$")
                else:
                    f.fail_next("POST", r"/dispatches$", how)
                res = command(f)
                self.assertStatus(res, publish.DEPLOY_FAILED)
                self.assertWrapped(res.detail, D2_HEAD, D2_TAIL)
                self.assertEqual(len(self.dispatches(f)), 1)

    def test_dispatch_2xx_without_run_id_is_unconfirmed(self):  # T16
        for answer in ((204, None), (200, {}), (200, {"workflow_run_id": "7"})):
            with self.subTest(answer=answer):
                f, r = dispatch_world()
                r.dispatch_answer = answer
                res = command(f)
                self.assertStatus(res, publish.DEPLOY_FAILED)
                reason = self.assertWrapped(res.detail, D2_HEAD, D2_TAIL)
                self.assertIn(f"POST {DISPATCHES}: HTTP {answer[0]} without a workflow_run_id",
                              reason)
                self.assertEqual(len(self.dispatches(f)), 1)

    def test_dispatched_run_with_wrong_event_or_branch_stops(self):  # T17
        for field, value, found in (("event", "push", {"event": "push"}),
                                    ("head_branch", "other", {"branch": "other"})):
            with self.subTest(field=field):
                f, r = dispatch_world()
                r.dispatch_overrides = {field: value}
                r.dispatch_script = [("in_progress", None)]
                res = command(f)
                self.assertStatus(res, publish.DEPLOY_FAILED)
                self.assertEqual(res.detail, d3(self.only_run(r), **found))
                self.assertEqual(len(self.gets(f, r"/actions/runs/\d+$")), 1)  # first read stops it

    def test_dispatched_run_with_wrong_title_stops_at_completion(self):  # T18
        f, r = dispatch_world()
        r.dispatch_overrides = {"display_title": "Deploy main"}
        r.dispatch_script = [("in_progress", None)] * 2 + OK[-1:]
        res = command(f)
        self.assertStatus(res, publish.DEPLOY_FAILED)
        rid = self.only_run(r)
        self.assertEqual(res.detail, d3(rid, title="Deploy main"))
        self.assertEqual(len(self.gets(f, rf"/actions/runs/{rid}$")), 3)

    def test_dispatch_failed_run_is_rerun_then_live(self):  # T19
        f, r = dispatch_world()
        r.dispatch_script = [("completed", "failure"), ("in_progress", None), *OK[-1:]]
        res = command(f)
        self.assertStatus(res, publish.LIVE)
        self.assertEqual(len(self.dispatches(f)), 1)
        self.assertEqual(self.reruns(f), [
            ("POST", f"{CORE}/actions/runs/{self.only_run(r)}/rerun-failed-jobs", None)])
        with self.subTest("the old failed attempt still shows after the rerun"):
            f, r = dispatch_world()
            r.dispatch_script = [("completed", "failure"), ("in_progress", None), *OK[-1:]]
            r.stale_after_rerun = 3
            res = command(f)
            self.assertStatus(res, publish.LIVE)
            self.assertEqual(len(self.reruns(f)), 1)

    def test_dispatch_three_attempts_then_failed_with_count(self):  # T20
        f, r = dispatch_world()
        r.dispatch_script = [("completed", "failure")]
        res = command(f)
        self.assertStatus(res, publish.DEPLOY_FAILED)
        self.assertEqual(res.detail, f"Deploy run {self.only_run(r)} concluded 'failure' after "
                                     "3 attempts (retries exhausted)")
        self.assertEqual(len(self.dispatches(f)), 1)
        self.assertEqual(len(self.reruns(f)), 2)

    def test_dispatch_deadline_is_shared_across_attempts(self):  # T21
        f, r = dispatch_world()
        r.dispatch_script = ([("in_progress", None)] * 100 + [("completed", "failure")]
                             + [("in_progress", None)] * 10**4)
        res = command(f)
        self.assertStatus(res, publish.DEPLOY_FAILED)
        self.assertIn("timed out", res.detail)
        self.assertEqual(len(self.reruns(f)), 1)
        self.assertGreater(res.clock.now, 100 * publish.POLL_S)
        self.assertLess(res.clock.now, publish.DEPLOY_TIMEOUT_S + publish.POLL_S + 60)

    def test_refused_before_the_patch_when_a_run_exists_on_the_tag_ref(self):  # T22
        f, r = dispatch_world()
        r.add_tag_run(TAG, SHA_A, n=7)
        res = command(f)
        self.assertStatus(res, publish.NOT_PUBLISHED)
        self.assertEqual(res.detail, f"core: run 7 of deploy.yml already ran on the tag ref "
                                     f"{TAG} (event push); a repo in dispatch mode must not "
                                     "start its deploy from a tag")
        self.assertEqual(f.writes(), [])

    def test_run_not_readable_right_after_the_start(self):  # T23
        for times, status in ((2, publish.LIVE), (5, publish.DEPLOY_FAILED)):
            with self.subTest(times=times):
                f, _ = dispatch_world()
                f.fail_next("GET", r"/actions/runs/\d+$", 404, times=times)
                res = command(f)
                self.assertStatus(res, status)
                self.assertEqual(len(self.dispatches(f)), 1)
                if status != publish.LIVE:
                    self.assertIn("HTTP 404", res.detail)
                    self.assertEqual(len(self.gets(f, r"/actions/runs/\d+$")), 5)

    def test_green_run_without_the_live_commit_job_is_not_live(self):  # T24
        name = f"live / live-commit {SHA_A}"
        cases = {"no jobs": [],
                 "no such job": [job("deploy / deploy")],
                 "failed": [job(name, "failure")],
                 "skipped": [job(name, "skipped")],
                 "another sha": [job(f"live / live-commit {SHA_B}")],
                 "image check only": [job(f"image-check / image-commit {SHA_A}")]}
        for label, jobs in cases.items():
            with self.subTest(label):
                f, r = dispatch_world()
                r.dispatch_jobs = jobs
                res = command(f)
                self.assertStatus(res, publish.DEPLOY_FAILED)
                found = self.assertWrapped(
                    res.detail,
                    f"run {self.only_run(r)} ended green but holds no successful job "
                    f"'live-commit {SHA_A}' (found: ",
                    "): the deploy run did not prove that the live revision runs the image of "
                    "this commit")
                if not jobs:
                    self.assertEqual(found, "none")
                for one in jobs:
                    self.assertIn(one["name"], found)

    def test_optional_commit_at_the_health_url(self):  # T25
        with self.subTest("old commit, then the right one"):
            f, _ = dispatch_world()
            h = Health(up(SHA_B), up(SHA_A))
            res = command(f, health=h, commit_path="data.commit")
            self.assertStatus(res, publish.LIVE)
            self.assertEqual(len(h.calls), 2)
        with self.subTest("UP with the wrong commit on every try"):
            f, _ = dispatch_world()
            h = Health(up(SHA_B))
            res = command(f, health=h, commit_path="data.commit")
            self.assertStatus(res, publish.DEPLOY_FAILED)
            self.assertEqual(res.detail, f"the service reports commit {SHA_B} at "
                                         "https://auth.example/health after 6 tries; release "
                                         f"{TAG} is commit {SHA_A}")
            self.assertEqual(len(h.calls), publish.HEALTH_TRIES)
        with self.subTest("the right commit, not UP"):
            f, _ = dispatch_world()
            h = Health(up(SHA_A, "DEGRADED"))
            res = command(f, health=h, commit_path="data.commit")
            self.assertStatus(res, publish.DEPLOY_FAILED)
            self.assertEqual(len(h.calls), publish.HEALTH_TRIES)

    def test_one_502_on_the_reread_after_the_patch_is_tolerated(self):  # T26
        f, _ = dispatch_world()
        f.fail_next("GET", r"/releases/\d+$", 502, skip=1)   # the first read is the draft check
        res = command(f)
        self.assertStatus(res, publish.LIVE)
        self.assertEqual(len(self.patches(f)), 1)
        for rx in (r"/git/ref/tags/", r"/git/tags/"):   # the tag check after the PATCH
            with self.subTest(rx):
                f, _ = dispatch_world()
                f.fail_next("GET", rx, 502, skip=1)
                self.assertStatus(command(f), publish.LIVE)
                self.assertEqual(len(self.patches(f)), 1)

    def test_reread_failing_five_times_is_published_not_started(self):  # T27
        f, r = dispatch_world()
        f.fail_next("GET", r"/releases/\d+$", 502, times=5, skip=1)
        res = command(f)
        self.assertStatus(res, NOT_STARTED)
        reason = self.assertWrapped(res.detail, N1_HEAD, N1_TAIL)
        self.assertIn("502", reason)
        self.assertEqual(self.dispatches(f), [])
        self.assertEqual(len(self.gets(f, rf"/releases/{r.releases[0]['id']}$")), 6)
        for rx in (r"/git/ref/tags/", r"/git/tags/"):   # the same for the tag check
            with self.subTest(rx):
                f, _ = dispatch_world()
                f.fail_next("GET", rx, 502, times=5, skip=1)
                res = command(f)
                self.assertStatus(res, NOT_STARTED)
                self.assertIn("502", self.assertWrapped(res.detail, N1_HEAD, N1_TAIL))
                self.assertEqual(self.dispatches(f), [])
                self.assertEqual(len(self.gets(f, rx)), 6)

    def test_patch_without_answer_and_release_public_goes_on(self):  # T28
        for how in (0, 502):   # no answer at all, and a 5xx after the publish took effect
            with self.subTest(how=how):
                f, _ = dispatch_world()
                f.lose_answer("PATCH", r"/releases/\d+$", status=how)
                res = command(f)
                self.assertStatus(res, publish.LIVE)
                self.assertEqual(len(self.patches(f)), 1)
                self.assertEqual(len(self.dispatches(f)), 1)

    def test_patch_without_answer_and_release_not_readable_as_public(self):  # T29
        for how, seen in ((0, "draft"), (0, "HTTP 502"), (502, "draft"), (502, "HTTP 502")):
            with self.subTest(how=how, seen=seen):
                f, _ = dispatch_world()
                if seen == "draft":
                    f.fail_next("PATCH", r"/releases/\d+$", how)   # no effect
                else:
                    f.lose_answer("PATCH", r"/releases/\d+$", status=how)
                    f.fail_next("GET", r"/releases/\d+$", 502, times=100, skip=1)
                res = command(f)
                self.assertStatus(res, publish.POSTCHECK_FAILED)
                self.assertRegex(res.detail, (
                    r"^the publish got no answer \(.+\) and the Release does not read as "
                    rf"public \({seen}\): it is not known whether {re.escape(TAG)} is public\. "
                    r"No deploy was started\. Re-run the FAILED jobs of this run: it reads "
                    r"the Release and finishes or refuses\.$"))
                self.assertEqual(len(self.patches(f)), 1)
                self.assertEqual(self.dispatches(f), [])

    def test_patch_refused_with_4xx_is_not_published(self):  # T29, a refused publish
        for code in (403, 422):
            with self.subTest(code=code):
                f, r = dispatch_world()
                f.fail_next("PATCH", r"/releases/\d+$", code)
                res = command(f)
                self.assertStatus(res, publish.NOT_PUBLISHED)
                release = f"{CORE}/releases/{r.releases[0]['id']}"
                self.assertEqual(res.detail, f"PATCH failed: PATCH {release}: HTTP {code} "
                                             "(re-check the release state)")
                self.assertEqual(self.dispatches(f), [])

    def test_tag_moved_after_the_patch_starts_nothing(self):  # T30
        f, r = dispatch_world()
        r.after_patch = lambda repo, rel: repo.add_tag(TAG, "d" * 40)
        res = command(f)
        self.assertStatus(res, publish.POSTCHECK_FAILED)
        self.assertTrue(res.detail.endswith(N2_TAIL), str(res))
        self.assertIn(TAG, res.detail)
        self.assertEqual(self.dispatches(f), [])

    def test_client_refusal_during_dispatch_is_a_status_not_a_traceback(self):  # T31
        f, _ = dispatch_world()
        send = gh.Writer.request

        def refuse(writer, method, path, body=None):
            if path.endswith("/dispatches"):
                raise gh.Refused(f"{method} {path}: refused by the test")
            return send(writer, method, path, body)

        with mock.patch.object(gh.Writer, "request", refuse):
            res = command(f)
        self.assertStatus(res, NOT_STARTED)
        reason = self.assertWrapped(res.detail, N1_HEAD, N1_TAIL)
        self.assertIn(f"POST {DISPATCHES}: refused by the test", reason)
        self.assertEqual(self.dispatches(f), [])

    def test_jobs_list_is_read_with_tolerance_and_every_page(self):  # T65
        jobs_rx = r"/actions/runs/\d+/jobs"
        with self.subTest("one 502, then the list"):
            f, _ = dispatch_world()
            f.fail_next("GET", jobs_rx, 502)
            self.assertStatus(command(f), publish.LIVE)
            # page 1 twice (the 502, then the list); how the reading ends is not fixed here
            self.assertEqual(len(self.gets(f, jobs_rx + r"\?(.*&)?page=1(&|$)")), 2)
        with self.subTest("the live job is on the second page"):
            f, r = dispatch_world()
            r.dispatch_jobs = ([job(f"matrix ({i})") for i in range(130)]
                               + [job(f"live / live-commit {SHA_A}")])
            self.assertStatus(command(f), publish.LIVE)
            self.assertTrue(self.gets(f, jobs_rx + r"\?.*\bpage=2\b"), "page 2 was not read")
        with self.subTest("five 502 in a row"):
            f, _ = dispatch_world()
            f.fail_next("GET", jobs_rx, 502, times=5)
            res = command(f)
            self.assertStatus(res, publish.DEPLOY_FAILED)
            self.assertIn("HTTP 502", res.detail)
            self.assertEqual(len(self.gets(f, jobs_rx)), 5)


class DispatchRerunTests(DispatchCase):
    """A second attempt of the root run: it never publishes; it may start a missing deploy."""

    def test_rerun_public_release_without_a_run_starts_one(self):  # T32
        f, r = rerun_world()
        # a run from before the publish does not count
        r.add_run(TAG, SHA_A, created_at="2026-11-01T00:00:00Z")
        add_unrelated_runs(r)
        res = command(f, attempt="2")
        self.assertStatus(res, publish.LIVE)
        self.assertEqual(f.writes(), [("POST", DISPATCHES, BODY)])

    def test_rerun_takes_the_one_existing_run(self):  # T33
        for label, script in (("still running", [("in_progress", None)] * 3 + OK[-1:]),
                              ("finished under this title", OK[-1:])):
            with self.subTest(label):
                f, r = rerun_world()
                add_unrelated_runs(r)
                rid = r.add_run(TAG, SHA_A, script=script)
                res = command(f, attempt="2")
                self.assertStatus(res, publish.LIVE)
                self.assertEqual(f.writes(), [])
                self.assertTrue(self.gets(f, rf"/actions/runs/{rid}/jobs"))
        with self.subTest("finished without the live-commit job"):
            f, r = rerun_world()
            rid = r.add_run(TAG, SHA_A, jobs=[job("deploy / deploy")])
            res = command(f, attempt="2")
            self.assertStatus(res, publish.DEPLOY_FAILED)
            self.assertIn(f"run {rid} ended green but holds no successful job "
                          f"'live-commit {SHA_A}'", res.detail)
            self.assertEqual(f.writes(), [])

    def test_rerun_with_several_runs_refuses(self):  # T34
        for label, titles in (("two runs", (TAG, TAG)), ("one, another title", ("v0.131.0",))):
            with self.subTest(label):
                f, r = rerun_world()
                ids = [r.add_run(t, SHA_A) for t in titles]
                res = command(f, attempt="2")
                self.assertStatus(res, publish.DEPLOY_FAILED)
                listed = self.assertWrapped(
                    res.detail,
                    f"{len(ids)} runs of deploy.yml were started on main since {TAG} was "
                    "published (",
                    "); none was started now. Check them; start the deploy by hand only if "
                    f"none is for {TAG}.")
                self.assertEqual(sorted(map(int, re.findall(r"\d+", listed))), ids)
                self.assertEqual(f.writes(), [])

    def test_rerun_of_a_draft_is_refused_as_today(self):  # T35
        f, _ = dispatch_world()
        res = command(f, attempt="2")
        self.assertEqual(res.rc, 2, str(res))
        self.assertIn(RERUN_REFUSAL, res.err)
        self.assertEqual(f.writes(), [])
        # unlike release mode, the Release is read first: only a draft is refused like this
        self.assertTrue(self.gets(f, rf"^{CORE}/releases"), "the Release was not read")

    def test_rerun_with_a_moved_tag_starts_nothing(self):  # T36
        f, r = rerun_world()
        r.add_tag(TAG, "d" * 40)
        res = command(f, attempt="2")
        self.assertStatus(res, publish.POSTCHECK_FAILED)
        self.assertTrue(res.detail.endswith(N2_TAIL), str(res))
        self.assertIn(TAG, res.detail)
        self.assertEqual(f.writes(), [])

    def test_rerun_is_refused_when_a_higher_version_is_public(self):  # T37
        with self.subTest("public"):
            f, r = rerun_world()
            r.add_release("v0.140.0")
            res = command(f, attempt="2")
            self.assertStatus(res, publish.DEPLOY_FAILED)
            self.assertEqual(res.detail, f"release v0.140.0 of core is public and newer than "
                                         f"{TAG}; starting {TAG} now would put an older "
                                         "version live. Nothing was started.")
            self.assertEqual(f.writes(), [])
        with self.subTest("public, and lower as text"):
            f, r = rerun_world()
            r.add_release("v0.1000.0")   # newer than TAG as a version, below it as text
            res = command(f, attempt="2")
            self.assertStatus(res, publish.DEPLOY_FAILED)
            self.assertIn("release v0.1000.0 of core is public and newer than", res.detail)
            self.assertEqual(f.writes(), [])
        with self.subTest("still a draft"):
            f, r = rerun_world()
            r.add_release("v0.140.0", draft=True)
            res = command(f, attempt="2")
            self.assertStatus(res, publish.LIVE)
            self.assertEqual(f.writes(), [("POST", DISPATCHES, BODY)])


class DispatchRerunReadTests(DispatchCase):
    """A second attempt, or the re-read after the publish, when GitHub does not answer well."""

    RELEASES = rf"^{CORE}/releases\?"
    RUNS = r"/actions/workflows/deploy\.yml/runs\?"

    def assert_not_confirmed(self, f, res):
        self.assertStatus(res, publish.DEPLOY_FAILED)
        reason = self.assertWrapped(res.detail, D2_HEAD, D2_TAIL)
        self.assertIn("HTTP 502", reason)
        self.assertEqual(f.writes(), [])
        md = report.render("publish core", "failure", f"core: failure:{res.detail}")
        self.assertNotIn("burned", md)

    def test_rerun_tolerates_one_502_on_the_release_list(self):
        for page, skip in ((1, 0), (2, 1)):
            with self.subTest(page=page):
                f, _ = rerun_world()
                f.fail_next("GET", self.RELEASES, 502, skip=skip)
                res = command(f, attempt="2")
                self.assertStatus(res, publish.LIVE)
                self.assertEqual(f.writes(), [("POST", DISPATCHES, BODY)])

    def test_rerun_reads_that_keep_failing_do_not_deny_an_earlier_start(self):
        for name, rx in (("release list", self.RELEASES), ("tag ref", r"/git/ref/tags/"),
                         ("tag object", r"/git/tags/")):
            with self.subTest(name):
                f, _ = rerun_world()
                f.fail_next("GET", rx, 502, times=5)
                res = command(f, attempt="2")
                self.assert_not_confirmed(f, res)
                self.assertEqual(len(self.gets(f, rx)), 5)

    def test_rerun_4xx_on_the_release_list_is_a_disagreement(self):
        f, _ = rerun_world()
        f.fail_next("GET", self.RELEASES, 403)
        res = command(f, attempt="2")
        self.assertStatus(res, publish.POSTCHECK_FAILED)
        self.assertTrue(res.detail.endswith(N2_TAIL), str(res))
        self.assertEqual(f.writes(), [])

    def test_rerun_without_exactly_one_release_for_the_tag_starts_nothing(self):
        for found in (0, 2):
            with self.subTest(found=found):
                f, r = rerun_world()
                if found:
                    r.add_release(TAG)
                else:
                    r.releases.pop(0)
                res = command(f, attempt="2")
                self.assertStatus(res, publish.POSTCHECK_FAILED)
                self.assertEqual(res.detail, f"expected exactly one release tagged {TAG}, found "
                                             f"{found}{N2_TAIL}")
                self.assertEqual(f.writes(), [])

    def test_rerun_with_an_unreadable_run_list_starts_nothing(self):
        f, _ = rerun_world()
        f.fail_next("GET", self.RUNS, 502, times=5)
        res = command(f, attempt="2")
        self.assert_not_confirmed(f, res)
        self.assertEqual(len(self.gets(f, self.RUNS)), 5)

    def test_4xx_on_the_reread_after_the_patch_is_a_disagreement(self):
        for code in (403, 404):
            with self.subTest(code=code):
                f, r = dispatch_world()
                f.fail_next("GET", r"/releases/\d+$", code, skip=1)
                res = command(f)
                self.assertStatus(res, publish.POSTCHECK_FAILED)
                release = f"{CORE}/releases/{r.releases[0]['id']}"
                self.assertEqual(res.detail, f"GET {release}: HTTP {code}{N2_TAIL}")
                self.assertEqual(len(self.patches(f)), 1)
                self.assertEqual(self.dispatches(f), [])


class UnchangedGuardTests(unittest.TestCase):
    """What dispatch mode must not change. Green before and after it is built."""

    def test_release_mode_sends_what_it_sent_before(self):  # G1
        f, r = dispatch_world()
        r.deploy_script = OK
        res = command(f, start=None)
        self.assertEqual((res.rc, res.status), (0, publish.LIVE), str(res))
        release = f"{CORE}/releases/{r.releases[0]['id']}"
        tag = [("GET", f"{CORE}/git/ref/tags/{TAG}", None),
               ("GET", f"{CORE}/git/tags/{r.refs[TAG]['sha']}", None)]
        runs = ("GET", f"{CORE}/actions/workflows/deploy.yml/runs?event=release&per_page=30",
                None)
        self.assertEqual(f.requests, [
            ("GET", f"{CORE}/releases?per_page=100&page=1", None),
            ("GET", f"{CORE}/releases?per_page=100&page=2", None),
            ("GET", release, None),
            *tag,
            ("PATCH", release, {"draft": False}),
            ("GET", release, None),
            *tag,
            runs,
            runs])

    def test_time_budget_is_unchanged(self):  # G2
        self.assertEqual(publish.DEPLOY_TIMEOUT_S, 2695)
        self.assertEqual(publish.WORST_CASE_S, 3000)

    def test_release_mode_rerun_is_refused_as_today(self):  # G3
        f, _ = dispatch_world()
        res = command(f, attempt="2", start=None)
        self.assertEqual(res.rc, 2, str(res))
        self.assertIn(RERUN_REFUSAL, res.err)
        self.assertEqual(f.requests, [])


if __name__ == "__main__":
    unittest.main()
