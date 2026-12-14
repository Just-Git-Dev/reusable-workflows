"""release.yml must refuse to tag a commit whose CI `all green` check-run is not green.

Two halves: the checker (scripts/check_release_green.py, driven with an injected fetch and a fake
clock, no network) and the shape of release.yml (the step exists, runs before the tag, and the job
has the deadline's headroom and the read permission the check-runs API needs).
"""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

import wf

sys.path.insert(0, str(wf.ROOT / "scripts"))
import check_release_green as crg  # noqa: E402

SHA = "d" * 40


def run(pages, deadline=60, interval=10):
    """pages: list of check-run lists returned on successive polls (the last repeats)."""
    clock = {"t": 0.0}
    polls = []

    def fetch(sha):
        polls.append(sha)
        return pages[min(len(polls), len(pages)) - 1]

    def sleep(s):
        clock["t"] += s

    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = crg.wait_for_green(SHA, fetch, deadline, interval, sleep, lambda: clock["t"])
    return rc, out.getvalue() + err.getvalue(), polls


def cr(conclusion, status="completed", name="all green", id_=1):
    return {"id": id_, "name": name, "status": status, "conclusion": conclusion}


class CheckerTests(unittest.TestCase):
    def test_success_passes_and_states_how_many_examined(self):
        rc, out, _ = run([[cr("success"), cr("success", name="lint", id_=2)]])
        self.assertEqual(rc, 0, out)
        self.assertIn("examined 2 check-run(s)", out)

    def test_no_such_check_fails(self):
        rc, out, _ = run([[cr("success", name="lint")]])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("examined 1 check-run(s)", out)
        self.assertIn("no check-run named", out)

    def test_no_check_runs_at_all_fails(self):
        rc, out, _ = run([[]])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("examined 0 check-run(s)", out)

    def test_every_non_success_conclusion_fails(self):
        for c in ("failure", "cancelled", "skipped", "neutral", "timed_out", "action_required", "stale", None):
            rc, out, _ = run([[cr(c)]])
            self.assertNotEqual(rc, 0, f"{c}: {out}")

    def test_waits_while_running_then_passes(self):
        rc, out, polls = run([[cr(None, "in_progress")], [cr(None, "queued")], [cr("success")]])
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(polls), 3)

    def test_waits_for_a_check_that_has_not_appeared_yet_then_passes(self):
        rc, out, polls = run([[], [cr("success")]])
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(polls), 2)

    def test_still_running_at_the_deadline_fails(self):
        rc, out, _ = run([[cr(None, "in_progress")]], deadline=60, interval=10)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("deadline", out)

    def test_never_appearing_at_the_deadline_fails(self):
        rc, out, _ = run([[]], deadline=30, interval=10)
        self.assertNotEqual(rc, 0, out)

    def test_failure_does_not_wait_out_the_deadline(self):
        rc, _, polls = run([[cr("failure")]], deadline=600)
        self.assertNotEqual(rc, 0)
        self.assertEqual(len(polls), 1)

    def test_newest_run_of_the_name_decides(self):
        # a re-run leaves an older failed check-run behind; the newer success counts
        rc, out, _ = run([[cr("failure", id_=1), cr("success", id_=9)]])
        self.assertEqual(rc, 0, out)
        rc, out, _ = run([[cr("success", id_=1), cr("failure", id_=9)]])
        self.assertNotEqual(rc, 0, out)

    def test_a_fetch_error_fails(self):
        def boom(sha):
            raise RuntimeError("gh: HTTP 403")
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            rc = crg.wait_for_green(SHA, boom, 30, 10, lambda s: None, lambda: 0.0)
        self.assertNotEqual(rc, 0)

    def test_sha_must_be_40_hex(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertNotEqual(crg.main(["--repo", "o/r", "--sha", "main"]), 0)


class ReleaseWorkflowShapeTests(unittest.TestCase):
    def setUp(self):
        self.doc = wf.load("release.yml")
        self.job = self.doc["jobs"]["release"]
        self.steps = self.job["steps"]

    def idx(self, needle):
        for i, s in enumerate(self.steps):
            if needle in s.get("run", ""):
                return i
        self.fail(f"no step runs {needle!r}")

    def test_check_runs_before_the_tag_is_created(self):
        self.assertLess(self.idx("make release-green"), self.idx("git tag -a"))

    def test_check_step_takes_values_through_env_and_never_skips(self):
        s = self.steps[self.idx("make release-green")]
        self.assertNotIn("${{", s["run"])
        self.assertNotIn("if", s, "the green check must not be conditional")
        self.assertNotIn("continue-on-error", s)
        self.assertIn("GH_TOKEN", s["env"])
        self.assertIn("REPO", s["env"])
        self.assertIn("git rev-parse HEAD", s["run"], "must check the commit that will be tagged")

    def test_job_timeout_leaves_headroom_over_the_deadline(self):
        self.assertGreaterEqual(self.job["timeout-minutes"], crg.DEADLINE_SECONDS // 60 + 10)

    def test_job_reads_check_runs(self):
        self.assertEqual(self.job["permissions"].get("checks"), "read")
        self.assertEqual(self.job["permissions"].get("contents"), "write")

    def test_makefile_target_exists(self):
        mk = (wf.ROOT / "Makefile").read_text()
        self.assertRegex(mk, r"(?m)^release-green:")


if __name__ == "__main__":
    unittest.main()
