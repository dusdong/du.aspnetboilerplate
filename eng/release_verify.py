"""独立复验隔离候选、冷还原、实载及回退。此入口不提供公开验证或发送。"""

from io import BytesIO
from pathlib import Path
from uuid import UUID
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from release_contract import API_VERSION, MANIFEST_VERSION, Blocked, encode
from release_local import (CLASSIC, HUB, LOG, ISOLATED, TFM, Dotnet, asset, copy_feed, graph, preflight, report,
                           reserve, rollback_rows, save, utc)
from release_mapping import SHA, _declarations, _json, digest, fields, match, read, require, valid
from release_prepare import INSPECTOR, MAIN_VERSION, export, inspect, inspector, source_map
from release_selection import check_frozen_scope
from verify import read_json, sha256


VERSION_PROBE = "eng/release-probe/Version.cs"


def probe_source(root, docs):
    # 原入口的文件同时是 10.6 已固定的 SignalR 历史依据。
    path = VERSION_PROBE if "topology" in docs else "eng/release-probe/Program.cs"
    return read(root, path, "consumer.probe")


def runtime(work, output, expected, signalr, *, logging=True):
    receipt = read_json(work / "runtime.json")
    connections = receipt["connections"]
    require(receipt["completed"] == 1, "consumer.uow")
    if logging:
        require(receipt["lines"] == ["INFO probe"]
                and (output / "probe.log").read_text().splitlines() == receipt["lines"], "consumer.logging")
    else:
        require(receipt["lines"] == [], "consumer.logging")
    if "Abp.EntityFramework.Common" in expected:
        require(receipt.get("matched") == "ProbeContext", "consumer.dbcontext")
    require(len(connections) == len(set(connections)) == (2 if signalr else 0)
            and all(connections), "consumer.signalr")
    loaded = receipt["loaded"]
    identities = {a["name"]: a for a in loaded}
    require(len(loaded) == len(identities) and identities.keys() == expected.keys(), "consumer.loaded")
    for name, pin in expected.items():
        entry = identities[name]
        path = output / (name + ".dll")
        require(entry["standard"] is True and entry["path"] == str(path)
                and entry["sha256"] == sha256(path) == pin, name + ".runtime")
        entry["path"] = str(path.relative_to(work))
    return receipt


def consume(work, roots, docs, rows, archives, external, lock, *, rollback=False, copy_symbols=False):
    work.mkdir()
    feed = work / "feed"
    feed.mkdir()
    approved = dict(lock)
    signalr = HUB in rows
    direct = docs["plan"]["checks"]["scenarios"][0]["packages"]
    if rollback and "topology" in docs:
        direct = sorted(rows)
    project = ET.fromstring('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
                            '<ImplicitUsings>enable</ImplicitUsings></PropertyGroup><ItemGroup/></Project>')
    properties = project.find("PropertyGroup")
    ET.SubElement(properties, "TargetFramework").text = TFM
    items = project.find("ItemGroup")
    main = docs["plan"].get("schemaVersion") == MAIN_VERSION
    flags = ["MAIN_PDB"] if main else []
    if LOG not in rows:
        flags.append("NO_LOG")
    if "dbcontext-matcher" in {docs.get("topology", {}).get("probes", {}).get(n) for n in rows}:
        flags.append("DB_CONTEXT_MATCHER")
    if signalr:
        flags.append("SIGNALR")
        ET.SubElement(items, "FrameworkReference", Include="Microsoft.AspNetCore.App")
    if flags:
        ET.SubElement(properties, "DefineConstants").text = ";".join(flags)
    audit = ET.SubElement(project, "Target", Name="RecordConflicts", AfterTargets="ResolveReferences")
    ET.SubElement(audit, "WriteLinesToFile", File="conflicts.txt", Lines="@(_ConflictPackageFiles)", Overwrite="true")
    for name in direct:
        ET.SubElement(items, "PackageReference", Include=name, Version="[" + rows[name]["version"] + "]")
    for name, raw in archives.items():
        path = Path(name + "." + rows[name]["version"] + ".nupkg")
        (feed / path.name).write_bytes(raw)
        approved[path.name] = digest(raw)
    project_file = work / "Probe.csproj"
    ET.ElementTree(project).write(project_file, encoding="utf-8")
    code = probe_source(roots["source"], docs)
    (work / "Program.cs").write_bytes(code)
    cli = Dotnet(work, docs["toolchain"]["dotnet"], dict(feed=feed, external=external))
    require(not any(cli.cache.iterdir()), "consumer.cold")
    cli.restore("restore", project_file, ISOLATED)
    options = ["-p:CopyDebugSymbolFilesFromPackages=true"] if copy_symbols else []
    cli.run("build", "build", project_file, "-c", "Release", "--no-restore", *ISOLATED, *options)
    output = work / "bin/Release" / TFM
    assets = work / "obj/project.assets.json"
    deps_path = output / "Probe.deps.json"
    deps = read_json(deps_path)
    target = deps["targets"][deps["runtimeTarget"]["name"]]
    records = graph(cli, assets, rows, direct, approved, deps=deps["libraries"])
    expected, symbols = outputs(cli, output, target, rows, archives, main=main, copy_symbols=copy_symbols)
    cli.run("run", output / "Probe.dll")
    return dict(**({"symbols": symbols} if main else {}), graph=records, commands=cli.commands,
                assetsSha256=sha256(assets), depsSha256=sha256(deps_path),
                conflictsSha256=sha256(work / "conflicts.txt"), projectSha256=sha256(project_file), probeSha256=digest(code), runtimeSha256=sha256(work / "runtime.json"),
                runtime=runtime(work, output, expected, signalr, logging=LOG in rows))


