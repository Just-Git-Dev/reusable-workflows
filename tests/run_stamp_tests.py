#!/usr/bin/env python3
"""Self-test for scripts/stamp_version.py — the release-time version sweeper.

Why this exists: every release since v1.20.0 needed a manual `perl -pi` pass over
docs/ + README.md, which is exactly the chore that gets skipped — 39 example pins
once sat on twelve different tags. The sweep is now a script, so the script itself
needs the tests: a bad rewrite would silently corrupt 22 shipped workflows.

The text-level functions are pure (str -> str), so these run against fixtures in
memory; only the repo-wide scan touches disk, and it asserts against the real tree.

Usage:  python3 tests/run_stamp_tests.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import stamp_version as S  # noqa: E402

FAILURES = []


def check(label, got, want):
    if got != want:
        FAILURES.append(f"{label}\n     got: {got!r}\n    want: {want!r}")
        print(f"  FAIL {label}")
    else:
        print(f"  ok   {label}")


# --------------------------------------------------------------------------
# stamping a workflow

UNSTAMPED = """\
name: Deploy (reusable)

on:
  workflow_call:
    inputs:
      service:
        type: string

jobs:
  deploy:
    runs-on: ubuntu-latest
"""

STAMPED = """\
name: Deploy (reusable)

on:
  workflow_call:
    inputs:
      service:
        type: string

env:
  # Stamped by scripts/stamp_version.py at release time; CI asserts it matches
  # the tag. A called workflow cannot discover its own ref at runtime.
  WORKFLOW_VERSION: v1.24.0

jobs:
  deploy:
    runs-on: ubuntu-latest
"""


def test_stamp_inserts_env_block():
    out, changed = S.stamp_workflow(UNSTAMPED, "v1.24.0")
    check("insert: produces the expected block", out, STAMPED)
    check("insert: reports a change", changed, True)
    check("insert: stamp is readable back", S.find_stamp(out), "v1.24.0")


def test_stamp_is_idempotent():
    out, changed = S.stamp_workflow(STAMPED, "v1.24.0")
    check("idempotent: text unchanged", out, STAMPED)
    check("idempotent: reports no change", changed, False)


def test_restamp_replaces_value_only():
    out, changed = S.stamp_workflow(STAMPED, "v1.25.0")
    check("restamp: reports a change", changed, True)
    check("restamp: new value", S.find_stamp(out), "v1.25.0")
    check("restamp: no duplicate env block", out.count("\nenv:\n"), 1)
    check("restamp: comment preserved", "Stamped by scripts/stamp_version.py" in out, True)


def test_stamp_uses_existing_env_block():
    text = "on:\n  workflow_call:\n\nenv:\n  FOO: bar\n\njobs:\n  a:\n    runs-on: x\n"
    out, changed = S.stamp_workflow(text, "v1.24.0")
    check("existing env: no second block", out.count("\nenv:\n"), 1)
    check("existing env: keeps FOO", "  FOO: bar\n" in out, True)
    check("existing env: stamped", S.find_stamp(out), "v1.24.0")
    check("existing env: reports a change", changed, True)


# --------------------------------------------------------------------------
# rewriting doc pins

DOC = """\
Pin an exact release:

```yaml
jobs:
  deploy:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v1.22.0
    secrets: inherit
  ci:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/ci-node.yml@v1.23.0
```

