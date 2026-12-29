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
from release_prepare import INSPECTOR, export, inspect, inspector, source_map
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


def consume(work, roots, docs, rows, archives, external, lock, *, rollback=False):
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
    flags = []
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
    cli.run("build", "build", project_file, "-c", "Release", "--no-restore", *ISOLATED)
    output = work / "bin/Release" / TFM
    assets = work / "obj/project.assets.json"
    deps_path = output / "Probe.deps.json"
    deps = read_json(deps_path)
    target = deps["targets"][deps["runtimeTarget"]["name"]]
    records = graph(cli, assets, rows, direct, approved, deps=deps["libraries"])
    expected = {"Probe": sha256(output / "Probe.dll")}
    for name, row in rows.items():
        key = name + "/" + row["version"]
        dll = asset(row, "dll")
        with ZipFile(BytesIO(archives[name])) as archive:
            pin = digest(archive.read(dll))
        require(dll in target[key]["runtime"] and pin == sha256(cli.cache / key.lower() / dll)
                == sha256(output / Path(dll).name), key + ".output")
        expected[row["assemblyName"]] = pin
    cli.run("run", output / "Probe.dll")
    return dict(graph=records, commands=cli.commands, assetsSha256=sha256(assets), depsSha256=sha256(deps_path),
                conflictsSha256=sha256(work / "conflicts.txt"), projectSha256=sha256(project_file), probeSha256=digest(code), runtimeSha256=sha256(work / "runtime.json"),
                runtime=runtime(work, output, expected, signalr, logging=LOG in rows))


def candidate_files(roots, inputs, docs, pins):
    """先核全部键和路径，再使用独立引用的制备证据和原始归档。"""
    folder = roots["candidate"]
    candidate = docs["candidate"]
    fields(candidate, "schemaVersion batchId planSha256 packages evidence", "candidate")
    require(read(folder, "candidate.json", "candidate") == inputs["candidate"]
            and candidate["batchId"] == "local-" + pins["plan"] and candidate["planSha256"] == pins["plan"],
            "candidate.binding")
    raw = read(folder, "evidence/build.json", "build")
    require(digest(raw) == match(candidate["evidence"], SHA, "candidate.evidence"), "build.evidence")
    proof = _json(raw, "build")
    fields(proof, "schemaVersion bindings files commands builds", "build")
    expected = {k: v for k, v in pins.items() if k != "candidate"}
    require(type(proof["schemaVersion"]) is int and proof["schemaVersion"] == API_VERSION
            and proof["bindings"] == expected, "build.bindings")
    plan = docs["plan"]
    scope = plan["upload"] + plan["reuse"]
    packages = candidate["packages"]
    valid(isinstance(packages, list), "candidate.packages")
    require(len(packages) == len(scope), "candidate.packages")
    pairs, commands, builds = {}, {"sdk", "inspect"}, set()
    for ref, item in zip(scope, packages):
        name, kind, version = ref["packageId"], ref["kind"], ref["version"]
        new = "sequence" in ref
        label = name + "." + kind
        fields(item, "packageId version kind path bytes sha256 sourceRole"
               + (" pdb" if new and kind == "symbols" else ""), label)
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


def observe(work, roots, docs, rows, pairs, proof):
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
    for name, row in rows.items():
        production = commit if name in built else baseline[name]["sourceCommit"]
        project = Path(row["project"]).parent
        sources = hashes if name in built else export(repo, production, [str(project)], None)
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
            assets = read(roots["candidate"], f"{CLASSIC}/{project}/obj/project.assets.json", name)
            require(digest(assets) == built[name]["assetsSha256"], name + ".assets")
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


def _verify(inputs, pins, roots, work, docs, rows, freeze):
    try:
        pairs, proof = candidate_files(roots, inputs, docs, pins)
        reserve(work, roots)
        checks = observe(work, roots, docs, rows, pairs, proof)
        lock = copy_feed(work, roots, docs)
        mains = {name: pair["main"] for name, pair in pairs.items()}
        current = consume(work / "candidate", roots, docs, rows, mains, work / "external", lock)
        old = rollback_rows(docs, rows)
        original = {name: read(roots["baseline"], row["main"]["path"], name) for name, row in old.items()}
        require(all(digest(original[name]) == row["main"]["sha256"] for name, row in old.items()), "rollback.archive")
        previous = consume(work / "rollback", roots, docs, old, original, work / "external", lock, rollback=True)
        consumption = dict(scope="local", candidate=current, rollback=previous)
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
    except (OSError, KeyError, TypeError, BadZipFile, ET.ParseError) as error:
        raise Blocked("本地候选、制备证据或实测结果不完整") from error
