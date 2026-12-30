"""退役专用恢复后仍拒绝旧记录和越序操作。只改临时双账，禁止调用实际托管服务。"""

from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import inspect_106_component as inspection
    import publish_106_stable as stable
    import successor_106_fixture as fixture
    import stable_106_acceptance as gate
    import stable_106_consume as consume
    import stable_106_issuer as issuer
    import stable_106_preflight as preflight
    import test_release_pair as pair
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]


def snapshot(root):
    return {p.relative_to(root): sha256(p) for p in root.rglob("*") if p.is_file()}


class SuccessorTests(unittest.TestCase):
    def test_pair_replay_requires_matching_receipt_and_local_sources(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            entry = dict(baseCommit="1" * 40)
            inputs = dict(files={inspection.tools.CLASSIC: {"src/Abp.MailKit/EmailExtensions.cs": "0" * 64}})
            pair_data = ("sample", entry, None, None, inputs)
            with patch.object(subprocess, "check_output", return_value=b"wrong"), \
                    self.assertRaisesRegex(VerificationError, "生产提交源码"):
                inspection.sources(consume.probe.MAIL, pair_data)
            pin = fixture.put(root / "proof.json", dict(receiptSha256="1" * 64))
            args = SimpleNamespace(command="replay", proof=root, proof_sha256=pin, sequence=11, bundle=root,
                                   receipt=root, receipt_sha256="2" * 64)
            with patch.object(inspection, "frozen", return_value=(consume.probe.MAIL, pair_data)), \
                    patch.object(consume, "consumption", return_value={}), \
                    patch.object(subprocess, "Popen", side_effect=AssertionError), \
                    self.assertRaisesRegex(VerificationError, "其他消费回执"):
                inspection.execute(args)

    def test_retired_command_cannot_start_release(self):
        with patch.object(stable, "Release", side_effect=AssertionError("不得进入发行器")), redirect_stderr(StringIO()):
            for phase in ("review", "before", "after", "submit"):
                self.assertEqual(stable.main(["recover-unsent", phase, "--work", "."]), 1)

    def test_retired_marker_or_row_stops_ordinary_ledger(self):
        sample = pair.PairTests()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        sample.prepare_links()
        sample.link(5)
        sample.link(6)
        for n in range(7, 11):
            sample.seed(n, login=str(100 + n))
        marker = sample.root / "unsent-10.json"
        marker.write_text("{}")
        before = snapshot(sample.root)
        with self.assertRaisesRegex(VerificationError, "旧版专用恢复标记"):
            sample.ledger()
        self.assertEqual(snapshot(sample.root), before)

        marker.unlink()
        state = stable.load(sample.path)
        state["records"][9]["unsent"] = {}
        stable.write_durable_json(sample.path, state)
        before = snapshot(sample.root)
        with self.assertRaisesRegex(VerificationError, "旧版专用恢复行"):
            sample.ledger()
        self.assertEqual(snapshot(sample.root), before)

    def test_revision_links_do_not_admit_fifteenth(self):
        # 沿用普通历史，不伪造已兼容专用恢复的正例。
        sample = pair.PairTests()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        sample.prepare_links()
        sample.link(5)
        sample.link(6)
        for n in range(7, 13):
            sample.seed(n, login=str(100 + n))
        for n in (13, 14):
            pair.fixture.Session(sample, n, "seal").complete()
            self.assertEqual(sample.ledger().verified_prefix(), n - 1)
            pair.fixture.Session(sample, n, "link").complete()
            book = sample.ledger()
            self.assertEqual(book.verified_prefix(), n)
            self.assertEqual(book.records[-1]["recordType"], "revisionReference")
            self.assertEqual(book.records[-1]["entryKey"], pair.existing.KEYS[n])
            with self.assertRaisesRegex(VerificationError, "原观测附件禁止"):
                book.release.permit_new(n)

        before = snapshot(sample.root)
        args = SimpleNamespace(work=sample.work, sequence=15, login_run=None)
        report = {}
        fields = book.records[0]["binding"] | dict(fileName=sample.names[14], loginRun="1115", assetId="315")
        with patch.object(stable.Release, "check_login", side_effect=AssertionError("不得查询登录")), \
                patch.object(stable, "github_write", side_effect=AssertionError("不得派发")):
            with self.assertRaisesRegex(VerificationError, "未定义后续件验收规则"):
                preflight.candidate(args, report)
            self.assertEqual((report["verifiedPrefix"], report["firstBlock"], report["stage"]), (14, 15, "acceptance"))
            with self.assertRaisesRegex(VerificationError, "未定义后续件验收规则"):
                book.plan(fields, None, inputs=args)
        self.assertEqual(snapshot(sample.root), before)

    def test_remaining_items_cannot_reuse_scoped_tools(self):
        release = stable.Release()
        self.assertEqual(len(release.items), 52)
        for n, name in enumerate(release.items, 1):
            if n < 15:
                continue
            with self.subTest(sequence=n, name=name):
                self.assertIsNone(release.workflow_transition(dict(fileName=name)))
                with self.assertRaisesRegex(VerificationError, "期限规则仅限原三件"):
                    issuer.identity(dict(sequence=n), "login")
                with self.assertRaisesRegex(VerificationError, "序号或冻结件键不符"):
                    consume.component(release, n)


class RestartTests(unittest.TestCase):
    def test_current_v2_index_still_rejects_recovered_history(self):
        # 除第三版格式不兼容，还要验证第二版即便按当前十行生成也不能接管恢复。
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for label, pin, trust in fixture.stages(root):
                if label == "closed10":
                    break
            self.assertEqual(label, "closed10")
            current = stable.load(root / "successor.json", pin)
            old = stable.load(root / "prior.json")
            path = root / "current-v2.json"
            pin = fixture.put(path, old | dict(ledgerSha256=current["ledgerSha256"], items=current["items"]))
            args = SimpleNamespace(acceptance=path, acceptance_sha256=pin, ledger_sha256=current["ledgerSha256"],
                                   pair_ledger_sha256=current["pairLedgerSha256"], evidence_root=root,
                                   work=root / "ledger", sequence=11, login_run=None)
            status = {}
            before = snapshot(root)
            with fixture.isolated(root, trust), self.assertRaisesRegex(VerificationError, "两账原始清单不符"):
                preflight.candidate(args, status)
            self.assertEqual((status["stage"], status["verifiedPrefix"], status["firstBlock"]), ("acceptance", 10, 11))
            self.assertEqual(before, snapshot(root))

    def restart(self, root, pins, *, code=0):
        index, trust = pins
        command = [sys.executable, "-ESB", fixture.__file__, str(root), trust, index]
        result = subprocess.run(command, capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr.decode())
        if code:
            self.assertFalse(result.stdout)
            self.assertTrue(result.stderr.decode().startswith("隔离复核停止"), result.stderr.decode())
            return
        return result.stdout

    def test_no_ambiguous_input_or_command(self):
        for argv in ([], ["submit"], ["--root", ".", "--root", ".", "--index", "i", "--index-sha256", "x"]):
            with redirect_stderr(StringIO()), patch.object(fixture.reader, "_review", side_effect=AssertionError):
                self.assertEqual(fixture.reader.main(argv), 2)

    def test_staged_restarts(self):
        for unknown in (None, 11, 12):
            with TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                last = None
                for name, pin, trust in fixture.stages(root, unknown=unknown):
                    stage, n = name[:-2], int(name[-2:])
                    if unknown and stage != "unknown":
                        continue
                    with self.subTest(name=name):
                        before = snapshot(root)
                        raw = self.restart(root, (pin, trust))
                        self.assertEqual(self.restart(root, (pin, trust)), raw)
                        self.assertEqual(snapshot(root), before)
                        result = json.loads(raw)
                        self.assertEqual(result["target"], "isolated")
                        self.assertFalse(result["actionsAllowed"] or result["externalReads"] or result["externalWrites"])
                        self.assertIsNone(result["reviewCandidate"])
                        self.assertEqual(result["exception"]["status"], "closed-by-exception")
                        self.assertFalse(result["exception"]["complete"])
                        self.assertEqual(result["items"]["9"]["credentials"]["login"]["disposition"], "missing")
                        self.assertEqual(result["recoveryRegistered"], name != "failure10")
                        item = result["items"][str(n)]
                        self.assertEqual(item["stage"], stage)
                        verified = stage in ("verified", "closed")
                        self.assertEqual(result["verifiedPrefix"], n if verified else n - 1)
                        self.assertEqual(result["firstBlock"], n + int(verified))
                        if stage == "closed":
                            self.assertIsNone(result["firstUnclosed"])
                            self.assertEqual(item["historicalClose"], "verified")
                            self.assertEqual(item["close"]["status"], "unchecked")
                            if n % 2 == 0:
                                self.assertEqual(item["reusedConsumption"],
                                    result["items"][str(n - 1)]["consumption"]["receiptSha256"])
                        else:
                            self.assertEqual(result["firstUnclosed"]["sequence"], n)
                        if stage in ("intent", "unknown"):
                            self.assertIsNone(item["accepted"])
                        else:
                            self.assertIs(item["accepted"], stage != "failure")
                        if name == "closed10":
                            with fixture.isolated(root, trust):
                                book = stable.Ledger(stable.Release(), root / "ledger")
                                args = SimpleNamespace(acceptance=root / "successor.json", acceptance_sha256=pin,
                                    ledger_sha256=book.ledger_sha, pair_ledger_sha256=book.pair.ledger_sha,
                                    evidence_root=root)
                                with self.assertRaises(VerificationError):
                                    gate.prerequisite(book, 11, args)
                                with self.assertRaises(VerificationError):
                                    fixture.retry.original(book, args)
                        if n > 10:
                            with fixture.isolated(root, trust):
                                book = stable.Ledger(stable.Release(), root / "ledger")
                                self.assertEqual(len(book.records), n)
                                with self.assertRaisesRegex(VerificationError, "只可查证"):
                                    fixture.retry.original(book, None)
                        if last and name == "intent11":
                            self.restart(root, last, code=1)
                        last = (pin, trust)
                self.assertEqual(name, "unknown" + str(unknown) if unknown else "closed12")
                if unknown is None:
                    self.faults(root, pin, trust)

    def faults(self, root, pin, trust):
        index = root / "successor.json"
        ledger = root / "ledger/ledger.json"
        original = stable.load(index)
        state = stable.load(ledger)
        pristine = snapshot(root)
        for name in ("revoked", "10/conflict", "unsent-10.json", "diagnosis/stop"):
            marker = root / name
            marker.touch()
            with self.subTest(marker=name):
                self.restart(root, (pin, trust), code=1)
            marker.unlink()
        for name in ("failure.json", "jobs.json", "diagnosis/after.json", "9/report.json", "10/issuer.json",
                     "11/approval.json", "retry-11/receipt.json", "12/sources/document-00.cs", "check-12.json",
                     stable.PAIR_ROOT + "/ledger.json"):
            path = root / name
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with self.subTest(changed=name):
                self.restart(root, (pin, trust), code=1)
            path.write_bytes(raw)
        for name, rows in (
                ("truncated", state["records"][:10]),
                ("extra", state["records"] + [state["records"][-1]]),
                ("swapped", state["records"][:10] + state["records"][10:][::-1]),
                ("duplicate", state["records"][:10] + [state["records"][9]]),
                ("unsent", state["records"][:9] + [state["records"][9] | dict(unsent={})])):
            stable.write_durable_json(ledger, state | dict(records=rows))
            changed = fixture.put(index, original | dict(ledgerSha256=sha256(ledger)))
            with self.subTest(rows=name):
                self.restart(root, (changed, trust), code=1)
        stable.write_durable_json(ledger, state)
        for change in (dict(closures={}), dict(attempts=original["attempts"] | {"12": "10"}),
                       dict(items=original["items"] | {"11": original["items"]["10"]})):
            changed = fixture.put(index, original | change)
            self.restart(root, (changed, trust), code=1)
        fixture.put(index, original)
        self.assertEqual(snapshot(root), pristine)
        for path in (ledger, root / stable.PAIR_ROOT / "ledger.json"):
            replay = fixture.chain.replay

            def drift(*args):
                result = replay(*args)
                path.touch()
                return result

            with fixture.isolated(root, trust), patch.object(fixture.chain, "replay", drift), \
                    self.assertRaisesRegex(VerificationError, "复核期间输入发生变化"):
                fixture.reader._review(root, index, pin)
