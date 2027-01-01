"""隔离执行、原账本和分离续验演练。前置用受控合成输入，传输使用共享适配器。"""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_main_push as main
    import release_publish as publish
    import release_daily as daily
    import release_progress as progress
    from release_contract import Blocked, encode
    from release_mapping import _json, digest
    import test_release_progress as fixtures
finally:
    sys.path.pop(0)


class Crash(BaseException):
    pass


class Publishing(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.roots = {name: self.root / name for name in publish.ROOTS}
        for root in self.roots.values():
            root.mkdir()
        self.docs, self.archives = fixtures.sample()
        frozen = self.docs["manifest"]
        self.frozen = frozen
        self.state = self.root / frozen["batchId"]
        self.state.mkdir()
        self.path = self.state / daily.ledger_name(frozen)
        self.work_id = 0
        candidate = dict(schemaVersion=1, packages=[])
        for item, raw in zip(frozen["packages"], self.archives):
            path = ("feed/" if item["kind"] == "main" else "symbols/") + item["fileName"]
            candidate["packages"].append(dict(path=path))
            archive = self.roots["candidate"] / path
            archive.parent.mkdir()
            archive.write_bytes(raw)
        self.docs.update({role: dict(schemaVersion=1) for role in publish.REQUIRED - self.docs.keys()})
        self.docs.update(candidate=candidate, toolchain=frozen["toolchain"], source=dict(schemaVersion=1))
        checked = dict(main=digest(self.archives[0]), symbols=digest(self.archives[1]), dllSha256=digest(b"sample"))
        self.docs["evidence"] = dict(schemaVersion=1, manifestSha256=digest(encode(frozen)),
                                     checks=dict(packages={"Du.Abp": checked}))
        root = self.roots["evidence"]
        (root / "evidence").mkdir()
        (root / "evidence/preflight.json").write_bytes(encode(self.docs["evidence"]))
        (root / (frozen["batchId"] + "-manifest.json")).write_bytes(encode(frozen))
        (self.roots["candidate"] / "candidate.json").write_bytes(encode(candidate))
        tools = {}
        for name in daily.DAILY_TOOLS:
            raw = (Path(publish.__file__).parents[1] / name).read_bytes()
            tool = self.roots["source"] / name
            tool.parent.mkdir(exist_ok=True)
            tool.write_bytes(raw)
            tools[name] = digest(raw)
        approval, auth = fixtures.registration(frozen, fixtures.inputs(self.docs)[1], tools,
                                               "2026-01-01T00:00:00Z", "2026-12-31T00:00:00Z")
        self.docs.update(approval=approval, authorization=auth)
        self.enterContext(patch.object(daily, "now", return_value="2026-01-10T00:00:00Z"))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("不得联网")))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("不得启动上传进程")))
        self.enterContext(patch.object(publish, "local_proof", autospec=True))
        self.enterContext(patch.object(publish, "check_sources", autospec=True))
        self.enterContext(patch.object(publish, "check_tools", autospec=True))
        self.sdk = self.enterContext(patch.object(subprocess, "run", side_effect=self.version))
        self.requests = self.enterContext(patch.object(publish, "responses", wraps=publish.responses))

    def version(self, args, **kwargs):
        self.assertEqual(args, ["dotnet", "--version"])
        self.assertNotIn("NUGET_API_KEY", kwargs["env"])
        return subprocess.CompletedProcess(args, 0, daily.oidc.SDK)

    def work(self):
        self.work_id += 1
        return self.root / f"work-{self.work_id}"

    def run_batch(self):
        return publish.publish(*fixtures.inputs(self.docs), roots=self.roots, state=self.state, work=self.work())

    def view(self):
        docs = publish.subset(self.docs, progress.VIEW) | {"ledger": _json(self.path.read_bytes(), "ledger")}
        return progress.status(*fixtures.inputs(docs), roots={"ledger": self.state})

    def pending(self):
        with patch.object(publish, "indexed", return_value=False):
            result = self.run_batch()
        self.assertEqual(result["firstBlock"]["reason"], "PENDING_PUBLIC_INDEX", result["blockers"])
        self.assertEqual(result["acceptance"]["numerator"], 1)
        self.assertEqual(self.requests.call_count, 1)
        self.assertEqual(self.run_batch()["events"], [])

    def verify(self):
        work = self.work()
        permit = self.docs["authorization"]
        read_only = permit | dict(action="verify", items=permit["items"][:1])
        before = {p: p.read_bytes() for p in self.state.rglob("*") if p.is_file()}
        result = publish.verify(*fixtures.inputs(self.docs | {"authorization": read_only}),
                                roots=self.roots | {"ledger": self.state}, scope="isolated", work=work)
        self.assertEqual(before, {p: p.read_bytes() for p in self.state.rglob("*") if p.is_file()})
        self.docs["continuation"] = result["continuation"]
        self.roots["continuation"] = work
        return work

    def test_joint_approval_distinct_archives_no_reentry(self):
        result = self.run_batch()
        self.assertFalse(result["blocked"], result["blockers"])
        self.assertEqual(result["simulatedPrefix"], 2)
        self.assertIsNone(result["verifiedPrefix"])
        self.assertEqual([x.args[0] for x in self.requests.call_args_list], ["main", "symbols"])
        self.assertEqual(self.sdk.call_count, 2)
        for attempt in result["attempts"]:
            self.assertEqual([e["stage"] for e in attempt["events"]], [k for k in daily.STAGES if k != "pending"])
            self.assertEqual(attempt["facts"]["preflight"]["authorization"], self.docs["authorization"])
            self.assertEqual(attempt["facts"]["signature"]["repositorySignature"], "unchecked")
            self.assertTrue(attempt["facts"]["cliReceipt"]["started"])
        self.assertEqual(self.view()["simulatedPrefix"], 2)
        before = self.path.read_bytes()
        self.assertEqual(self.run_batch()["events"], [])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.requests.call_count, 2)

    def test_old_loop_finishes_then_dispatches_suffix(self):
        self.pending()
        self.verify()
        result = self.run_batch()
        self.assertEqual([(e["sequence"], e["stage"]) for e in result["events"]],
                         [(1, s) for s in daily.VERIFY] +
                         [(2, s) for s in daily.STAGES if s != "pending"])
        self.assertEqual([c.args[0] for c in self.requests.call_args_list], ["main", "symbols"])

    def test_delayed_verify_and_publish_append_only(self):
        self.pending()
        self.verify()
        result = self.run_batch()
        self.assertFalse(result["blocked"], result["blockers"])
        self.assertEqual([e["stage"] for e in result["events"] if e["sequence"] == 1], list(daily.VERIFY))
        self.assertEqual(self.run_batch()["events"], [])
        self.assertEqual(self.requests.call_count, 2)

    def test_continuation_pin_and_wrong_intent(self):
        self.pending()
        path = self.verify() / "continuation.json"
        proof = self.docs["continuation"]
        before = self.path.read_bytes()
        proof["intentId"] = "1" * 32
        self.assertTrue(self.run_batch()["blocked"])
        path.write_bytes(encode(proof))
        self.assertTrue(self.run_batch()["blocked"])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.requests.call_count, 1)

    def test_expired_after_verify(self):
        self.pending()
        self.verify()
        self.docs["authorization"]["validUntil"] = daily.now()
        self.assertEqual(self.run_batch()["events"], [])
        self.assertEqual(self.requests.call_count, 1)

    def test_suffix_requires_explicit_scope(self):
        self.docs["authorization"]["items"].pop()
        result = self.run_batch()
        self.assertEqual(result["simulatedPrefix"], 1)
        self.assertTrue(result["blocked"])
        self.assertEqual(self.requests.call_count, 1)
        self.docs["authorization"]["items"] = [daily.scope(self.frozen["packages"][1])]
        self.assertEqual(self.run_batch()["simulatedPrefix"], 2)
        self.assertEqual(self.requests.call_count, 2)

    def test_rejected_scope_and_tools(self):
        auth = self.docs["authorization"]
        for changes in (dict(items=auth["items"][::-1]), dict(action="verify"), dict(action="recover"),
                        dict(target="public"), dict(publisher="other"), dict(validUntil=daily.now()),
                        dict(executionCommit="c" * 40), dict(approvalSha256="0"*64)):
            self.docs["authorization"] = auth | changes
            self.assertTrue(self.run_batch()["blocked"])
            self.assertFalse(any(self.state.iterdir()))
        self.docs["authorization"] = auth
        (self.roots["source"] / "eng/release_progress.py").write_bytes(b"drift")
        self.assertTrue(self.run_batch()["blocked"])
        self.assertFalse(any(self.state.iterdir()))
        self.requests.assert_not_called()

    def test_conflict_stops_and_retains_cli_requests(self):
        self.requests.side_effect = lambda _: ([dict(phase="package-push", status=409),
                                                dict(phase="package-push", status=201)], 0)
        result = self.run_batch()
        self.assertEqual(result["firstBlock"]["reason"], "CONFLICT")
        self.assertIn("revoked", result["attempts"][0]["facts"])
        self.assertEqual(len(result["attempts"][0]["facts"]["cliReceipt"]["requests"]), 2)
        self.assertEqual(self.run_batch()["events"], [])
        self.assertEqual(self.requests.call_count, 1)

    def test_cli_failure_and_secret_not_saved(self):
        self.requests.side_effect = lambda _: ([dict(phase="package-push", status=201)], 1)
        marker = "ephemeral-value"
        with patch.object(publish.secrets, "token_hex", return_value=marker):
            result = self.run_batch()
        self.assertEqual(result["firstBlock"]["reason"], "BLOCKED")
        self.assertNotIn(marker, str(result))
        self.assertNotIn(marker.encode(), self.path.read_bytes())
        self.assertEqual(self.run_batch()["events"], [])
        self.assertEqual(self.requests.call_count, 1)

    def test_symbol_202_rejected(self):
        self.requests.side_effect = lambda kind: ([dict(phase=("symbol" if kind == "symbols" else "package")
                                                        + "-push", status=202)], 0)
        result = self.run_batch()
        self.assertEqual(result["simulatedPrefix"], 1)
        self.assertEqual(result["firstBlock"]["reason"], "CONFLICT")
        self.assertEqual(self.requests.call_count, 2)

    def test_concurrent_writer_and_orphan(self):
        with publish.exclusive(self.state), self.assertRaises(Blocked):
            self.run_batch()
        (self.state / "orphan").write_bytes(b"x")
        with self.assertRaises(Blocked):
            self.run_batch()
        self.requests.assert_not_called()

    def test_shared_adapter_sdk_drift(self):
        self.sdk.side_effect = lambda args, **kwargs: subprocess.CompletedProcess(args, 0, "0.0.0")
        result = self.run_batch()
        self.assertTrue(result["blocked"])
        self.assertIn("revoked", result["attempts"][0]["facts"])
        self.assertEqual(self.run_batch()["events"], [])
        self.requests.assert_not_called()

    def test_wrong_bytes_and_credential_release(self):
        def version(args, **kwargs):
            original = self.frozen["packages"][0]
            (self.roots["candidate"] / "feed" / original["fileName"]).write_bytes(b"drift")
            return self.version(args, **kwargs)
        self.sdk.side_effect = version
        result = self.run_batch()
        self.assertTrue(result["blocked"])
        self.assertIn("revoked", result["attempts"][0]["facts"])
        self.requests.assert_not_called()

    def test_before_and_after_resumption(self):
        self.pending()
        self.verify()
        original = publish.Ledger.record
        for stage in daily.VERIFY:
            for after in (False, True):
                def crash(ledger, item, intent, current, facts):
                    self.assertEqual(current, stage)
                    if after:
                        original(ledger, item, intent, current, facts)
                    raise Crash
                with patch.object(publish.Ledger, "record", crash), self.assertRaises(Crash):
                    self.run_batch()
                self.assertEqual(self.requests.call_count, 1)
        result = self.run_batch()
        self.assertEqual(result["simulatedPrefix"], 2)
        self.assertEqual(self.requests.call_count, 2)
        self.assertEqual([e["stage"] for e in result["attempts"][0]["events"]], list(daily.STAGES))

    def test_transport_interruption(self):
        self.requests.side_effect = Crash
        with self.assertRaises(Crash):
            self.run_batch()
        report = self.view()
        self.assertEqual(report["firstBlock"]["reason"], "UNKNOWN")
        self.assertIn("revoked", report["attempts"][0]["facts"])
        self.assertEqual(self.run_batch()["events"], [])
        self.assertEqual(self.requests.call_count, 1)

    def test_unknown_request_and_sdk_retry(self):
        self.requests.side_effect = lambda kind: (
            [dict(phase="package-push", status=503), dict(phase="package-push", status=202)]
            if kind == "main" else [dict(phase="symbol-push", status=None)], 0)
        result = self.run_batch()
        self.assertEqual(result["firstBlock"]["reason"], "UNKNOWN")
        self.assertEqual(result["simulatedPrefix"], 1)
        self.assertEqual(result["attempts"][0]["facts"]["cliReceipt"]["requests"][0]["status"], 503)
        self.assertEqual(self.run_batch()["events"], [])
        self.assertEqual(self.requests.call_count, 2)

    def test_no_publish_or_verify_with_public_route(self):
        with self.assertRaises(Blocked):
            publish.verify({}, {}, roots={}, work=self.work(), scope="public")
        self.docs["manifest"]["sourcePolicy"]["target"] = "public"
        with self.assertRaises(Blocked):
            self.run_batch()
        self.assertFalse(any(self.state.iterdir()))

    def test_registration_missing_after_accepted(self):
        self.pending()
        registration, = self.state.glob("*/registration.json")
        registration.rename(self.root / "old.json")
        with self.assertRaises(Blocked):
            self.run_batch()
        with self.assertRaises(Blocked):
            self.view()
        self.assertEqual(self.requests.call_count, 1)

    def test_pinned_raw_preflight_required(self):
        (self.roots["evidence"] / "evidence/preflight.json").write_bytes(b"{}")
        self.assertTrue(self.run_batch()["blocked"])
        self.assertFalse(any(self.state.iterdir()))

    def test_expiry_between_permit_and_start(self):
        def expire(args, **kwargs):
            daily.now.return_value = "2027-01-01T00:00:00Z"
            return self.version(args, **kwargs)

        self.sdk.side_effect = expire
        result = self.run_batch()
        self.assertTrue(result["blocked"])
        self.assertIn("revoked", result["attempts"][0]["facts"])
        self.assertEqual(self.run_batch()["events"], [])
        self.requests.assert_not_called()

    def test_truncated_ledger_and_unknown_write(self):
        self.pending()
        ledger = _json(self.path.read_bytes(), "ledger")
        ledger["events"].pop()
        self.path.write_bytes(encode(ledger))
        with self.assertRaises(Blocked):
            self.run_batch()
        self.assertEqual(self.requests.call_count, 1)

    def test_interrupted_after_target_accepts(self):
        original = publish.Ledger.record

        def interrupt(ledger, item, intent, stage, facts):
            if stage == "acceptance":
                raise Crash
            return original(ledger, item, intent, stage, facts)

        with patch.object(publish.Ledger, "record", interrupt), self.assertRaises(Crash):
            self.run_batch()
        result = self.run_batch()
        self.assertEqual(result["events"], [])
        self.assertEqual(result["firstBlock"]["reason"], "UNKNOWN")
        self.assertEqual(self.requests.call_count, 1)


