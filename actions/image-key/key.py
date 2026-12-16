#!/usr/bin/env python3
"""image-key: a content key for a Docker image build (docs/image-key.md).

Stdlib only. Inputs arrive as env vars IN_CONTEXT, IN_DOCKERFILE, IN_PLATFORMS, IN_BUILD_ARGS,
IN_TARGET, IN_COMMIT, IN_CHECK_BASE, IN_ALLOW_UNPINNED_BASE, IN_EXPORTED_DIR; outputs go to $GITHUB_OUTPUT.
The commit's tree is read with git; the working directory is never read. Every refusal is one
escaped `::error::` line, exit status 1, and no output written.

The ignore-file matcher is a port of what Docker does, from the Go sources that BuildKit v0.35.2
pins in its go.mod:
  - github.com/moby/patternmatcher v0.6.1: patternmatcher.go (New, Pattern.compile and Pattern.match,
    MatchesOrParentMatches, MatchesUsingParentResults) and ignorefile/ignorefile.go (ReadAll);
  - github.com/tonistiigi/fsutil v0.0.0-20261209151937-4358837182c7: filter.go (filterFS.Walk, which
    decides what is sent, and filterFS.Open, which decides what a sent file holds).
Where the Go code has a quirk, the port keeps it: the effect on Docker is what counts, not the intent.
"""
import csv
import hashlib
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
from collections import namedtuple

ALGO = "image-key v1"
TAG_PREFIX = "k1-"
Result = namedtuple("Result", "key tag files_keyed files_ignored paths warnings manifest")

_FILE_KINDS = ("file", "exec", "link")
_DIR_KINDS = ("dir", "submodule")


class KeyRefused(Exception):
    """A refusal: the message says what to change."""


def _b(s):
    return s.encode("utf-8", "surrogateescape")


def _sorted(paths):
    return sorted(paths, key=_b)


# ---- the ignore file: moby/patternmatcher ignorefile.ReadAll + patternmatcher.New ---------------
# Go's strings.TrimSpace: unicode.IsSpace. Python's str.strip() also strips \x1c to \x1f, which Go
# keeps, so the set is spelled out.
_GO_SPACE = frozenset("\t\n\v\f\r \x85\xa0          "
                      "      　")


def _go_trim(s):
    i, j = 0, len(s)
    while i < j and s[i] in _GO_SPACE:
        i += 1
    while j > i and s[j - 1] in _GO_SPACE:
        j -= 1
    return s[i:j]


def _go_clean(path):
    """filepath.Clean on a slash-separated path."""
    if path == "":
        return "."
    rooted = path[0] == "/"
    parts = []
    for seg in path.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if parts and parts[-1] != "..":
                parts.pop()
            elif not rooted:
                parts.append("..")
        else:
            parts.append(seg)
    out = "/".join(parts)
    if rooted:
        return "/" + out
    return out or "."


_EXACT, _PREFIX, _SUFFIX, _REGEXP = range(4)
# Go escapes only these in the regexp (its bitmap drops the bits of | { } : 1 << 15 overflows a byte).
_GO_ESCAPED = ".+()$"


class _Pattern:
    """One compiled pattern: patternmatcher.Pattern."""
    __slots__ = ("exclusion", "cleaned", "mtype", "regex", "line")

    def __init__(self, cleaned, exclusion, line):
        self.cleaned, self.exclusion, self.line = cleaned, exclusion, line
        self.regex = None
        self.mtype = _EXACT
        self._compile()

    def _compile(self):
        pat, n = self.cleaned, len(self.cleaned)
        reg, mtype, pos, i = "^", _EXACT, 0, 0
        while pos < n:
            ch = pat[pos]
            pos += 1
            if ch == "*":
                if pos < n and pat[pos] == "*":
                    pos += 1
                    if pos < n and pat[pos] == "/":
                        pos += 1
                    if pos >= n:
                        if mtype == _EXACT:
                            mtype = _PREFIX
                        else:
                            reg += ".*"
                            mtype = _REGEXP
                    else:
                        reg += "(.*/)?"
                        mtype = _REGEXP
                    if i == 0:
                        mtype = _SUFFIX
                else:
                    reg += "[^/]*"
                    mtype = _REGEXP
            elif ch == "?":
                reg += "[^/]"
                mtype = _REGEXP
            elif ch in _GO_ESCAPED:
                reg += "\\" + ch
            else:
                reg += ch
            i += 1
        self.mtype = mtype
        if mtype == _REGEXP:
            if re.search(r"\{[0-9,]*[0-9,]\}", reg):
                raise KeyRefused(f"line {self.line}: a wildcard together with {{n}} or {{n,m}} cannot be "
                                 "matched exactly as Docker does; rename the pattern")
            try:
                self.regex = re.compile(reg + r"\Z")
            except re.error as e:
                raise KeyRefused(f"line {self.line}: Docker cannot compile this pattern ({e})") from None

    def match(self, path):
        t = self.mtype
        if t == _EXACT:
            return path == self.cleaned
        if t == _PREFIX:
            return path.startswith(self.cleaned[:-2])
        if t == _SUFFIX:
            suffix = self.cleaned[2:]
            if path.endswith(suffix):
                return True
            return suffix[:1] == "/" and path == suffix[1:]
        return self.regex.search(path) is not None


