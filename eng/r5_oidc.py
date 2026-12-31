"""约束 R5 托管发行的运行身份、冻结输入和收据阶段。"""

from hashlib import sha256 as digest_bytes
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from next_major_runtime import SDK, SDK_CONFIG
from r1_restore_inventory import NUGET_SOURCE
from verify import VerificationError, read_json, require, sha256

REPO = "dusdong/du.aspnetboilerplate"
OWNER = "dusdong"
WORKFLOW = "publish-r5-mapping.yml"
WORKFLOW_PATH = f".github/workflows/{WORKFLOW}"
TAG = "v10.5.2"
TAG_COMMIT = "cebc3e38a511783092963893bf5ad3161d0f0a19"
BATCH_SHA = "b914f5669c504a3a85cd7120fb63ff0d14667924d6dd0ff1f92fea9a1a76eaf1"
MANIFEST_SHA = "2f4ba12a0752739eaafb522d5c9e0a20abd241176646ae31d4748e5102a3fa02"
ARCHIVES = {
    "Du.AutoMapper.14.0.1.nupkg": "32bbe536dcb588e45257e9d3be5f5f62d7bbeeb642cc15cce857066b2b8d8993",
    "Du.AutoMapper.14.0.1.snupkg": "0f2afb02a61541679282471c2ac7b642ab21c0385f30da224ef94ba651531886",
    "Du.AutoMapper.Collection.11.0.1.nupkg": "b6229b0cfde5d96024541a146483b0b30875b6002acef02d6c1852d35d38a7a1",
    "Du.AutoMapper.Collection.11.0.1.snupkg": "d22d7377514910dd1bcc4aeb70ad453552fd0485bfd50d607cc3c15dee1bf066",
    "Du.Abp.AutoMapper.10.5.2.nupkg": "095ecde6a4db3bb7f48fb777f06c258cbc14a4c1c6b6a6de0affafa05b2cc683",
    "Du.Abp.AutoMapper.10.5.2.snupkg": "4c93ce73e07b345159b8c83a1e6b80b847353082c2eef23be72c5ae67b57592b",
}


@dataclass(frozen=True)
class Batch:
    workflow: str
    title: str
    tag: str
    archives: dict[str, str]


MAPPING = Batch(WORKFLOW, "R5 NuGet", TAG, ARCHIVES)
APP_VIEW = Batch(
    "publish-r5-app-view.yml", "R5 App View NuGet", "v10.5.3",
    {
        "Du.Abp.AspNetCore.10.5.2.nupkg": "891f8b2b0b3bb4f5dc8769180afe0a993ccc0dc77e5cc42955397caf8eedbe83",
        "Du.Abp.AspNetCore.10.5.2.snupkg": "e0204f9995a3fb029530a3293409c60e298862ef19ecd9c22a8c0e390b8b48b4",
    },
)
APP_VIEW_BATCH_SHA = "9f04e3c0c2aaf9a33d99276b3a432d3692a73371235d0220a2fbe657d5a9d712"
APP_VIEW_GITLINKS = {
    "aspnetboilerplate": "7d9a9d88e491567bc36c7e8d14c5ed930574e69b",
    "AutoMapper": "54f6277af80783e5d07e896f75df0dcc0c4b4502",
    "AutoMapper.Collection": "d22aaf58469d760502864fbb6f575b6505dd8334",
}
WEBHOOK_INPUTS = read_json(Path(__file__).with_name("r5_webhook_hosted.json"))
WEBHOOK = Batch("publish-r5-webhook.yml", "R5 Webhook NuGet", "v10.5.4",
                {name: row["sha256"] for name, row in WEBHOOK_INPUTS["archives"].items()})
