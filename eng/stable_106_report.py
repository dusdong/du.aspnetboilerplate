"""10.6 原定稿普通单件的原件复核与匿名取证。命令入口见 stable_106_verify.py。"""

from datetime import datetime, timedelta
from http.client import HTTPException, HTTPSConnection
import json
import os
import re
from urllib.parse import urlsplit

import existing_106 as existing
from existing_106_proof import Originals, digest, json_bytes, read, regular, same, utc, write
import existing_106_public as public
import publish_106_stable as stable
import r5_oidc as oidc
from release_daily import transcript
import release_pair
from verify import require, sha256


def subject(args, release):
    binding = json_bytes(read(args.binding, args.binding_sha256))
    frozen = release.historical_approval(binding)
    require(frozen["sequence"] not in (3, 4, 5, 6, 13, 14) and binding["loginRun"] != binding["runId"]
            and stable.hosted.valid_intent(binding["intent"])
            and re.fullmatch("[0-9a-f]{64}", binding["assetsSha256"]), "仅限原定稿普通单件意向")
    same(binding, frozen | dict(intent=binding["intent"], assetsSha256=binding["assetsSha256"],
                                runId=oidc.github_id(binding["runId"])), "单件绑定与冻结身份不符")
    return binding


def open_book(release, work, expected, binding):
    require(work.name == "ledger" and sha256(regular(work / "ledger.json")) == expected, "原账路径或摘要不符")
    book = stable.Ledger(release, work)
    n = binding["sequence"]
    book.require_standard(n)
    require(book.ledger_sha == expected and n <= len(book.records) and book.verified_prefix() >= n - 1,
            "原账变化或缺少连续前置")
    row = book.records[n - 1]
    require("recordType" not in row and ("recovery" not in row or n == 10 and
            row["recovery"].get("source") == stable.RETRY_SOURCE) and row["permitAttempted"] is True,
            "非普通放行意向，须按原流程查证")
    same(row["binding"], binding, "原账与指定单件不符")
    return book


def accepted(receipt):
    require(receipt["accepted"] is True and receipt["facts"]["success"] is True
            and receipt["proofSha256"] is None and "existing" not in receipt, "未证实原运行直接受理")


def run_evidence(release, binding, run, *, login_only=False):
    mode = stable.login.MODE if login_only else stable.MODE
    run_id = binding["loginRun" if login_only else "runId"]
    title = oidc.run_title(mode, "" if login_only else binding["intent"], release.batch)
    url = f"https://github.com/{oidc.REPO}/actions/runs/{run_id}"
    require(run["url"] == url and run["displayTitle"] == title and run["headSha"] == binding["workflowCommit"]
            and run["headBranch"] == "main" and run["event"] == "workflow_dispatch" and run["status"] == "completed"
            and type(run["attempt"]) is int and run["attempt"] == 1, "原运行身份、首次尝试或终态不符")
    jobs = []
    for job in run["jobs"]:
        job_id = oidc.github_id(job["databaseId"])
        require(job["url"] == f"{url}/job/{job_id}", "作业不属于原运行")
        jobs.append(job | {"id": job_id})
    facts = release.job_facts(dict(jobs=jobs, total_count=len(jobs)), run["conclusion"], login_only=login_only)
    require(facts["success"] is True, "原作业未成功")
    steps = {s["name"]: s for job in jobs if job["name"] == mode for s in job["steps"]}
    scoped = stable.ISSUE_LOGIN if login_only else stable.ISSUE_PUSH
    if scoped in steps and steps[scoped]["conclusion"] == "success":
        step = steps[scoped]
        require(binding["sequence"] in (10, 11, 12) and utc(run["createdAt"]) <= utc(step["startedAt"])
                <= utc(step["completedAt"]) <= utc(run["updatedAt"]), "签发步骤超出核准范围")
        return facts, steps, dict(stepStartedAt=step["startedAt"], stepCompletedAt=step["completedAt"],
                                  lifetime="unknown", expiresAt=None, issuer="unchecked")
    exchange = steps[stable.EXCHANGE]
    end = utc(exchange["completedAt"])
    require(utc(run["createdAt"]) <= utc(exchange["startedAt"]) <= end <= utc(run["updatedAt"]),
            "交换步骤超出运行窗口")
    credential = dict(exchangeStartedAt=exchange["startedAt"], exchangeCompletedAt=exchange["completedAt"],
                      lifetime="unknown", expiresAt=None, policyUpperBound=dict(
                          source="https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing",
                          measured=False, seconds=3600, latestExpiry=(end + timedelta(hours=1)).isoformat()))
    return facts, steps, credential


