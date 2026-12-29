"""恢复端独立登记、只读观察和首次身份等待。全部原件与时钟仅在临时目录内合成。"""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import publish_106_stable as stable
    import stable_106_hosted_check as hosted
    import stable_106_issuer as issuer
    import stable_106_preflight as preflight
    from existing_106_proof import digest, utc
    from verify import ROOT, VerificationError
finally:
    del sys.path[0]


HEAD = "a" * 40
NOW = utc("2026-01-01T00:00:00Z")


def at(seconds):
    return (NOW + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def run(number, title, status, probe=False):
    repo = dict(full_name=stable.oidc.REPO)
    actor = dict(login=stable.oidc.OWNER)
    return dict(id=number, run_attempt=1, head_branch="main", head_sha=HEAD, event="workflow_dispatch",
                path=hosted.PROBE if probe else hosted.PUBLISH, workflow_id=22 if probe else 21,
                repository=repo, head_repository=repo.copy(), actor=actor, triggering_actor=actor.copy(),
                display_title=title, status=status, conclusion="success" if status == "completed" else None)


def queue_row(identity):
    return {k: identity[k] for k in ("path", "head_sha", "run_attempt", "conclusion", "updated_at")}


def observed_queue(workflows, rows):
    """走原预检分页与队列摘要计算，保留新增登录。"""
    def get(endpoint):
        if endpoint.startswith("actions/workflows?"):
            items = [dict(path=k, **v) for k, v in workflows.items()]
            return dict(total_count=len(items), workflows=items)
        wid = endpoint.split("/")[2]
        page = [dict(id=k, workflow_id=wid, status="completed", **v) for k, v in rows.items()
                if workflows[v["path"]]["id"] == wid]
        return dict(total_count=len(page), workflow_runs=page)

    with patch.object(stable.oidc, "github", side_effect=get):
        return preflight.queues(HEAD, None, {})


def observed_login(release, binding, identity, jobs, event):
    """以合成首次运行、作业和日志驱动既有登录解析，绝不调用真实 CLI。"""
    def get(endpoint):
        if endpoint.endswith("/jobs"):
            return jobs
        return identity

    line = at(4).encode() + b" " + issuer.PREFIX.encode() + json.dumps(event).encode()
    with patch.object(release, "head", return_value=HEAD), patch.object(release, "check_source"), \
            patch.object(stable.oidc, "github", side_effect=get), patch.object(issuer, "log_options", return_value=()), \
            patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=line)) as pipe:
        facts = release.check_login(binding)
        pipe.assert_called_once()
        return facts


