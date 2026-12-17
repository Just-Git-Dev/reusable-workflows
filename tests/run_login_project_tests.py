#!/usr/bin/env python3
"""Assert that a GCP login which exports project variables names the project itself.

Why this exists: `google-github-actions/auth` (v3.0.0) writes GCP_PROJECT, GCLOUD_PROJECT,
GOOGLE_CLOUD_PROJECT, CLOUDSDK_PROJECT and CLOUDSDK_CORE_PROJECT to GITHUB_ENV unless
`export_environment_variables: false`. Without a `project_id` input the value comes from the
login account's email. A GITHUB_ENV value beats a job-level `env:` for every later step (only a
step-level `env:` beats it), so a workflow that sets GCP_PROJECT at job level and logs in without
`project_id` acts on the login account's project, not on the project the caller named, whenever
the two differ. Some of these workflows delete things. Nothing fails; the wrong project is used.

A workflow login is flagged when BOTH hold:
  - it exports its variables (no literal `export_environment_variables: false`; `uses:` is compared
    in lower case),
  - the job- or workflow-level `env:` sets one of the five names, and the login's `project_id` is
    missing or is not that value. Whoever reads the name, and however (`$NAME`, `os.environ`,
    `printenv`, a script, a local action, a step env under another name), does not matter: a reader
    this guard cannot recognise would otherwise slip through.

A login in a composite action has no env of its own, so it is flagged when it exports, has no
`project_id`, and a later step uses the project (a name in any spelling, gcloud, gsutil, bq, kubectl,
a script path, a local action) without setting one of the five names in its own `env:`.

Usage:  python3 tests/run_login_project_tests.py
"""

import re
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
ACTIONS = ROOT / "actions"

AUTH_USES = "google-github-actions/auth@"
NAMES = (
    "GCP_PROJECT",
    "GCLOUD_PROJECT",
    "GOOGLE_CLOUD_PROJECT",
    "CLOUDSDK_PROJECT",
    "CLOUDSDK_CORE_PROJECT",
)


def norm(v):
    return re.sub(r"\s+", " ", str(v)).strip()


def exports_vars(step):
    v = (step.get("with") or {}).get("export_environment_variables")
    return not (v is False or (isinstance(v, str) and v.strip().lower() == "false"))


def lower_uses(step):
    return str(step.get("uses", "")).lower()


# What a step may do with the project, in any form: a name in any spelling (`$NAME`, `os.environ[...]`,
# `printenv NAME`, `env['NAME']`), a Google CLI, a script run by path, or a local action.
PROJECT_USE = re.compile("|".join(NAMES) + r"|\b(?:gcloud|gsutil|bq|kubectl)\b|\.(?:sh|py)\b")


ACTION_SCRIPT = re.compile(r"\$\{?GITHUB_ACTION_PATH\}?/([\w./-]+)")


def uses_project(step, action_dir=None):
    """A script named under $GITHUB_ACTION_PATH is read and judged by its own text; one that cannot be
    read, or one run any other way, counts as using the project."""
    if lower_uses(step).startswith("./"):
        return True
    run = str(step.get("run", ""))
    scripts = ""
    for rel in ACTION_SCRIPT.findall(run):
        f = action_dir / rel if action_dir else None
        if f is None or not f.is_file():
            return True
        scripts += f.read_text() + "\n"
    run = ACTION_SCRIPT.sub("", run)
    text = " ".join(
        str(x)
        for x in (
            run,
            step.get("if", ""),
            *((step.get("with") or {}).values()),
            *((step.get("env") or {}).values()),
        )
    )
    return PROJECT_USE.search(text) is not None or re.search("|".join(NAMES) + r"|\b(?:gcloud|gsutil|bq|kubectl)\b", scripts) is not None


