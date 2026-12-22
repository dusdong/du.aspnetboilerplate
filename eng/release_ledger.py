"""离线审阅 Mit14 账本。只报告快照记录，不执行托管操作。"""

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

import next_major_hosted as hosted
import next_major_public as public
import r5_oidc as oidc
from verify import VerificationError, require


ADVICE = {
    "missing": "未登记，先查历史意向及服务状态。",
    "intent": "按原意向查派发、运行和收据，禁止重发。",
    "dispatch-rejected": "派发遭拒，先按原意向查证。",
    "pending": "受理或验收未决，先查原运行、收据与服务状态。",
    "conflict": "停止派发，保留原件并核查冲突。",
    "retryable": "未受理，须另行审批并重验全部门禁，禁止自动续发。",
    "verified": "账内已验，免重发。",
}
RESULT = {"status", "outcome", "runCompleted", "proofReferenceSha256"}
BASE = {"binding", "approvalSha256", "createdAt", "receipt", "retryOf"}
OPTIONAL = {"collection403", "dispatchRejection", "permitAttempted", "verifiedPublicReceipt"}


def _unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "JSON 存在重复键")
    return obj


def _timestamp(value):
    require(isinstance(value, str) and datetime.fromisoformat(value).tzinfo is not None, "时间格式错误")


def _draft(state, release):
    identity = {k: v for k, v in state.items() if k not in ("attempts", "draft")}
    require(identity == release.identity and type(identity["schemaVersion"]) is int, "批次身份不符")
    attempts = state["attempts"]
    require(isinstance(attempts, dict) and attempts.keys() <= release.items.keys(), "未知归档或意向格式错误")
    draft = state["draft"]
    require(isinstance(draft, dict) and set(draft) == {"draftId", "tagObject", "tagCommit", "assetIds"},
            "草稿身份缺失或多余")
    for key in ("tagCommit", "tagObject"):
        oidc.commit_sha(draft[key])
    assets = draft["assetIds"]
    require(isinstance(assets, dict) and assets.keys() == release.items.keys()
            and len(set(assets.values())) == len(assets), "草稿附件重复或不全")
    for value in [draft["draftId"], *assets.values()]:
        require(oidc.github_id(value) == value, "草稿或附件 ID 格式错误")
    return draft


def _approval(entry, fixed, previous):
    retry = entry["retryOf"]
    approval = hosted.approval_fields(fixed, retry, None)
    if previous is None:
        require(retry is None and "collection403" not in entry, "首次意向不得关联旧记录")
    else:
        require(retry == previous["binding"]["intent"] and "collection403" not in previous, "续作断链或例外已耗尽")
        if retry == hosted.COLLECTION_INTENT:
            # 唯一历史例外，核对账内已登记的摘要，不重开证据文件。
            original = fixed | {"intent": retry, "runId": "50986642216", "runAttempt": 1}
            evidence = {"receiptSha256": hosted.COLLECTION_RECEIPT, "evidenceSha256": hosted.COLLECTION_EVIDENCE}
            require(previous["retryOf"] is None and previous["binding"] == original
                    and previous["approvalSha256"] == hosted.COLLECTION_APPROVAL
                    and previous.get("permitAttempted") and previous.get("status") == "pending"
                    and previous["outcome"] == "uncertain" and entry.get("collection403") == evidence,
                    "集合主包单次续作不符")
            approval["collection403"] = {"runId": original["runId"], "maxAttempts": 1, **evidence}
        else:
            require(previous.get("status") == "retryable" and "collection403" not in entry, "上次意向不允许关联续作")
    # 原 plan 输出的字段顺序、缩进和行尾均参与摘要。
    raw = (json.dumps(approval, ensure_ascii=False, indent=2) + "\n").encode()
    require(entry["approvalSha256"] == sha256(raw).hexdigest(), "审批摘要与原计划不符")


def _status(entry, seen):
    binding = entry["binding"]
    run = "runId" in binding
    permit = "permitAttempted" in entry
    rejected = "dispatchRejection" in entry
    require(not permit or (entry["permitAttempted"] is True and run), "放行与运行矛盾")
    if rejected:
        rejection = entry["dispatchRejection"]
        require(not run and isinstance(rejection, dict) and set(rejection) == {"method", "endpoint", "httpStatus", "at"}
                and rejection["method"] == "POST" and rejection["endpoint"] == hosted.DISPATCH_PATH
                and type(rejection["httpStatus"]) is int and rejection["httpStatus"] in hosted.REJECTED_DISPATCH,
                "派发拒绝与意向不符")
        _timestamp(rejection["at"])

    if not RESULT.intersection(entry):
        require("verifiedPublicReceipt" not in entry, "未查账却登记公开核验")
        return "dispatch-rejected" if rejected else "intent"
    require(RESULT <= entry.keys() and (run or rejected) and entry["runCompleted"] is run, "查账字段或运行终态矛盾")
    status, outcome = entry["status"], entry["outcome"]
    proof = entry["proofReferenceSha256"]
    if proof is not None:
        require(run and public.HEX_SHA256.fullmatch(proof) and proof.lower() not in seen["proof"], "外部凭证重复或无效")
        seen["proof"].add(proof.lower())
    require(outcome in ("accepted", "not-accepted", "uncertain")
            and (not rejected or outcome == "not-accepted")
            and (outcome != "accepted" or permit or proof)
            and (outcome != "uncertain" or proof is None), "受理记录矛盾")
    require(status in ("pending", "conflict")
            or (status == "retryable" and outcome == "not-accepted")
            or (status == "verified" and outcome == "accepted" and "verifiedPublicReceipt" in entry),
            "查账状态与受理或公开核验矛盾")
    if "verifiedPublicReceipt" in entry:
        # 重新查账先保存 pending，可能暂时保留上次已验路径。
        path = Path(entry["verifiedPublicReceipt"])
        prefix = f"public-{binding['intent']}-"
        require(outcome == "accepted" and path.name == "receipt.json" and path.parent.name.startswith(prefix)
                and hosted.valid_intent(path.parent.name[len(prefix):]), "公开回执与意向不符")
    return status


