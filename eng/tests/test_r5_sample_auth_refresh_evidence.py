"""用构造回执回归 SimpleTaskSystem 单侧离线核验。"""

from base64 import b64encode
from contextlib import redirect_stdout
from hashlib import sha1, sha256, sha512
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import r5_sample_auth_refresh_evidence as evidence
from r5_conf01_test_browser import browser_identity


RUN_ID = "20000101T000000Z-01234567"
PACKAGES = {"abp-ng2-module": "12.1.0", "abp-web-resources": "6.1.0"}


def write_bytes(path, data):
    path.write_bytes(data)
    return sha256(data).hexdigest()


def write_json(path, data):
    return write_bytes(path, (json.dumps(data, sort_keys=True) + "\n").encode())


def public_install(inputs):
    entries = []
    packages = {}
    for name, version in PACKAGES.items():
        filename = f"{name}-{version}.tgz"
        path = inputs / filename
        content = json.dumps({"name": name, "version": version}).encode()
        with tarfile.open(path, mode="w:gz") as archive:
            member = tarfile.TarInfo("package/package.json")
            member.size = len(content)
            archive.addfile(member, BytesIO(content))
        data = path.read_bytes()
        integrity = "sha512-" + b64encode(sha512(data).digest()).decode()
        entries.append(f'{name}@{version}:\n  version "{version}"\n'
                       f'  resolved "https://registry.npmjs.org/{name}/-/{filename}#{sha1(data).hexdigest()}"\n'
                       f"  integrity {integrity}\n")
        packages[name] = {"version": version, "sha256": sha256(data).hexdigest(), "integrity": integrity,
                          "files": {"package.json": sha256(content).hexdigest()}}

    return {
        "runId": RUN_ID,
        "lockSha256": write_bytes(inputs / "yarn.lock", "\n".join(entries).encode()),
        "packageJsonSha256": write_json(inputs / "package.json", {"dependencies": PACKAGES}),
        "clean": True,
        "angular": {"@angular/core": "19.2.1", "@angular/cli": "19.2.1", "@angular-devkit/build-angular": "19.2.1"},
        "packages": packages,
    }


def candidate_manifest(inputs, install):
    main = {"head": "1" * 40, "branch": "main", "files": {}, "untracked": [],
            "patchSha256": write_bytes(inputs / "main.patch", b"")}
    samples = {"head": "2" * 40, "branch": "master", "files": {}, "untracked": [],
               "patchSha256": write_bytes(inputs / "samples.patch", b"")}
    return {
        "runId": RUN_ID,
        "main": main,
        "samples": samples,
        "gitlink": samples["head"],
        "indexGitlink": samples["head"],
        "collectorSources": {
            "eng/r5_sample_auth_refresh_browser.py": sha256(b"fixture browser source").hexdigest(),
            "eng/r5_sample_auth_refresh_capture.py": sha256(b"fixture collector source").hexdigest(),
            "eng/r5_sample_auth_refresh_evidence.py": sha256(b"fixture evidence source").hexdigest(),
        },
        "usedSources": {
            "SimpleTaskSystem/angular/yarn.lock": install["lockSha256"],
            "SimpleTaskSystem/angular/package.json": install["packageJsonSha256"],
            "SimpleTaskSystem/angular/src/task-page.ts": sha256(b"fixture page source").hexdigest(),
            "SimpleTaskSystem/aspnet-core/src/TaskHost.cs": sha256(b"fixture host source").hexdigest(),
        },
    }


def observations(scripts):
    task_path = "/api/services/app/Task/GetTasks"
    return {
        "expiredBeforeQuery": True,
        "filterApplied": True,
        "observationMilliseconds": 1000,
        "initial": {"loginStatus": 200, "queryStatus": 200, "sameAccount": True, "expectedTask": True,
                    "pageTask": True, "completedTaskHidden": True},
        "receivedScripts": {name: {"status": 200, "sha256": digest} for name, digest in scripts.items()},
        "events": [
            {"kind": "filter-change"},
            {"kind": "query-subscribe"},
            {"kind": "request", "request": "r1", "method": "GET", "path": task_path,
             "authorization": "old", "allTasksFilter": True},
            {"kind": "response", "request": "r1", "status": 401},
            {"kind": "refresh-call"},
            {"kind": "request", "request": "r2", "method": "POST", "path": "/api/TokenAuth/Session/Refresh",
             "authorization": "none", "allTasksFilter": False},
            {"kind": "response", "request": "r2", "status": 200},
            {"kind": "refresh-true"},
            {"kind": "request", "request": "r3", "method": "GET", "path": task_path,
             "authorization": "different", "allTasksFilter": True},
            {"kind": "response", "request": "r3", "status": 200},
            {"kind": "query-next"},
            {"kind": "query-complete"},
            {"kind": "observation-end"},
        ],
        "counts": {"taskRequests": 2, "refreshRequests": 1, "refreshCalls": 1, "next": 1, "complete": 1, "error": 0},
        "otherTaskRequests": 0,
        "refresh": {"sameAccount": True, "newBearer": True},
        "retry": {"status": 200, "refreshedBearer": True, "expectedTask": True},
        "pageTask": True,
        "pageErrors": 0,
        "terminal": "complete",
    }


