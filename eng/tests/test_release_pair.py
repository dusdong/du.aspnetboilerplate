"""隔离验证原单件入口、独立记录和既存登记的交界。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
import subprocess
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import existing_106 as existing
    import publish_106_stable as stable
    import release_pair as pair
    import stable_106_inventory as inventory
    import test_existing_106 as fixture
    from verify import VerificationError, sha256
finally:
    sys.path.pop(0)
    sys.path.pop(0)


class PairTests(unittest.TestCase):
    ledger = fixture.ExistingTests.ledger
    seed = fixture.ExistingTests.seed

    def setUp(self):
        self.github = stable.oidc.github
        fixture.ExistingTests.setUp(self)
        self.seed(2)
        (self.work / "ledger.lock").touch()
        self.root = self.work.parent
        self.folder = self.root / stable.PAIR_ROOT
        self.original = self.path.read_bytes()
        self.names = list(self.release.items)
        self.calls = []
        self.labels = {}
        self.indexed = set()
        self.facts = {"success": True}
        self.enterContext(patch.object(pair, "PREFIX_SHA", pair.digest(stable.encoded(stable.load(self.path)))))
        self.enterContext(patch.object(pair.release_history, "_payload"))
        self.enterContext(patch.dict(os.environ, {"GH_TOKEN": "offline"}))
        self.enterContext(patch.object(inventory, "inventory", return_value=stable.load(stable.INDEX)))
        self.enterContext(patch.object(stable, "github_write", self.write))
        for method in ("check_login", "release_tag", "head"):
            self.enterContext(patch.object(stable.Release, method))
        self.enterContext(patch.object(stable.Release, "run", return_value={"status": "queued"}))
        self.enterContext(patch.object(stable.Release, "facts", side_effect=lambda _: self.facts))
        self.enterContext(patch.object(stable.Release, "draft", side_effect=self.draft))
        self.enterContext(patch.object(stable.Release, "readback", side_effect=self.readback))
        self.enterContext(patch.object(stable.Release, "verify_public", return_value={
            "status": "verified", "version": "10.6.0"}))
        self.error = self.enterContext(redirect_stderr(StringIO()))

    def write(self, path, method, data):
        self.calls.append(method)
        entry = self.ledger().pair.records[-1]
        if method == "POST":
            self.assertNotIn("runId", entry["binding"])
            self.assertEqual(data["inputs"]["intent"], entry["binding"]["intent"])
            return {"workflow_run_id": str(800 + len(self.calls))}
        self.assertTrue(entry["permitAttempted"])
        self.assertEqual(data["label"], stable.permit(entry["binding"]))
        self.labels[entry["binding"]["fileName"]] = data["label"]
        return {"id": path.split("/")[-1], **data}

    def draft(self, binding, *, labels=None):
        if labels is not None:
            current = fixture.sample_draft(self.ledger())["labels"] | self.labels
            if labels != current:
                raise VerificationError("模拟附件标记漂移")
        return ({"label": self.labels.get(binding["fileName"])},
                self.ledger().records[0]["binding"]["assetsSha256"])

    def readback(self, item, directory):
        directory.mkdir(parents=True)
        state = "verified" if item["sequence"] in self.indexed else "pending"
        result = {"packageId": item["packageId"], "version": item["version"], "status": state,
                  "manifestSha256": stable.MANIFEST_SHA, "main": {"observations": [{"httpStatus": 404}]}}
        if item["kind"] == "snupkg":
            result["symbols"] = result["main"]
        (directory / "receipt.json").write_bytes(stable.encoded(result))
        return result

    def invoke(self, action, *args, code=0, cli=pair.main):
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(cli(list(map(str, [action, "--work", self.work, *args]))), code, self.error.getvalue())
        return output.getvalue()

    def status(self):
        return json.loads(self.invoke("status"))

    def plan(self, n, *extra, code=0, login=None, head="1"):
        return self.invoke("plan", "--archive", self.names[n - 1], "--login-run", login or str(100 + n),
                           "--tag-commit", "2" * 40, "--tag-object", "3" * 40, "--workflow-commit", head * 40,
                           "--draft-id", 200, "--asset-id", 300 + n, *extra, code=code)

    def submit_args(self, text):
        path = self.root / "approval.json"
        path.write_text(text)
        return ["--bundle", self.bundle, "--versions", self.versions, "--approval", path, "--approval-sha256", sha256(path)]

    def submit(self, n):
        self.invoke("submit", *self.submit_args(self.plan(n)))

    def reconcile(self, n, code=0):
        self.invoke("reconcile", "--archive", self.names[n - 1], code=code)

    def finish(self, n):
        self.indexed.add(n)
        self.reconcile(n)

    def use_cli(self, *, login="dusdong", lost=False, status=200):
        os.environ.pop("GH_TOKEN")
        self.enterContext(patch.object(stable, "github_write", side_effect=AssertionError("禁止切换写入方式")))
        self.enterContext(patch.object(stable.oidc, "github", self.github))

        def gh(command, **options):
            self.assertEqual(command[:5], ["gh", "api", "--hostname", "github.com", "--method"])
            method = command[5]
            self.assertEqual(command[6:8], ["-H", "X-GitHub-Api-Version: 2026-03-10"])
            self.assertEqual(options["stderr"], subprocess.DEVNULL)
            if method == "GET":
                self.assertEqual(command[8:], ["user", "--jq", ".login"])
                self.assertFalse(self.folder.exists())
                return subprocess.CompletedProcess(command, 0, stdout=(login + "\n").encode())
            endpoint = {"POST": stable.hosted.DISPATCH_PATH, "PATCH": "releases/assets/305"}[method]
            self.assertEqual(command[8:], ["repos/" + stable.oidc.REPO + "/" + endpoint, "--input", "-", "--include"])
            result = self.write(endpoint, method, json.loads(options["input"]))
            if lost:
                raise subprocess.TimeoutExpired(command, 45)
            raw = f"HTTP/2.0 {status}\r\n\r\n".encode() + stable.encoded(result)
            return subprocess.CompletedProcess(command, 0, stdout=raw)

        return self.enterContext(patch.object(subprocess, "run", side_effect=gh))

    def test_cli_login_and_single_dispatch(self):
        gh = self.use_cli()
        self.submit(5)
        self.assertEqual(self.calls, ["POST", "PATCH"])
        self.assertEqual(gh.call_count, 3)
        self.assertEqual(self.status()["records"][0]["runId"], "801")

    def test_cli_wrong_user_stops_before_intent(self):
        gh = self.use_cli(login="other")
        self.invoke("submit", *self.submit_args(self.plan(5)), code=1)
        self.assertEqual(gh.call_count, 1)
        self.assertFalse(self.folder.exists() or self.calls)

    def test_cli_lost_dispatch_only_reconciles(self):
        gh = self.use_cli(lost=True)
        args = self.submit_args(self.plan(5))
        self.invoke("submit", *args, code=1)
        self.assertIsNone(self.status()["records"][0]["runId"])
        self.invoke("submit", *args, code=1)
        with patch.object(stable.Release, "unique_run", return_value="801"):
            self.reconcile(5, 2)
        self.assertEqual(self.status()["records"][0]["runId"], "801")
        self.assertEqual((gh.call_count, self.calls), (2, ["POST"]))

    def test_cli_rejects_http_error_even_with_run_id(self):
        gh = self.use_cli(status=403)
        self.invoke("submit", *self.submit_args(self.plan(5)), code=1)
        self.assertIsNone(self.status()["records"][0]["runId"])
        self.assertEqual((gh.call_count, self.calls), (2, ["POST"]))

    def test_order_login_digest_and_lock(self):
        with patch.object(existing, "locked", side_effect=AssertionError):
            self.assertEqual(self.status()["nextSequence"], 5)
            for n in (1, 2, 3, 4, 6, 7, 13, 14, 52):
                self.plan(n, code=1)
            self.plan(5, login="100", code=1)
            self.plan(5, login="502", code=1)
            approval = self.plan(5)
        args = self.submit_args(approval)
        with existing.locked(self.work):
            self.invoke("submit", *args, code=1)
        self.invoke("submit", *args[:-1], "0" * 64, code=1)
        self.invoke("submit", *self.submit_args(approval + " "), code=1)
        self.invoke("submit", *self.submit_args(approval.replace("10.6.0", "10.6.1")), code=1)
        with patch.object(stable.Release, "verify_public", return_value={"status": "pending"}):
            self.invoke("submit", *self.submit_args(approval), code=1)
        self.indexed.add(5)
        self.invoke("submit", *self.submit_args(approval), code=1)
        self.assertFalse(self.folder.exists())
        self.assertFalse(self.calls)

    def test_pending_acceptance_and_separate_symbols(self):
        self.submit(5)
        self.reconcile(5, 2)
        report = self.status()
        self.assertEqual((report["nextAction"], report["records"][0]["accepted"]), ("reconcile", True))
        self.plan(5, code=1)
        self.plan(6, code=1)
        self.reconcile(6, 1)
        self.finish(5)
        self.plan(6, login="105", code=1)
        self.plan(6, login="801", code=1)
        self.submit(6)
        self.finish(6)
        before = self.snapshot()
        self.reconcile(6)
        report = self.status()
        self.assertEqual((report["verifiedPrefix"], report["firstBlock"], report["pairVerified"]), (2, 3, [5, 6]))
        self.assertIsNone(report["nextAction"])
        self.plan(6, code=1)
        self.plan(7, code=1)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.snapshot(), before)

    def snapshot(self):
        return {str(p.relative_to(self.folder)): sha256(p) for p in self.folder.rglob("*") if p.is_file()}

    def test_unknown_after_dispatch_never_repeats(self):
        args = self.submit_args(self.plan(5))

        def lost(path, method, data):
            self.write(path, method, data)
            raise TimeoutError

        with patch.object(stable, "github_write", lost):
            self.invoke("submit", *args, code=1)
        before = self.snapshot()
        self.assertIsNone(self.status()["records"][0]["runId"])
        self.invoke("submit", *args, code=1)
        with patch.object(stable.Release, "unique_run", side_effect=VerificationError("无唯一运行")):
            self.reconcile(5, 1)
        self.assertEqual(before, self.snapshot())
        with patch.object(stable.Release, "unique_run", return_value="801"):
            self.reconcile(5, 2)
        self.assertEqual(self.status()["records"][0]["runId"], "801")
        self.assertEqual(self.calls, ["POST"])

    def test_lost_patch_and_restart(self):
        args = self.submit_args(self.plan(5))

        def lost(path, method, data):
            result = self.write(path, method, data)
            if method == "PATCH":
                raise TimeoutError
            return result

        with patch.object(stable, "github_write", lost):
            self.invoke("submit", *args, code=1)
        self.invoke("submit", *args, code=1)
        self.finish(5)
        self.assertEqual(self.calls, ["POST", "PATCH"])

    def test_fixed_original_and_independent_identity(self):
        with patch.object(pair, "PREFIX_SHA", "0" * 64):
            self.invoke("status", code=1)
        with patch.object(existing, "SCOPE", "stable-106-publishing"):
            self.invoke("status", code=1)
        self.submit(5)
        path = self.folder / "ledger.json"
        state = stable.load(path)
        for change in ({"positions": [6, 5]}, {"rootSha256": "0" * 64}, {"records": []}):
            path.write_bytes(stable.encoded(state | change))
            self.invoke("status", code=1)
        self.assertEqual(self.calls, ["POST", "PATCH"])

    def test_previous_label_changed_or_mixed_assets(self):
        self.submit(5)
        self.finish(5)
        args = self.submit_args(self.plan(6))
        with patch.dict(self.labels, {self.names[4]: "wrong"}):
            self.invoke("submit", *args, code=1)
        with patch.dict(self.labels, {self.names[2]: "other"}):
            self.invoke("submit", *args, code=1)
        self.assertEqual(self.status()["nextSequence"], 6)
        self.assertEqual(self.calls, ["POST", "PATCH"])

    def test_proven_rejection_recovers_once_at_same_position(self):
        self.submit(5)
        steps = [[name, "success"] for name in stable.PUSH_STEPS]
        steps[-1][1] = "failure"
        self.facts = {"result": "failure", "success": False, "steps": steps}
        self.reconcile(5, 2)
        prior, = self.ledger().pair.records
        ticket = prior["binding"]["intent"]
        folder = self.root / ("recovery-" + ticket)
        folder.mkdir()
        source = folder / (ticket + ".txt")
        source.write_text("仅模拟该次完整上传被明确拒绝")
        proof = folder / "proof.json"
        proof.write_bytes(stable.encoded({"binding": prior["binding"], "facts": self.facts, "runAttempt": 1,
            "approvalSha256": prior["approvalSha256"], "receiptSha256": prior["receiptSha256"],
            "outcome": "not-accepted", "source": "nuget.org-publisher", "reference": source.name,
            "referenceSha256": sha256(source)}))
        extra = ["--not-accepted-sha256", sha256(proof)]
        self.plan(5, *extra, login="205", code=1)
        draft = self.plan(5, *extra, login="205", head="4")
        with patch.object(stable.Release, "unique_run", return_value="801"), patch.object(
                stable.Release, "check_source"), patch.object(stable.Release, "facts", return_value=self.facts):
            self.invoke("submit", *self.submit_args(draft), *extra)
            self.reconcile(5, 2)
        current, = self.ledger().pair.records
        self.assertEqual(current["recovery"]["prior"], prior)
        self.assertNotEqual(current["binding"]["intent"], ticket)
        self.plan(5, *extra, login="305", head="5", code=1)
        self.plan(6, code=1)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)

    def test_empty_mixed_and_changed_records_stop(self):
        self.folder.mkdir()
        self.invoke("status", code=1)
        (self.folder / "ledger.json").write_bytes(self.original)
        self.invoke("status", code=1)
        self.path.write_bytes(b"{}")
        self.invoke("status", code=1)
        self.assertFalse(self.calls)

    def test_tampered_receipt_stops_symbols(self):
        self.submit(5)
        self.finish(5)
        next(self.folder.rglob("result.json")).write_bytes(b"{}")
        self.plan(6, code=1)
        self.assertEqual(self.calls, ["POST", "PATCH"])

    def test_historical_drafts_and_ordinary_writer(self):
        original_draft = fixture.sample_draft

        def live(book):
            result = original_draft(book)
            result["labels"].update(self.labels)
            return result

        approval = self.plan(5)
        with patch.object(fixture, "sample_draft", live), patch.object(existing.public, "draft", live):
            fixture.Session(self, 3).complete()
            self.submit(5)
            with self.assertRaises(AssertionError):
                fixture.Session(self, 4)
            self.finish(5)
            fixture.Session(self, 4).complete()
            self.submit(6)
            self.finish(6)
        report = self.status()
        self.assertEqual((report["verifiedPrefix"], report["firstBlock"]), (4, 5))
        book = self.ledger()
        wrong = live(book)
        wrong["labels"][self.names[4]] = ""
        with self.assertRaises(VerificationError):
            existing.public.validate_draft(book, 4, wrong, book.pair.verified_refs())
        with self.assertRaises(AssertionError):
            fixture.Session(self, 5)
        self.invoke("submit", *self.submit_args(approval), code=1, cli=stable.main)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)
