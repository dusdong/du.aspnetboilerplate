"""隔离本地候选的工具身份、离线 .NET 执行和还原图检查。"""

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
from xml.etree import ElementTree as ET

from release_contract import API_VERSION, Blocked, checked_inputs, encode
from release_mapping import TOOLS, checked_roots, digest, read, require, valid
from release_selection import ROLES, confirmed_plan
from verify import VerificationError, read_json, sha256
from verify_unified_consumer import ENGINE, OPTIONS, check_graph, check_pruned_options, check_reachable, controlled


CORE = "Du.Abp"
LOG = "Du.Abp.Castle.Log4Net"
HUB = "Du.Abp.AspNetCore.SignalR"
PROBES = {CORE, LOG, HUB}
TFM = "net10.0"
CLASSIC = "aspnetboilerplate"
PLAN = ROLES | {"plan"}
LOCAL_TOOLS = TOOLS | {"eng/" + name for name in (
    "release_prepare.py", "release_verify.py", "release_local.py", "release.targets", "release-probe/Program.cs",
    "r4-inspection/InspectDll.csproj", "r4-inspection/Program.cs", "verify.py", "verify_unified_consumer.py",
    "r2_assets.py", "r2_packages.py", "r1_restore_inventory.py", "verify_next_major_consumer.py",
    "next_major_archive.py", "next_major_runtime.py", "r2_verify.py")}
COMMON = ["--disable-build-servers", "-m:1", "-nr:false", "-p:UseSharedCompilation=false", "-p:NuGetAudit=false",
          "-p:DisableImplicitNuGetFallbackFolder=true", "-p:ImportDirectoryPackagesProps=false"]
ISOLATED = [*COMMON, "-p:ImportDirectoryBuildProps=false", "-p:ImportDirectoryBuildTargets=false"]


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save(path, value):
    raw = encode(value)
    with path.open("xb") as stream:
        stream.write(raw)
    return digest(raw)


def report(pins, **result):
    return dict(schemaVersion=API_VERSION, bindings=dict(pins), blocked=False, blockers=[], writeOperations=True,
                externalReads=False, externalWrites=False, **result)


def check_scope(docs, plan):
    require(LOCAL_TOOLS <= docs["toolchain"]["tools"].keys(), "toolchain.local")
    require(plan["upload"], "upload.empty")
    registered = set(docs["policy"]["packageIds"])
    selected = {item["packageId"] for item in plan["upload"] + plan["reuse"]}
    topology = docs.get("topology")
    if topology and topology["schemaVersion"] == 3:
        import release_evaluated as evaluated
        evaluated.registration(topology, registered)
        require(plan["schemaVersion"] == 3 and selected <= registered
                and docs["policy"]["product"] in registered, "local.coverage")
        for row in docs["versions"]["packages"]:
            evaluated.check_identity(row, topology["projects"][row["packageId"]])
        return selected
    require(docs["policy"]["product"] == CORE and selected <= registered, "local.probes")
    if topology is None:
        require(registered <= PROBES, "local.probes")
        require({CORE, LOG} <= selected, "local.coverage")
    else:
        from release_topology import PROBE_TARGETS
        require(CORE in selected and CORE not in topology["firstRelease"], "local.coverage")
    for row in docs["versions"]["packages"]:
        name = row["packageId"]
        expected = (name.removeprefix("Du."), "Abp")
        if topology is not None:
            expected = PROBE_TARGETS.get(topology["probes"][name])
        require(row["repository"] == CLASSIC and row["frameworks"] == [TFM]
                and (row["assemblyName"], row["rootNamespace"]) == expected and name == "Du." + row["assemblyName"]
                and row["project"] == f"src/{row['assemblyName']}/{row['assemblyName']}.csproj", name + ".probe")
        require(row["version"].startswith(docs["policy"]["releaseLine"] + "."), name + ".releaseLine")
    return selected


def preflight(inputs, pins, roots, *, candidate=False):
    docs = checked_inputs(inputs, pins, required=PLAN | ({"candidate"} if candidate else set()))
    checked_roots(roots, candidate=candidate)
    plan = confirmed_plan({k: inputs[k] for k in PLAN}, {k: pins[k] for k in PLAN},
                          roots={k: v for k, v in roots.items() if k != "candidate"})
    selected = check_scope(docs, plan)
    rows = {row["packageId"]: row for row in docs["versions"]["packages"] if row["packageId"] in selected}
    return docs, rows


