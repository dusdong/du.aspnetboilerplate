"""按独立固定摘要离线复核 10.6 定稿、观测修订和复用引擎。只向标准输出报告。"""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import check_106_stable_login as login
import prepare_106_stable_packages as stable
import stable_106_inventory as inventory
from verify import VerificationError
from verify_preview_handoff import HandoffError

# 与发行指南独立登记的文件比对。内置 revised 是另一批，不能代用。
INDEX = Path(__file__).with_name("stable_106_inventory.json")
INDEX_SHA = "66467da7e61d964a5541d2363a3cc0d6e549bafeb284f0179ff53d60d2b01f1d"
REVISION_SHA = "1fa3f456226e3dd3f65dfc2cda59e22affe184128f7bdf58baef6d44d04466ae"
LOCK_SHA = "845ebfe710d5ad9c9d30924470aca6e9c5048ae0516b4c4c9356a8e4ac566299"
REVISION_TOOLS = "9d4a2959d1aad7830e5b9ca86d3975300b95c131"
FINAL_TOOLS = "c4cad97d4135b82da2eafc8b6e5f55027754e58d"
FINAL_TOOL_SHA = "321d6c6625ef504a9ed86f2deacdca4ab009b436cf48ea6290b41035ab731bd4"
KINDS = {"nupkg": "main", "snupkg": "symbols"}


class Difference(ValueError):
    def __init__(self, subject, field, expected, actual):
        self.detail = dict(subject=subject, field=field, expected=expected, actual=actual)
        super().__init__(f"{subject} {field} 不符")


def compare(subject, field, expected, actual):
    if expected != actual:
        raise Difference(subject, field, expected, actual)


