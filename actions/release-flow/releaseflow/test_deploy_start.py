"""`release-flow deploy-start`: the plan stage's static checks for a service whose deploy
release-publish starts itself (P1 to P9), driven through the command line. The workflow files are
JSON, which is YAML, except the few written as real YAML with a bare `on:`. The fixtures here are also used by test_flow_commands.py."""

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release_flow  # noqa: E402
from fake_github import ALLOWED, CFG_DICT, OWNER, FakeGitHub, SHA_A, SHA_B, SHA_C  # noqa: E402

TMP_ROOT = HERE.parents[2] / ".scratch" / "test-tmp"
AL = ",".join(ALLOWED)
VERSIONS = {"core": ("v0.132.0", SHA_A), "gateway": ("v0.38.0", SHA_B),
            "web": ("v0.55.0", SHA_C)}
WF_DIR = ".github/workflows"
DEPLOY = f"{WF_DIR}/deploy.yml"
SHARED = "Just-Git-Dev/reusable-workflows"
RELEASE_IF = "needs.source.outputs.mode == 'release'"
P7_END = "publishing would start a second deploy"
P7_CALL = {"call": {"uses": "./.github/workflows/deploy.yml"}}
# joined here: the stamp test's checkout guard reads this name in quotes as a read of the file
LIVE_CHECK = "release-live-check" + ".yml"

# Real files have a bare `on:`, which a YAML 1.1 loader reads as the key True. This is the example
# file of plan section 4.1, shortened; @...@ marks are filled in by real_yaml().
DEPLOY_YAML = """\
name: Deploy
run-name: ${{ inputs.tag && format('Deploy {0}', inputs.tag) || 'Build main' }}
on:
  push:                         # also builds each commit of main
    branches: [main]
  workflow_dispatch:
    inputs:
      tag:
        required: true
        type: string
      commit:
        required: true
        type: string
permissions:
  contents: read
jobs:
  source:
    runs-on: ubuntu-latest
    outputs:
      commit: ${{ steps.s.outputs.commit }}
      mode: ${{ steps.s.outputs.mode }}
    steps:
      - id: s
        uses: @SHARED@/actions/release-source@v9.0.0
        with:
          tag: ${{ inputs.tag }}
          commit: ${{ inputs.commit }}
  image:
    needs: source
    permissions: {contents: read, id-token: write}
    uses: @SHARED@/@WF_DIR@/deploy-cloud-run.yml@v9.0.0
    with:
      build_only: true
      checkout_ref: ${{ needs.source.outputs.commit }}
  image-check:
    needs: [source, image]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write}
    uses: @SHARED@/@WF_DIR@/@LIVE_CHECK@@v9.0.0
    with:
      commit: ${{ needs.source.outputs.commit }}
  deploy:
    needs: [source, image, image-check]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write}
    uses: @SHARED@/@WF_DIR@/deploy-cloud-run.yml@v9.0.0
    with:
      service: service-a
      checkout_ref: ${{ needs.source.outputs.commit }}
  live:
    needs: [source, image, deploy]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write}
    uses: @SHARED@/@WF_DIR@/@LIVE_CHECK@@v9.0.0
    with:
      commit: ${{ needs.source.outputs.commit }}
      service: service-a
"""

OTHER_YAML = """\
name: Other
on:
  release:
    types: [published]
jobs:
  call:
    uses: ./@WF_DIR@/deploy.yml
"""


# ---------------------------------------------------------------------------- fixtures


def real_yaml(text):
    for mark, value in (("@SHARED@", SHARED), ("@WF_DIR@", WF_DIR), ("@LIVE_CHECK@", LIVE_CHECK)):
        text = text.replace(mark, value)
    return text


def dispatch_cfg(*repos):
    """CFG_DICT with each repo of `repos` in dispatch mode."""
    d = copy.deepcopy(CFG_DICT)
    for s in d["services"]:
        if s["repo"] in repos:
            s["deploy_workflow"] = {"file": "deploy.yml", "start": "dispatch"}
    return d


def dispatch_on(**extra):
    text = {"required": True, "type": "string"}
    return {"workflow_dispatch": {"inputs": {"tag": dict(text), "commit": dict(text)}}, **extra}


