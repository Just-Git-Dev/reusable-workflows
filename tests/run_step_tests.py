#!/usr/bin/env python3
"""Self-test for `run:` step bodies that shellcheck can lint but cannot execute.

TODO.md records the gap this closes: actionlint/shellcheck accept a step body
that is wrong at *runtime* (the Summary-step AND-list bug shipped that way), and
nothing in CI ever ran one. This runner extracts a named step's `run:` script
straight out of the workflow YAML and executes it under `bash -eo pipefail`
(GitHub's `shell: bash`) against stubbed commands. There is no copy to drift.

Covered today: promote-image's "Wait for source image" poll — the CI→CD handoff
guard, whose failure mode is either a release that gives up too early or a job
that burns its whole timeout.

Time is faked: `sleep N` advances a clock file and `date +%s` reads it, so the
backoff schedule is asserted exactly and the suite runs instantly.

Usage:  python3 tests/run_step_tests.py
"""

import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from action_steps import job_steps  # noqa: E402
import held as held_marker  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROMOTE = ROOT / ".github" / "workflows" / "promote-image.yml"
CI_NODE = ROOT / ".github" / "workflows" / "ci-node.yml"
CI_GO = ROOT / ".github" / "workflows" / "ci-go.yml"
GAR = ROOT / ".github" / "workflows" / "cleanup-gar-images.yml"
RETIRE = ROOT / ".github" / "workflows" / "retire-gar-packages.yml"
PAGES = ROOT / ".github" / "workflows" / "deploy-cloudflare-pages.yml"
SYNC = ROOT / ".github" / "workflows" / "sync-bundle-key.yml"
KEYPAIR = ROOT / ".github" / "workflows" / "rotate-signing-keypair.yml"
SWEEP = ROOT / ".github" / "workflows" / "cleanup-secret-versions.yml"
REVISIONS = ROOT / ".github" / "workflows" / "cleanup-cloud-run-revisions.yml"
CFWORKER = ROOT / ".github" / "workflows" / "deploy-cloudflare-worker.yml"
CFSERVICE = ROOT / ".github" / "workflows" / "bootstrap-cf-service.yml"
CFDNS = ROOT / ".github" / "workflows" / "bootstrap-cf-dns.yml"
CRUPDATE = ROOT / ".github" / "workflows" / "cloud-run-update.yml"
ALERTS = ROOT / ".github" / "workflows" / "validate-alerts.yml"
BOOTSTRAP = ROOT / ".github" / "workflows" / "bootstrap-alerts.yml"
METRICS = ROOT / ".github" / "workflows" / "verify-metrics-arrival.yml"
CFTOKEN = ROOT / ".github" / "workflows" / "rotate-cloudflare-token.yml"

# The three writers that add a bundle version, and the job each does it in.
WRITERS = [(SYNC, "sync"), (KEYPAIR, "rotate")]
DISABLE_STEP = "Disable superseded bundle version(s)"

FAILURES = []


def extract_step(workflow: Path, job: str, step_name: str) -> str:
    """Return the `run:` body of a named step, as shipped. A wrapper job (sync-bundle-key.yml)
    resolves to its composite action's steps, and a script step to the script body."""
    for step in job_steps(workflow, job):
        if step.get("name") == step_name:
            if "run" not in step:
                raise SystemExit(f"step '{step_name}' has no run: body")
            return step["run"]
    raise SystemExit(f"step '{step_name}' not found in {workflow.name}:{job}")


def run_wait_step(body: str, *, wait_seconds: int, appear_at_attempt: int | None):
    """Execute the poll body with a fake clock and a stubbed gcloud.

    appear_at_attempt: 1-based probe number at which `describe` starts
    succeeding; None = never.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub_dir = tmp / "bin"
        stub_dir.mkdir()
        clock = tmp / "clock"
        clock.write_text("1000000000\n")
        attempts = tmp / "attempts"
        attempts.write_text("")
        sleeps = tmp / "sleeps"
        sleeps.write_text("")

        # `sleep N` advances the fake clock instead of blocking.
        (stub_dir / "sleep").write_text(
            "#!/usr/bin/env bash\n"
            f'echo "$1" >> "{sleeps}"\n'
            f'now=$(cat "{clock}")\n'
            f'echo $(( now + ${{1%%.*}} )) > "{clock}"\n'
        )
        (stub_dir / "date").write_text(
            "#!/usr/bin/env bash\n"
            f'if [ "$1" = "+%s" ]; then cat "{clock}"; else /bin/date "$@"; fi\n'
        )
        appear = "" if appear_at_attempt is None else str(appear_at_attempt)
        (stub_dir / "gcloud").write_text(
            "#!/usr/bin/env bash\n"
            f'echo "$*" >> "{attempts}"\n'
            f'n=$(wc -l < "{attempts}")\n'
            f'appear="{appear}"\n'
            'if [ -n "$appear" ] && [ "$n" -ge "$appear" ]; then exit 0; fi\n'
            "exit 1\n"
        )
        for f in stub_dir.iterdir():
            f.chmod(0o755)

        env = dict(os.environ)
        env["PATH"] = f"{stub_dir}:{env['PATH']}"
        env["SOURCE"] = "us-docker.pkg.dev/p/r/img:deadbeef"
        env["WAIT_SECONDS"] = str(wait_seconds)

        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            env=env, capture_output=True, text=True,
        )
        return {
            "rc": proc.returncode,
            "out": proc.stdout + proc.stderr,
            "attempts": len([l for l in attempts.read_text().splitlines() if l]),
            "sleeps": [int(s) for s in sleeps.read_text().split()],
            "elapsed": int(clock.read_text()) - 1000000000,
        }


def run_retag_step(body: str, *, skip, target_digest, source_digest="sha256:aaa",
                   describe_err=None, dry_run="false", also_latest="false"):
    """Execute the Retag body against a stubbed gcloud that logs every call.

    target_digest: digest `:v1.2.3` currently sits on; None = tag absent (describe
                   fails NOT_FOUND, as the registry answers).
    describe_err:  if set, describing the TARGET fails with this on stderr instead.
    The source always describes successfully as `source_digest`.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        calls = tmp / "calls"
        calls.write_text("")
        base = "us-docker.pkg.dev/p/r/img"
        source = f"{base}:deadbeef"
        if describe_err:
            target_answer = f"  echo {shlex.quote(describe_err)} >&2; exit 1\n"
        elif target_digest is None:
            target_answer = ("  echo 'ERROR: (gcloud.container.images.describe) NOT_FOUND: "
                             "Requested entity was not found.' >&2; exit 1\n")
        else:
            target_answer = f"  echo {shlex.quote(target_digest)}; exit 0\n"
        stub_text = (
            "#!/usr/bin/env bash\n"
            f'echo "$*" >> "{calls}"\n'
            'case "$*" in\n'
            f'  *"describe {source}"*) echo {shlex.quote(source_digest)}; exit 0 ;;\n'
            f'  *"describe {base}:v1.2.3"*)\n'
            + target_answer +
            "  ;;\n"
            "esac\n"
            "exit 0\n")
        (stub / "gcloud").write_text(stub_text)
        (stub / "gcloud").chmod(0o755)
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(BASE=base, SOURCE=source, TARGET_TAG="v1.2.3", ALSO_LATEST=also_latest,
                   DRY_RUN=dry_run, SKIP_EXISTING=skip, GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            env=env, capture_output=True, text=True,
        )
        lines = [l for l in calls.read_text().splitlines() if l]
        return {
            "rc": proc.returncode,
            "out": proc.stdout + proc.stderr,
            "add_tag": [l for l in lines if "add-tag" in l],
            "output": out.read_text(),
        }


def run_badge_push_step(body: str, *, push_mode: str, has_changes: bool = True):
    """Execute the badge Commit + push body against a stubbed git.

    push_mode: 'ok'          push succeeds first time
               'denied'      remote rejects for permissions (read-only token)
               'transient'   first push rejected (non-fast-forward), retry succeeds
               'hard'        both attempts fail for a non-permission reason
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub_dir = tmp / "bin"
        stub_dir.mkdir()
        pushes = tmp / "pushes"
        pushes.write_text("")
        pulls = tmp / "pulls"
        pulls.write_text("")

        git = stub_dir / "git"
        git.write_text(f"""#!/usr/bin/env bash
case "$1" in
  diff)   exit {0 if not has_changes else 1} ;;
  config|add|commit) exit 0 ;;
  pull)   echo x >> {pulls} ; exit 0 ;;
  push)
    echo x >> {pushes}
    n=$(wc -l < {pushes} | tr -d ' ')
    case "{push_mode}" in
      ok)        exit 0 ;;
      denied)    echo "remote: Permission to o/r.git denied to github-actions[bot]" >&2
                 echo "fatal: unable to access: The requested URL returned error: 403" >&2
                 exit 128 ;;
      transient) if [ "$n" -ge 2 ]; then exit 0; fi
                 echo "! [rejected] main -> main (non-fast-forward)" >&2 ; exit 1 ;;
      hard)      echo "fatal: the remote end hung up unexpectedly" >&2 ; exit 128 ;;
    esac ;;
esac
exit 0
""")
        git.chmod(0o755)
        readme = tmp / "README.md"
        readme.write_text("# t\n")

        env = dict(os.environ)
        env["PATH"] = f"{stub_dir}:{env['PATH']}"
        env["README"] = str(readme)
        env["BRANCH"] = "main"
        env["RUNNER_TEMP"] = str(tmp)

        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {
            "rc": proc.returncode,
            "out": proc.stdout + proc.stderr,
            "pushes": len(pushes.read_text().split()),
            "pulls": len(pulls.read_text().split()),
        }


def run_coverage_step(body: str, *, summary_pct=None, threshold=0):
    """Execute the ci-node Coverage body. summary_pct=None ⇒ no report on disk."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        summary = tmp / "coverage-summary.json"
        if summary_pct is not None:
            summary.write_text(json.dumps({"total": {"lines": {"pct": summary_pct}}}))
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env.update(SUMMARY=str(summary), COVERAGE_THRESHOLD=str(threshold),
                   GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "output": out.read_text()}


def run_relock_step(body: str, *, policy="enforce", started="true", can_update="true",
                    update_ok=True, readback="true"):
    """Execute the GAR end-state body against a stubbed gcloud.

    policy:     resolved immutable_tags_policy (enforce | preserve | unlock)
    started:    was the repository immutable BEFORE the sweep
    can_update: did the permission pre-flight pass
    update_ok:  does `repositories update --immutable-tags` succeed
    readback:   what `describe` reports afterwards ("true" = protected)
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        calls = tmp / "calls"
        calls.write_text("")
        gcloud = stub / "gcloud"
        gcloud.write_text(f"""#!/usr/bin/env bash
echo "$@" >> {calls}
case "$*" in
  *"--immutable-tags"*) exit {0 if update_ok else 1} ;;
  *describe*)           echo "{readback}" ; exit 0 ;;
esac
exit 0
""")
        gcloud.chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(POLICY=policy, STARTED=started, CAN_UPDATE=can_update,
                   GCP_PROJECT="p", GCP_REGION="r", GAR_REPO="repo")
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "calls": calls.read_text()}


def run_inert_step(body: str, *, flag="true", inert=(), inert_allowed=(), plan=True,
                   pattern=r"^v\d+\.\d+\.\d+$"):
    """Execute the 'Fail on inert images' body against a synthetic plan file.

    flag:           the fail_on_inert input as the step's env sees it
    inert:          full package paths the plan reports as inert (not allow-listed)
    inert_allowed:  allow-listed inert packages
    plan:           False = the plan step never produced a file
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        plan_path = tmp / "delete-plan.json"
        if plan:
            plan_path.write_text(json.dumps(
                {"inert": list(inert), "inert_allowed": list(inert_allowed)}))
        summary = tmp / "gh_summary"
        summary.write_text("")
        env = dict(os.environ)
        env.update(FAIL_ON_INERT=flag, RELEASE_TAG_PATTERN=pattern,
                   GITHUB_STEP_SUMMARY=str(summary))
        body = body.replace("/tmp/delete-plan.json", str(plan_path))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "summary": summary.read_text()}


def run_exec_step(body: str, *, degraded="false", delete_err=None, describe_err=None):
    """Execute the deletion body against a stubbed gcloud, with a 2-tagged /
    2-untagged plan. Returns which images gcloud was actually asked to delete.

    delete_err:   if set, every `images delete` fails with this on stderr. Models the
                  async-operation poll 403 that lands AFTER the image is already gone.
    describe_err: if set, `images describe` fails with this on stderr; otherwise describe
                  SUCCEEDS, i.e. the image is still present. Only meaningful with
                  delete_err, since describe is reached solely from the fallback branch.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        deleted = tmp / "deleted"
        deleted.write_text("")
        gcloud = stub / "gcloud"
        # `delete` records what it was asked to remove, then optionally fails; `describe`
        # answers separately. Anything else exits 0 so unrelated calls stay inert.
        gcloud.write_text(
            "#!/usr/bin/env bash\n"
            'verb=""\n'
            'for a in "$@"; do case "$a" in delete) verb=delete ;; describe) verb=describe ;; esac; done\n'
            'if [ "$verb" = delete ]; then\n'
            f'  for a in "$@"; do case "$a" in *@sha256:*) echo "$a" >> {deleted} ;; esac; done\n'
            + (f'  echo {shlex.quote(delete_err)} >&2; exit 1\n' if delete_err else "  exit 0\n")
            + 'fi\n'
            'if [ "$verb" = describe ]; then\n'
            + (f'  echo {shlex.quote(describe_err)} >&2; exit 1\n' if describe_err
               else "  echo 'name: some/image'; exit 0\n")
            + 'fi\n'
            "exit 0\n")
        gcloud.chmod(0o755)
        plan = {"to_delete": [
            {"image": "r/img@sha256:t1", "tags": ["v1.0.0"]},
            {"image": "r/img@sha256:t2", "tags": ["v1.1.0"]},
            {"image": "r/img@sha256:u1", "tags": []},
            {"image": "r/img@sha256:u2", "tags": []},
        ]}
        (tmp / "delete-plan.json").write_text(json.dumps(plan))
        out = tmp / "gh_output"
        out.write_text("")
        summary = tmp / "gh_summary"
        summary.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(DEGRADED=degraded, GCP_PROJECT="p", GITHUB_OUTPUT=str(out),
                   GITHUB_STEP_SUMMARY=str(summary))
        # the step reads /tmp/delete-plan.json; point it at the fixture
        body = body.replace("/tmp/delete-plan.json", str(tmp / "delete-plan.json"))
        body = body.replace("/tmp/exec.log", str(tmp / "exec.log"))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "deleted": deleted.read_text().split(),
                "output": out.read_text(), "summary": summary.read_text()}


def run_prune_plan_step(body: str, *, services, keep_last="10", services_in=""):
    """Execute cleanup-cloud-run-revisions' "Compute prune plan" body against a
    stubbed gcloud.

    services: {name: {"revisions": [(name, creationTimestamp), ...],
                       "latest_ready": name | None,
                       "spec_traffic": [revisionName, ...],
                       "status_traffic": [revisionName, ...]}}
               Revisions need not be pre-sorted; the body sorts by timestamp.

    The body hard-codes /tmp/prune-plan.json (GitHub-runner-correct); this
    redirects that path into the tempdir rather than editing the workflow.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        fixtures = tmp / "fixtures"
        fixtures.mkdir()

        (fixtures / "services.json").write_text(json.dumps(
            [{"metadata": {"name": n}} for n in services]))
        for name, cfg in services.items():
            desc = {
                "status": {
                    "latestReadyRevisionName": cfg.get("latest_ready"),
                    "traffic": [{"revisionName": r} for r in cfg.get("status_traffic", [])],
                },
                "spec": {
                    "traffic": [{"revisionName": r} for r in cfg.get("spec_traffic", [])],
                },
            }
            (fixtures / f"describe_{name}.json").write_text(json.dumps(desc))
            revs = [{"metadata": {"name": rn, "creationTimestamp": ts}}
                    for rn, ts in cfg["revisions"]]
            (fixtures / f"revisions_{name}.json").write_text(json.dumps(revs))

        gcloud = stub / "gcloud"
        gcloud.write_text(f"""#!/usr/bin/env bash
F={shlex.quote(str(fixtures))}
if [ "$1" = run ] && [ "$2" = services ] && [ "$3" = list ]; then
  cat "$F/services.json"; exit 0
fi
if [ "$1" = run ] && [ "$2" = services ] && [ "$3" = describe ]; then
  cat "$F/describe_$4.json"; exit 0
fi
if [ "$1" = run ] && [ "$2" = revisions ] && [ "$3" = list ]; then
  svc=""; prev=""
  for a in "$@"; do [ "$prev" = --service ] && svc="$a"; prev="$a"; done
  cat "$F/revisions_$svc.json"; exit 0
fi
echo "unexpected gcloud call: $*" >&2; exit 1
""")
        gcloud.chmod(0o755)

        out = tmp / "gh_output"
        out.write_text("")
        plan_path = tmp / "prune-plan.json"
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="p", GCP_REGION="r", KEEP_LAST=str(keep_last),
                   SERVICES_IN=services_in, GITHUB_OUTPUT=str(out))
        body = body.replace("/tmp/prune-plan.json", str(plan_path))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        plan = json.loads(plan_path.read_text()) if plan_path.exists() else None
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "output": out.read_text(), "plan": plan}


def run_prune_exec_step(body: str, *, plan, delete_errors=None):
    """Execute cleanup-cloud-run-revisions' "Execute deletions" body against a
    stubbed gcloud.

    plan:          the {"services": [{"service", "to_delete": [...]}]} dict the
                    plan step would have written — fed in directly to prove the
                    plan -> exec hand-off through /tmp/prune-plan.json.
    delete_errors: {revisionName: stderr}; a revision with no entry deletes
                    cleanly. Used to exercise the in-use / not-found / real-failure
                    classification in del_one().
    """
    delete_errors = delete_errors or {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        deleted = tmp / "deleted_calls"
        deleted.write_text("")

        arms = "\n".join(
            f"  {shlex.quote(rev)}) echo {shlex.quote(err)} >&2; exit 1 ;;"
            for rev, err in delete_errors.items()
        )
        gcloud = stub / "gcloud"
        gcloud.write_text(f"""#!/usr/bin/env bash
rev="$4"
echo "$rev" >> {shlex.quote(str(deleted))}
case "$rev" in
{arms}
  *) exit 0 ;;
esac
""")
        gcloud.chmod(0o755)

        plan_path = tmp / "prune-plan.json"
        plan_path.write_text(json.dumps(plan))
        exec_log = tmp / "exec.log"
        out = tmp / "gh_output"
        out.write_text("")
        summary = tmp / "gh_summary"
        summary.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_REGION="r", GCP_PROJECT="p", GITHUB_OUTPUT=str(out),
                   GITHUB_STEP_SUMMARY=str(summary))
        body = body.replace("/tmp/prune-plan.json", str(plan_path))
        body = body.replace("/tmp/exec.log", str(exec_log))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "deleted": deleted.read_text().split(),
                "output": out.read_text(), "summary": summary.read_text()}


def run_perm_step(step: str, *, started="true", granted=True, http=200, body=None,
                  transport_fail=False):
    """Execute the immutability permission pre-flight against a stubbed curl.

    The step body is the first argument, named `step` because the keyword `body` below is the
    raw RESPONSE body (every caller passes the step positionally).
    granted:        does :testIamPermissions echo the permission back
    http:           the HTTP status the stub answers with; it is printed after the body
                    (`\\n<status>`) only when the step asks for it with `-w`, as `testperms`
                    in env-up does
    body:           a raw response body; when given it replaces what `granted` builds
    transport_fail: curl itself fails (exit 6, nothing printed), as on a network error
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        body_json = ('{"permissions":["artifactregistry.repositories.update"]}'
                     if granted else "{}")
        if body is not None:
            body_json = body
        (tmp / "resp_body").write_text(body_json)
        curl = ('#!/usr/bin/env bash\nexit 6\n' if transport_fail else
                '#!/usr/bin/env bash\n'
                f'if [[ " $* " == *" -w "* ]]; then printf \'%s\\n%s\' "$(cat {tmp}/resp_body)" "{http}"\n'
                f'else echo "$(cat {tmp}/resp_body)"; fi\n')
        for name, script in {
            "curl": curl,
            "gcloud": '#!/usr/bin/env bash\necho token\n',
        }.items():
            p = stub / name
            p.write_text(script)
            p.chmod(0o755)
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(STARTED=started, GCP_PROJECT="p", GCP_REGION="r", GAR_REPO="repo",
                   GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "output": out.read_text()}


def run_immutable_step(body: str, *, state="true", describe_ok=True):
    """Execute the immutability detector against a stubbed `repositories describe`.

    state:       what `--format=value(dockerConfig.immutableTags)` prints
    describe_ok: does describe succeed at all (a denied/missing repo prints
                 nothing and exits non-zero, which must read as NOT locked
                 rather than taking the step down)
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        gcloud = stub / "gcloud"
        gcloud.write_text("#!/usr/bin/env bash\n"
                          + (f'echo "{state}"\nexit 0\n' if describe_ok else "exit 1\n"))
        gcloud.chmod(0o755)
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="p", GCP_REGION="r", GAR_REPO="repo",
                   GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "output": out.read_text()}


def run_retire_exec_step(body: str, *, fail_with=None):
    """Execute the package-retirement body against a stubbed gcloud.

    fail_with: stderr text `packages delete` fails with (None = it succeeds).
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        deleted = tmp / "deleted"
        deleted.write_text("")
        gcloud = stub / "gcloud"
        if fail_with is None:
            gcloud.write_text(f'#!/usr/bin/env bash\necho "$*" >> {deleted}\nexit 0\n')
        else:
            gcloud.write_text(f'#!/usr/bin/env bash\necho "{fail_with}" >&2\nexit 1\n')
        gcloud.chmod(0o755)
        retire_list = tmp / "retire.txt"
        retire_list.write_text("dead-svc\n")
        out = tmp / "gh_output"
        out.write_text("")
        summary = tmp / "gh_summary"
        summary.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="p", GCP_REGION="r", GAR_REPO="repo",
                   GITHUB_OUTPUT=str(out), GITHUB_STEP_SUMMARY=str(summary))
        body = body.replace("/tmp/retire.txt", str(retire_list))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "deleted": deleted.read_text(), "output": out.read_text()}


def run_cleanup_latest_step(body: str, *, dry_run="true", degraded="false",
                            policy="enforce", started="false", existing=("latest",),
                            packages=("host/p/repo/api",)):
    """Execute the stranded-:latest cleanup against a stubbed gcloud.

    existing: the tags that actually exist on every package. Matching must be
    EXACT — a repo carrying `latest-rc` but not `latest` has nothing to clean.
    Returns every gcloud call, so a dry run can be asserted to make none.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        calls = tmp / "calls"
        calls.write_text("")
        # `tags list --format=value(tag,version)` emits TAB-separated rows.
        rows = "".join(f'  printf "%s\\t%s\\n" "{t}" "sha256:dead{i}"\n'
                       for i, t in enumerate(existing))
        gcloud = stub / "gcloud"
        gcloud.write_text(
            '#!/usr/bin/env bash\n'
            f'echo "$*" >> {calls}\n'
            'if [ "$3" = "tags" ] && [ "$4" = "list" ]; then\n'
            f'{rows}'
            '  exit 0\n'
            'fi\n'
            'exit 0\n')
        gcloud.chmod(0o755)
        # The step reads the package list off the plan the sweep already built.
        plan = {"per_package": {p: {"total": 3, "delete": 1} for p in packages}}
        (tmp / "delete-plan.json").write_text(json.dumps(plan))
        out = tmp / "gh_output"
        out.write_text("")
        summary = tmp / "gh_summary"
        summary.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(DEGRADED=degraded, POLICY=policy, STARTED=started, DRY_RUN=dry_run,
                   GCP_PROJECT="p", GCP_REGION="r", GAR_REPO="repo",
                   SERVICE_ACCOUNT="sa@p.iam.gserviceaccount.com",
                   GITHUB_OUTPUT=str(out), GITHUB_STEP_SUMMARY=str(summary))
        body = body.replace("/tmp/delete-plan.json", str(tmp / "delete-plan.json"))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        text = calls.read_text()
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "calls": text,
                "deletes": [ln for ln in text.splitlines() if "tags delete" in ln],
                "output": out.read_text(), "summary": summary.read_text()}


def run_disable_keep_step(body: str, *, keep="1", enabled=("7", "6"),
                          disable_fails=False):
    """Execute a writer's keep-set disable body against a stubbed gcloud.

    enabled: the ENABLED version names as `versions list --sort-by=~createTime`
    returns them — NEWEST FIRST. The newest must never appear in the disable
    set: `latest` resolves server-side to it, so disabling it is a silent live
    rollback (DECISIONS.md 2026-08-16).
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        calls = tmp / "calls"
        calls.write_text("")
        rows = "".join(f'  echo "{v}"\n' for v in enabled)
        gcloud = stub / "gcloud"
        gcloud.write_text(
            '#!/usr/bin/env bash\n'
            f'echo "$*" >> {calls}\n'
            'if [ "$2" = "versions" ] && [ "$3" = "list" ]; then\n'
            f'{rows}'
            '  exit 0\n'
            'fi\n'
            'if [ "$2" = "versions" ] && [ "$3" = "disable" ]; then\n'
            f'  exit {1 if disable_fails else 0}\n'
            'fi\n'
            'exit 0\n')
        gcloud.chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(KEEP_ENABLED_COUNT=keep, BUNDLE_SECRET="app-secrets",
                   GCP_PROJECT="p",
                   GITHUB_STEP_SUMMARY=str(tmp / "summary"))
        # Keep the scratch lists inside the sandbox rather than the real /tmp.
        body = body.replace("/tmp/", f"{tmp}/")
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        text = calls.read_text()
        # `--secret=` / `--project=` trail the version, so pull the positional arg.
        disabled = [ln.split()[3] for ln in text.splitlines()
                    if "versions disable" in ln]
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "calls": text, "disabled": disabled,
                "destroys": [ln for ln in text.splitlines()
                             if "versions destroy" in ln]}


def run_policy_step(body: str, *, policy_in="enforce", relock_in="true", keep_tags=""):
    """Execute the policy resolver, which folds the deprecated boolean in."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env.update(POLICY_IN=policy_in, RELOCK_IN=relock_in, KEEP_TAGS=keep_tags,
                   GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "output": out.read_text()}


def run_smoke_step(body: str, *, base="https://x.pages.dev", path="/", expect="",
                   want="200", attempts=3, statuses=None, bodies=None):
    """Execute the Pages smoke body against a stubbed curl.

    statuses/bodies: per-attempt responses, last value repeats.
    """
    statuses = statuses or ["200"]
    bodies = bodies or ["<div id=\"root\"></div>"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"; stub.mkdir()
        n = tmp / "n"; n.write_text("0")
        (stub / "curl").write_text(f"""#!/usr/bin/env bash
i=$(cat {n}); i=$((i+1)); echo "$i" > {n}
statuses=({" ".join(statuses)})
idx=$((i-1)); last=$(( ${{#statuses[@]}} - 1 )); [ $idx -gt $last ] && idx=$last
# -o <file> is the 3rd arg in the shipped invocation
out=""; prev=""
for a in "$@"; do [ "$prev" = "-o" ] && out="$a"; prev="$a"; done
bodies_dir={tmp}/bodies
cp "$bodies_dir/$((idx+1))" "$out" 2>/dev/null || cp "$bodies_dir/$(ls $bodies_dir | tail -1)" "$out"
echo -n "${{statuses[$idx]}}"
""")
        (stub / "curl").chmod(0o755)
        (stub / "sleep").write_text("#!/usr/bin/env bash\nexit 0\n")  # no real waiting
        (stub / "sleep").chmod(0o755)
        bd = tmp / "bodies"; bd.mkdir()
        for i, b in enumerate(bodies, 1):
            (bd / str(i)).write_text(b)
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(BASE=base, SMOKE_PATH=path, EXPECT=expect, WANT=want,
                   ATTEMPTS=str(attempts), INTERVAL="1", RUNNER_TEMP=str(tmp),
                   GITHUB_STEP_SUMMARY=str(tmp / "summary"))
        proc = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
                              capture_output=True, text=True, env=env, cwd=tmp)
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "attempts": int(n.read_text().strip() or 0)}


def run_collect_targets_step(body: str, *, secrets_list="", can_list=True,
                             existing=("app-secrets",)):
    """Execute cleanup-secret-versions' "Collect target secrets" against a stubbed gcloud.

    can_list: does project-level `gcloud secrets list` succeed? A caller holding only
              resource-scoped grants on the secrets it named cannot list the project,
              and must still be able to run a sweep it named explicitly.
    existing: which secret names `gcloud secrets describe` accepts.

    The step writes to absolute /tmp paths (they are runner paths in production); the
    body is rewritten to the case's tempdir so cases cannot bleed into each other.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        gcloud = stub / "gcloud"
        gcloud.write_text(
            "#!/usr/bin/env bash\n"
            'if [ "$1 $2" = "secrets list" ]; then\n'
            + ("  printf '%s\\n' " + " ".join(f"'{n}'" for n in existing) + "\n  exit 0\n"
               if can_list else
               '  echo "PERMISSION_DENIED: secretmanager.secrets.list" >&2\n  exit 1\n')
            + 'fi\n'
            'if [ "$1 $2" = "secrets describe" ]; then\n'
            '  case " ' + " ".join(existing) + ' " in *" $3 "*) exit 0;; esac\n'
            '  echo "NOT_FOUND: $3" >&2; exit 1\n'
            'fi\n'
            'exit 0\n'
        )
        gcloud.chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="p", SECRETS_LIST=secrets_list)
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
             body.replace("/tmp/", f"{tmp}/")],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        targets = (tmp / "targets.txt")
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "targets": targets.read_text().split() if targets.exists() else []}


def run_sweep_execute_step(body: str, *, plan, fail_versions=(), enable_destroy="true",
                           dry_run="false", latest="9"):
    """Execute cleanup-secret-versions' "Execute" against a stubbed gcloud.

    The stub models Secret Manager's real etag shape: the API returns the etag WITH literal
    quotes (`"\\"abc\\""` in JSON), and a mutation whose --etag is not byte-identical to that
    is FAILED_PRECONDITION. A stub that accepted any etag is how the quote-stripping bug
    shipped. plan: {"disable": [...], "destroy": [...]} of {secret, version, etag} where etag
    is the string exactly as the API returned it. fail_versions: versions whose mutation fails
    regardless (a rotation moved the etag).
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        (tmp / "secret-plan.json").write_text(json.dumps(plan))
        # expected etag per version, as the API holds it
        exp = {str(v["version"]): v["etag"] for k in ("disable", "destroy") for v in plan[k]}
        (tmp / "expected.json").write_text(json.dumps(exp))
        (stub / "gcloud").write_text(
            "#!/usr/bin/env bash\n"
            'if [ "$1 $2 $3" = "secrets versions describe" ]; then echo "projects/p/secrets/s/versions/' + latest + '"; exit 0; fi\n'
            'if [ "$1 $2" = "secrets versions" ] && { [ "$3" = disable ] || [ "$3" = destroy ]; }; then\n'
            '  v="$4"; got=""\n'
            '  for a in "$@"; do case "$a" in --etag=*) got="${a#--etag=}";; esac; done\n'
            '  want=$(python3 -c \'import json,sys;print(json.load(open(sys.argv[1]))[sys.argv[2]])\' "' + str(tmp / "expected.json") + '" "$v")\n'
            '  case " ' + " ".join(map(str, fail_versions)) + ' " in *" $v "*) echo "FAILED_PRECONDITION: moved" >&2; exit 1;; esac\n'
            '  if [ "$got" != "$want" ]; then echo "FAILED_PRECONDITION: The etag provided in the request does not match the resource\'s current etag. got=[$got]" >&2; exit 1; fi\n'
            '  exit 0\n'
            'fi\n'
            'exit 0\n'
        )
        (stub / "gcloud").chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="p", DRY_RUN=dry_run, ENABLE_DESTROY=enable_destroy,
                   GITHUB_OUTPUT=str(tmp / "out.txt"), GITHUB_STEP_SUMMARY=str(tmp / "sum.md"))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
             body.replace("/tmp/", f"{tmp}/")],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        out = tmp / "out.txt"
        outs = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l) \
            if out.exists() else {}
        summ = tmp / "sum.md"
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr, "outputs": outs,
                "summary": summ.read_text() if summ.exists() else ""}


