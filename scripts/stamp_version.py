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
    "plans/2026-12-23-release-publish-starts-deploy.md": "plan; the pins in its example are placeholders (vX.Y.Z)",
    "scripts/pin_gate_behaviour.sh": "behaviour fixture for the pinned-actions gate; pins are test data",
    "tests/run_gen_catalog_tests.py": "fixtures: synthetic callee pins the key_recipients trace must follow",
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
# SHA-stamped inner calls and checkouts (plans/2026-12-12-sha-stamp-inner-pins.md, 5.1-5.3)
#
# A release pins this repo's OWN inner calls (its composite actions and reusable workflows) and its
# own checkouts to a commit SHA with a `# vN` comment, not a tag name: a tag cannot exist before the
# commit that holds the pin, a SHA can. The comment means "byte-identical to vN", not "this SHA is
# tag vN". A pin is TRUE when (R1) its comment equals the file's WORKFLOW_VERSION, (R2) the SHA is an
# ancestor of the release commit, (R3) the tree at the SHA is the release's tree: the pinned path is
# identical and so is every other path, except the files the stamp itself rewrites and NON_RUNTIME.

OWN = "Just-Git-Dev/reusable-workflows"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
INNER_RE = re.compile(
    r"^[ \t]*(?:-[ \t]+)?uses:[ \t]*['\"]?" + re.escape(OWN) + r"/"
    r"(?P<target>\.github/workflows/[A-Za-z0-9._-]+\.yml|actions/[A-Za-z0-9._-]+)"
    r"@(?P<ref>[^\s'\"#]+)(?P<close>['\"]?)(?:[ \t]+#[ \t]*(?P<comment>\S+))?"
)
SOURCE_RE = re.compile(
    r"^(?P<indent>[ \t]+)WORKFLOW_SOURCE_SHA:[ \t]*(?P<ref>[^\s#]+)(?:[ \t]+#[ \t]*(?P<comment>\S+))?[ \t]*$",
    re.M,
)
SOURCE_REF_RE = re.compile(r"^\$\{\{\s*env\.WORKFLOW_SOURCE_SHA\s*\}\}$")
SOURCE_REF = "${{ env.WORKFLOW_SOURCE_SHA }}"

# Paths that may differ between S and the release without making a pin untrue (R3b), each with the
# reason: nothing run from an action or a checkout reads them. Same pattern as COVERAGE_EXEMPT.
NON_RUNTIME = {
    "DECISIONS.md": "decision log; never read by a workflow or action",
    "DECISIONS-ARCHIVE.md": "decision log archive",
    "TODO.md": "work list; never read by a workflow or action",
    "TODO-ARCHIVE.md": "work list archive",
    "plans/": "design notes",
    "tests/": "the repo's own tests; not run from a checkout of a release",
}


def parse_inner_ref(line: str) -> dict | None:
    """The own-repo call on `line` as {target, kind, ref, comment}, or None (not ours / commented out)."""
    m = INNER_RE.match(line)
    if not m:
        return None
    ref = m.group("ref")
    return {"target": m.group("target"), "kind": "sha" if SHA_RE.match(ref) else "tag",
            "ref": ref, "comment": m.group("comment")}


def find_source(text: str) -> tuple[str, str | None] | None:
    m = SOURCE_RE.search(text)
    return (m.group("ref"), m.group("comment")) if m else None


def own_checkouts(text: str) -> list[tuple[int, str | None]]:
    """[(line_no, ref value or None)] for each checkout step of this repo in a workflow text."""
    lines = text.splitlines()

    def ind(s: str) -> int:
        return len(s) - len(s.lstrip())

    out = []
    for i, line in enumerate(lines):
        if f"repository: {OWN}" not in line or line.lstrip().startswith("#"):
            continue
        j = i
        while j > 0 and not (re.match(r"\s*-\s", lines[j]) and ind(lines[j]) < ind(line)):
            j -= 1
        k = i + 1
        while k < len(lines) and not (lines[k].strip() and ind(lines[k]) <= ind(lines[j])):
            k += 1
        m = re.search(r"^\s*ref:[ \t]*(?P<v>.*?)(?:[ \t]+#.*)?$", "\n".join(lines[j:k]), re.M)
        out.append((i + 1, m.group("v") if m else None))
    return out


def _git(root: Path, *args: str, text: bool = True) -> subprocess.CompletedProcess:
    # Scrub GIT_* so a run inside a git hook still reads THIS repo.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=text, env=env)


def is_shallow(root: Path) -> bool:
    r = _git(root, "rev-parse", "--is-shallow-repository")
    return r.returncode != 0 or r.stdout.strip() != "false"


