"""新旧图独立对照。Git、主符和登记在独占目录中合成，禁用网络与子进程。"""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import release_topology as topology
    import release_version as version
    import test_release_selection as original
    from release_contract import Blocked, InvalidInput, encode
    from release_mapping import digest
    from test_release_selection import BASE, MIDDLE, LEAF, OTHER, GRAPH, PROJECTS, sample_inputs
finally:
    del sys.path[:2]


class TopologyTests(unittest.TestCase):
    def setUp(self):
        # 复用第一版的模拟 Git、基线实物和工具来源。这里只补充第二版登记与独立目标项目。
        self.sample = source = original.SelectionTests()
        self.addCleanup(source.doCleanups)
        source.setUp()
        self.roots = source.roots
        for tool in topology.TOOLS - original.mapping.TOOLS:
            (self.roots["source"] / tool).write_bytes(b"topology")
            source.tools["tools"][tool] = digest(b"topology")
        probes = {name: name[3:] for name in GRAPH}
        self.enterContext(patch.dict(topology.PROBE_TARGETS, {key: (key, key) for key in probes.values()}))
        self.registration = dict(schemaVersion=2, firstRelease=[], changes=[], probes=probes)
        self.targets = dict.fromkeys(GRAPH, "1.2.0")
        self.chosen = {}
        self.path = self.roots["baseline"] / "manifest.json"
        self.manifest = original.mapping._json(self.path.read_bytes(), "sample")
        self.old_files = {PROJECTS[name][1]: self.project(name, references).read_bytes()
                          for name, references in GRAPH.items()}
        self.commit = "c" * 40
        for key in ("gitlinks", "productionCommits"):
            source.source[key]["sample"] = self.commit
        self.enterContext(patch.object(original.mapping, "_git", self.git))

    def git(self, root, *arguments):
        if arguments == ("rev-parse", "HEAD") and root.name == "sample":
            return self.commit.encode()
        if arguments[0] == "ls-tree" and arguments[1] != "-z":
            return f"160000 commit {self.commit}\tsample".encode()
        if arguments[0] == "cat-file" and arguments[-1].startswith(original.PRODUCTION + ":"):
            return self.old_files[arguments[-1].split(":")[1]]
        return self.sample.git(root, *arguments)

    def project(self, name, references, *, condition=None):
        repo, project = PROJECTS[name]
        path = self.roots["source"] / repo / project
        xml = ET.parse(path)
        for group in xml.findall("ItemGroup"):
            xml.getroot().remove(group)
        group = ET.SubElement(xml.getroot(), "ItemGroup")
        if condition:
            group.set("Condition", condition)
        for dep in references:
            ET.SubElement(group, "ProjectReference", Include="../" + dep[3:] + "/" + dep[3:] + ".csproj")
        xml.write(path)
        return path

    def documents(self, consumers=(LEAF,)):
        source = self.sample
        raw = encode(self.manifest)
        self.path.write_bytes(raw)
        baseline, versions = topology.project_tables(roots=self.roots, source=source.source, policy=source.policy,
            baseline_id="sample", manifest_sha256=digest(raw), projects=PROJECTS, targets=self.targets,
            topology=self.registration)
        docs = deepcopy(source.docs)
        docs.update(baseline=baseline, versions=versions, topology=deepcopy(self.registration))
        docs["request"]["versions"] = self.chosen.copy()
        docs["scenarios"]["entries"][0]["packages"] = list(consumers)
        return docs

    def plan(self, docs):
        return topology.plan(*sample_inputs(docs), roots=self.roots)["plan"]

    def first(self):
        self.registration["firstRelease"] = [OTHER]
        self.manifest["packages"].pop(OTHER)
        self.chosen[OTHER] = self.targets[OTHER]

    def change(self, *, adding):
        self.project(MIDDLE, [BASE, OTHER] if adding else [])
        self.registration["changes"] = [dict(packageId=MIDDLE, added=[OTHER] if adding else [],
                                             removed=[] if adding else [BASE])]
        self.chosen[MIDDLE] = self.targets[MIDDLE] = self.targets[LEAF] = "1.2.1"

    def test_v1_unchanged_and_never_accepts_v2(self):
        original_report = self.sample.plan(self.sample.docs)
        docs = self.documents()
        raw, pins = sample_inputs(docs)
        with self.assertRaises(InvalidInput):
            self.sample.plan(docs)
        with self.assertRaises(Blocked):
            self.plan(self.sample.docs)
        docs["plan"] = self.plan(docs)
        with self.assertRaises(InvalidInput):
            original.selection.confirmed_plan(*sample_inputs({k: v for k, v in docs.items() if k != "topology"}),
                                              roots=self.roots)
        with self.assertRaises(InvalidInput):
            topology.confirmed_plan(*sample_inputs(docs | {"plan": original_report["plan"]}), roots=self.roots)
        with self.assertRaises(Blocked):
            topology.plan(raw, {k: v for k, v in pins.items() if k != "topology"}, roots=self.roots)
        with self.assertRaises(Blocked):
            topology.plan(raw | {"topology": raw["topology"] + b" "}, pins, roots=self.roots)
        dup = raw["topology"].replace(b'"changes":', b'"changes": [], "changes":')
        with self.assertRaises(InvalidInput):
            topology.plan(raw | {"topology": dup}, pins | {"topology": digest(dup)}, roots=self.roots)
        self.assertEqual(self.sample.plan(self.sample.docs), original_report)

    def test_no_change_readonly(self):
        docs = self.documents()
        with patch("pathlib.Path.write_bytes", side_effect=AssertionError), \
                patch("pathlib.Path.mkdir", side_effect=AssertionError):
            result = topology.plan(*sample_inputs(docs), roots=self.roots)
            self.assertFalse(any(result[k] for k in ("writeOperations", "externalWrites", "externalReads")))
            plan = result["plan"]
            self.assertEqual(plan["upload"], [])
            self.assertEqual(plan["checks"]["emptyReason"], "unchanged")
            self.assertEqual([x["packageId"] for x in plan["reuse"][::2]], [BASE, MIDDLE, LEAF])
            self.assertEqual([x["packageId"] for x in plan["excluded"]], [OTHER, OTHER])

    def test_first_plus_new_direct_edge_and_propagation(self):
        self.first()
        self.change(adding=True)
        docs = self.documents()
        before = deepcopy(docs)
        with patch("pathlib.Path.mkdir", side_effect=AssertionError):
            plan = self.plan(docs)
            self.assertEqual(self.plan(docs), plan)
            self.assertEqual(topology.confirmed_plan(*sample_inputs(docs | dict(plan=plan)), roots=self.roots), plan)
        self.assertEqual(docs, before)
        self.assertNotIn(OTHER, [p["packageId"] for p in docs["baseline"]["packages"]])
        self.assertEqual(plan["schemaVersion"], 2)
        self.assertEqual([item["packageId"] for item in plan["upload"][::2]], [OTHER, MIDDLE, LEAF])
        self.assertEqual([item["reason"] for item in plan["upload"][::2]],
                         ["first-release", "dependency-change", "exact-dependency"])
        self.assertEqual([item["sequence"] for item in plan["upload"]], list(range(1, 7)))
        self.assertEqual(plan["topology"]["propagated"], {MIDDLE: [OTHER], LEAF: [MIDDLE]})
        self.assertEqual(plan["upload"][4]["dependencies"][0]["range"], "[1.2.1]")
        self.assertEqual([x["packageId"] for x in plan["reuse"]], [BASE, BASE])
        self.assertFalse(plan["excluded"])
        for main, symbols in zip(plan["upload"][::2], plan["upload"][1::2]):
            self.assertEqual(symbols["prerequisites"],
                             [{k: main[k] for k in ("packageId", "kind", "version")}])
        plan["topology"]["propagated"] = {}
        with self.assertRaises(Blocked):
            topology.confirmed_plan(*sample_inputs(docs | dict(plan=plan)), roots=self.roots)

    def test_remove_reference_and_release_downstream(self):
        self.change(adding=False)
        docs = self.documents()
        plan = self.plan(docs)
        self.assertEqual([r["packageId"] for r in plan["upload"][::2]], [MIDDLE, LEAF])
        self.assertEqual(plan["upload"][0]["prerequisites"], [])
        self.assertEqual([r["packageId"] for r in plan["excluded"][::2]], [BASE, OTHER])
        self.assertEqual(plan["topology"]["changes"], [{"packageId": MIDDLE, "added": [], "removed": [BASE]}])
        self.assertEqual(plan["topology"]["propagated"], {LEAF: [MIDDLE]})
        docs["topology"]["changes"] = []
        with self.assertRaisesRegex(Blocked, "changes"):
            self.plan(docs)

    def test_deterministic_multiple_layers(self):
        self.targets = dict.fromkeys(GRAPH, "1.2.1")
        self.chosen[BASE] = "1.2.1"
        docs = self.documents((LEAF, OTHER))
        plan = self.plan(docs)
        self.assertEqual(plan["topology"]["propagated"], {MIDDLE: [BASE], OTHER: [BASE], LEAF: [MIDDLE]})
        self.assertEqual([r["packageId"] for r in plan["upload"][::2]], [BASE, MIDDLE, OTHER, LEAF])
        docs["versions"]["packages"].reverse()
        self.assertEqual(self.plan(docs)["upload"], plan["upload"])

    def test_omissions_or_fake_evidence_never_release(self):
        self.change(adding=True)
        docs = self.documents()
        for role, field in (("baseline", "dependencies"), ("versions", "dependencies"), ("baseline", "inputSha256")):
            bad = deepcopy(docs)
            row = next(r for r in bad[role]["packages"] if r["packageId"] == MIDDLE)
            row[field] = [] if field == "dependencies" else "0"*64
            with self.subTest(role, field=field), self.assertRaises(Blocked):
                self.plan(bad)
        for key in ("baseline", "versions"):
            bad = deepcopy(docs)
            bad[key]["packages"].pop()
            with self.assertRaises(Blocked):
                self.plan(bad)
        self.targets[LEAF] = "1.2.0"
        with self.assertRaisesRegex(Blocked, "version"):
            self.plan(self.documents())
        self.chosen[MIDDLE] = self.targets[MIDDLE] = "1.2.0"
        with self.assertRaisesRegex(Blocked, "version"):
            self.plan(self.documents())

    def test_first_release_cannot_override_existing_or_omit_baseline(self):
        self.registration["firstRelease"] = [OTHER]
        with self.assertRaisesRegex(Blocked, "baseline.packages"):
            self.documents()
        self.registration["firstRelease"] = []
        self.first()
        docs = self.documents((OTHER,))
        bad = deepcopy(docs)
        bad["baseline"]["packages"].append(next(p for p in self.sample.docs["baseline"]["packages"]
                                                if p["packageId"] == OTHER))
        with self.assertRaises(Blocked):
            self.plan(bad)
        self.chosen.clear()
        with self.assertRaisesRegex(Blocked, "firstRelease"):
            self.plan(self.documents((OTHER,)))
        self.registration["firstRelease"] = []
        with self.assertRaisesRegex(Blocked, "baseline.packages"):
            self.documents()

    def test_unmapped_conditional_or_cyclic_project(self):
        self.project(MIDDLE, ["Du.Sample.Unknown"])
        with self.assertRaisesRegex(Blocked, "projectReference"):
            self.documents()
        self.project(MIDDLE, [BASE], condition="false")
        with self.assertRaisesRegex(Blocked, "projectReference"):
            self.documents()
        self.project(MIDDLE, [LEAF])
        with self.assertRaisesRegex(Blocked, "cycle"):
            self.plan(self.documents())

    def test_reject_old_project_archive_disagreement(self):
        project = PROJECTS[MIDDLE][1]
        self.old_files[project] = self.project(MIDDLE, []).read_bytes()
        with self.assertRaisesRegex(Blocked, "baselineReferences"):
            self.documents()

    def test_new_external_or_conditional_target_is_not_inferred(self):
        path = self.project(LEAF, [MIDDLE])
        xml = ET.parse(path)
        ET.SubElement(xml.find("ItemGroup"), "PackageReference", Include="External", Version="1.0.0")
        xml.write(path)
        with self.assertRaisesRegex(Blocked, "external"):
            self.documents()
        xml.find("PropertyGroup").set("Condition", "false")
        xml.write(path)
        with self.assertRaisesRegex(Blocked, "identity"):
            self.documents()

    def test_probe_aliases_and_unapproved_operators(self):
        self.first()
        with self.assertRaisesRegex(Blocked, "scenarios"):
            self.plan(self.documents())
        docs = self.documents((OTHER,))
        for alias in (None, "", "upload", "python foo.py"):
            bad = deepcopy(docs)
            bad["topology"]["probes"][OTHER] = alias
            with self.subTest(alias), self.assertRaisesRegex(Blocked, "probes"):
                self.plan(bad)
        del docs["topology"]["probes"][OTHER]
        with self.assertRaises(Blocked):
            self.plan(docs)
        docs["topology"]["probes"][OTHER] = "uow"
        with self.assertRaisesRegex(Blocked, "probe"):
            self.plan(docs)
        docs = self.documents((OTHER,))
        docs["topology"]["approval"] = True
        with self.assertRaises(InvalidInput):
            self.plan(docs)
        docs = self.documents((OTHER,))
        del docs["toolchain"]["tools"]["eng/release_topology.py"]
        with self.assertRaisesRegex(Blocked, "topology"):
            self.plan(docs)

    def test_frozen_requires_current_scope(self):
        self.chosen[LEAF] = self.targets[LEAF] = "1.2.1"
        self.sample.docs = self.documents()
        self.sample.plan = lambda docs: topology.plan(*sample_inputs(docs), roots=self.roots)
        docs, roots = self.sample.frozen()
        for row in docs["manifest"]["packages"]:
            row["sourceCommit"] = self.commit
        self.assertEqual(docs["plan"], topology.check_frozen_scope(*sample_inputs(docs), roots=roots))
        docs["manifest"]["packages"][0]["prerequisites"] = []
        with self.assertRaises(Blocked):
            topology.check_frozen_scope(*sample_inputs(docs), roots=roots)

    def main_documents(self, consumers=(LEAF,)):
        """只用于合成图。实际工具在样本根登记字节，生产探针白名单不变。"""
        docs = self.documents(consumers)
        tools = docs["toolchain"]
        tools["dotnet"] = version.daily.oidc.SDK
        for name in version.TOOLS - tools["tools"].keys():
            path = self.roots["source"] / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"test")
            tools["tools"][name] = digest(b"test")
        docs["policy"].update(symbols="in-package", requiredChecks=sorted(original.selection.MAIN_CHECKS))
        return docs

    def main_plan(self, docs):
        return version.plan_main(*sample_inputs(docs), roots=self.roots)["plan"]

    def test_main_only_first_add_remove_and_propagation(self):
        self.first()
        self.change(adding=True)
        docs = self.main_documents()
        plan = self.main_plan(docs)
        self.assertEqual([r["packageId"] for r in plan["upload"]], [OTHER, MIDDLE, LEAF])
        self.assertEqual([r["sequence"] for r in plan["upload"]], [1, 2, 3])
        self.assertEqual([r["reason"] for r in plan["upload"]],
                         ["first-release", "dependency-change", "exact-dependency"])
        self.assertEqual([r["packageId"] for r in plan["consumption"]], [BASE, OTHER, MIDDLE, LEAF])
        self.assertEqual([r["packageId"] for r in plan["reuse"]], [BASE])
        self.assertEqual(plan["topology"]["propagated"], {MIDDLE: [OTHER], LEAF: [MIDDLE]})
        self.assertEqual(plan["upload"][1]["prerequisites"], plan["consumption"][:2])
        self.assertTrue(all(p["kind"] == "main" for p in plan["upload"] + plan["reuse"]))
        self.change(adding=False)
        docs = self.main_documents((LEAF, OTHER))
        plan = self.main_plan(docs)
        self.assertEqual(plan["topology"]["changes"], [dict(packageId=MIDDLE, added=[], removed=[BASE])])
        self.assertEqual(plan["topology"]["propagated"], {LEAF: [MIDDLE]})
        self.assertEqual(next(r for r in plan["upload"] if r["packageId"] == MIDDLE)["prerequisites"], [])
        docs["topology"]["changes"] = []
        with self.assertRaisesRegex(Blocked, "changes"):
            self.main_plan(docs)

    def test_main_only_counts_and_stable_topology(self):
        self.chosen[LEAF] = self.targets[LEAF] = "1.2.1"
        docs = self.main_documents()
        plan = self.main_plan(docs)
        self.assertEqual(plan["schemaVersion"], 3)
        self.assertEqual([r["packageId"] for r in plan["upload"]], [LEAF])
        self.assertEqual([r["packageId"] for r in plan["reuse"]], [BASE, MIDDLE])
        self.assertEqual([r["packageId"] for r in plan["excluded"]], [OTHER])
        # 生成额外的两层精确引用，同时复核每个模拟工程与两种旧归档中的声明。
        more = {f"Du.Sample.Extension{i:02d}": [LEAF] for i in range(15)}
        more["Du.Sample.Extension00"] = [OTHER]
        self.enterContext(patch.dict(GRAPH, more))
        self.enterContext(patch.dict(PROJECTS, {n: ("sample", f"src/{n[3:]}/{n[3:]}.csproj") for n in more}))
        group = TopologyTests()
        self.addCleanup(group.doCleanups)
        group.setUp()
        group.targets = dict.fromkeys(GRAPH, "1.2.2")
        group.chosen[BASE] = "1.2.2"
        docs = group.main_documents(tuple(more))
        plan = group.main_plan(docs)
        self.assertEqual(len(plan["upload"]), 19)
        self.assertEqual(plan["upload"][0]["packageId"], BASE)
        self.assertEqual({p["reason"] for p in plan["upload"][1:]}, {"exact-dependency"})
        self.assertEqual([r["sequence"] for r in plan["upload"]], list(range(1, 20)))
        self.assertFalse(plan["reuse"] + plan["excluded"])
        ready = []
        for ref in plan["upload"]:
            self.assertEqual(ref["kind"], "main")
            self.assertTrue(all(p in ready for p in ref["prerequisites"]))
            ready.append(original.selection._key(ref))
        self.assertEqual(ready, plan["consumption"])
        docs["versions"]["packages"].reverse()
        self.assertEqual(group.main_plan(docs)["upload"], plan["upload"])

    def test_main_reject_mixed_contract_drift_and_missing_inputs(self):
        docs = self.main_documents()
        self.assertEqual(self.main_plan(docs)["upload"], [])
        with self.assertRaisesRegex(Blocked, "symbols"):
            self.plan(docs)
        with self.assertRaisesRegex(Blocked, "symbols"):
            self.main_plan(self.documents())
        for field in ("version", "inputSha256", "dependencies"):
            bad = deepcopy(docs)
            row = next(r for r in bad["versions"]["packages"] if r["packageId"] == LEAF)
            row[field] = dict(version="1.1.0", inputSha256="0" * 64, dependencies=[])[field]
            with self.subTest(field), self.assertRaises(Blocked):
                self.main_plan(bad)
        bad = deepcopy(docs)
        bad["request"]["exception"] = True
        with self.assertRaises(InvalidInput):
            self.main_plan(bad)
        bad = deepcopy(docs)
        bad["policy"]["targets"] = ["https://api.nuget.org/v3/index.json"]
        with self.assertRaisesRegex(Blocked, "target"):
            self.main_plan(bad)
        bad = deepcopy(docs)
        del bad["toolchain"]["tools"]["eng/release_version.py"]
        with self.assertRaisesRegex(Blocked, "toolchain.version"):
            self.main_plan(bad)
        docs["topology"]["probes"][LEAF] = "shell"
        with self.assertRaisesRegex(Blocked, "probes"):
            self.main_plan(docs)
        self.project(MIDDLE, [LEAF])
        with self.assertRaisesRegex(Blocked, "cycle"):
            self.main_plan(self.main_documents())

    def test_main_explicit_mixed_baseline_checks_original_frozen_item(self):
        # 仅测工程与登记投影。归档夹具只含 nuspec，调试资产由实包集成验证。
        docs = self.main_documents()
        manifest = deepcopy(self.manifest)
        manifest["schemaVersion"] = 3
        manifest["inputs"].pop("base")
        manifest["inputs"]["binaries"] = {}
        for row in manifest["packages"].values():
            row["delivery"] = "independent"
        old = manifest["packages"][BASE]
        old.pop("snupkg")
        item = dict(old["nupkg"], packageId=BASE, version=old["version"], kind="main", sourceRole="build",
                    sourceCommit=old["baseCommit"], repository=old["repository"], dependencies=[], signature="unsigned")
        frozen = dict(schemaVersion=3, target="isolated", versions=docs["versions"], packages=[item])
        folder = self.roots["baseline"] / "frozen"
        folder.mkdir()
        raw = encode(frozen)
        old.update(delivery="in-package", frozenSha256=digest(raw))
        file = folder / (digest(raw) + ".json")
        file.write_bytes(raw)
        (self.roots["baseline"] / self.manifest["packages"][BASE]["snupkg"]["path"]).unlink()
        self.path.write_bytes(encode(manifest))
        docs["baseline"], docs["versions"] = topology.project_tables(
            roots=self.roots, source=docs["source"], policy=docs["policy"], baseline_id="sample",
            manifest_sha256=digest(encode(manifest)), projects=PROJECTS, targets=self.targets,
            topology=self.registration, main=True)
        plan = self.main_plan(docs)
        self.assertEqual([row["delivery"] for row in plan["reuse"]], ["in-package", "independent", "independent"])
        self.assertEqual(plan["reuse"][0]["frozenSha256"], digest(raw))
        self.assertFalse(plan["upload"])
        file.write_bytes(raw + b" ")
        with self.assertRaisesRegex(Blocked, "frozenSha256"):
            self.main_plan(docs)
