"""只读重验原第十件的未放行、未发送历史。外层独立核准来源和实时条件。"""

from copy import copy
from dataclasses import dataclass
from io import BytesIO
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from zipfile import ZipFile

import existing_106_public as public
from existing_106_proof import Originals, digest, exact, json_bytes, now, read, regular, same, utc
import publish_106_stable as stable
import release_history
import stable_106_continue as continuation
from stable_106_continue import gate, history, issuer
from verify import require, sha256


@dataclass(frozen=True)
class Anchor:
    """受信集成层独立固定的绝对原址和原字节摘要。不得由命令、环境或证明自报。"""

    root: Path
    registration: Path
    sha256: str


# 固定原执行提交的读者集合，后继工具不能替换旧读者，证据目录中的程序也不能执行。
COMMIT = "e4e768a14455c8f169bcc47f57e4a481df7b10c6"
BASE = ("stable_106_acceptance.py", "stable_106_preflight.py", "publish_106_stable.py",
        "stable_106_consume.py", "stable_106_report.py", "component_106_probe.py", "release_pair.py",
        "release_history.py", "existing_106.py", "existing_106_proof.py", "existing_106_public.py")
EXTRA = ("stable_106_continue.py", "stable_106_exception.py", "stable_106_issuer.py",
         "check_106_stable_login.py", "stable_106_verify.py", "next_major_hosted.py", "r5_oidc.py",
         "ready-106/Component.cs")
SOURCES = ("prefix dispatched snapshot binding approval index login loginRun loginJobs dispatches "
           "run attempt jobs facts assetBefore assetAfter archive manifest versions main symbols")


def _blobs(paths):
    # 每次复核从固定提交重读，按原始长度分帧，不跨核验缓存。
    options = {} if stable.oidc.request_budget.get() is None else {"timeout": stable.oidc.limited(45)}
    request = "".join(f"{COMMIT}:{path}\n" for path in paths).encode()
    raw = subprocess.check_output(["git", "--no-replace-objects", "cat-file", "--batch"],
        input=request, cwd=stable.ROOT, **options, env=dict(PATH=os.defpath, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
                                  GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull))
    stream = BytesIO(raw)
    result = {}
    for path in paths:
        header = stream.readline().split()
        require(len(header) == 3 and header[1] == b"blob" and header[2].isdigit(), "旧读者对象不符")
        size = int(header[2])
        require(size < len(raw), "旧读者对象大小异常")
        result[path] = stream.read(size)
        require(stream.read(1) == b"\n", "旧读者对象截断")
    require(not stream.read(), "旧读者对象多余")
    return result


def legacy_reader():
    blobs = _blobs([*("eng/" + name for name in BASE + EXTRA), stable.login.WORKFLOW])

    def pins(names):
        return {name: digest(blobs["eng/" + name]) for name in names}

    base = digest(stable.encoded(pins(BASE)))
    workflow = digest(blobs[stable.login.WORKFLOW])
    return digest(stable.encoded(pins(EXTRA) | dict(reader=base, workflow=workflow)))


