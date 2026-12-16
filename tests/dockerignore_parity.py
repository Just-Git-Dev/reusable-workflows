#!/usr/bin/env python3
"""T2 (docs/image-key.md): does the matcher in actions/image-key/key.py agree with Docker?

CI only (the `buildx-live` job): it needs Docker with Buildx and builds real images. Run from the
repository root.

For every case of the corpus a context directory is written to disk, then built with
`FROM scratch` + `COPY . /` and `--output type=local`, so the output directory holds exactly what
Docker sent. That listing is compared with `key.docker_list(entries, key.parse_ignore(text))`:
every path, directories and links included, and the content of every regular file against the
source.

A path in `key.open_rule_disagreements(...)` is one where a file may arrive empty. Such a path is
reported with what Docker really did (arrived, empty, absent) and fails only when the matcher's list
claims otherwise about its presence. A path NOT in that list must arrive with its content intact.

A case whose ignore file Docker rejects must be refused by `parse_ignore` as well; a case Docker
accepts must not be refused. The patterns that are refused on purpose are checked without a build.

Two controls run a deliberately wrong matcher through the same judge and require it to be caught: one
that excludes nothing, and the plausible rule "the last line that matches the path or a parent wins".
The run fails when it builds no case at all.

The Dockerfile sits outside the context, except in one case where it is inside and excluded.

Usage:  python3 tests/dockerignore_parity.py
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY_PY = ROOT / "actions" / "image-key" / "key.py"
DOCKERFILE = "FROM scratch\nCOPY . /\n"
CASES = 0
FAILURES = []


def check(name, ok, detail=""):
    global CASES
    CASES += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        print(f"       {str(detail)[-900:]}")
        FAILURES.append(name)


def load_key():
    if not KEY_PY.exists():
        print(f"FAIL: {KEY_PY.relative_to(ROOT)} does not exist, so there is no matcher to judge")
        sys.exit(1)
    spec = importlib.util.spec_from_file_location("image_key", KEY_PY)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["image_key"] = mod
    spec.loader.exec_module(mod)
    for n in ("parse_ignore", "docker_list", "open_rule_disagreements", "KeyRefused"):
        if not hasattr(mod, n):
            print(f"FAIL: key.py has no {n}")
            sys.exit(1)
    return mod


# ---- the trees ---------------------------------------------------------------------------------
# (path, kind, content): kind is file | exec | link (content = target) | dir | submodule (an empty
# directory). Every case gets the shapes Docker treats specially: a link to a directory, a dangling
# link, an empty directory standing in for a submodule, a path with a newline, an executable.
BASE = [
    ("top.txt", "file", "top\n"),
    ("a.log", "file", "log\n"),
    ("d/x.log", "file", "dx\n"),
    ("d/y.txt", "file", "dy\n"),
    ("d/barfoo", "file", "bf\n"),
    ("app/config", "file", "cfg\n"),
    ("app/other", "file", "oth\n"),
    ("app/sub/deep.txt", "file", "deep\n"),
    ("docs/a.md", "file", "da\n"),
    ("docs/sub/b.md", "file", "db\n"),
    ("docs/README", "file", "dr\n"),
    ("README.md", "file", "rm\n"),
    ("src/main.go", "file", "main\n"),
    ("src/x.test", "file", "xt\n"),
    ("tests/t1.txt", "file", "t1\n"),
    ("x", "file", "x\n"),
    ("b", "file", "b\n"),
    ("a/b", "file", "ab\n"),
    ("a/x/b", "file", "axb\n"),
    ("a.c", "file", "ac\n"),
    ("abc", "file", "abc\n"),
    ("Foo", "file", "F\n"),
    ("foo", "file", "f\n"),
    ("xfoo", "file", "xf\n"),
    ("^x", "file", "cx\n"),
    ("x^", "file", "xc\n"),
    ("a^b", "file", "acb\n"),
    ("a\x0cb", "file", "ff\n"),
    ("x y", "file", "ls\n"),
    ("\x1cdocs\x1c", "file", "fs\n"),
    ("nl\nfile", "file", "newline\n"),
    ("run.sh", "exec", "#!/bin/sh\n"),
    ("ld", "link", "docs"),
    ("dang", "link", "nowhere"),
    ("sub", "submodule", None),
    (".git", "dir", None),
    (".github/ci.yml", "file", "ci\n"),
    ("node_modules/m/i.js", "file", "js\n"),
]


def tree(extra=(), drop=()):
    return [e for e in BASE if e[0] not in drop] + list(extra)


NEUTRAL = {
    "neutral-git-github": ".git\n.github\n",
    "neutral-docs": "docs\n",
    "neutral-tests-modules": "tests\nnode_modules\n",
    "neutral-markdown": "*.md\n",
    "neutral-exception": "*.md\n!README.md\n",
}

# name -> ignore file text. Each is built over BASE.
CORPUS = {
    "empty": "",
    "comment-only": "# nothing\n",
    "star-bang-nested-then-parent": "*\n!app/config\napp\n",
    "mirror": "**/*.log\n!d\n",
    "double-star-suffix": "**.log\n",
    "double-star-prefix": "**foo\n",
    "bang-double-star-md": "!**.md\n",
    "star-then-bang-double-star-md": "*\n!**.md\n",
    "docs-double-star": "docs/**\n",
    "docs-star": "docs/*\n",
    "docs": "docs\n",
    "star-then-bang-docs": "*\n!docs\n",
    "star-then-bang-dir": "*\n!src\n",
    "bang-under-excluded-parent": "docs\n!docs/a.md\n",
    "letter-case": "foo\n",
    "letter-case-upper": "Foo\n",
    "spaces-both-ends": "   docs   \n",
    "space-after-bang": "*\n!   docs\n",
    "double-slash": "//x\n",
    "absolute": "/x\n",
    "dot-slash": "./x\n",
    "trailing-slash": "docs/\n",
    "inner-double-star": "a/**/b\n",
    "dot-segments": "a/../b\n",
    "caret-star": "^*\n",
    "star-caret": "*^\n",
    "caret-inside": "a^b\n",
    "regex-dot-literal": "a.c\n",
    "question-mark": "a?c\n",
    "star-one-level": "*.log\n",
    "form-feed-inside": "a\x0cb\n",
    "form-feed-at-end": "docs\x0c\n",
    "line-separator-inside": "x y\n",
    "line-separator-at-end": "docs \n",
    "file-separator-at-ends": "\x1cdocs\x1c\n",
    "crlf": "docs\r\napp\r\n",
    "bom": "﻿docs\n",
    "indented-comment": "  # docs\napp\n",
    "no-final-newline": "docs",
    "blank-lines": "\n\ndocs\n\n",
    "slash-alone": "/\n",
    "dot-alone": ".\n",
    **NEUTRAL,
}

# Patterns the action refuses on purpose. No build: Docker is not the judge of a refusal.
REFUSED = {
    "character-class": "x[ab]\n",
    "backslash": "a\\b\n",
    "lone-close-bracket": "a]\n",
    "bare-bang": "!\n",
    "bare-bang-after-others": "docs\n!\n",
}


# ---- one build ---------------------------------------------------------------------------------
def write_tree(ctx, entries):
    for path, kind, content in entries:
        p = ctx / path
        if kind in ("dir", "submodule"):
            p.mkdir(parents=True, exist_ok=True)
        elif kind == "link":
            p.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(content, p)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content.encode())
            if kind == "exec":
                p.chmod(0o755)


def listing(root):
    """Every path under root, without following links: {path: (kind, content or None)}."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for n in dirnames + filenames:
            p = Path(dirpath) / n
            rel = os.fsdecode(os.path.relpath(os.fsencode(p), os.fsencode(root)))
            if p.is_symlink():
                out[rel] = ("link", os.readlink(p))
            elif p.is_dir():
                out[rel] = ("dir", None)
            else:
                out[rel] = ("exec" if os.access(p, os.X_OK) else "file", p.read_bytes())
    return out


