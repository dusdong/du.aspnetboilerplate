"""可执行的隔离样本。仅模拟生产 Git 对象、原件与登记，不签发核准或许可。"""

from copy import deepcopy
import io
from io import BytesIO
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_contract as contract
    import release_mapping as mapping
    import release_selection as selection
finally:
    sys.path.pop(0)


BASE, MIDDLE, LEAF, OTHER = ("Du.Sample." + name for name in ("Base", "Middle", "Leaf", "Other"))
GRAPH = {LEAF: [MIDDLE], MIDDLE: [BASE], OTHER: [BASE], BASE: []}
PROJECTS = {name: ("sample", f"src/{name[3:]}/{name[3:]}.csproj") for name in GRAPH}
URL = "https://example.org/sample/sample.git"
RELEASE, PRODUCTION = "a" * 40, "b" * 40


def sample_inputs(docs):
    # 在测试中允许生成新的登记，用来区分摘要漂移和内容本身不合格。
    raw = {k: contract.encode(v) for k, v in docs.items()}
    return raw, {k: mapping.digest(v) for k, v in raw.items()}


def archive(folder, name, version, deps, kind):
    ext, sub = ("snupkg", "symbols") if kind == "symbols" else ("nupkg", "feed")
    path = f"{sub}/{name}.{version}.{ext}"
    xml = "".join(f'<dependency id="{k}" version="{v}" exclude="Build,Analyzers"/>' for k, v in deps.items())
    data = BytesIO()
    with ZipFile(data, "w") as z:
        z.writestr(name + ".nuspec", f"""<package><metadata><id>{name}</id><version>{version}</version>
        <repository type="git" commit="{PRODUCTION}" url="{URL}"/>
        <dependencies><group targetFramework="net9.0">{xml}</group></dependencies></metadata></package>""")
    (folder / path).parent.mkdir(exist_ok=True)
    (folder / path).write_bytes(data.getvalue())
    return dict(path=path, sha256=mapping.digest(data.getvalue()), bytes=len(data.getvalue()))


