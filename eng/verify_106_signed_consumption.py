#!/usr/bin/env python3
"""10.6 入选副本的本地作者签名、独立验签与纯包消费核对。"""

import argparse
from datetime import UTC, datetime
from hashlib import sha256 as digest
import json
from pathlib import Path
import re
import shutil
import ssl
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from r4_public_release import SIGNATURE, compare_packages, member_digests, signature_report
from verify import read_json, require, sha256
from verify_unified_consumer import ENGINE, SIGNED_ENGINE, check_graph, check_pruned_options, controlled, metadata

ENG = Path(__file__).resolve().parent
TOOLS = ENG / "signed-106"
SDK = "10.0.405"
ENGINE_CERT = "1F4B311D9ACC115C8DC8018B5A49E00FCE6DA8E2855F9F014CA6F34570BC482D"
DRIVERS = {"Hangfire.InMemory": "1.0.0", "Microsoft.EntityFrameworkCore.SqlServer": "10.0.16"}
UPDATED = {"System.Linq.Dynamic.Core": "1.8.2", "HtmlSanitizer": "11.0.103",
           "AngleSharp": "1.11.3", "AngleSharp.Css": "1.6.1"}


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def portable(folder, rows):
    folder.mkdir()
    project = ET.Element("Project", Sdk="Microsoft.NET.Sdk")
    props = ET.SubElement(project, "PropertyGroup")
    for name, value in {"TargetFramework": "net10.0", "OutputType": "Exe", "IsPackable": "false",
                        "ImplicitUsings": "enable", "UseAppHost": "false",
                        "RestorePackagesPath": "$(MSBuildThisFileDirectory)cache",
                        "RestoreConfigFile": "$(MSBuildThisFileDirectory)NuGet.Config"}.items():
        ET.SubElement(props, name).text = value
    items = ET.SubElement(project, "ItemGroup")
    ET.SubElement(items, "FrameworkReference", Include="Microsoft.AspNetCore.App")
    ET.SubElement(items, "None", Update="assemblies.txt", CopyToOutputDirectory="Always")
    versions = {n: r["version"] for n, r in rows.items()} | DRIVERS
    for name, version in sorted(versions.items()):
        ET.SubElement(items, "PackageReference", Include=name, Version=f"[{version}]")
    ET.indent(project)
    ET.ElementTree(project).write(folder / "Probe.csproj.in", encoding="utf-8")
    dlls = sorted(Path(r["dll"]["path"]).stem for r in rows.values())
    (folder / "assemblies.txt").write_text("\n".join(dlls) + "\n", encoding="utf-8")
    shutil.copyfile(TOOLS / "Probe.cs", folder / "Probe.cs")
    write_json(folder / "global.json", {"sdk": {"version": SDK, "rollForward": "disable"}})


def config(path, feed, external, rows):
    root = ET.Element("configuration")
    for key in ("packageSources", "fallbackPackageFolders", "packageSourceMapping"):
        ET.SubElement(ET.SubElement(root, key), "clear")
    for key, directory, names in (("signed", feed, rows), ("external", external, ["*"])):
        ET.SubElement(root.find("packageSources"), "add", key=key, value=str(directory.resolve()))
        item = ET.SubElement(root.find("packageSourceMapping"), "packageSource", key=key)
        for name in sorted(names):
            ET.SubElement(item, "package", pattern=name)
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8")


def run(command, log, *, cwd, success=True):
    with log.open("xb") as stream:
        result = subprocess.run(command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT)
    output = log.read_text(encoding="utf-8")
    require((result.returncode == 0) == success, f"退出码 {result.returncode} 不符，见 {log}")
    return output