def deploy_doc():
    """The deploy workflow a caller in dispatch mode offers (plan section 4.1), no push."""
    signs_in = {"contents": "read", "id-token": "write"}
    source = {"runs-on": "ubuntu-latest", "permissions": {"contents": "read"}, "steps": [
        {"id": "s", "uses": f"{SHARED}/actions/release-source@v9.0.0",
         "with": {"tag": "${{ inputs.tag }}", "commit": "${{ inputs.commit }}"}}],
        "outputs": {n: f"${{{{ steps.s.outputs.{n} }}}}" for n in ("commit", "mode")}}

    def call(workflow, needs, **with_):
        return {"needs": needs, "permissions": dict(signs_in),
                "uses": f"{SHARED}/.github/workflows/{workflow}@v9.0.0",
                "with": with_}

    commit = "${{ needs.source.outputs.commit }}"
    return {
        "name": "Deploy",
        "run-name": "Deploy ${{ inputs.tag }}",
        "on": dispatch_on(),
        "permissions": {"contents": "read"},
        "jobs": {
            "source": source,
            "image": call("deploy-cloud-run.yml", ["source"], build_only=True,
                          checkout_ref=commit),
            "image-check": call(LIVE_CHECK, ["source", "image"], commit=commit),
            "deploy": call("deploy-cloud-run.yml", ["source", "image", "image-check"],
                           service="service-a", checkout_ref=commit),
            "live": call(LIVE_CHECK, ["source", "image", "deploy"],
                         commit=commit, service="service-a"),
        },
    }


def push_doc():
    """The same file when it also builds on push: release-only jobs carry the `if`."""
    doc = deploy_doc()
    doc["run-name"] = "${{ inputs.tag && format('Deploy {0}', inputs.tag) || 'Build main' }}"
    doc["on"] = dispatch_on(push={"branches": ["main"]})
    for name in ("image-check", "deploy", "live"):
        doc["jobs"][name]["if"] = RELEASE_IF
    return doc


def put(f, repo, doc, ref, name="deploy.yml"):
    text = doc if isinstance(doc, str) else json.dumps(doc)
    f.repo(repo).files[(f"{WF_DIR}/{name}", ref)] = text


def world(*repos, doc=None, tagged=None):
    """Each repo has `doc` on main and `tagged` (default: the same) at its tagged commit."""
    f = FakeGitHub()
    for repo in repos:
        ver, sha = VERSIONS[repo]
        f.repo(repo).stage_draft(ver, sha)
        d = doc or deploy_doc()
        put(f, repo, d, "main")
        put(f, repo, tagged or d, sha)
    return f


def release_doc(on):
    """A deploy file as release mode has it."""
    return {"name": "Deploy", "run-name": "Deploy ${{ github.ref_name }}", "on": on,
            "jobs": {"deploy": {"runs-on": "ubuntu-latest", "steps": [{"run": "true"}]}}}


def deploy_start(f, cfg_d, repos, env=None):
    """-> (exit code, stdout + stderr) of `release-flow deploy-start`."""
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    out, err = io.StringIO(), io.StringIO()
    with tempfile.TemporaryDirectory(dir=TMP_ROOT) as d:
        cfg, man = Path(d) / "services.json", Path(d) / "m.yaml"
        cfg.write_text(json.dumps(cfg_d))
        man.write_text("services:\n" + "".join(
            f"  - {{repo: {r}, version: {VERSIONS[r][0]}, sha: {VERSIONS[r][1]}}}\n"
            for r in repos))
        argv = ["deploy-start", str(man), "--config", str(cfg), "--allowed", AL]
        env = {"RELEASE_FLOW_READ_TOKEN": "r"} if env is None else env
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = release_flow.main(argv, env=env, deps={"transport": f})
            except SystemExit as ex:  # argparse: the command or an argument is unknown
                why = err.getvalue().strip().splitlines()[-1].split(" (choose from")[0]
                raise AssertionError(f"release-flow did not accept deploy-start: {why}") from ex
    return rc, out.getvalue() + err.getvalue()