def parse_ignore(text):
    """The patterns Docker would build from this ignore file, or KeyRefused naming the line.

    Lines end at LF; a CR before it is dropped; a BOM on the first line is dropped. Refused: a
    character class, a backslash, a lone `]`, and what Docker itself rejects: a bare `!` and an
    ASCII control character left in a pattern after trimming.
    """
    pats = []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for n, raw in enumerate(lines, 1):
        if raw.endswith("\r"):
            raw = raw[:-1]
        if n == 1 and raw.startswith("﻿"):
            raw = raw[1:]
        if raw.startswith("#"):
            continue
        pat = _go_trim(raw)
        if pat == "":
            continue
        invert = pat[0] == "!"
        if invert:
            pat = _go_trim(pat[1:])
        if pat:
            pat = _go_clean(pat)
            if len(pat) > 1 and pat[0] == "/":
                pat = pat[1:]
        if invert:
            pat = "!" + pat
        p = _go_clean(_go_trim(pat))
        exclusion = p[0] == "!"
        if exclusion:
            if len(p) == 1:
                raise KeyRefused(f"line {n}: a bare `!` has no pattern; Docker rejects it")
            p = p[1:]
        for bad, what in (("[", "a character class `[`"), ("]", "a lone `]`"), ("\\", "a backslash escape")):
            if bad in p:
                raise KeyRefused(f"line {n}: {what} is not supported; write the names out or use *, ** and ?")
        if _has_control(p):
            raise KeyRefused(f"line {n}: a control character in a pattern makes Docker fail the build; remove it")
        pats.append(_Pattern(p, exclusion, n))
    return pats


def _parent_dir(path):
    return path.rsplit("/", 1)[0] if "/" in path else "."


def _matches_using_parent_results(pats, path, parent):
    """patternmatcher.MatchesUsingParentResults: (matched, per-pattern results to hand to children)."""
    matched = False
    info = []
    for i, p in enumerate(pats):
        match = bool(parent) and parent[i]
        if not match:
            if p.exclusion != matched:
                info.append(False)
                continue
            match = p.match(path)
            if not match and not parent:
                pd = _parent_dir(path)
                if pd != ".":
                    dirs = pd.split("/")
                    for k in range(len(dirs)):
                        if p.match("/".join(dirs[:k + 1])):
                            match = True
                            break
        info.append(match)
        if match:
            matched = not p.exclusion
    return matched, info


def _matches_or_parent_matches(pats, path):
    """patternmatcher.MatchesOrParentMatches: the rule filterFS.Open applies to a file it opens."""
    matched = False
    pd = _parent_dir(path)
    dirs = pd.split("/")
    for p in pats:
        if p.exclusion != matched:
            continue
        match = p.match(path)
        if not match and pd != ".":
            for k in range(len(dirs)):
                if p.match("/".join(dirs[:k + 1])):
                    match = True
                    break
        if match:
            matched = not p.exclusion
    return matched


def _without_trailing_glob(p):
    s = p.cleaned
    if s.endswith("/**"):
        s = s[:-3]
    if s.endswith("/*"):
        s = s[:-2]
    return s


def _tree_of(entries):
    """({path: kind}, {dir path: [child paths]}) with every parent directory present."""
    kinds = {}
    for path, kind in entries:
        parts = path.split("/")
        for k in range(1, len(parts)):
            kinds.setdefault("/".join(parts[:k]), "dir")
        kinds[path] = kind
    kids = {"": []}
    for path, kind in kinds.items():
        if kind in _DIR_KINDS:
            kids[path] = []
    for path in kinds:
        kids["" if "/" not in path else path.rsplit("/", 1)[0]].append(path)
    for v in kids.values():
        v.sort(key=_b)
    return kinds, kids


