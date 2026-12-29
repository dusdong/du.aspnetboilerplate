"""原批第 10 件恢复侧只读复核。独立登记和后检事实由上层提供，本模块不建立信任。"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import re
import subprocess
import time

from existing_106_proof import digest, exact, json_bytes, read as original, same, utc
import publish_106_stable as stable
import r5_oidc as oidc
import stable_106_issuer as issuer
from verify import ROOT, VerificationError, require


FILE = "Du.Abp.HangFire.AspNetCore.0.2.0.snupkg"
PUBLISH = stable.login.WORKFLOW
PROBE = ".github/workflows/verify-106-hosted-readonly.yml"
GENERIC = "Framework 10.6 预发布 NuGet"
FILES = ("scope.json", "title.json", "probe.json", "login.json", "queues.json")
ACTIVE = issuer.ACTIVE
MS = 1_000_000


@dataclass(frozen=True)
class HostedPin:
    """仅从调用参数及证据目录之外的受信登记取得，撤销状态每次另查。"""

    directory: Path
    hosted_sha256: str
    evidence_sha256: str
    scope: dict
    probe_run: str
    probe_job: str


def _id(value):
    require(type(value) is str and oidc.github_id(value) == value, "编号不符")
    return value


def _number(value, minimum=0):
    require(type(value) is int and value >= minimum, "数值不符")
    return value


def _second(value):
    require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value), "UTC 格式不符")
    return utc(value)


def _ms(ns):
    return (_number(ns) + MS - 1) // MS


def _hash(value):
    return digest(stable.encoded(value))


def _expect(actual, expected):
    same(actual, expected, "托管观察与核定事实不符")


def _load(path, pin, size=None):
    raw = original(path, pin)
    value = json_bytes(raw)
    require(raw == stable.encoded(value) and (size is None or len(raw) == _number(size, 1)), "原件编码或长度不符")
    return value


def _bundle(pin):
    root = pin.directory
    require(root.is_absolute() and root.resolve(strict=True) == root and
            {p.name for p in root.iterdir()} == {*FILES, "hosted.json", "evidence.json"}, "托管目录不符")
    report = _load(root / "hosted.json", pin.hosted_sha256)
    evidence = _load(root / "evidence.json", pin.evidence_sha256)
    exact(evidence, "references")
    refs = evidence["references"]
    exact(refs, " ".join(FILES))
    docs = {}
    for name in FILES:
        ref = refs[name]
        exact(ref, "bytes sha256")
        docs[name] = _load(root / name, ref["sha256"], ref["bytes"])
    require(len({v["sha256"] for v in refs.values()}) == len(FILES), "原件重复")
    _expect(docs["scope.json"], pin.scope)
    return report, docs


def _scope(pin, binding, before):
    s = pin.scope
    exact(s, "binding beforeSha256 nonce actor ref executionGitlinks readerSha256 publishWorkflowSha256 "
             "probeWorkflowSha256 probePath publishId probeId probeName probeJobName probeSteps ghVersion ghOptions "
             "approvedAt evidenceUntil verificationUntil exclusiveUntil budget")
    release = stable.Release()
    expected = release.historical_approval(binding)
    _expect({k: binding[k] for k in expected}, expected)
    _expect(s["binding"], expected)
    release.workflow_transition(expected)
    _expect(s["executionGitlinks"], stable.login.EXECUTION_GITLINKS)
    require(expected["fileName"] == FILE and expected["sequence"] == 10 and s["actor"] == oidc.OWNER
            and s["ref"] == "refs/heads/main" and s["probePath"] == PROBE and s["beforeSha256"] == before
            and stable.hosted.valid_intent(s["nonce"]) and _id(s["publishId"]) != _id(s["probeId"])
            and len({_id(pin.probe_run), _id(pin.probe_job), expected["loginRun"]}) == 3, "托管限定范围不符")
    for key in ("beforeSha256", "readerSha256", "publishWorkflowSha256", "probeWorkflowSha256"):
        require(re.fullmatch("[a-f0-9]{64}", s[key]), "摘要不符")
    require(s["publishWorkflowSha256"] == "78ade4600eb30c8f5280f0adb017afd6340ad98faca4c97de3bbb63eab1d55af"
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", s["ghVersion"])
            and s["ghOptions"] in ([], ["--allow-escape-sequences"]), "读取环境不符")
    steps = s["probeSteps"]
    require(type(steps) is list and steps and len(set(steps)) == len(steps)
            and all(type(x) is str and x.strip() and x.isprintable() for x in [s["probeName"], s["probeJobName"], *steps])
            and s["probeName"] != "Verify 106 item 10 " + s["nonce"], "验证工作流名称或步骤不符")
    budget = s["budget"]
    exact(budget, "attempts requestMs titleMs readMs reserveMs")
    for value in budget.values():
        _number(value, 1)
    worst = budget["titleMs"] + budget["readMs"] + budget["reserveMs"]
    until = min(_second(s[k]) for k in ("evidenceUntil", "verificationUntil", "exclusiveUntil"))
    require(worst < 60 * 3000 and _second(s["approvedAt"]) + timedelta(milliseconds=worst) < until,
            "缺少写前复验时间")
    return release, until, timedelta(milliseconds=worst)


def _identity(s, run, path, number):
    return issuer.run_identity(run, number, s["binding"]["workflowCommit"], path,
                               s["publishId" if path == PUBLISH else "probeId"])


def _active(run, title, generic, previous):
    require(run["conclusion"] is None and run["status"] in ACTIVE, "首次运行已终止或状态不明")
    # 两次 GET 及相邻轮次之间可以推进。精确标题一旦出现，后续不得退回通用标题。
    if previous is not None:
        require(ACTIVE.index(run["status"]) >= ACTIVE.index(previous["status"])
                and (previous["display_title"] != title or run["display_title"] == title), "状态或标题回退")
    if run["display_title"] == title:
        return True
    require(run["display_title"] == generic and run["status"] == "queued", "标题或排队状态不符")
    return False


def _terminal(s, data, path, number, title, deadline):
    run = data["first"]
    expected = _identity(s, run, path, number) | dict(display_title=title, status="completed", conclusion="success",
                                                     created_at=run["created_at"])
    # 两个端点各自更新。关键步骤须落入两段时间的交集，队列只与当前运行比对。
    created = _second(run["created_at"])
    end = deadline
    for item in (run, data["current"]):
        _expect(item, expected | dict(updated_at=item["updated_at"]))
        updated = _second(item["updated_at"])
        require(created <= updated <= deadline, "运行时序不符")
        end = min(end, updated)
    return data["current"], end


def _titles(pin, data, run, terminal):
    s = pin.scope
    budget = s["budget"]
    exact(data, "dispatchRun dispatchedAt returnedAt returnedNs samples")
    rows = data["samples"]
    require(data["dispatchRun"] == pin.probe_run and type(rows) is list and 1 <= len(rows) <= budget["attempts"],
            "派发号或观测次数不符")
    start = utc(data["dispatchedAt"])
    last = utc(data["returnedAt"])
    end_ns = _number(data["returnedNs"])
    require(_second(s["approvedAt"]) <= start and start.replace(microsecond=0) <= _second(run["created_at"]) <= last
            and timedelta(0) <= last - start <= timedelta(milliseconds=budget["requestMs"])
            and _ms(end_ns) <= budget["requestMs"],
            "验证派发时序不符")
    previous = None
    for index, row in enumerate(rows):
        exact(row, "first current")
        complete = True
        for which in ("first", "current"):
            sample = row[which]
            exact(sample, "startNs endNs startedAt completedAt identity")
            start_ns = _number(sample["startNs"])
            now = utc(sample["startedAt"])
            require(end_ns <= start_ns and last <= now, "标题观测时钟倒退")
            end_ns = _number(sample["endNs"])
            last = utc(sample["completedAt"])
            require(_ms(end_ns - start_ns) <= budget["requestMs"]
                    and timedelta(0) <= last - now <= timedelta(milliseconds=budget["requestMs"])
                    and last >= _second(run["created_at"]), "标题请求时限不符")
            identity = sample["identity"]
            _expect(identity, _identity(s, identity, PROBE, pin.probe_run))
            matched = _active(identity, run["display_title"], s["probeName"], previous)
            complete = complete and matched
            previous = identity
        require(complete == (index == len(rows) - 1), "标题首个完整匹配时点不符")
    require(_ms(end_ns) <= budget["titleMs"] and last - start <= timedelta(milliseconds=budget["titleMs"])
            and last < terminal + timedelta(seconds=1), "标题观测超时")
    return _ms(end_ns), last


def _login(s, data, login, title, release):
    exact(data, "first current jobs eventSha256")
    binding = s["binding"]
    title_text = oidc.run_title(stable.login.MODE, batch=release.batch)
    run, terminal = _terminal(s, data, PUBLISH, binding["loginRun"], title_text, _second(s["approvedAt"]))
    jobs = data["jobs"]
    exact(jobs, "jobs total_count")
    _expect(jobs["total_count"], 3)
    facts = release.job_facts(jobs, "success", login_only=True)
    ids = set()
    issue = None
    for job in jobs["jobs"]:
        exact(job, "id name status conclusion steps run_id run_attempt head_sha")
        ids.add(str(_number(job["id"], 1)))
        _expect([job["run_id"], job["run_attempt"], job["head_sha"]], [run["id"], 1, run["head_sha"]])
        if job["name"] == stable.login.MODE:
            steps = job["steps"]
            _expect([step["name"] for step in steps],
                    ["Set up job", *stable.LOGIN_STEPS[:-1], stable.ISSUE_LOGIN, stable.LOGIN_STEPS[-1],
                     "Post " + stable.CHECKOUT, "Complete job"])
            for step in steps:
                if step["name"] == stable.ISSUE_LOGIN:
                    exact(step, "name status conclusion started_at completed_at")
                    issue = step
                else:
                    exact(step, "name status conclusion")
                expected = "skipped" if step["name"] in (stable.EXCHANGE, oidc.CHECK_STEP) else "success"
                require(step["conclusion"] == expected, "登录步骤结果不符")
    require(len(ids) == 3 and issue and _second(run["created_at"]) <= _second(issue["started_at"])
            <= _second(issue["completed_at"]) <= terminal
            and _second(s["approvedAt"]) <= utc(title["dispatchedAt"]), "登录作业或时序冲突")
    event = login["issuer"]["event"]
    claim = issuer.check(event, binding, "login", facts["jobId"], issue["started_at"], issue["completed_at"])
    _expect(login, facts | dict(issuer=claim))
    require(data["eventSha256"] == _hash(event) and utc(event["completedAt"]) <= _second(s["approvedAt"]),
            "登录事件或时序不符")
    return run, ids


def _probe(pin, data, event_sha, login_job, observed):
    s = pin.scope
    exact(data, "first current jobs environment read summaries")
    run, terminal = _terminal(s, data, PROBE, pin.probe_run, "Verify 106 item 10 " + s["nonce"], observed)
    _expect(data["jobs"], [dict(id=int(pin.probe_job), name=s["probeJobName"], run_id=run["id"],
                                run_attempt=1, head_sha=run["head_sha"],
                                status="completed", conclusion="success", steps=[
                                    dict(name=name, status="completed", conclusion="success") for name in s["probeSteps"]])])
    _expect(data["environment"], dict(checkout=run["head_sha"], workflowCommit=run["head_sha"],
            remoteHead=run["head_sha"], image="ubuntu-24.04", token="GITHUB_TOKEN",
            permissions={"actions": "read", "contents": "read"}, readerSha256=s["readerSha256"],
            workflowSha256=s["probeWorkflowSha256"], ghVersion=s["ghVersion"], ghOptions=s["ghOptions"]))
    timing = data["read"]
    exact(timing, "startedAt completedAt startNs endNs logRequests")
    start, end = utc(timing["startedAt"]), utc(timing["completedAt"])
    elapsed = _ms(_number(timing["endNs"]) - _number(timing["startNs"]))
    limit = s["budget"]["readMs"]
    require(_second(run["created_at"]) <= start <= end < terminal + timedelta(seconds=1)
            and elapsed <= limit and end - start <= timedelta(milliseconds=limit), "跨运行读取时间不符")
    request, = timing["logRequests"]
    exact(request, "jobId method status startNs endNs")
    _expect([request["jobId"], request["method"], request["status"]], [login_job, "GET", 200])
    require(timing["startNs"] <= _number(request["startNs"]) <= _number(request["endNs"]) <= timing["endNs"]
            and _ms(request["endNs"] - request["startNs"]) <= s["budget"]["requestMs"], "日志读取超限")
    _expect(data["summaries"], [dict(marker="STABLE106_HOSTED", probeRun=pin.probe_run, probeJob=pin.probe_job,
            nonce=s["nonce"], loginRun=s["binding"]["loginRun"], eventSha256=event_sha, readMs=elapsed)])
    return run, terminal, elapsed, start, end


def _queues(pin, data, login, probe, before, after, observed):
    exact(data, "workflows before after probeBefore probeAfter")
    workflows = data["workflows"]
    paths = {str(p.relative_to(ROOT)) for p in (ROOT / ".github/workflows").glob("publish-*.y*ml")}
    require(set(workflows) == paths and PUBLISH in paths and PROBE not in paths, "发布队列范围不符")
    ids = {_id(pin.scope["probeId"])}
    for path, row in workflows.items():
        exact(row, "id state")
        require(_id(row["id"]) not in ids and type(row["state"]) is str and row["state"], "工作流重复或状态缺失")
        ids.add(row["id"])
    _expect(workflows[PUBLISH], dict(id=pin.scope["publishId"], state="active"))
    fields = "path head_sha run_attempt conclusion updated_at"

    def added(prior, current, run, allowed):
        key = str(run["id"])
        require(type(prior) is dict and key not in prior, "运行并非新增")
        _expect(current, prior | {key: {k: run[k] for k in fields.split()}})
        for number, item in current.items():
            _id(number)
            exact(item, fields)
            oidc.commit_sha(item["head_sha"])
            _number(item["run_attempt"], 1)
            require(item["path"] in allowed and type(item["conclusion"]) is str and item["conclusion"]
                    and _second(item["updated_at"]) <= observed, "队列记录不完整")
        return set(current)

    publish_ids = added(data["before"], data["after"], login, paths)
    probe_ids = added(data["probeBefore"], data["probeAfter"], probe, {PROBE})
    require(not publish_ids & probe_ids, "验证混入发布记录")
    # 与 preflight.queues(head, None, check) 的完整队列比对，后检也不减掉登录。
    for key, actual in (("before", before), ("after", after)):
        rows = data[key]
        _expect(actual, dict(workflows=workflows, priorRuns=len(rows), priorRunsSha256=_hash(rows)))


def _verify(pin, binding, before_sha256, login, before_queue, after_queue):
    report, docs = _bundle(pin)
    release, until, worst = _scope(pin, binding, before_sha256)
    observed = _second(report["observedAt"])
    login_run, ids = _login(pin.scope, docs["login.json"], login, docs["title.json"], release)
    require(not ids & {binding["loginRun"], pin.probe_run, pin.probe_job}, "作业与运行号重复")
    probe_run, terminal, read_ms, start, end = _probe(
        pin, docs["probe.json"], docs["login.json"]["eventSha256"], login["jobId"], observed)
    title_ms, matched = _titles(pin, docs["title.json"], probe_run, terminal)
    _queues(pin, docs["queues.json"], login_run, probe_run, before_queue, after_queue, observed)
    require(utc(docs["title.json"]["dispatchedAt"]) <= start
            and max(matched, end) <= observed
            and observed + worst < until, "观察时序或余量不符")
    _expect(report, dict(schemaVersion=1, scope="106-item10-hosted-readonly", actionsAllowed=False,
            workflowCommit=binding["workflowCommit"], fileName=FILE, uploadSha256=binding["uploadSha256"],
            beforeSha256=before_sha256, loginRun=binding["loginRun"], probeRun=pin.probe_run, probeJob=pin.probe_job,
            nonce=pin.scope["nonce"], titleMs=title_ms, readMs=read_ms, observedAt=report["observedAt"],
            validUntil=until.strftime("%Y-%m-%dT%H:%M:%SZ"), evidenceSha256=pin.evidence_sha256))
    return report, observed, until, worst


def replay_hosted(pin, binding, *, before_sha256, login, before_queue, after_queue):
    """用原后检快照核历史。无当前准入结论，过期或已撤销后仍可复核。"""
    try:
        _verify(pin, binding, before_sha256, login, before_queue, after_queue)
    except Exception:
        raise VerificationError("托管历史观察不完整或冲突") from None


def _now(clock, revoked):
    current = clock()
    require(isinstance(current, datetime) and current.utcoffset() == timedelta(0), "缺可信 UTC")
    require(revoked() is False, "独立登记已撤销或不明")
    return current


def verify_hosted(pin, binding, *, before_sha256, login, before_queue, after_queue, clock, revoked):
    """以独立后检及实时撤销和可信时钟核对。返回的报告只供另审。"""
    reason = "托管复验时钟或撤销状态不符"
    try:
        start = _now(clock, revoked)
        reason = "托管原件、绑定、登录、队列或观测时限不符"
        report, observed, until, worst = _verify(pin, binding, before_sha256, login, before_queue, after_queue)
        reason = "托管复验已撤销、时钟回退或余量不足"
        end = _now(clock, revoked)
        require(observed <= start <= end and end + worst < until, "时序或余量不符")
        return report
    except Exception:
        raise VerificationError(reason) from None


def wait_identity(binding, dispatched, pin, *, started_ns, started_at, clock, revoked, read, samples=None):
    """仅在本件已复核并登记派发返回号后调用。开始时刻在派发前取得，read 仅支持 GET。"""
    reason = "派发绑定不符"
    try:
        report, docs = _bundle(pin)
        s = docs["scope.json"]
        release, until, worst = _scope(pin, binding, report["beforeSha256"])
        number = str(_number(dispatched["workflow_run_id"], 1))
        intent = binding["intent"]
        used = {binding["loginRun"], pin.probe_run, pin.probe_job, *docs["queues.json"]["before"],
                *docs["queues.json"]["probeBefore"], *(str(j["id"]) for j in docs["login.json"]["jobs"]["jobs"])}
        require(number == binding["runId"] and number not in used
                and stable.hosted.valid_intent(intent) and intent != s["nonce"], reason)
        title = oidc.run_title(stable.MODE, intent, release.batch)
        endpoint = f"actions/runs/{number}"
        budget = s["budget"]
        limit = budget["titleMs"]
        request = budget["requestMs"]
        last_ns = _number(started_ns)
        last = started_at
        require(last.utcoffset() == timedelta(0) and _second(report["observedAt"]) <= last
                and last + worst < until, "派发时限不符")

        def checkpoint():
            nonlocal last, last_ns, reason
            reason = "派发复核已撤销、时钟回退或预算不足"
            now = _now(clock, revoked)
            ns = time.monotonic_ns()
            require(ns >= last_ns and now >= last, reason)
            last, last_ns = now, ns
            remaining = min((limit * MS - (ns - started_ns)) / 1e9,
                            (started_at + timedelta(milliseconds=limit) - now).total_seconds(),
                            (until - now - timedelta(milliseconds=budget["readMs"] + budget["reserveMs"])).total_seconds())
            require(remaining > 0, reason)
            return remaining

        previous = None
        for index in range(budget["attempts"]):
            complete = True
            for which, path in (("first", endpoint + "/attempts/1"), ("current", endpoint)):
                timeout = min(checkpoint(), request / 1000)
                begin, ns = last, last_ns
                reason = "首次身份读取失败"
                run = read(path, timeout=timeout, include_status=True)
                checkpoint()
                require(last_ns - ns <= request * MS and last - begin <= timedelta(milliseconds=request), reason)
                reason = "首次或当前身份、标题、状态不符"
                actual = _identity(s, run, PUBLISH, number)
                matched = _active(actual, title, GENERIC, previous)
                previous = actual
                complete = complete and matched
                if samples is not None:
                    samples.append(dict(round=index+1, which=which, status=actual["status"],
                                        titleClass="exact" if matched else "generic",
                                        startedAt=begin.isoformat(), completedAt=last.isoformat(),
                                        startNs=ns-started_ns, endNs=last_ns-started_ns))
            remaining = checkpoint()
            if complete:
                return actual
            if matched:
                # 仅第二次 GET 已精确。立即复核完整一轮，沿用原轮数和时限。
                continue
            if index + 1 < budget["attempts"] and remaining > 2:
                time.sleep(2)
            else:
                break
    except (subprocess.TimeoutExpired, TimeoutError):
        raise VerificationError("首次身份读取超时") from None
    except Exception:
        # 传输、时钟及外部登记错误可能携带原始响应，不传播异常文本。
        raise VerificationError(reason) from None
    raise VerificationError("首次运行排队超限")