class DeployStartCase(unittest.TestCase):
    def check(self, f, repos=("core",), cfg_d=None):
        rc, text = deploy_start(f, cfg_d or dispatch_cfg("core", "gateway"), repos)
        self.assertEqual(f.writes(), [])
        return rc, text

    def passes(self, f, **kw):
        rc, text = self.check(f, **kw)
        self.assertEqual(rc, 0, text)
        self.assertIn("0 failure(s)", text)

    def refused(self, f, *texts, **kw):
        rc, text = self.check(f, **kw)
        self.assertEqual(rc, 1, text)
        for want in texts:
            self.assertIn(want, text)

    def refused_p6(self, doc, tail):
        """`tail` is the rest of the line: ": job ..." or " has a push trigger ..." (B6)."""
        self.refused(world("core", doc=doc), "core: deploy.yml on main" + tail)


# ---------------------------------------------------------------------------- T38 to T48


class AllGoodTests(DeployStartCase):
    def test_all_good_passes_and_counts(self):  # T38
        f = world("core", "gateway")
        f.repo("web").stage_draft(*VERSIONS["web"])
        put(f, "web", release_doc({"release": {"types": ["published"]}}), SHA_C)
        rc, text = self.check(f, repos=("core", "gateway", "web"))
        self.assertEqual(rc, 0, text)
        self.assertIn("deploy-start: examined 2 service(s) in dispatch mode, 0 failure(s)", text)

    def test_a_real_file_with_a_bare_on_key_passes(self):  # T38
        self.passes(world("core", doc=real_yaml(DEPLOY_YAML)))


class TriggerTests(DeployStartCase):
    P1 = "core: deploy.yml at {} still starts on {}; publishing would start a second deploy"

    def test_release_trigger_at_the_tagged_commit_is_refused(self):  # T39
        published = {"types": ["published"]}
        for on in ("release", ["release", "workflow_dispatch"],
                   dispatch_on(release=published)):
            with self.subTest(on=on):
                tagged = deploy_doc()
                tagged["on"] = on
                self.refused(world("core", tagged=tagged),
                             self.P1.format("aaaaaaaa", "release"))
        with self.subTest("a real file with a bare on key"):
            base = real_yaml(DEPLOY_YAML)
            tagged = base.replace("on:\n", "on:\n  release:\n    types: [published]\n")
            self.refused(world("core", doc=base, tagged=tagged),
                         self.P1.format("aaaaaaaa", "release"))
        with self.subTest("only on the base branch"):
            doc = deploy_doc()
            doc["on"] = dispatch_on(release=published)
            self.passes(world("core", doc=doc, tagged=deploy_doc()))

    def test_workflow_run_is_read_on_the_base_branch(self):  # T40
        after = {"workflow_run": {"workflows": ["CI"], "types": ["completed"]}}
        with_run = deploy_doc()
        with_run["on"] = dispatch_on(**after)
        other = {"name": "After CI", "on": after, "jobs": P7_CALL}
        with self.subTest("deploy file on the base branch"):
            self.refused(world("core", doc=with_run, tagged=deploy_doc()),
                         self.P1.format("main", "workflow_run"))
        with self.subTest("another file on the base branch"):
            f = world("core")
            put(f, "core", other, "main", "after-ci.yml")
            self.refused(f, "core: after-ci.yml at main starts on workflow_run and calls "
                            f"deploy.yml; {P7_END}")
        with self.subTest("only at the tagged commit"):
            f = world("core", doc=deploy_doc(), tagged=with_run)
            put(f, "core", other, SHA_A, "after-ci.yml")
            self.passes(f)


