"""只读投影旧定稿账本。校验仍由原读者执行，不调用查账、申请或登记入口。"""

import os
from pathlib import Path
from zipfile import BadZipFile

import existing_106 as existing
import publish_106_stable as stable
from release_contract import API_VERSION, Blocked, InvalidInput
from release_mapping import SHA, digest, match, require, valid
from verify import VerificationError


def _snapshot(inputs, pins, root):
    paths = {"legacyLedger": root / "ledger.json"}
    revision = existing.revision_root(root)
    if os.path.lexists(revision):
        paths["revisionLedger"] = revision / "ledger.json"
    require(inputs.keys() == pins.keys() == paths.keys(), "history.snapshots")
    for role, path in paths.items():
        valid(isinstance(inputs[role], bytes), role)
        require(digest(inputs[role]) == match(pins[role], SHA, role)
                and existing.regular(path).read_bytes() == inputs[role], role)


def _payload(folder, package, receipt):
    """复核旧回执保存的下载字节、验签日志和冻结成员，绝不重跑在线验签。"""
    public = receipt["public"]
    main = public["main"]
    archive = existing.regular(folder / (public["packageId"] + "." + public["version"] + ".nupkg"))
    require(stable.sha256(archive) == main["downloadSha256"]
            and stable.public.check_members(archive, package["members"]) == main["signatureMemberSha256"]
            and stable.load(existing.regular(folder / "members.json"), main["memberListSha256"]) == package["members"]
            and main["signature"]["owners"] == [stable.oidc.OWNER]
            and main["repository"]["commit"] == package["baseCommit"]
            and main["repository"]["url"] == package["repository"], "history.main")
    existing.read(folder / "signature.log", main["signature"]["logSha256"])
    if "symbols" in public:
        symbols = public["symbols"]
        for asset in ("dll", "pdb"):
            item = package[asset]
            existing.read(folder / Path(item["path"]).name, item["sha256"])
            require(symbols[asset + "Sha256"] == item["sha256"], "history.symbols")
        require(symbols["sourceCommit"] == package["baseCommit"], "history.symbols.source")


def _attempt(book, row):
    binding = row["binding"]
    result = dict(recordType="attempt", intentId=binding["intent"], runId=binding.get("runId"),
                  status=row["status"], permitAttempted=row["permitAttempted"], accepted=None,
                  approvalSha256=row["approvalSha256"], directory=row["receipt"])
    if "observation" in row:
        folder = book.work / row["receipt"] / row["observation"]
        receipt = stable.load(existing.regular(folder / "result.json"), row["receiptSha256"])
        require(type(receipt["accepted"]) is bool and type(receipt["facts"]["success"]) is bool,
                "history.receipt")
        # 原查账允许从任意目录传补证，账本没有登记原件位置，不能据此补造证明。
        require(receipt["proofSha256"] is None, "history.confirmationOriginal")
        if row["status"] == "verified":
            _payload(folder, book.release.packages[binding["packageId"]], receipt)
        result.update(receiptSha256=row["receiptSha256"], observation=row["observation"],
                      accepted=receipt["accepted"], publicStatus=receipt["public"]["status"])
        if "existing" in receipt:
            result["existing"] = receipt["existing"]
    if "recovery" in row:
        link = row["recovery"]
        prior = _attempt(book, link["prior"])
        if link.get("source") == stable.RETRY_SOURCE:
            result["recovery"] = dict(prior=prior, source=link["source"], outcome="not-sent",
                                      diagnosisSha256=link["diagnosis"]["reportSha256"])
            return result
        proof = book.work.parent / ("recovery-" + prior["intentId"]) / "proof.json"
        original = stable.load(proof, link["proofSha256"])
        result["recovery"] = dict(prior=prior, proofSha256=link["proofSha256"],
                                  source=original["source"], outcome=original["outcome"])
    return result


def _scope(item):
    return dict(sequence=item["sequence"], packageId=item["packageId"], version=item["version"],
                kind="main" if item["kind"] == "nupkg" else "symbols", sha256=item["sha256"])