Third-party actions stay pinned to SHAs:
`uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`
and another org's reusable is not ours:
`uses: other-org/reusable-workflows/.github/workflows/ci-node.yml@v1.0.0`
"""


def test_bump_pins_rewrites_only_our_pins():
    out, n = S.bump_pins(DOC, "v1.24.0")
    check("pins: two rewritten", n, 2)
    check("pins: all ours now current", sorted(set(S.find_pins(out))), ["v1.24.0"])
    check(
        "pins: third-party SHA untouched",
        "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in out,
        True,
    )
    check(
        "pins: another org untouched",
        "other-org/reusable-workflows/.github/workflows/ci-node.yml@v1.0.0" in out,
        True,
    )


def test_bump_pins_idempotent():
    once, _ = S.bump_pins(DOC, "v1.24.0")
    twice, n = S.bump_pins(once, "v1.24.0")
    check("pins: second pass is a no-op", twice, once)
    check("pins: second pass reports zero", n, 0)


def test_action_pins_are_swept_and_reconciled():
    # Composite actions under actions/ carry no stamp, so their doc pins are the
    # only version they have. If the sweep missed them, a stale action pin would
    # pass `--check` and ship docs pointing at a release without the action.
    text = "- uses: Just-Git-Dev/reusable-workflows/actions/check-release-gate@v1.22.0\n"
    out, n = S.bump_pins(text, "v1.24.0")
    check("action pin: rewritten", n, 1)
    check("action pin: now current", S.find_pins(out), ["v1.24.0"])
    problems = S.reconcile({"wf.yml": "v1.24.0"}, {"docs/a.md": S.find_pins(text)})
    check("action pin: stale one is reported",
          problems, ["docs/a.md: example pinned to v1.22.0, expected v1.24.0"])


def test_workflow_action_pins_are_swept_and_checked():
    # A wrapper workflow calls its composite action REMOTELY (`uses: Just-Git-Dev/reusable-workflows/
    # actions/<name>@<sha>  # vX.Y.Z`). That pin lives in the workflow, not a doc: if the sweep skipped
    # workflows, workflow vX.Y.Z would call the action at the PREVIOUS release (where it may not
    # exist) and `--check` would still pass. Found stamping v4.1.0, before release (2026-10-21 RCA).
    # Since the SHA stamp the inner-ref scan carries it: it must find the SHA-form ref whose
    # comment is the file's stamp, and `--check` must count it.
    files = {_rel(p) for p in S.pin_files(ROOT)}
    total = 0
    for wrapper in (".github/workflows/sync-bundle-key.yml",
                    ".github/workflows/rotate-external-secret.yml"):
        check(f"workflow pins: {wrapper} is swept", wrapper in files, True)
        text = (ROOT / wrapper).read_text()
        refs = [ref for line in text.splitlines() if (ref := S.parse_inner_ref(line))
                and ref["target"].startswith("actions/")]
        check(f"workflow pins: {wrapper} has a SHA ref carrying the file's stamp",
              [(ref["kind"], ref["comment"]) for ref in refs], [("sha", S.find_stamp(text))] * len(refs) or None)
    for p in S.reusables():
        total += sum(1 for line in p.read_text().splitlines() if S.parse_inner_ref(line))
    run = subprocess.run([sys.executable, str(SCRIPT_SRC), "--check"], cwd=ROOT, capture_output=True, text=True)
    check("workflow pins: --check counts every inner ref, wrappers included",
          f"examined {total} inner refs" in run.stdout + run.stderr, True)


def _rel(p):
    return str(Path(p).resolve().relative_to(ROOT))


def test_find_pins_ignores_v1_alias():
    # `v1` is a frozen legacy alias (CLAUDE.md); the sweep must not drag it forward,
    # or a doc that deliberately documents the alias would be rewritten every release.
    text = "uses: Just-Git-Dev/reusable-workflows/.github/workflows/ci-go.yml@v1\n"
    out, n = S.bump_pins(text, "v1.24.0")
    check("alias: v1 not rewritten", out, text)
    check("alias: reported as unchanged", n, 0)
    check("alias: not collected as a pin", S.find_pins(text), [])


# --------------------------------------------------------------------------
# version parsing / validation


def test_version_must_be_a_release_tag():
    for bad in ["1.24.0", "v1.24", "v1.24.0-rc1", "main"]:
        try:
            S.parse_version(bad)
            FAILURES.append(f"version: {bad!r} should have been rejected")
            print(f"  FAIL version: {bad!r} accepted")
        except SystemExit:
            print(f"  ok   version: {bad!r} rejected")
    check("version: v1.24.0 accepted", S.parse_version("v1.24.0"), "v1.24.0")


# --------------------------------------------------------------------------
# repo-wide consistency (the CI check, run against the real tree)


def test_repo_is_internally_consistent():
    report = S.scan(ROOT)
    check("repo: no disagreement", report.problems, [])
    check("repo: every reusable is stamped", report.unstamped, [])
    check("repo: one version across the tree", sorted(report.versions), [report.version])
    # Hand-maintained on purpose: deriving it from the same scan would make the
    # assertion a tautology. Bump it when a reusable is ADDED (28 as of
    # service-alerts, 2026-09-23; 48 with env-up, cloud-run-domain-mapping, ensure-turnstile; 50 with bootstrap-pubsub, ensure-firebase-auth, 2026-12-17; 51 with release-live-check, 2026-12-23; 52 with watch-scheduled, 2026-12-30) — if it fails without one being added,
    # a workflow has silently stopped being stamped, which is the point.
    check("repo: stamped 52 reusables", len(report.stamps), 52)


def test_scan_flags_a_stale_pin(tmp_check=True):
    report = S.scan(ROOT)
    # Simulate a forgotten sweep: one doc left behind at the previous tag.
    stale = {**report.stamps}
    pins = {**report.pins, "docs/forgotten.md": ["v1.22.0"]}
    problems = S.reconcile(stamps=stale, pins=pins)
    check("stale pin: reported", any("forgotten.md" in p for p in problems), True)


def test_scan_flags_a_missing_stamp():
    report = S.scan(ROOT)
    stamps = {k: v for k, v in report.stamps.items()}
    stamps["\u200bmissing.yml"] = None
    problems = S.reconcile(stamps=stamps, pins=report.pins)
    check("missing stamp: reported", any("missing.yml" in p for p in problems), True)


# --------------------------------------------------------------------------
# the gate asserts its own COVERAGE: a pin outside the swept set must fail --check

def test_coverage_flags_an_unswept_file_with_a_pin():
    texts = {
        "docs/a.md": "uses: Just-Git-Dev/reusable-workflows/actions/x@v1.2.3\n",
        "ops/new.yml": "    uses: Just-Git-Dev/reusable-workflows/.github/workflows/ci-go.yml@v1.2.3\n",
        "notes.txt": "no pin here, only `uses: .../reusable-workflows/...@` prose\n",
    }
    problems = S.coverage_problems(texts, swept={"docs/a.md"}, exempt={})
    check("coverage: unswept pin file reported", [p for p in problems if "ops/new.yml" in p] != [], True)
    check("coverage: swept file not reported", any("docs/a.md" in p for p in problems), False)
    check("coverage: prose without a ref not reported", any("notes.txt" in p for p in problems), False)


def test_coverage_catches_shapes_pin_re_misses():
    # Not matched by PIN_RE (branch ref, quoted, a SHA) but still a pin shape.
    texts = {
        "a.yml": "    uses: Just-Git-Dev/reusable-workflows/actions/x@main\n",
        "b.yml": "    uses: 'Just-Git-Dev/reusable-workflows/actions/x@v1'\n",
        "c.yml": "    uses: Just-Git-Dev/reusable-workflows/actions/x@" + "a" * 40 + "\n",
    }
    problems = S.coverage_problems(texts, swept=set(), exempt={})
    check("coverage: loose shapes all reported", sorted(p.split(":")[0] for p in problems), ["a.yml", "b.yml", "c.yml"])


def test_coverage_exemptions():
    texts = {"tests/fixture.py": "uses: Just-Git-Dev/reusable-workflows/actions/x@v1.2.3\n"}
    check("coverage: exempt file passes",
          S.coverage_problems(texts, swept=set(), exempt={"tests/fixture.py": "fixture"}), [])
    stale = S.coverage_problems({"tests/fixture.py": "nothing\n"}, swept=set(),
                                exempt={"tests/fixture.py": "fixture"})
    check("coverage: exemption that no longer needs it is reported", len(stale), 1)


def test_repo_coverage_is_complete():
    problems, examined = S.scan_coverage(ROOT)
    check("repo coverage: no unswept pin file", problems, [])
    check("repo coverage: examined a real file set", examined > 100, True)


# --------------------------------------------------------------------------
# RELEASE_FLOW_TREE: the content pin of actions/release-flow (docs/release-flow.md)

T0 = "0" * 40
T1 = "1" * 40
WITH_TREE = """\
env:
  WORKFLOW_VERSION: v3.2.0
  RELEASE_FLOW_TREE: "%s"   # tree of actions/release-flow

jobs:
  x:
    runs-on: ubuntu-latest
