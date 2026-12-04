"""从当前主仓及其固定的 Samples 离线运行双库与审计的六项检查。"""
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "aspnetboilerplate-samples"
DB = SAMPLES / "MultipleDbContextEfCoreDemo"
ISOLATED = ("-E", "-S", "-B")
RESTORE = (*ISOLATED, "eng/replay_r5_restore.py")

# 业务断言与逐例报告由各入口负责。十九例使用双库样例工作目录。
GROUPS = (
    ("十九例", (("十九例", DB, ("-B", "../../eng/r5_db_offline.py")),)),
    ("双租户原件重放", (("双租户原件重放", ROOT, ("-B", "eng/replay_r5_tenant_audit.py")),)),
    ("SimpleTaskSystem 查询七例", (("查询七例", ROOT, (
        *ISOLATED, "aspnetboilerplate-samples/SimpleTaskSystem/validation/check_query_receipts.py",
        "docs/validation/simpletasksystem-upgraded-audit")),)),
    ("恢复文件", (("恢复文件", ROOT, (*RESTORE, "files")),)),
    ("恢复业务", (("恢复业务", ROOT, (*RESTORE, "business")),)),
    ("创建后接续", (
        ("第三批重放", ROOT, (*RESTORE, "handoff")),
        ("等值正例", ROOT, (*ISOLATED, "eng/check_r5_restore_equivalent_numbers.py")),
        ("恢复反例", ROOT, (*ISOLATED, "eng/check_r5_restore_counterexamples.py")),
    )),
)


def git(directory, *args):
    result = subprocess.run(["git", *args], cwd=directory, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {' '.join(args)} 退出 {result.returncode}")
    return result.stdout.strip()


def check_inputs():
    head = git(ROOT, "rev-parse", "--verify", "HEAD")
    print(f"checkout_sha={head}")
    entry = git(ROOT, "ls-tree", head, "--", SAMPLES.name).split()
    if len(entry) != 4 or entry[:2] != ["160000", "commit"] or entry[3] != SAMPLES.name:
        raise ValueError(f"主仓 {head} 的 {SAMPLES.name} gitlink 无效")
    expected = entry[2]
    print(f"samples_gitlink={expected}")
    if not SAMPLES.is_dir() or Path(git(SAMPLES, "rev-parse", "--show-toplevel")).resolve() != SAMPLES:
        raise ValueError(f"Samples 未初始化，需要独立检出 {expected}")
    actual = git(SAMPLES, "rev-parse", "--verify", "HEAD")
    print(f"samples_sha={actual}")
    if actual != expected:
        raise ValueError(f"Samples 提交不符，期望 {expected}，实际 {actual}")


def main():
    try:
        check_inputs()
    except (OSError, ValueError) as exc:
        print(f"输入核对失败，{exc}")
        for group, _ in GROUPS:
            print(f"{group}步骤=skipped（未执行）")
        print("总命令 exit=1")
        return 1

    exits = {}
    for group, commands in GROUPS:
        outputs = []
        for label, cwd, args in commands:
            try:
                run = subprocess.run([sys.executable, *args], cwd=cwd, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, errors="replace")
                exits[label] = run.returncode
                outputs.append((label, run.stdout))
            except OSError as exc:
                exits[label] = None
                outputs.append((label, f"未能启动 {label}，{exc}\n"))

        passed = all(exits[label] == 0 for label, _ in outputs)
        print(f"{group}步骤={'success' if passed else 'failure'}")
        for label, output in outputs:
            if len(commands) > 1:
                print(f"{label}={'success' if exits[label] == 0 else 'failure'}")
            print(output, end="" if output.endswith("\n") else "\n")

    for label, code in exits.items():
        print(f"子命令 {label} exit={code if code is not None else '未启动'}")
    status = int(any(code != 0 for code in exits.values()))
    print(f"总命令 exit={status}")
    return status


if __name__ == "__main__":
    sys.exit(main())
