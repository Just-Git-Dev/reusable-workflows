# cloud-run-domain-mapping

> **Spec — not yet released.** Design of record (2026-12-04) for `cloud-run-domain-mapping.yml`,
> which does not exist yet. The builder writes red tests from "Test cases", then the workflow.

Create the Cloud Run **domain mappings** an environment needs, for given
`(domain, service, region)` triples, and **never write DNS**. Step 6 of [env-up](env-up.md); also
callable alone.

## Why a mapping-only workflow

[`bootstrap-cf-service.yml`](bootstrap-cf-service.md) (mode `dns-only`) creates the mapping
**and** upserts the CNAME in Cloudflare. A DNS zone has exactly one writer: the
access-provisioning repo's DNS engine owns every record of a managed zone. A second writer
(that workflow's "Upsert the DNS record" step) would fight it. So this workflow keeps only the
mapping half, and the CNAME it needs is a **prerequisite** it checks, never a thing it makes.

It also fixes the order that went wrong by hand before: a mapping created **before** its CNAME
resolves can sit with no certificate indefinitely. This workflow refuses to create one until the
CNAME already points at Google.

## What it does, per mapping

| State found | Action | Exit |
|---|---|---|
| `<domain>` has two labels or fewer (`example.dev`), so it is a zone apex | refuse: "apex mappings need A/AAAA records; out of scope" | 1 |
| `SA` is not a verified owner of a domain covering `<domain>` | refuse, naming the Search Console fix | 1 |
| `<service>` does not exist in `<P>`/`<region>` (`gcloud run services describe <service> --region=<region> --project=<P>` answers `NOT_FOUND`; a `PERMISSION_DENIED` is `CANNOT-VERIFY`, never "missing") | refuse, naming F7 | 1 |
| CNAME of `<domain>` is not `ghs.googlehosted.com` | refuse, naming the DNS fix (below) | 1 |
| no mapping, CNAME correct | **create** `gcloud beta run domain-mappings create --service=<service> --domain=<domain> --region=<region> --project=<P>` | 0 |
| mapping exists for `<service>`, cert ready | `no-op` | 0 |
| mapping exists for `<service>`, cert not ready, mapping younger than `stuck_after_hours` | `pending`: a `::warning::` with the condition message | 0 |
| mapping exists for `<service>`, cert not ready, older than `stuck_after_hours` | `stuck`: refuse with "delete the mapping by hand and re-run; this workflow never deletes" | 1 |
| mapping exists for **another** service | refuse: "mapped to `<other>`; this workflow never re-targets" | 1 |

Checks run per mapping in the order of the rows above (apex, ownership, service, CNAME, mapping
state). All checks for all mappings run before the first create (a run that would refuse any
mapping creates none). Creates then run in input order.

**Apex rule, a known limitation.** "Two labels or fewer" is a label count, not a public-suffix
lookup. An apex under a multi-label public suffix (`example.co.uk`, three labels) is not caught by
the first row; it then fails the CNAME row (an apex has no CNAME), whose fix text is misleading
for an apex. Accepted rather than adding a public-suffix list dependency; such a domain is out of
scope either way.

"Cert ready" = the mapping's `status.conditions` has `Ready=True` **and**
`CertificateProvisioned=True`, read from
`gcloud beta run domain-mappings describe --domain=<domain> --region=<region> --project=<P> --format=json`.
Age = now minus `metadata.creationTimestamp` of that answer.

## Design decisions

**M1. Cert pending reports, it does not fail.** This reuses the ruling already in
`bootstrap-cf-service.yml` (its certificate wait, "NOT a failure: ... Failing here would make a
green run mean 'Google was quick today'"). The mapping and DNS are correct; the certificate lands
on Google's schedule. The workflow does not wait for it: the next env-up re-run reads it, or the
app's own health check does.

**M2. But a mapping that never gets its cert fails.** Reporting a stuck mapping as `pending`
forever would hide the exact failure seen before (a mapping made before its CNAME). After
`stuck_after_hours` (default 24) a not-ready mapping is an error. The fix is a hand delete because
this workflow has no delete path (its identity's role does carry `run.domainmappings.delete`, for
`bootstrap-cf-service`'s re-target; see "Identity and required permissions"). The 24 h default follows
Google's stated issuance window (INFERRED; not measured here).

**M3. No Cloudflare credential at all.** The workflow declares no Cloudflare secret or input, so
"never writes DNS" holds by construction, not by a branch in a script. It reads DNS only through a
public resolver.

**M4. No re-target, no delete.** `bootstrap-cf-service.yml` has `retarget_from`; this workflow does
not. Moving a live hostname to another service stays a deliberate act outside bring-up.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `workload_identity_provider` | yes | | WIF provider the project's `domain-mapper` SA is bound through |
| `service_account` | yes | | the project's `domain-mapper` SA email (`SA`), never `repo-admin` (see "Identity and required permissions") |
| `project_id` | yes | | the GCP project (`P`) |
| `mappings` | yes | | one mapping per line: `<domain> <service> <region>`; blank and `#` lines skipped; any other shape refuses the run |
| `dns_resolver` | no | `1.1.1.1` | resolver the CNAME check asks |
| `stuck_after_hours` | no | `24` | age after which a not-ready mapping is an error |
| `dry_run` | no | `false` | run every check, print what would be created, create nothing |
| `environment` | no | `repo-admin` | the caller environment; the run refuses unless it is `repo-admin` on `main`, like F5-F8 |

No secrets.

## Identity and required permissions

**`SA` is a dedicated `domain-mapper` account, not `repo-admin` (owner ruling 2026-12-04).** The
access-provisioning repo already defines a least-privilege custom role for exactly this job,
`domainMapper` (its `bootstrap/roles/org/domainMapper.yaml`), created by an earlier owner ruling
"as a least-privilege identity instead of widening repo-admin". So each environment's project gets
a `domain-mapper` SA holding `domainMapper`, WIF-bound to the root repo's `repo-admin` GitHub
Environment (so it, too, is reachable only from `main`), declared in that project's
access-provisioning config. `repoAdmin` gains nothing. The role's permissions:

- `run.domainmappings.get`, `run.domainmappings.create` (and `run.domainmappings.delete`, which
  this workflow never calls; the role carries it for `bootstrap-cf-service`'s `retarget_from`)
- `run.authorizeddomains.list`: the ownership pre-flight reads it, and `domain-mappings create`
  needs it. Measured, not assumed: a `retarget_from` run's `create` failed with exactly this
  permission denied (DECISIONS 2026-10-23, "bootstrap-cf-service: pre-flight authorized domains")
- `run.services.get` (the target service must exist)

A role's permissions are changed only in its role file and applied by the org owner with the
access-provisioning repo's `bootstrap/manage-roles.sh`; Provision then binds the role.

Plus, outside IAM: `SA` must be a **verified owner** of the base domain in Google Search Console
(verification is per account; no IAM permission substitutes for it). The access-provisioning
repo's Search Console config manages those owners.

## The fixes it prints

| Refusal | Fix printed |
|---|---|
| not a verified owner | "access-provisioning repo: add `SA` as an owner of `<base domain>` in its Search Console config; merging applies it" |
| CNAME missing or wrong | "access-provisioning repo: add `<domain> CNAME ghs.googlehosted.com`, DNS-only (`proxied: false`), to its DNS zone file; merging applies it. Found: `<answer or none>`" (plus "probably proxied" when only A records answer) |
| target service missing | "run F7 (repos-deploy-scope) first: `<service>` does not exist in `<P>`/`<region>`" |
| `SA` cannot authenticate or lacks a permission (fires when `SA` cannot mint an access token, or the authorized-domains listing answers anything but HTTP 200; a `PERMISSION_DENIED` from the service `describe` is only the `CANNOT-VERIFY` line, not this fix) | "access-provisioning repo: declare the `domain-mapper` SA in `<P>`'s config holding `domainMapper`, WIF-bound to `<root>`'s `repo-admin` Environment, and run its Provision" |
| stuck | "the mapping is `<age>` h old with no certificate (`<condition message>`): delete it by hand, then re-run" |

## Test cases

Step-body tests (`tests/run_*.py` style, in `make step-bodies`): extract the check and create
step bodies from `cloud-run-domain-mapping.yml`, run them with stub `gcloud`, `dig`, `curl` and
`date` on `PATH`; each stub logs its argv. Each case is first seen failing.

1. CNAME resolves to `ghs.googlehosted.com.`, no mapping → exactly one
   `gcloud beta run domain-mappings create --service=<s> --domain=<d> --region=<r> --project=<P>`
   in the log; exit 0.
2. CNAME resolves elsewhere (or nothing) → exit 1, the error names the DNS fix and the answer
   found; no `create` in the log.
3. No CNAME but A records answer → exit 1 with the "probably proxied" hint.
4. Mapping exists for the same service, `Ready=True`, `CertificateProvisioned=True` → `no-op`,
   exit 0, no `create`.
5. Mapping exists, cert `Unknown`, created 2 h ago (fake clock) → `::warning::`, exit 0, no write.
6. Same, created 30 h ago → exit 1, the "stuck ... delete it by hand" fix; no `delete` in the log.
7. Mapping exists for another service → exit 1, "never re-targets"; no write.
8. Authorized-domains answer does not cover the domain → exit 1 with the Search Console fix; the
   CNAME is not even asked (ownership is checked first).
9. Two mappings, the second refused → **no** `create` for the first either (checks before writes).
10. `dry_run: true`, mapping missing, CNAME correct → `would create`, no `create` in the log.
11. Never calls Cloudflare: across every case above, the `curl` stub log has no `cloudflare.com`
    URL, and (structural test) the workflow file declares no `secrets:` and contains no
    `cloudflare.com` string.
12. Malformed `mappings` line (2 fields) → exit 1 before any `gcloud` call.
13. Apex domain (`example.dev`) → exit 1 "apex out of scope", before any `gcloud` call.
14. Re-run on a finished environment (every mapping `no-op`) → the log holds only `describe`,
    `dig` and the authorized-domains `GET`: zero writes.
15. Target service missing (`run services describe` answers `NOT_FOUND`) → exit 1 naming F7; the
    CNAME is not asked and no `create` is in the log. Same with `PERMISSION_DENIED` → exit 1
    `CANNOT-VERIFY`, never "does not exist". 15c: `SA` cannot mint an access token → exit 1 with
    the "declare the `domain-mapper` SA" fix and no `create` in the log.
16. Check order: on a mapping that passes every check, the stub log holds, in this order, the
    authorized-domains `GET`, `run services describe`, `dig`, then `domain-mappings describe`
    (the apex check makes no call).
