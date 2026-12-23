# release-plan

Reusable workflow (`release-plan.yml`) for the second stage of the shared release flow, run
after the release PR is merged. Read-only throughout: the merge guard, the CLI self-test, the one
manifest, the publish order and the `breaking-approved` approval (`plan`), then `resolve` (validate, ci-green, resolve refs and
images, contract states) and `service-gates`. With `rehearsal: true` it skips only the merged-PR
check and runs the rest, so a release can be rehearsed with zero writes.

Since v8.7.0 the `resolve` job also runs `release-flow deploy-start`, with the read token. For a
listed service in dispatch mode (object form of `deploy_workflow`) it fails the plan when the repo
is not fit to have its deploy started by the flow (P1 to P9). For a listed service in release mode
(string form) it never fails: at most it warns (Q2W) that the workflow no longer starts on the
release event, so release mode is otherwise unchanged. See
[release-flow.md, Dispatch mode](release-flow.md#dispatch-mode-publish-then-start-the-deploy-on-main-since-v870).

Inputs, outputs (`manifest`, `manifest-sha256`, `pr`, `order`, `rehearsal`, `resolved`, `checks`, `breaking`, `labels`, `ci-filters`) and the caller
example: see [release-flow.md, `release-plan.yml`](release-flow.md#release-planyml). The token
rules and the `RELEASE_FLOW_TREE` pin are in the same page.

Credentials: either the App (`client-id`, the App's Client ID, plus the optional secret
`RELEASE_APP_KEY`) or the optional secret `github-token`, never both. In token mode the `resolve`
and `service-gates` jobs hold that token, and its scope is the caller's responsibility. See
[Credentials](release-flow.md#credentials).