class Fixture:
    """集成测试可复用的合成登记与独立后检输入，禁止用于真实登记。"""

    def __init__(self, root):
        self.root = root
        release = stable.Release()
        self.binding = release.historical_approval(dict(fileName=hosted.FILE, workflowCommit=HEAD, loginRun="101",
            draftId="17", assetId="18", tagObject=stable.ISSUER_TAG[2], tagCommit=stable.ISSUER_TAG[3]))
        self.scope = s = dict(binding=deepcopy(self.binding), beforeSha256="b"*64, actor=stable.oidc.OWNER,
            ref="refs/heads/main", executionGitlinks=stable.login.EXECUTION_GITLINKS.copy(), readerSha256="c"*64,
            publishWorkflowSha256=digest((ROOT / hosted.PUBLISH).read_bytes()), probeWorkflowSha256="d"*64,
            probePath=hosted.PROBE, publishId="21", probeId="22", probeName="只读验证", nonce="e"*32,
            probeJobName="verify", probeSteps=["检出", "复核登录"], ghVersion="2.1.0", ghOptions=[], approvedAt=at(10),
            evidenceUntil=at(500), verificationUntil=at(501), exclusiveUntil=at(502),
            budget=dict(attempts=6, requestMs=4000, titleMs=30000, readMs=30000, reserveMs=15000))
        login = run(101, stable.oidc.run_title(stable.login.MODE, batch=release.batch), "completed")
        login.update(created_at=at(1), updated_at=at(8))
        event = issuer.identity(self.binding, "login") | dict(startedAt=at(3), completedAt=at(4),
                                                              expires="2026-01-01T01:00:00.0000000Z")
        event_hash = digest(stable.encoded(event))
        steps = []
        for name in ["Set up job", *stable.LOGIN_STEPS[:-1], stable.ISSUE_LOGIN, stable.LOGIN_STEPS[-1],
                     "Post " + stable.CHECKOUT, "Complete job"]:
            result = "skipped" if name in (stable.EXCHANGE, stable.oidc.CHECK_STEP) else "success"
            step = dict(name=name, status="completed", conclusion=result)
            if name == stable.ISSUE_LOGIN:
                step.update(started_at=at(2), completed_at=at(5))
            steps.append(step)
        jobs = dict(total_count=3, jobs=[dict(id=201+i, run_id=101, run_attempt=1, head_sha=HEAD, name=name,
            status="completed", conclusion="skipped" if i else "success", steps=[] if i else steps)
            for i, name in enumerate((stable.login.MODE, stable.MODE, stable.oidc.JOB))])
        self.login = dict(first=login, current=deepcopy(login), jobs=jobs, eventSha256=event_hash)
        exact_title = "Verify 106 item 10 " + s["nonce"]
        probe = run(102, exact_title, "completed", True) | dict(created_at=at(11), updated_at=at(30))
        self.title = dict(dispatchRun="102", dispatchedAt=at(11), returnedAt=at(11.1), returnedNs=100_000_000, samples=[])
        for i in range(6):
            sample = {}
            for j, key in enumerate(("first", "current")):
                ns = 2_000_000_000 * i + 100_000_000 * (j+1)
                identity = run(102, exact_title if i == 5 else s["probeName"], "in_progress" if i == 5 else "queued", True)
                sample[key] = dict(startNs=ns, endNs=ns+99_999_999, startedAt=at(11+ns/1e9),
                                   completedAt=at(11.1+ns/1e9), identity=identity)
            self.title["samples"].append(sample)
        self.probe = dict(first=probe, current=deepcopy(probe), jobs=[dict(id=204, name="verify", run_id=102, run_attempt=1,
            head_sha=HEAD, status="completed", conclusion="success",
            steps=[dict(name=k, status="completed", conclusion="success") for k in s["probeSteps"]])],
            environment=dict(checkout=HEAD, workflowCommit=HEAD, remoteHead=HEAD, image="ubuntu-24.04",
                token="GITHUB_TOKEN", permissions=dict(actions="read", contents="read"), readerSha256=s["readerSha256"],
                workflowSha256=s["probeWorkflowSha256"], ghVersion=s["ghVersion"], ghOptions=[]),
            read=dict(startedAt=at(22), completedAt=at(24), startNs=5, endNs=2_000_000_004,
                      logRequests=[dict(jobId="201", method="GET", status=200, startNs=100, endNs=1_000_000_100)]),
            summaries=[dict(marker="STABLE106_HOSTED", probeRun="102", probeJob="204", nonce=s["nonce"],
                            loginRun="101", eventSha256=event_hash, readMs=2000)])
        workflows = {str(p.relative_to(ROOT)): dict(id=str(i+31), state="active")
                     for i, p in enumerate(sorted((ROOT / ".github/workflows").glob("publish-*.y*ml")))}
        workflows[hosted.PUBLISH]["id"] = "21"
        before = {"99": queue_row(login) | dict(head_sha="1"*40, updated_at=at(0))}
        after = before | {"101": queue_row(login)}
        self.queues = dict(workflows=workflows, before=before, after=deepcopy(after),
                           probeBefore={}, probeAfter={"102": queue_row(probe)})
        self.inputs = dict(before_sha256=s["beforeSha256"], login=observed_login(release, self.binding, login, jobs, event),
            before_queue=observed_queue(workflows, before), after_queue=observed_queue(workflows, after))
        self.report = dict(schemaVersion=1, scope="106-item10-hosted-readonly", actionsAllowed=False,
            workflowCommit=HEAD, fileName=hosted.FILE, uploadSha256=self.binding["uploadSha256"],
            beforeSha256=s["beforeSha256"], loginRun="101", probeRun="102", probeJob="204", nonce=s["nonce"],
            titleMs=10300, readMs=2000, observedAt=at(31), validUntil=at(500))
        self.pin = self.save()

    def save(self):
        refs = {}
        for name, data in zip(hosted.FILES, (self.scope, self.title, self.probe, self.login, self.queues), strict=True):
            raw = stable.encoded(data)
            (self.root / name).write_bytes(raw)
            refs[name] = dict(bytes=len(raw), sha256=digest(raw))
        evidence = stable.encoded(dict(references=refs))
        (self.root / "evidence.json").write_bytes(evidence)
        report = stable.encoded(self.report | dict(evidenceSha256=digest(evidence)))
        (self.root / "hosted.json").write_bytes(report)
        return hosted.HostedPin(self.root, digest(report), digest(evidence), deepcopy(self.scope), "102", "204")

    def verify(self, pin=None, clock=lambda: utc(at(40)), revoked=lambda: False):
        return hosted.verify_hosted(pin or self.pin, self.binding, **self.inputs, clock=clock, revoked=revoked)


class HostedTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.bundle = self.root / "observation"
        self.bundle.mkdir()
        self.f = Fixture(self.bundle)

    def test_terminal_updates_are_independent_but_cover_steps_and_precede_review(self):
        f = self.f
        for run_data, update in ((f.login, 9), (f.login, 7), (f.probe, 31), (f.probe, 29)):
            with patch.dict(run_data["first"], updated_at=at(update)):
                self.assertIs(f.verify(f.save())["actionsAllowed"], False)
        for data, earliest, latest in ((f.login, 4, 11), (f.probe, 23, 32)):
            for which in ("first", "current"):
                for key, value in (("created_at", at(0)), ("updated_at", at(earliest)), ("updated_at", at(latest)),
                                   ("updated_at", at(0)), ("conclusion", "failure"), ("run_attempt", 2)):
                    with self.subTest(which=which, key=key), patch.dict(data[which], {key: value}), \
                            self.assertRaises(VerificationError):
                        f.verify(f.save())
        with patch.dict(f.login["first"], updated_at=at(9)), patch.dict(f.login["current"], updated_at=at(7)), \
                self.assertRaises(VerificationError):
            f.verify(f.save())  # 队列仍指向 8 秒，须按当前运行核实。
        with patch.dict(f.probe["read"], startedAt=at(18), completedAt=at(20)), \
                patch.dict(f.probe["first"], updated_at=at(20)), self.assertRaises(VerificationError):
            f.verify(f.save())  # 覆盖读取，但不覆盖最后一轮标题核验。

    def test_samples_require_a_complete_match_after_a_title_transition(self):
        f = self.f
        previous, last = f.title["samples"][-2:]
        exact = last["current"]["identity"]
        generic = previous["first"]["identity"]
        with patch.dict(previous["current"], identity=exact):
            self.assertEqual(f.verify(f.save())["titleMs"], 10300)
            with patch.dict(last["first"], identity=generic), self.assertRaises(VerificationError):
                f.verify(f.save())
            with patch.dict(last["first"], identity=exact | dict(status="queued")), self.assertRaises(VerificationError):
                f.verify(f.save())
            with patch.dict(f.scope["budget"], titleMs=10299), self.assertRaises(VerificationError):
                f.verify(f.save())
        with patch.dict(last["first"], identity=exact | dict(status="queued")):
            self.assertIs(f.verify(f.save())["actionsAllowed"], False)
        for sample, identity in ((last["first"], generic), (last["current"], generic),
                                 (last["current"], exact | dict(status="queued")),
                                 (previous["current"], exact | dict(status="completed"))):
            with patch.dict(sample, identity=identity), self.assertRaises(VerificationError):
                f.verify(f.save())

    def test_inclusive_review_exclusive_deadline_and_history(self):
        f = self.f
        self.assertIs(f.verify(clock=lambda: utc(at(31)))["actionsAllowed"], False)
        self.assertEqual(f.verify(clock=lambda: utc(at(424)))["titleMs"], 10300)
        for t in (30, 425, 500, 600):
            with self.subTest(time=t), self.assertRaises(VerificationError):
                f.verify(clock=lambda: utc(at(t)))
        for revoked in (True, None, 0):
            with self.assertRaises(VerificationError):
                f.verify(revoked=lambda: revoked)
        with self.assertRaises(VerificationError):
            f.verify(clock=iter([utc(at(50)), utc(at(49))]).__next__)
        with self.assertRaises(VerificationError):
            f.verify(revoked=iter([False, True]).__next__)
        with patch.object(issuer, "clock", side_effect=AssertionError("历史不得查实时来源")):
            self.assertIsNone(hosted.replay_hosted(f.pin, f.binding, **f.inputs))
        (self.bundle / "probe.json").write_bytes(b"{}")
        with self.assertRaises(VerificationError):
            hosted.replay_hosted(f.pin, f.binding, **f.inputs)

    def test_independent_position_digest_and_actual_facts(self):
        f = self.f
        other = self.root / "copy"
        shutil.copytree(self.bundle, other)
        moved = f.save()
        f.scope["nonce"] = "1"*32
        f.save()
        with self.assertRaises(VerificationError):
            f.verify(moved)
        (self.bundle / "scope.json").write_bytes((other / "scope.json").read_bytes())
        for pin in (replace(f.pin, hosted_sha256="0"*64), replace(f.pin, evidence_sha256="0"*64),
                    replace(f.pin, probe_run="103"), replace(f.pin, probe_job="101"),
                    replace(f.pin, scope=f.scope)):
            with self.assertRaises(VerificationError):
                f.verify(pin)
        for data, key, value in ((f.inputs["before_queue"], "priorRuns", 0),
                                 (f.inputs["after_queue"], "priorRunsSha256", "0"*64),
                                 (f.inputs, "before_sha256", "0"*64),
                                 (f.inputs["login"]["issuer"]["event"], "role", "upload"),
                                 (f.inputs["login"], "jobId", "222"),
                                 (f.binding, "fileName", "other.snupkg")):
            with self.subTest(key=key), patch.dict(data, {key: value}), self.assertRaises(VerificationError):
                f.verify()
        self.bundle.rename(self.root / "original")
        self.bundle.symlink_to(other, target_is_directory=True)
        with self.assertRaises(VerificationError):
            f.verify()
        with self.assertRaises(VerificationError):
            f.verify(replace(f.pin, directory=self.root / "copy" / ".." / "copy"))

    def test_hard_link_duplicate_noncanonical_and_unlisted(self):
        path = self.bundle / "hosted.json"
        original = path.read_bytes()
        for raw in (original.replace(b"{", b'{"schemaVersion":1,', 1), original.rstrip()):
            path.write_bytes(raw)
            with self.assertRaises(VerificationError):
                self.f.verify(replace(self.f.pin, hosted_sha256=digest(raw)))
        path.write_bytes(original)
        other = self.root / "linked"
        other.hardlink_to(path)
        with self.assertRaises(VerificationError):
            self.f.verify()
        other.unlink()
        (self.bundle / "other").touch()
        with self.assertRaises(VerificationError):
            self.f.verify()

    def test_even_refingerprinted_evidence_must_cross_check(self):
        f = self.f
        first = f.title["samples"][0]["first"]
        last = f.title["samples"][-1]["current"]
        env = f.probe["environment"]
        jobs = f.login["jobs"]["jobs"]
        summary, = f.probe["summaries"]
        for record, key, wrong in (
                (f.report, "schemaVersion", True), (f.report, "actionsAllowed", 0),
                (f.report, "titleMs", 10299), (f.report, "readMs", 2000.0), (f.report, "probeRun", "0102"),
                (f.report, "validUntil", at(501)), (f.report, "observedAt", at(29)),
                (f.report, "unknown", None), (f.scope, "ref", "refs/heads/other"),
                (f.scope["budget"], "attempts", 5), (f.scope["budget"], "reserveMs", 120000),
                (f.scope["budget"], "readMs", 1999), (f.scope["budget"], "titleMs", 10299),
                (f.scope["budget"], "requestMs", 99), (f.scope, "actor", "someone"),
                (f.scope, "publishId", "22"), (f.scope, "ghOptions", ["--raw"]),
                (f.title, "dispatchRun", "103"), (f.title, "returnedNs", 4_000_000_001),
                (f.title, "returnedAt", at(10)), (first, "endNs", True),
                (first["identity"], "status", "waiting"), (last["identity"], "status", "completed"),
                (last["identity"], "run_attempt", True), (last, "startedAt", at(1)),
                (last, "endNs", 1), (last["identity"], "head_sha", "f"*40),
                (f.probe["current"], "run_attempt", 2), (f.probe, "jobs", f.probe["jobs"]*2),
                (f.probe["jobs"][0]["steps"][0], "conclusion", "skipped"),
                (f.probe["read"], "endNs", 2), (f.probe["read"], "completedAt", at(20)),
                (f.probe["read"], "logRequests", f.probe["read"]["logRequests"]*2),
                (f.probe["read"]["logRequests"][0], "status", 403),
                (f.probe["read"]["logRequests"][0], "jobId", "204"),
                (f.scope["budget"], "requestMs", 999),
                (f.probe, "summaries", [summary, summary]), (summary, "eventSha256", "a"*64),
                (summary, "loginRun", "102"), (summary, "marker", "STABLE106_HOSTED\r"),
                (env, "permissions", dict(actions="read", contents="write")), (env, "token", "PAT"),
                (env, "checkout", "1"*40), (env, "readerSha256", "d"*64), (env, "image", "other"),
                (env, "ghVersion", "2.2.0"), (f.login, "eventSha256", "0"*64),
                (jobs[0], "run_id", 102), (jobs[1], "id", jobs[0]["id"]), (jobs[1], "steps", [{}]),
                (jobs[2], "conclusion", "success"), (jobs[0]["steps"][5], "started_at", at(5)),
                (f.queues["after"], "103", f.queues["after"]["101"]), (f.queues, "probeAfter", {})):
            with self.subTest(key=key), patch.dict(record, {key: wrong}), self.assertRaises(VerificationError):
                f.verify(f.save())


class WaitTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.f = Fixture(root)
        self.binding = self.f.binding | dict(intent="9"*32, runId="103")
        self.response = dict(workflow_run_id=103)
        self.exact = run(103, stable.oidc.run_title(stable.MODE, self.binding["intent"], stable.Release().batch),
                         "in_progress")
        self.generic = run(103, hosted.GENERIC, "queued")
        self.elapsed = 0
        self.calls = []
        self.revoked = False
        self.enterContext(patch.object(hosted.time, "monotonic_ns", side_effect=lambda: int(self.elapsed*1e9)))
        self.enterContext(patch.object(hosted.time, "sleep", side_effect=self.advance))

    def advance(self, increment):
        self.elapsed += increment

    def clock(self):
        return utc(at(40+self.elapsed))

    def wait(self, responses, *, delay=0.125, clock=None, **options):
        iterator = iter(responses)

        def read(endpoint, *, timeout, include_status):
            self.calls.append((endpoint, timeout, include_status))
            self.advance(delay)
            result = next(iterator)
            if isinstance(result, Exception):
                raise result
            if callable(result):
                return result()
            return result

        return hosted.wait_identity(self.binding, self.response, self.f.pin, started_ns=0, started_at=utc(at(40)),
                                    clock=clock or self.clock, revoked=lambda: self.revoked, read=read, **options)

    def test_progress_between_gets_requires_both_exact_within_original_budget(self):
        queued = self.exact | dict(status="queued")
        self.assertEqual(self.wait([queued, self.exact]), self.exact)
        self.assertEqual(len(self.calls), 2)
        self.calls.clear()
        samples = []
        self.assertEqual(self.wait([self.generic, self.exact, self.exact, self.exact], samples=samples), self.exact)
        self.assertEqual(len(self.calls), 4)
        self.assertEqual([s["titleClass"] for s in samples], ["generic", "exact", "exact", "exact"])
        self.assertEqual([s["which"] for s in samples], ["first", "current"]*2)
        self.assertEqual(samples[-1]["endNs"], int(self.elapsed*1e9))
        for rows in ([self.exact, queued], [self.generic, self.exact, queued],
                     [self.generic, self.exact, self.generic], [self.generic, self.exact, self.exact | dict(id=202)],
                     [self.generic, self.exact, self.exact | dict(status="completed")], [self.generic]*11 + [self.exact]):
            self.calls.clear()
            self.elapsed = 0
            with self.assertRaises(VerificationError):
                self.wait(rows + [self.exact]*2)
            self.assertEqual(len(self.calls), len(rows))
        self.calls.clear()
        self.elapsed = 29.5
        with self.assertRaises(VerificationError):
            self.wait([self.generic, self.exact, self.exact, self.exact])
        self.assertEqual(len(self.calls), 4)
        self.calls.clear()
        self.elapsed = 0
        # 完整核验后最后一次可信 UTC 若已到时限，仍不能通过。
        ticks = iter([utc(at(40))]*9 + [utc(at(70))])
        with self.assertRaises(VerificationError):
            self.wait([self.generic, self.exact, self.exact, self.exact], clock=ticks.__next__)
        self.assertEqual(len(self.calls), 4)

    def test_five_queued_pairs_then_exact_and_fresh_current(self):
        for n in (0, 5):
            self.calls.clear()
            self.elapsed = 0
            self.assertEqual(self.wait([self.generic]*(n*2) + [self.exact]*2), self.exact)
            self.assertEqual(self.calls, [("actions/runs/103/attempts/1", 4, True),
                                          ("actions/runs/103", 4, True)]*(n+1))
            self.assertEqual(self.elapsed, n*2 + (n+1)*0.25)

    def test_never_retry_wrong_identity_or_late_title(self):
        for key, value in (("id", 104), ("run_attempt", 2), ("run_attempt", True), ("display_title", "other"),
                           ("actor", dict(login="other")), ("triggering_actor", dict(login="other")),
                           ("head_repository", {}), ("repository", {}), ("path", hosted.PROBE),
                           ("head_sha", "a"*39), ("head_branch", "dev"), ("event", "push"),
                           ("status", "completed"), ("status", "cancelled"), ("conclusion", "failure")):
            for n in (0, 1):
                self.calls.clear()
                with self.subTest(key=key, index=n), self.assertRaises(VerificationError):
                    self.wait([self.exact]*n + [self.exact | {key: value}] + [self.exact]*2)
                self.assertEqual(len(self.calls), n+1)
        for pair in ([self.generic | dict(status="waiting")], [self.exact, self.generic]):
            self.calls.clear()
            with self.assertRaises(VerificationError):
                self.wait(pair)
            self.assertEqual(len(self.calls), len(pair))
        self.calls.clear()
        with self.assertRaises(VerificationError):
            self.wait([self.generic, self.exact])  # 只有一侧见到精确标题，后续缺证不得成功。

    def test_lost_response_other_item_and_unexpected_run_never_read(self):
        for response in ({}, dict(workflow_run_id=True), dict(workflow_run_id=101), dict(workflow_run_id=102)):
            with patch.object(self, "response", response), self.assertRaises(VerificationError):
                self.wait([])
        for key, value in (("sequence", 11), ("intent", self.f.scope["nonce"]), ("loginRun", "104")):
            with patch.dict(self.binding, {key: value}), self.assertRaises(VerificationError):
                self.wait([])
        for used in (99, 101, 102, 201, 204):
            with patch.dict(self.binding, runId=str(used)), patch.dict(self.response, workflow_run_id=used), \
                    self.assertRaises(VerificationError):
                self.wait([])
        self.assertEqual(self.calls, [])

    def test_read_error_unknown_timeout_and_no_leak(self):
        with redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out:
            for failure in (OSError("offline-private"), TimeoutError("offline-private"),
                            subprocess.TimeoutExpired("offline-private", 1), None, RuntimeError("offline-private")):
                self.calls.clear()
                with self.assertRaises(VerificationError) as stopped:
                    self.wait([failure, self.exact])
                self.assertNotIn("offline-private", str(stopped.exception))
                self.assertEqual(len(self.calls), 1)
        self.assertEqual(err.getvalue()+out.getvalue(), "")

    def test_monotonic_utc_revocation_and_limits(self):
        def revoke():
            self.revoked = True
            return self.exact

        for delay, elapsed, clock, expected in ((4.01, 0, None, 1), (0.1, 30, None, 0), (0.125, 29.75, None, 2),
                (-0.1, 0, lambda: utc(at(40)), 1), (0.1, 0, iter([utc(at(42)), utc(at(41))]).__next__, 1),
                (0.1, 0, iter([utc(at(42)), utc(at(71))]).__next__, 1)):
            self.calls.clear()
            self.elapsed = elapsed
            with self.assertRaises(VerificationError):
                self.wait([self.exact]*2, delay=delay, clock=clock)
            self.assertEqual(len(self.calls), expected)
        self.elapsed = 0
        self.calls.clear()
        with self.assertRaises(VerificationError):
            self.wait([self.generic]*12 + [self.exact]*2)
        self.assertEqual(len(self.calls), 12)
        self.calls.clear()
        with self.assertRaises(VerificationError):
            self.wait([revoke, self.exact])
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
