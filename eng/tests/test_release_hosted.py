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
        if endpoint.startswith("actions/workflows/"):
            return dict(total_count=1, workflow_runs=[self.github(f"actions/runs/{self.n + 1}")])
        if endpoint.startswith("actions/runs?"):
            return dict(total_count=0, workflow_runs=[])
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
                    self.assertEqual(result["status"], "absent" if status == 404 else "pending")
        self.assertFalse(self.writes)

    def test_scope_serial_main_symbols(self):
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
            consume.return_value = dict(status="isolated")
            with self.assertRaisesRegex(VerificationError, "消费未通过"):
                self.channel.verify(self.items[15], self.root / "isolated")
        self.assertFalse(self.writes)
