#!/usr/bin/env python3
"""Tests for the v8.2.0 inputs of deploy-cloud-run.yml and run-db-job.yml
(docs/deploy-cloud-run.md "Test cases for v8.2.0"; docs/run-db-job.md "Test cases for v8.2.0"):
`github_environment`, `image_digest`, `release_tag`, `reuse_existing_image`.

Each `run:` body is taken from the workflow YAML and run under `bash -eo pipefail` against a stub
`gcloud` that keeps a fake registry (one file per tag) and logs every call. The step's `env:` mapping is
evaluated from the workflow's own expressions, so a wrong wiring fails here too. Expressions in `if:`,
`concurrency:`, `environment:` and the job outputs are evaluated by a small evaluator for the subset these
files use (inputs.*, steps.*.outputs.*, github.*, format, toJSON, fromJSON, &&, ||, !, ==, !=).

"As today" is compared with BASELINE: a snapshot taken from the unchanged v8.1.0 files (job keys, every
step's name, id, if, uses, with, env and a hash of its run body, the concurrency key, outputs) and
OLD_RESOLVE: what the unchanged "Resolve tag + image ref" body printed and wrote for a set of runs.

Usage:  python3 tests/run_deploy_split_tests.py
"""
import atexit
import base64
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
DEPLOY_YML, DBJOB_YML = WF / "deploy-cloud-run.yml", WF / "run-db-job.yml"
DEPLOY_DOC = ROOT / "docs" / "deploy-cloud-run.md"

FAILURES = []
RAN = 0


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {str(detail)[:500]}")


# The page's expression, character for character (docs/deploy-cloud-run.md, "GitHub's own deployment...").
ENV_EXPR = ("${{ inputs.github_environment != '' && fromJSON(format('{{\"name\":{0},\"deployment\":false}}', "
            "toJSON(inputs.github_environment))) || null }}")
# The page's "For the builder" line.
DIGEST_EXPR = ("${{ steps.reuse.outputs.digest || steps.verify.outputs.digest || "
               "(!inputs.dry_run && steps.build.outputs.digest) || '' }}")
NEW_INPUTS = {"github_environment", "reuse_existing_image", "release_tag", "docker_hub_fallback", "require_existing_image",
              "require_environment_subject"}
# v8.3.0: the two steps docker_hub_fallback adds (docs/deploy-cloud-run.md "When Docker Hub is failing"); both are skipped
# unless the first Buildx setup failed. tests/run_docker_hub_fallback_tests.py pins their content.
MIRROR, MIRROR_WARN = ("Set up Buildx from mirror.gcr.io (first setup failed)",
                       "Warn that the Docker Hub mirror was used")
RESOLVE, REUSE, ADDTAG = "Resolve tag + image ref", "Read existing tags", "Add release tag"
# v8.8.0: runs in every run (no `if:`), so it is not one of the steps that are skipped when unused.
SUBJECT = "Print the sign-in subject"
LOGIN = "Authenticate to GCP via WIF"
BUILD_STEPS = ["Configure docker for Artifact Registry", "Build & push image"]
D1 = "sha256:" + "a" * 64
D2 = "sha256:" + "b" * 64
D3 = "sha256:" + "c" * 64
NEWD = "sha256:" + "e" * 64      # what a fresh build pushes

# ---------------------------------------------------------------- expression evaluator


class Ctx:
    def __init__(self, d):
        self._d = d

    def __getattr__(self, k):
        return self._d.get(k, "")


class Steps:
    def __init__(self, d):
        self._d = d

    def get(self, sid, key):
        return self._d.get(sid, {}).get(key, "")


def _fmt(f, *a):
    f = f.replace("{{", "\x00").replace("}}", "\x01")
    for i, v in enumerate(a):
        f = f.replace("{%d}" % i, v if isinstance(v, str) else str(v))
    return f.replace("\x00", "{").replace("\x01", "}")


def ev(expr, inputs, steps=None, gh=None):
    """Evaluate `${{ ... }}` text (one expression, or text with several) to a value (a string if mixed)."""
    steps = Steps(steps or {})
    g = {"ref_name": "main", "sha": "f" * 40, "run_id": "42", "token": "t", "repository": "o/r",
         "workspace": "/w", "event_name": "push",
         "event": Ctx({"repository": Ctx({"default_branch": "main"})})}
    g.update(gh or {})

    def one(e):
        parts = re.split(r"('(?:[^']|'')*')", e)
        out = []
        for i, p in enumerate(parts):
            if i % 2:
                out.append(repr(p[1:-1].replace("''", "'")))
                continue
            p = re.sub(r"steps\.([\w-]+)\.(?:outputs\.)?([\w-]+)", r"S.get('\1','\2')", p)
            p = re.sub(r"\binputs\.", "I.", p)
            p = re.sub(r"\bgithub\.", "G.", p)
            p = p.replace("&&", " and ").replace("||", " or ")
            p = re.sub(r"!(?!=)", " not ", p)
            p = re.sub(r"\bnull\b", "None", p)
            p = re.sub(r"\btrue\b", "True", p)
            p = re.sub(r"\bfalse\b", "False", p)
            out.append(p)
        env = {"I": Ctx(inputs), "G": Ctx(g), "S": steps, "format": _fmt, "toJSON": json.dumps,
               "fromJSON": json.loads, "always": lambda: True, "success": lambda: True,
               "failure": lambda: False}
        return eval("".join(out), {"__builtins__": {}}, env)

    m = re.fullmatch(r"\s*\$\{\{(.*)\}\}\s*", expr, re.S) if isinstance(expr, str) else None
    if m:
        return one(m.group(1))
    if not isinstance(expr, str):
        return expr
    return re.sub(r"\$\{\{(.*?)\}\}", lambda mm: _str(one(mm.group(1))), expr, flags=re.S)


def _str(v):
    if v is True:
        return "true"
    if v is False:
        return "false"
    return "" if v is None else str(v)


def truthy(v):
    return bool(v) and v != "0" and v != "false"


# ---------------------------------------------------------------- workflow access


def load(path):
    d = yaml.safe_load(path.read_text())
    return d


DEPLOY = load(DEPLOY_YML)
DBJOB = load(DBJOB_YML)


def wf_inputs(d):
    return (d.get("on") or d.get(True))["workflow_call"]["inputs"]


def defaults(d):
    out = {}
    for k, v in wf_inputs(d).items():
        out[k] = v.get("default", "")
    return out


DEPLOY_DEF = defaults(DEPLOY)
DBJOB_DEF = defaults(DBJOB)


GATED = {"Configure docker for Artifact Registry", "Build & push image"}
BUILD_STEPS = sorted(GATED)


def step_of(d, job, name):
    """The named step; a missing one comes back as a stub that fails on its own, so a case is red on its
    assertion and not on an exception."""
    for s in d["jobs"][job]["steps"]:
        if s.get("name") == name:
            return s
    return {"name": name, "_missing": True, "run": "echo 'step missing' >&2; exit 99", "env": {},
            "if": "${{ false }}"}
    return None


def ordered(*wanted):
    """True when every named deploy step exists and they come in this order."""
    ns = names(DEPLOY, "deploy")
    return all(w in ns for w in wanted) and [ns.index(w) for w in wanted] == sorted(ns.index(w) for w in wanted)


def names(d, job):
    return [s.get("name") for s in d["jobs"][job]["steps"]]


def inputs_for(base, **over):
    i = dict(base)
    i.update(over)
    return i


# ---------------------------------------------------------------- sandbox with a stub gcloud

GCLOUD = r'''#!/usr/bin/env bash
echo "gcloud $*" >> "$CALLS"
S="$REG"
case "$1 $2 $3 $4" in
  "artifacts docker images describe")
    ref="$5"
    if [[ "$ref" == *@sha256:* ]]; then echo "${ref##*@}"; exit 0; fi
    tag="${ref##*:}"
    if [ -f "$S/err_$tag" ]; then cat "$S/err_$tag" >&2; exit 1; fi
    if [ -f "$S/tag_$tag" ]; then cat "$S/tag_$tag"; exit 0; fi
    echo "ERROR: (gcloud.artifacts.docker.images.describe) NOT_FOUND: Image not found" >&2; exit 1 ;;
  "artifacts docker tags add")
    src="$5"; dst="$6"; tag="${dst##*:}"
    [ -f "$S/addfail" ] && { echo "boom" >&2; exit 1; }
    [ -f "$S/addnoop" ] && exit 0
    [ -f "$S/addwrong" ] && { echo "sha256:$(printf 'c%.0s' $(seq 64))" > "$S/tag_$tag"; exit 0; }
    echo "${src##*@}" > "$S/tag_$tag"; exit 0 ;;
  "artifacts repositories describe "*)
    [ -f "$S/norepo" ] && { echo "ERROR: (gcloud.artifacts.repositories.describe) NOT_FOUND: Requested entity was not found." >&2; exit 1; }
    [ -f "$S/repo403" ] && { echo "ERROR: PERMISSION_DENIED: caller lacks permission" >&2; exit 1; }
    [ -f "$S/repoempty" ] && exit 0
    echo "projects/p-reg/locations/asia-southeast1/repositories/backend"; exit 0 ;;
  "run jobs describe "*) [ -f "$S/jobexists" ] && exit 0; exit 1 ;;
esac
exit 0
'''


