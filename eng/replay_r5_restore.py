"""从事件树重放冻结的恢复文件或跨库任务业务原件。"""
import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from r5_restore_business import derive, require

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "aspnetboilerplate-samples"
TOOLS = SAMPLES / "SimpleTaskSystem/validation"
HISTORY = "simpletasksystem-interrupted-restore"
IDS = "simpletasksystem-restored-task-ids/sql"
CREATED = "simpletasksystem-after-create/sql"
# 成员和清单摘要取自主仓 772bbd4b2eea308513c8ab1a9684142dda5c520f。
COMMON = set("""after backup before environment handoff http media plan-after plan-before plan-resumed
                source-final source-resumed source target-resumed update-committed upgraded""".split())
BATCHES = {
    HISTORY: (COMMON | {"replay"}, "58055f5c9a6f4cfe3165d299943f6a06a6d458532358de2b266d4aa2d3e168de"),
    IDS: (COMMON | {"id-gap", "task-ids"}, "da5a3622a8e8a954cde10b06c46e9816339531e20515a4234706491038834b63"),
    # 第三批原件在 3f6da90e9c91869c187f89df194545f57ffbda81 接入。
    CREATED: (COMMON | {"create-committed", "plan-after-create", "source-after-create", "target-after-create",
                        "task-attempts"}, "4da2e6d83ac0befd876a00a043502943473917a619bc8af15184fba875e3b3ef"),
}
STAGES = [("source", "before", "plan-before", 2), ("source-resumed", "target-resumed", "plan-resumed", 1),
          ("source-final", "after", "plan-after", 0)]


def manifest(root, batch):
    names, digest = BATCHES[batch]
    path = root / batch
    manifest_bytes = (path / "SHA256SUMS").read_bytes()
    rows = [line.split(maxsplit=1) for line in manifest_bytes.decode().splitlines()]
    expected = {n + ".json" for n in names}
    declared = [name for _, name in rows]
    present = {p.name for p in path.iterdir() if p.is_file() and p.name != "SHA256SUMS"}
    for label, members in (("摘要清单", declared), ("原件目录", present)):
        counts = Counter(members)
        require(counts == Counter(expected), f"{batch} {label}成员不符，缺少 {sorted(expected-counts.keys())}，"
                f"多出或重复 {sorted((counts-Counter(expected)).keys())}")
    require(hashlib.sha256(manifest_bytes).hexdigest() == digest, f"{batch}/SHA256SUMS 与归档摘要不符")
    for sha, name in rows:
        require(hashlib.sha256((path / name).read_bytes()).hexdigest() == sha, f"{batch}/{name} SHA-256 不符")
    return dict(files=len(rows), manifestSha256=digest)


def sample_command(script, *paths):
    result = subprocess.run([sys.executable, "-E", "-S", "-B", TOOLS / script, *paths], capture_output=True)
    require(result.returncode == 0, result.stderr.decode().strip() or f"{script} 退出 {result.returncode}")
    return result.stdout


def check_samples():
    expected = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD:aspnetboilerplate-samples"]).strip()
    actual = subprocess.check_output(["git", "-C", SAMPLES, "rev-parse", "HEAD"]).strip()
    require(expected == actual, f"Samples gitlink 不符，期望 {expected.decode()}，实际 {actual.decode()}")


def read_summary(path):
    try:
        return json.loads(path.read_bytes(), parse_float=Decimal)
    except (ValueError, InvalidOperation) as exc:
        raise ValueError(f"{path.name} JSON 无效，{exc}") from exc


def compare_field(field, actual, archived):
    if isinstance(actual, dict) and isinstance(archived, dict):
        for key, value in actual.items():
            require(key in archived, f"{field}.{key} 归档缺少字段")
            compare_field(f"{field}.{key}", value, archived[key])
        extra = sorted(archived.keys() - actual.keys())
        require(not extra, f"{field} 归档多出字段 {extra}")
    elif isinstance(actual, list) and isinstance(archived, list):
        require(len(actual) == len(archived), f"{field} 数组长度不符，重算 {len(actual)}，归档 {len(archived)}")
        for index, (value, saved) in enumerate(zip(actual, archived)):
            compare_field(f"{field}[{index}]", value, saved)
    elif actual != archived or isinstance(actual, bool) != isinstance(archived, bool):
        if isinstance(archived, Decimal):
            saved = str(archived)
        elif isinstance(archived, (list, dict)):
            saved = "JSON 数组" if isinstance(archived, list) else "JSON 对象"
        else:
            saved = json.dumps(archived, ensure_ascii=False)
        raise ValueError(f"{field} 不符，重算 {json.dumps(actual, ensure_ascii=False)}，归档 {saved}")


