"""在临时副本中分别验证恢复文件和恢复业务的拒绝原因。"""
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_r5_restore import CREATED, HISTORY, IDS, ROOT, TOOLS, require


EXPECTED_CASES = ("单字节变更", "原件及摘要行同时缺失", "新任务 ID 错置", "缺少最终 GetTasks",
                  "第三批缺少 handoff.json 及摘要行", "第三段多一次写尝试", "汇总错报第三段尝试数",
                  "公开回执错报第三段尝试数", "现场汇总新任务 ID 精度差异", "公开回执新任务 ID 精度差异")


def run():
    evidence = ROOT / "docs/validation"
    with TemporaryDirectory() as work:
        temp = Path(work)
        for batch in (HISTORY, IDS, CREATED):
            shutil.copytree(evidence / batch, temp / batch)
        sql = temp / IDS
        shutil.copy2((evidence / IDS).parent / "business.json", sql.parent)
        created = temp / CREATED
        acceptance = created.parent / "acceptance.json"
        public = created.parent / "offline-acceptance.json"
        shutil.copy2((evidence / CREATED).parent / acceptance.name, acceptance)
        shutil.copy2((evidence / CREATED).parent / public.name, public)
        results = []
        errors = []

        def rejected(name, command, expected):
            result = subprocess.run([sys.executable, "-E", "-S", "-B", *command], cwd=ROOT / "eng",
                                    capture_output=True, text=True)
            results.append(dict(case=name, exit=result.returncode, diagnostic=result.stderr.strip()))
            if result.returncode != 1 or result.stdout or expected not in result.stderr:
                errors.append(f"{name} 期望退出 1、空标准输出及诊断 {expected!r}，"
                              f"实际退出 {result.returncode}，标准输出 {result.stdout!r}，诊断 {result.stderr.strip()!r}")

        # 由外层观察正式入口启动的子进程，确认摘要失败先于任何业务重放。
        trace = temp / "launches"
        observe = ("import runpy,sys\nfrom pathlib import Path\n"
                   "trace=Path(sys.argv.pop(1))\n"
                   "def audit(event,args):\n"
                   "    if event=='subprocess.Popen': trace.write_text(str(args[0]))\n"
                   "sys.addaudithook(audit)\nsys.argv=sys.argv[1:]\nrunpy.run_path(sys.argv[0],run_name='__main__')")
        files = ["-c", observe, trace, "replay_r5_restore.py", "files", "--evidence", temp]
        ids = sql / "task-ids.json"
        raw = ids.read_bytes()
        ids.write_bytes(raw[:-1] + b" ")
        rejected("单字节变更", files, "task-ids.json SHA-256 不符")
        require(not trace.exists(), "摘要错误后启动了重放")
        ids.unlink()
        manifest = sql / "SHA256SUMS"
        manifest.write_text("".join(s for s in manifest.read_text().splitlines(True) if not s.endswith("  task-ids.json\n")))
        rejected("原件及摘要行同时缺失", files, "缺少 ['task-ids.json']")
        require(not trace.exists(), "成员缺失后启动了重放")
        shutil.copy2(evidence / IDS / "SHA256SUMS", manifest)

        # 直接驱动正式入口所调用的业务函数，保持成功汇总与所有其他原件不动。
        semantic = ["-c", "from pathlib import Path\nimport sys\nfrom r5_restore_business import derive\n"
                    "try: derive(Path(sys.argv[1]))\nexcept ValueError as e: sys.exit(str(e))", sql]
        wrong = json.loads(raw)
        wrong["pairs"][1]["restoredId"] += 1
        ids.write_text(json.dumps(wrong, ensure_ascii=False))
        rejected("新任务 ID 错置", semantic, wrong["pairs"][1]["marker"] + " ID 映射不符")
        ids.write_bytes(raw)
        http = sql / "http.json"
        events = json.loads(http.read_bytes())
        require(events[-1]["path"].endswith("GetTasks?State=0"), "反例输入缺少归档最终查询")
        http.write_text(json.dumps(events[:-1], ensure_ascii=False))
        rejected("缺少最终 GetTasks", semantic, "缺少创建后最终新会话 GetTasks")
        shutil.copy2(evidence / IDS / http.name, http)

        missing = created / "handoff.json"
        missing.unlink()
        sums = created / "SHA256SUMS"
        sums.write_text("".join(line for line in sums.read_text().splitlines(True)
                                if not line.endswith("  handoff.json\n")))
        handoff = ["replay_r5_restore.py", "handoff", "--evidence", temp]
        rejected("第三批缺少 handoff.json 及摘要行", ["-c", observe, trace, *handoff], "缺少 ['handoff.json']")
        require(not trace.exists(), "第三批缺件后启动了重放")
        shutil.copy2(evidence / CREATED / missing.name, missing)
        shutil.copy2(evidence / CREATED / sums.name, sums)

        attempts = created / "task-attempts.json"
        original = attempts.read_bytes()
        sends = json.loads(original)
        resumed, = [r for r in json.loads((created / "environment.json").read_bytes())["processes"]
                    if r.get("stage") == "resume"]
        sends.append(dict(sends[-1], stage="resume", hostPid=resumed["hostPid"], attempt=len(sends) + 1))
        attempts.write_text(json.dumps(sends, ensure_ascii=False))
        rejected("第三段多一次写尝试", [TOOLS / "check_create_handoff.py", "receipt", created], "恢复侧发送尝试或写入回执数不符")
        attempts.write_bytes(original)

        report = json.loads(acceptance.read_bytes())
        require(report["ordinaryClone"]["resumeAttempts"] == 0, "反例输入的归档尝试数应为零")
        report["ordinaryClone"]["resumeAttempts"] = 1
        acceptance.write_text(json.dumps(report, ensure_ascii=False))
        rejected("汇总错报第三段尝试数", handoff, "acceptance.json ordinaryClone.resumeAttempts 不符，重算 0，归档 1")
        shutil.copy2((evidence / CREATED).parent / acceptance.name, acceptance)

        report = json.loads(public.read_bytes())
        require(report["result"]["ordinaryClone"]["resumeAttempts"] == 0, "公开回执反例需要第三段写尝试为零的输入")
        report["result"]["ordinaryClone"]["resumeAttempts"] = 1
        public.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        rejected("公开回执错报第三段尝试数", handoff, "offline-acceptance.json result.ordinaryClone.resumeAttempts 不符，重算 0，归档 1")
        shutil.copy2((evidence / CREATED).parent / public.name, public)

        for path, name, field in (
            (acceptance, "现场汇总新任务 ID 精度差异", "ordinaryClone.committedNewId"),
            (public, "公开回执新任务 ID 精度差异", "result.ordinaryClone.committedNewId"),
        ):
            original = path.read_bytes()
            matches = list(re.finditer(rb'"committedNewId"\s*:\s*([-0-9.eE+]+)(?=\s*[,}])', original))
            require(len(matches) == 1 and Decimal(matches[0][1].decode()) == 2,
                    f"{path.name} 精度反例需要唯一且数值为 2 的 committedNewId")
            start, end = matches[0].span(1)
            path.write_bytes(original[:start] + b"2.0000000000000001" + original[end:])
            rejected(name, handoff, f"{path.name} {field} 不符，重算 2，归档 2.0000000000000001")
            path.write_bytes(original)

        if errors:
            raise ValueError(json.dumps(results, ensure_ascii=False, indent=2) + "\n" + "\n".join(errors))
        return dict(cases=results, fileFailureSubprocesses=0)


def check_results(report):
    counts = Counter(row["case"] for row in report["cases"])
    wanted = Counter(EXPECTED_CASES)
    require(counts == wanted, f"恢复反例执行清单不符，缺少 {list((wanted-counts).elements())}，"
            f"多出或重复 {list((counts-wanted).elements())}")
    for row in report["cases"]:
        require(row["exit"] == 1 and row["diagnostic"], f"恢复反例退出码或诊断不符 {row}")


if __name__ == "__main__":
    try:
        report = run()
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
        check_results(report)
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
