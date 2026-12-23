"""10.6 未签正式候选输入。仅在新的独立目录制备，禁止调用发行入口。"""
import argparse
import hashlib
from io import BytesIO
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import release_plan
from verify_preview_handoff import read_json, require

ROOT = Path(__file__).resolve().parents[1]
CLASSIC = "aspnetboilerplate"
COLLECTION = "AutoMapper.Collection"
ENGINE = "Du.AutoMapper"
TELEMETRY = "Du.Abp.OpenTelemetry"
EXTENSIONS = {"Du.Abp." + part for part in ("Extension", "Web.Extension", "Infrastructure", "SqlSugar")}
SETUP = "src/Abp.OpenTelemetry/Setup.cs"
WORKERS = {"src/Abp.Extension/BackgroundWorker/" + f + ".cs" for f in
           ("BackgroundWorker", "IBackgroundWorkerDo", "IBackgroundWorkerProxy", "PeriodicWorkerPxoxy", "WorkerConfig")}
WORKERS.add("src/Abp.Extension/AbpExtensionModule.cs")
APPROVAL_SHA = "ae981c19c51a650e511d5c60c3d5f4654323205ca41f027c4de8c8c65c079033"
LEGACY_SHA = "87d1807cee90ae94dc985bc49c3b52169b5245fba0dd73a782bbb77b69478dfa"
SOURCE_MANIFEST_SHA = "ad6d2586ed273f8401ffa010732ea2938a4302bee94efc13f8955948c84f72f0"
FINAL_MANIFEST_SHA = "40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41"
VERSIONS_SHA = "03950c3955bf3ef74f7a5c7274676af374fec47c1309a7dfcf9e40c4a4e1994e"
NOTES = "10.6 稳定版本候选。安装方法、源码和许可见随包说明。"
FINAL_NOTES = "安装方法、源码和许可见随包说明。"
CANDIDATE_GUIDE = "稳定版本候选。请从同批包源整组升级受控依赖。"
FINAL_GUIDE = "请按兼容版本清单整组升级相关依赖。"
COMPONENT_EDITS = {"Du.Abp.Extension", "Du.Abp.Infrastructure", "Du.Abp.SqlSugar"}
WORKER_NOTE = "同步工作者与默认注册采用独立实现，适用本仓 MIT 许可。本次批准不涵盖历史引文及旧实现的新增分发或重新许可。"
SETUP_SHA = "f9be46734dc9c2fad77d967f9b271a527ddac6223a2cb5bc989ac15e282ee344"
STABLE = {"System.Linq.Dynamic.Core": "1.8.2", "HtmlSanitizer": "11.0.103",
          "AngleSharp": "1.11.3", "AngleSharp.Css": "1.6.1"}
INSTRUMENTATION = "OpenTelemetry.Instrumentation.Hangfire"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, sort_keys=True, ensure_ascii=False, indent=2)
        stream.write("\n")


def checked(path, expected):
    require(path.is_file() and not path.is_symlink() and digest(path) == expected, f"摘要不符 {path.name}")
    return path


def load(path):
    return read_json(path.read_bytes(), path.name)


def plan(versions):
    baseline, _ = release_plan.baseline()
    _, items, _ = release_plan.public.mit14_inputs()
    original = {p["id"]: p["version"] for p in baseline["packages"]}
    require(versions == {k: v.split("-")[0] for k, v in original.items()}, "必须显式提供本批完整稳定目标")
    change = release_plan.rehearse(baseline["packages"], [f"{k}={v}" for k, v in versions.items() if k != ENGINE])
    require(not change["missing"] and not change["stableConflicts"] and len(change["relock"]) == 38, "换版推演不完整")
    return [p["id"] for p in baseline["packages"]], items


def expected_deps(old, versions, *, historical=False):
    deps = {}
    for entry in old["dependencies"]:
        name = entry["id"]
        if historical and old["packageId"] == TELEMETRY and name in (INSTRUMENTATION, "Hangfire.Core"):
            continue
        deps[name] = f"[{versions[name]}]" if name in versions else STABLE.get(name, entry["version"])
    return deps