def docker_list(entries, patterns):
    """Every path Docker sends for these entries, directories included, sorted bytewise: fsutil's
    filterFS.Walk. A directory the patterns exclude is still listed when something below it is kept."""
    kinds, kids = _tree_of(entries)
    if not patterns:
        return _sorted(kinds)
    exclusions = any(p.exclusion for p in patterns)
    only_prefix = not any(p.exclusion and any(c in _without_trailing_glob(p) for c in "*[]?^\\")
                          for p in patterns)
    listed = set()

    def visit(path, parent, ancestors):
        is_dir = kinds[path] in _DIR_KINDS
        m, info = _matches_using_parent_results(patterns, path, parent)
        skip = False
        if m:
            if is_dir and only_prefix:
                if not exclusions:
                    return
                dir_slash = path + "/"
                if not any(p.exclusion and (_without_trailing_glob(p) + "/").startswith(dir_slash)
                           for p in patterns):
                    return
            skip = True
        rec = [path, False]
        if not skip:
            for a in ancestors:
                if not a[1]:
                    a[1] = True
                    listed.add(a[0])
            rec[1] = True
            listed.add(path)
        if is_dir:
            for child in kids.get(path, ()):
                visit(child, info, ancestors + [rec])

    for top in kids[""]:
        visit(top, [], [])
    return _sorted(listed)


def open_rule_disagreements(entries, patterns):
    """Regular files where the walk (docker_list) and the rule used to open a file disagree: listed
    but excluded when opened (the file may arrive empty), or the reverse. Sorted bytewise."""
    kinds, _ = _tree_of(entries)
    listed = set(docker_list(entries, patterns))
    out = [p for p, k in kinds.items()
           if k in ("file", "exec") and (p in listed) == _matches_or_parent_matches(patterns, p)]
    return _sorted(out)


# ---- git ----------------------------------------------------------------------------------------
def _git(repo, *args, ok=(0,)):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if p.returncode not in ok:
        err = p.stderr.decode("utf-8", "replace").strip().splitlines()
        raise KeyRefused(f"git {args[0]} failed: {err[0] if err else 'rc ' + str(p.returncode)}")
    return p.returncode, p.stdout


def _resolve_commit(repo, commit):
    commit = (commit or "HEAD").strip()
    if commit.startswith("-") or any(ord(c) < 32 for c in commit):
        raise KeyRefused("commit is not a commit name; pass a sha or leave it empty for HEAD")
    rc, out = _git(repo, "rev-parse", "--verify", "--quiet", commit + "^{commit}", ok=(0, 1))
    if rc != 0:
        raise KeyRefused(f"commit {commit} is not in the checkout; fetch it (a depth of 1 is enough for HEAD)")
    return out.decode().strip()


def _read_tree(repo, sha):
    """{path: (mode, type, oid)} for every entry of the commit's tree (git ls-tree -r -z)."""
    _, out = _git(repo, "ls-tree", "-r", "-z", "--full-tree", sha)
    tree = {}
    for rec in out.split(b"\0"):
        if rec:
            meta, path = rec.split(b"\t", 1)
            mode, typ, oid = meta.decode().split()
            tree[path.decode("utf-8", "surrogateescape")] = (mode, typ, oid)
    return tree


def _blob(repo, oid):
    return _git(repo, "cat-file", "blob", oid)[1]


def _kind(mode):
    return {"120000": "link", "160000": "submodule", "100755": "exec"}.get(mode, "file")


# ---- the recipe ---------------------------------------------------------------------------------
def _has_control(s):
    return any(ord(c) < 32 or ord(c) == 127 for c in s)


def _clean_context(context):
    ctx = context if context else "."
    if _has_control(ctx):
        raise KeyRefused("context holds a control character; name a directory of the repository")
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", ctx) or re.match(r"^[^/\s]+@[^/\s]+:", ctx):
        raise KeyRefused("context is a URL; it must be a directory of the repository")
    ctx = posixpath.normpath(ctx)
    if ctx.startswith("/") or ctx == ".." or ctx.startswith("../"):
        raise KeyRefused("context must be a path inside the repository, relative to its root")
    return ctx