class InputTests(DeployStartCase):
    def test_missing_dispatch_inputs_on_base_are_refused(self):  # T41
        text = {"required": True, "type": "string"}
        missing = "core: deploy.yml on main has no workflow_dispatch input '{}'"
        cases = {
            "no workflow_dispatch": ({"push": {"branches": ["main"]}}, "tag"),
            "no inputs": ({"workflow_dispatch": None}, "tag"),
            "tag without commit": ({"workflow_dispatch": {"inputs": {"tag": text}}}, "commit"),
            "commit without tag": ({"workflow_dispatch": {"inputs": {"commit": text}}}, "tag"),
        }
        for label, (on, name) in cases.items():
            with self.subTest(label):
                doc = push_doc()
                doc["on"] = on
                self.refused(world("core", doc=doc), missing.format(name))
        third = deploy_doc()
        third["on"]["workflow_dispatch"]["inputs"]["region"] = dict(text)
        with self.subTest("a third input that is required"):
            self.refused(world("core", doc=third),
                         "core: deploy.yml on main requires the workflow_dispatch input "
                         "'region'; release-publish sends only tag and commit")
        with self.subTest("a third input that is optional"):
            third["on"]["workflow_dispatch"]["inputs"]["region"] = {
                "required": False, "type": "boolean", "default": False}
            self.passes(world("core", doc=third))

    def test_run_name_not_from_the_input_is_refused(self):  # T42
        want = ("core: deploy.yml on main does not build run-name from inputs.tag (the title "
                'must be "Deploy {tag}")')
        for name in (None, "Deploy"):
            with self.subTest(run_name=name):
                doc = deploy_doc()
                if name is None:
                    del doc["run-name"]
                else:
                    doc["run-name"] = name
                self.refused(world("core", doc=doc), want)
        with self.subTest("inputs.tag inside a condition"):
            self.passes(world("core", doc=push_doc()))
        for name in ("Release ${{ inputs.tag }}",
                     "Deploy ${{ inputs.tag }} by ${{ github.actor }}",
                     "${{ format('Deploy {0}', inputs.tag) }}",
                     "${{ inputs.tag && format('Release {0}', inputs.tag) || 'Build main' }}",
                     "${{ inputs.tag || 'Build main' }}"):
            with self.subTest(run_name=name):
                doc = deploy_doc()
                doc["run-name"] = name
                self.refused(world("core", doc=doc), want)
        for title, name in (
                ("Ship {tag} now", "Ship ${{inputs.tag}} now"),
                ("Ship {tag}'s {x}", "${{ inputs.tag && format('Ship {0}''s {{x}}', inputs.tag) "
                                     "|| format('Build {0}', github.sha) }}")):
            with self.subTest("another deploy_run_name", run_name=name):
                doc = deploy_doc()
                doc["run-name"] = name
                cfg_d = dispatch_cfg("core")
                cfg_d["deploy_run_name"] = title
                self.passes(world("core", doc=doc), cfg_d=cfg_d)


class RunAndFileTests(DeployStartCase):
    def test_existing_run_on_the_tag_ref_is_refused(self):  # T43
        f = world("core")
        f.repo("core").add_tag_run("v0.132.0", SHA_A, event="push", n=7)
        self.refused(f, "core: run 7 of deploy.yml already ran on the tag ref v0.132.0 (event "
                        "push); a repo in dispatch mode must not start its deploy from a tag")
        with self.subTest("a run of the same commit on main"):
            f = world("core")
            f.repo("core").add_tag_run("v0.132.0", SHA_A, n=8)["head_branch"] = "main"
            self.passes(f)

    def test_unreadable_or_invalid_file_fails_closed(self):  # T44
        with self.subTest("HTTP 404"):
            f = world("core")
            del f.repo("core").files[(DEPLOY, "main")]
            self.refused(f, f"core: cannot read {DEPLOY} at main (HTTP 404)")
        with self.subTest("not YAML"):
            f = world("core")
            put(f, "core", "jobs: [unclosed", "main")
            self.refused(f, f"core: {DEPLOY} at main is not valid YAML")
        with self.subTest("the deploy file at the tagged commit"):
            f = world("core")
            del f.repo("core").files[(DEPLOY, SHA_A)]
            self.refused(f, f"core: cannot read {DEPLOY} at aaaaaaaa (HTTP 404)")

        other = f"{WF_DIR}/other.yml"
        plain = {"name": "Other", "on": "workflow_dispatch",
                 "jobs": {"a": {"runs-on": "ubuntu-latest", "steps": [{"run": "true"}]}}}
        for ref, at in ((SHA_A, "aaaaaaaa"), ("main", "main")):
            with self.subTest("another file is not YAML", at=at):
                f = world("core")
                put(f, "core", "jobs: [unclosed", ref, "other.yml")
                self.refused(f, f"core: {other} at {at} is not valid YAML")
            with self.subTest("another file cannot be read", at=at):
                f = world("core")
                put(f, "core", plain, ref, "other.yml")
                f.fail_next("GET", rf"other\.yml\?ref={ref}", 500, times=10)
                self.refused(f, f"core: cannot read {other} at {at} (HTTP 500)")
            with self.subTest("the directory cannot be listed", at=at):
                f = world("core")
                f.fail_next("GET", rf"contents/\.github/workflows\?ref={ref}", 500, times=10)
                self.refused(f, f"core: cannot read {WF_DIR} at {at} (HTTP 500)")


