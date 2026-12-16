#!/usr/bin/env python3
"""T1 (docs/image-key.md): actions/image-key/key.py, against throwaway git repositories. No Docker.

`key.py` is loaded as a module and also run as a program (the `main()` cases): the inputs go in as
`IN_<NAME>` variables and the outputs are read back from `$GITHUB_OUTPUT`. Every repository is made
in a temporary directory and removed; no git command here touches the repository this file is in.

What Docker really does with an ignore file is judged by tests/dockerignore_parity.py (T2, CI only).
The expectations on the matcher here are the ones docs/image-key.md states.

Until actions/image-key/key.py exists, this file prints that and exits 1.

Set IMAGE_KEY_PY to the path of another key.py to run these cases against it (used to try the
cases before the action exists); CI does not set it.

Usage:  python3 tests/test_image_key.py
"""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY_PY = Path(os.environ.get("IMAGE_KEY_PY") or ROOT / "actions" / "image-key" / "key.py")
CASES = 0
FAILURES = []
TMP = Path(tempfile.mkdtemp(prefix="image-key-test-"))
H64 = "sha256:" + "a" * 64
DOCKERFILE = "FROM scratch\nCOPY . /\n"


def load_key():
    if not KEY_PY.exists():
        shown = KEY_PY.relative_to(ROOT) if KEY_PY.is_relative_to(ROOT) else KEY_PY
        print(f"FAIL: {shown} does not exist, so none of the cases can run")
        sys.exit(1)
    spec = importlib.util.spec_from_file_location("image_key", KEY_PY)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["image_key"] = mod
    spec.loader.exec_module(mod)
    names = ("KeyRefused", "parse_ignore", "docker_list", "open_rule_disagreements", "compute",
             "check_base", "compare_export", "main")
    absent = [n for n in names if not hasattr(mod, n)]
    if absent:
        print(f"FAIL: key.py has no {', '.join(absent)}")
        sys.exit(1)
    return mod


KEY = load_key()

# A git command run from here must not inherit a surrounding hook's repository, and must not read
# the user's configuration (signing, tag.annotate, templates).
for _v in subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True,
                         text=True).stdout.split():
    os.environ.pop(_v, None)
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
os.environ.update({k: GIT_ENV[k] for k in GIT_ENV if k.startswith("GIT_")})


def case(name):
    """Run the decorated function as one case: an AssertionError or any exception is a FAIL."""
    def deco(fn):
        global CASES
        CASES += 1
        try:
            fn()
            ok, detail = True, ""
        except AssertionError as e:
            ok, detail = False, str(e)
        except Exception as e:  # noqa: BLE001 - a crash is a failed case, not a crashed run
            ok, detail = False, f"{type(e).__name__}: {e}"
        print(f"  {'ok  ' if ok else 'FAIL'} {name}")
        if not ok:
            print(f"       {detail[-700:]}")
            FAILURES.append(name)
        return fn
    return deco


# ---- repositories ------------------------------------------------------------------------------
_n = [0]


def git(repo, *args):
    r = subprocess.run(["git", *args], cwd=repo, env=GIT_ENV, capture_output=True, text=True)
    assert r.returncode == 0, f"git {' '.join(args)}: {r.stderr.strip()}"
    return r.stdout.strip()


def mk(files):
    """A repository holding one commit. A value is a str (file), ("exec", str), ("link", target)
    or ("sub", sha) for a submodule entry (a gitlink; no checkout is made)."""
    _n[0] += 1
    repo = TMP / f"r{_n[0]}"
    repo.mkdir()
    git(repo, "init", "-q")
    subs = {}
    for path, v in files.items():
        p = repo / path
        if isinstance(v, tuple) and v[0] == "sub":
            subs[path] = v[1]
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(v, tuple) and v[0] == "link":
            os.symlink(v[1], p)
        else:
            text = v[1] if isinstance(v, tuple) else v
            p.write_bytes(text.encode())
            if isinstance(v, tuple) and v[0] == "exec":
                p.chmod(0o755)
    git(repo, "add", "-A")
    for path, sha in subs.items():
        git(repo, "update-index", "--add", "--cacheinfo", f"160000,{sha},{path}")
    git(repo, "commit", "-q", "--allow-empty", "-m", "c")
    return str(repo)


def head(repo):
    return git(repo, "rev-parse", "HEAD")


def comp(repo, **kw):
    return KEY.compute(repo, kw.get("context", "."), kw.get("dockerfile", "Dockerfile"),
                       kw.get("platforms", "linux/amd64"), kw.get("build_args", ""),
                       kw.get("commit") or head(repo), **{k: kw[k] for k in ("target",) if k in kw})


def key_of(files, **kw):
    return comp(mk(files), **kw).key


def refusal(repo, **kw):
    """The message of the KeyRefused that compute raises; fails when it is not raised."""
    try:
        comp(repo, **kw)
    except KEY.KeyRefused as e:
        return str(e)
    raise AssertionError(f"not refused: {kw}")


def refused_files(files, **kw):
    return refusal(mk(files), **kw)


BASE = {"Dockerfile": DOCKERFILE, "src/a.txt": "a\n", "src/b.txt": "b\n", "README.md": "readme\n"}


def with_files(extra=None, drop=()):
    d = {k: v for k, v in BASE.items() if k not in drop}
    d.update(extra or {})
    return d


def ents(*paths, kinds=None):
    """The (path, kind) list docker_list takes: every path, and the directories above them."""
    kinds = kinds or {}
    seen = {}
    for p in paths:
        parts = p.split("/")
        for i in range(1, len(parts)):
            seen.setdefault("/".join(parts[:i]), "dir")
        seen[p] = kinds.get(p, "file")
    return sorted(seen.items())


def listed(text, *paths, kinds=None):
    return KEY.docker_list(ents(*paths, kinds=kinds), KEY.parse_ignore(text))


