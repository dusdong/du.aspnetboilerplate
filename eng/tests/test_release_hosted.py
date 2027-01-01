"""不接触凭据、网络或正式目录。从工作流输入跑到 CLI 进程替身，再查首次作业。"""

from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile
import unittest
from unittest.mock import Mock, patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import release_hosted as channel
    import release_main_hosted as trusted
    import release_main_progress as main_progress
    import test_release_publish as samples
    from release_hosted import stable, issuer, oidc, workflow, utc, VerificationError
    from test_106_continue import steps
    import release_consumption
    import release_scope
    import release_hosted_batch as hosted
    import release_hosted_events as events
finally:
    del sys.path[:2]


HEAD, INTENT = "f" * 40, "a" * 32
START, END = "2026-12-30T00:00:00Z", "2026-12-30T01:30:00Z"
TERM = "2026-12-30T01:00:00.0000000Z"
ACCOUNT = channel.account
DOWNLOAD_ASSET = oidc.download_asset
CHECK_MAIN = stable.login.check_main


class HostedFixture(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.work = self.root / "item"
        self.work.mkdir()
        self.enterContext(patch.dict(os.environ, {"PATH": os.environ["PATH"]}, clear=True))
        self.enterContext(patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")))
        self.enterContext(patch.object(subprocess, "run", side_effect=self.process))
        self.enterContext(patch.object(subprocess, "check_output", return_value=HEAD))
        self.enterContext(patch.object(issuer, "now", return_value=utc(START)))
        self.enterContext(patch.object(issuer, "clock", return_value=utc(END)))
        self.enterContext(patch.object(issuer, "exchange", return_value=("offline", TERM)))
        self.enterContext(patch.object(issuer, "job_line", side_effect=self.line))
        self.enterContext(patch.object(channel.preflight, "checkout"))
        self.enterContext(patch.object(channel, "account"))
        self.enterContext(patch.object(stable.login, "check_main"))
        self.enterContext(patch.object(oidc, "github", side_effect=self.github))
        for method in ("check_file", "release_tag", "gate"):
            self.enterContext(patch.object(channel.ScopeRelease, method))
        self.enterContext(patch.object(oidc, "download_asset"))
        self.enterContext(patch.object(oidc, "check_archive", side_effect=lambda path, digest, b: b["packageVersion"]))
        self.items = [dict(sourceRole="reuse", referenceSequence=None, packageId="Du.AutoMapper",
                           version="14.0.2", sha256="0" * 64, kind="main", prerequisites={})]
        self.channel = channel.Hosted(HEAD, "22", self.items, END, self.root)
        self.assets = {}
        for name, row in self.channel.release.items.items():
            package = self.channel.release.packages[row["packageId"]]
            self.items.append(dict(sourceRole="final", sequence=row["sequence"], referenceSequence=row["sequence"],
                packageId=row["packageId"], version=row["version"], path=row["path"], sha256=row["sha256"],
                bytes=row["bytes"], kind="main" if row["kind"] == "nupkg" else "symbols",
                prerequisites=row["dependencies"], manifestSha256=stable.MANIFEST_SHA,
                baseCommit=package["baseCommit"], repository=package["repository"], asset=package["pdb"]))
            if row["sequence"] in (13, 14):
                self.items[-1].update(sourceRole="revision", revisionKey="otel-" + self.items[-1]["kind"],
                                     parentSha256=row["sha256"], sha256="e" * 64)
            self.assets[name] = dict(id=row["sequence"], state="uploaded", name=name, size=row["bytes"],
                                     digest="sha256:" + row["sha256"])
        self.writes, self.pushes, self.logs = [], [], {}
        self.n = 11
        self.guard = Mock()
        self.lost = False
        self.waiting = []

    def process(self, cmd, **kwargs):
        if cmd == ["dotnet", "--version"]:
            return subprocess.CompletedProcess(cmd, 0, oidc.SDK)
        self.assertEqual(cmd[:3], ["dotnet", "nuget", "push"])
        self.assertNotIn("GH_TOKEN", kwargs["env"])
        self.pushes.append(cmd)
        suffix = "symbolpackage" if cmd[3].endswith(".snupkg") else "package"
        url = "https://www.nuget.org/api/v2/" + suffix
        return subprocess.CompletedProcess(cmd, 0, f"PUT {url}\n201 {url} 1ms")

    def line(self, job, prefix):
        line, = [s for s in self.logs[job].splitlines() if s.startswith(prefix)]
        return (START + " " + line).encode()

    def runner(self, inputs, number):
        folder = self.root / number
        folder.mkdir()
        event = folder / "event.json"
        event.write_bytes(stable.encoded(dict(inputs=inputs)))
        env = dict(GITHUB_JOB=inputs["mode"], GITHUB_REPOSITORY=oidc.REPO, GITHUB_REF="refs/heads/main",
                   GITHUB_ACTOR=oidc.OWNER, GITHUB_TRIGGERING_ACTOR=oidc.OWNER,
                   GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_RUN_ATTEMPT="1", GITHUB_RUN_ID=number,
                   GITHUB_WORKFLOW_REF=f"{oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main",
                   GITHUB_SHA=HEAD, GITHUB_WORKFLOW_SHA=HEAD, GITHUB_EVENT_PATH=str(event),
                   RUNNER_TEMP=str(folder), GITHUB_OUTPUT=str(folder / "output"))
        with patch.dict(os.environ, env), redirect_stdout(StringIO()) as log:
            if inputs["mode"] == stable.MODE:
                self.assertEqual(stable.main(["prepare"]), 0)
                self.assertEqual((folder / "output").read_text(), "exchange=issuer\n")
            self.assertEqual(issuer.hosted(), 0, log.getvalue())
        self.logs[number + "0"] = log.getvalue()

    def github(self, endpoint, *, method="GET", data=None, **kwargs):
        if method != "GET":
            self.writes.append(method)
            if method == "POST":
                self.assertEqual(endpoint, workflow.DISPATCH_PATH)
                if data["inputs"]["mode"] == stable.login.MODE:
                    self.n = 11 + 2 * len(self.pushes)
                    issuer.now.return_value = utc(START)
                    self.runner(data["inputs"], str(self.n))
                    return dict(workflow_run_id=self.n)
                self.upload = data["inputs"]
                if self.lost == "dispatch":
                    raise VerificationError("模拟派发响应丢失")
                return dict(workflow_run_id=self.n + 1)
            self.assertEqual(method, "PATCH")
            number = int(endpoint.split("/")[-1])
            asset = self.assets[Path(self.items[number]["path"]).name]
            asset.update(data)
            self.runner(self.upload, str(self.n + 1))
            if self.lost:
                raise VerificationError("模拟放行响应丢失")
            return asset
        if endpoint == "actions/workflows/" + workflow.WORKFLOW:
            return dict(id=88, path=stable.login.WORKFLOW, state="active")
        if endpoint == "environments/" + workflow.ENVIRONMENT:
            return dict(name=workflow.ENVIRONMENT, protection_rules=[dict(type="required_reviewers")],
                        deployment_branch_policy=None)
        if endpoint.startswith("actions/workflows/"):
            return dict(total_count=1, workflow_runs=[self.github(f"actions/runs/{self.n + 1}")])
        if endpoint.startswith("actions/runs?"):
            runs = self.waiting if "status=waiting" in endpoint else []
            return dict(total_count=len(runs), workflow_runs=runs)
        if endpoint.startswith("releases/"):
            if "assets" in endpoint:
                return list(self.assets.values())
            return dict(id=22, prerelease=False, target_commitish=stable.ISSUER_TAG[3], tag_name="v10.6.0",
                        assets=[], draft=True)
        self.assertTrue(endpoint.startswith("actions/runs/"))
        number = int(endpoint.split("/")[2])
        mode = stable.login.MODE if number == self.n else stable.MODE
        if endpoint.endswith("/jobs"):
            names, skipped = steps(mode)
            job_steps = [dict(name=k, conclusion="skipped" if k in skipped else "success",
                              status="completed", started_at=START, completed_at=START) for k in names]
            jobs = [dict(steps=job_steps if k == mode else [], name=k, head_sha=HEAD, run_id=number,
                         status="completed", conclusion="success" if k == mode else "skipped",
                         id=number * 10 if k == mode else i)
                    for i, k in enumerate((stable.MODE, stable.login.MODE, oidc.JOB), 1)]
            return dict(total_count=3, jobs=jobs)
        owner, repo = dict(login=oidc.OWNER), dict(full_name=oidc.REPO)
        done = str(number) + "0" in self.logs
        return dict(id=number, actor=owner, triggering_actor=owner, repository=repo, head_repository=repo,
                    status="completed" if done else "in_progress", conclusion="success" if done else None,
                    run_attempt=1, head_branch="main", head_sha=HEAD, path=stable.login.WORKFLOW,
                    display_title=oidc.run_title(mode, "" if number == self.n else self.upload["intent"], self.channel.release.batch),
                    created_at=START, updated_at=START, workflow_id=88, event="workflow_dispatch")

    def send(self, n):
        self.channel.preflight(self.items[n], self.root / uuid4().hex)
        return self.channel.send(self.items[n], INTENT, self.work, self.guard)



class HostedTests(HostedFixture):
    def test_original_symbol_lost_patch_and_closed_readback(self):
        self.channel = channel.Hosted(HEAD, "22", self.items, END, self.root, mailkit_sha256="b"*64)
        self.lost = True
        with self.assertRaisesRegex(VerificationError, "模拟放行"):
            self.send(12)
        symbol = self.items[12]
        self.assertEqual(self.channel.inspect(symbol, INTENT, self.work)["status"], "accepted")
        self.assertFalse(self.channel.closed(symbol, INTENT, self.work))
        issuer.now.return_value = utc(END)
        self.assertTrue(self.channel.closed(symbol, INTENT, self.work))
        with patch.object(stable, "write_durable_json", side_effect=AssertionError("不得覆盖原件")):
            self.assertEqual(self.channel.inspect(symbol, INTENT, self.work)["status"], "accepted")
            self.assertTrue(self.channel.closed(symbol, INTENT, self.work))
        self.logs["120"] = self.logs["120"].replace('"status":201', '"status":409')
        with self.assertRaises(VerificationError):
            self.channel.inspect(symbol, INTENT, self.work)
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"])

    def test_ordinary_cannot_use_single_upload(self):
        for n in range(15, 53):
            with self.subTest(n=n), self.assertRaisesRegex(VerificationError, "范围预检"):
                self.send(n)
            with self.assertRaisesRegex(VerificationError, "单件登录"):
                channel.scope_input("/".join((channel.SCOPE, END, INTENT, Path(self.items[n]["path"]).name)))
            with self.assertRaisesRegex(VerificationError, "单件登录"):
                self.channel.send(self.items[n], INTENT, self.work, self.guard)
        issuer.exchange.assert_not_called()
        self.assertEqual(self.writes, [])

    def test_absent_requires_all_relevant_404s(self):
        for n in (15, 16):
            for status in (404, 429):
                with patch.object(channel, "observation", side_effect=[dict(httpStatus=404), dict(httpStatus=status)]), \
                     patch.object(self.channel.release, "readback", return_value={
                         "status": "pending", "symbols": {"observations": [{"httpStatus": status}]}}):
                    result = self.channel.verify(self.items[n], self.root / f"test-{n}-{status}")
                    self.assertEqual(result["status"], "absent" if status == 404 else "failed")
        self.assertFalse(self.writes)

    def test_public_main_consumption_and_symbol_sources(self):
        raw = stable.encoded(dict(inputs=dict(external={})))
        (self.root / "manifest.json").write_bytes(raw)
        pin = channel.digest(raw)
        for item in self.items[1:]:
            item["manifestSha256"] = pin

        def capture(book, args, binding, folder):
            for dep in binding["prerequisites"] + [binding["subject"]["packageId"]]:
                name = dep + "." + self.channel.release.packages[dep]["version"]
                (folder / name).mkdir(parents=True)
                (folder / name / (name + ".nupkg")).write_bytes(dep.encode())
            if args.sequence == 16:
                path = folder / "inspection" / name / "source.log"
                path.parent.mkdir(parents=True)
                path.write_bytes(stable.encoded(dict(documents=[dict(name="test.cs", generated=False, hash=pin)],
                                                    sourceLink=dict(documents={"test.cs": "offline"}))))
            return raw

        with patch.object(stable, "MANIFEST_SHA", pin), patch.object(self.channel, "probe", return_value="visible"), \
             patch.object(channel.evidence, "capture", side_effect=capture), \
             patch.object(release_consumption, "consume", return_value=dict(status="verified")) as consume, \
             patch.object(channel.report, "fetch_sources", return_value=dict(documents=1)) as sources:
            main = self.channel.verify(self.items[15], self.root / "main")
            self.assertEqual(main["consumer"]["status"], "verified")
            self.assertEqual(set(consume.call_args.args[3]), {"Du.Abp.RedisCache", "Du.Abp"})
            symbol = self.channel.verify(self.items[16], self.root / "symbol")
            self.assertEqual(symbol["symbols"]["source"]["documents"], 1)
            self.assertEqual(sources.call_args.args[1][0]["document"], "test.cs")
            consume.assert_called_once()
            consume.side_effect = release_consumption.IndexPending("自身包还原索引暂不可见")
            pending = self.channel.verify(self.items[15], self.root / "waiting")
            self.assertEqual((pending["status"], pending["reason"]), ("pending", "restore-index"))
            consume.side_effect = VerificationError("调用失败")
            with self.assertRaisesRegex(VerificationError, "调用失败"):
                self.channel.verify(self.items[15], self.root / "failed")
            consume.side_effect = None
            consume.return_value = dict(status="isolated")
            with self.assertRaisesRegex(VerificationError, "消费未通过"):
                self.channel.verify(self.items[15], self.root / "isolated")
        self.assertFalse(self.writes)

    def test_attempt_created_after_run(self):
        self.logs["110"] = ""
        current = self.github("actions/runs/11") | dict(run_started_at=START, updated_at="2026-12-30T00:00:19Z")
        first = current | dict(created_at="2026-12-30T00:00:01Z", updated_at="2026-12-30T00:00:18Z")

        def checked(**changes):
            return issuer.checked_run(first, current | changes, "11", HEAD, current["display_title"])

        self.assertEqual(checked()["created_at"], first["created_at"])
        self.assertEqual(checked()["updated_at"], first["updated_at"])
        for change in (dict(run_started_at=None), dict(run_started_at=END), dict(created_at=END),
                       dict(updated_at=START), dict(run_attempt=2), dict(display_title="wrong")):
            with self.assertRaises(VerificationError):
                checked(**change)

    def test_recover_login_only_once(self):
        pin, old = "b" * 64, "d" * 40
        item, main = self.items[12], self.items[11]
        main["prior"] = dict(state="verified", sha256=main["sha256"], signedMainSha256=pin, closureSha256="a"*64)
        self.channel = channel.Hosted(HEAD, "22", self.items, END, self.root, mailkit_sha256=pin)
        audit = dict(materialsVerified=True, differences=[], items=self.items, sources=dict(executionCommit=HEAD),
                     manifestSha256=stable.MANIFEST_SHA, revisionManifestSha256="1" * 64)
        ordinary = release_scope.request(audit, 12, 12, "22", END, isolated=False)
        prior = ordinary | dict(workflowCommit=old)
        plan = release_scope.request(audit, 12, 12, "22", END, isolated=False, recover_login="77")
        for first, isolated in ((15, False), (12, True)):
            with self.assertRaises(release_scope.Blocked):
                release_scope.request(audit, first, first, "22", END, isolated=isolated, recover_login="77")
        folder = release_scope.location(self.work, item)
        hosted = folder / "hosted"
        hosted.mkdir(parents=True)
        binding = dict(key=release_scope.identity(item), sha256=item["sha256"], intent=INTENT,
                       approval=prior, isolated=False)
        release_scope.record(folder, "intent", binding, dict(status="intent"))
        archive = "/".join((channel.SCOPE, END, INTENT, Path(item["path"]).name, pin))
        original = stable.encoded(dict(mode=stable.login.MODE, archive=archive, workflow_commit=old))
        (hosted / "login.json").write_bytes(original)
        old_intent = (folder / "intent.json").read_bytes()
        fetch = issuer.fetch
        rows = [dict(id=77)]

        def github(endpoint, **kwargs):
            if "head_sha=" + old in endpoint:
                return dict(total_count=len(rows), workflow_runs=rows)
            return self.github(endpoint, **kwargs)

        def evidence(release, bound, role):
            if bound["workflowCommit"] == old:
                self.assertEqual((bound["loginRun"], bound["intent"], role), ("77", INTENT, "login"))
                return dict(event=dict(expires=TERM))
            return fetch(release, bound, role)

        def verify(item, work):
            issuer.now.return_value = utc("2026-12-30T01:10:00Z")
            return dict(status="verified" if self.pushes else "absent")

        def execute(request):
            return release_scope.execute(audit, self.work, self.channel, request, request, lambda: None)

        oidc.github.side_effect = github
        with patch.object(issuer, "fetch", side_effect=evidence), patch.object(self.channel, "verify", side_effect=verify), \
                patch.object(release_scope, "datetime", wraps=channel.datetime) as clock:
            clock.now.return_value = utc(START)
            with self.assertRaisesRegex(VerificationError, "未取得上传绑定"):
                execute(ordinary)
            with self.assertRaisesRegex(VerificationError, "届期"):
                execute(plan)
            issuer.now.return_value = utc(END)
            rows.append(dict(id=78))
            with self.assertRaisesRegex(VerificationError, "其他派发"):
                execute(plan)
            rows.pop()
            (hosted / "dispatch.json").touch()
            with self.assertRaisesRegex(VerificationError, "已有派发"):
                execute(plan)
            (hosted / "dispatch.json").unlink()
            self.assertFalse(self.writes)
            issuer.now.return_value = utc("2026-12-30T01:10:00Z")
            issuer.clock.return_value = utc("2026-12-30T01:05:00Z")
            self.assertTrue(execute(plan)["completed"])
            self.assertEqual(execute(ordinary)["cost"]["dispatchAttempts"], 0)
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"])
        self.assertEqual(len(self.pushes), 1)
        self.assertEqual((hosted / "login.json").read_bytes(), original)
        self.assertEqual((folder / "intent.json").read_bytes(), old_intent)
        self.assertEqual(stable.load(hosted / "recovery.json")["approval"], plan)
        self.assertEqual(stable.load(hosted / "binding.json")["intent"], INTENT)

    def test_mailkit_only_bound_symbol(self):
        pin = "b" * 64
        self.channel = channel.Hosted(HEAD, "22", self.items, END, self.root, mailkit_sha256=pin)
        issuer.exchange.side_effect = [("offline-login", TERM), ("offline-upload", "2026-12-30T00:30:00.0000000Z")]
        with patch.object(release_consumption, "consume", side_effect=AssertionError("禁止重跑主包消费")):
            result = self.send(12)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(channel.scope_input(self.upload["archive"])["mailkitSha256"], pin)
        self.assertEqual(result["credentialUntil"], issuer.expiry(TERM).isoformat())
        issuer.now.return_value = utc("2026-12-30T00:45:00Z")
        self.assertFalse(self.channel.closed(self.items[12], INTENT, self.work))
        issuer.clock.assert_not_called()
        issuer.now.return_value = utc(END)
        self.assertTrue(self.channel.closed(self.items[12], INTENT, self.work))
        issuer.clock.assert_called_once()
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"])
        self.assertEqual(len(self.pushes), 1)
        self.assertTrue(self.pushes[0][3].endswith("Du.Abp.MailKit.0.2.0.snupkg"))
        self.assertEqual(self.channel.release.packages[channel.MAILKIT]["signedSha256"], pin)
        with patch.object(stable.public, "Dotnet"), patch.object(stable.public, "verify_main") as verify:
            self.channel.release.verify_public(channel.MAILKIT, self.root / "signed")
            self.assertEqual(verify.call_args.kwargs["signed_sha"], pin)
        other = channel.Hosted(HEAD, "22", self.items, END, self.root, mailkit_sha256="c" * 64)
        with self.assertRaisesRegex(VerificationError, "原意向"):
            other.inspect(self.items[12], INTENT, self.work)
        with self.assertRaises(VerificationError):
            self.channel.row(self.items[11])
        self.assertTrue(self.upload["archive"].startswith(channel.SCOPE + "/"))

    def test_survey_no_permission_no_query(self):
        channel.account.side_effect = AssertionError("禁止外查")
        with self.assertRaisesRegex(VerificationError, "许可"):
            self.channel.survey(self.items[15:17], self.root / "unapproved")
        oidc.github.assert_not_called()
        self.assertFalse((self.root / "unapproved").exists())

    def test_read_only_survey(self):
        user = '{"id":3461709,"login":"dusdong"}'
        repo = ('{"id":1469580541,"full_name":"dusdong/du.aspnetboilerplate","owner":{"id":3461709},'
                '"default_branch":"main","permissions":{"push":true}}')
        channel.account.side_effect = ACCOUNT
        self.waiting = [dict(path=stable.login.WORKFLOW, id=85)]
        with patch.object(channel.preflight, "command", side_effect=["", user, repo]), \
             patch.object(channel, "observation", return_value=dict(httpStatus=404)), \
             patch.object(self.channel.release, "readback", return_value=dict(
                 status="pending", main=dict(observations=[dict(httpStatus=404)]))):
            result = self.channel.survey(self.items[15:17], self.root / "survey", authorized=True)
        self.assertTrue(result["environment"]["manualApproval"])
        self.assertFalse(result["actionsAllowed"])
        self.assertEqual([i["status"] for i in result["items"]], ["absent", "pending"])
        self.assertEqual(result["draft"], dict(id="22", count=52))
        self.assertEqual(result["queues"], [dict(status="waiting", path=stable.login.WORKFLOW, runId="85")])
        with self.assertRaisesRegex(VerificationError, "在途发布"):
            channel.idle()
        self.assertEqual(result["workflow"], "active")
        self.assertFalse(self.writes)
        self.assertIsNone(self.channel.prepared)
        issuer.exchange.assert_not_called()

    def test_otel_survey_uses_only_revision(self):
        package = dict(self.channel.release.packages["Du.Abp.OpenTelemetry"])
        for n, kind in ((13, "nupkg"), (14, "snupkg")):
            item = self.items[n]
            path = self.root / item["path"]
            path.parent.mkdir()
            with ZipFile(path, "w") as archive:
                archive.writestr("revision", kind)
            item["sha256"] = channel.sha256(path)
            package[kind] = dict(path=item["path"], sha256=item["sha256"])
        raw = stable.encoded(dict(packages={item["packageId"]: package}))
        (self.root / "manifest.json").write_bytes(raw)
        item["manifestSha256"] = channel.digest(raw)
        self.channel.revision = self.root
        channel.account.return_value = {}
        with patch.object(channel.readiness, "REVISION_SHA", item["manifestSha256"]), \
             patch.object(channel, "observation", return_value=dict(httpStatus=404)) as get, \
             patch.object(stable.Release, "readback", autospec=True, return_value=dict(status="pending",
                          symbols=dict(observations=[dict(httpStatus=404)]))) as read:
            result = self.channel.survey([item], self.root / "survey", authorized=True)
            self.assertEqual(result["items"][0]["status"], "absent")
            reader, row, _ = read.call_args.args
            self.assertEqual(reader.identity["manifestSha256"], item["manifestSha256"])
            self.assertEqual(row["sha256"], item["sha256"])
            self.assertNotEqual(reader.packages[item["packageId"]]["members"],
                                self.channel.release.packages[item["packageId"]]["members"])
            get.return_value = dict(httpStatus=200, sha256=item["parentSha256"])
            result = self.channel.survey([item], self.root / "wrong", authorized=True)
            self.assertEqual(result["items"][0]["status"], "failed")
            get.return_value["sha256"] = item["sha256"]
            key = item["packageId"] + "." + item["version"]

            def capture(book, args, binding, root):
                self.assertEqual(args.revision, self.root)
                self.assertEqual(binding["subject"]["manifestSha256"], item["manifestSha256"])
                (root / key).mkdir(parents=True)
                if root.parents[1].name == "pending":
                    (root / key / "symbol-service.json").write_bytes(stable.encoded([dict(httpStatus=404)]))
                    raise VerificationError("服务 PDB 延迟")
                (root / key / (key + ".nupkg")).write_bytes(b"signed")
                path = root / "inspection" / key / "source.log"
                path.parent.mkdir(parents=True)
                path.write_bytes(stable.encoded(dict(documents=[dict(name="test.cs", generated=False, hash="f" * 64)],
                                                    sourceLink=dict(documents={"test.cs": "offline"}))))
                return raw

            remote = dict(remoteSha256="d" * 64, documents=1)
            with patch.object(channel.evidence, "capture", side_effect=capture), \
                 patch.object(channel.report, "fetch_sources", return_value=remote):
                pending = self.channel.survey([item], self.root / "pending", authorized=True)["items"][0]
                self.assertEqual((pending["status"], pending["reason"]), ("pending", "public-index"))
                proof = self.channel.survey([item], self.root / "verified", authorized=True)["items"][0]
            self.assertEqual(proof["status"], "verified")
            self.assertEqual(proof["main"]["downloadSha256"], channel.digest(b"signed"))
            self.assertEqual(proof["symbols"], dict(source=remote, archiveSha256=item["sha256"],
                                                    pdbSha256=item["asset"]["sha256"]))
            self.assertEqual(proof["observationSha256"], channel.digest(raw))
            with self.assertRaises(VerificationError):
                self.channel.preflight(item, self.root / "invalid")
        self.assertFalse(self.writes)


class BatchTests(HostedFixture):
    def setUp(self):
        super().setUp()
        for n in (0, 1, 7):
            self.items[n]["prior"] = dict(state="reuse", sha256=self.items[n]["sha256"])
        self.audit = dict(materialsVerified=True, differences=[], items=self.items,
                          sources=dict(executionCommit=HEAD, productionCommit=self.channel.release.frozen_main),
                          manifestSha256=stable.MANIFEST_SHA, revisionManifestSha256=hosted.readiness.REVISION_SHA)
        self.clock = self.enterContext(patch.object(release_scope, "datetime", wraps=channel.datetime))
        self.clock.now.return_value = utc(START)
        self.enterContext(patch.object(channel.preflight, "command", return_value=HEAD))
        self.enterContext(patch.object(issuer, "local_log", side_effect=lambda job: self.logs[job]))
        self.enterContext(patch.object(hosted, "vacant", return_value=True))
        self.enterContext(patch.object(hosted, "extract_dll"))
        self.enterContext(patch.object(hosted, "check_payload"))
        self.enterContext(patch.object(hosted, "sha256", side_effect=lambda path: self.channel.release.item(path.name)["sha256"]))
        stable.login.check_main.side_effect = CHECK_MAIN
        oidc.download_asset.side_effect = DOWNLOAD_ASSET
        self.enterContext(patch.object(oidc, "sha256", side_effect=hosted.sha256.side_effect))
        self.enterContext(patch.object(hosted.Dependencies, "fetch", autospec=True, side_effect=self.fetch))
        self.enterContext(patch.object(hosted.Dependencies, "pins", autospec=True,
                                      side_effect=lambda _, i: dict.fromkeys(i["prerequisites"], "b"*64)))
        self.enterContext(patch.object(self.channel, "verify_batch", return_value=dict(status="verified")))
        self.enterContext(patch.object(hosted.time, "sleep", side_effect=AssertionError("不应逐件等待")))
        self.failed_push, self.slow, self.revoked, self.conclusions = None, None, False, {}
        self.until = END

    def fetch(self, deps, name, check):
        check()
        if self.slow == name:
            self.slow = None
            return
        deps.available[name.lower()] = self.channel.release.packages[name]["version"]
        deps.mains[name] = (None, "b"*64)

    def process(self, cmd, **kwargs):
        result = super().process(cmd, **kwargs)
        if cmd[:3] == ["dotnet", "nuget", "push"]:
            if self.failed_push and self.failed_push[0] == len(self.pushes):
                if self.failed_push[1] == "timeout":
                    raise subprocess.TimeoutExpired(cmd, timeout=1)
                result.returncode = 1
                result.stdout = result.stdout.replace("201 ", str(self.failed_push[1]) + " ")
        return result

    def runner(self, inputs, number):
        folder = self.root / number
        folder.mkdir()
        event = folder / "event.json"
        event.write_bytes(stable.encoded(dict(inputs=inputs)))
        env = dict(GITHUB_JOB=hosted.MODE, GITHUB_REPOSITORY=oidc.REPO, GITHUB_REF="refs/heads/main",
                   GITHUB_ACTOR=oidc.OWNER, GITHUB_TRIGGERING_ACTOR=oidc.OWNER,
                   GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_RUN_ATTEMPT="1", GITHUB_RUN_ID=number,
                   GITHUB_WORKFLOW_REF=f"{oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main",
                   GITHUB_SHA=HEAD, GITHUB_WORKFLOW_SHA=HEAD, GITHUB_EVENT_PATH=str(event),
                   RUNNER_TEMP=str(folder), ACTIONS_ID_TOKEN_REQUEST_TOKEN="offline")
        with patch.dict(os.environ, env), redirect_stdout(StringIO()) as log:
            try:
                hosted.Runner(os.environ).run()
            except VerificationError as error:
                self.error = str(error)
                self.conclusions[number] = "failure"
            else:
                self.conclusions[number] = "success"
        self.logs[number + "0"] = b"".join((START + " " + line + "\n").encode() for line in log.getvalue().splitlines())

    def github(self, endpoint, *, method="GET", data=None, **kwargs):
        if endpoint == "git/ref/heads/main":
            return dict(object=dict(type="commit", sha=HEAD))
        if endpoint == "git/commits/" + HEAD:
            return dict(sha=HEAD, tree=dict(sha="2"*40))
        if endpoint == "git/trees/" + "2"*40:
            return dict(sha="2"*40, truncated=False, tree=[
                dict(path=k, mode="160000", type="commit", sha=v)
                for k, v in stable.login.EXECUTION_GITLINKS.items()])
        if kwargs.get("download"):
            self.assertEqual(endpoint, "releases/assets/" + str(self.assets[kwargs["download"].name]["id"]))
            return
        if endpoint == "collaborators/" + oidc.OWNER + "/permission":
            return dict(user=dict(login=oidc.OWNER), permission="read" if self.revoked else "write")
        if method == "POST":
            self.n += 1
        result = super().github(endpoint, method=method, data=data, **kwargs)
        if not endpoint.startswith("actions/runs/"):
            return result
        number = endpoint.split("/")[2]
        if endpoint.endswith("/jobs"):
            jobs = result["jobs"]
            for row in jobs:
                if row["name"] == stable.MODE:
                    row.update(name=hosted.MODE, conclusion=self.conclusions[number], steps=[
                        dict(name=name, status="completed", started_at=START, completed_at=START,
                             conclusion=self.conclusions[number] if name == events.STEP else "success")
                        for name in [*stable.PUSH_STEPS[:2], events.STEP]])
            jobs.append(dict(name=stable.MODE, id=4, head_sha=HEAD, run_id=int(number), status="completed",
                             conclusion="skipped", steps=[]))
            result["total_count"] = 4
        else:
            result["display_title"] = oidc.run_title(hosted.MODE, self.upload["intent"], self.channel.release.batch)
            result["conclusion"] = self.conclusions.get(number)
        return result

    def execute(self, last=16, first=15):
        plan = release_scope.request(self.audit, first, last, "22", self.until, isolated=False, root=self.work)
        return release_scope.execute(self.audit, self.work, self.channel, plan, plan.copy(), self.guard)

    def folder(self, n=15):
        return release_scope.location(self.work, self.items[n])

    def test_cold_per_item_reads(self):
        self.execute(52)
        binding = stable.load(self.folder() / "hosted/binding.json")
        # 单独重放逐件读，不含控制端、初始化、等待和交换。原轨迹为每件 18 次。
        self.logs.clear()
        self.conclusions.clear()
        for size, total in ((0, 0), (1, 17), (38, 572)):
            runner = object.__new__(hosted.Runner)
            runner.binding, runner.inputs, runner.head = binding, binding["inputs"], HEAD
            runner.release = self.channel.release
            runner.group = hosted.selection(runner.release, runner.inputs)
            runner.rows = hosted.frozen(runner.release, runner.group["positions"])
            oidc.github.reset_mock()
            for row in runner.rows[:size]:
                runner.active()
                name = row["fileName"]
                oidc.download_asset(self.root, name, self.assets[name], runner.release.batch)
                runner.gate()
            calls = Counter(c.args[0].partition("?")[0] for c in oidc.github.call_args_list)
            self.assertEqual(calls.total(), total)
            self.assertEqual(total, 18 * size - size - 2 * max(0, size - 1))
            for key in ("git/ref/heads/main", "releases/22", "releases/22/assets",
                        "collaborators/" + oidc.OWNER + "/permission"):
                self.assertEqual(calls[key], size)
            self.assertEqual(calls["actions/runs"], len(issuer.ACTIVE) * size)
            self.assertEqual(calls["actions/runs/" + binding["runId"]], 2 * size)
            for key in ("git/commits/" + HEAD, "git/trees/" + "2"*40):
                self.assertEqual(calls[key], int(bool(size)))
        with patch.dict(stable.login.EXECUTION_GITLINKS, {"unexpected": HEAD}), \
                self.assertRaisesRegex(VerificationError, "gitlink"):
            runner.gate()

    def drift(self, endpoint, change, reason):
        def observe(path, **kwargs):
            result = self.github(path, **kwargs)
            if len(self.pushes) == 1 and not self.logs and path.startswith(endpoint):
                result = change(result)
            return result

        oidc.github.side_effect = observe
        with self.assertRaisesRegex(release_scope.Blocked, "另批恢复"):
            self.execute()
        self.assertIn(reason, self.error)
        self.assertEqual(len(self.pushes), 1)
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["verified", "not-started"])

    def test_main_moves_after_first(self):
        self.drift("git/ref/heads/main", lambda _: dict(object=dict(type="commit", sha="0"*40)), "main")

    def test_draft_changes_after_first(self):
        self.drift("releases/22", lambda r: r | dict(prerelease=True), "草稿目标")

    def test_asset_changes_after_first(self):
        self.drift("releases/22/assets", lambda rows: [*rows[:-1], rows[-1] | dict(size=1)], "附件长度")

    def test_permit_changes_after_first(self):
        self.drift("releases/22/assets", lambda rows: [r | dict(label=None) for r in rows], "唯一范围放行")

    def test_queue_changes_after_first(self):
        self.drift("actions/runs?", lambda _: dict(total_count=1, workflow_runs=[
            dict(id=99, path=hosted.WORKFLOW)]), "在途")

    def test_permission_changes_after_first(self):
        self.drift("collaborators/", lambda r: r | dict(permission="read"), "权限")

    def test_expiry_after_first(self):
        def expire(row):
            issuer.now.return_value = utc(END)
            return row

        # 托管端超时后恢复控制端时钟，仍可只读查证首件。
        original = self.runner

        def runner(*args):
            original(*args)
            issuer.now.return_value = utc(START)

        self.runner = runner
        self.drift("git/ref/heads/main", expire, "过期")

    def test_occupied_after_first(self):
        hosted.vacant.side_effect = [True, True, True, False]
        self.drift("unused", lambda row: row, "目标已占用")
        self.assertEqual([c.args[0]["sequence"] for c in hosted.vacant.call_args_list], [15, 16, 15, 16])

    def test_only_terminal_cleanup_alias_preserves_receipts(self):
        self.lost = True
        with self.assertRaisesRegex(VerificationError, "模拟放行"):
            self.execute()
        work = self.folder() / "hosted"
        binding = stable.load(work / "binding.json")
        group = stable.load(self.folder() / "intent.json")["binding"]["batch"]
        number = binding["runId"]
        run = self.github("actions/runs/" + number)
        jobs = self.github("actions/runs/" + number + "/attempts/1/jobs")
        body, = self.logs.values()
        job = jobs["jobs"][0]
        cleanup = dict(name="Complete job", status="completed", conclusion="success",
                       started_at=START, completed_at=START)
        job["steps"].append(cleanup)
        original = job["steps"][:]
        results = []
        for name in ("Complete job", "Job cleanup"):
            cleanup["name"] = name
            matched, step = events.job_step(binding, run, jobs)
            receipts = []
            events.reconcile(group, binding, matched, step, body, work, receipts.append, None,
                             permitted=True, proof=None)
            self.assertEqual([r["status"] for r in receipts], ["accepted"] * 2)
            self.assertEqual(cleanup["name"], name)
            results.append(receipts)
        self.assertEqual(results[0], results[1])
        self.assertEqual({stable.load(p)["cleanup"]["name"] for p in work.glob("read-*/job.json")},
                         {"Complete job", "Job cleanup"})
        for invalid in ([*original, cleanup], [cleanup, *original[:-1]], [*original[:-1], cleanup | dict(name="run")],
                        [*original[:-1], cleanup | dict(conclusion="failure")],
                        [*original[:-1], cleanup | dict(completed_at=END)],
                        [original[1], original[0], *original[2:]]):
            job["steps"] = invalid
            with self.assertRaises(VerificationError):
                events.job_step(binding, run, jobs)
        job["steps"] = original
        job["run_id"] += 1
        with self.assertRaisesRegex(VerificationError, "错绑"):
            events.job_step(binding, run, jobs)
        job["run_id"] -= 1
        for invalid in (body + body, b"\n".join(r for r in body.splitlines() if b"NUGET_CLI " not in r)):
            with self.assertRaises(VerificationError):
                events.reconcile(group, binding, job, step, invalid, work, self.fail, None, permitted=True, proof=None)
        self.assertEqual(len(self.pushes), 2)

    def test_scope_serial_main_symbols(self):
        self.slow = self.items[15]["packageId"]
        result = self.execute(52)
        self.assertTrue(result["completed"])
        cost = result["cost"]
        self.assertEqual([cost[k] for k in ("dispatchAttempts", "dispatches", "permits", "exchanges",
                          "uploadAttempts", "targetRequests", "acceptedReceipts", "expiryWaitSeconds")],
                         [1, 1, 1, 1, 38, 38, 38, 0])
        self.assertEqual(self.writes, ["POST", "PATCH"])
        self.assertEqual(len({cmd[3] for cmd in self.pushes}), 38)
        self.assertEqual([Path(cmd[3]).name for cmd in self.pushes[:3]],
                         [Path(self.items[i]["path"]).name for i in (15, 17, 16)])
        for cmd in self.pushes:
            self.assertEqual("--no-symbols" in cmd, cmd[3].endswith(".nupkg"))
        self.assertNotIn("offline", str(self.logs))
        self.assertEqual(self.upload["login_run"], "")
        self.assertLessEqual(len(next(a["label"] for a in self.assets.values() if a.get("label"))), 100)
        result = self.execute(52)
        self.assertEqual([result["cost"][k] for k in hosted.batch.METRICS], [0]*5)
        self.assertEqual(self.writes, ["POST", "PATCH"])
        issuer.exchange.assert_called_once()

    def test_dispatch_omits_empty_login_run(self):
        runner = self.runner

        def github_event(inputs, number):
            self.assertEqual(inputs["login_run"], "")
            runner({k: v for k, v in inputs.items() if k != "login_run"}, number)

        with patch.object(self, "runner", side_effect=github_event):
            result = self.execute(52)
        self.assertTrue(result["completed"])
        self.assertEqual(result["cost"]["acceptedReceipts"], 38)
        self.assertEqual(self.writes, ["POST", "PATCH"])
        binding = stable.load(self.folder() / "hosted/binding.json")
        self.assertEqual(binding["inputs"], self.upload)
        self.assertEqual(self.assets[Path(self.items[15]["path"]).name]["label"], hosted.permit(binding))

    def test_dispatch_rejects_other_login_run_or_input_drift(self):
        self.execute()
        original = dict(self.upload)
        for n, change in enumerate((dict(login_run=None), dict(login_run="5"), dict(login_run=False),
                                    dict(extra=""), dict(asset_id=int(original["asset_id"]))), 71):
            with self.subTest(change=change):
                self.runner(original | change, str(n))
                self.assertEqual(self.conclusions[str(n)], "failure")
                self.assertIn("工作流输入与受信范围不符", self.error)
        self.assertEqual(len(self.pushes), 2)
        issuer.exchange.assert_called_once()

    def test_wrong_range_or_replay(self):
        self.execute()
        original = dict(self.upload)
        for k, v in (("tag_commit", HEAD), ("login_run", "5"), ("mode", stable.MODE)):
            with self.assertRaises(VerificationError):
                hosted.selection(self.channel.release, original | {k: v})
        for selected in ([14], [12], [16], [15, 15], [16, 15]):
            archive = json.loads(original["archive"]) | dict(positions=selected)
            with self.assertRaises(VerificationError):
                hosted.selection(self.channel.release, original | dict(archive=json.dumps(archive)))
        self.runner(original, "90")
        self.assertEqual(self.conclusions["90"], "failure")
        self.assertEqual(len(self.pushes), 2)
        issuer.exchange.assert_called_once()

    def test_all_marked_no_dispatch(self):
        for n in (15, 16):
            self.assets[Path(self.items[n]["path"]).name]["label"] = "held"
        with self.assertRaisesRegex(VerificationError, "空白放行载体"):
            self.execute()
        self.assertFalse(self.folder().exists())
        self.assertFalse(self.writes)
        issuer.exchange.assert_not_called()

    def test_revoked_before_dispatch(self):
        self.guard.side_effect = VerificationError("撤回")
        with self.assertRaisesRegex(VerificationError, "撤回"):
            self.execute()
        self.assertFalse(self.writes)
        issuer.exchange.assert_not_called()

    def test_partial_409_never_replays(self):
        self.failed_push = (2, 409)
        for _ in range(3):
            with self.assertRaisesRegex(VerificationError, "结果不明"):
                self.execute(18)
        self.assertTrue((self.folder() / "verified.json").exists())
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:19],
                         ["verified", "unknown", "not-started", "not-started"])
        self.assertEqual(len(self.pushes), 2)
        self.assertEqual(self.writes, ["POST", "PATCH"])
        self.assertFalse((self.folder(16) / "accepted.json").exists())

    def test_last_pre_dispatch_check_fails_then_separate_approval(self):
        def account():
            if list(self.work.rglob("dispatch.json")):
                raise VerificationError("派发前账号检查失败")

        with patch.object(channel, "account", side_effect=account), self.assertRaisesRegex(VerificationError, "账号"):
            self.execute()
        self.assertFalse(self.writes)
        self.assertFalse(self.pushes)
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["not-started"] * 2)
        old = self.folder() / "hosted" / "dispatch.json"
        original = old.read_bytes()
        result, = self.work.glob("result-*.json")
        self.assertEqual(stable.load(result)["cost"]["dispatchAttempts"], 0)
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(self.writes, ["POST", "PATCH"])
        self.assertEqual(len(self.pushes), 2)
        self.assertEqual(old.read_bytes(), original)
        self.assertNotEqual(self.upload["intent"], stable.load(old)["intent"])
        self.assertEqual(self.upload, stable.load(self.folder() / "next" / "hosted" / "dispatch.json"))

    def test_prepared_dispatch_cannot_be_reused_after_lost_post(self):
        self.lost = "dispatch"
        with self.assertRaisesRegex(VerificationError, "模拟派发"):
            self.execute()
        group = stable.load(self.folder() / "intent.json")["binding"]["batch"]
        with self.assertRaisesRegex(VerificationError, "派发准备"):
            self.channel.send_batch(group, self.folder() / "hosted", self.guard, Mock(), {})
        self.assertEqual(self.writes, ["POST"])
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["unknown"] * 2)

    def test_revoke_after_dispatch_before_patch(self):
        def guard():
            if self.writes:
                raise VerificationError("审批撤回")

        self.guard.side_effect = guard
        with self.assertRaisesRegex(VerificationError, "审批撤回"):
            self.execute()
        self.assertEqual(self.writes, ["POST"])
        self.assertFalse(self.pushes)
        issuer.exchange.assert_not_called()

    def test_unknown_prior_permit_blocks_even_if_other_carrier_available(self):
        self.assets[Path(self.items[15]["path"]).name]["label"] = "held"
        with self.assertRaisesRegex(VerificationError, "已有放行标记"):
            self.execute()
        self.assertEqual(self.writes, [])

    def test_unconfirmed_dispatch_never_permits(self):
        self.lost = "dispatch"
        with self.assertRaisesRegex(VerificationError, "模拟派发"):
            self.execute()
        self.conclusions[str(self.n + 1)] = "failure"
        self.logs[str(self.n + 1) + "0"] = b""
        with self.assertRaisesRegex(VerificationError, "结果不明"):
            self.execute()
        self.assertEqual(self.writes, ["POST"])
        issuer.exchange.assert_not_called()

    def failed_before_permit(self, *, recovery=False):
        work = self.folder() / ("next/hosted" if recovery else "hosted")
        original = hosted.run_info

        def terminate(release, binding, check, **kwargs):
            if (work / "permit.json").exists():
                self.conclusions[binding["runId"]] = "failure"
                self.logs[binding["runId"] + "0"] = b"offline failed before permit"
            return original(release, binding, check, **kwargs)

        with patch.object(hosted, "run_info", side_effect=terminate), \
                self.assertRaisesRegex(VerificationError, "已终止的运行"):
            self.execute(52)
        for asset in self.assets.values():
            asset.update(download_count=0, updated_at="2026-12-23T04:44:00Z")
        self.number = stable.load(work / "binding.json")["runId"]
        self.job = self.number + "0"
        self.marker = self.work / ("dispatching-" + stable.load(work / "dispatch.json")["intent"] + ".json")
        return work

    def pin_review_fixture(self, work):
        # 只在此替身中使用测试运行、冻结选择、绑定和日志。生产常量不得接受它们。
        self.enterContext(patch.multiple(hosted.batch, REVIEW_RUN=self.number, REVIEW_JOB=self.job,
            REVIEW_GROUP=hosted.digest(self.marker.read_bytes()),
            REVIEW_BINDING=hosted.digest((work / "binding.json").read_bytes()),
            REVIEW_LOG=hosted.digest(self.logs[self.job])))

    def review(self, number=None, first=15):
        plan = release_scope.request(self.audit, first, 52, "22", self.until, isolated=False, root=self.work,
                                     review_run=number or self.number)
        self.assertEqual(plan["actions"], ["inspect", "verify"])
        self.assertFalse(plan["writeCandidates"])
        return release_scope.execute(self.audit, self.work, self.channel, plan, plan.copy(), self.guard)

    def test_only_review_pinned_run_then_separate_recovery(self):
        work = self.failed_before_permit()
        with self.assertRaisesRegex(VerificationError, "结果不明"):
            self.execute(52)
        with self.assertRaises(release_scope.Blocked):
            self.review("52880396448")
        self.pin_review_fixture(work)
        with self.assertRaises(release_scope.Blocked):
            self.review(first=16)
        with self.assertRaises(release_scope.Blocked):
            self.review("99")
        result = self.review()
        self.assertTrue(result["reviewRecorded"])
        self.assertFalse(result["completed"] or result["releaseReady"])
        self.assertEqual(result["ordinary"]["risk-accepted"], list(range(15, 53)))
        self.assertEqual(result["remaining"], 38)
        self.assertEqual(result["revisionSymbols"], "investigate")
        self.assertEqual(self.writes, ["POST"])
        self.assertFalse(self.pushes)
        issuer.exchange.assert_not_called()
        with self.assertRaises(release_scope.Blocked):
            self.review()
        prior = self.folder() / "outcome.json"
        original = prior.read_bytes()
        self.assertTrue(self.execute(52)["completed"])
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"])
        self.assertEqual(len(self.pushes), 38)
        self.assertEqual(prior.read_bytes(), original)
        self.assertTrue((self.folder() / "next/intent.json").is_file())

    def test_review_recovery_reuses_verified_target(self):
        self.pin_review_fixture(self.failed_before_permit())
        self.review()
        hosted.vacant.side_effect = lambda row, *args, **kwargs: row["sequence"] != 15
        result = self.execute()
        self.assertEqual(result["cost"]["reused"], 1)
        self.assertEqual([Path(cmd[3]).name for cmd in self.pushes], [Path(self.items[16]["path"]).name])
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(len(self.pushes), 1)
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"])

    def test_review_rejects_contradictory_evidence(self):
        work = self.failed_before_permit()
        self.pin_review_fixture(work)
        carrier = self.assets[Path(self.items[15]["path"]).name]
        for changes in (dict(download_count=1), dict(updated_at=END),
                        dict(label=hosted.permit(stable.load(work / "binding.json")))):
            with self.subTest(changes=changes), patch.dict(carrier, changes), self.assertRaises(VerificationError):
                self.review()
        with patch.dict(self.logs, {self.job: b""}), self.assertRaises(VerificationError):
            self.review()
        with patch.object(self.channel, "not_accepted_sha256", "a"*64), self.assertRaises(VerificationError):
            self.review()
        with patch.object(hosted.batch, "REVIEW_JOB", "99"), self.assertRaises(VerificationError):
            self.review()
        with patch.object(hosted.batch, "REVIEW_BINDING", "0"*64), self.assertRaises(VerificationError):
            self.review()
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:], ["unknown"] * 38)
        self.assertEqual(self.writes, ["POST"])
        issuer.exchange.assert_not_called()

    def test_partial_review_stays_blocked_and_preserves_first_decision(self):
        self.pin_review_fixture(self.failed_before_permit())
        record = release_scope.record

        def interrupted(folder, *args):
            if folder == self.folder(16):
                raise KeyboardInterrupt
            record(folder, *args)

        with patch.object(release_scope, "record", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
            self.review()
        plan = release_scope.request(self.audit, 15, 15, "22", self.until, isolated=False, root=self.work)
        self.assertFalse(plan["writeCandidates"])
        path = self.folder() / "outcome.json"
        before = path.read_bytes()
        self.assertTrue(self.review()["reviewRecorded"])
        self.assertEqual(path.read_bytes(), before)
        for change in (dict(runId="99"), dict(status="not-started"), dict(originalStatus="rejected")):
            altered = json.loads(before)
            altered["result"].update(change)
            path.write_bytes(stable.encoded(altered))
            with self.subTest(change=change), self.assertRaises(release_scope.Blocked):
                release_scope.progress(self.items, self.work, False)
        self.assertEqual(self.writes, ["POST"])
        self.assertFalse(self.pushes)

    def failed_recovery(self):
        self.pin_review_fixture(self.failed_before_permit())
        self.review()
        work = self.failed_before_permit(recovery=True)
        self.logs[self.job] = "初始化 release_hosted_batch.py:55".encode()
        self.enterContext(patch.multiple(hosted.batch, INIT_RUN=self.number, INIT_JOB=self.job,
            INIT_GROUP=hosted.digest(self.marker.read_bytes()),
            INIT_BINDING=hosted.digest((work / "binding.json").read_bytes()),
            INIT_LOG=hosted.digest(self.logs[self.job])))

    def test_init_failure_only_resolves_second_attempt(self):
        self.failed_recovery()
        prior = self.folder() / "outcome.json"
        original = prior.read_bytes()
        record = release_scope.record

        def interrupted(folder, *args):
            if folder == self.folder(16) / "next":
                raise KeyboardInterrupt
            record(folder, *args)

        with patch.object(release_scope, "record", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
            self.execute(52)
        self.assertFalse(release_scope.request(self.audit, 15, 52, "22", self.until,
                         isolated=False, root=self.work)["writeCandidates"])
        path = self.folder() / "next/outcome.json"
        evidence = path.read_bytes()
        with self.assertRaisesRegex(release_scope.Blocked, "仍有未完成件"):
            self.execute(52)
        self.assertEqual(path.read_bytes(), evidence)
        self.assertEqual(self.writes, ["POST", "POST"])
        self.assertFalse(self.pushes)
        issuer.exchange.assert_not_called()
        report = release_scope.report(self.items, self.work, False)
        for row in report["items"][15:]:
            self.assertEqual((row["state"], row["reviewRun"], row["originalStatus"]),
                             ("not-started", hosted.batch.REVIEW_RUN, "unknown"))
        altered = json.loads(evidence)
        altered["result"].pop("failurePhase")
        altered["result"]["runId"] = "99"
        path.write_bytes(stable.encoded(altered))
        with self.assertRaises(release_scope.Blocked):
            release_scope.progress(self.items, self.work, False)
        path.write_bytes(evidence)
        self.assertTrue(self.execute(52)["completed"])
        self.assertEqual(self.writes, ["POST", "POST", "POST", "PATCH"])
        self.assertEqual(len(self.pushes), 38)
        self.assertEqual(prior.read_bytes(), original)
        self.assertEqual(path.read_bytes(), evidence)

    def test_init_failure_requires_exact_recovery_evidence(self):
        self.failed_recovery()
        asset = self.assets[Path(self.items[52]["path"]).name]
        for changes in (dict(download_count=1), dict(updated_at=END), dict(label="changed")):
            with self.subTest(changes=changes), patch.dict(asset, changes), self.assertRaises(VerificationError):
                self.execute(52)
        for changes in (dict(INIT_JOB="99"), dict(INIT_GROUP="0"*64), dict(INIT_BINDING="0"*64)):
            with self.subTest(changes=changes), patch.multiple(hosted.batch, **changes), self.assertRaises(VerificationError):
                self.execute(52)
        with patch.object(self.channel, "not_accepted_sha256", "a"*64), self.assertRaises(VerificationError):
            self.execute(52)
        with patch.dict(self.logs, {self.job: self.logs[self.job] + b" "}), self.assertRaises(VerificationError):
            self.execute(52)
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:], ["unknown"] * 38)
        self.assertEqual(self.writes, ["POST", "POST"])
        issuer.exchange.assert_not_called()

    def test_symbol_lost_patch_response(self):
        self.lost = True
        with self.assertRaisesRegex(VerificationError, "模拟放行"):
            self.execute()
        self.assertTrue(self.execute()["completed"])
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(len(self.pushes), 2)
        self.assertEqual(self.writes, ["POST", "PATCH"])
        self.assertEqual(self.channel.verify_batch.call_count, 2)

    def test_timeout_and_missing_event_preserve_unknown(self):
        self.failed_push = (2, "timeout")
        with self.assertRaisesRegex(VerificationError, "结果不明"):
            self.execute()
        self.assertEqual(len(self.pushes), 2)
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["verified", "unknown"])
        self.assertEqual(self.writes, ["POST", "PATCH"])

    def test_batch_failure_location_is_diagnostic_only(self):
        event = self.root / "event.json"
        locations = set()
        for inputs in ({"archive": "invalid"}, {"archive": "{}"}):
            event.write_bytes(stable.encoded(dict(inputs=inputs)))
            with patch.dict(os.environ, GITHUB_EVENT_PATH=str(event)), redirect_stdout(StringIO()) as log:
                self.assertEqual(hosted.main(), 1)
            self.assertRegex(log.getvalue(), r"^范围作业未完成，只查原运行和分件证据（初始化 release_hosted_batch\.py:\d+）\n\Z")
            locations.add(log.getvalue())
        self.assertEqual(len(locations), 2)
        with patch.object(hosted.Runner, "__init__", return_value=None), \
                patch.object(hosted.Runner, "run", side_effect=OSError(str(event))), redirect_stdout(StringIO()) as log:
            self.assertEqual(hosted.main(), 1)
        self.assertRegex(log.getvalue(), r"^范围作业未完成，只查原运行和分件证据（执行 release_hosted_batch\.py:\d+）\n\Z")
        issuer.exchange.assert_not_called()
        self.assertFalse(self.pushes or self.writes)

    def test_renew_only_inside_original_job(self):
        issuer.exchange.side_effect = [("offline", "2026-12-30T00:00:30.0000000Z"), ("offline", TERM)]
        result = self.execute(17)
        self.assertEqual(self.writes, ["POST", "PATCH"])
        self.assertEqual(result["cost"]["exchanges"], 2)
        self.assertEqual([stable.load(self.folder(n) / "accepted.json")["result"]["start"]["exchange"]
                          for n in range(15, 18)], [1, 2, 2])
        self.assertEqual(issuer.exchange.call_count, 2)

    def test_revoked_at_actual_cli_start(self):
        def revoke(**kwargs):
            self.revoked = True
            return "offline", TERM

        issuer.exchange.side_effect = revoke
        with self.assertRaisesRegex(release_scope.Blocked, "另批恢复"):
            self.execute()
        self.assertFalse(self.pushes)
        self.assertIn("权限", self.error)
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["not-started"] * 2)
        old = self.assets[Path(self.items[15]["path"]).name]["label"]
        self.revoked = False
        issuer.exchange.side_effect = None
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(self.upload["asset_id"], "16")
        self.assertEqual(self.assets[Path(self.items[15]["path"]).name]["label"], old)
        self.assertEqual(len(self.pushes), 2)

    def test_expiry_stops_cli_after_exchange(self):
        def expire(**kwargs):
            issuer.now.return_value = utc(END)
            return "offline", "2026-12-30T02:00:00.0000000Z"

        issuer.exchange.side_effect = expire
        with self.assertRaisesRegex(VerificationError, "超时"):
            self.execute()
        self.assertFalse(self.pushes)
        self.assertEqual(self.writes, ["POST", "PATCH"])

    def test_cancelled_during_batch(self):
        def cancel(endpoint, **kwargs):
            result = self.github(endpoint, **kwargs)
            if len(self.pushes) == 1 and not self.logs and endpoint.startswith("actions/runs/"):
                result.update(status="completed", conclusion="cancelled")
            return result

        oidc.github.side_effect = cancel
        with self.assertRaisesRegex(release_scope.Blocked, "另批恢复"):
            self.execute()
        self.assertEqual(len(self.pushes), 1)
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["verified", "not-started"])

    def test_failed_request_needs_official_confirmation_and_new_approval(self):
        self.failed_push = (1, 403)
        with self.assertRaisesRegex(VerificationError, "结果不明"):
            self.execute()
        folder = self.folder() / "hosted"
        receipt = stable.load(next(folder.glob("read-*/unresolved.json")))
        original = folder / ("recovery-" + receipt["intent"])
        original.mkdir()
        reference = original / (receipt["intent"] + ".txt")
        reference.write_bytes(b"offline-support")
        proof = dict(binding=receipt, otherChannelsExcluded=True, noInflight=True, outcome="not-accepted",
                     source="nuget.org-support", reference=reference.name, referenceSha256=channel.sha256(reference))
        path = original / "proof.json"
        path.write_bytes(stable.encoded(proof))
        self.channel.not_accepted_sha256 = "0"*64
        with self.assertRaisesRegex(VerificationError, "摘要不符"):
            self.execute()
        self.channel.not_accepted_sha256 = channel.sha256(path)
        with self.assertRaisesRegex(release_scope.Blocked, "另批恢复"):
            self.execute()
        self.assertEqual(len(self.pushes), 1)
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["rejected", "not-started"])
        self.channel.not_accepted_sha256 = None
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(self.writes, ["POST", "PATCH"]*2)
        self.assertEqual(self.upload["asset_id"], "16")
        self.assertEqual(len(self.pushes), 3)

    def test_truncated_events_do_not_certify_unattempted(self):
        self.lost = True
        with self.assertRaisesRegex(VerificationError, "模拟放行"):
            self.execute()
        key, = self.logs
        raw = self.logs[key]
        self.logs[key] = b"\n".join(raw.splitlines()[:3]) + b"\n"
        with self.assertRaisesRegex(VerificationError, "结果不明"):
            self.execute()
        self.assertEqual(release_scope.progress(self.items, self.work, False)[15:17], ["verified", "unknown"])
        self.logs[key] = raw
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(self.writes, ["POST", "PATCH"])
        self.assertEqual(self.channel.verify_batch.call_count, 2)

    def test_wrong_job_or_receipt_does_not_replay(self):
        self.lost = True
        with self.assertRaisesRegex(VerificationError, "模拟放行"):
            self.execute()
        key, = self.logs
        raw = self.logs[key]
        for body in (raw + raw, raw.replace(b'"status":201', b'"status":409'),
                     raw.replace(b'"sequence":15', b'"sequence":16'), raw.replace(HEAD.encode(), b"c"*40)):
            self.logs[key] = body
            with self.assertRaises(VerificationError):
                self.execute()
        self.logs[key] = raw

        def retry(endpoint, **kwargs):
            result = self.github(endpoint, **kwargs)
            if endpoint.startswith("actions/runs/"):
                result["run_attempt"] = 2
            return result

        oidc.github.side_effect = retry
        with self.assertRaisesRegex(VerificationError, "运行身份"):
            self.execute()
        self.assertEqual(self.writes, ["POST", "PATCH"])
        self.assertFalse((self.folder() / "accepted.json").exists())

    def test_live_and_terminal_reconciliation(self):
        self.lost = True
        with self.assertRaisesRegex(VerificationError, "模拟放行"):
            self.execute()
        key, = self.logs
        logged = self.logs[key]
        running = True

        def snapshot(endpoint, **kwargs):
            result = self.github(endpoint, **kwargs)
            if running and endpoint.startswith("actions/runs/"):
                if endpoint.endswith("/jobs"):
                    job = result["jobs"][0]
                    job.update(status="in_progress", conclusion=None)
                    job["steps"][-1].update(status="in_progress", completed_at=None, conclusion=None)
                else:
                    result.update(status="in_progress", conclusion=None)
            return result

        def advance(_):
            nonlocal running
            self.assertTrue((self.folder() / "accepted.json").exists())
            self.assertFalse((self.folder(16) / "accepted.json").exists())
            running = False

        oidc.github.side_effect = snapshot
        issuer.local_log.side_effect = lambda job, pending=False: b"\n".join(logged.splitlines()[:3]) if pending else logged
        hosted.time.sleep.side_effect = advance
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(self.channel.verify_batch.call_count, 2)
        self.assertEqual(self.writes, ["POST", "PATCH"])

    def test_local_record_interrupted_original_events_unchanged(self):
        record = release_scope.record

        def interrupt(folder, phase, binding, data):
            if phase == "accepted":
                raise OSError("意向后记账中断")
            return record(folder, phase, binding, data)

        with patch.object(release_scope, "record", side_effect=interrupt), self.assertRaisesRegex(OSError, "记账"):
            self.execute()
        path, = (self.folder() / "hosted").glob("read-*/events.log")
        raw = path.read_bytes()
        self.assertNotIn(b"offline", raw)
        self.assertEqual(raw.count(b"NUGET_CLI "), 2)
        self.assertTrue(self.execute()["completed"])
        self.assertEqual(raw, path.read_bytes())
        self.assertEqual(self.writes, ["POST", "PATCH"])
        issuer.exchange.assert_called_once()

    def test_reuse_all_no_exchange(self):
        hosted.vacant.return_value = False
        result = self.execute()
        self.assertEqual(result["cost"]["reused"], 2)
        self.assertEqual([result["cost"][k] for k in hosted.batch.METRICS], [0]*5)
        self.assertFalse(self.writes)
        issuer.exchange.assert_not_called()


