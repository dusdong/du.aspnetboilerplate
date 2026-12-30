"""原批第 10–12 件的独立续接索引。旧整账入口和原消费探针不变。"""

from copy import copy
import json
import os
from pathlib import Path
from types import SimpleNamespace

import existing_106
from existing_106_proof import digest, exact, json_bytes, now, read, regular, same, utc
import publish_106_stable as stable
import stable_106_acceptance as gate
import stable_106_consume as consume
import stable_106_exception as history
import stable_106_issuer as issuer
from verify import require, sha256

# 核准者独立固定的肯定答复及其相对定位。复制答复不能绕过原目录的停用标记。
APPROVAL = "336f0c9a0a03d724505d66ac308831b7516b6d7a03d5e0a96901ef06314937a6"
LOCATION = "fd61178b5d645fc7d93ec48fa709cf4f742c0af493ae3f807f0c597d12d2b6f1"


def reader_sha():
    files = ("stable_106_continue.py", "stable_106_exception.py", "stable_106_issuer.py",
             "check_106_stable_login.py", "stable_106_verify.py", "next_major_hosted.py", "r5_oidc.py",
             "ready-106/Component.cs")
    tools = {name: sha256(regular(Path(__file__).parent / name)) for name in files}
    return digest(stable.encoded(tools | dict(reader=gate.reader_sha(), workflow=sha256(
        regular(stable.ROOT / stable.login.WORKFLOW)))))


