"""Tests for gh.py: the Writer allowlist is the safety property of the whole flow."""

import http.client
import io
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402
from fake_github import FakeGitHub, OWNER, SHA_A  # noqa: E402

P = f"repos/{OWNER}/core"
DISPATCH = f"{P}/actions/workflows/deploy.yml/dispatches"
DISPATCH_CALL = ('POST repos/{o}/{r}/actions/workflows/{file}/dispatches  body == {"ref": <branch>, '
                 '"inputs": {"tag": <vX.Y.Z>, "commit": <40 hex>}, "return_run_details": true}  '
                 "for the slot's own repo, file and branch only")


def writer():
    fake = FakeGitHub()
    fake.repo("core")
    return fake, gh.Writer(fake)


def dispatcher():
    """A Writer built with its one dispatch target: (owner, repo, workflow file, branch)."""
    fake = FakeGitHub()
    fake.repo("core")
    return fake, gh.Writer(fake, target=(OWNER, "core", "deploy.yml", "main"))


def dispatch_body(**changes):
    body = {"ref": "main", "inputs": {"tag": "v1.4.0", "commit": SHA_A},
            "return_run_details": True}
    body.update(changes)
    return body


class DispatchTests(unittest.TestCase):
    def nothing_sent(self, fake, call, *args):
        with self.assertRaises(gh.Refused) as cm:
            call(*args)
        self.assertEqual(fake.requests, [], "a refused call must never reach the transport")
        return str(cm.exception)

    def test_dispatch_allowed_only_exactly(self):  # T2
        fake, w = dispatcher()
        rid = w.dispatch(OWNER, "core", "deploy.yml", "main", "v1.4.0", SHA_A)
        self.assertEqual(fake.requests, [("POST", DISPATCH, dispatch_body())])
        self.assertIs(fake.requests[0][2]["return_run_details"], True)
        self.assertEqual(list(fake.repo("core").runs), [rid])

    def test_dispatch_body_variants_are_refused(self):  # T3
        fake, w = dispatcher()
        want = (f"POST {DISPATCH}: dispatch body must be exactly {{ref: main, inputs: "
                "{tag: vX.Y.Z, commit: <40 hex>}, return_run_details: true}")
        ok = {"tag": "v1.4.0", "commit": SHA_A}
        no_details = dispatch_body()
        del no_details["return_run_details"]
        variants = {
            "ref is a tag": dispatch_body(ref="v1.0.0"),
            "ref is under refs/": dispatch_body(ref="refs/heads/main"),
            "empty ref": dispatch_body(ref=""),
            "no inputs": dispatch_body(inputs={}),
            "only tag": dispatch_body(inputs={"tag": "v1.4.0"}),
            "third input": dispatch_body(inputs={**ok, "dry_run": "true"}),
            "tag main": dispatch_body(inputs={**ok, "tag": "main"}),
            "short commit": dispatch_body(inputs={**ok, "commit": SHA_A[:39]}),
            "no return_run_details": no_details,
            "return_run_details false": dispatch_body(return_run_details=False),
            "return_run_details 1": dispatch_body(return_run_details=1),   # 1 == True
            "upper-case commit": dispatch_body(inputs={**ok, "commit": "A" * 40}),
            "tag with a newline": dispatch_body(inputs={**ok, "tag": "v1.4.0\n"}),
            "commit with a newline": dispatch_body(inputs={**ok, "commit": SHA_A + "\n"}),
            "extra key": dispatch_body(extra=1),
        }
        for name, body in variants.items():
            with self.subTest(name):
                fake.requests.clear()   # one variant that gets through must not fail the next
                self.assertEqual(self.nothing_sent(fake, w.request, "POST", DISPATCH, body), want)

    def test_dispatch_path_and_method_variants_are_not_in_the_allowlist(self):  # T4
        fake, w = dispatcher()
        status, _ = w.request("POST", DISPATCH, dispatch_body())  # positive control
        self.assertEqual(status, 200)
        fake.requests.clear()
        for method, path in (
                ("POST", f"{P}/actions/workflows/123/dispatches"),
                ("POST", f"{DISPATCH}?x=1"),
                ("POST", f"{P}/actions/workflows/sub/deploy.yml/dispatches"),
                ("PUT", DISPATCH)):
            with self.subTest(f"{method} {path}"):
                why = self.nothing_sent(fake, w.request, method, path, dispatch_body())
                self.assertIn("not in the allowlist", why)

    def test_dispatch_is_bound_to_the_clients_target(self):  # T5
        fake, w = dispatcher()
        only = f"this client may dispatch only deploy.yml on main in {OWNER}/core"
        for name, repo, file, branch in (
                ("another repo", "gateway", "deploy.yml", "main"),
                ("another file", "core", "release.yml", "main"),
                ("another branch", "core", "deploy.yml", "develop")):
            path = f"repos/{OWNER}/{repo}/actions/workflows/{file}/dispatches"
            with self.subTest(name):
                why = self.nothing_sent(fake, w.request, "POST", path, dispatch_body(ref=branch))
                self.assertEqual(why, f"POST {path}: {only}")
                self.nothing_sent(fake, w.dispatch, OWNER, repo, file, branch, "v1.4.0", SHA_A)
        with self.subTest("built without a target"):
            fake, w = writer()
            self.nothing_sent(fake, w.request, "POST", DISPATCH, dispatch_body())
            self.nothing_sent(fake, w.dispatch, OWNER, "core", "deploy.yml", "main", "v1.4.0",
                              SHA_A)

    def test_dispatch_without_run_id_raises(self):  # T6
        for code, data in ((204, None), (200, {}), (200, {"workflow_run_id": "123"}),
                           (200, {"workflow_run_id": None})):
            with self.subTest(f"{code} {data}"):
                fake, w = dispatcher()
                fake.repo("core").dispatch_answer = (code, data)
                with self.assertRaises(gh.GitHubError) as cm:
                    w.dispatch(OWNER, "core", "deploy.yml", "main", "v1.4.0", SHA_A)
                self.assertEqual(str(cm.exception),
                                 f"POST {DISPATCH}: HTTP {code} without a workflow_run_id")
                self.assertEqual(len(fake.writes()), 1, "never sent again")


