"""按已核准范围接续 10.6 普通件。派发、放行由 release_scope 串行调用，上传只在托管作业内执行。"""

from datetime import datetime, timedelta
import json
from pathlib import Path
import time
from types import SimpleNamespace

from existing_106_proof import digest, json_bytes, same, utc, write
import existing_106_public as evidence
import next_major_hosted as workflow
import observe_106 as check
import observe_106_fetch as fetch
import publish_106_stable as stable
import r5_oidc as oidc
from release_daily import transcript
import stable_106_issuer as issuer
import stable_106_preflight as preflight
import stable_106_report as report
from verify import VerificationError, require, sha256


SCOPE = stable.login.SCOPE


def scope_input(archive):
    """同一工作流，带范围、期限和意向的输入才可进入后继通道。"""
    scope, expires, intent, name = archive.split("/")
    require(scope == SCOPE and workflow.valid_intent(intent) and issuer.now() < utc(expires),
            "范围、意向或核准期限不符")
    row = stable.Release().item(name)
    require(15 <= row["sequence"] <= 52, "不在普通后继范围")
    return dict(scope=scope, intent=intent, expiresAt=expires, sequence=row["sequence"],
                fileName=name, uploadSha256=row["sha256"])


def issuer_identity(binding, role):
    require(role in issuer.ROLES and 15 <= binding["sequence"] <= 52, "后继签发角色或范围错误")
    key = {k: binding[k] for k in ("workflowCommit", "sequence", "fileName", "uploadSha256")}
    # 登录时尚无上传运行号。把范围、期限、归档和意向一并绑定，禁止借用另一登录。
    bound = key | {k: binding[k] for k in ("scope", "expiresAt", "intent", "loginRun")}
    return key | dict(rule=SCOPE, source=issuer.SOURCE, role=role, runAttempt=1,
                      runId=binding["loginRun" if role == "login" else "runId"],
                      bindingSha256=digest(stable.encoded(bound if role == "login" else binding)))


def observation(row, name, folder):
    url = fetch.urls(row["packageId"], row["version"])[name]
    result = fetch.observe(stable.public.OfficialNuGet(20), url, folder / name)
    return check.observation(folder, name, url, result)


class ScopeRelease(stable.Release):
    """仅复用托管取件、签发和单件 CLI，旧账不参与新意向。"""

    def approval(self, values):
        scope = scope_input(values["fileName"])
        require(scope["intent"] == values["intent"], "意向错绑")
        self.expires = utc(scope["expiresAt"])
        return super().approval(values | scope) | scope

    def workflow_transition(self, binding):
        row = self.item(binding["fileName"])
        require(binding["scope"] == SCOPE and 15 <= row["sequence"] <= 52
                and (binding["tagObject"], binding["tagCommit"]) == stable.ISSUER_TAG[2:]
                and binding["workflowCommit"] != binding["tagCommit"], "后继标签或执行来源不符")
        return stable.ISSUER_WORKFLOW

    @staticmethod
    def uses_issuer(binding):
        return True

    def head(self, expected):
        head = super().head(expected)
        if hasattr(self, "expires"):
            require(issuer.now() < self.expires, "范围核准已到期")
        return head

    def check_login(self, binding):
        self.head(binding["workflowCommit"])
        return issuer.fetch(self, binding, "login")

    def gate(self, item, directory):
        super().gate(item, directory)
        if item["kind"] == "nupkg":
            require(observation(item, "registration.json", directory)["httpStatus"] == 404,
                    "精确版本已有登记或登记状态未明")


def accepted(binding, upload):
    """同首次作业的签发与唯一 CLI 脱敏记录须共同证实受理。"""
    stamp, _, raw = issuer.job_line(upload["jobId"], "NUGET_CLI ").split(b" ", 2)
    logged = datetime.fromisoformat(stamp.decode())
    event = upload["event"]
    require(utc(event["completedAt"]) <= logged < utc(upload["stepCompletedAt"]) + timedelta(seconds=1)
            and logged < issuer.expiry(event["expires"]), "签发与 CLI 时序不符")
    cli = json_bytes(raw)
    requests, result = oidc.cli_result(transcript(cli["requests"]), binding["kind"] == "snupkg", cli["exitCode"])
    require(result == "success", "CLI 受理不明或存在冲突")
    fields = {k: binding[k] for k in ("intent", "workflowCommit", "runId", "packageId", "packageVersion",
                                      "kind", "fileName", "uploadSha256")}
    checksum = digest(json.dumps(binding, sort_keys=True, separators=(",", ":")).encode())
    same(cli, fields | dict(bindingSha256=checksum, sdk=oidc.SDK, runAttempt=1, started=True, exitCode=0,
                            requests=requests, result="success"), "CLI 与原意向不符")
    return cli


