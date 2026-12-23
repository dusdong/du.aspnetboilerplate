#!/usr/bin/env python3
"""10.6 定稿单件放行。仅 submit 可派发，只有登记的托管作业能执行 push。"""

from contextlib import suppress
import fcntl
from hashlib import sha256 as digest
from http.client import HTTPException, HTTPSConnection
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit
from uuid import uuid4
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import check_106_stable_login as login
import next_major_hosted as hosted
import next_major_public as public
import r5_oidc as oidc
from r4_public_release import timestamp
from r5_public_release import write_durable_json
from release_plan import Invalid, Parser
from verify import ROOT, VerificationError, require, sha256

MODE = "stable-publish"
INDEX = Path(__file__).with_name("stable_106_inventory.json")
INDEX_SHA = "66467da7e61d964a5541d2363a3cc0d6e549bafeb284f0179ff53d60d2b01f1d"
MANIFEST_SHA = "40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41"
CHECKOUT = "检出本次运行的主仓提交"
EXCHANGE = "交换 NuGet OIDC 凭据"
LOGIN_STEPS = [CHECKOUT, "登录前核对稳定版提交和七个 gitlink", EXCHANGE, oidc.CHECK_STEP,
               "登录后复核稳定版提交和七个 gitlink"]
PUSH_STEPS = [CHECKOUT, "准备 NuGet CLI", oidc.PREPARE_STEP, EXCHANGE, oidc.CHECK_STEP, hosted.WRITE_GATE, oidc.PUSH_STEP]


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "JSON 有重复键")
    return result


def load(path, expected=None):
    require(path.is_file() and not path.is_symlink(), "缺少普通文件")
    data = path.read_bytes()
    require(expected is None or digest(data).hexdigest() == expected, "文件独立摘要不符")
    return json.loads(data, object_pairs_hook=unique)


