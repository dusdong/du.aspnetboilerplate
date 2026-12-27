#!/usr/bin/env python3
"""用真实定稿字节走正式入口。隔离进程环境，所有外部服务、验签、调试器和 HTTPS 连接均为替身。"""

from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import rehearse_next_major_hosted as base
import publish_106_stable as stable
import next_major_public as public
import r5_oidc as oidc
from verify import ROOT, sha256

HEAD = "6" * 40
TAG = "7" * 40


class Offline(base.Services):
    def __init__(self, case):
        super().__init__(case)
        self.release = case.release
        self.assets = {name: {"name": name, "id": str(301 + i), "size": row["bytes"], "state": "uploaded",
                              "digest": "sha256:" + row["sha256"]}
                       for i, (name, row) in enumerate(self.release.items.items())}
        self.head = HEAD
        self.logins = {"100": HEAD, "101": base.ADVANCED}
        self.links = {TAG: stable.login.GITLINKS, HEAD: stable.login.EXECUTION_GITLINKS,
                      base.ADVANCED: stable.login.EXECUTION_GITLINKS}
        self.login_ok = True
        self.workflow_sha = subprocess.check_output(["git", "hash-object", stable.login.WORKFLOW],
                                                     cwd=ROOT, text=True).strip()
        self.sender_sha = stable.HISTORICAL_SENDER_BLOB
        self.failure_status = None
        self.steps = {}
        self.completed = {}
        self.writes = []

    def run_record(self, run_id):
        login = run_id in self.logins
        title = oidc.run_title(stable.login.MODE if login else stable.MODE,
                               "" if login else self.inputs[run_id]["intent"], self.release.batch)
        return super().run_record(run_id) | {"actor": {"login": oidc.OWNER}, "display_title": title,
            "status": "completed" if login or run_id in self.completed else "in_progress",
            "conclusion": "success" if login else self.completed.get(run_id)}

    def github(self, endpoint, *, method="GET", **options):
        self.case.assertEqual(method, "GET")
        if endpoint.startswith("git/commits/"):
            commit = endpoint.split("/")[-1]
            return {"sha": commit, "tree": {"sha": commit}}
        if endpoint.startswith("git/trees/"):
            tree = endpoint.split("/")[-1]
            return {"sha": tree, "truncated": False,
                    "tree": [{"path": path, "sha": commit, "mode": "160000", "type": "commit"}
                             for path, commit in self.links[tree].items()]}
        if endpoint == f"compare/{TAG}...{HEAD}?per_page=1":
            return {"status": "ahead", "merge_base_commit": {"sha": TAG}}
        if endpoint.startswith("contents/eng/publish_106_stable.py?ref="):
            return {"type": "file", "sha": self.sender_sha}
        if endpoint.startswith("contents/"):
            return {"type": "file", "sha": self.workflow_sha}
        if endpoint == "releases/" + base.DRAFT:
            return super().github(endpoint) | {"prerelease": False, "target_commitish": TAG}
        if endpoint.startswith("actions/runs/"):
            run_id = endpoint.split("/")[2]
            if not endpoint.endswith("/jobs"):
                return self.run_record(run_id)
            login = run_id in self.logins
            active = stable.login.MODE if login else stable.MODE
            steps = stable.LOGIN_STEPS if login else stable.PUSH_STEPS
            jobs = []
            for i, name in enumerate((oidc.JOB, stable.MODE, stable.login.MODE)):
                result = self.run_record(run_id)["conclusion"] if name == active else "skipped"
                rows = [{"name": step, "conclusion": result if step == steps[-1] else "success",
                         "status": "completed"} for step in steps] if name == active else []
                if name == stable.MODE and run_id in self.steps:
                    rows = self.steps[run_id]
                if login and name == active and not self.login_ok:
                    rows[2]["conclusion"] = "skipped"
                jobs.append({"id": int(run_id) * 10 + i, "name": name, "conclusion": result,
                             "status": "completed", "steps": rows, "run_id": int(run_id), "run_attempt": 1,
                             "head_sha": self.run_record(run_id)["head_sha"]})
            return {"total_count": len(jobs), "jobs": jobs}
        return super().github(endpoint, **options)

    def transport(self, host, method, path, headers, body, accepted):
        self.writes.append(method)
        if host == "api.github.com":
            self.case.assertFalse(any(name.lower().startswith("x-nuget") for name in headers))
            data = json.loads(body)
            endpoint = path.removeprefix("/repos/" + oidc.REPO + "/")
            if method == "POST":
                self.case.assertEqual(endpoint, stable.hosted.DISPATCH_PATH)
                binding = self.case.ledger().records[-1]["binding"]
                self.case.assertEqual(data, {"ref": "main", "inputs": stable.hosted.event_inputs(binding)
                                            | {"mode": stable.MODE}})
                self.case.assertNotIn("runId", binding)
                run_id = str(500 + len(self.inputs))
                self.inputs[run_id] = data["inputs"]
                self.run_heads[run_id] = self.head
                if self.dispatch_lost:
                    raise TimeoutError
                return {"workflow_run_id": run_id}
            self.case.assertTrue(self.case.ledger().records[-1]["permitAttempted"])
            return super().github(endpoint, method=method, data=data)
        raise AssertionError("禁止直接 HTTP 上传")

    def process(self, command, *args, **kwargs):
        self.case.assertEqual(command[0], "dotnet")
        if command == ["dotnet", "--version"]:
            return super().process(command, *args, **kwargs)
        self.case.assertEqual(command[:3], ["dotnet", "nuget", "push"])
        item = self.release.item(self.inputs[self.case.run_id]["archive"])
        path = Path(command[3])
        self.case.assertEqual(path.name, item["fileName"])
        self.case.assertEqual(self.case.ledger().records[-1]["binding"]["uploadSha256"], item["sha256"])
        self.case.assertTrue(path.read_bytes() == (self.case.bundle / item["path"]).read_bytes())
        self.writes.append("PUSH")
        self.log(simulated=True, archive=path.name, sha256=sha256(path), sequence=item["sequence"],
                 fileBytes=path.stat().st_size, source=public.NUGET_SOURCE, noSymbols="--no-symbols" in command)
        result = super().process(command, *args, **kwargs)
        if self.failure_status:
            result.stdout = result.stdout.replace("Created", str(self.failure_status))
            result.returncode = 1
        return result

    def expose(self, item):
        name = item["id"]
        package = self.release.packages[name]
        with ZipFile(self.case.bundle / item["path"]) as archive:
            if item["kind"] == "snupkg":
                self.observations[Path(package["pdb"]["path"]).name.lower()] = archive.read(package["pdb"]["path"])
            else:
                data = BytesIO()
                with ZipFile(data, "w") as signed:
                    for member in archive.infolist():
                        signed.writestr(member, archive.read(member))
                    signed.writestr(public.SIGNATURE, base.SIGNATURE_BYTES)
                self.observations[public.package_url(name, item["version"])] = data.getvalue()

    def get(self, url, headers=None):
        if url.startswith("https://www.nuget.org/api/v2/symbolpackage/"):
            self.log(nuget=url, status=404)
            return {"url": url, "effectiveUrl": url, "httpStatus": 404}, None
        self.observations["symbols"] = self.observations.get(url.split("/")[-1].lower())
        return super().get(url, headers)


