"""In-memory GitHub REST fake for the release-flow tests (not a test module: discovery skips it).

It is a TRANSPORT, i.e. a callable `(method, path, body) -> (status, data)` with the same
shape as gh.urllib_transport, so Reader/Writer run unmodified against it. It records every
request, which is how the tests prove "zero writes" and "writes in this order".
"""

from __future__ import annotations

import base64
import json
import re
from urllib.parse import parse_qs, urlsplit

OWNER = "consumer-a-org"
SHA_A = "a" * 40
SHA_B = "b" * 40
SHA_C = "c" * 40
PUBLISHED_AT = "2026-12-01T00:00:00Z"   # published_at of a release this fake made public
STARTED_AT = "2026-12-01T00:00:05Z"     # created_at of a run this fake started
OK_SCRIPT = [("completed", "success")]


def job(name, conclusion="success", status="completed"):
    """One entry of a run's jobs list."""
    return {"name": name, "status": status, "conclusion": conclusion}


def live_jobs(commit):
    """The jobs of a green deploy run that proved `commit` is live."""
    return [job(f"image-check / image-commit {commit}"), job("deploy / deploy"),
            job(f"live / live-commit {commit}")]


def _rerunnable(status, conclusion):
    """GitHub re-runs failed jobs only of a run that is over and was not successful."""
    return status == "completed" and conclusion != "success"


