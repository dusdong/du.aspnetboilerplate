#!/usr/bin/env python3
"""独立进程只读复核原十行及 11、12 的隔离追加。绝不提供操作资格。"""

from copy import copy
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from existing_106_proof import digest, exact, json_bytes, now, read, regular, same, utc
import publish_106_stable as stable
import stable_106_continue as chain
import stable_106_retry as retry
from verify import VerificationError, require, sha256

gate, history = chain.gate, chain.history


def reader_sha():
    # 仅绑定新样本。原第十件审批中的旧读者摘要由固定的首次失败原件证明。
    return digest(stable.encoded(dict(successor=sha256(regular(Path(__file__))),
                                      retry=sha256(regular(Path(retry.__file__))), dependencies=chain.reader_sha())))


def _ledger(work, original):
    class History(stable.Ledger):
        def validate_attempt(self, entry, name):
            if entry["binding"]["sequence"] >= 10:
                require(entry["binding"]["loginRun"] not in self.logins, "后继登录复用")
            if entry.get("recovery", {}).get("source") != stable.RETRY_SOURCE:
                return super().validate_attempt(entry, name)
            # 复用原关联校验，传入独立固定的失败原件。整账、顺序与去重集合仍由外层逐行核实。
            require(entry is self.records[9], "恢复位置不符")
            same(original, self.release.identity | dict(records=self.records[:9] + [entry["recovery"]["prior"]]),
                 "前九件或原准备失败行不符")
            previous = copy(self)
            previous.records = original["records"]
            stable.Ledger.validate_attempt(previous, entry, name)

    book = History(stable.Release(), work)
    book.require_standard(10)
    require(work.name == "ledger" and book.release.identity["scope"] == history.SCOPE
            and book.release.batch.tag == "v10.6.0" and book.pair and book.pair.progress()["pairLinked"] == [5, 6]
            and 10 <= len(book.records) <= 12 and chain.prefix_sha(book, len(book.records)) == book.ledger_sha,
            "非原批或完整两账不符")
    return book


def _failure(book, root, index, original):
    prior = original["records"][9]
    row = book.records[9]
    link = row.get("recovery")
    if not link:
        require(book.ledger_sha == retry.ORIGINAL, "非原十行失败记录或缺唯一恢复")
    else:
        require(link["source"] == stable.RETRY_SOURCE, "恢复来源不符")
    main = retry.first_failure(book, prior, json_bytes(read(gate.relative(root, index["jobs"]), retry.JOBS)))
    ninth = chain.consume.release_pair.check_receipt(book, book.records[8])
    require(main == ninth["public"]["main"]["downloadSha256"], "失败回执引用了其他主包")
    if not link:
        return None
    b, diagnosis = row["binding"], link["diagnosis"]
    folder = gate.directory(gate.relative(root, index["diagnosis"]))
    report = json_bytes(read(folder / "diagnosis.json", diagnosis["reportSha256"]))
    exact(report, "after before diagnosticJob diagnosticRun intent login observedAt status workflowCommit")
    require(report["workflowCommit"] == b["workflowCommit"] and report["status"] in chain.issuer.ACTIVE
            and all(report[k] == diagnosis[k] for k in ("diagnosticRun", "intent", "observedAt"))
            and diagnosis["diagnosticRun"] not in book.logins | book.runs
            and diagnosis["intent"] not in book.intents | book.pair.intents
            and utc(prior["createdAt"]) < utc(diagnosis["observedAt"]) <= utc(row["createdAt"])
            < utc(diagnosis["until"]),
            "诊断身份、运行或时窗不符")
    login = report["login"]
    event = login["issuer"]
    same(event, chain.issuer.check(event["event"], b, "login", login["jobId"],
                                   event["stepStartedAt"], event["stepCompletedAt"]), "诊断登录签发错绑")
    require(login["success"] is True and utc(event["event"]["completedAt"]) <= utc(diagnosis["observedAt"])
            and utc(diagnosis["until"]) <= chain.issuer.expiry(event["event"]["expires"]), "诊断登录或期限不符")
    before, after = [json_bytes(read(folder / (key + ".json"), report[key])) for key in ("before", "after")]
    same(before["scope"], after["scope"], "诊断前后范围改变")
    scope = before["scope"]
    fields = ("assetId", "draftId", "fileName", "tagCommit", "tagObject", "workflowCommit")
    same(scope["fields"], {key: b[key] for key in fields}, "诊断目标不符")
    require(scope["assetsSha256"] == b["assetsSha256"], "诊断附件不符")
    for check in (before, after):
        require(check["actionsAllowed"] is False, "诊断不能授权")
        retry.target(check["observations"], main)
    return report


