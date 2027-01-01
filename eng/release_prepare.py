"""从确认过的生产树独占导出，按所选契约离线制备主包和调试资产。"""

from io import BytesIO
from pathlib import Path
import subprocess
from urllib.parse import quote
from uuid import UUID
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from release_contract import API_VERSION, Blocked, encode
from release_local import (CLASSIC, COMMON, ISOLATED, TFM, Dotnet, asset, copy_feed, dependencies, graph,
                           preflight, report, reserve, save)
from release_mapping import _declarations, _git, digest, read, require
from verify import read_json, sha256


MAIN_VERSION = 3
MAIN_SYMBOLS = "in-package"
INSPECTOR = "nupkg/inspect-next-major.cs"
PACK_TOOLS = {"eng/release_pack.py", "eng/release_pack.targets"}
SHARED = ("Directory.Build.props", "common.props", "configureawait.props", "global.json", INSPECTOR)


def export(repo, commit, paths, dest):
    """从已核 gitlink 批读原始 blob，排除检出过滤器、链接与工作树产物。"""
    files = {}
    for line in _git(repo, "ls-tree", "-rz", commit, "--", *paths).split(b"\0")[:-1]:
        metadata, name = line.decode().split("\t", 1)
        mode, kind, oid = metadata.split()
        require(mode in ("100644", "100755") and kind == "blob"
                and not Path(name).is_absolute() and ".." not in Path(name).parts, "export.blob")
        files[name] = oid
    result = subprocess.run(["git", "--no-replace-objects", "-C", repo, "cat-file", "--batch"],
                            env=dict(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_CONFIG_NOSYSTEM="1",
                                     GIT_CONFIG_GLOBAL="/dev/null", GIT_TERMINAL_PROMPT="0"),
                            input="".join(h + "\n" for h in files.values()).encode(), capture_output=True)
    require(result.returncode == 0, "export.git")
    stream = BytesIO(result.stdout)
    hashes = {}
    for name, oid in files.items():
        identity, kind, size = stream.readline().decode().split()
        data = stream.read(int(size))
        require(identity == oid and kind == "blob" and stream.read(1) == b"\n", "export.identity")
        if dest:
            path = dest / name
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as out:
                out.write(data)
        hashes[name] = digest(data)
    return hashes


def source_map(row, commit, hashes):
    prefix = str(Path(row["project"]).parent) + "/"
    url = f"https://raw.githubusercontent.com/dusdong/{CLASSIC}/{commit}/"
    return {"documents": {"/_/" + p: url + quote(p) for p in hashes if p.startswith(prefix) and p.endswith(".cs")}}


def inspector(cli, source, code, *, debug=False):
    folder = cli.work / ("debug" if debug else "inspect")
    folder.mkdir()
    project = folder / "InspectDll.csproj"
    project.write_bytes(read(source, "eng/r4-inspection/InspectDll.csproj", "inspector"))
    (folder / "Program.cs").write_bytes(code)
    cli.run(folder.name, "build", project, "-c", "Release", *ISOLATED, "-p:RestoreConfigFile=" + str(cli.config))
    return folder / "bin/Release" / TFM / "InspectDll.dll"


def inspect(cli, tool, name, row, dll, pdb, expected, mapping, hashes, *, tfm=TFM, debug_tool=None):
    info = read_json(cli.run(name + "-source", tool, dll, pdb))
    require(info["issues"] == [] and info["assembly"] == expected["assembly"]
            and info["assembly"]["name"] == row["assemblyName"]
            and info["target"] == ".NETCoreApp,Version=v" + tfm.removeprefix("net")
            and info["manifestResources"] == expected["resources"], name + ".assembly")
    require(info["sourceLink"] == mapping and mapping["documents"] and info["documents"], name + ".sourceLink")
    for doc in info["documents"]:
        require(doc["embedded"] is True and doc["algorithm"] == "sha256", name + ".embedded")
        if not doc["generated"]:
            require(doc["name"] in mapping["documents"]
                    and hashes.get(doc["name"].removeprefix("/_/")) == doc["hash"], name + ".source")
    debug = info["pdb"]
    if debug_tool:
        identity = read_json(cli.run(name + "-debug", debug_tool, "--symbol", dll, pdb))
        require(identity["guid"] == UUID(debug["Guid"]).hex.upper() and identity["stamp"] == debug["Stamp"]
                and identity["age"] == 1 and identity["name"] == pdb.name, name + ".debug")

        def member(path):
            return dict(path=f"lib/{tfm}/{path.name}", sha256=sha256(path), bytes=path.stat().st_size)

        return dict(tfm=tfm, assembly=info["assembly"], dll=member(dll), pdb=member(pdb),
                    codeView=identity, documentsSha256=digest(encode(info["documents"])),
                    documentCount=len(info["documents"]), embedded=True, sourceLinkSha256=digest(encode(mapping)))
    # 经典仓检查器同时核 CodeView、Portable PDB 头、age=1 及清零 ID 后的 SHA-256。
    return dict(path=asset(row, "pdb"), sha256=sha256(pdb), guid=debug["Guid"], stamp=debug["Stamp"], age=1)