def _jobs(binding, run, jobs, *, login=False):
    # 先核原始完整步骤，再使用旧读者省略跳过的限定上传步骤。
    if login:
        names = stable.LOGIN_STEPS[:-1] + [stable.ISSUE_LOGIN, stable.LOGIN_STEPS[-1]]
        order = [stable.login.MODE, stable.MODE, stable.oidc.JOB]
        numbers = [*range(1, 8), 14, 15]
        conclusions = ["success"] * 3 + ["skipped"] * 2 + ["success"] * 4
    else:
        names = stable.PUSH_STEPS + [stable.ISSUE_PUSH, "Post 准备 NuGet CLI"]
        order = [stable.MODE, stable.oidc.JOB, stable.login.MODE]
        numbers = [*range(1, 10), 17, 18, 19]
        conclusions = ["success"] * 3 + ["failure"] + ["skipped"] * 6 + ["success"] * 2
    labels = ["Set up job", *names, "Post " + stable.CHECKOUT, "Complete job"]
    exact(jobs, "jobs total_count")
    rows = jobs["jobs"]
    require(type(jobs["total_count"]) is int and jobs["total_count"] == len(rows) == 3, "原作业数量不符")
    ids = set()
    for i, job in enumerate(rows):
        job_id = stable.oidc.github_id(job["id"])
        require(job_id not in ids, "作业编号重复")
        ids.add(job_id)
        same(job, dict(id=int(job_id), run_id=run["id"], run_attempt=1, head_sha=binding["workflowCommit"],
                       name=order[i], status="completed", conclusion="skipped" if i else run["conclusion"],
                       started_at=job["started_at"], completed_at=job["completed_at"], steps=[] if i else job["steps"]),
             "作业身份、次序、轮次或结果不符")
        # 跳过的空作业没有执行区间，原件两时间戳可倒序。
        for field in ("started_at", "completed_at"):
            require(utc(run["run_started_at"]) <= utc(job[field]) <= utc(run["updated_at"]), "作业时间越界")
    active = rows[0]
    previous = utc(active["started_at"])
    require(len(active["steps"]) == len(labels), "原始业务或外围步骤不完整")
    for step, name, number, status in zip(active["steps"], labels, numbers, conclusions, strict=True):
        start, end = step["started_at"], step["completed_at"]
        same(step, dict(name=name, number=number, status="completed", conclusion=status,
                        started_at=start, completed_at=end), "原始步骤、顺序或结果不符")
        require(previous <= utc(start) <= utc(end) <= utc(active["completed_at"]), "步骤时序不符")
        previous = utc(end)
    facts = stable.Release.job_facts(jobs, run["conclusion"], login_only=login, prior_failure=not login)
    return facts, ids


def _runs(release, row, data, started):
    b = row["binding"]
    login, run, attempt = data["loginRun"], data["run"], data["attempt"]
    workflow = int(stable.oidc.github_id(login["workflow_id"]))
    for value, mode, run_id, intent, result in (
        (login, stable.login.MODE, b["loginRun"], "", "success"),
        (run, stable.MODE, b["runId"], b["intent"], "failure"),
        (attempt, stable.MODE, b["runId"], b["intent"], "failure"),
    ):
        same(value, dict(id=int(run_id), actor=b["publisher"], triggering=b["publisher"], run_attempt=1,
                         event="workflow_dispatch", head_branch="main", head_sha=b["workflowCommit"],
                         repo=b["repository"], head_repo=b["repository"], path=b["workflow"], workflow_id=workflow,
                         status="completed", conclusion=result,
                         display_title=stable.oidc.run_title(mode, intent, release.batch), created_at=value["created_at"],
                         run_started_at=value["run_started_at"], updated_at=value["updated_at"]),
             "原运行身份、轮次或终态不符")
        require(utc(value["created_at"]) <= utc(value["run_started_at"]) <= utc(value["updated_at"]) <= started,
                "运行时序不符")
    same(attempt, run | dict(updated_at=attempt["updated_at"]), "首次尝试与当前运行冲突")
    # 当时同提交派发清单只有本件的排队记录和仅登录。实时唯一性另核。
    summary = [{k: value[k] for k in ("id", "created_at", "head_sha", "event", "run_attempt", "status", "conclusion")}
               for value in (run, login)]
    summary[0].update(status="queued", conclusion=None)
    same(data["dispatches"], dict(total_count=2, runs=summary), "原提交派发清单不符")
    require(utc(login["updated_at"]) <= utc(row["createdAt"]) <= utc(run["created_at"]), "登录或派发时序不符")
    success, previous = _jobs(b, login, data["loginJobs"], login=True)
    step = data["loginJobs"]["jobs"][0]["steps"][5]
    claim = issuer.check(data["login"]["issuer"]["event"], b, "login", success["jobId"],
                         step["started_at"], step["completed_at"])
    same(data["login"], success | dict(issuer=claim), "仅登录签发原件不符")
    require(utc(run["updated_at"]) < issuer.expiry(claim["event"]["expires"]), "原运行已超过登录期限")
    facts, jobs = _jobs(b, run, data["jobs"])
    same(data["facts"], facts, "首次作业与原七步回执冲突")
    require(not previous & jobs, "登录与上传作业重复")
    asset = data["assetBefore"]
    same(asset, dict(id=int(b["assetId"]), name=b["fileName"], state="uploaded", size=b["bytes"],
                     digest="sha256:" + b["uploadSha256"], label="", updated_at=asset["updated_at"]),
         "原附件已放行或错绑")
    require(utc(asset["updated_at"]) <= utc(row["createdAt"]), "原附件已更改")
    same(data["assetAfter"], asset, "原附件或放行标记漂移")
    return previous | jobs


