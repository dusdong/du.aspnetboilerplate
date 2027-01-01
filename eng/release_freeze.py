"""工程求值拓扑的独立预检和原件复读。只使用本地生产树、已验基线和离线锁。"""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import release_local as local
import release_pack as pack
import release_prepare as prepare
import release_scenarios as scenarios
import release_verify as verify
from release_contract import encode
from release_daily import same
from release_mapping import _feed, _json, digest, read, require
from release_publish import receipts
from verify import read_json, sha256
from verify_unified_consumer import controlled


def _originals(roots, docs, rows):
    old = local.rollback_rows(docs, rows)
    require(old.keys() == rows.keys(), "rollback.scope")
    archives = {}
    for name, row in old.items():
        raw = read(roots["baseline"], row["main"]["path"], name)
        require(digest(raw) == row["main"]["sha256"], name + ".rollback")
        archives[name] = raw
    return old, archives


def _restored(folder, sources):
    """按原位置核验，不创建目录或启动 SDK。"""
    return SimpleNamespace(work=folder, sources=sources, config=folder / "NuGet.Config", cache=folder / "cache")


def _built(roots, rows, baseline, lock, hashes, item, build, old, previous, raw):
    name = item["packageId"]
    row = rows[name]
    assembly, version = row["assemblyName"], row["version"]
    tfm, = row["frameworks"]
    folder = roots["candidate"]
    project = local.CLASSIC + "/" + row["project"]
    xml = read(folder, project, name)
    require(digest(xml) == hashes[row["project"]], name + ".project")
    mapping = pack.source_map(row, item["sourceCommit"], hashes, ET.fromstring(xml))
    files, meta = pack._materials(previous, row, old, baseline["materials"][name])
    pack.check_archive(raw, row, item["sourceCommit"], item["repository"], files, meta, item["targets"])
    identity = [assembly, row["rootNamespace"], name, version]
    inputs = "inputs/" + name + "/"
    require(build["identity"] == identity == read(folder, inputs + "identity.txt", name).decode().strip().split("|")
            and build["api"] == "strict"
            and read(folder, inputs + "api.txt", name).decode().strip() == tfm + "|" + assembly + ".dll"
            and build["materials"] == {k: digest(data) for k, data in files.items()}
            and build["dllSha256"] == item["targets"][0]["dll"]["sha256"], name + ".build")
    assets = str(Path(project).parent / "obj/project.assets.json")
    require(digest(read(folder, assets, name)) == build["assetsSha256"], name + ".assets")
    cli = _restored(folder, dict(feed=folder / "feed", external=roots["feed"] / "external"))
    same(pack._restore(cli, folder / assets, row, rows, lock, baseline["graphs"][name]), build["graph"],
         name + ".build.graph")
    return mapping, files


