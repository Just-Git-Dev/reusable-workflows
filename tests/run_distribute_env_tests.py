#!/usr/bin/env python3
"""Red tests for .github/workflows/distribute-env-secrets.yml (docs/distribute-env-secrets.md).

Same idiom as run_step_tests.py: a named step's `run:` body is extracted from the workflow YAML
and executed under `bash -eo pipefail` against a stubbed `gh`. The stub records every call (argv)
and the stdin of `secret set`, and answers `GET .../environments/<env>` from a list of existing
environments (anything else -> HTTP 404), so the suite proves:

  * an EMPTY source value is refused before anything is written;
  * a missing environment (404) fails the run and nothing is ever PUT/POSTed (never creates one);
  * `dry_run: true` writes nothing and prints names, never values;
  * the value reaches `gh secret set` on stdin only, never in argv or in output;
  * zero targets examined fails the run.

NAMES THIS FILE INVENTS (not fixed by the doc; the implementer matches them or edits the
constants below): job `distribute`; steps "Validate mapping" and "Distribute secrets"; the env
vars the bodies read: MAPPING_FILE, DRY_RUN, ONLY, SOURCES_JSON, ORG, GH_TOKEN.

Usage:  python3 tests/run_distribute_env_tests.py
"""

import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "distribute-env-secrets.yml"
JOB = "distribute"
STEPS = ["Validate mapping", "Distribute secrets"]
ORG = "Example-Org"

SECRET_VALUE = "s3cr3t-VALUE-0123456789"
OTHER_VALUE = "an0ther-VALUE-9876543210"

MAPPING = {"distribute": [
    {"source": "R2_ACCESS_KEY_ID", "repo": "api", "environment": "prod", "name": "R2_ACCESS_KEY_ID"},
    {"source": "R2_SECRET_ACCESS_KEY", "repo": "api", "environment": "prod", "name": "R2_SECRET_ACCESS_KEY"},
]}
SOURCES = {"R2_ACCESS_KEY_ID": SECRET_VALUE, "R2_SECRET_ACCESS_KEY": OTHER_VALUE, "UNRELATED": "x"}

GH_STUB = r"""#!/usr/bin/env bash
# records argv (one line per call) in calls.log, and the token with it in tokens.log. An
# Environment `secret set` appends stdin to stdin.log; a repository one stores it byte for byte in
# stdin-<repo>-<NAME>.bin. GET environment is answered from existing-envs.txt, GET repository from
# repos.txt, GET repository secret from state/<repo>/<NAME> (its updated_at).
echo "$*" >> "$STUB_DIR/calls.log"
echo "$GH_TOKEN $*" >> "$STUB_DIR/tokens.log"
if [ "$1" = "secret" ] && [ "$2" = "set" ]; then
  if [ -n "$FAIL_ON" ] && [ "$3" = "$FAIL_ON" ]; then cat > /dev/null; echo "gh: HTTP 500" >&2; exit 1; fi
  name="$3"; repo=""; has_env=""; prev=""
  for a in "$@"; do
    [ "$a" = "--env" ] && has_env=1
    [ "$prev" = "--repo" ] && repo="${a#*/}"
    prev="$a"
  done
  if [ -n "$has_env" ]; then
    cat >> "$STUB_DIR/stdin.log"; echo >> "$STUB_DIR/stdin.log"
    exit 0
  fi
  if [ "$FAIL_REPO" = "$repo" ]; then cat > /dev/null; echo "gh: HTTP 500" >&2; exit 1; fi
  cat > "$STUB_DIR/stdin-$repo-$name.bin"
  mkdir -p "$STUB_DIR/state/$repo"
  f="$STUB_DIR/state/$repo/$name"
  if [ "${READBACK_LAG:-0}" -gt 0 ]; then
    if [ -f "$f" ]; then cp "$f" "$f.before"; else rm -f "$f.before"; fi
    echo "$READBACK_LAG" > "$f.lag"
  fi
  if [ -n "$HIDE_AFTER_WRITE" ]; then rm -f "$f"
  elif [ -z "$STALE_READBACK" ]; then echo "2026-01-02T00:00:00Z" > "$f"
  fi
  exit 0
fi
if [ "$1" = "api" ]; then
  path=""; jqx=""; prev=""
  for a in "$@"; do
    case "$a" in repos/*) path="$a" ;; esac
    [ "$prev" = "--jq" ] && jqx="$a"
    prev="$a"
  done
  # like real gh: on an HTTP error the raw body goes to stdout and --jq is not applied.
  fail() {
    printf '{"message":"%s","status":"%s"}\n' "$2" "$1"
    echo "gh: $2 (HTTP $1)" >&2
    exit 1
  }
  answer() {
    if [ -n "$jqx" ]; then printf '%s' "$1" | jq -r "$jqx"; else printf '%s\n' "$1"; fi
    exit 0
  }
  case "$path" in
    repos/*/environments/*)
      rest="${path#repos/*/}"; repo="${rest%%/environments/*}"; env="${rest##*/environments/}"
      env="${env%%\?*}"
      if grep -qx "$repo/$env" "$STUB_DIR/existing-envs.txt"; then echo '{}'; exit 0; fi
      echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
    repos/*/*/actions/secrets/*)
      rest="${path#repos/*/}"; repo="${rest%%/actions/*}"; name="${rest##*/}"
      [ -z "$DENY_SECRET_READ" ] || fail 403 "Resource not accessible by integration"
      f="$STUB_DIR/state/$repo/$name"
      if [ -f "$f.lag" ] && [ "$(cat "$f.lag")" -gt 0 ]; then
        echo "$(($(cat "$f.lag") - 1))" > "$f.lag"
        f="$f.before"
      fi
      [ -f "$f" ] || fail 404 "Not Found"
      answer "{\"name\":\"$name\",\"created_at\":\"2025-01-01T00:00:00Z\",\"updated_at\":\"$(cat "$f")\"}" ;;
    repos/*/*/*) ;;
    repos/*/*)
      repo="${path##*/}"
      if [ -f "$STUB_DIR/repos.txt" ]; then
        state=$(awk -v r="$repo" '$1 == r { print $2 }' "$STUB_DIR/repos.txt")
      else
        state=private
      fi
      case "$state" in
        private) answer '{"private":true,"archived":false}' ;;
        public) answer '{"private":false,"archived":false}' ;;
        archived) answer '{"private":true,"archived":true}' ;;
        *) fail 404 "Not Found" ;;
      esac ;;
  esac
fi
exit 0
"""

