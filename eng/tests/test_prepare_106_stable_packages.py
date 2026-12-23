"""本机稳定候选的清单、实际依赖和来源边界。"""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import prepare_106_stable_packages as stable
    from verify_preview_handoff import HandoffError
finally:
    sys.path.pop(0)


class StableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = stable.release_plan.baseline()
        cls.versions = {p["id"]: p["version"].split("-")[0] for p in rows["packages"]}
        cls.names, cls.items = stable.plan(cls.versions)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def test_exact_edges_and_stable_observability(self):
        deps = {n: stable.expected_deps(self.items[n, "nupkg"], self.versions) for n in self.names}
        self.assertEqual(len(deps), 27)
        self.assertEqual(sum(k in deps for row in deps.values() for k in row), 40)
        self.assertEqual(deps["Du.Abp.AutoMapper"], {"Du.Abp": "[10.6.0]", "Du.AutoMapper": "[14.0.2]",
                                                       "Du.AutoMapper.Collection": "[11.0.2]"})
        self.assertEqual(deps[stable.TELEMETRY][stable.INSTRUMENTATION], "1.22.0-beta.1")
        self.assertEqual(deps[stable.TELEMETRY]["Hangfire.Core"], "1.8.25")
        prior = stable.expected_deps(self.items[stable.TELEMETRY, "nupkg"], self.versions, historical=True)
        self.assertEqual(set(deps[stable.TELEMETRY]) - prior.keys(), {"Hangfire.Core", stable.INSTRUMENTATION})
        self.assertEqual(deps["Du.Abp.HangFire.AspNetCore"]["Hangfire.AspNetCore"], "1.8.25")
        self.assertEqual(deps["Du.Abp"]["System.Linq.Dynamic.Core"], "1.8.2")
        self.assertEqual(deps["Du.Abp.HtmlSanitizer"]["HtmlSanitizer"], "11.0.103")

    def test_missing_or_preview_target(self):
        missing = dict(self.versions)
        del missing["Du.Abp"]
        for versions in (missing, self.versions | {"Du.Abp": "10.6.0-preview.2"}):
            with self.assertRaises(HandoffError):
                stable.plan(versions)

    def test_duplicate_and_substituted_file(self):
        path = self.tmp / "input"
        path.write_bytes(b'{"x":1,"x":2}')
        with self.assertRaises(HandoffError):
            stable.load(path)
        with self.assertRaises(HandoffError):
            stable.checked(path, "0" * 64)
        linked = self.tmp / "link"
        linked.symlink_to(path)
        with self.assertRaises(HandoffError):
            stable.checked(linked, stable.digest(path))

    def test_old_or_missing_engine(self):
        old = self.items[stable.ENGINE, "nupkg"]
        path = self.tmp / old["path"]
        path.parent.mkdir()
        with self.assertRaisesRegex(HandoffError, "归档缺失或路径不符"):
            stable.read_pair(self.tmp, stable.ENGINE, self.versions, self.items, {})

        path.write_bytes(b"wrong")
        with self.assertRaisesRegex(HandoffError, "摘要不符"):
            stable.read_pair(self.tmp, stable.ENGINE, self.versions, self.items, {})

        target = path.rename(self.tmp / "engine.nupkg")
        path.symlink_to(target)
        with self.assertRaisesRegex(HandoffError, "归档缺失或路径不符"):
            stable.read_pair(self.tmp, stable.ENGINE, self.versions, self.items, {})

    def test_independent_approval_cannot_be_replaced(self):
        files = {name: "a" * 64 for name in stable.WORKERS}
        path = self.tmp / "approved.json"
        stable.write(path, files)
        with patch.object(stable, "APPROVAL_SHA", stable.digest(path)):
            self.assertEqual(stable.approved_overlay(path, stable.digest(path)), files)
            short = files.copy()
            short.popitem()
            for i, bad in enumerate([short, files | {"nupkg/README.unified-extensions.md": "a" * 64},
                                     dict.fromkeys(files, "b" * 64)]):
                other = self.tmp / str(i)
                stable.write(other, bad)
                for expected in (stable.digest(other), stable.digest(path)):
                    with self.subTest(i=i, expected=expected), self.assertRaises(HandoffError):
                        stable.approved_overlay(other, expected)

    def test_clean_git_sources_and_mixed_inputs(self):
        release, classic, collection = "a" * 40, "b" * 40, "c" * 40
        pins = {stable.CLASSIC: classic, stable.COLLECTION: collection}
        workers = {name: stable.sha(name.encode()) for name in stable.WORKERS}
        approval = self.tmp / "approved.json"
        stable.write(approval, workers)
        tools = {n: stable.sha(("eng/" + n).encode()) for n in
                 ("prepare_106_stable_packages.py", "release_plan.py", "stable106.targets")}
        files = workers | {stable.SETUP: stable.sha(stable.SETUP.encode())}
        inputs = {"releaseCommit": release, "base": pins, "changes": {}, "tools": tools, "priorTools": tools,
                  "overlaySha256": stable.digest(approval), "files": {stable.CLASSIC: files}}

        def git(repo, command, *args):
            if command == "ls-tree":
                self.assertEqual(args[:2], (release, "--"))
                return f"160000 commit {pins[args[2]]}\t{args[2]}\n".encode()
            self.assertEqual(command, "cat-file")
            self.assertEqual(args[0], "blob")
            commit, name = args[1].split(":")
            self.assertEqual(commit, release if repo == stable.ROOT else classic)
            return name.encode()

        with patch.object(stable, "git", git), patch.object(stable, "APPROVAL_SHA", stable.digest(approval)), \
                patch.object(stable, "SETUP_SHA", files[stable.SETUP]):
            stable.verify_sources(inputs, partial=False)
            stable.verify_sources(inputs, partial=True)
            bad_files = files.copy()
            del bad_files[next(iter(workers))]
            for bad in (bad_files, files | {next(iter(workers)): "d" * 64}, files | {stable.SETUP: "e" * 64}):
                with self.assertRaises(HandoffError):
                    stable.verify_sources(inputs | {"files": {stable.CLASSIC: bad}}, partial=False)
            for change in ({"changes": workers}, {"changes": {stable.SETUP: files[stable.SETUP]}},
                           {"overlaySha256": "0" * 64}, {"base": pins | {stable.CLASSIC: collection}},
                           {"tools": tools | {"stable106.targets": "0" * 64}}):
                with self.subTest(change=change), self.assertRaises(HandoffError):
                    stable.verify_sources(inputs | change, partial=False)

    def test_candidate_text_in_both_archives(self):
        name = "Du.Abp.Extension"
        meta = ET.fromstring(f"<metadata><releaseNotes>{stable.NOTES}</releaseNotes></metadata>")
        for bad in ("", "本机稳定候选", "已正式发行", "预览"):
            with self.subTest(bad=bad), ZipFile(BytesIO(), "w") as archive:
                archive.writestr("README.md", "稳定版本候选。" + stable.WORKER_NOTE)
                archive.writestr("COMPONENT.md", stable.WORKER_NOTE + bad)
                if not bad:
                    stable.check_candidate_text(archive, name, "nupkg", meta)
                else:
                    with self.assertRaisesRegex(HandoffError, "过时"):
                        stable.check_candidate_text(archive, name, "nupkg", meta)
        meta.find("releaseNotes").text = "仅供隔离验证"
        with self.assertRaisesRegex(HandoffError, "发行说明"):
            stable.check_candidate_text(None, name, "snupkg", meta)

    def test_machine_paths_and_public_users_folder(self):
        self.assertFalse(stable.contains_machine_path(b"/_/src/Abp.ZeroCore/Authorization/Users/User.cs"))
        for path in (b"/Users/example/src", b'"' + b"/Users/example", b"/Volumes/work", b"C:\\Users\\example"):
            with self.subTest(path=path):
                self.assertTrue(stable.contains_machine_path(path))

    def test_setup_must_be_embedded_and_mapped_to_the_production_commit(self):
        sources = {stable.SETUP: stable.SETUP_SHA, "src/Abp.OpenTelemetry/Names.cs": "d" * 64}
        expected = stable.source_map(stable.CLASSIC, "a" * 40, sources)
        self.assertIn("/_/" + stable.SETUP, expected["documents"])
        info = {"issues": [], "documents": [{"name": "/_/" + stable.SETUP, "hash": stable.SETUP_SHA,
                 "embedded": True, "algorithm": "sha256", "generated": False}], "sourceLink": expected}
        stable.verify_documents(info, expected, sources, self.tmp)
        for bad in ({"issues": ["dll.codeView.path"]},
                    {"sourceLink": stable.source_map(stable.CLASSIC, "b" * 40, sources)},
                    {"documents": [info["documents"][0] | {"name": "/_/src/Abp.OpenTelemetry/Names.cs", "hash": "d" * 64}]}):
            with self.assertRaises(HandoffError):
                stable.verify_documents(info | bad, expected, sources, self.tmp)
        for bad in ({"embedded": False}, {"hash": "0" * 64}):
            other = deepcopy(info)
            other["documents"][0].update(bad)
            with self.assertRaises(HandoffError):
                stable.verify_documents(other, expected, sources, self.tmp)

    def test_nuspec_must_use_exact_range_and_license(self):
        name = "Du.Abp.AutoMapper"
        old = self.items[name, "nupkg"]
        repo = old["repository"]["url"]
        commit = "f" * 40
        deps = "".join(f'<dependency id="{k}" version="{v}" exclude="Build,Analyzers"/>'
                       for k, v in stable.expected_deps(old, self.versions).items())
        body = (f'<package><metadata><id>{name}</id><version>10.6.0</version>'
                f'<license type="file">LICENSE.md</license><readme>README.md</readme>'
                f'<releaseNotes>{stable.NOTES}</releaseNotes>'
                f'<repository url="{repo}" type="git" commit="{commit}"/>'
                f'<projectUrl>{repo[:-4]}</projectUrl><dependencies><group targetFramework="net10.0">'
                f'{deps}</group></dependencies></metadata></package>')
        for before, after, message in [("[10.6.0]", "10.6.0", "依赖"), ("[14.0.2]", "[14.0.1]", "依赖"),
                                       ("LICENSE.md", "absent", "许可"), ("net10.0", "net9.0", "目标组"),
                                       (commit, "c" * 40, "来源")]:
            with ZipFile(BytesIO(), "w") as archive:
                archive.writestr(name + ".nuspec", body.replace(before, after))
                archive.writestr("README.md", "稳定版本候选")
                with self.assertRaisesRegex(HandoffError, message):
                    stable.check_metadata(archive, old, self.versions, commit, False, "nupkg")

    def test_other_cache_and_restore_source_rejected(self):
        graph = {"packageFolders": {str(self.tmp / "cache"): {}},
                 "project": {"restore": {"configFilePaths": [str(self.tmp / "NuGet.Config")],
                                         "sources": {str(self.tmp / "mirror"): {}, str(self.tmp / "feed"): {}}}},
                 "libraries": {}}
        for num in range(3):
            data = deepcopy(graph)
            if num == 0:
                data["packageFolders"]["other"] = {}
            elif num == 1:
                data["project"]["restore"]["sources"]["other"] = {}
            else:
                data["libraries"][stable.INSTRUMENTATION + "/1.22.0-beta.1"] = {"type": "package"}
            path = self.tmp / str(num)
            stable.write(path, data)
            with self.assertRaises(HandoffError):
                stable.validate_graph(path, self.tmp / "cache", self.tmp / "mirror", self.tmp / "feed", self.versions, {})

    def test_no_overwrite(self):
        with self.assertRaisesRegex(HandoffError, "覆盖"):
            stable.select(None, self.tmp, False)


if __name__ == "__main__":
    unittest.main()
