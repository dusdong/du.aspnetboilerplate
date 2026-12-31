"""从已取件的公开包生成 NuGet 及符号工具的独立原始回执。"""

import os
from pathlib import Path
import subprocess
from time import monotonic
from zipfile import ZipFile

from prepare_106_stable_packages import CLASSIC, ROOT
from r4_public_release import CONFIG, INSPECTOR, timestamp
from verify import require, sha256
from verify_106_signed_consumption import SDK, write_json

DEBUG_SHA = "8e9eefda741ca2c58fca2fb832c0209803f65b69ddef37b5ac4f560b8ab8acdb"
PROJECT_SHA = "cdd6f0b4e4b9c72196431282fc7f42508e52e0f6a10b88a948a157bbdabd220b"


def environment(work):
    home, tmp = work / "home", work / "tmp"
    home.mkdir()
    tmp.mkdir()
    return {"PATH": os.environ["PATH"], "HOME": str(home), "TMPDIR": str(tmp), "TZ": "UTC",
            "DOTNET_CLI_HOME": str(home), "DOTNET_NOLOGO": "1", "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
            "DOTNET_GENERATE_ASPNET_CERTIFICATE": "0", "DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE": "1",
            "DOTNET_PROCESSOR_COUNT": "1", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
            "MSBUILDDISABLENODEREUSE": "1", "NUGET_PACKAGES": str(home / "packages"),
            "NUGET_HTTP_CACHE_PATH": str(home / "http"), "NUGET_SCRATCH": str(tmp),
            "NUGET_CERT_REVOCATION_MODE": "online"}


def execute(work, env, log, args):
    started = monotonic()
    result = {"command": ["dotnet", *args], "startedAt": timestamp()}
    with log.open("xb") as stream:
        try:
            proc = subprocess.run(result["command"], cwd=work, env=env, timeout=120,
                                  stdout=stream, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            result.update(exitCode=proc.returncode)
        except (subprocess.TimeoutExpired, OSError) as error:
            result.update(exitCode=None, error=type(error).__name__)
    result.update(logSha256=sha256(log), finishedAt=timestamp(), elapsedMs=round((monotonic() - started) * 1000))
    return result


def inspector_sources():
    code = (ROOT / CLASSIC / "nupkg/inspect-next-major.cs").read_text(encoding="utf-8")
    code = code.replace("dusdong/aspnetboilerplate/", r"dusdong/(?:aspnetboilerplate|AutoMapper\.Collection)/")
    return {"source": code.encode(), "debug": (INSPECTOR / "Program.cs").read_bytes()}


def build_args(work, tool):
    return ["build", f"{tool}/InspectDll.csproj", "-c", "Release", "-m:1", "--disable-build-servers",
            "-p:UseSharedCompilation=false", "-p:NuGetAudit=false", "-p:ImportDirectoryBuildProps=false",
            "-p:ImportDirectoryBuildTargets=false", "-p:RestoreConfigFile=" + str(work / "NuGet.Config")]


def build(work, env, source_sha, *, check=None):
    # 复用定稿制备时的嵌源检查器和公开发行的调试检查器，仅编译摘要完全一致的副本。
    sources = inspector_sources()
    results = {}
    for tool, digest in (("source", source_sha), ("debug", DEBUG_SHA)):
        folder = work / tool
        folder.mkdir()
        project = folder / "InspectDll.csproj"
        project.write_bytes((INSPECTOR / project.name).read_bytes())
        source = folder / "Program.cs"
        source.write_bytes(sources[tool])
        require(sha256(source) == digest and sha256(project) == PROJECT_SHA, "符号检查器摘要不符")
        if check:
            check()
        results[tool] = execute(work, env, folder / "build.log", build_args(work, tool)) | {"sourceSha256": digest}
    return results


def verify_args(key):
    return ["nuget", "verify", "--all", "--verbosity", "detailed", "--configfile", "NuGet.Config",
            f"../{key}/{key}.nupkg"]


def inspect_args(tool, key, row):
    paths = [f"{key}/" + Path(row[asset]["path"]).name for asset in ("dll", "pdb")]
    return [f"{tool}/bin/Release/net10.0/InspectDll.dll", *(["--symbol"] if tool == "debug" else []), *paths]


def inspect(evidence, capture_sha, pairs, *, check=None):
    work = evidence / "inspection"
    work.mkdir(mode=0o700)
    env = environment(work)
    write_json(work / "global.json", {"sdk": {"version": SDK, "rollForward": "disable"}})
    (work / "NuGet.Config").write_text(CONFIG, encoding="utf-8")
    version = execute(work, env, work / "sdk.log", ["--version"])
    results = {"captureSha256": capture_sha, "sdk": version, "packages": {}}
    for pair in pairs:
        key, row, main, symbols, inputs = pair
        if main is None:
            continue
        folder = work / key
        folder.mkdir()
        record = results["packages"][key] = {"downloadSha256": sha256(main)}
        if check:
            check()
        record["signature"] = execute(work, env, folder / "signature.log", verify_args(key))
        if symbols is None:
            continue
        if "tools" not in results:
            results["tools"] = build(work, env, inputs["tools"]["Program.cs"])
        record["symbolsSha256"] = sha256(symbols)
        for archive, kind in ((main, "dll"), (symbols, "pdb")):
            asset = row[kind]
            path = folder / Path(asset["path"]).name
            with ZipFile(archive) as handle:
                path.write_bytes(handle.read(asset["path"]))
            require(sha256(path) == asset["sha256"], f"{key} {kind} 与定稿或独立修订不符")
        for tool, result in results["tools"].items():
            if result["exitCode"] == 0:
                record[tool] = execute(work, env, folder / f"{tool}.log", inspect_args(tool, key, row))
    write_json(evidence / "evidence.json", results)
    return sha256(evidence / "evidence.json")