# Records its arguments and returns at once: no case really sleeps.
SLEEP_STUB = r"""#!/usr/bin/env bash
echo "$*" >> "$STUB_DIR/sleeps.log"
"""


def step_body(name):
    assert WORKFLOW.is_file(), "%s does not exist" % WORKFLOW.name
    doc = yaml.safe_load(WORKFLOW.read_text())
    for step in doc["jobs"][JOB]["steps"]:
        if step.get("name") == name:
            assert "run" in step, "step %r has no run: body" % name
            return step["run"]
    raise AssertionError("step %r not found in %s:%s" % (name, WORKFLOW.name, JOB))


def run_steps_full(mapping=MAPPING, sources=SOURCES, existing=("api/prod",), dry_run="false", only="",
                   fail_on="", only_repo="", source_value="", repo_state=None, repo_secrets=None,
                   stale_readback=False, hide_after_write=False, readback_lag=0, deny_secret_read=False,
                   fail_repo=""):
    """Run the steps in order in one temp dir; return everything the stubs and the bodies recorded."""
    bodies = [step_body(n) for n in STEPS]
    with tempfile.TemporaryDirectory(dir=str(ROOT / ".scratch") if (ROOT / ".scratch").is_dir() else None) as d:
        d = Path(d)
        stub = d / "bin"
        stub.mkdir()
        for tool, text in (("gh", GH_STUB), ("sleep", SLEEP_STUB)):
            path = stub / tool
            path.write_text(text)
            path.chmod(path.stat().st_mode | stat.S_IXUSR)
        for log in ("calls.log", "stdin.log", "tokens.log", "sleeps.log"):
            (stub / log).write_text("")
        (stub / "existing-envs.txt").write_text("".join(e + "\n" for e in existing))
        if repo_state is not None:
            (stub / "repos.txt").write_text("".join("%s %s\n" % kv for kv in repo_state.items()))
        for key, updated_at in (repo_secrets or {}).items():
            path = stub / "state" / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(updated_at + "\n")
        (d / "mapping.yaml").write_text(json.dumps(mapping))
        env = dict(os.environ)
        env.update({
            "PATH": "%s:%s" % (stub, env["PATH"]), "STUB_DIR": str(stub),
            "FAIL_ON": fail_on, "MAPPING_FILE": "mapping.yaml", "DRY_RUN": dry_run, "ONLY": only,
            "ONLY_REPO": only_repo, "SOURCE_VALUE": source_value,
            "SOURCES_JSON": json.dumps(sources), "ORG": ORG, "GH_TOKEN": "tok-not-a-real-token",
            "REPO_GH_TOKEN": "tok-repo-not-a-real-token",
            "FAIL_REPO": fail_repo, "STALE_READBACK": "1" if stale_readback else "",
            "HIDE_AFTER_WRITE": "1" if hide_after_write else "", "READBACK_LAG": str(readback_lag),
            "DENY_SECRET_READ": "1" if deny_secret_read else "",
            "GITHUB_REPOSITORY_OWNER": ORG, "GITHUB_OUTPUT": str(d / "out"), "GITHUB_STEP_SUMMARY": str(d / "summary"),
        })
        out, rc = "", 0
        for body in bodies:
            p = subprocess.run(["bash", "-eo", "pipefail", "-c", body], cwd=str(d), env=env,
                               capture_output=True, text=True)
            out += p.stdout + p.stderr
            if p.returncode != 0:
                rc = p.returncode
                break
        summary = d / "summary"
        if summary.exists():
            out += summary.read_text()
        result = {
            "rc": rc, "out": out,
            "calls": (stub / "calls.log").read_text().splitlines(),
            "stdin": (stub / "stdin.log").read_text(),
            "stdin_files": {f.name: f.read_bytes() for f in stub.glob("stdin-*.bin")},
            "tokens": (stub / "tokens.log").read_text().splitlines(),
            "sleeps": (stub / "sleeps.log").read_text().splitlines(),
            "github_output": (d / "out").read_text() if (d / "out").exists() else "",
        }
    # An HTTP error body used as data would show up here.
    assert '"message"' not in out, "an API error body reached the output: %s" % out[-300:]
    return result


