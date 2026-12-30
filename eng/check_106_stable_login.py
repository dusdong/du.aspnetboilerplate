#!/usr/bin/env python3
"""在托管登录前后只读核对 10.6 稳定候选的工作流和提交。"""

import json
import os
from pathlib import Path
import subprocess
import sys

import r5_oidc as oidc
from verify import ROOT, VerificationError, read_json, require


MODE = "stable-login-only"
SCOPE = "stable-106-successor"
WORKFLOW = ".github/workflows/publish-next-major-preview.yml"
# 取自发行仓 17a55995fd8d6978f9646a7fd98a5858d3e5179b。托管浅检出无需访问历史。
GITLINKS = {
    "AutoMapper": "a084842a6e2403472925dea9ece05c3012b6ac5a",
    "AutoMapper.Collection": "90e6ec340acfae283c1d532e40ea7284f63b935f",
    "abp-ng2-module": "858d266a6f0d2cbd598f6e6358aef7f836a88fb6",
    "abp-web-resources": "991de35cc794041c3e8913f5c3f7bdc5a414ab17",
    "aspnetboilerplate": "9ef84628b87b93579accc0766de9cf542bc49cd8",
    "aspnetboilerplate-samples": "15a5c00281d8478533ec45e46c6d5fba010cb63f",
    "module-zero-core-template": "91dffff659ce485207874b7f74af7e726d79d412",
}
EXECUTION_GITLINKS = GITLINKS | {"aspnetboilerplate": "a910ecf9719ae91bbc538d534ad225432159e0bc"}


def check_main(head):
    head = oidc.commit_sha(head)
    ref = oidc.github("git/ref/heads/main")["object"]
    require(ref["type"] == "commit" and ref["sha"] == head, "远端 main 与核准提交不符")
    oidc.check_gitlinks(head, expected=EXECUTION_GITLINKS)
    return head


def check_head():
    env = os.environ
    require(env["GITHUB_REPOSITORY"] == oidc.REPO and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
            and env["GITHUB_JOB"] == MODE
            and env["GITHUB_WORKFLOW_REF"] == f"{oidc.REPO}/{WORKFLOW}@refs/heads/main",
            "仅允许登记工作流在 main 首次手动运行稳定版仅登录作业")
    run_id = oidc.github_id(env["GITHUB_RUN_ID"])
    inputs = read_json(Path(env["GITHUB_EVENT_PATH"]))["inputs"]
    require(isinstance(inputs, dict) and inputs.get("mode") == MODE
            and all(value == "" for key, value in inputs.items() if key not in ("mode", "workflow_commit", "archive")),
            "稳定版仅登录不接受上传参数")
    archive = inputs.get("archive", "")
    if archive.startswith(SCOPE + "/"):
        from release_hosted import scope_input
        require(env.get("GITHUB_ACTOR") == env.get("GITHUB_TRIGGERING_ACTOR") == oidc.OWNER,
                "后继登录操作者不符")
        scope_input(archive)
    elif archive:
        from publish_106_stable import Release
        require(Release().item(archive)["sequence"] in (10, 11, 12), "仅限三件定稿逐件登录")
    head = oidc.commit_sha(inputs.get("workflow_commit"))
    require(env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == head
            and subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() == head,
            "运行、工作流或检出提交与核准提交不符")
    check_main(head)
    return {**({"archive": archive} if archive else {}), "runId": run_id, "runAttempt": 1, "workflow": WORKFLOW, "workflowCommit": head,
            "gitlinks": EXECUTION_GITLINKS, "productionGitlinks": GITLINKS}


if __name__ == "__main__":
    try:
        print(json.dumps(check_head()))
    except (VerificationError, KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"稳定版仅登录核对失败：{error}")
