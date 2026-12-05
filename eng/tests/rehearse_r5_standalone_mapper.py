#!/usr/bin/env python3
"""用冻结预发行实物，离线演练独立 AutoMapper 的托管发行。"""

import argparse
from copy import deepcopy
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import r5_oidc
from r2_packages import nuspec_metadata, package_archive, write_json
from r3_leaf_packages import bytes_sha256, checked_file
from r4_public_release import SIGNATURE, timestamp
from r5_public_release import AppViewProgress, write_durable_json
from r5_webhook_rehearsal import LocalGallery
from verify import ROOT, VerificationError, read_json, require, sha256


PACKAGE = "Du.AutoMapper"
INPUTS = Path(__file__).with_name("r5_standalone_mapper_rehearsal.json")
MOCK_SIGNATURE = b"R5 standalone mapper rehearsal: simulated repository signature"


def frozen_input(root, input_sha):
    batch = read_json(checked_file(INPUTS.parent, INPUTS.name, input_sha))
    require(batch["schema"] == "du.r5.standalone-mapper-rehearsal/1", "需要本地演练批次")
    candidate = read_json(checked_file(root, "candidate-manifest.json", batch["candidateManifestSha256"]))
    version = batch["version"]
    require(candidate["schema"] == "du.r5.local-engine-candidate/1"
            and candidate["packageId"] == batch["packageId"] == PACKAGE
            and candidate["version"] == version and "-local." in version, "需要本地区分版实物")
    source = batch["candidateSource"]
    require(source == {"engineBaseCommit": candidate["source"]["baseCommit"],
                       "enginePatchSha256": candidate["source"]["patch"]["sha256"],
                       "coordinationBaseCommit": candidate["source"]["mainBase"]}, "候选来源与演练批次不符")
    checked_file(root, candidate["source"]["patch"]["path"], source["enginePatchSha256"])
    release = batch["simulatedRelease"]
    head, engine = map(r5_oidc.commit_sha, (source["coordinationBaseCommit"], source["engineBaseCommit"]))
    require(release["workflowCommit"] == release["tagCommit"] == head
            and release["productionGitlinks"] == {"AutoMapper": engine}, "模拟主子仓目标与冻结基点不符")
    actual = subprocess.check_output(["git", "ls-tree", head, "AutoMapper"], cwd=ROOT, text=True).strip()
    require(actual == f"160000 commit {engine}\tAutoMapper", "真实基点的 AutoMapper gitlink 不符")
    require(release["repository"] == r5_oidc.REPO and release["branch"] == "main"
            and release["environment"] == "nuget-r5" and release["workflow"] != r5_oidc.WORKFLOW
            and release["tag"].endswith("-local-rehearsal"), "演练用途、工作流、分支或环境不符")
    r5_oidc.commit_sha(release["tagObject"])
    ids = [r5_oidc.github_id(value) for value in (release["draftId"], release["loginRun"],
                                                *release["assetIds"].values())]
    require(len(ids) == len(set(ids)) == 4 and release["assetIds"].keys() == {"main", "symbols"},
            "需要固定的两件草稿附件和各自的模拟身份")
    require(batch["archives"].keys() == {"main", "symbols"}, "演练只接受两件")
    archives = {}
    for kind, key, ext, asset, payload in (
        ("main", "mainPackage", "nupkg", "asset", "dll"),
        ("symbols", "symbolPackage", "snupkg", "symbolAsset", "pdb"),
    ):
        record, expected = candidate[key], batch["archives"][kind]
        path = checked_file(root, record["path"], expected["sha256"])
        require(expected == {"name": f"{PACKAGE}.{version}.{ext}", "sha256": record["sha256"],
                             "size": record["size"]} and path.name == expected["name"]
                and path.stat().st_size == expected["size"], "归档名、字节数或摘要与冻结实物不符")
        with ZipFile(path) as archive:
            member = candidate[asset]
            package_archive(archive, {member})
            meta = nuspec_metadata(archive)
            require(SIGNATURE not in archive.namelist() and meta.findtext("id") == PACKAGE
                    and meta.findtext("version") == version, "包身份或签名状态不符")
            require(not any(dep.get("id", "").casefold().startswith("du.") for dep in meta.findall(".//dependency")),
                    "独立引擎归档含需另行核验的内部依赖")
            require(bytes_sha256(archive.read(member)) == candidate[payload]["sha256"], "归档 DLL/PDB 摘要不符")
        archives[kind] = record
    debug_ref = candidate["portablePdbBinding"]
    debug = read_json(checked_file(root, debug_ref["path"], debug_ref["sha256"]))
    target, pdb = candidate["targetFramework"], candidate["symbolAsset"]
    manifest = {
        "schemaVersion": 2, "batchKind": "standalone-mapper-local-rehearsal", "batchSha256": input_sha,
        "candidateManifestSha256": batch["candidateManifestSha256"], "candidateSource": source,
        "release": release, "publishOrder": [PACKAGE],
        "packages": {PACKAGE: {"version": version, "directInternalDependencies": {}, "targets": {target: {}},
                               "archive": archives["main"], "symbols": archives["symbols"]}},
        "symbolDisposition": {PACKAGE: {"upload": archives["symbols"],
                                        "targets": {target: {"pdb": pdb, "debug": debug}}}},
    }
    return batch, manifest, candidate, debug


