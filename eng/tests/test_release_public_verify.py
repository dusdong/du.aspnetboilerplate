"""范围控制器、真实证据读者与隔离网络和 SDK 替身。测试不读取正式目录。"""

from base64 import b64encode
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha512
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ENG = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENG), str(ENG / "tests")]
try:
    import release_delivery as delivery
    import release_public_verify as verify
    from release_public_verify import digest, fetch, review, scope, stable, tools
    from test_release_scope import sample
    from test_release_progress import MainCase
finally:
    del sys.path[:2]


def package(name, version, signed):
    data = BytesIO()
    with ZipFile(data, "w") as z:
        z.writestr(name + ".nuspec", f'<package><metadata><id>{name}</id><version>{version}</version>'
                   '<repository type="git" url="test" commit="test" /></metadata></package>')
        z.writestr("lib/test.dll", b"test")
        if signed:
            z.writestr(review.SIGNATURE, b"simulated")
    return data.getvalue()


def pairing(ctx, folder, name, row, inputs, main, symbols):
    docs = [dict(document=f"/_/{i}.cs", url=f"https://raw.githubusercontent.com/test/{i}.cs",
                 sha256=digest(str(i).encode())) for i in range(3)]
    return dict(debug=dict(guid="A" * 32, name="test.pdb", checksum="SHA256:" + "A" * 64), documents=docs)


class Host(scope.Rehearsal):
    verify_batch = verify.verify_batch

    def __init__(self, root, items):
        super().__init__(root)
        self.items, self.signed, self.final = items, {}, root / "final"
        self.base = dict(workflowCommit="a" * 40)

    def row(self, item):
        return dict(sequence=item["referenceSequence"])


