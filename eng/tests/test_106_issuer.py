"""仅在临时目录和进程内 HTTP 替身执行登录、上传及取证。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import stable_106_issuer as issuer
    import stable_106_verify as verify
    import stable_106_retry as retry
    import publish_106_stable as stable
    import test_106_continue as fixture
    from existing_106_proof import utc
    from verify import VerificationError
finally:
    del sys.path[:2]


AT = "2026-01-01T00:00:00Z"
HEAD = "1" * 40


class IssuerTests(unittest.TestCase):
    def setUp(self):
        issuer.log_options.cache_clear()
        self.addCleanup(issuer.log_options.cache_clear)
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.release = stable.Release()
        self.names = list(self.release.items)
        self.path = self.root / "event.json"
        self.outputs = self.root / "outputs"
        self.enterContext(patch.dict(os.environ, dict(GITHUB_REPOSITORY=stable.oidc.REPO,
            GITHUB_REF="refs/heads/main", GITHUB_RUN_ATTEMPT="1", GITHUB_EVENT_NAME="workflow_dispatch",
            GITHUB_JOB=stable.login.MODE, GITHUB_RUN_ID="111", GITHUB_EVENT_PATH=str(self.path),
            GITHUB_WORKFLOW_REF=f"{stable.oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main",
            GITHUB_SHA=HEAD, GITHUB_WORKFLOW_SHA=HEAD, GITHUB_OUTPUT=str(self.outputs), RUNNER_TEMP=str(self.root),
            ACTIONS_ID_TOKEN_REQUEST_URL="https://test.actions.githubusercontent.com/mock?api-version=1",
            ACTIONS_ID_TOKEN_REQUEST_TOKEN="offline-request"), clear=True))
        self.enterContext(patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")))
        self.enterContext(patch.object(stable.login, "check_main"))
        self.enterContext(patch.object(stable.subprocess, "check_output", return_value=HEAD))
        self.enterContext(patch.object(stable.oidc, "github", side_effect=AssertionError("禁止 GitHub")))
        self.enterContext(patch.object(issuer, "now", return_value=utc(AT)))
        self.connection = self.enterContext(patch.object(issuer, "HTTPSConnection"))
        self.response = self.connection.return_value.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.issued = dict(apiKey="offline-issued", tokenType="ApiKey", expires="2026-01-01T01:00:00.0000001Z")
        self.response.read.side_effect = [b'{"value":"offline-oidc"}', json.dumps(self.issued).encode()]
        self.stdout = self.enterContext(redirect_stdout(StringIO()))
        self.stderr = self.enterContext(redirect_stderr(StringIO()))
        self.binding = self.release.approval(dict(fileName=self.names[9], workflowCommit=HEAD, tagCommit="2"*40,
            tagObject="3"*40, draftId="200", assetId="310", loginRun="111"))
        self.binding.update(intent="b"*32, runId="211", assetsSha256="c"*64)
        self.login(10)

    def login(self, n):
        self.path.write_bytes(stable.encoded(dict(inputs=dict(mode=stable.login.MODE, workflow_commit=HEAD,
                                                             archive=self.names[n-1]))))

    def tearDown(self):
        raw = (self.stdout.getvalue() + self.stderr.getvalue()).encode()
        for path in self.root.rglob("*"):
            if path.is_file():
                raw += path.read_bytes()
        for marker in (b"offline-request", b"offline-oidc", b"offline-issued", b"offline-exception", b"\x1b"):
            self.assertNotIn(marker, raw)

    def test_single_login_no_key_no_second_exchange(self):
        self.assertEqual(issuer.hosted(), 0)
        self.assertEqual(issuer.hosted(), 1)
        self.assertFalse(self.outputs.exists())
        self.assertEqual([x.args[0] for x in self.connection.call_args_list],
                         ["test.actions.githubusercontent.com", "www.nuget.org"])
        calls = self.connection.return_value.request.call_args_list
        self.assertEqual(calls[0].args[:2], ("GET", "/mock?api-version=1&audience=https%3A%2F%2Fwww.nuget.org"))
        self.assertEqual(calls[1].args[:2], ("POST", "/api/v2/token"))
        self.assertEqual(json.loads(calls[1].args[2]), dict(username="dusdong", tokenType="ApiKey"))
        self.assertIn(issuer.PREFIX, self.stdout.getvalue())
        self.assertEqual(issuer.expiry(self.issued["expires"]), utc("2026-01-01T01:00:00.000001Z"))

    def test_no_legacy_or_out_of_scope_or_wrong_attempt(self):
        for n in (8, 9, 13, 14, 15):
            self.login(n)
            self.assertEqual(issuer.hosted(), 1)
        self.login(12)
        os.environ["GITHUB_RUN_ATTEMPT"] = "2"
        self.assertEqual(issuer.hosted(), 1)
        self.connection.assert_not_called()

    def test_endpoint_redirect_and_exception(self):
        for url in ("http://test.actions.githubusercontent.com/path?x",
                    "https://test.actions.githubusercontent.com.example.org/path?x",
                    "https://other@example.org/path?x", "https://x.actions.githubusercontent.com/p?audience=bad"):
            with patch.dict(os.environ, ACTIONS_ID_TOKEN_REQUEST_URL=url), self.assertRaises(VerificationError):
                issuer.exchange()
        self.connection.assert_not_called()
        self.response.status = 302
        self.assertEqual(issuer.hosted(), 1)
        self.assertEqual(self.connection.call_count, 1)
        self.response.read.assert_not_called()

    def test_secret_in_failure_or_missing_expiry(self):
        self.response.read.side_effect = [b'{"value":"offline-oidc"}', RuntimeError("offline-exception")]
        self.assertEqual(issuer.hosted(), 1)
        self.assertEqual(self.connection.call_count, 2)
        self.assertNotIn(issuer.PREFIX, self.stdout.getvalue())
        with patch.dict(os.environ, ACTIONS_ID_TOKEN_REQUEST_TOKEN="offline-request"), \
                patch.object(issuer, "request", side_effect=[dict(value="test"), dict(apiKey="offline-issued")]), \
                self.assertRaises(VerificationError):
            issuer.exchange()

    def test_runner_prepares_then_one_upload(self):
        b = self.binding
        self.path.write_bytes(stable.encoded(dict(inputs=stable.hosted.event_inputs(b) | dict(mode=stable.MODE))))
        os.environ.update(GITHUB_JOB=stable.MODE, GITHUB_RUN_ID=b["runId"])
        for method in ("head", "check_file", "check_source", "release_tag", "gate"):
            self.enterContext(patch.object(stable.Release, method))
        self.enterContext(patch.object(stable.oidc, "download_asset"))
        run, jobs, _, _, line = self.job("login", stable.login.MODE)
        self.enterContext(patch.object(stable.Release, "run", side_effect=lambda b, login_only=False:
                                     run if login_only else dict(status="in_progress")))
        self.enterContext(patch.object(stable.oidc, "github", return_value=jobs))
        get = self.enterContext(patch.object(stable.subprocess, "run", side_effect=self.logs(line, True)))
        self.enterContext(patch.object(stable.Release, "draft", return_value=(
            dict(label=stable.permit(b)), b["assetsSha256"])))
        push = self.enterContext(patch.object(stable.oidc, "push_archive", return_value=0))
        self.assertEqual(self.release.runner("prepare"), 0)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(self.outputs.read_text(), "exchange=issuer\n")
        with self.assertRaises(VerificationError):
            self.release.runner("push")
        self.assertEqual(issuer.hosted(), 0)
        self.assertEqual(issuer.hosted(), 1)
        self.assertEqual(self.connection.call_count, 2)
        push.assert_called_once_with(self.root / stable.MODE / b["fileName"], b["uploadSha256"],
                                     binding=b, once=True, api_key=self.issued["apiKey"])
        self.assertEqual(stable.Release.gate.call_count, 2)
        self.assertEqual(sum(c.args[0] == ["gh", "api", "--help"] for c in get.call_args_list), 1)

    def logs(self, line, supported):
        def get(command, **options):
            self.assertEqual(options["stdout"], stable.subprocess.PIPE)
            self.assertEqual(options["stderr"], stable.subprocess.DEVNULL if command == ["gh", "api", "--help"]
                             else stable.subprocess.PIPE)
            flag = "--allow-escape-sequences"
            if command == ["gh", "api", "--help"]:
                return MagicMock(returncode=0, stdout=flag.encode() if supported else b"--include")
            self.assertEqual(command[-2:], ["GET", f"repos/{stable.oidc.REPO}/actions/jobs/900/logs"])
            self.assertEqual(command.count(flag), int(supported))
            return MagicMock(returncode=0, stdout=b"\x1b[31moffline-exception\x1b[0m\r\n" + line + b"\x1b[0m\n")
        return get

    def test_one_private_pipe_per_job_with_and_without_flag(self):
        raw = b"2026-01-01T00:00:00.1234567Z STABLE106_ISSUER {}"
        for supported in (True, False):
            issuer.log_options.cache_clear()
            with patch.object(stable.subprocess, "run", side_effect=self.logs(raw + b"\r\n", supported)) as pipe:
                self.assertEqual(issuer.job_line("900", issuer.PREFIX), raw)
                self.assertEqual(pipe.call_count, 2)
        for bad in (b"\x1b[0m", b"\r", b"\t", b"\x00", b"\x7f", b"\x9b", b"\xe2\x80\xae"):
            with patch.object(stable.subprocess, "run", side_effect=self.logs(raw[:-1] + bad + b"}\n", False)) as pipe:
                with self.assertRaises(VerificationError):
                    issuer.job_line("900", issuer.PREFIX)
                self.assertEqual(pipe.call_count, 1)
        with patch.object(stable.subprocess, "run", return_value=MagicMock(returncode=1, stdout=raw, stderr=b"")) as pipe:
            with self.assertRaises(VerificationError):
                issuer.job_line("900", issuer.PREFIX)
            self.assertEqual(pipe.call_count, 1)

    def test_hosted_diagnostic_and_publish_use_one_uncredentialed_download(self):
        line = b"2026-01-01T00:00:00.1234567Z STABLE106_ISSUER {}"
        for job in ("login-diagnostic", stable.MODE):
            with self.subTest(job=job), patch.dict(os.environ, GITHUB_ACTIONS="true", GITHUB_JOB=job,
                                                  GH_TOKEN="offline-action"), \
                    patch.object(issuer, "local_log", side_effect=AssertionError):
                api, download = MagicMock(), MagicMock()
                self.connection.side_effect = [api, download]
                redirect = api.getresponse.return_value.__enter__.return_value
                redirect.status = 302
                redirect.getheader.return_value = "https://logs.example.net/path?offline-signature"
                body = download.getresponse.return_value.__enter__.return_value
                body.status = 200
                body.read.return_value = b"\x1b[0mignored\n" + line + b"\r\n"
                self.assertEqual(issuer.job_line("900", issuer.PREFIX), line)
                api.request.assert_called_once()
                self.assertEqual(api.request.call_args.args, ("GET", f"/repos/{stable.oidc.REPO}/actions/jobs/900/logs"))
                self.assertIn("Authorization", api.request.call_args.kwargs["headers"])
                download.request.assert_called_once_with("GET", "/path?offline-signature")
                self.assertTrue(api.close.called and download.close.called)

    def test_hosted_log_failure_is_redacted_and_not_retried(self):
        for status, location, result, message in (
            (403, "", 200, "GitHub 作业日志 HTTP 403"),
            (302, "http://invalid/path?offline-signature", 200, "日志下载地址不符"),
            (302, "https://bad@host/path?offline-signature", 200, "日志下载地址不符"),
            (302, "https://logs.example.net/path?offline-signature", 403, "作业日志下载 HTTP 403"),
            (302, "https://logs.example.net/path?offline-signature", 302, "作业日志下载 HTTP 302"),
            (302, "https://logs.example.net/path?offline-signature", 200, "作业证据缺失或不唯一"),
        ):
            with self.subTest(status=status, result=result), patch.dict(os.environ, GITHUB_ACTIONS="true",
                    GITHUB_JOB="login-diagnostic", GH_TOKEN="offline-action"), \
                    patch.object(issuer, "local_log", side_effect=AssertionError):
                api, download = MagicMock(), MagicMock()
                self.connection.side_effect = [api, download]
                redirect = api.getresponse.return_value.__enter__.return_value
                redirect.status = status
                redirect.getheader.return_value = location
                stream = download.getresponse.return_value.__enter__.return_value
                stream.status = result
                stream.read.return_value = b"offline-exception"
                with self.assertRaises(VerificationError) as error:
                    issuer.job_line("900", issuer.PREFIX)
                self.assertEqual(str(error.exception), message)
                api.request.assert_called_once()
                self.assertEqual(download.request.call_count, int(location.startswith("https://logs.")))

    def test_cli_extracts_only_validated_upload_line(self):
        b = self.binding
        _, jobs, _, _, _ = self.job("upload", stable.MODE)
        url = f"https://github.com/{stable.oidc.REPO}/actions/runs/{b['runId']}"
        for job in jobs["jobs"]:
            job.update(databaseId=job["id"], url=url + "/job/" + str(job["id"]))
            for step in job["steps"]:
                step.update(startedAt=AT, completedAt=AT)
        run = dict(jobs=jobs["jobs"], status="completed", conclusion="success", createdAt=AT, updatedAt=AT,
                   headSha=HEAD, event="workflow_dispatch", headBranch="main", attempt=1,
                   displayTitle=stable.oidc.run_title(stable.MODE, b["intent"], self.release.batch), url=url)
        data = {k: b[k] for k in ("intent", "runId", "workflowCommit", "fileName", "kind", "packageId",
                                   "packageVersion", "uploadSha256")}
        def encode(value):
            return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()

        data.update(requests=[dict(phase="symbol-push", status=201)], result="success", started=True, exitCode=0,
                    runAttempt=1, sdk=stable.oidc.SDK, bindingSha256=issuer.digest(encode(b)))
        args = ["cli"]
        for key, obj in (("binding", b), ("run", run)):
            path = self.root / (key + ".json")
            path.write_bytes(stable.encoded(obj))
            args.extend(["--" + key, str(path), "--" + key + "-sha256", issuer.digest(path.read_bytes())])
        self.enterContext(patch.object(issuer, "source"))
        self.enterContext(patch.object(stable.Release, "facts", return_value=self.release.job_facts(jobs, "success")))
        prefix = (AT + " NUGET_CLI ").encode()
        line = prefix + encode(data) + b"\n"
        with patch.object(stable.subprocess, "run", side_effect=self.logs(line, True)):
            self.assertEqual(verify.main(args), 0)
        self.assertEqual(self.stdout.getvalue(), stable.MODE + "\t" + stable.ISSUE_PUSH + "\t" + line.decode())
        facts = self.release.job_facts(jobs, "success")
        with patch.object(issuer, "fetch", return_value={"jobId": facts["jobId"]}), \
                patch.object(retry.preflight, "command", return_value=json.dumps(run)) as view, \
                patch.object(issuer, "job_line", return_value=line.rstrip()):
            retry.verify_attempt(MagicMock(release=self.release), dict(binding=b, permitAttempted=True),
                                 facts, MagicMock(proof=None, proof_sha256=None))
            self.assertNotIn("--attempt", view.call_args.args)
            view.return_value = json.dumps(run | dict(attempt=2))
            with self.assertRaises(VerificationError):
                retry.verify_attempt(MagicMock(release=self.release), dict(binding=b, permitAttempted=True),
                                     facts, MagicMock(proof=None, proof_sha256=None))
        for bad in (line + line, line[:-1] + b"\x1b[0m\n", prefix + encode(data | dict(extra="offline-exception")) + b"\n",
                    prefix + encode(data | dict(runId="999")) + b"\n"):
            with patch.object(stable.subprocess, "run", side_effect=self.logs(bad, True)), redirect_stdout(StringIO()) as out:
                self.assertEqual(verify.main(args), 1)
                self.assertFalse(out.getvalue())

    def test_issuer_waits_only_for_two_verified_terms(self):
        path = self.root / "binding.json"
        path.write_bytes(stable.encoded(self.binding))
        args = ["issuer", "--binding", str(path), "--binding-sha256", issuer.digest(path.read_bytes())]
        login, upload = self.job("login", stable.login.MODE), self.job("upload", stable.MODE)
        upload[2]["id"] = 901
        login[3]["expires"] = "2026-01-01T02:00:00.0000001+00:00"
        clock = self.enterContext(patch.object(issuer, "clock", return_value=utc("2026-01-01T02:00:00Z")))
        self.enterContext(patch.object(issuer, "source"))
        self.enterContext(patch.object(stable.Release, "run", side_effect=lambda b, login_only:
                                     (login if login_only else upload)[0]))
        self.enterContext(patch.object(stable.oidc, "github", side_effect=lambda endpoint:
                                     (login if "/111/" in endpoint else upload)[1]))

        def evidence(job, prefix):
            return (AT + " " + prefix + json.dumps((login if job == "900" else upload)[3])).encode()

        self.enterContext(patch.object(issuer, "job_line", side_effect=evidence))

        def invoke(code):
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                self.assertEqual(verify.main(args), code)
            if code:
                self.assertEqual(out.getvalue(), "")
                return err.getvalue()
            self.assertEqual(err.getvalue(), "")
            return json.loads(out.getvalue())

        self.assertEqual(invoke(1), "签发期限尚未届满，最早复核时间 2026-01-01T02:00:00.000001Z，禁止重发\n")
        clock.return_value = utc("2026-01-01T02:00:00.000001Z")
        proof = invoke(0)
        self.assertEqual(set(proof), {"clock", "observedAt", "actionsAllowed", "bindingSha256", "login", "upload"})
        self.assertFalse(proof["actionsAllowed"])
        self.assertEqual(proof["observedAt"], clock.return_value.isoformat())
        stopped = "无法核实托管作业依据，停止关闭\n"
        clock.return_value = utc("2025-12-31T23:59:59Z")
        self.assertEqual(invoke(1), stopped)
        clock.return_value = utc(AT)
        with patch.dict(upload[3], expires="2026-01-01T03:00:00.0000000Z"):
            self.assertEqual(invoke(1), "签发期限尚未届满，最早复核时间 2026-01-01T03:00:00Z，禁止重发\n")
        with patch.dict(login[3], completedAt="2026-01-01T00:00:00.123456Z"):
            clock.return_value = utc("2026-01-01T00:01:00Z")
            self.assertEqual(invoke(1), stopped)
        with patch.dict(upload[3], role="login"):
            self.assertEqual(invoke(1), stopped)
        with patch.object(issuer, "job_line", side_effect=RuntimeError("offline-exception")):
            self.assertEqual(invoke(1), stopped)
        clock.side_effect = RuntimeError("offline-exception")
        self.assertEqual(invoke(1), stopped)

    def test_clock_requires_one_fresh_independent_date(self):
        self.response.headers.get_all.return_value = ["Date"]
        self.response.getheader.side_effect = lambda key, default=None: (
            "Thu, 01 Jan 2026 00:00:00 GMT" if key == "Date" else default)
        self.assertEqual(issuer.clock(), utc(AT))
        self.connection.assert_called_with("api.github.com", timeout=15)
        with patch.object(issuer, "now", return_value=utc("2026-01-01T00:02:00Z")), self.assertRaises(VerificationError):
            issuer.clock()
        self.response.headers.get_all.return_value = []
        with self.assertRaises(VerificationError):
            issuer.clock()

    def job(self, role, mode):
        run_id = int(self.binding["loginRun" if role == "login" else "runId"])
        run = dict(status="completed", conclusion="success", id=run_id, created_at=AT, updated_at=AT)
        names, skipped = fixture.steps(mode)
        steps = [dict(name=k, conclusion="skipped" if k in skipped else "success", status="completed",
                      started_at=AT, completed_at=AT) for k in names]
        job = dict(steps=steps, name=mode, status="completed", conclusion="success", run_id=run_id,
                   run_attempt=1, head_sha=HEAD, id=900)
        jobs = dict(total_count=3, jobs=[job] + [dict(steps=[], id=i, name=k, conclusion="skipped", status="completed",
                                                      head_sha=HEAD, run_id=run_id, run_attempt=1)
            for i, k in enumerate((stable.MODE, stable.login.MODE, stable.oidc.JOB), 1) if k != mode])
        event = fixture.event(self.binding, role, AT)
        line = (AT + " " + issuer.PREFIX + json.dumps(event) + "\n").encode()
        return run, jobs, job, event, line

    def test_read_only_source_binds_one_matching_first_job(self):
        for role, mode in (("login", stable.login.MODE), ("upload", stable.MODE)):
            run, jobs, job, event, line = self.job(role, mode)
            with patch.object(self.release, "run", return_value=run), \
                    patch.object(stable.oidc, "github", return_value=jobs), \
                    patch.object(stable.subprocess, "run", return_value=MagicMock(returncode=0, stdout=line)) as get:
                result = issuer.fetch(self.release, self.binding, role)
                self.assertEqual(result["event"], event)
                self.assertEqual(get.call_args.args[0][-2:], ["GET", f"repos/{stable.oidc.REPO}/actions/jobs/900/logs"])
                for drift in (dict(head_sha="0"*40), dict(run_id=3), dict(run_attempt=2)):
                    with patch.dict(job, drift), self.assertRaises(VerificationError):
                        issuer.fetch(self.release, self.binding, role)
                for raw in (line + line, b"", line.replace(b"2026", b"2027")):
                    get.return_value.stdout = raw
                    with self.assertRaises((ValueError, VerificationError)):
                        issuer.fetch(self.release, self.binding, role)

    def test_skipped_jobs_must_belong_to_same_run_before_log(self):
        run, jobs, job, _, _ = self.job("login", stable.login.MODE)
        with patch.object(self.release, "run", return_value=run), \
                patch.object(stable.oidc, "github", return_value=jobs), \
                patch.object(issuer, "job_line", side_effect=AssertionError("不得读取日志")):
            for skipped in jobs["jobs"][1:]:
                for drift in (dict(head_sha="0"*40), dict(run_id=3), dict(run_attempt=2), dict(id=job["id"])):
                    with self.subTest(drift=drift), patch.dict(skipped, drift), self.assertRaises(VerificationError):
                        issuer.fetch(self.release, self.binding, "login")

    def test_scoped_login_requires_current_identity_and_terminal_success(self):
        for sequence in (10, 11, 12):
            binding = self.release.approval(self.binding | dict(fileName=self.names[sequence-1]))
            self.binding = binding
            run, jobs, _, _, line = self.job("login", stable.login.MODE)
            repo = dict(full_name=stable.oidc.REPO)
            run.update(head_sha=HEAD, path=stable.login.WORKFLOW, workflow_id=21, event="workflow_dispatch",
                       repository=repo, head_repository=repo, actor=dict(login=stable.oidc.OWNER),
                       triggering_actor=dict(login=stable.oidc.OWNER), run_attempt=1, head_branch="main",
                       display_title=stable.oidc.run_title(stable.login.MODE, batch=self.release.batch))
            for drift in ({}, dict(path="other"), dict(workflow_id=22), dict(head_sha="0"*40),
                          dict(conclusion="failure"), dict(status="in_progress", conclusion=None),
                          dict(head_repository=dict(full_name="other")), dict(event="push"),
                          dict(head_branch="other"), dict(display_title="other"), dict(run_attempt=2)):
                with self.subTest(sequence=sequence, drift=drift), patch.object(self.release, "check_source"), \
                        patch.object(stable.oidc, "github", side_effect=[run, run | drift, jobs]), \
                        patch.object(issuer, "job_line", return_value=line.strip()) as log:
                    if drift:
                        with self.assertRaises(VerificationError):
                            self.release.check_login(binding)
                        log.assert_not_called()
                    else:
                        self.assertTrue(self.release.check_login(binding)["success"])
                        log.assert_called_once_with("900", issuer.PREFIX)


if __name__ == "__main__":
    unittest.main()
