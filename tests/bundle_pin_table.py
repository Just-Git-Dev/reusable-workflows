"""Shared reader for tests/fixtures/bundle_pin_cases.yaml (docs/deploy-cloud-run.md "Pinning the bundle").

`pod_spec(case, secret)` builds the revision-shaped spec (containers + volumes) a case describes;
deploy/update wrap it as a service's `.spec.template.spec`, rollback uses it as a revision's `.spec`.
"""

from pathlib import Path

import yaml

CASES = yaml.safe_load((Path(__file__).resolve().parent / "fixtures" / "bundle_pin_cases.yaml").read_text())


def pod_spec(case, secret):
    vols = case.get("volumes") or []
    container = {"image": "gar/app@sha256:old",
                 "volumeMounts": [{"name": v["name"], "mountPath": f"/secrets/{v['name']}"}
                                  for v in vols if v["mounted"]]}
    if case.get("env"):
        container["env"] = [{"name": "E", "valueFrom": {"secretKeyRef": {"name": secret, "key": case["env"]}}}]
    return {"containers": [container],
            "volumes": [{"name": v["name"], "secret": {"secretName": secret,
                         "items": [{"key": v["version"], "path": "app.env"}]}} for v in vols]}


def warn_ok(case, out):
    """Every orphan volume is named in a ::warning:: with its --remove-volume fix."""
    return all(f"--remove-volume={n}" in out and "::warning::" in out for n in case.get("warn") or [])
