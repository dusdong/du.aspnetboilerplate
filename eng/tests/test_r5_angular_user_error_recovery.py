from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_user_error_fixture import fixture_failures
from r5_angular_user_error_recovery import (
    ACTIONS, CREATE, LABELS, SAVED, check_footer, check_preflight, check_recovery, targets_for,
)
from test_r5_angular_user_dialog_lifecycle import footer_sample, listing, write
from verify import VerificationError


def business_error(message):
    return {"__abp": True, "success": False, "unAuthorizedRequest": False, "result": None,
            "targetUrl": None, "error": {"code": 0, "message": message, "details": None, "validationErrors": None}}


class ErrorRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.targets = targets_for("0" * 16, "public")
        control = {"id": 3, "userName": self.targets["prepare"]["userName"]}
        retry = {"id": 6, "userName": self.targets["retry"]["userName"]}
        self.message = f"Username '{control['userName']}' is already taken."
        self.writes = [write(CREATE, sent, loader="document") for sent in (5, 16, 31)]
        prepared, conflict, saved = self.writes
        prepared["reply"]["identity"] = control
        conflict["reply"].update(status=500, success=False, body=business_error(self.message),
                                 contentType="application/json; charset=utf-8")
        saved["reply"]["identity"] = retry
        sql = {"tenantId": 1, "isDeleted": False, "roleCount": 0}
        control_row = self.targets["prepare"] | control | sql
        retry_row = self.targets["retry"] | retry | sql
        self.observed = {
            "start": 1, "loader": "document", "terminal": 46, "writes": self.writes,
            "clicks": [{"action": action, "sequence": stamp}
                       for action, stamp in zip(ACTIONS, (4, 15, 24, 30), strict=True)],
            "toasts": [{"sequence": stamp, "message": SAVED} for stamp in (9, 35)],
            "originalFormHeld": 14,
            "roleReadiness": {"prepare": {"status": 200, "roleControls": 1, "sampled": 2},
                              "conflict": {"status": 200, "roleControls": 1, "sampled": 13}},
            "dialog": {"oldVisible": False, "sameNodeAsOld": False, "message": self.message, "icon": "error",
                       "sampled": 20},
            "footer": {"recovered": footer_sample("ready", False, False) | {"sampled": 26}},
            "recovery": {"sameDocument": True, "sameForm": True, "connected": True, "inputsPreserved": True,
                         "errorClosed": True, "sampled": 27, "controlCountBefore": 8, "controlCountAfter": 8},
            "closed": True, "sameRouteThroughTerminal": True, "changedPostKeys": ["userName"],
            "session": {"tenantId": 1, "userId": 2, "userName": "admin"}, "adminStillValid": True,
            "priorSearches": ["initial"],
            "search": listing(38, self.targets["retry"], retry) | {
                "action": 37, "fullNameCells": [f"Error01 {self.targets['retry']['surname']}"],
                "emailCells": [self.targets["retry"]["emailAddress"]],
            },
            "sql": {"prepare": {"allIds": [2, 3, 4], "control": [control_row], "retry": [], "sampled": 11},
                    "conflict": {"allIds": [2, 3, 4], "control": [control_row], "retry": [], "sampled": 21},
                    "retry": {"allIds": [2, 3, 4, 6], "control": [control_row], "retry": [retry_row], "sampled": 43}},
        }

    def judge(self):
        return check_recovery(self.observed, self.targets, self.message)

    def test_three_real_writes_and_tenant_identity_changes(self):
        self.assertEqual({"postCount": 3, "statuses": [200, 500, 200], "paginatorTotal": 1, "addedIdCount": 1},
                         self.judge())

    def test_fourth_create_before_first_save_is_rejected(self):
        self.writes.insert(0, write(CREATE, 2))
        with self.assertRaisesRegex(VerificationError, "恰有三次唯一"):
            self.judge()

    def test_extra_post_after_retry_is_rejected(self):
        self.writes.append(write(CREATE, 44))
        with self.assertRaisesRegex(VerificationError, "恰有三次唯一"):
            self.judge()

    def test_generic_500_is_rejected(self):
        self.writes[1]["reply"]["body"] = business_error("Internal error")
        with self.assertRaisesRegex(VerificationError, "锁定英语字典"):
            self.judge()

    def test_different_requests_cannot_share_the_same_reply(self):
        self.writes[2]["reply"]["id"] = self.writes[0]["id"]
        with self.assertRaisesRegex(VerificationError, "对应的创建回执"):
            self.judge()

    def test_sql_detects_failed_insert_of_unrelated_soft_deleted_row(self):
        self.observed["sql"]["conflict"]["allIds"].append(5)
        with self.assertRaisesRegex(VerificationError, "全量 ID 集合改变"):
            self.judge()

    def test_sql_detects_extra_id_after_retry(self):
        self.observed["sql"]["retry"]["allIds"].append(7)
        with self.assertRaisesRegex(VerificationError, "恰增加成功回执"):
            self.judge()

    def test_replaced_or_detached_original_form_is_rejected(self):
        old = self.observed["recovery"].copy()
        for field in ("sameForm", "connected", "sameDocument", "inputsPreserved"):
            with self.subTest(field=field):
                self.observed["recovery"] = old | {field: False}
                with self.assertRaisesRegex(VerificationError, "原表单"):
                    self.judge()

    def test_role_controls_must_finish_before_original_snapshot_and_submission(self):
        self.observed["roleReadiness"]["conflict"]["sampled"] = 16
        with self.assertRaisesRegex(VerificationError, "角色选项尚未完成"):
            self.judge()

    def test_role_checkbox_added_after_snapshot_violates_input_preservation(self):
        self.observed["recovery"]["controlCountAfter"] += 1
        with self.assertRaisesRegex(VerificationError, "原表单"):
            self.judge()

    def test_recovered_footer_rejects_disabled_cancel(self):
        self.observed["footer"]["recovered"]["buttons"]["cancelDisabled"] = True
        with self.assertRaisesRegex(VerificationError, "页脚.*按钮"):
            check_footer(self.observed["footer"]["recovered"], "ready")

    def test_old_visible_popup_is_rejected_even_with_correct_message(self):
        self.observed["dialog"]["sameNodeAsOld"] = True
        with self.assertRaisesRegex(VerificationError, "新错误提示"):
            self.judge()

    def test_saved_toast_during_conflict_is_rejected(self):
        self.observed["toasts"].append({"sequence": 22, "message": SAVED})
        with self.assertRaisesRegex(VerificationError, "可见通知数量"):
            self.judge()

    def test_changed_password_in_full_payload_is_rejected(self):
        self.observed["changedPostKeys"].append("password")
        with self.assertRaisesRegex(VerificationError, "完整实发载荷"):
            self.judge()

    def test_existing_preflight_includes_reserved_targets(self):
        targets = {label: targets_for("0" * 16, label) for label in LABELS}
        matches = {label: {"prepare": [], "retry": []} for label in LABELS}
        matches["pair"]["retry"] = [{"id": 100, "isDeleted": True}]
        with self.assertRaisesRegex(VerificationError, "SQL 中已存在"):
            check_preflight(targets, matches)

    def test_list_dom_email_must_agree_with_the_sql_row(self):
        self.observed["search"]["emailCells"] = ["wrong@example.invalid"]
        with self.assertRaisesRegex(VerificationError, "DOM 全名或邮箱"):
            self.judge()

    def test_list_cannot_reuse_prior_request(self):
        self.observed["search"]["request"] = "initial"
        with self.assertRaisesRegex(VerificationError, "复用了旧请求"):
            self.judge()