class WiringTests(DeployStartCase):
    NO_ACTION = ("core: deploy.yml on main does not run actions/release-source with inputs.tag "
                 "and inputs.commit")
    NO_NEED = (": job {} can sign in but does not need job source, directly or through other "
               "jobs")
    TWICE = (f": {LIVE_CHECK} must be called twice with inputs.commit: once without a "
             "service, and once with a service by a job that needs the first call, directly or "
             "through other jobs")

    def test_workflow_not_wired_is_refused(self):  # T45
        with self.subTest("no use of the action"):
            doc = deploy_doc()
            doc["jobs"]["source"]["steps"] = [{"id": "s", "run": "true"}]
            self.refused(world("core", doc=doc), self.NO_ACTION)
        with self.subTest("the action without inputs.commit"):
            doc = deploy_doc()
            del doc["jobs"]["source"]["steps"][0]["with"]["commit"]
            self.refused(world("core", doc=doc), self.NO_ACTION)

        side = {"runs-on": "ubuntu-latest", "steps": [{"run": "true"}]}
        for label, top, perms in (
                ("id-token at job level", None, {"id-token": "write"}),
                ("id-token inherited", {"contents": "read", "id-token": "write"}, None),
                ("write-all", None, "write-all")):
            with self.subTest(label):
                doc = deploy_doc()
                if top:
                    doc["permissions"] = top
                doc["jobs"]["backup"] = dict(side, **({"permissions": perms} if perms else {}))
                self.refused_p6(doc, self.NO_NEED.format("backup"))

        def none(j):
            del j["image-check"], j["live"]
            j["deploy"]["needs"] = ["source", "image"]

        def only_with_service(j):
            del j["image-check"]
            j["deploy"]["needs"] = ["source", "image"]

        def only_without_service(j):
            del j["live"]

        def unordered(j):
            j["live"]["needs"] = ["source", "image"]

        def image_call_without_commit(j):
            del j["image-check"]["with"]["commit"]

        def service_call_without_commit(j):
            del j["live"]["with"]["commit"]

        def image_call_with_the_run_commit(j):
            j["image-check"]["with"]["commit"] = "${{ github.sha }}"

        def service_call_with_the_run_commit(j):
            j["live"]["with"]["commit"] = "${{ github.sha }}"

        for breaker in (none, only_with_service, only_without_service, unordered,
                        image_call_without_commit, service_call_without_commit,
                        image_call_with_the_run_commit, service_call_with_the_run_commit):
            with self.subTest(breaker.__name__):
                doc = deploy_doc()
                breaker(doc["jobs"])
                self.refused_p6(doc, self.TWICE)

        with self.subTest("needs the source job through another job, reading no output of it"):
            doc = deploy_doc()
            jobs = doc["jobs"]
            jobs["image-check"]["needs"] = ["image"]
            jobs["deploy"]["needs"] = ["image", "image-check"]
            jobs["live"]["needs"] = ["deploy"]
            for name, key in (("image-check", "commit"), ("deploy", "checkout_ref"),
                              ("live", "commit")):
                jobs[name]["with"][key] = "${{ inputs.commit }}"
            self.passes(world("core", doc=doc))