def original_report(inputs, install):
    ports = {"static": 21001, "host": 21002, "sql": 21003}
    scripts = {name: write_bytes(inputs / name, data) for name, data in {
        "main.abc.js": b"// fixture main\n", "scripts.def.js": b"// fixture scripts\n",
    }.items()}
    install_sha = write_json(inputs / "install.json", install)
    build = {
        "runId": RUN_ID, "configuration": "production", "installSha256": install_sha,
        "scripts": scripts, "files": scripts,
        "servedConfig": {"sha256": sha256(b"fixture site config").hexdigest(), "overrides": {
            "identitySessionRefreshEnabled": True, "appBaseUrl": f"https://localhost:{ports['static']}",
            "remoteServiceBaseUrl": f"https://localhost:{ports['host']}",
        }},
    }
    return {
        "format": "simple-task-system-auth-refresh-v1", "runId": RUN_ID, "side": "public",
        "execution": "observed", "inputsUnchanged": True, "runtimeFailureResult": "false",
        "unobserved": ["shared-false", "shared-error", "same-instance-cross-round-recovery"],
        "candidateSha256": write_json(inputs / "candidate.json", candidate_manifest(inputs, install)),
        "installSha256": install_sha,
        "buildSha256": write_json(inputs / "production.json", build),
        "observation": observations(scripts),
        "ports": ports,
        "steps": [{"name": name, "exitCode": 0, "argv": ["fixture", name], "cwd": "."} for name in (
            "node-version", "yarn-version", "yarn-frozen", "yarn-production", "dotnet-sdk", "dotnet-runtimes",
            "dotnet-build", "sql-run", "sql-port", "sql-image-id", "sample-migrator", "sql-seed", "certificate",
            "certificate-export", "sql-final", "sql-remove", "sql-remaining",
        )],
        "tools": {"node": "22.22.0", "yarn": "1.22.22", "dotnetRuntime": "8.0.22",
                  "nodeSha256": sha256(b"fixture node").hexdigest(),
                  "yarnEntrySha256": sha256(b"fixture yarn").hexdigest()},
        "browser": {**browser_identity(), "pid": 1001},
        "host": {"assemblySha256": write_bytes(inputs / "SimpleTaskSystem.Web.Host.dll", b"fixture host assembly"),
                 "readyStatus": 200, "runtimeHomeIsolated": True, "pid": 1002, "accessLifetimeSeconds": 15},
        "sql": {"image": "mcr.microsoft.com/mssql/server@sha256:" + "3" * 64, "imageId": "sha256:" + "4" * 64,
                "container": f"du-sts-{RUN_ID}", "database": "SimpleTaskSystemEvidence", "port": ports["sql"],
                "seededOwnTasks": 2, "sameTasksAfterRead": True},
        "cleanup": dict.fromkeys(("hostStopped", "browserContextClosed", "browserStopped", "staticThreadStopped",
                                  "sqlRemoved", "portsReleased", "tempRemoved"), True),
    }


class SampleAuthRefreshEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.inputs = Path(temp.name)
        self.report = self.inputs / "original.json"
        self.log = self.inputs / "run.log.json"
        install = public_install(self.inputs)
        self.original = original_report(self.inputs, install)
        # 仅在测试中绑定构造的冻结锁与微型归档。正式包摘要由真实原件重放覆盖。
        lock = install["lockSha256"]
        archives = {name: package["sha256"] for name, package in install["packages"].items()}
        fixed_inputs = patch.multiple(evidence, PUBLIC_LOCK=lock, LOCKS=evidence.LOCKS | {"public": lock},
                                      ARCHIVES=evidence.ARCHIVES | {"public": archives})
        fixed_inputs.start()
        self.addCleanup(fixed_inputs.stop)

    def write_receipt(self):
        digest = write_json(self.report, self.original)
        write_json(self.log, {"runId": RUN_ID, "side": "public", "original": "original.json", "originalSha256": digest})

    def replay_cli(self, side="public"):
        argv = ["r5_sample_auth_refresh_evidence.py", "--side", side,
                "--report", str(self.report), "--log", str(self.log)]
        stdout = StringIO()
        with patch.object(sys, "argv", argv), redirect_stdout(stdout):
            exit_code = evidence.main()
        return exit_code, json.loads(stdout.getvalue())

    def assert_rejected(self, reason, *, sha_verified, side="public"):
        exit_code, result = self.replay_cli(side)
        self.assertEqual(exit_code, 2)
        self.assertEqual(result["proof"], "rejected")
        self.assertEqual(result["sample"], "incomplete")
        self.assertEqual(result["reason"], reason)
        self.assertIs(result["sha256Verified"], sha_verified)
        self.assertEqual(result["sha256Source"], "run-log")

    def test_public_replay_accepts_complete_observation_using_run_log(self):
        self.write_receipt()
        exit_code, result = self.replay_cli()
        self.assertEqual(exit_code, 0)
        self.assertEqual(result, {
            "side": "public", "sample": "observed-passed", "proof": "passed", "sha256Verified": True,
            "sha256Source": "run-log", "runId": RUN_ID, "retryHttpStatus": 200, "pageShowsExpectedTasks": True,
            "callerTerminal": "complete", "resourceCleanup": "released",
            "unobserved": ["shared-false", "shared-error", "same-instance-cross-round-recovery"],
        })

    def test_replay_rejects_wrong_side_after_verifying_original_sha256(self):
        self.write_receipt()
        self.assert_rejected("所选侧与原件的包来源不符", sha_verified=True, side="pair")

    def test_replay_rejects_original_bytes_that_differ_from_run_log(self):
        self.write_receipt()
        with self.report.open("ab") as original:
            original.write(b"\n")
        self.assert_rejected("原件摘要失配", sha_verified=False)

    def test_replay_rejects_received_script_from_different_build_after_sha256(self):
        self.original["observation"]["receivedScripts"]["main.abc.js"]["sha256"] = sha256(b"another build").hexdigest()
        self.write_receipt()
        self.assert_rejected("实收脚本与该轮构建不一致", sha_verified=True)

    def test_replay_rejects_missing_original_subscription_terminal_after_sha256(self):
        self.original["observation"]["events"].remove({"kind": "query-complete"})
        self.write_receipt()
        self.assert_rejected("缺少调用方终态", sha_verified=True)
