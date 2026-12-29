#!/usr/bin/env python3
"""Pure planner for the repos-as-code features F1-F4 (docs/repos-register.md, sections 7-8).

    python3 scripts/repos_plan.py --feature <register|create|settings|variables>
                                  --register repos.yaml [--state state.json]

Reads the register and the live-state JSON the workflow fetched, prints the action list (a JSON
array of {feature, repo, action, details}) and exits 0. On any error it prints nothing to stdout,
one `error: <repo|register>: <reason>` line per error to stderr, and exits 1: there is no partial
plan. No network, no clock, no environment. The never-do list is enforced by the vocabulary: this
file has no verb for delete, archive, make-public, or anything outside section 8's tables.

Dependencies: PyYAML; `jsonschema` only for `--feature register` (F1).
"""

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "schemas" / "repos.v1.json"
FEATURES = ("register", "create", "settings", "variables")
MODES = ("report", "enforce")
VISIBILITIES = ("private", "internal")
NAME_RE = re.compile(r"^(?!-)(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}$")   # never `-`-led, never . or ..
ORG_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
SERVICE_RE = re.compile(r"[a-z]([-a-z0-9]{0,61}[a-z0-9])?")
REGION_RE = re.compile(r"[a-z]+-[a-z]+[0-9]")
VAR_RE =re.compile(r"^(?!GITHUB_)[A-Z_][A-Z0-9_]*$")
BOOL_SETTINGS = ("delete_branch_on_merge", "allow_auto_merge", "allow_squash_merge",
                 "allow_merge_commit", "allow_rebase_merge", "has_issues", "has_wiki",
                 "has_projects")
# One key drives both secret scanning and its push protection (a boolean like the others, but
# planned apart: its live state comes from security_and_analysis and its default follows visibility).
SECRET_SCANNING = "secret_scanning"
SECURITY_FIELDS = ("secret_scanning", "secret_scanning_push_protection")
# Keys each feature reads, besides `name`; used only to scope validation (7.2).
FEATURE_KEYS = {
    "create": ("status", "rename_from", "mode", "visibility", "default_branch", "description"),
    "settings": ("mode", "description", "visibility", "default_branch", "settings"),
    "variables": ("mode", "variables"),
}


