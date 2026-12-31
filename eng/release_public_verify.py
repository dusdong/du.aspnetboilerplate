"""普通批次的匿名单轮续验。已受理件只读公开源，无任何登录、派发和上传路径。"""

from concurrent.futures import Future, wait
import os
from pathlib import Path
import platform
import re
import shutil
from threading import Lock
from time import monotonic
from types import SimpleNamespace
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4
from zipfile import ZipFile

import existing_106_public as evidence
from existing_106_proof import digest, now, read, regular, sync_dir, write
import next_major_public as public
import observe_106 as review
import observe_106_fetch as fetch
import observe_106_inspect as tools
import publish_106_stable as stable
import release_consumption as consumption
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
    if result["httpStatus"] == 404:
        raise Waiting("public-index")
    require(result["httpStatus"] == 200, "公开取件失败 " + name)
    return result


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


def source_document(ctx, folder, doc):
    ctx.poll()
    try:
        report.fetch_sources(folder / "source", [doc])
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