class SourceOutputTests(DeployStartCase):
    NOT_DIRECT = (": job {} reads needs.source.outputs but does not list source in its own "
                  "needs")
    NOT_PASSED = (": job source does not pass on the output {} of actions/release-source, "
                  "which job {} reads")

    def test_reading_an_output_needs_the_source_job_directly(self):
        def with_value(j):
            j["live"]["needs"] = ["deploy"]
            del j["live"]["if"]
            return "live"

        def condition_only(j):
            j["side"] = {"runs-on": "ubuntu-latest", "needs": "image", "if": RELEASE_IF,
                         "steps": [{"run": "true"}]}
            return "side"

        def step_env(j):
            j["side"] = {"runs-on": "ubuntu-latest", "needs": ["image"], "if": RELEASE_IF,
                         "steps": [{"run": "true", "env": {
                             "SHA": "${{ needs.source.outputs.commit }}"}}]}
            return "side"

        for breaker in (with_value, condition_only, step_env):
            with self.subTest(breaker.__name__):
                doc = push_doc()
                name = breaker(doc["jobs"])
                self.refused_p6(doc, self.NOT_DIRECT.format(name))
        with self.subTest("the name in a script, outside an expression"):
            doc = deploy_doc()
            doc["jobs"]["side"] = {"runs-on": "ubuntu-latest", "needs": ["image"], "steps": [
                {"run": "true  # not needs.source.outputs.commit"}]}
            self.passes(world("core", doc=doc))

    def test_the_source_job_passes_on_what_is_read(self):
        for label, name, value in (("no mode", "mode", None), ("no commit", "commit", None),
                                   ("another step", "mode", "${{ steps.x.outputs.mode }}"),
                                   ("the run's commit", "commit", "${{ github.sha }}")):
            with self.subTest(label):
                doc = push_doc()
                outputs = doc["jobs"]["source"]["outputs"]
                if value is None:
                    del outputs[name]
                else:
                    outputs[name] = value
                self.refused_p6(doc, self.NOT_PASSED.format(name, "image-check"))
        with self.subTest("a mistyped output"):
            doc = push_doc()
            doc["jobs"]["deploy"]["with"]["checkout_ref"] = "${{ needs.source.outputs.sha }}"
            self.refused_p6(doc, ": job source declares no output sha, which job deploy reads")
        tag = "${{ needs.source.outputs.image_tag }}"
        with self.subTest("image_tag is read and not declared"):
            doc = deploy_doc()
            doc["jobs"]["image"]["with"]["image_tag"] = tag
            self.refused_p6(doc, self.NOT_PASSED.format("image_tag", "image"))
        for step in ("s", "own"):
            with self.subTest("image_tag declared", step=step):
                doc = deploy_doc()
                doc["jobs"]["image"]["with"]["image_tag"] = tag
                doc["jobs"]["source"]["outputs"]["image_tag"] = \
                    f"${{{{ steps.{step}.outputs.image_tag }}}}"
                self.passes(world("core", doc=doc))


class RefusedSourceTests(DeployStartCase):
    RUNS = ": job {} can sign in and would run even when source refused"
    GREEN = ": job source can end green although actions/release-source refused"

    def test_a_job_that_signs_in_cannot_outlive_a_refusal(self):
        for cond in ("always()", "${{ !cancelled() }}", "failure()", "Always ()",
                     "success() || failure()", f"always() || {RELEASE_IF}",
                     # success() is a status function too: with it GitHub adds none of its own
                     "success() || needs.image.result == 'skipped'",
                     "${{ Success() || needs.image.result == 'skipped' }}",
                     # text outside the braces makes the whole value a string, which is true
                     f"${{{{ always() }}}} && {RELEASE_IF}",
                     f"${{{{ !cancelled() }}}} && ${{{{ {RELEASE_IF} }}}}",
                     f"({RELEASE_IF} && always()) == (false && true)"):
            with self.subTest(cond=cond):
                doc = deploy_doc()
                doc["jobs"]["deploy"]["if"] = cond
                self.refused_p6(doc, self.RUNS.format("deploy"))
        for cond in (f"always() && {RELEASE_IF}", f"${{{{ !cancelled() && {RELEASE_IF} }}}}",
                     "github.actor != 'nobody'", "success()",
                     "${{ success() && github.actor != 'nobody' }}",
                     f"(always() && ({RELEASE_IF}))"):
            with self.subTest(cond=cond):
                doc = deploy_doc()
                doc["jobs"]["deploy"]["if"] = cond
                self.passes(world("core", doc=doc))
        with self.subTest("a job that cannot sign in"):
            doc = deploy_doc()
            doc["jobs"]["notify"] = {"runs-on": "ubuntu-latest", "needs": ["deploy"],
                                     "if": "always()", "steps": [{"run": "true"}]}
            self.passes(world("core", doc=doc))

    def test_the_source_job_cannot_end_green_after_a_refusal(self):
        def step_goes_on(source):
            source["steps"][0]["continue-on-error"] = True

        def job_goes_on(source):
            source["continue-on-error"] = "${{ inputs.tag != '' }}"

        def step_is_conditional(source):
            source["steps"][0]["if"] = "inputs.tag != ''"

        for breaker in (step_goes_on, job_goes_on, step_is_conditional):
            with self.subTest(breaker.__name__):
                doc = deploy_doc()
                breaker(doc["jobs"]["source"])
                self.refused_p6(doc, self.GREEN)
        with self.subTest("continue-on-error: false"):
            doc = deploy_doc()
            doc["jobs"]["source"]["continue-on-error"] = False
            doc["jobs"]["source"]["steps"][0]["continue-on-error"] = False
            self.passes(world("core", doc=doc))


