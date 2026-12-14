#!/usr/bin/env python3
"""The pre-push hook must gate the COMMIT BEING PUSHED, and must not leak git's env into checks.

`make ci` reads the working tree. A hook that just runs it validates whatever is checked out,
which can differ from the sha being pushed; so the hook refuses a dirty tree and a pushed ref
whose sha is not HEAD. It also unsets every `git rev-parse --local-env-vars` name, because a
test that calls git inside a hook otherwise acts on the hooked repo.

Usage:  python3 tests/run_pre_push_hook_tests.py
"""
import os
import re
import subprocess
import sys
import tempfile

HOOK = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "..", ".githooks", "pre-push"))
ZERO = "0" * 40


def _clean_env(**extra):
    out = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True)
    env = {k: v for k, v in os.environ.items() if k not in out.stdout.split()}
    env.pop("PUSH_RANGES_FILE", None)   # an ambient value must not leak into a test
    env.update(extra)
    return env


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                          env=_clean_env(GIT_CONFIG_GLOBAL="/dev/null"), check=True).stdout.strip()


def repo():
    d = tempfile.mkdtemp()
    git(d, "init", "-q", "-b", "main")
    for k, v in (("user.email", "t@t"), ("user.name", "t")):
        git(d, "config", k, v)
    for name in ("a", "b"):
        with open(os.path.join(d, name), "w") as fh:
            fh.write(name)
        git(d, "add", name)
        git(d, "commit", "-q", "-m", name)
    return d


def fake_make(gate):
    """A dir holding a `make` that runs `gate` instead of the real suite. The hook has no env
    seam for replacing its gate (a stray `PRE_PUSH_GATE=true git push` must not skip it), so the
    tests put this first on PATH instead. The fake asserts nothing itself: it records its argv
    (`argv`, one per line) and environment (`env`) in its own dir, and, because the hook deletes
    the ranges file on exit, copies that file aside (`ranges`) while it runs."""
    b = tempfile.mkdtemp()
    path = os.path.join(b, "make")
    with open(path, "w") as fh:
        fh.write(f"""#!/usr/bin/env bash
rec="$(dirname "$0")"
printf '%s\\n' "$@" > "$rec/argv"
env > "$rec/env"
if [ -n "${{PUSH_RANGES_FILE:-}}" ]; then
  printf '%s' "$PUSH_RANGES_FILE" > "$rec/ranges_path"
  cp "$PUSH_RANGES_FILE" "$rec/ranges" 2>/dev/null
fi
{gate}
""")
    os.chmod(path, 0o755)
    return b


def hook(d, stdin, gate="true", args=("origin", "file:///x"), **env):
    assert os.path.exists(HOOK), "no .githooks/pre-push"
    e = _clean_env(**env)
    b = fake_make(gate)
    e["PATH"] = b + os.pathsep + e["PATH"]
    r = subprocess.run([HOOK, *args], cwd=d, input=stdin, capture_output=True, text=True, env=e)
    r.bindir = b
    return r


def push(d, ref, gate="true"):
    """A real `git push` of `ref` to a local bare remote (addressed by path) with the hook installed."""
    bare = tempfile.mkdtemp()
    git(bare, "init", "-q", "--bare")
    git(d, "config", "core.hooksPath", os.path.dirname(HOOK))
    e = _clean_env(GIT_CONFIG_GLOBAL="/dev/null")
    b = fake_make(gate)
    e["PATH"] = b + os.pathsep + e["PATH"]
    r = subprocess.run(["git", "-C", d, "push", bare, ref], capture_output=True, text=True, env=e)
    r.bindir = b
    return r


def recorded(r, name):
    with open(os.path.join(r.bindir, name)) as fh:
        return fh.read()


def ranges_of(r):
    """The ranges file as the fake make saw it, one range per line."""
    assert os.path.exists(os.path.join(r.bindir, "ranges")), \
        "fake make saw no PUSH_RANGES_FILE (or no file at it); hook stderr: " + r.stderr.strip()
    return recorded(r, "ranges").splitlines()


def test_annotated_tag_at_head_passes():
    """`git tag -a` pushes a tag OBJECT whose sha is never HEAD's; it must be peeled to its commit."""
    d = repo()
    git(d, "tag", "-a", "v1.0.0", "-m", "release")
    r = push(d, "refs/tags/v1.0.0")
    assert r.returncode == 0, r.stderr


def test_annotated_tag_at_another_commit_is_refused():
    d = repo()
    git(d, "tag", "-a", "v0.9.0", "-m", "old", "HEAD~1")
    r = push(d, "refs/tags/v0.9.0")
    assert r.returncode != 0 and "HEAD is" in r.stderr


def test_a_stray_pre_push_gate_env_var_does_not_replace_the_gate():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n", gate="false", PRE_PUSH_GATE="true")
    assert r.returncode == 1 and "gate FAILED" in r.stderr


def test_passes_when_clean_head_and_gate_green():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    assert hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n").returncode == 0


def test_gate_failure_blocks_the_push():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n", gate="false")
    assert r.returncode == 1 and "gate FAILED" in r.stderr


def test_refuses_a_pushed_ref_that_is_not_head():
    d = repo()
    older = git(d, "rev-parse", "HEAD~1")
    r = hook(d, f"refs/heads/old {older} refs/heads/old {ZERO}\n")
    assert r.returncode == 1 and "HEAD is" in r.stderr


def test_refuses_a_dirty_tree():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    with open(os.path.join(d, "a"), "w") as fh:
        fh.write("changed")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n")
    assert r.returncode == 1 and "dirty" in r.stderr


