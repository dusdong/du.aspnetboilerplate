"""普通范围的控制端和首次托管作业。只传冻结序号、来源、期限和摘要。"""

from datetime import timedelta
import json
import os
from pathlib import Path
import re
import time
import traceback
from uuid import uuid4
from zipfile import ZipFile

from existing_106_proof import digest, same, utc, write
import release_hosted as host
import release_hosted_events as events
import release_scope_batch as batch
import release_scope
import release_readiness as readiness
import publish_106_stable as stable
import stable_106_issuer as issuer
import r5_oidc as oidc
from verify import require, sha256

MODE = "stable-batch"
WORKFLOW_BLOB = "7b3f49da5edd819393bc62338a32b7cc46872a1e"
WORKFLOW = stable.login.WORKFLOW
ACTIONS = ["inspect", "dispatch", "permit", "exchange", "push", "verify"]


def frozen(release, positions):
    rows = {r["sequence"]: r for r in release.items.values()}
    require(positions and all(type(n) is int and 15 <= n <= 52 for n in positions)
            and positions == sorted(set(positions)), "非普通范围或选择重复、乱序")
    return [rows[n] for n in positions]


def selection(release, inputs):
    """工作流和控制端均用已固定索引重建整份公开选择，不能采信首件或调用方的键。"""
    fields = json.loads(inputs["archive"], object_pairs_hook=stable.unique)
    positions = fields["positions"]
    rows = frozen(release, positions)
    source = oidc.NUGET_SOURCE
    targets = [dict(sequence=r["sequence"], fileName=r["fileName"], bytes=r["bytes"], sha256=r["sha256"],
                    prerequisites=r["dependencies"],
                    key=[source, r["packageId"].lower(), r["version"], readiness.KINDS[r["kind"]]]) for r in rows]
    plan = dict(mode=batch.MODE, source=source, workflow=WORKFLOW, workflowCommit=oidc.commit_sha(inputs["workflow_commit"]),
                productionCommit=release.frozen_main, manifestSha256=stable.MANIFEST_SHA,
                revisionManifestSha256=readiness.REVISION_SHA, draftId=oidc.github_id(inputs["draft_id"]),
                expires=fields["expires"], actions=ACTIONS, isolated=False, targets=targets)
    group = dict(approval=plan, intent=inputs["intent"], positions=positions,
                 selectionSha256=batch.checksum(plan, positions), deadline=fields["deadline"])
    require(stable.hosted.valid_intent(group["intent"]) and re.fullmatch("[0-9a-f]{64}", fields["assetsSha256"])
            and type(group["deadline"]) in (float, int)
            and 0 < group["deadline"] <= utc(plan["expires"]).timestamp(), "批次意向、附件集合或截止不符")
    same(inputs, dispatch_inputs(group, fields["assetsSha256"], oidc.github_id(inputs["asset_id"])),
         "工作流输入与受信范围不符")
    return group


def dispatch_inputs(group, assets, carrier):
    plan = group["approval"]
    archive = dict(positions=group["positions"], expires=plan["expires"], deadline=group["deadline"],
                   selectionSha256=group["selectionSha256"], assetsSha256=assets)
    return dict(mode=MODE, workflow_commit=plan["workflowCommit"], tag_commit=stable.ISSUER_TAG[3],
                tag_object=stable.ISSUER_TAG[2], archive=json.dumps(archive, sort_keys=True, separators=(",", ":")),
                draft_id=plan["draftId"], asset_id=carrier, intent=group["intent"], login_run="")


def permit(binding):
    label = "batch106:" + digest(stable.encoded(binding))
    require(len(label.encode("ascii")) <= 100, "范围标记过长")
    return label


def tag(release, base, row):
    release.release_tag(base | dict(scope=host.SCOPE, scopeMode=MODE, fileName=row["fileName"]))


def assets(release, draft):
    return oidc.draft_assets(draft, release.batch, lengths=release.lengths, stable_target=stable.ISSUER_TAG[3])


