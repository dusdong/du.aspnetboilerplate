#!/usr/bin/env python3
"""10.6 定稿单件放行。仅 submit 可派发，只有登记的托管作业能执行 push。"""

import fcntl
from hashlib import sha256 as digest
from http.client import HTTPException, HTTPSConnection
import json
import os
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


def request_once(host, method, path, headers, body, accepted):
    # 新连接只发一次，不跟随跳转，不把服务端正文或鉴权信息带进错误输出。
    connection = HTTPSConnection(host, timeout=90)
    try:
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        print(f"{host} {method} HTTP {response.status}", flush=True)
        require(response.status in accepted, "写请求未获预期响应，停止并查证原意向")
        if host == "api.github.com":
            return json.loads(response.read(), object_pairs_hook=unique)
    finally:
        connection.close()


def github_write(endpoint, method, data):
    token = os.environ.get("GH_TOKEN")
    require(token, "缺少本次获准的 GitHub 身份")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
               "User-Agent": "du-106-publishing", "X-GitHub-Api-Version": "2026-03-10"}
    return request_once("api.github.com", method, f"/repos/{oidc.REPO}/{endpoint}", headers, encoded(data), {200})


def send_archive(item, data, key):
    require(key and digest(data).hexdigest() == item["sha256"], "临时凭据缺失或发送字节不符")
    symbols = item["kind"] == "snupkg"
    role = "symbol-push" if symbols else "package-push"
    url, = [urlsplit(url) for url, stage in oidc.NUGET_REQUESTS.items() if stage == ("PUT", role)]
    boundary = uuid4().hex
    headers = {"X-NuGet-ApiKey": key, "Content-Type": f"multipart/form-data; boundary={boundary}"}
    part = (f'--{boundary}\r\nContent-Disposition: form-data; name="package"; filename="package.nupkg"\r\n'
            'Content-Type: application/octet-stream\r\n\r\n').encode()
    request_once(url.hostname, "PUT", url.path, headers, part + data + f"\r\n--{boundary}--\r\n".encode(),
                 {201} if symbols else {201, 202})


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

    def facts(self, binding, *, login_only=False):
        run = self.run(binding, login_only=login_only)
        require(run["status"] == "completed", "等待原运行终态")
        response = oidc.github(f"actions/runs/{run['id']}/attempts/1/jobs")
        jobs = {job["name"]: job for job in response["jobs"]}
        require(response["total_count"] == len(response["jobs"]) == 3 and jobs.keys() == {login.MODE, MODE, oidc.JOB}
                and all(job["status"] == "completed" for job in jobs.values()), "作业不完整或重复")
        job = jobs.pop(login.MODE if login_only else MODE)
        require(all(other["conclusion"] == "skipped" and other["steps"] == [] for other in jobs.values()),
                "互斥作业未明确跳过")
        expected = LOGIN_STEPS if login_only else PUSH_STEPS
        relevant = [step for step in job["steps"] if step["name"] in expected]
        success = (run["conclusion"] == job["conclusion"] == "success"
                   and [step["name"] for step in relevant] == expected
                   and all(step["status"] == "completed" and step["conclusion"] == "success" for step in relevant))
        require(not login_only or success, "同提交的稳定仅登录缺少有效步骤或结果")
        return {"jobId": oidc.github_id(job["id"]), "result": job["conclusion"], "success": success,
                "steps": [[step["name"], step["conclusion"]] for step in relevant]}

    def check_login(self, binding):
        head = self.head(binding["workflowCommit"])
        # 核实际运行对应的完整登记文件，环境由该提交的静态作业绑定。
        workflow = oidc.github(f"contents/{login.WORKFLOW}?ref={head}")
        blob = subprocess.check_output(["git", "hash-object", login.WORKFLOW], cwd=ROOT, text=True).strip()
        require(workflow["type"] == "file" and workflow["sha"] == blob, "工作流或环境绑定不符")
        return self.facts(binding, login_only=True)

    def draft(self, binding):
        draft = oidc.github(f"releases/{binding['draftId']}")
        require(draft["prerelease"] is False and draft["target_commitish"] == binding["tagCommit"],
                "草稿发布类型或目标不符")
        assets = oidc.draft_assets(binding["draftId"], self.batch, lengths=self.lengths)
        ids = {name: oidc.github_id(row["id"]) for name, row in assets.items()}
        require(ids[binding["fileName"]] == binding["assetId"], "本件附件 ID 已变")
        return assets[binding["fileName"]], digest(encoded(ids)).hexdigest()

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
            send_archive(item, path.read_bytes(), key)
        return 0


