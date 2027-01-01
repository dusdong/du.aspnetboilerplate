"""第三版 NuGet 控制端和受信作业。控制端只派发一次，临时凭据只在首次作业中使用。"""

from dataclasses import asdict
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import re
import subprocess
import time
from uuid import uuid4

import r5_oidc as oidc
import release_hosted as host
import release_main_push as push
import stable_106_issuer as issuer
from release_contract import API_VERSION, Blocked, encode
from release_mapping import COMMIT, ID, SHA, _json, digest, fields, match, read, require

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = "actions/workflows/" + Path(push.WORKFLOW).name
STEP = "按第三版清单推送冻结主包"
MARKER = "MAIN_NUGET "
INPUTS = "workflow_commit draft_id authorization authorization_sha256 selection round_id"


def _inputs(batch, draft, round_id):
    grant = batch.authorization
    require(batch.scope["target"] == batch.manifest["target"] == batch.binding["target"] == push.PUBLIC
            and digest(grant) == batch.binding["authorizationSha256"], "main.hosted")
    return dict(workflow_commit=batch.scope["executionCommit"], draft_id=oidc.github_id(draft),
                authorization=grant.decode(), authorization_sha256=digest(grant),
                selection=push._line(asdict(batch.selection)), round_id=match(round_id, "[0-9a-f]{32}", "round"))


def _assets(draft, pins):
    # 草稿仅运送原件。既不读取标签作为许可，也不为失败或重跑改写任何附件。
    release = oidc.github("releases/" + oidc.github_id(draft), include_status=True)
    require(str(release["id"]) == draft and release["draft"] is True, "main.draft")
    rows = release["assets"]
    if len(rows) >= 30:
        rows = oidc.github(f"releases/{draft}/assets?per_page=100", include_status=True)
        require(len(rows) < 100, "main.assets")
    assets = {r["name"]: r for r in rows}
    require(len(assets) == len(rows) and pins.keys() <= assets.keys(), "main.assets")
    for name, pin in pins.items():
        row = assets[name]
        require(row["state"] == "uploaded" and row["digest"] == "sha256:" + pin, "main.asset")
    result = {name: oidc.github_id(assets[name]["id"]) for name in pins}
    require(len(set(result.values())) == len(result), "main.assetIds")
    return result


def _pins(manifest, pin):
    return {"manifest.json": pin, **{Path(p["path"]).name: p["sha256"] for p in manifest["packages"]}}


def _head(head):
    ref = oidc.github("git/ref/heads/main", include_status=True)["object"]
    require(ref["type"] == "commit" and ref["sha"] == head, "main.head")
    permission = oidc.github(f"collaborators/{oidc.OWNER}/permission", include_status=True)
    require(permission["user"]["login"] == oidc.OWNER and permission["permission"] in ("admin", "write"),
            "main.permission")
    workflow = oidc.github(WORKFLOW, include_status=True)
    require(workflow["path"] == push.WORKFLOW and workflow["state"] == "active", "main.workflow")


def _selection(raw):
    require(isinstance(raw, str), "main.selection")
    selected = _json(raw.encode(), "main.selection")
    fields(selected, "manifest_sha256 selected verified conflicts rerun history_sha256", "main.selection")
    return push.Selection(**{k: tuple(v) if isinstance(v, list) else v for k, v in selected.items()})


def _round(batch, state, draft, round_id):
    """只认本地原派发参数，筛选来自该轮，不能套用本次重跑的选择。"""
    match(round_id, "[0-9a-f]{32}", "main.round")
    raw = read(state, round_id + ".json", "main.round")
    inputs = _json(raw, "main.round")
    fields(inputs, INPUTS, "main.round")
    selection = _selection(inputs["selection"])
    selection.check(batch.scope)
    require(set(selection.selected) - set(selection.verified) - set(selection.conflicts), "main.selection")
    expected = _inputs(batch, draft, round_id)
    expected["selection"] = push._line(asdict(selection))
    require(raw == encode(expected), "main.inputs")
    return selection, digest(raw)


