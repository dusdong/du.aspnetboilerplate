"""从基线原件与目标工程分别复算依赖。第二版隔离主符和第三版主包共用选件算法。"""

import posixpath
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

import release_contract as contract
import release_mapping as mapping
import release_selection as selection
from release_contract import API_VERSION, Blocked, encode
from release_mapping import COMMIT, ID, SHA, VERSION, digest, fields, match, read, relative, require, valid


VERSION_2 = 2
MAIN_VERSION = 3
ROLES = selection.ROLES | {"topology"}
TOOLS = mapping.TOOLS | {"eng/release_topology.py"}
# 可执行行为限定在受审的工具中。登记只能引用既有探针，不接受可执行内容或替代程序集。
PROBE_TARGETS = {
    "uow": ("Abp", "Abp"),
    "log4net": ("Abp.Castle.Log4Net", "Abp"),
    "signalr": ("Abp.AspNetCore.SignalR", "Abp"),
    "dbcontext-matcher": ("Abp.EntityFramework.Common", "Abp.EntityFramework"),
}


def checked_inputs(inputs, pins, *, required, optional=(), main=False):
    """旧拓扑仍走第二版。第三版可显式选择已发组合的实际求值登记。"""
    valid(isinstance(inputs, dict) and isinstance(pins, dict), "inputs")
    versions = {"topology": VERSION_2, "plan": VERSION_2}
    if main:
        versions.update(dict.fromkeys(("plan", "candidate", "evidence", "manifest"), MAIN_VERSION))
    special = versions.keys() & (required | set(optional))
    docs = contract.checked_inputs({k: v for k, v in inputs.items() if k not in special},
                                  {k: v for k, v in pins.items() if k not in special},
                                  required=required - special, optional=set(optional) - special)
    for role in special:
        if role not in required and role not in inputs and role not in pins:
            continue
        require(role in inputs and role in pins, role)
        raw = inputs[role]
        valid(isinstance(raw, bytes), role)
        require(digest(raw) == match(pins[role], SHA, role), role)
        doc = mapping._json(raw, role)
        allowed = (VERSION_2, MAIN_VERSION) if main and role == "topology" else (versions[role],)
        valid(type(doc.get("schemaVersion")) is int and doc["schemaVersion"] in allowed, role + ".schemaVersion")
        docs[role] = doc
    if main:
        for role, doc in docs.items():
            valid(encode(doc) == inputs[role], role + ".encoding")
    return docs


def _registration(topology, names, *, main=False):
    if main and topology.get("schemaVersion") == MAIN_VERSION:
        import release_evaluated as evaluated
        return evaluated.registration(topology, names)
    fields(topology, "schemaVersion firstRelease changes probes", "topology")
    valid(type(topology["schemaVersion"]) is int and topology["schemaVersion"] == VERSION_2, "topology.version")
    first = topology["firstRelease"]
    valid(isinstance(first, list), "topology.firstRelease")
    added = selection._names(first, "topology.firstRelease") if first else set()
    require(added < names, "topology.firstRelease")
    probes = topology["probes"]
    valid(isinstance(probes, dict), "topology.probes")
    require(probes.keys() == names and all(isinstance(p, str) and p in PROBE_TARGETS for p in probes.values()),
            "topology.probes")
    valid(isinstance(topology["changes"], list), "topology.changes")
    return added


def _references(xml, repo, project, projects):
    """仅解释制备支持的静态引用和经典仓已知的候选开关。未能解释即停止。"""
    identity = {"PackageId", "AssemblyName", "RootNamespace", "TargetFramework"}
    for group in xml.findall("PropertyGroup"):
        require(not group.attrib or not identity.intersection(node.tag for node in group), project + ".identity")
    require(not xml.findall(".//TargetFrameworks"), project + ".frameworks")
    references = set()
    groups = xml.findall("ItemGroup")
    direct = [ref for group in groups for ref in group.findall("ProjectReference")]
    require(direct == xml.findall(".//ProjectReference"), project + ".projectReferences")
    for group in groups:
        for ref in group.findall("ProjectReference"):
            require(group.attrib in ({}, {"Condition": "'$(DuR3CandidatePack)' != 'true'"})
                    and ref.attrib.keys() == {"Include"} and not len(ref), project + ".projectReference")
            path = ref.get("Include").replace("\\", "/")
            location = posixpath.normpath(posixpath.join(posixpath.dirname(project), path))
            target = projects.get((repo, location))
            require(target is not None and target not in references, project + ".projectReference")
            references.add(target)
    return references


