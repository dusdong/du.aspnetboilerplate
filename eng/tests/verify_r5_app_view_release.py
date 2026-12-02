"""用实际冻结包和隔离命令运行应用视图保护单包发行回归。"""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import r5_oidc
from r4_public_release import SIGNATURE
from verify import ROOT, read_json, sha256


PACKAGE = "Du.Abp.AspNetCore"
BATCH = r5_oidc.APP_VIEW
HEAD = "a" * 40
TAG = "b" * 40
TAG_OBJECT = "c" * 40
TREE = "d" * 40
DRAFT = "700"
LOGIN = "900"
ASSETS = dict(zip(BATCH.archives, ("801", "802"), strict=True))


def fake_gh(args):
    case = Path(os.environ["R5_CASE"])
    action = os.environ["R5_CASE_ACTION"]
    method = args[args.index("--method") + 1]
    endpoint = next(arg for arg in args if arg.startswith(f"repos/{r5_oidc.REPO}/")).split("/", 3)[3]
    with (case / "gh.log").open("a") as log:
        log.write(f"{method} {endpoint}\n")
    match endpoint.split("/"):
        case ["git", "ref", "heads", "main"]:
            result = {"object": {"sha": HEAD}}
        case ["git", "ref", "tags", "v10.5.3"]:
            result = {"object": {"type": "tag" if action != "lightweight-tag" else "commit", "sha": TAG_OBJECT}}
        case ["git", "tags", obj]:
            assert obj == TAG_OBJECT
            result = {"tag": BATCH.tag, "object": {"type": "commit", "sha": TAG}}
        case ["git", "commits", sha]:
            assert sha in (HEAD, TAG)
            result = {"sha": sha, "tree": {"sha": TREE}}
        case ["git", "trees", sha]:
            assert sha == TREE
            rows = [{"path": name, "sha": commit, "type": "commit", "mode": "160000"}
                    for name, commit in r5_oidc.APP_VIEW_GITLINKS.items()]
            if action == "wrong-gitlink":
                rows[0]["sha"] = "f" * 40
            result = {"sha": TREE, "tree": rows, "truncated": False}
        case ["releases", draft]:
            assert draft == DRAFT
            assets = [{"name": name, "digest": f"sha256:{digest}", "id": int(ASSETS[name]), "state": "uploaded",
                       "label": (case / f"label-{ASSETS[name]}").read_text()
                       if (case / f"label-{ASSETS[name]}").exists() else ""}
                      for name, digest in BATCH.archives.items()]
            if action == "extra-asset":
                assets.append({"name": "extra.zip"})
            elif action == "wrong-digest":
                assets[0]["digest"] = "sha256:" + "0" * 64
            result = {"id": int(DRAFT), "tag_name": BATCH.tag, "draft": action != "public-release", "assets": assets}
        case ["actions", "workflows", workflow, "dispatches"]:
            assert method == "POST" and workflow == BATCH.workflow
            request = json.load(sys.stdin)
            inputs = request["inputs"]
            assert request["ref"] == "main" and inputs["mode"] == "publish" and inputs["tag_commit"] == TAG
            assert inputs["draft_id"] == DRAFT and inputs["login_run"] == LOGIN
            assert inputs["asset_id"] == ASSETS[inputs["archive"]]
            state = read_json(case / "progress/progress.json")
            assert any(rows[-1]["receipt"] == f"push-{inputs['intent']}.json"
                       for rows in state["uploadIntents"].values())
            run_id = 901 + len(list(case.glob("run-*.json")))
            (case / f"run-{run_id}.json").write_text(json.dumps(inputs))
            result = {"workflow_run_id": run_id}
        case ["actions", "runs", run, "attempts", "1", *parts]:
            inputs = {} if run == LOGIN else read_json(case / f"run-{run}.json")
            if not parts:
                publish = run != LOGIN
                result = {"id": int(run), "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
                          "path": f".github/workflows/{BATCH.workflow}",
                          "head_sha": "f" * 40 if action == "wrong-run" and publish else HEAD,
                          "display_title": r5_oidc.run_title("publish" if publish else "login-only",
                                                            inputs.get("intent", ""), BATCH),
                          "repository": {"full_name": r5_oidc.REPO}, "head_repository": {"full_name": r5_oidc.REPO},
                          "status": "completed", "conclusion": "success"}
            else:
                assert parts == ["jobs"]
                outcome = ("skipped" if run == LOGIN or action == "not-accepted" else
                           "failure" if action == "ambiguous" else
                           "success" if (case / f"accepted-{run}").exists() else "cancelled")
                steps = [{"name": name, "conclusion": conclusion} for name, conclusion in
                         ((r5_oidc.HEAD_STEP, "success"), (r5_oidc.CHECK_STEP, "success"),
                          (r5_oidc.PUSH_STEP, outcome))]
                result = {"jobs": [{"name": "publish", "status": "completed", "steps": steps}]}
        case ["releases", "assets", asset]:
            name = next(name for name, asset_id in ASSETS.items() if asset_id == asset)
            if method == "PATCH":
                data = json.load(sys.stdin)
                _, run, intent, login = data["label"].split(":")
                state = read_json(case / "progress/progress.json")
                assert any(rows[-1]["receipt"] == f"push-{intent}.json" and rows[-1]["workflow"]["runId"] == run
                           for rows in state["uploadIntents"].values())
                assert login == LOGIN
                (case / f"label-{asset}").write_text(data["label"])
                result = {"id": int(asset), **data}
            else:
                assert "Accept: application/octet-stream" in args
                path = case / "frozen/archives" / name
                sys.stdout.buffer.write(b"altered download" if action == "wrong-runner-bytes" else path.read_bytes())
                return
        case _:
            raise AssertionError(endpoint)
    if "--include" in args:
        print("HTTP/2 200\n")
    print(json.dumps(result))