def sandbox(work, sdk, image, command, log, *, success=True, mounts=()):
    require(re.fullmatch(r"sha256:[a-f0-9]{64}", image), "请指定本机镜像完整 ID")
    env = ["DOTNET_ROOT=/isolated", "PATH=/isolated:/usr/bin:/bin", "HOME=/tmp", "DOTNET_NOLOGO=1",
           "DOTNET_CLI_TELEMETRY_OPTOUT=1", "DOTNET_GENERATE_ASPNET_CERTIFICATE=false",
           "MSBUILDDISABLENODEREUSE=1", "NUGET_CERT_REVOCATION_MODE=offline",
           "DOTNET_NUGET_SIGNATURE_VERIFICATION=true", "DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1",
           "DOTNET_CLI_UI_LANGUAGE=en-US", "TZ=UTC"]
    # 验签进程的临时证书库随容器销毁。只挂载独占运行目录和只读 SDK。
    return run(["docker", "--host", "unix:///var/run/docker.sock", "run", "--pull=never", "--rm",
                "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                "--tmpfs", "/tmp:exec,size=2g", "--tmpfs", "/etc/pki:rw,noexec,size=5m",
                "-v", f"{sdk.resolve()}:/isolated:ro", "-v", f"{work.resolve()}:/work", "-w", "/work",
                *(arg for path, dest in mounts for arg in ("-v", f"{path.resolve()}:{dest}:ro")),
                *(arg for item in env for arg in ("-e", item)), image, "sh", "-ec",
                f'test "$(dotnet --version)" = {SDK}\n' + command], work / log, cwd=work, success=success)


TRUST = """
p=/etc/pki/ca-trust/extracted/pem
mkdir -p "$p"
cat /isolated/sdk/10.0.405/trustedroots/codesignctl.pem signed/author.pem > "$p/objsign-ca-bundle.pem"
"""
CRLS = """
mkdir -p "$HOME/.dotnet/corefx/cryptography"
cp -R crls "$HOME/.dotnet/corefx/cryptography/"
"""


