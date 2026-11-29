"""CONF-01 的独立身份、请求归属、用户数据和退出判定。"""

from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_anonymous_user_configuration import (
    ADMIN, ANGULAR_INVENTORY, APP_CONFIG, AUTH, AUTH_COOKIES, DOCUMENT_PHASES, LOGIN, METHODS, PACKAGES, PAIR_FILES,
    PERMISSION, PHASES, SESSION, TEMPLATE, TENANT_API, USER_CONFIG, USERS, USERS_ROUTE, WORKFLOW, ZERO,
    ConfigurationRun, ConfigurationTraffic, associated_session_cookies, browser_logout_observation,
    browser_storage_receipt, check_database, check_logout_observation, check_normal_workflow, config_fields,
    digest, finish_configuration, logout_scope, main,
)
from r5_conf01_test_browser import browser_identity
from verify import VerificationError

FRONTEND = "http://127.0.0.1:52502"
HOST = "http://127.0.0.1:52501"
EXPECTED = {"index.html": "index", APP_CONFIG: "config", "/main-fixture.js": "main", "/scripts-fixture.js": "scripts"}
SEED = {
    "identity": {"database": "test"},
    "tenant": {"tenantId": 1, "tenancyName": "Default"},
    "account": {"userId": 2, "userName": ADMIN, "roleId": 3, "roleName": "Admin", "permission": PERMISSION},
    "themeOverrides": 0,
    "matches": {ZERO: [], ADMIN: [{"id": 2, "userName": ADMIN}]},
}


def fixture(label="public", frontend=FRONTEND):
    evidence = {"requests": [], "phases": {}, "actions": [], "pageErrors": 0}

    def exchange(path, loader, sent, *, is_document=False, business=False, logged=False):
        request_id = f"{label}-{sent}"
        row = {"id": request_id, "side": label, "loader": loader, "origin": HOST if business else frontend,
               "path": path, "method": METHODS.get(path, "GET"), "sent": sent, "finished": sent + 2,
               "document": is_document, "redirected": False,
               "wire": {"authorization": logged, "bearer": logged, "nonemptyAuthCookie": False},
               "reply": {"id": request_id, "loader": loader, "side": label, "sequence": sent + 1,
                         "status": 200, "sameEndpoint": True, "cors": business, "success": business}}
        evidence["requests"].append(row)
        return row

    loader = "prior"
    for index, name in enumerate(PHASES):
        seq = index * 100 + 1
        evidence["actions"].append({"phase": name, "side": label, "loader": loader, "sequence": seq})
        phase = evidence["phases"][name] = {"sampled": seq + 70}
        if name in DOCUMENT_PHASES:
            logged = name == "login"
            if name == "tenant":
                post = exchange(TENANT_API, loader, seq + 5, business=True)
                phase.update(transition=post["id"], submittedDefault=True, tenantPost={"state": 1, "tenantId": 1})
            elif logged:
                post = exchange(AUTH, loader, seq + 5, business=True)
                phase.update(transition=post["id"])
            loader = f"{label}-loader-{name}"
            row = exchange(LOGIN if name == "tenant" else "/", loader, seq + 10, is_document=True)
            row["reply"]["sha256"] = EXPECTED["index.html"]
            phase.update(loader=loader, sampleLoader=loader, document=row["id"], initialization={},
                         route="/app/about" if logged else LOGIN, formVisible=True, formEmpty=True,
                         tenantLabel="Default" if index else None)
            for offset, path in enumerate((APP_CONFIG, "/main-fixture.js", "/scripts-fixture.js", USER_CONFIG, SESSION)):
                business = path in (USER_CONFIG, SESSION)
                call = exchange(path, loader, seq + 20 + offset * 4, business=business, logged=logged)
                phase["initialization"][path] = call["id"]
                if not business:
                    call["reply"]["sha256"] = EXPECTED[path]
            permission = {"defined": {"object": True, "permission": "true"},
                          "granted": {"object": True, "permission": "true" if logged else "omitted"},
                          "language": "en", "theme": "red"}
            phase["getAll"] = deepcopy(permission) | {"userId": 2 if logged else None, "tenantId": 1 if index else None}
            phase["session"] = {"user": {"id": 2, "userName": ADMIN} if logged else None,
                                "tenant": {"id": 1, "tenancyName": "Default"} if index else None}
            phase["page"] = deepcopy(permission) | {"isGranted": logged, "tenantCookie": 1 if index else None,
                                                   "themeApi": "red", "navigation": "reload" if name == "tenant" else "navigate"}
        else:
            keyword = {"initialList": [], "emptySearch": [ZERO], "adminSearch": [ADMIN]}[name]
            row = exchange(USERS, loader, seq + 10, business=True, logged=True)
            row.update(keyword=keyword, isActiveSpecified=False)
            has_admin = name != "emptySearch"
            phase.update(request=row["id"], loader=loader, route=USERS_ROUTE,
                         totalCount=int(has_admin), items=deepcopy(SEED["matches"][ADMIN]) if has_admin else [],
                         userNameCells=[ADMIN] if has_admin else [])

    logout = evidence["phases"]["logout"]
    scope = {"side": label, "runId": "test-run", "beforeLoader": evidence["phases"]["login"]["loader"],
             "loader": logout["loader"],
             "requests": {path: logout["initialization"][path] for path in (USER_CONFIG, SESSION)}}
    receipt = {
        "scope": scope,
        "before": [{"name": name, "path": "/", "state": "nonempty"} for name in AUTH_COOKIES],
        "after": [{"name": name, "path": "/", "state": state}
                  for name, state in zip(AUTH_COOKIES, ("empty", "absent"))],
        "requests": {path: {"requestId": request_id, "bearer": False, "nonemptyAuthCookie": False}
                     for path, request_id in scope["requests"].items()},
    }
    return evidence, receipt