def _attempt(release, draft, name, entry, previous, seen):
    require(isinstance(entry, dict) and BASE <= entry.keys() <= BASE | RESULT | OPTIONAL, "意向字段不符")
    _timestamp(entry["createdAt"])
    binding = entry["binding"]
    selected = {key: binding[key] for key in hosted.INPUTS.values() if key not in ("fileName", "intent")}
    fixed = release.fixed_fields(release.items[name], selected)
    require(all(binding[k] == draft[k] for k in ("tagCommit", "tagObject", "draftId"))
            and binding["assetId"] == draft["assetIds"][name], "意向与草稿不符")
    intent = binding["intent"]
    require(hosted.valid_intent(intent) and entry["receipt"] == f"receipt-{intent}.json", "原意向或收据名无效")
    expected = fixed | {"intent": intent, "runAttempt": 1}
    if "runId" in binding:
        expected["runId"] = oidc.github_id(binding["runId"])
    require(binding == expected and all(type(binding[k]) is int for k in ("schemaVersion", "runAttempt", "bytes")),
            "归档、生产身份或首跑编号不符")
    for key in ("intent", "runId"):
        if key in binding:
            require(binding[key] not in seen[key], "重复意向或运行")
            seen[key].add(binding[key])
    commit = seen["loginRun"].setdefault(binding["loginRun"], binding["workflowCommit"])
    require(commit == binding["workflowCommit"], "同一仅登录运行绑定了不同提交")
    _approval(entry, fixed, previous)
    return _status(entry, seen)


def inspect_ledger(path: Path, expected_sha256: str) -> dict:
    """只信任调用者独立登记的摘要和本地冻结清单。错误不回显原始输入。"""
    location = "账本"
    try:
        raw = path.read_bytes()
        require(isinstance(expected_sha256, str) and sha256(raw).hexdigest() == expected_sha256.lower(),
                "独立 SHA-256 不匹配")
        state = json.loads(raw, object_pairs_hook=_unique_keys)
        require(isinstance(state, dict), "根结构错误")
        release = hosted.Release(public.MIT14)
        draft = _draft(state, release)
        archives, latest = {}, Counter()
        seen = {"loginRun": {}, "intent": set(), "runId": set(), "proof": set()}
        for name in sorted(release.items):
            entries = state["attempts"].get(name, [])
            location = name
            require(isinstance(entries, list) and (entries or name not in state["attempts"]), "意向历史为空或损坏")
            history = []
            previous = None
            status = "missing"
            for index, entry in enumerate(entries, 1):
                location = f"{name} 第 {index} 次"
                status = _attempt(release, draft, name, entry, previous, seen)
                history.append({"attempt": index, "status": status, "outcome": entry.get("outcome"),
                                "hasRun": "runId" in entry["binding"], "permitAttempted": "permitAttempted" in entry,
                                "dispatchRejected": "dispatchRejection" in entry,
                                "retryOf": index - 1 if previous else None, "collection403": "collection403" in entry})
                previous = entry
            advice = ADVICE[status]
            if previous and "collection403" in previous and status != "verified":
                advice = "集合单次续作已用，停止派发，只查原意向。"
            elif status == "pending" and previous["outcome"] == "accepted":
                advice = "已受理，只续验，禁止重发。"
            archives[name] = {"latest": status, "history": history, "next": advice}
            latest[status] += 1
        location = "账本"
        require(seen["runId"].isdisjoint(seen["loginRun"]), "仅登录与派发运行重复")
        return {"blocked": latest["verified"] != len(archives), "expected": len(archives),
                "recorded": len(state["attempts"]), "attempts": len(seen["intent"]),
                "latest": dict(latest), "archives": archives,
                "scope": "仅核对本地账本，不证明当前远端状态、审批原件或公开验收，不授予写入权限。"}
    except VerificationError as error:
        raise ValueError(f"{location}：{error}") from None
    except (OSError, KeyError, TypeError, ValueError, RecursionError, OverflowError):
        raise ValueError(f"{location}：无法读取或字段格式错误") from None
