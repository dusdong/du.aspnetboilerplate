from copy import deepcopy
from itertools import count
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_user_dialog_lifecycle import (
    ACTIONS, CREATE, DELETE, DELETED, FOOTER_SAMPLE, LABELS, REQUIRED_CREATE_FIELDS, SAVED,
    DialogTraffic, check_lifecycle, check_preflight, dto_identity, finish_report, sample_footer, target_for,
)
from verify import VerificationError


def write(path, sent, **fields):
    request_id = f"write-{sent}"
    return {"id": request_id, "path": path, "sent": sent, "finished": sent + 3, "forwarded": True,
            "reply": {"id": request_id, "sequence": sent + 2, "sameEndpoint": True, "cors": True,
                      "success": True, "status": 200}, **fields}


def listing(sent, target, identity):
    count = int(identity is not None)
    return {"request": f"list-{sent}", "sent": sent, "finished": sent + 1, "sampled": sent + 2,
            "keyword": [target["userName"]], "isActiveSpecified": False,
            "totalCount": count, "items": [identity] if identity else [],
            "userNameCells": [target["userName"]] if identity else [],
            "paginatorVisible": True, "paginatorTotal": count}


def footer_sample(stage, save, cancel):
    empty = stage == "empty"
    return {
        "readiness": {"modalShown": True, "dialogAnimating": False, "formStatus": "invalid" if empty else "valid",
                      "registeredRequiredControls": len(REQUIRED_CREATE_FIELDS),
                      "requiredValues": "empty" if empty else "filled"},
        "buttons": {"saveLabel": "Save", "cancelLabel": "Cancel", "saveDisabled": save, "cancelDisabled": cancel},
    }


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.target = target_for("0" * 16, "public")
        self.identity = dto_identity({"id": 3, "userName": self.target["userName"], "isActive": True})
        self.create = write(CREATE, 9, released=11)
        self.create["reply"].update(sequence=12, identity=self.identity)
        self.create["finished"] = 13
        self.delete = write(DELETE, 42, ids=["3"])
        self.dialog = {"title": "Are you sure?",
                       "text": f"User {self.target['name']} {self.target['surname']} will be deleted.",
                       "cancel": "Cancel", "confirm": "Yes", "cancelEnabled": True, "confirmEnabled": True}
        row = self.target | self.identity | {"tenantId": 1, "isDeleted": False, "roleCount": 0}
        self.lifecycle = {
            "clicks": [{"action": action, "sequence": sequence}
                       for action, sequence in zip(ACTIONS, (8, 22, 25, 37, 40), strict=True)],
            "initialSearch": 1, "cancelSearch": 28, "terminal": 55,
            "writes": [self.create, self.delete],
            "toasts": [{"sequence": 14, "message": SAVED}, {"sequence": 47, "message": DELETED}],
            "createClosed": True, "cancelClosed": True, "confirmClosed": True,
            "cancelDialog": dict(self.dialog), "confirmDialog": dict(self.dialog),
            "footer": {stage: footer_sample(stage, save, cancel) | {"sampled": stamp}
                       for stage, stamp, save, cancel in (("empty", 6, True, False), ("ready", 7, False, False),
                                                         ("pending", 10, True, True))},
            "session": {"tenantId": 1, "userId": 2, "userName": "admin"},
            "searches": {stage: listing(sent, self.target, identity) for stage, sent, identity in (
                ("beforeCreate", 2, None), ("afterCreate", 16, self.identity),
                ("afterCancel", 30, self.identity), ("afterDelete", 48, None))},
            "sql": {"afterCreate": {"rows": [dict(row)], "sampled": 19},
                    "afterCancel": {"rows": [dict(row)], "sampled": 33},
                    "afterDelete": {"rows": [row | {"isDeleted": True}], "sampled": 51}},
            "adminStillValid": True,
        }
        self.lifecycle["footer"]["pending"]["pendingRequest"] = self.create["id"]

    def evaluate(self):
        return check_lifecycle({"lifecycle": self.lifecycle}, self.target)

    def test_accepts_valid_dto_without_tenant_id_and_joins_sql_to_session(self):
        self.assertEqual([0, 1, 1, 0], self.evaluate()["pagination"])
        self.assertEqual({"create": 1, "deleteBeforeYes": 0, "deleteAfterYes": 1},
                         self.evaluate()["writeCounts"])

    def test_target_already_existing_blocks_shared_preflight(self):
        targets = {side: target_for("0" * 16, side) for side in LABELS}
        with self.assertRaisesRegex(VerificationError, "public.*在 SQL 中已存在，写入前受阻"):
            check_preflight(targets, {"public": [{"id": 123}], "pair": []})

    def test_duplicate_target_names_ignore_case(self):
        targets = {side: target_for("0" * 16, side) for side in LABELS}
        targets["pair"]["userName"] = targets["public"]["userName"].upper()
        with self.assertRaisesRegex(VerificationError, "userName 重复"):
            check_preflight(targets, {"public": [], "pair": []})

    def test_wrong_button_at_each_checkpoint_fails(self):
        for stage in ("empty", "ready", "pending"):
            with self.subTest(stage=stage):
                buttons = self.lifecycle["footer"][stage]["buttons"]
                original = buttons["cancelDisabled"]
                buttons["cancelDisabled"] = not original
                with self.assertRaisesRegex(VerificationError, f"{stage} 阶段"):
                    self.evaluate()
                buttons["cancelDisabled"] = original

    def test_passing_buttons_with_stale_pending_sample_fail(self):
        self.lifecycle["footer"]["pending"]["sampled"] = 6
        with self.assertRaisesRegex(VerificationError, "页脚读数时序"):
            self.evaluate()

    def test_pending_sample_must_belong_to_the_held_create_request(self):
        self.lifecycle["footer"]["pending"]["pendingRequest"] = "other-create"
        with self.assertRaisesRegex(VerificationError, "页脚读数时序"):
            self.evaluate()

    def test_post_before_save_fails_even_with_a_reply(self):
        self.create["sent"] = 7
        with self.assertRaisesRegex(VerificationError, "点击前"):
            self.evaluate()

    def test_failed_extra_post_is_still_counted(self):
        self.lifecycle["writes"].append(write(CREATE, 15, failed=True))
        with self.assertRaisesRegex(VerificationError, "实际 2 次"):
            self.evaluate()

    def test_old_save_toast_fails(self):
        self.lifecycle["toasts"][0]["sequence"] = 6
        with self.assertRaisesRegex(VerificationError, "Saved successfully.*通知"):
            self.evaluate()

    def test_old_delete_toast_fails(self):
        self.lifecycle["toasts"][1]["sequence"] = 38
        with self.assertRaisesRegex(VerificationError, "Successfully deleted.*通知"):
            self.evaluate()

    def test_decisive_cancel_still_requires_zero_delete_requests(self):
        self.lifecycle["writes"].append(write(DELETE, 27, failed=True))
        with self.assertRaisesRegex(VerificationError, "Delete 在按钮点击前"):
            self.evaluate()

    def test_delete_after_reopen_before_yes_still_fails(self):
        self.lifecycle["writes"].append(write(DELETE, 38, failed=True))
        with self.assertRaisesRegex(VerificationError, "Delete 在按钮点击前"):
            self.evaluate()

    def test_cancel_window_must_not_show_delete_success(self):
        self.lifecycle["toasts"].append({"sequence": 32, "message": DELETED})
        with self.assertRaisesRegex(VerificationError, "Successfully deleted.*通知"):
            self.evaluate()

    def test_confirm_dialog_for_another_account_fails(self):
        self.lifecycle["confirmDialog"]["text"] = "User Someone Else will be deleted."
        with self.assertRaisesRegex(VerificationError, "全名"):
            self.evaluate()

    def test_failed_extra_delete_after_yes_is_still_counted(self):
        self.lifecycle["writes"].append(write(DELETE, 46, failed=True))
        with self.assertRaisesRegex(VerificationError, "实际 2 次"):
            self.evaluate()

    def test_delete_id_must_match_the_created_user(self):
        self.delete["ids"] = ["2"]
        with self.assertRaisesRegex(VerificationError, "Id 不是本侧"):
            self.evaluate()

    def test_reply_must_belong_to_the_exact_request(self):
        self.delete["reply"]["id"] = "another-request"
        with self.assertRaisesRegex(VerificationError, "同一实际请求"):
            self.evaluate()

    def test_success_toast_alone_cannot_replace_business_reply(self):
        for path in (self.create, self.delete):
            with self.subTest(path=path["path"]):
                reply = path.pop("reply")
                with self.assertRaisesRegex(VerificationError, "业务回执"):
                    self.evaluate()
                path["reply"] = reply

    def test_sql_tenant_must_match_session_despite_matching_user(self):
        self.lifecycle["sql"]["afterCreate"]["rows"][0]["tenantId"] = 4
        with self.assertRaisesRegex(VerificationError, "SQL 用户.*租户"):
            self.evaluate()

    def test_list_id_must_match_create_and_sql(self):
        self.lifecycle["searches"]["afterCancel"]["items"] = [self.identity | {"id": 6}]
        with self.assertRaisesRegex(VerificationError, "筛选响应.*SQL 用户 ID"):
            self.evaluate()

    def test_same_count_and_rows_do_not_make_old_list_fresh(self):
        self.lifecycle["searches"]["afterCancel"]["request"] = self.lifecycle["searches"]["afterCreate"]["request"]
        with self.assertRaisesRegex(VerificationError, "复用了旧请求"):
            self.evaluate()

    def test_old_visible_paginator_fails_even_with_correct_http_and_rows(self):
        self.lifecycle["searches"]["afterDelete"]["paginatorTotal"] = 1
        with self.assertRaisesRegex(VerificationError, "可见分页器"):
            self.evaluate()

    def test_terminal_sql_row_must_be_soft_deleted(self):
        self.lifecycle["sql"]["afterDelete"]["rows"][0]["isDeleted"] = False
        with self.assertRaisesRegex(VerificationError, "软删除状态"):
            self.evaluate()

    def test_terminal_admin_must_be_valid(self):
        self.lifecycle["adminStillValid"] = False
        with self.assertRaisesRegex(VerificationError, "终态 SQL 无有效"):
            self.evaluate()