def outputs(cli, output, target, rows, archives, *, main, copy_symbols):
    """逐件核对缓存、运行声明和输出字节。"""
    expected = {"Probe": sha256(output / "Probe.dll")}
    symbols = {}
    for name, row in rows.items():
        key = name + "/" + row["version"]
        dll = asset(row, "dll")
        with ZipFile(BytesIO(archives[name])) as archive:
            pin = digest(archive.read(dll))
            pdb = asset(row, "pdb")
            if main and pdb in archive.namelist():
                cached = sha256(cli.cache / key.lower() / pdb)
                copied = output / Path(pdb).name
                require(cached == digest(archive.read(pdb)) and (not copy_symbols or copied.is_file())
                        and (not copied.exists() or sha256(copied) == cached), key + ".pdb")
                symbols[name] = dict(sha256=cached, copied=copied.is_file())
        require(dll in target[key]["runtime"] and pin == sha256(cli.cache / key.lower() / dll)
                == sha256(output / Path(dll).name), key + ".output")
        expected[row["assemblyName"]] = pin
    return expected, symbols


def candidate_files(roots, inputs, docs, pins, *, main=False):
    """先核全部键和路径，再使用独立引用的制备证据和原始归档。"""
    folder = roots["candidate"]
    candidate = docs["candidate"]
    schema = MAIN_VERSION if main else API_VERSION
    fields(candidate, "schemaVersion batchId planSha256 packages evidence", "candidate")
    require(type(candidate["schemaVersion"]) is int and candidate["schemaVersion"] == schema, "candidate.version")
    require(read(folder, "candidate.json", "candidate") == inputs["candidate"]
            and candidate["batchId"] == "local-" + pins["plan"] and candidate["planSha256"] == pins["plan"],
            "candidate.binding")
    raw = read(folder, "evidence/build.json", "build")
    require(digest(raw) == match(candidate["evidence"], SHA, "candidate.evidence"), "build.evidence")
    proof = _json(raw, "build")
    fields(proof, "schemaVersion bindings files commands builds", "build")
    expected = {k: v for k, v in pins.items() if k != "candidate"}
    require(type(proof["schemaVersion"]) is int and proof["schemaVersion"] == schema
            and proof["bindings"] == expected, "build.bindings")
    plan = docs["plan"]
    scope = plan["upload"] + plan["reuse"]
    packages = candidate["packages"]
    valid(isinstance(packages, list), "candidate.packages")
    require(len(packages) == len(scope), "candidate.packages")
    pairs, commands, builds = {}, {"sdk", "inspect"}, set()
    if main:
        commands.add("debug")
    for ref, item in zip(scope, packages):
        name, kind, version = ref["packageId"], ref["kind"], ref["version"]
        new = "sequence" in ref
        label = name + "." + kind
        extra = " pdb" if new and kind == "symbols" else ""
        if main:
            require(kind == "main", label + ".kind")
            if new:
                extra = " targets sourceCommit repository signature"
        fields(item, "packageId version kind path bytes sha256 sourceRole" + extra, label)
        if main and new:
            require(item["signature"] == "unsigned" and item["repository"] == docs["policy"]["repositories"][CLASSIC]
                    and item["sourceCommit"] == docs["source"]["productionCommits"][CLASSIC], label + ".origin")
            commands.add(name + "-debug")
        require(all(item[k] == ref[k] for k in ("packageId", "version", "kind"))
                and item["sourceRole"] == ("build" if new else "reuse"), label + ".key")
        path = f"feed/{name}.{version}.nupkg" if kind == "main" else f"symbols/{name}.{version}.snupkg"
        require(item["path"] == path and (new or item["sha256"] == ref["sha256"]), label + ".path")
        data = read(folder if new else roots["baseline"], path, label)
        require(type(item["bytes"]) is int and len(data) == item["bytes"] and digest(data) == item["sha256"],
                label + ".archive")
        pairs.setdefault(name, {})[kind] = data
        if new and kind == "main":
            builds.add(name)
            commands.update(name + "-" + action for action in ("restore", "build", "source", "pack"))
    require(set(proof["builds"]) == builds and set(proof["commands"]) == commands, "build.scope")
    for label in commands:
        raw = read(folder, "logs/" + label + ".json", label)
        require(digest(raw) == proof["commands"][label], label + ".receipt")
        record = _json(raw, label)
        require(type(record["exitCode"]) is int and record["exitCode"] == 0 and
                digest(read(folder, "logs/" + label + ".log", label)) == record["logSha256"], label + ".log")
    return pairs, proof