def _project(book, pins):
    items = list(book.release.items.values())
    records, attempts, revisions = [], [], []
    prefix = 0
    reason, action = "NO_RECORD", "inspect"
    for n, row in enumerate(book.records, 1):
        scope = _scope(items[n - 1])
        if "recordType" in row:
            record = scope | row
            if row["recordType"] == "revisionReference":
                record.update(originalSha256=scope["sha256"], sha256=existing.REVISION[n][1])
        else:
            record = scope | _attempt(book, row)
            attempts.append(record)
        records.append(record)
        if n != prefix + 1:
            continue
        if n in existing.KEYS and row.get("recordType") != "revisionReference":
            reason = "ORIGINAL_REVISION_FORBIDDEN"
        elif "recordType" in row or row["status"] == "verified":
            prefix = n
        else:
            reason = row["status"].upper()
            if reason == "PENDING" and record["accepted"]:
                reason, action = "PENDING_PUBLIC_INDEX", "verify"

    for n, sealed in enumerate(existing.revision_state(book.work), 13):
        ref = existing.reference(n, sealed)
        linked = n <= prefix
        revisions.append(dict(reference=ref, linked=linked, evidenceRef=sealed["evidenceRef"],
                              linkIndexSha256=existing.link_indexes(book, ref)))
        if not linked:
            reason = "SEALED_NOT_LINKED"
    pair = book.pair.progress() if book.pair else {}
    if prefix == len(records) and prefix + 1 in (3, 4):
        reason = "EXISTING_EVIDENCE_REQUIRED"
    elif book.pair and prefix + 1 in stable.PAIR_POSITIONS:
        reason = "PAIR_REFERENCE_REQUIRED" if pair["nextLinkSequence"] else "PAIR_VERIFICATION_REQUIRED"
    elif prefix == len(records) and prefix + 1 in existing.KEYS and reason == "NO_RECORD":
        reason = "REVISION_REFERENCE_REQUIRED"
    first = _scope(items[prefix]) | dict(reason=reason) if prefix < len(items) else None
    if first and first["sequence"] in existing.KEYS and reason != "ORIGINAL_REVISION_FORBIDDEN":
        first.update(originalSha256=first["sha256"], sha256=existing.REVISION[first["sequence"]][1])
    simulated = book.release.identity["scope"] != "stable-106-publishing"
    return dict(schemaVersion=API_VERSION, bindings=dict(pins), source=book.release.identity["scope"],
                manifestSha256=stable.MANIFEST_SHA, inventorySha256=stable.INDEX_SHA,
                records=records, attempts=attempts, revisions=revisions, total=len(items),
                verifiedPrefix=None if simulated else prefix, simulatedPrefix=prefix if simulated else None,
                blocked=bool(first), firstBlock=first, blockers=[reason] if first else [],
                nextAction=action if first else None, actionsAllowed=False, writeOperations=False,
                externalReads=False, externalWrites=False, **pair)


def status(inputs, pins, *, roots):
    """仅接受明确登记的历史原字节。独立账本存在时必须同时给出其快照。"""
    valid(isinstance(inputs, dict) and isinstance(pins, dict)
          and inputs.keys() <= {"legacyLedger", "revisionLedger"}
          and isinstance(roots, dict) and roots.keys() == {"ledger"}, "history")
    root = roots["ledger"]
    valid(isinstance(root, Path) and root.is_absolute(), "history.root")
    try:
        existing.directory(root)
        _snapshot(inputs, pins, root)
        book = stable.Ledger(stable.Release(), root)
        require(book.ledger_sha == pins["legacyLedger"], "history.ledger")
        report = _project(book, pins)
        if book.pair:
            book.pair.unchanged()
        _snapshot(inputs, pins, root)
        return report
    except InvalidInput:
        raise
    except (VerificationError, OSError, KeyError, IndexError, ValueError, AttributeError, TypeError, BadZipFile) as error:
        raise Blocked("历史账本、尝试原件、既存凭据或修订引用未通过原读者复核") from error
