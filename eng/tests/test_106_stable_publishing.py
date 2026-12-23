"""不使用真实凭据或网络，核稳定单件模式、索引、登录及单次写入契约。"""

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

    def binding(self, item):
        return {"intent": "a"*32, "workflowCommit": "b"*40, "runId": "123", "packageId": "Du.Abp",
                "packageVersion": "10.6.0", "kind": item["kind"], "fileName": "Du.Abp.10.6.0." + item["kind"],
                "uploadSha256": item["sha256"]}

    def put_fact(self, output):
        line, = [line for line in output.getvalue().splitlines() if line.startswith(stable.PUT_PREFIX)]
        self.assertLessEqual(len(line), 2048)
        return json.loads(line.removeprefix(stable.PUT_PREFIX))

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
                        stable.send_archive(row, data, "offline", self.binding(row))
                    else:
                        with self.assertRaises((VerificationError, TimeoutError)):
                            stable.send_archive(row, data, "offline", self.binding(row))
                    connection.request.assert_called_once()
                    self.assertEqual(connection.request.call_args.args[:2], ("PUT", "/api/v2/" + target))
                    _, _, body, headers = connection.request.call_args.args
                    self.assertEqual(headers["X-NuGet-Protocol-Version"], "4.1.0")
                    self.assertEqual(headers["Content-Length"], str(len(body)))
                    self.assertEqual(set(headers), {"Content-Type", "Content-Length", "X-NuGet-Protocol-Version",
                                                    "X-NuGet-ApiKey"})
                    self.assertNotIn("offline", output.getvalue())
                    fact = self.put_fact(output)
                    self.assertTrue(fact["sendCalled"])
                    self.assertEqual(fact["responseReceived"], status is not None)
                    self.assertEqual(fact["endpoint"], "https://www.nuget.org/api/v2/" + target)
                    self.assertEqual(fact["httpStatus"], status)
                    expected = "unknown"
                    if status == 409:
                        expected = "symbol-conflict" if kind == "snupkg" else "package-conflict"
                    elif status == 201 or (kind == "nupkg" and status == 202):
                        expected = "accepted"
                    self.assertEqual(fact["outcome"], expected)
                    connection.close.assert_called_once()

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

    def test_diagnostics_retain_first_status(self):
        response_id = "12345678-0000-0000-0000-123456789abc"
        connection = self.enterContext(patch.object(stable, "HTTPSConnection")).return_value
        response = connection.getresponse.return_value
        response.status = 400
        data = b"offline"
        item = {"kind": "nupkg", "sha256": stable.digest(data).hexdigest()}
        fact = stable.put_line(self.binding(item), 400) + "\n"
        poison = b"secret-value https://example.invalid/?key=offline"
        cases = [(b"X-NuGet-Protocol-Version " + poison, "协议版本"), (b"invalid package " + poison, "包格式"),
                 (b"invalid api key " + poison, "授权"), (poison, "未知"), (b"\xff", "未知"), (b"api key\0", "未知"),
                 (b"api key" + b"x" * stable.ERROR_LIMIT, "未知"), (TimeoutError("secret-value"), "未知"),
                 (stable.HTTPException("secret-value"), "未知"), (ConnectionResetError("secret-value"), "未知")]
        for payload, category in cases:
            connection.reset_mock()
            response.getheaders.return_value = [("X-Request-Id", response_id), ("Content-Type", "text/plain")]
            response.read.side_effect = payload if isinstance(payload, Exception) else None
            response.read.return_value = payload
            with self.subTest(category=category), redirect_stdout(StringIO()) as output:
                with self.assertRaises(VerificationError) as error:
                    stable.send_archive(item, data, "offline", self.binding(item))
                response.read.assert_called_once_with(stable.ERROR_LIMIT + 1)
                self.assertEqual(output.getvalue(), f"www.nuget.org PUT HTTP 400\n服务请求标识 {response_id}\n" + fact)
                self.assertEqual(str(error.exception), f"写请求 HTTP 400，类别 {category}，停止并查证原意向")
                connection.request.assert_called_once()
        response.read.side_effect = None
        response.read.return_value = b"api key " + poison
        for ids in ([], [response_id, response_id], ["secret-value"], [response_id + "?key=offline"],
                    [response_id + "\n"], [response_id.replace("-", "")]):
            for content in ([("Content-Type", "application/octet-stream")],
                            [("Content-Type", "text/plain"), ("Content-Length", "512")]):
                connection.reset_mock()
                response.getheaders.return_value = content + [("x-request-id", value) for value in ids]
                with redirect_stdout(StringIO()) as output:
                    with self.assertRaisesRegex(VerificationError, "HTTP 400，类别 未知"):
                        stable.send_archive(item, data, "offline", self.binding(item))
                self.assertEqual(output.getvalue(), "www.nuget.org PUT HTTP 400\n" + fact)
                connection.request.assert_called_once()
        connection.close.side_effect = ConnectionResetError("secret-value")
        with redirect_stdout(StringIO()), self.assertRaisesRegex(VerificationError, "HTTP 400，类别 未知"):
            stable.send_archive(item, data, "offline", self.binding(item))
        connection.getresponse.side_effect = TimeoutError("secret-value")
        with self.assertRaisesRegex(VerificationError, "^www.nuget.org PUT 未取得可核实的响应，停止并查证原意向$"):
            stable.send_archive(item, data, "offline", self.binding(item))

    def test_main_protocol_rejection_requires_complete_response(self):
        conn = self.enterContext(patch.object(stable, "HTTPSConnection")).return_value
        response = conn.getresponse.return_value
        message = (b"A client version '4.1.0' or higher is required to be able to push packages. "
                   b"Please contact support@nuget.org to get more details.")
        data = b"offline"
        item = {"kind": "nupkg", "sha256": stable.digest(data).hexdigest()}
        headers = [("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(message)))]
        cases = [(headers, message, 400, True), (headers[:1], message, 400, False)]
        for extra in (headers[0], headers[1], ("Transfer-Encoding", "chunked"), ("Content-Encoding", "gzip")):
            cases.append((headers + [extra], message, 400, False))
        for media in ("text/plain; charset=latin1", "text/plain; charset=utf-8; charset=us-ascii", "application/json"):
            cases.append(([("Content-Type", media), headers[1]], message, 400, False))
        for altered in (message[:-1], message + b".", message.replace(b"is required", b"is not required"),
                        message + b"\xff", message + b"x"*4097, b"", b"protocol version"):
            cases.append(([headers[0], ("Content-Length", str(len(altered)))], altered, 400, False))
        for status in (403, 429, 502):
            cases.append((headers, message, status, False))
        for fields, payload, status, valid in cases:
            conn.reset_mock()
            response.status = status
            response.getheaders.return_value = fields
            response.read.return_value = payload
            with self.subTest(fields=fields, status=status), redirect_stdout(StringIO()) as output:
                with self.assertRaises(VerificationError):
                    stable.send_archive(item, data, "offline", self.binding(item))
                record = self.put_fact(output)
                self.assertEqual(record["outcome"], "protocol-rejected" if valid else "unknown")
                self.assertNotIn("support@", output.getvalue())
                if valid:
                    self.assertEqual(record["responseSha256"], stable.digest(message).hexdigest())
                conn.request.assert_called_once()
        response.status = 400
        response.getheaders.return_value = headers
        response.read.return_value = message
        item["kind"] = "snupkg"
        with redirect_stdout(StringIO()) as output, self.assertRaises(VerificationError):
            stable.send_archive(item, data, "offline", self.binding(item))
        self.assertEqual(self.put_fact(output)["outcome"], "unknown")
        conn.reset_mock()
        with patch("builtins.print", side_effect=BrokenPipeError), self.assertRaisesRegex(VerificationError, "HTTP 400"):
            stable.send_archive(item, data, "offline", self.binding(item))
        conn.request.assert_called_once()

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
