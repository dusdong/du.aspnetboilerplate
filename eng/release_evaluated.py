"""用独立登记的 MSBuild 求值、已验签后主包和还原证据复核同一生产输入的换版。"""

from io import BytesIO
from pathlib import PurePosixPath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import release_mapping as mapping
from release_contract import encode
from release_mapping import NUMBER, SHA, _declarations, _json, digest, fields, match, read, require


def registration(topology, names):
    fields(topology, "schemaVersion firstRelease changes probes projects productionReleases checksumsSha256",
           "topology")
    # 这个投影只处理工程输入、声明结构与外部锁不变的已发行组合。
    require(topology["firstRelease"] == [] and topology["changes"] == [], "topology.changes")
    require(isinstance(topology["projects"], dict) and topology["projects"].keys() == names, "topology.projects")
    require(topology["probes"] == dict.fromkeys(names, "consumer"), "topology.probes")
    match(topology["checksumsSha256"], SHA, "topology.checksumsSha256")
    for name, entry in topology["projects"].items():
        fields(entry, "repository project assemblyName rootNamespace frameworks releaseLine evaluationSha256", name)
        match(entry["releaseLine"], rf"{NUMBER}\.{NUMBER}", name + ".releaseLine")
        match(entry["evaluationSha256"], SHA, name + ".evaluationSha256")
    return set()


def check_identity(row, entry):
    name = row["packageId"]
    for key in ("repository", "project", "assemblyName", "rootNamespace", "frameworks"):
        require(row[key] == entry[key], name + "." + key)
    require(row["version"].startswith(entry["releaseLine"] + "."), name + ".releaseLine")


def _pinned(root, path, pin):
    raw = read(root, path, path)
    require(digest(raw) == match(pin, SHA, path), path + ".sha256")
    return raw


def _checksums(raw):
    items = {}
    for line in raw.decode().splitlines():
        checksum, separator, filename = line.partition("  ")
        require(separator and filename not in items, "checksums")
        items[filename] = match(checksum, SHA, "checksums")
    return items


def _members(raw, signed, name):
    with ZipFile(BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(set(n.casefold() for n in names)) == len(names)
                and (".signature.p7s" in names) == signed, name + ".signature")
        return {n: digest(archive.read(n)) for n in names if n != ".signature.p7s"}


def _pruned(prune, name, version):
    # 只解释还原记录中明确列出的含上界裁剪范围。
    limit = re.fullmatch(r"\(,(\d+\.\d+\.\d+)\]", prune.get(name, ""))
    return (limit and re.fullmatch(r"\d+\.\d+\.\d+", version)
            and tuple(map(int, version.split("."))) <= tuple(map(int, limit[1].split("."))))


def _references(items, old, graph, prune, name):
    require(items["ProjectReference"] == [], name + ".projectReferences")
    refs = {}
    for package in items["PackageReference"]:
        dep, version = package["Identity"], package["Version"]
        require(dep not in refs, name + ".duplicate." + dep)
        refs[dep] = version
        if dep in old["dependencies"]:
            require(version == old["dependencies"][dep] and not package.get("PrivateAssets")
                    and not package.get("ExcludeAssets") and not package.get("IncludeAssets"),
                    name + ".evaluation." + dep)
        elif package.get("PrivateAssets", "").lower() == "all":
            # 已签复用件的构建工具不作为新批依赖，也不授予该件重制资格。
            require(not dep.lower().startswith("du.") and (old["reused"] or graph.get(dep) == version),
                    name + ".private." + dep)
        else:
            require(not dep.lower().startswith("du.") and _pruned(prune, dep, version), name + ".external." + dep)
    for dep, expected in old["dependencies"].items():
        require(refs.get(dep) == expected and (old["reused"] or graph.get(dep) == expected.strip("[]")),
                name + ".references." + dep)