def _inspection(folder, roots, docs, rows, mains, old, previous, build, targets, lock, *, saved=None):
    source = roots["source"]
    baseline = read_json(roots["baseline"] / "manifest.json")["inputs"]
    builds = build["builds"]
    hashes = pack.sources(roots, docs, baseline, None, builds, rows)
    require(build["files"] == hashes, "build.export")
    if saved is None:
        folder.mkdir()
        cli = local.Dotnet(folder, docs["toolchain"]["dotnet"], {})
        code = read(roots["candidate"], local.CLASSIC + "/" + prepare.INSPECTOR, "inspector")
        require(digest(code) == hashes[prepare.INSPECTOR], "inspector.git")
        tool = prepare.inspector(cli, source, code)
        debug = prepare.inspector(cli, source, read(source, "eng/r4-inspection/Program.cs", "debug"), debug=True)
    commands = {"sdk", "inspect", "debug"}
    checks, documents = {}, {}
    approved = lock | {Path(p["path"]).name: p["sha256"] for p in docs["candidate"]["packages"]}
    for item in docs["candidate"]["packages"]:
        name = item["packageId"]
        row, raw = rows[name], mains[name]
        commit = docs["source"]["productionCommits"][row["repository"]]
        url = docs["policy"]["repositories"][row["repository"]]
        require(old[name]["sourceCommit"] == commit and read(roots["candidate"], item["path"], name) == raw,
                name + ".origin")
        check = dict(version=row["version"], sourceCommit=commit, repository=url, main=digest(raw))
        if name not in builds:
            # 原独立符号不在本批。复用范围限于同一已验签后主包和原 DLL。
            require(raw == previous[name] and old[name]["delivery"] == "independent", name + ".reuse")
            with ZipFile(BytesIO(raw)) as archive:
                dll = digest(archive.read(local.asset(row, "dll")))
            checks[name] = check | dict(sourceLink="verified-baseline", api="reuse", dllSha256=dll,
                                        acceptanceSha256=old[name]["acceptanceSha256"])
            continue
        mapping, files = _built(roots, rows, baseline, approved, hashes, item, builds[name],
                                old[name], previous[name], raw)
        assembly = row["assemblyName"]
        expected = {(tfm, assembly): baseline["binaries"][name] for tfm in row["frameworks"]}
        if saved is None:
            inspected = verify.inspect_main(cli, tool, debug, raw, row, commit, url, expected, hashes, mapping=mapping)
            same(inspected, item["targets"], name + ".targets")
            verify.compare_api(cli, name, previous[name], raw, inspected, materials=files)
        for target in item["targets"]:
            tfm = target["tfm"]
            label = f"{name}-{tfm}-{assembly}"
            commands.update(label + "-" + suffix for suffix in ("source", "debug", "api"))
            info = _json(read(folder, "logs/" + label + "-source.log", name), name)
            same(_json(read(folder, "logs/" + label + "-debug.log", name), name), target["codeView"], label)
            require(info["sourceLink"] == mapping and digest(encode(mapping)) == target["sourceLinkSha256"]
                    and info["assembly"] == target["assembly"] == expected[tfm, assembly]["assembly"]
                    and not info["issues"] and len(info["documents"]) == target["documentCount"]
                    and digest(encode(info["documents"])) == target["documentsSha256"], label + ".documents")
            documents[name, tfm, assembly] = [dict(document=d["name"], sha256=d["hash"])
                                               for d in info["documents"] if not d["generated"]]
        checks[name] = check | dict(targets=item["targets"], sourceLink="git-and-embedded", api="strict")
    scenarios.breakpoints(targets, documents)
    recorded = cli.commands if saved is None else saved["commands"]
    receipts(folder, recorded, commands)
    return dict(packages=checks, coverage=targets, commands=recorded, signature="unsigned-local",
                publicSignature="unchecked", accountPolicy="unknown", remoteSource="unchecked", authorized=False)


def _project(direct, rows, refs):
    project = ET.fromstring('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
                            '<ImplicitUsings>enable</ImplicitUsings><UseAppHost>false</UseAppHost>'
                            '</PropertyGroup><ItemGroup/></Project>')
    ET.SubElement(project[0], "TargetFramework").text = local.TFM
    if refs:
        ET.SubElement(project[1], "FrameworkReference", Include="Microsoft.AspNetCore.App")
    require(not rows.keys() & refs.keys(), "drivers.scope")
    for name, version in ({n: rows[n]["version"] for n in direct} | refs).items():
        ET.SubElement(project[1], "PackageReference", Include=name, Version=f"[{version}]")
    audit = ET.SubElement(project, "Target", Name="RecordConflicts", AfterTargets="ResolveReferences")
    ET.SubElement(audit, "WriteLinesToFile", File="conflicts.txt", Lines="@(_ConflictPackageFiles)", Overwrite="true")
    return ET.tostring(project, encoding="utf-8")