def encoded(record):
    return (json.dumps(record, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def permit(binding):
    return f"stable106:{binding['runId']}:{binding['intent']}:{digest(encoded(binding)).hexdigest()}"


ERROR_LIMIT = 4096
REQUEST_ID = re.compile(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}")


# NuGetGallery e7340a6，SecurityPolicy_RequireMinProtocolVersionForPush。
PROTOCOL_REJECTION = (b"A client version '4.1.0' or higher is required to be able to push packages. "
                      b"Please contact support@nuget.org to get more details.")
PUT_PREFIX = "STABLE106_PUT "
MAIN_URL = "https://www.nuget.org/api/v2/package"


def put_line(binding, status, rejection=False):
    fact = {k: binding[k] for k in ("intent", "workflowCommit", "runId", "packageId", "packageVersion",
                                    "kind", "fileName", "uploadSha256")}
    symbols = binding["kind"] == "snupkg"
    url = "https://www.nuget.org/api/v2/symbolpackage" if symbols else MAIN_URL
    outcome = "unknown"
    if status == 201 or (not symbols and status == 202):
        outcome = "accepted"
    elif status == 409:
        outcome = "symbol-conflict" if symbols else "package-conflict"
    elif rejection and not symbols and status == 400:
        outcome = "protocol-rejected"
        fact.update(mediaType="text/plain", encoding="utf-8", contentLength=len(PROTOCOL_REJECTION),
                    responseSha256=digest(PROTOCOL_REJECTION).hexdigest())
    fact.update(runAttempt=1, bindingSha256=digest(encoded(binding)).hexdigest(), method="PUT", endpoint=url,
                sendCalled=True, responseReceived=status is not None, httpStatus=status, outcome=outcome)
    return PUT_PREFIX + json.dumps(fact, sort_keys=True, separators=(",", ":"))


def failure_detail(response):
    # 仅允许 NuGet 的单个 UUID 请求标识。正文只用于识别类别，禁止回显。
    headers = response.getheaders()
    ids = [value for name, value in headers if name.lower() == "x-request-id"]
    if len(ids) == 1 and REQUEST_ID.fullmatch(ids[0]):
        print(f"服务请求标识 {ids[0]}", flush=True)
    types = [value for name, value in headers if name.lower() == "content-type"]
    lengths = [value for name, value in headers if name.lower() == "content-length"]
    if len(types) != 1 or types[0].lower().split(";")[0].strip() not in ("text/plain", "application/json"):
        return "未知", False
    data = response.read(ERROR_LIMIT + 1)
    if len(data) > ERROR_LIMIT or (lengths and lengths != [str(len(data))]):
        return "未知", False
    text = data.decode("utf-8").casefold()
    if any(ord(char) < 32 and char not in "\t\r\n" for char in text):
        return "未知", False
    if data == PROTOCOL_REJECTION:
        # 禁止有歧义的分帧、编码、媒体参数或重复头。其余文本仍仅供诊断。
        names = [name.lower() for name, _ in headers]
        exact = (len(names) == len(set(names)) and not {"transfer-encoding", "content-encoding"} & set(names)
                 and lengths == [str(len(data))] and types[0].lower() in ("text/plain", "text/plain; charset=utf-8"))
        return "协议版本", exact
    if "x-nuget-protocol-version" in text or "nuget protocol version" in text:
        return "协议版本", False
    if "api key" in text or "not authorized" in text:
        return "授权", False
    if "invalid package" in text or "invalid nuspec" in text:
        return "包格式", False
    return "未知", False


def request_once(host, method, path, headers, body, accepted, binding=None):
    # 新连接只发一次，不跟随跳转。即使读取诊断失败，也保留首次状态。
    status, rejection = None, False
    connection = HTTPSConnection(host, timeout=90)
    try:
        try:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
        except (OSError, HTTPException, ValueError):
            raise VerificationError(f"{host} {method} 未取得可核实的响应，停止并查证原意向") from None
        status = response.status
        with suppress(OSError, ValueError):
            print(f"{host} {method} HTTP {status}", flush=True)
        if response.status not in accepted:
            category = "未知"
            if host == "www.nuget.org":
                try:
                    category, exact = failure_detail(response)
                    rejection = exact and method == "PUT" and "https://" + host + path == MAIN_URL
                except (OSError, HTTPException, ValueError, TypeError, AttributeError):
                    pass  # 错误内容不可读，仍以首次 HTTP 状态为准。
            raise VerificationError(f"写请求 HTTP {response.status}，类别 {category}，停止并查证原意向")
        if host == "api.github.com":
            return json.loads(response.read(), object_pairs_hook=unique)
    finally:
        # 关闭连接时的断流不改变已经取得的响应或首次失败。
        with suppress(OSError, HTTPException):
            connection.close()
        if binding is not None:
            # 输出失败不能掩盖原响应，缺少原始行即不可据此申请恢复。
            with suppress(OSError, ValueError):
                print(put_line(binding, status, rejection), flush=True)


def github_write(endpoint, method, data):
    token = os.environ.get("GH_TOKEN")
    require(token, "缺少本次获准的 GitHub 身份")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
               "User-Agent": "du-106-publishing", "X-GitHub-Api-Version": "2026-03-10"}
    return request_once("api.github.com", method, f"/repos/{oidc.REPO}/{endpoint}", headers, encoded(data), {200})


def send_archive(item, data, key, binding):
    require(key and digest(data).hexdigest() == item["sha256"], "临时凭据缺失或发送字节不符")
    symbols = item["kind"] == "snupkg"
    role = "symbol-push" if symbols else "package-push"
    url, = [urlsplit(url) for url, stage in oidc.NUGET_REQUESTS.items() if stage == ("PUT", role)]
    require(binding["kind"] == item["kind"] and binding["uploadSha256"] == item["sha256"]
            and url.geturl() == ("https://www.nuget.org/api/v2/symbolpackage" if symbols else MAIN_URL)
            and len(put_line(binding, 400, True)) <= 2048, "发送绑定或端点不符")
    boundary = uuid4().hex
    headers = {"X-NuGet-ApiKey": key, "X-NuGet-Protocol-Version": "4.1.0",
               "Content-Type": f"multipart/form-data; boundary={boundary}"}
    part = (f'--{boundary}\r\nContent-Disposition: form-data; name="package"; filename="package.nupkg"\r\n'
            'Content-Type: application/octet-stream\r\n\r\n').encode()
    body = part + data + f"\r\n--{boundary}--\r\n".encode()
    headers["Content-Length"] = str(len(body))
    request_once(url.hostname, "PUT", url.path, headers, body, {201} if symbols else {201, 202}, binding)


class Release(hosted.Release):
    def __init__(self):
        index = load(INDEX, INDEX_SHA)
        self.links = login.GITLINKS
        self.packages = index["packages"]
        self.frozen_main = index["releaseCommit"]
        self.items = {}
        for row in index["archives"]:
            name = row["id"]
            filename = Path(row["path"]).name
            dependencies = [{"packageId": key, "version": version[1:-1],
                             "source": "reuse" if key == public.OLD_NAME else "batch"}
                            for key, version in row["dependencies"].items()]
            self.items[filename] = row | {"packageId": name, "fileName": filename, "prerequisites": dependencies}
        require(index["manifestSha256"] == MANIFEST_SHA and index["gitlinks"] == self.links
                and len(self.items) == 52 and index["edges"] == 40, "定稿索引身份不符")
        self.batch = oidc.Batch(hosted.WORKFLOW, "Next major preview NuGet", "v10.6.0",
                                {key: row["sha256"] for key, row in self.items.items()})
        self.lengths = {key: row["bytes"] for key, row in self.items.items()}
        self.identity = {"scope": "stable-106-publishing", "repository": oidc.REPO, "publisher": oidc.OWNER,
                         "workflow": login.WORKFLOW, "environment": hosted.ENVIRONMENT, "mode": MODE,
                         "tag": self.batch.tag, "manifestSha256": MANIFEST_SHA, "inventorySha256": INDEX_SHA,
                         "gitlinks": self.links, "releaseCommit": self.frozen_main}

    def approval(self, values):
        selected = {key: values[key] for key in hosted.INPUTS.values() if key != "intent"}
        for key in ("workflowCommit", "tagCommit", "tagObject"):
            oidc.commit_sha(selected[key])
        for key in ("draftId", "assetId", "loginRun"):
            require(oidc.github_id(selected[key]) == selected[key], "GitHub ID 格式不符")
        item = self.item(selected["fileName"])
        package = self.packages[item["id"]]
        return self.identity | selected | {"sequence": item["sequence"], "packageId": item["id"],
            "packageVersion": item["version"], "productionCommit": package["baseCommit"],
            "kind": item["kind"], "bytes": item["bytes"], "uploadSha256": item["sha256"]}

    def run(self, binding, *, login_only=False, await_identity=False):
        run_id = binding["loginRun" if login_only else "runId"]
        title = oidc.run_title(login.MODE if login_only else MODE, "" if login_only else binding["intent"], self.batch)
        run = oidc.run_attempt(run_id, title, binding["workflowCommit"], batch=self.batch, await_identity=await_identity)
        current = oidc.github(f"actions/runs/{run_id}")
        require(str(current["id"]) == run_id and current["run_attempt"] == 1
                and run["actor"]["login"] == oidc.OWNER, "运行已重跑或操作者不符")
        return run

    def facts(self, binding, *, login_only=False, prior_failure=False):
        run = self.run(binding, login_only=login_only)
        require(run["status"] == "completed", "等待原运行终态")
        response = oidc.github(f"actions/runs/{run['id']}/attempts/1/jobs")
        return self.job_facts(response, run["conclusion"], login_only=login_only, prior_failure=prior_failure)

    @staticmethod
    def job_facts(response, conclusion, *, login_only=False, prior_failure=False):
        jobs = {job["name"]: job for job in response["jobs"]}
        require(response["total_count"] == len(response["jobs"]) == 3 and jobs.keys() == {login.MODE, MODE, oidc.JOB}
                and all(job["status"] == "completed" for job in jobs.values()), "作业不完整或重复")
        job = jobs.pop(login.MODE if login_only else MODE)
        require(all(other["conclusion"] == "skipped" and other["steps"] == [] for other in jobs.values()),
                "互斥作业未明确跳过")
        expected = LOGIN_STEPS if login_only else PUSH_STEPS
        relevant = [step for step in job["steps"] if step["name"] in expected]
        # 只忽略 runner 自动添加的外围步骤，未知步骤不得从查证事实中消失。
        names = [step["name"] for step in job["steps"]]
        post = [] if login_only else ["Post 准备 NuGet CLI"]
        wrappers = ["Set up job", *expected, *post, "Post " + CHECKOUT, "Complete job"]
        require(names == [name for name in wrappers if name in names]
                and all(step["status"] == "completed" for step in job["steps"]), "作业有未知、重复、乱序或未完成步骤")
        if prior_failure:
            require(conclusion == job["conclusion"] == "failure"
                    and all(step["conclusion"] in ("success", "skipped") for step in job["steps"]
                            if step["name"] not in expected), "原运行或步骤未核实失败终态")
        success = (conclusion == job["conclusion"] == "success"
                   and [step["name"] for step in relevant] == expected
                   and all(step["status"] == "completed" and step["conclusion"] == "success" for step in relevant))
        require(not login_only or success, "同提交的稳定仅登录缺少有效步骤或结果")
        return {"jobId": oidc.github_id(job["id"]), "result": job["conclusion"], "success": success,
                "steps": [[step["name"], step["conclusion"]] for step in relevant]}

    def check_login(self, binding):
        head = self.head(binding["workflowCommit"])
        self.check_source(head, login.WORKFLOW)
        return self.facts(binding, login_only=True)

    @staticmethod
    def check_source(head, path):
        original = oidc.github(f"contents/{path}?ref={head}")
        blob = subprocess.check_output(["git", "hash-object", path], cwd=ROOT, text=True).strip()
        require(original["type"] == "file" and original["sha"] == blob, "原工作流或发送入口与核准版本不符")

    def unique_run(self, binding):
        title = oidc.run_title(MODE, binding["intent"], self.batch)
        result = oidc.github(f"actions/workflows/{hosted.WORKFLOW}/runs?branch=main&event=workflow_dispatch"
                             f"&head_sha={binding['workflowCommit']}&per_page=100")
        runs = result["workflow_runs"]
        matches = [row["id"] for row in runs if row["display_title"] == title]
        require(result["total_count"] == len(runs) and len(matches) == 1, "原派发无唯一运行，保留意向")
        return oidc.github_id(matches[0])

    def draft(self, binding):
        draft = oidc.github(f"releases/{binding['draftId']}")
        require(draft["prerelease"] is False and draft["target_commitish"] == binding["tagCommit"],
                "草稿发布类型或目标不符")
        assets = oidc.draft_assets(binding["draftId"], self.batch, lengths=self.lengths)
        ids = {name: oidc.github_id(row["id"]) for name, row in assets.items()}
        require(ids[binding["fileName"]] == binding["assetId"], "本件附件 ID 已变")
        asset = assets[binding["fileName"]]
        require(asset.get("label") is None or isinstance(asset["label"], str), "附件放行标记格式不符")
        return asset, digest(encoded(ids)).hexdigest()

    def verify_public(self, name, directory, *, reuse=False, symbols=False):
        package = self.packages[name]
        require(reuse == (name == public.OLD_NAME), "复用件身份不符")
        directory.mkdir(parents=True)
        client = public.OfficialNuGet(20)
        dotnet = public.Dotnet(directory, sdk_config=public.SDK_CONFIG)
        record = {"packageId": name, "version": package["version"], "manifestSha256": MANIFEST_SHA,
                  "recordedAt": timestamp(), "main": {}}
        try:
            archive = public.verify_main(client, dotnet, directory, name, package["version"], record["main"],
                members=package.get("members"), signed_sha=package.get("signedSha256"),
                repository={"type": "git", "url": package["repository"], "commit": package["baseCommit"]})
            if symbols or reuse:
                record["symbols"] = {}
                public.verify_symbols(client, dotnet, directory, archive, package["dll"]["path"],
                                      package["pdb"]["sha256"], record["symbols"])
                record["symbols"]["sourceCommit"] = package["baseCommit"]
        except public.Pending:
            record["status"] = "pending"
        except (VerificationError, BadZipFile, ParseError, ValueError, KeyError):
            record["status"] = "failed"
        else:
            record["status"] = "verified"
        write_durable_json(directory / "receipt.json", record)
        return record

    def runner(self, action):
        key = os.environ.pop("NUGET_API_KEY", None)
        env = os.environ
        event = load(Path(env["GITHUB_EVENT_PATH"]))["inputs"]
        require(event.keys() == hosted.INPUTS.keys() | {"mode"} and event["mode"] == MODE
                and env["GITHUB_REPOSITORY"] == oidc.REPO and env["GITHUB_REF"] == "refs/heads/main"
                and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
                and env["GITHUB_JOB"] == MODE and env["GITHUB_WORKFLOW_REF"] == f"{oidc.REPO}/{login.WORKFLOW}@refs/heads/main",
                "非登记首次手动稳定单件作业")
        selected = {field: event[arg] for arg, field in hosted.INPUTS.items()}
        head = selected["workflowCommit"]
        require(hosted.valid_intent(selected["intent"]) and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == head
                and subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() == head,
                "意向或检出身份不符")
        binding = self.approval(selected) | {"intent": selected["intent"], "runId": oidc.github_id(env["GITHUB_RUN_ID"])}
        item = self.item(binding["fileName"])
        directory = Path(env["RUNNER_TEMP"]) / MODE
        path = directory / item["fileName"]
        self.check_login(binding)
        self.release_tag(binding)
        require(self.run(binding)["status"] == "in_progress", "本次单件运行状态不符")
        for attempt in range(16 if action == "prepare" else 1):
            asset, binding["assetsSha256"] = self.draft(binding)
            if asset.get("label") == permit(binding):
                break
            if attempt < 15 and action == "prepare":
                time.sleep(3)
        else:
            raise VerificationError("附件缺少本件本次放行")
        ready = directory / "permit.json"
        cleared = directory / "write-cleared.json"
        if action == "prepare":
            directory.mkdir()
            oidc.download_asset(directory, path.name, asset, self.batch)
        self.check_file(path, item)
        if action != "prepare":
            require(load(ready) == binding, "实物或放行已变")
        if action in ("prepare", "check-write"):
            self.gate(item, directory / action)
            self.head(head)
            write_durable_json(ready if action == "prepare" else cleared, binding)
        else:
            require(action == "push" and load(cleared) == binding and key, "未获登录后写入放行")
            self.head(head)
            (directory / "consumed").touch(exist_ok=False)
            send_archive(item, path.read_bytes(), key, binding)
        return 0


class Ledger:
    def __init__(self, release, work):
        self.release = release
        self.work = work
        self.path = work / "ledger.json"
        self.records = []
        self.intents, self.runs, self.logins = set(), set(), set()
        if {p.name for p in work.iterdir()} <= {"ledger.lock"}:
            require(release.identity["scope"] == "offline-106-simulation",
                    "本批已有正式意向，须使用原账本，禁止从空目录重新提交")
            return
        state = load(self.path)
        self.records = state.pop("records")
        require(state == release.identity and isinstance(self.records, list) and 1 <= len(self.records) <= 52,
                "正式账本身份不符")
        names = list(release.items)
        for index, entry in enumerate(self.records):
            # 同序号原件仅保留一次，先验原件及其独立回执，再验本次记录。
            if "recovery" in entry:
                prior = entry["recovery"]["prior"]
                require("recovery" not in prior, "禁止再次恢复")
                self.validate_attempt(prior, names[index])
            self.validate_attempt(entry, names[index])
            require(entry["status"] == "verified" or index == len(self.records) - 1, "未决项后不能继续")
        require({p.name for p in work.iterdir()} <= {"ledger.json", "ledger.lock"} |
                {f"evidence-{ticket}" for ticket in self.intents}, "正式目录混入其他记录")

    def validate_attempt(self, entry, name):
        release = self.release
        binding = entry["binding"]
        ticket = binding["intent"]
        approval = release.approval(binding)
        require(hosted.valid_intent(ticket) and ticket not in self.intents and binding["fileName"] == name
                and entry["receipt"] == f"evidence-{ticket}"
                and type(entry["permitAttempted"]) is bool
                and public.HEX_SHA256.fullmatch(binding["assetsSha256"]), "账本意向、顺序或审批不符")
        self.intents.add(ticket)
        require(binding["loginRun"] not in self.runs, "仅登录与上传运行号重复")
        self.logins.add(binding["loginRun"])
        expected = approval | {"intent": ticket, "assetsSha256": binding["assetsSha256"]}
        if "runId" in binding:
            run_id = oidc.github_id(binding["runId"])
            require(run_id not in self.runs | self.logins, "运行号重复")
            self.runs.add(run_id)
            expected["runId"] = run_id
        require(binding == expected and self.same_draft(binding), "账本绑定或草稿不符")
        status = entry["status"]
        require(status in ("intent", "pending", "conflict", "matched", "verified"), "账本条目状态不符")
        fields = {"binding", "createdAt", "approvalSha256", "receipt", "status", "permitAttempted"}
        require(not entry["permitAttempted"] or "runId" in binding, "无运行号却已放行")
        if status != "intent":
            fields.update(("observation", "receiptSha256"))
            require("runId" in binding and hosted.valid_intent(entry["observation"])
                    and public.HEX_SHA256.fullmatch(entry["receiptSha256"]), "查证记录索引不符")
            directory = self.work / entry["receipt"] / entry["observation"]
            require(directory.resolve() == directory, "回执目录不能经链接替换")
            receipt = load(directory / "result.json", entry["receiptSha256"])
            require(receipt["binding"] == binding and receipt["status"] == status
                    and receipt["evidence"] == entry["observation"]
                    and load(directory / "receipt.json") == receipt["public"], "回执与原意向不符")
            if status == "verified":
                if "existing" in receipt:
                    link = receipt["existing"]
                    self.check_existing(entry, link, receipt["facts"], receipt["public"])
                    require(receipt["accepted"] is False and receipt["proofSha256"] is None,
                            "接续不能改写原尝试受理事实")
                else:
                    require(entry["permitAttempted"] and receipt["accepted"] is True
                            and (receipt["facts"]["success"] is True or receipt.get("proofSha256")), "缺少受理依据")
                require(receipt["public"]["status"] == "verified"
                        and receipt["public"]["packageId"] == binding["packageId"]
                        and receipt["public"]["version"] == binding["packageVersion"]
                        and receipt["public"]["manifestSha256"] == MANIFEST_SHA
                        and ("symbols" in receipt["public"]) == (binding["kind"] == "snupkg"),
                        "缺少本件受理或公开验收")
        if "recovery" in entry:
            fields.add("recovery")
            link = entry["recovery"]
            approval["recovery"] = self.recovery(link["prior"], approval, link["proofSha256"])
            require(link == approval["recovery"], "恢复关联或旧标记不符")
        require(entry.keys() == fields and digest(encoded(approval)).hexdigest() == entry["approvalSha256"],
                "账本条目字段或审批摘要不符")

    def history(self, entry, facts, *, current=None):
        folder = self.work / entry["receipt"]
        require(folder.resolve() == folder, "回执路径不能经链接替换")
        for directory in folder.iterdir():
            require(directory.resolve() == directory and hosted.valid_intent(directory.name), "历史回执目录不符")
            if directory == current:
                continue
            previous = load(directory / "result.json")
            require(previous["evidence"] == directory.name and previous["binding"] == entry["binding"]
                    and previous["facts"] == facts and previous["public"] == load(directory / "receipt.json"),
                    "历史回执与原尝试不一致")
            yield previous

    def proof(self, entry, facts, proof_sha, *, outcome, receipt_sha):
        require(proof_sha and public.HEX_SHA256.fullmatch(proof_sha), "缺少独立核准的证明摘要")
        old = entry["binding"]
        use = "existing" if outcome == "existing" else "recovery"
        folder = self.work.parent / (use + "-" + old["intent"])
        require(folder.resolve() == folder and folder.is_dir(), "缺少原意向对应的证明目录")
        proof = load(folder / "proof.json", proof_sha)
        reference = folder / (old["intent"] + ".txt")
        require(reference.is_file() and not reference.is_symlink() and reference.read_bytes().strip(), "证明原件不可核")
        source = proof["source"]
        expected = {"binding": old, "runAttempt": 1, "facts": facts, "approvalSha256": entry["approvalSha256"],
                    "receiptSha256": receipt_sha, "source": source, "outcome": outcome,
                    "reference": reference.name, "referenceSha256": sha256(reference)}
        if outcome == "not-sent":
            require(source == "github-actions" and PUT_PREFIX.encode() not in reference.read_bytes(),
                    "缺少原运行未发送证明或存在相反发送记录")
            jobs = load(reference)
            require(all(oidc.github_id(job["run_id"]) == old["runId"] and type(job["run_attempt"]) is int
                        and job["run_attempt"] == 1 and job["head_sha"] == old["workflowCommit"] for job in jobs["jobs"])
                    and self.release.job_facts(jobs, "failure", prior_failure=True) == facts,
                    "未发送原始作业记录与首次运行不符")
            expected["otherChannelsExcluded"] = True
        elif outcome == "not-accepted" and source == "nuget.org-protocol":
            # 原始记录从首次运行对应作业的上传步骤独立核取，逐字节比较，不接受再序列化。
            require(old["kind"] == "nupkg" and reference.read_bytes() == (put_line(old, 400, True) + "\n").encode(),
                    "原 PUT 缺失、重复或不符合主包协议拒绝规则")
        else:
            require(source in ("nuget.org-support", "nuget.org-publisher"), "缺少可核实的官方来源")
        require(encoded(proof) == encoded(expected), "结论、原尝试或证明原件不匹配")
        return source

    @staticmethod
    def same_public(left, right):
        # 比较已验字节和来源，不比较每次访问的时间与路由。
        return (all(left[key] == right[key] for key in ("packageId", "version", "manifestSha256"))
                and all(left["main"][key] == right["main"][key] for key in
                        ("downloadSha256", "repository", "signatureMemberSha256", "memberListSha256", "signature"))
                and ("symbols" in left) == ("symbols" in right)
                and ("symbols" not in left or all(left["symbols"][key] == right["symbols"][key] for key in
                                                 ("dllSha256", "debug", "pdbSha256", "sourceCommit"))))

    def check_existing(self, entry, link, facts, observed):
        require(set(link) == {"proofSha256", "observation", "receiptSha256"}
                and hosted.valid_intent(link["observation"]) and public.HEX_SHA256.fullmatch(link["receiptSha256"]),
                "已存在实物缺少独立依据")
        path = self.work / entry["receipt"] / link["observation"] / "result.json"
        previous = load(path, link["receiptSha256"])
        require(previous["status"] in ("matched", "conflict") and previous["public"]["status"] == "verified"
                and previous["accepted"] is False and previous["proofSha256"] is None and not facts["success"]
                and self.same_public(previous["public"], observed), "原实物未验、已有受理或重新查证不一致")
        self.proof(entry, facts, link["proofSha256"], outcome="existing", receipt_sha=link["receiptSha256"])
        for old in self.history(entry, facts):
            require(old["accepted"] is False and old["proofSha256"] is None
                    and (old["public"]["status"] == "pending" or
                         (old["public"]["status"] == "verified" and self.same_public(old["public"], observed))),
                    "历史已有受理或实物冲突，停止接续")

    def recovery(self, prior, approval, proof_sha):
        require("recovery" not in prior, "恢复意向已经登记，只可按新意向查证")
        old = prior["binding"]
        require(prior["status"] == "pending" and "runId" in old,
                "须先查证原运行，仅无冲突的待查末件可申请恢复")
        receipt = load(self.work / prior["receipt"] / prior["observation"] / "result.json", prior["receiptSha256"])
        facts = receipt["facts"]
        steps = facts["steps"]
        require(facts["success"] is False and facts["result"] == "failure"
                and [name for name, _ in steps] == PUSH_STEPS, "原运行缺少失败终态或完整步骤")
        results = [result for _, result in steps]
        require("failure" in results, "原作业没有可核实的失败步骤")
        index = results.index("failure")
        require(results == ["success"] * index + ["failure"] + ["skipped"] * (len(steps) - index - 1),
                "须核实唯一失败位置及其后明确跳过的步骤")
        unsent = results[-1] == "skipped"
        require(prior["permitAttempted"] or (unsent and index <= PUSH_STEPS.index(oidc.PREPARE_STEP)),
                "运行步骤与未尝试放行的记录矛盾")
        for previous in self.history(prior, facts):
            require(previous["accepted"] is False and previous["status"] == previous["public"]["status"] == "pending"
                    and previous["proofSha256"] is None, "历史回执已有受理、实物或冲突，停止恢复")
        source = self.proof(prior, facts, proof_sha, outcome="not-sent" if unsent else "not-accepted",
                            receipt_sha=prior["receiptSha256"])
        require(approval == self.release.approval(old) | {"workflowCommit": approval["workflowCommit"],
                                                         "loginRun": approval["loginRun"]}
                and approval["workflowCommit"] not in (old["workflowCommit"], old["tagCommit"])
                and approval["loginRun"] not in (old["loginRun"], old["runId"]),
                "恢复只允许同件原身份、后继提交和全新稳定仅登录")
        link = {"prior": prior, "priorPermit": permit(old) if prior["permitAttempted"] else "", "proofSha256": proof_sha}
        if source in ("github-actions", "nuget.org-protocol"):
            link["source"] = source
        return link

    def recovery_plan(self, approval, proof_sha):
        require(self.records, "恢复必须使用原正式账本，禁止从空目录重投")
        return approval | {"recovery": self.recovery(self.records[-1], approval, proof_sha)}

    def check_prior_run(self, link):
        prior = link["prior"]
        original = load(self.work / prior["receipt"] / prior["observation"] / "result.json", prior["receiptSha256"])
        binding = prior["binding"]
        require(self.release.unique_run(binding) == binding["runId"]
                and self.release.facts(binding, prior_failure=True) == original["facts"], "原失败运行与查账回执不一致")
        self.release.check_source(binding["workflowCommit"], login.WORKFLOW)
        if link.get("source") == "nuget.org-protocol":
            self.release.check_source(binding["workflowCommit"], "eng/publish_106_stable.py")

    def same_draft(self, binding):
        return not self.records or all(binding[key] == self.records[0]["binding"][key]
                                       for key in ("draftId", "tagObject", "tagCommit", "assetsSha256"))

    def save(self):
        write_durable_json(self.path, self.release.identity | {"records": self.records})

    def submit(self, args):
        release = self.release
        approval = load(args.approval, args.approval_sha256)
        expected = release.approval(approval)
        if args.not_accepted_sha256 is not None:
            expected = self.recovery_plan(expected, args.not_accepted_sha256)
        else:
            require(not self.records or self.records[-1]["status"] == "verified",
                    "末件未验，须按原意向查证。仅确证未发送或受理前拒绝后可另批恢复一次")
            require(expected["sequence"] == len(self.records) + 1, "只放行首个未登记项")
        require(approval == expected and args.approval_sha256 == digest(encoded(expected)).hexdigest(),
                "须由维护者独立核准本件底稿及摘要")
        require(expected["loginRun"] not in self.runs, "仅登录与上传运行号重复")
        # 恢复关联仅用于本地审批与查账，不能改变 runner 由事件重建的绑定。
        link = expected.pop("recovery", None)
        old_label = link["priorPermit"] if link else ""
        name = expected["fileName"]
        require(os.environ.get("GH_TOKEN"), "未提供本次 GitHub 身份")
        from stable_106_inventory import inventory
        require(inventory(args.bundle.resolve(), args.versions) == load(INDEX, INDEX_SHA), "输入与定稿索引不符")
        if link:
            self.check_prior_run(link)
        release.check_login(expected)
        release.release_tag(expected)
        asset, assets_sha = release.draft(expected)
        binding = expected | {"intent": uuid4().hex, "assetsSha256": assets_sha}
        require(self.same_draft(binding) and (asset.get("label") or "") == old_label, "草稿附件或原放行标记不符")
        ticket = binding["intent"]
        require(ticket not in self.intents, "新意向与历史重复")
        # 前置检查不产生意向，失败时保留检查材料，不能污染账本。
        evidence = self.work.parent / f"gate-{ticket}"
        release.gate(release.item(name), evidence)
        release.head(binding["workflowCommit"])
        entry = {"binding": binding, "approvalSha256": args.approval_sha256, "createdAt": timestamp(),
                 "status": "intent", "receipt": f"evidence-{ticket}", "permitAttempted": False}
        if link:
            entry["recovery"] = link
            self.records[-1] = entry
        else:
            self.records.append(entry)
        self.save()
        print(f"已登记 {ticket}，只可按原意向查账", flush=True)
        inputs = hosted.event_inputs(binding) | {"mode": MODE}
        dispatched = github_write(hosted.DISPATCH_PATH, "POST", {"ref": "main", "inputs": inputs})
        run_id = oidc.github_id(dispatched["workflow_run_id"])
        require(run_id not in self.runs | self.logins and run_id != binding["loginRun"], "派发返回重复运行号，须查证新意向")
        binding["runId"] = run_id
        self.save()
        require(release.run(binding, await_identity=True)["status"] in ("queued", "pending", "waiting", "in_progress"),
                "首次运行已终止或不符")
        release.release_tag(binding)
        release.head(binding["workflowCommit"])
        entry["permitAttempted"] = True
        self.save()
        asset, current = release.draft(binding)
        require(current == assets_sha and (asset.get("label") or "") == old_label, "附件或原标记在派发期间变化")
        label = permit(binding)
        result = github_write(f"releases/assets/{binding['assetId']}", "PATCH", {"label": label})
        require(result["label"] == label and oidc.github_id(result["id"]) == binding["assetId"], "放行回读不符")
        print(f"已放行首次运行 {binding['runId']}，尚待查证受理与公开实物")
        return 0

    def reconcile(self, args):
        require(self.records and self.records[-1]["binding"]["fileName"] == args.archive,
                "只查账本末件原意向")
        entry = self.records[-1]
        if entry["status"] == "verified":
            print("原件已验，无需重复操作")
            return 0
        binding = entry["binding"]
        ticket = binding["intent"]
        link = entry.get("recovery")
        if link:
            self.check_prior_run(link)
        if "runId" not in binding:
            binding["runId"] = self.release.unique_run(binding)
            require(binding["runId"] not in self.runs | self.logins, "回读运行号重复")
            self.release.run(binding)
            self.save()
        facts = self.release.facts(binding)
        if link:
            asset, current = self.release.draft(binding)
            sent = any(name == oidc.PUSH_STEP and result != "skipped" for name, result in facts["steps"])
            labels = {link["priorPermit"]} if not sent else set()
            if entry["permitAttempted"]:
                labels.add(permit(binding))
            require(current == binding["assetsSha256"] and (asset.get("label") or "") in labels,
                    "恢复运行的附件或放行标记与已知事实不符")
        folder = self.work / entry["receipt"]
        previous = (load(folder / entry["observation"] / "result.json", entry["receiptSha256"])
                    if entry["status"] != "intent" else {})
        require(not previous or (previous["binding"] == binding and previous["facts"] == facts), "原回执冲突")
        proof_sha = previous.get("proofSha256")
        existing = None
        proof = load(args.proof, args.proof_sha256) if args.proof else None
        if args.proof and proof["outcome"] == "existing":
            require(entry["status"] in ("matched", "conflict") and args.proof.resolve() ==
                    self.work.parent / ("existing-" + ticket) / "proof.json", "须先取得匹配实物并独立核实归属")
            existing = {"proofSha256": args.proof_sha256, "observation": entry["observation"],
                        "receiptSha256": entry["receiptSha256"]}
            self.check_existing(entry, existing, facts, previous["public"])
        elif args.proof:
            require(entry["permitAttempted"] and not facts["success"]
                    and [step[0] for step in facts["steps"]] == PUSH_STEPS
                    and all(step[1] == "success" for step in facts["steps"][:-1])
                    and facts["steps"][-1][1] in ("failure", "cancelled", "timed_out")
                    and proof["binding"] == binding
                    and proof["source"] in ("nuget.org-support", "nuget.org-publisher")
                    and proof["outcome"] == "confirmed" and proof["reference"] == f"{ticket}.txt",
                    "补证与原意向或来源不符")
            reference = args.proof.parent / proof["reference"]
            require(not reference.is_symlink() and reference.is_file() and reference.read_bytes().strip()
                    and sha256(reference) == proof["referenceSha256"] and proof_sha in (None, args.proof_sha256),
                    "独立原始补证缺失或冲突")
            proof_sha = args.proof_sha256
        accepted = entry["permitAttempted"] and (facts["success"] or bool(proof_sha))
        evidence = folder / uuid4().hex
        observed = self.release.readback(self.release.item(args.archive), evidence)
        status = "pending"
        if observed["status"] == "verified":
            status = "verified" if accepted or existing else "matched"
            # 单有实物匹配可申请核定归属。曾有内容冲突则不能用后一次成功覆盖。
            for old in self.history(entry, facts, current=evidence):
                prior = old["public"]
                if prior["status"] == "failed" or (prior["status"] == "verified" and not self.same_public(prior, observed)):
                    status = "conflict"
                    break
        elif observed["status"] == "failed":
            status = "conflict"
        receipt = {"binding": binding, "facts": facts, "proofSha256": proof_sha, "accepted": accepted,
                   "public": observed, "status": status, "evidence": evidence.name}
        if existing and status == "verified":
            receipt["existing"] = existing
        # 每次查证独占目录，原账本指向的回执始终可读，最后原子切换指向。
        path = evidence / "result.json"
        write_durable_json(path, receipt)
        entry.update(status=status, observation=evidence.name, receiptSha256=sha256(path))
        self.save()
        basis = "已证实受理" if accepted else "原尝试受理待查"
        if "existing" in receipt:
            basis += "，按已存在实物独立确认接续"
        print(f"{args.archive} 意向 {ticket}，{basis}，核验 {status}")
        return {"verified": 0, "pending": 2, "matched": 1, "conflict": 1}[status]


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "check-write", "push"):
        commands.add_parser(command)
    plan = commands.add_parser("plan", allow_abbrev=False)
    for name in hosted.INPUTS.keys() - {"intent"}:
        plan.add_argument("--" + name.replace("_", "-"), required=True)
    submit = commands.add_parser("submit", allow_abbrev=False)
    reconcile = commands.add_parser("reconcile", allow_abbrev=False)
    for command in (plan, submit, reconcile):
        command.add_argument("--work", type=Path, required=command != plan)
    for command in (plan, submit):
        command.add_argument("--not-accepted-sha256", help="人工恢复须独立核准未发送或未受理证明记录的 SHA-256")
    submit.add_argument("--bundle", type=Path, required=True)
    submit.add_argument("--versions", type=Path, required=True)
    submit.add_argument("--approval", type=Path, required=True)
    submit.add_argument("--approval-sha256", required=True)
    reconcile.add_argument("--archive", required=True)
    reconcile.add_argument("--proof", type=Path)
    reconcile.add_argument("--proof-sha256")
    try:
        arguments = sys.argv[1:] if argv is None else argv
        flags = [arg.split("=")[0] for arg in arguments if arg.startswith("--")]
        require(len(flags) == len(set(flags)), "禁止重复参数")
        args = parser.parse_args(arguments)
        release = Release()
        if args.command == "plan":
            fields = {key: getattr(args, arg) for arg, key in hosted.INPUTS.items() if arg != "intent"}
            approval = release.approval(fields)
            if args.work is not None or args.not_accepted_sha256 is not None:
                require(args.work and args.work.is_dir() and not args.work.is_symlink(), "恢复计划须指定原账本目录")
                ledger = Ledger(release, args.work.resolve())
                approval = ledger.recovery_plan(approval, args.not_accepted_sha256)
            print(encoded(approval).decode(), end="")
            return 0
        if args.command in ("prepare", "check-write", "push"):
            return release.runner(args.command)
        if args.command == "reconcile":
            require(bool(args.proof) == bool(args.proof_sha256), "补证须同时提供独立摘要")
        work = args.work.resolve(strict=True)
        require(not args.work.is_symlink() and work.is_dir(), "须指定原有独立账本目录")
        require(not (work / "ledger.lock").is_symlink(), "账本锁不能经链接替换")
        with (work / "ledger.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            ledger = Ledger(release, work)
            return ledger.submit(args) if args.command == "submit" else ledger.reconcile(args)
    except (Invalid, VerificationError) as error:
        print(f"稳定单件操作停止：{error}", file=sys.stderr)
    except (OSError, HTTPException, KeyError, ValueError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(f"稳定单件操作停止：{type(error).__name__}，已有意向请查原记录", file=sys.stderr)
    return 1


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    sys.exit(main())
