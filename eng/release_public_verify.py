"""普通批次的匿名单轮续验。已受理件只读公开源，无任何登录、派发和上传路径。"""

from concurrent.futures import Future, wait
from http.client import HTTPException, HTTPSConnection
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic
from types import SimpleNamespace
from urllib.parse import quote, urlsplit
from urllib.request import ProxyHandler, build_opener, getproxies, proxy_bypass
from uuid import uuid4
from zipfile import ZipFile, ZipInfo

import existing_106_public as evidence
from existing_106_proof import digest, now, read, regular, sync_dir, write
import next_major_public as public
import observe_106 as review
import observe_106_fetch as fetch
import observe_106_inspect as tools
import publish_106_stable as stable
import release_consumption as consumption
from release_contract import API_VERSION, Blocked, encode
import release_main_debug as debug
import release_main_progress as progress
import release_mapping as mapping
import release_scope as scope
import stable_106_report as report
from verify import VerificationError, require, sha256
from verify_unified_consumer import closure


class Waiting(Exception):
    """仅指已知的暂缺项。由范围执行器控制退避、总预算与重启。"""


def directory(path):
    require(path.absolute() == path.resolve(), "核验目录不允许链接")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def material_hashes(folder):
    # 不复用 SDK 缓存或执行产物。只复读核验原件、实物、日志和消费结果。
    files = {}
    for path, directories, names in folder.walk():
        directories[:] = sorted(set(directories) - {"home", "tmp", "bin", "obj", "cache", "http"})
        for name in names:
            file = regular(path / name)
            files[str(file.relative_to(folder))] = sha256(file)
    return files


class Checks:
    def __init__(self, host, item, work, check):
        self.host = host
        self.check = check if isinstance(check, scope.BatchGuard) else scope.BatchGuard(check)
        self.poll = self.check.poll
        self.client = public.OfficialNuGet(20)
        self.client.public = build_opener(ProxyHandler({}), fetch.NuGetRedirect())
        self.binding = dict(source=scope.SOURCE, workflowCommit=host.base["workflowCommit"],
                            manifestSha256=item["manifestSha256"], sdk=tools.SDK,
                            system=platform.system(), release=platform.release(), architecture=platform.machine())
        identity = digest(stable.encoded(self.binding))
        self.work = directory(work / identity)
        self.performed, self.reused, self.proofs = [], [], {}
        # 仅在范围执行器已持有目录排他锁的原意向内跨件共享主包。预检使用自己的独占目录。
        folder = work.parent
        while folder.name == "next":
            folder = folder.parent
        self.shared = self.work
        if work.name == "checks" and scope.location(folder.parent, item) == folder:
            self.shared = folder.parent / ("public-" + identity)

    def step(self, root, name, inputs, perform, *, document=False):
        """每次使用新目录。完整核验后原子公布回执，残留尝试不能命中。"""
        boundary = self.poll if document else self.check
        boundary()
        stage = directory(root / name)
        binding = self.binding | dict(stage=name, inputs=inputs)
        saved = list(stage.glob("verified-*.json"))
        if saved:
            require(len(saved) == 1, "同项核验回执冲突")
            proof = saved[0]
            record = review.read(proof, proof.stem.removeprefix("verified-"))
            require(record["binding"] == binding and re.fullmatch("[a-f0-9]{32}", record["attempt"]),
                    "续验输入或原件定位不符")
            folder = stage / record["attempt"]
            require(folder.is_dir() and not folder.is_symlink() and record["files"] == material_hashes(folder),
                    "已验原件丢失或变化")
            self.reused.append(name)
        else:
            self.performed.append(name)
            folder = stage / uuid4().hex
            folder.mkdir(mode=0o700)
            start = monotonic()
            record = dict(binding=binding, attempt=folder.name, startedAt=now().isoformat())
            try:
                result = perform(folder)
            finally:
                record.update(finishedAt=now().isoformat(), elapsedSeconds=round(monotonic() - start, 3))
                write(folder / "attempt.json", stable.encoded(record))
            record.update(result=result, files=material_hashes(folder))
            raw = stable.encoded(record)
            proof = stage / ("verified-" + digest(raw) + ".json")
            temporary = stage / ("partial-" + folder.name)
            write(temporary, raw)
            boundary()
            os.rename(temporary, proof)
            sync_dir(stage)
        self.proofs[name] = proof.stem.removeprefix("verified-")
        return folder, record["result"]


def download(ctx, folder, name, url):
    ctx.poll()
    event = fetch.observe(ctx.client, url, folder / name)
    result = review.observation(folder, name, url, event)
    if result["httpStatus"] == 404 or (getattr(ctx, "batch_end", False) and result["httpStatus"] != 200):
        raise Waiting("public-index")
    require(result["httpStatus"] == 200, "公开取件失败 " + name)
    return result


def _signed_baseline(folder, key, name, row, receipt, fingerprints):
    """旧件原本就是仓库签后归档，核整件同物及本次在线验签，不将其当签前输入。"""
    archive = folder / key / (key + ".nupkg")
    pin = row["nupkg"]["sha256"]
    require(sha256(archive) == receipt["downloadSha256"] == pin, "复用签后主包变化")
    review.metadata(archive, name, row)
    log = review.tool_log(folder / "inspection" / key / "signature.log", receipt["signature"], review.verify_args(key))
    require(review.ENGINE_CERT in fingerprints and not re.search(r"\bNU\d{4}\b|\bwarning\b|\boffline\b", log, re.I)
            and re.findall(r"^Verifying (\S+)$", log, re.M) == [key]
            and re.findall(r"^Successfully verified package '(.+)'\.$", log, re.M) == [key],
            "复用主包验签身份或日志不符")
    signature = review.verify_log(log, review.ENGINE_CERT, repository=True)
    require(signature["certificateSha256"] != signature["timestampCertificateSha256"]
            and review.utc(signature["timestampUtc"]) <= review.utc(receipt["signature"]["finishedAt"]),
            "复用主包时间戳不符")
    return dict(downloadSha256=pin, signature=signature | dict(state="verified", sdk=tools.SDK,
                                                              trust="sdkDefault", revocation="noWarnings"))


