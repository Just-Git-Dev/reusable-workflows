# `bootstrap-r2-bucket.yml`

Converge **one** Cloudflare R2 bucket for public downloads: the bucket exists, a custom domain
on your zone serves it, the `r2.dev` managed public URL is **off**, and a real object round
trip proves the public path works. Idempotent: a second run changes nothing and says so.

```yaml
uses: Just-Git-Dev/reusable-workflows/.github/workflows/bootstrap-r2-bucket.yml@v8.10.0
```

Since v8.2.0 it can also make a [private bucket](#private-mode-mode-private), with no public address at all.

## What a run does

This is public mode, the default.

| Step | Cloudflare API call | Rule |
|---|---|---|
| Ensure the bucket | `GET` then `POST /accounts/{id}/r2/buckets` | Created only if `GET` answers 404 |
| Ensure the custom domain | `GET` then `POST .../buckets/{name}/domains/custom` | Attached only if absent; re-enabled if attached but disabled; **fails** if already attached under a different zone |
| Ensure `r2.dev` is off | `GET` then `PUT .../buckets/{name}/domains/managed` | Switched off only if on |
| Probe | `PUT`/`DELETE .../buckets/{name}/objects/{key}` + public `GET`s | See below; also fails if `GET /` answers `200` (a public listing) |

Every call is checked for `success: true`; a failed call stops the run and prints
Cloudflare's own error text. Bucket and domain endpoints carry the `cf-r2-jurisdiction`
header (`jurisdiction` input).

### Why `r2.dev` is switched off

The managed `r2.dev` URL is rate-limited, uncached and meant for development. A bucket
served from a custom domain gets Cloudflare's CDN, and leaving `r2.dev` on would publish the
same objects at a second, uncontrolled address.

### The probe

1. Upload a one-line object `_probe-<run_id>-<attempt>.txt` through the Cloudflare REST API
   (`PUT .../objects/{key}`), **using the same API token** — no S3 keys are needed here.
2. `GET https://<custom_domain>/<probe key>?cb=<run_id>-<attempt>` until it answers `200`
   **with the bytes just uploaded**. A fresh custom domain needs time for ownership checks and
   its certificate, so the poll retries every `probe_poll_seconds` up to
   `probe_timeout_seconds`, then fails.
3. `GET https://<custom_domain>/` and assert it does **not** answer `200`. A bucket must not
   publish a listing of its objects; a `200` at the root is treated as a public listing and
   fails the run. Any other status (`403`, `404`, ...) passes; no answer or a `5xx` fails
   because the absence of a listing could not be verified. The check runs once, after the
   domain is serving.
4. Delete the probe — on success **and** on failure, because a probe left behind is public.
   The delete is armed *before* the upload is sent, so it also runs when the upload's response
   is lost (a timeout after the object was stored). Deleting an object that is not there
   (`404`) counts as deleted.

The REST upload endpoint is capped at 300 MB per object; a probe is a few bytes.

## Private mode: `mode: private`

> **Added in v8.2.0.** Before it, every bucket this workflow makes is public.

For a bucket that must never be reachable by a public address. No domain, no zone, no probe.
`mode: public`, the default, is today's behaviour, exactly.

| Step | Rule in private mode |
|---|---|
| Validate `mode` (in every mode) | `public` or `private`, else `::error::mode must be public or private (got '<value>').` |
| Validate | `custom_domain` and `zone_id` must be empty: `::error::custom_domain and zone_id must be empty with mode: private.` |
| Ensure the bucket | as in public mode: created only if `GET` answers 404 |
| Check custom domains | `GET .../domains/custom`: **any** attached domain, enabled or not, fails the run |
| Check `r2.dev` | `GET .../domains/managed`: switched on fails the run |
| Probe | none. No object is written, read or deleted |

It **reports** a public address and never removes one. Taking an address away can break whoever uses it, and
one on a bucket meant to be private needs a person to ask how long it was open:

- `::error::bucket <name> is meant to be private but has custom domain(s): <domains>. Detach them in the Cloudflare dashboard (R2 → <name> → Settings → Custom Domains), then re-run.`
- `::error::bucket <name> is meant to be private but its r2.dev public URL is on. Switch it off in the Cloudflare dashboard (R2 → <name> → Settings → Public Development URL), then re-run.`

Both checks run, and both messages are printed, before the run stops. A check whose answer cannot be read
fails the run. **A missing field is "cannot be read", never "off" or "none":** `result.domains` must be a list
and `result.enabled` must be `true` or `false`, or the run stops with `::error::could not tell whether bucket
<name> is private: Cloudflare's answer has no <domains list | enabled field>.` (Public mode still reads a
missing `enabled` as off, as today.) Both run on a bucket this run just created too.

Outputs: `public_url` is empty, `domain_attached` is `false`, `changed` equals `bucket_created`. The summary
table shows `Bucket`, `Custom domains: none`, `r2.dev public URL: off`.

Token: only **Workers R2 Storage: Edit** on the account. No zone permission.

**What "private" does not cover.** Anyone with an R2 key for the bucket, a signed link, or a Worker bound to
it can still serve its files. This workflow cannot see those.

```yaml
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/bootstrap-r2-bucket.yml@v8.10.0   # mode needs v8.2.0
    with:
      mode: private
      account_id: ${{ vars.CLOUDFLARE_ACCOUNT_ID }}
      bucket_name: my-private-bucket
    secrets:
      cloudflare_api_token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
```

## Inputs

| Input | | Default | Notes |
|---|---|---|---|
| `account_id` | required | | Cloudflare account id (32 hex characters) |
| `bucket_name` | required | | 3–63 chars, lower-case letters, digits, hyphens |
| `mode` | optional | `public` | **added in v8.2.0.** `public` or `private`; anything else is refused. See [Private mode](#private-mode-mode-private) |
| `custom_domain` | public mode | | Hostname to serve the bucket on, e.g. `downloads.example.com`. Must be empty in private mode |
| `zone_id` | public mode | | Id of the zone that owns `custom_domain` (32 hex characters). Must be empty in private mode |
| `jurisdiction` | optional | `default` | `default`, `eu`, `us`, `fedramp` or `fedramp-high`; fixed at bucket creation |
| `location_hint` | optional | empty | `apac`, `eeur`, `enam`, `weur`, `wnam` or `oc`; only used when the bucket is **created** |
| `probe_timeout_seconds` | optional | `300` | How long to wait for the custom domain to start serving |
| `probe_poll_seconds` | optional | `15` | Seconds between probe attempts |
| `timeout_minutes` | optional | `15` | Job timeout |

Since v8.2.0 `custom_domain` and `zone_id` are optional in the workflow's declaration, because private mode
has neither. In public mode a missing one still stops the run before any call, now from the validation step
(`::error::custom_domain is required with mode: public.`, same for `zone_id`) rather than from GitHub at start-up.

## Secrets

| Secret | | Notes |
|---|---|---|
| `cloudflare_api_token` | required | See token permissions below |

### Token permissions

An **account-scoped** token with:

- **Workers R2 Storage: Edit** — create the bucket, manage its domains, upload and delete the
  probe object.
- **Zone: Zone: Read** and **Zone: DNS: Edit** on the zone named by `zone_id` — attaching a
  custom domain creates its DNS record on that zone.

Verify these against the token-permission list in the Cloudflare dashboard before first use;
a missing permission surfaces as a Cloudflare `authentication`/`permission` error naming the
failed call.

## Outputs

| Output | Value |
|---|---|
| `changed` | `true` if the run created or modified anything, else `false` |
| `bucket_created` | `true` if this run created the bucket |
| `domain_attached` | `true` if this run attached or re-enabled the custom domain |
| `public_url` | `https://<custom_domain>`; empty in private mode |

## Copy-paste

```yaml
name: Bootstrap downloads bucket

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  bucket:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/bootstrap-r2-bucket.yml@v8.10.0
    with:
      account_id: ${{ vars.CLOUDFLARE_ACCOUNT_ID }}
      bucket_name: my-bucket
      custom_domain: downloads.example.com
      zone_id: ${{ vars.CLOUDFLARE_ZONE_ID }}
    secrets:
      cloudflare_api_token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
```

Pair it with [`publish-r2-artifact`](publish-r2-artifact.md): this workflow makes the bucket
and its public address; that one puts files in it.

## Concurrency

`bootstrap-r2-bucket-<account>-<bucket>`, without `cancel-in-progress`. Two runs against one
bucket would race on the create and the domain attach.

## Test cases for v8.2.0

In a new file, `tests/run_bootstrap_r2_private_tests.py`, against a fake `curl` that records every call. The
existing public-mode cases stay where they are and must pass unchanged, so a step that reads `MODE` takes an
*unset* `MODE` as `public` (`${MODE-public}`); an *empty* one is refused.

1. `mode` not given: the same calls in the same order as v8.1.0.
2. `mode: public` without `custom_domain`, and without `zone_id`: exit 1 with its message, no call.
3. `mode: ''` and `mode: Private`: refused with the `mode must be` message, no call.
4. `mode: private` with `custom_domain` or `zone_id` set: exit 1 with the message, no call.
5. Private, the bucket is absent: created; both checks run; `changed` and `bucket_created` are `true`,
   `domain_attached` is `false`, `public_url` is empty.
6. Private, the bucket exists and is clean: only `GET` calls, `changed` is `false`.
7. Private, one enabled domain, and one disabled domain: each fails and is named.
8. Private, `r2.dev` on: fails. With a domain as well: both messages are printed.
9. Private, the answer has no `domains`, `domains` is `null`, or there is no `enabled`: exit 1 with `could not
   tell`. An empty `domains` list: passes.
10. Private, either check answers 403 or 500, `success: false` (even with a clean-looking `result`), an empty
    answer, or no answer at all: exit 1. A read that fails is never an empty result.
11. No private case ever sends a `PUT`, a `DELETE`, or any call to an object or to a zone.