def public_fingerprint(path):
    pem = path.read_text(encoding="ascii")
    require(not path.is_symlink() and path.stat().st_nlink == 1 and
            re.fullmatch(r"-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+\n-----END CERTIFICATE-----\n?", pem),
            f"{path.name} 必须是唯一的公证书")
    return digest(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


def timestamp_mount(work, sdk):
    # Linux NuGet 仅从 SDK 取时间戳根。保留原根，单文件只读挂载仅在本次容器可见。
    relative = Path("sdk") / SDK / "trustedroots/timestampctl.pem"
    bundle = work / "timestampctl.pem"
    with bundle.open("xb") as stream:
        stream.write((sdk / relative).read_bytes() + b"\n" + (work / "signed/tsa.pem").read_bytes())
    return bundle, Path("/isolated") / relative


def verify_log(output, fingerprint, repository=False, *, tsa=None):
    require("Successfully verified package" in output and
            not re.search(r"chain building issue|RevocationStatusUnknown|OfflineRevocation|^\s*(warn|error)\s*:",
                          output, re.M | re.I),
            "证书链、吊销状态或签名验证异常")
    if repository:
        report = signature_report(output, {ENGINE_CERT})
        require(report["owners"] == ["dusdong"] and fingerprint == ENGINE_CERT, "引擎仓库签名身份不符")
        return report | {"kind": "repository"}
    times = re.findall(r"^Timestamp: (.+)$", output, re.M)
    require(tsa and tsa != fingerprint and len(times) == 1 and
            re.findall(r"^Signature type: (.*)$", output, re.M) == ["Author"] and
            re.findall(r"^  SHA256 hash: (.*)$", output, re.M) == [fingerprint, tsa],
            "临时作者、时间戳证书或签名类型不符")
    return datetime.strptime(times[0], "%m/%d/%Y %H:%M:%S").replace(tzinfo=UTC)


def check_timestamp(record, cert, tsa, start, end):
    stamp = datetime.fromisoformat(record["timestampUtc"])
    until = datetime.fromisoformat(record["validUntilUtc"])
    require(cert != tsa and record["certificateSha256"] == cert and record["timestampCertificateSha256"] == tsa
            and re.fullmatch("[a-f0-9]{64}", record["timestampTokenSha256"])
            and stamp.tzinfo == UTC and start <= stamp <= end <= datetime.now(UTC) < until,
            "时间戳、证书绑定或有效期不符")
    return stamp


def verify_engine(work, sdk, image, engine, crls):
    require(sha256(engine) == SIGNED_ENGINE, "复用引擎整件摘要不符")
    shutil.copyfile(engine, work / "engine.nupkg")
    (work / "crls").mkdir()
    for path in crls.glob("*.crl"):
        shutil.copyfile(path, work / "crls" / path.name)
    output = sandbox(work, sdk, image, CRLS +
                     f"dotnet nuget verify --all --verbosity detailed --certificate-fingerprint {ENGINE_CERT} engine.nupkg",
                     "engine.log")
    return verify_log(output, ENGINE_CERT, True) | {"signatureSha256": member_digests(engine)[SIGNATURE]}


def sign_copies(work, sdk, image):
    (work / "Signer").mkdir()
    for name in ("Signer.csproj", "Program.cs"):
        shutil.copyfile(TOOLS / "Signer" / name, work / "Signer" / name)
    if not (work / "NuGet.Config").exists():
        (work / "NuGet.Config").write_text("<configuration><packageSources><clear/></packageSources></configuration>")
    start = datetime.now(UTC)
    output = sandbox(work, sdk, image, """
dotnet build Signer/Signer.csproj -c Release -nr:false --configfile NuGet.Config
dotnet Signer/bin/Release/net10.0/Signer.dll unsigned signed
""", "sign.log")
    end = datetime.now(UTC)
    cert = public_fingerprint(work / "signed/author.pem")
    tsa = public_fingerprint(work / "signed/tsa.pem")
    require(output.strip().splitlines()[-2:] == [cert.upper(), tsa.upper()], "签名进程公证书不符")
    write_json(work / "window.json", {"startUtc": start.isoformat(), "endUtc": end.isoformat()})
    sandbox(work, sdk, image, TRUST + f"""
mkdir verification
for pkg in signed/*.nupkg; do
    dotnet nuget verify --all --verbosity detailed --certificate-fingerprint {cert.upper()} "$pkg" > "verification/$(basename "$pkg").log" 2>&1
done
dotnet Signer/bin/Release/net10.0/Signer.dll inspect signed > timestamps.jsonl
""", "verify.log", mounts=[timestamp_mount(work, sdk)])
    records = {}
    for line in (work / "timestamps.jsonl").read_text().splitlines():
        identity = json.loads(line)
        name = identity.pop("file")
        require(Path(name).name == name and name not in records, "时间戳记录重复或路径越界")
        new = work / "signed" / name
        log = work / "verification" / (new.name + ".log")
        reported = verify_log(log.read_text(), cert.upper(), tsa=tsa.upper())
        stamp = check_timestamp(identity, cert, tsa, start, end)
        require(stamp.replace(microsecond=0) == reported, f"{name} 时间戳与 NuGet 不符")
        compare_packages(work / "unsigned" / new.name, new)
        records[name] = identity | {"kind": "test-author", "signatureSha256": member_digests(new)[SIGNATURE],
                                    "verifiedSha256": sha256(new), "logSha256": sha256(log)}
    require(records.keys() == {f.name for f in (work / "unsigned").iterdir()}, "签后副本集合不符")
    return records


def baseline_assets(work, rows, previous, source):
    # 从既发仓库签名主包取既有 DLL，按冻结资产摘要复核，不能以同名或同版代替。
    from next_major_public import mit14_inputs
    _, items, _ = mit14_inputs()
    (work / "previous").mkdir()
    (work / "candidate").mkdir()
    (work / "symbols").mkdir()
    shutil.copyfile(TOOLS / "Api.csproj", work / "Api.csproj")
    for filename in ("Program.cs", "InspectDll.csproj"):
        shutil.copyfile(ENG / "r4-inspection" / filename, work / filename)
    for name, row in rows.items():
        old = items[name, "nupkg"]
        require(old["asset"]["path"] == row["dll"]["path"], f"{name} DLL 目标或名称漂移")
        for archive, item, destination in (
                (previous / old["fileName"], old["asset"], "previous"),
                (source / row["nupkg"]["path"], row["dll"], "candidate"),
                (source / row["snupkg"]["path"] if row["snupkg"] else None, row["pdb"], "symbols")):
            if archive is None:
                require(item == items[name, "snupkg"]["asset"], "复用引擎符号摘要不符")
                continue
            with ZipFile(archive) as z:
                data = z.read(item["path"])
            require(digest(data).hexdigest() == item["sha256"], f"{archive.name} 资产摘要不符")
            with (work / destination / Path(item["path"]).name).open("xb") as stream:
                stream.write(data)


def compatibility(work, sdk, image):
    sandbox(work, sdk, image, """
dotnet msbuild Api.csproj -t:Compare -nr:false -v:normal
dotnet build InspectDll.csproj -c Release --configfile NuGet.Config -nr:false
mkdir pairs
for file in candidate/*.dll; do
    name=$(basename "$file" .dll)
    test "$name" != AutoMapper || continue
    dotnet bin/Release/net10.0/InspectDll.dll --symbol "$file" "symbols/$name.pdb" > "pairs/$name.json"
done
""", "compatibility.log")
    pairs = {p.stem: read_json(p) for p in (work / "pairs").glob("*.json")}
    require(len(pairs) == 26, "符号配对缺件")
    return pairs


def receive(source, expected):
    from prepare_106_stable_packages import verify
    require(sha256(source / "manifest.json") == expected, "制备清单独立摘要不符")
    data = read_json(source / "manifest.json")
    versions = {name: row["version"] for name, row in data["packages"].items()}
    manifest = verify(source, expected, versions)
    for sub in ("feed", "symbols"):
        for path in (source / sub).iterdir():
            require(path.stat().st_nlink == 1, f"不能接收硬链接 {path.name}")
            with ZipFile(path) as z:
                names = z.namelist()
            require(len(names) == len({n.casefold() for n in names}), f"{path.name} 成员重名")
    return manifest


def sign_batch(args):
    from prepare_106_stable_packages import LEGACY_SHA, describe
    require(args.sha256 != LEGACY_SHA, "历史候选仅可只读复核，禁止重签")
    source, expected, work = args.source.resolve(), args.sha256, args.work.resolve()
    manifest = receive(source, expected)
    rows = manifest["packages"]
    work.mkdir()
    (work / "unsigned").mkdir()
    for name, row in rows.items():
        path = source / row["nupkg"]["path"]
        if name != ENGINE:
            dst = work / "unsigned" / path.name
            shutil.copyfile(path, dst)
            require(sha256(dst) == row["nupkg"]["sha256"], f"{name} 副本摘要不符")
    engine = source / rows[ENGINE]["nupkg"]["path"]
    repository = verify_engine(work, args.sdk, args.image, engine, args.crls)
    baseline_assets(work, rows, args.previous, source)
    (work / "NuGet.Config").write_text("<configuration><packageSources><clear/></packageSources></configuration>")
    pairs = compatibility(work, args.sdk, args.image)
    signatures = sign_copies(work, args.sdk, args.image)
    out = work / "selected"
    out.mkdir()
    (out / "feed").mkdir()
    shutil.copytree(source / "symbols", out / "symbols")
    shutil.copyfile(work / "signed/author.pem", out / "author.pem")
    shutil.copyfile(work / "signed/tsa.pem", out / "tsa.pem")
    for name, row in rows.items():
        original = source / row["nupkg"]["path"]
        target = out / row["nupkg"]["path"]
        shutil.copyfile(work / "engine.nupkg" if name == ENGINE else work / "signed" / target.name, target)
        if name == ENGINE:
            require(sha256(target) == SIGNED_ENGINE, "引擎归档漂移")
            row["signature"] = repository
        else:
            compare_packages(original, target)
            require(sha256(target) == signatures[target.name]["verifiedSha256"], f"{name} 验签后发生更改")
            require(sha256(out / row["snupkg"]["path"]) == row["snupkg"]["sha256"], f"{name} 符号归档漂移")
            row["signature"] = signatures[target.name]
        row["originalNupkg"] = row["nupkg"]
        row["nupkg"] = describe(target)
    receive(source, expected)
    portable(out / "portable", rows)
    manifest["buildManifestSha256"] = expected
    manifest["evidence"] = {"sdk": SDK, "image": args.image, "pairs": pairs,
                            "engineLogSha256": sha256(work / "engine.log"),
                            "apiLogSha256": sha256(work / "compatibility.log"),
                            "signingWindow": read_json(work / "window.json"),
                            "timestampPublicCertificateSha256": sha256(out / "tsa.pem"),
                            "portable": {p.name: sha256(p) for p in (out / "portable").iterdir()},
                            "publicCertificateSha256": sha256(out / "author.pem")}
    write_json(out / "manifest.json", manifest)
    print(sha256(out / "manifest.json"))


def selected(folder, expected):
    from prepare_106_stable_packages import FINAL_MANIFEST_SHA, SOURCE_MANIFEST_SHA, expected_deps, plan
    require(sha256(folder / "manifest.json") == expected, "签后清单独立摘要不符")
    data = read_json(folder / "manifest.json")
    rows = data["packages"]
    versions = {k: row["version"] for k, row in rows.items()}
    names, original = plan(versions)
    require(re.fullmatch("[a-f0-9]{64}", data["buildManifestSha256"]), "缺少制备摘要")
    historical = data["buildManifestSha256"] in (SOURCE_MANIFEST_SHA, FINAL_MANIFEST_SHA)
    pem = folder / "author.pem"
    require(sha256(pem) == data["evidence"]["publicCertificateSha256"], "测试公证书摘要不符")
    fingerprint = public_fingerprint(pem)
    tsa = folder / "tsa.pem"
    require(sha256(tsa) == data["evidence"]["timestampPublicCertificateSha256"], "时间戳公证书摘要不符")
    tsa_fingerprint = public_fingerprint(tsa)
    window = data["evidence"]["signingWindow"]
    require({p.name: sha256(p) for p in (folder / "portable").iterdir()} == data["evidence"]["portable"],
            "消费工程或文件集合不符")
    for sub, kind in (("feed", "nupkg"), ("symbols", "snupkg")):
        files = {f"{n}.{versions[n]}.{kind}" for n in names if kind == "nupkg" or n != ENGINE}
        require({p.name for p in (folder / sub).iterdir()} == files, f"{sub} 存在缺件或多件")
        for name, row in rows.items():
            if kind == "snupkg" and name == ENGINE:
                continue
            path = folder / sub / f"{name}.{versions[name]}.{kind}"
            recorded = row[kind]
            require(path.resolve() == path and recorded["path"] == f"{sub}/{path.name}" and
                    path.stat().st_size == recorded["bytes"] and sha256(path) == recorded["sha256"],
                    f"{name} 签后实物不符")
            if kind == "nupkg":
                sig = row["signature"]
                require(sig["signatureSha256"] == member_digests(path).get(SIGNATURE), f"{name} 签名成员不符")
                if name == ENGINE:
                    require(sig["kind"] == "repository" and sig["certificateSha256"] == ENGINE_CERT.lower()
                            and sha256(path) == SIGNED_ENGINE, "引擎签名不符")
                else:
                    check_timestamp(sig, fingerprint, tsa_fingerprint, datetime.fromisoformat(window["startUtc"]),
                                    datetime.fromisoformat(window["endUtc"]))
                    require(sig["kind"] == "test-author" and sig["verifiedSha256"] == recorded["sha256"],
                            f"{name} 作者不符")
                require(row["dependencies"] == expected_deps(original[name, "nupkg"], versions, historical=historical),
                        f"{name} 原始声明不符")
    return rows


def check_runtime(receipt, expected, path):
    require(receipt["Id"] == 2 and receipt["mapped"] == 3 and receipt["job"] is True and
            receipt["cleaned"] == ["<b>ok</b>child", "<b>ok</b>"], "行为回执不符")
    if "OpenTelemetry.Instrumentation.Hangfire.dll" in expected:
        require(type(receipt.get("jobSpans")) is int and receipt["jobSpans"] == 1, "缺少唯一的作业跨度")
    for dll, checksum in expected.items():
        found = [a for a in receipt["loaded"] if a["name"].casefold() == dll[:-4].casefold()]
        require(len(found) == 1 and found[0]["sha256"] == checksum and found[0]["context"] == "Default"
                and found[0]["path"] == str(path / dll), f"{dll} 实载身份、上下文、路径或摘要不符")


def check_consumption(rows, work, external):
    assets = work / "probe/obj/project.assets.json"
    data = read_json(assets)
    output = work / "probe/bin/Release/net10.0"
    deps = read_json(output / "Probe.deps.json")
    runtime = deps["targets"][deps["runtimeTarget"]["name"]]
    restore = data["project"]["restore"]
    graph = data["targets"]["net10.0"]
    require(set(restore["sources"]) == {"/feed", "/external"} and
            {Path(p) for p in data["packageFolders"]} == {Path("/work/cache")} and
            restore["packagesPath"] == "/work/cache" and not restore.get("fallbackFolders") and
            restore["configFilePaths"] == ["/tmp/probe/NuGet.Config"],
            "还原源或缓存不符")
    require(not restore["frameworks"]["net10.0"].get("projectReferences") and
            all(v["type"] == "package" for v in graph.values()), "禁止工程替包")
    require({k for k, item in deps["libraries"].items() if item["type"] == "package"} == set(graph),
            "deps 与还原图的包集合不符")
    check_graph(data, rows, rows)
    check_pruned_options(data, rows, assets, work / "cache", output)
    require(all(f"{n}/{v}" in graph and f"{n}/{v}" in runtime for n, v in (UPDATED | DRIVERS).items()),
            "查询、清洗或测试依赖未按核准版本解析")
    declared = {f"{name}/{version}" for row in rows.values() for name, version in row["dependencies"].items()}
    require(all(("-" not in key.split("/")[1] or key in declared) and
                not key.lower().startswith("oscar.data.sqlclient/") for key in set(graph) | set(runtime)),
            "出现未登记的预发布版本或不允许的依赖")
    instrumentation = "OpenTelemetry.Instrumentation.Hangfire"
    observation = rows["Du.Abp.OpenTelemetry"]["dependencies"]
    probes = UPDATED | {name: observation[name] for name in (instrumentation, "Hangfire.Core") if name in observation}
    require(all(f"{n}/{v}" in graph and f"{n}/{v}" in runtime for n, v in probes.items()), "实测依赖解析不符")
    require((output / (instrumentation + ".dll")).is_file() == (instrumentation in probes), "插桩输出不符")
    edges = 0
    expected = {}
    records = {}
    for key, item in graph.items():
        name, version = key.split("/")
        package = f"{name}.{version}.nupkg".lower()
        cache = work / "cache" / key.lower()
        meta = read_json(cache / ".nupkg.metadata")
        archive = cache / package
        checksum = sha256(archive)
        source = "/feed" if name in rows else "/external"
        if name not in rows:
            require(sha256(external / package) == checksum, f"{key} 缓存与第三方源归档不符")
        require(meta["source"] == source and meta["contentHash"] == data["libraries"][key]["sha512"]
                and deps["libraries"][key]["sha512"] == "sha512-" + meta["contentHash"],
                f"{key} 缓存来源或内容哈希不符")
        with ZipFile(archive) as z:
            spec = metadata(z)
            require(spec.findtext("{*}id").lower() == name.lower(), f"{key} 归档身份不符")
            if name in rows:
                row = rows[name]
                require(checksum == row["nupkg"]["sha256"], f"{key} 缓存归档非入选签后件")
                declared = {e.attrib["id"]: e.attrib["version"] for e in spec.findall(".//{*}dependency")}
                require(declared == row["dependencies"], f"{key} 依赖声明不符")
                if name == ENGINE:
                    declared.pop("Microsoft.Extensions.Options")
                require(item.get("dependencies", {}) == declared, f"{key} 依赖边不符")
                edges += sum(controlled(n) for n in declared)
                dll = row["dll"]["path"]
                require(dll in item["compile"] and dll in item["runtime"] and dll in runtime[key]["runtime"],
                        f"{key} 编译、运行或 deps 资产异常")
            elif name in probes:
                dll, = [p for p in item["runtime"] if p.endswith(".dll")]
            else:
                dll = None
            if dll:
                h = digest(z.read(dll)).hexdigest()
                if name in rows:
                    require(h == rows[name]["dll"]["sha256"], f"{key} DLL 摘要漂移")
                filename = Path(dll).name
                require(sha256(cache / dll) == h == sha256(output / filename), f"{key} DLL 缓存或输出漂移")
                expected[filename] = h
        records[key] = {"sha256": checksum, "source": meta["source"], "dependencies": item.get("dependencies", {})}
    require(len(rows) == 27 and edges == 40 and len(expected) == len(rows) + len(probes), "包、边或 DLL 数量不符")
    receipt = read_json(work / "receipt.json")
    check_runtime(receipt, expected, Path("/work/probe/bin/Release/net10.0"))
    natural = {a["name"] for a in receipt["loaded"] if a["natural"]}
    require(probes.keys() <= natural, "查询、清洗或作业相关程序集只被补载，缺少自然使用")
    write_json(work / "graph.json", records)


COLD_RUN = """
export NUGET_PACKAGES=/work/cache
cp -R probe /tmp/probe
cd /tmp/probe
cp Probe.csproj.in Probe.csproj
cp /work/NuGet.Config .
dotnet restore Probe.csproj --configfile /tmp/probe/NuGet.Config --packages "$NUGET_PACKAGES" --no-http-cache -nr:false -p:NuGetAudit=false -p:RestorePackagesPath=/work/cache
dotnet build Probe.csproj -c Release --no-restore -nr:false -p:RestorePackagesPath=/work/cache
cp -R obj bin /work/probe
cd /work/probe
dotnet bin/Release/net10.0/Probe.dll /work/receipt.json
"""


def consume(args):
    folder, work = args.source.resolve(), args.work.resolve()
    rows = selected(folder, args.sha256)
    work.mkdir()
    for path in args.external.iterdir():
        require(path.name.endswith(".nupkg") and path.is_file() and not path.is_symlink(),
                "限定第三方目录只接受平面主包")
        with ZipFile(path) as archive:
            name = metadata(archive).findtext("{*}id")
            require(not controlled(name), f"第三方源出现受控包 {name}")
    (work / "signed").mkdir()
    shutil.copyfile(folder / "author.pem", work / "signed/author.pem")
    shutil.copyfile(folder / "tsa.pem", work / "signed/tsa.pem")
    shutil.copytree(folder / "portable", work / "probe")
    feed, external = Path("/feed"), Path("/external")
    config(work / "NuGet.Config", feed, external, rows)
    output = sandbox(work, args.sdk, args.image, TRUST + COLD_RUN, "consume.log",
                     mounts=[(folder / "feed", feed), (args.external, external), timestamp_mount(work, args.sdk)])
    require(not re.search(r"\bNU3\d{3}\b", output), "消费日志存在 NuGet 签名问题")
    require("OTLP traces 导出失败" not in output, "追踪导出异常，检查接收器和请求范围")
    check_consumption(rows, work, args.external)
    selected(folder, args.sha256)
    print("隔离环境内已核 27 件、40 条受控边、签后实物与实际调用。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for mode, handler in (("sign", sign_batch), ("consume", consume)):
        command = sub.add_parser(mode)
        command.set_defaults(handler=handler)
        for name in ("source", "work", "sdk"):
            command.add_argument("--" + name, type=Path, required=True)
        command.add_argument("--sha256", required=True)
        command.add_argument("--image", required=True)
        if mode == "sign":
            command.add_argument("--crls", type=Path, required=True)
            command.add_argument("--previous", type=Path, required=True)
        else:
            command.add_argument("--external", type=Path, required=True)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