def git(repo, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", repo, *args])


def export(repo, commit, paths, output):
    """按提交导出实际 blob，拒绝目录逃逸和符号链接。"""
    records = git(repo, "ls-tree", "-rz", commit, "--", *paths).split(b"\0")[:-1]
    blobs = {}
    for record in records:
        meta, name = record.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        require(mode in ("100644", "100755") and kind == "blob", f"非普通输入 {name}")
        blobs[name] = oid
    raw = subprocess.check_output(["git", "--no-replace-objects", "-C", repo, "cat-file", "--batch"],
                                  input="".join(v + "\n" for v in blobs.values()).encode())
    pos = 0
    files = {}
    for name, expected in blobs.items():
        end = raw.index(b"\n", pos)
        oid, kind, length = raw[pos:end].decode().split()
        require(oid == expected and kind == "blob", f"导出不符 {name}")
        data = raw[end+1:end+1+int(length)]
        pos = end + int(length) + 2
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        files[name] = sha(data)
    return files


def metadata(archive, name):
    meta = ET.fromstring(archive.read(name + ".nuspec")).find("{*}metadata")
    require(meta is not None, f"缺少包元数据 {name}")
    return meta


def package_files(old, reference, version, commit, sources):
    name = old["packageId"]
    with ZipFile(checked(reference / old["path"], old["sha256"])) as z:
        meta = metadata(z, name)
        files = {n: z.read(n) for n in old["members"]
                 if n in ("LICENSE.md", "LICENSE", "NOTICE.md", "TERMS.txt", "abp_nupkg.png",
                          "licenses/ModuleZeroTemplate.LICENSE", "COMPONENT.md")}
    if name == TELEMETRY:
        before = "预览依赖 OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1 也采用 Apache-2.0。".encode()
        require(files["TERMS.txt"].count(before) == 1, "观测原通知无法定位")
        files["TERMS.txt"] = files["TERMS.txt"].replace(before, before.removeprefix("预览依赖 ".encode()))
    if "TERMS.txt" in files:
        files["inputs.json"] = json.dumps({"baseCommit": commit, "sources": sources}, sort_keys=True).encode()
    if "COMPONENT.md" in files:
        component = re.sub("[此本]预览", "本候选", files["COMPONENT.md"].decode())
        if name == "Du.Abp.Extension":
            component = component.replace("，该页面可能已无法访问。", "。" + WORKER_NOTE)
        files["COMPONENT.md"] = component.encode()
    url = old["repository"]["url"].removesuffix(".git")
    detail = ""
    if name == TELEMETRY:
        detail += "启用追踪时自动采集 Hangfire 作业跨度，后台作业仍由 Du.Abp.HangFire.AspNetCore 提供。调用方使用切面时请直接引用 AspectInjector 2.9.0。"
    if name in EXTENSIONS:
        detail += "组件用法和来源见 COMPONENT.md 和 NOTICE.md。" + WORKER_NOTE
    if name == "Du.Abp.Serilog":
        detail += "保持 Serilog 结构化日志接口。"
    if "TERMS.txt" in files:
        detail += "组件及共享 OtlpSettings.cs 采用 MIT，保留 Du / dusdong 署名，详见 LICENSE.md 和 TERMS.txt。"
    if name.startswith("Du.Abp") and "TERMS.txt" not in files and name not in EXTENSIONS:
        detail += "保留 Volosoft 的原许可。构建使用 Fody 6.9.3（Copyright (c) The Fody Team and contributors）及 ConfigureAwait.Fody 3.4.1（Cameron MacFarland、Simon Cropp），均为 MIT。"
    files["README.md"] = (f"# {name} {version}\n\n{CANDIDATE_GUIDE}\n\n"
                          f"    dotnet add package {name} --version {version}\n\n"
                          f"[源码基线]({url}/tree/{commit}) · [反馈]({url}/issues)\n\n"
                          f"{detail}原署名及许可见随包文件，第三方依赖遵循各自许可。\n").encode()
    return files, meta


def source_map(repo, commit, sources):
    prefix = f"https://raw.githubusercontent.com/dusdong/{repo}/{commit}/"
    return {"documents": {"/_/" + n: prefix + quote(n) for n in sorted(sources)}}


def verify_documents(info, mapping, sources, generated):
    require(not info["issues"] and info["documents"] and info["sourceLink"] == mapping,
            f"符号或源码定位异常 {info['issues'][:4]}")
    required = (WORKERS | {SETUP}) & sources.keys()
    require(required <= {doc["name"].removeprefix("/_/") for doc in info["documents"]}, "缺少工作者或观测嵌源")
    for doc in info["documents"]:
        name = doc["name"]
        require(doc["embedded"] and doc["algorithm"] == "sha256", f"未嵌入或摘要算法异常 {name}")
        if doc["generated"]:
            checked(generated / name.rsplit("/", 1)[1], doc["hash"])
        else:
            require(sources.get(name.removeprefix("/_/")) == doc["hash"], f"源码不符 {name}")


def validate_graph(assets, cache, external, feed, versions, deps):
    data = load(assets)
    require(list(map(Path, data["packageFolders"])) == [cache], "仅允许本次独立缓存")
    restore = data["project"]["restore"]
    require(restore["configFilePaths"] == [str(feed.parent / "NuGet.Config")] and
            set(restore["sources"]) == {str(external), str(feed)}, "配置或还原源偏离独占输入")
    graph = {}
    for key, item in data["libraries"].items():
        name, version = key.split("/")
        require(item["type"] == "package" and ("-" not in version or deps.get(name) == version),
                f"非法还原结果 {key}")
        require(name not in graph and version == versions.get(name, STABLE.get(name, version)), f"解析异常 {key}")
        filename = key.replace("/", ".") + ".nupkg"
        archive = (feed / filename) if name in versions else (external / filename.lower())
        require(name in versions or not name.lower().startswith(("du.", "abp.", "automapper")), f"未登记依赖 {key}")
        cached = cache / item["path"] / filename.lower()
        checked(cached, digest(archive))
        origin = load(cached.parent / ".nupkg.metadata")
        require(origin["source"] == str(archive.parent) and origin["contentHash"] == item["sha512"],
                f"还原来源或内容校验不符 {key}")
        graph[name] = version
    for name, version in deps.items():
        require(graph.get(name) == version.strip("[]"), f"直接依赖未按预期解析 {name}")
    if "HtmlSanitizer" in deps:
        require(all(graph.get(k) == v for k, v in STABLE.items()), "清洗或查询传递依赖不符")
    return graph


class Build:
    def __init__(self, args):
        self.versions = load(args.versions)
        self.names, self.items = plan(self.versions)
        self.reference, self.external = args.reference.resolve(), args.external.resolve()
        self.work = args.work.resolve()
        self.work.mkdir()
        self.feed = self.work / "feed"
        self.cache = self.work / "cache"
        self.env = {k: os.environ[k] for k in ("PATH", "LANG", "DOTNET_ROOT") if k in os.environ}
        for sub in ("home", "tmp", "logs", "feed", "symbols", "inputs"):
            (self.work / sub).mkdir()
        self.env.update(HOME=str(self.work / "home"), TMPDIR=str(self.work / "tmp"),
                        DOTNET_CLI_HOME=str(self.work / "home"), NUGET_PACKAGES=str(self.cache),
                        MSBUILDDISABLENODEREUSE="1", DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="true")
        self.inspector = self.work / "inspect/bin/Release/net10.0/inspect.dll"
        self.inputs = {"releaseCommit": git(ROOT, "rev-parse", "HEAD").decode().strip(),
                       "tools": {}, "base": {}, "changes": {}, "files": {}, "graphs": {},
                       "sdk": "10.0.405", "versionsSha256": digest(args.versions),
                       "engineSymbolsSha256": self.items[ENGINE, "snupkg"]["sha256"],
                       "inventorySha256": release_plan.public.MIT14_SHA}
        self.inputs["external"] = {}
        for path in sorted(self.external.iterdir()):
            require(path.is_file() and not path.is_symlink() and path.suffix == ".nupkg"
                    and not path.name.lower().startswith(("du.", "abp.", "automapper")), "离线源出现非第三方件")
            self.inputs["external"][path.name] = digest(path)
        require(self.inputs["external"] == load(checked(args.lock, args.lock_sha256)), "离线源与核准清单不符")

    def run(self, label, *args):
        log = self.work / "logs" / (label + ".log")
        with log.open("xb") as stream:
            result = subprocess.run(["dotnet", *args], cwd=self.work, env=self.env,
                                    stdout=stream, stderr=subprocess.STDOUT)
        with (self.work / "commands.jsonl").open("a") as dest:
            print(json.dumps({"command": result.args, "exit": result.returncode, "log": log.name}, default=str), file=dest)
        require(result.returncode == 0, f"命令失败，详见 {log.name}")
        return log

    def prepare(self, names):
        paths = {"Directory.Build.props", "common.props", "configureawait.props", "global.json",
                 "nupkg/inspect-next-major.cs", "nupkg/integrations.mit14.targets"}
        paths.update("src/" + n[3:] for n in names if n.startswith("Du.Abp"))
        for repo, includes in [(CLASSIC, sorted(paths)), (COLLECTION, ["Directory.Build.props", "version.props",
                                                                     "src/Key.snk", "src/" + COLLECTION])]:
            if repo == COLLECTION and "Du." + repo not in names:
                continue
            commit = pinned_commit(self.inputs["releaseCommit"], repo)
            self.inputs["base"][repo] = commit
            self.inputs["files"][repo] = export(ROOT / repo, commit, includes, self.work / repo)
        src = self.work / CLASSIC
        shutil.copyfile(src / "global.json", self.work / "global.json")
        require(self.run("sdk", "--version").read_text().strip() == "10.0.405", "需要 SDK 10.0.405")
        if TELEMETRY in names:
            checked(src / SETUP, SETUP_SHA)
        config = ET.fromstring("<configuration><packageSources><clear/></packageSources>"
                               "<fallbackPackageFolders><clear/></fallbackPackageFolders></configuration>")
        for key, path in (("external", self.external), ("batch", self.feed)):
            ET.SubElement(config.find("packageSources"), "add", key=key, value=str(path))
        ET.ElementTree(config).write(self.work / "NuGet.Config", encoding="utf-8")
        for path in [Path(__file__), Path(release_plan.__file__), Path(__file__).with_name("stable106.targets")]:
            self.inputs["tools"][path.name] = digest(path)
        shutil.copyfile(Path(__file__).with_name("stable106.targets"), self.work / "stable106.targets")
        tool = self.work / "inspect"
        tool.mkdir()
        # 原检查器限定经典仓。仅在本次副本加入集合仓，逐文档 URL 仍与实际提供者严格比对。
        code = (src / "nupkg/inspect-next-major.cs").read_text()
        (tool / "Program.cs").write_text(code.replace("dusdong/aspnetboilerplate/",
                                                      r"dusdong/(?:aspnetboilerplate|AutoMapper\.Collection)/"))
        (tool / "inspect.csproj").write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<TargetFramework>net10.0</TargetFramework><OutputType>Exe</OutputType><Nullable>enable</Nullable>'
            '<ImplicitUsings>enable</ImplicitUsings></PropertyGroup></Project>')
        self.inputs["tools"].update({p.name: digest(p) for p in tool.iterdir()})
        self.run("inspector", "build", tool / "inspect.csproj", "-c", "Release", "--disable-build-servers",
                 "-p:UseSharedCompilation=false", "-p:NuGetAudit=false", "-m:1")
        engine = self.items[ENGINE, "nupkg"]
        shutil.copyfile(checked(self.reference / engine["path"], engine["sha256"]), self.feed / engine["fileName"])
        symbol = self.items[ENGINE, "snupkg"]
        checked(self.reference / symbol["path"], symbol["sha256"])

    def verify_binary(self, name, inputs, info):
        project = name[3:]
        expected = {"Abp.Zero.Ldap": "Abp.Zero", "Abp.EntityFramework.Common": "Abp.EntityFramework"}
        keep = {COLLECTION, "Abp.OpenTelemetry", "Abp.Serilog", "Abp.MailKit", "Abp.SqlSugar"}
        namespace = project if project in keep else expected.get(project, "Abp")
        identity = (inputs / "identity.txt").read_text().strip().split("|")
        require(identity == [project, namespace, name, self.versions[name]], name + " 根命名空间或程序集名")
        # 旧成品只用于比对身份和资源，不把旧符号映射当作新源码证据。
        assets = []
        for kind in ("nupkg", "snupkg"):
            old = self.items[name, kind]
            part = old["asset"]
            dest = inputs / Path(part["path"]).name
            with ZipFile(checked(self.reference / old["path"], old["sha256"])) as z:
                dest.write_bytes(z.read(part["path"]))
            checked(dest, part["sha256"])
            assets.append(dest)
        baseline = load(self.run(project + "-baseline", self.inspector, *assets))
        require(all(info[k] == baseline[k] for k in ("assembly", "target", "manifestResources")),
                name + " 程序集身份、目标或资源变化")
        self.inputs.setdefault("binaries", {})[name] = {
            "assembly": info["assembly"], "namespace": namespace, "documents": len(info["documents"]),
            "generated": sum(d["generated"] for d in info["documents"]),
            "resources": info["manifestResources"], "pdb": info["pdb"]}

    def build(self, name):
        print(name, flush=True)
        old, version = self.items[name, "nupkg"], self.versions[name]
        project = name[3:]
        repo = COLLECTION if project == COLLECTION else CLASSIC
        root, commit = self.work / repo, self.inputs["base"][repo]
        folder = root / "src" / project
        inputs = self.work / "inputs" / project
        (inputs / "files").mkdir(parents=True)
        sources = {k: v for k, v in self.inputs["files"][repo].items()
                   if k.endswith(".cs") and (k.startswith("src/" + project + "/")
                                              or name == TELEMETRY and k == "src/Abp.Serilog/OtlpSettings.cs")}
        mapping = source_map(repo, commit, sources)
        write(inputs / "sources.json", mapping)
        files, meta = package_files(old, self.reference, version, commit, sources)
        self.inputs.setdefault("materials", {})[name] = {n: sha(d) for n, d in files.items()}
        for filename, data in files.items():
            target = inputs / "files" / filename
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)
        url = old["repository"]["url"]
        obj = self.work / "intermediate" / project
        props = dict(RestorePackagesPath=self.cache, RestoreConfigFile=self.work / "NuGet.Config",
                     BaseIntermediateOutputPath=str(obj) + os.sep, StableRoot=root, StableInputs=inputs, StableInspector=self.inspector,
                     DirectoryBuildTargetsPath=self.work / "stable106.targets",
                     PackageId=name, PackageVersion=version, RepositoryUrl=url,
                     PackageProjectUrl=url.removesuffix(".git"), Authors=meta.findtext("{*}authors"),
                     RepositoryCommit=commit, SourceRevisionId=commit, PackageReleaseNotes=NOTES,
                     InformationalVersion=version + "+" + commit,
                     Configuration="Release", UseSharedCompilation="false", NuGetAudit="false",
                     IncludeSourceRevisionInInformationalVersion="false")
        if meta.findtext("{*}copyright"):
            props["Copyright"] = meta.findtext("{*}copyright")
        if name in (TELEMETRY, "Du.Abp.Serilog"):
            props["Description"] = ("OpenTelemetry 指标和追踪集成，自动采集 Hangfire 作业跨度。"
                                    if name == TELEMETRY else "Serilog 结构化日志集成。")
        if project == COLLECTION:
            props.update(DuR3CollectionCandidate="true", DuR3CollectionEngineVersion="14.0.2",
                         Version=version, AssemblyVersion="11.0.0.0")
        else:
            props.update(GenerateDocumentationFile="true", DuUnified="true", DuUnifiedMapperLine="Mit14", DuUnifiedPack="true",
                         DuUnifiedFrameworkVersion="10.6.0", DuUnifiedEngineVersion="14.0.2",
                         DuUnifiedCollectionVersion="11.0.2", DuUnifiedExtensionVersion="0.2.0")
        if name in EXTENSIONS:
            props.update(StableExtension="true", AssemblyVersion="1.0.0.0")
        args = [folder / (project + ".csproj"), "--disable-build-servers", "-m:1",
                *(f"-p:{k}={v}" for k, v in props.items())]
        self.run(project + "-restore", "restore", *args, "--configfile", self.work / "NuGet.Config", "--no-http-cache")
        deps = expected_deps(old, self.versions)
        self.inputs.setdefault("assets", {})[name] = digest(obj / "project.assets.json")
        self.inputs["graphs"][name] = validate_graph(obj / "project.assets.json", self.cache, self.external,
                                                    self.feed, self.versions, deps)
        self.run(project + "-build", "build", *args, "--no-restore")
        tfm = old["asset"]["path"].split("/")[1]
        output = folder / "bin/Release" / tfm
        dll, pdb = (output / (project + suffix) for suffix in (".dll", ".pdb"))
        info = load(self.run(project + "-inspect", self.inspector, dll, pdb))
        verify_documents(info, mapping, sources, obj / "Release" / tfm)
        self.verify_binary(name, inputs, info)
        stage = self.work / "stage" / name
        self.run(project + "-pack", "pack", *args, "--no-build", "--no-restore", "--output", stage)
        for kind, dest, asset in (("nupkg", self.feed, dll), ("snupkg", self.work / "symbols", pdb)):
            archive = stage / f"{name}.{version}.{kind}"
            with ZipFile(archive) as z:
                require(sha(z.read(self.items[name, kind]["asset"]["path"])) == digest(asset), name + " 编译产物不符")
                check_metadata(z, old, self.versions, commit, False, kind)
            shutil.copyfile(archive, dest / archive.name)


