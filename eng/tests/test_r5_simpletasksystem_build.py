import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from r5_simpletasksystem_dotnet_fixture import HOST, MIGRATOR


ENG = Path(__file__).resolve().parents[1]
SCRIPT = "r5_simpletasksystem_build.py"
SAMPLES = "aspnetboilerplate-samples"
BACKEND = "SimpleTaskSystem/aspnet-core"


class SimpleTaskSystemBuildTests(unittest.TestCase):
    def setUp(self):
        work = Path(self.enterContext(TemporaryDirectory(prefix="r5-build-test-"))).resolve()
        self.root = work / "main"
        self.samples = work / "samples"
        tools = work / "bin"
        tools.mkdir()
        git = shutil.which("git")
        self.assertIsNotNone(git, "离线构建回归需要 Git")
        (tools / "git").symlink_to(Path(git).absolute())
        fixture = Path(__file__).with_name("r5_simpletasksystem_dotnet_fixture.py").resolve()
        command = shlex.join([sys.executable, "-E", "-S", "-B", str(fixture)])
        dotnet = tools / "dotnet"
        dotnet.write_text(f'#!/bin/sh\nexec {command} "$@"\n', encoding="utf-8")
        dotnet.chmod(0o700)
        self.calls = work / "dotnet.jsonl"
        self.calls.touch()
        self.env = {
            "PATH": str(tools),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "R5_DOTNET_CALLS": str(self.calls),
        }

        self.samples.mkdir()
        self.git(self.samples, "init", "-q", "--template=")
        for entry in (HOST, MIGRATOR):
            project = self.samples / BACKEND / "src" / entry / f"{entry}.csproj"
            project.parent.mkdir(parents=True)
            project.write_text("<Project />\n", encoding="utf-8")
        self.git(self.samples, "add", "--", BACKEND)
        self.git(self.samples, "commit", "-qm", "Samples fixture")
        self.sample_commit = self.git(self.samples, "rev-parse", "HEAD")

        eng = self.root / "eng"
        eng.mkdir(parents=True)
        for name in (SCRIPT, "verify.py"):
            shutil.copyfile(ENG / name, eng / name)
        (self.root / ".gitmodules").write_text(
            f'[submodule "{SAMPLES}"]\n\tpath = {SAMPLES}\n\turl = ../samples\n', encoding="utf-8",
        )
        self.git(self.root, "init", "-q", "--template=")
        self.git(self.root, "add", "--", ".gitmodules", "eng")
        self.git(self.root, "update-index", "--add", "--cacheinfo", f"160000,{self.sample_commit},{SAMPLES}")
        self.git(self.root, "commit", "-qm", "Main fixture")
        gitlink = self.git(self.root, "ls-tree", "HEAD", "--", SAMPLES)
        self.assertEqual(gitlink.split(), ["160000", "commit", self.sample_commit, SAMPLES])

    def git(self, cwd, *args):
        result = subprocess.run(["git", *args], cwd=cwd, env=self.env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout)
        return result.stdout.strip()

    def run_build(self):
        result = subprocess.run([sys.executable, "-E", "-S", "-B", f"eng/{SCRIPT}"], cwd=self.root, env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=60)
        calls = [json.loads(line) for line in self.calls.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("总退出码=1", result.stdout.splitlines())
        return result.stdout, calls

    def test_uninitialized_samples_skips_both_entries(self):
        (self.root / SAMPLES).mkdir()
        output, calls = self.run_build()

        lines = output.splitlines()
        self.assertIn(f"[失败] 共享输入：Samples 子模块未初始化。请从主仓根目录执行 "
                      f"git submodule update --init -- {SAMPLES}", lines, output)
        for entry in (HOST, MIGRATOR):
            for stage in ("源码", "还原", "Release 构建", "产物"):
                self.assertIn(f"[未执行] {entry} / {stage}", lines, output)
            self.assertIn(f"[未执行] {entry} 总结果", lines, output)
        self.assertEqual(calls, [], output)

    def test_fixed_build_does_not_pass_sample_mode_environment_to_dotnet(self):
        self.git(self.root, "clone", "-q", "--local", str(self.samples), SAMPLES)
        self.env.update({"R5Sample": "true", "r5SAMPLEnet9": "true"})
        output, calls = self.run_build()

        lines = output.splitlines()
        for entry in (HOST, MIGRATOR):
            self.assertIn(f"[通过] {entry} / 默认目标", lines, output)
            self.assertIn(f"[通过] {entry} / R5 目标", lines, output)
            entry_calls = [call for call in calls if call["entry"] == entry]
            self.assertTrue(entry_calls, output)
            for call in entry_calls:
                self.assertEqual(call["sampleModeOverrides"], [], f"{entry} / {call['args'][0]}")

    def test_host_build_failure_still_completes_migrator(self):
        self.git(self.root, "clone", "-q", "--local", str(self.samples), SAMPLES)
        self.assertEqual(self.git(self.root / SAMPLES, "rev-parse", "HEAD"), self.sample_commit)
        output, calls = self.run_build()

        outcomes = [(call["entry"], call["args"][0], call["exit"]) for call in calls]
        self.assertEqual([call for call in outcomes if call[1] in ("restore", "build")], [
            (HOST, "restore", 0), (HOST, "build", 73), (MIGRATOR, "restore", 0), (MIGRATOR, "build", 0),
        ], output)
        self.assertEqual([call for call in outcomes if call[2]], [(HOST, "build", 73)], output)

        lines = output.splitlines()
        self.assertIn("[通过] 共享输入", lines, output)
        self.assertIn(f"exit=73\n[失败] {HOST} / Release 构建：", output)
        self.assertIn(f"[未执行] {HOST} / 产物", lines, output)
        self.assertNotIn(f"[执行] {HOST} / 产物", lines, output)
        self.assertIn(f"[失败] {HOST} 总结果", lines, output)
        for stage in ("还原", "Release 构建", "产物"):
            self.assertIn(f"[通过] {MIGRATOR} / {stage}", lines, output)
        self.assertRegex(output, r"DLL=[^\n]*/SimpleTaskSystem\.Migrator\.dll SHA-256=[0-9a-f]{64}\n")
        self.assertIn(f"[通过] {MIGRATOR} 总结果", lines, output)
