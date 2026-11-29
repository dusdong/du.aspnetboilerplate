from hashlib import sha1, sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r3_web_host import write_json
from r5_angular_user_error_candidate import (
    COMPONENT, FESM, TEMPLATE_PATH, candidate_side, source_inventory, stats_outputs, template_identity,
)
from verify import VerificationError


def blob(content):
    return sha1(f"blob {len(content)}\0".encode() + content).hexdigest()


class CandidateSourceTests(unittest.TestCase):
    def test_complete_tree_rejects_unrelated_template_path(self):
        with patch("r5_angular_user_error_candidate.git",
                   side_effect=[b"tree\n", f"M\t{TEMPLATE_PATH}\nM\tangular/other.ts\n".encode()]):
            with self.assertRaisesRegex(VerificationError, "完整模板树包含范围外改动"):
                template_identity("a" * 40)

    def test_complete_tree_rejects_original_tree(self):
        with patch("r5_angular_user_error_candidate.git", side_effect=[b"tree\n", b""]):
            with self.assertRaisesRegex(VerificationError, "完整模板树包含范围外改动"):
                template_identity("a" * 40)

    def test_public_tree_rejects_borrowed_source_and_extra_files(self):
        with TemporaryDirectory() as workspace:
            angular = Path(workspace)
            files = {"yarn.lock": b"locked-public", COMPONENT: b"candidate-source"}
            blobs = {name: blob(value) for name, value in files.items()}
            for name, content in files.items():
                (angular / name).parent.mkdir(parents=True, exist_ok=True)
                (angular / name).write_bytes(content)
            lock = sha256(files["yarn.lock"]).hexdigest()
            with patch("r5_angular_user_error_candidate.PUBLIC_LOCK", lock):
                source_inventory(angular, blobs, "public")
                extra = angular / "extra.ts"
                extra.write_bytes(b"unexpected")
                with self.assertRaisesRegex(VerificationError, "未知路径"):
                    source_inventory(angular, blobs, "public")
                extra.unlink()
                (angular / COMPONENT).write_bytes(b"old-source")
                with self.assertRaisesRegex(VerificationError, "与模板 Git 树不符"):
                    source_inventory(angular, blobs, "public")

    def test_verified_report_rejects_unpinned_contents_before_receiving_side(self):
        with TemporaryDirectory() as workspace:
            report = Path(workspace) / "report.json"
            write_json(report, {"status": "passed"})
            with self.assertRaisesRegex(VerificationError, "报告摘要不符"):
                candidate_side(report, "0" * 64, "pair")


class CandidateBuildTests(unittest.TestCase):
    def test_candidate_component_and_adapter_both_require_actual_script_bytes(self):
        with TemporaryDirectory() as workspace:
            angular = Path(workspace)
            stats = angular / "dist/stats.json"
            stats.parent.mkdir()
            output = {"chunk-ABC.js": {"bytes": 50, "inputs": {COMPONENT: {"bytesInOutput": 20},
                                                               FESM: {"bytesInOutput": 10}}}}
            write_json(stats, {"outputs": output})
            evidence = stats_outputs(angular, {"chunk-ABC.js": (50, "script-hash")})
            self.assertEqual({"sha256": "script-hash", "bytesInOutput": 20}, evidence["component"]["chunk-ABC.js"])
            with self.assertRaisesRegex(VerificationError, "构建统计与脚本实物不符"):
                stats_outputs(angular, {"chunk-ABC.js": (49, "other-hash")})
            output["chunk-ABC.js"]["inputs"][COMPONENT]["bytesInOutput"] = 0
            write_json(stats, {"outputs": output})
            with self.assertRaisesRegex(VerificationError, "component 的非零代码贡献"):
                stats_outputs(angular, {"chunk-ABC.js": (50, "script-hash")})
