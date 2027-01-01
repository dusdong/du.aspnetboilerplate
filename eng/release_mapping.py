"""从已登记的生产树、签前基线及离线源提取选件输入。只读，不生成核准值。"""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import platform
import re
import subprocess
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from release_contract import API_VERSION, Blocked, InvalidInput, encode


TOOLS = {"eng/release_contract.py", "eng/release_mapping.py", "eng/release_selection.py"}
ID = r"[A-Za-z0-9_]+(?:[.-][A-Za-z0-9_]+)*"
NUMBER = r"(?:0|[1-9][0-9]{0,8})"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}(?:-preview\.{NUMBER})?"
SHA = r"[0-9a-f]{64}"
COMMIT = r"[0-9a-f]{40}"


def require(condition, field):
    if not condition:
        raise Blocked("plan " + field + " 缺少依据或与登记不符")


def valid(condition, field):
    if not condition:
        raise InvalidInput("plan " + field + " 格式或范围无效")


def match(value, pattern, field):
    valid(isinstance(value, str) and re.fullmatch(pattern, value), field)
    return value


def fields(row, keys, field):
    valid(isinstance(row, dict) and row.keys() == set(keys.split()), field)


def relative(name, field):
    valid(isinstance(name, str) and all(re.fullmatch(ID, p) for p in name.split("/")), field)
    return name


def read(root, name, field):
    path = root / relative(name, field)
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError):
        raise Blocked("plan " + field + " 路径无效") from None
    require(resolved == path and path.is_file(), field)
    try:
        return path.read_bytes()
    except OSError:
        raise Blocked("plan " + field + " 原件不可读") from None


def digest(value):
    return sha256(value).hexdigest()


def checked_roots(roots, *, candidate=False):
    expected = {"source", "baseline", "feed"} | ({"candidate"} if candidate else set())
    valid(isinstance(roots, dict) and not roots.keys() - expected, "roots")
    require(roots.keys() == expected, "roots")
    try:
        for role, root in roots.items():
            valid(isinstance(root, Path) and root.is_absolute(), role)
            require(root.resolve() == root and root.is_dir(), role)
            require(all(not root.is_relative_to(other) for key, other in roots.items() if key != role), role)
        require(roots["source"] == Path(__file__).resolve().parents[1], "source.root")
    except OSError:
        raise Blocked("plan 根目录不可读") from None


def _json(raw, field, *, allow_duration=False):
    def unique(pairs):
        values = dict(pairs)
        valid(len(values) == len(pairs), field)
        return values

    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                              parse_float=str if allow_duration else lambda _: valid(False, field),
                              parse_constant=lambda _: valid(False, field))
    except (ValueError, RecursionError):
        raise InvalidInput("plan " + field + " JSON 无效") from None
    valid(isinstance(document, dict), field)
    return document


