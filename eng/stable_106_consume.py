#!/usr/bin/env python3
"""10.6 普通组件。仅 run 启动固定消费者，replay 和 summary 离线只读。"""

import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import component_106_probe as probe
from existing_106 import directory
from existing_106_proof import exact, json_bytes, now, read, regular, same, utc
import publish_106_stable as stable
from release_contract import Blocked
import release_pair
import stable_106_report as report
from verify import require, sha256, VerificationError

ERRORS = (stable.Invalid, VerificationError, Blocked, OSError, KeyError, IndexError, OverflowError, BadZipFile,
          ValueError, AttributeError, TypeError, ParseError, subprocess.SubprocessError)


def check_pair(main, symbol):
    require(main["packageId"] == symbol["packageId"] and main["packageVersion"] == symbol["packageVersion"]
            and main["intent"] != symbol["intent"]
            and len({main["loginRun"], main["runId"], symbol["loginRun"], symbol["runId"]}) == 4,
            "主符包键不符或复用了意向、登录、运行")


def component(release, sequence):
    item = list(release.items.values())[sequence - 1]
    expected = probe.JOB if sequence in (9, 10) else probe.MAIL
    require((item["id"], item["version"], item["kind"]) ==
            (expected, "0.2.0", "nupkg" if sequence % 2 else "snupkg"), "序号或冻结件键不符")
    return expected


def check_item(args, book, sequence):
    symbol = sequence % 2 == 0
    root = args.symbol if symbol else args.main
    pin = args.symbol_sha256 if symbol else args.main_sha256
    require(root and pin, "缺单件报告或独立摘要")
    saved = json_bytes(read(root / "report.json", pin))
    require(saved["binding"]["sequence"] == sequence and saved["login"], "报告错件或未核仅登录")
    require(all(previous.get("binding", {}).get("loginRun") != saved["binding"]["loginRun"]
                for previous in book.records[:sequence - 1]), "仅登录运行已用于其他件")
    hashes = saved["sha256"]
    snapshot = json_bytes(read(root / "snapshot.json", hashes["ledger"]))
    # 复算历史前缀，保留当时 nextToCheck。旧报告及凭据摘要不得随整账追加刷新。
    prefix = saved["verifiedPrefix"]
    require(sequence <= prefix <= book.verified_prefix(), "报告前缀不在本次原账内")
    same(snapshot, book.release.identity | dict(records=book.records[:prefix]), "原账历史记录发生变化")
    source = root / "sources" if symbol else None
    current = report.execute(SimpleNamespace(command="report", work=book.work, ledger_sha256=book.ledger_sha,
        binding=root / "binding.json", binding_sha256=hashes["binding"], public=root / "public",
        public_sha256=hashes["public"], run=root / "run.json", run_sha256=hashes["run"], cli=root / "cli.txt",
        cli_sha256=hashes["cli"], login=root / "login.json", login_sha256=saved["login"]["sha256"],
        sources_root=source, remote=source / "remote.json" if symbol else None,
        remote_sha256=saved["remoteSource"]["remoteSha256"] if symbol else None))
    items = list(book.release.items.values())
    expected = current | dict(verifiedPrefix=prefix, nextToCheck=items[prefix] if prefix < len(items) else None,
                              sha256=current["sha256"] | dict(ledger=hashes["ledger"]))
    same(saved, expected, "单件报告与原件、原账或受理状态不符")
    name = component(book.release, sequence)
    public = saved["public"][name + ".0.2.0"]
    if symbol:
        row = book.release.packages[name]
        require(public["snupkg"]["sha256"] == saved["binding"]["uploadSha256"]
                and public["servicePdb"]["sha256"] == public["pdbSha256"] == row["pdb"]["sha256"]
                and public["dllSha256"] == row["dll"]["sha256"] and saved["remoteSource"]["status"] == "verified",
                "符号归档、DLL、服务 PDB 或远程源码不符")
    else:
        core = release_pair.check_receipt(book, book.records[0])
        require(saved["public"]["Du.Abp.10.6.0"]["downloadSha256"] == core["public"]["main"]["downloadSha256"],
                "Du.Abp 前置签后件与原账不符")
    return saved


