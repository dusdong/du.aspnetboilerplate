"""匿名宿主语言切换的文档、实发请求和匿名状态回归。"""

from copy import deepcopy
import unittest
from unittest.mock import Mock

from test_r5_angular_anonymous_tenant_switch import CONFIG, FILES, FRONTEND, HOST, find, request_row
from r5_angular_anonymous_language_switch import (
    APP_CONFIG, INIT, LOGIN, PHASES, SESSION, USER_CONFIG, LanguageSwitchRun, LanguageTraffic,
    check_language_database, check_language_switch, require_sealed,
)
from verify import VerificationError


def evidence_fixture():
    evidence = {"initialCookieCount": 0, "unexpected": 0, "pageErrors": 0, "webSockets": 0,
                "phases": [], "preflight": [], "requests": [], "commits": [],
                "sameDocumentRoutes": [{"loaderId": "doc-0", "route": FRONTEND + LOGIN, "sequence": 5}],
                "actions": [{"kind": "fr", "loaderId": "doc-0", "sequence": 50},
                            {"kind": "en", "loaderId": "doc-1", "sequence": 150}]}
    languages = [
        {"name": "en", "displayName": "English", "isDisabled": False},
        {"name": "fr", "displayName": "Français", "isDisabled": False},
        {"name": "de", "displayName": "German", "isDisabled": True},
        {"name": "it", "displayName": "Italiano", "isDisabled": False},
    ]
    for index, (name, cookie) in enumerate(zip(PHASES, (None, "fr", "en"))):
        loader, seq = f"doc-{index}", index * 100
        path = LOGIN if index else "/"
        evidence["commits"].append({"loaderId": loader, "origin": FRONTEND, "path": path, "sequence": seq + 3})
        log_in = "Se connecter" if cookie == "fr" else "Log in"
        texts = {"LogIn": log_in, "UserNameOrEmail": f"{name} user", "Password": f"{name} password"}
        evidence["requests"].extend([
            request_row(loader, path, seq + 1, kind="Document", sha256="index"),
            request_row(loader, "/main.js", seq + 5, kind="Script", sha256="main"),
            request_row(loader, APP_CONFIG, seq + 10, sha256="config", config=CONFIG),
            request_row(loader, USER_CONFIG, seq + 15, host=True, userConfig={
                "identity": dict.fromkeys(("userId", "tenantId", "impersonatorUserId", "impersonatorTenantId"), "null"),
                "side": 2, "clockProvider": "unspecifiedClockProvider", "language": cookie or "en",
                "languages": deepcopy(languages), "texts": texts,
            }),
            request_row(loader, SESSION, seq + 20, host=True, session={
                "identity": {"user": "null", "tenant": "null"},
                "application": {"version": "9.3.0", "features": {}, "releaseDate": "2026-11-28T10:00:00"},
            }),
        ])
        for target in INIT:
            find(evidence, target, index)["headers"].update(
                tenantCookiePresent=False, culture=(f"c={cookie or 'null'}|uic={cookie or 'null'}"
                                                    if target == USER_CONFIG else cookie),
                acceptLanguage=cookie or "en-US,en;q=0.9")
        evidence["phases"].append({
            "name": name, "loaderId": loader, "route": FRONTEND + LOGIN, "navigationLoaderId": loader,
            "navigationType": "reload" if index else "navigate", "browserLanguage": "en-US",
            "languageCookie": cookie, "tenantCookiePresent": False, "authCookie": False,
            "visibleLanguages": ["English" if cookie == "fr" else "Français", "Italiano"],
            "form": {"visible": dict.fromkeys(("title", "button", "username", "password"), True), "empty": True,
                     "texts": {"title": log_in, "button": log_in, "username": texts["UserNameOrEmail"],
                               "password": texts["Password"]}},
        })
    return evidence


def check(evidence):
    check_language_switch(evidence, FILES, ["/main.js"], CONFIG, FRONTEND, HOST)


def observed_traffic(evidence):
    page = Mock()
    page.context.new_cdp_session.return_value.send.return_value = {"frameTree": {"frame": {"id": "main"}}}
    return LanguageTraffic(page, evidence, FRONTEND, HOST, FILES, {"id": None}, set())