class PublicVerification(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.audit = sample()
        self.items = self.audit["items"]
        self.host = Host(self.root, self.items)
        self.host.final.mkdir()
        self.responses, self.packages, self.counts = {}, {}, Counter()
        for n in (1, 15, 17, 19, 23, 31):
            main, symbol = self.items[n:n + 2]
            name, version = main["packageId"], main["version"]
            links = fetch.urls(name, version)
            reg, archive, symbols = links.values()
            self.responses[reg] = stable.encoded({"@id": reg, "listed": True, "packageContent": archive})
            self.responses[archive] = package(name, version, True)
            self.responses[symbols] = name.encode()
            path = self.host.final / f"{name}.nupkg"
            path.write_bytes(package(name, version, False))
            main.update(asset=dict(path="lib/test.dll", sha256=digest(b"test")), sha256=verify.sha256(path))
            if main.get("prior"):
                main["prior"]["sha256"] = main["sha256"]
            symbol.update(asset=dict(path="lib/test.pdb", sha256=digest(b"pdb")), sha256=digest(name.encode()))
            if symbol.get("prior"):
                symbol["prior"]["sha256"] = symbol["sha256"]
            self.packages[name] = dict(version=version, reused=False, repository="test", baseCommit="test",
                                       dll=main["asset"], pdb=symbol["asset"],
                                       nupkg=dict(path=path.name, sha256=main["sha256"]),
                                       snupkg=dict(sha256=symbol["sha256"]))
        manifest = self.host.final / "manifest.json"
        manifest.write_bytes(stable.encoded(dict(packages=self.packages, inputs=dict(external={}))))
        self.enterContext(patch.object(stable, "MANIFEST_SHA", verify.sha256(manifest)))
        for item in self.items:
            item["manifestSha256"] = stable.MANIFEST_SHA
        self.audit["manifestSha256"] = stable.MANIFEST_SHA
        service, certs = fetch.RESOURCES.values()
        self.responses[service] = stable.encoded({"resources": [{"@id": certs, "@type": "RepositorySignatures/5.0.0"}]})
        self.responses[certs] = stable.encoded(dict(allRepositorySigned=True, signingCertificates=[
            dict(fingerprints={review.SHA256_OID: review.ENGINE_CERT})]))
        self.responses = {fetch.endpoint(url): data for url, data in self.responses.items()}
        self.clock, self.pdb_at = 0, 0
        self.owner, self.pdb, self.timeout = "dusdong", b"pdb", False
        self.source_status, self.changed_source = 200, False
        self.get = self.enterContext(patch.object(verify.public.OfficialNuGet, "get", side_effect=self.request))
        self.enterContext(patch.object(tools, "execute", side_effect=self.execute_tool))
        self.pair = self.enterContext(patch.object(verify, "pairing", side_effect=pairing))
        self.consumer = self.enterContext(patch.object(verify.consumption, "consume", side_effect=self.consume))
        self.enterContext(patch.object(verify.report, "HTTPSConnection", side_effect=self.connection))
        self.enterContext(patch.object(verify, "getproxies", return_value={}))
        self.enterContext(patch.object(scope.time, "monotonic", lambda: self.clock))
        self.enterContext(patch.object(scope.time, "sleep", self.advance))

    def advance(self, seconds):
        self.clock += seconds

    def request(self, url, headers=None):
        self.counts[url] += 1
        if url.startswith(verify.public.SYMBOLS):
            self.assertEqual(headers["SymbolChecksumValidationSupported"], "1")
            data = self.pdb if self.clock >= self.pdb_at else None
        else:
            data = self.responses[url]
        return dict(httpStatus=404 if data is None else 200, effectiveUrl=url, url=url), data

    def connection(self, host, timeout):
        self.assertEqual((host, timeout), ("raw.githubusercontent.com", 20))
        response = BytesIO()
        response.status = self.source_status

        def request(method, path):
            self.assertEqual(method, "GET")
            self.counts[path] += 1
            if self.timeout and path == "/test/1.cs" and self.counts[path] == 1:
                raise TimeoutError()
            response.write(b"wrong" if self.changed_source else Path(path).stem.encode())
            response.seek(0)

        return SimpleNamespace(request=request, getresponse=lambda: response, close=lambda: None)

    def execute_tool(self, work, env, log, args):
        self.assertEqual(env["HOME"], str(work / "home"))
        self.assertEqual(env["TMPDIR"], str(work / "tmp"))
        self.assertFalse(set(env) & {"GH_TOKEN", "GITHUB_TOKEN", "NUGET_API_KEY"})
        output = tools.SDK
        if args[0] == "nuget":
            key = log.parent.name
            self.counts[key] += 1
            body = (work.parent / key / "frozen.nupkg").read_bytes()
            content = b64encode(sha512(body).digest()).decode()
            output = (f"Verifying {key}\nContent hash: {content}\nSignature type: Repository\n"
                      f"Service index: {scope.SOURCE}\nOwners: {self.owner}\n"
                      f"  SHA256 hash: {review.ENGINE_CERT}\ntrace:  SHA256 hash: {'1'*64}\n"
                      f"Timestamp: 12/24/2026 00:08:46\n  SHA256 hash: {'2'*64}\ntrace:  SHA256 hash: {'3'*64}\n"
                      f"Successfully verified package '{key}'.\n")
        log.write_text(output)
        return dict(command=["dotnet", *args], exitCode=0, logSha256=verify.sha256(log),
                    startedAt="2026-12-25T00:00:00Z", finishedAt="2026-12-25T00:00:01Z")

    def consume(self, item, items, work, signed, *, external, check):
        check()
        work.mkdir()
        expected = {item["packageId"], *item["prerequisites"]}
        if item["referenceSequence"] == 31:
            expected.add("Du.Abp")
        self.assertEqual(signed.keys(), expected)
        return dict(status="verified", packageId=item["packageId"], version=item["version"])

    def execute(self, last=16, expires="2099-01-01T00:00:00Z", check_source=lambda: None):
        plan = scope.request(self.audit, 15, last, "isolated", expires, isolated=True, root=self.root)
        return scope.execute(self.audit, self.root, self.host, plan, plan, check_source)

    def verify(self, sequence):
        item = self.items[sequence]
        work = scope.location(self.root, item) / "checks"
        return self.host.verify_batch(item, work, lambda: None)

    def test_long_index_lag_source_timeout_and_replay(self):
        self.pdb_at, self.timeout = 39 * 60, True
        result = self.execute()
        self.assertEqual(result["ordinary"]["verified"], [15, 16])
        self.assertGreaterEqual(self.clock, self.pdb_at)
        self.assertEqual(result["cost"]["verificationRounds"], 3)
        self.assertEqual(result["cost"]["targetRequests"], 2)
        self.assertEqual(result["cost"]["indexWaitSeconds"], self.clock)
        self.assertEqual([self.counts[f"/test/{i}.cs"] for i in range(3)], [1, 2, 1])
        self.assertEqual(len(list(self.root.rglob("failure-00.json"))), 1)
        self.assertEqual(self.counts["Du.Abp.RedisCache.0.2.0"], 1)
        self.assertEqual(self.pair.call_count, 1)
        self.assertEqual(self.consumer.call_count, 1)
        self.assertTrue(all(v == 1 for k, v in self.counts.items() if "symbolpackage/" in k))
        self.host = Host(self.root, self.items)
        before = self.counts.copy()
        self.assertEqual(self.verify(15)["verification"]["performed"], [])
        self.assertEqual(self.verify(16)["symbols"]["source"]["documents"], 3)
        self.assertEqual(self.counts, before)
        self.assertEqual(self.consumer.call_count, 1)
        replay = self.execute()
        self.assertTrue(all(replay["cost"][k] == 0 for k in scope.batch.METRICS))
        draft = delivery.prepare(self.audit, replay)
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["verified"], [])
        self.assertEqual(len(draft["missing"]), 53 + 6 + 1)

    def test_restart_after_budget_preserves_consumer_and_archive(self):
        self.pdb_at, self.audit["batchWaitSeconds"] = 30, 30
        with self.assertRaisesRegex(scope.Blocked, "总预算"):
            self.execute()
        self.host = Host(self.root, self.items)
        result = self.execute(expires="2099-01-02T00:00:00Z")
        self.assertEqual(result["cost"]["targetRequests"], 0)
        self.assertEqual(self.consumer.call_count, 1)
        self.assertEqual(self.pair.call_count, 1)
        self.assertEqual(self.counts["Du.Abp.RedisCache.0.2.0"], 1)

    def test_four_workers_share_dependency_signatures(self):
        before = os.environ.copy()
        self.assertEqual(self.execute(18)["ordinary"]["verified"], [15, 16, 17, 18])
        self.assertEqual(os.environ.copy(), before)
        self.assertEqual(self.counts["Du.Abp.10.6.0"], 1)
        self.assertEqual(self.consumer.call_count, 2)
        self.assertEqual(self.pair.call_count, 2)

    def test_restore_lag_and_bad_behavior(self):
        self.consumer.side_effect = [verify.consumption.IndexPending(), dict(status="isolated")]
        self.assertEqual(self.verify(15)["reason"], "restore-index")
        with self.assertRaisesRegex(verify.VerificationError, "签后消费"):
            self.verify(15)
        self.assertEqual(self.counts["Du.Abp.RedisCache.0.2.0"], 1)

    def test_transitive_dependency_and_missing_exact_package(self):
        name = "Du.Abp.Zero.Common"
        registration, archive, _ = fetch.urls(name, "10.6.0").values()
        url = fetch.endpoint(archive)
        data, self.responses[url] = self.responses[url], None
        self.assertEqual(self.verify(31)["reason"], "public-index")
        self.consumer.assert_not_called()
        self.responses[url] = data
        self.assertEqual(self.verify(31)["status"], "verified")
        self.assertEqual(self.counts[fetch.endpoint(registration)], 1)
        self.assertEqual(self.counts[url], 2)
        self.assertEqual(self.counts["Du.Abp.10.6.0"], 1)
        self.assertEqual(self.verify(23)["status"], "verified")
        self.assertEqual(self.counts["Du.Abp.Web.Common.10.6.0"], 1)

    def test_source_proxy_keeps_original_https_host_and_checks_receipt(self):
        verify.getproxies.return_value = {"https": "http://proxy.test:3128"}
        doc = dict(url="https://raw.githubusercontent.com/test/0.cs", document="/_/0.cs", sha256=digest(b"0"))
        with patch.object(verify, "proxy_bypass", return_value=False), patch.object(verify, "HTTPSConnection") as connect:
            client = connect.return_value
            response = client.getresponse.return_value.__enter__.return_value
            response.status, response.read.return_value = 200, b"0"
            output = self.root / "proxy"
            verify.fetch_document(output, doc)
            connect.assert_called_once_with("proxy.test", 3128, timeout=20)
            client.set_tunnel.assert_called_once_with("raw.githubusercontent.com", 443)
            client.request.assert_called_once_with("GET", "/test/0.cs")
            self.assertEqual((output / "document-00.cs").read_bytes(), b"0")
            self.assertEqual(review.read(output / "request-00.json"), doc | dict(http=200, evidence="document-00.cs"))
            response.read.return_value = b"other"
            with self.assertRaisesRegex(verify.VerificationError, "远程源码"):
                verify.fetch_document(self.root / "changed", doc)
            response.status = 302
            with self.assertRaisesRegex(verify.VerificationError, "源码未取得"):
                verify.fetch_document(self.root / "redirect", doc)
            with self.assertRaisesRegex(verify.VerificationError, "源码来源"):
                verify.fetch_document(self.root / "foreign", doc | dict(url="https://other.test/0.cs"))
            self.assertEqual(client.request.call_count, 3)

    def test_source_proxy_bypass_and_timeout(self):
        verify.getproxies.return_value = {"https": "http://proxy.test:3128"}
        with patch.object(verify, "proxy_bypass", return_value=False), patch.object(verify, "HTTPSConnection") as connect:
            connect.return_value.request.side_effect = TimeoutError()
            self.assertEqual(self.verify(16)["reason"], "source-timeout")
            self.assertTrue(list(self.root.rglob("failure-00.json")))
        with patch.object(verify, "proxy_bypass", return_value=True):
            self.assertEqual(self.verify(16)["status"], "verified")

    def test_source_missing_or_foreign_bytes(self):
        self.source_status = 404
        self.assertEqual(self.verify(16)["reason"], "source-unavailable")
        self.source_status = 408
        self.assertEqual(self.verify(16)["reason"], "source-timeout")
        self.source_status, self.changed_source = 200, True
        with self.assertRaisesRegex(verify.VerificationError, "远程源码"):
            self.verify(16)
        self.assertEqual(self.pair.call_count, 1)
        self.assertEqual(self.counts["/test/1.cs"], 0)

    def test_environment_change_rechecks_in_a_new_directory(self):
        self.verify(15)
        self.host.base["workflowCommit"] = "b" * 40
        self.verify(15)
        self.assertEqual(len(list(self.root.glob("public-*"))), 2)
        self.assertEqual(self.consumer.call_count, 2)

    def test_archive_and_pdb_conflicts_are_terminal(self):
        url = next(url for url in self.responses if "symbolpackage/du.abp.rediscache" in url)
        archive = self.responses[url]
        self.responses[url] = b"wrong"
        with self.assertRaisesRegex(verify.VerificationError, "同名符号"):
            self.verify(16)
        self.responses[url], self.pdb = archive, b"wrong"
        with self.assertRaisesRegex(verify.VerificationError, "公开服务 PDB"):
            self.verify(16)
        self.assertEqual(self.counts["/test/0.cs"], 0)

    def test_revoked_during_source_read_and_resume(self):
        def revoke(seconds):
            self.advance(seconds)
            (self.root / "STOP").touch()

        self.timeout = True
        with patch.object(scope.time, "sleep", revoke), self.assertRaisesRegex(scope.Blocked, "停止"):
            self.execute()
        self.assertEqual(self.counts["/test/1.cs"], 1)
        self.assertEqual(scope.current(self.root, self.items[16], True)[0], "accepted")
        (self.root / "STOP").unlink()
        self.host = Host(self.root, self.items)
        self.assertEqual(self.execute()["cost"]["targetRequests"], 0)
        self.assertEqual(self.counts["/test/0.cs"], 1)
        self.assertEqual(self.pair.call_count, 1)

    def test_bad_owner_and_changed_pin(self):
        self.owner = "other"
        with self.assertRaisesRegex(verify.VerificationError, "身份"):
            self.verify(15)
        self.owner = "dusdong"
        self.verify(15)
        self.host.signed["Du.Abp.RedisCache"] = "0" * 64
        with self.assertRaisesRegex(verify.VerificationError, "签后件"):
            self.verify(15)

    def test_changed_document_rejected_before_network(self):
        self.verify(16)
        document = next(self.root.rglob("document-00.cs"))
        document.write_bytes(b"changed")
        self.get.reset_mock()
        with self.assertRaisesRegex(verify.VerificationError, "原件"):
            self.verify(16)
        self.get.assert_not_called()

    def test_all_documents_and_wait_only_poll(self):
        docs = [dict(document=f"/_/{i}.cs", url=f"https://raw.githubusercontent.com/test/{i}.cs",
                     sha256=digest(str(i).encode())) for i in range(589)]
        self.pair.side_effect = lambda *args: pairing(*args) | dict(documents=docs)
        self.pdb_at = 30
        scans = []

        def source():
            scans.append((self.clock, self.counts["/test/0.cs"], self.counts["/test/588.cs"]))

        self.execute(check_source=source)
        self.assertTrue(scans)
        self.assertIn((30, 1, 1), scans)
        self.assertFalse(any(first and not last for _, first, last in scans))
        self.assertEqual([self.counts[f"/test/{i}.cs"] for i in range(589)], [1]*589)
        self.assertEqual(len(list(self.root.glob("*/checks/*/document-*/verified-*.json"))), 589)
        self.assertEqual(self.verify(16)["symbols"]["source"]["documents"], 589)

    def test_source_drift_blocks_item_and_restart_rechecks(self):
        def source():
            if self.counts["/test/0.cs"]:
                raise scope.Blocked("来源漂移")

        with self.assertRaisesRegex(scope.Blocked, "来源漂移"):
            self.execute(check_source=source)
        self.assertEqual(scope.current(self.root, self.items[16], True)[0], "accepted")
        self.assertFalse(list(self.root.glob("*/checks/*/remote/verified-*.json")))
        self.host = Host(self.root, self.items)
        before = self.counts.copy()
        with self.assertRaisesRegex(scope.Blocked, "来源漂移"):
            self.execute(check_source=source)
        self.assertEqual(self.counts, before)
        self.assertEqual(self.execute()["cost"]["targetRequests"], 0)

    def test_stop_during_document_prevents_next_read_and_success(self):
        original = verify.report.fetch_sources

        def stop(folder, docs):
            result = original(folder, docs)
            (self.root / "STOP").touch()
            return result

        with patch.object(verify.report, "fetch_sources", stop), self.assertRaisesRegex(scope.Blocked, "停止"):
            self.execute()
        self.assertEqual(self.counts["/test/1.cs"], 0)
        self.assertFalse(list(self.root.glob("*/checks/*/document-*/verified-*.json")))
        self.assertEqual(scope.current(self.root, self.items[16], True)[0], "accepted")


    def test_main_repository_signature_and_exact_owner(self):
        name, version = next(iter(self.packages.items()))
        key = name + "." + version["version"]
        item = dict(packageId=name, version=version["version"], **version["nupkg"])
        client = verify.public.OfficialNuGet(20)
        ctx = SimpleNamespace(client=client, host=self.host, poll=lambda: None, check=lambda: None)
        with patch.object(client, "owners", return_value={"owners": ["other"]}):
            with self.assertRaises(verify.VerificationError):
                verify._main_download(ctx, verify.directory(self.root / "wrong"), item, version, None)
        with patch.object(client, "owners", return_value={"owners": [self.owner]}):
            result = verify._main_download(ctx, verify.directory(self.root / "same"), item, version, None)
            self.assertEqual(result["signature"]["state"], "verified")
            self.assertNotEqual(result["downloadSha256"], item["sha256"])
            self.assertEqual(self.counts[key], 1)
            self.owner = "other"
            with self.assertRaises(verify.VerificationError):
                verify._main_download(ctx, verify.directory(self.root / "mismatch"), item, version, None)
        self.assertFalse(any(".snupkg" in url for url in self.counts))


