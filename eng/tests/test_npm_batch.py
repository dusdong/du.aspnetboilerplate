"""发行仓离线回归，仅在临时目录构造 Git 对象，不启动 npm 或 Chrome。"""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
previous = sys.path[:]
try:
    sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "npm-consumer")]
    import check
    import install
    import npm_batch as tool
    import npm_candidate as npm
    from test_npm_candidate import pack, sample
finally:
    sys.path[:] = previous


def git(repo, *args, data=b""):
    return subprocess.check_output(["git", "--git-dir", repo / ".git", *args], input=data).decode().strip()


def create(repo, name):
    subprocess.run(["git", "init", "--bare", "--quiet", "--object-format=sha1", repo / ".git"], check=True)
    git(repo, "remote", "add", "origin", "https://github.com/dusdong/" + name + ".git")


def commit(repo, files, parent=None):
    def tree(entries):
        lines = []
        directories = {}
        for path, content in entries.items():
            directory, sep, rest = path.partition("/")
            if sep:
                directories.setdefault(directory, {})[rest] = content
            elif isinstance(content, bytes):
                oid = git(repo, "hash-object", "-w", "--stdin", data=content)
                lines.append(f"100644 blob {oid}\t{path}")
            else:
                lines.append(f"{content}\t{path}")
        for name, children in directories.items():
            lines.append(f"040000 tree {tree(children)}\t{name}")
        return git(repo, "mktree", data=("\n".join(lines) + "\n").encode())

    person = "test <fixture@example.invalid> 1700000000 +0000"
    parents = f"parent {parent}\n" if parent else ""
    body = f"tree {tree(files)}\n{parents}author {person}\ncommitter {person}\n\ntest\n"
    return git(repo, "hash-object", "-w", "-t", "commit", "--stdin", data=body.encode())


def batch_sample(version="13.2.4"):
    batch = npm.Batch("a" * 40, "b" * 40, "c" * 64, version)
    data = pack({**sample(), "version": version})
    return batch, npm.candidate_index(data, batch), data


class TemporaryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()


class SourceTests(TemporaryTest):
    def setUp(self):
        super().setUp()
        repo = self.root / tool.ADAPTER
        create(self.root, "du.aspnetboilerplate")
        create(repo, tool.ADAPTER)
        self.enterContext(patch.dict(sys.modules))
        self.adapter = commit(repo, {
            "yarn.lock": b"lock",
            "projects/abp-ng2-module/package.json": npm.index_bytes({**sample(), "version": "13.3.2"}),
            "scripts/npm_contract.py": b"from json import loads as parse\n",
        })
        git(repo, "update-ref", "HEAD", self.adapter)
        (repo / "scripts").mkdir()
        (repo / "scripts/npm_contract.py").write_text("raise AssertionError('wrong source')")
        self.files = {tool.ADAPTER: "160000 commit " + self.adapter, ".gitmodules": (
            b'[submodule "abp-ng2-module"]\npath=abp-ng2-module\n'
            b'url=https://github.com/dusdong/abp-ng2-module.git\n')}
        for path in tool.TOOLS:
            self.files[path] = (tool.ROOT / path).read_bytes()
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_bytes(self.files[path])
        self.release = commit(self.root, self.files)
        git(self.root, "update-ref", "HEAD", self.release)
        self.approval_files = {**self.files, tool.RECORDS + "/current.json": b"current",
                               **{f"{tool.RECORDS}/13.3.2/{k}": k.encode() for k in tool.ATTACHMENTS}}
        self.approval = commit(self.root, self.approval_files, self.release)
        git(self.root, "update-ref", "refs/remotes/origin/main", self.approval)
        self.enterContext(patch.object(tool, "ROOT", self.root))

    def test_git_inputs_only_and_main_can_advance(self):
        newer = commit(self.root, self.files, self.approval)
        git(self.root, "update-ref", "refs/remotes/origin/main", newer)
        batch, _, _ = tool.source(self.release, self.approval)
        self.assertEqual(batch, npm.Batch(self.release, self.adapter, tool.digest(b"lock"), "13.3.2"))
        self.assertEqual(tool.records(batch, self.approval),
                         {"current.json": b"current", **{k: k.encode() for k in tool.ATTACHMENTS}})

    def test_mismatched_gitlink_and_checkout(self):
        wrong = commit(self.root, {**self.files, tool.ADAPTER: "160000 commit " + "a" * 40}, self.release)
        with self.assertRaisesRegex(ValueError, "gitlink"):
            tool.source(self.release, wrong)
        git(self.root / tool.ADAPTER, "update-ref", "HEAD", commit(self.root / tool.ADAPTER, {"a": b"a"}))
        with self.assertRaisesRegex(ValueError, "HEAD"):
            tool.source(self.release)

    def test_wrong_history_or_origin(self):
        other = commit(self.root, self.approval_files)
        for bad in ("HEAD", self.release[:8], self.release, other):
            with self.subTest(commit=bad), self.assertRaises(ValueError):
                tool.source(self.release, bad)
        git(self.root, "update-ref", "refs/remotes/origin/main", self.release)
        with self.assertRaises(ValueError):
            tool.source(self.release, self.approval)
        git(self.root, "remote", "set-url", "origin", "https://example.invalid/fork")
        with self.assertRaisesRegex(ValueError, "origin"):
            tool.source(self.release)

    def test_reject_extra_file_symlink_or_modified_tool(self):
        batch = npm.Batch(self.release, self.adapter, tool.digest(b"lock"), "13.3.2")
        link = "120000 blob " + git(self.root, "hash-object", "-w", "--stdin", data=b"elsewhere")
        for path in ("current.json", "13.3.2/acceptance.json", "13.3.2/extra"):
            approval = commit(self.root, {**self.approval_files, f"{tool.RECORDS}/{path}": link}, self.release)
            with self.subTest(path=path), self.assertRaises(ValueError):
                tool.records(batch, approval)
        (self.root / "eng/npm-consumer/main.ts").write_text("changed")
        with self.assertRaisesRegex(ValueError, "main.ts"):
            tool.source(self.release)