@contextmanager
def offline_git():
    """既有制备器沿用进程环境。串行调用，退出时恢复调用方的设置。"""
    values = dict(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0",
                  GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
    original = {key: os.environ.get(key) for key in values}
    try:
        os.environ.update(values)
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def git(repo, *args):
    result = subprocess.run(["git", "--no-replace-objects", "-C", stable.ROOT / repo, *args],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise Difference(repo, args[0], "本地 Git 对象可读", result.returncode)
    return result.stdout


def gitlinks(commit):
    return {row.split("\t", 1)[1]: row.split()[2]
            for row in git(".", "ls-tree", commit).decode().splitlines() if row.startswith("160000 ")}


def sources(inputs, revision, packages):
    production = inputs["releaseCommit"]
    execution = git(".", "rev-parse", "HEAD").decode().strip()
    compare("production", "gitlinks", login.GITLINKS, gitlinks(production))
    compare("execution", "gitlinks", login.EXECUTION_GITLINKS, gitlinks(execution))
    for repo, commit in login.EXECUTION_GITLINKS.items():
        root = git(repo, "rev-parse", "--show-toplevel").decode().strip()
        compare(repo, "repositoryRoot", True, Path(root).resolve() == stable.ROOT / repo)
        compare(repo, "executionCommit", "commit", git(repo, "cat-file", "-t", commit).decode().strip())
    classic = stable.CLASSIC
    before, after = login.GITLINKS[classic], login.EXECUTION_GITLINKS[classic]
    tree = git(classic, "rev-parse", before + ":src").decode().strip()
    compare(classic, "src", tree, git(classic, "rev-parse", after + ":src").decode().strip())
    paths = git(classic, "diff", "--no-ext-diff", "--name-only", before, after).decode().splitlines()
    compare(classic, "changedPaths", ["nupkg/README.source106.md", "nupkg/source106.targets",
                                      "test/Source106.Tests/verify.py"], paths)
    engine = packages[stable.ENGINE]["baseCommit"]
    compare("AutoMapper", "reuseCommit", "commit", git("AutoMapper", "cat-file", "-t", engine).decode().strip())
    for name, package in packages.items():
        repo = {stable.ENGINE: "AutoMapper", "Du.AutoMapper.Collection": stable.COLLECTION}.get(name, classic)
        compare(name, "repository", f"https://github.com/dusdong/{repo}.git", package["repository"])
        compare(name, "baseCommit", engine if name == stable.ENGINE else login.GITLINKS[repo], package["baseCommit"])
    compare("revision", "releaseCommit", production, revision["releaseCommit"])
    compare("revision", "lockSha256", LOCK_SHA, revision["lockSha256"])
    for tool in ("prepare_106_stable_packages.py", "release_plan.py", "stable106.targets"):
        blob = git(".", "cat-file", "blob", REVISION_TOOLS + ":eng/" + tool)
        compare("revision", tool, revision["tools"][tool], stable.sha(blob))
    compare("final", "finalizeTool", FINAL_TOOL_SHA,
            stable.sha(git(".", "cat-file", "blob", FINAL_TOOLS + ":eng/prepare_106_stable_packages.py")))
    return dict(productionCommit=production, productionGitlinks=login.GITLINKS.copy(),
                executionCommit=execution, executionGitlinks=login.EXECUTION_GITLINKS.copy(),
                classicSrcTree=tree, classicChangedPaths=paths, engineCommit=engine, tools=inputs["tools"],
                finalToolCommit=FINAL_TOOLS, finalToolSha256=FINAL_TOOL_SHA,
                revisionToolsCommit=REVISION_TOOLS, revision=revision)


def checked_file(path, subject, expected):
    if not path.is_file() or Path(os.path.abspath(path)) != path.resolve():
        raise Difference(subject, "file", "普通文件", "缺失或路径不符")
    data = path.read_bytes()
    compare(subject, "sha256", expected, stable.sha(data))
    return data


def check_archives(folder, role, packages):
    """先定位具体归档，避免既有整批校验将路径或摘要错误合并为通用失败。"""
    compare(role, "目录结构", True, {p.name for p in folder.iterdir()} == {"feed", "symbols", "manifest.json"})
    for kind, sub in (("nupkg", "feed"), ("snupkg", "symbols")):
        expected = [p[kind] for p in packages.values() if p[kind]]
        for row in expected:
            subject = role + "/" + row["path"]
            data = checked_file(folder / row["path"], subject, row["sha256"])
            compare(subject, "bytes", row["bytes"], len(data))
        compare(role, sub + "Count", len(expected), len(list((folder / sub).iterdir())))


def check_revision(parent, revision):
    compare("revision", "packages", sorted(parent), sorted(revision))
    for name, original in parent.items():
        revised = revision[name]
        if name != stable.TELEMETRY:
            compare(name, "unchanged", original, revised)
            continue
        for key in ("version", "repository", "baseCommit", "reused"):
            compare(name, key, original[key], revised[key])
        for kind in KINDS:
            compare(name, kind + ".path", original[kind]["path"], revised[kind]["path"])
            compare(name, kind + ".changed", True, original[kind]["sha256"] != revised[kind]["sha256"])
        compare(name, stable.INSTRUMENTATION, "1.22.0-beta.1", revised["dependencies"].get(stable.INSTRUMENTATION))


def read_nuspec(archive, name, package, kind):
    """读取主符各自的 XML，保留原始范围、资产筛选、框架引用和仓库字段。"""
    meta = stable.metadata(archive, name)
    subject = f"{name}.{kind}"
    for element in ("id", "version", "repository", "dependencies"):
        compare(subject, element + ".count", 1, len(meta.findall("{*}" + element)))
    for field, expected in (("id", name), ("version", package["version"])):
        compare(subject, field, expected, meta.findtext("{*}" + field))
    repo = meta.find("{*}repository")
    for key, expected in (("url", package["repository"]), ("commit", package["baseCommit"]), ("type", "git")):
        compare(subject, "repository." + key, expected, repo.get(key) if repo is not None else None)
    groups = meta.findall("{*}dependencies/{*}group")
    compare(subject, "groups", 1, len(groups))
    compare(subject, "dependencies.count", 1, len(meta.find("{*}dependencies")))
    group = groups[0]
    target = group.get("targetFramework")
    compare(subject, "targetFramework", package["dll"]["path"].split("/")[1], target)
    deps = {}
    for node in group:
        dep = node.get("id")
        compare(subject, "dependency", True, node.tag.split("}")[-1] == "dependency" and bool(dep) and dep not in deps)
        deps[dep] = dict(node.attrib)
    compare(subject, "dependencyIds", sorted(package["dependencies"]), sorted(deps))
    for dep, version in package["dependencies"].items():
        expected = {"id": dep, "version": version, "exclude": "Build,Analyzers"}
        for key in sorted(expected.keys() | deps[dep].keys()):
            compare(subject, f"{dep}.{key}", expected.get(key), deps[dep].get(key))
    references = [{"targetFramework": g.get("targetFramework"), "references": [node.attrib for node in g]}
                  for g in meta.findall("{*}frameworkReferences/{*}group")]
    return dict(id=name, version=package["version"], repository=repo.attrib, targetFramework=target,
                dependencies=deps, frameworkReferences=references)


def compare_graph(name, packages, graph):
    """制备图仅证明制备时的解析，不能代替独立消费者的实际还原。"""
    if name == stable.ENGINE:
        return None
    compare(name, "productionGraph", True, graph is not None)
    for dep, version in packages[name]["dependencies"].items():
        compare(name, "productionGraph." + dep, version.strip("[]"), graph.get(dep))
    required = set()
    pending = [name]
    while pending:
        for dep in packages[pending.pop()]["dependencies"]:
            if dep in packages and dep not in required:
                pending.append(dep)
                required.add(dep)
    compare(name, "controlledClosure", sorted(required), sorted(set(graph) & packages.keys()))
    for dep in required:
        compare(name, "productionGraph." + dep, packages[dep]["version"], graph[dep])
    return graph


def inspect_items(index, folders, manifests):
    packages = manifests["final"]["packages"] | {stable.TELEMETRY: manifests["revision"]["packages"][stable.TELEMETRY]}
    engine = packages[stable.ENGINE]
    reuse = dict(id=stable.ENGINE, version=engine["version"], kind="nupkg", dependencies={}, sequence=None)
    items, edges, mains = [], [], {}
    for position, archive in enumerate([reuse, *index["archives"]]):
        name, kind = archive["id"], archive["kind"]
        package = packages[name]
        role = {stable.TELEMETRY: "revision", stable.ENGINE: "reuse"}.get(name, "final")
        batch = "revision" if role == "revision" else "final"
        entry = package[kind]
        subject = entry["path"]
        compare(subject, "sequence", position or None, archive["sequence"])
        compare(subject, "version", package["version"], archive["version"])
        with ZipFile(folders[batch] / subject) as z:
            declaration = read_nuspec(z, name, package, kind)
        version = package["version"]
        graph = manifests[batch]["inputs"]["graphs"].get(name)
        if kind == "nupkg":
            controlled = {key: dep["version"] for key, dep in declaration["dependencies"].items() if key in packages}
            compare(subject, "prerequisites", controlled, archive["dependencies"])
            compare_graph(name, packages, graph)
            for dep, constraint in controlled.items():
                compare(subject, "prerequisite." + dep, f'[{packages[dep]["version"]}]', constraint)
                compare(subject, "order." + dep, True, dep in mains)
                edges.append(dict(packageId=name, version=version, dependency=dep,
                                  declared=constraint, resolved=graph[dep]))
            mains[name] = declaration
        else:
            compare(subject, "prerequisites", {name: f"[{version}]"}, archive["dependencies"])
            compare(subject, "pair", mains.get(name), declaration)
        item = dict(packageId=name, version=version, sourceRole=role, kind=KINDS[kind],
                    sequence=position if role == "final" else None, referenceSequence=position or None,
                    revisionKey="otel-" + KINDS[kind] if role == "revision" else None,
                    manifestSha256=REVISION_SHA if role == "revision" else stable.FINAL_MANIFEST_SHA,
                    baseCommit=package["baseCommit"], repository=package["repository"],
                    prerequisites=archive["dependencies"], nuspec=declaration,
                    asset=package["dll" if kind == "nupkg" else "pdb"], productionGraph=graph,
                    **entry)
        if role == "revision":
            item.update(parentSha256=archive["sha256"], parentManifestSha256=stable.FINAL_MANIFEST_SHA)
        items.append(item)
    compare("materials", "archiveCount", 53, len(items))
    compare("materials", "uniqueKeys", 53, len({(i["packageId"], i["kind"], i["version"]) for i in items}))
    compare("materials", "mainCount", 27, len(mains))
    compare("materials", "controlledEdges", 40, len(edges))
    return items, edges


def audit_materials(final: Path, revision: Path, versions: Path) -> dict:
    """只读检查显式交接目录。首个差异即停止，不把部分结果视为已核材料。"""
    report = dict(writeOperations=False, materialsVerified=False, manifestSha256=stable.FINAL_MANIFEST_SHA,
                  revisionManifestSha256=REVISION_SHA, inventorySha256=INDEX_SHA, versionsSha256=stable.VERSIONS_SHA,
                  items=[], controlledEdges=[], differences=[])
    folders = {"final": final, "revision": revision}
    stage = "inputs"
    try:
        version_table = json.loads(checked_file(versions, "versions", stable.VERSIONS_SHA))
        registered = checked_file(INDEX, "inventory", INDEX_SHA)
        manifests = {}
        for stage, digest in (("final", stable.FINAL_MANIFEST_SHA), ("revision", REVISION_SHA)):
            folder = folders[stage]
            manifest = json.loads(checked_file(folder / "manifest.json", stage, digest))
            compare(stage, "versionsSha256", stable.VERSIONS_SHA, manifest["inputs"]["versionsSha256"])
            check_archives(folder, stage, manifest["packages"])
            manifests[stage] = manifest
        parent, revised = manifests["final"], manifests["revision"]
        check_revision(parent["packages"], revised["packages"])
        with offline_git():
            stage = "sources"
            origin = sources(parent["inputs"], revised["inputs"]["revision"], parent["packages"])
            stage = "inventory"
            # inventory 内部调用 stable.verify 核完整定稿。独立修订不能走旧的 revised 分支。
            index = inventory.inventory(final, versions)
            generated = (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode()
            if generated != registered:
                raise Difference(stage, "recomputedSha256", INDEX_SHA, stable.sha(generated))
            stage = "revision"
            stable.verify(revision, REVISION_SHA, version_table)
        stage = "dependencies"
        items, edges = inspect_items(index, folders, manifests)
        report.update(materialsVerified=True, sources=origin, items=items, controlledEdges=edges,
                      revisionChangedCount=2, revisionUnchangedCount=51, consumerRestore="unchecked",
                      recomputedInventorySha256=stable.sha(generated))
    except Difference as error:
        report["differences"].append(error.detail)
    except (OSError, VerificationError, HandoffError, ValueError, BadZipFile, ParseError,
            subprocess.CalledProcessError) as error:
        # 不把异常中的本机路径或子进程输出带入可移交的报告。
        reason = error.__cause__ or error
        report["differences"].append(dict(subject=stage, field="verification", expected="通过",
                                          actual=type(error).__name__, reason=type(reason).__name__))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in ("final", "revision", "versions"):
        parser.add_argument("--" + option, required=True, type=Path)
    report = audit_materials(**vars(parser.parse_args(argv)))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["materialsVerified"] else 1


if __name__ == "__main__":
    sys.exit(main())
