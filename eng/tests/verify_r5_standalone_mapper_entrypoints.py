#!/usr/bin/env python3
"""用 D 批实物和正式命令离线验证独立引擎的托管入口。"""

import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import r5_oidc
from r2_packages import write_json
from r4_public_release import Dotnet, NuGet, SIGNATURE, timestamp
from rehearse_r5_standalone_mapper import Actions, Gallery, MOCK_SIGNATURE, PACKAGE
from verify import ROOT, read_json, require, sha256


BATCH = r5_oidc.STANDALONE_MAPPER
BATCH_SHA = r5_oidc.STANDALONE_MAPPER_INPUTS["batchSha256"]
WORKFLOW = ROOT / ".github/workflows" / BATCH.workflow
LOGIN_RUN = "7500"
DRAFT = "7400"
TAG_OBJECT = "c" * 40


class HostedActions(Actions):
    def do_dispatch(self, data):
        require(data["inputs"]["workflow_commit"] == self.release["workflowCommit"],
                "派发未指定获批准的工作流提交")
        response = super().do_dispatch(data)
        return {} if self.observed.get("lostDispatchResponse") else response

    def authorize(self, asset_id, label):
        _, run_id, ticket, login = label.split(":")
        run = self.runs[run_id]
        inputs = run["inputs"]
        intent = self.intent(inputs["archive"], ticket)
        require(intent["workflow"]["runId"] == run_id and inputs["asset_id"] == asset_id
                and login == inputs["login_run"], "运行尚未与持久化意向绑定")
        run["label"] = label
        self.save()
        return {"id": asset_id, "label": label}

    def github(self, endpoint, **kwargs):
        head, tag = self.release["workflowCommit"], self.release["tagCommit"]
        if endpoint == f"git/commits/{tag}":
            return {"sha": tag, "tree": {"sha": "d" * 40}}
        if endpoint == f"compare/{tag}...{head}?per_page=1":
            return {"status": self.observed.get("comparison", "ahead"), "merge_base_commit": {"sha": tag}}
        if endpoint == f"actions/workflows/{BATCH.workflow}/runs?branch=main&event=workflow_dispatch&head_sha={head}&per_page=100":
            runs = [{"id": run_id, "display_title": r5_oidc.run_title("publish", row["inputs"]["intent"], BATCH)}
                    for run_id, row in self.runs.items() if row["inputs"]["mode"] == "publish"]
            return {"total_count": len(runs), "workflow_runs": runs}
        if kwargs.get("download") and self.observed.get("downloadWrongBytes"):
            self.observed["download"] = b"wrong draft bytes"
        result = super().github(endpoint, **kwargs)
        if endpoint == f"actions/runs/{LOGIN_RUN}/attempts/1":
            result["status"] = "completed" if self.runs[LOGIN_RUN]["conclusion"] else "in_progress"
            result["conclusion"] = self.runs[LOGIN_RUN]["conclusion"]
        if endpoint.endswith("/jobs"):
            run = self.runs[endpoint.split("/")[2]]
            for step in result["jobs"][0]["steps"]:
                step["conclusion"] = run["steps"].get(step["name"], "skipped")
            result["jobs"][0]["steps"].append(
                {"name": r5_oidc.PREPARE_STEP, "conclusion": run["steps"].get(r5_oidc.PREPARE_STEP, "skipped")})
        return result