# ---- running key.py as a program ---------------------------------------------------------------
def run_main(repo, **inputs):
    """Returns (rc, stdout+stderr, outputs dict, paths_file text or None, raw $GITHUB_OUTPUT text)."""
    out = TMP / f"out{_n[0]}"
    _n[0] += 1
    out.write_text("")
    rt = TMP / f"rt{_n[0]}"
    rt.mkdir()
    env = {k: v for k, v in GIT_ENV.items() if not k.startswith("IN_")}
    env.update({"GITHUB_OUTPUT": str(out), "RUNNER_TEMP": str(rt), "GITHUB_WORKSPACE": repo})
    for k, v in inputs.items():
        env["IN_" + k.upper()] = v
    r = subprocess.run([sys.executable, str(KEY_PY)], cwd=repo, env=env, capture_output=True, text=True)
    text = out.read_text()
    outputs = dict(re.findall(r"^(\w+)=(.*)$", text, re.M))
    pf = outputs.get("paths_file")
    return r.returncode, r.stdout + r.stderr, outputs, (Path(pf).read_text() if pf and Path(pf).exists() else None), text


def one_error(rc, log, written):
    assert rc == 1, f"rc {rc}: {log[-300:]}"
    lines = [ln for ln in log.splitlines() if ln.strip()]
    errs = [ln for ln in lines if ln.startswith("::error::")]
    assert len(errs) == 1 and len(lines) == 1, f"want exactly one ::error:: line, got {lines}"
    assert written.strip() == "", f"output was written on a refusal: {written!r}"
    assert not re.search(r"%(?!25|0D|0A)", errs[0][len("::error::"):]), f"unescaped % in {errs[0]!r}"
    return errs[0]


# ===============================================================================================
print(f"key.py under test: {KEY_PY}")
print("the algorithm and the manifest")


@case("the manifest starts with the version line and the key is the first 32 hex characters of its sha256")
def _():
    r = comp(mk(BASE))
    assert r.manifest.startswith(b"image-key v1\n"), r.manifest[:40]
    assert r.key == hashlib.sha256(r.manifest).hexdigest()[:32], r.key
    assert len(r.key) == 32 and re.fullmatch("[0-9a-f]{32}", r.key)
    assert r.tag == "k1-" + r.key and len(r.tag) == 35
    assert b"\nplatforms=linux/amd64\n" in r.manifest and b"\ndockerfile=Dockerfile\n" in r.manifest
    assert r.manifest.endswith(b"\0"), "records end in NUL"


@case("the same tree gives the same key whatever the history, and the working directory is not read")
def _():
    a, b = mk(BASE), mk(BASE)
    git(b, "commit", "-q", "--allow-empty", "-m", "another commit with the same tree")
    assert comp(a).key == comp(b).key
    (Path(b) / "src/a.txt").write_text("changed but not committed\n")
    (Path(b) / "untracked.txt").write_text("new\n")
    assert comp(b).key == comp(a).key, "an uncommitted change reached the key"


@case("commit selects the tree: an older commit keeps its key after the tree moves on")
def _():
    repo = mk(BASE)
    first, k1 = head(repo), comp(repo).key
    (Path(repo) / "src/a.txt").write_text("v2\n")
    git(repo, "commit", "-q", "-am", "v2")
    assert comp(repo).key != k1
    assert comp(repo, commit=first).key == k1
    (Path(repo) / "src/a.txt").write_text("a\n")
    git(repo, "commit", "-q", "-am", "revert")
    assert comp(repo).key == k1, "a revert must bring the key back"


@case("content, mode, rename and link text each change the key")
def _():
    k = key_of(BASE)
    assert key_of(with_files({"src/a.txt": "other\n"})) != k
    assert key_of(with_files({"src/a.txt": ("exec", "a\n")})) != k, "100644 to 100755"
    renamed = with_files({"src/c.txt": "a\n"}, drop=("src/a.txt",))
    assert key_of(renamed) != k
    l1 = key_of(with_files({"ln": ("link", "src")}))
    l2 = key_of(with_files({"ln": ("link", "docs")}))
    assert l1 != l2 != k and l1 != k, "a link is keyed by its text"
    assert key_of(with_files({"ln": "src"})) != l1, "a file with the link text is not a link"


@case("a path with a newline is one record and cannot pass for two")
def _():
    nl = comp(mk(with_files({"a\nb": "x\n"})))
    two = comp(mk(with_files({"a": "x\n", "b": "x\n"})))
    assert nl.key != two.key
    assert "a\nb" in nl.paths and b"a\nb\0" in nl.manifest


@case("a dangling link and a link to a directory are keyed and listed, never followed")
def _():
    r = comp(mk(with_files({"dang": ("link", "nowhere"), "ld": ("link", "src")})))
    assert "dang" in r.paths and "ld" in r.paths
    assert not any(p.startswith("ld/") for p in r.paths), r.paths


@case("a submodule is keyed by its pinned commit, as a directory and not as a file")
def _():
    s1, s2 = "1" * 40, "2" * 40
    a = comp(mk(with_files({"vendor": ("sub", s1)})))
    b = comp(mk(with_files({"vendor": ("sub", s1)})))
    c = comp(mk(with_files({"vendor": ("sub", s2)})))
    plain = comp(mk(BASE))
    assert a.key == b.key and a.key != c.key and a.key != plain.key
    assert a.files_keyed == plain.files_keyed, "a submodule is not a file record"
    assert "vendor" in a.paths


@case("a submodule whose directory is excluded is still keyed when a `!` line could send what is inside it")
def _():
    def k(ignore, sha):
        return key_of(with_files({"vendor/lib": ("sub", sha), ".dockerignore": ignore}))
    for ignore in ("*\n!vendor/lib/src\n", "vendor\n!vendor/lib/src\n", "vendor/*\n!vendor/lib/src\n",
                   "vendor/lib\n!vendor/lib/src\n", "*\n!**/*.go\n"):
        assert k(ignore, "1" * 40) != k(ignore, "2" * 40), f"{ignore!r}: a new pin kept the key"
    assert k("vendor\n", "1" * 40) == k("vendor\n", "2" * 40), "nothing inside it can be sent, so the pin does not count"


@case("target is in the key; empty is the default, and a control character is refused")
def _():
    repo = mk(BASE)
    plain, api = comp(repo), comp(repo, target="api")
    assert b"\ntarget=\n" in plain.manifest and b"\ntarget=api\n" in api.manifest
    assert len({plain.key, api.key, comp(repo, target="worker").key}) == 3
    assert comp(repo, target="").key == plain.key
    assert "target" in refusal(repo, target="api\narg X=1")


