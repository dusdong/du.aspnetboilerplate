"""原第 10 件准备失败。只诊断，或在同一会话核准一次原符号包发送。"""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import sys
import time
from uuid import uuid4

import existing_106 as existing
from existing_106_proof import digest, exact, now, read, regular, same, utc, write
import publish_106_stable as stable
import r5_oidc as oidc
import stable_106_continue as continuation
import stable_106_issuer as issuer
import stable_106_preflight as preflight
import stable_106_report as report
import stable_106_verify as verify
from verify import VerificationError, require, sha256

NAME = "Du.Abp.HangFire.AspNetCore.0.2.0.snupkg"
# 原账以写入顺序固定，恢复关联内的原行允许 JSON 键重新排序。
ORIGINAL = "5009aa24cede00dc477f9d326fe277c09da8d717e10a519732e676aab358fea1"
PRIOR = "ad7e3d706f6466f554405ee7dd99ab902c8bf72889f40c569b7d7b3202240878"
JOBS = "787cc28242e3beaac9c22db52217b9e161f48f0ff408105e4c7d7f1594eb7e38"
DIAGNOSTIC = ".github/workflows/verify-maintenance-python.yml"
GENERIC = {DIAGNOSTIC: "维护工具 Python 回归", stable.login.WORKFLOW: "Framework 10.6 预发布 NuGet"}


def first_failure(book, row, jobs):
    """正式回执归一化后没有最后一条上传步骤，必须再看原始作业。"""
    b = row["binding"]
    require(digest(stable.encoded(row)) == PRIOR and b["sequence"] == 10 and b["fileName"] == NAME
            and row["status"] == "pending" and row["permitAttempted"] is False, "不是原准备失败意向")
    facts = book.release.job_facts(jobs, "failure", prior_failure=True)
    job, = [j for j in jobs["jobs"] if j["name"] == stable.MODE]
    require(all(str(j["run_id"]) == b["runId"] and j["run_attempt"] == 1 and j["head_sha"] == b["workflowCommit"]
                for j in jobs["jobs"]), "原作业与首次运行不符")
    steps = [s for s in job["steps"] if s["name"] in stable.PUSH_STEPS + [stable.ISSUE_PUSH]]
    same([(s["name"], s["conclusion"]) for s in steps], list(zip(
        stable.PUSH_STEPS + [stable.ISSUE_PUSH], ["success"] * 2 + ["failure"] + ["skipped"] * 5)),
        "未核实准备失败及两条上传均跳过")
    receipt, = book.history(row, facts)
    require(receipt["evidence"] == row["observation"] and receipt["status"] == "pending"
            and receipt["public"]["status"] == "pending" and receipt["accepted"] is False
            and receipt["proofSha256"] is None and "existing" not in receipt, "原观察有冲突")
    verify.known_delay(b, receipt["public"])
    return receipt["public"]["main"]["downloadSha256"]


def recovery(book, prior, approval, diagnosis):
    """只复算本件恢复关联。读取该关联不产生发送权。"""
    b = prior["binding"]
    # 创建仍只接受原十行首败。整账重读只认第十行内已经登记的同一个原件。
    link = book.records[9].get("recovery", {}) if 10 <= len(book.records) <= 12 else {}
    registered = (link.get("source") == stable.RETRY_SOURCE and link.get("prior") is prior
                  and link.get("diagnosis") is diagnosis)
    require((registered or len(book.records) == 10 and book.records[9] == prior)
            and digest(stable.encoded(prior)) == PRIOR
            and b["fileName"] == NAME and b["sequence"] == 10 and not prior["permitAttempted"]
            and "recovery" not in prior and prior["status"] == "pending"
            and continuation.prefix_sha(book, 9) == prior["acceptance"]["ledgerSha256"]
            and book.pair.ledger_sha == prior["acceptance"]["pairLedgerSha256"], "恢复仅限原十行末件")
    exact(diagnosis, "commit loginRun diagnosticRun intent observedAt until reportSha256")
    head = oidc.commit_sha(diagnosis["commit"])
    login = oidc.github_id(diagnosis["loginRun"])
    probe = oidc.github_id(diagnosis["diagnosticRun"])
    require(head not in (b["workflowCommit"], b["tagCommit"]) and login != probe
            and login not in (b["loginRun"], b["runId"]) and stable.hosted.valid_intent(diagnosis["intent"])
            and utc(diagnosis["observedAt"]) < utc(diagnosis["until"])
            and stable.public.HEX_SHA256.fullmatch(diagnosis["reportSha256"]), "恢复诊断身份或期限不符")
    same(approval, book.release.historical_approval(b) | dict(workflowCommit=head, loginRun=login),
         "只允许原件、后继提交和新登录")
    return dict(source=stable.RETRY_SOURCE, prior=prior, priorPermit="", diagnosis=diagnosis)


