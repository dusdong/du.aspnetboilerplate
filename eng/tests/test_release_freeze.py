"""第三版求值组合的主包、探针依赖及预检复读边界。"""

from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_freeze as freeze
    from release_contract import Blocked
    from release_mapping import digest
finally:
    sys.path.pop(0)


class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("禁止启动进程")))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("禁止网络连接")))

    def test_license_expression_only_for_evaluated_layout(self):
        url, commit = "https://example.org/source.git", "a" * 40
        row = dict(packageId="Du.Example", version="1.0.1", frameworks=["net10.0"], dependencies=[])

        def check(license_id, *, evaluated):
            stream = BytesIO()
            with ZipFile(stream, "w") as package:
                package.writestr("Du.Example.nuspec", f"""<package><metadata>
                  <id>Du.Example</id><version>1.0.1</version><authors>Example</authors>
                  <repository type="git" url="{url}" commit="{commit}"/>
                  <projectUrl>https://example.org/source</projectUrl><readme>README.md</readme>
                  <license type="expression">{license_id}</license>
                  <dependencies><group targetFramework="net10.0"/></dependencies></metadata></package>""")
                package.writestr("LICENSE.md", b"license")
                package.writestr("README.md", "dotnet add package Du.Example --version 1.0.1 "
                                 + "https://example.org/source/tree/" + commit)
                package.writestr("lib/net10.0/Example.dll", b"binary")
                package.writestr("lib/net10.0/Example.pdb", b"symbols")
            return freeze.verify.main_payload(stream.getvalue(), row, commit, url, {("net10.0", "Example")},
                                              evaluated=evaluated)

        self.assertEqual(check("MIT", evaluated=True), {("net10.0", "Example"): (b"binary", b"symbols")})
        for license_id, evaluated in (("MIT", False), ("other", True)):
            with self.subTest(license_id=license_id), self.assertRaisesRegex(Blocked, "license"):
                check(license_id, evaluated=evaluated)

    def test_project_has_exact_driver_and_entry_versions_only(self):
        rows = {"Du.Root": {"version": "1.0.1"}, "Du.Leaf": {"version": "2.0.1"}}
        project = ET.fromstring(freeze._project(["Du.Leaf"], rows, {"Driver": "1.2.3"}))
        refs = project.findall("ItemGroup/PackageReference")
        self.assertEqual([(r.get("Include"), r.get("Version")) for r in refs],
                         [("Du.Leaf", "[2.0.1]"), ("Driver", "[1.2.3]")])
        self.assertEqual(project.find("ItemGroup/FrameworkReference").get("Include"), "Microsoft.AspNetCore.App")
        with self.assertRaisesRegex(Blocked, "drivers.scope"):
            freeze._project(["Du.Leaf"], rows, {"Du.Root": "1.2.3"})

    def test_driver_must_match_independent_lock_before_inspection(self):
        feed = self.root / "feed"
        (feed / "drivers").mkdir(parents=True)
        filename = "driver.1.0.0.nupkg"
        (feed / "drivers" / filename).write_bytes(b"other")
        work = self.root / "verify"
        work.mkdir()
        roots = dict(feed=feed, source=self.root)
        with (patch.object(freeze.scenarios, "select", return_value=[]),
              patch.object(freeze, "_feed", return_value={"external.1.0.0.nupkg": digest(b"file")}),
              patch.object(freeze.scenarios, "drivers", return_value=({filename: digest(b"driver")}, {})),
              self.assertRaisesRegex(Blocked, "nupkg.driver")):
            freeze.preflight(work, roots, dict(plan={}, source={}), {}, {}, {})
        self.assertFalse((work / "inspection").exists())
        self.assertEqual(list((work / "drivers").iterdir()), [])

    def test_replay_never_converts_missing_evidence_into_a_new_run(self):
        for mode in ("checks", "candidate", "explicit", "rollback"):
            proof = dict(checks={}, consumption=dict(candidate={}, explicit={}, rollback={}))
            (proof if mode == "checks" else proof["consumption"])[mode] = None
            with (self.subTest(mode=mode), patch.object(freeze, "preflight") as run,
                  self.assertRaisesRegex(Blocked, "preflight.receipts")):
                freeze.replay(dict(evidence=self.root), dict(evidence=proof), {}, {}, {})
            run.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_net8_reuse_requires_same_cached_and_loaded_asset(self):
        name, assembly = "Du.Library", "Library"
        key = name + "/1.0.0"
        row = dict(assemblyName=assembly, version="1.0.0", frameworks=["net8.0"])
        file = "lib/net8.0/Library.dll"
        cli = freeze._restored(self.root, {})
        cached = cli.cache / key.lower() / file
        cached.parent.mkdir(parents=True)
        cached.write_bytes(b"binary")
        output = self.root / "net10.0"
        output.mkdir()
        (output / "Probe.dll").write_bytes(b"probe")
        (output / "Library.dll").write_bytes(b"binary")
        stream = BytesIO()
        with ZipFile(stream, "w") as package:
            package.writestr(file, b"binary")

        def check():
            return freeze.verify.outputs(cli, output, {key: dict(runtime={file: {}})}, {name: row},
                                         {name: stream.getvalue()}, main=True, copy_symbols=True)

        self.assertEqual(check(), (dict(Probe=digest(b"probe"), Library=digest(b"binary")), {}))
        cached.write_bytes(b"different")
        with self.assertRaisesRegex(Blocked, "output"):
            check()
