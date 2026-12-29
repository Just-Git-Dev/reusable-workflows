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

import base64
import hashlib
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
  [ -z "$READBACK_UNREADABLE" ] || touch "$f.unreadable"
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
      if [ "$NET_FAIL" = "secret" ] || [ -f "$STUB_DIR/state/$repo/$name.unreadable" ]; then
        echo "Get \"https://api.github.com/$path\": dial tcp: lookup api.github.com: no such host" >&2; exit 1
      fi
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
      if [ "$NET_FAIL" = "repo" ]; then
        echo "Get \"https://api.github.com/$path\": dial tcp: lookup api.github.com: no such host" >&2; exit 1
      fi
      if [ -f "$STUB_DIR/repos.txt" ]; then
        state=$(awk -v r="$repo" '$1 == r { print $2 }' "$STUB_DIR/repos.txt")
      else
        state=private
      fi
      case "$state" in
        private) answer '{"private":true,"archived":false}' ;;
        public) answer '{"private":false,"archived":false}' ;;
        archived) answer '{"private":true,"archived":true}' ;;
        error) fail 500 "Server Error" ;;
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
                   fail_on="", only_repo="", source_value="", repo_state=None, already_set=None,
                   stale_readback=False, hide_after_write=False, readback_lag=0, deny_secret_read=False,
                   fail_repo="", net_fail="", readback_unreadable=False):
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
        for key, updated_at in (already_set or {}).items():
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
            "NET_FAIL": net_fail, "READBACK_UNREADABLE": "1" if readback_unreadable else "",
            "GITHUB_REPOSITORY_OWNER": ORG, "GITHUB_OUTPUT": str(d / "out"), "GITHUB_STEP_SUMMARY": str(d / "summary"),
        })
        out, rc = "", 0
        for body in bodies:
            p = subprocess.run(["bash", "-eo", "pipefail", "-c", body], cwd=str(d), env=env,
                               capture_output=True)
            # Not text mode: universal newlines would hide a CR left on a mask line.
            out += p.stdout.decode() + p.stderr.decode()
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


# Repository rows: fixtures.


def repo_row(repo, name="LIB_READER_KEY", source="LIB_READER_KEY", **extra):
    return dict({"source": source, "repo": repo, "scope": "repository", "name": name}, **extra)


def mapping_of(*rows):
    return {"distribute": list(rows)}


REPO_MAPPING = mapping_of(*[repo_row(r) for r in ("service-a", "service-b", "service-c")])
MIXED_MAPPING = mapping_of(*(MAPPING["distribute"] + REPO_MAPPING["distribute"]))


def fake_key():
    """A PEM-shaped value built at run time: no key material is committed."""
    block, data = b"not-a-key", b""
    while len(data) < 1200:
        block = hashlib.sha256(block).digest()
        data += block
    body = base64.b64encode(data[:1200]).decode()
    lines = ["-----BEGIN " + "RSA PRIVATE" + " KEY-----"]
    lines += [body[i:i + 64] for i in range(0, len(body), 64)]
    lines.append("-----END " + "RSA PRIVATE" + " KEY-----")
    return "\n".join(lines) + "\n"


FAKE_KEY = fake_key()
REPO_SOURCES = dict(SOURCES, LIB_READER_KEY=FAKE_KEY)
OLD_TS = "2025-06-01T10:00:00Z"
NEW_TS = "2026-01-02T00:00:00Z"


def lines_starting(out, prefix):
    return [line for line in out.splitlines() if line.startswith(prefix)]


def refused(mapping, text, **kwargs):
    """The mapping is refused in validation: rc 1, the text, and gh never called."""
    r = run_steps_full(mapping=mapping, sources=kwargs.pop("sources", REPO_SOURCES), **kwargs)
    assert r["rc"] == 1 and text in r["out"], "expected %r: rc=%d out=%s" % (text, r["rc"], r["out"][-250:])
    assert r["calls"] == [], r["calls"]
    return r