def _external(xml, project):
    entries = {}
    for group in xml.findall("ItemGroup"):
        for node in group.findall("PackageReference"):
            package = match(node.get("Include"), ID, project + ".packageReference")
            require(not package.lower().startswith("du.") and package not in entries, project + ".packageReference")
            entries[package] = (group.attrib, ET.canonicalize(ET.tostring(node), strip_text=True))
    require(len(entries) == len(xml.findall(".//PackageReference")), project + ".packageReference")
    return entries


def _declarations(xml, repo, project, projects, targets, previous, old_xml):
    refs = _references(xml, repo, project, projects)
    tfm = xml.findtext("PropertyGroup/TargetFramework")
    external = _external(xml, project)
    # 普通候选仍沿用已验的外部声明及锁，首次映射不得猜测新的外部包及版本。
    if previous is not None:
        old_refs = _references(old_xml, repo, project, projects)
        require(old_refs == {edge["id"] for edge in previous["dependencies"] if edge["id"] in targets},
                project + ".baselineReferences")
        require(external == _external(old_xml, project), project + ".external")
    else:
        require(not external, project + ".external")
    result = [edge for edge in previous["dependencies"] if edge["id"] not in targets] if previous else []
    require(all(edge["id"] in external for edge in result), project + ".external")
    result.extend(dict(tfm=tfm, id=name, range="[" + targets[name] + "]", include="", exclude="Build,Analyzers")
                  for name in refs)
    return sorted(result, key=lambda edge: (edge["tfm"], edge["id"].lower()))


def _prior_main(folder, old, name, mapped, url, target):
    """从已独立登记的新格式基线引用原冻结行。核验收依据的适用性仍由登记方负责。"""
    fields(old, "delivery frozenSha256 baseCommit repository version dependencies nupkg", name + ".baseline")
    pin = match(old["frozenSha256"], SHA, name + ".frozenSha256")
    raw = read(folder, "frozen/" + pin + ".json", name + ".frozen")
    require(digest(raw) == pin, name + ".frozenSha256")
    frozen = mapping._json(raw, name + ".frozen")
    require(frozen["schemaVersion"] == MAIN_VERSION and frozen["target"] == target, name + ".frozen")
    items = [p for p in frozen["packages"] if p["packageId"] == name]
    require(len(items) == 1, name + ".frozen.package")
    item = items[0]
    previous = mapping._archives(folder, old, name, mapped, url, main_only=True)
    approved = [p for p in frozen["versions"]["packages"] if p["packageId"] == name]
    require(approved == [mapped | dict(version=previous["version"], dependencies=previous["dependencies"])],
            name + ".frozen.project")
    require(item["signature"] == "unsigned" and item["sourceRole"] == "build" and item["kind"] == "main"
            and item["repository"] == url and item["sourceCommit"] == previous["sourceCommit"]
            and item["version"] == previous["version"] and item["dependencies"] == previous["dependencies"]
            and all(item[k] == v for k, v in previous["main"].items()), name + ".frozen.binding")
    return previous | dict(delivery="in-package", frozenSha256=pin)


