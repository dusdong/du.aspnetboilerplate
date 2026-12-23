#!/usr/bin/env python3
"""用实际冻结字节及隔离的 GitHub 和 NuGet 响应演练正式托管入口。"""

import argparse
from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import next_major_hosted as hosted
import next_major_public as public
import r5_oidc as oidc
from r4_public_release import SIGNATURE
from verify import ROOT, read_json, sha256


ADVANCED = "1" * 40
TAG_OBJECT = "2" * 40
SIGNATURE_BYTES = b"offline rehearsal signature"
DRAFT = "200"


class Services:
    def __init__(self, case):
        self.case = case
        self.release = hosted.Release(case.version)
        self.head = case.checkout_commit
        self.tag_object = TAG_OBJECT
        self.gitlinks = self.release.links.copy()
        self.assets = {
            name: {"name": name, "id": str(301 + i), "size": row["bytes"], "state": "uploaded",
                   "digest": f"sha256:{row['sha256']}"}
            for i, (name, row) in enumerate(self.release.items.items())
        }
        self.inputs = {}
        self.run_heads = {}
        self.jobs = {}
        self.job_conclusions = {}
        self.pushes = []
        self.observations = {}
        self.dispatch_lost = False
        self.dispatch_error = None
        self.head_on_dispatch = None
        self.permit_lost = False
        self.push_lost = False
        self.wrong_asset = False
        self.logins = {"100": case.checkout_commit, "101": ADVANCED}
        self.events = case.directory / "services.jsonl"

    def log(self, **entry):
        with self.events.open("a", encoding="utf-8") as stream:
            print(json.dumps(entry, ensure_ascii=False), file=stream)

    def run_record(self, run_id):
        login = self.logins.get(run_id)
        inputs = self.inputs.get(run_id, {})
        return {"id": run_id, "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
                "path": hosted.WORKFLOW_PATH, "head_sha": login or self.run_heads[run_id],
                "display_title": oidc.run_title("login-only" if login else "publish",
                                               inputs.get("intent", ""), self.release.batch),
                "repository": {"full_name": oidc.REPO}, "head_repository": {"full_name": oidc.REPO},
                "status": "completed" if login or run_id in self.jobs else "in_progress",
                "conclusion": ("success" if login else
                               self.jobs.get(run_id, {}).get(oidc.PUSH_STEP) or self.job_conclusions.get(run_id))}

    def github(self, endpoint, *, method="GET", data=None, download=None, include_status=False, **_):
        self.log(github=endpoint, method=method, data=data)
        if endpoint == "git/ref/heads/main":
            return {"object": {"sha": self.head, "type": "commit"}}
        if endpoint.startswith("git/commits/"):
            return {"sha": endpoint.split("/")[-1], "tree": {"sha": "3" * 40}}
        if endpoint.startswith("git/trees/"):
            return {"sha": "3" * 40, "truncated": False,
                    "tree": [{"path": path, "sha": commit, "mode": "160000", "type": "commit"}
                             for path, commit in self.gitlinks.items()]}
        if endpoint == f"git/ref/tags/{self.release.batch.tag}":
            return {"object": {"sha": self.tag_object, "type": "tag"}}
        if endpoint == f"git/tags/{self.tag_object}":
            return {"tag": self.release.batch.tag, "object": {"sha": self.case.checkout_commit, "type": "commit"}}
        if endpoint == f"compare/{self.release.frozen_main}...{self.case.checkout_commit}?per_page=1":
            return {"status": "ahead", "merge_base_commit": {"sha": self.release.frozen_main}}
        if endpoint == f"compare/{self.case.checkout_commit}...{ADVANCED}?per_page=1":
            return {"status": "ahead", "merge_base_commit": {"sha": self.case.checkout_commit}}
        if endpoint.startswith(f"contents/{hosted.WORKFLOW_PATH}?ref="):
            return {"type": "file", "sha": "4" * 40}
        if endpoint == f"releases/{DRAFT}":
            return {"id": DRAFT, "tag_name": self.release.batch.tag, "draft": True, "prerelease": True,
                    "assets": list(self.assets.values())}
        if endpoint == f"releases/{DRAFT}/assets?per_page=100":
            return list(self.assets.values())
        if endpoint.startswith("releases/assets/"):
            row = next(row for row in self.assets.values() if row["id"] == endpoint.split("/")[-1])
            if method == "PATCH":
                row["label"] = data["label"]
                if self.permit_lost:
                    raise OSError("模拟附件已放行但响应丢失")
                return row
            if download:
                source = self.case.c3 if self.wrong_asset else self.case.bundle / self.release.items[row["name"]]["path"]
                shutil.copyfile(source, download)
                return None
        if endpoint == f"actions/workflows/{hosted.WORKFLOW}/dispatches" and method == "POST":
            self.case.assertEqual(data["ref"], "main")
            self.case.assertTrue(include_status)
            intent = next(history[-1] for history in self.case.ledger().state["attempts"].values()
                          if history[-1]["binding"]["intent"] == data["inputs"]["intent"])
            self.case.assertNotIn("runId", intent["binding"])
            if self.dispatch_error:
                raise oidc.GitHubHTTPError(self.dispatch_error, endpoint, method)
            if self.head_on_dispatch:
                self.head = self.head_on_dispatch
            run_id = str(500 + len(self.inputs))
            self.inputs[run_id] = data["inputs"]
            self.run_heads[run_id] = self.head
            if self.dispatch_lost:
                raise OSError("模拟派发已登记但响应中断")
            return {"workflow_run_id": run_id}
        if endpoint.startswith(f"actions/workflows/{hosted.WORKFLOW}/runs?"):
            return {"total_count": len(self.inputs), "workflow_runs": [self.run_record(run_id) for run_id in self.inputs]}
        matched = re.fullmatch(r"actions/runs/([0-9]+)/attempts/1(/jobs)?", endpoint)
        if matched:
            run_id, jobs = matched.groups()
            if not jobs:
                return self.run_record(run_id)
            login_steps = {oidc.HEAD_STEP: "success", oidc.CHECK_STEP: "success", oidc.PUSH_STEP: "skipped"}
            if self.release.version == public.MIT14:
                login_steps.update({"交换 NuGet OIDC 凭据": "success", "仅登录运行复核 main": "success",
                                    oidc.PREPARE_STEP: "skipped", hosted.WRITE_GATE: "skipped"})
            rows = login_steps if run_id in self.logins else self.jobs[run_id]
            return {"jobs": [{"name": oidc.JOB, "status": "completed",
                              "conclusion": self.job_conclusions.get(run_id, "success"),
                              "steps": [{"name": step, "conclusion": state} for step, state in rows.items()]}]}
        raise AssertionError(f"未登记的 GitHub 请求 {method} {endpoint}")

    def expose_main(self, name):
        frozen = self.case.bundle / self.release.items[name]["path"]
        data = BytesIO()
        with ZipFile(frozen) as original, ZipFile(data, "w") as signed:
            for item in original.infolist():
                signed.writestr(item, original.read(item))
            signed.writestr(SIGNATURE, SIGNATURE_BYTES)
        package = self.release.items[name]["packageId"]
        self.observations[public.package_url(package, self.case.version)] = data.getvalue()

    def expose_symbol(self):
        frozen = self.case.bundle / self.release.items[SYMBOLS]["path"]
        with ZipFile(frozen) as package:
            self.observations["symbols"] = package.read(self.release.items[SYMBOLS]["asset"]["path"])

    def gallery(self, _timeout):
        return self

    def get(self, url, headers=None):
        if url.startswith(public.SYMBOLS + "/"):
            self.case.assertTrue(headers["SymbolChecksum"])
            data = self.observations.get("symbols")
        else:
            self.case.assertTrue(url.startswith(public.FLAT + "/"))
            data = self.observations.get(url)
        status = (200 if data else 404) if not isinstance(data, int) else data
        self.log(nuget=url, status=status)
        return {"url": url, "httpStatus": status}, data if status == 200 else None

    def certificates(self, _work):
        return set()

    def signature(self, path, _fingerprints, _work):
        with ZipFile(path) as archive:
            self.case.assertTrue(archive.read(SIGNATURE))
        return {"owners": [oidc.OWNER], "rehearsal": True}

    def process(self, command, *args, **kwargs):
        if command == ["dotnet", "--version"]:
            self.case.assertEqual(read_json(kwargs["cwd"] / "global.json"), public.SDK_CONFIG)
            for key in ("GH_TOKEN", "NUGET_API_KEY", "NUGET_SYMBOL_API_KEY"):
                self.case.assertNotIn(key, kwargs["env"])
            return subprocess.CompletedProcess(command, 0, stdout="10.0.405\n")
        if command[:3] == ["dotnet", "nuget", "push"]:
            path = Path(command[3])
            row = self.release.items[path.name]
            self.release.check_file(path, row)
            if "env" in kwargs:
                env = kwargs["env"]
                self.case.assertNotIn("GH_TOKEN", env)
                self.case.assertEqual(env["NUGET_API_KEY"], "offline")
                self.case.assertEqual("NUGET_SYMBOL_API_KEY" in env, path.suffix == ".snupkg")
                self.case.assertNotIn("offline", command)
            self.case.assertIn(public.NUGET_SOURCE, command)
            self.case.assertEqual("--no-symbols" in command, path.suffix == ".nupkg")
            self.case.assertNotIn("--skip-duplicate", command)
            self.pushes.append(path.name)
            self.log(push=path.name, sha256=sha256(path), command=[str(arg) for arg in command])
            if self.push_lost:
                raise OSError("模拟 NuGet 受理后连接中断")
            target = "symbolpackage" if path.suffix == ".snupkg" else "package"
            url = f"https://www.nuget.org/api/v2/{target}"
            return subprocess.CompletedProcess(command, 0, stdout=f"PUT {url}\nCreated {url} 10ms\n")
        self.case.assertIn(command[0], ["git", "dotnet"])
        return ORIGINAL_RUN(command, *args, **kwargs)


