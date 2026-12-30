"""原标签到限定签发工作流。用隔离两账与外部替身复核真实标签及文件判定。"""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import publish_106_stable as stable
    import stable_106_issuer as issuer
    import stable_106_preflight as preflight
    import test_106_continue as fixture
    import test_106_issuer as jobs
    import test_106_preflight as queues
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]


TAG = "ff34460deb454d4f17b9b98e0a43a156269de783"
TARGET = "c4cad97d4135b82da2eafc8b6e5f55027754e58d"
OLD = "08d6ad8390d0cfbac65f4bed184095212892435d"
NEW = "6d427c69ef68e8789338f7b0f8d8c533dd6fb0d2"
HEAD = "4" * 40


class Repository:
    def __init__(self, tag=TAG, target=TARGET):
        self.tag, self.target = tag, target
        self.workflow = {target: OLD, HEAD: NEW}
        self.main = HEAD
        self.links = {target: stable.login.GITLINKS.copy(), HEAD: stable.login.EXECUTION_GITLINKS.copy()}
        self.status = "ahead"
        self.refs = []

    def get(self, endpoint):
        if endpoint == "git/ref/heads/main":
            return dict(object=dict(type="commit", sha=self.main))
        if endpoint.startswith("git/ref/tags/"):
            self.name = endpoint.split("/")[-1]
            return dict(object=dict(type="tag", sha=self.tag))
        if endpoint == f"git/tags/{self.tag}":
            return dict(tag=self.name, object=dict(type="commit", sha=self.target))
        if endpoint.startswith("git/commits/"):
            head = endpoint.split("/")[-1]
            return dict(sha=head, tree=dict(sha=head))
        if endpoint.startswith("git/trees/"):
            head = endpoint.split("/")[-1]
            return dict(sha=head, truncated=False, tree=[dict(mode="160000", type="commit", path=k, sha=v)
                        for k, v in self.links[head].items()])
        if endpoint.startswith("compare/"):
            parent = endpoint.split("/")[1].split("...")[0]
            return dict(merge_base_commit=dict(sha=parent), status=self.status)
        if endpoint.startswith(f"contents/{stable.login.WORKFLOW}?ref="):
            ref = endpoint.split("=")[1]
            self.refs.append(ref)
            return dict(type="file", sha=self.workflow[ref])
        raise AssertionError(endpoint)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.release = stable.Release()
        self.repo = Repository()
        self.enterContext(patch.object(stable.oidc, "github", side_effect=self.repo.get))
        self.fields = dict(workflowCommit=HEAD, tagCommit=TARGET, tagObject=TAG, draftId="200")

    def test_only_original_three(self):
        for n, name in enumerate(self.release.items, 1):
            fields = self.fields | dict(fileName=name)
            with self.subTest(n=n):
                if n in (10, 11, 12):
                    self.release.release_tag(fields)
                    self.release.release_tag(self.release.approval(fields | dict(loginRun="111", assetId=str(300 + n))))
                else:
                    with self.assertRaises(VerificationError):
                        self.release.release_tag(fields)
                    with patch.dict(self.repo.workflow, {HEAD: OLD}):
                        self.release.release_tag(fields)
        preview = stable.hosted.Release()
        self.repo.links[TARGET] = preview.links
        with self.assertRaises(VerificationError):
            preview.release_tag(self.fields)
        with patch.dict(self.repo.workflow, {HEAD: OLD}):
            preview.release_tag(self.fields)

    def test_changed_binding_or_pair(self):
        name = list(self.release.items)[9]
        binding = self.release.approval(self.fields | dict(fileName=name, loginRun="111", assetId="310"))
        for key, value in dict(fileName=list(self.release.items)[10], tag="v10.6.1", sequence=11,
                               packageId="other", kind="nupkg", packageVersion="0.3.0", uploadSha256="0" * 64,
                               inventorySha256="1" * 64, scope="preview", workflowCommit=TARGET).items():
            with self.subTest(key=key), self.assertRaises(VerificationError):
                self.release.release_tag(binding | {key: value})
        with self.assertRaises(VerificationError):
            self.release.release_tag(self.fields | dict(fileName=name, sequence=11))
        with patch.dict(self.release.identity, scope="preview"), self.assertRaises(VerificationError):
            self.release.release_tag(self.fields | dict(fileName=name))
        for original, current in ((OLD, OLD), (NEW, NEW), (NEW, OLD), ("0" * 40, NEW), (OLD, "0" * 40)):
            with patch.dict(self.repo.workflow, {TARGET: original, HEAD: current}), self.assertRaises(VerificationError):
                self.release.release_tag(binding)
        with patch.object(self.repo, "tag", "5" * 40), self.assertRaises(VerificationError):
            self.release.release_tag(binding | dict(tagObject=self.repo.tag))
        with patch.object(self.repo, "status", "diverged"), self.assertRaises(VerificationError):
            self.release.release_tag(binding)
        with patch.dict(self.repo.links[TARGET], stable.login.EXECUTION_GITLINKS), self.assertRaises(VerificationError):
            self.release.release_tag(binding)
        other = Repository(target="6" * 40)
        with patch.object(stable.oidc, "github", side_effect=other.get), self.assertRaises(VerificationError):
            self.release.release_tag(binding | dict(tagCommit=other.target))