def planned(mapping=REPO_MAPPING, sources=REPO_SOURCES, **kwargs):
    kwargs.setdefault("dry_run", "true")
    r = run_steps_full(mapping=mapping, sources=sources, **kwargs)
    assert r["rc"] == 0, "rc=%d out=%s" % (r["rc"], r["out"][-300:])
    return r


def workflow_doc():
    return yaml.safe_load(WORKFLOW.read_text())


# Validation, the contract and source_value.


@case
def workflow_declares_only_repo_and_source_value():
    doc = workflow_doc()
    call = doc.get("on", doc.get(True))["workflow_call"]
    ins, secs = call["inputs"], call["secrets"]
    assert "only_repo" in ins, "missing input only_repo"
    assert ins["only_repo"]["type"] == "string" and ins["only_repo"]["default"] == ""
    assert ins["only_repo"].get("required") is not True
    assert set(secs) == {"app_key", "github-token", "sources_json", "source_value"}, sorted(secs)
    assert secs["source_value"].get("required") is not True
    assert secs["sources_json"].get("required") is True


@case
def two_mints_each_narrowed_to_its_kind():
    steps = workflow_doc()["jobs"][JOB]["steps"]
    by_id = {s["id"]: s for s in steps if "id" in s}
    assert "token_repo" in by_id, "no step with id token_repo"
    env_mint, repo_mint = by_id["token"], by_id["token_repo"]
    assert steps.index(repo_mint) == steps.index(env_mint) + 1
    assert repo_mint["name"] == "Mint App token for repository secrets"
    assert repo_mint["uses"] == env_mint["uses"]
    common = {"client-id": "${{ inputs.client_id }}", "private-key": "${{ secrets.app_key }}",
              "owner": "${{ github.repository_owner }}", "permission-metadata": "read"}
    for step, output, permissions in (
            (env_mint, "repos", {"permission-environments": "write", "permission-actions": "read"}),
            (repo_mint, "repository_repos",
             {"permission-secrets": "${{ inputs.dry_run && 'read' || 'write' }}"})):
        cond = "${{inputs.client_id!=''&&steps.validate.outputs.%s!=''}}" % output
        assert "".join(step["if"].split()) == cond, step["if"]
        want = dict(common, repositories="${{ steps.validate.outputs.%s }}" % output, **permissions)
        assert step["with"] == want, step["with"]
    envs = {s["name"]: s.get("env", {}) for s in steps}
    assert envs["Distribute secrets"].get("REPO_GH_TOKEN") == \
        "${{ steps.token_repo.outputs.token || secrets.github-token }}"
    assert envs["Validate mapping"].get("ONLY_REPO") == "${{ inputs.only_repo }}"
    for name in ("Validate mapping", "Distribute secrets"):
        assert envs[name].get("SOURCE_VALUE") == "${{ secrets.source_value }}", name


@case
def repository_row_is_accepted_and_planned():
    r = planned()
    assert secret_sets(r["calls"]) == [], r["calls"]
    for repo in ("service-a", "service-b", "service-c"):
        line = "would create LIB_READER_KEY in %s/%s as a repository secret (from LIB_READER_KEY)" % (ORG, repo)
        assert r["out"].splitlines().count(line) == 1, r["out"][-400:]
    assert not [c for c in r["calls"] if "--env" in c or "environments" in c], r["calls"]


@case
def row_with_scope_and_environment_is_refused():
    refused(mapping_of(repo_row("service-a", environment="prod")),
            "entry 0 names both scope and environment: a repository secret has no environment, remove one")


@case
def scope_other_than_repository_is_refused():
    for scope in ("environment", "repo", "Repository"):
        refused(mapping_of(dict(repo_row("service-a"), scope=scope)),
                'entry 0: scope must be "repository" (for an Environment secret, drop scope and name the environment)')


@case
def repository_row_with_wrong_keys_is_refused():
    no_name = repo_row("service-a")
    del no_name["name"]
    for row in (repo_row("service-a", visibility="all"), no_name, dict(repo_row("service-a"), name=5),
                dict(repo_row("service-a"), source="")):
        refused(mapping_of(row),
                "entry 0 with scope: repository must have exactly non-empty string keys source, repo, scope, name")