def _platforms(value):
    items = sorted({p.strip() for p in re.split(r"[,\n]", value or "") if p.strip()})
    if not items:
        raise KeyRefused("platforms is empty; list at least one, for example linux/amd64")
    if any(_has_control(p) for p in items):
        raise KeyRefused("platforms holds a control character")
    return items


def _build_args(value):
    """([(name, value)] sorted by name); refused: no `=`, a repeated name, a quote that opens an item."""
    args = {}
    for n, raw in enumerate((value or "").split("\n"), 1):
        line = raw.strip()
        if not line:
            continue
        if "=" not in line or line.startswith("="):
            raise KeyRefused(f"build_args line {n} is not NAME=value")
        if re.search(r'(^|,)"', line):
            raise KeyRefused(f"build_args line {n}: a double quote at the start of a line or right after "
                             "a comma can be read two ways; remove it")
        name, val = line.split("=", 1)
        if name in args:
            raise KeyRefused(f"build_args names {name} twice; keep one line")
        args[name] = val
    return sorted(args.items(), key=lambda kv: _b(kv[0]))


# ---- the key ------------------------------------------------------------------------------------
def _dockerfile_path(ctx, dockerfile):
    df = dockerfile if dockerfile else "Dockerfile"
    if _has_control(df):
        raise KeyRefused("dockerfile holds a control character")
    if df.startswith("/"):
        raise KeyRefused("dockerfile must be relative to the context")
    path = posixpath.normpath(posixpath.join(ctx, df))
    if path == ".." or path.startswith("../") or path == ".":
        raise KeyRefused(f"dockerfile {df} leaves the repository; keep it inside")
    return path


def _regular(tree, path, what):
    e = tree.get(path)
    if e is None:
        return None
    if e[0] == "120000":
        raise KeyRefused(f"{what} {path} is a symbolic link; the key would see only the link text. "
                         "Commit the real file")
    if e[0] == "160000":
        raise KeyRefused(f"{what} {path} is a submodule, not a file")
    return e


def _rel(full, ctx):
    """A tree path written relative to the context: `../x` for what lies above it."""
    if ctx == ".":
        return full
    c, f = ctx.split("/"), full.split("/")
    k = 0
    while k < len(c) and k < len(f) - 1 and c[k] == f[k]:
        k += 1
    return "/".join([".."] * (len(c) - k) + f[k:])


def compute(repo, context, dockerfile, platforms, build_args, commit, target=""):
    return _compute(repo, context, dockerfile, platforms, build_args, commit, target)[0]