ORIGINAL_RUN = subprocess.run


class HostedCase(unittest.TestCase):
    def setUp(self):
        self.directory = self.evidence / self._testMethodName
        self.directory.mkdir()
        self.work = self.directory / "work"
        self.services = Services(self)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(oidc, "github", self.services.github))
        stack.enter_context(patch.object(public, "OfficialNuGet", self.services.gallery))
        stack.enter_context(patch.object(public.Dotnet, "signature", side_effect=self.services.signature))
        stack.enter_context(patch.object(socket.socket, "connect", side_effect=AssertionError("禁止访问网络")))
        stack.enter_context(patch.object(subprocess, "run", side_effect=self.services.process))
        stack.enter_context(patch.dict(os.environ, {"DOTNET_CLI_TELEMETRY_OPTOUT": "1"}))

    def cli(self, *args):
        print("命令", " ".join(map(str, args)), flush=True)
        with patch.object(sys, "argv", ["eng/next_major_hosted.py", "--release-version", self.version, *map(str, args)]):
            status = hosted.main()
        print(f"退出码 {status}", flush=True)
        return status

    def ledger(self):
        return hosted.Ledger(self.services.release, self.work)

    def submit(self, name=None, *, label="first", head=None, retry=None, bundle=None):
        name = name or MAIN
        if head is None:
            head = self.checkout_commit
        approval = self.directory / f"{label}-{name}.json"
        opts = ["--archive", name, "--workflow-commit", head, "--tag-commit", self.checkout_commit, "--tag-object", TAG_OBJECT,
                "--draft-id", DRAFT, "--asset-id", self.services.assets[name]["id"],
                "--login-run", "100" if head == self.checkout_commit else "101"]
        if retry:
            opts += ["--retry-of", retry]
        if not approval.is_file():
            cli = ["eng/next_major_hosted.py", "--release-version", self.version, "plan", *opts]
            with approval.open("w", encoding="utf-8") as output, patch.object(sys, "argv", cli), patch("sys.stdout", output):
                self.assertEqual(hosted.main(), 0)
        return self.cli("submit", "--work", self.work, "--bundle", bundle or self.bundle,
                        "--approval", approval, "--approval-sha256", sha256(approval))

    def runner(self, run_id, action, **overrides):
        inputs = self.services.inputs[run_id]
        head = inputs["workflow_commit"]
        temporary = self.directory / f"runner-{run_id}"
        temporary.mkdir(exist_ok=True)
        env = {f"PREVIEW_{key.upper()}": value for key, value in inputs.items()} | {
            "GITHUB_REPOSITORY": oidc.REPO, "GITHUB_REF": "refs/heads/main",
            "GITHUB_WORKFLOW_REF": f"{oidc.REPO}/{hosted.WORKFLOW_PATH}@refs/heads/main",
            "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": head, "GITHUB_WORKFLOW_SHA": head, "GITHUB_RUN_ID": run_id,
            "RUNNER_TEMP": str(temporary), "NUGET_API_KEY": "offline", "NUGET_SYMBOL_API_KEY": "offline",
        } | overrides
        with patch.dict(os.environ, env):
            return self.cli(action)

    def finish(self, run_id, conclusion):
        self.services.jobs[run_id] = {
            oidc.HEAD_STEP: "success", oidc.PREPARE_STEP: "success", oidc.CHECK_STEP: "success",
            hosted.WRITE_GATE: "failure" if conclusion == "skipped" else "success", oidc.PUSH_STEP: conclusion,
        }

    def reconcile(self, name=None, *extra):
        return self.cli("reconcile", "--work", self.work, "--archive", name or MAIN, *extra)


