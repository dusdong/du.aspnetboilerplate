"""隔离验证原单件入口、独立记录和既存登记的交界。"""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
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
    from signalr_fixture import SignalCase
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
        self.archive = self.enterContext(patch.object(stable.public, "OfficialNuGet")).return_value
        self.archive.get.side_effect = lambda url: ({"url": url, "effectiveUrl": url, "httpStatus": 404}, None)
        self.error = self.enterContext(redirect_stderr(StringIO()))

    def write(self, path, method, data):
        self.calls.append(method)
        book = self.ledger()
        entry = book.records[-1] if len(book.records) > 6 else book.pair.records[-1]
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
        if state == "verified":
            result["main"].update(downloadSha256=item["sha256"], repository={}, signatureMemberSha256="a" * 64,
                                  memberListSha256="b" * 64, signature={})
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

    def use_cli(self, *, login="dusdong", lost=None, status=200, sequence=5):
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
                if sequence == 5:
                    self.assertFalse(self.folder.exists())
                else:
                    self.assertEqual(len(self.ledger().records), sequence - 1)
                return subprocess.CompletedProcess(command, 0, stdout=(login + "\n").encode())
            endpoint = {"POST": stable.hosted.DISPATCH_PATH, "PATCH": f"releases/assets/{300 + sequence}"}[method]
            self.assertEqual(command[8:], ["repos/" + stable.oidc.REPO + "/" + endpoint, "--input", "-", "--include"])
            result = self.write(endpoint, method, json.loads(options["input"]))
            if lost == method:
                raise subprocess.TimeoutExpired(command, 45)
            raw = f"HTTP/2.0 {status}\r\n\r\n".encode() + stable.encoded(result)
            return subprocess.CompletedProcess(command, 0, stdout=raw)

        return self.enterContext(patch.object(subprocess, "run", side_effect=gh))

    def standard_args(self):
        self.prepare_links()
        self.link(5)
        self.link(6)
        # 新意向落盘不改变远端草稿，只有 PATCH 才会添加标记。
        self.enterContext(patch.object(fixture, "sample_draft", return_value=fixture.sample_draft(self.ledger())))
        return self.submit_args(stable.encoded(self.plan_args_for_seven()).decode())

    def start_seven(self):
        self.invoke("submit", *self.standard_args(), cli=stable.main)
        self.check_seven(2)
        return self.work / self.ledger().records[-1]["receipt"]

    def check_seven(self, code):
        self.invoke("reconcile", "--archive", self.names[6], cli=stable.main, code=code)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 3)

    def test_interrupted_readback_then_restart(self):
        folder = self.start_seven()
        original = self.path.read_bytes()
        pending, = folder.iterdir()

        def timeout(item, directory):
            directory.mkdir(parents=True)
            self.partial = directory / "partial"
            self.partial.write_bytes(b"offline")
            raise TimeoutError

        with patch.object(stable.Release, "readback", side_effect=timeout):
            self.check_seven(1)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(folder.iterdir()), [pending])
        self.indexed.add(7)
        self.check_seven(0)
        after = self.path.read_bytes()
        with patch.object(stable.Release, "readback", side_effect=AssertionError):
            self.check_seven(0)
        self.assertEqual(self.path.read_bytes(), after)
        self.assertEqual(self.partial.read_bytes(), b"offline")
        self.assertEqual(len(list(folder.iterdir())), 2)

    def test_interrupted_result_then_restart(self):
        folder = self.start_seven()
        original = self.path.read_bytes()
        self.indexed.add(7)

        def interrupt(path, record):
            self.assertEqual(path.name, "result.json")
            self.partial = path
            path.write_bytes(b"{")
            raise OSError

        with patch.object(stable, "write_durable_json", side_effect=interrupt):
            self.check_seven(1)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(len(list(folder.iterdir())), 1)
        self.check_seven(0)
        self.assertEqual(self.partial.read_bytes(), b"{")
        self.assertEqual(self.ledger().verified_prefix(), 7)

    def test_committed_observation_before_pointer_then_restart(self):
        folder = self.start_seven()
        original = self.path.read_bytes()
        self.indexed.add(7)
        with patch.object(stable.Ledger, "save", side_effect=OSError):
            self.check_seven(1)
        self.assertEqual(self.path.read_bytes(), original)
        records = {path: sha256(path) for path in folder.glob("*/result.json")}
        self.assertEqual(len(records), 2)
        self.assertEqual(self.ledger().verified_prefix(), 6)
        self.check_seven(0)
        self.assertEqual({path: sha256(path) for path in records}, records)
        self.assertEqual(self.ledger().verified_prefix(), 7)

    def test_unreferenced_conflict_and_damaged_history_block(self):
        folder = self.start_seven()
        pending, = folder.iterdir()

        def conflict(item, directory):
            result = self.readback(item, directory) | {"status": "failed"}
            (directory / "receipt.json").write_bytes(stable.encoded(result))
            return result

        with patch.object(stable.Release, "readback", side_effect=conflict), patch.object(
                stable.Ledger, "save", side_effect=OSError):
            self.check_seven(1)
        self.check_seven(1)
        self.assertEqual(self.ledger().records[-1]["status"], "conflict")
        self.indexed.add(7)
        self.check_seven(1)
        self.assertEqual(self.ledger().records[-1]["status"], "conflict")
        before = self.path.read_bytes()
        damaged = folder / ("a" * 32)
        damaged.mkdir()
        self.check_seven(1)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertTrue((pending / "result.json").is_file())
        self.assertEqual(list(damaged.iterdir()), [])

    def test_archive_visible_pdb_missing_stops_standard_before_intent(self):
        self.start_seven()
        self.indexed.add(7)
        self.check_seven(0)
        approval = self.release.approval(self.plan_args_for_seven() | {
            "fileName": self.names[7], "loginRun": "108", "assetId": "308"})
        args = self.submit_args(stable.encoded(approval).decode())
        self.archive.get.side_effect = lambda url: ({"url": url, "effectiveUrl": url, "httpStatus": 200}, b"archive")
        before = self.path.read_bytes()
        self.invoke("submit", *args, cli=stable.main, code=1)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 3)

    def test_standard_cli_after_pair_links(self):
        args = self.standard_args()
        gh = self.use_cli(sequence=7)
        self.invoke("submit", *args, cli=stable.main)
        self.assertEqual(gh.call_count, 3)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 3)
        self.assertEqual(self.ledger().records[-1]["binding"]["runId"], "805")

    def test_standard_cli_unverified_before_intent(self):
        args = self.standard_args()
        before = self.path.read_bytes()
        gh = self.use_cli(sequence=7, login="other")
        self.invoke("submit", *args, cli=stable.main, code=1)
        gh.side_effect = FileNotFoundError("gh")
        self.invoke("submit", *args, cli=stable.main, code=1)
        self.assertEqual(gh.call_count, 2)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)

    def standard_lost_response(self, method):
        args = self.standard_args()
        gh = self.use_cli(sequence=7, lost=method)
        self.invoke("submit", *args, cli=stable.main, code=1)
        self.assertEqual(len(self.ledger().records), 7)
        entry = self.ledger().records[-1]
        self.assertEqual(entry["status"], "intent")
        self.assertEqual(entry["binding"].get("runId"), "805" if method == "PATCH" else None)
        self.assertEqual(entry["permitAttempted"], method == "PATCH")
        self.invoke("submit", *args, cli=stable.main, code=1)
        writes = ["POST", "PATCH"] if method == "PATCH" else ["POST"]
        # 模拟首次运行已结束但受理未证实。重入只准查原末件，不能补发丢失的请求。
        self.facts = {"success": False}
        with patch.object(stable.Release, "unique_run", return_value="805") as lookup:
            self.invoke("reconcile", "--archive", self.names[7], cli=stable.main, code=1)
            self.invoke("reconcile", "--archive", self.names[6], cli=stable.main, code=2)
        self.assertEqual(lookup.call_count, 1 if method == "POST" else 0)
        book = self.ledger()
        current = book.records[-1]
        self.assertEqual(current["binding"], entry["binding"] | {"runId": "805"})
        self.assertEqual(current["status"], "pending")
        self.assertFalse(pair.check_receipt(book, current)["accepted"])
        self.assertEqual(gh.call_count, 1 + len(writes))
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2 + writes)

    def test_standard_cli_lost_dispatch(self):
        self.standard_lost_response("POST")

    def test_standard_cli_lost_permit(self):
        self.standard_lost_response("PATCH")

    def test_standard_explicit_identity_never_switches_to_cli(self):
        args = self.standard_args()
        with patch.object(subprocess, "run", side_effect=AssertionError), patch.object(
                stable, "github_write", side_effect=VerificationError("模拟派发失败")) as write:
            self.invoke("submit", *args, cli=stable.main, code=1)
            self.invoke("submit", *args, cli=stable.main, code=1)
        write.assert_called_once()
        self.assertEqual(write.call_args.args[1], "POST")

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
        gh = self.use_cli(lost="POST")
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
        self.link(5)
        self.link(6)
        self.assertEqual(self.ledger().records[:4], book.records)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)

    def prepare_links(self, *, register=True):
        draft = fixture.sample_draft

        def live(book):
            snapshot = draft(book)
            snapshot["labels"].update(self.labels)
            return snapshot

        self.enterContext(patch.object(fixture, "sample_draft", live))
        self.enterContext(patch.object(existing.public, "draft", live))
        for n in (5, 6):
            self.submit(n)
            self.finish(n)
        if register:
            for n in (3, 4):
                fixture.Session(self, n).complete()

    def plan_link(self, n, code=0):
        return self.invoke("plan-link", "--sequence", n, code=code).encode()

    def link_args(self, n, raw=None):
        path = self.root / f"link-{n}.draft.json"
        path.write_bytes(self.plan_link(n) if raw is None else raw)
        return ["--sequence", n, "--approval", path, "--approval-sha256", sha256(path)]

    def link(self, n):
        return json.loads(self.invoke("link", *self.link_args(n)))

    def history(self):
        return pair.release_history.status({"legacyLedger": self.path.read_bytes()},
                                           {"legacyLedger": sha256(self.path)}, roots={"ledger": self.work})

    def test_links_are_local_ordered_references_only(self):
        self.prepare_links(register=False)
        self.assertIsNone(self.status()["nextLinkSequence"])
        self.plan_link(5, 1)
        fixture.Session(self, 3).complete()
        self.plan_link(5, 1)
        fixture.Session(self, 4).complete()
        before = self.ledger().records
        frozen = self.snapshot()
        prior = self.path.read_bytes()
        with patch.object(existing, "locked", side_effect=AssertionError), patch.object(
                stable.Ledger, "save", side_effect=AssertionError):
            self.plan_link(6, 1)
            self.assertEqual(json.loads(self.plan_link(5))["sequence"], 5)
        self.assertEqual(prior, self.path.read_bytes())
        with patch.object(stable.Ledger, "submit", side_effect=AssertionError), patch.object(
                stable.Ledger, "reconcile", side_effect=AssertionError), patch.object(
                stable.Release, "gate", side_effect=AssertionError):
            for n in (5, 6):
                state = self.status()
                history = self.history()
                self.assertEqual(history["simulatedPrefix"], n - 1)
                self.assertEqual(history["firstBlock"]["reason"], "PAIR_REFERENCE_REQUIRED")
                for key in ("pairLinked", "pairVerified", "pairLedgerSha256", "nextLinkSequence"):
                    self.assertEqual(state[key], history[key])
                self.assertEqual((state["verifiedPrefix"], state["nextLinkSequence"]), (n - 1, n))
                self.assertFalse(state["actionsAllowed"])
                result = self.link(n)
                self.assertEqual((result["verifiedPrefix"], result["firstBlock"]), (n, n + 1))
                self.assertEqual(result["pairLinked"], list(range(5, n + 1)))
                self.assertEqual(self.snapshot(), frozen)
                self.plan_link(n, 1)
        current = self.ledger()
        self.assertEqual(current.records[:4], before)
        for row in current.records[4:]:
            self.assertEqual(row.keys(), {"recordType", "sequence", "ledgerId", "entrySha256",
                                          "receiptSha256", "planSha256"})
            self.assertEqual(row["recordType"], "pairReference")
        self.assertEqual(len(self.history()["attempts"]), 2)
        self.assertEqual(self.history()["firstBlock"]["sequence"], 7)
        self.assertIsNone(self.status()["nextLinkSequence"])
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)
        self.assertEqual(current.expected_labels(), fixture.sample_draft(current)["labels"])
        fields = self.plan_args_for_seven()
        self.assertEqual(current.plan(fields, None)["sequence"], 7)
        with self.assertRaises(VerificationError):
            current.plan(fields | {"loginRun": "105"}, None)
        for n in (5, 6, 13, 14):
            self.plan_link(n, 1)
            with self.assertRaises(VerificationError):
                current.plan(fields | {"fileName": self.names[n - 1]}, None)

    def plan_args_for_seven(self):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(stable.main(["plan", "--archive", self.names[6], "--login-run", "107",
                "--tag-commit", "2" * 40, "--tag-object", "3" * 40, "--workflow-commit", "1" * 40,
                "--draft-id", "200", "--asset-id", "307"]), 0)
        return json.loads(out.getvalue())

    def test_only_the_complete_ledger_can_carry_references_into_transition(self):
        self.prepare_links()
        old = stable.load(stable.INDEX)
        revised = deepcopy(old)
        revised["revision"] = {"parentManifestSha256": old["manifestSha256"]}
        revised["manifestSha256"] = fixture.transition.BATCHES["revised"]
        for row in revised["archives"][12:14]:
            row["sha256"] = "a" * 64
        for n in (5, 6):
            checkpoint = fixture.transition.checkpoint(old, revised, self.ledger())
            self.assertEqual((checkpoint["verified"], checkpoint["blocked"], checkpoint["next"]), (n - 1, n, None))
            self.link(n)
        checkpoint = fixture.transition.checkpoint(old, revised, self.ledger())
        self.assertEqual((checkpoint["verified"], checkpoint["next"]["sequence"]), (6, 7))
        with self.assertRaises(VerificationError):
            fixture.transition.checkpoint(old, revised, self.ledger().records)

    def test_historical_pair_status_offers_no_unavailable_actions(self):
        empty = pair.PairLedger(self.ledger())
        self.assertEqual(empty.status()["nextAction"], "plan")
        self.submit(5)
        pending = self.ledger().pair
        self.assertEqual(pending.status()["nextAction"], "reconcile")
        with patch.dict(self.release.identity, scope="stable-106-publishing"):
            for snapshot in (empty, pending):
                report = snapshot.status()
                self.assertEqual(report["verifiedPrefix"], 2)
                self.assertEqual(report["pairVerified"], [])
                for field in ("nextAction", "nextSequence", "nextLinkSequence"):
                    self.assertIsNone(report[field])
                self.assertIn("原独立账", report["diagnostic"])

    def test_published_positions_cannot_reopen_when_pair_lost_or_replaced(self):
        for n in (3, 4):
            fixture.Session(self, n).complete()
        old = self.ledger()
        self.assertTrue(old.complete_prefix())
        self.assertNotIn("pairVerified", self.history())
        self.prepare_links(register=False)
        book = self.ledger()
        with patch.dict(self.release.identity, scope="stable-106-publishing"):
            for n in (5, 6):
                binding = book.pair.records[n - 5]["binding"]
                self.assertEqual(self.release.historical_approval(binding)["sequence"], n)
                with self.assertRaises(VerificationError):
                    self.release.approval(binding)
                with self.assertRaises(VerificationError):
                    old.require_standard(n)
            self.assertIsNone(book.pair.progress()["nextLinkSequence"])
            with self.assertRaises(VerificationError):
                book.pair.require_current()
            with patch.object(pair, "VERIFIED_PAIR_SHA", book.pair.ledger_sha):
                book.pair.require_current()
                report = book.pair.status()
                self.assertNotIn("diagnostic", report)
                self.assertEqual(report["nextLinkSequence"], 5)
                with self.assertRaises(VerificationError):
                    book.require_standard(7)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)

    def test_link_approval_must_be_exact_independent_and_current(self):
        self.prepare_links()
        original = self.path.read_bytes()
        frozen = self.snapshot()
        args = self.link_args(5)
        with existing.locked(self.work):
            self.invoke("link", *args, code=1)
        self.invoke("link", "--sequence", 5, code=1)
        self.invoke("link", *args[:-1], "0" * 64, code=1)
        self.invoke("link", *args, "--sequence", 5, code=1)
        raw = self.plan_link(5)
        self.invoke("link", *self.link_args(5, raw + b" "), code=1)
        for field in ("prefixSha256", "pairIdentitySha256", "intent", "fileName"):
            with self.subTest(field=field):
                wrong = stable.encoded(json.loads(raw) | {field: "other"})
                self.invoke("link", *self.link_args(5, wrong), code=1)
        self.invoke("link", *self.link_args(6, raw), code=1)
        self.assertEqual(original, self.path.read_bytes())
        self.link(5)
        after = self.path.read_bytes()
        self.invoke("link", *self.link_args(5, raw), code=1)
        self.invoke("link", *self.link_args(6, raw), code=1)
        self.assertEqual(after, self.path.read_bytes())
        self.assertEqual(frozen, self.snapshot())

    def test_link_interrupted_before_and_after_atomic_save(self):
        self.prepare_links()
        frozen = self.snapshot()
        before = self.path.read_bytes()
        args = self.link_args(5)
        save = stable.write_durable_json

        def interrupted(path, state):
            save(path, state)
            raise OSError("模拟原账落盘后中断")

        with patch.object(stable, "write_durable_json", side_effect=OSError("保存前中断")):
            self.invoke("link", *args, code=1)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.status()["pairLinked"], [])
        with patch.object(stable, "write_durable_json", interrupted):
            self.invoke("link", *args, code=1)
        after = self.path.read_bytes()
        self.assertEqual(self.status()["pairLinked"], [5])
        self.invoke("link", *args, code=1)
        self.assertEqual(self.path.read_bytes(), after)
        self.assertEqual(self.snapshot(), frozen)
        self.assertEqual(self.link(6)["pairLinked"], [5, 6])

    def test_pair_growth_and_unverified_symbol(self):
        for n in (3, 4):
            fixture.Session(self, n).complete()
        self.plan_link(5, 1)
        self.submit(5)
        self.reconcile(5, 2)
        self.plan_link(5, 1)
        self.finish(5)
        self.link(5)
        first = self.ledger().records[-1]
        self.submit(6)
        self.plan_link(6, 1)
        self.reconcile(6, 2)
        self.assertEqual(self.history()["firstBlock"]["reason"], "PAIR_VERIFICATION_REQUIRED")
        self.plan_link(6, 1)
        self.finish(6)
        self.link(6)
        self.assertEqual(first, self.ledger().records[4])

    def test_tampered_reference_or_missing_pair_never_counts(self):
        self.prepare_links()
        self.link(5)
        self.link(6)
        state = stable.load(self.path)
        row = state["records"][4]
        for change in ({"sequence": 5.0}, {"planSha256": "0" * 64}, {"entrySha256": "0" * 64},
                       {"receiptSha256": "0" * 64}, {"recordType": "existingEvidence"}, {"extra": 1}):
            with self.subTest(change=change):
                state["records"][4] = row | change
                self.path.write_bytes(stable.encoded(state))
                self.invoke("status", code=1)
                with self.assertRaises(pair.Blocked):
                    self.history()
        state["records"][4] = row
        self.path.write_bytes(stable.encoded(state))
        self.folder.rename(self.root / "missing")
        self.invoke("status", code=1)
        with self.assertRaises(pair.Blocked):
            self.history()

    def test_link_does_not_promote_an_unconfirmed_attempt(self):
        self.prepare_links()
        entry = self.ledger().pair.records[0]
        result = self.folder / entry["receipt"] / entry["observation"] / "result.json"
        before = self.path.read_bytes()
        args = self.link_args(5)
        result.write_bytes(stable.encoded(stable.load(result) | {"accepted": False}))
        self.invoke("link", *args, code=1)
        self.assertEqual(before, self.path.read_bytes())

    def test_signalr_delivery_then_pair_references(self):
        session = SignalCase(self)
        frozen = self.snapshot()
        main = session.verify(3)
        symbols = session.verify(4)
        self.assertEqual(session.steps.call_count, 4)
        self.assertEqual(main["consumption"], symbols["consumption"])
        self.assertEqual([r["httpStatus"] for r in symbols["localCli"]], [403, 201])
        session.observe(4, 1)
        for n in (3, 4):
            session.observe(n)
            plan = session.plan()
            self.assertEqual(plan["delivery"]["officialProcessing"], "unknown")
            self.assertNotIn("accepted", plan["delivery"])
            session.record()
            self.assertEqual(len(self.ledger().records), n)
            session.record(1)
            self.plan(n, code=1)
        self.assertEqual(self.history()["firstBlock"]["reason"], "PAIR_REFERENCE_REQUIRED")
        self.link(5)
        self.link(6)
        self.assertEqual(self.snapshot(), frozen)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)
        self.assertEqual(len(self.history()["attempts"]), 2)
        self.assertEqual(self.history()["firstBlock"]["sequence"], 7)

    def test_signalr_missing_evidence_and_anomalies_block(self):
        session = SignalCase(self)
        session.verify(3)
        session.observe(3)
        original = stable.load(session.proof)
        for changes in ({"schemaVersion": 1}, {"schemaVersion": True}, {"action": "seal"},
                        {"inputs": dict(attempts=[], probe=[])}, {"inputs": original["inputs"] | {"probe": []}}):
            session.proof.write_bytes(stable.encoded(original | changes))
            session.plan(1)
        session.proof.write_bytes(stable.encoded(original))
        session.plan()
        for changes in ({"pending": ["in-flight"]}, {"conflicts": ["replacement"]}, {"suspicious": ["unknown actor"]},
                        {"reviewed": ""}, {"planSha256": "0" * 64}, {"checkedThrough": fixture.timestamp(-900)}):
            session.record(1, **changes)
        session.command(*session.record_args, code=1)
        session.main = "0" * 64
        session.record(1)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.calls, ["POST", "PATCH"] * 2)

    def test_signalr_replay_recomputes_behavior_and_cli(self):
        session = SignalCase(self)
        session.verify(3)
        session.verify(4)
        folder = session.public[4]
        replay = ["verify-signalr", "--sequence", 4, "--replay", folder]
        report = stable.load(folder / "delivery.json")
        inputs = report["inputs"]
        first = inputs["attempts"].pop(0)
        (folder / "delivery.json").write_bytes(stable.encoded(report))
        session.command(*replay, code=1)
        inputs["attempts"].insert(0, first)
        runtime = folder / "probe/runtime.json"
        runtime.write_bytes(stable.encoded(stable.load(runtime) | {"connections": ["same", "same"]}))
        row = next(v for v in inputs["probe"] if v["reference"] == "probe/runtime.json")
        row.update(bytes=runtime.stat().st_size, sha256=sha256(runtime))
        (folder / "delivery.json").write_bytes(stable.encoded(report))
        session.command(*replay, code=1)
        self.assertEqual(self.path.read_bytes(), self.original)
