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
from release_contract import API_VERSION, encode
from release_mapping import SHA, _json, digest, fields, match, read, require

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


def _run(number, head, title):
    path = "actions/runs/" + oidc.github_id(number)
    first = oidc.github(path + "/attempts/1", include_status=True)
    current = oidc.github(path, include_status=True)
    return issuer.checked_run(first, current, number, head, title, path=push.WORKFLOW)


def read_run(number, head, title, *, hosted=False):
    """终态按实际首次作业和上传步骤读取。保留缺 stop 的可证前缀。"""
    run = _run(number, head, title)
    identity = re.fullmatch(r"Main NuGet ([0-9a-f]{64}) ([0-9a-f]{32})", title)
    require(identity and run["status"] == "completed", "main.run")
    jobs = oidc.github(f"actions/runs/{number}/attempts/1/jobs", include_status=True)
    require(jobs["total_count"] == len(jobs["jobs"]) == 1, "main.jobs")
    job, = jobs["jobs"]
    require(job["name"] == push.JOB and job["head_sha"] == head and job["run_id"] == int(number)
            and job.get("run_attempt", 1) == 1 and job["status"] == "completed", "main.job")
    steps = [s for s in job["steps"] if s["name"] == STEP]
    if not steps or steps[0]["conclusion"] == "skipped":
        return []
    require(len(steps) == 1, "main.step")
    step, = steps
    job_id = oidc.github_id(job["id"])
    body = issuer.hosted_log(job_id) if hosted else issuer.local_log(job_id)
    rows = []
    for line in body.splitlines():
        if MARKER.encode() not in line:
            continue
        stamp, _, payload = line.partition(b" ")
        at = datetime.fromisoformat(stamp.decode())
        require(payload.startswith(MARKER.encode()) and issuer.utc(step["started_at"]) <= at
                and at.timestamp() < issuer.utc(step["completed_at"]).timestamp() + 1,
                "main.stepTime")
        event = _json(payload[len(MARKER):], "main.event")
        require(event["authorizationSha256"] == identity[1] and event["runId"] == str(number)
                and event["target"] == push.PUBLIC and event["publisher"] == oidc.OWNER
                and event["index"] == len(rows) and event["executionCommit"] == head, "main.event")
        rows.append(event)
    if not rows:
        raise host.VerificationError("已运行上传步骤缺少逐件日志")
    return rows


def _history(batch, *, current=None, state=None):
    # 查询整个发布身份，覆盖授权期间和滚动窗口。运行可以在窗口之前启动。
    now = int(time.time())
    since = min(batch.begin, now - push.WINDOW)
    start = datetime.fromtimestamp(since - 6 * 3600, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    query = f"actions/runs?created=%3E%3D{start}&per_page=100"
    page = oidc.github(query, include_status=True)
    runs = page["workflow_runs"]
    total = page["total_count"]
    for n in range(2, math.ceil(total / 100) + 1):
        more = oidc.github(f"{query}&page={n}", include_status=True)
        require(more["total_count"] == total, "main.history")
        runs.extend(more["workflow_runs"])
    require(len({r["id"] for r in runs}) == len(runs) == total, "main.history")
    history, resume = [], 0
    # 派发响应丢失时仍有本地轮次。平台尚未显示该轮完成前，不能把查无运行当作空闲。
    pending = set()
    if state is not None:
        for path in state.glob("*.json"):
            if re.fullmatch("[0-9a-f]{32}", path.stem):
                inputs = _json(read(state, path.name, "main.round"), "main.round")
                fields(inputs, INPUTS, "main.round")
                require(inputs["round_id"] == path.stem, "main.round")
                if inputs["authorization_sha256"] == batch.binding["authorizationSha256"]:
                    pending.add("Main NuGet " + inputs["authorization_sha256"] + " " + path.stem)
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
            try:
                rows = read_run(number, run["head_sha"], run["display_title"], hosted=current is not None)
            except host.VerificationError:
                # 缺失其他许可的历史不能清零限流。同一许可缺预算依据时禁止续用。
                require(batch.binding["authorizationSha256"] not in run["display_title"], "main.history")
            history.extend(rows)
            pending.discard(run["display_title"])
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
        history, _ = _history(batch, state=state)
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
    selected = _json(inputs["selection"].encode(), "main.selection")
    selection = push.Selection(**{k: tuple(v) if isinstance(v, list) else v for k, v in selected.items()})
    batch = push.Batch(raw, manifest_pin, candidate=work, authorization=grant, authorization_sha256=pin,
                       selection=selection)
    push.daily.same(inputs, _inputs(batch, draft, inputs["round_id"]), "main.inputs")
    return batch, pins, assets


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
            for repo, commit in self.batch.scope["productionCommits"].items():
                require(host.preflight.command("git", "ls-tree", "HEAD", "--", repo)
                        == f"160000 commit {commit}\t{repo}", "main.gitlink")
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
