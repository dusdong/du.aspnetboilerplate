"""验证错版、错摘要和候选进程实载公开旧 DLL 时的拒绝行为。"""

from argparse import ArgumentParser
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import verify_standalone as standalone
from verify import ASSET, FROZEN_ASSEMBLY, FROZEN_IDENTITY, digest, read_object, require


def main(args):
    candidate = standalone.candidate_input(args)
    output = args.output.resolve()
    output.mkdir(parents=True)
    common = [sys.executable, "-B", str(Path(standalone.__file__)),
              "--package", str(args.package), "--source", str(args.source)]
    wrong_version = "14.0.0-local.2" if args.version == "14.0.0-local.1" else "14.0.0-local.1"
    for label, version, archive_sha, reason in (
        ("wrong-version", wrong_version, args.package_sha256, ".version 预期"),
        ("wrong-digest", args.version, "0" * 64, "主包 SHA-256 不符"),
    ):
        command = [*common, "--version", version, "--package-sha256", archive_sha, "--output", str(output / label)]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        standalone.write(output / f"{label}.json", {"command": command, "exit": completed.returncode,
                                                   "stdout": completed.stdout, "stderr": completed.stderr})
        require(completed.returncode == 2 and reason in completed.stderr and not (output / label).exists(),
                f"{label} 应在冷还原之前拒绝")

    archive = args.public_archive.resolve()
    require(digest(archive) == FROZEN_IDENTITY["archiveSha256"], "测试输入的公开主包 SHA-256 不符")
    with ZipFile(archive) as zipped:
        old_dll = zipped.read(ASSET)
    data = output / "order.json"
    standalone.write(data, standalone.order(1))
    run = standalone.run

    def load_old(stage, project, env, label, *command, **kwargs):
        if label == "map":
            release = Path(command[1]).parent / "AutoMapper.dll"
            require(digest(release) == candidate["assetSha256"], "替换前 Release DLL 应为候选")
            release.write_bytes(old_dll)
            require(digest(release) == FROZEN_ASSEMBLY["Sha256"], "替换后 Release DLL 应为公开旧版")
        return run(stage, project, env, label, *command, **kwargs)

    with patch.object(standalone, "run", side_effect=load_old):
        try:
            standalone.run_stage(output, "candidate", candidate, data)
        except ValueError as error:
            (output / "loaded-old.txt").write_text(f"{error}\n", encoding="utf-8")
            require("实载引擎.Sha256 预期" in str(error), "应拒绝实载 DLL 摘要偏差")
        else:
            raise AssertionError("实际换载旧 DLL 被接受")
    stage = output / "candidate"
    probe = read_object(stage / "map.out")
    require((stage / "map.exit").read_text().strip() == "1", "实载旧引擎的新进程应以退出 1 结束")
    require(len(probe["Loaded"]) == 1, "新进程应仅实载一份旧引擎")
    standalone.check_fields(probe["Loaded"][0], FROZEN_ASSEMBLY, "进程实际实载旧引擎")
    standalone.check_mapping(probe, False)
    require(not (stage / "receipt.json").exists(), "失败阶段留下了通过回执")
    print("错版、错摘要与实际换载旧 DLL 的三项反例均被拒绝")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--package-sha256", required=True)
    parser.add_argument("--public-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