class BatchWorkflowTests(unittest.TestCase):
    def test_exclusive_batch(self):
        workflow = json.loads(subprocess.check_output(
            ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
            input=(stable.ROOT / stable.login.WORKFLOW).read_text(), text=True))
        self.assertEqual(hosted.WORKFLOW_BLOB, subprocess.check_output(
            ["git", "hash-object", stable.login.WORKFLOW], cwd=stable.ROOT, text=True).strip())
        self.assertEqual(workflow["concurrency"], {"group": "nuget-r5", "cancel-in-progress": False})
        job = workflow["jobs"][hosted.MODE]
        self.assertEqual(job["environment"], "nuget-r5")
        self.assertEqual(job["permissions"], {"actions": "read", "contents": "write", "id-token": "write"})
        self.assertEqual(job["timeout-minutes"], 65)
        self.assertCountEqual([p.strip() for p in job["if"].split("&&")], [
            "github.repository == 'dusdong/du.aspnetboilerplate'", "github.event_name == 'workflow_dispatch'",
            "github.run_attempt == '1'", "github.ref == 'refs/heads/main'", "github.sha == inputs.workflow_commit",
            "inputs.mode == 'stable-batch'", "!inputs.login_run", *(f"inputs.{arg}" for arg in stable.hosted.INPUTS
            if arg not in ("workflow_commit", "login_run"))])
        self.assertEqual(job["steps"][:2], workflow["jobs"][stable.MODE]["steps"][:2])
        self.assertEqual(job["steps"][2:], [dict(name=events.STEP, env=dict(GH_TOKEN="${{ github.token }}"),
                                                run="python3 -ESB eng/release_hosted_batch.py")])

    def test_original_single_and_new_batch_transition_are_distinct(self):
        release = channel.ScopeRelease()
        row = list(release.items.values())[14]
        binding = dict(fileName=row["fileName"], scope=channel.SCOPE, workflowCommit=HEAD,
                       tagCommit=stable.ISSUER_TAG[3], tagObject=stable.ISSUER_TAG[2])
        self.assertEqual(release.workflow_transition(binding), stable.ISSUER_WORKFLOW)
        self.assertEqual(release.workflow_transition(binding | dict(scopeMode=hosted.MODE)),
                         (stable.ISSUER_WORKFLOW[0], hosted.WORKFLOW_BLOB))
        self.assertNotEqual(stable.ISSUER_WORKFLOW[1], hosted.WORKFLOW_BLOB)

    def test_batch_job_must_be_skipped_on_legacy_readback(self):
        skipped = dict(steps=[], status="completed", conclusion="skipped")
        jobs = [skipped | dict(name=name) for name in (stable.MODE, oidc.JOB, hosted.MODE)]
        names, omitted = steps(stable.login.MODE)
        job = dict(name=stable.login.MODE, id=1, status="completed", conclusion="success",
                   steps=[dict(name=name, status="completed", conclusion="skipped" if name in omitted else "success")
                          for name in names])
        self.assertTrue(stable.Release.job_facts(dict(total_count=4, jobs=jobs + [job]), "success",
                                                  login_only=True)["success"])
        jobs[-1].update(conclusion="success")
        with self.assertRaises(VerificationError):
            stable.Release.job_facts(dict(total_count=4, jobs=jobs + [job]), "success", login_only=True)

    def test_signed_dependency_cache_and_changed_file(self):
        release = channel.ScopeRelease()
        work = Path(self.enterContext(TemporaryDirectory())).resolve()
        deps = hosted.Dependencies(release, work)
        row = list(release.items.values())[14]
        item = row | dict(kind="main", prerequisites=row["dependencies"])
        package = release.packages["Du.Abp"]
        signed = work / "Du.Abp.nupkg"
        signed.write_bytes(b"verified-main")

        def verify(client, tools, folder, name, version, record, **kwargs):
            self.assertEqual(kwargs["members"], package["members"])
            self.assertEqual(kwargs["repository"]["commit"], package["baseCommit"])
            record["downloadSha256"] = channel.sha256(signed)
            return signed

        with patch.object(channel, "observation", side_effect=[dict(httpStatus=404), dict(httpStatus=200)]) as get, \
             patch.object(channel.check, "registration", return_value={"listed": True}), \
             patch.object(stable.public, "verify_main", side_effect=verify) as read:
            self.assertIsNone(deps.choose([item], lambda: None))
            read.assert_not_called()
            for _ in range(2):
                self.assertEqual(deps.choose([item], lambda: None), item)
                self.assertEqual(deps.pins(item), {"Du.Abp": channel.sha256(signed)})
            self.assertEqual(get.call_count, 2)
            read.assert_called_once()
            signed.write_bytes(b"other-main")
            with self.assertRaisesRegex(VerificationError, "前置发生变化"):
                deps.pins(item)

    def test_symbol_occupancy_requires_archive_and_service(self):
        release = channel.ScopeRelease()
        work = Path(self.enterContext(TemporaryDirectory())).resolve()
        row = list(release.items.values())[15]
        tools = Mock()
        tools.symbol.return_value = dict(name="Example.pdb", checksum="checksum", guid="abc123")
        client = Mock()
        with patch.object(channel, "observation", return_value=dict(httpStatus=404)), \
             patch.object(stable.public, "OfficialNuGet", return_value=client):
            client.get.side_effect = lambda url, **kw: (dict(url=url, httpStatus=404), None)
            self.assertTrue(hosted.vacant(row, work / "absent", lambda: None, tools=tools, dll=work / "Example.dll"))
            self.assertEqual(client.get.call_count, 3)
            for status in (200, 429):
                client.get.side_effect = lambda url, **kw: (dict(url=url, httpStatus=status), None)
                with self.assertRaisesRegex(VerificationError, "PDB"):
                    hosted.vacant(row, work / str(status), lambda: None, tools=tools, dll=work / "Example.dll")


