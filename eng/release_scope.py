"""从已核材料选择余件。单写时先存意向，重启仅按原意向查证。"""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
from uuid import uuid4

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
    return {"verified": "reuse", "accepted": "verify-only",
            "confirmed-unused-no-inflight": "separate-approval"}.get(evidence, "investigate")


def request(audit, first, last, draft, expires, *, isolated):
    items = candidate(audit)
    require(15 <= first <= last <= 52, "余件只允许 15–52 内的明确范围")
    return dict(isolated=isolated, source=SOURCE, workflowCommit=audit["sources"]["executionCommit"],
                manifestSha256=audit["manifestSha256"], revisionManifestSha256=audit["revisionManifestSha256"],
                draftId=draft, expires=expires, actions=ACTIONS.copy(), first=first, last=last,
                targets=[dict(key=identity(i), sha256=i["sha256"], prerequisites=i["prerequisites"])
                         for i in items[first:last + 1]])


def guard(approval, expected, root):
    require(approval == expected and not (root / "STOP").exists(), "范围未获核准、已变更或已停止")
    until = datetime.strptime(approval["expires"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    require(datetime.now(timezone.utc) < until, "核准已到期")


def location(root, item):
    return root / sha256(encode(identity(item))).hexdigest()


def record(folder, phase, binding, data):
    durable(folder / (phase + ".json"), encode(dict(binding=binding, result=data)))


def current(root, item, isolated):
    folder = location(root, item)
    require(not folder.is_symlink(), "进度目录不允许链接")
    if not folder.exists():
        return "pending", None
    phase, binding = "unknown", None
    for name, state, prior in (("intent", "unknown", None), ("accepted", "accepted", "unknown"),
                               ("verified", "verified-open", "accepted"), ("closed", "verified", "verified-open"),
                               ("reused", "reuse", None)):
        path = folder / (name + ".json")
        if not path.exists():
            continue
        entry = json.loads(path.read_bytes())
        link = entry["binding"]
        require(link["key"] == identity(item) and link["sha256"] == item["sha256"]
                and link["isolated"] is isolated, "同键异物或隔离来源不符")
        require((binding is None and prior is None) or (binding == link and phase == prior), "意向或回执不连续")
        require(entry["result"]["status"] == ("verified" if name == "reused" else name), "回执状态不符")
        phase, binding = state, link
    return phase, binding


def progress(items, root, isolated):
    # 旧结论仅引用已审时点，不推断第 12、14 件可发。
    states = ["reuse"] * 11 + ["verified-open", "legacy-hold", "reuse", "unknown"]
    return states + [current(root, item, isolated)[0] for item in items[15:]]


def missing(item, items, states):
    available = {i["packageId"]: "[" + i["version"] + "]" for i, state in zip(items, states)
                 if i["kind"] == "main" and state in DONE}
    return [name for name, version in item["prerequisites"].items() if available.get(name) != version]


def report(items, root, isolated):
    states = progress(items, root, isolated)
    rows = [dict(sequence=i["referenceSequence"], key=identity(i), sha256=i["sha256"], role=i["sourceRole"],
                 state=state, missing=missing(i, items, states)) for i, state in zip(items, states)]
    for row, item in zip(rows[15:], items[15:]):
        if row["state"] in DONE | {"verified-open"} and not isolated:
            phase = "reused" if row["state"] == "reuse" else "verified"
            proof = json.loads((location(root, item) / (phase + ".json")).read_bytes())["result"]
            row["signedMainSha256"] = proof.get("main", {}).get("downloadSha256")
    remaining = [row for row in rows[15:] if row["state"] not in DONE]
    return dict(isolated=isolated, releaseReady=False, items=rows, remaining=len(remaining),
                next=next((r for r in remaining if r["state"] != "pending"), next(iter(remaining), None)),
                ordinaryRange=[15, 52], legacyPending=[11, 12, 14], revisionSymbols=symbol_action(states[14]), legacyAsOf="2026-12-30T05:59:37Z")


def advance(root, item, channel, approval, check, stats):
    folder = location(root, item)
    state, binding = current(root, item, approval["isolated"])
    if state in DONE:
        return
    if state == "pending":
        proof = channel.verify(item, root / ("inspect-" + uuid4().hex))
        require(proof["status"] in ("verified", "absent"), "占用或公开实物未核清")
        if proof["status"] == "absent":
            check()
            channel.preflight(item, root / ("prepare-" + uuid4().hex))
        check()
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
        receipt = channel.send(item, binding["intent"], folder, check)
    elif state == "unknown":
        require(binding, "意向落盘不明，须查证原目录")
        receipt = channel.inspect(item, binding["intent"], folder)
    if state in ("pending", "unknown"):
        require(receipt["status"] == "accepted" and receipt.get("runId"), "未能确证受理，停止派发")
        check()
        record(folder, "accepted", binding, receipt)
        state = "accepted"
    if state == "accepted":
        # 预算随原意向保存。中断后只用剩余次数，重启不增加轮数。
        for attempt in range(len(list(folder.glob("verify-*"))), 3):
            if attempt:
                time.sleep(10)
            check()
            proof = channel.verify(item, folder / ("verify-" + uuid4().hex))
            if proof["status"] == "verified":
                break
            require(proof["status"] in ("pending", "absent"), "签后实物校验失败")
        else:
            raise Blocked("已受理，续验次数已用尽，须查证")
        check()
        record(folder, "verified", binding, proof)
    # 不让维护者逐件等签发到期。核准到期或撤销时留下已验待关。
    check()
    while not channel.closed(item, binding["intent"], folder):
        before = time.monotonic()
        time.sleep(30)
        stats["expiryWaitSeconds"] += time.monotonic() - before
        check()
    check()
    record(folder, "closed", binding, {"status": "closed"})


def execute(audit, root, channel, expected, approval, check_source, *, confirmation_seconds=None):
    items = candidate(audit)
    first, last, isolated = expected["first"], expected["last"], expected["isolated"]
    require(isolated == isinstance(channel, Rehearsal), "通道与批准不符")
    require(expected == request(audit, first, last, expected["draftId"], expected["expires"], isolated=isolated),
            "执行材料与范围不符")

    def check():
        check_source()
        guard(approval, expected, root)

    check()
    started = time.monotonic()
    stats = dict(dispatchAttempts=0, expiryWaitSeconds=0, confirmationSeconds=confirmation_seconds,
                 scopeConfirmations=int(confirmation_seconds is not None), resumed=[], operatorSeconds=None,
                 interactions=None, decisions=None,
                 manualSteps=None, temporaryScripts=None, executorChanges=None, releaseSeconds=None)
    with exclusive(root):
        output = root / ("result-" + uuid4().hex + ".json")
        result = dict(completed=False, cost=stats, scope=expected)
        try:
            states = progress(items, root, isolated)
            outstanding = [n for n in range(15, 53) if states[n] not in DONE | {"pending"}]
            stats["resumed"] = outstanding
            require(not outstanding or
                    (len(outstanding) == 1 and first <= outstanding[0] <= last and
                     all(s in DONE for s in states[first:outstanding[0]])), "先按原意向查证，禁止跳项")
            for n in range(first, last + 1):
                check()
                item = items[n]
                require(not missing(item, items, states), "第 %d 件仍缺已验前置" % n)
                advance(root, item, channel, approval, check, stats)
                states[n] = current(root, item, isolated)[0]
                require(states[n] in DONE, "本件尚未完成")
            result["completed"] = True
        finally:
            stats["elapsedSeconds"] = round(time.monotonic() - started, 3)
            stats["expiryWaitSeconds"] = round(stats["expiryWaitSeconds"], 3)
            result.update(report(items, root, isolated))
            durable(output, encode(result))
    return result


class Rehearsal:
    """本地替身只演练同一执行顺序。不会加载托管凭据或发起网络请求。"""

    def __init__(self, root):
        self.root = root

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


def draft(audit):
    """输出白名单字段。签前校验与签后公开回执必须分开。"""
    items = candidate(audit)
    notes = ["# Du.AspNetBoilerplate 10.6.0（未发布草稿）", "",
             "框架目标为 net10.0，保留 Abp 命名空间。包名使用 Du. 前缀。整线公开验证待完成。",
             "在 .NET 10 项目中从 nuget.org 安装 `dotnet add package Du.Abp --version '[10.6.0]'`。",
             "升级前保留 v10.5.4 的应用、配置、锁和数据库备份。先在隔离库验证迁移与宿主，再测试旧组合恢复。",
             "观测组件使用修订件，依赖 OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1。请核对许可和兼容性。",
             "映射引擎复用 14.0.2。只有通过签后核验的公开件可交付，表中链接仅定位目标版本。",
             "", "| 包 | 版本 |", "| --- | --- |"]
    checks = []
    for item in items:
        name, version = item["packageId"], item["version"]
        if item["kind"] == "main":
            notes.append(f"| [{name}](https://www.nuget.org/packages/{name}/{version}) | {version} |")
        checks.append(item["sha256"] + "  " + Path(item["path"]).name)
    return {"draft": True, "releaseReady": False, "attachments": [],
            "notes": "\n".join(notes) + "\n", "candidateChecksums": "\n".join(checks) + "\n"}