def payload(data, row, kind, commit, url):
    name = row["packageId"]
    label = name + "." + kind
    require(_declarations(data, name, row["version"], commit, url, [TFM]) == row["dependencies"],
            label + ".dependencies")
    symbol = kind == "symbols"
    member = asset(row, "pdb" if symbol else "dll")
    with ZipFile(BytesIO(data)) as package:
        names = package.namelist()
        require(len({n.casefold() for n in names}) == len(names) and package.testzip() is None
                and all(not n.startswith("/") and "\\" not in n and ".." not in n.split("/") for n in names)
                and ".signature.p7s" not in {n.casefold() for n in names}
                and [n for n in names if n.lower().endswith((".dll", ".pdb"))] == [member], label + ".payload")
        if not symbol:
            text = package.read("README.md").decode()
            require(name + " " + row["version"] in text and commit in text and package.read("LICENSE.md"),
                    label + ".readme")
        return package.read(member)


def main_payload(data, row, commit, url, expected, *, evaluated=False):
    """只按登记的 (TFM, 程序集名) 提取成对资产，不从包内文件反推应验范围。"""
    name = row["packageId"]
    require(_declarations(data, name, row["version"], commit, url, row["frameworks"]) == row["dependencies"],
            name + ".dependencies")
    require(expected and {tfm for tfm, _ in expected} == set(row["frameworks"]), name + ".targets")
    paths = {(tfm, assembly): (f"lib/{tfm}/{assembly}.dll", f"lib/{tfm}/{assembly}.pdb")
             for tfm, assembly in expected}
    with ZipFile(BytesIO(data)) as package:
        names = package.namelist()
        require(len({n.casefold() for n in names}) == len(names) and package.testzip() is None
                and all(not n.startswith("/") and "\\" not in n and ":" not in n
                        and not set(n.split("/")) & {"", ".", ".."} for n in names)
                and ".signature.p7s" not in {n.casefold() for n in names}
                and {n for n in names if n.lower().endswith((".dll", ".pdb", ".snupkg"))}
                == {path for pair in paths.values() for path in pair}, name + ".payload")
        meta = ET.fromstring(package.read(name + ".nuspec")).find("{*}metadata")
        license_node = meta.find("{*}license")
        expression = evaluated and license_node is not None and license_node.get("type") == "expression"
        for field, value in (("projectUrl", url.removesuffix(".git")), ("readme", "README.md"),
                             ("license", "MIT" if expression else "LICENSE.md")):
            nodes = meta.findall("{*}" + field)
            require(len(nodes) == 1 and nodes[0].text == value, name + "." + field)
        text = package.read("README.md").decode()
        require((expression or license_node.get("type") == "file") and meta.findtext("{*}authors")
                and package.read("LICENSE.md") and url.removesuffix(".git") + "/tree/" + commit in text
                and f"dotnet add package {name} --version {row['version']}" in text, name + ".readme")
        return {key: (package.read(dll), package.read(pdb)) for key, (dll, pdb) in paths.items()}