class HostedTests(HostedCase):
    def test_plan_rejects_archive_from_other_version_before_remote_access(self):
        other_version = public.VERSION if self.version == public.FRAMEWORK_10_6 else public.FRAMEWORK_10_6
        self.assertEqual(self.cli(
            "plan", "--archive", f"Du.Abp.{other_version}.nupkg",
            "--workflow-commit", self.checkout_commit, "--tag-commit", self.checkout_commit,
            "--tag-object", TAG_OBJECT, "--draft-id", DRAFT, "--asset-id", "301",
            "--login-run", "100",
        ), 1)
        self.assertFalse(self.services.events.exists())

    def test_real_frozen_gate_rejects_c3_wrong_sha_dependencies_and_early_symbols(self):
        copied = self.directory / "input"
        (copied / "feed").mkdir(parents=True)
        self.assertNotEqual(sha256(self.c3), sha256(self.bundle / "feed" / MAIN))
        shutil.copyfile(self.c3, copied / "feed" / MAIN)
        self.assertEqual(self.submit(bundle=copied), 1)
        self.assertEqual(self.submit(label="bad-sha", head=ADVANCED), 1)
        self.assertEqual(self.submit(DOWNSTREAM), 1)
        self.assertEqual(self.submit(SYMBOLS), 1)
        self.assertEqual(self.services.inputs, {})
        self.assertEqual(self.submit(), 0)
        self.services.wrong_asset = True
        self.assertEqual(self.runner("500", "prepare", GITHUB_WORKFLOW_SHA=ADVANCED), 1)
        self.assertEqual(self.runner("500", "prepare", GITHUB_RUN_ATTEMPT="2"), 1)
        self.assertEqual(self.runner("500", "prepare"), 1)
        self.assertEqual(self.services.pushes, [])

    def test_duplicate_lookup_after_lost_dispatch_response(self):
        self.services.dispatch_lost = True
        self.assertEqual(self.submit(), 1)
        self.assertEqual(self.submit(), 2)
        attempt = self.ledger().state["attempts"][MAIN][0]
        self.assertEqual(attempt["binding"]["runId"], "500")
        self.assertNotIn("label", self.services.assets[MAIN])
        self.finish("500", "skipped")
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(len(self.services.inputs), 1)
        self.assertEqual(self.services.pushes, [])

    def test_gitlink_manifest_and_single_run_permit_reject_unapproved_identity(self):
        self.services.gitlinks["aspnetboilerplate"] = ADVANCED
        self.assertEqual(self.submit(), 1)
        self.services.gitlinks = self.services.release.links.copy()
        approval = self.directory / f"first-{MAIN}.json"
        original = read_json(approval)
        approval.write_text(json.dumps(original | {"manifestSha256": "0" * 64}), encoding="utf-8")
        self.assertEqual(self.submit(), 1)
        approval.write_text(json.dumps(original), encoding="utf-8")
        self.assertEqual(self.submit(), 0)
        self.services.assets[MAIN]["label"] = self.services.assets[MAIN]["label"].replace(":500:", ":501:")
        with patch.object(oidc.time, "sleep"):
            self.assertEqual(self.runner("500", "prepare"), 1)
        self.assertEqual(self.services.pushes, [])

    def test_explicit_dispatch_rejection_with_no_run_can_be_reconciled(self):
        self.services.dispatch_error = 422
        self.assertEqual(self.submit(), 1)
        self.assertEqual(self.submit(), 2)
        prior = self.ledger().state["attempts"][MAIN][0]
        self.assertEqual(prior["dispatchRejection"]["httpStatus"], 422)
        self.assertNotIn("runId", prior["binding"])
        self.assertEqual(self.submit(label="retry", retry=prior["binding"]["intent"]), 1)
        self.assertEqual(self.reconcile(), 0)
        receipt = read_json(self.work / prior["receipt"])
        self.assertEqual(receipt["phase"], "dispatch-rejected")
        self.assertEqual(self.services.inputs, {})
        self.services.dispatch_error = None
        self.assertEqual(self.submit(label="retry", retry=prior["binding"]["intent"]), 0)
        self.assertEqual(len(self.services.inputs), 1)
        self.assertEqual(self.services.pushes, [])

    def test_404_is_uncertain_and_only_blocks_the_unpermitted_item(self):
        self.services.expose_main(MAIN)
        self.services.dispatch_error = 404
        self.assertEqual(self.submit(DOWNSTREAM), 1)
        self.assertEqual(self.reconcile(DOWNSTREAM), 1)
        prior = self.ledger().state["attempts"][DOWNSTREAM][0]
        self.assertNotIn("dispatchRejection", prior)
        self.assertNotIn("permitAttempted", prior)
        self.assertEqual(self.submit(DOWNSTREAM, label="retry", retry=prior["binding"]["intent"]), 1)
        self.services.dispatch_error = None
        self.assertEqual(self.submit(SIBLING), 0)
        self.assertEqual(self.services.inputs["500"]["archive"], SIBLING)
        self.assertEqual(self.services.pushes, [])

    def test_lost_permit_response_preserves_global_guard_until_run_is_terminal(self):
        self.services.expose_main(MAIN)
        self.services.permit_lost = True
        self.assertEqual(self.submit(DOWNSTREAM), 1)
        self.assertTrue(self.ledger().state["attempts"][DOWNSTREAM][0]["permitAttempted"])
        self.assertEqual(self.submit(SIBLING), 1)
        self.assertEqual(self.submit(DOWNSTREAM), 2)
        self.finish("500", "skipped")
        self.assertEqual(self.reconcile(DOWNSTREAM), 0)
        self.services.permit_lost = False
        self.assertEqual(self.submit(SIBLING), 0)
        self.assertEqual(len(self.services.inputs), 2)
        self.assertEqual(self.services.pushes, [])

    def test_drift_after_last_head_read_requires_skipped_job_and_no_permit(self):
        self.services.head_on_dispatch = ADVANCED
        self.services.dispatch_lost = True
        self.assertEqual(self.submit(), 1)
        self.assertEqual(self.submit(), 2)
        self.services.jobs["500"] = {oidc.HEAD_STEP: "failure", oidc.PUSH_STEP: "skipped"}
        self.assertEqual(self.reconcile(), 1)
        prior = self.ledger().state["attempts"][MAIN][0]
        self.assertEqual(prior["binding"]["workflowCommit"], self.checkout_commit)
        self.assertEqual(prior["binding"]["runId"], "500")
        self.assertEqual(self.submit(label="new", retry=prior["binding"]["intent"], head=ADVANCED), 1)
        self.services.jobs["500"] = {}
        self.services.job_conclusions["500"] = "skipped"
        label = hosted.permit_label(prior["binding"])
        self.services.assets[MAIN]["label"] = label
        self.assertEqual(self.reconcile(), 1)
        del self.services.assets[MAIN]["label"]
        self.assertEqual(self.reconcile(), 0)
        receipt = read_json(self.work / prior["receipt"])
        self.assertEqual(receipt["runHead"], ADVANCED)
        self.assertEqual(receipt["phase"], "drift-skipped")
        self.services.dispatch_lost = False
        self.assertEqual(self.submit(label="new", retry=prior["binding"]["intent"], head=ADVANCED), 0)
        self.assertEqual(self.submit(), 2)
        self.assertEqual(len(self.services.inputs), 2)
        self.assertEqual(self.services.pushes, [])

    def test_main_after_oidc_stops_and_retries_only_against_newly_approved_head(self):
        self.assertEqual(self.submit(), 0)
        self.assertEqual(self.runner("500", "check-head"), 0)
        self.assertEqual(self.runner("500", "prepare"), 0)
        self.services.head = ADVANCED
        self.assertEqual(self.runner("500", "check-write"), 1)
        self.assertEqual(self.runner("500", "push"), 1)
        self.finish("500", "skipped")
        self.assertEqual(self.reconcile(), 0)
        original = self.ledger().state["attempts"][MAIN][0]["binding"]["intent"]
        self.assertEqual(self.submit(label="old", retry=original), 1)
        self.services.tag_object = "5" * 40
        self.assertEqual(self.submit(label="new", retry=original, head=ADVANCED), 1)
        self.services.tag_object = TAG_OBJECT
        self.assertEqual(self.submit(label="new", retry=original, head=ADVANCED), 0)
        # 演练只替换检出 SHA 的读取，原 Git 工作树和对象不做变更。
        with patch.object(subprocess, "check_output", return_value=ADVANCED + "\n"):
            self.assertEqual(self.runner("501", "prepare"), 0)
            self.assertEqual(self.runner("501", "check-write"), 0)
            self.assertEqual(self.runner("501", "push"), 0)
            self.assertEqual(self.runner("501", "push"), 1)
        self.assertEqual(self.services.pushes, [MAIN])

    def test_accepted_main_and_symbol_index_delay_and_main_moving_after_first_item(self):
        self.assertEqual(self.submit(), 0)
        self.assertEqual(self.runner("500", "prepare"), 0)
        self.assertEqual(self.runner("500", "push"), 1)
        self.assertEqual(self.runner("500", "check-write"), 0)
        self.assertEqual(self.runner("500", "push"), 0)
        self.finish("500", "success")
        self.services.head = ADVANCED
        self.assertEqual(self.reconcile(), 2)
        self.assertEqual(self.submit(), 2)
        self.assertEqual(self.submit(DOWNSTREAM), 1)
        self.services.expose_main(MAIN)
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(self.submit(SYMBOLS, head=ADVANCED), 0)
        with patch.object(subprocess, "check_output", return_value=ADVANCED + "\n"):
            self.assertEqual(self.runner("501", "prepare"), 0)
            self.assertEqual(self.runner("501", "check-write"), 0)
            self.services.push_lost = True
            self.assertEqual(self.runner("501", "push"), 1)
        self.finish("501", "failure")
        self.assertEqual(self.reconcile(SYMBOLS), 2)
        self.assertEqual(self.submit(SYMBOLS, head=ADVANCED), 2)
        self.services.expose_symbol()
        self.assertEqual(self.reconcile(SYMBOLS), 1)
        entry = self.ledger().state["attempts"][SYMBOLS][0]
        original = self.directory / "service-proof.txt"
        original.write_text("离线替身：已受理运行 501 的冻结符号包\n", encoding="utf-8")
        proof = self.directory / "proof.json"
        proof.write_text(json.dumps({"binding": entry["binding"], "outcome": "confirmed",
                                     "source": "nuget.org-publisher", "reference": original.name,
                                     "referenceSha256": sha256(original)}), encoding="utf-8")
        self.assertEqual(self.reconcile(SYMBOLS, "--proof", proof, "--proof-sha256", sha256(proof)), 0)
        self.assertEqual(self.services.pushes, [MAIN, SYMBOLS])

    def test_runner_verifies_already_indexed_symbol_and_refuses_push(self):
        self.services.expose_main(MAIN)
        self.assertEqual(self.submit(SYMBOLS), 0)
        self.assertEqual(self.runner("500", "prepare"), 0)
        self.services.expose_symbol()
        self.assertEqual(self.runner("500", "check-write"), 1)
        runner = self.directory / "runner-500" / "next-major-preview"
        receipt = read_json(runner / "before-push" / "receipt.json")
        self.assertEqual(receipt["status"], "verified")
        self.assertEqual(receipt["symbols"]["sourceLink"]["productionCommit"],
                         self.services.release.links["aspnetboilerplate"])
        self.assertFalse((runner / "write-cleared.json").exists())
        self.assertEqual(self.runner("500", "push"), 1)
        self.assertEqual(self.services.pushes, [])

    def test_reuse_verifies_both_exact_signed_inputs_and_conflicts_stop(self):
        self.services.expose_main(MAIN)
        self.assertEqual(self.submit(ADAPTER), 1)
        inputs = public.framework_10_6_inputs if self.version == public.FRAMEWORK_10_6 else public.preview_inputs
        for file, (name, row) in zip(self.reuse, inputs()[0]["independentReuse"].items(), strict=True):
            self.assertEqual(sha256(file), row["archiveSha256"])
            self.services.observations[public.package_url(name, row["version"])] = file.read_bytes()
        self.services.observations[public.package_url("Du.Abp.AutoMapper", self.version)] = 429
        self.assertEqual(self.submit(ADAPTER), 1)
        self.services.expose_main(ADAPTER)
        self.assertEqual(self.submit(ADAPTER), 1)
        self.services.observations.pop(public.package_url("Du.Abp.AutoMapper", self.version))
        self.assertEqual(self.submit(ADAPTER), 0)
        self.assertEqual(self.runner("500", "prepare"), 0)
        self.services.expose_main(ADAPTER)
        self.assertEqual(self.runner("500", "check-write"), 1)
        self.assertEqual(self.services.pushes, [])


