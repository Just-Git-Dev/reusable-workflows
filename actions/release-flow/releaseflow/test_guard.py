"""guard.check_merge link lag: GitHub can take minutes to link a merge commit to its PR, so an
empty commits/{sha}/pulls is retried and cross-checked against the closed-PR listing
(docs/release-flow.md, Stages step 2)."""

import io
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402
import guard  # noqa: E402
from fake_github import FakeClock, FakeGitHub, SHA_A, SHA_B  # noqa: E402

ROOT = "consumer-a-org/project"
OTHER = "c" * 40


def pr(number=7, merged=True, merge_sha=SHA_A, base="main", head=SHA_B):
    return {"number": number, "merged_at": "2026-10-09T00:00:00Z" if merged else None,
            "merge_commit_sha": merge_sha, "base": {"ref": base}, "head": {"sha": head}}


def world(conclusion="success"):
    f = FakeGitHub()
    p = f.repo("project")
    p.check_runs[SHA_B] = [{"name": "release-pr", "status": "completed", "id": 1,
                            "conclusion": conclusion, "app": {"slug": "github-actions"},
                            "check_suite": {"id": 55}}]
    p.suite_runs = {55: [{"path": ".github/workflows/release-pr.yml"}]}
    return f, p


class LinkLagTests(unittest.TestCase):
    def merge(self, f, clock=None, **kw):
        clock = clock or FakeClock()
        with redirect_stderr(io.StringIO()) as err:
            try:
                return guard.check_merge(gh.Reader(f), ROOT, SHA_A, "release-pr",
                                         sleep=clock.sleep, clock=clock, **kw)
            finally:
                self.err = err.getvalue()

    def test_fallback_finds_one_merged_pr_without_waiting(self):
        f, p = world()
        p.closed_pulls = [pr(7)]
        clock = FakeClock()
        self.assertEqual(self.merge(f, clock), 7)
        self.assertEqual(clock.sleeps, [])

    def test_fallback_ignores_unmerged_and_other_commits(self):
        f, p = world()
        p.closed_pulls = [pr(5, merged=False), pr(6, merge_sha=OTHER), pr(7)]
        self.assertEqual(self.merge(f), 7)
        p.closed_pulls = [pr(5, merged=False), pr(6, merge_sha=OTHER)]
        clock = FakeClock()
        with self.assertRaises(guard.GuardError):
            self.merge(f, clock)
        self.assertTrue(clock.sleeps)  # nothing matched: it waited, it did not accept

    def test_fallback_two_matches_fails_at_once(self):
        f, p = world()
        p.closed_pulls = [pr(7), pr(8)]
        clock = FakeClock()
        with self.assertRaises(guard.GuardError):
            self.merge(f, clock)
        self.assertEqual(clock.sleeps, [])

    def test_link_appears_on_third_attempt(self):
        f, p = world()
        clock = FakeClock()

        def sleep(s):
            clock.sleep(s)
            if len(clock.sleeps) == 2:
                p.pulls[SHA_A] = [pr(7)]
        with redirect_stderr(io.StringIO()) as err:
            n = guard.check_merge(gh.Reader(f), ROOT, SHA_A, "release-pr",
                                  sleep=sleep, clock=clock)
        self.assertEqual(n, 7)
        self.assertEqual(clock.sleeps, [30, 30])
        self.assertEqual(len([ln for ln in err.getvalue().splitlines() if ln.strip()]), 2)

    def test_never_linked_fails_as_direct_push_after_bounded_wait(self):
        f, _ = world()
        clock = FakeClock()
        with self.assertRaises(guard.GuardError) as cm:
            self.merge(f, clock)
        self.assertIn("direct push", str(cm.exception))
        self.assertEqual(len(clock.sleeps), 20)  # attempts at 0, 30 ... 600 s = 21
        self.assertTrue(all(s == 30 for s in clock.sleeps))
        self.assertEqual(clock.now, 600)
        self.assertIn("21", str(cm.exception))  # the attempt count is appended
        self.assertEqual(len([ln for ln in self.err.splitlines() if ln.strip()]), 20)
        lookups = [r for r in f.requests if r[1].startswith(f"repos/{ROOT}/pulls?state=closed")]
        self.assertEqual(len(lookups), 21)
        self.assertIn("base=main", lookups[0][1])

    def test_two_linked_prs_fail_at_once(self):
        f, p = world()
        p.pulls[SHA_A] = [pr(7), pr(8)]
        clock = FakeClock()
        with self.assertRaises(guard.GuardError) as cm:
            self.merge(f, clock)
        self.assertIn("2 PRs", str(cm.exception))
        self.assertEqual(clock.sleeps, [])

    def test_fallback_pr_still_needs_green_check(self):
        f, p = world(conclusion="failure")
        p.closed_pulls = [pr(7)]
        with self.assertRaises(guard.GuardError) as cm:
            self.merge(f)
        self.assertIn("did not conclude success", str(cm.exception))

    def test_fallback_pr_still_needs_base_branch(self):
        f, p = world()
        p.closed_pulls = [pr(7)]
        p.closed_pulls[0]["base"] = {"ref": "develop"}  # not even listed for base=main
        with self.assertRaises(guard.GuardError):
            self.merge(f)


if __name__ == "__main__":
    unittest.main()