def check_metadata(z, old, versions, commit, legacy, kind, *, final=False, historical=False):
    name = old["packageId"]
    meta = metadata(z, name)
    require(meta.findtext("{*}id") == name and meta.findtext("{*}version") == versions[name], name + " 身份")
    groups = meta.findall("{*}dependencies/{*}group")
    require(len(groups) == 1 and groups[0].get("targetFramework") == old["asset"]["path"].split("/")[1], name + " 目标组")
    deps = expected_deps(old, versions, historical=historical)
    require(len(groups[0]) == len(deps) and
            all(node.attrib == {"id": node.get("id"), "version": deps.get(node.get("id")), "exclude": "Build,Analyzers"}
                for node in groups[0]) and {node.get("id") for node in groups[0]} == deps.keys(), name + " 依赖")
    repo = meta.find("{*}repository")
    require(repo is not None and repo.get("type") == "git" and repo.get("url") == old["repository"]["url"]
            and repo.get("commit", "") == ("" if legacy and name in (TELEMETRY, "Du.Abp.Extension") else commit), name + " 来源")
    if not legacy:
        check_candidate_text(z, name, kind, meta, final=final, historical=historical)
    require(len(z.namelist()) == len(set(z.namelist())) and ".signature.p7s" not in z.namelist(), name + " 成员")
    if kind == "nupkg":
        refs = meta.findall("{*}frameworkReferences/{*}group/{*}frameworkReference")
        web = {"Du.Abp.AspNetCore", "Du.Abp.AspNetCore.SignalR", "Du.Abp.ZeroCore", TELEMETRY, "Du.Abp.Serilog"}
        require([r.get("name") for r in refs] == (["Microsoft.AspNetCore.App"] if name in web else []),
                name + " 框架引用")
        license_node = meta.find("{*}license")
        file_license = "LICENSE.md" in old["members"] and name not in EXTENSIONS
        expected_license = ("file", "LICENSE.md") if file_license else ("expression", "MIT")
        require(license_node is not None and (license_node.get("type"), license_node.text) == expected_license,
                name + " 许可类型")
        require(meta.findtext("{*}projectUrl") == old["repository"]["url"].removesuffix(".git"), name + " 主页")
        require(meta.findtext("{*}readme") == "README.md" and
                f"dotnet add package {name} --version {versions[name]}".encode() in z.read("README.md"), name + " 安装指引")
        for path, expected in old["members"].items():
            if path in ("LICENSE", "LICENSE.md", "NOTICE.md", "abp_nupkg.png", "licenses/ModuleZeroTemplate.LICENSE"):
                require(sha(z.read(path)) == expected, name + " 许可或通知")


