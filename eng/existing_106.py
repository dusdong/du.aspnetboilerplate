"""原 10.6 账本的既存凭据和独立修订引用。此模块没有发送器。"""

from contextlib import contextmanager, nullcontext
import fcntl
import os
import re
from pathlib import Path
import select
import sys
from time import monotonic
from uuid import uuid4

import existing_106_public as public
import signalr_delivery as signalr
import otel_delivery as otel
from existing_106_proof import (Originals, digest, exact, json_bytes, now, read, ref, regular, same,
                                sync_dir, utc, verify_proof, verify_recheck, write)
from publish_106_stable import INDEX_SHA, MANIFEST_SHA, PAIR_ROOT, Ledger, encoded, load, write_durable_json
import release_readiness as readiness
from verify import VerificationError, require, sha256


SCOPE = "stable-106-publishing"
BATCH = "106-open-telemetry-revision-20261224"
LEDGER = BATCH + "-ledger"
KEYS = {13: "otel-main", 14: "otel-symbols"}
REVISION = {
    13: (32876, "ea04461f571cf9ff0f8acbd24af004a6066e7768fad803ed2598a580dcc7497c"),
    14: (27284, "1ac8f58c4abf172bc4f5c00fc474446b20c8633839fdbd0e49039c2f972a6ce5"),
}
ACTIONS = ("register", "seal", "link")
COMMANDS = ("observe-existing", "plan-existing", "record-existing")


def add_commands(commands):
    for name in COMMANDS:
        cmd = commands.add_parser(name, allow_abbrev=False)
        for arg in ("work", "bundle", "versions", "revision"):
            cmd.add_argument("--" + arg, type=Path, required=True)
        cmd.add_argument("--action", choices=ACTIONS, required=True)
        cmd.add_argument("--sequence", type=int, required=True)
        if name == "observe-existing":
            cmd.add_argument("--output", type=Path, required=True)
            cmd.add_argument("--delivery", type=Path, help="登记 3、4 或封存、关联修订主包 13 时显式选择版本 2")
            cmd.add_argument("--initialization", type=Path, help="仅版本 2 封存 13 时提供独立初始化授权原件")
        else:
            cmd.add_argument("--proof", type=Path, required=True)
            cmd.add_argument("--proof-sha256", required=True)
        if name == "record-existing":
            cmd.add_argument("--approval", type=Path, required=True)
            cmd.add_argument("--approval-sha256", required=True)
            cmd.add_argument("--recheck", type=Path, required=True)


def directory(path):
    require(path.absolute() == path.resolve(strict=True) and path.is_dir(), "账本或原件目录不允许链接")
    return path


@contextmanager
def locked(path):
    directory(path)
    require(path.name != PAIR_ROOT, "请指定原账本，独立记录只使用原锁")
    lock = path / "ledger.lock"
    require(not lock.is_symlink(), "账本锁不能经链接替换")
    if lock.exists():
        regular(lock)
    with lock.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def revision_root(work):
    return work.parent / LEDGER


def revision_state(work):
    root = revision_root(work)
    if not root.exists() and not root.is_symlink():
        return []
    directory(root)
    state = load(regular(root / "ledger.json"))
    entries = state["entries"]
    require(type(entries) is list and 1 <= len(entries) <= 2, "修订账本空缺或超限")
    same(state, {"batchId": BATCH, "ledgerId": LEDGER, "entries": entries}, "修订账本身份不符")
    return entries


