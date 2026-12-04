"""从主仓重放已归档的双租户 SQL 与探针原件。"""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "docs/validation/tenant-audit"
SAMPLES = ROOT / "aspnetboilerplate-samples"
VERIFIER = SAMPLES / "MultipleDbContextEfCoreDemo/aspnet-core/validation/verify_tenant_audit.py"
STAGES = ("原件校验", "版本核对", "正常重放", "错归属重放")


def check_files(directory, manifest):
    files = {path.name for path in directory.iterdir()}
    if len(manifest) != 13 or files != set(manifest):
        raise ValueError(f"清单应有 13 项，实得 {len(manifest)} 项。"
                         f"缺件 {sorted(set(manifest) - files)}，清单外 {sorted(files - set(manifest))}。")
    for name, expected in sorted(manifest.items()):
        actual = sha256((directory / name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"{name} 摘要不符，期望 {expected}，实际 {actual}。")
        print(f"sha256={actual} file={name}")


def verify_snapshot(receipts, archive, filename):
    return subprocess.run(
        [sys.executable, "-E", "-S", "-B", str(VERIFIER), str(receipts), archive["databases"]["Default"],
         archive["marker"], str(receipts / filename)], text=True, capture_output=True,
    )


def main():
    receipts = ARCHIVE / "receipts"
    stage = "原件校验"
    try:
        archive = json.loads((ARCHIVE / "sql.json").read_bytes())
        check_files(receipts, archive["receiptSha256"])
        print("原件校验 result=PASS files=13")

        stage = "版本核对"
        print(f"历史取证 Samples={archive['samples']}")
        entry = subprocess.check_output(["git", "-C", str(ROOT), "ls-tree", "HEAD", "--", SAMPLES.name],
                                        text=True).split()
        if len(entry) != 4 or entry[:2] != ["160000", "commit"] or entry[3] != SAMPLES.name:
            raise ValueError("当前主仓 HEAD 缺少 Samples gitlink。")
        expected_sha = entry[2]
        print(f"期望 Samples gitlink={expected_sha}")
        top = subprocess.check_output(["git", "-C", str(SAMPLES), "rev-parse", "--show-toplevel"], text=True).strip()
        if Path(top).resolve() != SAMPLES:
            raise ValueError("Samples 尚未检出为独立 Git 工作树。")
        sha = subprocess.check_output(["git", "-C", str(SAMPLES), "rev-parse", "--verify", "HEAD"], text=True).strip()
        print(f"重放核验器 Samples={sha}")
        if sha != expected_sha:
            raise ValueError(f"Samples 版本不符，期望 {expected_sha}，实际 {sha}。")
        print("版本核对 result=PASS")

        stage = "正常重放"
        normal = verify_snapshot(receipts, archive, "tenant-audit-sql-b-rollback.log")
        print(f"正常核验 exit={normal.returncode}")
        if normal.returncode:
            raise ValueError(normal.stderr.strip() or "正式快照核验失败。")
        report = json.loads(normal.stdout)
        expected = {key: archive["evidence"][key] for key in ("database", "tenantB", "administrators", "calls")}
        if report != expected:
            raise ValueError("正式快照的完整 JSON 报告与归档不符。")
        scenarios = ("a-commit", "b-commit", "a-rollback", "b-rollback")
        if set(report["calls"]) != set(scenarios):
            raise ValueError("正式快照缺少约定调用或报告了额外调用。")
        for key in scenarios:
            call = report["calls"][key]
            audit_id, tenant, user = call["auditRow"][:3]
            print(f"{key} marker={call['session']['marker']} tenant={tenant} user={user} "
                  f"personRows={len(call['personRows'])} auditId={audit_id}")
        print("正常重放 result=PASS calls=4")

        stage = "错归属重放"
        wrong = verify_snapshot(receipts, archive, "tenant-audit-wrong-owner.log")
        diagnosis = wrong.stderr.removesuffix("\n")
        print(f"错归属核验 exit={wrong.returncode}\n{diagnosis}")
        if wrong.returncode != 1 or diagnosis != archive["wrongOwnerDiagnostic"]:
            raise ValueError("错归属快照的退出码或完整诊断与归档不符。")
        print("错归属重放 result=PASS")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"{stage} result=FAIL {error}")
        for pending in STAGES[STAGES.index(stage) + 1:]:
            print(f"{pending} 未执行")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
