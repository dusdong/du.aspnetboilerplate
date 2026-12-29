"""原批第十件唯一未发送例外。无生产登记，命令只选择阶段与原账。"""

from contextlib import nullcontext
from contextvars import ContextVar
from copy import copy
from dataclasses import dataclass
from datetime import datetime, timedelta
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
import time
from types import SimpleNamespace
from uuid import uuid4

import existing_106 as existing
from existing_106_proof import CHANNELS, Originals, digest, exact, json_bytes, read, regular, same, text, utc, write
import publish_106_stable as stable
import stable_106_budget as timing
import stable_106_hosted_check as hosted
import stable_106_registry as registry
import stable_106_preflight as preflight
import stable_106_unsent as unsent
from stable_106_unsent import continuation, gate, issuer
from verify import require, sha256


@dataclass(frozen=True)
class Registration:
    """受保护的外部登记。保留已核历史及各阶段摘要，实时撤销只阻断新增动作。"""

    anchor: unsent.Anchor
    directory: Path
    index: str
    pins: dict
    probe: hosted.HostedPin | None = None
    revoked: bool = True


@dataclass
class _Wait:
    """只随同一轮询命令传递，换代、换意向或可信时间回退均停止。"""

    registration: Registration
    decision: dict
    previous: datetime


def registered():
    return registry.registered()


def fingerprint():
    names = ("stable_106_recover.py", "stable_106_unsent.py", "stable_106_hosted_check.py",
             "stable_106_registry.py", "stable_106_budget.py", "stable_106_probe.py",
             "stable_106_probe_observer.py", "r4_public_release.py",
             "stable_106_inventory.py", "rehearse_106_stable_release.py", "next_major_public.py",
             "observe_106_fetch.py", "observe_106.py", "r5_public_release.py", "verify.py")
    for name in names + unsent.BASE + unsent.EXTRA:
        module = sys.modules.get(Path(name).stem)
        if module is not None:
            require(Path(module.__file__).resolve() == Path(__file__).parent / name, "读者加载来源冲突")
    return digest(stable.encoded(dict(reader=continuation.reader_sha(),
        tools={name: sha256(regular(Path(__file__).with_name(name))) for name in names})))


def _record(reg, name):
    path = reg.directory / (name + ".json")
    raw = read(path, reg.index if name == "index" else reg.pins[name])
    data = json_bytes(raw)
    require(raw == stable.encoded(data), "独立登记原文编码不符")
    return data


def _source(reg, key):
    inputs = json_bytes(read(reg.anchor.registration, reg.anchor.sha256))["sources"]
    return gate.relative(reg.anchor.root, inputs[key]["reference"])


def _scope(book, reg, history):
    index = _record(reg, "index")
    evidence = Originals(reg.anchor.root)
    refs = index["evidence"]
    exact(refs, "joint channels rights")
    joint, channels, rights = (json_bytes(evidence.get(refs[name])) for name in ("joint", "channels", "rights"))
    prior = history["original"]
    old = prior["binding"]
    head = stable.oidc.commit_sha(index["workflowCommit"])
    reader = fingerprint()
    require(head != unsent.COMMIT and old["fileName"] == hosted.FILE, "非独立后继提交或件键不符")
    probe = index["probeWorkflowSha256"]
    require(stable.public.HEX_SHA256.fullmatch(probe), "缺托管入口指纹")
    common = dict(registrationSha256=reg.anchor.sha256, bindingSha256=history["bindingSha256"],
                  ledgerSha256=history["ledgerSha256"], pairLedgerSha256=history["pairLedgerSha256"],
                  workflowCommit=head, readerSha256=reader, probeWorkflowSha256=probe)
    same(index, dict(schemaVersion=1, **common, evidence=refs, fileName=hosted.FILE,
                     uploadSha256=old["uploadSha256"], inventorySha256=stable.INDEX_SHA,
                     directory=reg.directory.relative_to(reg.anchor.root).as_posix(),
                     startsAt=index["startsAt"], expiresAt=index["expiresAt"]), "恢复登记范围漂移")
    same(joint, dict(**common, legacyCommit=unsent.COMMIT, legacyReaderSha256=unsent.legacy_reader(),
                     historySha256=continuation.APPROVAL, prefix=9, replayed=True, delivered=True,
                     isolatedRestart=True, readOnlyWorkflowApproved=True, actionsAllowed=False),
         "缺独立交付、联合复验或等价只读入口")
    same(channels, dict(bindingSha256=common["bindingSha256"], startsAt=index["startsAt"],
                       expiresAt=index["expiresAt"], since=channels["since"], exclusive=True,
                       checks={key: dict(submissions=0, retries=0, unresolved=0, checked=True)
                               for key in CHANNELS | {"devices", "operators"}},
                       revocation=text(channels["revocation"])), "其他渠道存在冲突或未覆盖")
    require(utc(channels["since"]) <= utc(prior["createdAt"]) < utc(index["startsAt"]) < utc(index["expiresAt"]),
            "原尝试或独占时段不符")
    ids = {item["id"] for item in book.release.items.values()}
    require(len(ids) == 26, "定稿权限范围不符")
    same(rights, dict(repository=stable.oidc.REPO, owner=stable.oidc.OWNER, environment=stable.hosted.ENVIRONMENT,
                      signingVerified=True, accountVerified=True, workflowCommit=head,
                      permissions={name: dict(owner=True, main=True, symbols=True) for name in ids},
                      login={"contents": "read", "id-token": "write"},
                      upload={"actions": "read", "contents": "write", "id-token": "write"}),
         "签名策略、工作流或逐件权限缺失")
    return index