def run_sweep_versions_step(body: str, *, etag):
    """Execute "Collect secret versions and quarantine clock" with one secret, one version
    whose etag is returned verbatim by the stub. Returns the ndjson rows the step wrote."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        (tmp / "targets.txt").write_text("s\n")
        (tmp / "vl.json").write_text(json.dumps([
            {"name": "projects/1/secrets/s/versions/2", "state": "ENABLED",
             "createTime": "2026-01-01T00:00:00Z", "etag": etag}]))
        (stub / "gcloud").write_text(
            "#!/usr/bin/env bash\n"
            'if [ "$1 $2 $3" = "secrets versions describe" ]; then echo "projects/1/secrets/s/versions/2"; exit 0; fi\n'
            'if [ "$1 $2 $3" = "secrets versions list" ]; then cat "' + str(tmp / "vl.json") + '"; exit 0; fi\n'
            'if [ "$1" = "logging" ]; then echo "[]"; exit 0; fi\n'
            'exit 0\n'
        )
        (stub / "gcloud").chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="p")
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
             body.replace("/tmp/", f"{tmp}/")],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        nd = tmp / "versions.ndjson"
        rows = [json.loads(l) for l in nd.read_text().splitlines() if l.strip()] if nd.exists() else []
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr, "rows": rows}


def _git(cwd, *args):
    # -c overrides, not inherited config: a developer with `tag.annotate=true` set globally
    # would otherwise get "fatal: no tag message?" from the plain `git tag` below, and the
    # suite would fail on their machine for a reason that has nothing to do with the step.
    subprocess.run(["git", "-c", "tag.annotate=false", "-c", "tag.gpgSign=false",
                    "-c", "commit.gpgSign=false", *args],
                   cwd=cwd, check=True, capture_output=True, text=True)


def run_worker_changed_step(body: str, *, watch_paths, history, ref):
    """Execute deploy-cloudflare-worker's change-skip against a REAL git repo.

    The step's whole job is a `git diff` between two tags, so stubbing git would test the
    stub. `history` is [(tag, {path: contents}), ...] applied in order; `ref` is the tag
    being deployed.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        _git(tmp, "init", "-q", "-b", "main")
        _git(tmp, "config", "user.email", "t@t")
        _git(tmp, "config", "user.name", "t")
        for tag, files in history:
            for rel, content in files.items():
                f = tmp / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(content)
            _git(tmp, "add", "-A")
            _git(tmp, "commit", "-q", "--allow-empty", "-m", tag)
            _git(tmp, "tag", tag)
        env = dict(os.environ)
        env.update(WATCH_PATHS=watch_paths, REF=ref,
                   GITHUB_OUTPUT=str(tmp / "out.txt"))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        out = (tmp / "out.txt")
        outs = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l) \
            if out.exists() else {}
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr, "skip": outs.get("skip")}


def run_worker_deploy_step(body: str, *, version="", env_name="", dry_run="false"):
    """Execute the wrangler invocation against a stubbed npx that records its argv."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        npx = stub / "npx"
        npx.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$*" > "$ARGV_FILE"\nexit 0\n')
        npx.chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(WRANGLER_VERSION=version, WRANGLER_ENV=env_name, DRY_RUN=dry_run,
                   ARGV_FILE=str(tmp / "argv.txt"),
                   CLOUDFLARE_API_TOKEN="t", CLOUDFLARE_ACCOUNT_ID="a")
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        argv = (tmp / "argv.txt")
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "argv": argv.read_text().strip() if argv.exists() else ""}


def run_worker_resolve_step(body: str, *, ref_in="", require="false",
                            fallback="main", name_in="", worker_dir="cf-worker"):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        env = dict(os.environ)
        env.update(REF_IN=ref_in, REQUIRE_SEMVER=require, FALLBACK_REF=fallback,
                   WORKER_NAME_IN=name_in, WORKER_DIR=worker_dir,
                   GITHUB_OUTPUT=str(tmp / "out.txt"))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        out = (tmp / "out.txt")
        outs = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l) \
            if out.exists() else {}
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr, **outs}


def _run_body(body, env_extra, *, stubs=None):
    """Run a step body under `shell: bash` with optional stub executables on PATH."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        env = dict(os.environ)
        if stubs:
            bin_ = tmp / "bin"
            bin_.mkdir()
            for name, script in stubs.items():
                f = bin_ / name
                f.write_text(script)
                f.chmod(0o755)
            env["PATH"] = f"{bin_}:{env['PATH']}"
        env.update({k: str(v) for k, v in env_extra.items()})
        env["GITHUB_OUTPUT"] = str(tmp / "out.txt")
        env["GITHUB_ENV"] = str(tmp / "env.txt")
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        res = {"rc": proc.returncode, "out": proc.stdout + proc.stderr}
        for key, fn in (("outputs", "out.txt"), ("env", "env.txt")):
            f = tmp / fn
            res[key] = dict(l.split("=", 1) for l in f.read_text().splitlines()
                            if "=" in l) if f.exists() else {}
        return res


def run_cf_retarget_step(body, *, current="", svc_json=None, ready_at=1, curl_run="200",
                         curl_host="200", create_fails=False, delete_fails=False, curl_seq=None,
                         **env_kw):
    """Run a bootstrap-cf-service retarget-aware step with stubbed gcloud/curl and a fake clock.

    current:    live mapping's routeName ('' = no mapping; describe fails).
    svc_json:   what `gcloud run services describe --format=json` prints (default: healthy).
    ready_at:   the Nth `domain-mappings describe --format=json` reports Ready (0 = never).
    curl_run/curl_host: status printed for a *.run.app URL / any other URL.
    curl_seq:   optional list of results for non-run.app URLs, one per call (the last repeats);
                "rc35" prints 000 and exits 35 like a failed TLS handshake.
    Returns rc/out/outputs/env plus `calls` (gcloud argv lines), `curls` (urls), `elapsed`
    (fake seconds) and `summary` (GITHUB_STEP_SUMMARY text).
    """
    healthy = {"status": {"url": "https://svc-new-as.a.run.app",
                          "conditions": [{"type": "Ready", "status": "True"}],
                          "latestCreatedRevisionName": "r2", "latestReadyRevisionName": "r2",
                          "traffic": [{"revisionName": "r2", "percent": 100}]}}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        calls, curls, clock, jcount = (tmp / n for n in ("calls", "curls", "clock", "jcount"))
        for f in (calls, curls, jcount):
            f.write_text("")
        clock.write_text("1000000000\n")
        (tmp / "svc.json").write_text(json.dumps(svc_json if svc_json is not None else healthy))
        ready = {"status": {"conditions": [{"type": "Ready", "status": "True"},
                                           {"type": "CertificateProvisioned", "status": "True"}]}}
        notready = {"status": {"conditions": [{"type": "Ready", "status": "Unknown"}]}}
        (tmp / "ready.json").write_text(json.dumps(ready))
        (tmp / "notready.json").write_text(json.dumps(notready))
        gcloud = (
            "#!/usr/bin/env bash\n"
            f'echo "$*" >> "{calls}"\n'
            'case "$*" in\n'
            '  *"domain-mappings describe"*"spec.routeName"*)\n'
            f'    [ -n "{current}" ] && echo "{current}" || exit 1 ;;\n'
            '  *"domain-mappings describe"*"--format=json"*)\n'
            f'    echo x >> "{jcount}"; n=$(wc -l < "{jcount}")\n'
            f'    if [ "{ready_at}" -gt 0 ] && [ "$n" -ge "{ready_at}" ]; then cat "{tmp}/ready.json"; '
            f'else cat "{tmp}/notready.json"; fi ;;\n'
            f'  *"run services describe"*) cat "{tmp}/svc.json" ;;\n'
            + ('  *"domain-mappings create"*) exit 1 ;;\n' if create_fails else '')
            + ('  *"domain-mappings delete"*) exit 1 ;;\n' if delete_fails else '')
            + 'esac\nexit 0\n')
        (tmp / "seq").write_text("\n".join(curl_seq or [curl_host]) + "\n")
        curl = ("#!/usr/bin/env bash\n"
                'for a in "$@"; do u="$a"; done\n'
                f'echo "$u" >> "{curls}"\n'
                f'case "$u" in *.run.app*) echo "{curl_run}"; exit 0 ;; esac\n'
                f'n=$(grep -c . "{curls}"); m=$(wc -l < "{tmp}/seq")\n'
                '[ "$n" -gt "$m" ] && n=$m\n'
                f'r=$(sed -n "${{n}}p" "{tmp}/seq")\n'
                '[ "$r" = rc35 ] && { echo 000; exit 35; }\n'
                'echo "$r"\n')
        sleep = ("#!/usr/bin/env bash\n"
                 f'now=$(cat "{clock}"); echo $(( now + ${{1%%.*}} )) > "{clock}"\n')
        date = ("#!/usr/bin/env bash\n"
                f'if [ "$1" = "+%s" ]; then cat "{clock}"; else /bin/date "$@"; fi\n')
        env = {"HOST": "img.example.com", "SERVICE": "svc-new", "REGION": "r", "PROJECT": "p",
               "DRY": "false", "RETARGET_FROM": "", "TIMEOUT": "1800", "INTERVAL": "15",
               "SMOKE_PATH": "/healthz", "WANT": "", "PATH_": "/healthz",
               "GITHUB_STEP_SUMMARY": str(tmp / "summary.md")}
        env.update({k.upper(): v for k, v in env_kw.items()})
        res = _run_body(body, env, stubs={"gcloud": gcloud, "curl": curl,
                                          "sleep": sleep, "date": date})
        summ = tmp / "summary.md"
        res.update(calls=[l for l in calls.read_text().splitlines() if l],
                   curls=[l for l in curls.read_text().splitlines() if l],
                   elapsed=int(clock.read_text()) - 1000000000,
                   summary=summ.read_text() if summ.exists() else "")
        return res


def run_cf_authdomains_step(body, *, status="200", payload='{"domains":[{"id":"example.com"}]}',
                            host="img.example.com", token_fails=False, **env_kw):
    """Run the authorized-domains pre-flight with stubbed gcloud (token) and curl (REST).

    curl honours -o <file> / -w '%{http_code}': it writes `payload` to the file, prints `status`.
    Returns rc/out plus `calls` (gcloud argv lines) and `curls` (urls).
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        calls, curls = tmp / "calls", tmp / "curls"
        calls.write_text("")
        curls.write_text("")
        (tmp / "payload").write_text(payload)
        gcloud = ("#!/usr/bin/env bash\n"
                  f'echo "$*" >> "{calls}"\n'
                  + ('case "$*" in *print-access-token*) exit 1 ;; esac\n' if token_fails else '')
                  + 'case "$*" in *print-access-token*) echo tok123 ;; esac\nexit 0\n')
        curl = ("#!/usr/bin/env bash\n"
                'out=""; prev=""\n'
                'for a in "$@"; do [ "$prev" = -o ] && out="$a"; prev="$a"; u="$a"; done\n'
                f'echo "$u" >> "{curls}"\n'
                f'[ -n "$out" ] && [ "$out" != /dev/null ] && cp "{tmp}/payload" "$out"\n'
                f'echo "{status}"\n')
        env = {"HOST": host, "REGION": "r", "PROJECT": "p", "SA": "bot@p.iam.gserviceaccount.com"}
        env.update({k.upper(): v for k, v in env_kw.items()})
        res = _run_body(body, env, stubs={"gcloud": gcloud, "curl": curl})
        res.update(calls=[l for l in calls.read_text().splitlines() if l],
                   curls=[l for l in curls.read_text().splitlines() if l])
        return res


def has_call(r, *needles):
    return any(all(n in c for n in needles) for c in r["calls"])


def run_cf_verify_step(body, *, status="200", payload='{"result":{"status":"active"}}',
                       token="tok123", warn_days="30"):
    """Run the CF token verify step with a stubbed curl that writes `payload` to -o, prints `status`.
    Returns rc/out/outputs plus `curls` (how many times curl was called)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "payload").write_text(payload)
        (tmp / "curls").write_text("")
        curl = ("#!/usr/bin/env bash\n"
                'out=""; prev=""\n'
                'for a in "$@"; do [ "$prev" = -o ] && out="$a"; prev="$a"; done\n'
                f'echo x >> "{tmp}/curls"\n'
                f'[ -n "$out" ] && cp "{tmp}/payload" "$out"\n'
                f'echo "{status}"\n')
        runner_temp = tmp / "rt"
        runner_temp.mkdir()
        env = {"CF_API_TOKEN": token, "EXPIRY_WARN_DAYS": warn_days, "RUNNER_TEMP": runner_temp}
        res = _run_body(body, env, stubs={"curl": curl})
        res["curls"] = len((tmp / "curls").read_text().splitlines())
        return res


MANAGE = ROOT / ".github" / "workflows" / "manage-config-secrets.yml"


def run_manage_gsm_step(body, *, name, mode="blob", payload='{"A":"valuevaluevalue"}', exists=False,
                        dry="false"):
    """Materialize secrets, gsm backend, with a gcloud stub that echoes every call (so `out` shows
    what reached gcloud); `secrets describe` succeeds iff `exists`. /tmp is redirected to the cwd."""
    gcloud = ('#!/usr/bin/env bash\necho "gcloud $*"\n'
              'if [ "$1 $2" = "secrets describe" ]; then ' + ("exit 0" if exists else "exit 1") + '; fi\n')
    env = {"PAYLOAD_JSON": payload, "SECRETS_BACKEND": "gsm", "SECRET_NAME": name, "GSM_MODE": mode,
           "GSM_LOCATIONS": "", "GCP_PROJECT": "p", "DRY_RUN": dry, "MIN_VALUE_LEN": "0"}
    return _run_body(body.replace("/tmp/", "./"), env, stubs={"gcloud": gcloud})


def manage_env_guard_cases():
    """docs/manage-config-secrets.md: a gsm create of a `*-env` secret is refused (ruling 24)."""
    body = extract_step(MANAGE, "manage", "Materialize secrets")
    print("manage-config-secrets · gsm refuses to create a <service>-env secret")

    def wrote(r):
        return "secrets create" in r["out"] or "versions add" in r["out"]

    r = run_manage_gsm_step(body, name="svc-env")
    check("blob create of svc-env is refused", r["rc"] != 0, r["out"])
    check("refusal names repos-secrets", "repos-secrets" in r["out"], r["out"])
    check("refusal writes nothing", not wrote(r), r["out"])
    r = run_manage_gsm_step(body, name="svc-env", dry="true")
    check("dry-run create of svc-env is refused too", r["rc"] != 0, r["out"])
    r = run_manage_gsm_step(body, name="svc-", mode="individual",
                            payload='{"B":"valuevaluevalue","env":"valuevaluevalue"}')
    check("individual key that makes <prefix>env is refused", r["rc"] != 0, r["out"])
    check("individual refusal writes nothing (not even the earlier key)", not wrote(r), r["out"])
    r = run_manage_gsm_step(body, name="svc-config", dry="true")
    check("a non -env name still plans a create",
          r["rc"] == 0 and "would create GSM secret svc-config" in r["out"], r["out"])
    r = run_manage_gsm_step(body, name="svc-environment", dry="true")
    check("only a name ENDING -env is refused", r["rc"] == 0, r["out"])
    r = run_manage_gsm_step(body, name="svc-env", exists=True, dry="true")
    check("an already-existing svc-env is not a create", r["rc"] == 0, r["out"])


ENV_FORM = "${{ inputs.environment != '' && inputs.environment || null }}"


def environment_input_cases():
    """Optional `environment` input: '' (default) = no environment, so existing callers are
    unchanged; a name binds the GCP-authenticating job to it (the OIDC subject becomes
    `...:environment:<name>`). The `|| null` form is the one bootstrap-cf-service.yml uses."""
    import yaml
    print("environment input · cleanup-gar-images, cleanup-cloud-run-revisions, bootstrap-alerts")
    for wf, job in (("cleanup-gar-images", "cleanup"), ("cleanup-cloud-run-revisions", "prune"),
                    ("bootstrap-alerts", "apply")):
        doc = yaml.safe_load((ROOT / ".github" / "workflows" / f"{wf}.yml").read_text())
        inp = (doc.get(True) or doc.get("on"))["workflow_call"]["inputs"].get("environment")
        check(f"{wf}: has an optional string `environment` input",
              bool(inp) and inp.get("type") == "string" and inp.get("required") is False, inp)
        check(f"{wf}: `environment` defaults to '' (existing callers unchanged)",
              bool(inp) and inp.get("default") == "", inp)
        check(f"{wf}: job {job} applies it as a conditional job-level environment",
              doc["jobs"][job].get("environment") == ENV_FORM, doc["jobs"][job].get("environment"))
        text = (ROOT / "docs" / f"{wf}.md").read_text()
        check(f"{wf}: doc names the input and the environment OIDC subject",
              "`environment`" in text and ":environment:<name>" in text)


def reads_secrets(text):
    """True if a `secrets` context appears inside any ${{ }} expression of `text`."""
    return any(re.search(r"\bsecrets\b", e) for e in re.findall(r"\$\{\{(.*?)\}\}", text, re.S))


def cloudflare_github_environment_cases(wf_dir=None):
    """`github_environment` on deploy-cloudflare-pages / -worker (plan unit B): the called job cannot
    declare `environment:` itself, so it takes the caller's Environment from an input, written exactly as
    deploy-cloud-run writes it. B1 input, B2 job line, B3 every secret-reading job carries it, B4 docs
    (green: docs came first), guard = today's literals stay. `wf_dir` lets a scratch copy be checked."""
    import yaml
    from run_deploy_split_tests import ENV_EXPR, ev
    wf_dir = Path(wf_dir) if wf_dir else ROOT / ".github" / "workflows"
    names = ("deploy-cloudflare-pages", "deploy-cloudflare-worker")
    docs = {n: " ".join((ROOT / "docs" / f"{n}.md").read_text().split()) for n in names}
    loaded = {n: yaml.safe_load((wf_dir / f"{n}.yml").read_text()) for n in names}
    print("cloudflare github_environment input · deploy-cloudflare-pages, deploy-cloudflare-worker")
    examined = matched_total = 0
    for n in names:
        doc = loaded[n]
        inp = (doc.get(True) or doc.get("on"))["workflow_call"]["inputs"].get("github_environment")
        check(f"B1 {n}: optional string `github_environment` input defaulting to ''",
              bool(inp) and inp.get("type") == "string" and inp.get("required") is False
              and inp.get("default") == "", f"input is {inp!r}")
        env = doc["jobs"].get("deploy", {}).get("environment")
        check(f"B2 {n}: job deploy holds the literal ENV_EXPR", env == ENV_EXPR,
              f"jobs.deploy.environment is {env!r}" if env is not None
              else "jobs.deploy has no `environment` key")
        if env == ENV_EXPR:
            empty = ev(env, {"github_environment": ""})
            named = ev(env, {"github_environment": "stage"})
            check(f"B2 {n}: an empty name evaluates to null", empty is None, empty)
            check(f"B2 {n}: `stage` evaluates to name stage, deployment false",
                  named == {"name": "stage", "deployment": False}, named)
        # `secrets` as an expression context: any word `secrets` inside a ${{ }} (so `secrets.X`,
        # `secrets['X']` and `toJSON(secrets)` count), never a plain word in a step name or comment.
        hits = [j for j, body in doc["jobs"].items() if reads_secrets(json.dumps(body))]
        examined += len(doc["jobs"])
        matched_total += len(hits)
        print(f"     B3 {n}: examined {len(doc['jobs'])} job(s) {sorted(doc['jobs'])}, "
              f"matched {len(hits)} {hits}")
        check(f"B3 {n}: exactly one job reads secrets", len(hits) == 1, f"matched {hits}")
        # a top-level env: is read by every job, including any without the Environment line
        top_env = doc.get("env") or {}
        print(f"     B3 {n}: examined {len(top_env)} top-level env entr(ies)")
        check(f"B3 {n}: no top-level env: entry reads a secret",
              not reads_secrets(json.dumps(top_env)), f"top-level env is {top_env!r}")
        for j in hits:
            check(f"B3 {n}: secret-reading job {j} carries the environment line",
                  doc["jobs"][j].get("environment") == ENV_EXPR,
                  f"jobs.{j}.environment is {doc['jobs'][j].get('environment')!r}")
        d = docs[n]
        check(f"B4 {n}: page names `github_environment`", "`github_environment`" in d)
        check(f"B4 {n}: page holds the keep-the-token-only-there sentence",
              "Keep the token only in the Environment, under a name that no repository or "
              "organisation secret has." in d)
        check(f"B4 {n}: page says a missing Environment is created with no rule",
              "creates a missing or mistyped Environment with no rule" in d)
        check(f"B4 {n}: page says no OIDC login is possible", "No OIDC login is possible" in d)
    print(f"     B3 total: examined {examined} job(s), matched {matched_total}")
    raw = (ROOT / "docs" / "deploy-cloudflare-worker.md").read_text()
    sect = re.search(r"^## Running in a GitHub Environment\n(.*?)(?=^## |\Z)", raw, re.S | re.M)
    check("B4 worker page has a 'Running in a GitHub Environment' section", sect is not None)
    check("B4 worker page names `wrangler_environment` inside that section",
          sect is not None and "`wrangler_environment`" in sect.group(1))
    # guard: today's literals stay
    pg, wk = (loaded[n] for n in names)
    check("guard pages concurrency group",
          pg["concurrency"]["group"] == "pages-deploy-${{ inputs.project_name }}-${{ inputs.branch }}",
          pg["concurrency"])
    check("guard pages cancel-in-progress is true", pg["concurrency"]["cancel-in-progress"] is True)
    check("guard worker concurrency group",
          wk["concurrency"]["group"] == "cf-worker-deploy-${{ inputs.worker_name || "
          "inputs.worker_directory }}-${{ inputs.wrangler_environment }}", wk["concurrency"])
    check("guard worker cancel-in-progress is false", wk["concurrency"]["cancel-in-progress"] is False)
    for n in names:
        doc = loaded[n]
        check(f"guard {n}: top-level permissions are exactly contents: read",
              doc.get("permissions") == {"contents": "read"}, doc.get("permissions"))
        check(f"guard {n}: no job has its own permissions",
              not [j for j, b in doc["jobs"].items() if "permissions" in b])
        mixed = [st.get("name") for b in doc["jobs"].values() for st in b.get("steps", [])
                 if "github_environment" in json.dumps(st) and "wrangler_environment" in json.dumps(st)]
        check(f"guard {n}: no step compares the two environment inputs", not mixed, mixed)


def cf_token_verify_cases():
    """docs/rotate-cloudflare-token.md 'When the verify step fails': name the cause it can tell."""
    body = extract_step(CFTOKEN, "check", "Verify current CF API token is still valid")
    print("rotate-cloudflare-token · Verify current CF API token is still valid")

    r = run_cf_verify_step(body)
    check("active token passes", r["rc"] == 0 and r["outputs"].get("token_status") == "active",
          r["out"])

    r = run_cf_verify_step(body, token="")
    check("empty secret fails", r["rc"] != 0, r["out"])
    check("empty secret says the secret is empty", "is empty" in r["out"], r["out"])
    check("empty secret never calls Cloudflare", r["curls"] == 0, r["curls"])

    malformed = ('{"success":false,"errors":[{"code":6003,"message":"Invalid request headers",'
                 '"error_chain":[{"code":6111,"message":"Invalid format for Authorization header"}]}]}')
    r = run_cf_verify_step(body, status="400", payload=malformed)
    check("6003/6111 fails", r["rc"] != 0, r["out"])
    check("6003/6111 names the malformed Authorization header",
          "Authorization header" in r["out"] and "malformed" in r["out"], r["out"])
    check("6003/6111 names the Global API Key cause", "Global API Key" in r["out"], r["out"])
    check("6003/6111 does not blame expiry", "expired" not in r["out"], r["out"])
    check("6003/6111 lists Cloudflare's codes, chain included",
          "6003: Invalid request headers" in r["out"]
          and "6111: Invalid format for Authorization header" in r["out"], r["out"])

    invalid = '{"success":false,"errors":[{"code":1000,"message":"Invalid API Token"}]}'
    r = run_cf_verify_step(body, status="401", payload=invalid)
    check("other non-200 fails", r["rc"] != 0, r["out"])
    check("other non-200 says expired/revoked/invalid", "expired, revoked or invalid" in r["out"],
          r["out"])
    check("other non-200 lists Cloudflare's code", "1000: Invalid API Token" in r["out"], r["out"])
    check("other non-200 does not claim a malformed header", "malformed" not in r["out"], r["out"])

    r = run_cf_verify_step(body, status="000", payload="")
    check("unreachable / non-JSON body still fails cleanly",
          r["rc"] != 0 and "HTTP 000" in r["out"], r["out"])

    r = run_cf_verify_step(body, payload='{"result":{"status":"disabled"}}')
    check("non-active status fails naming it", r["rc"] != 0 and "'disabled'" in r["out"], r["out"])


def run_cf_validate_step(body, **kw):
    env = {"MODE": "", "SERVICE": "", "RUN_URL": "", "WIF": "", "SA": "", "PROJECT": ""}
    env.update({k.upper(): v for k, v in kw.items()})
    return _run_body(body, env)


def run_cf_runurl_step(body, *, run_url="", service="svc", live_url="https://svc-x-as.a.run.app"):
    gcloud = ('#!/usr/bin/env bash\n'
              + (f'printf "%s\\n" "{live_url}"\n' if live_url else '')
              + 'exit 0\n')
    return _run_body(body,
                     {"RUN_URL": run_url, "SERVICE": service,
                      "REGION": "r", "PROJECT": "p"},
                     stubs={"gcloud": gcloud})


