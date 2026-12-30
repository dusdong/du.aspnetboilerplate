"""普通组件消费与单件交接。测试不运行 dotnet，不访问网络，不提交任何件。"""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import stable_106_consume as consume
    import component_106_probe as probe
    import test_106_verify as accepted
    from existing_106_proof import digest
    import publish_106_stable as stable
    from verify import sha256, VerificationError
finally:
    del sys.path[:2]


class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        for operation in ("subprocess.Popen", "socket.socket", "publish_106_stable.Ledger.submit",
                          "publish_106_stable.Ledger.reconcile", "existing_106.locked"):
            self.enterContext(patch(operation, side_effect=AssertionError(operation)))

    def test_verified_without_consumption(self):
        args = SimpleNamespace(sequence=9, receipt=None, receipt_sha256=None, main_close=None, main=None, main_sha256="a"*64)
        book = SimpleNamespace(records=[dict(status="verified")] * 9, verified_prefix=lambda: 9)
        item = dict(accepted=True, binding=dict(intent="a", runId="123"))
        with patch.object(consume, "check_item", return_value=item), patch.object(
                consume.release_pair, "check_receipt", return_value=item):
            summary = consume.summary(args, book)
        self.assertEqual(summary["verifiedPrefix"], 9)
        self.assertTrue(summary["items"]["9"]["accepted"])
        self.assertEqual(summary["consumption"]["status"], "missing")
        self.assertFalse(summary["actionsAllowed"])
        self.assertFalse(summary["complete"])

    def test_dirty_cache(self):
        cache = self.root / "cache"
        cache.mkdir()
        (cache / "old").touch()
        with self.assertRaises(VerificationError):
            probe.check_empty(cache)

    def test_wrong_intent(self):
        main = dict(intent="a", runId="1", loginRun="2", packageId=probe.JOB, packageVersion="0.2.0")
        symbol = main | dict(intent="b", runId="3", loginRun="4")
        consume.check_pair(main, symbol)
        for update in (dict(intent="a"), dict(loginRun="2"), dict(runId="2"), dict(packageId=probe.MAIL)):
            with self.subTest(update=update), self.assertRaises(VerificationError):
                consume.check_pair(main, symbol | update)

    def test_same_filename_other_bytes(self):
        file = self.root / "Du.Abp.MailKit.0.2.0.nupkg"
        file.write_bytes(b"wrong")
        with self.assertRaisesRegex(VerificationError, "Du.Abp.MailKit"):
            probe.check_archive(file, "a" * 64)

    def test_same_job(self):
        job = dict(api="Abp.Hangfire.HangfireBackgroundJobManager.EnqueueAsync", id="abc", executedId="abc",
                   state="Succeeded", argument=42, result=42, elapsedMs=150)
        probe.check_call(probe.JOB, job)
        for update in (dict(id=" "), dict(executedId="abc2"), dict(state="Processing"),
                       dict(api="BackgroundJobClient.Enqueue"), dict(argument=4), dict(result=0),
                       dict(elapsedMs=15001)):
            with self.subTest(update=update), self.assertRaises(VerificationError):
                probe.check_call(probe.JOB, job | update)

    def test_mime(self):
        mail = dict(api="Abp.MailKit.EmailExtensions.ToMimeMessage", subject="probe",
                    recipient="b@example.invalid", body="body")
        probe.check_call(probe.MAIL, mail)
        for key in mail:
            with self.subTest(key=key), self.assertRaises(VerificationError):
                probe.check_call(probe.MAIL, mail | {key: "wrong"})