def _binding(batch, round_id):
    return dict(head=batch.scope["executionCommit"],
                title="Main NuGet " + batch.binding["authorizationSha256"] + " " + round_id)


class Inspection:
    """控制端只读动作。原许可只提供历史身份，另行检查的范围及时窗独立核准。"""

    def __init__(self, batch, *, state, draft, round_id, action, recheck, permit=None, permit_sha256=None):
        require(isinstance(batch, push.Batch) and action in ("collect", "verify") and callable(recheck),
                "inspect.action")
        push.daily.directories(dict(state=state, candidate=batch.candidate))
        self.selection, self.input_pin = _round(batch, state, draft, round_id)
        self.state, self.round_id, self.action = state, round_id, action
        self.binding = _binding(batch, round_id)
        self.manifest, self.expected_scope = batch.manifest, batch.scope
        self.scope = batch.binding.copy()
        self.recheck = recheck
        original = push.check_grant(batch.authorization, self.scope["authorizationSha256"], batch.scope)
        self.original_begin = push.daily.timestamp(original["startsAt"]).timestamp()
        if permit is None:
            require(permit_sha256 is None and "inspect" in original["actions"], "inspect.action")
            self.pin = self.scope["authorizationSha256"]
            grant = original
        else:
            require(isinstance(permit, bytes) and digest(permit) == match(permit_sha256, SHA, "inspect.pin"),
                    "inspect.pin")
            self.pin = permit_sha256
            grant = _json(permit, "inspect.permit")
            fields(grant, "schemaVersion target batchId manifestSha256 authorizationSha256 roundId "
                          "actions startsAt expiresAt", "inspect.permit")
            require(type(grant["schemaVersion"]) is int and grant["schemaVersion"] == 1
                    and grant["roundId"] == round_id and all(grant[k] == self.scope[k] for k in
                        ("target", "batchId", "manifestSha256", "authorizationSha256")), "inspect.scope")
            actions = grant["actions"]
            require(isinstance(actions, list) and action in actions
                    and all(a in ("collect", "verify") for a in actions)
                    and len(set(actions)) == len(actions), "inspect.action")
        self.begin, self.end = (push.daily.timestamp(grant[k]).timestamp() for k in ("startsAt", "expiresAt"))

    def check(self, action, manifest_sha256):
        require(self.action == action and self.scope["manifestSha256"] == manifest_sha256, "inspect.scope")
        require(self.begin <= time.time() < self.end, "inspect.expired")
        require(digest(read(self.state, self.round_id + ".json", "main.round")) == self.input_pin,
                "inspect.round")
        require(self.recheck(action) == self.pin, "inspect.revoked")
        require(self.begin <= time.time() < self.end, "inspect.expired")


def _get(path, check):
    if check:
        check()
    return oidc.github(path, include_status=True)


def _run(number, head, title, *, check=None):
    path = "actions/runs/" + oidc.github_id(number)
    first = _get(path + "/attempts/1", check)
    current = _get(path, check)
    return issuer.checked_run(first, current, number, head, title, path=push.WORKFLOW)


