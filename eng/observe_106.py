"""复核 10.6 公开观察。inspect 显式运行工具，review 仅离线读取按独立摘要接收的证据。"""

import argparse
from base64 import b64encode
from datetime import UTC, datetime
import gzip
from hashlib import sha512
import json
from pathlib import Path
import re
import sys
from uuid import UUID
import zlib
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from observe_106_fetch import INDEX_SHA, RESOURCES, endpoint, targets, urls
from observe_106_inspect import DEBUG_SHA, inspect, inspect_args, verify_args
import prepare_106_stable_packages as prepare
from r4_public_release import CONFIG, SHA256_OID, SIGNATURE, compare_packages, member_digests
from verify import VerificationError, require, sha256
from verify_106_signed_consumption import ENGINE_CERT, SDK, verify_log

REVISION = "1fa3f456226e3dd3f65dfc2cda59e22affe184128f7bdf58baef6d44d04466ae"
INVALID = (VerificationError, OSError, BadZipFile, ET.ParseError, KeyError, TypeError, ValueError, EOFError, zlib.error)
UNPINNED = object()


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "证据 JSON 有重复键")
    return result


def checked(path, digest=UNPINNED):
    require(path.is_file() and path.absolute() == path.resolve(), f"{path.name} 缺件或路径含链接")
    if digest is not UNPINNED:
        require(sha256(path) == digest, f"{path.name} SHA-256 不符")
    return path


def read(path, digest=UNPINNED):
    return json.loads(checked(path, digest).read_bytes(), object_pairs_hook=unique)


def utc(value):
    result = datetime.fromisoformat(value)
    require(result.tzinfo == UTC, "时间应使用 UTC")
    return result


def observation(folder, filename, url, item):
    path = folder / filename
    require(read(folder / (filename + ".get.json")) == item, f"{filename} 逐项 GET 回执不符")
    code = item["httpStatus"]
    require(item["method"] == "GET" and item["source"] == url and item["url"] == endpoint(url)
            and utc(item["startedAt"]) <= utc(item["observedAt"]), f"{filename} 观察来源或时间不符")
    if code is None:
        require(re.fullmatch("[A-Za-z]+", item["error"]), "请求异常缺少类别")
    else:
        allowed = {endpoint(url)}
        if filename.endswith(".snupkg"):
            allowed.add("https://globalcdn.nuget.org/symbol-packages/" + filename.lower())
        require(type(code) is int and 100 <= code < 600 and item["effectiveUrl"] in allowed,
                f"{filename} HTTP 状态或取件来源不符")
    if code == 200:
        require(checked(path, item["sha256"]).stat().st_size == item["bytes"] > 0, f"{filename} 取件长度不符")
    else:
        require("sha256" not in item and not path.exists() and not path.is_symlink(), f"{filename} 下载状态与实物冲突")
    state = {200: "downloaded", 404: "notFound", 408: "timeout"}.get(code, "unknown")
    if code is None and item.get("error") in ("TimeoutError", "timeout"):
        state = "timeout"
    result = {k: item[k] for k in ("httpStatus", "observedAt", "source", "sha256", "bytes", "error") if k in item}
    if filename not in RESOURCES:
        result["getReceipt"] = f"{folder.name}/{filename}.get.json"
    return result | {"state": state}


def registration(path, event, links):
    if event["httpStatus"] != 200:
        return event | {"listed": None}
    data = path.read_bytes()
    record = json.loads(gzip.decompress(data) if data.startswith(b"\x1f\x8b") else data, object_pairs_hook=unique)
    expected_main, = [url for key, url in links.items() if key.endswith(".nupkg")]
    require(record["@id"] == links["registration.json"] and record["packageContent"] == expected_main
            and type(record["listed"]) is bool,
            "精确登记身份、主包地址或 listed 不符")
    return event | {"listed": record["listed"], "state": "listed" if record["listed"] else "unlisted"}


def metadata(path, name, row):
    with ZipFile(path) as archive:
        specs = [n for n in archive.namelist() if n.lower().endswith(".nuspec")]
        require(specs == [name + ".nuspec"], "nuspec 缺失、重复或错件")
        meta, = ET.fromstring(archive.read(specs[0])).findall("{*}metadata")
        identity, = meta.findall("{*}id")
        version, = meta.findall("{*}version")
        repo, = meta.findall("{*}repository")
        actual = (identity.text, version.text, repo.get("url"), repo.get("commit"))
        require(all(v and v.strip() for v in actual) and repo.get("type") == "git"
                and actual == (name, row["version"], row["repository"], row["baseCommit"]),
                "nuspec ID、版本、仓库或提交为空或不符")
        return {"packageId": identity.text, "version": version.text, "repository": repo.attrib}


