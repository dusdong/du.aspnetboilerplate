"""以固定 InterceptionDemo 的原版和正式冻结候选执行现有探针。"""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from r3_template_net9_packages import normalized_range
from r3_web_host import package_hashes
from r5_webhook_candidate import FRAMEWORK, file_hash, git, isolated_env, nuget_config, run, write_json
from r5_webhook_release_batch import verify_batch
from verify import ROOT, VerificationError, require


SAMPLES = ROOT / "aspnetboilerplate-samples"
PREFIX = "InterceptionDemo/aspnet-core"
CORE = "src/InterceptionDemo.Core/InterceptionDemo.Core.csproj"
PROBE = "validation/InterceptionProbe"
ROOTS = ("Du.Abp.AutoMapper", "Du.Abp.ZeroCore.EntityFrameworkCore")


def frozen_closure(frozen, tfm):
    found = set()
    pending = list(ROOTS)
    while pending:
        name = pending.pop()
        if name in found:
            continue
        found.add(name)
        groups = frozen[name]["internalDependencies"]
        pending.extend(groups.get(tfm, groups.get("net9.0", {})))
    return found


def execute(label, target, work, args, manifest):
    candidate = label == "candidate"
    target.mkdir()
    commit = manifest["publicBaseline"]["samplesCommit"]
    with subprocess.Popen(["git", "-C", SAMPLES, "archive", commit, PREFIX], stdout=subprocess.PIPE) as archive:
        subprocess.run(["tar", "-xf", "-", "-C", work], stdin=archive.stdout, check=True)
        archive.stdout.close()
        require(archive.wait() == 0, "固定 Samples 对象导出失败")
    source = work / PREFIX
    core = source / CORE
    before = core.read_text()
    packages = manifest["packages"]
    tfm = "net10.0" if candidate else "net8.0"
    refs = {}
    if candidate:
        after = before
        for name in ROOTS:
            public = packages[name]["publicBaseline"]["version"]
            version = packages[name]["main"]["version"]
            old = f'Include="{name}" Version="[{public}]"'
            require(after.count(old) == 1, f"固定样例的 {name} 前像不符")
            refs[name] = version
            after = after.replace(old, f'Include="{name}" Version="[{version}]"')
        core.write_text(after)
    (target / "Core.before.csproj").write_text(before)
    shutil.copyfile(core, target / "Core.csproj")
    expected_cases = re.findall(r'^    "(INT-\d{2}-[a-z-]+)"', (source / PROBE / "Program.cs").read_text(), re.M)
    require(len(expected_cases) == len(set(expected_cases)) == 10, "固定探针的十项清单不符")
    code = {name: file_hash(source / PROBE / name) for name in ("Program.cs", "ProbeSupport.cs", "InterceptionProbe.csproj")}
    folders = []
    if candidate:
        for folder, carry in (("candidates", False), ("carry", True)):
            folders.append((folder, args.batch / folder, [name for name, row in packages.items()
                                                         if (row["kind"] == "public-carry") == carry]))
    config = target / "NuGet.Config"
    third_party = args.third_party or manifest["publicBaseline"]["packageSource"]
    nuget_config(config, folders, third_party)
    env = isolated_env(work)
    env["DOTNET_ROLL_FORWARD"] = "LatestPatch"
    write_json(target / "cold-caches.json", {key: {"path": env[key], "empty": not any(Path(env[key]).iterdir())}
               for key in ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH", "NUGET_PLUGINS_CACHE_PATH", "DOTNET_CLI_HOME")})
    shutil.copyfile(FRAMEWORK / "global.json", work / "global.json")
    artifacts = work / "artifacts"
    probe = source / PROBE / "InterceptionProbe.csproj"
    dotnet = os.environ.get("DOTNET", "dotnet")
    runtime = dotnet if candidate or args.original_dotnet is None else args.original_dotnet
    props = ["-p:R5Sample=true"] if candidate else []
    if args.third_party:
        props.append("-p:NuGetAudit=false")
    run(target / "sdk.log", [dotnet, "--info"], cwd=work, env=env)
    run(target / "runtime-list.log", [runtime, "--list-runtimes"], cwd=work, env=env)
    build = [probe, "--artifacts-path", artifacts, "--disable-build-servers", "-p:Configuration=Release", *props]
    run(target / "restore.log", [dotnet, "restore", *build, "--configfile", config, "--no-http-cache", "--force"], cwd=work, env=env)
    run(target / "build.log", [dotnet, "build", *build, "--no-restore", "-p:UseSharedCompilation=false"], cwd=work, env=env)
    graphs = {}
    for name in ("InterceptionDemo.Core", "InterceptionDemo.Application", "InterceptionProbe"):
        graph_path = target / f"{name}.project.assets.json"
        shutil.copyfile(artifacts / "obj" / name / "project.assets.json", graph_path)
        graphs[name] = json.loads(graph_path.read_text())
    graph = graphs["InterceptionProbe"]
    cache = Path(env["NUGET_PACKAGES"])
    require({Path(path) for path in graph["packageFolders"]} == {cache}, "样例实际还原缓存不符")
    if candidate:
        direct = graphs["InterceptionDemo.Core"]["project"]["frameworks"][tfm]["dependencies"]
        actual_refs = {name: normalized_range(row["version"]) for name, row in direct.items()
                       if name.startswith(("Abp", "Du.Abp"))}
        require(actual_refs == {name: normalized_range(f"[{version}]") for name, version in refs.items()},
                "样例正式直接精确引用不符")
    output = artifacts / "bin/InterceptionProbe/release"
    for suffix in ("deps", "runtimeconfig"):
        filename = f"InterceptionProbe.{suffix}.json"
        shutil.copyfile(output / filename, target / filename)
    resolved = {}
    for key, node in graph["targets"][tfm].items():
        if node["type"] != "package":
            continue
        name, version = key.split("/", 1)
        if not (name == "Abp" or name.startswith(("Abp.", "Du.Abp", "Du.AutoMapper"))):
            continue
        info = graph["libraries"][key]
        frozen = packages[name] if candidate else None
        source_name = str((args.batch / frozen["main"]["file"]).parent) if candidate else str(third_party)
        receipt = package_hashes(cache, key, info["path"], source_name)
        require(receipt["contentSha512"] == info["sha512"], f"{key} 缓存和还原图摘要不符")
        archive_path = cache / receipt["archive"]["path"]
        if candidate:
            require(version == frozen["main"]["version"] and receipt["archive"]["sha256"] == frozen["main"]["sha256"],
                    f"{key} 正式归档不符")
        members = {}
        with ZipFile(archive_path) as archive:
            for member in node.get("runtime", {}):
                if not member.endswith(".dll"):
                    continue
                dll = output / Path(member).name
                digest = file_hash(dll)
                require(archive.read(member) == dll.read_bytes(), f"{key} Release 和归档成员不符")
                members[member] = {"sha256": digest, "path": str(dll)}
        resolved[name] = receipt | {"version": version, "runtimeMembers": members}
    require(set(resolved) == frozen_closure(packages, tfm) if candidate else
            resolved.get("Abp", {}).get("version") == "9.0.0", "样例实包闭包不符")
    run(target / "probe.log", [runtime, output / "InterceptionProbe.dll"], cwd=work, env=env)
    lines = (target / "probe.log").read_text().splitlines()
    cases = Counter(row[1] for line in lines if (row := line.split("\t"))[0] == "case" and row[2] == "PASS")
    require(cases == Counter(expected_cases) and lines.count("summary\tpassed=10\tfailed=0\texecuted=10") == 1
            and not any(line.startswith("coverage\t") for line in lines), "十个既有探针场景的执行数或断言不符")
    core_rows = [line.split("\t") for line in lines if line.startswith("assembly\tAbp, ")]
    require(len(core_rows) == 1, "样例核心程序集实载记录缺失或重复")
    (_, core_identity, core_path, core_sha, core_tfm), = core_rows
    core_package = "Du.Abp" if candidate else "Abp"
    member, = resolved[core_package]["runtimeMembers"].values()
    require(core_path == member["path"] and core_sha == member["sha256"], "进程核心程序集实际路径或摘要不符")
    return {"tfm": tfm, "sdkExit": 0, "restoreExit": 0, "buildExit": 0, "probeExit": 0, "cases": cases,
            "probeSources": code, "packages": resolved, "core": {"identity": core_identity, "path": core_path,
            "sha256": core_sha, "assemblyTfm": core_tfm}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=lambda value: Path(value).resolve())
    parser.add_argument("output", type=lambda value: Path(value).resolve())
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--original-dotnet", type=Path, help="用于 net8.0 原版的 .NET 宿主")
    parser.add_argument("--third-party", type=lambda value: Path(value).resolve(), help="已准备的本机第三方包源")
    args = parser.parse_args()
    try:
        manifest = verify_batch(args.batch, args.manifest_sha256)
        commit = manifest["publicBaseline"]["samplesCommit"]
        tree = git(SAMPLES, "rev-parse", f"{commit}:InterceptionDemo").decode().strip()
        args.output.mkdir()
        results = {"samplesCommit": commit, "samplesTree": tree, "manifestSha256": args.manifest_sha256}
        for label in ("original", "candidate"):
            with TemporaryDirectory(prefix=f"r5-interception-{label}-") as scratch:
                results[label] = execute(label, args.output / label, Path(scratch).resolve(), args, manifest)
            write_json(args.output / "results.json", results)
        require(results["original"]["probeSources"] == results["candidate"]["probeSources"], "两侧探针源码不一致")
        print("原版与正式冻结候选各通过十项既有探针场景")
        return 0
    except (VerificationError, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