def github_write(endpoint, method, data):
    # 沿用现有 gh 会话和单次调用，不导出密钥，也不在响应不明时切换写通道。
    return oidc.github(endpoint, method=method, data=data, include_status=True, timeout=90)


def account():
    preflight.command("gh", "auth", "status", "--hostname", "github.com")
    user = json.loads(preflight.command("gh", "api", "--hostname", "github.com", "--method", "GET",
                                        "user", "--jq", "{id,login}"))
    repo = json.loads(preflight.command("gh", "api", "--hostname", "github.com", "--method", "GET",
                                        f"repos/{oidc.REPO}"))
    require(user == {"id": 3461709, "login": oidc.OWNER} and repo["id"] == 1469580541
            and repo["full_name"] == oidc.REPO and repo["owner"]["id"] == user["id"]
            and repo["default_branch"] == "main" and repo["permissions"]["push"] is True,
            "发行操作者或仓库不符")
    environment = workflow.ENVIRONMENT
    require(oidc.github(f"environments/{environment}")["name"] == environment, "发布环境不符")


def idle():
    # 只查当前在途作业，避免为每次登录重扫历次发行。
    for status in issuer.ACTIVE:
        result = oidc.github(f"actions/runs?status={status}&per_page=100")
        require(result["total_count"] == len(result["workflow_runs"])
                and not any(r["path"].startswith(".github/workflows/publish-") for r in result["workflow_runs"]),
                "存在在途发布或无法核清当前队列")


def wait(release, binding, login):
    for _ in range(121):
        run = release.run(binding, login_only=login, await_identity=True)
        if run["status"] == "completed":
            require(run["conclusion"] == "success", "首次作业未成功，保留原意向")
            return
        time.sleep(5 if login else 10)
    raise VerificationError("等待原运行超时，只可查证")