def _compute(repo, context, dockerfile, platforms, build_args, commit, target):
    """(Result, the Dockerfile's text)."""
    if _has_control(target):
        raise KeyRefused("target holds a control character")
    ctx = _clean_context(context)
    plats = _platforms(platforms)
    args = _build_args(build_args)
    sha = _resolve_commit(repo, commit)
    tree = _read_tree(repo, sha)

    if ctx != ".":
        e = tree.get(ctx)
        if e is not None:
            what = {"120000": "a symbolic link", "160000": "a submodule"}.get(e[0], "a file")
            raise KeyRefused(f"context {ctx} is {what}; it must be a directory")
        if not any(p.startswith(ctx + "/") for p in tree):
            raise KeyRefused(f"context {ctx} is not in commit {sha[:12]}; check the path")
    prefix = "" if ctx == "." else ctx + "/"

    df = _dockerfile_path(ctx, dockerfile)
    if _regular(tree, df, "Dockerfile") is None:
        raise KeyRefused(f"Dockerfile {df} is not in commit {sha[:12]}; check the dockerfile input")

    # The ignore file: beside the Dockerfile when it exists, else <context>/.dockerignore; never merged.
    ignore_path, ignore_text = None, ""
    first, second = df + ".dockerignore", prefix + ".dockerignore"
    for cand in (first, second):
        e = _regular(tree, cand, "ignore file")
        if e is not None:
            ignore_path = cand
            ignore_text = _blob(repo, e[2]).decode("utf-8", "surrogateescape")
            break
    if ignore_path == first and ignore_text == "" and second in tree:
        raise KeyRefused(f"{first} is empty while {second} exists, which would switch {second} off; "
                         f"delete {first} or put the patterns in it")
    try:
        patterns = parse_ignore(ignore_text)
    except KeyRefused as e:
        raise KeyRefused(f"{ignore_path}: {e}") from None

    entries = [(p[len(prefix):], _kind(m)) for p, (m, _t, _o) in tree.items() if p.startswith(prefix)]
    dis = open_rule_disagreements(entries, patterns)
    if dis:
        raise KeyRefused(f"{ignore_path}: Docker's two matching rules disagree on {len(dis)} path(s), the first "
                         f"being {dis[0]}; a file could arrive empty. Rewrite the patterns so that excluding "
                         "a directory and re-including something under it is not needed")
    listed = set(docker_list(entries, patterns))
    kinds, _ = _tree_of(entries)

    # records: {path relative to the context: (mode, type, oid)}
    rec = {}
    below = set()
    for p in listed:
        if kinds[p] not in _DIR_KINDS or kinds[p] == "submodule":
            m, t, o = tree[prefix + p]
            rec[p] = (m, t, o)
            a = _parent_dir(p)
            while a != ".":
                below.add(a)
                a = _parent_dir(a)
    for p in listed:
        if kinds[p] == "dir" and p not in below:
            rec[p] = ("040000", "tree", "-")

    always = [df]
    if ignore_path:
        always.append(ignore_path)
    always += [p for p in tree if p.startswith(prefix) and posixpath.basename(p) in (".gitattributes", ".gitmodules")]
    # git shows a submodule as one entry, so a `!` line that sends a file inside an excluded one cannot
    # be seen here: with any `!` line, every submodule under the context is keyed by its pin.
    if any(p.exclusion for p in patterns):
        always += [p for p, (m, _t, _o) in tree.items() if m == "160000" and p.startswith(prefix)]
    anc = ctx
    while anc != ".":
        anc = posixpath.dirname(anc) or "."
        for name in (".gitattributes", ".gitmodules"):
            cand = name if anc == "." else anc + "/" + name
            if cand in tree:
                always.append(cand)
    for full in always:
        rec[_rel(full, ctx)] = tree[full]

    files_keyed = sum(1 for (m, _t, _o) in rec.values() if m not in ("160000", "040000"))
    files_ignored = sum(1 for p, k in entries if k in _FILE_KINDS and p not in rec)

    head = [ALGO, f"context={ctx}", f"dockerfile={df}", f"target={target}",
            f"platforms={','.join(plats)}"]
    head += [f"arg {n}={v}" for n, v in args]
    manifest = _b("\n".join(head) + "\n")
    for p in _sorted(rec):
        m, t, o = rec[p]
        manifest += _b(f"{m} {t} {o}\t{p}") + b"\0"
    key = hashlib.sha256(manifest).hexdigest()[:32]

    warnings = []
    for n, v in args:
        if sha[:7].lower() in v.lower():
            warnings.append(f"build argument {n} holds the commit sha or its first characters, so every commit "
                            "gets a key of its own and no image is reused; pass something that does not change "
                            "with the commit")
    df_text = _blob(repo, tree[df][2]).decode("utf-8", "surrogateescape")
    return Result(key, TAG_PREFIX + key, files_keyed, files_ignored, _sorted(tree), warnings, manifest), df_text


# ---- the base-image check -----------------------------------------------------------------------
# A port of the parts of BuildKit v0.35.2's Dockerfile parser that decide where an instruction starts
# and ends and what its flags hold: frontend/dockerfile/parser/parser.go, directives.go and
# split_command.go, and instructions/commands_runmount.go. Reading a line differently from Docker
# could swallow a FROM, so what cannot be read for sure is refused.
_DIRECTIVE = re.compile(r"^([A-Za-z][A-Za-z0-9]*)\s*=\s*(.+?)\s*$", re.A)
_PINNED = re.compile(r"@sha256:[0-9a-f]{64}")
_HEREDOC = re.compile(r"^\d*<<(-?)\s*([^<]*)$", re.A)
_HEREDOC_INSTRUCTIONS = ("RUN", "COPY", "ADD")
_BLANKS = re.compile(r"[\t\v\f\r ]+")


def _unpinned(ref):
    return "$" in ref or not _PINNED.search(ref)


def _blank_or_comment(line):
    text = _go_trim(line)
    return not text or text[0] == "#"


def _directives(lines, prefix):
    """{name: (index, value)} of the parser directives at the very top of `lines`."""
    found = {}
    for k, line in enumerate(lines):
        m = _DIRECTIVE.match(_go_trim(line[len(prefix):])) if line.startswith(prefix) else None
        if not m or m.group(1).lower() not in ("syntax", "escape", "check"):
            break
        found.setdefault(m.group(1).lower(), (k, m.group(2)))
    return found


