"""定向核对应用视图消费入口的目标选择和拒绝路径。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import r5_app_view_consumer as consumer
from r5_app_view_runtime import check_migrator_process
from verify import VerificationError


class AppViewConsumerTests(unittest.TestCase):
    def archive(self, name, *frameworks):
        return {
            "file": f"{name}.nupkg", "sha256": "archive", "version": "10.5.2",
            "repository": {"url": "https://example.invalid/"},
            "dependencies": {tfm: {"dependency": {"version": "10.5.1"}} for tfm in frameworks},
            "members": {f"lib/{tfm}/{name}.dll": tfm for tfm in frameworks},
        }

    def batch(self):
        main = self.archive("Abp.AspNetCore", *consumer.TARGETS)
        return {"candidate": {"main": main},
                "carriedPackages": {"Du.AutoMapper": self.archive("AutoMapper", "net8.0"),
                                    "Du.Abp.ZeroCore": self.archive("Abp.ZeroCore", "net9.0")},
                "targets": {tfm: {"dll": {"asset": f"lib/{tfm}/Abp.AspNetCore.dll", "sha256": tfm}}
                            for tfm in consumer.TARGETS}}

    def test_main_uses_exact_target_and_carried_packages_use_compatible_assets(self):
        for tfm in consumer.TARGETS:
            with self.subTest(tfm=tfm):
                rows = {name: (row, dependencies) for name, _, row, dependencies
                        in consumer.package_rows(self.batch(), tfm)}
                self.assertEqual(f"lib/{tfm}/Abp.AspNetCore.dll", rows[consumer.PACKAGE][0]["asset"])
                self.assertEqual({"dependency": "10.5.1"}, rows[consumer.PACKAGE][1])
                self.assertEqual("lib/net8.0/AutoMapper.dll", rows["Du.AutoMapper"][0]["asset"])
                self.assertEqual("lib/net9.0/Abp.ZeroCore.dll", rows["Du.Abp.ZeroCore"][0]["asset"])

    def test_main_rejects_missing_target_and_mismatched_frozen_member(self):
        batch = self.batch()
        del batch["candidate"]["main"]["dependencies"]["net10.0"]
        with self.assertRaisesRegex(VerificationError, "缺少 net10.0"):
            list(consumer.package_rows(batch, "net10.0"))
        batch = self.batch()
        batch["targets"]["net10.0"]["dll"]["sha256"] = "mismatch"
        with self.assertRaisesRegex(VerificationError, "与双目标登记不符"):
            list(consumer.package_rows(batch, "net10.0"))

    def test_migrator_rejects_each_web_component_in_output_and_in_process(self):
        clean = {"assemblies": [{"name": "Abp"}]}
        check_migrator_process(clean)
        consumer.check_migrator_output(["Abp.dll"])
        for package in sorted(consumer.WEB_ONLY):
            assembly = package.removeprefix("Du.").swapcase()
            with self.subTest(package=package):
                with self.assertRaisesRegex(VerificationError, "输出包含 Web"):
                    consumer.check_migrator_output([f"nested/{assembly}.dll"])
                with self.assertRaisesRegex(VerificationError, "进程加载了 Web"):
                    check_migrator_process({"assemblies": [{"name": assembly}]})

    def test_cli_does_not_create_a_run_when_public_inputs_fail(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "proof"
            args = ["--batch-root", directory, "--release-manifest", "manifest.json",
                    "--verified-downloads", "downloads.json", "--manifest-sha256", "invalid",
                    "--downloads-sha256", "invalid", "--evidence-root", str(path)]
            for action in ("build", "install", "upgrade"):
                with self.subTest(action=action):
                    binding = [] if action == "build" else ["--build-root", directory]
                    with patch.object(sys, "argv", ["consumer", action, *args, *binding]), \
                            redirect_stderr(StringIO()) as stderr, redirect_stdout(StringIO()):
                        self.assertEqual(1, consumer.main())
                    self.assertIn("独立登记的发行清单 SHA-256", stderr.getvalue())
                    self.assertFalse(path.exists())

    def test_runtime_rejects_a_build_matrix_from_another_download(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            consumer.write_json(root / "matrix.json", {
                "profile": consumer.PROFILE, "batchSha256": consumer.APP_VIEW_BATCH_SHA,
                "manifestSha256": "release", "downloadsSha256": "other",
            })
            args = SimpleNamespace(build_root=root, manifest_sha256="release", downloads_sha256="expected")
            with self.assertRaisesRegex(VerificationError, "矩阵与本批签后输入不符"):
                consumer.verified_matrix(args, None, None)


if __name__ == "__main__":
    unittest.main()