def request_for(evidence, phase, path):
    request_id = evidence["phases"][phase]["initialization"][path]
    return next(row for row in evidence["requests"] if row["id"] == request_id)


def passive_browser_fixture():
    evidence, _ = fixture()
    logged_in, after_logout = [next(row for row in evidence["requests"] if row["id"] == phase["document"])
                               for phase in (evidence["phases"]["login"], evidence["phases"]["logout"])]
    logged_in["wire"]["sessionCookies"] = [
        {"name": name, "path": "/", "state": "nonempty", "sent": True} for name in AUTH_COOKIES]
    asset = deepcopy(logged_in)
    asset.update(id="users-asset", document=False, path="/chunk-users.js", sent=302, finished=304)
    evidence["requests"].append(asset)
    after_logout["wire"]["sessionCookies"] = [
        {"name": AUTH_COOKIES[0], "path": "/", "state": "empty", "sent": True}]
    for endpoint in (USER_CONFIG, SESSION):
        request_for(evidence, "logout", endpoint)["wire"] = {
            "authorizationHeaderPresent": False, "sessionCookies": []}
    return evidence, logout_scope(evidence, "public", "test-run")


def context_storage_fixture(scope):
    return {
        "scope": {key: scope[key] for key in ("side", "runId", "beforeLoader", "loader")},
        "before": {"complete": True, "entries": [
            {"name": name, "path": "/", "state": "nonempty"} for name in AUTH_COOKIES]},
        "after": {"complete": True, "entries": [{"name": AUTH_COOKIES[0], "path": "/", "state": "empty"}]},
    }


def test_browser_snapshots(evidence, label):
    scope = logout_scope(evidence, label, "test-run")
    stored = context_storage_fixture(scope)
    loaders = {"initial": evidence["phases"]["initialHost"]["loader"],
               "before": scope["beforeLoader"], "after": scope["loader"]}
    return {
        phase: {"runId": "test-run", "side": label, "phase": phase, "tabId": 1,
                "contextId": f"private-{label}", "documentId": f"native-{phase}",
                "complete": True, "entries": stored[phase]["entries"] if phase != "initial" else [],
                "loader": loader}
        for phase, loader in loaders.items()
    }


def check(evidence, receipt, label="public"):
    check_normal_workflow(evidence, label, FRONTEND, HOST, EXPECTED, SEED)
    evidence["logoutAuth"] = receipt
    evidence.setdefault("logoutStorage", context_storage_fixture(logout_scope(evidence, label, "test-run")))
    check_logout_observation(evidence, label, "test-run")


def fixture_report(root):
    identity = SEED["identity"] | {"databaseId": 5}
    seed = deepcopy(SEED) | {"identity": identity}
    report = {"source": "live", "workflow": WORKFLOW, "schemaVersion": 1, "runId": "test-run",
              "template": {"commit": TEMPLATE}, "sealedOutputsUnchanged": True,
              "shared": {"databaseBeforeBrowser": seed, "databaseAfterBrowser": deepcopy(seed),
                         "finalIdentity": identity, "migrationIdentity": identity,
                         "processes": {"Web.Host": {"pid": 100, "address": HOST, "exitCode": 0},
                                       "Migrator": {"pid": 101, "exitCode": 0}}},
              "cleanup": {"temporaryDirectoriesRemaining": [], "chromeStopped": True,
                          "sqlRemoved": True, "sqlVolumesRemoved": True, "sqlPortReleased": True,
                          "backendPidsStopped": {"Web.Host": True, "Migrator": True},
                          "processExitCodes": {"Web.Host": 0, "Migrator": 0},
                          "portsReleased": {"52501": True, "52502": True, "52503": True}},
              "sides": {}}
    for label in ("public", "pair"):
        address = FRONTEND if label == "public" else "http://127.0.0.1:52503"
        evidence, receipt = fixture(label, address)
        evidence.update(logoutAuth=receipt, logoutStorage=context_storage_fixture(receipt["scope"]), contextClosed=True)
        manifest = root / f"{label}-served-files.json"
        files = {path.lstrip("/"): hash_value for path, hash_value in EXPECTED.items()}
        files.update({f"asset-{idx}": "fixture" for idx in range(1193 - len(files))})
        manifest.write_text(json.dumps({"files": files, "sha256": f"inventory-{label}"}))
        packages = {name: {"matchesSealedArchive": True, "sha256": values[-1]} for name, values in PACKAGES.items()}
        report["sides"][label] = {
            "status": "passed", "observation": evidence, "originalUnchanged": True,
            "input": {"productionFiles": 1193, "productionSha256": PAIR_FILES if label == "pair" else ANGULAR_INVENTORY,
                      "packages": packages},
            "hostPid": 100, "databaseIdentity": identity,
            "hostSqlSessions": [{"clientPid": 100, "database": identity["database"], "databaseId": identity["databaseId"]}],
            "frontend": {"address": address, "configChanges": {"remoteServiceBaseUrl": {"after": HOST}},
                         "inventorySha256": f"inventory-{label}",
                         "served": {"path": manifest.name, "sha256": digest(manifest.read_bytes())}},
        }
    return report


