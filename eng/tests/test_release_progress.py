"""最小脱敏样本。独立构造隔离事件原件，不调用执行器、网络或登录。"""

from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_daily as daily
    import release_progress as progress
    import release_main_progress as main_progress
    from release_contract import Blocked, InvalidInput, encode
    from release_mapping import digest
    from release_verify import manifest
    import release_selection
finally:
    sys.path.pop(0)


def inputs(docs):
    raw = {k: encode(v) for k, v in docs.items()}
    return raw, {k: digest(v) for k, v in raw.items()}


def sample():
    name = "Du.Abp"
    version = "10.6.1"
    repo = "aspnetboilerplate"
    policy = dict(schemaVersion=1, policyId="sample", product=name, releaseLine="10.6",
                  targets=["isolated"], repositories={repo: "https://example.org/sample/source.git"},
                  packageIds=[name], symbols="independent", requiredScenarios=["consumer"], trust="offline-pinned",
                  maxEvidenceAgeSeconds=3600, requiredChecks=sorted(release_selection.CHECKS),
                  acceptanceSha256="a" * 64)
    source = dict(schemaVersion=1, executionCommit="a" * 40, releaseCommit="a" * 40,
                  productionCommits={repo: "b" * 40}, gitlinks={repo: "b" * 40},
                  lockSha256="1" * 64, feedSha256="2" * 64)
    tools = dict(schemaVersion=1, dotnet=daily.oidc.SDK, python="3.11.0", openspec="2.0.0", tools={})
    docs = dict(source=source, policy=policy, toolchain=tools, request=dict(target="isolated"))
    bindings = dict.fromkeys(release_selection.ROLES, "a" * 64) | inputs(docs)[1]
    plan = dict(schemaVersion=1, bindings=bindings, upload=[], reuse=[], excluded=[],
                checks=dict(required=sorted(release_selection.CHECKS), scenarios=[], emptyReason=None))
    packages, archives = [], []
    for n, kind in enumerate(("main", "symbols"), 1):
        key = dict(packageId=name, version=version, kind=kind)
        plan["upload"].append(key | dict(sequence=n, reason="requested", dependencies=[],
                                         prerequisites=[] if n == 1 else [key | {"kind": "main"}]))
        ext, sub = ("nupkg", "feed") if n == 1 else ("snupkg", "symbols")
        data = BytesIO()
        with ZipFile(data, "w") as z:
            z.writestr("lib/net10.0/Abp." + ("dll" if n == 1 else "pdb"), b"sample")
        raw = data.getvalue()
        archives.append(raw)
        row = key | dict(path=f"{sub}/{name}.{version}.{ext}", sourceRole="build", bytes=len(raw), sha256=digest(raw))
        if n == 2:
            row["pdb"] = dict(path="lib/net10.0/Abp.pdb", sha256=digest(b"sample"),
                              guid="01234567-89ab-cdef-0123-456789abcdef", age=1, stamp=3)
        packages.append(row)
    candidate = dict(schemaVersion=1, batchId="local-" + digest(encode(plan)), packages=packages,
                     planSha256=digest(encode(plan)), evidence="3" * 64)
    docs.update(plan=plan, candidate=candidate)
    frozen = manifest(docs, inputs(docs)[1], "2026-01-01T00:00:00Z")
    return dict(manifest=frozen, plan=plan, policy=policy), archives


def registration(frozen, pins, tools, start, end, *, action="publish", count=2):
    binding = daily.binding(frozen, pins)
    approval = binding | dict(preflightSha256=pins["evidence"], tools=tools)
    auth = binding | dict(approvalSha256=digest(encode(approval)), action=action,
                          items=[daily.scope(r) for r in frozen["packages"][:count]], validFrom=start, validUntil=end)
    return approval, auth


