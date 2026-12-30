"""原批第 10–12 件和独立核准范围。同进程交换，只从托管首次作业采集签发期限。"""

from contextlib import closing
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import cache
from http.client import HTTPException, HTTPSConnection
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from existing_106_proof import digest, exact, json_bytes, now, read, same, utc
import publish_106_stable as stable
import r5_oidc as oidc
from verify import VerificationError, require

SOURCE = "https://www.nuget.org/api/v2/token"
CLOCK = "https://api.github.com/rate_limit"
RULE = "stable-106-10-12-issuer-v1"
PREFIX = "STABLE106_ISSUER "
ROLES = ("login", "upload")
ACTIVE = ("queued", "pending", "waiting", "in_progress")


def expiry(value):
    # NuGetGallery 的 O 格式有七位小数。向上取整至微秒，避免提前认定届期。
    match = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6})(\d)(Z|\+00:00)", value)
    require(match, "签发时点不是 UTC")
    return utc(match[1] + "Z") + timedelta(microseconds=int(match[2] != "0"))


def request(host, method, path, bearer, body=None):
    require(re.fullmatch(r"[A-Za-z0-9._~-]+", bearer), "交换身份格式不符")
    connection = HTTPSConnection(host, timeout=30)
    try:
        connection.request(method, path, body, {"Authorization": "Bearer " + bearer,
                           "User-Agent": "nuget/login-action", "Content-Type": "application/json"})
        with connection.getresponse() as response:
            require(response.status == 200, "交换响应不符")
            raw = response.read(65537)
            require(len(raw) <= 65536, "交换响应过大")
            return json_bytes(raw)
    finally:
        connection.close()


def exchange(*, request_token=None, before_exchange=None):
    # 只在固定作业内调用，不使用代理、重定向、重试或外部可配置的 NuGet 地址。
    url = urlsplit(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"])
    require(url.scheme == "https" and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.actions\.githubusercontent\.com",
            url.netloc) and url.path.startswith("/") and url.query and not url.fragment
            and "audience" not in url.query.lower(), "OIDC 端点不符")
    token = request(url.netloc, "GET", url.path + "?" + url.query + "&audience=https%3A%2F%2Fwww.nuget.org",
                    request_token if request_token is not None else os.environ.pop("ACTIONS_ID_TOKEN_REQUEST_TOKEN"))
    if before_exchange is not None:
        before_exchange()
    result = request("www.nuget.org", "POST", "/api/v2/token", token["value"],
                     json.dumps(dict(username=oidc.OWNER, tokenType="ApiKey")).encode())
    exact(result, "apiKey expires tokenType")
    require(result["tokenType"] == "ApiKey" and re.fullmatch(r"[A-Za-z0-9._~-]+", result["apiKey"])
            and expiry(result["expires"]) > now(), "签发响应不符")
    return result["apiKey"], result["expires"]


def identity(binding, role):
    require(role in ROLES and binding["sequence"] in (10, 11, 12), "期限规则仅限原三件及指定角色")
    key = {k: binding[k] for k in ("workflowCommit", "sequence", "fileName", "uploadSha256")}
    return key | dict(rule=RULE, source=SOURCE, role=role, runAttempt=1,
                      runId=binding["loginRun" if role == "login" else "runId"],
                      bindingSha256=None if role == "login" else digest(stable.encoded(binding)))


def event_identity(binding, role):
    if binding.get("scope") == stable.login.SCOPE:
        from release_hosted import issuer_identity
        return issuer_identity(binding, role)
    return identity(binding, role)


def issue(binding, role):
    expected = event_identity(binding, role)
    # 独占标记先于唯一交换。中断即消耗，不将原响应、密钥或异常交给工作流输出。
    (Path(os.environ["RUNNER_TEMP"]) / "stable106-issue").touch(exist_ok=False)
    start = now()
    if binding.get("scope") == stable.login.SCOPE:
        require(start < utc(binding["expiresAt"]), "核准期限已过")
    key, expires = exchange()
    end = now()
    require(start <= end < expiry(expires), "交换时序不符")
    event = expected | dict(expires=expires, startedAt=start.isoformat(), completedAt=end.isoformat())
    print(PREFIX + json.dumps(event, sort_keys=True, separators=(",", ":")), flush=True)
    return key, expires


