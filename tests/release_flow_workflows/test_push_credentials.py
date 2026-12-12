"""A `git push` after a credential-less checkout must bring its own token — every workflow here.

`persist-credentials: false` (zizmor's artipacked fix) leaves no auth on the clone, so a later
plain `git push` dies with "could not read Username". That is how the v4.0.0 release run
39588229527 failed: #146 added the flag to release.yml's checkout and no test noticed, because
nothing runs release.yml before a release. So: any step that runs `git push` in a job whose
checkout does not persist credentials must take a token through its own `env:` and use it.
"""
import re
import unittest

import wf

PUSH = re.compile(r"\bgit\b[^\n]*\bpush\b")


class PushCredentialTests(unittest.TestCase):
    def test_push_after_credentialless_checkout_supplies_a_token(self):
        examined = 0
        for f in sorted(wf.WORKFLOWS_DIR.glob("*.yml")):
            for jn, job in (wf.load(f.name).get("jobs") or {}).items():
                steps = job.get("steps") or []
                bare = any("actions/checkout@" in (s.get("uses") or "")
                           and (s.get("with") or {}).get("persist-credentials") is False
                           for s in steps)
                for s in steps:
                    run = (s.get("run") or "").replace("\\\n", " ")  # join `\` continuations
                    if not (bare and PUSH.search(run)):
                        continue
                    examined += 1
                    env = s.get("env") or {}
                    tokens = [k for k, v in env.items() if "token" in str(v).lower()]
                    self.assertTrue(tokens, f"{f.name}:{jn}: `git push` with no token in env")
                    self.assertTrue(any(f"${k}" in run or f"${{{k}}}" in run for k in tokens),
                                    f"{f.name}:{jn}: push step never uses its token")
        # release.yml's tag push is the known case; finding none means the scan is broken.
        self.assertGreaterEqual(examined, 1, "no push-after-bare-checkout step examined")


class ReleaseWorkflowInputsTests(unittest.TestCase):
    """release.yml cuts backports (Q7) and takes both inputs through `env`, never into a script."""

    def setUp(self):
        self.doc = wf.load("release.yml")
        self.steps = self.doc["jobs"]["release"]["steps"]

    def test_branch_input_defaults_to_main_and_is_validated(self):
        inputs = wf.on_block(self.doc)["workflow_dispatch"]["inputs"]
        self.assertIn("branch", inputs, "release.yml has no `branch` input")
        self.assertEqual(inputs["branch"].get("default"), "main")
        self.assertIsNot(inputs["branch"].get("required"), True)
        runs = "\n".join(s.get("run", "") for s in self.steps)
        # the accepted shapes are `main` and `release/v<N>`, and nothing else
        self.assertRegex(runs, r"main\|release/v", "no check that branch is main or release/v<N>")

    def test_version_and_branch_reach_run_bodies_only_through_env(self):
        examined = 0
        for s in self.steps:
            if "run" not in s:
                continue
            examined += 1
            self.assertNotIn("inputs.version", s["run"], f"{s.get('name')}: version spliced into run:")
            self.assertNotIn("inputs.branch", s["run"], f"{s.get('name')}: branch spliced into run:")
            self.assertNotIn("${{", s["run"], f"{s.get('name')}: expression inside run:")
        self.assertGreaterEqual(examined, 4, "examined suspiciously few run steps")
        env_values = {str(v) for s in self.steps for v in (s.get("env") or {}).values()}
        self.assertIn("${{ inputs.version }}", env_values)
        self.assertIn("${{ inputs.branch }}", env_values)

    def test_checkout_uses_the_branch_input(self):
        co = [s for s in self.steps if "actions/checkout@" in s.get("uses", "")][0]
        self.assertEqual(co["with"]["ref"], "${{ inputs.branch }}")

    def _read_back(self):
        hits = [(i, s) for i, s in enumerate(self.steps) if "Read back" in s.get("name", "")]
        self.assertEqual(len(hits), 1, "expected exactly one read-back step")
        return hits[0]

    def test_read_back_runs_before_the_tag_push(self):
        # tags are immutable (ruleset, no bypass): a check after the push can only leave a bad tag
        push = next(i for i, s in enumerate(self.steps) if PUSH.search(s.get("run", "").replace("\\\n", " ")))
        idx, s = self._read_back()
        self.assertLess(idx, push, "read-back runs after the tag push")
        run = s["run"]
        self.assertNotIn("${{", run)
        self.assertNotIn("gh api", run, "read-back should use local git, not a retryable API call")
        self.assertIn("WORKFLOW_SOURCE_SHA", run)
        self.assertRegex(run, r"merge-base --is-ancestor")
        self.assertIn("examined", run)
        self.assertRegex(run, r"-eq 0|== 0|-lt 1", "no failure when nothing was examined")

    def _run_read_back(self, text_for):
        """Run the step body in a throwaway repo; HEAD carries .github/w.yml = text_for(parent sha)."""
        import os
        import pathlib
        import subprocess
        import tempfile
        run = self._read_back()[1]["run"]
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        with tempfile.TemporaryDirectory() as d:
            def g(*a):
                return subprocess.run(["git", "-C", d, *a], capture_output=True, text=True, check=True, env=env)
            g("init", "-q")
            (pathlib.Path(d) / ".github").mkdir()
            (pathlib.Path(d) / ".github" / "seed").write_text("seed")
            g("add", "-A")
            g("commit", "-qm", "c1")
            c1 = g("rev-parse", "HEAD").stdout.strip()
            (pathlib.Path(d) / ".github" / "w.yml").write_text(text_for(c1))
            g("add", "-A")
            g("commit", "-qm", "c2")
            return subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=d, env=env,
                                  capture_output=True, text=True)

    def test_read_back_fails_on_zero_stamped_shas(self):
        p = self._run_read_back(lambda c: "uses: x/y@v1\n")
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("examined 0", p.stdout + p.stderr)

    def test_read_back_passes_for_an_ancestor_sha(self):
        p = self._run_read_back(lambda c: f"env:\n  WORKFLOW_SOURCE_SHA: {c}\n")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("examined 1", p.stdout)

    def test_read_back_fails_for_a_sha_that_is_not_an_ancestor(self):
        p = self._run_read_back(lambda c: "env:\n  WORKFLOW_SOURCE_SHA: " + "a" * 40 + "\n")
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