def reserve(work, roots):
    valid(isinstance(work, Path) and work.is_absolute(), "work")
    require(work.resolve() == work and work.parent.is_dir()
            and re.fullmatch(r"[\w./ -]+", str(work)) and ".." not in work.parts
            and all(not work.is_relative_to(root) and not root.is_relative_to(work) for root in roots.values()),
            "work.isolation")
    try:
        work.mkdir(mode=0o700)
    except OSError:
        raise Blocked("独占工作目录已使用或不可创建") from None


def copy_feed(work, roots, docs):
    lock = read_json(roots["feed"] / "external-lock.json")
    require(digest(encode(lock)) == docs["source"]["feedSha256"], "feedSha256")
    external = work / "external"
    external.mkdir()
    for name, pin in lock.items():
        require(not controlled(name), "external." + name)
        data = read(roots["feed"], "external/" + name, "external")
        require(digest(data) == pin, "external." + name)
        (external / name).write_bytes(data)
    return lock


class Dotnet:
    def __init__(self, work, sdk, sources):
        self.work = work
        self.sources = sources
        self.cache = work / "cache"
        self.config = work / "NuGet.Config"
        self.commands = {}
        dotnet = shutil.which("dotnet")
        require(dotnet, "dotnet")
        self.dotnet = str(Path(dotnet).resolve())
        home, tmp = work / "home", work / "tmp"
        for folder in (home, tmp, self.cache, work / "logs"):
            folder.mkdir()
        self.env = dict(HOME=str(home), TMPDIR=str(tmp), DOTNET_CLI_HOME=str(home), NUGET_PACKAGES=str(self.cache),
                        PATH=str(Path(self.dotnet).parent) + os.pathsep + os.defpath, DOTNET_PROCESSOR_COUNT="1",
                        DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_CLI_TELEMETRY_OPTOUT="1",
                        DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", DOTNET_NOLOGO="1", DOTNET_EnableDiagnostics="0",
                        MSBUILDDISABLENODEREUSE="1", NUGET_CERT_REVOCATION_MODE="offline", LANG="en_US.UTF-8")
        config = ET.fromstring("<configuration><packageSources><clear/></packageSources>"
                               "<fallbackPackageFolders><clear/></fallbackPackageFolders></configuration>")
        for name, path in sources.items():
            ET.SubElement(config.find("packageSources"), "add", key=name, value=str(path))
        ET.ElementTree(config).write(self.config, encoding="utf-8")
        save(work / "global.json", {"sdk": {"version": sdk, "rollForward": "disable", "allowPrerelease": False}})
        require(self.run("sdk", "--version").read_text().strip() == sdk, "toolchain.dotnet")

    def run(self, label, *args, pinned_preview=()):
        log = self.work / "logs" / (label + ".log")
        command = [self.dotnet, *map(str, args)]
        receipt = dict(command=command, startedAt=utc(), exitCode=None)
        with log.open("xb") as stream:
            try:
                proc = subprocess.run(command, cwd=self.work, env=self.env, stdout=stream, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, timeout=300)
                receipt.update(exitCode=proc.returncode)
            except (OSError, subprocess.TimeoutExpired) as error:
                receipt.update(error=type(error).__name__)
        receipt.update(finishedAt=utc(), logSha256=sha256(log))
        self.commands[label] = save(log.with_suffix(".json"), receipt)
        output = log.read_bytes()
        if args[0] == "pack" and pinned_preview:
            # 仅适用于已核准原范围的稳定包。保留原日志，其他 NuGet 诊断仍逐项阻断。
            for dependency in pinned_preview:
                message = ('warning NU5104: A stable release of a package should not have a prerelease dependency. '
                           'Either modify the version spec of dependency "' + dependency
                           + '" or update the version field in the nuspec.')
                # 仅放行该次打包自身的完整诊断，包含目标文件、项目路径和依赖范围。
                pattern = (rb"(?m)^/[^:\r\n]*/NuGet\.Build\.Tasks\.Pack\.targets\(\d+,\d+\): "
                           + re.escape((message + f" [{args[1]}]").encode()) + rb"\r?$")
                output = re.sub(pattern, b"", output)
        if receipt["exitCode"] != 0 or re.search(rb"\bNU(?!1510\b)\d{4}\b", output):
            raise Blocked(f"dotnet {label} 异常，见 logs/{label}.log")
        return log

    def restore(self, label, project, args):
        self.run(label, "restore", project, "--configfile", self.config, "--no-http-cache", "--disable-parallel",
                 *args)


