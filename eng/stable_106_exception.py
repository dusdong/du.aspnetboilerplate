"""仅供受信调用方离线复核第 9 件历史决定，不接入发行或后件准入。"""

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

from existing_106_proof import digest, exact, json_bytes, now, read, regular, same, text, utc
import stable_106_acceptance as gate
from verify import require, sha256


RULE = "106-item9-policy-v1"
SCOPE = "stable-106-publishing"
POLICY = "https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing"


def _decisions(approval, approval_sha256, rule, close, evidence):
    # 两项自然语言答复由独立核准者判读。只信其登记的整份肯定答复摘要，禁止现场自签。
    decision = json_bytes(read(approval, approval_sha256))
    exact(decision, "schemaVersion actionsAllowed source recordedAt roles conditions ruleDecision closeDecision "
                    "ruleSha256 closeSha256 evidenceSha256")
    same(decision["schemaVersion"], 1, "核准记录版本不符")
    require(decision["actionsAllowed"] is False, "历史决定不得授予操作")
    for field in ("source", "conditions", "ruleDecision", "closeDecision"):
        text(decision[field])
    policy = json_bytes(read(rule, decision["ruleSha256"]))
    closing = json_bytes(read(close, decision["closeSha256"]))
    pin = decision["evidenceSha256"]
    same(policy, dict(id=RULE, evidenceSha256=pin, roles=list(gate.ROLES),
                      reason=text(policy["reason"]), scope=text(policy["scope"])), "规则或两次运行未获核准")
    same(closing, dict(actionsAllowed=False, evidenceSha256=pin, ruleSha256=decision["ruleSha256"],
                       decision=text(closing["decision"])), "关闭底稿与规则或证据不符")
    return decision, json_bytes(read(evidence, pin))


def _history(book):
    # 连空锁文件也属于原清单。遍历错误向上传递，拒绝链接和额外文件。
    root = book.work.parent
    files, stamps = {}, {}
    pending = [gate.directory(root / name) for name in ("ledger", gate.stable.PAIR_ROOT)]
    while pending:
        folder = pending.pop()
        stamps[folder] = _stamp(folder)
        for path in folder.iterdir():
            if path.is_dir():
                pending.append(gate.directory(path))
            else:
                stamps[path] = _stamp(path)
                files[path.relative_to(root).as_posix()] = sha256(regular(path))
    return files, stamps


def _scope(book, report, post, observed):
    binding = report["binding"]
    labels = book.expected_labels()
    exact(post, "assets labelsSha256 marked observedAt queue remaining runId soleChange")
    require(post["soleChange"] == binding["fileName"] and post["runId"] == binding["runId"]
            and post["assets"] == len(labels) == 52 and post["marked"] == sum(map(bool, labels.values())) == 7
            and post["labelsSha256"] == digest(gate.stable.encoded(labels)), "范围或附件放行标记冲突")
    queues = post["queue"]["queues"]
    require(queues and queues.keys() == post["remaining"]["workflows"].keys()
            and all(type(q["unfinished"]) is int and q["unfinished"] == 0 for q in queues.values()),
            "队列存在未决或范围不符")
    same(report["upload"]["requests"], [dict(phase="package-push", status=201)], "原请求范围不符")
    require(utc(report["upload"]["credential"]["uploadCompletedAt"]) <= utc(post["queue"]["queuesCheckedAt"])
            <= utc(post["observedAt"]) <= observed, "操作后范围观察时点不符")