class ReportReviewTests(unittest.TestCase):
    def review(self, mutate, *, hash_matches=True):
        with TemporaryDirectory() as workspace:
            root = Path(workspace)
            report = fixture_report(root)
            mutate(report)
            path = root / "synthetic-report.json"
            original = json.dumps(report).encode()
            path.write_bytes(original)
            argv = ["conf", "review", "--report", str(path), "--report-sha256",
                    digest(original) if hash_matches else "0" * 64]
            stdout = StringIO()
            with patch("sys.argv", argv), redirect_stdout(stdout):
                code = main()
            self.assertEqual(path.read_bytes(), original)
        return code, json.loads(stdout.getvalue())

    def test_review_accepts_complete_same_run_status_only_evidence(self):
        code, summary = self.review(lambda _: None)
        self.assertEqual(code, 0)
        self.assertEqual(summary["status"], "passed")
        self.assertEqual({side["logoutEvidence"]["status"] for side in summary["sides"].values()}, {"passed"})

    @staticmethod
    def install_test_browser_evidence(report):
        report["testBrowser"] = browser_identity()
        report["browser"] = {"version": report["testBrowser"]["version"]}
        for label, side in report["sides"].items():
            evidence = side["observation"]
            evidence["testBrowserSnapshots"] = test_browser_snapshots(evidence, label)

    def test_review_accepts_separate_test_browser_contexts_and_checked_snapshots(self):
        code, summary = self.review(self.install_test_browser_evidence)
        self.assertEqual(code, 0)
        self.assertEqual(summary["status"], "passed")

    def test_review_rejects_reused_test_browser_context_ids_across_sides(self):
        def reuse_context(report):
            self.install_test_browser_evidence(report)
            for sample in report["sides"]["pair"]["observation"]["testBrowserSnapshots"].values():
                sample["contextId"] = "private-public"

        code, summary = self.review(reuse_context)
        self.assertEqual(code, 1)
        self.assertEqual(summary["status"], "both_failed")
        self.assertEqual({side["logoutEvidence"]["contextStorage"]["status"] for side in summary["sides"].values()},
                         {"wrong_scope"})

    def test_review_rejects_test_browser_report_with_wrong_input_identity(self):
        def wrong_browser(report):
            self.install_test_browser_evidence(report)
            report["browser"]["version"] = "wrong"

        code, summary = self.review(wrong_browser)
        self.assertEqual(code, 1)
        self.assertEqual(summary["status"], "input_incomparable")
        self.assertIn("测试浏览器报告身份不符", summary["reason"])
    def test_review_with_only_request_projection_cannot_pass_storage(self):
        def remove_storage(report):
            for side in report["sides"].values():
                side["observation"].pop("logoutStorage")

        code, summary = self.review(remove_storage)
        self.assertEqual(code, 1)
        self.assertEqual(summary["status"], "both_failed")
        self.assertEqual(summary["normalPathComparison"], "equal")
        self.assertEqual(summary["comparison"]["status"], "not_run")
        for side in summary["sides"].values():
            self.assertEqual(side["logoutEvidence"]["requestAuthentication"]["status"], "passed")
            self.assertEqual(side["logoutEvidence"]["contextStorage"]["status"], "missing")

    def test_review_unvisited_new_cookie_path_fails_one_side_and_preserves_other(self):
        for label in ("public", "pair"):
            for name in AUTH_COOKIES:
                with self.subTest(side=label, cookie=name):
                    def new_path(report):
                        evidence = report["sides"][label]["observation"]
                        evidence["logoutStorage"]["after"]["entries"].append(
                            {"name": name, "path": "/unvisited-fixture-path", "state": "nonempty"})
                        self.assertTrue(all(not row["path"].startswith("/unvisited-fixture-path")
                                            for row in evidence["requests"]))

                    code, summary = self.review(new_path)
                    self.assertEqual(code, 1)
                    self.assertEqual(summary["status"], "one_side_failed")
                    affected = summary["sides"][label]["logoutEvidence"]
                    self.assertEqual(affected["requestAuthentication"]["status"], "passed")
                    self.assertEqual(affected["contextStorage"]["status"], "nonconforming")
                    self.assertIn("全上下文存储仍有非空", affected["contextStorage"]["reason"])
                    self.assertEqual({side["status"] for name, side in summary["sides"].items() if name != label},
                                     {"passed"})

    def test_review_complete_storage_can_cover_an_unvisited_path_without_a_request(self):
        def cleared_path(report):
            storage = report["sides"]["public"]["observation"]["logoutStorage"]
            storage["before"]["entries"].append(
                {"name": AUTH_COOKIES[0], "path": "/unvisited-fixture-path", "state": "nonempty"})

        code, summary = self.review(cleared_path)
        self.assertEqual(code, 0)
        self.assertEqual(summary["sides"]["public"]["logoutEvidence"]["contextStorage"]["status"], "passed")

    def test_review_accepts_empty_same_name_and_path_in_two_partitions(self):
        def all_empty(report):
            self.install_test_browser_evidence(report)
            for side in report["sides"].values():
                evidence = side["observation"]
                after = evidence["testBrowserSnapshots"]["after"]["entries"]
                after.append(dict(after[0]))
                evidence["logoutStorage"]["after"]["entries"] = deepcopy(after)

        code, summary = self.review(all_empty)
        self.assertEqual(code, 0)
        self.assertEqual(summary["comparison"]["status"], "equal")

    def test_review_rejects_same_path_if_any_partition_is_nonempty_regardless_of_order(self):
        for states in (("empty", "nonempty"), ("nonempty", "empty")):
            with self.subTest(states=states):
                def one_side_remains_authenticated(report):
                    self.install_test_browser_evidence(report)
                    evidence = report["sides"]["public"]["observation"]
                    after = [{"name": AUTH_COOKIES[0], "path": "/", "state": state} for state in states]
                    evidence["testBrowserSnapshots"]["after"]["entries"] = after
                    evidence["logoutStorage"]["after"]["entries"] = deepcopy(after)

                code, summary = self.review(one_side_remains_authenticated)
                self.assertEqual(code, 1)
                self.assertEqual(summary["status"], "one_side_failed")
                public = summary["sides"]["public"]["logoutEvidence"]
                self.assertEqual(public["requestAuthentication"]["status"], "passed")
                self.assertEqual(public["contextStorage"]["status"], "nonconforming")
                self.assertIn("全上下文存储仍有非空", public["contextStorage"]["reason"])
                self.assertEqual(summary["sides"]["pair"]["status"], "passed")

    def test_review_rejects_full_storage_that_conflicts_with_observed_pre_logout_path(self):
        def conflict(report):
            before = report["sides"]["public"]["observation"]["logoutStorage"]["before"]["entries"]
            before[0]["path"] = "/different-fixture-path"

        code, summary = self.review(conflict)
        self.assertEqual(code, 1)
        result = summary["sides"]["public"]["logoutEvidence"]
        self.assertEqual(result["requestAuthentication"]["status"], "passed")
        self.assertEqual(result["contextStorage"]["status"], "nonconforming")
        self.assertIn("退出前的非空 Cookie 关联状态冲突", result["contextStorage"]["reason"])

    def test_review_only_accepts_complete_storage_bound_to_its_own_context(self):
        for case, change, expected in (
            ("partial", lambda store: store["after"].update(complete=False), "missing"),
            ("wrong side", lambda store: store["scope"].update(side="pair"), "wrong_scope"),
            ("missing phase", lambda store: store.pop("before"), "missing"),
            ("invalid coverage", lambda store: store["after"].update(complete=0), "nonconforming"),
        ):
            with self.subTest(case=case):
                code, summary = self.review(lambda report: change(report["sides"]["public"]["observation"]["logoutStorage"]))
                self.assertEqual(code, 1)
                self.assertEqual(summary["sides"]["public"]["logoutEvidence"]["contextStorage"]["status"], expected)
                self.assertEqual(summary["sides"]["pair"]["status"], "passed")

    def test_review_cannot_pass_without_complete_resource_cleanup(self):
        cleanup_cases = (
            ("missing record", lambda report: report.pop("cleanup"), "缺少资源终态"),
            ("temporary folder", lambda report: report["cleanup"].update(temporaryDirectoriesRemaining=["serve-fixture"]),
             "临时目录"),
            ("missing chrome status", lambda report: report["cleanup"].pop("chromeStopped"), "Chrome"),
            ("SQL still active", lambda report: report["cleanup"].update(sqlRemoved=False), "SQL"),
            ("missing backend stop", lambda report: report["cleanup"]["backendPidsStopped"].pop("Migrator"), "Migrator"),
            ("wrong exit code", lambda report: report["cleanup"]["processExitCodes"].update({"Web.Host": 2}), "Host"),
            ("missing port release", lambda report: report["cleanup"]["portsReleased"].pop("52503"), "监听"),
        )
        for label, change, reason in cleanup_cases:
            with self.subTest(case=label):
                code, summary = self.review(change)
                self.assertEqual(code, 1)
                self.assertEqual(summary["status"], "cleanup_failed")
                self.assertIn(reason, summary["cleanupError"])
                self.assertEqual({side["status"] for side in summary["sides"].values()}, {"passed"})

    def test_review_preserves_first_browser_failure_without_post_browser_sql_readback(self):
        def aborted(report):
            side = report["sides"]["public"]
            evidence = side["observation"]
            evidence["phases"] = {"initialHost": evidence["phases"]["initialHost"]}
            evidence.update(checkingPhase="tenant", activePhase="tenant")
            side.pop("hostSqlSessions")
            side.update(status="failed", phase="browser", failedStage="initialHost", reason="宿主 App.UiTheme 不符")

        code, summary = self.review(aborted)
        self.assertEqual(code, 1)
        self.assertEqual(summary["status"], "one_side_failed")
        failed, independent = summary["sides"]["public"], summary["sides"]["pair"]
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["failedStage"], "initialHost")
        self.assertEqual(failed["reason"], "宿主 App.UiTheme 不符")
        self.assertIn("login", failed["notRun"])
        self.assertEqual(independent["status"], "passed")

    def test_review_does_not_use_old_pass_flags_for_missing_observation(self):
        def missing(report):
            side = report["sides"]["public"]
            side["observation"].pop("logoutAuth")
            side["observation"].update(cleanupPassed=True, normalPathPassed=True)
            side["logoutEvidence"] = {"status": "passed"}

        code, summary = self.review(missing)
        self.assertEqual(code, 1)
        self.assertEqual(summary["sides"]["public"]["logoutEvidence"]["status"], "missing")
        self.assertEqual(summary["sides"]["pair"]["status"], "passed")

    def test_review_rejects_same_run_wrong_side_document_or_request(self):
        for field in ("side", "runId", "beforeLoader", "loader", "requestId"):
            with self.subTest(field=field):
                def change(report):
                    receipt = report["sides"]["public"]["observation"]["logoutAuth"]
                    entry = receipt["requests"][SESSION] if field == "requestId" else receipt["scope"]
                    entry[field] = "other"

                code, summary = self.review(change)
                self.assertEqual(code, 1)
                self.assertEqual(summary["sides"]["public"]["logoutEvidence"]["status"], "wrong_scope")

    def test_review_reports_nonconforming_observed_state(self):
        def nonconforming(report):
            report["sides"]["public"]["observation"]["logoutAuth"]["after"][0].update(state="nonempty")

        code, summary = self.review(nonconforming)
        self.assertEqual(code, 1)
        self.assertEqual(summary["sides"]["public"]["logoutEvidence"]["status"], "nonconforming")

    def test_review_rejects_conflict_with_actual_initialization_header_presence(self):
        def conflicting(report):
            evidence = report["sides"]["public"]["observation"]
            request_for(evidence, "logout", SESSION)["wire"] = {"authorizationHeaderPresent": True}

        code, summary = self.review(conflicting)
        self.assertEqual(code, 1)
        state = summary["sides"]["public"]["logoutEvidence"]
        self.assertEqual(state["status"], "nonconforming")
        self.assertEqual(state["authorizationHeader"][SESSION], "present")

    def test_review_does_not_use_old_normal_flag_to_accept_stale_page(self):
        def stale(report):
            evidence = report["sides"]["public"]["observation"]
            evidence["normalPathPassed"] = True
            evidence["phases"]["logout"]["sampleLoader"] = "old"

        code, summary = self.review(stale)
        self.assertEqual(code, 1)
        self.assertEqual(summary["sides"]["public"]["failedStage"], "logout")
        self.assertNotIn("logoutEvidence", summary["sides"]["public"])

    def test_review_rejects_observation_in_wrong_report_hash(self):
        code, summary = self.review(lambda _: None, hash_matches=False)
        self.assertEqual(code, 1)
        self.assertEqual(summary["status"], "input_incomparable")
        self.assertIn("SHA-256", summary["reason"])