class Gallery(LocalGallery):
    owner = r5_oidc.OWNER
    signature = MOCK_SIGNATURE

    def receive(self, source, intent, fault):
        with (self.directory / "receive-attempts.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"kind": intent["kind"], "runId": intent["workflow"]["runId"],
                                     "sha256": sha256(source), "at": timestamp()}) + "\n")
        return super().receive(source, intent, fault)


class Inspector:
    def __init__(self, candidate, debug):
        self.candidate = candidate
        self.debug = debug

    def signature(self, package, fingerprints, directory):
        with ZipFile(package) as signed:
            require(signed.read(SIGNATURE) == MOCK_SIGNATURE, "缺少模拟仓库签名")
        log = directory / "signature.log"
        log.write_bytes(MOCK_SIGNATURE + b"\n")
        return {"owners": [Gallery.owner], "logSha256": sha256(log), "source": "local simulation"}

    def symbol(self, directory, dll, pdb=None):
        require(sha256(dll) == self.candidate["dll"]["sha256"], "模拟索引的 DLL 与冻结实物不同")
        if pdb is not None:
            require(sha256(pdb) == self.candidate["pdb"]["sha256"], "模拟索引的 PDB 与冻结实物不同")
        return self.debug


class StandaloneProgress(AppViewProgress):
    strict_workflow_receipt = True

    def __init__(self, manifest, queue, root, work, gallery, inspector, batch):
        self.hosted_batch = batch
        super().__init__(manifest, sha256(queue), root, manifest["batchSha256"], root, work, gallery, inspector)

    def load_carried_records(self):
        return {}

    def check_state(self):
        super().check_state()
        release = self.manifest["release"]
        for key, attempts in self.state.get("uploadIntents", {}).items():
            kind = key.split("/")[0]
            for intent in attempts:
                workflow = intent["workflow"]
                require((workflow["head"], workflow["tagCommit"], workflow["draftId"], workflow["assetId"],
                         workflow["loginRun"], self.state["tagObject"]) ==
                        (release["workflowCommit"], release["tagCommit"], release["draftId"],
                         release["assetIds"][kind], release["loginRun"], release["tagObject"]),
                        "演练续查的工作流或附件身份已改变")

    def submit_archive(self, source, intent, receipt, lock):
        raise VerificationError("本地演练禁止调用本机上传命令")