def _archive(b, archive, *, before=False):
    url = public.fetch.urls(b["packageId"], b["packageVersion"])[b["fileName"]]
    target = "https://globalcdn.nuget.org/symbol-packages/" + b["fileName"].lower()
    expected = dict(requestedUrl=url, url=url, effectiveUrl=target, recordedAt=archive["recordedAt"], httpStatus=404)
    same(archive, expected if before else expected | dict(bodyReturned=False), "符号归档路由、占用或响应不符")
    return utc(archive["recordedAt"])


def _pending(folder, b, observation, package, signed, pdb, expected):
    name, version = b["packageId"], b["packageVersion"]
    symbols, main = observation["symbols"], observation["main"]
    same(observation, dict(packageId=name, version=version, manifestSha256=stable.MANIFEST_SHA,
                           recordedAt=observation["recordedAt"], main=main, symbols=symbols, status="pending"),
         "原公开观察状态或身份不符")
    release_history._payload(folder, package, dict(public={k: v for k, v in observation.items() if k != "symbols"}))
    url = public.fetch.endpoint(stable.public.package_url(name, version))
    same(main["observations"], [dict(url=url, effectiveUrl=url, httpStatus=200)], "签后主包路由或结果不符")
    require(main["downloadSha256"] == signed, "与第九件实际消费签后主包不符")
    signature = main["signature"]
    log = read(folder / "signature.log", signature["logSha256"])
    certificates = json_bytes(regular(folder / "repository-signatures.json").read_bytes())
    for key, url in (("serviceIndex", "service.json"), ("readback", "certificates.json")):
        endpoint = public.fetch.endpoint(public.fetch.RESOURCES[url])
        same(certificates[key], dict(url=endpoint, effectiveUrl=endpoint, httpStatus=200), "仓库签名索引来源不符")
    index = certificates["index"]
    require(index["allRepositorySigned"] is True and log.decode().splitlines()[-1] == "退出码 0",
            "签名覆盖或验签退出码不符")
    fingerprints = [item["fingerprints"][public.check.SHA256_OID].upper() for item in index["signingCertificates"]]
    report = public.signature_report(log.decode(), fingerprints)
    same(signature, report | dict(logSha256=digest(log)), "签名原件不符")
    read(folder / Path(package["dll"]["path"]).name, package["dll"]["sha256"])
    line, blank, exit_code = regular(folder / "codeview.log").read_text().splitlines()
    debug = json_bytes(line)
    exact(debug, "name guid stamp age checksum")
    public.check.check_debug(debug, pdb, expected)
    urls = public.pdb_urls(debug)
    require(not blank and exit_code == "退出码 0" and debug["name"] == Path(package["pdb"]["path"]).name
            and len(urls) == 3, "原调试标识或符号地址不完整")
    same(symbols, dict(dllSha256=package["dll"]["sha256"], debug=debug,
                       observations=[dict(url=u, effectiveUrl=u, httpStatus=404, retryAfter=None) for u in urls]),
         "符号服务地址不符、占用或未决")
    return utc(observation["recordedAt"])


