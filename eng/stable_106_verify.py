#!/usr/bin/env python3
"""10.6 原定稿单件。wait 写本地查账记录，capture 和 sources 匿名取件，cli 和 issuer 只读取证，report 离线复核。"""

from contextlib import contextmanager, nullcontext
from http.client import HTTPException
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import existing_106 as existing
from existing_106_proof import regular
from observe_106_fetch import endpoint
import publish_106_stable as stable
from release_contract import Blocked
import release_pair
import stable_106_report as report
from verify import VerificationError, require, sha256


class Expired(Exception):
    pass


@contextmanager
def deadline(seconds):
    # 单调时钟限制轮次和睡眠，进程计时器也覆盖原查账内部的阻塞取件。
    def stop(number, frame):
        if number == signal.SIGTERM:
            raise KeyboardInterrupt
        raise Expired

    end = time.monotonic() + seconds
    previous = {s: signal.signal(s, stop) for s in (signal.SIGALRM, signal.SIGTERM)}
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield end
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for s, handler in previous.items():
            signal.signal(s, handler)


class Round(stable.Release):
    """仅在本轮锁内复用已核实的首次运行事实。"""

    def confirm(self, binding):
        require(self.unique_run(binding) == binding["runId"], "原运行不唯一或运行号不符")
        self.result = super().facts(binding)
        require(self.result["success"] is True, "原运行未证实成功，只可人工查证")
        self.subject = stable.encoded(binding)

    def facts(self, binding):
        require(self.subject == stable.encoded(binding), "查账绑定已变")
        return self.result


def known_delay(binding, observation):
    require(observation["packageId"] == binding["packageId"] and observation["version"] == binding["packageVersion"]
            and observation["manifestSha256"] == stable.MANIFEST_SHA and observation["status"] == "pending",
            "公开观察与本件不符")
    main_url = stable.public.package_url(binding["packageId"], binding["packageVersion"])
    urls = [endpoint(main_url)]
    events = observation["main"]["observations"]
    if binding["kind"] == "snupkg":
        symbols = observation["symbols"]
        require(len(events) == 1 and events[0]["url"] == urls[0] and type(events[0]["httpStatus"]) is int
                and events[0]["httpStatus"] == 200,
                "符号前置主包未取得")
        urls = existing.public.pdb_urls(symbols["debug"])
        events = symbols["observations"]
    require(len(events) == len(urls) and all(
        event["url"] == event["effectiveUrl"] == url and type(event["httpStatus"]) is int
        and event["httpStatus"] == 404 for event, url in zip(events, urls)), "仅明确的目标 404 可自动等待")


def check_observations(book, row):
    folder = book.work / row["receipt"]
    if not folder.exists():
        require(not folder.is_symlink() and row["status"] == "intent", "原回执缺失")
        return
    for previous in book.history(row, book.release.result):
        report.accepted(previous)
        if previous["status"] == "pending":
            known_delay(row["binding"], previous["public"])
        else:
            require(previous["status"] == previous["public"]["status"] == "verified", "历史观察冲突")


def check_once(work, expected, args, end):
    with existing.locked(work):
        revision = existing.revision_root(work)
        with existing.locked(revision) if revision.exists() else nullcontext():
            release = Round()
            binding = report.subject(args, release)
            book = report.open_book(release, work, expected, binding)
            row = book.records[-1]
            require(len(book.records) == binding["sequence"] and row["status"] in ("intent", "pending", "verified"),
                    "只可续验同一末件，冲突或待核归属须人工查证")
            if row["status"] == "verified":
                report.accepted(release_pair.check_receipt(book, row))
                return True, expected
            if "unsent" in row:
                from stable_106_recover import wait_grant
                args.recovery_wait = wait_grant(book, args)
            release.confirm(binding)
            check_observations(book, row)
            if time.monotonic() >= end:
                raise Expired
            code = book.reconcile(SimpleNamespace(archive=binding["fileName"], proof=None, proof_sha256=None,
                                                   wait=args.recovery_wait))
            require(code in (0, 2), "公开核验冲突，保留本轮原件")
            result = release_pair.check_receipt(book, row)
            report.accepted(result)
            if code == 2:
                known_delay(binding, result["public"])
            return code == 0, sha256(regular(book.path))


