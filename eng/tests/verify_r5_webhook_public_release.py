"""用实际冻结件和隔离服务复验 Webhook 发行公开入口。"""

import argparse
from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import r5_oidc as oidc
import r5_public_release as release
from r4_public_release import GALLERY, SIGNATURE, SYMBOLS
from verify import read_json, sha256


CORE = "Du.Abp"
WEB = "Du.Abp.AspNetCore"
HEAD = "a" * 40
TAG = "b" * 40
TAG_OBJECT = "c" * 40
TREE = "d" * 40
DRAFT, LOGIN = "700", "900"
BATCH = oidc.WEBHOOK


class HostedRelease(unittest.TestCase):
    def setUp(self):
        self.case = self.evidence / self._testMethodName
        self.case.mkdir()
        self.work = self.case / "progress"
        self.path = self.case / "release.json"
        self.frozen = read_json(self.batch / "manifest.json")
        self.state = self.work / "progress.json"
        self.runs, self.labels, self.accepted, self.dispatches = {}, {}, {}, []
        self.public, self.symbols = {}, {}
        self.mode = ""
        self.assets = {name: str(index) for index, name in enumerate(BATCH.archives, 801)}
        self.calls = []
        self.assertEqual(self.cli("manifest"), 0)
        self.manifest = read_json(self.path)
        self.digest = sha256(self.path)
        self.assertEqual(self.digest, oidc.WEBHOOK_INPUTS["manifestSha256"])
        self.addCleanup(self.save_calls)

    def save_calls(self):
        (self.case / "external-calls.json").write_text(json.dumps(self.calls, indent=2) + "\n")

    def cli(self, *args):
        prefix = ["r5_public_release.py", "--webhook", "--batch-root", str(self.batch),
                  "--batch-sha256", oidc.WEBHOOK_BATCH_SHA, "--manifest", str(self.path),
                  "--manifest-sha256", oidc.WEBHOOK_INPUTS["manifestSha256"], "--work", str(self.work)]
        with (patch.object(sys, "argv", [*prefix, *args]), patch.object(oidc, "github", self.github),
              patch.object(oidc.time, "sleep"), patch.object(release, "NuGet", return_value=self),
              patch.object(release, "Dotnet", return_value=self)):
            return release.main()

    def github(self, endpoint, *, method="GET", data=None, download=None, **kwargs):
        self.calls.append([method, endpoint, data])
        match endpoint.split("/"):
            case ["git", "ref", "heads", "main"]:
                return {"object": {"sha": HEAD}}
            case ["git", "ref", "tags", "v10.5.4"]:
                return {"object": {"type": "tag", "sha": TAG_OBJECT}}
            case ["git", "tags", _]:
                return {"tag": BATCH.tag, "object": {"type": "commit", "sha": TAG}}
            case ["git", "commits", commit]:
                return {"sha": commit, "tree": {"sha": TREE}}
            case ["git", "trees", _]:
                return {"sha": TREE, "truncated": False, "tree": [
                    {"type": "commit", "mode": "160000", "path": name, "sha": commit}
                    for name, commit in oidc.HOSTED_GITLINKS[BATCH.workflow].items()]}
            case ["releases", draft] if draft == DRAFT:
                rows = [{"name": name, "id": asset, "state": "uploaded", "digest": f"sha256:{BATCH.archives[name]}",
                         "size": oidc.WEBHOOK_INPUTS["archives"][name]["length"], "label": self.labels.get(asset)}
                        for name, asset in self.assets.items()]
                if self.mode == "extra":
                    rows.append({"name": "extra"})
                if self.mode == "digest":
                    rows[0]["digest"] = "sha256:" + "0" * 64
                return {"id": DRAFT, "tag_name": BATCH.tag, "draft": True, "assets": rows}
            case ["releases", "assets", asset]:
                if method == "PATCH":
                    _, run, nonce, _ = data["label"].split(":")
                    state = read_json(self.state)
                    self.assertTrue(any(row[-1]["workflow"]["runId"] == run and nonce in row[-1]["receipt"]
                                        for row in state["uploadIntents"].values()))
                    self.labels[asset] = data["label"]
                    return {"id": asset, **data}
                archive, = (name for name, identity in self.assets.items() if identity == asset)
                path, = self.batch.glob(f"*/{archive}")
                download.write_bytes(b"wrong" if self.mode == "content" else path.read_bytes())
            case ["actions", "workflows", _, "dispatches"]:
                inputs = data["inputs"]
                self.assertEqual(inputs["workflow_commit"], HEAD)
                state = read_json(self.state)
                self.assertTrue(any(inputs["intent"] in row[-1]["receipt"] and "runId" not in row[-1]["workflow"]
                                    for row in state["uploadIntents"].values()))
                run = str(901 + len(self.runs))
                self.runs[run] = inputs
                self.dispatches.append(run)
                if self.mode == "unbound":
                    raise OSError("模拟 GitHub 已接收但本地未拿到派发响应")
                return {"workflow_run_id": run}
            case ["actions", "workflows", _, listing] if listing.startswith("runs?"):
                return {"total_count": len(self.runs), "workflow_runs": [
                    {"id": run, "display_title": oidc.run_title("publish", inputs["intent"], BATCH)}
                    for run, inputs in self.runs.items()]}
            case ["actions", "runs", run, "attempts", "1", *rest]:
                published = run != LOGIN
                if rest:
                    return {"jobs": [{"name": "publish", "status": "completed", "steps": [
                        {"name": oidc.HEAD_STEP, "conclusion": "success"},
                        {"name": oidc.CHECK_STEP, "conclusion": "success"},
                        {"name": oidc.PUSH_STEP, "conclusion": (
                            "success" if run in self.accepted else "failure" if self.mode == "ambiguous" else "skipped")},
                    ]}]}
                return {"id": run, "run_attempt": 2 if self.mode == "attempt" and published else 1,
                        "event": "workflow_dispatch", "head_branch": "main",
                        "path": f".github/workflows/{BATCH.workflow}", "head_sha": HEAD,
                        "display_title": oidc.run_title("publish" if published else "login-only",
                                                      self.runs[run]["intent"] if published else "", BATCH),
                        "repository": {"full_name": oidc.REPO}, "head_repository": {"full_name": oidc.REPO},
                        "status": "completed", "conclusion": "success"}
            case _:
                raise AssertionError(endpoint)

    def get(self, url, headers=None):
        self.calls.append(["GET NuGet", url])
        for name, row in self.manifest["carried"].items():
            if url == row["publicEvidence"]["downloadUrl"]:
                return {"httpStatus": 200}, (self.batch / row["archive"]["path"]).read_bytes()
        data = (self.symbols if url.startswith(SYMBOLS) else self.public).get(url)
        return ({"httpStatus": 200}, data) if data is not None else ({"httpStatus": 404}, b"")

    def owners(self, name):
        return {"owners": [oidc.OWNER]}

    def certificates(self, work):
        return set()

    def signature(self, package, certificates, directory):
        original = next((row["main"]["signature"] for name, row in self.frozen["packages"].items()
                         if row["kind"] == "public-carry" and package.name.startswith(name + ".")), {})
        log = directory / "signature.log"
        log.write_text("隔离仓库签名替身\n")
        return {"repository": oidc.NUGET_SOURCE,
                "certificateSha256": original.get("certificateSha256", "a" * 64),
                "owners": [oidc.OWNER], "logSha256": sha256(log)}

    def symbol(self, directory, dll, pdb=None):
        return next(row["debug"] for pkg in self.manifest["packages"].values() for row in pkg["targets"].values()
                    if row["dllSha256"] == sha256(dll))

    def approval(self, kind, name, **changed):
        row = self.manifest["packages"][name]
        archive = row["archive"] if kind == "main" else row["symbols"]
        path = self.case / f"approval-{kind}-{name}.json"
        proof = {"repository": oidc.REPO, "publisher": oidc.OWNER, "batchSha256": oidc.WEBHOOK_BATCH_SHA,
                 "manifestSha256": self.digest, "kind": kind, "package": name, "version": row["version"],
                 "uploadSha256": archive["sha256"], "workflowCommit": HEAD, "tagCommit": TAG, "draftId": DRAFT,
                 "loginRun": LOGIN, "approvedBy": "test-owner", "reference": "isolated-test"} | changed
        path.write_text(json.dumps(proof))
        return str(path), sha256(path)

    def upload(self, kind, name, proof=None):
        return self.cli("upload", "--kind", kind, "--package", name, "--owner", oidc.OWNER, "--oidc", DRAFT, LOGIN,
                        "--tag-commit", TAG, "--workflow-commit", HEAD, "--approval", *(proof or self.approval(kind, name)))

    def receipt(self, kind, name):
        return self.cli("workflow-receipt", "--kind", kind, "--package", name)

    def expose(self, kind, name, *, wrong=False):
        row = self.manifest["packages"][name]
        if kind == "main":
            if wrong == "old":
                historical = self.frozen["packages"][name]["publicBaseline"]["file"]
                self.public[f"{GALLERY}/{name}/{row['version']}"] = (self.batch / historical).read_bytes()
                return
            data = BytesIO()
            with (ZipFile(self.batch / row["archive"]["path"]) as frozen, ZipFile(data, "w") as signed):
                for item in frozen.namelist():
                    signed.writestr(item, b"wrong" if wrong and item.endswith(".nuspec") else frozen.read(item))
                signed.writestr(SIGNATURE, b"test-signature")
            self.public[f"{GALLERY}/{name}/{row['version']}"] = data.getvalue()
        else:
            with ZipFile(self.batch / row["symbols"]["path"]) as frozen:
                for target in row["targets"].values():
                    debug = target["debug"]
                    key = debug["name"].lower()
                    self.symbols[f"{SYMBOLS}/{key}/{debug['guid'].lower()}FFFFFFFF/{key}"] = frozen.read(target["pdb"])

    @contextmanager
    def runner(self, run):
        from os import environ
        inputs = self.runs[run]
        temp = self.case / ("runner-" + run)
        temp.mkdir()
        env = {"GITHUB_REPOSITORY": oidc.REPO, "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
               "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ID": run, "GITHUB_SHA": HEAD,
               "GITHUB_WORKFLOW_REF": f"{oidc.REPO}/.github/workflows/{BATCH.workflow}@refs/heads/main",
               "RUNNER_TEMP": str(temp), "NUGET_API_KEY": "stub", "NUGET_SYMBOL_API_KEY": "stub"}
        env.update(("R5_" + key.upper(), value) for key, value in inputs.items() if key != "mode")
        with (patch.dict(environ, env, clear=True), patch.object(oidc, "github", self.github),
              patch.object(oidc.time, "sleep"), patch.object(oidc.subprocess, "run") as dotnet):
            dotnet.return_value.returncode = 0
            dotnet.return_value.stdout = ""
            yield dotnet

    def test_authorization_sha_and_draft_are_checked_before_dispatch(self):
        self.assertEqual(self.upload("main", CORE, self.approval("main", CORE, version="10.5.3")), 1)
        for mode in ("extra", "digest", "content"):
            self.mode = mode
            self.assertEqual(self.cli("check-draft", "--tag-commit", TAG, "--draft-id", DRAFT), 1)
        self.mode = ""
        self.assertEqual(self.cli("check-draft", "--tag-commit", TAG, "--draft-id", DRAFT), 0)
        self.assertEqual(self.dispatches, [])

    def test_both_target_groups_require_signed_selected_upstream(self):
        self.assertEqual(self.upload("main", WEB), 2)
        self.assertEqual(self.upload("main", CORE), 0)
        self.expose("main", CORE, wrong=True)
        self.accepted[self.dispatches[-1]] = True
        self.assertEqual(self.receipt("main", CORE), 0)
        self.assertEqual(self.upload("main", WEB), 2)
        self.assertEqual(self.upload("symbols", CORE), 2)
        self.expose("main", CORE, wrong="old")
        self.assertEqual(self.upload("main", WEB), 2)
        self.expose("main", CORE)
        self.assertEqual(self.upload("main", WEB), 0)
        self.assertEqual(len(self.dispatches), 2)
        from unittest.mock import Mock
        stub = Mock()
        stub.manifest = self.manifest
        stub.check_main.side_effect = lambda name: {"status": "notVisible" if name == WEB else "verified",
                                                   "version": "10.5.1"}
        stub.observation.return_value = None
        with patch("builtins.print") as output:
            self.assertEqual(release.WebhookProgress.gate(stub, WEB), 2)
        report = json.loads(output.call_args.args[0])
        self.assertEqual(set(report["blockedByTarget"]), {"net9.0", "net10.0"})
        self.assertTrue(all(group[CORE]["actualVersion"] == "10.5.1" for group in report["blockedByTarget"].values()))

    def test_intent_failure_sends_nothing(self):
        with patch.object(release, "write_durable_json", side_effect=OSError("模拟写入失败")):
            self.assertEqual(self.upload("main", CORE), 1)
        self.assertEqual(self.dispatches, [])
        self.assertFalse(self.labels)

    def test_unbound_dispatch_is_found_and_checked_before_retry(self):
        self.mode = "unbound"
        self.assertEqual(self.upload("main", CORE), 1)
        self.mode = ""
        self.assertEqual(self.upload("main", CORE), 2)
        self.assertEqual(self.receipt("main", CORE), 2)
        self.assertTrue(any("runs?branch=main" in call[1] for call in self.calls))
        row = read_json(self.state)["uploadIntents"][f"main/{CORE}"][-1]
        receipt = row["receipt"]
        self.assertEqual(self.cli("resolve", "--kind", "main", "--package", CORE, "--outcome", "not-accepted",
                                  "--receipt", receipt, "--evidence", str(self.work / receipt)), 0)
        self.assertEqual(self.upload("main", CORE), 0)
        self.assertEqual(len(self.dispatches), 2)
        self.assertEqual(len(self.labels), 1)

    def test_ambiguous_submission_blocks_retry_until_original_run_and_package_verify(self):
        self.assertEqual(self.upload("main", CORE), 0)
        run, = self.dispatches
        self.mode = "ambiguous"
        self.assertEqual(self.receipt("main", CORE), 1)
        self.assertEqual(self.upload("main", CORE), 2)
        self.assertEqual(self.cli("verify", "--package", CORE, "--main-only"), 2)
        self.mode = ""
        self.accepted[run] = True
        self.expose("main", CORE)
        self.assertEqual(self.receipt("main", CORE), 0)
        self.assertEqual(self.cli("verify", "--package", CORE, "--main-only"), 0)
        self.assertEqual(self.upload("main", CORE), 2)
        self.assertEqual(self.dispatches, [run])

    def test_first_attempt_and_runner_content_and_duplicate_checks(self):
        self.mode = "attempt"
        self.assertEqual(self.upload("main", CORE), 1)
        self.assertFalse(self.labels)
        self.mode = ""
        with self.runner(self.dispatches[-1]) as dotnet:
            with self.assertRaisesRegex(Exception, "单次放行"):
                oidc.prepare_runner(BATCH)
            dotnet.assert_not_called()

    def test_runner_rejects_wrong_bytes_and_workflow_sha(self):
        self.assertEqual(self.upload("main", CORE), 0)
        run = self.dispatches[-1]
        self.mode = "content"
        with self.runner(run) as dotnet:
            with patch.dict("os.environ", {"R5_WORKFLOW_COMMIT": "f" * 40}):
                with self.assertRaisesRegex(Exception, "工作流 SHA"):
                    oidc.prepare_runner(BATCH)
            with self.assertRaisesRegex(Exception, "下载件 SHA-256"):
                oidc.prepare_runner(BATCH)
            dotnet.assert_not_called()

    def test_accepted_main_and_both_symbols_recover_without_resending(self):
        for kind, name in (("main", CORE), ("main", WEB), ("symbols", CORE), ("symbols", WEB)):
            self.assertEqual(self.upload(kind, name), 0)
            run = self.dispatches[-1]
            with self.runner(run) as dotnet:
                oidc.prepare_runner(BATCH)
                self.assertEqual(oidc.push_runner(BATCH), 0)
                with self.assertRaises(FileExistsError):
                    oidc.push_runner(BATCH)
                dotnet.assert_called_once()
                self.assertEqual("--no-symbols" in dotnet.call_args.args[0], kind == "main")
            self.accepted[run] = True
            self.expose(kind, name)
            with patch.object(release.ReleaseProgress, "save", autospec=True, side_effect=self.fail_accepted_save):
                self.assertEqual(self.receipt(kind, name), 1)
            self.assertEqual(self.receipt(kind, name), 0)
            self.assertEqual(self.upload(kind, name), 2)
        self.assertEqual(len(self.dispatches), 4)
        for name in (CORE, WEB):
            self.assertEqual(self.cli("verify", "--package", name), 0)

    def fail_accepted_save(self, progress):
        raise OSError("模拟服务已受理而本地进度写入中断")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=lambda value: Path(value).resolve())
    parser.add_argument("evidence", type=lambda value: Path(value).resolve())
    args = parser.parse_args()
    args.evidence.mkdir()
    HostedRelease.batch, HostedRelease.evidence = args.batch, args.evidence
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(HostedRelease)
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
