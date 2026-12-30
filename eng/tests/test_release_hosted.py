"""不接触凭据、网络或正式目录。从工作流输入跑到 CLI 进程替身，再查首次作业。"""

from contextlib import redirect_stdout
from io import StringIO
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
    from release_hosted import stable, issuer, oidc, workflow, utc, VerificationError
    from test_106_continue import steps
    import release_consumption
    import release_scope
finally:
    del sys.path[:2]


HEAD, INTENT = "f" * 40, "a" * 32
START, END = "2026-12-30T00:00:00Z", "2026-12-30T01:30:00Z"
TERM = "2026-12-30T01:00:00.0000000Z"
ACCOUNT = channel.account


class HostedTests(unittest.TestCase):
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

    def test_main(self):
        self.assertEqual(self.send(15)["status"], "accepted")
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"])
        self.assertEqual(len(self.pushes), 1)
        self.assertIn("--no-symbols", self.pushes[0])
        self.assertFalse(self.channel.closed(self.items[15], INTENT, self.work))
        issuer.now.return_value = utc(END)
        self.assertTrue(self.channel.closed(self.items[15], INTENT, self.work))
        self.assertNotIn("offline", str(self.logs))
        with patch.object(stable, "write_durable_json", side_effect=AssertionError("不得覆盖原件")):
            self.assertEqual(self.channel.inspect(self.items[15], INTENT, self.work)["status"], "accepted")
            self.assertTrue(self.channel.closed(self.items[15], INTENT, self.work))
        self.logs["120"] = self.logs["120"].replace('"status":201', '"status":409')
        with self.assertRaises(VerificationError):
            self.channel.inspect(self.items[15], INTENT, self.work)

    def test_symbol_lost_patch_response(self):
        self.lost = True
        with self.assertRaisesRegex(VerificationError, "模拟放行"):
            self.send(16)
        self.assertEqual(self.channel.inspect(self.items[16], INTENT, self.work)["runId"], "12")
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"])
        self.assertEqual(len(self.pushes), 1)
        self.assertNotIn("--no-symbols", self.pushes[0])
        self.assertTrue(self.pushes[0][3].endswith(".snupkg"))

    def test_expired_revoked_old_or_altered(self):
        for n in (10, 12, 13, 14):
            with self.assertRaises(VerificationError):
                self.send(n)
            with self.assertRaises(VerificationError):
                channel.scope_input("/".join((channel.SCOPE, END, INTENT, Path(self.items[n]["path"]).name)))
        with patch.dict(self.items[15], sha256="d" * 64), self.assertRaises(VerificationError):
            self.send(15)
        with patch.object(issuer, "now", return_value=utc(END)), self.assertRaises(VerificationError):
            self.send(15)
        self.guard.side_effect = VerificationError("审批撤回")
        with self.assertRaisesRegex(VerificationError, "撤回"):
            self.send(15)
        self.assertEqual(self.writes, [])

    def test_no_patch_on_revoke(self):
        self.guard.side_effect = [None, None, None, VerificationError("停发")]
        with self.assertRaisesRegex(VerificationError, "停发"):
            self.send(15)
        self.assertEqual(self.writes, ["POST", "POST"])
        self.assertFalse(self.pushes)

    def test_absent_requires_all_relevant_404s(self):
        for n in (15, 16):
            for status in (404, 429):
                with patch.object(channel, "observation", side_effect=[dict(httpStatus=404), dict(httpStatus=status)]), \
                     patch.object(self.channel.release, "readback", return_value={
                         "status": "pending", "symbols": {"observations": [{"httpStatus": status}]}}):
                    result = self.channel.verify(self.items[n], self.root / f"test-{n}-{status}")
                    self.assertEqual(result["status"], "absent" if status == 404 else "failed")
        self.assertFalse(self.writes)

    def test_scope_serial_main_symbols(self):
        for n in (0, 1, 7):
            self.items[n]["prior"] = dict(state="reuse", sha256=self.items[n]["sha256"])
        audit = dict(materialsVerified=True, differences=[], items=self.items, sources=dict(executionCommit=HEAD),
                     manifestSha256=stable.MANIFEST_SHA, revisionManifestSha256="1" * 64)
        request = release_scope.request(audit, 15, 16, "22", END, isolated=False)

        def verify(item, work):
            issuer.now.return_value = utc("2026-12-30T01:05:00Z")
            visible = self.assets[Path(item["path"]).name].get("label", "").startswith("stable106:")
            return dict(status="verified" if visible else "absent")

        with patch.object(self.channel, "verify", side_effect=verify), \
             patch.object(release_scope, "datetime", wraps=channel.datetime) as clock:
            clock.now.return_value = utc(START)
            self.assets[Path(self.items[15]["path"]).name]["label"] = "held"
            with self.assertRaisesRegex(VerificationError, "放行标记"):
                release_scope.execute(audit, self.work, self.channel, request, request, lambda: None)
            self.assertFalse(release_scope.location(self.work, self.items[15]).exists())
            self.assets[Path(self.items[15]["path"]).name]["label"] = ""
            result = release_scope.execute(audit, self.work, self.channel, request, request, lambda: None)
            self.assertTrue(result["completed"])
            self.assertEqual(result["cost"]["dispatchAttempts"], 2)
            self.assertEqual([row["state"] for row in result["items"][15:17]], ["verified", "verified"])
            release_scope.execute(audit, self.work, self.channel, request, request, lambda: None)
        self.assertEqual(self.writes, ["POST", "POST", "PATCH"] * 2)
        self.assertEqual(len(self.pushes), 2)

    def test_dispatch_unconfirmed_never_permits(self):
        self.lost = "dispatch"
        with self.assertRaisesRegex(VerificationError, "模拟派发"):
            self.send(15)
        with self.assertRaisesRegex(VerificationError, "未证实原放行"):
            self.channel.inspect(self.items[15], INTENT, self.work)
        self.assertEqual(self.writes, ["POST", "POST"])
        self.assertFalse(self.pushes)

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