def verify_main(ctx, folder, key, name, row, inputs, registration):
    """复用原验签与成员比较，符号另验。签后件不依赖消费是否已完成。"""
    target = folder / key
    target.mkdir()
    for filename in ("registration.json", "registration.json.get.json"):
        write(target / filename, (registration / filename).read_bytes())
    main = target / (key + ".nupkg")
    download(ctx, target, main.name, fetch.urls(name, row["version"])[main.name])
    frozen = row["nupkg"]
    write(target / "frozen.nupkg", read(ctx.host.final / frozen["path"], frozen["sha256"]))
    resources = {}
    for file, url in fetch.RESOURCES.items():
        ctx.poll()
        resources[file] = fetch.observe(ctx.client, url, folder / file)
    fingerprints = review.certificates(folder, resources)
    capture = write(folder / "resources.json", stable.encoded(resources))
    pair = key, row, main, None, inputs
    ctx.check()
    tools.inspect(folder, capture, [pair], check=ctx.poll)
    inspection = review.read(folder / "evidence.json")
    work = folder / "inspection"
    require(inspection["captureSha256"] == capture and (work / "NuGet.Config").read_text() == review.CONFIG
            and review.tool_log(work / "sdk.log", inspection["sdk"], ["--version"]).strip() == tools.SDK,
            "验签配置或 SDK 不符")
    if row.get("signedBaseline"):
        result = _signed_baseline(folder, key, name, row, inspection["packages"][key], fingerprints)
    else:
        result = evidence.verified_pair(folder, pair, inspection, inspection["packages"][key], fingerprints)
    with ZipFile(main) as package:
        require(digest(package.read(row["dll"]["path"])) == row["dll"]["sha256"], "签后 DLL 不符")
    return result


def signed_main(ctx, item, manifest):
    name, version = item["packageId"], item["version"]
    row = manifest["packages"][name]
    require(item["asset"] == row["dll"] and item["sha256"] == row["nupkg"]["sha256"]
            and version == row["version"], "主包身份不符")
    key = f"{name}.{version}"
    links = fetch.urls(name, version)

    def listed(folder):
        event = download(ctx, folder, "registration.json", links["registration.json"])
        result = review.registration(folder / "registration.json", event, links)
        require(result["listed"] is True, "精确版本未列出")
        return result

    # 范围锁已排除多进程写入，同一主包可能同时被本件、符号和下游请求。
    lock = vars(ctx.host).setdefault("_public_locks", {}).setdefault(key, Lock())
    while not lock.acquire(timeout=1):
        ctx.poll()
    try:
        registration, event = ctx.step(ctx.shared, "registration-" + key, links, listed)
        folder, result = ctx.step(ctx.shared, "main-" + key, dict(frozen=item["sha256"], listed=event["sha256"]),
                                  lambda path: verify_main(ctx, path, key, name, row, manifest["inputs"], registration))
        main = folder / key / (key + ".nupkg")
        signed = result["downloadSha256"]
        require(sha256(main) == signed == ctx.host.signed.get(name, signed)
                and signed == item.get("prior", {}).get("signedMainSha256", signed), "同一主包签后件发生变化")
        if row["reused"]:
            verify_symbols(ctx, ctx.shared, name, row, manifest["inputs"], main, public.OLD_SYMBOL)
        return main, result
    finally:
        lock.release()


def inspector_environment(folder, poll):
    env = tools.environment(folder)
    write(folder / "global.json", stable.encoded(dict(sdk=dict(version=tools.SDK, rollForward="disable"))))
    write(folder / "NuGet.Config", tools.CONFIG.encode())
    poll()
    sdk = tools.execute(folder, env, folder / "sdk.log", ["--version"])
    require(review.tool_log(folder / "sdk.log", sdk, ["--version"]).strip() == tools.SDK, "符号检查器 SDK 不符")
    return env, sdk


def build_inspectors(ctx, identity):
    work = directory(ctx.shared / ("inspectors-" + uuid4().hex))
    env, sdk = inspector_environment(work, ctx.poll)
    sources = identity["sources"]
    builds = tools.build(work, env, sources["source"], check=ctx.check)
    files = {"global.json": identity["globalJson"], "NuGet.Config": identity["config"]}
    for tool, pin in sources.items():
        build = builds[tool]
        review.tool_log(work / tool / "build.log", build, tools.build_args(work, tool))
        require(build["sourceSha256"] == pin, "检查器构建错版")
        files.update({tool + "/Program.cs": pin, tool + "/InspectDll.csproj": tools.PROJECT_SHA,
                      tool + "/build.log": build["logSha256"]})
        # 仅复制 dotnet 执行所需的三份文件。构建目录及包缓存不参与执行。
        for suffix in (".dll", ".deps.json", ".runtimeconfig.json"):
            path = tool + "/bin/Release/net10.0/InspectDll" + suffix
            files[path] = sha256(regular(work / path))
    for path, pin in files.items():
        read(work / path, pin)
    ctx.check()
    proof = dict(tools=builds, files=files, sdk=sdk, attempt=work.name, inputs=identity)
    write(work / "build.json", stable.encoded(proof))
    return work, proof


def dotnet_sha(env):
    path = shutil.which("dotnet", path=env["PATH"])
    require(path and Path(path).is_absolute(), "未找到检查器 dotnet")
    return sha256(Path(path))


