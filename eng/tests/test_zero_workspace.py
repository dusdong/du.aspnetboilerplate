"""仅用临时 Git 仓复验私有检出、幂等性和失败时的文件保全。"""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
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
        self.legacy = self.root / ".private"
        self.template = self.root / "abpzero.template"
        for repo in (self.root, self.source, self.core, self.utils):
            workspace.git(self.home, "init", "--quiet", str(repo))
            (repo / "file").write_text("initial")
        (self.root / ".gitignore").write_bytes((workspace.ROOT / ".gitignore").read_bytes())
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
        self.assertFalse((self.root / "abpzero.utilities").exists())
        self.assertTrue((self.root / "AbpCore/file").is_file())
        self.assertFalse(self.legacy.exists())
        self.assertTrue((self.root / ".local-runs").is_dir())
        before = workspace.git(self.template, "rev-parse", "HEAD")
        config = self.load(True)
        self.assertEqual(workspace.git(self.template, "rev-parse", "HEAD"), before)
        self.assertEqual(workspace.git(self.root / "abpzero.utilities", "rev-parse", "HEAD"),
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
        self.assertFalse(self.template.exists())
        self.assertEqual(list((self.root / ".local-runs").iterdir()), [])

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
        (self.root / ".gitignore").write_text("/abpzero.template/\n")
        with self.assertRaisesRegex(ValueError, "主仓"):
            self.load()
        self.assertFalse(self.template.exists())

    def test_nested_release_rejects_duplicate_checkout(self):
        workspace.git(self.home, "init", "-q")
        workspace.git(self.home, "update-index", "--add", "--cacheinfo", "160000",
                      workspace.git(self.root, "rev-parse", "HEAD"), self.root.name)
        with self.assertRaisesRegex(ValueError, "开发仓"):
            self.load()
        self.assertFalse(self.template.exists())
        self.assertFalse((self.root / ".local-runs").exists())

    def test_legacy_checkout_blocks_clone_but_runs_do_not(self):
        old = self.legacy / "AbpCore"
        old.mkdir(parents=True)
        (old / "file").write_text("edited")
        with self.assertRaisesRegex(ValueError, "迁移"):
            self.load()
        self.assertFalse(self.template.exists())
        self.assertEqual((old / "file").read_text(), "edited")
        old.rename(self.legacy / "runs")
        self.load()
        self.assertEqual((self.legacy / "runs/file").read_text(), "edited")

    def test_status_lists_separate_roots(self):
        self.load()
        module = self.root / "public"
        workspace.git(self.root, "clone", "-q", str(self.core), str(module))
        workspace.git(self.root, "update-index", "--add", "--cacheinfo", "160000",
                      workspace.git(module, "rev-parse", "HEAD"), "public")
        (module / "file").write_text("edited")
        (self.template / "file").write_text("edited")
        (self.template / "new").write_text("local")
        report = StringIO()
        with redirect_stdout(report):
            workspace.show_status(self.root)
        text = report.getvalue()
        for name in ("main", "public", "AbpCore", "abpzero.template", "abpzero.utilities"):
            self.assertIn(f"[{name}]", text)
        self.assertIn("2 项变更\n   M file\n  ?? new", text)
        self.assertFalse((self.root / "abpzero.utilities").exists())

    @unittest.skipUnless(shutil.which("rg"), "未安装 ripgrep")
    def test_search_enters_repos_but_skips_artifacts(self):
        self.load(True)
        shutil.copyfile(workspace.ROOT / ".rgignore", self.root / ".rgignore")
        for name in workspace.PRIVATE_REPOS:
            repo = self.root / name
            (repo / ".gitignore").write_text("obj/\n")
            (repo / "obj").mkdir()
            (repo / "obj/cache").touch()
        (self.root / ".local-runs/receipt").touch()
        files = subprocess.check_output(["rg", "--files", "--hidden", "-g", "!.git"],
                                        cwd=self.root, text=True).splitlines()
        for name in workspace.PRIVATE_REPOS:
            self.assertIn(f"{name}/file", files)
            self.assertNotIn(f"{name}/obj/cache", files)
        self.assertNotIn(".local-runs/receipt", files)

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

    def test_root_links(self):
        for name in (".private", ".local-runs", *workspace.PRIVATE_REPOS):
            with self.subTest(name=name):
                path = self.root / name
                path.symlink_to(self.home, target_is_directory=True)
                with self.assertRaisesRegex(ValueError, "主仓"):
                    self.load()
                path.unlink()
                self.assertFalse(self.template.exists())
