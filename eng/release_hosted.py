"""按已核准范围接续 10.6 普通件。派发、放行由 release_scope 串行调用，上传只在托管作业内执行。"""

from datetime import datetime, timedelta
import json
import re
from http.client import HTTPException
from pathlib import Path
from types import SimpleNamespace

from existing_106_proof import digest, json_bytes, same, utc, write
import existing_106_public as evidence
import next_major_hosted as workflow
import observe_106 as check
import observe_106_fetch as fetch
import publish_106_stable as stable
import r5_oidc as oidc
import release_readiness as readiness
import release_hosted_batch as hosted_batch
from release_daily import transcript
import stable_106_issuer as issuer
import stable_106_preflight as preflight
import stable_106_report as report
from stable_106_retry import observe as observe_run
from verify import VerificationError, require, sha256


SCOPE = stable.login.SCOPE
MAILKIT = "Du.Abp.MailKit"


def switched(sequence, main):
    if sequence == 12:
        require(isinstance(main, str) and re.fullmatch("[0-9a-f]{64}", main), "缺第 11 件已关闭的签后摘要")
        return dict(mailkitSha256=main)
    require(15 <= sequence <= 52 and main is None, "不在普通后继范围")
    return {}


def scope_input(archive):
    """同一工作流，带范围、期限和意向的输入才可进入后继通道。"""
    scope, expires, intent, name, *pins = archive.split("/")
    require(scope == SCOPE and workflow.valid_intent(intent) and issuer.now() < utc(expires),
            "范围、意向或核准期限不符")
    row = stable.Release().item(name)
    require(row["sequence"] == 12, "普通余件不接受单件登录和上传")
    extra = switched(row["sequence"], "/".join(pins) if pins else None)
    return dict(scope=scope, intent=intent, expiresAt=expires, sequence=row["sequence"],
                fileName=name, uploadSha256=row["sha256"], **extra)


def issuer_identity(binding, role):
    require(role in issuer.ROLES, "后继签发角色错误")
    key = {k: binding[k] for k in ("workflowCommit", "sequence", "fileName", "uploadSha256")}
    # 登录时尚无上传运行号。把范围、期限、归档和意向一并绑定，禁止借用另一登录。
    bound = key | {k: binding[k] for k in ("scope", "expiresAt", "intent", "loginRun")}
    bound.update(switched(binding["sequence"], binding.get("mailkitSha256")))
    return key | dict(rule=SCOPE, source=issuer.SOURCE, role=role, runAttempt=1,
                      runId=binding["loginRun" if role == "login" else "runId"],
                      bindingSha256=digest(stable.encoded(bound if role == "login" else binding)))


def observation(row, name, folder):
    url = fetch.urls(row["packageId"], row["version"])[name]
    result = fetch.observe(stable.public.OfficialNuGet(20), url, folder / name)
    return check.observation(folder, name, url, result)


class ScopeRelease(stable.Release):
    """仅复用托管取件、签发和单件 CLI，旧账不参与新意向。"""

    def bind_mailkit(self, pin):
        # 本机和托管作业沿用 verify_public 的签后校验，另按定稿核全部成员。
        self.packages[MAILKIT]["signedSha256"] = pin

    def approval(self, values):
        scope = scope_input(values["fileName"])
        require(scope["intent"] == values["intent"], "意向错绑")
        self.expires = utc(scope["expiresAt"])
        if scope["sequence"] == 12:
            self.bind_mailkit(scope["mailkitSha256"])
        return super().approval(values | scope) | scope

    def workflow_transition(self, binding):
        row = self.item(binding["fileName"])
        if row["sequence"] != 14 or binding.get("survey") is not True:
            switched(row["sequence"], binding.get("mailkitSha256"))
        require(binding["scope"] == SCOPE
                and (binding["tagObject"], binding["tagCommit"]) == stable.ISSUER_TAG[2:]
                and binding["workflowCommit"] != binding["tagCommit"], "后继标签或执行来源不符")
        if binding.get("survey") or binding.get("scopeMode") == hosted_batch.MODE:
            return stable.ISSUER_WORKFLOW[0], hosted_batch.WORKFLOW_BLOB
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
    env = oidc.github(f"environments/{environment}")
    require(env["name"] == environment and isinstance(env["protection_rules"], list), "发布环境不符")
    rules = [rule["type"] for rule in env["protection_rules"]]
    return dict(name=environment, protectionRules=rules, manualApproval="required_reviewers" in rules,
                branchPolicy=env["deployment_branch_policy"])


