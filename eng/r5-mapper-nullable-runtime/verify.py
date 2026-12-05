#!/usr/bin/env python3
"""冷还原公开引擎，核对签后实物并登记两例正常映射。"""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from zipfile import BadZipFile, ZipFile


SOURCE = Path(__file__).resolve().parent
PACKAGE = "Du.AutoMapper"
VERSION = "14.0.1"
ASSET = "lib/net8.0/AutoMapper.dll"
RELEASE = Path("consumer/bin/Release/net10.0")
FROZEN_IDENTITY = {
    "sdk": "10.0.404",
    "source": "https://api.nuget.org/v3/index.json",
    "archiveSha256": "e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4",
    "signedMemberCount": 10,
    "repositoryCertificateSha256": "1F4B311D9ACC115C8DC8018B5A49E00FCE6DA8E2855F9F014CA6F34570BC482D",
    "selectedAsset": ASSET,
    "selectedAndLoadedSha256": "1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0",
}
FROZEN_ASSEMBLY = {
    "Context": "Default",
    "FullName": "AutoMapper, Version=14.0.0.0, Culture=neutral, PublicKeyToken=be96cd2c38ef1005",
    "ModuleVersionId": "7d2c06ed-166c-410e-9f1d-382f6a68c612",
    "Sha256": FROZEN_IDENTITY["selectedAndLoadedSha256"],
}
FROZEN_DEVIATION = {
    "Stage": "MapperConfiguration",
    "HasResult": False,
    "Value": None,
    "ExceptionType": "System.ArgumentException",
}
INPUTS = (("1", 1), (None, None))
PACKAGE_GRAPH = {
    f"{PACKAGE}/{VERSION}": {"Microsoft.Extensions.Options": "8.0.0"},
    "Microsoft.Extensions.Options/8.0.0": {
        "Microsoft.Extensions.DependencyInjection.Abstractions": "8.0.0",
        "Microsoft.Extensions.Primitives": "8.0.0",
    },
    "Microsoft.Extensions.DependencyInjection.Abstractions/8.0.0": {},
    "Microsoft.Extensions.Primitives/8.0.0": {},
}
EVIDENCE_ERRORS = (OSError, ValueError, KeyError, TypeError, BadZipFile)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_object(path):
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"{path}：{error}") from error
    require(isinstance(document, dict), f"{path}：需要 JSON 对象，实际为 {type(document).__name__}")
    return document


def check_fields(actual, expected, label):
    require(isinstance(actual, dict), f"{label} 需要 JSON 对象")
    for field, value in expected.items():
        require(field in actual, f"{label}.{field} 缺失")
        found = actual[field]
        require(type(found) is type(value) and found == value,
                f"{label}.{field} 预期 {value!r}，实测 {found!r}")


def check_graph(target):
    require(isinstance(target, dict) and target.keys() == PACKAGE_GRAPH.keys(), "packageGraph 包闭包不符")
    for name, dependencies in PACKAGE_GRAPH.items():
        label = f"packageGraph[{name}]"
        entry = target[name]
        check_fields(entry, {"type": "package"}, label)
        require(entry.get("dependencies", {}) == dependencies, f"{label} 依赖不符")
    engine = target[f"{PACKAGE}/{VERSION}"]
    for field in ("compile", "runtime"):
        assets = engine.get(field)
        require(isinstance(assets, dict) and list(assets) == [ASSET], f"packageGraph 引擎 {field} 资产不符")


