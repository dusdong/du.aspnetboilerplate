#!/usr/bin/env python3
"""下一主版本预发布的单件托管上传、记账和接续。"""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import uuid4

import next_major_public as public
import r5_oidc as oidc
from r4_public_release import timestamp
from r5_public_release import write_durable_json
from verify import ROOT, VerificationError, read_json, require, sha256


WORKFLOW = "publish-next-major-preview.yml"
WORKFLOW_PATH = f".github/workflows/{WORKFLOW}"
ENVIRONMENT = "nuget-r5"
TAG = f"v{public.VERSION}"
INVENTORY_SHA = "06b005f0655d1f2b3776c3de047da12c78257f7842b6c7b124f5e56ceba0cda2"
WRITE_GATE = "登录后复核写入条件"
MODE = "PREVIEW_MODE"
DISPATCH_PATH = f"actions/workflows/{WORKFLOW}/dispatches"
REJECTED_DISPATCH = (400, 401, 403, 422)
INPUTS = {
    "workflow_commit": "workflowCommit", "tag_commit": "tagCommit", "tag_object": "tagObject",
    "draft_id": "draftId", "asset_id": "assetId", "login_run": "loginRun",
    "archive": "fileName", "intent": "intent",
}


# 仅锁定这一次主包请求、原审批和已核实的脱敏证据。普通 403 不构成重试凭证。
COLLECTION_INTENT = "67f4882089064176a10a5c96968274da"
COLLECTION_APPROVAL = "0c6f0528a7b087bd74850fd725bd79f7c66daf8faa9446591befec6c737e81f6"
COLLECTION_RECEIPT = "2c703144f4a440bd835db7b7235b30d73a4b7303d760b259df33a724c4832c1c"
COLLECTION_EVIDENCE = {
    "push.log": "0eceabc10c39149d7930d7f0abcfad3fc41662f859545dfbe0fe7fecae447ba3",
    "jobs.json": "74bdee582381c7d1db24350754da697912ceee6835658426230e8c9350e20371",
    "policy.json": "c6833939124dfc4a173bba19c21c2776f63691292e0e734ec781c7ca1b05d43b",
    "before.txt": "bc09fc61f947bdde130a4a7b8f864c98d9186e1e331651ef429b7132375a81c3",
    "after.txt": "4e2fe7b19a5c8e1ffc86500dafedd3e30ad68bef701b627d0d31356677f73b71",
}


def approval_fields(binding, retry_of, evidence):
    require(retry_of is None or valid_intent(retry_of), "原意向 ID 不合法")
    approval = binding | {"retryOf": retry_of}
    if evidence is not None:
        original = json.dumps(binding | {"retryOf": None}, ensure_ascii=False, indent=2) + "\n"
        require(retry_of == COLLECTION_INTENT and hashlib.sha256(original.encode()).hexdigest() == COLLECTION_APPROVAL,
                "仅接受原集合主包的相同实物和托管身份")
        for name, digest in COLLECTION_EVIDENCE.items():
            require(sha256(evidence / name) == digest, f"原拒绝或权限修复证据不符：{name}")
        approval["collection403"] = {"runId": "50986642216", "maxAttempts": 1,
                                     "receiptSha256": COLLECTION_RECEIPT, "evidenceSha256": COLLECTION_EVIDENCE}
    return approval