def upload(release, binding, run, raw):
    """只读单条脱敏日志与 gh run view 导出的作业。SDK 进程内可有多次请求。"""
    facts, steps, credential = run_evidence(release, binding, run)
    push_name = stable.ISSUE_PUSH if "stepStartedAt" in credential else oidc.PUSH_STEP
    push = steps[push_name]
    lines = raw.decode().splitlines()
    require(len(lines) == 1, "须提供且仅提供一条原始脱敏 CLI 记录")
    match = re.fullmatch(re.escape(stable.MODE + "\t" + push_name + "\t") +
                         r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z) NUGET_CLI (.+)", lines[0])
    require(match, "须提供原上传步骤的一条脱敏 CLI 记录")
    # 作业步骤时间只精确到秒，日志可精确到秒以下。
    logged = datetime.fromisoformat(match[1])
    require(utc(credential.get("exchangeCompletedAt", push["startedAt"])) <= utc(push["startedAt"])
            <= logged < utc(push["completedAt"]) + timedelta(seconds=1)
            <= utc(run["updatedAt"]) + timedelta(seconds=1), "交换、上传或 CLI 时间不符")
    cli = json_bytes(match[2])
    requests, result = oidc.cli_result(transcript(cli["requests"]), binding["kind"] == "snupkg", cli["exitCode"])
    bound = {k: binding[k] for k in ("intent", "workflowCommit", "runId", "packageId", "packageVersion",
                                     "kind", "fileName", "uploadSha256")}
    checksum = digest(json.dumps(binding, sort_keys=True, separators=(",", ":")).encode())
    require(result == "success", "CLI 无法证明目标请求成功")
    same(cli, bound | dict(bindingSha256=checksum, sdk=oidc.SDK, runAttempt=1, started=True, exitCode=0,
                           requests=requests, result="success"), "CLI 回执与原运行或绑定不符")
    credential["uploadCompletedAt"] = push["completedAt"]
    return facts, dict(runId=binding["runId"], runAttempt=1, jobId=facts["jobId"], cliStarts=1, sdk=oidc.SDK,
                       requests=requests, targetRequests=sum(r["phase"] != "service-index" for r in requests),
                       exitCode=0, loggedAt=match[1], credential=credential)


def target(release, binding):
    item = release.item(binding["fileName"])
    return dict(subject=binding, prerequisites=list(item["dependencies"]))


def downloads(release, args, binding):
    root = existing.directory(args.public.absolute())
    observation = json_bytes(read(root / "observation.json", args.public_sha256))
    expected = target(release, binding)
    require(observation["draft"] is None, "只接受独立匿名取件")
    same(observation["binding"], expected, "公开取件与意向或前置不符")
    originals = Originals(root)
    for item in observation["files"]:
        originals.get(item)
    results = public.verify_downloads(root, expected, observation)
    key = binding["packageId"] + "." + binding["packageVersion"]
    result = results[key]
    documents = []
    if binding["kind"] == "snupkg":
        require(result["symbolsSha256"] == binding["uploadSha256"]
                and result["sourceLink"]["remoteSource"] == "unchecked", "符号或原源码核验状态不符")
        service = stable.load(root / key / "symbol-service.json")
        result["snupkg"] = dict(status="verified", sha256=result["symbolsSha256"])
        result["servicePdb"] = dict(status="verified", sha256=result["pdbSha256"],
                                    http=[event["httpStatus"] for event in service])
        source = stable.load(root / "inspection" / key / "source.log")
        for doc in source["documents"]:
            if not doc["generated"]:
                name = doc["name"]
                documents.append(dict(document=name, url=source["sourceLink"]["documents"][name], sha256=doc["hash"]))
        require(documents and len({d["document"] for d in documents}) == len(documents), "源码文档为空或重复")
    return results, documents


def fetch_sources(output, documents):
    output.mkdir(mode=0o700)
    rows = []
    for i, doc in enumerate(documents):
        url = urlsplit(doc["url"])
        require(url.scheme == "https" and url.netloc == "raw.githubusercontent.com" and not url.query
                and not url.fragment, "源码来源不符")
        name = f"document-{i:02d}.cs"
        connection = HTTPSConnection(url.netloc, timeout=20)
        try:
            connection.request("GET", url.path)
            with connection.getresponse() as response:
                row = doc | dict(evidence=name, http=response.status)
                write(output / f"request-{i:02d}.json", stable.encoded(row))
                require(response.status == 200, "源码未取得，保留原件")
                raw = response.read()
        except (OSError, HTTPException) as error:
            write(output / f"failure-{i:02d}.json", stable.encoded(doc | dict(error=type(error).__name__)))
            raise
        finally:
            connection.close()
        require(write(output / name, raw) == doc["sha256"], "远程源码与嵌源不符")
        rows.append(row)
    return dict(remoteSha256=write(output / "remote.json", stable.encoded(rows)), documents=len(rows))


def remote_sources(args, documents):
    if not documents:
        require(args.remote is args.remote_sha256 is args.sources_root is None, "主包不接受符号源码证据")
        return None
    require(args.remote and args.remote_sha256 and args.sources_root, "符号须提供独立远程源码原件")
    rows = json_bytes(read(args.remote, args.remote_sha256))
    require(type(rows) is list and len(rows) == len(documents), "源码回执不全")
    root = existing.directory(args.sources_root.absolute())
    used = set()
    for row, doc in zip(rows, documents):
        path = row["evidence"]
        same(row, doc | dict(evidence=path, http=200), "源码地址、HTTP 或摘要不符")
        require(re.fullmatch(r"(?:[\w.-]+/)*document-[0-9]+\.cs", path)
                and ".." not in path.split("/") and "." not in path.split("/"), "源码原件路径不符")
        require(path.casefold() not in used, "源码原件重复")
        used.add(path.casefold())
        read(root / path, doc["sha256"])
    return dict(status="verified", documents=len(rows), remoteSha256=args.remote_sha256)