class Repo:
    def __init__(self, name):
        self.name = name
        self.compare = {}        # sha -> "identical" | "behind" | "ahead" | "diverged"
        self.changelog = {}      # sha -> text
        self.releases = []       # dicts as GitHub returns them
        self.refs = {}           # tag -> {"type": "tag"|"commit", "sha": ...}
        self.tag_objects = {}    # tag object sha -> commit sha
        self.deploy_script = None  # list of (status, conclusion) consumed per poll; None = no run
        self.deploy_polls = 0
        self.published_tag = None
        self.can_push = True     # False = the token cannot see draft releases
        self.suite_runs = {}     # check_suite id -> [workflow runs with `path`]
        self.published_sha = None
        self.reruns = 0          # rerun-failed-jobs calls received (run_attempt = 1 + reruns)
        self.stale_after_rerun = 0   # polls that still show the old failed attempt after a rerun
        self.stale_polls = 0
        self.rerun_at_poll = None    # deploy_polls when the last rerun was asked
        self.extra_runs = []     # additional deploy runs returned by the runs listing
        self.ci_runs = {}        # (workflow file, head sha) -> [runs]
        self.parents = {}        # commit sha -> [parent shas]
        self.compare_files = {}  # (ancestor, sha) -> [changed file names]
        self.files = {}          # (repo path, ref) -> text, served by contents/<path>?ref=
        self.live_runs = None   # deploy-workflow runs for status=success queries (None = none)
        self.pulls = {}          # commit sha -> [PR dicts]   (root repo)
        self.closed_pulls = []   # PR dicts served by pulls?state=closed&base=<branch> (link-lag fallback)
        self.git_trees = {}     # commit sha -> git tree sha, served by git/commits/<sha>
        self.check_runs = {}     # head sha -> [check-run dicts]
        self.pr_objects = {}     # PR number -> PR dict (pulls/{n}; open ones also by head ref)
        self.issue_events = {}   # PR number -> [issue events] (issues/{n}/events)
        self.wf_runs = []        # workflow runs of the root repo (release.yml)
        self.after_patch = None  # callable(repo, release) to mutate state post-PATCH
        self.base_branch = "main"          # the branch compare/<base>...<sha> is answered for
        self.changelog_path = "CHANGELOG.md"
        self.run_name = "Deploy {tag}"     # the run-name the fake deploy run carries
        self._next_id = 100
        # -- dispatch mode: runs addressed by id (release mode uses deploy_script above) --
        self.default_branch = "main"
        self.default_head = SHA_C          # head_sha of a run started on the base branch
        self.workflow_states = {}          # workflow file -> state (unlisted: "active")
        self.runs = {}                     # run id -> run record, see add_run
        self.dispatch_script = OK_SCRIPT   # script of a run started by a dispatch
        self.dispatch_jobs = None          # its jobs (None: live_jobs(the commit input))
        self.dispatch_overrides = {}       # run fields to replace, e.g. {"event": "push"}
        self.dispatch_answer = None        # (status, data) instead of the 200; the run exists
        self._next_run_id = 1000

    def add_run(self, tag, commit, workflow="deploy.yml", script=None, jobs=None,
                created_at=STARTED_AT, **fields):
        """A run of `workflow` that GET actions/runs/{id}, its jobs and the workflow_dispatch
        run list serve -> its id. `script` is [(status, conclusion)], one entry consumed per
        read by id, the last one repeating. `fields` replace run fields (event, head_branch,
        head_sha, display_title)."""
        self._next_run_id += 1
        rid = self._next_run_id
        data = {"id": rid, "head_branch": self.base_branch, "head_sha": self.default_head,
                "event": "workflow_dispatch",
                "display_title": self.run_name.replace("{tag}", tag),
                "created_at": created_at, "path": f".github/workflows/{workflow}",
                "html_url": f"https://github.com/{OWNER}/{self.name}/actions/runs/{rid}"}
        data.update(fields)
        self.runs[rid] = {"data": data, "script": list(script or OK_SCRIPT), "polls": 0,
                          "attempt": 1, "stale": 0, "rerun_at": None,
                          "jobs": live_jobs(commit) if jobs is None else list(jobs)}
        return rid

    def run_state(self, rid, consume=False):
        """The run as the API shows it now. `consume` advances its script (a read by id)."""
        rec = self.runs[rid]
        i = min(rec["polls"], len(rec["script"]) - 1)
        status, conclusion = rec["script"][i]
        attempt = rec["attempt"]
        if consume:
            if rec["stale"] > 0:  # GitHub still showing the previous attempt
                rec["stale"] -= 1
                status, conclusion, attempt = "completed", "failure", attempt - 1
            else:
                rec["polls"] += 1
        return {**rec["data"], "status": status, "conclusion": conclusion,
                "run_attempt": attempt}

    def add_tag_run(self, tag, sha, workflow="deploy.yml", event="push", n=1):
        """A run of `workflow` on the tag ref, as the list with head_sha=`sha` returns it."""
        run = {"id": n, "head_branch": tag, "head_sha": sha, "event": event,
               "status": "completed", "conclusion": "success", "created_at": PUBLISHED_AT,
               "display_title": self.run_name.replace("{tag}", tag),
               "html_url": f"https://github.com/{OWNER}/{self.name}/actions/runs/{n}"}
        self.ci_runs.setdefault((workflow, sha), []).append(run)
        return run

    def add_release(self, tag, draft=False):
        self._next_id += 1
        rel = {"id": self._next_id, "tag_name": tag, "draft": draft, "name": tag}
        self.releases.append(rel)
        if not draft:  # a published release has its tag; a draft's tag is added via add_tag
            rel["published_at"] = PUBLISHED_AT
            self.refs.setdefault(tag, {"type": "commit", "sha": "e" * 40})
        return rel

    def good_commit(self, sha, version):
        self.compare[sha] = "behind"
        self.changelog[sha] = f"# Changelog\n\n## {version} — 2026-10-09\n\n- thing\n"

    def add_tag(self, tag, sha):
        """An ANNOTATED tag (ref -> tag object -> commit `sha`), as the owner pushes it."""
        obj = f"{len(self.tag_objects) + 1:040x}"
        self.tag_objects[obj] = sha
        self.refs[tag] = {"type": "tag", "sha": obj}

    def stage_draft(self, tag, sha):
        """The annotated tag + the draft Release drafts.py leaves."""
        self.add_tag(tag, sha)
        return self.add_release(tag, draft=True)


