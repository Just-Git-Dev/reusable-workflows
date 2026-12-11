#!/usr/bin/env python3
"""Tests for scripts/zizmor_excessive_permissions.py: the gate must fail, never pass quietly, when
zizmor skips a file it cannot parse, and a clean tree must still pass."""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "zizmor_excessive_permissions.py"

GOOD = """name: good
on: workflow_call
permissions: {}
jobs:
  a:
    runs-on: ubuntu-latest
    permissions: {contents: read}
    steps:
      - run: echo hi
        shell: bash
"""
# Valid YAML that zizmor cannot parse as a workflow: zizmor skips it with a WARN and rc 0 unless
# --strict-collection is set. It also holds a write-all that would be a finding if it were audited.
UNPARSEABLE = """name: bad
on: workflow_call
permissions: write-all
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - run: echo hi
        shell: bash
        uses: x/y@v1
    bogus: [
"""
ACTION = """name: a
description: a
runs:
  using: composite
  steps:
    - run: echo hi
      shell: bash
"""


def make_root(tmp, bad):
    root = Path(tmp)
    shutil.copy(REPO / "zizmor.yml", root / "zizmor.yml")
    shutil.copytree(REPO / "tests" / "fixtures" / "zizmor-excessive-permissions",
                    root / "tests" / "fixtures" / "zizmor-excessive-permissions")
    wf = root / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "good.yml").write_text(GOOD)
    if bad:
        (wf / "bad.yml").write_text(UNPARSEABLE)
    (root / "actions" / "x").mkdir(parents=True)
    (root / "actions" / "x" / "action.yml").write_text(ACTION)
    return root


def run(root):
    p = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class Gate(unittest.TestCase):
    def test_clean_tree_passes(self):
        with tempfile.TemporaryDirectory() as t:
            rc, out = run(make_root(t, bad=False))
            self.assertEqual(rc, 0, out)
            self.assertIn("examined 2 files", out)

    def test_unparseable_workflow_fails_the_gate(self):
        with tempfile.TemporaryDirectory() as t:
            rc, out = run(make_root(t, bad=True))
            self.assertNotEqual(rc, 0, "zizmor skipped a file and the gate still passed:\n" + out)

    def test_input_count_matches_files_on_disk(self):
        spec = importlib.util.spec_from_file_location("zep", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(mod.count_inputs(make_root(t, bad=True)), 3)


if __name__ == "__main__":
    unittest.main()