WEBHOOK_BATCH_SHA = WEBHOOK_INPUTS["batchSha256"]
STANDALONE_MAPPER_INPUTS = read_json(Path(__file__).with_name("r5_standalone_mapper_hosted.json"))
STANDALONE_MAPPER = Batch(
    "publish-r5-standalone-mapper.yml", "R5 Standalone AutoMapper NuGet", "v10.5.5",
    {name: row["sha256"] for name, row in STANDALONE_MAPPER_INPUTS["archives"].items()},
)
HOSTED_GITLINKS = {
    APP_VIEW.workflow: APP_VIEW_GITLINKS,
    WEBHOOK.workflow: WEBHOOK_INPUTS["productionGitlinks"],
    STANDALONE_MAPPER.workflow: STANDALONE_MAPPER_INPUTS["productionGitlinks"],
}
PINNED_WORKFLOWS = (WEBHOOK, STANDALONE_MAPPER)
HOSTED_INPUTS = {
    WEBHOOK.workflow: WEBHOOK_INPUTS,
    STANDALONE_MAPPER.workflow: STANDALONE_MAPPER_INPUTS,
}

HEAD_STEP = "核对工作流提交和生产 gitlink"
PREPARE_STEP = "核对单件放行和冻结实物"
JOB = "publish"
CHECK_STEP = "核对 OIDC 登录"
PUSH_STEP = "上传单个冻结归档"
NUGET_REQUESTS = {
    NUGET_SOURCE: ("GET", "service-index"),
    "https://www.nuget.org/api/v2/package": ("PUT", "package-push"),
    "https://www.nuget.org/api/v2/symbolpackage": ("PUT", "symbol-push"),
}
NUGET_HTTP_STATUS = {
    "OK": 200, "Created": 201, "Accepted": 202, "NoContent": 204,
    "BadRequest": 400, "Unauthorized": 401, "Forbidden": 403, "NotFound": 404,
    "RequestTimeout": 408, "Conflict": 409, "Gone": 410, "RequestEntityTooLarge": 413,
    "UnprocessableEntity": 422, "TooManyRequests": 429, "InternalServerError": 500,
    "BadGateway": 502, "ServiceUnavailable": 503, "GatewayTimeout": 504,
}


class GitHubHTTPError(VerificationError):
    def __init__(self, status, endpoint, method="GET"):
        self.status = status
        super().__init__(f"GitHub API {method} {endpoint} 返回 HTTP {status}")


def github(endpoint, *, data=None, method="GET", download=None, timeout=45, include_status=False):
    command = ["gh", "api", "--hostname", "github.com", "--method", method,
               "-H", "X-GitHub-Api-Version: 2026-03-10", f"repos/{REPO}/{endpoint}"]
    if data is not None:
        command += ["--input", "-"]
    if download is None:
        if include_status:
            command.append("--include")
        result = subprocess.run(command, input=None if data is None else json.dumps(data).encode(),
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL if include_status else None,
                                timeout=timeout)
        if include_status:
            # 以 gh 输出的 HTTP 状态行为准，忽略响应正文及 stderr 中的错误描述。
            response = re.split(rb"\r?\n\r?\n", result.stdout, maxsplit=1)
            status_line = re.match(rb"HTTP/[0-9]+(?:\.[0-9]+)? ([1-5][0-9]{2})(?: [^\r\n]*)?\r?\n",
                                   result.stdout)
            require(len(response) == 2 and status_line, f"GitHub API {method} {endpoint} 缺少有效 HTTP 响应")
            status = int(status_line[1])
            if status != 200:
                raise GitHubHTTPError(status, endpoint, method)
            require(result.returncode == 0, f"GitHub API 操作失败 {method} {endpoint}")
            return json.loads(response[1])
        require(result.returncode == 0, f"GitHub API 操作失败 {method} {endpoint}")
        return json.loads(result.stdout)
    command += ["-H", "Accept: application/octet-stream"]
    with download.open("xb") as output:
        result = subprocess.run(command, stdout=output, timeout=90)
    require(result.returncode == 0, f"草稿附件下载失败 {endpoint}")


def github_id(value):
    value = str(value)
    require(re.fullmatch(r"[1-9][0-9]*", value), "需要 GitHub 数字 ID")
    return value


def commit_sha(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value), "需要已核定的完整提交 SHA")
    return value