def run_cf_originrule_step(body, *, existing_rules=None, ruleset_exists=True,
                           host="img.example.com", run_url="svc-new-as.a.run.app",
                           dry="false"):
    """Drive the Origin Rule splice against a stubbed Cloudflare API.

    The stub records the PUT/POST body so the test can assert what would actually be sent —
    the splice is read-modify-write of the whole zone entrypoint, so a mistake silently
    deletes other people's rules rather than erroring.
    """
    if existing_rules is None:
        existing_rules = []
    get_payload = json.dumps({"success": ruleset_exists,
                              "result": {"rules": existing_rules}})
    curl = (
        '#!/usr/bin/env bash\n'
        'method=GET; data=""\n'
        'while [ $# -gt 0 ]; do\n'
        '  case "$1" in\n'
        '    -X) method="$2"; shift 2;;\n'
        '    -d) data="$2"; shift 2;;\n'
        '    *) shift;;\n'
        '  esac\n'
        'done\n'
        'if [ "$method" = "GET" ]; then\n'
        "  cat <<'JSON'\n" + get_payload + "\nJSON\n"
        'else\n'
        '  printf "%s" "$data" > "$SENT_FILE"\n'
        '  printf "%s\\n" "$method" > "$SENT_METHOD"\n'
        '  echo \'{"success":true}\'\n'
        'fi\n'
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        r = _run_body(body,
                      {"CF_API_TOKEN": "t", "ZONE_ID": "z", "HOST": host,
                       "RUN_URL": run_url, "DRY": dry, "VERSION": "vTEST",
                       "SENT_FILE": str(tmp / "sent.json"),
                       "SENT_METHOD": str(tmp / "method.txt")},
                      stubs={"curl": curl})
        sent = tmp / "sent.json"
        meth = tmp / "method.txt"
        r["sent"] = json.loads(sent.read_text()) if sent.exists() and sent.read_text().strip() else None
        r["method"] = meth.read_text().strip() if meth.exists() else None
        return r


def run_cf_dns_step(body, *, mode="dns-only", existing_id="", dry="false"):
    get_payload = json.dumps({"success": True,
                              "result": ([{"id": existing_id}] if existing_id else [])})
    curl = (
        '#!/usr/bin/env bash\n'
        'method=GET; data=""\n'
        'while [ $# -gt 0 ]; do\n'
        '  case "$1" in\n'
        '    -X) method="$2"; shift 2;;\n'
        '    -d) data="$2"; shift 2;;\n'
        '    *) shift;;\n'
        '  esac\n'
        'done\n'
        'if [ "$method" = "GET" ]; then\n'
        "  cat <<'JSON'\n" + get_payload + "\nJSON\n"
        'else\n'
        '  printf "%s" "$data" > "$SENT_FILE"\n'
        '  printf "%s\\n" "$method" > "$SENT_METHOD"\n'
        '  echo \'{"success":true}\'\n'
        'fi\n'
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        r = _run_body(body,
                      {"CF_API_TOKEN": "t", "ZONE_ID": "z", "HOST": "img.example.com",
                       "MODE": mode, "RUN_URL": "svc-x-as.a.run.app", "DRY": dry,
                       "SENT_FILE": str(tmp / "sent.json"),
                       "SENT_METHOD": str(tmp / "method.txt")},
                      stubs={"curl": curl})
        sent = tmp / "sent.json"
        meth = tmp / "method.txt"
        r["sent"] = json.loads(sent.read_text()) if sent.exists() and sent.read_text().strip() else None
        r["method"] = meth.read_text().strip() if meth.exists() else None
        return r


def _cf_curl_stub(get_payload_by_kind):
    """A curl stub that answers GETs from a lookup table and records every mutation.

    get_payload_by_kind maps a substring of the URL to the JSON body to return, so one stub
    can serve both the dns_records lookups and the ruleset entrypoint.
    """
    branches = "".join(
        f'  case "$url" in *{frag}*) cat <<\'JSON\'\n{payload}\nJSON\n  return 0;; esac\n'
        for frag, payload in get_payload_by_kind.items())
    return (
        '#!/usr/bin/env bash\n'
        'method=GET; data=""; url=""\n'
        'while [ $# -gt 0 ]; do\n'
        '  case "$1" in\n'
        '    -X) method="$2"; shift 2;;\n'
        '    -d) data="$2"; shift 2;;\n'
        '    --data-urlencode) shift 2;;\n'
        '    -H) shift 2;;\n'
        '    -*) shift;;\n'
        '    *) url="$1"; shift;;\n'
        '  esac\n'
        'done\n'
        'answer() {\n' + branches +
        '  echo \'{"success":true,"result":[]}\'\n'
        '}\n'
        'if [ "$method" = "GET" ]; then\n'
        '  answer\n'
        'else\n'
        '  printf "%s\\t%s\\t%s\\n" "$method" "$url" "$data" >> "$SENT_FILE"\n'
        '  echo \'{"success":true,"result":{"rules":[]}}\'\n'
        'fi\n'
    )


def _sent_rows(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        m, u, d = parts[0], parts[1], parts[2]
        rows.append({"method": m, "url": u,
                     "body": json.loads(d) if d.strip().startswith("{") else d})
    return rows


def run_cfdns_records_step(body, *, records, existing=None, dry="false", zone="example.com"):
    """Drive the record convergence against a stubbed Cloudflare API."""
    payload = json.dumps({"success": True, "result": existing or []})
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sent = tmp / "sent.tsv"
        r = _run_body(body,
                      {"CF_API_TOKEN": "t", "ZONE_ID": "z", "ZONE_NAME": zone,
                       "RECORDS": json.dumps(records), "DRY": dry,
                       "SENT_FILE": str(sent)},
                      stubs={"curl": _cf_curl_stub({"dns_records": payload})})
        r["sent"] = _sent_rows(sent)
        return r


def run_cfdns_rules_step(body, *, rules, existing_rules=None, ruleset_exists=True,
                         prune="false", dry="false"):
    payload = json.dumps({"success": ruleset_exists,
                          "result": {"rules": existing_rules or []}})
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sent = tmp / "sent.tsv"
        r = _run_body(body,
                      {"CF_API_TOKEN": "t", "ZONE_ID": "z", "RULES": json.dumps(rules),
                       "PRUNE": prune, "DRY": dry, "VERSION": "vTEST",
                       "SENT_FILE": str(sent)},
                      stubs={"curl": _cf_curl_stub({"entrypoint": payload})})
        r["sent"] = _sent_rows(sent)
        return r


def run_crupdate_apply_step(body, **kw):
    """Drive cloud-run-update's argument assembly against a gcloud stub that records argv."""
    env = {"SERVICE": "svc", "PROJECT": "p", "REGION": "r", "RUNTIME_SA": "",
           "ENV_VARS": "", "ENV_MODE": "update", "CLEAR_ENV": "false",
           "SECRETS": "", "SEC_MODE": "update", "LABELS": "", "PORT": "", "CPU": "",
           "MEMORY": "", "CONCURRENCY": "", "MIN_INST": "", "MAX_INST": "", "BOOST": "",
           "REQ_TIMEOUT": "", "PROBE": "", "EXTRA": "", "DRY": "false"}
    env.update({k.upper(): v for k, v in kw.items()})
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        argv = tmp / "argv.txt"
        gcloud = ('#!/usr/bin/env bash\n'
                  'if [ "$3" = "describe" ]; then echo "https://svc-x.a.run.app"; exit 0; fi\n'
                  'printf "%s\\n" "$@" > "$ARGV_FILE"\n'
                  'exit 0\n')
        env["ARGV_FILE"] = str(argv)
        r = _run_body(body, env, stubs={"gcloud": gcloud})
        r["argv"] = argv.read_text().splitlines() if argv.exists() else []
        return r


# --- validate-alerts: the offline lint and the two query-execution layers -----

CHANNEL_OK = ("type: email\n"
              "displayName: Ops\n"
              "labels:\n"
              "  email_address: ops@example.com\n")


DOC_OK = ("The API is returning 5xx above the error budget. Impact: callers see "
          "failures. Check the newest Cloud Run revision first, then the database "
          "connection pool. Runbook: infra/docs/dr-runbook.md.")


def policy_yaml(condition: str, *, name="Test policy", documentation=DOC_OK,
                auto_close="1800s") -> str:
    """A policy that passes every rule in the lint except what `condition` breaks.

    `documentation` and `auto_close` are parameterised because the actionability
    rules are the one thing every OTHER test here needs to satisfy silently --
    they are the must-stay-silent half of that gate's burn-in.
    """
    doc = ""
    if documentation is not None:
        body = documentation.replace("\n", " ")
        doc = "documentation:\n" f"  content: {body!r}\n" "  mimeType: text/markdown\n"
    strategy = "alertStrategy:\n" + (f"  autoClose: {auto_close}\n" if auto_close else "")
    return (f"displayName: {name}\n"
            "combiner: OR\n"
            f"{doc}"
            "notificationChannels:\n"
            "  - NOTIFICATION_CHANNEL_PLACEHOLDER\n"
            "conditions:\n"
            f"{condition}"
            f"{strategy}")


PROMQL_COND = ("  - displayName: promql\n"
               "    conditionPrometheusQueryLanguage:\n"
               "      query: |\n"
               "        rate(consumer_reconciler_runs_total{status=\"failed\"}[5m]) > 0\n"
               "      duration: 300s\n")

MQL_COND = ("  - displayName: mql\n"
            "    conditionMonitoringQueryLanguage:\n"
            "      query: |\n"
            "        fetch cloud_run_revision | metric 'run.googleapis.com/request_count'\n"
            "      duration: 300s\n")


def _nul_pairs(path: Path):
    """Read the NUL-delimited (file, query) pairs the lint hands the exec layers."""
    if not path.exists():
        return None
    parts = path.read_bytes().split(b"\x00")[:-1]
    return [(parts[i].decode(), parts[i + 1].decode()) for i in range(0, len(parts), 2)]


def run_alerts_lint_step(body: str, policies: dict, *, channel=CHANNEL_OK):
    """Execute the offline lint over a synthetic alerts dir."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        adir = tmp / "infra" / "alerts"
        adir.mkdir(parents=True)
        if channel is not None:
            (adir / "email-channel.yaml").write_text(channel)
        for fname, text in policies.items():
            (adir / fname).write_text(text)
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env.update(ALERTS_DIR="infra/alerts", CHANNEL_FILE="email-channel.yaml",
                   POLICY_GLOB="policy-*.yaml", RUNNER_TEMP=str(tmp),
                   GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        outs = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr, "outputs": outs,
                "promql": _nul_pairs(tmp / "promql_queries.txt"),
                "mql": _nul_pairs(tmp / "mql_queries.txt")}


def _run_exec_layer(body: str, *, queries, qfile, statuses, bodies, token, write_qfile=True):
    """Execute one query-execution layer against a stubbed curl.

    queries:  (file, query) pairs, as the lint would have written them
    qfile:    name of the NUL-delimited list the layer reads
    statuses: per-call HTTP code, last value repeats
    bodies:   per-call response JSON, last value repeats
    write_qfile: False leaves the list ABSENT — "the lint never ran", which must
                 not read as "zero queries, all fine"
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stub = tmp / "bin"
        stub.mkdir()
        bd = tmp / "bodies"
        bd.mkdir()
        for i, b in enumerate(bodies, 1):
            (bd / str(i)).write_text(b)
        n = tmp / "n"
        n.write_text("0")
        (stub / "curl").write_text(f"""#!/usr/bin/env bash
i=$(cat {n}); i=$((i+1)); echo "$i" > {n}
printf '%s\\n' "$@" >> {tmp}/argv.txt
statuses=({" ".join(statuses)})
idx=$((i-1)); last=$(( ${{#statuses[@]}} - 1 )); [ $idx -gt $last ] && idx=$last
out=""; prev=""
for a in "$@"; do [ "$prev" = "-o" ] && out="$a"; prev="$a"; done
b={bd}/$((idx+1)); [ -f "$b" ] || b={bd}/$(ls {bd} | sort -n | tail -1)
cp "$b" "$out"
printf '%s' "${{statuses[$idx]}}"
""")
        (stub / "curl").chmod(0o755)
        if write_qfile:
            with open(tmp / qfile, "wb") as fh:
                for f, q in queries:
                    fh.write(f.encode() + b"\x00" + q.encode() + b"\x00")
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(ACCESS_TOKEN=token, GCP_PROJECT="proj", RUNNER_TEMP=str(tmp),
                   GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        outs = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
        argv = (tmp / "argv.txt")
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr, "outputs": outs,
                "calls": int(n.read_text().strip() or 0),
                "argv": argv.read_text() if argv.exists() else ""}


def run_promql_step(body: str, *, queries, statuses=("200",), bodies=None, **kw):
    return _run_exec_layer(
        body, queries=queries, qfile="promql_queries.txt", statuses=statuses,
        bodies=bodies or ['{"status":"success","data":{"resultType":"vector","result":[]}}'],
        token=kw.pop("token", "t"), **kw)


def run_mql_step(body: str, *, queries, statuses=("200",), bodies=None, **kw):
    return _run_exec_layer(
        body, queries=queries, qfile="mql_queries.txt", statuses=statuses,
        bodies=bodies or ['{"timeSeriesData":[]}'],
        token=kw.pop("token", "t"), **kw)


# --- bootstrap-alerts: displayName extraction must be format-agnostic --------
#
# The applier and validate-alerts' linter must agree on what a policy file IS.
# They did not: the linter parsed with yaml.safe_load (which accepts JSON) while
# the applier scraped `displayName` with a column-0-anchored awk match, so a JSON
# policy set passed the gate and then failed the apply with "No displayName
# found" -- naming the one field that was plainly present. `policy_glob` is a
# caller-settable input and gcloud's --policy-from-file takes JSON, so JSON is a
# supported path, not a misuse. These tests execute both step bodies as shipped.

CHANNEL_JSON = json.dumps({
    "type": "email",
    "displayName": "Ops",
    "labels": {"email_address": "ops@example.com"},
}, indent=2)


def policy_json(name="Test policy") -> str:
    return json.dumps({
        "displayName": name,
        "combiner": "OR",
        "notificationChannels": ["NOTIFICATION_CHANNEL_PLACEHOLDER"],
        "conditions": [],
        "alertStrategy": {"autoClose": "1800s"},
    }, indent=2)


def _bootstrap_gcloud(tmp: Path, existing, managed_live=None) -> Path:
    """A gcloud stub that reports `existing` displayNames as already present,
    and answers the label-filtered `--format=json` policy list from
    `managed_live` (a list of full live-policy dicts, each carrying
    userLabels.alertgen_owner / rule_id / spec_hash and, optionally,
    mutationRecord.mutatedBy) -- this is how managed-policy identification is
    exercised without a real Monitoring API."""
    (tmp / "existing.txt").write_text("\n".join(existing) + "\n")
    (tmp / "managed_live.json").write_text(json.dumps(managed_live or []))
    filt = tmp / "filter_managed.py"
    filt.write_text(
        "import json, re, sys\n"
        "f = sys.argv[1]\n"
        "live = json.load(open(sys.argv[2]))\n"
        "m_owner = re.search(r'alertgen_owner=\"([^\"]*)\"', f)\n"
        "m_rule = re.search(r'rule_id=\"([^\"]*)\"', f)\n"
        "owner = m_owner.group(1) if m_owner else ''\n"
        "rule = m_rule.group(1) if m_rule else ''\n"
        "matches = [p for p in live\n"
        "           if (p.get('userLabels') or {}).get('alertgen_owner') == owner\n"
        # startswith, not ==: models a gcloud filter that word-matches rather than
        # compares, so the applier's own exact re-check is what gets tested.
        "           and (p.get('userLabels') or {}).get('rule_id', '').startswith(rule)]\n"
        "print(json.dumps(matches))\n"
    )
    stub = tmp / "bin"
    stub.mkdir(exist_ok=True)
    g = stub / "gcloud"
    g.write_text(
        "#!/usr/bin/env bash\n"
        f'printf "%s\\n" "$*" >> "{tmp}/argv.txt"\n'
        # `alpha monitoring {policies,channels} list` -> $4
        'if [ "$4" = "list" ]; then\n'
        '  f=""; fmt=""\n'
        '  for a in "$@"; do case "$a" in --filter=*) f="${a#--filter=}";; --format=*) fmt="${a#--format=}";; esac; done\n'
        '  if [ "$fmt" = "json" ]; then\n'
        f'    python3 "{tmp}/filter_managed.py" "$f" "{tmp}/managed_live.json"\n'
        '    exit 0\n'
        '  fi\n'
        '  while IFS= read -r e; do\n'
        '    [ -n "$e" ] || continue\n'
        '    case "$f" in *"$e"*) echo "projects/p/x/1"; exit 0;; esac\n'
        f'  done < "{tmp}/existing.txt"\n'
        '  exit 0\n'
        'fi\n'
        'if [ "$4" = "create" ]; then echo "projects/p/x/created"; exit 0; fi\n'
        'exit 0\n')
    g.chmod(0o755)
    return stub


def _bootstrap_run(body, files, env_extra, *, existing=(), managed_live=None):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        adir = tmp / "infra" / "alerts"
        adir.mkdir(parents=True)
        for fname, text in files.items():
            (adir / fname).write_text(text)
        stub = _bootstrap_gcloud(tmp, existing, managed_live=managed_live)
        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="proj", ALERTS_DIR="infra/alerts",
                   RUNNER_TEMP=str(tmp), GITHUB_OUTPUT=str(out))
        env.update({k: str(v) for k, v in env_extra.items()})
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        outs = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
        argv = tmp / "argv.txt"
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "outputs": outs,
                "argv": argv.read_text() if argv.exists() else ""}


def run_bootstrap_channel_step(body, *, channel, channel_file="email-channel.yaml",
                               existing=(), dry_run="false"):
    return _bootstrap_run(body, {channel_file: channel},
                          {"CHANNEL_FILE": channel_file, "DRY_RUN": dry_run},
                          existing=existing)


def run_bootstrap_apply_step(body, policies, *, policy_glob="policy-*.yaml",
                             force_update="false", existing=(), managed_live=None,
                             dry_run="false", applier_sa="applier@proj.iam.gserviceaccount.com"):
    return _bootstrap_run(body, policies,
                          {"POLICY_GLOB": policy_glob, "FORCE_UPDATE": force_update,
                           "CHANNEL_NAME": "projects/p/notificationChannels/9",
                           "DRY_RUN": dry_run, "APPLIER_SA": applier_sa},
                          existing=existing, managed_live=managed_live)


# A managed (alertgen-rendered) policy fixture, matching render_gmp.py's shape.
def managed_policy_json(*, name="HTTP 5xx error ratio", owner="acme_app",
                        rule="gofr-http-server-error_ratio", spec_hash="0123456789abcdef",
                        combiner="OR"):
    return json.dumps({
        "displayName": name,
        "combiner": combiner,
        "notificationChannels": ["NOTIFICATION_CHANNEL_PLACEHOLDER"],
        "documentation": {"content": "x" * 90, "mimeType": "text/markdown"},
        "conditions": [{
            "displayName": "error ratio",
            "conditionPrometheusQueryLanguage": {
                "query": "up", "duration": "600s", "evaluationInterval": "60s",
            },
        }],
        "alertStrategy": {"autoClose": "1800s"},
        "userLabels": {
            "managed_by": "alertgen", "alertgen_owner": owner, "rule_id": rule,
            "spec_hash": spec_hash, "catalog_version": "1-0-0",
        },
    }, indent=2)


def live_managed_policy(*, name="projects/p/alertPolicies/123", owner="acme_app",
                        rule="gofr-http-server-error_ratio", spec_hash="0123456789abcdef",
                        mutated_by="", combiner="OR", display="HTTP 5xx error ratio",
                        channels=("projects/p/notificationChannels/9",), extra_conditions=0):
    # Mirrors managed_policy_json() field for field (plus server-filled fields), so an
    # UNEDITED live policy projects identical to the render. It lacked displayName until
    # 2026-09-23, which made identical content read as drift and let the drift test pass
    # without its edit.
    conds = [{
        "displayName": "error ratio",
        "conditionPrometheusQueryLanguage": {
            "query": "up", "duration": "600s", "evaluationInterval": "60s",
        },
    }]
    conds += [{"displayName": f"hand-added {i}",
               "conditionPrometheusQueryLanguage": {"query": "up == 0"}}
              for i in range(extra_conditions)]
    return {
        "name": name,
        "displayName": display,
        "combiner": combiner,
        "notificationChannels": list(channels),
        "documentation": {"content": "x" * 90, "mimeType": "text/markdown"},
        "conditions": conds,
        "alertStrategy": {"autoClose": "1800s"},
        "userLabels": {
            "managed_by": "alertgen", "alertgen_owner": owner, "rule_id": rule,
            "spec_hash": spec_hash, "catalog_version": "1-0-0",
        },
        "mutationRecord": {"mutatedBy": mutated_by},
    }


# --- verify-metrics-arrival: the three outcomes must stay distinguishable ----
#
# The whole design of this probe is that PASS, "no metrics have ever arrived"
# and "cannot verify" are three outcomes, not two. A probe that could not see
# must never read as a probe that is happy. These execute the shipped bodies
# against a stubbed Monitoring API and a stubbed gcloud.
DESCRIPTORS_STEP = "Verify metrics have arrived in Cloud Monitoring"
LOGS_STEP = "Check the serving revision for exporter errors"

_METRICS_CURL = r"""#!/usr/bin/env bash
out=""; prev=""; filter=""
for a in "$@"; do
  if [ "$prev" = "-o" ]; then out="$a"; fi
  case "$a" in filter=*) filter="${a#filter=}" ;; esac
  prev="$a"
done
echo "$filter" >> %(tmp)s/filters.txt
if [ -z "$filter" ]; then
  cp %(tmp)s/control.json "$out"
  cat %(tmp)s/control.status
  exit 0
fi
# filter is: metric.type = starts_with("<prefix>")
p="${filter#*starts_with(\"}"; p="${p%%\"*}"
key=$(printf '%%s' "$p" | tr -c 'A-Za-z0-9' '_')
if [ -f "%(tmp)s/prefixes/$key.json" ]; then
  cp "%(tmp)s/prefixes/$key.json" "$out"
else
  echo '{"metricDescriptors":[]}' > "$out"
fi
if [ -f "%(tmp)s/prefixes/$key.status" ]; then
  cat "%(tmp)s/prefixes/$key.status"
else
  printf '200'
fi
"""


def _descriptors_json(n: int) -> str:
    return json.dumps({"metricDescriptors": [{"type": f"m{i}"} for i in range(n)]})


def run_descriptors_step(body: str, *, control=1, control_status="200",
                         prefix_counts=None, prefix_statuses=None,
                         prefixes=None, token="t", project="proj"):
    """Execute the descriptor probe against a stubbed metricDescriptors.list.

    control:        number of descriptors the UNFILTERED control call returns
    control_status: HTTP code for that call
    prefix_counts:  {prefix: n} for the filtered calls; absent prefix => 0
    prefix_statuses:{prefix: http} overrides for the filtered calls
    """
    prefix_counts = prefix_counts or {}
    prefix_statuses = prefix_statuses or {}
    if prefixes is None:
        prefixes = ["prometheus.googleapis.com/", "workload.googleapis.com/",
                    "custom.googleapis.com/", "external.googleapis.com/"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "prefixes").mkdir()
        if control_status == "200":
            (tmp / "control.json").write_text(_descriptors_json(control))
        else:
            (tmp / "control.json").write_text(
                json.dumps({"error": {"message": "denied by policy"}}))
        (tmp / "control.status").write_text(control_status)

        def key(p):
            return "".join(c if c.isalnum() else "_" for c in p)

        for p, n in prefix_counts.items():
            (tmp / "prefixes" / f"{key(p)}.json").write_text(_descriptors_json(n))
        for p, st in prefix_statuses.items():
            (tmp / "prefixes" / f"{key(p)}.status").write_text(st)
            if st != "200":
                (tmp / "prefixes" / f"{key(p)}.json").write_text(
                    json.dumps({"error": {"message": "bad filter"}}))

        stub = tmp / "bin"
        stub.mkdir()
        (stub / "curl").write_text(_METRICS_CURL % {"tmp": tmp})
        (stub / "curl").chmod(0o755)

        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(ACCESS_TOKEN=token, GCP_PROJECT=project,
                   METRIC_PREFIXES=",".join(prefixes),
                   RUNNER_TEMP=str(tmp), GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        filters = tmp / "filters.txt"
        return {
            "rc": proc.returncode,
            "out": proc.stdout + proc.stderr,
            "outputs": dict(l.split("=", 1) for l in out.read_text().splitlines()
                            if "=" in l),
            "filters": [l for l in (filters.read_text().splitlines()
                                    if filters.exists() else []) if l],
        }


_METRICS_GCLOUD = r"""#!/usr/bin/env bash
if [ "$1" = "run" ]; then
  cat %(tmp)s/service_fixture.json
  exit %(describe_rc)s
fi
if [ "$1" = "logging" ]; then
  filter="$3"
  echo "$filter" > %(tmp)s/log_filter.txt
  while IFS= read -r rev; do
    [ -n "$rev" ] || continue
    case "$filter" in
      *"\"$rev\""*) echo "2026-09-18T12:00:00Z" ;;
    esac
  done < %(tmp)s/error_revisions.txt
  exit %(read_rc)s
fi
exit 1
"""


def run_logs_step(body: str, *, serving="rev-002", traffic=None,
                  error_revisions=(), describe_rc=0, read_rc=0,
                  service="api", region="asia-south1", pattern="failed to upload metrics",
                  lookback=15):
    """Execute the serving-revision log check against a stubbed gcloud.

    traffic:         explicit .status.traffic list; defaults to 100% on `serving`
    error_revisions: revisions whose logs contain the error pattern. The stub
                     answers on the revision named IN THE FILTER, so a hit on a
                     superseded revision is only seen if the step grepped it.
    """
    if traffic is None:
        traffic = [{"revisionName": serving, "percent": 100}]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # NOT "service.json": the step redirects describe's stdout to that path, so a
        # fixture living there would be truncated before the stub could read it.
        (tmp / "service_fixture.json").write_text(
            json.dumps({"status": {"traffic": traffic}}))
        (tmp / "error_revisions.txt").write_text("\n".join(error_revisions) + "\n")
        stub = tmp / "bin"
        stub.mkdir()
        (stub / "gcloud").write_text(_METRICS_GCLOUD % {
            "tmp": tmp, "describe_rc": describe_rc, "read_rc": read_rc})
        (stub / "gcloud").chmod(0o755)

        out = tmp / "gh_output"
        out.write_text("")
        env = dict(os.environ)
        env["PATH"] = f"{stub}:{env['PATH']}"
        env.update(GCP_PROJECT="proj", CLOUD_RUN_SERVICE=service, REGION=region,
                   LOG_ERROR_PATTERN=pattern, LOG_LOOKBACK_MINUTES=str(lookback),
                   RUNNER_TEMP=str(tmp), GITHUB_OUTPUT=str(out))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            capture_output=True, text=True, env=env, cwd=tmp,
        )
        lf = tmp / "log_filter.txt"
        return {
            "rc": proc.returncode,
            "out": proc.stdout + proc.stderr,
            "outputs": dict(l.split("=", 1) for l in out.read_text().splitlines()
                            if "=" in l),
            "filter": lf.read_text() if lf.exists() else "",
        }


R2_BOOTSTRAP = ROOT / ".github" / "workflows" / "bootstrap-r2-bucket.yml"
R2_PUBLISH = ROOT / ".github" / "workflows" / "publish-r2-artifact.yml"

# A curl stand-in for the R2 workflows. Responses are keyed "METHOD path" (Cloudflare API
# prefix and query string stripped; a public URL keeps its host). Each key holds a sequence of
# [status, body]; the last entry repeats. "@UPLOADED" in a body is the last PUT payload. A
# request with no configured answer gets HTTP 599, so an unexpected call is loud. Status 0
# simulates a transport failure: curl prints 000 for %{http_code} and exits 7.
R2_CURL_STUB = r'''#!/usr/bin/env python3
import json, os, sys
d = os.environ["STUB_DIR"]
a = sys.argv[1:]
method, data, out, wfmt, url, hdrs = "GET", None, None, None, None, []
i = 0
while i < len(a):
    x = a[i]
    if x == "-X": method = a[i + 1]; i += 2
    elif x in ("-H", "--header"): hdrs.append(a[i + 1]); i += 2
    elif x in ("--max-time", "--connect-timeout", "-m", "--retry"): i += 2
    elif x in ("-d", "--data", "--data-binary", "--data-raw"):
        v = a[i + 1]
        data = open(v[1:]).read() if v.startswith("@") else v
        i += 2
    elif x == "-o": out = a[i + 1]; i += 2
    elif x == "-w": wfmt = a[i + 1]; i += 2
    elif x.startswith("-"): i += 1
    else: url = x; i += 1
bare = url.split("?")[0]
key = bare.replace("https://api.cloudflare.com/client/v4", "")
with open(d + "/curl.jsonl", "a") as f:
    f.write(json.dumps({"method": method, "key": key, "url": url, "data": data,
                        "headers": hdrs}) + "\n")
if method == "PUT":
    open(d + "/uploaded", "w").write(data or "")
resp = json.load(open(d + "/responses.json"))
rk = method + " " + key
status, body = 599, ""
if rk in resp:
    st = json.load(open(d + "/n.json")) if os.path.exists(d + "/n.json") else {}
    n = st.get(rk, 0)
    seq = resp[rk]
    status, body = seq[min(n, len(seq) - 1)]
    st[rk] = n + 1
    json.dump(st, open(d + "/n.json", "w"))
    if body == "@UPLOADED":
        body = open(d + "/uploaded").read()
elif os.environ.get("SERVE_BASE") and bare.startswith(os.environ["SERVE_BASE"]):
    p = d + "/store/" + os.environ["SERVE_BUCKET"] + "/" + bare[len(os.environ["SERVE_BASE"]):].lstrip("/")
    if os.path.isfile(p): status, body = 200, open(p).read()
    else: status, body = 404, ""
if status == 0:
    if wfmt: sys.stdout.write(wfmt.replace("%{http_code}", "000"))
    sys.exit(7)
if out: open(out, "w").write(body)
else: sys.stdout.write(body)
if wfmt: sys.stdout.write(wfmt.replace("%{http_code}", str(status)))
'''

# An `aws s3api` stand-in backed by a directory: head-object / get-object / put-object over
# <STUB_DIR>/store/<bucket>/<key>, user metadata and cache-control kept beside it.
R2_AWS_STUB = r'''#!/usr/bin/env python3
import json, os, shutil, sys
d = os.environ["STUB_DIR"]
a = sys.argv[1:]
assert a[0] == "s3api", a
cmd, opts, pos, i = a[1], {}, [], 2
while i < len(a):
    if a[i].startswith("--"): opts[a[i][2:]] = a[i + 1]; i += 2
    else: pos.append(a[i]); i += 1
b, k = opts["bucket"], opts["key"]
path, meta = f"{d}/store/{b}/{k}", f"{d}/meta/{b}/{k}.json"
with open(d + "/aws.jsonl", "a") as f:
    f.write(json.dumps({"cmd": cmd, "key": k, "cache": opts.get("cache-control"),
                        "metadata": opts.get("metadata"), "endpoint": opts.get("endpoint-url"),
                        "region": opts.get("region")}) + "\n")
if cmd in os.environ.get("STUB_DENY", "").split(","):
    sys.stderr.write("An error occurred (403) when calling the %s operation: Forbidden\n" % cmd)
    sys.exit(254)
if cmd == "put-object":
    os.makedirs(os.path.dirname(path), exist_ok=True)
    os.makedirs(os.path.dirname(meta), exist_ok=True)
    shutil.copy(opts["body"], path)
    md = dict(p.split("=", 1) for p in opts.get("metadata", "").split(",") if p)
    json.dump({"Metadata": md, "CacheControl": opts.get("cache-control", "")}, open(meta, "w"))
    print("{}")
elif not os.path.isfile(path):
    sys.stderr.write("An error occurred (%s) when calling the %s operation: not found\n"
                     % ("404" if cmd == "head-object" else "NoSuchKey",
                        "HeadObject" if cmd == "head-object" else "GetObject"))
    sys.exit(254)
elif cmd == "head-object":
    print(open(meta).read() if os.path.exists(meta) else '{"Metadata":{}}')
elif cmd == "get-object":
    shutil.copy(path, pos[0]); print("{}")
else:
    sys.stderr.write("unexpected aws command " + cmd + "\n"); sys.exit(2)
'''


def _jsonl(path):
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def run_r2_steps(workflow, job, steps, *, responses=None, store=None, artifact=None,
                 serve=None):
    """Run named steps of an R2 workflow in order, in ONE working directory.

    steps    -- [(step name, env dict)]; the run stops at the first non-zero step. A step name
                is a string (looked up in `job`) or a (job, name) pair. A missing step ends the
                run with rc 99, so it is a failed case rather than a crash.
    responses-- curl stub table (see R2_CURL_STUB).
    store    -- {"bucket/key": (content, {meta})} pre-seeded into the aws stub's bucket.
    artifact -- {relative path: content} written to $ART_DIR before the first step.
    serve    -- (public base url, bucket): curl GETs under it are answered from the store.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sd = tmp / "stub"
        sd.mkdir()
        (sd / "responses.json").write_text(json.dumps(responses or {}))
        for bk, (content, meta) in (store or {}).items():
            p = sd / "store" / bk
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
            m = sd / "meta" / (bk + ".json")
            m.parent.mkdir(parents=True, exist_ok=True)
            m.write_text(json.dumps({"Metadata": meta, "CacheControl": ""}))
        art = tmp / "artifact"
        art.mkdir()
        for rel, content in (artifact or {}).items():
            (art / rel).parent.mkdir(parents=True, exist_ok=True)
            (art / rel).write_text(content)
        bin_ = tmp / "bin"
        bin_.mkdir()
        for name, script in (("curl", R2_CURL_STUB), ("aws", R2_AWS_STUB)):
            (bin_ / name).write_text(script)
            (bin_ / name).chmod(0o755)
        env = dict(os.environ)
        env.update({"PATH": f"{bin_}:{env['PATH']}", "STUB_DIR": str(sd),
                    "GITHUB_OUTPUT": str(tmp / "out.txt"), "RUNNER_TEMP": str(tmp / "rt"),
                    "ART_DIR": str(art), "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"),
                    "AWS_ACCESS_KEY_ID": "AKID", "AWS_SECRET_ACCESS_KEY": "SECRET"})
        (tmp / "rt").mkdir()
        if serve:
            env["SERVE_BASE"], env["SERVE_BUCKET"] = serve
        res = {"rc": 0, "out": ""}
        for name, extra in steps:
            sj, sn = name if isinstance(name, tuple) else (job, name)
            try:
                body = extract_step(workflow, sj, sn)
            except (SystemExit, KeyError) as exc:
                res["rc"], res["out"] = 99, res["out"] + f"STEP NOT FOUND {sj}:{sn} ({exc})\n"
                break
            e = dict(env)
            e.update({k: str(v) for k, v in extra.items()})
            proc = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
                                  capture_output=True, text=True, env=e, cwd=tmp)
            res["rc"], res["out"] = proc.returncode, res["out"] + proc.stdout + proc.stderr
            if proc.returncode:
                break
        o = tmp / "out.txt"
        res["outputs"] = dict(l.split("=", 1) for l in o.read_text().splitlines()
                              if "=" in l) if o.exists() else {}
        res["curl"] = _jsonl(sd / "curl.jsonl")
        res["aws"] = _jsonl(sd / "aws.jsonl")
        res["store"] = {str(p.relative_to(sd / "store")): p.read_text()
                        for p in (sd / "store").rglob("*") if p.is_file()} \
            if (sd / "store").exists() else {}
        res["meta"] = {str(p.relative_to(sd / "meta"))[:-5]: json.loads(p.read_text())
                       for p in (sd / "meta").rglob("*.json")} if (sd / "meta").exists() else {}
        res["summary"] = (tmp / "summary.md").read_text() if (tmp / "summary.md").exists() else ""
        return res


def ok_json(result):
    return [200, json.dumps({"success": True, "errors": [], "result": result})]


def r2_bootstrap_cases():
    acct, zone = "a" * 32, "b" * 32
    bk = f"/accounts/{acct}/r2/buckets/bkt"
    base_env = {"ACCOUNT_ID": acct, "BUCKET": "bkt", "DOMAIN": "downloads.example.com",
                "ZONE_ID": zone, "JURISDICTION": "default", "LOCATION_HINT": "",
                "CF_API_TOKEN": "tok", "PROBE_TIMEOUT": "2", "PROBE_POLL": "0",
                "RUN_ID": "77", "RUN_ATTEMPT": "2"}

    def step(name, responses=None, **env):
        e = dict(base_env)
        e.update(env)
        return run_r2_steps(R2_BOOTSTRAP, "bootstrap", [(name, e)], responses=responses)

    def sent(r, method):
        return [c for c in r["curl"] if c["method"] == method]

    def sent_body(r, method):
        c = sent(r, method)
        return json.loads(c[0]["data"]) if c and c[0]["data"] else {}

    print("bootstrap-r2-bucket · Validate the inputs")
    v = "Validate the inputs"
    check("valid inputs pass", step(v)["rc"] == 0)
    for label, over in (("a short account id", {"ACCOUNT_ID": "abc"}),
                        ("an upper-case bucket name", {"BUCKET": "Bad_Name"}),
                        ("a 2-char bucket name", {"BUCKET": "ab"}),
                        ("an unknown jurisdiction", {"JURISDICTION": "mars"}),
                        ("an unknown location hint", {"LOCATION_HINT": "moon"}),
                        ("a domain with a scheme", {"DOMAIN": "https://downloads.example.com"}),
                        ("a domain with a path", {"DOMAIN": "downloads.example.com/x"}),
                        ("a short zone id", {"ZONE_ID": "zz"}),
                        ("a non-numeric probe timeout", {"PROBE_TIMEOUT": "soon"})):
        r = step(v, **over)
        check(f"rejects {label}", r["rc"] != 0 and "::error::" in r["out"], r["out"])

    print("bootstrap-r2-bucket · Ensure the bucket")
    b = "Ensure the bucket"
    created = {f"GET {bk}": [[404, '{"success":false,"errors":[{"code":10006}]}']],
               f"POST /accounts/{acct}/r2/buckets": [ok_json({"name": "bkt"})]}
    r = step(b, created)
    check("a missing bucket is created", r["rc"] == 0 and len(sent(r, "POST")) == 1, r["out"])
    check("and reported as created", r["outputs"].get("bucket_created") == "true", r["outputs"])
    check("the create body names the bucket and sends no location hint",
          sent_body(r, "POST") == {"name": "bkt"}, sent(r, "POST"))
    r = step(b, created, LOCATION_HINT="weur", JURISDICTION="eu")
    check("a location hint rides in the create body",
          sent_body(r, "POST").get("locationHint") == "weur", r["curl"])
    check("a non-default jurisdiction sets cf-r2-jurisdiction on every call",
          all("cf-r2-jurisdiction: eu" in c["headers"] for c in r["curl"]), r["curl"])
    r = step(b, created)
    check("the default jurisdiction sends no jurisdiction header",
          not any("jurisdiction" in " ".join(c["headers"]) for c in r["curl"]), r["curl"])
    r = step(b, {f"GET {bk}": [ok_json({"name": "bkt"})]})
    check("an existing bucket is left alone", r["rc"] == 0 and not sent(r, "POST"), r["out"])
    check("and reported as not created", r["outputs"].get("bucket_created") == "false",
          r["outputs"])
    r = step(b, {f"GET {bk}": [[500, '{"success":false,"errors":[{"message":"boom"}]}']]})
    check("a 500 on the lookup stops the run without creating",
          r["rc"] != 0 and not sent(r, "POST") and "boom" in r["out"], r["out"])
    r = step(b, {**created, f"POST /accounts/{acct}/r2/buckets": [
        [200, '{"success":false,"errors":[{"message":"no permission"}]}']]})
    check("success:false on a call fails and prints Cloudflare's text",
          r["rc"] != 0 and "no permission" in r["out"], r["out"])

    print("bootstrap-r2-bucket · Ensure the custom domain")
    d = "Ensure the custom domain"
    dk = f"{bk}/domains/custom"
    dom = {"domain": "downloads.example.com", "enabled": True, "zoneId": zone}
    r = step(d, {f"GET {dk}": [ok_json({"domains": []})], f"POST {dk}": [ok_json(dom)]})
    body = sent_body(r, "POST")
    check("an absent domain is attached", r["rc"] == 0 and len(sent(r, "POST")) == 1, r["out"])
    check("with domain, zoneId and enabled in the body",
          body == {"domain": "downloads.example.com", "zoneId": zone, "enabled": True}, body)
    check("and reported as attached", r["outputs"].get("domain_attached") == "true", r["outputs"])
    r = step(d, {f"GET {dk}": [ok_json({"domains": [dom]})]})
    check("an attached enabled domain changes nothing",
          r["rc"] == 0 and not sent(r, "POST") and not sent(r, "PUT"), r["out"])
    check("and is reported as not attached", r["outputs"].get("domain_attached") == "false",
          r["outputs"])
    off = dict(dom, enabled=False)
    r = step(d, {f"GET {dk}": [ok_json({"domains": [off]})],
                 f"PUT {dk}/downloads.example.com": [ok_json(dom)]})
    check("a disabled domain is re-enabled",
          r["rc"] == 0 and len(sent(r, "PUT")) == 1
          and sent_body(r, "PUT") == {"enabled": True}, r["out"])
    check("and counts as changed", r["outputs"].get("domain_attached") == "true", r["outputs"])
    other = dict(dom, zoneId="c" * 32)
    r = step(d, {f"GET {dk}": [ok_json({"domains": [other]})]})
    check("a domain attached under another zone fails",
          r["rc"] != 0 and "zone" in r["out"] and not sent(r, "POST") and not sent(r, "PUT"),
          r["out"])
    r = step(d, {f"GET {dk}": [ok_json({"domains": [dict(dom, domain="Downloads.Example.com")]})]})
    check("domain names compare case-insensitively",
          r["rc"] == 0 and not sent(r, "POST"), r["out"])

    print("bootstrap-r2-bucket · Ensure r2.dev is off")
    m = "Ensure r2.dev is off"
    mk = f"{bk}/domains/managed"
    r = step(m, {f"GET {mk}": [ok_json({"enabled": True, "domain": "pub-x.r2.dev"})],
                 f"PUT {mk}": [ok_json({"enabled": False})]})
    check("an enabled r2.dev URL is switched off",
          r["rc"] == 0 and len(sent(r, "PUT")) == 1
          and sent_body(r, "PUT") == {"enabled": False}, r["out"])
    check("and counts as changed", r["outputs"].get("managed_changed") == "true", r["outputs"])
    r = step(m, {f"GET {mk}": [ok_json({"enabled": False, "domain": "pub-x.r2.dev"})]})
    check("an r2.dev URL already off is not touched",
          r["rc"] == 0 and not sent(r, "PUT")
          and r["outputs"].get("managed_changed") == "false", r["out"])

    print("bootstrap-r2-bucket · Probe the public path")
    p = "Probe the public path"
    ok_obj = f"{bk}/objects/_probe-77-2.txt"
    pub = "https://downloads.example.com"
    good = {f"PUT {ok_obj}": [ok_json({})], f"DELETE {ok_obj}": [ok_json({})],
            f"GET {pub}/_probe-77-2.txt": [[200, "@UPLOADED"]],
            f"GET {pub}/": [[404, ""]]}
    r = step(p, good)
    check("a serving domain passes the probe", r["rc"] == 0, r["out"])
    check("the probe is deleted afterwards", len(sent(r, "DELETE")) == 1, r["curl"])
    check("the public GET carries a cache-buster",
          any("?cb=77-2" in c["url"] for c in r["curl"] if c["key"].endswith(".txt")
              and c["method"] == "GET"), r["curl"])
    r = step(p, {**good, f"GET {pub}/_probe-77-2.txt": [[404, ""], [404, ""], [200, "@UPLOADED"]]},
             PROBE_TIMEOUT="30", PROBE_POLL="0")
    check("a domain that is not ready yet is retried until it serves",
          r["rc"] == 0 and len(sent(r, "DELETE")) == 1, r["out"])
    r = step(p, {**good, f"GET {pub}/_probe-77-2.txt": [[404, ""]]},
             PROBE_TIMEOUT="2", PROBE_POLL="1")
    check("a domain that never serves fails the run",
          r["rc"] != 0 and "::error::" in r["out"], r["out"])
    check("and the probe is still deleted", len(sent(r, "DELETE")) == 1, r["curl"])
    r = step(p, {**good, f"GET {pub}/_probe-77-2.txt": [[200, "something else"]]},
             PROBE_TIMEOUT="2", PROBE_POLL="1")
    check("a 200 with the wrong bytes is not a pass",
          r["rc"] != 0 and len(sent(r, "DELETE")) == 1, r["out"])
    r = step(p, {**good, f"GET {pub}/": [[200, "<ListBucketResult></ListBucketResult>"]]})
    check("a public bucket listing at the root fails the run",
          r["rc"] != 0 and "listing" in r["out"], r["out"])
    check("and the probe is still deleted after a listing failure",
          len(sent(r, "DELETE")) == 1, r["curl"])
    r = step(p, {**good, f"GET {pub}/": [[403, ""]]})
    check("a 403 at the root passes", r["rc"] == 0, r["out"])
    r = step(p, {**good, f"GET {pub}/": [[0, ""]]})
    check("an unreachable root (curl transport failure, HTTP 000) is not read as a pass",
          r["rc"] != 0 and "Could not verify" in r["out"] and "HTTP 000" in r["out"], r["out"])
    r = step(p, {**good, f"GET {pub}/": [[503, ""]]})
    check("a 5xx at the root is not read as a pass",
          r["rc"] != 0 and "Could not verify" in r["out"] and "HTTP 503" in r["out"], r["out"])
    r = step(p, {f"PUT {ok_obj}": [[403, '{"success":false,"errors":[{"message":"denied"}]}']],
                 f"DELETE {ok_obj}": [[404, ""]]})
    check("a failed probe upload fails the run and names the error",
          r["rc"] != 0 and "denied" in r["out"], r["out"])
    check("deleting a probe that is not there is not an error",
          "remove it by hand" not in r["out"], r["out"])
    r = step(p, {f"PUT {ok_obj}": [[0, ""]], f"DELETE {ok_obj}": [[404, ""]]})
    check("a lost upload response fails the run",
          r["rc"] != 0 and "Uploading the probe object failed" in r["out"], r["out"])
    check("and the probe is still deleted (the object may have been stored)",
          len(sent(r, "DELETE")) == 1, r["curl"])

    print("bootstrap-r2-bucket · Summary")
    s = "Summary"
    r = step(s, BUCKET_CREATED="false", DOMAIN_ATTACHED="false", MANAGED_CHANGED="false")
    check("a converged bucket reports changed=false",
          r["rc"] == 0 and r["outputs"].get("changed") == "false", r["out"])
    r = step(s, BUCKET_CREATED="false", DOMAIN_ATTACHED="true", MANAGED_CHANGED="false")
    check("any change reports changed=true",
          r["outputs"].get("changed") == "true", r["outputs"])
    check("the public url is an output",
          r["outputs"].get("public_url") == "https://downloads.example.com", r["outputs"])


def r2_publish_cases():
    acct = "a" * 32
    pub = "https://downloads.example.com"
    base = {"ACCOUNT_ID": acct, "BUCKET": "bkt", "PREFIX": "downloads", "VERSION": "v1.2.3",
            "PUBLIC_BASE_URL": pub, "UPDATE_LATEST": "auto", "READBACK_TIMEOUT": "2",
            "READBACK_SLEEP": "1", "RUN_ID": "9", "RUN_ATTEMPT": "1"}
    files = {"app.zip": "ZIPBYTES", "docs/guide.txt": "GUIDE"}
    sha = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
    # upload job: V, INV, PUB. latest job: L_INV, DEC, VFY (gate), ADV, RB (extra check).
    V, INV, PUB = ("Validate the inputs", "Inventory the artifact", "Publish the version objects")
    L_INV = ("latest", INV)
    DEC = ("latest", "Decide whether latest moves")
    VFY = ("latest", "Verify the version objects through the public URL")
    ADV = ("latest", "Advance latest")
    RB = ("latest", "Read back latest through the public URL")

    def run(names, *, store=None, artifact=files, serve=True, responses=None, **env):
        e = dict(base)
        e.update(env)
        steps = [(n, e) for n in names]
        return run_r2_steps(R2_PUBLISH, "upload", steps, store=store, artifact=artifact,
                            serve=(pub, "bkt") if serve else None, responses=responses)

    print("publish-r2-artifact · Validate the inputs")
    check("valid inputs pass", run([V])["rc"] == 0)
    for label, over in (("a two-part version", {"VERSION": "v1.2"}),
                        ("a version without the v", {"VERSION": "1.2.3"}),
                        ("a pre-release version", {"VERSION": "v1.2.3-rc1"}),
                        ("a leading zero in the major", {"VERSION": "v01.2.3"}),
                        ("a leading zero in the minor", {"VERSION": "v1.02.3"}),
                        ("a leading zero in the patch", {"VERSION": "v1.2.03"}),
                        ("a 10-digit version part", {"VERSION": "v1234567890.0.0"}),
                        ("an empty prefix", {"PREFIX": ""}),
                        ("a leading slash in the prefix", {"PREFIX": "/a"}),
                        ("a trailing slash in the prefix", {"PREFIX": "a/"}),
                        ("an empty prefix segment", {"PREFIX": "a//b"}),
                        ("a .. prefix segment", {"PREFIX": "a/../b"}),
                        ("an unknown update_latest", {"UPDATE_LATEST": "sometimes"}),
                        ("a plain-http public url", {"PUBLIC_BASE_URL": "http://x.example.com"}),
                        ("a public url with a path", {"PUBLIC_BASE_URL": pub + "/files"}),
                        ("a short account id", {"ACCOUNT_ID": "abc"}),
                        ("a non-numeric readback timeout", {"READBACK_TIMEOUT": "soon"})):
        r = run([V], **over)
        check(f"rejects {label}", r["rc"] != 0 and "::error::" in r["out"], r["out"])
    r = run([V], PREFIX="tools/cli")
    check("a nested prefix is accepted", r["rc"] == 0, r["out"])
    for ok in ("v0.0.0", "v20261019.0.0", "v999999999.999999999.999999999"):
        check(f"{ok} is an accepted version", run([V], VERSION=ok)["rc"] == 0, ok)

    print("publish-r2-artifact · Inventory the artifact")
    r = run([V, INV])
    check("an artifact is inventoried and the count printed",
          r["rc"] == 0 and "examined 2 file(s)" in r["out"], r["out"])
    r = run([V, INV], artifact={})
    check("an empty artifact fails (0 files)",
          r["rc"] != 0 and "examined 0 file(s)" in r["out"], r["out"])
    for label, art in (("a file name with a space", {"my file.zip": "x"}),
                       ("a file name with a plus", {"a+b.zip": "x"}),
                       ("a bundled .sha256 file", {"app.zip": "x", "app.zip.sha256": "y"}),
                       ("a top-level version.txt", {"app.zip": "x", "version.txt": "v1.0.0"})):
        r = run([V, INV], artifact=art)
        check(f"rejects {label}", r["rc"] != 0 and "::error::" in r["out"], r["out"])
    r = run([V, INV], artifact={"app.zip": "x", "docs/version.txt": "y"})
    check("a nested version.txt is allowed", r["rc"] == 0, r["out"])

    print("publish-r2-artifact · Publish the version objects")
    r = run([V, INV, PUB])
    keys = sorted(r["store"])
    want = sorted(f"bkt/downloads/v1.2.3/{n}{s}" for n in files for s in ("", ".sha256"))
    check("every file and its .sha256 are uploaded under prefix/version/",
          r["rc"] == 0 and keys == want, (r["out"], keys))
    check("the sha256 object is in sha256sum format",
          r["store"].get("bkt/downloads/v1.2.3/app.zip.sha256") == f"{sha['app.zip']}  app.zip\n",
          r["store"])
    puts = [c for c in r["aws"] if c["cmd"] == "put-object"]
    check("version objects are cached immutable",
          puts and all(c["cache"] == "public, max-age=31536000, immutable" for c in puts), puts)
    check("each upload records its sha256 in metadata",
          r["meta"].get("bkt/downloads/v1.2.3/app.zip", {}).get("Metadata", {}).get("sha256") == sha["app.zip"],
          r["meta"])
    check("the S3 endpoint is built from the account id, region auto",
          all(c["endpoint"] == f"https://{acct}.r2.cloudflarestorage.com"
              and c["region"] == "auto" for c in r["aws"]), r["aws"][:2])
    seeded = {}
    for n, v in files.items():
        line = f"{sha[n]}  {n.split('/')[-1]}\n"
        seeded[f"bkt/downloads/v1.2.3/{n}"] = (v, {"sha256": sha[n]})
        seeded[f"bkt/downloads/v1.2.3/{n}.sha256"] = (
            line, {"sha256": hashlib.sha256(line.encode()).hexdigest()})
    r = run([V, INV, PUB], store=seeded)
    check("re-running a published version is a no-op (no uploads)",
          r["rc"] == 0 and not [c for c in r["aws"] if c["cmd"] == "put-object"], r["out"])
    r = run([V, INV, PUB], store={"bkt/downloads/v1.2.3/app.zip": ("OLD", {"sha256": "0" * 64})})
    check("a present object with a different sha256 fails the run",
          r["rc"] != 0 and "already exists with different bytes" in r["out"], r["out"])
    check("and is not overwritten", r["store"].get("bkt/downloads/v1.2.3/app.zip") == "OLD",
          r["store"])
    r = run([V, INV, PUB], store={"bkt/downloads/v1.2.3/app.zip": ("ZIPBYTES", {})})
    check("a present object with no recorded sha256 fails the run (not provably identical)",
          r["rc"] != 0 and "no recorded sha256" in r["out"], r["out"])
    check("and the check never downloads the object",
          not [c for c in r["aws"] if c["cmd"] == "get-object"], r["aws"])
    r = run([V, INV, PUB], store={"bkt/downloads/v1.2.3/app.zip": ("ZIPBYTES", {"sha256": sha["app.zip"]})},
            STUB_DENY="head-object")
    check("a 403 on HeadObject fails closed (no upload attempted)",
          r["rc"] != 0 and "HeadObject on" in r["out"] and "failed" in r["out"]
          and not [c for c in r["aws"] if c["cmd"] == "put-object"], (r["out"], r["aws"]))

    print("publish-r2-artifact · Decide whether latest moves")
    ver = "bkt/downloads/latest/version.txt"
    for label, content, moves in (("absent", None, "true"), ("lower", "v1.2.2\n", "true"),
                                  ("lower across a numeric boundary", "v1.2.10\n", "false"),
                                  ("equal", "v1.2.3\n", "false"), ("higher", "v2.0.0\n", "false")):
        r = run([V, INV, DEC], store={ver: (content, {})} if content else None)
        check(f"latest/version.txt {label}: moves={moves}",
              r["rc"] == 0 and r["outputs"].get("move") == moves, (r["out"], r["outputs"]))
    ver_cases = (("a part-by-part compare: v1.0.1000000 is not newer than v1.1.0",
                  "v1.0.1000000", "v1.1.0\n", "false"),
                 ("a part-by-part compare: v1.1.0 is newer than v1.0.1000000",
                  "v1.1.0", "v1.0.1000000\n", "true"),
                 ("a big major moves past v1.0.0", "v20261019.0.0", "v1.0.0\n", "true"),
                 ("a big latest major is not rolled back", "v1.0.0", "v20261019.0.0\n", "false"),
                 ("a patch bump moves", "v1.2.4", "v1.2.3\n", "true"),
                 ("a minor bump beats a larger patch", "v1.3.0", "v1.2.999999999\n", "true"))
    for label, newv, cur, moves in ver_cases:
        r = run([V, INV, DEC], store={ver: (cur, {})}, VERSION=newv)
        check(f"{label}: moves={moves}",
              r["rc"] == 0 and r["outputs"].get("move") == moves, (r["out"], r["outputs"]))
    r = run([V, INV, DEC], store={ver: ("v01.2.3", {})})
    check("a latest/version.txt with a leading zero is corrupt",
          r["rc"] != 0 and "not vX.Y.Z" in r["out"], r["out"])
    r = run([V, INV, DEC], store={ver: ("v1.2.3", {})}, STUB_DENY="get-object")
    check("a 403 on GetObject of latest/version.txt fails closed (latest/ is not written)",
          r["rc"] != 0 and "Reading downloads/latest/version.txt failed" in r["out"]
          and r["outputs"].get("move") is None, (r["out"], r["outputs"]))
    r = run([V, INV, DEC], store={ver: ("not-a-version", {})})
    check("a corrupt latest/version.txt fails the run",
          r["rc"] != 0 and "not vX.Y.Z" in r["out"], r["out"])
    r = run([V, INV, DEC], UPDATE_LATEST="never")
    check("update_latest: never skips latest and does not read it",
          r["outputs"].get("move") == "false" and not r["aws"], r["aws"])

    print("publish-r2-artifact · Advance latest")
    r = run([V, INV, PUB, DEC, ADV])
    lkeys = sorted(k for k in r["store"] if "/latest/" in k)
    check("latest/ gets every file, its .sha256 and version.txt",
          r["rc"] == 0 and lkeys == sorted(
              ["bkt/downloads/latest/app.zip", "bkt/downloads/latest/app.zip.sha256",
               "bkt/downloads/latest/docs/guide.txt", "bkt/downloads/latest/docs/guide.txt.sha256",
               ver]), (r["out"], lkeys))
    check("version.txt holds the version", r["store"].get(ver) == "v1.2.3\n", r["store"])
    lputs = [c["key"] for c in r["aws"] if c["cmd"] == "put-object" and "/latest/" in c["key"]]
    check("version.txt is written LAST", lputs and lputs[-1].endswith("latest/version.txt"),
          lputs)
    check("latest/ objects use the short cache",
          all(c["cache"] == "public, max-age=300" for c in r["aws"]
              if c["cmd"] == "put-object" and "/latest/" in c["key"]), r["aws"])
    check("latest_moved is reported true", r["outputs"].get("latest_moved") == "true", r["outputs"])
    r = run([V, INV, PUB, DEC, ADV], store={ver: ("v9.0.0\n", {})})
    check("a higher latest is left alone and latest_moved is false",
          r["rc"] == 0 and r["store"].get(ver) == "v9.0.0\n"
          and r["outputs"].get("latest_moved") == "false", (r["out"], r["outputs"]))
    r = run([V, INV, PUB, DEC, ADV], store={"bkt/downloads/latest/old-only.txt": ("OLD", {}),
                                            ver: ("v1.0.0\n", {})})
    check("files only an older release put in latest/ are left in place",
          r["rc"] == 0 and r["store"].get("bkt/downloads/latest/old-only.txt") == "OLD", r["out"])

    print("publish-r2-artifact · Verify the version objects / read back latest")
    full = [V, INV, PUB, L_INV, DEC, VFY, ADV, RB]
    app = f"GET {pub}/downloads/v1.2.3/app.zip"
    old = ("v1.0.0\n", {})
    r = run(full)
    check("latest moved after the version objects verified",
          r["rc"] == 0 and r["outputs"].get("latest_moved") == "true"
          and r["store"].get(ver) == "v1.2.3\n", (r["out"], r["outputs"]))
    gets = [c["key"] for c in r["curl"]]
    check("a published release reads back clean", r["rc"] == 0, r["out"])
    check("version and latest files are both fetched",
          any("/v1.2.3/app.zip" in g for g in gets) and any("/latest/app.zip" in g for g in gets),
          gets)
    check("every read-back carries a cache-buster",
          r["curl"] and all("?cb=9-1" in c["url"] for c in r["curl"]), r["curl"][:2])
    r = run(full, UPDATE_LATEST="never")
    check("when latest did not move, latest/ is not read back (version objects still are)",
          r["rc"] == 0 and not any("/latest/" in c["key"] for c in r["curl"])
          and any("/v1.2.3/app.zip" in c["key"] for c in r["curl"]), r["out"])
    r = run(full, store={ver: ("v9.0.0\n", {})})
    check("a latest that is higher is not read back",
          r["rc"] == 0 and not any("/latest/" in c["key"] for c in r["curl"]), r["out"])

    r = run(full, store={ver: old}, responses={app: [[200, "TAMPERED"]]})
    check("bytes that differ from what was published fail the version read-back",
          r["rc"] != 0 and "served different bytes" in r["out"] and "/v1.2.3/app.zip" in r["out"],
          r["out"])
    check("and a read-back mismatch leaves latest/version.txt untouched",
          r["store"].get(ver) == "v1.0.0\n"
          and not [c for c in r["aws"] if c["cmd"] == "put-object" and "/latest/" in c["key"]],
          (r["store"], r["aws"]))
    r = run(full, store={ver: old}, responses={app: [[404, ""]]})
    check("a file that never becomes public fails the read-back after the timeout",
          r["rc"] != 0 and "answered HTTP 404" in r["out"], r["out"])
    check("and latest/ stays where it was", r["store"].get(ver) == "v1.0.0\n", r["store"])
    r = run(full, store={ver: old}, responses={app: [[0, ""]]})
    check("a transport failure (HTTP 000) fails the read-back",
          r["rc"] != 0 and "answered HTTP 000" in r["out"], r["out"])
    check("and latest/ stays where it was (transport failure)",
          r["store"].get(ver) == "v1.0.0\n", r["store"])
    r = run(full, store={ver: old}, responses={app: [[503, ""]]})
    check("a 5xx fails the read-back",
          r["rc"] != 0 and "answered HTTP 503" in r["out"], r["out"])
    r = run(full, responses={f"GET {pub}/downloads/latest/app.zip": [[200, "TAMPERED"]]})
    check("a latest/ mismatch after the move is reported by the extra check",
          r["rc"] != 0 and "served different bytes" in r["out"] and "/latest/app.zip" in r["out"],
          r["out"])

    print("publish-r2-artifact · Workflow shape")
    doc = yaml.safe_load(R2_PUBLISH.read_text())
    jobs = doc["jobs"]
    key = "publish-r2-${{ inputs.bucket }}-${{ inputs.prefix }}"
    check("the upload job takes no concurrency lock", "concurrency" not in jobs["upload"], jobs["upload"].keys())
    check("the latest job holds the bucket+prefix group without cancel-in-progress",
          jobs["latest"].get("concurrency") == {"group": key, "cancel-in-progress": False},
          jobs["latest"].get("concurrency"))
    check("latest waits for upload", jobs["latest"].get("needs") == "upload", jobs["latest"].get("needs"))
    check("the S3 key secrets are not in any job-level env",
          not any("secrets." in str(j.get("env", {})) for j in jobs.values()),
          [j.get("env") for j in jobs.values()])
    scoped = {sn for jn, j in jobs.items() for st in j["steps"]
              if any("secrets." in str(v) for v in st.get("env", {}).values())
              for sn in [st["name"]]}
    check("the secrets reach exactly the steps that call aws",
          scoped == {"Publish the version objects", "Decide whether latest moves", "Advance latest"},
          scoped)
    outs = (doc.get("on") or doc[True])["workflow_call"]["outputs"]
    check("workflow outputs keep their names, wired from the right jobs",
          outs["version_url"]["value"] == "${{ jobs.upload.outputs.version_url }}"
          and outs["latest_moved"]["value"] == "${{ jobs.latest.outputs.latest_moved }}",
          outs)


HELD = []  # (name, unit) of every held-red check this run; see tests/held.py


def check(name, cond, detail="", held=None):
    held_marker.record(name, cond, detail, held, FAILURES, HELD)


SYNC_VALIDATE = "Validate payload"
SYNC_UPSERT = "Compute new bundle"  # v4: the upsert lives in the compute step (MODE=merge)


def run_sync_body(body: str, payload, *, bundle: str = "", min_len=8, strict=False):
    """Execute a sync-bundle-key run: body with /tmp redirected into a sandbox.

    Returns rc, combined output and the resulting bundle bytes. No gcloud stub is
    needed: the Validate and Upsert steps touch neither gcloud nor the network.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bundle.env").write_bytes(bundle.encode())
        env = dict(os.environ)
        env["PAYLOAD_JSON"] = payload if isinstance(payload, str) else json.dumps(payload)
        env["MIN_VALUE_LEN"] = str(min_len)
        env["STRICT_VALUES"] = "true" if strict else "false"
        env.update(MODE="merge", DRY_RUN="false",  # v4 compute step; merge = the v3 upsert
                   GITHUB_STEP_SUMMARY=str(tmp / "summary"))
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c",
             body.replace("/tmp/", f"{tmp}/")],
            capture_output=True, text=True, env=env, cwd=tmp)
        return {"rc": proc.returncode, "out": proc.stdout + proc.stderr,
                "bundle": (tmp / "bundle.env").read_bytes().decode()}


