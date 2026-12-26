"""在旧索引副本和离线替身上固定历史发行入口与共享调用。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import consume_106_ready as consumer
    import existing_106 as existing
    import observe_106 as observation
    import publish_106_stable as publishing
    import r5_oidc as oidc
    import rehearse_106_stable_release as rehearsal
    import rehearse_106_transition as transition
    import release_readiness as readiness
    from verify import ROOT, VerificationError
finally:
    sys.path.pop(0)


class ReleaseCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory()))
        self.copy = Path(shutil.copyfile(publishing.INDEX, self.work / publishing.INDEX.name))
        self.enterContext(patch.object(publishing, "INDEX", self.copy))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("禁止联网")))

    def test_frozen_sources_and_tools(self):
        index = publishing.load(self.copy, readiness.INDEX_SHA)
        with readiness.offline_git():
            self.assertEqual(readiness.gitlinks(index["releaseCommit"]), index["gitlinks"])
            self.assertEqual(readiness.gitlinks(readiness.REVISION_TOOLS), readiness.login.EXECUTION_GITLINKS)
            for name in ("prepare_106_stable_packages.py", "release_plan.py", "stable106.targets"):
                blob = readiness.git(".", "cat-file", "blob", index["releaseCommit"] + ":eng/" + name)
                self.assertEqual(readiness.stable.sha(blob), index["tools"][name], name)
            final = readiness.git(".", "cat-file", "blob",
                                  readiness.FINAL_TOOLS + ":eng/prepare_106_stable_packages.py")
            self.assertEqual(readiness.stable.sha(final), readiness.FINAL_TOOL_SHA)

    def test_plan_receipt_and_blocked_archives(self):
        original = self.copy.read_bytes()
        rows = json.loads(original)["archives"]
        args = ["plan", "--workflow-commit", "a" * 40, "--tag-commit", "b" * 40, "--tag-object", "c" * 40,
                "--draft-id", "101", "--asset-id", "102", "--login-run", "103", "--archive"]
        for n in (1, 3, 4, 13, 14):
            row = rows[n - 1]
            out, err = StringIO(), StringIO()
            with self.subTest(sequence=n), redirect_stdout(out), redirect_stderr(err), patch(
                    "subprocess.Popen", side_effect=AssertionError):
                code = publishing.main([*args, Path(row["path"]).name])
                if n == 1:
                    self.assertEqual((code, err.getvalue()), (0, ""))
                    receipt = json.loads(out.getvalue())
                    self.assertEqual(set(receipt), set(publishing.Release().identity) | {
                        "workflowCommit", "tagCommit", "tagObject", "draftId", "assetId", "loginRun", "fileName",
                        "sequence", "packageId", "packageVersion", "productionCommit", "kind", "bytes", "uploadSha256"})
                    self.assertEqual((receipt["sequence"], receipt["packageId"], receipt["uploadSha256"],
                                      receipt["manifestSha256"], receipt["inventorySha256"]),
                                     (1, "Du.Abp", row["sha256"], rehearsal.BATCHES["final"], readiness.INDEX_SHA))
                else:
                    self.assertEqual((code, out.getvalue()), (1, ""))
                    self.assertIn("禁止新申请", err.getvalue())
        self.assertEqual(self.copy.read_bytes(), original)
        self.assertEqual(list(self.work.iterdir()), [self.copy])
        self.copy.write_bytes(original + b" ")
        with self.assertRaisesRegex(VerificationError, "独立摘要"):
            publishing.Release()

    def test_revision_identity_is_not_a_rehearsal(self):
        self.assertEqual(set(rehearsal.BATCHES), {"original", "final", "revised"})
        self.assertEqual(len(set(rehearsal.BATCHES.values()) | {readiness.REVISION_SHA}), 4)
        self.assertEqual((consumer.REVISION, observation.REVISION, consumer.LOCK),
                         (readiness.REVISION_SHA, readiness.REVISION_SHA, readiness.LOCK_SHA))
        old = publishing.load(self.copy, readiness.INDEX_SHA)
        revision = old | {"manifestSha256": readiness.REVISION_SHA,
                          "revision": {"parentManifestSha256": old["manifestSha256"]}}
        with self.assertRaisesRegex(VerificationError, "母本或修订批次"):
            transition.compare(old, revision)
        for sequence, key in ((13, "otel-main"), (14, "otel-symbols")):
            row = old["archives"][sequence - 1]
            self.assertEqual((row["id"], existing.KEYS[sequence]), ("Du.Abp.OpenTelemetry", key))
            self.assertNotEqual(row["sha256"], existing.REVISION[sequence][1])
            with self.assertRaisesRegex(VerificationError, "登记操作"):
                existing.fixed_binding(None, sequence, "register")

    def test_shared_runner_calls_and_exit(self):
        for batch, prefix in ((oidc.MAPPING, ""), (oidc.APP_VIEW, "app-view "), (oidc.WEBHOOK, "webhook "),
                              (oidc.STANDALONE_MAPPER, "standalone-mapper ")):
            with self.subTest(workflow=batch.workflow):
                workflow = (ROOT / ".github/workflows" / batch.workflow).read_text()
                commands = [line.strip() for line in workflow.splitlines() if "eng/r5_oidc.py" in line]
                actions = ["check-head", "prepare", "push"] if prefix else ["prepare", "push"]
                self.assertEqual(commands, ["run: python3 -B eng/r5_oidc.py " + prefix + cmd for cmd in actions])
                path = self.work / next(iter(batch.archives))
                path.write_bytes(b"offline")
                permit = self.work / "verified-permit.json"
                permit.write_text("{}")
                with (patch.object(oidc, "runner_archive", return_value=path),
                      patch.dict(os.environ, {"NUGET_API_KEY": "offline", "NUGET_SYMBOL_API_KEY": "offline"}, clear=True),
                      patch.object(oidc, "runner_identity", return_value={}),
                      patch.object(oidc, "sha256", return_value=batch.archives[path.name]),
                      patch.object(oidc, "push_archive", return_value=17) as push):
                    self.assertEqual(oidc.push_runner(batch), 17)
                    push.assert_called_once_with(path, batch.archives[path.name], once=bool(prefix))
                    if prefix:
                        permit.write_text('{"other": true}')
                        with self.assertRaisesRegex(VerificationError, "放行"):
                            oidc.push_runner(batch)
                        self.assertEqual(push.call_count, 1)

    def test_legacy_command_options(self):
        for script, command, options in (
            ("zero_workspace", "", ["--status", "--utilities"]),
            ("prepare_106_stable_packages", "verify", ["--versions", "--output", "--sha256"]),
            ("verify_106_signed_consumption", "consume", ["--source", "--work", "--sdk", "--image", "--external"]),
            ("observe_106_fetch", "", ["--output"]),
            ("rehearse_106_transition", "", ["--parent", "--revised", "--versions", "--ledger"]),
            ("observe_106", "", ["inspect", "review", "--evidence", "--revision", "--final", "--sha256"]),
            ("publish_106_stable", "plan-existing", ["--work", "--sequence", "--proof", "--proof-sha256"]),
            ("consume_106_ready", "replay", ["--work", "--revision", "--sha256"]),
        ):
            with self.subTest(script=script):
                path = ROOT / "eng" / (script + ".py")
                result = subprocess.run([sys.executable, "-B", path, *command.split(), "--help"],
                                        cwd=self.work, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                for option in options:
                    self.assertIn(option, result.stdout)