def materials(folder, root, old, row, commit, url, *, first=False):
    name = row["packageId"]
    raw = read(root, old["main"]["path"], name)
    require(digest(raw) == old["main"]["sha256"], name + ".baseline")
    with ZipFile(BytesIO(raw)) as z:
        folder.mkdir()
        for path in ("LICENSE.md", "abp_nupkg.png"):
            (folder / path).write_bytes(z.read(path))
        if first:
            # 沿用同仓基线的许可与图标，说明仅取本次实际身份。
            source = url.removesuffix(".git") + "/tree/" + commit
            (folder / "README.md").write_text(
                f"# {name} {row['version']}\n\n安装 `dotnet add package {name} --version {row['version']}`。"
                f"\n\n[固定源码]({source}) · [许可](LICENSE.md)\n", encoding="utf-8")
            return
        original = z.read("README.md").decode()
    require(old["version"] in original and old["sourceCommit"] in original, name + ".readme")
    text = original.replace(old["version"], row["version"]).replace(old["sourceCommit"], commit)
    require(url.removesuffix(".git") + "/tree/" + commit in text, name + ".repository")
    (folder / "README.md").write_text(text, encoding="utf-8")


def package(cli, docs, roots, rows, old, name, hashes, tool, approved, *, first=False, debug_tool=None):
    row = rows[name]
    version, assembly = row["version"], row["assemblyName"]
    src = cli.work / CLASSIC
    project = src / row["project"]
    commit = docs["source"]["productionCommits"][CLASSIC]
    url = docs["policy"]["repositories"][CLASSIC]
    inputs = cli.work / "inputs" / name
    inputs.mkdir(parents=True)
    mapping = source_map(row, commit, hashes)
    save(inputs / "sources.json", mapping)
    materials(inputs / "files", roots["baseline"], old, row, commit, url, first=first)
    group = ET.fromstring("<Project><ItemGroup/></Project>")
    deps = dependencies(row)
    direct = deps.keys() & rows.keys()
    references = ET.parse(project).findall("ItemGroup/ProjectReference")
    require({"Du." + Path(p.get("Include").replace("\\", "/")).stem for p in references} == direct,
            name + ".projectReferences")
    for dep, value in deps.items():
        action = "Include" if dep in direct else "Update"
        ET.SubElement(group[0], "PackageReference", {action: dep, "Version": value})
    ET.ElementTree(group).write(inputs / "dependencies.targets", encoding="utf-8")
    props = dict(DirectoryBuildTargetsPath=cli.work / "release.targets", ReleaseInspector=tool,
                 ReleaseRoot=src, ReleaseInputs=inputs, PackageId=name, PackageVersion=version,
                 PackageProjectUrl=url.removesuffix(".git"), RepositoryUrl=url, RepositoryCommit=commit,
                 SourceRevisionId=commit, InformationalVersion=version + "+" + commit, Configuration="Release",
                 PackageReleaseNotes="安装方法、源码和许可见随包说明。", IncludeSourceRevisionInInformationalVersion="false")
    if debug_tool:
        props["ReleaseMainPdb"] = "true"
    args = [*COMMON, *(f"-p:{k}={v}" for k, v in props.items())]
    cli.restore(name + "-restore", project, args)
    assets = project.parent / "obj/project.assets.json"
    resolved = graph(cli, assets, rows, direct, approved)
    for dep, value in deps.items():
        require(dep + "/" + value.strip("[]") in resolved, name + ".restore." + dep)
    cli.run(name + "-build", "build", project, "--no-restore", *args)
    out = project.parent / "bin/Release" / TFM
    dll, pdb = (out / (assembly + ext) for ext in (".dll", ".pdb"))
    baseline = read_json(roots["baseline"] / "manifest.json")["inputs"]["binaries"][name]
    debug = inspect(cli, tool, name, row, dll, pdb, baseline, mapping, hashes, debug_tool=debug_tool)
    stage = cli.work / "stage" / name
    cli.run(name + "-pack", "pack", project, "--no-build", "--no-restore", "--output", stage, *args)
    identity = (inputs / "identity.txt").read_text().strip().split("|")
    require(identity == [assembly, row["rootNamespace"], name, version], name + ".identity")
    packages = []
    outputs = [("main", "nupkg", "feed", dll)]
    if debug_tool:
        require([p.name for p in stage.iterdir()] == [f"{name}.{version}.nupkg"], name + ".pack")
    else:
        outputs.append(("symbols", "snupkg", "symbols", pdb))
    for kind, ext, sub, binary in outputs:
        filename = f"{name}.{version}.{ext}"
        path = sub + "/" + filename
        data = read(stage, filename, name)
        with ZipFile(BytesIO(data)) as z:
            require(digest(z.read(asset(row, binary.suffix[1:]))) == sha256(binary), name + ".output")
            if debug_tool:
                require(digest(z.read(asset(row, "pdb"))) == debug["pdb"]["sha256"], name + ".pdb")
        require(_declarations(data, name, version, commit, url, [TFM]) == row["dependencies"],
                name + "." + kind + ".nuspec")
        (stage / filename).rename(cli.work / path)
        item = dict(packageId=name, version=version, kind=kind, path=path, bytes=len(data), sha256=digest(data),
                    sourceRole="build")
        if kind == "main":
            approved[filename] = item["sha256"]
            if debug_tool:
                item.update(targets=[debug], sourceCommit=commit, repository=url, signature="unsigned")
        else:
            item["pdb"] = debug
        packages.append(item)
    return packages, dict(identity=identity, assetsSha256=sha256(assets), graph=resolved, dllSha256=sha256(dll))