def hosted():
    try:
        release = stable.Release()
        if os.environ["GITHUB_JOB"] == stable.login.MODE:
            checked = stable.login.check_head()
            if checked["archive"].startswith(stable.login.SCOPE + "/"):
                from release_hosted import scope_input
                issue(scope_input(checked["archive"]) | dict(loginRun=checked["runId"],
                                                             workflowCommit=checked["workflowCommit"]), "login")
                return 0
            item = release.item(checked["archive"])
            issue(dict(sequence=item["sequence"], workflowCommit=checked["workflowCommit"],
                       fileName=item["fileName"], uploadSha256=item["sha256"], loginRun=checked["runId"]), "login")
            return 0
        return stable.runner_release(release).runner("issue")
    except Exception:
        # 第三方 HTTP、解析或进程异常可能携带响应、URL 或密钥。
        print("稳定版交换或写入未完成，只能查证原运行")
        return 1


def clock():
    connection = HTTPSConnection("api.github.com", timeout=15)
    try:
        connection.request("GET", "/rate_limit", headers={"User-Agent": "du-106", "Cache-Control": "no-cache"})
        with connection.getresponse() as response:
            require(response.status == 200 and len(response.headers.get_all("Date", [])) == 1
                    and response.getheader("Age", "0") == "0", "缺独立 UTC")
            value = parsedate_to_datetime(response.getheader("Date"))
            require(value.tzinfo == timezone.utc and abs(now() - value) < timedelta(minutes=1), "复核时钟不可信")
            return value
    finally:
        connection.close()


def check(event, binding, role, job, start, end):
    exact(event, "rule source role runAttempt runId workflowCommit sequence fileName uploadSha256 "
                 "bindingSha256 expires startedAt completedAt")
    expected = event_identity(binding, role)
    same({k: event[k] for k in expected}, expected, "签发事件错绑")
    until = expiry(event["expires"])
    require(utc(start) <= utc(event["startedAt"]) <= utc(event["completedAt"]) < utc(end) + timedelta(seconds=1)
            and utc(event["completedAt"]) < until and utc(end) < until, "交换、作业或签发时序不符")
    return dict(event=event, jobId=oidc.github_id(job), stepStartedAt=start, stepCompletedAt=end)


@cache
def log_options():
    # 先在本机判定参数支持，避免按错误码重新请求同一份日志。
    help_text = subprocess.run(["gh", "api", "--help"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               timeout=10, env=os.environ | {"NO_COLOR": "1", "GH_NO_UPDATE_NOTIFIER": "1"})
    require(help_text.returncode == 0, "无法核实作业日志读取方式")
    flag = "--allow-escape-sequences"
    return (flag,) if flag.encode() in help_text.stdout.split() else ()


def hosted_log(job):
    """托管作业只向 GitHub API 发送现有作业令牌，临时下载地址不携带该请求头。"""
    path = f"/repos/{oidc.REPO}/actions/jobs/{job}/logs"
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "User-Agent": "du-106",
               "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2026-03-10"}
    stage = "GitHub 作业日志"
    try:
        with closing(HTTPSConnection("api.github.com", timeout=15)) as api:
            api.request("GET", path, headers=headers)
            with api.getresponse() as response:
                require(response.status == 302, f"{stage} HTTP {response.status}")
                link = urlsplit(response.getheader("Location", ""))
        stage = "作业日志下载"
        require(link.scheme == "https" and link.hostname == link.netloc and link.path.startswith("/")
                and link.query and not link.fragment, "日志下载地址不符")
        with closing(HTTPSConnection(link.hostname, timeout=30)) as download:
            download.request("GET", link.path + "?" + link.query)
            with download.getresponse() as response:
                require(response.status == 200, f"{stage} HTTP {response.status}")
                return response.read()
    except (HTTPException, OSError, ValueError) as error:
        raise VerificationError(f"{stage}失败 {type(error).__name__}") from None