def _syntax(lines):
    """(line number, text, image) of the frontend Docker would load, or None (DetectSyntax)."""
    skip = 1 if lines[0].startswith("#!") else 0
    for prefix in ("#", "//"):
        got = _directives(lines[skip:], prefix).get("syntax")
        if got:
            return skip + got[0] + 1, f"{prefix} syntax={got[1]}", got[1].split(" ")[0]
    try:
        doc = json.loads("\n".join(lines[skip:]))
    except (ValueError, RecursionError):
        return None
    val = doc.get("syntax") if isinstance(doc, dict) else None
    return (skip + 1, f'"syntax": "{val}"', val) if isinstance(val, str) else None


# A ${...} Docker's lexer accepts, and one it surely rejects. _PART is what may follow the operator;
# it leaves out whatever could change the words or the heredocs of the line.
_PART = r"""(?:[^}$\\'"<]|<(?!<)|\\.|\$(?!\{)|'[^'<]*'|"(?:[^"$\\<]|\\.|\$(?!\{))*")*"""
_PARAM_OK = re.compile(r"\$\{(?:[0-9]+|[@*#?\-$!]|[^\W\d]\w*)(?:\}|(?::[^#%}$\\'\"<]|[-+?#%])" + _PART + r"\}"
                       r"|//?" + _PART.replace("[^}", "[^/}", 1) + "/" + _PART + r"\})")
_PARAM_BAD = re.compile(r"\$\{(?:$|[{}:]|(?:[0-9]+(?![0-9])|[@*#?\-$!]|[^\W\d]\w*(?!\w))"
                        r"(?:$|:(?:$|[#%])|[^}:+\-?#%/]))")
_HEREDOC_OPEN = re.compile(r"<<[ \t\r]*")


class _Unreadable(Exception):
    """A ${...} this port cannot place in either group."""


def _words(line):
    """The line's words with quotes and escapes kept (shell/lex.go). None where Docker's lexer fails:
    Docker then finds no heredoc on the line at all."""
    words, cur, quote, k = [], "", "", 0
    while k < len(line):
        c = line[k]
        if c == "\\" and quote != "'":
            cur += line[k:k + 2]
            k += 2
            continue
        whole = None
        if quote != "'" and line.startswith("${", k):
            whole = _PARAM_OK.match(line, k)
            if not whole:
                if _PARAM_BAD.match(line, k):
                    return None
                raise _Unreadable
        elif not quote:
            whole = _HEREDOC_OPEN.match(line, k)  # the blanks after << stay in the word
        if whole:
            cur += whole.group()
            k = whole.end()
            continue
        if quote:
            quote = "" if c == quote else quote
            cur += c
        elif c in _GO_SPACE:
            if cur:
                words.append(cur)
            cur = ""
        else:
            quote = c if c in "\"'" else ""
            cur += c
        k += 1
    if quote:
        return None
    return words + [cur] if cur else words


def _unquote(word):
    out, quote, k = "", "", 0
    while k < len(word):
        c = word[k]
        if c == "\\" and quote != "'" and k + 1 < len(word):
            nxt = word[k + 1]
            out += nxt if not quote or nxt in '"$\\' else c + nxt
            k += 2
            continue
        if quote and c == quote:
            quote = ""
        elif not quote and c in "\"'":
            quote = c
        else:
            out += c
        k += 1
    return out


def _flags(text, esc):
    """(flags, the rest) of an instruction's text (extractBuilderFlags). Docker reads it byte by byte, so
    the bytes 85 and A0 end a flag even inside a longer character; latin-1 gives the same view."""
    text = _b(text).decode("latin-1")
    flags, k, n = [], 0, len(text)

    def rest():
        return _go_trim(text[k:].encode("latin-1").decode("utf-8", "surrogateescape"))

    while True:
        while k < n and text[k] in _GO_SPACE:
            k += 1
        if not text.startswith("--", k):
            return flags, rest()
        word, quote = "", ""
        while k < n and (quote or text[k] not in _GO_SPACE):
            c = text[k]
            if quote and c == quote:
                quote = ""
            elif not quote and c in "\"'":
                quote = c
            elif c == esc:
                k += 1
                word += text[k:k + 1]
            else:
                word += c
            k += 1
        if word == "--":
            return flags, rest()
        flags.append(word)


def _is_json_list(text):
    try:
        val = json.loads(text) if text.startswith("[") else None
    except (ValueError, RecursionError):
        return False
    return isinstance(val, list) and all(isinstance(v, str) for v in val)