class Ledger:
    def __init__(self, release, work):
        self.release = release
        self.work = work
        self.path = work / "ledger.json"
        self.records = []
        if {p.name for p in work.iterdir()} <= {"ledger.lock"}:
            return
        state = load(self.path)
        self.records = state.pop("records")
        require(state == release.identity and isinstance(self.records, list) and 1 <= len(self.records) <= 52,
                "正式账本身份不符")
        names = list(release.items)
        intents, runs = set(), set()
        for index, entry in enumerate(self.records):
            binding = entry["binding"]
            ticket = binding["intent"]
            approval = release.approval(binding)
            require(hosted.valid_intent(ticket) and ticket not in intents and binding["fileName"] == names[index]
                    and entry["approvalSha256"] == digest(encoded(approval)).hexdigest()
                    and entry["receipt"] == f"evidence-{ticket}"
                    and type(entry["permitAttempted"]) is bool
                    and public.HEX_SHA256.fullmatch(binding["assetsSha256"]), "账本意向、顺序或审批不符")
            intents.add(ticket)
            expected = approval | {"intent": ticket, "assetsSha256": binding["assetsSha256"]}
            if "runId" in binding:
                run_id = oidc.github_id(binding["runId"])
                require(run_id not in runs and run_id != binding["loginRun"], "运行号重复")
                runs.add(run_id)
                expected["runId"] = run_id
            require(binding == expected and self.same_draft(binding), "账本绑定或草稿不符")
            status = entry["status"]
            require(status in ("intent", "pending", "conflict", "verified")
                    and (status == "verified" or index == len(self.records) - 1), "未决项后不能继续")
            fields = {"binding", "createdAt", "approvalSha256", "receipt", "status", "permitAttempted"}
            require(not entry["permitAttempted"] or "runId" in binding, "无运行号却已放行")
            if status != "intent":
                fields.update(("observation", "receiptSha256"))
                require("runId" in binding and hosted.valid_intent(entry["observation"])
                        and public.HEX_SHA256.fullmatch(entry["receiptSha256"]), "查证记录索引不符")
                directory = work / entry["receipt"] / entry["observation"]
                require(directory.resolve() == directory, "回执目录不能经链接替换")
                receipt = load(directory / "result.json", entry["receiptSha256"])
                require(receipt["binding"] == binding and receipt["status"] == status
                        and receipt["evidence"] == entry["observation"]
                        and load(directory / "receipt.json") == receipt["public"], "回执与原意向不符")
                if status == "verified":
                    require(entry["permitAttempted"] is True and "runId" in binding and receipt["accepted"] is True
                            and (receipt["facts"]["success"] is True or receipt.get("proofSha256"))
                            and receipt["public"]["status"] == "verified"
                            and receipt["public"]["packageId"] == binding["packageId"]
                            and receipt["public"]["version"] == binding["packageVersion"]
                            and receipt["public"]["manifestSha256"] == MANIFEST_SHA
                            and ("symbols" in receipt["public"]) == (binding["kind"] == "snupkg"),
                            "缺少本件受理或公开验收")
            require(entry.keys() == fields, "账本条目字段不符")
        require({p.name for p in work.iterdir()} <= {"ledger.json", "ledger.lock"} |
                {entry["receipt"] for entry in self.records},
                "正式目录混入其他记录")

    def same_draft(self, binding):
        return not self.records or all(binding[key] == self.records[0]["binding"][key]
                                       for key in ("draftId", "tagObject", "tagCommit", "assetsSha256"))

    def save(self):
        write_durable_json(self.path, self.release.identity | {"records": self.records})

    def submit(self, args):
        release = self.release
        approval = load(args.approval, args.approval_sha256)
        require(approval == release.approval(approval) and args.approval_sha256 == digest(encoded(approval)).hexdigest(),
                "须由维护者独立核准本件底稿及摘要")
        name = approval["fileName"]
        require((not self.records or self.records[-1]["status"] == "verified")
                and approval["sequence"] == len(self.records) + 1, "只放行首个未登记项，未决先查原意向")
        require(os.environ.get("GH_TOKEN"), "未提供本次 GitHub 身份")
        from stable_106_inventory import inventory
        require(inventory(args.bundle.resolve(), args.versions) == load(INDEX, INDEX_SHA), "输入与定稿索引不符")
        release.check_login(approval)
        release.release_tag(approval)
        asset, assets_sha = release.draft(approval)
        binding = approval | {"intent": uuid4().hex, "assetsSha256": assets_sha}
        require(self.same_draft(binding) and not asset.get("label"), "草稿附件已变或已有放行")
        ticket = binding["intent"]
        # 前置检查不产生意向，失败时保留检查材料，不能污染账本。
        evidence = self.work.parent / f"gate-{ticket}"
        release.gate(release.item(name), evidence)
        release.head(binding["workflowCommit"])
        entry = {"binding": binding, "approvalSha256": args.approval_sha256, "createdAt": timestamp(),
                 "status": "intent", "receipt": f"evidence-{ticket}", "permitAttempted": False}
        self.records.append(entry)
        self.save()
        print(f"已登记 {ticket}，只可按原意向查账", flush=True)
        inputs = hosted.event_inputs(binding) | {"mode": MODE}
        dispatched = github_write(hosted.DISPATCH_PATH, "POST", {"ref": "main", "inputs": inputs})
        binding["runId"] = oidc.github_id(dispatched["workflow_run_id"])
        self.save()
        require(release.run(binding, await_identity=True)["status"] in ("queued", "pending", "waiting", "in_progress"),
                "首次运行已终止或不符")
        release.release_tag(binding)
        asset, current = release.draft(binding)
        require(current == assets_sha and not asset.get("label"), "附件在派发期间变化")
        release.head(binding["workflowCommit"])
        entry["permitAttempted"] = True
        self.save()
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
        if "runId" not in binding:
            title = oidc.run_title(MODE, ticket, self.release.batch)
            result = oidc.github(f"actions/workflows/{hosted.WORKFLOW}/runs?branch=main&event=workflow_dispatch"
                                 f"&head_sha={binding['workflowCommit']}&per_page=100")
            runs = result["workflow_runs"]
            matches = [row["id"] for row in runs if row["display_title"] == title]
            require(result["total_count"] == len(runs) and len(matches) == 1, "原派发无唯一运行，保留意向")
            binding["runId"] = oidc.github_id(matches[0])
            self.release.run(binding)
            self.save()
        facts = self.release.facts(binding)
        folder = self.work / entry["receipt"]
        previous = (load(folder / entry["observation"] / "result.json", entry["receiptSha256"])
                    if entry["status"] != "intent" else {})
        require(not previous or (previous["binding"] == binding and previous["facts"] == facts), "原回执冲突")
        proof_sha = previous.get("proofSha256")
        if args.proof:
            proof = load(args.proof, args.proof_sha256)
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
            status = "verified" if accepted else "conflict"
        elif observed["status"] == "failed":
            status = "conflict"
        receipt = {"binding": binding, "facts": facts, "proofSha256": proof_sha, "accepted": accepted,
                   "public": observed, "status": status, "evidence": evidence.name}
        # 每次查证独占目录，原账本指向的回执始终可读，最后原子切换指向。
        path = evidence / "result.json"
        write_durable_json(path, receipt)
        entry.update(status=status, observation=evidence.name, receiptSha256=sha256(path))
        self.save()
        print(f"{args.archive} 意向 {ticket}，受理{'已证实' if accepted else '待查'}，核验 {status}")
        return {"verified": 0, "pending": 2, "conflict": 1}[status]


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
    for command in (submit, reconcile):
        command.add_argument("--work", type=Path, required=True)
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
            print(encoded(release.approval(fields)).decode(), end="")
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