class AngularFixtureTests(unittest.TestCase):
    def setUp(self):
        self.message = "A duplicate user"
        self.receipt = {"status": 500, "contentType": "application/json", "body": business_error(self.message)}
        self.observed = {"navigation": 0, "sameDocument": True, "pageErrors": 0}
        for kind in ("json", "blob"):
            url = f"/controlled/{kind}"
            self.observed[kind] = {
                "callerHeader": None,
                "requests": [{"url": url, "method": "GET", "responseType": kind, "requestedWith": "XMLHttpRequest"}],
                "subscriber": {"errors": 1, "next": 0, "complete": 0}, "httpErrorResponse": True,
                **deepcopy(self.receipt), "url": url, "shape": "object" if kind == "json" else "blob",
                "blobType": self.receipt["contentType"] if kind == "blob" else None,
                "messages": [self.message] if kind == "blob" else [],
            }

    def check(self):
        return fixture_failures(self.observed, self.receipt)

    def test_accepts_each_intercepted_request_and_message_policy(self):
        self.assertEqual([], self.check())

    def test_json_only_bypass_is_rejected_even_when_blob_has_message(self):
        self.observed["json"]["requests"][0]["requestedWith"] = None
        self.assertEqual(["json:interceptor-request"], self.check())

    def test_removing_interceptor_fails_independent_header_and_blob_alert_checks(self):
        for kind in ("json", "blob"):
            self.observed[kind]["requests"][0]["requestedWith"] = None
        self.observed["blob"]["messages"].clear()
        self.assertEqual(["json:interceptor-request", "blob:interceptor-request", "blob:messages"], self.check())

    def test_presupplied_header_cannot_prove_interceptor_participation(self):
        self.observed["json"]["callerHeader"] = "XMLHttpRequest"
        self.assertEqual(["json:interceptor-request"], self.check())

    def test_blob_shape_and_single_error_callback_are_independent(self):
        self.observed["blob"]["shape"] = "object"
        self.observed["json"]["subscriber"]["errors"] = 2
        self.assertEqual(["json:subscriber", "blob:subscriber"], self.check())

    def test_navigation_is_rejected(self):
        self.observed["navigation"] = 1
        self.assertEqual(["fixture:document"], self.check())