def run_steps(*args, **kwargs):
    r = run_steps_full(*args, **kwargs)
    return r["rc"], r["out"], r["calls"], r["stdin"]


def secret_sets(calls):
    return [c for c in calls if c.startswith("secret set")]


def writes_to_envs(calls):
    """Any API call that is not a plain GET (create/modify an environment, branch policy...)."""
    bad = []
    for c in calls:
        if c.startswith("api") and any(m in c.split() for m in ("PUT", "POST", "DELETE", "PATCH")):
            bad.append(c)
    return bad


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def workflow_declares_the_documented_inputs_and_secrets():
    assert WORKFLOW.is_file(), "%s does not exist" % WORKFLOW.name
    doc = yaml.safe_load(WORKFLOW.read_text())
    on = doc.get("on", doc.get(True))
    call = on["workflow_call"]
    ins, secs = call["inputs"], call["secrets"]
    for k in ("mapping_file", "environment", "client_id", "dry_run", "only"):
        assert k in ins, "missing input %s" % k
    assert ins["dry_run"]["default"] is True, "dry_run must default to true"
    assert ins["mapping_file"]["default"] == ".github/distribute-env-secrets.yaml"
    assert ins["environment"]["default"] == "repo-admin"
    assert "app_id" not in ins, "app_id was renamed to client_id in v6"
    assert ins["client_id"].get("required") is not True, "client_id must be optional (token mode)"
    assert "sources_json" in secs and secs["sources_json"].get("required") is True, "secret sources_json missing/not required"
    for k in ("app_key", "github-token"):
        assert k in secs and secs[k].get("required") is not True, "secret %s missing or required (must be optional)" % k
    assert doc["jobs"][JOB]["environment"] == "${{ inputs.environment }}"


@case
def happy_path_writes_each_secret_with_value_on_stdin_only():
    rc, out, calls, stdin = run_steps()
    assert rc == 0, "rc=%d out=%s" % (rc, out[-300:])
    sets = secret_sets(calls)
    assert len(sets) == 2, sets
    for c in sets:
        assert "--env prod" in c and "--repo %s/api" % ORG in c, c
        assert SECRET_VALUE not in c and OTHER_VALUE not in c, "value in argv: %s" % c
    assert any("secret set R2_ACCESS_KEY_ID" in c for c in sets), sets
    assert SECRET_VALUE in stdin and OTHER_VALUE in stdin, "values did not arrive on stdin"
    assert SECRET_VALUE not in out and OTHER_VALUE not in out, "value leaked into output"


@case
def empty_source_value_is_refused_and_nothing_is_written():
    src = dict(SOURCES, R2_SECRET_ACCESS_KEY="")
    rc, out, calls, _ = run_steps(sources=src)
    assert rc != 0, "an empty source must fail the run"
    assert secret_sets(calls) == [], "secrets written despite an empty source: %s" % secret_sets(calls)
    assert "R2_SECRET_ACCESS_KEY" in out, "the empty source is not named: %s" % out[-300:]