def test_branch_deletion_needs_no_gate():
    d = repo()
    assert hook(d, f"(delete) {ZERO} refs/heads/x abc\n", gate="false").returncode == 0


def test_git_env_is_scrubbed_before_the_gate_runs():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    gate = 'test -z "${GIT_DIR:-}" && test -z "${GIT_INDEX_FILE:-}"'
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n", gate=gate,
             GIT_DIR=os.path.join(d, ".git"), GIT_INDEX_FILE=os.path.join(d, ".git", "index"))
    assert r.returncode == 0, r.stderr


URL = "https://example.invalid/x.git"


def commit_c(d):
    with open(os.path.join(d, "c"), "w") as fh:
        fh.write("c")
    git(d, "add", "c")
    git(d, "commit", "-q", "-m", "c")
    return git(d, "rev-parse", "HEAD")


def test_gate_runs_exactly_make_prepush():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n")
    assert r.returncode == 0, r.stderr
    assert recorded(r, "argv").split() == ["prepush"], recorded(r, "argv")


def test_ranges_file_is_an_exported_env_var_and_is_deleted_on_exit():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n")
    assert r.returncode == 0, r.stderr
    assert re.search(r"^PUSH_RANGES_FILE=.+", recorded(r, "env"), re.M), "PUSH_RANGES_FILE not in make's env"
    assert os.path.exists(os.path.join(r.bindir, "ranges")), "ranges file was not readable while make ran"
    assert not os.path.exists(recorded(r, "ranges_path")), "hook left the ranges file behind"


def test_hook_and_its_failure_output_never_mention_no_verify():
    with open(HOOK) as fh:
        assert "no-verify" not in fh.read(), "the hook file names a bypass"
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n", gate="false")
    assert r.returncode == 1
    assert "no-verify" not in r.stderr + r.stdout, r.stderr


def test_failure_output_names_the_make_target_and_says_suites_run_in_ci():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n", gate="false")
    assert r.returncode == 1
    assert "reproduce with `make prepush`" in r.stderr, r.stderr
    assert "suites run in CI" in r.stderr, r.stderr


def test_range_updated_branch_is_remote_sha_dotdot_local_sha():
    d = repo()
    head, old = git(d, "rev-parse", "HEAD"), git(d, "rev-parse", "HEAD~1")
    r = hook(d, f"refs/heads/main {head} refs/heads/main {old}\n")
    assert r.returncode == 0, r.stderr
    assert ranges_of(r) == [f"{old}..{head}"]


def test_range_new_branch_to_a_named_remote_excludes_that_remotes_refs():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    git(d, "remote", "add", "origin", URL)
    r = hook(d, f"refs/heads/main {head} refs/heads/main {ZERO}\n", args=("origin", URL))
    assert r.returncode == 0, r.stderr
    assert ranges_of(r) == [f"{head} --not --remotes=origin"]


def test_range_push_to_a_path_or_url_excludes_every_remote_tracking_ref():
    d = repo()
    base = git(d, "rev-parse", "HEAD")
    git(d, "remote", "add", "origin", URL)
    git(d, "update-ref", "refs/remotes/origin/main", base)   # a remote already holds `base`
    head = commit_c(d)
    for url in ("/some/bare/path.git", "file:///some/bare/path.git"):
        r = hook(d, f"refs/heads/feat {head} refs/heads/feat {ZERO}\n", args=(url, url))
        assert r.returncode == 0, r.stderr
        rng = ranges_of(r)
        assert rng == [f"{head} --not --remotes"], rng
        assert git(d, "rev-list", *rng[0].split()).split() == [head], "range re-covers commits a remote holds"


def test_range_through_a_real_push_to_a_bare_path():
    d = repo()
    git(d, "update-ref", "refs/remotes/origin/main", git(d, "rev-parse", "HEAD"))
    head = commit_c(d)
    r = push(d, "refs/heads/main")
    assert r.returncode == 0, r.stderr
    assert ranges_of(r) == [f"{head} --not --remotes"]


def test_range_force_push_with_remote_sha_not_present_locally_is_the_new_branch_form():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    git(d, "remote", "add", "origin", URL)
    unknown = "1234567890abcdef1234567890abcdef12345678"
    r = hook(d, f"refs/heads/main {head} refs/heads/main {unknown}\n", args=("origin", URL))
    assert r.returncode == 0, r.stderr
    assert ranges_of(r) == [f"{head} --not --remotes=origin"]


def test_range_tag_push_is_peeled_to_its_commit():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    git(d, "tag", "-a", "v1.0.0", "-m", "release")
    tag_obj = git(d, "rev-parse", "refs/tags/v1.0.0")
    assert tag_obj != head
    git(d, "remote", "add", "origin", URL)
    r = hook(d, f"refs/tags/v1.0.0 {tag_obj} refs/tags/v1.0.0 {ZERO}\n", args=("origin", URL))
    assert r.returncode == 0, r.stderr
    assert ranges_of(r) == [f"{head} --not --remotes=origin"]


def test_range_a_deletion_and_a_branch_in_one_push_give_exactly_one_range():
    d = repo()
    head = git(d, "rev-parse", "HEAD")
    git(d, "remote", "add", "origin", URL)
    stdin = f"(delete) {ZERO} refs/heads/gone {head}\nrefs/heads/main {head} refs/heads/main {ZERO}\n"
    r = hook(d, stdin, args=("origin", URL))
    assert r.returncode == 0, r.stderr
    assert ranges_of(r) == [f"{head} --not --remotes=origin"]


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    assert tests, "no tests collected"
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  ok   {name}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL {name}: {e}")
    print(f"pre-push hook: {len(tests) - failed} of {len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