@case
def invalid_repository_secret_names_are_refused():
    for name in ("GITHUB_KEY", "github_key", "1KEY", "LIB-KEY", "LIB KEY", "LIB_KEY\n"):
        refused(mapping_of(repo_row("service-a", name=name)),
                "entry 0: %r is not a valid repository secret name" % name)
    for name in ("_KEY", "lib_key"):
        planned(mapping_of(repo_row("service-a", name=name)))


@case
def repo_outside_this_organisation_is_refused():
    for repo in ("other-org/service-a", "service a", "service-a\n", ".", ".."):
        refused(mapping_of(repo_row(repo)),
                "entry 0: repo %r must be a bare repository name in this organisation" % repo)


@case
def duplicate_repository_secret_ignores_case():
    r = refused(mapping_of(repo_row("service-a"), repo_row("Service-A", name="lib_reader_key")),
                "duplicate repository secret: Service-A/lib_reader_key")
    assert "validated" not in r["out"], r["out"]


@case
def same_name_in_both_kinds_warns_and_continues():
    env_row = MAPPING["distribute"][0]
    r = planned(mapping_of(env_row, repo_row("api", name="R2_ACCESS_KEY_ID")))
    warning = ("::warning::api: R2_ACCESS_KEY_ID is written as a repository secret and as a secret of "
               "Environment prod; jobs that name prod read the Environment one")
    assert r["out"].splitlines().count(warning) == 1, r["out"][-400:]


@case
def only_repo_filters_both_kinds():
    r = planned(MIXED_MAPPING, only_repo="service-b")
    created = lines_starting(r["out"], "would create")
    assert len(created) == 1 and "/service-b " in created[0], created
    assert not lines_starting(r["out"], "would set"), r["out"][-300:]
    assert not [c for c in r["calls"] if "/api/" in c], r["calls"]
    refused(MIXED_MAPPING, "zero targets examined (mapping has 5 entries, only='R2_ACCESS_KEY_ID', "
            "only_repo='service-b')", only_repo="service-b", only="R2_ACCESS_KEY_ID", dry_run="true")


@case
def only_still_filters_by_source_across_kinds():
    r = planned(MIXED_MAPPING, only="LIB_READER_KEY")
    assert len(lines_starting(r["out"], "would create")) == 3, r["out"][-400:]
    assert not lines_starting(r["out"], "would set"), r["out"][-300:]


@case
def validate_outputs_split_repos_by_kind():
    three = "service-a\nservice-b\nservice-c"
    for mapping, env_repos, repo_repos in ((MIXED_MAPPING, "api", three), (REPO_MAPPING, "", three),
                                           (MAPPING, "api", "")):
        got = planned(mapping)["github_output"]
        want = "repos<<EOF\n%s\nEOF\nrepository_repos<<EOF\n%s\nEOF\n" % (env_repos, repo_repos)
        assert got == want, repr(got)


@case
def mixed_mapping_with_a_missing_environment_writes_nothing():
    r = run_steps_full(mapping=MIXED_MAPPING, sources=REPO_SOURCES, existing=())
    assert r["rc"] == 1 and "missing environment api/prod" in r["out"], r["out"][-300:]
    assert secret_sets(r["calls"]) == [], r["calls"]


@case
def source_value_is_accepted_for_the_one_selected_source():
    r = planned(sources={}, source_value=FAKE_KEY)
    assert len(lines_starting(r["out"], "would create")) == 3, r["out"][-400:]
    r = planned(MAPPING, sources={}, only="R2_ACCESS_KEY_ID", source_value=SECRET_VALUE, dry_run="false")
    assert secret_sets(r["calls"]) == ["secret set R2_ACCESS_KEY_ID --env prod --repo %s/api" % ORG], r["calls"]
    assert SECRET_VALUE in r["stdin"] and SECRET_VALUE not in r["out"], r["out"][-300:]