def inspectors(ctx, folder, source_sha):
    ctx.check()
    env, sdk = inspector_environment(folder, ctx.poll)
    sources = {key: digest(data) for key, data in tools.inspector_sources().items()}
    require(sources == dict(debug=tools.DEBUG_SHA, source=source_sha)
            and sha256(tools.INSPECTOR / "InspectDll.csproj") == tools.PROJECT_SHA, "符号检查器输入漂移")
    identity = dict(context=ctx.binding, sources=sources, project=tools.PROJECT_SHA, host=dotnet_sha(env),
                    config=sha256(folder / "NuGet.Config"), globalJson=sha256(folder / "global.json"),
                    args={tool: tools.build_args(Path("."), tool) for tool in sources})
    # 首个线程独占构建。等待方定期核停，失败或中断由同一个 Future 原样传播。
    pending = Future()
    future = ctx.check.builds.setdefault("inspectors", pending)
    if future is pending:
        try:
            future.set_result(build_inspectors(ctx, identity))
        except BaseException as error:
            future.set_exception(error)
            raise
    while not future.done():
        ctx.poll()
        wait([future], timeout=1)
    work, proof = future.result()
    require(identity == proof["inputs"], "本批检查器构建环境漂移")
    ctx.check()
    read(work / "build.json", digest(stable.encoded(proof)))
    read(work / "sdk.log", proof["sdk"]["logSha256"])
    for relative, pin in proof["files"].items():
        target = folder / relative
        if target.parent == folder:
            review.checked(work / relative, pin)
            review.checked(target, pin)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        write(target, read(work / relative, pin))
    return env, proof | dict(executionSdk=sdk)


def pairing(ctx, folder, name, row, inputs, main, symbols):
    key = f'{name}.{row["version"]}'
    env, proof = inspectors(ctx, folder, inputs["tools"]["Program.cs"])
    target = folder / key
    target.mkdir()
    for archive, kind in ((main, "dll"), (symbols, "pdb")):
        asset = row[kind]
        with ZipFile(archive) as package:
            require(write(target / Path(asset["path"]).name, package.read(asset["path"])) == asset["sha256"],
                    "符号归档或主包成员不符")
    receipt = dict(symbolsSha256=sha256(symbols))
    for tool in ("debug",) if row["reused"] else ("debug", "source"):
        ctx.check()
        require(dotnet_sha(env) == proof["inputs"]["host"], "检查器 dotnet 发生变化")
        for path, pin in proof["files"].items():
            if path.startswith(tool + "/bin/") or path in ("global.json", "NuGet.Config"):
                review.checked(folder / path, pin)
        receipt[tool] = tools.execute(folder, env, target / f"{tool}.log", tools.inspect_args(tool, key, row))
    for path, pin in proof["files"].items():
        review.checked(folder / path, pin)
    ctx.check()
    write(folder / "inspection.json", stable.encoded(proof | dict(receipt=receipt)))
    if row["reused"]:
        # 沿用已签引擎原判据，独立归档与调试标识均须核实。
        review.tool_log(target / "debug.log", receipt["debug"], tools.inspect_args("debug", key, row))
        return dict(debug=review.read(target / "debug.log"))
    pair = key, row, main, symbols, inputs
    result = review.pairing(folder, name, pair, proof, receipt)
    source = review.read(target / "source.log")
    links = source["sourceLink"]["documents"]
    documents = [dict(document=d["name"], url=links[d["name"]], sha256=d["hash"])
                 for d in source["documents"] if not d["generated"]]
    require(documents and len({d["document"] for d in documents}) == len(documents), "源码清单为空或重复")
    return result | dict(documents=documents)


def service_pdb(ctx, folder, debug, expected):
    urls = evidence.pdb_urls(debug)
    headers = {"SymbolChecksum": debug["checksum"], "SymbolChecksumValidationSupported": "1"}
    for i, url in enumerate(urls):
        ctx.poll()
        event, data = ctx.client.get(url, headers=headers)
        write(folder / f"request-{i}.json", stable.encoded(event))
        require(event["url"] == url, "符号请求来源不符")
        if event["httpStatus"] == 404:
            continue
        require(event["httpStatus"] == 200 and data and write(folder / "service.pdb", data) == expected,
                "公开服务 PDB 或请求结果不符")
        return dict(pdbSha256=expected, url=url)
    raise Waiting("pdb-index")


def fetch_document(output, doc):
    """普通批次和第三版采用系统配置的匿名 HTTP 代理，保留旧单件读者的指纹。"""
    proxy = urlsplit(getproxies().get("https", ""))
    if (proxy.scheme != "http" or not proxy.hostname or proxy.username is not None
            or proxy.path not in ("", "/") or proxy.query or proxy.fragment
            or proxy_bypass("raw.githubusercontent.com")):
        report.fetch_sources(output, [doc])
        return

    url = urlsplit(doc["url"])
    require(url.scheme == "https" and url.netloc == "raw.githubusercontent.com" and not url.query
            and not url.fragment, "源码来源不符")
    output.mkdir(mode=0o700)
    connection = HTTPSConnection(proxy.hostname, proxy.port or 80, timeout=20)
    try:
        connection.set_tunnel(url.netloc, 443)
        connection.request("GET", url.path)
        with connection.getresponse() as response:
            row = doc | dict(evidence="document-00.cs", http=response.status)
            write(output / "request-00.json", stable.encoded(row))
            require(response.status == 200, "源码未取得，保留原件")
            raw = response.read()
    except (OSError, HTTPException) as error:
        write(output / "failure-00.json", stable.encoded(doc | dict(error=type(error).__name__)))
        raise
    finally:
        connection.close()
    require(write(output / row["evidence"], raw) == doc["sha256"], "远程源码与嵌源不符")
    write(output / "remote.json", stable.encoded([row]))