def snapshot(all_assets, rows, *, label=None):
    """固定全部附件及历史标记。仅还原已核实的本次放行，拒绝改标、换件或另选载体。"""
    state = {}
    for name, row in all_assets.items():
        mark = row.get("label")
        require(mark is None or isinstance(mark, str), "草稿附件标记异常")
        state[name] = [oidc.github_id(row["id"]), mark or ""]
    if label:
        found = [name for name, (_, mark) in state.items() if mark == label]
        require(len(found) == 1, "未证实本次唯一范围放行")
        state[found[0]][1] = ""
    available = [row["fileName"] for row in rows if not state[row["fileName"]][1]]
    require(available, "待发件无空白放行载体，停止查证，不覆盖旧标记")
    require(not label or found == available[:1], "范围放行载体错绑")
    return digest(stable.encoded(state)), state[available[0]][0]


def recheck_assets(release, rows, binding, *, permitted):
    inputs = binding["inputs"]
    data = assets(release, inputs["draft_id"])
    actual = snapshot(data, rows, label=permit(binding) if permitted else None)
    same(actual, [json.loads(inputs["archive"])["assetsSha256"], inputs["asset_id"]], "附件或标记漂移")
    return data


def vacant(row, work, check, *, dll=None, tools=None):
    """主包兼查登记和下载。符号占用由同版 DLL 指向的服务和归档共同判断。"""
    work.mkdir()
    check()
    archive = host.observation(row, row["fileName"], work)
    require(archive["httpStatus"] in (200, 404), "归档占用未核明")
    if row["kind"] == "nupkg":
        check()
        status = host.observation(row, "registration.json", work)["httpStatus"]
        require(status == archive["httpStatus"], "主包精确登记与下载不一致")
        return status == 404
    if archive["httpStatus"] == 200:
        require(archive["sha256"] == row["sha256"], "同名符号归档与冻结实物不符")
        return False
    check()
    debug = tools.symbol(work, dll)
    require(debug["name"] == dll.with_suffix(".pdb").name, "符号名与 DLL 不符")
    headers = {"SymbolChecksum": debug["checksum"], "SymbolChecksumValidationSupported": "1"}
    for i, url in enumerate(host.evidence.pdb_urls(debug)):
        check()
        response, data = stable.public.OfficialNuGet(20).get(url, headers=headers)
        write(work / f"service-{i}.json", stable.encoded(response))
        require(response["url"] == url and response["httpStatus"] == 404 and data is None,
                "服务 PDB 已存在或占用未核明")
    return True


def extract_dll(main, package, folder):
    path = package["dll"]["path"]
    target = folder / Path(path).name
    with ZipFile(main) as z:
        write(target, z.read(path))
    require(sha256(target) == package["dll"]["sha256"], "同版主包 DLL 摘要不符")
    return target


def prepare(channel, items, work, check):
    channel.prepared = channel.prepared_dispatch = None
    check()
    release = channel.release
    head = channel.base["workflowCommit"]
    rows = [channel.row(item) for item in items]
    same(rows, frozen(release, [r["sequence"] for r in rows]), "待发冻结身份不符")
    require(issuer.now() < utc(channel.expires), "核准期限已过")
    work.mkdir(mode=0o700)
    host.preflight.checkout(head)
    check()
    host.account()
    check()
    release.head(head)
    check()
    tag(release, channel.base, rows[0])
    check()
    current = assets(release, channel.base["draftId"])
    result, writes, tools = {}, [], None
    for row, item in zip(rows, items):
        check()
        n = row["sequence"]
        folder = work / str(n)
        folder.mkdir()
        release.check_file(channel.final / row["path"], row)
        dll = None
        if row["kind"] == "snupkg":
            # 预检占用只用本地已验 DLL，不要求同批主包此时已公开。
            main = channel.row(channel.items[n - 1])
            release.check_file(channel.final / main["path"], main)
            dll = extract_dll(channel.final / main["path"], release.packages[row["packageId"]], folder)
            tools = tools or stable.public.Dotnet(work, sdk_config=stable.public.SDK_CONFIG)
        if vacant(row, folder / "target", check.poll, dll=dll, tools=tools):
            result[n] = dict(status="absent")
            writes.append(row)
        else:
            result[n] = channel.verify_batch(item, folder / "checks", check)
            require(result[n]["status"] == "verified", "已占用目标未通过完整验收")
    if writes:
        digest_and_carrier = snapshot(current, writes)
        for row in writes:
            label = current[row["fileName"]].get("label")
            if label:
                item = channel.items[row["sequence"]]
                folder, state, _ = release_scope.attempt(work.parent, item, False)
                require(state in batch.RETRY and (folder / "outcome.json").is_file()
                        and stable.load(folder / "outcome.json")["result"]["priorLabel"] == label,
                        "已有放行标记，须核实原运行")
        check()
        host.idle()
        channel.prepared = (writes, digest_and_carrier)
    return result


