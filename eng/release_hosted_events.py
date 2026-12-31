"""同一首次运行的分件事件。只回存严格核对过的脱敏行，不保存整份作业日志。"""

from datetime import datetime, timedelta
import json
import re
from uuid import uuid4

from existing_106_proof import digest, exact, json_bytes, read, same, utc, write
import publish_106_stable as stable
import r5_oidc as oidc
import release_scope_batch as batch
from release_daily import transcript
import stable_106_issuer as issuer
from verify import require

PREFIX = "RANGE106"
STEP = "按核准范围串行上传就绪归档"


def live_step(binding, jobs):
    """尚未放出日志或未启动上传步骤时只等待。仅接收同一首次作业的受理。"""
    active = [r for r in jobs["jobs"] if r["name"] == "stable-batch"]
    if not active or active[0]["status"] != "in_progress":
        return None
    job, = active
    same([job["run_id"], job.get("run_attempt", 1), job["head_sha"]],
         [int(binding["runId"]), 1, binding["inputs"]["workflow_commit"]], "运行中作业身份漂移")
    steps = [s for s in job["steps"] if s["name"] == STEP and s["status"] == "in_progress"]
    if not steps:
        return None
    step, = steps
    return job, step


def job_step(binding, run, jobs):
    selected = "stable-batch"
    names = {selected, stable.MODE, stable.login.MODE, oidc.JOB}
    rows = jobs["jobs"]
    require(len(rows) == jobs["total_count"] == len(names) == len({oidc.github_id(r["id"]) for r in rows})
            and {r["name"] for r in rows} == names, "范围作业集合不符")
    for row in rows:
        same([row["run_id"], row.get("run_attempt", 1), row["head_sha"], row["status"]],
             [int(binding["runId"]), 1, binding["inputs"]["workflow_commit"], "completed"], "作业错绑")
        if row["name"] != selected:
            require(row["conclusion"] == "skipped" and row["steps"] == [], "其他作业未跳过")
    job, = [r for r in rows if r["name"] == selected]
    require(job["conclusion"] == run["conclusion"] in ("success", "failure", "cancelled", "timed_out"),
            "作业终态与运行冲突")
    checkout, sdk = stable.PUSH_STEPS[:2]
    ordered = ["Set up job", checkout, sdk, STEP, "Post " + sdk, "Post " + checkout, "Complete job"]
    actual = [s["name"] for s in job["steps"]]
    if actual and actual[-1] == "Job cleanup":
        # 仅在同一成功作业的末位比对展示别名，保留原步骤与时间供回读。
        cleanup = job["steps"][-1]
        require(len(actual) >= 4 and job["conclusion"] == cleanup["conclusion"] == "success"
                and utc(job["steps"][-2]["completed_at"]) <= utc(cleanup["started_at"])
                <= utc(cleanup["completed_at"]) <= utc(run["updated_at"]), "收尾步骤与成功作业不符")
        actual[-1] = "Complete job"
    require(actual == [n for n in ordered if n in actual] and {checkout, sdk, STEP} <= set(actual)
            and all(s["status"] == "completed" for s in job["steps"]), "缺步骤、乱序或有未知步骤")
    steps = {s["name"]: s for s in job["steps"]}
    step = steps[STEP]
    if step["conclusion"] == "skipped":
        require(job["conclusion"] != "success"
                and any(steps[n]["conclusion"] in ("failure", "cancelled") for n in (checkout, sdk)),
                "未证实上传步骤因前置失败跳过")
    else:
        require(all(steps[n]["conclusion"] == "success" for n in (checkout, sdk))
                and step["conclusion"] in ("success", "failure", "cancelled", "timed_out")
                and (job["conclusion"] != "success" or step["conclusion"] == "success")
                and utc(run["created_at"]) <= utc(steps[checkout]["started_at"]) <= utc(step["started_at"])
                <= utc(step["completed_at"]) <= utc(run["updated_at"]), "上传步骤、运行时序或结论不符")
    return job, step


def emit(binding, event_type, **fields):
    event = dict(type=event_type, batchSha256=digest(stable.encoded(binding)), data=fields)
    print(PREFIX + " " + json.dumps(event, sort_keys=True, separators=(",", ":")), flush=True)


