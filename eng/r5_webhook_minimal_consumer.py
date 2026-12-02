"""用独立冷缓存记录 Webhook 公开最小消费者的还原、升级和实载。"""

import argparse
from hashlib import sha256 as hash_bytes
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zipfile import ZipFile

from r3_web_host import package_hashes
from r5_webhook_candidate import FRAMEWORK, isolated_env, nuget_config, write_json
from r5_webhook_consumer import graph_packages, public_arguments, public_binding, selected_downloads
from r5_webhook_release_batch import verify_batch
from verify import ROOT, VerificationError, read_json, require, sha256


CORE = "Du.Abp"
WEB = "Du.Abp.AspNetCore"
ADAPTER = "Du.Abp.AutoMapper"
LOG = "Du.Abp.Castle.Log4Net"
TARGETS = ("net9.0", "net10.0")
KINDS = {"core": (CORE,), "web": (WEB,), "pair": (CORE, WEB)}
NEW = "10.5.4"
PROBE = ROOT / "eng/r5-webhook-consumer-probe/Program.cs"


def input_files(root, tfm, reference, *, central=False):
    web = WEB in reference
    constants = "<DefineConstants>WITH_WEB</DefineConstants>" if web else ""
    framework = '<FrameworkReference Include="Microsoft.AspNetCore.App" />' if web else ""
    declarations = []
    for package, version in reference.items():
        value = "" if central else f' Version="[{version}]"'
        declarations.append(f'<PackageReference Include="{package}"{value} />')
    project = root / "Probe.csproj"
    project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
                       f'<TargetFramework>{tfm}</TargetFramework><OutputType>Exe</OutputType>'
                       f'<ImplicitUsings>enable</ImplicitUsings><Nullable>enable</Nullable>{constants}'
                       f'</PropertyGroup><ItemGroup>{framework}{"".join(declarations)}</ItemGroup></Project>\n')
    if central:
        versions = "".join(f'<PackageVersion Include="{name}" Version="[{version}]" />'
                           for name, version in reference.items())
        (root / "Directory.Packages.props").write_text(
            '<Project><PropertyGroup><ManagePackageVersionsCentrally>true</ManagePackageVersionsCentrally>'
            f'</PropertyGroup><ItemGroup>{versions}</ItemGroup></Project>\n')
    return project


def record_process(label, args, root, env):
    write_json(root / f"{label}.command.json", {"cwd": str(root), "argv": [str(arg) for arg in args]})
    log = root / f"{label}.log"
    with log.open("wb") as output, subprocess.Popen(args, cwd=root, env=env, stdout=output,
                                                   stderr=subprocess.STDOUT) as process:
        try:
            code = process.wait(timeout=210)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise
        write_json(root / f"{label}.exit.json", {"pid": process.pid, "exit": code})
        return process.pid, code, log


def assets(graph, tfm, cache, known, expected_source):
    require(set(graph["targets"]) == {tfm} and {Path(key) for key in graph["packageFolders"]} == {cache},
            "最小消费者的目标或冷缓存根不同")
    result = {}
    for name, (key, target) in graph_packages(graph, tfm).items():
        if not name.startswith("Du."):
            continue
        version = key.split("/")[1]
        require((name, version) in known, f"最小消费者解析了未登记的维护包：{key}")
        raw = graph["libraries"][key]
        proof = known[name, version]
        hashes = package_hashes(cache, key, raw["path"], expected_source)
        digest = hashes["archive"]["sha256"]
        require(hashes["contentSha512"] == raw["sha512"] and digest == proof["archiveSha256"],
                f"{key} 缓存签后归档摘要不同")
        paths = {}
        with ZipFile(cache / hashes["archive"]["path"]) as archive:
            for stage in ("compile", "runtime"):
                paths[stage] = {}
                for member in target.get(stage, {}):
                    if not member.endswith(".dll"):
                        continue
                    expected = proof["members"][member]
                    require(sha256(cache / raw["path"] / member) == expected == hash_bytes(archive.read(member)).hexdigest(),
                            f"{key} {stage} DLL 与冻结成员不同")
                    paths[stage][member] = expected
        result[name] = {"version": version, "archiveSha256": digest, "source": hashes["source"],
                        "assets": paths, "dependencies": target.get("dependencies", {})}
    return result


