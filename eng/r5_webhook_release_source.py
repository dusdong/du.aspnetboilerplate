"""从已交付的生产提交制备 R5 Webhook 的两个源码包。"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve
from zipfile import ZipFile

from r5_webhook_candidate import (
    FRAMEWORK, FRAMEWORK_COMMIT, MATRIX_PATH, NUGET, file_hash, git, isolated_env,
    metadata, nuget_config, package_record, run, write_json,
)
from verify import VerificationError, require


VERSION = "10.5.4"
TREE = "77cd3c4491201f412e7c57e0bff5c2eb8b8aa2b7"
REPOSITORY = "https://github.com/dusdong/aspnetboilerplate.git"
BRANCH = "refs/heads/dev"
WEB = "Du.Abp.Web.Common"
CORE = "Du.Abp"
ASP_NET_CORE = "Du.Abp.AspNetCore"


def readme(name):
    return f"""# {name} {VERSION}

R5 Webhook 正式维护包，支持 net9.0 与 net10.0。使用精确版本引用。

```xml
<PackageReference Include="{name}" Version="[{VERSION}]" />
```

如项目仍引用锁定旧核心的 SignalR、AutoMapper、Castle.Log4Net 或 Zero 组件，
请在同次升级中调整受影响的引用。固定模板按维护指南安装配套闭包。