def consumption(args, name, main):
    evidence = None
    if main:
        bundle = args.main / "public"
        binding = main["binding"]
        evidence = dict(reportSha256=args.main_sha256, binding=binding, receiptSha256=main["sha256"]["receipt"])
    else:
        bundle = args.bundle
    manifest = json_bytes(read(bundle / "manifest.json", stable.MANIFEST_SHA))
    archives = {}
    for package in (name, probe.CORE):
        row = manifest["packages"][package]
        key = package + "." + row["version"]
        archives[package] = main["public"][key]["downloadSha256"] if main else row["nupkg"]["sha256"]
    if args.command == "run":
        work = report.output_path(args.output, args.main or bundle)
        if args.external:
            require(not work.is_relative_to(directory(args.external.absolute())), "不得写入隔离源")
        pin = probe.run(work, name, manifest, archives, evidence, bundle, args.external)
    else:
        require(args.receipt and args.receipt_sha256, "缺消费回执或独立摘要")
        work = directory(args.receipt.absolute())
        pin = args.receipt_sha256
        receipt = json_bytes(read(work / "receipt.json", pin))
        same(receipt, probe.inspect(work, name, archives, evidence), "消费回执与范围、意向、工具或原件不符")
    return dict(status="verified", scope="public" if main else "isolated", packageId=name, receiptSha256=pin,
                archives=archives, actionsAllowed=False)


def check_close(root, pin, item, row, report_sha, receipt_sha, prior=None):
    close = json_bytes(read(root / "close.json", pin))
    binding = item["binding"]
    exact(close, "intent reportSha256 consumptionSha256 approvalSha256 authorized outsideWrites historyUnchanged "
                 "applicable login upload scopeSha256")
    same({k: close[k] for k in ("intent", "reportSha256", "consumptionSha256", "approvalSha256",
                               "authorized", "outsideWrites", "historyUnchanged", "applicable")},
         dict(intent=binding["intent"], reportSha256=report_sha, consumptionSha256=receipt_sha,
              approvalSha256=row["approvalSha256"], authorized=True, outsideWrites=0, historyUnchanged=True,
              applicable=True), "审批、消费适用性、范围或历史依据不符")
    read(root / "approval.json", row["approvalSha256"])
    read(root / "scope.txt", close["scopeSha256"])
    used = {prior[role]["sha256"] for role in ("login", "upload")} if prior else set()
    for role in ("login", "upload"):
        proof = close[role]
        exact(proof, "runId observation observedAt sha256")
        credential = item[role]["credential"]
        require(proof["runId"] == item[role]["runId"] and proof["observation"] in ("expired", "revoked")
                and utc(credential.get("uploadCompletedAt", credential["exchangeCompletedAt"]))
                <= utc(proof["observedAt"]) <= now(),
                f"{role} 缺实测失效或撤销依据")
        require(proof["sha256"] not in used, f"{role} 跨运行复用凭据处理原件")
        used.add(proof["sha256"])
        lines = read(root / (role + "-observation.txt"), proof["sha256"]).decode().splitlines()
        require(lines[0] == "runId=" + proof["runId"] and any(line.strip() for line in lines[1:])
                and not any(line.startswith("runId=") for line in lines[1:]), f"{role} 原件运行定位或依据不符")
    return dict(status="verified", sha256=pin, login=close["login"], upload=close["upload"])


def failure(error):
    reason = str(error) if isinstance(error, (VerificationError, stable.Invalid)) else type(error).__name__
    if isinstance(error, FileNotFoundError) and error.filename:
        reason += " " + Path(error.filename).name
    return dict(status="failed", reason=reason)