class MainHostedTests(unittest.TestCase):
    """从手动派发到首次作业，替换 GitHub、OIDC HTTP、Git 检出和 CLI 进程。"""

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.candidate = self.root / "candidate"
        self.state = self.root / "state"
        self.state.mkdir()
        self.sample = samples.main_sample(self.candidate, target=oidc.NUGET_SOURCE)
        self.manifest, _, self.grant = self.sample
        self.manifest["topology"] = dict(schemaVersion=2)
        self.pin = trusted.digest(trusted.encode(self.manifest))
        self.grant["scope"] = trusted.push.scope(self.manifest, self.pin)
        self.sample = self.manifest, self.pin, self.grant
        self.head = self.manifest["source"]["executionCommit"]
        self.start = "2026-12-31T00:00:00Z"
        self.time = samples.EPOCH
        self.requests, self.writes, self.commands, self.history, self.logs = [], [], [], {}, {}
        self.files = {"manifest.json": trusted.encode(self.manifest)}
        for p in self.manifest["packages"]:
            self.files[Path(p["path"]).name] = (self.candidate / p["path"]).read_bytes()
        self.assets = [dict(id=i, name=name, digest="sha256:" + trusted.digest(data), state="uploaded")
                       for i, (name, data) in enumerate(self.files.items(), 1)]
        self.enterContext(patch.dict(os.environ, dict(PATH=os.environ["PATH"], GH_TOKEN="job-only",
            ACTIONS_ID_TOKEN_REQUEST_URL="https://one.actions.githubusercontent.com/test?api-version=1"), clear=True))
        self.enterContext(patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")))
        self.enterContext(patch.object(subprocess, "Popen", side_effect=AssertionError("禁止启动")))
        self.enterContext(patch.object(channel, "account"))
        self.enterContext(patch.object(channel, "idle"))
        self.enterContext(patch.object(channel.preflight, "command", side_effect=self.git))
        self.enterContext(patch.object(issuer, "request", side_effect=self.exchange))
        self.enterContext(patch.object(issuer, "now", side_effect=lambda: trusted.datetime.fromtimestamp(
            self.time, trusted.timezone.utc)))
        self.enterContext(patch.object(issuer, "local_log", side_effect=lambda job: self.logs[job]))
        self.enterContext(patch.object(issuer, "hosted_log", side_effect=lambda job: self.logs[job]))
        self.enterContext(patch.object(oidc, "github", side_effect=self.github))
        self.enterContext(patch.object(trusted.time, "time", side_effect=lambda: self.time))
        self.enterContext(patch.object(trusted.Runner, "sleep", side_effect=self.sleep))
        self.enterContext(patch.object(subprocess, "check_output", return_value=oidc.SDK))
        self.enterContext(patch.object(subprocess, "run", side_effect=self.process))
        self.enterContext(patch.object(trusted.push.version, "read_main", return_value=self.manifest))

    def git(self, *args):
        if args == ("git", "rev-parse", "HEAD"):
            return self.head
        self.assertEqual(args, ("git", "ls-tree", "HEAD", "--", "framework"))
        return "160000 commit " + "c" * 40 + "\tframework"

    def sleep(self, seconds):
        self.time += seconds

    def process(self, command, **kwargs):
        self.assertNotIn("GH_TOKEN", kwargs["env"])
        self.assertEqual(kwargs["env"]["NUGET_API_KEY"], "only-for-process")
        self.assertNotIn("only-for-process", str(command))
        self.commands.append(command)
        return samples.response(201, "only-for-process")

    def exchange(self, host, method, path, bearer, body=None):
        self.requests.append((host, method))
        if method == "GET":
            self.assertEqual(bearer, "request-only")
            return dict(value="exchange-only")
        self.assertEqual((bearer, host), ("exchange-only", "www.nuget.org"))
        self.assertEqual(json.loads(body)["username"], oidc.OWNER)
        return dict(apiKey="only-for-process", tokenType="ApiKey", expires="2026-12-31T05:00:00.0000000Z")

    def github(self, path, *, method="GET", data=None, download=None, **kwargs):
        if method != "GET":
            self.assertEqual((path, method), (trusted.WORKFLOW + "/dispatches", "POST"))
            self.writes.append(data)
            return {"workflow_run_id": 100 + len(self.writes)}
        if path == "git/ref/heads/main":
            return dict(object=dict(sha=self.head, type="commit"))
        if path == f"collaborators/{oidc.OWNER}/permission":
            return dict(user=dict(login=oidc.OWNER), permission="write")
        if path == trusted.WORKFLOW:
            return dict(path=trusted.push.WORKFLOW, state="active")
        if path.startswith("actions/runs?created="):
            return dict(workflow_runs=list(self.history.values()), total_count=len(self.history))
        if path == "releases/8":
            return dict(id=8, draft=True, assets=self.assets)
        if path.startswith("releases/assets/"):
            i = int(path.split("/")[-1])
            download.write_bytes(self.files[self.assets[i-1]["name"]])
            return
        if path.startswith("actions/runs/"):
            run = self.history[path.split("/")[2]]
            if path.endswith("/jobs"):
                step = dict(name=trusted.STEP, started_at=self.start, completed_at=run["updated_at"],
                            conclusion=run["conclusion"])
                return dict(total_count=1, jobs=[dict(name=trusted.push.JOB, status="completed", steps=[step],
                            head_sha=self.head, run_id=run["id"], id=run["id"] + 1000)])
            return run
        self.fail(path)

    def dispatch(self, selection=None, **grant):
        batch = samples.main_batch(self.candidate, self.sample, selection, **grant)
        return trusted.dispatch(batch, draft="8", state=self.state, recheck=lambda: "f" * 64)

    def runner(self, binding):
        n = binding["runId"]
        folder = self.root / n
        folder.mkdir()
        file = folder / "event.json"
        file.write_bytes(trusted.encode(self.writes[-1]))
        identity, actor = dict(full_name=oidc.REPO), dict(login=oidc.OWNER)
        self.history[n] = dict(status="in_progress", conclusion=None, id=int(n), run_attempt=1, head_branch="main",
            event="workflow_dispatch", path=trusted.push.WORKFLOW, workflow_id=100, actor=actor, triggering_actor=actor,
            head_sha=self.head, repository=identity, head_repository=identity, display_title=binding["title"],
            created_at=self.start, updated_at=self.start)
        self.env = dict(GITHUB_SHA=self.head, GITHUB_WORKFLOW_SHA=self.head, GITHUB_RUN_ID=n,
            GITHUB_ACTOR=oidc.OWNER, GITHUB_TRIGGERING_ACTOR=oidc.OWNER, GITHUB_REF="refs/heads/main",
            GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_RUN_ATTEMPT="1", GITHUB_JOB=trusted.push.JOB,
            GITHUB_REPOSITORY=oidc.REPO, GITHUB_WORKFLOW_REF=f"{oidc.REPO}/{trusted.push.WORKFLOW}@refs/heads/main",
            GITHUB_EVENT_PATH=str(file), ACTIONS_ID_TOKEN_REQUEST_TOKEN="request-only", RUNNER_TEMP=str(folder))
        return trusted.Runner(self.env)

    def finish(self, binding):
        with redirect_stdout(StringIO()) as log:
            runner = self.runner(binding)
            self.assertTrue(runner.run())
        self.assertIsNone(runner.token)
        for secret in ("only-for-process", "request-only", "job-only", "exchange-only", str(self.root)):
            self.assertNotIn(secret, log.getvalue())
        n = binding["runId"]
        self.logs[str(int(n) + 1000)] = "\n".join(self.start + " " + s for s in log.getvalue().splitlines()).encode()
        self.history[n].update(status="completed", conclusion="success", updated_at=issuer.now().isoformat())
        return trusted.read_run(n, binding["head"], binding["title"], inspection=self.inspection())

    def historical(self):
        commits = {"framework": "c"*40, "engine": "b"*40}
        releases = {"framework": "a"*40, "engine": "d"*40}
        urls = {k: f"https://github.com/example/{k}.git" for k in commits}
        original = dict(schemaVersion=3, productionReleases=releases)
        manifest = self.manifest | dict(
            source=dict(executionCommit=self.head, releaseCommit=releases["framework"],
                        productionCommits=commits, gitlinks=commits.copy()),
            topology=original | dict(propagated={}), policy=dict(repositories=urls),
            bindings=dict(topology=trusted.digest(trusted.encode(original))))
        batch = Mock(manifest=manifest, scope=trusted.push.scope(manifest, trusted.digest(trusted.encode(manifest))))
        # 执行树的指针已前移。作业没有组件检出，按发行仓树及其 .gitmodules 核对。
        answers = {}
        for repo, commit in commits.items():
            ref = releases[repo]
            answers["git", "cat-file", "-t", ref] = "commit"
            answers["git", "merge-base", "--is-ancestor", ref, self.head] = ""
            for tree, pin in ((ref, commit), (self.head, "f"*40)):
                answers["git", "ls-tree", tree, "--", repo] = f"160000 commit {pin}\t{repo}"
                for field, value in (("path", repo), ("url", urls[repo])):
                    answers["git", "config", "--blob", tree + ":.gitmodules", "--get-all",
                            f"submodule.{repo}.{field}"] = value
        return batch, answers

    def test_production_links_from_two_registered_ancestors_only(self):
        batch, answers = self.historical()
        runner = self.runner(self.dispatch())
        def download(work, inputs):
            (work / "feed").mkdir()
            return batch, {}, {}
        with patch.object(trusted, "_download", side_effect=download), \
             patch.object(channel.preflight, "command", side_effect=lambda *args: answers.pop(args)), \
             patch.object(trusted, "_history", return_value=([], 0)):
            batch.plan.return_value = False
            self.assertTrue(runner.run())
        self.assertFalse(answers)
        self.assertFalse(self.requests or self.commands)
        self.assertIsNone(runner.token)

    def test_unproved_release_or_repository_stops_before_job_execution(self):
        for failure in ("ancestor", "type", "production", "execution", "url", "path", "head-url"):
            with self.subTest(failure=failure):
                batch, answers = self.historical()
                release = batch.manifest["topology"]["productionReleases"]["engine"]
                def git(*args):
                    if failure == "ancestor" and args[1] == "merge-base" and args[3] == release:
                        raise subprocess.CalledProcessError(1, args)
                    if failure == "type" and args[1] == "cat-file" and args[-1] == release:
                        return "tag"
                    if args[1] == "ls-tree" and args[-1] == "engine":
                        if failure == "production" and args[2] == release:
                            return f"160000 commit {'f'*40}\tengine"
                        if failure == "execution" and args[2] == self.head:
                            return ""
                    if args[1] == "config":
                        ref = self.head if failure == "head-url" else release
                        if args[3].startswith(ref) and args[-1] == "submodule.engine." + failure.removeprefix("head-"):
                            return "other"
                    return answers[args]
                with patch.object(channel.preflight, "command", side_effect=git), self.assertRaises(trusted.Blocked):
                    trusted._gitlinks(batch, self.head)
        self.assertFalse(self.requests or self.commands)

    def test_wrong_topology_source_or_grant_is_not_a_legacy_fallback(self):
        for failure in ("topology", "release", "source", "scope", "execution", "legacy", "unknown"):
            with self.subTest(failure=failure):
                batch, _ = self.historical()
                manifest = batch.manifest
                if failure == "topology":
                    manifest["topology"]["productionReleases"]["engine"] = "a"*40
                elif failure == "release":
                    manifest["source"]["releaseCommit"] = "f"*40
                elif failure == "source":
                    manifest["source"]["gitlinks"]["framework"] = "b"*40
                elif failure == "scope":
                    batch.scope["productionCommits"] = {"framework": "c"*40}
                elif failure == "execution":
                    batch.scope["executionCommit"] = "a"*40
                else:
                    manifest["topology"]["schemaVersion"] = 2 if failure == "legacy" else 4
                with self.assertRaises(trusted.Blocked):
                    trusted._gitlinks(batch, self.head)
        channel.preflight.command.assert_not_called()

    def test_historical_links_do_not_bypass_execution_tool_pins(self):
        batch, _ = self.historical()
        batch.manifest["toolchain"] = dict(tools={"eng/release_main_hosted.py": "0"*64})
        runner = self.runner(self.dispatch())
        with patch.object(trusted, "_download", return_value=(batch, {}, {})), \
             patch.object(trusted, "_gitlinks") as links, self.assertRaisesRegex(trusted.Blocked, "main.tools"):
            runner.run()
        links.assert_not_called()
        subprocess.check_output.assert_not_called()
        self.assertFalse(self.requests or self.commands)
        self.assertIsNone(runner.token)

    def test_legacy_still_requires_exact_head_link_before_sdk(self):
        runner = self.runner(self.dispatch())
        with patch.object(channel.preflight, "command", return_value=f"160000 commit {'b'*40}\tframework") as git, \
             self.assertRaisesRegex(trusted.Blocked, "main.gitlink"):
            runner.run()
        git.assert_called_once_with("git", "ls-tree", "HEAD", "--", "framework")
        subprocess.check_output.assert_not_called()
        self.assertFalse(self.requests or self.commands)
        self.assertIsNone(runner.token)

    def test_single_dispatch_oidc_once_and_no_symbol(self):
        result = self.finish(self.dispatch())
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.requests, [("one.actions.githubusercontent.com", "GET"), ("www.nuget.org", "POST")])
        self.assertEqual([e["sequence"] for e in result if e["event"] == "start"], [1, 2, 3])
        self.assertTrue(all("--skip-duplicate" in cmd and "--no-symbols" in cmd for cmd in self.commands))
        self.assertEqual(len(self.commands), 3)
        self.assertIsNone(self.dispatch())
        self.assertEqual(len(self.writes), 1)

    def test_second_job_reconstructs_window_from_first_job(self):
        self.finish(self.dispatch(trusted.push.Selection(self.pin, (1,)), windowLimit=1))
        self.time += 3599
        second = self.finish(self.dispatch(trusted.push.Selection(self.pin, (2,), rerun=True), windowLimit=1))
        self.assertEqual([e["until"] for e in second if e["event"] == "wait"], [samples.EPOCH + 3600])
        self.assertEqual([e["sequence"] for e in second if e["event"] == "start"], [2])
        self.assertEqual(len(self.requests), 4)

    def test_real_route_rejects_isolated_and_noop_without_account(self):
        with self.assertRaises(trusted.push.version.Blocked):
            isolated = self.root / "isolated"
            batch = samples.main_batch(isolated, samples.main_sample(isolated))
            trusted.dispatch(batch, state=self.state, draft="8", recheck=lambda: "f" * 64)
        self.assertIsNone(self.dispatch(trusted.push.Selection(self.pin, (1, 2, 3), (1, 2, 3))))
        self.assertIsNone(trusted.dispatch(None, state=self.state, draft="8", recheck=lambda: "f" * 64))
        channel.account.assert_not_called()
        self.assertFalse(self.requests or self.writes or self.commands)

    def test_revoked_or_changed_attachment_stops_before_login(self):
        runner = self.runner(self.dispatch())
        self.assets[2]["digest"] = "sha256:" + "f" * 64
        with self.assertRaisesRegex(trusted.push.version.Blocked, "asset"):
            runner.run()
        self.assertFalse(self.requests or self.commands)

    def test_identity_drift_after_first_result_stops_remaining(self):
        runner = self.runner(self.dispatch())
        def drift(*args, **kwargs):
            self.env["GITHUB_TRIGGERING_ACTOR"] = "other"
            return self.process(*args, **kwargs)
        with patch.object(subprocess, "run", side_effect=drift), redirect_stdout(StringIO()) as log, \
             self.assertRaisesRegex(trusted.push.version.Blocked, "identity"):
            runner.run()
        self.assertEqual(len(self.commands), 1)
        self.assertIn('"outcome":"interrupted"', log.getvalue())
        self.assertNotIn("only-for-process", log.getvalue())


    def test_cancelled_after_exchange_and_revoked_before_dispatch(self):
        batch = samples.main_batch(self.candidate, self.sample)
        with self.assertRaisesRegex(trusted.push.version.Blocked, "revoked"):
            trusted.dispatch(batch, state=self.state, draft="8", recheck=lambda: None)
        self.assertFalse(self.writes)
        runner = self.runner(self.dispatch())
        def cancel(*args, **kwargs):
            if args[1] == "POST":
                self.history["101"].update(status="completed", conclusion="cancelled")
            return self.exchange(*args, **kwargs)
        with patch.object(issuer, "request", side_effect=cancel), redirect_stdout(StringIO()), \
             self.assertRaisesRegex(trusted.push.version.Blocked, "cancelled"):
            runner.run()
        self.assertIsNone(runner.token)
        self.assertFalse(self.commands)

    def test_missing_stop_waits_out_window_without_losing_accepted(self):
        self.finish(self.dispatch(trusted.push.Selection(self.pin, (1,))))
        self.logs["1101"] = self.logs["1101"].rsplit(b"\n", 1)[0]
        self.time += 3590
        rows = self.finish(self.dispatch(trusted.push.Selection(self.pin, (1, 2), rerun=True)))
        self.assertEqual([e["until"] for e in rows if e["event"] == "wait"], [samples.EPOCH + 3600])
        self.assertEqual([e["sequence"] for e in rows if e["event"] == "start"], [2])


    def test_recover_from_actual_step_prefix_and_recheck_inflight(self):
        binding = self.dispatch(trusted.push.Selection(self.pin, (1, 2)))
        self.finish(binding)
        self.logs["1101"] = self.logs["1101"].rsplit(b"\n", 2)[0]
        rows = trusted.read_run(binding["runId"], binding["head"], binding["title"], inspection=self.inspection())
        kwargs = dict(raw=trusted.encode(self.manifest), manifest_sha256=self.pin, candidate=self.candidate,
                      history=rows, history_sha256=trusted.digest(trusted.encode(rows)))
        report = main_progress.status(**kwargs)
        self.assertEqual([p["status"] for p in report["packages"]], ["accepted", "unknown", "notStarted"])
        auth = trusted.encode(self.grant)
        kwargs.update(state=self.state, failures=trusted.encode(report["failures"]), selected=(2,),
                      authorization=auth, authorization_sha256=trusted.digest(auth), draft="8", recheck=lambda: "f"*64)
        self.history["101"]["status"] = "in_progress"
        with self.assertRaisesRegex(trusted.push.version.Blocked, "inflight"):
            main_progress.rerun(**kwargs)
        self.history["101"]["status"] = "completed"
        self.time += 3600
        second = self.finish(main_progress.rerun(**kwargs))
        self.assertEqual([e["sequence"] for e in second if e["event"] == "start"], [2])
        with self.assertRaisesRegex(trusted.push.version.Blocked, "staleHistory"):
            main_progress.rerun(**kwargs)
        self.assertEqual(len(self.writes), 2)
        kwargs.update(history=second + rows, history_sha256=trusted.digest(trusted.encode(rows + second)))
        report = main_progress.status(**{k: v for k, v in kwargs.items() if k in {
            "raw", "manifest_sha256", "candidate", "history", "history_sha256"}})
        self.assertEqual(report["firstFailure"]["runId"], "101")

    def inspection(self, *, permit=None, **changes):
        inputs = self.writes[-1]["inputs"]
        batch = samples.main_batch(self.candidate, self.sample, **json.loads(inputs["authorization"]))
        pin = trusted.digest(permit) if permit else inputs["authorization_sha256"]
        args = dict(state=self.state, draft="8", round_id=inputs["round_id"], action="collect",
                    recheck=lambda action: pin, permit=permit, permit_sha256=pin if permit else None)
        return trusted.Inspection(batch, **(args | changes))

    def permit(self, **changes):
        inputs = self.writes[-1]["inputs"]
        return trusted.encode(dict(schemaVersion=1, target=oidc.NUGET_SOURCE, batchId=self.manifest["batchId"],
            manifestSha256=self.pin, authorizationSha256=inputs["authorization_sha256"],
            roundId=inputs["round_id"], actions=["collect"], startsAt="2026-12-31T06:00:00Z",
            expiresAt="2026-12-31T07:00:00Z") | changes)

    def test_unique_first_run_after_response_loss_and_expiry(self):
        binding = self.dispatch()
        rows = self.finish(binding)
        file, = self.state.glob("*-run.json")
        file.rename(self.root / "lost")
        self.time += 21600
        before = self.requests.copy(), self.commands.copy(), self.writes.copy()
        with self.assertRaisesRegex(trusted.push.version.Blocked, "expired"):
            trusted.collect_round(self.inspection())
        inspect = self.inspection(permit=self.permit())
        for _ in range(2):
            result = trusted.collect_round(inspect)
            self.assertEqual(result, dict(binding=binding, events=rows))
            self.assertEqual(file.read_bytes(), trusted.encode(binding))
        self.assertEqual(before, (self.requests, self.commands, self.writes))
        with self.assertRaisesRegex(trusted.push.version.Blocked, "budget"):
            self.dispatch(trusted.push.Selection(self.pin, (1,), rerun=True))

    def test_unproved_run_or_wrong_binding_never_repaired(self):
        binding = self.dispatch()
        self.runner(binding)
        file, = self.state.glob("*-run.json")
        file.rename(self.root / "lost")
        original = self.history.pop("101")
        inspect = self.inspection()
        for rows, reason in (({}, "noMatch"), ({"101": original}, "inflight"),
                ({"101": original, "102": original | dict(id=102)}, "ambiguous")):
            self.history = rows
            with self.assertRaisesRegex(trusted.push.version.Blocked, reason):
                trusted.collect_round(inspect)
            self.assertFalse(file.exists())
        for change in (dict(actor=dict(login="other")), dict(head_sha="b"*40), dict(run_attempt=2),
                       dict(repository=dict(full_name="other")), dict(path="other")):
            self.history = {"101": original | change}
            with self.assertRaises((VerificationError, trusted.push.version.Blocked)):
                trusted.collect_round(inspect)
            self.assertFalse(file.exists())
        self.history = {"101": original}
        bad = trusted.encode(binding | dict(runId="404"))
        file.write_bytes(bad)
        with self.assertRaisesRegex(trusted.push.version.Blocked, "binding"):
            trusted.collect_round(inspect)
        self.assertEqual(file.read_bytes(), bad)
        self.assertEqual(len(self.writes), 1)
        self.assertFalse(self.commands or self.requests)

    def test_inspection_window_checked_before_every_platform_read(self):
        self.incomplete()
        self.time += 21600
        permit = self.permit()
        def expired_before_jobs(path, **kwargs):
            result = self.github(path, **kwargs)
            if path == "actions/runs/101":
                self.time += 3600
            return result
        with patch.object(oidc, "github", side_effect=expired_before_jobs) as remote:
            with self.assertRaisesRegex(trusted.push.version.Blocked, "expired"):
                trusted.collect_round(self.inspection(permit=permit))
            self.assertEqual(remote.call_args_list[-1].args, ("actions/runs/101",))
        issuer.local_log.assert_not_called()
        self.assertEqual(len(self.writes), 1)
        self.assertFalse(self.commands or self.requests)

    def test_stop_scope_and_old_authorization_are_independent(self):
        self.finish(self.dispatch())
        self.time += 21600
        pin = trusted.digest(self.permit())
        blocked = (trusted.push.version.Blocked, trusted.push.version.InvalidInput)
        oidc.github.reset_mock()
        for fields in (dict(roundId="b"*32), dict(manifestSha256="b"*64), dict(authorizationSha256="b"*64),
                       dict(batchId="other"), dict(target="isolated"), dict(actions=["verify"]),
                       dict(actions=["collect", "push"]), dict(actions=["collect", "collect"]),
                       dict(expiresAt=self.grant["expiresAt"]), dict(maxStarts=9)):
            with self.subTest(fields=fields), self.assertRaises(blocked):
                trusted.collect_round(self.inspection(permit=self.permit(**fields)))
        for args in (dict(recheck=lambda action: None), dict(action="verify"),
                     dict(permit_sha256="0"*64), dict(draft="9")):
            with self.subTest(args=args), self.assertRaises(blocked):
                trusted.collect_round(self.inspection(permit=self.permit(), **args))
        with self.assertRaises(trusted.push.version.Blocked):
            trusted.read_run("101", self.head, self.history["101"]["display_title"])
        oidc.github.assert_not_called()
        before = self.requests.copy(), self.commands.copy(), self.writes.copy()
        def stop(action):
            return pin if action == "collect" and not oidc.github.called else None
        with self.assertRaisesRegex(trusted.push.version.Blocked, "revoked"):
            trusted.collect_round(self.inspection(permit=self.permit(), recheck=stop))
        self.assertEqual(oidc.github.call_count, 1)
        self.assertEqual(before, (self.requests, self.commands, self.writes))
        raw = self.permit()
        with self.assertRaises(blocked):
            trusted.push.Batch(self.files["manifest.json"], self.pin, candidate=self.candidate,
                               authorization=raw, authorization_sha256=pin)

    def incomplete(self):
        binding = self.dispatch(trusted.push.Selection(self.pin, (1, 3)))
        self.runner(binding)
        self.history["101"].update(status="completed", conclusion="failure")
        self.logs["1101"] = b"runner stopped"
        return binding

    def report_args(self, rows):
        return dict(raw=self.files["manifest.json"], manifest_sha256=self.pin, candidate=self.candidate,
                    history=rows, history_sha256=trusted.digest(trusted.encode(rows)))

    def retry(self, rows, selected):
        args = self.report_args(rows)
        report = main_progress.status(**args)
        original = self.writes[0]["inputs"]["authorization"].encode()
        return main_progress.rerun(**args, failures=trusted.encode(report["failures"]), state=self.state,
                    authorization=original, authorization_sha256=trusted.digest(original), selected=selected,
                    draft="8", recheck=lambda: "f"*64)

    def test_no_step_or_no_records_remains_unknown_even_after_public_acceptance(self):
        self.incomplete()
        for stage in ("events-missing", "step-missing", "log-unavailable"):
            def load(path, **kwargs):
                result = self.github(path, **kwargs)
                if stage == "step-missing" and path.endswith("/jobs"):
                    result["jobs"][0]["steps"] = []
                return result
            error = VerificationError("private") if stage == "log-unavailable" else None
            with patch.object(oidc, "github", side_effect=load), patch.object(
                    issuer, "local_log", side_effect=error, return_value=b""):
                rows = trusted.collect_round(self.inspection())["events"]
            report = main_progress.status(**self.report_args(rows))
            self.assertEqual([p["status"] for p in report["packages"]], ["unknown", "blocked", "unknown"])
            self.assertEqual((report["cliStarts"], report["confirmedStarts"], report["httpCount"]), (None, 0, None))
            self.assertEqual(report["firstFailure"]["reason"], stage)
            self.assertIsNone(trusted.push.remaining_starts(rows, self.grant, rows[0]["authorizationSha256"]))
            self.assertNotIn("private", str(rows))
            with self.assertRaisesRegex(trusted.push.version.Blocked, "unknownBudget"):
                self.retry(rows, (1,))
            facts = main_progress.Review(self.pin, "a"*64, verified=(1, 2, 3), consumed=True)
            checked = main_progress.status(**self.report_args(rows), review=facts)
            self.assertEqual((checked["exitCode"], checked["cliStarts"], checked["attempts"]), (0, None, []))
        self.assertEqual(len(self.writes), 1)
        self.assertFalse(self.requests or self.commands)

    def test_only_proved_skipped_step_can_retry_under_live_write_grant(self):
        self.incomplete()
        def load(path, **kwargs):
            result = self.github(path, **kwargs)
            if path.endswith("/jobs") and path.startswith("actions/runs/101/"):
                result["jobs"][0]["steps"][0]["conclusion"] = "skipped"
            return result
        with patch.object(oidc, "github", side_effect=load):
            rows = trusted.collect_round(self.inspection())["events"]
            report = main_progress.status(**self.report_args(rows))
            self.assertEqual((report["cliStarts"], report["runs"][0]["outcome"]), (0, "notStarted"))
            self.assertEqual([p["stage"] for p in report["packages"]], ["step-skipped", "plan", "step-skipped"])
            with self.assertRaisesRegex(trusted.push.version.Blocked, "explicitRerun"):
                self.dispatch()
            sent = self.finish(self.retry(rows, (3,)))
            self.assertEqual([e["sequence"] for e in sent if e["event"] == "start"], [3])
            self.assertEqual(len(self.commands), 1)
            self.time += 21600
            with self.assertRaisesRegex(trusted.push.version.Blocked, "budget"):
                self.retry(rows + sent, (1,))
            self.assertEqual(len(self.writes), 2)

    def test_partial_tail_preserves_known_and_reserves_unproved_attempts(self):
        self.finish(self.dispatch(maxStarts=3))
        self.logs["1101"] = b"\n".join(self.logs["1101"].splitlines()[:4])
        rows = trusted.collect_round(self.inspection())["events"]
        report = main_progress.status(**self.report_args(rows))
        self.assertEqual([p["status"] for p in report["packages"]], ["accepted", "unknown", "unknown"])
        self.assertEqual((report["confirmedStarts"], report["cliStarts"]), (1, None))
        self.assertEqual(report["firstFailure"]["reason"], "missing-stop")
        self.time += 3600
        with self.assertRaisesRegex(trusted.push.version.Blocked, "budget"):
            self.retry(rows, (2,))
        self.assertEqual(len(self.writes), 1)

    def test_proved_failure_before_start_and_mismatched_selection(self):
        binding = self.incomplete()
        inputs = self.writes[0]["inputs"]
        base = self.inspection().scope | dict(runId=binding["runId"], executionCommit=self.head, at=self.time)
        rows = [base | dict(event="open", selected=[1, 3], rerun=False, index=0),
                base | dict(event="stop", outcome="interrupted", reason="credential", index=1)]
        self.logs["1101"] = b"\n".join((self.start + " " + trusted.MARKER + trusted.push._line(r)).encode()
                                      for r in rows)
        self.assertEqual(trusted.collect_round(self.inspection())["events"], rows)
        report = main_progress.status(**self.report_args(rows))
        self.assertEqual((report["cliStarts"], report["firstFailure"]["reason"]), (0, "credential"))
        path = self.state / (inputs["round_id"] + ".json")
        other = json.loads(inputs["selection"]) | dict(selected=[1])
        path.write_bytes(trusted.encode(inputs | dict(selection=trusted.push._line(other))))
        with self.assertRaisesRegex(trusted.push.version.Blocked, "selection"):
            trusted.collect_round(self.inspection())
        self.assertFalse(self.requests or self.commands)

    def test_lost_dispatch_response_must_be_resolved_by_round(self):
        with patch.object(channel, "github_write", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            self.dispatch()
        with self.assertRaisesRegex(trusted.push.version.Blocked, "inflight"):
            self.dispatch()
        self.assertFalse(self.writes or self.requests or self.commands)

    def test_missing_grant_history_cannot_restore_budget(self):
        self.finish(self.dispatch(trusted.push.Selection(self.pin, (1,)), maxStarts=1))
        self.logs["1101"] = b""
        with self.assertRaisesRegex(trusted.push.version.Blocked, "history"):
            self.dispatch(trusted.push.Selection(self.pin, (3,), rerun=True), maxStarts=1)
        self.assertEqual(len(self.writes), 1)


class MainWorkflowTests(unittest.TestCase):
    def test_separate_first_job_and_shared_concurrency(self):
        config = json.loads(subprocess.check_output(
            ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
            input=(stable.ROOT / trusted.push.WORKFLOW).read_text(), text=True))
        self.assertEqual(config["concurrency"], {"group": "nuget-r5", "cancel-in-progress": False})
        self.assertEqual(list(config["jobs"]), [trusted.push.JOB])
        job = config["jobs"][trusted.push.JOB]
        self.assertEqual(job["environment"], "nuget-r5")
        self.assertIn("github.run_attempt == '1'", job["if"])
        self.assertEqual(job["steps"][-1]["run"], "python3 -ESB eng/release_main_hosted.py")
        self.assertEqual(job["steps"][-1]["name"], trusted.STEP)
        self.assertEqual(job["steps"][0]["with"], {"ref": "${{ github.sha }}", "fetch-depth": 0,
                                                   "persist-credentials": False})
        self.assertEqual(job["permissions"], {"actions": "read", "contents": "write", "id-token": "write"})
