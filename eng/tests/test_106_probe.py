"""第十件只读验证。通过离线控制引用、队列和 gh 管道驱动真实生成端与恢复读者。"""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import stable_106_probe as probe
    import stable_106_probe_observer as observer
    import test_106_hosted_check as sample
    from stable_106_probe import hosted, issuer, recover, stable
    from existing_106_proof import digest, utc
    from verify import ROOT, VerificationError
finally:
    del sys.path[:2]


HEAD = sample.HEAD
at = sample.at
SECRET = "private-body"
JOBS = "actions/runs/102/attempts/1/jobs"
APPROVAL = "4"*40
IMAGE = "##[group]Runner Image\nImage: ubuntu-24.04\n##[endgroup]\n"
PERMISSIONS = "##[group]GITHUB_TOKEN Permissions\n  Actions: read\n  Contents: read\n  Metadata: read\n##[endgroup]\n"


class Source:
    """独立控制端替身。时间和网络仅在内存中推进。"""

    def __init__(self, root):
        directory = root / "fixture"
        directory.mkdir()
        self.f = f = sample.Fixture(directory)
        s = f.scope
        s.update(readerSha256=recover.fingerprint(), probeWorkflowSha256=digest((ROOT / hosted.PROBE).read_bytes()),
                 probeName=probe.NAME, probeJobName=probe.JOB, probeSteps=probe.STEPS)
        f.probe["jobs"][0]["steps"] = [dict(name=k, status="completed", conclusion="success") for k in probe.STEPS]
        before = root / "before.json"
        fields = observer._pick(f.binding, "fileName tagCommit tagObject draftId assetId workflowCommit")
        before.write_bytes(stable.encoded(dict(actionsAllowed=False, observedAt=at(0), queue=f.inputs["before_queue"],
                                              scope=dict(fields=fields))))
        s["beforeSha256"] = f.inputs["before_sha256"] = digest(before.read_bytes())
        self.plan = observer.Plan(root, before, s, APPROVAL, observer._hash({}))
        self.tip = APPROVAL
        self.commits = {APPROVAL: self.commit("3"*40, observer.commitment(s, "201"))}
        self.values = observer.inputs(s)
        self.time = 10.5
        self.reads = self.post = self.guard = 0
        self.queued = 5
        self.done = self.stopped = False
        self.job_logs = []
        self.status = b"HTTP/2.0 200 OK\r\nContent-Type: text/plain\r\n\r\n"
        self.event = deepcopy(f.inputs["login"]["issuer"]["event"])
        self.log_options = b"--include"
        self.result = 0
        self.noise = b""
        self.diagnostics = PERMISSIONS + IMAGE
        self.extra = ""
        self.active = lambda row: row
        self.before_post = lambda: None
        self.env = dict(GITHUB_RUN_ID="102", GITHUB_WORKFLOW_SHA=HEAD, GITHUB_SHA=HEAD, ImageOS="ubuntu24",
            RUNNER_ENVIRONMENT="github-hosted", GITHUB_REPOSITORY=stable.oidc.REPO, GITHUB_EVENT_NAME="workflow_dispatch",
            GITHUB_WORKFLOW_REF=f"{stable.oidc.REPO}/{hosted.PROBE}@refs/heads/main", GITHUB_REF="refs/heads/main",
            GITHUB_ACTOR=stable.oidc.OWNER, GITHUB_TRIGGERING_ACTOR=stable.oidc.OWNER, GITHUB_JOB="verify",
            GITHUB_RUN_ATTEMPT="1", GH_TOKEN="synthetic", GITHUB_EVENT_PATH=str(root/"event.json"), PHASE="before")

    def approved(self):
        return self.plan

    def clock(self):
        return sample.NOW + timedelta(seconds=self.time)

    def revoked(self):
        return self.stopped

    def commit(self, parent, data):
        return dict(parents=[dict(sha=parent)], message=json.dumps(data))

    def advance(self, parent, record):
        if parent != self.tip:
            raise RuntimeError(SECRET)
        self.tip = ("5" if parent == APPROVAL else "6")*40
        self.commits[self.tip] = self.commit(parent, record)
        return self.tip

    def dispatch(self, endpoint, method, data, timeout):
        assert (endpoint, method, data, timeout) == (observer.DISPATCH, "POST", {"ref":"main","inputs":self.values}, 4)
        self.post += 1
        self.time = 11.1
        self.before_post()
        return dict(workflow_run_id=102)

    def live(self):
        self.guard += 1
        if self.stopped:
            raise RuntimeError(SECRET)

    def sleep(self, seconds):
        self.time += seconds

    def pipe(self, command, **kw):
        if command == ["git", "rev-parse", "HEAD"]:
            return subprocess.CompletedProcess(command, 0, stdout=HEAD)
        assert kw["stdout"] == subprocess.PIPE and kw["stderr"] == subprocess.DEVNULL
        if command == ["gh", "--version"]:
            return subprocess.CompletedProcess(command, 0, stdout=b"gh version 2.1.0 (sample)")
        if command == ["gh", "api", "--help"]:
            return subprocess.CompletedProcess(command, 0, stdout=self.log_options)
        assert command[:2] == ["gh", "api"] and command[-2] == "GET"
        job = command[-1].split("/")[-2]
        self.job_logs.append(job)
        if job == "201":
            assert "--include" in command and kw["timeout"] == 45
            assert ("--allow-escape-sequences" in command) == (b"--allow-escape-sequences" in self.log_options)
            if self.result == -1:
                raise subprocess.TimeoutExpired(command, 45, output=SECRET)
            self.time += 0.2
            raw = (at(4)+" "+issuer.PREFIX+json.dumps(self.event)).encode()
            return subprocess.CompletedProcess(command, self.result, stdout=self.status+raw+b"\n"+self.noise)
        assert job == "204"
        raw = self.diagnostics + at(23) + " " + self.success + "\n" + self.extra
        return subprocess.CompletedProcess(command, 0, stdout=raw.encode())

    def get(self, path, **kw):
        f = self.f
        if path.startswith("branches/"):
            name = path.split("/")[-1]
            return dict(name=name, protected=True, commit=dict(sha=HEAD if name == "main" else self.tip))
        if path.startswith("git/commits/"):
            sha = path.split("/")[-1]
            return self.commits[sha] | dict(sha=sha)
        if path.startswith("actions/workflows"):
            workflows = f.queues["workflows"] | {hosted.PROBE:dict(id="22",state="active")}
            if path.startswith("actions/workflows?"):
                return dict(workflows=[dict(path=k, **v) for k,v in workflows.items()], total_count=len(workflows))
            wid = path.split("/")[2]
            rows = f.queues["after"] | (f.queues["probeAfter"] if self.done else {})
            items = [dict(id=int(k), workflow_id=int(wid), status="completed", **v) for k,v in rows.items()
                     if workflows[v["path"]]["id"] == wid]
            return dict(total_count=len(items), workflow_runs=items)
        if path.startswith("actions/runs/101"):
            return f.login["jobs" if path.endswith("jobs") else "first" if path.endswith("/1") else "current"]
        if path == JOBS:
            job = deepcopy(f.probe["jobs"][0])
            if not self.done:
                job.update(status="in_progress", conclusion=None)
            return dict(total_count=1, jobs=[job])
        if path.startswith("actions/runs/102"):
            run = deepcopy(f.probe["current"])
            if not self.done and "timeout" in kw:
                self.reads += 1
                self.time += 0.02
                if self.reads <= 2*(self.queued+1):
                    if self.reads <= 2*self.queued:
                        run.update(status="queued", conclusion=None, display_title=probe.NAME)
                    else:
                        run.update(status="in_progress", conclusion=None)
                    return self.active(run)
                self.time = max(22, self.time)
                self.success = probe.line(self.observe())
                self.done = True
                self.time = max(self.time + 1, 31)
            if not self.done:
                run.update(status="in_progress", conclusion=None)
            return run
        raise AssertionError(path)

    def observe(self):
        approved = observer.commitment(self.f.scope, "201")
        return probe.observe(self.values, approved, self.live)