def original(book, args):
    require(book.ledger_sha == ORIGINAL and len(book.records) == 10 and book.verified_prefix() == 9,
            "原账已有恢复或变化，只可查证")
    book.require_standard(10)
    row = book.records[-1]
    args.acceptance_sha256 = row["acceptance"]["acceptanceSha256"]
    args.ledger_sha256 = row["acceptance"]["ledgerSha256"]
    args.pair_ledger_sha256 = row["acceptance"]["pairLedgerSha256"]
    continuation.review(book, args, original_failure=True)
    main = first_failure(book, row, stable.load(regular(args.original_jobs), JOBS))
    require(main == stable.load(book.work / book.records[8]["receipt"] / book.records[8]["observation"]
                               / "result.json", book.records[8]["receiptSha256"])["public"]["main"]["downloadSha256"],
            "原同版主包摘要不符")
    return main


def verify_attempt(book, entry, facts, args):
    require(not args.proof and not args.proof_sha256, "恢复只接受实际运行结果，禁止补证")
    require(not any(s[0] == oidc.PUSH_STEP and s[1] != "skipped" for s in facts["steps"]),
            "旧上传步骤不应启动")
    if not facts["success"]:
        return
    b = entry["binding"]
    require(entry["permitAttempted"] and [stable.ISSUE_PUSH, "success"] in facts["steps"]
            and [oidc.PUSH_STEP, "skipped"] in facts["steps"], "未证限定步骤直接上传")
    job = issuer.fetch(book.release, b, "upload")
    same(job["jobId"], facts["jobId"], "签发和查账作业不同")
    line = issuer.job_line(facts["jobId"], "NUGET_CLI ")
    # 指定 --attempt 会把运行 URL 变成 /attempts/1。读取当前运行，由 run_evidence 核实仍为首次。
    run = json.loads(preflight.command("gh", "run", "view", b["runId"], "--repo", oidc.REPO, "--json",
                                      "url,displayTitle,headSha,headBranch,event,status,attempt,conclusion,jobs,"
                                      "createdAt,updatedAt"))
    raw = (stable.MODE + "\t" + stable.ISSUE_PUSH + "\t").encode() + line
    verified, _ = report.upload(book.release, b, run, raw)
    same(verified, facts, "实际上传与查账作业不同")


def hosted():
    env = os.environ
    release = stable.Release()
    inputs = stable.load(Path(env["GITHUB_EVENT_PATH"]))["inputs"]
    exact(inputs, "intent workflow_commit login_run")
    head = oidc.commit_sha(inputs["workflow_commit"])
    require(env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
            and env["GITHUB_REPOSITORY"] == oidc.REPO and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_WORKFLOW_REF"] == f"{oidc.REPO}/{DIAGNOSTIC}@refs/heads/main"
            and env["GITHUB_JOB"] == "login-diagnostic" and env["GITHUB_ACTOR"] == oidc.OWNER
            and head == env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == preflight.command("git", "rev-parse", "HEAD")
            and stable.hosted.valid_intent(inputs["intent"]), "非核准的首次诊断作业")
    release.head(head)
    b = dict(sequence=10, fileName=NAME, uploadSha256=release.item(NAME)["sha256"],
             workflowCommit=head, loginRun=oidc.github_id(inputs["login_run"]))
    result = issuer.fetch(release, b, "login")
    print("已核首次登录作业", result["jobId"], "诊断", inputs["intent"])