@case
def source_value_together_with_sources_json_is_refused():
    r = refused(REPO_MAPPING, "::error::pass source_value or sources_json, not both", source_value=FAKE_KEY)
    assert not [line for line in FAKE_KEY.splitlines() if line in r["out"]], "value printed"


@case
def source_value_with_two_selected_sources_is_refused():
    refused(MIXED_MAPPING, "source_value needs exactly one source, got: LIB_READER_KEY, R2_ACCESS_KEY_ID, "
            "R2_SECRET_ACCESS_KEY", sources={}, source_value="x-VALUE-1234567")
    planned(MIXED_MAPPING, sources={}, source_value="x-VALUE-1234567", only="LIB_READER_KEY")


@case
def empty_or_placeholder_source_value_is_refused_like_any_source():
    refused(REPO_MAPPING, "empty or absent source value(s), nothing written: LIB_READER_KEY",
            sources={}, source_value="")
    refused(REPO_MAPPING, "placeholder source value(s), nothing written: LIB_READER_KEY",
            sources={}, source_value="changeme")


# Pass 1: every repository target is checked before any write.

P1 = "::error::missing or unreachable repository %s: the token cannot see it (does it exist, is the App installed on it?)"
P2 = ("::error::public repository %s: a repository secret is refused there; "
      "see docs/distribute-env-secrets.md#repository-secrets")
P3 = "::error::archived repository %s: its secrets cannot be written"


def repo_states(**states):
    """service-a, -b and -c, private unless named; None leaves the repo out (the stub answers 404)."""
    repos = dict({"a": "private", "b": "private", "c": "private"}, **states)
    return {"service-" + k: v for k, v in repos.items() if v is not None}


def stopped(text, mapping=REPO_MAPPING, **kwargs):
    r = run_steps_full(mapping=mapping, sources=REPO_SOURCES, **kwargs)
    assert r["rc"] == 1 and text in r["out"], "expected %r: rc=%d out=%s" % (text, r["rc"], r["out"][-300:])
    assert secret_sets(r["calls"]) == [], r["calls"]
    return r


@case
def missing_repository_is_listed_and_nothing_is_written():
    stopped(P1 % "service-b", repo_state=repo_states(b=None))


@case
def public_repository_is_refused_before_any_write():
    for dry_run in ("false", "true"):
        stopped(P2 % "service-b", repo_state=repo_states(b="public"), dry_run=dry_run)


@case
def archived_repository_is_refused_before_any_write():
    stopped(P3 % "service-c", repo_state=repo_states(c="archived"))


@case
def several_bad_repositories_are_all_listed():
    r = stopped(P2 % "service-a", repo_state=repo_states(a="public", b=None, c="archived"))
    for line in (P2 % "service-a", P1 % "service-b", P3 % "service-c"):
        assert r["out"].splitlines().count(line) == 1, r["out"][-500:]


@case
def secret_call_is_skipped_for_a_repo_that_failed_its_check():
    r = run_steps_full(mapping=REPO_MAPPING, sources=REPO_SOURCES, dry_run="true",
                       repo_state=repo_states(b=None, c="public"))
    calls = r["calls"]
    assert not [c for c in calls if "service-b/actions/secrets" in c or "service-c/actions/secrets" in c], calls
    assert len([c for c in calls if "service-a/actions/secrets/LIB_READER_KEY" in c]) == 1, calls


@case
def unreadable_repository_secret_stops_the_run():
    stopped("cannot read repository secret service-a/LIB_READER_KEY", deny_secret_read=True)


@case
def mixed_mapping_with_a_public_repository_writes_nothing():
    stopped(P2 % "service-a", mapping=MIXED_MAPPING, repo_state=repo_states(a="public"))


# Pass 2: write, mask and read back.

REPO_TOKEN = "tok-repo-not-a-real-token "
CLOSING = ("Repository secrets: the read-back checked each name and its updated_at only. GitHub never returns a "
           "value, so the value is proven only by a job in the target repo that uses it. Environment secrets of "
           "the same name in the target repos were not checked.")