def check_receipt(receipt, *, frozen=False):
    check_fields(receipt, FROZEN_IDENTITY, "回执")
    for field in ("manifestSha256", "assetsFileSha256"):
        value = receipt.get(field)
        require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value), f"回执.{field} 缺失或无效")
    check_graph(receipt.get("packageGraph"))
    observed = receipt.get("process")
    check_fields(observed, {
        "TargetFrameworkName": ".NETCoreApp,Version=v10.0", "RuntimeVersion": "10.0.15",
    }, "process")
    pid = observed.get("ProcessId")
    require(type(pid) is int and pid > 0, "process.ProcessId 缺失或无效")
    for field in ("OSDescription", "OSArchitecture", "ProcessArchitecture", "RuntimeIdentifier",
                  "FrameworkDescription", "CoreLib"):
        value = observed.get(field)
        require(isinstance(value, str) and value.strip(), f"process.{field} 缺失或无效")
    loaded = observed.get("Loaded")
    require(isinstance(loaded, list) and len(loaded) == 1, "process.Loaded 必须记录唯一一份实载 AutoMapper")
    check_fields(loaded[0], FROZEN_ASSEMBLY, "process.Loaded[0]")
    location = loaded[0].get("Location")
    require(isinstance(location, str) and Path(location).is_absolute()
            and Path(location).parts[-(len(RELEASE.parts) + 1):] == (RELEASE / "AutoMapper.dll").parts,
            "process.Loaded[0].Location 不是消费者 Release 目录中的 AutoMapper.dll")

    cases = observed.get("Cases")
    require(isinstance(cases, list) and len(cases) == len(INPUTS), "process.Cases 必须包含两例结果")
    for case, (input_value, expected_value) in zip(cases, INPUTS):
        label = f"输入 {input_value!r}"
        check_fields(case, {"Input": input_value, "Expected": expected_value}, label)
        for field in ("Stage", "HasResult", "Value", "Matches", "ExceptionType", "Exception"):
            require(field in case, f"{label}.{field} 缺失")
        stage, has_result, value = case["Stage"], case["HasResult"], case["Value"]
        exception_type, exception = case["ExceptionType"], case["Exception"]
        require(type(has_result) is bool and (value is None or type(value) is int), f"{label} 目的实例或值无效")
        if has_result:
            require(stage == "ReadDestination" and exception_type is None and exception is None,
                    f"{label} 取得目的实例时的阶段或异常无效")
        else:
            require(stage in ("MapperConfiguration", "CreateMapper", "Map", "ReadDestination") and value is None,
                    f"{label} 无目的实例时的阶段或实际值无效")
            require(isinstance(exception_type, str) and exception_type.strip()
                    and isinstance(exception, str) and exception.split("\n", 1)[0].partition(":")[0] == exception_type,
                    f"{label} 缺少完整异常或异常类型与原文不一致")
        check_fields(case, {"Matches": has_result and value == expected_value}, label)
        if frozen:
            check_fields(case, FROZEN_DEVIATION, label)
    code = int(not all(case["Matches"] for case in cases))
    check_fields(receipt, {"businessExit": code}, "回执")
    return code