def run_info(release, binding, check, *, waiting=False):
    inputs, number = binding["inputs"], binding["runId"]
    check()
    workflow = oidc.github("actions/workflows/" + stable.hosted.WORKFLOW)
    require(workflow["path"] == WORKFLOW and (not waiting or workflow["state"] == "active"), "发布工作流漂移")
    check()
    first = oidc.github(f"actions/runs/{number}/attempts/1", include_status=True)
    check()
    current = oidc.github(f"actions/runs/{number}", include_status=True)
    title = oidc.run_title(MODE, inputs["intent"], release.batch)
    if not waiting and first["status"] in issuer.ACTIVE and current["status"] == "completed":
        # 两次 GET 之间正常结束。再取首次运行的终态，不以其中一个响应推断结果。
        check()
        first = oidc.github(f"actions/runs/{number}/attempts/1")
    run = issuer.checked_run(first, current, number, inputs["workflow_commit"], title,
                             pending_title="Framework 10.6 预发布 NuGet" if waiting else None)
    require(oidc.github_id(run["workflow_id"]) == oidc.github_id(workflow["id"]), "工作流 ID 不符")
    if waiting:
        require(run["status"] != "completed", "已终止的运行不得放行")
        if run["display_title"] != title or current["display_title"] != title:
            return run | dict(status="pending")
    return run


def dispatch_guard(group, check):
    def poll():
        check.poll()
        require(issuer.now().timestamp() < group["deadline"], "派发或放行超时")
    return release_scope.BatchGuard(poll, check.source)


def prepare_dispatch(channel, group, work, check):
    """登记标记仍在时完成全部只读检查，失败可证明未曾尝试派发。"""
    channel.prepared_dispatch = None
    release = channel.release
    rows = frozen(release, group["positions"])
    require(channel.prepared and channel.prepared[0] == rows, "缺本批预检或选择已变")
    inputs = dispatch_inputs(group, *channel.prepared[1])
    channel.prepared = None
    plan = group["approval"]
    same(selection(release, inputs), group | dict(approval=batch.selection(plan, group["positions"])),
         "本机批准与受信冻结选择不符")
    require(inputs["draft_id"] == channel.base["draftId"] and inputs["workflow_commit"] == channel.base["workflowCommit"]
            and plan["expires"] == channel.expires and set(group["positions"]) <= set(plan["writeCandidates"]),
            "派发超出核准")
    require(not channel.not_accepted_sha256, "官方未受理证明只限查原运行")

    guard = dispatch_guard(group, check)
    guard()
    work.mkdir(mode=0o700)
    write(work / "dispatch.json", stable.encoded(inputs))
    guard()
    host.account()
    guard()
    workflow = oidc.github("actions/workflows/" + stable.hosted.WORKFLOW)
    require(workflow["path"] == WORKFLOW and workflow["state"] == "active", "工作流不可派发")
    guard()
    host.idle()
    guard()
    release.head(inputs["workflow_commit"])
    guard()
    tag(release, channel.base, rows[0])
    guard()
    recheck_assets(release, rows, dict(inputs=inputs), permitted=False)
    guard()
    channel.prepared_dispatch = (stable.encoded(group), work, rows, inputs)