""" % T0


def test_tree_stamp_sets_only_the_value():
    check("tree: found", S.find_tree(WITH_TREE), T0)
    check("tree: absent is None", S.find_tree(UNSTAMPED), None)
    new, changed = S.stamp_tree(WITH_TREE, T1)
    check("tree: changed", changed, True)
    check("tree: new value read back", S.find_tree(new), T1)
    check("tree: only that line differs", new.replace(T1, T0), WITH_TREE)
    check("tree: trailing comment kept", "# tree of actions/release-flow" in new, True)
    again, changed2 = S.stamp_tree(new, T1)
    check("tree: idempotent", (again, changed2), (new, False))
    plain, changed3 = S.stamp_tree(UNSTAMPED, T1)
    check("tree: a workflow without the key is left alone", (plain, changed3), (UNSTAMPED, False))


def test_tree_must_be_40_hex():
    for bad in ("", "abc", "G" * 40, "1" * 39, "1" * 41):
        try:
            S.stamp_tree(WITH_TREE, bad)
            got = "accepted"
        except SystemExit:
            got = "refused"
        check(f"tree: {bad[:8]!r} refused", got, "refused")


def test_tree_problems():
    trees = {"a.yml": T1, "b.yml": T0}
    problems = S.tree_problems(trees, T1)
    check("tree check: stale one reported", [p.split(":")[0] for p in problems], ["b.yml"])
    check("tree check: all agree", S.tree_problems({"a.yml": T1}, T1), [])
    check("tree check: none carry it, nothing to check", S.tree_problems({}, None), [])
    unresolved = S.tree_problems(trees, None)
    check("tree check: unresolvable tree is a problem, not a pass", len(unresolved), 1)


def test_scan_collects_trees():
    report = S.scan(ROOT)
    check("scan: trees come only from workflows that carry the key",
          all(S.TREE_RE.search((ROOT / n).read_text()) for n in report.trees), True)
    check("scan: the four release-flow workflows carry it", len(report.trees), 4)


# --------------------------------------------------------------------------
# SHA-stamping of this repo's own inner calls and checkouts
# (plans/2026-12-12-sha-stamp-inner-pins.md, section 6).
#
# Every case below builds a throwaway git repo (a copy of the script under test lives in it, so
# its ROOT is the fixture) and drives the script as a subprocess, the way `make release-stamp`
# and CI do. Fixture: composite action `a`, `leaf.yml` (calls actions/a, checks this repo out),
# `top.yml` (calls leaf.yml). Round 1 may only point at code already final; round 2 at round 1.

import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402

TMP_BASE = ROOT / ".scratch" / "stamp-tests"
SCRIPT_SRC = ROOT / "scripts" / "stamp_version.py"
VN = "v1.0.0"
OLD = "v0.9.0"
ZERO = "0" * 40
SRC_REF = "${{ env.WORKFLOW_SOURCE_SHA }}"
TAG_REF = "${{ env.WORKFLOW_VERSION }}"
CHECKOUT_PIN = "actions/checkout@" + "c" * 40 + "  # v4.0.0"
OWN = "Just-Git-Dev/reusable-workflows"
LEAF_PATH = ".github/workflows/leaf.yml"
TOP_PATH = ".github/workflows/top.yml"
WRAP_PATH = ".github/workflows/wrap.yml"


def leaf_text(ver=OLD, a_ref=OLD, src=ZERO, ckref=SRC_REF, extra=""):
    def cm(r):  # a stamped ref carries the version comment
        return f"{r}  # {ver}" if re.fullmatch(r"[0-9a-f]{40}", r) else r
    return f"""\
name: Leaf
on:
  workflow_call:

env:
  WORKFLOW_VERSION: {ver}
  WORKFLOW_SOURCE_SHA: {cm(src)}

jobs:
  go:
    runs-on: ubuntu-latest
    steps:
      - uses: {OWN}/actions/a@{cm(a_ref)}
      - uses: {CHECKOUT_PIN}
        with:
          repository: {OWN}
          ref: {ckref}
          path: .src
{extra}"""


def top_text(ver=OLD, ref=OLD, leaf="leaf.yml"):
    sha = re.fullmatch(r"[0-9a-f]{40}", ref)
    return f"""\
name: Top
on:
  workflow_call:

env:
  WORKFLOW_VERSION: {ver}

jobs:
  call:
    uses: {OWN}/.github/workflows/{leaf}@{ref}{f"  # {ver}" if sha else ""}
"""


def wrap_text(a_ref, ver=VN):
    return f"""\
name: Wrap
on:
  workflow_call:

env:
  WORKFLOW_VERSION: {ver}

jobs:
  go:
    runs-on: ubuntu-latest
    steps:
      - uses: {OWN}/actions/b@{a_ref}  # {ver}