def _observations(book, row, data, signed, started):
    b = row["binding"]
    package = book.release.packages[b["packageId"]]
    expected = data["manifest"]["inputs"]["binaries"][b["packageId"]]["pdb"]
    with ZipFile(BytesIO(data["symbols"])) as archive:
        pdb = archive.read(package["pdb"]["path"])
    require(digest(pdb) == package["pdb"]["sha256"], "定稿 PDB 不符")
    root = book.work.parent
    gate_dir = gate.directory(root / ("gate-" + b["intent"]))
    archive = _archive(b, json_bytes(regular(gate_dir / "symbol-archive.json").read_bytes()), before=True)
    target = gate.directory(gate_dir / "target")
    before = _pending(target, b, json_bytes(regular(target / "receipt.json").read_bytes()), package, signed, pdb, expected)
    after = _archive(b, data["archive"])
    require(archive <= before <= utc(row["createdAt"]) and after <= started, "原占用观察时点不符")
    for receipt in book.history(row, data["facts"]):
        folder = book.work / row["receipt"] / receipt["evidence"]
        same(receipt, dict(binding=b, facts=data["facts"], proofSha256=None, accepted=False,
                           public=receipt["public"], status="pending", evidence=folder.name),
             "原正式回执有受理、补证、冲突或错绑")
        same(receipt["public"], json_bytes(regular(folder / "receipt.json").read_bytes()), "原公开回执冲突")
        observed = _pending(folder, b, receipt["public"], package, signed, pdb, expected)
        require(max(utc(data[key]["updated_at"]) for key in ("attempt", "run")) <= observed <= after,
                "原正式观察不在原失败和归档复核之间")
    return after


def _index(book, root, path, index, row):
    expected = dict(schemaVersion=2, inventorySha256=stable.INDEX_SHA, history=index["history"], items={},
                    ledgerSha256=continuation.prefix_sha(book, 9), pairLedgerSha256=book.pair.ledger_sha)
    same(index, expected, "原续接索引或前置不符")
    exact(index["history"], "approval rule close evidence summary audit post_scope index")
    paths = {key: gate.relative(root, name) for key, name in index["history"].items()}
    require(digest(os.fsencode(os.path.relpath(paths["approval"], book.work.parent))) == continuation.LOCATION
            and root == Path(os.path.commonpath((book.work.parent, paths["approval"]))), "第九件例外定位不符")
    decision, proof = history._decisions(paths["approval"], continuation.APPROVAL,
                                         paths["rule"], paths["close"], paths["evidence"])
    past = json_bytes(read(paths["index"], proof["indexSha256"]))
    entry = past["items"]["9"]
    prior = expected | dict(schemaVersion=1, items={"9": entry})
    del prior["history"]
    same(past, prior, "第九件索引不符")
    same(continuation.binding(index, legacy_reader()), row["acceptance"], "原读者、索引或第九件核准错绑")
    require(read(path, row["acceptance"]["acceptanceSha256"]) == stable.encoded(index), "原索引编码不符")
    return paths, decision, proof, entry


def _original(book, row, data, sources):
    b = row["binding"]
    exact(row, "binding createdAt status receipt permitAttempted acceptance observation receiptSha256 approvalSha256")
    require(row["status"] == "pending" and row["permitAttempted"] is False
            and b["workflowCommit"] == COMMIT and b["sequence"] == 10 and b["kind"] == "snupkg"
            and stable.hosted.valid_intent(b["intent"]) and row["receipt"] == "evidence-" + b["intent"]
            and stable.hosted.valid_intent(row["observation"])
            and b["assetsSha256"] == book.records[0]["binding"]["assetsSha256"]
            and all(prev.get("binding", {}).get("loginRun") != b["loginRun"] for prev in book.records[:9]),
            "非原第十件唯一未放行末行")
    book.release.workflow_transition(b)
    gate.consume.check_pair(book.records[8]["binding"], b)
    frozen = book.release.historical_approval(b)
    same(b, frozen | dict(intent=b["intent"], runId=stable.oidc.github_id(b["runId"]), assetsSha256=b["assetsSha256"]),
         "原绑定身份不符")
    same(data["binding"], b, "原绑定与原账不符")
    approval = frozen | dict(acceptance=row["acceptance"])
    same(data["approval"], approval, "原审批不符")
    require(sources["approval"]["sha256"] == row["approvalSha256"] == digest(stable.encoded(approval)),
            "原审批原文不符")
    same(data["prefix"], book.release.identity | dict(records=book.records[:9]), "原九行快照不符")
    dispatched = {k: v for k, v in row.items() if k not in ("observation", "receiptSha256")}
    dispatched["status"] = "intent"
    same(data["dispatched"], book.release.identity | dict(records=book.records[:9] + [dispatched]),
         "原派发运行号、意向或初始行不符")
    same(data["snapshot"], book.release.identity | dict(records=book.records[:9] + [row]), "查账后十行不符")
    require(sources["prefix"]["sha256"] == continuation.prefix_sha(book, 9), "原九行字节不符")
    read(book.work / row["receipt"] / row["observation"] / "result.json", row["receiptSha256"])
    index = stable.load(stable.INDEX, stable.INDEX_SHA)
    require(sources["manifest"]["sha256"] == stable.MANIFEST_SHA
            and sources["versions"]["sha256"] == index["versionsSha256"]
            and data["versions"][b["packageId"]] == b["packageVersion"], "定稿清单或版本表不符")
    bundle = Path(sources["manifest"]["reference"]).parent
    for key, item in zip(("main", "symbols"), index["archives"][8:10], strict=True):
        require(sources[key]["sha256"] == item["sha256"] and sources[key]["bytes"] == item["bytes"]
                and sources[key]["reference"] == (bundle / item["path"]).as_posix(), "冻结主符原件不符")