- [维护与升级指南](https://github.com/dusdong/du.aspnetboilerplate/blob/main/docs/maintenance/r5-webhook-outbound-protection.md)
- [维护问题入口](https://github.com/dusdong/aspnetboilerplate/issues)
- 上游为 [ASP.NET Boilerplate](https://github.com/aspnetboilerplate/aspnetboilerplate)，
  保留 Volosoft 版权及 `LICENSE.md` 中的 MIT 许可与署名。
"""


def record_archives(archives, name, matrix, output):
    main = archives / f"{name}.{VERSION}.nupkg"
    symbols = archives / f"{name}.{VERSION}.snupkg"
    expected_groups = matrix[name]["publicNuspecDependencyGroups"]
    if name == ASP_NET_CORE:
        expected_groups = {tfm: deps | {CORE: f"[{VERSION}]"} for tfm, deps in expected_groups.items()}
    main_record = package_record(main, name, VERSION, expected_groups)
    symbol_record = package_record(symbols, name, VERSION, expected_groups)
    repository = {"type": "git", "url": REPOSITORY, "branch": BRANCH, "commit": FRAMEWORK_COMMIT}
    for path, record in ((main, main_record), (symbols, symbol_record)):
        require(record["repository"] == repository, f"{path.name} nuspec 的生产来源不符")
        with ZipFile(path) as archive:
            nuspec, _, _, _ = metadata(archive, name)
            (output / f"{path.name}.nuspec").write_bytes(archive.read(nuspec))
    return {"main": main_record, "symbols": symbol_record}


def restore_archives(path, cache):
    assets = json.loads(path.read_text())
    require(set(assets["targets"]) == {"net9.0", "net10.0"}, f"{path.name} 的还原目标不符")
    require(list(assets["packageFolders"]) == [str(cache)], f"{path.name} 的还原缓存不符")
    records = {}
    for key, library in assets["libraries"].items():
        if library["type"] != "package":
            continue
        folder = cache / library["path"]
        archive, = folder.glob("*.nupkg")
        content_hash = json.loads((folder / ".nupkg.metadata").read_text())["contentHash"]
        require(content_hash == library["sha512"], f"{path.name} 的还原内容哈希不符：{key}")
        records[key] = {"sha256": file_hash(archive), "nugetContentHash": content_hash}
    return records


def build(args):
    output = args.output.resolve()
    output.mkdir()
    source = Path(args.source)
    if source.is_dir():
        args.source = str(source.resolve())
    if args.web_common:
        args.web_common = args.web_common.resolve()
    if args.third_party != NUGET and Path(args.third_party).is_dir():
        args.third_party = str(Path(args.third_party).resolve())
    archives = output / "archives"
    archives.mkdir()
    matrix = json.loads(MATRIX_PATH.read_text())["packages"]
    web = matrix[WEB]["publicBaseline"]
    with TemporaryDirectory(prefix="r5-webhook-source-", dir=args.scratch) as directory:
        scratch = Path(directory).resolve()
        env = isolated_env(scratch)
        clone = scratch / "framework"
        run(output / "clone.log", ["git", "clone", "--no-local", "--no-checkout", args.source, clone], cwd=scratch)
        run(output / "checkout.log", ["git", "checkout", "--detach", FRAMEWORK_COMMIT], cwd=clone)
        run(output / "source-origin.log", ["git", "remote", "set-url", "origin", REPOSITORY], cwd=clone)
        require(git(clone, "rev-parse", "HEAD^{tree}").decode().strip() == TREE, "生产源码树不符")
        require(not git(clone, "status", "--porcelain", "--untracked-files=all"), "生产克隆有改动")

        feed = scratch / "public"
        feed.mkdir()
        filename = f"{WEB.lower()}.{web['version']}.nupkg"
        package = feed / filename
        web_url = f"https://api.nuget.org/v3-flatcontainer/{WEB.lower()}/{web['version']}/{filename}"
        if args.web_common:
            shutil.copyfile(args.web_common, package)
        else:
            urlretrieve(web_url, package)
        require(file_hash(package) == web["sha256"], f"{WEB} 公开签后归档摘要不符")
        config = output / "NuGet.Config"
        main_feed = scratch / "main-feed"
        main_feed.mkdir()
        nuget_config(config, [("candidate", main_feed, (CORE,)), ("public", feed, (WEB,))], args.third_party)
        targets = output / "AspNetCore.targets"
        targets.write_text(f"""<Project>
  <ItemGroup Condition="'$(MSBuildProjectName)' == 'Abp.AspNetCore'">
    <PackageReference Include="{CORE}" Version="[{VERSION}]" />
  </ItemGroup>
</Project>
""", encoding="utf-8")

        dotnet = os.environ.get("DOTNET", "dotnet")
        run(output / "dotnet.log", [dotnet, "--info"], cwd=clone, env=env)
        records = {}
        for name in (CORE, ASP_NET_CORE):
            assembly = name.removeprefix("Du.")
            project = f"src/{assembly}/{assembly}.csproj"
            package_readme = output / f"{name}.README.md"
            package_readme.write_text(readme(name), encoding="utf-8")
            props = ["-p:Configuration=Release", "-p:UseSharedCompilation=false", "-p:DuR4Pack=true",
                     f"-p:PackageVersion={VERSION}", f"-p:RepositoryBranch={BRANCH}",
                     f"-p:ArtifactsPath={scratch / 'artifacts'}", f"-p:DuR4Readme={package_readme}"]
            if name == ASP_NET_CORE:
                props += [f"-p:_DuR4FrameworkDependencyVersion={web['version']}",
                          f"-p:CustomAfterMicrosoftCommonTargets={targets}"]
            for tfm in ("net9.0", "net10.0"):
                prop_names = "-getProperty:PackageId,AssemblyName,RootNamespace,Version,PackageVersion"
                for mode, properties in (("ordinary", []), ("release", props)):
                    run(output / f"{name}-{tfm}-{mode}.log",
                        [dotnet, "msbuild", project, "-nologo", prop_names, f"-p:TargetFramework={tfm}", *properties],
                        cwd=clone, env=env)
            base = [project, *props, "--disable-build-servers"]
            run(output / f"{name}-restore.log", [dotnet, "restore", *base, "--configfile", config], cwd=clone, env=env)
            run(output / f"{name}-build.log", [dotnet, "build", *base, "--no-restore", "-m:1", "-v:n"], cwd=clone, env=env)
            run(output / f"{name}-pack.log",
                [dotnet, "pack", *base, "--no-build", "--no-restore", "--output", archives], cwd=clone, env=env)
            assets_file = scratch / "artifacts" / "obj" / assembly / "project.assets.json"
            shutil.copyfile(assets_file, output / f"{name}.project.assets.json")
            records[name] = record_archives(archives, name, matrix, output)
            restored = restore_archives(assets_file, scratch / "packages")
            records[name]["restoreArchives"] = restored
            if name == ASP_NET_CORE:
                require(restored[f"{CORE}/{VERSION}"]["sha256"] == records[CORE]["main"]["sha256"]
                        and restored[f"{WEB}/{web['version']}"]["sha256"] == web["sha256"],
                        "ASP.NET Core 还原使用的维护包与受验归档不符")
            if name == CORE:
                main = archives / f"{name}.{VERSION}.nupkg"
                shutil.copyfile(main, main_feed / main.name)
        require(not git(clone, "status", "--porcelain", "--untracked-files=all"), "制备改变了生产源码")
        write_json(output / "source-build.json", {"commit": FRAMEWORK_COMMIT, "tree": TREE, "repository": REPOSITORY,
                                                  "webCommonSha256": web["sha256"], "packages": records})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="尚未创建的证据及归档目录")
    parser.add_argument("--source", default=str(FRAMEWORK), help="框架普通克隆路径，也可传入公开仓库地址")
    parser.add_argument("--web-common", type=Path, help="与公开签后摘要相符的 Web.Common 原件")
    parser.add_argument("--third-party", default=NUGET, help="第三方 NuGet 源或离线目录")
    parser.add_argument("--scratch", type=Path, help="隔离生产临时目录的父级")
    try:
        build(parser.parse_args())
    except (VerificationError, ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