def local_log(job, *, pending=False):
    try:
        result = subprocess.run(["gh", "api", *log_options(), "--hostname", "github.com", "--method", "GET",
                                 f"repos/{oidc.REPO}/actions/jobs/{job}/logs"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
    except (subprocess.TimeoutExpired, TimeoutError):
        raise VerificationError("托管作业日志读取超时") from None
    except (OSError, subprocess.SubprocessError):
        raise VerificationError("托管作业日志读取进程异常") from None
    if result.returncode:
        # 丢弃响应正文、下载地址及错误原文。只提取 gh 已报告的 HTTP 状态。
        status = re.search(rb"\bHTTP ([45]\d\d)\b", getattr(result, "stderr", b"") or b"")
        if pending and status and status[1] == b"404":
            return None  # 运行中尚无可读日志。终态必须完整取得。
        code = " HTTP " + status[1].decode() if status else ""
        raise VerificationError("托管作业日志不可读：gh 非零退出" + code)
    return result.stdout


def job_line(job_id, prefix):
    # 日志仅在内存中核验。按 LF/CRLF 分行，不能用控制字符把可疑目标行切成合法片段。
    require(prefix in (PREFIX, "NUGET_CLI "), "日志类型不符")
    job = oidc.github_id(job_id)
    hosted_job = os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_JOB") in (
        "login-diagnostic", stable.MODE)
    body = hosted_log(job) if hosted_job else local_log(job)
    marker = prefix.encode()
    require(body.count(marker) == 1, "作业证据缺失或不唯一")
    line = next(raw for raw in body.replace(b"\r\n", b"\n").split(b"\n") if marker in raw)
    require(re.fullmatch(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z " + marker + rb"[ -~]+", line),
            "目标行时间、标记或字符不符")
    return line


def checked_run(first, current, number, head, title, *, path=stable.login.WORKFLOW, pending_title=None):
    """三件共用，先核同一首次运行的两个端点，再允许取作业或放行。"""
    expected = dict(id=int(number), run_attempt=1, head_branch="main", head_sha=head,
                    event="workflow_dispatch", path=path,
                    workflow_id=int(oidc.github_id(first["workflow_id"])))
    created = utc(first["created_at"])
    run_created = utc(current["created_at"])
    # 运行可先于首次尝试建档。创建时刻不同时，用共同的启动时刻核对先后。
    if created != run_created:
        started = current.get("run_started_at")
        require(started and started == first.get("run_started_at")
                and run_created <= utc(started) <= created, "首次与当前运行启动时间不符")
    for row in (first, current):
        same({k: row[k] for k in expected}, expected, "首次或当前运行身份不符")
        for key in ("repository", "head_repository"):
            require(row[key]["full_name"] == oidc.REPO, "源仓漂移")
        for key in ("actor", "triggering_actor"):
            require(row[key]["login"] == oidc.OWNER, "操作者漂移")
        titled = row["display_title"] == title
        waiting = pending_title and row["status"] in ACTIVE and row["display_title"] == pending_title
        require(titled or waiting, "首次或当前运行标题不符")
        require(utc(row["created_at"]) <= utc(row["updated_at"]), "运行时间倒序")
    if first["status"] == "completed":
        require(current["status"] == "completed" and first["conclusion"] == current["conclusion"],
                "首次与当前运行终态冲突")
        # 两个端点更新时间可不同，签发步骤必须落在共同可证的时段。
        end = min(first["updated_at"], current["updated_at"], key=utc)
        require(created <= utc(end), "运行与尝试的时段不相交")
        return first | dict(updated_at=end)
    require(first["status"] in ACTIVE and current["status"] in ACTIVE
            and ACTIVE.index(first["status"]) <= ACTIVE.index(current["status"])
            and first["conclusion"] is current["conclusion"] is None, "运行状态回退或已终止")
    return first


def fetch(release, binding, role, *, with_facts=False):
    login = role == "login"
    run = release.run(binding, login_only=login)
    require(run["status"] == "completed" and run["conclusion"] == "success", "首次运行未成功")
    jobs = oidc.github(f"actions/runs/{run['id']}/attempts/1/jobs")
    facts = release.job_facts(jobs, run["conclusion"], login_only=login)
    step_name = stable.ISSUE_LOGIN if login else stable.ISSUE_PUSH
    require(facts["success"] and [step_name, "success"] in facts["steps"], "缺受信交换步骤")
    # 只读 attempts/1/jobs，两个跳过作业也须来自本次运行。若响应另含轮次则不得冲突。
    ids = set()
    for row in jobs["jobs"]:
        same([row["run_id"], row.get("run_attempt", 1), row["head_sha"]],
             [run["id"], 1, binding["workflowCommit"]], "作业与运行不符")
        ids.add(oidc.github_id(row["id"]))
    require(len(ids) == 3, "作业编号重复")
    job, = [j for j in jobs["jobs"] if str(j["id"]) == facts["jobId"]]
    step, = [s for s in job["steps"] if s["name"] == step_name]
    require(utc(run["created_at"]) <= utc(step["started_at"]) <= utc(step["completed_at"]) <= utc(run["updated_at"]),
            "作业与运行时段不符")
    timestamp, _, raw = job_line(facts["jobId"], PREFIX).split(b" ", 2)
    event = json_bytes(raw)
    logged = datetime.fromisoformat(timestamp.decode())
    require(utc(step["started_at"]) <= logged and utc(event["completedAt"]) - timedelta(seconds=1) <= logged
            < utc(step["completed_at"]) + timedelta(seconds=1), "签发事件时点不符")
    claim = check(event, binding, role, facts["jobId"], step["started_at"], step["completed_at"])
    return facts | dict(issuer=claim) if with_facts else claim


def source(release, binding):
    for path in (stable.login.WORKFLOW, "eng/stable_106_issuer.py", "eng/publish_106_stable.py",
                 "eng/check_106_stable_login.py"):
        release.check_source(binding["workflowCommit"], path)


class TermPending(VerificationError):
    """仅在两次签发事件和独立时钟都核实后报告等待。"""

    def __init__(self, until):
        super().__init__("签发期限尚未届满")
        self.until = until


def collect(release, binding):
    source(release, binding)
    runs = {role: fetch(release, binding, role) for role in ROLES}
    require(runs["login"]["jobId"] != runs["upload"]["jobId"]
            and utc(runs["login"]["stepCompletedAt"]) <= utc(runs["upload"]["stepStartedAt"])
            and utc(runs["login"]["event"]["completedAt"]) <= utc(runs["upload"]["event"]["startedAt"]),
            "仅登录与上传作业或时序不符")
    observed = clock()
    require(all(observed >= max(utc(row["stepCompletedAt"]), utc(row["event"]["completedAt"]))
                for row in runs.values()), "独立时钟早于作业或交换完成")
    until = max(expiry(row["event"]["expires"]) for row in runs.values())
    if observed < until:
        raise TermPending(until)
    return dict(bindingSha256=digest(stable.encoded(binding)), clock=CLOCK,
                observedAt=observed.isoformat(), actionsAllowed=False, **runs)


def verify(path, pin, report, *, live=False):
    proof = json_bytes(read(path, pin))
    binding = report["binding"]
    exact(proof, "login upload bindingSha256 actionsAllowed observedAt clock")
    observed = utc(proof["observedAt"])
    require(proof["bindingSha256"] == digest(stable.encoded(binding)) and proof["clock"] == CLOCK
            and proof["actionsAllowed"] is False and observed <= now(), "原件、签发来源或复核时间不符")
    if live:
        release = stable.Release()
        source(release, binding)
    for role in ROLES:
        run = report[role]
        claim = proof[role]
        credential = run["credential"]
        expected = check(claim["event"], binding, role, run["jobId"], credential["stepStartedAt"],
                         credential["stepCompletedAt"])
        same(claim, expected, "作业或签发证据不符")
        require(observed >= expiry(claim["event"]["expires"]), "期限尚未届满")
        if live:
            same(fetch(release, binding, role), claim, "与托管原件不符")
    require(proof["login"]["jobId"] != proof["upload"]["jobId"]
            and utc(proof["login"]["stepCompletedAt"]) <= utc(proof["upload"]["stepStartedAt"]),
            "两次交换的作业或顺序不符")
    logged = datetime.fromisoformat(report["upload"]["loggedAt"])
    exchange = proof["upload"]["event"]
    require(utc(exchange["completedAt"]) <= logged < expiry(exchange["expires"]), "签发、上传或届期时序冲突")
    if live:
        verified_at = clock()
        require(verified_at >= observed, "复核时钟回退")
        proof["observedAt"] = verified_at.isoformat()
    return proof


if __name__ == "__main__":
    raise SystemExit(hosted())