class OtherFileTests(DeployStartCase):
    def test_another_file_that_calls_the_deploy_workflow_is_refused(self):  # T46
        for event, on in (("release", "release"), ("push", {"push": {"tags": ["v*"]}}),
                          ("push", "push"), ("push", {"push": None}),
                          ("push", {"push": {"paths": ["src/**"]}})):
            with self.subTest(event, on=on):
                f = world("core")
                put(f, "core", {"name": "Other", "on": on, "jobs": P7_CALL}, SHA_A, "other.yml")
                self.refused(f, f"core: other.yml at aaaaaaaa starts on {event} and calls "
                                f"deploy.yml; {P7_END}")
        with self.subTest("workflow_dispatch only"):
            f = world("core")
            other = {"name": "Other", "on": "workflow_dispatch", "jobs": P7_CALL}
            put(f, "core", other, SHA_A, "other.yml")
            put(f, "core", other, "main", "other.yml")
            self.passes(f)
        with self.subTest("a push of branches only"):
            f = world("core")
            other = {"name": "Other", "on": {"push": {"branches": ["main"]}}, "jobs": P7_CALL}
            put(f, "core", other, SHA_A, "other.yml")
            put(f, "core", other, "main", "other.yml")
            self.passes(f)
        with self.subTest("a real file with a bare on key"):
            f = world("core")
            put(f, "core", real_yaml(OTHER_YAML), SHA_A, "other.yml")
            self.refused(f, "core: other.yml at aaaaaaaa starts on release and calls "
                            f"deploy.yml; {P7_END}")


class ChainTests(DeployStartCase):
    def chain(self, ref, on, *wrappers):
        """top.yml starts on `on` and reaches deploy.yml through `wrappers`."""
        f = world("core")
        names = ["top.yml", *wrappers, "deploy.yml"]
        for name, called in zip(names, names[1:]):
            put(f, "core", {"name": name, "on": on if name == "top.yml" else "workflow_call",
                            "jobs": {"call": {"uses": f"./{WF_DIR}/{called}"}}}, ref, name)
        return f

    def test_a_call_through_other_files_is_followed(self):
        for ref, at, on, event in ((SHA_A, "aaaaaaaa", "release", "release"),
                                   ("main", "main", "workflow_run", "workflow_run")):
            for wrappers in (("mid.yml",), ("mid.yml", "low.yml")):
                with self.subTest(event, wrappers=wrappers):
                    self.refused(self.chain(ref, on, *wrappers),
                                 f"core: top.yml at {at} starts on {event} and calls "
                                 f"deploy.yml; {P7_END}")
        with self.subTest("nothing in the chain starts on a release"):
            self.passes(self.chain(SHA_A, "workflow_dispatch", "mid.yml"))
        with self.subTest("files that call each other and never the deploy file"):
            f = world("core")
            for name, called, on in (("a.yml", "b.yml", "release"),
                                     ("b.yml", "a.yml", "workflow_call")):
                put(f, "core", {"on": on, "jobs": {"c": {"uses": f"./{WF_DIR}/{called}"}}},
                    SHA_A, name)
            self.passes(f)