@case
def m9_placeholder_source_values_are_refused_and_nothing_is_written():
    for bad in ("changeme", "-", "TODO", "xxxx", "<your-key>", "${KEY}", "  Change_Me "):
        src = dict(SOURCES, R2_SECRET_ACCESS_KEY=bad)
        rc, out, calls, _ = run_steps(sources=src)
        assert rc != 0 and secret_sets(calls) == [], "placeholder %r accepted: %s" % (bad, out[-200:])
        assert "R2_SECRET_ACCESS_KEY" in out and (len(bad.strip()) < 4 or bad.strip() not in out.replace("R2_SECRET_ACCESS_KEY", "")), \
            "source not named / value echoed for %r: %s" % (bad, out[-300:])


@case
def m9_a_failed_write_reports_which_targets_were_already_written():
    rc, out, calls, _ = run_steps(sources=SOURCES, existing=("api/prod",), dry_run="false",
                                  fail_on="R2_SECRET_ACCESS_KEY")
    assert rc != 0, "a failing second write must fail the run"
    assert "R2_ACCESS_KEY_ID" in out and "already written" in out, out[-400:]


@case
def missing_environment_fails_and_is_never_created():
    rc, out, calls, _ = run_steps(existing=())
    assert rc != 0, "a 404 environment must fail the run"
    assert "missing environment api/prod" in out, out[-300:]
    assert secret_sets(calls) == [], secret_sets(calls)
    assert writes_to_envs(calls) == [], "environment write attempted: %s" % writes_to_envs(calls)


@case
def one_missing_environment_among_several_writes_no_secret():
    m = {"distribute": MAPPING["distribute"] + [
        {"source": "R2_ACCESS_KEY_ID", "repo": "api", "environment": "stage", "name": "R2_ACCESS_KEY_ID"}]}
    rc, out, calls, _ = run_steps(mapping=m, existing=("api/prod",))
    assert rc != 0 and "missing environment api/stage" in out, out[-300:]
    assert secret_sets(calls) == [], "partial distribution: %s" % secret_sets(calls)


@case
def dry_run_writes_nothing_and_prints_names_not_values():
    rc, out, calls, stdin = run_steps(dry_run="true")
    assert rc == 0, "rc=%d out=%s" % (rc, out[-300:])
    assert secret_sets(calls) == [], secret_sets(calls)
    assert writes_to_envs(calls) == [], writes_to_envs(calls)
    assert stdin.strip() == "", "stdin was written in dry run"
    assert "R2_ACCESS_KEY_ID" in out, "dry run does not print the planned names"
    assert SECRET_VALUE not in out and OTHER_VALUE not in out, "value leaked into output"


@case
def dry_run_still_fails_on_a_missing_environment():
    rc, out, calls, _ = run_steps(dry_run="true", existing=())
    assert rc != 0 and "missing environment api/prod" in out, out[-300:]


@case
def zero_targets_in_the_mapping_fails():
    rc, out, calls, _ = run_steps(mapping={"distribute": []})
    assert rc != 0, "zero targets must fail, not pass"
    assert secret_sets(calls) == []


@case
def only_filter_matching_nothing_fails_as_zero_targets():
    rc, out, calls, _ = run_steps(only="NO_SUCH_SOURCE")
    assert rc != 0, "a filter that leaves zero targets must fail"
    assert secret_sets(calls) == []


@case
def only_filter_distributes_just_that_source():
    rc, out, calls, _ = run_steps(only="R2_ACCESS_KEY_ID")
    assert rc == 0, "rc=%d out=%s" % (rc, out[-300:])
    sets = secret_sets(calls)
    assert len(sets) == 1 and "R2_ACCESS_KEY_ID" in sets[0], sets


@case
def duplicate_repo_environment_name_triple_refuses_the_whole_run():
    m = {"distribute": MAPPING["distribute"] + [
        {"source": "UNRELATED", "repo": "api", "environment": "prod", "name": "R2_ACCESS_KEY_ID"}]}
    rc, out, calls, _ = run_steps(mapping=m)
    assert rc != 0, "a duplicate repo/environment/name must refuse the run"
    assert secret_sets(calls) == [], secret_sets(calls)


@case
def source_absent_from_sources_json_is_refused_like_an_empty_one():
    src = {k: v for k, v in SOURCES.items() if k != "R2_SECRET_ACCESS_KEY"}
    rc, out, calls, _ = run_steps(sources=src)
    assert rc != 0, "a source the caller did not pass must fail"
    assert secret_sets(calls) == []


# Pins of today's behaviour for an Environment-only mapping: exact calls, exact output.

WOULD_CALLS = ["api repos/Example-Org/api/environments/prod"] * 2
WRITE_CALLS = ["secret set R2_ACCESS_KEY_ID --env prod --repo Example-Org/api",
               "secret set R2_SECRET_ACCESS_KEY --env prod --repo Example-Org/api"]