def source_document(ctx, folder, doc):
    ctx.poll()
    try:
        fetch_document(folder / "source", doc)
    except TimeoutError as error:
        raise Waiting("source-timeout") from error
    except VerificationError as error:
        receipt = folder / "source/request-00.json"
        if receipt.exists():
            status = review.read(receipt)["http"]
            if status in (404, 408):
                raise Waiting("source-timeout" if status == 408 else "source-unavailable") from error
        raise
    return review.read(folder / "source/request-00.json")


def sources(ctx, documents):
    ctx.check()
    rows = []
    for i, doc in enumerate(documents):
        folder, result = ctx.step(ctx.work, f"document-{i}", doc, lambda path: source_document(ctx, path, doc),
                                  document=True)
        ref = folder / "source/document-00.cs"
        rows.append(result | dict(evidence=str(ref.relative_to(ctx.work))))

    def assemble(folder):
        remote = folder / "remote.json"
        args = SimpleNamespace(remote=remote, remote_sha256=write(remote, stable.encoded(rows)), sources_root=ctx.work)
        return report.remote_sources(args, documents)

    return ctx.step(ctx.work, "remote", rows, assemble)[1]


def verify_symbols(ctx, root, name, row, inputs, main, expected):
    key = f'{name}.{row["version"]}'
    filename = key + ".snupkg"
    url = fetch.urls(name, row["version"])[filename]

    def archive(folder):
        result = download(ctx, folder, filename, url)
        require(result["sha256"] == expected, "同名符号归档与冻结实物不符")
        return result

    folder, _ = ctx.step(root, "archive-" + key, dict(url=url, sha256=expected), archive)
    pins = dict(archiveSha256=expected, signedMainSha256=sha256(main))
    _, pair = ctx.step(root, "pair-" + key, pins,
                       lambda path: pairing(ctx, path, name, row, inputs, main, folder / filename))
    debug, pdb = pair["debug"], row["pdb"]
    require(debug["name"] == Path(pdb["path"]).name, "同版公开 DLL 的符号名不符")
    _, result = ctx.step(root, "pdb-" + key, dict(debug=debug, pdb=pdb),
                         lambda path: service_pdb(ctx, path, debug, pdb["sha256"]))
    if not row["reused"]:
        result = result | dict(source=sources(ctx, pair["documents"]))
    return result | pins | dict(dllSha256=row["dll"]["sha256"], debug=debug)


def verify_item(ctx, item, manifest):
    name = item["packageId"]
    mains = {i["packageId"]: i for i in ctx.host.items if i["kind"] == "main"}
    main, proof = signed_main(ctx, mains[name], manifest)
    result = dict(main=proof)
    if item["kind"] == "symbols":
        row = manifest["packages"][name]
        require(item["version"] == row["version"] and item["asset"] == row["pdb"]
                and item["sha256"] == row["snupkg"]["sha256"], "符号与同版主包不符")
        result["symbols"] = verify_symbols(ctx, ctx.work, name, row, manifest["inputs"], main, item["sha256"])
    else:
        graph = {k: dict(version=i["version"], dependencies=i["prerequisites"]) for k, i in mains.items()}
        signed = {name: proof["downloadSha256"]}
        for dependency in sorted(closure(graph, [name]) - {name}):
            _, dep = signed_main(ctx, mains[dependency], manifest)
            signed[dependency] = dep["downloadSha256"]

        def consume(folder):
            ctx.check()
            try:
                proof = consumption.consume(item, ctx.host.items, folder / "consumer", signed,
                                            external=manifest["inputs"]["external"], check=ctx.poll)
            except consumption.IndexPending as error:
                raise Waiting("restore-index") from error
            require(proof["status"] == "verified" and proof["packageId"] == name
                    and proof["version"] == item["version"], "签后消费未通过")
            return proof

        _, result["consumer"] = ctx.step(ctx.work, "consumer-" + name, signed, consume)
    return result | dict(status="verified")


def verify_batch(host, item, work, check):
    """一次只补缺少的证据，等待及剩余授权由调用方决定。"""
    check()
    row = host.row(item)
    require(15 <= row["sequence"] <= 52 and item["manifestSha256"] == stable.MANIFEST_SHA, "超出普通件范围")
    start, started = monotonic(), now().isoformat()
    ctx = Checks(host, item, work, check)
    manifest = stable.load(host.final / "manifest.json", item["manifestSha256"])
    try:
        result = verify_item(ctx, item, manifest)
    except Waiting as wait:
        result = dict(status="pending", reason=str(wait))
    check()
    timing = dict(startedAt=started, finishedAt=now().isoformat(), elapsedSeconds=round(monotonic() - start, 3),
                  reused=ctx.reused, performed=ctx.performed)
    result.update(verification=timing, proofs=ctx.proofs)
    result["observationSha256"] = write(work / ("round-" + uuid4().hex + ".json"), stable.encoded(result))
    return result


# 第三版。沿用已审的匿名 GET、仓库签名与成员比较，按整批做一次消费。
_POINTS = {
    "Abp": ("src/Abp/Check.cs", 29),
    "Abp.Castle.Log4Net": ("src/Abp.Castle.Log4Net/Castle/Logging/Log4Net/Log4NetLoggerFactory.cs", 57),
    "Abp.AspNetCore.SignalR": ("src/Abp.AspNetCore.SignalR/AspNetCore/SignalR/Hubs/AbpHubBase.cs", 62),
    "Abp.EntityFramework.Common": ("src/Abp.EntityFramework.Common/DbContextTypeMatcher.cs", 45),
}