print("the ignore file: choice, counts, directories, always-keyed")


@case("with no ignore file every file is keyed and none is ignored")
def _():
    r = comp(mk(BASE))
    assert r.files_keyed == len(BASE) and r.files_ignored == 0, (r.files_keyed, r.files_ignored)


@case("a file the ignore file excludes does not change the key; a kept one does; counts follow")
def _():
    files = with_files({".dockerignore": "docs/**\n", "docs/a.md": "x\n", "docs/b.md": "y\n"})
    r = comp(mk(files))
    # kept: Dockerfile, .dockerignore, README.md, src/a.txt, src/b.txt; ignored: docs/a.md, docs/b.md
    assert (r.files_keyed, r.files_ignored) == (5, 2), (r.files_keyed, r.files_ignored)
    assert key_of({**files, "docs/a.md": "changed\n"}) == r.key
    assert key_of({**files, "src/a.txt": "changed\n"}) != r.key


@case("a directory whose files are all excluded is keyed: it is sent empty")
def _():
    ig = {".dockerignore": "docs/**\n"}
    one = key_of(with_files({**ig, "docs/a.md": "x\n"}))
    two = key_of(with_files({**ig, "docs/a.md": "x\n", "docs/b.md": "y\n"}))
    none = key_of(with_files(ig))
    assert one == two, "more excluded files in the same directory must not matter"
    assert one != none, "the empty docs/ that Docker sends is part of the build"


@case("the Dockerfile and the ignore file are keyed even when the ignore file excludes them")
def _():
    files = with_files({".dockerignore": "Dockerfile\n.dockerignore\n*.md\n"})
    k = key_of(files)
    assert key_of({**files, "Dockerfile": DOCKERFILE + "# x\n"}) != k
    assert key_of({**files, ".dockerignore": files[".dockerignore"] + "# x\n"}) != k
    assert key_of({**files, "README.md": "changed\n"}) == k


@case("every .gitattributes and .gitmodules under the context is keyed even when excluded")
def _():
    files = {"Dockerfile": DOCKERFILE, "app/Dockerfile": DOCKERFILE, "app/x": "x\n",
             "app/.dockerignore": "*\n", "app/sub/.gitattributes": "* text\n",
             "app/.gitmodules": ""}
    k = key_of(files, context="app")
    assert key_of({**files, "app/sub/.gitattributes": "* binary\n"}, context="app") != k
    assert key_of({**files, "app/.gitmodules": "# m\n"}, context="app") != k
    assert key_of({**files, "app/x": "changed\n"}, context="app") == k, "app/x is excluded by *"


@case("a .gitattributes or .gitmodules in a parent of the context is keyed, written ../x")
def _():
    files = {"Dockerfile": DOCKERFILE, "app/Dockerfile": DOCKERFILE, "app/x": "x\n",
             ".gitattributes": "* text\n", ".gitmodules": "", "other/y": "y\n"}
    r = comp(mk(files), context="app")
    assert b"\t../.gitattributes\0" in r.manifest and b"\t../.gitmodules\0" in r.manifest
    assert key_of({**files, ".gitattributes": "* binary\n"}, context="app") != r.key
    assert key_of({**files, "other/y": "changed\n"}, context="app") == r.key, "outside the context"


@case("the ignore file is <dockerfile>.dockerignore when it exists, else <context>/.dockerignore, never merged")
def _():
    both = with_files({"Dockerfile.dockerignore": "a.txt\n", ".dockerignore": "b.txt\n",
                       "a.txt": "a\n", "b.txt": "b\n"})
    k = key_of(both)
    assert key_of({**both, "a.txt": "changed\n"}) == k, "excluded by the first file"
    assert key_of({**both, "b.txt": "changed\n"}) != k, "the second file must not be merged in"
    only = {**both}
    del only["Dockerfile.dockerignore"]
    assert key_of({**only, "b.txt": "changed\n"}) == key_of(only), "falls back to .dockerignore"


@case("an empty <dockerfile>.dockerignore while <context>/.dockerignore exists is refused")
def _():
    msg = refused_files(with_files({"Dockerfile.dockerignore": "", ".dockerignore": "docs\n"}))
    assert "dockerignore" in msg
    comp(mk(with_files({"Dockerfile.dockerignore": ""})))  # alone it is a valid, empty list
    comp(mk(with_files({".dockerignore": ""})))


@case("five ordinary ignore files are accepted, and kept plus ignored files add up to the tree")
def _():
    shapes = [".git\n.github\n", "docs\n", "tests\nnode_modules\n", "*.md\n", "*.md\n!README.md\n"]
    tree = {**BASE, ".git.keep": "k\n", "docs/a.md": "d\n", "tests/t": "t\n", "node_modules/m": "m\n"}
    for text in shapes:
        files = {**tree, ".dockerignore": text}
        r = comp(mk(files))
        assert r.files_keyed + r.files_ignored == len(files), (text, r.files_keyed, r.files_ignored)


print("the ignore file: matching, as the page states it")


@case("parse_ignore refuses a character class, a backslash, a lone ], a bare ! and names the line")
def _():
    for bad in ("x[ab]", "a\\b", "a]", "!"):
        text = f"docs\n# c\n{bad}\n"
        try:
            KEY.parse_ignore(text)
        except KEY.KeyRefused as e:
            assert "3" in str(e), f"{bad!r}: the message must name line 3: {e}"
        else:
            raise AssertionError(f"{bad!r} was accepted")


@case("parse_ignore accepts names, *, **, ?, ! lines and # comments")
def _():
    out = KEY.parse_ignore("# c\n\nname\n*.log\n**/x\na?c\n!keep\n  # indented comment\n")
    assert isinstance(out, list)