def _heredocs(line, ln):
    """[(name, drop leading tabs)] of the heredocs a line opens."""
    try:
        found = [m for m in map(_HEREDOC.match, _words(line) or []) if m]
        if any("${" in m.group(2) for m in found):
            raise _Unreadable
    except _Unreadable:
        raise KeyRefused(f"Dockerfile line {ln}: this check cannot read a ${{...}} on a line with <<, so it "
                         "cannot tell where the instruction ends; move the ${...} to another line") from None
    named = [(_unquote(m.group(2)), bool(m.group(1))) for m in found]
    return [(name, chomp) for name, chomp in named if name]


def check_base(dockerfile_text, build_args):
    """One string per image reference that is not pinned by digest."""
    lines = [ln.rstrip("\r") for ln in dockerfile_text.removeprefix("﻿").split("\n")]
    hits, stages, i = [], set(), 0

    syntax = _syntax(lines)
    if syntax and _unpinned(syntax[2]):
        hits.append(f"line {syntax[0]}: {syntax[1]}")
    esc = _directives([_go_trim(ln) for ln in lines], "#").get("escape", (0, "\\"))[1]
    if esc not in ("\\", "`"):
        raise KeyRefused(f"the Dockerfile's escape directive is {esc!r}; Docker accepts only \\ and `")
    e = re.escape(esc)
    continued = re.compile(rf"([^{e}]){e}[ \t]*$|^{e}[ \t]*$")

    for raw in (build_args or "").split("\n"):
        name, _, val = raw.strip().partition("=")
        if name.strip() == "BUILDKIT_SYNTAX" and _unpinned(val.strip().split(" ")[0]):
            hits.append(f"build argument BUILDKIT_SYNTAX={val.strip()}")

    def ref_hit(ref, ln, text):
        low = ref.lower()
        if low in ("", "scratch") or low in stages:
            return
        if _unpinned(ref):
            hits.append(f"line {ln}: {text}")

    n = len(lines)
    while i < n:
        if _blank_or_comment(lines[i]):
            i += 1
            continue
        start, buf = i + 1, ""
        while i < n:
            m = continued.search(lines[i])
            i += 1
            if not m:
                buf += lines[i - 1]
                break
            buf += lines[i - 1][:m.start()] + (m.group(1) or "")
            while i < n and _blank_or_comment(lines[i]):
                i += 1
        instr, args = "ONBUILD", buf
        while instr == "ONBUILD" and _go_trim(args):
            parts = _BLANKS.split(_go_trim(args), maxsplit=1)
            instr = parts[0].upper()
            flags, args = _flags(parts[1] if len(parts) > 1 else "", esc)
        if instr in _HEREDOC_INSTRUCTIONS and "<<" in buf and not _is_json_list(args):
            for name, chomp in _heredocs(buf, start):
                while i < n and (lines[i].lstrip("\t") if chomp else lines[i]) != name:
                    i += 1
                if i == n:
                    raise KeyRefused(f"Dockerfile line {start}: the heredoc {name} never ends, so what follows "
                                     "it cannot be read; end it, or quote the <<")
                i += 1
        if instr == "FROM":
            rest = _BLANKS.split(args)
            ref_hit(rest[0], start, f"FROM {rest[0]}")
            if len(rest) > 2 and rest[1].upper() == "AS":
                stages.add(rest[2].lower())
        elif instr == "COPY":
            for flag in flags:
                if flag.startswith("--from=") and not re.fullmatch("[0-9]+", flag[7:]):
                    ref_hit(flag[7:], start, f"COPY {flag}")
        elif instr == "RUN":
            for flag in flags:
                if not flag.startswith("--mount="):
                    continue
                for field in next(csv.reader([flag[8:]]), []):
                    name, _, val = field.partition("=")
                    if name.lower() == "from":
                        ref_hit(val, start, f"RUN --mount ... {field}")
    return hits