class BatchTests(TemporaryTest):
    def test_first_release_requires_independent_inputs(self):
        for position in (1, 3, 4):
            out = self.root / str(position)
            args = ["historical", tool.FIRST_RELEASE, self.root / "frozen", tool.FIRST_TAR, tool.FIRST_INDEX,
                    out, "--allow-newer-latest"]
            args[position] = "a" * len(args[position])
            with patch.object(sys, "argv", ["tool", *map(str, args)]), patch.object(tool, "anonymous") as get:
                with self.assertRaisesRegex(ValueError, "首发"):
                    tool.main()
                get.assert_not_called()
            report = npm.parse((out / "report.json").read_bytes())
            self.assertEqual(report["result"], "failed")
            self.assertTrue(all(g["result"] == "not-run" for g in report["matrix"]))

    def test_first_history_defaults_to_strict_and_preserves_frozen_files(self):
        batch, index, data = batch_sample(npm.VERSION)
        frozen = self.root / "frozen"
        frozen.mkdir()
        raw = npm.index_bytes(index)
        (frozen / "index.json").write_bytes(raw)
        (frozen / "candidate.tgz").write_bytes(data)
        self.enterContext(patch.multiple(tool, FIRST_RELEASE=batch.release, FIRST_INDEX=tool.digest(raw),
                                         FIRST_TAR=tool.digest(data), TOOLS=()))
        self.enterContext(patch.multiple(npm, ADAPTER_COMMIT=batch.adapter, LOCK_SHA256=batch.lock))
        self.enterContext(patch.object(npm, "fixed_source", return_value=batch.provenance()))
        self.enterContext(patch.object(tool, "git", return_value=b"c" * 40))
        public = self.enterContext(patch.object(tool, "public", side_effect=TimeoutError("sensitive")))
        args = ["tool", "historical", batch.release, str(frozen), tool.FIRST_TAR, tool.FIRST_INDEX]
        with patch.object(sys, "argv", [*args, str(frozen / "out")]), self.assertRaisesRegex(ValueError, "冻结目录"):
            tool.main()
        for history in (False, True):
            options = ["--allow-newer-latest"] if history else []
            out = self.root / str(history)
            with patch.object(sys, "argv", [*args, str(out), *options]), self.assertRaises(TimeoutError):
                tool.main()
            self.assertEqual(public.call_args.kwargs["allow_newer_latest"], history)
            report = npm.parse((out / "report.json").read_bytes())
            self.assertEqual(report["toolCommit"], "c" * 40)
            self.assertEqual(report["firstFailure"], "timeout")
        self.assertEqual({p.name: p.read_bytes() for p in frozen.iterdir()},
                         {"candidate.tgz": data, "index.json": raw})

    def test_consumer_timeout_has_no_fake_exit_code_or_raw_command(self):
        batch, index, data = batch_sample()
        group = {"angular": "21.2.4", "mode": "direct", "commands": []}
        with patch.dict(tool.os.environ, {"CHROME": "/chrome", "CHROME_BIN": "/chrome"}), \
                patch.object(install, "prepare", return_value=npm.NAME), \
                patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("sensitive", 1)), \
                self.assertRaises(subprocess.TimeoutExpired):
            tool.consume(batch, index, data, group, self.root / "app", self.root, True)
        self.assertEqual(group["commands"], [{"step": "install", "exitCode": None}])

    def test_verify_and_history_share_permit_but_not_tag_policy(self):
        batch, index, data = batch_sample()
        version = {**index["manifest"], "dist": {"integrity": index["integrity"],
                                                "tarball": npm.REGISTRY + npm.tarball(batch.version)}}
        newer = "13.3.0"
        full = {"name": npm.NAME, "dist-tags": {"latest": newer},
                "versions": {batch.version: version, newer: {"name": npm.NAME, "version": newer}}}
        approval = "e" * 40
        records = {"index.json": npm.index_bytes(index), "permit.json": b"{}", "checks.json": b"{}"}
        validator = Mock()
        self.enterContext(patch.object(tool, "git", return_value=batch.release.encode()))
        self.enterContext(patch.object(tool, "source", return_value=(batch, index["manifest"], validator)))
        read = self.enterContext(patch.object(tool, "records", return_value=records))
        consume = self.enterContext(patch.object(tool, "matrix", side_effect=TimeoutError("sensitive")))
        for action in ("verify", "historical-permit"):
            out = self.root / action
            with patch.object(sys, "argv", ["tool", action, approval, str(out)]), patch.object(
                    tool, "anonymous", side_effect=[npm.index_bytes(full), npm.index_bytes(version), data]):
                with self.assertRaises(TimeoutError if action == "historical-permit" else ValueError):
                    tool.main()
            read.assert_called_with(batch, approval)
            validator.validate_permit.assert_called_with(records, batch.release, batch.adapter,
                                                         batch.lock, index["manifest"])
            report = npm.parse((out / "report.json").read_bytes())
            self.assertNotIn("sensitive", str(report))
            self.assertEqual(report["commit"], approval)
            self.assertEqual(report["readback"]["latest"], newer)
            self.assertFalse(report["readback"]["latestMatches"])
            self.assertTrue(report["readback"]["downloadMatches"])
            if action == "verify":
                consume.assert_not_called()
                self.assertEqual(report["stage"], "package-check")
            else:
                consume.assert_called_once()
                self.assertEqual(report["firstFailure"], "timeout")
        validator.validate_permit.side_effect = ValueError("bad permit")
        with patch.object(sys, "argv", ["tool", "historical-permit", approval, str(self.root / "bad")]), \
                patch.object(tool, "anonymous") as get, self.assertRaisesRegex(ValueError, "bad permit"):
            tool.main()
        get.assert_not_called()

    def test_formal_cli_rejects_history_switch(self):
        for action in ("verify", "prepare"):
            cmd = [sys.executable, "-B", tool.__file__, action, "a" * 40]
            if action == "prepare":
                cmd.append("candidate.tgz")
            result = subprocess.run([*cmd, self.root / "unused", "--allow-newer-latest"], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((self.root / "unused").exists())

    def test_future_versions_keep_fixed_provenance(self):
        for version in ("13.1.1", "13.7.42"):
            batch, index, data = batch_sample(version)
            source = self.root / "a.tgz"
            source.write_bytes(data)
            out = self.root / version
            digest = npm.freeze(source, out, batch)
            self.assertEqual(npm.verify(out, digest, batch), (index, data))
            with self.assertRaisesRegex(ValueError, "version"):
                npm.inspect(data)
            changed = npm.Batch("d" * 40, batch.adapter, batch.lock, version)
            with self.assertRaisesRegex(ValueError, "来源"):
                npm.verify(out, digest, changed)

    def test_public_reads_exact_version_and_packument(self):
        batch, index, data = batch_sample()
        version = {**index["manifest"], "dist": {"integrity": index["integrity"],
                                                 "tarball": npm.REGISTRY + npm.tarball(batch.version)}}
        metadata = {"name": npm.NAME, "dist-tags": {"latest": batch.version},
                    "versions": {batch.version: deepcopy(version)}}

        def verify(full, exact, download=data, raw=npm.index_bytes(index)):
            with patch.object(tool, "anonymous", side_effect=[npm.index_bytes(full), npm.index_bytes(exact),
                                                              download]) as get:
                result = tool.public(batch, raw, self.root)
                name = "@du-abp%2fabp-ng2-module"
                self.assertEqual([c.args[0] for c in get.call_args_list],
                                 [name, name + "/" + batch.version, npm.tarball(batch.version)])
                return result

        for _ in range(2):
            self.assertEqual(verify(metadata, version), (index, data))
        with self.assertRaisesRegex(ValueError, "标签"):
            verify({**metadata, "dist-tags": {"latest": "13.1.0"}}, version)
        with self.assertRaisesRegex(ValueError, "冲突"):
            verify(metadata, version, data + b"x")
        with self.assertRaisesRegex(ValueError, "来源"):
            verify(metadata, version, raw=npm.index_bytes({**index, "source": "working-copy"}))
        for change in ({"dependencies": {}}, {"peerDependencies": {}}, {"access": "restricted"},
                       {"optionalDependencies": {"extra": "1"}}, {"peerDependenciesMeta": {"extra": {}}},
                       {"dist": {**version["dist"], "integrity": "wrong"}},
                       {"dist": {**version["dist"], "tarball": "https://example.invalid/other.tgz"}}):
            bad = {**version, **change}
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(metadata, bad)
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify({**metadata, "versions": {batch.version: bad}}, version)

    def test_newer_tag_only_for_history(self):
        batch, index, data = batch_sample("13.1.9")
        target = {**index["manifest"], "dist": {"integrity": index["integrity"],
                                               "tarball": npm.REGISTRY + npm.tarball(batch.version)}}
        newer = "13.1.10"
        versions = {batch.version: target, newer: {"name": npm.NAME, "version": newer}}
        full = {"name": npm.NAME, "dist-tags": {"latest": newer}, "versions": versions}

        def read(metadata=full, exact=target, history=True):
            self.report = {}
            with patch.object(tool, "anonymous", side_effect=[npm.index_bytes(metadata), npm.index_bytes(exact), data]):
                return tool.public(batch, npm.index_bytes(index), self.root,
                                   allow_newer_latest=history, report=self.report)

        with self.assertRaisesRegex(ValueError, "标签"):
            npm.readback(index, full, "public", data, batch.version)
        with self.assertRaisesRegex(ValueError, "标签"):
            read(history=False)
        self.assertEqual(self.report["readback"]["latest"], newer)
        self.assertEqual(read(), (index, data))
        self.assertEqual(self.report["readback"]["latestMatches"], False)
        self.assertEqual(read({**full, "dist-tags": {"latest": batch.version}}), (index, data))
        self.assertEqual(self.report["readback"]["latestMatches"], True)
        for tag in (None, "", "0.0.0-stage", "13.1.8", "13.10.0-rc", "013.2.0", "13.2.0+1", "13.2.0\n"):
            records = {**versions, str(tag): {"name": npm.NAME, "version": tag}}
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                read({**full, "versions": records, "dist-tags": {} if tag is None else {"latest": tag}})
        for change in ({"name": "other"}, {"version": "13.4.0"}, {"stub": True}, {"private": True},
                       {"access": "restricted"}):
            for key in versions:
                with self.subTest(key=key, change=change), self.assertRaises(ValueError):
                    read({**full, "versions": {**versions, key: {**versions[key], **change}}})
            with self.assertRaises(ValueError):
                read(exact={**target, **change})
        with self.assertRaises(ValueError):
            read({**full, "versions": {batch.version: target}})

    def test_anonymous_no_redirect_or_ambient_configuration(self):
        with patch.object(tool, "HTTPSConnection") as connection:
            client = connection.return_value
            client.getresponse.return_value.__enter__.return_value.status = 302
            status = {}
            with self.assertRaisesRegex(ValueError, "302"):
                tool.anonymous("test", self.root / "file", status=status)
            self.assertEqual(status, {"file": 302})
            connection.assert_called_once_with("registry.npmjs.org", timeout=60)
            client.request.assert_called_once_with("GET", "/test")
        with patch.object(npm, "registry", side_effect=AssertionError):
            with tool.registry({}, b"", "13.1.1", True) as url:
                self.assertEqual(url, npm.REGISTRY)
        with patch.dict(tool.os.environ, {"NPM_CONFIG_USERCONFIG": "other", "NODE_OPTIONS": "other"}):
            env = tool.environment(self.root)
            self.assertNotIn("NPM_CONFIG_USERCONFIG", env)
            self.assertNotIn("NODE_OPTIONS", env)
            self.assertEqual(env["npm_config_registry"], npm.REGISTRY)
        run = Mock()
        install.dependencies(self.root, npm.NAME, env, run, fresh=True)
        commands = [c.args[0] for c in run.call_args_list]
        self.assertEqual([cmd[1] for cmd in commands], ["install", "ci", "ls"])
        self.assertTrue(all("--strict-peer-deps" in cmd and "--prefer-offline" not in cmd for cmd in commands))
        caches = [Path(c.kwargs["env"]["npm_config_cache"]) for c in run.call_args_list]
        self.assertNotEqual(caches[0], caches[1])
        self.assertTrue(all(cache.is_dir() and not list(cache.iterdir()) for cache in caches))

    def test_matrix_stops_on_first_failure(self):
        batch, index, data = batch_sample()
        groups = [{"angular": a, "mode": m, "result": "not-run", "commands": []} for a, m in tool.GROUPS]
        groups[0]["lockSha256"] = "b" * 64
        with patch.object(tool, "blob", return_value=b"fixture"), patch.object(
                tool, "consume", side_effect=[None, TimeoutError("Chrome")]) as consume:
            with self.assertRaisesRegex(TimeoutError, "Chrome"):
                tool.matrix(batch, index, data, self.root, groups, True)
            self.assertEqual(consume.call_count, 2)
        self.assertEqual([g["result"] for g in groups], ["passed", "failed"] + ["not-run"] * 4)

    def test_record_keeps_originals_and_requires_independent_validation(self):
        batch, index, data = batch_sample()
        original = {"index.json": npm.index_bytes(index), "checks.json": b"{}\n", "candidate.tgz": data}
        candidate = self.root / "candidate"
        candidate.mkdir()
        for name, content in original.items():
            (candidate / name).write_bytes(content)
        review = self.root / "review.json"
        review.write_bytes(npm.index_bytes({"acceptance": {"trial": "failed"}, "prepareRunId": "1",
                                          "prepareAttempt": "1", "stageRunId": "2", "artifactId": "3",
                                          "pendingReview": "clear"}))
        contract = Mock(parse=npm.parse)
        contract.validate_candidate.return_value = index
        contract.validate_permit.side_effect = ValueError("验收失败")
        out = self.root / "out"
        manifest = index["manifest"]
        with self.assertRaisesRegex(ValueError, "验收失败"):
            tool.record(batch, manifest, contract, candidate, review, out)
        self.assertFalse(out.exists())
        inputs = (batch.release, batch.adapter, batch.lock, manifest)
        contract.validate_candidate.assert_called_once_with(original, *inputs)
        files, *verified = contract.validate_permit.call_args.args
        self.assertEqual(tuple(verified), inputs)
        self.assertEqual(set(files), tool.ATTACHMENTS | {"current.json"})
        self.assertEqual(files["checks.json"], original["checks.json"])
        self.assertEqual(files["index.json"], original["index.json"])
        permit = npm.parse(files["permit.json"])
        self.assertEqual(permit["acceptanceSha256"], tool.digest(files["acceptance.json"]))
        self.assertEqual(permit["checksSha256"], tool.digest(original["checks.json"]))
        self.assertEqual(npm.parse(files["current.json"])["permitSha256"], tool.digest(files["permit.json"]))

    def test_aliased_lock_and_duplicate_copy(self):
        batch, index, _ = batch_sample()
        inputs = {"mode": "alias", "name": "abp-ng2-module", "registry": npm.REGISTRY}
        package = {"version": batch.version, "integrity": index["integrity"], "name": npm.NAME,
                   "resolved": npm.REGISTRY + npm.tarball(batch.version)}
        lock = {"": {"dependencies": {inputs["name"]: f"npm:{npm.NAME}@{batch.version}"}},
                "node_modules/abp-ng2-module": package}

        def validate():
            (self.root / "package-lock.json").write_bytes(npm.index_bytes({"packages": lock}))
            return check.check_lock(self.root, index, inputs, batch.version)

        self.assertEqual(validate(), lock)
        lock["node_modules/adapter-peer/node_modules/" + npm.NAME] = package
        with self.assertRaisesRegex(ValueError, "副本"):
            validate()
        lock["node_modules/abp-ng2-module"] = {**package, "resolved": "file:other.tgz"}
        with self.assertRaisesRegex(ValueError, "归档"):
            validate()


if __name__ == "__main__":
    unittest.main()