def _grant(reg, name, **scope):
    data = _record(reg, name)
    same(data, dict(action=name, indexSha256=reg.index, approvedAt=data["approvedAt"],
                    expiresAt=data["expiresAt"], authorized=True, count=1, **scope), "该阶段未获独立核准")
    require(utc(data["approvedAt"]) < utc(data["expiresAt"]), "核准时段不符")
    return data


def _jobs(book, history):
    used = set(history["jobIds"])
    for ledger in (book, book.pair):
        for row in ledger.records[:9]:
            for attempt in (row, row.get("recovery", {}).get("prior", {})):
                if "receipt" in attempt and "observation" in attempt:
                    used.add(stable.load(ledger.work / attempt["receipt"] / attempt["observation"] /
                                         "result.json", attempt["receiptSha256"])["facts"].get("jobId"))
    used.discard(None)
    used.update(v["jobId"] for v in history["exception"]["roles"].values())
    return used


class Review:
    """按原址从零重建。只读重启与当前许可各自核对，阶段间不缓存动态资格。"""

    def __init__(self, book, reg, *, live=False):
        self.book, self.reg = book, reg
        require(isinstance(reg, Registration) and reg.directory.is_absolute()
                and reg.directory.is_relative_to(reg.anchor.root), "恢复未独立登记")
        existing.directory(reg.directory)
        require(len(book.records) == 10 and book.pair and not reg.directory.is_relative_to(book.work)
                and not reg.directory.is_relative_to(book.pair.work), "恢复须在原双账之外独立登记")
        self.row = book.records[-1]
        self.replaced = "unsent" in self.row
        key = (book.work, book.ledger_sha, book.pair.ledger_sha)
        token = _replaying.set(key)
        try:
            self.history = unsent.review(book.work, anchor=reg.anchor, replacement=book if self.replaced else None,
                                         history_only=not live)
        finally:
            _replaying.reset(token)
        self.index = _scope(book, reg, self.history)
        self.prior = self.history["original"]
        self.old = self.prior["binding"]
        self.old_jobs = _jobs(book, self.history)
        self.head = self.index["workflowCommit"]
        self.marker = book.work.parent / "unsent-10.json"
        self.previous = None
        self.last_active = None
        self.wait = None

    def revoked(self):
        reg = registered()
        return not (reg == self.reg and reg.revoked is False and
                    not any(os.path.lexists(folder / name)
                            for folder in (reg.directory, reg.anchor.registration.parent, self.book.work.parent)
                            for name in ("revoked", "conflict")))

    def validate_time(self, grant, current, operation):
        require(not self.revoked() and utc(grant["approvedAt"]) <= current < utc(grant["expiresAt"]),
                "许可撤销、尚未生效或已届期")
        if operation:
            require(utc(self.index["startsAt"]) <= current < utc(self.index["expiresAt"]),
                    "独占窗口无效")
            if grant["action"] in ("inspect-after", "submit"):
                scope = self.reg.probe.scope
                require(current < min(utc(scope["evidenceUntil"]), utc(scope["verificationUntil"])),
                        "托管观察或验证期限已过")

    def check(self, grant, *, operation=False):
        # 本机时间只用于提前拒绝。独立校时本身会请求远端，回调与每一轮都先核撤销。
        self.validate_time(grant, issuer.now(), operation)
        self.spent(grant["action"])
        current = issuer.clock()
        self.validate_time(grant, current, operation)
        require(self.previous is None or self.previous <= current, "可信时钟回退")
        self.previous = current
        if self.wait is not None:
            self.wait.previous = current
        window = stable.oidc.request_budget.get()
        if window is not None:
            window.observe(current)
        return current

    def resume(self, wait):
        require(isinstance(wait, _Wait) and wait.registration == self.reg
                and wait.decision["intent"] == self.row["binding"]["intent"], "续验登记或意向变化")
        same(_record(self.reg, "wait"), wait.decision, "续验核准变化")
        self.previous, self.wait = wait.previous, wait
        self.check(wait.decision)
        return wait.decision

    def spent(self, action):
        stamp = self.reg.pins[action]
        read(self.reg.directory / ("used-" + stamp), stamp)

    def current(self, action):
        if os.path.lexists(self.reg.directory / ("used-" + self.reg.pins[action])):
            raise stable.VerificationError("阶段许可已用，禁止重取")
        registry.require_current(self.reg, action)

    def consume(self, grant, *, operation=False):
        # 独占创建并同步后才开始本次请求。此处只消耗阶段许可，唯一新意向由原账另行登记。
        self.current(grant["action"])
        raw = stable.encoded(grant)
        path = self.reg.directory / ("used-" + digest(raw))
        same(_record(self.reg, grant["action"]), grant, "阶段许可已变")
        self.book.pair.unchanged()
        self.validate_time(grant, issuer.now(), operation)
        try:
            write(path, raw)
        except FileExistsError as error:
            raise stable.VerificationError("阶段许可已用，禁止重取") from error
        self.check(grant, operation=operation)

    def before(self):
        reg = self.reg
        self.spent("inspect")
        result = _record(reg, "before")
        grant = _grant(reg, "inspect")
        require(utc(grant["approvedAt"]) <= utc(result["observedAt"]) < utc(grant["expiresAt"])
                and utc(self.index["startsAt"]) <= utc(result["observedAt"]) < utc(self.index["expiresAt"]),
                "前检未在批准窗口内")
        same(result, dict(schemaVersion=1, indexSha256=reg.index, scope=result["scope"], queue=result["queue"],
                          actionsAllowed=False, observedAt=result["observedAt"]), "前检原文不符")
        return result

    def post(self, before):
        reg = self.reg
        pin = reg.probe
        require(isinstance(pin, hosted.HostedPin), "缺等价托管验证")
        scope = pin.scope
        b = scope["binding"]
        target = self.old | dict(workflowCommit=self.head, loginRun=b["loginRun"])
        same(b, self.book.release.historical_approval(target), "恢复归档或后继提交错绑")
        login = _grant(reg, "login", beforeSha256=reg.pins["before"])
        verify = _grant(reg, "probe", beforeSha256=reg.pins["before"], scopeSha256=digest(stable.encoded(scope)))
        grant = _grant(reg, "inspect-after", beforeSha256=reg.pins["before"], hostedSha256=pin.hosted_sha256,
                       loginRun=b["loginRun"])
        require(scope["readerSha256"] == self.index["readerSha256"]
                and scope["probeWorkflowSha256"] == self.index["probeWorkflowSha256"]
                and utc(scope["exclusiveUntil"]) == utc(self.index["expiresAt"])
                and scope["approvedAt"] == verify["approvedAt"], "验证入口、读者或批准窗口不符")
        report, docs = hosted._bundle(pin)
        current = docs["login.json"]["current"]
        require(utc(before["observedAt"]) <= utc(login["approvedAt"]) <= utc(current["created_at"])
                <= utc(current["updated_at"]) < utc(login["expiresAt"])
                and utc(current["updated_at"]) <= utc(verify["approvedAt"]) <= utc(docs["title.json"]["dispatchedAt"])
                <= utc(report["observedAt"]) < utc(verify["expiresAt"])
                and utc(report["observedAt"]) <= utc(grant["approvedAt"]), "前检、登录、托管验证或后检时序冲突")
        numbers = [pin.probe_run, pin.probe_job, b["loginRun"],
                   *(str(j["id"]) for j in docs["login.json"]["jobs"]["jobs"])]
        used = self.old_jobs | self.book.runs | self.book.logins
        if self.replaced:
            require(self.row["binding"]["loginRun"] == b["loginRun"], "新登录错绑")
            used.discard(b["loginRun"])
        require(not used.intersection(numbers) and not self.old_jobs.intersection(numbers)
                and len(set(numbers)) == len(numbers), "新登录、验证运行或作业复用")
        self.jobs = self.old_jobs | set(numbers)
        self.binding = b
        self.docs = docs
        return grant

    def approved(self):
        reg = self.reg
        before = self.before()
        grant = self.post(before)
        self.spent("inspect-after")
        after = _record(reg, "after")
        approval = _record(reg, "approval")
        action = _grant(reg, "submit", afterSha256=reg.pins["after"], approvalSha256=reg.pins["approval"],
                        titleVerified=True, hostedReadVerified=True)
        require(utc(self.index["startsAt"]) <= utc(after["observedAt"]) < utc(self.index["expiresAt"])
                and utc(grant["approvedAt"]) <= utc(after["observedAt"]) < utc(grant["expiresAt"])
                and utc(after["observedAt"]) <= utc(action["approvedAt"]), "不得预批底稿或操作")
        same(after, self.after(before, after["queue"], after["login"], after["observedAt"]), "后检范围漂移")
        hosted.replay_hosted(reg.probe, self.binding, before_sha256=reg.pins["before"], login=after["login"],
                             before_queue=before["queue"], after_queue=after["queue"])
        same(approval, self.plan(after), "实际底稿与原件不符")
        return action, before, after

    def after(self, before, queue, login, at):
        return dict(schemaVersion=1, actionsAllowed=False, indexSha256=self.reg.index, observedAt=at,
                    scope=before["scope"], queue=queue, login=login, beforeSha256=self.reg.pins["before"],
                    hostedSha256=self.reg.probe.hosted_sha256)

    def plan(self, after):
        return self.binding | dict(unsent=dict(schemaVersion=1, prior=self.prior, priorPermit="",
            indexSha256=self.reg.index, ledgerSha256=self.history["ledgerSha256"],
            pairLedgerSha256=self.book.pair.ledger_sha, registrationSha256=self.reg.anchor.sha256,
            afterSha256=digest(stable.encoded(after)), readerSha256=self.index["readerSha256"]))

    def original_run(self):
        # API 返回更多字段，只投影核准原件中逐项留存的字段。数组长度与顺序必须相同。
        def project(actual, expected):
            if isinstance(expected, dict):
                return {k: project(actual[k], v) for k, v in expected.items()}
            if isinstance(expected, list):
                return [project(a, e) for a, e in zip(actual, expected, strict=True)]
            return actual

        path = "actions/runs/" + self.old["runId"]
        for name, suffix in (("attempt", "/attempts/1"), ("run", ""), ("jobs", "/attempts/1/jobs")):
            data = stable.oidc.github(path + suffix)
            if name != "jobs":
                data = data | dict(actor=data["actor"]["login"], triggering=data["triggering_actor"]["login"],
                                   repo=data["repository"]["full_name"], head_repo=data["head_repository"]["full_name"])
            expected = stable.load(regular(_source(self.reg, name)))
            same(project(data, expected), expected, "原首次运行、步骤或作业漂移")
        require(self.book.release.unique_run(self.old) == self.old["runId"], "原意向运行不唯一")

    def queue(self, runs):
        def match(b):
            title = stable.oidc.run_title(stable.MODE, b["intent"], self.book.release.batch)
            return [k for k, row in runs.items() if row["head_sha"] == b["workflowCommit"]
                    and row["display_title"] == title]

        require(match(self.old) == [self.old["runId"]], "发布队列缺少唯一原失败")
        old = runs[self.old["runId"]]
        require(old["status"] == "completed" and old["conclusion"] == "failure"
                and type(old["run_attempt"]) is int and old["run_attempt"] == 1, "原队列出现重跑或冲突")
        if self.replaced:
            b = self.row["binding"]
            if "runId" in b:
                require(match(b) == [b["runId"]], "发布队列缺少新首次运行")
                self.active(runs[b["runId"]])
                return b["runId"]
            require(not match(b), "派发前已存在同意向运行")
        return None

    def active(self, run):
        b = self.row["binding"]
        fact = hosted._identity(self.reg.probe.scope, run, hosted.PUBLISH, b["runId"])
        title = stable.oidc.run_title(stable.MODE, b["intent"], self.book.release.batch)
        require(hosted._active(fact, title, hosted.GENERIC, self.last_active), "首次运行标题漂移")
        self.last_active = fact
        return fact

    def inventory(self):
        preflight.checkout(self.head)
        selected = _source(self.reg, "manifest").parent
        same(preflight.inventory(selected, _source(self.reg, "versions")), stable.load(stable.INDEX, stable.INDEX_SHA),
             "定稿版本、来源或实物漂移")
        item = self.book.release.item(hosted.FILE)
        self.book.release.check_file(regular(selected / item["path"]), item)
        return item

    def remote(self, item, grant):
        report = dict(githubChecks=[], scope=dict(acceptance=self.prior["acceptance"]))
        # 已记录可能放行也必须按写前空标记核对全部 52 件。
        old = copy(self.book)
        old.records = self.book.records[:9] + [self.prior]
        result = preflight.remote(SimpleNamespace(workflow_commit=self.head), old, item, report,
                                  recovery=self.queue, recovery_clock=lambda: self.check(grant, operation=True))
        queue = {key: result.pop(key) for key in ("workflows", "priorRuns", "priorRunsSha256")}
        require(result["fields"]["assetId"] == self.old["assetId"], "原附件身份漂移")
        self.original_run()
        relation = stable.oidc.github(f"compare/{unsent.COMMIT}...{self.head}?per_page=1")
        require(relation["status"] == "ahead" and relation["merge_base_commit"]["sha"] == unsent.COMMIT,
                "未接续原执行提交")
        old.release.check_source(self.head, hosted.PROBE)
        require(sha256(regular(stable.ROOT / hosted.PROBE)) == self.index["probeWorkflowSha256"],
                "只读工作流原件缺失或变化")
        return result, queue

    def absent(self, item):
        package = self.book.release.packages[item["packageId"]]
        # 仅在创建前解析系统临时目录的别名。门禁产生的回执仍须按原路径拒绝链接。
        parent = Path(gettempdir()).resolve(strict=True)
        with TemporaryDirectory(dir=parent) as folder, preflight.sdk_environment(folder):
            root = Path(folder) / "gate"
            self.book.release.gate(item, root)
            target = stable.load(regular(root / "target/receipt.json"))
            symbols = target["symbols"]
            urls = existing.public.pdb_urls(symbols["debug"])
            require(len(urls) == 3 and target["status"] == "pending"
                    and symbols["dllSha256"] == package["dll"]["sha256"]
                    and target["main"]["downloadSha256"] == self.history["consumption"]["archives"][item["id"]],
                    "同版签后主包、DLL 或占用检查不完整")
            same(symbols["observations"], [dict(url=u, effectiveUrl=u, httpStatus=404, retryAfter=None)
                                          for u in urls], "三个服务 PDB 未明确空闲")
            archive = stable.load(regular(root / "symbol-archive.json"))
            unsent._archive(self.old, archive, before=True)
            return dict(archive=archive["httpStatus"], pdb=symbols["observations"],
                        signedSha256=target["main"]["downloadSha256"], dllSha256=symbols["dllSha256"])

    def begin(self, grant):
        item = self.inventory()
        # 新意向落盘后的检查只在同一次 submit 内继续，不能另起阶段。
        if self.replaced:
            self.check(grant, operation=True)
        else:
            self.consume(grant, operation=True)
        return item

    def inspect(self, grant, before=None, after=None, *, phase=None, item=None):
        def part(name):
            if phase is None:
                return nullcontext()
            return stable.oidc.request_budget.get().segment(phase + "." + name)

        if item is None:
            item = self.begin(grant)
        with part("remote1"):
            scope, queue = self.remote(item, grant)
        with part("absent"):
            scope["occupancy"] = self.absent(item)
        with part("remote2"):
            again, latest = self.remote(item, grant)
        same(scope, again | dict(occupancy=scope["occupancy"]), "检查期间实物范围变化")
        same(queue, latest, "检查期间发布队列变化")
        login = None
        if before is not None:
            same(scope, before["scope"], "登录前后范围变化")
            require(scope["fields"] | {"loginRun": self.binding["loginRun"]} ==
                    {k: self.binding[k] for k in (*scope["fields"], "loginRun")}, "登录目标漂移")
            with part("login"):
                login = self.book.release.check_login(self.binding)
                if after is not None:
                    same(login, after["login"], "登录证据漂移")
                    same(queue, after["queue"], "后检发布队列变化")
            with part("hosted"):
                hosted.verify_hosted(self.reg.probe, self.binding, before_sha256=self.reg.pins["before"],
                                     login=login, before_queue=before["queue"], after_queue=queue,
                                     clock=lambda: self.check(grant, operation=True), revoked=self.revoked)
        with part("audit"):
            self.inventory()
            fresh = stable.Ledger(stable.Release(), self.book.work)
            require(fresh.ledger_sha == self.book.ledger_sha, "复核期间账本发生变化")
            audit = Review(fresh, self.reg, live=True)
            same(audit.index, self.index, "恢复登记已变")
            if after is not None:
                same(audit.approved(), (grant, before, after), "核准依据已变")
            elif before is not None:
                same(audit.before(), before, "前检已变")
                same(audit.post(before), grant, "后检许可已变")
            else:
                same(_grant(self.reg, "inspect"), grant, "前检许可已变")
            at = self.check(grant, operation=True).isoformat()
            if before is not None and after is None:
                require(utc(at) < utc(self.reg.probe.scope["evidenceUntil"]), "后检耗时超限")
            if before is not None:
                return self.after(before, queue, login, at)
            return dict(schemaVersion=1, indexSha256=self.reg.index, scope=scope, queue=queue,
                        actionsAllowed=False, observedAt=at)


