"""仅用临时 Git 仓复验私有检出、幂等性和失败时的文件保全。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import zero_workspace as workspace


def commit(repo):
    workspace.git(repo, "add", ".")
    workspace.git(repo, "-c", "user.email=fixture@example.invalid", "-c", "user.name=Fixture",
                  "-c", "commit.gpgsign=false", "commit", "-qm", "测试输入")
    return workspace.git(repo, "rev-parse", "HEAD")


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.root, self.source, self.core, self.utils = [
            self.home / name for name in ("main", "template", "framework", "tools")]
        self.private = self.root / ".private"
        self.template = self.private / "abpzero.template"
        for repo in (self.root, self.source, self.core, self.utils):
            workspace.git(self.home, "init", "--quiet", str(repo))
            (repo / "file").write_text("initial")
        (self.root / ".gitignore").write_text("/.private/\n")
        commit(self.root)
        core = commit(self.core)
        (self.source / "eng").mkdir()
        config = {"sourceBaseline": commit(self.source), "utilities": commit(self.utils),
                  "abpCore": {"origin": str(self.core), "source": core, "pack": core}}
        (self.source / "eng/zero-workspace.json").write_text(json.dumps(config))
        self.rev = commit(self.source)

    def load(self, optional=False):
        return workspace.prepare(self.root, optional, str(self.source), self.rev, str(self.utils))

    def test_reuse_and_add_utilities(self):
        self.load()
        self.assertFalse((self.private / "abpzero.utilities").exists())
        self.assertTrue((self.private / "AbpCore/file").is_file())
        before = workspace.git(self.template, "rev-parse", "HEAD")
        config = self.load(True)
        self.assertEqual(workspace.git(self.template, "rev-parse", "HEAD"), before)
        self.assertEqual(workspace.git(self.private / "abpzero.utilities", "rev-parse", "HEAD"),
                         config["utilities"])
        self.assertEqual(workspace.git(self.root, "status", "--porcelain"), "")

    def test_inaccessible_remote(self):
        original = workspace.git
        with patch.object(workspace, "git") as call:
            def deny(directory, *args):
                if args[0] == "clone":
                    raise subprocess.CalledProcessError(128, ["git", "clone"])
                return original(directory, *args)
            call.side_effect = deny
            with self.assertRaises(subprocess.CalledProcessError):
                self.load()
        self.assertEqual(list(self.private.iterdir()), [])

    def test_wrong_object_and_existing_version(self):
        self.rev = "0" * 40
        with self.assertRaises(subprocess.CalledProcessError):
            self.load()
        self.assertFalse(self.template.exists())
        self.rev = workspace.git(self.source, "rev-parse", "HEAD")
        self.load()
        before, self.rev = self.rev, workspace.git(self.source, "rev-parse", "HEAD^")
        with self.assertRaisesRegex(ValueError, "其他版本"):
            self.load()
        self.assertEqual(workspace.git(self.template, "rev-parse", "HEAD"), before)

    def test_wrong_remote(self):
        self.load()
        workspace.git(self.template, "remote", "set-url", "origin", str(self.core))
        with self.assertRaisesRegex(ValueError, "来源"):
            self.load()
        self.assertEqual(workspace.git(self.template, "remote", "get-url", "origin"), str(self.core))

    def test_extra_push_remote(self):
        self.load()
        workspace.git(self.template, "remote", "set-url", "--push", "origin", str(self.core))
        with self.assertRaisesRegex(ValueError, "来源"):
            self.load()
        self.assertEqual(workspace.git(self.template, "remote", "get-url", "--push", "origin"), str(self.core))

    def test_partial_ignore(self):
        (self.root / ".gitignore").write_text("/.private/abpzero.template\n")
        with self.assertRaisesRegex(ValueError, "主仓"):
            self.load()
        self.assertFalse(self.private.exists())

    def test_dirty_inputs(self):
        self.load()
        for name in ("untracked", "file"):
            path = self.template / name
            path.write_text("edited")
            with self.assertRaisesRegex(ValueError, "本地改动"):
                self.load()
            self.assertEqual(path.read_text(), "edited")
            self.assertEqual(workspace.git(self.template, "rev-parse", "HEAD"), self.rev)
            if name == "untracked":
                path.unlink()

    def test_private_root_link(self):
        self.private.symlink_to(self.home, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "主仓"):
            self.load()
        self.assertFalse((self.home / "abpzero.template").exists())