def output_path(path, source):
    output = path.absolute()
    existing.directory(output.parent)
    require(not os.path.lexists(output) and not output.is_relative_to(source.resolve(strict=True)),
            "须使用输入目录外的新目录")
    reserved = {"ledger", stable.PAIR_ROOT, existing.LEDGER}
    require(not reserved.intersection(output.parts) and not any(
        os.path.lexists(parent / name) for parent in output.parents for name in ("ledger.json", "ledger.lock")),
        "输出不能位于账本内")
    return output


def execute(args):
    release = stable.Release()
    binding = subject(args, release)
    if args.command == "cli":
        from stable_106_issuer import job_line, source
        require(binding["sequence"] in (10, 11, 12), "不适用单件签发路径")
        run = json_bytes(read(args.run, args.run_sha256))
        facts, _, _ = run_evidence(release, binding, run)
        require([stable.ISSUE_PUSH, "success"] in facts["steps"], "不是限定三件的上传作业")
        source(release, binding)
        same(release.facts(binding), facts, "本次上传作业事实不符")
        line = job_line(facts["jobId"], "NUGET_CLI ")
        raw = (stable.MODE + "\t" + stable.ISSUE_PUSH + "\t").encode() + line + b"\n"
        upload(release, binding, run, raw)
        payload = line.split(b" ", 2)[2]
        require(json.dumps(json_bytes(payload), sort_keys=True, separators=(",", ":")).encode() == payload,
                "CLI 脱敏事件编码不符")
        return raw
    if args.command == "issuer":
        from stable_106_issuer import collect
        require(binding["sequence"] in (10, 11, 12), "不适用期限规则")
        return collect(release, binding)
    if args.command == "capture":
        stable.load(regular(args.bundle / "manifest.json"), stable.MANIFEST_SHA)
        args.sequence = binding["sequence"]
        raw = public.capture(None, args, target(release, binding), output_path(args.output, args.bundle))
        return dict(observationSha256=digest(raw))
    if args.command == "sources":
        output = output_path(args.output, args.public)
    results, documents = downloads(release, args, binding)
    if args.command == "sources":
        require(documents, "仅符号可取源码")
        return fetch_sources(output, documents)
    remote = remote_sources(args, documents)
    run = json_bytes(read(args.run, args.run_sha256))
    facts, cli = upload(release, binding, run, read(args.cli, args.cli_sha256))
    require((args.login is None) == (args.login_sha256 is None), "仅登录原件和摘要须同时提供")
    login = None
    if args.login:
        original = json_bytes(read(args.login, args.login_sha256))
        prior, _, credential = run_evidence(release, binding, original, login_only=True)
        require(utc(original["updatedAt"]) <= utc(run["createdAt"]), "仅登录须在上传运行前完成")
        login = dict(runId=binding["loginRun"], jobId=prior["jobId"], credential=credential, sha256=args.login_sha256)
    book = open_book(release, existing.directory(args.work.absolute()), args.ledger_sha256, binding)
    row = book.records[binding["sequence"] - 1]
    require(row["status"] == "verified", "原账尚未核验通过")
    if "historySha256" in row.get("acceptance", {}) or "recovery" in row:
        require(login and all("stepStartedAt" in run["credential"] for run in (login, cli)),
                "须使用已核单件签发步骤")
    receipt = release_pair.check_receipt(book, row)
    accepted(receipt)
    same(facts, receipt["facts"], "查账事实与托管运行不符")
    observed = receipt["public"]
    item = results[binding["packageId"] + "." + binding["packageVersion"]]
    require(observed["main"]["downloadSha256"] == item["downloadSha256"], "查账与独立签后主包不符")
    if documents:
        for key in ("debug", "dllSha256", "pdbSha256"):
            same(observed["symbols"][key], item[key], "查账与独立符号实物不符")
    prefix = book.verified_prefix()
    next_item = list(release.items.values())[prefix] if prefix < len(release.items) else None
    require(sha256(regular(book.path)) == args.ledger_sha256, "读回期间原账已变")
    hashes = dict(binding=args.binding_sha256, ledger=args.ledger_sha256, run=args.run_sha256,
                  cli=args.cli_sha256, public=args.public_sha256, receipt=row["receiptSha256"])
    return dict(binding=binding, accepted=True, ledgerStatus=row["status"], public=results, remoteSource=remote,
                upload=cli, login=login, sha256=hashes, verifiedPrefix=prefix, total=len(release.items),
                nextToCheck=next_item, actionsAllowed=False)
