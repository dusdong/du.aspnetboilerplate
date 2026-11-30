"""编辑用户重名后的现场判定回归。"""

from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_edit_user_error import BASE, candidate, check_put_pair, check_sample, check_sql_continuity, template_identity
from verify import VerificationError


class TemplateIdentityTests(unittest.TestCase):
    def test_complete_tree_identity_accepts_empty_and_documentation_only_diffs(self):
        for diff in (b"", b"M\tangular/README.md\n"):
            with self.subTest(diff=diff):
                tree = "1" * 40
                readme = "2" * 40
                backend = "3" * 40
                rows = (f"100644 blob {readme}\tangular/README.md\0"
                        f"100644 blob {backend}\taspnet-core/README.md\0")
                git_results = {
                    ("cat-file", "-t", tree): b"tree\n",
                    ("diff", "--name-status", "--no-renames", BASE, tree): diff,
                    ("ls-tree", "-r", "-z", tree): rows.encode(),
                }
                with patch("r5_angular_edit_user_error.git", side_effect=lambda *args: git_results[args]):
                    identity, angular = template_identity(tree)
                self.assertEqual(identity, {
                    "baseCommit": BASE, "tree": tree, "changes": diff.decode().splitlines(),
                    "files": {
                        "angular/README.md": {"mode": "100644", "kind": "blob", "object": readme},
                        "aspnet-core/README.md": {"mode": "100644", "kind": "blob", "object": backend},
                    },
                })
                self.assertEqual(angular, {"README.md": readme})


class EditUserEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.values = {"name": "Seed", "surname": "User", "userName": "control",
                       "emailAddress": "seed@example.invalid", "isActive": True}
        self.names = ["Admin", "Role A", "Role B"]
        self.sample = {"sameForm": True, "connected": True, "fields": self.values.copy(),
                       "save": {"label": "Save", "disabled": False},
                       "cancel": {"label": "Cancel", "disabled": False},
                       "options": [{"name": name, "checked": name == "Role B"} for name in self.names]}
        self.first = self.values | {"id": 42, "roleNames": ["ROLE_B"], "creationTime": "2000-02-03T04:05:06Z"}
        self.second = self.first | {"userName": "retry"}

    def test_original_form_keeps_only_role_b_and_ready_footer(self):
        check_sample(self.sample, self.values, self.names, "Role B")
        for label in ("save", "cancel"):
            self.sample[label]["disabled"] = True
        check_sample(self.sample, self.values, self.names, "Role B", pending=True)

    def test_first_ready_sample_rejects_replaced_form_or_disabled_button(self):
        for change in ("sameForm", "connected", "save", "cancel"):
            with self.subTest(change=change):
                actual = deepcopy(self.sample)
                if change in ("sameForm", "connected"):
                    actual[change] = False
                else:
                    actual[change]["disabled"] = True
                with self.assertRaises(VerificationError):
                    check_sample(actual, self.values, self.names, "Role B")

    def test_role_catalog_rejects_missing_unchecked_role_and_extra_checked_role(self):
        missing, extra = deepcopy(self.sample), deepcopy(self.sample)
        missing["options"].pop(0)
        extra["options"][1]["checked"] = True
        for actual in (missing, extra):
            with self.subTest(options=actual["options"]), self.assertRaises(VerificationError):
                check_sample(actual, self.values, self.names, "Role B")

    def test_put_pair_accepts_only_username_change(self):
        self.assertEqual(check_put_pair(self.first, self.second, 42, "ROLE_B", "control", "retry"), ["userName"])

    def test_put_pair_rejects_extra_changed_field_and_shared_wrong_identity(self):
        for invalid in ({"name": "Other"}, {"creationTime": "2001-02-03T04:05:06Z"}, {"extra": False}):
            with self.subTest(invalid=invalid), self.assertRaises(VerificationError):
                check_put_pair(self.first, self.second | invalid, 42, "ROLE_B", "control", "retry")
        for invalid in ({"id": 31}, {"roleNames": ["ROLE_A", "ROLE_B"]}):
            with self.subTest(invalid=invalid), self.assertRaises(VerificationError):
                check_put_pair(self.first | invalid, self.second | invalid, 42, "ROLE_B", "control", "retry")

    def test_sql_requires_preserved_control_and_all_tenant_ids_including_deleted(self):
        baseline = {"target": [{"id": 42, "role": "A"}], "control": [{"id": 43, "role": None}],
                    "tenantUsers": [{"id": 42, "isDeleted": False}, {"id": 43, "isDeleted": False},
                                    {"id": 44, "isDeleted": True}]}
        observed = {name: deepcopy(baseline) for name in ("before", "conflict", "final")}
        observed["final"]["target"][0]["role"] = "B"
        check_sql_continuity(observed)
        for phase, category, replacement in (
            ("conflict", "target", [{"id": 42, "role": "B"}]),
            ("final", "control", [{"id": 43, "role": "B"}]),
            ("final", "tenantUsers", baseline["tenantUsers"][:-1]),
        ):
            with self.subTest(phase=phase, category=category), self.assertRaises(VerificationError):
                check_sql_continuity(observed | {phase: observed[phase] | {category: replacement}})

    def test_candidate_report_digest_mismatch_stops_before_using_artifacts(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "report.json"
            path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(VerificationError, "准备报告摘要不符"):
                candidate(path, "0" * 64)


if __name__ == "__main__":
    unittest.main()