def check_steps(steps, env_scope, label, composite=False, action_dir=None):
    """-> (logins_examined, [failure messages]). env_scope: names -> value, job over workflow.

    A workflow login that exports must pass the project_id the job or workflow env gives each of the
    five names, whoever reads it. A composite action has no env of its own: its exporting login must
    pass project_id, or every later step that uses the project sets one of the names in its own env."""
    logins, fails = 0, []
    for i, step in enumerate(steps):
        if not lower_uses(step).startswith(AUTH_USES):
            continue
        logins += 1
        if not exports_vars(step):
            continue
        sname = step.get("name", "#%d" % i)
        project_id = (step.get("with") or {}).get("project_id")
        if composite:
            bare = [
                later.get("name", "?")
                for later in steps[i + 1:]
                if uses_project(later, action_dir) and not any(n in (later.get("env") or {}) for n in NAMES)
            ]
            if project_id is None and bare:
                fails.append(
                    "%s: login '%s' has no project_id, but %d later step(s) use the project without "
                    "setting it in their own env (%s)" % (label, sname, len(bare), "; ".join(bare[:3]))
                )
            continue
        for name, want in env_scope.items():
            if project_id is None:
                why = "has no project_id"
            elif norm(project_id) != norm(want):
                why = "project_id %r differs from %s %r" % (norm(project_id), name, norm(want))
            else:
                continue
            fails.append("%s: login '%s' %s, but the env sets %s to %r" % (label, sname, why, name, norm(want)))
    return logins, fails


def check_workflow(doc, label):
    wf_env = {k: v for k, v in (doc.get("env") or {}).items() if k in NAMES}
    logins, fails = 0, []
    for jid, job in (doc.get("jobs") or {}).items():
        scope = dict(wf_env)
        scope.update({k: v for k, v in (job.get("env") or {}).items() if k in NAMES})
        n, f = check_steps(job.get("steps") or [], scope, "%s[%s]" % (label, jid))
        logins += n
        fails += f
    return logins, fails


def check_action(doc, label, action_dir=None):
    steps = ((doc.get("runs") or {}).get("steps")) or []
    return check_steps(steps, {}, label, composite=True, action_dir=action_dir)


def load(text):
    return yaml.safe_load(text)


# ---- self-tests on small made-up cases ---------------------------------------------------------

