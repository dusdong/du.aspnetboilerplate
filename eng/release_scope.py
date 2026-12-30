"""从已核材料选择余件。单写时先存意向，重启仅按原意向查证。"""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
from uuid import uuid4

import publish_106_stable as stable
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


def request(audit, first, last, draft, expires, *, isolated, recover_login=None):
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
    return dict(**recovery, isolated=isolated, source=SOURCE, workflowCommit=audit["sources"]["executionCommit"],
                manifestSha256=audit["manifestSha256"], revisionManifestSha256=audit["revisionManifestSha256"],
                draftId=draft, expires=expires, handoff=handoff, actions=ACTIONS.copy(), first=first, last=last,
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
    states = []
    for n, item in enumerate(items):
        if n == 12 or n >= 15:
            states.append(current(root, item, isolated)[0])
            continue
        prior = item.get("prior")
        if prior:
            require(prior["sha256"] == item["sha256"], "已有结果与本次实物不符")
        states.append(prior["state"] if prior else "unknown")
    return states


def missing(item, items, states):
    available = {i["packageId"]: "[" + i["version"] + "]" for i, state in zip(items, states)
                 if i["kind"] == "main" and state in DONE}
    return [name for name, version in item["prerequisites"].items() if available.get(name) != version]


def report(items, root, isolated):
    states = progress(items, root, isolated)
    rows = [dict(sequence=i["referenceSequence"], key=identity(i), sha256=i["sha256"], role=i["sourceRole"],
                 state=state, missing=missing(i, items, states)) for i, state in zip(items, states)]
    for row, item in zip(rows, items):
        if item.get("prior"):
            row.update(item["prior"])
        elif row["state"] in DONE | {"verified-open"} and not isolated:
            phase = "reused" if row["state"] == "reuse" else "verified"
            proof = json.loads((location(root, item) / (phase + ".json")).read_bytes())["result"]
            row["signedMainSha256"] = proof.get("main", {}).get("downloadSha256")
            if item["kind"] == "symbols":
                symbols = proof.get("symbols", {})
                row.update(archiveSha256=symbols.get("archiveSha256"), pdbSha256=symbols.get("pdbSha256"))
    remaining = [row for row in rows[15:] if row["state"] not in DONE]
    pending = [n for n in range(1, 15) if states[n] not in DONE]
    ordinary = [rows[12], *remaining] if 12 in pending else remaining
    return dict(isolated=isolated, releaseReady=False, items=rows, remaining=len(remaining),
                remainingAll=len(remaining) + len(pending), ordinaryPending=len(ordinary),
                next=next((r for r in ordinary if r["state"] != "pending"), next(iter(ordinary), None)),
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


def execute(audit, root, channel, expected, approval, check_source, *, confirmation_seconds=None):
    items = candidate(audit)
    first, last, isolated = expected["first"], expected["last"], expected["isolated"]
    require(isolated == isinstance(channel, Rehearsal), "通道与批准不符")
    require(expected == request(audit, first, last, expected["draftId"], expected["expires"], isolated=isolated,
                                recover_login=expected.get("recoverLogin")),
            "执行材料与范围不符")

    def check():
        guard(approval, expected, root)
        check_source()

    check()
    started = time.monotonic()
    count = int(confirmation_seconds is not None)
    stats = dict(dispatchAttempts=0, verificationAttempts=0, indexWaitSeconds=0, expiryWaitSeconds=0,
                 confirmationSeconds=confirmation_seconds,
                 scopeConfirmations=count, resumed=[], operatorSeconds=None,
                 interactions=count, decisions=count,
                 manualSteps=None, temporaryScripts=None, executorChanges=None, releaseSeconds=None)
    with exclusive(root):
        output = root / ("result-" + uuid4().hex + ".json")
        result = dict(completed=False, cost=stats, scope=expected)
        try:
            states = progress(items, root, isolated)
            outstanding = [n for n in [12, *range(15, 53)] if states[n] not in DONE | {"pending"}]
            stats["resumed"] = outstanding
            require(not outstanding or
                    (len(outstanding) == 1 and first <= outstanding[0] <= last and
                     all(s in DONE for s in states[first:outstanding[0]])), "先按原意向查证，禁止跳项")
            for n in range(first, last + 1):
                check()
                item = items[n]
                require(not missing(item, items, states), "第 %d 件仍缺已验前置" % n)
                advance(root, item, channel, approval, check, stats, audit.get("indexWaitSeconds", 900))
                states[n] = current(root, item, isolated)[0]
                require(states[n] in DONE, "本件尚未完成")
            result["completed"] = True
        except (Exception, KeyboardInterrupt) as error:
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
            "", "## 升级与回退", "",
            "- 从 v10.5.4 升级时，先迁移宿主、迁移器及引用链到 .NET 10，再对齐框架和映射版本。",
            "- 从 10.6.0-preview.2 组合升级时，保留 Du.AutoMapper 14.0.2，替换集合和组件的预览引用，移除本地源并重建依赖锁。",
            "- 两路均先备份旧应用、迁移器、锁、配置和数据。先在隔离库验证迁移、租户、权限、登录及恢复。"
            "回退时停止写入，恢复同一时点的数据及整套旧组合，核实请求与数据一致后再恢复写入。禁止仅降包连接已迁移库。",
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