class Exercise(unittest.TestCase):
    checkout_commit = TAG
    version = public.MIT14

    def setUp(self):
        self.directory = self.evidence / self._testMethodName
        self.directory.mkdir()
        self.work = self.directory / "records"
        self.work.mkdir()
        original = stable.Release.__init__

        def simulated(release):
            original(release)
            release.identity["scope"] = "offline-106-simulation"

        self.enterContext(patch.object(stable.Release, "__init__", simulated))
        self.release = stable.Release()
        self.services = s = Offline(self)
        self.enterContext(patch.object(oidc, "github", s.github))
        self.enterContext(patch.object(stable, "request_once", s.transport))
        self.enterContext(patch.object(public, "OfficialNuGet", s.gallery))
        self.enterContext(patch.object(public.Dotnet, "signature", side_effect=s.signature))
        self.enterContext(patch.object(public.Dotnet, "symbol", side_effect=lambda work, dll, pdb=None: {
            "name": dll.with_suffix(".pdb").name, "checksum": "offline", "guid": "offline"}))
        verify_symbols = public.verify_symbols

        def symbols(client, dotnet, work, archive, asset, expected, record):
            if asset == "lib/net8.0/AutoMapper.dll":
                # 定稿交接只含引擎签后主包，旧符号单列模拟。新件始终核实际 PDB。
                self.assertEqual(expected, public.OLD_PDB)
                record.update(simulated=True, pdbSha256=expected)
                return
            return verify_symbols(client, dotnet, work, archive, asset, expected, record)

        self.enterContext(patch.object(public, "verify_symbols", symbols))
        self.enterContext(patch.object(stable.time, "sleep"))
        self.items = list(self.release.items.values())
        engine = public.OLD_NAME
        s.observations[public.package_url(engine, public.OLD_VERSION)] = (
            self.bundle / "feed" / f"{engine}.{public.OLD_VERSION}.nupkg").read_bytes()

    def ledger(self):
        return stable.Ledger(self.release, self.work)

    def cli(self, *args):
        return stable.main(list(map(str, args)))

    def submit(self, item):
        name = item["fileName"]
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(self.cli("plan", "--archive", name, "--workflow-commit", self.services.head,
                "--login-run", "100" if self.services.head == HEAD else "101",
                "--draft-id", base.DRAFT, "--asset-id", self.services.assets[name]["id"],
                "--tag-commit", TAG, "--tag-object", base.TAG_OBJECT), 0)
        path = self.directory / (name + ".json")
        path.write_text(output.getvalue())
        return self.cli("submit", "--work", self.work, "--bundle", self.bundle, "--versions", self.versions,
                        "--approval", path, "--approval-sha256", sha256(path))

    def runner(self, action, **extra):
        self.run_id = next(reversed(self.services.inputs))
        directory = self.directory / self.run_id
        directory.mkdir(exist_ok=True)
        event = directory / "event.json"
        event.write_text(json.dumps({"inputs": self.services.inputs[self.run_id]}))
        head = self.services.run_heads[self.run_id]
        env = {"GITHUB_RUN_ID": self.run_id, "RUNNER_TEMP": str(directory), "GITHUB_EVENT_PATH": str(event),
               "GITHUB_REPOSITORY": oidc.REPO, "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
               "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_JOB": stable.MODE, "GITHUB_SHA": head,
               "GITHUB_WORKFLOW_SHA": head, "GITHUB_WORKFLOW_REF": f"{oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main"}
        if action == "push":
            env["NUGET_API_KEY"] = "offline"
        with patch.dict(os.environ, env | extra), patch.object(subprocess, "check_output", side_effect=lambda cmd, **kw:
                head if cmd[1] == "rev-parse" else self.services.workflow_sha), \
                patch.object(subprocess, "run", self.services.process):
            return self.cli(action)

    def check(self, item, *args):
        return self.cli("reconcile", "--work", self.work, "--archive", item["fileName"], *args)

    def test_all(self):
        # 仅回放交付前原 52 件历史路径。现行入口无此开关，另测禁发及混合前缀。
        def historical_prefix(book):
            return all(row["status"] == "verified" for row in book.records)

        with patch.object(stable.Release, "permit_new", return_value=None), \
                patch.object(stable.Ledger, "complete_prefix", historical_prefix):
            self.historical_52()

    def historical_52(self):
        for item in self.items:
            with self.subTest(name=item["fileName"]):
                self.assertEqual(self.submit(item), 0)
                for action in ("prepare", "check-write", "push"):
                    self.assertEqual(self.runner(action), 0)
                self.services.completed[self.run_id] = "success"
                if item["sequence"] <= 2:
                    self.assertEqual(self.check(item), 2)
                    self.assertEqual(self.submit(item), 1)
                self.services.expose(item)
                self.assertEqual(self.check(item), 0)
                if item["sequence"] <= 2:
                    self.assertEqual(self.submit(item), 1)
                    self.assertEqual(self.check(item), 0)
            if len(self.services.pushes) != item["sequence"]:
                break
        self.assertEqual(self.services.pushes, list(self.release.items))
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"] * 52)
        self.assertEqual([row["status"] for row in self.ledger().records], ["verified"] * 52)

    def test_current(self):
        from test_existing_106 import Session, isolated
        # 验收新顺序时只替换取证和手工输入。标准件使用原演练实际定稿及同一受控 CLI。
        self.revision = self.bundle
        isolated(self)
        expected = []
        for item in self.items:
            n = item["sequence"]
            if n in (3, 4, 13, 14):
                self.assertTrue(self.release.target_absent(item, {"status": "pending",
                    "symbols" if n % 2 == 0 else "main": {"observations": [{"httpStatus": 404}]}}))
                before = self.services.writes.copy()
                values = self.ledger().records[0]["binding"] | {"fileName": item["fileName"]}
                old = self.release.historical_approval(values)
                file = self.directory / f"old-{n}.json"
                file.write_bytes(stable.encoded(old))
                self.assertEqual(self.cli("submit", "--work", self.work, "--bundle", self.bundle,
                    "--versions", self.versions, "--approval", file, "--approval-sha256", sha256(file)), 1)
                with self.assertRaises(stable.VerificationError):
                    self.release.approval(values)
                if n in (3, 4):
                    Session(self, n).complete()
                else:
                    Session(self, n, "seal").complete()
                    self.assertEqual(len(self.ledger().records), n - 1)
                    Session(self, n, "link").complete()
                self.assertEqual(self.services.writes, before)
                self.assertEqual(self.check(item), 1)
            else:
                self.assertEqual(self.submit(item), 0)
                if n == 5:
                    self.assertEqual(self.submit(self.items[5]), 1)
                for action in ("prepare", "check-write", "push"):
                    self.assertEqual(self.runner(action), 0)
                self.services.completed[self.run_id] = "success"
                self.services.expose(item)
                self.assertEqual(self.check(item), 0)
                expected.append(item["fileName"])
            self.assertEqual(len(self.ledger().records), n)
        self.assertEqual(self.services.pushes, expected)
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"] * 48)
        self.assertTrue(self.ledger().complete_prefix())
        self.assertEqual([row["sequence"] for row in self.ledger().records if "recordType" in row], [3, 4, 13, 14])

    def test_wrong_material_or_occupied(self):
        item = self.items[0]
        s = self.services
        with patch.object(s, "tag_object", "9" * 40):
            self.assertEqual(self.submit(item), 1)
        with patch.dict(s.assets[item["fileName"]], {"size": 0}):
            self.assertEqual(self.submit(item), 1)
        s.expose(item)
        self.assertEqual(self.submit(item), 1)
        approval = self.directory / (item["fileName"] + ".json")
        options = ("submit", "--work", self.work, "--bundle", self.bundle, "--versions", self.versions,
                   "--approval", approval, "--approval-sha256")
        self.assertEqual(self.cli(*options, "0" * 64), 1)
        altered = stable.load(approval)
        altered["manifestSha256"] = "f" * 64
        approval.write_bytes(stable.encoded(altered))
        self.assertEqual(self.cli(*options, sha256(approval)), 1)
        self.assertEqual(self.ledger().records, [])
        self.assertEqual(s.writes, [])

    def delayed_identity(self, unavailable, expected_reads, permitted):
        reads = []

        def github(endpoint, **options):
            if endpoint == "actions/runs/500/attempts/1":
                reads.append(endpoint)
                self.assertEqual(options, {"timeout": 4, "include_status": True})
                self.assertEqual(self.ledger().records[0]["binding"]["runId"], "500")
                self.assertEqual(self.services.writes, ["POST"])
                if len(reads) <= unavailable:
                    raise oidc.GitHubHTTPError(404, endpoint)
            return self.services.github(endpoint, **options)

        with patch.object(oidc, "github", github):
            self.assertEqual(self.submit(self.items[0]), 0 if permitted else 1)
            self.assertEqual(self.submit(self.items[0]), 1)
        self.assertEqual(len(reads), expected_reads)
        self.assertEqual(self.services.writes, ["POST", "PATCH"] if permitted else ["POST"])
        self.assertIs(self.ledger().records[0]["permitAttempted"], permitted)

    def test_first_identity_delayed(self):
        self.delayed_identity(unavailable=1, expected_reads=2, permitted=True)

    def test_first_identity_missing(self):
        self.delayed_identity(unavailable=5, expected_reads=5, permitted=False)

    def failed_attempt(self):
        item = self.items[0]
        self.assertEqual(self.submit(item), 0)
        self.assertEqual(self.runner("prepare"), 0)
        self.assertEqual(self.runner("check-write"), 0)
        with patch.object(self.services, "push_lost", True):
            self.assertEqual(self.runner("push"), 1)
        self.services.completed[self.run_id] = "failure"
        self.assertEqual(self.check(item), 2)
        self.prior, = self.ledger().records
        self.old_label = self.services.assets[item["fileName"]]["label"]
        self.services.head = base.ADVANCED
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"])

    def synthetic_proof(self, outcome="not-accepted", source="nuget.org-support", reference=None):
        # 只针对当前测试刚创建的模拟意向，不能接受真实账本。
        prior = self.prior
        self.assertEqual(prior["binding"]["scope"], "offline-106-simulation")
        ticket = prior["binding"]["intent"]
        self.old_receipt = self.work / prior["receipt"] / prior["observation"] / "result.json"
        facts = stable.load(self.old_receipt)["facts"]
        folder = self.directory / (("existing-" if outcome == "existing" else "recovery-") + ticket)
        folder.mkdir()
        self.reference = folder / (ticket + ".txt")
        self.reference.write_text(reference or "仅模拟独立核实记录 " + outcome + ticket)
        extra = {"otherChannelsExcluded": True} if outcome == "not-sent" else {}
        self.proof = folder / "proof.json"
        self.proof.write_bytes(stable.encoded({"binding": prior["binding"], "facts": facts, "runAttempt": 1,
            "approvalSha256": prior["approvalSha256"], "receiptSha256": prior["receiptSha256"],
            "outcome": outcome, "source": source, "reference": self.reference.name, **extra,
            "referenceSha256": sha256(self.reference)}))
        self.proof_sha = sha256(self.proof)

    def plan_recovery(self, *args, head=base.ADVANCED, login="101"):
        output = StringIO()
        with redirect_stdout(output):
            result = self.cli("plan", "--archive", self.items[0]["fileName"], "--workflow-commit", head,
                              "--login-run", login, "--draft-id", base.DRAFT, "--asset-id", "301",
                              "--tag-commit", TAG, "--tag-object", base.TAG_OBJECT, "--work", self.work, *args)
        if result == 0:
            self.approval = self.directory / "recovery.json"
            self.approval.write_text(output.getvalue())
            self.approved = sha256(self.approval)
        return result

    def recover(self):
        return self.cli("submit", "--work", self.work, "--bundle", self.bundle, "--versions", self.versions,
                        "--approval", self.approval, "--approval-sha256", self.approved,
                        "--not-accepted-sha256", self.proof_sha)

    def start_recovery(self):
        self.failed_attempt()
        self.synthetic_proof()
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 0)

    def skipped_push(self, permitted):
        s = self.services
        item = self.items[0]
        with patch.object(s, "dispatch_lost", not permitted):
            self.assertEqual(self.submit(item), 0 if permitted else 1)
        s.completed["500"] = "failure"
        steps = ["Set up job", *stable.PUSH_STEPS, "Post 准备 NuGet CLI", "Post " + stable.CHECKOUT, "Complete job"]
        values = ["success"] * 3 + ["failure"] + ["skipped"] * 4 + ["success"] * 3
        s.steps["500"] = [{"name": name, "status": "completed", "conclusion": value}
                          for name, value in zip(steps, values, strict=True)]
        self.assertEqual(self.check(item), 2)
        self.prior, = self.ledger().records
        s.head = base.ADVANCED
        jobs = s.github("actions/runs/500/attempts/1/jobs")
        self.synthetic_proof("not-sent", "github-actions", stable.encoded(jobs).decode())
        proof = stable.load(self.proof)
        rows = s.steps["500"]
        for wrong in (rows[:7] + rows[8:], rows + [rows[7]], rows + [rows[0] | {"name": "extra"}],
                      [row | {"conclusion": "cancelled"} if row == rows[7] else row for row in rows],
                      [row | {"conclusion": "timed_out"} if row == rows[3] else row for row in rows]):
            with patch.dict(s.steps, {"500": wrong}):
                self.reference.write_bytes(stable.encoded(s.github("actions/runs/500/attempts/1/jobs")))
                self.proof.write_bytes(stable.encoded(proof | {"referenceSha256": sha256(self.reference)}))
                self.assertEqual(self.plan_recovery("--not-accepted-sha256", sha256(self.proof)), 1)
        self.reference.write_bytes(stable.encoded(jobs))
        self.proof.write_bytes(stable.encoded(proof | {"otherChannelsExcluded": False}))
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", sha256(self.proof)), 1)
        self.proof.write_bytes(stable.encoded(proof))
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 0)
        asset = s.assets[item["fileName"]]
        self.assertEqual(stable.load(self.approval)["recovery"]["priorPermit"], asset.get("label", ""))
        for wrong in (False, "" if permitted else stable.permit(self.prior["binding"])):
            with patch.dict(asset, {"label": wrong}):
                self.assertEqual(self.recover(), 1)
        before = ["POST", "PATCH"] if permitted else ["POST"]
        self.assertEqual(s.writes, before)
        self.assertEqual(self.recover(), 0)
        self.assertEqual(self.recover(), 1)
        for action in ("prepare", "check-write", "push"):
            self.assertEqual(self.runner(action), 0)
        s.completed[self.run_id] = "success"
        s.expose(item)
        self.assertEqual(self.check(item), 0)
        self.assertEqual(self.check(item), 0)
        self.assertEqual(s.writes, before + ["POST", "PATCH", "PUSH"])

    def test_skipped_without_permit(self):
        self.skipped_push(False)

    def test_skipped_after_permit(self):
        self.skipped_push(True)

    def refused_put(self, item, status):
        self.assertEqual(self.submit(item), 0)
        self.assertEqual(self.runner("prepare"), 0)
        self.assertEqual(self.runner("check-write"), 0)
        with patch.object(self.services, "failure_status", status), redirect_stdout(StringIO()) as output:
            self.assertEqual(self.runner("push"), 1)
        self.assertNotIn(stable.PUT_PREFIX, output.getvalue())
        line, = [line for line in output.getvalue().splitlines() if line.startswith("NUGET_CLI ")]
        fact = json.loads(line.removeprefix("NUGET_CLI "))
        target = "symbol-push" if item["kind"] == "snupkg" else "package-push"
        self.assertEqual(fact["requests"], [{"phase": target, "status": status}])
        self.assertNotEqual(fact["result"], "success")
        self.services.completed[self.run_id] = "failure"
        self.assertEqual(self.check(item), 2)
        self.prior = self.ledger().records[-1]
        self.services.head = base.ADVANCED
        return line + "\n"

    def test_protocol_history_is_read_only(self):
        cli = self.refused_put(self.items[0], 400)
        self.synthetic_proof(source="nuget.org-protocol", reference=cli)
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 1)
        # 按旧格式模拟已存回执。不能用历史协议行创建新计划或重新提交旧计划。
        old = self.prior["binding"]
        record = {k: old[k] for k in ("intent", "workflowCommit", "runId", "packageId", "packageVersion",
                                       "kind", "fileName", "uploadSha256")}
        record.update(runAttempt=1, bindingSha256=stable.digest(stable.encoded(old)).hexdigest(), method="PUT",
                      endpoint="https://www.nuget.org/api/v2/package", sendCalled=True, responseReceived=True,
                      httpStatus=400, outcome="protocol-rejected", mediaType="text/plain", encoding="utf-8",
                      contentLength=len(stable.PROTOCOL_REJECTION),
                      responseSha256=stable.digest(stable.PROTOCOL_REJECTION).hexdigest())
        line = stable.PUT_PREFIX + json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
        proof = stable.load(self.proof)
        for altered in (line + line, "HTTP 400", line.replace("https://www.", "https://api."),
                        line.replace("protocol-rejected", "unknown"), line.replace('"500"', '"501"')):
            with self.assertRaises(stable.VerificationError):
                stable.verify_historical_rejection(old, altered.encode())
        self.reference.write_text(line)
        self.proof.write_bytes(stable.encoded(proof | {"referenceSha256": sha256(self.reference)}))
        self.proof_sha = sha256(self.proof)
        ledger = self.ledger()
        approval = self.release.approval(old | {"workflowCommit": base.ADVANCED, "loginRun": "101"})
        link = ledger.recovery(self.prior, approval, self.proof_sha)
        ledger.check_prior_run(link)
        with patch.object(self.services, "sender_sha", "0" * 40), self.assertRaises(stable.VerificationError):
            ledger.check_prior_run(link)
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 1)
        self.approval = self.directory / "historical.json"
        self.approval.write_bytes(stable.encoded(approval | {"recovery": link}))
        self.approved = sha256(self.approval)
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"])

    def existing(self, item):
        s = self.services
        self.refused_put(item, 409)
        self.assertEqual(self.ledger().records[-1]["status"], "pending")
        s.expose(item)
        self.assertEqual(self.check(item), 1)
        self.prior = self.ledger().records[-1]
        self.assertEqual(self.prior["status"], "matched")
        self.synthetic_proof("existing", "nuget.org-publisher")
        self.assertEqual(self.check(item, "--proof", self.proof, "--proof-sha256", "0"*64), 1)
        self.assertEqual(self.check(item, "--proof", self.proof, "--proof-sha256", self.proof_sha), 0)
        entry = self.ledger().records[-1]
        result = stable.load(self.work / entry["receipt"] / entry["observation"] / "result.json")
        self.assertFalse(result["accepted"])
        self.assertEqual(result["existing"]["receiptSha256"], self.prior["receiptSha256"])
        self.assertEqual(self.check(item), 0)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"] * item["sequence"])
        self.reference.write_text("证明被替换")
        with self.assertRaises(stable.VerificationError):
            self.ledger()

    def test_existing_main(self):
        self.existing(self.items[0])

    def test_existing_symbols(self):
        item = self.items[0]
        self.assertEqual(self.submit(item), 0)
        for action in ("prepare", "check-write", "push"):
            self.assertEqual(self.runner(action), 0)
        self.services.completed[self.run_id] = "success"
        self.services.expose(item)
        self.assertEqual(self.check(item), 0)
        self.existing(self.items[1])

    def test_existing_historical_conflict(self):
        item = self.items[0]
        self.refused_put(item, 409)
        self.services.expose(item)
        self.assertEqual(self.check(item), 1)
        self.prior, = self.ledger().records
        self.synthetic_proof("existing", "nuget.org-publisher")
        with patch.dict(self.services.observations, {public.package_url(item["id"], item["version"]): b"wrong"}):
            self.assertEqual(self.check(item, "--proof", self.proof, "--proof-sha256", self.proof_sha), 1)
        self.assertEqual(self.ledger().records[0]["status"], "conflict")
        self.assertEqual(self.check(item), 1)
        self.assertEqual(self.ledger().records[0]["status"], "conflict")
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"])

    def test_recovery_needs_evidence(self):
        self.failed_attempt()
        before = sha256(self.work / "ledger.json")
        self.assertEqual(self.plan_recovery(), 1)
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", "0" * 64), 1)
        self.synthetic_proof()
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha, head=HEAD), 1)
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha, login="100"), 1)
        record = stable.load(self.proof)
        for wrong in ({"source": "self"}, {"outcome": "missing"}, {"runAttempt": 2},
                      {"facts": record["facts"] | {"jobId": "800"}}, {"approvalSha256": "b" * 64},
                      {"receiptSha256": "c" * 64}, {"reference": "../wrong.txt"},
                      {"binding": record["binding"] | {"runId": "800"}}, {"extra": True}):
            with self.subTest(key=next(iter(wrong))):
                self.proof.write_bytes(stable.encoded(record | wrong))
                self.assertEqual(self.plan_recovery("--not-accepted-sha256", sha256(self.proof)), 1)
        self.proof.write_bytes(stable.encoded(record))
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", "0" * 64), 1)
        self.reference.write_text("替换原件")
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 1)
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"])
        self.assertEqual(before, sha256(self.work / "ledger.json"))

    def test_manual_recovery_then_symbol(self):
        self.start_recovery()
        self.assertEqual(self.recover(), 0)
        self.assertEqual(self.recover(), 1)
        recovered, = self.ledger().records
        self.assertEqual(recovered["recovery"]["prior"], self.prior)
        self.assertEqual(recovered["recovery"]["priorPermit"], self.old_label)
        self.assertNotEqual(recovered["binding"]["intent"], self.prior["binding"]["intent"])
        self.assertNotEqual(recovered["binding"]["runId"], self.prior["binding"]["runId"])
        self.assertEqual(self.submit(self.items[1]), 1)
        for action in ("prepare", "check-write", "push"):
            self.assertEqual(self.runner(action), 0)
        self.services.completed[self.run_id] = "success"
        self.assertEqual(self.check(self.items[0]), 2)
        self.assertEqual(self.submit(self.items[1]), 1)
        self.services.expose(self.items[0])
        self.assertEqual(self.check(self.items[0]), 0)
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.submit(self.items[1]), 0)
        self.assertEqual(len(self.ledger().records), 2)
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"] * 2 + ["POST", "PATCH"])
        self.assertEqual(sha256(self.old_receipt), self.prior["receiptSha256"])
        self.reference.write_text("原始证据丢失")
        with self.assertRaises(stable.VerificationError):
            self.ledger()

    def test_recovery_identity_or_target_changed(self):
        self.start_recovery()
        item = self.items[0]
        s = self.services
        before = sha256(self.work / "ledger.json")
        with patch.object(self, "approved", "0" * 64):
            self.assertEqual(self.recover(), 1)
        approval = stable.load(self.approval)
        self.approval.write_bytes(stable.encoded(approval | {"recovery": approval["recovery"] | {"priorPermit": ""}}))
        with patch.object(self, "approved", sha256(self.approval)):
            self.assertEqual(self.recover(), 1)
        self.approval.write_bytes(stable.encoded(approval))
        for bad in ("", "wrong"):
            with patch.dict(s.assets[item["fileName"]], {"label": bad}):
                self.assertEqual(self.recover(), 1)
        with patch.dict(s.logins, {"101": HEAD}):
            self.assertEqual(self.recover(), 1)
        with patch.dict(s.completed, {"500": "success"}):
            self.assertEqual(self.recover(), 1)
        with patch.object(s, "head", HEAD):
            self.assertEqual(self.recover(), 1)
        with patch.object(s, "tag_object", "0" * 40):
            self.assertEqual(self.recover(), 1)
        with patch.dict(s.assets[self.items[1]["fileName"]], {"id": "9000"}):
            self.assertEqual(self.recover(), 1)
        s.expose(item)
        self.assertEqual(self.recover(), 1)
        self.assertEqual(before, sha256(self.work / "ledger.json"))
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"])

    def test_production_and_execution_gitlinks_are_separate(self):
        item = self.items[0]
        s = self.services
        production, execution = stable.login.GITLINKS, stable.login.EXECUTION_GITLINKS
        for commit, links in ((HEAD, production), (HEAD, execution | {"AutoMapper": "0" * 40}),
                              (HEAD, execution | {"aspnetboilerplate": "0" * 40}), (TAG, execution)):
            with self.subTest(commit=commit, links=links), patch.dict(s.links, {commit: links}):
                self.assertEqual(self.submit(item), 1)
        self.assertEqual(s.writes, [])
        self.assertEqual(self.submit(item), 0)
        self.assertEqual(self.ledger().records[0]["binding"]["gitlinks"], production)
        self.assertEqual(self.runner("prepare"), 0)
        with patch.dict(s.links, {HEAD: production}):
            self.assertEqual(self.runner("check-write"), 1)
        self.assertEqual(s.writes, ["POST", "PATCH"])

    def risk_decision(self):
        self.failed_attempt()
        self.synthetic_proof("risk-accepted", stable.RISK_SOURCE)
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 1)
        # 固定摘要只认真实原首件，仅在替身内换成本次模拟意向。
        self.enterContext(patch.object(stable, "RISK_BINDING",
                                       stable.digest(stable.encoded(self.prior["binding"])).hexdigest()))
        self.services.sender_sha = stable.RISK_SENDER_BLOB

    def test_risk_decision_recovers_original_once(self):
        self.risk_decision()
        s = self.services
        record = stable.load(self.proof)
        for wrong in ({"outcome": "not-accepted"}, {"source": "nuget.org-support"}, {"source": "maintainer"},
                      {"receiptSha256": "0" * 64}, {"extra": True}):
            with self.subTest(wrong=wrong):
                self.proof.write_bytes(stable.encoded(record | wrong))
                self.assertEqual(self.plan_recovery("--not-accepted-sha256", sha256(self.proof)), 1)
        self.proof.write_bytes(stable.encoded(record))
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 0)
        self.assertEqual(stable.load(self.approval)["recovery"]["source"], stable.RISK_SOURCE)
        for sender in (stable.HISTORICAL_SENDER_BLOB, "0" * 40):
            with patch.object(s, "sender_sha", sender):
                self.assertEqual(self.recover(), 1)
        with patch.object(self, "approved", "0" * 64):
            self.assertEqual(self.recover(), 1)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"])
        self.assertEqual(self.recover(), 0)
        self.assertEqual(self.recover(), 1)
        for action in ("prepare", "check-write", "push"):
            self.assertEqual(self.runner(action), 0)
        s.completed[self.run_id] = "success"
        s.expose(self.items[0])
        self.assertEqual(self.check(self.items[0]), 0)
        self.assertFalse(stable.load(self.old_receipt)["accepted"])
        self.assertEqual(self.submit(self.items[1]), 0)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"] * 2 + ["POST", "PATCH"])

    def test_risk_decision_stops_on_occupied_or_second_failure(self):
        self.risk_decision()
        s = self.services
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 0)
        s.expose(self.items[0])
        self.assertEqual(self.recover(), 1)
        s.observations.pop(public.package_url(self.items[0]["id"], self.items[0]["version"]))
        self.assertEqual(self.recover(), 0)
        self.assertEqual(self.runner("prepare"), 0)
        self.assertEqual(self.runner("check-write"), 0)
        with patch.object(s, "failure_status", 409):
            self.assertEqual(self.runner("push"), 1)
        s.completed[self.run_id] = "failure"
        self.assertEqual(self.check(self.items[0]), 2)
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.submit(self.items[1]), 1)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"] * 2)

    def test_recovery_prior_conflict_survives_later_missing(self):
        self.failed_attempt()
        item = self.items[0]
        self.services.expose(item)
        self.assertEqual(self.check(item), 1)
        del self.services.observations[public.package_url(item["id"], item["version"])]
        self.assertEqual(self.check(item), 2)
        self.prior, = self.ledger().records
        self.synthetic_proof()
        self.assertEqual(self.plan_recovery("--not-accepted-sha256", self.proof_sha), 1)
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH"])

    def test_recovery_label_changed_after_dispatch(self):
        self.start_recovery()
        asset = self.services.assets[self.items[0]["fileName"]]

        def changed(host, method, *args):
            self.assertEqual(method, "POST")
            result = self.services.transport(host, method, *args)
            asset["label"] = "changed"
            return result

        with patch.object(stable, "request_once", changed):
            self.assertEqual(self.recover(), 1)
        self.assertEqual(self.recover(), 1)
        self.assertEqual(asset["label"], "changed")
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH", "POST"])

    def test_recovery_dispatch_interrupted(self):
        self.start_recovery()
        self.services.dispatch_lost = True
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.check(self.items[0]), 1)
        self.assertEqual(self.ledger().records[-1]["binding"]["runId"], "501")
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUSH", "POST"])

    def test_recovery_second_failure(self):
        self.start_recovery()
        s = self.services
        s.permit_lost = True
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.runner("prepare"), 0)
        self.assertEqual(self.runner("check-write"), 0)
        s.push_lost = True
        self.assertEqual(self.runner("push"), 1)
        s.completed[self.run_id] = "failure"
        self.assertEqual(self.check(self.items[0]), 2)
        self.assertEqual(self.recover(), 1)
        self.assertEqual(self.submit(self.items[1]), 1)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"] * 2)
        self.old_receipt.write_text("{}")
        with self.assertRaises(stable.VerificationError):
            self.ledger()

    def test_interrupted(self):
        item = self.items[0]
        self.services.dispatch_lost = True
        self.assertEqual(self.submit(item), 1)
        self.assertEqual(self.submit(item), 1)
        self.assertEqual(self.check(item), 1)
        self.assertEqual(self.ledger().records[0]["binding"]["runId"], "500")
        self.assertEqual(self.services.writes, ["POST"])

    def test_stop_and_recover(self):
        s = self.services
        item = self.items[0]
        self.assertEqual(self.submit(self.items[1]), 1)
        s.login_ok = False
        self.assertEqual(self.submit(item), 1)
        s.login_ok = True
        s.permit_lost = True
        self.assertEqual(self.submit(item), 1)
        self.assertEqual(self.runner("prepare", GITHUB_RUN_ATTEMPT="2"), 1)
        self.assertEqual(self.runner("prepare"), 0)
        self.assertEqual(self.runner("push"), 1)
        s.head = "a" * 40
        self.assertEqual(self.runner("check-write"), 1)
        s.head = HEAD
        self.assertEqual(self.runner("check-write"), 0)
        s.push_lost = True
        self.assertEqual(self.runner("push"), 1)
        self.assertEqual(self.runner("push"), 1)
        s.completed[self.run_id] = "failure"
        self.assertEqual(self.check(item), 2)
        self.assertEqual(self.submit(item), 1)
        s.expose(item)
        self.assertEqual(self.check(item), 1)
        binding = self.ledger().records[-1]["binding"]
        reference = self.directory / (binding["intent"] + ".txt")
        reference.write_text("仅供离线演练")
        proof = self.directory / "proof.json"
        proof.write_text(json.dumps({"binding": binding, "source": "nuget.org-support", "outcome": "confirmed",
                                    "reference": reference.name, "referenceSha256": sha256(reference)}))
        self.assertEqual(self.check(item, "--proof", proof, "--proof-sha256", sha256(proof)), 0)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"])
        s.assets[item["fileName"]]["id"] = "999"
        self.assertEqual(self.submit(self.items[1]), 1)
        s.assets[item["fileName"]]["id"] = "301"
        del s.observations[public.package_url(item["id"], item["version"])]
        self.assertEqual(self.submit(self.items[1]), 1)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUSH"])
        (self.work / "legacy.json").write_text("{}")
        self.assertEqual(self.check(item), 1)


if __name__ == "__main__":
    Exercise.bundle, Exercise.versions, Exercise.evidence = [Path(arg).resolve() for arg in sys.argv[1:4]]
    Exercise.evidence.mkdir()
    run = subprocess.run

    def git_only(args, **kwargs):
        if args[0] != "git" or not (args[1] == "hash-object" or args[1:3] == ["--no-replace-objects", "-C"] and args[4] in ("cat-file", "ls-tree")):
            raise AssertionError("禁止外部进程")
        return run(args, **kwargs)

    with patch.dict(os.environ, {"PATH": "/usr/bin:/bin", "GH_TOKEN": "offline", "GIT_NO_LAZY_FETCH": "1",
            "GIT_ALLOW_PROTOCOL": "", "GIT_TERMINAL_PROMPT": "0", "HOME": str(Exercise.evidence)}, clear=True), \
            patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")), \
            patch.object(subprocess, "run", side_effect=git_only):
        unittest.main(argv=sys.argv[:1] + sys.argv[4:])
