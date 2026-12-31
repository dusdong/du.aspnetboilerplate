"""从已核材料选择余件。单写时先存意向，重启仅按原意向查证。"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import time
from uuid import uuid4

import publish_106_stable as stable
import release_scope_batch as batch
from release_contract import Blocked, encode
from release_publish import durable, exclusive, sync

SOURCE = "https://api.nuget.org/v3/index.json"
DONE = {"verified", "reuse"}
ACTIONS = ["inspect", "login", "dispatch", "push", "verify", "close"]


def require(condition, message):
    if not condition:
        raise Blocked(message)


def identity(item):
    # 版本由已验定稿给出，批次、文件名与内容均不能产生新占位。
    return [SOURCE, item["packageId"].lower(), item["version"], item["kind"]]


def candidate(audit):
    require(audit["materialsVerified"] and not audit["differences"], "冻结材料检查失败")
    items = audit["items"]
    require([i["referenceSequence"] for i in items] == [None, *range(1, 53)]
            and len({tuple(identity(i)) for i in items}) == 53, "实物位置缺失或目标重复")
    for n, item in enumerate(items):
        role = "reuse" if not n else "revision" if n in (13, 14) else "final"
        require(item["sourceRole"] == role and item["kind"] == ("symbols" if n and not n % 2 else "main"),
                "不允许替换来源或主符种类")
        if role == "revision":
            require(item["revisionKey"] == "otel-" + item["kind"] and item["sha256"] != item["parentSha256"],
                    "原观测件禁止发送")
    return items


def symbol_action(evidence):
    """独立修订只给出处置建议。本范围不派发修订符号。"""
    return {"verified": "reuse", "reuse": "reuse", "accepted": "verify-only",
            "confirmed-unused-no-inflight": "separate-approval"}.get(evidence, "investigate")


def request(audit, first, last, draft, expires, *, isolated, recover_login=None, root=None, review_run=None):
    items = candidate(audit)
    single = first == last == 12
    require(single or 15 <= first <= last <= 52, "只允许单独 12 或 15–52 内的明确范围")
    recovery = {}
    if recover_login is not None:
        require(single and not isolated and isinstance(recover_login, str)
                and recover_login.isascii() and recover_login.isdecimal() and not recover_login.startswith("0"),
                "只允许单独恢复第 12 件原登录号")
        recovery["recoverLogin"] = recover_login
    handoff = None
    if single:
        main, symbols = items[11:13]
        prior = main.get("prior", {})
        require(prior.get("state") == "verified" and prior.get("sha256") == main["sha256"]
                and prior.get("signedMainSha256") and prior.get("closureSha256")
                and (main["packageId"], main["version"]) == (symbols["packageId"], symbols["version"]),
                "缺少同版主包关闭交接")
        handoff = prior.copy()
    plan = dict(**recovery, isolated=isolated, source=SOURCE, workflowCommit=audit["sources"]["executionCommit"],
                manifestSha256=audit["manifestSha256"], revisionManifestSha256=audit["revisionManifestSha256"],
                draftId=draft, expires=expires, handoff=handoff, actions=ACTIONS.copy(), first=first, last=last,
                targets=[dict(key=identity(i), sha256=i["sha256"], prerequisites=i["prerequisites"].copy())
                         for i in items[first:last + 1]])

    if not single:
        plan.update(mode=batch.MODE, workflow=stable.login.WORKFLOW,
                    productionCommit=audit["sources"].get("productionCommit", stable.ISSUER_TAG[3]),
                    actions=["inspect", "dispatch", "permit", "exchange", "push", "verify"],
                    batchWaitSeconds=audit.get("batchWaitSeconds", 3600),
                    indexWaitSeconds=audit.get("indexWaitSeconds", 900))
        for n, target in enumerate(plan["targets"], first):
            target.update(sequence=n, bytes=items[n]["bytes"], fileName=Path(items[n]["path"]).name)
        if root is not None:
            plan.update(writeCandidates=[], recoveries={})
            observed = progress(items, root, isolated)
            unresolved = "unknown" in observed[15:]
            for n in range(first, last + 1):
                state = observed[n]
                if state in batch.RETRY:
                    _, link = current(root, items[n], isolated)
                    plan["recoveries"][str(n)] = dict(intent=link["intent"], status=state)
                if state in batch.RETRY | {"pending"}:
                    plan["writeCandidates"].append(n)
            if unresolved:
                plan["writeCandidates"].clear()
            if not plan["writeCandidates"]:
                plan["actions"] = ["inspect", "verify"]
    if review_run is not None:
        require(review_run == batch.REVIEW_RUN and not isolated and root is not None
                and (first, last) == (15, 52) and plan["actions"] == ["inspect", "verify"]
                and "unknown" in observed[15:] and set(observed[15:]) <= {"unknown", batch.RISK},
                "仅限原运行 15–52 全组未决或中断的风险裁决")
        for item in items[15:]:
            _, link = current(root, item, False)
            require(link and "batch" in link and sha256(encode(link["batch"])).hexdigest() == batch.REVIEW_GROUP,
                    "风险裁决须绑定原 38 件意向")
        plan["reviewRun"] = review_run
    return plan


def guard(approval, expected, root):
    require(approval == expected and not (root / "STOP").exists(), "范围未获核准、已变更或已停止")
    until = datetime.strptime(approval["expires"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    require(datetime.now(timezone.utc) < until, "核准已到期")


class BatchGuard:
    """默认执行阶段复核。轮询仅查实时许可、停止和期限，构建结果限本次执行。"""

    def __init__(self, poll, source=None, builds=None):
        self.poll, self.source = poll, source
        self.builds = {} if builds is None else builds

    def __call__(self):
        self.poll()
        if self.source is not None:
            self.source()
            self.poll()


def location(root, item):
    return root / sha256(encode(identity(item))).hexdigest()


def record(folder, phase, binding, data):
    path = folder / (phase + ".json")
    raw = encode(dict(binding=binding, result=data))
    if "batch" not in binding:
        durable(path, raw)
        return
    # 硬链接只发布已同步的完整原件，进程中断时临时文件不能冒充回执。
    temporary = folder / ("partial-" + uuid4().hex)
    durable(temporary, raw)
    os.link(temporary, path)
    temporary.unlink()
    sync(folder)


def registration(root, group):
    return root / ("registering-" + group["intent"] + ".json")


def registering(root, group):
    """只有派发前独有的完整标记才能证明通道尚未启动。"""
    marker = registration(root, group)
    if not marker.exists():
        return False
    require(not marker.is_symlink() and marker.read_bytes() == encode(group)
            and not (root / ("dispatching-" + group["intent"] + ".json")).exists(), "批次登记标记异常")
    return True


def attempt(root, item, isolated, observed=None):
    folder = location(root, item)
    if not folder.exists() and not folder.is_symlink():
        return folder, "pending", None
    previous = None
    while True:
        require(not folder.is_symlink(), "进度目录不允许链接")
        state, binding = read_attempt(folder, item, isolated)
        if binding and "batch" in binding:
            if registering(root, binding["batch"]):
                require(state == "unknown", "登记阶段不能已有运行结果")
                state = "not-started"
            elif observed is not None:
                observed.add((item["referenceSequence"], binding["batch"]["intent"]))
        if previous and binding:
            approval = binding.get("batch", binding)["approval"]
            require(approval["recoveries"].get(str(item["referenceSequence"])) == previous, "恢复意向错配")
        if state not in batch.RETRY:
            return folder, state, binding
        previous = dict(intent=binding["intent"], status=state)
        child = folder / "next"
        if not child.exists() and not child.is_symlink():
            return folder, state, binding
        folder = child


def current(root, item, isolated):
    return attempt(root, item, isolated)[1:]


def read_attempt(folder, item, isolated):
    phase, binding = "unknown", None
    for name, state, prior in (("intent", "unknown", None), ("accepted", "accepted", "unknown"),
                               ("verified", "verified-open", "accepted"), ("closed", "verified", "verified-open"),
                               ("reused", "reuse", None), ("outcome", None, "unknown")):
        path = folder / (name + ".json")
        require(not path.is_symlink(), "进度回执不允许链接")
        if not path.exists():
            continue
        entry = json.loads(path.read_bytes())
        link, result = entry["binding"], entry["result"]
        require(link["key"] == identity(item) and link["sha256"] == item["sha256"]
                and link["isolated"] is isolated, "同键异物或隔离来源不符")
        require((binding is None and prior is None) or (binding == link and phase == prior), "意向或回执不连续")
        if name == "outcome":
            require("batch" in link and result["status"] in batch.RETRY, "未证实未受理")
            state = result["status"]
        else:
            require(result["status"] == ("verified" if name == "reused" else name), "回执状态不符")
        if "batch" in link:
            group = link["batch"]
            if name == "intent":
                plan = group["approval"]
                n = item["referenceSequence"]
                require(plan["mode"] == batch.MODE and plan["isolated"] is isolated and n >= 15
                        and group["selectionSha256"] == batch.checksum(plan, group["positions"])
                        and link["intent"] == batch.item_intent(group["intent"], n)
                        and link["key"] == batch.receipt_key(group, n)["key"]
                        and link["sha256"] == batch.receipt_key(group, n)["sha256"], "批次意向不符")
            elif name in ("accepted", "outcome"):
                batch.validate_receipt(group, result)
                require(link["intent"] == result["intent"], "受理件错配")
            elif name == "verified":
                state = "verified"
            else:
                raise Blocked("批量意向不可套用单件关闭")
        phase, binding = state, link
    return phase, binding


def progress(items, root, isolated):
    states, runs, intended, observed = [], {}, set(), set()
    for marker in root.glob("dispatching-*.json"):
        require(not marker.is_symlink(), "派发标记不允许链接")
        group = json.loads(marker.read_bytes())
        require(marker.name == "dispatching-" + group["intent"] + ".json"
                and group["approval"]["isolated"] is isolated
                and group["selectionSha256"] == batch.checksum(group["approval"], group["positions"]),
                "派发标记异常")
        intended.update((n, group["intent"]) for n in group["positions"])
    for n, item in enumerate(items):
        if n == 12 or n >= 15:
            folder, state, link = attempt(root, item, isolated, observed)
            if link and "batch" in link and (n, link["batch"]["intent"]) in observed:
                intended.update((m, link["batch"]["intent"]) for m in link["batch"]["positions"])
            if state != "unknown" and link and "batch" in link and (n, link["batch"]["intent"]) in observed:
                phase = "outcome" if state in batch.RETRY else "accepted"
                run = json.loads((folder / (phase + ".json")).read_bytes())["result"]["runId"]
                require(runs.setdefault(link["batch"]["intent"], run) == run, "同批回执运行不唯一")
            states.append(state)
            continue
        prior = item.get("prior")
        if prior:
            require(prior["sha256"] == item["sha256"], "已有结果与本次实物不符")
        states.append(prior["state"] if prior else "unknown")
    for n, _ in intended - observed:
        states[n] = "unknown"
    if batch.RISK in states:
        _, link = current(root, items[states.index(batch.RISK)], isolated)
        marker = root / ("dispatching-" + link["batch"]["intent"] + ".json")
        require(marker.is_file() and sha256(marker.read_bytes()).hexdigest() == batch.REVIEW_GROUP,
                "风险裁决缺原派发标记")
    return states


def missing(item, items, states):
    available = {i["packageId"].lower(): i["version"] for i, state in zip(items, states)
                 if i["kind"] == "main" and state in DONE}
    return batch.missing(item, available)


def report(items, root, isolated):
    states = progress(items, root, isolated)
    rows = [dict(sequence=i["referenceSequence"], key=identity(i), sha256=i["sha256"], role=i["sourceRole"],
                 state=state, missing=missing(i, items, states)) for i, state in zip(items, states)]
    for row, item in zip(rows, items):
        if item.get("prior"):
            row.update(item["prior"])
        elif row["state"] in DONE | {"verified-open"} and not isolated:
            phase = "reused" if row["state"] == "reuse" else "verified"
            folder, _, _ = attempt(root, item, isolated)
            proof = json.loads((folder / (phase + ".json")).read_bytes())["result"]
            row["signedMainSha256"] = proof.get("main", {}).get("downloadSha256")
            if item["kind"] == "symbols":
                symbols = proof.get("symbols", {})
                row.update(archiveSha256=symbols.get("archiveSha256"), pdbSha256=symbols.get("pdbSha256"))
    groups = {state: [] for state in ("pending", "blocked", "accepted", "unknown", "verified",
                                    "reuse", "rejected", "not-started", "verified-open")}
    for row in rows[15:]:
        if row["state"] not in DONE | {"pending"}:
            item = items[row["sequence"]]
            folder, state, link = attempt(root, item, isolated)
            # 后续意向的结果只决定本次状态，不能代替原运行的风险告知。
            first = location(root, item)
            if state == batch.RISK or (folder != first and read_attempt(first, item, isolated)[0] == batch.RISK):
                row.update(originalStatus="unknown", reviewRun=batch.REVIEW_RUN)
            if link:
                row["intent"] = link["intent"]
                if "batch" in link:
                    row["batchIntent"] = link["batch"]["intent"]
                    if state != "unknown" and not registering(root, link["batch"]):
                        phase = "outcome" if state in batch.RETRY else "accepted"
                        row["runId"] = json.loads((folder / (phase + ".json")).read_bytes())["result"]["runId"]
        phase = "blocked" if row["state"] == "pending" and row["missing"] else row["state"]
        if phase == batch.RISK:
            groups.setdefault(phase, [])
        groups[phase].append(row["sequence"])
        row["nextAction"] = {"blocked": "wait-dependencies", "pending": "inspect", "unknown": "investigate",
                             "accepted": "verify-only", "verified-open": "legacy-close",
                             "not-started": "review-resume", "rejected": "new-approval",
                             batch.RISK: "new-approval"}.get(phase, "reuse")
    remaining = [row for row in rows[15:] if row["state"] not in DONE]
    pending = [n for n in range(1, 15) if states[n] not in DONE]
    ordinary = [rows[12], *remaining] if 12 in pending else remaining
    upcoming = next((r for r in ordinary if r["state"] == "unknown"),
                    next((r for r in ordinary if r["state"] != "pending"), next(iter(ordinary), None)))
    return dict(isolated=isolated, releaseReady=False, items=rows, remaining=len(remaining), ordinary=groups,
                remainingAll=len(remaining) + len(pending), ordinaryPending=len(ordinary),
                next=upcoming,
                ordinaryRange=[15, 52], legacyPending=pending, revisionSymbols=symbol_action(states[14]))


def wait(seconds, stats, field, check):
    while seconds > 0:
        check()
        before = time.monotonic()
        interval = min(30, seconds)
        time.sleep(interval)
        stats[field] += time.monotonic() - before
        seconds -= interval
    check()


def verify_accepted(folder, item, channel, check, stats, budget):
    # 每次获准续验有独立截止时刻，旧观察目录只留证，不消耗新许可。
    deadline = time.monotonic() + budget
    delay = 10
    while True:
        check()
        require(time.monotonic() < deadline, "已受理，索引等待超时，仅可续验")
        stats["verificationAttempts"] += 1
        proof = channel.verify(item, folder / ("verify-" + uuid4().hex))
        if proof["status"] == "verified":
            return proof
        require(proof["status"] in ("pending", "absent")
                and proof.get("reason") in (None, "public-index", "restore-index"), "签后实物校验失败")
        wait(min(delay, deadline - time.monotonic()), stats, "indexWaitSeconds", check)
        delay = min(delay * 2, 60)


def advance(root, item, channel, approval, check, stats, budget):
    folder = location(root, item)
    state, binding = current(root, item, approval["isolated"])
    if state in DONE:
        return
    recovery = None
    if approval.get("recoverLogin"):
        require(state == "unknown" and binding is not None, "仅登录中断才可显式恢复")
        prior = binding["approval"]
        require(prior["workflowCommit"] != approval["workflowCommit"] and prior | dict(
            recoverLogin=approval["recoverLogin"], workflowCommit=approval["workflowCommit"],
            expires=approval["expires"]) == approval, "恢复必须沿用原目标及交接，只能换执行提交和期限")
        recovery = channel.login_interruption(item, binding["intent"], folder, prior, approval)
        check()
    if state == "pending" or recovery is not None:
        proof = channel.verify(item, root / ("inspect-" + uuid4().hex))
        require(proof["status"] in ("verified", "absent"), "占用或公开实物未核清")
        if recovery is not None:
            require(proof["status"] == "absent", "恢复前公开状态变化，停止查证")
        if proof["status"] == "absent":
            check()
            channel.preflight(item, root / ("prepare-" + uuid4().hex))
        check()
        if recovery is None:
            binding = dict(key=identity(item), sha256=item["sha256"], intent=uuid4().hex,
                           approval=approval, isolated=approval["isolated"])
            folder.mkdir()
            sync(root)
            if proof["status"] == "verified":
                record(folder, "reused", binding, proof)
                return
            record(folder, "intent", binding, {"status": "intent"})
        check()
        stats["dispatchAttempts"] += 1
        options = {} if recovery is None else {"recovery": recovery}
        receipt = channel.send(item, binding["intent"], folder, check, **options)
    elif state == "unknown":
        require(binding, "意向落盘不明，须查证原目录")
        receipt = channel.inspect(item, binding["intent"], folder)
    if state in ("pending", "unknown"):
        require(receipt["status"] == "accepted" and receipt.get("runId"), "未能确证受理，停止派发")
        check()
        record(folder, "accepted", binding, receipt)
        state = "accepted"
    if state == "accepted":
        proof = verify_accepted(folder, item, channel, check, stats, budget)
        check()
        record(folder, "verified", binding, proof)
    check()
    receipt = json.loads((folder / "accepted.json").read_bytes())["result"]
    # 两次签发取较晚到期。等待期间只看撤销和时限，到时仍要求通道核实关闭。
    until = receipt.get("credentialUntil")
    while not channel.closed(item, binding["intent"], folder):
        seconds = (datetime.fromisoformat(until) - datetime.now(timezone.utc)).total_seconds() if until else 0
        wait(seconds if seconds > 0 else 30, stats, "expiryWaitSeconds", check)
    check()
    record(folder, "closed", binding, {"status": "closed"})


def prepare(items, states, root, channel, plan, check, stats):
    """先核占用，再扣除复用。只将依赖可在本批满足的件列入写集合。"""
    isolated = plan["isolated"]
    positions = range(plan["first"], plan["last"] + 1)
    selected = [n for n in positions if states[n] in batch.RETRY | {"pending"}]
    if not selected:
        return None
    require("dispatch" in plan["actions"] and (isolated or "writeCandidates" in plan),
            "正式批量须按当前进度核准明确写集合")
    require(all(states[n] == "pending" or str(n) in plan.get("recoveries", {}) for n in selected),
            "上次未受理或未尝试，须另批恢复")
    # 这里只推导可能满足的前置，已受理主包不必等完整消费。实际放行另核签后字节。
    possible = ["verified" if state == "accepted" and i in positions else state
                for i, state in enumerate(states)]
    pending = []
    for n in selected:
        if not missing(items[n], items, possible):
            possible[n] = "verified"
            pending.append(n)
    if not pending and any(states[n] == "accepted" for n in positions):
        return None
    require(pending, "范围内仍缺可用前置")
    require(set(pending) <= set(plan.get("writeCandidates", pending)), "待发集合超出本次核准")
    check()
    evidence = channel.prepare_batch([items[n] for n in pending], root / ("prepare-" + uuid4().hex), check)
    require(evidence.keys() == set(pending) and all(v["status"] in ("absent", "verified")
                                                  for v in evidence.values()), "占用或公开实物未核清")
    writes = [n for n in pending if evidence[n]["status"] == "absent"]
    group = None
    if writes:
        group = dict(intent=uuid4().hex, positions=writes, selectionSha256=batch.checksum(plan, writes),
                     approval=plan, deadline=stats["batchDeadline"])
        check()
        durable(registration(root, group), encode(group))
    for n in pending:
        check()
        item = items[n]
        folder, state, _ = attempt(root, item, isolated)
        require(state == states[n], "登记期间进度已变化")
        if state in batch.RETRY:
            folder = folder / "next"
        staging = root / ("staging-" + uuid4().hex)
        staging.mkdir(mode=0o700)
        link = dict(key=identity(item), sha256=item["sha256"], isolated=isolated)
        if n in writes:
            link.update(intent=batch.item_intent(group["intent"], n), batch=group)
            record(staging, "intent", link, dict(status="intent"))
        else:
            link.update(intent=uuid4().hex, approval=plan)
            record(staging, "reused", link, evidence[n])
            stats["reused"] += 1
        staging.rename(folder)
        sync(folder.parent)
    return group


def utc_time(value):
    """计量缺失不改变已经核实的上传结果。"""
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        return None
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.tzinfo == timezone.utc else None
    except ValueError:
        return None


def accepted_interval(stats, completed, count):
    """只计单次正常派发，按首次回读的逐件事件计时，不计后续公开核验。"""
    if (stats["confirmedAt"] is None or stats["resumed"] or stats["dispatches"] != 1
            or stats["uploadAttempts"] != count or stats["targetRequests"] != count or len(completed) != count):
        return
    start = previous = utc_time(stats["confirmedAt"])
    for value in completed:
        stamp = utc_time(value)
        if stamp is None or stamp < previous:
            return
        previous = stamp
    stats["lastAcceptedAt"] = completed[-1]
    stats["confirmationToAcceptanceSeconds"] = round((previous - start).total_seconds(), 3)


def transfer(group, items, root, channel, check, stats, start, *, inspect, review_run=None):
    """同一运行逐件落盘。缺事件不能据此推定未发送。"""
    isolated = group["approval"]["isolated"]
    folders, runs, completed = {}, set(), []
    require(registering(root, group) is not inspect, "不能复用已进入派发阶段的意向")
    for n in group["positions"]:
        folder, state, link = attempt(root, items[n], isolated)
        require(link and link.get("batch") == group, "同批意向缺失或错配，停止查证")
        folders[n] = folder, link
        if inspect and state != "unknown":
            phase = "outcome" if state in batch.RETRY else "accepted"
            runs.add(json.loads((folder / (phase + ".json")).read_bytes())["result"]["runId"])
    require(len(runs) <= 1, "同批回执运行不唯一")
    work = folders[group["positions"][0]][0] / "hosted"

    def accept(receipt):
        batch.validate_receipt(group, receipt)
        runs.add(receipt["runId"])
        require(len(runs) == 1, "同批回执运行不唯一")
        folder, link = folders[receipt["sequence"]]
        phase = "accepted" if receipt["status"] == "accepted" else "outcome"
        path = folder / (phase + ".json")
        require(not (folder / ("outcome.json" if phase == "accepted" else "accepted.json")).exists(),
                "原受理结果矛盾")
        if path.exists():
            require(json.loads(path.read_bytes())["result"] == receipt, "原回执发生变化")
            return
        record(folder, phase, link, receipt)
        if phase == "accepted":
            stats["acceptedReceipts"] += 1
            completed.append(receipt.get("completedAt"))
            start(receipt["sequence"], folder, link)

    check()
    if review_run is not None:
        require(inspect, "风险裁决不能派发")
        channel.inspect_batch(group, work, check, accept, review_run=review_run)
    elif inspect:
        channel.inspect_batch(group, work, check, accept)
    else:
        prepare_dispatch = getattr(channel, "prepare_dispatch", None)
        if prepare_dispatch is not None:
            prepare_dispatch(group, work, check)
            check()
        # 在所有只读准备及最终核权后撤下未启动证明。改名后即使没有远端回执也只能查证。
        registration(root, group).rename(root / ("dispatching-" + group["intent"] + ".json"))
        sync(root)
        stats["dispatchAttempts"] += 1
        # 异常中断时无确证的计数留空，由通道按实际调用和回读证据补齐。
        stats.update(dict.fromkeys(batch.METRICS))
        channel.send_batch(group, work, check, accept, stats)
        accepted_interval(stats, completed, len(group["positions"]))


def check_item(channel, item, folder, link, guard):
    guard()
    proof = channel.verify_batch(item, folder / "checks", guard)
    if proof["status"] == "verified":
        guard()
        record(folder, "verified", link, proof)
        return None
    require(proof["status"] in ("pending", "absent") and proof.get("reason") in
            ("public-index", "restore-index", "pdb-index", "source-unavailable", "source-timeout"),
            "签后实物校验失败")
    return proof["reason"]


def follow(items, root, channel, plan, check, stats, deadline, unknown):
    """回读受理即启动独立查验。已有成功逐件落盘，各轮只补缺项。"""
    selected = range(plan["first"], plan["last"] + 1)
    isolated = plan["isolated"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        checks = {}

        def start(n, folder, link):
            stats["verificationAttempts"] += 1
            checks[n] = pool.submit(check_item, channel, items[n], folder, link, check)

        def poll_send():
            check.poll()
            for future in checks.values():
                if future.done():
                    future.result()

        guard_send = BatchGuard(poll_send, check.source, check.builds)

        for n in selected:
            folder, state, link = attempt(root, items[n], isolated)
            if state == "accepted":
                start(n, folder, link)
        if unknown:
            for group in unknown.values():
                transfer(group, items, root, channel, check, stats, start, inspect=True,
                         review_run=plan.get("reviewRun"))
        else:
            states = progress(items, root, isolated)
            group = prepare(items, states, root, channel, plan, guard_send, stats)
            if group:
                transfer(group, items, root, channel, guard_send, stats, start, inspect=False)
        delay = 10
        while checks:
            limit = min(deadline, time.monotonic() + plan["indexWaitSeconds"])
            stats["verificationRounds"] += 1
            while checks:
                waiting = {}
                for n, future in checks.items():
                    reason = future.result()
                    if reason:
                        waiting[str(n)] = reason
                stats["waiting"] = waiting
                checks.clear()
                if not waiting:
                    return
                wait(min(delay, limit - time.monotonic()), stats, "indexWaitSeconds", check.poll)
                delay = min(delay * 2, 60)
                for key in waiting:
                    n = int(key)
                    folder, state, link = attempt(root, items[n], isolated)
                    require(state == "accepted", "待验进度已变化")
                    start(n, folder, link)
                if time.monotonic() >= limit:
                    break


def run_batch(items, states, root, channel, plan, guard_scope, stats):
    isolated = plan["isolated"]
    selected = range(plan["first"], plan["last"] + 1)
    require(states[12] in DONE | {"pending"}, "先按原意向查证，禁止跳项")
    stats.update(dict.fromkeys(batch.METRICS, 0))
    stats.update(acceptedReceipts=0, verificationRounds=0, reused=sum(states[n] in DONE for n in selected), waiting={})
    unknown, renewed = {}, []
    until = datetime.fromisoformat(plan["expires"]).timestamp()
    now = datetime.now(timezone.utc).timestamp()
    require(plan["batchWaitSeconds"] > 0 and plan["indexWaitSeconds"] > 0, "批次预算无效")
    until = min(until, now + plan["batchWaitSeconds"])
    for n in stats["resumed"]:
        if states[n] in batch.RETRY:
            continue
        folder, actual, link = attempt(root, items[n], isolated)
        require(link and actual == states[n], "意向落盘不明，须查证原目录")
        if "batch" not in link:
            require(n in selected and len(stats["resumed"]) == 1, "先按旧意向查证，禁止跳项")
            advance(root, items[n], channel, plan, guard_scope, stats, plan["indexWaitSeconds"])
            require(all(m == n or states[m] in DONE for m in selected), "旧意向已核，其他目标另批")
            return
        group = link["batch"]
        if states[n] == "unknown":
            require(n in selected and all(m in selected for m in group["positions"]), "须按原范围查证，禁止跳项")
            unknown[group["intent"]] = group
        if n in selected:
            if group["approval"]["expires"] == plan["expires"]:
                until = min(until, group["deadline"])
            else:
                # 新许可可以另给读取预算。同一许可反复重启不能重置截止时间。
                path = folder / ("budget-" + sha256(plan["expires"].encode()).hexdigest() + ".json")
                if path.exists():
                    until = min(until, json.loads(path.read_bytes())["deadline"])
                else:
                    renewed.append(path)
    for path in renewed:
        guard_scope()
        durable(path, encode(dict(deadline=until, expires=plan["expires"])))
    deadline = time.monotonic() + (until - now)
    stats["batchDeadline"] = until

    def poll():
        guard_scope.poll()
        require(time.monotonic() < deadline, "已达批次总预算，仅可另批续查")

    check = BatchGuard(poll, guard_scope.source)
    if all(states[n] in DONE for n in selected):
        return
    require(all(callable(getattr(channel, method, None)) for method in
                ("prepare_batch", "send_batch", "inspect_batch", "verify_batch")), "批量通道未接通，禁止单件回退")
    follow(items, root, channel, plan, check, stats, deadline, unknown)
    remaining = progress(items, root, isolated)
    if "reviewRun" in plan:
        require(all(remaining[n] == batch.RISK for n in selected), "首次运行风险裁决尚未核齐")
        return
    require(all(remaining[n] != "unknown" for n in selected), "受理证据不全，须查原运行")
    require(all(remaining[n] in DONE for n in selected), "仍有未完成件，请按报告另批恢复或补齐前置")


def execute(audit, root, channel, expected, approval, check_source, *, confirmation_seconds=None, confirmed_at=None):
    items = candidate(audit)
    first, last, isolated = expected["first"], expected["last"], expected["isolated"]
    require(isolated == isinstance(channel, Rehearsal), "通道与批准不符")

    def check():
        guard(approval, expected, root)
        check_source()

    check()
    started = time.monotonic()
    count = int(confirmation_seconds is not None)
    stats = dict(dispatchAttempts=0, verificationAttempts=0, indexWaitSeconds=0, expiryWaitSeconds=0,
                 confirmationSeconds=confirmation_seconds, confirmedAt=None, lastAcceptedAt=None,
                 confirmationToAcceptanceSeconds=None,
                 scopeConfirmations=count, resumed=[], operatorSeconds=None,
                 interactions=count, decisions=count,
                 manualSteps=None, temporaryScripts=None, executorChanges=None, releaseSeconds=None)
    if not isolated and first != 12 and utc_time(confirmed_at) is not None:
        stats["confirmedAt"] = confirmed_at
    with exclusive(root):
        require(expected == request(audit, first, last, expected["draftId"], expected["expires"], isolated=isolated,
                                    recover_login=expected.get("recoverLogin"),
                                    review_run=expected.get("reviewRun"),
                                    root=root if "writeCandidates" in expected else None), "执行材料与范围不符")
        output = root / ("result-" + uuid4().hex + ".json")
        result = dict(completed=False, cost=stats, scope=expected)
        try:
            states = progress(items, root, isolated)
            outstanding = [n for n in [12, *range(15, 53)] if states[n] not in DONE | {"pending"}]
            stats["resumed"] = outstanding
            if first == 12:
                require(all(n == first for n in outstanding), "先按原意向查证，禁止跳项")
                require(not missing(items[first], items, states), "仍缺已验前置")
                advance(root, items[first], channel, approval, check, stats, audit.get("indexWaitSeconds", 900))
            else:
                batch_guard = BatchGuard(lambda: guard(approval, expected, root), check_source)
                run_batch(items, states, root, channel, approval, batch_guard, stats)
            if "reviewRun" in expected:
                result["reviewRecorded"] = True
            else:
                result["completed"] = True
        except (Exception, KeyboardInterrupt) as error:
            stats["confirmationToAcceptanceSeconds"] = None
            result["stopped"] = str(error) if isinstance(error, Blocked) else type(error).__name__
            raise
        finally:
            stats["indexWaitSeconds"] = round(stats["indexWaitSeconds"], 3)
            stats["elapsedSeconds"] = round(time.monotonic() - started, 3)
            stats["expiryWaitSeconds"] = round(stats["expiryWaitSeconds"], 3)
            result.update(report(items, root, isolated))
            durable(output, encode(result))
    return result


class Rehearsal:
    """本地替身只演练同一执行顺序。不会加载托管凭据或发起网络请求。"""

    def __init__(self, root):
        self.root = root

    def prepare_batch(self, items, work, check):
        self.pending = items
        result = {}
        for item in items:
            check()
            result[item["referenceSequence"]] = self.verify(item, work)
            if result[item["referenceSequence"]]["status"] == "absent":
                self.preflight(item, work)
        return result

    def send_batch(self, group, work, check, accept, stats):
        check()
        stats.update(dispatches=1, permits=1, exchanges=0, uploadAttempts=0, targetRequests=0)
        pending = [i for i in self.pending if i["referenceSequence"] in group["positions"]]
        allocated = {item["packageId"].lower() for item in pending if item["kind"] == "main"}
        public = {name.lower(): version[1:-1] for i in pending for name, version in i["prerequisites"].items()
                  if name.lower() not in allocated}
        while pending:
            check()
            item = batch.ready(pending, public)
            require(item, "仍缺主包前置")
            if not stats["exchanges"]:
                stats["exchanges"] += 1
            stats["uploadAttempts"] += 1
            stats["targetRequests"] += 1
            receipt = batch.receipt_key(group, item["referenceSequence"])
            accept(receipt | dict(status="accepted", runId="isolated-" + group["intent"]))
            pending.remove(item)
            if item["kind"] == "main":
                public[item["packageId"].lower()] = item["version"]

    def inspect_batch(self, group, work, check, accept):
        raise Blocked("模拟响应不明，停止派发")

    def verify_batch(self, item, work, check):
        check()
        return dict(status="verified", isolated=True)

    def verify(self, item, work):
        accepted = (location(self.root, item) / "accepted.json").exists()
        return {"status": "verified" if accepted else "absent", "isolated": True}

    def preflight(self, item, work):
        pass

    def send(self, item, intent, work, guard):
        guard()
        return {"status": "accepted", "runId": "isolated-" + intent}

    def inspect(self, item, intent, work):
        raise Blocked("模拟响应不明，停止派发")

    def closed(self, item, intent, work):
        return True


def notes(items, complete):
    _, tag, _, commit = stable.ISSUER_TAG
    text = ["# Du.AspNetBoilerplate 10.6.0" + ("" if complete else "（未发布草稿，公开核验未齐）"), "",
            "## 安装与兼容性", "",
            "在 .NET 10 项目中仅使用 nuget.org，按需选择下表中的精确版本。最小安装示例为"
            " `dotnet add package Du.Abp --version '[10.6.0]'`。在空缓存还原，核锁文件并以 `--locked-mode` 复验。",
            "十一款框架包仅面向 `net10.0`，保留 Abp 命名空间和程序集名。两款映射包的 net8.0 资产不扩大框架支持范围。",
            "观测修订依赖 OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1，请核对预发布依赖政策、许可和插桩输出。",
            "", f"[安装与升级实测指南（发布前快照）](https://github.com/{stable.oidc.REPO}/blob/"
            "a1219678d4e918ada243eeb725522484e92544f2/docs/maintenance/106-stable-guide.md#最小安装复核)",
            "", "## 升级与回退", "",
            "- 从 v10.5.4 升级时，先迁移宿主、迁移器及引用链到 .NET 10，再对齐框架和映射版本。",
            "- 从 10.6.0-preview.2 组合升级时，保留 Du.AutoMapper 14.0.2，替换集合和组件的预览引用，移除本地源并重建依赖锁。",
            "- 两路均先备份旧应用、迁移器、锁、配置和数据。先在隔离库验证迁移、租户、权限、登录及恢复。"
            "回退时停止写入，恢复同一时点的数据及整套旧组合，核实请求与数据一致后再恢复写入。禁止仅降包连接已迁移库。",
            "- 两路 SQL Server 演练中，升级前后的迁移历史均未变化。中断发生在等待读取迁移历史时，"
            "未覆盖部分 DDL 已执行的恢复。回退到旧备份会丢失备份后的写入，请先保留升级后备份和增量，按业务需要补偿。",
            "", "## 精确版本", "",
            f"[附注标签 {tag} 的目标提交](https://github.com/{stable.oidc.REPO}/commit/{commit})。"
            "链接仅定位包版本，支持范围以实际验证的系统和数据提供程序为限。",
            "", "| 包 | 版本 |", "| --- | --- |"]
    for item in items:
        if item["kind"] == "main":
            name, version = item["packageId"], item["version"]
            text.append(f"| [{name}](https://www.nuget.org/packages/{name}/{version}) | {version} |")
    return "\n".join(text) + "\n"


def draft(audit):
    """输出白名单字段。签前校验与签后公开回执必须分开。"""
    items = candidate(audit)
    checks = [item["sha256"] + "  " + Path(item["path"]).name for item in items]
    return {"draft": True, "releaseReady": False, "attachments": [],
            "notes": notes(items, False), "candidateChecksums": "\n".join(checks) + "\n"}
