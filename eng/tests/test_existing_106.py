"""仅合成身份，断网演练正式解析器、持久化和中断。"""

from contextlib import redirect_stdout
from copy import deepcopy
from datetime import timedelta
from io import StringIO
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Timer
from time import monotonic
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import publish_106_stable as stable
    import existing_106 as existing
    import existing_106_proof as audit
    import rehearse_106_transition as transition
    from verify import VerificationError, require, sha256
finally:
    sys.path.pop(0)


def original(root, name, raw=b"offline-106-simulation"):
    path = root / name
    path.write_bytes(raw)
    return audit.ref(name, raw)


def timestamp(delta=0):
    return (audit.now() + timedelta(seconds=delta)).isoformat()


def sample_draft(book):
    labels = dict.fromkeys(book.release.items, "")
    for row in book.records:
        if "recordType" not in row:
            labels[row["binding"]["fileName"]] = stable.permit(row["binding"])
    return {"labels": labels, "ids": {name: str(301 + i) for i, name in enumerate(book.release.items)}}


def sample_capture(book, args, binding, root):
    root.mkdir()
    active = {"binding": binding, "startedAt": timestamp(), "draft": sample_draft(book),
              "files": [original(root, "download", stable.encoded(binding["subject"]))], "finishedAt": timestamp()}
    raw = stable.encoded(active)
    (root / "observation.json").write_bytes(raw)
    return raw


def sample_downloads(root, binding, observation):
    require((root / "download").read_bytes() == stable.encoded(binding["subject"]), "演练实物变化")
    return {"downloadSha256": binding["subject"]["sha256"]}


class Session:
    def __init__(self, case, n, action="register"):
        self.case, self.n, self.action = case, n, action
        work = case.work
        self.root = work.parent / ("case-" + uuid4().hex)
        root = self.root
        root.mkdir()
        self.first = root / "first"
        self.plan = root / "plan.json"
        self.proof = root / "proof.json"
        self.check = root / "check.json"
        self.options = ["--work", work, "--bundle", case.bundle, "--versions", case.versions,
                        "--revision", case.revision, "--sequence", n, "--action", action]
        self.start = timestamp(-3600)
        self.exclusive = timestamp(-60)
        self.expires = timestamp(900)
        self.requests = []
        self.events = []
        case.assertEqual(self.command("observe-existing", "--output", self.first), 0)
        raw = (self.first / "observation.json").read_bytes()
        self.subject = json.loads(raw)["binding"]["subject"]
        attempts = []
        history = audit.KNOWN.get(n, [(201, 0)])
        for i, (status, code) in enumerate(history):
            name = f"request-{n}-{i}"
            endpoint = "https://www.nuget.org/api/v2/" + ("symbolpackage" if n % 2 == 0 else "package")
            log = (f"Pushing {self.subject['fileName']} to '{endpoint}'...\n"
                   f"PUT {endpoint}/\n{status} {endpoint} 1ms\n").encode()
            req = {"id": name, "status": status}
            attempts.append({"channel": "local-cli", "operation": name, "at": timestamp(-300 + i),
                             "sha256": self.subject["sha256"], "exitCode": code, "requests": [req],
                             "stdout": original(root, name + ".log", log),
                             "exitFile": original(root, name + ".exit", str(code).encode())})
            self.requests.append(name)
            self.events.append(req | {"outcome": "current" if code == 0 else "closed-no-conflict"})
        checks = ["official-cold-restore", "graph", "loaded", "behavior"]
        if n in existing.KEYS:
            checks += ["hangfire", "otlp"]
        end = timestamp()
        self.data = {"action": action, "operator": "offline", "schemaVersion": 1,
                     "subject": self.subject, "first": audit.ref("first/observation.json", raw),
                     "attempts": attempts, "window": {"historyFrom": self.start, "exclusiveFrom": self.exclusive,
                                                       "checkedThrough": end, "expiresAt": self.expires},
                     "consumption": {"subject": self.subject, "checks": checks,
                                     "original": original(root, "consumption")}, **self.coverage(end, "before")}
        if n == 13 and action == "seal":
            self.data["initialization"] = original(root, "authorization")
        self.transform = lambda data: None

    def coverage(self, end, phase):
        official = {"source": "nuget.org-support", "subject": self.subject, "locator": "offline",
                    "publisher": stable.oidc.OWNER, "events": self.events, "obtainedAt": end,
                    "original": original(self.root, phase + "-official", phase.encode())}
        channels = {key: {"subjects": ["offline"], "locator": "offline", "from": self.start,
                          "through": end, "pages": [1], "totalPages": 1, "complete": True,
                          "pending": [], "conflicts": [], "original": original(self.root, phase + "-" + key),
                          "requestIds": self.requests if key in ("nuget", "local-cli") else []}
                    for key in audit.CHANNELS}
        return {"official": official, "channels": channels}

    def confirmed(self, sha, expires):
        end = timestamp()
        data = {"schemaVersion": 1, "secondSha256": sha, "planSha256": sha256(self.plan), "checkedThrough": end,
                **self.coverage(end, "after")}
        self.transform(data)
        self.check.write_bytes(stable.encoded(data))
        return sha256(self.check)

    def command(self, cmd, *more):
        with redirect_stdout(StringIO()) as output:
            rc = stable.main(list(map(str, [cmd, *self.options, *more])))
        if cmd == "plan-existing" and rc == 0:
            self.plan.write_text(output.getvalue())
        return rc

    def prepare(self, data=None):
        self.proof.write_bytes(stable.encoded(self.data if data is None else data))
        self.proof_options = ["--proof", self.proof, "--proof-sha256", sha256(self.proof)]
        return self.command("plan-existing", *self.proof_options)

    def record(self):
        with patch.object(existing, "ask_recheck", side_effect=self.confirmed):
            return self.command("record-existing", *self.proof_options, "--approval", self.plan,
                                "--approval-sha256", sha256(self.plan), "--recheck", self.check)

    def complete(self):
        self.case.assertEqual(self.prepare(), 0)
        self.case.assertEqual(self.record(), 0)