class Sandbox:
    def __init__(self, tags=None, errs=None, flags=()):
        self.tmp = Path(tempfile.mkdtemp(prefix="w2k-"))
        atexit.register(shutil.rmtree, self.tmp, True)
        self.reg = self.tmp / "reg"
        self.reg.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.calls = self.tmp / "calls"
        self.calls.write_text("")
        self.rt = self.tmp / "runner"
        self.rt.mkdir()
        g = self.bin / "gcloud"
        g.write_text(GCLOUD)
        g.chmod(0o755)
        for name in ("gh", "docker"):
            p = self.bin / name
            p.write_text(f'#!/usr/bin/env bash\necho "{name} $*" >> "$CALLS"\nexit 0\n')
            p.chmod(0o755)
        for t, d in (tags or {}).items():
            (self.reg / f"tag_{t}").write_text(d + "\n")
        for t, m in (errs or {}).items():
            (self.reg / f"err_{t}").write_text(m + "\n")
        for f in flags:
            (self.reg / f).write_text("")
        self.n = 0

    def run(self, step, inputs, steps=None, gh=None, extra=None):
        """Run a step's `run:` body with its `env:` evaluated from the workflow's own expressions."""
        self.n += 1
        env = {k: _str(ev(v, inputs, steps, gh)) for k, v in (step.get("env") or {}).items()}
        out = self.tmp / f"out{self.n}"
        e = dict(os.environ)
        e["PATH"] = f"{self.bin}:{e['PATH']}"
        e.update(CALLS=str(self.calls), REG=str(self.reg), RUNNER_TEMP=str(self.rt),
                 GITHUB_OUTPUT=str(out), GITHUB_STEP_SUMMARY=str(self.tmp / "summary"),
                 GITHUB_WORKSPACE=str(self.tmp))
        e.update(env)
        e.update(extra or {})
        before = self.calls.read_text()
        p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
                           capture_output=True, text=True, env=e, cwd=self.tmp)
        raw = out.read_text() if out.exists() else ""
        outs = dict(re.findall(r"^(\w+)=(.*)$", raw, re.M))
        return {"rc": p.returncode, "out": p.stdout + p.stderr, "raw": raw, "outputs": outs,
                "calls": self.calls.read_text()[len(before):]}

    def tag(self, t):
        f = self.reg / f"tag_{t}"
        return f.read_text().strip() if f.exists() else ""