@case("lines end at LF only: a CR before it is dropped, U+2028 inside stays, a control character is refused")
def _():
    t = ents("docs/a", "app/b")
    assert KEY.docker_list(t, KEY.parse_ignore("docs\r\napp\r\n")) == KEY.docker_list(t, KEY.parse_ignore("docs\napp\n"))
    got = listed("a b\n", "a b", "a", "b")
    assert got == ["a", "b"], got
    # At the ends of a line Docker trims a form feed; anywhere else a control character fails its build.
    assert listed("docs\x0c\n", "docs", "app") == ["app"]
    for text in ("ok\na\rb\n", "ok\na\x0cb\n", "ok\n\x1cdocs\x1c\n", "ok\na\x7fb\n"):
        try:
            KEY.parse_ignore(text)
        except KEY.KeyRefused as e:
            assert "line 2" in str(e), (repr(text), str(e))
        else:
            raise AssertionError(f"accepted {text!r}")


@case("letter case counts")
def _():
    assert listed("Foo\n", "Foo", "foo") == ["foo"]


@case("the walk carries the parent's result down: * then !app/config then app still lists app/config")
def _():
    got = listed("*\n!app/config\napp\n", "app/config", "app/other", "top.txt")
    assert "app/config" in got and "app/other" not in got and "top.txt" not in got, got


@case("docs/** and docs/* leave docs itself in, empty; docs removes it and what is in it")
def _():
    for text in ("docs/**\n", "docs/*\n"):
        got = listed(text, "docs/a.md", "docs/sub/b.md", "x")
        assert "docs" in got and "docs/a.md" not in got and "x" in got, (text, got)
    got = listed("docs\n", "docs/a.md", "x")
    assert got == ["x"], got


@case("literal characters are literal: a.c, a^b, a$ and a+b match only themselves")
def _():
    assert listed("a.c\n", "a.c", "abc") == ["abc"]
    assert listed("a^b\n", "a^b", "ab") == ["ab"]
    assert listed("a$\n", "a$", "a") == ["a"]
    assert listed("a+b\n", "a+b", "aab") == ["aab"]


@case("? is one character that is not a slash, and * does not cross a slash")
def _():
    assert listed("a?c\n", "abc", "ac", "a/c") == sorted(["a", "ac", "a/c"], key=os.fsencode)
    got = listed("*.log\n", "a.log", "d/x.log")
    assert "a.log" not in got and "d/x.log" in got, got
    assert "d/x.log" not in listed("**/*.log\n", "a.log", "d/x.log")


@case("the list is sorted bytewise, repeats nothing, and holds directories")
def _():
    got = listed("", "b", "a/z", "a.b", "a/y")
    assert got == sorted(set(got), key=os.fsencode) and "a" in got, got


@case("odd lines never crash: //x, /, ., a/../b, ^ beside *, BOM, trailing slash, blank lines")
def _():
    t = ents("x", "b", "a/b", "^x", "x^", "docs/f")
    for text in ("//x\n", "/\n", ".\n", "a/../b\n", "^*\n", "*^\n", "﻿docs\n", "docs/\n",
                 "\n\n  docs  \n\n", "*\n!  docs\n", "/x\n", "./x\n", "a/**/b\n", "**.log\n", "**foo\n",
                 "!**.md\n", "*\n!**.md\n", "**/*.log\n!d\n", "docs\n!docs/f\n"):
        try:
            pats = KEY.parse_ignore(text)
        except KEY.KeyRefused:
            continue  # a refusal is allowed; T2 decides whether Docker accepts the line
        lst = KEY.docker_list(t, pats)
        dis = KEY.open_rule_disagreements(t, pats)
        assert lst == sorted(lst, key=os.fsencode), repr(text)
        assert set(dis) <= {p for p, _ in t}, (repr(text), dis)


@case("open_rule_disagreements names the paths where Docker's walk and its simpler rule differ")
def _():
    t = ents("app/config", "app/other", "top.txt")
    pats = KEY.parse_ignore("*\n!app/config\napp\n")
    assert "app/config" in KEY.open_rule_disagreements(t, pats)
    assert KEY.open_rule_disagreements(t, KEY.parse_ignore("*.log\n")) == []


@case("compute refuses an ignore file where the two rules differ, naming the first path")
def _():
    msg = refused_files(with_files({".dockerignore": "*\n!app/config\napp\n", "app/config": "c\n",
                                    "app/other": "o\n"}))
    assert "app/config" in msg, msg


@case("compute refuses a refused pattern in the ignore file and names the line")
def _():
    msg = refused_files(with_files({".dockerignore": "docs\n# c\nx[ab]\n"}))
    assert "3" in msg and "dockerignore" in msg, msg


print("the recipe and the context")


@case("build_args: trimmed, blank lines skipped, sorted, one arg line each")
def _():
    a = comp(mk(BASE), build_args="B=2\nA=1\n")
    b = comp(mk(BASE), build_args="\n  A=1  \n\nB=2\n")
    assert a.key == b.key
    assert b"arg A=1\n" in a.manifest and b"arg B=2\n" in a.manifest
    assert a.manifest.index(b"arg A=1") < a.manifest.index(b"arg B=2")
    assert comp(mk(BASE), build_args="A=1\nB=3\n").key != a.key
    comp(mk(BASE), build_args='A=say "hi"\n')


@case("build_args: a line without =, a repeated name, and a quote at a line start or after a comma are refused")
def _():
    repo = mk(BASE)
    for bad in ("NOEQUALS", "A=1\nA=2", '"A=1', 'A=1,"b"', 'A=1\n"B=2'):
        refusal(repo, build_args=bad)


@case("build_args: a value with the commit sha, or 7 or more of its first characters, warns by name only")
def _():
    repo = mk(BASE)
    sha = head(repo)
    for val in (sha, sha[:7], sha[:12]):
        r = comp(repo, build_args=f"VERSION={val}\n")
        text = "\n".join(r.warnings)
        assert "VERSION" in text and sha[:7] not in text, (val, r.warnings)
    r = comp(repo, build_args=f"VERSION={sha[:6]}\n")
    assert not any("VERSION" in w for w in r.warnings), "6 characters is not enough to warn"
    assert comp(repo, build_args="VERSION=1.2.3\n").warnings == []


@case("platforms: split on commas and newlines, trimmed, de-duplicated, sorted; an empty list is refused")
def _():
    repo = mk(BASE)
    a = comp(repo, platforms="linux/arm64, linux/amd64\nlinux/amd64")
    b = comp(repo, platforms="linux/amd64,linux/arm64")
    assert a.key == b.key and b"\nplatforms=linux/amd64,linux/arm64\n" in a.manifest
    assert comp(repo, platforms="linux/amd64").key != b.key
    for bad in ("", " , \n ", "\n"):
        refusal(repo, platforms=bad)