def wait(args):
    require(1 <= args.seconds <= 1800 and 1 <= args.rounds <= 60, "总秒数须为 1–1800，轮数须为 1–60")
    # 已消耗的续验许可仅在本次有限循环中复用，调用方复用参数也不能跨次沿用。
    args = SimpleNamespace(**(vars(args) | {"recovery_wait": None}))
    with deadline(args.seconds) as end:
        work = existing.directory(args.work.absolute())
        regular(work / "ledger.lock")
        expected = args.ledger_sha256
        for n in range(1, args.rounds + 1):
            if time.monotonic() >= end:
                raise Expired
            done, expected = check_once(work, expected, args, end)
            print(f"第 {n} 轮，原账 SHA-256 {expected}", flush=True)
            left = end - time.monotonic()
            if left <= 0:
                raise Expired
            if done:
                print("本件已验，未推进下一件")
                return 0
            if n < args.rounds:
                # 扣除本轮实际耗时，再平分剩余间隔。为末轮下载验签预留总预算的 10%，最多两分钟。
                reserve = min(120, args.seconds / 10)
                interval = (left - reserve) / (args.rounds - n)
                time.sleep(min(left, max(15, interval)))
    print("轮数耗尽，仍待索引，禁止重发", file=sys.stderr)
    return 2


def main(argv=None):
    parser = stable.Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("wait", "capture", "sources", "report", "issuer", "cli"):
        command = commands.add_parser(name, allow_abbrev=False)
        files = ["binding"]
        if name in ("wait", "report"):
            command.add_argument("--work", type=Path, required=True)
            command.add_argument("--ledger-sha256", required=True)
        if name == "wait":
            command.add_argument("--seconds", type=int, required=True)
            command.add_argument("--rounds", type=int, required=True)
        if name in ("capture", "sources"):
            command.add_argument("--output", type=Path, required=True)
        if name == "capture":
            command.add_argument("--bundle", type=Path, required=True)
        if name in ("sources", "report"):
            files.append("public")
        if name == "cli":
            files.append("run")
        if name == "report":
            files.extend(("cli", "run"))
            command.add_argument("--login", type=Path)
            command.add_argument("--login-sha256")
            command.add_argument("--sources-root", type=Path)
            command.add_argument("--remote", type=Path)
            command.add_argument("--remote-sha256")
        for key in files:
            command.add_argument("--" + key, type=Path, required=True)
            command.add_argument("--" + key + "-sha256", required=True)
    try:
        args = stable.parse_args(parser, argv)
        if args.command == "wait":
            return wait(args)
        if args.command in ("issuer", "cli"):
            from stable_106_issuer import TermPending
            try:
                proof = report.execute(args)
            except TermPending as pending:
                until = pending.until.isoformat().replace("+00:00", "Z")
                print(f"签发期限尚未届满，最早复核时间 {until}，禁止重发", file=sys.stderr)
                return 1
            except Exception:
                print("无法核实托管作业依据，停止关闭", file=sys.stderr)
                return 1
            print((proof if args.command == "cli" else stable.encoded(proof)).decode(), end="")
            return 0
        print(stable.encoded(report.execute(args)).decode(), end="")
        return 0
    except Expired:
        print("续验总时限耗尽，保留原件并核对当前指针", file=sys.stderr)
        return 124
    except KeyboardInterrupt:
        print("单件核验取消，保留原件并核对当前指针", file=sys.stderr)
        return 130
    except (stable.Invalid, VerificationError, Blocked) as error:
        print(f"单件核验停止：{error}", file=sys.stderr)
    except (OSError, HTTPException, KeyError, IndexError, OverflowError, BadZipFile, ParseError,
            ValueError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(f"单件核验停止：{type(error).__name__}，请查原件", file=sys.stderr)
    return 1


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    sys.exit(main())