def project_tables(*, roots, source, policy, baseline_id, manifest_sha256, projects, targets, topology, main=False):
    """给定独立核准范围，复读项目、锁、两种归档和来源，形成待登记投影。"""
    mapping.checked_roots(roots)
    root = roots["source"]
    names = selection._names(policy["packageIds"], "policy.packageIds")
    first = _registration(topology, names, main=main)
    mapping.check_sources(root, source, policy["repositories"], production_releases=topology.get("productionReleases"))
    lock = mapping._feed(roots["feed"], source)
    raw = read(roots["baseline"], "manifest.json", "baseline.manifest")
    require(digest(raw) == match(manifest_sha256, SHA, "baseline.manifestSha256"), "baseline.manifestSha256")
    manifest = mapping._json(raw, "baseline.manifest")
    modern = main and manifest.get("schemaVersion") == MAIN_VERSION
    fields(manifest, "schemaVersion inputs packages" if modern else "inputs packages", "baseline.manifest")
    if missing := sorted(names - targets.keys()):
        raise Blocked("plan 缺少目标版本 " + "、".join(missing))
    require(projects.keys() == targets.keys() == names, "versions.packages")
    require(isinstance(manifest["packages"], dict) and manifest["packages"].keys() == names - first,
            "baseline.packages")
    paths = {}
    for name, (repo, project) in projects.items():
        match(repo, ID, "repository")
        relative(project, name + ".project")
        match(targets[name], VERSION, "version")
        path = PurePosixPath(project)
        require(repo in policy["repositories"] and path.suffix == ".csproj" and len(path.parts) > 1
                and (repo, project) not in paths, name + ".project")
        paths[repo, project] = name
    require({r for r, _ in paths} == policy["repositories"].keys(), "policy.repositories")
    baseline = dict(schemaVersion=API_VERSION, baselineId=baseline_id, manifestSha256=manifest_sha256, packages=[])
    versions = dict(schemaVersion=API_VERSION, packages=[])
    try:
        original = manifest["inputs"]
        if modern:
            fields(original, "files binaries external", "baseline.inputs")
        require(original["external"] == lock, "baseline.external")
        if topology["schemaVersion"] == MAIN_VERSION:
            import release_evaluated as evaluated
            return evaluated.project_tables(roots, source, policy, topology, manifest, baseline, versions,
                                            projects, targets)
        for name in sorted(projects):
            repo, project = projects[name]
            folder = root / repo
            commit = source["productionCommits"][repo]
            shared = [relative(p, "inputs.files") for p in original["files"][repo] if not p.startswith("src/")]
            mapped = dict(packageId=name, repository=repo)
            previous = old_xml = None
            if name not in first:
                old = manifest["packages"][name]
                base = match(old["baseCommit"], COMMIT, "baseline.sourceCommit")
                if modern:
                    require(old["delivery"] in ("independent", "in-package"), name + ".delivery")
                    if old["delivery"] == "independent":
                        fields(old, "delivery baseCommit repository version dependencies nupkg snupkg", name + ".baseline")
                else:
                    require(original["base"][repo] == base, name + ".sourceCommit")
                before = mapping._project(folder, base, project, name, shared, source["lockSha256"])
                old_xml = ET.fromstring(mapping._git(folder, "cat-file", "blob", base + ":" + project))
                args = roots["baseline"], old, name, mapped | before, policy["repositories"][repo]
                if modern and old["delivery"] == "in-package":
                    previous = _prior_main(*args, policy["targets"][0])
                else:
                    previous = mapping._archives(*args)
                baseline["packages"].append(previous | dict(acceptanceSha256=policy["acceptanceSha256"]))
            current = mapping._project(folder, commit, project, name, shared, source["lockSha256"])
            probe = topology["probes"][name]
            require((current["assemblyName"], current["rootNamespace"]) == PROBE_TARGETS[probe], name + ".probe")
            project_raw = mapping._git(folder, "cat-file", "blob", commit + ":" + project)
            require(read(folder, project, name + ".project").rstrip(b"\n") == project_raw, name + ".project")
            declarations = _declarations(ET.fromstring(project_raw), repo, project, paths, targets, previous, old_xml)
            versions["packages"].append(mapped | current | dict(version=targets[name], dependencies=declarations))
    except (KeyError, TypeError, AttributeError, ET.ParseError, BadZipFile, UnicodeError, OSError):
        raise Blocked("plan 基线、工程引用或实物不完整") from None
    return baseline, versions