# ---------------------------------------------------------------- baseline: the unchanged v8.1.0 files
# saved from the unchanged files at v8.1.0 (a506a38); the auth action pin moved to v3.1.0 on 2026-12-26
BASELINE = json.loads(r'''{"deploy-cloud-run.yml":{"concurrency":{"cancel-in-progress":false,"group":"deploy-cloud-run-${{ inputs.gcp_project }}-${{ inputs.build_only && format('build-{0}', github.sha) || inputs.service }}"},"env":{"WORKFLOW_SOURCE_SHA":"a506a389f693a3aa09c4d4e90cc2a33818aae287","WORKFLOW_VERSION":"v8.1.0"},"inputs":["also_tag_latest","build_args","build_cache","build_only","checkout_ref","context","deploy_flags","deploy_mode","docker_target","dockerfile","dry_run","enforce_forward_only","env_file","env_mount_path","env_secret","environment","extra_deploy_flags","gar_repo","gcp_project","gcp_region","generated_env","image","image_name","image_tag","manifest_retention_days","pin_env","platforms","provenance","record_github_deployment","require_semver","sbom","secret_keys_file","service","service_account","timeout_minutes","wif_provider"],"job":{"defaults":{"run":{"shell":"bash"}},"name":"build \u00b7 push \u00b7 ${{ inputs.build_only && 'build-only' || inputs.deploy_mode }}","outputs":{"image":"${{ steps.ref.outputs.image }}","service_url":"${{ steps.url.outputs.url }}"},"permissions":{"contents":"read","deployments":"write","id-token":"write"},"runs-on":"ubuntu-latest","timeout-minutes":"${{ inputs.timeout_minutes }}"},"outputs":{"image":{"description":"Fully-qualified image reference that was built (the input digest reference when image is set).","value":"${{ jobs.deploy.outputs.image }}"},"service_url":{"description":"Cloud Run service URL after the deploy.","value":"${{ jobs.deploy.outputs.service_url }}"}},"permissions":{"contents":"read"},"steps":[{"env":{"ALSO_LATEST":"${{ inputs.also_tag_latest }}","BUILD_ARGS":"${{ inputs.build_args }}","BUILD_ONLY":"${{ inputs.build_only }}","DOCKER_TARGET":"${{ inputs.docker_target }}","FALLBACK_TAG":"${{ github.ref_name }}","GAR_REPO":"${{ inputs.gar_repo }}","IMAGE":"${{ inputs.image }}","IMAGE_NAME":"${{ inputs.image_name }}","IN_TAG":"${{ inputs.image_tag }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","REQUIRE_SEMVER":"${{ inputs.require_semver }}","SERVICE":"${{ inputs.service }}"},"id":"ref","if":null,"name":"Resolve tag + image ref","run":"19f347b5301a02b6","shell":null,"uses":null,"with":null},{"env":null,"id":null,"if":null,"name":null,"run":null,"shell":null,"uses":"actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1","with":{"persist-credentials":false,"ref":"${{ inputs.checkout_ref || steps.ref.outputs.tag }}"}},{"env":null,"id":"commit","if":null,"name":"Resolve built commit","run":"a7cdb6242f30d8d5","shell":null,"uses":null,"with":null},{"env":null,"id":null,"if":null,"name":"Authenticate to GCP via WIF","run":null,"shell":null,"uses":"google-github-actions/auth@9f7340860df7cdfaba9f643d21e26ff0024a5e77","with":{"service_account":"${{ inputs.service_account }}","workload_identity_provider":"${{ inputs.wif_provider }}"}},{"env":{"CREDS_FILE":"${{ env.GOOGLE_GHA_CREDS_PATH }}"},"id":null,"if":null,"name":"Move the Google credentials file out of the workspace","run":"08a23cae5f266fb3","shell":"bash","uses":null,"with":null},{"env":null,"id":null,"if":null,"name":null,"run":null,"shell":null,"uses":"google-github-actions/setup-gcloud@aa5489c8933f4cc7a4f7d45035b3b1440c9c10db","with":null},{"env":{"ENVIRONMENT":"${{ inputs.environment }}","GH_TOKEN":"${{ github.token }}","HEAD":"${{ steps.commit.outputs.sha }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","REPO":"${{ github.repository }}","SERVICE":"${{ inputs.service }}"},"id":null,"if":"${{ inputs.enforce_forward_only && !inputs.build_only }}","name":"Forward-only guard","run":"377528266886c04d","shell":null,"uses":null,"with":null},{"env":{"IMAGE":"${{ inputs.image }}"},"id":"verify","if":"${{ inputs.image != '' }}","name":"Verify prebuilt image","run":"e45b712d61e7de7e","shell":null,"uses":null,"with":null},{"env":null,"id":null,"if":"${{ inputs.image == '' }}","name":"Configure docker for Artifact Registry","run":"346395178df84aa1","shell":null,"uses":null,"with":null},{"env":null,"id":null,"if":"${{ inputs.image == '' }}","name":null,"run":null,"shell":null,"uses":"docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069","with":null},{"env":null,"id":"build","if":"${{ inputs.image == '' }}","name":"Build & push image","run":null,"shell":null,"uses":"docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc","with":{"build-args":"${{ inputs.build_args }}","cache-from":"${{ inputs.build_cache && 'type=gha' || '' }}","cache-to":"${{ inputs.build_cache && 'type=gha,mode=max' || '' }}","context":"${{ inputs.context }}","file":"${{ inputs.context }}/${{ inputs.dockerfile }}","platforms":"${{ inputs.platforms }}","provenance":"${{ inputs.provenance }}","push":"${{ !inputs.dry_run }}","sbom":"${{ inputs.sbom }}","tags":"${{ steps.ref.outputs.tags }}","target":"${{ inputs.docker_target }}"}},{"env":null,"id":null,"if":"${{ !inputs.build_only && (inputs.env_file != '' || inputs.generated_env != '') }}","name":"Checkout the env secret rule at this workflow's version","run":null,"shell":null,"uses":"actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1","with":{"path":".rw-env-secret-rule","persist-credentials":false,"ref":"${{ env.WORKFLOW_SOURCE_SHA }}","repository":"Just-Git-Dev/reusable-workflows","sparse-checkout":"scripts"}},{"env":{"ENV_FILE":"${{ inputs.env_file }}","ENV_SECRET_RULE_DIR":"${{ github.workspace }}/.rw-env-secret-rule/scripts","GENERATED_ENV":"${{ inputs.generated_env }}"},"id":"render","if":"${{ !inputs.build_only && (inputs.env_file != '' || inputs.generated_env != '') }}","name":"Render env file","run":"9310142c814ca6a3","shell":null,"uses":null,"with":null},{"env":{"DEPLOY_FLAGS":"${{ inputs.deploy_flags }}","ENV_MOUNT_PATH":"${{ inputs.env_mount_path }}","ENV_SECRET":"${{ inputs.env_secret }}","EXTRA":"${{ inputs.extra_deploy_flags }}","PIN_ENV":"${{ inputs.pin_env }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","SERVICE":"${{ inputs.service }}"},"id":"pin","if":"${{ !inputs.build_only }}","name":"Pin env bundle","run":"64deecd39b25d622","shell":null,"uses":null,"with":null},{"env":{"SECRET_KEYS_FILE":"${{ inputs.secret_keys_file }}"},"id":"bundle","if":"${{ !inputs.build_only && !inputs.dry_run && steps.pin.outputs.env_version != '' }}","name":"Read bundle key names","run":"83109d84082348ff","shell":null,"uses":null,"with":null},{"env":{"COMMIT":"${{ steps.commit.outputs.sha }}","DEPLOY_FLAGS":"${{ inputs.deploy_flags }}","DRY_RUN":"${{ inputs.dry_run }}","ENV_RENDERED":"${{ steps.render.outputs.path }}","ENV_SHA":"${{ steps.render.outputs.env_sha }}","ENV_VERSION":"${{ steps.pin.outputs.env_version }}","EXTRA":"${{ inputs.extra_deploy_flags }}","IMAGE":"${{ steps.ref.outputs.image }}","MODE":"${{ inputs.deploy_mode }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","RUN_ID":"${{ github.run_id }}","SERVICE":"${{ inputs.service }}","UPDATE_SECRETS":"${{ steps.pin.outputs.update_secrets }}"},"id":null,"if":"${{ !inputs.build_only }}","name":"Deploy to Cloud Run","run":"b0942e67a794885d","shell":null,"uses":null,"with":null},{"env":{"COMMIT":"${{ steps.commit.outputs.sha }}","ENVIRONMENT":"${{ inputs.environment }}","GH_TOKEN":"${{ github.token }}","IMAGE":"${{ steps.ref.outputs.image }}","REPO":"${{ github.repository }}"},"id":null,"if":"${{ inputs.environment != '' && inputs.record_github_deployment && !inputs.dry_run && !inputs.build_only }}","name":"Record GitHub Deployment (live-commit marker)","run":"06c6716e2441f157","shell":null,"uses":null,"with":null},{"env":{"BUNDLE_KEYS":"${{ steps.bundle.outputs.keys }}","COMMIT":"${{ steps.commit.outputs.sha }}","ENV_VERSION":"${{ steps.pin.outputs.env_version }}","GENERATED_ENV":"${{ inputs.generated_env }}","IMAGE_DIGEST":"${{ steps.build.outputs.digest || steps.verify.outputs.digest }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","RENDERED_PATH":"${{ steps.render.outputs.path }}","SERVICE":"${{ inputs.service }}"},"id":"manifest","if":"${{ !inputs.build_only && !inputs.dry_run && (inputs.env_file != '' || inputs.generated_env != '' || inputs.env_secret != '') }}","name":"Write config manifest","run":"6fda6e6a95e37fd5","shell":null,"uses":null,"with":null},{"env":null,"id":null,"if":"${{ steps.manifest.conclusion == 'success' }}","name":"Upload config manifest","run":null,"shell":null,"uses":"actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9","with":{"name":"config-manifest","path":"${{ runner.temp }}/config-manifest.json","retention-days":"${{ inputs.manifest_retention_days }}"}},{"env":{"PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","SERVICE":"${{ inputs.service }}"},"id":"url","if":"${{ always() && !inputs.dry_run && !inputs.build_only }}","name":"Get service URL","run":"7c65a3d2fdb3cf31","shell":null,"uses":null,"with":null},{"env":{"DRY_RUN":"${{ inputs.dry_run }}","IMAGE":"${{ steps.ref.outputs.image }}","MODE":"${{ inputs.build_only && 'build-only (no Cloud Run mutation)' || inputs.deploy_mode }}","TITLE":"${{ inputs.build_only && format('build-only \u2014 {0}', inputs.image_name) || format('deploy \u2014 {0}', inputs.service) }}","URL":"${{ steps.url.outputs.url }}"},"id":null,"if":"${{ always() }}","name":"Summary","run":"c0c6229ce7540770","shell":null,"uses":null,"with":null},{"env":{"DEPLOY_FLAGS":"${{ inputs.deploy_flags }}","EXTRA":"${{ inputs.extra_deploy_flags }}","MODE":"${{ inputs.deploy_mode }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","SERVICE":"${{ inputs.service }}"},"id":null,"if":"${{ !inputs.build_only && !inputs.dry_run }}","name":"Check public access","run":"75634bc2bdeedd4f","shell":null,"uses":null,"with":null}]},"run-db-job.yml":{"concurrency":{"cancel-in-progress":false,"group":"run-db-job-${{ inputs.gcp_project }}-${{ inputs.gcp_region }}-${{ inputs.job }}"},"env":{"WORKFLOW_VERSION":"v8.1.0"},"inputs":["args","cpu","dry_run","env_vars","execute","gcp_project","gcp_region","image","job","job_flags","max_retries","memory","runtime_service_account","service_account","set_secrets","task_timeout","timeout_minutes","wif_provider"],"job":{"defaults":{"run":{"shell":"bash"}},"name":"${{ inputs.execute && 'converge \u00b7 execute' || 'converge only' }} \u00b7 ${{ inputs.job }}","outputs":{"execution":"${{ steps.exec.outputs.execution }}"},"permissions":{"contents":"read","id-token":"write"},"runs-on":"ubuntu-latest","timeout-minutes":"${{ inputs.timeout_minutes }}"},"outputs":{"execution":{"description":"Name of the execution that ran (empty when execute is false or dry_run).","value":"${{ jobs.run.outputs.execution }}"}},"permissions":{"contents":"read"},"steps":[{"env":null,"id":null,"if":null,"name":"Authenticate to GCP via WIF","run":null,"shell":null,"uses":"google-github-actions/auth@9f7340860df7cdfaba9f643d21e26ff0024a5e77","with":{"service_account":"${{ inputs.service_account }}","workload_identity_provider":"${{ inputs.wif_provider }}"}},{"env":null,"id":null,"if":null,"name":null,"run":null,"shell":null,"uses":"google-github-actions/setup-gcloud@aa5489c8933f4cc7a4f7d45035b3b1440c9c10db","with":null},{"env":{"ARGS":"${{ inputs.args }}","CPU":"${{ inputs.cpu }}","DRY_RUN":"${{ inputs.dry_run }}","ENV_VARS":"${{ inputs.env_vars }}","IMAGE":"${{ inputs.image }}","JOB":"${{ inputs.job }}","JOB_FLAGS":"${{ inputs.job_flags }}","MAX_RETRIES":"${{ inputs.max_retries }}","MEMORY":"${{ inputs.memory }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}","RUNTIME_SA":"${{ inputs.runtime_service_account }}","SET_SECRETS":"${{ inputs.set_secrets }}","TASK_TIMEOUT":"${{ inputs.task_timeout }}"},"id":null,"if":null,"name":"Converge Job definition (create or update)","run":"b8f12f64953602e6","shell":null,"uses":null,"with":null},{"env":{"JOB":"${{ inputs.job }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}"},"id":"exec","if":"${{ inputs.execute && !inputs.dry_run }}","name":"Execute Job and wait","run":"e10735f2411a430b","shell":null,"uses":null,"with":null},{"env":{"JOB":"${{ inputs.job }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}"},"id":null,"if":"${{ failure() && inputs.execute && !inputs.dry_run }}","name":"Surface execution failure","run":"bc922c0a5fbee96c","shell":null,"uses":null,"with":null},{"env":{"DRY_RUN":"${{ inputs.dry_run }}","EXECUTED":"${{ inputs.execute }}","EXECUTION":"${{ steps.exec.outputs.execution }}","IMAGE":"${{ inputs.image }}","JOB":"${{ inputs.job }}","PROJECT":"${{ inputs.gcp_project }}","REGION":"${{ inputs.gcp_region }}"},"id":null,"if":"${{ success() }}","name":"Summary","run":"8860ab63fbc57689","shell":null,"uses":null,"with":null}]}}''')
OLD_RESOLVE = json.loads(r'''{"bad_semver":{"calls":"","out":"::error::tag '1.2' is not a vX.Y.Z semver tag (set require_semver:false to allow)\n","raw":"","rc":1},"build_only":{"calls":"","out":"","raw":"tag=v1.2.3\nimage=asia-southeast1-docker.pkg.dev/p-reg/backend/api:v1.2.3\ntags<<__TAGS__\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:v1.2.3\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:latest\n__TAGS__\n","rc":0},"deploy":{"calls":"","out":"","raw":"tag=v1.2.3\nimage=asia-southeast1-docker.pkg.dev/p-reg/backend/api:v1.2.3\ntags<<__TAGS__\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:v1.2.3\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:latest\n__TAGS__\n","rc":0},"deploy_no_service":{"calls":"","out":"::error::'service' is required unless build_only is true\n","raw":"","rc":1},"empty_tag_ref_name":{"calls":"","out":"","raw":"tag=main\nimage=asia-southeast1-docker.pkg.dev/p-reg/backend/api:main\ntags<<__TAGS__\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:main\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:latest\n__TAGS__\n","rc":0},"image":{"calls":"","out":"","raw":"tag=v1.2.3\nimage=us-docker.pkg.dev/p-reg/backend/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\ntags<<__TAGS__\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:v1.2.3\n__TAGS__\n","rc":0},"image_notice":{"calls":"","out":"::notice::image is set, so these build-only inputs are ignored: also_tag_latest docker_target\n","raw":"tag=v1.2.3\nimage=us-docker.pkg.dev/p-reg/backend/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\ntags<<__TAGS__\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:v1.2.3\nasia-southeast1-docker.pkg.dev/p-reg/backend/api:latest\n__TAGS__\n","rc":0},"reserved_prefix":{"calls":"","out":"::error::image_tag 'proven-v1.2.3' starts with a reserved prefix (k<digits>-, proven- or noworkload-). Choose another tag.\n","raw":"","rc":1}}''')

BASE_IN = dict(DEPLOY_DEF, gcp_project="p-reg", gar_repo="backend", image_name="api",
               wif_provider="w", service_account="sa@x", service="svc", image_tag="v1.2.3")
OFF_RUNS = {
    "deploy": dict(),
    "build_only": dict(build_only=True, service=""),
    "image": dict(image="us-docker.pkg.dev/p-reg/backend/api@" + D1, also_tag_latest=False),
    "image_notice": dict(image="us-docker.pkg.dev/p-reg/backend/api@" + D1, docker_target="t"),
    "deploy_no_service": dict(service=""),
    "bad_semver": dict(image_tag="1.2"),
    "reserved_prefix": dict(image_tag="proven-v1.2.3", require_semver=False),
    "empty_tag_ref_name": dict(image_tag="", require_semver=False, build_only=True),
}


def resolve_off(label, over):
    sb = Sandbox()
    r = sb.run(step_of(DEPLOY, "deploy", RESOLVE), inputs_for(BASE_IN, **over))
    return {"rc": r["rc"], "out": r["out"], "raw": r["raw"], "calls": r["calls"]}


# ---------------------------------------------------------------- cases