class Actions:
    """只接受本地测试 API。派发、放行和受理分别留有持久记录。"""

    def __init__(self, root, work, inputs, batch, gallery, observed, fault):
        self.root, self.work, self.batch, self.gallery, self.fault = root, work, batch, gallery, fault
        self.release = inputs["simulatedRelease"]
        self.observed = observed
        self.artifacts = {row["name"]: (kind, row) for kind, row in inputs["archives"].items()}
        self.runs_path = work / "simulated-runs.json"
        self.runs = read_json(self.runs_path) if self.runs_path.exists() else {}
        self.assets = [{"name": name, "id": self.release["assetIds"][kind], "size": row["size"],
                        "state": "uploaded", "digest": f"sha256:{row['sha256']}"}
                       for name, (kind, row) in self.artifacts.items()]

    def intent(self, archive, ticket):
        kind, _ = self.artifacts[archive]
        entry = read_json(self.work / "progress.json")["uploadIntents"][f"{kind}/{PACKAGE}"][-1]
        require(entry["receipt"] == f"push-{ticket}.json", "模拟运行中找不到原持久化意向")
        return entry

    def save(self):
        write_durable_json(self.runs_path, self.runs)

    def do_dispatch(self, data):
        inputs = data["inputs"]
        intent = self.intent(inputs["archive"], inputs["intent"])
        require(data["ref"] == self.release["branch"] and inputs["mode"] == "publish"
                and "runId" not in intent["workflow"], "须持久化且只绑定一个运行")
        for key, field in (("draft_id", "draftId"), ("asset_id", "assetId"), ("login_run", "loginRun"),
                           ("tag_commit", "tagCommit")):
            require(inputs[key] == intent["workflow"][field], "派发输入与已保存的意向不符")
        run_id = str(int(self.release["loginRun"]) + len(self.runs) + 1)
        self.runs[run_id] = {"inputs": inputs, "status": "in_progress"}
        self.save()
        return {"workflow_run_id": run_id}

    def authorize(self, asset_id, label):
        _, run_id, ticket, login = label.split(":")
        run = self.runs[run_id]
        inputs = run["inputs"]
        intent = self.intent(inputs["archive"], ticket)
        require(intent["workflow"]["runId"] == run_id and inputs["asset_id"] == asset_id
                and login == inputs["login_run"] and run["status"] == "in_progress", "放行不属于原首次运行")
        run["label"] = label
        self.save()
        if not self.fault:
            stage = self.work / f"runner-{run_id}"
            stage.mkdir()
            env = {
                "GITHUB_REPOSITORY": self.release["repository"], "GITHUB_REF": f"refs/heads/{self.release['branch']}",
                "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_RUN_ID": run_id,
                "GITHUB_SHA": self.release["workflowCommit"], "RUNNER_TEMP": str(stage),
                "R5_ARCHIVE": inputs["archive"], "R5_INTENT": ticket, "R5_LOGIN_RUN": login,
                "R5_ASSET_ID": asset_id, "R5_DRAFT_ID": inputs["draft_id"], "R5_TAG_COMMIT": inputs["tag_commit"],
            }
            try:
                with patch.dict(os.environ, env):
                    r5_oidc.prepare_runner(self.batch)
                received = stage / "r5-publish" / inputs["archive"]
                self.gallery.receive(received, intent, None)
            except VerificationError:
                run.update(status="completed", conclusion="failure", push="skipped")
                self.save()
                raise
        run.update(status="completed", conclusion="failure" if self.fault else "success", push=self.fault or "success")
        self.save()
        return {"id": asset_id, "label": label}

    def github(self, endpoint, *, data=None, method="GET", download=None, **options):
        with (self.work / "simulated-actions.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"at": timestamp(), "method": method, "endpoint": endpoint, "data": data}) + "\n")
        release, observed = self.release, self.observed
        head, tag = release["workflowCommit"], release["tag"]
        if endpoint == "git/ref/heads/main":
            return {"object": {"sha": observed.get("head", head)}}
        if endpoint == f"git/ref/tags/{tag}":
            return {"object": {"type": "tag", "sha": release["tagObject"]}}
        if endpoint == f"git/tags/{release['tagObject']}":
            return {"tag": tag, "object": {"type": "commit", "sha": observed.get("tagCommit", release["tagCommit"])}}
        if endpoint == f"git/commits/{head}":
            return {"sha": head, "tree": {"sha": "d" * 40}}
        if endpoint == "git/trees/" + "d" * 40:
            return {"sha": "d" * 40, "truncated": False, "tree": [
                {"mode": "160000", "type": "commit", "path": name, "sha": commit}
                for name, commit in observed.get("productionGitlinks", release["productionGitlinks"]).items()]}
        if endpoint == f"releases/{release['draftId']}":
            assets = deepcopy(observed.get("assets", self.assets))
            for asset in assets:
                labels = [row["label"] for row in self.runs.values()
                          if "label" in row and row["inputs"]["asset_id"] == str(asset["id"])]
                if labels:
                    asset["label"] = labels[-1]
            return {"id": release["draftId"], "draft": observed.get("draft", True),
                    "tag_name": observed.get("draftTag", tag), "assets": assets}
        if endpoint == f"actions/workflows/{self.batch.workflow}/dispatches" and method == "POST":
            return self.do_dispatch(data)
        if endpoint.startswith("releases/assets/"):
            asset_id = endpoint.split("/")[-1]
            if method == "PATCH":
                return self.authorize(asset_id, data["label"])
            if download:
                row = next(asset for asset in self.assets if str(asset["id"]) == asset_id)
                kind, _ = self.artifacts[row["name"]]
                path = self.root / self.gallery.manifest["packages"][PACKAGE][
                    "archive" if kind == "main" else "symbols"]["path"]
                download.write_bytes(observed.get("download", path.read_bytes()))
                return None
        if endpoint.startswith("actions/runs/"):
            run_id = endpoint.split("/")[2]
            login = run_id == release["loginRun"]
            run = {"status": "completed", "conclusion": "success", "push": "skipped"} if login else self.runs[run_id]
            require(observed.get("environment", release["environment"]) == release["environment"],
                    "仅登录或发布运行的环境不符")
            if endpoint.endswith("/jobs"):
                return {"jobs": [{"name": r5_oidc.JOB, "status": run["status"], "steps": [
                    {"name": r5_oidc.HEAD_STEP, "conclusion": "success"},
                    {"name": r5_oidc.CHECK_STEP, "conclusion": "success"},
                    {"name": r5_oidc.PUSH_STEP, "conclusion": run["push"]}]}]}
            return {"id": run_id, "run_attempt": observed.get("attempt", 1), "event": "workflow_dispatch",
                    "head_branch": observed.get("branch", release["branch"]),
                    "head_sha": observed.get("runHead", head), "repository": {"full_name": release["repository"]},
                    "head_repository": {"full_name": release["repository"]},
                    "path": observed.get("workflowPath", f".github/workflows/{self.batch.workflow}"),
                    "display_title": r5_oidc.run_title("login-only" if login else "publish",
                                                       "" if login else run["inputs"]["intent"], self.batch),
                    "status": run["status"], "conclusion": run.get("conclusion")}
        raise AssertionError(f"模拟 GitHub 不支持 {method} {endpoint}")


class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.work = self.output / self._testMethodName
        self.work.mkdir()
        self.release = self.inputs["simulatedRelease"]
        self.batch = r5_oidc.Batch(self.release["workflow"], self.release["workflowTitle"], self.release["tag"],
                                   {row["name"]: row["sha256"] for row in self.inputs["archives"].values()})

    def operate(self, action, kind="main", *, observed=None, fault=None, mode=None):
        gallery = Gallery(self.work, self.manifest)
        inspector = Inspector(self.candidate, self.debug)
        actions = Actions(self.root, self.work, self.inputs, self.batch, gallery, observed or {}, fault)
        print(f"{self._testMethodName} {action} {kind} {mode or fault or ''}", flush=True)
        with (
            (self.work / "progress.lock").open("a") as lock,
            patch.object(r5_oidc, "github", actions.github),
            patch.dict(r5_oidc.HOSTED_GITLINKS, {self.batch.workflow: self.release["productionGitlinks"]}),
            patch.object(r5_oidc.time, "sleep", lambda _: None),
        ):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            progress = StandaloneProgress(self.manifest, self.queue, self.root, self.work, gallery, inspector, self.batch)
            if action == "submit":
                return progress._upload(kind, PACKAGE, [gallery.owner], lock,
                                        oidc=(self.release["draftId"], self.release["loginRun"]),
                                        tag_commit=self.release["tagCommit"])
            if action == "receipt":
                return progress.workflow_receipt(kind, PACKAGE)
            if action == "index":
                gallery.index(kind, PACKAGE, mode)
                return 0
            if action == "resolve-skipped":
                receipt = progress.attempts(kind, PACKAGE)[-1]["receipt"]
                progress.resolve(kind, PACKAGE, "not-accepted", receipt, self.work / receipt)
                return 0
            self.assertEqual("verify", action)
            return progress.verify([PACKAGE], main_only=kind == "main")

    def transfers(self):
        return [row["intent"]["kind"] for row in Gallery(self.work, self.manifest).records]

    def check_transfers(self, expected):
        actual = self.transfers()
        self.assertEqual(expected, actual)
        counts = {kind: actual.count(kind) for kind in ("main", "symbols")}
        attempts_path = self.work / "gallery" / "receive-attempts.jsonl"
        attempts = [json.loads(line)["kind"] for line in attempts_path.read_text().splitlines()] if attempts_path.exists() else []
        self.assertEqual(expected, attempts)
        runs_path = self.work / "simulated-runs.json"
        runs = read_json(runs_path) if runs_path.exists() else {}
        write_json(self.work / "counts.json", {"simulatedRuns": len(runs), "received": counts,
                                               "receiveAttempts": len(attempts),
                                               "duplicateUploads": sum(max(0, attempts.count(kind) - 1) for kind in counts)})

    def last_intent(self, kind):
        return read_json(self.work / "progress.json")["uploadIntents"][f"{kind}/{PACKAGE}"][-1]

    def test_normal_order_and_repeat_readback(self):
        self.assertEqual(2, self.operate("submit", "symbols"))
        self.check_transfers([])
        self.assertEqual(0, self.operate("submit"))
        self.assertEqual(0, self.operate("receipt"))
        self.assertEqual(0, self.operate("index", mode="matching"))
        self.assertEqual(0, self.operate("verify"))
        self.assertEqual(0, self.operate("submit", "symbols"))
        self.assertEqual(0, self.operate("receipt", "symbols"))
        self.assertEqual(0, self.operate("index", "symbols", mode="matching"))
        self.assertEqual(0, self.operate("verify", "symbols"))
        self.assertEqual(2, self.operate("submit"))
        self.assertEqual(2, self.operate("submit", "symbols"))
        self.check_transfers(["main", "symbols"])
        observations = read_json(self.work / "progress.json")["packages"][PACKAGE]
        main, = [entry for entry in observations["main"] if entry["status"] == "verified"]
        symbol, = [entry for entry in observations["symbols"][self.candidate["asset"]] if entry["status"] == "verified"]
        self.assertEqual(self.inputs["archives"]["main"]["sha256"], main["uploadSha256"])
        self.assertNotEqual(main["uploadSha256"], main["downloadSha256"])
        self.assertEqual(main["downloadSha256"], symbol["mainSha256"])
        self.assertEqual(self.candidate["pdb"]["sha256"], symbol["downloadSha256"])
        self.assertEqual(self.debug, symbol["debug"])

    def test_accepted_without_local_receipts_and_delayed_indexes(self):
        for kind in ("main", "symbols"):
            with self.subTest(kind=kind):
                self.assertEqual(0, self.operate("submit", kind))
                intent = self.last_intent(kind)
                self.assertNotIn("result", intent)
                self.assertFalse((self.work / intent["receipt"]).exists())
                self.assertEqual(2, self.operate("verify", kind))
                self.assertEqual(2, self.operate("submit", kind))
                if kind == "main":
                    self.assertEqual(2, self.operate("submit", "symbols"))
                self.assertEqual(0, self.operate("receipt", kind))
                self.assertEqual("accepted", self.last_intent(kind)["result"]["outcome"])
                self.assertEqual(2, self.operate("verify", kind))
                self.assertEqual(2, self.operate("submit", kind))
                self.assertEqual(0, self.operate("index", kind, mode="matching"))
                self.assertEqual(0, self.operate("verify", kind))
                self.assertEqual(2, self.operate("submit", kind))
                self.assertEqual(intent["workflow"]["runId"], self.last_intent(kind)["workflow"]["runId"])
        self.check_transfers(["main", "symbols"])
        self.assertEqual(2, read_json(self.work / "counts.json")["simulatedRuns"])

    def test_skipped_push_requires_receipt_and_resolution_before_retry(self):
        self.assertEqual(0, self.operate("submit", fault="skipped"))
        self.assertEqual(2, self.operate("submit"))
        self.assertEqual(2, self.operate("receipt"))
        intent = self.last_intent("main")
        receipt = read_json(self.work / intent["receipt"])
        self.assertEqual("push-skipped", receipt["phase"])
        self.assertFalse(receipt["started"])
        self.assertEqual(2, self.operate("submit"))
        self.check_transfers([])
        self.assertEqual(0, self.operate("resolve-skipped"))
        self.assertEqual(0, self.operate("submit"))
        self.assertNotEqual(intent["workflow"]["runId"], self.last_intent("main")["workflow"]["runId"])
        self.assertEqual(0, self.operate("receipt"))
        self.assertEqual(0, self.operate("index", mode="matching"))
        self.assertEqual(0, self.operate("verify"))
        self.check_transfers(["main"])

    def test_unclear_receipt_blocks_retry(self):
        self.assertEqual(0, self.operate("submit", fault="failure"))
        with self.assertRaisesRegex(VerificationError, "证据无法确定"):
            self.operate("receipt")
        with self.assertRaisesRegex(VerificationError, "需要本次上传"):
            self.operate("resolve-skipped")
        self.assertEqual(2, self.operate("submit"))
        self.assertEqual(2, self.operate("verify"))
        self.check_transfers([])
        self.assertEqual(1, read_json(self.work / "counts.json")["simulatedRuns"])

    def test_conflicting_existing_receipt_blocks_retry(self):
        self.assertEqual(0, self.operate("submit"))
        receipt = self.work / self.last_intent("main")["receipt"]
        write_json(receipt, {"exitCode": 1, "phase": "conflicting local evidence"})
        original = sha256(receipt)
        with self.assertRaisesRegex(VerificationError, "既有收据和原运行读回不符"):
            self.operate("receipt")
        self.assertEqual(original, sha256(receipt))
        self.assertEqual(2, self.operate("submit"))
        self.check_transfers(["main"])

    def test_main_and_symbol_conflicts_block_retry(self):
        self.assertEqual(0, self.operate("submit"))
        self.assertEqual(0, self.operate("receipt"))
        self.assertEqual(0, self.operate("index", mode="mismatch"))
        self.assertEqual(1, self.operate("verify"))
        self.assertEqual(2, self.operate("submit"))
        self.assertEqual(2, self.operate("submit", "symbols"))
        self.assertEqual(0, self.operate("index", mode="matching"))
        self.assertEqual(0, self.operate("submit", "symbols"))
        self.assertEqual(0, self.operate("receipt", "symbols"))
        self.assertEqual(0, self.operate("index", "symbols", mode="mismatch"))
        self.assertEqual(1, self.operate("verify", "symbols"))
        self.assertEqual(2, self.operate("submit", "symbols"))
        self.check_transfers(["main", "symbols"])

    def test_wrong_batch_extra_attachment_and_wrong_digest(self):
        assets = Actions(self.root, self.work, self.inputs, self.batch, None, {}, None).assets
        historic = [{"name": name, "id": 800 + index, "state": "uploaded", "digest": f"sha256:{digest}"}
                    for index, (name, digest) in enumerate(r5_oidc.MAPPING.archives.items())]
        for attachments, reason in ((historic, "恰好包含 2"), (assets + historic, "恰好包含 2"),
                                    (assets + historic[:1], "恰好包含 2"),
                                    ([assets[0] | {"digest": "sha256:" + "0" * 64}, assets[1]], "SHA-256 不匹配")):
            with self.subTest(names=[row["name"] for row in attachments]), self.assertRaisesRegex(VerificationError, reason):
                self.operate("submit", observed={"assets": attachments})
        self.assertFalse((self.work / "simulated-runs.json").exists())
        self.check_transfers([])

    def test_downloaded_wrong_bytes_prevent_upload(self):
        with self.assertRaisesRegex(VerificationError, "下载件 SHA-256 不匹配"):
            self.operate("submit", observed={"download": b"wrong bytes"})
        self.assertEqual(2, self.operate("receipt"))
        self.assertEqual(2, self.operate("submit"))
        self.check_transfers([])

    def test_wrong_workflow_identity_is_rejected_before_dispatch(self):
        cases = (
            ({"head": "0" * 40}, "head_sha=mismatch"), ({"branch": "other"}, "head_branch=mismatch"),
            ({"workflowPath": r5_oidc.WORKFLOW_PATH}, "path=mismatch"), ({"attempt": 2}, "run_attempt=mismatch"),
            ({"environment": "other"}, "环境不符"), ({"tagCommit": "0" * 40}, "协调提交"),
            ({"draft": False}, "Release 草稿"), ({"draftTag": r5_oidc.TAG}, "Release 草稿"),
            ({"productionGitlinks": {"AutoMapper": "0" * 40}}, "生产 gitlink"),
        )
        for observed, reason in cases:
            with self.subTest(observed=observed), self.assertRaisesRegex(VerificationError, reason):
                self.operate("submit", observed=observed)
        self.assertFalse((self.work / "simulated-runs.json").exists())
        self.check_transfers([])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--inputs-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args, unit_args = parser.parse_known_args()
    Rehearsal.root = args.candidate_root.resolve()
    Rehearsal.output = args.output.resolve()
    require(not Rehearsal.output.is_relative_to(Rehearsal.root), "证据目录须位于冻结候选之外")
    Rehearsal.inputs, Rehearsal.manifest, Rehearsal.candidate, Rehearsal.debug = frozen_input(
        Rehearsal.root, args.inputs_sha256,
    )
    Rehearsal.output.mkdir()
    Rehearsal.queue = Rehearsal.output / "rehearsal-queue.json"
    write_json(Rehearsal.queue, Rehearsal.manifest)
    print(f"模拟发行队列 {Rehearsal.queue} SHA-256 {sha256(Rehearsal.queue)}", flush=True)
    unittest.main(argv=[sys.argv[0], *unit_args])
