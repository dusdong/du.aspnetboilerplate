"""独立控制端调用的单次观察。工作流无此入口，无生产授权、写入控制分支或登记报告的实现。"""

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
import re
import subprocess
import time

from existing_106_proof import digest, exact, json_bytes, read, same, utc, write
import publish_106_stable as stable
import stable_106_hosted_check as hosted
import stable_106_issuer as issuer
import stable_106_preflight as preflight
import stable_106_probe as probe
import stable_106_recover as recover
from verify import ROOT, VerificationError, require


CONTROL = "verify-106-control"
FIELDS = "path head_sha run_attempt conclusion updated_at"
DISPATCH = "actions/workflows/verify-106-hosted-readonly.yml/dispatches"


@dataclass(frozen=True)
class Plan:
    """只从独立控制方取得。本地独占目录、前检原址及控制分支批准提交均不能由派发输入指定。"""

    root: Path
    before: Path
    scope: dict
    approval: str
    probe_before_sha256: str


def _pick(row, fields):
    return {k: row[k] for k in fields.split()}


def _hash(row):
    return digest(stable.encoded(row))


def inputs(scope):
    binding = scope["binding"]
    return dict(workflow_commit=binding["workflowCommit"], login_run=binding["loginRun"],
                draft_id=binding["draftId"], asset_id=binding["assetId"], nonce=scope["nonce"])


def commitment(scope, login_job):
    """核准方独立复算。控制引用只含非秘密校验信息，不含凭据、审批正文或前检原件。"""
    end = min(scope[k] for k in ("evidenceUntil", "verificationUntil", "exclusiveUntil"))
    record = dict(approvedAt=scope["approvedAt"], validUntil=end, scopeSha256=_hash(scope),
                  workflowSha256=scope["probeWorkflowSha256"], readerSha256=scope["readerSha256"],
                  loginJob=login_job, publishId=scope["publishId"], probeId=scope["probeId"], ghVersion=scope["ghVersion"],
                  ghOptions=scope["ghOptions"], **_pick(scope["budget"], "readMs requestMs"))
    request = dict(inputs=inputs(scope), repository=stable.oidc.REPO, actor=scope["actor"],
                   ref=scope["ref"], workflow=hosted.PROBE, **record)
    return record | dict(requestSha256=_hash(request))


def _get(path, timeout=10):
    return stable.oidc.github(path, timeout=timeout, include_status=True)


def _control(head, tip, expected, parent=None):
    for name, sha in (("main", head), (CONTROL, tip)):
        branch = _get(f"branches/{name}")
        require(branch["protected"] is True and branch["name"] == name and
                branch["commit"]["sha"] == stable.oidc.commit_sha(sha), "受保护引用已变")
    row = _get("git/commits/" + tip)
    ancestor, = row["parents"]
    require(row["sha"] == tip and (parent is None or ancestor["sha"] == parent), "控制引用历史错位")
    same(json_bytes(row["message"].encode()), expected, "独立控制记录冲突")


def _queue(scope):
    listed, _ = preflight.pages("actions/workflows", "workflows")
    paths = {p.relative_to(ROOT).as_posix() for p in (ROOT / ".github/workflows").glob("publish-*.y*ml")}
    workflows, publish, probes = {}, {}, {}
    tracked = [w for w in listed.values() if w["path"].startswith(".github/workflows/publish-")
               or w["path"] == hosted.PROBE]
    require(len(tracked) == len(paths)+1 and {w["path"] for w in tracked} == paths | {hosted.PROBE}, "队列不全")
    for workflow in tracked:
        path = workflow["path"]
        wid = stable.oidc.github_id(workflow["id"])
        if path in (hosted.PROBE, hosted.PUBLISH):
            key = "probeId" if path == hosted.PROBE else "publishId"
            require(wid == scope[key] and workflow["state"] == "active", "工作流身份或状态不符")
        if path != hosted.PROBE:
            workflows[path] = dict(id=wid, state=workflow["state"])
        rows, _ = preflight.pages(f"actions/workflows/{wid}/runs", "workflow_runs")
        for number, row in rows.items():
            require(number not in publish and number not in probes and row["path"] == path
                    and stable.oidc.github_id(row["workflow_id"]) == wid and row["status"] == "completed"
                    and type(row["conclusion"]) is str and row["conclusion"], "队列重复、未结束或来源冲突")
            (probes if path == hosted.PROBE else publish)[number] = _pick(row, FIELDS)
    return workflows, publish, probes