def install_external_stubs(case):
    config = read_json(case / "fixture.json")
    manifest = read_json(Path(config["manifest"]))
    manifest["symbolDisposition"] = {
        name: {"upload": row["symbols"], "targets": row["targets"]} for name, row in manifest["packages"].items()
    }
    gallery = Gallery(case, manifest)
    actions = HostedActions(Path(config["batch"]), case, config["inputs"], BATCH, gallery, config["faults"], None)
    r5_oidc.time.sleep = lambda seconds: None
    NuGet.get = lambda self, *args, **kwargs: gallery.get(*args, **kwargs)
    NuGet.owners = lambda self, name: gallery.owners(name)
    NuGet.certificates = lambda self, work: {"离线证书替身"}

    def signature(self, package, fingerprints, directory):
        require(fingerprints == {"离线证书替身"}, "签名校验未取得证书输入")
        with ZipFile(package) as signed:
            require(signed.read(SIGNATURE) == MOCK_SIGNATURE, "缺少模拟仓库签名")
        log = directory / "signature.log"
        log.write_bytes(MOCK_SIGNATURE + b"\n")
        return {"owners": [Gallery.owner], "logSha256": sha256(log), "source": "local simulation"}

    Dotnet.signature = signature
    real_run = subprocess.run

    def run(command, *args, **kwargs):
        if command[0] == "gh":
            method = command[command.index("--method") + 1]
            endpoint = command[command.index("X-GitHub-Api-Version: 2026-03-10") + 1]
            prefix = f"repos/{r5_oidc.REPO}/"
            require(endpoint.startswith(prefix), "GitHub CLI 调用了其他仓库")
            data = json.loads(kwargs["input"]) if kwargs.get("input") else None
            output = kwargs.get("stdout")
            download = Path(output.name) if hasattr(output, "name") else None
            result = actions.github(endpoint.removeprefix(prefix), method=method, data=data, download=download)
            body = b"" if download else json.dumps(result).encode()
            if "--include" in command:
                body = b"HTTP/2.0 200\r\nContent-Type: application/json\r\n\r\n" + body
            return subprocess.CompletedProcess(command, 0, body)
        if command[:3] != ["dotnet", "nuget", "push"]:
            return real_run(command, *args, **kwargs)
        source = Path(command[3])
        inputs = actions.runs[os.environ["GITHUB_RUN_ID"]]["inputs"]
        intent = actions.intent(inputs["archive"], inputs["intent"])
        require(command[4:6] == ["--source", r5_oidc.NUGET_SOURCE]
                and source.name == inputs["archive"]
                and ("--no-symbols" in command) == (intent["kind"] == "main"),
                "必须按归档种类向正式源单件提交")
        gallery.receive(source, intent, None)
        endpoint = "package" if intent["kind"] == "main" else "symbolpackage"
        url = "https://www.nuget.org/api/v2/" + endpoint
        return subprocess.CompletedProcess(command, 0, f"PUT {url}\nCreated {url} 10ms\n")

    subprocess.run = run


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        self.case = self.output / self._testMethodName
        self.case.mkdir()
        self.queue = self.case / "release.json"
        self.progress = self.case / "progress.json"
        self.runs = self.case / "simulated-runs.json"
        self.fixture = self.case / "fixture.json"
        self.index = 0
        self.faults = {}
        self.config = {"manifest": str(self.queue), "batch": str(self.batch), "faults": self.faults,
                       "inputs": {"simulatedRelease": {
                           "repository": r5_oidc.REPO, "workflowCommit": self.head, "tagCommit": self.target,
                           "tag": BATCH.tag, "tagObject": TAG_OBJECT, "environment": self.job["environment"],
                           "branch": "main", "productionGitlinks": r5_oidc.HOSTED_GITLINKS[BATCH.workflow],
                           "draftId": DRAFT, "loginRun": LOGIN_RUN, "assetIds": {"main": "7401", "symbols": "7402"},
                       }, "archives": read_json(self.batch / "manifest.json")["archives"]}}
        write_json(self.fixture, self.config)
        self.env = os.environ | {
            "PYTHONPATH": os.pathsep.join((str(self.output), str(ROOT / "eng/tests"), str(ROOT / "eng"))),
            "R5_OFFLINE_FIXTURE": str(self.case),
        }
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "NUGET_API_KEY", "NUGET_SYMBOL_API_KEY"):
            self.env.pop(key, None)
        self.cli("manifest", initial=True)
        self.digest = sha256(self.queue)

    def invoke(self, command, code, *, extra=None, cwd=None, contains=None, fixture=True):
        self.index += 1
        stem = self.case / f"{self.index:02d}"
        workdir = cwd or self.case
        env = self.env | (extra or {})
        if not fixture:
            env.pop("R5_OFFLINE_FIXTURE")
        started = timestamp()
        response = subprocess.run(command, cwd=workdir, env=env, text=True, capture_output=True, timeout=150)
        stem.with_suffix(".out").write_text(response.stdout, encoding="utf-8")
        stem.with_suffix(".err").write_text(response.stderr, encoding="utf-8")
        write_json(stem.with_suffix(".json"), {
            "argv": list(map(str, command)), "cwd": str(workdir), "startedUtc": started, "endedUtc": timestamp(),
            "exitCode": response.returncode, "expectedExitCode": code,
        })
        self.assertEqual(code, response.returncode, response.stdout + response.stderr)
        if contains:
            self.assertIn(contains, response.stdout + response.stderr)
        return response

    def cli(self, verb, *arguments, code=0, contains=None, initial=False, root=None, batch_sha=BATCH_SHA):
        command = [sys.executable, "-B", ROOT / "eng/r5_public_release.py", "--standalone-mapper",
                   "--batch-root", root or self.batch, "--batch-sha256", batch_sha, "--manifest", self.queue]
        if not initial:
            command.extend(("--manifest-sha256", self.digest, "--work", self.case))
        return self.invoke([*command, verb, *arguments], code, contains=contains, fixture=not initial)

    def receipt(self, verb, *args, code=0, contains=None, kind="main"):
        return self.cli(verb, "--kind", kind, "--package", PACKAGE, *args, code=code, contains=contains)

    def fault(self, **changes):
        self.faults.clear()
        self.faults.update(changes)
        write_json(self.fixture, self.config)

    def upload(self, kind, *, code=0, contains=None, target=None):
        target = target or self.target
        archive = self.config["inputs"]["archives"][kind]
        approval = self.case / f"approve-{kind}.json"
        write_json(approval, {"repository": r5_oidc.REPO, "publisher": r5_oidc.OWNER, "batchSha256": BATCH_SHA,
                             "manifestSha256": self.digest, "package": PACKAGE, "version": "14.0.2", "kind": kind,
                             "uploadSha256": archive["sha256"], "draftId": DRAFT, "loginRun": LOGIN_RUN,
                             "workflowCommit": self.head, "tagCommit": target, "approvedBy": "offline-fixture",
                             "reference": "仅供本地模拟"})
        return self.receipt("upload", "--owner", r5_oidc.OWNER, "--oidc", DRAFT, LOGIN_RUN,
                            "--workflow-commit", self.head, "--tag-commit", target,
                            "--approval", approval, sha256(approval), kind=kind, code=code, contains=contains)

    def run_workflow(self, mode, run_id, *, fault=None, error=None, env_override=None):
        runs = read_json(self.runs) if self.runs.exists() else {}
        if mode == "login-only":
            self.assertNotIn(run_id, runs)
            runs[run_id] = {"inputs": {"mode": mode, "workflow_commit": self.head}, "status": "in_progress",
                            "conclusion": None}
            write_json(self.runs, runs)
        row = runs[run_id]
        inputs = row["inputs"]
        temp = self.case / f"runner-{run_id}"
        temp.mkdir()
        env = {
            "GITHUB_REPOSITORY": r5_oidc.REPO, "GITHUB_REF": "refs/heads/main", "GITHUB_WORKFLOW_SHA": self.head,
            "GITHUB_WORKFLOW_REF": f"{r5_oidc.REPO}/.github/workflows/{BATCH.workflow}@refs/heads/main",
            "GITHUB_SHA": self.head, "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_RUN_ID": run_id, "RUNNER_TEMP": str(temp),
        }
        for variable, expression in self.job["env"].items():
            env[variable] = inputs.get(expression.removeprefix("${{ inputs.").removesuffix(" }}"), "")
        env.update(env_override or {})
        steps = {}
        failed = False
        oidc = False
        for step in self.job["steps"]:
            name = step["name"]
            if failed or (step.get("if") == "inputs.mode == 'publish'" and mode != "publish"):
                steps[name] = "skipped"
            elif step.get("uses", "").startswith("NuGet/login@"):
                self.assertEqual(r5_oidc.OWNER, step["with"]["user"])
                env.update(NUGET_API_KEY="offline-fixture", NUGET_SYMBOL_API_KEY="offline-fixture")
                oidc = True
                steps[name] = "success"
            elif "run" in step:
                if name == r5_oidc.PUSH_STEP and fault:
                    steps[name] = fault
                    failed = True
                    continue
                failed = bool(error and name == error[0])
                self.invoke(["sh", "-ec", step["run"]], int(failed), extra=env, cwd=self.checkout,
                            contains=error[1] if failed else None)
                steps[name] = "failure" if failed else "success"
            else:
                self.assertTrue(step["uses"].startswith(("actions/checkout@", "actions/setup-dotnet@")))
                steps[name] = "success"
        row.update(steps=steps, status="completed", conclusion="failure" if failed else "success",
                   push=steps[r5_oidc.PUSH_STEP], exchangedTestCredential=oidc)
        write_json(self.runs, runs)
        return row

    def login(self):
        result = self.run_workflow("login-only", LOGIN_RUN)
        self.assertEqual("skipped", result["push"])
        self.assertTrue(result["exchangedTestCredential"])
        receipt = self.cli("login-receipt", "--login-run", LOGIN_RUN, "--workflow-commit", self.head)
        self.assertEqual(self.head, json.loads(receipt.stdout)["workflowCommit"])
        self.counts([])
        return result

    def counts(self, expected):
        log = self.case / "gallery/receive-attempts.jsonl"
        rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        self.assertEqual(expected, [row["kind"] for row in rows])
        for row in rows:
            self.assertEqual(self.config["inputs"]["archives"][row["kind"]]["sha256"], row["sha256"])
        write_json(self.case / "counts.json", {"simulatedSends": expected, "externalWrites": 0})

    def intent(self, kind):
        return read_json(self.progress)["uploadIntents"][f"{kind}/{PACKAGE}"][-1]

    def run_publish(self, kind, **options):
        return self.run_workflow("publish", self.intent(kind)["workflow"]["runId"], **options)

    def index_item(self, kind, mode="matching"):
        manifest = read_json(self.queue)
        manifest["symbolDisposition"] = {}
        Gallery(self.case, manifest).index(kind, PACKAGE, mode)

    def test_login_only_and_main_then_symbols_with_signed_readback(self):
        self.login()
        queue = json.loads(self.cli("queue").stdout)
        self.assertEqual([PACKAGE], queue["uploadOrder"])
        self.assertEqual(list(BATCH.archives), queue["archiveUploadOrder"])
        draft = json.loads(self.cli("check-draft", "--draft-id", DRAFT, "--tag-commit", self.target,
                                    "--workflow-commit", self.head).stdout)
        self.assertEqual(BATCH.archives, {name: row["downloadSha256"] for name, row in draft["assets"].items()})
        for kind, sends in (("main", ["main"]), ("symbols", ["main", "symbols"])):
            self.upload(kind)
            self.run_publish(kind)
            self.receipt("workflow-receipt", kind=kind)
            self.index_item(kind)
            options = ["--main-only"] if kind == "main" else []
            self.cli("verify", "--package", PACKAGE, *options)
            self.counts(sends)

    def test_rejects_old_batch_wrong_archives_and_extra_draft_asset(self):
        self.cli("manifest", initial=True, batch_sha=r5_oidc.BATCH_SHA, code=1, contains="D 批")
        changed = self.case / "changed-batch"
        shutil.copytree(self.batch, changed, copy_function=shutil.copyfile)
        row = self.config["inputs"]["archives"]["main"]
        path = changed / row["path"]
        data = path.read_bytes()
        path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        self.cli("manifest", initial=True, root=changed, code=1, contains="SHA-256")
        self.login()
        assets = [{"name": row["name"], "id": str(7401 + index), "size": row["size"],
                   "state": "uploaded", "digest": "sha256:" + row["sha256"]}
                  for index, row in enumerate(self.config["inputs"]["archives"].values())]
        self.fault(assets=[assets[0] | {"digest": "sha256:" + "0" * 64}, assets[1]])
        self.upload("main", code=1, contains="SHA-256")
        self.fault(assets=[*assets, assets[1] | {"name": "other.nupkg", "id": "7403"}])
        self.upload("main", code=1, contains="恰好包含 2 份")
        self.counts([])

    def test_rejects_wrong_workflow_path_commit_and_tag(self):
        self.run_workflow("login-only", "7499", env_override={"GITHUB_WORKFLOW_SHA": self.target},
                          error=(r5_oidc.HEAD_STEP, "工作流文件的提交"))
        self.assertFalse(read_json(self.runs)["7499"]["exchangedTestCredential"])
        self.login()
        self.fault(workflowPath=".github/workflows/publish-r5-mapping.yml")
        self.upload("main", code=1, contains="path=mismatch")
        self.fault(productionGitlinks={"AutoMapper": "0" * 40})
        self.upload("main", code=1, contains="生产 gitlink 与冻结批次不符")
        self.fault()
        self.upload("main", code=1, target=self.head, contains="未指向已核定")
        self.fault(comparison="diverged")
        self.upload("main", code=1, contains="未接入")
        self.counts([])

    def test_rejects_symbols_before_signed_main_and_signed_member_conflict(self):
        self.login()
        self.upload("symbols", code=2, contains='"ready": false')
        self.counts([])
        self.upload("main")
        self.run_publish("main")
        self.receipt("workflow-receipt")
        self.index_item("main", "mismatch")
        self.upload("symbols", code=2, contains='"main": "failed"')
        self.counts(["main"])

    def test_accepted_without_local_receipt_waits_for_each_index_without_retransmission(self):
        self.login()
        for kind, sends in (("main", ["main"]), ("symbols", ["main", "symbols"])):
            self.upload(kind)
            self.run_publish(kind)
            self.assertFalse((self.case / self.intent(kind)["receipt"]).exists())
            self.upload(kind, code=2, contains='"ready": false')
            self.receipt("workflow-receipt", kind=kind)
            self.upload(kind, code=2, contains='"ready": false')
            options = ["--main-only"] if kind == "main" else []
            self.cli("verify", *options, code=2, contains="pending")
            self.index_item(kind)
            self.cli("verify", *options, contains="verified")
            self.upload(kind, code=2, contains='"ready": false')
            self.assertIn("accepted", self.intent(kind)["result"]["outcome"])
            self.counts(sends)

    def test_runner_rejects_changed_download_before_exchange(self):
        self.login()
        self.upload("main")
        self.fault(downloadWrongBytes=True)
        row = self.run_publish("main", error=(r5_oidc.PREPARE_STEP, "下载件 SHA-256 不匹配"))
        self.assertFalse(row["exchangedTestCredential"])
        self.counts([])

    def test_skipped_and_unclear_upload_keep_original_intent(self):
        self.login()
        self.upload("main")
        self.run_publish("main", fault="skipped")
        self.upload("main", code=2)
        self.receipt("workflow-receipt", code=2)
        original = self.intent("main")
        receipt = self.case / original["receipt"]
        self.assertEqual("push-skipped", read_json(receipt)["phase"])
        self.upload("main", code=2)
        self.counts([])
        self.receipt("resolve", "--receipt", receipt.name, "--outcome", "not-accepted", "--evidence", receipt)
        self.upload("main")
        self.assertNotEqual(original["workflow"]["runId"], self.intent("main")["workflow"]["runId"])
        self.run_publish("main", fault="failure")
        self.receipt("workflow-receipt", code=1, contains="无法确定 NuGet 是否受理")
        self.upload("main", code=2)
        self.counts([])

    def test_lost_dispatch_response_only_recovers_the_original_run(self):
        self.login()
        self.fault(lostDispatchResponse=True)
        self.upload("main", code=1, contains="需要 GitHub 数字 ID")
        self.assertNotIn("runId", self.intent("main")["workflow"])
        self.upload("main", code=2)
        self.receipt("workflow-receipt", code=1, contains="运行仍未结束")
        self.run_publish("main", error=(r5_oidc.PREPARE_STEP, "草稿附件未获当前 GitHub 运行的单次放行"))
        self.receipt("workflow-receipt", code=2)
        self.upload("main", code=2)
        self.assertEqual(2, len(read_json(self.runs)))  # 仅登录及原派发各一次。
        self.counts([])

    def tearDown(self):
        if self.runs.exists():
            runs = read_json(self.runs)
            self.assertTrue(all(row["status"] == "completed" for row in runs.values()), runs)
        with (self.case / "progress.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)


def fixture_checkout(output):
    checkout = output / "fixture-repository"
    workflow = checkout / WORKFLOW.relative_to(ROOT)
    workflow.parent.mkdir(parents=True)
    shutil.copyfile(WORKFLOW, workflow)
    shutil.copytree(ROOT / "eng", checkout / "eng", ignore=shutil.ignore_patterns("__pycache__"))
    env = os.environ | {
        "GIT_AUTHOR_NAME": "R5 offline fixture", "GIT_AUTHOR_EMAIL": "offline@example.invalid",
        "GIT_COMMITTER_NAME": "R5 offline fixture", "GIT_COMMITTER_EMAIL": "offline@example.invalid",
        "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    }

    def git(*args):
        return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=checkout, env=env,
                                       text=True).strip()

    git("init", "--quiet", "--initial-branch=main")
    engine = r5_oidc.HOSTED_GITLINKS[BATCH.workflow]["AutoMapper"]
    git("update-index", "--add", "--cacheinfo", f"160000,{engine},AutoMapper")
    git("commit", "--quiet", "-m", "离线模拟协调提交")
    target = git("rev-parse", "HEAD")
    git("add", ".github/workflows", "eng")
    git("commit", "--quiet", "-m", "离线模拟工作流提交")
    return checkout, target, git("rev-parse", "HEAD")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args, unit_args = parser.parse_known_args()
    output = args.evidence.resolve()
    output.mkdir()
    workflow = json.loads(subprocess.check_output(
        ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.load_file(ARGV.fetch(0)))", WORKFLOW], text=True))
    # Ruby YAML 按 YAML 1.1 解析 on 键，故返回 JSON 的 true 字符串。
    triggers = workflow.get("on", workflow.get("true"))
    require(triggers.keys() == {"workflow_dispatch"}, "工作流只能手动触发")
    job = workflow["jobs"][r5_oidc.JOB]
    require(job["environment"] == "nuget-r5" and job["permissions"]["id-token"] == "write"
            and workflow["concurrency"] == {"group": "nuget-r5", "cancel-in-progress": False},
            "工作流上传环境或并发保护变化")
    require([step["run"] for step in job["steps"] if "run" in step] == [
        "python3 -B eng/r5_oidc.py standalone-mapper check-head",
        "python3 -B eng/r5_oidc.py standalone-mapper prepare",
        'test -n "$NUGET_API_KEY"',
        "python3 -B eng/r5_oidc.py standalone-mapper push",
    ], "离线验证必须使用生产工作流的入口")
    (output / "sitecustomize.py").write_text(
        'import os, traceback\n'
        'if os.getenv("R5_OFFLINE_FIXTURE"):\n'
        '    try:\n'
        '        from pathlib import Path\n'
        '        from verify_r5_standalone_mapper_entrypoints import install_external_stubs\n'
        '        install_external_stubs(Path(os.environ["R5_OFFLINE_FIXTURE"]))\n'
        '    except Exception:\n'
        '        traceback.print_exc()\n'
        '        os._exit(97)\n', encoding="utf-8")
    checkout, target, head = fixture_checkout(output)
    write_json(output / "fixture-commits.json", {"tagCommit": target, "workflowCommit": head,
                                                 "workflowPath": str(WORKFLOW)})
    EntrypointTests.output, EntrypointTests.batch = output, args.batch.resolve()
    EntrypointTests.job, EntrypointTests.checkout = job, checkout
    EntrypointTests.target, EntrypointTests.head = target, head
    unittest.main(argv=[sys.argv[0], *unit_args])


if __name__ == "__main__":
    main()