SERVICES = ("service-a", "service-b", "service-c")
HAS_OLD = {"service-a/LIB_READER_KEY": OLD_TS}
READ_A = "api repos/%s/service-a/actions/secrets/LIB_READER_KEY" % ORG


def repo_set(repo):
    return "secret set LIB_READER_KEY --app actions --repo %s/%s" % (ORG, repo)


def written(mapping=REPO_MAPPING, sources=REPO_SOURCES, **kwargs):
    r = run_steps_full(mapping=mapping, sources=sources, **kwargs)
    assert r["rc"] == 0, "rc=%d out=%s" % (r["rc"], r["out"][-300:])
    return r


def key_lines():
    return [line for line in FAKE_KEY.splitlines() if len(line) >= 4]


def assert_masked(out):
    lines = out.splitlines()
    for line in key_lines():
        assert "::add-mask::" + line in lines, "line not masked"
    rest = "\n".join(x for x in lines if not x.startswith("::add-mask::"))
    assert not [line for line in key_lines() if line in rest], "value printed"
    masks = [i for i, x in enumerate(lines) if x.startswith("::add-mask::")]
    first = min(i for i, x in enumerate(lines) if x.startswith(("would ", "set ")))
    assert max(masks) < first, "a mask comes after the first planned or written target"


def reads_after_each_write(calls):
    """Per repository write, how many secret reads of the same repo follow it directly."""
    counts = []
    for i, call in enumerate(calls):
        if call.startswith("secret set"):
            repo = call.split()[-1]
            read = "api repos/%s/actions/secrets/LIB_READER_KEY" % repo
            n = 0
            while i + 1 + n < len(calls) and calls[i + 1 + n].startswith(read):
                n += 1
            counts.append(n)
    return counts


@case
def dry_run_shows_create_or_overwrite_with_the_old_date():
    r = planned(already_set=HAS_OLD)
    out = r["out"].splitlines()
    assert ("would overwrite LIB_READER_KEY in %s/service-a as a repository secret, last updated %s "
            "(from LIB_READER_KEY)" % (ORG, OLD_TS)) in out, r["out"][-500:]
    assert "- would overwrite `LIB_READER_KEY` in `service-a` (repository secret, last updated %s)" % OLD_TS in out
    for repo in ("service-b", "service-c"):
        assert "would create LIB_READER_KEY in %s/%s as a repository secret (from LIB_READER_KEY)" % (ORG, repo) in out
        assert "- would create `LIB_READER_KEY` in `%s` (repository secret)" % repo in out
    assert secret_sets(r["calls"]) == [], r["calls"]


@case
def repository_secret_is_written_without_env_and_read_back():
    r = written(already_set=HAS_OLD)
    assert secret_sets(r["calls"]) == [repo_set(x) for x in SERVICES], r["calls"]
    assert reads_after_each_write(r["calls"]) == [1, 1, 1], r["calls"]
    assert r["sleeps"] == [], r["sleeps"]
    out = r["out"].splitlines()
    for repo, how in (("service-a", "overwritten"), ("service-b", "created"), ("service-c", "created")):
        assert "set LIB_READER_KEY in %s/%s as a repository secret (%s, updated_at %s)" % (ORG, repo, how, NEW_TS) in out
        assert "- set `LIB_READER_KEY` in `%s` (repository secret, %s, updated_at %s)" % (repo, how, NEW_TS) in out


@case
def multi_line_value_reaches_gh_byte_for_byte_on_stdin_only():
    r = written()
    for repo in SERVICES:
        assert r["stdin_files"].get("stdin-%s-LIB_READER_KEY.bin" % repo) == FAKE_KEY.encode(), repo
    assert not [c for c in r["calls"] for line in FAKE_KEY.splitlines() if line in c], "value in argv"


@case
def every_line_of_a_repository_source_is_masked_and_never_printed():
    for dry_run in ("false", "true"):
        assert_masked(written(dry_run=dry_run)["out"])