def case_off():
    """Case 1 (and case 2 of run-db-job): None of the new inputs: today."""
    for wf, d, job, key in (("deploy-cloud-run.yml", DEPLOY, "deploy", "deploy"),
                            ("run-db-job.yml", DBJOB, "run", "run")):
        b = BASELINE[wf]
        cur_inputs = set(wf_inputs(d))
        want_new = NEW_INPUTS if wf == "deploy-cloud-run.yml" else {"github_environment"}
        check(f"C1 {wf}: every v8.1.0 input is still there, and the new ones are exactly {sorted(want_new)}",
              set(b["inputs"]) <= cur_inputs and cur_inputs - set(b["inputs"]) == want_new,
              sorted(cur_inputs ^ set(b["inputs"])))
        for n in sorted(want_new):
            i = wf_inputs(d).get(n, {})
            want_def = {"reuse_existing_image": False, "docker_hub_fallback": True, "require_existing_image": False,
                        "require_environment_subject": False}.get(n, "")   # the others default to ''
            check(f"C1 {wf}: input {n} is optional with the default {str(want_def).lower() if want_def in (True, False) and want_def != '' else repr(want_def)}",
                  not i.get("required") and i.get("default") == want_def and type(i.get("default")) is type(want_def), i)
        outs = (d.get("on") or d.get(True))["workflow_call"].get("outputs") or {}
        old_outs = b["outputs"] or {}
        check(f"C1 {wf}: every v8.1.0 output is unchanged",
              all(outs.get(k) == v for k, v in old_outs.items()), outs)
        extra_out = set(outs) - set(old_outs)
        check(f"C1 {wf}: the only new output is {'image_digest' if wf.startswith('deploy') else 'none'}",
              extra_out == ({"image_digest"} if wf.startswith("deploy") else set()), extra_out)
        for k in ("permissions", "env"):
            cur, old = dict(d[k]), dict(b[k])
            for s in ("WORKFLOW_VERSION", "WORKFLOW_SOURCE_SHA"):
                # every release stamps these two; that they are there is compared, their value is the version sweep's job
                cur, old = ({a: "stamped" if a == s else v for a, v in x.items()} for x in (cur, old))
            check(f"C1 {wf}: top-level {k} unchanged", cur == old, cur)
        j = d["jobs"][job]
        bj = b["job"]
        rest = {k: v for k, v in j.items() if k not in ("steps", "environment")}
        old_rest = {k: v for k, v in bj.items()}
        if wf.startswith("deploy"):
            old_rest["outputs"] = {k: v for k, v in old_rest["outputs"].items()}
            new_out = dict(rest["outputs"])
            check(f"C1 {wf}: job outputs image and service_url unchanged",
                  all(new_out.get(k) == v for k, v in old_rest["outputs"].items()), new_out)
            rest["outputs"] = {k: v for k, v in new_out.items() if k in old_rest["outputs"]}
        check(f"C1 {wf}: job keys, permissions, name, runner, timeout, defaults unchanged",
              rest == old_rest, rest)
        # steps: same, in the same order; new ones only where named
        old_steps = b["steps"]
        new_steps = d["jobs"][job]["steps"]
        added = {REUSE, ADDTAG, MIRROR, MIRROR_WARN, SUBJECT}
        kept = [s for s in new_steps if s.get("name") not in added]
        check(f"C1 {wf}: the steps of v8.1.0 are all there, in order ({len(old_steps)} examined)",
              [s.get("name") for s in kept] == [s["name"] for s in old_steps],
              [s.get("name") for s in kept])
        for o, n in zip(old_steps, kept):
            lab = f"C1 {wf} step {o['name']!r}"
            for f in ("id", "uses", "with", "shell"):
                if f == "id" and (o["uses"] or "").startswith("docker/setup-buildx"):
                    continue   # v8.3.0 gives the first Buildx step `id: buildx`; run_docker_hub_fallback_tests.py (T2) pins it
                if f == "with" and o["name"] == "Upload config manifest":
                    # v8.3.0 names the artifact per target and sets overwrite; run_manifest_artifact_name_tests.py pins both
                    nw = {k: v for k, v in (n.get("with") or {}).items() if k not in ("name", "overwrite")}
                    ow = {k: v for k, v in (o["with"] or {}).items() if k != "name"}
                    check(f"{lab}: with unchanged but for the artifact name and overwrite", ow == nw, (ow, nw))
                    continue
                if f == "with" and o["name"] == "Build & push image":
                    # the build also writes the revision label; run_release_live_check_tests.py (T64) pins it
                    nw = {k: v for k, v in (n.get("with") or {}).items() if k != "labels"}
                    check(f"{lab}: with unchanged but for the labels", o["with"] == nw, (o["with"], nw))
                    continue
                check(f"{lab}: {f} unchanged", o[f] == n.get(f), (o[f], n.get(f)))
            if o["name"] == RESOLVE:
                oe, ne = o["env"] or {}, n.get("env") or {}
                check(f"{lab}: every old env entry is still there, unchanged",
                      all(ne.get(k) == v for k, v in oe.items()), ne)
                continue
            check(f"{lab}: env unchanged", (o["env"] or None) == (n.get("env") or None), n.get("env"))
            if (o["name"] or "").startswith("Record GitHub Deployment"):
                pass   # the status description is cut to 140 characters; run_deployment_status_tests.py pins the body
            else:
                check(f"{lab}: run body unchanged",
                      o["run"] == (hashlib.sha256(n["run"].encode()).hexdigest()[:16] if "run" in n else None))
            if n.get("if") == o["if"]:
                check(f"{lab}: if unchanged", True)
            else:
                check(f"{lab}: if changed only for a step the build decision gates",
                      o["name"] in GATED or (o["uses"] or "").startswith("docker/"), o["name"])
    # conditions, evaluated on every combination of the inputs they read, with the new ones unset
    combos = [dict(zip(("build_only", "dry_run", "image", "enforce_forward_only", "env_file", "generated_env",
                        "env_secret", "environment", "record_github_deployment"), v))
              for v in itertools.product((False, True), (False, True), ("", "img@sha256:x"), (False, True),
                                         ("", "f"), ("",), ("", "s"), ("", "e"), (True, False))]
    n_if = 0
    kept_all = [s for s in DEPLOY["jobs"]["deploy"]["steps"]
                if s.get("name") not in (REUSE, ADDTAG, MIRROR, MIRROR_WARN, SUBJECT)]
    for o, n in zip(BASELINE["deploy-cloud-run.yml"]["steps"], kept_all):
        name = o["name"] or o["uses"]
        if o["if"] is None:
            continue
        same = True
        for c in combos:
            i = inputs_for(DEPLOY_DEF, **c)
            for st in ({}, {"reuse": {}}, {"reuse": {"reuse": "", "add_release": "", "digest": ""}}):
                n_if += 1
                a = truthy(ev(o["if"], i, dict(st, manifest={}, pin={"env_version": ""})))
                b = truthy(ev(n["if"], i, dict(st, manifest={}, pin={"env_version": ""})))
                if a != b:
                    same = False
        check(f"C1 deploy step {name!r}: its condition gives today's answer in every setting", same)
    check("C1 conditions compared over every combination (count examined)", n_if > 1000, n_if)
    # the added steps are skipped
    for nm in (REUSE, ADDTAG, MIRROR, MIRROR_WARN):
        s = step_of(DEPLOY, "deploy", nm)
        ok = not s.get("_missing") and all(not truthy(ev(s["if"], inputs_for(DEPLOY_DEF, **c), {}))
                                   for c in combos)
        check(f"C1 deploy: step {nm!r} exists and is skipped when the new inputs are unset", ok, s)
    # concurrency key, for a deploy, a build_only run and a run with image
    old_group = BASELINE["deploy-cloud-run.yml"]["concurrency"]["group"]
    for label, over in (("deploy", {}), ("build_only", {"build_only": True, "service": ""}),
                        ("image", {"image": "r/p/n@sha256:x"}), ("build_only again", {"build_only": True})):
        i = inputs_for(BASE_IN, **over)
        for sha in ("1" * 40, "2" * 40):
            check(f"C1 deploy concurrency key as today ({label}, sha {sha[:2]})",
                  ev(DEPLOY["concurrency"]["group"], i, gh={"sha": sha}) == ev(old_group, i, gh={"sha": sha}),
                  ev(DEPLOY["concurrency"]["group"], i, gh={"sha": sha}))
    check("C1 deploy concurrency cancel-in-progress still false",
          DEPLOY["concurrency"]["cancel-in-progress"] is False)
    check("C1 run-db-job concurrency unchanged", DBJOB["concurrency"] == BASELINE["run-db-job.yml"]["concurrency"])
    # job Environment is null
    check("C1 deploy: the job's Environment is null with github_environment unset",
          ev(DEPLOY["jobs"]["deploy"]["environment"], DEPLOY_DEF) is None
          if "environment" in DEPLOY["jobs"]["deploy"] else False)
    check("C1 run-db-job: the job's Environment is null with github_environment unset",
          ev(DBJOB["jobs"]["run"]["environment"], DBJOB_DEF) is None
          if "environment" in DBJOB["jobs"]["run"] else False)
    # the Resolve body: what it printed and wrote for runs that set none of the new inputs
    for label, over in OFF_RUNS.items():
        r = resolve_off(label, over)
        o = OLD_RESOLVE.get(label)
        check(f"C1 Resolve step, run {label!r}: exit code, messages and outputs as today",
              o is not None and (r["rc"], r["out"], r["raw"], r["calls"]) == (o["rc"], o["out"], o["raw"], o["calls"]),
              (r, o))