VALIDATED = "validated 2 target(s) in 1 repo(s)\n"
HEADER_REAL = "### distribute-env-secrets\nExamined 2 target(s); dry_run=false. Names only, no values.\n"
HEADER_DRY = "### distribute-env-secrets\nExamined 2 target(s); dry_run=true. Names only, no values.\n"


@case
def g1_environment_only_mapping_makes_exactly_todays_calls():
    calls = run_steps_full()["calls"]
    assert calls == WOULD_CALLS + WRITE_CALLS, calls
    calls = run_steps_full(dry_run="true")["calls"]
    assert calls == WOULD_CALLS, calls


@case
def g2_environment_only_mapping_prints_exactly_todays_output():
    out = run_steps_full(dry_run="false")["out"]
    assert out == (VALIDATED
                   + "set R2_ACCESS_KEY_ID in Example-Org/api environment prod\n"
                   + "set R2_SECRET_ACCESS_KEY in Example-Org/api environment prod\n"
                   + "examined 2 target(s)\n" + HEADER_REAL
                   + "- set `R2_ACCESS_KEY_ID` in `api` / `prod`\n"
                   + "- set `R2_SECRET_ACCESS_KEY` in `api` / `prod`\n"), repr(out)
    out = run_steps_full(dry_run="true")["out"]
    assert out == (VALIDATED
                   + "would set R2_ACCESS_KEY_ID in Example-Org/api environment prod (from R2_ACCESS_KEY_ID)\n"
                   + "would set R2_SECRET_ACCESS_KEY in Example-Org/api environment prod (from R2_SECRET_ACCESS_KEY)\n"
                   + "examined 2 target(s)\n" + HEADER_DRY
                   + "- would set `R2_ACCESS_KEY_ID` in `api` / `prod`\n"
                   + "- would set `R2_SECRET_ACCESS_KEY` in `api` / `prod`\n"), repr(out)


@case
def g3_missing_environment_prints_exactly_todays_output():
    r = run_steps_full(existing=())
    assert r["rc"] == 1, r["rc"]
    assert r["out"] == VALIDATED + "::error::missing environment api/prod; run repos-environments first\n", repr(r["out"])
    assert r["calls"] == WOULD_CALLS, r["calls"]


@case
def g4_failed_write_prints_exactly_todays_output():
    r = run_steps_full(fail_on="R2_SECRET_ACCESS_KEY")
    assert r["rc"] == 1, r["rc"]
    assert r["out"] == (VALIDATED
                        + "set R2_ACCESS_KEY_ID in Example-Org/api environment prod\n"
                        + "::error::run failed part-way; already written (names only): api/prod/R2_ACCESS_KEY_ID\n"
                        + "gh: HTTP 500\n" + HEADER_REAL
                        + "- set `R2_ACCESS_KEY_ID` in `api` / `prod`\n"), repr(r["out"])


@case
def g5_unmatched_only_prints_exactly_todays_output():
    r = run_steps_full(only="NO_SUCH_SOURCE")
    assert r["rc"] == 1, r["rc"]
    assert r["out"] == "::error::zero targets examined (mapping has 2 entries, only='NO_SUCH_SOURCE')\n", repr(r["out"])
    assert r["calls"] == [], r["calls"]


@case
def row_without_environment_and_without_scope_keeps_todays_refusal():
    m = {"distribute": [{"source": "R2_ACCESS_KEY_ID", "repo": "api", "name": "R2_ACCESS_KEY_ID"}]}
    r = run_steps_full(mapping=m)
    assert r["rc"] == 1, "rc=%d out=%s" % (r["rc"], r["out"][-300:])
    assert "entry 0 must have exactly non-empty string keys source, repo, environment, name" in r["out"], r["out"][-300:]


@case
def environment_only_failure_prints_no_not_written_line():
    r = run_steps_full(fail_on="R2_SECRET_ACCESS_KEY")
    assert r["rc"] == 1, "rc=%d out=%s" % (r["rc"], r["out"][-300:])
    assert "already written" in r["out"] and "not written" not in r["out"], r["out"][-300:]


def main():
    failed = 0
    for fn in CASES:
        try:
            fn()
            print("ok   %s" % fn.__name__)
        except AssertionError as e:
            failed += 1
            print("FAIL %s: %s" % (fn.__name__, str(e)[:300]))
        except Exception as e:
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(e).__name__, str(e)[:300]))
    print("%d cases run, %d failed" % (len(CASES), failed))
    return 1 if failed or not CASES else 0


if __name__ == "__main__":
    sys.exit(main())