def check_candidate_text(z, name, kind, meta, *, final=False, historical=False):
    require(meta.findtext("{*}releaseNotes") == (FINAL_NOTES if final else NOTES), name + " 发行说明不符")
    text = " ".join(meta.itertext())
    if kind == "nupkg":
        readme = z.read("README.md").decode()
        require((FINAL_GUIDE if final else "稳定版本候选") in readme, name + " 安装说明不符")
        text += readme
        if name in EXTENSIONS:
            component = z.read("COMPONENT.md").decode()
            require(WORKER_NOTE in readme and (name != "Du.Abp.Extension" or WORKER_NOTE in component),
                    name + " 工作者来源说明不符")
            text += component
        if name == TELEMETRY:
            scope = "不提供自动 Hangfire 作业跨度" if historical else "启用追踪时自动采集 Hangfire 作业跨度"
            if not historical:
                require("OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1 也采用 Apache-2.0。" in
                        z.read("TERMS.txt").decode(), name + " 缺少插桩许可说明")
            require(scope in readme and "Du.Abp.HangFire.AspNetCore" in readme,
                    name + " 观测范围不符")
    if final:
        require("候选" not in text, name + " 定稿仍含候选标记")
    require(not re.search("本机|仅供隔离|预览|已正式发行|已发布|已签发|preview", text, re.I), name + " 说明过时")


