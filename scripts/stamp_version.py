#!/usr/bin/env python3
"""Sweep the repo to a release version: doc example pins AND in-workflow stamps.

Two chores used to be manual, and both are the kind that get skipped:

1. **Doc example pins.** Every release since v1.20.0 needed a hand-rolled
   `perl -pi` over `docs/` + `README.md`. Skipping it is how 39 example pins
   ended up spread across twelve different tags.
2. **The version stamp.** A called workflow cannot discover which version of
   *itself* is running — a probe on 2026-08-11 confirmed `GITHUB_WORKFLOW_REF`
   and `GITHUB_WORKFLOW_SHA` describe the *caller*, and the `github` context has
   no `job_workflow_sha` key at all. So the version has to be baked in at
   release time; `WORKFLOW_VERSION` in each reusable's top-level `env:` is that
   bake. It is what lets a workflow tell its caller it is out of date.

Both are now one sweep, verified two ways so neither can be forgotten:

    python3 scripts/stamp_version.py v1.24.0   # sweep pins + stamps to a tag
    python3 scripts/stamp_version.py --check   # CI: everything agrees (any version)
    python3 scripts/stamp_version.py --check --expect v1.24.0   # tag push: agrees WITH the tag

`--check` runs on every PR and only asserts *internal* agreement, so an unrelated
PR never fails just because a release happened. `--expect` runs on tag push, where
a disagreement means the sweep was skipped before cutting the tag — the exact
failure this script exists to prevent, caught at the only moment it matters.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

# `v1` (no minor/patch) is a frozen legacy alias — a doc that mentions it means it,
# so the sweep must not drag it forward. Only full vX.Y.Z pins are swept.
# Composite actions (`actions/<name>@`) are pinned the same way and swept with the
# workflows. They carry no WORKFLOW_VERSION stamp: the stamp exists so a called
# workflow can tell its caller it is stale, and no action here reports that. Their
# pins — in docs AND in the wrapper workflows that call them remotely — are the only
# version they have, so all of them are swept and part of `--check` (`pin_files`).
PIN_RE = re.compile(
    r"(Just-Git-Dev/reusable-workflows/"
    r"(?:\.github/workflows/[A-Za-z0-9._-]+\.yml|actions/[A-Za-z0-9._-]+)@)"
    r"(v\d+\.\d+\.\d+)\b"
)
VERSION_RE = re.compile(r"^v\d+\.\d+\.\d+$")
STAMP_RE = re.compile(r"^(?P<indent>[ \t]+)WORKFLOW_VERSION:[ \t]*(?P<version>\S+)[ \t]*$", re.M)

# The release-flow workflows also pin the CONTENT of the CLI they check out:
# `RELEASE_FLOW_TREE` is the git tree hash of actions/release-flow at the release
# commit (docs/release-flow.md, "How the workflows load the CLI"). The sweep sets it,
# `--check` fails when it differs from `git rev-parse HEAD:actions/release-flow`.
TREE_PATH = "actions/release-flow"
TREE_RE = re.compile(r"^(?P<indent>[ \t]+)RELEASE_FLOW_TREE:[ \t]*\"?(?P<tree>[^\s#\"]+)\"?", re.M)
TREE_VALUE_RE = re.compile(r"^[0-9a-f]{40}$")

STAMP_COMMENT = (
    "  # Stamped by scripts/stamp_version.py at release time; CI asserts it matches\n"
    "  # the tag. A called workflow cannot discover its own ref at runtime.\n"
)


def parse_version(raw: str) -> str:
    """Accept only a full release tag — the thing consumers are told to pin."""
    if not VERSION_RE.match(raw):
        raise SystemExit(
            f"::error::'{raw}' is not a release tag. Expected vMAJOR.MINOR.PATCH (e.g. v1.24.0)."
        )
    return raw


# ---------------------------------------------------------------------------
# text-level rewrites (pure, so the tests can drive them without touching disk)


def find_pins(text: str) -> list[str]:
    return [m.group(2) for m in PIN_RE.finditer(text)]


def bump_pins(text: str, version: str) -> tuple[str, int]:
    """Rewrite every full-version pin of OUR reusables to `version`."""
    changed = 0

    def sub(m: re.Match) -> str:
        nonlocal changed
        if m.group(2) != version:
            changed += 1
        return m.group(1) + version

    return PIN_RE.sub(sub, text), changed


def find_stamp(text: str) -> str | None:
    m = STAMP_RE.search(text)
    return m.group("version") if m else None


def stamp_workflow(text: str, version: str) -> tuple[str, bool]:
    """Set `WORKFLOW_VERSION` in the workflow's top-level `env:`, adding it if absent."""
    current = find_stamp(text)
    if current == version:
        return text, False
    if current is not None:
        return STAMP_RE.sub(lambda m: f"{m.group('indent')}WORKFLOW_VERSION: {version}", text, count=1), True

    # No stamp yet. Prefer an existing top-level `env:`; otherwise open one
    # immediately before `jobs:`, which every workflow here has exactly once.
    env_line = re.search(r"^env:[ \t]*$", text, re.M)
    if env_line:
        at = env_line.end() + 1
        return text[:at] + f"  WORKFLOW_VERSION: {version}\n" + text[at:], True

    jobs_line = re.search(r"^jobs:[ \t]*$", text, re.M)
    if not jobs_line:
        raise SystemExit("::error::workflow has neither a top-level `env:` nor a `jobs:` block")
    at = jobs_line.start()
    block = f"env:\n{STAMP_COMMENT}  WORKFLOW_VERSION: {version}\n\n"
    return text[:at] + block + text[at:], True


