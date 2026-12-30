"""不使用真实凭据或网络，核稳定单件模式、索引、登录及单次 CLI 放行契约。"""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish_106_stable as stable
import r5_oidc as oidc
from verify import ROOT, VerificationError


class StablePublishingTests(unittest.TestCase):
    def setUp(self):
        self.release = stable.Release()
        self.enterContext(patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")))

    def test_four_exclusive_jobs(self):
        workflow = json.loads(subprocess.check_output(
            ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
            input=(ROOT / stable.login.WORKFLOW).read_text(), text=True))
        jobs = workflow["jobs"]
        job = jobs[stable.MODE]
        self.assertEqual(set(jobs), {stable.MODE, stable.login.MODE, oidc.JOB, "stable-batch"})
        self.assertEqual(job["environment"], "nuget-r5")
        self.assertEqual(job["permissions"], {"actions": "read", "contents": "write", "id-token": "write"})
        self.assertEqual(set(job), {"permissions", "environment", "if", "runs-on", "timeout-minutes", "steps"})
        self.assertCountEqual([part.strip() for part in job["if"].split("&&")], [
            "github.repository == 'dusdong/du.aspnetboilerplate'", "github.event_name == 'workflow_dispatch'",
            "github.run_attempt == '1'", "github.ref == 'refs/heads/main'", "github.sha == inputs.workflow_commit",
            "inputs.mode == 'stable-publish'", *(f"inputs.{arg}" for arg in stable.hosted.INPUTS if arg != "workflow_commit")])
        steps = job["steps"]
        self.assertEqual(steps.pop(), {"name": stable.ISSUE_PUSH,
                            "if": "steps.prepare.outputs.exchange == 'issuer'",
                            "env": {"GH_TOKEN": "${{ github.token }}"},
                            "run": "python3 -B eng/stable_106_issuer.py"})
        self.assertEqual(steps[2].pop("id"), "prepare")
        for step in steps[3:]:
            self.assertEqual(step.pop("if"), "steps.prepare.outputs.exchange == 'legacy'")
        self.assertEqual([step["name"] for step in steps], stable.PUSH_STEPS)
        previous = {step["name"]: step for step in jobs[oidc.JOB]["steps"]}
        for i in (0, 3, 4):
            self.assertEqual(steps[i], previous[steps[i]["name"]])
        self.assertEqual(steps[1]["uses"], previous[steps[1]["name"]]["uses"])
        self.assertEqual(steps[1]["with"], previous[steps[1]["name"]]["with"])
        for i, command in ((2, "prepare"), (5, "check-write"), (6, "push")):
            env = {"GH_TOKEN": "${{ github.token }}"}
            if i == 6:
                env["NUGET_API_KEY"] = "${{ steps.nuget.outputs.NUGET_API_KEY }}"
            self.assertEqual(steps[i], {"name": steps[i]["name"], "env": env,
                                       "run": "python3 -B eng/publish_106_stable.py " + command})

    def test_preview_jobs(self):
        skipped = {"status": "completed", "conclusion": "skipped", "steps": []}
        old = {"name": oidc.JOB, "status": "completed"}
        jobs = [old, skipped | {"name": stable.login.MODE}, skipped | {"name": stable.MODE}]
        with patch.object(oidc, "github", return_value={"jobs": jobs, "total_count": 3}):
            self.assertEqual(oidc.workflow_job("1", workflow=stable.hosted.WORKFLOW), old)
            for mismatch in ({"steps": [{}]}, {"conclusion": "success"}, {"name": stable.login.MODE}):
                with self.subTest(mismatch=mismatch), self.assertRaises(VerificationError):
                    jobs[2] = skipped | {"name": stable.MODE} | mismatch
                    oidc.workflow_job("1", workflow=stable.hosted.WORKFLOW)

    def test_fixed_index_and_production(self):
        from release_plan import baseline
        graph, _ = baseline()
        pairs = list(self.release.items.values())
        self.assertEqual([row["sequence"] for row in pairs], list(range(1, 53)))
        self.assertEqual(set(self.release.packages), {p["id"] for p in graph["packages"]})
        self.assertEqual([p["id"] for p in graph["packages"] if p["source"] == "batch"],
                         [p["id"] for p in pairs[::2]])
        for package, main, pdb in zip([p for p in graph["packages"] if p["source"] == "batch"], pairs[::2], pairs[1::2]):
            name = package["id"]
            self.assertEqual((main["kind"], pdb["kind"], pdb["id"]), ("nupkg", "snupkg", name))
            self.assertEqual(main["dependencies"], {k: "[" + self.release.packages[k]["version"] + "]"
                                                    for k in package["requires"]})
            self.assertEqual(pdb["dependencies"], {name: "[" + main["version"] + "]"})
            self.assertEqual(self.release.packages[name]["baseCommit"], stable.login.GITLINKS[
                "AutoMapper.Collection" if name == "Du.AutoMapper.Collection" else "aspnetboilerplate"])
        with patch.object(stable, "INDEX_SHA", "0" * 64), self.assertRaises(VerificationError):
            stable.Release()

    def test_cannot_reset_existing_batch(self):
        with TemporaryDirectory() as directory:
            work = Path(directory)
            with self.assertRaisesRegex(VerificationError, "禁止从空目录"):
                stable.Ledger(self.release, work)
            path = work / "ledger.json"
            for scope in (self.release.identity["scope"], "offline-106-simulation"):
                path.write_bytes(stable.encoded(self.release.identity | {"scope": scope, "records": []}))
                with self.assertRaises(VerificationError):
                    stable.Ledger(self.release, work)

    def pair(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        for kind in ("nupkg", "snupkg"):
            (directory / f"Du.Abp.10.6.0.{kind}").write_bytes(kind.encode())
        return directory

    def push(self, directory, extension="nupkg", **changes):
        kind = extension
        path = directory / f"Du.Abp.10.6.0.{kind}"
        digest = stable.digest(kind.encode()).hexdigest()
        binding = {"intent": "a" * 32, "workflowCommit": "b" * 40, "runId": "123", "packageId": "Du.Abp",
                   "packageVersion": "10.6.0", "kind": kind, "fileName": path.name,
                   "uploadSha256": digest, "bytes": len(kind)}
        return oidc.push_archive(path, digest, once=True, binding=binding | changes, api_key="only-in-env")

    def test_single_cli_and_private_environment(self):
        for kind in ("nupkg", "snupkg"):
            directory = self.pair()
            target = "symbolpackage" if kind == "snupkg" else "package"
            url = "https://www.nuget.org/api/v2/" + target
            log = f"PUT {url}/\nCreated {url} 12ms\nonly-in-env\nhttps://example.invalid/?key=secret"
            with patch.dict(os.environ, {"GH_TOKEN": "secret", "NUGET_TEST": "private"}, clear=True), \
                    patch.object(subprocess, "run", side_effect=[
                        subprocess.CompletedProcess([], 0, stdout="10.0.405\n"),
                        subprocess.CompletedProcess([], 0, stdout=log)]) as run, redirect_stdout(StringIO()) as output:
                self.assertEqual(self.push(directory, kind), 0)
                with self.assertRaises(FileExistsError):
                    self.push(directory, kind)
            sdk, push = run.call_args_list
            for call in (sdk, push):
                self.assertEqual(call.kwargs["env"]["DOTNET_GENERATE_ASPNET_CERTIFICATE"], "false")
            self.assertEqual(sdk.args[0], ["dotnet", "--version"])
            self.assertNotIn("NUGET_API_KEY", sdk.kwargs["env"])
            self.assertEqual(json.loads((directory / "global.json").read_text()), stable.public.SDK_CONFIG)
            config = directory / "NuGet.Config"
            self.assertEqual(config.read_text().strip(),
                             "<configuration><packageSources><clear /></packageSources></configuration>")
            self.assertEqual(push.args[0], ["dotnet", "nuget", "push", str(directory / f"Du.Abp.10.6.0.{kind}"),
                                           "--source", "https://api.nuget.org/v3/index.json", "--configfile",
                                           str(config), "--force-english-output"] +
                             (["--no-symbols"] if kind == "nupkg" else []))
            env = push.kwargs["env"]
            self.assertEqual(env["NUGET_API_KEY"], "only-in-env")
            self.assertEqual("NUGET_SYMBOL_API_KEY" in env, kind == "snupkg")
            self.assertNotIn("GH_TOKEN", env)
            self.assertNotIn("NUGET_TEST", env)
            self.assertNotIn("only-in-env", output.getvalue())
            self.assertNotIn("secret", output.getvalue())
            line, = output.getvalue().splitlines()
            self.assertTrue(line.startswith("NUGET_CLI "))
            fact = json.loads(line.removeprefix("NUGET_CLI "))
            self.assertEqual((fact["started"], fact["exitCode"], fact["result"]), (True, 0, "success"))
            self.assertEqual(fact["requests"][0]["status"], 201)

    def test_target_status_order_and_conflicts(self):
        main = "https://www.nuget.org/api/v2/package"
        symbol = "https://www.nuget.org/api/v2/symbolpackage"
        success = f"PUT {main}\nCreated {main} 1ms\n"
        index = f"GET {oidc.NUGET_SOURCE}\nOK {oidc.NUGET_SOURCE} 1ms\n"
        retry = f"PUT {main}\nServiceUnavailable {main} 1ms\n"
        for status in (201, 202, 200, 301, 307, 400, 403, 408, 409, 429, 500, 503):
            for url in (main, symbol):
                log = f"PUT {url}\n{status} {url} 1ms\n"
                requests, result = oidc.cli_result(log, url == symbol, 0)
                self.assertEqual(requests[0]["status"], status)
                self.assertEqual(result == "success", status == 201 or (url == main and status == 202))
        for bad in ("", "Success", index, success.splitlines()[0], success.splitlines()[1],
                    success.replace(main, symbol), success + success, success + "PUT https://example.invalid",
                    success + f"Conflict {main} 1ms", success + f"PUT {main}",
                    f"PUT {main}\nConflict {main} 2ms\n" + success,
                    f"PUT {main}\nForbidden {main} 2ms\n" + success):
            self.assertNotEqual(oidc.cli_result(bad, False, 0)[1], "success")
        self.assertNotEqual(oidc.cli_result(success, False, 1)[1], "success")
        requests, result = oidc.cli_result(index + retry + success, False, 0)
        self.assertEqual([r["status"] for r in requests], [200, 503, 201])
        self.assertEqual(result, "success")

    def test_cli_start_failure_interruption_and_wrong_sdk_consume_permit(self):
        version = subprocess.CompletedProcess([], 0, stdout="10.0.405")
        for actions in ([subprocess.CompletedProcess([], 0, stdout="10.0.406")],
                        [version, FileNotFoundError("sensitive")], [version, subprocess.TimeoutExpired("sensitive", 1)],
                        [version, OSError("sensitive")], [version, KeyboardInterrupt()]):
            directory = self.pair()
            with patch.object(subprocess, "run", side_effect=actions) as run, redirect_stdout(StringIO()) as output:
                with self.assertRaises((VerificationError, KeyboardInterrupt)):
                    self.push(directory)
                with self.assertRaises(FileExistsError):
                    self.push(directory)
            self.assertEqual(run.call_count, len(actions))
            self.assertNotIn("sensitive", output.getvalue())
            self.assertIsNone(json.loads(output.getvalue().removeprefix("NUGET_CLI "))["exitCode"])

    def test_wrong_cli_input_never_starts(self):
        directory = self.pair()
        with patch.object(subprocess, "run") as run:
            for mismatch in ({"fileName": "*.nupkg"}, {"kind": "snupkg"}, {"uploadSha256": "0"*64},
                             {"workflowCommit": "short"}, {"bytes": 0}, {"runAttempt": 2}):
                with self.assertRaises(VerificationError):
                    self.push(directory, **mismatch)
            (directory / "Du.Abp.10.6.0.nupkg").write_bytes(b"wrong")
            with self.assertRaises(VerificationError):
                self.push(directory)
            run.assert_not_called()

    def test_rerun_or_prior_login(self):
        binding = {"loginRun": "42", "workflowCommit": "a" * 40}
        current = {"id": 42, "run_attempt": 2}
        run = {"id": 42, "actor": {"login": oidc.OWNER}, "status": "completed", "conclusion": "success"}
        with patch.object(oidc, "run_attempt", return_value=run), patch.object(oidc, "github", return_value=current):
            with self.assertRaises(VerificationError):
                self.release.facts(binding, login_only=True)
        with patch.object(oidc, "run_attempt", return_value=run), patch.object(oidc, "github", side_effect=[
                current | {"run_attempt": 1}, {"jobs": [{"name": "publish"}, {"name": "stable-login-only"}],
                                             "total_count": 2}]):
            with self.assertRaises(VerificationError):
                self.release.facts(binding, login_only=True)

    def test_github_writes_once(self):
        connection = self.enterContext(patch.object(stable, "HTTPSConnection")).return_value
        for method, path in (("POST", stable.hosted.DISPATCH_PATH), ("PATCH", "releases/assets/2")):
            connection.reset_mock()
            connection.getresponse.return_value.status = 307
            with patch.dict(os.environ, {"GH_TOKEN": "offline"}, clear=True), self.assertRaises(VerificationError):
                stable.github_write(path, method, {})
            connection.request.assert_called_once()
            self.assertFalse(any(name.lower().startswith("x-nuget") for name in connection.request.call_args.args[3]))
            connection.close.assert_called_once()


class StableSymbolGateTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")))
        self.enterContext(patch.object(oidc, "push_archive", side_effect=AssertionError("禁止上传")))
        self.enterContext(patch.object(stable, "github_write", side_effect=AssertionError("禁止写入")))
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.release = stable.Release()
        self.item = list(self.release.items.values())[7]
        self.url = "https://www.nuget.org/api/v2/symbolpackage/du.abp.entityframework.common/10.6.0"
        package = self.release.packages[self.item["packageId"]]
        self.pdb = Path(package["dll"]["path"]).with_suffix(".pdb").name
        package["pdb"]["sha256"] = stable.digest(b"pdb").hexdigest()
        self.client = self.enterContext(patch.object(stable.public, "OfficialNuGet")).return_value
        self.client.get.side_effect = self.get
        dotnet = self.enterContext(patch.object(stable.public, "Dotnet")).return_value
        dotnet.symbol.return_value = {"name": self.pdb, "guid": "Ab12", "checksum": "SHA256:test"}
        zipfile = self.enterContext(patch.object(stable.public, "ZipFile"))
        zipfile.return_value.__enter__.return_value.read.return_value = b"dll"
        self.main = self.enterContext(patch.object(stable.public, "verify_main"))
        self.archive_status = self.pdb_status = 404
        self.archive_route = self.url

    def get(self, url, headers=None):
        if headers is None:
            self.assertEqual(url, self.url)
            status, route = self.archive_status, self.archive_route
        else:
            self.assertEqual(headers, {"SymbolChecksum": "SHA256:test", "SymbolChecksumValidationSupported": "1"})
            self.assertTrue(url.startswith(stable.public.SYMBOLS + "/"))
            self.assertEqual(url.rsplit("/", 1)[1].lower(), self.pdb.lower())
            status, route = self.pdb_status, url
        if status is None:
            raise TimeoutError("private")
        return {"url": url, "effectiveUrl": route, "httpStatus": status}, b"pdb" if status == 200 else None

    def test_archive_and_pdb_matrix(self):
        for archive in (404, 200, 403, 409, 429, 503, None):
            for pdb in (404, 200, 403, 409, 429, 503, None):
                with self.subTest(archive=archive, pdb=pdb):
                    self.archive_status, self.pdb_status = archive, pdb
                    evidence = self.root / f"{archive}-{pdb}"
                    if archive == pdb == 404:
                        self.release.gate(self.item, evidence)
                    else:
                        with self.assertRaises(TimeoutError if pdb is None else VerificationError):
                            self.release.gate(self.item, evidence)
                    self.assertEqual(stable.load(evidence / "symbol-archive.json")["httpStatus"], archive)
                    self.assertEqual(self.main.call_args.args[3:5], (self.item["packageId"], "10.6.0"))
                    path = evidence / "target" / ("interrupted.json" if pdb is None else "receipt.json")
                    record = stable.load(path)
                    self.assertEqual(record["symbols"]["debug"]["name"], self.pdb)
                    observations = record["symbols"]["observations"]
                    if pdb is None:
                        self.assertEqual(record["error"], "TimeoutError")
                        self.assertNotIn("private", path.read_text())
                    else:
                        self.assertEqual([event["httpStatus"] for event in observations], [pdb] * (3 if pdb == 404 else 1))

    def test_wrong_archive_route_or_wrong_pdb_never_clears(self):
        for statuses in ([], [200, 404], [503, 404], [None, 404]):
            events = [{"httpStatus": status} for status in statuses]
            self.assertFalse(self.release.target_absent(self.item, {"status": "pending", "symbols": {"observations": events}}))
        self.archive_route = "https://globalcdn.nuget.org/symbol-packages/another.snupkg"
        with self.assertRaises(VerificationError):
            self.release.gate(self.item, self.root / "other")
        self.archive_route = self.url
        self.pdb_status = 200
        self.release.packages[self.item["packageId"]]["pdb"]["sha256"] = "a" * 64
        with self.assertRaises(VerificationError):
            self.release.gate(self.item, self.root / "conflict")
        self.assertEqual(stable.load(self.root / "conflict/target/receipt.json")["status"], "failed")

    def test_runner_never_clears_occupied_symbol(self):
        head = "1" * 40
        binding = self.release.approval({"fileName": self.item["fileName"], "workflowCommit": head,
            "tagCommit": "2" * 40, "tagObject": "3" * 40, "draftId": "200", "assetId": "308", "loginRun": "108"})
        binding.update(intent="b" * 32, runId="808", assetsSha256="c" * 64)
        event = self.root / "event.json"
        event.write_bytes(stable.encoded({"inputs": stable.hosted.event_inputs(binding) | {"mode": stable.MODE}}))
        env = {"GITHUB_EVENT_PATH": str(event), "GITHUB_REPOSITORY": oidc.REPO, "GITHUB_REF": "refs/heads/main",
               "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_JOB": stable.MODE,
               "GITHUB_WORKFLOW_REF": f"{oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main",
               "GITHUB_RUN_ID": binding["runId"], "GITHUB_SHA": head, "GITHUB_WORKFLOW_SHA": head}
        self.enterContext(patch.dict(os.environ, env, clear=True))
        for method in ("check_login", "release_tag", "head", "check_file"):
            self.enterContext(patch.object(self.release, method))
        self.enterContext(patch.object(subprocess, "check_output", return_value=head))
        self.enterContext(patch.object(oidc, "download_asset"))
        self.enterContext(patch.object(self.release, "run", return_value={"status": "in_progress"}))
        self.enterContext(patch.object(self.release, "draft",
            return_value=({"label": stable.permit(binding)}, binding["assetsSha256"])))
        for action, permit in (("prepare", "permit.json"), ("check-write", "write-cleared.json")):
            with self.subTest(action=action):
                root = self.root / action
                root.mkdir()
                os.environ["RUNNER_TEMP"] = str(root)
                if action == "check-write":
                    self.archive_status = 404
                    self.assertEqual(self.release.runner("prepare"), 0)
                self.archive_status = 200
                with self.assertRaisesRegex(VerificationError, "符号归档"):
                    self.release.runner(action)
                self.assertFalse((root / stable.MODE / permit).exists())
                self.assertEqual(stable.load(root / stable.MODE / action / "symbol-archive.json")["httpStatus"], 200)
