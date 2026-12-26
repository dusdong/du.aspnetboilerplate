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