def inspect_main(cli, tool, debug, data, row, commit, url, expected, sources, *, mapping=None):
    name = row["packageId"]
    assets = main_payload(data, row, commit, url, expected, evaluated=mapping is not None)
    targets = []
    for (tfm, assembly), (image, symbols) in sorted(assets.items()):
        directory = cli.work / name / tfm
        directory.mkdir(parents=True, exist_ok=True)
        dll, pdb = (directory / (assembly + ext) for ext in (".dll", ".pdb"))
        dll.write_bytes(image)
        pdb.write_bytes(symbols)
        targets.append(inspect(cli, tool, f"{name}-{tfm}-{assembly}", row | dict(assemblyName=assembly),
                               dll, pdb, expected[tfm, assembly], mapping if mapping is not None else source_map(row, commit, sources), sources,
                               tfm=tfm, debug_tool=debug))
    return targets


def compare_api(cli, name, old, current, targets, *, materials=None):
    """用固定 SDK 的严格 ApiCompat 校验已发布目标，首发没有旧程序集。"""
    project = cli.work / "Compare.csproj"
    if not project.exists():
        project.write_text("""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup>
  <Target Name="Compare" DependsOnTargets="CollectApiCompatInputs">
    <Microsoft.DotNet.ApiCompat.Task.ValidateAssembliesTask
      LeftAssemblies="$(Previous)" RightAssemblies="$(Candidate)"
      RoslynAssembliesPath="$(RoslynAssembliesPath)"
      EnableRuleCannotChangeParameterName="true" EnableStrictMode="true" />
  </Target>
</Project>""", encoding="utf-8")
    with ZipFile(BytesIO(old)) as baseline, ZipFile(BytesIO(current)) as package:
        for file in (("LICENSE.md", "abp_nupkg.png") if materials is None else materials.keys() - {"README.md"}):
            require(package.read(file) == baseline.read(file), name + "." + file)
        for target in targets:
            path = target["dll"]["path"]
            dll = cli.work / name / target["tfm"] / Path(path).name
            previous = dll.parent / "previous" / dll.name
            previous.parent.mkdir(exist_ok=True)
            previous.write_bytes(baseline.read(path))
            cli.run(f"{name}-{target['tfm']}-{dll.stem}-api", "msbuild", project, "-t:Compare",
                    "-p:Previous=" + str(previous), "-p:Candidate=" + str(dll), *ISOLATED)