def cli_binding(group, binding, n, exchange, signed):
    target, = [t for t in group["approval"]["targets"] if t["sequence"] == n]
    _, _, version, kind = target["key"]
    name = target["fileName"].removesuffix("." + version + (".nupkg" if kind == "main" else ".snupkg"))
    require(signed.keys() == target["prerequisites"].keys()
            and all(re.fullmatch("[0-9a-f]{64}", value) for value in signed.values()), "缺少签后前置摘要")
    return batch.receipt_key(group, n) | dict(workflowCommit=binding["inputs"]["workflow_commit"],
        runId=binding["runId"], runAttempt=1, fileName=target["fileName"], packageId=name, packageVersion=version,
        kind="nupkg" if kind == "main" else "snupkg", bytes=target["bytes"], uploadSha256=target["sha256"],
        rangeSha256=digest(stable.encoded(binding)), exchange=exchange, signed=signed)


def cli_result(raw, expected):
    requests, status = oidc.cli_result(transcript(raw["requests"]), expected["kind"] == "snupkg", raw["exitCode"])
    fields = {k: expected[k] for k in ("intent", "workflowCommit", "runId", "packageId", "packageVersion",
                                       "kind", "fileName", "uploadSha256")}
    pin = digest(json.dumps(expected, sort_keys=True, separators=(",", ":")).encode())
    require(raw["started"] is True and (type(raw["exitCode"]) is int or raw["exitCode"] is None),
            "CLI 未核实启动")
    same(raw, fields | dict(bindingSha256=pin, runAttempt=1, sdk=oidc.SDK, started=True,
                            exitCode=raw["exitCode"], requests=requests, result=status), "CLI 回执错件或冲突")
    target = [r for r in requests if r["phase"] != "service-index"]
    return status, target


def rejection(folder, pin, receipt):
    """复用原有官方来源及独立核准方式。普通 HTTP 失败本身不证明未受理。"""
    require(re.fullmatch("[0-9a-f]{64}", pin), "官方证明摘要格式不符")
    intent = receipt["intent"]
    root = folder / ("recovery-" + intent)
    proof = json_bytes(read(root / "proof.json", pin))
    require(proof["source"] in ("nuget.org-support", "nuget.org-publisher"), "缺少官方未受理原件")
    name = intent + ".txt"
    read(root / name, proof["referenceSha256"])
    same(proof, dict(source=proof["source"], reference=name, referenceSha256=proof["referenceSha256"],
                     outcome="not-accepted", otherChannelsExcluded=True, noInflight=True, binding=receipt),
         "官方证明与原运行、意向或请求不符")
    return receipt | dict(status="rejected", proofSha256=pin)


def lines(body, step):
    previous = utc(step["started_at"])
    end = (utc(step["completed_at"]) if step.get("completed_at") else issuer.now()) + timedelta(seconds=1)
    for raw in body.replace(b"\r\n", b"\n").split(b"\n"):
        if b"RANGE106 " not in raw and b"NUGET_CLI " not in raw:
            continue
        match = re.fullmatch(rb"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z) (RANGE106|NUGET_CLI) ([ -~]+)", raw)
        require(match, "脱敏事件格式异常")
        stamp = datetime.fromisoformat(match[1].decode())
        require(previous <= stamp < end, "事件时序与上传步骤不符")
        previous = stamp
        yield stamp, match[2], json_bytes(match[3]), raw