class FakeGitHub:
    def __init__(self, page_size=100):
        self.repos = {}
        self.requests = []
        self.page_size = page_size
        self.fail = []  # (method, regex, status): next matching request returns status
        self.failures = []  # filled by fail_next
        self.lost = []      # filled by lose_answer

    def repo(self, name):
        return self.repos.setdefault(name, Repo(name))

    def writes(self):
        return [r for r in self.requests if r[0] != "GET"]

    def fail_next(self, method, rx, status, times=1, skip=0):
        """The next `times` requests of a route (method + regex searched in the path, query
        included) return `status` and have no effect; status 0 raises a network error. The
        first `skip` matching requests are served normally."""
        self.failures.append({"method": method, "rx": rx, "status": status,
                              "times": times, "skip": skip})

    def lose_answer(self, method, rx, times=1, status=0):
        """The next `times` matching requests TAKE EFFECT, then raise a network error
        (status 0) or return `status`: a write whose answer is lost."""
        self.lost.extend([(method, rx, status)] * times)

    def _injected(self, method, path):
        for f in self.failures:
            if f["times"] and f["method"] == method and re.search(f["rx"], path):
                if f["skip"]:
                    f["skip"] -= 1
                    continue
                f["times"] -= 1
                return f["status"]
        return None

    @staticmethod
    def _network_error(method, path):
        import gh
        raise gh.GitHubError(f"{method} {path}: network error: timed out")

    def __call__(self, method, path, body=None):
        self.requests.append((method, path, body))
        for i, (m, rx, status) in enumerate(self.fail):
            if m == method and re.search(rx, path):
                del self.fail[i]
                if status == 0:  # a transport failure: the request left, no response came back
                    self._network_error(method, path)
                return status, {"message": "injected"}
        status = self._injected(method, path)
        if status is not None:
            if status == 0:
                self._network_error(method, path)
            return status, {"message": "injected"}
        u = urlsplit(path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        mt = re.match(rf"^repos/{OWNER}/([^/]+)(?:/(.*))?$", u.path)
        if not mt or mt.group(1) not in self.repos:
            return 404, {"message": "Not Found"}
        answer = self._route(self.repos[mt.group(1)], method, mt.group(2) or "", q, body)
        for i, (m, rx, status) in enumerate(self.lost):
            if m == method and re.search(rx, path):
                del self.lost[i]
                if status == 0:
                    self._network_error(method, path)
                return status, {"message": "injected"}
        return answer

    def _run_list(self, repo, wf, q):
        """Runs of `wf` made by add_run or a dispatch, newest first, filtered by event, branch
        and created (`>=X`, `>X` or `X..Y`), in pages. Reading it advances no script."""
        runs = [repo.run_state(i) for i in sorted(repo.runs, reverse=True)
                if repo.runs[i]["data"]["path"] == f".github/workflows/{wf}"]
        for key, field in (("event", "event"), ("branch", "head_branch")):
            if key in q:
                runs = [r for r in runs if r[field] == q[key]]
        c = q.get("created")
        if c:
            if c.startswith(">="):
                runs = [r for r in runs if r["created_at"] >= c[2:]]
            elif c.startswith(">"):
                runs = [r for r in runs if r["created_at"] > c[1:]]
            elif ".." in c:
                lo, hi = c.split("..", 1)
                runs = [r for r in runs if lo <= r["created_at"] <= hi]
            else:  # an unknown filter must not silently match everything
                raise AssertionError(f"fake: unsupported created filter {c!r}")
        size = min(int(q.get("per_page", 30)), self.page_size)
        page = int(q.get("page", 1))
        return {"total_count": len(runs), "workflow_runs": runs[(page - 1) * size: page * size]}

    def _route(self, repo, method, rest, q, body):
        nf = (404, {"message": "Not Found"})
        if method == "GET":
            if rest == "":
                return 200, {"name": repo.name, "permissions": {"push": repo.can_push},
                             "default_branch": repo.default_branch}
            if rest == "git/matching-refs/tags/v":
                # Like real GitHub: matching-refs is NOT paginated -- every page returns every
                # matching ref (measured 2026-10-09: core pages 1, 2, 50 each returned 152).
                return 200, [{"ref": f"refs/tags/{t}", "object": dict(o)}
                             for t, o in repo.refs.items()]
            if rest == "releases":
                size = min(int(q.get("per_page", 30)), self.page_size)
                page = int(q.get("page", 1))
                return 200, [dict(r) for r in repo.releases[(page - 1) * size: page * size]]
            m = re.match(r"^releases/(\d+)$", rest)
            if m:
                for r in repo.releases:
                    if r["id"] == int(m.group(1)):
                        return 200, dict(r)   # a copy: a later PATCH must not change it
                return nf
            # base=main head=sha: "behind" = sha is an ancestor of main (GitHub's semantics)
            m = re.match(rf"^compare/{re.escape(repo.base_branch)}\.\.\.([0-9a-f]+)$", rest)
            if m:
                st = repo.compare.get(m.group(1))
                return (200, {"status": st}) if st else nf
            m = re.match(r"^git/ref/tags/(.+)$", rest)
            if m:
                ref = repo.refs.get(m.group(1))
                if not ref:
                    return nf
                return 200, {"ref": f"refs/tags/{m.group(1)}", "object": dict(ref)}
            m = re.match(r"^git/tags/([0-9a-f]+)$", rest)
            if m:
                c = repo.tag_objects.get(m.group(1))
                if not c:
                    return nf
                return 200, {"sha": m.group(1), "object": {"type": "commit", "sha": c}}
            if rest == f"contents/{repo.changelog_path}":
                text = repo.changelog.get(q.get("ref"))
                if text is None:
                    return nf
                # GitHub wraps base64 at 60 columns; encodebytes does the same
                return 200, {"content": base64.encodebytes(text.encode()).decode(),
                             "encoding": "base64"}
            m = re.match(r"^contents/(.+)$", rest)
            if m and (m.group(1), q.get("ref")) in repo.files:
                text = repo.files[(m.group(1), q.get("ref"))]
                return 200, {"content": base64.encodebytes(text.encode()).decode(),
                             "encoding": "base64"}
            if m:  # a directory: the files served under it at this ref
                prefix = m.group(1).rstrip("/") + "/"
                entries = {}
                for p, ref in repo.files:
                    if ref == q.get("ref") and p.startswith(prefix):
                        name, slash, _ = p[len(prefix):].partition("/")
                        entries[name] = {"name": name, "path": prefix + name,
                                         "type": "dir" if slash else "file"}
                if entries:
                    return 200, [entries[n] for n in sorted(entries)]
            m = re.match(r"^actions/runs/(\d+)$", rest)
            if m and int(m.group(1)) in repo.runs:
                return 200, repo.run_state(int(m.group(1)), consume=True)
            m = re.match(r"^actions/runs/(\d+)/jobs$", rest)
            if m and int(m.group(1)) in repo.runs:
                size = min(int(q.get("per_page", 30)), self.page_size)
                page = int(q.get("page", 1))
                jobs = repo.runs[int(m.group(1))]["jobs"]
                return 200, {"total_count": len(jobs),
                             "jobs": jobs[(page - 1) * size: page * size]}
            m = re.match(r"^actions/workflows/([^/]+)$", rest)
            if m:
                wf = m.group(1)
                path = f".github/workflows/{wf}"
                if wf not in repo.workflow_states and path not in {p for p, _ in repo.files}:
                    return nf
                return 200, {"name": wf, "path": f".github/workflows/{wf}",
                             "state": repo.workflow_states.get(wf, "active")}
            m = re.match(r"^actions/workflows/([^/]+)/runs$", rest)
            if m and not q.get("head_sha") and not q.get("status") \
                    and (q.get("event") == "workflow_dispatch" or "created" in q):
                return 200, self._run_list(repo, m.group(1), q)
            if q.get("head_sha") and re.match(r"^actions/workflows/([^/]+)/runs$", rest):
                wf = rest.split("/")[2]
                return 200, {"workflow_runs": repo.ci_runs.get((wf, q["head_sha"]), [])}
            m = re.match(r"^commits/([0-9a-f]+)$", rest)
            if m:
                par = repo.parents.get(m.group(1))
                if par is None:
                    return nf
                return 200, {"sha": m.group(1), "parents": [{"sha": p} for p in par]}
            m = re.match(r"^compare/([0-9a-f]+)\.\.\.([0-9a-f]+)$", rest)
            if m and (m.group(1), m.group(2)) in repo.compare_files:
                files = repo.compare_files[(m.group(1), m.group(2))]
                return 200, {"status": "ahead", "files": [{"filename": x} for x in files]}
            if q.get("status") == "success" and re.match(r"^actions/workflows/[^/]+/runs$", rest):
                size = min(int(q.get("per_page", 30)), self.page_size)
                page = int(q.get("page", 1))
                runs = repo.live_runs or []
                return 200, {"workflow_runs": runs[(page - 1) * size: page * size]}
            if rest == "actions/runs" and q.get("check_suite_id"):
                return 200, {"workflow_runs": repo.suite_runs.get(int(q["check_suite_id"]), [])}
            m = re.match(r"^git/commits/([0-9a-f]+)$", rest)
            if m:
                tree = repo.git_trees.get(m.group(1))
                return (200, {"sha": m.group(1), "tree": {"sha": tree}}) if tree else nf
            m = re.match(r"^commits/([0-9a-f]+)/pulls$", rest)
            if m:
                return 200, repo.pulls.get(m.group(1), [])
            m = re.match(r"^pulls/(\d+)$", rest)
            if m:
                pr = repo.pr_objects.get(int(m.group(1)))
                return (200, pr) if pr else nf
            if rest == "pulls" and q.get("state") == "closed" and not q.get("head"):
                return 200, [pr for pr in repo.closed_pulls
                             if (pr.get("base") or {}).get("ref") == q.get("base")]
            if rest == "pulls" and q.get("head"):
                return 200, [pr for pr in repo.pr_objects.values()
                             if pr.get("state") == q.get("state", "open")
                             and f"{OWNER}:{(pr.get('head') or {}).get('ref')}" == q["head"]]
            m = re.match(r"^issues/(\d+)/events$", rest)
            if m:
                size = min(int(q.get("per_page", 30)), self.page_size)
                page = int(q.get("page", 1))
                evs = repo.issue_events.get(int(m.group(1)), [])
                return 200, evs[(page - 1) * size: page * size]
            m = re.match(r"^commits/([0-9a-f]+)/check-runs$", rest)
            if m:
                return 200, {"check_runs": repo.check_runs.get(m.group(1), [])}
            if repo.wf_runs and re.match(r"^actions/workflows/[^/]+/runs$", rest):
                runs = [r for r in repo.wf_runs if r["status"] == q.get("status", r["status"])]
                return 200, {"workflow_runs": runs}
            if re.match(r"^actions/workflows/[^/]+/runs$", rest):
                if repo.deploy_script is None or repo.published_tag is None:
                    return 200, {"workflow_runs": list(repo.extra_runs)}
                i = min(repo.deploy_polls, len(repo.deploy_script) - 1)
                repo.deploy_polls += 1
                st, concl = repo.deploy_script[i]
                attempt = 1 + repo.reruns
                if repo.stale_polls > 0:  # GitHub still showing the previous attempt
                    repo.stale_polls -= 1
                    st, concl, attempt = "completed", "failure", repo.reruns
                tag = repo.published_tag
                mine = {"id": 2, "head_branch": tag, "head_sha": repo.published_sha,
                        "event": "release", "display_title": repo.run_name.replace("{tag}", tag),
                        "run_attempt": attempt, "status": st, "conclusion": concl}
                decoy = {"id": 1, "head_branch": "main", "head_sha": SHA_C, "event": "release",
                         "display_title": "Deploy main", "run_attempt": 1,
                         "status": "completed", "conclusion": "failure"}
                return 200, {"workflow_runs": [decoy, mine, *repo.extra_runs]}
        m = re.match(r"^actions/workflows/([^/]+)/dispatches$", rest)
        if method == "POST" and m:
            inputs = body["inputs"]
            rid = repo.add_run(inputs.get("tag", ""), inputs.get("commit", ""), m.group(1),
                               repo.dispatch_script, repo.dispatch_jobs,
                               **{"head_branch": body["ref"], **repo.dispatch_overrides})
            if repo.dispatch_answer is not None:
                return repo.dispatch_answer
            return 200, {"workflow_run_id": rid,
                         "run_url": f"https://api.github.com/repos/{OWNER}/{repo.name}"
                                    f"/actions/runs/{rid}",
                         "html_url": repo.runs[rid]["data"]["html_url"]}
        if method == "POST" and rest == "releases":
            return 201, repo.add_release(body["tag_name"], draft=body["draft"])
        m = re.match(r"^actions/runs/(\d+)/rerun-failed-jobs$", rest)
        if method == "POST" and m and int(m.group(1)) in repo.runs:
            rec = repo.runs[int(m.group(1))]
            # the state the last read by id showed; nothing read since a rerun = still going
            state = rec["script"][min(max(rec["polls"] - 1, 0), len(rec["script"]) - 1)]
            if rec["polls"] == rec["rerun_at"] or not _rerunnable(*state):
                return 403, {"message": "This workflow run cannot be re-run"}
            rec["rerun_at"] = rec["polls"]
            rec["attempt"] += 1
            rec["stale"] = repo.stale_after_rerun
            return 201, None
        if method == "POST" and m:
            if int(m.group(1)) != 2 or repo.published_tag is None:
                return nf
            if repo.deploy_script and repo.deploy_polls:
                state = repo.deploy_script[min(repo.deploy_polls, len(repo.deploy_script)) - 1]
                if repo.deploy_polls == repo.rerun_at_poll or not _rerunnable(*state):
                    return 403, {"message": "This workflow run cannot be re-run"}
            repo.rerun_at_poll = repo.deploy_polls
            repo.reruns += 1
            repo.stale_polls = repo.stale_after_rerun
            return 201, None
        m = re.match(r"^releases/(\d+)$", rest)
        if method == "PATCH" and m:
            for r in repo.releases:
                if r["id"] == int(m.group(1)):
                    r["draft"] = body["draft"]
                    if body["draft"] is False:
                        r.setdefault("published_at", PUBLISHED_AT)
                    repo.published_tag = r["tag_name"]
                    obj = repo.refs.get(r["tag_name"], {}).get("sha")
                    repo.published_sha = repo.tag_objects.get(obj)
                    if repo.after_patch:
                        repo.after_patch(repo, r)
                    return 200, dict(r)
        return nf


CFG_DICT = {
    "owner": OWNER,
    "gar_registry": "asia-southeast1-docker.pkg.dev/consumer-a-project",
    "services": [
        {"repo": "core", "kind": "image", "order": 1, "deploy_workflow": "deploy.yml",
         "health_url": "https://auth.example/health", "image": "backend/core",
         "ci": [{"workflow": "tests.yml"},
                {"workflow": "changelog-hygiene.yml"}]},
        {"repo": "gateway", "kind": "image", "order": 2, "deploy_workflow": "deploy.yml",
         "health_url": "https://gateway.example/health", "image": "backend/gateway",
         "ci": [{"workflow": "ci.yml"}]},
        {"repo": "web", "kind": "pages", "order": 3, "deploy_workflow": "deploy.yml",
         "ci": [{"workflow": "test.yml"}]},
        {"repo": "site", "kind": "pages", "order": 4, "deploy_workflow": "deploy.yml",
         "ci": [{"workflow": "workflow-hygiene.yml"}]},
    ],
    "consumers_only": ["tool"],
    "contracts": [{"consumer": "gateway", "provider": "core"},
                  {"consumer": "tool", "provider": "core"},
                  {"consumer": "web", "provider": "gateway"},
                  {"consumer": "web", "provider": "core"}],
}
ALLOWED = ["core", "gateway", "web", "site"]


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s


LIVE = {"core": "v0.131.0", "gateway": "v0.37.0", "web": "v0.54.0", "site": "v0.3.8"}


def run(branch, created, event="release", conclusion="success", title=None):
    """title = the run-name (API field display_title); None models a legacy run (no run-name),
    whose display_title GitHub fills with the commit message / workflow name."""
    n = abs(hash((branch, created, event))) % 10**9
    return {"id": n, "head_branch": branch, "event": event, "conclusion": conclusion,
            "status": "completed", "created_at": created,
            "display_title": title if title is not None else "Some commit message",
            "html_url": f"https://github.com/consumer-a-org/x/actions/runs/{n}"}


def make_live(fake, **override):
    """Give every deployable repo a successful release-event deploy of its LIVE version."""
    for name, tag in {**LIVE, **override}.items():
        fake.repo(name).live_runs = [run(tag, "2026-09-01T00:00:00Z")]


def ci_run(created="2026-10-08T00:00:00Z", status="completed", conclusion="success", n=1):
    return {"id": n, "status": status, "conclusion": conclusion, "created_at": created,
            "html_url": f"https://github.com/consumer-a-org/x/actions/runs/{n}"}


# The `on.push` filter each fake workflow file carries (the file is the only source of it;
# services.json cannot declare one since v7.0.0). Unlisted workflows have no path filter.
FILE_PUSH = {("core", "tests.yml"): {"paths-ignore": ["**.md", "docs/**"]}}


def green_ci(fake, repo, sha, cfg_dict=None):
    """A successful push run of every CI workflow cfg lists for `repo`, at `sha`, and a
    workflow file at `sha` whose push trigger is FILE_PUSH's (no filter when unlisted)."""
    for s in (cfg_dict or CFG_DICT)["services"]:
        if s["repo"] == repo:
            for w in s.get("ci", []):
                fake.repo(repo).ci_runs[(w["workflow"], sha)] = [ci_run()]
                workflow_file(fake, repo, w["workflow"], sha,
                              FILE_PUSH.get((repo, w["workflow"])))


def plan_ci_filters(fake):
    """What plan's ci-green would hand drafts (`ci-filters`) for every workflow file the fake
    serves via workflow_file(push=...): {repo/workflow@sha: {kind, globs}}."""
    out = {}
    for name, repo in fake.repos.items():
        for (path, sha), text in repo.files.items():
            if path.startswith(".github/workflows/"):
                push = json.loads(text)["on"]["push"] or {}
                kind = next((k for k in ("paths", "paths-ignore") if k in push), None)
                out[f"{name}/{path.rsplit('/', 1)[1]}@{sha}"] = {
                    "kind": kind, "globs": list(push.get(kind, [])) if kind else []}
    return out


def workflow_file(fake, repo, wf, sha, push=None, text=None):
    """Serve .github/workflows/<wf> at `sha`: `on: {push: <push>}`, or the raw `text`."""
    if text is None:
        text = json.dumps({"name": wf, "on": {"push": push}, "jobs": {}})  # JSON is YAML
    fake.repo(repo).files[(f".github/workflows/{wf}", sha)] = text