def describe(path):
    return {"path": str(path.parent.name + "/" + path.name), "sha256": digest(path), "bytes": path.stat().st_size}


def contains_machine_path(data):
    # Zero 的公开源码包含 Authorization/Users/，只将路径起点的 Users 视为本机目录。
    return any(t in data for t in (b"/Volumes/", b".local-runs/", b"\\Users\\")) or bool(
        re.search(rb"(?<![A-Za-z0-9_./-])/Users/", data))


def read_pair(folder, name, versions, items, inputs, *, legacy=False, final=False, historical=False):
    reused = name == ENGINE
    old = items[name, "nupkg"]
    commit = old["commit"] if reused else inputs["base"][COLLECTION if name == "Du." + COLLECTION else CLASSIC]
    row = {"version": versions[name], "dependencies": expected_deps(old, versions, historical=historical), "reused": reused,
           "baseCommit": commit, "repository": old["repository"]["url"]}
    for kind, sub, key in (("nupkg", "feed", "dll"), ("snupkg", "symbols", "pdb")):
        source = items[name, kind]
        if reused and kind == "snupkg":
            row.update(snupkg=None, pdb=source["asset"])
            continue
        path = folder / sub / f"{name}.{versions[name]}.{kind}"
        require(path.is_file() and path.resolve() == path, f"归档缺失或路径不符 {name}")
        if reused:
            checked(path, source["sha256"])
        with ZipFile(path) as z:
            require(set(z.namelist()) == source["members"].keys(), name + " 成员清单不符")
            if not reused:
                check_metadata(z, old, versions, commit, legacy, kind, final=final, historical=historical)
                if kind == "nupkg":
                    for member, expected in inputs["materials"][name].items():
                        require(sha(z.read(member)) == expected, name + " 随包材料不符")
            asset = source["asset"]["path"]
            row[key] = {"path": asset, "sha256": sha(z.read(asset))}
            for member in z.namelist():
                data = z.read(member)
                require(not contains_machine_path(data), name + " 包含物理路径")
        row[kind] = describe(path)
    return row


