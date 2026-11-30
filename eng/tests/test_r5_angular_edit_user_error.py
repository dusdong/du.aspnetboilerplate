"""编辑用户重名后的现场判定回归。"""

from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_edit_user_error import (
    BASE, GET, PUT, USERS, candidate, check_cancel, check_final_state, check_put_pair, check_sample,
    check_sql_continuity, template_identity,
)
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


class CancelEvidenceTests(unittest.TestCase):
    duplicate_message = "Username '{0}' is already taken."

    def setUp(self):
        self.values = {"name": "Cancel", "surname": "Target", "userName": "original",
                       "emailAddress": "target@example.invalid", "isActive": True}
        self.role_a = {"id": 2, "name": "Role A", "normalizedName": "ROLE_A"}
        self.role_b = {"id": 3, "name": "Role B", "normalizedName": "ROLE_B"}
        self.names = ["Admin", "Role A", "Role B"]
        self.duplicate = "occupied"
        self.host = "http://127.0.0.1:52981"
        self.frontend = "http://127.0.0.1:52982"
        self.identity = {"database": "fixture", "databaseGuid": "fixture-guid"}
        self.expected = {"id": 42, "tenantId": 1, "creatorUserId": 2,
                         "creationTime": "2026-01-01T01:02:03", "fields": self.values,
                         "catalog": [self.role_a, self.role_b], "roles": [self.role_a]}
        first = self.detail("first", 4, 5)
        reopened = self.detail("reopened", 21, 22)
        failure = self.exchange(PUT, "PUT", "conflict", 8, 11, {}, status=500)
        failure["request"]["json"] = self.values | {"id": 42, "userName": self.duplicate,
                                                    "roleNames": ["ROLE_B"]}
        failure["contentType"] = "application/json"
        message = self.duplicate_message.format(self.duplicate)
        failure["body"] = {"__abp": True, "success": False, "unAuthorizedRequest": False, "result": None,
                           "error": {"message": message, "details": None, "validationErrors": None}}
        baseline = {"target": self.sql_target(self.expected),
                    "control": {"users": [{"id": 43, "userName": self.duplicate}], "relations": []},
                    "tenantUsers": [{"id": 42, "isDeleted": False}, {"id": 43, "isDeleted": False}]}
        self.life = {
            "binding": {"expected": self.expected, "host": self.host, "frontend": self.frontend},
            "sql": {key: deepcopy(baseline) | {"sampled": sequence}
                    for key, sequence in (("before", 1), ("conflict", 15), ("final", 25))},
            "initialList": self.filtered_list(2, 3),
            "fromFirstOpen": {"put": [failure], "get": [first, reopened], "list": [], "roles": [{}, {}]},
            "reopen": {"get": [deepcopy(reopened)]},
            "toasts": [], "unexpectedWrites": [],
            "error": {"message": message, "icon": True, "sampled": 12, "dismissed": 13},
            "samples": {
                "conflictPending": {"requestSequence": 8, "sampled": 9, "released": 10},
                "recoveredFirstReady": self.sample(self.values | {"userName": self.duplicate}, "Role B", 14),
                "reopen": self.sample(self.values, "Role A", 24),
            },
            "cancel": {"clickStarted": 16, "closed": 17, "clicks": [{"trusted": True}],
                       "originalConnected": False, "distinctReopenedForm": True, "visibleRowCount": 1,
                       "keyword": self.values["emailAddress"], "rowId": 42, "listSampled": 20,
                       "listResponseSequence": 3,
                       "displayedRow": ["original", "Cancel Target", self.values["emailAddress"]]},
        }

    def exchange(self, path, method, marker, issued, replied, query, *, status=200):
        url = self.host + path
        wire = url + "?r5RoleRequest=" + marker
        return {"request": {"method": method, "url": url, "wireUrl": wire, "id": marker, "query": query,
                            "tenant": "1", "sequence": issued, "authMatchesSearch": True},
                "status": status, "responseUrl": wire, "responseSequence": replied, "cors": self.frontend}

    def detail(self, marker, issued, replied):
        call = self.exchange(GET, "GET", marker, issued, replied, {"Id": ["42"]})
        call["body"] = {"success": True, "result": self.values | {"id": 42, "fullName": "Cancel Target",
                                                                "roleNames": ["ROLE_A"],
                                                                "creationTime": self.expected["creationTime"]}}
        return call

    def filtered_list(self, issued, replied, *, keyword=None):
        keyword = self.values["emailAddress"] if keyword is None else keyword
        url = self.host + USERS + "?" + urlencode({"Keyword": keyword})
        return {"request": {"method": "GET", "url": url, "tenant": "1", "sequence": issued,
                            "authMatchesSearch": True},
                "responseUrl": url, "status": 200, "cors": self.frontend, "responseSequence": replied,
                "body": {"success": True, "result": {"totalCount": 1, "items": [{
                    "id": 42, "userName": "original", "fullName": "Cancel Target",
                    "emailAddress": self.values["emailAddress"],
                }]}}}

    def sample(self, values, selected, sequence):
        return {"sameForm": True, "connected": True, "fields": values, "sampled": sequence,
                "save": {"label": "Save", "disabled": False}, "cancel": {"label": "Cancel", "disabled": False},
                "options": [{"name": name, "checked": name == selected} for name in self.names]}

    def sql_target(self, expected):
        role, = expected["roles"]
        return {"identity": self.identity,
                "users": [{key: expected[key] for key in ("id", "tenantId", "creatorUserId", "creationTime")}
                          | expected["fields"] | {"isDeleted": False}],
                "catalog": [item | {"tenantId": 1, "isDeleted": False} for item in expected["catalog"]],
                "relations": [{"associationId": 9, "userId": 42, "tenantId": 1, "roleId": role["id"],
                               "joinedRoleId": role["id"], "roleName": role["name"],
                               "normalizedName": role["normalizedName"], "roleTenantId": 1,
                               "roleIsDeleted": False}]}

    def verify_cancel(self):
        # 模拟回执使用固定文案，干净检出无需读取框架子模块的词典。
        with patch("r5_angular_edit_user_error.english_message", return_value=self.duplicate_message):
            check_cancel(self.life, self.expected, self.role_b, self.duplicate, self.names, self.identity)

    def test_cancel_accepts_new_original_detail_dom_and_unchanged_sql(self):
        self.verify_cancel()

    def test_cancel_accepts_rerendered_row_after_equivalent_read_only_refresh(self):
        self.life["fromFirstOpen"]["list"] = [self.filtered_list(18, 19)]
        for receipt in (3, 19):
            with self.subTest(receipt=receipt):
                self.life["cancel"]["listResponseSequence"] = receipt
                self.verify_cancel()

    def test_cancel_rejects_refresh_that_returns_wrong_account(self):
        unrelated = self.filtered_list(18, 19)
        unrelated["body"]["result"]["items"][0]["id"] = 43
        self.life["fromFirstOpen"]["list"] = [unrelated]
        self.life["cancel"]["listResponseSequence"] = 19
        with self.assertRaisesRegex(VerificationError, "id"):
            self.verify_cancel()

    def test_cancel_rejects_refresh_with_different_filter(self):
        refreshed = self.filtered_list(18, 19, keyword="other@example.invalid")
        self.life["fromFirstOpen"]["list"] = [refreshed]
        self.life["cancel"]["listResponseSequence"] = 19
        with self.assertRaisesRegex(VerificationError, "列表筛选未保持目标邮箱"):
            self.verify_cancel()

    def test_cancel_rejects_visible_row_for_another_user(self):
        self.life["cancel"]["displayedRow"][0] = "other"
        with self.assertRaisesRegex(VerificationError, "displayedRow"):
            self.verify_cancel()

    def test_cancel_rejects_an_additional_put(self):
        self.life["fromFirstOpen"]["put"].append(deepcopy(self.life["fromFirstOpen"]["put"][0]))
        with self.assertRaisesRegex(VerificationError, "恰有一笔 PUT"):
            self.verify_cancel()

    def test_cancel_rejects_reusing_the_first_detail_receipt(self):
        first = self.life["fromFirstOpen"]["get"][0]
        self.life["reopen"]["get"][0] = self.life["fromFirstOpen"]["get"][1] = deepcopy(first)
        with self.assertRaisesRegex(VerificationError, "新发的详情"):
            self.verify_cancel()

    def test_cancel_rejects_role_b_still_checked_after_reopening(self):
        self.life["samples"]["reopen"] = self.sample(self.values, "Role B", 24)
        with self.assertRaisesRegex(VerificationError, "checked"):
            self.verify_cancel()

    def test_cancel_rejects_only_final_sql_role_changed_to_b(self):
        self.verify_cancel()
        self.life["sql"]["final"]["target"]["relations"] = self.sql_target(
            self.expected | {"roles": [self.role_b]})["relations"]
        with self.assertRaisesRegex(VerificationError, "roleId"):
            self.verify_cancel()

    def test_retry_accepts_final_sql_with_corrected_name_and_only_role_b(self):
        renamed = self.expected | {"fields": self.values | {"userName": "renamed"}, "roles": [self.role_b]}
        samples = self.life["sql"]
        samples["final"]["target"] = self.sql_target(renamed)
        check_final_state(samples, renamed, self.identity)


if __name__ == "__main__":
    unittest.main()