@case
def source_value_is_what_gets_written_and_masked():
    r = written(sources={}, source_value=FAKE_KEY)
    assert r["stdin_files"] == {"stdin-%s-LIB_READER_KEY.bin" % x: FAKE_KEY.encode() for x in SERVICES}
    assert_masked(r["out"])


def part_way(r, text):
    assert r["rc"] == 1 and text in r["out"], "expected %r: rc=%d out=%s" % (text, r["rc"], r["out"][-500:])
    assert "already written (names only): service-a/(repository)/LIB_READER_KEY" in r["out"], r["out"][-500:]
    assert ("not written (names only): service-b/(repository)/LIB_READER_KEY "
            "service-c/(repository)/LIB_READER_KEY") in r["out"], r["out"][-500:]


@case
def read_back_with_an_unmoved_date_fails_after_five_reads():
    r = run_steps_full(mapping=REPO_MAPPING, sources=REPO_SOURCES, already_set=HAS_OLD, stale_readback=True)
    part_way(r, "::error::read-back failed for service-a/LIB_READER_KEY: updated_at did not move (%s)" % OLD_TS)
    assert secret_sets(r["calls"]) == [repo_set("service-a")], r["calls"]
    assert reads_after_each_write(r["calls"]) == [5], r["calls"]
    assert r["sleeps"] == ["3"] * 4, r["sleeps"]


@case
def read_back_that_finds_no_secret_fails_after_five_reads():
    r = run_steps_full(mapping=REPO_MAPPING, sources=REPO_SOURCES, hide_after_write=True)
    part_way(r, "::error::read-back failed for service-a/LIB_READER_KEY: the secret is not visible after the write")
    assert secret_sets(r["calls"]) == [repo_set("service-a")], r["calls"]
    assert reads_after_each_write(r["calls"]) == [5], r["calls"]
    assert len(r["sleeps"]) == 4, r["sleeps"]


@case
def read_back_retries_until_the_date_moves():
    r = written(readback_lag=2)
    assert reads_after_each_write(r["calls"]) == [3, 3, 3], r["calls"]
    assert r["sleeps"] == ["3"] * 6, r["sleeps"]


@case
def a_failed_write_lists_written_and_not_written_targets():
    r = run_steps_full(mapping=REPO_MAPPING, sources=REPO_SOURCES, fail_repo="service-b")
    part_way(r, "gh: HTTP 500")
    assert secret_sets(r["calls"]) == [repo_set("service-a"), repo_set("service-b")], r["calls"]


@case
def rerun_after_a_partial_failure_completes():
    r = written(already_set={"service-a/LIB_READER_KEY": "2026-01-01T00:00:00Z"})
    assert len(secret_sets(r["calls"])) == 3, r["calls"]
    for repo, how in (("service-a", "overwritten"), ("service-b", "created"), ("service-c", "created")):
        assert "/%s as a repository secret (%s," % (repo, how) in r["out"], r["out"][-500:]


@case
def summary_states_what_the_read_back_proves():
    assert written()["out"].splitlines().count(CLOSING) == 1


@case
def each_kind_uses_its_own_token():
    r = written(MIXED_MAPPING)
    service = [x for x in r["tokens"] if "service-" in x]
    api = [x for x in r["tokens"] if "%s/api" % ORG in x]
    assert len(secret_sets(r["calls"])) == 5 and service and api, r["tokens"]
    assert all(x.startswith(REPO_TOKEN) for x in service), service
    assert all(x.startswith("tok-not-a-real-token ") for x in api), api


@case
def mixed_mapping_writes_both_kinds_in_file_order():
    r = written(MIXED_MAPPING)
    env_sets = ["secret set %s --env prod --repo %s/api" % (x["name"], ORG) for x in MAPPING["distribute"]]
    assert secret_sets(r["calls"]) == env_sets + [repo_set(x) for x in SERVICES], r["calls"]
    assert "examined 5 target(s)" in r["out"], r["out"][-300:]
    r = written(MIXED_MAPPING, only_repo="service-b")
    assert secret_sets(r["calls"]) == [repo_set("service-b")], r["calls"]
    assert not [c for c in r["calls"] if "service-a" in c or "service-c" in c or "/api/" in c], r["calls"]
    sets = secret_sets(written(MIXED_MAPPING, only="LIB_READER_KEY")["calls"])
    assert len(sets) == 3 and not [c for c in sets if "--env" in c], sets