def case_environment():
    """Case 2: the Environment expression, character for character, and what it gives."""
    raw_doc = DEPLOY_DOC.read_text()
    check("C2 the page holds the expression the test pins", ENV_EXPR.replace("${{ ", "").replace(" }}", "") in raw_doc)
    for wf, d, job in (("deploy-cloud-run.yml", DEPLOY, "deploy"), ("run-db-job.yml", DBJOB, "run")):
        e = d["jobs"][job].get("environment")
        check(f"C2 {wf}: the job's `environment:` is the page's expression, character for character",
              e == ENV_EXPR, e)
        if e != ENV_EXPR:
            continue
        inp = defaults(d)
        check(f"C2 {wf}: unset gives null", ev(e, inp) is None)
        got = ev(e, dict(inp, github_environment="stage"))
        check(f"C2 {wf}: set gives an object with the name and `deployment: false`",
              got == {"name": "stage", "deployment": False}, got)
        tricky = ev(e, dict(inp, github_environment='st"a\\ge'))
        check(f"C2 {wf}: a name with a quote or a backslash still gives a well-formed object",
              tricky == {"name": 'st"a\\ge', "deployment": False}, tricky)
        gi = wf_inputs(d).get("github_environment", {})
        check(f"C2 {wf}: github_environment is a string, not required, default ''",
              gi.get("type") == "string" and gi.get("required") is False and gi.get("default") == "", gi)


def case_label():
    """Case 3: environment against github_environment, before login."""
    s = step_of(DEPLOY, "deploy", RESOLVE)
    msg = ("environment and github_environment are both '{n}'. Forward-only would read GitHub's own "
           "deployments as live. Use another label for environment.")

    def go(**over):
        return Sandbox().run(s, inputs_for(BASE_IN, **over))
    r = go(enforce_forward_only=True, environment="Stage", github_environment="stage")
    check("C3 equal ignoring case, forward-only on: refused, exit 1", r["rc"] == 1, r)
    check("C3 ... with the page's text", msg.format(n="Stage") in r["out"], r["out"])
    check("C3 ... before login (the step comes before it and calls no gcloud)",
          ordered(RESOLVE, LOGIN) and r["calls"] == "")
    r = go(enforce_forward_only=True, environment="stage", github_environment="stage")
    check("C3 same case, same label: refused", r["rc"] == 1 and "are both 'stage'" in r["out"], r)
    r = go(environment="Stage", github_environment="stage")
    check("C3 without enforce_forward_only: passes", r["rc"] == 0, r)
    r = go(enforce_forward_only=True, environment="api-stage", github_environment="stage")
    check("C3 with another label: passes", r["rc"] == 0, r)
    r = go(enforce_forward_only=True, environment="stage", github_environment="stage", build_only=True, service="")
    check("C3 github_environment set, build_only true, labels equal: passes (the check is for deploys)",
          r["rc"] == 0, r)
    r = go(enforce_forward_only=True, environment="", github_environment="", build_only=True, service="")
    check("C3 both empty with build_only: passes, as today", r["rc"] == 0, r)
    r = go(enforce_forward_only=True, environment="", github_environment="")
    check("C3 both empty without build_only: this step does not refuse (the guard's own message stays)",
          r["rc"] == 0, r)
    g = step_of(DEPLOY, "deploy", "Forward-only guard")
    r = Sandbox().run(g, inputs_for(BASE_IN, enforce_forward_only=True, environment=""), {"commit": {"sha": "1" * 40}})
    check("C3 both empty without build_only: today's message from the guard",
          r["rc"] == 1 and "enforce_forward_only requires 'environment'" in r["out"]
          and "github_environment" not in r["out"], r)
    r = go(enforce_forward_only=True, environment="", github_environment="stage")
    check("C3 github_environment set, environment empty: not this refusal (the guard refuses later, as today)",
          r["rc"] == 0, r)


REFUSALS = [
    ("reuse without build_only", dict(reuse_existing_image=True, also_tag_latest=False),
     "reuse_existing_image needs build_only: true"),
    ("reuse with empty image_tag", dict(reuse_existing_image=True, build_only=True, service="", image_tag="",
                                        also_tag_latest=False, require_semver=False),
     "reuse_existing_image needs image_tag: a branch name as the tag would reuse an old image for new code"),
    ("reuse with also_tag_latest", dict(reuse_existing_image=True, build_only=True, service="",
                                        also_tag_latest=True),
     "reuse_existing_image needs also_tag_latest: false: a reused image may be older than :latest"),
    ("release_tag without reuse", dict(release_tag="v1.4.0", build_only=True, service="", also_tag_latest=False),
     "release_tag needs reuse_existing_image: true"),
    ("release_tag not vX.Y.Z", dict(release_tag="1.4", reuse_existing_image=True, build_only=True, service="",
                                    also_tag_latest=False),
     "release_tag '1.4' is not vX.Y.Z"),
    ("release_tag with a suffix (the pattern ends with $)", dict(release_tag="v1.2.3-rc1", reuse_existing_image=True,
                                                                build_only=True, service="", also_tag_latest=False),
     "release_tag 'v1.2.3-rc1' is not vX.Y.Z"),
    ("release_tag with a fourth number", dict(release_tag="v1.2.3.4", reuse_existing_image=True, build_only=True,
                                              service="", also_tag_latest=False),
     "release_tag 'v1.2.3.4' is not vX.Y.Z"),
    ("release_tag equal to image_tag", dict(release_tag="v1.2.3", reuse_existing_image=True, build_only=True,
                                            service="", also_tag_latest=False),
     "release_tag and image_tag are the same"),
]
GOOD = dict(reuse_existing_image=True, build_only=True, service="", also_tag_latest=False,
            require_semver=False, image_tag="sha-0123456789ab")


def case_refusals():
    """Case 4."""
    s = step_of(DEPLOY, "deploy", RESOLVE)
    for label, over, text in REFUSALS:
        sb = Sandbox()
        r = sb.run(s, inputs_for(BASE_IN, **over))
        check(f"C4 {label}: exit 1", r["rc"] == 1, r)
        check(f"C4 {label}: ::error:: with the page's text", f"::error::{text}" in r["out"], r["out"])
        check(f"C4 {label}: no login (nothing was called, and the step is before the login)",
              r["calls"] == "" and ordered(RESOLVE, LOGIN))
    r = Sandbox().run(s, inputs_for(BASE_IN, **GOOD, release_tag="v1.4.0"))
    check("C4 a good reuse and release_tag setting passes the refusals", r["rc"] == 0, r)
    check("C4 a good setting: no registry call here, the tags are read after login", r["calls"] == "")
    check("C4 the tags are read after login and before the build",
          ordered(LOGIN, REUSE, "Build & push image"))
    r = Sandbox().run(s, inputs_for(BASE_IN, **dict(GOOD, release_tag="v1.4.0", image_tag="v9.9.9", require_semver=True)))
    check("C4 require_semver still looks at image_tag only (release_tag has its own rule)", r["rc"] == 0, r)


def two_tag(over, tags, errs=None, flags=(), dry=False, gh=None):
    """Run the read step, then the build (as the workflow's own `if:` decides), then the add step."""
    sb = Sandbox(tags=tags, errs=errs, flags=flags)
    inp = inputs_for(BASE_IN, **GOOD, **over, dry_run=dry)
    ref = sb.run(step_of(DEPLOY, "deploy", RESOLVE), inp, gh=gh)
    steps = {"ref": ref["outputs"]}
    rd = sb.run(step_of(DEPLOY, "deploy", REUSE), inp, steps, gh)
    res = {"sb": sb, "read": rd, "built": False, "add": None, "digest": ""}
    if rd["rc"] != 0:
        return res
    steps["reuse"] = rd["outputs"]
    b = step_of(DEPLOY, "deploy", "Build & push image")
    res["built"] = truthy(ev(b["if"], inp, steps))
    if res["built"]:
        steps["build"] = {"digest": "" if dry else NEWD}
        res["pushed_tags"] = ref["raw"]
    a = step_of(DEPLOY, "deploy", ADDTAG)
    if truthy(ev(a["if"], inp, steps)):
        res["add"] = sb.run(a, inp, steps, gh)
    res["steps"] = steps
    return res


def adds(sb):
    return [l for l in sb.calls.read_text().splitlines() if " tags add " in l]


REL = "v1.4.0"
IMG = "sha-0123456789ab"
TABLE = [
    # label, tags in registry, release_tag given, built?, tags written, rc ok?
    ("absent / not given", {}, "", True, 0, 0),
    ("absent / absent", {}, REL, True, 1, 0),
    ("absent / exists", {REL: D1}, REL, None, 0, 1),
    ("exists / not given", {IMG: D1}, "", False, 0, 0),
    ("exists / absent", {IMG: D1}, REL, False, 1, 0),
    ("exists / exists same digest", {IMG: D1, REL: D1}, REL, False, 0, 0),
    ("exists / exists another digest", {IMG: D1, REL: D2}, REL, None, 0, 1),
]


