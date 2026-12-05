#!/usr/bin/env python3
"""用两个不同采集批次的真实回执复核离线比较入口。"""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


VERIFY = Path(__file__).with_name("verify.py").resolve()


def copy_round(source, original, destination, label):
    (destination / label).mkdir(parents=True)
    shutil.copyfile(source / original / "receipt.json", destination / label / "receipt.json")
    shutil.copyfile(source / f"{original}.exit", destination / f"{label}.exit")


def compare(name, evidence, expected, *, diagnostics=()):
    command = [sys.executable, "-B", str(VERIFY), "--compare", str(evidence)]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)
    print(f"{name}：退出 {result.returncode}")
    print(result.stdout, end="")
    print(result.stderr, end="", file=sys.stderr)
    errors = result.stderr.splitlines()
    if (result.returncode != expected or len(errors) != len(diagnostics)
            or any(not line.startswith(prefix) or detail not in line
                   for line, (prefix, detail) in zip(errors, diagnostics))):
        raise SystemExit(f"{name}：预期退出 {expected}，诊断 {diagnostics!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archived_batch", type=Path, help="回执来源校验前采集的完整双轮证据")
    parser.add_argument("other_batch", type=Path, help="从另一个原始输出目录采集的完整双轮证据")
    args = parser.parse_args()
    archived, other = args.archived_batch.resolve(), args.other_batch.resolve()
    compare("真实旧批次", archived, 0)
    compare("另一真实批次", other, 0)

    with TemporaryDirectory(prefix="r5-mapper-receipts-") as directory:
        work = Path(directory)
        saved = shutil.copytree(archived, work / "saved")
        moved = work / "moved"
        saved.rename(moved)
        compare("整批搬移", moved, 0)

        for name, first, repeat, diagnostics in (
            ("首轮复制到复跑", "first", "first", (("repeat：", "实测 'first'"),)),
            ("复跑复制到首轮", "repeat", "repeat", (("first：", "实测 'repeat'"),)),
            ("两轮互换", "repeat", "first",
             (("first：", "实测 'repeat'"), ("repeat：", "实测 'first'"))),
        ):
            fixture = work / f"{first}-{repeat}"
            copy_round(archived, first, fixture, "first")
            copy_round(archived, repeat, fixture, "repeat")
            compare(name, fixture, 2, diagnostics=diagnostics)

        fixture = work / "mixed-batches"
        copy_round(archived, "first", fixture, "first")
        copy_round(other, "repeat", fixture, "repeat")
        compare("跨批拼接", fixture, 2, diagnostics=(("repeat：", "原始输出根与 first 不符"),))


if __name__ == "__main__":
    main()