# Errors that are not a 404, blank sources, and masking edges.

UNREADABLE_REPO = "svc-404"
UNREADABLE_MAPPING = mapping_of(repo_row(UNREADABLE_REPO))
UNREADABLE_SET = {UNREADABLE_REPO + "/LIB_READER_KEY": OLD_TS}


@case
def a_network_error_on_a_repo_named_like_a_404_is_not_a_missing_repository():
    r = stopped("::error::cannot read repository svc-404: ", mapping=UNREADABLE_MAPPING,
                repo_state={UNREADABLE_REPO: "private"}, already_set=UNREADABLE_SET, net_fail="repo")
    assert "missing or unreachable" not in r["out"], r["out"][-300:]


@case
def a_network_error_is_not_read_as_an_absent_secret():
    stopped("::error::cannot read repository secret svc-404/LIB_READER_KEY: ", mapping=UNREADABLE_MAPPING,
            repo_state={UNREADABLE_REPO: "private"}, already_set=UNREADABLE_SET, net_fail="secret")


@case
def a_server_error_on_the_repo_call_stops_the_run():
    stopped("::error::cannot read repository service-b: ", repo_state=repo_states(b="error"))


@case
def a_read_back_that_cannot_read_prints_the_reason():
    r = run_steps_full(mapping=REPO_MAPPING, sources=REPO_SOURCES, readback_unreadable=True)
    part_way(r, "::error::cannot read back service-a/LIB_READER_KEY: Get ")
    assert "no such host" in r["out"] and "not visible" not in r["out"], r["out"][-500:]
    assert reads_after_each_write(r["calls"]) == [5], r["calls"]


@case
def a_blank_source_is_refused_for_a_repository_row():
    for blank in (" ", " \n\t\n"):
        refused(REPO_MAPPING, "empty or absent source value(s), nothing written: LIB_READER_KEY",
                sources={"LIB_READER_KEY": blank})
        refused(REPO_MAPPING, "empty or absent source value(s), nothing written: LIB_READER_KEY",
                sources={}, source_value=blank)


@case
def a_blank_source_for_an_environment_row_behaves_as_before():
    planned(MAPPING, sources=dict(SOURCES, R2_ACCESS_KEY_ID="    "))


@case
def the_last_line_is_masked_when_the_value_has_no_final_newline():
    value = FAKE_KEY.rstrip("\n")
    out = planned(sources={}, source_value=value)["out"]
    assert "::add-mask::" + value.splitlines()[-1] in out.split("\n"), "last line not masked"


@case
def a_carriage_return_is_stripped_before_masking():
    out = planned(sources={}, source_value=FAKE_KEY.replace("\n", "\r\n"))["out"]
    lines = out.split("\n")
    for line in key_lines():
        assert "::add-mask::" + line in lines, "line not masked without its CR"


@case
def the_same_name_warning_ignores_case():
    env_row = dict(MAPPING["distribute"][0], repo="Api", name="r2_Access_key_id")
    r = planned(mapping_of(env_row, repo_row("API", name="R2_access_KEY_id")), existing=("Api/prod",))
    assert len(lines_starting(r["out"], "::warning::Api: r2_Access_key_id is written")) == 1, r["out"][-400:]


@case
def environment_rows_count_as_written_in_a_mixed_run():
    r = run_steps_full(mapping=MIXED_MAPPING, sources=REPO_SOURCES, fail_repo="service-b")
    want = ("::error::not written (names only): service-b/(repository)/LIB_READER_KEY "
            "service-c/(repository)/LIB_READER_KEY")
    assert r["rc"] == 1 and want in r["out"].splitlines(), r["out"][-500:]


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