def resolve_commit(root: Path, rev: str) -> str | None:
    r = _git(root, "rev-parse", "-q", "--verify", f"{rev}^{{commit}}")
    out = r.stdout.strip()
    return out if r.returncode == 0 and SHA_RE.match(out) else None


def blob_at(root: Path, rev: str, path: str) -> str | None:
    r = _git(root, "show", f"{rev}:{path}", text=False)
    return r.stdout.decode(errors="replace") if r.returncode == 0 else None


def exists_at(root: Path, rev: str, path: str) -> bool:
    return _git(root, "cat-file", "-e", f"{rev}:{path}").returncode == 0


def is_non_runtime(path: str) -> bool:
    return any(path == k or (k.endswith("/") and path.startswith(k)) for k in NON_RUNTIME)


def callee_order(texts: dict[str, str]) -> list[str]:
    """Workflows callees-first. A call cycle cannot be layered, so it is an error."""
    graph = {}
    for name, text in texts.items():
        refs = (parse_inner_ref(line) for line in text.splitlines())
        graph[name] = [r["target"] for r in refs if r and r["target"].startswith(".github/workflows/")]
    order, state = [], {}

    def visit(n: str, trail: list[str]) -> None:
        if state.get(n) == 2:
            return
        if state.get(n) == 1:
            loop = trail[trail.index(n):] + [n]
            raise SystemExit("::error::workflow call cycle, so the refs cannot be layered: " + " -> ".join(loop))
        state[n] = 1
        for d in graph[n]:
            if d in graph:
                visit(d, trail + [n])
        state[n] = 2
        order.append(n)

    for n in sorted(graph):
        visit(n, [])
    return order


class Gate:
    """R2 and R3 for a pin, measured against the commit that is (or will be) the release."""

    def __init__(self, root: Path, version: str):
        self.root, self.version = root, version
        self.tag = resolve_commit(root, f"refs/tags/{version}")
        self.anchor = self.tag or resolve_commit(root, "HEAD")
        self.rewrite = {_rel(p, root) for p in doc_files(root) + reusables()}
        self._cache: dict[tuple[str, str | None], str | None] = {}

    def where(self) -> str:
        return f"tag {self.version} ({self.anchor})" if self.tag else f"HEAD ({self.anchor})"

    def hint(self) -> str:
        if self.tag:
            return f"; tag {self.version} is at {self.anchor} and the pin must match that tree"
        return (f"; {self.version} is stamped but not tagged. Cut the release, or re-stamp in this "
                f"change with `make release-stamp VERSION={self.version}`")

    def problem(self, sha: str, target: str | None) -> str | None:
        """Why `sha` is not a true pin of `target` (None = a path-less pin), or None when it is."""
        key = (sha, target)
        if key not in self._cache:
            self._cache[key] = self._problem(sha, target)
        return self._cache[key]

    def _problem(self, sha: str, target: str | None) -> str | None:
        if self.anchor is None:
            return "cannot resolve HEAD"
        if resolve_commit(self.root, sha) is None:
            return f"{sha} is not a commit in this repository's history (R2)"
        anc = _git(self.root, "merge-base", "--is-ancestor", sha, self.anchor).returncode
        if anc == 1:
            return f"{sha} is not an ancestor of {self.where()} (R2)"
        if anc != 0:
            return f"cannot test whether {sha} is an ancestor of {self.anchor}"
        if target and not exists_at(self.root, sha, target):  # R3(a)'s existence clause (absent == absent is no pin)
            msg = f"{target} does not exist at {sha} (R3a)"
            if self.tag and not exists_at(self.root, self.anchor, target):
                return f"{msg}; {new_since_sentence(self.version)}"
            return f"{msg}{self.hint()}"
        r = _git(self.root, "diff", "--name-only", "-z", sha, self.anchor)
        if r.returncode != 0:
            return f"cannot diff {sha} against {self.anchor}"
        paths = [p for p in r.stdout.split("\0") if p]
        own = [p for p in paths if target and (p == target or p.startswith(target + "/"))]
        if own:
            return f"{target} at {sha} differs from {self.where()}: {own[0]} (R3a){self.hint()}"
        other = [p for p in paths if p not in self.rewrite and not is_non_runtime(p)]
        if other:
            more = f" (+{len(other) - 3} more)" if len(other) > 3 else ""
            return (f"the tree at {sha} is not {self.where()}'s: {', '.join(other[:3])}{more} "
                    f"changed since (R3b){self.hint()}")
        return None


def stamp_source(text: str, value: str, version: str) -> tuple[str, bool]:
    """Set `WORKFLOW_SOURCE_SHA: <value>  # <version>`, adding it under WORKFLOW_VERSION if absent."""
    line = f"WORKFLOW_SOURCE_SHA: {value}  # {version}"
    if SOURCE_RE.search(text):
        new = SOURCE_RE.sub(lambda mm: f"{mm.group('indent')}{line}", text, count=1)
        return new, new != text
    v = STAMP_RE.search(text)
    if not v:
        raise SystemExit("::error::cannot add WORKFLOW_SOURCE_SHA: the workflow has no WORKFLOW_VERSION")
    return text[:v.end()] + f"\n{v.group('indent')}{line}" + text[v.end():], True