def find_tree(text: str) -> str | None:
    m = TREE_RE.search(text)
    return m.group("tree") if m else None


def stamp_tree(text: str, tree: str) -> tuple[str, bool]:
    """Set `RELEASE_FLOW_TREE`, only in a workflow that already carries it."""
    if not TREE_VALUE_RE.match(tree):
        raise SystemExit(f"::error::'{tree}' is not a 40-hex git tree hash.")
    current = find_tree(text)
    if current is None or current == tree:
        return text, False
    # Always quoted: an unquoted all-digit hash would load as a YAML number, not a string.
    return TREE_RE.sub(lambda m: f'{m.group("indent")}RELEASE_FLOW_TREE: "{tree}"', text, count=1), True


def tree_problems(trees: dict[str, str], want: str | None) -> list[str]:
    """Every workflow carrying RELEASE_FLOW_TREE must equal `want` (the committed tree)."""
    if not trees:
        return []
    if want is None:
        return [f"cannot read `git rev-parse HEAD:{TREE_PATH}` (not committed?), "
                f"so RELEASE_FLOW_TREE in {len(trees)} workflow(s) cannot be checked"]
    return [f"{name}: RELEASE_FLOW_TREE {got}, but HEAD:{TREE_PATH} is {want}"
            for name, got in sorted(trees.items()) if got != want]


def current_tree(root: Path) -> str | None:
    """The committed tree hash of actions/release-flow, or None when it is not committed."""
    # Scrub GIT_* so a run inside a git hook still reads THIS repo.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    r = subprocess.run(["git", "-C", str(root), "rev-parse", f"HEAD:{TREE_PATH}"],
                       capture_output=True, text=True, env=env)
    out = r.stdout.strip()
    return out if r.returncode == 0 and TREE_VALUE_RE.match(out) else None


# ---------------------------------------------------------------------------
# repo-wide scan


def reusables() -> list[Path]:
    """Workflows this repo publishes — `ci.yml` is our own CI, not a product."""
    return [p for p in sorted(WORKFLOWS.glob("*.yml")) if "workflow_call:" in p.read_text()]


def doc_files(root: Path) -> list[Path]:
    docs = sorted((root / "docs").glob("*.md"))
    for extra in ("README.md", "AGENTS.md"):
        p = root / extra
        if p.exists():
            docs.append(p)
    return docs


def pin_files(root: Path) -> list[Path]:
    """Everything whose `reusable-workflows/...@vX.Y.Z` pins move with a release: the docs, AND
    the published workflows — a wrapper calls its composite action remotely at a tag, and a
    workflow left at the previous tag would call an action that may not exist there."""
    workflows = sorted((root / ".github" / "workflows").glob("*.yml"))
    return doc_files(root) + [p for p in workflows if "workflow_call:" in p.read_text()]