def _attempt(book, row, folder):
    b = row["binding"]
    read(folder / "approval.json", row["approvalSha256"])
    if row["status"] == "intent":
        require(not os.path.lexists(book.work / row["receipt"]), "意向已有未归账观察")
        return "unknown" if "runId" in b else "intent"
    result = chain.consume.release_pair.check_receipt(book, row)
    run = stable.load(regular(folder / "run.json"))
    require(utc(row["createdAt"]) <= utc(run["createdAt"]), "运行早于登记")
    facts, _ = retry.report.upload(book.release, b, run, regular(folder / "cli.txt").read_bytes())
    same(facts, result["facts"], "受理与首次作业不符")
    require([stable.ISSUE_PUSH, "success"] in facts["steps"] and row["permitAttempted"], "未证限定步骤放行")
    for old in book.history(row, facts):
        retry.report.accepted(old)
        if old["status"] == "pending":
            retry.verify.known_delay(b, old["public"])
        else:
            require(old["status"] == old["public"]["status"] == "verified", "原意向观察冲突")
    require(row["status"] in ("pending", "verified"), "停止于未决的查账结果")
    return "accepted" if row["status"] == "pending" else "verified"


def _closed(book, root, n, entries, fact, ref):
    # 离线 issuer.verify 已复算两份事件与时序。另与独立固定的当时关闭回执逐字段比对。
    exact(ref, "reference sha256")
    saved = json_bytes(read(gate.relative(root, ref["reference"]), ref["sha256"]))
    # 现场第二个进程有独立校时，不能把第一次的时钟复制到后一次。
    checked = saved["fact"]["credentials"]["login"]["observedAt"]
    require(utc(fact["credentials"]["login"]["observedAt"]) <= utc(checked) <= now(), "关闭复核时间回退")
    roles = {role: data | dict(disposition="term-elapsed", observedAt=checked)
             for role, data in fact["credentials"].items()}
    historical = fact | dict(close=fact["close"] | dict(status="verified"), credentials=roles, missing=[])
    pair = {str(n): entries[str(n)]}
    if n % 2 == 0:
        main = entries[str(n - 1)]
        pair[str(n - 1)] = {k: main[k] for k in ("report", "reportSha256")}
    same(saved, dict(fact=historical, entries=pair, ledgerSha256=chain.prefix_sha(book, n),
                     pairLedgerSha256=book.pair.ledger_sha, verifiedPrefix=n, actionsAllowed=False),
         "当时关闭回执与独立复算不符")
    return utc(checked)


def _through(index, book, n, files):
    # 已独立核准的前缀清单还覆盖未被末次指针选中的全部历史观察。
    added = tuple("ledger/" + row["receipt"] + "/" for row in book.records[n:])
    audit = {name: value for name, value in files.items() if not name.startswith(added)}
    audit["ledger/ledger.json"] = chain.prefix_sha(book, n)
    return index | dict(ledgerSha256=audit["ledger/ledger.json"], filesSha256=digest(stable.encoded(audit)), **{
        key: {pos: value for pos, value in index[key].items() if int(pos) <= n}
        for key in ("attempts", "items", "closures")})


