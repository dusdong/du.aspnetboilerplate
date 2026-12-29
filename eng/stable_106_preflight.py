#!/usr/bin/env python3
"""只读核对 10.6 原定稿下一件，可附已核准的稳定仅登录生成待核底稿。"""

from contextlib import contextmanager
from http.client import HTTPException
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import existing_106 as existing
from existing_106_proof import digest, regular, same, write
import observe_106_fetch as fetch
import publish_106_stable as stable
import r5_oidc as oidc
from release_plan import Parser
from stable_106_inventory import inventory
from verify import ROOT, VerificationError, sha256


class Stop(VerificationError):
    """本入口的静态诊断可以写入报告。外部错误仅保留阶段和异常类型。"""


def require(condition, reason):
    if not condition:
        raise Stop(reason)


@contextmanager
def sdk_environment(folder):
    settings = dict(DOTNET_CLI_HOME=folder, TMPDIR=folder, NUGET_PACKAGES=f"{folder}/packages",
                    NUGET_HTTP_CACHE_PATH=f"{folder}/http", NUGET_SCRATCH=f"{folder}/scratch",
                    DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
                    DOTNET_GENERATE_ASPNET_CERTIFICATE="false", MSBUILDDISABLENODEREUSE="1",
                    DOTNET_CLI_USE_MSBUILD_SERVER="0")
    previous = {key: os.environ.get(key) for key in settings}
    os.environ.update(settings)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def command(*args):
    return subprocess.check_output(args, cwd=ROOT, stderr=subprocess.DEVNULL, timeout=oidc.limited(45), text=True).strip()


def checkout(head):
    require(command("git", "branch", "--show-current") == "main"
            and command("git", "rev-parse", "HEAD") == head
            and command("git", "remote", "get-url", "origin") == f"https://github.com/{oidc.REPO}.git"
            and not command("git", "--no-optional-locks", "status", "--porcelain", "--ignore-submodules=none"),
            "须使用登记发行仓干净的 main 检出")


def candidate(args, report):
    release = stable.Release()
    book = stable.Ledger(release, existing.directory(args.work))
    prefix = book.verified_prefix()
    report.update(verifiedPrefix=prefix, total=len(release.items),
                  firstBlock=prefix + 1 if prefix < len(release.items) else None)
    require(args.sequence == report["firstBlock"] and book.complete_prefix(), "非连续已验后的首个未登记件")
    release.permit_new(args.sequence)
    book.require_standard(args.sequence)
    require(book.pair and book.pair.progress()["pairLinked"] == [5, 6], "缺少两份有效关联")
    if args.login_run:
        require(oidc.github_id(args.login_run) not in book.runs | book.logins, "运行号已用")
    binding = {}
    if args.sequence >= 10:
        report["stage"] = "acceptance"
        binding["acceptance"] = stable.acceptance_binding(book, args.sequence, args)
    item = list(release.items.values())[prefix]
    report["stage"] = "inventory"
    index = stable.load(stable.INDEX, stable.INDEX_SHA)
    same(inventory(existing.directory(args.bundle), regular(args.versions)), index, "定稿索引不符")
    subdir = {"nupkg": "feed", "snupkg": "symbols"}[item["kind"]]
    name = item["fileName"]
    package = release.packages[item["packageId"]]
    require(item["sequence"] == args.sequence and item["version"] == package["version"]
            and item["path"] == f"{subdir}/{name}", "归档位置或版本不符")
    release.check_file(regular(args.bundle / item["path"]), item)
    return book, item, dict(ledgerSha256=book.ledger_sha, **book.pair.progress(),
                           inventorySha256=stable.INDEX_SHA, versionsSha256=index["versionsSha256"],
                           manifestSha256=stable.MANIFEST_SHA, productionCommit=package["baseCommit"], item=item, **binding)