def fixture(root):
    docs, archives = sample()
    raw, pins = inputs(docs)
    frozen = docs["manifest"]
    state = root / frozen["batchId"]
    state.mkdir()
    ledger = progress.empty(frozen, pins)
    at = "2026-01-02T00:00:00Z"
    approval, auth = registration(frozen, pins | {"evidence": "e" * 64}, dict.fromkeys(daily.DAILY_TOOLS, "f"*64),
                                  at, "2026-01-03T00:00:00Z")
    item = frozen["packages"][0]
    folder = daily.location(frozen, item, at)
    (state / folder).mkdir()
    intent = "1" * 32
    dispatch = daily.cli_binding(frozen, item, intent, "1")
    facts = dict(preflight=dict(approval=approval, authorization=auth),
                 intent=dict(receipt=folder + "/cliReceipt.json"), dispatch=dispatch,
                 credential=dict(runId="1", runAttempt=1, kind="main"))
    for stage, fact in facts.items():
        entry, receipt = progress.event(item, intent, stage, at, fact, folder)
        (state / entry["evidence"]["path"]).write_bytes(receipt)
        ledger["events"].append(entry)
    (state / daily.ledger_name(frozen)).write_bytes(encode(ledger))
    return docs | dict(ledger=ledger), {"ledger": state}


class ProgressTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.docs, self.roots = fixture(root)
        self.state = self.roots["ledger"]
        self.ledger = self.docs["ledger"]
        self.path = self.state / daily.ledger_name(self.docs["manifest"])

    def view(self):
        return progress.status(*inputs(self.docs), roots=self.roots)

    def test_no_ledger_is_not_a_prefix(self):
        self.docs.pop("ledger")
        report = progress.status(*inputs(self.docs), roots={})
        self.assertIsNone(report["verifiedPrefix"])
        self.assertIsNone(report["simulatedPrefix"])
        self.assertEqual(report["firstBlock"]["reason"], "UNPROVEN")

    def test_readonly_unknown(self):
        with (patch("socket.socket", side_effect=AssertionError), patch("os.open", side_effect=AssertionError),
              patch("subprocess.Popen", side_effect=AssertionError), patch("os.environ", {}),
              patch("pathlib.Path.mkdir", side_effect=AssertionError)):
            report = self.view()
        self.assertEqual((report["simulatedPrefix"], report["verifiedPrefix"]), (0, None))
        self.assertEqual(report["firstBlock"]["reason"], "UNKNOWN")
        self.assertEqual(report["nextAction"], "inspect")
        self.assertEqual(report["attempts"][0]["intentId"], "1" * 32)
        self.assertFalse(any(report[k] for k in ("writeOperations", "externalReads", "externalWrites")))

    def test_untrusted_order_or_prefix(self):
        events = self.ledger["events"]
        for variant in ([], events[1:], events[:-1], events[::-1], events + events,
                        [events[0] | {"sequence": True}, *events[1:]],
                        [events[0] | {"status": "CLOSED"}, *events[1:]]):
            self.ledger["events"] = variant
            self.path.write_bytes(encode(self.ledger))
            with self.assertRaises((Blocked, InvalidInput)):
                self.view()

    def test_missing_or_different_receipt(self):
        event = self.ledger["events"][0]
        path = self.state / event["evidence"]["path"]
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with self.assertRaises(Blocked):
            self.view()
        path.rename(self.state.parent / "receipt")
        with self.assertRaises(Blocked):
            self.view()
        path.symlink_to(self.state.parent / "receipt")
        with self.assertRaises(Blocked):
            self.view()

    def test_cross_batch_policy_and_pinned_read(self):
        self.path.write_bytes(b"{}")
        with self.assertRaises(Blocked):
            self.view()
        self.path.write_bytes(encode(self.ledger))
        self.docs["policy"]["symbols"] = "none"
        with self.assertRaises(Blocked):
            self.view()

    def test_verify_permission_binds_one_item_and_excludes_right_endpoint(self):
        manifest = self.docs["manifest"]
        _, pins = inputs(self.docs)
        start, end = "2026-01-02T00:00:00Z", "2026-01-02T00:00:05Z"
        approval, auth = registration(manifest, pins | dict(evidence="e"*64),
                                      dict.fromkeys(daily.DAILY_TOOLS, "f"*64), start, end, action="verify", count=1)
        first, second = manifest["packages"]
        daily.permission(manifest, pins, approval, auth, first, start, "verify")
        for item, at, override in ((second, start, {}), (first, end, {}), (first, start, dict(action="publish")),
                                   (first, start, dict(items=[daily.scope(first), daily.scope(second)]))):
            with self.assertRaises(Blocked):
                daily.permission(manifest, pins, approval, auth | override, item, at, "verify")
        self.assertEqual(self.view()["nextAction"], "inspect")