def isolated(case):
    # 仅测试进程中替换外部取证。模拟账本与正式解析器的 scope 不能互用。
    case.enterContext(patch.object(existing, "SCOPE", "offline-106-simulation"))
    case.enterContext(patch.object(existing.public, "draft", sample_draft))
    case.enterContext(patch.object(existing.public, "capture", sample_capture))
    case.enterContext(patch.object(existing.public, "verify_downloads", sample_downloads))
    case.enterContext(patch.object(existing, "check_materials"))


class ExistingTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.bundle = self.versions = self.revision = root / "materials"
        self.work = root / "ledger"
        self.work.mkdir()
        original_init = stable.Release.__init__

        def simulated(release):
            original_init(release)
            release.identity["scope"] = "offline-106-simulation"

        self.enterContext(patch.object(stable.Release, "__init__", simulated))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        for obj, method in ((socket.socket, "connect"), (stable.subprocess, "Popen"), (stable, "github_write"),
                            (stable.oidc, "push_archive"), (stable.oidc, "github")):
            self.enterContext(patch.object(obj, method, side_effect=AssertionError("禁止外部动作")))
        isolated(self)
        self.release = stable.Release()
        self.path = self.work / "ledger.json"
        self.seed(1)

    def ledger(self):
        return stable.Ledger(self.release, self.work)

    def seed(self, n, *, login="100", head="1" * 40):
        book = self.ledger()
        ids = sample_draft(book)["ids"]
        name = list(self.release.items)[n - 1]
        approval = self.release.historical_approval({"fileName": name, "workflowCommit": head,
            "tagCommit": "2" * 40, "tagObject": "3" * 40, "draftId": "200", "assetId": ids[name], "loginRun": login})
        ticket, observation = uuid4().hex, uuid4().hex
        binding = approval | {"intent": ticket, "runId": str(500 + n), "assetsSha256": audit.digest(stable.encoded(ids))}
        folder = self.work / ("evidence-" + ticket) / observation
        folder.mkdir(parents=True)
        public = {"status": "verified", "packageId": binding["packageId"], "version": binding["packageVersion"],
                  "manifestSha256": stable.MANIFEST_SHA}
        if n % 2 == 0:
            public["symbols"] = {}
        receipt = {"binding": binding, "facts": {"success": True}, "status": "verified", "public": public,
                   "accepted": True, "evidence": observation, "proofSha256": None}
        (folder / "result.json").write_bytes(stable.encoded(receipt))
        (folder / "receipt.json").write_bytes(stable.encoded(public))
        book.records.append({"binding": binding, "approvalSha256": audit.digest(stable.encoded(approval)),
                             "permitAttempted": True, "receipt": folder.parent.name, "observation": observation,
                             "receiptSha256": sha256(folder / "result.json"), "createdAt": timestamp(), "status": "verified"})
        book.save()

    def prefix(self, n):
        for i in range(2, n + 1):
            self.seed(i)

    def test_delivery_schema_is_not_a_fallback_for_other_positions(self):
        for n, action in ((2, "register"), (13, "seal")):
            if n == 13:
                self.prefix(12)
            session = Session(self, n, action)
            before = self.path.read_bytes()
            proof = {k: session.data[k] for k in ("first", "window", "subject", "action")}
            proof.update(schemaVersion=2, inputs={}, operator=self.release.identity["publisher"])
            self.assertEqual(session.prepare(proof), 1)
            self.assertEqual(session.command("observe-existing", "--output", session.root / "new",
                                             "--delivery", session.root), 1)
            self.assertEqual(session.prepare(), 0)
            self.assertEqual(before, self.path.read_bytes())

    def test_runner_rejects_historical_targets_before_gate(self):
        self.prefix(14)
        path = self.work.parent / "event.json"
        for n in (3, 4, 13, 14):
            binding = self.ledger().records[n - 1]["binding"]
            inputs = stable.hosted.event_inputs(binding) | {"mode": stable.MODE}
            path.write_bytes(stable.encoded({"inputs": inputs}))
            head = binding["workflowCommit"]
            env = {"GITHUB_EVENT_PATH": str(path), "GITHUB_REPOSITORY": stable.oidc.REPO, "GITHUB_RUN_ATTEMPT": "1",
                   "GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_JOB": stable.MODE,
                   "GITHUB_SHA": head, "GITHUB_WORKFLOW_SHA": head,
                   "GITHUB_WORKFLOW_REF": f"{stable.oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main"}
            with patch.dict(os.environ, env), patch.object(stable.subprocess, "check_output", return_value=head), \
                    patch.object(self.release, "gate", side_effect=AssertionError("禁止访问发送门禁")):
                for action in ("prepare", "check-write", "push"):
                    with self.assertRaisesRegex(VerificationError, "禁止新申请"):
                        self.release.runner(action)

    def test_invalid_path_duplicate_key_and_scope(self):
        self.prefix(2)
        s = Session(self, 3)
        self.assertEqual(s.prepare(), 0)
        with patch.object(existing, "SCOPE", "stable-106-publishing"):
            self.assertEqual(s.record(), 1)
        raw = s.proof.read_bytes()
        s.proof.write_bytes(b'{"action":"register",' + raw[1:])
        self.assertEqual(s.command("plan-existing", "--proof", s.proof, "--proof-sha256", sha256(s.proof)), 1)
        file = s.root / "before-official"
        file.rename(s.root / "real")
        file.symlink_to("real")
        self.assertEqual(s.prepare(), 1)

    def test_seal_before_and_after_interrupt(self):
        self.prefix(12)
        s = Session(self, 13, "seal")
        self.assertEqual(s.prepare(), 0)
        original = existing.write_durable_json

        def interrupted(*args):
            original(*args)
            raise OSError

        with patch.object(existing, "write_durable_json", interrupted):
            self.assertEqual(s.record(), 1)
        self.assertEqual(s.record(), 1)
        Session(self, 13, "link").complete()
        s = Session(self, 14, "seal")
        self.assertEqual(s.prepare(), 0)
        with patch.object(existing, "write_durable_json", side_effect=OSError):
            self.assertEqual(s.record(), 1)
        self.assertEqual(len(self.ledger().records), 13)
        self.assertEqual(len(existing.revision_state(self.work)), 1)
        with self.assertRaises(AssertionError):
            Session(self, 15)

    def test_signalr(self):
        self.prefix(2)
        before = self.ledger().records
        main = Session(self, 3)
        foreign = deepcopy(main.data)
        attempt = foreign["attempts"][0]
        raw = (main.root / attempt["stdout"]["reference"]).read_bytes()
        other = list(self.release.items)[12]
        attempt["stdout"] = original(main.root, "foreign.log",
                                     raw.replace(main.subject["fileName"].encode(), other.encode()))
        self.assertEqual(main.prepare(foreign), 1)
        self.assertEqual(self.ledger().records, before)
        main.complete()
        self.assertEqual(len(self.ledger().records), 3)
        s = Session(self, 4)
        broken = deepcopy(s.data)
        broken["attempts"].pop(0)
        self.assertEqual(s.prepare(broken), 1)
        s.complete()
        book = self.ledger()
        self.assertEqual(book.records[:2], before)
        self.assertEqual([r["recordType"] for r in book.records[2:]], ["existingEvidence"] * 2)
        self.assertEqual(s.record(), 1)
        self.assertEqual(stable.main(["reconcile", "--work", str(self.work), "--archive", s.subject["fileName"]]), 1)
        with self.assertRaises(VerificationError):
            book.recovery_plan({}, "0" * 64)
        old = stable.load(stable.INDEX)
        revised = deepcopy(old)
        revised["revision"] = {"parentManifestSha256": old["manifestSha256"]}
        revised["manifestSha256"] = transition.BATCHES["revised"]
        for row in revised["archives"][12:14]:
            row["sha256"] = "a" * 64
        self.assertEqual(transition.checkpoint(old, revised, book)["verified"], 4)
        with self.assertRaises(VerificationError):
            transition.checkpoint(old, revised, book.records)

    def test_missing_two_and_gap(self):
        with self.assertRaises(AssertionError):
            Session(self, 3)
        Session(self, 2).complete()
        self.assertTrue(self.ledger().complete_prefix())
        with self.assertRaises(AssertionError):
            Session(self, 4)

    def test_archive_identity(self):
        self.prefix(3)
        s = Session(self, 4)
        before = sha256(self.path)
        for i in (0, 1):
            target = s.data["attempts"][i]["stdout"]["reference"]
            log = (s.root / target).read_bytes()
            line, rest = log.split(b"\n", 1)
            for invalid in (rest, log + line, rest + line, line + b"\n" + log,
                            log.replace(b"SignalR", b"Other"), log.replace(b"10.6.0", b"10.6.1"),
                            log.replace(b".snupkg", b".nupkg"), log.replace(b"symbolpackage", b"package", 1),
                            log + b"extra Du.Other.10.6.0.nupkg\n"):
                data = deepcopy(s.data)
                data["attempts"][i]["stdout"] = original(s.root, "invalid.log", invalid)
                self.assertEqual(s.prepare(data), 1)
        self.assertEqual(sha256(self.path), before)
        s.complete()

    def test_partial_recheck_releases_both_locks_before_eof(self):
        self.prefix(12)
        Session(self, 13, "seal").complete()
        s = Session(self, 13, "link")
        self.assertEqual(s.prepare(), 0)
        before = sha256(self.path)
        reader, writer = os.pipe()
        os.write(writer, b"a")
        # 即使旧实现阻塞，测试也会自行关闭写端。
        channel = os.fdopen(writer, "wb")
        timer = Timer(2, channel.close)
        timer.start()
        try:
            with os.fdopen(reader, "r") as stream, patch.object(sys, "stdin", stream):
                check = existing.ask_recheck
                elapsed = []

                def bounded(sha, _):
                    start = monotonic()
                    try:
                        return check(sha, timestamp(.2))
                    finally:
                        elapsed.append(monotonic() - start)

                with patch.object(existing, "ask_recheck", bounded):
                    self.assertEqual(s.command("record-existing", *s.proof_options, "--approval", s.plan,
                                               "--approval-sha256", sha256(s.plan), "--recheck", s.check), 1)
                self.assertTrue(os.get_blocking(reader))
                self.assertEqual(len(elapsed), 1)
                self.assertLess(elapsed[0], 1.5)
                with existing.locked(self.work), existing.locked(existing.revision_root(self.work)):
                    self.assertEqual(sha256(self.path), before)
                    self.assertFalse(list(self.work.parent.glob("link-*.json")))
        finally:
            timer.cancel()
            timer.join()
            channel.close()

    def test_recheck_pipe_and_terminal(self):
        valid = b"c" * 64
        for data in (b"", valid, b"wrong\n", valid + b"1\n", valid + b"ff", valid + b"\r\n", valid + b"\n"):
            r, w = os.pipe()
            os.write(w, data)
            os.close(w)
            with os.fdopen(r, "r") as stream, patch.object(sys, "stdin", stream):
                if data in (valid + b"\n", valid + b"\r\n"):
                    self.assertEqual(existing.ask_recheck("e" * 64, timestamp(1)), valid.decode())
                else:
                    with self.assertRaises(VerificationError):
                        existing.ask_recheck("e" * 64, timestamp(1))
                self.assertTrue(os.get_blocking(r))
        master, slave = os.openpty()
        try:
            with os.fdopen(slave, "r") as terminal, patch.object(sys, "stdin", terminal):
                os.write(master, valid + b"\n")
                self.assertEqual(existing.ask_recheck("e" * 64, timestamp(1)), valid.decode())
                with patch.object(existing.select, "select", side_effect=KeyboardInterrupt):
                    with self.assertRaisesRegex(VerificationError, "取消"):
                        existing.ask_recheck("e" * 64, timestamp(1))
                self.assertTrue(os.get_blocking(slave))
        finally:
            os.close(master)

    def test_history_and_windows(self):
        self.prefix(3)
        s = Session(self, 4)
        before = sha256(self.path)
        for modify in (
                lambda p: p.pop("official"), lambda p: p["official"].update(source="email"),
                lambda p: p["official"].update(subject={}), lambda p: p["official"]["events"].pop(0),
                lambda p: p["official"]["events"][0].update(outcome="pending"),
                lambda p: p["channels"].pop("actions-oidc"),
                lambda p: p["channels"]["web"].update(pages=[]),
                lambda p: p["channels"]["nuget"].update(pending=["later"]),
                lambda p: p["channels"]["other-cli"].update(complete=False),
                lambda p: p["window"].update(expiresAt=s.start),
                lambda p: p["attempts"][0]["requests"][0].update(status=201),
                lambda p: p["attempts"][0].update(exitCode=True),
                lambda p: p["official"]["original"].update(reference="../proof"),
                lambda p: p.update(intent="invalid"), lambda p: p.update(schemaVersion=True)):
            broken = deepcopy(s.data)
            modify(broken)
            self.assertEqual(s.prepare(broken), 1)
        self.assertEqual(sha256(self.path), before)
        s.complete()

    def test_drift_lock_and_orphans(self):
        self.prefix(2)
        s = Session(self, 3)
        self.assertEqual(s.prepare(), 0)
        before = sha256(self.path)
        with existing.locked(self.work):
            self.assertEqual(s.record(), 1)
        s.transform = lambda data: data.update(checkedThrough=s.start)
        self.assertEqual(s.record(), 1)
        s.transform = lambda data: data["channels"]["automation"].update(pending=["queued"])
        self.assertEqual(s.record(), 1)
        s.transform = lambda data: data.update(secondSha256="0" * 64)
        self.assertEqual(s.record(), 1)
        s.transform = lambda data: None
        with patch.object(existing.public, "draft", return_value={}):
            self.assertEqual(s.record(), 1)
        with patch.object(existing, "append", side_effect=OSError):
            self.assertEqual(s.record(), 1)
        self.assertEqual(sha256(self.path), before)
        self.assertEqual(len(self.ledger().records), 2)
        self.path.write_bytes(self.path.read_bytes() + b" ")
        self.assertEqual(s.record(), 1)

    def test_post_commit_interrupt_tamper(self):
        self.prefix(2)
        s = Session(self, 3)
        self.assertEqual(s.prepare(), 0)
        original = existing.append

        def interrupted(*args):
            original(*args)
            raise OSError

        with patch.object(existing, "append", interrupted):
            self.assertEqual(s.record(), 1)
        last = self.ledger().records[-1]
        self.assertEqual(s.record(), 1)
        self.assertEqual(len(self.ledger().records), 3)
        path = self.work.parent / last["evidenceRef"] / "input" / "before-official"
        path.write_text("changed")
        with self.assertRaises(VerificationError):
            self.ledger()

    def test_revision_chain(self):
        self.prefix(12)
        before = sha256(self.path)
        Session(self, 13, "seal").complete()
        self.assertEqual(sha256(self.path), before)
        with self.assertRaises(AssertionError):
            Session(self, 14, "seal")
        s = Session(self, 13, "link")
        self.assertEqual(s.prepare(), 0)
        with existing.locked(existing.revision_root(self.work)):
            self.assertEqual(s.record(), 1)
        with patch.object(stable.Ledger, "save", side_effect=OSError):
            self.assertEqual(s.record(), 1)
        self.assertEqual(sha256(self.path), before)
        index, = self.work.parent.glob("link-*.json")
        original = index.read_bytes()
        self.assertEqual(s.record(), 1)  # 旧核准不含中断留下的索引。
        retry = Session(self, 13, "link")
        retry.complete()
        self.assertEqual(index.read_bytes(), original)
        first = self.ledger().records[-1]
        next_index = existing.link_path(self.work, first, audit.digest(original))
        self.assertEqual(stable.load(next_index)["previousSha256"], audit.digest(original))
        all_links = {p: p.read_bytes() for p in self.work.parent.glob("link-*.json")}
        self.assertEqual(len(all_links), 2)
        self.assertEqual(retry.record(), 1)
        self.assertEqual(all_links, {p: p.read_bytes() for p in self.work.parent.glob("link-*.json")})
        index.write_bytes(original + b" ")
        with self.assertRaises(VerificationError):
            self.ledger()
        index.write_bytes(original)
        self.assertEqual(len(first), 7)
        Session(self, 14, "seal").complete()
        self.assertEqual(first, self.ledger().records[-1])
        Session(self, 14, "link").complete()
        self.assertTrue(self.ledger().complete_prefix())
        self.assertEqual(self.ledger().records[-1]["entryKey"], "otel-symbols")
        self.assertEqual(len(self.ledger().records), 14)
        path = existing.revision_root(self.work) / "ledger.json"
        state = stable.load(path)
        state["entries"][0]["evidenceSha256"] = "0" * 64
        path.write_bytes(stable.encoded(state))
        with self.assertRaises(VerificationError):
            self.ledger()

    def test_new_requests_for_historical_positions_blocked_even_if_404(self):
        self.prefix(14)
        book = self.ledger()
        self.assertFalse(book.complete_prefix())
        for n in (3, 4, 13, 14):
            original = book.records[n - 1]["binding"]
            self.assertEqual(self.release.historical_approval(original)["sequence"], n)
            with self.assertRaises(VerificationError):
                self.release.approval(original)
            with patch.object(self.release, "target_absent", return_value=True):
                with self.assertRaises(VerificationError):
                    self.release.approval(original)