class AppViewReleaseTests(unittest.TestCase):
    def setUp(self):
        self.case = self.evidence / self._testMethodName
        self.case.mkdir()
        self.root = self.case / "frozen"
        shutil.copytree(self.batch, self.root)
        self.work = self.case / "progress"
        self.manifest = self.case / "release.json"
        self.bin = self.case / "bin"
        self.bin.mkdir()
        (self.bin / "sitecustomize.py").write_text("""import socket
def no_network(*args, **kwargs):
    raise AssertionError("隔离测试禁止网络")
socket.create_connection = no_network

import json
import os
from pathlib import Path
from zipfile import ZipFile
from r4_public_release import GALLERY, SIGNATURE, SYMBOLS
import r4_public_release
import r5_oidc
from verify import require, sha256

case = Path(os.environ["R5_CASE"])
action = os.environ["R5_CASE_ACTION"]
targets = json.loads((case / "frozen/manifest.json").read_bytes())["targets"]

class IsolatedReadback:
    def get(self, url, headers=None):
        filename = None
        if url == f"{GALLERY}/Du.Abp.AspNetCore/10.5.2":
            filename = "public-main.nupkg"
        elif url.startswith(SYMBOLS + "/"):
            for tfm, row in targets.items():
                debug = row["debug"]
                key = debug["name"].lower()
                base = f"{SYMBOLS}/{key}"
                if url == f"{base}/{debug['guid'].lower()}FFFFFFFF/{key}":
                    filename = f"{tfm}.pdb"
                elif url == f"{base}/{debug['guid'].upper()}FFFFFFFF/{key}":
                    filename = f"{tfm}-uppercase.pdb"
                else:
                    continue
                assert headers == {"SymbolChecksum": debug["checksum"], "SymbolChecksumValidationSupported": "1"}
                break
        assert filename is not None, url
        path = case / filename
        return {"url": url, "httpStatus": 200 if path.is_file() else 404}, path.read_bytes() if path.is_file() else None

    def certificates(self, work):
        return {"隔离样本指纹"}

    def owners(self, name):
        return {"owners": ["other-owner" if action == "wrong-owner" else "dusdong"]}

    def signature(self, package, fingerprints, directory):
        with ZipFile(package) as archive:
            require(archive.read(SIGNATURE) == b"isolated signature", "隔离签名校验失败")
        log = directory / "signature.log"
        log.write_text("隔离的 NuGet 验签回执")
        return {"owners": ["dusdong"], "logSha256": sha256(log)}

    def symbol(self, directory, dll, pdb=None):
        record = targets[directory.parts[-3]]
        assert sha256(dll) == record["dll"]["sha256"]
        assert pdb is None or sha256(pdb) == record["pdb"]["sha256"]
        return record["debug"]

r4_public_release.NuGet = lambda timeout: IsolatedReadback()
r4_public_release.Dotnet = lambda work: IsolatedReadback()
r5_oidc.time.sleep = lambda seconds: None
real_replace = os.replace
def replace(source, destination):
    if action in ("fail-intent", "fail-receipt") and destination.name.startswith(("progress", "push-")):
        if action == "fail-receipt" and destination.name.startswith("push-"):
            os.kill(os.getpid(), 9)
        if action == "fail-intent" and json.loads(Path(source).read_bytes()).get("uploadIntents"):
            raise OSError("隔离意向写入失败")
    real_replace(source, destination)
os.replace = replace
""")
        gh = self.bin / "gh"
        gh.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -B {shlex.quote(__file__)} --fake-gh \"$@\"\n")
        gh.chmod(0o755)
        dotnet = self.bin / "dotnet"
        dotnet.write_text("""#!/bin/sh
test "$1" = nuget && test "$2" = push && test "$4" = --source &&
  test "$5" = https://api.nuget.org/v3/index.json || exit 80
case "$3" in
  *.snupkg) case "$*" in *--no-symbols*) exit 81;; esac ;;
  *.nupkg) case "$*" in *--no-symbols*) ;; *) exit 82;; esac ;;
  *) exit 83 ;;
esac
printf '%s\n' "$3" >> "$R5_CASE/uploads.log"
printf '%s\n' "$3" > "$R5_CASE/accepted-$GITHUB_RUN_ID"
exit 0
""")
        dotnet.chmod(0o755)
        self.frozen = read_json(self.root / "manifest.json")
        self.entry(0, "manifest")
        self.manifest_sha = sha256(self.manifest)

    def execute(self, code, command, *, action="", **extra):
        env = {key: os.environ[key] for key in ("HOME", "TMPDIR") if key in os.environ}
        env.update(PATH=str(self.bin), PYTHONPATH=os.pathsep.join(map(str, (self.bin, ROOT / "eng"))),
                   R5_CASE=str(self.case), R5_CASE_ACTION=action, **extra)
        proc = subprocess.run([sys.executable, "-B", *map(str, command)], cwd=ROOT, env=env, text=True,
                              capture_output=True, timeout=45)
        with (self.case / "commands.log").open("a") as log:
            log.write(f"{shlex.join(map(str, command))} action={action} exit={proc.returncode}\n"
                      f"{proc.stdout}{proc.stderr}")
        self.assertEqual(code, proc.returncode, proc.stdout + proc.stderr)
        return proc.stdout, proc.stderr

    def entry(self, code, command, *args, action="", manifest_sha=None, batch_sha=r5_oidc.APP_VIEW_BATCH_SHA):
        common = ["eng/r5_public_release.py", "--app-view", "--batch-root", self.root, "--batch-sha256", batch_sha,
                  "--manifest", self.manifest, "--work", self.work]
        if command != "manifest":
            common += ["--manifest-sha256", manifest_sha or self.manifest_sha]
        return self.execute(code, [*common, command, *args], action=action)

    def upload(self, code, kind, *, action=""):
        return self.entry(code, "upload", "--kind", kind, "--package", PACKAGE, "--owner", "dusdong",
                          "--oidc", DRAFT, LOGIN, "--tag-commit", TAG, action=action)

    def intent(self, kind):
        return read_json(self.work / "progress.json")["uploadIntents"][f"{kind}/{PACKAGE}"][-1]

    def runner(self, code, command, kind, *, action="", **overrides):
        intent = self.intent(kind)
        remote = intent["workflow"]
        run = remote["runId"]
        env = {"GITHUB_REPOSITORY": r5_oidc.REPO, "GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "workflow_dispatch",
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_RUN_ID": run, "GITHUB_SHA": HEAD,
               "RUNNER_TEMP": str(self.case / f"runner-{run}"),
               "R5_ARCHIVE": self.frozen["candidate"][kind]["file"].split("/")[-1],
               "R5_LOGIN_RUN": LOGIN, "R5_ASSET_ID": remote["assetId"], "R5_DRAFT_ID": DRAFT,
               "R5_INTENT": Path(intent["receipt"]).stem.removeprefix("push-"), "R5_TAG_COMMIT": TAG,
               "NUGET_API_KEY": "fixture-only", "NUGET_SYMBOL_API_KEY": "fixture-only"}
        env.update(overrides)
        Path(env["RUNNER_TEMP"]).mkdir(exist_ok=True)
        return self.execute(code, ["eng/r5_oidc.py", "app-view", command], action=action, **env)

    def publish_main_file(self, *, extra=False):
        out = BytesIO()
        with ZipFile(self.root / self.frozen["candidate"]["main"]["file"]) as original, ZipFile(out, "w") as signed:
            for name in original.namelist():
                signed.writestr(name, original.read(name))
            signed.writestr(SIGNATURE, b"isolated signature")
            if extra:
                signed.writestr("unexpected.txt", b"extra")
        (self.case / "public-main.nupkg").write_bytes(out.getvalue())

    def publish_pdb(self, tfm, content=None, *, uppercase=False):
        with ZipFile(self.root / self.frozen["candidate"]["symbols"]["file"]) as archive:
            path = self.frozen["targets"][tfm]["pdb"]["asset"]
            filename = f"{tfm}-uppercase.pdb" if uppercase else f"{tfm}.pdb"
            (self.case / filename).write_bytes(content if content is not None else archive.read(path))

    def receipt(self, code, kind, *, action=""):
        return self.entry(code, "workflow-receipt", "--kind", kind, "--package", PACKAGE, action=action)

    def proof(self, kind, outcome, *, wrong=False):
        intent = self.intent(kind)
        original = self.case / f"{kind}-original.log"
        original.write_text(f"隔离平台的原始回执样本：{kind} {outcome}\n")
        record = self.case / f"{kind}-proof.json"
        wrapper = {key: intent[key] for key in ("receipt", "batchSha256", "kind", "uploadSha256", "workflow")}
        if wrong:
            wrapper["workflow"]["runId"] = "999"
        wrapper.update(outcome=outcome,
                       source="nuget.org-support" if outcome == "not-accepted" else "nuget.org-publisher",
                       reference=original.name, referenceSha256=sha256(original))
        record.write_text(json.dumps(wrapper))
        return record

    def resolve(self, code, kind, outcome, evidence, *, action=""):
        self.entry(code, "resolve", "--kind", kind, "--package", PACKAGE, "--outcome", outcome,
                   "--receipt", self.intent(kind)["receipt"], "--evidence", evidence, action=action)

    def count(self, kind):
        log = self.case / "uploads.log"
        if not log.exists():
            return 0
        suffix = ".nupkg" if kind == "main" else ".snupkg"
        return sum(path.endswith(suffix) for path in log.read_text().splitlines())

    def prime_verified_main(self):
        self.upload(0, "main")
        self.runner(0, "prepare", "main")
        self.runner(0, "push", "main")
        self.receipt(0, "main")
        self.publish_main_file()
        self.entry(0, "verify", "--main-only", "--package", PACKAGE)

    def test_frozen_pair_queue_and_digest_rejection(self):
        queue = json.loads(self.entry(0, "queue")[0])
        self.assertEqual([PACKAGE], queue["uploadOrder"])
        self.assertEqual(12, len(queue["carried"]))
        row = queue["archives"][PACKAGE]
        self.assertEqual({"net9.0", "net10.0"}, row["targets"].keys())
        self.assertEqual(BATCH.archives, {Path(row[kind]["path"]).name: row[kind]["sha256"]
                                         for kind in ("archive", "symbols")})
        self.entry(1, "queue", batch_sha="0" * 64)
        self.entry(1, "queue", manifest_sha="0" * 64)
        for kind in ("main", "symbols"):
            archive = self.root / self.frozen["candidate"][kind]["file"]
            data = archive.read_bytes()
            archive.chmod(0o600)
            archive.write_bytes(data + b"different")
            self.entry(1, "queue")
            archive.unlink()
            wrong = self.case / f"Du.Abp.AspNetCore.10.5.1.{archive.suffix[1:]}"
            wrong.write_bytes(data)
            self.entry(1, "queue")
            archive.write_bytes(data)

    def test_login_without_tag_and_exact_draft(self):
        login = json.loads(self.entry(0, "login-receipt", "--login-run", LOGIN)[0])
        self.assertNotIn("/tags/", (self.case / "gh.log").read_text())
        self.assertEqual((HEAD, "success", "skipped"), (login["workflowCommit"], login["oidc"], login["upload"]))
        self.assertEqual(r5_oidc.APP_VIEW_GITLINKS, login["productionGitlinks"])
        self.entry(1, "login-receipt", "--login-run", LOGIN, action="wrong-gitlink")
        args = ("--draft-id", DRAFT, "--tag-commit", TAG)
        self.assertEqual(set(BATCH.archives), json.loads(self.entry(0, "check-draft", *args)[0])["assets"].keys())
        for action in ("extra-asset", "wrong-digest", "public-release", "lightweight-tag", "wrong-gitlink"):
            self.entry(1, "check-draft", *args, action=action)
        self.entry(1, "check-draft", "--draft-id", DRAFT, "--tag-commit", HEAD)

    def test_dependency_and_main_collision_gate(self):
        expected = {tfm: {"Du.Abp.Web.Common": "10.5.1"} for tfm in ("net9.0", "net10.0")}
        self.assertEqual(expected, read_json(self.manifest)["packages"][PACKAGE]["targetDependencies"])
        row = self.frozen["carriedPackages"]["Du.Abp.Web.Common"]
        path = self.root / row["file"]
        original = path.read_bytes()
        path.unlink()
        for recovery in ("missing", "wrong-version", "same-name-different-bytes"):
            if recovery == "wrong-version":
                path.write_bytes((self.root / self.frozen["carriedPackages"]["Du.Abp.AutoMapper"]["file"]).read_bytes())
            elif recovery == "same-name-different-bytes":
                path.write_bytes(original + b"wrong")
            output, _ = self.entry(2, "gate", "--package", PACKAGE)
            self.assertEqual({"version": "10.5.1", "status": "failed"},
                             json.loads(output.splitlines()[-1])["blockedBy"]["Du.Abp.Web.Common"])
            self.upload(2, "main")
        path.write_bytes(original)
        self.entry(0, "gate", "--package", PACKAGE)
        self.upload(2, "symbols")
        self.publish_main_file()
        output, _ = self.upload(2, "main")
        self.assertIn('"main": "conflict"', output)
        self.publish_main_file(extra=True)
        output, _ = self.upload(2, "main")
        self.assertIn('"main": "failed"', output)
        self.assertFalse(list(self.case.glob("run-*.json")))

    def test_failed_intent_causes_no_dispatch_or_upload_for_either_kind(self):
        self.upload(1, "main", action="fail-intent")
        self.assertFalse(list(self.case.glob("run-*.json")))
        self.prime_verified_main()
        self.upload(1, "symbols", action="fail-intent")
        self.assertEqual(1, len(list(self.case.glob("run-*.json"))))
        self.assertEqual((1, 0), (self.count("main"), self.count("symbols")))

    def test_main_recovers_accepted_push_without_receipt_and_proves_ownership(self):
        self.upload(0, "main")
        self.runner(0, "prepare", "main")
        self.runner(0, "push", "main")
        self.receipt(-9, "main", action="fail-receipt")
        self.upload(2, "main")
        self.assertEqual(1, self.count("main"))
        self.assertFalse((self.work / self.intent("main")["receipt"]).exists())
        self.receipt(1, "main", action="ambiguous")
        self.upload(2, "symbols")
        proof = self.proof("main", "confirmed")
        self.resolve(1, "main", "confirmed", proof)
        self.publish_main_file()
        self.upload(2, "symbols")
        self.resolve(1, "main", "confirmed", self.proof("main", "confirmed", wrong=True))
        proof = self.proof("main", "confirmed")
        self.resolve(1, "main", "confirmed", proof, action="wrong-owner")
        self.publish_main_file(extra=True)
        self.resolve(1, "main", "confirmed", proof)
        self.publish_main_file()
        self.resolve(0, "main", "confirmed", proof)
        self.entry(0, "verify", "--main-only")
        self.upload(2, "main")
        self.assertEqual(1, self.count("main"))

    def test_symbols_recover_accepted_push_independently_and_read_both_pdbs(self):
        self.prime_verified_main()
        self.upload(0, "symbols")
        self.runner(0, "prepare", "symbols")
        self.runner(0, "push", "symbols")
        self.receipt(-9, "symbols", action="fail-receipt")
        self.upload(2, "symbols")
        self.assertEqual(1, self.count("symbols"))
        self.receipt(1, "symbols", action="ambiguous")
        proof = self.proof("symbols", "confirmed")
        self.publish_pdb("net9.0")
        self.resolve(1, "symbols", "confirmed", proof)
        self.publish_pdb("net10.0", b"not the frozen Portable PDB", uppercase=True)
        self.resolve(1, "symbols", "confirmed", proof)
        self.publish_pdb("net10.0", uppercase=True)
        self.resolve(0, "symbols", "confirmed", proof)
        self.entry(0, "verify")
        state = read_json(self.work / "progress.json")["packages"][PACKAGE]["symbols"]
        self.assertEqual({"net9.0", "net10.0"}, {history[-1]["tfm"] for history in state.values()})
        self.assertTrue(all(history[-1]["status"] == "verified" for history in state.values()))
        attempts = {history[-1]["tfm"]: [row["httpStatus"] for row in history[-1]["readbackAttempts"]]
                    for history in state.values()}
        self.assertEqual({"net9.0": [200], "net10.0": [404, 200]}, attempts)
        self.assertEqual(13, len(read_json(self.work / "verified-downloads.json")["packages"]))
        self.upload(2, "symbols")
        self.assertEqual(1, self.count("symbols"))

    def test_unaccepted_requires_exact_receipt_and_original_gate_for_each_kind(self):
        for kind in ("main", "symbols"):
            self.upload(0, kind)
            self.receipt(1, kind, action="ambiguous")
            self.resolve(1, kind, "not-accepted", self.proof(kind, "not-accepted", wrong=True))
            self.upload(2, kind)
            self.receipt(2, kind, action="not-accepted")
            self.resolve(0, kind, "not-accepted", self.work / self.intent(kind)["receipt"])
            if kind == "main":
                self.publish_main_file()
                self.upload(2, "main")
                (self.case / "public-main.nupkg").unlink()
            else:
                self.publish_pdb("net9.0", b"wrong PDB")
                self.upload(2, "symbols")
                (self.case / "net9.0.pdb").unlink()
            self.upload(0, kind)
            self.runner(0, "prepare", kind)
            self.runner(0, "push", kind)
            self.receipt(0, kind)
            if kind == "main":
                self.publish_main_file()
            self.upload(2, kind)
            self.assertEqual(1, self.count(kind))

    def test_runner_refuses_identity_and_bytes_and_consumes_permit_once(self):
        self.upload(1, "main", action="wrong-run")
        self.assertFalse((self.case / "label-801").exists())
        self.receipt(1, "main", action="wrong-run")
        self.receipt(2, "main", action="not-accepted")
        self.resolve(0, "main", "not-accepted", self.work / self.intent("main")["receipt"])
        self.upload(0, "main")
        self.runner(1, "prepare", "main", GITHUB_RUN_ATTEMPT="2")
        self.runner(1, "prepare", "main", R5_ASSET_ID="802")
        self.runner(1, "prepare", "main", action="wrong-runner-bytes")
        run = self.intent("main")["workflow"]["runId"]
        download = self.case / f"runner-{run}/r5-publish"
        shutil.rmtree(download)
        self.runner(0, "prepare", "main")
        self.runner(1, "push", "main", R5_INTENT="f" * 32)
        archive = download / next(iter(BATCH.archives))
        original = archive.read_bytes()
        archive.write_bytes(b"different")
        self.runner(1, "push", "main")
        archive.write_bytes(original)
        self.runner(0, "push", "main")
        self.runner(1, "push", "main")
        self.assertEqual(1, self.count("main"))
        progress = self.work / "progress.json"
        state = read_json(progress)
        state["uploadIntents"][f"main/{PACKAGE}"][-1]["uploadSha256"] = "0" * 64
        progress.write_text(json.dumps(state))
        self.receipt(1, "main")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--fake-gh"]:
        fake_gh(sys.argv[2:])
        raise SystemExit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args, unit_args = parser.parse_known_args()
    AppViewReleaseTests.batch = args.batch.resolve()
    AppViewReleaseTests.evidence = args.evidence.resolve()
    AppViewReleaseTests.evidence.mkdir()
    unittest.main(argv=[sys.argv[0], *unit_args])