class WriteGuardTests(unittest.TestCase):
    def test_refuses_to_forward_premature_or_wrong_target_delete(self):
        for clicked, ids in ((False, ["3"]), (True, ["2"])):
            with self.subTest(clicked=clicked, ids=ids):
                traffic = DialogTraffic.__new__(DialogTraffic)
                traffic.host = "http://127.0.0.1:52721"
                traffic.delete_id = 3
                traffic.clicked = Mock(return_value=clicked)
                traffic.cdp = Mock()
                traffic.active_writes = {"test-id": {"ids": ids}}
                traffic.request_paused({"requestId": "pause-id", "networkId": "test-id",
                                        "request": {"method": "DELETE",
                                                    "url": f"{traffic.host}{DELETE}?Id={ids[0]}"}})
                traffic.cdp.send.assert_called_once_with("Fetch.failRequest", {
                    "requestId": "pause-id", "errorReason": "Aborted"})
                self.assertIs(traffic.active_writes["test-id"]["forwarded"], False)

    def test_finish_keeps_available_side_when_other_input_is_blocked(self):
        passed = {"status": "passed", "observation": {"lifecycle": {"comparison": {"softDeleted": True}}}}
        for blocked in LABELS:
            with self.subTest(blocked=blocked):
                sides = {side: deepcopy(passed) for side in LABELS}
                sides[blocked] = {"status": "input_incomparable"}
                report = {"sides": sides}
                finish_report(report)
                self.assertEqual(1, report["exitCode"])
                self.assertEqual(set(LABELS) - {blocked}, report["comparison"]["sides"].keys())

    def test_equal_observations_do_not_pass_without_two_distinct_browser_contexts(self):
        for context_ids, expected in ((("context1", "context1"), 1), (("context1", "context2"), 0)):
            with self.subTest(context_ids=context_ids):
                report = {"sides": {
                    side: {"status": "passed", "observation": {
                        "contextId": context_id, "lifecycle": {"comparison": {"softDeleted": True}}}}
                    for side, context_id in zip(LABELS, context_ids, strict=True)}}
                finish_report(report)
                self.assertEqual(expected, report["exitCode"])


class LiveFooterSamplingTests(unittest.TestCase):
    def test_empty_form_fails_immediately_when_ready_save_is_enabled_then_disables(self):
        form, page = Mock(), Mock()
        initially_wrong = Mock()
        initially_wrong.json_value.return_value = footer_sample("empty", False, False)
        later_correct = Mock()
        later_correct.json_value.return_value = footer_sample("empty", True, False)
        page.wait_for_function.side_effect = [initially_wrong, later_correct]
        samples = {}
        with self.assertRaisesRegex(VerificationError, "页脚 empty 阶段"):
            sample_footer(page, form, samples, count(1), "empty")
        self.assertIs(samples["empty"]["buttons"]["saveDisabled"], False)
        self.assertEqual(1, samples["empty"]["sampled"])
        page.wait_for_function.assert_called_once_with(FOOTER_SAMPLE, arg={
            "form": form.element_handle.return_value, "stage": "empty", "fields": REQUIRED_CREATE_FIELDS,
        }, timeout=2000)
        later_correct.json_value.assert_not_called()
