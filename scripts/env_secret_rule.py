#!/usr/bin/env python3
"""The one "secret-looking plain-env entry" rule (docs/deploy-env-lint.md rule 7).

Imported by scripts/deploy_env_lint.py (PR time) and by the "Render env file" step of
deploy-cloud-run.yml and cloud-run-update.yml (deploy time), each at the same WORKFLOW_VERSION,
so a key that passes the PR lint is never refused at deploy for this rule. Keep the rule HERE;
tests/fixtures/env_secret_cases.yaml is the shared verdict table all three consumers are tested
against.

An entry is secret-looking when any of these holds:
  - its key, upper-cased, contains PASSWORD, SECRET or TOKEN;
  - its key is a connection-string key (REDIS_URL, DATABASE_URL, DB_URL, any *_DSN);
  - its value contains a URL with userinfo (scheme://user@... or scheme://user:pass@...).
A key ending in _URL is NOT by itself secret-looking (APP_BASE_URL: https://app.example.com).

Callers report key NAMES only, never values.
"""

import re

SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN")
CONN_STRING = re.compile(r"^(REDIS_URL|DATABASE_URL|DB_URL|.*_DSN)$")
# userinfo = everything between "://" and "@" with no "/", "?", "#" or whitespace in between,
# so "https://api.example.com/v1?to=a@b" (an @ in the query) is not userinfo.
URL_USERINFO = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://[^/?#\s@]+@")


def is_conn_string_key(key):
    return bool(CONN_STRING.match(str(key)))


def is_secret_looking(key, value):
    k = str(key)
    if SECRET_NAME.search(k.upper()) or is_conn_string_key(k):
        return True
    return bool(URL_USERINFO.search("" if value is None else str(value)))


def secret_looking_keys(env):
    """Sorted key names of the secret-looking entries of a flat {key: value} map."""
    return sorted(str(k) for k, v in env.items() if is_secret_looking(k, v))
