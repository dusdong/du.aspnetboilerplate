#!/usr/bin/env python3
"""10.6 第 9–12 件只读复核。原格式实测及有限续接。默认离线，不执行登录。"""

import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace

from existing_106 import directory
from existing_106_proof import digest, exact, json_bytes, read, regular, same
import publish_106_stable as stable
import stable_106_consume as consume
from verify import require, sha256


ROLES = ("login", "upload")
READERS = ("stable_106_acceptance.py", "stable_106_preflight.py", "publish_106_stable.py",
           "stable_106_consume.py", "stable_106_report.py", "component_106_probe.py", "release_pair.py",
           "release_history.py", "existing_106.py", "existing_106_proof.py", "existing_106_public.py")


def reader_sha():
    return digest(stable.encoded({name: sha256(regular(Path(__file__).with_name(name))) for name in READERS}))


def key(book, sequence):
    item = list(book.release.items.values())[sequence - 1]
    return dict(sequence=sequence, packageId=item["packageId"], version=item["version"],
                kind="main" if item["kind"] == "nupkg" else "symbols", sha256=item["sha256"])


def relative(root, name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*", name),
            "验收原件引用越界或含别名")
    return root / name


def material(root, entry, symbol):
    if entry is None:
        return None, None, None
    exact(entry, "report reportSha256 closeSha256 missingDisposition" +
          ("" if symbol else " consumption consumptionSha256"))
    for name in ("reportSha256", "closeSha256") + (() if symbol else ("consumptionSha256",)):
        value = entry[name]
        require(value is None or re.fullmatch("[0-9a-f]{64}", value), "验收摘要格式不符")
    require(entry["reportSha256"] and not (entry["closeSha256"] and entry["missingDisposition"] is not None),
            "缺报告或关闭依据矛盾")
    return directory(relative(root, entry["report"])), entry["reportSha256"], entry["closeSha256"]


def credentials(root, entry, folder, facts, used):
    # 只从已复核的原报告读身份和时点。独立核准的缺证记录只用于诊断，不会产生通过值。
    report = json_bytes(read(folder / "report.json", entry["reportSha256"]))
    absent = entry["missingDisposition"]
    runs = {}
    if absent is not None:
        exact(absent, "reference sha256 runs")
        source = read(relative(root, absent["reference"]), absent["sha256"]).decode()
        runs = absent["runs"]
        require(type(runs) is dict and runs and runs.keys() <= set(ROLES), "缺证记录角色不符")
        for role, run in runs.items():
            require(run == report[role]["runId"] and re.search(r"(?<!\d)" + run + r"(?!\d)", source),
                    "缺证记录运行号不符")
    close = facts["close"]
    observed = close["status"] == "verified"
    if observed:
        read(folder / "close.json", entry["closeSha256"])
    evidence = {}
    for role in ROLES:
        run = report[role]
        value = dict(runId=run["runId"], jobId=run["jobId"], workflowCommit=report["binding"]["workflowCommit"],
                     runAttempt=1, credential=run["credential"], disposition="unchecked")
        if observed:
            proof = close[role]
            require(proof["sha256"] not in used, "凭据处置原件重复")
            used.add(proof["sha256"])
            value.update(disposition=proof["observation"], evidence="A", observedAt=proof["observedAt"],
                         sourceSha256=proof["sha256"])
        elif role in runs:
            value.update(disposition="missing", evidence="C", sourceSha256=absent["sha256"])
        evidence[role] = value
    facts["credentials"] = evidence
    return [role + ".disposition" for role in ROLES if role in runs]


