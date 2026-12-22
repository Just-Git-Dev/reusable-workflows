"""Who owns a service account's policy, shared by the GCP planners F5-F7 (docs/repos-register.md §5
item 9, ruling 21 "one writer per service-account policy").

The name says who writes the account's IAM policy, so neither side ever has to read the other:
`^[a-z][a-z0-9-]*-deployer$` is the project's (F5 links it, F6 creates and updates it); every other
account in the GCP project belongs to the access-provisioning side (or to Google). That includes
`repo-admin` itself, which fails the suffix rule by name, so no list has to be kept in step.

There is no caller-supplied protected list: the `--protected-service-accounts` flag and the workflows'
`protected_service_accounts` input were removed (owner ruling 2026-10-20; no release had shipped them).
"""

import re

PROJECT_SA_RE = re.compile(r"[a-z][a-z0-9-]*-deployer")     # matched with fullmatch: `$` accepts a trailing newline


def is_project_sa(name):
    """True when `name` is a service account the project (this repo's automation) may manage."""
    return isinstance(name, str) and PROJECT_SA_RE.fullmatch(name) is not None


# `accounts: project-owned` (docs/repos-register.md section 12.3): F6 writes every account it creates with a
# description that starts with these 16 bytes (the last one is a space). `is_project_sa` above does NOT
# change: F5 relies on it to refuse `<d>-run`, and widening it would remove that guard from every register.
PROJECT_OWNED_MARKER = "[project-owned] "


def is_marked(description):
    """True when a live description starts with the marker; False for anything that is not a string."""
    return isinstance(description, str) and description.startswith(PROJECT_OWNED_MARKER)


def is_project_owned_name(name, deployables, testers=()):
    """True for `<d>-run` and `<d>-deployer` of a registered `<d>`, and for `<d>-tester` of a `<d>` in `testers`
    (the services whose entry has `test_signin`, section 13). Only F6 and the validator, only in the mode."""
    if not isinstance(name, str):
        return False
    for suffix, services in (("-run", deployables), ("-deployer", deployables), ("-tester", testers)):
        if name.endswith(suffix) and name[:-len(suffix)] in services:
            return True
    return False