def _select(previous, packages, request, scenarios, pins, topology, *, main=False):
    before = selection._graph(previous)
    list(selection._order(before))  # 旧图也必须独立无环。
    graph = selection._graph(packages)
    ordered = list(selection._order(graph))
    changed = {}
    missing = []
    changes, propagated = [], {}
    for name in ordered:
        row = packages[name]
        proposed = request["versions"].get(name)
        require(not proposed or proposed == row["version"], name + ".request.version")
        if name not in previous:
            require(proposed, name + ".firstRelease")
            changed[name] = "first-release"
            continue

        old = previous[name]
        for key in ("repository", "project", "assemblyName", "rootNamespace", "frameworks"):
            require(row[key] == old[key], name + "." + key)
        added = graph[name] - before[name]
        removed = before[name] - graph[name]
        if added or removed:
            require(proposed, name + ".dependency-change")
            changes.append(dict(packageId=name, added=sorted(added), removed=sorted(removed)))
        causes = graph[name] & changed.keys()
        if row["version"] == old["version"]:
            require(not added and not removed, name + ".version")
            if causes:
                for dep in sorted(causes):
                    target = packages[dep]["version"] if changed[dep] else "待补"
                    missing.append(f"{name}.version ← {dep} [{previous[dep]['version']}] → [{target}]")
                changed[name] = None
                continue
            for key in ("dependencies", "inputSha256"):
                require(row[key] == old[key], name + "." + key)
            continue
        require(proposed or causes, name + ".request.versions")
        require(selection._version(row["version"]) > selection._version(old["version"]), name + ".version")
        if causes:
            propagated[name] = sorted(causes)
        changed[name] = "dependency-change" if added or removed else "requested" if proposed else "exact-dependency"
    if missing:
        raise Blocked("plan 缺少联动版本 " + "、".join(missing))
    changes.sort(key=lambda row: row["packageId"])
    require(encode(changes) == encode(topology["changes"]), "topology.changes")
    plan = selection._partition(previous, packages, graph, ordered, changed, scenarios, pins, main=main)
    return plan | dict(schemaVersion=MAIN_VERSION if main else VERSION_2,
                       topology=topology | dict(propagated=propagated))


def plan(inputs, pins, *, roots):
    return _plan(inputs, pins, roots=roots, main=False)


def _plan(inputs, pins, *, roots, main):
    """计划不发许可，调用方须独立核准原字节及工具来源。"""
    docs = checked_inputs(inputs, pins, required=ROLES, main=main)
    policy, request, baseline = docs["policy"], docs["request"], docs["baseline"]
    names = selection._policy(policy, request, baseline, main=main)
    mapping.checked_roots(roots)
    mapping.check_tools(roots["source"], docs["toolchain"])
    require(TOOLS <= docs["toolchain"]["tools"].keys(), "toolchain.topology")
    signed = main and docs["topology"]["schemaVersion"] == MAIN_VERSION
    if signed:
        require("eng/release_evaluated.py" in docs["toolchain"]["tools"], "toolchain.evaluated")
    first = _registration(docs["topology"], names, main=main)
    previous = selection._table(baseline, names - first, baseline=True, main=main, signed=signed)
    packages = selection._table(docs["versions"], names, baseline=False)
    scenarios = selection._scenarios(docs["scenarios"], request, policy, packages)
    if policy["product"] in packages:
        require(packages[policy["product"]]["version"].startswith(policy["releaseLine"] + "."), "versions.releaseLine")
    projects = {name: (row["repository"], row["project"]) for name, row in packages.items()}
    expected = project_tables(roots=roots, source=docs["source"], policy=policy, baseline_id=baseline["baselineId"],
                              manifest_sha256=baseline["manifestSha256"], projects=projects,
                              targets={name: row["version"] for name, row in packages.items()},
                              topology=docs["topology"], main=main)
    for table, actual in zip((previous, packages), expected):
        for item in actual["packages"]:
            name = item["packageId"]
            require(encode(table[name]) == encode(item), name + ".projection")
    result = _select(previous, packages, request, scenarios, pins, docs["topology"], main=main)
    return dict(schemaVersion=API_VERSION, bindings=dict(pins), blocked=False, blockers=[], writeOperations=False,
                externalReads=False, externalWrites=False, plan=result, planSha256=digest(encode(result)))


def confirmed_plan(inputs, pins, *, roots):
    checked_inputs(inputs, pins, required=ROLES | {"plan"})
    report = plan({k: inputs[k] for k in ROLES}, {k: pins[k] for k in ROLES}, roots=roots)
    require(report["planSha256"] == pins["plan"] and encode(report["plan"]) == inputs["plan"], "planSha256")
    return report["plan"]


def check_frozen_scope(inputs, pins, *, roots):
    docs = checked_inputs(inputs, pins, required=ROLES | {"plan", "candidate", "manifest"})
    mapping.checked_roots(roots, candidate=True)
    roles = ROLES | {"plan"}
    result = confirmed_plan({k: inputs[k] for k in roles}, {k: pins[k] for k in roles},
                            roots={k: v for k, v in roots.items() if k != "candidate"})
    return selection._frozen(docs, pins, roots, result)