class SelectionTests(unittest.TestCase):
    def setUp(self):
        parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.roots = {role: parent / role for role in ("source", "baseline", "feed")}
        for root in self.roots.values():
            root.mkdir()
        root, folder, feed = self.roots.values()
        self.enterContext(patch.object(mapping, "__file__", str(root / "eng/release_mapping.py")))
        self.enterContext(patch.object(mapping, "_git", self.git))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("计划不得联网")))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("样本不得启动执行器")))
        self.external = feed / "external/example.1.0.0.nupkg"
        self.external.parent.mkdir()
        self.external.write_bytes(b"external")
        lock = {self.external.name: mapping.digest(b"external")}
        (feed / "external-lock.json").write_bytes(contract.encode(lock))
        pin = mapping.digest(contract.encode(lock))
        self.source = dict(schemaVersion=1, releaseCommit=RELEASE, executionCommit=RELEASE,
                           gitlinks={"sample": PRODUCTION}, productionCommits={"sample": PRODUCTION},
                           lockSha256=pin, feedSha256=pin)
        self.policy = dict(schemaVersion=1, policyId="sample", product=BASE, releaseLine="1.2", targets=["isolated"],
                           repositories={"sample": URL}, packageIds=list(GRAPH), symbols="independent",
                           requiredScenarios=["consumer"], trust="offline-pinned", maxEvidenceAgeSeconds=3600,
                           requiredChecks=["source", "archives", "symbols", "signature", "consumption"],
                           acceptanceSha256="c" * 64)
        (root / "eng").mkdir()
        for tool in mapping.TOOLS:
            (root / tool).write_bytes(b"sample")
        self.tools = dict(schemaVersion=1, python=platform.python_version(), openspec="2.0.0", dotnet="9.0.100",
                          tools={name: mapping.digest(b"sample") for name in mapping.TOOLS})
        packages = {}
        for name, edges in GRAPH.items():
            _, project = PROJECTS[name]
            path = root / "sample" / project
            path.parent.mkdir(parents=True)
            path.write_text(f"""<Project><PropertyGroup><PackageId>{name[3:]}</PackageId>
            <AssemblyName>{name[3:]}</AssemblyName><TargetFramework>net9.0</TargetFramework>
            </PropertyGroup></Project>""")
            deps = {p: "[1.2.0]" for p in edges}
            packages[name] = dict(baseCommit=PRODUCTION, version="1.2.0", repository=URL, dependencies=deps,
                                  nupkg=archive(folder, name, "1.2.0", deps, "main"),
                                  snupkg=archive(folder, name, "1.2.0", deps, "symbols"))
        manifest = dict(inputs=dict(base={"sample": PRODUCTION}, files={"sample": {}}, external=lock),
                        packages=packages)
        (folder / "manifest.json").write_bytes(contract.encode(manifest))
        self.sha = mapping.digest(contract.encode(manifest))
        self.docs = self.sample({LEAF: "1.2.1"}, {LEAF: "1.2.1"})

    def git(self, root, *args):
        if args == ("rev-parse", "--show-toplevel"):
            return bytes(root)
        if args == ("rev-parse", "HEAD"):
            return (PRODUCTION if root.name == "sample" else RELEASE).encode()
        if args[0] == "config":
            return URL.encode()
        if args[0] == "ls-tree":
            return b"tree\0" if args[1] == "-z" else f"160000 commit {PRODUCTION}\tsample".encode()
        self.assertEqual(args[0], "cat-file")
        return (root / args[-1].split(":")[1]).read_bytes()

    def sample(self, proposals, targets, consumers=(LEAF,)):
        baseline, versions = mapping.project_tables(
            roots=self.roots, source=self.source, policy=self.policy, baseline_id="sample",
            manifest_sha256=self.sha, projects=PROJECTS, targets=dict.fromkeys(GRAPH, "1.2.0") | targets)
        request = dict(schemaVersion=1, product=BASE, releaseLine="1.2", baselineId="sample", target="isolated",
                       versions=proposals, scenarios=["consumer"])
        scenario = dict(id="consumer", packages=list(consumers), framework="net9.0",
                        assertions=["restore", "build", "load", "invoke"])
        return dict(policy=self.policy, request=request, baseline=baseline, versions=versions, source=self.source,
                    scenarios=dict(schemaVersion=1, entries=[scenario]), toolchain=self.tools)

    def plan(self, docs):
        return selection.plan(*sample_inputs(docs), roots=self.roots)

    def test_leaf_only_and_separate_symbol_prerequisites(self):
        report = self.plan(self.docs)
        result = report["plan"]
        self.assertEqual(report["planSha256"], mapping.digest(contract.encode(result)))
        self.assertEqual(report["bindings"], sample_inputs(self.docs)[1])
        self.assertEqual([BASE, BASE, MIDDLE, MIDDLE], [x["packageId"] for x in result["reuse"]])
        self.assertEqual([OTHER, OTHER], [x["packageId"] for x in result["excluded"]])
        main, symbols = result["upload"]
        self.assertEqual([LEAF, LEAF], [main["packageId"], symbols["packageId"]])
        self.assertEqual([MIDDLE], [p["packageId"] for p in main["prerequisites"]])
        self.assertEqual([dict(packageId=LEAF, version="1.2.1", kind="main")], symbols["prerequisites"])
        self.assertEqual(main["dependencies"], symbols["dependencies"])
        self.assertEqual("[1.2.0]", symbols["dependencies"][0]["range"])

    def test_recursive_reverse_dependencies_and_repeatability(self):
        docs = self.sample({BASE: "1.2.2"}, dict.fromkeys(GRAPH, "1.2.2"), (LEAF, OTHER))
        first = self.plan(docs)
        self.assertEqual(first, self.plan(docs))
        docs["versions"]["packages"].reverse()
        rows = first["plan"]["upload"]
        self.assertEqual(rows, self.plan(docs)["plan"]["upload"])
        self.assertEqual([BASE, MIDDLE, OTHER, LEAF], [r["packageId"] for r in rows[::2]])
        self.assertEqual(list(range(1, 9)), [r["sequence"] for r in rows])
        self.assertEqual({"exact-dependency"}, {r["reason"] for r in rows[2:]})
        self.assertEqual("[1.2.2]", rows[-1]["dependencies"][0]["range"])

    def test_empty_change_and_unexplained_version(self):
        result = self.plan(self.sample({}, {}))["plan"]
        self.assertEqual(([], "unchanged"), (result["upload"], result["checks"]["emptyReason"]))
        for proposals in ({}, {LEAF: "1.2.2"}):
            with self.assertRaises(contract.Blocked):
                self.plan(self.sample(proposals, {LEAF: "1.2.1"}))

    def test_missing_downstream_version_and_missing_coverage(self):
        for targets, coverage in (({BASE: "1.2.2"}, (LEAF, OTHER)), (dict.fromkeys(GRAPH, "1.2.2"), (LEAF,))):
            with self.assertRaises(contract.Blocked):
                self.plan(self.sample({BASE: "1.2.2"}, targets, coverage))
        self.docs["versions"]["packages"].pop()
        with self.assertRaises(contract.Blocked):
            self.plan(self.docs)

    def test_cycles_and_bad_edges(self):
        with self.assertRaisesRegex(contract.Blocked, "cycle"):
            list(selection._order({BASE: {LEAF}, LEAF: {BASE}}))
        for edge in ([], [dict(tfm="net9.0", id=MIDDLE, range="[1.2.1]", include="", exclude="Build,Analyzers")]):
            docs = deepcopy(self.docs)
            row = next(x for x in docs["versions"]["packages"] if x["packageId"] == LEAF)
            row["dependencies"] = edge
            with self.assertRaises(contract.Blocked):
                self.plan(docs)

    def test_fail_closed_for_each_role_and_independent_original(self):
        raw, pins = sample_inputs(self.docs)
        for role in selection.ROLES:
            with self.subTest(role), self.assertRaises(contract.Blocked):
                selection.plan(raw | {role: raw[role] + b" "}, pins, roots=self.roots)
            with self.assertRaises(contract.Blocked):
                selection.plan(raw, {k: v for k, v in pins.items() if k != role}, roots=self.roots)
            with self.assertRaises(contract.InvalidInput):
                self.plan(self.docs | {role: self.docs[role] | {"authorized": True}})
        duplicate = raw["request"].replace(b'"versions":', b'"versions": {}, "versions":')
        with self.assertRaises(contract.InvalidInput):
            selection.plan(raw | {"request": duplicate}, pins | {"request": mapping.digest(duplicate)},
                           roots=self.roots)

    def test_reject_self_approval_and_weakening(self):
        for role, changes in (
            ("request", {"versions": {LEAF.lower(): "1.2.1"}}), ("request", {"target": "public"}),
            ("source", {"productionCommits": {"sample": "d" * 40}}), ("source", {"feedSha256": "a" * 64}),
            ("source", {"executionCommit": "e" * 40}), ("toolchain", {"tools": {}}),
            ("policy", {"symbols": "optional"}), ("policy", {"requiredChecks": ["source"]}),
            ("policy", {"trust": "unchecked"}), ("policy", {"maxEvidenceAgeSeconds": True}),
            ("policy", {"packageIds": [BASE, BASE.lower()]}), ("baseline", {"manifestSha256": "d" * 64}),
        ):
            with self.subTest(role, changes=changes), self.assertRaises((contract.Blocked, contract.InvalidInput)):
                self.plan(self.docs | {role: self.docs[role] | changes})
        for key in ("id", "assertions", "packages"):
            docs = deepcopy(self.docs)
            docs["scenarios"]["entries"][0][key] = "command" if key == "id" else ["command"]
            with self.assertRaises((contract.Blocked, contract.InvalidInput)):
                self.plan(docs)

    def test_wrong_source_wrong_artifact_and_symlink(self):
        for key in ("assemblyName", "rootNamespace", "project", "inputSha256", "sourceCommit", "acceptanceSha256"):
            docs = deepcopy(self.docs)
            docs["baseline"]["packages"][0][key] = "d" * (40 if key == "sourceCommit" else 64)
            with self.assertRaises(contract.Blocked):
                self.plan(docs)
        for file in (self.external, self.roots["source"] / "eng/release_contract.py",
                     self.roots["baseline"] / self.docs["baseline"]["packages"][0]["symbols"]["path"]):
            original = file.read_bytes()
            file.write_bytes(original + b" ")
            with self.assertRaises(contract.Blocked):
                self.plan(self.docs)
            file.write_bytes(original)
        alternate = self.external.rename(self.external.parent.parent / "other")
        self.external.symlink_to(alternate)
        with self.assertRaises(contract.Blocked):
            self.plan(self.docs)

    def test_scope_confirmation_and_fake_controlled_ref(self):
        result = self.plan(self.docs)["plan"]
        docs = self.docs | {"plan": result}
        self.assertEqual(result, selection.confirmed_plan(*sample_inputs(docs), roots=self.roots))
        result["upload"].reverse()
        with self.assertRaises(contract.Blocked):
            selection.confirmed_plan(*sample_inputs(docs), roots=self.roots)
        self.docs["versions"]["packages"][0]["project"] = "../sample.csproj"
        with self.assertRaises(contract.InvalidInput):
            self.plan(self.docs)

    def test_readonly_samples_block_missing_actions(self):
        # 七个视图共同验证绑定。后六项只演示缺回执时如何停在只读范围，不能代替执行阶段验收。
        docs, roots = self.frozen()
        raw, pins = sample_inputs(docs)
        initial = deepcopy((raw, pins))
        files = {path: path.read_bytes() for root in roots.values() for path in root.rglob("*") if path.is_file()}
        original_open = io.open

        def read_only(path, mode="r", *args, **kwargs):
            self.assertFalse(set("wax+") & set(mode))
            return original_open(path, mode, *args, **kwargs)

        with (patch("io.open", read_only), patch("builtins.open", read_only),
              patch("pathlib.Path.mkdir", side_effect=AssertionError),
              patch("os.open", side_effect=AssertionError), patch("os.environ", {})):
            report = contract.require_entry(selection, "plan")(*sample_inputs(self.docs), roots=self.roots)
            for field in ("externalWrites", "externalReads", "writeOperations", "blocked"):
                self.assertIs(report[field], False)
            for action in ("preflight", "status", "final-audit", "evidence-index", "recover inspect", "recover prepare"):
                with self.subTest(action):
                    scope = selection.check_frozen_scope(raw, pins, roots=roots)
                    self.assertEqual(scope, report["plan"])
                    self.assertEqual(pins["plan"], report["planSha256"])
                    self.assertIsNone(docs["manifest"]["packages"][0]["evidence"]["authorization"])
                    with self.assertRaises(contract.Blocked):
                        contract.require_entry(None, action)
        self.assertEqual(initial, (raw, pins))
        self.assertEqual(files, {path: path.read_bytes() for root in roots.values()
                                 for path in root.rglob("*") if path.is_file()})

    def frozen(self):
        folder = self.roots["source"].parent / "candidate"
        folder.mkdir()
        result = self.plan(self.docs)
        plan = result["plan"]
        candidate = dict(schemaVersion=1, batchId="local", planSha256=result["planSha256"],
                         packages=[], evidence="d" * 64)
        rows = []
        previous = None
        for item in plan["upload"] + plan["reuse"]:
            name, kind = item["packageId"], item["kind"]
            key = dict(packageId=name, version=item["version"], kind=kind)
            if item in plan["reuse"]:
                candidate["packages"].append(key | dict(path=item["path"], bytes=item["bytes"], sha256=item["sha256"],
                                                        sourceRole="reuse"))
                continue
            data = archive(folder, name, item["version"], {MIDDLE: "[1.2.0]"}, kind)
            evidence = dict(preflight="evidence/preflight.json", authorization=None, cliReceipt=None,
                            acceptance=None, consumer=None, closure=None)
            row = key | dict(sequence=item["sequence"], sourceRole="build", fileName=Path(data["path"]).name,
                             bytes=data["bytes"], sha256=data["sha256"], repository=URL, sourceCommit=PRODUCTION,
                             dependencies=item["dependencies"], prerequisites=item["prerequisites"],
                             predecessor=previous, mainPackage=previous, status="PLANNED", evidence=evidence)
            if kind == "symbols":
                row["pdb"] = data["pdb"] = dict(path="lib/net9.0/Sample.Leaf.pdb", sha256="e" * 64,
                                               guid="01234567-89ab-cdef-0123-456789abcdef", stamp=12, age=1)
            candidate["packages"].append(key | data | {"sourceRole": "build"})
            rows.append(row)
            previous = key
        manifest = dict(schemaVersion=2, batchId="local", mode="daily", product=BASE, releaseLine="1.2",
                        createdAt="2025-01-10T12:00:00Z", toolchain=self.tools, packages=rows,
                        source=self.source | dict(planSha256=result["planSha256"],
                                                  candidateSha256=mapping.digest(contract.encode(candidate))),
                        sourcePolicy=dict(target="isolated", repositories={"sample": URL}),
                        policies=dict(policyId="sample", policySha256=result["bindings"]["policy"],
                                      symbols="independent"))
        return self.docs | dict(plan=plan, candidate=candidate, manifest=manifest), self.roots | {"candidate": folder}

    def test_frozen_scope_reject_reorder_or_approval(self):
        docs, roots = self.frozen()
        self.assertEqual(docs["plan"], selection.check_frozen_scope(*sample_inputs(docs), roots=roots))
        for field, value in (("sequence", True), ("status", "AUTHORIZED"), ("sha256", "f" * 64),
                             ("sourceRole", "revision"), ("dependencies", []), ("prerequisites", []),
                             ("authorization", True)):
            bad = deepcopy(docs)
            bad["manifest"]["packages"][0][field] = value
            with self.subTest(field), self.assertRaises((contract.Blocked, contract.InvalidInput)):
                selection.check_frozen_scope(*sample_inputs(bad), roots=roots)
        for role in ("manifest", "candidate"):
            bad = deepcopy(docs)
            bad[role]["packages"].reverse()
            with self.assertRaises(contract.Blocked):
                selection.check_frozen_scope(*sample_inputs(bad), roots=roots)
        docs["manifest"]["packages"][1]["mainPackage"] = None
        with self.assertRaises(contract.Blocked):
            selection.check_frozen_scope(*sample_inputs(docs), roots=roots)

    def test_frozen_same_version_different_bytes(self):
        docs, roots = self.frozen()
        raw, pins = sample_inputs(docs)
        original = docs["candidate"]["packages"][0]
        path = roots["candidate"] / original["path"]
        path.write_bytes(b"X" * original["bytes"])
        with self.assertRaisesRegex(contract.Blocked, "main.sha256"):
            selection.check_frozen_scope(raw, pins, roots=roots)
        self.assertEqual(path.read_bytes(), b"X" * original["bytes"])
        self.assertEqual(raw, sample_inputs(docs)[0])