def _review(root, path, pin):
    started = now()
    index = json_bytes(read(path, pin))
    exact(index, "schemaVersion inventorySha256 work ledgerSha256 pairLedgerSha256 failure jobs priorIndex "
                 "diagnosis attempts items closures filesSha256")
    require(index["schemaVersion"] == 3 and index["inventorySha256"] == stable.INDEX_SHA
            and digest(stable.encoded(index)) == pin, "隔离索引格式不符")
    work = gate.directory(gate.relative(root, index["work"]))
    failed = gate.relative(root, index["failure"])
    original = json_bytes(read(failed, retry.ORIGINAL))
    prior = original["records"][9]
    old = gate.relative(root, index["priorIndex"])
    past = json_bytes(read(old, prior["acceptance"]["acceptanceSha256"]))
    same(past, dict(schemaVersion=2, inventorySha256=stable.INDEX_SHA, ledgerSha256=prior["acceptance"]["ledgerSha256"],
                    pairLedgerSha256=index["pairLedgerSha256"], history=past["history"], items={}), "时点索引不符")
    same(prior["acceptance"], chain.binding(past, prior["acceptance"]["readerSha256"]), "原批准错绑")
    exact(past["history"], "approval rule close evidence summary audit post_scope index")
    paths = {k: gate.relative(root, name) for k, name in past["history"].items()}
    require(digest(os.fsencode(os.path.relpath(paths["approval"], work.parent))) == chain.LOCATION
            and root == Path(os.path.commonpath((work.parent, paths["approval"]))), "原例外位置不符")
    decision, proof = history._decisions(paths["approval"], chain.APPROVAL, paths["rule"], paths["close"], paths["evidence"])
    nine = json_bytes(read(paths["index"], proof["indexSha256"]))
    same(nine, dict(schemaVersion=1, inventorySha256=stable.INDEX_SHA, ledgerSha256=proof["ledgerSha256"],
                    pairLedgerSha256=proof["pairLedgerSha256"], items={"9": nine["items"]["9"]}), "例外索引错绑")
    entries = nine["items"] | index["items"]
    args = SimpleNamespace(acceptance=path, evidence_root=root)
    source = [failed, old, gate.relative(root, index["jobs"])]
    source.extend(gate.relative(root, ref["reference"]) for ref in index["closures"].values())
    attempts = [gate.directory(gate.relative(root, name)) for name in index["attempts"].values()]
    folders = attempts.copy()
    if index["diagnosis"]:
        folder = gate.directory(gate.relative(root, index["diagnosis"]))
        folders.append(folder)
        source.extend(folder / name for name in ("before.json", "after.json", "diagnosis.json"))

    def snapshot():
        for folder in (work.parent, paths["approval"].parent, old.parent, *folders):
            require(not any(os.path.lexists(folder / name) for name in ("stop", "revoked", "conflict", "unsent-10.json")),
                    "原件已停用或冲突")
        extra = source + [p for folder in attempts for p in folder.iterdir() if not p.is_dir()]
        return (chain.snapshot(SimpleNamespace(work=work, records=original["records"]), args, paths, entries),
                {p: history._stamp(p) for p in [*folders, *extra, work.parent]}, reader_sha())

    before = snapshot()
    read(failed, retry.ORIGINAL)
    read(old, prior["acceptance"]["acceptanceSha256"])
    read(paths["index"], proof["indexSha256"])
    history._decisions(paths["approval"], chain.APPROVAL, paths["rule"], paths["close"], paths["evidence"])
    book = _ledger(work, original)
    require((book.ledger_sha, book.pair.ledger_sha) == (index["ledgerSha256"], index["pairLedgerSha256"]),
            "整账或独立账错绑")
    require(digest(stable.encoded(before[0][0])) == index["filesSha256"], "当前两账清单不符")
    diagnosis = _failure(book, root, index, original)
    positions = {str(n) for n in range(10, len(book.records) + 1)} if diagnosis else set()
    require(bool(diagnosis) == bool(index["diagnosis"]) and index["attempts"].keys() == positions
            and index["closures"].keys() <= index["items"].keys() <= positions, "后缀范围或证据越界")
    # 只在本只读子进程的离线报告中复用刚核过的整账。原 Ledger、续接与执行器保持原样。
    def current(release, directory):
        require(directory == work and release.identity == book.release.identity, "重读目标改变")
        book.pair.unchanged()
        return book

    retry.report.stable = SimpleNamespace(**(vars(stable) | dict(Ledger=current)))
    try:
        files = before[0][0]
        if diagnosis:
            files = {p: value for p, value in files.items() if not p.startswith("ledger/" + prior["receipt"] + "/")}
        rows, exception = chain.replay(book, args, paths, decision, proof, entries["9"], files, started)
        jobs = {role["jobId"] for role in rows["9"]["credentials"].values()}
        first = None
        closed_at = utc(exception["recordedAt"])
        require(closed_at <= utc(prior["createdAt"]), "原意向早于例外批准")
        if not diagnosis:
            first = gate.key(book, 10) | dict(missing=["recovery", "report", "close"])
            rows["10"] = dict(stage="failure", accepted=False, permitAttempted=False)
        else:
            job = stable.oidc.github_id(diagnosis["diagnosticJob"])
            require(job not in jobs, "诊断作业重复")
            jobs.add(job)
        for pos in sorted(positions):
            n = int(pos)
            row = book.records[n - 1]
            require(first is None and "recordType" not in row, "未关闭前件或越序")
            require(closed_at <= utc(row["createdAt"]) <= started, "登记早于前件关闭或晚于复核")
            if n > 10:
                require("recovery" not in row, "后缀禁止恢复")
                b = row["binding"]
                name = chain.consume.component(book.release, n)
                require(b["packageId"] == name, "后缀非冻结件")
                if n == 11:
                    core = chain.consume.release_pair.check_receipt(book, book.records[0])
                    require(rows["9"]["consumption"]["archives"]["Du.Abp"] ==
                            core["public"]["main"]["downloadSha256"], "核心前置错绑")
                else:
                    main = book.records[10]["binding"]
                    require(main["packageId"] == name and main["packageVersion"] == b["packageVersion"]
                            and rows["11"]["consumption"]["status"] == "verified", "同版主包或消费未核")
                same(row["acceptance"], chain.binding(_through(index, book, n - 1, before[0][0]), before[2]), "普通件批准错绑")
            folder = gate.directory(gate.relative(root, index["attempts"][pos]))
            stage = _attempt(book, row, folder)
            entry = entries.get(pos)
            require(not entry or stage == "verified" and entry["report"] == index["attempts"][pos],
                    "未验件或错件报告")
            facts = rows[pos] = chain.successor(book, n, entries, root, rows, live=False)
            if entry and entry["closeSha256"]:
                if n == 10:
                    login = stable.load(folder / "issuer.json")["login"]
                    same(diagnosis["login"]["issuer"], login, "登录诊断与关闭签发不符")
                for role in facts["credentials"].values():
                    require(role["jobId"] not in jobs, "作业复用")
                    jobs.add(role["jobId"])
                if pos in index["closures"]:
                    closed_at = _closed(book, root, n, entries, facts, index["closures"][pos])
                    stage = "closed"
                    facts.update(missing=[], historicalClose="verified")
            else:
                require(pos not in index["closures"], "缺少关闭依据")
            facts.update(stage=stage)
            if stage != "closed":
                first = gate.key(book, n) | dict(missing=facts["missing"])
    finally:
        retry.report.stable = stable
    book.pair.unchanged()
    require(before == snapshot() and sha256(regular(path)) == pin and started <= now(), "复核期间输入发生变化")
    prefix = book.verified_prefix()
    return dict(target="isolated", externalReads=False, externalWrites=False, actionsAllowed=False,
                reviewCandidate=None, verifiedPrefix=prefix, total=52, firstBlock=prefix + 1, firstUnclosed=first,
                items=rows, exception=exception, readerSha256=before[2], ledgerSha256=book.ledger_sha,
                pairLedgerSha256=book.pair.ledger_sha, recoveryRegistered=bool(diagnosis))


def main(argv=None):
    parser = stable.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--index-sha256", required=True)
    parser.set_defaults(command="successor")
    try:
        args = stable.parse_args(parser, argv)
    except (stable.Invalid, VerificationError):
        print("隔离复核参数不符", file=sys.stderr)
        return 2
    try:
        result = _review(gate.directory(args.root.absolute()), args.index.absolute(), args.index_sha256)
    except chain.consume.ERRORS as error:
        print("隔离复核停止", type(error).__name__, file=sys.stderr)
        return 1
    print(stable.encoded(result).decode(), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