class ConfigurationTests(unittest.TestCase):
    def reject(self, mutate, reason):
        evidence, receipt = fixture()
        mutate(evidence, receipt)
        with self.assertRaisesRegex(VerificationError, reason):
            check(evidence, receipt)

    def test_complete_workflow_accepts_empty_and_absent_cookie_states(self):
        evidence, receipt = fixture()
        check(evidence, receipt)
        self.assertIs(evidence["normalPathPassed"], True)

    def test_test_browser_snapshots_are_rebound_to_the_original_side_tab_and_document(self):
        for field, value in (("side", "pair"), ("loader", "wrong"), ("contextId", "wrong"),
                             ("tabId", 2), ("documentId", "native-before")):
            with self.subTest(field=field):
                evidence, _ = fixture()
                snapshots = test_browser_snapshots(evidence, "public")
                snapshots["after"][field] = value
                evidence["testBrowserSnapshots"] = snapshots
                with self.assertRaisesRegex(VerificationError, "归属不符|同一标签页"):
                    browser_storage_receipt(evidence, logout_scope(evidence, "public", "test-run"))

    def test_test_browser_snapshots_require_empty_initial_storage_and_complete_lifecycle(self):
        evidence, _ = fixture()
        snapshots = test_browser_snapshots(evidence, "public")
        evidence["testBrowserSnapshots"] = snapshots
        scope = logout_scope(evidence, "public", "test-run")
        snapshots["initial"]["entries"] = deepcopy(snapshots["before"]["entries"])
        with self.assertRaisesRegex(VerificationError, "已有认证 Cookie"):
            browser_storage_receipt(evidence, scope)
        snapshots["initial"]["entries"] = []
        del snapshots["after"]
        self.assertIsNone(browser_storage_receipt(evidence, scope))

    def test_missing_live_cleanup_receipt_preserves_normal_path_but_fails(self):
        evidence, _ = fixture()
        with self.assertRaisesRegex(VerificationError, "未采集"):
            check(evidence, None)
        self.assertIs(evidence["normalPathPassed"], True)

    def test_each_sealed_archive_can_independently_block_only_pair(self):
        source = (Path("fixture"), {}, {"packages": {name: {"matchesSealedArchive": True, "sha256": "a" * 64}
                                                      for name in PACKAGES}})
        for package in PACKAGES:
            for label, change in (("false", False), ("non-boolean", 1), ("missing", None)):
                with self.subTest(package=package, case=label):
                    pair_source = deepcopy(source)
                    entry = pair_source[2]["packages"][package]
                    if change is None:
                        del pair_source[2]["packages"][package]
                    else:
                        entry["matchesSealedArchive"] = change
                    instance = ConfigurationRun.__new__(ConfigurationRun)
                    instance.report = {"sides": {"pair": {}, "public": {}}}
                    with patch("r5_angular_anonymous_user_configuration.TenantSwitchRun.frontend_input",
                               side_effect=lambda side: pair_source if side == "pair" else source):
                        with self.assertRaisesRegex(VerificationError, package):
                            instance.frontend_input("pair")
                        self.assertIs(instance.frontend_input("public"), source)

    def test_reject_wrong_database_missing_grant_and_dirty_theme(self):
        for label, mutate, reason in (
            ("database", lambda state: state.update(identity={"database": "other"}), "实际库"),
            ("grant", lambda state: state["account"].update(permission=None), "授权"),
            ("override", lambda state: state.update(themeOverrides=1), "宿主题"),
            ("zero", lambda state: state["matches"].update({ZERO: [{"id": 2, "userName": ADMIN}]}), "SQL 搜索"),
        ):
            with self.subTest(case=label):
                state = deepcopy(SEED)
                mutate(state)
                with self.assertRaisesRegex(VerificationError, reason):
                    check_database(state, SEED["identity"])

    def test_false_does_not_mask_missing_definition(self):
        for source in ("getAll", "page"):
            with self.subTest(source=source):
                self.reject(lambda ev, _: ev["phases"]["initialHost"][source].update(
                    defined={"object": False}), "Pages.Users 定义")

    def test_theme_is_required_as_exact_string_in_each_observation(self):
        for source, field in (("getAll", "theme"), ("page", "theme"), ("page", "themeApi")):
            for label, value in (("missing", "omitted"), ("mistyped", True)):
                with self.subTest(source=source, field=field, case=label):
                    self.reject(lambda ev, _: ev["phases"]["initialHost"][source].update({field: value}), "App.UiTheme")

    def test_configuration_projection_refuses_boolean_permission_and_keeps_whitelist(self):
        payload = {"auth": {"allPermissions": {PERMISSION: True, "hidden": "data"}}, "extra": "data"}
        fields = config_fields(payload, SEED)
        self.assertEqual(fields["defined"], {"object": True, "permission": "invalid"})
        self.assertEqual(set(fields), {"tenantId", "userId", "defined", "granted", "theme", "language"})

    def test_login_identities_and_real_authorization_must_match_independently(self):
        self.reject(lambda ev, _: ev["phases"]["login"]["getAll"].update(userId=9), "SQL 身份")
        self.reject(lambda ev, _: ev["phases"]["login"]["session"]["user"].update(id=9), "SQL 身份")
        self.reject(lambda ev, _: request_for(ev, "login", SESSION)["wire"].update(bearer=False), "实发身份")

    def test_wire_event_arriving_before_request_is_linked_without_header_values(self):
        page = Mock()
        page.context.new_cdp_session.return_value.send.return_value = {"frameTree": {"frame": {"id": "frame"}}}
        evidence = {}
        traffic = ConfigurationTraffic(page, FRONTEND, HOST, "public", evidence, SEED, ())
        request = {"frameId": "frame", "requestId": "query-1", "loaderId": "document",
                   "request": {"url": HOST + USERS, "method": "GET"}}
        # 仅用合成标记验证乱序配对和字段白名单。
        traffic.extra({"requestId": "query-1", "headers": {"Authorization": "Bearer synthetic-example"},
                       "associatedCookies": []})
        traffic.request(request)
        self.assertEqual(evidence["requests"][0]["wire"], {
            "bearer": True, "authorization": True, "nonemptyAuthCookie": False,
            "sessionCookies": [], "sessionCookiesConflict": False})
        self.assertEqual(traffic.wire, {})

    def test_logout_wire_event_only_reads_header_names(self):
        class NamesOnly(dict):
            def items(self):
                raise AssertionError("退出后不可读取实发头值")

        page = Mock()
        page.context.new_cdp_session.return_value.send.return_value = {"frameTree": {"frame": {"id": "frame"}}}
        evidence = {}
        traffic = ConfigurationTraffic(page, FRONTEND, HOST, "public", evidence, SEED, ())
        traffic.auth_observation = False
        traffic.extra({"requestId": "new-init", "headers": NamesOnly({"Cookie": object()})})
        traffic.request({"frameId": "frame", "requestId": "new-init", "loaderId": "new-document",
                         "request": {"url": HOST + USER_CONFIG, "method": "GET"}})
        self.assertEqual(evidence["requests"][0]["wire"], {"authorizationHeaderPresent": False})

    def test_passive_cookie_metadata_uses_size_without_reading_or_saving_values(self):
        class MetadataOnly(dict):
            def get(self, name, default=None):
                if name == "value":
                    raise AssertionError("不能读取 Cookie 值")
                return super().get(name, default)

            def __getitem__(self, name):
                if name == "value":
                    raise AssertionError("不能读取 Cookie 值")
                return super().__getitem__(name)

        event = {"associatedCookies": [
            {"cookie": MetadataOnly(name=AUTH_COOKIES[0], path="/", size=len(AUTH_COOKIES[0])), "blockedReasons": []},
            {"cookie": MetadataOnly(name=AUTH_COOKIES[1], path="/synthetic", size=len(AUTH_COOKIES[1]) + 1),
             "blockedReasons": ["synthetic-block"]},
        ]}
        self.assertEqual(associated_session_cookies(event), [
            {"name": AUTH_COOKIES[0], "path": "/", "state": "empty", "sent": True},
            {"name": AUTH_COOKIES[1], "path": "/synthetic", "state": "nonempty", "sent": False},
        ])
        event["associatedCookies"][0]["cookie"].pop("size")
        self.assertIsNone(associated_session_cookies(event))

    def test_live_projection_binds_latest_natural_first_party_request_and_new_requests(self):
        evidence, scope = passive_browser_fixture()
        row = next(row for row in evidence["requests"] if row["id"] == evidence["phases"]["login"]["document"])
        lazy = deepcopy(row)
        lazy.update(id="natural-first-party", document=False, path="/chunk-fixture.js", sent=305, finished=307)
        evidence["requests"].append(lazy)
        receipt = browser_logout_observation(evidence, scope)
        self.assertEqual(receipt["basis"]["beforeRequestId"], lazy["id"])
        self.assertEqual({item["state"] for item in receipt["before"]}, {"nonempty"})
        self.assertEqual({item["name"]: item["state"] for item in receipt["after"]},
                         dict(zip(AUTH_COOKIES, ("empty", "absent"))))
        self.assertEqual({row["nonemptyAuthCookie"] for row in receipt["requests"].values()}, {False})
        evidence["logoutAuth"] = receipt
        evidence["logoutStorage"] = context_storage_fixture(scope)
        check_logout_observation(evidence, "public", "test-run")

    def test_live_projection_keeps_uncovered_path_and_missing_wire_unverified(self):
        evidence, scope = passive_browser_fixture()
        before = next(row for row in evidence["requests"] if row["id"] == "users-asset")
        before["wire"]["sessionCookies"][1]["path"] = "/synthetic"
        request_for(evidence, "logout", SESSION)["wire"].pop("sessionCookies")
        receipt = browser_logout_observation(evidence, scope)
        self.assertEqual({item["name"] for item in receipt["after"]}, {AUTH_COOKIES[0]})
        self.assertNotIn(SESSION, receipt["requests"])
        evidence["logoutAuth"] = receipt
        with self.assertRaisesRegex(VerificationError, "缺少退出后新初始化请求"):
            check_logout_observation(evidence, "public", "test-run")

    def test_live_projection_requires_an_observation_after_opening_users(self):
        evidence, scope = passive_browser_fixture()
        evidence["requests"].pop()
        receipt = browser_logout_observation(evidence, scope)
        self.assertIsNone(receipt["basis"]["beforeRequestId"])
        evidence["logoutAuth"] = receipt
        with self.assertRaisesRegex(VerificationError, "完整认证 Cookie 存储清单"):
            check_logout_observation(evidence, "public", "test-run")

    def test_live_projection_does_not_discard_nonempty_state_from_natural_request(self):
        evidence, scope = passive_browser_fixture()
        wire = request_for(evidence, "logout", SESSION)["wire"]
        wire["sessionCookies"] = [{"name": AUTH_COOKIES[1], "path": "/", "state": "nonempty", "sent": True}]
        receipt = browser_logout_observation(evidence, scope)
        self.assertIs(receipt["requests"][SESSION]["nonemptyAuthCookie"], True)
        evidence["logoutAuth"] = receipt
        with self.assertRaisesRegex(VerificationError, "实发认证状态不符"):
            check_logout_observation(evidence, "public", "test-run")

    def test_same_path_request_cookies_keep_sent_and_nonempty_evidence_on_each_record(self):
        for empty_sent, nonempty_sent, expected in ((True, False, False), (False, True, True)):
            for order in (("empty", "nonempty"), ("nonempty", "empty")):
                with self.subTest(order=order, nonempty_sent=nonempty_sent):
                    evidence, scope = passive_browser_fixture()
                    wire = request_for(evidence, "logout", SESSION)["wire"]
                    sent = {"empty": empty_sent, "nonempty": nonempty_sent}
                    wire["sessionCookies"] = [{"name": AUTH_COOKIES[0], "path": "/", "state": state, "sent": sent[state]}
                                              for state in order]
                    receipt = browser_logout_observation(evidence, scope)
                    self.assertIs(receipt["requests"][SESSION]["nonemptyAuthCookie"], expected)
                    self.assertIs(receipt["requests"][USER_CONFIG]["nonemptyAuthCookie"], False)
                    self.assertFalse(receipt["basis"]["conflict"])
                    after = [row for row in receipt["after"] if row["name"] == AUTH_COOKIES[0]]
                    self.assertEqual(after, [{"name": AUTH_COOKIES[0], "path": "/", "state": "nonempty"}])

    def test_live_projection_rejects_conflict_or_receipt_detached_from_its_metadata(self):
        evidence, scope = passive_browser_fixture()
        request = request_for(evidence, "logout", SESSION)
        request["wire"]["sessionCookiesConflict"] = True
        evidence["logoutAuth"] = browser_logout_observation(evidence, scope)
        with self.assertRaisesRegex(VerificationError, "实发头名不一致"):
            check_logout_observation(evidence, "public", "test-run")
        request["wire"]["sessionCookiesConflict"] = False
        with self.assertRaisesRegex(VerificationError, "浏览器事件不一致"):
            check_logout_observation(evidence, "public", "test-run")

    def test_same_username_with_other_sql_user_id_is_rejected(self):
        self.reject(lambda ev, _: ev["phases"]["adminSearch"]["items"][0].update(id=100), "响应与 SQL")

    def test_correct_reply_with_stale_rendering_is_rejected(self):
        for name, old_rows in (("emptySearch", [ADMIN]), ("adminSearch", [])):
            with self.subTest(phase=name):
                self.reject(lambda ev, _: ev["phases"][name].update(userNameCells=old_rows), "真实数据行")

    def test_initial_query_cannot_fill_a_search_receipt(self):
        self.reject(lambda ev, _: ev["phases"]["emptySearch"].update(
            request=ev["phases"]["initialList"]["request"]), "列表请求数量或顺序")

    def test_search_uses_the_same_optional_activity_filter_as_sql(self):
        def change_request(evidence, _):
            request_id = evidence["phases"]["emptySearch"]["request"]
            next(row for row in evidence["requests"] if row["id"] == request_id)["isActiveSpecified"] = True

        self.reject(change_request, "IsActive")

    def test_request_and_response_cannot_be_borrowed_from_another_document_or_side(self):
        self.reject(lambda ev, _: request_for(ev, "logout", SESSION).update(
            reply=request_for(ev, "tenant", SESSION)["reply"]), "归属")
        self.reject(lambda ev, _: request_for(ev, "logout", USER_CONFIG)["reply"].update(side="pair"), "归属")

    def test_both_sides_with_same_missing_definition_remain_failed(self):
        report = {"sides": {}}
        for label in ("public", "pair"):
            evidence, receipt = fixture(label)
            evidence["phases"]["initialHost"]["page"]["defined"]["object"] = False
            with self.assertRaisesRegex(VerificationError, "定义"):
                check(evidence, receipt, label)
            report["sides"][label] = {"status": "failed", "observation": evidence}
        self.assertEqual(finish_configuration(report), 1)
        self.assertEqual(report["status"], "both_failed")
        self.assertEqual(report["comparison"]["status"], "not_run")

    def test_each_cookie_needs_a_nonempty_pre_logout_baseline(self):
        for index, name in enumerate(AUTH_COOKIES):
            with self.subTest(cookie=name, case="absent"):
                evidence, receipt = fixture()
                evidence["logoutStorage"] = context_storage_fixture(receipt["scope"])
                evidence["logoutStorage"]["before"]["entries"].pop(index)
                with self.assertRaisesRegex(VerificationError, "非空基线不符"):
                    check(evidence, receipt)
            with self.subTest(cookie=name, case="empty"):
                evidence, receipt = fixture()
                evidence["logoutStorage"] = context_storage_fixture(receipt["scope"])
                evidence["logoutStorage"]["before"]["entries"][index].update(state="empty")
                with self.assertRaisesRegex(VerificationError, "非空基线不符"):
                    check(evidence, receipt)

    def test_complete_storage_cannot_conflict_with_nonempty_network_association(self):
        for name in AUTH_COOKIES:
            with self.subTest(cookie=name):
                self.reject(lambda _ev, rec: rec["after"].append(
                    {"name": name, "path": "/synthetic", "state": "nonempty"}), "非空 Cookie 关联状态冲突")

    def test_either_new_request_carrying_a_synthetic_auth_marker_fails(self):
        for path in (USER_CONFIG, SESSION):
            for flag in ("bearer", "nonemptyAuthCookie"):
                with self.subTest(request=path, flag=flag):
                    self.reject(lambda _ev, rec: rec["requests"][path].update({flag: True}), "实发认证状态")

    def test_stale_page_and_wrong_receipt_scope_fail(self):
        self.reject(lambda ev, _: ev["phases"]["logout"].update(sampleLoader=ev["phases"]["tenant"]["loader"]),
                    "页面采样归属")
        self.reject(lambda _ev, rec: rec["scope"].update(loader="stale"), "主文档归属")
        self.reject(lambda ev, _: ev["phases"]["emptySearch"].update(sampled=9000), "页面证据陈旧")

    def test_only_two_independent_full_passes_can_pass_aggregate(self):
        report = {"runId": "test-run", "sides": {}}
        for label in ("public", "pair"):
            evidence, receipt = fixture(label)
            check(evidence, receipt, label)
            report["sides"][label] = {"status": "passed", "observation": evidence}
        self.assertEqual(finish_configuration(report), 0)
        self.assertEqual(report["comparison"]["status"], "equal")
        report["sides"]["pair"]["status"] = "input_incomparable"
        self.assertEqual(finish_configuration(report), 1)
        self.assertEqual(report["sides"]["public"]["status"], "passed")
        self.assertEqual(report["comparison"]["status"], "not_run")


if __name__ == "__main__":
    unittest.main()
