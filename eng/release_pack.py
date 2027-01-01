"""已验工程换版的隔离制备。依赖取计划，材料和二进制契约取各包自己的历史依据。"""

from io import BytesIO
from pathlib import Path
import posixpath
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import release_prepare as prepare
from release_local import CLASSIC, COMMON, dependencies, save
from release_mapping import _declarations, digest, read, relative, require
from verify import read_json, sha256


def sources(roots, docs, baseline, dest, names, rows):
    """仅导出登记过的生产输入，检查共享构建规则和跨工程链接的源码。"""
    files = dict(baseline["files"][CLASSIC])
    files["nupkg/unified-extensions.props"] = baseline["extensionTargets"]["original"]
    for name in names:
        row = rows[name]
        require(row["repository"] == CLASSIC and len(row["frameworks"]) == 1
                and row["project"] in files, name + ".build.project")
    hashes = prepare.export(roots["source"] / CLASSIC, docs["source"]["productionCommits"][CLASSIC],
                            [relative(path, "build.file") for path in files], dest)
    require(hashes == files, "build.export")
    return hashes


def source_map(row, commit, hashes, project):
    mapping = prepare.source_map(row, commit, hashes)
    for node in project.findall("ItemGroup/Compile"):
        if not node.get("Link"):
            continue
        name = posixpath.normpath(posixpath.join(posixpath.dirname(row["project"]), node.get("Include", "")))
        require(name in hashes and name.endswith(".cs"), row["packageId"] + ".linkedSource")
        mapping["documents"]["/_/" + name] = f"https://raw.githubusercontent.com/dusdong/{CLASSIC}/{commit}/{quote(name)}"
    return mapping


def _materials(raw, row, old, expected):
    name = row["packageId"]
    require(digest(raw) == old["main"]["sha256"], name + ".baseline")
    with ZipFile(BytesIO(raw)) as package:
        meta = ET.fromstring(package.read(name + ".nuspec")).find("{*}metadata")
        files = {relative(k, "materials"): package.read(k) for k in expected}
        require(all(digest(data) == expected[k] for k, data in files.items()), name + ".materials")
        text = files["README.md"].decode()
        for prefix in (f"# {name} ", f"dotnet add package {name} --version "):
            require(prefix + old["version"] in text, name + ".readme")
            text = text.replace(prefix + old["version"], prefix + row["version"])
        require(old["sourceCommit"] in text and files["LICENSE.md"], name + ".license")
        files["README.md"] = text.encode()
        return files, meta


def check_archive(raw, row, commit, url, files, meta, targets):
    """核实主包内的所有交付文件。MIT 表达式和文件型许可分别保持原契约。"""
    name = row["packageId"]
    require(_declarations(raw, name, row["version"], commit, url, row["frameworks"]) == row["dependencies"],
            name + ".dependencies")
    pairs = {(tfm, row["assemblyName"]) for tfm in row["frameworks"]}
    require(targets and len(targets) == len(pairs)
            and {(t["tfm"], t["assembly"]["name"]) for t in targets} == pairs, name + ".targets")
    with ZipFile(BytesIO(raw)) as archive:
        names = archive.namelist()
        members = {target[k]["path"]: target[k] for target in targets for k in ("dll", "pdb")}
        require(all(t[k]["path"] == f"lib/{t['tfm']}/{row['assemblyName']}.{k}"
                    for t in targets for k in ("dll", "pdb")), name + ".targets")
        require(len({n.casefold() for n in names}) == len(names) and archive.testzip() is None
                and all("\\" not in n and ":" not in n and not set(n.split("/")) & {"", ".", ".."} for n in names)
                and ".signature.p7s" not in {n.casefold() for n in names}
                and {n for n in names if n.lower().endswith((".dll", ".pdb", ".snupkg"))} == members.keys(),
                name + ".payload")
        for path, member in members.items():
            data = archive.read(path)
            require(len(data) == member["bytes"] and digest(data) == member["sha256"], name + ".binary")
        actual = ET.fromstring(archive.read(name + ".nuspec")).find("{*}metadata")
        for key in ("license", "authors", "copyright", "icon", "readme", "projectUrl"):
            def values(node):
                return [(x.text, x.attrib) for x in node.findall("{*}" + key)]
            require(values(actual) == values(meta), name + "." + key)
        require(actual.findtext("{*}projectUrl") == url.removesuffix(".git")
                and actual.findtext("{*}readme") == "README.md" and actual.findtext("{*}authors")
                and all(archive.read(k) == content for k, content in files.items()), name + ".materials")