def asset(row, suffix):
    tfm, = row.get("frameworks", (TFM,))
    return f"lib/{tfm}/{row['assemblyName']}.{suffix}"


def dependencies(row):
    return {d["id"]: d["range"] for d in row["dependencies"]}


def rollback_rows(docs, selected):
    """按旧版本还原依赖闭包。被删除的旧边可能指向本次范围外的包。"""
    baseline = {r["packageId"]: r for r in docs["baseline"]["packages"]}
    names = baseline.keys() & set(selected)
    if "topology" in docs:
        pending = list(names)
        while pending:
            extra = (dependencies(baseline[pending.pop()]).keys() & baseline.keys()) - names
            names.update(extra)
            pending.extend(extra)
    return {name: row for name, row in baseline.items() if name in names}


def graph(cli, assets, rows, direct, approved, *, deps=None, drivers=None):
    """实际图与登记、包缓存和来源逐一比对。制备根工程可没有内部包前置。"""
    data = read_json(assets)
    restore = data["project"]["restore"]
    require(set(data["targets"]) == {TFM} and list(map(Path, data["packageFolders"])) == [cli.cache]
            and restore["packagesPath"] == str(cli.cache) and not restore.get("fallbackFolders")
            and set(restore["sources"]) == set(map(str, cli.sources.values()))
            and restore["configFilePaths"] == [str(cli.config)]
            and not restore["frameworks"][TFM].get("projectReferences"), "restore.sources")
    target = data["targets"][TFM]
    refs = data["project"]["frameworks"][TFM]["dependencies"]
    expected = {n: dict(version=r["version"], dependencies=dependencies(r), dll=dict(path=asset(r, "dll")))
                for n, r in rows.items()}
    try:
        if direct:
            check_graph(data, expected, direct)
        else:
            check_reachable(data, target, refs)
            require(not any(controlled(k.split("/")[0]) for k in target), "restore.unexpected")
    except VerificationError as error:
        raise Blocked("还原图偏差 " + str(error)) from None
    if deps is not None:
        present = {key for key, item in deps.items() if item["type"] == "package"}
        require(set(refs) == set(direct) | set(drivers or {}) and present <= target.keys(), "deps.packages")
        for name, version in (drivers or {}).items():
            require(refs[name]["target"] == "Package" and refs[name]["version"] == f"[{version}, {version}]"
                    and name + "/" + version in target, name + ".driver")
        conflicts = (cli.work / "conflicts.txt").read_text().splitlines()
    result = {}
    for key, node in target.items():
        name, version = key.split("/")
        group = "feed" if name in rows else "external"
        filename = f"{name}.{version}.nupkg"
        original = filename if name in rows else filename.lower()
        if "drivers" in cli.sources and (cli.sources["drivers"] / original).is_file():
            group = "drivers"
        folder = cli.cache / key.lower()
        cached = folder / filename.lower()
        info = read_json(folder / ".nupkg.metadata")
        checksum = sha256(cached)
        require(node["type"] == "package" and checksum == approved.get(original)
                and sha256(cli.sources[group] / original) == checksum
                and info["source"] == str(cli.sources[group]) and info["contentHash"] == data["libraries"][key]["sha512"],
                key + ".restore")
        if deps is not None and key not in present:
            # SDK 用共享框架同名程序集消解冲突，须有该包实际资产的冲突记录。
            paths = node.get("runtime", {})
            require((name == "System.ComponentModel.Annotations" or
                     (drivers is not None and name == "System.Security.Cryptography.Pkcs"))
                    and paths and all(str(folder / p) in conflicts for p in paths), key + ".conflicts")
        elif deps is not None:
            require(deps[key]["sha512"] == "sha512-" + info["contentHash"], key + ".deps")
        edges = node.get("dependencies", {})
        if name in rows:
            require(asset(rows[name], "dll") in node["compile"], key + ".compile")
            for dep, value in expected[name]["dependencies"].items():
                if controlled(dep):
                    continue
                if drivers is not None and name == ENGINE and dep == OPTIONS and value == "8.0.0" and dep not in edges:
                    try:
                        check_pruned_options(data, expected, assets, cli.cache, cli.work / "bin/Release" / TFM)
                    except VerificationError as error:
                        raise Blocked("还原图裁剪偏差 " + str(error)) from None
                else:
                    require(edges.get(dep) == value, key + ".dependencies." + dep)
        result[key] = dict(sha256=checksum, source=group, dependencies=edges)
        if deps is not None:
            result[key]["inDeps"] = key in present
    return result
