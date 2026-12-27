"""离线替身只替换外部服务、归档和消费进程，不跳过证明、锁、索引及旧读者。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import existing_106 as e
    import otel_delivery as delivery
    import otel_probe as probe
    import publish_106_stable as stable
    import test_existing_106 as fixture
    import test_release_history as history
    from existing_106_proof import digest, ref
    from verify import sha256, VerificationError
finally:
    del sys.path[:2]


def simulated_capture(book, args, binding, root):
    if book:
        return fixture.sample_capture(book, args, binding, root)
    root.mkdir()
    record = dict(binding=binding, startedAt=fixture.timestamp(), finishedAt=fixture.timestamp(),
                  draft=None, files=[fixture.original(root, "download")])
    raw = stable.encoded(record)
    (root / "observation.json").write_bytes(raw)
    return raw


def simulated_probe(store, files, verified):
    e.same(store.get(files[0]).decode(), verified[probe.MAIN]["downloadSha256"], "公开主包与消费不符")
    return dict(job="isolated")


class RevisionTests(unittest.TestCase):
    seed = fixture.ExistingTests.seed
    ledger = fixture.ExistingTests.ledger
    prefix = fixture.ExistingTests.prefix
    view = history.History.view

    def command(self, *argv, code=0):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(stable.main(list(map(str, argv))), code, self.errors.getvalue())
        return out.getvalue()

    def setUp(self):
        fixture.ExistingTests.setUp(self)
        self.errors = self.enterContext(redirect_stderr(StringIO()))
        self.root = self.work.parent
        self.anon = self.root / "anonymous"
        self.cli = self.root / "originals"
        self.cli.mkdir()
        url = "https://www.nuget.org/api/v2/package"
        meta = dict(package=probe.MAIN + ".nupkg", timestamp=fixture.timestamp(-300), sha256=e.REVISION[13][1],
                    keyPresent=True, symbols=False, retry=False)
        log = f"Pushing {meta['package']} to '{url}'...\nPUT {url}/\n201 {url} 5ms\n"
        cli = {"push.log": log.encode(), "push.exit": b"0\n", "push.meta": stable.encoded(meta)}
        for name, raw in cli.items():
            (self.cli / name).write_bytes(raw)
        self.enterContext(patch.object(delivery, "CLI", {k: digest(v) for k, v in cli.items()}))
        self.main = digest(b"isolated-main")
        self.public = {probe.MAIN: {"downloadSha256": self.main}}
        self.enterContext(patch.object(e.public, "capture", simulated_capture))
        self.enterContext(patch.object(e.public, "verify_downloads", return_value=self.public))
        self.enterContext(patch.object(delivery, "materials"))
        self.enterContext(patch.object(probe, "verify", simulated_probe))
        self.enterContext(patch.object(e, "ask_recheck", side_effect=AssertionError))
        self.inputs = ["--bundle", self.bundle, "--versions", self.versions, "--revision", self.revision]
        self.run_args = ["verify-otel-main", *self.inputs, "--cli", self.cli, "--output", self.anon]
        with patch.object(probe, "run", side_effect=lambda path: [
                fixture.original(path.parent, "consumption", self.main.encode())]):
            result = self.command(*self.run_args)
        self.assertEqual(result, self.command("verify-otel-main", "--replay", self.anon))
        self.prefix(12)
        self.before = self.path.read_bytes()
        self.auth = self.root / "approval.json"
        self.authorization = dict(action="seal", batchId=e.BATCH, ledgerId=e.LEDGER, entryKey=e.KEYS[13],
                                  originalRoot=str(self.work), operator=self.release.identity["publisher"],
                                  ledgerSha256=sha256(self.path), parentManifestSha256=stable.MANIFEST_SHA,
                                  revisionManifestSha256=e.readiness.REVISION_SHA, toolsCommit=e.readiness.REVISION_TOOLS,
                                  publicMainSha256=probe.PACKAGES[probe.OTEL][1],
                                  neverCreated=True, noIntent=True, authorizeCreation=True, reviewed="模拟核查原位置")
        self.auth.write_bytes(stable.encoded(self.authorization))

    def observe(self, action, *, code=0, n=13, auth=True):
        self.case = self.root / uuid4().hex
        self.case.mkdir()
        self.args = [*self.inputs, "--work", self.work, "--sequence", n, "--action", action]
        extra = ["--initialization", self.auth] if auth and action == "seal" and n == 13 else []
        self.command("observe-existing", *self.args, "--output", self.case / "first",
                     "--delivery", self.anon, *extra, code=code)
        self.proof = self.case / "proof.json"

    def plan(self, code=0):
        self.proof_args = [*self.args, "--proof", self.proof, "--proof-sha256", sha256(self.proof)]
        text = self.command("plan-existing", *self.proof_args, code=code)
        if code:
            return
        self.approval = self.case / "plan.json"
        self.approval.write_text(text)
        plan = stable.load(self.approval)
        self.assertEqual(plan["delivery"]["officialProcessing"], "unknown")
        self.assertEqual(plan["delivery"]["officialAttribution"], "unknown")
        self.check = dict(schemaVersion=2, operator=plan["operator"], planSha256=sha256(self.approval),
                          exclusiveFrom=fixture.timestamp(-10), checkedThrough=fixture.timestamp(),
                          reviewed="模拟队列和发布者核查", pending=[], suspicious=[], conflicts=[])
        return plan

    def record(self, code=0, **changes):
        check = self.case / "recheck.json"
        check.write_bytes(stable.encoded(self.check | changes))
        self.command("record-existing", *self.proof_args, "--approval", self.approval,
                     "--approval-sha256", sha256(self.approval), "--recheck", check, code=code)

    def seal(self):
        self.observe("seal")
        self.plan()
        self.record()
        self.assertEqual(self.before, self.path.read_bytes())
        self.assertEqual(self.view()["simulatedPrefix"], 12)

    def test_separate_approval_and_restart(self):
        self.seal()
        prior = self.check
        self.record(code=1)
        self.observe("link")
        self.plan()
        self.record(code=1, **prior)
        with e.locked(e.revision_root(self.work)):
            self.record(code=1)
        self.record()
        self.record(code=1)
        report = self.view()
        self.assertEqual((report["simulatedPrefix"], report["firstBlock"]["sequence"]), (13, 14))
        self.assertEqual(len(self.ledger().records[-1]), 7)
        self.assertEqual(len(report["attempts"]), 12)
        self.observe("seal", n=14, code=1)
        self.observe("register", n=15, code=1)
        root = e.revision_root(self.work) / e.revision_state(self.work)[0]["evidenceRef"]
        (root / "input/initialization.json").write_bytes(b"changed")
        with self.assertRaises(VerificationError):
            self.ledger()

    def test_index_interrupted_and_immutable(self):
        self.seal()
        self.observe("link")
        self.plan()
        with patch.object(stable.Ledger, "save", side_effect=OSError):
            self.record(code=1)
        self.assertEqual(self.view()["simulatedPrefix"], 12)
        index, = self.root.glob("link-*.json")
        previous = index.read_bytes()
        self.plan(code=1)
        self.observe("link")
        self.assertEqual(self.plan()["snapshots"]["previousLinkSha256"], digest(previous))
        save = stable.Ledger.save

        def interrupted(book):
            save(book)
            raise OSError

        with patch.object(stable.Ledger, "save", interrupted):
            self.record(code=1)
        self.assertEqual(self.view()["simulatedPrefix"], 13)
        self.record(code=1)
        self.assertEqual(index.read_bytes(), previous)
        index.write_bytes(previous + b" ")
        with self.assertRaises(VerificationError):
            self.ledger()

    def test_initialization_and_lock(self):
        self.observe("seal", auth=False, code=1)
        for change in (dict(neverCreated=False), dict(authorizeCreation=False), dict(noIntent=False),
                       dict(originalRoot="other"), dict(reviewed=""), dict(ledgerSha256="a" * 64),
                       dict(publicMainSha256="b" * 64), dict(toolsCommit="a" * 40)):
            self.auth.write_bytes(stable.encoded(self.authorization | change))
            self.observe("seal", code=1)
        self.auth.write_bytes(stable.encoded(self.authorization))
        self.observe("seal")
        self.plan()
        with e.locked(self.work):
            self.record(code=1)
        for change in (dict(exclusiveFrom=fixture.timestamp()), dict(pending=["unknown"]), dict(reviewed=""),
                       dict(suspicious=["operation"]), dict(conflicts=["same"]), dict(planSha256="0" * 64)):
            self.record(code=1, **change)
        self.assertFalse(e.revision_root(self.work).exists())
        with patch.object(e, "write_durable_json", side_effect=OSError):
            self.record(code=1)
        self.assertTrue(e.revision_root(self.work).exists())
        self.record(code=1)
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_no_fallback_and_intent(self):
        self.observe("seal")
        proof = stable.load(self.proof)
        for change in (dict(schemaVersion=1), dict(schemaVersion=2.0), dict(action="link"),
                       dict(bindingSha256="0" * 64), dict(snapshots={}), dict(window={}), dict(official={})):
            self.proof.write_bytes(stable.encoded(proof | change))
            self.plan(code=1)
        self.proof.write_bytes(stable.encoded(proof))
        with patch.object(e, "now", return_value=e.utc(proof["window"]["expiresAt"])):
            self.plan(code=1)
        self.seed(13)
        self.observe("seal", code=1)
        self.assertEqual(self.ledger().verified_prefix(), 12)

    def test_missing_label_and_changed_archive(self):
        self.observe("seal")
        with patch.object(e.public, "draft", return_value={}):
            self.plan()
            self.record(code=1)
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_different_public_bytes_block_link(self):
        self.seal()
        self.observe("link")
        self.plan()
        capture = e.public.capture

        def drift(*args):
            self.public[probe.MAIN] = dict(downloadSha256="0" * 64)
            return capture(*args)

        with patch.object(e.public, "capture", drift):
            self.record(code=1)
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_anonymous_wrong_binding_and_originals(self):
        self.command("verify-otel-main", "--replay", self.anon, "--cli", self.cli, code=1)
        doc = self.anon / "delivery.json"
        data = stable.load(doc)
        for key in ("parentManifestSha256", "lockSha256", "entryKey", "ledgerId", "batchId"):
            doc.write_bytes(stable.encoded(data | dict(binding=data["binding"] | {key: "other"})))
            self.command("verify-otel-main", "--replay", self.anon, code=1)
        doc.write_bytes(stable.encoded(data))
        raw = (self.anon / "cli/push.log").read_bytes() * 2
        (self.anon / "cli/push.log").write_bytes(raw)
        data["inputs"]["cli"]["push.log"] = ref("cli/push.log", raw)
        doc.write_bytes(stable.encoded(data))
        self.command("verify-otel-main", "--replay", self.anon, code=1)
        (self.cli / "push-retry.log").touch()
        self.command(*self.run_args[:-1], self.root / "other", code=1)
