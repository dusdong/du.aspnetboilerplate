"""隔离执行、原账本和分离续验演练。前置用受控合成输入，传输使用共享适配器。"""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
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
