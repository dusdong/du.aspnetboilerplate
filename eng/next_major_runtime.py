"""下一主版本候选的 SDK 与进程实载检查。"""

from pathlib import Path

from verify import require


SDK = "10.0.405"
RUNTIME = "10.0.16"
SDK_CONFIG = {"sdk": {"version": SDK, "rollForward": "disable"}}


def check_shared_paths(paths, dotnet, runtime=RUNTIME):
    """核对进程报告的程序集来自所选宿主的共享框架目录。"""
    shared = Path(dotnet).resolve().parent / "shared"
    for assembly, family, observed in paths:
        expected = shared / family / runtime / (assembly + ".dll")
        require(observed and Path(observed).resolve() == expected.resolve(),
                f"{assembly} 实载共享框架预期 {expected}，取得 {observed}")
