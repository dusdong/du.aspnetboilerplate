"""第三版单主包。范围核准与尝试记录分开，隔离和受信作业共用同一个调度器。"""

from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime
import json
import math
import os
import re
import subprocess
import time
from uuid import uuid4

import r5_oidc as oidc
import release_daily as daily
import release_publish as publish
import release_version as version
from release_contract import API_VERSION, Blocked, encode
from release_mapping import SHA, _json, digest, fields, match, read, require, valid

WORKFLOW = ".github/workflows/publish-main-nuget.yml"
JOB = "push-main"
WINDOW = 3600
LIMIT = 250
BACKOFF = (30, 60, 120)
ACTIONS = {"push", "retry", "rerun", "inspect"}
TRANSIENT = {"network", "throttled", "temporary"}
PUBLIC = oidc.NUGET_SOURCE
STOP_REASONS = {"budget", "expired", "wait", "credential", "archive", "drift", "launch", "denied",
                "identity", "permission", "workflow", "revoked", "cancelled", "head", "asset"}


def scope(manifest, manifest_sha256):
    """供一次展示与逐字段复核。这里不签发许可。"""
    require(digest(encode(manifest)) == manifest_sha256 and manifest["schemaVersion"] == 3, "main.manifest")
    return dict(schemaVersion=API_VERSION, batchId=manifest["batchId"], manifestSha256=manifest_sha256,
                target=manifest["target"], publisher=oidc.OWNER if manifest["target"] == PUBLIC else daily.PUBLISHER,
                repository=oidc.REPO, workflow=WORKFLOW, job=JOB, environment="nuget-r5",
                executionCommit=manifest["source"]["executionCommit"],
                productionCommits=manifest["source"]["productionCommits"],
                packages=[daily.scope(p) for p in manifest["packages"]],
                reuse=[daily.key(p) | dict(sha256=p["sha256"], acceptanceSha256=p["acceptanceSha256"])
                       for p in manifest["reuse"]])


def check_grant(raw, pin, expected):
    match(pin, SHA, "main.authorization")
    require(isinstance(raw, bytes) and digest(raw) == pin, "main.authorization")
    grant = _json(raw, "main.authorization")
    grant.setdefault("windowLimit", LIMIT)
    fields(grant, "scope actions startsAt expiresAt maxStarts windowLimit accountPolicy permissionSha256",
           "main.authorization")
    daily.same(grant["scope"], expected, "main.scope")
    require(grant["accountPolicy"] == "unsignedAllowed", "main.accountPolicy")
    match(grant["permissionSha256"], SHA, "main.permission")
    actions = grant["actions"]
    valid(isinstance(actions, list) and all(isinstance(a, str) and a in ACTIONS for a in actions)
          and len(actions) == len(set(actions)), "main.actions")
    for key in ("maxStarts", "windowLimit"):
        valid(type(grant[key]) is int and grant[key] > 0, "main." + key)
    valid(daily.timestamp(grant["startsAt"]) < daily.timestamp(grant["expiresAt"]), "main.window")
    return grant


@dataclass(frozen=True)
class Selection:
    """受信读者按原清单投影的序号。筛选只缩小可发范围，不能改变原始键或许可。"""
    manifest_sha256: str
    selected: tuple
    verified: tuple = ()
    conflicts: tuple = ()
    rerun: bool = False
    history_sha256: str | None = None

    def check(self, expected):
        require(self.manifest_sha256 == expected["manifestSha256"], "main.selection")
        if self.history_sha256 is not None:
            match(self.history_sha256, SHA, "main.history")
            valid(self.rerun, "main.history")
        valid(type(self.rerun) is bool, "main.rerun")
        for values in (self.selected, self.verified, self.conflicts):
            valid(isinstance(values, tuple) and all(type(n) is int and 1 <= n <= len(expected["packages"])
                  for n in values) and tuple(sorted(set(values))) == values, "main.sequences")
        require(not set(self.verified).intersection(self.conflicts), "main.conflict")


def events(state):
    """读取隔离目录中的全部运行。目录由目标源和发布者共享，不按批次重置。"""
    daily.directories(dict(state=state))
    path = state / "attempts.jsonl"
    if not path.exists():
        require(not path.is_symlink() and not any(state.iterdir()), "main.history")
        return []
    raw = read(state, path.name, "main.history")
    require(raw.endswith(b"\n"), "main.history")
    rows = [_json(line, "main.history") for line in raw.splitlines()]
    require(all(e.get("target") == "isolated" and e.get("publisher") == daily.PUBLISHER for e in rows), "main.history")
    return rows