def entries_of(tree_entries):
    """The (path, kind) list key.docker_list takes: files, links and every directory above them."""
    seen = {}
    for path, kind, _ in tree_entries:
        parts = path.split("/")
        for i in range(1, len(parts)):
            seen.setdefault("/".join(parts[:i]), "dir")
        seen[path] = kind
    return sorted(seen.items())


def docker_build(ctx, dockerfile, out):
    cmd = ["docker", "buildx", "build", "--provenance=false", "--output", f"type=local,dest={out}",
           "-f", str(dockerfile), str(ctx)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)


def run_case(name, ignore_text, tree_entries, dockerfile_inside=False):
    """Build one case. Returns a dict the judge reads: the entries, the ignore text, what Docker did."""
    work = Path(tempfile.mkdtemp(prefix="dockerignore-parity-"))
    try:
        ctx, out = work / "ctx", work / "out"
        ctx.mkdir()
        write_tree(ctx, tree_entries)
        (ctx / ".dockerignore").write_bytes(ignore_text.encode())
        entries = list(tree_entries) + [(".dockerignore", "file", ignore_text)]
        if dockerfile_inside:
            (ctx / "Dockerfile").write_text(DOCKERFILE)
            entries.append(("Dockerfile", "file", DOCKERFILE))
            dockerfile = ctx / "Dockerfile"
        else:
            dockerfile = work / "Dockerfile"
            dockerfile.write_text(DOCKERFILE)
        # A filesystem that folds case or names would make the case meaningless: read it back.
        written = {p for p in listing(ctx)}
        planned = {n for n, _ in entries_of(entries)}
        if written != planned:
            return {"name": name, "harness": f"context differs from the plan: "
                    f"{sorted(written ^ planned)[:6]}"}
        rc, log = docker_build(ctx, dockerfile, out)
        return {"name": name, "entries": entries, "text": ignore_text, "rc": rc, "log": log,
                "sent": listing(out) if rc == 0 else None}
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---- the judge ---------------------------------------------------------------------------------
def judge(key, case, matcher=None):
    """Problems found for one built case; an empty list means the matcher agrees with Docker.

    Also returns the report lines for paths that may arrive empty.
    """
    matcher = matcher or key.docker_list
    problems, report = [], []
    if "harness" in case:
        return [case["harness"]], report
    try:
        patterns = key.parse_ignore(case["text"])
    except key.KeyRefused as e:
        if case["rc"] == 0:
            problems.append(f"refused an ignore file that Docker accepts: {e}")
        elif "exclude-patterns" not in case["log"]:
            # A network or disk failure is not a verdict on the ignore file.
            problems.append("the build failed, but not because Docker rejected the patterns: "
                            + (case["log"].strip().splitlines() or ["no log"])[-1][:200])
        return problems, report
    if case["rc"] != 0:
        problems.append("Docker rejected the ignore file and the matcher accepted it: "
                        + case["log"].strip().splitlines()[-1][:200])
        return problems, report
    entries = entries_of(case["entries"])
    listed = list(matcher(entries, patterns))
    sent = case["sent"]
    disagree = set(key.open_rule_disagreements(entries, patterns))
    known = {p for p, _ in entries}
    if not disagree <= known:
        problems.append(f"open_rule_disagreements names paths outside the tree: {sorted(disagree - known)[:5]}")
    if listed != sorted(listed, key=os.fsencode):
        problems.append("the list is not sorted bytewise")
    if len(set(listed)) != len(listed):
        problems.append("the list repeats a path")
    extra = sorted(set(sent) - set(listed))
    missing = sorted(set(listed) - set(sent))
    if extra:
        problems.append(f"Docker sent paths the matcher excludes: {extra[:8]}")
    if missing:
        problems.append(f"the matcher lists paths Docker did not send: {missing[:8]}")
    source = {p: (k, c) for p, k, c in case["entries"]}
    for path in sorted(set(listed) & set(sent)):
        want = source.get(path)
        got = sent[path]
        if want is None:
            continue  # a directory above a listed file: its presence was judged above
        kind, content = want
        if kind in ("dir", "submodule"):
            kind_ok = got[0] == "dir"
            content_state = "arrived"
        elif kind == "link":
            kind_ok = got == ("link", content)
            content_state = "arrived"
        else:
            kind_ok = got[0] in ("file", "exec") and (kind == "exec") == (got[0] == "exec")
            if not kind_ok:
                content_state = "arrived"
            elif got[1] == content.encode():
                content_state = "arrived"
            elif got[1] == b"":
                content_state = "empty"
            else:
                content_state = "other"
        if path in disagree:
            report.append(f"{path!r}: the two rules differ; Docker made it {content_state}")
            if content_state == "other":
                problems.append(f"{path!r}: arrived with content that is neither the source nor empty")
            continue
        if not kind_ok or content_state != "arrived":
            problems.append(f"{path!r}: the rules agree on it but it did not arrive intact "
                            f"(type ok: {kind_ok}, content {content_state})")
    for path in sorted(disagree - set(listed)):
        if path in sent:
            problems.append(f"{path!r}: the matcher excludes it but Docker sent it")
        else:
            report.append(f"{path!r}: the two rules differ; Docker left it absent")
    return problems, report