def send(channel, group, work, check, accept, stats):
    """范围执行器已作最终核权并撤下登记标记。消耗同批准备结果即派发，不再预检。"""
    prepared, channel.prepared_dispatch = channel.prepared_dispatch, None
    require(prepared and prepared[:2] == (stable.encoded(group), work), "缺本次派发准备或原意向已变")
    rows, inputs = prepared[2:]
    response = host.github_write(stable.hosted.DISPATCH_PATH, "POST", dict(ref="main", inputs=inputs))
    release = channel.release
    guard = dispatch_guard(group, check)
    binding = dict(inputs=inputs, runId=oidc.github_id(response["workflow_run_id"]), runAttempt=1)
    stats["dispatches"] = 1
    write(work / "binding.json", stable.encoded(binding))
    while True:
        try:
            run = run_info(release, binding, guard.poll, waiting=True)
        except oidc.GitHubHTTPError as error:
            if error.status != 404:
                raise
        else:
            if run["status"] == "in_progress":
                break
        guard.poll()
        time.sleep(5)
    guard()
    tag(release, channel.base, rows[0])
    guard()
    host.account()
    guard()
    release.head(inputs["workflow_commit"])
    guard()
    recheck_assets(release, rows, binding, permitted=False)
    label = permit(binding)
    write(work / "permit.json", stable.encoded(dict(binding=binding, label=label)))
    guard()
    require(run_info(release, binding, guard, waiting=True)["status"] == "in_progress", "运行不可放行")
    guard()
    require(all(q["runId"] == binding["runId"] for q in host.queues()), "范围放行前有其他在途作业")
    guard()
    result = host.github_write("releases/assets/" + inputs["asset_id"], "PATCH", dict(label=label))
    require(result["label"] == label and oidc.github_id(result["id"]) == inputs["asset_id"], "范围放行响应不符")
    guard()
    recheck_assets(release, rows, binding, permitted=True)
    stats["permits"] = 1
    return inspect(channel, group, work, guard, accept, stats=stats)


