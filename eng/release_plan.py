#!/usr/bin/env python3
"""只读核对本机发行准备，按 Mit14 冻结图推演换版。不会授权或执行发行。"""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile

import inventory_mit14_preview as frozen
import next_major_public as public
import npm_candidate as npm
import verify_local_106 as local
from verify import ROOT, VerificationError, sha256
from verify_preview_handoff import HandoffError, hex_digest

ADAPTER = "abp-ng2-module"
NUMBER = r"(0|[1-9][0-9]*)"


class Invalid(ValueError):
    """只对外展示已知的检查点，不回显文件内容、命令或输入参数。"""


def check(condition, message):
    if not condition:
        raise Invalid(message)


def baseline():
    try:
        inventory, items, _ = public.mit14_inputs()
    except (VerificationError, OSError) as error:
        raise Invalid("Mit14 清单、复用件、生产身份或冻结工具未通过核对") from error
    graph = {}
    for name in frozen.VERSIONS:
        main, symbols = items[name, "nupkg"], items[name, "snupkg"]
        for row in main, symbols:
            check(row["prerequisites"] == frozen.prerequisites(row), f"{name} 前置不符")
        check(main["dependencies"] == symbols["dependencies"], f"{name} 主符依赖不符")
        deps = [p["packageId"] for p in main["prerequisites"]]
        check(len(set(deps)) == len(deps), f"{name} 重复前置")
        graph[name] = set(deps)

    # 前置在先，同层按包名确定顺序。引擎在原批中只复用。
    packages = []
    done = set()
    while remaining := graph.keys() - done:
        ready = sorted(name for name in remaining if graph[name] <= done)
        check(ready, "冻结前置缺失或成环")
        for name in ready:
            main = items[name, "nupkg"]
            packages.append({"id": name, "version": main["version"], "commit": main["commit"],
                             "source": "reuse" if name == frozen.ENGINE else "batch",
                             "main": main["fileName"], "symbols": items[name, "snupkg"]["fileName"],
                             "requires": {dep: f"[{frozen.VERSIONS[dep]}]" for dep in sorted(graph[name])}})
        done.update(ready)
    edges = sum(map(len, graph.values()))
    check(len(packages) == 27 and edges == 40, "冻结主包或受控边数不符")
    return {"baseline": inventory["baselineCommit"], "inventorySha256": public.MIT14_SHA,
            "reuseSha256": inventory["reuseSha256"], "toolSha256": inventory["toolSha256"],
            "packages": packages, "edges": edges, "newArchives": len(inventory["items"])}, inventory


def version(value, *, adapter=False):
    match = isinstance(value, str) and re.fullmatch(
        r"\.".join([NUMBER] * 3) + ("" if adapter else rf"(?:-preview\.{NUMBER})?"), value)
    check(match, "版本须为规范的三段数字，只有 NuGet 可附加 -preview.N")
    core = tuple(map(int, match.groups()[:3]))
    preview = None if adapter else match[4]
    return (*core, preview is None, int(preview or 0))


def upgrade(current, target, *, adapter=False):
    before, after = version(current, adapter=adapter), version(target, adapter=adapter)
    check(before[0] == after[0] and before < after, "目标须为同一主线的更高版本")


def rehearse(packages, proposals):
    targets = {}
    for proposal in proposals:
        name, _, value = proposal.partition("=")
        check(name in frozen.VERSIONS and name not in targets, "未知或重复的 NuGet 目标")
        upgrade(frozen.VERSIONS[name], value)
        targets[name] = value

    affected, relock, missing, conflicts = [], [], [], []
    ancestors = {}
    changed = set(targets)
    for row in packages:
        name, requires = row["id"], row["requires"]
        ancestors[name] = set(requires).union(*(ancestors[p] for p in requires))
        causes = sorted(requires.keys() & changed)
        if not causes and name not in targets:
            continue
        changed.add(name)
        target = targets.get(name)
        affected.append({"id": name, "from": row["version"], "to": target, "causes": causes})
        for dep in causes:
            relock.append({"consumer": name, "dependency": dep, "from": requires[dep],
                           "to": f"[{targets[dep]}]" if dep in targets else None})
        if target is None:
            missing.append(name)
        elif "-" not in target:
            for dep in sorted(ancestors[name]):
                value = targets.get(dep) if dep in changed else frozen.VERSIONS[dep]
                if value is None or "-" in value:
                    conflicts.append({"consumer": name, "dependency": dep, "version": value})
    return {"affected": affected, "relock": relock, "missing": missing, "stableConflicts": conflicts}