def items(book, entries, root, through):
    require(type(entries) is dict and entries.keys() <= {str(n) for n in range(9, through + 1)}
            and all(type(entry) is dict for entry in entries.values()), "索引含未登记、重复或范围外的件")
    result = {}
    used = set()
    for start in range(9, through + 1, 2):
        last = min(start + 1, through)
        primary = entries.get(str(start))
        second = entries.get(str(start + 1))
        main, pin, close = material(root, primary, False)
        symbol, secondary_pin, secondary_close = material(root, second, True)
        receipt = receipt_pin = None
        if primary:
            receipt_pin = primary["consumptionSha256"]
            require((primary["consumption"] is None) == (receipt_pin is None), "消费目录与摘要须同时提供")
            if receipt_pin:
                receipt = directory(relative(root, primary["consumption"]))
        args = SimpleNamespace(command="summary", sequence=last, main=main, main_sha256=pin, main_close=close,
                               symbol=symbol, symbol_sha256=secondary_pin, symbol_close=secondary_close,
                               receipt=receipt, receipt_sha256=receipt_pin)
        summary = consume.summary(args, book)
        for n in range(start, last + 1):
            pos = str(n)
            facts = summary["items"][pos] | dict(consumption=summary["consumption"])
            missing = []
            if facts["report"]["status"] == "verified":
                missing += credentials(root, entries[pos], main if n == start else symbol, facts, used)
            for name in ("report", "consumption", "close"):
                check = facts[name]
                if check["status"] != "verified":
                    missing.append(name)
                if check["status"] == "failed":
                    # 底层诊断可能带原件名或路径，不向上游复制。
                    facts[name] = dict(status="failed")
            result[pos] = key(book, n) | facts | dict(missing=missing)
    return result


def review(book, args, *, recorded=False):
    """登记后仅复核原前缀与本次落盘意向。不能用该结果重新选件。"""
    require(args and args.acceptance and args.acceptance_sha256 and args.evidence_root
            and args.ledger_sha256 and args.pair_ledger_sha256, "缺少独立核准的验收索引、两账摘要或原件根")
    root = directory(args.evidence_root.absolute())
    index = json_bytes(read(args.acceptance, args.acceptance_sha256))
    identity = dict(ledgerSha256=args.ledger_sha256, pairLedgerSha256=args.pair_ledger_sha256,
                    inventorySha256=stable.INDEX_SHA)
    same(index, identity | dict(schemaVersion=1, items=index["items"]), "验收索引、批次或两账摘要不符")
    require(book.work.name == "ledger" and book.pair and book.pair.progress()["pairLinked"] == [5, 6]
            and book.pair.ledger_sha == args.pair_ledger_sha256, "缺少已核独立账或两份关联")
    book.require_standard(9)
    prefix = book.verified_prefix()
    require(prefix >= 8 and (recorded or book.ledger_sha == args.ledger_sha256), "须先核清第 8 件基线和当前原账")
    reader = reader_sha()
    total = len(book.release.items)
    through = min(12, len(book.records) - int(recorded))
    rows = items(book, index["items"], root, through)
    assessment = assess(book, rows, recorded=recorded)
    read(args.acceptance, args.acceptance_sha256)
    book.pair.unchanged()
    require(reader == reader_sha(), "验收读者变化")
    checked = {"from": 9, "through": through} if through >= 9 else dict(status="unchecked")
    return identity | dict(batch=book.release.batch.tag, acceptanceSha256=args.acceptance_sha256,
                           readerSha256=reader, actionsAllowed=False, verifiedPrefix=prefix, total=total,
                           checkedRange=checked, effort="unchecked", items=rows, **assessment)


def assess(book, rows, *, recorded=False):
    prefix = book.verified_prefix()
    total = len(book.release.items)
    failed = any(facts[name]["status"] == "failed" for facts in rows.values()
                 for name in ("report", "consumption", "close"))
    first = next((key(book, row["sequence"]) | dict(missing=row["missing"])
                  for row in rows.values() if row["missing"]), None)
    block = None
    if prefix < total:
        reason = "NO_RECORD"
        if not book.complete_prefix():
            reason = book.records[prefix]["status"].upper()
            if reason == "PENDING" and rows.get(str(prefix + 1), {}).get("accepted"):
                reason = "PENDING_PUBLIC_INDEX"
        elif prefix in (12, 13):
            reason = "REVISION_REFERENCE_REQUIRED"
        block = key(book, prefix + 1) | dict(reason=reason)
    candidate = None
    if not recorded and not first and 8 <= prefix < 12 and block["reason"] == "NO_RECORD":
        candidate = key(book, prefix + 1)
    return dict(firstBlock=block, firstUnclosed=first, reviewCandidate=candidate,
                complete=bool(rows) and first is None and book.complete_prefix() and prefix <= 12, failed=failed)


