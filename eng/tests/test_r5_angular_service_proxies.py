import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_service_proxies import (
    OPERATIONS, PROXY, SWAGGER, ProxyRun, check_new_proxy, check_scripts, check_search, check_swagger,
    compare_source, digest, require_absent, source_hashes,
)
from verify import VerificationError


class SwaggerTests(unittest.TestCase):
    host = "http://127.0.0.1:52621"

    def raw(self, missing=None):
        return json.dumps({"openapi": "3.0.1", "paths": {
            path: {verb: {"responses": {"200": {"description": "OK"}}}}
            for path, verb in OPERATIONS.items() if path != missing
        }}).encode()

    def receipt(self, data):
        return {"source": self.host + SWAGGER, "hostPid": 8, "status": 200, "sha256": digest(data)}

    def test_host_document_contains_each_required_operation(self):
        raw = self.raw()
        self.assertEqual(set(OPERATIONS), check_swagger(self.receipt(raw), raw, self.host, 8).keys())

    def test_path_and_method_suffice_when_host_does_not_declare_operation_ids(self):
        raw = self.raw()
        self.assertEqual({path: {"method": verb.upper(), "operationId": None} for path, verb in OPERATIONS.items()},
                         check_swagger(self.receipt(raw), raw, self.host, 8))

    def test_contract_missing_user_operation_blocks_generation(self):
        missing = next(path for path in OPERATIONS if path.endswith("User/GetAll"))
        raw = self.raw(missing)
        with self.assertRaisesRegex(VerificationError, "GET " + missing):
            check_swagger(self.receipt(raw), raw, self.host, 8)

    def test_swagger_from_other_host_is_rejected_with_matching_bytes(self):
        raw = self.raw()
        receipt = self.receipt(raw) | {"source": "http://127.0.0.1:52721" + SWAGGER}
        with self.assertRaisesRegex(VerificationError, "来源"):
            check_swagger(receipt, raw, self.host, 8)

    def test_generation_rechecks_original_swagger_bytes(self):
        raw = self.raw()
        with self.assertRaisesRegex(VerificationError, "原始字节摘要不符"):
            check_swagger(self.receipt(raw), raw + b"\n", self.host, 8)