CASES = [
    # (name, yaml, expected failure count)
    ("missing project_id", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
        with: {workload_identity_provider: x}
      - name: use
        run: gcloud foo --project="$GCP_PROJECT"
""", 1),
    ("different project_id", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
        with: {project_id: "${{ inputs.q }}"}
      - name: use
        run: gcloud foo --project="${GCP_PROJECT}"
""", 1),
    ("same project_id passes", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
        with: {project_id: "${{ inputs.p }}"}
      - name: use
        run: gcloud foo --project="$GCP_PROJECT"
""", 0),
    ("step-level re-set does not excuse a login without project_id", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        env: {GCP_PROJECT: "${{ inputs.p }}"}
        run: gcloud foo --project="$GCP_PROJECT"
""", 1),
    ("export false passes", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
        with: {export_environment_variables: false}
      - name: use
        run: gcloud foo --project="$GCP_PROJECT"
""", 0),
    ("workflow-level env, expression read", """
env: {GOOGLE_CLOUD_PROJECT: "${{ inputs.p }}"}
jobs:
  j:
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: echo "${{ env.GOOGLE_CLOUD_PROJECT }}"
""", 1),
    ("no later reader still fails", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: echo hi
""", 1),
    ("no env name set, no project_id passes", """
jobs:
  j:
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: gcloud foo
""", 0),
    ("login with project_id passes, whatever reads", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
        with: {project_id: "${{ inputs.p }}"}
      - name: use
        run: python3 -c 'import os; print(os.environ["GCP_PROJECT"])'
""", 0),
    # The ten forms the review found slipping past a guard that knew only $NAME, ${NAME}, env.NAME.
    ("form 1: os.environ read", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: python3 -c 'import os; print(os.environ["GCP_PROJECT"])'
""", 1),
    ("form 2: printenv read", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: printenv GCP_PROJECT
""", 1),
    ("form 3: step env under another name", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        env: {TARGET: "${{ env.GCP_PROJECT }}"}
        run: gcloud foo --project="$TARGET"
""", 1),
    ("form 4: step env under the same name", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        env: {GCP_PROJECT: "${{ env.GCP_PROJECT }}"}
        run: gcloud foo --project="$GCP_PROJECT"
""", 1),
    ("form 5: script run by path", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: bash scripts/do.sh
""", 1),
    ("form 6: local action", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        uses: ./actions/thing
""", 1),
    ("form 7: env['NAME'] read", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: echo "${{ env['GCP_PROJECT'] }}"
""", 1),
    ("form 8: gcloud without --project", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: gcloud run services list
""", 1),
    ("form 9: other letter case in uses", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: Google-GitHub-Actions/Auth@abc
      - name: use
        run: gcloud run services list --project="$GCP_PROJECT"
""", 1),
    ("form 9b: other letter case, project_id given", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: Google-GitHub-Actions/Auth@abc
        with: {project_id: "${{ inputs.p }}"}
      - name: use
        run: gcloud run services list --project="$GCP_PROJECT"
""", 0),
    ("form 10: composite login, no project_id, a step uses gcloud with no env", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
    - name: use
      shell: bash
      run: gcloud run services list
""", 1, "action"),
    ("composite: project_id given passes", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
      with: {project_id: "${{ inputs.p }}"}
    - name: use
      shell: bash
      run: gcloud run services list
""", 0, "action"),
    ("composite: every project step sets the name in its own env passes", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
    - name: no project use
      shell: bash
      run: echo hi
    - name: use
      shell: bash
      env: {GCP_PROJECT: "${{ inputs.p }}"}
      run: gcloud run services list --project="$GCP_PROJECT"
""", 0, "action"),
    ("composite: one project step without its own env fails", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
    - name: use
      shell: bash
      env: {GCP_PROJECT: "${{ inputs.p }}"}
      run: gcloud run services list --project="$GCP_PROJECT"
    - name: use again
      shell: bash
      run: python3 -c 'import os; print(os.environ["GCP_PROJECT"])'
""", 1, "action"),
    ("composite: a script of the action that never touches the project passes", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
    - name: use
      shell: bash
      run: '"$GITHUB_ACTION_PATH/plain.sh"'
""", 0, "action", {"plain.sh": "echo hi\\n"}),
    ("composite: a script of the action that runs gcloud fails", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
    - name: use
      shell: bash
      run: '"$GITHUB_ACTION_PATH/cloudy.sh"'
""", 1, "action", {"cloudy.sh": "gcloud run services list\\n"}),
    ("composite: a script that cannot be found counts as using the project", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
    - name: use
      shell: bash
      run: '"$GITHUB_ACTION_PATH/missing.sh"'
""", 1, "action", {}),
    ("composite: export false passes", """
runs:
  using: composite
  steps:
    - name: login
      uses: google-github-actions/auth@abc
      with: {export_environment_variables: false}
    - name: use
      shell: bash
      run: gcloud run services list
""", 0, "action"),
]


def self_tests():
    checks, bad = 0, []
    for name, text, want, *extra in CASES:
        if extra:
            (ROOT / ".scratch").mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=str(ROOT / ".scratch")) as d:
                for fname, body in (extra[1] if len(extra) > 1 else {}).items():
                    (Path(d) / fname).write_text(body.replace("\\n", "\n"))
                _, fails = check_action(load(text), name, Path(d))
        else:
            _, fails = check_workflow(load(text), name)
        checks += 1
        if len(fails) != want:
            bad.append("self-test '%s': expected %d failure(s), got %d: %s" % (name, want, len(fails), fails))
    return checks, bad


def main():
    checks, failures = self_tests()
    files = logins = 0
    for p in sorted(WORKFLOWS.glob("*.yml")):
        files += 1
        n, f = check_workflow(load(p.read_text()), p.name)
        logins += n
        checks += n
        failures += f
    for p in sorted(ACTIONS.glob("*/action.yml")):
        files += 1
        n, f = check_action(load(p.read_text()), "actions/%s" % p.parent.name, p.parent)
        logins += n
        checks += n
        failures += f
    print("examined %d files, %d logins, %d checks" % (files, logins, checks))
    if files == 0 or logins == 0 or checks == 0:
        print("FAIL: nothing examined")
        return 1
    for m in failures:
        print("FAIL:", m)
    print("%d failure(s)" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