def wrong_matcher(entries, patterns):
    """The control: a matcher that excludes nothing."""
    return sorted((p for p, _ in entries), key=os.fsencode)


def last_match_matcher(key):
    """The second control: "the last line that matches the path or any parent of it wins"."""
    def matcher(entries, patterns):
        kept = []
        for path, _ in entries:
            parts = path.split("/")
            chain = ["/".join(parts[:k]) for k in range(1, len(parts) + 1)]
            excluded = False
            for p in patterns:
                if any(p.match(c) for c in chain):
                    excluded = not p.exclusion
            if not excluded:
                kept.append(path)
        return sorted(kept, key=os.fsencode)
    return matcher


def version_line(cmd, pattern):
    r = subprocess.run(cmd, capture_output=True, text=True)
    m = re.search(pattern, r.stdout + r.stderr, re.I | re.M)
    return m.group(0).strip() if m else "unknown"


def main():
    key = load_key()
    if shutil.which("docker") is None:
        print("FAIL: docker is not on PATH; this test runs in the buildx-live CI job")
        return 1
    print("Buildx:  ", version_line(["docker", "buildx", "version"], r"^.*$"))
    print("BuildKit:", version_line(["docker", "buildx", "inspect", "--bootstrap"],
                                    r"^\s*build[- ]?kit( version)?:.*$"))

    built = []
    for name, text in CORPUS.items():
        built.append(run_case(name, text, tree()))
    # The Dockerfile inside the context and excluded by name, and one that is also listed with `*`.
    built.append(run_case("dockerfile-inside-excluded", "Dockerfile\n", tree(), dockerfile_inside=True))
    built.append(run_case("dockerfile-inside-star", "*\n", tree(), dockerfile_inside=True))
    # A tree where the only file below a directory is excluded: the empty directory is still sent.
    built.append(run_case("only-excluded-below-dir", "only/**\n",
                          tree(extra=[("only/f.txt", "file", "o\n")])))
    # A tree whose root holds nothing the ignore file keeps.
    built.append(run_case("everything-excluded", "*\n", tree()))

    print(f"\nbuilt {len(built)} cases")
    for case in built:
        problems, report = judge(key, case)
        for line in report:
            print(f"       {case['name']}: {line}")
        check(f"{case['name']}: the matcher agrees with Docker", not problems, "; ".join(problems))

    for name, text in REFUSED.items():
        try:
            key.parse_ignore(text)
            refused = False
        except key.KeyRefused:
            refused = True
        check(f"{name}: refused by parse_ignore", refused, repr(text))

    # The control: the judge must catch a matcher that excludes nothing.
    caught = [c["name"] for c in built
              if judge(key, c, matcher=wrong_matcher)[0] and "harness" not in c]
    check(f"control: a matcher that excludes nothing is caught in {len(caught)} of {len(built)} cases",
          len(caught) >= 1 and "docs" in caught, caught)

    caught = [c["name"] for c in built
              if judge(key, c, matcher=last_match_matcher(key))[0] and "harness" not in c]
    check(f"control: the last-match rule is caught in {len(caught)} of {len(built)} cases",
          "star-bang-nested-then-parent" in caught, caught)

    check(f"at least one case was built, built {len(built)}", len(built) > 0)
    print(f"\n{CASES} cases, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  FAILED: {f}")
    return 1 if FAILURES or CASES == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