# COVERAGE. `PIN_RE` and `pin_files()` decide what the sweep and `--check` look at, so a file
# outside that set (or a pin shape PIN_RE does not match) is invisible to both: an uncovered
# file is indistinguishable from a passing one. The 2026-10-21 RCA (action pins inside
# workflows) was this exact gap. So `--check` also asks, with a deliberately LOOSE regex of its
# own, which tracked files carry a `uses: <owner>/reusable-workflows/...@<ref>` pin at all, and
# fails on any that is not in the swept set.
LOOSE_PIN_RE = re.compile(
    r"\buses:[ \t]*['\"]?[A-Za-z0-9._-]+/reusable-workflows/"
    r"(?:\.github/workflows/[A-Za-z0-9._-]+\.yml|actions/[A-Za-z0-9._-]+)@[^\s`'\"]"
)

# Tracked files that mention a pin but must NOT be swept, each with the reason. Adding a file
# here is a decision; a file that stops needing its entry is reported, so the list stays true.
COVERAGE_EXEMPT = {
    "plans/2026-10-08-check-release-gate.md": "historical plan; its pin is a placeholder for what was planned",
    "plans/2026-10-12-refresh-api-spec.md": "historical plan; its pin records what was planned",
    "scripts/pin_gate_behaviour.sh": "behaviour fixture for the pinned-actions gate; pins are test data",
    "tests/run_gen_catalog_tests.py": "fixtures: synthetic callee pins the key_recipients trace must follow",
    "tests/run_pinned_actions_tests.py": "fixtures: deliberately good and bad pin shapes",
    "tests/run_stamp_tests.py": "fixtures: deliberately stale pins the sweep must handle",
}


def coverage_problems(texts: dict[str, str], swept: set[str], exempt: dict[str, str]) -> list[str]:
    """Every file in `texts` carrying a loose pin must be swept or exempt; exemptions must be live."""
    problems = []
    for name, text in sorted(texts.items()):
        if LOOSE_PIN_RE.search(text):
            if name not in swept and name not in exempt:
                problems.append(f"{name}: carries a reusable-workflows pin but is outside the swept "
                                f"set (pin_files()); sweep it or add it to COVERAGE_EXEMPT with a reason")
        elif name in exempt:
            problems.append(f"{name}: in COVERAGE_EXEMPT but carries no pin any more; remove the entry")
    return problems


def tracked_texts(root: Path) -> dict[str, str]:
    """Text of every git-tracked file (binary files skipped). Raises when git cannot list them."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    r = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"::error::cannot list tracked files (git ls-files rc={r.returncode}); "
                         f"the pin-coverage check cannot run")
    out = {}
    for name in filter(None, r.stdout.split("\0")):
        p = root / name
        if not p.is_file():
            continue
        try:
            out[name] = p.read_text()
        except UnicodeDecodeError:
            continue
    return out


def scan_coverage(root: Path) -> tuple[list[str], int]:
    """(problems, number of tracked text files examined)."""
    texts = tracked_texts(root)
    swept = {_rel(p, root) for p in pin_files(root)}
    return coverage_problems(texts, swept, COVERAGE_EXEMPT), len(texts)


@dataclass
class Report:
    stamps: dict[str, str | None] = field(default_factory=dict)
    trees: dict[str, str] = field(default_factory=dict)
    pins: dict[str, list[str]] = field(default_factory=dict)
    version: str | None = None
    versions: set[str] = field(default_factory=set)
    unstamped: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def _rel(path: Path, root: Path) -> str:
    return str(path.relative_to(root))


def consensus(stamps: dict[str, str | None], pins: dict[str, list[str]]) -> str | None:
    """The version the repo is *supposed* to be at: the most common stamp, then pin."""
    counts = Counter(v for v in stamps.values() if v) or Counter(
        v for vs in pins.values() for v in vs
    )
    return counts.most_common(1)[0][0] if counts else None


def reconcile(stamps: dict[str, str | None], pins: dict[str, list[str]]) -> list[str]:
    """Every stamp and every doc pin must name the same version. Report those that don't."""
    want = consensus(stamps, pins)
    problems = []
    if want is None:
        return ["nothing to check — no stamps and no pins found (the scan is broken)"]
    for name, got in sorted(stamps.items()):
        if got is None:
            problems.append(f"{name}: no WORKFLOW_VERSION stamp")
        elif got != want:
            problems.append(f"{name}: stamped {got}, expected {want}")
    for name, got in sorted(pins.items()):
        for stale in sorted({v for v in got if v != want}):
            problems.append(f"{name}: example pinned to {stale}, expected {want}")
    return problems