def check_gitlinks(commit, batch=APP_VIEW, *, expected=None):
    strict = expected is not None
    if not strict:
        expected = HOSTED_GITLINKS[batch.workflow]
    commit = commit_sha(commit)
    source = github(f"git/commits/{commit}")
    require(source["sha"] == commit, "GitHub 提交回读身份不符")
    tree_sha = commit_sha(source["tree"]["sha"])
    tree = github(f"git/trees/{tree_sha}")
    require(tree["sha"] == tree_sha and tree["truncated"] is False, "GitHub 提交树回读不完整")
    links = {row["path"]: row["sha"] for row in tree["tree"] if row["mode"] == "160000"
             and row["type"] == "commit" and (strict or row["path"] in expected)}
    require(links == expected, "提交的生产 gitlink 与冻结批次不符")


check_app_view_gitlinks = check_gitlinks

def check_tag(batch=MAPPING, target=TAG_COMMIT, *, head=None):
    target = commit_sha(target)
    ref = github(f"git/ref/tags/{batch.tag}")["object"]
    require(ref["type"] == "tag", f"{batch.tag} 须为附注 tag")
    tag = github(f"git/tags/{commit_sha(ref['sha'])}")
    require(tag["tag"] == batch.tag and tag["object"]["type"] == "commit" and tag["object"]["sha"] == target,
            f"{batch.tag} 未指向已核定的协调提交")
    if batch.workflow in HOSTED_GITLINKS:
        check_gitlinks(target, batch)
    if batch == STANDALONE_MAPPER:
        head = commit_sha(head)
        if target != head:
            comparison = github(f"compare/{target}...{head}?per_page=1")
            require(comparison["merge_base_commit"]["sha"] == target and comparison["status"] == "ahead",
                    f"{batch.tag} 目标未接入已核定的 main 工作流提交")
    return ref["sha"]


def check_main_head(head, batch):
    head = commit_sha(head)
    ref = github("git/ref/heads/main")["object"]
    require(ref["sha"] == head, "远端 main 已离开获批准的工作流提交")
    check_gitlinks(head, batch)
    return head


def draft_assets(draft_id, batch=MAPPING, *, lengths=None, prerelease=False, stable_target=None):
    draft_id = github_id(draft_id)
    release = github(f"releases/{draft_id}")
    require(str(release.get("id")) == draft_id and release.get("tag_name") == batch.tag and release.get("draft") is True,
            f"需要目标仓库 {batch.tag} 的 Release 草稿")
    if prerelease:
        require(release.get("prerelease") is True, "草稿须标记为预发布")
    if stable_target is not None:
        require(release["prerelease"] is False and release["target_commitish"] == stable_target, "草稿目标不符")
    rows = release["assets"]
    if len(batch.archives) > 30:
        # 大批次明确取足一页，并留出识别额外附件的空间。
        require(len(batch.archives) < 100, "附件清单超出单页校验范围")
        rows = github(f"releases/{draft_id}/assets?per_page=100")
    assets = {row["name"]: row for row in rows}
    require(len(rows) == len(batch.archives) and assets.keys() == batch.archives.keys(),
            f"草稿附件须恰好包含 {len(batch.archives)} 份冻结归档")
    if lengths is None and batch in PINNED_WORKFLOWS:
        lengths = {name: row["length"] for name, row in HOSTED_INPUTS[batch.workflow]["archives"].items()}
    for name, digest in batch.archives.items():
        row = assets[name]
        github_id(row["id"])
        if lengths is not None:
            require(row.get("size") == lengths[name], f"草稿附件长度不匹配：{name}")
        require(row["state"] == "uploaded" and row["digest"] == f"sha256:{digest}",
                f"GitHub 草稿附件状态或 SHA-256 不匹配：{name}")
    require(len({str(row["id"]) for row in assets.values()}) == len(assets), "草稿附件 ID 重复")
    return assets


def download_asset(directory, name, row, batch):
    path = directory / name
    github(f"releases/assets/{row['id']}", download=path)
    require(sha256(path) == batch.archives[name], f"托管 runner 下载件 SHA-256 不匹配：{name}")
    if batch in PINNED_WORKFLOWS:
        require(path.stat().st_size == HOSTED_INPUTS[batch.workflow]["archives"][name]["length"],
                f"托管下载件长度不匹配：{name}")
    return path