class Hosted:
    def __init__(self, workflow_commit, draft_id, items, expires, final):
        self.release = ScopeRelease()
        self.base = dict(workflowCommit=oidc.commit_sha(workflow_commit), draftId=oidc.github_id(draft_id),
                         tagObject=stable.ISSUER_TAG[2], tagCommit=stable.ISSUER_TAG[3])
        self.items, self.expires, self.final = items, expires, final
        self.signed = {}
        self.prepared = None

    def row(self, item):
        row = self.release.item(Path(item["path"]).name)
        n = row["sequence"]
        package = self.release.packages[row["packageId"]]
        expected = dict(sourceRole="final", sequence=n, referenceSequence=n, path=row["path"],
                        version=row["version"], packageId=row["packageId"], prerequisites=row["dependencies"],
                        kind="main" if row["kind"] == "nupkg" else "symbols", manifestSha256=stable.MANIFEST_SHA,
                        baseCommit=package["baseCommit"], repository=package["repository"],
                        sha256=row["sha256"], bytes=row["bytes"])
        require(15 <= n <= 52 and self.items[n] == item, "不在本次普通件范围")
        same({k: item[k] for k in expected}, expected, "有效实物与冻结身份不符")
        return row

    def preflight(self, item, work):
        self.prepared = None
        row = self.row(item)
        name, head = row["fileName"], self.base["workflowCommit"]
        require(issuer.now() < utc(self.expires), "核准期限已过")
        release = self.release
        work.mkdir(mode=0o700)
        preflight.checkout(head)
        account()
        release.head(head)
        release.check_file(self.final / row["path"], row)
        binding = self.base | dict(scope=SCOPE, fileName=name)
        release.release_tag(binding)
        assets = oidc.draft_assets(binding["draftId"], release.batch, lengths=release.lengths)
        binding["assetId"] = oidc.github_id(assets[name]["id"])
        asset, binding["assetsSha256"] = release.draft(binding)
        require(not asset.get("label"), "本件已有放行标记，停止并核原意向")
        with preflight.sdk_environment(str(work)):
            release.gate(row, work / "gate")
        idle()
        self.prepared = binding

    def send(self, item, intent, work, guard):
        row = self.row(item)
        name, head = row["fileName"], self.base["workflowCommit"]
        archive = "/".join((SCOPE, self.expires, intent, name))
        scope = scope_input(archive)
        release = self.release

        def recheck():
            guard()
            require(issuer.now() < utc(self.expires), "核准期限已过")
            release.head(head)

        recheck()
        work = work / "hosted"
        work.mkdir(mode=0o700)
        require(self.prepared and self.prepared["fileName"] == name, "缺少本件预检")
        binding = self.prepared | scope
        self.prepared = None
        login = dict(mode=stable.login.MODE, workflow_commit=head, archive=archive)
        write(work / "login.json", stable.encoded(login))
        recheck()
        dispatched = github_write(workflow.DISPATCH_PATH, "POST", dict(ref="main", inputs=login))
        binding["loginRun"] = oidc.github_id(dispatched["workflow_run_id"])
        wait(release, binding, True)
        release.check_login(binding)
        binding = release.approval(binding | dict(fileName=archive)) | dict(assetsSha256=binding["assetsSha256"])
        inputs = workflow.event_inputs(binding) | dict(mode=stable.MODE, archive=archive)
        write(work / "dispatch.json", stable.encoded(binding))
        idle()
        recheck()
        response = github_write(workflow.DISPATCH_PATH, "POST", dict(ref="main", inputs=inputs))
        binding["runId"] = oidc.github_id(response["workflow_run_id"])
        require(binding["runId"] != binding["loginRun"], "登录与上传运行号重复")
        write(work / "binding.json", stable.encoded(binding))
        require(release.run(binding, await_identity=True)["status"] in issuer.ACTIVE, "首次作业已终止")
        release.release_tag(binding)
        asset, ids = release.draft(binding)
        require(ids == binding["assetsSha256"] and not asset.get("label"), "草稿发生变化")
        label = stable.permit(binding)
        recheck()
        result = github_write(f"releases/assets/{binding['assetId']}", "PATCH", dict(label=label))
        require(result["label"] == label and oidc.github_id(result["id"]) == binding["assetId"], "放行回读不符")
        wait(release, binding, False)
        return self.inspect(item, intent, work.parent)

    def original(self, item, intent, work):
        path = work / "binding.json"
        if path.exists():
            binding = stable.load(path)
        else:
            require((work / "dispatch.json").exists(), "未取得上传绑定，先核原意向和仅登录结果")
            binding = stable.load(work / "dispatch.json")
            require(binding["intent"] == intent and binding["workflowCommit"] == self.base["workflowCommit"],
                    "上传派发意向不符")
            binding["runId"] = self.release.unique_run(binding)
        row = self.row(item)
        expected = self.release.historical_approval(binding | self.base | dict(fileName=row["fileName"]))
        expected.update(scope=SCOPE, intent=intent, expiresAt=binding["expiresAt"], runId=oidc.github_id(binding["runId"]),
                        assetsSha256=binding["assetsSha256"])
        same(binding, expected, "原意向或核准范围不符")
        return binding

    def inspect(self, item, intent, work):
        work = work / "hosted"
        binding = self.original(item, intent, work)
        asset, ids = self.release.draft(binding)
        require(ids == binding["assetsSha256"] and asset.get("label") == stable.permit(binding), "未证实原放行")
        login, upload = (issuer.fetch(self.release, binding, role) for role in issuer.ROLES)
        require(login["jobId"] != upload["jobId"] and utc(login["stepCompletedAt"]) <= utc(upload["stepStartedAt"]),
                "登录与上传时序不符")
        cli = accepted(binding, upload)
        record = dict(status="accepted", runId=binding["runId"], login=login, upload=upload, cli=cli)
        path = work / "accepted.json"
        if path.exists():
            same(stable.load(path), record, "原受理回执与托管证据不符")
        else:
            stable.write_durable_json(path, record)
        return record

    def closed(self, item, intent, work):
        work = work / "hosted"
        binding = self.original(item, intent, work)
        proof = stable.load(work / "accepted.json")
        for role in issuer.ROLES:
            claim = proof[role]
            issuer.check(claim["event"], binding, role, claim["jobId"], claim["stepStartedAt"], claim["stepCompletedAt"])
        until = max(issuer.expiry(proof[role]["event"]["expires"]) for role in issuer.ROLES)
        path = work / "closed.json"
        receipt = dict(intent=intent, expires=until.isoformat(), clock=issuer.CLOCK,
                       acceptedSha256=sha256(work / "accepted.json"))
        if path.exists():
            existing = stable.load(path)
            observed = existing["observedAt"]
            same(existing, receipt | dict(observedAt=observed), "关闭回执与原受理不符")
            require(until <= utc(observed) <= issuer.now(), "关闭时钟不符")
            return True
        if issuer.now() < until:
            return False
        observed = issuer.clock()
        if observed < until:
            return False
        stable.write_durable_json(path, receipt | dict(observedAt=observed.isoformat()))
        return True

    def probe(self, row, work):
        symbols = row["kind"] == "snupkg"
        name = row["fileName"] if symbols else "registration.json"
        first = observation(row, name, work)
        if first["httpStatus"] == 200:
            if symbols:
                require(first["sha256"] == row["sha256"], "同名符号归档与冻结实物不符")
                pdb = self.release.readback(row, work / "service")
                if pdb["status"] != "verified":
                    return pdb["status"]
            return "visible"
        if first["httpStatus"] != 404:
            return "pending"
        if symbols:
            result = self.release.readback(row, work / "service")
            if result["status"] == "failed":
                return "failed"
            absent = self.release.target_absent(row, result)
        else:
            absent = observation(row, row["fileName"], work)["httpStatus"] == 404
        return "absent" if absent else "pending"

    def verify(self, item, work):
        row = self.row(item)
        work.mkdir(mode=0o700)
        with preflight.sdk_environment(str(work)):
            status = self.probe(row, work)
        result = dict(packageId=row["packageId"], version=row["version"], kind=item["kind"],
                      status=status, directory=str(work))
        if status == "visible":
            result.update(self.verify_visible(item, row, work), status="verified")
        stable.write_durable_json(work / "receipt.json", result)
        return result

    def verify_visible(self, item, row, work):
        from release_consumption import consume
        from verify_unified_consumer import closure
        name = row["packageId"]
        manifest = stable.load(self.final / "manifest.json", stable.MANIFEST_SHA)
        mains = {i["packageId"]: dict(version=i["version"], dependencies=i["prerequisites"])
                 for i in self.items if i["kind"] == "main"}
        required = closure(mains, [name]) if item["kind"] == "main" else {name}
        missing = sorted(required - self.signed.keys() - {name})
        target = dict(subject=row | dict(manifestSha256=stable.MANIFEST_SHA), prerequisites=missing)
        folder = work / "public"
        raw = evidence.capture(None, SimpleNamespace(bundle=self.final, sequence=row["sequence"]), target, folder)
        hashes = {}
        for dep in [*missing, name]:
            key = dep + "." + mains[dep]["version"]
            hashes[dep] = sha256(folder / key / (key + ".nupkg"))
            require(self.signed.get(dep, hashes[dep]) == hashes[dep], "同一主包签后件发生变化")
        self.signed.update(hashes)
        result = dict(observationSha256=digest(raw), main=dict(downloadSha256=hashes[name]))
        if item["kind"] == "main":
            result["consumer"] = consume(item, self.items, work / "consumer", self.signed,
                                         external=manifest["inputs"]["external"])
            require(result["consumer"]["status"] == "verified", "签后消费未通过")
        else:
            source = stable.load(folder / "inspection" / key / "source.log")
            links = source["sourceLink"]["documents"]
            documents = [dict(document=d["name"], url=links[d["name"]], sha256=d["hash"])
                         for d in source["documents"] if not d["generated"]]
            require(documents and len({d["document"] for d in documents}) == len(documents), "缺少唯一源码清单")
            result["symbols"] = dict(archiveSha256=row["sha256"], pdbSha256=item["asset"]["sha256"],
                                     source=report.fetch_sources(work / "sources", documents))
        return result