class LocalEvidence(unittest.TestCase):
    def test_local_consumption_reopens_source_and_runtime(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        output = root / "bin/Release/net10.0"
        output.mkdir(parents=True)
        (output / "probe.log").write_bytes(b"INFO probe\n")
        dlls = {"Probe": b"probe", "Abp": b"library"}
        loaded = []
        for name, data in dlls.items():
            path = output / (name + ".dll")
            path.write_bytes(data)
            loaded.append(dict(name=name, path=str(path), sha256=digest(data), standard=True))
        runtime = dict(loaded=loaded, connections=[], completed=1, lines=["INFO probe"])
        values = dict(probe=("Program.cs", b"code"), runtime=("runtime.json", encode(runtime)),
                      project=("Probe.csproj", b"project"), deps=("bin/Release/net10.0/Probe.deps.json", b"deps"),
                      conflicts=("conflicts.txt", b""),
                      assets=("obj/project.assets.json", encode(dict(targets={"net10.0": {"Du.Abp/1.0.0": {}}}))))
        proof = dict(commands={}, graph={"Du.Abp/1.0.0": dict(sha256=digest(b"archive"), dependencies={},
                                                              source="feed", inDeps=True)})
        for name, (rel, data) in values.items():
            path = root / rel
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
            proof[name + "Sha256"] = digest(data)
        for row in loaded:
            row["path"] = str(Path(row["path"]).relative_to(root))
        proof["runtime"] = runtime
        (root / "logs").mkdir()
        for label in ("restore", "sdk", "run", "build"):
            log = daily.oidc.SDK.encode() if label == "sdk" else b"local"
            raw = encode(dict(exitCode=0, logSha256=digest(log)))
            (root / "logs" / (label + ".log")).write_bytes(log)
            (root / "logs" / (label + ".json")).write_bytes(raw)
            proof["commands"][label] = digest(raw)
        cache = root / "cache/du.abp/1.0.0/du.abp.1.0.0.nupkg"
        cache.parent.mkdir(parents=True)
        cache.write_bytes(b"archive")
        args = (root, proof, {"Du.Abp": dict(assemblyName="Abp", version="1.0.0")},
                {"Du.Abp": b"archive"}, {"Du.Abp": digest(b"library")}, digest(b"code"))
        publish.consumed(*args)
        for path in (cache, root / "logs/run.log", output / "Abp.dll", root / "runtime.json", output / "probe.log"):
            original = path.read_bytes()
            path.write_bytes(b"different")
            with self.assertRaises(Blocked):
                publish.consumed(*args)
            path.write_bytes(original)


class BoundedVerification(unittest.TestCase):
    def setUp(self):
        self.sample = sample = Publishing()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        self.at = 0
        self.sleeps = []
        self.enterContext(patch.object(publish, "monotonic_ns", side_effect=lambda: int(self.at * 10**9)))
        self.sleep = self.enterContext(patch.object(publish, "sleep", side_effect=self.advance))
        self.start = daily.now()
        self.roots = sample.roots | dict(ledger=sample.state)
        self.permit = sample.docs["authorization"]
        self.begin(0)

    def advance(self, seconds):
        from datetime import timedelta
        self.sleeps.append(seconds)
        self.at += seconds
        daily.now.return_value = (daily.timestamp(self.start) + timedelta(seconds=self.at)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def begin(self, index):
        s = self.sample
        s.docs.pop("continuation", None)
        s.roots.pop("continuation", None)
        s.docs["authorization"] = self.permit | dict(items=self.permit["items"][index:index + 1])
        with patch.object(publish, "indexed", return_value=False):
            self.assertEqual(s.run_batch()["nextAction"], "verify")
        self.per_item = s.docs | dict(authorization=s.docs["authorization"] | dict(action="verify"))
        self.before = s.path.read_bytes()
        self.options = dict(roots=self.roots, scope="isolated", ledger_sha256=digest(self.before),
                            started_ns=publish.monotonic_ns(), started_at=daily.now(), wait_seconds=200)

    def wait(self, **options):
        self.folder = self.sample.work()
        result = publish.wait_for_index(*fixtures.inputs(self.per_item), work=self.folder, **(self.options | options))
        self.assertIsNone(result["verifiedPrefix"])
        self.assertTrue(result["writeOperations"])
        self.assertFalse(result["externalReads"] or result["externalWrites"])
        summary = result["wait"]
        index = (self.folder / summary["index"]).read_bytes()
        self.assertEqual(digest(index), summary["indexSha256"])
        self.records = []
        for ref in _json(index, "index")["observations"]:
            original = (self.folder / ref["path"]).read_bytes()
            self.assertEqual(_json(original, "round")["startSha256"], digest((self.folder / "start.json").read_bytes()))
            self.assertEqual(digest(original), ref["sha256"])
            self.records.append(_json(original, "round"))
        self.assertEqual(len(self.records), summary["rounds"])
        self.assertEqual(self.sample.path.read_bytes(), self.before)
        self.assertFalse((self.folder / "continuation.json").exists())
        return result

    def commit(self, result):
        self.dest = self.sample.work()
        return publish.verify(*fixtures.inputs(self.per_item), roots=self.roots, scope="isolated", work=self.dest,
                              wait=result)

    def locked(self, result):
        with publish.exclusive(self.sample.root), publish.exclusive(self.sample.state):
            return self.commit(result)

    def test_two_plus_four_then_one_locked_recheck_per_item(self):
        for index, archive, service in ((0, [False, True], []), (1, [False, False, True, True], [False, True])):
            if index:
                self.begin(index)
            s = self.sample
            uploads = s.requests.call_count
            with (patch.object(publish, "indexed", side_effect=archive) as a,
                  patch.object(publish, "symbol_visible", side_effect=service) as p):
                result = self.wait()
            self.assertFalse(result["blocked"])
            self.assertEqual([r["checks"]["index"] for r in self.records], archive)
            self.assertEqual([r["checks"]["servicePdb"] for r in self.records if "servicePdb" in r["checks"]], service)
            self.assertEqual(result["wait"]["queries"], a.call_count + p.call_count)
            self.assertEqual(result["wait"]["rounds"], 2 if not index else 4)
            with (patch.object(publish, "indexed", wraps=publish.indexed) as a,
                  patch.object(publish, "symbol_visible", wraps=publish.symbol_visible) as p):
                proof = self.locked(result)
            self.assertEqual((a.call_count, p.call_count), (1, index))
            self.assertEqual(s.path.read_bytes(), self.before)
            s.roots["continuation"] = self.dest
            s.docs["continuation"] = proof["continuation"]
            resumed = s.run_batch()
            self.assertEqual([e["stage"] for e in resumed["events"]], list(daily.VERIFY))
            self.assertEqual(s.run_batch()["events"], [])
            self.assertEqual(s.requests.call_count, uploads)
            self.assertEqual(s.view()["simulatedPrefix"], index + 1)
        self.assertEqual(self.sleeps, [5, 5, 10, 20])

    def test_startup_cost_backoff_cap_and_timeout(self):
        self.advance(3)
        self.sleeps.clear()
        with patch.object(publish, "indexed", return_value=False) as probe:
            result = self.wait(wait_seconds=145)
            self.assertEqual(self.sleeps, [5, 10, 20, 40, 60, 7])
            self.assertEqual(probe.call_count, 6)
            self.assertEqual(result["wait"]["status"], "timeout")
            self.assertEqual(result["wait"]["elapsedNs"], 145 * 10**9)
            self.assertTrue(result["blocked"])
            with self.assertRaises(Blocked):
                self.locked(result)
            self.assertFalse(self.dest.exists())
            prior = self.folder
            retry = self.wait(wait_seconds=145)
            self.assertEqual(retry["wait"]["rounds"], 0)
            self.assertNotEqual(self.folder, prior)
            self.assertTrue((prior / "index.json").exists())
            self.assertEqual(probe.call_count, 6)

    def test_permission_expires_before_budget_or_before_write(self):
        self.per_item["authorization"]["validUntil"] = "2026-01-10T00:00:03Z"
        with patch.object(publish, "indexed", return_value=False) as probe:
            result = self.wait()
        self.assertEqual(result["wait"]["status"], "timeout")
        self.assertEqual(self.sleeps, [3])
        probe.assert_called_once()
        self.assertEqual(self.sample.requests.call_count, 1)
        self.per_item["authorization"]["validUntil"] = "2026-01-10T00:00:05Z"
        ready = self.wait()
        original = publish.observe

        def expire(*args):
            self.advance(2)
            return original(*args)

        with patch.object(publish, "observe", expire), self.assertRaises(Blocked):
            self.locked(ready)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.sample.path.read_bytes(), self.before)

    def test_deadline_after_probe_cannot_issue_proof(self):
        def late(*args):
            self.advance(5)
            return True

        with patch.object(publish, "indexed", late):
            result = self.wait(wait_seconds=5)
        self.assertEqual(result["wait"]["status"], "timeout")
        self.assertEqual(self.records[0]["checks"], dict(index=True))
        self.assertEqual(self.records[0]["result"], "timeout")
        self.assertTrue(result["blocked"])
        self.sleep.assert_not_called()

    def test_deadline_after_lock_and_before_write(self):
        ready = self.wait(wait_seconds=5)
        self.advance(5)
        with patch.object(publish, "indexed", side_effect=AssertionError), self.assertRaises(Blocked):
            self.locked(ready)
        self.assertFalse(self.dest.exists())

    def test_invalid_input_or_wrong_permission_creates_nothing(self):
        from release_contract import InvalidInput
        with patch.object(publish, "indexed", side_effect=AssertionError):
            for value in (0, True, -1, "3", 1.5):
                with self.assertRaises(InvalidInput):
                    self.wait(wait_seconds=value)
                self.assertFalse(self.folder.exists())
            for changes in (dict(scope="public"), dict(ledger_sha256="0"*64)):
                with self.assertRaises(Blocked):
                    self.wait(**changes)
                self.assertFalse(self.folder.exists())
            for override in (dict(action="publish"), dict(action="recover"), dict(validUntil=self.start),
                             dict(items=self.permit["items"]), dict(items=self.permit["items"][1:])):
                self.per_item["authorization"] = self.permit | dict(action="verify") | override
                with self.assertRaises(Blocked):
                    self.wait()
                self.assertFalse(self.folder.exists())

    def test_missing_original_and_conflict_are_not_pending(self):
        registration, = self.sample.state.glob("*/registration.json")
        with patch.object(publish, "indexed", side_effect=AssertionError):
            registration.rename(self.sample.root / "held")
            with self.assertRaises(Blocked):
                self.wait()
            self.assertFalse(self.folder.exists())
        self.sleep.assert_not_called()

    def test_unknown_probe_result_and_consumer_failure_stop(self):
        for failure in ("404", 409, None, "NU1102", OSError("private-path"), Blocked("verify.conflict")):
            with patch.object(publish, "indexed", side_effect=[failure]) as probe:
                result = self.wait()
            probe.assert_called_once()
            self.assertEqual(result["wait"]["status"], "blocked")
            self.assertEqual(self.records[0]["result"], "blocked")
            self.assertNotIn("private-path", str(result))
            if failure in ("404", 409, "NU1102"):
                self.assertIn(str(failure), self.records[0]["reason"])
        with (patch.object(publish, "local_proof", side_effect=Blocked("consumer.runtime")),
              patch.object(publish, "indexed", side_effect=AssertionError)):
            result = self.wait()
        self.assertEqual((result["wait"]["reason"], result["wait"]["queries"]), ("consumer.runtime", 0))
        self.sleep.assert_not_called()

    def test_cancel_and_clock_reversal_end_wait(self):
        def rollback(_):
            daily.now.return_value = "2026-01-09T23:59:59Z"

        for effect in (KeyboardInterrupt(), rollback):
            self.sleep.side_effect = effect
            with patch.object(publish, "indexed", return_value=False) as probe:
                result = self.wait()
            self.assertEqual(result["wait"]["status"], "blocked")
            self.assertEqual(result["wait"]["rounds"], 1)
            probe.assert_called_once()
        self.assertEqual(self.sample.requests.call_count, 1)

    def test_competing_process_can_take_both_locks_during_sleep(self):
        import os
        code = """import fcntl, os, sys
fds = [os.open(folder, os.O_RDONLY | os.O_DIRECTORY) for folder in sys.argv[1:]]
for fd in fds:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
"""

        def competing(seconds):
            args = [sys.executable, "-ESB", "-c", code, str(self.sample.root), str(self.sample.state)]
            pid = os.posix_spawn(sys.executable, args, {"TMPDIR": str(self.sample.root)})
            self.assertEqual(os.waitpid(pid, 0), (pid, 0))
            self.advance(seconds)

        self.sleep.side_effect = competing
        with patch.object(publish, "indexed", side_effect=[False, True]):
            result = self.wait()
        self.assertEqual(result["wait"]["status"], "ready")
        self.sleep.assert_called_once()
        with publish.exclusive(self.sample.state), publish.exclusive(self.sample.root), self.assertRaises(Blocked):
            self.commit(result)
        self.assertFalse(self.dest.exists())
        with self.assertRaises(Blocked):
            self.commit(result)
        with publish.exclusive(self.sample.root), self.assertRaises(Blocked):
            self.wait()
        self.assertFalse(self.folder.exists())

    def test_other_writer_closes_item_before_relock(self):
        result = self.wait()
        self.sample.verify()
        self.assertEqual(self.sample.run_batch()["simulatedPrefix"], 1)
        after = self.sample.path.read_bytes()
        with self.assertRaises(Blocked):
            self.locked(result)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.sample.path.read_bytes(), after)
        self.assertEqual(self.sample.requests.call_count, 1)

    def test_drift_or_missing_observation_before_relock(self):
        result = self.wait()
        original = self.folder / "round-00000001.json"
        for path in (self.sample.roots["source"] / "eng/release_daily.py",
                     self.sample.roots["candidate"] / self.sample.docs["candidate"]["packages"][0]["path"],
                     self.sample.path, original):
            prior = path.read_bytes()
            path.write_bytes(b"{}")
            with self.assertRaises((Blocked, publish.InvalidInput)):
                self.locked(result)
            self.assertFalse(self.dest.exists())
            path.write_bytes(prior)

    def test_receipt_disappears_mid_probe(self):
        def missing(*args):
            receipt, = self.sample.state.glob("*/acceptance.json")
            receipt.rename(self.sample.root / "held")
            return False

        with patch.object(publish, "indexed", missing):
            result = self.wait()
        self.assertEqual(result["wait"]["status"], "blocked")
        self.assertEqual(result["wait"]["queries"], 1)
        self.sleep.assert_not_called()

    def test_unfinished_observation_and_duplicate_proof_never_overwrite(self):
        original = publish.durable

        def crash(path, data):
            original(path, data)
            if path.name != "start.json":
                raise Crash

        with patch.object(publish, "durable", crash), self.assertRaises(Crash):
            self.wait()
        self.assertTrue((self.folder / "round-00000001.json").exists())
        self.assertFalse((self.folder / "index.json").exists())
        result = self.wait()
        with patch.object(publish, "durable", crash), self.assertRaises(Crash):
            self.locked(result)
        proof = self.dest / "continuation.json"
        before = proof.read_bytes()
        with publish.exclusive(self.sample.root), publish.exclusive(self.sample.state), self.assertRaises(Blocked):
            publish.verify(*fixtures.inputs(self.per_item), roots=self.roots, scope="isolated", work=self.dest,
                           wait=result)
        self.assertEqual(proof.read_bytes(), before)
        self.assertEqual(self.sample.path.read_bytes(), self.before)
        self.assertEqual(self.sample.requests.call_count, 1)

    def test_exact_deadline_during_directory_reservation(self):
        ready = self.wait(wait_seconds=2)
        original = publish.reserve

        def late(*args):
            original(*args)
            self.advance(2)

        with patch.object(publish, "reserve", late), self.assertRaises(Blocked):
            self.locked(ready)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.sample.path.read_bytes(), self.before)

    def test_partial_append_after_wait_requires_unchanged_proof(self):
        s = self.sample
        response = self.locked(self.wait())
        s.docs["continuation"] = response["continuation"]
        s.roots["continuation"] = self.dest
        original = publish.Ledger.record
        for stage in daily.VERIFY:
            for after in (False, True):
                def crash(ledger, item, intent, current, facts):
                    self.assertEqual(current, stage)
                    if after:
                        original(ledger, item, intent, current, facts)
                    raise Crash

                with patch.object(publish.Ledger, "record", crash), self.assertRaises(Crash):
                    s.run_batch()
                self.assertEqual(s.requests.call_count, 1)
        self.assertEqual(s.run_batch()["events"], [])
        self.assertEqual([e["stage"] for e in s.view()["attempts"][0]["events"]], list(daily.STAGES))
        self.assertEqual(s.requests.call_count, 1)

    def test_index_becomes_unavailable_during_locked_recheck(self):
        result = self.wait()
        with patch.object(publish, "indexed", return_value=False) as probe, self.assertRaises(Blocked):
            self.locked(result)
        probe.assert_called_once()
        self.sleep.assert_not_called()
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.sample.path.read_bytes(), self.before)

    def test_aged_proof_and_wait_report_never_authorize_publish(self):
        s = self.sample
        result = self.wait()
        self.assertEqual(s.run_batch()["events"], [])
        proof = self.locked(result)
        s.roots["continuation"] = self.dest
        s.docs["continuation"] = proof["continuation"]
        self.advance(s.docs["policy"]["maxEvidenceAgeSeconds"] + 1)
        self.assertEqual(s.run_batch()["events"], [])
        self.assertEqual(s.path.read_bytes(), self.before)
        self.assertEqual(s.requests.call_count, 1)

    def test_tool_drift_during_sleep_blocks_second_query(self):
        def drift(_):
            (self.sample.roots["source"] / "eng/release_publish.py").write_bytes(b"drift")
        self.sleep.side_effect = drift
        with patch.object(publish, "indexed", return_value=False) as probe:
            result = self.wait()
        probe.assert_called_once()
        self.assertIn("daily.tool", result["wait"]["reason"])
        self.assertEqual(result["wait"]["status"], "blocked")
        self.assertEqual(self.sample.requests.call_count, 1)


