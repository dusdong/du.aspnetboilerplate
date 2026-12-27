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
from existing_106_proof import digest, read, regular, same, sync_dir
import publish_106_stable as stable
from release_contract import Blocked
import release_history
from release_plan import Invalid, Parser
from verify import VerificationError, require, sha256


# 原账本的完整前两条（含首次失败和恢复）与批次身份，按原审批格式规范化。
PREFIX_SHA = "6cae376e4b555c90e5722e17030055a0d60b1ddd065eb3d6fca0d1faff1c1409"


# 两件正式受理并验收后固定。只限制新操作，不以今天的整账摘要复核历史快照。
VERIFIED_PAIR_SHA = "633eef07cc8c48ef3aa73a59983758afa18766393d9d76684938d9cf76f65dcc"


def check_receipt(book, row):
    folder = book.work / row["receipt"] / row["observation"]
    result = stable.load(regular(folder / "result.json"), row["receiptSha256"])
    if row["status"] == "verified":
        try:
            release_history._payload(folder, book.release.packages[row["binding"]["packageId"]], result)
        except Blocked as error:
            raise VerificationError("已验公开原件与冻结身份不符") from error
    return result


class PairLedger(stable.Ledger):
    """共用单件格式和检查，仅替换选件次序与持久化位置。"""

    def __init__(self, origin):
        self.origin = origin
        self.release = origin.release
        self.work = origin.work.parent / stable.PAIR_ROOT
        self.path = self.work / "ledger.json"
        self.records = []
        self.receipts = {}
        self.pair = None
        self.ledger_sha = None
        self.intents, self.runs, self.logins = origin.intents.copy(), origin.runs.copy(), origin.logins.copy()
        prefix = self.release.identity | {"records": origin.records[:2]}
        require(origin.work.name == "ledger" and self.release.identity["scope"] == existing.SCOPE
                and 2 <= len(origin.records) and digest(stable.encoded(prefix)) == PREFIX_SHA
                and all(row.get("recordType") == "existingEvidence" for row in origin.records[2:4]),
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

    def current(self):
        return self.release.identity["scope"] == "offline-106-simulation" or self.ledger_sha == VERIFIED_PAIR_SHA

    def require_current(self):
        require(self.current(), "本对已经公开，须核实原独立账，禁止重开或降级写入")

    def linkable(self, sequence):
        if sequence not in stable.PAIR_POSITIONS or sequence - 5 >= len(self.records):
            return False
        row = self.records[sequence - 5]
        if row["status"] != "verified":
            return False
        # 已存在实物的归属不能替代原尝试受理，旧格式也没有保存外部补证的位置。
        result = self.receipts[row["binding"]["intent"]]
        return result["accepted"] is True and result["facts"]["success"] is True and result["proofSha256"] is None

    def link_plan(self, sequence):
        """重建单件关联底稿。历史引用只绑定它之前的原序列和独立的这一行。"""
        require(self.linkable(sequence), "独立件缺少已核受理或公开原件")
        row = self.records[sequence - 5]
        binding = row["binding"]
        prefix = self.release.identity | {"records": self.origin.records[:sequence - 1]}
        reference = dict(recordType="pairReference", ledgerId=stable.PAIR_ROOT, sequence=sequence,
                         entrySha256=digest(stable.encoded(row)), receiptSha256=row["receiptSha256"])
        return dict(action="link", sequence=sequence, fileName=binding["fileName"], intent=binding["intent"],
                    uploadSha256=binding["uploadSha256"], inventorySha256=stable.INDEX_SHA,
                    prefixSha256=digest(stable.encoded(prefix)), pairIdentitySha256=digest(stable.encoded(self.identity)),
                    reference=reference)

    @staticmethod
    def reference(plan):
        return plan["reference"] | {"planSha256": digest(stable.encoded(plan))}

    def validate_reference(self, sequence, row):
        same(row, self.reference(self.link_plan(sequence)), "独立引用与原位置、凭据或关联底稿不符")

    def link(self, args, plan):
        require(read(args.approval, args.approval_sha256) == stable.encoded(plan), "须另行核准本件关联底稿原文及摘要")
        self.unchanged()
        row = self.reference(plan)
        self.origin.records.append(row)
        self.origin.save()
        after = stable.Ledger(self.release, self.origin.work)
        same(after.records[-1], row, "原账关联回读不符")
        require(after.pair.ledger_sha == self.ledger_sha, "关联期间独立账已变")
        return after.pair.status()

    def progress(self):
        verified = [row["binding"]["sequence"] for row in self.records if row["status"] == "verified"]
        linked = [r["sequence"] for r in self.origin.records if r.get("recordType") == "pairReference"]
        n = len(self.origin.records) + 1
        return dict(pairVerified=verified, pairLinked=linked, pairLedgerSha256=self.ledger_sha,
                    nextLinkSequence=n if self.current() and self.linkable(n) else None)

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
            self.receipts[entry["binding"]["intent"]] = check_receipt(self, entry)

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
                accepted = self.receipts[binding["intent"]]["accepted"]
            rows.append({key: item[key] for key in ("sequence", "packageId", "version", "kind", "fileName", "sha256")}
                        | {key: binding.get(key) for key in ("intent", "runId", "loginRun")}
                        | {"status": row.get("status", "unrecorded"), "accepted": accepted})
        current = next((row for row in rows if row["status"] != "verified"), None)
        prefix = self.origin.verified_prefix()
        total = len(self.release.items)
        report = dict(verifiedPrefix=prefix, total=total, firstBlock=prefix + 1 if prefix < total else None,
                      ledgerSha256=self.origin.ledger_sha, **self.progress(), records=rows, actionsAllowed=False,
                      nextSequence=None, nextAction=None)
        if not self.current():
            report["diagnostic"] = "独立账缺失或摘要不符，仅供查看历史。请核对原独立账，禁止重开。"
        elif current:
            report.update(nextSequence=current["sequence"],
                          nextAction="plan" if current["status"] == "unrecorded" else "reconcile")
        return report


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", allow_abbrev=False).add_argument("--work", type=Path, required=True)
    stable.add_single_commands(commands, require_work=True)
    for name in ("plan-link", "link"):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument("--work", type=Path, required=True)
        command.add_argument("--sequence", type=int, choices=stable.PAIR_POSITIONS, required=True)
        if name == "link":
            command.add_argument("--approval", type=Path, required=True)
            command.add_argument("--approval-sha256", required=True)
    try:
        args = stable.parse_args(parser, argv)
        work = existing.directory(args.work.absolute())
        regular(work / "ledger.lock")
        writing = args.command in ("submit", "reconcile", "link")
        with existing.locked(work) if writing else nullcontext():
            origin = stable.Ledger(stable.Release(), work)
            pair = origin.pair or PairLedger(origin)
            if args.command != "status":
                pair.require_current()
            if args.command in ("submit", "reconcile"):
                return pair.submit(args) if args.command == "submit" else pair.reconcile(args)
            if args.command in ("plan-link", "link"):
                require(args.sequence == len(origin.records) + 1 and origin.complete_prefix(),
                        "只能逐件关联连续已验后的第一件，不可跳号或重复")
                report = pair.link_plan(args.sequence)
            elif args.command == "status":
                report = pair.status()
            else:
                report = pair.plan(stable.plan_fields(args), args.not_accepted_sha256)
            if args.command == "link":
                report = pair.link(args, report)
            else:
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