def _snapshot(book, anchor, record, row, args, paths, entry, replaced, history_only):
    root = book.work.parent
    for folder in (anchor.registration.parent, args.acceptance.parent, root):
        require(not os.path.lexists(folder / "conflict") and
                (history_only or not os.path.lexists(folder / "revoked")), "登记撤销或出现冲突")
    ticket = row["binding"]["intent"]
    require(not any(p.name.startswith("readback-") or p.name in ("existing-" + ticket, "recovery-" + ticket)
                    for p in root.iterdir()), "出现未归账、补证或恢复材料")
    files, stamps, reader = continuation.snapshot(book, args, paths, {"9": entry})
    require(files["ledger/ledger.json"] == book.ledger_sha == continuation.prefix_sha(book, 10),
            "当前账本已变或原序编码不符")
    # 新回执由外层按当前阶段独立复验，不允许其目录覆盖旧回执。
    if replaced:
        new = book.records[9]
        name = new["binding"]["intent"]
        require(stable.hosted.valid_intent(name) and new["receipt"] == "evidence-" + name
                and new["receipt"] != row["receipt"], "新旧回执位置冲突")
        files = {k: v for k, v in files.items() if not k.startswith("ledger/" + new["receipt"] + "/")}
    ledgers = files.copy()
    pending = [gate.directory(root / ("gate-" + ticket))]
    while pending:
        folder = pending.pop()
        stamps[folder] = history._stamp(folder)
        for path in folder.iterdir():
            if path.is_dir():
                pending.append(gate.directory(path))
            else:
                stamps[path] = history._stamp(path)
                files[path.relative_to(root).as_posix()] = sha256(regular(path))
    pins = {name: dict(bytes=stamps[root / name][-1], sha256=value) for name, value in files.items()}
    snapshot = record["sources"]["snapshot"]
    pins["ledger/ledger.json"] = dict(bytes=snapshot["bytes"], sha256=snapshot["sha256"])
    same(record["files"], pins, "原双账、观察、门禁或指针清单已变")
    for path in (anchor.registration, *(gate.relative(anchor.root, v["reference"]) for v in record["sources"].values())):
        stamps[path] = history._stamp(regular(path))
        stamps[path.parent] = history._stamp(path.parent)
    return ledgers, stamps, reader