def unfinished(book, row):
    """仅投影账本当前指向的原回执。未落指针的材料不能推断受理。"""
    state = row["status"]
    if state == "intent":
        return dict(report=dict(status="pending", reason="原意向结果未知，禁止重发"))
    receipt = release_pair.check_receipt(book, row)
    accepted = receipt["accepted"]
    success = receipt["facts"]["success"]
    public = receipt["public"]["status"]
    require(type(accepted) is bool and type(success) is bool and receipt["proofSha256"] is None
            and accepted == (row["permitAttempted"] and success), "原回执受理依据不符或须按补证流程查证")
    facts = dict(accepted=accepted, publicStatus=public)
    if state == "conflict" or public == "failed":
        return facts | dict(report=dict(status="failed", reason="公开查证冲突，须核原意向及历史回执"))
    if state == "matched":
        require(public == "verified" and not accepted, "归属待核与原回执不符")
        reason = "实物匹配，归属待核"
    else:
        require(state == public == "pending", "原账与公开待核状态不符")
        reason = "原运行已受理，公开待核" if accepted else "原尝试受理未证实，禁止重发"
    return facts | dict(report=dict(status="pending", reason=reason))


def summary(args, book):
    n = args.sequence
    first = n if n % 2 else n - 1
    prefix = book.verified_prefix()
    result = dict(verifiedPrefix=prefix, total=52, actionsAllowed=False, complete=False, items={},
                  consumption=dict(status="unchecked"), effort="unchecked")
    accepted = {}
    for pos in range(first, n + 1):
        facts = dict(report=dict(status="unchecked"), close=dict(status="unchecked"), accepted=None)
        result["items"][str(pos)] = facts
        if pos > len(book.records):
            facts.update(ledgerStatus="absent", report=dict(status="missing", reason="无本件记录"))
            continue
        row = book.records[pos - 1]
        facts["ledgerStatus"] = row.get("status")
        try:
            if pos > prefix:
                facts.update(unfinished(book, row))
                continue
            if row.get("status") == "verified":
                facts["accepted"] = release_pair.check_receipt(book, row)["accepted"]
        except ERRORS as error:
            facts["report"] = failure(error)
            continue
        if not (args.main_sha256 if pos == first else args.symbol_sha256):
            facts["report"] = dict(status="missing", reason="缺单件报告独立摘要")
            continue
        try:
            item = check_item(args, book, pos)
            accepted[pos] = item
            facts["intent"] = item["binding"]["intent"]
            facts["runId"] = item["binding"]["runId"]
            facts.update(accepted=item["accepted"], report=dict(status="verified", sha256=(
                args.main_sha256 if pos == first else args.symbol_sha256)))
        except ERRORS as error:
            facts["report"] = failure(error)
    if first in accepted:
        if not args.receipt:
            result["consumption"] = dict(status="missing", reason="缺主包消费回执")
        else:
            try:
                result["consumption"] = consumption(args, component(book.release, first), accepted[first])
            except ERRORS as error:
                result["consumption"] = failure(error)
    for pos, item in accepted.items():
        facts = result["items"][str(pos)]
        if pos == first:
            pin, root, report_sha = args.main_close, args.main, args.main_sha256
        else:
            pin, root, report_sha = args.symbol_close, args.symbol, args.symbol_sha256
        if not pin:
            facts["close"] = dict(status="missing", reason="缺关闭依据")
        elif result["consumption"]["status"] == "verified":
            try:
                prior = None
                if pos != first:
                    main = accepted[first]
                    check_pair(main["binding"], item["binding"])
                    key = item["binding"]["packageId"] + ".0.2.0"
                    require(item["public"][key]["downloadSha256"] == main["public"][key]["downloadSha256"],
                            "主符签后主包摘要不符")
                    prior = result["items"][str(first)]["close"]
                    require(prior["status"] == "verified", "主包未关闭")
                facts["close"] = check_close(root, pin, item, book.records[pos - 1], report_sha,
                                             args.receipt_sha256, prior)
                if pos != first:
                    facts["reusedConsumption"] = args.receipt_sha256
            except ERRORS as error:
                facts["close"] = failure(error)
    checks = [item["report"] for item in result["items"].values()] + [result["consumption"]] + [
        item["close"] for item in result["items"].values()]
    result["complete"] = all(check["status"] == "verified" for check in checks)
    result["firstFailure"] = next((c for c in checks if c["status"] == "failed"), None)
    if result["complete"]:
        result["next"] = "另评独立修订，禁止原 13、14" if n == 12 else "仅可另评"
    elif any(i["ledgerStatus"] == "conflict" for i in result["items"].values()):
        result["next"] = "停止后件，人工核查原意向冲突，禁止重发"
    elif any(c["status"] == "pending" for c in checks):
        result["next"] = "只查原意向，禁止重发"
    else:
        result["next"] = "仅补验缺项，禁止操作后件或重发"
    return result