def _restore(cli, assets, row, rows, approved, original):
    """逐项对照已验还原闭包，仅精确内部版本来自当前目标表。"""
    name = row["packageId"]
    data = read_json(assets)
    restore = data["project"]["restore"]
    tfm, = row["frameworks"]
    require(set(data["targets"]) == {tfm} and list(map(Path, data["packageFolders"])) == [cli.cache]
            and restore["packagesPath"] == str(cli.cache) and not restore.get("fallbackFolders")
            and set(restore["sources"]) == set(map(str, cli.sources.values()))
            and restore["configFilePaths"] == [str(cli.config)]
            and not restore["frameworks"][tfm].get("projectReferences"), name + ".restore.sources")
    expected = {dep: rows[dep]["version"] if dep in rows else version for dep, version in original.items()}
    target = data["targets"][tfm]
    require({dep + "/" + v for dep, v in expected.items()} == target.keys() == data["libraries"].keys(),
            name + ".restore.graph")
    refs = data["project"]["frameworks"][tfm]["dependencies"]
    for dep, value in dependencies(row).items():
        pin = value.strip("[]")
        bounds = f"[{pin}, {pin}]" if dep in rows else f"[{pin}, )"
        require(expected.get(dep) == pin and dep in refs and refs[dep]["target"] == "Package"
                and refs[dep]["version"] == bounds, name + ".restore." + dep)
    result = {}
    for key, node in target.items():
        dep, version = key.split("/")
        controlled = dep in rows
        group = "feed" if controlled else "external"
        filename = f"{dep}.{version}.nupkg"
        origin = filename if controlled else filename.lower()
        folder = cli.cache / key.lower()
        metadata = read_json(folder / ".nupkg.metadata")
        pin = sha256(folder / filename.lower())
        require(node["type"] == "package" and metadata["source"] == str(cli.sources[group])
                and metadata["contentHash"] == data["libraries"][key]["sha512"]
                and pin == approved.get(origin) == sha256(cli.sources[group] / origin), name + ".cache." + dep)
        if controlled:
            dependency = rows[dep]
            asset = f"lib/{dependency['frameworks'][0]}/{dependency['assemblyName']}.dll"
            edges = {k: v for k, v in node.get("dependencies", {}).items() if k in rows}
            require(edges == {k: v for k, v in dependencies(dependency).items() if k in rows},
                    name + ".edges." + dep)
            with ZipFile(folder / filename.lower()) as archive:
                require(asset in node["compile"] and asset in node["runtime"]
                        and sha256(folder / asset) == digest(archive.read(asset)), name + ".asset." + dep)
        result[key] = dict(sha256=pin, source=group, dependencies=node.get("dependencies", {}))
    return result


def _references(inputs, row, rows):
    group = ET.fromstring("<Project><ItemGroup/></Project>")
    # 从切换到实包后的已核图建立精确边，统一源码入口仍使用原工程。
    for dep, value in dependencies(row).items():
        if dep in rows:
            ET.SubElement(group[0], "PackageReference", Remove=dep + ";" + dep.removeprefix("Du."))
            ET.SubElement(group[0], "PackageReference", Include=dep, Version=value)
        else:
            ET.SubElement(group[0], "PackageReference", Update=dep, Version=value)
    ET.ElementTree(group).write(inputs / "dependencies.targets", encoding="utf-8")


def _preview(row, old):
    dep, version = "OpenTelemetry.Instrumentation.Hangfire", "1.22.0-beta.1"
    if (row["packageId"] == old["packageId"] == "Du.Abp.OpenTelemetry"
            and dependencies(row).get(dep) == dependencies(old).get(dep) == version):
        return (f"{dep} [{version}, )",)
    return ()


