"""用独立构造的证据回归 AUTH-01 现场判定。"""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r3_template_browser import USERS
from r5_angular_request_authorization_field import check_field
from verify import VerificationError

HOST = "http://127.0.0.1:52983"


class AuthorizationFieldTests(unittest.TestCase):
    def setUp(self):
        target = {"id": 5, "userName": "auth-target"}
        identity = {"tenantId": 3, "userId": 4, "userName": "admin"}
        sql = {"identity": {"database": "auth-field", "serverName": "isolated"}, "baseline": {
            "tenant": {"tenancyName": "Default", "tenantId": 3},
            "account": {"userId": 4, "userName": "admin"}, "keyword": "auth-target", "matches": [target]}}
        request = {"origin": HOST, "path": USERS, "method": "GET", "loader": "login-document", "redirected": False}
        self.report = {
            "sqlBefore": sql, "sqlAfter": deepcopy(sql),
            "session": {"requestId": "session", "loader": "login-document", "status": 200, "identity": identity},
            "action": {"sequence": 10, "loader": "login-document"},
            "requests": [request | {"id": "initial", "sent": 1, "finished": 3, "keyword": [""],
                                    "reply": {"status": 200}},
                         request | {"id": "search", "sent": 11, "finished": 15, "keyword": ["auth-target"],
                                    "isActiveSpecified": False,
                                    "wire": {"id": "search", "scheme": "Bearer", "nonemptyBearer": True},
                                    "reply": {"id": "search", "received": 14, "status": 200, "sameUrl": True,
                                              "cors": True, "success": True, "totalCount": 1, "items": [target.copy()]}}],
            "page": {"requestId": "search", "loader": "login-document", "route": "/app/users", "sampled": 16,
                     "visibleRowCount": 1, "userNames": ["auth-target"]},
        }

    def test_same_request_bearer_receipt_and_visible_row_match_sql(self):
        check_field(self.report, HOST)

    def test_missing_bearer_or_another_request_header_is_rejected(self):
        for update, error in (({"scheme": None, "nonemptyBearer": False}, "非空 Bearer"),
                              ({"nonemptyBearer": 1}, "非空 Bearer"), ({"id": "initial"}, "请求 ID")):
            with self.subTest(update=update), self.assertRaisesRegex(VerificationError, error):
                sample = deepcopy(self.report)
                sample["requests"][1]["wire"].update(update)
                check_field(sample, HOST)

    def test_automatic_or_duplicate_search_is_rejected(self):
        for requests in (self.report["requests"][:1], self.report["requests"] + [
                self.report["requests"][1] | {"id": "duplicate", "sent": 17}]):
            with self.subTest(count=len(requests)), self.assertRaisesRegex(VerificationError, "各须有一次"):
                check_field(self.report | {"requests": requests}, HOST)

    def test_search_before_initial_list_finishes_is_rejected(self):
        self.report["requests"][0]["finished"] = 12
        with self.assertRaisesRegex(VerificationError, "初始列表尚未成功完成"):
            check_field(self.report, HOST)

    def test_another_request_or_incomplete_response_is_rejected(self):
        for update, error in (({"id": "initial"}, "请求 ID"), ({"status": 403}, "成功业务响应"),
                              ({"received": 17}, "成功业务响应"), ({"success": False}, "成功业务响应")):
            with self.subTest(update=update), self.assertRaisesRegex(VerificationError, error):
                sample = deepcopy(self.report)
                sample["requests"][1]["reply"].update(update)
                check_field(sample, HOST)

    def test_wrong_filter_total_or_sql_target_is_rejected(self):
        for name, update, error in (
                ("request", {"keyword": ["other-target"]}, "Keyword"),
                ("reply", {"totalCount": 2}, "搜索响应不符"),
                ("reply", {"items": [{"id": 9, "userName": "auth-target"}]}, "搜索响应不符"),
                ("reply", {"items": [{"id": 5, "userName": "other-target"}]}, "搜索响应不符")):
            with self.subTest(update=update), self.assertRaisesRegex(VerificationError, error):
                sample = deepcopy(self.report)
                request = sample["requests"][1]
                (request if name == "request" else request["reply"]).update(update)
                check_field(sample, HOST)

    def test_wrong_page_or_session_identity_and_sql_switch_are_rejected(self):
        for key, update, error in (
                ("page", {"visibleRowCount": 2}, "唯一可见数据行"),
                ("page", {"userNames": ["other-target"]}, "唯一可见数据行"),
                ("page", {"loader": "other-document"}, "同一登录文档"),
                ("session", {"identity": {"tenantId": 30, "userId": 4, "userName": "admin"}}, "会话身份不符"),
                ("session", {"identity": {"tenantId": 3, "userId": 40, "userName": "admin"}}, "会话身份不符"),
                ("sqlAfter", {"identity": {"database": "other-database"}}, "专用库、账号或目标不同")):
            with self.subTest(update=update), self.assertRaisesRegex(VerificationError, error):
                sample = deepcopy(self.report)
                sample[key].update(update)
                check_field(sample, HOST)
