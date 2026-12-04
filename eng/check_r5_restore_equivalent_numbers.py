"""在两份汇总的临时副本中逐例重放等值数字，并核对冻结的标准输出。"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_r5_restore import CREATED, IDS, ROOT, require


EVIDENCE = ROOT / "docs/validation"
BASELINE = EVIDENCE / "simpletasksystem-create-handoff-ci/number-precision/local-summary.txt"
BASELINE_SHA256 = "0cfdf774392212f4db3423173097cbf065259020ba9a62727ebfd2b881975952"
FILES = ("acceptance.json", "offline-acceptance.json")


def frozen_stdout():
    summary = BASELINE.read_bytes()
    start = "\n第三批重放=success\n".encode()
    end = "\n恢复反例=success\n".encode()
    require(summary.count(start) == summary.count(end) == 1, f"{BASELINE.name} 缺少唯一的重放边界")
    output = summary.split(start)[1].split(end)[0] + b"\n"
    require(len(output) == 1357 and hashlib.sha256(output).hexdigest() == BASELINE_SHA256,
            f"{BASELINE.name} 冻结输出的长度或 SHA-256 不符")
    return output


def run_cases(evidence, baseline):
    cases = []
    directory = (evidence / CREATED).parent
    for name in FILES:
        path = directory / name
        original = path.read_bytes()
        matches = list(re.finditer(rb'"committedNewId"\s*:\s*([-0-9.eE+]+)(?=\s*[,}])', original))
        require(len(matches) == 1 and Decimal(matches[0][1].decode()) == 2,
                f"{name} 需要唯一且数值为 2 的 committedNewId")
        start, end = matches[0].span(1)
        for literal in ("2", "2.0", "2e0"):
            path.write_bytes(original[:start] + literal.encode() + original[end:])
            process = subprocess.run([sys.executable, "-E", "-S", "-B", ROOT / "eng/replay_r5_restore.py",
                                      "handoff", "--evidence", evidence], capture_output=True)
            cases.append(dict(file=name, literal=literal, exit=process.returncode, stdoutBytes=len(process.stdout),
                              stdoutSha256=hashlib.sha256(process.stdout).hexdigest(),
                              matchesBytes=process.stdout == baseline, diagnostic=process.stderr.decode().strip()))
        path.write_bytes(original)
    return cases


def verify():
    baseline = frozen_stdout()
    with TemporaryDirectory() as work:
        evidence = Path(work)
        for batch in (IDS, CREATED):
            shutil.copytree(EVIDENCE / batch, evidence / batch)
        for name in FILES:
            shutil.copy2((EVIDENCE / CREATED).parent / name, (evidence / CREATED).parent / name)
        cases = run_cases(evidence, baseline)

    print(json.dumps(dict(baselineBytes=len(baseline), baselineSha256=BASELINE_SHA256, cases=cases),
                     ensure_ascii=False, indent=2), flush=True)
    expected = Counter((name, literal) for name in ("acceptance.json", "offline-acceptance.json")
                       for literal in ("2", "2.0", "2e0"))
    actual = Counter((case["file"], case["literal"]) for case in cases)
    require(actual == expected, f"正例执行清单不符，缺少 {list((expected-actual).elements())}，"
                                f"多出或重复 {list((actual-expected).elements())}")
    failed = [(case["file"], case["literal"]) for case in cases if case["exit"] != 0 or not case["matchesBytes"]]
    require(not failed, f"等值数值重放失败 {failed}")


if __name__ == "__main__":
    try:
        verify()
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