def main_payload(original, path, name, row):
    identity = metadata(path, name, row)
    # 已有比较器略过目录。冻结件没有目录，因此额外目录同样算成员变化。
    with ZipFile(path) as archive:
        require(not any(entry.is_dir() for entry in archive.infolist()), "主包存在额外目录成员")
    members = compare_packages(original, path)
    signature = member_digests(path)[SIGNATURE]
    return identity | {"nonSignatureMembers": len(members), "signatureMemberSha256": signature}


def selected(final, revision):
    baseline = read(final / "manifest.json", prepare.FINAL_MANIFEST_SHA)
    revised = read(revision / "manifest.json", REVISION)
    for name, version in targets().items():
        changed = name == prepare.TELEMETRY
        folder, manifest = (revision, revised) if changed else (final, baseline)
        row = manifest["packages"][name]
        require(not row["reused"] and row["version"] == version, f"{name} 不属于本次观察版本")
        for kind in ("nupkg", "snupkg"):
            asset = row[kind]
            path = checked(folder / asset["path"], asset["sha256"])
            require(path.stat().st_size == asset["bytes"], f"{name} {kind} 输入长度不符")
            metadata(path, name, row)
        yield name, version, folder, row, manifest["inputs"]


def account_policy(policy="unknown"):
    """仅解释调用方已核准的账户事实。公开签名不提供账户策略证据。"""
    actions = {"unknown": "pending", "required": "stop", "unsignedAllowed": "noAuthorRequirement"}
    require(policy in actions, "无效的账户签名策略")
    return {"policy": policy, "unsignedInput": actions[policy]}


def failure(error):
    if isinstance(error, VerificationError):
        return str(error)
    return type(error).__name__


def capture_data(evidence, digest):
    require(re.fullmatch("[0-9a-f]{64}", digest), "缺独立取证摘要")
    data = read(evidence / "capture.json", digest)
    require(data["indexSha256"] == INDEX_SHA and data["packages"].keys() == targets().keys()
            and data["resources"].keys() == RESOURCES.keys(), "取证索引或范围不符")
    return data


def observed(evidence, data, final, revision):
    for name, version, folder, row, inputs in selected(final, revision):
        key = f"{name}.{version}"
        root = evidence / key
        links, items = urls(name, version), data["packages"][name]
        require(items.keys() == links.keys(), f"{key} GET 证据范围不符")
        reg, main, symbols = (observation(root, filename, url, items[filename]) for filename, url in links.items())
        try:
            reg = registration(root / "registration.json", reg, links)
        except INVALID as error:
            reg.update(state="conflict", listed=None, reason=failure(error))
        baseline = folder / row["nupkg"]["path"]
        main_path, symbols_path = None, None
        if main["httpStatus"] == 200:
            try:
                path = root / (key + ".nupkg")
                main.update(main_payload(baseline, path, name, row))
                main_path = path
            except INVALID as error:
                main.update(state="conflict", reason=failure(error))
        if symbols["httpStatus"] == 200:
            if symbols["sha256"] == row["snupkg"]["sha256"]:
                symbols_path = root / (key + ".snupkg")
            else:
                symbols.update(state="conflict", reason="同版符号归档摘要不符")
        elif main_path:
            # 仅验证公开 DLL 与相应批次 PDB，不将本地符号记作公开取件。
            symbols_path = folder / row["snupkg"]["path"]
        main.update(kind="main", originalSha256=row["nupkg"]["sha256"],
                    visible=200 in (reg["httpStatus"], main["httpStatus"]))
        symbols.update(kind="symbols", originalSha256=row["snupkg"]["sha256"],
                       visible=symbols["httpStatus"] == 200, symbolService="unchecked")
        result = {"packageId": name, "version": version, "registration": reg, "main": main, "symbols": symbols,
                  "manifestSha256": REVISION if name == prepare.TELEMETRY else prepare.FINAL_MANIFEST_SHA,
                  "account": account_policy(), "input": "unsigned", "testAuthor": "notApplicable"}
        yield result, baseline, (key, row, main_path, symbols_path, inputs)


