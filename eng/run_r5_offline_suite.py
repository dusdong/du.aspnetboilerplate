"""从当前主仓及其固定的 Samples 离线运行双库与审计的六项检查。"""
from collections import Counter, defaultdict
import os
import shlex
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

# 以已验收工作流中的工作目录和命令为准。显示标签不参与调用身份比较。
EXPECTED = {
    "十九例": {("aspnetboilerplate-samples/MultipleDbContextEfCoreDemo",
              "-B ../../eng/r5_db_offline.py"): "十九例"},
    "双租户原件重放": {(".", "-B eng/replay_r5_tenant_audit.py"): "双租户原件重放"},
    "SimpleTaskSystem 查询七例": {
        (".", "-E -S -B aspnetboilerplate-samples/SimpleTaskSystem/validation/check_query_receipts.py "
              "docs/validation/simpletasksystem-upgraded-audit"): "查询七例"},
    "恢复文件": {(".", "-E -S -B eng/replay_r5_restore.py files"): "恢复文件"},
    "恢复业务": {(".", "-E -S -B eng/replay_r5_restore.py business"): "恢复业务"},
    "创建后接续": {
        (".", "-E -S -B eng/replay_r5_restore.py handoff"): "第三批重放",
        (".", "-E -S -B eng/check_r5_restore_equivalent_numbers.py"): "等值正例",
        (".", "-E -S -B eng/check_r5_restore_counterexamples.py"): "恢复反例",
    },
}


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
        for group in EXPECTED:
            print(f"{group}步骤=skipped（未执行）")
        print("总命令 exit=1")
        return 1

    scheduled = defaultdict(list)
    for group, commands in GROUPS:
        scheduled[group].extend(commands)

    exits = []
    coverage = []
    success = True
    for group in dict.fromkeys((*EXPECTED, *scheduled)):
        expected = EXPECTED.get(group, {})
        started = Counter()
        outputs = []
        for label, cwd, args in scheduled[group]:
            key = (Path(os.path.relpath(cwd, ROOT)).as_posix(), shlex.join(args))
            name = expected.get(key, label)
            try:
                run = subprocess.run([sys.executable, *args], cwd=cwd, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, errors="replace")
                started[key] += 1
                outputs.append((name, run.returncode, run.stdout))
            except OSError as exc:
                outputs.append((name, None, f"未能启动 {name}，{exc}\n"))

        passed = group in EXPECTED and all(code == 0 for _, code, _ in outputs)
        for key in dict.fromkeys((*expected, *started)):
            wanted = int(key in expected)
            count = started[key]
            detail = f"{group} / {expected.get(key, '额外调用')} cwd={key[0]} python {key[1]} 期望 {wanted} 次，实际 {count} 次"
            if count != wanted:
                passed = False
                difference = "缺失" if count < wanted else "重复" if wanted else "未约定"
                detail = f"{difference} {detail}"
            coverage.append(detail)
        success = success and passed
        print(f"{group}步骤={'success' if passed else 'failure'}")
        for name, code, output in outputs:
            exits.append((name, code))
            if len(expected) > 1:
                print(f"{name}={'success' if code == 0 else 'failure'}")
            print(output, end="" if output.endswith("\n") else "\n")

    for label, code in exits:
        print(f"子命令 {label} exit={code if code is not None else '未启动'}")
    for detail in coverage:
        print(f"调度核对 {detail}")
    status = int(not success)
    print(f"总命令 exit={status}")
    return status


if __name__ == "__main__":
    sys.exit(main())