def _documents(root, item, check, archive, repository, coverage=None):
    """已验载荷与原检查器输入同字节，复读原检查器结果，按生产提交限定远端路径。"""
    name = item["packageId"]
    require(check["main"] == item["sha256"] and check["sourceCommit"] == item["sourceCommit"], "来源不符")
    if item.get("delivery") == "independent":
        return [], {}
    repo = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)\.git", repository, re.ASCII)
    require(repo and not {".", ".."}.intersection(repo[1].split("/"))
            and item.get("repository", repository) == repository
            and re.fullmatch(mapping.COMMIT, item["sourceCommit"]), "生产源码仓库或提交不符")
    url = f"https://raw.githubusercontent.com/{repo[1]}/{item['sourceCommit']}/"
    targets = check["targets"]
    require(targets and targets == item.get("targets", targets), "冻结目标不符")
    documents, points = [], {}
    with ZipFile(archive) as package:
        for target in targets:
            assembly = target["assembly"]["name"]
            label = f"{name}-{target['tfm']}-{assembly}"
            source = review.read(root / (label + "-source.log"))
            debug_info = review.read(root / (label + "-debug.log"))
            for ref in (target["dll"], target["pdb"]):
                require(digest(package.read(ref["path"])) == ref["sha256"], "签后调试资产不符")
            require(debug_info == target["codeView"] and source["assembly"] == target["assembly"]
                    and source["issues"] == [] and digest(encode(source["documents"])) == target["documentsSha256"]
                    and digest(encode(source["sourceLink"])) == target["sourceLinkSha256"], "调试身份或源码映射不符")
            links = source["sourceLink"]["documents"]
            records = []
            for doc in source["documents"]:
                if doc["generated"]:
                    continue
                key = doc["name"]
                require(key.startswith("/_/src/") and not {"", ".", ".."}.intersection(key[3:].split("/"))
                        and "\\" not in key and links[key] == url + quote(key[3:]) and doc["embedded"] is True
                        and doc["algorithm"] == "sha256" and re.fullmatch(mapping.SHA, doc["hash"]),
                        "生产源码路径或摘要不符")
                record = dict(document=key, url=links[key], sha256=doc["hash"])
                documents.append(record)
                records.append(record)
            if coverage is None:
                path, line = _POINTS[assembly]
                matches = [row for row in records if row["document"] == "/_/" + path]
                require(len(matches) == 1, "未登记适用断点")
                points[assembly] = matches[0] | dict(line=line)
            else:
                import release_scenarios as scenarios
                identity = (name, target["tfm"], assembly)
                selected = [r for r in coverage if (r["packageId"], r["tfm"], r["assembly"]) == identity]
                require(len(selected) == 1 and selected[0]["point"], label + " 断点登记不符")
                try:
                    points.update(scenarios.breakpoints(selected, {identity: records}))
                except Blocked as exc:
                    raise VerificationError(label + " 断点缺少文档") from exc
    return documents, points


def _main_document(output, index, doc, expected, check):
    """沿用单份取件，成功和失败原件都转为原批末读者的顺序编号。"""
    with TemporaryDirectory(dir=output) as temp:
        single = Path(temp) / "source"
        request = single / "request-00.json"
        try:
            check()
            fetch_document(single, doc)
        except TimeoutError as exc:
            raise Waiting("source-timeout") from exc
        except VerificationError as exc:
            if request.exists():
                status = review.read(request)["http"]
                if status in (404, 408, 429) or 500 <= status < 600:
                    raise Waiting("source-timeout" if status == 408 else "source-unavailable") from exc
            raise
        finally:
            if request.exists():
                row = review.read(request) | dict(evidence=expected["evidence"])
                write(output / f"request-{index:02d}.json", stable.encoded(row))
            if (single / "failure-00.json").exists():
                (single / "failure-00.json").rename(output / f"failure-{index:02d}.json")
            if (single / "document-00.cs").exists():
                (single / "document-00.cs").rename(output / expected["evidence"])


def _main_sources(output, documents, prior, old, observed, check):
    """只复用同一件、同位置、同来源的完整证据。兼容未逐份记时的旧批末回执。"""
    output.mkdir(mode=0o700)
    rows = []
    for i, doc in enumerate(documents):
        request = f"request-{i:02d}.json"
        evidence = f"document-{i:02d}.cs"
        expected = doc | dict(evidence=evidence, http=200)
        if prior and (prior / request).exists():
            row = review.read(prior / request)
            require(row == expected | dict(http=row["http"]) and not 300 <= row["http"] < 400,
                    "源码回执来源不符或已重定向")
        if prior and (prior / evidence).exists():
            require(review.read(prior / request) == expected, "源码回执不符")
            raw = regular(prior / evidence).read_bytes()
            require(digest(raw) == doc["sha256"], "原源码摘要不符")
            write(output / evidence, raw)
            write(output / request, stable.encoded(expected))
            times = old.get("sourceObservedAt")
            observed.append(times[i] if times is not None else old["packageObservedAt"])
        else:
            _main_document(output, i, doc, expected, check)
            observed.append(progress.push.daily.now())
        rows.append(expected)
    pin = write(output / "remote.json", stable.encoded(rows))
    return dict(remoteSha256=pin, documents=len(rows))


def _previous_download(folder, prior, saved, old):
    """原轮已验签的同件只复制已登记原件。源码另按文档逐份核实。"""
    prefix = folder.name + "/"
    for path, pin in saved["files"].items():
        if path.startswith(prefix) and not path.startswith(prefix + "remote/"):
            target = folder / path.removeprefix(prefix)
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = regular(prior / path).read_bytes()
            require(digest(raw) == pin, "原验收实物变化")
            write(target, raw)
    require(old["signature"]["state"] == "verified", "原验签依据不符")
    return dict(downloadSha256=old["downloadSha256"], signature=old["signature"],
                packageObservedAt=old["packageObservedAt"])