def _marker(row):
    b = row["binding"]
    return dict(approvalSha256=row["approvalSha256"], intent=b["intent"], createdAt=row["createdAt"],
                receipt=row["receipt"], indexSha256=row["unsent"]["indexSha256"])


# 第九件原报告会按相同原址再次加载整账。只在相同上下文、相同两账字节下省去嵌套的历史回放。
_replaying = ContextVar("unsent_history", default=None)


def restart(book):
    row = book.records[-1]
    require("unsent" in row, "恢复资格已消耗，禁止旧账降级")
    key = (book.work, book.ledger_sha, book.pair.ledger_sha)
    if _replaying.get() == key:
        return
    token = _replaying.set(key)
    try:
        ctx = Review(book, registered())
        action, _, after = ctx.approved()
        ctx.spent("submit")
        b = row["binding"]
        require(utc(action["approvedAt"]) <= utc(row["createdAt"]) < utc(action["expiresAt"])
                and utc(row["createdAt"]) < utc(ctx.index["expiresAt"])
                and row["approvalSha256"] == ctx.reg.pins["approval"]
                and b["intent"] != ctx.reg.probe.scope["nonce"] and b.get("runId", "") not in ctx.jobs,
                "恢复登记时段、审批、意向或运行不符")
        same(row["unsent"], ctx.plan(after)["unsent"], "恢复依据或原行不符")
        same(book.release.historical_approval(b), ctx.binding, "新绑定错件")
        require(regular(ctx.marker).read_bytes() == stable.encoded(_marker(row)), "恢复意向或独占记录漂移")
        # 写前另存的绑定可检测派发号被替换以及可能放行记录被回退。
        for name in ("dispatched", "permit"):
            path = ctx.reg.directory / (name + ".json")
            if os.path.lexists(path):
                require("runId" in b and (name != "permit" or row["permitAttempted"])
                        and regular(path).read_bytes() == stable.encoded(b), "已归账的派发或放行绑定变化")
        receipts(ctx)
        require(book.ledger_sha == sha256(regular(book.path)), "恢复复读期间原账变化")
        book.pair.unchanged()
    finally:
        _replaying.reset(token)


