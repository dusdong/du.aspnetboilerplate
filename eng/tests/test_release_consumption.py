"""普通单元测试不启动 SDK。传入 --work 时以全新目录和本地平面源逐项隔离验证。"""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import observe_106 as check
    import observe_106_inspect as tools
    import publish_106_stable as stable
    import release_consumption as consumer
    import release_main_debug as debug
    import release_scenarios as scenarios
    import release_readiness as readiness
    from existing_106_proof import write
    from verify import VerificationError, require, sha256
finally:
    del sys.path[0]


class ConsumptionTests(unittest.TestCase):
    def test_evaluated_driver_bytes_source_and_direct_reference(self):
        root = Path(__file__).resolve().parents[2]
        work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        targets = [dict(packageId="Du." + a, assembly=a) for a in ("Abp", "Abp.OpenTelemetry")]
        (work / "Program.cs").write_bytes(scenarios.probe(root, targets))
        lock, refs = scenarios.drivers(root, targets, {})
        (name, version), = refs.items()
        key = name + "/" + version
        row = dict(source="drivers", sha256=lock[(name + "." + version + ".nupkg").lower()])
        project = work / "Probe.csproj"
        reference = f'<PackageReference Include="{name}" Version="[{version}]" />'
        proof = dict(graph={key: row})
        project.write_text(f"<Project>{reference}</Project>")
        consumer._probe_inputs(work, proof, targets)
        for change in (dict(source="external"), dict(sha256="0" * 64)):
            with self.assertRaises(VerificationError):
                consumer._probe_inputs(work, dict(graph={key: row | change}), targets)
        for bad in ("", reference * 2, reference.replace(version, "9.9.9")):
            project.write_text(f"<Project>{bad}</Project>")
            with self.assertRaises(VerificationError):
                consumer._probe_inputs(work, proof, targets)
        (work / "Program.cs").write_bytes(b"changed")
        with self.assertRaisesRegex(VerificationError, "受信探针"):
            consumer._probe_inputs(work, proof, targets)

    def test_runtime_conflict_must_bind_exact_restored_asset(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        cli = SimpleNamespace(work=work, cache=work / "cache")
        (work / "Probe.csproj").write_text('<Project><PackageReference Include="A" Version="[1]" /></Project>')
        node = dict(type="package", runtime={"lib/B.dll": {}})
        target = {"A/1": dict(type="package", dependencies={"B": "2"}), "B/2": node}
        refs = {"A": dict(target="Package", version="[1, 1]")}
        libraries = {key: dict(type="package", path=key.lower(), sha512="pin") for key in target}
        assets = dict(project=dict(frameworks={"net10.0": dict(dependencies=refs)}),
                      libraries=libraries, targets={"net10.0": target})
        deps = dict(libraries={"A/1": dict(sha512="sha512-pin")})
        frozen = {"A/1": dict(inDeps=True), "B/2": dict(inDeps=False)}
        args = cli, assets, deps, frozen, "net10.0"
        conflicts = work / "conflicts.txt"
        conflicts.write_text(str(cli.cache / "b/1/lib/B.dll"))
        with self.assertRaisesRegex(VerificationError, "冲突记录"):
            consumer._resolved_assets(*args)
        conflicts.write_text(str(cli.cache / "b/2/lib/B.dll"))
        consumer._resolved_assets(*args)
        libraries["A/1"]["sha512"] = "other"
        with self.assertRaisesRegex(VerificationError, "摘要"):
            consumer._resolved_assets(*args)

    def test_debug_replay_binds_both_processes_to_module_document_and_line(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        app = work / "app"
        app.mkdir()
        for file in ("Abp.dll", "Abp.pdb", "Probe.dll"):
            (app / file).write_bytes(file.encode())
        expected = {p.stem: sha256(p) for p in app.glob("*.dll")}
        loaded = [dict(name=n, standard=True, sha256=h, path=str(app / (n + ".dll"))) for n, h in expected.items()]
        points = {"Abp": dict(document="/_/src/Abp/Check.cs", line=29, sha256="a" * 64)}
        module = dict(id="m1", path=str(app / "Abp.dll"), symbolStatus="Symbols loaded.")
        frame = dict(moduleId="m1", line=29, source=dict(path=points["Abp"]["document"]))

        def session(label, pid, top, *, process=None):
            messages = [dict(event="process", body=dict(systemProcessId=process or pid)),
                        dict(event="module", body=dict(module=module)), dict(event="stopped", body=dict(reason="breakpoint")),
                        dict(type="response", command="stackTrace", body=dict(stackFrames=[top])),
                        dict(event="exited", body=dict(exitCode=0))]
            trace = work / (label + ".jsonl")
            trace.write_text("\n".join(map(json.dumps, messages)))
            receipt = work / ("runtime.json" if label == "warm" else "cold.json")
            receipt.write_text(json.dumps(dict(pid=pid, loaded=loaded, completed=1, lines=[])))
            return dict(session=label, pid=pid, hits=["Abp"], modules=debug._modules(app, messages, points, ["Abp"], True),
                        traceSha256=sha256(trace), runtimeSha256=sha256(receipt))

        warm = session("warm", 2, frame)
        cold = session("cold", 1, frame)
        consumer._debug_receipts(work, [cold, warm], expected, points, True)
        with self.assertRaises(VerificationError):
            consumer._debug_receipts(work, [warm], expected, points, True)
        for top, process in ((frame, 2), (frame | dict(moduleId="other"), 1), (frame | dict(line=3), 1),
                             (frame | dict(source=dict(path="other.cs")), 1)):
            with self.assertRaises(VerificationError):
                cold = session("cold", 1, top, process=process)
                consumer._debug_receipts(work, [cold, warm], expected, points, True)

    def test_only_exact_target_index_lag(self):
        raw = (b"Probe.csproj : error NU1102: Unable to find package Du.Abp.MailKit with version (= 0.2.0)\n"
               b"Probe.csproj : error NU1102:   - Found 1 version(s) in nuget.org [ Nearest version: 0.2.0-preview.1 ]")
        self.assertTrue(consumer.index_pending(raw, "Du.Abp.MailKit", "0.2.0"))
        for log in (raw.replace(b"MailKit", b"Other"), raw.replace(b"NU1102", b"NU1301"),
                    raw.replace(b"nuget.org", b"verified"), raw.replace(b"nuget.org", b"other"),
                    raw + b"\nerror NU1301", raw.replace(b"0.2.0", b"0.2.1")):
            self.assertFalse(consumer.index_pending(log, "Du.Abp.MailKit", "0.2.0"))

    def test_every_pair_has_one_consumer(self):
        rows = list(stable.Release().items.values())[14:]
        self.assertEqual({r["id"] for r in rows}, consumer.SCENARIOS.keys())
        for main, symbols in zip(rows[::2], rows[1::2]):
            name, version = main["id"], main["version"]
            self.assertEqual((symbols["id"], symbols["version"]), (name, version))
            refs, files = consumer.inputs(name, version, consumer.probe.NUGET)
            project = ET.fromstring(files["Probe.csproj"])
            self.assertEqual([k for k in refs if k.startswith("Du.")], [name])
            self.assertEqual(project.find("ItemGroup/PackageReference").get("Version"), f"[{version}]")
            self.assertIn(f'const string scenario = "{consumer.SCENARIOS[name]}";', files["Component.cs"].decode())
            sources = ET.fromstring(files["NuGet.Config"]).findall("packageSources/add")
            self.assertEqual([s.attrib for s in sources], [dict(key="nuget.org", value=consumer.probe.NUGET)])
            _, local = consumer.inputs(name, version, "/isolated")
            sources = ET.fromstring(local["NuGet.Config"]).findall("packageSources/add")
            self.assertEqual([s.attrib for s in sources], [dict(key="verified", value="/isolated")])

    def test_absent_dependency_or_symbol_as_main(self):
        main = dict(packageId="Du.AutoMapper.Collection", version="11.0.2", kind="main", asset={},
                    nuspec=dict(dependencies={"Du.AutoMapper": dict(version="[14.0.2]")}))
        engine = dict(packageId="Du.AutoMapper", version="14.0.2", kind="main", asset={}, nuspec=dict(dependencies={}))
        with self.assertRaisesRegex(VerificationError, "缺归档核验"):
            consumer.consume(main, [main, engine], None, {main["packageId"]: "unused"}, external={})
        symbol = main | {"kind": "symbols"}
        with self.assertRaisesRegex(VerificationError, "入口"):
            consumer.consume(symbol, [main, symbol, engine], None, {}, external={})

    def test_natural_load_and_call_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            output = work / consumer.probe.OUT
            output.mkdir(parents=True)
            path = output / "Abp.Web.Common.dll"
            path.write_bytes(b"example")
            name = "Du.Abp.Web.Common"
            rows = {name: dict(dll=dict(path=path.name, sha256=sha256(path)))}
            assembly = dict(name=path.stem, path=str(path), context="Default", sha256=sha256(path))
            valid = dict(scenario="AJAX", call={"Result": "ok"}, loaded=[assembly])
            for changes in (dict(call=None), dict(scenario="TENANTS"), dict(loaded=[]),
                            dict(loaded=[assembly | {"sha256": "wrong"}]), dict(loaded=[assembly, assembly])):
                (work / "execution.json").write_text(json.dumps(valid | changes))
                with self.assertRaises(VerificationError):
                    consumer.inspect_run(work, name, rows, {name})

    def test_main_graph_uses_signed_cache_and_original_closure(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        cache = work / "cache"
        source = consumer.probe.NUGET
        cli = SimpleNamespace(work=work, cache=cache, config=work / "NuGet.Config", sources={"nuget.org": source})
        restore = dict(sources={source: {}}, configFilePaths=[str(cli.config)], frameworks={"net10.0": {}},
                       packagesPath=str(cache))
        graph = {}
        data = dict(project=dict(restore=restore), targets={"net10.0": graph}, libraries={},
                    packageFolders={str(cache): {}})
        (work / "obj").mkdir()
        assets = work / "obj/project.assets.json"
        expected, signed = {}, {}
        for name, origin in (("Du.Sample", "feed"), ("Other", "external")):
            key = name + "/1.0.0"
            folder = cache / key.lower()
            folder.mkdir(parents=True)
            pin = write(folder / (name.lower() + ".1.0.0.nupkg"), name.encode())
            write(folder / ".nupkg.metadata", stable.encoded(dict(contentHash="test", source=source)))
            data["libraries"][key] = dict(sha512="test")
            graph[key] = dict(type="package")
            expected[key] = dict(sha256=pin, source=origin, dependencies={})
            if origin == "feed":
                signed[key] = pin
                expected[key]["sha256"] = "f" * 64
        assets.write_bytes(stable.encoded(data))
        consumer._main_graph(cli, expected, signed)
        for bad in ({}, {"Du.Sample/1.0.0": "f" * 64}, signed | {"Other/1.0.0": "a" * 64}):
            with self.assertRaises(VerificationError):
                consumer._main_graph(cli, expected, bad)
        for bad in ({"source": "other", "contentHash": "test"}, {"source": source, "contentHash": "wrong"}):
            (folder / ".nupkg.metadata").write_bytes(stable.encoded(bad))
            with self.assertRaises(VerificationError):
                consumer._main_graph(cli, expected, signed)
        (folder / ".nupkg.metadata").write_bytes(stable.encoded(dict(contentHash="test", source=source)))
        graph["Du.Sample/1.0.0"]["dependencies"] = {"Other": "[1.0.0]"}
        assets.write_bytes(stable.encoded(data))
        with self.assertRaises(VerificationError):
            consumer._main_graph(cli, expected, signed)
        graph["Du.Sample/1.0.0"]["dependencies"] = {}
        restore["sources"]["other"] = {}
        assets.write_bytes(stable.encoded(data))
        with self.assertRaises(VerificationError):
            consumer._main_graph(cli, expected, signed)


def inspect_symbols(work, final, manifest):
    # 同一次检查器构建用于 19 对，仅取定稿归档，不访问符号服务。
    work.mkdir()
    env = tools.environment(work) | dict(NUGET_CERT_REVOCATION_MODE="offline", DOTNET_EnableDiagnostics="0")
    write(work / "global.json", stable.encoded(dict(sdk=dict(version=tools.SDK, rollForward="disable"))))
    write(work / "NuGet.Config", tools.CONFIG.encode())
    inputs = manifest["inputs"]
    builds = tools.build(work, env, inputs["tools"]["Program.cs"])
    require(all(r["exitCode"] == 0 for r in builds.values()), "检查器构建失败")
    checks = {}
    for name in consumer.SCENARIOS:
        row = manifest["packages"][name]
        key = f'{name}.{row["version"]}'
        folder = work / key
        folder.mkdir()
        main, symbols = (final / row[k]["path"] for k in ("nupkg", "snupkg"))
        for archive, kind in ((main, "dll"), (symbols, "pdb")):
            path = row[kind]["path"]
            with ZipFile(archive) as handle:
                write(folder / Path(path).name, handle.read(path))
        receipt = dict(symbolsSha256=row["snupkg"]["sha256"])
        for tool in builds:
            receipt[tool] = tools.execute(work, env, folder / f"{tool}.log", tools.inspect_args(tool, key, row))
        pair = key, row, main, symbols, inputs
        checks[name] = check.pairing(work, name, pair, {"tools": builds}, receipt)
        write(folder / "proof.json", stable.encoded(receipt))
    return checks


def isolated(args):
    audit = readiness.audit_materials(args.final, args.revision, args.versions)
    require(audit["materialsVerified"], "定稿或修订未通过核验")
    items = audit["items"]
    manifest = stable.load(args.final / "manifest.json", stable.MANIFEST_SHA)
    checksums = {i["packageId"]: i["sha256"] for i in items if i["kind"] == "main"}
    work = args.work.resolve()
    work.mkdir(mode=0o700)
    symbols = inspect_symbols(work / "symbols", args.final, manifest)
    results = {}
    for item in items:
        name = item["packageId"]
        if item["kind"] != "main" or name not in consumer.SCENARIOS:
            continue
        result = consumer.consume(item, items, work / name, checksums,
                                  external=manifest["inputs"]["external"], isolated_feed=args.feed)
        require(result["status"] == "isolated" and symbols[name]["dllSha256"] == result["loaded"][name],
                "本地实载与符号配对不符")
        results[name] = result | dict(symbols=symbols[name])
        print(name, result["scenario"], "isolated", flush=True)
    require(results.keys() == consumer.SCENARIOS.keys(), "未覆盖全部场景")
    write(work / "results.json", stable.encoded(results))


if __name__ == "__main__":
    if "--work" in sys.argv:
        parser = argparse.ArgumentParser()
        for key in ("work", "final", "revision", "versions", "feed"):
            parser.add_argument("--" + key, type=lambda x: Path(x).resolve(), required=True)
        isolated(parser.parse_args())
    else:
        unittest.main()