"""


class Repo:
    """A throwaway git repo that carries its own copy of the script under test."""

    def __init__(self, base: Path):
        self.dir = Path(tempfile.mkdtemp(dir=base))
        self.git("init", "-q", "-b", "main")

    def env(self):
        e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        e["GIT_CONFIG_GLOBAL"] = os.devnull
        e["GIT_CONFIG_SYSTEM"] = os.devnull
        return e

    def git(self, *args, cwd=None, raw=False):
        cmd = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
               "-c", "tag.annotate=false", "-c", "commit.gpgsign=false",
               "-c", "core.hooksPath=" + os.devnull, *args]
        r = subprocess.run(cmd, cwd=cwd or self.dir, capture_output=True, text=True, env=self.env())
        if r.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
        return r.stdout if raw else r.stdout.strip()

    def write(self, rel, text):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def read(self, rel):
        return (self.dir / rel).read_text()

    def commit(self, msg="c"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.head()

    def head(self):
        return self.git("rev-parse", "HEAD")

    def tag(self, name, rev="HEAD"):
        self.git("tag", name, rev)

    def at(self, rev, rel):
        # Raw: file content at a commit must compare byte-for-byte with read(), trailing newline included.
        return self.git("show", f"{rev}:{rel}", raw=True)

    def dirty(self):
        return self.git("status", "--porcelain")

    def run(self, *args, cwd=None):
        r = subprocess.run([sys.executable, str(self.dir / "scripts" / "stamp_version.py"), *args],
                           cwd=cwd or self.dir, capture_output=True, text=True, env=self.env())
        return r.returncode, r.stdout + r.stderr


def pending_of(out):
    m = re.search(r"pending\D{0,3}(\d+)|(\d+)\s+pending", out, re.I)
    return int(m.group(1) or m.group(2)) if m else None


def new_repo():
    TMP_BASE.mkdir(parents=True, exist_ok=True)
    return Repo(TMP_BASE)


def base_repo():
    """C0: nothing stamped yet, everything at the previous version, tag-form refs."""
    r = new_repo()
    (r.dir / "scripts").mkdir()
    shutil.copy(SCRIPT_SRC, r.dir / "scripts" / "stamp_version.py")
    r.write("scripts/helper.py", "print('runtime helper')\n")
    r.write("actions/a/action.yml", "name: a\nruns:\n  using: composite\n  steps: []\n")
    r.write(LEAF_PATH, leaf_text())
    r.write(TOP_PATH, top_text())
    r.write("docs/guide.md", f"uses: {OWN}/.github/workflows/leaf.yml@{OLD}\n")
    r.write("DECISIONS.md", "# decisions\n")
    r.write("TODO.md", "# todo\n")
    r.write("plans/p.md", "plan\n")
    r.write("tests/t.py", "x = 1\n")
    r.commit("base")
    return r


def stamped_repo(r=None, c0=None, ckref=SRC_REF):
    """The state the rounds converge to, written by hand so the check cases do not depend on
    the stamp: leaf names C0 (code unchanged since), top names C1 (leaf final since)."""
    r = r or base_repo()
    c0 = c0 or r.head()
    r.write(LEAF_PATH, leaf_text(VN, c0, c0, ckref=ckref))
    r.write(TOP_PATH, top_text(VN, VN))
    r.write("docs/guide.md", f"uses: {OWN}/.github/workflows/leaf.yml@{VN}\n")
    c1 = r.commit("round 1")
    r.write(TOP_PATH, top_text(VN, c1))
    c2 = r.commit("round 2")
    return r, c0, c1, c2


def rounds(r, ver=VN, limit=5):
    """What `make release-stamp` does: stamp, commit, repeat until nothing changes."""
    outs = []
    for _ in range(limit):
        rc, out = r.run(ver)
        outs.append((rc, out))
        if rc != 0 or not r.dirty():
            break
        r.commit("stamp round")
    return outs


def cleanup(r):
    shutil.rmtree(r.dir, ignore_errors=True)


def test_inner_ref_parses_both_forms():
    # red today with AttributeError: stamp_version has no parse_inner_ref (missing function)
    sha = "a" * 40
    p = f"{OWN}/actions/check-release-gate"
    w = f"{OWN}/.github/workflows/env-up.yml"
    try:
        parse = S.parse_inner_ref
    except AttributeError:
        FAILURES.append("parse_inner_ref: missing function (AttributeError)")
        print("  FAIL parse_inner_ref: missing function (AttributeError)")
        return
    check("inner ref: tag form",
          parse(f"      - uses: {p}@v7.1.0"),
          {"target": "actions/check-release-gate", "kind": "tag", "ref": "v7.1.0", "comment": None})
    check("inner ref: SHA with version comment",
          parse(f"    uses: {w}@{sha}  # v7.1.0"),
          {"target": ".github/workflows/env-up.yml", "kind": "sha", "ref": sha, "comment": "v7.1.0"})
    check("inner ref: SHA without comment",
          parse(f"    uses: {w}@{sha}"),
          {"target": ".github/workflows/env-up.yml", "kind": "sha", "ref": sha, "comment": None})
    check("inner ref: third-party line is None", parse(f"      - uses: actions/checkout@{sha}  # v4.0.0"), None)
    check("inner ref: commented-out line is None", parse(f"      # uses: {p}@v7.1.0"), None)


def test_round1_stamps_action_refs_to_head():
    r = base_repo()
    try:
        c0 = r.head()
        top_ref_line = [l for l in r.read(TOP_PATH).splitlines() if "uses:" in l][0]
        rc, out = r.run(VN)
        leaf = r.read(LEAF_PATH)
        check("round 1: exits 0", rc, 0)
        check("round 1: leaf's action call names the starting commit with the version",
              re.search(rf"actions/a@{c0}\s+# {VN}\b", leaf) is not None, True)
        check("round 1: top.yml's call is untouched",
              [l for l in r.read(TOP_PATH).splitlines() if "uses:" in l][0], top_ref_line)
        check("round 1: reports one pending ref", pending_of(out), 1)
    finally:
        cleanup(r)


def test_round2_points_workflow_refs_at_round1_commit():
    r = base_repo()
    try:
        rc1, _ = r.run(VN)
        c1 = r.commit("round 1")
        leaf_c1 = r.at(c1, LEAF_PATH)
        rc2, out2 = r.run(VN)
        check("round 2: both rounds exit 0", (rc1, rc2), (0, 0))
        check("round 2: top names C1 with the version",
              re.search(rf"leaf\.yml@{c1}\s+# {VN}\b", r.read(TOP_PATH)) is not None, True)
        check("round 2: leaf is byte-identical to its C1 content", r.read(LEAF_PATH), leaf_c1)
        check("round 2: nothing pending", pending_of(out2), 0)
    finally:
        cleanup(r)


def test_third_run_changes_nothing():
    r = base_repo()
    try:
        rounds(r)
        head = r.head()
        rc, out = r.run(VN)
        check("third run: exits 0", rc, 0)
        check("third run: working tree untouched", r.dirty(), "")
        check("third run: no commit needed, head unchanged", r.head(), head)
        check("third run: nothing pending", pending_of(out), 0)
        check("third run: the converged repo passes --check", r.run("--check")[0], 0)
    finally:
        cleanup(r)


def test_check_fails_when_runtime_code_drifted():
    for rel, label in (("actions/a/action.yml", "action"), ("scripts/helper.py", "script")):
        r, *_ = stamped_repo()
        try:
            check(f"drift ({label}): stamped repo passes before the change", r.run("--check")[0], 0)
            r.write(rel, r.read(rel) + "# changed after stamping\n")
            r.commit("drift")
            rc, out = r.run("--check")
            check(f"drift ({label}): --check fails", rc != 0, True)
            check(f"drift ({label}): names the path", rel in out, True)
        finally:
            cleanup(r)


def test_check_ignores_drift_in_the_non_runtime_list():
    r, *_ = stamped_repo()
    try:
        for rel in ("DECISIONS.md", "TODO.md", "plans/p.md", "tests/t.py"):
            r.write(rel, r.read(rel) + "more\n")
        r.commit("non-runtime change")
        rc, out = r.run("--check")
        check("non-runtime drift: --check passes", rc, 0)
    finally:
        cleanup(r)


def test_check_compares_against_the_tag_when_it_exists():
    r, *_ = stamped_repo()
    try:
        r.tag(VN)
        r.write("actions/a/action.yml", r.read("actions/a/action.yml") + "# after the tag\n")
        r.commit("after the tag")
        check("tag: a change after the tag does not fail --check", r.run("--check")[0], 0)
    finally:
        cleanup(r)
    # An S whose content differs from the tagged tree fails, tag or not.
    r = base_repo()
    try:
        c0 = r.head()
        r.write("actions/a/action.yml", r.read("actions/a/action.yml") + "# newer\n")
        r.commit("action changed")
        stamped_repo(r, c0=c0)
        r.tag(VN)
        rc, out = r.run("--check")
        check("tag: an S with other action content fails", rc != 0, True)
        check("tag: names the path", "actions/a/action.yml" in out, True)
    finally:
        cleanup(r)


def test_check_fails_when_sha_is_not_an_ancestor():
    r = base_repo()
    try:
        c0 = r.head()
        # same tree as C0 but not in its history: only the ancestry rule (R2) can reject it
        side = r.git("commit-tree", f"{c0}^{{tree}}", "-m", "side")
        stamped_repo(r, c0=side)
        rc, out = r.run("--check")
        check("ancestry: --check fails", rc != 0, True)
        check("ancestry: names the SHA", side in out, True)
    finally:
        cleanup(r)


def test_check_fails_on_unknown_sha():
    r = base_repo()
    try:
        ghost = "d" * 40
        stamped_repo(r, c0=ghost)
        rc, out = r.run("--check")
        check("unknown sha: --check fails", rc != 0, True)
        check("unknown sha: names the SHA", ghost in out, True)
    finally:
        cleanup(r)


def test_shallow_clone_is_cannot_verify():
    r, *_ = stamped_repo()
    dst = None
    try:
        dst = Path(tempfile.mkdtemp(dir=TMP_BASE)) / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{r.dir}", str(dst)],
                       check=True, capture_output=True, env=r.env())
        check("shallow: the clone is shallow", (dst / ".git" / "shallow").exists(), True)
        rc, out = (lambda p: (p.returncode, p.stdout + p.stderr))(subprocess.run(
            [sys.executable, str(dst / "scripts" / "stamp_version.py"), "--check"],
            cwd=dst, capture_output=True, text=True, env=r.env()))
        check("shallow: --check fails, never passes", rc, 1)
        check("shallow: says how to fix it", "git fetch --unshallow --tags" in out, True)
    finally:
        cleanup(r)
        if dst is not None:
            shutil.rmtree(dst.parent, ignore_errors=True)


COUNT_RE = re.compile(r"^own-pins-examined: (\d+)$", re.M)


def test_check_prints_own_pins_examined_on_pass_only():
    # Contract with the fleet workflow-preflight (self_callee.verifier): the count line is the verifier's
    # proof it examined the pins, so it must appear on the pass path ONLY, immediately before exit 0.
    # A Makefile that ignores the exit code must not be able to get a bad pin deferred.
    r, *_ = stamped_repo()
    try:
        rc, out = r.run("--check")
        counts = COUNT_RE.findall(out)
        examined = re.findall(r"examined (\d+) inner refs", out)
        check("count line: --check passes", rc, 0)
        check("count line: exactly one own-pins-examined line", len(counts), 1)
        check("count line: N equals the 'examined N inner refs' number", counts, examined)
        check("count line: it is the last line (just before return 0)", out.rstrip().splitlines()[-1],
              f"own-pins-examined: {examined[0] if examined else '?'}")
    finally:
        cleanup(r)
    # a bad pin: exit 1 and NO count line
    r = base_repo()
    try:
        stamped_repo(r, c0="d" * 40)
        rc, out = r.run("--check")
        check("count line: a bad pin fails", rc, 1)
        check("count line: a bad pin prints no count line", "own-pins-examined" in out, False)
    finally:
        cleanup(r)
    # an --expect mismatch: exit 1 and NO count line
    r, *_ = stamped_repo()
    try:
        rc, out = r.run("--check", "--expect", "v9.9.9")
        check("count line: an --expect mismatch fails", rc, 1)
        check("count line: an --expect mismatch prints no count line", "own-pins-examined" in out, False)
    finally:
        cleanup(r)


def test_shallow_check_prints_no_count_line():
    r, *_ = stamped_repo()
    dst = None
    try:
        dst = Path(tempfile.mkdtemp(dir=TMP_BASE)) / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{r.dir}", str(dst)],
                       check=True, capture_output=True, env=r.env())
        p = subprocess.run([sys.executable, str(dst / "scripts" / "stamp_version.py"), "--check"],
                           cwd=dst, capture_output=True, text=True, env=r.env())
        check("count line: shallow fails", p.returncode, 1)
        check("count line: shallow prints no count line", "own-pins-examined" in p.stdout + p.stderr, False)
    finally:
        cleanup(r)
        if dst is not None:
            shutil.rmtree(dst.parent, ignore_errors=True)


def test_expect_fails_on_pending_or_tag_form():
    r, *_ = stamped_repo()
    try:
        check("expect: a fully stamped repo passes", r.run("--check", "--expect", VN)[0], 0)
    finally:
        cleanup(r)
    # a call still in tag form
    r, c0, c1, c2 = stamped_repo()
    try:
        r.write(TOP_PATH, top_text(VN, VN))
        r.commit("tag form again")
        rc, out = r.run("--check", "--expect", VN)
        check("expect: a tag-form own call fails", rc != 0, True)
        check("expect: names the file", "top.yml" in out, True)
    finally:
        cleanup(r)
    # a SHA-form call whose target changed afterwards: pending
    r, c0, c1, c2 = stamped_repo()
    try:
        r.write(LEAF_PATH, r.read(LEAF_PATH) + "      - run: echo changed\n")
        r.commit("leaf changed after top named it")
        rc, out = r.run("--check", "--expect", VN)
        check("expect: a call whose target changed (pending) fails", rc != 0, True)
        check("expect: names the file", "top.yml" in out, True)
    finally:
        cleanup(r)


def test_restamp_of_released_version_uses_the_tag_commit():
    r = base_repo()
    try:
        t = r.head()
        r.tag(VN)
        r.write("DECISIONS.md", "# decisions\nlater\n")
        later = r.commit("later, non-runtime")
        check("restamp: head moved past the tag", later != t, True)
        rc, out = r.run(VN)
        leaf = r.read(LEAF_PATH)
        check("restamp: exits 0", rc, 0)
        check("restamp: leaf names the tag's commit",
              re.search(rf"actions/a@{t}\s+# {VN}\b", leaf) is not None, True)
        check("restamp: not the later head", later in leaf, False)
    finally:
        cleanup(r)


def test_cycle_is_an_error():
    r = base_repo()
    try:
        back = f"  back:\n    uses: {OWN}/.github/workflows/top.yml@{OLD}\n"
        r.write(LEAF_PATH, leaf_text(extra=back))
        r.commit("leaf calls top, top calls leaf")
        rc, out = r.run(VN)
        check("cycle: the stamp fails", rc != 0, True)
        check("cycle: says so", "cycle" in out.lower(), True)
    finally:
        cleanup(r)


def _feature_commit(r):
    """A PR adds action b and a wrapper that calls it, on top of a stamped, untagged repo."""
    parent = r.head()
    r.write("actions/b/action.yml", "name: b\nruns:\n  using: composite\n  steps: []\n")
    r.write(WRAP_PATH, wrap_text(parent))  # it can only name a commit that exists: the parent
    return parent, r.commit("feature: action b and its wrapper")


def test_new_inner_call_is_pinned_to_the_feature_commit():
    r, *_ = stamped_repo()
    try:
        _, feature = _feature_commit(r)
        outs = rounds(r)
        check("new call: every round exits 0", [rc for rc, _ in outs], [0] * len(outs))
        check("new call: the wrapper names the feature commit",
              re.search(rf"actions/b@{feature}\s+# {VN}\b", r.read(WRAP_PATH)) is not None, True)
        rc, out = r.run("--check")
        check("new call: --check passes after the rounds", rc, 0)
    finally:
        cleanup(r)


def test_new_inner_call_without_a_stamp_fails_with_the_reason():
    r, *_ = stamped_repo()
    try:
        _feature_commit(r)
        rc, out = r.run("--check")
        check("unstamped new call: --check fails", rc != 0, True)
        check("unstamped new call: names make release-stamp", "make release-stamp" in out, True)
    finally:
        cleanup(r)


def test_window_message_names_the_changed_path():
    r, *_ = stamped_repo()
    try:
        r.write("actions/a/action.yml", r.read("actions/a/action.yml") + "# pr change\n")
        r.commit("a PR changes released code")
        rc, out = r.run("--check")
        check("window: --check fails", rc != 0, True)
        check("window: says the version is stamped but not tagged", "not tagged" in out, True)
        check("window: names the changed path", "actions/a/action.yml" in out, True)
    finally:
        cleanup(r)


def test_source_sha_is_stamped_in_round1():
    r = base_repo()
    try:
        c0 = r.head()
        r.run(VN)
        check("source sha: leaf's WORKFLOW_SOURCE_SHA names the starting commit",
              re.search(rf"WORKFLOW_SOURCE_SHA:\s*{c0}\s+# {VN}\b", r.read(LEAF_PATH)) is not None, True)
    finally:
        cleanup(r)


def test_tag_checkout_of_own_repo_fails_check():
    r, *_ = stamped_repo(ckref=TAG_REF)
    try:
        rc, out = r.run("--check")
        check("tag checkout: --check fails", rc != 0, True)
        check("tag checkout: names the workflow", "leaf.yml" in out, True)
        check("tag checkout: says WORKFLOW_SOURCE_SHA", "WORKFLOW_SOURCE_SHA" in out, True)
    finally:
        cleanup(r)


def test_doc_pins_stay_tag_form():
    r = base_repo()
    try:
        rounds(r)
        doc = r.read("docs/guide.md")
        check("doc pins: still the tag form at the new version",
              f"leaf.yml@{VN}\n" in doc, True)
        check("doc pins: no SHA written into a doc", re.search(r"@[0-9a-f]{40}", doc), None)
    finally:
        cleanup(r)


def test_repo_check_examines_inner_refs_and_checkouts():
    # 19 inner refs and 30 checkouts in the real tree: 11, plus the two roll-k8s-workload calls
    # (validate, roll) in each of the four workflows that change a Kubernetes workload
    p = subprocess.run([sys.executable, str(SCRIPT_SRC), "--check"], cwd=ROOT,
                       capture_output=True, text=True)
    out = p.stdout + p.stderr
    # (the exit code is not asserted here: the CI `version-sweep` target runs the same
    # `--check` on the real tree and asserts rc 0; this test pins only the examined counts)
    check("real repo: examined 19 inner refs, 30 checkouts",
          re.search(r"examined 19 inner refs, 30 checkouts", out) is not None, True)


# --------------------------------------------------------------------------
# wave 4b: the tag anchor (rule 4a), R3(a)'s existence clause (5.1a)

NEW_ACTION = "name: {n}\nruns:\n  using: composite\n  steps: []\n"
NEXT_VN = "v1.0.1"  # a patch bump of VN, so that a prefix match would be caught


def _tagged_repo():
    """A stamped repo with VN tagged at its last commit, T."""
    r, c0, c1, t = stamped_repo()
    r.tag(VN)
    return r, c0, c1, t


def _drift_leaf(r):
    r.write(LEAF_PATH, r.read(LEAF_PATH) + "# edited after the tag\n")
    return r.commit("leaf edited after the tag")


def _wrote_or_pinned(out):
    return re.search(r"^\s*(pinned|wrote)\b", out, re.M) is not None


def test_tag_anchor_writes_the_tag_commit_when_the_callee_drifted():
    r, c0, c1, t = _tagged_repo()
    try:
        _drift_leaf(r)
        r.write(TOP_PATH, top_text(VN, VN))  # the ref is put back in tag form
        r.commit("top back in tag form")
        rc, out = r.run(VN)
        check("tag anchor drift: exits 0", rc, 0)
        check("tag anchor drift: top names the tag's commit",
              re.search(rf"leaf\.yml@{t}\s+# {VN}\b", r.read(TOP_PATH)) is not None, True)
        check("tag anchor drift: pending 0", pending_of(out), 0)
        rc, out = r.run("--check")
        check("tag anchor drift: --check passes", rc, 0)
    finally:
        cleanup(r)


def test_tag_anchor_keeps_a_valid_ref_when_the_callee_drifted():
    r, c0, c1, t = _tagged_repo()
    try:
        r.write(TOP_PATH, top_text(VN, t))
        r.commit("top names T")
        _drift_leaf(r)
        rc, out = r.run(VN)
        check("tag anchor keep: exits 0", rc, 0)
        check("tag anchor keep: pending 0", pending_of(out), 0)
        check("tag anchor keep: writes no file", r.dirty(), "")
    finally:
        cleanup(r)


def test_tag_anchor_new_target_fails_and_names_the_next_release():
    r, c0, c1, t = _tagged_repo()
    try:
        for n in ("b", "c"):
            r.write(f"actions/{n}/action.yml", NEW_ACTION.format(n=n))
        calls = "".join(f"      - uses: {OWN}/actions/{n}@{VN}\n" for n in ("b", "c"))
        r.write(WRAP_PATH, wrap_text(VN).split("      - uses:")[0] + calls)  # tag form, written here
        r.write(TOP_PATH, top_text(VN, VN))  # a ref the run could have written: a partial write would show
        r.commit("new calls to actions added after the tag")
        rc, out = r.run(VN)
        check("new target: exits 1", rc, 1)
        check("new target: names the next release", "make release-stamp VERSION=" in out, True)
        check("new target: names actions/b", "actions/b" in out, True)
        check("new target: names actions/c", "actions/c" in out, True)
        check("new target: no pinned or wrote line", _wrote_or_pinned(out), False)
        check("new target: no file written", r.dirty(), "")
    finally:
        cleanup(r)


def test_tag_anchor_write_does_not_survive_the_next_release():
    r, c0, c1, t = _tagged_repo()
    try:
        _drift_leaf(r)
        r.write(TOP_PATH, top_text(VN, VN))
        r.commit("top back in tag form")
        r.run(VN)  # case 20's write
        check("next release: the tag-anchor write happened",
              re.search(rf"leaf\.yml@{t}\s+# {VN}\b", r.read(TOP_PATH)) is not None, True)
        r.commit("stamp VN against its tag")
        outs = rounds(r, ver=NEXT_VN)
        check("next release: every round exits 0", [rc for rc, _ in outs], [0] * len(outs))
        check("next release: pending 0 at the end", pending_of(outs[-1][1]), 0)
        stale = []
        for p in sorted((r.dir / ".github" / "workflows").glob("*.yml")):
            for line in p.read_text().splitlines():
                if ("uses:" in line or "WORKFLOW_SOURCE_SHA" in line) and (
                        t in line or re.search(rf"#\s*{re.escape(VN)}\b", line)):
                    stale.append(f"{p.name}: {line.strip()}")
        check("next release: no line names T or the old version", stale, [])
        check("next release: round 1 keeps nothing", re.search(r"kept 0\b", outs[0][1]) is not None, True)
        rc, out = r.run("--check", "--expect", NEXT_VN)
        check("next release: --check --expect passes", rc, 0)
    finally:
        cleanup(r)


def test_sha_ref_to_a_target_absent_at_its_sha_is_not_a_pin():
    # (i) tag anchor: the target is absent at T too
    r, c0, c1, t = _tagged_repo()
    try:
        r.write("actions/b/action.yml", NEW_ACTION.format(n="b"))
        r.write(WRAP_PATH, wrap_text(t))
        r.commit("a pin of a target added after the tag")
        rc, out = r.run("--check")
        check("absent target (i): --check exits 1", rc, 1)
        check("absent target (i): names actions/b", "actions/b" in out, True)
        check("absent target (i): says it does not exist", "does not exist" in out, True)
        check("absent target (i): says it ships with the next release",
              "ships with the next release" in out, True)
        # vacuous (the header line carries it); the line above is the discriminating one
        check("absent target (i): names the release command", "make release-stamp VERSION=" in out, True)
        check("absent target (i): not the 'must match that tree' hint", "must match that tree" in out, False)
        rc, out = r.run("--check", "--expect", VN)
        check("absent target (i): --check --expect exits 1", rc, 1)
        rc, out = r.run(VN)
        check("absent target (i): the stamp exits 1", rc, 1)
        check("absent target (i): the stamp names actions/b", "actions/b" in out, True)
        check("absent target (i): the stamp names the release command", "make release-stamp VERSION=" in out, True)
        check("absent target (i): the stamp prints no pinned or wrote line", _wrote_or_pinned(out), False)
        check("absent target (i): tree stays clean", r.dirty(), "")
        check("absent target (i): the wrapper is untouched", r.read(WRAP_PATH), wrap_text(t))
    finally:
        cleanup(r)
    # (ii) HEAD anchor, no tag: a target that exists in no commit
    r, c0, c1, c2 = stamped_repo()
    try:
        r.write(WRAP_PATH, wrap_text(c1).replace("actions/b@", "actions/zz@"))
        r.commit("a pin of a target that exists nowhere")
        rc, out = r.run("--check")
        check("absent target (ii): --check exits 1", rc, 1)
        check("absent target (ii): names actions/zz", "actions/zz" in out, True)
        check("absent target (ii): says it does not exist", "does not exist" in out, True)
    finally:
        cleanup(r)
    # (iv) tag anchor, the target is at T but absent at the pinned S: re-stampable, not "next release"
    r, c0, c1, c2 = stamped_repo()
    try:
        r.write("actions/b/action.yml", NEW_ACTION.format(n="b"))
        r.write(WRAP_PATH, wrap_text(c2))
        r.commit("action b and a pin of it at the parent")
        r.tag(VN)
        rc, out = r.run("--check")
        check("absent target (iv): --check exits 1", rc, 1)
        check("absent target (iv): says actions/b does not exist", "actions/b does not exist" in out, True)
        check("absent target (iv): not 'ships with the next release'",
              "ships with the next release" in out, False)
    finally:
        cleanup(r)


def test_existence_clause_keeps_the_r2_labels():
    # (iii) guard: an unknown SHA keeps its R2 label; the clause must not run ahead of the R2 checks
    r = base_repo()
    try:
        stamped_repo(r, c0="d" * 40)
        rc, out = r.run("--check")
        check("placement (iii): --check exits non-zero", rc != 0, True)
        check("placement (iii): R2 label", "not a commit in this repository's history (R2)" in out, True)
        check("placement (iii): no 'does not exist'", "does not exist" in out, False)
    finally:
        cleanup(r)
    # (v) guard: a commit that resolves but is not an ancestor keeps its R2 label too
    r = base_repo()
    try:
        side = r.git("commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", "side")
        stamped_repo(r, c0=side)
        rc, out = r.run("--check")
        check("placement (v): --check exits non-zero", rc != 0, True)
        check("placement (v): not an ancestor", "is not an ancestor of" in out, True)
        check("placement (v): no 'does not exist'", "does not exist" in out, False)
    finally:
        cleanup(r)


# The files a workflow runs from a checkout of this repo must not read the files the stamp
# rewrites: the checkout is at S0, which differs from the release only in those files.

# (file, pattern) -> reason. A hit on an entry is allowed; an entry that no longer hits is a failure.
_CALLER = "names the CALLER's workflow files (read through the API / the caller's checkout), not this repo's"
_FIXTURE = "test or fake-API fixture text: a string handed to code under test, never opened as a file"
_RF = "actions/release-flow/releaseflow/"
CHECKOUT_READ_ALLOWED = {
    (_RF + "guard.py", ".github/workflows"): _CALLER,
    (_RF + "ci.py", ".github/workflows"): _CALLER,
    (_RF + "deploystart.py", ".github/workflows"): _CALLER,
    (_RF + "deploystart.py", "deploy-cloud-run.yml"): "operator-facing message text naming a workflow; never opened",
    (_RF + "deploystart.py", "release-live-check.yml"): "operator-facing message text naming a workflow; never opened",
    (_RF + "report.py", "docs/"): "operator-facing message text naming a doc; never opened",
    (_RF + "fake_github.py", ".github/workflows"): _FIXTURE,
    (_RF + "fake_github.py", "docs/"): _FIXTURE,
    (_RF + "test_breaking_cli.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_ci.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_ci.py", "README.md"): _FIXTURE,
    (_RF + "test_ci.py", "docs/"): _FIXTURE,
    (_RF + "test_ci_verdict.py", "docs/"): _FIXTURE,
    (_RF + "test_cli.py", "docs/"): "expected report text naming a doc; never opened",
    (_RF + "test_config_options.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_config_options.py", "docs/"): _FIXTURE,
    (_RF + "test_deploy_start.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_deploy_start.py", "deploy-cloud-run.yml"): _FIXTURE,
    (_RF + "test_flow_commands.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_guard.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_manifest.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_manifest.py", "README.md"): _FIXTURE,
    (_RF + "test_publish.py", ".github/workflows"): _FIXTURE,
    (_RF + "test_spec_compat_rules.py", "docs/"): _FIXTURE,
    ("scripts/repos_sa_plan.py", "docs/"): "operator-facing message text naming a doc; never opened",
    ("scripts/repos_wif_plan.py", "docs/"): "operator-facing message text naming a doc; never opened",
}


def _rewrite_patterns():
    names = [str(p.relative_to(ROOT)) for p in S.doc_files(ROOT) + S.reusables()]
    pats = {".github/workflows", "docs/"}
    pats |= {Path(n).name for n in names if not n.startswith("docs/")}
    return sorted(pats)


def _checkout_steps(text):
    """[(line_no, path)] for each checkout of this repo in a workflow text."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        if f"repository: {OWN}" not in line:
            continue
        j = i
        while j > 0 and not re.match(r"\s*- (name|uses):", lines[j]):
            j -= 1
        indent = len(lines[j]) - len(lines[j].lstrip())
        k = i + 1
        while k < len(lines) and not (lines[k].strip() and len(lines[k]) - len(lines[k].lstrip()) <= indent):
            k += 1
        m = re.search(r"^\s*path:\s*(\S+)", "\n".join(lines[j:k]), re.M)
        out.append((i + 1, m.group(1) if m else None))
    return out