def queues():
    # 只查当前在途作业，避免为每次登录重扫历次发行。
    active = []
    for status in issuer.ACTIVE:
        result = oidc.github(f"actions/runs?status={status}&per_page=100")
        require(result["total_count"] == len(result["workflow_runs"]), "无法核清当前队列")
        active.extend(dict(status=status, runId=oidc.github_id(run["id"]), path=run["path"])
                      for run in result["workflow_runs"] if run["path"].startswith(".github/workflows/publish-"))
    return active


def idle():
    require(not queues(), "存在在途发布")


def wait(release, binding, login, *, terminal=True):
    info = oidc.github("actions/workflows/" + workflow.WORKFLOW)
    require(info["path"] == stable.login.WORKFLOW and info["state"] == "active", "工作流不可用")
    title = oidc.run_title(stable.login.MODE if login else stable.MODE, "" if login else binding["intent"], release.batch)
    return observe_run(binding["loginRun" if login else "runId"], binding["workflowCommit"],
                       info["path"], oidc.github_id(info["id"]), title, terminal=terminal,
                       seconds=(600 if login else 1200) if terminal else 150)


class Hosted:
    def __init__(self, workflow_commit, draft_id, items, expires, final, *, mailkit_sha256=None, revision=None,
                 not_accepted_sha256=None):
        self.release = ScopeRelease()
        self.base = dict(workflowCommit=oidc.commit_sha(workflow_commit), draftId=oidc.github_id(draft_id),
                         tagObject=stable.ISSUER_TAG[2], tagCommit=stable.ISSUER_TAG[3])
        self.items, self.expires, self.final = items, expires, final
        self.revision = revision
        self.not_accepted_sha256 = not_accepted_sha256
        self.signed = {}
        if mailkit_sha256 is not None:
            switched(12, mailkit_sha256)
            self.release.bind_mailkit(mailkit_sha256)
            self.signed[MAILKIT] = mailkit_sha256
        self.prepared = None
        self.prepared_dispatch = None

    def pins(self, n):
        return switched(n, self.signed.get(MAILKIT) if n == 12 else None)

    def row(self, item):
        row = self.release.item(Path(item["path"]).name)
        n = row["sequence"]
        package = self.release.packages[row["packageId"]]
        expected = dict(sourceRole="final", sequence=n, referenceSequence=n, path=row["path"],
                        version=row["version"], packageId=row["packageId"], prerequisites=row["dependencies"],
                        kind="main" if row["kind"] == "nupkg" else "symbols", manifestSha256=stable.MANIFEST_SHA,
                        baseCommit=package["baseCommit"], repository=package["repository"],
                        sha256=row["sha256"], bytes=row["bytes"])
        self.pins(n)
        require(self.items[n] == item, "不在本次普通件范围")
        same({k: item[k] for k in expected}, expected, "有效实物与冻结身份不符")
        return row

    def prepare_batch(self, items, work, check):
        return hosted_batch.prepare(self, items, work, check)

    def prepare_dispatch(self, group, work, check):
        hosted_batch.prepare_dispatch(self, group, work, check)

    def send_batch(self, group, work, check, accept, stats):
        return hosted_batch.send(self, group, work, check, accept, stats)

    def inspect_batch(self, group, work, check, accept, *, review_run=None):
        return hosted_batch.inspect(self, group, work, check, accept, review_run=review_run)

    def verify_batch(self, item, work, check):
        import release_public_verify
        return release_public_verify.verify_batch(self, item, work, check)

    def preflight(self, item, work):
        self.prepared = None
        row = self.row(item)
        require(row["sequence"] == 12, "普通余件须按范围预检")
        name, head = row["fileName"], self.base["workflowCommit"]
        require(issuer.now() < utc(self.expires), "核准期限已过")
        release = self.release
        work.mkdir(mode=0o700)
        preflight.checkout(head)
        account()
        release.head(head)
        release.check_file(self.final / row["path"], row)
        binding = self.base | dict(scope=SCOPE, fileName=name, **self.pins(row["sequence"]))
        release.release_tag(binding)
        assets = oidc.draft_assets(binding["draftId"], release.batch, lengths=release.lengths)
        binding["assetId"] = oidc.github_id(assets[name]["id"])
        asset, binding["assetsSha256"] = release.draft(binding)
        require(not asset.get("label"), "本件已有放行标记，停止并核原意向")
        with preflight.sdk_environment(str(work)):
            release.gate(row, work / "gate")
        idle()
        self.prepared = binding

    def login_interruption(self, item, intent, work, prior, approval):
        """只承接原提交唯一成功登录。原上传意向一旦已写入，就只能走原运行查证。"""
        row = self.row(item)
        folder = work / "hosted"
        require(row["sequence"] == 12 and not folder.is_symlink()
                and {p.name for p in folder.iterdir()} == {"login.json"}, "已有派发或恢复记录，禁止再次登录")
        number = oidc.github_id(approval["recoverLogin"])
        head, expires = prior["workflowCommit"], prior["expires"]
        name = row["fileName"]
        pins = self.pins(12)
        archive = "/".join((SCOPE, expires, intent, name, pins["mailkitSha256"]))
        same(stable.load(folder / "login.json"), dict(mode=stable.login.MODE, workflow_commit=head, archive=archive),
             "原登录与意向不符")
        binding = dict(workflowCommit=head, loginRun=number, intent=intent, scope=SCOPE, expiresAt=expires,
                       sequence=12, fileName=name, uploadSha256=row["sha256"], **pins)
        claim = issuer.fetch(self.release, binding, "login")
        until = issuer.expiry(claim["event"]["expires"])
        observed = issuer.clock()
        require(until <= observed <= issuer.now(), "原登录签发尚未证实届期")
        runs = oidc.github(f"actions/workflows/{workflow.WORKFLOW}/runs?branch=main&event=workflow_dispatch"
                           f"&head_sha={head}&per_page=100")
        require(runs["total_count"] == len(runs["workflow_runs"]) == 1
                and oidc.github_id(runs["workflow_runs"][0]["id"]) == number, "原执行提交有其他派发，停止恢复")
        return dict(priorLogin=claim, observedAt=observed.isoformat(), clock=issuer.CLOCK, intent=intent,
                    intentSha256=sha256(work / "intent.json"), priorLoginSha256=sha256(folder / "login.json"),
                    approval=approval)

    def send(self, item, intent, work, guard, *, recovery=None):
        row = self.row(item)
        name, head = row["fileName"], self.base["workflowCommit"]
        archive = "/".join((SCOPE, self.expires, intent, name, *self.pins(row["sequence"]).values()))
        scope = scope_input(archive)
        release = self.release

        def recheck():
            guard()
            require(issuer.now() < utc(self.expires), "核准期限已过")
            release.head(head)

        recheck()
        work = work / "hosted"
        if recovery is None:
            work.mkdir(mode=0o700)
        require(self.prepared and self.prepared["fileName"] == name, "缺少本件预检")
        binding = self.prepared | scope
        self.prepared = None
        login = dict(mode=stable.login.MODE, workflow_commit=head, archive=archive)
        if recovery is None:
            write(work / "login.json", stable.encoded(login))
        else:
            require(recovery["intent"] == intent and {p.name for p in work.iterdir()} == {"login.json"},
                    "恢复前意向或原记录已变")
            write(work / "recovery.json", stable.encoded(recovery | dict(login=login)))
        recheck()
        dispatched = github_write(workflow.DISPATCH_PATH, "POST", dict(ref="main", inputs=login))
        binding["loginRun"] = oidc.github_id(dispatched["workflow_run_id"])
        write(work / "login-run.json", stable.encoded(dict(loginRun=binding["loginRun"], intent=intent)))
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
        wait(release, binding, False, terminal=False)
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
        expected.update(self.pins(row["sequence"]))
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
        until = max(issuer.expiry(claim["event"]["expires"]) for claim in (login, upload))
        record = dict(status="accepted", runId=binding["runId"], login=login, upload=upload, cli=cli,
                      credentialUntil=until.isoformat())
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

    def revision_row(self, item):
        """修订只用于匿名取证，绝不改变发送实例的草稿、索引或归档。"""
        name = readiness.stable.TELEMETRY
        require(self.revision and self.items[14] == item and item["revisionKey"] == "otel-symbols"
                and item["packageId"] == name and item["kind"] == "symbols"
                and item["sourceRole"] == "revision" and item["manifestSha256"] == readiness.REVISION_SHA,
                "只接受第 14 位的独立修订符号")
        package = stable.load(self.revision / "manifest.json", readiness.REVISION_SHA)["packages"][name]
        require(package["version"] == item["version"] and package["pdb"] == item["asset"], "修订版本或 PDB 身份不符")
        for n, kind in ((13, "nupkg"), (14, "snupkg")):
            entry = package[kind]
            local = self.revision / entry["path"]
            require(self.items[n]["sha256"] == entry["sha256"] != self.items[n]["parentSha256"]
                    and self.items[n]["path"] == entry["path"] and sha256(local) == entry["sha256"],
                    "修订归档与已核材料不符")
        reader = stable.Release()
        reader.identity["manifestSha256"] = readiness.REVISION_SHA
        reader.packages[name] = package | dict(members=stable.public.member_digests(
            self.revision / package["nupkg"]["path"]))
        row = package["snupkg"] | dict(packageId=name, version=package["version"], sequence=14,
                                      kind="snupkg", fileName=Path(item["path"]).name)
        return row, reader

    def survey(self, items, work, *, authorized=False):
        require(authorized is True and issuer.now() < utc(self.expires), "未获本次只读核查许可或已到期")
        require(items and len({i["referenceSequence"] for i in items}) == len(items), "核查范围为空或重复")
        targets = [self.revision_row(i) if i["referenceSequence"] == 14 else (self.row(i), self.release)
                   for i in items]
        work.mkdir(mode=0o700)
        head = self.base["workflowCommit"]
        preflight.checkout(head)
        environment = account()
        self.release.head(head)
        workflow_info = oidc.github(f"actions/workflows/{workflow.WORKFLOW}")
        require(workflow_info["path"] == stable.login.WORKFLOW, "工作流身份不符")
        first = targets[0][0]["fileName"]
        binding = self.base | dict(scope=SCOPE, fileName=first, survey=True)
        if targets[0][0]["sequence"] == 12:
            binding.update(self.pins(12))
        self.release.release_tag(binding)
        draft = oidc.github("releases/" + binding["draftId"])
        require(draft["prerelease"] is False and draft["target_commitish"] == binding["tagCommit"],
                "草稿发布类型或目标不符")
        assets = oidc.draft_assets(binding["draftId"], self.release.batch, lengths=self.release.lengths)
        result = dict(actionsAllowed=False, workflowCommit=head, workflow=workflow_info["state"],
                      environment=environment, queues=queues(), draft=dict(id=binding["draftId"], count=len(assets)),
                      items=[])
        for item, (row, reader) in zip(items, targets):
            require(issuer.now() < utc(self.expires), "只读核查许可已到期")
            path = work / str(row["sequence"])
            try:
                status = self.observe(item, row, path, survey=True, reader=reader)
            except (VerificationError, OSError, HTTPException) as error:
                status = dict(status="failed", reason=type(error).__name__)
            result["items"].append(dict(packageId=item["packageId"], version=item["version"], kind=item["kind"],
                sequence=row["sequence"], sha256=item["sha256"], manifestSha256=item["manifestSha256"],
                revisionKey=item.get("revisionKey"), directory=str(path), reason=None,
                permitPresent=bool(assets[row["fileName"]].get("label")) if row["sequence"] != 14 else None) | status)
        stable.write_durable_json(work / "survey.json", result)
        return result

    def probe(self, row, work, reader):
        symbols = row["kind"] == "snupkg"
        name = row["fileName"] if symbols else "registration.json"
        first = observation(row, name, work)
        code = first["httpStatus"]
        if code not in (200, 404):
            return "failed"
        if not symbols:
            if code == 200:
                return "visible"
            other = observation(row, row["fileName"], work)["httpStatus"]
            return {404: "absent", 200: "pending"}.get(other, "failed")
        if code == 200:
            require(first["sha256"] == row["sha256"], "同名符号归档与冻结实物不符")
            # 可见件交由 capture 一并核验签名、DLL 与服务 PDB，避免重复验签。
            return "visible"
        result = reader.readback(row, work / "service")
        if result["status"] == "verified":
            return "pending"
        if reader.target_absent(row, result):
            return "absent"
        main = result.get("main", {}).get("observations", [])
        if main and main[-1]["httpStatus"] == 404:
            return "pending"
        return "failed"

    def verify(self, item, work):
        return self.observe(item, self.row(item), work, survey=False, reader=self.release)

    def observe(self, item, row, work, *, survey, reader):
        work.mkdir(mode=0o700)
        with preflight.sdk_environment(str(work)):
            status = self.probe(row, work, reader)
        result = dict(packageId=row["packageId"], version=row["version"], kind=item["kind"],
                      status=status, directory=str(work))
        if status == "visible":
            result.update(self.verify_visible(item, row, work, survey=survey))
        elif status == "pending":
            result["reason"] = "public-index"
        elif status == "failed":
            result["reason"] = "public-check"
        stable.write_durable_json(work / "receipt.json", result)
        return result

    def verify_visible(self, item, row, work, *, survey):
        import release_consumption
        from verify_unified_consumer import closure
        name = row["packageId"]
        bundle = self.revision if row["sequence"] == 14 else self.final
        manifest = stable.load(bundle / "manifest.json", item["manifestSha256"])
        mains = {i["packageId"]: dict(version=i["version"], dependencies=i["prerequisites"])
                 for i in self.items if i["kind"] == "main"}
        required = closure(mains, [name]) if item["kind"] == "main" and not survey else {name}
        missing = sorted(required - self.signed.keys() - {name})
        target = dict(subject=row | dict(manifestSha256=item["manifestSha256"]), prerequisites=missing)
        folder = work / "public"
        args = SimpleNamespace(bundle=self.final, revision=self.revision, sequence=row["sequence"])
        try:
            raw = evidence.capture(None, args, target, folder)
        except VerificationError:
            # 精确登记、归档与服务 PDB 可能异步可见。仅目标明确 404 时等待。
            target_dir = folder / (name + "." + row["version"])
            service = target_dir / "symbol-service.json"
            attempts = stable.load(service) if service.exists() else []
            missing_pdb = attempts and all(event["httpStatus"] == 404 for event in attempts)
            if missing_pdb or any(stable.load(path)["httpStatus"] == 404 for path in target_dir.glob("*.get.json")):
                return dict(status="pending", reason="public-index")
            raise
        hashes = {}
        for dep in [*missing, name]:
            key = dep + "." + mains[dep]["version"]
            hashes[dep] = sha256(folder / key / (key + ".nupkg"))
            require(self.signed.get(dep, hashes[dep]) == hashes[dep], "同一主包签后件发生变化")
        result = dict(status="verified", observationSha256=digest(raw), main=dict(downloadSha256=hashes[name]))
        if item["kind"] == "main":
            if survey:
                return result
            self.signed.update(hashes)
            try:
                result["consumer"] = release_consumption.consume(item, self.items, work / "consumer", self.signed,
                                                                  external=manifest["inputs"]["external"])
            except release_consumption.IndexPending:
                return result | dict(status="pending", reason="restore-index")
            require(result["consumer"]["status"] == "verified", "签后消费未通过")
        else:
            source = stable.load(folder / "inspection" / key / "source.log")
            links = source["sourceLink"]["documents"]
            documents = [dict(document=d["name"], url=links[d["name"]], sha256=d["hash"])
                         for d in source["documents"] if not d["generated"]]
            require(documents and len({d["document"] for d in documents}) == len(documents), "缺少唯一源码清单")
            try:
                source_proof = report.fetch_sources(work / "sources", documents)
            except VerificationError:
                if survey and any(stable.load(path)["http"] == 404 for path in (work / "sources").glob("request-*.json")):
                    return result | dict(status="pending", reason="source-unavailable")
                raise
            result["symbols"] = dict(archiveSha256=row["sha256"], pdbSha256=item["asset"]["sha256"],
                                     source=source_proof)
        return result
