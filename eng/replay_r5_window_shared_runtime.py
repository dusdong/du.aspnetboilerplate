#!/usr/bin/env python3
"""离线复核 2026-12-07 窗口的现场 Samples 共享运行时。"""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_window_shared_runtime_advisories import replay_advisories
from r5_window_shared_runtime_identity import replay_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    identity = modes.add_parser("identity", help="复核四个现场进程的共享框架选择与实载")
    identity.add_argument("--site-materials", type=Path, required=True)
    advisories = modes.add_parser("advisories", help="独立复算九来源的共享框架产品范围并与留存分析对账")
    advisories.add_argument("--site-materials", type=Path, required=True)
    advisories.add_argument("--window-materials", type=Path, required=True)
    args = parser.parse_args()

    if args.command == "advisories":
        report = replay_advisories(args.site_materials, args.window_materials)
    else:
        report = replay_identity(args.site_materials)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