def build(inputs, pins, *, roots, work):
    """候选根与计划一对一。中断保留全部已产生的原件，复核用 verify。"""
    docs, rows = preflight(inputs, pins, roots)
    return _build(docs, rows, pins, roots, work)


def _build(docs, rows, pins, roots, work, *, main=False):
    evaluated = main and docs["topology"]["schemaVersion"] == MAIN_VERSION
    if evaluated:
        require(PACK_TOOLS <= docs["toolchain"]["tools"].keys(), "toolchain.pack")
        import release_pack as pack
        from release_mapping import _feed
        from verify_unified_consumer import controlled
    reserve(work, roots)
    try:
        plan = docs["plan"]
        feed = work / "feed"
        if not main:
            (work / "symbols").mkdir()
        feed.mkdir()
        (work / "evidence").mkdir()
        lock = _feed(roots["feed"], docs["source"]) if evaluated else copy_feed(work, roots, docs)
        if evaluated:
            require(not any(map(controlled, lock)), "feed.external.controlled")
        approved = dict(lock)
        reused = []
        for item in plan["reuse"]:
            if item["kind"] == "main":
                raw = read(roots["baseline"], item["path"], item["packageId"])
                require(digest(raw) == item["sha256"], item["packageId"] + ".reuse")
                filename = Path(item["path"]).name
                (feed / filename).write_bytes(raw)
                approved[filename] = item["sha256"]
            reused.append(dict(sourceRole="reuse", **{k: item[k] for k in
                                                      ("packageId", "version", "kind", "path", "bytes", "sha256")}))
        names = [i["packageId"] for i in plan["upload"] if i["kind"] == "main"]
        paths = [*SHARED, *(str(Path(rows[n]["project"]).parent) for n in names)]
        if "src/Abp" not in paths:
            paths.append("src/Abp/BaseBuild.props")
        src = work / CLASSIC
        if evaluated:
            baseline = read_json(roots["baseline"] / "manifest.json")["inputs"]
            hashes = pack.sources(roots, docs, baseline, src, names, rows)
            (work / "release_pack.targets").write_bytes(read(roots["source"], "eng/release_pack.targets", "targets"))
        else:
            hashes = export(roots["source"] / CLASSIC, docs["source"]["productionCommits"][CLASSIC], paths, src)
        sdk = docs["toolchain"]["dotnet"]
        require(read_json(src / "global.json")["sdk"] == dict(version=sdk, rollForward="disable", allowPrerelease=False),
                "source.sdk")
        external = (roots["feed"] if evaluated else work) / "external"
        cli = Dotnet(work, sdk, dict(external=external, feed=feed))
        (work / "release.targets").write_bytes(read(roots["source"], "eng/release.targets", "targets"))
        tool = inspector(cli, roots["source"], (src / INSPECTOR).read_bytes())
        debug_tool = inspector(cli, roots["source"], read(roots["source"], "eng/r4-inspection/Program.cs", "debug"),
                               debug=True) if main else None
        previous = {row["packageId"]: row for row in docs["baseline"]["packages"]}
        packages, builds = [], {}
        for name in names:
            if evaluated:
                item, builds[name] = pack.package(cli, docs, roots, rows, previous[name], name, hashes,
                                                   tool, debug_tool, approved, baseline)
                packages.append(item)
                continue
            first = name in docs.get("topology", {}).get("firstRelease", ())
            old = previous[docs["policy"]["product"] if first else name]
            pair, builds[name] = package(cli, docs, roots, rows, old, name, hashes, tool, approved, first=first,
                                         debug_tool=debug_tool)
            packages.extend(pair)
        version = MAIN_VERSION if main else API_VERSION
        evidence = dict(schemaVersion=version, bindings=pins, files=hashes, commands=cli.commands, builds=builds)
        proof = save(work / "evidence/build.json", evidence)
        candidate = dict(schemaVersion=version, planSha256=pins["plan"], batchId="local-" + pins["plan"],
                         packages=packages + reused, evidence=proof)
        pin = save(work / "candidate.json", candidate)
        return report(pins, candidate=candidate, candidateSha256=pin)
    except (OSError, KeyError, BadZipFile, ET.ParseError) as error:
        raise Blocked("制备输入或产物不完整，保留本次工作目录") from error