def inspect(channel, group, work, check, accept, *, stats=None, review_run=None):
    """仅核原运行。新只读许可不改变原绑定中的执行来源或截止时间。"""
    require(work.is_dir() and not work.is_symlink(), "缺原始托管目录")
    release = channel.release
    rows = frozen(release, group["positions"])
    inputs = stable.load(work / "dispatch.json")
    same(selection(release, inputs), group | dict(approval=batch.selection(group["approval"], group["positions"])),
         "原批次派发意向不符")
    require(inputs["draft_id"] == channel.base["draftId"], "原批次草稿已变")
    check()
    path = work / "binding.json"
    if review_run is not None:
        require(review_run == batch.REVIEW_RUN and channel.not_accepted_sha256 is None
                and digest(stable.encoded(group)) == batch.REVIEW_GROUP, "风险裁决范围或证明不符")
        require(path.is_file(), "风险裁决缺原运行绑定")
        same(stable.load(work.parent.parent / ("dispatching-" + group["intent"] + ".json"), batch.REVIEW_GROUP),
             group, "原派发记录不符")
    if path.exists():
        binding = stable.load(path, batch.REVIEW_BINDING if review_run is not None else None)
        number = oidc.github_id(binding["runId"])
    else:
        require(not path.is_symlink(), "原运行绑定路径异常")
        runs = oidc.github(f"actions/workflows/{stable.hosted.WORKFLOW}/runs?branch=main&event=workflow_dispatch"
                           f"&head_sha={inputs['workflow_commit']}&per_page=100")
        title = oidc.run_title(MODE, inputs["intent"], release.batch)
        matches = [r["id"] for r in runs["workflow_runs"] if r["display_title"] == title]
        require(runs["total_count"] == len(runs["workflow_runs"]) and len(matches) == 1, "原派发未找到唯一运行")
        number = oidc.github_id(matches[0])
        binding = dict(inputs=inputs, runId=number, runAttempt=1)
    same(binding, dict(inputs=inputs, runId=number, runAttempt=1), "原运行绑定已变")
    marked = (work / "permit.json").exists()
    init = number == batch.INIT_RUN
    if init:
        require(stats is None and review_run is None and channel.not_accepted_sha256 is None
                and marked and path.is_file(), "初始化中止仅可查证原运行和原放行意向")
        same(stable.load(path, batch.INIT_BINDING), binding, "初始化中止绑定不符")
        # 这次派发的 hosted 在首件意向的 next 下，派发记录仍在进度根。
        same(stable.load(work.parents[2] / ("dispatching-" + group["intent"] + ".json"), batch.INIT_GROUP),
             group, "初始化中止派发不符")
    if review_run is not None:
        require(number == review_run and marked, "原运行号不符或缺放行意向")
    if marked:
        same(stable.load(work / "permit.json"), dict(binding=binding, label=permit(binding)), "原放行意向漂移")
    previous = None
    while True:
        run = run_info(release, binding, check.poll)
        if review_run is not None or init:
            require(run["status"] == "completed" and run["conclusion"] == "failure", "原运行终态不符")
        if run["status"] == "completed":
            break
        if marked and run["status"] == "in_progress":
            check.poll()
            jobs = oidc.github(f"actions/runs/{number}/attempts/1/jobs")
            active = events.live_step(binding, jobs)
            if active:
                job, step = active
                check.poll()
                body = issuer.local_log(oidc.github_id(job["id"]), pending=True)
                if body and body != previous:
                    check()
                    recheck_assets(release, rows, binding, permitted=True)
                    events.reconcile(group, binding, job, step, body, work, accept, None,
                                     permitted=True, proof=None, live=True)
                    previous = body
        check.poll()
        time.sleep(10)
    check()
    jobs = oidc.github(f"actions/runs/{number}/attempts/1/jobs")
    job, step = events.job_step(binding, run, jobs)
    check()
    host.idle()
    check()
    body = issuer.local_log(oidc.github_id(job["id"]))
    check()
    data = assets(release, inputs["draft_id"])
    permitted = marked and any(a.get("label") == permit(binding) for a in data.values())
    same(snapshot(data, rows, label=permit(binding) if permitted else None),
         [json.loads(inputs["archive"])["assetsSha256"], inputs["asset_id"]], "原草稿标记或附件已变")
    check()
    if review_run is not None or init:
        # 比对完整原日志。只有第二次的原始字节能证明在进入 run() 之前失败。
        job_id, log, outcome = ((batch.INIT_JOB, batch.INIT_LOG, batch.init_outcome) if init else
                                (batch.REVIEW_JOB, batch.REVIEW_LOG, batch.review_outcome))
        require(oidc.github_id(job["id"]) == job_id and step["conclusion"] == "failure"
                and digest(body) == log, "原作业、步骤或原日志不符")
        require(not permitted and all(not a.get("label") and a["download_count"] == 0
                and utc(a["updated_at"]) < utc(run["created_at"])
                for a in (data[r["fileName"]] for r in rows)), "发现放行、取件或附件变更，停止查证")
        for n in group["positions"]:
            check.poll()
            accept(outcome(group, n))
        return
    labels = {r["sequence"]: data[r["fileName"]].get("label") or "" for r in rows}
    return events.reconcile(group, binding, job, step, body, work, accept, stats, permitted=permitted,
                            proof=channel.not_accepted_sha256, labels=labels)


class Dependencies:
    """每个已验证的公开签后主包只核一次。接收回执不构成前置。"""

    def __init__(self, release, work):
        self.release, self.work = release, work
        self.tools = stable.public.Dotnet(work, sdk_config=stable.public.SDK_CONFIG)
        self.client = stable.public.OfficialNuGet(20)
        self.available, self.mains = {}, {}

    def fetch(self, name, check):
        package = self.release.packages[name]
        folder = self.work / uuid4().hex
        folder.mkdir()
        check()
        links = host.fetch.urls(name, package["version"])
        row = dict(packageId=name, version=package["version"])
        reg = host.observation(row, "registration.json", folder)
        if reg["httpStatus"] == 404:
            return
        require(host.check.registration(folder / "registration.json", reg, links)["listed"] is True,
                "签后主包精确登记未核实")
        check()
        record = {}
        try:
            main = stable.public.verify_main(self.client, self.tools, folder, name, package["version"], record,
                members=package.get("members"), signed_sha=package.get("signedSha256"),
                repository=dict(type="git", url=package["repository"], commit=package["baseCommit"]))
        except stable.public.Pending:
            require(record["observations"][-1]["httpStatus"] == 404, "签后取件失败")
            return
        require(record["downloadSha256"] == sha256(main), "签后主包摘要不符")
        self.mains[name] = (main, record["downloadSha256"])
        self.available[name.lower()] = package["version"]

    def choose(self, pending, check):
        outstanding = {i["packageId"] for i in pending if i["kind"] == "main"}
        queried = set()
        for item in pending:
            missing = batch.missing(item, self.available)
            if outstanding.intersection(missing):
                continue
            for name in missing:
                if name not in queried:
                    self.fetch(name, check)
                    queried.add(name)
            if not batch.missing(item, self.available):
                return batch.ready(pending, self.available)
        return None

    def pins(self, item):
        require(not batch.missing(item, self.available), "签后前置未齐")
        pins = {}
        for name in item["prerequisites"]:
            main, pin = self.mains[name]
            require(sha256(main) == pin, "已核前置发生变化")
            pins[name] = pin
        return pins