def run_title(mode, intent="", batch=MAPPING):
    return f"{batch.title} {mode} {intent}".rstrip()


def run_attempt(run_id, title, head, *, await_identity=False, batch=MAPPING):
    run_id = github_id(run_id)
    expected = {
        "id": run_id, "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
        "path": f".github/workflows/{batch.workflow}", "head_sha": head, "display_title": title,
        "repository.full_name": REPO, "head_repository.full_name": REPO,
    }
    if head is None:
        del expected["head_sha"]
    endpoint = f"actions/runs/{run_id}/attempts/1"
    attempts = 5 if await_identity else 1
    for attempt in range(1, attempts + 1):
        try:
            run = github(endpoint, timeout=4, include_status=True) if await_identity else github(endpoint)
        except GitHubHTTPError as error:
            if not await_identity or error.status != 404:
                raise
            detail = "HTTP 404"
        except subprocess.TimeoutExpired:
            if not await_identity:
                raise
            detail = "GET 超时"
        else:
            actual = run.copy() if isinstance(run, dict) else {}
            if actual.get("id") is not None:
                actual["id"] = str(actual["id"])
            for key in ("repository", "head_repository"):
                repo = actual.get(key)
                actual[f"{key}.full_name"] = repo.get("full_name") if isinstance(repo, dict) else None
            differences = [f"{field}={'missing' if actual.get(field) in (None, '') else 'mismatch'}"
                           for field, value in expected.items() if actual.get(field) != value]
            if not differences:
                if head is None:
                    commit_sha(run.get("head_sha"))
                return run
            detail = ", ".join(differences)
        if attempt < attempts:
            print(f"GitHub 运行 {run_id} 身份尚未匹配（读取 {attempt}/{attempts}）：{detail}",
                  file=sys.stderr, flush=True)
            time.sleep(2)
    raise VerificationError(f"GitHub 运行 {run_id} 与固定工作流、主仓提交或上传意向不匹配：{detail}")


def workflow_job(run_id, *, workflow=None):
    response = github(f"actions/runs/{github_id(run_id)}/attempts/1/jobs")
    jobs = response["jobs"]
    require(response.get("total_count", len(jobs)) == len(jobs), "GitHub 作业回读不完整")
    # 仅接受各版已登记的互斥布局，保留历史单作业核验。
    if workflow == "publish-next-major-preview.yml" and len(jobs) in (2, 3, 4):
        skipped = set(("stable-login-only", "stable-publish", "stable-batch")[:len(jobs)-1])
        require({job.get("name") for job in jobs} == skipped | {JOB}, "预览工作流作业集合不符")
        jobs = [job for job in jobs if not (
            job.get("name") in skipped and job.get("status") == "completed"
            and job.get("conclusion") == "skipped" and job.get("steps") == []
        )]
    require(len(jobs) == 1 and jobs[0]["name"] == JOB and jobs[0]["status"] == "completed",
            "GitHub 发布作业尚未取得唯一的终态记录")
    return jobs[0]


def job_steps(run_id, *, workflow=None):
    return {step["name"]: step for step in workflow_job(run_id, workflow=workflow)["steps"]}


def require_login(run_id, head, batch=MAPPING, *, check_head=False):
    run = run_attempt(run_id, run_title("login-only", batch=batch), head, batch=batch)
    require(run["status"] == "completed" and run["conclusion"] == "success", "指定提交尚无成功的 OIDC 验证")
    steps = job_steps(run_id, workflow=batch.workflow)
    require(steps.get(CHECK_STEP, {}).get("conclusion") == "success"
            and steps.get(PUSH_STEP, {}).get("conclusion") == "skipped", "登录验证须完成交换且跳过上传")
    if check_head or batch.workflow in HOSTED_GITLINKS:
        require(steps.get(HEAD_STEP, {}).get("conclusion") == "success", "登录运行未核对工作流提交和生产 gitlink")
    return steps


