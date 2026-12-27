"""单件接续的公开实物取证。复用正式签名和符号核验，不调用写入门禁。"""

from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

import next_major_public as public
import observe_106 as check
import observe_106_fetch as fetch
import observe_106_inspect as tools
import r5_oidc as oidc
from existing_106_proof import digest, exact, now, ref, same, utc, write
from publish_106_stable import encoded, load, permit
from r4_public_release import signature_report
from verify import require, sha256


def draft(book):
    release = book.release
    first = book.records[0]["binding"]
    release.release_tag(first)
    release.draft(first)
    rows = oidc.draft_assets(first["draftId"], release.batch, lengths=release.lengths)
    ids = {name: oidc.github_id(row["id"]) for name, row in rows.items()}
    labels = {name: "" if row.get("label") is None else row["label"] for name, row in rows.items()}
    snapshot = {"ids": ids, "labels": labels}
    validate_draft(book, len(book.records), snapshot, book.pair.verified_refs() if book.pair else [])
    return snapshot


def validate_draft(book, count, snapshot, pair_refs):
    exact(snapshot, "ids labels")
    first = book.records[0]["binding"]
    ids = snapshot["ids"]
    require(ids.keys() == book.release.items.keys() and digest(encoded(ids)) == first["assetsSha256"]
            and len(set(ids.values())) == 52 and all(oidc.github_id(i) == i for i in ids.values()),
            "首件草稿的 52 个附件 ID 已变")
    # 复核历史时只使用当时已验的独立记录，后续标记不能倒推到旧草稿。
    require(type(pair_refs) is list, "独立记录引用格式不符")
    independent = book.pair.records[:len(pair_refs)] if book.pair else []
    same(pair_refs, [digest(encoded(row)) for row in independent if row["status"] == "verified"],
         "草稿的独立放行依据缺失或与本次记录不符")
    labels = expected_labels(book.records[:count] + independent, book.release.items, ids=ids)
    same(snapshot["labels"], labels, "草稿放行标记与账本不符")


def expected_labels(records, names, *, ids=None):
    labels = dict.fromkeys(names, "")
    for row in records:
        if "recordType" not in row:
            binding = row["binding"]
            name = binding["fileName"]
            if ids is not None:
                require(ids[name] == binding["assetId"], "历史草稿附件错绑")
            if row["permitAttempted"]:
                labels[name] = permit(binding)
    return labels


def pdb_urls(debug):
    name, guid = quote(debug["name"]), debug["guid"].upper()
    return list(dict.fromkeys(f"{public.SYMBOLS}/{n}/{g}FFFFFFFF/{n}" for n, g in
                              [(name.lower(), guid.lower()), (name.lower(), guid), (name, guid)]))


def target_rows(root, binding):
    """符号前置是自身同版主包，不重复取同一个主包。"""
    manifest = load(root / "manifest.json", binding["subject"]["manifestSha256"])
    subject = binding["subject"]
    for name in dict.fromkeys([*binding["prerequisites"], subject["packageId"]]):
        row = manifest["packages"][name]
        key = f"{name}.{row['version']}"
        symbol = (subject["packageId"] == name and subject["kind"] == "snupkg") or row["reused"]
        folder = root / key
        yield key, row, folder / (key + ".nupkg"), folder / (key + ".snupkg") if symbol else None, manifest["inputs"]


def get_pdb(client, debug, folder):
    requests = []
    headers = {"SymbolChecksum": debug["checksum"], "SymbolChecksumValidationSupported": "1"}
    for url in pdb_urls(debug):
        response, data = client.get(url, headers=headers)
        requests.append(response)
        if response["httpStatus"] != 404:
            break
    write(folder / "symbol-service.json", encoded(requests))
    require(response["httpStatus"] == 200 and data, "符号服务未取得公开 PDB")
    write(folder / "service.pdb", data)


def capture(book, args, binding, root):
    """每轮在新目录独立取件。构建和签名工具使用隔离环境。"""
    root.mkdir(mode=0o700)
    start = now().isoformat()
    snapshot = draft(book) if book is not None else None
    selected = args.revision if args.sequence in (13, 14) else args.bundle
    write(root / "manifest.json", (selected / "manifest.json").read_bytes())
    client = public.OfficialNuGet(20)
    resources = {key: fetch.observe(client, url, root / key) for key, url in fetch.RESOURCES.items()}
    check.certificates(root, resources)
    pairs = list(target_rows(root, binding))
    for key, row, main, symbols, _ in pairs:
        name = key.removesuffix("." + row["version"])
        main.parent.mkdir()
        write(main.parent / "frozen.nupkg", (selected / row["nupkg"]["path"]).read_bytes())
        for file, url in fetch.urls(name, row["version"]).items():
            if file.endswith(".snupkg") and not symbols:
                continue
            result = fetch.observe(client, url, main.parent / file)
            require(result["httpStatus"] == 200, "未取得公开件 " + file)
        if symbols:
            require(sha256(symbols) == (public.OLD_SYMBOL if row["reused"] else row["snupkg"]["sha256"]),
                    "公开符号归档与冻结实物不一致")
    write(root / "resources.json", encoded(resources))
    inspection_pairs = []
    for key, row, main, symbols, inputs in pairs:
        if binding.get("localPair") == key:
            # 仅独立匿名验收核本地修订 PDB，不把它当成公开符号或请求符号服务。
            symbols = main.parent / "local.snupkg"
            write(symbols, (selected / row["snupkg"]["path"]).read_bytes())
            require(sha256(symbols) == row["snupkg"]["sha256"], "本地修订符号与清单不符")
        inspection_pairs.append((key, row, main, symbols, inputs))
    tools.inspect(root, sha256(root / "resources.json"), inspection_pairs)
    for key, row, main, symbols, _ in pairs:
        if symbols:
            debug = load(root / "inspection" / key / "debug.log")
            require(debug["name"] == Path(row["pdb"]["path"]).name, "公开 DLL 的符号名不符")
            get_pdb(client, debug, main.parent)
    end = now().isoformat()
    # 构建产物、临时缓存和用户目录不属于原始核验材料。
    files = material_files(root)
    record = {"binding": binding, "startedAt": start, "finishedAt": end, "draft": snapshot,
              "files": [ref(str(p.relative_to(root)), p.read_bytes()) for p in sorted(files)]}
    verify_downloads(root, binding, record)
    raw = encoded(record)
    write(root / "observation.json", raw)
    return raw


