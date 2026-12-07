"""从主仓 HEAD 固定的 Samples 源码独立构建两个 R5 入口。"""

from contextlib import ExitStack, contextmanager
import os
from pathlib import Path
import shlex
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from verify import ROOT, VerificationError, read_json, require, sha256


SAMPLES = "aspnetboilerplate-samples"
BACKEND = "SimpleTaskSystem/aspnet-core"
ENTRIES = ("SimpleTaskSystem.Web.Host", "SimpleTaskSystem.Migrator")
SDK = "10.0.404"
R5 = "-p:R5Sample=true"
SOURCE = "https://api.nuget.org/v3/index.json"
STAGES = ("源码", "SDK", "默认目标", "R5 目标", "冷缓存与源", "还原", "还原资产", "Release 构建", "产物")
ERRORS = (OSError, VerificationError, subprocess.CalledProcessError, tarfile.TarError, ValueError, KeyError)


def run(cwd, *args, env=None, capture=True):
    args = [str(arg) for arg in args]
    print(f"cwd={cwd}\n$ {shlex.join(args)}", flush=True)
    try:
        result = subprocess.run(args, cwd=cwd, env=env, text=True, errors="replace",
                                stdout=subprocess.PIPE if capture else None, stderr=subprocess.STDOUT)
    except OSError:
        print("exit=未启动", flush=True)
        raise
    if result.stdout:
        print(result.stdout.rstrip(), flush=True)
    print(f"exit={result.returncode}", flush=True)
    result.check_returncode()
    return result.stdout.strip() if capture else None


@contextmanager
def stage(label, pending=None):
    if pending is not None:
        pending.remove(label)
    print(f"[执行] {label}", flush=True)
    try:
        yield
    except ERRORS as error:
        print(f"[失败] {label}：{error}", flush=True)
        raise
    print(f"[通过] {label}", flush=True)


def sample_input():
    head = run(ROOT, "git", "rev-parse", "--verify", "HEAD")
    link = run(ROOT, "git", "ls-tree", head, "--", SAMPLES).split()
    require(len(link) == 4 and link[:2] == ["160000", "commit"] and link[3] == SAMPLES,
            f"主仓提交 {head} 缺少有效的 {SAMPLES} gitlink")
    samples = ROOT / SAMPLES
    hint = f"请从主仓根目录执行 git submodule update --init -- {SAMPLES}"
    require(samples.is_dir(), f"Samples 工作目录缺失。{hint}")
    top = Path(run(samples, "git", "rev-parse", "--show-toplevel"))
    require(top.samefile(samples), f"Samples 子模块未初始化。{hint}")
    actual = run(samples, "git", "rev-parse", "--verify", f"{link[2]}^{{commit}}")
    require(actual == link[2], f"Samples 提交与 gitlink 不符。{hint}")
    return samples, actual


def isolated_env(root):
    # 避免从调用环境继承样例模式与影响包目录或输出目录的 MSBuild 属性。
    excluded = {
        "r5sample", "r5samplenet9", "targetframework", "targetframeworks", "nuget_fallback_packages",
        "restoreadditionalprojectsources", "restorefallbackfolders", "restoreadditionalprojectfallbackfolders",
        "baseintermediateoutputpath", "msbuildprojectextensionspath", "intermediateoutputpath",
        "baseoutputpath", "outputpath", "outdir", "useartifactsoutput", "artifactspath",
    }
    env = {key: value for key, value in os.environ.items() if key.casefold() not in excluded}
    caches = {}
    for key, folder in (("NUGET_PACKAGES", "packages"), ("NUGET_HTTP_CACHE_PATH", "http"),
                        ("NUGET_PLUGINS_CACHE_PATH", "plugins"), ("NUGET_SCRATCH", "scratch")):
        path = root / folder
        path.mkdir()
        caches[key] = path
        env[key] = str(path)
    env.update(DOTNET_CLI_HOME=str(root / "dotnet-home"), DOTNET_CLI_UI_LANGUAGE="en",
               DOTNET_NOLOGO="1", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true",
               MSBUILDDISABLENODEREUSE="1")
    return env, caches


def verify_assets(cwd, project, packages):
    entry_assets = cwd / project.parent / "obj/project.assets.json"
    files = sorted(cwd.glob("src/*/obj/project.assets.json"))
    require(entry_assets in files, f"入口还原资产缺失：{entry_assets}")
    for path in files:
        assets = read_json(path)
        require(set(assets["project"]["restore"]["sources"]) == {SOURCE}, f"还原资产中的有效源不符：{path}")
        folders = {Path(folder) for folder in assets["packageFolders"]}
        require(folders == {packages}, f"还原资产含其他包目录：{path}，{folders}")
    print(f"{len(files)} 份还原资产的唯一源={SOURCE}，唯一包目录={packages}", flush=True)


