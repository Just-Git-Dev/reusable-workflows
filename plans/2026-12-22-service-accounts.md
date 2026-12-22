# Service accounts declared in the project register: plan (2026-12-22, revision 2)

Status: DRAFT, revised after the first critic pass. Nothing here is built. No source, test or CI
file was changed.

**Controlling documents, in this order.** (1) The owner's rulings of 2026-12-22 in
[docs/plans/2026-12-22-service-accounts.md](../docs/plans/2026-12-22-service-accounts.md): core
principle, answers 1 to 6, long-term vision. (2) Google's and GitHub's documented behaviour, as
collected on 2026-12-22 (no live test was run). (3) The code as it is today. Where (1) asks for
something that (2) or (3) says cannot work, section 2 says so and section 15 lists an open point.
No answer is re-opened or quietly changed.

**Words used.** RW = this repo. ENGINE = the public provisioning-engine repo (paths start `ENGINE:`).
ACCESS = the private access-config repo that pins the engine (paths start `ACCESS:`). "The mode" =
`defaults.accounts: project-owned` ([repos-register.md §12](../docs/repos-register.md#12-the-opt-in-mode-accounts-project-owned)).
"Root repo" = a project's own repo that holds the register and runs as `repo-admin`. Consumers are
named consumer A to D only; consumer A waits for the test sign-in account.

**Evidence marks.** VERIFIED = read in source on 2026-12-22, with path:line. DOC = stated by Google's
or GitHub's documentation, not tested live. REPORTED = told to me by the coordinator from consumer
A's main branch; I did not read that repo. INFERRED = follows from the others. NOT VERIFIED = could
not be checked; the plan names the check.

## 1. Decision summary (one screen)

1. **One function derives every standard account.** A new pure module `scripts/repos_derive.py` turns
   the register into a list of accounts, each with its sign-in rule and its grants. F5, F6, F7, F8,
   their second checks (`owned.json`), the weekly report and the generated file all read that list.
2. **The first new standard kind ships alone (phase 1, minor).** On a `cloud_run: <d>` entry,
   `test_signin: {repo, environment}` derives the account `<d>-tester`. Only jobs of that one repo in
   that one GitHub Environment may sign in as it, and it reads the one secret `<d>-env`. The repo is
   named, because consumer A's test workflow runs in its root repo (REPORTED). No new permission, no
   engine change. Switching it off is a register line (`retire: true`), not a hope.
3. **The generated file `repos.resolved.yaml` (phase 2) is a consistency check and a review aid.** It
   is not a gate by itself: where the root repo's main branch is unprotected, whoever can push there
   can push the register and the file together (section 7, open point 8).
4. **The deployer's sign-in is narrowed before the major (phase 3, minor)**, so that the major
   (phase 4) can both make "never a whole repo" a rule and still show a dry run with no change.
5. **Hand-listing a standard account becomes an error in the major (phase 4).**
6. **Google checks repo + Environment; GitHub checks the branch.** The sign-in link carries only the
   subject, the repo and the org (VERIFIED `ENGINE:engine/providers/gcp.py:568`). Making Google check
   the branch and the workflow file needs a second provider: open point 3.
7. **Expiry is put on the sign-in to a custom account, and on each grant where Google honours it
   (phase 7).** That keeps "stops working by itself" on every resource type for accounts signed in
   to from GitHub. For an account a service runs as it cannot be kept: open point 7.
8. **The engine learns conditions in two fixed forms (phase 5):** an expiry on a person's grant, and
   a secret-name limit on a project-wide role. Free-form condition text stays human-managed.
9. **People: group only, 90 days, renewed by a dated line.** The group's existence is NOT VERIFIED.
10. **Cross-project: the known project-wide registry reader is narrowed to one repository (phase 6)**
    with a key the engine already has. No engine change; it can run today.
11. **`repo-admin` needs no new permission in any phase** (VERIFIED against its 14 permissions,
    `ACCESS:bootstrap/roles/org/repoAdmin.yaml`). It already holds one that is too wide: it can set the
    policy of any secret in its project and nobody reads those policies (section 14.4, open point 9).
12. **Plan choices that are mine** (say no to change them): the suffix `-tester`; the key names; a
    review date at most 90 days ahead; the file name `<register name>.resolved.yaml`.

Nine open points are in section 15, in the order they block work. **None blocks phase 1.**

## 2. What cannot be built as the notes say

| # | The notes say | What stops it | Evidence | Where it goes |
|---|---|---|---|---|
| C1 | Answer 4: every sign-in is limited to repo + branch + Environment, plus the workflow file | A sign-in member matches one attribute. The link maps only `google.subject`, `attribute.repository`, `attribute.repository_owner`. With an Environment, GitHub's default subject carries the Environment instead of the branch | VERIFIED `ENGINE:engine/providers/gcp.py:568`; DOC | Repo + Environment by Google, branch by GitHub (section 6). The rest: open point 3 |
| C2 | Answer 4: every project-wide grant carries a condition limiting it to named resources | A name condition never matches Cloud Run, Artifact Registry, Pub/Sub, Tasks, Scheduler, Monitoring, Trace or service accounts: the grant would give nothing. Log entries cannot be named either | DOC | Works for secrets (section 13). The rest: open point 4 |
| C3 | Answer 4: every grant of a custom account carries an expiry condition | Pub/Sub topics and subscriptions and Tasks queues take no condition; Artifact Registry is treated as not supported | DOC | Expiry on the sign-in covers them (section 9). Accounts nobody signs in to: open point 7 |
| C4 | Answer 3: a switch only after a dry run with zero changes | Hand-written descriptions cannot be derived; and a service without `env_secret: true` has no secret today | VERIFIED ([repos-service-accounts.md](../docs/repos-service-accounts.md), [repos-secrets.md](../docs/repos-secrets.md)) | Open points 1 and 2 |
| C5 | Answer 3: `{cloud_run: api}` alone gives deployer, runtime account and secret | Answer 4 needs the name of an Environment, which no service name implies | the two answers | A register-wide `defaults.environment`, so the entry alone still suffices (section 5) |
| C6 | Answer 6: unverified whether an expiry works on a grant on a service account | Accounts and groups are on Google's list. Not documented: a condition on a `principal://` member | DOC | People: buildable. Sign-in expiry: live proof P-live-1 first |
| C7 | Answer 1: a project-wide need of a register account is declared in the access config | The engine has no key for it and its audit fails any project role on such an account | VERIFIED `ENGINE:engine/providers/gcp.py:2448-2449` | Not built: no account needs one today. The first need gets its own engine change (same stance as ACCESS ADR-010, amendment 2026-12-16) |
| C8 | Answer 3a: a change in access appears as a diff in the pull request | True, but nothing forces a pull request where main is unprotected | ACCESS ADR-013 item 4 (free plan, private repo); [repos-register.md §11](../docs/repos-register.md#11-branch-protection--not-supported-yet) | Section 7 says what the file is; open point 8 |

## 3. Why things are the way they are, and what this plan does with each

| Existing rule or mechanism | Why it exists | This plan |
|---|---|---|
| In the mode the register lists `<d>-run` and `<d>-deployer` with descriptions (rules 7, 8; v8.2.0) | Every account says what it is for and who owns it | **Supersede** in phase 4 (answer 3). The reason stands: open point 1 |
| F5 links the whole repo (VERIFIED `scripts/repos_wif_plan.py:140-142`) | The first form built | **Supersede** in phases 3 and 4 (answer 4). Until then any branch of a service repo can sign in as its deployer and read `<d>-env` |
| F5 "never removes a binding" ([repos-wif-link.md](../docs/repos-wif-link.md)) | A wrong removal locks a repo out | **Supersede narrowly**: a `prune` input like F8's (phase 3), and removal of a tester's own retired or replaced sign-in line (phase 1) |
| F8 removes only with `prune: true`; env-up always passes `prune: false` (VERIFIED `repos-secrets.yml:295`, `env-up.yml:351`) | No-prune-by-default | **Supersede narrowly** for a tester marked `retire: true` (section 6) |
| F5, F7, F8 refuse a policy that carries a condition (VERIFIED `repos-wif-link.yml:203-205`, `repos-deploy-scope.yml:195-200`, `repos-secrets.yml:214-216`) | A conditional line would read as held while access is refused | **Supersede** in phase 7; closes `TODO.md:"IAM conditions"` |
| The engine writes only unconditional bindings (VERIFIED `ENGINE:engine/providers/gcp.py:540, 625, 1392, 1679, 1683`) | Simplicity; ACCESS decision 2026-11-14 rules "engine to support conditions" | **Reuse** that ruling (phase 5) |
| `wif_subjects` = repo + Environment by subject (VERIFIED `ENGINE:engine/providers/gcp.py:587-597`) | A pull-request branch must not use a powerful account | **Reuse** the same member form in F5 |
| ADR-012: the fleet's write identities use a second pool whose member is `attribute.workflow_ref` (repo, file, branch); the first provider's mapping is never edited | A mapping change reaches every workflow | **Reuse** as option C of open point 3 |
| Hard deny: no role carries account delete, undelete or disable, nor any pool or provider permission (ACCESS ADR-010, 2026-10-20) | A provider update can widen trust | **Keep** |
| ADR-008: `principals:` accepts `user:` or `group:` | One person needed logs | **Supersede** (answer 6): group only, with expiry |
| `foreign_members` may carry project-wide `roles` | Older than the repository form | **Supersede** by a config test (answer 5) |
| One source per cross-project grant: a member both hand-written and derived stops the run (VERIFIED `ENGINE:engine/providers/gcp.py:1406-1409`) | Two sources drift apart | **Keep**; section 12's order follows it |
| The engine's secret audit is skipped in the mode (VERIFIED `ENGINE:engine/providers/gcp.py:2553-2562`) | Its expected policy came from `deployed_by`, which the mode has not | **Supersede** in phase 5: a different, list-based audit (section 14.4) |
| env-up's doctor runs before F9 (VERIFIED `env-up.yml:278-280`) and names no Environment, because a job that names a missing one makes GitHub create it with no branch rule (`env-up.yml:156`) | Fail early, create nothing by accident | **Keep**; the new check goes in the verdict |
| F6 reports `unregistered-account`; the weekly `report_only` run of F5-F8 | A leftover must be noticed | **Reuse** |
| `bootstrap-pubsub` is the one writer of topic and subscription policies | One writer per policy | **Reuse**: a custom account gets a topic grant there |

## 4. The walk: empty project to running service to release

Every step is safe to run again: a second run finds everything in place and writes nothing.

**What the owner provides, once per project**

1. A GCP project with billing, a GitHub org with the automation App installed, and a decision on who
   may push to the root repo (that list is the real gate on `repo-admin`, section 14.4).
2. The access config with `accounts: project-owned`, merged; then the provisioning run (dry run, read,
   apply). It creates `repo-admin` (sign-in only from the `repo-admin` Environment of the root repo),
   the sign-in pool and provider, and the shared job accounts.
3. Any GitHub Environment in a repo that the register does not list, made by hand with a branch or
   tag rule (today: `repo-admin`; with phase 1: the test Environment of the root repo), and in it
   every secret its jobs read: an Environment secret kept only elsewhere reads as empty there.
4. Phase 5 onwards: the people group (section 11).
5. The secret values, pasted into the GitHub Environment after step 7.

**What the automation does, in order** (env-up runs steps 7 to 12 in one call)

6. A change of the register: F1 validates it and, when asked, compares the resolved file (phase 2).
7. F9 creates the Environments and branch or tag rules of the repos the register lists.
8. F6 creates every derived account (`<d>-run`, `<d>-deployer`, `<d>-tester`) and custom account.
9. F5 writes the sign-in line on each account that is signed in to from GitHub.
10. F7 creates each service once and writes who may deploy it, act as it and call it.
11. F8 creates `<d>-env` and writes its whole reader list.
12. The verdict reads back, and (phase 1) checks every sign-in Environment exists with a rule.
13. The service repo's own workflow syncs the secret value, builds and deploys; its release workflow
    promotes the built image. Nothing in this plan changes either.
14. Every week `access-weekly` runs F5-F8 in `report_only`: it always reads live state and fails on
    anything the register does not explain, on an expired custom account and on a stale resolved file.

## 5. Register schema

All keys below are refused outside the mode (answer 2): `<key> needs defaults.accounts: project-owned`.

### 5.1 Keys

```yaml
defaults:
  mode: enforce
  accounts: project-owned
  environment: stage            # phase 3: the Environment whose jobs may sign in as a deployer

repos:
  - name: api
    deploys:
      - cloud_run: api
        region: europe-west1
        env_secret: true
        test_signin: {repo: project, environment: e2e}   # phase 1: derives api-tester
        # environment: stage    # phase 3: per-service override of defaults.environment

custom_accounts:                # phase 7; debt, listed every week
  - name: report-exporter
    description: "Exports the weekly report; no standard kind covers it yet (owner: data team)"
    review_by: 2027-03-15       # required; sign-in and grants stop at 00:00 UTC on this date
    sign_in: {repo: api, environment: stage}
    grants:
      secrets: {api-env: [secretmanager.secretAccessor]}
      run_services: {api: [run.invoker]}
```

| Key | Type | Phase | Effect |
|---|---|---|---|
| `deploys[].test_signin` | object: `repo` (a repo name of `org`; it need not be in the register), `environment` (an Environment name), optional `retire: true` | 1 | derives `<d>-tester` (section 6) |
| `defaults.environment`, `deploys[].environment` | Environment name; the entry's wins | 3 | the Environment of the repo that holds the entry whose jobs may sign in as `<d>-deployer`. With `defaults.environment` set, `{cloud_run: api, region: …}` alone still gives all standard items (answer 3) |
| top-level `service_accounts`, `repos[].gcp.service_accounts` | | 4 | must be absent in the mode |
| `custom_accounts[]` | list of objects | 7 | section 9 |

**What the validator does not check.** It reads one file. With env-up's `deploy_register_path` the
`environments` lists sit in another file than the `deploys` (VERIFIED `env-up.yml:283, 302`), and a
repo outside the register has no list at all. So no rule requires an Environment to be listed, and
none forbids tag rules (consumer A's deploy Environment allows `main` and `v*` tags on purpose,
REPORTED). Whether the Environment exists with a rule is checked live, by the verdict (section 6).

### 5.2 Validator rules and error texts

Form as today: `error: <who>: <text>`, every broken rule listed, exit `1`, no plan. They live in
`repos_plan.validate_accounts_mode` and continue its numbering (today's last rule is 11).

| # | Refused | Text after `error: <who>: ` | Phase |
|---|---|---|---|
| 12 | `test_signin` that is not an object with exactly `repo` and `environment` (and optionally `retire`), or whose `repo` fails the repo-name pattern, or whose `environment` fails `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$` | `deploys[i].test_signin holds <json>: want {repo: <a repo of this org>, environment: <its GitHub Environment>}` | 1 |
| 13 | `test_signin` on an entry without `env_secret: true` | `deploys[i].test_signin needs env_secret: true: the account exists only to read <d>-env` | 1 (in 4 it becomes: refused with `env_secret: false`, open point 2) |
| 14 | `retire` present and not the boolean `true` | `deploys[i].test_signin.retire must be true (omit the key for a live account)` | 1 |
| 15 | `<d>-tester` shorter than 6 or longer than 30 characters | `<d>-tester is <n> characters; a derived account id must be 6-30` | 1 |
| 16 | the subject `repo:<org>/<repo>:environment:<env>` over 127 bytes | `the sign-in subject is <n> bytes, Google allows 127: shorten the Environment name` | 1 |
| 17 | a name ending `-tester` in `service_accounts` or in a repo's `gcp.service_accounts` | `<name> is a standard account, derived from test_signin; remove this line` | 1 |
| 18 | `also_deployed_by` or `invokers` holding a name that ends `-tester` (today's rule 5 stops only `repo-admin`, `-run` and `-deployer`: VERIFIED `scripts/repos_plan.py:284-289`) | `deploys[i].<key> holds <name>: a test sign-in account reads one secret and nothing else` | 1 |
| 19 | `environment` (entry or defaults) that fails the pattern | `<where>.environment holds <json>: want the name of a GitHub Environment` | 3 |
| 20 | any `service_accounts` or `gcp.service_accounts` entry, in the mode | `<name> is a standard account, derived from deploys; remove this line (repos.resolved.yaml shows what is derived)` | 4 |
| 21 | a `cloud_run` entry with no `environment` and no `defaults.environment` | `deploys[i] has no environment and defaults.environment is not set: a sign-in is never open to a whole repo` | 4 |
| 22 | `custom_accounts[i].name` that fails the account pattern, ends `-run`, `-deployer` or `-tester`, equals `repo-admin`, or repeats | `custom_accounts[i].name holds <name>: want a unique 6-30 character account id that is not a standard account name` | 7 |
| 23 | `description` missing, empty, over 240 bytes, or starting with the marker | today's rule 9 and 10 texts | 7 |
| 24 | `review_by` missing or not `YYYY-MM-DD` | `custom_accounts[i].review_by is required: the date this account is reviewed and its access stops` | 7 |
| 25 | `review_by` more than 90 days after the run's date | `custom_accounts[i].review_by is <n> days ahead, the limit is 90` | 7 |
| 26 | `sign_in` missing or not `{repo, environment}` as in rule 12 | `custom_accounts[i].sign_in must name a repo and one of its Environments (an account that a service runs as cannot be a custom account yet)` | 7 |
| 27 | a `grants` kind other than `secrets` and `run_services` | `custom_accounts[i].grants.<kind> is not available: <where>`; `<where>` is `a topic or subscription grant goes in the bootstrap-pubsub manifest`, `a project-wide role goes in the access config`, or `no writer holds the permission for this kind yet` | 7 |
| 28 | a secret that is not a registered `<d>-env`, or a role other than `secretmanager.secretAccessor`; a service not in the register, or a role other than `run.invoker` | `custom_accounts[i].grants holds <role> on <resource>: only secretmanager.secretAccessor on a registered <d>-env and run.invoker on a registered service` | 7 |
| 29 | `also_deployed_by` or `invokers` holding a custom account's name | `deploys[i].<key> holds <name>: a custom account gets access only through its own grants, with its review date` | 7 |

A `review_by` in the past is not refused (the register would become unusable on the day it passes):
the planner plans no grant for that account and emits `expired-account`, which fails the weekly run.

## 6. The first standard kind: the test sign-in account (phase 1)

**What a project writes:** `test_signin: {repo: <repo>, environment: <env>}` on the service's entry.

| Part | Value | Writer | Read back by |
|---|---|---|---|
| account | `<d>-tester`, description `[project-owned] Test sign-in account of <d> (standard kind test_signin; derived by the register, do not edit)` | F6 | F6 |
| sign-in | on `<d>-tester`'s policy, exactly one line: `roles/iam.workloadIdentityUser` for `principal://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/subject/repo:<org>/<repo>:environment:<env>` | F5 | F5; any other line is `unregistered-binding` |
| secret | on `<d>-env`: `roles/secretmanager.secretAccessor` for `<d>-tester`, a third wanted principal | F8 | F8; any other line is `drift{would: remove-secret-binding}` |
| branch or tag rule | the Environment's own rule in GitHub | F9 if the register it reads lists that repo and Environment; else a person | the env-up verdict (below) |

It holds nothing else: no role on the service, the registry, another secret or the project (the
engine's audit fails a project role on a marked account, VERIFIED `ENGINE:engine/providers/gcp.py:2448`);
rule 18 keeps it out of `also_deployed_by` and `invokers`. No condition is written: each grant is on
one named resource (answer 4, last sentence).

**Who creates the Environment.** F9 never acts on a repo that is not in the register (VERIFIED
[repos-environments.md](../docs/repos-environments.md), NEVER list item 4). Consumer A's root repo is
not in it (REPORTED). So either the project lists that repo with an `environments` entry and F9 makes
it, or a person makes it by hand, as the `repo-admin` Environment is made today. **It must exist with
a rule before any job names it**: a job that names a missing Environment makes GitHub create one with
no rule (`env-up.yml:156`), and then any branch of that repo can sign in as the tester.

**The live check (verdict V5).** For every sign-in pair of the register: if the repo is the caller,
the verdict reads the Environment with `GITHUB_TOKEN` (the call check A3 makes today; the verdict job
gains `actions: read`, which env-up's callers already grant for `doctor-github`, VERIFIED
`env-up.yml:157-159, 403-406`) and fails unless it exists with at least one branch or tag rule:
`<repo>: Environment <env> has no branch or tag rule: any branch could sign in as <d>-tester`. If the
repo is another one, the pair must be in the register F9 read, else the verdict fails with
`<repo>: Environment <env> is not in <register>: list it there, so that its rule is written and read`.
The doctor gets no such check: it runs before F9 has created anything.

**Switching it off.** Removing the key is not enough: F5 would stop looking at the account, and F8
removes nothing without `prune`. So:

1. Set `retire: true` on the `test_signin` object. F5 plans `remove-wif-binding` for the tester's own
   sign-in line; F8 plans `remove-secret-binding` for its line, without the `prune` input; F6 keeps the
   account and lists it as `retired-account`. Both apply steps accept such a removal only for an
   account that the Plan step's own reading of the register marks retired.
2. A person deletes the account, then removes the key.
3. If the key is removed first, nothing is hidden: in the mode F5 examines every marked account
   whose name ends `-tester`, derived or not, and each line on a non-derived one is
   `unregistered-binding`; F8 reports its reader line as `drift`; F6 reports `unregistered-account`.
   The weekly run fails on all three.
4. **Retired and already deleted** is a normal end state, not an error: F6 creates nothing for a
   retired tester, F5 does not wait for it, F8 adds no line, and all three report `in-sync`.
   Verdict V5 skips a retired pair.
5. **Changing `repo` or `environment` must not leave the old sign-in working.** F5 is the one writer of
   a tester's policy and wants exactly one line there. In `enforce` it adds the new subject line and
   then removes any other subject line of this project's own pool on that tester
   (`remove-wif-binding`, no `prune` input needed: the line is its own, and the register no longer
   asks for it). The apply step accepts that removal only on a tester in `owned.json`, for the
   sign-in role, for a member with this pool's `principal://…/subject/repo:` prefix that is not the
   wanted one. Any other line stays `unregistered-binding`, reported and never removed.

**Units** (each owns its files; build U6 first, then U1, then U2-U5 side by side)

| Unit | Files owned | Change |
|---|---|---|
| U1 derive + validate | `scripts/repos_derive.py` (new), `scripts/repos_plan.py`, `scripts/repos_protected.py`, `schemas/repos.v1.json`, `tests/run_repos_derive_tests.py` (new), `tests/run_repos_plan_tests.py`, `tests/fixtures-repos/` | `derive(reg)` returns the testers; rules 12-18; `is_project_owned_name` accepts `<d>-tester` only for a service with `test_signin`; `--owned-names` includes them |
| U2 F6 | `scripts/repos_sa_plan.py`, `.github/workflows/repos-service-accounts.yml`, its two test files, `tests/fixtures-repos-sa/` | plans derived accounts beside hand-listed ones; `retired-account` |
| U3 F5 | `scripts/repos_wif_plan.py`, `.github/workflows/repos-wif-link.yml`, `tests/run_repos_wif_plan_tests.py`, `tests/fixtures-repos-wif/` | examines every marked `-tester`; plans the subject member; `owned.json` lists it. The apply step's `-deployer` check (`repos-wif-link.yml:276-277`) gains a second accepted form: a `-tester` that `owned.json` holds, with a member that starts `principal://` and holds `/subject/repo:`. New verb `remove-wif-binding`, accepted only for a tester's own subject line of this pool: every such line of a retired tester, and every such line but the wanted one of a live tester |
| U4 F8 | `scripts/repos_secrets_plan.py`, `.github/workflows/repos-secrets.yml`, its two test files, `tests/fixtures-secrets/` | third wanted line. Three guards change together: `badadd` (`:287-293`) accepts `<d>-tester` with `secretAccessor` only; the prune guard (`:295`) lets a retired tester's line go without `prune`; `wantedrm` (`:301-306`) protects a live tester's line and not a retired one. Each reads which services have a live or retired tester from a file the Plan step writes from the register, not from the plan |
| U5 env-up | `actions/env-up/`, `.github/workflows/env-up.yml`, `tests/run_env_up_tests.py` | verdict V5; `actions: read` on the verdict job |
| U6 docs | the five register pages, `docs/env-up.md`, `README.md`, `DECISIONS.md`, `TODO.md` | written first; closes the `TODO.md` item that starts `Register "tool accounts"` |

**Tests that fail first.** Each asserts a text or an action that does not exist today, and each
refusal has an accepted twin:

- U1: one fixture per rule 12-18 with its exact text; the valid form passes.
- U2: the register plans `create-service-account` for `<d>-tester` with the description above.
- U3: accepted: a plan with the subject member on a tester in `owned.json` reaches the write. Refused:
  the same tester with a whole-repo member stops with the new text
  `refusing <n> sign-in line(s) on a test sign-in account that are not its one subject; nothing applied`
  (today the step stops earlier with the `-deployer` text, so the test asserts the new text).
- U4: accepted: `<d>-tester` with `secretAccessor` reaches the write. Refused: `<d>-tester` with
  `secretVersionManager` stops with `refusing <n> binding(s) outside the three-principal policy`.
- U3, U4: `retire: true` plans the two removals; without it the same removals are refused.
- U2, U3: `retire: true` with no live account plans nothing and exits `0`.
- U3: a changed `environment` plans one add and one removal of the old subject line; the same plan
  with a removal of a line from another pool is refused.
- U5: V5's two texts, a pass, and a retired pair that is not read.
- Not a red test, a guard: the existing fixtures give byte-identical plans without the new key.

**What consumer A does after the release:** creates the Environment with its rule, adds the key, bumps
env-up and access-weekly to the same version, runs env-up, and in the test job sets the Environment,
`id-token: write` and the tester. Live proof, by consumer A's session: one green sign-in from the
Environment, one refused sign-in from a job without it.

**One more manual step for consumer A.** Its job mints an App token for the checkout of another repo
before the Google sign-in, from a key that exists only in two other Environments (REPORTED). In the
new Environment that secret is empty and the job stops before it signs in. Two ways, the consumer's
choice: (a) put the App key in the new Environment too, which places a key that can mint
`administration: write` tokens in a third Environment (section 14.4); or (b) give that one checkout a
narrower, read-only credential for the one repo (a read-only deploy key, or a token limited to
reading that repo) and keep the App key where it is. **We recommend (b).**

**Limits, stated.** (a) The tester reads the whole `<d>-env` blob. (b) The branch is checked by GitHub,
not Google (open point 3). (c) Whoever can push to the named repo's allowed branch can sign in; on an
unprotected main that is every writer of that repo (section 14.4). (d) NOT VERIFIED: GitHub says
repos created after 2026-07-15 use a subject with owner and repo ids; the sign-in then fails closed
and the live proof shows it. (e) Only a register in the mode can use the kind.

**Rule numbers.** Phase 1 also took rule 19 (at most one `test_signin` per service). The rules this plan
numbers 19 to 29 for later phases each move up by one when they are built.

### Settled while building phase 1 (2026-12-22)

The spec left these open. Each is settled here by the code as it is today, and by the rules: least
access, fail closed, one writer per policy, never remove a line we do not own, and the same plans
for a project without the key. The exact texts are in the pages named in
[repos-register.md section 13.7](../docs/repos-register.md#137-settled-details). Where this plan
says "verdict V5" for the Environment check, read V6.

1. **The Environment check is V6, not V5.** V5 is taken: it is the check on F9's `changes` output
   (VERIFIED `actions/env-up/verdict.sh:145`), and a changed code would change an existing project's
   output.
2. **A tester's mode in F5, F6 and F8 is the mode of the repo that holds the `deploys` entry.** F5
   and F8 already plan a service's lines in that repo's mode (VERIFIED `scripts/repos_wif_plan.py:56`,
   `scripts/repos_secrets_plan.py:172`). F6 reads a mode from a `service_accounts` entry
   (`scripts/repos_sa_plan.py:79`), and a derived account has none, so it follows the same repo: one
   key, one mode, and no write for a repo in `report`. The sign-in repo cannot give the mode, since
   it may not be in the register.
3. **`retired-account` is `{"service_account", "description"}`, a warning, and never a failure,**
   also in a `report_only` run: the owner chose that state. A retired account that can still act is
   not hidden: F5 reports each line left on it and F8 its reader line, and both fail the weekly run
   (`.github/workflows/repos-wif-link.yml:316-321`, `repos-secrets.yml:347-351`).
4. **A `<d>-tester` that exists without the marker is refused by F6, F5 and F8, live or retired,**
   each with the text it has today for `<d>-run` and `<d>-deployer` (`repos_sa_plan.py:137`,
   `repos_wif_plan.py:132`, `repos_secrets_plan.py:84`). We never write to, or remove a line for, an
   account we cannot show is ours. A missing live tester gets today's "does not exist" texts
   (`repos_wif_plan.py:130`, `repos_secrets_plan.py:74`) and today's wait.
5. **The wait reason for a `-tester` is "has F6 created it?".** Today any name that does not end
   `-run` or `-deployer` is sent to the access side (`scripts/repos_wait.py:74-76`), which would be
   wrong advice. `scripts/repos_wait.py` and `tests/run_repos_wait_tests.py` are in no unit above:
   **U1 owns them**, since U3, U4 and U5 all call the helper.
6. **Rule 3 covers `test_signin`** (`deploys[i].test_signin belongs to a cloud_run entry`). Rule 4
   must not judge it: one list of keys drives rules 2, 3 and 4 today
   (`scripts/repos_plan.py:257-283`). **Rule 17's `<who>`** is the account under `service_accounts`
   (as rules 8 to 10 do, `:305-317`) and the repo under `gcp.service_accounts` (as F5's own errors
   do, `repos_wif_plan.py:63`).
7. **Doctor B12 covers every `<d>-tester`, live or retired; verdict V1 covers the live ones.** B12
   asks what F6 would refuse later (`actions/env-up/doctor-gcp.sh:96-117`), and F6 now refuses an
   unmarked tester. Neither needs a new read: both use the account list they already have.
8. **F5's `owned.json`**: a tester's entry adds `"tester": true` and `"retired": true|false`;
   `members` is the one wanted subject, or empty when retired. A deployer's entry keeps its two keys
   (`repos_wif_plan.py:155-158`), so the file is the same without the key. The pool prefix comes from
   the workflow's inputs, never from the plan. One refusal text was missing and is new:
   `refusing <n> removal(s) of a sign-in line that is not a test sign-in account's own replaced or retired subject; nothing applied`.
9. **F8's Plan step writes `testers.json`**, `{"testers": {"<d>": "live"|"retired"}}`, from the
   register only (`--testers`), read the way F5 reads `owned.json`: no file means today's checks, an
   unreadable file stops the run (`repos-wif-link.yml:278-284`).
10. **"two-principal" stays for a service without a live tester; "three-principal" is only for a
    service with one.** Two separate counts. One text for the whole plan would change the output of a
    project that has no tester (`repos-secrets.yml:293`).
11. **F6's `--owned-names` leaves a retired tester out.** F6 never writes to one, so the second check
    refuses a write the planner should never plan.
12. **V6, a read that fails with anything but 404, is `CANNOT-VERIFY`**, as check A3 does
    (`actions/env-up/doctor-github.sh:52-58`). A 404 is "does not exist". A rule means a named branch
    or tag rule, the kind F9 writes; "protected branches only" does not count.
13. **V6, a sign-in repo other than the caller, must be listed and in `enforce` in the register F9
    read.** The verdict has no token for that repo and gets none. A listed Environment always has a
    rule (`scripts/repos_env_plan.py:76-78`), F9 writes it only in `enforce` (`:88-90`), and the
    verdict runs only when F9 did not fail (`.github/workflows/env-up.yml:398-399`). A repo in
    `report` would pass with no rule ever written, so it now fails.
    NOT VERIFIED: that `GITHUB_TOKEN` with `actions: read` can read an Environment of the caller
    (`docs/env-up.md`, "Open points for the builder"). If it cannot, V6 fails closed.

## 7. The generated file (phase 2)

**What it is.** A consistency check and a review aid. It makes every change in access, also one
caused by a new version of this repo, a visible diff. It is **not** a gate where the root repo's main
is unprotected: whoever pushes the register can push the file with it. A real gate needs something
outside that push: branch protection with a required review (a paid plan, or a public repo), or a
copy of the expected state held by another party (open point 8).

**Name and place.** Beside the register: `repos.yaml` gives `repos.resolved.yaml`.

**Generator.** `scripts/repos_resolve.py --register <file> [--check <resolved file>]` prints the file;
with `--check` it exits `1` after a unified diff. It reads only the register: no cloud, no clock.

```yaml
# GENERATED from repos.yaml by repos-register. Do not edit: change repos.yaml and regenerate.
version: 1
rules: 1                      # raised only when a release changes what is derived
accounts:
  - name: api-deployer
    kind: deployer            # run | deployer | tester | custom
    service: api
    sign_in: {repo: Example-Org/api, environment: stage, branch_rule: "set in GitHub, not read here"}
    grants:
      - {on: "account api-run", role: roles/iam.serviceAccountUser, rule: named resource}
      - {on: "registry europe-west1/services", role: roles/artifactregistry.writer, rule: named resource}
      - {on: "run_service europe-west1/api", role: roles/run.developer, rule: named resource}
      - {on: "secret api-env", role: roles/secretmanager.secretAccessor, rule: named resource}
      - {on: "secret api-env", role: roles/secretmanager.secretVersionManager, rule: named resource}
      - {on: "secret api-env", role: roles/secretmanager.viewer, rule: named resource}
  - name: api-tester
    kind: tester
    service: api
    sign_in: {repo: Example-Org/project, environment: e2e, branch_rule: "set in GitHub, not read here"}
    grants:
      - {on: "secret api-env", role: roles/secretmanager.secretAccessor, rule: named resource}
secrets:
  - {name: api-env, readers: [api-deployer, api-run, api-tester]}
```

(Deployer grants as written today: VERIFIED `scripts/repos_deploy_plan.py:25-27, 177-179, 204` and
`scripts/repos_secrets_plan.py:35-36`. Before phase 4 a deployer shows `sign_in: {repo: …, whole_repo: true}`.)

**Stable ordering.** `accounts` by `name`; `grants` by (`on`, `role`); `secrets` by `name`; `readers` sorted;
keys in the fixed order shown; LF; one trailing newline; no date, no version of this repo, no project
id or number. A release that changes nothing in access changes nothing in the file.

**Checks, all off until asked for (minor release).**

- F1 gains the input `resolved` (default `''` = off). When set it runs `--check`; on a difference it
  fails with `::error::<file> is stale: it does not match what this version derives from <register>`
  and prints the diff and the whole expected file in the summary.
- F5, F6, F7 and F8 gain the input `resolved_check` (default `false`). When `true`, a run that could
  write stops before reading live state:
  `error: register: <file> is stale; regenerate and commit it before any change is applied`.
  A project that bumps the version without the file is therefore not broken.
- env-up gains the same input `resolved_check` (default `false`) and passes it to its F6, F5, F7 and
  F8 calls. Without it the opt-in could not be reached from env-up, which calls them with a fixed
  input list (VERIFIED `env-up.yml:297-303, 312-320, 329-336, 345-353`).
- A `report_only` run never stops on a stale file. It reads live state as today and adds one finding,
  `stale-resolved-file`, which fails the run after the summary. Drift stays visible.
- In the major (phase 4) both checks are always on for a register in the mode.

**Units.** U7: `scripts/repos_resolve.py`, `tests/run_repos_resolve_tests.py`, `tests/fixtures-resolved/`
(all new), the `Makefile` target line. U8: `.github/workflows/repos-register-check.yml`,
`docs/repos-register-check.md`, `catalog.json`. U9: one composite action `actions/repos-resolved-check/`
(new) and its call in the four workflows, plus `.github/workflows/env-up.yml`, `docs/env-up.md` and
`tests/run_env_up_tests.py` for the new input; this unit alone edits those files in this phase (in
phase 1 they belong to U5 alone). Red tests:
golden files for three registers; keys in another order give the same bytes; a one-character edit
fails with the diff; with `resolved_check: true` a stale file stops an enforce run before any read,
and with it `false` the same run proceeds; a `report_only` run with a stale file still plans and ends
with the finding.

## 8. The narrowing rule for each kind of grant

"Named" = the grant sits on that one resource's own policy (answer 4).

| Grant | On | Narrowing rule | Writer | Read back |
|---|---|---|---|---|
| sign-in as `<d>-tester` | the account | one subject: named repo + Environment; branch by the Environment's rule | F5 | F5, weekly; verdict V5 |
| sign-in as `<d>-deployer` | the account | the same, from phase 3; whole repo until then | F5 | F5, weekly |
| sign-in as a custom account | the account | the same, plus expiry | F5 | F5, weekly |
| sign-in as a central account | the account | `wif_subjects`; `wif_repos` is retired (open point 5 for read-only accounts) | engine | engine `sa_audit`, daily |
| act as `<d>-run` | the account | named | F7 | F7, weekly |
| deploy, call a service | the service | named; custom caller: plus expiry | F7 | F7, weekly |
| push images | one registry repository | named | F7 | F7, weekly |
| read or write `<d>-env` | the secret | named; custom reader: plus expiry | F8 | F8, weekly |
| any other secret | the secret | named; in the mode nobody reads these policies today | engine (`resource_roles`) | new engine audit, phase 5 (section 14.4) |
| publish, subscribe | topic, subscription | named; no expiry possible | `bootstrap-pubsub` | its own report |
| person acts as a role account | the role account | group only; expiry 90 days | engine | engine `sa_audit`, daily |
| project-wide role on secrets | project | condition on secret names, generated by the engine | engine | engine, every run |
| project-wide role on anything else | project | no name condition can work (C2): open point 4 | engine | engine, every run |
| another project's account reads images | one registry repository of the owning project | named | owning project's engine (`image_consumers`) | engine read-back (VERIFIED `ENGINE:engine/providers/gcp.py:1604-1650`) |

## 9. Custom-account debt (phase 7)

**Mechanism.** A custom account is used only by signing in from GitHub (rule 26). F5 writes its
sign-in line with the condition `request.time < timestamp("<review_by>T00:00:00Z")`, title
`review-by-<review_by>`. After that moment no job can become the account, so every grant it holds
stops at once, on topics, queues and registry repositories too. A token made just before lives at
most one hour by default (INFERRED). On a secret and a Cloud Run service, F8 and F7 also write the
same condition on the grant (answer 4's wording, and a second layer).

**P-live-1, before phase 7 is built.** A condition on a `principal://` member is not documented.
Test, by consumer A's session in its staging project: a throwaway account's sign-in line with a past
time must refuse a sign-in; with a future time it must work. If it fails, phase 7 stops.

**What an expiry does not do** (DOC). It gives nothing if the account also holds the role without a
condition. So an unconditional line for a custom account is `drift` and fails the weekly run.

**Renewal.** Change `review_by`; the resolved file shows it. The next enforce run plans
`renew-binding` per line: add the new conditional line, then remove the old one, so there is no gap.

**Expired lines stay until removed** (DOC). In `enforce` each planner removes lines it wrote, on an
account it owns, whose title is `review-by-<date>` with a past date (`remove-expired-binding`); the
apply step re-checks title and date. In `report` it is a `drift`.

**How F5, F7, F8 change.** State and plan carry `(role, member, condition)`. Every gcloud add or
remove passes `--condition=None` or `--condition-from-file`. A conditional line the register does not
explain is `unregistered-binding` or `drift`; the blanket refusal of a conditional policy goes.

**Weekly report.** F6's `report_only` summary gains a table of custom accounts: `review_by`, days left,
grants. Findings: `expired-account` (fails), `review-due` under 14 days (warning).

**Units.** U14 F5 files, U15 F7 files (`scripts/repos_deploy_plan.py`, `.github/workflows/repos-deploy-scope.yml`,
tests), U16 F8 files, U17 F6 files with derive and validator (rules 22-29), U18 docs.

## 10. One writer per policy, and where more power would be needed

| Policy | Writer | Changes in this plan |
|---|---|---|
| project allow policy | engine | phase 5: secret-name conditions |
| on a central account | engine | phase 5: expiry on people's lines |
| on `<d>-deployer` | F5 | phase 3: subject form, `prune` |
| on `<d>-tester`, on a custom account | F5 | new in phases 1 and 7 |
| on `<d>-run`, on a Cloud Run service | F7 (in the mode) | phase 7: custom callers |
| on `<d>-env` | F8 | phase 1: tester; phase 7: custom readers |
| on any other secret | engine (`resource_roles`) | none; audited from phase 5 |
| on a topic or subscription | `bootstrap-pubsub` | none |
| on a registry repository | F7 in its own project; the owning project's engine across projects | phase 6, config only |
| sign-in pool and provider | engine | open point 3, options C and D only |
| GitHub Environment and its rule | F9 for registered repos; a person elsewhere | read by verdict V5 |
| `repos.resolved.yaml` | a person commits what the generator prints | new in phase 2 |

**`repo-admin` needs nothing new** in phases 1 to 7; a removal uses the `setIamPolicy` it holds
(VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml`). Left out because they would need more: a grant
on a bucket or KMS key (rule 27 refuses it by name) and disabling an account (hard-denied).
**The provisioning identity:** phase 5 writes conditional project lines; whether the condition on
its own granting power accepts them is NOT VERIFIED (P-live-2: a dry run plus one throwaway line).
The phase 5 secret audit needs to list secrets and read their policies; whether the identity or the
audit's reader can list secrets is NOT VERIFIED (no `secrets.list` line found in
`ACCESS:bootstrap/provisioner-roles.txt`; the builder reads the role definitions first).

## 11. People (phases 5 and 6)

```yaml
principals:
  - member: group:gcp-log-readers@example.org
    granted: 2026-12-22            # the dated line; access stops 90 days later
    days: 90                       # optional, 1-90
    resource_roles:
      service_accounts:
        log-reader: [iam.serviceAccountTokenCreator]
```

- **Group only** (answer 6; this includes the owner's own line). `user:` is refused:
  `principals: <member>: a person never holds a role directly; add the person to a group and name the group`.
- **`granted` is required** and not in the future; `days` is 1 to 90. The engine writes
  `request.time < timestamp("<granted + days>T00:00:00Z")`, title `expires-<date>`.
- **Renewal**: a new `granted` date. The run adds the new line; `--prune principals` removes the old.
- **Past its date**: not added again; `expired <date>: set a new granted date to renew, or drop the entry`;
  the daily audit lists it.
- **An unconditional line for the same member and role makes the expiry void** (DOC). The run prints
  `expiry not effective: <member> also holds <role> without a condition; run --prune principals` and
  the audit fails on it. Migration of today's four `user:` lines: create the group, switch the line,
  apply, prune, read back.
- **Stated limit.** A role the group holds on the project or above is not read
  (`ENGINE:engine/providers/gcp.py:2424-2425`).

**Owner step O1:** create the group on the owner's domain and add the people (open point 6).

## 12. Cross-project grants (phase 6, config only, can run today)

Rule (answer 5): the project that owns the resource declares the grant, on one named resource. A
register never names another project; rules 27 and 28 make that impossible.

**The known gap.** Consumer A's prod config gives the staging project's Cloud Run agent the registry
reader role on the whole prod project (VERIFIED `ACCESS:projects/<consumer-A-prod>/config.yaml:280-283`).

**The change.** A member may have one source only: the same agent both hand-written and derived
stops the run, tombstone included (VERIFIED `ENGINE:engine/providers/gcp.py:1404-1409, 1419-1424`).
So the two lines are swapped in one change:

1. One pull request on the prod config: remove the agent's `foreign_members` entry and add
   `image_consumers: [{project: <consumer-A-staging key>, repositories: [<location>/<repository>]}]`.
   The engine derives the staging Cloud Run agent as a reader of that one repository (VERIFIED
   `ENGINE:engine/providers/gcp.py:1500-1504`). Dry run: one bind on the repository, no unbind.
2. Apply. The engine reads the new grant back. Both grants are live now: wider than wanted, nothing
   broken.
3. `--prune foreign_members`, dry run first: exactly one unbind, the project-wide reader. The pruner
   removes an unconditional project role of a derived member only if the role is on the
   foreign-grantable list (VERIFIED `ENGINE:engine/providers/gcp.py:1834-1848`); the role was declared
   through that list, so it is on it (INFERRED; the dry run confirms).
4. Staging deploys one image by digest: the pull works.
5. A test in `ACCESS:tests/test_configs.py`: no `foreign_members` entry carries `roles`. The engine keeps
   the key until its next major.

## 13. Conditions in the two engines: every policy writer, checked

The risk: a read-modify-write that asks for policy version 1 can delete conditions. Result: **no
writer in either engine can do that today**; one group of writers will start to fail (not to
delete) once a policy holds a condition.

| Writer | How it writes | With a condition on the policy |
|---|---|---|
| RW F5 (`repos-wif-link.yml:305-309`) | gcloud add, no `--condition` | refused before writing, in the mode (`:203-205`); outside it gcloud refuses the write (INFERRED from the comment at `ENGINE:engine/providers/gcp.py:1694-1696`) |
| RW F7 (`repos-deploy-scope.yml:433-448`) | same | refused before writing, in the mode (`:195-200, 255-262`) |
| RW F8 (`repos-secrets.yml:339`) | same, add and remove | refused before writing (`:214-216`) |
| RW `bootstrap-pubsub` (`bootstrap-pubsub.yml:741-749, 1063-1085`) | REST, asks for version 3, needs the etag, writes version 3 | refuses any conditional line. Safe |
| ENGINE, with `--condition=None` | gcloud | `gcp.py:540, 625, 1679, 1689, 1805, 1847, 2047`: work as today |
| ENGINE, without the flag (13 call sites) | gcloud | `gcp.py:581, 595` (sign-in), `655, 671` (act as), `1004, 1020, 1064` (resource roles), `1162, 1177, 1215` (people), `2665, 2721` (pruners), `kubernetes.py:224`: **will fail** on a policy that holds a condition. Phase 5 adds the flag to all 13 in the release that first writes one |

Scope: `.github/workflows`, `scripts`, `actions` in RW (7 gcloud command lines, 1 REST writer, 0 uses of
`set-iam-policy`) and `engine/` in ENGINE (0 uses of `set-iam-policy` as a command). Not checked: the
owner-run anchor scripts, which write whole policies with conditions and are outside both engines.

**Engine design (phase 5).** One internal shape, `(role, member, condition)`, replaces the readers
that drop conditions. A binding is engine-owned when its title starts `expires-` or `only-`; every
other conditional binding stays human-managed, reported and kept. Two config forms, nothing else:

1. `principals[].granted` (section 11).
2. `roles: [{role: <role>, only: {secrets: [<name>, <prefix>*]}}]`. The engine generates the expression
   with the project number and matches the secret and its versions (DOC: a version has its own
   resource name). The need exists today: one conditional, secret-prefix binding is human-managed
   because the engine cannot write it (ACCESS decision 2026-11-14). Config takes it over only if the
   generated text equals the live text (NOT VERIFIED: compare in a dry run; else it stays as it is).

Not built now: other `only:` kinds, and a project-wide role for a register account (C7). Read back:
every run reads the policy as JSON and compares the triple. `wif_repos` is retired by config
migration to `wif_subjects`; the engine refuses it at its next major.

## 14. Migration, phases, rollback, threats

### 14.1 Migration of the project in the mode (phases 3 and 4)

1. Phase 3, on v8.x: set `defaults.environment`. F5 adds the subject line beside the whole-repo line
   and reports the old one as `drift`. Move the deploy jobs into the Environment (consumer A's already
   run there, REPORTED), then run F5 once with `prune: true`. No job is ever without a sign-in.
2. Commit the resolved file (phase 2).
3. Bump to the major on a branch: delete `service_accounts` and `gcp.service_accounts`. The resolved
   file must be unchanged except `rules`.
4. Run the four features in `report_only`. Expected: no `create`, no binding added or removed, nothing
   `unregistered`. What may still show is settled by open points 1 (descriptions) and 2 (a secret for
   a service that has none).
5. Merge; the next enforce run writes nothing beyond what step 4 listed.

**A removed service.** Its accounts stop being derived. F6 reports each as `unregistered-account`
(warning; weekly failure). Nothing is deleted or unbound; a person deletes, or puts the entry back.
Limit kept from v8.2.0: F7 and F8 no longer look at a service or secret without an entry.

**Every other project (answer 2, phase 8).** Turning the mode on for a running project is not
supported today ([§12.7](../docs/repos-register.md#127-turning-it-on-or-off)). It needs its own plan,
and standard kinds for the accounts nobody signs in to (open point 7).

### 14.2 Phases

Each phase: documentation first, then failing tests, then code. One release per phase.

| Phase | Repo | Release | Content | Waits for |
|---|---|---|---|---|
| 1 | RW | minor (v8.5.0) | test sign-in kind, its off path, verdict V5 (section 6) | nothing |
| 2 | RW | minor | resolved file; checks off by default (section 7) | 1 |
| 3 | RW | minor | `environment` keys; deployer sign-in by subject; F5 `prune`; F9 `report_only`, added to the weekly caller | 1 |
| 4 | RW | **major** (v9.0.0) | standard accounts derived; rules 20, 21; resolved checks always on in the mode | 2, 3, open points 1 and 2 |
| 5 | ENGINE | minor | conditions, people expiry, `--condition` on all 13 call sites, the secret audit of section 14.4 | P-live-2, open points 4 and 6 |
| 6 | ACCESS | config, pin bump | section 12 (today); people to the group; `wif_repos` to `wif_subjects`; ADR-008 and ADR-010 amendments | 5 for people; open point 5 |
| 7 | RW | minor | custom accounts with expiry (section 9) | 2, P-live-1, open point 7 |
| 8 | all | per project | every project to the register form | its own plan |

RW phases do not wait for ENGINE. ENGINE 5 is released, then ACCESS bumps its pin.

**Units, phase 3:** U10 derive and validator files (rule 19; deployer sign-in in the derived list);
U11 the F5 files (subject member for a deployer; `prune`; `remove-wif-binding` for a whole-repo member
of this project's own pool on an account F5 owns, only in `enforce` with `prune: true`); U12 the F9
files (`report_only`); U13 docs and the weekly caller. Red tests: with `defaults.environment` the plan
holds the subject member and a `drift` for the whole-repo line; without `prune` nothing is removed,
with it exactly that line.
**Units, phase 4:** U19 derive and validator (run, deployer, env from `deploys` alone; rules 20, 21;
rules 7 and 8 go); U20 F6 (descriptions per open point 1); U21 the F5, F7, F8 planners read the
derived list; U22 docs and migration note. Red tests: rule 20's and 21's texts; a migrated fixture
gives the same plan, action for action, as its hand-listed twin under v8.x.
**Units, phase 5 (ENGINE):** E1 `engine/providers/gcp.py` (one unit; the file is shared by every
subsystem) with `tests/test_conditions.py`, `tests/test_principals_expiry.py`,
`tests/test_secret_policy_audit.py` (all new); E2 `engine/providers/kubernetes.py` and its test; E3 docs
and `DECISIONS.md`. Red tests: a wanted expiry plans one conditional bind; an unconditional twin is
reported and pruned; a past date plans nothing and is a finding; a human-managed title is never
touched; every bind and unbind in the fake-gcloud log carries `--condition`. ENGINE text names no
consumer, not even as "consumer A".

### 14.3 Rollback and half-applied states

| Phase | Half-applied | Going back to the older pin |
|---|---|---|
| 1 | account made, link or reader line not yet: nothing can sign in; run again | The register accepts unknown keys (VERIFIED [repos-register.md](../docs/repos-register.md), "Unknown keys are ignored"), so v8.4.2 ignores `test_signin` in silence: F6 reports the tester as `unregistered-account`, F8 its line as `drift`, F5 does not look. The account keeps working. So retire the tester first (section 6), then pin back. **env-up, access-weekly and any direct F5-F8 caller move to the new version in one change**; a weekly run left on the old pin goes red on the tester |
| 2 | none: the file is inert until an input asks for it | drop the inputs |
| 3 | both sign-in lines live: wider, not broken | before the prune: harmless. After it: an older pin re-adds the whole-repo line in `enforce`. Do not go back past the prune without accepting that |
| 4 | none: a refused register writes nothing | v8.x refuses a register without the hand-listed accounts (rule 7) and writes nothing; restore the lines from git first |
| 5 | new conditional line added, old unconditional one not pruned: the expiry is void, and the run says so | an older engine pin fails at the 13 call sites on any policy that holds an engine-written condition: it stops, it deletes nothing. Prune the `expires-` and `only-` lines with the new engine first, then pin back |
| 6 | both registry grants live: wider, not broken | revert the config change and apply |
| 7 | renew: new line added, old not removed: harmless | an older RW pin refuses every policy that holds a condition (section 3), so F5, F7 and F8 stop for those resources and write nothing. Retire the custom accounts with the new version first, then pin back; env-up and access-weekly together |

### 14.4 Threats

**The gate that matters is who can push to the root repo's main.** The `repo-admin` Environment
allows main only (env-up check A3). On a free plan a private repo has no branch protection and no
required reviewer (ACCESS ADR-013 item 4). Consumer A's org is on that plan, with branch protection
unavailable (REPORTED); the other consumers' plans are NOT VERIFIED. There, a writer of the root repo can push a workflow to main that runs in that
Environment, with the `repo-admin` identity and the automation App's key. Review of a register diff
does not stand in that path.

| Such a writer can | Stopped or seen by |
|---|---|
| change the register and the resolved file together and apply it | not stopped. Seen: the weekly run still compares live state with the register, so it shows only what the register does not explain. A real gate: open point 8 |
| set the policy of **any** secret of the project, not only `<d>-env` (the role's four secret permissions are project-wide, VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml`) | **seen by nobody today**: F8 reads only `<d>-env` and the engine's secret audit is skipped in the mode (VERIFIED `ENGINE:engine/providers/gcp.py:2553-2562`). Detection, phase 5: in the mode the engine lists every secret not named `<d>-env` and fails the daily audit on any policy line it did not write. Prevention: open point 9 |
| let `repo-admin` act as a central account of the same project (the known self-grant trade-off, ACCESS ADR-010) | seen by the daily audit of declared accounts. Unchanged |
| with the App key, widen a service repo's Environment rule, sign in from a branch, and restore the rule before the weekly run | not seen: F9 compares only at run time. Closed when Google checks the branch (open point 3, options B, C and D). Until then the control is the list of root-repo writers and the number of Environments that hold the App key: today the main-only ones, and one more if consumer A chooses way (a) of section 6. No option closes a push to an unprotected main: the App is the release App (VERIFIED [repos-register.md §9](../docs/repos-register.md#9-the-repo-admin-environment)) and its key can also write repo contents (REPORTED) |
| switch on `test_signin` for any service, or add a custom account reading any `<d>-env` | not stopped (it is the feature). Seen: resolved-file diff, F8's weekly reader list; a custom account expires within 90 days |
| give a register account a project-wide role; reach another project; change the pool or provider; delete or disable an account | cannot: no such permission; the engine audit fails a project role on a marked account daily |

**A writer of a service repo only:** today any branch can sign in as `<d>-deployer` and read `<d>-env`.
After phase 3 it needs the Environment, so a branch the rule allows. The tester is bound to the
repo its key names; a writer of that repo's allowed branch can use it (section 6, limit c).

## 15. Open points for the owner, in the order they block work

None blocks phase 1. Points 1 and 2 block phase 4; 3 decides a later engine phase; 4 to 6 block
parts of phases 5 and 6; 7 limits phase 7; 8 and 9 block nothing and close the two unseen paths.

1. **Descriptions of derived accounts (blocks phase 4).** Example: `api-run` says today "Cloud Run
   runtime identity of api (owner: payments team, 2026-12-16)"; a derived account has a fixed text.
   - A: one rewrite per account at migration; "zero changes" means no change in who can do what.
   - B: derived accounts keep whatever text they have; only the marker is checked.
   - C: the entry carries `owner: <team>` and `since: <date>`, and the fixed text includes them. Owner
     and date survive; the entry is no longer "the service name alone".
   - Recommendation: C if the owner and date matter in the console, else A.
   - **ANSWERED 2026-12-22: C.** Each service entry carries `owner: <team>` and `since: <date>`, and the
     fixed description of its derived accounts is built from them, so the owner and the date stay
     visible in the console. An entry is therefore no longer the service name alone. The schema, the
     rule for an entry that lacks them and the exact text are written in the phase 4 spec, before its tests.
2. **Does every service get a secret (blocks phase 4)?** Answer 3 says `{cloud_run: api}` alone gives
   `api-env`. Today the secret is made only with `env_secret: true`.
   - A: follow the answer: every service in the mode gets `<d>-env`; the migration lists one
     `create-secret` (an empty secret) for each service that has none.
   - B: `env_secret: true` stays the switch, and answer 3 is read as "the entry with its switches".
   - Recommendation: A, as written by the owner.
   - **ANSWERED 2026-12-22: A, with an opt-out.** Every service in the mode gets `<d>-env` without a
     line for it. `env_secret: false` on an entry turns the creation off for that service;
     `env_secret: true` stays valid and means the same as no line. Two consequences for the phase 4
     spec: rule 13 changes from "`test_signin` needs `env_secret: true`" to "`test_signin` is refused
     with `env_secret: false`", because the tester exists only to read that secret; and (proposed by
     the plan, not said by the owner) `false` on a service whose secret already exists deletes
     nothing: the secret stays and is reported.
3. **Who checks the branch and the workflow file of a sign-in (decides an engine phase)?**
   Example: `api-tester`, used from Environment `e2e` of the root repo.
   - A (phases 1 and 3 as designed): Google checks repo + Environment; GitHub's Environment rule
     checks the branch; nobody checks the file.
   - B: GitHub's custom subject for the repo, with the branch added. Google then checks it. It
     changes the subject of every job of that repo, so every existing link of that repo moves in the
     same step; a repo admin or the App can change the template, which stops the sign-in.
   - C: the form ADR-012 uses for the fleet's own write identities: a second provider whose member
     is the workflow reference. Google checks repo, file and branch; the Environment stays GitHub's.
   - D: a second provider with one combined attribute (repo + branch + Environment). Google checks
     all three; unproven, and the value may hit a length limit (NOT VERIFIED).
   - What each option closes: B, C and D close the silent rule-widening path of section 14.4 (with
     the branch in what Google checks, widening an Environment's rule lets no other branch sign in;
     under B a changed subject template only breaks the sign-in, it cannot fake `main`). None closes a
     push to an unprotected main: a writer, or the holder of the App key, pushes there and signs in.
   - Recommendation: A now, C as its own engine phase (a form already in use); D only if Google must
     check the Environment too.
   - **ANSWERED 2026-12-22: A now, C later as its own engine phase.** Until C is built, Google checks
     the repository and the Environment, and GitHub's Environment rule alone checks the branch. No
     other phase waits for C. B and D are not pursued.
4. **Project-wide grants that no name condition can narrow (blocks part of phases 5 and 6).**
   Example: writing log entries, listing Cloud Run revisions, reading log entries as `log-reader`.
   - A: for these the rule is a custom role with exactly the permissions needed, pinned by a test,
     on a short named list; anything with a policy of its own moves to that resource. **This does not
     meet answer 4 for these grants**: there is no condition, only a small role.
   - B: as A, and log reading moves to a named log view with a name condition (that one works),
     which changes the command people use.
   - C: tag conditions; not designed, needs tags on every resource.
   - Recommendation: A, with B for log reading later.
   - **ANSWERED 2026-12-22: A now, B later.** A grant that only works for the whole project is a custom
     role with exactly the permissions needed, on a short named list pinned by a test. This is a
     named exception to answer 4. Log reading moves to a log view with a name condition in a later
     step; no other phase waits for it. C is not pursued.
5. **May a read-only Environment have no branch rule (blocks the `wif_repos` part of phase 6)?**
   Example: a cleaner account that only lists and reads, used by pull-request dry runs. "Never a
   whole repo" stands; the account moves to an Environment. Dry runs from a branch then need that
   Environment to allow every branch. **Such an Environment has the same reach as a whole-repo
   link:** any branch of the repo can sign in. So option A does not meet answer 4; it is an
   exception to it, and only the owner can make one.
   - A: yes, as a named exception to answer 4, for an account with no write permission, each one
     listed in a test.
   - B: no. Those accounts sign in only from an Environment with a branch rule; a dry run that needs
     one runs on `main` (after the merge, or by a manual run from `main`), and pull-request checks do
     without a cloud identity.
   - Recommendation: B, because it is what answer 4 says. A only if the owner decides that
     read-only dry runs from a branch are worth an exception.
   - **ANSWERED 2026-12-22: B.** No account signs in from every branch, read-only ones included. A dry
     run that needs a cloud identity runs on `main`, after the merge or by a manual run; pull-request
     checks do without one.
6. **A fact (blocks the people part of phases 5 and 6):** does the group exist on the owner's domain,
   and can the owner's present account be a member? If not, O1 comes first.
   - **ANSWERED 2026-12-22: not known, so the plan takes the group as missing.** O1 is a required owner
     step before any people line moves to the group: look for the group, create it if it is not there,
     allow members from outside the domain if the owner's account is outside it, add the people, and
     prove one log read through the group before the old `user:` line is removed.
7. **Expiry for an account that a service runs as (limits phase 7).** Example: a custom account on a
   Cloud Run job that publishes to a topic: no sign-in to expire, and the topic takes no condition.
   - A: not allowed; a custom account is a sign-in account, and a runtime need becomes a standard
     kind first.
   - B: allowed, and a weekly run disables the account past its date: needs the disable permission
     that is hard-denied today, and works only if the run runs.
   - C: allowed, with grants only on kinds that take a condition.
   - Recommendation: A. Note: the accounts nobody signs in to that exist today (runtime accounts,
     a signing account, a build runner) are declared centrally; phase 8 needs a standard kind for
     each before those projects can move.
8. **Is a real review gate wanted for the root repo (blocks nothing)?**
   - A: no; the resolved file is a consistency check, the weekly run and the writer list are the
     controls.
   - B: branch protection with required review on the root repo (a paid plan, or a public repo).
   - C: the access side stores a hash of each project's resolved file in the project, and F5-F8
     refuse to write when the committed file does not match it. Every access change then also
     passes the access repo's review. Not designed.
   - Recommendation: A now; C if a gate is wanted without changing the plan.
9. **Limit `repo-admin`'s secret permissions to `<d>-env` names (blocks nothing)?** The four secret
   permissions would move to a role of their own, bound with a secret-name condition (ACCESS ADR-010
   calls this "ruling 22, a later hardening"). Needs an owner run of the role script and a live
   proof that create works under the condition (NOT VERIFIED).
   - Recommendation: yes, after phase 5's audit shows what exists.

### 15a. Answers to the placement review (owner, 2026-12-22)

1. **Project-wide rights of a service's account: A.** The central repo gives the two harmless fixed rights (telemetry, quota) once to every service account of a project. Any other project-wide right, for example Firebase admin, is one line in a short central list with pinned roles.
2. **Jobs, queues and schedules are created by `repo-admin`: A.** The register line holds them, and the service's deploy account gets rights on that one job and queue.
3. **A running account changes owner by hand-over: A.** One owner-approved central run releases the project's app accounts and removes no grant; the project's next run takes them over and writes its grants in that same run.
4. **`repo-admin` may write the access list of jobs and queues: A.** Six permissions, the queue ones in a separate role, with a weekly read-back of every job and queue policy.
5. **Google services are switched on as one standard set for every project: A.** The set is chosen, not copied from live lists. A plain service outside the set needs one central line, a named exception. The right to switch services on is taken from consumer A's shared CI account.
6. **Encryption keys stay central for now: A.** The earlier ruling (R8) stands. A new key is one central change, a named exception. A key grant may name an account the project made.

Point 7 above is **ANSWERED: A, in its new form.** A custom account is only an account that a GitHub job signs in to, and it expires with its sign-in, at most 90 days ahead. An account that a service runs as, or that Google uses, is always a standard kind.

Point 8 above is **ANSWERED: A.** No review gate on the root repo for now: the list of writers and the weekly run are the controls. C stays the option if a gate is wanted later without a paid plan.

Point 9 above is **ANSWERED: yes.** `repo-admin` may manage only secrets named `<d>-env`, by a role of its own with a secret-name condition, after phase 5's audit shows what exists and after a live proof that create works under the condition.

## 16. Evidence index

RW: `scripts/repos_wif_plan.py:68-74, 118-126, 140-142`; `scripts/repos_secrets_plan.py:32-36, 111`;
`scripts/repos_deploy_plan.py:25-27, 177-179, 204`; `scripts/repos_protected.py:15-41`;
`scripts/repos_plan.py:192-197, 245, 284-289, 526-536`; `schemas/repos.v1.json:76-92`;
`.github/workflows/repos-wif-link.yml:203-205, 264-310`;
`.github/workflows/repos-deploy-scope.yml:195-200, 255-262, 428-448`;
`.github/workflows/repos-secrets.yml:214-216, 287-306, 329-340`;
`.github/workflows/env-up.yml:132-134, 152-159, 278-283, 296-302, 344-351, 396-406`;
`.github/workflows/bootstrap-pubsub.yml:741-749, 1063-1085`; `docs/repos-register.md` §2, §6, §12;
`docs/repos-environments.md` NEVER list; `docs/env-up.md` A3, D5.

ENGINE `engine/providers/gcp.py` lines 540, 565-597, 625, 652-673, 1004-1021, 1064, 1148-1178, 1215,
1254-1256, 1298-1299, 1371-1439, 1442-1467, 1500-1504, 1604-1650, 1653-1703, 1811-1850, 2416-2449,
2553-2562, 2665, 2700-2723, 2840-2876; `engine/providers/kubernetes.py:224-226`.

ACCESS: `bootstrap/roles/org/repoAdmin.yaml`; `bootstrap/roles/roles.yaml:58-59, 62-85`;
`bootstrap/provisioner-roles.txt`; `bootstrap/principal-grantable-roles.txt` (header); ADR-008 §2-§4;
ADR-010 amendments 2026-10-20 and 2026-12-16; ADR-012 decision items 2-3; ADR-013 decision items
1-4; `DECISIONS.md` entries 2026-11-13 (IP1) and 2026-11-14 (conditions); consumer A's prod config
lines 265-283 and staging config lines 78-200.

REPORTED, not read by me: where consumer A's test workflow runs, that its root repo is not in the
register, that its test Environment does not exist yet, that its deploy Environment allows `main` and
`v*` tags and its deployer jobs run there.
Not read: ADR-005, ADR-014, ADR-016 beyond their headings; `docs/workflow-contract.md` (the builder of
U8 and U9 reads it before adding an input); `DECISIONS.md` bodies other than the entries named.