class Release:
    def __init__(self, version=public.VERSION):
        self.version = version
        require(version in public.RELEASES, "未登记的托管发行批次")
        if version == public.MIT14:
            inventory, _, _ = public.mit14_inputs()
            inventory_sha = public.MIT14_SHA
            self.frozen_main = inventory["baselineCommit"]
        elif version == public.FRAMEWORK_10_6:
            inventory, _, _ = public.framework_10_6_inputs()
            inventory_sha = sha256(public.FRAMEWORK_10_6_ROOT / "inventory.json")
            self.frozen_main = inventory["frozenMainCommit"]
        else:
            inventory = public.pinned_json(public.INVENTORY, INVENTORY_SHA)
            public.preview_inputs()
            inventory_sha = INVENTORY_SHA
            self.frozen_main = None
        tag = f"v{version}"
        self.links = inventory["gitlinks"]
        if version == public.MIT14:
            self.links = self.links | {"aspnetboilerplate": inventory["extensionCommit"]}
        self.items = {row["fileName"]: row for row in inventory["items"]}
        self.batch = oidc.Batch(WORKFLOW, "Next major preview NuGet", tag,
                                {name: row["sha256"] for name, row in self.items.items()})
        self.lengths = {name: row["bytes"] for name, row in self.items.items()}
        self.identity = {
            "schemaVersion": 1, "repository": oidc.REPO, "publisher": oidc.OWNER,
            "workflow": WORKFLOW_PATH, "environment": ENVIRONMENT, "tag": tag,
            "version": version, "manifestSha256": (inventory["manifestSha256"] if version == public.MIT14
                                                   else inventory["manifest"]["sha256"]),
            "inventorySha256": inventory_sha, "batchSha256": inventory["zip"]["sha256"], "gitlinks": self.links,
        }
        if version == public.MIT14:
            self.identity.update(baselineCommit=self.frozen_main, baselineGitlinks=inventory["gitlinks"],
                                 reuseSha256=inventory["reuseSha256"])

    def require_login(self, run_id, head):
        steps = oidc.require_login(run_id, head, self.batch, check_head=True)
        if self.version == public.MIT14:
            require(all(steps.get(name, {}).get("conclusion") == "success"
                        for name in ("交换 NuGet OIDC 凭据", "仅登录运行复核 main"))
                    and all(steps.get(name, {}).get("conclusion") == "skipped"
                            for name in (oidc.PREPARE_STEP, WRITE_GATE)),
                    "仅登录须实际交换、复核 main 并跳过单件准备与写入")

    def item(self, name):
        require(name in self.items, "只接受本批逐件清单所列的主包和符号包")
        return self.items[name]

    def check_file(self, path, item):
        require(path.name == item["fileName"] and path.is_file() and
                path.stat().st_size == item["bytes"] and sha256(path) == item["sha256"],
                f"{item['fileName']} 长度或 SHA-256 与冻结归档不符")

    def head(self, expected):
        expected = oidc.commit_sha(expected)
        ref = oidc.github("git/ref/heads/main")["object"]
        require(ref["type"] == "commit" and ref["sha"] == expected, "远端 main 已离开获核准的工作流提交")
        oidc.check_gitlinks(expected, expected=self.links)
        return expected

    def workflow_transition(self, binding):
        # 默认沿用标签的工作流，只有登记了精确新旧文件的批次可以替换。
        return None

    def release_tag(self, binding):
        head, target, expected = (oidc.commit_sha(binding[key])
                                  for key in ("workflowCommit", "tagCommit", "tagObject"))
        require(oidc.check_tag(self.batch, target) == expected, "附注 tag 对象已改变")
        if self.frozen_main is not None and target != self.frozen_main:
            relation = oidc.github(f"compare/{self.frozen_main}...{target}?per_page=1")
            require(relation["merge_base_commit"]["sha"] == self.frozen_main and relation["status"] == "ahead",
                    "附注 tag 须接续候选 Git 接入提交")
        oidc.check_gitlinks(target, expected=self.links)
        transition = self.workflow_transition(binding)
        if head != target:
            relation = oidc.github(f"compare/{target}...{head}?per_page=1")
            require(relation["merge_base_commit"]["sha"] == target and relation["status"] == "ahead",
                    "获核准工作流提交须接续原附注 tag 的提交")
            original = oidc.github(f"contents/{WORKFLOW_PATH}?ref={target}")
            current = oidc.github(f"contents/{WORKFLOW_PATH}?ref={head}")
            require(original["type"] == current["type"] == "file", "工作流须为文件")
            blobs = oidc.commit_sha(original["sha"]), oidc.commit_sha(current["sha"])
            if transition is None:
                require(blobs[0] == blobs[1], "接续提交须保留原 tag 的工作流文件")
            else:
                require(blobs == transition, "接续工作流与核准的新旧文件不符")

    def draft(self, binding):
        assets = oidc.draft_assets(binding["draftId"], self.batch, lengths=self.lengths, prerelease=True)
        require(oidc.github_id(assets[binding["fileName"]]["id"]) == binding["assetId"], "草稿本件的附件 ID 已改变")
        return assets

    def fixed_fields(self, item, selected):
        for key in ("draftId", "assetId", "loginRun"):
            oidc.github_id(selected[key])
            require(isinstance(selected[key], str), "工作流输入的 GitHub ID 须为字符串")
        for key in ("workflowCommit", "tagCommit", "tagObject"):
            oidc.commit_sha(selected[key])
        source = ({"packageVersion": item["version"], "productionCommit": item["commit"]}
                  if self.version == public.MIT14 else {})
        return self.identity | source | {
            "fileName": item["fileName"], "packageId": item["packageId"], "kind": item["kind"],
            "uploadSha256": item["sha256"], "bytes": item["bytes"],
        } | selected

    def verify_public(self, name, directory, **options):
        if self.version != public.VERSION:
            options["release_version"] = self.version
        return verify_public(name, directory, **options)

    def readback(self, item, directory):
        return self.verify_public(item["packageId"], directory, symbols=item["kind"] == "snupkg")

    def target_absent(self, item, result):
        role = "symbols" if item["kind"] == "snupkg" else "main"
        requests = result.get(role, {}).get("observations", [])
        return result["status"] == "pending" and bool(requests) and requests[-1]["httpStatus"] == 404

    def require_absent(self, item, result):
        require(self.target_absent(item, result),
                f"{item['fileName']} 尚未证实目标目前不可见，见公开回执：{result['status']}")

    def gate(self, item, evidence):
        for dependency in item["prerequisites"]:
            name = dependency["packageId"]
            result = self.verify_public(name, evidence / name, reuse=dependency["source"] == "reuse")
            require(result["status"] == "verified" and result["version"] == dependency["version"],
                    f"前序 {name} {dependency['version']} 尚未通过公开验签：{result['status']}")
        self.require_absent(item, self.readback(item, evidence / "target"))

    def runner_head(self):
        env = os.environ
        if self.version == public.MIT14:
            require(env[MODE] == "publish" or
                    (env[MODE] == "login-only" and not any(env.get(f"PREVIEW_{arg.upper()}")
                                                           for arg in INPUTS if arg != "workflow_commit")),
                    "仅登录不接受单件发行参数")
        head = oidc.commit_sha(env["PREVIEW_WORKFLOW_COMMIT"])
        require(env["GITHUB_REPOSITORY"] == oidc.REPO and env["GITHUB_REF"] == "refs/heads/main"
                and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
                and env["GITHUB_WORKFLOW_REF"] == f"{oidc.REPO}/{WORKFLOW_PATH}@refs/heads/main"
                and oidc.commit_sha(env["GITHUB_SHA"]) == oidc.commit_sha(env["GITHUB_WORKFLOW_SHA"]) == head
                and subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() == head,
                "检出提交、工作流来源或首次手动运行身份不符")
        return self.head(head)

    def runner_binding(self):
        head = self.runner_head()
        require(os.environ[MODE] == "publish", "当前运行未请求单件上传")
        selected = {key: os.environ[f"PREVIEW_{arg.upper()}"] for arg, key in INPUTS.items()}
        require(selected["workflowCommit"] == head and valid_intent(selected["intent"]),
                "工作流提交或意向身份不符")
        return self.fixed_fields(self.item(selected["fileName"]), selected) | {
            "runId": oidc.github_id(os.environ["GITHUB_RUN_ID"]), "runAttempt": 1,
        }

    def runner(self, action):
        if action == "check-head":
            print(json.dumps(self.identity | {"workflowCommit": self.runner_head(),
                                             "runId": oidc.github_id(os.environ["GITHUB_RUN_ID"]),
                                             "runAttempt": 1}, ensure_ascii=False))
            return 0
        use_cli_106 = self.version in (public.FRAMEWORK_10_6, public.MIT14)
        if use_cli_106 and action == "push":
            key = os.environ.pop("NUGET_API_KEY", None)
            require(key and os.environ.pop("NUGET_SYMBOL_API_KEY", None) == key, "缺少同次交换的临时 NuGet 凭据")
        binding = self.runner_binding()
        directory = Path(os.environ["RUNNER_TEMP"]) / "next-major-preview"
        item = self.item(binding["fileName"])
        path = directory / item["fileName"]
        self.release_tag(binding)
        if action == "prepare":
            self.require_login(binding["loginRun"], binding["workflowCommit"])
            oidc.run_attempt(binding["runId"], oidc.run_title("publish", binding["intent"], self.batch),
                             binding["workflowCommit"], await_identity=True, batch=self.batch)
            for attempt in range(16):
                assets = self.draft(binding)
                if assets[path.name].get("label") == permit_label(binding):
                    break
                if attempt < 15:
                    time.sleep(3)
            else:
                raise VerificationError("草稿附件未获当前运行及意向的单次放行")
            directory.mkdir()
            oidc.download_asset(directory, path.name, assets[path.name], self.batch)
            self.check_file(path, item)
            self.gate(item, directory / "gate")
            self.head(binding["workflowCommit"])
            write_durable_json(directory / "permit.json", binding)
            print(json.dumps(binding, ensure_ascii=False))
            return 0
        self.check_file(path, item)
        require(read_json(directory / "permit.json") == binding and
                self.draft(binding)[path.name].get("label") == permit_label(binding),
                "运行、实物或当前草稿附件的单次放行不匹配")
        # 登录期间或依赖核验后发布目标可能已出现。
        if action == "check-write":
            self.require_absent(item, self.readback(item, directory / "before-push"))
            self.head(binding["workflowCommit"])
            write_durable_json(directory / "write-cleared.json", binding)
            return 0
        if not use_cli_106:
            require(os.getenv("NUGET_API_KEY") and os.getenv("NUGET_SYMBOL_API_KEY"), "缺少临时 NuGet 凭据")
        require(read_json(directory / "write-cleared.json") == binding, "缺少本次运行的登录后写入复核")
        self.head(binding["workflowCommit"])
        if use_cli_106:
            return oidc.push_archive(path, item["sha256"], once=True, binding=binding, api_key=key)
        return oidc.push_archive(path, item["sha256"], once=True)