def _terminal(scope, number, path):
    endpoint = f"actions/runs/{number}"
    data = {}
    for key, suffix in (("first", "/attempts/1"), ("current", "")):
        row = _get(endpoint + suffix)
        data[key] = hosted._identity(scope, row, path, number) | _pick(row, "created_at updated_at")
    result = _get(endpoint + "/attempts/1/jobs")
    jobs = []
    for row in result["jobs"]:
        job = _pick(row, "id name run_id run_attempt head_sha status conclusion")
        same([job["run_id"], job["run_attempt"], job["head_sha"]],
             [int(number), 1, scope["binding"]["workflowCommit"]], "作业错绑")
        job["steps"] = [_pick(step, "name status conclusion" +
                       (" started_at completed_at" if step["name"] == stable.ISSUE_LOGIN else ""))
                       for step in row["steps"]]
        jobs.append(job)
    same(result["total_count"], len(jobs), "作业不全")
    data["jobs"] = jobs if path == hosted.PROBE else dict(total_count=len(jobs), jobs=jobs)
    return data


def _login(scope):
    release = stable.Release()
    number = scope["binding"]["loginRun"]
    data = _terminal(scope, number, hosted.PUBLISH)
    run, stop = hosted._terminal(scope, data, hosted.PUBLISH, number,
        stable.oidc.run_title(stable.login.MODE, batch=release.batch), hosted._second(scope["approvedAt"]))
    jobs = data["jobs"]
    facts = release.job_facts(jobs, "success", login_only=True)
    job, = [j for j in jobs["jobs"] if j["name"] == stable.login.MODE]
    names = ["Set up job", *stable.LOGIN_STEPS[:-1], stable.ISSUE_LOGIN, stable.LOGIN_STEPS[-1],
             "Post " + stable.CHECKOUT, "Complete job"]
    same([[step["name"], step["conclusion"]] for step in job["steps"]],
         [[name, "skipped" if name in (stable.EXCHANGE, stable.oidc.CHECK_STEP) else "success"] for name in names],
         "登录步骤不符")
    issue, = [s for s in job["steps"] if s["name"] == stable.ISSUE_LOGIN]
    ids = {str(hosted._number(j["id"], 1)) for j in jobs["jobs"]}
    require(len(ids) == 3 and number not in ids and hosted._second(run["created_at"])
            <= hosted._second(issue["started_at"]) <= hosted._second(issue["completed_at"]) <= stop,
            "登录时序或作业编号不符")
    return data, facts["jobId"], ids


