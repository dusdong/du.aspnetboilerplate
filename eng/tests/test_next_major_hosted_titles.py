"""校对工作流生成的标题与托管发行工具的精确运行身份。"""

from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import next_major_hosted as hosted
import r5_oidc as oidc
from verify import ROOT, VerificationError


HEAD = "7ec743969b971e55ad0a40aa636c92a6aaf26c4b"
RUN = "48735614027"


class HostedTitleTests(unittest.TestCase):
    def setUp(self):
        self.batch = hosted.Release().batch

    def workflow_title(self, mode, intent):
        workflow = (ROOT / hosted.WORKFLOW_PATH).read_text(encoding="utf-8")
        template, = re.findall(r"^run-name: (.+)$", workflow, flags=re.MULTILINE)
        # 只展开仓内发行工作流使用的 format 表达式和原先的直接插值。
        conditional = re.fullmatch(
            r"\$\{\{ format\('([^']*)', inputs.mode, "
            r"inputs.intent && format\('([^']*)', inputs.intent\) \|\| ''\) \}\}", template
        )
        if conditional:
            title, suffix = conditional.groups()
            return title.format(mode, suffix.format(intent) if intent else "")
        return template.replace("${{ inputs.mode }}", mode).replace("${{ inputs.intent }}", intent)

    def run_identity(self, displayed_title):
        return {
            "id": int(RUN), "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
            "path": hosted.WORKFLOW_PATH, "head_sha": HEAD, "display_title": displayed_title,
            "repository": {"full_name": oidc.REPO}, "head_repository": {"full_name": oidc.REPO},
        }

    def validate_title(self, mode, intent, displayed_title):
        with patch.object(oidc, "github", return_value=self.run_identity(displayed_title)):
            return oidc.run_attempt(RUN, oidc.run_title(mode, intent, self.batch), HEAD, batch=self.batch)

    def test_wait_for_complete_first_attempt_after_null(self):
        title = self.workflow_title("publish", "a" * 32)
        run = self.run_identity(title)
        with patch.object(oidc, "github", side_effect=[None, run | {"repository": None}, run]) as get, \
                patch.object(oidc.time, "sleep") as sleep:
            self.assertIs(oidc.run_attempt(RUN, title, HEAD, batch=self.batch, await_identity=True), run)
            self.assertEqual(get.call_count, 3)
            self.assertEqual(sleep.call_count, 2)
            for call in get.call_args_list:
                self.assertEqual(call.args, (f"actions/runs/{RUN}/attempts/1",))
                self.assertEqual(call.kwargs, {"timeout": 4, "include_status": True})

    def test_null_or_wrong_commit_never_matches(self):
        title = self.workflow_title("publish", "a" * 32)
        wrong = self.run_identity(title) | {"head_sha": "0" * 40}
        for run, wait, reason in ((None, False, "id=missing"), (None, True, "id=missing"),
                                  (wrong, True, "head_sha=mismatch")):
            with self.subTest(wait=wait, reason=reason), patch.object(oidc, "github", return_value=run) as get, \
                    patch.object(oidc.time, "sleep") as sleep:
                with self.assertRaisesRegex(VerificationError, reason):
                    oidc.run_attempt(RUN, title, HEAD, batch=self.batch, await_identity=wait)
                self.assertEqual(get.call_count, 5 if wait else 1)
                self.assertEqual(sleep.call_count, get.call_count - 1)

    def test_login_only_title_matches_run_identity_without_intent(self):
        self.validate_title("login-only", "", self.workflow_title("login-only", ""))

    def test_publish_title_matches_run_identity_with_intent(self):
        intent = "0123456789abcdef0123456789abcdef"
        self.validate_title("publish", intent, self.workflow_title("publish", intent))

    def test_observed_login_only_title_with_trailing_space_is_rejected(self):
        # 2026-12-11，运行 48735614027/1 的 API 实际返回了末尾空格。
        with self.assertRaisesRegex(VerificationError, "display_title=mismatch"):
            self.validate_title("login-only", "", "Next major preview NuGet login-only ")