def certificates(evidence, resources):
    for filename, url in RESOURCES.items():
        event = observation(evidence, filename, url, resources[filename])
        require(event["httpStatus"] == 200, f"{filename} 未取得")
    service = read(evidence / "service.json")
    endpoints = [row["@id"] for row in service["resources"] if row["@type"] == "RepositorySignatures/5.0.0"]
    require(endpoints == [RESOURCES["certificates.json"]], "签名索引来源不符")
    index = read(evidence / "certificates.json")
    require(index["allRepositorySigned"] is True, "服务未声明全部仓库签名")
    return {row["fingerprints"][SHA256_OID].upper() for row in index["signingCertificates"]}


def tool_log(path, receipt, command):
    require(isinstance(receipt, dict) and type(receipt.get("exitCode")) is int and receipt["exitCode"] == 0
            and receipt["command"] == ["dotnet", *command]
            and utc(receipt["startedAt"]) <= utc(receipt["finishedAt"]), f"{path.name} 工具回执不符")
    return checked(path, receipt["logSha256"]).read_text(encoding="utf-8")


def signature(output, key, original, fingerprints, finished):
    warning = re.search(r"\bNU\d{4}\b|\bwarning\b|\boffline\b", output, re.I)
    require(not warning, "验签有警告 " + (warning[0] if warning else ""))
    content = b64encode(sha512(original.read_bytes()).digest()).decode()
    require(re.findall(r"^Verifying (\S+)$", output, re.M) == [key]
            and re.findall("^Content hash: (.+)$", output, re.M) == [content]
            and re.findall(r"^Successfully verified package '(.+)'\.$", output, re.M) == [key],
            "验签实际包名、版本或签前内容摘要不符")
    require(ENGINE_CERT in fingerprints, "登记的仓库证书不在本次官方签名索引内")
    report = verify_log(output, ENGINE_CERT, repository=True)
    require(report["certificateSha256"] != report["timestampCertificateSha256"]
            and utc(report["timestampUtc"]) <= finished, "时间戳证书或时间不符")
    return report | {"state": "verified", "trust": "sdkDefault", "sdk": SDK,
                     "revocation": "noWarnings", "contentSha512": content}


def check_debug(debug, pdb, expected):
    guid = UUID(expected["Guid"])
    # 调试工具只输出文件名。完整 CodeView 路径仍由 check_source 比对。
    filename = Path(expected["Path"]).name
    require(expected["Path"] in (filename, f"/_generated/{Path(filename).stem}/{filename}")
            and debug["name"] == filename and debug["guid"] == guid.hex.upper()
            and debug["stamp"] == expected["Stamp"] and debug["age"] == 1, "CodeView 与入选 PDB 不配")
    # 工具已按 Portable PDB 头核验。再从实物重算日志中的确定性校验和，拒绝拼接的回执。
    identifier = guid.bytes_le + expected["Stamp"].to_bytes(4, "little")
    require(pdb.count(identifier) == 1 and
            debug["checksum"] == "SHA256:" + prepare.sha(pdb.replace(identifier, bytes(20))).upper(),
            "Portable PDB 调试标识或校验和不符")


def check_source(info, inputs, name, row):
    binary = inputs["binaries"][name]
    repo = prepare.COLLECTION if name == "Du.AutoMapper.Collection" else prepare.CLASSIC
    sources = {k: v for k, v in inputs["files"][repo].items() if k.endswith(".cs") and
               (k.startswith(f"src/{name[3:]}/") or
                name == prepare.TELEMETRY and k == "src/Abp.Serilog/OtlpSettings.cs")}
    documents = info["documents"]
    require(info["issues"] == [] and info["assembly"] == binary["assembly"] and info["pdb"] == binary["pdb"]
            and info["sourceLink"] == prepare.source_map(repo, row["baseCommit"], sources)
            and len(documents) == binary["documents"] > 0
            and sum(doc["generated"] for doc in documents) == binary["generated"], "Source Link、文档或 PDB 记录不符")
    for doc in documents:
        require(doc["embedded"] is True and doc["algorithm"] == "sha256"
                and re.fullmatch("[0-9a-f]{64}", doc["hash"]), "嵌源摘要或算法不符")
        if not doc["generated"]:
            require(doc["name"] in info["sourceLink"]["documents"]
                    and sources[doc["name"].removeprefix("/_/")] == doc["hash"], "Source Link 文档源码不符")
    return {"documents": len(documents), "generated": binary["generated"], "remoteSource": "unchecked",
            "commit": row["baseCommit"]}