def package(cli, docs, roots, rows, old, name, hashes, tool, debug_tool, approved, baseline):
    row = rows[name]
    tfm, = row["frameworks"]
    version, assembly = row["version"], row["assemblyName"]
    src = cli.work / row["repository"]
    project = src / row["project"]
    commit = docs["source"]["productionCommits"][row["repository"]]
    url = docs["policy"]["repositories"][row["repository"]]
    require(old["sourceCommit"] == commit and old["version"] != version, name + ".production")
    inputs = cli.work / "inputs" / name
    (inputs / "previous").mkdir(parents=True)
    mapping = source_map(row, commit, hashes, ET.parse(project))
    save(inputs / "sources.json", mapping)
    raw = read(roots["baseline"], old["main"]["path"], name)
    files, meta = _materials(raw, row, old, baseline["materials"][name])
    for path, content in files.items():
        output = inputs / "files" / path
        output.parent.mkdir(exist_ok=True, parents=True)
        output.write_bytes(content)
    with ZipFile(BytesIO(raw)) as archive:
        (inputs / "previous" / (assembly + ".dll")).write_bytes(archive.read(f"lib/{tfm}/{assembly}.dll"))
    _references(inputs, row, rows)
    binaries = baseline["binaries"][name]
    props = dict(DirectoryBuildTargetsPath=cli.work / "release_pack.targets", ReleaseInspector=tool,
                 ReleaseRoot=src, ReleaseInputs=inputs, PackageId=name, PackageVersion=version,
                 PackageProjectUrl=url.removesuffix(".git"), RepositoryUrl=url, RepositoryCommit=commit,
                 RepositoryType="git",
                 SourceRevisionId=commit, InformationalVersion=version + "+" + commit, Configuration="Release",
                 Authors=meta.findtext("{*}authors"), AssemblyVersion=binaries["assembly"]["version"],
                 PackageReleaseNotes="安装方法、源码和许可见随包说明。", IncludeSourceRevisionInInformationalVersion="false",
                 ReleaseMainPdb="true", ReleaseVersion=version, ReleaseAssembly=assembly, ReleasePackage=name,
                 DuUnified="true", DuUnifiedPack="true", DuUnifiedMapperLine="Mit14")
    for field in ("copyright", "description", "icon"):
        if value := meta.findtext("{*}" + field):
            props["PackageIcon" if field == "icon" else field.capitalize()] = value
    license_node = meta.find("{*}license")
    props.update(PackageLicenseFile="", PackageLicenseExpression="")
    props["PackageLicenseFile" if license_node.get("type") == "file" else "PackageLicenseExpression"] = license_node.text
    # 现有工程约定的统一编译开关。包的实际精确引用由逐包目标表确定。
    versions = {p["packageId"]: p["version"] for p in docs["versions"]["packages"]}
    for key, dep in (("Framework", "Du.Abp"), ("Engine", "Du.AutoMapper"),
                     ("Collection", "Du.AutoMapper.Collection"), ("Extension", "Du.Abp.Extension")):
        if dep in versions:
            props["DuUnified" + key + "Version"] = versions[dep]
    if "AspectInjector" in dependencies(row):
        props["ReleaseWoven"] = "true"
    args = [*COMMON, *(f"-p:{k}={v}" for k, v in props.items())]
    cli.restore(name + "-restore", project, args)
    assets = project.parent / "obj/project.assets.json"
    resolved = _restore(cli, assets, row, rows, approved, baseline["graphs"][name])
    cli.run(name + "-build", "build", project, "--no-restore", *args)
    out = project.parent / "bin/Release" / tfm
    dll, pdb = (out / (assembly + ext) for ext in (".dll", ".pdb"))
    require((inputs / "api.txt").read_text().strip() == tfm + "|" + dll.name, name + ".api")
    target = prepare.inspect(cli, tool, name, row, dll, pdb, binaries, mapping, hashes, tfm=tfm, debug_tool=debug_tool)
    stage = cli.work / "stage" / name
    previews = _preview(row, old)
    cli.run(name + "-pack", "pack", project, "--no-build", "--no-restore", "--output", stage, *args,
            pinned_preview=previews)
    identity = (inputs / "identity.txt").read_text().strip().split("|")
    require(identity == [assembly, row["rootNamespace"], name, version], name + ".identity")
    filename = f"{name}.{version}.nupkg"
    require([p.name for p in stage.iterdir()] == [filename], name + ".pack")
    data = read(stage, filename, name)
    check_archive(data, row, commit, url, files, meta, [target])
    path = "feed/" + filename
    (stage / filename).rename(cli.work / path)
    approved[filename] = digest(data)
    item = dict(packageId=name, version=version, kind="main", path=path, bytes=len(data), sha256=digest(data),
                sourceRole="build", targets=[target], sourceCommit=commit, repository=url, signature="unsigned")
    return item, dict(identity=identity, assetsSha256=sha256(assets), graph=resolved, dllSha256=sha256(dll),
                      api="strict", materials={k: digest(data) for k, data in files.items()})
