"""在独立目录复验经典仓和两映射仓的维护源码，不制包。"""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SDK = "10.0.405"
CLASSIC = "aspnetboilerplate"
MAPPERS = ("AutoMapper", "AutoMapper.Collection")
REPOS = (CLASSIC, *MAPPERS)
SOURCE = ("Abp.Infrastructure", "Abp.SqlSugar", "Abp.Web.Extension")
EXTRA = (*SOURCE, "Abp.Serilog", "Abp.OpenTelemetry")
LEGACY = "Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore"
SUITES = ("Abp.Tests", "Abp.AspNetCore.Tests", "Abp.EntityFrameworkCore.Tests")
SKIPS = {
    "Abp.Tests.Dependency.Unicode_Naming_Tests.Castle_Should_Register_Unicode_Names_In_Conventions",
    "Abp.Tests.Localization.ResourceFileLocalizationSource_Tests.Test_GetAllStrings",
}
BUILD = ["-p:Configuration=Release", "-p:GeneratePackageOnBuild=false"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args]).decode().rstrip("\n")


def snapshot(target, changes):
    info = {"release": git(ROOT, "rev-parse", "HEAD"), "tool": digest(Path(__file__)), "repos": {}}
    with ZipFile(target, "x") as archive:
        for name in REPOS:
            repo = ROOT / name
            link = git(ROOT, "ls-tree", "HEAD", "--", name).split()
            if len(link) != 4 or link[:2] != ["160000", "commit"] or not (repo / ".git").exists():
                raise ValueError(f"{name} 缺少 gitlink 或独立检出")
            head = git(repo, "rev-parse", "HEAD")
            if head != link[2]:
                raise ValueError(f"{name} 期望 {link[2]}，实际 {head}")
            status = git(repo, "status", "--porcelain", "-uall")
            if status and not changes:
                raise ValueError(f"{name} 有本地变更，核对后显式选择 --include-changes")
            info["repos"][name] = {"head": head, "gitlink": link[2], "changes": status.splitlines()}
            files = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
            for rel in sorted(set(files.split("\0")) - {""}):
                path = repo / rel
                if path.is_symlink() or not path.resolve().is_relative_to(repo):
                    raise ValueError(f"不支持链接 {path}")
                if path.is_file() and not {"bin", "obj"}.intersection(Path(rel).parts):
                    archive.write(path, f"{name}/{rel}")
        archive.writestr("input.json", json.dumps(info, ensure_ascii=False))


def unpack(path, expected, work):
    if digest(path) != expected:
        raise ValueError("源码快照摘要不符")
    with ZipFile(path) as archive:
        info = json.loads(archive.read("input.json"))
        if info["tool"] != digest(Path(__file__)) or set(info["repos"]) != set(REPOS):
            raise ValueError("验证工具或仓库集合不符")
        for name, repo in info["repos"].items():
            if repo["head"] != repo["gitlink"]:
                raise ValueError(f"{name} 提交与 gitlink 不符")
        archive.extractall(work)
    return info


def check_sdk(repo, actual):
    declared = json.loads((repo / "global.json").read_text())["sdk"]
    if (declared.get("version") != SDK or declared.get("rollForward") != "disable"
            or declared.get("allowPrerelease") is not False or actual != SDK):
        raise ValueError(f"{repo.name} 需要 SDK {SDK}，声明 {declared}，实际 {actual}")


def classic_projects(repo):
    solution = (repo / "Abp.sln").read_text(encoding="utf-8-sig").replace("\\", "/")
    listed = re.findall(r'^Project\(.*? = "[^"]+", "(src/[^"]+\.csproj)"', solution, re.M)
    projects = {p.relative_to(repo).as_posix() for p in (repo / "src").rglob("*.csproj")}
    expected = listed + [f"src/{p}/{p}.csproj" for p in (*EXTRA, LEGACY)]
    if len(listed) != 41 or Counter(expected) != Counter(projects):
        raise ValueError(f"经典仓生产工程清单不符，解内 {len(listed)}，"
                         f"缺失或重复 {list((Counter(expected) - Counter(projects)))}，"
                         f"未归类 {sorted(projects - set(expected))}")
    return sorted(Path(p).stem for p in listed) + list(EXTRA)