def pages(endpoint, field):
    rows = {}
    total = None
    page = 1
    while True:
        window = oidc.request_budget.get()
        if window is not None:
            window.page(endpoint, page)
        data = oidc.github(f"{endpoint}?per_page=100&page={page}")
        if total is None:
            total = data["total_count"]
        batch = data[field]
        require(type(data["total_count"]) is int and total >= 0 and total == data["total_count"]
                and type(batch) is list
                and len(batch) == min(100, total - len(rows)), "发布分页数量不一致")
        for row in batch:
            key = oidc.github_id(row["id"])
            require(key not in rows, "发布分页有重复记录")
            rows[key] = row
        if len(rows) == total:
            return rows, page
        page += 1


def queues(head, login_run, check, *, recovery=None):
    local = {str(p.relative_to(ROOT)) for p in (ROOT / ".github/workflows").glob("publish-*.y*ml")}
    listed, count = pages("actions/workflows", "workflows")
    check.update(workflowPages=count, listed=len(listed), queues={})
    workflows = [row for row in listed.values()
                 if row["path"].startswith(".github/workflows/publish-")]
    require({w["path"] for w in workflows} == local and len(workflows) == len(local)
            and stable.login.WORKFLOW in local, "发布工作流集合不符")
    runs = {}
    identities = {}
    for workflow in workflows:
        path = workflow["path"]
        wid = oidc.github_id(workflow["id"])
        if path == stable.login.WORKFLOW:
            require(workflow["state"] == "active", "发布工作流未启用")
        identities[path] = dict(id=wid, state=workflow["state"])
        rows, count = pages(f"actions/workflows/{wid}/runs", "workflow_runs")
        for key, run in rows.items():
            require(key not in runs and run["path"] == path and oidc.github_id(run["workflow_id"]) == wid,
                    "发布运行来源不符")
            runs[key] = {k: run[k] for k in ("path", "head_sha", "run_attempt", "conclusion", "updated_at")}
        check["queues"][path] = dict(pages=count, runs=len(rows),
                                     unfinished=sum(row["status"] != "completed" for row in rows.values()))
        if recovery is not None and path == stable.login.WORKFLOW:
            # 专用路径另存并逐项核实当前意向。旧队列必须仍逐字可复算。
            current = recovery(rows)
            if current:
                run = rows[current]
                check["recoveryRun"] = runs.pop(current)
                check["queues"][path]["unfinished"] -= int(run["status"] != "completed")
    check["queuesCheckedAt"] = stable.timestamp()
    require(not any(row["unfinished"] for row in check["queues"].values()), "存在未结束的发布运行")
    if login_run:
        require(login_run in runs, "缺少新增登录运行")
        login = runs.pop(login_run)
        require(login["path"] == stable.login.WORKFLOW and login["head_sha"] == head
                and login["run_attempt"] == 1 and login["conclusion"] == "success", "新增运行与核准身份不符")
    return dict(workflows=identities, priorRuns=len(runs), priorRunsSha256=digest(stable.encoded(runs)))


