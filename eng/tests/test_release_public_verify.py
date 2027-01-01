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
    import release_scenarios as scenarios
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


    def test_signed_baseline_needs_both_same_bytes_and_live_verification(self):
        name, row = next(iter(self.packages.items()))
        url = fetch.endpoint(list(fetch.urls(name, row["version"]).values())[1])
        data = self.responses[url]
        frozen = row["nupkg"] | dict(sha256=digest(data))
        (self.host.final / frozen["path"]).write_bytes(data)
        item = dict(packageId=name, version=row["version"], **frozen)
        row = row | dict(nupkg=frozen, signedBaseline=True)
        client = verify.public.OfficialNuGet(20)
        ctx = SimpleNamespace(client=client, host=self.host, poll=lambda: None, check=lambda: None)
        with patch.object(client, "owners", return_value={"owners": [self.owner]}):
            result = verify._main_download(ctx, verify.directory(self.root / "ok"), item, row, None)
            self.assertEqual(result["signature"]["state"], "verified")
            self.assertEqual(result["downloadSha256"], item["sha256"])
            self.owner = "other"
            with self.assertRaises(verify.VerificationError):
                verify._main_download(ctx, verify.directory(self.root / "wrong-owner"), item, row, None)
            self.owner = verify.public.OWNER
            self.responses[url] = data + b"changed"
            with self.assertRaisesRegex(verify.VerificationError, "签后主包变化"):
                verify._main_download(ctx, verify.directory(self.root / "drift"), item, row, None)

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

    def public_sources(self, *, proxy=True, drift=None):
        self.manifest["target"] = self.push.PUBLIC
        repository = "https://github.com/sample/framework.git"
        self.manifest["policy"]["repositories"]["repo"] = repository
        item = self.manifest["packages"][0]
        item.pop("delivery")
        item.update(repository=repository, sourceCommit="a" * 40)
        proof = self.evidence / "evidence/preflight.json"
        data = review.read(proof)
        check = data["checks"]["packages"][item["packageId"]]
        logs = verify.directory(self.evidence / "inspection/logs")
        files = ["Abp/Check.cs", "Other.cs", "Last.cs"]
        self.docs = [dict(name="/_/src/" + f, hash=digest(f.encode()), embedded=True,
                          algorithm="sha256", generated=False) for f in files]
        prefix = "https://raw.githubusercontent.com/sample/framework/" + item["sourceCommit"] + "/src/"
        links = {doc["name"]: prefix + f for doc, f in zip(self.docs, files)}
        if drift:
            drift(self.docs, links)
        source = dict(documents=self.docs, sourceLink=dict(documents=links), issues=[], assembly=dict(name="Abp"))
        (logs / "Du.Sample1-net10.0-Abp-source.log").write_bytes(verify.encode(source))
        (logs / "Du.Sample1-net10.0-Abp-debug.log").write_bytes(verify.encode({"guid": "test"}))
        asset = dict(path="lib/test.dll", sha256=digest(b"test"))
        check.update(sourceCommit=item["sourceCommit"], targets=[dict(
            assembly=source["assembly"], tfm="net10.0", dll=asset, pdb=asset, codeView={"guid": "test"},
            documentsSha256=digest(verify.encode(self.docs)), sourceLinkSha256=digest(verify.encode(source["sourceLink"])))])
        proof.write_bytes(verify.encode(data))
        self.manifest["bindings"]["evidence"] = digest(proof.read_bytes())
        self.pin = digest(verify.encode(self.manifest))
        hosted = verify.progress.hosted
        self.grant["scope"] = self.push.scope(self.manifest, self.pin)
        authorization = verify.encode(self.grant)
        batch = self.push.Batch(verify.encode(self.manifest), self.pin, candidate=self.candidate,
                                authorization=authorization, authorization_sha256=digest(authorization))
        state = verify.directory(self.root / "remote-state")
        rid = "1" * 32
        (state / (rid + ".json")).write_bytes(verify.encode(hosted._inputs(batch, "8", rid)))
        self.time = batch.end
        self.enterContext(patch.object(hosted.time, "time", side_effect=lambda: self.time))
        permit = verify.encode(dict(schemaVersion=1, target=self.push.PUBLIC, batchId=self.manifest["batchId"],
            manifestSha256=self.pin, authorizationSha256=digest(authorization), roundId=rid, actions=["verify"],
            startsAt=self.grant["expiresAt"], expiresAt="2026-12-31T07:00:00Z"))
        self.enabled = True
        self.inspection = hosted.Inspection(batch, state=state, draft="8", round_id=rid, action="verify",
            permit=permit, permit_sha256=digest(permit),
            recheck=lambda action: digest(permit) if action == "verify" and self.enabled else None)

        def download(ctx, folder, entry, row, isolated):
            key = entry["packageId"] + "." + entry["version"]
            archive = verify.directory(folder / key) / (key + ".nupkg")
            archive.write_bytes((self.mirror / archive.name).read_bytes())
            return dict(downloadSha256=digest(archive.read_bytes()), signature=dict(state="verified"))

        self.download = self.enterContext(patch.object(verify, "_main_download", side_effect=download))
        self.enterContext(patch.object(verify, "getproxies", return_value={"https": "http://proxy.test:8080"}))
        self.enterContext(patch.object(verify, "proxy_bypass", return_value=not proxy))
        self.connect = self.enterContext(patch.object(verify if proxy else verify.report, "HTTPSConnection"))
        self.response = self.connect.return_value.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.read.side_effect = [f.encode() for f in files]

    def public_review(self, work, previous=None):
        return verify.verify_main_batch(**self.inputs_without_events(), evidence_root=self.evidence,
                                        work=self.root / work, previous=previous, inspection=self.inspection)

    def inputs_without_events(self):
        return self.args() | dict(history=[], history_sha256=digest(verify.encode([])))

    def test_evaluated_breakpoint_requires_matching_production_asset(self):
        self.public_sources()
        item = self.manifest["packages"][0]
        check = review.read(self.evidence / "evidence/preflight.json")["checks"]["packages"][item["packageId"]]
        args = (self.evidence / "inspection/logs", item, check, self.candidate / item["path"], item["repository"])
        point = dict(document=self.docs[1]["name"], line=3)
        target = dict(packageId=item["packageId"], tfm="net10.0", assembly="Abp", point=point)
        with patch.object(verify, "_POINTS", {}):
            documents, points = verify._documents(*args, [target])
            self.assertEqual(points, {"Abp": documents[1] | point})
            for change in (dict(tfm="net8.0"), dict(packageId="other"), dict(assembly="other"),
                           dict(point=None), dict(point=point | dict(document="/_/src/missing.cs"))):
                with self.subTest(change=change), self.assertRaises(verify.VerificationError):
                    verify._documents(*args, [target | change])

    def test_scenario_coverage_bound_to_tool_and_preflight(self):
        root = ENG.parent
        tools = {p: verify.sha256(root / p) for p in scenarios.SCENARIO_TOOLS}
        entry = dict(assemblyName="Abp", repository="aspnetboilerplate", frameworks=["net10.0"])
        topology = dict(schemaVersion=3, projects={"Du.Core": entry}, probes={"Du.Core": "consumer"})
        manifest = dict(schemaVersion=3, topology=topology, toolchain=dict(tools=tools), bindings={"source": "pin"},
                        packages=[dict(packageId="Du.Core")], reuse=[])
        targets = scenarios.select(manifest | dict(upload=manifest["packages"]))
        proof = dict(checks=dict(coverage=targets), bindings=manifest["bindings"])
        self.assertEqual(verify._coverage(manifest, proof), targets)
        for changed in (dict(checks={}), dict(checks=dict(coverage=[])), dict(bindings={})):
            with self.assertRaises(verify.VerificationError):
                verify._coverage(manifest, proof | changed)
        tools[next(iter(tools))] = "0" * 64
        with self.assertRaises(verify.VerificationError):
            verify._coverage(manifest, proof)

    def test_verify_needs_independent_live_permission_before_reads(self):
        self.public_sources()
        with self.assertRaisesRegex(verify.Blocked, "inspect.required"):
            verify.verify_main_batch(**self.inputs_without_events(), evidence_root=self.evidence,
                                     work=self.root / "no-permit")
        self.enabled = False
        with self.assertRaisesRegex(verify.Blocked, "revoked"):
            self.public_review("revoked")
        self.assertFalse((self.root / "revoked").exists())
        self.download.assert_not_called()
        self.connect.assert_not_called()

    def test_expiry_between_sources_stops_before_next_read(self):
        self.public_sources()
        def first():
            self.time += 3600
            return b"Abp/Check.cs"
        self.response.read.side_effect = first
        with self.assertRaisesRegex(verify.Blocked, "expired"):
            self.public_review("expired")
        self.assertEqual((self.connect.call_count, self.download.call_count), (1, 1))
        self.consumer.assert_not_called()
        self.assertFalse((self.root / "expired/review.json").exists())

    def test_each_public_restore_checks_immediately_before_start(self):
        root = self.root / "probes"
        root.mkdir()
        for name in ("Probe.csproj", "Program.cs"):
            (root / name).write_bytes(b"fixture")
        proof = dict(projectSha256=digest(b"fixture"), probeSha256=digest(b"fixture"))
        self.public_sources()
        with patch.object(self.push.version.local, "Dotnet") as constructor:
            cli = constructor.return_value
            cli.restore.side_effect = RuntimeError("first restore")
            def check():
                self.inspection.check("verify", self.pin)
            for mode in ("candidate", "explicit"):
                reason = "first restore" if mode == "candidate" else "expired"
                with self.assertRaisesRegex(RuntimeError, reason):
                    verify.consumption._main_probe(root, proof, root / mode, verify.consumption.probe.NUGET,
                                                   {}, explicit=mode == "explicit", check=check)
                self.time += 3600
            cli.restore.assert_called_once()

    def test_each_nuget_https_request_rechecks_permission(self):
        from urllib.request import HTTPSHandler

        self.public_sources()
        def check():
            self.inspection.check("verify", self.pin)
        opener = verify.build_opener(verify.ProxyHandler({}), verify._CheckedRedirect(check))
        with patch.object(HTTPSHandler, "https_open", side_effect=TimeoutError) as get:
            with self.assertRaises(TimeoutError):
                opener.open(self.push.PUBLIC)
            self.enabled = False
            with self.assertRaisesRegex(verify.Blocked, "revoked"):
                opener.open(self.push.PUBLIC)
            get.assert_called_once()

    def test_verify_revoked_before_consumer_never_closes_batch(self):
        self.public_sources()
        def revoke(*args, check, **kwargs):
            self.enabled = False
            check()
        self.consumer.side_effect = revoke
        with self.assertRaisesRegex(verify.Blocked, "revoked"):
            self.public_review("during-restore")
        self.assertFalse((self.root / "during-restore/review.json").exists())

    def test_main_proxy_resume_preserves_originals_and_order(self):
        self.public_sources()
        self.response.read.side_effect = [b"Abp/Check.cs", TimeoutError(), b"Other.cs", b"Last.cs"]
        first, facts = self.public_review("partial")
        self.assertEqual(facts.verified, (2, 3))
        self.assertEqual(first["verification"][0]["reason"], "source-timeout")
        remote = self.root / "partial/Du.Sample1/remote"
        self.assertEqual(review.read(remote / "failure-01.json")["error"], "TimeoutError")
        prior = self.root / "partial", facts.evidence_sha256
        _, complete = self.public_review("complete", prior)
        self.assertEqual(complete.verified, (1, 2, 3))
        self.assertEqual(self.download.call_count, 3)
        self.assertEqual(self.connect.call_count, 4)
        self.connect.return_value.set_tunnel.assert_called_with("raw.githubusercontent.com", 443)
        folder = self.root / "complete"
        rows = review.read(folder / "Du.Sample1/remote/remote.json")
        self.assertEqual([r["document"] for r in rows], [d["name"] for d in self.docs])
        self.assertEqual([r["evidence"] for r in rows], [f"document-{i:02d}.cs" for i in range(3)])
        self.assertEqual(rows[0], review.read(remote / "request-00.json"))
        self.assertEqual(verify.read_main_batch(**self.inputs_without_events(), record=prior)[1], facts)
        self.public_review("again", (folder, complete.evidence_sha256))
        self.assertEqual((self.download.call_count, self.connect.call_count), (3, 4))
        (folder / "Du.Sample1/remote/document-00.cs").write_bytes(b"changed")
        with self.assertRaises(verify.Blocked):
            verify.read_main_batch(**self.inputs_without_events(), record=(folder, complete.evidence_sha256))

    def test_main_legacy_flat_receipts_keep_original_observation(self):
        self.public_sources(proxy=False)
        folder = self.root / "legacy"
        self.public_review("legacy")
        # 合成无分项时间的旧格式，不修改任何历史样本。
        original = review.read(folder / "review.json")
        original["observedAt"] = "2026-12-31T12:00:00Z"
        for row in original["packages"]:
            del row["packageObservedAt"]
            row.pop("sourceObservedAt", None)
        raw = verify.encode(original)
        (folder / "review.json").write_bytes(raw)
        legacy = folder, digest(raw)
        self.assertEqual(verify.read_main_batch(**self.inputs_without_events(), record=legacy)[1].verified, (1, 2, 3))
        result, facts = self.public_review("new", legacy)
        self.assertEqual(facts.verified, (1, 2, 3))
        row = result["verification"][0]
        self.assertEqual(row["sourceObservedAt"], [original["observedAt"]] * 3)
        self.assertEqual(row["packageObservedAt"], original["observedAt"])
        self.assertEqual(row["remote"], original["packages"][0]["remote"])
        self.assertEqual((self.download.call_count, self.connect.call_count), (3, 3))

    def test_main_source_address_is_bound_before_download(self):
        self.public_sources()
        original = review.read(self.evidence / "inspection/logs/Du.Sample1-net10.0-Abp-source.log")
        item = self.manifest["packages"][0]
        proof = self.evidence / "evidence/preflight.json"
        for before, after in (("raw.githubusercontent.com", "other.invalid"),
                              ("a" * 40, "b" * 40), ("Last.cs", "Later.cs")):
            source = original | {"sourceLink": {"documents": {
                key: url.replace(before, after) for key, url in original["sourceLink"]["documents"].items()}}}
            (self.evidence / "inspection/logs/Du.Sample1-net10.0-Abp-source.log").write_bytes(verify.encode(source))
            check = review.read(proof)["checks"]["packages"][item["packageId"]]
            check["targets"][0]["sourceLinkSha256"] = digest(verify.encode(source["sourceLink"]))
            with self.subTest(before=before), self.assertRaisesRegex(verify.VerificationError, "生产源码路径"):
                verify._documents(self.evidence / "inspection/logs", item, check,
                                  self.mirror / "Du.Sample1.1.0.0.nupkg", item["repository"])
        self.connect.assert_not_called()

    def test_main_direct_redirect_is_terminal(self):
        self.public_sources(proxy=False)
        self.response.status = 302
        _, facts = self.public_review("redirect")
        self.assertEqual(facts.conflicts, (1,))
        self.connect.assert_called_once_with("raw.githubusercontent.com", timeout=20)
        self.response.read.assert_not_called()
        _, latest = self.public_review("again", (self.root / "redirect", facts.evidence_sha256))
        self.assertEqual(latest.conflicts, (1,))
        self.assertEqual(self.connect.call_count, 1)

    def test_main_direct_digest_conflict_is_terminal(self):
        self.public_sources(proxy=False)
        self.response.read.side_effect = [b"Abp/Check.cs", b"mismatch"]
        _, facts = self.public_review("conflict")
        self.assertEqual(facts.conflicts, (1,))
        self.assertEqual((self.root / "conflict/Du.Sample1/remote/document-01.cs").read_bytes(), b"mismatch")
        self.public_review("again", (self.root / "conflict", facts.evidence_sha256))
        self.assertEqual(self.connect.call_count, 2)

    def test_main_wrong_source_prevents_any_source_request(self):
        def drift(docs, links):
            key = docs[-1]["name"]
            links[key] = links[key].replace("sample/framework", "other/framework")
        self.public_sources(drift=drift)
        self.assertEqual(self.public_review("wrong")[1].conflicts, (1,))
        self.connect.assert_not_called()

    def test_accepted_continues_and_only_awaits_missing_registration(self):
        self.state = verify.directory(self.root / "accepted-state")
        self.begin(202, 201, 201)
        history = self.push.events(self.state)
        self.assertEqual([r["sequence"] for r in history if r["event"] == "start"], [1, 2, 3])
        self.assertEqual(len({r["authorizationSha256"] for r in history}), 1)
        pending = self.mirror / "Du.Sample1.1.0.0.json"
        pending.rename(self.mirror / "wait")
        with patch.object(self.port, "exchange", side_effect=AssertionError):
            result, facts = self.observe("pending")
            self.assertEqual((result["exitCode"], facts.verified), (1, (2, 3)))
            self.assertEqual(result["packages"][0]["nextAction"], "verify")
            self.assertEqual(self.retry(self.inputs(review=facts)), [])
            (self.mirror / "wait").rename(pending)
            result, facts = self.observe("indexed", (self.root / "pending", facts.evidence_sha256))
            self.assertEqual(facts.verified, (1, 2, 3))
            self.assertEqual(result["exitCode"], 1)
            self.assertEqual(self.retry(self.inputs(review=facts)), [])
        self.assertEqual(self.push.events(self.state), history)

    def test_duplicate_inspection_and_explicit_authorized_rerun_are_separate(self):
        pending = self.mirror / "Du.Sample1.1.0.0.json"
        pending.rename(self.mirror / "wait")
        history = self.push.events(self.state)
        with patch.object(self.port, "exchange", side_effect=AssertionError):
            result, facts = self.observe("inspect")
            self.assertEqual(result["packages"][0]["nextAction"], "inspect")
            self.assertEqual(self.push.events(self.state), history)
        with patch.object(self.port, "process", return_value=self.response(409)):
            sent = self.retry(self.inputs(review=facts), selected=(1,))
        self.assertEqual([r["sequence"] for r in sent if r["event"] == "start"], [1])
        self.assertEqual({r["authorizationSha256"] for r in history + sent}, {self.auth["authorization_sha256"]})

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