def review(work, *, anchor=None, replacement=None, history_only=False):
    """构造完成后重读。专用登记后传入已校验当前账，外层仍须核当前行、动态条件和撤销。"""
    started = now()
    require(isinstance(anchor, Anchor) and anchor.root.is_absolute() and anchor.registration.is_relative_to(anchor.root)
            and type(history_only) is bool, "缺独立原址登记")
    root = gate.directory(anchor.root)
    record = json_bytes(read(anchor.registration, anchor.sha256))
    exact(record, "schemaVersion registration ledger sources files bindingSha256 recordedAt expiresAt")
    same(record["schemaVersion"], 1, "原失败登记版本不符")
    require(anchor.registration == gate.relative(root, record["registration"])
            and utc(record["recordedAt"]) < utc(record["expiresAt"]), "原登记位置或期限不符")
    require(gate.directory(work) == gate.relative(root, record["ledger"]) and work.name == "ledger"
            and utc(record["recordedAt"]) <= started and (history_only or started < utc(record["expiresAt"])),
            "原账位置或登记时间不符")
    sources = record["sources"]
    exact(sources, SOURCES)
    original = Originals(root)
    raw = {key: original.get(value) for key, value in sources.items()}
    data = {k: json_bytes(v) for k, v in raw.items() if k not in ("main", "symbols")}
    data["symbols"] = raw["symbols"]
    replaced = replacement is not None
    book = replacement if replaced else stable.Ledger(stable.Release(), work)
    require(book.work == work and len(book.records) == 10 and book.release.identity["scope"] == history.SCOPE
            and book.release.batch.tag == "v10.6.0" and book.verified_prefix() >= 9
            and book.pair and book.pair.progress()["pairLinked"] == [5, 6], "原批、双账或前置不符")
    book.require_standard(10)
    row = book.records[9]["unsent"]["prior"] if replaced else book.records[9]
    require(record["bindingSha256"] == digest(stable.encoded(row["binding"])), "原绑定排序摘要不符")
    args = SimpleNamespace(evidence_root=root, acceptance=gate.relative(root, sources["index"]["reference"]))
    paths, decision, proof, entry = _index(book, root, args.acceptance, data["index"], row)

    def snapshot():
        return _snapshot(book, anchor, record, row, args, paths, entry, replaced, history_only)

    before = snapshot()
    read(paths["approval"], continuation.APPROVAL)
    read(paths["index"], proof["indexSha256"])
    for key in ("rule", "close", "evidence"):
        read(paths[key], decision[key + "Sha256"])
    _original(book, row, data, sources)
    # 校验快照的旧序编码，包括当前账已关联专用行的情况。
    old = copy(book)
    old.records = book.records[:9] + [row]
    require(continuation.prefix_sha(old, 10) == sources["snapshot"]["sha256"], "原十行快照字节不符")
    rows, exception = continuation.replay(old, args, paths, decision, proof, entry, before[0], started)
    jobs = _runs(book.release, row, data, started)
    used = {v["jobId"] for v in rows["9"]["credentials"].values()}
    for ledger in (book, book.pair):
        for prior in ledger.records[:9]:
            if "recordType" in prior:
                continue
            for previous in (prior, prior.get("recovery", {}).get("prior")):
                if previous and "observation" in previous:
                    path = ledger.work / previous["receipt"] / previous["observation"] / "result.json"
                    used.add(json_bytes(read(path, previous["receiptSha256"]))["facts"].get("jobId"))
    require(not jobs & used, "作业跨件复用")
    observed = _observations(book, row, data, proof["signedSha256"], started)
    require(utc(decision["recordedAt"]) <= utc(data["loginRun"]["created_at"])
            and observed <= utc(record["recordedAt"]), "原决定、登录、查账与登记时序不符")
    book.pair.unchanged()
    check = Originals(root)
    require(read(anchor.registration, anchor.sha256) and all(check.get(v) == raw[k] for k, v in sources.items())
            and before == snapshot(), "复核期间原件漂移")
    end = now()
    require(started <= end and (history_only or end < utc(record["expiresAt"])), "时钟回退或登记已过期")
    return dict(actionsAllowed=False, reviewCandidate=None, verifiedPrefix=9, historyOnly=history_only or replaced,
                original=data["snapshot"]["records"][9], ledgerSha256=sources["snapshot"]["sha256"],
                pairLedgerSha256=book.pair.ledger_sha,
                bindingSha256=record["bindingSha256"], registrationSha256=anchor.sha256, exception=exception,
                consumption=rows["9"]["consumption"], login=data["login"], disposition="unknown",
                jobIds=sorted(jobs), facts=data["facts"], label="")