def remote(args, book, item, report, *, recovery=None, recovery_clock=None):
    head = args.workflow_commit
    release = book.release
    report["stage"] = "github"
    command("gh", "auth", "status", "--hostname", "github.com")
    user = json.loads(command("gh", "api", "--hostname", "github.com", "--method", "GET",
                              "user", "--jq", "{id,login}"))
    repo = json.loads(command("gh", "api", "--hostname", "github.com", "--method", "GET", f"repos/{oidc.REPO}"))
    require(user == {"id": 3461709, "login": oidc.OWNER} and repo["id"] == 1469580541
            and repo["full_name"] == oidc.REPO and repo["owner"]["id"] == user["id"]
            and repo["default_branch"] == "main" and repo["permissions"]["push"] is True, "当前用户或仓库不符")
    environment = stable.hosted.ENVIRONMENT
    env = oidc.github(f"environments/{environment}")
    require(env["name"] == environment and isinstance(env["protection_rules"], list)
            and (env["deployment_branch_policy"] is None or isinstance(env["deployment_branch_policy"], dict)),
            "发布环境不符")
    policy = {key: env[key] for key in ("protection_rules", "deployment_branch_policy")}
    release.head(head)
    if "historySha256" in report.get("scope", {}).get("acceptance", {}):
        from stable_106_issuer import source, clock
        source(release, dict(workflowCommit=head))
        if recovery is None:
            clock()
        else:
            recovery_clock()
    else:
        release.check_source(head, stable.login.WORKFLOW)
    report["stage"] = "queues"
    check = dict(startedAt=stable.timestamp())
    report["githubChecks"].append(check)
    queue = (queues(head, args.login_run, check) if recovery is None else
             queues(head, None, check, recovery=recovery))
    report["stage"] = "tag"
    first = book.records[0]["binding"]
    fields = {key: first[key] for key in ("tagCommit", "tagObject", "draftId")}
    fields.update(workflowCommit=head, fileName=item["fileName"])
    release.release_tag(fields)
    report["stage"] = "draft"
    check["draftStartedAt"] = stable.timestamp()
    snapshot = existing.public.draft(book)
    labels = snapshot["labels"]
    check["draft"] = dict(checkedAt=stable.timestamp(), assets=len(snapshot["ids"]),
                          marked=sum(bool(label) for label in labels.values()), targetUnmarked=labels[item["fileName"]] == "")
    require(check["draft"]["targetUnmarked"], "待核附件已有标记")
    fields["assetId"] = snapshot["ids"][item["fileName"]]
    return dict(repository=oidc.REPO, repositoryId=repo["id"], publisher=user["login"],
                environment=environment, environmentId=oidc.github_id(env["id"]),
                policySha256=digest(stable.encoded(policy)), executionGitlinks=stable.login.EXECUTION_GITLINKS,
                productionGitlinks=release.links, **queue, fields=fields, assetsSha256=first["assetsSha256"],
                labelsSha256=digest(stable.encoded(snapshot["labels"])))


def evidence_digest(report):
    return digest(stable.encoded({key: report[key] for key in ("githubChecks", "observations")}))


def gate(release, item, output, report):
    # 只导出核验事实，避免把临时 SDK 目录、签名日志或响应正文写入报告。
    observations = report["observations"]
    observations["startedAt"] = stable.timestamp()
    with TemporaryDirectory(dir=output) as folder, sdk_environment(folder):
        root = Path(folder) / "gate"
        try:
            release.gate(item, root)
        finally:
            for path in sorted(root.glob("*/*.json")):
                if path.name in ("receipt.json", "interrupted.json"):
                    receipt = stable.load(path)
                    observations[path.parent.name] = dict(
                        status=receipt["status"], recordedAt=receipt.get("recordedAt"),
                        packageId=receipt["packageId"], version=receipt["version"],
                        main=[e["httpStatus"] for e in receipt["main"].get("observations", [])],
                        symbols=[e["httpStatus"] for e in receipt.get("symbols", {}).get("observations", [])],
                        downloadSha256=receipt["main"].get("downloadSha256"))
                    signature = receipt["main"].get("signature")
                    if signature and receipt["status"] in ("verified", "pending"):
                        observations[path.parent.name]["signature"] = {
                            key: signature[key] for key in ("owners", "certificateSha256",
                                                           "timestampCertificateSha256", "timestampUtc")}
            archive = root / "symbol-archive.json"
            if archive.is_file():
                record = stable.load(archive)
                observations.update(symbolArchive=record["httpStatus"], symbolArchiveAt=record["recordedAt"])
                if "sha256" in record:
                    observations["symbolArchiveSha256"] = record["sha256"]
        if item["kind"] == "nupkg":
            url = fetch.urls(item["packageId"], item["version"])["registration.json"]
            response, data = stable.public.OfficialNuGet(20).get(url)
            observations["registration"] = response["httpStatus"]
            require(response["httpStatus"] == 404 and data is None
                    and response["url"] == response["effectiveUrl"] == fetch.endpoint(url), "目标登记未明确返回 404")


