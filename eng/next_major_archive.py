"""定位并核对下一主版本的冻结消费输入。"""

from hashlib import sha256

from verify import ROOT


ARCHIVE = ROOT / "openspec/changes/archive/2026-12-11-target-next-major-core-net10-only"
# 工作树读取归档副本。交接清单的 gitPath 仍指向冻结提交中的原路径。
FRAMEWORK_10_6_ARCHIVE_MAPPING = (
    "openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/candidate-mapping.json"
)
# 摘要来自归档前最小后端 D/final-c3 与 Samples E/run-4 的独立回执。
API_BASELINE_SHA256 = "712342f36f0176fb1cb9e446d659e0273ee5968fa45dabe89fd734333ea45498"
MAPPING_SHA256 = "1f7ce6b060d3abfc32f5b05bb25f253482b2bf5cf5ec23bb4e0f6486c13701ae"


def checked_archive_bytes(path, expected):
    try:
        content = path.read_bytes()
    except FileNotFoundError as error:
        raise ValueError(f"归档输入缺失：{path}") from error
    actual = sha256(content).hexdigest()
    if actual != expected:
        raise ValueError(f"归档输入 SHA-256 不符：{path}，预期 {expected}，实际 {actual}")
    return content