def fixed_binding(book, sequence, action, sealed=None):
    require(type(sequence) is int and 2 <= sequence <= 52 and action in
            (("seal", "link") if sequence in KEYS else ("register",)), "位置与登记操作不符")
    release = book.release
    item = list(release.items.values())[sequence - 1]
    package = release.packages[item["id"]]
    prior = book.records[:sequence - 1]
    prefix = release.identity | {"records": prior}
    first = prior[0]["binding"]
    size, sha = REVISION.get(sequence, (item["bytes"], item["sha256"]))
    subject = {"sequence": sequence, "packageId": item["id"], "version": item["version"], "kind": item["kind"],
               "fileName": item["fileName"], "bytes": size, "sha256": sha,
               "manifestSha256": readiness.REVISION_SHA if sequence in KEYS else MANIFEST_SHA}
    binding = {"action": action, "subject": subject, "prefixSha256": digest(encoded(prefix)),
               "inventorySha256": INDEX_SHA, "versionsSha256": readiness.stable.VERSIONS_SHA,
               "repository": package["repository"], "productionCommit": package["baseCommit"],
               "prerequisites": item["dependencies"], "original": item,
               "draft": {key: first[key] for key in ("draftId", "tagObject", "tagCommit", "assetsSha256")}}
    if sequence in KEYS:
        binding.update(batchId=BATCH, ledgerId=LEDGER, entryKey=KEYS[sequence], sourceSequenceReference=sequence,
                       parentManifestSha256=MANIFEST_SHA, lockSha256=readiness.LOCK_SHA,
                       revisionPair={KEYS[n]: list(value) for n, value in REVISION.items()})
        if sequence == 14:
            require(prior[-1].get("recordType") == "revisionReference", "14 缺修订主包引用")
            binding["mainReference"] = prior[-1]
        if action == "link":
            binding["sealed"] = sealed
    return binding


def reference(sequence, entry):
    return {"recordType": "revisionReference", "sequence": sequence, "batchId": BATCH,
            "ledgerId": LEDGER, "entryKey": KEYS[sequence], "bindingSha256": entry["bindingSha256"],
            "evidenceSha256": entry["evidenceSha256"]}


def link_path(work, row, previous=None):
    suffix = "-" + previous if previous else ""
    return work.parent / ("link-" + digest(encoded(row)) + suffix + ".json")


def link_indexes(book, row):
    """原引用未落盘时允许另批续联。原索引不动，后继索引名由前一份原字节确定。"""
    first = link_path(book.work, row)
    remaining = set(first.parent.glob(first.stem + "-*.json"))
    current = first
    previous = None
    used = set()
    while current.exists() or current.is_symlink():
        raw = regular(current).read_bytes()
        pointer = json_bytes(raw)
        exact(pointer, "evidenceRef evidenceSha256" + (" previousSha256" if previous else ""))
        require(pointer.get("previousSha256") == previous and pointer["evidenceRef"] not in used,
                "关联索引断链或凭据目录重复")
        used.add(pointer["evidenceRef"])
        root = folder(book.work.parent, pointer["evidenceRef"])
        check_evidence(book, root, pointer["evidenceSha256"],
                       fixed_binding(book, row["sequence"], "link", row), previous)
        previous = digest(raw)
        current = link_path(book.work, row, previous)
        remaining.discard(current)
    require(not remaining, "关联索引分叉或缺失，停止并保留原件")
    return previous


def folder(parent, name):
    require(re.fullmatch("continuation-[a-f0-9]{32}", name), "凭据目录名不符")
    return directory(parent / name)


def observation(book, root, raw, binding, snapshots, destination=None):
    data = json_bytes(raw)
    exact(data, "binding startedAt finishedAt draft files")
    same(data["binding"], binding, "在线证据非本次件或前缀")
    public.validate_draft(book, binding["subject"]["sequence"] - 1, data["draft"], snapshots.get("pairRefs", []))
    require(utc(data["startedAt"]) <= utc(data["finishedAt"]) and type(data["files"]) is list and data["files"],
            "取证时间或原件索引不符")
    store = Originals(root, destination)
    for original in data["files"]:
        store.get(original)
    return data, public.verify_downloads(destination or root, binding, data)