def inspect(args, report):
    report["stage"] = "checkout"
    checkout(oidc.commit_sha(args.workflow_commit))
    report["stage"] = "ledger"
    book, item, local = candidate(args, report)
    if args.login_run and "acceptance" in local:
        report["stage"] = "login-scope"
        before = stable.load(regular(args.before), args.before_sha256)
        same(before["scope"]["acceptance"], local["acceptance"], "登录前验收依据变化")
    report["scope"] = local
    hosted = remote(args, book, item, report)
    scope = report["scope"] = local | hosted
    fields = hosted["fields"]
    if args.login_run:
        report["stage"] = "login-scope"
        before = stable.load(regular(args.before), args.before_sha256)
        require(before["status"] == "observed" and before["actionsAllowed"] is False, "缺少登录前只读观察")
        require(before["evidenceSha256"] == evidence_digest(before), "登录前脱敏证据摘要不符")
        same(before["scope"], scope, "材料、登录范围或发布队列发生变化")
        report["beforeSha256"] = args.before_sha256
        fields = fields | {"loginRun": args.login_run}
        report["login"] = book.release.check_login(fields)
    report["stage"] = "gate"
    try:
        gate(book.release, item, args.output, report)
    finally:
        report["observations"]["finishedAt"] = stable.timestamp()
    report["stage"] = "ledger-recheck"
    current, selected, checked = candidate(args, report)
    same(checked, local, "本地输入已变")
    checked_hosted = remote(args, current, selected, report)
    report["stage"] = "final-check"
    same(checked_hosted, hosted, "远端状态已变")
    if args.login_run:
        same(current.release.check_login(fields), report["login"], "登录回执已变")
        require(sha256(regular(args.before)) == args.before_sha256, "登录前报告已变")
    checkout(args.workflow_commit)
    current.pair.unchanged()
    if args.login_run:
        plan = current.plan(fields, None, inputs=args)
        same(plan.get("acceptance"), local.get("acceptance"), "生成底稿前验收依据变化")
        raw = stable.encoded(plan)
        report.update(loginRun=args.login_run, approvalSha256=write(args.output / "approval.json", raw))
        return "planned"
    if "acceptance" in local:
        same(stable.acceptance_binding(current, args.sequence, args), local["acceptance"], "登录前验收依据变化")
    return "observed"


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.set_defaults(command="preflight")
    for key in ("work", "bundle", "versions", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--sequence", type=int, choices=range(1, 53), metavar="1..52", required=True)
    stable.add_acceptance_options(parser)
    parser.add_argument("--workflow-commit", required=True)
    parser.add_argument("--login-run")
    parser.add_argument("--before", type=Path)
    parser.add_argument("--before-sha256")
    report = dict(stage="inputs", actionsAllowed=False, startedAt=stable.timestamp(), githubChecks=[], observations={},
                  outstanding=["nugetPolicyAndSigning", "ownersAndPermissions", "exclusiveWindowAndExternalInflight",
                               "loginAuthorization", "itemAndDigestApproval"])
    output = None
    try:
        args = stable.parse_args(parser, argv)
        options = (args.login_run, args.before, args.before_sha256)
        require(all(v is None for v in options) or all(options), "登录号、登录前报告及摘要须同时提供")
        for key in ("work", "bundle", "versions", "output"):
            setattr(args, key, getattr(args, key).absolute())
        existing.directory(args.work)
        existing.directory(args.output.parent)
        require(not any(args.output.is_relative_to(path.resolve())
                        for path in (args.work.parent, args.bundle, ROOT)), "请使用账外、仓外新目录")
        args.output.mkdir(mode=0o700)
        output = args.output
        report["status"] = inspect(args, report)
        report["stage"] = "complete"
    except (VerificationError, OSError, HTTPException, ValueError, KeyError, IndexError, AttributeError,
            TypeError, RuntimeError, OverflowError, ParseError, BadZipFile, subprocess.SubprocessError) as error:
        report.update(status="stopped", error=type(error).__name__)
        if isinstance(error, Stop):
            report["reason"] = str(error)
    report["finishedAt"] = stable.timestamp()
    report["evidenceSha256"] = evidence_digest(report)
    raw = stable.encoded(report)
    if output:
        try:
            write(output / "report.json", raw)
        except OSError:
            print("预检报告写入失败，本轮材料不可用", file=sys.stderr)
            return 1
    print(raw.decode(), end="")
    return int(report["status"] == "stopped")


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1")
    sys.exit(main())