def _project(roots, entry, source, name, old, graph, prune, files):
    repo, project = entry["repository"], entry["project"]
    commit = source["productionCommits"][repo]
    require(commit == old["baseCommit"], name + ".productionCommit")
    root = roots["source"] / repo
    project_raw = mapping._git(root, "cat-file", "blob", commit + ":" + project, raw=True)
    if not old["reused"]:
        require(digest(project_raw) == files[repo][project], name + ".projectSha256")
    xml = ET.fromstring(project_raw)
    props = xml.findall("PropertyGroup/")
    assembly, namespace = entry["assemblyName"], entry["rootNamespace"]
    stem = PurePosixPath(project).stem
    for key, expected in (("AssemblyName", assembly), ("RootNamespace", namespace)):
        nodes = [p for p in props if p.tag == key]
        require((not nodes and expected == stem) or (nodes and all(node.text == expected for node in nodes)),
                name + "." + key)
    ids = [p.text for p in props if p.tag == "PackageId"]
    require(ids and all(p in (name, name.removeprefix("Du.")) for p in ids), name + ".packageId")
    evaluation = _json(_pinned(roots["baseline"], "evaluated/" + name + ".json",
                               entry["evaluationSha256"]), name + ".evaluation")
    actual = evaluation["Properties"]
    frameworks = (actual["TargetFramework"] or actual["TargetFrameworks"]).split(";")
    require(len(frameworks) == 1 and frameworks == entry["frameworks"]
            and [p.text for p in props if p.tag in ("TargetFramework", "TargetFrameworks")] == frameworks,
            name + ".frameworks")
    expected = dict(MSBuildProjectName=stem, PackageId=name, AssemblyName=assembly, RootNamespace=namespace,
                    PackageVersion=old["version"], RepositoryCommit=commit, RepositoryUrl=old["repository"])
    require(all(actual[k] == v for k, v in expected.items()), name + ".evaluation")
    _references(evaluation["Items"], old, graph, prune, name)
    # 提交固定整个源码树，包括工程目录之外的共享源文件和导入的构建规则。
    inputs = dict(commit=commit, project=project, evaluation=entry["evaluationSha256"], lock=source["lockSha256"])
    return dict(packageId=name, repository=repo, project=project, assemblyName=assembly, rootNamespace=namespace,
                frameworks=frameworks, inputSha256=digest(encode(inputs)))


def _archive(root, name, old, mapped, receipt, checksums, resolved, prune):
    version, tfm = old["version"], mapped["frameworks"][0]
    filename = f"{name}.{version}.nupkg"
    path = "feed/" + filename
    item = old["nupkg"]
    require(item["path"] == path and checksums[filename] == receipt["sha256"]
            and receipt["version"] == version, name + ".archive")
    original = _pinned(root, "original/" + path, item["sha256"])
    raw = _pinned(root, path, receipt["sha256"])
    members = _members(raw, True, name)
    require(len(original) == item["bytes"] and (original == raw if old["reused"] else
            _members(original, False, name) == members), name + ".members")
    dll = f"lib/{tfm}/{mapped['assemblyName']}.dll"
    require(receipt["asset"] == old["dll"]["path"] == dll
            and receipt["dllSha256"] == old["dll"]["sha256"] == members[dll], name + ".dll")
    declarations = _declarations(raw, name, version, old["baseCommit"], old["repository"], [tfm])
    require({d["id"]: d["range"] for d in declarations} == old["dependencies"]
            and all(d["include"] == "" and d["exclude"] == "Build,Analyzers" for d in declarations),
            name + ".dependencies")
    require(dll in resolved["runtime"] and dll in resolved["compile"], name + ".restore.dll")
    actual = resolved.get("dependencies", {})
    require(actual.keys() <= old["dependencies"].keys(), name + ".restore")
    for dep, value in old["dependencies"].items():
        require(actual.get(dep) == value or (dep not in actual and not dep.lower().startswith("du.")
                                            and _pruned(prune, dep, value)), name + ".restore." + dep)
    return dict(version=version, sourceCommit=old["baseCommit"], dependencies=declarations,
                delivery="independent", main=dict(path=path, bytes=len(raw), sha256=digest(raw)))