def _events(number, head, title, run, *, hosted=False, check=None):
    """仅在首次尝试已终止后核实步骤。缺日志不等于步骤被跳过。"""
    identity = re.fullmatch(r"Main NuGet ([0-9a-f]{64}) ([0-9a-f]{32})", title)
    require(identity and run["status"] == "completed", "main.inflight")
    jobs = _get(f"actions/runs/{number}/attempts/1/jobs", check)
    require(jobs["total_count"] == len(jobs["jobs"]) == 1, "main.jobs")
    job, = jobs["jobs"]
    require(job["name"] == push.JOB and job["head_sha"] == head and job["run_id"] == int(number)
            and job.get("run_attempt", 1) == 1 and job["status"] == "completed", "main.job")
    steps = [s for s in job.get("steps", []) if s["name"] == STEP]
    if not steps:
        return [], "step-missing"
    require(len(steps) == 1, "main.step")
    step, = steps
    require(step.get("status", "completed") == "completed", "main.step")
    if step["conclusion"] == "skipped":
        return [], "step-skipped"
    job_id = oidc.github_id(job["id"])
    if check:
        check()
    try:
        body = issuer.hosted_log(job_id) if hosted else issuer.local_log(job_id)
    except host.VerificationError:
        return [], "log-unavailable"
    rows = []
    for line in body.replace(b"\r\n", b"\n").split(b"\n"):
        if MARKER.encode() not in line:
            continue
        stamp, _, payload = line.partition(b" ")
        at = datetime.fromisoformat(stamp.decode())
        require(payload.startswith(MARKER.encode()) and issuer.utc(step["started_at"]) <= at
                and at.timestamp() < issuer.utc(step["completed_at"]).timestamp() + 1,
                "main.stepTime")
        event = _json(payload[len(MARKER):], "main.event")
        require(event["event"] != "inspection" and event["authorizationSha256"] == identity[1]
                and event["runId"] == str(number)
                and event["target"] == push.PUBLIC and event["publisher"] == oidc.OWNER
                and event["index"] == len(rows) and event["executionCommit"] == head, "main.event")
        rows.append(event)
    return rows, None if rows else "events-missing"


