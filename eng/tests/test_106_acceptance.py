"""合成两账、旧格式报告与关闭依据。沿用旧夹具的外部取证和托管替身。"""

import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import stable_106_acceptance as acceptance
    import stable_106_consume as consume
    import publish_106_stable as stable
    import test_106_consume as component
    import simulate_106_disposition as model
    import test_release_pair as pair
    from existing_106_proof import digest, read
    from verify import sha256, VerificationError
finally:
    del sys.path[:2]


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        case = self.case = pair.PairTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        book = case.ledger()
        core = book.records[0]
        folder = case.work / core["receipt"] / core["observation"]
        receipt = stable.load(folder / "result.json")
        receipt["public"]["main"] = dict(downloadSha256="a" * 64)
        (folder / "receipt.json").write_bytes(stable.encoded(receipt["public"]))
        (folder / "result.json").write_bytes(stable.encoded(receipt))
        core["receiptSha256"] = sha256(folder / "result.json")
        book.save()
        self.enterContext(patch.object(pair.pair, "PREFIX_SHA", digest(stable.encoded(stable.load(case.path)))))
        case.prepare_links()
        case.link(5)
        case.link(6)
        case.seed(7, login="107")
        case.seed(8, login="108")
        self.root = case.root
        sample = self.sample = component.HandoffTests()
        sample.work, sample.path, sample.release, sample.root = case.work, case.path, case.release, case.root
        previous = consume.report.public.verify_downloads

        def downloads(root, binding, observation):
            name = binding["subject"]["packageId"]
            if name not in (consume.probe.JOB, consume.probe.MAIL):
                return previous(root, binding, observation)
            sample.archives = {consume.probe.CORE: "a" * 64,
                               name: ("b" if name == consume.probe.JOB else "c") * 64}
            return sample.downloads(root, binding, observation)

        self.enterContext(patch.object(consume.report.public, "verify_downloads", downloads))
        self.enterContext(patch.object(consume, "read", side_effect=lambda path, expected:
            stable.encoded(dict(packages=sample.release.packages)) if path.name == "manifest.json" else read(path, expected)))
        self.enterContext(patch.object(consume.probe, "inspect", side_effect=sample.inspect))
        self.entries = {}
        self.index = self.root / "index.json"
        self.add(9)

    def add(self, n):
        sample = self.sample
        main = n % 2 == 1
        if main:
            name = consume.component(sample.release, n)
            sample.archives = {consume.probe.CORE: "a" * 64, name: ("b" if n == 9 else "c") * 64}
            sample.args = SimpleNamespace(main=self.root / str(n), symbol=self.root / str(n + 1))
        sample.item(n)
        args = sample.args
        row = self.entries[str(n)] = dict(report=str(n), missingDisposition=None)
        if main:
            sample.complete_main()
            row.update(reportSha256=args.main_sha256, consumption=args.receipt.name,
                       consumptionSha256=args.receipt_sha256, closeSha256=args.main_close)
        else:
            sample.close_item(args.symbol)
            row.update(reportSha256=args.symbol_sha256, closeSha256=args.symbol_close)
        self.case.labels.update(self.case.ledger().expected_labels())

    def options(self):
        book = self.case.ledger()
        index = dict(schemaVersion=1, inventorySha256=stable.INDEX_SHA, ledgerSha256=book.ledger_sha,
                     pairLedgerSha256=book.pair.ledger_sha, items=self.entries)
        self.index.write_bytes(stable.encoded(index))
        return SimpleNamespace(acceptance=self.index, acceptance_sha256=sha256(self.index), evidence_root=self.root,
                               ledger_sha256=book.ledger_sha, pair_ledger_sha256=book.pair.ledger_sha)

    def result(self):
        data = acceptance.review(self.case.ledger(), self.options())
        self.assertFalse(data["actionsAllowed"])
        self.assertNotIn(str(self.root), json.dumps(data))
        self.assertNotIn("实测记录", json.dumps(data, ensure_ascii=False))
        return data

    def test_evidence_gap_must_be_attributed(self):
        row = self.entries["9"]
        row["closeSha256"] = None
        data = self.result()
        self.assertEqual(data["verifiedPrefix"], 9)
        self.assertEqual(data["firstBlock"]["reason"], "NO_RECORD")
        self.assertEqual(data["firstUnclosed"]["missing"], ["close"])
        self.assertIsNone(data["reviewCandidate"])
        note = self.root / "review"
        note.write_text("709 509 未见对应实际处置")
        row["missingDisposition"] = dict(reference=note.name, sha256=sha256(note), runs={"upload": "509"})
        self.assertEqual(self.result()["firstUnclosed"]["missing"], ["upload.disposition", "close"])
        row["missingDisposition"]["runs"].update(login="709")
        self.assertEqual(self.result()["firstUnclosed"]["missing"], ["login.disposition", "upload.disposition", "close"])
        row["missingDisposition"]["runs"]["login"] = "509"
        with self.assertRaises(VerificationError):
            self.result()

    def test_replay_across_components_and_revision_boundary(self):
        for n in (9, 10, 11, 12):
            if n != 9:
                self.add(n)
            closed = self.result()
            self.assertTrue(closed["complete"], closed)
            self.assertEqual(self.result(), closed)
            self.assertEqual(closed["checkedRange"], {"from": 9, "through": n})
            if n % 2 == 0:
                self.assertEqual(closed["items"][str(n)]["reusedConsumption"],
                                 self.entries[str(n - 1)]["consumptionSha256"])
            if n < 12:
                self.assertEqual(closed["reviewCandidate"]["sequence"], n + 1)
            else:
                self.assertIsNone(closed["reviewCandidate"])
                self.assertEqual(closed["firstBlock"]["reason"], "REVISION_REFERENCE_REQUIRED")
            with patch.dict(self.entries[str(n)], closeSha256=None):
                pending = self.result()
                self.assertEqual(pending["firstUnclosed"]["sequence"], n)
                self.assertIsNone(pending["reviewCandidate"])
        self.entries["10"]["closeSha256"] = None
        pending = self.result()
        self.assertEqual((pending["verifiedPrefix"], pending["firstUnclosed"]["sequence"]), (12, 10))

    def test_wrong_scope_clock_or_observation(self):
        path = self.root / "9/close.json"
        close = stable.load(path)
        for change in (dict(authorized=False), dict(outsideWrites=1), dict(historyUnchanged=False),
                       dict(applicable=False), dict(login=close["upload"]),
                       dict(upload=close["upload"] | dict(observedAt="2025-12-31T23:59:59Z")),
                       dict(login=close["login"] | dict(observedAt="2999-01-01T00:00:00Z")),
                       dict(login=close["login"] | dict(observation="policyUpperBound"))):
            with self.subTest(change=change):
                path.write_bytes(stable.encoded(close | change))
                self.entries["9"]["closeSha256"] = sha256(path)
                data = self.result()
                self.assertTrue(data["failed"])
                self.assertIsNone(data["reviewCandidate"])
        close["login"]["observation"] = "revoked"
        path.write_bytes(stable.encoded(close))
        self.entries["9"]["closeSha256"] = sha256(path)
        self.assertEqual(self.result()["items"]["9"]["credentials"]["login"]["disposition"], "revoked")

    def test_untrusted_or_changed_material(self):
        link = self.root / "link"
        link.symlink_to(self.root / "9")
        for name in ("../9", str(self.root / "9"), "link", "9/.", "9//other"):
            with patch.dict(self.entries["9"], report=name), self.assertRaises(VerificationError):
                self.result()
        with patch.dict(self.entries, {"10": self.entries["9"]}), self.assertRaises(VerificationError):
            self.result()
        args = self.options()
        self.index.write_text('{"items":{}, "items":{}}')
        with self.assertRaises(VerificationError):
            acceptance.review(self.case.ledger(), args)
        args.acceptance_sha256 = sha256(self.index)
        with self.assertRaises(VerificationError):
            acceptance.review(self.case.ledger(), args)
        (self.root / "9/scope.txt").write_text("撤销")
        self.assertTrue(self.result()["failed"])

    def command(self, n=10):
        args = self.options()
        options = ["--acceptance", self.index, "--acceptance-sha256", args.acceptance_sha256,
                   "--ledger-sha256", args.ledger_sha256, "--pair-ledger-sha256", args.pair_ledger_sha256,
                   "--evidence-root", self.root]
        draft = self.case.invoke("plan", "--archive", self.case.names[n - 1], "--login-run", str(900 + n),
            "--tag-commit", "2" * 40, "--tag-object", "3" * 40, "--workflow-commit", "1" * 40,
            "--draft-id", "200", "--asset-id", str(300 + n), *options, cli=stable.main)
        self.assertEqual(json.loads(draft)["acceptance"]["acceptanceSha256"], args.acceptance_sha256)
        self.start = len(self.case.calls)
        self.enterContext(patch.object(stable.Release, "gate"))
        return [*self.case.submit_args(draft), *options]

    def test_recheck_under_lock_before_record(self):
        args = self.command()
        original = sha256(self.case.path)

        def drift(*_):
            with self.assertRaises(BlockingIOError), pair.existing.locked(self.case.work):
                self.fail("应持有写锁")
            (self.root / "9/scope.txt").write_text("已撤销")

        stable.Release.gate.side_effect = drift
        self.case.invoke("submit", *args, cli=stable.main, code=1)
        stable.Release.gate.assert_called_once()
        self.assertEqual(self.case.calls[self.start:], [])
        self.assertEqual(sha256(self.case.path), original)

    def test_changed_ledger_or_approval_never_starts(self):
        args = self.command()
        self.case.path.write_bytes(self.case.path.read_bytes() + b" ")
        self.case.invoke("submit", *args, cli=stable.main, code=1)
        stable.Release.gate.assert_not_called()
        self.assertEqual(self.case.calls[self.start:], [])
        self.assertEqual(self.case.ledger().verified_prefix(), 9)

    def test_lost_index_after_intent_never_dispatches(self):
        args = self.command()
        save = stable.Ledger.save

        def stop(book):
            save(book)
            self.index.rename(self.root / "revoked")

        with patch.object(stable.Ledger, "save", stop):
            self.case.invoke("submit", *args, cli=stable.main, code=1)
        self.assertEqual(self.case.calls[self.start:], [])
        self.case.invoke("submit", *args, cli=stable.main, code=1)
        pending = self.result()
        self.assertEqual(pending["firstBlock"]["reason"], "INTENT")
        self.assertEqual(pending["firstUnclosed"]["sequence"], 10)
        self.assertIsNone(pending["reviewCandidate"])

    def test_bound_approval_and_restart(self):
        args = self.command()
        self.case.invoke("submit", *args, cli=stable.main)
        self.assertEqual(self.case.calls[self.start:], ["POST", "PATCH"])
        entry = self.case.ledger().records[-1]
        self.assertNotIn("acceptance", entry["binding"])
        self.assertEqual(entry["acceptance"]["acceptanceSha256"], sha256(self.index))
        self.index.rename(self.root / "unavailable")
        self.case.invoke("reconcile", "--archive", self.case.names[9], cli=stable.main, code=2)
        self.assertEqual(self.case.ledger().records[-1]["status"], "pending")
        self.assertEqual(self.case.calls[self.start:], ["POST", "PATCH"])


