#!/usr/bin/env python3
"""从原正式账本核验前置，单独处理已核准的一对定稿。status 和 plan 只读。"""

from contextlib import nullcontext
from http.client import HTTPException
import os
from pathlib import Path
import subprocess
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import existing_106 as existing
from existing_106_proof import digest, regular, same, sync_dir
import publish_106_stable as stable
from release_contract import Blocked
import release_history
from release_plan import Invalid, Parser
from verify import VerificationError, require, sha256


# 原账本的完整前两条（含首次失败和恢复）与批次身份，按原审批格式规范化。
PREFIX_SHA = "6cae376e4b555c90e5722e17030055a0d60b1ddd065eb3d6fca0d1faff1c1409"


def check_receipt(book, row):
    folder = book.work / row["receipt"] / row["observation"]
    result = stable.load(regular(folder / "result.json"), row["receiptSha256"])
    if row["status"] == "verified":
        try:
            release_history._payload(folder, book.release.packages[row["binding"]["packageId"]], result)
        except Blocked as error:
            raise VerificationError("已验公开原件与冻结身份不符") from error


class PairLedger(stable.Ledger):
    """共用单件格式和检查，仅替换选件次序与持久化位置。"""

    def __init__(self, origin):
        self.origin = origin
        self.release = origin.release
        self.work = origin.work.parent / stable.PAIR_ROOT
        self.path = self.work / "ledger.json"
        self.records = []
        self.ledger_sha = None
        self.intents, self.runs, self.logins = origin.intents.copy(), origin.runs.copy(), origin.logins.copy()
        prefix = self.release.identity | {"records": origin.records[:2]}
        require(origin.work.name == "ledger" and self.release.identity["scope"] == existing.SCOPE
                and 2 <= len(origin.records) <= 4 and digest(stable.encoded(prefix)) == PREFIX_SHA
                and all(row.get("recordType") == "existingEvidence" for row in origin.records[2:]),
                "须从原正式账本已验的两件和原批身份接续，不可混批、跳号或重开")
        regular(origin.work / "ledger.lock")
        for row in origin.records[:2]:
            require(row["status"] == "verified", "原主符前置尚未核实")
            check_receipt(origin, row)
        self.identity = self.release.identity | {"prefixSha256": PREFIX_SHA,
            "rootSha256": digest(os.fsencode(origin.work)), "positions": list(stable.PAIR_POSITIONS)}
        frozen = list(self.release.items.values())
        self.items = [frozen[n - 1] for n in stable.PAIR_POSITIONS]
        if not os.path.lexists(self.work):
            return
        existing.directory(self.work)
        self.ledger_sha = sha256(regular(self.path))
        state = stable.load(self.path, self.ledger_sha)
        self.records = state.pop("records")
        same(state, self.identity, "独立记录的原账、批次或位置不符")
        require(type(self.records) is list and 1 <= len(self.records) <= len(self.items), "独立记录为空或超限")
        for index, entry in enumerate(self.records):
            self.validate_row(entry, self.items[index]["fileName"])
            require(entry["status"] == "verified" or index == len(self.records) - 1, "主包未验不可继续")
        allowed = {"ledger.json"} | {f"evidence-{ticket}" for ticket in self.intents - origin.intents}
        require({p.name for p in self.work.iterdir()} <= allowed, "独立记录混入其他文件")

    def verified_refs(self):
        require(self.complete_prefix(), "独立意向尚未核实")
        return [digest(stable.encoded(row)) for row in self.records]

    def github_writer(self):
        if os.environ.get("GH_TOKEN"):
            return super().github_writer()
        # 在意向落盘前选定唯一写入方式，全程由 gh 管理现有凭据。
        result = subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "GET",
                                 "-H", "X-GitHub-Api-Version: 2026-03-10", "user", "--jq", ".login"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=45)
        require(result.returncode == 0 and result.stdout.strip() == stable.oidc.OWNER.encode(),
                "GitHub CLI 当前登录身份与核准的发布者不符或未能核实")

        def write(endpoint, method, data):
            return stable.oidc.github(endpoint, method=method, data=data, include_status=True, timeout=90)

        return write

    def expected_labels(self):
        return existing.public.expected_labels(self.origin.records + self.records, self.release.items)

    def same_draft(self, binding):
        return self.origin.same_draft(binding)

    def validate_attempt(self, entry, name):
        require(entry["binding"]["loginRun"] not in self.logins, "单件登录已用")
        super().validate_attempt(entry, name)
        evidence = self.work / entry["receipt"]
        require(not evidence.is_symlink(), "独立原件路径不能经链接替换")
        if entry["status"] != "intent":
            check_receipt(self, entry)

    def plan(self, fields, proof_sha):
        approval = self.release.approval(fields)
        require(approval["sequence"] in stable.PAIR_POSITIONS, "仅限核准的定稿主包和符号")
        require(approval["loginRun"] not in self.runs | self.logins, "每件必须单独取得新登录")
        first = self.origin.records[0]["binding"]
        require(all(approval[key] == first[key] for key in ("draftId", "tagCommit", "tagObject")),
                "原标签或草稿身份不符")
        if proof_sha is not None:
            return self.recovery_plan(approval, proof_sha)
        require(self.complete_prefix() and len(self.records) < len(self.items)
                and approval["sequence"] == self.items[len(self.records)]["sequence"],
                "只可申请首个未登记件，未决意向先查证")
        return approval

    def unchanged(self):
        require(sha256(regular(self.origin.path)) == self.origin.ledger_sha, "原账本已变")
        if self.ledger_sha is None:
            require(not os.path.lexists(self.work), "独立目录已出现，请重新核查")
        else:
            require(sha256(regular(self.path)) == self.ledger_sha, "独立账本已变")

    def save(self):
        self.unchanged()
        if self.ledger_sha is None:
            self.work.mkdir(mode=0o700)
            sync_dir(self.work.parent)
        stable.write_durable_json(self.path, self.identity | {"records": self.records})
        self.ledger_sha = sha256(regular(self.path))

    def status(self):
        rows = []
        for index, item in enumerate(self.items):
            row = self.records[index] if index < len(self.records) else {}
            binding = row.get("binding", {})
            accepted = None
            if "observation" in row:
                path = self.work / row["receipt"] / row["observation"] / "result.json"
                accepted = stable.load(path, row["receiptSha256"])["accepted"]
            rows.append({key: item[key] for key in ("sequence", "packageId", "version", "kind", "fileName", "sha256")}
                        | {key: binding.get(key) for key in ("intent", "runId", "loginRun")}
                        | {"status": row.get("status", "unrecorded"), "accepted": accepted})
        verified = [row["sequence"] for row in rows if row["status"] == "verified"]
        current = next((row for row in rows if row["status"] != "verified"), None)
        prefix = len(self.origin.records)
        return dict(verifiedPrefix=prefix, total=len(self.release.items), firstBlock=prefix + 1,
                    ledgerSha256=self.origin.ledger_sha, pairLedgerSha256=self.ledger_sha,
                    pairVerified=verified, records=rows, actionsAllowed=False,
                    nextSequence=current["sequence"] if current else None,
                    nextAction=("plan" if current["status"] == "unrecorded" else "reconcile") if current else None)


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", allow_abbrev=False).add_argument("--work", type=Path, required=True)
    stable.add_single_commands(commands, require_work=True)
    try:
        args = stable.parse_args(parser, argv)
        work = existing.directory(args.work.absolute())
        regular(work / "ledger.lock")
        writing = args.command in ("submit", "reconcile")
        with existing.locked(work) if writing else nullcontext():
            origin = stable.Ledger(stable.Release(), work)
            pair = origin.pair or PairLedger(origin)
            if writing:
                return pair.submit(args) if args.command == "submit" else pair.reconcile(args)
            report = pair.status() if args.command == "status" else pair.plan(
                stable.plan_fields(args), args.not_accepted_sha256)
            pair.unchanged()
            print(stable.encoded(report).decode(), end="")
            return 0
    except (Invalid, VerificationError) as error:
        print(f"独立单件操作停止：{error}", file=sys.stderr)
    except (OSError, HTTPException, KeyError, IndexError, OverflowError, BadZipFile, ParseError,
            ValueError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(f"独立单件操作停止：{type(error).__name__}，保留原件，已有意向请查原记录", file=sys.stderr)
    return 1


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    sys.exit(main())