def git(repo, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-C", repo, *args], stderr=subprocess.DEVNULL,
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")).decode().rstrip("\n")


def checkout(repo):
    if not (repo / ".git").exists() or repo.is_symlink():
        return {"head": None, "state": "missing"}
    head = git(repo, "rev-parse", "HEAD")
    check(hex_digest(head, 40), "无法核对仓库提交")
    rows = git(repo, "status", "--porcelain", "-uall").splitlines()
    return {"head": head, "state": "dirty" if rows else "clean",
            "staged": sum(line[0] not in " ?" for line in rows),
            "unstaged": sum(line[1] not in " ?" for line in rows),
            "untracked": sum(line.startswith("??") for line in rows)}


def workspace(inventory):
    release = checkout(ROOT)
    links = {}
    for line in git(ROOT, "ls-tree", "HEAD").splitlines():
        if line.startswith("160000 commit "):
            header, path = line.split("\t")
            links[path] = header.split()[2]
    modules = {}
    for name, original in sorted(inventory["gitlinks"].items()):
        coordinated = inventory["extensionCommit"] if name == local.CLASSIC else original
        actual = checkout(ROOT / name)
        link = links.get(name)
        modules[name] = actual | {"frozen": original, "coordinated": coordinated, "gitlink": link,
                                  "matches": link is not None and link == actual["head"],
                                  "historicalDrift": link != coordinated if link is not None else None}
    blocked = (release["state"] != "clean" or links.keys() != modules.keys()
               or any(m["state"] != "clean" or not m["matches"] for m in modules.values()))
    return {"release": release, "modules": modules, "linkCount": len(links), "blocked": blocked}


def adapter_plan(targets):
    check(len(targets) <= 1, "重复的 npm 目标")
    path = ROOT / ADAPTER / "projects" / ADAPTER / "package.json"
    data = npm.parse(path.read_bytes())
    check(data.get("name") == npm.NAME and data.get("publishConfig") == npm.TARGET, "npm 生产包身份不符")
    current = data.get("version")
    check(version(current, adapter=True)[0] == 13, "npm 生产版本须为 13 系稳定版")
    if targets:
        upgrade(current, targets[0], adapter=True)
    return {"name": npm.NAME, "version": current, "target": targets[0] if targets else None}


def match_snapshot(report, path, tree):
    with ZipFile(path) as archive:
        info = npm.parse(archive.read("input.json"))
        check(report["input"] == info and info["tool"] == sha256(Path(local.__file__))
              and info["release"] == tree["release"]["head"] and set(info["repos"]) == set(local.REPOS),
              "源码报告、工具或发行仓输入不符")
        members = Counter(archive.namelist())
        files = {"input.json"}
        for name in local.REPOS:
            repo = ROOT / name
            module = tree["modules"][name]
            status = git(repo, "status", "--porcelain", "-uall").splitlines()
            check(module["head"] and module["head"] == module["gitlink"] and info["repos"][name] == {
                "head": module["head"], "gitlink": module["gitlink"], "changes": status},
                f"{name} 源码提交或工作副本差异已变化")
            paths = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
            for rel in set(paths.split("\0")) - {""}:
                source = repo / rel
                check(not source.is_symlink() and source.resolve().is_relative_to(repo), f"{name} 源码链接异常")
                if source.is_file() and not {"bin", "obj"}.intersection(Path(rel).parts):
                    key = f"{name}/{rel}"
                    files.add(key)
                    check(key in members and archive.read(key) == source.read_bytes(),
                          f"{name} 源码内容已变化")
        check(members == Counter(files), "源码文件集合不符")
    return len(files) - 1


def expected_steps():
    for repo in local.REPOS:
        yield repo, ["dotnet", "--version"]
    yield local.CLASSIC, ["dotnet", "--list-runtimes"]

    def build(repo, project):
        options = local.BUILD.copy()
        if Path(project).stem in local.SOURCE:
            options.append("-p:DuMaintenanceSource=true")
        yield repo, ["dotnet", "restore", project, *options]
        yield repo, ["dotnet", "build", project, "-c", "Release", "--no-restore", *options]

    yield from build(local.CLASSIC, "Abp.sln")
    for project in local.EXTRA:
        yield from build(local.CLASSIC, f"src/{project}/{project}.csproj")
    for suite in local.SUITES:
        yield local.CLASSIC, ["dotnet", "test", f"test/{suite}/{suite}.csproj", "-c", "Release", "--no-build",
                              "--no-restore", "--results-directory", None, "--logger", f"trx;LogFileName={suite}.trx"]
    for repo in local.MAPPERS:
        yield from build(repo, "maintenance/Check.csproj")
        yield repo, ["dotnet", "maintenance/bin/Release/net10.0/Check.dll"]


def results(report):
    check(report["passed"] is True and "error" not in report and report["tests_not_passed"] == []
          and report["tests_not_run"] == [], "源码验证失败或有未执行项")
    check(report["sdk"] == dict.fromkeys(local.REPOS, local.SDK), "源码验证 SDK 不符")
    expected = list(expected_steps())
    check(len(report["commands"]) == len(expected), "源码验证步骤数量不符")
    for index, ((repo, command), step) in enumerate(zip(expected, report["commands"])):
        actual = step["command"]
        if command[1] == "test":
            # 原报告使用本机绝对目录。只比对其余参数，不记录或访问该路径。
            check(isinstance(actual[8], str) and actual[8], "回归输出目录缺失")
            command[8] = actual[8]
        log = f"{index:02d}-{repo}-{Path(command[1]).stem}.log"
        check(step["cwd"] == repo and actual == command and type(step["exit"]) is int
              and step["exit"] == 0 and step["log"] == log, f"源码验证步骤 {index + 1} 不符")
        if repo in local.MAPPERS and command[1].endswith("Check.dll"):
            check(report["tests"][repo] == {"log": log}, f"{repo} 探针结果不符")

    assemblies = set()
    for name in [*local.classic_projects(ROOT / local.CLASSIC), *local.MAPPERS]:
        repo = name if name in local.MAPPERS else local.CLASSIC
        tfm = "net8.0" if name in local.MAPPERS else "net9.0" if name == "Abp.Web.Resources" else "net10.0"
        assemblies.add(f"{repo}/src/{name}/bin/Release/{tfm}/{name}.dll")
    check(set(report["assemblies"]) == assemblies and len(assemblies) == 48
          and all(hex_digest(value, 64) for value in report["assemblies"].values()), "生产程序集记录不符")
    check(set(report["tests"]) == set(local.SUITES + local.MAPPERS), "回归套件缺失或重复")
    counts = {}
    for suite in local.SUITES:
        result = report["tests"][suite]
        skipped = local.SKIPS if suite == "Abp.Tests" else set()
        check(set(result) == {"passed", "skipped", "trx"} and result["trx"] == f"{suite}.trx"
              and type(result["passed"]) is int and result["passed"] > 0
              and isinstance(result["skipped"], list) and Counter(result["skipped"]) == Counter(skipped),
              f"{suite} 测试计数、结果或跳过不符")
        counts[suite] = {"passed": result["passed"], "skipped": len(skipped)}
    return {"steps": len(expected), "assemblies": len(assemblies), "tests": counts, "probes": local.MAPPERS}


def source_evidence(path, snapshot, tree):
    report = npm.parse(Path(path).read_bytes())
    platform = report["platform"].split("-", 1)[0]
    arch = report["arch"]
    check(platform in ("macOS", "Linux") and arch in ("aarch64", "arm64", "x86_64"), "源码报告平台不符")
    status = {"platform": platform, "arch": arch}
    snapshot = Path(snapshot)
    check(sha256(snapshot) == report["snapshot_sha256"], "源码快照与报告的摘要不符")
    try:
        size = match_snapshot(report, snapshot, tree)
        return status | {"matched": True, "files": size, "snapshotSha256": report["snapshot_sha256"],
                         "sdk": local.SDK, **results(report)}
    except Invalid as error:
        return status | {"matched": False, "reason": str(error)}


def ledger_error(error, inventory):
    # 仅保留已登记的归档名、尝试序号和固定类别，不转发任意异常文本。
    location, _, reason = str(error).partition("：")
    if location != "账本":
        match = re.fullmatch(r"(\S+)(?: 第 [1-9][0-9]* 次)?", location)
        if not match or match[1] not in {item["fileName"] for item in inventory["items"]}:
            return "账本核验失败，请按账本指南单独检查"
    if reason not in {"独立 SHA-256 不匹配", "无法读取或字段格式错误", "JSON 存在重复键", "根结构错误",
                      "批次身份不符", "归档、生产身份或首跑编号不符", "重复意向或运行", "续作断链或例外已耗尽",
                      "审批摘要与原计划不符", "查账字段或运行终态矛盾", "受理记录矛盾", "查账状态与受理或公开核验矛盾"}:
        reason = "记录核验失败"
    return f"{location}：{reason}"


def inspect(args):
    blockers = []
    nuget, inventory = baseline()
    tree = workspace(inventory)
    if tree["blocked"]:
        blockers.append("核对发行仓、当前七个 gitlink 与实际工作副本，未交付差异须另行处理")
    if tree["modules"][ADAPTER]["head"]:
        adapter = adapter_plan(args.npm)
    else:
        check(not args.npm, "适配器缺失，无法核对 npm 目标")
        adapter = None
    changes = rehearse(nuget["packages"], args.nuget)
    if changes["missing"]:
        blockers.append("补齐受影响消费者版本并重新推演")
    if changes["stableConflicts"]:
        blockers.append("检查稳定目标仍引用的受控预览或未定版本")

    evidence = [source_evidence(path, snapshot, tree) for path, snapshot in args.j2]
    if not evidence or not all(row["matched"] for row in evidence):
        blockers.append("按本机源码指南核对报告及原快照，缺证或输入变化时另行复验")
    check(len(args.ledger) <= 1, "重复的账本参数")
    ledger = None
    if args.ledger:
        from release_ledger import inspect_ledger

        path, expected = args.ledger[0]
        try:
            ledger = inspect_ledger(Path(path), expected)
        except ValueError as error:
            raise Invalid(ledger_error(error, inventory)) from error
    if ledger is None or ledger["blocked"]:
        blockers.append("按账本指南核对原件与独立摘要，未决先查证，禁止重发")
    return {"schema": 1, "scope": "local-only", "workspace": tree, "nuget": nuget, "npm": adapter,
            "changes": changes, "j2": evidence, "ledger": ledger, "blocked": bool(blockers),
            "notChecked": ["远端可取性", "托管与 Windows 检查", "候选制包及实际消费", "发行许可"],
            "next": blockers or ["本机准备已核对，实际交付、托管验证与发行须分别核实并另获授权"]}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Invalid("参数不符，请使用 --help 核对")


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--nuget", action="append", default=[], metavar="ID=VERSION")
    parser.add_argument("--npm", action="append", default=[], metavar="VERSION")
    parser.add_argument("--j2", nargs=2, action="append", default=[], metavar=("REPORT_JSON", "INPUT_ZIP"))
    parser.add_argument("--ledger", nargs=2, action="append", default=[], metavar=("FILE", "SHA256"))
    parser.add_argument("--strict", action="store_true", help="本机准备有阻断时退出 1")
    try:
        check(sys.version_info >= (3, 11), "需要 Python 3.11+，请用 python3 --version 核对解释器")
        args = parser.parse_args(argv)
        report = inspect(args)
        code = int(args.strict and report["blocked"])
    except (HandoffError, OSError, BadZipFile, subprocess.CalledProcessError,
            ValueError, KeyError, IndexError, TypeError, AttributeError, ImportError) as error:
        message = str(error) if isinstance(error, Invalid) else "请核对冻结清单、工具、仓库及指定输入的格式与完整性"
        report = {"schema": 1, "scope": "local-only", "blocked": True, "error": message}
        code = 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