class IsolatedCredentialTests(unittest.TestCase):
    def setUp(self):
        sample = self.sample = component.HandoffTests()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        self.report = stable.load(sample.args.main / "report.json")
        sample.complete_main()
        sample.args.main_close = None
        self.rules = dict(version="simulation-v1", issuer=False, historical=False)
        self.proof = {role: dict(exchange=model.exchange(self.report, role), conflict=False, source="policy",
                          checked=["review"], unknown=["expiresAt", "observation"],
                          policy=self.report[role]["credential"]["policyUpperBound"]) for role in acceptance.ROLES}
        self.at = "2026-01-01T02:05:00Z"

    def simulate(self, **kwargs):
        options = dict(rules=self.rules, approved_rules=model.pin(self.rules), review_utc=self.at,
                       trusted=True, decision=None, approved_decision=None, close=None, approved_close=None)
        result = model.simulate(self.report, self.sample.args.receipt_sha256, self.proof, **(options | kwargs))
        self.assertFalse(result["actionsAllowed"])
        return result

    def decide(self, overrides=None):
        record = self.simulate()["record"]
        decision = dict(record=record, roles=list(acceptance.ROLES), reason="仅模拟历史来源局限",
                        validThrough="2026-01-01T03:00:00Z", revoked=False) | (overrides or {})
        close = dict(record=record, decision=model.pin(decision), authorized=True, outsideWrites=0,
                     historyUnchanged=True, applicable=True)
        return dict(decision=decision, approved_decision=model.pin(decision), close=close,
                    approved_close=model.pin(close))

    def test_issuer_elapsed_is_not_disposition_under_current_rules(self):
        for role in acceptance.ROLES:
            self.proof[role] = dict(exchange=model.exchange(self.report, role), source="issuer",
                                    conflict=False, expiresAt=self.at)
        for when, elapsed in (("2026-01-01T02:04:59.999999Z", False), (self.at, True)):
            with self.subTest(when=when):
                result = self.simulate(review_utc=when)
                self.assertFalse(result["simulatedClosed"])
                for role in acceptance.ROLES:
                    self.assertEqual(result["roles"][role], dict(evidence="B", elapsed=elapsed, eligible=False))
        with patch.dict(self.proof["upload"]["exchange"], jobId="wrong"), self.assertRaises(VerificationError):
            self.simulate()

    def test_issuer_boundary_and_conflicting_sources(self):
        for role in acceptance.ROLES:
            self.proof[role] = dict(exchange=model.exchange(self.report, role), source="issuer", conflict=False,
                                    expiresAt=self.at)
        self.assertFalse(self.simulate()["roles"]["login"]["eligible"])
        self.rules["issuer"] = True
        before = self.simulate(review_utc="2026-01-01T02:04:59.999999Z")
        self.assertFalse(before["roles"]["upload"]["eligible"])
        self.assertTrue(self.simulate()["roles"]["upload"]["eligible"])
        for change in (dict(expiresAt="2025-12-31T23:59:59Z"), dict(expiresAt=None),
                       dict(policy="other"), dict(conflict=True), dict(source="unknown"),
                       dict(exchange=model.exchange(self.report, "login"))):
            with patch.dict(self.proof["upload"], change), self.assertRaises(VerificationError):
                self.simulate()
        with self.assertRaises(VerificationError):
            self.simulate(trusted=False)

    def test_historical_decision_and_separate_close(self):
        original = self.sample.result()
        self.assertFalse(original["complete"])
        self.assertTrue(self.simulate()["roles"]["login"]["elapsed"])
        self.assertFalse(self.simulate()["roles"]["login"]["eligible"])
        with self.assertRaises(VerificationError):
            self.simulate(**self.decide())
        self.rules["historical"] = True
        self.assertFalse(self.simulate(**self.decide(dict(roles=["login"])))["simulatedClosed"])
        options = self.decide()
        self.assertFalse(self.simulate(**(options | dict(close=None)))["simulatedClosed"])
        self.assertTrue(self.simulate(**options)["simulatedClosed"])
        self.assertEqual(original, self.sample.result())
        self.assertEqual(model.pin(self.report), self.sample.args.main_sha256)
        for change in (dict(revoked=True), dict(validThrough="2026-01-01T00:00:00Z")):
            with self.assertRaises(VerificationError):
                self.simulate(**self.decide(change))
        for change in (dict(approved_decision=None), dict(approved_close=None), dict(approved_rules=None)):
            with self.assertRaises(VerificationError):
                self.simulate(**(options | change))
        with patch.dict(self.report["binding"], sequence=10), self.assertRaises(VerificationError):
            self.simulate(**self.decide())
        with patch.dict(self.report["upload"], runId="999"), self.assertRaises(VerificationError):
            self.simulate(**options)
        with patch.dict(self.proof["login"], conflict=True), self.assertRaises(VerificationError):
            self.simulate(**options)
        with patch.dict(self.report["binding"], scope="stable-106-publishing"), self.assertRaises(VerificationError):
            self.simulate(**options)


if __name__ == "__main__":
    unittest.main()