class MainCase(unittest.TestCase):
    def setUp(self):
        import test_release_publish as fixtures
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.candidate, self.state = self.root / "candidate", self.root / "state"
        self.state.mkdir()
        self.push = main_progress.push
        self.sample = fixtures.main_sample(self.candidate)
        self.manifest, self.pin, self.grant = self.sample
        self.port = self.push.Isolated(fixtures.EPOCH)
        self.enterContext(patch.object(self.push.version, "read_main", return_value=self.manifest))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("不联网")))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("不启动进程")))
        self.response = fixtures.response

    def begin(self, *codes):
        auth = encode(self.grant)
        self.auth = dict(authorization=auth, authorization_sha256=digest(auth))
        batch = self.push.Batch(encode(self.manifest), self.pin, candidate=self.candidate, **self.auth)
        with patch.object(self.port, "process", side_effect=[self.response(code, "private text") for code in codes]):
            self.push.simulate(batch, state=self.state, port=self.port)

    def inputs(self, rows=None, review=None):
        if rows is None:
            rows = self.push.events(self.state)
        return dict(raw=encode(self.manifest), manifest_sha256=self.pin, candidate=self.candidate,
                    history=rows, history_sha256=digest(encode(rows)), review=review)

    def retry(self, inputs, **kwargs):
        options = self.auth | dict(state=self.state, port=self.port,
                                   failures=encode(main_progress.status(**inputs)["failures"]))
        return main_progress.rerun(**inputs, **(options | kwargs))


