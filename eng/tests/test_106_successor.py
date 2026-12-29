"""退役专用恢复后仍拒绝旧记录和越序操作。只改临时双账，禁止调用实际托管服务。"""

from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import publish_106_stable as stable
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