def case_two_tags():
    """Cases 5, 6, 7, 8, 9."""
    for label, tags, rel, built, writes, bad in TABLE:
        over = {"release_tag": rel} if rel else {}
        r = two_tag(over, tags)
        sb = r["sb"]
        rc = r["read"]["rc"] or (r["add"]["rc"] if r["add"] else 0)
        check(f"C5 {label}: exit {'1' if bad else '0'}", (rc != 0) == bool(bad), r["read"])
        if bad:
            check(f"C5 {label}: nothing built, nothing written", not r["built"] and adds(sb) == [])
            continue
        check(f"C5 {label}: {'built' if built else 'not built'}", r["built"] == built, r["read"])
        check(f"C5 {label}: {writes} tag(s) written", len(adds(sb)) == writes, adds(sb))
        if writes:
            check(f"C5 {label}: the release tag ends on the image's digest",
                  sb.tag(REL) == (D1 if not built else NEWD), sb.tag(REL))
        if built:
            check(f"C5 {label}: the build pushes image_tag (the tags the build step is given)",
                  re.search(r"/api:" + IMG + r"(\n|$)", r.get("pushed_tags", "")) is not None, r.get("pushed_tags"))
    # C5 messages
    r = two_tag({"release_tag": REL}, {REL: D1})
    t = (f"::error::release_tag {REL} already exists on {D1}, not on {IMG} (absent). "
         "A released tag is never moved. Nothing was written.")
    check("C5 absent / exists: the page's text (the image digest shown as absent)", t in r["read"]["out"], r["read"]["out"])
    r = two_tag({"release_tag": REL}, {IMG: D1, REL: D2})
    t = (f"::error::release_tag {REL} already exists on {D2}, not on {IMG} ({D1}). "
         "A released tag is never moved. Nothing was written.")
    check("C5 exists / exists another digest: the page's text with both digests", t in r["read"]["out"],
          r["read"]["out"])
    # C6: a read that fails is not "absent"
    for label, errs in (("permission error", "ERROR: PERMISSION_DENIED: caller lacks permission"),
                        ("500", "ERROR: HTTP 500 Internal Server Error")):
        for which in ("image_tag", "release_tag"):
            tgt = IMG if which == "image_tag" else REL
            tags = {IMG: D1} if which == "release_tag" else {}
            r = two_tag({"release_tag": REL}, tags, errs={tgt: errs})
            check(f"C6 {which} read fails ({label}): exit 1", r["read"]["rc"] == 1, r["read"])
            check(f"C6 {which} read fails ({label}): the page's text, no build, no tag written",
                  f'::error::could not read tag {tgt} (not a "not found" answer). Nothing was written.'
                  in r["read"]["out"] and not r["built"] and adds(r["sb"]) == [])
    check("C6 the build and add steps run only after the read step succeeded (no always()/failure())",
          all("always()" not in str(step_of(DEPLOY, "deploy", n).get("if")) and "failure()" not in
              str(step_of(DEPLOY, "deploy", n).get("if"))
              for n in BUILD_STEPS + [ADDTAG] if step_of(DEPLOY, "deploy", n)))
    # C7: read back
    r = two_tag({"release_tag": REL}, {IMG: D1}, flags=("addnoop",))
    check("C7 the add did nothing: read back finds the tag absent, exit 1", r["add"] and r["add"]["rc"] == 1, r["add"])
    r = two_tag({"release_tag": REL}, {IMG: D1}, flags=("addfail",))
    check("C7 the add itself fails: exit 1", r["add"] and r["add"]["rc"] == 1, r["add"])
    sb = Sandbox(tags={IMG: D1})
    inp = inputs_for(BASE_IN, **GOOD, release_tag=REL)
    steps = {"reuse": {"reuse": "true", "add_release": "true", "digest": D1}}
    (sb.reg / "addnoop").write_text("")
    (sb.reg / f"tag_{REL}").write_text(D2 + "\n")
    # the tag shows up on another digest after the first read: never moved
    r = sb.run(step_of(DEPLOY, "deploy", ADDTAG), inp, steps)
    check("C7 the release tag appeared on another digest after the read: exit 1, not moved",
          r["rc"] == 1 and sb.tag(REL) == D2 and adds(sb) == [], r)
    sb = Sandbox(tags={IMG: D1})
    (sb.reg / "addnoop").write_text("")
    r = sb.run(step_of(DEPLOY, "deploy", ADDTAG), inp, steps)
    check("C7 read back finds no tag on the digest: exit 1", r["rc"] == 1 and len(adds(sb)) == 1, r)
    sb = Sandbox(tags={IMG: D1})
    r = sb.run(step_of(DEPLOY, "deploy", ADDTAG), inp, dict(steps, reuse={"reuse": "true", "add_release": "true",
                                                                           "digest": "latest"}))
    check("C7 a digest that is not sha256:<64 hex> is refused before any write", r["rc"] == 1 and adds(sb) == [], r)
    # C8: the command
    bodies = [s["run"] for d, j in ((DEPLOY, "deploy"), (DBJOB, "run")) for s in d["jobs"][j]["steps"] if "run" in s]
    check(f"C8 no run body uses `container images add-tag` ({len(bodies)} bodies examined)",
          not any("container images" in b and "add-tag" in b for b in bodies))
    r = two_tag({"release_tag": REL}, {IMG: D1})
    a = adds(r["sb"])
    check("C8 the add names the DIGEST as its source, and the tag as its target",
          len(a) == 1 and re.search(r"tags add \S+/api@" + D1 + r" \S+/api:" + REL + r"$", a[0]), a)
    r = two_tag({"release_tag": REL}, {})
    a = adds(r["sb"])
    check("C8 after a build, the add names the built digest as its source (never the image tag)",
          len(a) == 1 and re.search(r"tags add \S+/api@" + NEWD + " ", a[0]) and IMG not in a[0].split(" tags add ")[1].split()[0], a)
    # C9: dry run
    for label, tags, rel, built, writes, bad in TABLE:
        over = {"release_tag": rel} if rel else {}
        r = two_tag(over, tags, dry=True)
        sb = r["sb"]
        if bad:
            check(f"C9 dry run {label}: the same refusal, exit 1, nothing written",
                  r["read"]["rc"] == 1 and "::error::release_tag" in r["read"]["out"] and adds(sb) == [], r["read"])
        else:
            check(f"C9 dry run {label}: exit 0, a DRY RUN line, nothing written",
                  r["read"]["rc"] == 0 and "DRY RUN" in r["read"]["out"] and adds(sb) == []
                  and r["add"] is None and not any(sb.tag(t) != tags.get(t, "") for t in (IMG, REL)), r["read"])
        if label == "exists / absent":
            check("C9 dry run exists / absent: says it would add the release tag",
                  f"would add tag {REL}" in r["read"]["out"], r["read"]["out"])
        if label == "absent / absent":
            check("C9 dry run absent / absent: says it would build and add the release tag",
                  "would build" in r["read"]["out"] and f"would add tag {REL}" in r["read"]["out"], r["read"]["out"])
    # and without reuse the read step is skipped
    s = step_of(DEPLOY, "deploy", REUSE)
    check("C4 the read step runs only with reuse_existing_image", not s.get("_missing") and truthy(
        ev(s["if"], inputs_for(BASE_IN, **GOOD), {})) and not truthy(ev(s["if"], BASE_IN, {})), s)


def case_released_tag_guards():
    """Cases 13, 14, 15: each guard of "a released tag is never moved" on its own."""
    sha_c = "sha256:" + "c" * 64
    inp = inputs_for(BASE_IN, **GOOD, release_tag=REL)
    steps = {"reuse": {"reuse": "true", "add_release": "true", "digest": D1}}
    add = step_of(DEPLOY, "deploy", ADDTAG)
    # 13a. the add lands and reads back on another digest
    sb = Sandbox(tags={IMG: D1}, flags=("addwrong",))
    r = sb.run(add, inp, steps)
    check("C13 the add reads back on another digest: exit 1 and says so",
          r["rc"] == 1 and f"is not on {D1} after the add (read back: '{sha_c}')" in r["out"] and len(adds(sb)) == 1, r)
    # 13b. the add step cannot read the release tag (a 500, not "not found"): no add
    for label, msg in (("500", "ERROR: HTTP 500 Internal Server Error"), ("permission", "ERROR: PERMISSION_DENIED")):
        sb = Sandbox(tags={IMG: D1}, errs={REL: msg})
        r = sb.run(add, inp, steps)
        check(f"C13 the add step cannot read the release tag ({label}): exit 1, no tags add",
              r["rc"] == 1 and adds(sb) == [] and "could not read tag " + REL in r["out"], r)
    # 13c. a read that succeeds with an empty digest is a failed read: no build, image_tag not moved
    for which in ("image_tag", "release_tag"):
        tags = {IMG: ""} if which == "image_tag" else {IMG: D1, REL: ""}
        r = two_tag({"release_tag": REL}, tags)
        tgt = IMG if which == "image_tag" else REL
        check(f"C13 {which} read succeeds with an empty digest: exit 1, no build, no write",
              r["read"]["rc"] == 1 and f'could not read tag {tgt} (not a "not found" answer)' in r["read"]["out"]
              and not r["built"] and adds(r["sb"]) == [], r["read"])
    sb = Sandbox(tags={IMG: D1, REL: ""})
    r = sb.run(add, inp, steps)
    check("C13 the add step reads an empty digest for the release tag: exit 1, no add", r["rc"] == 1 and adds(sb) == [], r)
    # 14. the repository is read first; a missing or unreadable one stops before the tag reads
    for label, flag in (("missing", "norepo"), ("no permission", "repo403"), ("empty answer", "repoempty")):
        for dry in (False, True):
            r = two_tag({"release_tag": REL}, {}, flags=(flag,), dry=dry)
            calls = r["sb"].calls.read_text()
            check(f"C14 repository {label}{' (dry run)' if dry else ''}: exit 1, the page's text, no build, no write",
                  r["read"]["rc"] == 1 and "::error::could not read the Artifact Registry repository backend in "
                  "asia-southeast1 (check gar_repo). Nothing was written." in r["read"]["out"]
                  and not r["built"] and adds(r["sb"]) == [], r["read"])
            check(f"C14 repository {label}{' (dry run)' if dry else ''}: no tag was read",
                  "images describe" not in calls and "repositories describe" in calls, calls)
    r = two_tag({"release_tag": REL}, {IMG: D1})
    c = [l.split()[2:4] for l in r["sb"].calls.read_text().splitlines() if l.startswith("gcloud artifacts")]
    check("C14 the repository is read once, before the two tag reads",
          c[0] == ["repositories", "describe"] and c.count(["repositories", "describe"]) == 1, c)
    # The login of this job has no project_id, so a read without --project goes to the login account's project and
    # stops a good release; another --location reads the wrong region.
    rl = [l for l in r["sb"].calls.read_text().splitlines() if "repositories describe" in l]
    check("C14 the repository read names the inputs' repository, --project and --location",
          len(rl) == 1 and " describe backend " in rl[0] and "--project=p-reg" in rl[0].split()
          and "--location=asia-southeast1" in rl[0].split(), rl)
    # 15. after a build, image_tag is pushed: the add step must not say nothing was written
    sb = Sandbox(tags={IMG: D1})
    bad_digest = dict(steps, reuse={"reuse": "true", "add_release": "true", "digest": "latest"})
    outs = [sb.run(add, inp, bad_digest)["out"]]
    sb = Sandbox(tags={IMG: D1, REL: D2})
    outs.append(sb.run(add, inp, steps)["out"])
    sb = Sandbox(tags={IMG: D1}, errs={REL: "ERROR: HTTP 500"})
    outs.append(sb.run(add, inp, steps)["out"])
    for i, o in enumerate(outs):
        check(f"C15 add step failure {i}: 'The release tag was not written.', not 'Nothing was written.'",
              "The release tag was not written." in o and "Nothing was written" not in o, o)