def prefix_sha(book, n):
    # 与 write_durable_json 一致，原账保留键序，审批和索引才使用排序编码。
    value = book.release.identity | dict(records=book.records[:n])
    return digest((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def snapshot(book, args, paths, entries):
    files, stamps = history._history(book)
    approval = paths["approval"].parent
    markers = [approval / "revoked", approval / "conflict", existing_106.revision_root(book.work)]
    stamps[approval] = history._stamp(approval)
    inputs = [args.acceptance, *paths.values()]
    for row in book.records[:9]:
        if row.get("recordType") == "existingEvidence":
            inputs.append(book.work.parent / row["evidenceRef"])
        if "recovery" in row:
            inputs.append(book.work.parent / ("recovery-" + row["recovery"]["prior"]["binding"]["intent"]))
    for seq, entry in entries.items():
        main = gate.directory(gate.relative(args.evidence_root, entry["report"]))
        inputs.append(main)
        markers.extend(main / name for name in ("login-observation.txt", "upload-observation.txt", "revoked", "conflict"))
        if seq == "9":
            markers.append(main / "close.json")
            inputs.append(gate.relative(args.evidence_root, entry["missingDisposition"]["reference"]))
        if entry.get("consumption"):
            receipt = gate.directory(gate.relative(args.evidence_root, entry["consumption"]))
            source = receipt / "receipt.json"
            inputs.append(source)
            for name in json_bytes(read(source, entry["consumptionSha256"])).get("files", {}):
                path = receipt / name
                require(path.resolve().is_relative_to(receipt), "消费原件越界")
                inputs.append(path)
    while inputs:
        path = inputs.pop()
        stamps[path] = history._stamp(path)
        if path.is_dir():
            inputs.extend(gate.directory(path).iterdir())
        else:
            regular(path)
    require(not any(os.path.lexists(path) for path in markers), "有新增依据、修订或停用标记")
    return files, stamps, reader_sha()


def replay(book, args, paths, decision, proof, entry, files, started, failure=None):
    observed, recorded = utc(proof["observedAt"]), utc(decision["recordedAt"])
    require(observed <= recorded <= started and book.pair.ledger_sha == proof["pairLedgerSha256"],
            "历史决定时点或独立账不符")
    old = copy(book)
    old.records = book.records[:9]
    old.ledger_sha = prefix_sha(book, 9)
    old.pair = copy(book.pair)
    old.pair.origin = old
    require(old.verified_prefix() == 9 and old.ledger_sha == proof["ledgerSha256"], "追加前原账不符")
    audit = json_bytes(read(paths["audit"], proof["auditSha256"]))
    added = tuple("ledger/" + row["receipt"] + "/" for row in book.records[9:])
    if failure is not None:
        # 只有复算了原首败、诊断与唯一恢复的读者才传入首败行。当前清单不裁剪。
        same(book.records[9]["recovery"]["prior"], failure, "首败与恢复错绑")
        added += ("ledger/" + failure["receipt"] + "/",)
    original = {k: v for k, v in files.items() if not k.startswith(added)}
    original["ledger/ledger.json"] = old.ledger_sha
    same(original, audit, "两账原始清单不符")
    main = gate.relative(args.evidence_root, entry["report"])
    receipt = gate.relative(args.evidence_root, entry["consumption"])
    record = gate.relative(args.evidence_root, entry["missingDisposition"]["reference"])
    post = json_bytes(read(paths["post_scope"], proof["postScopeSha256"]))
    # 读取实际整账上的第 9 件，只有回放结果的前缀、标签和摘要回到批准时点。
    rows = gate.items(book, {"9": entry}, args.evidence_root, 9)
    ordinary = dict(items=rows, **gate.assess(old, rows))
    accepted = history._check(old, SimpleNamespace(acceptance_sha256=proof["indexSha256"]), proof["batch"],
                              ordinary, entry, main, record, decision, proof, post, observed)
    summary = history._replay(book, entry, main, receipt)
    summary.update(verifiedPrefix=9, ledgerSha256=old.ledger_sha)
    require(not summary["complete"] and summary["firstFailure"] is None
            and summary["consumption"] == rows["9"]["consumption"]
            and stable.encoded(summary) == read(paths["summary"], proof["summarySha256"]), "原汇总复核不符")
    return rows, history._closed(proof, accepted, APPROVAL, decision, summary)


def close(folder, entry, report, row, consumption, live):
    pin = entry["closeSha256"]
    data = json_bytes(read(folder / "close.json", pin))
    same(data, dict(intent=report["binding"]["intent"], reportSha256=entry["reportSha256"],
                    consumptionSha256=consumption["receiptSha256"], approvalSha256=row["approvalSha256"],
                    authorized=True, outsideWrites=0, historyUnchanged=True, applicable=True,
                    scopeSha256=data["scopeSha256"], issuerSha256=data["issuerSha256"], rule=issuer.RULE),
         "授权、消费或关闭范围不符")
    read(folder / "approval.json", row["approvalSha256"])
    read(folder / "scope.txt", data["scopeSha256"])
    proof = issuer.verify(folder / "issuer.json", data["issuerSha256"], report, live=live)
    roles = {}
    for role in gate.ROLES:
        item = proof[role]
        roles[role] = dict(runId=report[role]["runId"], jobId=item["jobId"], evidence="B",
                           credential=item["event"], disposition="term-elapsed", observation=None,
                           observedAt=proof["observedAt"], sourceSha256=data["issuerSha256"])
    if not live:
        for value in roles.values():
            value.update(disposition="unchecked")
    return dict(status="verified" if live else "unchecked", sha256=pin, rule=issuer.RULE, clock=proof["clock"]), roles


def successor(book, n, entries, root, rows, live):
    row = book.records[n - 1]
    facts = gate.key(book, n) | dict(ledgerStatus=row["status"], accepted=None, missing=["close"],
        report=dict(status="missing"), consumption=dict(status="unchecked"), close=dict(status="missing"))
    if n > book.verified_prefix():
        facts.update(consume.unfinished(book, row))
        facts["missing"] = ["report", "close"]
        return facts
    facts["accepted"] = consume.release_pair.check_receipt(book, row)["accepted"]
    symbol = n % 2 == 0
    pos = str(n)
    entry = entries.get(pos)
    if not entry:
        facts["missing"] = ["report", "close"]
        return facts
    folder, pin, closed = gate.material(root, entry, symbol)
    require(entry["missingDisposition"] is None, "缺证不得作为签发依据")
    options = SimpleNamespace(command="summary", main=folder, main_sha256=pin, symbol=folder, symbol_sha256=pin)
    report = consume.check_item(options, book, n)
    facts.update(intent=report["binding"]["intent"], report=dict(status="verified", sha256=pin))
    if symbol:
        main = entries[str(n - 1)]
        original = json_bytes(read(gate.relative(root, main["report"]) / "report.json", main["reportSha256"]))
        consume.check_pair(original["binding"], report["binding"])
        key = report["binding"]["packageId"] + "." + report["binding"]["packageVersion"]
        require(original["public"][key]["downloadSha256"] == report["public"][key]["downloadSha256"],
                "主符签后主包摘要不符")
        consumption = rows[str(n - 1)]["consumption"]
        facts.update(reusedConsumption=consumption["receiptSha256"])
    else:
        if not entry["consumptionSha256"]:
            require(entry["consumption"] is None and not closed, "缺公开签后消费")
            facts["missing"] = ["consumption", "close"]
            return facts
        options.receipt = gate.relative(root, entry["consumption"])
        options.receipt_sha256 = entry["consumptionSha256"]
        consumption = consume.consumption(options, consume.component(book.release, n), report)
    facts["consumption"] = consumption
    if closed:
        facts["close"], facts["credentials"] = close(folder, entry, report, row, consumption, live)
        facts["missing"] = [] if live else ["issuer.source", "close"]
    return facts


def binding(index, reader):
    return dict(acceptanceSha256=digest(stable.encoded(index)), readerSha256=reader,
                ledgerSha256=index["ledgerSha256"], pairLedgerSha256=index["pairLedgerSha256"],
                historySha256=APPROVAL)


def review(book, args, *, recorded=False, live=False, original_failure=False):
    through = 9 if original_failure else len(book.records) - int(recorded)
    started = now()
    root = gate.directory(args.evidence_root.absolute())
    require(book.work.name == "ledger" and book.release.identity["scope"] == history.SCOPE
            and book.release.batch.tag == "v10.6.0" and 9 <= len(book.records) <= 12 and book.pair
            and book.pair.progress()["pairLinked"] == [5, 6], "非原批、原位置或核准范围")
    book.require_standard(10)
    raw = read(args.acceptance, args.acceptance_sha256)
    index = json_bytes(raw)
    same(index, dict(schemaVersion=2, ledgerSha256=args.ledger_sha256, pairLedgerSha256=args.pair_ledger_sha256,
                     inventorySha256=stable.INDEX_SHA, history=index["history"], items=index["items"]), "续接索引不符")
    require(raw == stable.encoded(index) and index["ledgerSha256"] == prefix_sha(book, through)
            and index["pairLedgerSha256"] == book.pair.ledger_sha
            and type(index["items"]) is dict and index["items"].keys() <= {str(i) for i in range(10, through + 1)},
            "索引编码、范围或当次两账不符")
    refs = index["history"]
    exact(refs, "approval rule close evidence summary audit post_scope index")
    paths = {k: gate.relative(root, name) for k, name in refs.items()}
    require(digest(os.fsencode(os.path.relpath(paths["approval"], book.work.parent))) == LOCATION
            and root == Path(os.path.commonpath((book.work.parent, paths["approval"]))), "核准位置不符")
    decision, proof = history._decisions(paths["approval"], APPROVAL, paths["rule"], paths["close"], paths["evidence"])
    past = json_bytes(read(paths["index"], proof["indexSha256"]))
    same(past, dict(schemaVersion=1, inventorySha256=stable.INDEX_SHA, ledgerSha256=proof["ledgerSha256"],
                    pairLedgerSha256=proof["pairLedgerSha256"], items={"9": past["items"]["9"]}), "原验收索引不符")
    entries = past["items"] | index["items"]
    before = snapshot(book, args, paths, entries)
    files, _, reader = before
    read(args.acceptance, args.acceptance_sha256)
    read(paths["approval"], APPROVAL)
    read(paths["index"], proof["indexSha256"])
    for name in ("rule", "close", "evidence"):
        read(paths[name], decision[name + "Sha256"])
    current = stable.Ledger(stable.Release(), gate.directory(book.work))
    same(current.records, book.records, "落盘意向、审批或原前缀已变")
    require(current.pair.ledger_sha == args.pair_ledger_sha256, "独立账读取时已变")
    require(sha256(regular(args.acceptance)) == args.acceptance_sha256, "续接索引已变")
    require(current.ledger_sha == files["ledger/ledger.json"] == prefix_sha(current, len(current.records)),
            "原账字节不符")
    rows, exception = replay(current, args, paths, decision, proof, entries["9"], files, started)
    if original_failure:
        require(len(current.records) == 10 and current.verified_prefix() == 9 and not index["items"]
                and current.records[-1]["status"] == "pending"
                and "recovery" not in current.records[-1], "只可重验原准备失败时的前件")
        current.pair.unchanged()
        require(before == snapshot(current, args, paths, entries), "复核期间原件变化")
        return exception

    jobs = {r["jobId"] for r in rows["9"]["credentials"].values()}
    first = None
    for n, row in enumerate(current.records[9:], 10):
        require("recordType" not in row and "recovery" not in row and
                all(previous.get("binding", {}).get("loginRun") != row["binding"]["loginRun"]
                    for previous in current.records[:n - 1]), "非合法普通追加或登录复用")
        prior = index | dict(ledgerSha256=prefix_sha(current, n - 1),
                             items={str(i): entries[str(i)] for i in range(10, n)})
        same(row["acceptance"], binding(prior, reader), "追加意向未绑定原前缀、批准或原索引")
        if row["status"] == "intent":
            require(not os.path.lexists(book.work / row["receipt"]), "原意向已有未归账证据")
        if n > through:
            require(row["status"] == "intent" and not first, "只可复核本次原意向")
            break
        require(not first or not live and first["missing"] == ["issuer.source", "close"],
                "未关闭前件后出现追加")
        facts = rows[str(n)] = successor(current, n, entries, root, rows, live)
        if facts["missing"] and not first:
            first = gate.key(current, n) | dict(missing=facts["missing"])
        for value in facts.get("credentials", {}).values():
            require(value["jobId"] not in jobs, "作业跨角色或跨件复用")
            jobs.add(value["jobId"])
    prefix = current.verified_prefix()
    reason = "REVISION_REFERENCE_REQUIRED" if prefix == 12 else "NO_RECORD"
    if not current.complete_prefix():
        reason = current.records[prefix]["status"].upper()
        if reason == "PENDING" and rows.get(str(prefix + 1), {}).get("accepted"):
            reason = "PENDING_PUBLIC_INDEX"
    block = gate.key(current, prefix + 1) | dict(reason=reason)
    candidate = gate.key(current, prefix + 1) if not first and reason == "NO_RECORD" and not recorded else None
    current.pair.unchanged()
    require(before == snapshot(current, args, paths, entries) and started <= now(), "复核期间输入或时钟变化")
    return binding(index, reader) | dict(batch=current.release.batch.tag, inventorySha256=stable.INDEX_SHA,
        verifiedPrefix=prefix, total=52, actionsAllowed=False, checkedRange={"from": 9, "through": through},
        firstBlock=block, firstUnclosed=first, reviewCandidate=candidate, complete=not first and current.complete_prefix(),
        exception=exception, items=rows, effort="unchecked", failed=reason == "CONFLICT")