class GenerationTests(unittest.TestCase):
    def test_preexisting_generation_target_rejected(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "proxy.ts"
            target.write_text("// 已有内容")
            with self.assertRaisesRegex(VerificationError, "输出目标已存在"):
                require_absent(target)

    def test_successful_command_without_new_output_is_rejected(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "proxy.ts"
            require_absent(target)
            with self.assertRaisesRegex(VerificationError, "未写出新的 TypeScript"):
                check_new_proxy(target, 0)

    def test_failed_generator_cannot_pass_with_output(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "proxy.ts"
            target.write_text("// Generated using the NSwag toolchain v14.2.0")
            with self.assertRaisesRegex(VerificationError, "退出 1"):
                check_new_proxy(target, 1)


class AngularInputTests(unittest.TestCase):
    def setUp(self):
        self.baseline = {PROXY: "original", "yarn.lock": "lock", "tsconfig.json": "ts"}

    def test_control_allows_zero_differences(self):
        self.assertTrue(compare_source(self.baseline, self.baseline)["matches"])
        self.assertFalse(compare_source(self.baseline, self.baseline | {PROXY: "changed"})["matches"])

    def test_candidate_accepts_identical_independent_generation(self):
        self.assertTrue(compare_source(self.baseline, self.baseline, "original")["matches"])

    def test_candidate_allows_only_independently_generated_bytes(self):
        self.assertTrue(compare_source(self.baseline, self.baseline | {PROXY: "fresh"}, "fresh")["matches"])
        self.assertFalse(compare_source(self.baseline, self.baseline | {PROXY: "patched"}, "fresh")["matches"])

    def test_candidate_reports_extra_build_input_removed_configuration_and_changed_lock(self):
        actual = {PROXY: "fresh", "yarn.lock": "other", "src/extra.ts": "added"}
        self.assertEqual({"added": ["src/extra.ts"], "deleted": ["tsconfig.json"],
                          "modified": [PROXY, "yarn.lock"], "matches": False},
                         compare_source(self.baseline, actual, "fresh"))

    def test_disk_inventory_includes_untracked_source_and_root_configuration(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("src", "node_modules"):
                (root / name).mkdir()
            for name in ("src/extra.ts", ".browserslistrc", "node_modules/local.js"):
                (root / name).write_bytes(b"a")
            self.assertEqual({key: digest(b"a") for key in ("src/extra.ts", ".browserslistrc")}, source_hashes(root))


class ScriptReceiptTests(unittest.TestCase):
    frontend = "http://127.0.0.1:52622"
    other = "http://127.0.0.1:52623"

    def receipt(self, path, sha, sent):
        url = self.frontend + "/" + path
        return {"requestUrl": url, "url": url, "status": 200, "sha256": sha, "cached": False,
                "sent": sent, "finished": sent + 1, "redirected": False}

    def setUp(self):
        self.files = {"main.js": "entry", "users-part.js": "users", "shared.js": "shared"}
        self.main = self.receipt("main.js", "entry", 1)
        self.lazy = self.receipt("users-part.js", "users", 7)

    def test_scripts_discovered_by_loading_sequence_and_path(self):
        self.assertEqual(["/users-part.js"], check_scripts([self.main, self.lazy], self.files, self.frontend, 6, 10))

    def test_entry_valid_but_users_script_from_other_side_is_rejected_even_with_same_bytes(self):
        self.lazy["url"] = self.other + "/users-part.js"
        with self.assertRaisesRegex(VerificationError, "来源.*users-part"):
            check_scripts([self.main, self.lazy], self.files, self.frontend, 6, 10)

    def test_entry_valid_but_users_script_content_from_other_side_is_rejected(self):
        self.lazy["sha256"] = "other-side-users"
        with self.assertRaisesRegex(VerificationError, "实收内容.*users-part"):
            check_scripts([self.main, self.lazy], self.files, self.frontend, 6, 10)

    def test_unexpected_later_shared_script_is_not_ignored(self):
        shared = self.receipt("shared.js", "changed", 11)
        with self.assertRaisesRegex(VerificationError, "实收内容.*shared"):
            check_scripts([self.main, self.lazy, shared], self.files, self.frontend, 6, 10)

    def test_entry_alone_does_not_prove_users_lazy_script(self):
        with self.assertRaisesRegex(VerificationError, "未观察到新加载"):
            check_scripts([self.main], self.files, self.frontend, 6, 10)


class SearchReceiptTests(unittest.TestCase):
    admin = [{"id": 2, "userName": "admin"}]
    zero = {"keyword": ["zero"], "isActiveSpecified": False, "totalCount": 0, "items": [],
            "userNameCells": [], "paginatorVisible": True, "paginatorTotal": 0}

    def setUp(self):
        self.hit = self.zero | {"keyword": ["admin"], "totalCount": 1, "items": self.admin,
                                "userNameCells": ["admin"], "paginatorTotal": 1}

    def test_searches_match_independent_sql_counts_rows_and_paginator(self):
        check_search(self.zero, "zero", [])
        check_search(self.hit, "admin", self.admin)

    def test_correct_username_with_wrong_id_is_rejected(self):
        other = self.hit | {"items": [{"id": 1, "userName": "admin"}]}
        with self.assertRaisesRegex(VerificationError, "SQL 用户 ID"):
            check_search(other, "admin", self.admin)

    def test_stale_rows_from_previous_query_are_rejected(self):
        with self.assertRaisesRegex(VerificationError, "页面用户数据行不符"):
            check_search(self.zero | {"userNameCells": ["admin"]}, "zero", [])

    def test_correct_http_and_dom_rows_do_not_mask_wrong_visible_paginator(self):
        for receipt, name, expected, wrong in ((self.zero, "zero", [], 1), (self.hit, "admin", self.admin, 0)):
            with self.subTest(keyword=name), self.assertRaisesRegex(VerificationError, "可见分页器总记录数不符"):
                check_search(receipt | {"paginatorTotal": wrong}, name, expected)

    def test_hidden_paginator_cannot_substitute_http_total(self):
        with self.assertRaisesRegex(VerificationError, "可见分页器总记录数不符"):
            check_search(self.hit | {"paginatorVisible": False}, "admin", self.admin)


class IndependentSideTests(unittest.TestCase):
    def setUp(self):
        self.run = object.__new__(ProxyRun)
        self.run.report = {"sides": {"control": {}, "generated": {}}}
        self.run.secrets = []
        self.run.workspace = Path("/fixture")
        self.run.save = Mock()
        self.run.swagger = Mock(return_value=self.run.workspace / "swagger.json")
        self.run.generate = Mock(return_value=(self.run.workspace / "proxy.ts", "fresh"))
        self.sources = {label: self.run.workspace / label for label in self.run.report["sides"]}

    def test_missing_swagger_operation_blocks_generation_and_preserves_control_build(self):
        self.run.swagger.side_effect = VerificationError("Swagger 缺少操作")
        self.run.build = Mock(return_value="control production")
        self.assertEqual({"control": "control production"}, self.run.sources_for_host(object(), self.sources))
        self.run.generate.assert_not_called()
        self.assertEqual("swagger", self.run.report["sides"]["generated"]["phase"])
        self.assertEqual("ready", self.run.report["sides"]["control"]["status"])

    def test_candidate_compile_failure_preserves_independent_control_build(self):
        self.run.build = Mock(side_effect=["control production", VerificationError("TypeScript 编译失败")])
        self.assertEqual({"control": "control production"}, self.run.sources_for_host(object(), self.sources))
        self.assertEqual("failed", self.run.report["sides"]["generated"]["status"])
        self.assertEqual("ready", self.run.report["sides"]["control"]["status"])
