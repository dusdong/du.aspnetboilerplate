"""在临时副本中分别验证恢复文件和恢复业务的拒绝原因。"""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_r5_restore import HISTORY, IDS, ROOT, require


def run():
    evidence = ROOT / "docs/validation"
    with TemporaryDirectory() as work:
        temp = Path(work)
        for batch in (HISTORY, IDS):
            shutil.copytree(evidence / batch, temp / batch)
        sql = temp / IDS
        shutil.copy2((evidence / IDS).parent / "business.json", sql.parent)
        results = []

        def rejected(name, command, expected):
            result = subprocess.run([sys.executable, "-E", "-S", "-B", *command], cwd=ROOT / "eng",
                                    capture_output=True, text=True)
            require(result.returncode == 1 and not result.stdout and expected in result.stderr,
                    f"{name} 拒绝原因不符，退出 {result.returncode}，{result.stderr}")
            results.append(dict(case=name, exit=result.returncode, diagnostic=result.stderr.strip()))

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
        return dict(cases=results, fileFailureSubprocesses=0)


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