# ---- comparing an exported directory ------------------------------------------------------------
def compare_export(repo, commit, exported_dir):
    """(extra, missing): paths the export holds and the commit's tree does not, and the reverse.
    Compared by path, type, executable bit and link text, links not followed; a submodule is an empty
    directory. File content is not compared."""
    tree = _read_tree(repo, _resolve_commit(repo, commit))
    want = {}
    for p, (m, _t, o) in tree.items():
        parts = p.split("/")
        for k in range(1, len(parts)):
            want.setdefault("/".join(parts[:k]), "dir")
        if m == "120000":
            want[p] = "link to " + _blob(repo, o).decode("utf-8", "surrogateescape")
        else:
            want[p] = {"160000": "dir", "100755": "executable file"}.get(m, "file")
    have, stack = {}, [""]
    while stack:
        d = stack.pop()
        with os.scandir(os.path.join(exported_dir, d) if d else exported_dir) as it:
            for ent in it:
                p = f"{d}/{ent.name}" if d else ent.name
                if ent.is_symlink():
                    have[p] = "link to " + os.readlink(ent.path)
                elif ent.is_dir(follow_symlinks=False):
                    have[p] = "dir"
                    stack.append(p)
                elif ent.is_file(follow_symlinks=False):
                    have[p] = "executable file" if ent.stat().st_mode & 0o100 else "file"
                else:
                    have[p] = "other"
    extra = [f"{p} ({have[p]})" if p not in want else f"{p} (a {have[p]}, the commit has a {want[p]})"
             for p in _sorted(have) if want.get(p) != have[p]]
    missing = [f"{p} ({want[p]})" if p not in have else f"{p} (a {want[p]}, the export has a {have[p]})"
               for p in _sorted(want) if have.get(p) != want[p]]
    return extra, missing


# ---- the action ---------------------------------------------------------------------------------
def _escape(s):
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _bool(name, value):
    if value not in ("true", "false"):
        raise KeyRefused(f"{name} must be exactly true or false, not {value!r}")
    return value == "true"


def _some(names, limit=8):
    shown = ", ".join(names[:limit])
    return shown + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _run(env):
    check = _bool("check_base", env.get("IN_CHECK_BASE", "true"))
    allow = _bool("allow_unpinned_base", env.get("IN_ALLOW_UNPINNED_BASE", "false"))
    repo = env.get("GITHUB_WORKSPACE") or os.getcwd()
    exported = env.get("IN_EXPORTED_DIR", "")
    if exported:
        if not os.path.isabs(exported):
            raise KeyRefused("exported_dir must be an absolute path")
        real, root = os.path.realpath(exported), os.path.realpath(repo)
        if real == root or real.startswith(root + os.sep):
            raise KeyRefused("exported_dir must be outside the repository")
        if not os.path.isdir(exported):
            raise KeyRefused("exported_dir is not a directory")
    commit = env.get("IN_COMMIT", "")
    r, df_text = _compute(repo, env.get("IN_CONTEXT") or ".", env.get("IN_DOCKERFILE") or "Dockerfile",
                          env.get("IN_PLATFORMS", "linux/amd64"), env.get("IN_BUILD_ARGS", ""), commit,
                          env.get("IN_TARGET", ""))
    warnings = list(r.warnings)
    if check:
        found = check_base(df_text, env.get("IN_BUILD_ARGS", ""))
        if found:
            if not allow:
                raise KeyRefused("image reference(s) not pinned by digest: " + "; ".join(found) +
                                 ". Pin each with @sha256:<digest>, or set allow_unpinned_base to true")
            warnings.append("image reference(s) not pinned by digest: " + "; ".join(found))
    if exported:
        extra, missing = compare_export(repo, commit, exported)
        if extra or missing:
            raise KeyRefused(f"exported_dir does not match the commit: {len(extra)} extra ({_some(extra)}), "
                             f"{len(missing)} missing ({_some(missing)}); export the commit's tree again")
    return r, warnings


def main():
    env = os.environ
    try:
        r, warnings = _run(env)
        fd, paths_file = tempfile.mkstemp(prefix="image-key-paths-", dir=env.get("RUNNER_TEMP") or None)
        with os.fdopen(fd, "wb") as fh:
            fh.write(b"".join(_b(p) + b"\0" for p in r.paths))
    except KeyRefused as e:
        print("::error::" + _escape(str(e)))
        return 1
    except Exception as e:  # noqa: BLE001 - a crash must still be one error line and no output
        print("::error::" + _escape(f"image-key failed: {type(e).__name__}: {e}"))
        return 1
    for w in warnings:
        print("::warning::" + _escape(w))
    out = (f"key={r.key}\ntag={r.tag}\nfiles_keyed={r.files_keyed}\nfiles_ignored={r.files_ignored}\n"
           f"paths_file={paths_file}\n")
    if env.get("GITHUB_OUTPUT"):
        with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(out)
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