def sync_value_safety_cases():
    print("\nsync-bundle-key · value safety (Validate payload + Upsert)")
    validate = extract_step(SYNC, "sync", SYNC_VALIDATE)
    upsert = extract_step(SYNC, "sync", SYNC_UPSERT)
    url = "redis://default:p%40ss@host:6379/0?ssl=true&x=1"

    def strict(body, payload, **kw):
        return run_sync_body(body, payload, strict=True, **kw)

    # A normal connection string passes validation and round-trips byte-identical,
    # both appended and replacing an existing line.
    r = run_sync_body(validate, {"REDIS_URL": url})
    check("a normal URL passes validation", r["rc"] == 0, r["out"])
    r = run_sync_body(upsert, {"REDIS_URL": url}, bundle="KEEP=one\n")
    check("URL round-trips byte-identical (append)",
          r["bundle"] == f"KEEP=one\nREDIS_URL={url}\n", r["bundle"])
    r = run_sync_body(upsert, {"REDIS_URL": url}, bundle="KEEP=one\nREDIS_URL=old\nOTHER=a=b\n")
    check("URL round-trips byte-identical (replace), neighbours untouched",
          r["bundle"] == f"KEEP=one\nREDIS_URL={url}\nOTHER=a=b\n", r["bundle"])

    # 1. Backslashes: awk -v processed escapes on the replace path.
    nasty = 'pa\\ss\\n\\t\\\\end "q" $HOME `x`'
    r = run_sync_body(upsert, {"K1": nasty}, bundle="K1=old\n")
    check("backslashes survive on replace", r["bundle"] == f"K1={nasty}\n", r["bundle"])
    r = run_sync_body(upsert, {"K1": nasty}, bundle="")
    check("backslashes survive on append", r["bundle"] == f"K1={nasty}\n", r["bundle"])

    # 2. Newline / CR / NUL: refused before any write, naming the KEY only.
    for label, bad in (("newline", "line1\nline2-secret"), ("CR", "abcdefgh\rZZZZ"),
                       ("NUL", "abcdefgh\u0000ZZZZ")):
        r = run_sync_body(validate, {"MULTI": bad})
        check(f"a {label} in a value is refused", r["rc"] != 0, r["out"])
        check(f"{label} refusal names the key", "MULTI" in r["out"], r["out"])
        check(f"{label} refusal never echoes the value",
              "line1" not in r["out"] and "ZZZZ" not in r["out"], r["out"])

    # 3. Keys match literally, never as a regex.
    r = run_sync_body(upsert, {"A.B": "value-one-1"}, bundle="AxB=keepme\n")
    check("a key with a regex dot does not cross-match another key",
          r["bundle"] == "AxB=keepme\nA.B=value-one-1\n", r["bundle"])
    r = run_sync_body(upsert, {"AxB": "value-two-2"}, bundle="A.B=keepme\nAxB=old\n")
    check("replace touches only the literal key",
          r["bundle"] == "A.B=keepme\nAxB=value-two-2\n", r["bundle"])
    r = run_sync_body(upsert, {"KEY": "value-one-1"}, bundle="KEY_2=keepme\n")
    check("a key that prefixes another is appended, not merged",
          r["bundle"] == "KEY_2=keepme\nKEY=value-one-1\n", r["bundle"])

    # 3b. Keys are validated as env names.
    for bad in ("A.B", "1ABC", "A B", "A=B", "", "A-B", "A\nB", "A::B"):
        r = strict(validate, {bad: "value-one-1"})
        check(f"key {bad!r} is refused", r["rc"] != 0 and "::error::" in r["out"], r["out"])
    r = strict(validate, {"_OK_1": "value-one-1", "lower_ok": "value-two-2"})
    check("valid env-name keys pass", r["rc"] == 0, r["out"])

    # 4. Whitespace-only, empty and placeholder values (even at min_value_length 0).
    for bad in ("          ", "\t\t\t\t\t\t\t\t", "changeme", "ChangeMe", "change-me",
                "PLACEHOLDER", "TODO", "tbd", "xxxxxxxx", "XXX", "dummy", "Example",
                "<your-password>", "<REDIS_URL>", "${REDIS_PASSWORD}", "  changeme  "):
        for ml in (8, 0):
            r = strict(validate, {"SECRET_K": bad}, min_len=ml)
            check(f"value {bad!r} refused (min_value_length {ml})",
                  r["rc"] != 0 and "SECRET_K" in r["out"], r["out"])
    r = strict(validate, {"SECRET_K": ""}, min_len=0)
    check("an empty value is refused even with min_value_length 0", r["rc"] != 0, r["out"])
    r = strict(validate, {"SECRET_K": "xxxReal"}, min_len=0)
    check("a real value that merely starts with xxx passes", r["rc"] == 0, r["out"])
    r = strict(validate, {"SECRET_K": "my-example-password-1"}, min_len=0)
    check("a real value that merely contains 'example' passes", r["rc"] == 0, r["out"])
    r = strict(validate, {"SECRET_K": "changeme"})
    check("placeholder refusal never echoes the value",
          "changeme" not in r["out"].replace("::add-mask::changeme", ""), r["out"])
    r = strict(validate, {"SECRET_K": "-"}, min_len=0)
    check("strict: the lone '-' (May 2026 incident value) is refused at min 0",
          r["rc"] != 0, r["out"])

    # 5. strict_values false (default) keeps v3.7.0 behaviour for everything that
    # never corrupted a file: these were accepted before and still are.
    for label, payload, ml in (
            ("hyphenated key my-key", {"my-key": "value-one-1"}, 8),
            ("dotted key", {"A.B": "value-one-1"}, 8),
            ("empty value at min 0", {"SECRET_K": ""}, 0),
            ("html one-liner", {"SECRET_K": "<p>hi</p>"}, 8),
            ("template one-liner", {"SECRET_K": "${A}:${B}"}, 8),
            ("placeholder changeme", {"SECRET_K": "changeme"}, 8),
            ("whitespace-only", {"SECRET_K": "          "}, 8),
            ("lone dash at min 0", {"SECRET_K": "-"}, 0)):
        r = run_sync_body(validate, payload, min_len=ml)
        check(f"strict_values=false still accepts {label}", r["rc"] == 0, r["out"])
    r = run_sync_body(validate, {"SECRET_K": "ab"}, min_len=8)
    check("strict_values=false still enforces min_value_length", r["rc"] != 0, r["out"])
    r = run_sync_body(validate, {"A\nB": "value-one-1"})
    check("a newline in a KEY is refused even without strict_values", r["rc"] != 0, r["out"])
    r = run_sync_body(validate, {"SECRET_K": "a\nb-value"}, min_len=0)
    check("a newline value is refused even without strict_values", r["rc"] != 0, r["out"])
    doc = yaml.safe_load(SYNC.read_text())
    inp = (doc.get("on") or doc[True])["workflow_call"]["inputs"]["strict_values"]
    check("strict_values is an optional boolean defaulting to true (v4)",
          inp["type"] == "boolean" and inp["required"] is False and inp["default"] is True, inp)

    # 5b. Trailing newlines only: v3.7.0 wrote these correctly (val=$(...) strips them),
    # so they pass and are written as the bare value; an interior newline or a CR is not.
    for tv in ("s3cret-value\n", "s3cret-value\n\n"):
        r = run_sync_body(validate, {"K": tv})
        check(f"a trailing-newline value {tv!r} passes validation", r["rc"] == 0, r["out"])
        r = run_sync_body(upsert, {"K": tv}, bundle="K=old\n")
        check(f"trailing newline(s) {tv!r} are stripped on replace",
              r["bundle"] == "K=s3cret-value\n", r["bundle"])
        r = run_sync_body(upsert, {"K": tv}, bundle="")
        check(f"trailing newline(s) {tv!r} are stripped on append",
              r["bundle"] == "K=s3cret-value\n", r["bundle"])
    r = run_sync_body(validate, {"K": "s3cret\nvalue-x"})
    check("an interior newline is still refused", r["rc"] != 0, r["out"])
    r = run_sync_body(validate, {"K": "s3cret-value\r\n"})
    check("a trailing CRLF is still refused (the CR remains)", r["rc"] != 0, r["out"])

    # 5c. awk compares keys as strings, never numerically.
    r = run_sync_body(upsert, {"1": "value-one-1"}, bundle="01=keep\n1.0=keep2\n")
    check("numeric-looking keys do not cross-match (01, 1.0 vs 1)",
          r["bundle"] == "01=keep\n1.0=keep2\n1=value-one-1\n", r["bundle"])

    # 6. Appending onto a bundle whose last line has no trailing newline.
    r = run_sync_body(upsert, {"NEW": "value-new-1"}, bundle="OLD=x")
    check("append adds the missing newline first (OLD kept, NEW present)",
          r["bundle"] == "OLD=x\nNEW=value-new-1\n", r["bundle"])
    r = run_sync_body(upsert, {"NEW": "value-new-1"}, bundle="OLD=x\n")
    check("append onto a newline-terminated bundle adds no blank line",
          r["bundle"] == "OLD=x\nNEW=value-new-1\n", r["bundle"])


GAR_PERM = "artifactregistry.repositories.update"
# The three bodies a refused or unreadable answer can carry; the first names the permission in
# its error text, which is what the old `grep -q` took for a grant.
BODY_403_NAMED = ('{"error":{"code":403,"message":"Permission \'' + GAR_PERM + '\' denied on '
                  'resource (or it may not exist)."}}')
BODY_403_PLAIN = '{"error":{"code":403,"message":"The caller does not have permission"}}'
BODY_5XX_PLAIN = '{"error":{"code":503,"message":"The service is currently unavailable."}}'
BODY_NOT_JSON_NAMED = "<html>upstream said: " + GAR_PERM + "</html>"
BODY_NOT_JSON_PLAIN = "<html>upstream error</html>"
BODY_NAME_OFF_LIST = '{"note":"' + GAR_PERM + '","permissions":[]}'

