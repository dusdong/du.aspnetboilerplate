"""使用公开实包和隔离替换验证公开消费者的拒绝路径。"""

from argparse import ArgumentParser
from contextlib import redirect_stderr
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import verify_standalone as standalone
from verify import ASSET, FROZEN_ASSEMBLY, FROZEN_IDENTITY, VERSION, digest, read_object, require


def main(args):
    replacement = args.replacement.resolve()
    require(digest(replacement) == args.replacement_sha256, "替换测试输入的归档 SHA-256 不符")
    with ZipFile(replacement) as archive:
        other_dll = archive.read(ASSET)
    other_sha = sha256(other_dll).hexdigest()
    require(other_sha != FROZEN_ASSEMBLY["Sha256"], "测试需使用不同的引擎 DLL")

    root = args.output.resolve()
    root.mkdir(parents=True)
    local = root / "local"
    local.mkdir()

    def reject(label, reason, *, version=VERSION, archive_sha=FROZEN_IDENTITY["archiveSha256"], extra=()):
        output = root / label
        command_args = ["--public", "--version", version, "--signed-package-sha256", archive_sha,
                        "--output", str(output), *extra]
        started = datetime.now(timezone.utc)
        stderr = StringIO()
        with redirect_stderr(stderr):
            code = standalone.cli(command_args)
        standalone.write(root / f"{label}.json", {
            "args": command_args, "cwd": os.getcwd(), "startUtc": started.isoformat(),
            "endUtc": datetime.now(timezone.utc).isoformat(), "exit": code, "stderr": stderr.getvalue(),
        })
        require(code == 2 and reason in stderr.getvalue(), f"{label} 拒绝原因不符：{stderr.getvalue()}")
        require(not (output / "report.json").exists(), f"{label} 输出了通过报告")
        return output

    reject("cli-local-source", "不接受本地归档、包源或上传摘要", extra=("--source", str(local)))
    with patch.dict(os.environ, {"RestoreAdditionalProjectFallbackFolders": str(local)}):
        reject("env-fallback", "不允许覆盖包源或启用回退目录")

    original_create = standalone.create_project
    for label, section, reason in (
        ("config-local-source", "packageSources", "须只声明 nuget.org"),
        ("config-fallback", "fallbackPackageFolders", "须清空回退目录"),
    ):
        def altered_config(project, version, feed):
            original_create(project, version, feed)
            path = project / "NuGet.Config"
            config = ET.parse(path)
            ET.SubElement(config.find(section), "add", key="test-local", value=str(local))
            config.write(path, encoding="utf-8", xml_declaration=True)

        with patch.object(standalone, "create_project", side_effect=altered_config):
            output = reject(label, reason)
        require(not (output / "baseline/restore.command").exists(), f"{label} 应在还原前停止")

    output = reject("wrong-digest", "archiveSha256 预期", archive_sha="0" * 64)
    require(not (output / "baseline/verify.command").exists(), "归档摘要错误应在验签或构建前停止")

    original_run = standalone.run

    def load_other(stage, project, env, label, *command, **kwargs):
        if label == "map":
            dll = Path(command[1]).parent / "AutoMapper.dll"
            require(digest(dll) == FROZEN_ASSEMBLY["Sha256"], "替换前 Release DLL 应与签后旧版一致")
            dll.write_bytes(other_dll)
        return original_run(stage, project, env, label, *command, **kwargs)

    with patch.object(standalone, "run", side_effect=load_other):
        output = reject("loaded-dll-mismatch", "实载引擎.ModuleVersionId 预期")
    loaded = read_object(output / "baseline/map.out")["Loaded"]
    require(len(loaded) == 1 and loaded[0]["Sha256"] == other_sha, "新进程须实际加载一份替换 DLL")
    require(not (output / "baseline/receipt.json").exists(), "实载 DLL 不符时产生了阶段回执")

    if args.unavailable:
        output = reject("target-unavailable", "candidate/restore 退出", version="14.0.2", archive_sha="0" * 64)
        restore = (output / "candidate/restore.out").read_text(encoding="utf-8")
        require("NU1102" in restore and "Du.AutoMapper" in restore and "14.0.2" in restore,
                "公开还原未显示缺少精确版本的 NU1102")
        require(not (output / "candidate/receipt.json").exists(), "不可取得的候选产生了阶段回执")
    print("公开源消费者按预期拒绝全部已请求反例")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--replacement", type=Path, required=True, help="用于换载的 D 批修复包")
    parser.add_argument("--replacement-sha256", required=True, help="独立可信的替换实物摘要")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--unavailable", action="store_true", help="仅在公开 14.0.2 尚不可取得时运行该反例")
    main(parser.parse_args())