EPOCH = 1798675200  # 2026-12-31 UTC
ENDPOINT = "https://www.nuget.org/api/v2/package"


def main_sample(candidate, *, target="isolated", count=3):
    """合成范围只替代已验包。第二件依赖第一件，其余相互独立。"""
    (candidate / "feed").mkdir(parents=True)
    manifest = dict(schemaVersion=3, target=target, batchId="main-" + "a" * 64, packages=[], reuse=[],
                    source=dict(executionCommit="e" * 40, productionCommits={"framework": "c" * 40}),
                    toolchain=dict(tools={}))
    for n in range(1, count + 1):
        name = f"Du.Sample{n}"
        path = f"feed/{name}.1.0.0.nupkg"
        raw = name.encode()
        (candidate / path).write_bytes(raw)
        deps = [daily.key(manifest["packages"][0])] if n == 2 else []
        manifest["packages"].append(dict(sequence=n, packageId=name, version="1.0.0", kind="main",
                                         path=path, sha256=digest(raw), bytes=len(raw), prerequisites=deps))
    pin = digest(encode(manifest))
    grant = dict(scope=main.scope(manifest, pin), permissionSha256="f" * 64,
                 accountPolicy="unsignedAllowed", actions=["push", "retry", "inspect", "rerun"],
                 startsAt="2026-12-31T00:00:00Z", expiresAt="2026-12-31T06:00:00Z", maxStarts=500)
    return manifest, pin, grant