def _accepted(folder, manifest, pin, policy, source):
    # 原报告含耗时小数，只从独立固定的字节读取。新登记仍用严格的整数 JSON。
    report = _json(_pinned(folder, "acceptance.json", policy["acceptanceSha256"]),
                   "acceptance", allow_duration=True)
    inputs, packages = manifest["inputs"], manifest["packages"]
    require(inputs["releaseCommit"] == source["releaseCommit"] and report["sdk"] == inputs["sdk"]
            and report["scope"] == "public" and report["packages"].keys() == packages.keys()
            and report["inputs"]["lock"] == source["lockSha256"], "baseline.acceptance")
    if "revision" in inputs:
        revision = inputs["revision"]
        parent_pin = revision["parentManifestSha256"]
        parent = _json(_pinned(folder, "parent.json", parent_pin), "baseline.parent")
        require(revision["releaseCommit"] == inputs["releaseCommit"]
                and report["inputs"]["baseline"] == parent_pin and report["inputs"]["revision"] == pin
                and revision["lockSha256"] == source["lockSha256"]
                and parent["packages"].keys() == packages.keys()
                and {n for n in packages if parent["packages"][n] != packages[n]} == {revision["package"]},
                "baseline.revision")
    else:
        require(report["inputs"]["baseline"] == pin and not report["inputs"].get("revision"), "baseline.acceptance")
    assets = _json(_pinned(folder, "assets.json", report["artifacts"]["probe/obj/project.assets.json"]), "assets")
    require(len(assets["targets"]) == 1, "baseline.assets")
    framework, resolved = next(iter(assets["targets"].items()))
    require(report["graph"].keys() == resolved.keys(), "baseline.restore")
    prune = assets["project"]["frameworks"][framework].get("packagesToPrune", {})
    for key, row in report["graph"].items():
        name, separator, version = key.partition("/")
        require(separator and name and version and "/" not in version, "baseline.restore.package")
        filename = f"{name}.{version}.nupkg".lower()
        require(row["source"] == "https://api.nuget.org/v3/index.json"
                and (name not in packages or packages[name]["version"] == version), name + ".restore.source")
        expected = (report["packages"][name]["sha256"] if name in packages else
                    inputs["external"].get(filename, report["inputs"]["drivers"].get(filename)))
        require(expected and row["sha256"] == expected and row["dependencies"] == resolved[key].get("dependencies", {}),
                name + ".restore")
    return report, resolved, prune


def project_tables(roots, source, policy, topology, manifest, baseline, versions, projects, targets):
    folder = roots["baseline"]
    data = manifest["inputs"]
    checksums = _checksums(_pinned(folder, "checksums.txt", topology["checksumsSha256"]))
    report, resolved, prune = _accepted(folder, manifest, baseline["manifestSha256"], policy, source)
    for name in sorted(projects):
        repo, project = projects[name]
        entry = topology["projects"][name]
        old = manifest["packages"][name]
        require((repo, project) == (entry["repository"], entry["project"])
                and policy["repositories"][repo] == old["repository"], name + ".project")
        graph = data["graphs"].get(name, {})
        require(type(old["reused"]) is bool, name + ".reuse")
        if old["reused"]:
            require(old["version"] == targets[name], name + ".reuse")
        else:
            require(data["base"][repo] == old["baseCommit"] and name in data["graphs"], name + ".baseline")
        for dep, version in graph.items():
            require((manifest["packages"][dep]["version"] == version if dep in targets
                     else f"{dep}.{version}.nupkg".lower() in data["external"]), name + ".lock." + dep)
        mapped = _project(roots, entry, source, name, old, graph, prune, data["files"])
        previous = mapped | _archive(folder, name, old, mapped, report["packages"][name], checksums,
                                     resolved[name + "/" + old["version"]], prune)
        baseline["packages"].append(previous | dict(acceptanceSha256=policy["acceptanceSha256"]))
        deps = [d | {"range": "[" + targets[d["id"]] + "]"} if d["id"] in targets else d
                for d in previous["dependencies"]]
        current = mapped | dict(version=targets[name], dependencies=deps)
        check_identity(current, entry)
        versions["packages"].append(current)
    count = sum(d["id"] in targets for p in baseline["packages"] for d in p["dependencies"])
    require(report["controlledEdges"] == count, "baseline.controlledEdges")
    return baseline, versions