def check_handoff(root):
    integrity = manifest(root, CREATED)
    branch_input = manifest(root, IDS)
    check_samples()
    branch = json.loads(sample_command("check_create_handoff.py", "branch", root / IDS))
    receipt = json.loads(sample_command("check_create_handoff.py", "receipt", root / CREATED))
    actual = dict(verifiedFiles=integrity["files"], branchChecks=branch, ordinaryClone=receipt)
    directory = (root / CREATED).parent
    archived = read_summary(directory / "acceptance.json")
    for key, value in actual.items():
        require(key in archived, f"acceptance.json 缺少 {key}")
        compare_field(f"acceptance.json {key}", value, archived[key])
    result = dict(manifestSha256=integrity["manifestSha256"], branchInput=branch_input, **actual)
    public = directory / "offline-acceptance.json"
    report = read_summary(public)
    require(isinstance(report, dict) and "result" in report, f"{public.name} 缺少 result")
    compare_field(f"{public.name} result", result, report["result"])
    return result


def check_batch(path):
    reports = []
    for left, right, name, pending in STAGES:
        output = sample_command("reconcile.py", *(path / (n + ".json") for n in ("backup", left, right)))
        require(output == (path / (name + ".json")).read_bytes(), name + " 输出字节与归档不符")
        require(json.loads(output)["pending"] == pending, name + " 待办不符")
        reports.append(dict(plan=name, pending=pending, bytes=len(output), matchesBytes=True))
    cases = json.loads(sample_command("check_restore_files.py", path))["rejected"]
    files = {f["type_desc"]: f for f in json.loads((path / "backup.json").read_bytes())["files"]}
    data, log = files["ROWS"], files["LOG"]
    name = data["name"]
    expected = {
        "恢复库空清单": ("恢复库", "缺少文件清单", "ROWS", "LOG"),
        "恢复库缺日志": ("恢复库", "缺少", log["name"] + " (LOG)"),
        "升级库缺数据": ("升级库", "缺少", name + " (ROWS)"),
        "备份缺数据": ("备份快照缺少 ROWS",), "备份缺日志": ("备份快照缺少 LOG",),
        "逻辑名不同": ("恢复库", name + " (ROWS)", "多出", name + "_other"),
        "文件类型不同": ("恢复库", name, "期望 ROWS，实际 LOG"),
        "物理路径缺失": ("恢复库", name, "缺少非空物理路径"),
        "物理路径为空白": ("恢复库", name, "缺少非空物理路径"),
        "跨库路径重合": ("升级库与恢复库物理路径重合", data["physical_name"]),
    }
    require(Counter(c["case"] for c in cases) == Counter(expected.keys()), "十个具名反例的名称或次数不符")
    for case in cases:
        require(case["exit"] == 1 and case["stdoutBytes"] == 0
                and all(s in case["diagnostic"] for s in expected[case["case"]]), f"反例回执不符 {case}")
    return dict(plans=reports, rejected=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=["files", "business", "handoff"])
    parser.add_argument("--evidence", type=Path, default=ROOT / "docs/validation", help="恢复证据归档根目录")
    args = parser.parse_args()
    try:
        if args.check == "files":
            results = {batch: manifest(args.evidence, batch) for batch in (HISTORY, IDS)}
            check_samples()
            for batch in results:
                results[batch].update(check_batch(args.evidence / batch))
        elif args.check == "handoff":
            results = check_handoff(args.evidence)
        else:
            integrity = manifest(args.evidence, IDS)
            results = dict(**integrity, **derive(args.evidence / IDS))
        print(json.dumps(results, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
