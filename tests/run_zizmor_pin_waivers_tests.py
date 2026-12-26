#!/usr/bin/env python3
"""Tests for scripts/zizmor_pin_waivers.py: an unpinned `uses:` must fail even when a
`# zizmor: ignore[...]` comment or a zizmor.yml ignore hides it from the main zizmor run.
Also: dependabot.yml must leave this repo's own refs to the release stamp."""
import fnmatch
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "zizmor_pin_waivers.py"
SHA = "a" * 40
PINNED = f"actions/checkout@{SHA} # v5.0.0"
WAIVED_TAG = "actions/checkout@v5 # zizmor: ignore[unpinned-uses]"

WORKFLOW = """name: w
on: workflow_call
permissions: {{}}
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - uses: {uses}
"""
ACTION = """name: a
description: a
runs:
  using: composite
  steps:
    - uses: {uses}
"""


def run(workflow=PINNED, action=PINNED, policy=lambda text: text, extra_workflow=None):
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        (root / "zizmor.yml").write_text(policy((REPO / "zizmor.yml").read_text(encoding="utf-8")))
        shutil.copytree(REPO / "tests" / "fixtures" / "zizmor-pin-waivers",
                        root / "tests" / "fixtures" / "zizmor-pin-waivers")
        wf = root / ".github" / "workflows"
        wf.mkdir(parents=True)
        (wf / "w.yml").write_text(WORKFLOW.format(uses=workflow))
        if extra_workflow:
            (wf / "bad.yml").write_text(extra_workflow)
        (root / "actions" / "x").mkdir(parents=True)
        (root / "actions" / "x" / "action.yml").write_text(ACTION.format(uses=action))
        p = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)],
                           capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr


class Gate(unittest.TestCase):
    def test_sha_pins_pass(self):
        rc, out = run()
        self.assertEqual(rc, 0, out)
        self.assertIn("examined 2 files, 0 findings", out)

    def test_waived_tag_in_a_workflow_fails(self):
        rc, out = run(workflow=WAIVED_TAG)
        self.assertEqual(rc, 1, out)
        self.assertIn("w.yml", out)

    def test_waived_tag_in_a_composite_action_fails(self):
        rc, out = run(action=WAIVED_TAG)
        self.assertEqual(rc, 1, out)
        self.assertIn("action.yml", out)

    def test_ignore_comment_for_another_rule_passes(self):
        rc, out = run(action=f"actions/checkout@{SHA} # zizmor: ignore[artipacked]")
        self.assertEqual(rc, 0, out)

    def test_ignore_in_the_policy_file_does_not_hide_a_tag(self):
        rc, out = run(action="actions/checkout@v5", policy=lambda text: text.replace(
            "  unpinned-uses:\n", "  unpinned-uses:\n    ignore:\n      - action.yml\n", 1))
        self.assertEqual(rc, 1, out)
        self.assertIn("action.yml", out)

    def test_policy_that_allows_tags_makes_the_gate_inactive(self):
        rc, out = run(policy=lambda text: text.replace('"*": hash-pin', '"*": any'))
        self.assertEqual(rc, 1, out)
        self.assertIn("INACTIVE", out)

    def test_unparseable_file_fails(self):
        rc, out = run(extra_workflow=WORKFLOW.format(uses="actions/checkout@v5") + "  b: [\n")
        self.assertNotEqual(rc, 0, out)


class Dependabot(unittest.TestCase):
    def test_own_refs_are_left_to_the_release_stamp(self):
        text = (REPO / ".github" / "dependabot.yml").read_text(encoding="utf-8")
        self.assertRegex(text, re.compile(
            r"ignore:[\s\S]*dependency-name:\s*[\"']?Just-Git-Dev/reusable-workflows/\*"))

    def test_every_composite_action_folder_is_covered(self):
        # `directory: /` reads only .github/workflows and a root action.yml, so the pins inside
        # actions/*/action.yml stayed on a version with a published advisory (2026-12-26 entry).
        cfg = yaml.safe_load((REPO / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
        dirs = [d for u in cfg["updates"] if u["package-ecosystem"] == "github-actions"
                for d in u.get("directories", [u.get("directory")])]
        found = ["/" + str(p.parent.relative_to(REPO)) for p in sorted(REPO.glob("actions/*/action.yml"))]
        self.assertGreater(len(found), 5)
        self.assertIn("/", dirs)
        self.assertEqual([f for f in found if not any(fnmatch.fnmatch(f, d) for d in dirs if d != "/")], [])


if __name__ == "__main__":
    unittest.main()