def batch_history(history, pin):
    """同源的窗口按全部批次计，恢复依据只取本次冻结。正式作业列表可能倒序。"""
    valid(isinstance(history, list) and all(isinstance(e, dict) and "manifestSha256" in e for e in history),
          "main.history")
    rows = [e for e in history if e["manifestSha256"] == pin]
    if rows and rows[0].get("target") == PUBLIC:
        for row in rows:
            match(row.get("runId"), r"[1-9][0-9]{0,19}", "main.runId")
        rows.sort(key=lambda e: int(e["runId"]))
    return rows


def _line(event):
    return json.dumps(event, separators=(",", ":"), sort_keys=True)


def _save(state, event):
    with (state / "attempts.jsonl").open("ab") as file:
        file.write((_line(event) + "\n").encode())
        file.flush()
        os.fsync(file.fileno())
    if event["event"] == "open":
        publish.sync(state)


def _retry_after(output, now):
    values = []
    for seconds in re.findall(r"\(retry after: ([0-9]+(?:\.[0-9]+)?)s\)", output, re.I):
        values.append(math.ceil(float(seconds)))
    for line in output.splitlines():
        header = re.fullmatch(r"Retry-After:\s*(.+)", line.strip(), re.I)
        if not header:
            continue
        value = header[1]
        if re.fullmatch(r"[0-9]+", value):
            values.append(int(value))
        else:
            try:
                date = parsedate_to_datetime(value)
                if date.tzinfo == timezone.utc:
                    values.append(max(0, math.ceil(date.timestamp() - now)))
            except (TypeError, ValueError, OverflowError):
                pass
    return max(values, default=None)


def receipt(output, code, now):
    """只提取可见的请求阶段、状态和等待时间。跳重和进程成功都不证明同物。"""
    requests, parsed = oidc.cli_result(output, False, code)
    statuses = [q["status"] for q in requests]
    last = statuses[-1] if statuses else None
    permanent = [s for s in statuses if s is not None and s >= 400 and s not in (408, 429, 500, 502, 503, 504)]
    if 401 in statuses or 403 in statuses or re.search(
            r"Response status code does not indicate success: (?:401|403)\b", output, re.I):
        result = "denied"
    elif 409 in statuses:
        result = "duplicate"
    elif permanent:
        result = "failed"
    elif parsed == "success":
        result = "accepted"
    elif parsed == "conflict" or code == 0:
        result = "unknown"
    elif last == 429:
        result = "throttled"
    elif last in (408, 500, 502, 503, 504):
        result = "temporary"
    elif last is None and re.search(r"connection (?:reset|timed out)|temporar(?:y|ily) (?:unavailable|failure)"
                                    r"|request timed out|timed out after|name resolution failure", output, re.I):
        result = "network"
    else:
        result = "failed" if last is not None else "unknown"
    counted = requests and all(statuses) and (parsed != "conflict" or 409 in statuses)
    return dict(started=True, exitCode=code, outcome=result, requests=requests,
                httpCount=len(requests) if counted else None,
                retryAfter=_retry_after(output, now) if result in TRANSIENT or 429 in statuses else None)