def prepare(book, binding, raw, root, snapshots, at, destination=None):
    proof = json_bytes(raw)
    store = Originals(root, destination)
    delivery = proof.get("schemaVersion") == 2
    require(delivery or "official" in proof and "channels" in proof, "缺官方归属原件或全部通道在途核查")
    first = proof["first"]
    require(first["reference"] == "first/observation.json", "首轮应使用独立 first 目录")
    first_raw = store.get(first)
    data, summary = observation(book, directory(root / "first"), first_raw, binding, snapshots,
                                destination / "first" if destination else None)
    plan = {"binding": binding, "operator": proof["operator"], "window": proof["window"],
            "proofSha256": digest(raw), "observedAt": data["finishedAt"], "firstSha256": digest(first_raw),
            "draftSha256": digest(encoded(data["draft"])), "verified": summary, "snapshots": snapshots}
    if delivery:
        if binding["subject"]["sequence"] == 13:
            plan["delivery"] = otel.verify_proof(book, proof, store, binding, data, summary, at, snapshots)
        else:
            plan["delivery"] = signalr.verify_proof(book, proof, store, binding, data, summary, at)
        return plan, proof, None
    return plan, proof, verify_proof(proof, store, binding, data, at)


def check_second(book, path, raw, plan):
    data, verified = observation(book, path, raw, plan["binding"], plan["snapshots"])
    require(digest(encoded(data["draft"])) == plan["draftSha256"], "原草稿或附件漂移")
    same(verified, plan["verified"], "两次独立取件、验签或符号不一致")
    return data


def check_evidence(book, root, expected, binding, previous=None):
    """按封存时间核历史时效。当前授权永不从历史窗口继承。"""
    evidence = json_bytes(read(root / "evidence.json", expected))
    exact(evidence, "type bindingSha256 planSha256 proofSha256 secondSha256 recheckSha256 checkedAt")
    require(evidence["type"] == "existingEvidence" and
            read(root / "binding.json", evidence["bindingSha256"]) == encoded(binding), "封存凭据绑定不符")
    plan_raw = read(root / "plan.json", evidence["planSha256"])
    snapshots = json_bytes(plan_raw)["snapshots"]
    exact(snapshots, "ledgerSha256 revisionSha256 rootSha256" + (" previousLinkSha256" if previous else "")
          + (" pairRefs" if "pairRefs" in snapshots else ""))
    require(snapshots.get("previousLinkSha256") == previous, "底稿未绑定前次关联索引")
    require(all(re.fullmatch("[0-9a-f]{64}", value) for value in (snapshots["ledgerSha256"], snapshots["rootSha256"])),
            "审批快照摘要格式不符")
    revision = snapshots["revisionSha256"]
    if binding["subject"]["sequence"] > 13 or binding["action"] == "link":
        require(re.fullmatch("[0-9a-f]{64}", revision), "缺修订账本核准快照")
    else:
        require(revision is None, "不应存在修订账本快照")
    checked = utc(evidence["checkedAt"])
    require(checked <= now(), "凭据时间晚于当前时间")
    first = directory(root / "input")
    plan, proof, requests = prepare(book, binding, read(first / "proof.json", evidence["proofSha256"]),
                                    first, snapshots, checked)
    require(encoded(plan) == plan_raw, "底稿与原始证明不符")
    second = directory(root / "second")
    data = check_second(book, second, read(second / "observation.json", evidence["secondSha256"]), plan)
    final = directory(root / "final")
    recheck(Originals(final), read(final / "recheck.json", evidence["recheckSha256"]),
            evidence["planSha256"], evidence["secondSha256"], data, proof, requests, checked)
    return evidence


def check_seal(book, sequence, entry):
    exact(entry, "entryKey bindingSha256 evidenceSha256 evidenceRef")
    require(sequence in KEYS and entry["entryKey"] == KEYS[sequence], "修订账本键或顺序不符")
    root = folder(revision_root(book.work), entry["evidenceRef"])
    evidence = check_evidence(book, root, entry["evidenceSha256"], fixed_binding(book, sequence, "seal"))
    require(evidence["bindingSha256"] == entry["bindingSha256"], "修订绑定摘要不符")
    return reference(sequence, entry)