def case_digest():
    """Case 10: every row of the image_digest table."""
    expr = DEPLOY["jobs"]["deploy"].get("outputs", {}).get("image_digest")
    check("C10 the job output is the page's expression", expr == DIGEST_EXPR, expr)
    check("C10 the workflow output image_digest comes from the job",
          (DEPLOY.get("on") or DEPLOY.get(True))["workflow_call"]["outputs"].get("image_digest", {}).get("value")
          == "${{ jobs.deploy.outputs.image_digest }}")
    if expr is None:
        expr = DIGEST_EXPR

    def val(inp, steps):
        return ev(expr, inp, steps)
    base = dict(BASE_IN)
    check("C10 built an image: the digest that was pushed",
          val(base, {"build": {"digest": D1}}) == D1)
    check("C10 built with build_only: the digest that was pushed",
          val(dict(base, build_only=True), {"build": {"digest": D1}}) == D1)
    check("C10 reuse: the digest in the registry, on a dry run too",
          val(base, {"reuse": {"digest": D2}}) == D2 and val(dict(base, dry_run=True), {"reuse": {"digest": D2}}) == D2)
    check("C10 given image: the digest read back, on a dry run too",
          val(base, {"verify": {"digest": D3}}) == D3 and val(dict(base, dry_run=True), {"verify": {"digest": D3}}) == D3)
    check("C10 dry run that would have built: empty, even if the build step reports a digest",
          val(dict(base, dry_run=True), {"build": {"digest": D1}}) == "" and val(dict(base, dry_run=True), {}) == "")
    # end to end: the rows through the real steps
    r = two_tag({}, {IMG: D1})
    check("C10 reuse path: the read step writes the registry's digest", r["read"]["outputs"].get("digest") == D1, r["read"])
    r = two_tag({}, {})
    check("C10 build path: the read step writes no digest, so the build's digest is used",
          r["read"]["outputs"].get("digest", "") == "" and val(inputs_for(BASE_IN, **GOOD), {"reuse": r["read"]["outputs"],
                                                                                           "build": {"digest": D1}}) == D1)
    r = two_tag({}, {IMG: D1}, dry=True)
    check("C10 dry run, reuse: the digest from the registry", r["read"]["outputs"].get("digest") == D1, r["read"])
    r = two_tag({}, {}, dry=True)
    check("C10 dry run, would build: no digest", r["read"]["outputs"].get("digest", "") == "")
    v = step_of(DEPLOY, "deploy", "Verify prebuilt image")
    sb = Sandbox()
    r = sb.run(v, inputs_for(BASE_IN, image="us-docker.pkg.dev/p/r/n@" + D3, dry_run=True))
    check("C10 given image on a dry run: Verify writes the digest the registry reports", r["outputs"].get("digest") == D3, r)
    check("C10 the digest is bare (sha256:<64 hex>), never a path",
          re.fullmatch(r"sha256:[0-9a-f]{64}", D1) and "/" not in val(base, {"build": {"digest": D1}}))


def case_concurrency():
    """Case 11."""
    g = DEPLOY["concurrency"]["group"]

    def key(**o):
        return ev(g, inputs_for(BASE_IN, build_only=True, service="", reuse_existing_image=True,
                                also_tag_latest=False, **o), gh={"sha": o.pop("sha", "1" * 40)})
    k = lambda sha, **o: ev(g, inputs_for(BASE_IN, build_only=True, service="", reuse_existing_image=True,
                                          also_tag_latest=False, **o), gh={"sha": sha})
    a, b = k("1" * 40, image_name="api"), k("1" * 40, image_name="worker")
    check("C11 two images of one commit with reuse_existing_image: different keys", a != b, (a, b))
    c, d = k("1" * 40), k("2" * 40)
    check("C11 the same image and tag, started by two commits: the same key", c == d, (c, d))
    check("C11 the key starts with the project and the page's shape",
          c == "deploy-cloud-run-p-reg-image-backend/api:v1.2.3", c)
    e, f = k("1" * 40, image_tag="v1.2.4"), k("1" * 40)
    check("C11 another tag: another key", e != f)
    h = ev(g, inputs_for(BASE_IN, build_only=True, service=""), gh={"sha": "1" * 40})
    check("C11 build_only without reuse: today's key, per commit", h == "deploy-cloud-run-p-reg-build-" + "1" * 40, h)


def case_example():
    """Case 12: the worked example."""
    text = DEPLOY_DOC.read_text()
    sec = text.split("## Build in one project, deploy in another", 1)[1].split("\n## ", 1)[0]
    m = re.search(r"```yaml\n(.*?)\n```", sec, re.S)
    check("C12 the page holds the worked example", m is not None)
    if not m:
        return
    ex = yaml.safe_load(m.group(1))
    check("C12 the example parses as a workflow with three or more jobs", len(ex["jobs"]) >= 3)
    wanted = set(wf_inputs(DEPLOY))
    n_calls = 0
    for jn, j in ex["jobs"].items():
        if "uses" in j and "deploy-cloud-run.yml" in j["uses"]:
            n_calls += 1
            bad = set(j["with"]) - wanted
            check(f"C12 example job {jn}: every `with:` key is an input of deploy-cloud-run.yml", not bad, bad)
            req = {k for k, v in wf_inputs(DEPLOY).items() if v.get("required")}
            check(f"C12 example job {jn}: every required input is given", req <= set(j["with"]), req - set(j["with"]))
    check("C12 the example makes two calls of deploy-cloud-run.yml", n_calls == 2, n_calls)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / ".github" / "workflows"
        d.mkdir(parents=True)
        (d / "stage.yml").write_text(m.group(1) + "\n")
        sc = subprocess.run(["bash", "-c", "command -v shellcheck"], capture_output=True, text=True).stdout.strip()
        cmd = ["actionlint"] + ([f"-shellcheck={sc}"] if sc else []) + [str(d / "stage.yml")]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
        check("C12 the example passes actionlint", p.returncode == 0, p.stdout + p.stderr)


def case_dbjob():
    """run-db-job cases 1 to 3 (1 and 2 are also in C1 and C2)."""
    gi = wf_inputs(DBJOB).get("github_environment", {})
    check("R1 run-db-job: github_environment is an optional string with default ''",
          gi.get("type") == "string" and gi.get("required") is False and gi.get("default") == "", gi)
    check("R1 run-db-job: the job's environment is the shared expression",
          DBJOB["jobs"]["run"].get("environment") == ENV_EXPR)
    check("R2 run-db-job: the shared expression is the one deploy-cloud-run uses",
          DBJOB["jobs"]["run"].get("environment") == DEPLOY["jobs"]["deploy"].get("environment"))
    s = step_of(DBJOB, "run", "Converge Job definition (create or update)")
    ref = "us-docker.pkg.dev/p-other/backend/api@" + D1
    for label, flags in (("create", ()), ("update", ("jobexists",))):
        sb = Sandbox(flags=flags)
        inp = dict(DBJOB_DEF, gcp_project="p-run", wif_provider="w", service_account="sa", job="migrate", image=ref)
        r = sb.run(s, inp)
        want = f"gcloud run jobs {label} migrate --project=p-run --region=asia-southeast1 --image={ref} "
        check(f"R3 run-db-job {label}: a digest reference in another project reaches --image unchanged",
              r["rc"] == 0 and any(l.startswith(want) for l in r["calls"].splitlines()), r)


def case_require_existing():
    """T71 to T73: require_existing_image (plans/2026-12-23-release-publish-starts-deploy.md, "Q7 answered stop")."""
    # the branch in the text is the repo's default branch (build decision B5)
    for label, rel, branch in (("release_tag not given", "", "main"), ("release_tag absent", REL, "main"),
                               ("the default branch is trunk", REL, "trunk")):
        stop = (f"::error::image_tag {IMG} is not in the registry and require_existing_image is set. Nothing was "
                "built and nothing was written. If a push run of this commit exists and is less than 30 days old, "
                f"re-run it. Otherwise put a new commit on {branch}, for example a revert, let it build there, "
                "and release that.")
        r = two_tag({"require_existing_image": True, "release_tag": rel}, {},
                    gh={"event": Ctx({"repository": Ctx({"default_branch": branch})})})
        rd = r["read"]
        check(f"T71 {label}: a missing image_tag stops the run, exit 1", rd["rc"] == 1, rd)
        check(f"T71 {label}: ... with the plan's text", stop in rd["out"].splitlines(), rd["out"])
        calls = rd["calls"].splitlines()
        check(f"T71 {label}: the registry saw reads only ({len(calls)} calls)",
              bool(calls) and all(" describe " in c for c in calls), calls)
        check(f"T71 {label}: no reuse output", "reuse" not in rd["outputs"], rd["outputs"])

    r = two_tag({"require_existing_image": True, "release_tag": REL}, {IMG: D1})
    check("T72 switch on, image_tag present: reused, not built",
          r["read"]["rc"] == 0 and r["read"]["outputs"].get("reuse") == "true" and not r["built"], r["read"])
    check("T72 switch on, image_tag present: the release tag is added to that digest",
          r["add"] is not None and r["add"]["rc"] == 0 and r["sb"].tag(REL) == D1, r["add"])
    r = two_tag({}, {})
    check("T72 switch off (the default): a missing image is built, as today",
          r["read"]["rc"] == 0 and r["built"], r["read"])
    gi = wf_inputs(DEPLOY).get("require_existing_image", {})
    check("T72 require_existing_image is an optional boolean with default false",
          gi.get("type") == "boolean" and not gi.get("required") and gi.get("default") is False, gi)
    r = two_tag({"require_existing_image": True}, {}, errs={IMG: "ERROR: HTTP 500"})
    check("T72 a read that fails for another reason stops with today's text",
          r["read"]["rc"] == 1
          and f'could not read tag {IMG} (not a "not found" answer). Nothing was written.' in r["read"]["out"],
          r["read"])

    s = step_of(DEPLOY, "deploy", RESOLVE)
    r = Sandbox().run(s, inputs_for(BASE_IN, require_existing_image=True, build_only=True, service="",
                                    also_tag_latest=False))
    check("T73 the switch without reuse_existing_image: exit 1", r["rc"] == 1, r)
    check("T73 ... with the plan's text",
          "::error::require_existing_image needs reuse_existing_image: true" in r["out"], r["out"])
    check("T73 ... before any sign-in (nothing was called, and the step is before the login)",
          r["rc"] == 1 and r["calls"] == "" and ordered(RESOLVE, LOGIN), r)


