"""查看公开仓进度，兼容旧版独立检出的 Zero 初始化。"""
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
REVISION = "9785de6cb93c20332a121b6d1767b0c9706bbe75"
PRIVATE_REPOS = ("abpzero.template", "AbpCore", "abpzero.utilities")


def git(directory, *args):
    return subprocess.run(["git", "-C", directory, *args], check=True, text=True,
                          stdout=subprocess.PIPE).stdout.strip()


def show_status(root):
    entries = git(root, "ls-files", "--stage", "-z").split("\0")
    modules = [row.split("\t", 1)[1] for row in entries if row.startswith("160000 ")]
    if any((root / name).is_dir() for name in PRIVATE_REPOS):
        modules.extend(PRIVATE_REPOS)
    for path in (root, *(root / name for name in modules)):
        if path.is_symlink() or not (path / ".git").exists():
            print(f"[{path.name}] 未检出或不是独立工作树")
            continue
        status = git(path, "--no-optional-locks", "-c", "core.quotePath=false",
                     "status", "--short", "--branch", "--untracked-files=all")
        branch, *files = status.splitlines()
        print(f"[{path.name}] {branch.removeprefix('## ')}  {len(files)} 项变更")
        for line in files:
            print("  " + line)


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
        with tempfile.TemporaryDirectory(dir=path.parent / ".local-runs") as tmp:
            clone = Path(tmp) / "repo"
            git(path.parent, "clone", "--quiet", "--no-checkout", "--", origin, str(clone))
            clone.chmod(0o700)
            require_commit(clone, revision)
            git(clone, "checkout", "--quiet", "--detach", revision)
            if path.exists() or path.is_symlink():
                raise FileExistsError(path)
            clone.rename(path)
    print(f"{path.name} {revision}")


def prepare(root, include_utilities, template=TEMPLATE, revision=REVISION, utilities=UTILITIES):
    if git(root, "rev-parse", "--show-superproject-working-tree"):
        raise ValueError("此发行仓已接入上层仓库，请在开发仓根目录初始化，避免重复检出")
    legacy = root / ".private"
    runs = root / ".local-runs"
    paths = [*PRIVATE_REPOS, runs.name, legacy.name]
    if any((root / name).is_symlink() for name in paths):
        raise ValueError("主仓工作区目录不能是符号链接")
    if any((legacy / name).exists() or (legacy / name).is_symlink() for name in PRIVATE_REPOS):
        raise ValueError("检测到旧检出，请先按工作区指南迁移 .private 下的私仓")
    directories = [name + "/" for name in paths]
    if git(root, "check-ignore", "--", *directories).splitlines() != directories:
        raise ValueError("主仓必须忽略私仓和运行目录")
    runs.mkdir(mode=0o700, exist_ok=True)
    repo = root / "abpzero.template"
    checkout(repo, template, revision)
    config = json.loads(git(repo, "show", "HEAD:eng/zero-workspace.json"))
    require_commit(repo, config["sourceBaseline"])
    core = config["abpCore"]
    checkout(root / "AbpCore", core["origin"], core["source"])
    require_commit(root / "AbpCore", core["pack"])
    if include_utilities:
        checkout(root / "abpzero.utilities", utilities, config["utilities"])
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--utilities", action="store_true", help="同时检出可选 Utilities")
    action.add_argument("--status", action="store_true", help="只读列出本仓、子模块和已有旧版检出的改动")
    args = parser.parse_args()
    try:
        if args.status:
            show_status(ROOT)
            return 0
        config = prepare(ROOT, args.utilities)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"私有工作区未就绪，已保留原有目录。{exc}", file=sys.stderr)
        return 1
    print(f"本地候选版本 {config['candidate']}")
    print(f"可观测性本机候选版本 {config['observabilityCandidate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
