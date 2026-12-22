# Service accounts declared in the project register: plan (2026-12-22, revision 3)

Status: phase 1 is RELEASED (v8.5.0) and proven live once; two sign-ins are still to prove
(section 3). Phases 2 to 9 are a DRAFT: nothing of them is built. This revision works in the owner's
answers of 2026-12-22 (section 15) and the results of the placement review of the same day. No
source, test or CI file was changed by this revision. Nine new open points wait for the owner
(section 16).

**Controlling documents, in this order.** (1) The owner's rule of 2026-12-22 (section 2) and the
owner's answers recorded in sections 15 and 15a. (2) The owner's rulings of 2026-12-22 in
[docs/plans/2026-12-22-service-accounts.md](../docs/plans/2026-12-22-service-accounts.md): core
principle, answers 1 to 6, long-term vision. (3) Google's and GitHub's documented behaviour, as
collected on 2026-12-22. (4) The code as it is today. Where an answer and another answer, or an
answer and the code, do not fit, section 16 lists it as an open point. Nothing is chosen silently.

**Words used.** RW = this repo. ENGINE = the public provisioning-engine repo (paths start `ENGINE:`).
ACCESS = the private access-config repo that pins the engine (paths start `ACCESS:`). "The mode" =
`defaults.accounts: project-owned` ([repos-register.md §12](../docs/repos-register.md#12-the-opt-in-mode-accounts-project-owned)).
"Root repo" = a project's own repo that holds the register and runs as `repo-admin`. "The review" =
the placement review of 2026-12-22, a private file that examined 56 accounts; its results are used
here without names. Consumers are named consumer A to D only; consumer A is the one whose root repo
waits for the test sign-in account. F5 to F9 are the register's features: F5 sign-in link, F6
accounts, F7 deploy scope, F8 secrets, F9 Environments.

**Evidence marks.** VERIFIED = read in source on 2026-12-22, with path:line. DOC = stated by Google's
or GitHub's documentation, not tested live. REPORTED = told to me by the coordinator or by the
review; I did not read that repo or that live system. INFERRED = follows from the others.
NOT VERIFIED = could not be checked; the plan names the check. Section 17 says which lines were read
again for this revision and which are carried over from revision 2.

## 1. Summary (one screen)

**What changes for a project.** Today a new service, caller, secret, job, queue or push signer of a
running project is a pull request in ACCESS and an owner-approved run. At the end of this plan the
project writes it in its own register, and its own run makes the accounts and writes the grants:

1. One entry per service gives its standard accounts: `{cloud_run: api, region, owner, since}` means
   `api-run`, `api-deployer` and the secret `api-env` (phase 4). One more key switches on a standard
   kind: `test_signin` (released), `push_signer` (phase 7a), a job entry with its trigger account
   (phase 8a).
2. No account can be signed in to from every branch of a repo: a deployer only from one GitHub
   Environment (phase 3), a central job account only from a main-only Environment (phase 6a).
3. Every account a service runs as can write logs and traces and use the project's quota without a
   line anywhere (phase 5b). Google services come switched on as one standard set (phase 5c).
4. A project that already runs hands its accounts over to its register in one sitting, with no
   grant removed on the way (phase 8).
5. A one-off account is only an account a GitHub job signs in to, and it stops working by itself
   after at most 90 days (phase 7). People get access through a group for 90 days (phases 5a, 6c).
6. A generated file beside the register shows every derived account and grant, so any change in
   access is a diff (phase 2).

ACCESS is then edited only for a new project or environment, a change of domain, a renewal of
people's access, and the three named exceptions of section 2.

**The phases.**

| Phase | Goal | Repo and release | What the owner does |
|---|---|---|---|
| 1 | test sign-in account from one register key | RW minor, **released v8.5.0** | nothing; consumer A's session sends two sign-in results |
| 2 | generated file of every derived account and grant | RW minor | says "release" |
| 3 | a deployer signs in only from one Environment | RW minor | says "release" |
| 7a | push signer from one register key | RW minor, then ACCESS config | says "release"; removes one live caller line by hand; approves one prune and one retire run |
| 4 | standard accounts derived, hand-listing is an error | RW **major** (v9.0.0) | says "release" |
| 5a | engine writes expiry and secret-name conditions; reads every secret policy | ENGINE minor | says "release"; approves the live proof P-live-2 |
| 5b | home for project-wide rights of a service's account | ENGINE minor | says "release"; approves the live proof P-live-3 |
| 5c | one standard set of Google services | ENGINE minor | says "release"; confirms the list (open point N6) |
| 5d | a key grant may name an account the project made | ENGINE minor | says "release" |
| 6a | early fix: no central account from every branch; registry rights on the one registry | ACCESS config | approves each apply and each prune; runs the role script for two small roles |
| 6b | cross-project registry grant on one repository | ACCESS config | approves one apply and one prune |
| 6c | people through a group, 90 days | ACCESS config, after 5a | creates the group (O1); approves apply and prune |
| 6d | standard set and fixed rights applied to every project | ACCESS config, after 5b and 5c | approves the applies |
| 7 | custom sign-in accounts with a review date | RW minor | says "release" |
| 8a | jobs, queues and schedules from the register | RW minor, ACCESS role files | says "release"; runs the role script |
| 8b | hand-over tools | ENGINE minor (5e), RW minor | says "release" twice |
| 8c | each running project moves to its register | per project | approves one release run and one prune per project |
| 9 | later hardening: `repo-admin` limited to `<d>-env` secrets; Google checks branch and workflow file; log view | ACCESS roles, ENGINE | runs the role script; own plans |

**What the owner must do by hand, and when.**

1. **Now (phase 6a).** Approve the apply of the registry-only grants, then the prune of the
   project-wide registry roles, then one sign-in swap per account, each after the consumer's session
   reports a green run from the new Environment.
2. **At each release.** Say the word. A merge or push never implies a release.
3. **Before phase 6c.** O1: look for the people group, create it if missing, allow outside members
   if needed, add the people.
4. **In phases 5a and 5b.** Approve two live proofs on a staging project (P-live-2, P-live-3).
5. **In phase 7a.** Remove the old signer's one live caller line by hand on the day the register
   drops it; the command is handed over.
6. **Before phase 8a goes live, and in phases 6a and 9.** Run the role script
   (`ACCESS:bootstrap/manage-roles.sh`; only a human Owner applies roles, VERIFIED
   `ACCESS:bootstrap/roles/org/repoAdmin.yaml:14`).
7. **In phase 8c, per project.** Approve the central release run, and later the prune of what is left.
8. **Whenever a named exception of section 2 occurs.** One central change and its apply.

## 2. The owner's rule, and the named exceptions

**The rule (owner, 2026-12-22, word for word).** Once a project is provisioned by infra provisioning,
an update in the infra-provisioning repo would be only for things like a new environment, a change
in domain, etc. Changes in the application itself should not be an infra-provisioning concern.

**What stays central under the rule** (REPORTED, the review): the project, its switched-on Google
services, the sign-in pool, the one image registry's name, and a short fixed set of job accounts
whose lines name no service, topic, queue, secret or service repo. Everything named after a part of
the application is declared in the project's register.

**The named exceptions. An application change still needs one central change in exactly these cases:**

1. **Encryption keys.** A new key is one central change (answer 15a.6; the earlier ruling R8 stands,
   VERIFIED `ACCESS:docs/adr/ADR-016-project-baseline.md:144-149`). The key's grant may name an
   account the project made (phase 5d). Open point N5: today the same key must also be declared for
   production.
2. **A Google service outside the standard set.** One central line (answer 15a.5, phase 5c).
3. **A special project-wide right.** Any project-wide right other than telemetry and quota, for
   example user administration of a sign-in service, is one line in a short central list with pinned
   roles (answer 15a.1, phase 5b).

**Not exceptions, because the rule's own words cover them or they are not application changes:** a new
environment (this includes the cross-project registry grant between two environments, section 9,
phase 6b); a change of domain; the renewal of people's access every 90 days (answer 6); a new standard
kind that needs a new permission on `repo-admin`, which is a change of the platform, made once for
every project.

## 3. Proven, and not yet proven

**Proven live (REPORTED by the coordinator, who read the result back; I ran nothing).** One real
env-up run of consumer A on v8.5.0 made a tester account from `test_signin`. The account carries
exactly one sign-in line, for the named repo and Environment, and holds the read right on its one
secret. Verdict V6 read the Environment's rule with `GITHUB_TOKEN` in a private repo. That closes the
point revision 2 marked NOT VERIFIED; `docs/env-up.md:743-747` still lists it as unmeasured (VERIFIED)
and is corrected by the docs unit of phase 2.

**Still unproven, in the order it blocks work.**

| # | What | Blocks | Who proves it, how |
|---|---|---|---|
| P1-a | one sign-in as the tester from its Environment works | calling phase 1 done | consumer A's session: one green test job |
| P1-b | one sign-in as the tester from a job without the Environment is refused | calling phase 1 done | consumer A's session: one refused job |
| P-live-1 | Google honours an expiry condition on a `principal://` sign-in line | phase 7 | consumer A's session, staging: a throwaway account, past time refused, future time works |
| P-live-2 | the provisioning identity's own granting power accepts a conditional project line | phase 5a | a dry run plus one throwaway line, owner-approved |
| P-live-3 | a project role can be given to the set of all service accounts of a project, by the provisioning identity, for the two fixed roles | phase 5b | one owner-approved apply on a staging project; a new runtime account then writes a log line with no further run |
| P-live-4 | a new push signer needs no token-creator line for Google's Pub/Sub agent | the closed list of phase 7a | consumer A's session, staging: one delivered push signed by the new signer |
| P-live-5 | `repo-admin` can still create a `<d>-env` secret under a secret-name condition | phase 9 | staging, after the role script |
| P-live-6 | names and launch stage of the job, queue and schedule permissions; whether a schedule has an access list of its own | the role files of phase 8a | read-only `roles describe` by the owner account |
| P-live-7 | whether the generated secret-name condition equals the one hand-made conditional line | taking that line over in phase 5a | compare in a dry run; else it stays human-managed |
| also | the group of answer 6 exists; the registry grants of phase 6a are applied; the plans of consumers B to D allow no branch protection; GitHub's new subject form for repos created after 2026-07-15 | 6c; 6a; section 14; phase 1 limit (d) | O1; a read-back; each consumer's session; the first affected sign-in fails closed |

## 4. Order of the phases, what runs side by side, what a project gains

**Order, with the reason.**

1. **Phase 6a now, beside everything.** It closes the widest hole that exists today: central job
   accounts that any branch can sign in to. It is config only and waits for no release.
2. **Phases 2 and 3 next.** 3 closes the same hole for deployers. 2 must exist before the major (4)
   and before custom accounts (7), which both lean on the file. They share one file: the F5
   workflow gets an input from each. So phase 2's unit U9 runs after phase 3's unit U11; every
   other unit of the two runs side by side.
3. **Phase 7a after 3.** It shares the derive and validator files with 3, so the two run one after
   the other. It is the first real move of an account out of ACCESS, and it proves the pattern (new
   name, overlap, hand-removed old line) on one small account.
4. **Phase 4 (the major) after 2, 3 and 7a.** A major is the only place where hand-listing becomes an
   error; every kind that exists by then is derived in one step, and the resolved file shows that
   nothing else changed.
5. **Phase 5 in the ENGINE, beside all RW phases.** Inside it the order is 5a, 5b, 5c, 5d: all four
   change one shared file (`ENGINE:engine/providers/gcp.py`), so they run one after the other, each
   its own minor release. 5b must be released before any hand-over, because a runtime account that
   moves would otherwise lose telemetry.
6. **Phases 6b, 6c, 6d.** 6b can run today. 6c waits for 5a and O1. 6d waits for 5b and 5c.
7. **Phase 7 when a project asks for a custom account.** It waits for 2 and P-live-1. No project has
   asked (NOT VERIFIED); the long-term vision is that there are none.
8. **Phase 8 last.** 8a (job kind) needs the owner's run of the role script. 8b (hand-over tools)
   needs 4, 5b and 8a's design. 8c moves one project at a time, the project with jobs only after 8a.
9. **Phase 9 after phase 5a's audit** shows which secrets exist; its other two parts wait for nothing
   and nothing waits for them.

**Side by side.** RW, ENGINE and ACCESS work never waits on each other except where the table of
section 1 says "after". Inside RW every phase changes the derive and validator files, so the RW phases run
one after the other; the one exception is phase 2, whose generator and F1 units (U7, U8) run
beside phase 3. Inside the ENGINE: nothing, one file. Per project in 8c: never two projects at once.

**What a project gains from each phase.**

| Phase | Gain |
|---|---|
| 1 | a test job can read one service's settings without a hand-made account or a central change |
| 2 | every change in access, also one caused by a new version of RW, is a visible diff |
| 3 | a branch of a service repo can no longer deploy or read `<d>-env` |
| 7a | a new push receiver needs no central change; the signer can call one service only |
| 4 | a new service is one entry; nobody lists accounts by hand |
| 5a | people's access ends by itself; every secret policy is read daily |
| 5b | a new service has logs and traces at once; a special right is one reviewed line |
| 5c | a new project has its services on from birth; no CI account can switch services on |
| 5d | an application in the mode can use a key at all (today nobody can grant it) |
| 6a | no central job account can be used from a branch; the clean-up account cannot touch a second registry |
| 6b | another environment reads one registry repository, not every one of the project |
| 6c | no person holds a lasting grant |
| 6d | the same services and rights in every project, from one list |
| 7 | a one-off need gets an account that cannot outlive its review date |
| 8a | a new job, queue or schedule needs no central change |
| 8b, 8c | a running project owns all its application accounts; ACCESS holds only the fixed set |
| 9 | a writer of the root repo can no longer reach secrets outside `<d>-env`; Google itself checks the branch |

## 5. What cannot be built as the notes say, and what the answers did with it

| # | The notes or an answer say | What stops it | Evidence | Where it went |
|---|---|---|---|---|
| C1 | Answer 4: every sign-in is limited to repo + branch + Environment, plus the workflow file | A sign-in member matches one attribute. The link maps only subject, repository and owner. With an Environment, GitHub's default subject carries the Environment instead of the branch | VERIFIED `ENGINE:engine/providers/gcp.py:568`; DOC | **Answered (15.3): A now, C later.** Google checks repo + Environment, GitHub's Environment rule checks the branch (phases 1 and 3). A second provider that lets Google check branch and file is phase 9; nothing waits for it |
| C2 | Answer 4: every project-wide grant carries a condition limiting it to named resources | A name condition never matches Cloud Run, Artifact Registry, Pub/Sub, Tasks, Scheduler, Monitoring, Trace or service accounts. Log entries cannot be named either | DOC | **Answered (15.4): A now, B later.** Such a grant is a custom role with exactly the permissions needed, on a short named list pinned by a test (phases 5b, 6a). It is a named exception to answer 4. Secrets do take a name condition (phase 5a). Log reading by a log view is phase 9 |
| C3 | Answer 4: every grant of a custom account carries an expiry condition | Pub/Sub topics and subscriptions and Tasks queues take no condition; Artifact Registry is treated as not supported | DOC | Expiry on the sign-in covers them (phase 7). **Answered (point 7): A.** An account nobody signs in to is never a custom account; it is a standard kind |
| C4 | Answer 3: a switch only after a dry run with zero changes | Hand-written descriptions cannot be derived; a service without `env_secret: true` has no secret today | VERIFIED ([repos-service-accounts.md](../docs/repos-service-accounts.md), [repos-secrets.md](../docs/repos-secrets.md)) | **Answered (15.1: C; 15.2: A with an opt-out)**, both in phase 4. What "zero changes" then means is open point N8 |
| C5 | Answer 3: `{cloud_run: api}` alone gives deployer, runtime account and secret | Answer 4 needs the name of an Environment; answer 15.1 adds owner and date | the answers | `defaults.environment` (phase 3); `owner` and `since` on the entry (phase 4). The entry is no longer the service name alone |
| C6 | Answer 6: unverified whether an expiry works on a grant on a service account | Accounts and groups are on Google's list. Not documented: a condition on a `principal://` member | DOC | People: buildable (5a). Sign-in expiry: P-live-1 first (phase 7) |
| C7 | Answer 1: a project-wide need of a register account is declared in the access config | The engine has no key for it, and its audit fails any project role on such an account, also one given to the set of all service accounts | VERIFIED `ENGINE:engine/providers/gcp.py:2416, 2446-2449` | **Answered (15a.1): A.** Built in phase 5b. Revision 2 said "not built"; that is superseded |
| C8 | Answer 3a: a change in access appears as a diff in the pull request | Nothing forces a pull request where main is unprotected | ACCESS ADR-013 item 4; [repos-register.md §11](../docs/repos-register.md#11-branch-protection--not-supported-yet) | **Answered (point 8): A.** No review gate for now. The resolved file is a consistency check; the list of writers and the weekly run are the controls (section 14) |
| C9 | Answer 15a.6: a key grant may name an account the project made | In the mode no central entry may be a `-run` or `-deployer` account or carry `resource_roles`, and a foreign member may only get registry grants. So today nobody can grant such an account a key, a queue, a job or another secret | VERIFIED `ACCESS:tests/test_configs.py:1562-1564`, `ENGINE:engine/providers/gcp.py:1255` | Phase 5d for keys. Jobs and queues: phase 8a. Another secret: every application secret becomes a `<d>-env` (phase 8c) |
| C10 | Answer 15a.3: the project's next run takes the accounts over | Nothing adds the marker to an existing account, on purpose; F6, F7 and F8 refuse an account without it | VERIFIED `docs/repos-register.md:1270-1272`, `docs/repos-deploy-scope.md:61`, `docs/repos-secrets.md:81-85` | Phase 8b supersedes that rule, by name (section 6) |
| C11 | Answers 15a.2 and 15a.4: `repo-admin` creates jobs, queues and schedules and writes job and queue policies | `repo-admin` holds 14 permissions and none on a job, a queue or a schedule | VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml:21-35` | Phase 8a, with an owner run of the role script. "Six" is open point N3 |

## 6. Why things are the way they are, and what this plan does with each

Each change to an existing rule says **reuse**, **supersede** (naming the earlier decision and why
its reason no longer holds) or **keep**.

| Existing rule or mechanism | Why it exists | This plan |
|---|---|---|
| In the mode the register lists `<d>-run` and `<d>-deployer` with descriptions (rules 7, 8; v8.2.0) | Every account says what it is for and who owns it | **Supersede** in phase 4 (answer 3). The reason is kept by answer 15.1: owner and date go in the entry and into the derived description |
| F5 links the whole repo (VERIFIED `scripts/repos_wif_plan.py:154`) | The first form built | **Supersede** in phases 3 and 4 (answers 4 and 15.5). Until then any branch of a service repo can sign in as its deployer and read `<d>-env` |
| F5 "never removes a binding" ([repos-wif-link.md](../docs/repos-wif-link.md)) | A wrong removal locks a repo out | **Superseded narrowly** in phase 1 for a tester's own retired or replaced line (released); again in phase 3 by a `prune` input like F8's |
| F8 removes only with `prune: true`; env-up always passes `prune: false` (VERIFIED `.github/workflows/env-up.yml:351`) | No prune by default | **Superseded narrowly** in phase 1 for a tester marked `retire: true` (released) |
| F5, F7, F8 refuse a policy that carries a condition (VERIFIED `.github/workflows/repos-wif-link.yml:221-223`, `repos-deploy-scope.yml:195-200, 255`, `repos-secrets.yml:218-222`) | A conditional line would read as held while access is refused | **Supersede** in phase 7; closes `TODO.md:"IAM conditions"` |
| The engine writes only unconditional bindings | Simplicity; ACCESS decision 2026-11-14 rules "engine to support conditions" | **Reuse** that ruling (phase 5a) |
| `wif_subjects` = repo + Environment by subject (VERIFIED `ENGINE:engine/providers/gcp.py:587-597`) | A pull-request branch must not use a powerful account | **Reuse** the same member form in F5; `wif_repos` is retired in phase 6a (answer 15.5) |
| ADR-012: the fleet's write identities use a second pool whose member is the workflow reference (repo, file, branch) | A mapping change reaches every workflow | **Reuse** as the form of phase 9 (answer 15.3, option C) |
| ADR-012: the fleet's own read identity is usable from any branch (VERIFIED `ACCESS:docs/adr/ADR-012-fleet-identities-read-any-branch-write-main.md:46`) | Dry runs on a pull request of the access repo; it holds no write permission | **Not decided here.** Answer 15.5 says no account signs in from every branch, read-only ones included: open point N9 |
| Hard deny: no role carries account delete, undelete or disable, a key or token permission, nor any pool or provider permission (VERIFIED `ACCESS:bootstrap/roles/roles.yaml:44-60`; ADR-010, 2026-10-20) | These mint credentials or widen trust | **Keep.** No phase needs one. Open point N4 asks about one read |
| `repoAdmin` is pinned to exactly its permission list; its `setIamPolicy` lines are exemptions (VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml:11-14`, `ACCESS:bootstrap/roles/roles.yaml:71`) | Policy-writing permissions are banned by default | **Reuse** in phase 8a: each new permission is added to the role file, the pin and the role test in one change |
| The fleet's own queue-policy role is a separate role, because two of its permissions are at TESTING stage (VERIFIED `ACCESS:bootstrap/provisioner-roles.txt:48-53`) | Google may withdraw them; a role that holds them may then fail to update | **Reuse** (answer 15a.4): `repo-admin`'s queue permissions go in a role of their own |
| ADR-008: `principals:` accepts `user:` or `group:` | One person needed logs | **Supersede** (answer 6): group only, with expiry (phases 5a, 6c) |
| `foreign_members` may carry project-wide `roles` | Older than the repository form | **Supersede** by a config test (answer 5, phase 6b) |
| One source per cross-project grant (VERIFIED `ENGINE:engine/providers/gcp.py:1406-1409`) | Two sources drift apart | **Keep**; phase 6b's order follows it |
| The engine's audit: a project-made account may hold no project role, and neither may the set of all service accounts (VERIFIED `ENGINE:engine/providers/gcp.py:2416, 2446-2449`) | The register reads no project-level policy, so the engine does | **Supersede narrowly** in phase 5b (answer 15a.1): two pinned roles on the set and the listed special rights are expected; every other project role stays a finding |
| ACCESS test: a config in the mode names no `-run` or `-deployer` account and carries no `resource_roles` (VERIFIED `ACCESS:tests/test_configs.py:1562-1564`) | The application's accounts belong to the project | **Supersede narrowly** in phases 5b and 5d: two new keys may name a project-made account, each with pinned roles. The test then pins those two keys instead of forbidding every mention |
| S3: the central repo provisions the Google services and the top-level accounts (VERIFIED `ACCESS:DECISIONS.md:418`) | The root repo builds on them | **Reuse** (answer 15a.5): one central standard set |
| S4: letting `repo-admin` grant project-wide roles from a short list was left out "until the first account needs one" (VERIFIED `ACCESS:DECISIONS.md:419`) | No account needed one | **Keep parked.** The first need is here, and answer 15a.1 gives it a central home instead. `repo-admin` gets no project-level granting power |
| R8: keys are created centrally, not by a register workflow (VERIFIED `ACCESS:docs/adr/ADR-016-project-baseline.md:144-149`) | Fewer moving parts; one ordered run | **Reuse** (answer 15a.6) |
| Keys must match exactly between a stage and a prod config; services may differ by a named exception (VERIFIED `ACCESS:tests/test_configs.py:941-950`) | Parity of the two environments | **Not decided here:** open point N5 |
| Nothing adds the marker to an existing account, "on purpose: that would be adopting an account another side may own" (VERIFIED `docs/repos-register.md:1270-1272`; v8.2.0) | Two sides must never write one account | **Supersede** in phase 8b (answer 15a.3). The reason no longer holds for an account the other side has released itself, in an owner-approved run: the take-over accepts only an account that carries that release tag |
| The mode is set for a whole register and a whole config, not per account (VERIFIED `docs/repos-register.md:888-890`, `ENGINE:engine/providers/gcp.py:2817-2827`) | Each project has one place that defines its accounts (answer 2) | **Keep.** So a project moves all at once (phase 8c) |
| F7 reports an extra caller line and never removes it (VERIFIED `docs/repos-deploy-scope.md:126-133`) | A wrong removal breaks a caller | **Keep** in phase 7a: a person removes the old signer's line |
| The engine's secret audit is skipped in the mode (VERIFIED `ENGINE:engine/providers/gcp.py:2553-2562`) | Its expected policy came from `deployed_by`, which the mode has not | **Supersede** in phase 5a: a list-based audit (section 14) |
| env-up's doctor runs before F9 (VERIFIED `.github/workflows/env-up.yml:280`) and names no Environment | Fail early, create nothing by accident | **Keep**; the Environment check is verdict V6 |
| F6 reports `unregistered-account`; the weekly `report_only` run ([repos-register.md §12.8](../docs/repos-register.md#128-report_only-and-the-weekly-run)) | A leftover must be noticed | **Reuse** for every new kind, and for jobs and queues (phase 8a) |
| `bootstrap-pubsub` is the one writer of topic and subscription policies | One writer per policy | **Reuse**: phase 7a changes who signs, not who writes |

## 7. The walk: empty project to running service to release

Every step is safe to run again: a second run finds everything in place and writes nothing.

**What the owner provides, once per project**

1. A GCP project with billing, a GitHub org with the automation App installed, and a decision on who
   may push to the root repo (that list is the real gate on `repo-admin`, section 14).
2. The access config with `accounts: project-owned`, merged; then the provisioning run (dry run, read,
   apply). It creates `repo-admin` (sign-in only from the `repo-admin` Environment of the root repo),
   the sign-in pool and provider and the fixed job accounts. From phase 5c it switches on the standard
   set of Google services; from phase 5b it gives telemetry and quota to every service account of
   the project.
3. Any GitHub Environment in a repo that the register does not list, made by hand with a branch or
   tag rule (`repo-admin`; the main-only Environment of the fixed job accounts; a test Environment of
   the root repo), and in it every secret its jobs read.
4. From phase 6c: the people group (O1).
5. The secret values, pasted into the GitHub Environment after step 8.

**What the automation does, in order** (env-up runs steps 7 to 13 in one call)

6. A change of the register: F1 validates it and, when asked, compares the resolved file (phase 2).
7. F9 creates the Environments and branch or tag rules of the repos the register lists.
8. F6 creates every derived account (`<d>-run`, `<d>-deployer`, `<d>-tester`, from phase 7a
   `<d>-push`, from phase 8a a job's trigger account) and every custom account.
9. F5 writes the sign-in line on each account that is signed in to from GitHub.
10. F7 creates each service once and writes who may deploy it, act as it and call it.
11. F8 creates `<d>-env` and writes its whole reader list.
12. From phase 8a: the job feature creates each job, queue and schedule and writes who may run the
    job and add to the queue.
13. The verdict reads back, and checks every sign-in Environment exists with a rule (V6).
14. The service repo's own workflow syncs the secret value, builds and deploys; its release workflow
    promotes the built image. Nothing in this plan changes either.
15. Every week the project's weekly caller runs the features in `report_only`: it reads live state
    and fails on anything the register does not explain, on an expired custom account and on a stale
    resolved file.

**What still needs a central change afterwards:** section 2, nothing else.

## 8. Keys, by phase

All register keys below are refused outside the mode (answer 2), with today's text
`<key> needs defaults.accounts: project-owned`. Open point N7 asks whether `environment` should be the
one exception. Key names and suffixes are plan choices unless an answer fixed them; say no to change
them.

### 8.1 The register

```yaml
defaults:
  mode: enforce
  accounts: project-owned
  environment: stage              # phase 3: the Environment whose jobs may sign in as a deployer

repos:
  - name: api
    deploys:
      - cloud_run: api
        region: europe-west1
        owner: payments team      # phase 4 (answer 15.1): shown in every derived description
        since: 2026-12-16         # phase 4 (answer 15.1)
        # env_secret: false       # phase 4 (answer 15.2): the only reason left to write this key
        # environment: stage      # phase 3: per-service override of defaults.environment
        test_signin: {repo: project, environment: e2e}    # phase 1, released: derives api-tester
        push_signer: {creator: pubsub-provisioner}        # phase 7a: derives api-push
      - cloud_run_job: nightly-report                     # phase 8a, a sketch: derives nightly-report-invoker
        region: europe-west1
        runs_as: api-run
        queue: nightly-report
        schedule: "0 3 * * *"
        enqueued_by: [api-run]

custom_accounts:                  # phase 7; debt, listed every week
  - name: report-exporter
    description: "Exports the weekly report; no standard kind covers it yet (owner: data team)"
    review_by: 2027-03-15         # required; sign-in and grants stop at 00:00 UTC on this date
    sign_in: {repo: api, environment: stage}
    grants:
      secrets: {api-env: [secretmanager.secretAccessor]}
      run_services: {api: [run.invoker]}
```

| Key | Type | Phase | Effect |
|---|---|---|---|
| `deploys[].test_signin` | `{repo, environment}`, optional `retire: true` | 1, released | derives `<d>-tester` ([repos-register.md §13](../docs/repos-register.md#13-test-sign-in-accounts-test_signin)) |
| `defaults.environment`, `deploys[].environment` | Environment name; the entry's wins | 3 | the Environment of the repo that holds the entry whose jobs may sign in as `<d>-deployer` |
| `deploys[].push_signer` | `{creator: <account>}`, optional `retire: true` | 7a | derives `<d>-push`, which may call that one service; `creator` may attach it to a subscription |
| `deploys[].owner`, `deploys[].since` | text up to 60 bytes; a date `YYYY-MM-DD` | 4 | required in the mode from the major; built into the description of every account derived from the entry |
| `deploys[].env_secret` | boolean | 4 | default becomes `true` in the mode; `false` turns the secret off for that service |
| top-level `service_accounts`, `repos[].gcp.service_accounts` | | 4 | must be absent in the mode |
| `custom_accounts[]` | list of objects | 7 | phase 7 |
| `deploys[].cloud_run_job` with `runs_as`, `queue`, `schedule`, `enqueued_by` | to be designed | 8a | a job, its queue and schedule, and its trigger account |
| `defaults.adopt` | `true` | 8b | the next enforce run takes over accounts that carry the central release tag |

**What the validator does not check.** It reads one file. With env-up's `deploy_register_path` the
`environments` lists sit in another file than the `deploys` (VERIFIED `.github/workflows/env-up.yml:302`),
and a repo outside the register has no list at all. So no rule requires an Environment to be listed,
and none forbids tag rules (consumer A's deploy Environment allows `main` and `v*` tags on purpose,
REPORTED). Whether the Environment exists with a rule is checked live, by verdict V6.

### 8.2 The access config (ENGINE keys, phase 5)

```yaml
project:
  accounts: project-owned
baseline:
  apis: standard                       # 5c: the one set; a list stays valid until the engine's next major
  extra_apis:                          # 5c: named exception 2, one line each
    - {api: translate.googleapis.com, reason: "the api service translates user text"}
  kms:
    - {id: app/tokens, users: [api-run]}   # 5d: named exception 1; api-run is made by the project
runtime_rights:                        # 5b
  all_accounts: [<telemetry role>, <quota role>]   # for every service account of the project; pinned by a test
  special:                             # named exception 3, one line each
    - {account: api-run, role: <a role on the pinned list>, reason: "the api manages sign-in users"}
principals:                            # 5a
  - member: group:gcp-log-readers@example.org
    granted: 2026-12-22                # the dated line; access stops 90 days later
    days: 90                           # optional, 1-90
    resource_roles:
      service_accounts:
        log-reader: [iam.serviceAccountTokenCreator]
service_accounts:
  - {name: api-run, handover: release}     # 8b (engine part 5e): released to the project, nothing removed
```

### 8.3 Validator rules that are not built yet

Form as today: `error: <who>: <text>`, every broken rule listed, exit `1`, no plan. They live in
`repos_plan.validate_accounts_mode`. Rules 1 to 19 exist (VERIFIED `scripts/repos_plan.py:266-392`,
`docs/repos-register.md:930-937`). Each rule below takes the next free number when it is built.

| Id | Refused | Text after `error: <who>: ` | Phase |
|---|---|---|---|
| E1 | `environment` (entry or defaults) that fails `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$` | `<where>.environment holds <json>: want the name of a GitHub Environment` | 3 |
| S1 | `push_signer` that is not an object with `creator` (and optionally `retire`), or whose `creator` fails the account pattern or is a derived name | `deploys[i].push_signer holds <json>: want {creator: <the account that creates the push subscription>}` | 7a |
| S2 | `<d>-push` shorter than 6 or longer than 30 characters | `<d>-push is <n> characters; a derived account id must be 6-30` | 7a |
| S3 | a name ending `-push` in `service_accounts`, in a repo's `gcp.service_accounts` or in `also_deployed_by` | `<name> is a standard account, derived from push_signer; remove this line` and `deploys[i].also_deployed_by holds <name>: a push signer calls one service and nothing else` | 7a |
| S4 | a second `push_signer` for one `cloud_run` name | as rule 19, with `push_signer` | 7a |
| M1 | any `service_accounts` or `gcp.service_accounts` entry, in the mode | `<name> is a standard account, derived from deploys; remove this line (repos.resolved.yaml shows what is derived)` | 4 |
| M2 | a `cloud_run` entry with no `environment` and no `defaults.environment` | `deploys[i] has no environment and defaults.environment is not set: a sign-in is never open to a whole repo` | 4 |
| M3 | a `cloud_run` entry without `owner` or `since`, or with an `owner` that is empty, over 60 bytes or holds `(`, `)` or a line break, or a `since` that is not a date or lies in the future | `deploys[i] needs owner: <team> and since: <YYYY-MM-DD>: they are shown in the description of its accounts` | 4 |
| M4 | `test_signin` on an entry with `env_secret: false`. Replaces rule 13 | `deploys[i].test_signin is refused with env_secret: false: the account exists only to read <d>-env` | 4 |
| X1 | `custom_accounts[i].name` that fails the account pattern, ends `-run`, `-deployer`, `-tester`, `-push` or `-invoker`, equals `repo-admin`, or repeats | `custom_accounts[i].name holds <name>: want a unique 6-30 character account id that is not a standard account name` | 7 |
| X2 | `description` missing, empty, over 240 bytes, or starting with the marker | today's rule 9 and 10 texts | 7 |
| X3 | `review_by` missing or not `YYYY-MM-DD` | `custom_accounts[i].review_by is required: the date this account is reviewed and its access stops` | 7 |
| X4 | `review_by` more than 90 days after the run's date | `custom_accounts[i].review_by is <n> days ahead, the limit is 90` | 7 |
| X5 | `sign_in` missing or not `{repo, environment}` as in rule 12 | `custom_accounts[i].sign_in must name a repo and one of its Environments (an account that a service runs as, or that Google uses, is always a standard kind)` | 7 |
| X6 | a `grants` kind other than `secrets` and `run_services` | `custom_accounts[i].grants.<kind> is not available: <where>`; `<where>` is `a topic or subscription grant goes in the bootstrap-pubsub manifest`, `a project-wide right goes in the access config`, or `no writer holds the permission for this kind yet` | 7 |
| X7 | a secret that is not a registered `<d>-env`, or a role other than `secretmanager.secretAccessor`; a service not in the register, or a role other than `run.invoker` | `custom_accounts[i].grants holds <role> on <resource>: only secretmanager.secretAccessor on a registered <d>-env and run.invoker on a registered service` | 7 |
| X8 | `also_deployed_by` or `invokers` holding a custom account's name | `deploys[i].<key> holds <name>: a custom account gets access only through its own grants, with its review date` | 7 |

A `review_by` in the past is not refused (the register would become unusable on the day it passes):
the planner plans no grant for that account and emits `expired-account`, which fails the weekly run.
The rules of the job kind (phase 8a) and of `adopt` (phase 8b) are written in those phases' specs.

## 9. The phases

Each phase runs in this order: documents, then failing tests (seen failing), then code. One release
per phase. Every unit owns its files; no two units of one wave touch one file. In RW a test is a
function marked `@case` in a `tests/run_*_tests.py` file (VERIFIED `tests/run_repos_derive_tests.py:17`);
RW is public, so its suites run in GitHub CI, not on a laptop.

### 9.1 Phase 1: the test sign-in account (RELEASED, v8.5.0)

**Goal.** A project switches on a test sign-in account for one service with one register key.

**Repo, release, owner step.** RW, minor v8.5.0, released (VERIFIED: tag `v8.5.0` is an ancestor of
this branch). No new permission, no role script, no apply by the owner.

**Where it is specified now.** [repos-register.md §13](../docs/repos-register.md#13-test-sign-in-accounts-test_signin)
and its §13.7 for the settled details; rules 12 to 19 (VERIFIED `docs/repos-register.md:930-937`); the
derive module (VERIFIED `scripts/repos_derive.py:22-34`); verdict V6 (VERIFIED
`actions/env-up/verdict.sh:36-70`, `.github/workflows/env-up.yml:405`). The pages are the source of
truth; this section keeps only what later phases build on.

| Part | Value | Writer | Read back by |
|---|---|---|---|
| account | `<d>-tester`, description `[project-owned] Test sign-in account of <d> (standard kind test_signin; derived by the register, do not edit)` | F6 | F6 |
| sign-in | on the tester's policy, exactly one line: `roles/iam.workloadIdentityUser` for the subject `repo:<org>/<repo>:environment:<env>` of the project's pool | F5 | F5; any other line is `unregistered-binding` |
| secret | on `<d>-env`: `roles/secretmanager.secretAccessor` for `<d>-tester` | F8 | F8; any other line is `drift` |
| branch or tag rule | the Environment's own rule in GitHub | F9 if the register it reads lists that repo and Environment; else a person | verdict V6 |

**What later phases reuse from it.** (1) One function, `derive(reg)`, is the list every feature reads.
(2) A derived account's mode is the mode of the repo that holds the `deploys` entry. (3) Switching a
kind off is a register line (`retire: true`), which lets F5 and F8 remove exactly the kind's own
lines without the `prune` input; F6 then reports `retired-account`, a warning that never fails a run.
(4) An account with a derived name but without the marker is refused by F5, F6 and F8. (5) Each
apply step checks the plan a second time against files the Plan step wrote from the register
(`owned.json`, `testers.json`), never against the plan itself. (6) A changed `repo` or `environment`
adds the new sign-in line and removes the old one in the same run.

**Proven live, and what is still to prove.** Section 3: the account, its one sign-in line, its one
grant and V6's read are proven by one real run (REPORTED). P1-a and P1-b are open: one sign-in from
the Environment, one refused without it. Consumer A's session sends both results.

**What consumer A still does.** In the test job: set the Environment, `id-token: write` and the tester.
Its job mints an App token for the checkout of another repo before the Google sign-in, from a key
that exists only in two other Environments (REPORTED). In the new Environment that secret is empty
and the job stops before it signs in. Two ways, the consumer's choice: (a) put the App key in the new
Environment too, which places a key that can mint `administration: write` tokens in a third
Environment (section 14); or (b) give that one checkout a narrower, read-only credential for the one
repo and keep the App key where it is. **We recommend (b).**

**Found by the live run, owed.** env-up's doctor cannot read the sign-in pool as `repo-admin` and
warns `CANNOT-VERIFY pool` in every run (REPORTED live; the check is VERIFIED at
`actions/env-up/doctor-gcp.sh:169-177`, and no pool permission is in the role, VERIFIED
`ACCESS:bootstrap/roles/org/repoAdmin.yaml:21-35`). Open point N4.

**Limits, stated.** (a) The tester reads the whole `<d>-env` blob. (b) The branch is checked by GitHub,
not Google, until phase 9. (c) Whoever can push to the named repo's allowed branch can sign in; on an
unprotected main that is every writer of that repo. (d) NOT VERIFIED: GitHub says repos created after
2026-07-15 use a subject with owner and repo ids; the sign-in then fails closed. (e) Only a register
in the mode can use the kind. (f) From phase 5b the tester, like every account of the project, can
also write logs and traces (open point N1).

**Going back.** An older pin ignores the key in silence: F6 then reports the tester as
`unregistered-account`, F8 its line as `drift`, F5 does not look, and the account keeps working. So
retire the tester first, then pin back. env-up, the weekly caller and any direct caller of F5 to F8
move to one version in one change.

### 9.2 Phase 2: the generated file

**Goal.** A generated file beside the register lists every derived account, each grant and each
narrowing rule, so any change in access is a diff.

**Repo, release, owner step.** RW, minor. The owner says "release". No role script, no apply.

**What it is, and is not.** A consistency check and a review aid. It is **not** a gate where the
root repo's main is unprotected: whoever pushes the register can push the file with it. The owner
answered point 8 with A: no review gate for now. Option C of that point (the access side keeps a
hash of each project's file) stays the way to a gate without a paid plan.

**Name and generator.** `repos.yaml` gives `repos.resolved.yaml`, beside it.
`scripts/repos_resolve.py --register <file> [--check <resolved file>]` prints the file; with `--check`
it exits `1` after a unified diff. It reads only the register: no cloud, no clock.

```yaml
# GENERATED from repos.yaml by repos-register. Do not edit: change repos.yaml and regenerate.
version: 1
rules: 1                      # raised only when a release changes what is derived
accounts:
  - name: api-deployer
    kind: deployer            # run | deployer | tester | push | job-trigger | custom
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

Before phase 3 a deployer shows `sign_in: {repo: ..., whole_repo: true}`. The file shows only what
the register derives. It does not show the two fixed project-wide rights of phase 5b, which the
access side gives; the page says so in one sentence.

**Stable ordering.** `accounts` by `name`; `grants` by (`on`, `role`); `secrets` by `name`; `readers` sorted;
keys in the fixed order shown; LF; one trailing newline; no date, no version of this repo, no project
id or number. A release that changes nothing in access changes nothing in the file.

**Checks, all off until asked for.**

- F1 gains the input `resolved` (default `''` = off). When set it runs `--check`; on a difference it
  fails with `::error::<file> is stale: it does not match what this version derives from <register>`
  and prints the diff and the whole expected file in the summary.
- F5, F6, F7 and F8 gain the input `resolved_check` (default `false`). When `true`, a run that could
  write stops before reading live state:
  `error: register: <file> is stale; regenerate and commit it before any change is applied`.
- env-up gains the same input and passes it to its four calls; it calls them with a fixed input list
  (VERIFIED `.github/workflows/env-up.yml:302, 319, 334, 350`), so without this the check could not be
  reached from env-up.
- A `report_only` run never stops on a stale file. It reads live state as today and adds one finding,
  `stale-resolved-file`, which fails the run after the summary.
- In the major (phase 4) both checks are always on for a register in the mode.

**Files.** U7: `scripts/repos_resolve.py`, `tests/run_repos_resolve_tests.py`, `tests/fixtures-resolved/`
(all new; VERIFIED none exists), the `Makefile` target line. U8:
`.github/workflows/repos-register-check.yml`, `docs/repos-register-check.md`, `catalog.json`. U9: one
composite action `actions/repos-resolved-check/` (new), its call in the four workflows,
`.github/workflows/env-up.yml`, `tests/run_env_up_tests.py`. U0 (documents): below.

**Documents first.** `docs/repos-register.md` (a new section "The resolved file", the input tables),
`docs/repos-register-check.md`, `docs/env-up.md` (the input; and the correction of its lines 743-747:
the `GITHUB_TOKEN` read is now measured), `README.md`, `DECISIONS.md`. The builder of U8 and U9 reads
`docs/workflow-contract.md` before adding an input.

**Failing tests next.**

| Test | Proves |
|---|---|
| `resolve_golden_three_registers` | the bytes for a register with one service, with a tester, and with two repos are exactly the golden files |
| `resolve_key_order_does_not_matter` | the same register with its keys in another order gives the same bytes |
| `resolve_check_fails_on_one_character` | `--check` exits `1` and prints the diff for a one-character edit |
| `resolve_reads_no_clock_and_no_cloud` | two runs on different days give the same bytes; no network call is made |
| `stale_file_stops_enforce_before_any_read` | with `resolved_check: true` an enforce run stops with the error text before the first cloud read |
| `stale_file_ignored_when_check_is_off` | the same run proceeds with `resolved_check: false` |
| `report_only_with_stale_file_still_plans` | a `report_only` run plans as today and ends red with `stale-resolved-file` |
| `env_up_passes_resolved_check` | env-up hands the input to all four calls |

**Implementation steps.** U0, then U7; then U8 and U9 side by side.

**Proven live by.** Consumer A commits the file, sets the two inputs, and one env-up run is green;
then a one-line edit of the register without the file makes F1 red in a pull request.

**Going back.** Drop the inputs. The file is inert until an input asks for it.

### 9.3 Phase 3: a deployer signs in only from one Environment

**Goal.** No branch of a service repo can sign in as its deployer: only jobs of one GitHub Environment
can.

**Repo, release, owner step.** RW, minor. The owner says "release". No new permission (the removal
uses the `setIamPolicy` on accounts that `repo-admin` holds, VERIFIED
`ACCESS:bootstrap/roles/org/repoAdmin.yaml:28`).

**The answers worked in.** Until phase 9, Google checks the repository and the Environment, and
GitHub's Environment rule alone checks the branch; no other phase waits for more (answer 15.3). No
account signs in from every branch, read-only ones included. A dry run that needs a cloud identity
runs on `main`, after the merge or by a manual run; pull-request checks do without one (answer 15.5).
So the pages of this phase tell a project to move its deploy jobs into the Environment and to drop
any cloud sign-in from pull-request jobs.

**Design.** With `defaults.environment` or the entry's `environment` set, F5 wants on `<d>-deployer` the
one subject line `repo:<org>/<repo>:environment:<env>` of the repo that holds the entry, the member
form the engine uses for `wif_subjects`. The whole-repo line then is `drift`. F5 gains the input
`prune` (default `false`): only in `enforce` with `prune: true` it plans `remove-wif-binding` for a
whole-repo member of this project's own pool on an account F5 owns; the apply step checks that
again. F9 gains `report_only` (VERIFIED it has none today: 0 matches in
`.github/workflows/repos-environments.yml`, against 10 in `repos-secrets.yml`) and joins the weekly
caller, so a widened Environment rule is seen weekly.

**Files.** U10: `scripts/repos_derive.py`, `scripts/repos_plan.py`, `schemas/repos.v1.json`,
`tests/run_repos_derive_tests.py`, `tests/run_repos_plan_tests.py`. U11: `scripts/repos_wif_plan.py`,
`.github/workflows/repos-wif-link.yml`, `tests/run_repos_wif_plan_tests.py`. U12:
`scripts/repos_env_plan.py`, `.github/workflows/repos-environments.yml`,
`tests/run_repos_env_plan_tests.py`. U13: documents and the weekly caller example.

**Documents first.** `docs/repos-register.md` (keys, rule E1, the migration in three steps),
`docs/repos-wif-link.md` (subject form, `prune`, the superseded "never removes"),
`docs/repos-environments.md` (`report_only`), `docs/env-up.md`, `README.md`, `DECISIONS.md`.

**Failing tests next.**

| Test | Proves |
|---|---|
| `environment_key_refused_outside_the_mode` | rule 2's text for the new key (unless open point N7 is answered B) |
| `environment_pattern_rule` | rule E1's exact text; a valid name passes |
| `deployer_subject_member_planned` | with `defaults.environment` the plan holds the subject member for `<d>-deployer` and a `drift` for the whole-repo line |
| `entry_environment_wins_over_default` | the per-service key decides |
| `whole_repo_line_kept_without_prune` | no removal is planned without `prune: true` |
| `whole_repo_line_removed_with_prune` | exactly that one line is planned for removal |
| `apply_refuses_removal_of_a_line_from_another_pool` | the apply step's second check stops a tampered plan |
| `no_environment_key_same_plan_as_today` | a guard, not a red test: existing fixtures give byte-identical plans |
| `f9_report_only_writes_nothing_and_fails_on_a_widened_rule` | F9's new mode |

**Implementation steps.** U13 documents, U10, then U11 and U12 side by side.

**Proven live by.** Consumer A: set `defaults.environment`; run env-up; one deploy from the Environment
is green; one sign-in from a job outside it is refused after the prune; the weekly run is green. Its
deploy jobs already run in the Environment (REPORTED).

**Going back.** Before the prune both lines are live: wider, not broken. After the prune an older
pin adds the whole-repo line again in `enforce`. Do not go back past the prune without accepting that.

### 9.4 Phase 7a: the push signer kind

**Goal.** A service that receives Pub/Sub pushes gets its signer account from one register key, so
the signer leaves the central config.

**Repo, release, owner step.** RW, minor; then one ACCESS config change. The owner says "release",
removes one live caller line by hand, and approves the prune and the retire run of the old signer.
No new permission: `repo-admin` already updates accounts and writes account and service policies
(VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml:26-28, 32`).

**Design.** `push_signer: {creator: <account>}` on a `cloud_run` entry derives `<d>-push`. It is an
account that Google uses, so by the answer to point 7 it is a standard kind, never a custom account.
Fixed grants, nothing else:

| Grant | On | Writer |
|---|---|---|
| `roles/run.invoker` for `<d>-push` | that one service | F7 |
| `roles/iam.serviceAccountUser` for `creator` | the account `<d>-push` | F7 |

`creator` is the account that runs `bootstrap-pubsub`; that workflow needs act-as on every signer
(VERIFIED `docs/bootstrap-pubsub.md:245, 491`). It is an account the access side declares, checked as
F7 checks such a name today (VERIFIED `docs/repos-deploy-scope.md:62`). Nobody signs in to a push
signer from GitHub: F5 examines every marked `-push` account and reports any sign-in line as
`unregistered-binding`. It holds no secret and no project role of its own.

**Still to design in the phase's spec.** (1) Whether the key is the object above or the plain
`push_signer: true` of the review, with `creator` as a workflow input. (2) The off path: F7 never
removes a caller line (section 6), so `retire: true` must let F7 remove the signer's own two lines,
as F5 and F8 do for a tester. (3) P-live-4: if a new signer needs Google's Pub/Sub agent as token
creator on it, the closed list gains that one line and must name Google's agent (the engine maps the
agent to `roles/iam.serviceAccountTokenCreator`, VERIFIED `ENGINE:engine/providers/gcp.py:2184`; RW
lists the question as not confirmed, VERIFIED `docs/bootstrap-pubsub.md:519-520`).

**Files.** U-S1 derive and validate: `scripts/repos_derive.py`, `scripts/repos_plan.py`,
`scripts/repos_protected.py` (its name check knows three suffixes today, VERIFIED `:34-39`),
`scripts/repos_wait.py`, `schemas/repos.v1.json`, their tests. U-S2 F6:
`scripts/repos_sa_plan.py`, `.github/workflows/repos-service-accounts.yml`, its tests. U-S3 F7:
`scripts/repos_deploy_plan.py`, `.github/workflows/repos-deploy-scope.yml`,
`tests/run_repos_deploy_plan_tests.py`, `tests/run_repos_mode_deploy_tests.py`. U-S4 F5 (read only):
`scripts/repos_wif_plan.py` and its test. U-S5: `scripts/repos_resolve.py` and its golden files, if
phase 2 is built. U-S0 documents.

**Documents first.** `docs/repos-register.md` (a new section for the kind, rules S1 to S4, the NEVER
list), `docs/repos-deploy-scope.md`, `docs/repos-service-accounts.md`, `docs/bootstrap-pubsub.md`
("Changing who signs a push", VERIFIED at `:354`: the move in steps), `README.md`, `DECISIONS.md`.

**Failing tests next.**

| Test | Proves |
|---|---|
| `push_signer_derives_account` | `derive` returns `<d>-push` with its service and creator |
| `push_signer_rules_s1_to_s4` | one fixture per rule with its exact text; the valid form passes |
| `f6_creates_push_account_with_fixed_description` | `create-service-account` with the derived text |
| `f7_plans_invoker_and_act_as_for_push` | exactly the two lines of the table |
| `f7_apply_refuses_any_other_role_for_push` | the apply step's closed list |
| `f7_keeps_old_signer_listed_in_invokers` | during the overlap both signers may call |
| `f5_reports_sign_in_line_on_push_account` | a push signer can never be signed in to unseen |
| `push_retire_plans_removal_of_its_two_lines_only` | the off path removes nothing else |
| `no_push_key_same_plans_as_today` | a guard: byte-identical plans without the key |

**Implementation steps, and the move of the first account** (order of the review, REPORTED):

| Step | Change | The live service can still |
|---|---|---|
| a | RW release with the kind | everything; nothing live changed |
| b | register: `push_signer` on the receiving service; the old signer stays in `invokers`. env-up makes `<d>-push` and its two lines | receive pushes signed by the old signer |
| c | settle P-live-4 | same |
| d | the service repo: its Pub/Sub manifest names the new signer; `bootstrap-pubsub` repoints the subscription. Two tests of consumer A pin the old name and change with it (REPORTED) | receive pushes signed by the new signer; the old one is still allowed |
| e | prove one delivered push | same |
| f | register: take the old signer out of `invokers`; the owner removes its live caller line by hand the same day, else the weekly run fails | same; the old signer can no longer call |
| g | ACCESS: drop the act-as line that named the old signer, set `retire: true` on it, prune, retire (ADR-013) | same |

**Proven live by.** Step e, by consumer A's session in its staging project; then one green weekly run
after step f.

**Going back.** Before f: point the manifest at the old signer again. After g: declare the old signer
centrally again and apply.

### 9.5 Phase 4: standard accounts are derived (the major)

**Goal.** One entry per service gives its deployer, its runtime account and its secret; listing a
standard account by hand is an error.

**Repo, release, owner step.** RW, **major** (v9.0.0). The owner says "release". No new permission.

**The answers worked in.**

- **Descriptions (answer 15.1: C).** Each service entry carries `owner: <team>` and `since: <date>`.
  The description of every account derived from the entry is built from them, so owner and date
  stay visible in the console:
  `[project-owned] <What> of <d> (owner: <owner>, since <since>; standard kind <kind>; derived by the register, do not edit)`,
  where `<What>` is `Runtime account`, `Deploy account`, `Test sign-in account` or `Push signer`.
  An entry in the mode without both keys is refused (rule M3). A tester's description therefore
  changes once at the major. Whether such a rewrite counts against "zero changes" is open point N8.
- **Secrets (answer 15.2: A, with an opt-out).** Every service in the mode gets `<d>-env` without a
  line for it. `env_secret: false` turns the creation off for that service; `env_secret: true` stays
  valid and means the same as no line. Rule 13 becomes rule M4: `test_signin` is refused with
  `env_secret: false`. Proposed by the plan, not said by the owner: `false` on a service whose secret
  already exists deletes nothing; the secret stays and F8 reports it.
- **Sign-in (answers 4 and 15.5).** A `cloud_run` entry with no Environment is refused (rule M2).
- **The resolved file (answer 3a).** Both checks of phase 2 are always on for a register in the mode.

**Files.** U19: derive and validator files (run, deployer and secret from `deploys` alone; rules M1 to
M4; rules 7, 8 and 13 go). U20: the F6 files (descriptions). U21: the F5, F7 and F8 planners read
the derived list. U22: `scripts/repos_resolve.py` (`rules: 2`). U23: documents and the migration note.

**Documents first.** `docs/repos-register.md` (schema, the rule table, "Migrating to v9"), the four
feature pages, `docs/env-up.md`, `README.md`, a migration note with the five steps below
(its place follows the repo's habit), `DECISIONS.md`.

**Failing tests next.**

| Test | Proves |
|---|---|
| `hand_listed_standard_account_refused` | rule M1's text, for both places a list can stand |
| `entry_without_environment_refused` | rule M2 |
| `entry_without_owner_or_since_refused` | rule M3, each missing key and each bad form |
| `tester_refused_with_env_secret_false` | rule M4; rule 13's old text is gone |
| `entry_alone_derives_three_items` | `{cloud_run, region, owner, since}` gives run, deployer and secret |
| `env_secret_false_plans_no_secret_and_deletes_none` | the opt-out; an existing secret is reported, not removed |
| `derived_description_holds_owner_and_since` | the exact text |
| `migrated_fixture_plans_the_same_grants` | a migrated register gives, action for action, the plan of its hand-listed twin under v8.x, except `update-description` |
| `resolved_checks_always_on_in_the_mode` | a stale file stops an enforce run with no input set |

**Implementation steps: the migration of a project in the mode.**

1. On v8.x, after phase 3: the deployers sign in by subject and the whole-repo lines are pruned.
2. Commit the resolved file (phase 2).
3. Bump to the major on a branch: delete `service_accounts` and `gcp.service_accounts`; add `owner`
   and `since` to each entry. The resolved file must be unchanged except `rules` and descriptions.
4. Run the four features in `report_only`. Expected: no `create`, no binding added or removed, nothing
   `unregistered`; only `update-description` per account, and one `create-secret` (an empty secret)
   for each service that had none and is not opted out.
5. Merge; the next enforce run writes nothing beyond what step 4 listed.

**A removed service.** Its accounts stop being derived. F6 reports each as `unregistered-account`
(warning; weekly failure). Nothing is deleted or unbound; a person deletes, or puts the entry back.

**Proven live by.** Consumer A's staging project: step 4's report holds only the expected lines, and
the weekly run after step 5 is green.

**Going back.** v8.x refuses a register without the hand-listed accounts (rule 7) and writes nothing;
restore the lines from git first.

### 9.6 Phase 5: the engine (four minor releases, one after the other)

**Repo, release, owner step for all four.** ENGINE (latest tag v1.19.1, VERIFIED), each part its own
minor; ACCESS then bumps its pin. The owner says "release" each time and approves the two live
proofs. ENGINE is public and stricter than RW: its text names no consumer, not even as a letter.
All four parts change `engine/providers/gcp.py`, so one unit owns that file per part.

#### 5a: conditions, people's expiry, the secret audit

**Goal.** The engine writes two fixed forms of condition, keeps every other conditional line as it
is, and reads every secret policy of a project in the mode.

**Design.** One internal shape, `(role, member, condition)`, replaces the readers that drop
conditions. A binding is engine-owned when its title starts `expires-` or `only-`; every other
conditional binding stays human-managed, reported and kept. Two config forms, nothing else:

1. `principals[].granted` with optional `days` (1 to 90). **Group only** (answer 6; this includes the
   owner's own line): `user:` is refused with
   `principals: <member>: a person never holds a role directly; add the person to a group and name the group`.
   The engine writes `request.time < timestamp("<granted + days>T00:00:00Z")`, title `expires-<date>`.
   Renewal is a new `granted` date: the run adds the new line and `--prune principals` removes the
   old. Past its date an entry is not added again
   (`expired <date>: set a new granted date to renew, or drop the entry`) and the daily audit lists it.
   An unconditional line for the same member and role makes the expiry void (DOC); the run prints
   `expiry not effective: <member> also holds <role> without a condition; run --prune principals` and
   the audit fails on it.
2. `roles: [{role: <role>, only: {secrets: [<name>, <prefix>*]}}]`. The engine generates the
   expression with the project number and matches the secret and its versions (DOC). One conditional
   secret-prefix line is human-managed today because the engine cannot write it (ACCESS decision
   2026-11-14); config takes it over only if P-live-7 shows equal text.

The 13 call sites that bind or unbind without `--condition` gain the flag in this release (section
12). **The secret audit:** in the mode the engine lists every secret not named `<d>-env` and fails
the daily audit on any policy line it did not write (section 14). Whether the audit's identity can
list secrets is NOT VERIFIED; the builder reads the role definitions first.

**Files.** E1: `engine/providers/gcp.py`, `tests/test_conditions.py` and
`tests/test_principals_expiry.py` (new), `tests/test_secret_audit.py` (exists, VERIFIED). E2:
`engine/providers/kubernetes.py` and its test (one call site). E3: documents and `DECISIONS.md`.

**Failing tests next.**

| Test | Proves |
|---|---|
| `test_wanted_expiry_plans_one_conditional_bind` | the dated line gives one bind with the generated condition |
| `test_unconditional_twin_is_reported_and_pruned` | a void expiry is seen and can be repaired |
| `test_past_date_plans_nothing_and_is_a_finding` | an expired entry is never renewed by accident |
| `test_user_member_is_refused` | group only, with the exact text |
| `test_human_managed_title_is_never_touched` | a condition the engine did not write survives every run and prune |
| `test_every_bind_and_unbind_carries_the_condition_flag` | all 13 call sites, read from the fake-gcloud log |
| `test_only_secrets_generates_the_expression` | the second form, with a name and a prefix |
| `test_mode_audit_fails_on_a_secret_line_nobody_wrote` | the list-based audit |

**Proven live by.** P-live-2 on a staging project; then phase 6c's first group line.

**Going back.** An older engine pin fails at the 13 call sites on any policy that holds an
engine-written condition: it stops, it deletes nothing. Prune the `expires-` and `only-` lines with
the new engine first, then pin back.

#### 5b: the home for project-wide rights of a service's account

**Goal.** Every service account of a project gets the two harmless fixed rights once, and any other
project-wide right of an application account is one reviewed central line.

**The answer worked in (15a.1: A).** The central repo gives telemetry and quota once to every
service account of a project. Any other project-wide right, for example user administration of a
sign-in service, is one line in a short central list with pinned roles. By answer 15.4 each such
role is a custom role with exactly the permissions needed, and the list is pinned by a test. This
is the named exception to answer 4, and named exception 3 of section 2.

**Design.** `runtime_rights.all_accounts` names the two roles. They exist as custom roles of the org
and a runtime account holds both today, beside one predefined role (VERIFIED `ACCESS:bootstrap/roles/org/runtimeTelemetry.yaml`
and `serviceUsageConsumer.yaml` exist; `ACCESS:projects/<consumer-A-prod>/config.yaml:197-198`). The
engine binds each to the member "every service account of this project", Google's documented form
`principalSet://cloudresourcemanager.googleapis.com/projects/<number>/type/ServiceAccount`. The engine
already knows that form: today its audit fails any project role it holds (VERIFIED
`ENGINE:engine/providers/gcp.py:2416, 2446-2449`). The audit changes to: the configured roles on the
set are expected; any other role on the set, and any project role on a project-made account that
`runtime_rights.special` does not list, stays a finding. `special` entries name a project-made
account; the engine binds only when the account exists and carries the marker, and prints
`waiting for <account>: the project has not made it yet` otherwise.

**Still to design.** What the set reaches (testers, deployers, the fixed job accounts, Google's
default accounts): open point N1. Whether the list form or a fixed word is used for the two roles.
The prune of a `special` line that config no longer lists.

**Files.** E1: `engine/providers/gcp.py`, `tests/test_runtime_rights.py` (new),
`tests/test_stray_roles.py` (exists). E3: documents, `DECISIONS.md`. In ACCESS, with the pin bump:
`tests/test_configs.py` pins both keys and their roles (section 6).

**Failing tests next.**

| Test | Proves |
|---|---|
| `test_all_accounts_binds_each_role_to_the_set_once` | two binds, no bind per account |
| `test_audit_expects_only_the_configured_roles_on_the_set` | a third role on the set is still a finding |
| `test_special_right_binds_only_a_marked_account` | an unmarked or missing account gets nothing and a clear line |
| `test_project_role_outside_the_list_is_still_a_finding` | the old protection stays for everything else |
| `test_config_without_the_key_plans_as_today` | a guard for every other project |

**Proven live by.** P-live-3: one owner-approved apply on a staging project; a runtime account made
afterwards writes a log line with no further central run.

**Going back.** Remove the key and prune: every account then loses the two rights at once. So do not
go back after a project was handed over (phase 8c) without first naming its runtime accounts.

#### 5c: one standard set of Google services

**Goal.** Every project has the same Google services switched on from birth, from one list.

**The answer worked in (15a.5: A).** Google services are switched on as one standard set for every
project. The set is chosen, not copied from live lists. A plain service outside the set needs one
central line, a named exception. The right to switch services on is taken from consumer A's shared
CI account (phase 6a, change 6). This follows the earlier ruling S3.

**Design.** `baseline.apis: standard` resolves to the one list; `baseline.extra_apis` holds
`{api, reason}` lines. A written list stays valid until the engine's next major. The engine requires
two services today and the key service when a key is declared (VERIFIED
`ENGINE:engine/providers/gcp.py:1868, 1912-1915`). **Proposed set (REPORTED, the review):** what the
engine needs (resource manager, security token, IAM, IAM credentials, service usage); what the
standard kinds use (Cloud Run, Artifact Registry, Secret Manager, Pub/Sub, Cloud Tasks, Cloud
Scheduler); what every runtime account uses (logging, monitoring, trace, telemetry). Three groups
are not for every project: open point N6. The owner confirms the list before the release.

**Still to design.** Where the one list lives (recommended: one file in ACCESS that every config
refers to, so a change of the set is one reviewed line and no engine release). What
`prune_baseline` does to a service that leaves the set (the function exists, VERIFIED
`ENGINE:engine/providers/gcp.py:2010`; its body was not read). The review reports that an apply only
ever switches on.

**Files.** E1: `engine/providers/gcp.py`, `tests/test_baseline.py` (exists). E3: documents.

**Failing tests next.** `test_standard_resolves_to_the_one_list` (the key gives exactly the list);
`test_extra_api_needs_a_reason`; `test_written_list_still_valid` (no project breaks on the pin bump);
`test_standard_apply_never_switches_off` (a service that is on and not in the set is left alone).

**Proven live by.** Phase 6d: a dry run per project shows only "would switch on" lines.

**Going back.** Write the list out again in the config.

#### 5d: a key grant may name an account the project made

**Goal.** An application in the mode can be given the use of one key.

**The answer worked in (15a.6: A).** Encryption keys stay central for now; the earlier ruling R8
stands. A new key is one central change, a named exception. A key grant may name an account the
project made.

**Design.** `baseline.kms[].users: [<account>]`. The engine binds the one fixed use role on that one
key to each named account, only when the account exists and carries the marker. No other kind of
grant may name a project-made account. Keys need this stricter home because a destroyed key version
cannot be made again (REPORTED, the review): no identity a project controls may hold destroy or
update on a key, or write a key's policy.

**Files.** E1: `engine/providers/gcp.py`, `tests/test_baseline.py`. E3: documents.

**Failing tests next.** `test_kms_users_binds_one_role_on_one_key`;
`test_kms_users_refuses_an_unmarked_account`; `test_kms_users_waits_for_a_missing_account`;
`test_resource_roles_still_refused_for_a_project_made_account` (only keys open up).

**Proven live by.** The first key an application in the mode asks for. None has asked (REPORTED).

**Going back.** Remove `users` and prune.

#### 5e: the hand-over key

Built with phase 8b and described there. It is listed here because it is engine work.

### 9.7 Phase 6: the access config

**Repo, release, owner step for all parts.** ACCESS, config and tests only; no release. Every write
is the Provision workflow: dry run, read, then an owner-approved apply; every removal is an
owner-approved prune. Nothing is edited in Google by hand.

#### 6a: the early fix (runs now, needs no other phase)

**Goal.** No central account can be signed in to from every branch, and the clean-up and smoke-test
accounts hold registry rights on the one registry only.

**The answers worked in.** No account signs in from every branch, read-only ones included (15.5: B).
A project-wide grant that cannot be narrowed is a small custom role on a short list (15.4: A). The
right to switch services on is taken from consumer A's shared CI account (15a.5).

| # | Change | What could break | State on 2026-12-22 |
|---|---|---|---|
| 1 | smoke-test accounts: reader on the one registry, then drop the project-wide reader | a smoke run that pulls from a second registry; none is known | the additive grants are merged in ACCESS (VERIFIED: latest commit on its main; the registry grant kind is in three configs); applied live: NOT VERIFIED |
| 2 | clean-up accounts: registry admin on the one registry, then drop the project-wide one | a sweep call that needs project scope; none found (REPORTED) | same change as 1. The removal is a second, prepared change; its dry run must show exactly the expected unbinds, more means stop (REPORTED). Then one real image sweep per project, because a dry run does not test deleting |
| 3 | a staging project with no registry: drop its copied registry roles | nothing, if the live read confirms | two staging projects have no registry (REPORTED live read) |
| 4 | every whole-repo sign-in of a central account moves to a main-only Environment of the root repo; `wif_repos` becomes `wif_subjects` | a caller left outside the Environment is refused; dry runs from a branch stop, which answer 15.5 accepts | 11 such lines were found (REPORTED). Each consumer's session moves its callers first and reports one green run per account; only then the line is swapped. RW v8.6.0 added the `environment` input this needs to `service-alerts` (VERIFIED at tag `v8.6.0`, `.github/workflows/service-alerts.yml:62-63, 107-108`). One such line has no caller and is removed (REPORTED) |
| 5 | clean-up accounts: the deploy role becomes a read-only role plus a small custom role "revision pruner"; registry admin becomes a custom role "registry sweeper" without repository delete and policy write | the revision prune stops until the pruner role exists | two role files and one owner run of the role script. After change 4 the any-branch danger is gone, so this can follow |
| 6 | consumer A's shared CI account: drop service-usage admin, then Pub/Sub admin, then Cloud Run admin | consumer A's own setup scripts use this account. Highest risk | consumer A's session has listed the callers (REPORTED, not checked by us); the secret reads of its production jobs must be in the list before any role goes |

**Documents first.** An ACCESS `DECISIONS.md` entry per change (one exists for 1 and 2, VERIFIED its
index line); the pages that list the fixed accounts, which the builder finds by search.

**Failing tests next** (`ACCESS:tests/test_configs.py`, each added when its change is complete, so
it can never go red on an unfinished move):

| Test | Proves |
|---|---|
| `test_no_account_signs_in_from_a_whole_repo` | no config holds `wif_repos` |
| `test_registry_roles_sit_on_one_repository` | no declared account holds a project-wide registry role (today pinned only for the mode, VERIFIED `:1567`) |
| `test_no_ci_account_may_switch_services_on` | no declared account holds a service-usage admin role |
| `test_cleaner_holds_only_the_two_small_roles` | change 5 |

**Proven live by.** Per change: add first, prove one real run (a smoke pull, a sweep, a job from the
new Environment), then remove, then read the policy back.

**Going back.** Add the line again and apply.

#### 6b: the cross-project registry grant on one repository (can run today)

**Goal.** Another environment's Cloud Run agent reads one registry repository, not every one of the
owning project.

**Rule (answer 5).** The project that owns the resource declares the grant, on one named resource. A
register never names another project. **The known gap:** consumer A's prod config gives the staging
project's Cloud Run agent the registry reader role on the whole prod project (VERIFIED by revision 2,
`ACCESS:projects/<consumer-A-prod>/config.yaml`).

**Steps.** A member may have one source only (VERIFIED `ENGINE:engine/providers/gcp.py:1404-1409`), so
the two lines are swapped in one change:

1. One pull request on the prod config: remove the agent's `foreign_members` entry and add
   `image_consumers: [{project: <staging key>, repositories: [<location>/<repository>]}]`. Dry run:
   one bind on the repository, no unbind.
2. Apply. Both grants are live now: wider than wanted, nothing broken.
3. `--prune foreign_members`, dry run first: exactly one unbind, the project-wide reader.
4. Staging deploys one image by digest: the pull works.

**Failing test.** `test_foreign_members_carry_no_project_roles` in `ACCESS:tests/test_configs.py`,
added after step 3. The engine keeps the key until its next major.

**Going back.** Revert the config change and apply.

#### 6c: people through a group (after 5a and O1)

**Goal.** No person holds a lasting grant: each line names a group and ends after at most 90 days.

**The answer worked in (15.6).** Whether the group exists is not known, so the plan takes it as
missing. **O1 is a required owner step before any people line moves:** look for the group, create it
if it is not there, allow members from outside the domain if the owner's account is outside it, add
the people, and prove one log read through the group before the old `user:` line is removed.

**Steps.** Bump the pin to 5a; per project: switch the line to the group with `granted`, apply, prove
one read, prune the `user:` line, read back. **Failing test:**
`test_principals_are_groups_with_a_granted_date`. **Documents first:** the ADR-008 amendment and the
runbook's "give a person log access". **Stated limit:** a role the group holds on the project or
above is not read by the audit. **Going back:** add the `user:` line again and apply.

#### 6d: the standard set and the fixed rights, applied (after 5b and 5c)

**Goal.** Every project has the same services and the same two rights for its accounts.

**Steps.** Bump the pin. First on consumer A's staging project: `apis: standard`,
`runtime_rights.all_accounts`; dry run; apply; read back. Then each other project, one at a time.
Projects with no service list at all get their first one (REPORTED: two such projects): the dry run
must show only "would switch on" lines before the apply. The runtime accounts gain telemetry;
nothing is taken away. **Failing tests:** `test_every_config_uses_the_standard_set`;
`test_special_rights_use_only_pinned_roles`; `test_extra_apis_each_carry_a_reason`. **Documents first:**
the ADR-016 amendment (the set), the ADR-010 amendment (rights of project-made accounts).
**Going back:** write the old list back; remove the rights key and prune.

### 9.8 Phase 7: custom sign-in accounts with a review date

**Goal.** A need that no standard kind covers gets an account that a GitHub job signs in to and that
stops working by itself at its review date.

**Repo, release, owner step.** RW, minor. The owner says "release". It waits for phase 2 and
P-live-1. Build it when a project asks.

**The answer worked in (point 7: A, in its new form).** A custom account is only an account that a
GitHub job signs in to, and it expires with its sign-in, at most 90 days ahead. An account that a
service runs as, or that Google uses, is always a standard kind. The review found 18 such accounts in
the central configs and a home for each: 7 runtime accounts (the existing kind), 1 push signer (phase
7a), 2 job triggers (phase 8a), 5 log readers and 3 build runners (central, not the application's)
(REPORTED). So nothing is lost by the rule.

**Design.** F5 writes the sign-in line with the condition
`request.time < timestamp("<review_by>T00:00:00Z")`, title `review-by-<review_by>`. After that moment
no job can become the account, so every grant it holds stops at once. On a secret and a Cloud Run
service, F8 and F7 also write the same condition on the grant. An unconditional line for a custom
account is `drift` and fails the weekly run, because it would make the expiry void (DOC). Renewal:
change `review_by`; the next enforce run plans `renew-binding` per line, adding the new line before
removing the old. Expired lines stay until removed (DOC): in `enforce` each planner removes lines it
wrote, on an account it owns, whose title carries a past date (`remove-expired-binding`); the apply
step checks title and date again. State and plan carry `(role, member, condition)`; the blanket
refusal of a conditional policy goes (section 6). F6's weekly summary gains a table of custom
accounts with days left; `expired-account` fails, `review-due` under 14 days warns.

**Files.** U14 the F5 files; U15 the F7 files; U16 the F8 files; U17 the F6 files with derive and
validator (rules X1 to X8); U18 documents and the resolved file's `custom` kind.

**Failing tests next.** `custom_rules_x1_to_x8` (each text); `sign_in_line_carries_review_condition`;
`unconditional_line_on_custom_account_is_drift`; `renew_adds_before_it_removes`;
`expired_line_removed_only_with_past_date_title`; `past_review_by_plans_no_grant_and_fails_weekly`;
`conditional_line_nobody_explains_is_reported_not_refused`; `no_custom_accounts_same_plans_as_today`.

**Proven live by.** P-live-1 first; then one custom account in consumer A's staging project whose
date is set to tomorrow, and a refused sign-in the day after.

**Going back.** An older RW pin refuses every policy that holds a condition, so F5, F7 and F8 stop
for those resources and write nothing. Retire the custom accounts with the new version first, then
pin back; env-up and the weekly caller together.

### 9.9 Phase 8: jobs, the hand-over, and the move of every project

This phase is far away. Each part says what is settled and what is still to be designed; each gets
its own spec and its own critic pass before a test is written.

#### 8a: jobs, queues and schedules from the register

**Goal.** A new job, queue or schedule is a register entry, made by the project's own run.

**Repo, release, owner step.** RW, minor: a new feature (working name F10, `repos-jobs`). ACCESS: role
files, the pin in `roles.yaml` and the role test. **The owner runs the role script** before the
feature can write anything.

**The answers worked in.** Jobs, queues and schedules are created by `repo-admin`; the register line
holds them, and the service's deploy account gets rights on that one job and queue (15a.2).
`repo-admin` may write the access list of jobs and queues: six permissions, the queue ones in a
separate role, with a weekly read-back of every job and queue policy (15a.4).

**Settled.** (1) The entry derives a trigger account (`<job>-invoker`), the account Google's
scheduler and queue use to run the job; it is a standard kind. (2) Fixed grants (REPORTED, the
review, copied from one consumer's central config): the trigger account may run that one job; the
deploy account and each `enqueued_by` account may act as the trigger account; each `enqueued_by`
account may add to that one queue; the deploy account may update that one job and queue. (3) The six
policy permissions: get, read policy and write policy, on jobs and on queues. The three queue ones
go in a role of their own (section 6). (4) Creating a job needs act-as on the account it runs as,
and creating a schedule needs act-as on the trigger account: the feature writes `repo-admin`'s own
act-as line just before, as F7 does for a service (VERIFIED `docs/repos-register.md:1255`). (5) The
feature has a `report_only` mode and joins the weekly caller: any line on a job or queue policy that
the register does not explain fails the run.

**Still to design.** The entry's schema and rules. The create permissions of answer 15a.2 (about
five; names and launch stage: P-live-6). Whether a schedule has an access list; if not, the schedule
is a register value that only `repo-admin` changes (DOC, NOT VERIFIED). How "every" job and queue is
read with six permissions: open point N3. The planner's closed list and the apply step's second
check. The place of the feature in env-up (after F8). An existing role for deploying to a queue
(`ACCESS:bootstrap/roles/org/taskQueueDeployer.yaml` exists, VERIFIED; not read) may serve the deploy
account.

**Files (expected).** RW: `scripts/repos_jobs_plan.py`, `.github/workflows/repos-jobs.yml`,
`tests/run_repos_jobs_plan_tests.py`, `docs/repos-jobs.md` (all new); derive and validator files;
`.github/workflows/env-up.yml`; `catalog.json`. ACCESS: `bootstrap/roles/org/repoAdmin.yaml`, a new
role file for the queue permissions, `bootstrap/roles/roles.yaml`, `tests/test_role_defs.py`, the
configs that bind the second role to `repo-admin`.

**Failing tests (first set).** `job_entry_derives_trigger_account`; `job_plan_holds_exactly_the_fixed_grants`;
`job_apply_refuses_a_grant_outside_the_closed_list`; `job_report_only_fails_on_an_unexplained_line`;
`no_job_entry_same_plans_as_today`; in ACCESS `test_repo_admin_queue_permissions_sit_in_their_own_role`
and `test_repo_admin_roles_match_their_pins`.

**Proven live by.** A throwaway job with a queue and a schedule in consumer A's staging project: made
by env-up, run once by its schedule, a foreign line on its policy turns the weekly run red.

**Going back.** Remove the entries; the central config can still declare the same grants while the
project is not handed over. The role script removes the permissions again.

#### 8b: the hand-over tools

**Goal.** A running account changes owner from the central config to the project's register with no
grant removed and no service redeployed.

**Repo, release, owner step.** ENGINE minor (part 5e) and RW minor. The owner says "release" twice.

**The answer worked in (15a.3: A).** A running account changes owner by hand-over. One owner-approved
central run releases the project's application accounts and removes no grant; the project's next
run takes them over and writes its grants in that same run. This supersedes the rule that nothing
adds the marker to an existing account (section 6).

**Settled.** (1) ENGINE: `handover: release` on an account entry. The run writes a release tag into
that account's description and nothing else, and from then on writes nothing for it. (2) RW:
`defaults.adopt: true`. F6 turns the release tag into the marker and writes the derived description;
it holds the update permission (VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml:26`,
`docs/repos-register.md:1251`). F5, F7, F8 and the job feature write the register's grants in the
same run; most are there already. (3) F6 takes over only an account whose name the register derives
**and** that carries the release tag. (4) A `report_only` run with `adopt` lists, per account, live
grants against derived grants; the move starts only when nothing is missing. (5) A new name needs no
hand-over: the push signer of phase 7a is made new.

**Still to design.** The tag's text and how each side recognises it. The take-back run that removes
the tag or the marker. What F5 does with a repository-wide sign-in line on a taken-over account.
How `adopt` is switched off again. The engine's audit while a project is between release and
take-over.

**Failing tests (first set).** ENGINE `test_handover_release_writes_the_tag_and_no_policy`,
`test_released_account_is_never_written_again`, `test_take_back_removes_the_tag`. RW
`adopt_takes_over_only_tagged_derived_names`, `adopt_refuses_an_untagged_account_with_todays_text`,
`adopt_report_lists_missing_grants`, `without_adopt_same_refusal_as_today`.

**Going back.** Before the take-over: an engine run removes the tag and the config change is
reverted; nothing was removed. After it: a take-back run removes the marker, the register drops the
entries, the old config is restored.

#### 8c: each running project moves, one at a time

**Goal.** Every project declares its application accounts in its own register (answer 2).

**Owner step.** Per project: approve the central release run, and later the prune.

| Step | Change | The live services can still |
|---|---|---|
| a | the register is rewritten in the mode form, with every service and job and `adopt: true`; a `report_only` run lists live against derived grants. Gate: nothing missing | everything; nothing written |
| b | ACCESS: the config in the mode form; the application accounts reduced to `handover: release`. Their grant lines leave the file; no prune is run. One owner-approved run writes the release tag | run and be deployed: every old grant is still live. Nobody writes in this window, and nothing is removed |
| c | same sitting: env-up in `enforce` takes the accounts over and writes the register's grants | same; the register is the one writer from here |
| d | deploy each service once, run each job once, weekly report green | proves the register's grants are enough |
| e | ACCESS: drop the released entries; the prune's dry run lists the central-only leftovers; the owner approves the prune | this is the risky step: a grant only the old lines gave is gone. Symptom: a refused deploy or call. Fix: add it to the register or to its central home |

**Order (REPORTED, the review).** First a staging project that is not in the mode yet; then the
smallest production project (one service, no job); then the others, one at a time; a project with
jobs only after 8a. Shared deploy accounts are retired as their last user moves. Every application
secret becomes a `<d>-env` on the way. Before a project moves, 5b must be applied to it (6d), else
its runtime accounts lose telemetry at step e.

**Going back.** Before c: as 8b. After e: also apply the old config again.

### 9.10 Phase 9: later hardening (nothing waits for it)

| Part | Goal | The answer | Needs |
|---|---|---|---|
| 9a | `repo-admin` may manage only secrets named `<d>-env` | Point 9: yes. Its four secret permissions move to a role of their own, bound with a secret-name condition, after phase 5a's audit shows what exists and after a live proof that create works under the condition | ACCESS role files, an owner run of the role script, P-live-5. Every application secret must be a `<d>-env` first |
| 9b | Google itself checks the branch and the workflow file of a sign-in | 15.3: C later, as its own engine phase. A second provider whose member is the workflow reference, the form ADR-012 uses. Options B and D are not pursued | its own plan; ENGINE and ACCESS |
| 9c | log reading through a log view with a name condition | 15.4: B later. It changes the command people use | its own plan |

## 10. The narrowing rule for each kind of grant

"Named" = the grant sits on that one resource's own policy (answer 4).

| Grant | On | Narrowing rule | Writer | Read back |
|---|---|---|---|---|
| sign-in as `<d>-tester` | the account | one subject: named repo + Environment; branch by the Environment's rule | F5 | F5, weekly; verdict V6 |
| sign-in as `<d>-deployer` | the account | the same, from phase 3; whole repo until then | F5 | F5, weekly |
| sign-in as a custom account | the account | the same, plus expiry | F5 | F5, weekly |
| sign-in as a central account | the account | `wif_subjects`, a main-only Environment; `wif_repos` is retired (phase 6a) | engine | engine audit, daily |
| act as `<d>-run` | the account | named | F7 | F7, weekly |
| deploy, call a service | the service | named; custom caller: plus expiry | F7 | F7, weekly |
| `<d>-push` calls its service; its creator acts as it | the service; the account | named; no sign-in line may exist | F7 | F7 and F5, weekly |
| push images | one registry repository | named | F7 | F7, weekly |
| read or write `<d>-env` | the secret | named; custom reader: plus expiry | F8 | F8, weekly |
| any other secret | the secret | named; in the mode nobody reads these policies today | engine (`resource_roles`) | engine audit from phase 5a |
| publish, subscribe | topic, subscription | named; no expiry possible | `bootstrap-pubsub` | its own report |
| run a job; add to a queue; act as the trigger account | the job; the queue; the account | named | the job feature (phase 8a) | the job feature, weekly |
| use a key | the key | named; one fixed role; central (named exception 1) | engine (phase 5d) | engine, every run |
| person acts as a role account | the role account | group only; expiry 90 days | engine | engine audit, daily |
| telemetry and quota, every service account of the project | project | two custom roles with exactly the permissions needed; no name condition can work (named exception to answer 4) | engine (phase 5b) | engine, every run |
| a special project-wide right of one account | project | a role on the pinned list; open point N2 | engine (phase 5b) | engine, every run |
| project-wide role on secrets | project | condition on secret names, generated by the engine | engine (phase 5a) | engine, every run |
| another project's account reads images | one registry repository of the owning project | named | owning project's engine (`image_consumers`) | engine read-back |

## 11. One writer per policy

| Policy | Writer | Changes in this plan |
|---|---|---|
| project allow policy | engine | 5a: secret-name conditions; 5b: the set of all service accounts, the special rights |
| on a central account | engine | 5a: expiry on people's lines; 6a: subjects instead of whole repos |
| on `<d>-deployer` | F5 | phase 3: subject form, `prune` |
| on `<d>-tester`, on a custom account | F5 | phases 1 and 7 |
| on `<d>-run`, on `<d>-push`, on a Cloud Run service | F7 (in the mode) | 7a: the signer's two lines; 7: custom callers |
| on `<d>-env` | F8 | phase 1: tester; phase 7: custom readers |
| on any other secret | engine (`resource_roles`) | none; audited from 5a |
| on a topic or subscription | `bootstrap-pubsub` | none |
| on a job, a queue; a schedule's values | the job feature | new in 8a |
| on a key | engine | 5d: `users` |
| on a registry repository | F7 in its own project; the owning project's engine across projects | 6a and 6b, config only |
| an account's description (marker, release tag) | F6 for a project-made account; the engine for a central one | 8b: the hand-over passes the pen exactly once, by the release tag |
| sign-in pool and provider | engine | phase 9b only |
| GitHub Environment and its rule | F9 for registered repos; a person elsewhere | read by verdict V6; F9 `report_only` in phase 3 |
| `repos.resolved.yaml` | a person commits what the generator prints | new in phase 2 |

**What `repo-admin` needs.** Nothing new in phases 1 to 7 and 7a (VERIFIED against its 14 permissions,
`ACCESS:bootstrap/roles/org/repoAdmin.yaml:21-35`). Phase 8a adds the six policy permissions and the
create permissions for jobs, queues and schedules. Left out because they would need more: a grant on
a bucket or a key, and disabling an account (hard-denied).
**The provisioning identity:** 5a writes conditional project lines (P-live-2) and 5b gives a role to
the set of all service accounts (P-live-3); whether the condition on its own granting power accepts
both is NOT VERIFIED.

## 12. Conditions in the two engines: every policy writer, checked

The risk: a read-modify-write that asks for policy version 1 can delete conditions. Result of
revision 2's check: **no writer in either engine can do that today**; one group of writers will
start to fail (not to delete) once a policy holds a condition.

| Writer | How it writes | With a condition on the policy |
|---|---|---|
| RW F5 | gcloud add, no `--condition` | refused before writing (VERIFIED `.github/workflows/repos-wif-link.yml:221-223`) |
| RW F7 | same | refused before writing, in the mode (VERIFIED `.github/workflows/repos-deploy-scope.yml:195-200, 255`) |
| RW F8 | same, add and remove | refused before writing (VERIFIED `.github/workflows/repos-secrets.yml:218-222`) |
| RW `bootstrap-pubsub` | REST, asks for version 3, needs the etag, writes version 3 | refuses any conditional line. Safe (carried over) |
| ENGINE, with `--condition=None` | gcloud | `gcp.py:540, 625, 1679, 1689, 1805, 1847, 2047`: work as today (carried over) |
| ENGINE, without the flag (13 call sites) | gcloud | `gcp.py:581, 595` (sign-in), `655, 671` (act as), `1004, 1020, 1064` (resource roles), `1162, 1177, 1215` (people), `2665, 2721` (pruners), `kubernetes.py:224`: **will fail** on a policy that holds a condition. Phase 5a adds the flag to all 13 in the release that first writes one (carried over) |

Not checked: the owner-run anchor scripts, which write whole policies with conditions and are
outside both engines. The builder of 5a counts the call sites again before trusting "13".

## 13. Half-applied states

Going back is in each phase. This table says what a run that stopped half-way leaves behind.

| Phase | Half-applied | Harm |
|---|---|---|
| 1 | account made, sign-in or reader line not yet | none: nothing can sign in; run again |
| 2 | none: the file is inert until an input asks for it | none |
| 3 | both sign-in lines live | wider than wanted, not broken |
| 7a | signer made, one of its two lines missing | none: the old signer still signs; run again |
| 4 | none: a refused register writes nothing | none |
| 5a | new conditional line added, old unconditional one not pruned | the expiry is void, and the run says so |
| 5b | one of the two roles bound to the set | accounts have one right; run again |
| 6a, 6b | the narrow grant added, the wide one not yet pruned | wider than wanted, not broken |
| 7 | renew: new line added, old not removed | none |
| 8a | job made, policy not yet written | the job cannot be run by its trigger; run again |
| 8c | released, not yet taken over | nobody writes the accounts; every old grant still works. Finish the sitting or take back |

## 14. Threats

**The gate that matters is who can push to the root repo's main.** The `repo-admin` Environment
allows main only (env-up check A3). On a free plan a private repo has no branch protection and no
required reviewer (ACCESS ADR-013 item 4). Consumer A's org is on that plan (REPORTED); the other
consumers' plans are NOT VERIFIED. There, a writer of the root repo can push a workflow to main that
runs in that Environment, with the `repo-admin` identity and the automation App's key. The shared
workflows offer only closed lists, but that person is not bound to them, and the weekly check is a
workflow in the same repo. **So the weekly run is detection for honest mistakes, not a barrier**
(REPORTED, the review). The owner answered point 8 with A: no review gate for now.

| Such a writer can | Stopped or seen by |
|---|---|
| change the register and the resolved file together and apply it | not stopped. Seen: the weekly run compares live state with the register, so it shows only what the register does not explain |
| act as any account of the project, and give itself any role on one account, one secret, one service or the registry (the role's policy-writing permissions, VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml:25, 28, 32, 35`) | seen by the weekly run for registered resources, by the daily audit for declared accounts |
| set the policy of **any** secret of the project, not only `<d>-env` | **seen by nobody today**: F8 reads only `<d>-env` and the engine's secret audit is skipped in the mode. Detection: phase 5a. Prevention: phase 9a (point 9: yes) |
| with the App key, widen a service repo's Environment rule, sign in from a branch, and restore the rule before the weekly run | not seen: F9 compares only at run time. Closed when Google checks the branch (phase 9b). Until then the control is the list of root-repo writers and the number of Environments that hold the App key |
| switch on `test_signin` or a push signer for any service, or add a custom account reading any `<d>-env` | not stopped (it is the feature). Seen: resolved-file diff, the weekly reader list; a custom account expires within 90 days |
| from phase 8a: let anyone run any job with their own arguments, fill or empty any queue, create jobs and schedules | not stopped. The same kind of power it has over services today. Seen: the job feature's weekly read-back (open point N3 for jobs the register does not list) |
| give any account a project-wide role; reach another project; change the pool or provider; delete or disable an account; destroy a key or write a key's policy | cannot: no identity of the project holds such a permission; the engine audit reports a project role on a project-made account after the fact |

**What the move of phase 8 changes** (REPORTED, the review). It does not raise `repo-admin`'s ceiling
much: the ceiling already is "everything the project's accounts can do". It removes the owner's
review from the normal path of an application grant, which is the purpose, and detection moves from
the central daily audit to the project's weekly run.

**A writer of a service repo only:** today any branch can sign in as `<d>-deployer` and read `<d>-env`.
After phase 3 it needs the Environment, so a branch the rule allows. A tester is bound to the repo
its key names; a writer of that repo's allowed branch can use it.

## 15. Record of the owner's answers (2026-12-22)

The body above holds each answer as a full sentence in its phase. This section is the record only.

| # | Question | Answer | Worked in |
|---|---|---|---|
| 1 | What do derived accounts say in their description? | C: the entry carries `owner` and `since`, and the fixed text is built from them | 9.5, rule M3 |
| 2 | Does every service get a secret? | A, with an opt-out: every service in the mode gets `<d>-env`; `env_secret: false` turns it off | 9.5, rule M4 |
| 3 | Who checks the branch and the workflow file of a sign-in? | A now, C later as its own engine phase. B and D are not pursued | 9.1, 9.3, 9.10 (9b) |
| 4 | What about project-wide grants that no name condition can narrow? | A now: a custom role with exactly the permissions needed, on a short named list pinned by a test; a named exception to answer 4. B (log view) later. C is not pursued | 9.6 (5b), 9.7 (6a), 9.10 (9c) |
| 5 | May a read-only Environment have no branch rule? | B: no account signs in from every branch, read-only ones included; a dry run that needs a cloud identity runs on `main` | 9.3, 9.7 (6a); open points N7 and N9 |
| 6 | Does the people group exist? | Not known, so it is taken as missing. O1 is a required owner step | 9.7 (6c) |
| 7 | Expiry for an account that a service runs as? | A, in its new form: a custom account is only a sign-in account; a service's or Google's account is always a standard kind | 9.8, 9.4, 9.9 (8a) |
| 8 | Is a real review gate wanted for the root repo? | A: no gate for now; the list of writers and the weekly run are the controls. C stays the option without a paid plan | 9.2, 14 |
| 9 | Limit `repo-admin`'s secret permissions to `<d>-env` names? | Yes, by a role of its own with a secret-name condition, after phase 5a's audit and a live proof | 9.10 (9a) |

### 15a. Answers to the placement review

| # | Question | Answer | Worked in |
|---|---|---|---|
| 1 | How does a service's account get a right that only exists for the whole project? | A: telemetry and quota once to every service account of a project; any other such right is one line in a short central list with pinned roles | 9.6 (5b), 9.7 (6d); open points N1, N2 |
| 2 | Who creates a job, a queue or a schedule? | A: `repo-admin`; the register line holds them; the service's deploy account gets rights on that one job and queue | 9.9 (8a) |
| 3 | How does a running account change owner? | A: hand-over. One owner-approved central run releases the accounts and removes no grant; the project's next run takes them over and writes its grants in that same run | 9.9 (8b, 8c) |
| 4 | May `repo-admin` write the access list of jobs and queues? | A: six permissions, the queue ones in a separate role, with a weekly read-back of every job and queue policy | 9.9 (8a); open point N3 |
| 5 | How is a Google service switched on? | A: one standard set for every project, chosen, not copied. A plain service outside it needs one central line. The switch-on right is taken from consumer A's shared CI account | 9.6 (5c), 9.7 (6a change 6, 6d); open point N6 |
| 6 | Encryption keys: central, or in the register? | A: central for now; R8 stands. A new key is one central change. A key grant may name an account the project made | 9.6 (5d); open point N5 |

## 16. New open points

Each is a place where two answers, or an answer and the code, do not fit. None blocks phases 2, 3 or
7a, except N7, which decides one test of phase 3.

**N1. "Every service account of a project" reaches more than the accounts a service runs as (blocks 5b).**
Example: after 5b, `api-tester` and `api-deployer` can write logs and traces and use the project's
quota, and so can every fixed job account. Phase 1 promised that a tester "reads one secret and
nothing else" (the text of rule 18, VERIFIED `scripts/repos_plan.py:390-391`), and the engine's audit
fails exactly this grant today (VERIFIED `ENGINE:engine/providers/gcp.py:2446-2449`). The review
named the risk under option A.
- A: as answered, to the whole set. One bind per role; a new service has telemetry at once. The
  tester's promise becomes "no grant of its own beyond one secret".
- B: only to accounts a service runs as. The engine would bind each such account when it finds it,
  so a new service has no telemetry until the next owner-approved central run. This is the option B
  the owner did not choose.
- Recommendation: A, as answered, if P-live-3 passes. If Google or the provisioning identity
  refuses the set as a member, come back to the owner; do not fall back to B silently.

**N2. A special right is asked as a role with exactly the permissions needed, but the example is a
predefined admin role (blocks the first `special` line).** Example: a runtime account holds the
predefined user-admin role of the sign-in service today (VERIFIED
`ACCESS:projects/<consumer-A-prod>/config.yaml:199`). Answer 15.4 says a project-wide grant is a
custom role with exactly the permissions needed; answer 15a.1 says "pinned roles" and names that
right as its example.
- A: a predefined role may be on the pinned list.
- B: every role on the list is a custom role; the project's session first lists the calls its
  service makes, and the role holds only those.
- C: B as the rule; a predefined role is allowed on the list with a date by which it is replaced.
- Recommendation: C. It does not block the first move, and the debt has an end.

**N3. Six permissions do not read "every" job and queue policy (blocks the role files of 8a).**
Example: someone creates a job the register does not list and lets an outside identity run it. The
six permissions read a policy only by name. Listing jobs and queues needs two more. `repo-admin`
cannot list secrets either (VERIFIED `ACCESS:bootstrap/roles/org/repoAdmin.yaml:21-35`), which is
why other secrets are seen by nobody today.
- A: six stay six; the weekly read-back covers the jobs and queues the register lists. The rest is
  the same blind spot as with secrets.
- B: eight: the two list permissions are added in the same owner run. The weekly run then fails on
  a job or queue the register does not list.
- C: six stay six, and the engine's daily audit lists jobs and queues, as it will list secrets.
- Recommendation: B. List permissions give no access, and the role is changed in that run anyway.
  Also to confirm then: the create permissions of answer 15a.2 are in addition to the six.

**N4. The doctor wants to read the sign-in pool, and every pool permission is hard-denied (blocks
nothing; a warning in every env-up run).** Example: every run prints `CANNOT-VERIFY pool` (REPORTED
live). `iam.workloadIdentityPools.*` is in the tier that no role may ever hold (VERIFIED
`ACCESS:bootstrap/roles/roles.yaml:58`).
- A: keep the warning.
- B: drop the check in the mode: the run has just signed in through that pool, which shows more than
  a describe would (INFERRED; the builder confirms that the pool the doctor names is the pool of the
  sign-in).
- C: allow the one read permission, as a named exemption from the hard deny. It supersedes part of
  ADR-010's 2026-10-20 ruling; its reason (a provider update can widen trust) does not apply to a read.
- Recommendation: B. A warning nobody can clear teaches people to ignore warnings, and B changes no
  rule.

**N5. "A new key is one central change", but a key must also be declared for production (blocks
nothing today).** Example: a staging project wants its first key. The parity test makes the same key
mandatory in the production config, so production gets a key nobody asked for (VERIFIED
`ACCESS:tests/test_configs.py:945`: keys must match exactly, with no exception kind).
- A: keep parity: a key is always two lines, staging and production.
- B: a named exception per side, as services have.
- Recommendation: B. No application has asked for a new key so far (REPORTED), so it can wait for
  the first one.

**N6. "One standard set for every project", but three groups of services are not for every project
(blocks 5c).** Example: the build service is needed only in staging projects; the key service only
where keys exist; the three sign-in services only where the product uses them (REPORTED, the review).
- A: one set that holds all three groups. Services are on that nobody uses, and some bring a Google
  agent with a project role (DOC).
- B: a core set for every project, plus three named add-on groups, each a fixed list that one
  central line switches on for a project.
- C: the core set only; everything else is an `extra_apis` line with a reason.
- Recommendation: B. The groups are chosen once, and a project line names a purpose, not a service.

**N7. Deployers of a register outside the mode keep their whole-repo sign-in until the project moves
(decides one test of phase 3).** Example: a consumer that is not in the mode has deployers made by
its register; F5 links the whole repo (VERIFIED `scripts/repos_wif_plan.py:154`). The plan refuses
every new key outside the mode, reading answer 2 broadly; answer 2 itself speaks of custom accounts
only. Answer 15.5 says no account signs in from every branch. Phase 8c is far away.
- A: keep the keys in the mode only. Those deployers stay open to every branch until 8c, as a known
  gap listed in the weekly report.
- B: `defaults.environment` and `deploys[].environment` are accepted outside the mode too. Whether
  F5's path outside the mode can carry it is NOT VERIFIED; the builder of phase 3 reads it first.
- Recommendation: B if the read shows no second writer on those accounts; else A with the gap named.

**N8. Does a rewritten description count against "zero changes" (blocks the migration text of phase
4)?** Example: an account says today "Cloud Run runtime identity of api (owner: payments team,
2026-12-16)"; the derived text of answer 15.1 has the same facts in another wording. Answer 3 allows
a switch only after a dry run with zero changes.
- A: "zero changes" means no change in who can do what. One `update-description` per account, and
  one empty secret per service that had none (answer 15.2), are expected and listed.
- B: the derived text must equal today's text, so the template is bent to reproduce old texts.
- Recommendation: A. B cannot be met for texts written by hand.

**N9. The fleet's own read identity signs in from any branch (blocks nothing in this plan).**
Example: a pull request in ACCESS runs its dry run as a read-only identity from the pull request's
branch (VERIFIED `ACCESS:docs/adr/ADR-012-fleet-identities-read-any-branch-write-main.md:46`: usable
from any branch, holds no write permission). Answer 15.5 says no account signs in from every branch,
read-only ones included, and that pull-request checks do without a cloud identity.
- A: the answer covers it. ACCESS pull requests lose their live dry run; the dry run happens on
  `main` after the merge or by a manual run, before the apply.
- B: the answer is about a project's accounts. The fleet's read identity stays as ADR-012 decided,
  and that ADR records it as the one named exception.
- Recommendation: the owner decides; it changes how every ACCESS change is reviewed. If asked: B,
  because the dry run before the merge is what makes "zero drift, then apply" checkable.

## 17. Evidence index

**Read again for revision 3 (2026-12-22, after v8.5.0).** RW, this worktree: `scripts/repos_derive.py:3-34`;
`scripts/repos_plan.py:253-398` (rule markers 2 to 19); `scripts/repos_wif_plan.py:136-154`;
`scripts/repos_protected.py:18-39`; `actions/env-up/verdict.sh:2-151` (V1 to V6 markers);
`actions/env-up/doctor-gcp.sh:169-177`; `.github/workflows/env-up.yml` lines 134, 159, 203-205, 280,
296-350 (the `needs` and `register_path` lines), 351, 398, 405; `.github/workflows/repos-wif-link.yml:221-223`;
`.github/workflows/repos-deploy-scope.yml:195-200, 255`; `.github/workflows/repos-secrets.yml:218-222`;
`docs/repos-register.md:827-830, 886-890, 930-941, 1247-1256, 1268-1273, 1282-1327` (headings and
those lines); `docs/repos-deploy-scope.md:59-62, 124-133`; `docs/repos-secrets.md:80-85`;
`docs/bootstrap-pubsub.md:245, 352-356, 491, 516-521`; `docs/env-up.md:738-748`; `DECISIONS.md:230-234`;
tags `v8.5.0` (an ancestor of this branch) and `v8.6.0` (not an ancestor; `service-alerts.yml` read at
the tag). Absent, each with a positive control: `cloud_run_job`, `push_signer`, `adopt` in the planner,
schema and derive files; a resolve script; `report_only` in `repos-environments.yml`.

ENGINE (main, latest tag v1.19.1): `engine/providers/gcp.py` lines 700-756 (nine grant kinds, none for
a bucket or a schedule), 1250-1256, 1867-1869, 1908-1916, 2010 (name only), 2180-2185, 2408-2449,
2813-2830; `tests/` file names. Absent, with a positive control: any hand-over key.

ACCESS (main): `bootstrap/roles/org/repoAdmin.yaml` (whole, 35 lines); `bootstrap/roles/roles.yaml:36-62, 70-74`;
`bootstrap/provisioner-roles.txt:48-53`; `bootstrap/roles/org/` file names; `tests/test_configs.py:938-950, 1550-1586`;
`DECISIONS.md` index line 7 and lines 411-432 (S1 to S6); `docs/adr/ADR-016-project-baseline.md:144-149`;
`docs/adr/ADR-010-project-owned-repo-links.md:200-203`; ADR-012 line 46; consumer A's prod config
lines 194-200; the latest commit on main.

**Carried over from revision 2, not read again.** Every `ENGINE:engine/providers/gcp.py` line not
listed above (540 to 671, 1004 to 1215, 1371 to 1850, 2553 to 2562, 2665 to 2723) and
`kubernetes.py:224`; `bootstrap-pubsub.yml`; ADR-008, ADR-013, the ADR-010 amendments; ACCESS decision
2026-11-14; consumer A's config lines for the cross-project grant. RW line numbers of revision 2
that v8.5.0 moved were replaced by the lines above or dropped.

**REPORTED, not read by me.** By the coordinator: the live proof of phase 1 and what is still to
prove; the doctor's pool warning; the state of the early fix beyond what ACCESS main shows; what
each consumer's session answered; where consumer A's test workflow runs and how its Environments
are set. By the review: the count of 56 accounts and their homes; the 11 whole-repo sign-ins; the
fixed grants of the job kind; the proposed service set; that an apply only switches services on;
that no application has asked for a key.

**Not read.** ADR-005, ADR-014; `docs/workflow-contract.md`; `prune_baseline`'s body;
`taskQueueDeployer.yaml`; `tests/test_role_defs.py`; F5's code path outside the mode beyond line 154;
any consumer's repo; any live system.