def phase(root, tfm, refs, known, config, *, central=False, permissive=False, expected_code=None,
          expected_source=None, build=True, expected_core=None, project_root=None):
    root.mkdir()
    work = root / "cold"
    work.mkdir()
    env = isolated_env(work)
    env.pop("DU_R5_CONTROLLED_RECEIVER", None)
    env.pop("DU_R5_CONTROLLED_DENIED_RECEIVER", None)
    # 只使用独立空缓存及显式配置。
    write_json(root / "cold-caches.json", {key: {"path": env[key], "empty": not any(Path(env[key]).iterdir())}
                                          for key in ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH",
                                                      "NUGET_PLUGINS_CACHE_PATH", "DOTNET_CLI_HOME")})
    project_root = project_root or root
    project_root.mkdir(exist_ok=True)
    shutil.copyfile(FRAMEWORK / "global.json", project_root / "global.json")
    shutil.copyfile(PROBE, project_root / "Program.cs")
    project = input_files(project_root, tfm, refs, central=central)
    if project_root != root:
        shutil.copyfile(project, root / project.name)
        if central:
            shutil.copyfile(project_root / "Directory.Packages.props", root / "Directory.Packages.props")
    paths = [f"-p:BaseIntermediateOutputPath={root / 'obj'}/", f"-p:BaseOutputPath={root / 'bin'}/"]
    source = root / "NuGet.Config"
    if config:
        shutil.copyfile(config, source)
    else:
        nuget_config(source, [])
    dotnet = os.getenv("DOTNET", "dotnet")
    warning = ["-p:TreatWarningsAsErrors=false", "-p:WarningsAsErrors=", "-p:WarningsNotAsErrors=NU1605"] if permissive else []
    if expected_code in ("NU1608", "NU1107"):
        warning = ["-p:WarningsAsErrors=NU1608"]
    _, restore, log = record_process("restore", [dotnet, "restore", str(project), "--configfile", str(source),
                                      "--no-http-cache", "--disable-build-servers", "-v:n", *paths, *warning], root, env)
    codes = sorted(set(re.findall(r"\bNU\d{4}\b", log.read_text(errors="replace"))))
    report = {"restoreExit": restore, "diagnostics": codes, "references": refs, "central": central, "project": str(project)}
    write_json(root / "observation.json", report)
    if expected_code:
        require(expected_code in codes, f"{tfm} 缺少诊断 {expected_code}，实为 {codes}")
    if restore:
        require(expected_code and not permissive, f"{tfm} 还原退出 {restore}，详见 {log}")
        return report
    graph = read_json(root / "obj/project.assets.json")
    references = graph["project"]["frameworks"][tfm]["dependencies"]
    for name, version in refs.items():
        ref = references[name]
        require(ref["version"] in (f"[{version}]", f"[{version}, {version}]")
                and bool(ref.get("versionCentrallyManaged")) == central, f"{tfm} {name} 生效精确引用不同")
    packages = assets(graph, tfm, Path(env["NUGET_PACKAGES"]), known, expected_source)
    report["packages"] = packages
    if not build:
        write_json(root / "observation.json", report)
        return report
    path = root / "bin/Release" / tfm
    _, code, log = record_process("build", [dotnet, "build", str(project), "-c", "Release", "--no-restore",
                                          "--disable-build-servers", "-p:UseSharedCompilation=false", *paths, *warning], root, env)
    require(code == 0, f"{tfm} 构建失败，详见 {log}")
    for name, row in packages.items():
        for member, digest in row["assets"]["runtime"].items():
            require(sha256(path / Path(member).name) == digest, f"{name} Release DLL 不符")
    pid, code, log = record_process("process", [dotnet, str(path / "Probe.dll")], root, env)
    runtime, = [json.loads(line) for line in log.read_text().splitlines() if line.startswith('{"pid"')]
    require(runtime["pid"] == pid, "运行加载记录与进程 PID 不同")
    loaded = {}
    for item in runtime["assemblies"]:
        name = f"Du.{item['name']}"
        asset = path / (item["name"] + ".dll")
        require(Path(item["path"]).resolve() == asset.resolve()
                and item["sha256"] in packages[name]["assets"]["runtime"].values()
                and sha256(asset) == item["sha256"], f"{name} 进程加载 DLL 不符")
        loaded[name] = item
    require(set(loaded) == ({CORE, WEB} if WEB in refs else {CORE}), "实际加载维护 DLL 集合不同")
    version = packages[CORE]["version"]
    require(version == expected_core and runtime["corePolicyPresent"] == (version == NEW), "核心实际图或实载并未升级")
    if permissive:
        require(code == 3 and runtime["failure"]["TypeName"] == "Abp.Webhooks.WebhookOutboundHttpHandler",
                "锁住旧核心时缺少进程实载或类型错误证据")
    else:
        require(code == 0 and runtime["failure"] is None, f"{tfm} 运行异常，详见 {log}")
    report.update(process=runtime, processExit=code, coreUpgraded=(version == NEW))
    write_json(root / "observation.json", report)
    return report