def receipts(ctx):
    book, row = ctx.book, ctx.row
    folder = book.work / row["receipt"]
    if not os.path.lexists(folder):
        require(row["status"] == "intent", "回执目录缺失")
        return
    values = list(existing.directory(folder).iterdir())
    if not values:
        require(row["status"] == "intent", "查账指针缺件")
        return
    facts = stable.load(regular(values[0] / "result.json"))["facts"]
    require(facts["jobId"] not in ctx.jobs and "runId" in row["binding"], "新作业重复或缺运行号")
    exact(facts, "jobId result success steps")
    require(stable.oidc.github_id(facts["jobId"]) == facts["jobId"] and type(facts["success"]) is bool
            and facts["result"] in ("success", "failure", "cancelled", "timed_out")
            and facts["success"] == (facts["result"] == "success"), "首次作业事实不符")
    steps = facts["steps"]
    names = [name for name, _ in steps]
    require(names in (stable.PUSH_STEPS, stable.PUSH_STEPS + [stable.ISSUE_PUSH])
            and all(status == "skipped" for _, status in steps[3:7])
            and (len(steps) == 7 or row["permitAttempted"]), "恢复回执出现旧上传或缺标记")
    if facts["success"]:
        expected = [[name, "skipped" if name in stable.PUSH_STEPS[3:] else "success"]
                    for name in stable.PUSH_STEPS + [stable.ISSUE_PUSH]]
        same(facts, dict(jobId=stable.oidc.github_id(facts["jobId"]), result="success", success=True, steps=expected),
             "新首次成功步骤不符")
        require(row["permitAttempted"], "未放行却报告成功")
    for receipt in book.history(row, facts):
        exact(receipt, "binding facts proofSha256 accepted public status evidence")
        require(receipt["proofSha256"] is None and receipt["accepted"] is facts["success"],
                "恢复不得补证或改变受理")
        observed = receipt["public"]
        require(observed["packageId"] == ctx.old["packageId"] and observed["version"] == ctx.old["packageVersion"]
                and observed["manifestSha256"] == stable.MANIFEST_SHA and observed["status"] in ("pending", "failed", "verified"),
                "恢复公开观察错绑")
        if observed["status"] == "verified":
            require(observed["main"]["downloadSha256"] == ctx.history["consumption"]["archives"][ctx.old["packageId"]],
                    "签后主包与原消费不符")
            unsent.release_history._payload(folder / receipt["evidence"],
                    book.release.packages[ctx.old["packageId"]], receipt)
        expected = {"pending": "pending", "failed": "conflict",
                    "verified": "verified" if facts["success"] else "matched"}[observed["status"]]
        require(receipt["status"] in (expected, "conflict") and
                (row["status"] != "verified" or receipt["status"] != "conflict"), "恢复观察终态冲突")