def reconcile(group, binding, job, step, body, work, accept, stats, *, permitted, proof, labels=None, live=False):
    """终态也可只恢复一部分。缺结果的开始事件不是未尝试证明。"""
    folder = work / ("read-" + uuid4().hex)
    folder.mkdir(mode=0o700)
    job_id = oidc.github_id(job["id"])
    common = dict(runId=binding["runId"], runAttempt=1, jobId=job_id)
    minimal = {k: step.get(k) for k in ("name", "status", "conclusion", "started_at", "completed_at")}
    observation = common | dict(step=minimal, conclusion=job["conclusion"])
    if job["steps"][-1]["name"] in ("Complete job", "Job cleanup"):
        observation["cleanup"] = {k: job["steps"][-1].get(k) for k in minimal}
    write(folder / "job.json", stable.encoded(observation))
    attempted, receipts, exchanges, signed = [], [], [], {}
    current = seal = first = last = failure = None
    requests = 0
    records = []
    for stamp, marker, event, raw in lines(body, step):
        require(seal is None and step["conclusion"] != "skipped", "终态之后或跳过步骤出现事件")
        if marker == b"NUGET_CLI":
            require(current, "CLI 缺原始启动意向")
            status, targets = cli_result(event, current)
            last = stamp
            requests += len(targets)
            receipt = batch.receipt_key(group, current["sequence"]) | common | dict(
                cli=event, start=current, issuance=exchanges[-1], completedAt=stamp.isoformat())
            if status == "success":
                receipts.append(receipt | dict(status="accepted"))
            else:
                failure = receipt
            current = None
        else:
            exact(event, "type batchSha256 data")
            require(event["batchSha256"] == digest(stable.encoded(binding)), "事件与首次运行错绑")
            data = event["data"]
            if event["type"] == "stop":
                exact(data, "attempted exchanges dependencyWaitSeconds")
                same(data["attempted"], attempted, "终态与已尝试件不符")
                require(type(data["exchanges"]) is int and data["exchanges"] == len(exchanges)
                        and type(data["dependencyWaitSeconds"]) in (int, float)
                        and 0 <= data["dependencyWaitSeconds"] < 3901, "交换数或等待时长不符")
                seal = data
            else:
                n = data["sequence"]
                require(permitted and current is None and failure is None and type(n) is int
                        and n in group["positions"] and n not in attempted, "放行缺失、事件重放或未决后仍在发送")
                if event["type"] == "exchange":
                    exact(data, "sequence exchange source startedAt completedAt expires")
                    start, end = utc(data["startedAt"]), utc(data["completedAt"])
                    require(data["source"] == issuer.SOURCE and type(data["exchange"]) is int
                            and data["exchange"] == len(exchanges) + 1
                            and utc(step["started_at"]) <= start <= end <= stamp < issuer.expiry(data["expires"])
                            and start.timestamp() < group["deadline"]
                            and (not exchanges or (last and last <= start
                                 and start + timedelta(seconds=60) >= issuer.expiry(exchanges[-1]["expires"]))),
                            "签发登记或时序不符")
                    exchanges.append(data)
                else:
                    require(event["type"] == "start" and exchanges
                            and stamp.timestamp() < group["deadline"] and stamp < issuer.expiry(exchanges[-1]["expires"]),
                            "CLI 未获有效签发或已过期")
                    current = cli_binding(group, binding, n, len(exchanges), data["signed"])
                    same(data, current, "启动事件与本件意向不符")
                    require((attempted and exchanges[-1]["sequence"] in attempted) or
                            exchanges[-1]["sequence"] == n, "交换适用件不符")
                    for dep, pin in current["signed"].items():
                        require(signed.setdefault(dep, pin) == pin, "同批前置签后摘要漂移")
                    attempted.append(n)
                    first = first or stamp
        records.append(raw + b"\n")
    raw = b"".join(records)
    write(folder / "events.log", raw)
    if live:
        for receipt in receipts:
            accept(receipt)
        return
    skipped = step["conclusion"] == "skipped"
    complete = seal is not None or skipped
    if stats is not None and complete:
        stats["exchanges"] = len(exchanges)
        if not current:
            stats["uploadAttempts"] = len(attempted)
            if not failure or failure["cli"]["result"] != "unknown":
                stats["targetRequests"] = requests
            stats["uploadSeconds"] = round((last - first).total_seconds(), 3) if first else 0
        stats["dependencyWaitSeconds"] = seal["dependencyWaitSeconds"] if seal else 0
        if not skipped:
            stats["hostedSeconds"] = (utc(job["steps"][-1]["completed_at"])
                                      - utc(job["steps"][0]["started_at"])).total_seconds()
    if step["conclusion"] == "success":
        require(not failure and (not seal or (not current and set(attempted) == set(group["positions"]))),
                "成功终态与分件结果冲突")
    if failure:
        write(folder / "unresolved.json", stable.encoded(failure))
    if proof:
        require(failure and seal and failure["cli"]["result"] == "failed"
                and all(r["status"] not in (201, 202, 409, None) for r in failure["cli"]["requests"]),
                "未受理证明不能覆盖冲突、缺失或可能已成功的响应")
        receipts.append(rejection(work, proof, failure) | dict(priorLabel=labels[failure["sequence"]]))
    if complete:
        for n in group["positions"]:
            if n not in attempted:
                receipts.append(batch.receipt_key(group, n) | common | dict(
                    status="not-started", priorLabel=labels[n], eventsSha256=digest(raw), conclusion=step["conclusion"]))
    for receipt in receipts:
        accept(receipt)
    require(complete and len(receipts) == len(group["positions"]), "原运行结果不明，保留未决意向")