# ---------------------------------------------------------------- the sign-in subject (v8.8.0)
# docs/deploy-cloud-run.md "The sign-in subject is printed, and can be required". The stub curl answers
# with a token whose every part other than `sub` is a marked string: none of them may be seen anywhere.

OWNER_REPO = "Example-Org/payments-api"
GOOD_SUB = f"repo:{OWNER_REPO}:environment:stage"
MARK = "LEAKMARK"
REQUEST_URL = "https://token.example/x?api-version=2.0"


def _b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def make_token(payload):
    return ".".join((_b64(json.dumps({"alg": "RS256", "kid": MARK + "-kid"}).encode()), _b64(payload),
                     MARK + "-signature"))


def claims(sub=GOOD_SUB):
    # `~~~???` puts url-safe characters into the encoded payload, so the decoder has to translate them
    c = {"aud": MARK + "-aud~~~???>>>", "repository_id": MARK + "-id", "actor": MARK + "-actor"}
    if sub is not None:
        c["sub"] = sub
    return json.dumps(c).encode()


def subject_run(payload=None, answer=None, curl_rc=0, require=False, env_name="stage", url=REQUEST_URL):
    """Run the step against a stub curl. `leaks` looks at all it printed, wrote or left on disk."""
    token = make_token(claims() if payload is None else payload)
    if answer is None:
        answer = json.dumps({"value": token, "count": MARK + "-count"})
    sb = Sandbox()
    # the answer lives outside the sandbox: whatever is found inside it was written by the step
    src = Path(tempfile.mkdtemp(prefix="w2k-answer-"))
    atexit.register(shutil.rmtree, src, True)
    (src / "answer").write_text(answer)
    curl = sb.bin / "curl"
    curl.write_text('#!/usr/bin/env bash\necho "curl ${!#}" >> "$CALLS"\n'
                    f'[ {curl_rc} = 0 ] || {{ echo "curl: ({curl_rc}) stub failure" >&2; exit {curl_rc}; }}\n'
                    f'cat "{src}/answer"\n')
    curl.chmod(0o755)
    r = sb.run(step_of(DEPLOY, "deploy", SUBJECT),
               inputs_for(DEPLOY_DEF, require_environment_subject=require, github_environment=env_name),
               extra={"ACTIONS_ID_TOKEN_REQUEST_URL": url, "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "reqtok-" + MARK,
                      "GITHUB_REPOSITORY": OWNER_REPO, "GITHUB_ENV": str(sb.tmp / "ghenv"),
                      "HOME": str(sb.tmp), "TMPDIR": str(sb.tmp)})
    seen = r["out"] + r["raw"]
    for f in sorted(sb.tmp.rglob("*")):
        if f.is_file() and f.parent != sb.bin and f != sb.calls:
            seen += f.read_text(errors="replace")
    segments = token.split(".")
    r["leaks"] = [x for x in (MARK, *segments) if x in seen]
    r["segments"] = segments
    r["lines"] = [ln for ln in r["out"].splitlines() if ln.startswith("sign-in subject: ")]
    return r


def subject_line_printed_claim_only():
    t = "subject_line_printed_claim_only"
    step = step_of(DEPLOY, "deploy", SUBJECT)
    check(f"{t}: the step is in the deploy job, after the input checks and before the Google sign-in",
          ordered(RESOLVE, SUBJECT, LOGIN), names(DEPLOY, "deploy"))
    check(f"{t}: it runs in every run (no `if:`), with shell: bash and no expression in the script",
          not step.get("_missing") and "if" not in step and step.get("shell") == "bash"
          and "${{" not in step.get("run", ""), step)
    i = wf_inputs(DEPLOY).get("require_environment_subject", {})
    check(f"{t}: the input is a boolean, not required, default false",
          i.get("type") == "boolean" and i.get("required") is False and i.get("default") is False, i)
    ref_sub = f"repo:{OWNER_REPO}:ref:refs/heads/main"
    for label, sub, env_name in (("an Environment", GOOD_SUB, "stage"), ("no Environment", ref_sub, "")):
        r = subject_run(claims(sub), env_name=env_name)
        check(f"{t}: {label}: exit 0 and only the line `sign-in subject: <sub>`",
              r["rc"] == 0 and r["out"].splitlines() == [f"sign-in subject: {sub}"], r)
        check(f"{t}: {label}: no token, segment or other claim in the log, an output or a file",
              r["rc"] == 0 and r["leaks"] == [], r["leaks"])
        check(f"{t}: {label}: the token is asked once, with the audience subject-check",
              r["calls"] == f"curl {REQUEST_URL}&audience=subject-check\n", r["calls"])
    pay = subject_run()["segments"][1]
    check(f"{t}: the stub payload needs both the url-safe alphabet and padding",
          ("-" in pay or "_" in pay) and len(pay) % 4 != 0, pay)


def require_environment_subject_fails_on_another_form():
    t = "require_environment_subject_fails_on_another_form"
    r = subject_run(require=True)
    check(f"{t}: the right form: exit 0, the line is printed, no error",
          r["rc"] == 0 and r["out"].splitlines() == [f"sign-in subject: {GOOD_SUB}"] and r["leaks"] == [], r)
    others = {"ids": "repo:Example-Org@123/payments-api@456:environment:stage",
              "a branch": f"repo:{OWNER_REPO}:ref:refs/heads/main",
              "another Environment": f"repo:{OWNER_REPO}:environment:stage-2",
              "another repository": "repo:Example-Org/other-api:environment:stage",
              "another case": f"repo:{OWNER_REPO}:environment:Stage"}
    for label, sub in others.items():
        want = (f"::error::the sign-in subject is {sub}, not {GOOD_SUB}: Google would refuse this sign-in once "
                "the whole-repo line is removed. Leave this service without the environment key "
                "(repos-register.md section 14)")
        r = subject_run(claims(sub), require=True)
        check(f"{t}: {label}: exit 1 with the page's error, after the line",
              r["rc"] == 1 and r["out"].splitlines() == [f"sign-in subject: {sub}", want] and r["leaks"] == [], r)
        r = subject_run(claims(sub))
        check(f"{t}: {label}, not required: the line and nothing else, exit 0",
              r["rc"] == 0 and r["out"].splitlines() == [f"sign-in subject: {sub}"], r)
    unreadable = {
        "the request fails": dict(curl_rc=22),
        "no request URL": dict(url="", curl_rc=3),
        "an empty answer": dict(answer=""),
        "an answer that is not JSON": dict(answer=MARK + "-not-json"),
        "an answer with no token": dict(answer=json.dumps({"message": MARK + "-message"})),
        "a token that is not three parts": dict(answer=json.dumps({"value": MARK + "-opaque"})),
        "a payload that is not JSON": dict(payload=(MARK + "-payload").encode()),
        "no sub claim": dict(payload=claims(None)),
        "a sub that is not a string": dict(payload=claims({"x": MARK + "-nested"})),
        "a sub of two lines": dict(payload=claims(GOOD_SUB + "\n::warning::" + MARK)),
    }
    for label, how in unreadable.items():
        for require, level, rc in ((False, "warning", 0), (True, "error", 1)):
            r = subject_run(require=require, **how)
            head = f"::{level}::the sign-in subject could not be read: "
            out = r["out"].splitlines()
            check(f"{t}: {label}, required={require}: exit {rc} and one ::{level}:: with a reason",
                  r["rc"] == rc and len(out) == 1 and out[0].startswith(head) and len(out[0]) > len(head), r)
            check(f"{t}: {label}, required={require}: nothing of the answer or the token is shown",
                  r["rc"] == rc and r["leaks"] == [], r["leaks"])
    sub = f"repo:{OWNER_REPO}:ref:refs/heads/main"
    r = subject_run(claims(sub), require=True, env_name="")
    check(f"{t}: required with an empty github_environment: exit 1 with the page's error",
          r["rc"] == 1 and r["out"].splitlines() == [
              f"sign-in subject: {sub}",
              "::error::require_environment_subject needs github_environment: without an Environment the "
              "subject cannot name one"], r)


def main():
    for c in (case_off, case_environment, case_label, case_refusals, case_two_tags, case_released_tag_guards, case_digest,
              case_concurrency, case_example, case_dbjob, case_require_existing,
              subject_line_printed_claim_only, require_environment_subject_fails_on_another_form):
        c()
    print(f"{RAN} checks, {len(FAILURES)} failed")
    if FAILURES:
        sys.exit(1)
    if RAN == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
