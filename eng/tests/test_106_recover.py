"""原第十件专用恢复。使用隔离双账、模拟托管 API 和独立核准来源。"""

from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from tempfile import TemporaryDirectory
from email.utils import format_datetime
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import publish_106_stable as stable
    import stable_106_recover as recovery
    import stable_106_verify as verify
    import test_106_unsent as original
    import test_106_registry as registry_case
    import test_106_probe as producer
    import test_106_workflow as workflow
    import test_106_hosted_check as probe
    from stable_106_recover import gate, hosted, issuer, preflight, unsent
    from existing_106_proof import digest, ref, utc
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.spawn = subprocess.Popen
        self.push = stable.oidc.push_archive
        methods = {name: getattr(stable.Release, name) for name in ("check_login", "run", "facts", "draft", "gate", "head", "release_tag")}
        fetch, clock = issuer.fetch, issuer.clock
        u = self.u = original.UnsentTests()
        self.addCleanup(u.doCleanups)
        u.setUp()
        self.root, self.work, self.case = u.root, u.work, u.case
        self.release = self.case.release
        self.path = self.case.path
        self.directory = self.root / "decisions"
        self.directory.mkdir()
        self.enterContext(patch.object(probe, "NOW", utc("2026-01-03T00:00:00Z")))
        self.enterContext(patch.object(issuer, "fetch", fetch))
        self.enterContext(patch.multiple(stable.Release, **methods))
        self.git = workflow.Repository("3"*40, "2"*40)
        self.git.main = probe.HEAD
        self.git.links[probe.HEAD] = stable.login.EXECUTION_GITLINKS.copy()
        self.git.workflow[probe.HEAD] = workflow.NEW
        self.git.workflow["1"*40] = workflow.OLD
        self.enterContext(patch.object(stable.Release, "check_source"))
        bundle = self.root / "probe"
        bundle.mkdir()
        # 仅将合成签发事件移至原失败之后。固定到期时间也同步平移。
        real = issuer.expiry
        with patch.object(issuer, "expiry", side_effect=lambda x: real(x.replace("01-01", "01-03"))):
            f = self.f = probe.Fixture(bundle)
        self.now = probe.at(0)
        # 还原旧夹具替代的独立校时函数，在实际 HTTPS 请求边界计数。
        self.enterContext(patch.object(issuer, "clock", clock))
        self.enterContext(patch.object(issuer, "now", side_effect=lambda: utc(self.now)))
        self.connection = self.enterContext(patch.object(issuer, "HTTPSConnection")).return_value
        self.response = self.connection.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.headers.get_all.return_value = ["Date"]
        self.response.getheader.side_effect = lambda name, default=None: (
            format_datetime(utc(self.now), usegmt=True) if name == "Date" else default)
        self.enterContext(patch.object(preflight, "checkout"))
        self.enterContext(patch.object(preflight, "inventory", return_value=stable.load(stable.INDEX)))
        self.enterContext(patch.object(preflight, "command", side_effect=self.command))
        self.enterContext(patch.object(stable.oidc, "github", side_effect=self.get))
        self.enterContext(patch.object(stable.oidc, "draft_assets", side_effect=self.assets))
        self.enterContext(patch.object(recovery.existing.public, "draft", self.draft))
        self.enterContext(patch.object(stable, "github_write", self.write))
        self.enterContext(patch.object(issuer, "log_options", return_value=()))
        self.enterContext(patch.object(subprocess, "run", side_effect=self.log))
        self.enterContext(patch.object(stable.Release, "readback", side_effect=self.readback))
        self.enterContext(patch.object(stable.Release, "verify_public", side_effect=self.dependency))
        self.case.archive.get.side_effect = lambda url: (dict(url=url, effectiveUrl=self.u.inputs["archive"]["effectiveUrl"],
                                                              httpStatus=404), None)
        self.old = self.u.inputs["run"]
        self.targets = []
        self.sent = []
        self.label = ""
        self.new = None
        self.logged = False
        self.pins = {}
        self.reader = recovery.fingerprint()
        self.workflow = self.root / hosted.PROBE
        self.workflow.parent.mkdir(parents=True)
        self.workflow.write_bytes((stable.ROOT / hosted.PROBE).read_bytes())
        root = stable.ROOT
        self.enterContext(patch.object(recovery, "regular", side_effect=lambda p: recovery.existing.regular(
            self.workflow if p == root / hosted.PROBE else p)))
        self.anchor()
        self.slot = self.root / "registration-slot"
        self.slot.mkdir()
        self.generation = 0
        self.previous = None
        self.enterContext(patch.object(recovery.registry, "_SLOT", self.slot))
        self.enterContext(patch.object(recovery.registry, "_platform", return_value=True))
        self.enterContext(patch.object(recovery.registry, "_seen", ()))
        registry_case.RegistryTests.simulate(self)
        self.tools = dict(gh="gh version 2.1.0", git="git version 2", dotnet="10.0.405", python="3.12")
        self.enterContext(patch.object(recovery, "_versions", return_value=self.tools))
        self.decision("inspect", 0)

    def publish(self, stage):
        # 仅测试替身能追加隔离代。仍由真实读取端逐级打开和复读，不能从内存直接注入登记。
        reg = self.reg
        detail = None
        if stage == "inspect":
            detail = dict(source=str(self.slot), root=str(reg.anchor.root), registration=str(reg.anchor.registration),
                          sha256=reg.anchor.sha256, directory=str(self.directory), index=reg.index)
        elif stage == "inspect-after":
            pin = reg.probe
            detail = dict(directory=str(pin.directory), hostedSha256=pin.hosted_sha256,
                          evidenceSha256=pin.evidence_sha256, scope=pin.scope, probeRun=pin.probe_run,
                          probeJob=pin.probe_job)
        elif stage == "submit":
            pages = {"actions/workflows": 1} | {
                f"actions/workflows/{v['id']}/runs": 1 for v in self.f.queues["workflows"].values()}
            segments = {key: dict(limitMs=20000 if key == "identity" else 4000, observedNs=1_000_000)
                        for key in recovery.timing._STEPS}
            proof = dict(schemaVersion=1, indexSha256=reg.index, readerSha256=self.reader,
                         beforeSha256=self.pins["before"], afterSha256=self.pins["after"],
                         submitSha256=self.pins["submit"], hostedSha256=reg.probe.hosted_sha256, tools=self.tools,
                         hostedGhVersion=reg.probe.scope["ghVersion"], pages=pages, segments=segments,
                         budgetSha256=digest(stable.encoded(reg.probe.scope["budget"])))
            detail = dict(measurementSha256=self.file("measurement", proof)["sha256"])
        self.generation += 1
        pins = {key: self.pins[key] for key in recovery.registry._ADDITIONS[stage].split()}
        row = dict(generation=self.generation, previous=self.previous, stage=stage, pins=pins, detail=detail)
        self.previous = registry_case.save(self.slot / f"{self.generation}.json", row)
        registry_case.save(self.slot / "current.json", dict(generation=self.generation, sha256=self.previous))

    def file(self, name, value):
        raw = stable.encoded(value)
        path = self.directory / (name + ".json")
        path.write_bytes(raw)
        return ref(path.relative_to(self.root).as_posix(), raw)

    def anchor(self):
        h = self.u.review()
        common = dict(registrationSha256=self.u.anchor.sha256, bindingSha256=h["bindingSha256"],
                      ledgerSha256=h["ledgerSha256"], pairLedgerSha256=h["pairLedgerSha256"],
                      workflowCommit=probe.HEAD, readerSha256=self.reader, probeWorkflowSha256=sha256(self.workflow))
        joint = self.file("joint", dict(**common, legacyCommit=unsent.COMMIT, legacyReaderSha256=unsent.legacy_reader(),
            historySha256=recovery.continuation.APPROVAL, prefix=9, replayed=True, delivered=True,
            isolatedRestart=True, readOnlyWorkflowApproved=True, actionsAllowed=False))
        window = dict(startsAt=probe.at(0), expiresAt=probe.at(502))
        channels = self.file("channels", dict(**window, bindingSha256=h["bindingSha256"], since=original.LOGIN,
            exclusive=True, checks={key: dict(submissions=0, retries=0, unresolved=0, checked=True)
                                    for key in recovery.CHANNELS | {"operators", "devices"}}, revocation="独立撤销"))
        rights = self.file("rights", dict(repository=stable.oidc.REPO, owner=stable.oidc.OWNER,
            environment=stable.hosted.ENVIRONMENT, signingVerified=True, accountVerified=True, workflowCommit=probe.HEAD,
            permissions={item["id"]: dict(owner=True, main=True, symbols=True) for item in self.release.items.values()},
            login={"contents": "read", "id-token": "write"},
            upload={"actions": "read", "contents": "write", "id-token": "write"}))
        index = self.file("index", dict(schemaVersion=1, **common, **window, fileName=hosted.FILE,
            uploadSha256=self.u.binding["uploadSha256"], directory="decisions", inventorySha256=stable.INDEX_SHA,
            evidence=dict(joint=joint, channels=channels, rights=rights)))
        self.reg = recovery.Registration(self.u.anchor, self.directory, index["sha256"], self.pins, revoked=False)

    def decision(self, name, when, **values):
        self.pins[name] = self.file(name, dict(action=name, indexSha256=self.reg.index, approvedAt=probe.at(when),
                               expiresAt=probe.at(500), authorized=True, count=1, **values))["sha256"]
        self.publish(name)

    def process(self, stage, code=0):
        result = self.case.invoke("recover-unsent", stage, cli=stable.main, code=code)
        if code == 0 and stage != "submit":
            return json.loads(result)

    def command(self, *argv):
        stable.oidc.limited(45)
        if argv[1] == "auth":
            return ""
        if "user" in argv:
            return json.dumps(dict(id=3461709, login=stable.oidc.OWNER))
        return json.dumps(dict(id=1469580541, full_name=stable.oidc.REPO, owner=dict(id=3461709),
                               default_branch="main", permissions=dict(push=True)))

    def get(self, endpoint, **kwargs):
        stable.oidc.limited(kwargs.get("timeout", 45))
        if kwargs.get("method") in ("POST", "PATCH"):
            return stable.github_write(endpoint, kwargs["method"], kwargs["data"])
        if endpoint.startswith("environments/"):
            return dict(id=701, name=stable.hosted.ENVIRONMENT, protection_rules=[], deployment_branch_policy=None)
        if endpoint.startswith(("compare/", "git/", "contents/")):
            return self.git.get(endpoint)
        if endpoint.startswith("releases/"):
            return dict(prerelease=False, target_commitish=self.u.binding["tagCommit"])
        runs = [self.old | dict(workflow_id=21)]
        if self.logged:
            runs.append(self.f.login["current"])
        if self.new:
            runs.append(self.new)
        if endpoint.startswith("actions/workflows?"):
            rows = [dict(path=k, **v) for k, v in self.f.queues["workflows"].items()]
            return dict(total_count=len(rows), workflows=rows)
        if endpoint.startswith("actions/workflows/"):
            wid = endpoint.split("/")[2]
            rows = runs if wid in ("21", stable.hosted.WORKFLOW) else []
            return dict(total_count=len(rows), workflow_runs=rows)
        if endpoint.startswith("actions/runs/911"):
            if endpoint.endswith("/jobs"):
                return self.u.inputs["jobs"]
            return self.old | {key: dict(login=stable.oidc.OWNER) for key in ("actor", "triggering_actor")} | {
                key: dict(full_name=stable.oidc.REPO) for key in ("repository", "head_repository")}
        if endpoint.startswith("actions/runs/101"):
            return self.f.login["jobs"] if endpoint.endswith("/jobs") else self.f.login["current"]
        if endpoint.startswith("actions/runs/912"):
            return self.jobs if endpoint.endswith("/jobs") else self.new
        raise AssertionError(endpoint)

    def log(self, command, **options):
        job = command[-1].split("/")[-2]
        claim = self.event if job == "201" else self.upload
        line = claim["completedAt"] + " " + issuer.PREFIX + json.dumps(claim)
        return subprocess.CompletedProcess(command, 0, stdout=line.encode())

    def assets(self, *_args, **_kwargs):
        for _ in range(2):
            stable.oidc.limited(45)
        labels = self.case.ledger().expected_labels()
        labels[hosted.FILE] = self.label
        return {name: dict(id=i, label=labels[name]) for i, name in enumerate(self.release.items, 301)}

    def draft(self, book):
        book.release.release_tag(book.records[0]["binding"])
        rows = self.assets()
        value = dict(ids={k: str(v["id"]) for k, v in rows.items()}, labels={k: v["label"] for k, v in rows.items()})
        recovery.existing.public.validate_draft(book, 10, value, book.pair.verified_refs())
        return value

    def dependency(self, name, folder, **kwargs):
        return dict(version="0.2.0", status="verified")

    def readback(self, item, directory):
        stable.oidc.limited(20)
        if self.targets and directory.name != "target":
            data = self.targets.pop(0)
            directory.mkdir()
            (directory / "receipt.json").write_bytes(stable.encoded(data))
            return data
        shutil.copytree(self.u.gate / "target", directory)
        return stable.load(directory / "receipt.json")

    def write(self, path, method, data):
        self.sent.append(method)
        row = stable.load(self.path)["records"][-1]
        if method == "POST":
            self.assertNotIn("runId", row["binding"])
            self.assertEqual(data["inputs"]["intent"], row["binding"]["intent"])
            title = stable.oidc.run_title(stable.MODE, data["inputs"]["intent"], self.release.batch)
            self.new = probe.run(912, title, "in_progress") | dict(updated_at=self.now, created_at=self.now)
            return dict(workflow_run_id=912)
        self.assertTrue(row["permitAttempted"])
        self.assertEqual(data["label"], stable.permit(row["binding"]))
        self.label = data["label"]
        return dict(id=310, label=self.label)

    def before(self):
        result = self.process("before")
        self.assertFalse(result["actionsAllowed"])
        self.pins["before"] = sha256(self.directory / "before.json")
        return result

    def login(self, *, produce=False):
        self.logged = True
        self.now = probe.at(40)
        f = self.f
        f.scope["budget"]["reserveMs"] = 90000
        f.binding.update(assetId="310", draftId="200")
        f.report["beforeSha256"] = self.pins["before"]
        f.scope.update(binding=f.binding, beforeSha256=self.pins["before"], readerSha256=self.reader,
                       probeWorkflowSha256=sha256(self.workflow))
        f.probe["environment"].update(readerSha256=self.reader, workflowSha256=sha256(self.workflow))
        self.event = f.inputs["login"]["issuer"]["event"] | dict(expires="2026-01-03T01:00:00.0000000Z")
        event_hash = digest(stable.encoded(self.event))
        f.probe["summaries"][0]["eventSha256"] = event_hash
        f.login["eventSha256"] = event_hash
        before = {"911": probe.queue_row(self.old)}
        f.queues.update(before=before, after=before | {"101": probe.queue_row(f.login["current"])})
        self.reg = replace(self.reg, probe=self.observe() if produce else f.save())
        self.decision("login", 1, beforeSha256=self.pins["before"])
        self.decision("probe", 10, beforeSha256=self.pins["before"], scopeSha256=digest(stable.encoded(f.scope)))
        self.decision("inspect-after", 32, beforeSha256=self.pins["before"], hostedSha256=self.reg.probe.hosted_sha256,
                      loginRun="101")

    def approve(self, *, produce=False):
        self.before()
        self.login(produce=produce)
        result = self.process("after")
        self.assertFalse(result["actionsAllowed"])
        self.pins.update(approval=result["approvalSha256"], after=sha256(self.directory / "after.json"))
        self.decision("submit", 41, afterSha256=self.pins["after"], approvalSha256=self.pins["approval"],
                      titleVerified=True, hostedReadVerified=True)
        self.now = probe.at(42)

    def observe(self):
        # 从本次前检构造独立控制替身，运行真实的只读生产和观察端，并保留完整七份输出。
        f = self.f
        root = self.root / "observation-control"
        root.mkdir()
        real = issuer.expiry
        with patch.object(issuer, "expiry", side_effect=lambda x: real(x.replace("01-01", "01-03"))):
            source = producer.Source(root)
        observer, job = producer.observer, producer.probe
        f.scope.update(probeName=job.NAME, probeJobName=job.JOB, probeSteps=job.STEPS)
        f.probe["jobs"][0]["steps"] = source.f.probe["jobs"][0]["steps"]
        source.f = f
        source.event = self.event
        source.values = observer.inputs(f.scope)
        source.plan = observer.Plan(root, self.directory / "before.json", f.scope, producer.APPROVAL,
                                    observer._hash({}))
        source.commits[producer.APPROVAL] = source.commit("3"*40, observer.commitment(f.scope, "201"))
        with patch.dict(os.environ, source.env, clear=True), patch.object(stable.oidc, "github", source.get), \
                patch.object(stable.login, "check_main", return_value=probe.HEAD), \
                patch.object(job, "now", source.clock), patch.object(job.time, "sleep", source.sleep), \
                patch.object(job.time, "monotonic_ns", side_effect=lambda: round(source.time*1e9)), \
                patch.object(subprocess, "run", source.pipe):
            path = observer.Observation(source).collect()
        self.assertEqual((source.post, source.job_logs), (1, ["201", "204"]))
        return hosted.HostedPin(path, sha256(path / "hosted.json"), sha256(path / "evidence.json"),
                                f.scope, "102", "204")

    def test_producer_through_registry_and_submit(self):
        self.approve(produce=True)
        pin = recovery.registered().probe
        self.assertEqual(pin, self.reg.probe)
        self.assertEqual({p.name for p in pin.directory.iterdir()}, {*hosted.FILES, "hosted.json", "evidence.json"})
        events = []
        original = recovery.timing.Window.timeout

        def trace(window, seconds):
            actual = original(window, seconds)
            self.assertTrue(0 < actual <= seconds)
            events.append((window.active, seconds, actual))
            return actual

        with patch.object(recovery.timing.Window, "timeout", trace), \
                patch.object(stable.oidc, "push_archive") as cli:
            self.process("submit")
            cli.assert_not_called()
        self.assertEqual(self.sent, ["POST", "PATCH"])
        self.assertIsNone(stable.oidc.request_budget.get())
        for name in ("first.remote1", "first.remote2", "second.remote1", "second.remote2",
                     "final.first", "final.current", "final.draft", "final.clock"):
            self.assertTrue(any(phase == name and actual < seconds for phase, seconds, actual in events))
        self.assertEqual(len([x for x in events if x[0] == "final.draft"]), 3)
        self.assertEqual(len([x for x in events if x[1] == 15]), 32)
        self.publish("revoke")
        self.assertTrue(recovery.registered().revoked)
        self.assertEqual(self.case.ledger().verified_prefix(), 9)
        self.reboot(9)
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST", "PATCH"])

    def test_before_with_symlinked_temporary_parent(self):
        # macOS 的系统临时目录可能经 /var 指向 /private/var。
        parent = self.root / "scratch"
        parent.mkdir()
        alias = self.root / "temporary"
        alias.symlink_to(parent, target_is_directory=True)
        with patch.object(tempfile, "tempdir", str(alias)):
            self.before()
        self.assertEqual(self.sent, [])
        self.assertEqual(list(parent.iterdir()), [])

    def test_budget_drift_before_consume(self):
        self.approve()
        old = self.path.read_bytes()
        path = self.directory / "measurement.json"
        raw = path.read_bytes()
        requests = self.connection.request.call_count
        path.write_bytes(raw + b" ")
        self.process("submit", 1)
        path.unlink()
        self.process("submit", 1)
        self.assertEqual(self.path.read_bytes(), old)
        self.assertEqual(requests, self.connection.request.call_count)
        self.assertFalse(self.used("submit").exists())
        self.assertFalse((self.work.parent / "unsent-10.json").exists())
        self.assertEqual(self.sent, [])

    def test_last_hosted_margin_short_at_first_clock(self):
        self.approve()
        old = self.path.read_bytes()
        # 剩余 240 秒能容纳原来的 68 + 150，但不能再容纳派发至第二次托管复核的 80 秒。
        self.now = probe.at(260)
        with patch.object(stable.oidc, "push_archive") as cli:
            self.process("submit", 1)
            cli.assert_not_called()
        self.assertEqual(old, self.path.read_bytes())
        self.assertFalse((self.work.parent / "unsent-10.json").exists())
        self.assertEqual(self.sent, [])
        self.assert_spent("submit", lambda: self.process("submit", 1))

    def test_queue_regression_during_recheck(self):
        self.approve()
        original = self.get
        observed = []

        def regress(endpoint, **kwargs):
            result = original(endpoint, **kwargs)
            if self.new and endpoint.startswith("actions/workflows/21/runs"):
                observed.append(endpoint)
                if len(observed) == 2:
                    result["workflow_runs"][-1] = self.new | dict(status="queued")
            return result

        with patch.object(stable.oidc, "github", side_effect=regress):
            self.process("submit", 1)
        self.assertEqual(len(observed), 2)
        self.assertEqual(self.sent, ["POST"])
        self.assertFalse((self.directory / "permit.json").exists())
        self.assertFalse(self.case.ledger().records[-1]["permitAttempted"])

    def test_timeout_before_intent_never_writes(self):
        self.approve()
        old = self.path.read_bytes()
        now = 0
        check = recovery.Review.check

        def slow(ctx, *args, **kwargs):
            nonlocal now
            result = check(ctx, *args, **kwargs)
            if stable.oidc.request_budget.get().active == "row":
                now += 4_000_000_000
            return result

        with patch.object(recovery.Review, "check", slow), \
                patch.object(recovery.time, "monotonic_ns", side_effect=lambda: now):
            self.process("submit", 1)
        self.assertEqual(old, self.path.read_bytes())
        self.assertFalse((self.work.parent / "unsent-10.json").exists())
        self.assert_spent("submit", lambda: self.process("submit", 1))
        self.assertEqual(self.sent, [])

    def test_late_post_preserves_returned_id(self):
        self.approve()
        now = 0

        def slow(*args):
            nonlocal now
            result = self.write(*args)
            now += 4_000_000_000
            return result

        with patch.object(stable, "github_write", slow), \
                patch.object(recovery.time, "monotonic_ns", side_effect=lambda: now):
            self.process("submit", 1)
        self.assertEqual(stable.load(self.directory / "dispatched.json")["runId"], "912")
        self.assertFalse((self.directory / "permit.json").exists())
        self.assertFalse(self.case.ledger().records[-1]["permitAttempted"])
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST"])

    def test_timeout_after_permit_never_patches(self):
        self.approve()
        now = 0

        def slow(endpoint, **kwargs):
            nonlocal now
            result = self.get(endpoint, **kwargs)
            if stable.oidc.request_budget.get().active == "final.current":
                now += 4_000_000_000
            return result

        with patch.object(stable.oidc, "github", slow), \
                patch.object(recovery.time, "monotonic_ns", side_effect=lambda: now):
            self.process("submit", 1)
        self.assertEqual(stable.load(self.directory / "permit.json")["runId"], "912")
        self.assertTrue(self.case.ledger().records[-1]["permitAttempted"])
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST"])

    def test_wait_rejects_new_generation(self):
        self.approve()
        self.process("submit")
        self.complete()
        self.reconcile(2)
        calls = []

        def shift(_delay):
            calls.append((stable.oidc.github.call_count, self.connection.request.call_count))
            self.pins["acceptance"] = "9"*64
            self.publish("acceptance")

        with patch.object(verify.time, "sleep", side_effect=shift):
            self.wait(1)
        self.assertEqual(calls, [(stable.oidc.github.call_count, self.connection.request.call_count)])
        self.assertEqual(self.sent, ["POST", "PATCH"])

    def test_submit(self):
        self.assertFalse(self.process("review")["actionsAllowed"])
        self.approve()
        self.process("submit")
        self.assertEqual(self.sent, ["POST", "PATCH"])
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST", "PATCH"])
        self.assertEqual(self.case.ledger().verified_prefix(), 9)
        for change in ("permit", "run"):
            data = stable.load(self.path)
            if change == "permit":
                data["records"][-1]["permitAttempted"] = False
            else:
                data["records"][-1]["binding"]["runId"] = "999"
            with self.subTest(change=change):
                stable.write_durable_json(self.path, data)
                with self.assertRaises(VerificationError):
                    self.case.ledger()

    def complete(self, *, success=True):
        self.now = probe.at(50)
        self.new.update(status="completed", conclusion="success" if success else "failure", updated_at=self.now)
        self.b = stable.load(self.path)["records"][-1]["binding"] | dict(runId="912")
        steps = []
        for i, name in enumerate(stable.PUSH_STEPS + [stable.ISSUE_PUSH]):
            state = "success" if i < 3 or i == 7 else "skipped"
            if not success and i >= 2:
                state = "failure" if i == 2 else "skipped"
            steps.append(dict(name=name, status="completed", conclusion=state, started_at=probe.at(46),
                              completed_at=probe.at(48)))
        self.jobs = dict(total_count=3, jobs=[dict(id=221+i, name=name, status="completed", run_id=912,
            run_attempt=1, head_sha=probe.HEAD, conclusion="skipped" if i else self.new["conclusion"],
            steps=[] if i else steps) for i, name in enumerate((stable.MODE, stable.login.MODE, stable.oidc.JOB))])
        self.upload = issuer.identity(self.b, "upload") | dict(startedAt=probe.at(46), completedAt=probe.at(47),
                                                               expires="2026-01-03T01:01:00.0000000Z")

    def reconcile(self, code):
        self.decision("reconcile", 50, ledgerSha256=sha256(self.path), intent=self.b["intent"])
        self.case.invoke("reconcile", "--archive", hosted.FILE, cli=stable.main, code=code)

    def verified(self):
        item = self.release.item(hosted.FILE)
        name = self.b["packageId"]
        data = self.u.base.sample.downloads(None, {"subject": self.b}, {})[name + ".0.2.0"]
        return dict(status="verified", packageId=name, version=item["version"], manifestSha256=stable.MANIFEST_SHA,
                    main=dict(downloadSha256="b"*64), symbols=data)

    def wait(self, code=0):
        path = self.directory / "binding.json"
        path.write_bytes(stable.encoded(self.b))
        self.decision("wait", 50, ledgerSha256=sha256(self.path), intent=self.b["intent"], seconds=60, rounds=2)
        self.invoke_wait(code)

    def invoke_wait(self, code):
        path = self.directory / "binding.json"
        self.case.invoke("wait", "--ledger-sha256", sha256(self.path), "--binding", path, "--binding-sha256",
                         sha256(path), "--seconds", "60", "--rounds", "2", cli=verify.main, code=code)

    def report(self):
        # 用实际报告读者处理新查账行。只合成匿名下载与日志，绝不增补账本或重写回执。
        sample = self.u.base.sample
        b = self.b
        sample.b = b
        sample.upload_files()
        sample.start = sample.start.replace(stable.oidc.PUSH_STEP, stable.ISSUE_PUSH).replace(
            "2026-01-01T00:00:00Z", probe.at(48))
        sample.cli["requests"] = [dict(phase="symbol-push", status=s) for s in (429, 201)]
        symbol = sample.args.symbol
        symbol.mkdir()
        public = symbol / "public"
        public.mkdir()

        def run(data, jobs):
            url = f"https://github.com/{stable.oidc.REPO}/actions/runs/{data['id']}"
            rows = []
            for job in jobs["jobs"]:
                steps = [dict(name=s["name"], status=s["status"], conclusion=s["conclusion"],
                              startedAt=s.get("started_at", data["created_at"]),
                              completedAt=s.get("completed_at", data["updated_at"])) for s in job["steps"]]
                rows.append(dict(name=job["name"], databaseId=job["id"], status=job["status"], steps=steps,
                                 conclusion=job["conclusion"], url=url + "/job/" + str(job["id"])))
            return dict(url=url, jobs=rows, status="completed", conclusion="success", createdAt=data["created_at"],
                        updatedAt=data["updated_at"], headSha=probe.HEAD, event="workflow_dispatch", headBranch="main",
                        attempt=1, displayTitle=data["display_title"])

        for name, value in (("run", run(self.new, self.jobs)), ("login", run(self.f.login["current"],
                self.f.login["jobs"])), ("binding", b), ("public/observation", dict(files=[], draft=None,
                binding=verify.report.target(self.release, b)))):
            (symbol / (name + ".json")).write_bytes(stable.encoded(value))
        (symbol / "snapshot.json").write_bytes(self.path.read_bytes())
        (symbol / "approval.json").write_bytes((self.directory / "approval.json").read_bytes())
        (symbol / "cli.txt").write_bytes(sample.line())
        key = b["packageId"] + ".0.2.0"
        (public / key).mkdir()
        (public / key / "symbol-service.json").write_bytes(stable.encoded([dict(httpStatus=200)]))
        folder = public / "inspection" / key
        folder.mkdir(parents=True)
        doc = dict(document="test.cs", url="https://raw.githubusercontent.com/demo/src", sha256=digest(b"src"))
        (folder / "source.log").write_bytes(stable.encoded(dict(
            documents=[dict(name=doc["document"], generated=False, hash=doc["sha256"])],
            sourceLink=dict(documents={doc["document"]: doc["url"]}))))
        sources = symbol / "sources"
        sources.mkdir()
        (sources / "remote.json").write_bytes(stable.encoded([doc | dict(evidence="document-00.cs", http=200)]))
        (sources / "document-00.cs").write_bytes(b"src")
        options = ["--ledger-sha256", sha256(self.path), "--sources-root", sources]
        for name, file in (("run", "run.json"), ("binding", "binding.json"), ("login", "login.json"),
                           ("public", "public/observation.json"), ("remote", "sources/remote.json"), ("cli", "cli.txt")):
            options.extend(["--" + name, public if name == "public" else symbol / file,
                            "--" + name + "-sha256", sha256(symbol / file)])
        result = self.case.invoke("report", *options, cli=verify.main)
        (symbol / "report.json").write_text(result)
        self.assertEqual(json.loads(result)["upload"]["targetRequests"], 2)
        return symbol

    def close(self, symbol):
        self.now = probe.at(3700)
        args = ["issuer", "--binding", str(symbol / "binding.json"), "--binding-sha256", sha256(symbol / "binding.json")]
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(verify.main(args), 0, self.case.error.getvalue())
        (symbol / "issuer.json").write_text(output.getvalue())
        (symbol / "scope.txt").write_text("已核范围")
        self.u.base.sample.pin_close(symbol, dict(intent=self.b["intent"], reportSha256=sha256(symbol / "report.json"),
            consumptionSha256=self.u.base.sample.args.receipt_sha256, approvalSha256=self.pins["approval"],
            authorized=True, outsideWrites=0, historyUnchanged=True, applicable=True, scopeSha256=sha256(symbol / "scope.txt"),
            issuerSha256=sha256(symbol / "issuer.json"), rule=issuer.RULE))
        row = dict(report=symbol.name, reportSha256=sha256(symbol / "report.json"), missingDisposition=None,
                   closeSha256=sha256(symbol / "close.json"))
        book = self.case.ledger()
        idx = dict(schemaVersion=3, ledgerSha256=book.ledger_sha, pairLedgerSha256=book.pair.ledger_sha,
                   indexSha256=self.reg.index, approvalSha256=self.pins["approval"], readerSha256=self.reader,
                   items={"10": row})
        self.pins["acceptance"] = self.file("acceptance", idx)["sha256"]
        self.publish("acceptance")
        args = ["--acceptance", str(self.directory / "acceptance.json"), "--acceptance-sha256", self.pins["acceptance"],
                "--ledger-sha256", book.ledger_sha, "--pair-ledger-sha256", book.pair.ledger_sha,
                "--evidence-root", str(self.root), "--work", str(self.work)]
        for live in (False, True):
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(gate.main(args + (["--verify-issuer"] if live else [])), 0 if live else 2,
                                 self.case.error.getvalue())
            data = json.loads(output.getvalue())
            self.assertIs(data["complete"], live)
            self.assertIsNone(data["reviewCandidate"])
            self.assertFalse(data["actionsAllowed"])
            self.assertEqual(data["items"]["10"]["reusedConsumption"], self.u.base.sample.args.receipt_sha256)
        return args

    def test_wait_report_close(self):
        self.approve()
        self.process("submit")
        self.complete()
        self.reconcile(2)
        self.assertEqual(self.case.ledger().records[-1]["status"], "pending")
        self.targets = [stable.load(self.u.gate / "target/receipt.json"), self.verified()]
        with patch.object(verify.time, "sleep") as sleep:
            self.wait()
            sleep.assert_called_once()
        self.assertEqual(self.targets, [])
        self.assertEqual(self.case.ledger().verified_prefix(), 10)
        self.reboot(10, self.close(self.report()))
        self.assertEqual(self.sent, ["POST", "PATCH"])

    def reboot(self, prefix, acceptance=None, *, retry=False):
        # 新解释器只读同一原址，独立替换核准来源和外部系统，不传递任何已加载账本。
        pin = self.reg.probe
        data = dict(prefix=prefix, acceptance=acceptance, retry=retry, root=str(self.root), inventory=str(stable.INDEX),
            registration=self.reg.anchor.sha256, index=self.reg.index, pins=self.pins,
            probe=[pin.hosted_sha256, pin.evidence_sha256, pin.scope, pin.probe_run, pin.probe_job],
            exception=recovery.continuation.APPROVAL, pair=verify.release_pair.PREFIX_SHA,
            new=self.new, label=self.label, jobs=getattr(self, "jobs", None),
            event=self.event, upload=getattr(self, "upload", None), now=self.now)
        cmd = [sys.executable, "-ESB", "-c", "import test_106_recover as t; t.replay()"]
        with self.spawn(cmd, cwd=Path(__file__).parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, env=dict(TMPDIR=str(self.root))) as child:
            out, err = child.communicate(stable.encoded(data), timeout=45)
            self.assertEqual(child.returncode, 0, err.decode())
            self.assertEqual(out.decode().strip(), "复读通过")

    def test_registration_precedes_dispatch_and_halts_on_drift(self):
        self.approve()
        save = stable.Ledger.save

        def drift(book):
            save(book)
            self.git.workflow[probe.HEAD] = "0"*40

        with patch.object(stable.Ledger, "save", drift):
            self.process("submit", 1)
        self.assertFalse(self.sent)
        self.assertNotIn("runId", self.case.ledger().records[-1]["binding"])

    def test_abort_after_registration(self):
        self.approve()
        save = stable.Ledger.save

        def interrupt(book):
            save(book)
            raise KeyboardInterrupt

        with patch.object(stable.Ledger, "save", interrupt), self.assertRaises(KeyboardInterrupt):
            self.process("submit")
        self.reboot(9)
        self.assertNotIn("runId", self.case.ledger().records[-1]["binding"])
        self.process("submit", 1)
        self.assertEqual(self.sent, [])

    def test_response_lost_only_reconcile_new_intent(self):
        self.approve()

        def lost(*args):
            self.write(*args)
            raise TimeoutError

        with patch.object(stable, "github_write", lost):
            self.process("submit", 1)
        self.complete(success=False)
        self.reboot(9)
        self.reconcile(2)
        row = self.case.ledger().records[-1]
        self.assertEqual(row["binding"]["runId"], "912")
        self.assertFalse(row["permitAttempted"])
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST"])

    def test_no_approval_or_self_report(self):
        old = self.path.read_bytes()
        with patch.object(recovery, "registered", return_value=None):
            for command in ("review", "before", "after", "submit"):
                self.process(command, 1)
        self.process("submit", 1)
        for key in ("joint", "channels", "rights", "inspect"):
            file = self.directory / (key + ".json")
            raw = file.read_bytes()
            file.write_bytes(raw + b" ")
            self.process("before", 1)
            file.write_bytes(raw)
        self.assertFalse((self.directory / "before.json").exists())
        self.assertFalse(list(self.directory.glob("used-*")))
        self.connection.request.assert_not_called()
        self.assertEqual(self.path.read_bytes(), old)
        self.assertFalse(self.sent)

    def test_unlocked_drift_during_post_never_overwrites(self):
        self.approve()
        changed = []

        def drift(*args):
            response = self.write(*args)
            changed.append(self.path.read_bytes() + b" ")
            self.path.write_bytes(changed[0])
            return response

        with patch.object(stable, "github_write", drift):
            self.process("submit", 1)
        self.assertEqual(self.sent, ["POST"])
        self.assertEqual(self.path.read_bytes(), changed[0])

    def test_interrupted_receipt_retains_uncommitted_evidence(self):
        self.approve()
        self.process("submit")
        self.complete()
        old = self.path.read_bytes()

        def stop(path, record):
            self.assertEqual(path.name, "result.json")
            raise KeyboardInterrupt

        with patch.object(stable, "write_durable_json", stop), self.assertRaises(KeyboardInterrupt):
            self.reconcile(2)
        self.assertEqual(self.path.read_bytes(), old)
        self.assertEqual(len(list(self.root.glob("readback-*"))), 1)
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST", "PATCH"])

    def test_lock_revocation_and_drift(self):
        self.approve()
        old = self.path.read_bytes()
        with recovery.existing.locked(self.work):
            self.process("submit", 1)
        with patch.object(recovery, "registered", return_value=replace(self.reg, revoked=True)):
            self.process("submit", 1)
        for path in (self.directory / "approval.json", self.directory / "before.json",
                     self.case.folder / "ledger.json", self.u.folder / "receipt.json"):
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            self.process("submit", 1)
            path.write_bytes(raw)
        self.assertFalse(self.used("submit").exists())
        self.assertEqual(self.path.read_bytes(), old)
        self.assertEqual(self.sent, [])

    def used(self, action):
        return self.directory / ("used-" + self.pins[action])

    def assert_spent(self, name, retry):
        def snapshot():
            return {p: sha256(p) for folder in (self.directory, self.work)
                    for p in folder.rglob("*") if p.is_file()}

        before = snapshot()
        start = len(self.case.error.getvalue())
        requests = self.connection.request.call_count
        with patch.object(preflight, "command") as gh, patch.object(stable.oidc, "github") as api, \
                patch.object(subprocess, "run") as log, patch.object(stable.Release, "readback") as read:
            retry()
            for method in (gh, api, log, read):
                method.assert_not_called()
        self.assertEqual(self.connection.request.call_count, requests)
        self.assertEqual(before, snapshot())
        self.assertIn("阶段许可已用", self.case.error.getvalue()[start:])
        self.assertEqual(sha256(self.used(name)), self.pins[name])

    def test_local_refusal_before_clock(self):
        with patch.object(recovery, "registered", return_value=replace(self.reg, revoked=True)):
            self.process("before", 1)
        for offset in (-1, 500):
            self.now = probe.at(offset)
            self.process("before", 1)
        self.connection.request.assert_not_called()
        self.assertFalse(self.used("inspect").exists())

    def test_independent_time_still_required(self):
        self.now = probe.at(499)
        self.response.getheader.side_effect = ["0", format_datetime(utc(probe.at(500)), usegmt=True)]
        self.process("before", 1)
        self.connection.request.assert_called_once()
        preflight.command.assert_not_called()
        self.assert_spent("inspect", lambda: self.process("before", 1))

    def test_revoked_before_nested_clock(self):
        def revoke(_release, _binding):
            self.publish("revoke")

        with patch.object(issuer, "source", side_effect=revoke) as source:
            self.process("before", 1)
            self.connection.request.assert_called_once()
            source.assert_called_once()
        self.assertFalse((self.directory / "before.json").exists())

    def test_independent_time_rollback(self):
        self.now = probe.at(5)
        self.response.getheader.side_effect = [
            value for t in (5, 4) for value in ("0", format_datetime(utc(probe.at(t)), usegmt=True))]
        self.process("before", 1)
        self.assertIn("可信时钟回退", self.case.error.getvalue())
        self.assertFalse((self.directory / "before.json").exists())

    def clock_timeout(self, action, run, retry):
        old = self.path.read_bytes()
        self.connection.request.reset_mock()

        def timeout(method, path, **_kwargs):
            self.assertEqual((method, path), ("GET", "/rate_limit"))
            self.assertTrue(self.used(action).is_file())
            self.assertEqual(sha256(self.used(action)), self.pins[action])
            raise TimeoutError

        self.connection.request.side_effect = timeout
        with patch.object(preflight, "command") as gh, patch.object(stable.oidc, "github") as api:
            run()
            self.connection.request.assert_called_once()
            gh.assert_not_called()
            api.assert_not_called()
        self.connection.request.side_effect = None
        self.assert_spent(action, retry)
        self.assertEqual(self.path.read_bytes(), old)

    def test_before_clock_timeout(self):
        self.clock_timeout("inspect", lambda: self.process("before", 1), lambda: self.process("before", 1))

    def test_after_clock_timeout(self):
        self.before()
        self.login()
        self.clock_timeout("inspect-after", lambda: self.process("after", 1), lambda: self.process("after", 1))

    def test_submit_clock_timeout(self):
        self.approve()
        self.clock_timeout("submit", lambda: self.process("submit", 1), lambda: self.process("submit", 1))
        self.assertFalse((self.work.parent / "unsent-10.json").exists())

    def test_reconcile_clock_timeout(self):
        self.approve()
        self.process("submit")
        self.complete()
        self.clock_timeout("reconcile", lambda: self.reconcile(1), self.retry_reconcile)

    def test_wait_clock_timeout(self):
        self.approve()
        self.process("submit")
        self.complete()
        self.reconcile(2)
        self.clock_timeout("wait", lambda: self.wait(1), lambda: self.invoke_wait(1))

    def test_concurrent_before_then_interrupted(self):
        self.process("review")
        self.connection.request.assert_not_called()
        self.assertFalse(self.used("inspect").exists())
        with patch.object(preflight, "checkout", side_effect=VerificationError("本地检出漂移")):
            self.process("before", 1)
        self.assertFalse(self.used("inspect").exists())

        def interrupt(*_args):
            self.assert_spent("inspect", lambda: self.process("before", 1))
            raise KeyboardInterrupt

        with patch.object(preflight, "command", side_effect=interrupt) as first, self.assertRaises(KeyboardInterrupt):
            self.process("before")
        self.assertEqual(first.call_count, 1)
        self.assert_spent("inspect", lambda: self.process("before", 1))
        self.assertFalse((self.directory / "before.json").exists())

    def submit_drift(self):
        old = self.path.read_bytes()
        with patch.object(preflight, "command", side_effect=self.command) as calls:
            self.process("submit", 1)
            self.assertGreater(calls.call_count, 0)
        self.assert_spent("submit", lambda: self.process("submit", 1))
        self.assertEqual(self.path.read_bytes(), old)
        self.assertFalse((self.work.parent / "unsent-10.json").exists())
        self.assertEqual(self.sent, [])

    def test_submit_link_drift(self):
        self.approve()
        with patch.dict(self.git.links[probe.HEAD], aspnetboilerplate="0"*40):
            self.submit_drift()

    def test_submit_workflow_drift(self):
        self.approve()
        with patch.dict(self.git.workflow, {probe.HEAD: "0"*40}):
            self.submit_drift()

    def test_submit_label_drift(self):
        self.approve()
        self.label = "其他标记"
        self.submit_drift()

    def test_submit_before_first_request(self):
        self.approve()

        def timeout(*_args):
            self.assertEqual(sha256(self.used("submit")), self.pins["submit"])
            raise TimeoutError

        with patch.object(preflight, "command", side_effect=timeout) as request:
            self.process("submit", 1)
            request.assert_called_once()
        self.assert_spent("submit", lambda: self.process("submit", 1))
        self.assertFalse((self.work.parent / "unsent-10.json").exists())
        # 未登记新意向，也不能从可写目录重签同名许可。
        grant = stable.load(self.directory / "submit.json")
        grant["approvedAt"] = self.now
        self.pins["submit"] = self.file("submit", grant)["sha256"]
        self.process("submit", 1)
        self.assertEqual(self.sent, [])

    def test_revoked_after_run_id(self):
        self.approve()
        calls = []

        def revoke(*args):
            value = self.write(*args)
            calls.append(self.connection.request.call_count)
            self.publish("revoke")
            return value

        with patch.object(stable, "github_write", revoke):
            self.process("submit", 1)
        self.assertEqual(calls, [self.connection.request.call_count])
        row = self.case.ledger().records[-1]
        self.assertEqual(row["binding"]["runId"], "912")
        self.assertFalse(row["permitAttempted"])
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST"])

    def log_failure(self, error):
        self.before()
        self.login()
        def inspect(*args):
            self.assertEqual(sha256(self.used("inspect-after")), self.pins["inspect-after"])
            return self.command(*args)

        with patch.object(preflight, "command", side_effect=inspect), patch.object(subprocess, "run", side_effect=[error]) as pipe:
            self.process("after", 1)
            self.assertEqual(pipe.call_count, 1)
            self.assertNotIn("private", self.case.error.getvalue())
        self.assert_spent("inspect-after", lambda: self.process("after", 1))
        for name in ("after.json", "approval.json"):
            self.assertFalse((self.directory / name).exists())

    def test_log_failure_once(self):
        self.log_failure(subprocess.CompletedProcess([], 1, stdout=b"private"))

    def test_log_timeout_once(self):
        self.log_failure(subprocess.TimeoutExpired(["模拟"], 1, output=b"private"))

    def test_wait_interrupted_once(self):
        self.approve()
        self.process("submit")
        self.complete()
        self.reconcile(2)
        old = self.path.read_bytes()

        def interrupt(*_args):
            self.assertEqual(sha256(self.used("wait")), self.pins["wait"])
            raise KeyboardInterrupt

        with patch.object(stable.oidc, "github", side_effect=interrupt) as api:
            self.wait(130)
            api.assert_called_once()
        self.assert_spent("wait", lambda: self.invoke_wait(1))
        self.assertEqual(self.path.read_bytes(), old)

    def test_wait_revoked_between_rounds(self):
        self.approve()
        self.process("submit")
        self.complete()
        self.reconcile(2)
        calls = []

        def revoke(_delay):
            calls.append((stable.oidc.github.call_count, self.connection.request.call_count))
            self.publish("revoke")

        with patch.object(verify.time, "sleep", side_effect=revoke):
            self.wait(1)
        self.assertEqual(calls, [(stable.oidc.github.call_count, self.connection.request.call_count)])
        self.assertEqual(self.case.ledger().records[-1]["status"], "pending")

    def test_permit_checkpoint(self):
        self.approve()
        save = stable.Ledger.save

        def cancelled(book):
            save(book)
            if book.records[-1]["permitAttempted"]:
                raise KeyboardInterrupt

        with patch.object(stable.Ledger, "save", cancelled), self.assertRaises(KeyboardInterrupt):
            self.process("submit")
        self.assertTrue(self.case.ledger().records[-1]["permitAttempted"])
        self.assertEqual(self.sent, ["POST"])
        self.complete()
        self.reconcile(1)
        self.assertEqual(self.case.ledger().records[-1]["status"], "intent")

    def retry_reconcile(self):
        self.case.invoke("reconcile", "--archive", hosted.FILE, cli=stable.main, code=1)

    def test_legacy_upload_conflict_spent_on_restart(self):
        self.approve()
        self.process("submit")
        self.complete()
        old = self.path.read_bytes()
        def inspect(*args, **kwargs):
            self.assertEqual(sha256(self.used("reconcile")), self.pins["reconcile"])
            return self.get(*args, **kwargs)

        with patch.dict(self.jobs["jobs"][0]["steps"][-2], conclusion="success"), \
                patch.object(stable.oidc, "github", side_effect=inspect) as api:
            self.reconcile(1)
            self.assertIn("actions/runs/912/attempts/1/jobs", [call.args[0] for call in api.call_args_list])
        self.assert_spent("reconcile", self.retry_reconcile)
        self.assertEqual(self.path.read_bytes(), old)
        self.reboot(9, retry=True)

    def test_patch_lost_and_receipt_cut(self):
        self.approve()

        def uncertain(*args):
            result = self.write(*args)
            if args[1] == "PATCH":
                raise TimeoutError
            return result

        with patch.object(stable, "github_write", uncertain):
            self.process("submit", 1)
        self.complete()
        self.targets = [self.verified()]
        with patch.object(stable.Ledger, "save", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.reconcile(0)
        row = self.case.ledger().records[-1]
        self.assertEqual(row["status"], "intent")
        self.assertEqual(len(list((self.work / row["receipt"]).iterdir())), 1)
        self.reboot(9)
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST", "PATCH"])

    def test_known_occupancy_and_second_channel(self):
        self.case.archive.get.side_effect = lambda url: (dict(url=url, effectiveUrl=url, httpStatus=200), b"taken")
        self.process("before", 1)
        self.assertFalse((self.directory / "before.json").exists())
        channels = stable.load(self.directory / "channels.json")
        channels["checks"]["operators"]["unresolved"] = 1
        index = stable.load(self.directory / "index.json")
        index["evidence"]["channels"] = self.file("channels", channels)
        self.reg = replace(self.reg, index=self.file("index", index)["sha256"])
        self.process("review", 1)

    def test_no_old_or_following_path(self):
        before = self.case.ledger()
        with self.assertRaises(VerificationError):
            preflight.candidate(recovery.SimpleNamespace(work=self.work, sequence=10, login_run=None), {})
        with self.assertRaises(VerificationError):
            before.plan(self.u.binding, None)
        with self.assertRaises(VerificationError):
            self.u.base.result()
        self.approve()
        self.process("submit")
        book = self.case.ledger()
        self.assertEqual(book.records[-1]["unsent"]["prior"], self.u.row)
        self.assertEqual(stable.load(self.u.folder / "result.json")["accepted"], False)
        for seq in (10, 11, 12, 13, 14):
            for proof in (None, "1"*64):
                with self.assertRaises(VerificationError):
                    book.plan(self.u.binding | dict(fileName=self.case.names[seq-1]), proof)
        with self.assertRaises(VerificationError):
            self.u.base.result()
        self.path.write_bytes(self.u.inputs["snapshot"])
        with self.assertRaises(VerificationError):
            self.case.ledger()
        self.process("submit", 1)
        self.assertEqual(self.sent, ["POST", "PATCH"])


    def runner(self, cut):
        self.approve()
        self.process("submit")
        binding = self.case.ledger().records[-1]["binding"]
        path = self.root / "event.json"
        path.write_bytes(stable.encoded(dict(inputs=stable.hosted.event_inputs(binding) | dict(mode=stable.MODE))))
        env = dict(GITHUB_REPOSITORY=stable.oidc.REPO, GITHUB_REF="refs/heads/main", GITHUB_RUN_ATTEMPT="1",
            GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_JOB=stable.MODE, GITHUB_RUN_ID=binding["runId"],
            GITHUB_EVENT_PATH=str(path), GITHUB_WORKFLOW_REF=f"{stable.oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main",
            GITHUB_SHA=probe.HEAD, GITHUB_WORKFLOW_SHA=probe.HEAD, RUNNER_TEMP=str(self.root))
        starts = []

        def download(folder, name, *_):
            (folder / name).write_bytes(self.u.inputs["symbols"])

        def cli(cmd, **kwargs):
            if cmd[0] == "gh":
                return self.log(cmd)
            if cmd == ["dotnet", "--version"]:
                return subprocess.CompletedProcess(cmd, 0, stdout=stable.oidc.SDK)
            self.assertEqual(cmd[:3], ["dotnet", "nuget", "push"])
            self.assertEqual(kwargs["env"]["NUGET_SYMBOL_API_KEY"], "offline")
            starts.append(cmd)
            if cut == "cli":
                raise KeyboardInterrupt
            url = "https://www.nuget.org/api/v2/symbolpackage"
            return subprocess.CompletedProcess(cmd, 0, stdout=f"PUT {url}\n201 {url} 1ms\n")

        def exchange():
            if cut == "exchange":
                raise KeyboardInterrupt
            return "offline", "2026-01-03T01:01:00.0000000Z"

        with patch.dict(os.environ, env), patch.object(issuer, "now", return_value=utc(probe.at(45))), \
                patch.object(stable.oidc, "download_asset", download), patch.object(stable.oidc, "push_archive", self.push), \
                patch.object(subprocess, "check_output", return_value=probe.HEAD), patch.object(subprocess, "run", cli), \
                patch.object(issuer, "exchange", side_effect=exchange) as issue, redirect_stdout(StringIO()) as output:
            self.assertEqual(stable.main(["prepare"]), 0, self.case.error.getvalue())
            if cut:
                with self.assertRaises(KeyboardInterrupt):
                    issuer.hosted()
            else:
                self.assertEqual(issuer.hosted(), 0, output.getvalue())
            self.assertEqual(issuer.hosted(), 1)
            issue.assert_called_once()
            self.assertEqual(len(starts), int(cut != "exchange"))
            self.assertNotIn("offline", output.getvalue())
            self.assertEqual(self.sent, ["POST", "PATCH"])

    def test_hosted_single_exchange_and_cli(self):
        self.runner(None)

    def test_hosted_exchange_interrupted(self):
        self.runner("exchange")

    def test_hosted_cli_interrupted(self):
        self.runner("cli")


class TimeoutTransportTests(unittest.TestCase):
    def test_seconds_reach_real_transport_boundaries(self):
        # 仅替代进程和 HTTP 传输。保留原 github、版本、SDK、独立校时与日志调用。
        now = utc("2026-01-03T00:00:00Z")
        timing = recovery.timing
        limits = registry_case.limits()
        ns = 0
        self.enterContext(patch.object(timing.time, "monotonic_ns", side_effect=lambda: ns))
        window = timing.Window(timing._limits(limits, registry_case.measurements()), limits, {},
                               now, now + timedelta(minutes=5))
        token = stable.oidc.request_budget.set(window)
        self.addCleanup(stable.oidc.request_budget.reset, token)
        with window.segment("initial.load"):
            ns = 250_000_000
            with patch.object(issuer, "now", return_value=now), patch.object(issuer, "HTTPSConnection") as https:
                response = https.return_value.getresponse.return_value.__enter__.return_value
                response.status = 200
                response.headers.get_all.return_value = ["Date"]
                response.getheader.side_effect = lambda k, d=None: format_datetime(now, usegmt=True) if k == "Date" else d
                window.observe(issuer.clock())
                self.assertEqual(https.call_args.kwargs["timeout"], 0.75)
            ns += 250_000_000
            with patch.object(subprocess, "run") as process:
                process.return_value.returncode = 0
                process.return_value.stdout = b"{}"
                self.assertEqual(stable.oidc.github("sample"), {})
                self.assertEqual(process.call_args.kwargs["timeout"], 0.5)
                self.assertEqual(stable.oidc.github("sample", timeout=0.1), {})
                self.assertEqual(process.call_args.kwargs["timeout"], 0.1)
                with patch.object(issuer, "log_options", return_value=()):
                    process.return_value.stdout = b'2026-01-03T00:00:00Z STABLE106_ISSUER {}'
                    issuer.job_line("201", issuer.PREFIX)
                    self.assertEqual(process.call_args.kwargs["timeout"], 0.5)
                with TemporaryDirectory() as work:
                    process.return_value.stdout = "ok"
                    sdk = stable.public.Dotnet(Path(work), limit=stable.oidc.limited)
                    sdk.run(["--version"], Path(work) / "check.txt")
                    self.assertEqual(process.call_args.kwargs["timeout"], 0.5)
            ns += 250_000_000
            with patch.object(subprocess, "check_output", return_value="ok") as command:
                preflight.command("git", "--version")
                self.assertEqual(command.call_args.kwargs["timeout"], 0.25)
                command.return_value = b"a" * 40 + b" blob 2\nok\n"
                unsent._blobs(["eng/verify.py"])
                self.assertEqual(command.call_args.kwargs["timeout"], 0.25)
            client = stable.public.OfficialNuGet(20, limit=stable.oidc.limited)
            with patch.object(client.public, "open") as request:
                request.return_value.geturl.return_value = "https://example.invalid/"
                client.get("https://example.invalid/")
                self.assertEqual(request.call_args.kwargs["timeout"], 0.25)


def replay():
    data = json.load(sys.stdin)
    root = Path(data["root"])
    case = RecoveryTests()
    try:
        case.setUp()
        stable.INDEX = Path(data["inventory"])
        stable.INDEX_SHA = sha256(stable.INDEX)
        recovery.continuation.APPROVAL = data["exception"]
        verify.release_pair.PREFIX_SHA = data["pair"]
        case.u.base.sample.release = stable.Release()
        case.reg = recovery.Registration(unsent.Anchor(root, root / "sample/registration.json", data["registration"]),
            root / "decisions", data["index"], data["pins"], hosted.HostedPin(root / "probe", *data["probe"]),
            revoked=False)
        case.enterContext(patch.object(recovery.registry, "_SLOT", root / "registration-slot"))
        case.work = root / "ledger"
        case.case.work = case.work
        case.case.release = stable.Release()
        case.logged = True
        for key in ("new", "jobs", "upload", "event", "now", "label"):
            setattr(case, key, data[key])
        book = case.case.ledger()
        case.assertEqual(book.verified_prefix(), data["prefix"])
        if data["retry"]:
            case.path, case.directory, case.pins = case.work / "ledger.json", case.reg.directory, data["pins"]
            case.assert_spent("reconcile", case.retry_reconcile)
        if data["acceptance"]:
            with redirect_stdout(StringIO()) as output:
                case.assertEqual(gate.main(data["acceptance"] + ["--verify-issuer"]), 0, case.case.error.getvalue())
            case.assertTrue(json.loads(output.getvalue())["complete"])
        print("复读通过")
    finally:
        case.doCleanups()
