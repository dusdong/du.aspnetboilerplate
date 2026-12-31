"""本地候选边界的定向反例。真实包的两组验收单独运行。"""

from copy import deepcopy
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_contract as contract
    import release_local as local
    import release_prepare as prepare
    import release_verify as verify
    import release_version as version
finally:
    sys.path.pop(0)


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("不得启动外部进程")))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("不得联网")))
        self.rows = {k: dict(packageId=k, repository=local.CLASSIC, assemblyName=k[3:], rootNamespace="Abp",
                             project=f"src/{k[3:]}/{k[3:]}.csproj", frameworks=[local.TFM], version="1.2.3",
                             dependencies=[]) for k in local.PROBES}
        self.docs = dict(versions=dict(packages=list(self.rows.values())),
                         policy=dict(product=local.CORE, packageIds=list(local.PROBES), releaseLine="1.2"),
                         toolchain=dict(tools=dict.fromkeys(local.LOCAL_TOOLS)))
        self.plan = dict(upload=[dict(packageId=local.LOG)], reuse=[dict(packageId=local.CORE)])

    def test_missing_probe_or_tool(self):
        self.assertEqual(local.check_scope(self.docs, self.plan), {local.CORE, local.LOG})
        self.plan["upload"].append(dict(packageId=local.HUB))
        self.assertEqual(local.check_scope(self.docs, self.plan), local.PROBES)
        self.plan["upload"].remove(dict(packageId=local.LOG))
        with self.assertRaisesRegex(contract.Blocked, "coverage"):
            local.check_scope(self.docs, self.plan)
        self.docs["toolchain"]["tools"].pop("eng/release-probe/Program.cs")
        with self.assertRaisesRegex(contract.Blocked, "toolchain"):
            local.check_scope(self.docs, self.plan)

    def test_leaf_plan_does_not_require_unrelated_registration(self):
        self.docs["policy"]["packageIds"].remove(local.HUB)
        self.docs["versions"]["packages"].remove(self.rows[local.HUB])
        self.assertEqual(local.check_scope(self.docs, self.plan), {local.CORE, local.LOG})
        self.plan["upload"].append(dict(packageId=local.HUB))
        with self.assertRaisesRegex(contract.Blocked, "probes"):
            local.check_scope(self.docs, self.plan)

    def test_unknown_coverage_refused(self):
        self.docs["policy"]["packageIds"].append("Du.Sample")
        self.plan["upload"].append(dict(packageId="Du.Sample"))
        with self.assertRaisesRegex(contract.Blocked, "probes"):
            local.check_scope(self.docs, self.plan)

    def test_no_writes_for_public_and_incomplete_request(self):
        dest = self.root / "work"
        with self.assertRaises(contract.Blocked):
            verify.verify({}, {}, roots={}, work=dest, scope="public")
        with self.assertRaises(contract.InvalidInput):
            verify.verify({}, {}, roots={}, work=dest, scope="skip")
        with self.assertRaises(contract.Blocked):
            prepare.build({}, {}, roots={}, work=dest)
        self.assertFalse(dest.exists())

    def test_exclusive_destination(self):
        source = self.root / "source"
        source.mkdir()
        roots = dict(source=source)
        private = self.root / "private"
        local.reserve(private, roots)
        link = self.root / "link"
        link.symlink_to(private)
        for path in (private, source / "out", link / "out", self.root / "bad;command"):
            with self.subTest(path=path), self.assertRaises(contract.Blocked):
                local.reserve(path, roots)
        self.assertFalse(list(private.iterdir()))

    def test_package_kind_payload_and_signature(self):
        row = self.rows[local.LOG]
        commit, url = "a" * 40, "https://example.org/example.git"
        dll = local.asset(row, "dll")
        def make(extra):
            stream = BytesIO()
            with ZipFile(stream, "w") as package:
                package.writestr(local.LOG + ".nuspec", f"""<package><metadata><id>{local.LOG}</id>
                    <version>1.2.3</version><repository type="git" commit="{commit}" url="{url}"/>
                    <dependencies><group targetFramework="{local.TFM}"/></dependencies></metadata></package>""")
                package.writestr("LICENSE.md", "license")
                package.writestr("README.md", local.LOG + " 1.2.3 " + commit)
                package.writestr(dll, b"binary")
                if extra:
                    package.writestr(extra, b"extra")
            return stream.getvalue()

        self.assertEqual(verify.payload(make(None), row, "main", commit, url), b"binary")
        for extra in (".signature.p7s", "../escape", dll.upper(), "foreign.pdb"):
            with self.subTest(extra=extra), self.assertRaisesRegex(contract.Blocked, "payload"):
                verify.payload(make(extra), row, "main", commit, url)
        with self.assertRaisesRegex(contract.Blocked, "symbols.payload"):
            verify.payload(make(None), row, "symbols", commit, url)
        with self.assertRaisesRegex(contract.Blocked, "dependencies"):
            verify.payload(make(None), row | dict(dependencies=[{}]), "main", commit, url)

    def test_main_payload_requires_every_registered_pair_and_no_other_binary(self):
        row = self.rows[local.LOG] | dict(frameworks=["net9.0", "net10.0"])
        url, commit = "https://example.org/repo.git", "b" * 40
        expected = {("net9.0", "Abp"), ("net10.0", "Abp"), ("net10.0", "Extra")}
        members = {f"lib/{tfm}/{assembly}.{ext}": ext for tfm, assembly in expected for ext in ("dll", "pdb")}
        files = {local.LOG + ".nuspec": f"""<package><metadata><id>{local.LOG}</id>
          <version>1.2.3</version><repository type="git" commit="{commit}" url="{url}"/>
          <projectUrl>https://example.org/repo</projectUrl><authors>Abp</authors>
          <license type="file">LICENSE.md</license><readme>README.md</readme>
          <dependencies><group targetFramework="net9.0"/><group targetFramework="net10.0"/></dependencies>
          </metadata></package>""", "LICENSE.md": "license",
                 "README.md": f"dotnet add package {local.LOG} --version 1.2.3 https://example.org/repo/tree/{commit}"}

        def check(contents, registration=expected):
            stream = BytesIO()
            with ZipFile(stream, "w") as package:
                for path, value in (files | contents).items():
                    package.writestr(path, value)
            return verify.main_payload(stream.getvalue(), row, commit, url, registration)

        self.assertEqual(check(members), dict.fromkeys(expected, (b"dll", b"pdb")))
        for path in members:
            with self.subTest(missing=path), self.assertRaisesRegex(contract.Blocked, "payload"):
                check({k: v for k, v in members.items() if k != path})
        for path in ("lib/net10.0/Extra.PDB", "lib/net9.0/Other.pdb", "extra.dll", "x.snupkg",
                     ".signature.p7s", "../escape", "C:/temp/file"):
            with self.subTest(extra=path), self.assertRaisesRegex(contract.Blocked, "payload"):
                check(members | {path: "extra"})
        for path in ("README.md", "LICENSE.md"):
            with self.subTest(path=path), self.assertRaisesRegex(contract.Blocked, "readme"):
                check(members | {path: ""})
        with self.assertRaisesRegex(contract.Blocked, "targets"):
            check(members, {("net9.0", "Abp")})

    def test_main_debug_identity_and_source_binding(self):
        row = self.rows[local.CORE]
        dll, pdb = self.root / "Abp.dll", self.root / "Abp.pdb"
        dll.write_bytes(b"dll")
        pdb.write_bytes(b"pdb")
        source = "src/Abp/Check.cs"
        mapping = prepare.source_map(row, "a" * 40, {source: "b" * 64})
        identity = dict(guid="A" * 32, stamp=12, age=1, name=pdb.name, checksum="SHA256:" + "B" * 64)
        info = dict(issues=[], assembly=dict(name="Abp"), target=".NETCoreApp,Version=v10.0", manifestResources={},
                    sourceLink=mapping, pdb=dict(Guid="a" * 32, Stamp=12, Path=pdb.name),
                    documents=[dict(name="/_/" + source, embedded=True, algorithm="sha256",
                                    generated=False, hash="b" * 64)])

        def check(report=info, debug=identity):
            with patch.object(prepare, "read_json", side_effect=[report, debug]):
                return prepare.inspect(self, "tool", "sample", row, dll, pdb,
                                       dict(assembly=dict(name="Abp"), resources={}), mapping,
                                       {source: "b" * 64}, debug_tool="debug")

        with patch.object(self, "run", return_value=None):
            target = check()
            self.assertEqual(target["codeView"], identity)
            self.assertEqual(target["pdb"], dict(path=local.asset(row, "pdb"), sha256=verify.digest(b"pdb"), bytes=3))
            for changes in (dict(guid="B" * 32), dict(stamp=13), dict(age=2), dict(name="else.pdb")):
                with self.subTest(changes=changes), self.assertRaisesRegex(contract.Blocked, "debug"):
                    check(debug=identity | changes)
            for changes in (dict(issues=["dll.codeView.path"]), dict(sourceLink={"documents": {}}),
                            dict(target=".NETCoreApp,Version=v9.0"), dict(assembly=dict(name="Other"))):
                with self.subTest(changes=changes), self.assertRaises(contract.Blocked):
                    check(info | changes)
            for changes in (dict(name="/Users/private/file.cs"), dict(hash="c" * 64), dict(embedded=False)):
                with self.subTest(changes=changes), self.assertRaises(contract.Blocked):
                    check(info | dict(documents=[info["documents"][0] | changes]))

    def test_main_contract_cannot_guess_layout_or_reinterpret_old_candidate(self):
        docs = dict.fromkeys(version.PLAN, {})
        docs.update(plan=dict(schemaVersion=2), policy=dict(symbols="in-package"))
        for schema, symbols in ((2, "in-package"), (3, "independent"), (4, "in-package")):
            docs["plan"]["schemaVersion"] = schema
            docs["policy"]["symbols"] = symbols
            pins = {k: verify.digest(contract.encode(d)) for k, d in docs.items()}
            with self.subTest(schema=schema, symbols=symbols), self.assertRaisesRegex(contract.Blocked, "contract"):
                version.build_main(docs, pins, roots={}, work=self.root / "forbidden")
        self.assertFalse((self.root / "forbidden").exists())
        for schema, main in ((1, True), (3, False), (4, True)):
            doc = dict(schemaVersion=schema, batchId="x", planSha256="x", packages=[], evidence="x")
            with self.subTest(schema=schema, main=main), self.assertRaisesRegex(contract.Blocked, "version"):
                verify.candidate_files(dict(candidate=self.root), {}, dict(candidate=doc), {}, main=main)

    def test_candidate_cannot_rebind_or_replace_receipt(self):
        evidence = self.root / "evidence"
        evidence.mkdir()
        commands = {"sdk", "inspect", *(local.LOG + "-" + x for x in ("restore", "build", "source", "pack"))}
        logs = self.root / "logs"
        logs.mkdir()
        proof = dict(schemaVersion=1, bindings={"plan": "b" * 64}, files={}, commands={}, builds={local.LOG: {}})
        for label in commands:
            (logs / (label + ".log")).write_bytes(b"ok")
            proof["commands"][label] = local.save(logs / (label + ".json"),
                                                  dict(exitCode=0, logSha256=verify.digest(b"ok")))
        candidate = dict(schemaVersion=1, batchId="local-" + "b" * 64, planSha256="b" * 64, packages=[],
                         evidence=local.save(evidence / "build.json", proof))
        plan = dict(upload=[], reuse=[])
        for index, (kind, sub, ext) in enumerate((("main", "feed", "nupkg"), ("symbols", "symbols", "snupkg")), 1):
            key = dict(packageId=local.LOG, version="1.2.3", kind=kind)
            plan["upload"].append(dict(sequence=index, **key))
            path = f"{sub}/{local.LOG}.1.2.3.{ext}"
            (self.root / sub).mkdir()
            (self.root / path).write_bytes(kind.encode())
            row = dict(**key, sourceRole="build", path=path, bytes=len(kind), sha256=verify.digest(kind.encode()))
            if kind == "symbols":
                row["pdb"] = {}
            candidate["packages"].append(row)

        def check(doc):
            raw = contract.encode(doc)
            (self.root / "candidate.json").write_bytes(raw)
            return verify.candidate_files(dict(candidate=self.root), dict(candidate=raw),
                                          dict(candidate=doc, plan=plan), proof["bindings"])

        self.assertEqual(check(candidate)[0][local.LOG]["main"], b"main")
        with self.assertRaisesRegex(contract.Blocked, "binding"):
            check(candidate | dict(planSha256="a" * 64))
        with self.assertRaises(contract.Blocked):
            check(candidate | dict(packages=candidate["packages"][:1]))
        (logs / "sdk.log").write_bytes(b"replaced")
        with self.assertRaisesRegex(contract.Blocked, "sdk.log"):
            check(candidate)
        (self.root / candidate["packages"][0]["path"]).write_bytes(b"replaced")
        with self.assertRaisesRegex(contract.Blocked, "main.archive"):
            check(candidate)

    def test_runtime_needs_real_output_and_scenario_specific_results(self):
        out = self.root / "out"
        out.mkdir()
        binary = out / "Abp.dll"
        binary.write_bytes(b"sample")
        expected = dict(Abp=verify.sha256(binary))
        (out / "probe.log").write_text("INFO probe\n")
        record = dict(completed=1, lines=["INFO probe"], connections=[],
                      loaded=[dict(name="Abp", standard=True, path=str(binary), sha256=expected["Abp"])])
        def check(value, signalr):
            (self.root / "runtime.json").write_bytes(contract.encode(value))
            return verify.runtime(self.root, out, expected, signalr)

        self.assertEqual(check(record, False)["completed"], 1)
        for changes in (dict(connections=[]), dict(connections=["a", "a"]), dict(lines=[]), dict(loaded=[])):
            value = deepcopy(record)
            value.update(connections=["a", "b"])
            with self.subTest(changes=changes), self.assertRaises(contract.Blocked):
                check(value | changes, True)
        binary.write_bytes(b"changed")
        with self.assertRaisesRegex(contract.Blocked, "runtime"):
            check(record, False)


if __name__ == "__main__":
    unittest.main()
