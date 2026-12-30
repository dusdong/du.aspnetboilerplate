"""范围控制器、真实证据读者与隔离网络和 SDK 替身。测试不读取正式目录。"""

from base64 import b64encode
from collections import Counter
from hashlib import sha512
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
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

    def consume(self, item, items, work, signed, *, external):
        work.mkdir()
        expected = {item["packageId"], *item["prerequisites"]}
        if item["referenceSequence"] == 31:
            expected.add("Du.Abp")
        self.assertEqual(signed.keys(), expected)
        return dict(status="verified", packageId=item["packageId"], version=item["version"])

    def execute(self, last=16, expires="2099-01-01T00:00:00Z"):
        plan = scope.request(self.audit, 15, last, "isolated", expires, isolated=True, root=self.root)
        return scope.execute(self.audit, self.root, self.host, plan, plan, lambda: None)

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


if __name__ == "__main__":
    unittest.main()
