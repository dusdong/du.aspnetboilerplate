"""第十件托管只读作业。仅已核准的工作流引导程序调用 emit。"""

from contextlib import contextmanager
from datetime import timedelta
import json
import os
import re
import subprocess
import sys
import time

from existing_106_proof import digest, exact, now, same, utc
import publish_106_stable as stable
import stable_106_hosted_check as hosted
import stable_106_issuer as issuer
import stable_106_recover as recover
from verify import ROOT, VerificationError, require


NAME = "10.6 第十件托管只读验证"
JOB = "verify"
STEPS = ["Set up job", "核实独立范围及首次运行", "检出获准提交", "单次复核登录", "Post 检出获准提交", "Complete job"]
MARKER = "STABLE106_HOSTED "
PERMISSIONS = dict(actions="read", contents="read")
DIAGNOSTICS = {
    "无法核实作业日志读取方式": "工具能力不足",
    "托管作业日志读取超时": "请求超时",
    "托管作业日志不可读：gh 非零退出": "gh 非零退出",
    "日志响应状态不明": "响应状态不明",
    "作业证据缺失或不唯一": "标记缺失或重复",
    "目标行时间、标记或字符不符": "标记格式不符",
    "签发事件错绑": "签发绑定冲突",
    "签发事件时点不符": "签发时序冲突",
    "交换、作业或签发时序不符": "签发时序冲突",
}


def line(data):
    return MARKER + json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":"))


class Log:
    """只在同次登录解析中接受一次原作业 GET，发出前紧邻复核控制引用。"""

    def __init__(self, approval, live):
        self.approval = approval
        self.live = live
        self.used = False
        self.requests = []

    def before(self, job):
        require(not self.used and job == self.approval["loginJob"], "签发事件错绑")
        self.used = True
        self.live()

    def after(self, job, status, start, end):
        require(status == 200 and hosted._ms(end-start) <= self.approval["requestMs"], "日志响应状态不明")
        self.requests.append(dict(method="GET", jobId=job, status=status, startNs=start, endNs=end))


def _environment(approval, head):
    version = subprocess.run(["gh", "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
    match = re.match(rb"gh version (\d+\.\d+\.\d+)(?: |\n)", version.stdout)
    require(version.returncode == 0 and match and os.environ["ImageOS"] == "ubuntu24"
            and os.environ["RUNNER_ENVIRONMENT"] == "github-hosted", "无法核实作业日志读取方式")
    cli = match[1].decode()
    options = list(issuer.log_options(include_status=True))
    same([cli, options], [approval["ghVersion"], approval["ghOptions"]], "无法核实作业日志读取方式")
    reader = recover.fingerprint()
    workflow = digest((ROOT / hosted.PROBE).read_bytes())
    checkout = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    remote = stable.login.check_main(head)
    require(checkout == os.environ["GITHUB_WORKFLOW_SHA"] == remote == head
            and reader == approval["readerSha256"] and workflow == approval["workflowSha256"]
            and digest((ROOT / hosted.PUBLISH).read_bytes()) ==
            "78ade4600eb30c8f5280f0adb017afd6340ad98faca4c97de3bbb63eab1d55af", "核准工作流或读取器变化")
    return dict(checkout=checkout, workflowCommit=head, remoteHead=remote, image="ubuntu-24.04",
                token="GITHUB_TOKEN", permissions=PERMISSIONS, readerSha256=reader, workflowSha256=workflow,
                ghVersion=cli, ghOptions=options)


def _running(run, head, workflow, nonce):
    scope = dict(binding=dict(workflowCommit=head), probeId=workflow)
    endpoint = f"actions/runs/{run}"
    for suffix in ("/attempts/1", ""):
        identity = hosted._identity(scope, stable.oidc.github(endpoint + suffix), hosted.PROBE, run)
        require(identity["status"] == "in_progress" and identity["conclusion"] is None
                and identity["display_title"] == "Verify 106 item 10 " + nonce, "验证运行身份不符")
    response = stable.oidc.github(endpoint + "/attempts/1/jobs")
    job, = response["jobs"]
    same([response["total_count"], job["run_id"], job["run_attempt"], job["head_sha"], job["name"],
          job["status"], job["conclusion"]], [1, int(run), 1, head, JOB, "in_progress", None], "验证作业不符")
    return str(hosted._number(job["id"], 1))


def observe(values, approval, live):
    exact(values, "workflow_commit login_run draft_id asset_id nonce")
    release = stable.Release()
    run = hosted._id(os.environ["GITHUB_RUN_ID"])
    head = values["workflow_commit"]
    binding = release.historical_approval(dict(fileName=hosted.FILE, workflowCommit=head, loginRun=values["login_run"],
        draftId=values["draft_id"], assetId=values["asset_id"], tagObject=stable.ISSUER_TAG[2],
        tagCommit=stable.ISSUER_TAG[3]))
    release.workflow_transition(binding)
    nonce = values["nonce"]
    require(stable.hosted.valid_intent(nonce), "随机标识不符")
    live()
    environment = _environment(approval, head)
    job = _running(run, head, hosted._id(approval["probeId"]), nonce)
    require(len({run, job, binding["loginRun"], hosted._id(approval["loginJob"])}) == 4, "运行或作业重复")
    log = Log(approval, live)
    token = issuer.log_observation.set(log)
    try:
        started, start = now(), time.monotonic_ns()
        login = release.check_login(binding)
        end, completed = time.monotonic_ns(), now()
    finally:
        issuer.log_observation.reset(token)
    live()
    request, = log.requests
    ms = hosted._ms(end-start)
    require(start <= request["startNs"] <= request["endNs"] <= end and ms <= approval["readMs"]
            and utc(approval["approvedAt"]) <= started <= completed < utc(approval["validUntil"])
            and completed-started <= timedelta(milliseconds=approval["readMs"])
            and login["jobId"] == request["jobId"], "读取时段或作业冲突")
    event = login["issuer"]["event"]
    require(utc(event["completedAt"]) <= utc(approval["approvedAt"]), "签发事件时点不符")
    summary = dict(marker=MARKER.strip(), probeRun=run, probeJob=job, nonce=nonce, loginRun=binding["loginRun"],
                   eventSha256=digest(stable.encoded(event)), readMs=ms)
    read = dict(startedAt=started.isoformat(), completedAt=completed.isoformat(), startNs=start, endNs=end,
                logRequests=log.requests)
    return dict(summary=summary, read=read, environment=environment)


@contextmanager
def quiet():
    """只在专用单进程使用，隔离本进程和继承标准流的所有子进程。"""
    sys.stdout.flush()
    sys.stderr.flush()
    out, err = os.dup(1), os.dup(2)
    try:
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), 1)
            os.dup2(sink.fileno(), 2)
        yield
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(out, 1)
        os.dup2(err, 2)
        os.close(out)
        os.close(err)


def emit(values, approval, live):
    result = 1
    with quiet():
        try:
            message = line(observe(values, approval, live))
            result = 0
        except (subprocess.TimeoutExpired, TimeoutError):
            message = "请求超时"
        except VerificationError as error:
            message = DIAGNOSTICS.get(str(error), "身份、范围或时序核验失败")
        except Exception:
            message = "只读验证未完成"
    print(message, flush=True)
    return result
