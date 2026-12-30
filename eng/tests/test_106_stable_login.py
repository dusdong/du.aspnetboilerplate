"""离线核对稳定登录事件、托管作业和原预览回读。"""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_106_stable_login as stable
import next_major_hosted as hosted
import r5_oidc as oidc
from verify import ROOT, VerificationError


BASE = "17a55995fd8d6978f9646a7fd98a5858d3e5179b"
EXECUTION = "9d4a2959d1aad7830e5b9ca86d3975300b95c131"
HEAD = "a" * 40
TREE = "b" * 40
UPLOAD_FIELDS = set(hosted.INPUTS) - {"workflow_commit"}


def yaml(text):
    return json.loads(subprocess.check_output(
        ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
        input=text, text=True))


class WorkflowTests(unittest.TestCase):
    def test_stable_gitlinks_from_release_tree(self):
        for commit, expected in ((BASE, stable.GITLINKS), (EXECUTION, stable.EXECUTION_GITLINKS)):
            tree = subprocess.check_output(["git", "ls-tree", commit], cwd=ROOT, text=True)
            links = {row.split()[3]: row.split()[2] for row in tree.splitlines() if row.startswith("160000 ")}
            self.assertEqual(len(links), 7)
            self.assertEqual(expected, links)
        self.assertEqual({name for name in stable.GITLINKS
                          if stable.GITLINKS[name] != stable.EXECUTION_GITLINKS[name]}, {"aspnetboilerplate"})

    def test_exclusive_job_and_unchanged_preview(self):
        original = yaml(subprocess.check_output(["git", "show", f"{BASE}:{stable.WORKFLOW}"], cwd=ROOT, text=True))
        workflow = yaml((ROOT / stable.WORKFLOW).read_text())
        job = workflow["jobs"].pop("stable-login-only")
        trigger = workflow.get("on", workflow.get("true"))
        mode = trigger["workflow_dispatch"]["inputs"]["mode"]
        workflow["jobs"].pop("stable-publish")  # 另由稳定版单件测试完整核对。
        workflow["jobs"].pop("stable-batch")  # 另由普通范围测试完整核对。
        self.assertEqual(mode["options"].pop(), "stable-batch")
        self.assertEqual(mode["options"].pop(), "stable-publish")
        self.assertEqual(mode["options"].pop(), "stable-login-only")
        mode["description"] = "仅登录验证或单件上传"
        self.assertEqual(workflow, original)
        self.assertEqual(job["permissions"], {"contents": "read", "id-token": "write"})
        self.assertEqual(job["environment"], "nuget-r5")
        self.assertEqual(set(job), {"permissions", "environment", "if", "runs-on", "timeout-minutes", "steps"})
        self.assertCountEqual([part.strip() for part in job["if"].split("&&")], [
            "github.repository == 'dusdong/du.aspnetboilerplate'", "github.event_name == 'workflow_dispatch'",
            "github.run_attempt == '1'", "github.ref == 'refs/heads/main'", "github.sha == inputs.workflow_commit",
            "inputs.mode == 'stable-login-only'", *(f"!inputs.{key}" for key in UPLOAD_FIELDS - {"archive"})])
        checkout, before, login, nonempty, issuer, after = job["steps"]
        self.assertEqual(login.pop("if"), "!inputs.archive")
        self.assertEqual(nonempty.pop("if"), "!inputs.archive")
        self.assertEqual(issuer, {"name": "核验单件登录签发期限", "if": "inputs.archive",
                                  "env": {"GH_TOKEN": "${{ github.token }}"},
                                  "run": "python3 -B eng/stable_106_issuer.py"})
        preview = {step["name"]: step for step in original["jobs"]["publish"]["steps"]}
        self.assertEqual(checkout, preview["检出本次运行的主仓提交"])
        self.assertEqual(login, preview["交换 NuGet OIDC 凭据"])
        self.assertEqual(nonempty, preview["核对 OIDC 登录"])
        for step in (before, after):
            self.assertEqual(step, {"name": step["name"], "env": {"GH_TOKEN": "${{ github.token }}"},
                                    "run": "python3 -B eng/check_106_stable_login.py"})