def _git(root, *args, raw=False):
    # 不继承凭据、Git 重定向或工作树设置，禁止部分克隆按需取件。
    try:
        result = subprocess.run(
            ["git", "--no-replace-objects", "--no-optional-locks", "-C", root, *args],
            env={"GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "",
                 "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"},
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        raise Blocked("plan 本地 Git 不可用") from None
    require(result.returncode == 0, "source.git")
    return result.stdout if raw else result.stdout.rstrip(b"\n")


def check_sources(root, source, repositories, *, production_releases=None):
    fields(source, "schemaVersion releaseCommit executionCommit gitlinks productionCommits lockSha256 feedSha256",
           "source")
    for key in ("releaseCommit", "executionCommit"):
        match(source[key], COMMIT, "source." + key)
    for key in ("lockSha256", "feedSha256"):
        match(source[key], SHA, "source." + key)
    for key in ("gitlinks", "productionCommits"):
        valid(isinstance(source[key], dict), "source." + key)
        require(source[key].keys() == repositories.keys(), "source." + key)
    require(_git(root, "rev-parse", "--show-toplevel") == bytes(root), "source.root")
    require(_git(root, "rev-parse", "HEAD") == source["executionCommit"].encode(), "source.executionCommit")
    if production_releases is not None:
        valid(isinstance(production_releases, dict), "topology.productionReleases")
        require(production_releases.keys() == repositories.keys()
                and source["releaseCommit"] in production_releases.values(), "topology.productionReleases")
    for repo, url in repositories.items():
        match(repo, ID, "repository")
        match(url, r"https://[A-Za-z0-9.-]+/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git", "repository.url")
        commit = match(source["gitlinks"][repo], COMMIT, "source.gitlinks")
        require(commit == source["productionCommits"][repo], "source.productionCommits")
        path = root / repo
        require(path.resolve() == path and _git(path, "rev-parse", "--show-toplevel") == bytes(path),
                "source.repository")
        head = _git(path, "rev-parse", "HEAD")
        release, execution = source["releaseCommit"], source["executionCommit"]
        # 已验归档按各自生产发行提交定位。执行仓与当前检出仍须互相一致。
        if production_releases is None:
            require(head == commit.encode(), "source.gitlink.HEAD")
        else:
            release = match(production_releases[repo], COMMIT, repo + ".productionRelease")
        for ref, expected in ((release, commit.encode()), (execution, head)):
            require(_git(root, "ls-tree", ref, "--", repo) == b"160000 commit " + expected + b"\t" + repo.encode(),
                    "source.gitlinks")
            require(_git(root, "config", "--blob", ref + ":.gitmodules", "submodule." + repo + ".url")
                    == url.encode(), "source.repository.url")


def check_tools(root, toolchain):
    fields(toolchain, "schemaVersion dotnet python openspec tools", "toolchain")
    for key in ("dotnet", "python", "openspec"):
        match(toolchain[key], VERSION, "toolchain." + key)
    require(toolchain["python"] == platform.python_version(), "toolchain.python")
    tools = toolchain["tools"]
    valid(isinstance(tools, dict), "toolchain.tools")
    require(TOOLS <= tools.keys(), "toolchain.tools")
    for name, expected in tools.items():
        valid(name.startswith("eng/"), "toolchain.tools.path")
        require(digest(read(root, name, "toolchain.tools")) == match(expected, SHA, "toolchain.tools.sha256"),
                "toolchain.tools.sha256")


def _feed(root, source):
    raw = read(root, "external-lock.json", "feed.lock")
    require(digest(raw) == source["lockSha256"], "source.lockSha256")
    lock = _json(raw, "feed.lock")
    folder = root / "external"
    require(folder.resolve() == folder and folder.is_dir() and lock, "feed.external")
    try:
        require({f.name for f in folder.iterdir()} == lock.keys(), "feed.external.files")
    except OSError:
        raise Blocked("plan 离线源不可读") from None
    for name, expected in lock.items():
        match(name, ID + r"\.nupkg", "feed.fileName")
        require(digest(read(folder, name, "feed.external")) == match(expected, SHA, "feed.sha256"),
                "feed.external.sha256")
    require(digest(encode(lock)) == source["feedSha256"], "source.feedSha256")
    return lock


def _project(root, commit, project, name, shared, lock_sha):
    """只接受能从固定项目直接确定身份与目标的映射。以 Git 树比较生产输入。"""
    files = [str(Path(project).parent), *shared]
    tree = _git(root, "ls-tree", "-z", commit, "--", *sorted(files))
    require(len(tree.split(b"\0")) == len(files) + 1, name + ".inputs")
    project_xml = ET.fromstring(_git(root, "cat-file", "blob", commit + ":" + project))
    properties = {}
    for key in ("PackageId", "AssemblyName", "RootNamespace", "TargetFramework"):
        nodes = project_xml.findall("PropertyGroup/" + key)
        if key == "RootNamespace" and not nodes:
            properties[key] = match(Path(project).stem, ID, "project.RootNamespace")
            continue
        require(len(nodes) == 1 and not nodes[0].attrib, name + "." + key)
        properties[key] = match(nodes[0].text, ID, "project." + key)
    require(name == "Du." + properties["PackageId"], name + ".packageId")
    return dict(project=project, assemblyName=properties["AssemblyName"], rootNamespace=properties["RootNamespace"],
                frameworks=[properties["TargetFramework"]], inputSha256=digest(tree + lock_sha.encode()))


def _declarations(raw, name, version, commit, url, frameworks):
    with ZipFile(BytesIO(raw)) as archive:
        require([n for n in archive.namelist() if n.endswith(".nuspec")] == [name + ".nuspec"], name + ".nuspec")
        xml = ET.fromstring(archive.read(name + ".nuspec"))
    metadata = xml.findall("{*}metadata")
    require(len(metadata) == 1, name + ".metadata")
    meta = metadata[0]
    for tag, value in (("id", name), ("version", version)):
        nodes = meta.findall("{*}" + tag)
        require(len(nodes) == 1 and nodes[0].text == value, name + "." + tag)
    repos = meta.findall("{*}repository")
    require(len(repos) == 1 and repos[0].get("commit") == commit and repos[0].get("url") == url
            and repos[0].get("type") == "git", name + ".repository")
    parents = meta.findall("{*}dependencies")
    groups = meta.findall("{*}dependencies/{*}group")
    require(len(parents) == 1 and len(parents[0]) == len(groups)
            and [g.get("targetFramework") for g in groups] == frameworks, name + ".frameworks")
    result = []
    for group in groups:
        for node in group:
            valid(node.tag.split("}")[-1] == "dependency" and
                  node.attrib.keys() <= {"id", "version", "include", "exclude"}, "nuspec.dependencies")
            result.append(dict(tfm=group.get("targetFramework"), id=match(node.get("id"), ID, "dependency.id"),
                               range=node.get("version"), include=node.get("include", ""),
                               exclude=node.get("exclude", "")))
    return sorted(result, key=lambda e: (e["tfm"], e["id"].lower()))


def _archives(folder, old, name, mapped, url, *, main_only=False):
    version = match(old["version"], VERSION, "baseline.version")
    before = mapped | dict(version=version, sourceCommit=old["baseCommit"])
    require(old["repository"] == url, name + ".repository")
    archives = [("main", "nupkg", "feed")]
    if not main_only:
        archives.append(("symbols", "snupkg", "symbols"))
    for kind, ext, sub in archives:
        item = old[ext]
        expected = f"{sub}/{name}.{version}.{ext}"
        fields(item, "path bytes sha256", "baseline." + kind)
        require(item["path"] == expected, name + "." + kind + ".path")
        raw = read(folder, expected, name + "." + kind)
        require(type(item["bytes"]) is int and item["bytes"] == len(raw) and digest(raw) == item["sha256"],
                name + "." + kind + ".sha256")
        declarations = _declarations(raw, name, version, old["baseCommit"], url, mapped["frameworks"])
        require({e["id"]: e["range"] for e in declarations} == old["dependencies"]
                and declarations == before.get("dependencies", declarations), name + "." + kind + ".dependencies")
        before[kind] = item
        before["dependencies"] = declarations
    return before


def project_tables(*, roots, source, policy, baseline_id, manifest_sha256, projects, targets):
    """从已验原件生成两份待登记投影。projects 按包给出 (仓目录, 工程)，targets 由版本表维护。"""
    checked_roots(roots)
    root = roots["source"]
    check_sources(root, source, policy["repositories"])
    lock = _feed(roots["feed"], source)
    raw = read(roots["baseline"], "manifest.json", "baseline.manifest")
    require(digest(raw) == match(manifest_sha256, SHA, "baseline.manifestSha256"), "baseline.manifestSha256")
    manifest = _json(raw, "baseline.manifest")
    fields(manifest, "inputs packages", "baseline.manifest")
    require(projects.keys() == targets.keys() == set(policy["packageIds"]), "versions.packages")
    baseline = dict(schemaVersion=API_VERSION, baselineId=baseline_id, manifestSha256=manifest_sha256, packages=[])
    versions = dict(schemaVersion=API_VERSION, packages=[])
    try:
        original = manifest["inputs"]
        require(original["external"] == lock, "baseline.external")
        for name in sorted(projects):
            match(name, ID, "packageId")
            repo, project = projects[name]
            match(repo, ID, "repository")
            relative(project, "project")
            valid(project.endswith(".csproj") and "/" in project, "project")
            match(targets[name], VERSION, "version")
            old = manifest["packages"][name]
            commit = match(old["baseCommit"], COMMIT, "baseline.sourceCommit")
            require(original["base"][repo] == commit, name + ".sourceCommit")
            shared = [relative(p, "inputs.files") for p in original["files"][repo] if not p.startswith("src/")]
            mapped = dict(packageId=name, repository=repo)
            require((root / repo / project).resolve() == root / repo / project, name + ".project")
            before = _project(root / repo, commit, project, name, shared, source["lockSha256"])
            current = _project(root / repo, source["productionCommits"][repo], project, name, shared,
                               source["lockSha256"])
            require(read(root / repo, project, name + ".project").rstrip(b"\n") ==
                    _git(root / repo, "cat-file", "blob", source["productionCommits"][repo] + ":" + project),
                    name + ".project")
            prior = _archives(roots["baseline"], old, name, mapped | before, policy["repositories"][repo])
            baseline["packages"].append(prior | {"acceptanceSha256": policy["acceptanceSha256"]})
            dependencies = [edge | {"range": "[" + targets[edge["id"]] + "]"} if edge["id"] in targets else edge
                            for edge in prior["dependencies"]]
            versions["packages"].append(mapped | current | dict(version=targets[name], dependencies=dependencies))
    except (KeyError, TypeError, AttributeError, ET.ParseError, BadZipFile, OSError):
        raise Blocked("plan 基线、生产映射或实物不完整") from None
    return baseline, versions
