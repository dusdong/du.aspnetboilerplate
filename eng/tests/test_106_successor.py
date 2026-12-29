"""使用两套独立夹具固定后继阻断。只改临时双账，禁止调用实际托管服务。"""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import publish_106_stable as stable
    import stable_106_acceptance as gate
    import stable_106_consume as consume
    import stable_106_continue as continuation
    import stable_106_issuer as issuer
    import stable_106_preflight as preflight
    import test_106_recover as recovery
    import test_release_pair as pair
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]


def snapshot(root):
    return {p.relative_to(root): sha256(p) for p in root.rglob("*") if p.is_file()}


class SuccessorTests(unittest.TestCase):
    def test_closed_recovery_remains_terminal(self):
        sample = recovery.RecoveryTests()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        sample.approve()
        sample.process("submit")
        sample.complete()
        sample.targets = [sample.verified()]
        sample.reconcile(0)
        decision = sample.close(sample.report())
        sample.reboot(10, decision)
        book = sample.case.ledger()
        self.assertTrue(book.complete_prefix())
        self.assertEqual(book.records[-1]["unsent"]["prior"], sample.u.row)
        # 版本 2 的夹具只写隔离索引。进入各读者后核实原址所有文件不变。
        options = sample.u.base.options()
        before = snapshot(sample.root)
        fields = sample.u.binding | dict(fileName=sample.case.names[10], loginRun="1111", assetId="311")
        with self.assertRaisesRegex(VerificationError, "专用恢复不授权后件"):
            book.plan(fields, None, inputs=options)
        with self.assertRaisesRegex(VerificationError, "专用恢复不产生后件准入"):
            gate.prerequisite(book, 11, options)
        with self.assertRaisesRegex(VerificationError, "两账原始清单不符"):
            continuation.review(book, options, live=False)
        self.assertEqual(sample.sent, ["POST", "PATCH"])
        self.assertEqual(snapshot(sample.root), before)

        # 在一次性夹具里伪追加。尚未实施后缀接入，账本重开必须先拒绝原恢复行不再位于末尾。
        state = stable.load(sample.path)
        state["records"].append(dict(status="intent"))
        stable.write_durable_json(sample.path, state)
        damaged = snapshot(sample.root)
        with self.assertRaisesRegex(VerificationError, "专用恢复只适用于原第十件"):
            sample.case.ledger()
        self.assertEqual(snapshot(sample.root), damaged)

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
