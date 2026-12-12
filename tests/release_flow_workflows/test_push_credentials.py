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

    def test_read_back_step_after_the_push_compares_every_stamped_sha(self):
        names = [s.get("name", "") for s in self.steps]
        push = next(i for i, s in enumerate(self.steps) if PUSH.search(s.get("run", "").replace("\\\n", " ")))
        after = [s for s in self.steps[push + 1:] if "compare/" in s.get("run", "")]
        self.assertTrue(after, f"no read-back step (compare/<S>...<tag>) after the tag push: {names}")
        s = after[0]
        run = s["run"]
        self.assertIn("GH_TOKEN", s.get("env") or {})
        self.assertIn("VERSION", s.get("env") or {})
        self.assertNotIn("${{", run)
        self.assertIn("WORKFLOW_SOURCE_SHA", run)
        self.assertRegex(run, r"compare/\$\{?S\}?\.\.\.\$\{?VERSION\}?")
        self.assertIn("examined", run)
        self.assertRegex(run, r"-eq 0|== 0|-lt 1", "no failure when nothing was examined")
        self.assertRegex(run, r"ahead.*identical|identical.*ahead", "compare status is not checked")


if __name__ == "__main__":
    unittest.main()