def known_packages(batch, downloads):
    records = {}
    for name, row in batch["packages"].items():
        baseline = row["publicBaseline"]
        records[name, baseline["version"]] = {"archiveSha256": baseline["sha256"], "members": baseline["members"]}
        main = row["main"]
        records[name, main["version"]] = {"archiveSha256": downloads[name]["downloadSha256"], "members": main["members"]}
    return records


def run_cases(output, batch, known, *, config=None, source, target, diagnostics_only=False):
    old = {name: row["publicBaseline"]["version"] for name, row in batch["packages"].items()}
    for tfm in target:
        def run(label, references, **options):
            return phase(output / f"{tfm}-{label}", tfm, references, known, config,
                         expected_source=source, **options)

        if not diagnostics_only:
            for kind, ids in KINDS.items():
                run(f"{kind}-install", dict.fromkeys(ids, NEW), expected_core=NEW)
                project_root = output / f"{tfm}-{kind}-upgrade-project"
                run(f"{kind}-upgrade-before", {name: old[name] for name in ids}, expected_core=old[CORE],
                    project_root=project_root)
                run(f"{kind}-upgrade-after", dict.fromkeys(ids, NEW), expected_core=NEW, project_root=project_root)
        run("diag-old-core", {WEB: NEW, CORE: old[CORE]}, expected_code="NU1605", build=False)
        run("diag-old-core-permitted", {WEB: NEW, CORE: old[CORE]}, expected_code="NU1605",
            permissive=True, expected_core=old[CORE])
        run("diag-old-adapter", {CORE: NEW, ADAPTER: old[ADAPTER]}, expected_code="NU1608", build=False)
        run("diag-old-log", {LOG: old[LOG], WEB: NEW}, expected_code="NU1107", build=False)
        run("diag-core-fixed", {WEB: NEW, CORE: NEW}, expected_core=NEW)
        run("diag-adapter-fixed", {CORE: NEW, ADAPTER: NEW}, expected_core=NEW)
        run("diag-log-fixed", {WEB: NEW, LOG: NEW}, expected_core=NEW)
        project_root = output / f"{tfm}-cpm-project"
        run("cpm-before", {CORE: old[CORE], WEB: old[WEB]}, central=True, expected_core=old[CORE],
            project_root=project_root)
        run("cpm-after", {CORE: NEW, WEB: NEW}, central=True, expected_core=NEW, project_root=project_root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=lambda value: Path(value).resolve())
    parser.add_argument("output", type=lambda value: Path(value).resolve())
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--tfm", choices=TARGETS, action="append")
    parser.set_defaults(formal=True)
    public_arguments(parser)
    args = parser.parse_args()
    try:
        downloads = selected_downloads(args, args.batch, args.manifest_sha256)
        require(downloads, "需要独立签后下载登记")
        batch = verify_batch(args.batch, args.manifest_sha256)
        args.output.mkdir()
        write_json(args.output / "inputs.json", public_binding(args))
        run_cases(args.output, batch, known_packages(batch, downloads),
                  source=batch["publicBaseline"]["packageSource"], target=args.tfm or TARGETS)
    except (KeyError, ValueError, OSError, VerificationError, subprocess.SubprocessError) as error:
        print(f"公开最小消费者核验失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