def main():
    global MAIN, SYMBOLS, DOWNSTREAM, SIBLING, ADAPTER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-version", choices=(public.VERSION, public.FRAMEWORK_10_6), default=public.VERSION)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--c3", type=Path, required=True)
    parser.add_argument("--reuse", type=Path, nargs=2, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args, unit_args = parser.parse_known_args()
    version = HostedTests.version = args.release_version
    MAIN = f"Du.Abp.{version}.nupkg"
    SYMBOLS = f"Du.Abp.{version}.snupkg"
    DOWNSTREAM = f"Du.Abp.Web.Common.{version}.nupkg"
    SIBLING = f"Du.Abp.AspNetCore.SignalR.{version}.nupkg"
    ADAPTER = f"Du.Abp.AutoMapper.{version}.nupkg"
    for name in ("bundle", "c3", "reuse", "evidence"):
        value = getattr(args, name)
        setattr(HostedTests, name, [path.resolve() for path in value] if isinstance(value, list) else value.resolve())
    HostedTests.checkout_commit = oidc.commit_sha(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    HostedTests.evidence.mkdir()
    release = hosted.Release(version)
    for row in release.items.values():
        release.check_file(HostedTests.bundle / row["path"], row)
    production = version == public.FRAMEWORK_10_6
    original = ("b00e82dfc1fd7372bf41df88771f141e5aebeb4a" if production
                else "f4a9235e730344ac08d2b2a816c574c25437213e")
    workflow_text = subprocess.check_output(["git", "show", f"{original}:{hosted.WORKFLOW_PATH}"],
                                            cwd=ROOT, text=True)
    workflow = json.loads(subprocess.check_output(
        ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
        input=workflow_text, text=True))
    job = workflow["jobs"][oidc.JOB]
    assert job["environment"] == hosted.ENVIRONMENT and job["permissions"]["id-token"] == "write"
    assert workflow["concurrency"] == {"group": hosted.ENVIRONMENT, "cancel-in-progress": False}
    triggers = workflow.get("on", workflow.get("true"))
    assert set(triggers) == {"workflow_dispatch"}
    assert set(triggers["workflow_dispatch"]["inputs"]) == set(hosted.INPUTS) | {"mode"}
    steps = {step["name"]: step for step in job["steps"]}
    symbols_step = "取符号核验所需的框架源码"
    assert steps[symbols_step]["if"] == "inputs.mode == 'publish' && endsWith(inputs.archive, '.snupkg')"
    assert steps[symbols_step]["run"] == "git -c core.autocrlf=false submodule update --init --depth=1 -- aspnetboilerplate"
    assert list(steps).index(symbols_step) < list(steps).index(oidc.PREPARE_STEP)
    for step, entry in ((oidc.HEAD_STEP, "check-head"), (oidc.PREPARE_STEP, "prepare"),
                        (hosted.WRITE_GATE, "check-write"), (oidc.PUSH_STEP, "push")):
        options = f"--release-version {version} " if production else ""
        assert steps[step]["run"] == f"python3 -B eng/next_major_hosted.py {options}{entry}"
        if entry != "check-head":
            assert steps[step]["if"] == "inputs.mode == 'publish'"
    unittest.main(argv=[sys.argv[0], *unit_args])


if __name__ == "__main__":
    main()