@case("context is refused when missing, a file, a symlink, a submodule, a URL or holding a control character")
def _():
    files = with_files({"app/Dockerfile": DOCKERFILE, "app/x": "x\n", "lnk": ("link", "app"),
                        "vendor": ("sub", "3" * 40), "ct\x07l/Dockerfile": DOCKERFILE})
    repo = mk(files)
    for ctx in ("nope", "README.md", "lnk", "vendor", "https://example.invalid/x.git",
                "git@example.invalid:o/r.git", "ct\x07l", "app\nx"):
        refusal(repo, context=ctx)
    comp(repo, context="app")


@case("dockerfile is relative to the context; the manifest holds its path from the root; .. stays inside the repo")
def _():
    files = {"Dockerfile": DOCKERFILE, "app/x": "x\n", "tools/Dockerfile.alt": DOCKERFILE}
    r = comp(mk(files), context="app", dockerfile="../Dockerfile")
    assert b"\ndockerfile=Dockerfile\n" in r.manifest, r.manifest
    k = r.key
    assert key_of({**files, "Dockerfile": DOCKERFILE + "# y\n"}, context="app", dockerfile="../Dockerfile") != k
    r2 = comp(mk(files), context="app", dockerfile="../tools/Dockerfile.alt")
    assert b"\ndockerfile=tools/Dockerfile.alt\n" in r2.manifest
    repo = mk(files)
    refusal(repo, context="app", dockerfile="../../Dockerfile")
    refusal(repo, context=".", dockerfile="../Dockerfile")
    refusal(repo, context=".", dockerfile="Missing")


@case("a Dockerfile or an ignore file that is a symbolic link is refused")
def _():
    refused_files({"real": DOCKERFILE, "Dockerfile": ("link", "real"), "x": "x\n"})
    refused_files(with_files({"real.ign": "docs\n", ".dockerignore": ("link", "real.ign")}))
    refused_files(with_files({"real.ign": "docs\n", "Dockerfile.dockerignore": ("link", "real.ign")}))


print("the base check")


def hits(text, args=""):
    return KEY.check_base(text, args)


@case("check_base: an unpinned FROM is one hit naming the reference; a digest pin is none")
def _():
    h = hits("FROM alpine:3.20\n")
    assert len(h) == 1 and "alpine:3.20" in h[0], h
    assert hits(f"FROM alpine@{H64}\n") == []
    assert hits(f"FROM alpine:3.20@{H64} AS b\n") == []
    assert len(hits("from alpine:3.20 as b\n")) == 1, "instructions are not case sensitive"
    assert hits("# FROM alpine:3.20\nFROM scratch\n") == []


@case("check_base: scratch, a stage name and a numeric --from are skipped; FROM sees only earlier stages")
def _():
    assert hits(f"FROM scratch\nFROM alpine@{H64} AS base\nFROM base AS two\nCOPY --from=base /a /b\nCOPY --from=0 /a /b\n") == []
    h = hits(f"FROM later AS a\nFROM alpine@{H64} AS later\n")
    assert len(h) == 1 and "later" in h[0], h


@case("check_base: --platform on FROM is skipped, the image after it is checked")
def _():
    h = hits("FROM --platform=$BUILDPLATFORM golang:1.22 AS b\n")
    assert len(h) == 1 and "golang:1.22" in h[0], h


@case("check_base: COPY --from=<image> and RUN --mount=...,from=<image> are checked")
def _():
    h = hits(f"FROM alpine@{H64} AS s\nCOPY --from=nginx:1.25 /a /b\nRUN --mount=type=bind,from=busybox:1,target=/x true\n")
    assert len(h) == 2 and any("nginx:1.25" in x for x in h) and any("busybox:1" in x for x in h), h
    assert hits(f"FROM alpine@{H64} AS s\nFROM alpine@{H64}\nCOPY --from=s /a /b\nRUN --mount=type=bind,from=s,target=/x true\nRUN --mount=type=cache,target=/c true\n") == []


@case("check_base: the # syntax= line and a BUILDKIT_SYNTAX build argument are checked")
def _():
    assert len(hits(f"# syntax=docker/dockerfile:1\nFROM alpine@{H64}\n")) == 1
    assert hits(f"# syntax=docker/dockerfile:1@{H64}\nFROM alpine@{H64}\n") == []
    assert len(hits(f"FROM alpine@{H64}\n", "BUILDKIT_SYNTAX=docker/dockerfile:1\n")) == 1
    assert hits(f"FROM alpine@{H64}\n", f"BUILDKIT_SYNTAX=docker/dockerfile:1@{H64}\n") == []


@case("check_base: a reference built from an ARG counts as unpinned")
def _():
    assert len(hits(f"ARG B=alpine@{H64}\nFROM ${{B}}\n")) == 1


@case("check_base: heredoc bodies are ignored")
def _():
    text = f"FROM alpine@{H64}\nRUN <<EOF\nFROM busybox:1\nCOPY --from=nginx:1 /a /b\nEOF\n"
    assert hits(text) == []


@case("check_base: # escape= is honoured")
def _():
    body = f"FROM alpine@{H64}\nRUN echo hi \\\nFROM x:1\n"
    assert hits(body) == [], "with the default escape the next line continues the RUN"
    h = hits("# escape=`\n" + body)
    assert len(h) == 1 and "x:1" in h[0], h


PIN = f"FROM alpine@{H64} AS s\n"


def base_refusal(text):
    try:
        got = hits(text)
    except KEY.KeyRefused as e:
        return str(e)
    raise AssertionError(f"not refused, hits {got}: {text!r}")


@case("check_base: a byte order mark hides neither the first FROM nor the syntax line")
def _():
    assert len(hits("﻿FROM alpine:3\n")) == 1
    assert len(hits("﻿# syntax=docker/dockerfile:1\n" + PIN)) == 1