class AllowlistTests(unittest.TestCase):
    def test_allowlist_is_exactly_these_four(self):  # T1
        # Adding a fifth write is a deliberate edit to this test. The flow creates NO tags
        # and NO refs: the owner pushes the annotated tag (J1).
        self.assertEqual(gh.ALLOWED_CALLS, (
            "POST repos/{o}/{r}/releases  body.draft is true",
            "PATCH repos/{o}/{r}/releases/{id}  body == {\"draft\": false}",
            "POST repos/{o}/{r}/actions/runs/{id}/rerun-failed-jobs  no body",
            DISPATCH_CALL,
        ))

    def test_rerun_failed_jobs_allowed_only_exactly(self):
        fake, w = writer()
        fake.repo("core").stage_draft("v1.0.0", SHA_A)
        fake.repo("core").published_tag = "v1.0.0"
        w.rerun_failed(OWNER, "core", 2)
        self.assertEqual(fake.writes(), [("POST", f"{P}/actions/runs/2/rerun-failed-jobs", None)])

    def test_every_other_actions_endpoint_is_refused(self):
        forbidden = [
            ("POST", "actions/runs/2/rerun", None),
            ("POST", "actions/runs/2/cancel", None),
            ("POST", "actions/runs/2/force-cancel", None),
            ("POST", "actions/runs/2/approve", None),
            ("POST", "actions/jobs/2/rerun", None),
            ("POST", "actions/workflows/deploy.yml/dispatches", {"ref": "main"}),
            ("PUT", "actions/workflows/deploy.yml/enable", None),
            ("PUT", "actions/workflows/deploy.yml/disable", None),
            ("POST", "actions/workflows/deploy.yml/enable", None),
            ("DELETE", "actions/runs/2", None),
            ("DELETE", "actions/runs/2/logs", None),
            ("DELETE", "actions/caches/1", None),
            ("DELETE", "actions/secrets/X", None),
            ("PUT", "actions/secrets/X", {"encrypted_value": "x"}),
            ("GET", "actions/runs/2", None),
            ("POST", "actions/runs/abc/rerun-failed-jobs", None),
            ("POST", "actions/runs/2/rerun-failed-jobs?x=1", None),
            ("POST", "actions/runs/2/rerun-failed-jobs", {"enable_debug_logging": True}),
            ("POST", "actions/runs/2/rerun-failed-jobs/", None),
            ("PATCH", "actions/runs/2/rerun-failed-jobs", None),
            ("PUT", "actions/runs/2/rerun-failed-jobs", None),
        ]
        for method, rest, body in forbidden:
            self.refused(method, f"{P}/{rest}", body)

    def test_allowed_calls_pass_and_hit_transport(self):
        fake, w = writer()
        s, rel = w.request("POST", f"{P}/releases", {"tag_name": "v1.0.0", "name": "v1.0.0",
                                                      "draft": True,
                                                      "generate_release_notes": True})
        s, _ = w.request("PATCH", f"{P}/releases/{rel['id']}", {"draft": False})
        self.assertEqual(s, 200)
        self.assertEqual([r[0] for r in fake.writes()], ["POST", "PATCH"])

    def test_tag_and_ref_creation_are_refused(self):
        tag = {"tag": "v1.0.0", "message": "v1.0.0", "object": SHA_A, "type": "commit"}
        self.refused("POST", f"{P}/git/tags", tag)
        self.refused("POST", f"{P}/git/refs", {"ref": "refs/tags/v1.0.0", "sha": SHA_A})
        self.assertFalse(hasattr(gh.Writer, "create_tag"))
        self.assertFalse(hasattr(gh.Writer, "create_ref"))

    def refused(self, method, path, body=None):
        fake, w = writer()
        with self.assertRaises(gh.Refused, msg=f"{method} {path} {body}"):
            w.request(method, path, body)
        self.assertEqual(fake.requests, [], "a refused call must never reach the transport")

    def test_refusals(self):
        self.refused("DELETE", f"{P}/git/refs/tags/v1.0.0")
        self.refused("DELETE", f"{P}/releases/1")
        self.refused("GET", f"{P}/releases")  # Writer is not a reader
        self.refused("POST", f"{P}/git/refs", {"ref": "refs/heads/main", "sha": SHA_A})
        self.refused("POST", f"{P}/git/refs", {"ref": "refs/tags/v1.0", "sha": SHA_A})
        self.refused("POST", f"{P}/git/refs", {"ref": "refs/tags/v1.0.0x", "sha": SHA_A})
        self.refused("POST", f"{P}/git/refs", {"ref": "refs/tags/v1.0.0\nx", "sha": SHA_A})
        self.refused("POST", f"{P}/releases", {"tag_name": "v1.0.0", "draft": False})
        self.refused("POST", f"{P}/releases", {"tag_name": "v1.0.0"})
        self.refused("POST", f"{P}/releases", {"tag_name": "v1.0.0", "draft": "true"})
        self.refused("PATCH", f"{P}/releases/5", {"draft": False, "name": "x"})
        self.refused("PATCH", f"{P}/releases/5", {"draft": True})
        self.refused("PATCH", f"{P}/releases/5", {"draft": 0})
        self.refused("PATCH", f"{P}/releases/5", {})
        self.refused("PATCH", f"{P}/releases/5", None)
        self.refused("PATCH", f"{P}/releases/abc", {"draft": False})
        self.refused("PATCH", f"{P}/git/refs/tags/v1.0.0", {"sha": SHA_A, "force": True})
        self.refused("PUT", f"{P}/releases/5", {"draft": False})
        self.refused("POST", f"{P}/git/tags?x=1", {"tag": "v1.0.0"})
        self.refused("POST", f"{P}/issues", {"title": "x"})
        self.refused("POST", f"{P}/releases/5/assets", {})

    def test_helpers_raise_on_http_error(self):
        fake, w = writer()
        fake.fail.append(("POST", "/releases", 422))
        with self.assertRaises(gh.GitHubError):
            w.create_draft(OWNER, "core", "v1.0.0")

    def test_reader_has_no_write_surface(self):
        r = gh.Reader(FakeGitHub())
        self.assertFalse(hasattr(r, "request"))
        self.assertFalse(any(hasattr(r, n) for n in ("post", "patch", "delete", "put")))

    def test_reader_paginates_until_empty(self):
        fake = FakeGitHub(page_size=2)
        repo = fake.repo("core")
        for i in range(5):
            repo.add_release(f"v0.0.{i}")
        got = gh.Reader(fake).paginate(f"{P}/releases")
        self.assertEqual(len(got), 5)

    def test_paginate_refuses_an_endpoint_that_ignores_page(self):
        # git/matching-refs returns every ref on every page (real GitHub, 2026-10-09); a
        # paginate() over it must fail fast and say why, not loop to the 200-page cap.
        fake = FakeGitHub()
        fake.repo("core").add_tag("v0.1.0", "a" * 40)
        with self.assertRaisesRegex(gh.GitHubError, "not paginated"):
            gh.Reader(fake).paginate(f"{P}/git/matching-refs/tags/v")

    def test_semver_tags_reads_unpaginated_matching_refs_once(self):
        import validate
        fake = FakeGitHub(page_size=2)
        repo = fake.repo("core")
        for i in range(5):
            repo.add_tag(f"v0.{i}.0", f"{i}" * 40)
        tags = validate.semver_tags(gh.Reader(fake), P)
        self.assertEqual([t for _, t in tags], [f"v0.{i}.0" for i in range(5)])


