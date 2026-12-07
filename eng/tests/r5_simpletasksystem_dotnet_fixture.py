"""为双入口构建回归提供本地 dotnet 调用和最小产物。"""

import json
import os
from pathlib import Path
import sys


HOST = "SimpleTaskSystem.Web.Host"
MIGRATOR = "SimpleTaskSystem.Migrator"
SOURCE = "https://api.nuget.org/v3/index.json"
R5 = "-p:R5Sample=true"


def invoke(entry, args, cwd, root):
    project = Path("src") / entry / f"{entry}.csproj"
    config = str(root / "NuGet.Config")
    packages = os.environ["NUGET_PACKAGES"]
    if entry not in (HOST, MIGRATOR) or not (cwd / project).is_file():
        raise ValueError(f"未导出预期项目：{cwd / project}")

    target = ["msbuild", str(project), "-nologo", "-getProperty:TargetFramework"]
    restore = ["restore", str(project), R5, "--configfile", config, "--packages", packages, "--no-http-cache",
               "--disable-build-servers", f"-p:RestoreSources={SOURCE}", "-p:RestoreAdditionalProjectSources=",
               "-p:RestoreFallbackFolders=", "-p:RestoreAdditionalProjectFallbackFolders=",
               "-p:DisableImplicitNuGetFallbackFolder=true"]
    build = ["build", str(project), R5, "-c", "Release", "--no-restore", "--disable-build-servers"]

    if args == ["--version"]:
        print("10.0.404")
    elif args == target:
        print("net8.0")
    elif args == [*target, R5]:
        print("net10.0")
    elif args == ["nuget", "list", "source", "--format", "Short", "--configfile", config]:
        print(f"E {SOURCE}")
    elif args == restore:
        assets = cwd / project.parent / "obj/project.assets.json"
        assets.parent.mkdir()
        assets.write_text(json.dumps({
            "project": {"restore": {"sources": {SOURCE: {}}}},
            "packageFolders": {packages: {}},
        }), encoding="utf-8")
    elif args == build:
        if entry == HOST:
            return 73
        artifact = cwd / project.parent / "bin/Release/net10.0" / f"{entry}.dll"
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(b"offline fixture\n")
    else:
        raise ValueError(f"未识别的 dotnet 调用：{args!r}")
    return 0


def main():
    cwd = Path.cwd()
    root = cwd.parents[1]
    entry = root.name
    args = sys.argv[1:]
    status = 2
    try:
        status = invoke(entry, args, cwd, root)
    except (OSError, ValueError, KeyError) as error:
        print(error, file=sys.stderr)
    finally:
        sample_overrides = sorted(key for key in os.environ if key.casefold() in {"r5sample", "r5samplenet9"})
        with Path(os.environ["R5_DOTNET_CALLS"]).open("a", encoding="utf-8") as log:
            log.write(json.dumps({"entry": entry, "args": args, "exit": status,
                                  "sampleModeOverrides": sample_overrides}) + "\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
