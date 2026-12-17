"""用合成包验证隔离试装、摘要和续作判定。"""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import subprocess
import json
from pathlib import Path
import sys
import tarfile
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import npm_candidate as npm
finally:
    sys.path.pop(0)


def sample():
    return {"name": npm.NAME, "version": npm.VERSION, "license": "MIT",
            "description": "经典 ASP.NET Boilerplate 的 Angular 适配器",
            "publishConfig": {"registry": "https://registry.npmjs.org/", "access": "public", "tag": "latest"},
            "exports": {".": {"types": "./types/new.d.ts", "default": "./fesm2022/new.mjs"},
                        "./package.json": {"default": "./package.json"}},
            "dependencies": {"tslib": "^2.8.1"},
            "peerDependencies": {"@angular/core": npm.ANGULAR, "@angular/common": npm.ANGULAR,
                                 "rxjs": "^7.8.2"}}


def pack(manifest, omit=None, extra=None, readme="sample"):
    stream = BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        files = {"package.json": json.dumps(manifest), "README.md": readme, "LICENSE": "sample",
                 "types/new.d.ts": "export {};", "fesm2022/new.mjs": "export {};", "fesm2022/new.mjs.map": "{}"}
        for key, value in [*files.items(), *(extra or {}).items()]:
            if key != omit:
                item = tarfile.TarInfo("package/" + key)
                item.size = len(value.encode())
                archive.addfile(item, BytesIO(value.encode()))
    return stream.getvalue()