def execute(work, phase):
    reg = registered()
    require(isinstance(reg, Registration), "专用恢复未登记，禁止操作")
    regular(work / "ledger.lock")
    if phase == "submit":
        with existing.locked(work):
            return submit(work, reg)
    book = stable.Ledger(stable.Release(), work)
    require("unsent" not in book.records[-1], "专用恢复已登记，只查新意向")
    ctx = Review(book, reg, live=phase != "review")
    if phase == "review":
        result = {key: ctx.history[key] for key in ("verifiedPrefix", "ledgerSha256", "pairLedgerSha256",
                                                     "bindingSha256", "disposition", "actionsAllowed", "reviewCandidate")}
    elif phase == "before":
        require(not os.path.lexists(reg.directory / "before.json"), "前检已记录，禁止重取")
        result = ctx.inspect(_grant(reg, "inspect"))
        write(reg.directory / "before.json", stable.encoded(result))
    else:
        require(phase == "after" and not any(os.path.lexists(reg.directory / name)
                for name in ("after.json", "approval.json")), "后检已记录或阶段不符")
        before = ctx.before()
        grant = ctx.post(before)
        result = ctx.inspect(grant, before)
        write(reg.directory / "after.json", stable.encoded(result))
        result["approvalSha256"] = write(reg.directory / "approval.json", stable.encoded(ctx.plan(result)))
    print(stable.encoded(result).decode(), end="")
    return 0