def validate_entry(book, sequence, row):
    require(sequence > 1 and type(row["sequence"]) is int and row["sequence"] == sequence,
            "首件须为真实尝试，后续凭据按原位逐件核验")
    if row["recordType"] == "existingEvidence":
        exact(row, "recordType sequence planSha256 evidenceSha256 evidenceRef")
        root = folder(book.work.parent, row["evidenceRef"])
        evidence = check_evidence(book, root, row["evidenceSha256"], fixed_binding(book, sequence, "register"))
        require(row["planSha256"] == evidence["planSha256"], "既存凭据底稿摘要不符")
    else:
        require(row["recordType"] == "revisionReference" and sequence in KEYS, "未知记录类型或修订引用错位")
        entries = revision_state(book.work)
        require(len(entries) >= sequence - 12, "缺修订封存")
        sealed = check_seal(book, sequence, entries[sequence - 13])
        same(row, sealed, "修订引用与封存对象不符")
        last = link_indexes(book, row)
        require(last, "缺关联核准索引")


def check_revisions(book):
    if book.initializing:
        require(len(book.records) == 12 and book.complete_prefix()
                and not (revision_root(book.work) / "ledger.json").exists(), "修订首键初始化冲突")
        return
    entries = revision_state(book.work)
    if entries:
        linked = sum(row.get("recordType") == "revisionReference" for row in book.records)
        require(12 <= len(book.records) and (len(entries) == linked or
                len(entries) == linked + 1 and len(book.records) == linked + 12 and book.complete_prefix()),
                "原意向与独立修订冲突或缺原前缀")
        if len(entries) > linked:
            check_seal(book, 13 + linked, entries[-1])


def snapshots(book, binding):
    current = read(book.path, book.ledger_sha)
    root = revision_root(book.work)
    result = {"rootSha256": digest(os.fsencode(book.work)), "ledgerSha256": digest(current),
              "revisionSha256": sha256(regular(root / "ledger.json"))
              if root.exists() and not book.initializing else None}
    if book.pair:
        result["pairRefs"] = book.pair.verified_refs()
    if binding["action"] == "link":
        previous = link_indexes(book, binding["sealed"])
        if previous:
            result["previousLinkSha256"] = previous
    return result


def choose(book, args):
    n = args.sequence
    book.require_standard(n)
    if args.action == "link" and n in KEYS and len(book.records) >= n:
        require(book.records[n - 1].get("recordType") != "revisionReference", "同一修订引用已复核存在，不重复登记")
    require(book.records and book.complete_prefix() and n == len(book.records) + 1, "仅可处理连续已验后的第一件")
    sealed = None
    if n in KEYS:
        entries = [] if book.initializing else revision_state(book.work)
        require(len(entries) == n - (12 if args.action == "link" else 13), "修订键已封存或尚未封存")
        if args.action == "link":
            sealed = check_seal(book, n, entries[-1])
    return fixed_binding(book, n, args.action, sealed)


def check_materials(args):
    result = readiness.audit_materials(directory(args.bundle), directory(args.revision), regular(args.versions))
    require(result["materialsVerified"] and len(result["controlledEdges"]) == 40 and
            result["revisionUnchangedCount"] == 51, "母本、修订、生产来源、依赖或其他 51 件不符")


def plan_for(book, args, destination=None):
    binding = choose(book, args)
    proof = read(args.proof, args.proof_sha256)
    return prepare(book, binding, proof, args.proof.parent, snapshots(book, binding), now(), destination)


def ask_recheck(second_sha, expires):
    print("第二轮摘要 " + second_sha + "。请重核官方和全部通道，输入末次核查文件的独立核准摘要", flush=True)
    until = utc(expires)
    deadline = monotonic() + (until - now()).total_seconds()
    fd = sys.stdin.fileno()
    blocking = os.get_blocking(fd)
    line = bytearray()
    try:
        # 可读只代表有字节到达。不能在持锁时继续阻塞等下一字节或换行。
        os.set_blocking(fd, False)
        while b"\n" not in line:
            seconds = min(deadline - monotonic(), (until - now()).total_seconds())
            require(seconds > 0 and select.select([fd], [], [], seconds)[0], "末次核查输入超时")
            try:
                piece = os.read(fd, 66 - len(line))
            except BlockingIOError:
                continue
            require(piece, "末次核查输入未完成")
            line.extend(piece)
            require(b"\n" in line or len(line) <= 64 or len(line) == 65 and line.endswith(b"\r"),
                    "末次核查输入过长")
        require(now() < until and monotonic() < deadline and re.fullmatch(rb"[0-9a-f]{64}\r?\n", line),
                "末次核查摘要格式不符或超时")
        return line[:64].decode("ascii")
    except KeyboardInterrupt:
        raise VerificationError("已取消末次核查") from None
    finally:
        os.set_blocking(fd, blocking)