def trx_result(path, suite):
    root = ET.parse(path).getroot()
    rows = root.findall("./{*}Results/{*}UnitTestResult")
    outcomes = Counter(row.get("outcome") for row in rows)
    skipped = [row.get("testName") for row in rows if row.get("outcome") == "NotExecuted"]
    expected = SKIPS if suite == "Abp.Tests" else set()
    summaries = root.findall("./{*}ResultSummary/{*}Counters")
    summary = summaries[0] if len(summaries) == 1 else None
    passed = outcomes["Passed"]
    if (not passed or passed + len(skipped) != len(rows) or Counter(skipped) != Counter(expected)
            or summary is None or summary.get("notExecuted") not in {"0", str(len(skipped))}
            or any(summary.get(key) != str(value) for key, value in
                (("passed", passed), ("executed", passed), ("failed", 0), ("total", len(rows))))):
        raise ValueError(f"{suite} 测试结果不符 {outcomes}，跳过 {skipped}，见 {path}")
    return {"passed": passed, "skipped": skipped, "trx": path.name}


def source_graph(repo, name):
    assets = json.loads((repo / "src" / name / "obj/project.assets.json").read_text())
    refs = assets["project"]["restore"]["frameworks"]["net10.0"]["projectReferences"]
    extension = repo / "src/Abp.Extension/Abp.Extension.csproj"
    libraries = {key.split("/")[0]: data["type"] for key, data in assets["targets"]["net10.0"].items()}
    if str(extension) not in refs or libraries.get("Du.Abp.Extension") != "project":
        raise ValueError(f"{name} 未直接引用同树 Abp.Extension")
    if name == "Abp.SqlSugar":
        drivers = {"SqlSugarCoreNoDrive", "Microsoft.Data.Sqlite", "Microsoft.Data.SqlClient", "Npgsql"}
        if (drivers - libraries.keys() or "SqlSugarCore" in libraries
                or any("oscar" in item.lower() for item in libraries)):
            raise ValueError("SqlSugar 未按 NoDrive 和显式驱动还原")
    return {"references": [Path(p).stem for p in refs], "packages": sorted(assets["targets"]["net10.0"])}