def _versions():
    # 只读本机版本，禁用更新检查。缺少任何工具都在消耗前停止。
    with TemporaryDirectory() as folder, preflight.sdk_environment(folder):
        result = {name: subprocess.check_output([name, "--version"], cwd=stable.ROOT, text=True,
                  env=os.environ | {"GH_NO_UPDATE_NOTIFIER": "1", "DOTNET_NOLOGO": "1"},
                  stderr=subprocess.DEVNULL, timeout=10).splitlines()[0].strip()
                  for name in ("gh", "git", "dotnet")}
    require(result["dotnet"] == stable.oidc.SDK, "本机 SDK 版本不符")
    return result | {"python": platform.python_version()}


def submit(work, reg):
    book = stable.Ledger(stable.Release(), work)
    require("unsent" not in book.records[-1], "专用恢复已登记，禁止再次提交")
    ctx = Review(book, reg, live=True)
    action, before, after = ctx.approved()
    ctx.current("submit")
    window = timing.prepare(reg, tools=_versions())
    token = stable.oidc.request_budget.set(window)
    try:
        return _submit(ctx, window, action, before, after)
    finally:
        stable.oidc.request_budget.reset(token)


def _submit(ctx, window, action, before, after):
    reg, book = ctx.reg, ctx.book
    with window.segment("initial.load"):
        item = ctx.begin(action)
    ctx.inspect(action, before, after, phase="initial", item=item)
    budget = reg.probe.scope["budget"]
    with window.segment("row"):
        writer = book.github_writer(timeout=budget["requestMs"] / 1000)
        ticket = uuid4().hex
        require(ticket not in book.intents | book.pair.intents and ticket != reg.probe.scope["nonce"], "意向重复")
        binding = ctx.binding | dict(intent=ticket, assetsSha256=ctx.old["assetsSha256"])
        row = dict(binding=binding, unsent=ctx.plan(after)["unsent"], approvalSha256=reg.pins["approval"],
                   createdAt=ctx.check(action, operation=True).isoformat(), status="intent",
                   receipt="evidence-" + ticket, permitAttempted=False)

    def save():
        # 远端请求返回期间若有人脱离原锁写账，不得用进程内副本覆盖变化。
        book.pair.unchanged()
        book.save()
        book.ledger_sha = continuation.prefix_sha(book, 10)
        book.pair.unchanged()

    with window.segment("intent"):
        # 先以独占原件防止账本降级。两次持久化之间中断也不允许重新提交。
        book.pair.unchanged()
        write(ctx.marker, stable.encoded(_marker(row)))
        book.records[-1] = row
        save()

    def recheck(phase):
        with window.segment(phase + ".load"):
            current = stable.Ledger(stable.Release(), book.work)
            same(current.records, book.records, "登记后当前账变化")
            review = Review(current, reg, live=True)
            review.previous = ctx.previous
            review.last_active = ctx.last_active
            review.approved()
            item = review.begin(action)
        review.inspect(action, before, after, phase=phase, item=item)
        ctx.previous = review.previous
        ctx.last_active = review.last_active
        return review

    recheck("locked")
    with window.segment("ready"):
        payload = dict(ref="main", inputs=stable.hosted.event_inputs(binding) | dict(mode=stable.MODE))
        start = ctx.check(action, operation=True)
        book.pair.unchanged()
    with window.segment("post"):
        ns = time.monotonic_ns()
        response = writer(stable.hosted.DISPATCH_PATH, "POST", payload)
        number = response["workflow_run_id"]
        run = stable.oidc.github_id(number)
        require(type(number) is int and run not in book.runs | book.logins | ctx.jobs, "派发号重复或不明")
        binding["runId"] = run
        save()
        write(reg.directory / "dispatched.json", stable.encoded(binding))
        require(time.monotonic_ns() - ns <= budget["requestMs"] * hosted.MS, "派发响应超时，只查证新意向")
    with window.segment("identity"):
        ctx.last_active = hosted.wait_identity(
            binding, response, reg.probe, started_ns=ns, started_at=start,
            clock=lambda: ctx.check(action, operation=True), revoked=ctx.revoked, read=stable.oidc.github)
    recheck("first")
    with window.segment("permit"):
        row["permitAttempted"] = True
        save()
        write(reg.directory / "permit.json", stable.encoded(binding))
    current = recheck("second")
    for suffix in ("/attempts/1", ""):
        with window.segment("final.first" if suffix else "final.current"):
            current.active(stable.oidc.github(f"actions/runs/{run}" + suffix))
    with window.segment("final.draft"):
        labels = book.expected_labels()
        labels[hosted.FILE] = ""
        asset, assets = book.release.draft(binding, labels=labels)
        require(assets == binding["assetsSha256"] and asset.get("label") in (None, ""), "附件或标记漂移")
    with window.segment("final.approval"):
        label = stable.permit(binding)
        current.book.pair.unchanged()
        same(current.approved(), (action, before, after), "放行前底稿或核准变化")
    with window.segment("final.clock"):
        at = ctx.check(action, operation=True)
        request = timedelta(milliseconds=budget["requestMs"])
        require(at - start + request < timedelta(seconds=180)
                and time.monotonic_ns() - ns + budget["requestMs"] * hosted.MS < 180 * 10**9
                and at + request < min(utc(action["expiresAt"]),
                    utc(ctx.index["expiresAt"]), utc(reg.probe.scope["evidenceUntil"]),
                    utc(reg.probe.scope["verificationUntil"])), "首次放行余量不足")
        book.pair.unchanged()
    with window.segment("patch"):
        result = writer(f"releases/assets/{binding['assetId']}", "PATCH", dict(label=label))
        require(result["label"] == label and stable.oidc.github_id(result["id"]) == binding["assetId"], "放行响应不明")
    print("已尝试放行首次运行，只可另批查账")
    return 0