# ---------------------------------------------------------------------------
# entry points


def _cannot_verify_if_shallow(what: str) -> int | None:
    if is_shallow(ROOT):
        print(f"::error::CANNOT-VERIFY: this clone is shallow (or git cannot say), so {what} cannot be "
              f"checked against history. Run: git fetch --unshallow --tags")
        return 1
    return None


def new_since_sentence(version: str) -> str:
    """Why a call to something added after tag `version` cannot be pinned in that release (Q3-X).
    `<next>` is printed as written: the script cannot know the next release's number."""
    return f"new since {version}; it ships with the next release: `make release-stamp VERSION=<next>`"


def sweep(version: str) -> int:
    shallow = _cannot_verify_if_shallow("the inner pins")
    if shallow:
        return shallow
    gate = Gate(ROOT, version)
    if gate.anchor is None:
        raise SystemExit("::error::cannot resolve HEAD; the inner pins need a commit to name")
    paths = reusables()
    texts = {_rel(p, ROOT): p.read_text() for p in paths}
    callee_order(texts)  # a cycle stops the run before anything is written
    new = dict(texts)

    # 1. today's sweep: WORKFLOW_VERSION and RELEASE_FLOW_TREE
    touched = 0
    for name in sorted(new):
        new[name], changed = stamp_workflow(new[name], version)
        if changed:
            touched += 1
    tree = current_tree(ROOT)
    trees = 0
    for name in sorted(new):
        if find_tree(new[name]) is None:
            continue
        if tree is None:
            raise SystemExit(f"::error::{name} carries RELEASE_FLOW_TREE but "
                             f"`git rev-parse HEAD:{TREE_PATH}` fails: commit {TREE_PATH}/ first.")
        new[name], changed = stamp_tree(new[name], tree)
        trees += changed

    # Rule 4a: under a tag anchor a call to a target that does not exist at the tag cannot be pinned in
    # this release. Collect every one and refuse the whole run before anything is printed or written.
    if gate.tag:
        refused = []
        for name in sorted(new):
            v = find_stamp(new[name]) or version
            for i, line in enumerate(new[name].split("\n"), 1):
                ref = parse_inner_ref(line)
                if ref is None or exists_at(ROOT, gate.anchor, ref["target"]):
                    continue
                if not (ref["kind"] == "sha" and ref["comment"] == v and gate.problem(ref["ref"], ref["target"]) is None):
                    refused.append(f"  {name}:{i} -> {ref['target']}")
        if refused:
            print(f"::error::{len(refused)} inner call(s) to a target that does not exist at tag {version} "
                  f"({gate.anchor}); {new_since_sentence(version)}")
            for r in refused:
                print(r)
            return 1

    # 2. WORKFLOW_SOURCE_SHA: path-less, so only R2 and R3b apply
    stamped = kept = pending = 0
    for name in sorted(new):
        src = find_source(new[name])
        if src is None and not own_checkouts(new[name]):
            continue
        if src and SHA_RE.match(src[0]) and src[1] == version and gate.problem(src[0], None) is None:
            kept += 1
            continue
        new[name], _ = stamp_source(new[name], gate.anchor, version)
        stamped += 1
        print(f"  source  {name} -> {gate.anchor}")

    # 3. own inner calls, callees first so a workflow's final text is known when its callers are judged
    final = lambda t: new[t] if t in new else ((ROOT / t).read_text() if (ROOT / t).is_file() else None)  # noqa: E731
    for name in callee_order(new):
        lines = new[name].split("\n")
        v = find_stamp(new[name]) or version
        for i, line in enumerate(lines):
            ref = parse_inner_ref(line)
            if ref is None:
                continue
            tgt = ref["target"]
            # under a tag anchor the callee is judged as released (T), never as edited since (rule 4a)
            fin = final(tgt) if tgt.startswith(".github/workflows/") and not gate.tag else None
            if (ref["kind"] == "sha" and ref["comment"] == v and gate.problem(ref["ref"], tgt) is None
                    and (fin is None or blob_at(ROOT, ref["ref"], tgt) == fin)):
                kept += 1
                continue
            writable = exists_at(ROOT, gate.anchor, tgt) and (
                gate.tag or not tgt.startswith(".github/workflows/")
                or (fin is not None and blob_at(ROOT, gate.anchor, tgt) == fin))
            if not writable:
                pending += 1
                print(f"  deferred {name}:{i + 1} -> {tgt} (its content is not final at {gate.anchor} yet)")
                continue
            m = INNER_RE.match(line)
            lines[i] = line[:m.start("ref")] + gate.anchor + m.group("close") + f"  # {v}" + line[m.end():]
            stamped += 1
            print(f"  pinned  {name}:{i + 1} -> {tgt}@{gate.anchor}")
        new[name] = "\n".join(lines)

    for name in sorted(new):
        if new[name] != texts[name]:
            (ROOT / name).write_text(new[name])
            print(f"  wrote   {name}")

    # 4. doc pins stay in tag form: a doc cannot know the SHA of the release it is part of
    pins = 0
    for path in doc_files(ROOT):
        text = path.read_text()
        out, n = bump_pins(text, version)
        if n:
            path.write_text(out)
            pins += n
            print(f"  bumped  {_rel(path, ROOT)} ({n} pin{'s' if n > 1 else ''})")
    print(f"\nswept to {version}: {touched} workflow stamp(s), {trees} tree stamp(s), {pins} doc pin(s)")
    print(f"inner pins at {gate.where()}: stamped {stamped}, kept {kept}, pending {pending}")
    if pending:
        print("next: commit this round and run the stamp again (`make release-stamp VERSION="
              f"{version}` does both)")
    return 0