def verify(out, report, cache):
    work = out / "src"
    home = out / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), NUGET_PACKAGES=str(cache),
               NUGET_HTTP_CACHE_PATH=str(home / "http"), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")

    def run(name, *args):
        command = ["dotnet", *args]
        log = out / f"{len(report['commands']):02d}-{name}-{Path(args[0]).stem}.log"
        entry = {"cwd": name, "command": command, "log": log.name}
        report["commands"].append(entry)
        print(name, *command, flush=True)
        start = time.monotonic()
        with log.open("xb") as stream:
            code = subprocess.call(command, cwd=work / name, stdout=stream, stderr=subprocess.STDOUT, env=env)
        entry["seconds"] = round(time.monotonic() - start, 2)
        entry["exit"] = code
        if code:
            raise ValueError(f"{name} 退出 {code}，见 {log}")
        return log

    for name in REPOS:
        actual = run(name, "--version").read_text().strip()
        report["sdk"][name] = actual
        check_sdk(work / name, actual)
    report["runtimes"] = run(CLASSIC, "--list-runtimes").read_text().splitlines()
    projects = classic_projects(work / CLASSIC)

    def build(name, project):
        options = list(BUILD)
        if Path(project).stem in SOURCE:
            options.append("-p:DuMaintenanceSource=true")
        run(name, "restore", project, *options)
        run(name, "build", project, "-c", "Release", "--no-restore", *options)

    def assembly(repo, project, target):
        path = work / repo / "src" / project / "bin/Release" / target / f"{project}.dll"
        if not path.stat().st_size:
            raise ValueError(f"空产物 {path}")
        fingerprint = digest(path)
        report["assemblies"][str(path.relative_to(work))] = fingerprint
        return fingerprint

    build(CLASSIC, "Abp.sln")
    for name in EXTRA:
        build(CLASSIC, f"src/{name}/{name}.csproj")
    for name in SOURCE:
        report["graphs"][name] = source_graph(work / CLASSIC, name)
    for name in projects:
        assembly(CLASSIC, name, "net9.0" if name == "Abp.Web.Resources" else "net10.0")
    for suite in SUITES:
        trx = out / f"{suite}.trx"
        run(CLASSIC, "test", f"test/{suite}/{suite}.csproj", "-c", "Release", "--no-build", "--no-restore",
            "--results-directory", str(out), "--logger", f"trx;LogFileName={trx.name}")
        report["tests"][suite] = trx_result(trx, suite)
    for name in MAPPERS:
        build(name, "maintenance/Check.csproj")
        expected = assembly(name, name, "net8.0")
        folder = Path("maintenance/bin/Release/net10.0")
        if digest(work / name / folder / f"{name}.dll") != expected:
            raise ValueError(f"{name} 探针目录的程序集与当次产物不一致")
        log = run(name, str(folder / "Check.dll"))
        report["tests"][name] = {"log": log.name}

    for action in ("restore", "build"):
        actual = [(c["cwd"], c["command"][2]) for c in report["commands"] if c["command"][1] == action]
        expected = [(CLASSIC, "Abp.sln"), *((CLASSIC, f"src/{p}/{p}.csproj") for p in EXTRA),
                    *((p, "maintenance/Check.csproj") for p in MAPPERS)]
        if Counter(actual) != Counter(expected):
            raise ValueError(f"{action} 入口缺失或重复 {actual}")
    if set(report["tests"]) != set((*SUITES, *MAPPERS)):
        raise ValueError("必需测试缺失")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="尚不存在的独占目录")
    parser.add_argument("--package-cache", type=Path, help="复用本次验证专属 NuGet 包缓存，默认使用新目录")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--include-changes", action="store_true", help="含已核对的子仓改动和未忽略的新文件")
    mode.add_argument("--snapshot", nargs=2, metavar=("ZIP", "SHA256"), help="复跑受信任的源码快照")
    args = parser.parse_args()
    out = args.output.resolve()
    if any(out.is_relative_to(ROOT / name) for name in REPOS):
        parser.error("输出目录不能位于被验子仓中")
    out.mkdir(parents=True, mode=0o700)
    start = time.monotonic()
    report = {"platform": platform.platform(), "arch": platform.machine(), "sdk": {}, "commands": [],
              "assemblies": {}, "tests": {}, "graphs": {}, "passed": False, "excluded": [LEGACY, "Windows PR", "托管 CI"]}
    try:
        if args.snapshot:
            path, expected = Path(args.snapshot[0]), args.snapshot[1]
        else:
            path = out / "input.zip"
            snapshot(path, args.include_changes)
            expected = digest(path)
        report["snapshot_sha256"] = expected
        report["input"] = unpack(path, expected, out / "src")
        cache = args.package_cache.resolve() if args.package_cache else out / "packages"
        report["reused_cache"] = cache.exists()
        verify(out, report, cache)
        report["passed"] = True
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, BadZipFile, ET.ParseError) as error:
        report["error"] = str(error)
        print(error, file=sys.stderr)
    report["seconds"] = round(time.monotonic() - start, 2)
    report["tests_not_passed"] = sorted(set((*SUITES, *MAPPERS)) - set(report["tests"]))
    report["tests_not_run"] = sorted(
        suite for suite in report["tests_not_passed"]
        if not any((cmd["cwd"] == suite and cmd["command"][1].endswith("/Check.dll"))
                   or (cmd["command"][1] == "test" and Path(cmd["command"][2]).stem == suite)
                   for cmd in report["commands"]))
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
