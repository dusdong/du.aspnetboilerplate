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
    import release_readiness as readiness
    from existing_106_proof import write
    from verify import VerificationError, require, sha256
finally:
    del sys.path[0]


class ConsumptionTests(unittest.TestCase):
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
