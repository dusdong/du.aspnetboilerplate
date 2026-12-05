#!/usr/bin/env python3
"""从冻结批次生成公开发行清单，匿名回读包和符号并登记可续作进度。"""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4
from zipfile import BadZipFile

import r5_app_view_batch
import r5_oidc
from r5_standalone_mapper_public_release import standalone_mapper_manifest
from r5_webhook_public_release import upload_approval, webhook_manifest
from r2_packages import NUGET_SOURCE
from r3_leaf_packages import bytes_sha256, checked_file
from r4_candidate_batch import load_frozen_batch as load_r4_batch
from r4_public_release import (MANIFEST_SHA256, HEX_SHA256, SIGNATURE, Dotnet, NuGet, Progress, normalized_owners,
                               timestamp, write_json)
from r4_release_manifest import BATCH_SHA256, RELEASE
from r5_candidate_batch import load_frozen_batch, verify_carried_package
from verify import VerificationError, read_json, require, sha256


READBACK_ERRORS = (BadZipFile, KeyError, OSError, ValueError, VerificationError, subprocess.TimeoutExpired)


def write_durable_json(path, record):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            json.dump(record, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            pending.replace(path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            pending.unlink(missing_ok=True)


def release_manifest(root, batch_sha, *, verify_carried=True):
    batch = load_frozen_batch(root, batch_sha, verify_carried=verify_carried)
    require(batch["schemaVersion"] == 2, "公开发行需要 R5 待发批次")
    release = batch["release"]
    return {
        "schemaVersion": 2,
        "release": {"repository": RELEASE["repository"], "tag": release["proposedTag"],
                    "qualificationCommit": release["mainCommit"], "commit": release["tagTarget"]},
        "nugetSource": NUGET_SOURCE, "batchSha256": batch_sha, "template": batch["template"],
        "publishOrder": release["uploadOrder"], "packages": batch["packages"], "carried": batch["publicPackages"],
    }, batch


def app_view_manifest(root, batch_sha, *, verify_carried=True):
    require(batch_sha == r5_oidc.APP_VIEW_BATCH_SHA, "应用视图发行只接受已登记的冻结清单摘要")
    if verify_carried:
        batch = r5_app_view_batch.verify(root, batch_sha)
    else:
        batch = read_json(checked_file(root, "manifest.json", batch_sha))
    name = r5_app_view_batch.PACKAGE
    main, symbols = (batch["candidate"][kind] for kind in ("main", "symbols"))
    version = main["version"]
    targets = r5_app_view_batch.TARGETS
    archives = {Path(row["file"]).name: row["sha256"] for row in (main, symbols)}
    require(archives == r5_oidc.APP_VIEW.archives and main["repository"]["commit"] ==
            r5_oidc.APP_VIEW_GITLINKS["aspnetboilerplate"], "发行原件或生产提交与冻结身份不同")
    for archive in (main, symbols):
        checked_file(root, archive["file"], archive["sha256"])
    # 从实际主包 nuspec 读取每个目标的直接内部依赖与裸版本下限。
    actual = r5_app_view_batch.archive_record(root, root / main["file"], name, version)
    dependencies = {tfm: {key: row["version"] for key, row in group.items() if key.startswith("Du.")}
                    for tfm, group in actual["dependencies"].items()}
    require(dependencies == {tfm: {"Du.Abp.Web.Common": "10.5.1"} for tfm in targets},
            "主包双目标的直接内部依赖与冻结批次不符")
    carried = {
        pkg: {"version": row["version"], "archive": {"path": row["file"], "sha256": row["sha256"]},
              "publicEvidence": {"uploadSha256": row["uploadSha256"], "downloadSha256": row["sha256"],
                                 "downloadUrl": row["downloadUrl"], "evidenceTag": row["evidenceTag"]}}
        for pkg, row in batch["carriedPackages"].items()
    }
    return {
        "schemaVersion": 2, "batchKind": "app-view",
        "release": {"repository": r5_oidc.REPO, "tag": r5_oidc.APP_VIEW.tag,
                    "workflow": r5_oidc.APP_VIEW.workflow, "productionGitlinks": r5_oidc.APP_VIEW_GITLINKS},
        "nugetSource": NUGET_SOURCE, "batchSha256": batch_sha,
        "publishOrder": [name], "carried": carried,
        "packages": {name: {"version": version, "targets": batch["targets"],
                            "archive": {"path": main["file"], "sha256": main["sha256"]},
                            "symbols": {"path": symbols["file"], "sha256": symbols["sha256"]},
                            "directInternalDependencies": dependencies[targets[0]],
                            "targetDependencies": dependencies}},
    }, batch


def load_release(root, batch_sha, path, expected, *, verify_carried=True, app_view=False, webhook=False,
                 standalone_mapper=False):
    require(HEX_SHA256.fullmatch(expected), "需要独立登记的发行清单 SHA-256")
    manifest = read_json(checked_file(path.parent, path.name, expected))
    if app_view or webhook or standalone_mapper:
        builder = (webhook_manifest if webhook else standalone_mapper_manifest if standalone_mapper
                   else app_view_manifest)
        derived, batch = builder(root, batch_sha, verify_carried=verify_carried)
        require(manifest == derived, "发行清单与指定冻结批次不一致")
        if webhook:
            require(expected == r5_oidc.WEBHOOK_INPUTS["manifestSha256"], "Webhook 托管发行清单摘要不同")
        return manifest, batch, root
    if expected == MANIFEST_SHA256:
        require(batch_sha == BATCH_SHA256, "R4 首发清单与独立批次摘要不符")
        batch = load_r4_batch(root, batch_sha)
        require(manifest["release"] == RELEASE and manifest["nugetSource"] == NUGET_SOURCE
                and manifest["handoff"]["batchSha256"] == batch_sha and manifest["template"] == batch["template"]
                and manifest["packages"].keys() == batch["packages"].keys(), "R4 发行输入不一致")
        return manifest, batch, root.parent
    derived, batch = release_manifest(root, batch_sha, verify_carried=verify_carried)
    require(manifest == derived, "R5 发行清单与指定冻结批次不一致")
    return manifest, batch, root


def verified_downloads(path, expected, manifest, manifest_sha, batch_sha):
    require(HEX_SHA256.fullmatch(expected), "需要独立登记的公开下载登记 SHA-256")
    report = read_json(checked_file(path.parent, path.name, expected))
    require(report.get("schemaVersion") == 2 and report.get("nugetSource") == NUGET_SOURCE
            and report.get("manifestSha256") == manifest_sha and report.get("batchSha256") == batch_sha,
            "公开下载登记的来源、发行或冻结批次不符")
    carried = manifest.get("carried", {})
    rows = report["packages"]
    require(rows.keys() == manifest["packages"].keys() | carried.keys(), "公开下载登记缺少维护包或含额外包")
    for name, row in rows.items():
        uploaded = manifest["packages"].get(name)
        proof = carried.get(name, {}).get("publicEvidence")
        upload = uploaded["archive"] if uploaded else {"sha256": proof["uploadSha256"]}
        expected_version = (uploaded or carried[name])["version"]
        require(row.get("version") == expected_version and row.get("uploadSha256") == upload["sha256"]
                and HEX_SHA256.fullmatch(row.get("downloadSha256", ""))
                and row["downloadSha256"] != upload["sha256"]
                and (not proof or row["downloadSha256"] == proof["downloadSha256"]),
                f"{name}/{expected_version} 公开下载摘要或版本不符")
    return rows


class ReleaseProgress(Progress):
    hosted_batch = r5_oidc.MAPPING
    fixed_tag = True
    strict_workflow_receipt = False

    def __init__(self, manifest, manifest_sha, batch_root, batch_sha, handoff, work, nuget, dotnet):
        self.batch_root = batch_root
        self.batch_sha = batch_sha
        self.carried = manifest.get("carried", {})
        self.confirming_main = None
        self.carried_records = self.load_carried_records()
        super().__init__(manifest, manifest_sha, handoff, work, nuget, dotnet)
        self.check_state()

    def load_carried_records(self):
        return read_json(self.batch_root / "public/verified-downloads.json")["packages"] if self.carried else {}

    def check_state(self):
        require(self.state.get("release") == self.manifest["release"] and self.state.get("nugetSource") == NUGET_SOURCE
                and self.state.get("batchSha256", self.batch_sha) == self.batch_sha,
                "进度记录的发行目标、来源或批次不符")

    def attempts(self, kind, name):
        return self.state.get("uploadIntents", {}).get(f"{kind}/{name}", [])

    def observation(self, kind, name):
        if self.confirming_main and (kind, name) == ("main", self.confirming_main["package"]):
            return self.confirming_main["observation"]
        attempts = self.attempts(kind, name)
        if not attempts:
            return super().observation(kind, name)
        intent = attempts[-1]
        return intent.get("result") or {
            "outcome": "pending", "version": intent["version"], "uploadSha256": intent["uploadSha256"],
            "evidence": intent["receipt"],
        }

    def reusable_main(self, name, record, observation):
        expected = self.manifest["packages"][name]
        return (bool(record) and record.get("version") == expected["version"]
                and record.get("uploadSha256") == expected["archive"]["sha256"]
                and super().reusable_main(name, record, observation))

    def carried_evidence(self, name):
        row = self.carried[name]
        try:
            independently_verified = self.carried_records[name]
            verify_carried_package(self.batch_root, name, row, independently_verified)
            return {"status": "verified", **independently_verified, "reason": "R4 匿名下载和仓库验签原证据匹配"}
        except READBACK_ERRORS as error:
            return {"version": row["version"], "status": "failed", "reason": str(error)}

    def check_carried(self, name):
        result = self.carried_evidence(name)
        history = self.state.setdefault("carried", {}).setdefault(name, [])
        if not history or {k: v for k, v in history[-1].items() if k != "time"} != result:
            history.append(result | {"time": timestamp()})
        print(f"{name}/{result['version']}/carried {result['status']} {result['reason']}")
        return result

    def save(self):
        if self.confirming_main:
            return
        self.check_state()
        self.state["batchSha256"] = self.batch_sha
        rows = {}
        for name, package in self.state["packages"].items():
            last = package.get("main", [None])[-1]
            if self.reusable_main(name, last, self.observation("main", name)):
                rows[name] = {key: last[key] for key in ("version", "uploadSha256", "downloadSha256")}
        for name in self.carried:
            result = self.carried_evidence(name)
            if result["status"] == "verified":
                rows[name] = {key: result[key] for key in ("version", "uploadSha256", "downloadSha256")}
        self.downloads.unlink(missing_ok=True)
        if self.state.get("uploadIntents"):
            write_durable_json(self.path, self.state)
        else:
            write_json(self.path, self.state)
        write_json(self.downloads, {
            "schemaVersion": 2, "nugetSource": NUGET_SOURCE, "manifestSha256": self.state["manifestSha256"],
            "batchSha256": self.batch_sha, "packages": rows,
        })

    def check_main(self, name):
        if name in self.carried:
            return self.check_carried(name)
        result = super().check_main(name)
        if result["status"] == "verified":
            print(f"{name}/{result['version']}/main verified：仓库签名、所有者、冻结内容和证据文件匹配")
        return result

    def verify(self, names, main_only):
        names = tuple(dict.fromkeys(names))
        carried = [self.check_carried(name) for name in names if name in self.carried]
        upload = [name for name in names if name not in self.carried]
        result = super().verify(upload, main_only)
        self.save()
        return 1 if any(row["status"] != "verified" for row in carried) else result

    def gate(self, name):
        code = super().gate(name)
        self.save()
        return code

    def record(self, kind, name, outcome, reference, owners, upload_sha=None):
        require(not self.attempts(kind, name), f"{name}/{kind} 已有上传意向，请使用 resolve 核对该次操作")
        if kind == "main" and outcome in ("accepted", "confirmed"):
            row = self.manifest["packages"][name]
            require(upload_sha == row["archive"]["sha256"], f"{name} 实传主包 SHA-256 与发行清单不符")
            checked_file(self.handoff, row["archive"]["path"], upload_sha)
        super().record(kind, name, outcome, reference, owners, upload_sha)

    def upload(self, kind, name, owners, lock, *, oidc=None, tag_commit=None, workflow_commit=None, approval=None):
        require(self.carried or self.hosted_batch == r5_oidc.STANDALONE_MAPPER, "upload 仅适用于 R5 待发批次")
        return self._upload(kind, name, owners, lock, oidc=oidc, tag_commit=tag_commit,
                            workflow_commit=workflow_commit, approval=approval)

    def _upload(self, kind, name, owners, lock, *, oidc=None, tag_commit=None, workflow_commit=None, approval=None):
        batch = self.hosted_batch
        row = self.manifest["packages"][name]
        archive = row["archive"] if kind == "main" else row["symbols"]
        require(archive, f"{name} 无此角色的上传归档")
        authorization = None
        if batch in r5_oidc.PINNED_WORKFLOWS:
            require(oidc and tag_commit and workflow_commit and approval, "上传需要单件授权和托管运行参数")
            draft_id, login_run = map(r5_oidc.github_id, oidc)
            path, digest = approval
            require(HEX_SHA256.fullmatch(digest), "需要独立的单件授权摘要")
            authorization = upload_approval(Path(path).resolve(), digest, {
                "repository": r5_oidc.REPO, "publisher": r5_oidc.OWNER, "batchSha256": self.batch_sha,
                "manifestSha256": self.state["manifestSha256"], "kind": kind, "package": name,
                "version": row["version"], "uploadSha256": archive["sha256"],
                "workflowCommit": r5_oidc.commit_sha(workflow_commit), "tagCommit": r5_oidc.commit_sha(tag_commit),
                "draftId": draft_id, "loginRun": login_run,
            })
        gate = self.gate(name) if kind == "main" else self.symbol_gate(name)
        if gate != 0:
            return gate
        require(all(self.carried_evidence(carried)["status"] == "verified" for carried in self.carried),
                f"应先核对全部 {len(self.carried)} 个沿用包")
        if kind == "symbols":
            owners = self.observation("main", name)["owners"]
        current = self.nuget.owners(name)["owners"]
        require(owners and normalized_owners(owners) == normalized_owners(current),
                f"{name} 登记所有者与 NuGet 公开回读不符")
        row = self.manifest["packages"][name]
        archive = row["archive" if kind == "main" else "symbols"]
        source = checked_file(self.handoff, archive["path"], archive["sha256"])
        receipt = self.work / f"push-{uuid4().hex}.json"
        intent = {"time": timestamp(), "batchSha256": self.batch_sha, "package": name, "version": row["version"],
                  "kind": kind, "uploadSha256": archive["sha256"], "receipt": receipt.name, "owners": owners}
        if authorization:
            intent["authorization"] = authorization
        if oidc:
            draft_id, login_run = map(r5_oidc.github_id, oidc)
            require(batch.archives.get(source.name) == archive["sha256"]
                    and normalized_owners(owners) == {r5_oidc.OWNER},
                    "托管发行只接受本轮冻结归档和已核定的发布者")
            if batch == r5_oidc.MAPPING:
                require(self.batch_sha == r5_oidc.BATCH_SHA
                        and self.state["manifestSha256"] == r5_oidc.MANIFEST_SHA,
                        "托管发行只接受本轮冻结归档和已核定的发布者")
            head = r5_oidc.github("git/ref/heads/main")["object"]["sha"]
            if batch in r5_oidc.PINNED_WORKFLOWS:
                require(head == workflow_commit, "远端 main 已离开获批准的工作流提交")
                r5_oidc.check_gitlinks(head, batch)
            r5_oidc.require_login(login_run, head, batch)
            if not self.fixed_tag:
                tag_commit = r5_oidc.commit_sha(tag_commit)
                require(self.state.get("tagCommit", tag_commit) == tag_commit, "已登记的 tag 目标提交不同")
                tag_object = (r5_oidc.check_tag(batch, tag_commit, head=head) if batch == r5_oidc.STANDALONE_MAPPER
                              else r5_oidc.check_tag(batch, tag_commit))
                require(self.state.get("tagObject", tag_object) == tag_object, "已登记的附注 tag 对象不同")
                require(self.state.get("draftId", draft_id) == draft_id, "已登记的发行草稿不同")
                self.state.update(tagCommit=tag_commit, tagObject=tag_object, draftId=draft_id)
            else:
                r5_oidc.check_tag()
            draft = r5_oidc.draft_assets(draft_id, batch)
            asset = draft[source.name]
            if batch == r5_oidc.STANDALONE_MAPPER:
                asset_ids = {name: r5_oidc.github_id(row["id"]) for name, row in draft.items()}
                require(self.state.get("draftAssetIds", asset_ids) == asset_ids, "草稿的冻结附件 ID 已改变")
                self.state["draftAssetIds"] = asset_ids
            intent["workflow"] = {"head": head, "draftId": draft_id, "assetId": str(asset["id"]),
                                  "loginRun": login_run}
            if not self.fixed_tag:
                intent["workflow"]["tagCommit"] = tag_commit
        self.state.setdefault("uploadIntents", {}).setdefault(f"{kind}/{name}", []).append(intent)
        self.check_state()
        write_durable_json(self.path, self.state)
        print(f"{name}/{kind} 上传意向已登记，收据 {receipt}", flush=True)
        if oidc:
            ticket = receipt.stem.removeprefix("push-")
            remote = intent["workflow"]
            remote["runId"] = r5_oidc.dispatch(source.name, remote, ticket, batch)
            self.check_state()
            write_durable_json(self.path, self.state)
            run_id = remote["runId"]
            print(f"https://github.com/{r5_oidc.REPO}/actions/runs/{run_id}", flush=True)
            r5_oidc.run_attempt(run_id, r5_oidc.run_title("publish", ticket, batch), remote["head"],
                               await_identity=True, batch=batch)
            r5_oidc.authorize(remote, ticket)
            return 0
        return self.submit_archive(source, intent, receipt, lock)

    def submit_archive(self, source, intent, receipt, lock):
        kind, name = intent["kind"], intent["package"]
        command = ["dotnet", "nuget", "push", str(source), "--source", NUGET_SOURCE]
        if kind == "main":
            command.append("--no-symbols")
        try:
            # 保留子进程持有的进度锁，直到它退出。输出可能包含凭据，收据仅登记进程结果。
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       pass_fds=(lock.fileno(),))
        except OSError:
            write_durable_json(receipt, intent | {"started": False, "completedAt": timestamp()})
            raise
        with process:
            code = process.wait()
        write_durable_json(receipt, intent | {"exitCode": code, "completedAt": timestamp()})
        if code == 0:
            self.record_accepted(intent, receipt)
        else:
            print(f"{name}/{kind} 上传退出 {code}，请核对收据与服务受理状态", file=sys.stderr)
        return code if code >= 0 else 128 - code

    def record_accepted(self, intent, receipt):
        intent["result"] = {"outcome": "accepted", "evidence": receipt.name, "version": intent["version"],
                            "uploadSha256": intent["uploadSha256"], "owners": intent["owners"]}
        self.save()

    def workflow_receipt(self, kind, name):
        attempts = self.attempts(kind, name)
        require(attempts and "workflow" in attempts[-1], f"{name}/{kind} 没有可回读的托管上传意向")
        intent = attempts[-1]
        require("result" not in intent, "该次托管上传已有登记结果")
        remote = intent["workflow"]
        receipt = self.work / intent["receipt"]
        batch = self.hosted_batch
        ticket = receipt.stem.removeprefix("push-")
        if "runId" not in remote and batch in r5_oidc.PINNED_WORKFLOWS:
            remote["runId"] = r5_oidc.find_run(remote["head"], ticket, batch)
            self.check_state()
            write_durable_json(self.path, self.state)
        if "runId" not in remote:
            # 即使 GitHub 收到了触发请求，也没有可写入单次放行的运行 ID。
            result = {"started": False, "phase": "dispatch-unbound"}
        else:
            run_id = remote["runId"]
            run = r5_oidc.run_attempt(run_id, r5_oidc.run_title("publish", ticket, batch), remote["head"],
                                      batch=batch)
            require(run["status"] == "completed", "GitHub 发布运行仍未结束")
            steps = r5_oidc.job_steps(run_id)
            push = steps.get(r5_oidc.PUSH_STEP, {})
            conclusion = push.get("conclusion")
            if conclusion == "success":
                require(steps.get(r5_oidc.CHECK_STEP, {}).get("conclusion") == "success",
                        "实际上传缺少此前的 OIDC 登录成功记录")
                if batch == r5_oidc.STANDALONE_MAPPER:
                    require(all(steps.get(step, {}).get("conclusion") == "success"
                                for step in (r5_oidc.HEAD_STEP, r5_oidc.PREPARE_STEP)),
                            "实际上传缺少工作流身份或冻结实物准备成功记录")
                result = {"exitCode": 0, "phase": "push-succeeded"}
            else:
                require(conclusion == "skipped", "证据无法确定 NuGet 是否受理，请保留意向并查证")
                result = {"started": False, "phase": "push-skipped"}
            result["pushStep"] = push
            result["runConclusion"] = run.get("conclusion")
        receipt_fields = intent | result
        if self.strict_workflow_receipt and receipt.is_file():
            saved = read_json(receipt)
            require(all(saved.get(key) == value for key, value in receipt_fields.items()),
                    "既有收据和原运行读回不符")
        else:
            write_durable_json(receipt, receipt_fields | {"completedAt": timestamp()})
        print(receipt)
        if result.get("exitCode") == 0:
            intent["result"] = {"outcome": "accepted", "evidence": receipt.name, "version": intent["version"],
                                "uploadSha256": intent["uploadSha256"], "owners": intent["owners"]}
            self.save()
            return 0
        return 2

    def resolve(self, kind, name, outcome, receipt, evidence):
        attempts = self.attempts(kind, name)
        require(attempts, f"{name}/{kind} 没有待查证的上传意向")
        intent = attempts[-1]
        require(receipt == intent["receipt"] and "result" not in intent, "收据不属于当前待查证的上传")
        if not self.fixed_tag and outcome == "confirmed":
            require("runId" in intent["workflow"], "没有已绑定的托管运行可确认受理归属")
        receipt_path = self.work / receipt
        require(evidence.is_file(), "需要本次上传的脱敏证据文件")
        evidence_bytes = evidence.read_bytes()
        proof = json.loads(evidence_bytes)
        require(isinstance(proof, dict), "需要结构化的上传查证凭证")
        result = {"outcome": "confirmed", "evidence": str(evidence), "evidenceSha256": bytes_sha256(evidence_bytes),
                  "version": intent["version"], "uploadSha256": intent["uploadSha256"], "owners": intent["owners"]}
        local = {}
        if receipt_path.is_file():
            local = proof if evidence == receipt_path else read_json(receipt_path)
            require(isinstance(local, dict) and all(local.get(key) == value for key, value in intent.items()),
                    "本地收据与当前上传意向不符")
        if outcome == "not-accepted":
            require(local.get("exitCode") != 0, "已有成功上传收据，须继续公开回读")
            result["outcome"] = "retry"
            local_proof = local.get("started") is False
            allowed_sources = ("nuget.org-support",)
        else:
            local_proof = local.get("exitCode") == 0
            allowed_sources = ("nuget.org-support", "nuget.org-publisher")
        if evidence == receipt_path:
            require(local_proof, "本地收据没有证实该次操作的结果")
        else:
            require(proof.get("receipt") == receipt and proof.get("outcome") == outcome
                    and proof.get("source") in allowed_sources, "外部凭证与当前收据、来源或操作结果不符")
            if not self.fixed_tag:
                require(all(proof.get(key) == intent[key] for key in ("batchSha256", "kind", "uploadSha256", "workflow")),
                        "外部凭证与本批归档或托管运行身份不符")
            reference, reference_sha = proof.get("reference"), proof.get("referenceSha256")
            require(isinstance(reference, str) and reference.strip()
                    and isinstance(reference_sha, str) and HEX_SHA256.fullmatch(reference_sha),
                    "需要脱敏原始证据的文件路径与独立 SHA-256")
            original = (evidence.parent / reference).resolve()
            require(original not in (evidence, receipt_path) and original.is_file(), "缺少独立的脱敏原始证据文件")
            original_bytes = original.read_bytes()
            require(original_bytes.strip() and bytes_sha256(original_bytes) == reference_sha,
                    "脱敏原始证据为空或 SHA-256 不符")
            if outcome == "not-accepted":
                require(all(attempt.get("result", {}).get("referenceSha256") != reference_sha
                            for history in self.state["uploadIntents"].values() for attempt in history),
                        "该脱敏原始证据已用于较早的上传")
            result.update(source=proof["source"], reference=str(original), referenceSha256=reference_sha)
        if outcome == "confirmed" and kind == "main":
            self.confirming_main = {"package": name, "observation": result}
            try:
                verified = self.check_main(name)["status"] == "verified"
            finally:
                self.confirming_main = None
            require(verified, "公开主包的归属、签名或冻结内容尚未通过核对")
        if outcome == "confirmed" and kind == "symbols":
            main = self.check_main(name)
            require(main["status"] == "verified"
                    and normalized_owners(intent["owners"]) == normalized_owners(main["observation"]["owners"])
                    and normalized_owners(intent["owners"]) == normalized_owners(self.nuget.owners(name)["owners"]),
                    "符号包归属尚未通过核对")
            symbols = self.check_symbols(name, main)
            require(symbols and all(status == "verified" for status in symbols),
                    "公开符号的调试标识或内容尚未通过核对")
        intent["result"] = result
        self.save()

    def symbol_gate(self, name):
        main = self.check_main(name)
        observation = self.observation("symbols", name)
        symbols = {}
        ready = False
        if main["status"] == "verified":
            self.check_symbols(name, main)
            histories = self.state["packages"][name]["symbols"]
            symbols = {asset: history[-1]["status"] for asset, history in histories.items()}
            unindexed = all(history[-1].get("readback", {}).get("httpStatus") == 404 and
                            history[-1]["status"] == "pending" for history in histories.values())
            ready = bool(symbols) and unindexed and (observation is None or observation["outcome"] == "retry")
        print(json.dumps({"package": name, "main": main["status"], "symbols": symbols,
                          "symbolReceipt": observation, "ready": ready}, ensure_ascii=False))
        return 0 if ready else 2


class AppViewProgress(ReleaseProgress):
    hosted_batch = r5_oidc.APP_VIEW
    fixed_tag = False

    def load_carried_records(self):
        frozen = read_json(checked_file(self.batch_root, "manifest.json", self.batch_sha))
        self.frozen_carried = frozen["carriedPackages"]
        inspection = checked_file(self.batch_root, frozen["inspection"]["file"], frozen["inspection"]["sha256"])
        return read_json(inspection).get("signedPublicPackages", {})

    def carried_evidence(self, name):
        row = self.frozen_carried[name]
        try:
            require(row["version"] == self.carried[name]["version"], f"{name} 沿用版本不符")
            path = checked_file(self.batch_root, row["file"], row["sha256"])
            actual = r5_app_view_batch.archive_record(self.batch_root, path, name, row["version"])
            require(actual["members"] == row["members"]
                    and actual["members"].get(SIGNATURE) == row["signatureMemberSha256"],
                    f"{name} 归档成员或仓库签名成员不符")
            proof = self.carried_records.get(path.name)
            require(proof and proof.get("repository") == NUGET_SOURCE
                    and all(proof.get(field) == value for field, value in row["signature"].items()
                            if field != "memberSha256")
                    and HEX_SHA256.fullmatch(proof.get("logSha256", "")),
                    f"{name} 缺少匹配的 nuget.org 仓库验签及成员证据")
            return {"status": "verified", "version": row["version"], "uploadSha256": row["uploadSha256"],
                    "downloadSha256": row["sha256"], "reason": f"{row['evidenceTag']} 签后归档和原验签记录匹配"}
        except READBACK_ERRORS as error:
            return {"version": row["version"], "status": "failed", "reason": str(error)}

    def expected_owners(self, observation):
        if observation and observation["outcome"] in ("accepted", "confirmed"):
            return super().expected_owners(observation)
        return set()

    def check_state(self):
        super().check_state()
        require(self.state.get("schemaVersion") == 1
                and (not self.path.exists() or self.state.get("batchSha256") == self.batch_sha),
                "单包发行进度的格式或冻结批次不符")
        require(not (self.state["external"].keys() & {f"{kind}/{name}" for kind in ("main", "symbols")
                                                    for name in self.manifest["packages"]}),
                "本批主包及符号须有单件上传意向")
        run_ids = set()
        for key, attempts in self.state.get("uploadIntents", {}).items():
            kind, name = key.split("/")
            require(kind in ("main", "symbols") and name in self.manifest["packages"] and attempts,
                    "无效的单件上传进度")
            row = self.manifest["packages"][name]
            for index, intent in enumerate(attempts):
                result = intent.get("result")
                remote = intent["workflow"]
                require(intent["batchSha256"] == self.batch_sha and intent["package"] == name
                        and intent["kind"] == kind and intent["version"] == row["version"]
                        and intent["uploadSha256"] == row["archive" if kind == "main" else "symbols"]["sha256"]
                        and re.fullmatch(r"push-[a-f0-9]{32}\.json", intent["receipt"])
                        and normalized_owners(intent["owners"]) == {r5_oidc.OWNER}
                        and remote["tagCommit"] == self.state["tagCommit"]
                        and remote["draftId"] == self.state["draftId"],
                        "既有意向与当前冻结归档、草稿或发布身份不同")
                r5_oidc.commit_sha(remote["head"])
                r5_oidc.commit_sha(remote["tagCommit"])
                r5_oidc.commit_sha(self.state["tagObject"])
                for field in ("draftId", "assetId", "loginRun"):
                    r5_oidc.github_id(remote[field])
                if "runId" in remote:
                    run_id = r5_oidc.github_id(remote["runId"])
                    require(run_id != remote["loginRun"] and run_id not in run_ids, "托管运行已被其他意向使用")
                    run_ids.add(run_id)
                if result is not None:
                    require(result["outcome"] in ("accepted", "confirmed", "retry")
                            and (result["outcome"] == "retry" or "runId" in remote)
                            and all(result[field] == intent[field] for field in ("version", "uploadSha256", "owners"))
                            and result["evidence"], "上传结果与已登记意向不符")
                if self.hosted_batch in r5_oidc.PINNED_WORKFLOWS:
                    proof = intent["authorization"]
                    require(HEX_SHA256.fullmatch(proof["sha256"]) and proof["approvedBy"] and proof["reference"],
                            "托管意向缺少单件授权登记")
                require(index == len(attempts) - 1 or (result and result["outcome"] == "retry"),
                        "较早的上传意向尚无明确未受理凭证")


class StandaloneMapperProgress(AppViewProgress):
    hosted_batch = r5_oidc.STANDALONE_MAPPER
    strict_workflow_receipt = True

    def load_carried_records(self):
        return {}

    def check_state(self):
        super().check_state()
        for key, attempts in self.state.get("uploadIntents", {}).items():
            kind, name = key.split("/")
            row = self.manifest["packages"][name]["archive" if kind == "main" else "symbols"]
            assets = self.state["draftAssetIds"]
            require(assets.keys() == self.hosted_batch.archives.keys()
                    and len({r5_oidc.github_id(asset) for asset in assets.values()}) == len(assets)
                    and all(intent["workflow"]["assetId"] == assets[Path(row["path"]).name] for intent in attempts),
                    "已登记的单件意向与草稿附件身份不同")


class WebhookProgress(AppViewProgress):
    hosted_batch = r5_oidc.WEBHOOK
    strict_workflow_receipt = True

    def load_carried_records(self):
        self.carried_checks = {}
        return read_json(checked_file(self.batch_root, "manifest.json", self.batch_sha))["packages"]

    def carried_evidence(self, name):
        if name in self.carried_checks:
            return self.carried_checks[name]
        row = self.carried[name]
        version = row["version"]
        proof = row["publicEvidence"]
        directory = self.work / "carried-downloads" / name
        result = {"version": version}
        try:
            checked_file(self.batch_root, row["archive"]["path"], proof["downloadSha256"])
            readback, data = self.nuget.get(proof["downloadUrl"])
            require(readback["httpStatus"] == 200, f"{name} 沿用包下载未返回 HTTP 200")
            require(bytes_sha256(data) == proof["downloadSha256"], f"{name} 沿用包签后归档摘要不同")
            directory.mkdir(parents=True, exist_ok=True)
            archive = directory / f"{name}.{version}.nupkg"
            archive.write_bytes(data)
            signed = self.dotnet.signature(archive, self.nuget.certificates(self.work), directory)
            original = self.carried_records[name]["main"]["signature"]
            require(signed["repository"] == NUGET_SOURCE
                    and signed["certificateSha256"] == original["certificateSha256"]
                    and normalized_owners(signed["owners"]) == normalized_owners(original["owners"]),
                    f"{name} 沿用仓库签名身份不同")
            result.update(status="verified", reason="匿名签后下载及整件摘要一致", readback=readback, signature=signed,
                          uploadSha256=proof["uploadSha256"], downloadSha256=proof["downloadSha256"])
        except READBACK_ERRORS as error:
            result.update(status="failed", reason=str(error))
        self.carried_checks[name] = result
        return result

    def gate(self, name):
        blocked = {}
        checked = {}
        for tfm, edges in self.manifest["packages"][name]["targetDependencies"].items():
            for dependency, edge in edges.items():
                if dependency not in checked:
                    checked[dependency] = self.check_main(dependency)
                result = checked[dependency]
                if result["status"] != "verified" or result["version"] != edge["batchVersion"]:
                    blocked.setdefault(tfm, {})[dependency] = {
                        **edge, "actualVersion": result["version"], "status": result["status"],
                    }
        own = self.check_main(name)["status"]
        observation = self.observation("main", name)
        ready = own == "notVisible" and (observation is None or observation["outcome"] == "retry") and not blocked
        print(json.dumps({"package": name, "main": own, "blockedByTarget": blocked, "ready": ready}, ensure_ascii=False))
        return 0 if ready else 2

    def check_symbols(self, name, main):
        row = self.manifest["packages"][name]
        if row["symbols"] or main["status"] != "verified":
            return super().check_symbols(name, main)
        public = self.work / main["evidence"] / f"{name}.{row['version']}.nupkg"
        histories = self.state["packages"][name].setdefault("symbols", {})
        statuses = []
        with ZipFile(public) as archive:
            for tfm, asset in row["targets"].items():
                dll = asset["dll"]
                proof = asset["pdb"]
                checked_file(self.batch_root, proof["file"], proof["sha256"])
                statuses.append(self.check_symbol(name, row["version"], tfm, dll, histories.setdefault(dll, []),
                                                  main, proof["sha256"], archive, None,
                                                  expected_pdb=proof["sha256"], expected_debug=asset["debug"]))
        return statuses

    def symbol_upload_status(self, name):
        return super().symbol_upload_status(name) if self.manifest["packages"][name]["symbols"] else "verified"

    def symbol_gate(self, name):
        require(self.manifest["packages"][name]["symbols"], f"{name} 沿用已公开的派生符号")
        return super().symbol_gate(name)


def main():
    if sys.argv[1:2] == ["webhook-rehearsal"]:
        from r5_webhook_rehearsal import main as rehearse

        return rehearse(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--app-view", action="store_true", help="应用视图保护单包发行")
    modes.add_argument("--webhook", action="store_true", help="Webhook 正式发行")
    modes.add_argument("--standalone-mapper", action="store_true", help="独立 AutoMapper 正式发行")
    parser.add_argument("--batch-root", type=Path, required=True)
    parser.add_argument("--batch-sha256", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--work", type=Path)
    parser.add_argument("--timeout", type=int, default=20)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("manifest", help="生成 R5 发行清单")
    commands.add_parser("queue", help="列出本次可上传件和只读核验包")
    verify = commands.add_parser("verify", help="匿名回读并验证包与符号")
    verify.add_argument("--package", action="append")
    verify.add_argument("--main-only", action="store_true")
    gate = commands.add_parser("gate", help="检查直接依赖和上传条件")
    gate.add_argument("--package", required=True)
    gate.add_argument("--symbols", action="store_true")
    record = commands.add_parser("record", help="登记已发生的外部操作凭证")
    record.add_argument("--kind", choices=("tag", "main", "symbols", "release"), required=True)
    record.add_argument("--package")
    record.add_argument("--outcome", choices=("accepted", "timeout", "duplicate", "confirmed", "failed", "retry"),
                        required=True)
    record.add_argument("--evidence", required=True)
    record.add_argument("--owner", action="append")
    record.add_argument("--upload-sha256")
    upload = commands.add_parser("upload", help="登记上传意向并提交一个 R5 冻结归档")
    upload.add_argument("--kind", choices=("main", "symbols"), required=True)
    upload.add_argument("--package", required=True)
    upload.add_argument("--owner", action="append")
    upload.add_argument("--oidc", nargs=2, metavar=("DRAFT_ID", "LOGIN_RUN_ID"),
                        help="用草稿附件和同提交的成功登录运行发起 GitHub 托管上传")
    upload.add_argument("--tag-commit", help="已批准的附注 tag 目标")
    upload.add_argument("--workflow-commit", help="已批准的 main 工作流提交")
    upload.add_argument("--approval", nargs=2, metavar=("FILE", "SHA256"), help="获准提交本件的记录及独立摘要")
    login = commands.add_parser("login-receipt", help="回读托管发行的仅登录运行")
    login.add_argument("--login-run", required=True)
    login.add_argument("--workflow-commit", help="已批准的 main 工作流提交")
    draft = commands.add_parser("check-draft", help="只读核对托管发行的发布草稿")
    draft.add_argument("--tag-commit", required=True)
    draft.add_argument("--draft-id", required=True)
    draft.add_argument("--workflow-commit", help="独立 AutoMapper 已批准的 main 工作流提交")
    receipt = commands.add_parser("workflow-receipt", help="回读唯一托管运行并登记收据")
    receipt.add_argument("--kind", choices=("main", "symbols"), required=True)
    receipt.add_argument("--package", required=True)
    resolve = commands.add_parser("resolve", help="凭收据及证据核对待查证的 R5 上传")
    resolve.add_argument("--kind", choices=("main", "symbols"), required=True)
    resolve.add_argument("--package", required=True)
    resolve.add_argument("--receipt", required=True, help="上传意向中的收据文件名")
    resolve.add_argument("--outcome", choices=("confirmed", "not-accepted"), required=True)
    resolve.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    hosted = args.app_view or args.webhook or args.standalone_mapper
    pinned = args.webhook or args.standalone_mapper
    try:
        root, path = args.batch_root.resolve(), args.manifest.resolve()
        require(not path.is_relative_to(root), "发行清单须位于冻结批次之外")
        if args.command == "manifest":
            build_manifest = (webhook_manifest if args.webhook else standalone_mapper_manifest if args.standalone_mapper
                              else app_view_manifest if args.app_view else release_manifest)
            manifest, _ = build_manifest(root, args.batch_sha256)
            data = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
            if path.exists():
                require(path.read_text(encoding="utf-8") == data, "发行清单已存在且内容不同")
            else:
                with path.open("x", encoding="utf-8") as output:
                    output.write(data)
            print(f"{path} SHA-256 {sha256(path)}")
            return 0
        require(args.manifest_sha256, "需要 --manifest-sha256")
        manifest, _, handoff = load_release(root, args.batch_sha256, path, args.manifest_sha256,
                                            verify_carried=False, app_view=args.app_view, webhook=args.webhook,
                                            standalone_mapper=args.standalone_mapper)
        if args.command in ("login-receipt", "check-draft"):
            require(hosted, f"{args.command} 需要选择托管发行批次")
            batch = (r5_oidc.WEBHOOK if args.webhook else r5_oidc.STANDALONE_MAPPER if args.standalone_mapper
                     else r5_oidc.APP_VIEW)
            result = {"repository": r5_oidc.REPO, "workflow": batch.workflow, "batchSha256": args.batch_sha256,
                      "manifestSha256": args.manifest_sha256, "productionGitlinks": r5_oidc.HOSTED_GITLINKS[batch.workflow],
                      "observedAt": timestamp()}
            if args.command == "login-receipt":
                head = r5_oidc.github("git/ref/heads/main")["object"]["sha"]
                if pinned:
                    require(head == r5_oidc.commit_sha(args.workflow_commit), "远端 main 已离开获批准的工作流提交")
                r5_oidc.check_gitlinks(head, batch)
                r5_oidc.require_login(args.login_run, head, batch)
                result.update(workflowCommit=head, loginRun=r5_oidc.github_id(args.login_run), environment="nuget-r5",
                              publisher=r5_oidc.OWNER, oidc="success", upload="skipped")
            else:
                if args.standalone_mapper:
                    head = r5_oidc.check_main_head(args.workflow_commit, batch)
                    tag_object = r5_oidc.check_tag(batch, args.tag_commit, head=head)
                    result["workflowCommit"] = head
                else:
                    tag_object = r5_oidc.check_tag(batch, args.tag_commit)
                assets = r5_oidc.draft_assets(args.draft_id, batch)
                asset_details = {name: {key: row[key] for key in ("id", "state", "digest")}
                                 for name, row in assets.items()}
                if pinned:
                    from tempfile import TemporaryDirectory

                    with TemporaryDirectory(prefix="r5-draft-") as temp:
                        for name, row in assets.items():
                            local = r5_oidc.download_asset(Path(temp), name, row, batch)
                            asset_details[name].update(length=row["size"], downloadSha256=sha256(local))
                result.update(tag=batch.tag, tagCommit=args.tag_commit, tagObject=tag_object,
                              draftId=r5_oidc.github_id(args.draft_id),
                              assets=asset_details)
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0
        if args.command == "upload":
            require(bool(args.tag_commit) == hosted and (not hosted or args.oidc),
                    "托管上传须提供 --oidc 与已核定的 --tag-commit")
            require(bool(args.workflow_commit) == pinned and bool(args.approval) == pinned,
                    "本批上传需要有效的工作流提交和单件授权参数")
        if args.command == "record":
            require(not hosted or args.kind in ("tag", "release"),
                    "托管主包及符号须通过单件意向查证及登记")
        if args.command == "queue":
            archives = {name: {key: row[key] for key in ("version", "archive", "symbols", "targets")}
                        for name, row in manifest["packages"].items()}
            queue = {"uploadOrder": manifest["publishOrder"], "archives": archives,
                     "carried": list(manifest.get("carried", {}))}
            if args.standalone_mapper:
                queue["archiveUploadOrder"] = [Path(row[key]["path"]).name
                                               for row in archives.values() for key in ("archive", "symbols")]
            print(json.dumps(queue, indent=2, ensure_ascii=False))
            return 0
        require(args.work and 1 <= args.timeout <= 60, "需要 --work，超时须为 1 至 60 秒")
        if args.command == "verify":
            names = args.package or [*manifest["publishOrder"], *manifest.get("carried", {})]
        else:
            names = [args.package] if args.package else []
        allowed = manifest["packages"].keys()
        if args.command == "verify":
            allowed = allowed | manifest.get("carried", {}).keys()
        require(set(names) <= allowed, "命令所选包超出适用清单")
        work = args.work.resolve()
        require(not work.is_relative_to(handoff), "核验目录须位于冻结交接目录之外")
        work.mkdir(parents=True, exist_ok=True)
        with (work / "progress.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            progress_type = (WebhookProgress if args.webhook else StandaloneMapperProgress if args.standalone_mapper
                             else AppViewProgress if args.app_view else ReleaseProgress)
            progress = progress_type(manifest, args.manifest_sha256, root, args.batch_sha256,
                                     handoff, work, NuGet(args.timeout), Dotnet(work))
            if args.command == "record":
                progress.record(args.kind, args.package, args.outcome, args.evidence, args.owner, args.upload_sha256)
                return 0
            if args.command == "gate":
                return progress.symbol_gate(args.package) if args.symbols else progress.gate(args.package)
            if args.command == "upload":
                return progress.upload(args.kind, args.package, args.owner, lock, oidc=args.oidc,
                                       tag_commit=args.tag_commit, workflow_commit=args.workflow_commit,
                                       approval=args.approval)
            if args.command == "workflow-receipt":
                return progress.workflow_receipt(args.kind, args.package)
            if args.command == "resolve":
                progress.resolve(args.kind, args.package, args.outcome, args.receipt, args.evidence.resolve())
                return 0
            return progress.verify(names, args.main_only)
    except READBACK_ERRORS as error:
        print(f"公开发行核验失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