def verify_public(name, directory, *, reuse=False, symbols=False, release_version=public.VERSION):
    opts = argparse.Namespace(action="verify-reuse" if reuse else "verify", package=name, work=directory,
                              timeout=20, symbols=symbols, release_version=release_version)
    status = public.run(opts)
    result = read_json(directory / "receipt.json")
    require(status == {"verified": 0, "failed": 1, "pending": 2}[result["status"]], "公开回执状态不匹配")
    return result


def valid_intent(ticket):
    return isinstance(ticket, str) and re.fullmatch(r"[a-f0-9]{32}", ticket)


def permit_label(binding):
    identity = json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(identity).hexdigest()
    return f"preview:{binding['runId']}:{binding['intent']}:{digest}"


def checked_json(path, digest):
    require(public.HEX_SHA256.fullmatch(digest) and sha256(path) == digest, f"{path.name} 独立 SHA-256 不匹配")
    return read_json(path)


def event_inputs(binding):
    return {arg: binding[key] for arg, key in INPUTS.items()} | {"mode": "publish"}


class Ledger:
    def __init__(self, release, work):
        self.release = release
        self.work = work
        self.path = work / "ledger.json"
        self.state = read_json(self.path) if self.path.exists() else release.identity | {"attempts": {}}
        require(all(self.state.get(k) == v for k, v in release.identity.items()), "账目属于其他发行批次")

    def save(self):
        write_durable_json(self.path, self.state)

    def approved(self, args):
        approval = checked_json(args.approval, args.approval_sha256)
        row = self.release.item(approval["fileName"])
        selected = {key: approval[key] for key in INPUTS.values() if key not in ("fileName", "intent")}
        binding = self.release.fixed_fields(row, selected)
        require(approval == approval_fields(binding, approval["retryOf"], getattr(args, "collection_403", None)),
                "授权与目标版本、归档、冻结输入、账号或托管身份不一致")
        return row, binding, approval["retryOf"]

    def collection_rejection(self, history, binding, evidence):
        require(len(history) == 1, "集合主包须且仅有首次意向")
        prior = history[0]
        original = binding | {"intent": COLLECTION_INTENT, "runId": "50986642216", "runAttempt": 1}
        receipt = f"receipt-{COLLECTION_INTENT}.json"
        require(prior["binding"] == original and prior["approvalSha256"] == COLLECTION_APPROVAL
                and prior["receipt"] == receipt and prior["retryOf"] is None and prior["permitAttempted"]
                and prior["runCompleted"] and prior["outcome"] == "uncertain" and prior["status"] == "pending"
                and checked_json(self.work / receipt, COLLECTION_RECEIPT)["binding"] == original,
                "集合主包原意向、审批或回执不匹配")
        title = oidc.run_title("publish", COLLECTION_INTENT, self.release.batch)
        run = oidc.run_attempt(original["runId"], title, original["workflowCommit"], batch=self.release.batch)
        job = oidc.workflow_job(original["runId"])
        # 对照首次作业的全部步骤，包括登录、写前复核成功及上传一步失败。
        expected, = checked_json(evidence / "jobs.json", COLLECTION_EVIDENCE["jobs.json"])
        steps = [{k: step[k] for k in ("number", "name", "conclusion")} for step in job["steps"]]
        require(run["status"] == "completed" and run["conclusion"] == job["conclusion"] == "failure"
                and job["id"] == expected["id"] and steps == expected["steps"], "首次上传运行或作业步骤不匹配")
        return prior

    def record_run(self, entry):
        binding = entry["binding"]
        if "runId" not in binding:
            binding["runId"] = oidc.find_run(None, binding["intent"], self.release.batch)
            self.save()
        print(f"https://github.com/{oidc.REPO}/actions/runs/{binding['runId']}", flush=True)
        return binding["runId"]

    def submit(self, args):
        row, binding, retry_of = self.approved(args)
        name = row["fileName"]
        attempts = self.state["attempts"]
        history = attempts.get(name, [])
        same_approval = next((entry for entry in history if entry["approvalSha256"] == args.approval_sha256), None)
        if same_approval is not None:
            print(f"已登记意向 {same_approval['binding']['intent']}，请执行 reconcile")
            if not same_approval.get("dispatchRejection"):
                self.record_run(same_approval)
            return 2
        rejected = None
        if getattr(args, "collection_403", None) is not None:
            rejected = self.collection_rejection(history, binding, args.collection_403)
        elif history:
            prior = history[-1]
            require(retry_of == prior["binding"]["intent"] and prior.get("status") == "retryable",
                    f"{name} 原意向 {prior['binding']['intent']} 尚须查证或已受理，请执行 reconcile")
        else:
            require(retry_of is None, "该件尚无可接续的历史意向")
        require(all(not entry.get("permitAttempted") or entry.get("runCompleted")
                    for records in attempts.values() for entry in records),
                "另有已尝试附件放行的托管上传尚无终态，请先按原意向执行 reconcile")
        if self.release.version == public.MIT14:
            # 运行结束不代表已查清受理归属。即使公开索引出现同版包，也不能据此放行后继件。
            for records in attempts.values():
                latest = records[-1]
                if latest is rejected:
                    continue
                if latest.get("retryOf") == COLLECTION_INTENT:
                    require(latest.get("status") == "verified", "集合主包一次续作已用，待验收前停止派发")
                require(latest.get("outcome") != "uncertain" and latest.get("status") != "conflict",
                        "另有受理不明或冲突的归档，请先按原意向查证")
        path = args.bundle / row["path"]
        self.release.check_file(path, row)
        self.release.head(binding["workflowCommit"])
        self.release.release_tag(binding)
        self.release.require_login(binding["loginRun"], binding["workflowCommit"])
        assets = self.release.draft(binding)
        draft = {key: binding[key] for key in ("tagCommit", "tagObject", "draftId")}
        draft["assetIds"] = {key: oidc.github_id(value["id"]) for key, value in assets.items()}
        require(self.state.get("draft", draft) == draft, "既有 tag、草稿或附件身份已改变")
        ticket = uuid4().hex
        self.release.gate(row, self.work / f"gate-{ticket}")
        self.release.head(binding["workflowCommit"])
        entry = {"binding": binding | {"intent": ticket, "runAttempt": 1}, "retryOf": retry_of,
                 "approvalSha256": args.approval_sha256, "createdAt": timestamp(),
                 "receipt": f"receipt-{ticket}.json"}
        if rejected is not None:
            entry["collection403"] = {"receiptSha256": COLLECTION_RECEIPT, "evidenceSha256": COLLECTION_EVIDENCE}
        self.state["draft"] = draft
        attempts.setdefault(name, []).append(entry)
        self.save()
        print(f"已持久化意向 {ticket}，收据 {entry['receipt']}", flush=True)
        try:
            result = oidc.github(DISPATCH_PATH, method="POST", include_status=True,
                                 data={"ref": "main", "inputs": event_inputs(entry["binding"])})
        except oidc.GitHubHTTPError as error:
            if error.status in REJECTED_DISPATCH:
                entry["dispatchRejection"] = {"method": "POST", "endpoint": DISPATCH_PATH,
                                              "httpStatus": error.status, "at": timestamp()}
                self.save()
            raise
        entry["binding"]["runId"] = oidc.github_id(result.get("workflow_run_id"))
        self.save()
        run_id = self.record_run(entry)
        oidc.run_attempt(run_id, oidc.run_title("publish", ticket, self.release.batch), binding["workflowCommit"],
                         await_identity=True, batch=self.release.batch)
        self.release.release_tag(binding)
        self.release.draft(binding)
        self.release.head(binding["workflowCommit"])
        label = permit_label(entry["binding"])
        # PATCH 的响应也可能丢失，先持久化可能已授予的放行。
        entry["permitAttempted"] = True
        self.save()
        remote = oidc.github(f"releases/assets/{binding['assetId']}", method="PATCH", data={"label": label})
        require(remote.get("label") == label and oidc.github_id(remote["id"]) == binding["assetId"],
                "GitHub 附件单次放行回读不符")
        return 0

    def run_facts(self, entry):
        binding = entry["binding"]
        rejection = entry.get("dispatchRejection")
        if rejection:
            require(rejection["method"] == "POST" and rejection["endpoint"] == DISPATCH_PATH and
                    rejection["httpStatus"] in REJECTED_DISPATCH and
                    "runId" not in binding and not entry.get("permitAttempted"), "派发拒绝证据与意向不符")
            return {"phase": "dispatch-rejected", "dispatchRejection": rejection}
        run_id = self.record_run(entry)
        permit_attempted = entry.get("permitAttempted")
        expected = binding["workflowCommit"] if permit_attempted else None
        run = oidc.run_attempt(run_id, oidc.run_title("publish", binding["intent"], self.release.batch),
                               expected, batch=self.release.batch)
        require(run.get("status") == "completed", "原托管运行尚未结束，继续查证原运行")
        job = oidc.workflow_job(run_id, workflow=self.release.batch.workflow)
        steps = {step["name"]: step for step in job["steps"]}
        push = steps.get(oidc.PUSH_STEP, {})
        facts = {"runHead": run["head_sha"], "runConclusion": run["conclusion"],
                 "jobConclusion": job.get("conclusion"), "pushStep": push}
        job_skipped = job.get("conclusion") == "skipped" and all(
            step["conclusion"] == "skipped" for step in steps.values()
        )
        if run["head_sha"] != binding["workflowCommit"]:
            require(not permit_attempted and job_skipped, "运行 SHA 已漂移，尚无作业全部跳过且未放行的证据")
            asset = self.release.draft(binding)[binding["fileName"]]
            require(asset.get("label") != permit_label(binding), "漂移运行的附件出现绑定放行，须继续调查")
            return facts | {"phase": "drift-skipped"}
        if push.get("conclusion") == "success":
            require(permit_attempted and all(steps.get(step, {}).get("conclusion") == "success" for step in
                    (oidc.HEAD_STEP, oidc.PREPARE_STEP, oidc.CHECK_STEP, WRITE_GATE)),
                    "上传缺少身份、实物、登录或写入条件复核")
            return facts | {"phase": "push-succeeded"}
        push_skipped = job_skipped or push.get("conclusion") == "skipped"
        return facts | {"phase": "push-skipped" if push_skipped else "uncertain"}

    def reconcile(self, args):
        records = self.state["attempts"].get(args.archive, [])
        require(records, "该件尚无可查证的托管意向")
        entry = records[-1]
        binding = entry["binding"]
        facts = self.run_facts(entry)
        accepted = facts["phase"] == "push-succeeded"
        skipped = facts["phase"] in ("push-skipped", "drift-skipped", "dispatch-rejected")
        reference = None
        if args.proof:
            require(not accepted and not skipped, "原运行已直接记录受理或跳过")
            proof = checked_json(args.proof, args.proof_sha256)
            outcome = proof["outcome"]
            require(proof["binding"] == binding and (
                (outcome == "confirmed" and proof["source"] in ("nuget.org-publisher", "nuget.org-support")) or
                (outcome == "not-accepted" and proof["source"] == "nuget.org-support")),
                "外部凭证与原运行、实物或权威来源不匹配")
            original = (args.proof.parent / proof["reference"]).resolve()
            require(original != args.proof.resolve() and original.is_file() and
                    original.read_bytes().strip() and sha256(original) == proof["referenceSha256"],
                    "缺少独立的原始脱敏证据或摘要不符")
            require(all(other is entry or other.get("proofReferenceSha256") != proof["referenceSha256"]
                        for history in self.state["attempts"].values() for other in history),
                    "原始证据已用于另一上传意向")
            reference = proof["referenceSha256"]
            accepted = outcome == "confirmed"
            skipped = outcome == "not-accepted"
            require(entry.get("proofReferenceSha256") in (None, reference), "原运行已有不同的外部凭证")
        receipt = self.work / entry["receipt"]
        previous = read_json(receipt) if receipt.is_file() else None
        if previous:
            require(previous["binding"] == binding and all(previous.get(key) == value for key, value in facts.items()),
                    "原运行回读与既有收据冲突")
            if previous.get("proofReferenceSha256"):
                require(reference is None or reference == previous["proofReferenceSha256"], "已有外部凭证与现有证据不符")
                accepted = previous["outcome"] == "accepted"
                skipped = previous["outcome"] == "not-accepted"
                reference = previous["proofReferenceSha256"]
        outcome = "accepted" if accepted else ("not-accepted" if skipped else "uncertain")
        evidence = self.work / f"public-{binding['intent']}-{uuid4().hex}"
        write_durable_json(receipt, facts | {"binding": binding,
                                     "outcome": outcome, "proofReferenceSha256": reference,
                                     "recordedAt": timestamp(), "publicReceipt": str(evidence / "receipt.json")})
        was_verified = entry.get("status") == "verified"
        if self.release.version == public.MIT14:
            entry["outcome"] = outcome
        entry.update(runCompleted="runId" in binding, status="pending", proofReferenceSha256=reference)
        self.save()
        row = self.release.item(args.archive)
        result = self.release.readback(row, evidence)
        status = "verified" if accepted and result["status"] == "verified" else "pending"
        if result["status"] == "failed" or (result["status"] == "verified" and not accepted):
            status = "conflict"
        if skipped and self.release.target_absent(row, result):
            status = "retryable"
        if status == "verified":
            entry["verifiedPublicReceipt"] = str(evidence / "receipt.json")
        elif status == "pending" and was_verified:
            status = "verified"
        entry["status"] = status
        self.save()
        print(f"{args.archive} 原意向 {binding['intent']}，{facts['phase']}，受理状态 {outcome}，"
              f"本次核对 {status}，收据 {receipt}")
        return {"verified": 0, "retryable": 0, "conflict": 1, "pending": 2}[status]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-version", choices=public.RELEASES, default=public.VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    login = commands.add_parser("check-login", help="回读指定工作流提交的仅登录运行和上传跳过状态")
    login.add_argument("--workflow-commit", required=True)
    login.add_argument("--login-run", required=True)
    for action in ("check-head", "prepare", "check-write", "push"):
        commands.add_parser(action)
    plan = commands.add_parser("plan", help="根据固定发行输入输出供维护者核准的单件授权底稿")
    for arg in INPUTS:
        if arg != "intent":
            plan.add_argument("--" + arg.replace("_", "-"), required=True)
    plan.add_argument("--retry-of")
    submit = commands.add_parser("submit")
    for command in (plan, submit):
        command.add_argument("--collection-403", type=Path, help="仅本批集合主包一次权限拒绝的独立证据目录")
    submit.add_argument("--work", type=Path, required=True)
    submit.add_argument("--bundle", type=Path, required=True)
    submit.add_argument("--approval", type=Path, required=True)
    submit.add_argument("--approval-sha256", required=True)
    reconcile = commands.add_parser("reconcile")
    reconcile.add_argument("--work", type=Path, required=True)
    reconcile.add_argument("--archive", required=True)
    reconcile.add_argument("--proof", type=Path)
    reconcile.add_argument("--proof-sha256")
    args = parser.parse_args()
    try:
        release = Release(args.release_version)
        if args.command == "check-login":
            head = oidc.commit_sha(args.workflow_commit)
            release.require_login(args.login_run, head)
            release.head(head)
            print(json.dumps(release.identity | {"workflowCommit": head, "loginRun": args.login_run,
                                                 "runAttempt": 1}, ensure_ascii=False))
            return 0
        if args.command == "plan":
            selected = {key: getattr(args, arg) for arg, key in INPUTS.items() if arg not in ("intent", "archive")}
            binding = release.fixed_fields(release.item(args.archive), selected)
            approval = approval_fields(binding, args.retry_of, args.collection_403)
            print(json.dumps(approval, ensure_ascii=False, indent=2))
            return 0
        if args.command in ("submit", "reconcile"):
            require(bool(getattr(args, "proof", None)) == bool(getattr(args, "proof_sha256", None)),
                    "外部凭证须同时提供独立 SHA-256")
            work = args.work.resolve()
            work.mkdir(parents=True, exist_ok=True, mode=0o700)
            with (work / "ledger.lock").open("a", encoding="utf-8") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                ledger = Ledger(release, work)
                return getattr(ledger, args.command)(args)
        return release.runner(args.command)
    except (VerificationError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"预发布托管发行：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