def cli(path, key, timeout, process, now):
    # 凭据仅作为当前子进程环境传入。关闭用户源，不把响应正文或异常转交给日志。
    command = ["dotnet", "nuget", "push", str(path), "--source", PUBLIC, "--configfile",
               str(path.parent / "NuGet.Config"), "--force-english-output", "--skip-duplicate", "--no-symbols"]
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "DOTNET_ROOT") if k in os.environ}
    env.update(DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_CLI_UI_LANGUAGE="en-US",
               DOTNET_GENERATE_ASPNET_CERTIFICATE="false", NUGET_API_KEY=key)
    try:
        result = process(command, cwd=path.parent, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return dict(started=True, exitCode=None, outcome="network", requests=[], httpCount=None, retryAfter=None)
    except OSError:
        return dict(started=False, exitCode=None, outcome="launch", requests=[], httpCount=None, retryAfter=None)
    return receipt(result.stdout, result.returncode, now())


def _starts(history):
    failed = {(e["runId"], e["sequence"], e["attempt"]) for e in history
              if e["event"] == "result" and e["started"] is False}
    # 崩溃后只有启动前记录时保守占用一个名额，报告仍须把实际启动列为未知。
    return [e for e in history if e["event"] == "start"
            and (e["runId"], e["sequence"], e["attempt"]) not in failed]


def unobserved(rows, *, retry=True):
    """按串行顺序保守计算缺尾部时仍可能发生的启动。已有 start 单独占额度。"""
    tails = {}
    cap = 1 + (len(BACKOFF) if retry else 0)
    for row in rows:
        run, event = row["runId"], row["event"]
        if event in ("open", "inspection"):
            if row.get("stage") != "step-skipped":
                tails[run] = {n: cap for n in row["selected"]}
        elif event == "stop":
            tails.pop(run, None)
        elif "sequence" in row:
            n = row["sequence"]
            remaining = tails[run]
            for earlier in tuple(remaining):
                if earlier < n:
                    remaining.pop(earlier)
            if event == "start":
                remaining[n] = max(0, cap - row["attempt"])
            elif event == "blocked" or event == "result" and row["outcome"] not in TRANSIENT:
                remaining.pop(n, None)
    return {run: {n: count for n, count in tail.items() if count} for run, tail in tails.items()}


def remaining_starts(history, grant, authorization_sha256):
    """同一许可的保守可用额度。缺失整个上传步骤的记录时无法证明剩余额度。"""
    rows = [row for row in history if row["authorizationSha256"] == authorization_sha256]
    if any(row["event"] == "inspection" and row["stage"] != "step-skipped" for row in rows):
        return None
    left = grant["maxStarts"] - len(_starts(rows))
    if grant["scope"]["target"] == PUBLIC:
        tails = unobserved(rows, retry="retry" in grant["actions"])
        left -= sum(sum(remaining.values()) for remaining in tails.values())
    return max(0, left)


class Batch:
    def __init__(self, raw, manifest_sha256, *, candidate, authorization, authorization_sha256, selection=None):
        self.manifest = version.read_main(raw, manifest_sha256, candidate=candidate)
        self.candidate = candidate
        self.scope = scope(self.manifest, manifest_sha256)
        self.authorization = authorization
        self.grant = check_grant(authorization, authorization_sha256, self.scope)
        self._grant_bytes = encode(self.grant)
        if selection is None:
            selection = Selection(manifest_sha256, tuple(p["sequence"] for p in self.scope["packages"]))
        self.selection = selection
        valid(isinstance(self.selection, Selection), "main.selection")
        self.selection.check(self.scope)
        self.binding = {k: self.scope[k] for k in ("target", "publisher", "batchId", "manifestSha256")}
        self.binding["authorizationSha256"] = authorization_sha256
        self.begin, self.end = (daily.timestamp(self.grant[k]).timestamp() for k in ("startsAt", "expiresAt"))

    def plan(self, history, *, preview=False):
        selected = self.selection
        known = batch_history(history, self.binding["manifestSha256"])
        if selected.history_sha256 is not None and not preview:
            require(digest(encode(known)) == selected.history_sha256, "main.staleHistory")
        accepted = {e["sequence"] for e in known if e["event"] == "result" and e["outcome"] == "accepted"}
        self.ready = set(selected.verified) | (accepted - set(selected.conflicts))
        self.pending = [p for p in self.manifest["packages"] if p["sequence"] in selected.selected
                        and p["sequence"] not in self.ready and p["sequence"] not in selected.conflicts]
        if not self.pending:
            return False
        require("push" in self.grant["actions"], "main.push")
        require(not known or selected.rerun, "main.explicitRerun")
        require(not selected.rerun or "rerun" in self.grant["actions"], "main.rerun")
        self.starts = _starts(history)
        self.left = remaining_starts(history, self.grant, self.binding["authorizationSha256"])
        require(self.left is not None, "main.history")
        self.resume = max((e["resumeAt"] for e in history if e["event"] == "result"
                           and any(q["status"] == 429 for q in e["requests"])), default=0)
        return True

    def guard(self, port):
        require(self.left > 0 and self.begin <= port.now() < self.end, "main.budget")
        port.active()
        require(digest(encode(self.manifest)) == self.binding["manifestSha256"]
                and digest(self.authorization) == self.binding["authorizationSha256"]
                and encode(self.grant) == self._grant_bytes, "main.drift")
        require(self.begin <= port.now() < self.end, "main.expired")

    def _archive(self, item):
        raw = read(self.candidate, item["path"], "main.archive")
        require(len(raw) == item["bytes"] and digest(raw) == item["sha256"], "main.archive")
        return self.candidate / item["path"]

    def run(self, port, emit):
        key, expiry = None, 0
        indexes = {p["packageId"]: p["sequence"] for p in self.manifest["packages"]}
        seen = {p["packageId"] for p in self.manifest["reuse"]}
        outcome, cause = "interrupted", "interrupted"
        try:
            emit("open", selected=self.selection.selected, rerun=self.selection.rerun)
            for item in self.manifest["packages"]:
                n = item["sequence"]
                if n in self.ready and all(q["packageId"] in seen for q in item["prerequisites"]):
                    seen.add(item["packageId"])
                if item not in self.pending:
                    continue
                missing = [indexes[q["packageId"]] for q in item["prerequisites"] if q["packageId"] not in seen]
                if missing:
                    emit("blocked", sequence=n, prerequisites=missing)
                    continue
                after = 0
                for attempt in range(1, len(BACKOFF) + 2):
                    cap = self.grant["windowLimit"]
                    times = sorted(e["at"] for e in self.starts)
                    until = max(self.resume, after, times[-cap] + WINDOW if len(times) >= cap else 0)
                    if until > port.now():
                        emit("wait", sequence=n, until=until)
                        require(until < self.end, "main.wait")
                        self.guard(port)
                        port.sleep(max(0, until - port.now()))
                        self.guard(port)
                        require(port.now() >= until, "main.wait")
                    path = self._archive(item)
                    if key is None or port.now() + 60 >= expiry:
                        self.guard(port)
                        key, expiry = port.exchange()
                        emit("exchange", expiresAt=expiry)
                    self.guard(port)
                    require(self._archive(item) == path, "main.path")
                    require(port.now() < min(self.end, expiry), "main.credential")
                    pos = dict(sequence=n, attempt=attempt)
                    self.starts.append(emit("start", **pos, **daily.key(item), sha256=item["sha256"]))
                    self.left -= 1
                    timeout = min(self.end, expiry) - port.now()
                    require(timeout > 0, "main.expired")
                    result = cli(path, key, min(timeout, 300), port.process, port.now)
                    reason = result["outcome"]
                    retry = reason in TRANSIENT and attempt <= len(BACKOFF) and "retry" in self.grant["actions"]
                    delay = result["retryAfter"]
                    if delay is None:
                        delay = BACKOFF[min(attempt, len(BACKOFF)) - 1]
                    throttled = any(q["status"] == 429 for q in result["requests"])
                    after = math.ceil(port.now()) + delay if retry or throttled else 0
                    if throttled:
                        self.resume = after
                    emit("result", **pos, **result, resumeAt=after)
                    require(reason not in {"denied", "launch"}, "main." + reason)
                    if reason == "accepted":
                        seen.add(item["packageId"])
                    if not retry:
                        break
            outcome = "finished" if all(p["packageId"] in seen for p in self.pending) else "incomplete"
            return outcome == "finished"
        except Blocked as error:
            # 动作失败时保留可重建的停止原因，异常正文不得进入回执。
            code = re.match(r"plan main\.([a-zA-Z]+) ", str(error))
            cause = code[1] if code and code[1] in STOP_REASONS else "blocked"
            raise
        finally:
            key = None
            emit("stop", outcome=outcome, reason=cause if outcome == "interrupted" else None)


class Isolated:
    """本地替身。只覆写虚拟时钟和进程结果即可演练，不提供真实启动分支。"""
    def __init__(self, now=None):
        self.clock = int(time.time()) if now is None else now

    def now(self):
        return self.clock

    def sleep(self, seconds):
        self.clock += seconds

    def active(self):
        pass

    def exchange(self):
        return "isolated", self.now() + 900

    def process(self, command, **options):
        endpoint = "https://www.nuget.org/api/v2/package"
        return subprocess.CompletedProcess(command, 0, f"PUT {endpoint}\nCreated {endpoint} 1ms")


def prepare_batch(inputs, pins, *, roots, authorization=None, authorization_sha256=None, selection=None):
    """控制端先核 B 原件。空计划不创建许可，已全部验明的范围不再进入作业。"""
    if inputs.keys() == version.PLAN:
        docs = version._confirmed_main(inputs, pins, roots)
        require(not docs["plan"]["upload"], "main.frozen")
        return None
    manifest = version.check_main(inputs, pins, roots=roots)
    if selection is not None:
        valid(isinstance(selection, Selection), "main.selection")
        selection.check(scope(manifest, pins["manifest"]))
        if len(selection.verified) == len(manifest["packages"]):
            return None
    return Batch(inputs["manifest"], pins["manifest"], candidate=roots["candidate"],
                 authorization=authorization, authorization_sha256=authorization_sha256, selection=selection)


def simulate(batch, *, state, port=None):
    if batch is None:
        return []
    require(batch.scope["target"] == "isolated", "main.isolated")
    daily.directories(dict(state=state, candidate=batch.candidate))
    if port is None:
        port = Isolated()
    valid(isinstance(port, Isolated), "main.isolated")
    run = uuid4().hex
    result = []

    def emit(event, **info):
        row = batch.binding | dict(event=event, at=port.now(), runId=run, **info)
        _save(state, row)
        result.append(row)
        return row

    with publish.exclusive(state):
        history = events(state)
        if not batch.plan(history):
            return []
        batch.guard(port)
        if not history and batch.selection.rerun:
            batch.resume = port.now() + WINDOW
        batch.run(port, emit)
    return result