class StableHeadTests(unittest.TestCase):
    def setUp(self):
        self.event = Path(self.enterContext(TemporaryDirectory())) / "event.json"
        self.inputs = {"mode": "stable-login-only", "workflow_commit": HEAD}
        self.env = {
            "GITHUB_REPOSITORY": oidc.REPO, "GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_JOB": "stable-login-only", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_RUN_ID": "100",
            "GITHUB_EVENT_PATH": str(self.event), "GITHUB_WORKFLOW_SHA": HEAD, "GITHUB_SHA": HEAD,
            "GITHUB_WORKFLOW_REF": f"{oidc.REPO}/{hosted.WORKFLOW_PATH}@refs/heads/main",
        }
        self.checkout = self.enterContext(patch.object(subprocess, "check_output", return_value=HEAD + "\n"))
        self.ref = {"type": "commit", "sha": HEAD}
        self.tree = {"sha": TREE, "truncated": False}
        responses = {"git/ref/heads/main": {"object": self.ref},
                     f"git/commits/{HEAD}": {"sha": HEAD, "tree": {"sha": TREE}},
                     f"git/trees/{TREE}": self.tree}
        self.api = self.enterContext(patch.object(oidc, "github", side_effect=responses.__getitem__))

    def check(self, *, inputs=None, env=None, links=None):
        self.event.write_text(json.dumps({"inputs": self.inputs | (inputs or {}), "ref": "refs/heads/main"}))
        self.tree["tree"] = [{"mode": "160000", "type": "commit", "path": name, "sha": sha}
                             for name, sha in (stable.EXECUTION_GITLINKS if links is None else links).items()]
        with patch.object(os, "environ", self.env | (env or {})):
            return stable.check_head()

    def test_omitted_or_empty_fields_and_shallow_checkout(self):
        for inputs in ({}, dict.fromkeys(UPLOAD_FIELDS, "")):
            result = self.check(inputs=inputs)
            self.assertEqual(result["workflowCommit"], HEAD)
            self.assertEqual(result["gitlinks"], stable.EXECUTION_GITLINKS)
            self.assertEqual(result["productionGitlinks"], stable.GITLINKS)
        self.assertEqual(self.checkout.call_args_list, [call(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True)] * 2)
        self.assertEqual(self.api.call_args_list, [call("git/ref/heads/main"), call(f"git/commits/{HEAD}"),
                                                   call(f"git/trees/{TREE}")] * 2)

    def test_refuse_issuance_inputs_and_wrong_identity_before_remote_read(self):
        for key in UPLOAD_FIELDS:
            with self.subTest(key=key), self.assertRaises(VerificationError):
                self.check(inputs={key: " "})
        for values in ({"mode": "publish"}, {"mode": "login-only"}, {"workflow_commit": HEAD[:8]},
                       {"workflow_commit": HEAD.upper()}, {"workflow_commit": TREE}):
            with self.subTest(values=values), self.assertRaises(VerificationError):
                self.check(inputs=values)
        for key in self.env.keys() - {"GITHUB_EVENT_PATH"}:
            with self.subTest(key=key), self.assertRaises(VerificationError):
                self.check(env={key: "2" if key == "GITHUB_RUN_ATTEMPT" else "invalid"})
        self.checkout.return_value = TREE
        with self.assertRaises(VerificationError):
            self.check()
        self.api.assert_not_called()

    def test_refuse_other_batch_or_incomplete_tree(self):
        preview = hosted.Release(hosted.public.MIT14)
        for links in (preview.links, stable.GITLINKS, stable.EXECUTION_GITLINKS | {"extra": HEAD},
                      {k: v for k, v in stable.EXECUTION_GITLINKS.items() if k != "AutoMapper"}):
            with self.assertRaises(VerificationError):
                self.check(links=links)
        self.tree["truncated"] = True
        with self.assertRaises(VerificationError):
            self.check()

    def test_main_advanced_after_login(self):
        self.check()
        self.ref["sha"] = TREE
        with self.assertRaisesRegex(VerificationError, "远端 main"):
            self.check()


class PreviewJobsTests(unittest.TestCase):
    def setUp(self):
        self.skipped = {"name": "stable-login-only", "status": "completed", "conclusion": "skipped", "steps": []}
        checks = {oidc.HEAD_STEP: "success", oidc.CHECK_STEP: "success", oidc.PUSH_STEP: "skipped",
                  "交换 NuGet OIDC 凭据": "success", "仅登录运行复核 main": "success",
                  oidc.PREPARE_STEP: "skipped", hosted.WRITE_GATE: "skipped"}
        self.publish = {"name": "publish", "status": "completed", "conclusion": "success",
                        "steps": [{"name": name, "conclusion": result} for name, result in checks.items()]}
        self.api = self.enterContext(patch.object(oidc, "github"))

    def test_preview_login_and_ledger(self):
        release = hosted.Release(hosted.public.MIT14)
        run = {"status": "completed", "conclusion": "success", "head_sha": HEAD}
        ledger = hosted.Ledger(release, Path(self.enterContext(TemporaryDirectory())))
        entry = {"binding": {"runId": "100", "workflowCommit": HEAD, "intent": "a" * 32}}
        for jobs in ([self.publish], [self.skipped, self.publish], [self.publish, self.skipped]):
            self.api.return_value = {"jobs": jobs}
            with patch.object(oidc, "run_attempt", return_value=run):
                release.require_login("100", HEAD)
                self.assertEqual(ledger.run_facts(entry)["phase"], "push-skipped")

    def test_only_one_skipped_sibling_for_this_workflow(self):
        self.api.return_value = {"jobs": [self.publish, self.skipped]}
        with self.assertRaises(VerificationError):
            oidc.workflow_job("100", workflow=oidc.WEBHOOK.workflow)
        for extra in ({"status": "queued"}, {"conclusion": None}, {"conclusion": "success"},
                      {"steps": [{"conclusion": "success"}]}, {"steps": None}, {"name": "unknown"},
                      {"name": "publish"}):
            self.api.return_value = {"jobs": [self.publish, self.skipped | extra]}
            with self.subTest(extra=extra), self.assertRaises(VerificationError):
                oidc.workflow_job("100", workflow=hosted.WORKFLOW)
        for jobs in ([self.publish, self.skipped, self.skipped], [self.skipped], [self.publish, {}]):
            self.api.return_value = {"jobs": jobs}
            with self.assertRaises(VerificationError):
                oidc.workflow_job("100", workflow=hosted.WORKFLOW)

    def test_stable_login_cannot_be_used_for_preview(self):
        self.api.return_value = {
            "id": 100, "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
            "path": hosted.WORKFLOW_PATH, "head_sha": HEAD, "status": "completed", "conclusion": "success",
            "repository": {"full_name": oidc.REPO}, "head_repository": {"full_name": oidc.REPO},
            "display_title": "Next major preview NuGet stable-login-only",
        }
        with self.assertRaisesRegex(VerificationError, "display_title=mismatch"):
            hosted.Release(hosted.public.MIT14).require_login("100", HEAD)
        self.api.assert_called_once_with("actions/runs/100/attempts/1")