def _sibling_imports(path, seen):
    """path plus the same-directory modules it imports, transitively."""
    if path in seen or not path.is_file():
        return
    seen.add(path)
    if path.suffix == ".py":
        for m in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z_][\w]*)", path.read_text(errors="replace"), re.M):
            _sibling_imports(path.parent / f"{m.group(1)}.py", seen)


def _files_run_from(workflow_text, co_path, root):
    """Files under <co_path>/ that the workflow text names, expanded as the runner would use them."""
    found = set()
    for m in re.finditer(re.escape(co_path) + r"/([\w./-]*[\w-])", workflow_text):
        target = root / m.group(1)
        if target.is_file():
            _sibling_imports(target, found)
        elif target.is_dir():
            flat = not [d for d in target.iterdir() if d.is_dir() and d.name != "__pycache__"]
            for f in sorted(target.rglob("*")):
                if not f.is_file() or "__pycache__" in f.parts:
                    continue
                # a flat directory on sys.path (scripts/) runs only the modules the step names
                if flat and not re.search(rf"(?:from|import)\s+[\w, ]*\b{re.escape(f.stem)}\b", workflow_text):
                    continue
                _sibling_imports(f, found)
    return found


# RULING (owner's dispatcher, 2026-12-12): "refers to" means a QUOTED path or file name on a
# non-comment line (the shape of a read: open(), a path join, a glob). Prose mentions in
# docstrings, comments and messages are not reads and would otherwise give dozens of false hits.
def guard_problems(files, patterns, root, allowed):
    """['file: refers to X'] for each collected file naming a stamp-rewritten file or directory."""
    problems = []
    hit_allowed = set()
    for f in sorted(files):
        rel = str(f.relative_to(root))
        for line in f.read_text(errors="replace").splitlines():
            if line.lstrip().startswith(("#", "//")):
                continue  # a comment that names a doc reads nothing
            for pat in patterns:
                # a QUOTED path or file name: the shape of a read (open(), a path join, a glob);
                # a prose mention in a docstring or message is not one
                if re.search(r"""["'][^"']*""" + re.escape(pat) + r"""[^"']*["']""", line):
                    if (rel, pat) in allowed:
                        hit_allowed.add((rel, pat))
                    else:
                        problems.append(f"{rel}: refers to {pat!r}: {line.strip()[:80]}")
    for key in sorted(set(allowed) - hit_allowed):
        if (root / key[0]).exists():
            problems.append(f"{key[0]}: allowlist entry for {key[1]!r} no longer hits; remove it")
    return problems