def scan(root: Path) -> Report:
    report = Report()
    for path in reusables():
        text = path.read_text()
        report.stamps[_rel(path, root)] = find_stamp(text)
        tree = find_tree(text)
        if tree is not None:
            report.trees[_rel(path, root)] = tree
    for path in pin_files(root):
        found = find_pins(path.read_text())
        if found:
            report.pins[_rel(path, root)] = found

    report.version = consensus(report.stamps, report.pins)
    report.versions = {v for v in report.stamps.values() if v} | {
        v for vs in report.pins.values() for v in vs
    }
    report.unstamped = [n for n, v in sorted(report.stamps.items()) if v is None]
    report.problems = reconcile(report.stamps, report.pins)
    return report


# ---------------------------------------------------------------------------
# entry points


def sweep(version: str) -> int:
    touched = 0
    for path in reusables():
        text = path.read_text()
        new, changed = stamp_workflow(text, version)
        if changed:
            path.write_text(new)
            touched += 1
            print(f"  stamped {_rel(path, ROOT)}")
    tree = current_tree(ROOT)
    trees = 0
    for path in reusables():
        text = path.read_text()
        if find_tree(text) is None:
            continue
        if tree is None:
            raise SystemExit(f"::error::{_rel(path, ROOT)} carries RELEASE_FLOW_TREE but "
                             f"`git rev-parse HEAD:{TREE_PATH}` fails: commit {TREE_PATH}/ first.")
        new, changed = stamp_tree(text, tree)
        if changed:
            path.write_text(new)
            trees += 1
            print(f"  tree    {_rel(path, ROOT)} -> {tree}")
    pins = 0
    for path in pin_files(ROOT):
        text = path.read_text()
        new, n = bump_pins(text, version)
        if n:
            path.write_text(new)
            pins += n
            print(f"  bumped  {_rel(path, ROOT)} ({n} pin{'s' if n > 1 else ''})")
    print(f"\nswept to {version}: {touched} workflow stamp(s), {trees} tree stamp(s), {pins} doc pin(s)")
    return 0


def check(expect: str | None) -> int:
    report = scan(ROOT)
    report.problems += tree_problems(report.trees, current_tree(ROOT) if report.trees else None)
    cov_problems, cov_examined = scan_coverage(ROOT)
    if cov_problems:
        print(f"::error::pin coverage gap ({cov_examined} tracked files examined):")
        for p in cov_problems:
            print(f"  {p}")
        return 1
    if report.problems:
        print(f"::error::version sweep is stale — run: python3 scripts/stamp_version.py {report.version}")
        for p in report.problems:
            print(f"  {p}")
        return 1
    if expect and report.version != expect:
        print(
            f"::error::repo is swept to {report.version} but the tag being released is {expect}. "
            f"Run `python3 scripts/stamp_version.py {expect}` and merge that before tagging."
        )
        return 1
    print(
        f"version sweep is consistent at {report.version} "
        f"({len(report.stamps)} workflows, {sum(len(v) for v in report.pins.values())} doc pins, "
        f"pin coverage: {cov_examined} tracked files examined, 0 unswept)"
    )
    return 0


def main(argv: list[str]) -> int:
    args = argv[1:]
    expect = None
    if "--expect" in args:
        i = args.index("--expect")
        if i + 1 >= len(args):
            raise SystemExit("::error::--expect needs a version")
        expect = parse_version(args[i + 1])
        del args[i : i + 2]
    if "--check" in args:
        args.remove("--check")
        if args:
            raise SystemExit(f"::error::unexpected argument(s) with --check: {' '.join(args)}")
        return check(expect)
    if len(args) != 1:
        raise SystemExit("usage: stamp_version.py <vX.Y.Z> | --check [--expect <vX.Y.Z>]")
    return sweep(parse_version(args[0]))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
