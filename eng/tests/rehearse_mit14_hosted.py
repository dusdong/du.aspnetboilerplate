#!/usr/bin/env python3
"""用冻结归档离线演练 Mit14 正式入口。GitHub、NuGet、签名服务和上传进程均为替身。"""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import rehearse_next_major_hosted as rehearsal
import next_major_hosted as hosted
import next_major_public as public
import r5_oidc as oidc
from verify import ROOT, VerificationError, read_json


MAIN = f"Du.Abp.{public.MIT14}.nupkg"
COLLECTION = "Du.AutoMapper.Collection.11.0.2-preview.1.nupkg"
ENGINE = "Du.AutoMapper.14.0.2.nupkg"


class Mit14Tests(rehearsal.HostedCase):
    version = public.MIT14
    # 模拟尚未交付的协调头，原工作树与 gitlink 不变。
    checkout_commit = "6" * 40

    def setUp(self):
        super().setUp()
        checkout = patch.object(subprocess, "check_output", return_value=self.checkout_commit + "\n")
        checkout.start()
        self.addCleanup(checkout.stop)

    def test_workflow(self):
        workflow = json.loads(rehearsal.ORIGINAL_RUN(
            ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
            input=(ROOT / hosted.WORKFLOW_PATH).read_text(), text=True, capture_output=True, check=True).stdout)
        trigger = workflow.get("on", workflow.get("true"))
        self.assertEqual(set(trigger), {"workflow_dispatch"})
        self.assertEqual(set(trigger["workflow_dispatch"]["inputs"]), set(hosted.INPUTS) | {"mode"})
        self.assertEqual(workflow["concurrency"], {"group": hosted.ENVIRONMENT, "cancel-in-progress": False})
        job = workflow["jobs"][oidc.JOB]
        self.assertEqual(job["environment"], hosted.ENVIRONMENT)
        self.assertEqual(job["permissions"]["id-token"], "write")
        steps = {step["name"]: step for step in job["steps"]}
        self.assertRegex(steps["交换 NuGet OIDC 凭据"]["uses"], r"^NuGet/login@[a-f0-9]{40}$")
        self.assertNotIn("if", steps["交换 NuGet OIDC 凭据"])
        self.assertEqual(steps[oidc.CHECK_STEP]["run"], 'test -n "$NUGET_API_KEY"')
        for name, action in ((oidc.HEAD_STEP, "check-head"), ("仅登录运行复核 main", "check-head"),
                             (oidc.PREPARE_STEP, "prepare"), (hosted.WRITE_GATE, "check-write"),
                             (oidc.PUSH_STEP, "push")):
            self.assertEqual(steps[name]["run"],
                             f"python3 -B eng/next_major_hosted.py --release-version {self.version} {action}")
            if action != "check-head":
                self.assertEqual(steps[name]["if"], "inputs.mode == 'publish'")
        self.assertEqual(steps["仅登录运行复核 main"]["if"], "inputs.mode == 'login-only'")

    def test_login_only_no_tag_assets_or_push(self):
        self.services.inputs["100"] = {"mode": "login-only", "workflow_commit": self.checkout_commit}
        self.assertEqual(self.runner("100", "check-head"), 0)
        self.assertEqual(self.runner("100", "prepare"), 1)
        self.assertEqual(self.runner("100", "push"), 1)
        self.assertEqual(self.runner("100", "check-head", PREVIEW_ARCHIVE=MAIN), 1)
        self.assertEqual(self.runner("100", "check-head", GITHUB_RUN_ATTEMPT="2"), 1)
        login = ("check-login", "--workflow-commit", self.checkout_commit, "--login-run", "100")
        self.assertEqual(self.cli(*login), 0)
        for name in ("交换 NuGet OIDC 凭据", "仅登录运行复核 main", oidc.PUSH_STEP, hosted.WRITE_GATE):
            steps = oidc.job_steps("100")
            steps[name]["conclusion"] = "failure"
            with patch.object(oidc, "job_steps", return_value=steps):
                self.assertEqual(self.cli(*login), 1)
        for links in (hosted.Release(public.FRAMEWORK_10_6).links, self.services.release.identity["baselineGitlinks"]):
            self.services.gitlinks = links
            self.assertEqual(self.cli(*login), 1)
        for event in self.services.events.read_text().splitlines():
            row = json.loads(event)
            self.assertEqual(row["method"], "GET")
            self.assertNotRegex(row["github"], "tags|releases")
        self.assertEqual(self.services.pushes, [])
        self.assertFalse(self.work.exists())

    def test_batch_and_producer(self):
        release = self.services.release
        for version in (public.VERSION, public.FRAMEWORK_10_6):
            old = hosted.Release(version)
            self.assertEqual((len(old.links), len(old.items)), (6, 22))
            self.assertFalse(set(old.items) & set(release.items))
        for name in (ENGINE, "Du.Abp.Extension.0.2.0-preview.1.nupkg", "Du.Abp.10.6.0-preview.1.nupkg"):
            with self.assertRaises(VerificationError):
                release.item(name)
        with self.assertRaises(VerificationError):
            release.verify_public("Du.AutoMapper.Collection", self.directory / "wrong-reuse", reuse=True)
        self.assertEqual(self.submit(MAIN, head=rehearsal.ADVANCED), 1)
        approval = self.directory / f"first-{MAIN}.json"
        original = read_json(approval)
        for key, value in (("productionCommit", release.links["aspnetboilerplate"]),
                           ("inventorySha256", public.INVENTORY_10_6_SHA), ("packageVersion", public.FRAMEWORK_10_6)):
            approval.write_text(json.dumps(original | {"workflowCommit": self.checkout_commit, "loginRun": "100",
                                                        key: value}))
            self.assertEqual(self.submit(MAIN), 1)
        self.assertEqual(self.services.inputs, {})

    def test_reuse_and_prerequisites(self):
        self.assertEqual(self.submit(COLLECTION), 1)
        self.assertEqual(self.submit(MAIN.replace(".nupkg", ".snupkg")), 1)
        self.assertEqual(self.services.inputs, {})
        self.services.observations[public.package_url(public.OLD_NAME, public.OLD_VERSION)] = self.engine.read_bytes()
        self.assertEqual(self.submit(COLLECTION), 0)
        self.assertEqual(self.runner("500", "prepare"), 0)
        self.assertEqual(self.runner("500", "check-write"), 0)
        self.assertEqual(self.runner("500", "push"), 0)
        self.assertEqual(self.runner("500", "push"), 1)
        self.finish("500", "success")
        self.assertEqual(self.reconcile(COLLECTION), 2)
        self.assertEqual(self.submit(COLLECTION), 2)
        self.assertEqual(self.services.pushes, [COLLECTION])

    def test_all_edges_and_actual_versions(self):
        release = self.services.release
        _, rows, _ = public.mit14_inputs()
        tested = 0
        for item in release.items.values():
            for missing in item["prerequisites"]:
                def query(name, directory, *, reuse=False):
                    self.assertEqual(reuse, name == public.OLD_NAME)
                    return {"status": "pending" if name == missing["packageId"] else "verified",
                            "version": rows[name, "nupkg"]["version"]}

                with patch.object(release, "verify_public", side_effect=query):
                    with self.assertRaisesRegex(VerificationError, "前序"):
                        release.gate(item, self.directory)
                tested += 1
        self.assertEqual(tested, 66)

    def test_public_symbol_with_frozen_bytes(self):
        # 新件尚无签后下载。替换主包验签结果，直接读取冻结 DLL 和 PDB，不生成签名或改包。
        release = self.services.release
        name = "Du.Abp.Extension"
        inventory, rows, _ = public.mit14_inputs()
        main, symbol = rows[name, "nupkg"], rows[name, "snupkg"]
        with ZipFile(self.bundle / symbol["path"]) as archive:
            self.services.observations["symbols"] = archive.read(symbol["asset"]["path"])
        with patch.object(public, "verify_main", return_value=self.bundle / main["path"]) as verify:
            result = release.readback(symbol, self.directory / "symbols")
        self.assertEqual(verify.call_args.args[3:5], (name, "0.2.0-preview.2"))
        self.assertEqual(verify.call_args.kwargs["repository"]["commit"], inventory["extensionCommit"])
        self.assertEqual(verify.call_args.kwargs["members"], main["members"])
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["symbols"]["pdbSha256"], symbol["asset"]["sha256"])
        self.assertEqual(result["symbols"]["sourceLink"]["frozenEvidenceSha256"], inventory["evidenceSha256"])

    def test_uncertain_is_not_a_retry(self):
        self.assertEqual(self.submit(MAIN), 0)
        self.assertEqual(self.runner("500", "prepare"), 0)
        self.assertEqual(self.runner("500", "check-write"), 0)
        self.services.push_lost = True
        self.assertEqual(self.runner("500", "push"), 1)
        self.finish("500", "failure")
        self.assertEqual(self.reconcile(MAIN), 2)
        prior = self.ledger().state["attempts"][MAIN][0]
        self.assertEqual(read_json(self.work / prior["receipt"])["outcome"], "uncertain")
        self.assertEqual(self.submit(MAIN), 2)
        self.assertEqual(self.submit(MAIN, label="retry", retry=prior["binding"]["intent"]), 1)
        self.services.observations[public.package_url(public.OLD_NAME, public.OLD_VERSION)] = self.engine.read_bytes()
        self.assertEqual(self.submit(COLLECTION), 1)
        self.assertEqual(len(self.services.inputs), 1)
        self.assertEqual(self.services.pushes, [MAIN])

    def test_collection_rejection_is_not_a_general_403_rule(self):
        self.services.dispatch_error = 403
        self.assertEqual(self.submit(MAIN), 1)
        self.assertEqual(self.reconcile(MAIN), 0)
        prior = self.ledger().state["attempts"][MAIN][0]
        self.assertEqual(prior["status"], "retryable")
        self.assertEqual(self.cli("plan", "--archive", MAIN, "--workflow-commit", self.checkout_commit,
                                  "--tag-commit", self.checkout_commit, "--tag-object", rehearsal.TAG_OBJECT,
                                  "--draft-id", rehearsal.DRAFT, "--asset-id", self.services.assets[MAIN]["id"],
                                  "--login-run", "100", "--retry-of", hosted.COLLECTION_INTENT,
                                  "--collection-403", self.directory), 1)
        self.assertEqual(self.services.inputs, {})

    def test_collection_second_failure_stops_even_if_retryable(self):
        self.services.observations[public.package_url(public.OLD_NAME, public.OLD_VERSION)] = self.engine.read_bytes()
        self.services.dispatch_error = 422
        self.assertEqual(self.submit(COLLECTION), 1)
        self.assertEqual(self.reconcile(COLLECTION), 0)
        ledger = self.ledger()
        # 模拟已消耗单次授权，随后派发被明确拒绝。只改演练目录中的隔离副本。
        attempt = ledger.state["attempts"][COLLECTION][0]
        self.assertEqual(attempt["status"], "retryable")
        attempt["retryOf"] = hosted.COLLECTION_INTENT
        ledger.save()
        self.services.dispatch_error = None
        self.assertEqual(self.submit(COLLECTION, label="again", retry=attempt["binding"]["intent"]), 1)
        self.assertEqual(self.submit(MAIN), 1)
        self.assertEqual(self.services.inputs, {})

    def test_proven_rejection_and_new_workflow_commit(self):
        self.services.dispatch_error = 422
        self.assertEqual(self.submit(MAIN), 1)
        prior = self.ledger().state["attempts"][MAIN][0]["binding"]["intent"]
        self.assertEqual(self.submit(MAIN, label="retry", retry=prior), 1)
        self.assertEqual(self.reconcile(MAIN), 0)
        self.services.dispatch_error = None
        self.services.head = rehearsal.ADVANCED
        self.assertEqual(self.submit(MAIN, label="retry", retry=prior), 1)
        self.services.tag_object = "5" * 40
        self.assertEqual(self.submit(MAIN, label="next", retry=prior, head=rehearsal.ADVANCED), 1)
        self.services.tag_object = rehearsal.TAG_OBJECT
        self.assertEqual(self.submit(MAIN, label="next", retry=prior, head=rehearsal.ADVANCED), 0)
        self.assertEqual(len(self.services.inputs), 1)
        self.assertEqual(self.services.pushes, [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args, unit_args = parser.parse_known_args()
    Mit14Tests.bundle = args.bundle.resolve()
    Mit14Tests.engine = args.engine.resolve()
    Mit14Tests.evidence = args.evidence.resolve()
    Mit14Tests.evidence.mkdir()
    release = hosted.Release(public.MIT14)
    for row in release.items.values():
        release.check_file(Mit14Tests.bundle / row["path"], row)
    release.check_file(Mit14Tests.engine, public.mit14_inputs()[1][public.OLD_NAME, "nupkg"])
    unittest.main(argv=[sys.argv[0], *unit_args])


if __name__ == "__main__":
    main()