def check_payload(release, row, path):
    release.check_file(path, row)
    package = release.packages[row["packageId"]]
    host.check.metadata(path, row["packageId"], package)
    if row["kind"] == "nupkg":
        with ZipFile(path) as z:
            meta = readiness.stable.metadata(z, row["packageId"])
            group, = meta.findall("{*}dependencies/{*}group")
            deps = [node for node in group if node.get("id") in release.packages]
            same({node.get("id"): node.get("version") for node in deps}, row["dependencies"],
                 "实际 nuspec 前置与冻结范围不符")
            require(len(deps) == len(row["dependencies"]), "重复的内部前置")


class Runner:
    verified_tree = None

    def __init__(self, env):
        self.release = host.ScopeRelease()
        self.inputs = stable.load(Path(env["GITHUB_EVENT_PATH"]))["inputs"]
        # GitHub 会省略值为空串的可选登录参数。选择校验和放行绑定须使用同一份派发输入。
        self.inputs.setdefault("login_run", "")
        self.group = selection(self.release, self.inputs)
        self.rows = frozen(self.release, self.group["positions"])
        self.head = self.inputs["workflow_commit"]
        self.binding = dict(inputs=self.inputs, runId=oidc.github_id(env["GITHUB_RUN_ID"]), runAttempt=1)
        require(env["GITHUB_REPOSITORY"] == oidc.REPO and env["GITHUB_REF"] == "refs/heads/main"
                and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
                and env["GITHUB_JOB"] == MODE and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == oidc.OWNER
                and env["GITHUB_WORKFLOW_REF"] == f"{oidc.REPO}/{WORKFLOW}@refs/heads/main"
                and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == self.head
                and host.preflight.command("git", "rev-parse", "HEAD") == self.head, "非获准的首次范围作业")
        self.work = Path(env["RUNNER_TEMP"]) / MODE
        self.work.mkdir(mode=0o700)
        self.request_token = os.environ.pop("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
        self.attempted, self.exchanges, self.waited = [], 0, 0.
        self.key = self.expires = None
        self.base = dict(workflowCommit=self.head, tagCommit=self.inputs["tag_commit"],
                         tagObject=self.inputs["tag_object"], draftId=self.inputs["draft_id"])

    def time_left(self):
        remaining = self.group["deadline"] - issuer.now().timestamp()
        require(remaining > 0, "原范围已过期")
        return remaining

    def active(self):
        self.time_left()
        require(run_info(self.release, self.binding, self.time_left, waiting=True)["status"] == "in_progress",
                "原运行已停止")
        self.time_left()

    def gate(self):
        self.time_left()
        # 只在本次首次作业内复用不可变的提交对象。main 每次都须仍指向原核准提交。
        head = oidc.commit_sha(self.inputs["workflow_commit"])
        ref = oidc.github("git/ref/heads/main")["object"]
        require(ref["type"] == "commit" and ref["sha"] == self.head == head, "远端 main 与核准提交不符")
        links = stable.login.EXECUTION_GITLINKS
        identity = oidc.REPO, head, tuple(sorted(links.items()))
        if self.verified_tree is None:
            oidc.check_gitlinks(head, expected=links)
            self.verified_tree = identity
        else:
            require(identity == self.verified_tree, "作业仓库或执行 gitlink 漂移")
        self.time_left()
        permission = oidc.github("collaborators/" + oidc.OWNER + "/permission")
        require(permission["user"]["login"] == oidc.OWNER and permission["permission"] in ("admin", "write"),
                "发布者权限已变")
        self.time_left()
        current = recheck_assets(self.release, self.rows, self.binding, permitted=True)
        self.time_left()
        require(all(q["runId"] == self.binding["runId"] for q in host.queues()), "存在相交在途作业")
        self.active()
        return current

    def exchange(self, n):
        if self.key is not None and issuer.now() + timedelta(seconds=60) < issuer.expiry(self.expires):
            return
        self.gate()
        start = issuer.now()
        self.key, self.expires = issuer.exchange(request_token=self.request_token, before_exchange=self.active)
        end = issuer.now()
        require(start <= end < issuer.expiry(self.expires), "交换未得到有效期限")
        self.exchanges += 1
        events.emit(self.binding, "exchange", sequence=n, exchange=self.exchanges, source=issuer.SOURCE,
                    startedAt=start.isoformat(), completedAt=end.isoformat(), expires=self.expires)

    def push(self, item, deps):
        n = item["sequence"]
        row = self.release.item(item["fileName"])
        name = row["fileName"]
        directory = self.work / str(n)
        directory.mkdir()
        asset = self.attachments[name]
        path = oidc.download_asset(directory, name, asset, self.release.batch)
        check_payload(self.release, row, path)
        pins = deps.pins(item)
        dll = None
        if row["kind"] == "snupkg":
            package = self.release.packages[row["packageId"]]
            dll = extract_dll(deps.mains[row["packageId"]][0], package, directory)
        require(vacant(row, directory / "target", self.time_left, dll=dll, tools=deps.tools), "上传前目标已占用")
        self.exchange(n)
        binding = events.cli_binding(self.group, self.binding, n, self.exchanges, pins)

        def before_start():
            self.gate()
            require(deps.pins(item) == pins and sha256(path) == row["sha256"], "实物或前置漂移")
            seconds = min(self.time_left(), (issuer.expiry(self.expires) - issuer.now()).total_seconds(), 300)
            require(seconds > 0 and n not in self.attempted, "签发届满或同一目标重复启动")
            self.attempted.append(n)
            events.emit(self.binding, "start", **binding)
            return seconds

        require(oidc.push_archive(path, row["sha256"], once=True, binding=binding, api_key=self.key,
                                  before_start=before_start) == 0, "CLI 受理未证实，停止新增发送")

    def run(self):
        try:
            self.active()
            tag(self.release, self.base, self.rows[0])
            while True:
                self.active()
                data = assets(self.release, self.inputs["draft_id"])
                carrier, = [a for a in data.values() if str(a["id"]) == self.inputs["asset_id"]]
                if carrier.get("label"):
                    require(carrier["label"] == permit(self.binding), "放行标记与原运行不符")
                    break
                time.sleep(min(3, self.time_left()))
            self.attachments = self.gate()
            deps = Dependencies(self.release, self.work)
            pending = [r | dict(kind=readiness.KINDS[r["kind"]], prerequisites=r["dependencies"]) for r in self.rows]
            delay = 5
            while pending:
                self.active()
                item = deps.choose(pending, self.time_left)
                if not item:
                    start = time.monotonic()
                    time.sleep(min(delay, self.time_left()))
                    self.waited += time.monotonic() - start
                    delay = min(delay * 2, 30)
                    continue
                self.push(item, deps)
                pending.remove(item)
                delay = 5
        finally:
            self.key = self.request_token = None
            events.emit(self.binding, "stop", attempted=self.attempted, exchanges=self.exchanges,
                        dependencyWaitSeconds=round(self.waited, 3))


def main():
    phase = "初始化"
    try:
        runner = Runner(os.environ)
        phase = "执行"
        runner.run()
        return 0
    except Exception as error:
        # 只报本脚本内最深的调用位置。异常正文、外部路径和局部变量不得写入作业日志。
        line = error.__traceback__.tb_lineno
        for frame, number in traceback.walk_tb(error.__traceback__.tb_next):
            if frame.f_globals is globals():
                line = number
        print(f"范围作业未完成，只查原运行和分件证据（{phase} release_hosted_batch.py:{line}）")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