class Tests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.source = s = Source(self.root)
        self.enterContext(patch.dict(os.environ, s.env, clear=True))
        self.enterContext(patch.object(stable.login, "check_main", return_value=HEAD))
        self.source_check = self.enterContext(patch.object(stable.Release, "check_source"))
        self.enterContext(patch.object(stable.oidc, "github", side_effect=s.get))
        self.enterContext(patch.object(probe, "now", side_effect=s.clock))
        self.enterContext(patch.object(probe.time, "monotonic_ns", side_effect=lambda:round(s.time*1e9)))
        self.enterContext(patch.object(probe.time, "sleep", side_effect=s.sleep))
        self.enterContext(patch.object(subprocess, "run", side_effect=s.pipe))
        for owner, name in ((issuer, "exchange"), (stable.Release, "runner"), (stable, "github_write")):
            denied = self.enterContext(patch.object(owner, name, side_effect=AssertionError(name)))
            self.addCleanup(denied.assert_not_called)
        issuer.log_options.cache_clear()
        self.addCleanup(issuer.log_options.cache_clear)

    def collect(self):
        s = self.source
        path = observer.Observation(s).collect()
        self.assertEqual({p.name for p in path.iterdir()}, {*hosted.FILES, "hosted.json", "evidence.json"})
        self.assertEqual(s.job_logs, ["201","204"])
        self.assertEqual(s.post, 1)
        self.assertEqual(self.source_check.call_count, 4)
        # 只在隔离测试内代替独立登记。后检由另一路 Fixture 的真实读取链生成。
        pin = hosted.HostedPin(path, digest((path/"hosted.json").read_bytes()),
                               digest((path/"evidence.json").read_bytes()), s.f.scope,"102","204")
        hosted.replay_hosted(pin, s.f.binding, **s.f.inputs)
        report = hosted.verify_hosted(pin, s.f.binding, **s.f.inputs, clock=s.clock, revoked=s.revoked)
        self.assertIs(report["actionsAllowed"], False)
        return pin

    def test_complete(self):
        pin = self.collect()
        docs = hosted._bundle(pin)[1]
        self.assertEqual(len(docs["title.json"]["samples"]), 6)
        self.assertEqual(docs["probe.json"]["read"]["logRequests"][0]["status"], 200)
        self.assertNotIn(issuer.PREFIX, self.source.success)
        self.assertNotIn("expires", self.source.success)
        self.assertNotIn(SECRET, self.source.success)
        with self.assertRaises(VerificationError):
            observer.observe(self.source)
        self.assertEqual(self.source.post, 1)

    def test_first_match(self):
        self.source.queued = 0
        self.assertEqual(len(hosted._bundle(self.collect())[1]["title.json"]["samples"]), 1)

    def test_regression_after_match_cannot_recover_with_success(self):
        s = self.source
        s.queued = 0
        def respond(path, **kw):
            if path == "actions/runs/102" and s.reads == 2 and not s.done:
                s.reads += 1
                return s.f.probe["current"] | dict(status="queued", conclusion=None)
            return s.get(path, **kw)

        with patch.object(stable.oidc, "github", side_effect=respond):
            self.rejected()
        self.assertEqual((s.reads, s.post, s.job_logs), (3, 1, []))

    def test_regression_between_terminal_polls(self):
        s = self.source
        s.queued = 0
        s.active = lambda row: row | dict(status="queued")
        def respond(path, **kw):
            if path == "actions/runs/102" and 2 <= s.reads <= 3 and not s.done:
                s.reads += 1
                return s.f.probe["current"] | dict(status="in_progress" if s.reads == 3 else "waiting", conclusion=None)
            return s.get(path, **kw)

        with patch.object(stable.oidc, "github", side_effect=respond):
            self.rejected()
        self.assertEqual((s.reads, s.post, s.job_logs), (4, 1, []))

    def test_terminal_reread_conflict_before_job_log(self):
        s = self.source
        def respond(path, **kw):
            row = s.get(path, **kw)
            if s.done and path == "actions/runs/102/attempts/1":
                return row | dict(status="in_progress", conclusion=None)
            return row

        with patch.object(stable.oidc, "github", side_effect=respond):
            self.rejected()
        self.assertEqual((s.post, s.job_logs), (1, ["201"]))

    def test_title_failure(self):
        self.source.queued = 6
        self.rejected()
        self.assertEqual(self.source.reads, 12)
        self.assertEqual(self.source.job_logs, [])

    def rejected(self):
        with self.assertRaises(VerificationError) as error:
            observer.observe(self.source)
        self.assertNotIn(SECRET, str(error.exception))
        self.assertFalse((self.root/"observation"/"hosted.json").exists())
        self.assertLessEqual(self.source.post, 1)

    def test_late_queue_sample(self):
        s = self.source
        s.queued = 35
        s.f.scope["budget"].update(attempts=36, titleMs=95000)
        s.commits[APPROVAL] = s.commit("3"*40, observer.commitment(s.f.scope, "201"))
        s.f.probe["first"]["updated_at"] = s.f.probe["current"]["updated_at"] = at(83)
        s.f.queues["probeAfter"]["102"]["updated_at"] = at(83)
        report = hosted._bundle(self.collect())[0]
        self.assertGreater(report["titleMs"], 69000)

    def test_wrong_title(self):
        self.source.active = lambda row: row | dict(display_title="elsewhere")
        self.rejected()

    def test_terminal_match(self):
        self.source.active = lambda row: self.source.f.probe["current"]
        self.rejected()

    def test_attempt_changes(self):
        self.source.active = lambda row: row | dict(run_attempt=2)
        self.rejected()

    def test_clock_reversed(self):
        self.source.before_post = lambda: setattr(self.source, "time", 10)
        self.rejected()

    def test_slow_dispatch(self):
        self.source.before_post = lambda: setattr(self.source, "time", 15)
        self.rejected()

    def test_lost_response(self):
        def failure():
            raise TimeoutError(SECRET)
        self.source.before_post = failure
        self.rejected()
        self.rejected()
        self.assertEqual(self.source.post, 1)
        self.assertEqual(self.source.job_logs, [])

    def test_revoked(self):
        self.source.before_post = lambda: setattr(self.source, "stopped", True)
        self.rejected()
        self.assertEqual(self.source.job_logs, [])

    def test_missing_permission(self):
        self.source.diagnostics = IMAGE
        self.rejected()

    def test_extra_permission(self):
        self.source.diagnostics = PERMISSIONS.replace("Metadata: read", "IdToken: write")+IMAGE
        self.rejected()

    def test_duplicate_success(self):
        self.source.extra = probe.MARKER
        self.rejected()

    def test_bad_queue(self):
        self.source.f.queues["after"]["99"]["updated_at"] = at(5)
        self.rejected()
        self.assertEqual(self.source.post, 0)

    def test_job_refuses_login_drift_before_log(self):
        s = self.source
        for endpoint in ("first", "current"):
            for drift in (dict(head_sha="0"*40), dict(path=hosted.PROBE), dict(workflow_id=22),
                          dict(triggering_actor=dict(login="other")), dict(actor=dict(login="other")),
                          dict(status="in_progress", conclusion=None), dict(conclusion="failure"),
                          dict(run_attempt=True), dict(display_title="other"), dict(updated_at=at(4)),
                          dict(created_at=at(0)), dict(updated_at=at(11))):
                with self.subTest(endpoint=endpoint, drift=drift), patch.dict(s.f.login[endpoint], drift):
                    s.job_logs.clear()
                    with self.assertRaises(VerificationError):
                        s.observe()
                    self.assertEqual(s.job_logs, [])
                    self.assertIsNone(issuer.log_observation.get())
        with patch.dict(s.f.login["first"], workflow_id=77), patch.dict(s.f.login["current"], workflow_id=77):
            s.job_logs.clear()
            with self.assertRaises(VerificationError):
                s.observe()
            self.assertEqual(s.job_logs, [])

    def test_skipped_login_jobs_must_belong_to_same_attempt(self):
        s = self.source
        for job in s.f.login["jobs"]["jobs"][1:]:
            for drift in (dict(head_sha="0"*40), dict(run_attempt=True), dict(run_id=99), dict(id=201)):
                with self.subTest(name=job["name"], drift=drift), patch.dict(job, drift):
                    s.job_logs.clear()
                    with self.assertRaises(VerificationError):
                        s.observe()
                    self.assertEqual(s.job_logs, [])

    def test_job_one_call(self):
        s = self.source
        for name, value in (("status",b""), ("status",b"HTTP/2 302\n\nHTTP/2 200\n\n"),
                            ("status",b"HTTP/2 403\n\n"), ("status",b"HTTP/2 200\n\nHTTP/2 200\n\n"),
                            ("result",1), ("result",-1), ("noise",issuer.PREFIX.encode()),
                            ("event",s.event | dict(role="upload")), ("event",s.event | dict(completedAt=at(8)))):
            s.job_logs.clear()
            s.time = 22
            with self.subTest(name=name), patch.object(s, name, value), self.assertRaises(VerificationError):
                s.observe()
            self.assertEqual(s.job_logs, ["201"])
            self.assertIsNone(issuer.log_observation.get())

    def test_cli_capability(self):
        s = self.source
        s.log_options = b"--allow-escape-sequences"
        with self.assertRaises(VerificationError):
            s.observe()
        self.assertEqual(s.job_logs, [])
        issuer.log_options.cache_clear()
        s.log_options += b" --include"
        s.f.scope["ghOptions"] = ["--allow-escape-sequences"]
        s.time = 22
        self.assertEqual(s.observe()["environment"]["ghOptions"], ["--allow-escape-sequences"])
        self.assertEqual(s.job_logs, ["201"])

    def test_precheckout(self):
        s = self.source
        text = (ROOT / hosted.PROBE).read_text()
        self.assertEqual(text.count("uses:"), 1)
        self.assertIn("persist-credentials: false", text)
        for excluded in ("id-token:", "write", "secrets.", "environment:", "nuget-r5", "upload-artifact"):
            self.assertNotIn(excluded, text)
        block = text.split("<<'PY'\n")[1].split("\n          PY")[0]
        namespace = {}
        exec("\n".join(row[10:] for row in block.splitlines()).split("\ntry:\n    result = bootstrap()")[0], namespace)
        namespace["get"] = lambda endpoint: (s.get(endpoint), s.clock())
        namespace["datetime"] = type("Time", (), {"now":lambda _:s.clock(),
                                                  "strptime":namespace["datetime"].strptime})
        event = dict(inputs=s.values, repository=dict(full_name=stable.oidc.REPO), sender=dict(login=stable.oidc.OWNER))
        path = Path(os.environ["GITHUB_EVENT_PATH"])
        path.write_bytes(stable.encoded(event))
        gate = namespace["bootstrap"]
        with self.assertRaises((KeyError,ValueError)):
            gate()
        key = observer.commitment(s.f.scope,"201")["requestSha256"]
        claim = s.advance(APPROVAL, dict(consumed=key))
        with self.assertRaises((KeyError,ValueError)):
            gate()
        s.advance(claim, dict(request=key,run="102"))
        self.assertEqual(gate(),0)
        old = json.loads(s.commits[APPROVAL]["message"])
        old.pop("publishId")
        with patch.dict(s.commits[APPROVAL], message=json.dumps(old)), self.assertRaises(ValueError):
            gate()
        for k,v in dict(GITHUB_ACTOR="other", GITHUB_RUN_ID="103", GITHUB_RUN_ATTEMPT="2",
                        GITHUB_SHA="b"*40, ACTIONS_ID_TOKEN_REQUEST_TOKEN="synthetic").items():
            with patch.dict(os.environ, {k:v}), self.assertRaises(ValueError):
                gate()
        for extra in (dict(login_run="123"), dict(draft_id="999"),dict(command="x"),dict(nonce="c"*32)):
            path.write_bytes(stable.encoded(event | dict(inputs=s.values | extra)))
            with self.assertRaises(ValueError):
                gate()
        path.write_bytes(stable.encoded(event))
        for second in (9, 500):
            s.time = second
            with self.assertRaises(ValueError):
                gate()
        s.time = 12
        with patch.object(s, "tip", claim), self.assertRaises((ValueError,KeyError)):
            gate()
        with patch.dict(os.environ, PHASE="read"), patch.object(subprocess, "check_output", return_value=b"wrong"):
            with self.assertRaises(ValueError):
                gate()
        self.assertEqual(s.job_logs, [])
        self.assertEqual(s.post, 0)

    def test_output_filter(self):
        s = self.source
        approved = observer.commitment(s.f.scope, "201")
        s.time = 22
        with redirect_stderr(StringIO()) as errors, redirect_stdout(StringIO()) as output:
            self.assertEqual(probe.emit(s.values, approved, s.live), 0)
        self.assertEqual(errors.getvalue(), "")
        self.assertEqual(output.getvalue().count(probe.MARKER), 1)
        payload = json.loads(output.getvalue().removeprefix(probe.MARKER))
        self.assertEqual(set(payload), {"read", "summary", "environment"})
        self.assertNotIn(issuer.PREFIX, output.getvalue())
        s.result = 1
        with redirect_stderr(StringIO()) as errors, redirect_stdout(StringIO()) as output:
            self.assertEqual(probe.emit(s.values, approved, s.live), 1)
        self.assertEqual(errors.getvalue(), "")
        self.assertEqual(output.getvalue(), "gh 非零退出\n")
        with patch.object(probe, "observe", side_effect=RuntimeError(SECRET)), redirect_stdout(StringIO()) as output:
            self.assertEqual(probe.emit(s.values, approved, s.live), 1)
        self.assertEqual(output.getvalue(), "只读验证未完成\n")

    def test_atomic_claim_and_interruption(self):
        s = self.source
        first, second = observer.Observation(s), observer.Observation(s)
        def interleave():
            with self.assertRaises(FileExistsError):
                second.collect()
            raise RuntimeError(SECRET)
        s.before_post = interleave
        with self.assertRaises(RuntimeError):
            first.collect()
        self.rejected()
        self.assertEqual(s.post, 1)
        self.assertEqual(s.job_logs, [])

    def test_external_claim_race(self):
        s = self.source
        advance = s.advance
        def race(parent, record):
            advance(parent, record)
            return advance(parent, record)
        with patch.object(s, "advance", side_effect=race):
            self.rejected()
        self.assertEqual(s.post, 0)

    def test_different_directory_cannot_reuse_consumed_control_after_lost_response(self):
        s = self.source
        def fail():
            raise TimeoutError

        s.before_post = fail
        self.rejected()
        self.assertNotEqual(s.tip, APPROVAL)
        other = self.root/"separate"
        other.mkdir()
        with patch.object(s, "plan", replace(s.plan, root=other)):
            self.rejected()
            self.assertFalse((other/"observation").exists())
        self.assertEqual((s.post, s.job_logs), (1, []))

    def test_revocation_between_claim_and_dispatch_is_final(self):
        s = self.source
        advance = s.advance
        def revoke(parent, record):
            tip = advance(parent, record)
            s.stopped = True
            return tip

        with patch.object(s, "advance", side_effect=revoke):
            self.rejected()
        self.assertNotEqual(s.tip, APPROVAL)
        self.rejected()
        self.assertEqual((s.post, s.job_logs), (0, []))

    def test_revoked_during_log_read_rejects_result_without_retry(self):
        s = self.source
        def revoke(command, **kw):
            result = s.pipe(command, **kw)
            if s.job_logs:
                s.stopped = True
            return result

        with patch.object(subprocess, "run", side_effect=revoke):
            self.rejected()
        self.rejected()
        self.assertEqual((s.post, s.job_logs), (1, ["201"]))
        self.assertFalse(hasattr(s, "success"))

    def test_approval_revoked_before_log(self):
        s = self.source
        def revoke():
            if s.guard:
                s.stopped = True
            s.live()
        with self.assertRaises(RuntimeError):
            probe.observe(s.values, observer.commitment(s.f.scope, "201"), revoke)
        self.assertEqual(s.job_logs, [])

    def test_synthetic_tamper(self):
        s = self.source
        pin = self.collect()
        report, data = hosted._bundle(pin)
        changes = [
            ("probe.json", ("read","logRequests",0,"status"), 403),
            ("probe.json", ("read","logRequests",0,"endNs"), 1),
            ("probe.json", ("summaries",0,"eventSha256"), "0"*64),
            ("probe.json", ("environment","image"), "unexpected"),
            ("probe.json", ("current","run_attempt"), 2),
            ("login.json", ("eventSha256",), "0"*64),
            ("queues.json", ("after","99","run_attempt"), 2),
        ]
        for i,(name, keys, value) in enumerate(changes):
            with self.subTest(name=name, keys=keys):
                copy = deepcopy(data)
                item = copy[name]
                for key in keys[:-1]:
                    item = item[key]
                item[keys[-1]] = value
                path = self.root/f"forged-{i}"
                path.mkdir()
                refs = {}
                for filename, doc in copy.items():
                    raw = stable.encoded(doc)
                    (path/filename).write_bytes(raw)
                    refs[filename] = dict(bytes=len(raw),sha256=digest(raw))
                evidence = stable.encoded(dict(references=refs))
                (path/"evidence.json").write_bytes(evidence)
                raw = stable.encoded(report | dict(evidenceSha256=digest(evidence)))
                (path/"hosted.json").write_bytes(raw)
                fake = replace(pin, directory=path, hosted_sha256=digest(raw), evidence_sha256=digest(evidence))
                with self.assertRaises(VerificationError):
                    hosted.replay_hosted(fake, s.f.binding, **s.f.inputs)

    def test_disallowed_input_or_control(self):
        s = self.source
        s.commits[APPROVAL]["message"] = "{}"
        self.rejected()
        self.assertEqual(s.post, 0)

    def test_cli_failure_one_attempt(self):
        s = self.source
        s.result = 1
        self.rejected()
        self.assertEqual(s.job_logs, ["201"])
        self.assertEqual(s.post, 1)

    def test_fifth_miss(self):
        s = self.source
        s.f.scope["budget"]["attempts"] = 5
        s.commits[APPROVAL] = s.commit("3"*40, observer.commitment(s.f.scope, "201"))
        self.rejected()
        self.assertEqual(s.reads, 10)
        self.assertEqual(s.post, 1)

    def test_control_mismatch_after_checkout(self):
        s = self.source
        s.time = 22
        for key, bad in (("readerSha256", "f"*64), ("workflowSha256","f"*64), ("loginJob","999"),
                         ("ghVersion","1.0.0"), ("probeId","1"), ("publishId","1")):
            with self.subTest(key=key), self.assertRaises(VerificationError):
                probe.observe(s.values, observer.commitment(s.f.scope,"201") | {key:bad}, s.live)
        self.assertEqual(s.job_logs, [])


if __name__ == "__main__":
    unittest.main()