@case("check_base: every form of the syntax line Docker detects is checked: after a shebang, // and JSON")
def _():
    for first in ("#!/usr/bin/env x\n# syntax=docker/dockerfile:1\n", "// syntax=docker/dockerfile:1\n",
                  "#!/usr/bin/env x\n// syntax = docker/dockerfile:1\n"):
        assert len(hits(first + PIN)) == 1, first
        assert hits(first.replace(":1\n", f":1@{H64}\n") + PIN) == [], first
    assert len(hits('{"syntax": "example/frontend:1"}')) == 1
    assert len(hits(f"# syntax=docker/dockerfile:1 x@{H64}\n" + PIN)) == 1, "the image is the first word"


@case("check_base: two escape characters at the end of a line do not continue it; one alone on a line does")
def _():
    assert len(hits(PIN + "RUN echo foo\\\\\nFROM alpine:3\n")) == 1
    assert hits(PIN + "RUN echo foo \\\n\\\nFROM alpine:3\n") == []
    assert hits(PIN + "RUN echo a \\\n# a comment \\\n\n b\n") == []
    assert len(hits(PIN + "RUN echo a \\\n# a comment \\\n\n b\nFROM alpine:3\n")) == 1


@case("check_base: << inside quotes or a JSON command is not a heredoc")
def _():
    for run in ('RUN echo "use cat <<EOF to write"\n', "RUN sh -c 'cat <<X'\n", 'RUN ["cat", "<<EOF"]\n',
                'RUN ["cat", "a", <<EOF]\nEOF]\n'):
        assert len(hits(PIN + run + "FROM alpine:3\n")) == 1, run


@case("check_base: a quoted heredoc name may hold a space, <<- drops leading tabs, and two heredocs follow each other")
def _():
    tail = "FROM alpine:3\n"
    assert len(hits(PIN + 'RUN cat <<"MY EOF"\nFROM x:1\nMY EOF\n' + tail)) == 1
    assert len(hits(PIN + "RUN cat <<-'E'\nFROM x:1\n\t\tE\n" + tail)) == 1
    assert len(hits(PIN + "COPY <<A <<B /d/\nFROM x:1\nA\nFROM y:1\nB\n" + tail)) == 1
    assert len(hits(PIN + "ONBUILD RUN <<E\nFROM x:1\nE\n" + tail)) == 1


@case("check_base: << EOF with a space opens a heredoc, and a stage name in its text is not a stage")
def _():
    assert hits(PIN + "RUN python3 << EOF\nfrom os import path\nEOF\n") == []
    assert hits(PIN + "COPY <<\tEOF /x\nFROM x:1\nEOF\n") == []
    assert len(hits(PIN + "RUN cat <<- EOF\nFROM alpine:3\nEOF\n")) == 1, "after the dash a blank ends the word"
    h = hits(PIN + "RUN cat << EOF > /child\nFROM scratch AS nginx\nEOF\nCOPY --from=nginx /a /b\n")
    assert len(h) == 1 and "nginx" in h[0], h


@case("check_base: ADD and <<EOF with a file number open a heredoc; <<EOF keeps tabs; an empty name opens none")
def _():
    assert hits(PIN + "ADD <<EOF /x\nFROM x:1\nEOF\n") == []
    assert hits(PIN + "RUN cat 3<<EOF\nFROM x:1\nEOF\n") == []
    assert hits(PIN + "RUN cat <<EOF\n\tEOF\nFROM x:1\nEOF\n") == [], "only <<- drops tabs"
    assert len(hits(PIN + "RUN cat <<''\nFROM alpine:3\n\n")) == 1
    assert len(hits(PIN + 'RUN cat <<"a\\b"\nFROM x:1\na\\b\nFROM alpine:3\n')) == 1


@case("check_base: where Docker cannot read a line's quotes or ${...}, it opens no heredoc, and nothing is hidden")
def _():
    for run in ("RUN echo it's <<EOF\n", 'RUN echo "${x[@]}" <<EOF\n', "RUN echo ${x,,} <<EOF\n",
                "RUN echo ${x:%y} <<EOF\n", "RUN echo ${#x} <<EOF\n"):
        assert len(hits(PIN + run + "FROM alpine:3\nEOF\n")) == 1, run
    assert hits(PIN + "RUN x=$((1<<4)) # don't overflow\n") == []
    assert hits(PIN + "RUN echo '\\' <<EOF\nFROM x:1\nEOF\n") == [], "a backslash in single quotes is plain text"
    for var in ("${X:-a}", "${x:1:3}", "${x:=y}", '"${X:-"a b"}"', "${Z%%.*}", "${W#v}", "${a/b/c}", "'${x[@]}'", "\\${x[@]}", "$1", "${1}"):
        assert hits(PIN + f"RUN echo {var} <<EOF\nFROM x:1\nEOF\n") == [], var


@case("check_base: a heredoc that never ends, or a ${...} this check cannot read near <<, is refused, not skipped")
def _():
    assert "line 2" in base_refusal(PIN + "RUN cat <<EOF\nFROM alpine:3\n")
    assert "line 2" in base_refusal(PIN + "RUN echo $((1 <<2))\nFROM alpine:3\n")
    assert "line 2" in base_refusal(PIN + "RUN echo ${a:-${b}} <<EOF\nFROM alpine:3\nEOF\n")
    assert "line 2" in base_refusal(PIN + "RUN cat <<${b}\nFROM alpine:3\n${b}\n")
    assert hits(PIN + 'RUN ["sh", "-c", "echo ${a:-${b}} $((1<<2))"]\n') == [], "a JSON command opens no heredoc"


@case("check_base: comments and blank lines inside a continued line are skipped; CRLF files read the same")
def _():
    text = PIN + "RUN a && \\\n# a comment\n  # another\n\n  b \\\n  c\nRUN <<EOF\nFROM x:1\nEOF\nFROM alpine:3\n"
    for t in (text, text.replace("\n", "\r\n")):
        h = hits(t)
        assert len(h) == 1 and h[0].startswith("line 11:"), h
    assert hits(PIN + "RUN a \\\n# c\nFROM x:1\n") == [], "the line after the comment belongs to the RUN"
    assert hits(PIN + "RUN a \\\n\nFROM x:1\n") == [], "so does the line after a blank one"
    assert len(hits(PIN + "RUN a \\\n\x1c\nFROM x:1\n")) == 1, "U+001C is not blank for Docker"