def verify(folder, expected, versions, *, partial=False):
    folder = folder.resolve()
    manifest = load(checked(folder / "manifest.json", expected))
    names, items = plan(versions)
    if partial:
        names = [n for n in names if n not in EXTENSIONS]
    require(manifest.keys() == {"inputs", "packages"} and manifest["packages"].keys() == set(names), "清单包集合不符")
    require({f.name for f in folder.iterdir()} == {"manifest.json", "feed", "symbols"}, "交接目录含其他材料")
    for kind, sub in (("nupkg", "feed"), ("snupkg", "symbols")):
        files = {n + "." + versions[n] + "." + kind for n in names if kind == "nupkg" or n != ENGINE}
        require({p.name for p in (folder / sub).iterdir()} == files, f"{sub} 存在多件或缺件")
    legacy = not partial and expected == LEGACY_SHA
    historical = expected in (LEGACY_SHA, SOURCE_MANIFEST_SHA, FINAL_MANIFEST_SHA)
    inputs = manifest["inputs"]
    final = not partial and expected == FINAL_MANIFEST_SHA
    if "revision" in inputs:
        require(not partial and not historical, "修订不能混用历史或部分批次")
        verify_revision(inputs, manifest["packages"][TELEMETRY])
        final = True
    if legacy:
        require(inputs["changes"].keys() == WORKERS | {SETUP} and inputs["changes"][SETUP] == SETUP_SHA,
                "历史差异不符")
    else:
        verify_sources(inputs, partial)
    for name in names:
        actual = read_pair(folder, name, versions, items, inputs, legacy=legacy, final=final, historical=historical)
        require(actual == manifest["packages"][name], f"{name} 实物与清单不符")
    return manifest


def pinned_commit(release, repo):
    require(re.fullmatch("[0-9a-f]{40}", release), "发行仓提交不符")
    record = git(ROOT, "ls-tree", release, "--", repo).decode().split()
    require(len(record) == 4 and record[:2] == ["160000", "commit"] and record[3] == repo, "生产指针不符 " + repo)
    return record[2]


def worker_approval(files):
    require(WORKERS <= files.keys(), "工作者和注册点须全部核准")
    # 与独立批准表相同的 JSON 字节格式。不能用待验清单自行指定新摘要。
    workers = {name: files[name] for name in WORKERS}
    raw = (json.dumps(workers, indent=2, sort_keys=True) + "\n").encode()
    require(sha(raw) == APPROVAL_SHA, "工作者提交与批准表不符")
    return workers


def verify_sources(inputs, partial):
    require(inputs["changes"] == {}, "正式候选禁止源码差异")
    release = inputs["releaseCommit"]
    for repo in (CLASSIC, COLLECTION):
        require(inputs["base"][repo] == pinned_commit(release, repo), "生产提交不符 " + repo)
    for name in ("prepare_106_stable_packages.py", "release_plan.py", "stable106.targets"):
        data = git(ROOT, "cat-file", "blob", release + ":eng/" + name)
        require(sha(data) == inputs["tools"][name], "制备工具与提交不符 " + name)
    files = inputs["files"][CLASSIC]
    expected = {SETUP: SETUP_SHA}
    if not partial:
        require(inputs["priorTools"] == inputs["tools"], "两阶段工具不一致")
        require(inputs["overlaySha256"] == APPROVAL_SHA, "批准表摘要不符")
        expected.update(worker_approval(files))
    for name, value in expected.items():
        data = git(ROOT / CLASSIC, "cat-file", "blob", inputs["base"][CLASSIC] + ":" + name)
        require(files.get(name) == value == sha(data), "Git 源码不符 " + name)


def approved_overlay(path, expected):
    require(expected == APPROVAL_SHA, "批准表摘要不符")
    return load(checked(path, expected))