class RepoTests(DeployStartCase):
    def test_base_branch_is_not_the_default_branch(self):  # T47
        f = world("core")
        f.repo("core").default_branch = "trunk"
        self.refused(f, "core: base_branch main is not the repo's default branch trunk; GitHub "
                        "starts a workflow by hand only when its file is on the default branch")

    def test_workflow_not_active(self):  # T48
        f = world("core")
        f.repo("core").workflow_states["deploy.yml"] = "disabled_manually"
        self.refused(f, "core: deploy.yml is disabled_manually, not active")


# ---------------------------------------------------------------------------- T69, T70


class PushModeTests(DeployStartCase):
    ON_PUSH = (" has a push trigger, and job {} would run on a push: every job except source and "
               "a call of deploy-cloud-run.yml with build_only: true needs if: "
               "needs.source.outputs.mode == 'release'")
    TAG_PUSH = " has a push trigger that can fire for a tag"

    def test_deploy_file_that_also_builds_on_push(self):  # T69
        with self.subTest("every release-only job has the if"):
            self.passes(world("core", doc=push_doc()))
        with self.subTest("a live check without the if"):
            doc = push_doc()
            del doc["jobs"]["live"]["if"]
            self.refused_p6(doc, self.ON_PUSH.format("live"))
        with self.subTest("the deploy job without the if"):
            doc = push_doc()
            del doc["jobs"]["deploy"]["if"]
            self.refused_p6(doc, self.ON_PUSH.format("deploy"))
        for build_only in (False, None):
            with self.subTest("an image job that does not only build", build_only=build_only):
                doc = push_doc()
                if build_only is None:
                    del doc["jobs"]["image"]["with"]["build_only"]
                else:
                    doc["jobs"]["image"]["with"]["build_only"] = build_only
                self.refused_p6(doc, self.ON_PUSH.format("image"))
        with self.subTest("a build job with no path to the source job"):
            doc = push_doc()
            del doc["jobs"]["image"]["needs"]
            self.refused_p6(doc, ": job image can sign in but does not need job source, "
                                 "directly or through other jobs")
        for label, push in (("no branches", None),
                            ("paths only", {"paths": ["src/**"]}),
                            ("tags", {"branches": ["main"], "tags": ["v*"]})):
            with self.subTest(label):
                doc = push_doc()
                doc["on"]["push"] = push
                self.refused_p6(doc, self.TAG_PUSH)
        with self.subTest("no push trigger needs no if"):
            self.passes(world("core", doc=deploy_doc()))

    def test_side_job_that_would_run_on_a_push_is_refused(self):  # T70
        steps = {"runs-on": "ubuntu-latest", "needs": ["source"], "steps": [{"run": "true"}]}
        signs_in = dict(steps, permissions={"contents": "read", "id-token": "write"})
        cannot = dict(steps, permissions={"contents": "read"})
        for name, job in (("migrate", signs_in), ("migrate", cannot),
                          ("build-extra", signs_in)):
            with self.subTest(name, permissions=job["permissions"]):
                doc = push_doc()
                doc["jobs"][name] = job
                self.refused_p6(doc, self.ON_PUSH.format(name))
        for cond in (RELEASE_IF, f"{RELEASE_IF} && github.actor != 'nobody'",
                     f"github.actor != 'nobody' && {RELEASE_IF}"):
            with self.subTest(cond=cond):
                doc = push_doc()
                doc["jobs"]["migrate"] = dict(signs_in, **{"if": cond})
                self.passes(world("core", doc=doc))
        for cond in (f"${{{{ github.ref == 'refs/heads/main' }}}} && {RELEASE_IF}",
                     f"{RELEASE_IF} && ${{{{ github.actor != 'nobody' }}}}",
                     f"({RELEASE_IF} && true) == (false && true)"):
            with self.subTest("always true for GitHub", cond=cond):
                doc = push_doc()
                doc["jobs"]["migrate"] = dict(signs_in, **{"if": cond})
                self.refused_p6(doc, self.ON_PUSH.format("migrate"))
        with self.subTest("one side of an ||"):
            doc = push_doc()
            doc["jobs"]["migrate"] = dict(signs_in, **{
                "if": f"{RELEASE_IF} || github.actor != 'nobody'"})
            self.refused_p6(doc, self.ON_PUSH.format("migrate"))


if __name__ == "__main__":
    unittest.main()