def observe(work, roots, docs, rows, pairs, proof, *, main=False):
    folder = work / "inspection"
    folder.mkdir()
    cli = Dotnet(folder, docs["toolchain"]["dotnet"], {})
    src = roots["source"]
    repo = src / CLASSIC
    commit = docs["source"]["productionCommits"][CLASSIC]
    url = docs["policy"]["repositories"][CLASSIC]
    original = read_json(roots["baseline"] / "manifest.json")["inputs"]
    baseline = {r["packageId"]: r for r in docs["baseline"]["packages"]}
    built = proof["builds"]
    hashes = export(repo, commit, [INSPECTOR, *(str(Path(rows[n]["project"]).parent) for n in built)], None)
    require(all(proof["files"].get(p) == h for p, h in hashes.items()), "build.export")
    code = read(repo, INSPECTOR, "inspector")
    require(digest(code) == hashes[INSPECTOR], "inspector.git")
    tool = inspector(cli, src, code)
    debug = inspector(cli, src, read(src, "eng/r4-inspection/Program.cs", "debug"), debug=True)
    symbols = {r["packageId"]: r["pdb"] for r in docs["candidate"]["packages"]
               if r["kind"] == "symbols" and r["sourceRole"] == "build"}
    checks = {}
    current = {r["packageId"]: r for r in docs["candidate"]["packages"] if r["kind"] == "main"}
    for name, row in rows.items():
        production = commit if name in built else baseline[name]["sourceCommit"]
        project = Path(row["project"]).parent
        sources = hashes if name in built else export(repo, production, [str(project)], None)
        if name in built:
            assets = read(roots["candidate"], f"{CLASSIC}/{project}/obj/project.assets.json", name)
            require(digest(assets) == built[name]["assetsSha256"], name + ".assets")
        if main and (name in built or baseline[name].get("delivery") == "in-package"):
            expected = {(tfm, row["assemblyName"]): original["binaries"][name] for tfm in row["frameworks"]}
            data = pairs[name]["main"]
            targets = inspect_main(cli, tool, debug, data, row, production, url, expected, sources)
            if name in built:
                require(encode(targets) == encode(current[name]["targets"])
                        and built[name]["dllSha256"] == targets[0]["dll"]["sha256"], name + ".pair")
                require(built[name]["identity"] == [row["assemblyName"], row["rootNamespace"], name, row["version"]],
                        name + ".identity")
            if name in built and name in baseline:
                ref = baseline[name]["main"]
                raw = read(roots["baseline"], ref["path"], name)
                require(digest(raw) == ref["sha256"], name + ".baseline")
                compare_api(cli, name, raw, data, targets)
            checks[name] = dict(version=row["version"], sourceCommit=production, repository=url, targets=targets,
                                api="reuse" if name not in built else "strict" if name in baseline else "first-release",
                                sourceLink="git-and-embedded", main=digest(data))
            continue
        if main:
            # 原双包基线只按原依据复核，符号不进入新计划、候选或发送范围。
            ref = baseline[name]["symbols"]
            pairs[name]["symbols"] = read(roots["baseline"], ref["path"], name)
            require(digest(pairs[name]["symbols"]) == ref["sha256"], name + ".baseline.symbols")
        dll, pdb = (folder / (row["assemblyName"] + ext) for ext in (".dll", ".pdb"))
        dll.write_bytes(payload(pairs[name]["main"], row, "main", production, url))
        pdb.write_bytes(payload(pairs[name]["symbols"], row, "symbols", production, url))
        info = inspect(cli, tool, name, row, dll, pdb, original["binaries"][name],
                       source_map(row, production, sources), sources)
        identity = read_json(cli.run(name + "-debug", debug, "--symbol", dll, pdb))
        require(identity["guid"] == UUID(info["guid"]).hex.upper() and identity["stamp"] == info["stamp"]
                and identity["age"] == info["age"] and identity["name"] == pdb.name, name + ".debug")
        if name in built:
            require(encode(symbols[name]) == encode(info) and built[name]["dllSha256"] == sha256(dll), name + ".pair")
        else:
            require(original["binaries"][name]["pdb"]["Guid"] == info["guid"], name + ".baseline.debug")
        checks[name] = dict(version=row["version"], sourceCommit=production, dllSha256=sha256(dll), pdb=info,
                            debug=identity, sourceLink="git-and-embedded", main=digest(pairs[name]["main"]),
                            symbols=digest(pairs[name]["symbols"]))
    return dict(packages=checks, commands=cli.commands, signature="unsigned-local", publicSignature="unchecked",
                accountPolicy="unknown", remoteSource="unchecked", authorized=False)