def extend(job, base, base_sha, overlay, overlay_sha):
    previous = verify(base, base_sha, job.versions, partial=True)
    prior = previous["inputs"]
    require(prior["external"] == job.inputs["external"], "两阶段第三方输入不一致")
    for key in ("releaseCommit", "tools", "versionsSha256"):
        require(prior[key] == job.inputs[key], "两阶段输入不一致 " + key)
    require(prior["base"][CLASSIC] == job.inputs["base"][CLASSIC], "两阶段经典仓基线不一致")
    for name, row in previous["packages"].items():
        if name != ENGINE:
            for key in ("nupkg", "snupkg"):
                part = row[key]
                shutil.copyfile(checked(base / part["path"], part["sha256"]), job.work / part["path"])
    workers = approved_overlay(overlay, overlay_sha)
    root = job.work / CLASSIC
    require(workers == worker_approval(job.inputs["files"][CLASSIC]), "工作者源码不符")
    for name, expected in workers.items():
        checked(root / name, expected)
    # 原扩展目标限定历史编号。仅在导出副本保留实际映射引用检查，稳定版用独立目标约束。
    props = "nupkg/unified-extensions.props"
    raw = git(ROOT / CLASSIC, "show", job.inputs["base"][CLASSIC] + ":" + props)
    check = ET.fromstring(raw).find("./Target[@Name='CheckMitExtensionAssets']")
    require(check is not None, "缺少实际映射引用检查")
    target = ET.fromstring('<Project><ItemGroup><PackageReference Update="Hangfire.Core" Version="1.8.25"/>'
                           '<PackageReference Update="Microsoft.SourceLink.GitHub" Version="11.0.101"/>'
                           '</ItemGroup></Project>')
    target.append(check)
    ET.ElementTree(target).write(root / props, encoding="utf-8")
    job.inputs["extensionTargets"] = {"original": sha(raw), "applied": digest(root / props)}
    job.inputs["priorTools"] = prior["tools"]
    job.inputs["priorManifest"] = base_sha
    job.inputs["overlaySha256"] = overlay_sha
    job.inputs["base"].update(prior["base"])
    job.inputs["files"][COLLECTION] = prior["files"][COLLECTION]
    job.inputs["files"][CLASSIC].update(prior["files"][CLASSIC])
    for key in ("graphs", "materials", "binaries", "assets"):
        job.inputs[key] = prior[key]


def select(job, output, partial):
    require(not output.exists(), "禁止覆盖已入选候选")
    packages = {}
    expected = {name[3:] for name in job.names if name != ENGINE and (name in EXTENSIONS) != partial}
    require({p.name for p in (job.work / "intermediate").iterdir()} == expected, "制备工程集合不符")
    for project in (job.work / "intermediate").iterdir():
        name = "Du." + project.name
        assets = checked(project / "project.assets.json", job.inputs["assets"][name])
        current = validate_graph(assets, job.cache, job.external, job.feed, job.versions,
                                 expected_deps(job.items[name, "nupkg"], job.versions))
        require(current == job.inputs["graphs"][name], "末态还原图变化 " + name)
    for name in job.names:
        if partial and name in EXTENSIONS:
            continue
        packages[name] = read_pair(job.work, name, job.versions, job.items, job.inputs)
    write(job.work / "manifest.json", {"inputs": job.inputs, "packages": packages})
    expected = digest(job.work / "manifest.json")
    output.mkdir()
    for sub in ("feed", "symbols"):
        shutil.copytree(job.work / sub, output / sub)
    shutil.copyfile(job.work / "manifest.json", output / "manifest.json")
    verify(output, expected, job.versions, partial=partial)
    return expected


def finalize_archive(raw, target, name, kind, materials):
    edits = {name + ".nuspec": (f"<releaseNotes>{NOTES}</releaseNotes>",
                               f"<releaseNotes>{FINAL_NOTES}</releaseNotes>")}
    if kind == "nupkg":
        edits["README.md"] = (CANDIDATE_GUIDE, FINAL_GUIDE)
        if name in COMPONENT_EDITS:
            edits["COMPONENT.md"] = ("本候选", "本组件")
    with ZipFile(BytesIO(raw)) as original, ZipFile(target, "x") as result:
        require(edits.keys() <= set(original.namelist()), name + " 缺少待定稿成员")
        for info in original.infolist():
            data = original.read(info)
            member = info.filename
            if member in edits:
                before, after = edits[member]
                require(data.count(before.encode()) == 1, name + " 定稿原文不符 " + member)
                data = data.replace(before.encode(), after.encode())
                if member in materials:
                    materials[member] = sha(data)
            result.writestr(info, data)


def finalize(source, versions_file, output):
    source = source.resolve()
    require(not output.exists() and not output.is_symlink(), "禁止覆盖已有输出")
    output = output.resolve()
    require(not output.is_relative_to(source), "定稿目录必须在原件目录之外")
    versions = load(checked(versions_file, VERSIONS_SHA))
    manifest = verify(source, SOURCE_MANIFEST_SHA, versions)
    inputs = manifest["inputs"]
    names, items = plan(versions)
    output.mkdir()
    for sub in ("feed", "symbols"):
        (output / sub).mkdir()
    for name in names:
        row = manifest["packages"][name]
        for kind in ("nupkg", "snupkg"):
            entry = row[kind]
            if entry is None:
                continue
            target = output / entry["path"]
            raw = (source / entry["path"]).read_bytes()
            require(sha(raw) == entry["sha256"], name + " 定稿输入已变化")
            if name == ENGINE:
                with target.open("xb") as stream:
                    stream.write(raw)
            else:
                finalize_archive(raw, target, name, kind, inputs["materials"][name])
                row[kind] = describe(target)
        require(read_pair(output, name, versions, items, inputs, final=True, historical=True) == row, name + " 定稿实物不符")
    write(output / "manifest.json", manifest)
    checked(output / "manifest.json", FINAL_MANIFEST_SHA)
    return FINAL_MANIFEST_SHA