def _consume(work, sdk, sources, lock, direct, refs, rows, archives, code, *, explicit=False, saved=None):
    sources = sources | dict(feed=work / "feed")
    project = _project(direct, rows, refs)
    approved = lock | {f"{name}.{rows[name]['version']}.nupkg": digest(raw) for name, raw in archives.items()}
    output = work / "bin/Release" / local.TFM
    if saved is None:
        work.mkdir()
        sources["feed"].mkdir()
        for name, raw in archives.items():
            (sources["feed"] / f"{name}.{rows[name]['version']}.nupkg").write_bytes(raw)
        (work / "Program.cs").write_bytes(code)
        (work / "Probe.csproj").write_bytes(project)
        cli = local.Dotnet(work, sdk, sources)
        require(not any(cli.cache.iterdir()), "consumer.cold")
        cli.restore("restore", work / "Probe.csproj", local.ISOLATED)
        flags = ["-p:CopyDebugSymbolFilesFromPackages=true"] if explicit else []
        cli.run("build", "build", work / "Probe.csproj", "-c", "Release", "--no-restore", *local.ISOLATED, *flags)
    else:
        cli = _restored(work, sources)
        receipts(work, saved["commands"], {"sdk", "restore", "build", "run"})
        require(read(work, "Program.cs", "probe") == code and read(work, "Probe.csproj", "project") == project,
                "consumer.probe")
    assets, deps_path = work / "obj/project.assets.json", output / "Probe.deps.json"
    deps = read_json(deps_path)
    records = local.graph(cli, assets, rows, direct, approved, deps=deps["libraries"], drivers=refs)
    runtime_graph = deps["targets"][deps["runtimeTarget"]["name"]]
    expected, symbols = verify.outputs(cli, output, runtime_graph, rows, archives, main=True, copy_symbols=explicit)
    if saved is None:
        cli.run("run", output / "Probe.dll")
    actual = scenarios.runtime(work, output, expected)
    # 行为原件含小数，按原字节留存。冻结协议只收整数、字符串和已验实载记录。
    return dict(graph=records, symbols=symbols, commands=cli.commands if saved is None else saved["commands"],
                runtime=dict(pid=actual["pid"], loaded=actual["loaded"]), runtimeSha256=sha256(work / "runtime.json"),
                probeSha256=digest(code), projectSha256=digest(project), assetsSha256=sha256(assets),
                depsSha256=sha256(deps_path), conflictsSha256=sha256(work / "conflicts.txt"))


def preflight(work, roots, docs, rows, pairs, build, *, saved=None):
    """新验和复读共用实际包图与输出检查。复读只读取原目录和回执。"""
    targets = scenarios.select(docs["plan"])
    lock = _feed(roots["feed"], docs["source"])
    drivers, refs = scenarios.drivers(roots["source"], targets, lock)
    require(not any(map(controlled, lock | drivers)), "feed.controlled")
    sources = dict(external=roots["feed"] / "external")
    if drivers:
        source = sources["drivers"] = work / "drivers"
        if saved is None:
            source.mkdir()
            for filename, pin in drivers.items():
                data = read(roots["feed"], "drivers/" + filename, "drivers")
                require(digest(data) == pin, filename + ".driver")
                (source / filename).write_bytes(data)
        require({f.name for f in source.iterdir()} == drivers.keys()
                and all(digest(read(source, name, name)) == pin for name, pin in drivers.items()), "drivers")
    old, previous = _originals(roots, docs, rows)
    mains = {n: pair["main"] for n, pair in pairs.items()}
    checks = _inspection(work / "inspection", roots, docs, rows, mains, old, previous, build, targets, lock,
                         saved=None if saved is None else saved["checks"])
    code = scenarios.probe(roots["source"], targets)
    direct = docs["plan"]["checks"]["scenarios"][0]["packages"]
    consumption = dict(scope="local")
    for mode in ("candidate", "explicit", "rollback"):
        packages, archives = (old, previous) if mode == "rollback" else (rows, mains)
        consumption[mode] = _consume(work / mode, docs["toolchain"]["dotnet"], sources, lock | drivers, direct,
                                     refs, packages, archives, code, explicit=mode == "explicit",
                                     saved=None if saved is None else saved["consumption"][mode])
    same(consumption["candidate"]["graph"], consumption["explicit"]["graph"], "consumer.explicit.graph")
    return checks, consumption


def replay(roots, docs, rows, pairs, build):
    proof = docs["evidence"]
    require(isinstance(proof["checks"], dict) and isinstance(proof["consumption"], dict)
            and all(isinstance(proof["consumption"][mode], dict) for mode in ("candidate", "explicit", "rollback")),
            "preflight.receipts")
    checks, consumption = preflight(roots["evidence"], roots, docs, rows, pairs, build, saved=proof)
    same(checks, proof["checks"], "preflight.checks")
    same(consumption, proof["consumption"], "preflight.consumption")