def permit_label(run_id, intent, login_run):
    return f"r5:{github_id(run_id)}:{intent}:{github_id(login_run)}"


def dispatch(archive, remote, ticket, batch=MAPPING):
    inputs = {"mode": "publish", "archive": archive, "draft_id": remote["draftId"],
              "asset_id": remote["assetId"], "intent": ticket, "login_run": remote["loginRun"]}
    if batch.workflow in HOSTED_GITLINKS:
        inputs["tag_commit"] = remote["tagCommit"]
    if batch in PINNED_WORKFLOWS:
        inputs["workflow_commit"] = remote["head"]
    result = github(f"actions/workflows/{batch.workflow}/dispatches", method="POST",
                    data={"ref": "main", "inputs": inputs})
    return github_id(result.get("workflow_run_id"))


def find_run(head, ticket, batch):
    title = run_title("publish", ticket, batch)
    filters = f"&head_sha={head}" if head is not None else ""
    result = github(f"actions/workflows/{batch.workflow}/runs?branch=main&event=workflow_dispatch{filters}&per_page=100")
    matches = [row["id"] for row in result["workflow_runs"] if row.get("display_title") == title]
    require(result["total_count"] <= 100 and len(matches) == 1,
            "待查派发尚无唯一运行回读，请保留原意向")
    run = github_id(matches[0])
    run_attempt(run, title, head, batch=batch)
    return run


def authorize(remote, ticket):
    label = permit_label(remote["runId"], ticket, remote["loginRun"])
    asset_id = github_id(remote["assetId"])
    got = github(f"releases/assets/{asset_id}", method="PATCH", data={"label": label})
    require(got.get("label") == label and str(got.get("id")) == asset_id, "GitHub 附件放行回读不符")


def runner_archive(batch=MAPPING):
    archive = os.environ["R5_ARCHIVE"]
    require(archive in batch.archives, "只允许上传本轮固定归档")
    require(os.environ["GITHUB_REPOSITORY"] == REPO and os.environ["GITHUB_REF"] == "refs/heads/main"
            and os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch" and os.environ["GITHUB_RUN_ATTEMPT"] == "1",
            "只允许目标仓库 main 的首次手动运行")
    if batch in PINNED_WORKFLOWS:
        check_runner_commit(batch)
    return Path(os.environ["RUNNER_TEMP"]) / "r5-publish" / archive


def check_runner_commit(batch):
    head = commit_sha(os.environ["GITHUB_SHA"])
    if batch in PINNED_WORKFLOWS:
        require(head == commit_sha(os.environ["R5_WORKFLOW_COMMIT"])
                and os.environ["GITHUB_WORKFLOW_REF"] == f"{REPO}/.github/workflows/{batch.workflow}@refs/heads/main"
                and os.environ["GITHUB_REPOSITORY"] == REPO and os.environ["GITHUB_REF"] == "refs/heads/main"
                and os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch" and os.environ["GITHUB_RUN_ATTEMPT"] == "1",
                "工作流 SHA、路径或首次手动运行身份不匹配")
    if batch == STANDALONE_MAPPER:
        require(head == commit_sha(os.environ["GITHUB_WORKFLOW_SHA"]),
                "运行所用工作流文件的提交与获批准提交不符")
    return head


def runner_identity(path):
    return {"archive": path.name, "head": commit_sha(os.environ["GITHUB_SHA"]),
            "runId": github_id(os.environ["GITHUB_RUN_ID"]), "intent": os.environ["R5_INTENT"],
            "loginRun": github_id(os.environ["R5_LOGIN_RUN"]), "assetId": github_id(os.environ["R5_ASSET_ID"]),
            "draftId": github_id(os.environ["R5_DRAFT_ID"]), "tagCommit": commit_sha(os.environ["R5_TAG_COMMIT"])}