@case("check_base: an escape directive Docker rejects is refused; the first directive of a name counts")
def _():
    assert "escape" in base_refusal("# escape=x\n" + PIN)
    assert len(hits(f"# syntax=a:1\n# syntax=a@{H64}\n" + PIN)) == 1


@case("check_base: lower-case as names a stage; a number is a stage only in COPY --from")
def _():
    assert hits(f"from alpine@{H64} as b\ncopy --from=B /a /b\n") == []
    assert len(hits("FROM 0\n")) == 1
    assert len(hits(PIN + "RUN --mount=type=bind,from=0,target=/x true\n")) == 1
    assert hits(PIN + "RUN --mount=type=bind,from=,target=/x true\n") == []


@case("check_base: -- ends the flags, the escape directive rules inside them, and odd bytes do not hide one")
def _():
    assert hits(PIN + "COPY -- --from=nginx:1 /a /b\n") == []
    assert len(hits("# escape=`\n" + PIN + "COPY --fr`om=nginx:1 /a /b\n")) == 1
    assert hits("# escape=`\n" + PIN + "COPY --fr\\om=nginx:1 /a /b\n") == []
    assert len(hits(PIN + "COPY --chown=1à--from=a:1 /a /b\n")) == 1, "Docker reads flags byte by byte: A0 is a space"


@case("check_base: BUILDKIT_SYNTAX is judged by its first word, the image Docker loads")
def _():
    assert len(hits(PIN, f"BUILDKIT_SYNTAX=docker/dockerfile:1 x@{H64}")) == 1


@case("check_base: --mount and --from are read as Docker reads them: quotes, CSV and letter case")
def _():
    for run in ("RUN --mount=type=bind,From=busybox:1,target=/x true\n",
                'RUN --mount="from=busybox:1,target=/x" true\n',
                "RUN --mount='type=bind,\"from=busybox:1\",target=/x' true\n",
                "RUN --network=none --mount=type=bind,fr\\om=busybox:1,target=/x true\n"):
        h = hits(PIN + run)
        assert len(h) == 1 and "busybox:1" in h[0], (run, h)
    assert len(hits(PIN + "COPY --fr\\om=nginx:1 /a /b\n")) == 1
    assert hits(PIN + 'COPY --from="s" /a /b\n') == []
    assert hits(PIN + "RUN echo --mount=from=busybox:1\n") == [], "after the command starts it is not a flag"


@case("check_base: an ONBUILD instruction is checked like the instruction it holds")
def _():
    assert len(hits(PIN + "ONBUILD COPY --from=nginx:1 /a /b\n")) == 1
    assert len(hits(PIN + "ONBUILD RUN --mount=type=bind,from=busybox:1,target=/x true\n")) == 1
    assert hits(PIN + f"ONBUILD COPY --from=nginx@{H64} /a /b\n") == []


print("the exported directory")


def export_of(repo, drop=(), add=None, links=None):
    """A directory holding the commit's tree as a checkout would: files, links, a submodule as an empty directory."""
    d = TMP / f"exp{_n[0]}"
    _n[0] += 1
    d.mkdir()
    for line in filter(None, git(repo, "ls-tree", "-r", "-z", "--full-tree", head(repo)).split("\0")):
        meta, path = line.split("\t", 1)
        mode = meta.split()[0]
        if path in drop:
            continue
        p = d / path
        p.parent.mkdir(parents=True, exist_ok=True)
        if mode == "160000":
            p.mkdir()
        elif mode == "120000":
            os.symlink(git(repo, "cat-file", "blob", meta.split()[2]), p)
        else:
            p.write_bytes(subprocess.run(["git", "cat-file", "blob", meta.split()[2]], cwd=repo, env=GIT_ENV,
                                         capture_output=True).stdout)
    for path, text in (add or {}).items():
        p = d / path
        if text is None:
            p.mkdir(parents=True, exist_ok=True)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
    return str(d)


EXP = with_files({".dockerignore": "docs/**\n", "docs/a.md": "x\n", "ln": ("link", "src"),
                  "vendor": ("sub", "4" * 40)})


def cmp_export(repo, exp):
    return KEY.compare_export(repo, head(repo), exp)


@case("compare_export: an equal export has nothing extra and nothing missing, links not followed, submodule as empty dir")
def _():
    repo = mk(EXP)
    assert cmp_export(repo, export_of(repo)) == ([], [])


@case("compare_export: extra and missing paths are named, and an excluded file counts (the whole tree is compared)")
def _():
    repo = mk(EXP)
    extra, missing = cmp_export(repo, export_of(repo, add={"planted.txt": "p\n"}))
    assert any("planted.txt" in e for e in extra) and not missing, (extra, missing)
    extra, missing = cmp_export(repo, export_of(repo, drop=("src/b.txt",)))
    assert any("src/b.txt" in m for m in missing) and not extra, (extra, missing)
    extra, missing = cmp_export(repo, export_of(repo, drop=("docs/a.md",)))
    assert any("docs/a.md" in m for m in missing), "docs/a.md is excluded from the build but is in the tree"


@case("compare_export: an empty directory is extra, except a submodule; a missing submodule is missing")
def _():
    repo = mk(EXP)
    extra, _m = cmp_export(repo, export_of(repo, add={"emptydir": None}))
    assert any("emptydir" in e for e in extra), extra
    extra, missing = cmp_export(repo, export_of(repo, drop=("vendor",)))
    assert any("vendor" in m for m in missing), (extra, missing)


@case("compare_export: a link is compared by type and not followed; content is not compared")
def _():
    repo = mk(EXP)
    exp = export_of(repo, drop=("ln",))
    shutil.copytree(Path(exp) / "src", Path(exp) / "ln")
    extra, missing = cmp_export(repo, exp)
    assert extra or missing, "a directory where the tree has a link must differ"
    exp2 = export_of(repo)
    (Path(exp2) / "src/a.txt").write_text("different bytes\n")
    assert cmp_export(repo, exp2) == ([], [])