class _CutShort:
    """An answer whose connection is cut in the middle of the body."""
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        raise http.client.IncompleteRead(b"{")


def _cut_error(req, timeout):
    """The same cut in the body of an error answer."""
    raise urllib.error.HTTPError(req.full_url, 502, "Bad Gateway", {}, _CutBody())


class _CutBody(io.BytesIO):
    def read(self, *args):
        raise http.client.IncompleteRead(b"")


class CutConnectionTests(unittest.TestCase):
    CUTS = (("answer", lambda req, timeout: _CutShort()), ("error answer", _cut_error))

    def test_api_call_reports_a_network_error(self):
        for name, urlopen in self.CUTS:
            with self.subTest(name), mock.patch("urllib.request.urlopen", urlopen):
                with self.assertRaises(gh.GitHubError) as cm:
                    gh.urllib_transport("t")("GET", "repos/o/r")
                self.assertEqual(cm.exception.status, 0)
                self.assertIn("GET repos/o/r: network error: IncompleteRead", str(cm.exception))

    def test_health_read_reports_a_network_error(self):
        for name, urlopen in self.CUTS:
            with self.subTest(name), mock.patch("urllib.request.urlopen", urlopen):
                status, body = gh.http_get_json("https://health.example/")
                self.assertEqual(status, 0)
                self.assertIn("network error: IncompleteRead", body)


if __name__ == "__main__":
    unittest.main()