def recheck(store, raw, plan_sha, second_sha, data, proof, requests, at):
    if proof["schemaVersion"] == 2:
        require(utc(data["finishedAt"]) <= at, "第二轮尚未结束")
        signalr.confirm(raw, plan_sha, utc(data["startedAt"]), proof, at)
    else:
        verify_recheck(store, raw, plan_sha, second_sha, data, proof, requests, at)


def persist_observation(book, args, root, plan, proof, requests):
    binding = plan["binding"]
    raw = read(args.approval, args.approval_sha256)
    require(raw == encoded(plan), "核准底稿原字节不符")
    write(root / "binding.json", encoded(binding))
    write(root / "plan.json", raw)
    write(root / "input" / "proof.json", read(args.proof, args.proof_sha256))
    second = root / "second"
    second_raw = public.capture(book, args, binding, second)
    data = check_second(book, second, second_raw, plan)
    recheck_sha = (args.confirmation_sha if proof["schemaVersion"] == 2 else
                   ask_recheck(digest(second_raw), plan["window"]["expiresAt"]))
    final = root / "final"
    final.mkdir()
    check = read(args.recheck, recheck_sha)
    recheck(Originals(args.recheck.parent, final), check, args.approval_sha256,
            digest(second_raw), data, proof, requests, now())
    write(final / "recheck.json", check)
    evidence = {"type": "existingEvidence", "bindingSha256": digest(encoded(binding)),
                "planSha256": args.approval_sha256, "proofSha256": args.proof_sha256,
                "secondSha256": digest(second_raw), "recheckSha256": recheck_sha, "checkedAt": now().isoformat()}
    # 第二轮文件由取证工具创建，逐项补齐刷盘。其他原件均经 write 持久化。
    for file in data["files"]:
        path = regular(second / file["reference"])
        with path.open("rb") as stream:
            os.fsync(stream.fileno())
        sync_dir(path.parent)
    sync_dir(second)
    return write(root / "evidence.json", encoded(evidence))


def append(book, binding, root, evidence_sha, plan_sha, previous):
    n = binding["subject"]["sequence"]
    pointer = {"evidenceSha256": evidence_sha, "evidenceRef": root.name}
    if binding["action"] == "seal":
        path = root.parent / "ledger.json"
        entries = revision_state(book.work) if n == 14 else []
        require(n == 14 or not path.exists() and not path.is_symlink(), "修订首键已有记录")
        entries.append(pointer | {"entryKey": KEYS[n], "bindingSha256": digest(encoded(binding))})
        write_durable_json(path, {"batchId": BATCH, "ledgerId": LEDGER, "entries": entries})
        return
    if binding["action"] == "link":
        row = binding["sealed"]
        path = link_path(book.work, row, previous)
        if previous:
            pointer["previousSha256"] = previous
        write(path, encoded(pointer))
    else:
        row = pointer | {"recordType": "existingEvidence", "sequence": n, "planSha256": plan_sha}
    book.records.append(row)
    book.save()


