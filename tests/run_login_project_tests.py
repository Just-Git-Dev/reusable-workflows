#!/usr/bin/env python3
"""Assert that a GCP login which exports project variables names the project itself.

Why this exists: `google-github-actions/auth` (v3.0.0) writes GCP_PROJECT, GCLOUD_PROJECT,
GOOGLE_CLOUD_PROJECT, CLOUDSDK_PROJECT and CLOUDSDK_CORE_PROJECT to GITHUB_ENV unless
`export_environment_variables: false`. Without a `project_id` input the value comes from the
login account's email. A GITHUB_ENV value beats a job-level `env:` for every later step (only a
step-level `env:` beats it), so a workflow that sets GCP_PROJECT at job level and logs in without
`project_id` acts on the login account's project, not on the project the caller named, whenever
the two differ. Some of these workflows delete things. Nothing fails; the wrong project is used.

A login is flagged when ALL of these hold:
  - it exports its variables (no literal `export_environment_variables: false`),
  - a later step of the same job reads one of the five names (`$NAME`, `${NAME}`, `${{ env.NAME }}`)
    where the name comes from the job- or workflow-level `env:` and is not re-set in that step's
    own `env:`,
  - and its `project_id` is missing, or is not the value the job-level `env:` gives that name.

Composite actions are examined (and their logins counted) too, but a composite has no job- or
workflow-level env of its own to be shadowed, so none is flagged there.

Usage:  python3 tests/run_login_project_tests.py
"""

import re
import sys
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


def reads(step, name):
    """True when the step's own script or inputs read `name` from the environment."""
    text = " ".join(
        str(x)
        for x in (
            step.get("run", ""),
            step.get("if", ""),
            *((step.get("with") or {}).values()),
        )
    )
    return re.search(r"\$\{?%s\b|env\.%s\b" % (name, name), text) is not None


def check_steps(steps, env_scope, label):
    """-> (logins_examined, [failure messages]). env_scope: names -> value, job over workflow."""
    logins, fails = 0, []
    for i, step in enumerate(steps):
        if not str(step.get("uses", "")).startswith(AUTH_USES):
            continue
        logins += 1
        if not exports_vars(step):
            continue
        sname = step.get("name", "#%d" % i)
        project_id = (step.get("with") or {}).get("project_id")
        readers = {}  # name -> (want, [reading step names])
        for later in steps[i + 1:]:
            lenv = later.get("env") or {}
            for name, want in env_scope.items():
                if name in lenv or not reads(later, name):
                    continue
                readers.setdefault(name, (want, []))[1].append(later.get("name", "?"))
        for name, (want, who) in readers.items():
            if project_id is None:
                why = "has no project_id"
            elif norm(project_id) != norm(want):
                why = "project_id %r differs from %s %r" % (norm(project_id), name, norm(want))
            else:
                continue
            fails.append(
                "%s: login '%s' %s, but %d later step(s) read %s (%s)"
                % (label, sname, why, len(who), name, "; ".join(who[:3]))
            )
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


def check_action(doc, label):
    steps = ((doc.get("runs") or {}).get("steps")) or []
    return check_steps(steps, {}, label)[0], []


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
    ("step-level re-set passes", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        env: {GCP_PROJECT: "${{ inputs.p }}"}
        run: gcloud foo --project="$GCP_PROJECT"
""", 0),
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
    ("no later reader passes", """
jobs:
  j:
    env: {GCP_PROJECT: "${{ inputs.p }}"}
    steps:
      - name: login
        uses: google-github-actions/auth@abc
      - name: use
        run: echo hi
""", 0),
]


def self_tests():
    checks, bad = 0, []
    for name, text, want in CASES:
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
        n, f = check_action(load(p.read_text()), "actions/%s" % p.parent.name)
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