def _terminal(ctx, b):
    release = ctx.book.release
    run = release.unique_run(b)
    require(b.get("runId", run) == run and run not in ctx.jobs, "新意向运行不唯一或错绑")
    if "runId" not in b:
        require(run not in ctx.book.runs | ctx.book.logins, "运行号重复")
    subject = b | dict(runId=run)
    title = stable.oidc.run_title(stable.MODE, b["intent"], release.batch)
    endpoint = "actions/runs/" + run
    states = [hosted._identity(ctx.reg.probe.scope, stable.oidc.github(endpoint + suffix), hosted.PUBLISH, run)
              for suffix in ("/attempts/1", "")]
    same(states[0], states[1], "两侧首次运行身份或结果不符")
    state = states[0]
    require(state["display_title"] == title and state["status"] == "completed"
            and state["conclusion"] in ("success", "failure", "cancelled", "timed_out"), "首次终态不明")
    response = stable.oidc.github(endpoint + "/attempts/1/jobs")
    facts = release.job_facts(response, state["conclusion"])
    ids = set()
    for job in response["jobs"]:
        job_id = stable.oidc.github_id(job["id"])
        require(job_id not in ids | ctx.jobs | ctx.book.runs | ctx.book.logins | {run}, "新作业重复")
        ids.add(job_id)
        same([job["run_id"], job["run_attempt"], job["head_sha"]], [int(run), 1, ctx.head], "首次作业错绑")
    job, = [j for j in response["jobs"] if j["name"] == stable.MODE]
    steps = [s for s in job["steps"] if s["name"] in stable.PUSH_STEPS + [stable.ISSUE_PUSH]]
    require([s["name"] for s in steps] == stable.PUSH_STEPS + [stable.ISSUE_PUSH]
            and all(s["conclusion"] == "skipped" for s in steps[3:-1])
            and job["conclusion"] == state["conclusion"] and facts["success"] == (state["conclusion"] == "success"),
            "上传路径、业务步骤或首次结论冲突")
    sent = steps[-1]["conclusion"] != "skipped"
    asset, assets = release.draft(subject)
    label = asset.get("label") or ""
    allowed = set() if sent else {""}
    if ctx.row["permitAttempted"]:
        allowed.add(stable.permit(subject))
    require(assets == subject["assetsSha256"] and label in allowed, "恢复运行与放行标记冲突")
    labels = ctx.book.expected_labels()
    labels[hosted.FILE] = label
    release.draft(subject, labels=labels)
    return run, facts