def prerequisite(book, sequence, args, *, recorded=False):
    require(10 <= sequence <= 12, "未定义后续件验收规则，原 13、14 禁发")
    require(args and book.ledger_sha == args.ledger_sha256, "缺原账独立摘要或原账已变")
    current = stable.Ledger(stable.Release(), directory(book.work))
    same(current.records, book.records, "原账已变")
    version = json_bytes(read(args.acceptance, args.acceptance_sha256))["schemaVersion"]
    if version == 4:
        from stable_106_resumed import prerequisite as resumed
        result = resumed(current, args, recorded)
        require(result["verifiedPrefix"] == sequence - 1 and not result["firstUnclosed"]
                and len(current.records) == sequence - 1 + int(recorded), "恢复后前件未关或非原意向")
    elif version == 2:
        from stable_106_continue import review as continuation
        result = continuation(current, args, recorded=recorded, live=True)
    else:
        require(not any(row.get("recovery", {}).get("source") == stable.RETRY_SOURCE
                        for row in current.records[9:]), "原恢复记录禁止使用旧索引")
        require(not any("historySha256" in row.get("acceptance", {}) for row in current.records[9:]),
                "已有续接意向，禁止切回旧索引")
        result = review(current, args, recorded=recorded)
    if recorded:
        require(len(current.records) == sequence and current.records[-1]["status"] == "intent"
                and result["verifiedPrefix"] == sequence - 1 and not result["firstUnclosed"], "只可查证原意向")
    elif version != 4:
        same(result["reviewCandidate"], key(current, sequence), "前件尚未关闭或非唯一候选")
    names = ("acceptanceSha256", "ledgerSha256", "pairLedgerSha256", "readerSha256")
    return {k: result[k] for k in names + (("historySha256",) if version in (2, 4) else ())}


def main(argv=None):
    parser = stable.Parser(description=__doc__, allow_abbrev=False)
    parser.set_defaults(command="acceptance")
    parser.add_argument("--work", type=Path, required=True)
    stable.add_acceptance_options(parser, required=True)
    parser.add_argument("--verify-issuer", action="store_true", help="仅续接索引，显式从托管来源和独立时钟只读核实")
    try:
        args = stable.parse_args(parser, argv)
        book = stable.Ledger(stable.Release(), directory(args.work.absolute()))
        version = json_bytes(read(args.acceptance, args.acceptance_sha256))["schemaVersion"]
        if version == 4:
            from stable_106_resumed import prerequisite as resumed
            result = resumed(book, args, live=args.verify_issuer)
            prefix = result["verifiedPrefix"]
            reason = "REVISION_REFERENCE_REQUIRED" if prefix == 12 else "NO_RECORD"
            if prefix < len(book.records):
                pending = result["items"][str(prefix + 1)]
                reason = "PENDING_PUBLIC_INDEX" if pending["accepted"] else pending["ledgerStatus"].upper()
            result["firstBlock"] = key(book, prefix + 1) | dict(reason=reason)
        elif version == 2:
            from stable_106_continue import review as continuation
            result = continuation(book, args, live=args.verify_issuer)
        else:
            require(not args.verify_issuer, "旧验收索引不支持签发期限")
            result = review(book, args)
        print(stable.encoded(result).decode(), end="")
        return 1 if result["failed"] else 0 if result["complete"] else 2
    except KeyboardInterrupt:
        return 130
    except (*consume.ERRORS, stable.HTTPException) as error:
        print("验收输入或原件无法复核，停止后件：" + type(error).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    sys.exit(main())