def test_checkout_scripts_do_not_read_stamped_files():
    # the guard can fail: a fixture script that reads a rewritten file is caught
    fx = Path(tempfile.mkdtemp(dir=(TMP_BASE.mkdir(parents=True, exist_ok=True) or TMP_BASE)))
    try:
        (fx / "bad.py").write_text("open('README.md').read()\n")
        found = guard_problems({fx / "bad.py"}, _rewrite_patterns(), fx, {})
        check("checkout guard: a script reading README.md is caught", len(found), 1)
        (fx / "ok.py").write_text("print('x')\n")
        check("checkout guard: a clean script passes",
              guard_problems({fx / "ok.py"}, _rewrite_patterns(), fx, {}), [])
    finally:
        shutil.rmtree(fx, ignore_errors=True)
    total, files, empty, problems = 0, set(), [], []
    patterns = _rewrite_patterns()
    for wf in sorted(WORKFLOWS_DIR.glob("*.yml")):
        text = wf.read_text()
        for line_no, path in _checkout_steps(text):
            total += 1
            got = _files_run_from(text, path, ROOT) if path else set()
            if not got:
                empty.append(f"{wf.name}:{line_no} (path {path})")
            files |= got
    problems = guard_problems(files, patterns, ROOT, CHECKOUT_READ_ALLOWED)
    print(f"  examined {total} checkouts, {len(files)} files")
    check("checkout guard: examined 30 checkouts", total, 30)
    check("checkout guard: every checkout resolves to at least one file", empty, [])
    check("checkout guard: no collected file reads a stamp-rewritten file", problems, [])