# Message A (cleanup, locked + missing), message B (cleanup, unlocked + enforce + missing) and
# retire's error, as shipped, with SERVICE_ACCOUNT unset and the stub's project/repo.
MSG_CLEANUP_A = "\n".join([
    "::warning::the deploy service account cannot toggle immutable tags on",
    "::warning::p/repo, which has them enabled. This sweep will delete only",
    "::warning::UNTAGGED manifests — every tagged image stays, whatever the plan says, because",
    "::warning::an immutable repository refuses to delete them. Retention is NOT being applied.",
    "::warning::Grant artifactregistry.repositories.update (roles/artifactregistry.admin).",
])
MSG_CLEANUP_B = "\n".join([
    "::warning::immutable_tags_policy is 'enforce' but the deploy service account",
    "::warning::cannot set immutable tags on p/repo. The sweep will run and the",
    "::warning::repository will be LEFT UNLOCKED — it already was, so nothing is lost, but the",
    "::warning::policy is not in effect. Grant artifactregistry.repositories.update",
    "::warning::(roles/artifactregistry.admin), or set immutable_tags_policy: preserve.",
])
MSG_RETIRE = "\n".join([
    "::error::p/repo has IMMUTABLE TAGS enabled, so a package holding any",
    "::error::tagged image cannot be deleted — and the service account cannot",
    "::error::turn immutability off. NOTHING HAS BEEN DELETED; this run stopped before the",
    "::error::destructive step rather than retiring some packages and failing on the rest.",
    "::error::Grant artifactregistry.repositories.update (roles/artifactregistry.admin), or",
    "::error::unlock the repository out-of-band for the duration of this run.",
])


def held_marker_self_checks():
    """The three self-checks of tests/held.py (it is the helper every harness shares)."""
    print("\nheld marker · self-checks")
    # Each self-check names its own open unit, so it holds whichever real units are still open.
    units = ("unit-x",)
    fails, helds, lines = [], [], []
    held_marker.record("t", False, "", "unit-x", fails, helds, emit=lines.append, open_units=units)
    check("held: a held red is counted as held, not failed",
          helds == [("t", "unit-x")] and not fails and lines == ["  held t (red until unit-x)"],
          (helds, fails, lines))
    fails, helds, lines = [], [], []
    held_marker.record("t", True, "", "unit-x", fails, helds, emit=lines.append, open_units=units)
    check("held: a held green is a failure telling the marker to be removed",
          fails == ["t"] and not helds and "remove the marker" in lines[0], (helds, fails, lines))
    fails, helds, lines = [], [], []
    held_marker.record("t", False, "", "no-such-unit", fails, helds, emit=lines.append, open_units=units)
    held_marker.record("u", True, "", "no-such-unit", fails, helds, emit=lines.append, open_units=units)
    check("held: a marker naming a unit outside OPEN_UNITS is a failure, red or green",
          fails == ["t", "u"] and not helds, (helds, fails, lines))
    check("held: with nothing held the summary suffix is empty",
          held_marker.summary_suffix([]) == "" and held_marker.held_lines([]) == [])


def _gar_step(workflow, job, step_id):
    return next((s for s in job_steps(workflow, job) if s.get("id") == step_id), None)


def _probe_steps(workflow, job):
    """Steps that run the preconditions helper in `mode: one` (none exist before group 0)."""
    return [s for s in job_steps(workflow, job)
            if str(s.get("uses", "")).split("@")[0].endswith("actions/preconditions")
            and (s.get("with") or {}).get("mode") == "one"]


def _with_result(step: dict, result: str) -> str:
    """The perm step's body, run as if the helper step before it answered `result`.

    Every env entry of the step that reads a step's `outputs.result` is exported with the stubbed
    value, whatever the variable is called; when the step reads none (today) the body is
    returned unchanged, so a test of the new behaviour fails on its own assertion."""
    exports = "".join(f"export {k}={shlex.quote(result)}\n" for k, v in (step.get("env") or {}).items()
                      if re.search(r"steps\.\w+\.outputs\.result", str(v)))
    return exports + step["run"]


def _gh_if(expr: str, *, immutable: str, policy: str, dry_run: bool = False) -> bool:
    """Evaluate the small `if:` subset the perm steps use (outputs compared with == '...')."""
    py = " ".join(expr.split())
    py = py.replace("&&", " and ").replace("||", " or ")
    py = re.sub(r"steps\.immutable\.outputs\.immutable", repr(immutable), py)
    py = re.sub(r"steps\.policy\.outputs\.policy", repr(policy), py)
    py = py.replace("inputs.dry_run", repr(dry_run)).replace("false", "False").replace("true", "True")
    # 'True' inside quotes was lower-cased text: restore the string literals
    py = py.replace("'True'", "'true'").replace("'False'", "'false'")
    return bool(eval(py, {"__builtins__": {}}))


def gar_probe_cases():
    """The GAR `testIamPermissions` probe, cleanup-gar-images and retire-gar-packages (I0)."""
    cperm = extract_step(GAR, "cleanup", "Verify permission to toggle immutability")
    rperm = extract_step(RETIRE, "retire", "Verify permission to toggle immutability")

    print("\nGAR probe · the stub (pins)")
    stub_step = ('out=$(curl -sS -w "\\n%{http_code}" -X POST http://x) && rc=0 || rc=$?; '
                 'echo "out=[$out] rc=$rc"')
    r = run_perm_step(stub_step, http=418, body="{}")
    check("stub: answers with the given status after the body when asked with -w",
          r["out"].splitlines() == ["out=[{}", "418] rc=0"], r["out"])
    r = run_perm_step(stub_step, transport_fail=True)
    check("stub: transport_fail makes curl exit 6 and print nothing",
          r["out"].splitlines() == ["out=[] rc=6"], r["out"])

    print("\nGAR probe · a refused or unreadable answer is NOT a grant (red until I0)")
    for label, step, started in (("cleanup locked", cperm, "true"),
                                 ("cleanup unlocked + enforce", cperm, "false"),
                                 ("retire", rperm, "true")):
        for what, kw in (("403 naming the permission", dict(http=403, body=BODY_403_NAMED)),
                         ("200 naming it off the list", dict(body=BODY_NAME_OFF_LIST)),
                         ("200 that is not JSON, naming it", dict(body=BODY_NOT_JSON_NAMED))):
            r = run_perm_step(step, started=started, **kw)
            check(f"{label} · {what} is not granted",
                  "can_update=false" in r["output"] and "can_update=true" not in r["output"],
                  r["output"])
    r = run_perm_step(rperm, body=BODY_NOT_JSON_NAMED)
    check("retire · a 200 that is not JSON stops with its present error text, no jq error",
          r["rc"] == 1 and MSG_RETIRE in r["out"] and "parse error" not in r["out"], r["out"])
    r = run_perm_step(cperm, started="true", body=BODY_NOT_JSON_NAMED)
    check("cleanup · a 200 that is not JSON takes the missing branch, no jq error",
          r["rc"] == 0 and "degraded=true" in r["output"] and MSG_CLEANUP_A in r["out"]
          and "parse error" not in r["out"], r["out"])

    print("\nGAR probe · pins that hold today")
    for what, kw in (("403", dict(http=403, body=BODY_403_PLAIN)),
                     ("5xx", dict(http=503, body=BODY_5XX_PLAIN)),
                     ("200 not JSON", dict(body=BODY_NOT_JSON_PLAIN))):
        r = run_perm_step(rperm, **kw)
        check(f"retire · {what} without the name stops with the present error text",
              r["rc"] == 1 and "can_update=false" in r["output"] and MSG_RETIRE in r["out"], r["out"])
        r = run_perm_step(cperm, started="true", **kw)
        check(f"cleanup locked · {what} without the name takes the missing branch",
              r["rc"] == 0 and "can_update=false" in r["output"] and "degraded=true" in r["output"]
              and MSG_CLEANUP_A in r["out"], r["out"])
        r = run_perm_step(cperm, started="false", **kw)
        check(f"cleanup unlocked + enforce · {what} without the name takes the missing branch",
              r["rc"] == 0 and "can_update=false" in r["output"] and "degraded" not in r["output"]
              and MSG_CLEANUP_B in r["out"], r["out"])

    # The status line is what refuses: a non-200 whose body is the GRANTED body is not a grant.
    for http in (403, 500):
        r = run_perm_step(rperm, http=http, granted=True)
        check(f"retire · {http} carrying the granted body is not a grant",
              r["rc"] == 1 and "can_update=false" in r["output"] and "can_update=true" not in r["output"]
              and MSG_RETIRE in r["out"], r["out"])
        r = run_perm_step(cperm, started="true", http=http, granted=True)
        check(f"cleanup locked · {http} carrying the granted body is not a grant",
              r["rc"] == 0 and r["output"].splitlines() == ["can_update=false", "degraded=true"]
              and MSG_CLEANUP_A in r["out"], (r["output"], r["out"]))
        r = run_perm_step(cperm, started="false", http=http, granted=True)
        check(f"cleanup unlocked + enforce · {http} carrying the granted body is not a grant",
              r["rc"] == 0 and r["output"].splitlines() == ["can_update=false"]
              and MSG_CLEANUP_B in r["out"], (r["output"], r["out"]))

    for label, step, started in (("cleanup locked", cperm, "true"),
                                 ("cleanup unlocked + enforce", cperm, "false"),
                                 ("retire", rperm, "true")):
        r = run_perm_step(step, started=started, transport_fail=True)
        check(f"{label} · a curl transport failure fails the step, nothing recorded",
              r["rc"] != 0 and "can_update" not in r["output"] and "degraded" not in r["output"],
              (r["rc"], r["out"], r["output"]))

    print("\nGAR probe · cleanup's three outcomes, text byte for byte")
    r = run_perm_step(cperm, started="true", granted=True)
    check("granted: can_update=true, no degraded, the confirmation notice",
          r["rc"] == 0 and "can_update=true" in r["output"] and "degraded" not in r["output"]
          and "::notice::permission to toggle immutable tags confirmed" in r["out"], r["out"])
    r = run_perm_step(cperm, started="true", granted=False)
    check("locked + missing: can_update=false, degraded=true, message A",
          r["rc"] == 0 and r["output"].splitlines() == ["can_update=false", "degraded=true"]
          and MSG_CLEANUP_A in r["out"], (r["output"], r["out"]))
    r = run_perm_step(cperm, started="false", granted=False)
    check("unlocked + enforce + missing: can_update=false, no degraded, message B",
          r["rc"] == 0 and r["output"].splitlines() == ["can_update=false"]
          and MSG_CLEANUP_B in r["out"], (r["output"], r["out"]))

    print("\nGAR probe · the readers of the perm outputs (wiring pins)")
    cl, rt = job_steps(GAR, "cleanup"), job_steps(RETIRE, "retire")
    def named(steps, n):
        return next(s for s in steps if s.get("name") == n)
    def reads(step, out):
        return f"steps.perm.outputs.{out}" in (str(step.get("if", "")) + str(step.get("env", "")))
    check("cleanup readers: Unlock reads can_update, Execute and :latest read degraded, end-state reads can_update",
          reads(named(cl, "Unlock immutable tags"), "can_update")
          and reads(named(cl, "Execute deletions"), "degraded")
          and reads(named(cl, "Clean up stranded :latest tag"), "degraded")
          and reads(named(cl, "Ensure immutable-tag end-state"), "can_update"))
    check("retire readers: Unlock and end-state read can_update",
          reads(named(rt, "Unlock immutable tags"), "can_update")
          and reads(named(rt, "Ensure immutable-tag end-state"), "can_update"))

    print("\nGAR probe · policy unlock / relock false: no probe on an unlocked repository")
    resolver = extract_step(GAR, "cleanup", "Resolve immutable-tag policy")
    perm_if = _gar_step(GAR, "cleanup", "perm")["if"]
    for label, kw in (("immutable_tags_policy: unlock", dict(policy_in="unlock")),
                      ("relock_immutable_tags: false beside enforce",
                       dict(policy_in="enforce", relock_in="false"))):
        r = run_policy_step(resolver, **kw)
        check(f"{label} resolves to unlock", r["rc"] == 0 and "policy=unlock" in r["output"], r["out"])
        check(f"{label} on an unlocked repository: step perm is skipped",
              _gh_if(perm_if, immutable="false", policy="unlock") is False)
    check("positive control: perm runs for a locked repository, and for unlocked + enforce",
          _gh_if(perm_if, immutable="true", policy="unlock") is True
          and _gh_if(perm_if, immutable="false", policy="enforce") is True)

    print("\nGAR probe · each probe is a helper step (HELD until group-0)")
    g = "group-0"
    check("cleanup has two mode: one helper steps (locked, unlocked + enforce)",
          len(_probe_steps(GAR, "cleanup")) == 2, len(_probe_steps(GAR, "cleanup")), held=g)
    check("retire has one mode: one helper step",
          len(_probe_steps(RETIRE, "retire")) == 1, len(_probe_steps(RETIRE, "retire")), held=g)
    cstep, rstep = _gar_step(GAR, "cleanup", "perm"), _gar_step(RETIRE, "retire", "perm")
    reads_result = lambda s: any(re.search(r"steps\.\w+\.outputs\.result", str(v))
                                 for v in (s.get("env") or {}).values())
    check("cleanup perm reads a helper step's outputs.result", reads_result(cstep), held=g)
    check("retire perm reads a helper step's outputs.result", reads_result(rstep), held=g)
    for label, step, started in (("cleanup locked", cstep, "true"),
                                 ("cleanup unlocked + enforce", cstep, "false"),
                                 ("retire", rstep, "true")):
        for res in ("no-transport", "no-such-answer"):
            r = run_perm_step(_with_result(step, res), started=started, granted=True)
            # an intended refusal, not a crash: bash's own failure codes and messages do not count
            check(f"{label} · result {res} makes perm exit non-zero, by its own refusal",
                  r["rc"] not in (0, 2, 126, 127) and "command not found" not in r["out"]
                  and "syntax error" not in r["out"], (r["rc"], r["out"]), held=g)
        r = run_perm_step(_with_result(step, "granted"), started=started, granted=False)
        check(f"{label} · result granted still sets can_update=true",
              "can_update=true" in r["output"], r["output"], held=g)
        for res in ("missing", "bad-answer"):
            r = run_perm_step(_with_result(step, res), started=started, granted=True)
            check(f"{label} · result {res} still sets can_update=false",
                  "can_update=false" in r["output"], r["output"], held=g)
    r = run_perm_step(_with_result(cstep, "missing"), started="true", granted=True)
    check("cleanup locked · result missing still sets degraded=true",
          "degraded=true" in r["output"], r["output"], held=g)