def prepare_runner(batch=MAPPING):
    path = runner_archive(batch)
    run_id = github_id(os.environ["GITHUB_RUN_ID"])
    login_run = github_id(os.environ["R5_LOGIN_RUN"])
    ticket = os.environ["R5_INTENT"]
    require(re.fullmatch(r"[a-f0-9]{32}", ticket), "无效的上传意向 ID")
    asset_id = github_id(os.environ["R5_ASSET_ID"])
    draft_id = github_id(os.environ["R5_DRAFT_ID"])
    label = permit_label(run_id, ticket, login_run)
    head = os.environ["GITHUB_SHA"]
    require_login(login_run, head, batch)
    if batch.workflow in HOSTED_GITLINKS:
        identity = runner_identity(path)
        if batch == STANDALONE_MAPPER:
            check_main_head(head, batch)
            tag_object = check_tag(batch, identity["tagCommit"], head=head)
        else:
            check_tag(batch, identity["tagCommit"])
    else:
        check_tag()
    # 先返回 dispatch 运行 ID，本地持久化后才写附件 label。作业可能在这一小段窗口内已启动。
    for attempt in range(16):
        assets = draft_assets(draft_id, batch)
        asset = assets[path.name]
        require(str(asset["id"]) == asset_id, "固定草稿附件 ID 已改变")
        if asset.get("label") == label:
            break
        if attempt < 15:
            time.sleep(3)
    else:
        raise VerificationError("草稿附件未获当前 GitHub 运行的单次放行")
    if batch.workflow in HOSTED_GITLINKS:
        run_attempt(run_id, run_title("publish", ticket, batch), head, batch=batch)
    path.parent.mkdir()
    if batch == STANDALONE_MAPPER:
        with TemporaryDirectory(prefix="r5-mapper-draft-", dir=path.parent) as temporary:
            directory = Path(temporary)
            verified = {}
            for name in batch.archives:
                row = assets[name]
                download_asset(directory, name, row, batch)
                verified[name] = {"id": github_id(row["id"]), "length": row["size"], "sha256": batch.archives[name]}
            shutil.move(directory / path.name, path)
        print(json.dumps(identity | {"workflow": f".github/workflows/{batch.workflow}", "tag": batch.tag,
                                    "tagObject": tag_object, "verifiedDraftArchives": verified,
                                    "batchSha256": STANDALONE_MAPPER_INPUTS["batchSha256"]}, ensure_ascii=False))
    else:
        download_asset(path.parent, path.name, asset, batch)
    if batch.workflow in HOSTED_GITLINKS:
        (path.parent / "verified-permit.json").write_text(json.dumps(identity), encoding="utf-8")
    print(f"{path.name} SHA-256 {batch.archives[path.name]}，与本轮冻结归档一致")


def nuget_events(output):
    for line in output.splitlines():
        parts = line.split(maxsplit=2)
        if len(parts) < 2:
            continue
        action = parts[0]
        # NuGet 在发送发布请求时可能为服务索引给出的 URL 追加斜杠。
        endpoint = parts[1].removesuffix("/")
        if endpoint not in NUGET_REQUESTS:
            if action == "PUT":
                yield None, None
            continue
        method, phase = NUGET_REQUESTS[endpoint]
        if len(parts) == 2 and action == method:
            yield phase, None
        elif len(parts) == 3 and re.fullmatch(
            r"[0-9]+ms(?: \(retry after: [0-9]+(?:\.[0-9]+)?s\))?", parts[2]
        ):
            status = NUGET_HTTP_STATUS.get(action)
            if status is None and re.fullmatch(r"[1-5][0-9]{2}", action):
                status = int(action)
            if status is not None:
                yield phase, status
            else:
                yield None, None
        elif action == "PUT" or action in NUGET_HTTP_STATUS:
            yield None, None


def report_nuget_requests(output):
    requested = set()
    for phase, status in nuget_events(output):
        if phase and status is None:
            requested.add(phase)
            print(f"NuGet 请求阶段 {phase}")
        elif phase in requested:
            print(f"NuGet HTTP {status} 阶段 {phase}")