class LanguageSwitchTests(unittest.TestCase):
    def reject(self, mutation, reason):
        evidence = evidence_fixture()
        mutation(evidence)
        with self.assertRaisesRegex(VerificationError, reason):
            check(evidence)

    def test_three_documents_accept_initial_omissions_and_explicit_return_to_english(self):
        for default_accept in (None, "en-US", "en-US,en;q=0.9"):
            with self.subTest(default_header_present=default_accept is not None):
                evidence = evidence_fixture()
                for target in INIT:
                    find(evidence, target, 0)["headers"]["acceptLanguage"] = default_accept
                check(evidence)
                phases = [phase["semantics"] for phase in evidence["phases"]]
                self.assertEqual(["en", "fr", "en"], [phase["language"] for phase in phases])
                self.assertEqual([None, "fr", "en"], [phase["languageCookie"] for phase in phases])
                self.assertTrue(all(phase["side"] == 2 and phase["anonymous"] for phase in phases))

    def test_other_default_accept_language_passes_only_in_initial_document(self):
        raw = "en-US,en;q=0.9,fr;q=0.7"
        traffic = observed_traffic({})
        captured = traffic.wire_headers({"Accept-Language": raw})["acceptLanguage"]
        self.assertEqual("other", captured)
        evidence = evidence_fixture()
        for path in INIT:
            find(evidence, path, 0)["headers"]["acceptLanguage"] = captured
        check(evidence)
        self.assertEqual("present", evidence["phases"][0]["semantics"]["headers"][USER_CONFIG]["acceptLanguage"])
        for index in (1, 2):
            for path in INIT:
                with self.subTest(phase=index, request=path):
                    self.reject(lambda ev: find(ev, path, index)["headers"].update(acceptLanguage=captured),
                                "实发 Accept-Language")

    def test_initial_browser_preference_is_checked_independently_of_default_header(self):
        self.reject(lambda ev: ev["phases"][0].update(browserLanguage="fr"), "浏览器首选语言")

    def test_both_reloads_require_observed_navigation_and_current_document(self):
        for index in (1, 2):
            for field, value in (("navigationType", "navigate"), ("navigationType", None),
                                 ("navigationLoaderId", "doc-0")):
                with self.subTest(phase=index, observation=field, scenario=value):
                    self.reject(lambda ev: ev["phases"][index].update({field: value}), "实际主文档导航类型")

    def test_first_english_getall_cannot_fill_return_english_receipt(self):
        self.reject(lambda ev: find(ev, USER_CONFIG, 2).update(responses=find(ev, USER_CONFIG, 0)["responses"]),
                    "请求或文档身份")

    def test_wrong_language_cookie_or_wire_culture_rejected(self):
        self.reject(lambda ev: ev["phases"][2].update(languageCookie=None), "前端语言 Cookie")
        for index, culture in enumerate(("en", "fr", "en")):
            with self.subTest(phase=index):
                self.reject(lambda ev: find(ev, USER_CONFIG, index)["headers"].update(culture=culture),
                            "实发 .AspNetCore.Culture")
        for index in (1, 2):
            for path in (APP_CONFIG, SESSION):
                with self.subTest(phase=index, request=path):
                    for wrong in (None, ("en" if index == 1 else "fr")):
                        self.reject(lambda ev: find(ev, path, index)["headers"].update(culture=wrong),
                                    "实发 .AspNetCore.Culture")
            for path in INIT:
                with self.subTest(phase=index, request=path):
                    for wrong in (None, "en-US"):
                        self.reject(lambda ev: find(ev, path, index)["headers"].update(acceptLanguage=wrong),
                                    "实发 Accept-Language")

    def test_each_request_checks_its_own_extra_info_and_tenant_cookie(self):
        for index in range(3):
            for path in INIT:
                with self.subTest(phase=index, request=path):
                    self.reject(lambda ev: find(ev, path, index).update(wireHeadersObserved=False), "缺少实际发送")
                    self.reject(lambda ev: find(ev, path, index)["headers"].update(tenantCookiePresent=True),
                                "实发租户 Cookie")

    def test_path_cookie_is_read_only_from_matching_wire_event_and_values_are_dropped(self):
        traffic = observed_traffic({})
        get = {"requestId": "config", "loaderId": "doc", "type": "XHR",
               "request": {"url": FRONTEND + APP_CONFIG, "method": "GET", "headers": {"Abp.TenantId": "null"}}}
        session = {"requestId": "session", "loaderId": "doc", "type": "XHR",
                   "request": {"url": HOST + SESSION, "method": "GET", "headers": {}}}
        traffic.extra({"requestId": "config", "headers": {"Cookie": "other=test; Abp-TenantId=unused-marker",
                                                          "Abp.TenantId": "null"}})
        traffic.request(session)
        self.assertFalse(traffic.requests["session"]["wireHeadersObserved"])
        traffic.request(get)
        self.assertTrue(traffic.requests["config"]["wireHeadersObserved"])
        self.assertTrue(traffic.requests["config"]["headers"]["tenantCookiePresent"])
        self.assertNotIn("unused-marker", str(traffic.evidence))
        self.assertNotIn("Cookie", traffic.requests["config"]["headers"])

    def test_french_resource_and_visible_translations_are_independent(self):
        self.reject(lambda ev: find(ev, USER_CONFIG, 1)["responses"][0]["userConfig"]["texts"].update(LogIn="Log in"),
                    "GetAll LogIn 与固定资源")
        for field in ("title", "button"):
            with self.subTest(field=field):
                self.reject(lambda ev: ev["phases"][1]["form"]["texts"].update({field: "Log in"}), "可见空表单")
        self.reject(lambda ev: ev["phases"][1]["visibleLanguages"].append("Français"), "可见语言入口")
        self.reject(lambda ev: ev["phases"][1]["visibleLanguages"].append("German"), "可见语言入口")

    def test_every_phase_requires_anonymous_host_in_both_receipts(self):
        for index in range(3):
            with self.subTest(phase=index):
                self.reject(lambda ev: find(ev, USER_CONFIG, index)["responses"][0]["userConfig"].update(side=1),
                            "仍有租户")
                self.reject(lambda ev: find(ev, SESSION, index)["responses"][0]["session"]["identity"].update(
                    tenant="non-null"), "仍有租户")
                self.reject(lambda ev: find(ev, USER_CONFIG, index)["responses"][0]["userConfig"]["identity"].update(
                    impersonatorUserId="non-null"), "认证身份")
                self.reject(lambda ev: find(ev, SESSION, index)["responses"][0]["session"]["identity"].update(
                    user="non-null"), "认证身份")

    def test_out_of_scope_business_posts_are_rejected_as_soon_as_sent(self):
        for path in ("/api/TokenAuth/Authenticate", "/api/services/app/Account/IsTenantAvailable",
                     "/api/services/app/User/ChangeLanguage", "/signalr/negotiate"):
            with self.subTest(request=path):
                evidence = evidence_fixture()
                original = deepcopy(evidence)
                traffic = observed_traffic(evidence)
                evidence.update(original)
                traffic.request({"requestId": "canceled", "loaderId": "doc-1", "type": "XHR",
                                 "request": {"url": HOST + path, "method": "POST", "headers": {}}})
                traffic.failed({"requestId": "canceled", "canceled": True})
                self.assertEqual(1, evidence["unexpected"])
                with self.assertRaisesRegex(VerificationError, "超出匿名范围"):
                    check(evidence)

    def test_sealed_gate_names_each_mismatch_and_reports_actual_sha(self):
        names = ("abp-ng2-module", "abp-web-resources")
        packages = {name: {"matchesSealedArchive": True, "sha256": chr(97 + index) * 64}
                    for index, name in enumerate(names)}
        require_sealed(packages)
        for name in names:
            with self.subTest(package=name):
                changed = deepcopy(packages)
                changed[name]["matchesSealedArchive"] = False
                with self.assertRaisesRegex(VerificationError, f'{name}.*{changed[name]["sha256"]}'):
                    require_sealed(changed)

    def test_database_checks_identity_migrations_and_unique_enabled_host_seeds(self):
        identity = {"database": "run", "databaseId": 5, "databaseGuid": "current", "serverName": "dedicated"}
        state = {"identity": identity, "migrations": [{"migrationId": "first"}], "languageRows": [
            {"name": "en", "displayName": "English", "tenantId": None, "isDisabled": False, "isDeleted": False},
            {"name": "fr", "displayName": "Français", "tenantId": None, "isDisabled": False, "isDeleted": False},
        ]}
        check_language_database(state, identity, ["first"])
        with self.assertRaisesRegex(VerificationError, "专用新库"):
            check_language_database(state, identity | {"databaseGuid": "wrong"}, ["first"])
        with self.assertRaisesRegex(VerificationError, "迁移历史"):
            check_language_database(state, identity, [])
        for field, value in (("isDisabled", True), ("isDeleted", True), ("displayName", "French"), ("tenantId", 1)):
            with self.subTest(field=field):
                changed = deepcopy(state)
                changed["languageRows"][1][field] = value
                with self.assertRaisesRegex(VerificationError, "宿主 en、fr"):
                    check_language_database(changed, identity, ["first"])
        with self.assertRaisesRegex(VerificationError, "宿主 en、fr"):
            check_language_database(state | {"languageRows": state["languageRows"] * 2}, identity, ["first"])

    def test_input_block_keeps_other_side_and_lists_all_missing_phases(self):
        evidence = evidence_fixture()
        check(evidence)
        report = {"sides": {"public": {"status": "passed", "observation": evidence},
                            "pair": {"status": "input_incomparable"}}}
        self.assertEqual(1, LanguageSwitchRun.finish_report(report))
        self.assertIs(evidence, report["sides"]["public"]["observation"])
        self.assertEqual(list(PHASES), report["sides"]["pair"]["notRun"])
        self.assertEqual("not_run", report["comparison"]["status"])

    def test_equal_independently_valid_sides_require_cleanup_and_semantic_match(self):
        left, right = evidence_fixture(), evidence_fixture()
        check(left)
        check(right)
        report = {"sides": {"public": {"status": "passed", "observation": left},
                            "pair": {"status": "passed", "observation": right}}}
        self.assertEqual(0, LanguageSwitchRun.finish_report(deepcopy(report)))
        failed_cleanup = report | {"cleanupError": "container"}
        self.assertEqual(1, LanguageSwitchRun.finish_report(failed_cleanup))
        self.assertEqual("cleanup_failed", failed_cleanup["status"])
        find(right, SESSION, 1)["responses"][0]["session"]["application"]["releaseDate"] = "2026-11-28T11:00:00"
        check(right)
        self.assertEqual(1, LanguageSwitchRun.finish_report(report))
        self.assertEqual("cross_side_difference", report["status"])
        self.assertEqual([{"phase": "french", "fields": ["application"]}], report["comparison"]["differences"])


if __name__ == "__main__":
    unittest.main()