def verified_pair(root, pair, inspection, receipt, fingerprints):
    key, row, main, symbols, inputs = pair
    name = key.removesuffix("." + row["version"])
    folder, tools_dir = main.parent, root / "inspection"
    links = fetch.urls(name, row["version"])
    for file, url in links.items():
        if file.endswith(".snupkg") and not symbols:
            continue
        evidence = load(folder / (file + ".get.json"))
        event = check.observation(folder, file, url, evidence)
        require(event["httpStatus"] == 200, "公开归档或登记未取得")
        if file == "registration.json":
            require(check.registration(folder / file, event, links)["listed"] is True, "精确版本未列出")
    frozen = folder / "frozen.nupkg"
    require(sha256(frozen) == row["nupkg"]["sha256"] and receipt["downloadSha256"] == sha256(main),
            "验签回执、定稿或公开下载摘要不符")
    log = check.tool_log(tools_dir / key / "signature.log", receipt["signature"], check.verify_args(key))
    if row["reused"]:
        require(sha256(main) == public.OLD_SIGNED and "Successfully verified package" in log, "复用引擎签后件不符")
        signature = signature_report(log, fingerprints)
        check.metadata(main, name, row)
    else:
        check.main_payload(frozen, main, name, row)
        signature = check.signature(log, key, frozen, fingerprints, utc(receipt["signature"]["finishedAt"]))
    require(signature["owners"] == [public.OWNER], "仓库签名所有者不符")
    result = {"downloadSha256": sha256(main), "signature": signature}
    if symbols:
        require(sha256(symbols) == (public.OLD_SYMBOL if row["reused"] else row["snupkg"]["sha256"]),
                "公开符号归档摘要不符")
        if row["reused"]:
            debug_log = check.tool_log(tools_dir / key / "debug.log", receipt["debug"],
                                       check.inspect_args("debug", key, row))
            require(debug_log.strip() and receipt["symbolsSha256"] == sha256(symbols), "复用符号核验失败")
            debug = load(tools_dir / key / "debug.log")
        else:
            pairing = check.pairing(tools_dir, name, pair, inspection, receipt)
            debug = pairing["debug"]
            result["sourceLink"] = pairing["sourceLink"]
        events = load(folder / "symbol-service.json")
        urls = pdb_urls(debug)
        require(debug["name"] == Path(row["pdb"]["path"]).name and 1 <= len(events) <= len(urls)
                and [e["url"] for e in events] == urls[:len(events)]
                and [e["httpStatus"] for e in events] == [404] * (len(events) - 1) + [200], "符号服务来源或响应不符")
        for path, kind in [(main, "dll"), (symbols, "pdb")]:
            with ZipFile(path) as archive:
                require(digest(archive.read(row[kind]["path"])) == row[kind]["sha256"], "DLL 或符号成员不符")
        require(sha256(folder / "service.pdb") == row["pdb"]["sha256"], "公开服务 PDB 不符")
        result.update(symbolsSha256=sha256(symbols), pdbSha256=row["pdb"]["sha256"],
                      dllSha256=row["dll"]["sha256"], debug=debug)
    return result


def material_files(root):
    return [p for p in root.rglob("*") if p.is_file() and p != root / "observation.json"
            and not set(p.relative_to(root).parts[:-1]) & {"home", "tmp", "bin", "obj"}]


def verify_downloads(root, binding, observation):
    """重启仅复核固定原件，不执行任何工具。"""
    require([str(p.relative_to(root)) for p in sorted(material_files(root))] ==
            [item["reference"] for item in observation["files"]], "公开核验原件清单不完整")
    resources = load(root / "resources.json")
    fingerprints = check.certificates(root, resources)
    inspection = load(root / "evidence.json")
    work = root / "inspection"
    require(inspection["captureSha256"] == sha256(root / "resources.json")
            and check.tool_log(work / "sdk.log", inspection["sdk"], ["--version"]).strip() == check.SDK
            and (work / "NuGet.Config").read_text() == check.CONFIG, "工具链或验签配置不符")
    for row in [*resources.values(), *(load(p) for p in root.glob("*/*.get.json"))]:
        require(utc(observation["startedAt"]) <= utc(row["startedAt"]) <= utc(row["observedAt"])
                <= utc(observation["finishedAt"]), "GET 证据超出本次窗口")
    results = {}
    for pair in target_rows(root, binding):
        key, row, main, _, inputs = pair
        receipt = inspection["packages"][key]
        results[key] = verified_pair(root, pair, inspection, receipt, fingerprints)
        if binding.get("localPair") == key:
            symbols = main.parent / "local.snupkg"
            require(sha256(symbols) == row["snupkg"]["sha256"], "本地修订符号摘要不符")
            local = (key, row, main, symbols, inputs)
            results[key]["localPair"] = check.pairing(work, binding["subject"]["packageId"], local, inspection, receipt)
    return results