def _runs(since, *, check=None):
    start = datetime.fromtimestamp(since - 6 * 3600, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    query = f"actions/runs?created=%3E%3D{start}&per_page=100"
    page = _get(query, check)
    runs = page["workflow_runs"]
    total = page["total_count"]
    for n in range(2, math.ceil(total / 100) + 1):
        more = _get(f"{query}&page={n}", check)
        require(more["total_count"] == total, "main.history")
        runs.extend(more["workflow_runs"])
    require(len({r["id"] for r in runs}) == len(runs) == total, "main.history")
    return runs


def collect_round(inspection, *, expected=None):
    """只补存已核唯一终态运行的绑定，调用方另行固定返回的脱敏事件及其摘要。"""
    import release_main_progress as progress

    require(isinstance(inspection, Inspection), "inspect.required")
    access = inspection
    state, round_id = access.state, access.round_id

    def check():
        access.check("collect", access.scope["manifestSha256"])

    with push.publish.exclusive(state):
        check()
        title, head = access.binding["title"], access.binding["head"]
        matches = [r for r in _runs(access.original_begin, check=check) if r["display_title"] == title]
        require(matches, "main.noMatch")
        require(len(matches) == 1, "main.ambiguous")
        row, = matches
        number = oidc.github_id(row["id"])
        binding = access.binding | dict(runId=number)
        if expected is not None:
            push.daily.same(binding, expected, "main.binding")
        file = state / (round_id + "-run.json")
        exists = os.path.lexists(file)
        if exists:
            require(read(state, file.name, "main.binding") == encode(binding), "main.binding")
        issuer.checked_run(row, row, number, head, title, path=push.WORKFLOW)
        run = _run(number, head, title, check=check)
        require(row["workflow_id"] == run["workflow_id"], "main.identity")
        require(row["status"] == run["status"] == "completed", "main.inflight")
        require(row["conclusion"] == run["conclusion"], "main.conclusion")
        events, stage = _events(number, head, title, run, check=check)
        selection = access.selection
        if stage:
            # 仅保存控制端观察，不伪造 open、start、result 或 stop。
            events = [access.scope | dict(event="inspection", stage=stage, runId=number, index=0,
                      executionCommit=head, at=int(issuer.utc(run["updated_at"]).timestamp()),
                      selected=list(selection.selected), rerun=selection.rerun)]
        require(events[0]["selected"] == list(selection.selected) and events[0]["rerun"] is selection.rerun,
                "main.selection")
        progress._replay(access.manifest, access.expected_scope, events)
        check()
        if not exists:
            push.publish.durable(file, encode(binding))
        return dict(binding=binding, events=events)


def read_run(number, head, title, *, inspection=None):
    """已知绑定的控制端读取同样要求显式检查许可。"""
    return collect_round(inspection, expected=dict(runId=number, head=head, title=title))["events"]


def _history(batch, *, current=None, state=None, draft=None):
    # 查询整个发布身份，覆盖授权期间和滚动窗口。运行可以在窗口之前启动。
    since = min(batch.begin, int(time.time()) - push.WINDOW)
    runs = _runs(since)
    history, resume = [], 0
    pending = {}
    pin = batch.binding["authorizationSha256"]
    if state is not None:
        for path in state.glob("*.json"):
            if re.fullmatch("[0-9a-f]{32}", path.stem):
                inputs = _json(read(state, path.name, "main.round"), "main.round")
                fields(inputs, INPUTS, "main.round")
                require(inputs["round_id"] == path.stem, "main.round")
                if inputs["authorization_sha256"] == pin:
                    selection, _ = _round(batch, state, draft, path.stem)
                    file = state / (path.stem + "-run.json")
                    require(os.path.lexists(file), "main.inflight")
                    raw = read(state, file.name, "main.binding")
                    binding = _json(raw, "main.binding")
                    require(raw == encode(_binding(batch, path.stem) | dict(runId=oidc.github_id(binding["runId"]))),
                            "main.binding")
                    pending[binding["title"]] = binding["runId"], selection
    seen = {r["display_title"] for r in runs if oidc.github_id(r["id"]) == current}
    for run in runs:
        number = oidc.github_id(run["id"])
        if number == current or not run["path"].startswith(".github/workflows/publish-"):
            continue
        require(run["status"] == "completed", "main.inflight")
        end = int(issuer.utc(run["updated_at"]).timestamp())
        if end < since:
            continue
        rows = []
        if run["path"] == push.WORKFLOW:
            head, title = run["head_sha"], run["display_title"]
            ours = pin in title
            if ours:
                require(title not in seen, "main.ambiguous")
                seen.add(title)
                require(head == batch.scope["executionCommit"], "main.head")
                if state is not None:
                    require(title in pending and pending[title][0] == number, "main.binding")
                    _, selection = pending.pop(title)
            try:
                first = _run(number, head, title)
                rows, stage = _events(number, head, title, first, hosted=current is not None)
            except host.VerificationError:
                require(not ours, "main.history")
            else:
                if stage == "step-skipped":
                    require(not ours or batch.selection.rerun, "main.explicitRerun")
                    continue
                if ours:
                    import release_main_progress as progress

                    require(rows, "main.history")
                    progress._replay(batch.manifest, batch.scope, rows)
                    if state is not None:
                        require(rows[0]["selected"] == list(selection.selected)
                                and rows[0]["rerun"] is selection.rerun, "main.selection")
                elif rows:
                    require(rows[0]["manifestSha256"] != batch.binding["manifestSha256"], "main.authorization")
                history.extend(rows)
        if not rows or rows[-1]["event"] != "stop":
            # 其他发行入口或日志尾部缺失时不假定零次，等该运行整体移出窗口。
            resume = max(resume, end + push.WINDOW)
    require(not pending, "main.inflight")
    return history, resume


def dispatch(batch, *, state, draft, recheck):
    """控制端传入已独立核证的 Batch。recheck 成功时返回当前权限证据摘要。"""
    if batch is None:
        return None
    round_id = uuid4().hex
    inputs = _inputs(batch, draft, round_id)
    push.daily.directories(dict(state=state, candidate=batch.candidate))
    with push.publish.exclusive(state):
        if not batch.plan([], preview=True):
            return None
        require(batch.begin <= time.time() < batch.end, "main.budget")
        require(recheck() == batch.grant["permissionSha256"], "main.revoked")
        host.account()
        host.idle()
        _head(inputs["workflow_commit"])
        history, _ = _history(batch, state=state, draft=draft)
        if not batch.plan(history):
            return None
        _assets(inputs["draft_id"], _pins(batch.manifest, batch.binding["manifestSha256"]))
        for item in batch.manifest["packages"]:
            batch._archive(item)
        require(recheck() == batch.grant["permissionSha256"], "main.revoked")
        require(batch.left > 0 and batch.begin <= time.time() < batch.end, "main.budget")
        push.publish.durable(state / (round_id + ".json"), encode(inputs))
        response = host.github_write(WORKFLOW + "/dispatches", "POST", dict(ref="main", inputs=inputs))
        binding = dict(runId=oidc.github_id(response["workflow_run_id"]), head=inputs["workflow_commit"],
                       title="Main NuGet " + inputs["authorization_sha256"] + " " + round_id)
        push.publish.durable(state / (round_id + "-run.json"), encode(binding))
        return binding


def _download(work, inputs):
    draft = oidc.github_id(inputs["draft_id"])
    grant = inputs["authorization"].encode()
    pin = match(inputs["authorization_sha256"], SHA, "main.authorization")
    require(digest(grant) == pin, "main.authorization")
    scope = _json(grant, "main.grant")["scope"]
    require(scope["target"] == push.PUBLIC and scope["executionCommit"] == inputs["workflow_commit"], "main.public")
    manifest_pin = match(scope["manifestSha256"], SHA, "main.manifest")
    source = _assets(draft, {"manifest.json": manifest_pin})
    oidc.github("releases/assets/" + source["manifest.json"], download=work / "manifest.json")
    raw = read(work, "manifest.json", "main.manifest")
    require(digest(raw) == manifest_pin, "main.manifest")
    manifest = _json(raw, "main.manifest")
    require(manifest["target"] == push.PUBLIC, "main.public")
    push.daily.same(scope, push.scope(manifest, manifest_pin), "main.scope")
    pins = _pins(manifest, manifest_pin)
    assets = _assets(draft, pins)
    feed = work / "feed"
    feed.mkdir()
    for name in pins.keys() - {"manifest.json"}:
        match(name, r"[A-Za-z0-9_.-]+\.nupkg", "main.filename")
        oidc.github("releases/assets/" + assets[name], download=feed / name)
    selection = _selection(inputs["selection"])
    batch = push.Batch(raw, manifest_pin, candidate=work, authorization=grant, authorization_sha256=pin,
                       selection=selection)
    push.daily.same(inputs, _inputs(batch, draft, inputs["round_id"]), "main.inputs")
    return batch, pins, assets


def _gitlinks(batch, head):
    """受信作业只有发行仓，分别核准生产树和执行树，不依赖检出组件。"""
    manifest = batch.manifest
    source, topology = manifest["source"], manifest["topology"]
    commits = batch.scope["productionCommits"]
    require(head == batch.scope["executionCommit"] == source["executionCommit"]
            and commits == source["productionCommits"], "main.source")
    version = topology["schemaVersion"]
    require(type(version) is int and version in (2, 3), "main.topology")
    git = host.preflight.command
    if version == 2:
        require("productionReleases" not in topology, "main.topology")
        for repo, commit in commits.items():
            require(git("git", "ls-tree", "HEAD", "--", repo) == f"160000 commit {commit}\t{repo}", "main.gitlink")
        return

    # propagated 是计划输出，其余字段必须还原独立登记的原拓扑。
    original = {key: value for key, value in topology.items() if key != "propagated"}
    require(digest(encode(original)) == manifest["bindings"]["topology"], "main.topology")
    releases = topology.get("productionReleases")
    repositories = manifest["policy"]["repositories"]
    require(isinstance(releases, dict) and releases.keys() == repositories.keys() == commits.keys()
            and commits == source["gitlinks"] and source["releaseCommit"] in releases.values(), "main.sources")
    try:
        for release in sorted({match(ref, COMMIT, "main.productionRelease") for ref in releases.values()}):
            require(git("git", "cat-file", "-t", release) == "commit", "main.productionRelease")
            git("git", "merge-base", "--is-ancestor", release, head)
        for repo, url in repositories.items():
            match(repo, ID, "main.repository")
            commit = match(commits[repo], COMMIT, "main.productionCommit")
            release = releases[repo]
            require(git("git", "ls-tree", release, "--", repo) == f"160000 commit {commit}\t{repo}", "main.gitlink")
            current = git("git", "ls-tree", head, "--", repo)
            require(re.fullmatch(rf"160000 commit {COMMIT}\t{re.escape(repo)}", current), "main.executionLink")
            for ref in (release, head):
                for field, expected in (("path", repo), ("url", url)):
                    require(git("git", "config", "--blob", ref + ":.gitmodules", "--get-all",
                                f"submodule.{repo}.{field}") == expected, "main.repository")
    except (subprocess.SubprocessError, OSError) as exc:
        raise Blocked("plan main.productionRelease 无法核对生产提交或仓库来源") from exc


class Runner:
    def __init__(self, env):
        self.env = env
        self.token = env.pop("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
        inputs = _json(Path(env["GITHUB_EVENT_PATH"]).read_bytes(), "main.event")["inputs"]
        fields(inputs, INPUTS, "main.inputs")
        self.inputs = inputs
        self.head = oidc.commit_sha(inputs["workflow_commit"])
        self.number = oidc.github_id(env["GITHUB_RUN_ID"])
        self.title = "Main NuGet " + inputs["authorization_sha256"] + " " + inputs["round_id"]
        self.work = Path(env["RUNNER_TEMP"]) / push.JOB
        self.index = 0
        self.identity()

    def identity(self):
        env = self.env
        require(env["GITHUB_REPOSITORY"] == oidc.REPO and env["GITHUB_REF"] == "refs/heads/main"
                and env["GITHUB_JOB"] == push.JOB and env["GITHUB_RUN_ID"] == self.number
                and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
                and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == oidc.OWNER
                and env["GITHUB_WORKFLOW_REF"] == f"{oidc.REPO}/{push.WORKFLOW}@refs/heads/main"
                and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == self.head
                and host.preflight.command("git", "rev-parse", "HEAD") == self.head, "main.identity")

    def active(self):
        self.identity()
        _head(self.head)
        require(_assets(self.inputs["draft_id"], self.pins) == self.assets, "main.revoked")
        require(_run(self.number, self.head, self.title)["status"] == "in_progress", "main.cancelled")

    @staticmethod
    def now():
        return time.time()

    sleep = staticmethod(time.sleep)

    def exchange(self):
        key, expires = issuer.exchange(request_token=self.token, before_exchange=lambda: self.batch.guard(self))
        return key, int(issuer.expiry(expires).timestamp())

    @staticmethod
    def process(*args, **kwargs):
        return subprocess.run(*args, **kwargs)

    def emit(self, event, **data):
        row = self.batch.binding | dict(runId=self.number, event=event, at=math.ceil(self.now()), index=self.index,
                                        executionCommit=self.head, **data)
        print(MARKER + push._line(row), flush=True)
        self.index += 1
        return row

    def run(self):
        try:
            self.work.mkdir(mode=0o700)
            require(not any(c in str(self.work) for c in "*?[]"), "main.path")
            self.batch, self.pins, self.assets = _download(self.work, self.inputs)
            manifest = self.batch.manifest
            for name, pin in manifest["toolchain"]["tools"].items():
                require(name.startswith("eng/") and digest(read(ROOT, name, "main.tool")) == pin, "main.tools")
            _gitlinks(self.batch, self.head)
            feed = self.work / "feed"
            (feed / "global.json").write_bytes(encode(oidc.SDK_CONFIG))
            (feed / "NuGet.Config").write_text(
                "<configuration><packageSources><clear /></packageSources></configuration>")
            require(subprocess.check_output(["dotnet", "--version"], cwd=feed, text=True,
                                             stderr=subprocess.DEVNULL).strip() == oidc.SDK, "main.sdk")
            history, resume = _history(self.batch, current=self.number)
            if self.batch.plan(history):
                self.batch.resume = max(resume, self.batch.resume)
                return self.batch.run(self, self.emit)
            return True
        finally:
            self.token = None


if __name__ == "__main__":
    try:
        if not Runner(os.environ).run():
            raise SystemExit(1)
    except Exception:
        # 所有外部响应均可能包含短期凭据或下载地址。仅输出本模块的固定事件。
        raise SystemExit("受信作业未完成，按逐件记录查证") from None