def check(expect: str | None) -> int:
    shallow = _cannot_verify_if_shallow("the inner pins")
    if shallow:
        return shallow
    report = scan(ROOT)
    report.problems += tree_problems(report.trees, current_tree(ROOT) if report.trees else None)
    cov_problems, cov_examined = scan_coverage(ROOT)
    version = expect or report.version

    ref_problems, inner, checkouts = [], 0, 0
    gate = Gate(ROOT, version) if version else None
    for path in reusables():
        name, text = _rel(path, ROOT), path.read_text()
        v = find_stamp(text)
        for i, line in enumerate(text.splitlines(), 1):
            ref = parse_inner_ref(line)
            if ref is None:
                continue
            inner += 1
            where = f"{name}:{i}"
            if ref["kind"] == "tag":
                if expect:
                    ref_problems.append(f"{where}: {ref['target']}@{ref['ref']} is still in tag form; "
                                        f"run `make release-stamp VERSION={expect}`")
            elif ref["comment"] != v:
                ref_problems.append(f"{where}: comment is {ref['comment']!r} but the file's WORKFLOW_VERSION "
                                    f"is {v!r} (R1)")
            elif gate and (why := gate.problem(ref["ref"], ref["target"])):
                ref_problems.append(f"{where}: {why}")
    for path in sorted(WORKFLOWS.glob("*.yml")):
        name, text = _rel(path, ROOT), path.read_text()
        steps = own_checkouts(text)
        if not steps:
            continue
        checkouts += len(steps)
        for line_no, got in steps:
            if got is None or not SOURCE_REF_RE.match(got):
                ref_problems.append(f"{name}:{line_no}: checkout of this repo reads `ref: {got}`; it must read "
                                    f"`ref: {SOURCE_REF}` (WORKFLOW_SOURCE_SHA, stamped at release)")
        src, v = find_source(text), find_stamp(text)
        if src is None:
            ref_problems.append(f"{name}: checks this repo out but has no WORKFLOW_SOURCE_SHA")
        elif not SHA_RE.match(src[0]) or src[1] != v:
            ref_problems.append(f"{name}: WORKFLOW_SOURCE_SHA must be a 40-hex SHA with `# {v}`, got "
                                f"{src[0]!r} # {src[1]!r} (R1)")
        elif gate and (why := gate.problem(src[0], None)):
            ref_problems.append(f"{name}: WORKFLOW_SOURCE_SHA: {why}")
    print(f"examined {inner} inner refs, {checkouts} checkouts")
    if inner == 0 or checkouts == 0:
        ref_problems.append("nothing to check: no inner refs or no checkouts found (the scan is broken)")

    bad = False
    if cov_problems:
        bad = True
        print(f"::error::pin coverage gap ({cov_examined} tracked files examined):")
        for p in cov_problems:
            print(f"  {p}")
    if report.problems:
        bad = True
        print(f"::error::version sweep is stale — run: python3 scripts/stamp_version.py {report.version}")
        for p in report.problems:
            print(f"  {p}")
    if ref_problems:
        bad = True
        print("::error::inner pins are not true (run `make release-stamp VERSION=<vN>`):")
        for p in dict.fromkeys(ref_problems):
            print(f"  {p}")
    if bad:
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
    # The count line is the proof a verifier hands workflow-preflight (self_callee.verifier) that it
    # examined the own pins. PASS PATH ONLY: a Makefile that ignores our exit code must never get a
    # bad pin deferred, so no failing exit above may print it.
    print(f"own-pins-examined: {inner}")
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