class PlanError(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


def load_register(path):
    import yaml
    try:
        data = yaml.safe_load(Path(path).read_text())
    except (OSError, yaml.YAMLError) as e:
        raise PlanError([err("register", f"cannot read {path}: {e}")])
    return data


def err(who, reason):
    return f"error: {who}: {reason}"


# ------------------------------------------------------------------ validation

def validate_core(reg):
    """Shape every feature needs: version, org, repos, unique well-formed names."""
    errs = []
    if not isinstance(reg, dict):
        raise PlanError([err("register", "top level must be a mapping")])
    if reg.get("version") != 1 or isinstance(reg.get("version"), bool):
        errs.append(err("register", "version must be 1"))
    if not isinstance(reg.get("org"), str) or not ORG_RE.match(reg["org"]):
        errs.append(err("register", "org must be a GitHub login"))
    repos = reg.get("repos")
    if not isinstance(repos, list):
        errs.append(err("register", "repos must be a list"))
        raise PlanError(errs)
    seen = set()
    for i, r in enumerate(repos):
        if not isinstance(r, dict) or not isinstance(r.get("name"), str) \
                or not NAME_RE.match(r["name"]):
            errs.append(err("register", f"repos[{i}] needs a valid name"))
            continue
        if r["name"] in seen:
            errs.append(err(r["name"], "duplicate repo name"))
        seen.add(r["name"])
    # ruling 21: a deployable belongs to exactly one repo (its `<d>-deployer` / `<d>-run` are derived
    # from the name, so two repos naming `d` would share one identity). Malformed deploys are the
    # schema's business; only well-formed cloud_run names are compared here.
    owners = {}
    for r in repos:
        if not isinstance(r, dict) or not isinstance(r.get("name"), str) \
                or not isinstance(r.get("deploys"), list):
            continue
        for dep in r["deploys"]:
            svc = dep.get("cloud_run") if isinstance(dep, dict) else None
            region = dep.get("region") if isinstance(dep, dict) else None
            # `$` (the schema's pattern, jq's too) accepts a trailing "\n", which would then reach a
            # command line. Other malformed values stay the schema's business; here only the value
            # that the schema lets through but fullmatch refuses.
            if isinstance(svc, str) and re.fullmatch(SERVICE_RE.pattern + r"\n", svc):
                errs.append(err(r["name"], "cloud_run must be a Cloud Run service name"))
            if isinstance(region, str) and re.fullmatch(REGION_RE.pattern + r"\n", region):
                errs.append(err(r["name"], "region must look like europe-west1"))
            if isinstance(svc, str) and svc and r["name"] not in owners.setdefault(svc, []):
                owners[svc].append(r["name"])
    for svc, names in sorted(owners.items()):
        if len(names) > 1:
            errs.append(err(names[1], f"cloud_run {svc} is also deployed by {names[0]}: a deployable "
                                      "belongs to exactly one repo"))
    d = reg.get("defaults")
    if d is not None and not isinstance(d, dict):
        errs.append(err("register", "defaults must be a mapping"))
    if errs:
        raise PlanError(errs)
    return errs


def check_keys(who, node, keys, errs):
    """Validate the listed keys of a repo entry or of `defaults`."""
    if "mode" in keys and "mode" in node and node["mode"] not in MODES:
        errs.append(err(who, "mode must be report or enforce"))
    if "visibility" in keys and "visibility" in node and node["visibility"] not in VISIBILITIES:
        errs.append(err(who, f"visibility {node['visibility']!r} is not allowed "
                             "(private or internal; never public)"))
    if "default_branch" in keys and "default_branch" in node:
        db = node["default_branch"]
        if not isinstance(db, str) or not db or db.startswith("-") or any(c.isspace() for c in db):
            errs.append(err(who, "default_branch must be a non-empty string that does not start "
                                 "with '-' and holds no whitespace"))
    if "description" in keys and "description" in node:
        if not isinstance(node["description"], str) or len(node["description"]) > 350:
            errs.append(err(who, "description must be a string of at most 350 chars"))
    if "status" in keys and "status" in node and node["status"] not in ("new", "existing"):
        errs.append(err(who, "status must be new or existing"))
    if "rename_from" in keys and "rename_from" in node:
        rf = node["rename_from"]
        if not isinstance(rf, str) or not NAME_RE.match(rf):
            errs.append(err(who, "rename_from must be a repo name"))
        elif rf == node.get("name"):
            errs.append(err(who, "rename_from must differ from name"))
    if "settings" in keys and "settings" in node:
        s = node["settings"]
        if not isinstance(s, dict):
            errs.append(err(who, "settings must be a mapping"))
        else:
            for k in BOOL_SETTINGS + (SECRET_SCANNING,):
                if k in s and not isinstance(s[k], bool):
                    errs.append(err(who, f"settings.{k} must be a boolean"))
    if "variables" in keys and "variables" in node:
        v = node["variables"]
        if not isinstance(v, dict):
            errs.append(err(who, "variables must be a mapping"))
        else:
            for k, val in v.items():
                if not isinstance(k, str) or not VAR_RE.match(k):
                    errs.append(err(who, f"variable name {k!r} is not allowed"))
                if not isinstance(val, str):
                    errs.append(err(who, f"variable {k} must be a string value"))


def validate_feature(feature, reg):
    validate_core(reg)
    keys = FEATURE_KEYS[feature]
    errs = []
    check_keys("register", reg.get("defaults") or {}, keys, errs)
    names = {r["name"] for r in reg["repos"]}
    for r in reg["repos"]:
        check_keys(r["name"], r, keys, errs)
        if "rename_from" in keys and r.get("rename_from") in names - {r["name"]}:
            errs.append(err(r["name"], f"rename_from {r['rename_from']} is another entry"))
    if errs:
        raise PlanError(errs)


def schema_error_who(reg, error):
    path = list(error.absolute_path)
    try:
        if len(path) >= 2 and path[0] == "repos":
            return reg["repos"][path[1]]["name"]
        if len(path) >= 2 and path[0] == "service_accounts":
            return reg["service_accounts"][path[1]]["name"]
    except (KeyError, IndexError, TypeError):
        pass
    return "register"


# ------------------------------------------------------------------ accounts: project-owned (§12)

PROJECT_OWNED = "project-owned"
ACCOUNT_RE = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")    # the saName pattern; fullmatch, `$` takes a newline
ACCOUNT_KEYS = ("also_deployed_by", "invokers")              # lists of account names: rules 2-5, 11 and 18; F7 reads them
MODE_ENTRY_KEYS = ACCOUNT_KEYS + ("test_signin",)           # every deploys key that needs the mode: rules 2 and 3
# J10: keys of a service that mean nothing on a cloud_run_job entry (`environment` is refused by the E rules already)
SERVICE_ENTRY_KEYS = ("env_secret", "public", "image_repository", "runtime_service_account")
ENVIRONMENT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")   # the schema's envName; fullmatch
TEAM_SLUG_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")     # a team in `writers`; fullmatch
SUBJECT_LIMIT_BYTES = 127                                   # Google's limit for a workload identity subject
PUBLIC_WORDS = ("allUsers", "allAuthenticatedUsers")
DESCRIPTION_LIMIT_BYTES = 240                               # Google allows 256; the 16-byte marker takes the rest
MARKER = "[project-owned]"                                  # F6 adds the trailing space (repos_protected)


def accounts_mode(reg):
    """True when `defaults.accounts` is exactly the string `project-owned`. Never raises: the fetch steps
    call it before anything is validated, on whatever shape the register has."""
    defaults = reg.get("defaults") if isinstance(reg, dict) else None
    value = defaults.get("accounts") if isinstance(defaults, dict) else None
    return isinstance(value, str) and value == PROJECT_OWNED


def _json(value):
    """The value as JSON for an error line; a value JSON cannot hold (a date as a key) is shown by repr."""
    try:
        return json.dumps(value, default=str)
    except (TypeError, ValueError):
        return repr(value)


def _nbytes(text):
    """Length in UTF-8 bytes; a lone surrogate (a YAML escape can make one) counts as the 3 bytes it would take."""
    return len(text.encode("utf-8", "surrogatepass"))


def _deploy_entries(reg):
    """(repo name, index, entry) of every well-formed deploys entry, in register order; the rest is skipped."""
    repos = reg.get("repos") if isinstance(reg, dict) else None
    for r in repos if isinstance(repos, list) else []:
        if not isinstance(r, dict) or not isinstance(r.get("name"), str) or not isinstance(r.get("deploys"), list):
            continue
        for i, dep in enumerate(r["deploys"]):
            if isinstance(dep, dict):
                yield r["name"], i, dep


def _bad_account_list(value):
    """(False, None) when `value` is a non-empty list of unique account names, else (True, the thing to print).
    The pair keeps "nothing wrong" apart from a bad value that is itself null (`invokers:` left empty, `[null]`)."""
    if not isinstance(value, list) or not value:
        return True, value
    seen = set()
    for item in value:
        if not isinstance(item, str) or not ACCOUNT_RE.fullmatch(item) or item in seen:
            return True, item
        seen.add(item)
    return False, None


def _listed_tester(name):
    return f"{name} is a standard account, derived from test_signin; remove this line"


def _signin_shape(value):
    """(the value is rule 12's object, its repo or None, its environment or None)."""
    if not isinstance(value, dict):
        return False, None, None
    repo, env = value.get("repo"), value.get("environment")
    repo = repo if isinstance(repo, str) and NAME_RE.fullmatch(repo) else None
    env = env if isinstance(env, str) and ENVIRONMENT_RE.fullmatch(env) else None
    return set(value) - {"retire"} == {"repo", "environment"} and repo is not None and env is not None, repo, env


def _subject_error(who, org, repo, env):
    """Rule 16 and E3: the error line when the sign-in subject is over Google's limit, else None."""
    n = _nbytes(f"repo:{org}/{repo}:environment:{env}")
    if n <= SUBJECT_LIMIT_BYTES:
        return None
    return err(who, f"the sign-in subject is {n} bytes, Google allows {SUBJECT_LIMIT_BYTES}: "
                    "shorten the Environment name")


def _is_environment(value):
    return isinstance(value, str) and ENVIRONMENT_RE.fullmatch(value) is not None


def service_environments(reg):
    """{d: (repo, value)} of every cloud_run service, in register order (§14.1): the value of the first entry of
    the service that carries a well-formed `environment`, else `defaults.environment`, else None. A service
    whose entries carry only malformed values resolves to None, never to the default."""
    defaults = reg.get("defaults") if isinstance(reg, dict) else None
    default = defaults.get("environment") if isinstance(defaults, dict) else None
    found = {}
    for who, _i, dep in _deploy_entries(reg):
        d = dep.get("cloud_run")
        if not isinstance(d, str):
            continue
        item = found.setdefault(d, [who, False, None])
        if "environment" in dep:
            item[1] = True
            if item[2] is None and _is_environment(dep["environment"]):
                item[2] = dep["environment"]
    fallback = default if _is_environment(default) else None
    return {d: (who, value if keyed else fallback) for d, (who, keyed, value) in found.items()}


def _environment_errors(reg, entries):
    """Rules E1, E4, E2, E3 (§14.2), in that order, in both layouts."""
    errs = []
    want = "want the name of a GitHub Environment"
    defaults = reg.get("defaults")
    if isinstance(defaults, dict) and "environment" in defaults and not _is_environment(defaults["environment"]):
        errs.append(err("register", f"defaults.environment holds {_json(defaults['environment'])}: {want}"))
    keyed = [(who, i, dep) for who, i, dep in entries if "environment" in dep]
    for who, i, dep in keyed:                                                   # E1
        if not _is_environment(dep["environment"]):
            errs.append(err(who, f"deploys[{i}].environment holds {_json(dep['environment'])}: {want}"))
    for who, i, dep in keyed:                                                   # E4
        if not isinstance(dep.get("cloud_run"), str):
            errs.append(err(who, f"deploys[{i}].environment belongs to a cloud_run entry"))
    first = {}
    for who, i, dep in keyed:                                                   # E2
        d, env = dep.get("cloud_run"), dep["environment"]
        if not isinstance(d, str) or not _is_environment(env):
            continue
        j, other = first.setdefault(d, (i, env))
        if env != other:
            errs.append(err(who, f"deploys[{i}].environment holds {env}, but deploys[{j}] says {other} for the "
                                 f"same service {d}: {d}-deployer signs in from one Environment"))
    org = reg.get("org")
    for who, env in service_environments(reg).values():                         # E3
        if isinstance(org, str) and env is not None:
            line = _subject_error(who, org, who, env)
            if line:
                errs.append(line)
    return errs


def _keys_without_the_mode(reg):
    """Rule 2 over the register, in register order: the repo-level `writers` and the keys of a deploys entry."""
    errs = []
    repos = reg.get("repos")
    for r in repos if isinstance(repos, list) else []:
        if not isinstance(r, dict) or not isinstance(r.get("name"), str):
            continue
        if "writers" in r:
            errs.append(err(r["name"], "writers needs defaults.accounts: project-owned"))
        for who, i, dep in _deploy_entries({"repos": [r]}):
            errs.extend(err(who, f"deploys[{i}].{key} needs defaults.accounts: project-owned")
                        for key in dep if key in MODE_ENTRY_KEYS + ("cloud_run_job",))     # J1 is the last one
    return errs


def _bad_writers(value, org):
    """(False, None) when `value` is a list of unique logins and `<org>/<team-slug>` teams, else (True, the thing
    to print). Two items that differ only in letter case are a repeat."""
    if not isinstance(value, list):
        return True, value
    seen = set()
    for item in value:
        if not isinstance(item, str):
            return True, item
        owner, slash, slug = item.partition("/")
        ok = owner == org and TEAM_SLUG_RE.fullmatch(slug) if slash else ORG_RE.fullmatch(item)
        if not ok or item.lower() in seen:
            return True, item
        seen.add(item.lower())
    return False, None


def _signin_errors(reg, signins):
    """Rules 12-16 over (repo name, index, entry, test_signin value), one rule after the other. Rules 13, 15
    and 16 need `<d>`, so they skip an entry without cloud_run."""
    errs = []
    for who, i, _dep, ts in signins:                                            # rule 12
        if not _signin_shape(ts)[0]:
            errs.append(err(who, f"deploys[{i}].test_signin holds {_json(ts)}: want "
                                 "{repo: <a repo of this org>, environment: <its GitHub Environment>}"))
    services = [(who, i, dep, ts, dep["cloud_run"]) for who, i, dep, ts in signins
                if isinstance(dep.get("cloud_run"), str)]
    for who, i, dep, _ts, d in services:                                        # rule 13
        if dep.get("env_secret") is not True:
            errs.append(err(who, f"deploys[{i}].test_signin needs env_secret: true: the account exists only "
                                 f"to read {d}-env"))
    for who, i, _dep, ts in signins:                                            # rule 14
        if isinstance(ts, dict) and "retire" in ts and ts["retire"] is not True:
            errs.append(err(who, f"deploys[{i}].test_signin.retire must be true (omit the key for a live account)"))
    for who, _i, _dep, _ts, d in services:                                      # rule 15
        n = len(f"{d}-tester")
        if not 6 <= n <= 30:
            errs.append(err(who, f"{d}-tester is {n} characters; a derived account id must be 6-30"))
    org = reg.get("org")
    for who, _i, _dep, ts, _d in services:                                      # rule 16
        _ok, repo, env = _signin_shape(ts)
        if isinstance(org, str) and repo is not None and env is not None:
            line = _subject_error(who, org, repo, env)
            if line:
                errs.append(line)
    return errs


def _job_errors(reg, entries, deployables, sa_names):
    """Rules J2-J12 over the `cloud_run_job` entries, one rule after the other (J1 goes with rule 2)."""
    errs = []
    jobs = [(who, i, dep, dep["cloud_run_job"]) for who, i, dep in entries if "cloud_run_job" in dep]
    named = []                                  # the entries whose Job name passed J2
    for who, i, dep, job in jobs:                                               # J2
        if isinstance(job, str) and SERVICE_RE.fullmatch(job):
            named.append((who, i, dep, job))
        else:
            errs.append(err(who, f"deploys[{i}].cloud_run_job must be a Cloud Run job name"))
    first = {}                                                                  # J3
    for who, _i, _dep, job in named:
        if job in first:
            errs.append(err(who, f"cloud_run_job {job} is also declared by {first[job]}: a Job belongs to exactly "
                                 "one entry"))
        else:
            first[job] = who
    for who, i, dep, _job in jobs:                                              # J4
        runs_as = dep.get("runs_as")
        if not isinstance(runs_as, str) or runs_as not in deployables:
            errs.append(err(who, f"deploys[{i}].runs_as holds {_json(runs_as)}: want the cloud_run name of a service "
                                 "in this register (the Job runs as its <name>-run account)"))
    starters = [(who, i, dep["starter"]) for who, i, dep, _job in jobs if "starter" in dep]
    for who, i, starter in starters:                                            # J5
        if not isinstance(starter, dict) or set(starter) - {"attached_by", "overrides"}:
            errs.append(err(who, f"deploys[{i}].starter holds {_json(starter)}: want {{attached_by: [...]}} and "
                                 "optionally overrides: true"))
    starters = [s for s in starters if isinstance(s[2], dict)]
    for who, i, starter in starters:                                            # J6
        if "overrides" in starter and starter["overrides"] is not True:
            errs.append(err(who, f"deploys[{i}].starter.overrides must be true (a plain start omits the key)"))
    attached = []
    for who, i, starter in starters:                                            # J7
        broken, bad = _bad_account_list(starter.get("attached_by"))
        if broken:
            errs.append(err(who, f"deploys[{i}].starter.attached_by holds {_json(bad)}: want a non-empty list of "
                                 "unique short service account names"))
        else:
            attached.extend((who, i, name) for name in starter["attached_by"])
    for who, i, name in attached:                                               # J8
        if name == "repo-admin" or name.endswith(("-deployer", "-tester", "-invoker")):
            errs.append(err(who, f"deploys[{i}].starter.attached_by holds {name}: name a <d>-run account of this "
                                 "register or a shared account the access-provisioning side declares"))
        elif name.endswith("-run") and name not in sa_names:
            errs.append(err(who, f"deploys[{i}].starter.attached_by holds {name}, which is not in service_accounts"))
    for who, i, dep, job in named:                                              # J9
        n = len(f"{job}-invoker")
        if "starter" in dep and not 6 <= n <= 30:
            errs.append(err(who, f"deploys[{i}].cloud_run_job {job}: the starter account {job}-invoker is {n} chars, "
                                 "must be 6-30"))
    for who, i, dep in entries:                                                 # J9
        if "cloud_run" in dep:
            errs.extend(err(who, f"deploys[{i}].{key} belongs to a cloud_run_job entry")
                        for key in dep if key in ("runs_as", "starter"))
    for who, i, dep, job in jobs:
        # the account keys and `test_signin` are rule 3's; the schema, which would refuse these, is not run by F6
        errs.extend(err(who, f"deploys[{i}].{key} belongs to a cloud_run entry")            # J10
                    for key in dep if key in SERVICE_ENTRY_KEYS)
        if "gke" in dep:                                                                    # J11
            errs.append(err(who, f"deploys[{i}].gke belongs to a gke entry"))
        region = dep.get("region")                                                          # J12
        if not isinstance(region, str) or not region:
            errs.append(err(who, f"deploys[{i}].cloud_run_job {job} needs region"))
        elif not REGION_RE.fullmatch(region):                       # it reaches gcloud as an argument
            errs.append(err(who, f"deploys[{i}].region must look like europe-west1"))
    return errs


def validate_accounts_mode(reg):
    """Rules 1-20 of docs/repos-register.md section 12.2, the Job rules J1-J12 and E1-E4 of section 14.2. Raises PlanError listing every broken rule, in the
    table's order and, within a rule, in register order. A part with the wrong shape is skipped here."""
    if not isinstance(reg, dict):
        return
    defaults = reg.get("defaults")
    errs = []
    rule1 = isinstance(defaults, dict) and "accounts" in defaults and not accounts_mode(reg)
    if rule1:
        errs.append(err("register", "defaults.accounts must be project-owned (omit the key for the default layout)"))
    on = accounts_mode(reg)
    entries = list(_deploy_entries(reg))
    if not on and not rule1:                                                    # rule 2
        errs.extend(_keys_without_the_mode(reg))
    errs.extend(_environment_errors(reg, entries))                              # E1-E4, in both layouts
    if not on:
        if errs:
            raise PlanError(errs)
        return
    sas = reg.get("service_accounts")
    sas = [s for s in sas if isinstance(s, dict) and isinstance(s.get("name"), str)] if isinstance(sas, list) else []
    sa_names = {s["name"] for s in sas}
    keyed = [(who, i, dep, [k for k in dep if k in ACCOUNT_KEYS]) for who, i, dep in entries]
    for who, i, dep in entries:                                                 # rule 3
        if not isinstance(dep.get("cloud_run"), str):
            errs.extend(err(who, f"deploys[{i}].{k} belongs to a cloud_run entry") for k in dep if k in MODE_ENTRY_KEYS)
    passed = set()                                                              # rule 4
    for who, i, dep, keys in keyed:
        for k in keys:
            broken, bad = _bad_account_list(dep[k])
            if not broken:
                passed.add((who, i, k))
                continue
            text = f"deploys[{i}].{k} holds {_json(bad)}: want a non-empty list of unique short service account names"
            if isinstance(bad, str) and bad in PUBLIC_WORDS:
                text += " (public: true is the only way to let anyone call a service)"
            errs.append(err(who, text))
    for who, i, dep, keys in keyed:                                             # rule 5
        if (who, i, "also_deployed_by") in passed:
            for name in dep["also_deployed_by"]:
                if name == "repo-admin" or name.endswith(("-run", "-deployer")):
                    errs.append(err(who, f"deploys[{i}].also_deployed_by holds {name}: name only a shared "
                                         "deploy account the access-provisioning side declares"))
    for who, i, dep, keys in keyed:                                             # rule 6
        if dep.get("public") is True and "invokers" in dep:
            errs.append(err(who, f"deploys[{i}] has both public: true and invokers: anyone may already "
                                 "call a public service, drop one"))
    deployables = []
    for _who, _i, dep in entries:
        d = dep.get("cloud_run")
        if isinstance(d, str) and d not in deployables:
            deployables.append(d)
    for d in deployables:                                                       # rule 7
        for suffix in ("run", "deployer"):
            if f"{d}-{suffix}" not in sa_names:
                errs.append(err(f"{d}-{suffix}", "missing from service_accounts: in accounts: project-owned the "
                                                 "register declares <d>-run and <d>-deployer for every cloud_run"))
    owned = {f"{d}-{suffix}" for d in deployables for suffix in ("run", "deployer")}
    signins = [(who, i, dep, dep["test_signin"]) for who, i, dep in entries if "test_signin" in dep]
    owned |= {f"{dep['cloud_run']}-tester" for _who, _i, dep, _ts in signins if isinstance(dep.get("cloud_run"), str)}
    for s in sas:                                                               # rule 8
        if s["name"] not in owned:
            errs.append(err(s["name"], "not the runtime or deploy account of a cloud_run in the register"))
    for s in sas:                                                               # rule 9
        desc = s.get("description")
        if isinstance(desc, str) and _nbytes(desc) > DESCRIPTION_LIMIT_BYTES:
            errs.append(err(s["name"], f"description is {_nbytes(desc)} bytes, the limit is "
                                       f"{DESCRIPTION_LIMIT_BYTES} in accounts: project-owned (Google allows 256 "
                                       "and the marker takes 16)"))
    for s in sas:                                                               # rule 10
        desc = s.get("description")
        if isinstance(desc, str) and desc.startswith(MARKER):
            errs.append(err(s["name"], "description must not start with [project-owned]: F6 adds the marker"))
    for who, i, dep, keys in keyed:                                             # rule 11
        if (who, i, "invokers") in passed:
            for name in dep["invokers"]:
                if name.endswith(("-run", "-deployer")) and name not in sa_names:
                    errs.append(err(who, f"deploys[{i}].invokers holds {name}, which is not in service_accounts"))
    errs.extend(_signin_errors(reg, signins))                                   # rules 12-16
    for s in sas:                                                               # rule 17
        if s["name"].endswith("-tester"):
            errs.append(err(s["name"], _listed_tester(s["name"])))
    repos = reg.get("repos")
    for r in repos if isinstance(repos, list) else []:
        gcp = r.get("gcp") if isinstance(r, dict) and isinstance(r.get("name"), str) else None
        listed = gcp.get("service_accounts") if isinstance(gcp, dict) else None
        for name in listed if isinstance(listed, list) else []:
            if isinstance(name, str) and name.endswith("-tester"):
                errs.append(err(r["name"], _listed_tester(name)))
    starters = {f"{dep['cloud_run_job']}-invoker" for _who, _i, dep in entries   # this register's own, not any -invoker
                if isinstance(dep.get("cloud_run_job"), str)}
    for who, i, dep, keys in keyed:                                             # rule 18
        for k in keys:
            if (who, i, k) in passed:
                for name in dep[k]:
                    if name.endswith("-tester"):
                        errs.append(err(who, f"deploys[{i}].{k} holds {name}: a test sign-in account reads one "
                                             "secret and nothing else"))
                    elif name in starters:
                        errs.append(err(who, f"deploys[{i}].{k} holds {name}: a starter account starts one Cloud Run "
                                             "job and nothing else"))
    first = {}                                                                  # rule 19
    for who, i, dep, _ts in signins:
        d = dep.get("cloud_run")
        if not isinstance(d, str):
            continue
        if d in first:
            errs.append(err(who, f"deploys[{i}].test_signin is a second one for {d}, which deploys[{first[d]}] "
                                 "already has: keep the key on one entry"))
        else:
            first[d] = i
    for r in repos if isinstance(repos, list) else []:                          # rule 20
        if isinstance(r, dict) and isinstance(r.get("name"), str) and "writers" in r:
            broken, bad = _bad_writers(r["writers"], reg.get("org"))
            if broken:
                errs.append(err(r["name"], f"writers holds {_json(bad)}: want a list of unique GitHub logins and "
                                           "<org>/<team-slug> teams"))
    errs.extend(_job_errors(reg, entries, deployables, sa_names))               # J2-J12
    if errs:
        raise PlanError(errs)


def validate_register_feature(reg):
    """F1: the whole file against the JSON schema, plus cross-entry rules."""
    import jsonschema
    schema = json.loads(SCHEMA.read_text())
    errs = []
    # F8: `env_secret` opts a Cloud Run entry in to the secret `<cloud_run>-env`. The name is derived,
    # never chosen, so the only accepted value is `true`. Checked ahead of the schema because a
    # oneOf failure would not name the key.
    repos = reg.get("repos") if isinstance(reg, dict) else None
    for r in repos if isinstance(repos, list) else []:
        deploys = r.get("deploys") if isinstance(r, dict) else None
        for i, dep in enumerate(deploys if isinstance(deploys, list) else []):
            # F7: `public: true` asks for allUsers roles/run.invoker; private is the key's absence
            for key, why in (("env_secret", "the secret name `<cloud_run>-env` is derived, never chosen"),
                             ("public", "a private service omits the key")):
                if isinstance(dep, dict) and key in dep and dep[key] is not True:
                    errs.append(err(r["name"] if isinstance(r.get("name"), str) else "register",
                                    f"deploys[{i}].{key} must be true ({why})"))
    if errs:
        raise PlanError(errs)
    validate_accounts_mode(reg)         # before the schema, so an error names the key (§12.2)
    for e in sorted(jsonschema.Draft202012Validator(schema).iter_errors(reg),
                    key=lambda e: [str(p) for p in e.absolute_path]):
        where = ".".join(str(p) for p in e.absolute_path) or "(top level)"
        errs.append(err(schema_error_who(reg, e), f"{where}: {e.message}"))
    if errs:
        raise PlanError(errs)
    names = [r["name"] for r in reg["repos"]]
    for n in sorted({n for n in names if names.count(n) > 1}):
        errs.append(err(n, "duplicate repo name"))
    for r in reg["repos"]:
        rf = r.get("rename_from")
        if rf is not None and (rf == r["name"] or rf in names):
            errs.append(err(r["name"], f"rename_from {rf} must differ from every repo name"))
    sa_names = [s["name"] for s in reg.get("service_accounts") or []]
    for n in sorted({n for n in sa_names if sa_names.count(n) > 1}):
        errs.append(err(n, "duplicate service account name"))
    if errs:
        raise PlanError(errs)


# ------------------------------------------------------------------ planning

def action(feature, repo, verb, details=None):
    return {"feature": feature, "repo": repo, "action": verb, "details": details or {}}


def effective(reg, repo, key):
    if key in repo:
        return repo[key]
    return (reg.get("defaults") or {}).get(key)


def mode_of(reg, repo):
    return effective(reg, repo, "mode") or "report"


def write_or_drift(mode, feature, name, verb, details):
    if mode == "enforce":
        return action(feature, name, verb, details)
    return action(feature, name, "drift", dict({"would": verb}, **details))


def live_repo(state, name):
    r = (state.get("repos") or {}).get(name) or {}
    return r if r.get("exists") else None


def plan_register(reg, _state):
    return [action("register", r["name"], "in-sync") for r in reg["repos"]]


def plan_create(reg, state):
    out = []
    errs = []
    for r in reg["repos"]:
        name, mode = r["name"], mode_of(reg, r)
        old = r.get("rename_from")
        here = live_repo(state, name) is not None
        if old is not None:
            there = live_repo(state, old) is not None
            if there and here:
                errs.append(err(name, f"both {old} and {name} exist; rename refused"))
                continue
            if there:
                out.append(write_or_drift(mode, "create", name, "rename-repo",
                                          {"from": old, "to": name}))
                continue
            if here:
                out.append(action("create", name, "skip", {"reason": "rename already done"}))
                continue
        if r.get("status") == "new":
            if here:
                out.append(action("create", name, "skip", {"reason": "exists"}))
            else:
                out.append(write_or_drift(mode, "create", name, "create-repo", {
                    "visibility": effective(reg, r, "visibility") or "private",
                    "default_branch": effective(reg, r, "default_branch") or "main",
                    "description": r.get("description")}))
        elif here:
            out.append(action("create", name, "in-sync"))
        else:
            out.append(action("create", name, "skip",
                              {"reason": "missing, but status is not new"}))
    if errs:
        raise PlanError(errs)
    return out


def plan_secret_scanning(name, live, want_s):
    """None when in sync or no opinion; an `unsupported` action when the live state cannot be read;
    else {"from": bool, "to": bool}. Absent key: want on for a live public repo, no opinion otherwise."""
    if SECRET_SCANNING in want_s:
        want = want_s[SECRET_SCANNING]
    elif live.get("visibility") == "public":
        want = True
    else:
        return None
    sec = live.get("security")
    got = [sec.get(f) if isinstance(sec, dict) else None for f in SECURITY_FIELDS]
    if any(g not in ("enabled", "disabled") for g in got):
        return action("settings", name, "unsupported", {
            "key": SECRET_SCANNING,
            "reason": "cannot-verify: the live repo did not return security_and_analysis"})
    # want on: both must be enabled; want off: neither may be enabled
    frm = all(g == "enabled" for g in got) if want else any(g == "enabled" for g in got)
    return None if frm == want else {"from": frm, "to": want}


def plan_settings(reg, state):
    out = []
    for r in reg["repos"]:
        name, mode = r["name"], mode_of(reg, r)
        live = live_repo(state, name)
        if live is None:
            out.append(action("settings", name, "skip", {"reason": "repo does not exist"}))
            continue
        diffs = []
        for field in ("description", "visibility", "default_branch"):
            want = effective(reg, r, field)
            if want is not None and live.get(field) != want:
                diffs.append((field, live.get(field), want))
        want_s = dict((reg.get("defaults") or {}).get("settings") or {})
        want_s.update(r.get("settings") or {})
        live_s = live.get("settings") or {}
        for k in BOOL_SETTINGS:
            if k in want_s and live_s.get(k) != want_s[k]:
                diffs.append((k, live_s.get(k), want_s[k]))
        ss = plan_secret_scanning(name, live, want_s)
        if ss is not None and "action" in ss:
            out.append(ss)
        elif ss is not None:
            diffs.append((SECRET_SCANNING, ss["from"], ss["to"]))
        if not diffs and ss is None:
            out.append(action("settings", name, "in-sync"))
        for field, frm, to in diffs:
            if field == "visibility":
                # never written, in either direction and in either mode (a public -> private flip
                # cannot be undone): always a reported difference for a human to act on
                out.append(action("settings", name, "drift", {
                    "would": "update-repo", "field": field, "from": frm, "to": to}))
                continue
            out.append(write_or_drift(mode, "settings", name, "update-repo",
                                      {"field": field, "from": frm, "to": to}))
    return out


def plan_variables(reg, state):
    out = []
    for r in reg["repos"]:
        name, mode = r["name"], mode_of(reg, r)
        live = live_repo(state, name)
        if live is None:
            out.append(action("variables", name, "skip", {"reason": "repo does not exist"}))
            continue
        live_v = live.get("variables") or {}
        diffs = [(k, live_v.get(k), v) for k, v in (r.get("variables") or {}).items()
                 if live_v.get(k) != v]
        if not diffs:
            out.append(action("variables", name, "in-sync"))
        for k, frm, to in diffs:
            out.append(write_or_drift(mode, "variables", name, "set-variable",
                                      {"name": k, "from": frm, "to": to}))
    return out


PLANNERS = {"register": plan_register, "create": plan_create,
            "settings": plan_settings, "variables": plan_variables}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--feature")
    ap.add_argument("--register", required=True)
    ap.add_argument("--state")
    # two options for the shell steps of the mode `accounts: project-owned` (docs/repos-register.md 12.2); they
    # replace inline `python3 -c`, which would put the caller's checkout on sys.path
    ap.add_argument("--accounts-mode", action="store_true",
                    help="print project-owned or an empty line; exit 0 whatever the register is")
    ap.add_argument("--owned-names", action="store_true",
                    help='print {"names": [...]} in the mode, {} without it (the second check before writing)')
    args = ap.parse_args(argv)
    if args.accounts_mode:
        try:
            on = accounts_mode(load_register(args.register))
        except Exception:                                       # unreadable counts as "without the key"
            on = False
        print(PROJECT_OWNED if on else "")
        return 0
    if args.owned_names:
        try:
            reg = load_register(args.register)
            owned = {}
            if accounts_mode(reg):
                validate_core(reg)
                validate_accounts_mode(reg)
                names = {f"{d}-{s}" for _, _, dep in _deploy_entries(reg)
                         for d in [dep.get("cloud_run")] if isinstance(d, str) for s in ("run", "deployer")}
                import repos_derive                             # here: repos_derive imports this file
                names |= {t["name"] for t in repos_derive.derive(reg) if not t["retired"]}
                names |= {s["name"] for s in repos_derive.derive_starters(reg)}
                owned = {"names": sorted(names)}
        except PlanError as e:
            for line in e.errors:
                print(line, file=sys.stderr)
            return 1
        print(json.dumps(owned))
        return 0
    if not args.feature:
        ap.error("the following arguments are required: --feature")
    try:
        if args.feature not in FEATURES:
            raise PlanError([err("register", f"unknown feature {args.feature!r}")])
        reg = load_register(args.register)
        if args.feature == "register":
            validate_core(reg)
            validate_register_feature(reg)
            state = {}
        else:
            validate_feature(args.feature, reg)
            if not args.state:
                raise PlanError([err("register", "--state is required for this feature")])
            try:
                state = json.loads(Path(args.state).read_text())
            except (OSError, ValueError) as e:
                raise PlanError([err("register", f"cannot read state {args.state}: {e}")])
            if not isinstance(state, dict):
                raise PlanError([err("register", "state must be a JSON object")])
        plan = PLANNERS[args.feature](reg, state)
    except PlanError as e:
        for line in e.errors:
            print(line, file=sys.stderr)
        return 1
    print(json.dumps(plan, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