def reconcile(book, args):
    require(not args.proof and not args.proof_sha256, "专用查账禁止补证或归属替换")
    ctx = Review(book, registered())
    ctx.approved()
    binding = ctx.row["binding"]
    wait = getattr(args, "wait", None)
    if wait:
        grant = ctx.resume(wait)
    else:
        grant = _grant(ctx.reg, "reconcile", ledgerSha256=book.ledger_sha, intent=binding["intent"])
        ctx.consume(grant)
    ctx.original_run()
    run, facts = _terminal(ctx, binding)
    if wait:
        same(facts, book.release.result, "续验运行结果漂移")
    ctx.check(grant)
    book.pair.unchanged()
    if "runId" not in binding:
        binding["runId"] = run
        ctx.check(grant)
        book.save()
    expected = continuation.prefix_sha(book, 10)
    book.ledger_sha = expected

    def check(observed=None):
        if observed and observed["status"] in ("pending", "verified"):
            expected_main = ctx.history["consumption"]["archives"][binding["packageId"]]
            require(observed["main"]["downloadSha256"] == expected_main, "查账签后主包与同版消费不符")
        ctx.check(grant)
        require(sha256(regular(book.path)) == expected and _record(ctx.reg, grant["action"]) == grant,
                "查账期间原账或授权变化")
        book.pair.unchanged()

    return check, facts


def wait_grant(book, args):
    ctx = Review(book, registered())
    if args.recovery_wait is not None:
        # 已核原账摘要随本轮回执推进，但首轮决定、意向和额度不能变化。
        ctx.resume(args.recovery_wait)
        return args.recovery_wait
    ctx.spent("reconcile")
    grant = _grant(ctx.reg, "wait", intent=ctx.row["binding"]["intent"], ledgerSha256=book.ledger_sha,
                   seconds=args.seconds, rounds=args.rounds)
    ctx.consume(grant)
    return _Wait(ctx.reg, grant, ctx.previous)


def acceptance(book, args, *, live):
    ctx = Review(book, registered())
    ctx.approved()
    reg = ctx.reg
    root = reg.anchor.root
    require(args.acceptance == reg.directory / "acceptance.json"
            and args.acceptance_sha256 == reg.pins["acceptance"] and args.evidence_root == root
            and args.ledger_sha256 == book.ledger_sha and args.pair_ledger_sha256 == book.pair.ledger_sha,
            "恢复关闭原址或两账登记不符")
    index = _record(reg, "acceptance")
    same(index, dict(schemaVersion=3, ledgerSha256=book.ledger_sha, pairLedgerSha256=book.pair.ledger_sha,
                     indexSha256=reg.index, approvalSha256=ctx.row["approvalSha256"],
                     readerSha256=fingerprint(), items=index["items"]), "恢复关闭索引错绑")
    require(index["items"].keys() <= {"10"}, "禁止后件")
    old = stable.load(_source(reg, "index"), ctx.prior["acceptance"]["acceptanceSha256"])
    paths = {k: gate.relative(root, name) for k, name in old["history"].items()}
    proof = stable.load(paths["evidence"])
    main = stable.load(paths["index"], proof["indexSha256"])["items"]["9"]
    entries = {"9": main} | index["items"]
    before = continuation.snapshot(book, args, paths, entries)
    rows = gate.items(book, {"9": main}, root, 9)
    if live:
        registry.require_current(reg, "acceptance")
        require(not ctx.revoked(), "已停用，仅允许离线复读")
        ctx.original_run()
        _, facts = _terminal(ctx, ctx.row["binding"])
        require(facts["success"], "首次未成功")
    item = rows["10"] = continuation.successor(book, 10, entries, root, rows, live)
    if "credentials" in item:
        claims = item["credentials"]
        require(claims["login"]["jobId"] == _record(reg, "after")["login"]["jobId"]
                and claims["upload"]["jobId"] not in ctx.jobs, "关闭签发作业重复或错绑")
        same(claims["login"]["credential"], _record(reg, "after")["login"]["issuer"]["event"], "登录事件变化")
    require(before == continuation.snapshot(book, args, paths, entries) and (not live or not ctx.revoked())
            and registered() == reg and index == _record(reg, "acceptance"), "关闭复验期间输入变化")
    status = gate.assess(book, {"10": item})
    return status | dict(actionsAllowed=False, reviewCandidate=None, verifiedPrefix=book.verified_prefix(),
                         exception=ctx.history["exception"], items=rows, ledgerSha256=book.ledger_sha,
                         pairLedgerSha256=book.pair.ledger_sha, acceptanceSha256=args.acceptance_sha256,
                         readerSha256=fingerprint(), total=52)