def _main_download(ctx, folder, item, row, isolated):
    name, version = item["packageId"], item["version"]
    key = name + "." + version
    links = fetch.urls(name, version)
    reg = folder / "registration"
    reg.mkdir()
    if isolated is None:
        event = download(ctx, reg, "registration.json", links["registration.json"])
    else:
        if not (isolated / (key + ".json")).is_file():
            raise Waiting("registration")
        write(reg / "registration.json", mapping.read(isolated, key + ".json", key))
        event = dict(httpStatus=200)
    require(review.registration(reg / "registration.json", event, links)["listed"] is True, "未列出")
    if isolated is None:
        ctx.poll()
        owner = ctx.client.owners(name)
        write(reg / "owners.json", encode(owner))
        if not owner["owners"]:
            raise Waiting("owner")
        require(owner["owners"] == [public.OWNER], "当前归属不符")
        return verify_main(ctx, folder, key, name, row, {}, reg)
    # 隔离镜像只模拟新增成员，不能进入正式分支，真实签名另验。
    target = folder / key
    target.mkdir()
    archive = target / (key + ".nupkg")
    if not (isolated / archive.name).is_file():
        raise Waiting("archive")
    write(archive, mapping.read(isolated, archive.name, key))
    frozen = ctx.host.final / item["path"]
    review.checked(frozen, item["sha256"])
    if row.get("signedBaseline"):
        require(sha256(archive) == item["sha256"], "镜像复用件与签后基线不符")
        review.metadata(archive, name, row)
    else:
        review.main_payload(frozen, archive, name, row)
        with ZipFile(archive) as package:
            require(package.read(review.SIGNATURE) == b"isolated", "隔离标记不符")
    return dict(downloadSha256=sha256(archive), signature=dict(state="simulated"))


def _main_item(ctx, work, item, version, preflight, evidence_root, isolated, old):
    name = item["packageId"]
    key = name + "." + item["version"]
    folder = work / name
    folder.mkdir()
    check = preflight["checks"]["packages"][name]
    archive = folder / key / (key + ".nupkg")
    row = dict(version=item["version"], repository=version["repository"], baseCommit=item["sourceCommit"],
               reused=False, nupkg=item, dll=dict(path=version["dll"], sha256=version["pin"]))
    coverage = preflight["checks"].get("coverage")
    if coverage is not None and item.get("delivery") == "independent":
        row["signedBaseline"] = True
    result = dict(packageId=name, version=item["version"], frozenSha256=item["sha256"], sourceCommit=item["sourceCommit"],
                  downloadSha256=None, status="pending", stage="registration-or-package")
    points = {}
    try:
        prior = None
        if isolated is None and old.get("status") == "conflict":
            return result | dict(status="conflict", reason=old["reason"], stage=old["stage"]), {}
        if isolated is None and (old.get("status") == "verified" or old.get("stage") == "remote-source"):
            prior = ctx.prior
            result.update(_previous_download(folder, prior, ctx.saved, old))
            require(sha256(archive) == result["downloadSha256"], "原签后实物不符")
        else:
            result.update(_main_download(ctx, folder, item, row, isolated))
            if isolated is None:
                result["packageObservedAt"] = progress.push.daily.now()
        result["stage"] = "source-link"
        documents, points = _documents(evidence_root / "inspection/logs", item, check, archive, version["repository"], coverage)
        if documents and isolated is None:
            result["stage"] = "remote-source"
            remote = prior / name / "remote" if prior else None
            result["sourceObservedAt"] = []
            result["remote"] = _main_sources(folder / "remote", documents, remote, old,
                                             result["sourceObservedAt"], ctx.poll)
        result.update(status="verified", stage="complete", documents=len(documents), breakpoints=points)
    except (OSError, HTTPException, Waiting) as exc:
        result["reason"] = str(exc) if isinstance(exc, Waiting) else type(exc).__name__
    except review.INVALID as exc:
        reason = "source-mismatch" if result["stage"] == "remote-source" else type(exc).__name__
        result.update(status="conflict", reason=reason)
        write(folder / "diagnostic.txt", str(exc).encode())
    if archive.is_file():
        result["downloadSha256"] = sha256(archive)
    return result, points


def _main_material(folder):
    """复读取件原件、缓存包、探针和调试消息，不复用临时目录。"""
    result = {}
    for path, directories, files in folder.walk():
        directories[:] = sorted(set(directories) - {"home", "tmp", "ipc"})
        for name in files:
            if path != folder or name != "review.json":
                result[str((path / name).relative_to(folder))] = sha256(regular(path / name))
    return result


def _coverage(manifest, preflight):
    """仅求值拓扑按本版受信工具重新选择，禁止由回执自报行为或退回旧四包表。"""
    if manifest.get("topology", {}).get("schemaVersion") != 3:
        require("coverage" not in preflight["checks"], "旧拓扑不能替换消费登记")
        return None
    import release_scenarios as scenarios

    root = Path(__file__).resolve().parents[1]
    pins = manifest["toolchain"]["tools"]
    for name in scenarios.SCENARIO_TOOLS:
        require(digest(mapping.read(root, name, name)) == pins[name], "消费工具变化 " + name)
    targets = scenarios.select(manifest | dict(upload=manifest["packages"]))
    require(targets == preflight["checks"].get("coverage") and preflight["bindings"] == {
        k: v for k, v in manifest["bindings"].items() if k != "evidence"}, "受信场景或预检绑定不符")
    return targets