def observe(number, head, path, workflow_id, title, *, terminal=False, seconds=150):
    """只轮询派发返回的运行。通用标题可等待，身份漂移或仅终态命中即停。"""
    end = time.monotonic() + seconds
    previous = None
    for _ in range(seconds // 3):
        if time.monotonic() >= end:
            break
        url = f"actions/runs/{oidc.github_id(number)}"
        try:
            first = oidc.github(url + "/attempts/1", timeout=10, include_status=True)
            current = oidc.github(url, timeout=10, include_status=True)
        except oidc.GitHubHTTPError as error:
            if previous is not None or error.status != 404:
                raise
            time.sleep(3)
            continue
        matches = first["display_title"] == current["display_title"] == title
        require(all(oidc.github_id(run["workflow_id"]) == workflow_id and
                    run["display_title"] in (title, GENERIC[path]) for run in (first, current)),
                "运行来源或标题与本次派发不符")
        # 两次 GET 之间可正常完成。仅收尾轮询允许这种前进，必须再次取得一致终态。
        if terminal and first["status"] in issuer.ACTIVE and current["status"] == "completed":
            issuer.checked_run(first, first, number, head, title, path=path, pending_title=GENERIC[path])
            issuer.checked_run(current, current, number, head, title, path=path)
            require(first["created_at"] == current["created_at"] and current["conclusion"] == "success",
                    "运行时间改变或终态失败")
            previous = first["status"]
            continue
        issuer.checked_run(first, current, number, head, title, path=path, pending_title=GENERIC[path])
        require(time.monotonic() < end, "超时后不采信运行状态")
        status = current["status"]
        if status == "completed":
            require(terminal and matches and current["conclusion"] == "success", "未及时命中标题或终态失败")
            return current
        require(previous is None or issuer.ACTIVE.index(previous) <= issuer.ACTIVE.index(status), "运行状态回退")
        if matches and not terminal:
            return current
        previous = status
        time.sleep(3)
    raise VerificationError("运行观察超时，按原编号查证")


def live_failure(book, main):
    row = book.records[-1]
    b = row["binding"]
    require(book.release.unique_run(b) == b["runId"], "原运行不唯一")
    run = book.release.run(b)
    require(run["status"] == "completed" and run["conclusion"] == "failure", "原尝试状态改变")
    jobs = oidc.github(f"actions/runs/{b['runId']}/attempts/1/jobs")
    require(first_failure(book, row, jobs) == main, "原主包不符")
    book.release.check_source(b["workflowCommit"], stable.login.WORKFLOW)


def target(observations, main):
    item = observations["target"]
    require(item["status"] == "pending" and item["main"] == [200] and item["downloadSha256"] == main
            and oidc.OWNER in item["signature"]["owners"] and observations["symbolArchive"] == 404
            and item["symbols"] == [404] * 3, "同版主包、独立符号或服务 PDB 状态有变")


def queues(scope):
    return {k: scope[k] for k in ("workflows", "priorRuns", "priorRunsSha256")}


def inspect(book, args, main, phase):
    check = dict(scope=dict(acceptance=book.records[-1]["acceptance"]), githubChecks=[], observations={})
    try:
        scope = preflight.remote(args, book, book.release.item(NAME), check)
        live_failure(book, main)
        preflight.gate(book.release, book.release.item(NAME), args.output, check)
        target(check["observations"], main)
        same(preflight.queues(args.workflow_commit, args.login_run, {}), queues(scope), "核查期间队列变化")
        book.pair.unchanged()
        check.update(scope=scope, actionsAllowed=False)
        return scope
    finally:
        write(args.output / (phase + ".json"), stable.encoded(check))


def active(args):
    require(now() < utc(args.until) and not os.path.lexists(args.output / "stop")
            and not any(os.path.lexists(args.work.parent / f) for f in ("revoked", "conflict", "unsent-10.json")),
            "本次确认过期、停止或账外状态变化")


def dispatch(book, args, path, inputs):
    # 意向和返回号分别留存。异常时不重试 POST，也不从文件续发。
    send = book.github_writer()
    book.pair.unchanged()
    book.release.head(args.workflow_commit)
    key = "login" if path == stable.login.WORKFLOW else "diagnostic"
    request = dict(ref="main", inputs=inputs | dict(workflow_commit=args.workflow_commit))
    write(args.output / (key + "-request.json"), stable.encoded(request))
    active(args)
    result = send("actions/workflows/" + Path(path).name + "/dispatches", "POST", request)
    number = oidc.github_id(result["workflow_run_id"])
    write(args.output / (key + "-run.json"), stable.encoded(dict(runId=number)))
    require(number not in book.runs | book.logins, "派发返回了已用运行号")
    return number


def diagnose(book, args, main):
    head = args.workflow_commit
    release = book.release
    before = inspect(book, args, main, "before")
    print("前检通过，核对本件全新仅登录", flush=True)
    publish_id = before["workflows"][stable.login.WORKFLOW]["id"]
    probe = oidc.github("actions/workflows/" + Path(DIAGNOSTIC).name)
    require(probe["path"] == DIAGNOSTIC and probe["state"] == "active", "诊断工作流不可用")
    probe_id = oidc.github_id(probe["id"])
    release.check_source(head, DIAGNOSTIC)
    release.check_source(head, "eng/stable_106_retry.py")
    login = args.login_run = dispatch(book, args, stable.login.WORKFLOW, dict(mode=stable.login.MODE, archive=NAME))
    print("仅登录运行", login, flush=True)
    observe(login, head, stable.login.WORKFLOW, publish_id, oidc.run_title(stable.login.MODE, "", release.batch),
            terminal=True, seconds=300)
    approval = release.approval(before["fields"] | dict(loginRun=login))
    fresh = release.check_login(approval)
    intent = uuid4().hex
    number = dispatch(book, args, DIAGNOSTIC, dict(intent=intent, login_run=login))
    require(number != login, "诊断与登录运行号冲突")
    print("诊断运行", number, flush=True)
    title = "登录诊断 " + intent
    active_run = observe(number, head, DIAGNOSTIC, probe_id, title)
    observed = now()
    write(args.output / "observed.json", stable.encoded(dict(
        runId=number, status=active_run["status"], title=title, observedAt=observed.isoformat())))
    final = observe(number, head, DIAGNOSTIC, probe_id, title, terminal=True, seconds=300)
    require(utc(final["created_at"]) == utc(active_run["created_at"]), "诊断运行创建时间变化")
    jobs = oidc.github(f"actions/runs/{number}/attempts/1/jobs")
    job, = [job for job in jobs["jobs"] if job["name"] == "login-diagnostic"]
    require(job["conclusion"] == "success" and job["head_sha"] == head and str(job["run_id"]) == number
            and job.get("run_attempt", 1) == 1 and any(s["name"] == "只读核查登录签发事件"
            and s["conclusion"] == "success" for s in job["steps"]), "未核得实际托管日志读取成功")
    same(inspect(book, args, main, "after"), before, "前后检身份、队列或草稿不一致")
    same(release.check_login(approval), fresh, "新登录回执改变")
    expiry = issuer.expiry(fresh["issuer"]["event"]["expires"])
    end = min(utc(args.until), expiry)
    args.until = end.isoformat()
    active(args)
    evidence = dict(login=fresh, diagnosticRun=number, diagnosticJob=job["id"], intent=intent,
                    observedAt=observed.isoformat(), status=active_run["status"], workflowCommit=head,
                    before=sha256(args.output / "before.json"), after=sha256(args.output / "after.json"))
    pin = write(args.output / "diagnosis.json", stable.encoded(evidence))
    diagnosis = dict(commit=head, loginRun=login, diagnosticRun=number, intent=intent,
                     observedAt=observed.isoformat(), until=args.until, reportSha256=pin)
    plan = approval | dict(recovery=recovery(book, book.records[-1], approval, diagnosis))
    args.approval = args.output / "approval.json"
    args.approval_sha256 = write(args.approval, stable.encoded(plan))
    print(json.dumps(dict(archive=NAME, sha256=approval["uploadSha256"], workflowCommit=head, loginRun=login,
                          originalIntent=book.records[-1]["binding"]["intent"], until=args.until,
                          approvalSha256=args.approval_sha256, actionsAllowed=False)), flush=True)
    return plan, Retry(args, main, before, fresh, diagnosis)


class Retry:
    """仅由当次诊断传给原提交过程，不能用旧文件实例化一次命令。"""

    def __init__(self, args, main, before, fresh, diagnosis):
        self.args = args
        self.main = main
        self.queue = queues(before)
        self.login = fresh
        self.diagnosis = diagnosis

    def ready(self, book, binding, checked_login, evidence):
        same(checked_login, self.login, "发送前登录证据已变")
        current = stable.load(evidence / "target" / "receipt.json")
        verify.known_delay(binding, current)
        require(current["main"]["downloadSha256"] == self.main and
                len(current["symbols"]["observations"]) == 3, "主包或 PDB 目标有变")
        live_failure(book, self.main)
        self.check(book, binding, True)

    def check(self, book, binding, writing):
        args = self.args
        active(args)
        if writing:
            number = binding.get("runId")
            same(preflight.queues(args.workflow_commit, args.login_run, {}, publishing=number),
                 self.queue, "发送期间发布队列改变")
            if number:
                require(book.release.run(binding)["status"] in issuer.ACTIVE, "放行前运行已终止")
            read(args.approval, args.approval_sha256)
            read(args.output / "diagnosis.json", self.diagnosis["reportSha256"])
            book.release.head(args.workflow_commit)
        book.pair.unchanged()
        active(args)

    def wait(self, binding):
        title = oidc.run_title(stable.MODE, binding["intent"], stable.Release().batch)
        observe(binding["runId"], binding["workflowCommit"], stable.login.WORKFLOW,
                self.queue["workflows"][stable.login.WORKFLOW]["id"], title)


def session(args):
    require(args.output.is_absolute() and args.output.resolve() == args.output
            and not args.output.is_relative_to(args.work), "须提供独立新目录")
    args.output.mkdir(mode=0o700)
    args.login_run = None
    preflight.checkout(oidc.commit_sha(args.workflow_commit))
    with existing.locked(existing.directory(args.work)):
        book = stable.Ledger(stable.Release(), args.work)
        main = original(book, args)
        item = book.release.item(NAME)
        book.release.check_file(regular(args.bundle / item["path"]), item)
        same(preflight.inventory(existing.directory(args.bundle), regular(args.versions)),
             stable.load(stable.INDEX, stable.INDEX_SHA),
             "冻结清单不一致")
        active(args)
        plan, retry = diagnose(book, args, main)
    if not args.interactive:
        return 0
    remaining = (utc(args.until) - now()).total_seconds()
    require(remaining > 0, "本次确认过期")
    with verify.deadline(remaining):
        return confirm(args, main, plan, retry)


def confirm(args, main, plan, retry):
    require(sys.stdin.isatty(), "只在当前诊断终端确认发送")
    reply = input("批准一次发送请输入 send 和上述审批 SHA-256，其他输入结束本次诊断\n")
    require(reply == "send " + args.approval_sha256, "未确认本次实际归档，停止")
    active(args)
    preflight.checkout(args.workflow_commit)
    with existing.locked(existing.directory(args.work)):
        book = stable.Ledger(stable.Release(), args.work)
        same(original(book, args), main, "原件已变")
        approved = stable.load(args.approval, args.approval_sha256)
        with preflight.sdk_environment(str(args.output)):
            book._submit(args, approved, plan, retry=retry)
        row = book.records[-1]
        write(args.output / "binding.json", stable.encoded(row["binding"]))
    return 0


def main(argv=None):
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("hosted")
    probe = commands.add_parser("diagnose", allow_abbrev=False)
    for name in ("work", "acceptance", "evidence-root", "original-jobs", "bundle", "versions", "output"):
        probe.add_argument("--" + name, type=Path, required=True)
    probe.add_argument("--workflow-commit", required=True)
    probe.add_argument("--until", required=True)
    probe.add_argument("--interactive", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "hosted":
            hosted()
            return 0
        seconds = (utc(args.until) - now()).total_seconds()
        require(0 < seconds <= 3600, "诊断时窗须有效且不超过一小时")
        with verify.deadline(seconds):
            return session(args)
    except VerificationError as error:
        print(str(error), file=sys.stderr)
    except (Exception, KeyboardInterrupt) as error:
        print("操作未完成，只查已有记录", type(error).__name__, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
