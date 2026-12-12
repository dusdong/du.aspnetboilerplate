"""在当前主仓内按固定提交准备私有 Zero 工作区，默认不取可选工具。"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = "https://github.com/dusdong/abpzero.template.git"
UTILITIES = "https://github.com/dusdong/abpzero.utilities.git"
REVISION = "1c24e41b56b5c8c5dec4cad20a29ba6c478b93e4"


def git(directory, *args):
    return subprocess.run(["git", "-C", directory, *args], check=True, text=True,
                          stdout=subprocess.PIPE).stdout.strip()


def require_commit(repo, revision):
    if not isinstance(revision, str) or not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("版本清单需要完整的 Git 提交 SHA")
    if git(repo, "cat-file", "-t", revision) != "commit":
        raise ValueError(f"{repo.name} 的目标不是提交")


def checkout(path, origin, revision):
    if path.is_symlink():
        raise ValueError(f"不能使用符号链接目录 {path}")
    if path.exists():
        # 允许本机用 Git insteadOf 为同一来源选择传输协议。
        expected = git(path.parent, "ls-remote", "--get-url", origin)
        if (not (path / ".git").is_dir()
                or git(path, "config", "--get-all", "remote.origin.url") != origin
                or git(path, "remote", "get-url", "--all", "origin") != expected
                or git(path, "remote", "get-url", "--push", "--all", "origin") != expected):
            raise ValueError(f"{path} 不是预期的独立仓，请保留现有目录并核对来源")
        if git(path, "status", "--porcelain", "--untracked-files=all"):
            raise ValueError(f"{path} 存在本地改动，已保留原状")
        if git(path, "rev-parse", "HEAD") != revision:
            raise ValueError(f"{path} 已检出其他版本，请先核对本地进度")
    else:
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            clone = Path(tmp) / "repo"
            git(path.parent, "clone", "--quiet", "--no-checkout", "--", origin, str(clone))
            require_commit(clone, revision)
            git(clone, "checkout", "--quiet", "--detach", revision)
            if path.exists() or path.is_symlink():
                raise FileExistsError(path)
            clone.rename(path)
    print(f"{path.name} {revision}")


def prepare(root, include_utilities, template=TEMPLATE, revision=REVISION, utilities=UTILITIES):
    private = root / ".private"
    paths = [".private/" + name for name in ("abpzero.template", "AbpCore", "abpzero.utilities")]
    if private.is_symlink() or git(root, "check-ignore", "--", *paths).splitlines() != paths:
        raise ValueError("私有目录必须在主仓内且由主仓忽略")
    private.mkdir(mode=0o700, exist_ok=True)
    repo = private / "abpzero.template"
    checkout(repo, template, revision)
    config = json.loads(git(repo, "show", "HEAD:eng/zero-workspace.json"))
    require_commit(repo, config["sourceBaseline"])
    core = config["abpCore"]
    checkout(private / "AbpCore", core["origin"], core["source"])
    require_commit(private / "AbpCore", core["pack"])
    if include_utilities:
        checkout(private / "abpzero.utilities", utilities, config["utilities"])
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--utilities", action="store_true", help="同时检出可选 Utilities")
    args = parser.parse_args()
    try:
        config = prepare(ROOT, args.utilities)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"私有工作区未就绪，已保留原有目录。{exc}", file=sys.stderr)
        return 1
    print(f"本地候选版本 {config['candidate']}")
    print(f"可观测性本机候选版本 {config['observabilityCandidate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
