#!/usr/bin/env bash
# release-source — which commit may this run of a deploy workflow check out?
#
# A push of the default branch builds the pushed commit, with no API call. A workflow_dispatch run
# deploys a release: it must be on the default branch, the tag must be annotated and resolve to
# COMMIT, and that commit must be on the default branch. Everything else is refused, and so is any
# read that fails: it is never taken for an answer about the tag or the commit.
#
# Inputs (env, never interpolated): GH_TOKEN, TAG, COMMIT, BRANCH (the default branch).
# Outputs: `commit`, `image_tag`, `mode` to $GITHUB_OUTPUT. See docs/release-source.md.
set -eo pipefail
export LC_ALL=C   # so that [0-9a-f] below means exactly those characters

die() {
  local msg="$1"
  # A caller's value is in the message: keep it on one line, so it cannot add a workflow command.
  msg="${msg//'%'/%25}"
  msg="${msg//$'\r'/%0D}"
  msg="${msg//$'\n'/%0A}"
  echo "::error::$msg"
  exit 1
}

require_branch_ref() {
  [[ "$GITHUB_REF" == "refs/heads/${BRANCH}" ]] \
    || die "this run is on '${GITHUB_REF}'; a release deploy starts from refs/heads/${BRANCH}"
}

emit() {   # emit <commit> <mode>
  {
    echo "commit=$1"
    echo "image_tag=sha-${1:0:12}"
    echo "mode=$2"
  } >>"$GITHUB_OUTPUT"
  echo "$2: commit $1"
}

API_OUT=""
API_STATUS=""
# api <path> <jq filter> — sets API_OUT; returns 1 with API_STATUS set to "HTTP <code>" (or the
# raw message when gh printed no status).
api() {
  local errf
  errf="$(mktemp)"
  if API_OUT="$(gh api "$1" --jq "$2" 2>"$errf")"; then
    rm -f "$errf"
    return 0
  fi
  API_STATUS="$(grep -oE 'HTTP [0-9]{3}' "$errf" | tail -n1 || true)"
  [[ -n "$API_STATUS" ]] || API_STATUS="$(tr '\n' ' ' <"$errf" | cut -c1-200)"
  rm -f "$errf"
  return 1
}

case "$GITHUB_EVENT_NAME" in
  push)
    require_branch_ref
    emit "$GITHUB_SHA" build
    exit 0
    ;;
  workflow_dispatch) ;;
  *)
    die "this run was started by '${GITHUB_EVENT_NAME}'; a release deploy is started by workflow_dispatch, a build by a push to ${BRANCH}"
    ;;
esac

# Shapes first: both values go into request paths.
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "tag '${TAG}' is not vX.Y.Z"
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || die "commit '${COMMIT}' is not a 40-character sha"
require_branch_ref

repo="repos/${GITHUB_REPOSITORY}"

if ! api "${repo}/git/ref/tags/${TAG}" '"\(.object.type) \(.object.sha)"'; then
  [[ "$API_STATUS" != "HTTP 404" ]] || die "tag ${TAG} does not exist"
  die "could not read the ref of tag ${TAG} (${API_STATUS})"
fi
read -r type object <<<"$API_OUT"
[[ "$type" == "tag" ]] || die "tag ${TAG} is not an annotated tag"

api "${repo}/git/tags/${object}" '.object.sha' || die "could not read the tag object of ${TAG} (${API_STATUS})"
tagged="$API_OUT"
[[ "$tagged" == "$COMMIT" ]] \
  || die "tag ${TAG} is commit ${tagged}, not the commit ${COMMIT} this run was started for"

# The head is read by its full ref and compared by sha, so a tag named like the branch changes nothing.
api "${repo}/git/ref/heads/${BRANCH}" '.object.sha' || die "could not read the head of ${BRANCH} (${API_STATUS})"
head="$API_OUT"
api "${repo}/compare/${head}...${COMMIT}" '.status' \
  || die "could not compare commit ${COMMIT} with ${BRANCH} (${API_STATUS})"
case "$API_OUT" in
  identical | behind) ;;
  *) die "commit ${COMMIT} of tag ${TAG} is not on ${BRANCH}" ;;
esac

emit "$COMMIT" release