def main():
    body = extract_step(PROMOTE, "promote", "Wait for source image")
    print("promote-image · Wait for source image")

    # 1. Already built: one probe, no sleeping, no wasted runner minutes.
    r = run_wait_step(body, wait_seconds=900, appear_at_attempt=1)
    check("present on first probe exits 0", r["rc"] == 0, r["out"])
    check("present on first probe probes once", r["attempts"] == 1, r["attempts"])
    check("present on first probe never sleeps", r["sleeps"] == [], r["sleeps"])

    # 2. The race itself: build lands mid-poll. Backoff doubles from 10, caps 30.
    r = run_wait_step(body, wait_seconds=900, appear_at_attempt=6)
    check("image appearing mid-poll exits 0", r["rc"] == 0, r["out"])
    check("polls until it appears", r["attempts"] == 6, r["attempts"])
    check("backoff is 10,20,30,30,30", r["sleeps"] == [10, 20, 30, 30, 30], r["sleeps"])

    # 3. Build never produced it: fail with an actionable message, not a hang.
    r = run_wait_step(body, wait_seconds=100, appear_at_attempt=None)
    check("never appears exits 1", r["rc"] == 1, r["out"])
    check("never appears names the image", "img:deadbeef" in r["out"], r["out"])
    check("never appears names the budget", "100s" in r["out"], r["out"])
    check("never appears points at the build run", "build for this commit" in r["out"], r["out"])
    check("no sleep exceeds the 30s cap", all(s <= 30 for s in r["sleeps"]), r["sleeps"])
    check("does not overshoot the budget", r["elapsed"] <= 100, r["elapsed"])
    check("spends the budget it was given", r["elapsed"] == 100, r["elapsed"])
    # Probe-then-deadline ordering: the budget must buy a final check.
    check("probes once more than it sleeps", r["attempts"] == len(r["sleeps"]) + 1,
          (r["attempts"], r["sleeps"]))

    # 4. Degenerate budget: still exactly one probe, no negative sleep.
    r = run_wait_step(body, wait_seconds=1, appear_at_attempt=None)
    check("1s budget probes twice", r["attempts"] == 2, r["attempts"])
    check("1s budget clamps the sleep", r["sleeps"] == [1], r["sleeps"])

    # ---- promote-image retag: skip_existing_tag makes a failed-roll re-run safe ----
    body = extract_step(PROMOTE, "promote", "Retag (server-side, no rebuild)")
    print("promote-image · Retag (skip_existing_tag)")
    tgt = "us-docker.pkg.dev/p/r/img:v1.2.3"
    lat = "us-docker.pkg.dev/p/r/img:latest"

    # a. Positive control: default off retags even when the tag exists (today's behaviour).
    r = run_retag_step(body, skip="false", target_digest="sha256:aaa")
    check("skip off: exits 0", r["rc"] == 0, r["out"])
    check("skip off: add-tag targets the tag", len(r["add_tag"]) == 1 and tgt in r["add_tag"][0],
          r["add_tag"])

    # b. Tag absent: retag as usual.
    r = run_retag_step(body, skip="true", target_digest=None)
    check("absent: exits 0", r["rc"] == 0, r["out"])
    check("absent: add-tag targets the tag", len(r["add_tag"]) == 1 and tgt in r["add_tag"][0],
          r["add_tag"])

    # c. Same digest: no write, run continues, says why.
    r = run_retag_step(body, skip="true", target_digest="sha256:aaa")
    check("same digest: exits 0", r["rc"] == 0, r["out"])
    check("same digest: no add-tag", r["add_tag"] == [], r["add_tag"])
    check("same digest: notice says already", "::notice::" in r["out"] and "already" in r["out"],
          r["out"])
    check("same digest: records retag_skipped", "retag_skipped=true" in r["output"], r["output"])

    # d. Different digest: the tag already means another image — fail, name both.
    r = run_retag_step(body, skip="true", target_digest="sha256:bbb")
    check("other digest: exits 1", r["rc"] == 1, r["out"])
    check("other digest: names both digests",
          "sha256:aaa" in r["out"] and "sha256:bbb" in r["out"], r["out"])
    check("other digest: no add-tag", r["add_tag"] == [], r["add_tag"])

    # e. Describe error is never "absent" (false-zero trap).
    r = run_retag_step(body, skip="true", target_digest=None,
                       describe_err="ERROR: PERMISSION_DENIED: caller lacks permission")
    check("describe error: exits 1", r["rc"] == 1, r["out"])
    check("describe error: surfaces the error", "PERMISSION_DENIED" in r["out"], r["out"])
    check("describe error: no add-tag", r["add_tag"] == [], r["add_tag"])

    # f. :latest is exempt — still moved even when the target is skipped.
    r = run_retag_step(body, skip="true", target_digest="sha256:aaa", also_latest="true")
    check("latest exempt: exits 0", r["rc"] == 0, r["out"])
    check("latest exempt: add-tag moves :latest only",
          len(r["add_tag"]) == 1 and lat in r["add_tag"][0] and tgt not in r["add_tag"][0],
          r["add_tag"])

    # g. Dry run prints the decision without writing.
    r = run_retag_step(body, skip="true", target_digest="sha256:aaa", dry_run="true")
    check("dry run: exits 0", r["rc"] == 0, r["out"])
    check("dry run: says would skip", "would skip" in r["out"], r["out"])
    check("dry run: no add-tag", r["add_tag"] == [], r["add_tag"])

    # Empty source digest can't be compared — fail rather than guess.
    r = run_retag_step(body, skip="true", target_digest="sha256:aaa", source_digest="")
    check("empty source digest: exits 1", r["rc"] == 1, r["out"])
    check("empty source digest: no add-tag", r["add_tag"] == [], r["add_tag"])

    # ---- badge push: must never fail a caller's CI over a cosmetic README ----
    node_body = extract_step(CI_NODE, "badges", "Commit + push")
    go_body = extract_step(CI_GO, "badges", "Commit + push")
    print("\nci-node / ci-go · badges · Commit + push")
    check("ci-node and ci-go bodies are identical", node_body == go_body,
          "the two must not drift")

    r = run_badge_push_step(node_body, push_mode="ok")
    check("successful push exits 0", r["rc"] == 0, r["out"])
    check("successful push pushes once", r["pushes"] == 1, r["pushes"])
    check("successful push emits no warning", "::warning::" not in r["out"], r["out"])

    # The default-on case that must not break anyone: caller granted only read.
    r = run_badge_push_step(node_body, push_mode="denied")
    check("read-only token exits 0", r["rc"] == 0, r["out"])
    check("read-only token warns", "::warning::" in r["out"], r["out"])
    check("read-only token names the fix", "contents: write" in r["out"], r["out"])
    check("read-only token offers the opt-out", "update_badges" in r["out"], r["out"])
    check("read-only token does not retry", r["pulls"] == 0, r["pulls"])

    r = run_badge_push_step(node_body, push_mode="transient")
    check("race with a concurrent push rebases once", r["pulls"] == 1, r["pulls"])
    check("race retry succeeds", r["rc"] == 0, r["out"])

    # Contract changed 2026-08-11 (hard-error audit): this used to assert exit 1 on a
    # push failure that is not a permission problem. That was opt-in-era semantics left
    # in place when badges went default-on in v1.21.0 — it fails the CI of a caller who
    # never asked for badges, over a cosmetic README commit. The error must still be
    # SURFACED; it must not gate the build.
    r = run_badge_push_step(node_body, push_mode="hard")
    check("genuine failure exits 0 (cosmetic feature, default-on)", r["rc"] == 0, r["out"])
    check("genuine failure surfaces the error", "hung up unexpectedly" in r["out"], r["out"])
    check("genuine failure warns", "::warning::" in r["out"], r["out"])
    check("genuine failure offers the opt-out", "update_badges" in r["out"], r["out"])

    r = run_badge_push_step(node_body, push_mode="ok", has_changes=False)
    check("no README change pushes nothing", r["pushes"] == 0, r["pushes"])
    check("no README change exits 0", r["rc"] == 0, r["out"])

    # ---- coverage: badges are on by default, so a missing report must not fail
    # a caller who never asked for a gate. Regression from v1.21.0, caught by
    # <consumer-A-org>/webapp (vitest without --coverage). ----
    cov = extract_step(CI_NODE, "node", "Coverage")
    print("\nci-node · Coverage")

    r = run_coverage_step(cov, summary_pct=None, threshold=0)
    check("missing report without a gate exits 0", r["rc"] == 0, r["out"])
    check("missing report without a gate warns", "::warning::" in r["out"], r["out"])
    check("missing report without a gate names the reporter flag",
          "json-summary" in r["out"], r["out"])
    check("missing report without a gate sets no coverage output",
          "coverage=" not in r["output"], r["output"])

    r = run_coverage_step(cov, summary_pct=None, threshold=80)
    check("missing report WITH a gate exits 1", r["rc"] == 1, r["out"])
    check("missing report WITH a gate says why", "coverage_threshold is 80" in r["out"], r["out"])

    r = run_coverage_step(cov, summary_pct=83.5, threshold=0)
    check("report present exits 0", r["rc"] == 0, r["out"])
    check("report present emits the value", "coverage=83.5" in r["output"], r["output"])

    r = run_coverage_step(cov, summary_pct=50, threshold=80)
    check("below threshold exits 1", r["rc"] == 1, r["out"])
    check("below threshold names both numbers",
          "50%" in r["out"] and "80%" in r["out"], r["out"])

    r = run_coverage_step(cov, summary_pct=90, threshold=80)
    check("above threshold exits 0", r["rc"] == 0, r["out"])

    # ---- fleet drift: pure classification logic, no network ----
    sys.path.insert(0, str(ROOT / "scripts"))
    import fleet_drift as fd
    print("\nfleet_drift · pin classification")
    check("exact latest is current", fd.minors_behind("v1.21.1", "v1.21.1") == 0)
    check("two minors behind", fd.minors_behind("v1.19.0", "v1.21.1") == 2)
    check("six minors behind", fd.minors_behind("v1.15.0", "v1.21.1") == 6)
    check("a major behind is maximal", fd.minors_behind("v0.9.0", "v1.21.1") == 99)
    check("@main is not a release", fd.minors_behind("main", "v1.21.1") is None)
    check("@v1 alias is not a release", fd.minors_behind("v1", "v1.21.1") is None)
    check("a SHA pin is not a release", fd.minors_behind("3d60a0d", "v1.21.1") is None)
    rows = fd.classify([
        {"repo": "o/a", "file": "ci.yml", "workflow": "ci-node", "ref": "v1.21.1"},
        {"repo": "o/b", "file": "d.yml", "workflow": "promote-image", "ref": "v1"},
        {"repo": "o/c", "file": "d.yml", "workflow": "cleanup-gar-images", "ref": "v1.15.0"},
    ], "v1.21.1", 1)
    check("classifies OK / MUTABLE / STALE",
          [r["status"] for r in rows] == ["OK", "MUTABLE", "STALE"],
          [r["status"] for r in rows])
    md = fd.render_md(rows, "v1.21.1")
    check("markdown lists only the problems", md.count("| MUTABLE |") == 1 and md.count("| STALE |") == 1)
    check("markdown omits healthy pins", "o/a" not in md)
    check("clean fleet renders a clean report",
          "are current" in fd.render_md([{"repo": "o/a", "file": "c", "workflow": "w",
                                          "ref": "v1.21.1", "status": "OK", "detail": ""}], "v1.21.1"))
    # ---- GAR policy resolver: one enum, with the deprecated boolean folded in ----
    resolver = extract_step(GAR, "cleanup", "Resolve immutable-tag policy")
    print("\ncleanup-gar-images · Resolve immutable-tag policy")

    r = run_policy_step(resolver)
    check("default resolves to enforce", "policy=enforce" in r["output"], r["output"])
    check("default exits 0", r["rc"] == 0, r["out"])

    for p in ("enforce", "preserve", "unlock"):
        r = run_policy_step(resolver, policy_in=p)
        check(f"{p} passes through", f"policy={p}" in r["output"], r["output"])

    r = run_policy_step(resolver, policy_in="lock-it-please")
    check("an unknown policy FAILS the job", r["rc"] == 1, r["out"])
    check("an unknown policy names the valid values", "enforce" in r["out"], r["out"])

    # Back-compat: the deprecated boolean still means "leave it unlocked".
    r = run_policy_step(resolver, relock_in="false")
    check("relock_immutable_tags:false maps to unlock",
          "policy=unlock" in r["output"], r["output"])
    check("the deprecated boolean warns", "deprecated" in r["out"].lower(), r["out"])
    r = run_policy_step(resolver, policy_in="preserve", relock_in="true")
    check("the boolean's default does not override the policy",
          "policy=preserve" in r["output"], r["output"])

    # A registry build cache is a MOVING tag; `enforce` lets it be created once and
    # never updated, so the cache freezes at its first push and silently stops helping.
    # v2.4.0 dropped `buildcache` from the default keep-set and warns when a caller
    # opts back into it under `enforce`.
    def warned(res):
        return "keep_tags contains 'buildcache'" in res["out"]

    r = run_policy_step(resolver, policy_in="enforce", keep_tags="latest,buildcache")
    check("enforce + buildcache warns", warned(r), r["out"])
    check("enforce + buildcache does NOT fail the job", r["rc"] == 0, r["out"])

    r = run_policy_step(resolver, policy_in="enforce", keep_tags="latest, buildcache")
    check("the warning survives whitespace (csv() strips it, so must we)",
          warned(r), r["out"])

    r = run_policy_step(resolver, policy_in="enforce", keep_tags="latest")
    check("enforce without buildcache is quiet", not warned(r), r["out"])

    for p in ("preserve", "unlock"):
        r = run_policy_step(resolver, policy_in=p, keep_tags="latest,buildcache")
        check(f"{p} + buildcache is quiet — that is the supported combination",
              not warned(r), r["out"])

    # Substring matches would fire on an unrelated tag that merely contains the word.
    for tag in ("latest,mybuildcache", "buildcache-old", "latest,buildcaches"):
        r = run_policy_step(resolver, policy_in="enforce", keep_tags=tag)
        check(f"'{tag}' does not trip the warning", not warned(r), r["out"])

    # ---- GAR permission pre-flight: one probe, two verdicts ----
    perm = extract_step(GAR, "cleanup", "Verify permission to toggle immutability")
    print("\ncleanup-gar-images · Verify permission to toggle immutability")

    r = run_perm_step(perm, granted=True)
    check("granted exits 0", r["rc"] == 0, r["out"])
    check("granted records can_update=true", "can_update=true" in r["output"], r["output"])

    r = run_perm_step(perm, started="true", granted=False)
    check("locked + denied records can_update=false", "can_update=false" in r["output"], r["output"])

    # Locked repo, no permission: DEGRADE rather than fail. Tagged images are
    # undeletable under immutability, but untagged manifests are not — so the
    # sweep does what it still can and names what it could not.
    r = run_perm_step(perm, started="true", granted=False)
    check("locked + denied degrades instead of failing", r["rc"] == 0, r["out"])
    check("locked + denied marks the run degraded",
          "degraded=true" in r["output"], r["output"])
    check("locked + denied says tagged images are skipped",
          "tagged" in r["out"].lower(), r["out"])

    # Unlocked repo under enforce: warn, but let the sweep do its real job.
    r = run_perm_step(perm, started="false", granted=False)
    check("unlocked + denied does NOT fail the sweep", r["rc"] == 0, r["out"])
    check("unlocked + denied warns the policy is not in effect",
          "LEFT UNLOCKED" in r["out"] and "::warning::" in r["out"], r["out"])
    check("unlocked + denied names the fix",
          "artifactregistry.repositories.update" in r["out"], r["out"])

    # ---- GAR executor: a degraded run deletes what it still can ----
    execstep = extract_step(GAR, "cleanup", "Execute deletions")
    print("\ncleanup-gar-images · Execute deletions")

    r = run_exec_step(execstep, degraded="false")
    check("normal run deletes tagged and untagged", len(r["deleted"]) == 4, r["deleted"])
    check("normal run exits 0", r["rc"] == 0, r["out"])

    r = run_exec_step(execstep, degraded="true")
    check("degraded run deletes ONLY untagged",
          sorted(r["deleted"]) == ["r/img@sha256:u1", "r/img@sha256:u2"], r["deleted"])
    check("degraded run does not fail the job", r["rc"] == 0, r["out"])
    check("degraded run warns", "::warning::" in r["out"], r["out"])
    check("degraded run names how many it skipped",
          "2" in r["out"] and "tagged" in r["out"].lower(), r["out"])
    check("degraded run reports it in the summary",
          "tagged" in r["summary"].lower(), r["summary"])

    # ---- GAR executor: the async-operation poll 403 (2026-09-06) ----
    # gcloud's delete is ASYNC: it returns an operation id, then polls that operation
    # resource — and the poll can 403 AFTER the image is already gone. del_one() bucketed
    # any unrecognised stderr as FAIL, so 13 successful deletions failed the nightly job
    # on <consumer-C-project-id> (run 33989209302); all 13 digests were independently confirmed absent.
    OP_403 = ("PERMISSION_DENIED: Permission denied on operation "
              "projects/p/locations/asia-southeast1/operations/abc123 (or it may not exist)")
    GONE = "NOT_FOUND: Image not found."

    r = run_exec_step(execstep, delete_err=OP_403, describe_err=GONE)
    check("op-poll 403 + gone on readback does NOT fail the job", r["rc"] == 0, r["out"])
    check("op-poll 403 + gone on readback counts as deleted",
          "deleted=4" in r["output"], r["output"])
    check("readback recoveries are counted separately, not silently folded in",
          "recovered=4" in r["out"], r["out"])
    check("readback recovery warns rather than passing silently",
          "::warning::" in r["out"] and "readback" in r["out"], r["out"])
    check("readback recovery is visible in the summary",
          "readback" in r["summary"].lower(), r["summary"])

    # The negative that keeps the branch honest. If the image is STILL THERE, the delete
    # really did fail and must stay red — otherwise this fix launders every unknown error
    # into a success, which is far worse than the noise it removes.
    r = run_exec_step(execstep, delete_err=OP_403, describe_err=None)
    check("error + image still present still FAILS the job", r["rc"] != 0, r["out"])
    check("error + image still present is reported as failed",
          "failed=4" in r["output"], r["output"])
    check("error + image still present is not counted as deleted",
          "deleted=0" in r["output"], r["output"])

    # A readback that fails for its OWN reason (denied, not absent) is not evidence of
    # deletion. Only an explicit not-found counts.
    r = run_exec_step(execstep, delete_err=OP_403,
                      describe_err="PERMISSION_DENIED: caller lacks artifactregistry.repositories.get")
    check("readback that 403s is NOT treated as proof of deletion", r["rc"] != 0, r["out"])
    check("readback that 403s is reported as failed", "failed=4" in r["output"], r["output"])

    # The pre-existing classifications must not regress: both are recognised BEFORE the
    # readback branch, so neither should ever reach a describe call.
    r = run_exec_step(execstep, delete_err="is referenced by parent manifests")
    check("kept-parent still classified without a readback", r["rc"] == 0, r["out"])
    check("kept-parent still counts as skipped, not deleted",
          "skipped=4" in r["output"] and "deleted=0" in r["output"], r["output"])
    check("kept-parent does not trigger the readback warning",
          "recovered=0" in r["out"], r["out"])

    r = run_exec_step(execstep, delete_err="NOT_FOUND: Requested entity was not found.")
    check("already-gone still classified without a readback", r["rc"] == 0, r["out"])
    check("already-gone still counts as skipped",
          "skipped=4" in r["output"], r["output"])

    # And a clean run must not gain a phantom recovery count.
    r = run_exec_step(execstep, degraded="false")
    check("clean run reports zero recoveries", "recovered=0" in r["out"], r["out"])

    # ---- GAR end-state: the repo must end an applied run LOCKED by default ----
    relock = extract_step(GAR, "cleanup", "Ensure immutable-tag end-state")
    print("\ncleanup-gar-images · Ensure immutable-tag end-state")

    r = run_relock_step(relock)
    check("happy path exits 0", r["rc"] == 0, r["out"])
    check("happy path re-enables", "--immutable-tags" in r["calls"], r["calls"])
    check("happy path verifies by readback", "describe" in r["calls"], r["calls"])

    # The new behaviour: a repo that was NEVER locked ends the run locked.
    r = run_relock_step(relock, started="false")
    check("enforce locks a repo that started unlocked", r["rc"] == 0, r["out"])
    check("enforce actually calls update", "--immutable-tags" in r["calls"], r["calls"])
    check("enforce readback-verifies too", "describe" in r["calls"], r["calls"])

    # The dangerous case: gcloud says OK but the repo is still unlocked.
    r = run_relock_step(relock, update_ok=True, readback="false")
    check("unlocked-after-relock FAILS the job", r["rc"] == 1, r["out"])
    check("unlocked-after-relock says UNLOCKED", "UNLOCKED" in r["out"], r["out"])
    check("unlocked-after-relock gives the fix command",
          "--immutable-tags" in r["out"], r["out"])
    r = run_relock_step(relock, started="false", update_ok=True, readback="false")
    check("failed ENFORCE fails the job too", r["rc"] == 1, r["out"])

    # Trust the readback, not the exit code: update fails but repo is protected.
    r = run_relock_step(relock, update_ok=False, readback="true")
    check("readback wins over a failed update", r["rc"] == 0, r["out"])

    r = run_relock_step(relock, update_ok=False, readback="false")
    check("genuine relock failure exits 1", r["rc"] == 1, r["out"])

    # preserve = the pre-v2.1.0 contract: restore what was there, nothing more.
    r = run_relock_step(relock, policy="preserve", started="true")
    check("preserve relocks a repo that started locked",
          r["rc"] == 0 and "--immutable-tags" in r["calls"], r["calls"])
    r = run_relock_step(relock, policy="preserve", started="false")
    check("preserve leaves an unlocked repo alone", r["rc"] == 0, r["out"])
    check("preserve touches nothing", r["calls"].strip() == "", r["calls"])

    # Opt-out: warn loudly, change nothing, do not fail.
    r = run_relock_step(relock, policy="unlock")
    check("opt-out exits 0", r["rc"] == 0, r["out"])
    check("opt-out warns it is left unlocked", "LEFT UNLOCKED" in r["out"], r["out"])
    check("opt-out touches nothing", r["calls"].strip() == "", r["calls"])

    # Missing permission is asymmetric: enforcing cannot lose a guarantee that
    # was never there, so it warns; a repo that STARTED locked was never
    # unlocked either (the pre-flight fails the job before any deletion).
    r = run_relock_step(relock, started="false", can_update="false")
    check("enforce without permission does not fail the job", r["rc"] == 0, r["out"])
    check("enforce without permission touches nothing", r["calls"].strip() == "", r["calls"])
    r = run_relock_step(relock, started="true", can_update="false")
    check("no-permission + started-locked does not cry UNLOCKED",
          r["rc"] == 0 and "FAILED TO RE-LOCK" not in r["out"], r["out"])

    # ---- Pages smoke check: a green deploy is not a working site ----
    smoke = extract_step(PAGES, "deploy", "Smoke check")
    print("\ndeploy-cloudflare-pages · Smoke check")

    r = run_smoke_step(smoke)
    check("healthy first response passes", r["rc"] == 0, r["out"])
    check("healthy first response stops at one request", r["attempts"] == 1, r["attempts"])

    # Pages is eventually consistent: a 404 then a 200 must not fail the deploy.
    r = run_smoke_step(smoke, statuses=["404", "404", "200"], attempts=5)
    check("retries through propagation", r["rc"] == 0, r["out"])
    check("stops as soon as it is healthy", r["attempts"] == 3, r["attempts"])

    r = run_smoke_step(smoke, statuses=["500"], attempts=3)
    check("persistent bad status fails", r["rc"] == 1, r["out"])
    check("persistent bad status exhausts attempts", r["attempts"] == 3, r["attempts"])
    check("failure names the URL", "https://x.pages.dev/" in r["out"], r["out"])

    # The outage case: 200, but the wrong bundle is being served.
    r = run_smoke_step(smoke, expect='<title>ConsumerC</title>',
                       bodies=["<div id=\"root\"></div>"], attempts=2)
    check("200 with a missing marker FAILS", r["rc"] == 1, r["out"])
    check("missing marker is named", "ConsumerC" in r["out"], r["out"])

    r = run_smoke_step(smoke, expect='id="root"\n<title>ConsumerC</title>',
                       bodies=['<div id="root"></div><title>ConsumerC</title>'])
    check("all markers present passes", r["rc"] == 0, r["out"])

    r = run_smoke_step(smoke, base="", attempts=1)
    check("no URL to test fails clearly", r["rc"] == 1, r["out"])
    check("no URL explains why", "no deployment URL" in r["out"], r["out"])

    # ---- retire-gar-packages under immutability ----
    # A locked repository refuses `packages delete` for any package holding a
    # tagged image, and this workflow exits 1 on the raw gcloud error. Both
    # backend repos are locked, so the whole workflow is a trap until it does
    # what the image sweep does: detect, pre-flight, unlock, act, restore.
    # Unlike the sweep there is no degraded half-run to fall back to — a
    # package delete is all-or-nothing — so a locked repo with no permission
    # must fail BEFORE anything is deleted, not partway through.
    print("\nretire-gar-packages · immutability handling")

    detect = extract_step(RETIRE, "retire", "Check tag immutability")
    r = run_immutable_step(detect, state="true")
    check("locked repo is detected", "immutable=true" in r["output"], r["output"])
    r = run_immutable_step(detect, state="false")
    check("unlocked repo is detected", "immutable=false" in r["output"], r["output"])
    r = run_immutable_step(detect, describe_ok=False)
    check("undescribable repo reads as unlocked, does not abort",
          r["rc"] == 0 and "immutable=false" in r["output"], r["out"])

    perm = extract_step(RETIRE, "retire", "Verify permission to toggle immutability")
    r = run_perm_step(perm, started="true", granted=True)
    check("retire · granted exits 0", r["rc"] == 0, r["out"])
    check("retire · granted records can_update=true",
          "can_update=true" in r["output"], r["output"])

    # The whole point: fail closed, and say WHY, before the destructive step.
    r = run_perm_step(perm, started="true", granted=False)
    check("retire · locked + denied FAILS the run", r["rc"] == 1, r["out"])
    check("retire · locked + denied blames immutability, not gcloud",
          "immutable" in r["out"].lower(), r["out"])
    check("retire · locked + denied names the missing permission",
          "artifactregistry.repositories.update" in r["out"], r["out"])

    endstate = extract_step(RETIRE, "retire", "Ensure immutable-tag end-state")
    r = run_relock_step(endstate, policy="preserve", started="true",
                        can_update="true", readback="true")
    check("retire · a locked repo ends the run locked again", r["rc"] == 0, r["out"])
    check("retire · re-lock is confirmed by readback, not exit code",
          "describe" in r["calls"], r["calls"])

    r = run_relock_step(endstate, policy="preserve", started="true",
                        can_update="true", update_ok=False, readback="false")
    check("retire · failing to restore the lock FAILS the run", r["rc"] == 1, r["out"])
    check("retire · failed restore names the repair command",
          "--immutable-tags" in r["out"], r["out"])

    # Preserve semantics: a repo that was never locked is left as it was found.
    r = run_relock_step(endstate, policy="preserve", started="false",
                        can_update="true", readback="false")
    check("retire · an unlocked repo is left unlocked", r["rc"] == 0, r["out"])
    check("retire · leaving it unlocked does not run an update",
          "--immutable-tags" not in r["calls"], r["calls"])

    execstep = extract_step(RETIRE, "retire", "Execute retirement")
    r = run_retire_exec_step(execstep)
    check("retire · a clean delete counts the package",
          "retired=1" in r["output"], r["output"])
    r = run_retire_exec_step(execstep, fail_with="FAILED_PRECONDITION: repository has immutable tags")
    check("retire · a delete failure still fails the run", r["rc"] == 1, r["out"])
    check("retire · an immutability failure is named as such",
          "immutab" in r["out"].lower(), r["out"])

    # ---- cleanup-gar-images · Fail on inert images ----
    inert_step = extract_step(GAR, "cleanup", "Fail on inert images")
    print("\ncleanup-gar-images · Fail on inert images")
    IMG = "r-docker.pkg.dev/p/repo/legacy"
    PAT = r"^v\d+\.\d+\.\d+$"

    r = run_inert_step(inert_step, flag="false", inert=[IMG])
    check("flag off + inert exits 0", r["rc"] == 0, r["out"])

    r = run_inert_step(inert_step, flag="true", inert=[IMG])
    check("flag on + inert exits 1", r["rc"] == 1, r["out"])
    check("flag on + inert emits ::error::", "::error::" in r["out"], r["out"])
    check("error names the image", IMG in r["out"], r["out"])
    check("error names the release pattern", PAT in r["out"], r["out"])
    check("error says how to fix it",
          "release_tag_pattern" in r["out"] and "allow_inert_images" in r["out"], r["out"])
    check("flag on + inert lists the image in the summary", IMG in r["summary"], r["summary"])

    r = run_inert_step(inert_step, flag="true", inert=[IMG, IMG + "2"])
    check("one ::error:: per inert image", r["out"].count("::error::") >= 2
          and IMG + "2" in r["out"], r["out"])

    r = run_inert_step(inert_step, flag="true", inert=[])
    check("flag on + nothing inert exits 0", r["rc"] == 0, r["out"])

    r = run_inert_step(inert_step, flag="true", inert=[], inert_allowed=[IMG])
    check("flag on + only allow-listed inert exits 0", r["rc"] == 0, r["out"])
    check("allow-listed inert raises no ::error::", "::error::" not in r["out"], r["out"])

    r = run_inert_step(inert_step, flag="true", inert=[IMG], plan=False)
    check("flag on + no plan file exits 0 (the plan step already failed the run)",
          r["rc"] == 0, r["out"])

    gar_job = yaml.safe_load(GAR.read_text())["jobs"]["cleanup"]["steps"]
    inert_defn = next(s for s in gar_job if s.get("name") == "Fail on inert images")
    cond = str(inert_defn.get("if", ""))
    check("inert step is gated on the flag and not-cancelled, not on dry_run",
          "fail_on_inert" in cond and "!cancelled()" in cond and "dry_run" not in cond, cond)
    check("inert step is the LAST step", gar_job[-1] is inert_defn or
          gar_job[-1].get("name") == "Fail on inert images",
          [s.get("name") for s in gar_job][-2:])

    # ---- cleanup-gar-images · stranded :latest cleanup ----
    #
    # Removes a TAG REFERENCE, never a digest. A moving :latest left in a repo
    # that has since been LOCKED is otherwise permanent: it pins its digest alive,
    # `keep_tags` shields it from the sweep, and an immutable repo refuses to move
    # or remove it. Dropping `latest` from keep_tags instead is NOT equivalent —
    # under build-once/promote a released digest carries both a :<sha> tag and
    # vX.Y.Z, so deleting the digest would take a release with it.
    #
    # This is a CONVERGENCE RULE, not a one-shot: it deletes :latest, then finds
    # nothing, forever. That is why it defaults to true and runs on the schedule.
    print("\ncleanup-gar-images · Clean up stranded :latest")
    clatest = extract_step(GAR, "cleanup", "Clean up stranded :latest tag")

    # A dry run is the READ path: report what is there, touch nothing. It is the
    # only way to see a keep-set digest at all — the plan JSON enumerates
    # to_delete/blocked_by_parent, never the kept.
    r = run_cleanup_latest_step(clatest, dry_run="true")
    check("latest · dry run exits 0", r["rc"] == 0, r["out"])
    check("latest · dry run deletes nothing", r["deletes"] == [], r["calls"])
    check("latest · dry run reports the digest behind the tag",
          "sha256:dead0" in r["out"], r["out"])

    r = run_cleanup_latest_step(clatest, dry_run="false")
    check("latest · apply exits 0", r["rc"] == 0, r["out"])
    check("latest · apply deletes the tag", len(r["deletes"]) == 1, r["calls"])
    check("latest · apply targets pkg:latest, never a digest",
          any(":latest" in d and "@sha256" not in d for d in r["deletes"]), r["deletes"])
    check("latest · apply counts what it removed",
          "tags_deleted=1" in r["output"], r["output"])

    # Convergence: the second run finds nothing and must stay green.
    r = run_cleanup_latest_step(clatest, dry_run="false", existing=())
    check("latest · an already-absent tag exits 0", r["rc"] == 0, r["out"])
    check("latest · an already-absent tag deletes nothing", r["deletes"] == [], r["calls"])
    check("latest · an already-absent tag counts zero",
          "tags_deleted=0" in r["output"], r["output"])

    # Matching must be EXACT. gcloud's `--filter=tag:x` is a has/contains
    # operator, not equality, so a repo carrying `latest-rc` could be read as
    # having `latest` — and the delete would then fail on a tag that never
    # existed. Nothing is destroyed either way, but a confusing red run is not
    # an acceptable substitute for a clean no-op.
    r = run_cleanup_latest_step(clatest, dry_run="false", existing=("latest-rc", "v1.0.0"))
    check("latest · a similarly-named tag is NOT treated as :latest",
          r["deletes"] == [], r["calls"])
    check("latest · a similarly-named tag leaves the run green", r["rc"] == 0, r["out"])

    # Every image in the repo, not just one.
    r = run_cleanup_latest_step(clatest, dry_run="false",
                                packages=("host/p/repo/core", "host/p/repo/gateway"))
    check("latest · sweeps every package in the plan", len(r["deletes"]) == 2, r["calls"])

    # ---- the policy gate, which is what makes defaulting to true safe ----
    #
    # Under `enforce` a moving :latest CANNOT be pushed, so any :latest present is
    # stranded by definition. Under `preserve` that only holds if the repo is
    # already locked. Under `unlock` the repo is deliberately left writable and
    # :latest may be a live, updating tag — exactly the case `preserve` exists for.
    r = run_cleanup_latest_step(clatest, dry_run="false", policy="preserve", started="true")
    check("latest · preserve + already locked cleans up", len(r["deletes"]) == 1, r["calls"])

    r = run_cleanup_latest_step(clatest, dry_run="false", policy="preserve", started="false")
    check("latest · preserve + unlocked leaves a live :latest alone",
          r["deletes"] == [], r["calls"])
    check("latest · preserve + unlocked exits 0", r["rc"] == 0, r["out"])
    check("latest · preserve + unlocked says why it declined",
          "live" in r["out"].lower(), r["out"])

    r = run_cleanup_latest_step(clatest, dry_run="false", policy="unlock", started="true")
    check("latest · unlock never touches :latest even if locked",
          r["deletes"] == [], r["calls"])

    # Divergence from the sweep's own semantics: the sweep DEGRADES on
    # locked+no-permission (skip tagged, exit green), which is right for a
    # retention policy. Here it would mean reporting a cleanup that did not happen.
    r = run_cleanup_latest_step(clatest, dry_run="false", degraded="true")
    check("latest · degraded FAILS rather than reporting success", r["rc"] == 1, r["out"])
    check("latest · degraded blames immutability", "immutab" in r["out"].lower(), r["out"])
    check("latest · degraded names the missing permission",
          "artifactregistry.repositories.update" in r["out"], r["out"])
    check("latest · degraded names the service account, not a generic fallback",
          "sa@p.iam.gserviceaccount.com" in r["out"], r["out"])
    check("latest · degraded deletes nothing", r["deletes"] == [], r["calls"])

    gar_doc = yaml.safe_load(GAR.read_text())
    inputs = gar_doc[True]["workflow_call"]["inputs"]
    check("latest · cleanup_latest_tag defaults to true",
          inputs["cleanup_latest_tag"]["default"] is True, inputs["cleanup_latest_tag"])
    check("latest · cleanup_latest_tag is a boolean",
          inputs["cleanup_latest_tag"]["type"] == "boolean", inputs["cleanup_latest_tag"])
    check("latest · the CSV delete_tags input is gone", "delete_tags" not in inputs,
          sorted(inputs))

    step = [s for s in gar_doc["jobs"]["cleanup"]["steps"]
            if s.get("name") == "Clean up stranded :latest tag"][0]
    check("latest · the step is gated on the input",
          "cleanup_latest_tag" in str(step.get("if", "")), step.get("if"))
    # It is a convergence rule, so it must NOT be limited to manual dispatch.
    check("latest · is not restricted to workflow_dispatch",
          "event_name" not in str(step.get("if", "")), step.get("if"))

    # Ordering is load-bearing: the plan is built long before any tag is touched,
    # so the reviewed dry-run digest set still matches what the sweep does. The
    # now-untagged digest is reclaimed on the NEXT run, by design.
    names = [s.get("name") for s in gar_doc["jobs"]["cleanup"]["steps"]]
    check("latest · runs after the sweep, preserving plan/apply parity",
          names.index("Clean up stranded :latest tag") > names.index("Execute deletions"), names)
    check("latest · runs before the re-lock, i.e. inside the unlock window",
          names.index("Clean up stranded :latest tag")
          < names.index("Ensure immutable-tag end-state"), names)

    # ---- writers · keep_enabled_count -------------------------------------
    #
    # The writers disable; they never destroy. Destruction needs the quarantine
    # clock and the Cloud Run consumer scan, which live in cleanup-secret-versions
    # and which these workflows deliberately lack the IAM to perform.
    for wf, job in WRITERS:
        print(f"\n{wf.stem} · {DISABLE_STEP}")
        body = extract_step(wf, job, DISABLE_STEP)
        doc = yaml.safe_load(wf.read_text())
        inputs = doc[True]["workflow_call"]["inputs"]

        check(f"{wf.stem} · keep_enabled_count defaults to '1'",
              inputs["keep_enabled_count"]["default"] == "1",
              inputs.get("keep_enabled_count"))
        check(f"{wf.stem} · keep_enabled_count is a string, as the repo's other counts are",
              inputs["keep_enabled_count"]["type"] == "string",
              inputs.get("keep_enabled_count"))

        # 1. Fresh secret: the version this run added is the only ENABLED one.
        r = run_disable_keep_step(body, keep="1", enabled=("7",))
        check(f"{wf.stem} · sole version is never disabled", r["disabled"] == [], r["calls"])
        check(f"{wf.stem} · sole version exits 0", r["rc"] == 0, r["out"])

        # 2. The steady state these workflows maintain — one superseded version.
        r = run_disable_keep_step(body, keep="1", enabled=("7", "6"))
        check(f"{wf.stem} · keep=1 disables exactly the superseded version",
              r["disabled"] == ["6"], r["calls"])

        # 3. keep=2 buys a rollback target that needs no re-enable.
        r = run_disable_keep_step(body, keep="2", enabled=("7", "6", "5"))
        check(f"{wf.stem} · keep=2 leaves one previous version enabled",
              r["disabled"] == ["5"], r["calls"])

        # 4. A pre-existing ENABLED tail: swept, and said out loud. This is the
        #    one case where the default is NOT identical to the old behaviour.
        r = run_disable_keep_step(body, keep="1", enabled=("7", "6", "5", "4"))
        check(f"{wf.stem} · keep=1 sweeps a pre-existing tail",
              r["disabled"] == ["6", "5", "4"], r["calls"])
        check(f"{wf.stem} · sweeping a tail emits a warning",
              "::warning::" in r["out"], r["out"])

        # 5. `latest` resolves to the newest ENABLED version, so it is never touched.
        check(f"{wf.stem} · never disables the latest-resolving version",
              "7" not in r["disabled"], r["disabled"])

        # 6. Destruction is not this workflow's job, at any input.
        check(f"{wf.stem} · never destroys", r["destroys"] == [], r["calls"])

        # 7. keep=0 would disable every version and strand `latest`.
        r = run_disable_keep_step(body, keep="0", enabled=("7", "6"))
        check(f"{wf.stem} · keep=0 is rejected", r["rc"] != 0, r["out"])
        check(f"{wf.stem} · keep=0 disables nothing", r["disabled"] == [], r["calls"])

        # 8. A non-numeric input must not reach `[ -lt ]` as a bare word.
        r = run_disable_keep_step(body, keep="all", enabled=("7", "6"))
        check(f"{wf.stem} · non-numeric keep_enabled_count is rejected",
              r["rc"] != 0, r["out"])
        check(f"{wf.stem} · non-numeric keep_enabled_count disables nothing",
              r["disabled"] == [], r["calls"])

        # 9. Ordering: disable only after the services rolled onto the new version.
        names = [s.get("name") for s in job_steps(wf, job)]
        check(f"{wf.stem} · disables after the Cloud Run roll",
              names.index(DISABLE_STEP) > names.index("Force new Cloud Run revision(s)"),
              names)

    # sync-bundle-key alone fails hard on a disable error; the two rotators
    # tolerate it with `|| true` because the credential is already live by then.
    r = run_disable_keep_step(extract_step(SYNC, "sync", DISABLE_STEP),
                              keep="1", enabled=("7", "6"), disable_fails=True)
    check("sync-bundle-key · a failed disable fails the step", r["rc"] != 0, r["out"])

    # ── cleanup-secret-versions · Collect target secrets ──────────────────────
    # The workflow's stated IAM contract is secretVersionManager + run.viewer +
    # logging.viewer. Listing every secret in the project needs a fourth thing it
    # never mentions — project-level secretmanager.secrets.list — which locks out
    # exactly the resource-scoped callers the fleet moved to.
    body = extract_step(SWEEP, "cleanup", "Collect target secrets")
    print("\ncleanup-secret-versions · Collect target secrets")

    r = run_collect_targets_step(body, secrets_list="app-secrets", can_list=False)
    check("named secrets sweep without project-level list", r["rc"] == 0, r["out"])
    check("named secrets resolve as targets", r["targets"] == ["app-secrets"], r["targets"])

    r = run_collect_targets_step(body, secrets_list="app-secrets, api-env",
                                 can_list=False, existing=("app-secrets", "api-env"))
    check("several named secrets resolve", r["targets"] == ["api-env", "app-secrets"], r["targets"])

    # A typo must still be caught — a sweep that silently covers nothing reads as success.
    r = run_collect_targets_step(body, secrets_list="app-secrets,ap-secrets", can_list=False)
    check("a misnamed secret aborts", r["rc"] == 1, r["out"])
    check("a misnamed secret is named in the error", "ap-secrets" in r["out"], r["out"])

    # Sweeping EVERYTHING still needs the project list, and still warns.
    r = run_collect_targets_step(body, secrets_list="", can_list=True,
                                 existing=("app-secrets", "api-env"))
    check("empty list sweeps every secret", r["targets"] == ["api-env", "app-secrets"], r["targets"])
    check("empty list warns", "::warning::" in r["out"], r["out"])

    # ── cleanup-secret-versions · etag handling + all-failed execute ─────────
    # Secret Manager returns the etag WITH literal quotes (a live run: both calls failed
    # FAILED_PRECONDITION because the plan stripped them). The stub holds the quoted form and
    # rejects anything else.
    print("\ncleanup-secret-versions · etag + execute failure accounting")
    Q = '"165292b156ce2f"'
    r = run_sweep_versions_step(extract_step(SWEEP, "cleanup", "Collect secret versions and quarantine clock"),
                                etag=Q)
    check("plan keeps the etag exactly as the API returned it (quotes included)",
          [x["etag"] for x in r["rows"]] == [Q], r["rows"] or r["out"])

    ex = extract_step(SWEEP, "cleanup", "Execute")
    plan = {"disable": [{"secret": "s", "version": 2, "etag": Q}],
            "destroy": [{"secret": "s", "version": 1, "etag": '"aa11"'}]}
    r = run_sweep_execute_step(ex, plan=plan)
    check("quoted etags are passed through and both mutations succeed",
          r["rc"] == 0 and r["outputs"].get("disabled") == "1" and r["outputs"].get("destroyed") == "1",
          r["out"])

    # Every planned mutation fails: the job must fail, not conclude SUCCESS with 0/0.
    r = run_sweep_execute_step(ex, plan=plan, fail_versions=(1, 2))
    check("every mutation failed: step exits non-zero", r["rc"] != 0, r["out"])
    check("every mutation failed: ::error names the counts",
          "::error::" in r["out"] and "0 of 2" in r["out"], r["out"])
    check("every mutation failed: summary states planned vs succeeded",
          "planned" in r["summary"] and "succeeded" in r["summary"], r["summary"])

    # Partial success stays a warning (a rotation landed mid-run on one version).
    r = run_sweep_execute_step(ex, plan=plan, fail_versions=(2,))
    check("partial success: step still exits 0", r["rc"] == 0, r["out"])
    check("partial success: per-version warning kept",
          "::warning::Could not disable s:2" in r["out"], r["out"])
    check("partial success: summary states planned vs succeeded",
          "2 planned" in r["summary"] and "1 succeeded" in r["summary"], r["summary"])

    # Nothing planned is not a failure; dry run is not a failure.
    r = run_sweep_execute_step(ex, plan={"disable": [], "destroy": []})
    check("empty plan: exits 0", r["rc"] == 0, r["out"])
    r = run_sweep_execute_step(ex, plan=plan, dry_run="true", fail_versions=(1, 2))
    check("dry run: exits 0 and mutates nothing", r["rc"] == 0 and r["outputs"].get("disabled") == "0", r["out"])
    # destroy disabled: only the disable is attempted
    r = run_sweep_execute_step(ex, plan=plan, enable_destroy="false", fail_versions=(2,))
    check("enable_destroy=false, the one disable fails: step fails", r["rc"] != 0, r["out"])

    # ---- cleanup-cloud-run-revisions: prune plan + execute deletions --------
    #
    # Deletes Cloud Run revisions; all three projects repinned to it 2026-09-15.
    # It was the only deletion workflow in the repo with zero executable
    # coverage of its `run:` bodies.
    print("\ncleanup-cloud-run-revisions · Compute prune plan")
    planstep = extract_step(REVISIONS, "prune", "Compute prune plan")

    # 1. keep_last boundary: a service with MORE revisions than keep_last
    # deletes exactly the surplus; one with FEWER deletes nothing.
    many_revs = [(f"many-r{i:02d}", f"2024-01-{32 - i:02d}T00:00:00Z") for i in range(1, 14)]
    few_revs = [(f"few-r{i}", f"2024-01-{9 - i:02d}T00:00:00Z") for i in range(1, 6)]
    r = run_prune_plan_step(planstep, services={
        "many": {"revisions": many_revs},
        "few": {"revisions": few_revs},
    }, keep_last="10")
    check("plan exits 0", r["rc"] == 0, r["out"])
    by_svc = {s["service"]: s for s in r["plan"]["services"]}
    check("more revisions than keep_last deletes exactly the surplus",
          len(by_svc["many"]["to_delete"]) == 3, by_svc["many"])
    check("the surplus is the OLDEST revisions, not arbitrary ones",
          set(by_svc["many"]["to_delete"]) == {"many-r11", "many-r12", "many-r13"},
          by_svc["many"]["to_delete"])
    check("fewer revisions than keep_last deletes nothing",
          by_svc["few"]["to_delete"] == [], by_svc["few"])
    check("candidates output sums both services", "candidates=3" in r["output"], r["output"])

    # 2. A revision holding traffic is never a candidate, even when it is old
    # enough to fall outside the keep window — tested for all three sources of
    # "holds traffic": latestReadyRevisionName, spec.traffic, status.traffic.
    protect_revs = [(f"p-r{i:02d}", f"2024-02-{32 - i:02d}T00:00:00Z") for i in range(1, 13)]
    oldest = "p-r12"

    r = run_prune_plan_step(planstep, services={
        "svc": {"revisions": protect_revs, "latest_ready": oldest},
    }, keep_last="10")
    check("latestReadyRevisionName protects an out-of-window revision",
          oldest not in r["plan"]["services"][0]["to_delete"], r["plan"])
    check("only the other out-of-window revision is still a candidate",
          r["plan"]["services"][0]["to_delete"] == ["p-r11"], r["plan"])

    r = run_prune_plan_step(planstep, services={
        "svc": {"revisions": protect_revs, "spec_traffic": [oldest]},
    }, keep_last="10")
    check("a spec.traffic entry protects an out-of-window revision",
          oldest not in r["plan"]["services"][0]["to_delete"], r["plan"])

    r = run_prune_plan_step(planstep, services={
        "svc": {"revisions": protect_revs, "status_traffic": [oldest]},
    }, keep_last="10")
    check("a status.traffic entry protects an out-of-window revision",
          oldest not in r["plan"]["services"][0]["to_delete"], r["plan"])

    # 3. dry_run: the body itself has no dry_run branch — the skip is a
    # workflow-level `if:` on the "Execute deletions" step, so assert THAT
    # rather than pretending the body behaves differently under dry_run.
    exec_step_doc = next(
        s for s in yaml.safe_load(REVISIONS.read_text())["jobs"]["prune"]["steps"]
        if s.get("name") == "Execute deletions"
    )
    check("Execute deletions only runs when dry_run is false",
          exec_step_doc.get("if") == "inputs.dry_run == false", exec_step_doc.get("if"))

    # 4 + 5. exec: the plan -> exec hand-off through /tmp/prune-plan.json, and
    # gcloud stderr classification (in-use / not-found = skipped, else FAIL).
    print("\ncleanup-cloud-run-revisions · Execute deletions")
    execstep = extract_step(REVISIONS, "prune", "Execute deletions")

    handoff_plan = {"services": [
        {"service": "svcA", "to_delete": ["revA-1", "revA-2"]},
        {"service": "svcB", "to_delete": ["revB-1"]},
    ]}
    r = run_prune_exec_step(execstep, plan=handoff_plan)
    check("exec deletes exactly the (service, revision) pairs the plan named",
          sorted(r["deleted"]) == ["revA-1", "revA-2", "revB-1"], r["deleted"])
    check("a clean run exits 0", r["rc"] == 0, r["out"])
    check("a clean run reports deleted=3 skipped=0",
          "deleted=3 skipped=0" in r["output"] or
          ("deleted=3" in r["output"] and "skipped=0" in r["output"]), r["output"])

    # REGRESSION GUARD: `err=$(gcloud ... 2>&1) || rc=$?` in del_one() must stay on
    # the `||` form. GitHub's `shell: bash` runs this step under `-eo pipefail`, and
    # the body's own `set -uo pipefail` does not clear `-e` — a bare
    # `err=$(failing_cmd); rc=$?` lets `-e` fire on the assignment itself, aborting
    # the whole step before this if/elif classification ever runs, so a routine
    # "revision is in use" delete would kill the run instead of being skipped and
    # counted. (It did: found by this coverage, fixed in the same change — see
    # DECISIONS.md.) The three checks below exercise exactly that classification.
    class_plan = {"services": [{"service": "svc", "to_delete": ["in-use-rev"]}]}
    r = run_prune_exec_step(execstep, plan=class_plan, delete_errors={
        "in-use-rev": "FAILED_PRECONDITION: revision is in use and cannot be deleted",
    })
    check("an in-use failure is skipped, not fatal", r["rc"] == 0, r["out"])
    check("an in-use failure is reported as skipped(in-use)",
          "OK skipped(in-use) svc/in-use-rev" in r["out"], r["out"])
    check("an in-use failure is counted in $GITHUB_OUTPUT's skipped=",
          "skipped=1" in r["output"], r["output"])

    gone_plan = {"services": [{"service": "svc", "to_delete": ["gone-rev"]}]}
    r = run_prune_exec_step(execstep, plan=gone_plan, delete_errors={
        "gone-rev": "NOT_FOUND: Requested entity was not found.",
    })
    check("a not-found failure is skipped, not fatal", r["rc"] == 0, r["out"])
    check("a not-found failure is reported as skipped(gone)",
          "OK skipped(gone) svc/gone-rev" in r["out"], r["out"])
    check("a not-found failure is counted in $GITHUB_OUTPUT's skipped=",
          "skipped=1" in r["output"], r["output"])

    fail_plan = {"services": [{"service": "svc", "to_delete": ["bad-rev"]}]}
    r = run_prune_exec_step(execstep, plan=fail_plan, delete_errors={
        "bad-rev": "INTERNAL: something unexpected broke",
    })
    check("a genuinely unrecognised gcloud error FAILS, not skipped",
          "FAIL svc/bad-rev" in r["out"], r["out"])
    check("an unrecognised failure exits the job non-zero", r["rc"] == 1, r["out"])
    check("an unrecognised failure still writes deleted=/skipped= to $GITHUB_OUTPUT "
          "— the failure path must not skip the output entirely",
          "deleted=0" in r["output"] and "skipped=0" in r["output"], r["output"])

    # ── deploy-cloudflare-worker ────────────────────────────────────────────
    print("\ndeploy-cloudflare-worker · Resolve ref and worker name")
    body = extract_step(CFWORKER, "deploy", "Resolve ref and worker name")

    r = run_worker_resolve_step(body, ref_in="", fallback="v1.2.3", require="true")
    check("a semver tag passes the gate", r["rc"] == 0, r["out"])
    check("empty ref falls back to the trigger ref", r.get("ref") == "v1.2.3", r)
    check("worker name defaults to the directory", r.get("worker_name") == "cf-worker", r)

    # The gate exists for the dispatch typo: deploying 'v1.2' must cost seconds, not a roll.
    r = run_worker_resolve_step(body, ref_in="v1.2", require="true")
    check("a non-semver ref fails when required", r["rc"] == 1, r["out"])
    check("the rejected ref is named", "v1.2" in r["out"], r["out"])

    r = run_worker_resolve_step(body, ref_in="some-branch", require="false", name_in="w")
    check("the gate is off by default", r["rc"] == 0, r["out"])
    check("an explicit worker name wins", r.get("worker_name") == "w", r)

    print("\ndeploy-cloudflare-worker · Decide whether the worker changed")
    body = extract_step(CFWORKER, "deploy", "Decide whether the worker changed")
    hist = [("v1.0.0", {"cf-worker/index.js": "a", "other/x": "1"}),
            ("v1.1.0", {"other/x": "2"})]

    r = run_worker_changed_step(body, watch_paths="", history=hist, ref="v1.1.0")
    check("empty watch_paths never skips", r["skip"] == "false", r)

    r = run_worker_changed_step(body, watch_paths="cf-worker/", history=hist, ref="v1.1.0")
    check("untouched worker dir skips", r["skip"] == "true", r)

    r = run_worker_changed_step(body, watch_paths="other/", history=hist, ref="v1.1.0")
    check("a touched path deploys", r["skip"] == "false", r)

    # Several paths: ANY of them changing must deploy, or a workflow-file edit is swallowed.
    r = run_worker_changed_step(body, watch_paths="cf-worker/\nother/",
                                history=hist, ref="v1.1.0")
    check("any watched path changing deploys", r["skip"] == "false", r)

    # The first release has nothing to diff against; skipping it would ship nothing, ever.
    r = run_worker_changed_step(body, watch_paths="cf-worker/",
                                history=[("v1.0.0", {"cf-worker/index.js": "a"})],
                                ref="v1.0.0")
    check("the first tag never skips", r["skip"] == "false", r)

    # Blank lines in a YAML block scalar are normal; they must not become a path.
    r = run_worker_changed_step(body, watch_paths="\n  cf-worker/  \n\n",
                                history=hist, ref="v1.1.0")
    check("blank/padded watch_paths lines are ignored", r["skip"] == "true", r)

    print("\ndeploy-cloudflare-worker · Deploy worker")
    body = extract_step(CFWORKER, "deploy", "Deploy worker")

    r = run_worker_deploy_step(body)
    check("default deploy exits 0", r["rc"] == 0, r["out"])
    check("default resolves wrangler from the lockfile",
          r["argv"] == "--yes wrangler deploy", r["argv"])

    r = run_worker_deploy_step(body, version="4.42.0", env_name="staging", dry_run="true")
    check("version, env and dry-run all reach wrangler",
          r["argv"] == "--yes wrangler@4.42.0 deploy --env staging --dry-run", r["argv"])

    # An unset optional must not become an empty argument — `--env ''` is not the same as
    # omitting --env, and wrangler would deploy the wrong config.
    r = run_worker_deploy_step(body, env_name="")
    check("an empty env adds no --env flag", "--env" not in r["argv"], r["argv"])


    # ── bootstrap-cf-service ────────────────────────────────────────────────
    print("\nbootstrap-cf-service · Validate inputs")
    body = extract_step(CFSERVICE, "bootstrap", "Validate inputs")

    r = run_cf_validate_step(body, mode="sideways")
    check("an unknown mode is rejected", r["rc"] == 1, r["out"])

    # dns-only ALWAYS needs gcloud: the domain mapping is the whole route.
    r = run_cf_validate_step(body, mode="dns-only", service="s",
                             wif="w", sa="a", project="p")
    check("dns-only with full GCP inputs passes", r["rc"] == 0, r["out"])
    check("dns-only needs gcloud", r["env"].get("need_gcloud") == "true", r["env"])

    r = run_cf_validate_step(body, mode="dns-only", service="s")
    check("dns-only without WIF fails", r["rc"] == 1, r["out"])

    r = run_cf_validate_step(body, mode="dns-only", wif="w", sa="a", project="p")
    check("dns-only without a service fails", r["rc"] == 1, r["out"])

    # The one path that needs no GCP access at all — today's proxied caller.
    r = run_cf_validate_step(body, mode="proxied", run_url="svc-x-as.a.run.app")
    check("proxied with an explicit URL needs no GCP", r["rc"] == 0, r["out"])
    check("proxied with an explicit URL skips auth",
          r["env"].get("need_gcloud") == "false", r["env"])

    r = run_cf_validate_step(body, mode="proxied", service="s",
                             wif="w", sa="a", project="p")
    check("proxied can derive the URL with WIF", r["rc"] == 0, r["out"])
    check("deriving the URL needs gcloud", r["env"].get("need_gcloud") == "true", r["env"])

    r = run_cf_validate_step(body, mode="proxied")
    check("proxied with neither URL nor service fails", r["rc"] == 1, r["out"])

    print("\nbootstrap-cf-service · Resolve the Cloud Run URL")
    body = extract_step(CFSERVICE, "bootstrap", "Resolve the Cloud Run URL")

    # The scheme must come off: it is used as a CNAME target and a Host header, and
    # "https://x.run.app" is valid in neither.
    r = run_cf_runurl_step(body)
    check("a resolved URL loses its scheme",
          r["outputs"].get("cloud_run_url") == "svc-x-as.a.run.app", r["outputs"])

    r = run_cf_runurl_step(body, run_url="given-as.a.run.app")
    check("an explicit URL is used verbatim",
          r["outputs"].get("cloud_run_url") == "given-as.a.run.app", r["outputs"])

    r = run_cf_runurl_step(body, live_url="")
    check("an unreadable service fails loudly", r["rc"] == 1, r["out"])

    print("\nbootstrap-cf-service · Upsert the DNS record")
    body = extract_step(CFSERVICE, "bootstrap", "Upsert the DNS record")

    r = run_cf_dns_step(body, mode="dns-only")
    check("dns-only points at ghs and is unproxied",
          r["sent"]["content"] == "ghs.googlehosted.com" and r["sent"]["proxied"] is False,
          r["sent"])
    check("no existing record creates", r["method"] == "POST", r["method"])

    r = run_cf_dns_step(body, mode="proxied", existing_id="rec1")
    check("proxied points at the run.app host and is proxied",
          r["sent"]["content"] == "svc-x-as.a.run.app" and r["sent"]["proxied"] is True,
          r["sent"])
    check("an existing record is patched, not duplicated", r["method"] == "PATCH", r["method"])

    r = run_cf_dns_step(body, mode="proxied", dry="true")
    check("dry_run writes nothing", r["sent"] is None, r["sent"])
    check("dry_run still says what it would do", "would upsert" in r["out"], r["out"])

    print("\nbootstrap-cf-service · Upsert the Origin Rule (Host header override)")
    body = extract_step(CFSERVICE, "bootstrap", "Upsert the Origin Rule (Host header override)")

    r = run_cf_originrule_step(body, existing_rules=[])
    check("an empty ruleset gets our rule", r["method"] == "PUT", r["method"])
    check("the rule overrides Host to the run.app host",
          r["sent"]["rules"][0]["action_parameters"]["host_header"] == "svc-new-as.a.run.app",
          r["sent"])

    # The entrypoint is written WHOLE, so an unrelated rule that is not preserved is silently
    # deleted from the zone. This is the failure this test exists for.
    other = {"expression": '(http.host eq "other.example.com")', "action": "route",
             "action_parameters": {"host_header": "other-as.a.run.app"},
             "id": "srv1", "version": "3", "last_updated": "x", "ref": "r1"}
    r = run_cf_originrule_step(body, existing_rules=[other])
    exprs = [x["expression"] for x in r["sent"]["rules"]]
    check("an unrelated rule survives the splice",
          '(http.host eq "other.example.com")' in exprs, exprs)
    check("our rule is appended", len(r["sent"]["rules"]) == 2, r["sent"])
    # CF 400s on PUT if server-assigned fields are echoed back.
    kept = [x for x in r["sent"]["rules"] if x["expression"] != '(http.host eq "img.example.com")'][0]
    check("server-assigned fields are stripped from kept rules",
          not any(k in kept for k in ("id", "version", "last_updated", "ref")), kept)

    # Re-running must refresh in place, not stack a second rule for the same host.
    stale = {"expression": '(http.host eq "img.example.com")', "action": "route",
             "action_parameters": {"host_header": "svc-OLD-as.a.run.app"}, "id": "s2"}
    r = run_cf_originrule_step(body, existing_rules=[stale])
    check("a re-run does not stack a duplicate rule", len(r["sent"]["rules"]) == 1, r["sent"])
    check("a re-run refreshes a stale origin host",
          r["sent"]["rules"][0]["action_parameters"]["host_header"] == "svc-new-as.a.run.app",
          r["sent"])

    # No entrypoint yet for this phase ⇒ create the ruleset, not PUT to a missing one.
    r = run_cf_originrule_step(body, ruleset_exists=False)
    check("a missing entrypoint ruleset is created", r["method"] == "POST", r["method"])
    check("the created ruleset declares the origin phase",
          r["sent"]["phase"] == "http_request_origin", r["sent"])

    r = run_cf_originrule_step(body, dry="true")
    check("dry_run writes no ruleset", r["sent"] is None, r["sent"])

    # ── bootstrap-cf-service: retarget_from (v4.1.0) ────────────────────────
    print("\nbootstrap-cf-service · retarget_from · Validate inputs")
    body = extract_step(CFSERVICE, "bootstrap", "Validate inputs")
    full = dict(mode="dns-only", service="new", wif="w", sa="a", project="p")
    r = run_cf_validate_step(body, **full, retarget_from="old", smoke_path="/healthz")
    check("retarget_from with smoke_path passes", r["rc"] == 0, r["out"])
    r = run_cf_validate_step(body, **full, retarget_from="old")
    check("retarget_from without smoke_path is refused", r["rc"] == 1, r["out"])
    r = run_cf_validate_step(body, **full, retarget_from="new", smoke_path="/healthz")
    check("retarget_from == service is refused", r["rc"] == 1, r["out"])
    r = run_cf_validate_step(body, mode="proxied", service="new", wif="w", sa="a", project="p",
                             retarget_from="old", smoke_path="/healthz")
    check("retarget_from with mode: proxied is refused", r["rc"] == 1, r["out"])
    r = run_cf_validate_step(body, **full)
    check("an empty retarget_from changes nothing", r["rc"] == 0, r["out"])

    print("\nbootstrap-cf-service · environment input")
    cfdoc = yaml.safe_load(CFSERVICE.read_text())
    envin = cfdoc[True]["workflow_call"]["inputs"].get("environment") or {}
    check("environment input is an optional string defaulting to ''",
          envin.get("type") == "string" and envin.get("required") is False and envin.get("default") == "",
          envin)
    envexpr = str(cfdoc["jobs"]["bootstrap"].get("environment", ""))
    check("the bootstrap job's environment is wired to inputs.environment",
          "inputs.environment" in envexpr, envexpr)
    check("an empty environment yields no environment (null, not '')",
          "|| null" in envexpr, envexpr)

    print("\nbootstrap-cf-service · retarget_from · Converge")
    body = extract_step(CFSERVICE, "bootstrap", "Converge the Cloud Run domain mapping")
    r = run_cf_retarget_step(body, current="svc-old")
    check("default: a mapping on another service still refuses",
          r["rc"] == 1 and not has_call(r, "domain-mappings delete"), r["out"])
    r = run_cf_retarget_step(body, current="svc-old", retarget_from="svc-old")
    check("retarget: current == retarget_from succeeds", r["rc"] == 0, r["out"])
    writes = [c for c in r["calls"] if "domain-mappings delete" in c or "domain-mappings create" in c]
    check("retarget deletes then creates",
          len(writes) == 2 and "delete" in writes[0] and "create" in writes[1]
          and "--service=svc-new" in writes[1], r["calls"])
    check("retarget records T_DELETE", r["env"].get("T_DELETE", "").isdigit(), r["env"])
    # F3: a failed delete leaves the old mapping serving: no T_DELETE, so no map-back advice.
    r = run_cf_retarget_step(body, current="svc-old", retarget_from="svc-old", delete_fails=True)
    check("F3: a failed delete fails the step and records no T_DELETE",
          r["rc"] != 0 and "T_DELETE" not in r["env"] and not has_call(r, "domain-mappings create"),
          r["env"])
    sbody = extract_step(CFSERVICE, "bootstrap", "Summary")
    s = run_cf_retarget_step(sbody, retarget_from="svc-old", job_status="failure",
                             t_delete=r["env"].get("T_DELETE", ""))
    check("F3: a failed delete prints no map-back command",
          "domain-mappings" not in s["summary"] and "map back" not in s["summary"], s["summary"])
    # F4: after a failed CREATE no mapping exists, so the map-back must not depend on delete.
    r = run_cf_retarget_step(body, current="svc-old", retarget_from="svc-old", create_fails=True)
    check("F4: a failed create after a successful delete records T_DELETE",
          r["rc"] != 0 and r["env"].get("T_DELETE", "").isdigit(), r["env"])
    s = run_cf_retarget_step(sbody, retarget_from="svc-old", job_status="failure",
                             t_delete=r["env"].get("T_DELETE", ""))
    lines = s["summary"].splitlines()
    di = [i for i, l in enumerate(lines) if "domain-mappings delete" in l]
    check("F4: map-back delete line tolerates NOT_FOUND (|| true) and create is its own line",
          len(di) == 1 and "|| true" in lines[di[0]] and "&&" not in " ".join(lines)
          and any("domain-mappings create --service=svc-old" in l for l in lines[di[0] + 1:]),
          s["summary"])
    r = run_cf_retarget_step(body, current="svc-third", retarget_from="svc-old")
    check("a third service still refuses",
          r["rc"] == 1 and not has_call(r, "domain-mappings delete"), r["out"])
    r = run_cf_retarget_step(body, current="svc-new", retarget_from="svc-old")
    check("already on service is a no-op",
          r["rc"] == 0 and not has_call(r, "domain-mappings delete")
          and not has_call(r, "domain-mappings create"), r["calls"])
    r = run_cf_retarget_step(body, current="svc-old", retarget_from="svc-old", dry="true")
    check("dry run makes no writes and prints the plan",
          r["rc"] == 0 and not has_call(r, "domain-mappings delete")
          and not has_call(r, "domain-mappings create") and "svc-old" in r["out"]
          and "would" in r["out"], r["out"])

    print("\nbootstrap-cf-service · retarget_from · Wait for the managed certificate")
    body = extract_step(CFSERVICE, "bootstrap", "Wait for the managed certificate")
    r = run_cf_retarget_step(body, ready_at=0, retarget_from="svc-old", timeout="120")
    check("retarget: a cert timeout FAILS", r["rc"] == 1, r["out"])
    check("retarget polls every 30s", r["elapsed"] % 30 == 0 and r["elapsed"] >= 120, r["elapsed"])
    r = run_cf_retarget_step(body, ready_at=0, timeout="120")
    check("non-retarget: a cert timeout still only warns",
          r["rc"] == 0 and "::warning::" in r["out"], r["out"])
    r = run_cf_retarget_step(body, ready_at=3, retarget_from="svc-old")
    check("retarget: cert arriving in time succeeds", r["rc"] == 0, r["out"])

    print("\nbootstrap-cf-service · retarget_from · Smoke probe")
    body = extract_step(CFSERVICE, "bootstrap", "Smoke probe")
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_host="200")
    check("retarget: probe 200 passes and records T_OK",
          r["rc"] == 0 and r["env"].get("T_OK", "").isdigit(), r["out"])
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_host="401")
    check("retarget: an empty smoke_status means 200 (401 fails)", r["rc"] == 1, r["out"])
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_host="000")
    check("retarget: no response FAILS (non-retarget only warns)", r["rc"] == 1, r["out"])
    r = run_cf_retarget_step(body, curl_host="000")
    check("non-retarget: no response still warns", r["rc"] == 0, r["out"])

    print("\nbootstrap-cf-service · retarget_from · Summary")
    body = extract_step(CFSERVICE, "bootstrap", "Summary")
    r = run_cf_retarget_step(body, retarget_from="svc-old", job_status="failure",
                             t_delete="1000000000")
    check("failure after delete prints the map-back command",
          "domain-mappings delete --domain=img.example.com" in r["summary"]
          and "domain-mappings create --service=svc-old" in r["summary"], r["summary"])
    r = run_cf_retarget_step(body, retarget_from="svc-old", job_status="success",
                             t_delete="1000000000", t_ok="1000000900")
    check("success records the outage window", "15m" in r["summary"], r["summary"])
    check("success prints no map-back command",
          "domain-mappings create" not in r["summary"], r["summary"])
    r = run_cf_retarget_step(body, job_status="success")
    check("no retarget: no outage line", "outage" not in r["summary"].lower(), r["summary"])

    print("\nbootstrap-cf-service · retarget_from · Pre-flight the retarget")
    body = extract_step(CFSERVICE, "bootstrap", "Pre-flight the retarget")
    r = run_cf_retarget_step(body, retarget_from="svc-old")
    check("healthy target passes", r["rc"] == 0, r["out"])
    check("pre-flight probes the run.app URL at smoke_path",
          "https://svc-new-as.a.run.app/healthz" in r["curls"], r["curls"])
    bad = {"status": {"url": "https://svc-new-as.a.run.app",
                      "conditions": [{"type": "Ready", "status": "False"}],
                      "latestCreatedRevisionName": "r2", "latestReadyRevisionName": "r1",
                      "traffic": [{"revisionName": "r1", "percent": 100}]}}
    r = run_cf_retarget_step(body, retarget_from="svc-old", svc_json=bad)
    check("latest revision not Ready refuses", r["rc"] == 1, r["out"])
    split = {"status": {"url": "https://svc-new-as.a.run.app",
                        "conditions": [{"type": "Ready", "status": "True"}],
                        "latestCreatedRevisionName": "r2", "latestReadyRevisionName": "r2",
                        "traffic": [{"revisionName": "r2", "percent": 50},
                                    {"revisionName": "r1", "percent": 50}]}}
    r = run_cf_retarget_step(body, retarget_from="svc-old", svc_json=split)
    check("less than 100% traffic on the latest revision refuses", r["rc"] == 1, r["out"])
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_run="401")
    check("probe 401 (want 200) refuses", r["rc"] == 1, r["out"])
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_run="401", want="401")
    check("an explicit smoke_status is honoured", r["rc"] == 0, r["out"])
    r = run_cf_retarget_step(body, retarget_from="svc-old", svc_json={})
    check("a missing service refuses", r["rc"] == 1, r["out"])
    check("pre-flight never deletes", not has_call(r, "domain-mappings"), r["calls"])

    print("\nbootstrap-cf-service · authorized-domains pre-flight")
    body = extract_step(CFSERVICE, "bootstrap", "Pre-flight the domain-mapping permission and ownership")
    r = run_cf_authdomains_step(body, host="api.example.com")
    check("a listed parent domain passes", r["rc"] == 0, r["out"])
    check("it queries the authorizeddomains endpoint with the caller's token",
          any("/v1/projects/p/locations/r/authorizeddomains" in c for c in r["curls"])
          and has_call(r, "print-access-token"), (r["curls"], r["calls"]))
    r = run_cf_authdomains_step(body, host="example.com")
    check("a listed domain equal to the host passes", r["rc"] == 0, r["out"])
    r = run_cf_authdomains_step(body, host="sub.api.example.com")
    check("a nested hostname is covered by the listed parent", r["rc"] == 0, r["out"])
    r = run_cf_authdomains_step(body, host="notexample.com")
    check("notexample.com is NOT covered by example.com",
          r["rc"] == 1 and "Nothing was deleted" in r["out"] and "Search Console" in r["out"]
          and "bot@p.iam.gserviceaccount.com" in r["out"], r["out"])
    r = run_cf_authdomains_step(body, payload="{}")
    check("a missing domains key counts as empty and refuses",
          r["rc"] == 1 and "Nothing was deleted" in r["out"], r["out"])
    r = run_cf_authdomains_step(body, payload='{"domains":[]}')
    check("an empty domains list refuses", r["rc"] == 1, r["out"])
    r = run_cf_authdomains_step(body, status="403", payload='{"error":{"code":403}}')
    check("HTTP 403 refuses and names run.authorizeddomains.list",
          r["rc"] == 1 and "run.authorizeddomains.list" in r["out"]
          and "Nothing was deleted" in r["out"], r["out"])
    r = run_cf_authdomains_step(body, token_fails=True)
    check("no access token refuses", r["rc"] == 1, r["out"])
    r = run_cf_authdomains_step(body, host="api.example.com")
    check("the check never touches a domain mapping", not has_call(r, "domain-mappings"), r["calls"])
    wf = CFSERVICE.read_text()
    m = re.search(r"- name: Pre-flight the domain-mapping permission and ownership\n(.*?)\n      - name:",
                  wf, re.S)
    head = m.group(1).split("env:")[0] if m else ""
    check("the step runs for dns-only, retarget or not, and on a dry run",
          m is not None and "inputs.mode == 'dns-only'" in head
          and "retarget_from" not in head and "dry_run" not in head, head)
    check("the step precedes the converge step",
          "Pre-flight the domain-mapping permission and ownership" in wf
          and wf.index("Pre-flight the domain-mapping permission and ownership")
          < wf.index("Converge the Cloud Run domain mapping"))

    print("\nbootstrap-cf-service · retarget_from · Smoke probe retry")
    body = extract_step(CFSERVICE, "bootstrap", "Smoke probe")
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_seq=["rc35", "rc35", "rc35", "200"])
    check("retarget: TLS failures then 200 passes",
          r["rc"] == 0 and r["env"].get("T_OK", "").isdigit(), r["out"])
    check("retarget: it waited between tries", r["elapsed"] >= 45 and len(r["curls"]) == 4,
          (r["elapsed"], r["curls"]))
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_seq=["000", "000", "200"])
    check("retarget: HTTP 000 then 200 passes", r["rc"] == 0, r["out"])
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_seq=["rc35"],
                             probe_timeout="60", probe_interval="15")
    check("retarget: never connecting inside the window fails after the window",
          r["rc"] == 1 and r["elapsed"] >= 60 and "T_OK" not in r["env"],
          (r["rc"], r["elapsed"], r["out"]))
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_seq=["rc35", "401"])
    check("retarget: a wrong status after connecting fails at once, without retrying",
          r["rc"] == 1 and len(r["curls"]) == 2 and "401" in r["out"], (r["curls"], r["out"]))
    r = run_cf_retarget_step(body, retarget_from="svc-old", curl_seq=["404"], want="404")
    check("retarget: an explicit smoke_status is honoured", r["rc"] == 0, r["out"])

    print("\nbootstrap-cf-service · retarget_from · CAA warning")
    body = extract_step(CFSERVICE, "bootstrap", "Check CAA records")

    def caa(records):
        stub = ("#!/usr/bin/env bash\n"
                f"echo {shlex.quote(json.dumps({'success': True, 'result': records}))}\n")
        return _run_body(body, {"CF_API_TOKEN": "t", "ZONE_ID": "z", "HOST": "img.example.com",
                                "ZONE_NAME": "example.com"}, stubs={"curl": stub})
    r = caa([{"type": "CAA", "content": '0 issue "letsencrypt.org"'}])
    check("CAA without pki.goog warns", "::warning::" in r["out"] and r["rc"] == 0, r["out"])
    r = caa([{"type": "CAA", "content": '0 issue "pki.goog"'}])
    check("CAA allowing pki.goog is quiet", "::warning::" not in r["out"] and r["rc"] == 0, r["out"])
    r = caa([])
    check("no CAA records is quiet", "::warning::" not in r["out"] and r["rc"] == 0, r["out"])
    # F5: the warning is only useful before Converge deletes the old mapping.
    names = [s.get("name") for s in job_steps(CFSERVICE, "bootstrap")]
    check("F5: CAA check precedes Converge (and so does the zone lookup it needs)",
          names.index("Resolve the Cloudflare zone id") < names.index("Check CAA records")
          < names.index("Converge the Cloud Run domain mapping"), names)

    # ── bootstrap-cf-dns ────────────────────────────────────────────────────
    print("\nbootstrap-cf-dns · Validate the inputs")
    body = extract_step(CFDNS, "bootstrap", "Validate the inputs")

    r = _run_body(body, {"RECORDS": "[]", "RULES": "[]"})
    check("empty arrays are valid", r["rc"] == 0, r["out"])

    r = _run_body(body, {"RECORDS": "{}", "RULES": "[]"})
    check("a non-array records input is rejected", r["rc"] == 1, r["out"])

    # Validating up front matters: a run that writes three records then dies on the fourth
    # leaves the zone in a state nobody declared.
    r = _run_body(body, {"RECORDS": '[{"type":"A","name":"x","content":"1.2.3.4"},'
                                    '{"type":"A","name":"y"}]', "RULES": "[]"})
    check("a record missing content is rejected before any write", r["rc"] == 1, r["out"])
    check("the offending index is named", "records[1]" in r["out"], r["out"])

    r = _run_body(body, {"RECORDS": "[]", "RULES": '[{"hostname":"a.example.com"}]'})
    check("an origin rule without host_header is rejected", r["rc"] == 1, r["out"])

    print("\nbootstrap-cf-dns · Converge the DNS records")
    body = extract_step(CFDNS, "bootstrap", "Converge the DNS records")

    r = run_cfdns_records_step(body, records=[
        {"type": "CNAME", "name": "api", "content": "ghs.googlehosted.com"}])
    check("a new record is POSTed", r["sent"][0]["method"] == "POST", r["sent"])
    check("a short name is qualified against the zone",
          r["sent"][0]["body"]["name"] == "api.example.com", r["sent"][0]["body"])
    check("proxied defaults to false", r["sent"][0]["body"]["proxied"] is False,
          r["sent"][0]["body"])

    r = run_cfdns_records_step(body, records=[
        {"type": "AAAA", "name": "files", "content": "100::", "proxied": True}],
        existing=[{"id": "rec9", "content": "100::"}])
    check("an existing record is PUT, not duplicated", r["sent"][0]["method"] == "PUT", r["sent"])
    check("the existing record id is targeted", "rec9" in r["sent"][0]["url"], r["sent"][0]["url"])
    check("proxied passes through", r["sent"][0]["body"]["proxied"] is True, r["sent"][0]["body"])

    # An already-qualified name must not become api.example.com.example.com.
    r = run_cfdns_records_step(body, records=[
        {"type": "A", "name": "api.example.com", "content": "1.2.3.4"}])
    check("an fqdn name is left alone",
          r["sent"][0]["body"]["name"] == "api.example.com", r["sent"][0]["body"])

    r = run_cfdns_records_step(body, records=[{"type": "A", "name": "@", "content": "1.2.3.4"}])
    check("@ resolves to the apex", r["sent"][0]["body"]["name"] == "example.com",
          r["sent"][0]["body"])

    # THE TXT CASE: several TXT records legitimately share one name (SPF, DMARC, per-vendor
    # verification tokens). Matching on name+type alone would overwrite someone else's token.
    r = run_cfdns_records_step(body,
        records=[{"type": "TXT", "name": "@", "content": "app-verify=NEW"}],
        existing=[{"id": "txt-other", "content": "v=spf1 -all"}])
    check("a TXT with different content creates rather than overwrites",
          r["sent"][0]["method"] == "POST", r["sent"])

    r = run_cfdns_records_step(body,
        records=[{"type": "TXT", "name": "@", "content": "app-verify=NEW"}],
        existing=[{"id": "txt-other", "content": "v=spf1 -all"},
                  {"id": "txt-mine", "content": "app-verify=NEW"}])
    check("a TXT with matching content updates that one",
          r["sent"][0]["method"] == "PUT" and "txt-mine" in r["sent"][0]["url"], r["sent"])

    # `replaces` is how a hostname moves between routing models; without it nothing is deleted.
    r = run_cfdns_records_step(body, records=[
        {"type": "CNAME", "name": "api-cr", "content": "ghs.googlehosted.com",
         "replaces": ["AAAA"]}], existing=[{"id": "stale1", "content": "100::"}])
    check("replaces deletes the stale type first",
          r["sent"][0]["method"] == "DELETE" and "stale1" in r["sent"][0]["url"], r["sent"])
    check("and still upserts the record", r["sent"][1]["method"] in ("POST", "PUT"), r["sent"])

    r = run_cfdns_records_step(body, records=[
        {"type": "CNAME", "name": "api-cr", "content": "ghs.googlehosted.com"}],
        existing=[{"id": "stale1", "content": "100::"}])
    check("without replaces nothing is deleted",
          all(x["method"] != "DELETE" for x in r["sent"]), r["sent"])

    r = run_cfdns_records_step(body, records=[{"type": "A", "name": "x", "content": "1.2.3.4"}],
                               dry="true")
    check("dry_run writes nothing", r["sent"] == [], r["sent"])
    check("dry_run still reports the intent", "would" in r["out"], r["out"])

    print("\nbootstrap-cf-dns · Converge the Origin Rules")
    body = extract_step(CFDNS, "bootstrap", "Converge the Origin Rules")
    mine = [{"hostname": "api.example.com", "host_header": "svc-as.a.run.app"}]

    r = run_cfdns_rules_step(body, rules=mine)
    rules = r["sent"][0]["body"]["rules"]
    check("the rule sets host_header, origin and sni",
          rules[0]["action_parameters"]["host_header"] == "svc-as.a.run.app"
          and rules[0]["action_parameters"]["origin"]["host"] == "svc-as.a.run.app"
          and rules[0]["action_parameters"]["sni"]["value"] == "svc-as.a.run.app", rules)
    check("hostname becomes an exact-match expression",
          rules[0]["expression"] == '(http.host eq "api.example.com")', rules)

    # THE COEXISTENCE CASE. bootstrap-cf-service splices a per-hostname rule into this same
    # document. Default behaviour must not delete it — the inline predecessor's full-ruleset
    # PUT did exactly that.
    other = {"expression": '(http.host eq "img.example.com")', "action": "route",
             "action_parameters": {"host_header": "img-as.a.run.app"},
             "id": "srv1", "version": "2", "last_updated": "x", "ref": "r"}
    r = run_cfdns_rules_step(body, rules=mine, existing_rules=[other])
    exprs = [x["expression"] for x in r["sent"][0]["body"]["rules"]]
    check("another writer's rule is preserved by default",
          '(http.host eq "img.example.com")' in exprs, exprs)
    kept = [x for x in r["sent"][0]["body"]["rules"]
            if x["expression"] == '(http.host eq "img.example.com")'][0]
    check("server-assigned fields are stripped from the kept rule",
          not any(k in kept for k in ("id", "version", "last_updated", "ref")), kept)

    r = run_cfdns_rules_step(body, rules=mine, existing_rules=[other], prune="true")
    exprs = [x["expression"] for x in r["sent"][0]["body"]["rules"]]
    check("prune deletes the undeclared rule",
          '(http.host eq "img.example.com")' not in exprs, exprs)
    check("prune warns about what it dropped", "::warning::" in r["out"], r["out"])

    # Re-running must refresh in place, not stack a duplicate for the same expression.
    stale = {"expression": '(http.host eq "api.example.com")', "action": "route",
             "action_parameters": {"host_header": "OLD-as.a.run.app"}, "id": "s1"}
    r = run_cfdns_rules_step(body, rules=mine, existing_rules=[stale])
    check("a re-run does not stack a duplicate",
          len(r["sent"][0]["body"]["rules"]) == 1, r["sent"][0]["body"])
    check("a re-run refreshes the stale origin",
          r["sent"][0]["body"]["rules"][0]["action_parameters"]["host_header"]
          == "svc-as.a.run.app", r["sent"][0]["body"])

    r = run_cfdns_rules_step(body, rules=mine, ruleset_exists=False)
    check("a missing entrypoint is created", r["sent"][0]["method"] == "POST", r["sent"])
    check("the created ruleset names the origin phase",
          r["sent"][0]["body"]["phase"] == "http_request_origin", r["sent"][0]["body"])

    r = run_cfdns_rules_step(body, rules=mine, dry="true")
    check("dry_run writes no ruleset", r["sent"] == [], r["sent"])

    # ── cloud-run-update ────────────────────────────────────────────────────
    print("\ncloud-run-update · Validate the inputs")
    body = extract_step(CRUPDATE, "update", "Validate the inputs")

    r = _run_body(body, {"ENV_MODE": "update", "SEC_MODE": "set", "BOOST": ""})
    check("valid modes pass", r["rc"] == 0, r["out"])
    r = _run_body(body, {"ENV_MODE": "merge", "SEC_MODE": "set", "BOOST": ""})
    check("an unknown env_vars_mode is rejected", r["rc"] == 1, r["out"])
    r = _run_body(body, {"ENV_MODE": "set", "SEC_MODE": "set", "BOOST": "yes"})
    check("a non-boolean cpu_boost is rejected", r["rc"] == 1, r["out"])

    print("\ncloud-run-update · Apply the configuration")
    body = extract_step(CRUPDATE, "update", "Apply the configuration")

    # THE CENTRAL PROPERTY: an unset input must not appear at all. A workflow that always
    # sent every flag would reset settings the caller never mentioned to this file's defaults.
    r = run_crupdate_apply_step(body)
    check("a bare run targets the service only",
          r["argv"] == ["run", "services", "update", "svc", "--project=p", "--region=r",
                        "--quiet"], r["argv"])

    r = run_crupdate_apply_step(body, max_inst="5")
    check("only the flag that was set is sent",
          [a for a in r["argv"] if a.startswith("--")]
          == ["--project=p", "--region=r", "--max-instances=5", "--quiet"], r["argv"])

    r = run_crupdate_apply_step(body, cpu="1", memory="512Mi", concurrency="80",
                                min_inst="0", max_inst="3", port="8000",
                                req_timeout="60s", runtime_sa="run@p.iam.gserviceaccount.com")
    for want in ["--cpu=1", "--memory=512Mi", "--concurrency=80", "--min-instances=0",
                 "--max-instances=3", "--port=8000", "--timeout=60s",
                 "--service-account=run@p.iam.gserviceaccount.com"]:
        check(f"{want} is passed", want in r["argv"], r["argv"])

    # cpu_boost is a tri-state string precisely so "leave it alone" is expressible.
    r = run_crupdate_apply_step(body, boost="true")
    check("cpu_boost true sends --cpu-boost", "--cpu-boost" in r["argv"], r["argv"])
    r = run_crupdate_apply_step(body, boost="false")
    check("cpu_boost false sends --no-cpu-boost", "--no-cpu-boost" in r["argv"], r["argv"])
    r = run_crupdate_apply_step(body)
    check("cpu_boost empty sends neither",
          not any("cpu-boost" in a for a in r["argv"]), r["argv"])

    # The delimiter must be chosen, not hardcoded: a CORS method list is full of commas, and
    # a comma-joined --set-env-vars would split it into junk variables.
    r = run_crupdate_apply_step(
        body, env_vars="ALLOW_METHODS=GET,POST,PUT\nAPP=abc", env_mode="set")
    flag = [a for a in r["argv"] if a.startswith("--set-env-vars=")][0]
    check("commas in a value survive",
          flag == "--set-env-vars=^@^ALLOW_METHODS=GET,POST,PUT@APP=abc", flag)

    # …and when the values themselves contain the first candidate, the next one is used.
    r = run_crupdate_apply_step(body, env_vars="MAIL=a@b.com\nX=1")
    flag = [a for a in r["argv"] if a.startswith("--update-env-vars=")][0]
    check("a value containing @ moves to the next delimiter",
          flag == "--update-env-vars=^#^MAIL=a@b.com#X=1", flag)

    # If every candidate occurs, guessing would corrupt the value — fail instead.
    r = run_crupdate_apply_step(body, env_vars="X=@ #%|~!+")
    check("no usable delimiter fails loudly", r["rc"] == 1, r["out"])
    check("and says why", "delimiter" in r["out"], r["out"])

    r = run_crupdate_apply_step(body, env_vars="A=1", env_mode="update")
    check("update mode merges", any(a.startswith("--update-env-vars=") for a in r["argv"]),
          r["argv"])
    r = run_crupdate_apply_step(body, env_vars="A=1", env_mode="set")
    check("set mode replaces", any(a.startswith("--set-env-vars=") for a in r["argv"]),
          r["argv"])

    r = run_crupdate_apply_step(body, secrets="/configs/.env=core-env:latest",
                                sec_mode="set")
    check("secrets are passed in gcloud syntax",
          "--set-secrets=^@^/configs/.env=core-env:latest" in r["argv"], r["argv"])

    r = run_crupdate_apply_step(body, clear_env="true", env_vars="A=1")
    check("clear_env_vars precedes the env flags",
          r["argv"].index("--clear-env-vars")
          < min(i for i, a in enumerate(r["argv"]) if "env-vars=" in a and a != "--clear-env-vars"),
          r["argv"])

    # One flag per line: a spec with spaces must arrive as ONE argument, not word-split.
    r = run_crupdate_apply_step(body, extra="--set-cloudsql-instances=p:r:db\n--description=a b c")
    check("extra_args passes each line as one argument",
          "--description=a b c" in r["argv"], r["argv"])
    check("and keeps the other flag", "--set-cloudsql-instances=p:r:db" in r["argv"], r["argv"])

    r = run_crupdate_apply_step(body, max_inst="9", dry="true")
    check("dry_run calls no gcloud", r["argv"] == [], r["argv"])
    check("dry_run prints the command it would run",
          "--max-instances=9" in r["out"], r["out"])


    # ---- validate-alerts: PromQL is executed, not merely linted ----------
    # TODO.md/DECISIONS 2026-09-01: conditionPrometheusQueryLanguage passed the
    # offline lint and was then never run against the API — a green tick from a
    # check that did not check. These pin both halves of the fix.
    lint = extract_step(ALERTS, "validate", "Lint policy files (offline)")

    r = run_alerts_lint_step(lint, {"policy-a.yaml": policy_yaml(PROMQL_COND)})
    check("lint passes a well-formed PromQL policy", r["rc"] == 0, r["out"])
    check("lint reports promql_found", r["outputs"].get("promql_found") == "1", r["outputs"])
    check("lint hands the PromQL query to the exec layer",
          r["promql"] and "consumer_reconciler_runs_total" in r["promql"][0][1], r["promql"])

    r = run_alerts_lint_step(lint, {"policy-a.yaml": policy_yaml(MQL_COND),
                                    "policy-b.yaml": policy_yaml(PROMQL_COND)})
    check("MQL and PromQL are counted separately",
          (r["outputs"].get("mql_found"), r["outputs"].get("promql_found")) == ("1", "1"),
          r["outputs"])

    r = run_alerts_lint_step(lint, {"policy-a.yaml": policy_yaml(
        "  - displayName: promql\n    conditionPrometheusQueryLanguage:\n      duration: 300s\n")})
    check("a PromQL condition with no query fails the lint", r["rc"] != 0, r["out"])

    r = run_alerts_lint_step(lint, {"policy-a.yaml": policy_yaml(
        "  - displayName: promql\n    conditionPrometheusQueryLanguage:\n"
        "      query: up\n      duration: 300\n")})
    check("a non-string PromQL duration fails the lint", r["rc"] != 0, r["out"])

    promql = extract_step(ALERTS, "validate",
                          "Validate PromQL queries against the Monitoring API")
    Q = [("infra/alerts/policy-a.yaml", "up > 0")]

    r = run_promql_step(promql, queries=Q)
    check("a valid PromQL query passes", r["rc"] == 0, r["out"])
    check("promql_checked counts what was executed",
          r["outputs"].get("promql_checked") == "1", r["outputs"])
    check("the query is sent to the Prometheus-compatible endpoint",
          "prometheus/api/v1/query" in r["argv"], r["argv"])
    check("the query travels url-encoded, not spliced into the URL",
          "query=up > 0" in r["argv"] and "--data-urlencode" in r["argv"], r["argv"])

    r = run_promql_step(promql, queries=[], statuses=("200",))
    check("no PromQL queries is not a failure", r["rc"] == 0, r["out"])
    check("and reports zero executed", r["outputs"].get("promql_checked") == "0", r["outputs"])

    r = run_promql_step(promql, queries=Q, statuses=("400",),
                        bodies=['{"status":"error","errorType":"bad_data",'
                                '"error":"parse error: unexpected identifier"}'])
    check("a rejected PromQL query fails the step", r["rc"] != 0, r["out"])
    check("and surfaces the API's own message", "parse error" in r["out"], r["out"])

    # Prometheus can answer 200 with an error envelope; a 2xx must not read as OK.
    r = run_promql_step(promql, queries=Q,
                        bodies=['{"status":"error","error":"execution: bad range"}'])
    check("HTTP 200 with an error envelope still fails", r["rc"] != 0, r["out"])

    # THE PATTERN: never let "could not check" report as "checked and fine".
    r = run_promql_step(promql, queries=Q, statuses=("403",),
                        bodies=['{"error":{"message":"Permission denied"}}'])
    check("403 fails the step rather than passing", r["rc"] != 0, r["out"])
    check("and says the check could not run", "could not run" in r["out"], r["out"])
    check("403 writes no promql_checked at all — 'could not check' is not a count",
          "promql_checked" not in r["outputs"], r["outputs"])

    r = run_promql_step(promql, queries=Q, token="")
    check("a missing access token fails loudly", r["rc"] != 0, r["out"])

    r = run_promql_step(promql, queries=Q * 2, statuses=("200", "400"),
                        bodies=['{"status":"success"}', '{"status":"error","error":"nope"}'])
    check("every query is executed, not just the first", r["calls"] == 2, r["calls"])
    check("one bad query among many fails the step", r["rc"] != 0, r["out"])

    r = run_promql_step(promql, queries=Q, write_qfile=False)
    check("an absent query list fails rather than reporting zero checked",
          r["rc"] != 0 and "promql_checked" not in r["outputs"], r["out"])

    # ---- validate-alerts: the MQL layer, mirrored -----------------------
    # The layer the workflow was built for, and it had no test until now. Same
    # contract as PromQL above, minus the error-envelope case (timeSeries.query
    # signals failure with the status code) and plus the `| condition` strip.
    r = run_alerts_lint_step(lint, {"policy-a.yaml": policy_yaml(MQL_COND)})
    check("lint passes a well-formed MQL policy", r["rc"] == 0, r["out"])
    check("lint hands the MQL query to the exec layer",
          r["mql"] and "run.googleapis.com/request_count" in r["mql"][0][1], r["mql"])

    r = run_alerts_lint_step(lint, {"policy-a.yaml": policy_yaml(
        "  - displayName: mql\n    conditionMonitoringQueryLanguage:\n"
        "      query: |\n        fetch x | ratio numerator: a denominator: b\n")})
    check("the RCA's `numerator:/denominator:` form is rejected offline", r["rc"] != 0, r["out"])
    check("and says so in the language of the fix", "two-stream form" in r["out"], r["out"])

    r = run_alerts_lint_step(lint, {"policy-a.yaml": policy_yaml(
        "  - displayName: mql\n    conditionMonitoringQueryLanguage:\n      duration: 300s\n")})
    check("an MQL condition with no query fails the lint", r["rc"] != 0, r["out"])

    mql = extract_step(ALERTS, "validate", "Validate MQL queries against the Monitoring API")
    M = [("infra/alerts/policy-a.yaml", "fetch cloud_run_revision | metric 'x'")]

    r = run_mql_step(mql, queries=M)
    check("a valid MQL query passes", r["rc"] == 0, r["out"])
    check("mql_checked counts what was executed",
          r["outputs"].get("mql_checked") == "1", r["outputs"])
    check("the query goes to timeSeries:query", "timeSeries:query" in r["argv"], r["argv"])
    check("the query travels as a JSON body, not a URL parameter",
          '"query"' in r["argv"] and "fetch cloud_run_revision" in r["argv"], r["argv"])

    # `| condition` is alerting-only; timeSeries.query rejects it, so the step
    # strips it and validates the pipeline that produces the value.
    r = run_mql_step(mql, queries=[("f.yaml", "fetch x | metric 'y'\n| condition val() > 3")])
    check("the alerting-only `| condition` clause is stripped before the call",
          "condition val()" not in r["argv"], r["argv"])
    check("but the pipeline that produces the value is still sent",
          "fetch x" in r["argv"], r["argv"])

    r = run_mql_step(mql, queries=[])
    check("no MQL queries is not a failure", r["rc"] == 0, r["out"])
    check("and reports zero executed", r["outputs"].get("mql_checked") == "0", r["outputs"])

    r = run_mql_step(mql, queries=M, statuses=("400",),
                     bodies=['{"error":{"message":"Unknown operator: ratio"}}'])
    check("a rejected MQL query fails the step", r["rc"] != 0, r["out"])
    check("and surfaces the API's own message", "Unknown operator" in r["out"], r["out"])

    # THE PATTERN again: "could not check" must never report as "checked".
    r = run_mql_step(mql, queries=M, statuses=("403",),
                     bodies=['{"error":{"message":"Permission denied"}}'])
    check("403 fails the MQL step rather than passing", r["rc"] != 0, r["out"])
    check("403 writes no mql_checked at all",
          "mql_checked" not in r["outputs"], r["outputs"])

    r = run_mql_step(mql, queries=M, token="")
    check("a missing access token fails the MQL step loudly", r["rc"] != 0, r["out"])

    r = run_mql_step(mql, queries=M * 2, statuses=("200", "400"),
                     bodies=['{"timeSeriesData":[]}', '{"error":{"message":"bad"}}'])
    check("every MQL query is executed, not just the first", r["calls"] == 2, r["calls"])
    check("one bad MQL query among many fails the step", r["rc"] != 0, r["out"])

    r = run_mql_step(mql, queries=M, statuses=("500",), bodies=['{}'])
    check("an unexpected HTTP code is a failure, not a pass", r["rc"] != 0, r["out"])

    r = run_mql_step(mql, queries=M, write_qfile=False)
    check("an absent MQL query list fails rather than reporting zero checked",
          r["rc"] != 0 and "mql_checked" not in r["outputs"], r["out"])



    # ---- bootstrap-alerts: JSON and YAML policy sets behave identically -----
    chan = extract_step(BOOTSTRAP, "apply", "Ensure notification channel")
    apply_ = extract_step(BOOTSTRAP, "apply", "Apply alert policies")
    print("\nbootstrap-alerts · displayName extraction")

    # Regression guard for the YAML path that already worked.
    r = run_bootstrap_apply_step(apply_, {"policy-a.yaml": policy_yaml(PROMQL_COND)})
    check("a YAML policy still applies", r["rc"] == 0, r["out"])
    check("and is counted as created", r["outputs"].get("created") == "1", r["outputs"])

    # THE BUG: this set passes validate-alerts' lint (yaml.safe_load reads JSON)
    # and, before the fix, died in the applier claiming displayName was missing.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": policy_json()},
                                 policy_glob="policy-*.json")
    check("a JSON policy applies rather than failing on displayName",
          r["rc"] == 0, r["out"])
    check("and is counted as created", r["outputs"].get("created") == "1", r["outputs"])
    check("the parsed displayName reaches the existence check",
          "Test policy" in r["argv"], r["argv"])

    # Idempotence must key off the same parsed name, or every run re-creates.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": policy_json()},
                                 policy_glob="policy-*.json", existing=("Test policy",))
    check("an existing JSON policy is skipped, not duplicated",
          r["outputs"].get("skipped") == "1", r["outputs"])
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": policy_json()},
                                 policy_glob="policy-*.json", existing=("Test policy",),
                                 force_update="true")
    check("force_update updates the existing JSON policy",
          r["outputs"].get("updated") == "1", r["outputs"])

    # A genuinely nameless policy must still fail -- the fix must not turn a
    # real error into a pass.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": json.dumps({"combiner": "OR"})},
                                 policy_glob="policy-*.json")
    check("a policy with no displayName still fails", r["rc"] != 0, r["out"])
    check("and says so specifically", "no top-level displayName" in r["out"], r["out"])

    # Unparseable input is a failure, not a silent skip.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": "{ not: [valid"},
                                 policy_glob="policy-*.json")
    check("an unparseable policy file fails the step", r["rc"] != 0, r["out"])
    check("and is reported as unparseable", "unparseable" in r["out"], r["out"])

    # A scalar/list top level would make .get() explode; it must be caught.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": "[1, 2]"},
                                 policy_glob="policy-*.json")
    check("a non-mapping policy file fails cleanly",
          r["rc"] != 0 and "not a mapping" in r["out"], r["out"])

    # The channel step carried the identical awk; it must accept JSON too.
    r = run_bootstrap_channel_step(chan, channel=CHANNEL_JSON,
                                   channel_file="email-channel.json")
    check("a JSON channel file resolves a channel", r["rc"] == 0, r["out"])
    check("and the channel name is exported",
          r["outputs"].get("name", "").startswith("projects/"), r["outputs"])
    r = run_bootstrap_channel_step(chan, channel=CHANNEL_OK)
    check("a YAML channel file still resolves", r["rc"] == 0, r["out"])
    r = run_bootstrap_channel_step(chan, channel="type: email\n")
    check("a channel file with no displayName fails", r["rc"] != 0, r["out"])


    # ---- bootstrap-alerts: dry_run and managed (alertgen) updates -----------
    print("\nbootstrap-alerts · dry_run and managed updates")

    # 1. dry_run against a brand-new (unmanaged) policy: plan only, no gcloud
    #    create/update call, exit 0, created counted as if it happened.
    r = run_bootstrap_apply_step(apply_, {"policy-a.yaml": policy_yaml(PROMQL_COND)},
                                 dry_run="true")
    check("dry_run plans a create, does not call gcloud create/update",
          r["rc"] == 0 and " create " not in r["argv"] and " update " not in r["argv"],
          r["argv"])
    check("dry_run says 'would create'", "would create" in r["out"], r["out"])
    check("dry_run still counts the planned create",
          r["outputs"].get("created") == "1", r["outputs"])

    # 2. dry_run with no existing channel: no create call, sentinel output name.
    r = run_bootstrap_channel_step(chan, channel=CHANNEL_OK, dry_run="true")
    check("dry_run does not create a missing channel",
          " create " not in r["argv"], r["argv"])
    check("dry_run reports the sentinel channel name",
          r["outputs"].get("name") == "DRY_RUN_UNCREATED_CHANNEL", r["outputs"])

    # 3. Managed policy, live spec_hash equal: unchanged, no update call.
    live_same = live_managed_policy(spec_hash="0123456789abcdef")
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json(spec_hash="0123456789abcdef")},
                                 policy_glob="policy-*.json", managed_live=[live_same])
    check("managed + equal hash is unchanged", r["rc"] == 0, r["out"])
    check("and no update call is made", "update" not in r["argv"], r["argv"])
    check("unchanged is counted as skipped",
          r["outputs"].get("skipped") == "1", r["outputs"])
    check("an unedited live policy is NOT reported as drift",
          r["outputs"].get("drifted") == "0" and "hand-edited" not in r["out"], r["out"])

    # 3b. A hand-ADDED condition is drift (element-wise projection alone missed it).
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json(spec_hash="0123456789abcdef")},
                                 policy_glob="policy-*.json",
                                 managed_live=[live_managed_policy(extra_conditions=1)])
    check("a hand-added condition is reported as drift", r["outputs"].get("drifted") == "1", r["out"])

    # 3c. Same hash, but the live policy routes to another channel: update it. The hash is
    #     over the placeholder, so without this a recreated channel never propagates.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json(spec_hash="0123456789abcdef")},
                                 policy_glob="policy-*.json",
                                 managed_live=[live_managed_policy(channels=())])
    check("a live policy on the wrong channel is updated even with an equal hash",
          "update" in r["argv"] and r["outputs"].get("updated") == "1", r["out"])

    # 3d. A word-matching filter that also returns a DIFFERENT rule_id must not count.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json(spec_hash="0123456789abcdef")},
                                 policy_glob="policy-*.json",
                                 managed_live=[live_same, live_managed_policy(
                                     name="projects/p/alertPolicies/555",
                                     rule="gofr-http-server-error_ratio-core")])
    check("only an EXACT owner+rule_id match counts", r["outputs"].get("failed") == "0"
          and r["outputs"].get("skipped") == "1", r["out"])

    # 4. Managed policy, live spec_hash different: update called by live name.
    live_diff = live_managed_policy(name="projects/p/alertPolicies/999",
                                    spec_hash="deadbeefdeadbeef")
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json(spec_hash="0123456789abcdef")},
                                 policy_glob="policy-*.json", managed_live=[live_diff])
    check("managed + different hash triggers an update", r["rc"] == 0, r["out"])
    check("and the update targets the live policy name",
          "projects/p/alertPolicies/999" in r["argv"], r["argv"])
    check("counted as updated", r["outputs"].get("updated") == "1", r["outputs"])

    # 5. Same, but mutated by someone other than the applier: warn, still update.
    live_other = live_managed_policy(name="projects/p/alertPolicies/999",
                                     spec_hash="deadbeefdeadbeef",
                                     mutated_by="someone@example.com")
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json(spec_hash="0123456789abcdef")},
                                 policy_glob="policy-*.json", managed_live=[live_other],
                                 applier_sa="applier@proj.iam.gserviceaccount.com")
    check("a foreign mutatedBy is warned about",
          "someone@example.com" in r["out"] and "::warning::" in r["out"], r["out"])
    check("the update still happens despite the warning",
          r["outputs"].get("updated") == "1", r["outputs"])

    # 6. Managed, hash equal, but live content differs on a rendered path
    #    (out-of-band hand edit): drift warning, no update, drifted=1.
    live_drifted = live_managed_policy(spec_hash="0123456789abcdef", combiner="AND")
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json(spec_hash="0123456789abcdef")},
                                 policy_glob="policy-*.json", managed_live=[live_drifted])
    check("drift is warned about", "::warning::" in r["out"] and "hand-edited" in r["out"], r["out"])
    check("no update call is made for a drifted-but-unchanged-hash policy",
          "update" not in r["argv"], r["argv"])
    check("drift is counted", r["outputs"].get("drifted") == "1", r["outputs"])

    # 7. Managed, no label match, but a hand-written policy already holds the
    #    managed displayName: this is an ERROR, not a skip and not a create.
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json()},
                                 policy_glob="policy-*.json",
                                 existing=("HTTP 5xx error ratio",))
    check("a hand-written collision on a managed name fails the step", r["rc"] != 0, r["out"])
    check("and explains it's hand-written/managed",
          "hand-written" in r["out"] and "managed" in r["out"], r["out"])
    check("counted as failed, not created",
          r["outputs"].get("failed") == "1" and r["outputs"].get("created", "0") == "0", r["outputs"])
    check("no create call is made", " create " not in r["argv"], r["argv"])

    # 8. Managed, more than one live policy matches the labels: ambiguous, fail.
    dupe_a = live_managed_policy(name="projects/p/alertPolicies/1")
    dupe_b = live_managed_policy(name="projects/p/alertPolicies/2")
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": managed_policy_json()},
                                 policy_glob="policy-*.json", managed_live=[dupe_a, dupe_b])
    check("more than one label match fails the policy",
          r["outputs"].get("failed") == "1", r["outputs"])

    # 9. Managed file missing a required label (rule_id): error, not a silent
    #    fall-through to the unmanaged path.
    bad_managed = json.dumps({
        "displayName": "No rule id",
        "combiner": "OR",
        "notificationChannels": ["NOTIFICATION_CHANNEL_PLACEHOLDER"],
        "userLabels": {"managed_by": "alertgen", "alertgen_owner": "acme_app",
                       "spec_hash": "0123456789abcdef"},
    })
    r = run_bootstrap_apply_step(apply_, {"policy-a.json": bad_managed},
                                 policy_glob="policy-*.json")
    check("a managed policy missing rule_id fails", r["rc"] != 0, r["out"])
    check("and names the missing label", "rule_id" in r["out"], r["out"])

    # 11. The four extracted step bodies are consumed VERBATIM by another
    #     workflow with its own env -- a stray ${{ }} would silently pick up
    #     THAT workflow's context instead of the values this one wires through
    #     env:, per plans/service-alerts.md §6 mechanism (B).
    guarded_steps = [
        (BOOTSTRAP, "apply", "Ensure notification channel"),
        (BOOTSTRAP, "apply", "Apply alert policies"),
        (ALERTS, "validate", "Lint policy files (offline)"),
        (ALERTS, "validate", "Validate PromQL queries against the Monitoring API"),
    ]
    for wf, job, step in guarded_steps:
        b = extract_step(wf, job, step)
        check(f"'{step}' has no ${{{{ }}}} expressions", "${{" not in b, wf.name)

    # 12. policies_artifact: both workflows download the artifact to a fixed
    #     path, guarded by `if:`, using a SHA-pinned download-artifact, and the
    #     ALERTS_DIR job env switches on policies_artifact.
    for wf, job in ((BOOTSTRAP, "apply"), (ALERTS, "validate")):
        text = wf.read_text()
        check(f"{wf.name}: download step gated on policies_artifact",
              "if: inputs.policies_artifact != ''" in text, wf.name)
        check(f"{wf.name}: download-artifact is pinned to a 40-hex SHA",
              re.search(r"uses:\s*actions/download-artifact@[0-9a-f]{40}\s*#", text) is not None,
              wf.name)
        check(f"{wf.name}: downloads to .alertgen-policies",
              "path: .alertgen-policies" in text, wf.name)
        check(f"{wf.name}: ALERTS_DIR switches on policies_artifact",
              "policies_artifact != '' && '.alertgen-policies'" in text, wf.name)


    # ---- validate-alerts: an alert nobody can act on is a defect ------------
    # A linter cannot decide whether a CONDITION deserves to page -- that stays
    # a human call. It can decide whether the responder was told anything at
    # all. Burned in both directions, per the gate rules in the testing skill.
    lint_a = extract_step(ALERTS, "validate", "Lint policy files (offline)")
    print("\nvalidate-alerts · actionability")

    # MUST STAY SILENT: a fully-documented policy is untouched by the new rules.
    r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(PROMQL_COND)})
    check("a documented policy passes", r["rc"] == 0, r["out"])
    check("and the lint reports how many it examined",
          r["outputs"].get("checked") == "1", r["outputs"])

    # MUST FIRE: no documentation at all.
    r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(PROMQL_COND,
                                                                  documentation=None)})
    check("an undocumented policy fails", r["rc"] != 0, r["out"])
    check("and says the responder gets no triage steps",
          "no documentation.content" in r["out"], r["out"])

    # MUST FIRE: documentation present but too thin to carry triage steps.
    r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(
        PROMQL_COND, documentation="It broke.")})
    check("a one-line documentation fails", r["rc"] != 0, r["out"])
    check("and names the length it measured", "chars" in r["out"], r["out"])

    # MUST FIRE: documentation that only echoes the title adds nothing.
    r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(
        PROMQL_COND, name="A" * 90, documentation="a" * 90)})
    check("documentation that restates displayName fails", r["rc"] != 0, r["out"])
    check("and says so specifically", "restates displayName" in r["out"], r["out"])

    # MUST FIRE: an incident that can never clear.
    r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(PROMQL_COND,
                                                                  auto_close=None)})
    check("a policy that never auto-closes fails", r["rc"] != 0, r["out"])
    check("and explains that it would mask the next occurrence",
          "mask the next" in r["out"], r["out"])

    # The bar must not be so low it passes anything non-empty: a string one
    # char under the floor fails, one char over it passes. Without this pair
    # the threshold could be zero and every case above would still be green.
    r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(
        PROMQL_COND, documentation="x" * 79)})
    check("79 chars of documentation is below the floor", r["rc"] != 0, r["out"])
    r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(
        PROMQL_COND, documentation="x" * 81)})
    check("81 chars clears the floor", r["rc"] == 0, r["out"])

    # The real consumer policies must all pass, or the gate lands red on the
    # fleet -- clear the backlog before the gate, never after.
    for repo_doc in (104, 141, 806):
        r = run_alerts_lint_step(lint_a, {"policy-a.yaml": policy_yaml(
            PROMQL_COND, documentation="y" * repo_doc)})
        check(f"a real consumer's {repo_doc}-char documentation passes",
              r["rc"] == 0, r["out"])

    # ---- verify-metrics-arrival: three outcomes, never two ----------------
    # The probe exists because a broken observability path deletes the signal
    # that would announce it. Its value is entirely in the distinction between
    # "there are no metrics" and "I could not tell" — a probe that cannot tell
    # must not look like a probe that is happy. Each pair below exists so the
    # assertion cannot hold for the wrong reason.
    print("\nverify-metrics-arrival · metrics actually arrived")
    desc = extract_step(METRICS, "verify", DESCRIPTORS_STEP)
    PROM = "prometheus.googleapis.com/"
    CUSTOM = "custom.googleapis.com/"

    # 1. The control is refused: cannot-verify. Saying "no metrics" here would
    #    report a permissions gap as an application bug.
    r = run_descriptors_step(desc, control_status="403")
    check("a 403 on the control fails the job", r["rc"] != 0, r["out"])
    check("a 403 on the control says CANNOT VERIFY", "CANNOT VERIFY" in r["out"], r["out"])
    check("a 403 on the control does NOT claim metrics are missing",
          "NO METRICS HAVE EVER ARRIVED" not in r["out"], r["out"])
    check("a 403 on the control never queries a prefix", r["filters"] == [], r["filters"])

    # 2. HTTP 200 with an empty UNFILTERED list — the wrong-project case. Every
    #    live project has Google built-ins, so this is "not looking where we
    #    think we are", not "a quiet project".
    r = run_descriptors_step(desc, control=0)
    check("an empty control list fails the job", r["rc"] != 0, r["out"])
    check("an empty control list says CANNOT VERIFY", "CANNOT VERIFY" in r["out"], r["out"])
    check("an empty control list does NOT claim metrics are missing",
          "NO METRICS HAVE EVER ARRIVED" not in r["out"], r["out"])

    # 3 & 4 are the pair that proves the union decides. Without 4, "all prefixes
    #    empty fails" would also hold for an implementation that only ever reads
    #    the first prefix — which is the 2026-09-18 trap exactly.
    r = run_descriptors_step(desc, control=1, prefix_counts={})
    check("control OK + every prefix empty fails the job", r["rc"] != 0, r["out"])
    check("and reports it as metrics never having arrived",
          "NO METRICS HAVE EVER ARRIVED" in r["out"], r["out"])
    check("and not as an inability to check", "CANNOT VERIFY" not in r["out"], r["out"])
    check("and it checked every prefix before concluding", len(r["filters"]) == 4, r["filters"])

    # The non-empty prefix is deliberately NOT the first one: on <consumer-C-project-id>,
    # custom. and workload. are both legitimately 0 while prometheus. holds 7.
    r = run_descriptors_step(desc, control=1, prefix_counts={CUSTOM: 3})
    check("one non-empty prefix among four passes", r["rc"] == 0, r["out"])
    check("and reports which prefix matched",
          r["outputs"].get("matched_prefixes") == CUSTOM, r["outputs"])
    check("and counts one match", r["outputs"].get("prefixes_matched") == "1", r["outputs"])

    r = run_descriptors_step(desc, control=1, prefix_counts={PROM: 7, CUSTOM: 1})
    check("two non-empty prefixes count two",
          r["outputs"].get("prefixes_matched") == "2", r["outputs"])

    # A filtered call that fails AFTER a good control is still cannot-verify:
    # the control proved we can see, so a failure here is an unanswered
    # question, not a zero.
    r = run_descriptors_step(desc, control=1, prefix_statuses={PROM: "400"})
    check("a failed prefix query after a good control is cannot-verify",
          r["rc"] != 0 and "CANNOT VERIFY" in r["out"], r["out"])

    # An empty token is cannot-verify too, and must not reach the API at all.
    r = run_descriptors_step(desc, token="")
    check("an empty access token is cannot-verify",
          r["rc"] != 0 and "CANNOT VERIFY" in r["out"], r["out"])

    print("verify-metrics-arrival · the exporter is not failing right now")
    logs = extract_step(METRICS, "verify", LOGS_STEP)

    # 5 & 6 are the pair that proves it reads the SERVING revision. Case 6
    #    plants the error on a superseded revision: an implementation that
    #    grepped the service without pinning the revision would go red on code
    #    that is no longer running.
    r = run_logs_step(logs, serving="rev-002", error_revisions=("rev-002",))
    check("an exporter error on the serving revision fails the job",
          r["rc"] != 0, r["out"])
    check("and counts the hits", r["outputs"].get("log_errors") == "1", r["outputs"])

    r = run_logs_step(logs, serving="rev-002", error_revisions=("rev-001",))
    check("the same error on a SUPERSEDED revision passes", r["rc"] == 0, r["out"])
    check("because the filter pins the serving revision",
          '"rev-002"' in r["filter"] and "rev-001" not in r["filter"], r["filter"])
    check("and reports zero errors", r["outputs"].get("log_errors") == "0", r["outputs"])

    # The serving revision is the one carrying traffic, not the first listed.
    r = run_logs_step(logs, traffic=[{"revisionName": "rev-001", "percent": 0},
                                     {"revisionName": "rev-002", "percent": 100}],
                      error_revisions=("rev-001",))
    check("a 0%-traffic revision is not treated as serving", r["rc"] == 0, r["out"])
    check("and the 100%-traffic revision is the one read",
          '"rev-002"' in r["filter"], r["filter"])

    # A read that could not run is not a clean read.
    r = run_logs_step(logs, serving="rev-002", read_rc=1)
    check("a failed logging read is cannot-verify",
          r["rc"] != 0 and "CANNOT VERIFY" in r["out"], r["out"])
    r = run_logs_step(logs, describe_rc=1)
    check("a failed service describe is cannot-verify",
          r["rc"] != 0 and "CANNOT VERIFY" in r["out"], r["out"])
    r = run_logs_step(logs, traffic=[])
    check("no revision carrying traffic is cannot-verify",
          r["rc"] != 0 and "CANNOT VERIFY" in r["out"], r["out"])

    sync_value_safety_cases()
    r2_bootstrap_cases()
    r2_publish_cases()
    cf_token_verify_cases()
    manage_env_guard_cases()
    environment_input_cases()
    cloudflare_github_environment_cases()

    held_marker_self_checks()
    gar_probe_cases()

    held_note = held_marker.summary_suffix(HELD)
    for line in held_marker.held_lines(HELD):
        print(line)
    if FAILURES:
        print(f"\n{len(FAILURES)} check(s) failed{held_note}")
        return 1
    print(f"\nall checks passed{held_note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