def main(output):
    manifest_path = SOURCE.parents[1] / "docs/maintenance/r5-webhook-public-evidence/package-evidence.json"

    output.mkdir(parents=True, exist_ok=False)
    manifest = output / manifest_path.name
    shutil.copy2(manifest_path, manifest)
    release = read_object(manifest)
    nuget = FROZEN_IDENTITY["source"]
    check_fields(release, {"nugetSource": nuget}, manifest.name)
    packages = release.get("packages")
    require(isinstance(packages, dict), f"{manifest.name}.packages 需要 JSON 对象")
    package = packages.get(PACKAGE)
    archive_expected = FROZEN_IDENTITY["archiveSha256"]
    check_fields(package, {"version": VERSION, "downloadSha256": archive_expected,
                           "frozenMainSha256": archive_expected}, PACKAGE)
    members = package.get("signedMembers")
    require(isinstance(members, dict) and len(members) == FROZEN_IDENTITY["signedMemberCount"],
            f"{PACKAGE}.signedMembers 缺失或成员数量不符")
    check_fields(members, {ASSET: FROZEN_IDENTITY["selectedAndLoadedSha256"]}, f"{PACKAGE}.signedMembers")
    repo = package.get("repositorySignature")
    cert = FROZEN_IDENTITY["repositoryCertificateSha256"]
    check_fields(repo, {"repository": nuget, "certificateSha256": cert.lower()},
                 f"{PACKAGE}.repositorySignature")
    owners = repo.get("owners")
    require(isinstance(owners, list) and owners and all(isinstance(owner, str) and owner.strip() for owner in owners),
            f"{PACKAGE}.repositorySignature.owners 缺失或无效")

    project = output / "consumer"
    project.mkdir()
    for name in ("Consumer.csproj", "global.json", "NuGet.Config", "Program.cs"):
        shutil.copy2(SOURCE / name, project)

    cache = output / "cache"
    env = os.environ.copy()
    for key in ("NUGET_FALLBACK_PACKAGES", "RestoreSources", "RestoreAdditionalProjectSources",
                "MSBuildSDKsPath", "DOTNET_ROLL_FORWARD", "DOTNET_STARTUP_HOOKS", "DOTNET_ADDITIONAL_DEPS"):
        env.pop(key, None)
    isolated = {
        "DOTNET_CLI_HOME": cache / "dotnet",
        "NUGET_PACKAGES": cache / "packages",
        "NUGET_HTTP_CACHE_PATH": cache / "http",
        "NUGET_SCRATCH": cache / "scratch",
        "NUGET_PLUGINS_CACHE_PATH": cache / "plugins",
    }
    for key, path in isolated.items():
        path.mkdir(parents=True)
        env[key] = str(path)
    env.update(DOTNET_CLI_UI_LANGUAGE="en-US", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true", DOTNET_ADD_GLOBAL_TOOLS_TO_PATH="0",
               DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_NUGET_SIGNATURE_VERIFICATION="true",
               MSBUILDDISABLENODEREUSE="1")
    (output / "empty-caches.json").write_text(json.dumps({
        key: list(os.listdir(path)) for key, path in isolated.items()
    }, indent=2) + "\n")

    def run(label, *args, allowed=(0,)):
        command = ["dotnet", *args]
        (output / f"{label}.command").write_text(f"{project}\n{shlex.join(command)}\n")
        started = datetime.now(timezone.utc)
        stdout = output / f"{label}.out"
        with stdout.open("w") as out, (output / f"{label}.err").open("w") as err:
            try:
                code = subprocess.run(command, cwd=project, env=env, stdout=out, stderr=err,
                                      timeout=120, check=False).returncode
            except subprocess.TimeoutExpired:
                code = 124
        (output / f"{label}.exit").write_text(f"{code}\n")
        (output / f"{label}.time").write_text(f"{started.isoformat()}\n{datetime.now(timezone.utc).isoformat()}\n")
        require(code in allowed, f"{label} 退出 {code}，详见 {output}")
        return code, stdout.read_text()

    run("sdk", "--info")
    _, sdk = run("sdk-version", "--version")
    run("restore", "restore", "Consumer.csproj", "--configfile", "NuGet.Config", "--force",
        "--no-http-cache", "--disable-build-servers", "--verbosity", "normal")
    graph_path = project / "obj/project.assets.json"
    graph = read_object(graph_path)
    require([Path(folder) for folder in graph["packageFolders"]] == [isolated["NUGET_PACKAGES"]]
            and list(graph["project"]["restore"]["sources"]) == [nuget], "还原源或包缓存路径不符")
    direct = graph["project"]["frameworks"]["net10.0"]["dependencies"]
    require(list(direct) == [PACKAGE]
            and direct[PACKAGE]["version"] in (f"[{VERSION}]", f"[{VERSION}, {VERSION}]"), "直接包或精确版本不符")
    target = graph["targets"]["net10.0"]
    check_graph(target)

    package_dir = isolated["NUGET_PACKAGES"] / PACKAGE.lower() / VERSION
    metadata_path = package_dir / ".nupkg.metadata"
    metadata = read_object(metadata_path)
    require(metadata["source"] == nuget, "所还原包的元数据源不符")
    archive = package_dir / f"{PACKAGE.lower()}.{VERSION}.nupkg"
    archive_sha = digest(archive)
    require(archive_sha == archive_expected, "签后归档 SHA-256 不符")
    with ZipFile(archive) as zipped:
        signed_members = {name: sha256(zipped.read(name)).hexdigest() for name in zipped.namelist()}
    require(signed_members == members, "签后归档成员或 SHA-256 不符")
    _, signature = run("verify", "nuget", "verify", str(archive), "--all",
                       "--certificate-fingerprint", cert, "--verbosity", "detailed")
    require(all(marker in signature for marker in ("Signature type: Repository", cert,
                                                   nuget, *owners, "Successfully verified")), "仓库签名不符")
    shutil.copy2(archive, output / archive.name)
    shutil.copy2(metadata_path, output / "nupkg.metadata.json")

    run("build", "build", "Consumer.csproj", "-c", "Release", "--no-restore", "--disable-build-servers")
    release_dir = output / RELEASE
    release_dll = release_dir / "AutoMapper.dll"
    dll_sha = digest(release_dll)
    require(digest(package_dir / ASSET) == signed_members[ASSET] == dll_sha, "所选或 Release DLL 不符")
    code, _ = run("map", "exec", str(release_dir / "Consumer.dll"), allowed=(0, 1))
    observed = read_object(output / "map.out")

    receipt = {
        "sdk": sdk.strip(), "source": nuget, "archiveSha256": archive_sha,
        "signedMemberCount": len(signed_members), "repositoryCertificateSha256": cert,
        "selectedAsset": ASSET, "selectedAndLoadedSha256": dll_sha,
        "manifestSha256": digest(manifest), "assetsFileSha256": digest(graph_path),
        "packageGraph": target, "process": observed, "businessExit": code,
    }
    check_receipt(receipt)
    require(Path(observed["Loaded"][0]["Location"]) == release_dll, "process.Loaded[0].Location 与本轮输出不符")
    temporary = output / "receipt.json.tmp"
    temporary.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "receipt.json")
    return code