class MainProgressTests(MainCase):
    def test_readonly_replay_and_exact_denominator(self):
        self.begin(503, 400, 201)
        path = self.state / "attempts.jsonl"
        before = path.read_bytes()
        with (patch("os.open", side_effect=AssertionError), patch("pathlib.Path.mkdir", side_effect=AssertionError),
              patch.object(self.push, "simulate", side_effect=AssertionError),
              patch.object(main_progress.hosted, "read_run", side_effect=AssertionError)):
            report = main_progress.status(**self.inputs())
            self.assertEqual(main_progress.status(**self.inputs()), report)
        self.assertEqual(before, path.read_bytes())
        self.assertEqual((report["total"], report["cliStarts"], report["httpCount"]), (3, 3, 3))
        first, second, third = report["failures"]["packages"]
        self.assertEqual((first["outcome"], first["attemptCount"]), ("failed", 2))
        self.assertEqual(first["firstFailure"]["outcome"], "temporary")
        self.assertEqual(second["prerequisites"], ["Du.Sample1"])
        self.assertEqual((second["status"], second["stage"]), ("blocked", "blocked"))
        self.assertEqual((third["status"], third["nextAction"]), ("accepted", "verify"))
        self.assertNotIn("private text", str(report))
        self.assertNotIn(str(self.root), str(report))
        self.assertNotIn("permissionSha256", str(report))
        self.assertFalse(report["writeOperations"] or report["externalReads"])

    def test_first_failure_kept_and_consumption_required(self):
        self.begin(409, None)
        initial = main_progress.status(**self.inputs())
        self.assertEqual(initial["packages"][0]["status"], "duplicate")
        self.assertIsNone(initial["httpCount"])
        self.assertEqual(initial["cliStarts"], 2)
        review = main_progress.Review(self.pin, "a"*64, verified=(1,))
        self.retry(self.inputs(review=review))
        for verified, consumed, code in (((1,), True, 1), ((1, 2, 3), False, 1), ((1, 2, 3), True, 0)):
            audit = main_progress.Review(self.pin, "b"*64, verified=verified, consumed=consumed)
            report = main_progress.status(**self.inputs(review=audit))
            self.assertEqual((report["exitCode"], report["total"], report["cliStarts"]), (code, 3, 4))
            self.assertEqual(report["firstFailure"], initial["firstFailure"])
        with patch.object(self.push, "simulate", side_effect=AssertionError):
            self.assertEqual(self.retry(self.inputs(review=audit)), [])

    def test_reject_changed_history_key_receipts_and_mixed_roles(self):
        self.begin(201, 201, 201)
        rows = self.push.events(self.state)
        with self.assertRaises(Blocked):
            main_progress.status(**(self.inputs(rows) | dict(history_sha256="0"*64)))
        for i, change in ((0, dict(selected=[1, 1])), (0, dict(target="other")), (1, dict(publisher="other")),
                          (1, dict(runId="0"*32)), (2, dict(kind="symbols")), (2, dict(sequence=True)),
                          (2, dict(sha256="0"*64)), (2, dict(version="1.0.1")), (3, dict(exitCode=1)),
                          (3, dict(attempt=2)), (3, dict(authorizationSha256="1"*64)),
                          (3, dict(requests=[])), (3, dict(body="secret")), (-1, dict(reason="secret"))):
            with self.subTest(i=i, change=change), self.assertRaises((InvalidInput, Blocked)):
                changed = rows.copy()
                changed[i] = changed[i] | change
                main_progress.status(**self.inputs(changed))
        for variant in (rows[1:], rows + rows, rows[:2] + rows[3:], rows[:3] + rows[4:]):
            with self.assertRaises((InvalidInput, Blocked)):
                main_progress.status(**self.inputs(variant))
        for review in (dict(verified=[1]), main_progress.Review("0"*64, "a"*64),
                       main_progress.Review(self.pin, "a"*64, verified=(1,), conflicts=(1,))):
            with self.assertRaises((InvalidInput, Blocked)):
                main_progress.status(**self.inputs(review=review))

    def test_late_conflict_and_verified_downstream_never_reuploaded(self):
        self.begin(None, None)
        audit = main_progress.Review(self.pin, "a"*64, verified=(2,), conflicts=(1,))
        inputs = self.inputs(review=audit)
        self.assertEqual([p["status"] for p in main_progress.status(**inputs)["packages"]],
                         ["conflict", "blocked", "unknown"])
        self.assertEqual([e["sequence"] for e in self.retry(inputs) if e["event"] == "start"], [3])
        audit = main_progress.Review(self.pin, "b"*64, verified=(2,))
        self.assertEqual([e["sequence"] for e in self.retry(self.inputs(review=audit)) if e["event"] == "start"], [1])

    def test_duplicate_recheck_then_only_newly_ready_key_and_full_exit(self):
        self.begin(409, 201)
        report = main_progress.status(**self.inputs())
        self.assertEqual([p["status"] for p in report["packages"]], ["duplicate", "blocked", "accepted"])
        self.assertEqual((report["exitCode"], report["confirmedStarts"]), (1, 2))
        with patch.object(self.port, "exchange", side_effect=AssertionError):
            conflict = main_progress.Review(self.pin, "a"*64, conflicts=(1,))
            self.assertEqual(self.retry(self.inputs(review=conflict)), [])
        first = main_progress.Review(self.pin, "b"*64, verified=(1,))
        sent = self.retry(self.inputs(review=first))
        self.assertEqual([e["sequence"] for e in sent if e["event"] == "start"], [2])
        seen = main_progress.status(**self.inputs(review=first))
        self.assertEqual([p["status"] for p in seen["packages"]], ["verified", "accepted", "accepted"])
        self.assertEqual(seen["firstFailure"], report["firstFailure"])
        self.assertEqual(seen["exitCode"], 1)
        complete = main_progress.Review(self.pin, "c"*64, verified=(1, 2, 3), consumed=True)
        current = self.inputs(review=complete)
        with patch.object(self.port, "exchange", side_effect=AssertionError):
            self.assertEqual(self.retry(current), [])
        self.assertEqual(main_progress.status(**current)["exitCode"], 0)
        self.assertEqual(self.push.events(self.state), current["history"])

    def test_inspection_only_for_real_bound_runs(self):
        self.begin(201, 201, 201)
        entry = self.push.events(self.state)[0] | dict(event="inspection", stage="step-skipped")
        with self.assertRaisesRegex(Blocked, "inspection"):
            main_progress.status(**self.inputs([entry]))