def _main_review(manifest, pin, record):
    mapping.valid(isinstance(record, tuple) and len(record) == 2 and isinstance(record[0], Path)
                  and record[0].is_absolute(), "review.record")
    folder, expected = record
    mapping.match(expected, mapping.SHA, "review.sha256")
    try:
        data = review.read(folder / "review.json", expected)
        checks = data["packages"]
        items = manifest["packages"] + manifest["reuse"]
        require(data["schemaVersion"] == 3 and data["manifestSha256"] == pin and data["target"] == manifest["target"]
                and data["files"] == _main_material(folder) and len(checks) == len(items), "验收证据不符")
        targets = None
        if manifest.get("topology", {}).get("schemaVersion") == 3:
            proof = review.read(folder / "preflight.json", manifest["bindings"]["evidence"])
            targets = _coverage(manifest, proof)
        for row, item in zip(checks, items):
            require((row["packageId"], row["version"], row["frozenSha256"])
                    == (item["packageId"], item["version"], item["sha256"]), "验收身份不符")
            if row["status"] == "verified":
                key = item["packageId"] + "." + item["version"]
                file = f"{item['packageId']}/{key}/{key}.nupkg"
                state = "simulated" if manifest["target"] == "isolated" else "verified"
                require(row["stage"] == "complete" and row["signature"]["state"] == state
                        and row["downloadSha256"] == data["files"][file], "验收缺少已核实物")
                if targets:
                    require(row["sourceCommit"] == item["sourceCommit"], "生产提交不符")
                    if "sequence" in item:
                        locations = {r["assembly"]: r["point"] for r in targets
                                     if r["packageId"] == item["packageId"]}
                        require(row["documents"] > 0 and row["breakpoints"].keys() == locations.keys()
                                and all(row["breakpoints"][a]["document"] == p["document"]
                                        and row["breakpoints"][a]["line"] == p["line"] for a, p in locations.items()),
                                "新制目标断点证据不符")
                    else:
                        require(row["downloadSha256"] == item["sha256"] and not row["breakpoints"]
                                and row["documents"] == 0, "复用主包或调试边界不符")
                if state == "verified" and row["documents"]:
                    root = folder / item["packageId"] / "remote"
                    remote = row["remote"]
                    requests = review.read(root / "remote.json", remote["remoteSha256"])
                    require(len(requests) == remote["documents"] == row["documents"], "源码汇总数量不符")
                    for i, request in enumerate(requests):
                        evidence = f"document-{i:02d}.cs"
                        require(request == review.read(root / f"request-{i:02d}.json")
                                and request["http"] == 200 and request["evidence"] == evidence
                                and request["sha256"] == data["files"][f"{item['packageId']}/remote/{evidence}"],
                                "源码汇总与单份回执不符")
        consumer = data["consumer"]
        if consumer["status"] == "verified":
            require(consumer["source"] == manifest["target"] and all(r["status"] == "verified" for r in checks)
                    and consumer["rollbackSource"] == "frozen-baseline", "消费来源不符")
            for mode in ("candidate", "explicit", "rollback"):
                require(f"{mode}/runtime.json" in data["files"] and consumer[mode]["loaded"], "消费实载缺失")
                if mode != "rollback":
                    require(len(consumer[mode]["breakpoints"]) == 2 and all(
                        consumer[mode]["graph"][r["packageId"] + "/" + r["version"]] == r["downloadSha256"]
                        for r in checks), "冷验闭包或调试证据缺失")
            if targets:
                consumption.replay_main(folder, proof, checks, consumer, data["debugger"])
        by_name = {r["packageId"]: r for r in checks}

        def selected(role, state, key):
            return tuple(i[key] for i in manifest[role] if by_name[i["packageId"]]["status"] == state)

        facts = progress.Review(pin, expected, selected("packages", "verified", "sequence"),
                                selected("packages", "conflict", "sequence"), selected("reuse", "verified", "packageId"),
                                selected("reuse", "conflict", "packageId"), data["consumer"]["status"] == "verified")
        return data, facts
    except review.INVALID as exc:
        raise Blocked("批末证据缺失或变化") from exc


def read_main_batch(raw, manifest_sha256, *, candidate, history, history_sha256, record):
    """仅按独立保全的最新验收原件和当前按键历史重建，返回整批报告和重跑所需的 Review。"""
    manifest = progress.push.version.read_main(raw, manifest_sha256, candidate=candidate)
    data, facts = _main_review(manifest, manifest_sha256, record)
    result = progress.status(raw, manifest_sha256, candidate=candidate, history=history,
                             history_sha256=history_sha256, review=facts)
    result.update(verification=data["packages"], consumer=data["consumer"], reviewSha256=facts.evidence_sha256,
                  reviewHistorySha256=data["historySha256"], simulated=manifest["target"] == "isolated",
                  productionSupport="unchecked")
    return result, facts


class _InspectionStopped(Blocked):
    """检查许可失效须停止整次外查，不能作为某件冲突或消费失败继续。"""


class _CheckedRedirect(fetch.NuGetRedirect):
    def __init__(self, check):
        super().__init__()
        self.check = check

    def https_request(self, request):
        # owners 可能逐个访问多个搜索节点，重定向后的新请求也须重核。
        self.check()
        return request