class MainBatchTests(MainCase):
    def setUp(self):
        super().setUp()
        self.mirror = verify.directory(self.root / "mirror")
        self.evidence = verify.directory(self.root / "proof")
        self.manifest.update(policy=dict(repositories={"repo": "test"}), versions=dict(packages=[]),
                             consumption=[], bindings={})
        checks = {}
        for item in self.manifest["packages"]:
            name = item["packageId"]
            key = name + "." + item["version"]
            file = key + ".nupkg"
            url = fetch.urls(name, item["version"])
            item.update(sourceCommit="test", delivery="independent")
            raw = package(name, item["version"], False)
            item.update(sha256=digest(raw), bytes=len(raw))
            (self.candidate / item["path"]).write_bytes(raw)
            (self.mirror / (key + ".json")).write_bytes(verify.encode(
                {"@id": url["registration.json"], "packageContent": url[file], "listed": True}))
            self.archive(name)
            self.manifest["versions"]["packages"].append(dict(packageId=name, assemblyName="test", repository="repo"))
            self.manifest["consumption"].append(self.push.daily.key(item))
            checks[name] = dict(main=item["sha256"], sourceCommit="test", dllSha256=digest(b"test"))
        proof = verify.encode(dict(checks=dict(packages=checks, commands={})))
        (verify.directory(self.evidence / "evidence") / "preflight.json").write_bytes(proof)
        self.manifest["bindings"]["evidence"] = digest(proof)
        self.pin = digest(verify.encode(self.manifest))
        self.grant["scope"] = self.push.scope(self.manifest, self.pin)
        self.begin(409, None)
        self.consumer = self.enterContext(patch.object(verify.consumption, "consume_main",
                                                       return_value={"status": "missing-debugger"}))

    def archive(self, name, **edits):
        path = self.mirror / (name + ".1.0.0.nupkg")
        with ZipFile(BytesIO(package(name, "1.0.0", False))) as source:
            contents = {key: source.read(key) for key in source.namelist()}
        contents[review.SIGNATURE] = b"isolated"
        with ZipFile(path, "w") as target:
            for key, value in (contents | edits).items():
                if value is not None:
                    target.writestr(key, value)

    def args(self):
        return {key: value for key, value in self.inputs().items() if key != "review"}

    def observe(self, work, previous=None):
        return verify.verify_main_batch(**self.args(), evidence_root=self.evidence, work=self.root / work,
                                        isolated=self.mirror, previous=previous)

    def test_partial_duplicate_late_conflict_and_sticky_recheck(self):
        missing = self.mirror / "Du.Sample1.1.0.0.json"
        missing.rename(self.mirror / "missing")
        result, facts = self.observe("partial")
        self.assertEqual(result["packages"][0]["status"], "duplicate")
        self.assertEqual(result["exitCode"], 1)
        self.assertEqual(facts.verified, (2, 3))
        self.consumer.assert_not_called()
        (self.mirror / "missing").rename(missing)
        result, facts = self.observe("seen", (self.root / "partial", facts.evidence_sha256))
        self.assertEqual(facts.verified, (1, 2, 3))
        self.assertEqual((result["total"], result["exitCode"]), (3, 1))
        self.assertEqual(result["attempts"][0]["outcome"], "duplicate")
        self.assertEqual(result["consumer"]["status"], "missing-debugger")
        self.archive("Du.Sample1", **{"lib/test.dll": b"other"})
        result, facts = self.observe("late", (self.root / "seen", facts.evidence_sha256))
        self.assertEqual([r["status"] for r in result["packages"]], ["conflict", "blocked", "verified"])
        self.assertEqual(facts.conflicts, (1,))
        self.archive("Du.Sample1")
        _, latest = self.observe("again", (self.root / "late", facts.evidence_sha256))
        self.assertEqual(latest.conflicts, (1,))
        self.consumer.assert_called_once()

    def test_exact_registration_and_all_archive_members(self):
        for i, edits in enumerate(({"lib/test.dll": None}, {"test.pdb": b"pdb"},
                                   {"Du.Sample1.nuspec": b"changed"}, {review.SIGNATURE: b"wrong"})):
            with self.subTest(edits=edits):
                self.archive("Du.Sample1", **edits)
                report, facts = self.observe("bad-" + str(i))
                self.assertEqual(facts.conflicts, (1,))
                self.assertTrue(report["verification"][0]["downloadSha256"])
        self.archive("Du.Sample1")
        path = self.mirror / "Du.Sample1.1.0.0.json"
        current = review.read(path)
        for i, change in enumerate(({"listed": False}, {"@id": "wrong"}, {"packageContent": "wrong"})):
            path.write_bytes(verify.encode(current | change))
            self.assertEqual(self.observe("changed-" + str(i))[1].conflicts, (1,))
        self.consumer.assert_not_called()

    def test_read_only_originals_and_target_separation(self):
        result, facts = self.observe("saved")
        args = self.args() | dict(record=(self.root / "saved", facts.evidence_sha256))
        replay, same = verify.read_main_batch(**args)
        self.assertEqual(same, facts)
        self.assertEqual(replay, result | dict(writeOperations=False))
        self.assertNotIn(str(self.root), str(result))
        self.assertFalse(replay["externalReads"])
        (self.root / "saved/Du.Sample1/registration/registration.json").write_bytes(b"bad")
        with self.assertRaises(verify.Blocked):
            verify.read_main_batch(**args)
        with self.assertRaises(self.push.version.InvalidInput):
            verify.verify_main_batch(**self.args(), evidence_root=self.evidence, work=self.root / "forbidden")
        self.assertFalse((self.root / "forbidden").exists())


class InspectorTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.sources = dict(source=b"source", debug=(tools.INSPECTOR / "Program.cs").read_bytes())
        self.enterContext(patch.object(tools, "inspector_sources", return_value=self.sources))
        self.enterContext(patch.object(verify.shutil, "which", return_value=sys.executable))
        self.enterContext(patch.object(tools, "execute", side_effect=self.execute))
        self.host = SimpleNamespace(base=dict(workflowCommit="a"*40))
        self.waiting = Event()
        self.started = Event()
        self.builds = []
        self.guard = scope.BatchGuard(lambda: None, lambda: None)
        self.fail_build = self.parallel = False
        self.sdk = tools.SDK

    def execute(self, folder, env, log, args):
        content = self.sdk
        if args[0] == "build":
            self.builds.append(args[1])
            if self.parallel and len(self.builds) == 1:
                self.started.set()
                self.assertTrue(self.waiting.wait(5))
            if self.fail_build:
                raise OSError("构建中断")
            content = args[1]
            for suffix in (".dll", ".deps.json", ".runtimeconfig.json"):
                path = log.parent / ("bin/Release/net10.0/InspectDll" + suffix)
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(content)
        log.write_text(content)
        return dict(command=["dotnet", *args], exitCode=0, logSha256=verify.sha256(log),
                    startedAt="2026-12-25T00:00:00Z", finishedAt="2026-12-25T00:00:01Z")

    def load(self, index):
        work = self.root / str(index)
        ctx = verify.Checks(self.host, dict(manifestSha256=stable.MANIFEST_SHA), work, self.guard)
        return verify.inspectors(ctx, work, digest(b"source"))[1]

    def concurrent(self):
        self.parallel = True

        def waiting(*args, **kwargs):
            self.waiting.set()
            return wait(*args, **kwargs)

        wait = verify.wait
        with patch.object(verify, "wait", waiting), ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.load, 0)
            self.assertTrue(self.started.wait(5))
            second = pool.submit(self.load, 1)
        return first, second

    def test_concurrent_first_use_and_separate_execution(self):
        results = [f.result() for f in self.concurrent()]
        results.extend(self.load(i) for i in range(2, 19))
        self.assertEqual(len(self.builds), 2)
        self.assertEqual(len({proof["attempt"] for proof in results}), 1)
        for index, result in enumerate(results):
            for path, pin in result["files"].items():
                self.assertEqual(verify.sha256(self.root / str(index) / path), pin)
        self.guard = scope.BatchGuard(lambda: None, lambda: None)
        self.assertNotEqual(self.load(19)["attempt"], results[0]["attempt"])
        self.assertEqual(len(self.builds), 4)

    def test_build_failure_propagates_without_retry(self):
        self.fail_build = True
        for future in self.concurrent():
            with self.assertRaisesRegex(OSError, "构建中断"):
                future.result()
        with self.assertRaisesRegex(OSError, "构建中断"):
            self.load(2)
        self.assertEqual(len(self.builds), 1)
        self.assertFalse(list(self.root.rglob("build.json")))

    def test_waiter_can_stop_while_builder_is_busy(self):
        stop = Event()

        def poll():
            if stop.is_set():
                raise scope.Blocked("等待中止")

        def waiting(*args, **kwargs):
            stop.set()

        self.guard = scope.BatchGuard(poll)
        self.parallel = True
        with patch.object(verify, "wait", waiting), ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.load, 0)
            self.assertTrue(self.started.wait(5))
            try:
                with self.assertRaisesRegex(scope.Blocked, "等待中止"):
                    pool.submit(self.load, 1).result(timeout=4)
            finally:
                self.waiting.set()
            with self.assertRaisesRegex(scope.Blocked, "等待中止"):
                first.result()
        self.assertFalse(list(self.root.rglob("build.json")))

    def test_changed_inspector_or_environment_is_rejected(self):
        result = self.load(0)
        self.sdk = "wrong"
        with self.assertRaisesRegex(verify.VerificationError, "SDK"):
            self.load(1)
        self.sdk = tools.SDK
        self.sources["source"] = b"changed"
        with self.assertRaisesRegex(verify.VerificationError, "输入漂移"):
            self.load(2)
        self.sources["source"] = b"source"
        with patch.object(tools, "CONFIG", "changed"), self.assertRaisesRegex(verify.VerificationError, "环境漂移"):
            self.load(3)
        shared, = self.root.rglob(result["attempt"])
        dll = shared / "source/bin/Release/net10.0/InspectDll.dll"
        dll.write_bytes(b"wrong")
        with self.assertRaisesRegex(verify.VerificationError, "摘要"):
            self.load(4)
        self.assertEqual(len(self.builds), 2)


if __name__ == "__main__":
    unittest.main()