WORKFLOWS_DIR = ROOT / ".github" / "workflows"


def main():
    for fn in [
        test_inner_ref_parses_both_forms,
        test_round1_stamps_action_refs_to_head,
        test_round2_points_workflow_refs_at_round1_commit,
        test_third_run_changes_nothing,
        test_check_fails_when_runtime_code_drifted,
        test_check_ignores_drift_in_the_non_runtime_list,
        test_check_compares_against_the_tag_when_it_exists,
        test_check_fails_when_sha_is_not_an_ancestor,
        test_check_fails_on_unknown_sha,
        test_shallow_clone_is_cannot_verify,
        test_check_prints_own_pins_examined_on_pass_only,
        test_shallow_check_prints_no_count_line,
        test_expect_fails_on_pending_or_tag_form,
        test_restamp_of_released_version_uses_the_tag_commit,
        test_cycle_is_an_error,
        test_new_inner_call_is_pinned_to_the_feature_commit,
        test_new_inner_call_without_a_stamp_fails_with_the_reason,
        test_window_message_names_the_changed_path,
        test_source_sha_is_stamped_in_round1,
        test_tag_checkout_of_own_repo_fails_check,
        test_doc_pins_stay_tag_form,
        test_repo_check_examines_inner_refs_and_checkouts,
        test_checkout_scripts_do_not_read_stamped_files,
        test_tag_anchor_writes_the_tag_commit_when_the_callee_drifted,
        test_tag_anchor_keeps_a_valid_ref_when_the_callee_drifted,
        test_tag_anchor_new_target_fails_and_names_the_next_release,
        test_tag_anchor_write_does_not_survive_the_next_release,
        test_sha_ref_to_a_target_absent_at_its_sha_is_not_a_pin,
        test_existence_clause_keeps_the_r2_labels,
    ]:
        print(f"{fn.__name__}:")
        try:
            fn()
        except Exception as e:  # a crashing case is a red case, not a dead suite
            FAILURES.append(f"{fn.__name__} crashed: {type(e).__name__}: {e}")
            print(f"  FAIL {fn.__name__} crashed: {type(e).__name__}: {e}")
    for fn in [
        test_stamp_inserts_env_block,
        test_stamp_is_idempotent,
        test_restamp_replaces_value_only,
        test_stamp_uses_existing_env_block,
        test_bump_pins_rewrites_only_our_pins,
        test_bump_pins_idempotent,
        test_action_pins_are_swept_and_reconciled,
        test_workflow_action_pins_are_swept_and_checked,
        test_find_pins_ignores_v1_alias,
        test_version_must_be_a_release_tag,
        test_repo_is_internally_consistent,
        test_scan_flags_a_stale_pin,
        test_scan_flags_a_missing_stamp,
        test_tree_stamp_sets_only_the_value,
        test_tree_must_be_40_hex,
        test_tree_problems,
        test_scan_collects_trees,
        test_coverage_flags_an_unswept_file_with_a_pin,
        test_coverage_catches_shapes_pin_re_misses,
        test_coverage_exemptions,
        test_repo_coverage_is_complete,
    ]:
        print(f"{fn.__name__}:")
        fn()

    if FAILURES:
        print(f"\n{len(FAILURES)} failure(s):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("\nall stamp tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