def verify_main_batch(raw, manifest_sha256, *, candidate, history, history_sha256, evidence_root, work,
                      baseline=None, isolated=None, debugger=None, previous=None, inspection=None):
    """显式批末核验。独占新目录，不更新上传记录、许可或历史回执。"""
    push = progress.push
    manifest = push.version.read_main(raw, manifest_sha256, candidate=candidate)
    progress.status(raw, manifest_sha256, candidate=candidate, history=history, history_sha256=history_sha256)
    simulated = manifest["target"] == "isolated"
    mapping.valid(simulated == (isolated is not None), "review.target")
    if simulated:
        mapping.valid(inspection is None, "review.isolated")
    else:
        mapping.require(isinstance(inspection, progress.hosted.Inspection), "inspect.required")
        mapping.require(all(row["authorizationSha256"] == inspection.scope["authorizationSha256"]
                            for row in push.batch_history(history, manifest_sha256)), "inspect.history")

    def check():
        if not simulated:
            try:
                inspection.check("verify", manifest_sha256)
            except Blocked as error:
                raise _InspectionStopped(str(error)) from error
            except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
                raise _InspectionStopped("检查登记不可用") from error

    check()
    roots = dict(candidate=candidate, evidence=evidence_root)
    if simulated:
        roots["isolated"] = isolated
    if manifest["reuse"]:
        mapping.require(baseline is not None, "review.baseline")
        roots["baseline"] = baseline
    if debugger is not None:
        mapping.valid(type(debugger) is tuple and len(debugger) == 2, "review.debugger")
        debug.tool(*debugger)
    prior, saved = {}, None
    if previous is not None:
        saved, _ = _main_review(manifest, manifest_sha256, previous)
        for r in saved["packages"]:
            prior[r["packageId"]] = {"packageObservedAt": saved["observedAt"]} | r
        roots["previous"] = previous[0]
    push.daily.directories(roots)
    try:
        preflight = review.read(evidence_root / "evidence/preflight.json", manifest["bindings"]["evidence"])
        checks = preflight["checks"]
        targets = _coverage(manifest, preflight)
        push.publish.receipts(evidence_root / "inspection", checks["commands"], checks["commands"].keys())
    except review.INVALID as exc:
        raise Blocked("候选检查依据不符") from exc
    items = manifest["packages"] + manifest["reuse"]
    for item in manifest["reuse"]:
        mapping.require(digest(mapping.read(baseline, item["path"], "reuse")) == item["sha256"], "review.reuse")
    push.version.local.reserve(work, roots)
    if targets:
        require(write(work / "preflight.json", encode(preflight)) == manifest["bindings"]["evidence"],
                "冻结预检编码不符")
    ctx = SimpleNamespace(poll=check, check=check, batch_end=True,
                          prior=previous[0] if previous else None, saved=saved)
    if not simulated:
        ctx.client = public.OfficialNuGet(20)
        ctx.client.public = build_opener(ProxyHandler({}), _CheckedRedirect(check))
    versions = {v["packageId"]: v for v in manifest["versions"]["packages"]}
    rows, points, signed = [], {}, {}
    for item in items:
        name = item["packageId"]
        ctx.host = SimpleNamespace(final=candidate if "sequence" in item else baseline)
        version = versions[name]
        package_check = checks["packages"][name]
        info = dict(repository=manifest["policy"]["repositories"][version["repository"]],
                    dll=push.version.local.asset(version, "dll"),
                    pin=package_check["targets"][0]["dll"]["sha256"] if "targets" in package_check
                    else package_check["dllSha256"])
        old = prior.get(name, {})
        check()
        row, locations = _main_item(ctx, work, item, info, preflight, evidence_root, isolated, old)
        if old.get("status") == "conflict" or (old.get("status") == "verified" and row["downloadSha256"]
                                               and old["downloadSha256"] != row["downloadSha256"]):
            row.update(status="conflict", reason="previous-conflict-or-drift")
        rows.append(row)
        if row["status"] == "verified":
            points.update(locations)
            signed[name + "/" + item["version"]] = row["downloadSha256"]
    consumer = dict(status="blocked")
    if len(signed) == len(manifest["consumption"]):
        try:
            check()
            consumer = consumption.consume_main(evidence_root, preflight, work, signed, points, debugger,
                                                isolated=isolated, check=check)
        except _InspectionStopped:
            raise
        except (Blocked, VerificationError, OSError, KeyError, ValueError, subprocess.TimeoutExpired) as exc:
            write(work / "consumer-failure.txt", str(exc).encode())
            consumer = dict(status="failed", reason=type(exc).__name__)
            for mode in ("candidate", "explicit"):
                log = work / mode / "logs/restore.log"
                if log.is_file() and any(consumption.index_pending(log.read_bytes(), i["packageId"], i["version"])
                                         for i in items):
                    consumer = dict(status="pending", reason="restore-index")
    check()
    data = dict(schemaVersion=3, target=manifest["target"], manifestSha256=manifest_sha256,
                observedAt=push.daily.now(), debugger=debugger[1] if debugger else None,
                previousSha256=previous[1] if previous else None, historySha256=history_sha256, packages=rows,
                consumer=consumer, files=_main_material(work))
    pin = write(work / "review.json", encode(data))
    result, facts = read_main_batch(raw, manifest_sha256, candidate=candidate, history=history,
                                    history_sha256=history_sha256, record=(work, pin))
    result.update(writeOperations=True, externalReads=not simulated)
    return result, facts


def prepare_main_mirror(raw, manifest_sha256, *, candidate, evidence_root, work):
    """从隔离冷验缓存复制测试镜像。固定占位成员没有签名效力，不改候选或验收缓存。"""
    version = progress.push.version
    manifest = version.read_main(raw, manifest_sha256, candidate=candidate)
    mapping.valid(manifest["target"] == "isolated", "mirror.target")
    roots = dict(candidate=candidate, evidence=evidence_root)
    version.daily.directories(roots)
    preflight = mapping.read(evidence_root, "evidence/preflight.json", "mirror")
    mapping.require(digest(preflight) == manifest["bindings"]["evidence"], "mirror.evidence")
    proof = mapping._json(preflight, "mirror")
    targets = _coverage(manifest, proof)
    reuse = {r["packageId"]: r["sha256"] for r in manifest["reuse"]} if targets else {}
    graph = proof["consumption"]["candidate"]["graph"]
    version.local.reserve(work, roots)
    for package, row in graph.items():
        name, number = package.split("/")
        key = name + "." + number
        filename = key + ".nupkg"
        cached = f"candidate/cache/{package}/{filename}".lower()
        path = work / (filename if row["source"] == "feed" else filename.lower())
        mapping.require(write(path, mapping.read(evidence_root, cached, "mirror")) == row["sha256"], "mirror.cache")
        if row["source"] == "feed":
            links = fetch.urls(name, number)
            write(work / (key + ".json"), encode({"@id": links["registration.json"], "listed": True,
                                                   "packageContent": links[filename]}))
            if name in reuse:
                mapping.require(row["sha256"] == reuse[name], "mirror.reuse")
            else:
                with ZipFile(path, "a") as archive:
                    archive.writestr(ZipInfo(review.SIGNATURE), b"isolated")
    return work