def main_batch(candidate, sample, selection=None, **changes):
    manifest, pin, grant = sample
    authorization = encode(grant | changes)
    with patch.object(main.version, "read_main", return_value=manifest):
        return main.Batch(encode(manifest), pin, candidate=candidate, authorization=authorization,
                          authorization_sha256=digest(authorization), selection=selection)


def response(status, extra=""):
    code = 0 if status in (201, 202, 409, None) else 1
    body = "" if status is None else f"PUT {ENDPOINT}\n{status} {ENDPOINT} 2ms\n"
    return subprocess.CompletedProcess([], code, body + extra)


class MainPushTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.candidate = self.root / "candidate"
        self.state = self.root / "state"
        self.state.mkdir()
        self.port = main.Isolated(EPOCH)
        self.sample = main_sample(self.candidate)
        self.pin = self.sample[1]
        self.enterContext(patch("socket.socket", side_effect=AssertionError("不联网")))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("不启动真实进程")))

    def send(self, selection=None, **grant):
        batch = main_batch(self.candidate, self.sample, selection, **grant)
        return main.simulate(batch, state=self.state, port=self.port)

    def results(self, event="start"):
        return [e for e in main.events(self.state) if e["event"] == event]

    def test_missing_tail_reserves_only_possible_remaining_launches(self):
        rows = [dict(runId="101", event="open", selected=[1, 2, 3]),
                dict(runId="101", event="start", sequence=1, attempt=1),
                dict(runId="101", event="result", sequence=1, outcome="accepted"),
                dict(runId="101", event="start", sequence=2, attempt=1)]
        self.assertEqual(main.unobserved(rows), {"101": {2: 3, 3: 4}})
        self.assertEqual(main.unobserved(rows, retry=False), {"101": {3: 1}})
        rows.append(dict(runId="101", event="stop"))
        self.assertEqual(main.unobserved(rows), {})

    def test_accepted_prerequisite_and_cli(self):
        with patch.object(self.port, "process", wraps=self.port.process) as cli:
            rows = self.send()
        self.assertEqual([e["sequence"] for e in self.results()], [1, 2, 3])
        self.assertEqual(len(self.results("exchange")), 1)
        self.assertEqual(len(self.results("open")), 1)
        self.assertEqual(len(self.results("wait")), 0)
        self.assertEqual([e["outcome"] for e in self.results("result")], ["accepted"] * 3)
        self.assertNotIn(str(self.root), str(rows))
        for call, item in zip(cli.call_args_list, self.sample[0]["packages"]):
            path = self.candidate / item["path"]
            self.assertEqual(call.args[0], ["dotnet", "nuget", "push", str(path), "--source", main.PUBLIC,
                "--configfile", str(path.parent / "NuGet.Config"), "--force-english-output",
                "--skip-duplicate", "--no-symbols"])
            self.assertNotIn("GH_TOKEN", call.kwargs["env"])
        self.assertEqual(self.send(), [])

    def test_duplicate_empty_success_and_permanent_block_only_related(self):
        for code, expected in ((409, "duplicate"), (None, "unknown"), (400, "failed"), (422, "failed")):
            with self.subTest(code), patch.object(self.port, "process",
                    side_effect=[response(code, "sensitive text"), response(201)]):
                self.state = self.root / str(code)
                self.state.mkdir()
                self.send()
                self.assertEqual([e["sequence"] for e in self.results()], [1, 3])
                self.assertEqual(self.results("blocked")[0]["prerequisites"], [1])
                result = self.results("result")[0]
                self.assertEqual(result["outcome"], expected)
                self.assertEqual(result["httpCount"], None if code is None else 1)
                self.assertNotIn("sensitive", str(main.events(self.state)))

    def test_bounded_retry_and_http_are_independent(self):
        two = response(503)
        two.stdout *= 2
        fault = subprocess.CompletedProcess([], 1, "Connection reset by peer")
        with patch.object(self.port, "process", side_effect=[two, fault, response(502), response(504), response(201)]):
            self.send()
        self.assertEqual([e["at"] - EPOCH for e in self.results()], [0, 30, 90, 210, 210])
        self.assertEqual([e["sequence"] for e in self.results()], [1, 1, 1, 1, 3])
        self.assertEqual([r["httpCount"] for r in self.results("result")], [2, None, 1, 1, 1])

    def test_429_applies_to_independent_and_rerun(self):
        with patch.object(self.port, "process", side_effect=[response(429, "Retry-After: 77"), response(201)]):
            self.send(actions=["push", "rerun"])
        self.assertEqual(self.results()[1]["at"], EPOCH + 77)
        self.assertEqual(main.receipt(response(429, "Retry-After: Thu, 31 Dec 2026 00:03:00 GMT").stdout,
                                      1, EPOCH)["retryAfter"], 180)
        output = response(429).stdout.rstrip() + " (retry after: 1.1s)"
        self.assertEqual(main.receipt(output, 1, EPOCH)["retryAfter"], 2)

    def test_window_250_251_restart_and_changed_limit(self):
        self.candidate = self.root / "many"
        self.sample = main_sample(self.candidate, count=252)
        pin = self.sample[1]
        self.send(main.Selection(pin, tuple(range(1, 251))))
        self.assertEqual(len(self.results()), 250)
        self.assertEqual(self.results("wait"), [])
        self.port = main.Isolated(EPOCH + 3599)
        self.send(main.Selection(pin, (251,), rerun=True))
        self.assertEqual(self.results()[-1]["at"], EPOCH + 3600)
        self.assertEqual(len(self.results("wait")), 1)
        self.send(main.Selection(pin, (252,), rerun=True), windowLimit=1)
        self.assertEqual(self.results()[-1]["at"], EPOCH + 7200)

    def test_retry_and_rerun_share_window_and_budget(self):
        with patch.object(self.port, "process", side_effect=[response(503), response(400)]):
            self.send(main.Selection(self.pin, (1,)), windowLimit=1, maxStarts=2)
        self.assertEqual([e["at"] for e in self.results()], [EPOCH, EPOCH + 3600])
        self.assertEqual(len(self.results("exchange")), 2)
        with self.assertRaises(Blocked):
            self.send(windowLimit=1, maxStarts=2)
        with self.assertRaises(Blocked):
            self.send(main.Selection(self.pin, (1,), rerun=True), windowLimit=1, maxStarts=2)
        self.assertEqual(len(self.results()), 2)

    def test_permission_and_expiry_stop_everything(self):
        with patch.object(self.port, "process", return_value=response(403)), self.assertRaises(Blocked):
            self.send()
        self.assertEqual(len(self.results()), 1)
        with patch.object(self.port, "process", return_value=response(429, "Retry-After: 99999")), \
             self.assertRaises(Blocked):
            self.send(main.Selection(self.pin, (1, 3), rerun=True))
        self.assertEqual(len(self.results()), 2)
        self.assertEqual(self.port.now(), EPOCH)

    def test_recheck_after_wait_and_exchange(self):
        with patch.object(self.port, "process", return_value=response(503)), \
             patch.object(self.port, "active", side_effect=lambda: main.require(self.port.now() == EPOCH, "cancel")), \
             self.assertRaisesRegex(Blocked, "cancel"):
            self.send()
        self.assertEqual(len(self.results()), 1)
        def exchange():
            (self.candidate / self.sample[0]["packages"][0]["path"]).write_bytes(b"drift")
            return "unused", EPOCH + 900
        with patch.object(self.port, "exchange", side_effect=exchange), self.assertRaisesRegex(Blocked, "archive"):
            self.send(main.Selection(self.pin, (1,), rerun=True))
        self.assertEqual(len(self.results()), 1)

    def test_invalid_grants_and_filtered_verified_conflicts(self):
        grant = self.sample[2]
        for change in (dict(accountPolicy="required"), dict(actions=["inspect"]), dict(maxStarts=True),
                       dict(scope=grant["scope"] | dict(packages=list(reversed(grant["scope"]["packages"])))),
                       dict(scope=grant["scope"] | dict(publisher="other")), dict(actions=["push", "release"])):
            with self.subTest(change.keys()), self.assertRaises((Blocked, main.version.InvalidInput)):
                self.send(**change)
        with self.assertRaises(Blocked):
            self.send(main.Selection("a" * 64, (1,)))
        self.assertEqual(self.send(main.Selection(self.pin, (1, 2, 3), (1, 2, 3))), [])
        self.assertEqual(main.events(self.state), [])
        self.send(main.Selection(self.pin, (1, 2, 3), (1,), (3,)))
        self.assertEqual([e["sequence"] for e in self.results()], [2])

    def test_exhausted_429_delays_next_job_even_with_different_threshold(self):
        with patch.object(self.port, "process", return_value=response(429, "Retry-After: 90")):
            self.send(main.Selection(self.pin, (1,)))
        self.assertEqual([e["at"] - EPOCH for e in self.results()], [0, 90, 180, 270])
        self.port = main.Isolated(EPOCH + 271)
        self.send(main.Selection(self.pin, (3,), rerun=True), windowLimit=10)
        self.assertEqual(self.results()[-1]["at"] - EPOCH, 360)

    def test_missing_history_waits_whole_window(self):
        self.send(main.Selection(self.pin, (1,), rerun=True))
        self.assertEqual(self.results()[0]["at"], EPOCH + 3600)

    def test_expiration_during_backoff_and_no_new_login(self):
        def late(seconds):
            self.port.clock += seconds + 10
        with patch.object(self.port, "sleep", side_effect=late), \
             patch.object(self.port, "process", return_value=response(503)), \
             self.assertRaisesRegex(Blocked, "budget"):
            self.send(expiresAt="2026-12-31T00:00:31Z")
        self.assertEqual(len(self.results()), 1)
        self.assertEqual(len(self.results("exchange")), 1)
        self.assertEqual(self.results("stop")[0]["reason"], "budget")

    def test_denial_with_missing_http_log_and_cli_timeout(self):
        error = "Response status code does not indicate success: 401 (Unauthorized)."
        with patch.object(self.port, "process", side_effect=[
             subprocess.TimeoutExpired("dotnet", 30), subprocess.CompletedProcess([], 1, error)]), \
             self.assertRaisesRegex(Blocked, "denied"):
            self.send()
        self.assertEqual([e["outcome"] for e in self.results("result")], ["network", "denied"])
        self.assertEqual([e["httpCount"] for e in self.results("result")], [None, None])