def _success(job):
    # 独立观察端只读一次验证作业，不接触登录日志。另核 runner 启动时输出的权限与镜像。
    result = subprocess.run(["gh", "api", *issuer.log_options(), "--hostname", "github.com", "--method", "GET",
                             f"repos/{stable.oidc.REPO}/actions/jobs/{hosted._id(job)}/logs"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=45)
    require(result.returncode == 0, "验证作业日志不可读")
    rows = result.stdout.replace(b"\r\n", b"\n").split(b"\n")
    timestamp = rb"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z "
    lines = [re.sub(timestamp, b"", row).strip(b" ") for row in rows]
    def group(name):
        start, = [i for i, row in enumerate(lines) if row == b"##[group]" + name]
        return lines[start+1:lines.index(b"##[endgroup]", start+1)]
    permissions = group(b"GITHUB_TOKEN Permissions")
    require(sorted(permissions) in ([b"Actions: read", b"Contents: read"],
                                   [b"Actions: read", b"Contents: read", b"Metadata: read"])
            and [x for x in group(b"Runner Image") if x.startswith(b"Image:")] == [b"Image: ubuntu-24.04"],
            "运行镜像或权限不等价")
    marker = probe.MARKER.encode()
    require(result.stdout.count(marker) == 1, "成功摘要缺失或重复")
    row, = [raw for raw in rows if marker in raw]
    match = re.fullmatch(timestamp + marker + rb"([ -~]+)", row)
    require(match, "成功行有非法字符")
    data = json_bytes(match[1])
    exact(data, "summary read environment")
    require(probe.line(data).encode() == marker + match[1], "成功行编码不符")
    return data


class Observation:
    def __init__(self, control):
        self.control = control
        self.plan = plan = control.approved()
        require(isinstance(plan, Plan) and plan.root.is_absolute() and plan.root == plan.root.resolve(strict=True)
                and plan.root.is_dir(), "独立登记目录无效")
        self.scope = scope = plan.scope
        exact(scope, "binding beforeSha256 nonce actor ref executionGitlinks readerSha256 publishWorkflowSha256 "
                     "probeWorkflowSha256 probePath publishId probeId probeName probeJobName probeSteps ghVersion "
                     "ghOptions approvedAt evidenceUntil verificationUntil exclusiveUntil budget")
        self.binding = binding = scope["binding"]
        self.head = binding["workflowCommit"]
        self.number = binding["loginRun"]
        self.budget = budget = scope["budget"]
        exact(budget, "attempts requestMs titleMs readMs reserveMs")
        for value in budget.values():
            hosted._number(value, 1)
        self.worst = timedelta(milliseconds=budget["titleMs"] + budget["readMs"] + budget["reserveMs"])
        self.until = min(hosted._second(scope[k]) for k in ("evidenceUntil","verificationUntil","exclusiveUntil"))
        self.last = hosted._second(scope["approvedAt"])
        self.ns = time.monotonic_ns()
        self.scope_hash = _hash(scope)
        require(self.worst < timedelta(seconds=180) and self.last + self.worst < self.until
                and hosted._id(scope["probeId"]) != hosted._id(scope["publishId"])
                and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", scope["ghVersion"])
                and scope["ghOptions"] in ([], ["--allow-escape-sequences"])
                and scope["probeName"] == probe.NAME and scope["probeSteps"] == probe.STEPS
                and scope["probeJobName"] == probe.JOB and scope["probePath"] == hosted.PROBE
                and scope["actor"] == stable.oidc.OWNER and scope["ref"] == "refs/heads/main"
                and stable.hosted.valid_intent(scope["nonce"]) and binding["fileName"] == hosted.FILE
                and scope["executionGitlinks"] == stable.login.EXECUTION_GITLINKS
                and scope["readerSha256"] == recover.fingerprint()
                and scope["probeWorkflowSha256"] == digest((ROOT / hosted.PROBE).read_bytes())
                and scope["publishWorkflowSha256"] == digest((ROOT / hosted.PUBLISH).read_bytes()) ==
                "78ade4600eb30c8f5280f0adb017afd6340ad98faca4c97de3bbb63eab1d55af", "入口、窗口或范围漂移")
        release = stable.Release()
        same(release.historical_approval(binding), binding, "定稿范围不符")
        release.workflow_transition(binding)
        raw = read(plan.before, scope["beforeSha256"])
        self.before = before = json_bytes(raw)
        require(raw == stable.encoded(before) and before["actionsAllowed"] is False, "前检原件不符")
        same(before["scope"]["fields"], _pick(binding, "fileName tagCommit tagObject draftId assetId workflowCommit"),
             "前检件键漂移")

    def stamp(self):
        current = hosted._now(self.control.clock, self.control.revoked)
        ns = time.monotonic_ns()
        require(current >= self.last and ns >= self.ns and current + self.worst < self.until
                and self.scope_hash == _hash(self.scope), "时钟回退、范围变动或余量不足")
        self.last, self.ns = current, ns
        return current, ns

    def advance(self, parent, record):
        self.stamp()
        tip = self.control.advance(parent, record)
        _control(self.head, tip, record, parent)
        self.stamp()
        return tip

    def dispatch(self, approved, used):
        key = approved["requestSha256"]
        _control(self.head, self.plan.approval, approved)
        claim = self.advance(self.plan.approval, dict(consumed=key))
        request = dict(ref="main", inputs=inputs(self.scope))
        budget = self.budget
        timeout = budget["requestMs"]/1000
        start, zero = self.stamp()
        result = self.control.dispatch(DISPATCH, "POST", request, timeout=timeout)
        returned, ns = self.stamp()
        returned_ns = ns-zero
        run = str(hosted._number(result["workflow_run_id"], 1))
        require(run not in used and hosted._ms(ns-zero) <= budget["requestMs"]
                and returned-start <= timedelta(seconds=timeout), "派发编号冲突或超时")
        bound = dict(request=key, run=run)
        write(self.plan.root / ("returned-" + key), stable.encoded(bound))
        tip = self.advance(claim, bound)
        endpoint = "actions/runs/" + run
        rows = []
        previous = None
        for index in range(budget["attempts"]):
            pair = {}
            complete = True
            for which, suffix in (("first", "/attempts/1"), ("current", "")):
                begin, ns = self.stamp()
                remaining = budget["titleMs"]/1000 - max((begin-start).total_seconds(), (ns-zero)/1e9)
                require(remaining > 0, "标题超时")
                row = _get(endpoint + suffix, min(timeout, remaining))
                identity = hosted._identity(self.scope, row, hosted.PROBE, run)
                matched = hosted._active(identity, "Verify 106 item 10 " + self.scope["nonce"], probe.NAME, previous)
                previous = identity
                complete = complete and matched
                end, last = self.stamp()
                require(max((end-begin).total_seconds(), (last-ns)/1e9) <= min(timeout, remaining), "标题超时")
                pair[which] = dict(startNs=ns-zero, endNs=last-zero, startedAt=begin.isoformat(),
                                   completedAt=end.isoformat(), identity=identity)
            rows.append(pair)
            if complete:
                title = dict(dispatchRun=run, dispatchedAt=start.isoformat(), returnedAt=returned.isoformat(),
                             returnedNs=returned_ns, samples=rows)
                return title, tip, bound
            if not matched and index+1 < budget["attempts"]:
                time.sleep(2)
        raise VerificationError("非终态标题未匹配")

    def terminal(self, run, previous):
        endpoint = "actions/runs/" + run
        title = "Verify 106 item 10 " + self.scope["nonce"]
        started = self.ns
        for _ in range(150):
            self.stamp()
            require(self.ns-started < 300*10**9, "等待首次终态超时")
            row = hosted._identity(self.scope, _get(endpoint), hosted.PROBE, run)
            if row["status"] == "completed":
                require(row["display_title"] == title and row["conclusion"] == "success", "验证运行失败")
                data = _terminal(self.scope, run, hosted.PROBE)
                hosted._terminal(self.scope, data, hosted.PROBE, run, title, self.stamp()[0])
                return data
            hosted._active(row, title, probe.NAME, previous)
            previous = row
            time.sleep(2)
        raise VerificationError("未取得首次终态")

    def collect(self):
        scope = self.scope
        plan = self.plan
        require(self.control.revoked() is False and not (plan.root / "observation").exists(), "禁止重用观察目录")
        # 独占本地许可后才能读取外部事实。控制端另以批准提交做不可回退的原子占用。
        write(plan.root / ("used-" + scope["nonce"]), stable.encoded(dict(scopeSha256=self.scope_hash)))
        self.stamp()
        stable.login.check_main(self.head)
        workflows, after, prior = _queue(scope)
        login, login_job, ids = _login(scope)
        require(utc(self.before["observedAt"]) <= utc(login["current"]["created_at"])
                and _hash(prior) == plan.probe_before_sha256 and not set(after) & set(prior), "队列或登录时序异常")
        before = after.copy()
        same(before.pop(self.number), _pick(login["current"], FIELDS), "新增登录不符")
        same(self.before["queue"], dict(workflows=workflows, priorRuns=len(before), priorRunsSha256=_hash(before)),
             "前检发布队列漂移")
        approved = commitment(scope, login_job)
        title, tip, bound = self.dispatch(approved, ids | set(after) | set(prior))
        run = title["dispatchRun"]
        data = self.terminal(run, title["samples"][-1]["current"]["identity"])
        job, = data["jobs"]
        number = str(hosted._number(job["id"], 1))
        require(number not in (ids | set(after) | set(prior) | {run}), "验证作业编号冲突")
        same(job, dict(id=int(number), run_id=int(run), run_attempt=1, head_sha=self.head, name=probe.JOB,
             status="completed", conclusion="success", steps=[
                 dict(name=name, status="completed", conclusion="success") for name in probe.STEPS]), "验证步骤不符")
        self.stamp()
        _control(self.head, tip, bound)
        success = _success(number)
        data.update(environment=success["environment"], read=success["read"], summaries=[success["summary"]])
        event = success["summary"]["eventSha256"]
        require(re.fullmatch("[a-f0-9]{64}", event), "事件摘要无效")
        same(_login(scope)[0], login, "登录元数据漂移")
        current, published, probes = _queue(scope)
        same([current, published], [workflows, after], "发布队列漂移")
        queues = dict(workflows=workflows, before=before, after=after, probeBefore=prior, probeAfter=probes)
        _control(self.head, tip, bound)
        observed = self.stamp()[0].replace(microsecond=0)
        # 此处只核观测结果。HostedPin 的信任来自后续独立登记，后检另取登录事件作交叉验证。
        path = plan.root / "observation"
        pin = hosted.HostedPin(path, "", "", scope, run, number)
        hosted._scope(pin, self.binding, scope["beforeSha256"])
        identity, terminal, read_ms, start, end = hosted._probe(pin, data, event, login_job, observed)
        title_ms, matched = hosted._titles(pin, title, identity, terminal)
        hosted._queues(pin, queues, login["current"], identity, self.before["queue"],
                       dict(workflows=workflows, priorRuns=len(after), priorRunsSha256=_hash(after)), observed)
        require(utc(title["dispatchedAt"]) <= start and max(matched, end) <= observed, "观察时序冲突")
        report = dict(schemaVersion=1, scope="106-item10-hosted-readonly", actionsAllowed=False,
                      workflowCommit=self.head, fileName=hosted.FILE, uploadSha256=self.binding["uploadSha256"],
                      beforeSha256=scope["beforeSha256"], loginRun=self.number, probeRun=run, probeJob=number,
                      nonce=scope["nonce"], titleMs=title_ms, readMs=read_ms,
                      observedAt=observed.strftime("%Y-%m-%dT%H:%M:%SZ"),
                      validUntil=self.until.strftime("%Y-%m-%dT%H:%M:%SZ"))
        path.mkdir(mode=0o700)
        references = {}
        for name, document in zip(hosted.FILES, (scope, title, data, login | dict(eventSha256=event), queues),
                                  strict=True):
            raw = stable.encoded(document)
            references[name] = dict(bytes=len(raw), sha256=write(path / name, raw))
        report["evidenceSha256"] = write(path / "evidence.json", stable.encoded(dict(references=references)))
        _control(self.head, tip, bound)
        self.stamp()
        require({p.name for p in path.iterdir()} == {*hosted.FILES, "evidence.json"}, "证据目录出现额外文件")
        write(path / "hosted.json", stable.encoded(report))
        return path


def observe(control):
    """仅由独立观察进程调用。来源和远程写权由外部提供，失败不退还额度。"""
    try:
        with probe.quiet():
            return Observation(control).collect()
    except Exception:
        raise VerificationError("托管观察中止，只能核查原次记录") from None
