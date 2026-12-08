from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlencode


VERIFY_PATH = Path(__file__).resolve().parents[1] / "r5-samples-runtime/verify-evidence.py"
SPEC = spec_from_file_location("verify_evidence", VERIFY_PATH)
verify_evidence = module_from_spec(SPEC)
SPEC.loader.exec_module(verify_evidence)


class R5SamplesOfflineEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        fixed = json.loads(VERIFY_PATH.with_name("net10-input.json").read_text(encoding="utf-8"))
        self.arguments = ["verify-evidence.py"]
        self.observations = {}
        self.commands = {}
        self.history = [{"migrationId": mid, "productVersion": "9.0.18"} for mid in fixed["migrationIds"]]
        for major, patch_level in ((9, "9.0.10"), (10, "10.0.15")):
            root = self.folder / f"net{major}"
            migrator = root / "Migrator"
            migrator.mkdir(parents=True)
            self.arguments.extend([f"--net{major}", str(root), str(self.folder / f"net{major}.sha256")])
            database = {"serverName": f"server-{major}", "database": f"db-{major}", "databaseId": 5,
                        "databaseGuid": f"guid-{major}", "sessionId": 8, "productVersion": "16.0", "edition": "Test"}
            container = f"server-{major}-container"
            (root / "environment.json").write_text(json.dumps({
                "samplesCommit": fixed["samplesCommit"], "runtime": patch_level,
            }), encoding="utf-8")
            self.commands[major] = [
                {"step": "Migrator-start", "pid": 1000 + major},
                {"step": "Migrator-exit", "exitCode": 0},
                {"step": "migration-history", "exitCode": 0,
                 "command": ["docker", "exec", container, "-d", database["database"]]},
            ]
            history_text = ["\t".join(str(value) for value in database.values())]
            history_text.extend(f"{row['migrationId']}\t{row['productVersion']}" for row in self.history)
            (root / "migration-history.stdout").write_text("\n".join(history_text) + "\n", encoding="utf-8")
            (migrator / "result.json").write_text(json.dumps({
                "pid": 1000 + major, "exitCode": 0, "database": database, "migrations": self.history,
            }), encoding="utf-8")
            observation = database | {
                "pid": 1000 + major, "context": "SimpleTaskSystem.EntityFrameworkCore.SimpleTaskSystemDbContext",
                "migrator": "Microsoft.EntityFrameworkCore.Migrations.Internal.Migrator.Migrate",
                "eventName": "Microsoft.EntityFrameworkCore.Database.Command.CommandExecuting",
                "commandId": "command-1", "connectionId": "connection", "clientConnectionId": "client",
            }
            self.observations[major] = (migrator / "sql.jsonl", observation)
            self.write_observation(major, json.dumps(observation | {"commandId": "command-2"}))
            self.write_host(root, major, database, container, history_text[0])

    def write_commands(self, major):
        path = self.folder / f"net{major}/commands.jsonl"
        path.write_text("".join(json.dumps(command) + "\n" for command in self.commands[major]), encoding="utf-8")

    def write_host(self, root, major, database, container, identity):
        host = root / "Web.Host"
        host.mkdir()
        pid = 2000 + major
        key = f"user-{major}"
        admin = {"id": 2, "userName": "admin"}
        tenant = {"id": 1, "tenancyName": "Default"}
        user = {"id": 42, "userName": key}
        markers = {"anonymous": "anon-1", "authorized": "auth-1"}
        (root / "registration.json").write_text(json.dumps({
            "database": database, "containerId": container, "runId": str(major), "businessKey": key,
            "tenant": tenant, "markers": markers,
        }), encoding="utf-8")
        (root / "host-readback.stdout").write_text(f"{identity}\n42\t1\t{key}\n2\t1\tadmin\n1\tDefault\n",
                                                  encoding="utf-8")
        commands = self.commands[major]
        commands.extend([
            {"step": "Web.Host-start", "pid": pid},
            {"step": "host-readback", "exitCode": 0, "command": ["docker", "exec", container, "-d", database["database"]]},
        ])
        path = "/api/services/app/User/GetAll"
        bodies = {
            "session": (200, {"result": {"user": admin, "tenant": tenant}}),
            "create": (200, {"result": user}),
            "anonymous": (401, {"result": None, "success": False}),
            "authorized": (200, {"result": {"totalCount": 1, "items": [user]}, "success": True}),
        }
        events = []
        for label, (status, payload) in bodies.items():
            raw = json.dumps(payload).encode("utf-8")
            (host / f"{label}.body").write_bytes(raw)
            headers = {"Abp-TenantId": "1"}
            if label != "anonymous":
                headers["Authorization"] = "<private>"
            command = {"step": "create-user" if label == "create" else label, "hostPid": pid,
                       "status": status, "bodyBytes": len(raw), "requestHeaders": headers}
            commands.append(command)
            if label in markers:
                query = urlencode({"Keyword": key, "SkipCount": 0, "MaxResultCount": 10, "r3RollbackRequest": markers[label]})
                command.update({"url": f"http://127.0.0.1{path}?{query}", "method": "GET"})
                link = {"pid": pid, "requestId": markers[label], "activityId": f"activity-{label}"}
                events.append(link | {"kind": "request", "method": "GET", "path": path, "keyword": key})
                if label == "authorized":
                    for step in ("count", "list"):
                        sql = link | {"step": step, "commandId": f"command-{step}"}
                        events.append(database | sql | {"kind": "connection", "connectionId": "connection",
                                      "clientConnectionId": "client", "context": verify_evidence.EF_CONTEXT})
                        events.append(sql | {"kind": "completed"})
                events.append(link | {"kind": "response", "status": status})
        (host / "sql.jsonl").write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
        (host / "result.json").write_text(json.dumps({
            "pid": pid, "database": database, "markers": markers, "tenant": tenant, "user": user, "sessionUser": admin,
            "anonymous": 401, "authorized": 200, "totalCount": 1,
        }), encoding="utf-8")
        self.write_commands(major)

    def write_observation(self, major, second_line):
        path, event = self.observations[major]
        path.write_text(json.dumps(event) + "\n" + second_line + "\n", encoding="utf-8")

    def verify(self):
        # 模拟无关的清单、进程和包资产分项通过，实际执行业务复核与 CLI 汇总。
        output = io.StringIO()
        with patch("sys.argv", self.arguments), redirect_stdout(output), \
                patch.object(verify_evidence, "verify_manifest", return_value={"matched": 85}), \
                patch.object(verify_evidence.Run, "process", return_value={"exitCode": 0}), \
                patch.object(verify_evidence.Run, "provider", return_value={"loaded": True}):
            code = verify_evidence.main()
        return code, json.loads(output.getvalue())

    def assert_local_failure(self, location, reason, target="net9.0/Migrator/迁移和数据库"):
        code, report = self.verify()
        checks = report["checks"]
        self.assertEqual(code, 1)
        self.assertFalse(report["passed"])
        self.assertEqual({key for key, result in checks.items() if not result["passed"]}, {target})
        self.assertIn(location, checks[target]["error"])
        self.assertIn(reason, checks[target]["error"])
        self.assertEqual(checks["net10.0/Migrator/迁移和数据库"]["migrations"], self.history)
        self.assertEqual(checks["net10.0/Web.Host/认证和数据库"]["authorized"]["status"], 200)
        self.assertTrue(checks["两代隔离"]["passed"])

    def test_keeps_other_checks_when_migrator_field_is_not_a_string(self):
        _, event = self.observations[9]
        for name, migrator in (("null", None), ("integer", 12)):
            with self.subTest(case=name):
                self.write_observation(9, json.dumps(event | {"migrator": migrator, "commandId": "command-2"}))
                self.assert_local_failure("Migrator/sql.jsonl:2", "migrator")

    def test_locates_non_object_migration_row(self):
        self.write_observation(9, "[]")
        self.assert_local_failure("Migrator/sql.jsonl:2", "JSON 对象")

    def test_locates_invalid_json_in_migration_row(self):
        self.write_observation(9, "{")
        self.assert_local_failure("Migrator/sql.jsonl:2", "JSON")

    def test_locates_invalid_utf8_on_migration_line(self):
        path, event = self.observations[9]
        path.write_bytes((json.dumps(event) + "\r\n").encode() + b'{"context":"\xff"}\r\n')
        self.assert_local_failure("Migrator/sql.jsonl:2", "UTF-8")

    def test_locates_first_and_repeated_migration_lines(self):
        _, event = self.observations[9]
        self.write_observation(9, json.dumps(event))
        self.assert_local_failure("Migrator/sql.jsonl:2", "首次见于第 1 行")

    def test_reports_empty_migration_file(self):
        path, _ = self.observations[9]
        path.write_bytes(b"")
        self.assert_local_failure("Migrator/sql.jsonl", "没有迁移命令记录")

    def test_locates_invalid_authorized_request_headers(self):
        row = self.commands[9][-1]
        for case, value in (("null", None), ("scalar", 12), ("array", []), ("missing", None)):
            with self.subTest(case=case):
                row["requestHeaders"] = value
                if case == "missing":
                    del row["requestHeaders"]
                self.write_commands(9)
                self.assert_local_failure("commands.jsonl:9 authorized", "requestHeaders 应为 JSON 对象",
                                          "net9.0/Web.Host/认证和数据库")

    def test_locates_invalid_authorized_request_url(self):
        self.commands[9][-1]["url"] = 12
        self.write_commands(9)
        self.assert_local_failure("commands.jsonl:9 authorized", "url 应为字符串",
                                  "net9.0/Web.Host/认证和数据库")

    def test_reports_non_object_session_user(self):
        path = self.folder / "net9/Web.Host/session.body"
        raw = path.read_bytes()
        session = json.loads(raw)
        session["result"]["user"] = []
        path.write_bytes(json.dumps(session).encode().ljust(len(raw)))
        self.assert_local_failure("session.body", "原始会话",
                                  "net9.0/Web.Host/认证和数据库")

    def test_reports_non_object_host_markers(self):
        path = self.folder / "net9/registration.json"
        registration = json.loads(path.read_bytes())
        registration["markers"] = None
        path.write_text(json.dumps(registration), encoding="utf-8")
        self.assert_local_failure("registration.json", "Host markers 应为 JSON 对象",
                                  "net9.0/Web.Host/认证和数据库")

    def test_restored_migration_row_returns_success(self):
        _, event = self.observations[9]
        self.write_observation(9, json.dumps(event | {"migrator": None}))
        self.assert_local_failure("Migrator/sql.jsonl:2", "migrator")
        self.write_observation(9, json.dumps(event | {"commandId": "command-2"}))
        code, report = self.verify()
        self.assertEqual(code, 0)
        self.assertTrue(report["passed"])
        self.assertEqual(len(report["checks"]), 19)
        self.assertTrue(all(row["passed"] for row in report["checks"].values()))
        self.assertEqual(report["checks"]["net9.0/Migrator/迁移和数据库"]["commandCount"], 2)