def _roles(report, observed):
    facts, result = {}, {}
    previous = None
    for role in gate.ROLES:
        run = report[role]
        credential = run["credential"]
        start = utc(credential["exchangeStartedAt"])
        end = utc(credential["exchangeCompletedAt"])
        bound = end + timedelta(hours=1)
        finish = utc(credential["uploadCompletedAt"]) if role == "upload" else end
        require((previous is None or previous <= start) and start <= end <= finish < bound < observed,
                "交换、上传或政策上界时序不符")
        previous = finish
        require(credential["expiresAt"] is None and credential["lifetime"] == "unknown", "另有期限证据须重核")
        same(credential["policyUpperBound"], dict(source=POLICY, seconds=3600, measured=False,
                                                  latestExpiry=bound.isoformat()), "政策上界冲突")
        facts[role] = dict(run=run["runId"], job=run["jobId"], attempt=1, credential=credential, observation=None)
        result[role] = dict(runId=run["runId"], jobId=run["jobId"], latestExpiry=bound.isoformat(),
                            disposition="missing", evidence="C", acceptedByException=True)
    require(facts["login"]["job"] != facts["upload"]["job"], "作业复用")
    return facts, result


def _stamp(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mtime_ns, info.st_size


def _snapshot(book, paths, markers):
    # 同名换件或写回原字节也可能改变文件身份或目录时间。缺件、空锁和停用标记都参与比较。
    files, stamps = _history(book)
    for path in paths:
        stamps[path] = _stamp(path)
    # 独立复读本层直接使用的原件。调用方另核实际加载来源及传递依赖。
    originals = {path: sha256(regular(path)) for path in paths if path.is_file() and not path.is_symlink()}
    return SimpleNamespace(files=files, stamps=stamps, originals=originals, conflicts=[_stamp(path) for path in markers],
                           tool=sha256(regular(Path(__file__))), reader=gate.reader_sha())


def review(book, args, *, batch, approval_sha256, approval, rule, close, evidence, summary, audit, post_scope):
    """旧调用只返回独立结论，未核准仍抛错。"""
    _, result = _review(book, args, batch, approval_sha256, approval, rule, close, evidence, summary, audit,
                        post_scope, joint=False)
    return result


def review_joint(book, args, *, batch, approval_sha256, approval, rule, close, evidence, summary, audit, post_scope):
    """受信调用方须另核工具来源和原件快照。返回普通验收、独立决定。读中漂移时两者均不可用。"""
    return _review(book, args, batch, approval_sha256, approval, rule, close, evidence, summary, audit,
                   post_scope, joint=True)


def _unchecked(reason):
    return dict(status="unchecked", reason=reason, actionsAllowed=False, reviewCandidate=None, pausedSequence=10)


def _review(book, args, batch, approval_sha256, approval, rule, close, evidence, summary, audit, post_scope, *, joint):
    started = now()
    require(book.release.identity["scope"] == SCOPE and book.release.batch.tag == "v10.6.0"
            and len(book.records) == book.verified_prefix() == 9, "仅限原批第 9 件")
    entry = json_bytes(read(args.acceptance, args.acceptance_sha256))["items"]["9"]
    root = gate.directory(args.evidence_root.absolute())
    main = gate.directory(gate.relative(root, entry["report"]))
    receipt = gate.directory(gate.relative(root, entry["consumption"]))
    record = gate.relative(root, entry["missingDisposition"]["reference"])
    markers = (approval.parent / "revoked", approval.parent / "conflict", main / "close.json",
               main / "login-observation.txt", main / "upload-observation.txt")
    paths = (approval.parent, main, args.acceptance, main / "report.json", main / "approval.json",
             receipt / "receipt.json", record, approval, rule, close, evidence, summary, audit, post_scope)
    before = _snapshot(book, paths, markers)
    current = gate.review(book, args)
    try:
        require(not any(before.conflicts), "历史决定已停用或出现新依据，须独立重核")
        decision, proof = _decisions(approval, approval_sha256, rule, close, evidence)
        observed, recorded = utc(proof["observedAt"]), utc(decision["recordedAt"])
        require(observed <= recorded <= started, "复核或核准时点不可信")
        same(before.files, json_bytes(read(audit, proof["auditSha256"])), "两账历史清单不符")
        post = json_bytes(read(post_scope, proof["postScopeSha256"]))
        accepted = _check(book, args, batch, current, entry, main, record, decision, proof, post, observed)
        saved = read(summary, proof["summarySha256"])
    except gate.consume.ERRORS as error:
        if not joint:
            raise
        # 只隔离例外材料的初始缺失或不符，禁止向上游暴露原件名及正文。
        result = _unchecked("历史决定或依据未通过复核：" + type(error).__name__)
    else:
        old = _replay(book, entry, main, receipt)
        require(not old["complete"] and old["firstFailure"] is None
                and old["consumption"] == current["items"]["9"]["consumption"], "同次复核结果冲突")
        if saved != gate.stable.encoded(old):
            require(joint, "旧汇总字节不符")
            result = _unchecked("旧汇总字节不符")
        else:
            result = _closed(proof, accepted, approval_sha256, decision, old)
    require(before == _snapshot(book, paths, markers) and current["readerSha256"] == before.reader,
            "复核期间工具或原件变化")
    require(now() >= started, "复核时钟回退")
    return current, result


def _check(book, args, batch, current, entry, main, record_path, decision, proof, post, observed):
    item = current["items"]["9"]
    require(not current["failed"] and not current["complete"] and current["reviewCandidate"] is None
            and current["firstBlock"]["reason"] == "NO_RECORD" and item["accepted"] is True
            and item["missing"] == ["login.disposition", "upload.disposition", "close"],
            "不符合第 9 件历史缺证条件")
    row = book.records[8]
    binding = row["binding"]
    report = json_bytes(read(main / "report.json", entry["reportSha256"]))
    original = json_bytes(read(main / "approval.json", row["approvalSha256"]))
    same(original, book.release.historical_approval(binding), "原审批与原账错绑")
    missing = entry["missingDisposition"]
    record = read(record_path, missing["sha256"]).decode()
    require(all(value in record for value in (binding["intent"], row["approvalSha256"], book.ledger_sha)),
            "原授权或历史定位不符")
    _scope(book, report, post, observed)
    roles, accepted = _roles(report, observed)
    same(decision["roles"], {k: v["run"] for k, v in roles.items()}, "未分别核准两次原运行")
    same(proof, dict(batch=text(batch), sequence=9, archive=binding["fileName"], intent=binding["intent"],
                     releaseWorkflowCommit=binding["workflowCommit"], uploadSha256=binding["uploadSha256"],
                     signedSha256=item["consumption"]["archives"][item["packageId"]],
                     ledgerSha256=book.ledger_sha, pairLedgerSha256=book.pair.ledger_sha,
                     approvalSha256=row["approvalSha256"], reportSha256=entry["reportSha256"],
                     receiptSha256=entry["consumptionSha256"], summarySha256=proof["summarySha256"],
                     indexSha256=args.acceptance_sha256, recordSha256=missing["sha256"],
                     auditSha256=proof["auditSha256"], postScopeSha256=proof["postScopeSha256"],
                     observedAt=proof["observedAt"], roles=roles), "例外与第 9 件原件或交换依据错绑")
    return accepted


def _replay(book, entry, main, receipt):
    # 复读原始报告与签后消费，逐字节比对旧汇总，禁止将独立结论写回。
    options = SimpleNamespace(command="summary", sequence=9, main=main, main_sha256=entry["reportSha256"],
                              main_close=None, receipt=receipt, receipt_sha256=entry["consumptionSha256"])
    old = gate.consume.summary(options, book)
    old.update(ledgerSha256=book.ledger_sha, pairLedgerSha256=book.pair.ledger_sha)
    return old


def _closed(proof, accepted, approval_sha256, decision, old):
    return dict(status="closed-by-exception", sequence=9, intent=proof["intent"], roles=accepted,
                approvalSha256=approval_sha256, ruleSha256=decision["ruleSha256"], closeSha256=decision["closeSha256"],
                evidenceSha256=decision["evidenceSha256"], recordedAt=decision["recordedAt"],
                observedAt=proof["observedAt"], actionsAllowed=False, reviewCandidate=None, pausedSequence=10,
                complete=old["complete"], effort=old["effort"], close=dict(status=old["items"]["9"]["close"]["status"]))