def cli_result(output, symbols, code):
    target = "symbol-push" if symbols else "package-push"
    requests = []
    conflict = False
    for phase, status in nuget_events(output):
        if not phase or phase not in ("service-index", target) or status == 409:
            conflict = True
        if not phase:
            continue
        if status is None:
            requests.append({"phase": phase, "status": None})
        elif not requests or requests[-1] != {"phase": phase, "status": None}:
            conflict = True
        else:
            requests[-1]["status"] = status
    # SDK 可能在同一进程内重试。先前响应必须可核实，不能仅取最后一行。
    statuses = [r["status"] for r in requests if r["phase"] == target]
    if conflict:
        return requests, "conflict"
    if not statuses or any(r["status"] is None for r in requests):
        return requests, "unknown"
    if code != 0:
        return requests, "failed"
    if (statuses[-1] not in ({201} if symbols else {201, 202})
            or any(s not in (408, 429) and not 500 <= s <= 599 for s in statuses[:-1])):
        return requests, "conflict"
    return requests, "success"


def push_runner(batch=MAPPING):
    path = runner_archive(batch)
    require(os.getenv("NUGET_API_KEY") and os.getenv("NUGET_SYMBOL_API_KEY"), "缺少临时 NuGet 凭据")
    require(sha256(path) == batch.archives[path.name], "上传前归档 SHA-256 不匹配")
    if batch.workflow in HOSTED_GITLINKS:
        permit = json.loads((path.parent / "verified-permit.json").read_text(encoding="utf-8"))
        require(permit == runner_identity(path), "归档的本次运行放行不匹配")
    return push_archive(path, batch.archives[path.name], once=batch.workflow in HOSTED_GITLINKS)


def check_archive(path, digest, binding):
    version = binding.get("packageVersion", binding.get("version"))
    kind = binding["kind"]
    require(re.fullmatch(r"[a-f0-9]{32}", binding["intent"]) and commit_sha(binding["workflowCommit"])
            and github_id(binding["runId"]) == binding["runId"] and binding.get("runAttempt", 1) == 1
            and kind in ("nupkg", "snupkg") and re.fullmatch(r"[A-Za-z0-9_.-]+", binding["packageId"])
            and re.fullmatch(r"[A-Za-z0-9_.-]+", version)
            and path.name == binding["fileName"] == f"{binding['packageId']}.{version}.{kind}"
            and path.is_absolute() and path.is_file() and not path.is_symlink()
            and not any(c in str(path) for c in "*?[]") and path.stat().st_size == binding["bytes"]
            and sha256(path) == digest == binding["uploadSha256"], "本次单件路径、绑定或归档不符")
    return version


