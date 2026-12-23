"""不使用真实凭据或网络，核稳定单件模式、索引、登录及单次写入契约。"""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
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

    def test_no_retries_or_redirects(self):
        data = b"offline"
        connection = self.enterContext(patch.object(stable, "HTTPSConnection")).return_value
        for kind, target in (("nupkg", "package"), ("snupkg", "symbolpackage")):
            row = {"kind": kind, "sha256": stable.digest(data).hexdigest()}
            for status in (201, 202, 200, 301, 307, 403, 408, 409, 429, 500, 503, None):
                connection.reset_mock()
                connection.getresponse.side_effect = TimeoutError if status is None else None
                connection.getresponse.return_value.status = status
                with self.subTest(kind=kind, status=status), redirect_stdout(StringIO()) as output:
                    if status == 201 or (kind == "nupkg" and status == 202):
                        stable.send_archive(row, data, "offline")
                    else:
                        with self.assertRaises((VerificationError, TimeoutError)):
                            stable.send_archive(row, data, "offline")
                    connection.request.assert_called_once()
                    self.assertEqual(connection.request.call_args.args[:2], ("PUT", "/api/v2/" + target))
                    self.assertNotIn("offline", output.getvalue())
                    connection.close.assert_called_once()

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
            connection.close.assert_called_once()