def pairing(work, name, pair, proof, receipt):
    key, row, main, symbols, inputs = pair
    require(receipt["symbolsSha256"] == sha256(symbols), "符号工具回执错件")
    for asset, archive in (("dll", main), ("pdb", symbols)):
        with ZipFile(archive) as handle:
            require(prepare.sha(handle.read(row[asset]["path"])) == row[asset]["sha256"], f"{asset} 实物不符")
        checked(work / key / Path(row[asset]["path"]).name, row[asset]["sha256"])
    results = {}
    for tool, digest in (("debug", DEBUG_SHA), ("source", inputs["tools"]["Program.cs"])):
        build = proof["tools"][tool]
        checked(work / tool / "Program.cs", digest)
        checked(work / tool / "build.log", build["logSha256"])
        require(type(build["exitCode"]) is int and build["exitCode"] == 0 and build["sourceSha256"] == digest,
                "检查器构建证据不符")
        log = tool_log(work / key / f"{tool}.log", receipt[tool], inspect_args(tool, key, row))
        results[tool] = json.loads(log, object_pairs_hook=unique)
    pdb = work / key / Path(row["pdb"]["path"]).name
    check_debug(results["debug"], pdb.read_bytes(), inputs["binaries"][name]["pdb"])
    return {"state": "matched", "dllSha256": row["dll"]["sha256"], "pdbSha256": row["pdb"]["sha256"],
            "debug": results["debug"], "sourceLink": check_source(results["source"], inputs, name, row)}


def review(evidence: Path, expected_sha256: str, final: Path, revision: Path) -> dict:
    """离线复核，调用方须独立提供 evidence.json 摘要。无网络、子进程或写入。"""
    require(re.fullmatch("[0-9a-f]{64}", expected_sha256), "缺独立证据摘要")
    proof = read(evidence / "evidence.json", expected_sha256)
    data = capture_data(evidence, proof["captureSha256"])
    work = evidence / "inspection"
    records = list(observed(evidence, data, final, revision))
    available = {pair[0] for result, _, pair in records if result["main"]["httpStatus"] == 200}
    require(proof["packages"].keys() <= available, "包含不属于已取得主包的工具回执")
    for result, baseline, pair in records:
        key, row, main, symbols, inputs = pair
        signature_result = result["main"]["signature"] = {"state": "unchecked"}
        pair_result = result["symbols"]["pairing"] = {"state": "unchecked"}
        if main is None:
            continue
        try:
            receipt = proof["packages"][key]
            require(receipt["downloadSha256"] == sha256(main), "工具回执与下载主包错件")
            require(tool_log(work / "sdk.log", proof["sdk"], ["--version"]).strip() == SDK, "工具 SDK 不符")
        except INVALID as error:
            signature_result.update(reason=failure(error))
            pair_result.update(reason=failure(error))
            continue
        try:
            require(checked(work / "NuGet.Config").read_text(encoding="utf-8") == CONFIG, "验签配置不符")
            signature_log = tool_log(work / key / "signature.log", receipt["signature"], verify_args(key))
            signature_result.update(signature(signature_log, key, baseline, certificates(evidence, data["resources"]),
                                              utc(receipt["signature"]["finishedAt"])))
            signature_result.update(logSha256=receipt["signature"]["logSha256"],
                                    log=f"inspection/{key}/signature.log")
        except INVALID as error:
            signature_result.update(state="rejected", reason=failure(error))
        if symbols is not None:
            pair_result.update(origin="public" if result["symbols"]["visible"] else "local")
            try:
                pair_result.update(pairing(work, result["packageId"], pair, proof, receipt))
            except INVALID as error:
                pair_result.update(state="rejected", reason=failure(error))
    return {"evidenceSha256": expected_sha256, "captureSha256": proof["captureSha256"],
            "packages": [result for result, _, _ in records]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "review"])
    for flag in ("evidence", "final", "revision"):
        parser.add_argument("--" + flag, required=True, type=Path)
    parser.add_argument("--sha256", required=True, help="inspect 用 capture.json，review 用 evidence.json 的独立摘要")
    args = parser.parse_args()
    if args.action == "inspect":
        data = capture_data(args.evidence, args.sha256)
        pairs = [p for _, _, p in observed(args.evidence, data, args.final, args.revision)]
        print(inspect(args.evidence.resolve(), args.sha256, pairs))
    else:
        report = review(args.evidence, args.sha256, args.final, args.revision)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        for result in report["packages"]:
            main, symbols = result["main"], result["symbols"]
            if (any(result[k]["state"] == "conflict" for k in ("main", "symbols", "registration"))
                    or (main["httpStatus"] == 200 and main["signature"]["state"] != "verified")
                    or (main["httpStatus"] == 200 and symbols["pairing"]["state"] != "matched")):
                return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except INVALID as error:
        sys.exit("公开证据复核失败 " + failure(error))