def compare(output):
    passed = True
    first_batch = None
    for label in ("first", "repeat"):
        try:
            receipt = read_object(output / label / "receipt.json")
            code = check_receipt(receipt, frozen=True)
            status_path = output / f"{label}.exit"
            status = status_path.read_text().strip()
            require(status == str(code), f"{status_path} 预期 {code}，实测 {status!r}")
            # 使用采集时的轮次目录，整批证据搬移后仍可比较。
            location = Path(receipt["process"]["Loaded"][0]["Location"])
            original_round = location.parents[len(RELEASE.parts)]
            require(original_round.name == label,
                    f"process.Loaded[0].Location 预期采集轮次 {label!r}，"
                    f"实测 {original_round.name!r}（{location}）")
            original_batch = original_round.parent
            if label == "first":
                first_batch = original_batch
            elif first_batch is not None:
                require(original_batch == first_batch,
                        f"process.Loaded[0].Location 的原始输出根与 first 不符，"
                        f"first 为 {first_batch}，{label} 为 {original_batch}")
        except EVIDENCE_ERRORS as error:
            print(f"{label}：{error}", file=sys.stderr)
            passed = False
        else:
            print(f"{label}：签后身份和两例旧版偏差均与冻结预期一致")
    return 0 if passed else 2


def repeat(output):
    output.mkdir(parents=True, exist_ok=False)
    for label in ("first", "repeat"):
        command = [sys.executable, "-B", str(Path(__file__).resolve()), str(output / label)]
        (output / f"{label}.command").write_text(f"{Path.cwd()}\n{shlex.join(command)}\n", encoding="utf-8")
        with (output / f"{label}.out").open("wb") as out, (output / f"{label}.err").open("wb") as err:
            code = subprocess.run(command, stdout=out, stderr=err, check=False).returncode
        (output / f"{label}.exit").write_text(f"{code}\n")
    status = compare(output)
    (output / "compare.exit").write_text(f"{status}\n")
    return status


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--repeat", action="store_true", help="独立执行两轮并复核冻结旧版基线")
    mode.add_argument("--compare", action="store_true", help="复核已有两轮回执与退出码")
    parser.add_argument("output", type=Path, help="证据目录，执行新还原时该目录须尚不存在")
    args = parser.parse_args()
    try:
        output = args.output.resolve()
        if args.compare:
            return compare(output)
        if args.repeat:
            return repeat(output)
        return main(output)
    except EVIDENCE_ERRORS as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(cli())
