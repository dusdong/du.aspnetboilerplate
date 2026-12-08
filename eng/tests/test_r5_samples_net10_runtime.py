from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
import tempfile
import unittest
from unittest.mock import Mock, patch


REPLAY_PATH = Path(__file__).resolve().parents[1] / "r5-samples-runtime/replay-net10.py"
SPEC = spec_from_file_location("replay_net10", REPLAY_PATH)
replay_net10 = module_from_spec(SPEC)
SPEC.loader.exec_module(replay_net10)


class R5SamplesNet10RuntimeTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        folder = Path(temporary)
        self.migrator = folder / "Migrator"
        self.migrator.mkdir()
        self.replay = replay_net10.Replay(folder, folder)
        self.identity = ["sql-server", self.replay.database, "5", "8affdc9e-4738-473a-b07c-67d606cf9f49",
                         "53", "16.0.4236.2", "Developer Edition"]
        self.replay.initial = replay_net10.identity(self.identity)
        process = Mock(pid=1003)
        process.wait.return_value = 0
        self.enterContext(patch.object(self.replay, "launch", return_value=process))
        self.enterContext(patch.object(replay_net10, "match_loaded"))
        observation = self.replay.initial | {
            "pid": process.pid,
            "migrator": "Microsoft.EntityFrameworkCore.Migrations.Internal.Migrator.Migrate",
            "commandId": "command-1",
            "clientConnectionId": "connection-1",
        }
        (self.migrator / "sql.jsonl").write_text(json.dumps(observation) + "\n", encoding="utf-8")
        self.history = [[migration_id, "9.0.18"] for migration_id in replay_net10.INPUT["migrationIds"]]

    def migrate(self):
        sql_output = "\n".join("\t".join(row) for row in [self.identity, *self.history])
        with patch.object(self.replay, "sql", return_value=CompletedProcess([], 0, stdout=sql_output)):
            self.replay.migrate(self.migrator, {})

    def test_preserves_written_product_versions_independently_of_runtime(self):
        self.history[-1][1] = "10.0.14"
        self.migrate()
        receipt = json.loads((self.migrator / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(len(receipt["migrations"]), 29)
        self.assertEqual(
            [(row["migrationId"], row["productVersion"]) for row in receipt["migrations"]],
            [(migration_id, product_version) for migration_id, product_version in self.history],
        )

    def test_rejects_reordered_migration_ids(self):
        self.history[0], self.history[1] = self.history[1], self.history[0]
        with self.assertRaisesRegex(ValueError, "有序 MigrationId"):
            self.migrate()

    def test_rejects_missing_migration_id(self):
        self.history.pop()
        with self.assertRaisesRegex(ValueError, "有序 MigrationId"):
            self.migrate()

    def test_rejects_blank_or_missing_product_version(self):
        migration_id = self.history[-1][0]
        for case, row in (("blank", [migration_id, " "]), ("missing", [migration_id])):
            with self.subTest(case=case):
                self.history[-1] = row
                with self.assertRaisesRegex(ValueError, "缺少实写 ProductVersion"):
                    self.migrate()


class R5SamplesNet10ReplayScopeTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def run_replay(self, options, roles, *, failures=None):
        index = self.folder / "index.json"
        index.write_text(json.dumps({"originals": {f"net10.0-{role}": {} for role in roles}}))
        original = self.folder / "published"
        original.mkdir()
        evidence = self.folder / "record"
        arguments = ["replay-net10.py", "--index", str(index), "--evidence", str(evidence), *options]
        replay = Mock(spec=replay_net10.Replay)
        replay.host = Mock(pid=1011) if "Web.Host" in roles else None
        if replay.host:
            replay.host.poll.return_value = 0
        replay.migrator = None
        replay.cid = None
        replay.volume_created = False
        replay.container_removed = False
        replay.volume_removed = False
        replay.work = self.folder
        if failures:
            for method, error in failures.items():
                getattr(replay, method).side_effect = error
        calls = []

        def stage(_material, role, *_args):
            calls.append(role)
            (evidence / role).mkdir()
            return self.folder, {}, original, {}, {}

        with patch("sys.argv", arguments), patch.object(replay_net10, "Replay", return_value=replay), \
                patch.object(replay_net10, "stage", side_effect=stage), \
                patch.object(replay_net10, "match_loaded"):
            code = replay_net10.main()
        return code, evidence, replay, calls

    def test_migrator_only_with_partial_pickup(self):
        code, evidence, replay, staged = self.run_replay(["--entry", "migrator"], ["Migrator"])
        self.assertEqual(code, 0)
        self.assertEqual(staged, ["Migrator"])
        replay.create_database.assert_called_once()
        replay.migrate.assert_called_once()
        replay.host_work.assert_not_called()
        replay.restore_host_fixture.assert_not_called()
        self.assertEqual(json.loads((evidence / "environment.json").read_text())["entries"], ["Migrator"])

    def test_host_only_prepares_fixture_without_migrator(self):
        export = {"backupSha256": "a" * 64}
        options = ["--entry", "host", "--host-fixture", str(self.folder / "fixture.json"),
                   "--host-fixture-sha256", "b" * 64]
        with patch.object(replay_net10, "load_host_fixture", return_value=export):
            code, evidence, replay, staged = self.run_replay(options, ["Web.Host"])
        self.assertEqual(code, 0)
        self.assertEqual(staged, ["Web.Host"])
        self.assertLess([call[0] for call in replay.mock_calls].index("restore_host_fixture"),
                        [call[0] for call in replay.mock_calls].index("host_work"))
        replay.migrate.assert_not_called()
        replay.create_database.assert_not_called()
        self.assertEqual(json.loads((evidence / "environment.json").read_text())["entries"], ["Web.Host"])

    def test_default_runs_both_in_order(self):
        code, evidence, replay, staged = self.run_replay([], ["Migrator", "Web.Host"])
        self.assertEqual(code, 0)
        self.assertEqual(staged, ["Migrator", "Web.Host"])
        methods = [call[0] for call in replay.mock_calls]
        self.assertLess(methods.index("create_database"), methods.index("migrate"))
        self.assertLess(methods.index("migrate"), methods.index("host_work"))
        replay.restore_host_fixture.assert_not_called()
        self.assertEqual(json.loads((evidence / "environment.json").read_text())["entries"], ["Migrator", "Web.Host"])

    def test_body_and_cleanup_errors_both_survive(self):
        code, evidence, _, _ = self.run_replay([], ["Migrator", "Web.Host"], failures={
            "host_work": ValueError("查询失败"), "cleanup": ValueError("Host 回收失败")})
        self.assertEqual(code, 1)
        self.assertEqual((evidence / "replay.exit").read_text().strip(), "1")
        self.assertIn("查询失败", (evidence / "replay.stderr").read_text())
        self.assertIn("Host 回收失败", (evidence / "replay.stderr").read_text())


class R5SamplesNet10CleanupTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.replay = replay_net10.Replay(folder, folder)
        self.replay.host = Mock(pid=1012)
        self.replay.host.poll.return_value = None

    def test_host_timeout_kills_and_records_real_exit(self):
        process = self.replay.host
        process.wait.side_effect = [TimeoutExpired("Host", 25), -9]
        with self.assertRaisesRegex(ValueError, "TERM 后超时"):
            self.replay.stop_host()
        process.terminate.assert_called_once_with()
        process.kill.assert_called_once_with()
        last = [json.loads(line) for line in self.replay.log_path.read_text().splitlines()][-1]
        self.assertEqual((last["pid"], last["exitCode"], last["termTimedOut"]), (process.pid, -9, True))

    def test_host_cleanup_failure_still_attempts_sql_cleanup(self):
        with patch.object(self.replay, "stop_host", side_effect=ValueError("Host 回收失败")), \
                patch.object(self.replay, "cleanup_sql") as cleanup_sql:
            with self.assertRaisesRegex(ValueError, "Host 回收失败"):
                self.replay.cleanup()
        cleanup_sql.assert_called_once_with()

    def test_force_wait_timeout_records_unverified_exit(self):
        process = self.replay.host
        process.wait.side_effect = [TimeoutExpired("Host", 25), TimeoutExpired("Host", 10)]
        with self.assertRaisesRegex(ValueError, "强制回收失败"):
            self.replay.stop_host()
        last = [json.loads(line) for line in self.replay.log_path.read_text().splitlines()][-1]
        self.assertEqual((last["step"], last["pid"], last["exitCode"]), ("Web.Host-kill-failed", process.pid, None))

    def test_sql_cleanup_does_not_remove_resources_if_owner_check_fails(self):
        self.replay.cid = "container-id"
        self.replay.volume_created = True
        with patch.object(self.replay, "assert_owner", side_effect=ValueError("归属不符")), \
                patch.object(self.replay, "run") as run:
            with self.assertRaisesRegex(ValueError, "归属不符"):
                self.replay.cleanup_sql()
        run.assert_not_called()
        self.assertFalse(self.replay.container_removed)
        self.assertFalse(self.replay.volume_removed)


class R5SamplesNet10SqlPreparationTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        evidence = folder / "evidence"
        evidence.mkdir()
        self.replay = replay_net10.Replay(folder, evidence)
        self.cid = "isolated-container"
        self.backup_sha = "a" * 64
        self.enterContext(patch.object(replay_net10.subprocess, "run", side_effect=self.run_command))

    def run_command(self, command, *, input, **_kwargs):
        output = ""
        code = 0
        if command[:2] == ["docker", "run"]:
            output = self.cid
        elif command[:2] == ["docker", "inspect"]:
            output = f"{self.cid} {self.replay.run_id} {self.replay.volume}"
        elif command[:3] == ["docker", "volume", "inspect"]:
            output = self.replay.run_id
        elif command[:2] == ["docker", "port"]:
            output = "127.0.0.1:1401"
        elif "sha256sum" in command:
            output = f"{self.backup_sha}  {command[-1]}"
        elif input and "COUNT(*) FROM sys.tables" in input:
            output = (f"sql-server\t{self.replay.database}\t5\t8affdc9e-4738-473a-b07c-67d606cf9f49"
                      "\t53\t16.0.4236.2\tDeveloper Edition\n0\n")
        elif input and "RESTORE DATABASE" in input:
            code = 1
        return CompletedProcess(command, code, stdout=output, stderr="")

    def step_input(self, step):
        return next(row["input"] for row in replay_net10.rows(self.replay.log_path) if row["step"] == step)

    def test_default_sql_preparation_keeps_original_receipt_filenames(self):
        self.replay.start_sql()
        self.replay.create_database()
        steps = ("image", "volume-create", "sql-start", "check-container", "check-volume",
                 "sql-port", "create-db", "initial-db")
        expected = {f"{step}.{suffix}" for step in steps for suffix in ("stdout", "stderr")}
        self.assertEqual({path.name for path in self.replay.evidence.iterdir()},
                         expected | {"commands.jsonl", "registration.json"})
        query = self.step_input("create-db")
        self.assertLess(query.index("database_id>4"), query.index("CREATE DATABASE"))

    def test_host_fixture_sql_checks_empty_instance_before_restore(self):
        self.replay.cid = self.cid
        fixture = {"sourceDatabase": "sts_b_abcdef123456", "backupSha256": self.backup_sha}
        with self.assertRaisesRegex(ValueError, "restore-fixture 退出 1"):
            self.replay.restore_host_fixture(fixture)
        query = self.step_input("restore-fixture")
        self.assertLess(query.index("database_id>4"), query.index("RESTORE VERIFYONLY"))