def push_archive(path, digest, *, once, binding=None, api_key=None, before_start=None):
    if binding is not None:
        require(once is True and api_key, "共用上传须有独占放行和临时凭据")
        version = check_archive(path, digest, binding)
    else:
        require(api_key is None, "临时凭据缺少对应单件绑定")
    config = path.parent / "NuGet.Config"
    # 单次放行随首次启动 CLI 消耗。运行中断后由发布者按原意向查证。
    with config.open("x" if once else "w", encoding="utf-8") as stream:
        stream.write('<configuration><packageSources><clear /></packageSources></configuration>\n')
    command = ["dotnet", "nuget", "push", str(path), "--source", NUGET_SOURCE, "--configfile", str(config),
               "--force-english-output"]
    if path.suffix == ".nupkg":
        command.append("--no-symbols")
    if binding is not None:
        record = {key: binding[key] for key in ("intent", "workflowCommit", "runId", "packageId",
                                                "kind", "fileName", "uploadSha256")}
        raw = json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
        record.update(bindingSha256=digest_bytes(raw).hexdigest(), packageVersion=version, runAttempt=1,
                      sdk=None, started=False, exitCode=None, requests=[], result="unknown")
        with (path.parent / "global.json").open("x", encoding="utf-8") as stream:
            json.dump(SDK_CONFIG, stream)
        # 不继承 GitHub 令牌、凭据提供程序或其他 NuGet 配置。SDK 核验不接触临时凭据。
        env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "DOTNET_ROOT") if k in os.environ}
        env.update(DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_CLI_UI_LANGUAGE="en-US",
                   DOTNET_GENERATE_ASPNET_CERTIFICATE="false")
        options = dict(cwd=path.parent, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       encoding="utf-8", errors="replace")
        log_cli = before_start is None
        try:
            sdk = subprocess.run(["dotnet", "--version"], env=env, **options)
            require(sdk.returncode == 0 and sdk.stdout.strip() == SDK, "NuGet 上传 SDK 版本不符")
            record["sdk"] = SDK
            check_archive(path, digest, binding)
            secrets = {"NUGET_API_KEY": api_key}
            if path.suffix == ".snupkg":
                secrets["NUGET_SYMBOL_API_KEY"] = api_key
            if before_start is not None:
                options["timeout"] = before_start()
                log_cli = True
            record["started"] = None
            result = subprocess.run(command, env=env | secrets, **options)
            record.update(started=True, exitCode=result.returncode)
            record["requests"], record["result"] = cli_result(result.stdout, path.suffix == ".snupkg", result.returncode)
            return 0 if record["result"] == "success" else 1
        except (OSError, subprocess.SubprocessError) as error:
            if isinstance(error, (FileNotFoundError, PermissionError)):
                record["started"] = False
            elif isinstance(error, subprocess.TimeoutExpired) and record["sdk"]:
                record["started"] = True
            raise VerificationError("CLI 未取得完整结果，保留放行消耗记录并查证原意向") from None
        finally:
            if log_cli:
                print("NUGET_CLI " + json.dumps(record, sort_keys=True, separators=(",", ":")), flush=True)
    print(f"开始 NuGet 提交 {path.name} SHA-256 {digest}", flush=True)
    result = subprocess.run(command, cwd=path.parent, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            encoding="utf-8", errors="replace")
    report_nuget_requests(result.stdout)
    print(f"NuGet CLI 退出 {result.returncode}", flush=True)
    return result.returncode


if __name__ == "__main__":
    try:
        if len(sys.argv) == 3 and sys.argv[1] == "check-draft":
            check_tag()
            print(json.dumps({name: {"id": row["id"], "digest": row["digest"]}
                              for name, row in draft_assets(sys.argv[2]).items()}, indent=2))
            sys.exit(0)
        hosted = {"app-view": APP_VIEW, "webhook": WEBHOOK, "standalone-mapper": STANDALONE_MAPPER}
        if len(sys.argv) == 3 and sys.argv[1] in hosted:
            batch = hosted[sys.argv[1]]
            if sys.argv[2] == "check-head":
                head = check_runner_commit(batch)
                if batch == STANDALONE_MAPPER:
                    checked_out = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
                    require(checked_out == head, "检出的提交与获批准的工作流提交不符")
                    check_main_head(head, batch)
                else:
                    check_gitlinks(head, batch)
                evidence = {"workflowCommit": head,
                            "batchSha256": HOSTED_INPUTS.get(batch.workflow, {}).get("batchSha256", APP_VIEW_BATCH_SHA),
                            "productionGitlinks": HOSTED_GITLINKS[batch.workflow], "archives": batch.archives}
                if batch == WEBHOOK:
                    evidence["manifestSha256"] = WEBHOOK_INPUTS["manifestSha256"]
                if batch == STANDALONE_MAPPER:
                    evidence.update(repository=REPO, workflow=f".github/workflows/{batch.workflow}",
                                    environment="nuget-r5", runId=github_id(os.environ["GITHUB_RUN_ID"]))
                print(json.dumps(evidence, indent=2))
                sys.exit(0)
            if sys.argv[2] == "prepare":
                sys.exit(prepare_runner(batch))
            if sys.argv[2] == "push":
                sys.exit(push_runner(batch))
        if sys.argv[1:] == ["prepare"]:
            sys.exit(prepare_runner())
        if sys.argv[1:] == ["push"]:
            sys.exit(push_runner())
        sys.exit("用法：r5_oidc.py prepare|push|check-draft DRAFT_ID | "
                 "(app-view|webhook|standalone-mapper) check-head|prepare|push")
    except (KeyError, OSError, ValueError, VerificationError, subprocess.TimeoutExpired) as error:
        sys.exit(f"R5 托管发行失败：{error}")