def verify_revision(inputs, row):
    revision = inputs["revision"]
    require(revision["parentManifestSha256"] == FINAL_MANIFEST_SHA and revision["package"] == TELEMETRY,
            "修订母本或范围不符")
    require(pinned_commit(revision["releaseCommit"], CLASSIC) == inputs["base"][CLASSIC], "修订生产提交漂移")
    for tool in (Path(__file__), Path(release_plan.__file__), Path(__file__).with_name("stable106.targets")):
        checked(tool, revision["tools"][tool.name])
    for name in ("inspect.csproj", "Program.cs"):
        require(revision["tools"][name] == inputs["tools"][name], "修订检查器漂移")
    lock = (json.dumps(inputs["external"], sort_keys=True, indent=2) + "\n").encode()
    require(sha(lock) == revision["lockSha256"], "修订离线锁不符")
    graph = inputs["graphs"][TELEMETRY]
    for name, version in row["dependencies"].items():
        require(graph.get(name) == version.strip("[]"), "修订还原图不符 " + name)


def revise(args):
    """在独立目录仅替换观测包对，保留母本制备信息和未变归档。"""
    source, output = args.source.resolve(), args.output.resolve()
    require(not args.output.is_symlink() and not output.exists() and
            all(not path.is_relative_to(source) for path in (output, args.work.resolve())), "修订目录不独立")
    versions = load(checked(args.versions, VERSIONS_SHA))
    manifest = verify(source, FINAL_MANIFEST_SHA, versions)
    inputs, rows = manifest["inputs"], manifest["packages"]
    job = Build(args)
    job.prepare([TELEMETRY, "Du.Abp.Serilog"])
    require(job.inputs["base"][CLASSIC] == inputs["base"][CLASSIC] and
            job.inputs["files"][CLASSIC].items() <= inputs["files"][CLASSIC].items(), "修订源码不符")
    core = rows["Du.Abp"]["nupkg"]
    shutil.copyfile(checked(source / core["path"], core["sha256"]), job.work / core["path"])
    job.build(TELEMETRY)
    inputs["revision"] = {"parentManifestSha256": FINAL_MANIFEST_SHA, "package": TELEMETRY,
                          "releaseCommit": job.inputs["releaseCommit"], "tools": job.inputs["tools"],
                          "lockSha256": args.lock_sha256}
    inputs["external"] = job.inputs["external"]
    for key in ("graphs", "assets", "materials", "binaries"):
        inputs[key][TELEMETRY] = job.inputs[key][TELEMETRY]
    output.mkdir()
    for sub in ("feed", "symbols"):
        (output / sub).mkdir()
    for name, row in rows.items():
        for kind in ("nupkg", "snupkg"):
            entry = row[kind]
            if entry is None:
                continue
            path = entry["path"]
            if name == TELEMETRY:
                finalize_archive((job.work / path).read_bytes(), output / path, name, kind, inputs["materials"][name])
                require(digest(output / path) != entry["sha256"], "修订实物未变化")
            else:
                shutil.copyfile(source / path, output / path)
                checked(output / path, entry["sha256"])
    rows[TELEMETRY] = read_pair(output, TELEMETRY, versions, job.items, inputs, final=True)
    write(output / "manifest.json", manifest)
    expected = digest(output / "manifest.json")
    verify(output, expected, versions)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("prepare", "complete", "verify", "finalize", "revise"):
        sub = commands.add_parser(action)
        sub.add_argument("--versions", required=True, type=Path)
        sub.add_argument("--output", required=True, type=Path)
        if action in ("finalize", "revise"):
            sub.add_argument("--source", required=True, type=Path)
        if action == "finalize":
            continue
        if action == "verify":
            sub.add_argument("--sha256", required=True)
            continue
        sub.add_argument("--lock-sha256", required=True)
        for name in ("work", "reference", "external", "lock"):
            sub.add_argument("--" + name, required=True, type=Path)
        if action == "complete":
            for name in ("base", "overlay"):
                sub.add_argument("--" + name, required=True, type=Path)
                sub.add_argument("--" + name + "-sha256", required=True)
    args = parser.parse_args()
    require(sys.version_info >= (3, 12), "需要 Python 3.12 或以上")
    if args.action in ("finalize", "revise"):
        os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
        print(revise(args) if args.action == "revise" else finalize(args.source, args.versions, args.output))
        return
    if args.action == "verify":
        verify(args.output, args.sha256, load(args.versions))
        print("27 个主包和 26 个新符号包实物核对通过")
        return
    require(not args.output.exists(), "禁止覆盖已有输出")
    job = Build(args)
    partial = args.action == "prepare"
    names = [n for n in job.names if n != ENGINE and (n in EXTENSIONS) != partial]
    job.prepare(names)
    if not partial:
        extend(job, args.base, args.base_sha256, args.overlay, args.overlay_sha256)
    for name in names:
        job.build(name)
    print(select(job, args.output.resolve(), partial))


if __name__ == "__main__":
    main()
