# ensure-firebase-auth

> **Added in v8.2.0.** This page is the specification the workflow is built from, test-first from
> [Test cases](#test-cases). No release before v8.2.0 has it.

Sets three Firebase Authentication settings of one project, reads them back, and returns the
non-secret values a web app needs to sign people in. A second run with the same inputs writes nothing.

| Setting | Enforced to |
|---|---|
| authorized domains (which sites may open a sign-in) | exactly `authorized_domains`, plus `<gcp_project>.firebaseapp.com` |
| test phone numbers (sign in with a fixed code, no SMS sent) | exactly the numbers in the `test_phone_numbers` secret |
| SMS regions (where a real SMS may go) | exactly `sms_allowed_regions`; empty, the default, means **no region**, so no SMS |

```yaml
uses: Just-Git-Dev/reusable-workflows/.github/workflows/ensure-firebase-auth.yml@v8.3.0   # first exists in v8.2.0; the release stamps this pin
```

## What a person does first

These steps are in the Firebase console and only once per project. The workflow checks them and stops
with the click path if one is missing; it never does them.

1. `https://console.firebase.google.com` → **Add project** → choose the existing Google Cloud project →
   accept the terms.
2. **Authentication** → **Get started** → **Sign-in method** → enable each provider the app uses.
3. **Project settings** (gear) → **General** → **Your apps** → **Web** (`</>`) → register an app.

## Inputs

| Input | Required | Default | Notes |
|---|---|---|---|
| `gcp_project` | yes | | project id |
| `wif_provider` / `service_account` | yes | | the login; see [Required IAM](#required-iam) |
| `authorized_domains` | yes | | hostnames, separated by commas, spaces or new lines. Lower case; no scheme, port, path or `*`. `localhost` is allowed, and is **removed** if you do not list it |
| `sms_allowed_regions` | no | `''` | two-letter region codes, comma-separated (`IN,SG`). Empty = none |
| `web_app_name` | no | `''` | display name of the web app whose values are returned. Empty = the project's only web app |
| `required_providers` | no | `''` | comma list of `google.com` and `phone`: the run fails if one is off. Empty = not checked |
| `allow_no_test_numbers` | no | `false` | `true` = an empty `test_phone_numbers` is meant, and every live test number is removed |
| `environment` | no | `''` | GitHub environment of the calling repo the job runs in. Empty = none. It must already exist with its branch rule ([repos-environments](repos-environments.md)) |
| `dry_run` | no | `true` | `true` = check, read, print the plan, write nothing |

The job declares `environment: ${{ inputs.environment != '' && inputs.environment || null }}`. With an
environment GitHub adds one deployment per run, named after it; keep that name apart from the label
`deploy-cloud-run` uses ([why](deploy-cloud-run.md#three-kinds-of-deployment-record-kept-apart)).

## Secrets

| Secret | Required | Notes |
|---|---|---|
| `test_phone_numbers` | unless `allow_no_test_numbers` | a JSON object, number to code: `{"+16505550100": "123456"}`. At most 10 entries. Number: `^\+[1-9][0-9]{7,14}$`. Code: `^[0-9]{6}$` |

If the secret is empty and `allow_no_test_numbers` is `false`, the run stops before any login:
`::error::test_phone_numbers is empty. If it lives in a GitHub environment, pass it by name and set
'environment'. To remove every test number on purpose, set allow_no_test_numbers: true.` A secret that did
not arrive must never read as "remove them all". Setting both is refused:
`::error::test_phone_numbers is set and allow_no_test_numbers is true: choose one.`

**Numbers and codes are never printed.** Anyone who knows one can sign in as that test user. Both are
masked before anything else runs, stay out of command lines (the request body goes on standard input),
and a response body is never echoed, not even on an error: only the HTTP code and Google's
`error.status` are. The log and summary show counts only. A bad entry is named by position, counted from 1.

**The numbers sit on the runner's disk for a short time.** The first step writes the checked numbers and codes to
a file in `RUNNER_TEMP` (mode 600) for the last step. The secret itself reaches only the first step, not the
last one. The file is removed by the last step, and by a final step that runs `always()`, so also when the login
fails or the run is cancelled. While it exists, the two Google actions (login, gcloud set-up) run on the same
machine. The runner is a throwaway machine. The last step keeps every Google answer in one fixed folder,
`RUNNER_TEMP/firebase-auth-work`, and removes that folder when it ends. If the step is killed (SIGKILL or
SIGTERM) while an answer is on disk, it cannot clean up; the final `always()` step then removes the folder
too, together with the input file.

**A test code must not occur inside an output.** The codes are masked, and GitHub drops a job output that
contains a masked value. So a code `123456` would silently empty an `app_id` that happens to hold those six
digits. The run checks every output against every number and code **before it writes**, and refuses:
`::error::a test code also occurs in output <name>: choose another code. Nothing was written.` The code and
the output's value are not printed.

**If the secret lives in a GitHub environment**, pass it by name and set `environment`. GitHub documents that
this works; the [proof run](deploy-cloud-run.md#the-proof-run) confirms it before this workflow is merged. If it
does not arrive, the refusal above fires, and the fallback is a repository secret of the same name, with the
caller's line unchanged. What arrives and what does not:
[Secrets and variables of the Environment](deploy-cloud-run.md#secrets-and-variables-of-the-environment).

### Messages for a bad input

Every problem is printed, then the run stops with exit 1, before any login. Each starts `::error::`.

| Problem | Message |
|---|---|
| the secret is not JSON, or not an object | `test_phone_numbers is not a JSON object of number to code` |
| more than 10 entries | `test_phone_numbers has <n> entries, at most 10` |
| a bad number | `test_phone_numbers entry <i>: not a phone number in +<country><number> form` |
| a bad code, or a code that is not text | `test_phone_numbers entry <i>: the code must be 6 digits, in quotes` |
| the same number twice | `test_phone_numbers entry <i>: this number is listed twice` |
| `gcp_project` is not a project id | `gcp_project '<value>' is not a project id` |
| `authorized_domains` is empty | `authorized_domains is empty` |
| a bad domain, upper case included (it is refused, not lowered) | `authorized_domains: '<value>' is not a lower-case hostname (no scheme, port, path or *)` |
| a bad region | `sms_allowed_regions: '<value>' is not a two-letter region code in upper case` |
| an unknown provider | `required_providers: '<value>' is not google.com or phone` |

### Messages when Google does not answer as expected

| Problem | Message |
|---|---|
| the permission check cannot be read | `could not check <service_account> on project <gcp_project> (HTTP <code>). Nothing was written.` |
| any other read fails, except the "not found" cases in [When a console step is missing](#when-a-console-step-is-missing) | `could not read <what> (HTTP <code>, <error.status>). Nothing was written.` |
| the `PATCH` fails | `could not update the sign-in settings (HTTP <code>, <error.status>). Re-running is safe.` |
| the read-back itself fails | `updated, but could not read the settings back (HTTP <code>). Re-run to check.` |

## What a run does

1. Validate every input and the secret. Print every problem, then stop if there is one.
2. Log in and check the five [permissions](#required-iam) on the project (`testIamPermissions`,
   read-only). A gap: `<service_account> lacks <permissions> on project <gcp_project>. Nothing was written.`
3. Read the Firebase project (`GET firebase.googleapis.com/v1beta1/projects/<p>`). Not found → stop.
4. List its web apps (all pages, deleted ones ignored) and choose one. None, several or no match → stop.
   Read that app's config, and check that no output is empty and that none holds a test number or code.
5. Read the sign-in settings (`GET identitytoolkit.googleapis.com/v2/projects/<p>/config`). Not found → stop.
6. Check `required_providers`: `phone` from `signIn.phoneNumber.enabled` in step 5's answer;
   `google.com` from `enabled` in `.../defaultSupportedIdpConfigs/google.com`. That second answer can hold
   an OAuth client secret: only `enabled` is read from it and nothing else is stored.
7. Compare and print the plan. A dry run goes to step 10.
8. One `PATCH` of the same config with an `updateMask` naming **only** the settings that differ, out of
   `authorizedDomains`, `signIn.phoneNumber.testPhoneNumbers`, `smsRegionConfig`. No difference = no
   `PATCH`. No other setting is ever sent.
9. Read the config again and compare all three. A difference fails the run:
   `read-back differs: <setting names>`, with no test number shown.
10. Set the outputs from the config read in step 4.

Lists are compared as sets, so order does not matter. "No SMS region" is written as
`{"allowlistOnly": {"allowedRegions": []}}`. It reads back as correct when `allowlistOnly` is present with
`allowedRegions` empty or absent. A config with **no** region policy at all is *not* "none": it is a
difference.

### When a console step is missing

Each stops the run with exit 1, on a dry run too. Nothing has been written.

| Found | Message |
|---|---|
| not a Firebase project | `<project> has no Firebase project. Open https://console.firebase.google.com → Add project → choose <project> → accept the terms, then re-run.` |
| sign-in never started | `Firebase Authentication is not started in <project>. Open https://console.firebase.google.com/project/<project>/authentication → Get started, then re-run.` |
| **no web app** | `<project> has no Firebase web app. Open https://console.firebase.google.com/project/<project>/settings/general → Your apps → Web (</>) → register one, then re-run.` |
| several web apps, `web_app_name` empty | `<project> has <n> web apps: <names>. Set web_app_name to one of them.` |
| no web app, or more than one, with that name | `<n> web apps are named '<name>' in <project>. Found: <names>.` |
| a required provider is off | `sign-in provider <provider> is off in <project>. Open https://console.firebase.google.com/project/<project>/authentication/providers → <Google or Phone> → Enable, then re-run.` |

### Plan output

```text
plan for my-project-staging (dry run)
web app: my-app-web
would update authorized domains: + stage-app.example.com, - localhost
unchanged test phone numbers: 2
would update SMS regions: not set -> none
```

When the numbers differ the line is `would update test phone numbers: 2 live, 3 wanted`, or, for equal
counts, `would update test phone numbers: 3, entries differ`. A live SMS policy that allows every region by
default shows as `would update SMS regions: every region except 2 -> none` (`every region -> none` if it
blocks none). A real run prints `updated ...`, then
`read back: 3 settings match`.

## Outputs

All are public by design: the app sends them to every browser. The workflow writes them to no repo; the
caller passes them on.

| Output | From the web app's config |
|---|---|
| `api_key` | `apiKey` |
| `auth_domain` | `authDomain` |
| `project_id` | `projectId` |
| `app_id` | `appId` |
| `messaging_sender_id` | `messagingSenderId` |
| `changed` | `true` if the run wrote anything, else `false`. It is also `true` when the `PATCH` was sent and its answer was lost (a timeout, no answer, or a 5xx), because Google may have applied it: the run then exits 1 and says so |

An empty one of the first five fails the run: `web app config has no <field>`. On a dry run they are
returned too. They must not be masked: GitHub drops a job output that contains a masked value.

The Firebase web API key only names the project. What protects the project is the authorized-domain list
and the app's own server-side checks.

## Required IAM

On the project, for `service_account`. These five permissions, and no others, are the custom role
`firebaseAuthConfigurer`:

```text
firebase.projects.get
firebase.clients.get
firebase.clients.list
firebaseauth.configs.get
firebaseauth.configs.update
```

Absent on purpose: every `firebaseauth.users.*` (it cannot read or create a user),
`firebaseauth.configs.getSecret` and `getHashConfig` (it cannot read a provider's secret or the password
hash settings), and every `create`.

`firebaseauth.configs.update` covers the whole sign-in configuration, not only these three settings;
Google has no narrower one. The `updateMask` is what limits a run.

**APIs on in the project:** Firebase Management (`firebase`), Identity Toolkit (`identitytoolkit`), Cloud
Resource Manager. The app's own sign-in also needs `securetoken`.

### Not confirmed from a file

Field names, paths and methods were read from Google's published API descriptions, and the permission
names (all usable in a custom role) from Google's permission list, both on 2026-12-16. These are proved only
by the first real run:

- that the five permissions are enough, in particular that `firebase.clients.get` returns `apiKey`, and that
  `firebaseauth.configs.get` is enough to read the Google provider's `enabled`;
- that Google accepts an empty allow-list for SMS and returns it as described. If it does not, the
  read-back fails; it never passes quietly;
- which HTTP code answers for a project where Firebase or Authentication was never started. The workflow
  treats `404` as "not started" and any other failure as "could not read", naming the code;
- that Google returns `signIn.phoneNumber.testPhoneNumbers` to this role at all. Google hides some fields
  from some roles (it does so for hash settings), and the discovery text does not say this one is shown. A
  missing field reads as "no numbers". With `allow_no_test_numbers: true` the run would then print
  `unchanged test phone numbers: 0` while numbers are live. In every other case the read-back fails, it
  does not pass. Check once by hand: set one number, run, and see that the next dry run prints
  `unchanged test phone numbers: 1`;
- the limit of 10 test numbers, and the console's button names;
- that a secret held only in the calling repo's environment reaches this workflow when passed by name. GitHub
  documents it; the [proof run](deploy-cloud-run.md#the-proof-run) settles it earlier than the first real run.

## Example caller

```yaml
name: Firebase sign-in settings
on:
  workflow_dispatch:
    inputs:
      dry_run:
        type: boolean
        default: true

permissions:
  contents: read

jobs:
  auth:
    permissions:
      contents: read
      id-token: write
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/ensure-firebase-auth.yml@v8.3.0
    with:
      gcp_project: my-project-staging
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: auth-admin@my-project-staging.iam.gserviceaccount.com
      environment: repo-admin
      authorized_domains: |
        stage-app.example.com
        stage-admin.example.com
      required_providers: google.com,phone
      dry_run: ${{ inputs.dry_run }}
    secrets:
      test_phone_numbers: ${{ secrets.STAGE_FIREBASE_TEST_NUMBERS }}
```

## Concurrency

`ensure-firebase-auth-<gcp_project>`, without `cancel-in-progress`.

## Test cases

In a new file, `tests/run_ensure_firebase_auth_tests.py`. The logic is inline in the workflow file; the tests
extract it and run it against a fake `curl` and `gcloud` that record every call.

1. All three settings differ: one `PATCH`, its `updateMask` names the three; read-back; `changed` is `true`.
2. One setting differs: the mask names only that one.
3. Nothing differs: no `PATCH`, `changed` is `false`.
4. Dry run with differences: no `PATCH`; outputs still set.
5. No web app: exit 1, the message holds the click path, no write. Same for each row of the table above.
6. Deleted web apps do not count; apps on a second page do.
7. **No number and no code appears** in the log, the summary, the outputs or any command line: on success,
   on a difference, on a bad entry, and on a Google error whose body repeats the request.
8. Empty secret: refused; with `allow_no_test_numbers: true`, live numbers are removed; both set, refused.
9. 11 numbers, a bad number, a bad code, a repeated JSON key: refused before login, by position.
10. SMS regions: no policy live → updated; read back as `{"allowlistOnly": {}}` → passes; read back as
    `allowByDefault` → fails.
11. `localhost` live and not listed: removed, and shown in the plan.
12. A Google provider answer holding a client secret: the secret appears nowhere.
13. A missing permission, or a permission answer that is not 200: stops before any write.
14. Read-back differing: exit 1, setting named, no value of a test number shown.
15. A code that occurs inside `messaging_sender_id`, and one inside `app_id`: exit 1 before any `PATCH`, the
    output named, neither the code nor the value shown. On a dry run too.
16. Each row of the two message tables: its message. For the first table: no login and no call. Two bad domains
    and a bad region in one run print three lines.
17. `Stage-App.example.com`: refused, not lowered.
18. Live SMS policy `allowByDefault` with two blocked regions: the plan line above, and the `PATCH` sets none.
19. A failed `PATCH` (a 4xx): exit 1, code and status shown, `changed` is `false`, the response body appears nowhere.
20. A `PATCH` that times out or answers 5xx: exit 1, `changed` is `true`.
21. A read that fails is never an empty result: a curl that exits non-zero, or a 200 with an empty body, stops the
    run for each read (project, permissions, apps, app config, settings, Google provider, read-back).
22. A read-back where the count matches but a code differs: exit 1, `test phone numbers` named.
23. A Google provider read that answers 403, 500 or an empty 200: `could not read the Google provider ...`, exit 1.
    A 404: the provider is off.
24. The input file has mode 600; after success, after a failed run and after a crash no file holding a number or
    code remains (run folder, `RUNNER_TEMP` and the work folder). When only the first step ran and the login
    failed, the final `always()` step removes the file. Every Google answer is written to
    `RUNNER_TEMP/firebase-auth-work/response.json`; when the last step is killed with an answer on disk,
    the final `always()` step removes that folder.
25. An unexpected error prints only its type name; curl's own error text is never printed.