class CandidateTests(unittest.TestCase):
    def test_fixed_commit(self):
        # 使用独立的临时 Git 对象库，不依赖 CI 初始化子模块。
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter = root / "abp-ng2-module"
            for repo in (root, adapter):
                subprocess.run(["git", "init", "--bare", "--quiet", "--object-format=sha1", repo / ".git"],
                               check=True)

            def git(repo, *args, data=b""):
                return subprocess.check_output(["git", f"--git-dir={repo / '.git'}", *args],
                                               input=data).decode().strip()

            def commit(repo, entry):
                tree = git(repo, "mktree", data=(entry + "\n").encode())
                person = "fixture <fixture@example.invalid> 1700000000 +0000"
                body = f"tree {tree}\nauthor {person}\ncommitter {person}\n\nfixture\n"
                return git(repo, "hash-object", "-w", "-t", "commit", "--stdin", data=body.encode())

            lock = b"fixture lock\n"
            blob = git(adapter, "hash-object", "-w", "--stdin", data=lock)
            component = commit(adapter, f"100644 blob {blob}\tyarn.lock")
            release = commit(root, f"160000 commit {component}\tabp-ng2-module")
            wrong = commit(root, f"160000 commit {'a' * 40}\tabp-ng2-module")
            archive, out = root / "sample.tgz", root / "fixed"
            archive.write_bytes(pack(sample()))
            with patch.multiple(npm, ROOT=root, ADAPTER_COMMIT=component, LOCK_SHA256=sha256(lock).hexdigest()):
                digest = npm.freeze(archive, out, release)
                index, _ = npm.verify(out, digest)
                self.assertEqual(index["source"], "fixed-commit")
                self.assertEqual(index["provenance"], {"releaseCommit": release, "adapterCommit": component,
                                                        "yarnLockSha256": sha256(lock).hexdigest()})
                self.assertEqual(npm.verify(out, digest, release)[0], index)
                for bad in ("HEAD", release[:8], "0" * 40, wrong):
                    with self.subTest(bad=bad), self.assertRaises(ValueError):
                        npm.freeze(archive, root / "bad", bad)
                    self.assertFalse((root / "bad").exists())
                with self.assertRaises(ValueError):
                    npm.verify(out, digest, wrong)
                with patch.object(npm, "LOCK_SHA256", "0" * 64), self.assertRaisesRegex(ValueError, "yarn.lock"):
                    npm.verify(out, digest)
                for field in ("adapterCommit", "yarnLockSha256", "releaseCommit"):
                    changed = deepcopy(index)
                    changed["provenance"][field] = "a" * 40
                    (out / "index.json").write_bytes(npm.index_bytes(changed))
                    with self.subTest(field=field), self.assertRaises(ValueError):
                        npm.verify(out, digest)
                working = root / "working"
                npm.freeze(archive, working)
                with self.assertRaises(ValueError):
                    npm.verify(working, digest, release)
                forged = npm.inspect(archive.read_bytes())
                forged["source"] = "fixed-commit"
                (working / "index.json").write_bytes(npm.index_bytes(forged))
                with self.assertRaises(ValueError):
                    npm.verify(working, digest)

    def test_reject_old_copy(self):
        manifest = sample()
        del manifest["description"]
        with self.assertRaisesRegex(ValueError, "description"):
            npm.inspect(pack(manifest))
        with self.assertRaisesRegex(ValueError, "description"):
            npm.inspect(pack({**sample(), "description": "独立维护的隔离候选"}))
        with self.assertRaisesRegex(ValueError, "README"):
            npm.inspect(pack(sample(), readme="当前 `13.1.0` 仅为隔离候选"))

    def test_publish_config(self):
        manifest = sample()
        config = manifest.pop("publishConfig")
        with self.assertRaisesRegex(ValueError, "publishConfig"):
            npm.inspect(pack(manifest))
        with self.assertRaisesRegex(ValueError, "publishConfig"):
            npm.inspect(pack({**manifest, "publishConfig": {**config, "extra": True}}))
        for field, wrong in (("access", "restricted"), ("tag", "next"), ("registry", "other")):
            missing = config.copy()
            del missing[field]
            for value in (missing, {**config, field: wrong}):
                with self.subTest(value=value), self.assertRaisesRegex(ValueError, "publishConfig"):
                    npm.inspect(pack({**manifest, "publishConfig": value}))

    def test_rxjs_peer(self):
        manifest = sample()
        peers = manifest["peerDependencies"]
        del peers["rxjs"]
        with self.assertRaisesRegex(ValueError, "RxJS"):
            npm.inspect(pack(manifest))
        for value in ("^7.8.1", "7.8.2", "*"):
            peers["rxjs"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "RxJS"):
                npm.inspect(pack(manifest))

    def test_identity_and_inputs(self):
        for change in ({"name": "abp-ng2-module"}, {"version": "13.0.0"}, {"private": True},
                       {"peerDependencies": {}}, {"dependencies": {}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                npm.inspect(pack({**sample(), **change}))
        for key in ("LICENSE", "README.md", "package.json", "types/new.d.ts", "fesm2022/new.mjs",
                    "fesm2022/new.mjs.map"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "缺少"):
                npm.inspect(pack(sample(), omit=key))
        for key in ("../outside", "README.md", ".npmrc"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                npm.inspect(pack(sample(), extra={key: "other"}))
        manifest = sample()
        manifest["exports"]["."]["default"] = "./fesm2022/../new.mjs"
        with self.assertRaisesRegex(ValueError, "越界"):
            npm.inspect(pack(manifest))

    def test_freeze_once_and_compare_independent_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / "source.tgz", Path(tmp) / "out"
            source.write_bytes(pack(sample()))
            digest = npm.freeze(source, out)
            index, data = npm.verify(out, digest)
            self.assertEqual(data, source.read_bytes())
            self.assertEqual(index["sha256"], sha256(data).hexdigest())
            self.assertEqual(index["source"], "working-copy")
            with self.assertRaises(FileExistsError):
                npm.freeze(source, out)
            (out / "index.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "交接清单"):
                npm.verify(out, digest)
            changed = pack({**sample(), "description": "changed"})
            (out / "candidate.tgz").write_bytes(changed)
            (out / "index.json").write_bytes(npm.index_bytes(npm.inspect(changed)))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                npm.verify(out, digest)

    def test_no_upload_even_if_manifest_claims_authorization(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / "source.tgz", Path(tmp) / "out"
            source.write_bytes(pack({**sample(), "authorized": True, "ready": True}))
            digest = npm.freeze(source, out)
            command = [sys.executable, "-B", npm.__file__]
            check = subprocess.run(command + ["verify", out, digest], capture_output=True, text=True, check=True)
            self.assertIn("禁止上传", check.stdout)
            upload = subprocess.run(command + ["publish", out, digest], capture_output=True)
            self.assertEqual(upload.returncode, 2)

    def test_loopback_only(self):
        data = pack(sample())
        client = build_opener(ProxyHandler({}))
        with npm.registry(npm.inspect(data), data) as server:
            worker = Thread(target=server.serve_forever, args=(0.05,))
            worker.start()
            try:
                self.assertEqual(server.server_address[0], "127.0.0.1")
                url = f"http://127.0.0.1:{server.server_port}/@du-abp%2fabp-ng2-module"
                with client.open(url, timeout=3) as response:
                    versions = json.load(response)["versions"]
                self.assertEqual(list(versions), [npm.VERSION])
                dist = versions[npm.VERSION]["dist"]
                with client.open(dist["tarball"], timeout=3) as response:
                    self.assertEqual(response.read(), data)
                self.assertEqual(dist["integrity"], npm.integrity(data))
                for path, method, code in (("", "PUT", 501), ("/other", "GET", 404)):
                    with self.assertRaises(HTTPError) as failure:
                        client.open(Request(url + path, method=method), timeout=3)
                    self.assertEqual(failure.exception.code, code)
                    failure.exception.close()
            finally:
                server.shutdown()
                worker.join()

    def test_registry_dependency_resolution_matches_archive(self):
        data = pack(sample())
        index = npm.inspect(data)
        dist = {"integrity": npm.integrity(data), "tarball": npm.REGISTRY + npm.TARBALL}
        version = {**sample(), "dist": dist, "optionalDependencies": {}, "peerDependenciesMeta": {}}
        metadata = {"name": npm.NAME, "versions": {npm.VERSION: version},
                    "dist-tags": {"latest": npm.VERSION}}
        self.assertIn("禁止重复上传", npm.readback(index, metadata, "public", data))
        for field, value in (("peerDependencies", {**version["peerDependencies"], "@angular/core": "^21.2.4"}),
                             ("dependencies", {"tslib": "^2.7.0"}),
                             ("optionalDependencies", {"other": "1.0.0"}),
                             ("peerDependenciesMeta", {"rxjs": {"optional": True}})):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                changed = deepcopy(metadata)
                changed["versions"][npm.VERSION][field] = value
                npm.readback(index, changed, "public", data)

    def test_interrupted_readback_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, frozen = root / "sample.tgz", root / "frozen"
            data = pack(sample())
            source.write_bytes(data)
            digest = npm.freeze(source, frozen)
            original = (frozen / "index.json").read_bytes()
            metadata, download = root / "metadata.json", root / "download.tgz"
            command = [sys.executable, "-B", npm.__file__, "readback", frozen, digest,
                       metadata, "public", download]

            # 两种中断都无本地成功回执。先看未落盘的快照，不能据此认定可以重传。
            metadata.write_text(json.dumps({"name": npm.NAME, "versions": {}}))
            absent = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(absent.returncode, 1)
            self.assertIn("禁止上传", absent.stderr)
            self.assertFalse(download.exists())

            # 已落盘但回执丢失，只有独立回读一致才能接续消费核验。
            dist = {"integrity": npm.integrity(data), "tarball": npm.REGISTRY + npm.TARBALL}
            version = {**sample(), "dist": dist}
            metadata.write_text(json.dumps({"name": npm.NAME, "versions": {npm.VERSION: version},
                                            "dist-tags": {"latest": npm.VERSION}}))
            download.write_bytes(data)
            recovered = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertIn("仅接续未完成的核验，禁止重复上传", recovered.stdout)
            self.assertEqual(download.read_bytes(), data)
            self.assertEqual((frozen / "candidate.tgz").read_bytes(), data)
            self.assertEqual((frozen / "index.json").read_bytes(), original)

    def test_offline_recovery(self):
        data = pack(sample())
        index = npm.inspect(data)
        dist = {"integrity": npm.integrity(data), "tarball": npm.REGISTRY + npm.TARBALL}
        metadata = {"name": npm.NAME, "versions": {npm.VERSION: {**sample(), "dist": dist}},
                    "dist-tags": {"latest": npm.VERSION}}
        self.assertIn("禁止重复上传", npm.readback(index, metadata, "public", data))
        for change, reason in (({"versions": {}}, "中断"), ({"dist-tags": {"latest": "other"}}, "标签"),
                               ({"name": "other"}, "包名"), ({"access": "restricted"}, "访问范围")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, reason):
                npm.readback(index, {**metadata, **change}, "public", data)
        with self.assertRaisesRegex(ValueError, "访问范围"):
            npm.readback(index, metadata, "unknown", data)
        with self.assertRaisesRegex(ValueError, "冲突"):
            npm.readback(index, metadata, "public", data + b"x")
        for field in ("integrity", "tarball"):
            changed = deepcopy(metadata)
            changed["versions"][npm.VERSION]["dist"][field] = "other"
            with self.assertRaises(ValueError):
                npm.readback(index, changed, "public", data)


if __name__ == "__main__":
    unittest.main()