def manifest(docs, pins, created):
    candidate, policy, source = docs["candidate"], docs["policy"], docs["source"]
    packages, predecessor = [], None
    for ref, actual in zip(docs["plan"]["upload"], candidate["packages"]):
        key = {k: ref[k] for k in ("packageId", "version", "kind")}
        evidence = dict(preflight="evidence/preflight.json", authorization=None, cliReceipt=None,
                        acceptance=None, consumer=None, closure=None)
        item = key | dict(sequence=ref["sequence"], sourceRole="build", fileName=Path(actual["path"]).name,
                          bytes=actual["bytes"], sha256=actual["sha256"], repository=policy["repositories"][CLASSIC],
                          sourceCommit=source["productionCommits"][CLASSIC], dependencies=ref["dependencies"],
                          prerequisites=ref["prerequisites"], predecessor=predecessor, mainPackage=None,
                          evidence=evidence, status="PLANNED")
        if key["kind"] == "symbols":
            item.update(mainPackage=key | {"kind": "main"}, pdb=actual["pdb"])
        packages.append(item)
        predecessor = key
    return dict(schemaVersion=MANIFEST_VERSION, batchId=candidate["batchId"], mode="daily", product=policy["product"],
                releaseLine=policy["releaseLine"], toolchain=docs["toolchain"], createdAt=created,
                source=source | dict(planSha256=pins["plan"], candidateSha256=pins["candidate"]),
                sourcePolicy=dict(target=docs["request"]["target"], repositories=policy["repositories"]),
                policies=dict(policyId=policy["policyId"], policySha256=pins["policy"], symbols=policy["symbols"]),
                packages=packages)


def verify(inputs, pins, *, roots, work, scope):
    valid(scope in ("local", "public"), "verify.scope")
    if scope != "local":
        raise Blocked("隔离目标未提供公开读取许可或公开续验能力")
    docs, rows = preflight(inputs, pins, roots, candidate=True)
    return _verify(inputs, pins, roots, work, docs, rows, check_frozen_scope)


def _verify(inputs, pins, roots, work, docs, rows, freeze, *, main=False):
    try:
        pairs, proof = candidate_files(roots, inputs, docs, pins, main=main)
        reserve(work, roots)
        if main and docs["topology"]["schemaVersion"] == MAIN_VERSION:
            import release_freeze
            checks, consumption = release_freeze.preflight(work, roots, docs, rows, pairs, proof)
        else:
            checks = observe(work, roots, docs, rows, pairs, proof, main=main)
            lock = copy_feed(work, roots, docs)
            mains = {name: pair["main"] for name, pair in pairs.items()}
            current = consume(work / "candidate", roots, docs, rows, mains, work / "external", lock)
            old = rollback_rows(docs, rows)
            original = {name: read(roots["baseline"], row["main"]["path"], name) for name, row in old.items()}
            require(all(digest(original[name]) == row["main"]["sha256"] for name, row in old.items()), "rollback.archive")
            previous = consume(work / "rollback", roots, docs, old, original, work / "external", lock, rollback=True)
            consumption = dict(scope="local", candidate=current, rollback=previous)
            if main:
                explicit = consume(work / "explicit", roots, docs, rows, mains, work / "external", lock, copy_symbols=True)
                require(explicit["graph"] == current["graph"], "consumer.explicit.graph")
                consumption.update(explicit=explicit)
        if main:
            evidence = dict(schemaVersion=MAIN_VERSION, bindings=pins, checks=checks, consumption=consumption,
                            observedAt=utc())
            (work / "evidence").mkdir()
            path = "evidence/preflight.json"
            receipt = save(work / path, evidence)
            return report(pins, checks=checks, consumption=consumption, evidence=dict(path=path, sha256=receipt))
        created = utc()
        frozen = manifest(docs, pins, created)
        pin = digest(encode(frozen))
        freeze(inputs | {"manifest": encode(frozen)}, pins | {"manifest": pin}, roots=roots)
        (work / "evidence").mkdir()
        evidence = dict(schemaVersion=API_VERSION, bindings=pins, checks=checks, consumption=consumption,
                        manifestSha256=pin, observedAt=created)
        path = "evidence/preflight.json"
        receipt = save(work / path, evidence)
        save(work / (frozen["batchId"] + "-manifest.json"), frozen)
        return report(pins, checks=checks, consumption=consumption, evidence=dict(path=path, sha256=receipt),
                      manifest=frozen, manifestSha256=pin)
    except (OSError, KeyError, TypeError, ValueError, BadZipFile, ET.ParseError) as error:
        raise Blocked("本地候选、制备证据或实测结果不完整") from error
