"""区分历史 Git 映射、工作树归档和本地补丁。"""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from next_major_archive import FRAMEWORK_10_6_ARCHIVE_MAPPING, checked_archive_bytes
from next_major_public_consumer import mapping_direct
from verify import ROOT
from verify_next_major_consumer import NextMajorRun, PRODUCTION_MAPPING_SHA256
from verify_preview_handoff import archived_mapping, FRAMEWORK_10_6_MAPPING
from verify_servicing_consumer import ServicingRun


class ServicingTests(unittest.TestCase):
    def test_frozen_git_path_and_archive(self):
        path = ROOT / FRAMEWORK_10_6_ARCHIVE_MAPPING
        payload = checked_archive_bytes(path, PRODUCTION_MAPPING_SHA256)
        # CI 仅检出当前提交。固定历史对象的实取由完整克隆验收。
        commit = "bd0fea6cd4ec4724dc45858b3192003f613a4986"
        with patch("verify_preview_handoff.git", return_value=payload) as git:
            archived_mapping(ROOT, commit, FRAMEWORK_10_6_MAPPING)
            git.assert_called_once_with(ROOT, "show", f"{commit}:{FRAMEWORK_10_6_MAPPING}")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            checked_archive_bytes(path, "0" * 64)

    def test_batch_versions(self):
        self.assertEqual(NextMajorRun.sqlite_version, "10.0.15")
        pins = mapping_direct(ServicingRun.version, ServicingRun.sqlite_version)
        self.assertEqual(pins["Microsoft.EntityFrameworkCore.Sqlite"], "10.0.16")
        self.assertEqual(pins["Du.Abp.AutoMapper"], pins["Du.Abp.ZeroCore"])
        self.assertNotEqual(NextMajorRun.version, pins["Du.Abp.ZeroCore"])
