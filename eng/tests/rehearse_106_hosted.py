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


class Offline(base.Services):
    def __init__(self, case):
        super().__init__(case)
        self.release = case.release
        self.assets = {name: {"name": name, "id": str(301 + i), "size": row["bytes"], "state": "uploaded",
                              "digest": "sha256:" + row["sha256"]}
                       for i, (name, row) in enumerate(self.release.items.items())}
        self.gitlinks = self.release.links.copy()
        self.login_ok = True
        self.workflow_sha = subprocess.check_output(["git", "hash-object", stable.login.WORKFLOW],
                                                     cwd=ROOT, text=True).strip()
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
        if endpoint.startswith("contents/"):
            return {"type": "file", "sha": self.workflow_sha}
        if endpoint == "releases/" + base.DRAFT:
            return super().github(endpoint) | {"prerelease": False, "target_commitish": HEAD}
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
                if login and name == active and not self.login_ok:
                    rows[2]["conclusion"] = "skipped"
                jobs.append({"id": int(run_id) * 10 + i, "name": name, "conclusion": result,
                             "status": "completed", "steps": rows})
            return {"total_count": len(jobs), "jobs": jobs}
        return super().github(endpoint, **options)

    def transport(self, host, method, path, headers, body, accepted):
        self.writes.append(method)
        if host == "api.github.com":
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
        self.case.assertEqual((host, method), ("www.nuget.org", "PUT"))
        item = self.release.item(self.inputs[self.case.run_id]["archive"])
        symbols = item["kind"] == "snupkg"
        self.case.assertEqual(path, "/api/v2/symbolpackage" if symbols else "/api/v2/package")
        self.case.assertEqual(accepted, {201} if symbols else {201, 202})
        boundary = headers["Content-Type"].split("boundary=")[1].encode()
        prefix = (b'--' + boundary + b'\r\nContent-Disposition: form-data; name="package"; filename="package.nupkg"'
                  b'\r\nContent-Type: application/octet-stream\r\n\r\n')
        original = (self.case.bundle / item["path"]).read_bytes()
        self.case.assertTrue(body == prefix + original + b"\r\n--" + boundary + b"--\r\n")
        self.pushes.append(item["fileName"])
        self.log(simulated=True, archive=item["fileName"], sha256=item["sha256"], sequence=item["sequence"])
        if self.push_lost:
            raise TimeoutError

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
        self.observations["symbols"] = self.observations.get(url.split("/")[-1].lower())
        return super().get(url, headers)


class Exercise(unittest.TestCase):
    checkout_commit = HEAD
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
            self.assertEqual(self.cli("plan", "--archive", name, "--workflow-commit", HEAD, "--login-run", "100",
                "--draft-id", base.DRAFT, "--asset-id", self.services.assets[name]["id"],
                "--tag-commit", HEAD, "--tag-object", base.TAG_OBJECT), 0)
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
        env = {"GITHUB_RUN_ID": self.run_id, "RUNNER_TEMP": str(directory), "GITHUB_EVENT_PATH": str(event),
               "GITHUB_REPOSITORY": oidc.REPO, "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
               "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_JOB": stable.MODE, "GITHUB_SHA": HEAD,
               "GITHUB_WORKFLOW_SHA": HEAD, "GITHUB_WORKFLOW_REF": f"{oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main"}
        if action == "push":
            env["NUGET_API_KEY"] = "offline"
        with patch.dict(os.environ, env | extra), patch.object(subprocess, "check_output", side_effect=lambda cmd, **kw:
                HEAD if cmd[1] == "rev-parse" else self.services.workflow_sha):
            return self.cli(action)

    def check(self, item, *args):
        return self.cli("reconcile", "--work", self.work, "--archive", item["fileName"], *args)

    def test_all(self):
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
        self.assertEqual(self.services.writes, ["POST", "PATCH", "PUT"] * 52)
        self.assertEqual([row["status"] for row in self.ledger().records], ["verified"] * 52)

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
        self.assertEqual(s.writes, ["POST", "PATCH", "PUT"])
        s.assets[item["fileName"]]["id"] = "999"
        self.assertEqual(self.submit(self.items[1]), 1)
        s.assets[item["fileName"]]["id"] = "301"
        del s.observations[public.package_url(item["id"], item["version"])]
        self.assertEqual(self.submit(self.items[1]), 1)
        self.assertEqual(s.writes, ["POST", "PATCH", "PUT"])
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