def execute(args):
    release = stable.Release()
    name = component(release, args.sequence)
    if args.command != "summary" and args.bundle:
        require(not any((args.main, args.main_sha256, args.work, args.ledger_sha256))
                and (args.command == "replay" or args.external), "隔离与公开输入不可混用，隔离运行须指定第三方源")
        return consumption(args, name, None)
    require(args.work and args.ledger_sha256 and not getattr(args, "external", None), "公开路径须独立核原账")
    work = directory(args.work.absolute())
    require(work.name == "ledger" and sha256(regular(work / "ledger.json")) == args.ledger_sha256, "原账摘要不符")
    book = stable.Ledger(release, work)
    book.require_standard(args.sequence)
    if args.command == "summary":
        require(not (args.sequence % 2 and any((args.symbol, args.symbol_sha256, args.symbol_close))),
                "主包不得指定符号材料")
        result = summary(args, book)
    else:
        result = consumption(args, name, check_item(args, book, args.sequence))
    result.update(ledgerSha256=book.ledger_sha, pairLedgerSha256=book.pair.ledger_sha)
    require(sha256(regular(book.path)) == book.ledger_sha == args.ledger_sha256
            and sha256(regular(book.pair.path)) == book.pair.ledger_sha, "复核期间两账变化")
    return result


def main(argv=None):
    parser = stable.Parser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("run", "replay", "summary"):
        cmd = sub.add_parser(command, allow_abbrev=False)
        cmd.add_argument("--sequence", required=True, type=int, choices=(9, 10, 11, 12) if command == "summary" else (9, 11))
        cmd.add_argument("--work", type=Path)
        cmd.add_argument("--ledger-sha256")
        cmd.add_argument("--main", type=Path)
        cmd.add_argument("--main-sha256")
        if command == "summary":
            cmd.add_argument("--main-close")
            cmd.add_argument("--symbol", type=Path)
            cmd.add_argument("--symbol-sha256")
            cmd.add_argument("--symbol-close")
        else:
            cmd.add_argument("--bundle", type=Path)
        if command == "run":
            cmd.add_argument("--output", type=Path, required=True)
            cmd.add_argument("--external", type=Path)
        else:
            cmd.add_argument("--receipt", type=Path)
            cmd.add_argument("--receipt-sha256")
    try:
        args = stable.parse_args(parser, argv)
        result = execute(args)
        print(stable.encoded(result).decode(), end="")
        if args.command == "summary" and not result["complete"]:
            return 1 if result["firstFailure"] else 2
        return 0
    except KeyboardInterrupt:
        print("消费中断，保留原件，禁止重发", file=sys.stderr)
        return 130
    except ERRORS as error:
        print("消费验收停止，禁止重发：" + failure(error)["reason"], file=sys.stderr)
        return 1


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    sys.exit(main())