def commit(book, args, parent):
    root = parent / ("continuation-" + uuid4().hex)
    root.mkdir(mode=0o700)
    sync_dir(parent)
    plan, proof, requests = plan_for(book, args, root / "input")
    binding = plan["binding"]
    evidence_sha = persist_observation(book, args, root, plan, proof, requests)
    check_materials(args)
    require(digest(encoded(public.draft(book))) == plan["draftSha256"], "提交前标签、草稿或标记漂移")
    # 远端读取可阻塞。完成后再验本地前缀、证明和原件，避免在等待期间失效。
    current = Ledger(book.release, book.work, initializing=book.initializing)
    same(plan_for(current, args)[0], plan, "提交前账本或证明漂移")
    require(read(args.approval, args.approval_sha256) == encoded(plan), "提交前底稿已变")
    previous = plan["snapshots"].get("previousLinkSha256")
    evidence = check_evidence(current, root, evidence_sha, binding, previous)
    recheck(Originals(args.recheck.parent), read(args.recheck, evidence["recheckSha256"]),
            args.approval_sha256, evidence["secondSha256"], load(root / "second/observation.json"),
            proof, requests, now())
    same(snapshots(current, binding), plan["snapshots"], "提交前账本漂移")
    require(utc(evidence["checkedAt"]) <= now() < utc(plan["window"]["expiresAt"]), "独占窗口失效")
    append(current, binding, root, evidence_sha, args.approval_sha256, previous)
    after = Ledger(book.release, book.work)
    if args.action == "seal":
        require(revision_state(book.work)[-1]["evidenceSha256"] == evidence_sha, "修订封存回读失败")
    else:
        same(after.records[-1], current.records[-1], "登记回读不符")


def execute(release, args):
    args.work = directory(args.work.absolute())
    require(release.identity["scope"] == SCOPE, "禁止演练身份进入既存登记")
    book = Ledger(release, args.work)
    binding = choose(book, args)
    if args.command == "observe-existing":
        parent = directory(args.output.absolute().parent)
        forbidden = [args.work, revision_root(args.work), args.work.parent / PAIR_ROOT,
                     args.bundle.absolute(), args.revision.absolute()]
        require(not any(parent.is_relative_to(p) for p in forbidden), "首轮输出须独立于账本和材料")
        revision = args.sequence == 13 and args.action in ("seal", "link")
        require(bool(args.initialization) == bool(args.delivery and revision and args.action == "seal"),
                "仅版本 2 封存 13 须另给独立初始化授权")
        if args.delivery:
            require((revision or args.action == "register" and args.sequence in (3, 4))
                    and args.output.name == "first" and not (parent / "proof.json").exists(),
                    "交付证明仅限 3、4 登记或修订主包 13 封存、关联")
            directory(args.delivery)
            if revision:
                require(not any(parent.iterdir()), "须为修订主包本次操作提供独立空目录")
                delivery = otel.check_delivery(book, binding, args)
        check_materials(args)
        raw = public.capture(book, args, binding, args.output)
        print("首轮摘要", digest(raw))
        if args.delivery:
            if revision:
                proof_sha = otel.proof_for(book, binding, args, raw, snapshots(book, binding), delivery)
            else:
                proof_sha = signalr.proof_for(book, binding, args.delivery, args.output, raw)
            print("交付证明摘要", proof_sha)
    else:
        plan, proof, _ = plan_for(book, args)
        check_materials(args)
        if args.command == "plan-existing":
            print(encoded(plan).decode(), end="")
            return 0
        require(args.command == "record-existing" and read(args.approval, args.approval_sha256) == encoded(plan),
                "未独立核准本次单件底稿")
        if proof["schemaVersion"] == 2:
            check = regular(args.recheck).read_bytes()
            at = now()
            signalr.confirm(check, args.approval_sha256, at, proof, at)
            args.confirmation_sha = digest(check)
        with locked(args.work):
            parent = revision_root(args.work)
            if args.action == "seal" and args.sequence == 13:
                parent.mkdir(mode=0o700)
                sync_dir(parent.parent)
            with locked(parent) if args.sequence >= 13 else nullcontext():
                book = Ledger(release, args.work, initializing=args.action == "seal" and args.sequence == 13)
                commit(book, args, parent if args.action == "seal" else args.work.parent)
        print(f"位置 {args.sequence} 完成 {args.action}，仅可另行核实后续操作，未派发或放行")
    return 0