class EntryTests(unittest.TestCase):
    """沿用隔离的九件两账，只在夹具中登记模拟身份及归档。"""

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.bundle = self.root / "bundle"
        self.versions = self.root / "versions.json"
        self.versions.write_text("{}")
        index = stable.load(stable.INDEX)
        row = index["archives"][9]
        self.archive = self.bundle / row["path"]
        self.archive.parent.mkdir(parents=True)
        self.archive.write_bytes(b"x" * row["bytes"])
        row["sha256"] = sha256(self.archive)
        frozen = self.root / "index.json"
        frozen.write_bytes(stable.encoded(index))
        self.enterContext(patch.object(stable, "INDEX", frozen))
        self.enterContext(patch.object(stable, "INDEX_SHA", sha256(frozen)))
        self.enterContext(patch.object(preflight, "inventory", return_value=index))

        # 原夹具替换了标签、草稿及登录检查，建账后恢复这些真实入口。
        methods = {name: getattr(stable.Release, name) for name in
                   ("head", "release_tag", "draft", "check_login", "run", "gate")}
        draft, source, fetch = preflight.existing.public.draft, issuer.source, issuer.fetch
        sample = fixture.ContinuationTests()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        for name, method in methods.items():
            self.enterContext(patch.object(stable.Release, name, method))
        self.enterContext(patch.object(preflight.existing.public, "draft", draft))
        self.enterContext(patch.object(issuer, "source", source))
        self.enterContext(patch.object(issuer, "fetch", fetch))
        self.case = sample.case
        self.start = len(self.case.calls)
        self.case.release.verify_public.return_value = dict(status="verified", version="0.2.0")
        self.first = self.case.ledger().records[0]["binding"]
        self.git = Repository(self.first["tagObject"], self.first["tagCommit"])
        self.git.workflow[self.first["workflowCommit"]] = OLD
        self.enterContext(patch.object(stable, "ISSUER_TAG", (self.first["scope"], "v10.6.0",
                                                            self.git.tag, self.git.target)))
        self.user = dict(id=3461709, login="dusdong")
        self.repo = dict(id=1469580541, owner=self.user.copy(), full_name=stable.oidc.REPO,
                         default_branch="main", permissions={"push": True})
        self.workflows = [dict(id=i, path=str(p.relative_to(stable.ROOT)), state="active") for i, p in enumerate(
            sorted((stable.ROOT / ".github/workflows").glob("publish-*.yml")), 1)]
        self.runs = []
        self.enterContext(patch.object(preflight, "command", side_effect=lambda *a: queues.PreflightTests.command(self, *a)))
        self.enterContext(patch.object(stable.oidc, "github", side_effect=self.github))
        self.enterContext(patch.object(stable.subprocess, "check_output", side_effect=self.git_command))
        self.binding = self.case.release.approval(dict(workflowCommit=HEAD, tagObject=self.git.tag,
            tagCommit=self.git.target, fileName=self.archive.name, loginRun="1200", draftId="200", assetId="310"))
        _, self.jobs, _, _, line = jobs.IssuerTests.job(self, "login", stable.login.MODE)
        for job in self.jobs["jobs"]:
            job["head_sha"] = HEAD
        self.enterContext(patch.object(issuer, "job_line", return_value=line.strip()))
        self.options = ["--bundle", self.bundle, "--versions", self.versions]
        for k, value in vars(sample.options()).items():
            self.options.extend(["--" + k.replace("_", "-"), value])

    def git_command(self, command, **kwargs):
        if command == ["git", "rev-parse", "HEAD"]:
            return HEAD
        self.assertEqual(command[:2], ["git", "hash-object"])
        return NEW if command[2] == stable.login.WORKFLOW else "7" * 40

    def github(self, endpoint, **kwargs):
        if endpoint.startswith(("environments/", "actions/workflows")):
            return queues.PreflightTests.get(self, endpoint)
        if endpoint == "releases/200":
            return dict(id=200, draft=True, prerelease=False, target_commitish=self.git.target,
                        tag_name="v10.6.0", assets=[])
        if endpoint == "releases/200/assets?per_page=100":
            return [dict(name=name, id=300 + row["sequence"], state="uploaded", size=row["bytes"],
                         digest="sha256:" + row["sha256"], label=self.case.labels[name])
                    for name, row in self.case.release.items.items()]
        if endpoint == "releases/assets/310":
            kwargs["download"].write_bytes(self.archive.read_bytes())
            return
        if endpoint.startswith("contents/eng/"):
            self.assertTrue(endpoint.endswith("?ref=" + HEAD))
            return dict(type="file", sha="7" * 40)
        if endpoint.endswith("/jobs"):
            self.assertEqual(endpoint, "actions/runs/1200/attempts/1/jobs")
            return self.jobs
        if endpoint.startswith("actions/runs/"):
            run_id = int(endpoint.split("/")[2])
            login = run_id == 1200
            mode = stable.login.MODE if login else stable.MODE
            intent = "" if login else self.case.ledger().records[-1]["binding"]["intent"]
            title = stable.oidc.run_title(mode, intent, self.case.release.batch)
            repo = dict(full_name=stable.oidc.REPO)
            return dict(id=run_id, run_attempt=1, event="workflow_dispatch", head_branch="main",
                        workflow_id=next(w["id"] for w in self.workflows if w["path"] == stable.login.WORKFLOW),
                        triggering_actor=dict(login="dusdong"),
                        path=stable.login.WORKFLOW, head_sha=HEAD, display_title=title, repository=repo,
                        head_repository=repo, actor=dict(login="dusdong"), created_at=jobs.AT, updated_at=jobs.AT,
                        status="completed" if login else "in_progress", conclusion="success" if login else None)
        return self.git.get(endpoint)

    def inspect(self, *, before=None, code=0):
        output = self.root / ("after" if before else "before")
        args = ["--work", self.case.work, "--sequence", 10, "--workflow-commit", HEAD, "--output", output,
                *self.options]
        if before:
            self.runs.append(queues.PreflightTests.run_row(self, 1200))
            args.extend(["--login-run", 1200, "--before", before, "--before-sha256", sha256(before)])
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(preflight.main(list(map(str, args))), code, out.getvalue())
        report = json.loads(out.getvalue())
        self.assertFalse(report["actionsAllowed"])
        self.assertEqual(len(self.case.ledger().records), 9)
        self.assertFalse(self.case.calls[self.start:])
        if code:
            self.assertFalse((output / "approval.json").exists())
            return report["stage"]
        self.assertEqual(report["status"], "planned" if before else "observed")
        self.assertEqual([row["draft"]["assets"] for row in report["githubChecks"]], [52, 52])
        return output / ("approval.json" if before else "report.json")

    def submit(self, code=0, *, drift=None):
        path = self.inspect(before=self.inspect())
        refs = [HEAD, self.git.target, HEAD, self.git.target, self.first["workflowCommit"]]
        self.assertEqual(self.git.refs, refs * 2 + (refs + [HEAD]) * 2 + [HEAD])
        self.git.refs.clear()
        if drift == "before":
            self.git.workflow[self.git.target] = "0" * 40

        def write(*args):
            result = self.case.write(*args)
            if drift == "after":
                self.git.workflow[self.git.target] = "0" * 40
            if drift == args[1]:
                raise TimeoutError
            return result

        with patch.object(stable, "github_write", write):
            self.case.invoke("submit", *self.options, "--approval", path, "--approval-sha256", sha256(path),
                             cli=stable.main, code=code)

            if code and self.case.calls[self.start:]:
                # 中断或响应不明时重入普通提交，原意向和已发生的写操作均不得改变。
                before = self.case.path.read_bytes(), self.case.calls.copy()
                self.case.invoke("submit", *self.options, "--approval", path, "--approval-sha256", sha256(path),
                                 cli=stable.main, code=1)
                self.assertEqual((self.case.path.read_bytes(), self.case.calls), before)

    def test_preflight_rejects_history_drift(self):
        self.git.workflow[self.first["workflowCommit"]] = NEW
        self.assertEqual(self.inspect(code=1), "draft")

    def test_preflight_rejects_execution_drift(self):
        self.git.links[HEAD] = stable.login.GITLINKS
        self.assertEqual(self.inspect(code=1), "github")

    def test_preflight_rejects_changed_main(self):
        self.git.main = "9" * 40
        self.assertEqual(self.inspect(code=1), "github")

    def test_reject_before_intent(self):
        self.submit(1, drift="before")
        self.assertFalse(self.case.calls[self.start:])
        self.assertEqual(len(self.case.ledger().records), 9)

    def test_changed_source_after_save_stops_dispatch(self):
        def remote(endpoint, **kwargs):
            if endpoint.startswith("contents/") and len(stable.load(self.case.path)["records"]) == 10:
                self.git.workflow[HEAD] = "0" * 40
            return self.github(endpoint, **kwargs)

        with patch.object(stable.oidc, "github", side_effect=remote):
            self.submit(1)
        self.assertFalse(self.case.calls[self.start:])
        row = self.case.ledger().records[9]
        self.assertNotIn("runId", row["binding"])
        self.assertFalse(row["permitAttempted"])

    def test_reject_after_dispatch(self):
        self.submit(1, drift="after")
        self.assertEqual(self.case.calls[self.start:], ["POST"])
        row = self.case.ledger().records[9]
        self.assertIn("runId", row["binding"])
        self.assertEqual(self.git.refs.count(self.git.target), 2)
        self.assertFalse(row["permitAttempted"])
        self.assertEqual(row["status"], "intent")

    def test_five_generic_titles_stop_after_dispatch(self):
        def remote(endpoint, **kwargs):
            run = self.github(endpoint, **kwargs)
            if endpoint.endswith("/attempts/1") and run["id"] != 1200:
                return run | dict(status="queued", display_title="Framework 10.6 预发布 NuGet")
            return run

        with patch.object(stable.oidc, "github", side_effect=remote), patch.object(stable.time, "sleep") as sleep:
            self.submit(1)
        self.assertEqual(sleep.call_count, 4)
        self.assertEqual(self.case.calls[self.start:], ["POST"])
        self.assertFalse(self.case.ledger().records[-1]["permitAttempted"])

    def test_log_failure_after_dispatch_stops_before_patch(self):
        initial = issuer.job_line.return_value
        def log(*args):
            if self.case.calls[self.start:]:
                raise VerificationError("托管作业日志不可读：gh 非零退出")
            return initial

        with patch.object(issuer, "job_line", side_effect=log):
            self.submit(1)
        self.assertEqual(self.case.calls[self.start:], ["POST"])
        self.assertTrue(self.case.ledger().records[-1]["permitAttempted"])

    def test_dispatch_unknown_does_not_resend(self):
        self.submit(1, drift="POST")
        self.assertEqual(self.case.calls[self.start:], ["POST"])
        row = self.case.ledger().records[-1]
        self.assertNotIn("runId", row["binding"])
        self.assertFalse(row["permitAttempted"])
        self.assertEqual(row["status"], "intent")

    def test_permit_unknown_does_not_resend(self):
        self.submit(1, drift="PATCH")
        self.assertEqual(self.case.calls[self.start:], ["POST", "PATCH"])
        row = self.case.ledger().records[-1]
        self.assertIn("runId", row["binding"])
        self.assertTrue(row["permitAttempted"])
        self.assertEqual(row["status"], "intent")

    def test_current_upload_state_regression_rejects_permit(self):
        def remote(endpoint, **kwargs):
            run = self.github(endpoint, **kwargs)
            if endpoint.startswith("actions/runs/") and endpoint.count("/") == 2 and run["id"] != 1200:
                return run | dict(status="queued")
            return run
        with patch.object(stable.oidc, "github", side_effect=remote):
            self.submit(1)
        self.assertEqual(self.case.calls[self.start:], ["POST"])
        self.assertFalse(self.case.ledger().records[-1]["permitAttempted"])

    def runner(self, *, drift=None):
        self.submit()
        self.assertEqual(self.case.calls[self.start:], ["POST", "PATCH"])
        self.assertEqual(self.git.refs.count(self.git.target), 2)
        self.git.refs.clear()
        binding = self.case.ledger().records[9]["binding"]
        path = self.root / "event.json"
        path.write_bytes(stable.encoded(dict(inputs=stable.hosted.event_inputs(binding) | dict(mode=stable.MODE))))
        os.environ.update(GITHUB_REPOSITORY=stable.oidc.REPO, GITHUB_REF="refs/heads/main", GITHUB_RUN_ATTEMPT="1",
            GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_JOB=stable.MODE, GITHUB_RUN_ID=binding["runId"],
            GITHUB_EVENT_PATH=str(path), GITHUB_WORKFLOW_REF=f"{stable.oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main",
            GITHUB_SHA=HEAD, GITHUB_WORKFLOW_SHA=HEAD, RUNNER_TEMP=str(self.root))

        cleared = self.root / stable.MODE / "write-cleared.json"

        def remote(endpoint, **kwargs):
            if drift == "push" and cleared.exists():
                self.git.workflow[self.git.target] = "0" * 40
            return self.github(endpoint, **kwargs)

        self.enterContext(patch.object(stable.oidc, "github", side_effect=remote))

        def exchange():
            if drift == "check-write":
                self.git.workflow[self.git.target] = "0" * 40
            return "offline", "2099-01-01T00:00:00.0000000Z"

        with patch.object(issuer, "exchange", side_effect=exchange) as login, redirect_stdout(StringIO()), \
                patch.object(stable.oidc, "push_archive", return_value=0) as push:
            self.assertEqual(stable.main(["prepare"]), 0)
            self.assertEqual(issuer.hosted(), int(bool(drift)))
            login.assert_called_once()
            if drift:
                push.assert_not_called()
                self.assertEqual(cleared.exists(), drift == "push")
            else:
                push.assert_called_once_with(self.root / stable.MODE / self.archive.name, binding["uploadSha256"],
                                             binding=binding, once=True, api_key="offline")
            self.assertEqual(self.git.refs.count(self.git.target), 3 if drift == "check-write" else 4)

    def test_prepare_exchange_recheck_and_push(self):
        self.runner()

    def test_drift_after_exchange_stops_before_push(self):
        self.runner(drift="check-write")

    def test_drift_after_clearance_stops_before_push(self):
        self.runner(drift="push")