def verify_entry(root, samples, commit, entry):
    pending = [f"{entry} / {name}" for name in STAGES]
    cwd = root / BACKEND
    project = Path("src") / entry / f"{entry}.csproj"
    artifact = cwd / project.parent / "bin/Release/net10.0" / f"{entry}.dll"
    try:
        with stage(f"{entry} / 源码", pending):
            root.mkdir()
            archive = root / "sample.tar"
            run(samples, "git", "archive", "--format=tar", f"--output={archive}", commit, BACKEND)
            with tarfile.open(archive) as source:
                source.extractall(root, filter="data")
            archive.unlink()
            require((cwd / project).is_file(), f"项目不存在：{cwd / project}")
            (root / "global.json").write_text(
                f'{{"sdk":{{"version":"{SDK}","rollForward":"disable"}}}}\n', encoding="utf-8")
            env, caches = isolated_env(root)
        with stage(f"{entry} / SDK", pending):
            version = run(cwd, "dotnet", "--version", env=env)
            require(version == SDK, f"实际 SDK 为 {version}，预期 {SDK}")
        for label, expected, props in (("默认目标", "net8.0", ()), ("R5 目标", "net10.0", (R5,))):
            with stage(f"{entry} / {label}", pending):
                target = run(cwd, "dotnet", "msbuild", project, "-nologo", "-getProperty:TargetFramework",
                             *props, env=env)
                require(target == expected, f"实际目标为 {target}，预期 {expected}")
        with stage(f"{entry} / 冷缓存与源", pending):
            config = root / "NuGet.Config"
            config.write_text(f"""<configuration>
  <packageSources>
    <clear />
    <add key="nuget.org" value="{SOURCE}" />
  </packageSources>
  <fallbackPackageFolders><clear /></fallbackPackageFolders>
</configuration>
""", encoding="utf-8")
            # NuGet 的列源命令也会创建临时锁。还原使用另一份空 scratch。
            list_env = env | {"NUGET_SCRATCH": str(root / "source-list-scratch")}
            listed = run(cwd, "dotnet", "nuget", "list", "source", "--format", "Short", "--configfile", config,
                         env=list_env)
            sources = [line.split() for line in listed.splitlines() if line.startswith(("E ", "D "))]
            require(sources == [["E", SOURCE]], "有效包源必须唯一且为 nuget.org")
            for key, path in caches.items():
                require(not any(path.iterdir()), f"{key} 缓存非空：{path}")
                print(f"{key}={path} (空目录)", flush=True)
            require(not any(cwd.glob("src/*/obj")) and not any(cwd.glob("src/*/bin")), "源码中已有 bin 或 obj")
            print("项目 bin 和 obj 初态为空，NuGet 回退目录已清空", flush=True)
        with stage(f"{entry} / 还原", pending):
            run(cwd, "dotnet", "restore", project, R5, "--configfile", config, "--packages", caches["NUGET_PACKAGES"],
                "--no-http-cache",
                "--disable-build-servers", f"-p:RestoreSources={SOURCE}", "-p:RestoreAdditionalProjectSources=",
                "-p:RestoreFallbackFolders=", "-p:RestoreAdditionalProjectFallbackFolders=",
                "-p:DisableImplicitNuGetFallbackFolder=true", env=env, capture=False)
        with stage(f"{entry} / 还原资产", pending):
            verify_assets(cwd, project, caches["NUGET_PACKAGES"])
        with stage(f"{entry} / Release 构建", pending):
            run(cwd, "dotnet", "build", project, R5, "-c", "Release", "--no-restore", "--disable-build-servers",
                env=env, capture=False)
        with stage(f"{entry} / 产物", pending):
            require(artifact.is_file() and artifact.stat().st_size > 0, f"目标 DLL 缺失或为空：{artifact}")
            print(f"DLL={artifact} SHA-256={sha256(artifact)}", flush=True)
    except ERRORS:
        for label in pending:
            print(f"[未执行] {label}", flush=True)
        print(f"[失败] {entry} 总结果", flush=True)
        return False
    print(f"[通过] {entry} 总结果", flush=True)
    return True


def main():
    with ExitStack() as resources:
        try:
            with stage("共享输入"):
                samples, commit = sample_input()
                work = Path(resources.enter_context(TemporaryDirectory(prefix="r5-simpletasksystem-"))).resolve()
        except ERRORS:
            for entry in ENTRIES:
                for label in STAGES:
                    print(f"[未执行] {entry} / {label}", flush=True)
                print(f"[未执行] {entry} 总结果", flush=True)
            return 1
        results = [verify_entry(work / entry, samples, commit, entry) for entry in ENTRIES]
        return 0 if all(results) else 1


if __name__ == "__main__":
    result = main()
    print(f"总退出码={result}", flush=True)
    raise SystemExit(result)