class HandoffTests(unittest.TestCase):
    """旧账与单件报告使用原读者。替换外部签名采集结果和消费进程，保留全部原件复读。"""

    seed = accepted.VerifyTests.seed
    ledger = accepted.VerifyTests.ledger
    upload_files = accepted.VerifyTests.upload_files
    login_run = accepted.VerifyTests.login_run
    line = accepted.VerifyTests.line

    def setUp(self):
        accepted.fixture.ExistingTests.setUp(self)
        self.enterContext(patch.object(consume.release_pair.release_history, "_payload"))
        for method in ("submit", "reconcile", "plan"):
            self.enterContext(patch.object(stable.Ledger, method, side_effect=AssertionError(method)))
        self.enterContext(patch.object(accepted.existing, "locked", side_effect=AssertionError("取锁")))
        self.enterContext(patch.object(consume.report.public, "verify_downloads", self.downloads))
        for n in range(2, 9):
            self.seed(n)
        self.root = self.work.parent
        self.args = SimpleNamespace(command="summary", sequence=9, main=self.root / "main", main_close=None,
                                    symbol=self.root / "symbol", symbol_close=None, receipt=None, receipt_sha256=None)
        self.archives = {probe.CORE: "a" * 64, probe.JOB: "b" * 64}
        book = self.ledger()
        core = book.records[0]
        folder = self.work / core["receipt"] / core["observation"]
        receipt = stable.load(folder / "result.json")
        receipt["public"]["main"] = dict(downloadSha256=self.archives[probe.CORE])
        (folder / "receipt.json").write_bytes(stable.encoded(receipt["public"]))
        (folder / "result.json").write_bytes(stable.encoded(receipt))
        core["receiptSha256"] = sha256(folder / "result.json")
        book.save()
        read = consume.read
        self.enterContext(patch.object(consume, "read", side_effect=lambda path, expected:
            stable.encoded(dict(packages=self.release.packages)) if path.name == "manifest.json" else read(path, expected)))
        self.enterContext(patch.object(probe, "inspect", side_effect=self.inspect))
        self.item(9)

    def downloads(self, root, binding, observation):
        name = binding["subject"]["packageId"]
        result = {name + ".0.2.0": dict(downloadSha256=self.archives[name])}
        if binding["subject"]["kind"] == "nupkg":
            return result | {"Du.Abp.10.6.0": dict(downloadSha256=self.archives[probe.CORE])}
        row = self.release.packages[name]
        result[name + ".0.2.0"].update(symbolsSha256=binding["subject"]["uploadSha256"],
            dllSha256=row["dll"]["sha256"], pdbSha256=row["pdb"]["sha256"], sourceLink=dict(remoteSource="unchecked"),
            debug={"name": name.removeprefix("Du.") + ".pdb"})
        return result

    def item(self, n):
        self.seed(n, login=str(700 + n))
        book = self.ledger()
        row = book.records[-1]
        symbol = n % 2 == 0
        name = row["binding"]["packageId"]
        self.b = row["binding"]
        approval = self.release.historical_approval(self.b)
        if "acceptance" in row:
            approval["acceptance"] = row["acceptance"]
        row["approvalSha256"] = digest(stable.encoded(approval))
        self.upload_files()
        if symbol:
            self.cli["requests"] = [dict(phase="symbol-push", status=201)]
        facts, _ = consume.report.upload(self.release, self.b, self.run_data, self.line())
        folder = self.work / row["receipt"] / row["observation"]
        receipt = stable.load(folder / "result.json")
        public = receipt["public"]
        public["main"] = dict(downloadSha256=self.archives[name])
        root = self.args.symbol if symbol else self.args.main
        root.mkdir()
        if symbol:
            public["symbols"].update(self.downloads(root, {"subject": self.b}, {})[name + ".0.2.0"])
        evidence, remote, files = self.public_files(root, name, symbol)
        (folder / "receipt.json").write_bytes(stable.encoded(public))
        (folder / "result.json").write_bytes(stable.encoded(receipt | dict(facts=facts, binding=self.b)))
        row["receiptSha256"] = sha256(folder / "result.json")
        book.save()
        for filename, data in (("approval", approval), ("run", self.run_data), ("binding", self.b),
                               ("login", self.login_run()), ("public/observation", dict(
                                files=files, draft=None, binding=consume.report.target(self.release, self.b)))):
            (root / (filename + ".json")).write_bytes(stable.encoded(data))
        (root / "snapshot.json").write_bytes(self.path.read_bytes())
        (root / "cli.txt").write_bytes(self.line())
        spec = SimpleNamespace(command="report", work=self.work, ledger_sha256=sha256(self.path),
                               public=evidence, public_sha256=sha256(evidence / "observation.json"),
                               remote=remote, remote_sha256=sha256(remote) if remote else None,
                               sources_root=remote.parent if remote else None)
        for key in ("binding", "run", "login", "cli"):
            path = root / (key + (".txt" if key == "cli" else ".json"))
            setattr(spec, key, path)
            setattr(spec, key + "_sha256", sha256(path))
        item = consume.report.execute(spec)
        (root / "report.json").write_bytes(stable.encoded(item))
        setattr(self.args, "symbol_sha256" if symbol else "main_sha256", sha256(root / "report.json"))
        self.args.sequence = n

    @staticmethod
    def public_files(root, name, symbol):
        evidence = root / "public"
        evidence.mkdir()
        files = [accepted.fixture.original(evidence, "main.nupkg")]
        remote = None
        if symbol:
            files.extend([accepted.fixture.original(evidence, "service.pdb"),
                          accepted.fixture.original(evidence, "component.snupkg")])
            key = name + ".0.2.0"
            (evidence / key).mkdir()
            (evidence / key / "symbol-service.json").write_bytes(stable.encoded([dict(httpStatus=200)]))
            source = evidence / "inspection" / key
            source.mkdir(parents=True)
            doc = dict(document="test.cs", url="https://raw.githubusercontent.com/demo/src", sha256=digest(b"src"))
            (source / "source.log").write_bytes(stable.encoded(dict(
                documents=[dict(name=doc["document"], generated=False, hash=doc["sha256"])],
                sourceLink=dict(documents={doc["document"]: doc["url"]}))))
            (root / "sources").mkdir()
            remote = root / "sources/remote.json"
            remote.write_bytes(stable.encoded([doc | dict(evidence="document-00.cs", http=200)]))
            (root / "sources/document-00.cs").write_bytes(b"src")
        return evidence, remote, files

    def inspect(self, work, name, archives, evidence):
        return dict(scope="public", archives=archives, main=evidence, graph="tested", platform="tested")

    def complete_main(self):
        entry = self.args.main
        item = stable.load(entry / "report.json")
        data = self.inspect(entry, item["binding"]["packageId"], self.archives, dict(reportSha256=self.args.main_sha256,
                            binding=item["binding"], receiptSha256=item["sha256"]["receipt"]))
        self.args.receipt = self.root / ("retry-" + entry.name)
        self.args.receipt.mkdir()
        receipt = self.args.receipt / "receipt.json"
        receipt.write_bytes(stable.encoded(data))
        self.args.receipt_sha256 = sha256(receipt)
        self.close_item(entry)

    def close_item(self, entry):
        item = stable.load(entry / "report.json")
        (entry / "scope.txt").write_text("逐项核对范围")
        data = dict(intent=item["binding"]["intent"], reportSha256=sha256(entry / "report.json"),
                    consumptionSha256=self.args.receipt_sha256, approvalSha256=sha256(entry / "approval.json"),
                    authorized=True, outsideWrites=0, historyUnchanged=True, applicable=True,
                    scopeSha256=sha256(entry / "scope.txt"))
        for role in ("login", "upload"):
            proof = entry / (role + "-observation.txt")
            proof.write_text("runId=" + item[role]["runId"] + "\n" + role + " 实测记录")
            data[role] = dict(runId=item[role]["runId"], observation="expired", observedAt="2026-01-01T02:05:00Z",
                              sha256=sha256(proof))
        self.pin_close(entry, data)

    def pin_close(self, entry, data):
        path = entry / "close.json"
        path.write_bytes(stable.encoded(data))
        setattr(self.args, "main_close" if entry == self.args.main else "symbol_close", sha256(path))

    def result(self):
        before = sha256(self.path)
        result = consume.summary(self.args, self.ledger())
        self.assertEqual(before, sha256(self.path))
        self.assertFalse(result["actionsAllowed"])
        return result

    def test_interruption_then_append(self):
        self.assertEqual(self.result()["consumption"]["status"], "missing")
        first = self.root / "first"
        first.mkdir()
        (first / "run.log").write_text("timeout")
        self.args.receipt = first
        self.args.receipt_sha256 = "0" * 64
        self.assertEqual(self.result()["consumption"]["status"], "failed")
        self.complete_main()
        self.assertTrue(self.result()["complete"])
        old = self.args.main_sha256
        self.item(10)
        self.assertFalse(self.result()["complete"])
        self.close_item(self.args.symbol)
        result = self.result()
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["items"]["10"]["reusedConsumption"], self.args.receipt_sha256)
        self.assertEqual(self.result(), result)
        self.assertEqual((first / "run.log").read_text(), "timeout")
        self.assertEqual(old, sha256(self.args.main / "report.json"))
        self.assertNotEqual(sha256(self.path), sha256(self.args.main / "snapshot.json"))

    def test_public_originals_and_sources(self):
        self.complete_main()
        self.item(10)
        self.close_item(self.args.symbol)
        self.assertTrue(self.result()["complete"])
        for path in ("public/component.snupkg", "public/service.pdb", "sources/document-00.cs",
                     "public/main.nupkg", "login.json", "scope.txt", "approval.json", "upload-observation.txt"):
            with self.subTest(path=path):
                file = self.args.symbol / path
                original = file.read_bytes()
                if path.endswith(".cs"):
                    file.write_bytes(b"wrong")
                else:
                    file.unlink()
                result = self.result()
                self.assertFalse(result["complete"])
                self.assertTrue(result["firstFailure"])
                file.write_bytes(original)

    def test_no_inference_from_upper_bound(self):
        self.complete_main()
        entry = self.args.main
        close = stable.load(entry / "close.json")
        for update in ({"login": close["upload"]}, {"upload": close["upload"] | dict(observation="policyUpperBound")},
                       {"applicable": False}, {"outsideWrites": 1}, {"authorized": False}, {"historyUnchanged": False}):
            with self.subTest(update=update):
                self.pin_close(entry, close | update)
                self.assertEqual(self.result()["items"]["9"]["close"]["status"], "failed")

    def test_reject_mismatched_consumption(self):
        self.complete_main()
        path = self.args.receipt / "receipt.json"
        original = stable.load(path)
        for change in ({"scope": "isolated"}, {"platform": "different"}, {"graph": "different"},
                       {"archives": self.archives | {probe.JOB: "x" * 64}}, {"main": {"intent": "wrong"}}):
            with self.subTest(change=change):
                path.write_bytes(stable.encoded(original | change))
                self.args.receipt_sha256 = sha256(path)
                self.assertEqual(self.result()["consumption"]["status"], "failed")

    def test_unresolved_upload_distinct_from_missing_evidence(self):
        self.complete_main()
        self.item(10)
        book = self.ledger()
        row = book.records[-1]
        row["status"] = "intent"
        del row["receiptSha256"], row["observation"]
        book.save()
        pending = self.result()
        self.assertEqual(pending["verifiedPrefix"], 9)
        self.assertEqual(pending["items"]["10"]["report"]["status"], "pending")
        self.assertIsNone(pending["items"]["10"]["accepted"])
        self.assertIn("原意向", pending["next"])
        (self.args.main / "binding.json").write_bytes(b"{}")
        broken = self.result()
        self.assertTrue(broken["items"]["9"]["accepted"])
        self.assertEqual(broken["items"]["9"]["report"]["status"], "failed")
        self.assertEqual(broken["items"]["10"]["report"]["status"], "pending")

    def test_symbol_cannot_reuse_different_signed_main(self):
        self.complete_main()
        self.item(10)
        self.close_item(self.args.symbol)
        originals = [consume.check_item(self.args, self.ledger(), pos) for pos in (9, 10)]
        originals[1]["public"][probe.JOB + ".0.2.0"]["downloadSha256"] = "f" * 64
        with patch.object(consume, "check_item", side_effect=originals):
            result = self.result()
        self.assertFalse(result["complete"])
        self.assertIn("签后主包", result["firstFailure"]["reason"])

    def test_preserve_actual_historical_prefix(self):
        self.complete_main()
        self.item(10)
        self.close_item(self.args.symbol)
        book = self.ledger()
        book.records[6]["createdAt"] = "2025-12-31T23:59:00Z"
        book.save()
        result = self.result()
        self.assertFalse(result["complete"])
        self.assertIn("历史记录", result["firstFailure"]["reason"])

    def test_unfinished_receipt_separates_acceptance_and_public_result(self):
        book = self.ledger()
        row = book.records[-1]
        folder = book.work / row["receipt"] / row["observation"]
        original = stable.load(folder / "result.json")
        for state, public, accepted_run, reason in (
                ("pending", "pending", True, "公开待核"),
                ("pending", "pending", False, "受理未证实"),
                ("matched", "verified", False, "归属待核"),
                ("conflict", "failed", True, "冲突"),
                ("conflict", "verified", False, "冲突")):
            with self.subTest(state=state, accepted=accepted_run):
                receipt = original | dict(status=state, accepted=accepted_run,
                    facts=original["facts"] | dict(success=accepted_run), public=original["public"] | dict(status=public))
                (folder / "receipt.json").write_bytes(stable.encoded(receipt["public"]))
                (folder / "result.json").write_bytes(stable.encoded(receipt))
                row.update(status=state, receiptSha256=sha256(folder / "result.json"))
                book.save()
                result = self.result()
                self.assertEqual(result["verifiedPrefix"], 8)
                self.assertFalse(result["complete"])
                item = result["items"]["9"]
                self.assertIs(item["accepted"], accepted_run)
                self.assertEqual(item["publicStatus"], public)
                self.assertIn(reason, item["report"]["reason"])
                self.assertEqual(item["report"]["status"], "failed" if state == "conflict" else "pending")
                self.assertEqual(bool(result["firstFailure"]), state == "conflict")

    def test_no_credential_proof_reuse_between_jobs(self):
        self.complete_main()
        self.item(10)
        self.close_item(self.args.symbol)
        self.assertTrue(self.result()["complete"])
        for src in ("login", "upload"):
            for dest in ("login", "upload"):
                with self.subTest(src=src, dest=dest):
                    symbol = self.args.symbol
                    self.close_item(symbol)
                    target = symbol / (dest + "-observation.txt")
                    target.write_bytes((self.args.main / (src + "-observation.txt")).read_bytes())
                    close = stable.load(symbol / "close.json")
                    close[dest]["sha256"] = sha256(target)
                    self.pin_close(symbol, close)
                    result = self.result()
                    self.assertFalse(result["complete"])
                    self.assertEqual(result["items"]["10"]["close"]["status"], "failed")
                    self.assertNotIn("reusedConsumption", result["items"]["10"])

    def test_credential_original_requires_own_run_and_basis(self):
        self.complete_main()
        entry = self.args.main
        close = stable.load(entry / "close.json")
        for text in ("无运行定位", "runId=123\n其他运行", "runId=" + close["login"]["runId"] + "\n"):
            with self.subTest(text=text):
                path = entry / "login-observation.txt"
                path.write_text(text)
                close["login"]["sha256"] = sha256(path)
                self.pin_close(entry, close)
                self.assertEqual(self.result()["items"]["9"]["close"]["status"], "failed")