@case("compare_export: a changed executable bit and a changed link text are named")
def _():
    repo = mk({**EXP, "run.sh": ("exec", "#!/bin/sh\n")})
    exp = export_of(repo)
    (Path(exp) / "run.sh").chmod(0o755)
    assert cmp_export(repo, exp) == ([], [])
    (Path(exp) / "run.sh").chmod(0o644)
    extra, missing = cmp_export(repo, exp)
    assert len(extra) == len(missing) == 1 and "run.sh" in extra[0], (extra, missing)
    (Path(exp) / "run.sh").chmod(0o755)
    (Path(exp) / "src/a.txt").chmod(0o654)
    assert cmp_export(repo, exp) == ([], []), "only the owner's bit counts, as for git"
    (Path(exp) / "src/a.txt").chmod(0o755)
    extra, _m = cmp_export(repo, exp)
    assert len(extra) == 1 and "src/a.txt" in extra[0], extra
    exp2 = export_of(repo, drop=("ln", "run.sh"))
    os.symlink("docs", Path(exp2) / "ln")
    extra, _m = cmp_export(repo, exp2)
    assert len(extra) == 1 and "ln" in extra[0] and "docs" in extra[0], extra


print("key.py as a program")


@case("action.yml hands key.py every input it reads, each from the input of the same name")
def _():
    reads = set(re.findall(r'env\.get\("(IN_[A-Z_]+)"', KEY_PY.read_text()))
    text = (KEY_PY.parent / "action.yml").read_text()
    given = dict(re.findall(r"^ +(IN_[A-Z_]+): \$\{\{ inputs\.([a-z_]+) \}\}$", text, re.M))
    declared = set(re.findall(r"^  ([a-z_]+):$", text.split("\noutputs:")[0], re.M))
    assert len(reads) >= 9 and reads == set(given), (reads, given)
    assert all(k == "IN_" + v.upper() for k, v in given.items()) and set(given.values()) == declared, (given, declared)


PROG = with_files({".dockerignore": "docs/**\n", "docs/a.md": "x\n", "ln": ("link", "src"),
                   "vendor": ("sub", "5" * 40), "a\nb": "nl\n"})


@case("main writes key, tag, files_keyed, files_ignored and a NUL-separated paths_file; commit empty is HEAD")
def _():
    repo = mk(PROG)
    rc, log, out, paths, _raw = run_main(repo)
    assert rc == 0, log
    r = comp(repo)
    assert out["key"] == r.key and out["tag"] == r.tag, (out, r.key)
    assert out["files_keyed"] == str(r.files_keyed) and out["files_ignored"] == str(r.files_ignored)
    got = set(paths.split("\0")) - {""}
    assert {"Dockerfile", "docs/a.md", "ln", "vendor", "a\nb"} <= got, got
    rc2, _l, out2, _p, _r = run_main(repo, commit=head(repo), platforms="linux/amd64", context=".",
                                     dockerfile="Dockerfile")
    assert rc2 == 0 and out2["key"] == out["key"]


@case("main: every refusal is one ::error:: line, exit 1 and nothing written")
def _():
    n = 0
    plain = mk(BASE)
    sym = mk({"real": DOCKERFILE, "Dockerfile": ("link", "real")})
    badpat = mk(with_files({".dockerignore": "x[ab]\n"}))
    walk = mk(with_files({".dockerignore": "*\n!app/config\napp\n", "app/config": "c\n"}))
    unpinned = mk({"Dockerfile": "FROM alpine:3.20\n"})
    cases = [
        (plain, {"context": "nope"}), (plain, {"platforms": " , "}), (plain, {"build_args": "NOEQ"}),
        (plain, {"build_args": "A=1\nA=2"}), (plain, {"build_args": '"A=1'}), (plain, {"dockerfile": "Missing"}),
        (plain, {"check_base": "yes"}), (plain, {"check_base": "True"}), (plain, {"allow_unpinned_base": "1"}),
        (plain, {"exported_dir": "relative/dir"}), (plain, {"exported_dir": os.path.join(plain, "src")}),
        (plain, {"commit": "0" * 40}), (sym, {}), (badpat, {}), (walk, {}), (unpinned, {}),
        (plain, {"exported_dir": export_of(plain, add={"planted": "p\n"})}),
    ]
    for repo, inp in cases:
        n += 1
        rc, log, _o, _p, raw = run_main(repo, **inp)
        one_error(rc, log, raw)
    assert n == len(cases)


@case("main escapes %, CR and LF in a message")
def _():
    repo = mk(BASE)
    for ctx in ("50%\nrest\r::error::x", "100%25"):
        rc, log, _o, _p, raw = run_main(repo, context=ctx)
        line = one_error(rc, log, raw)
        assert "\r" not in line and "\n" not in line


@case("main: check_base off or allow_unpinned_base on does not change the key; the second warns")
def _():
    repo = mk({"Dockerfile": "FROM alpine:3.20\n"})
    rc_a, log_a, out_a, _p, _r = run_main(repo, check_base="false")
    rc_b, log_b, out_b, _p, _r = run_main(repo, allow_unpinned_base="true")
    assert rc_a == 0 and rc_b == 0, (log_a, log_b)
    assert out_a["key"] == out_b["key"] == comp(repo).key
    assert "::warning::" in log_b and "alpine:3.20" in log_b, log_b
    pinned = mk({"Dockerfile": f"FROM alpine@{H64}\n"})
    rc_c, _l, out_c, _p, _r = run_main(pinned)
    rc_d, _l, out_d, _p, _r = run_main(pinned, check_base="false")
    assert rc_c == rc_d == 0 and out_c["key"] == out_d["key"], "the check must not change the key"


@case("main: one error lists every unpinned reference")
def _():
    repo = mk({"Dockerfile": "FROM alpine:3.20\nFROM busybox:1\n"})
    rc, log, _o, _p, raw = run_main(repo)
    line = one_error(rc, log, raw)
    assert "alpine:3.20" in line and "busybox:1" in line, line


@case("main: an exported_dir that matches the commit passes")
def _():
    repo = mk(PROG)
    rc, log, out, _p, _r = run_main(repo, exported_dir=export_of(repo))
    assert rc == 0 and out["key"] == comp(repo).key, log


shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{CASES} cases, {len(FAILURES)} failed")
for f in FAILURES:
    print(f"  FAILED: {f}")
sys.exit(1 if FAILURES or CASES == 0 else 0)
