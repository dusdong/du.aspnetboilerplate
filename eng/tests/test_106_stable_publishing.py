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

    def test_three_exclusive_jobs(self):
        workflow = json.loads(subprocess.check_output(
            ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
            input=(ROOT / stable.login.WORKFLOW).read_text(), text=True))
        jobs = workflow["jobs"]
        job = jobs[stable.MODE]
        self.assertEqual(set(jobs), {stable.MODE, stable.login.MODE, oidc.JOB})
        self.assertEqual(job["environment"], "nuget-r5")
        self.assertEqual(job["permissions"], {"actions": "read", "contents": "write", "id-token": "write"})
        self.assertEqual(set(job), {"permissions", "environment", "if", "runs-on", "timeout-minutes", "steps"})
        self.assertCountEqual([part.strip() for part in job["if"].split("&&")], [
            "github.repository == 'dusdong/du.aspnetboilerplate'", "github.event_name == 'workflow_dispatch'",
            "github.run_attempt == '1'", "github.ref == 'refs/heads/main'", "github.sha == inputs.workflow_commit",
            "inputs.mode == 'stable-publish'", *(f"inputs.{arg}" for arg in stable.hosted.INPUTS if arg != "workflow_commit")])
        steps = job["steps"]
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
