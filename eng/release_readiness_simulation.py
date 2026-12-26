"""纯输入演练。只解释假设的连续前缀和观察事实，不读取、生成或更新正式回执。"""

from dataclasses import asdict, dataclass
from datetime import datetime
import re


@dataclass(frozen=True)
class Observation:
    """每个假设仅对应一个精确包键，主包 Registration 不替代符号 GET。"""

    registration: int | None = None
    listed: bool | None = None
    download: int | None = None
    payload: str = "unknown"  # unknown / matched / conflict
    response: int | None = None
    attempt: str = "unknown"  # none / unknown / completed / interrupted / timeout / not-accepted / not-sent
    recovery: bool = False
    cli_exit_code: int | None = None  # 缺失、非零或进程中断均不能证实受理


def identity(item):
    """只比较离线样例的身份。元组不能用作正式回执。"""
    return tuple(item[k] for k in ("packageId", "version", "kind", "sequence", "manifestSha256", "sha256"))


def classify(kind, facts):
    """分别报告请求受理和当前占用。明确拒绝指完整尝试已有独立证明，单个 HTTP 400 不算。"""
    if kind not in ("main", "symbols") or facts.payload not in ("unknown", "matched", "conflict"):
        raise ValueError("未知归档种类或内容状态")
    if facts.attempt not in ("none", "unknown", "completed", "interrupted", "timeout", "not-accepted", "not-sent"):
        raise ValueError("未知尝试状态")
    target_success = type(facts.response) is int and facts.response in ((201, 202) if kind == "main" else (201,))
    completed = type(facts.cli_exit_code) is int and facts.cli_exit_code == 0 and facts.attempt == "completed"
    accepted = completed and target_success
    occupied = (facts.response == 409 or facts.download == 200 or facts.payload != "unknown"
                or (kind == "main" and (facts.registration == 200 or facts.listed is True)))
    denied = facts.attempt in ("not-accepted", "not-sent")
    if facts.payload == "conflict" or (denied and (target_success or occupied)):
        state = "CONFLICT"
    elif occupied:
        state = "VERIFY_ONLY"
    elif accepted:
        state = "PENDING_PUBLIC_INDEX"
    elif facts.recovery:
        state = "INSPECT_HISTORY"
    elif denied:
        state = "RECOVERY_REQUIRED"
    elif (facts.attempt == "none" and facts.cli_exit_code is None and facts.response is None
          and facts.download == 404 and (kind == "symbols" or facts.registration == 404)):
        state = "LOCAL_PREFLIGHT_ONLY"
    else:
        state = "UNKNOWN"
    return dict(state=state, occupied=occupied, targetResponseMatched=target_success,
                acceptedResponse=accepted, facts=asdict(facts))


def simulate(items, *, prefix=(), observations=None):
    """以核验后的 items 为基准，prefix 仅模拟已验身份。公开观察不增加前缀长度。"""
    rows = [row for row in items if row["sourceRole"] != "reuse"]
    keys = [identity(row)[:3] for row in rows]
    observations = {} if observations is None else observations
    if len(set(keys)) != len(keys) or observations.keys() - set(keys):
        raise ValueError("重复包键或观察对象不在范围内")
    results = []
    first_block = None
    verified = 0
    for position, (row, key) in enumerate(zip(rows, keys), 1):
        facts = observations.get(key, Observation())
        result = classify(key[2], facts)
        if row["sourceRole"] == "revision":
            barrier = "REVISION_NOT_IN_ORIGINAL_INDEX"
        elif row["sequence"] != position:
            barrier = "SEQUENCE_MISMATCH"
        elif first_block is not None:
            barrier = "PREDECESSOR_UNVERIFIED"
        elif position <= len(prefix):
            if prefix[position - 1] != identity(row):
                barrier = "PREFIX_MISMATCH"
            elif (result["state"] in ("CONFLICT", "PENDING_PUBLIC_INDEX", "INSPECT_HISTORY")
                  or ((facts.response is not None or facts.cli_exit_code is not None) and not result["acceptedResponse"])
                  or facts.attempt in ("interrupted", "timeout", "not-accepted", "not-sent")
                  or facts.download not in (None, 200) or facts.response == 409
                  or (key[2] == "main" and (facts.registration not in (None, 200) or facts.listed is False))):
                barrier = "CONTRADICTORY_HISTORY"
            else:
                verified += 1
                barrier = None
        else:
            barrier = result["state"]
        if first_block is None and barrier is not None:
            first_block = dict(position=position, reason=barrier)
        results.append(dict(packageId=key[0], version=key[1], kind=key[2], barrier=barrier, **result))
    if len(prefix) > len(rows):
        raise ValueError("连续前缀超出范围")
    return dict(scope="offline-simulation", writeOperations=False, actionsAllowed=False,
                verifiedPrefix=verified, firstBlock=first_block, items=results)


@dataclass(frozen=True)
class DailyStep:
    """仅用于离线假设。测试事实不代表真实验收，不记录凭据或正式授权。"""

    item: tuple
    state: str
    at: datetime
    evidence_sha256: str
    checks: frozenset[str] = frozenset()
    observation: Observation = Observation()
    main: tuple | None = None


DAILY = {
    "PLANNED": set(),
    "PREFLIGHTED": {"source", "size", "sha256", "closure", "pdb", "source-link", "target-free", "no-pending"},
    "AUTHORIZED": {"single-item-approval", "scoped-short-lived-credential"},
    "UPLOADING": {"pinned-sdk", "official-cli", "exact-target"},
    "ACCEPTED": set(),
    "PUBLIC_VERIFIED": {"content"},
    "CONSUMER_VERIFIED": {"empty-cache", "public-source", "restore", "build", "process", "loaded", "behavior"},
    "CLOSED": {"credential-revoked", "closure-evidence"},
}


def _check_step(step, mains):
    kind = step.item[2]
    facts = step.observation
    required = DAILY[step.state]
    if facts.recovery:
        return "RECOVERY_OUT_OF_SCOPE"
    if step.state == "PREFLIGHTED":
        if classify(kind, facts)["state"] != "LOCAL_PREFLIGHT_ONLY":
            return "TARGET_UNRESOLVED"
    elif step.state == "ACCEPTED":
        result = classify(kind, facts)
        if not result["acceptedResponse"] or result["state"] == "CONFLICT":
            return result["state"]
    elif step.state == "PUBLIC_VERIFIED":
        if facts.payload == "conflict":
            return "CONFLICT"
        if facts.download != 200 or facts.payload != "matched":
            return "PENDING_PUBLIC_INDEX"
        if kind == "main":
            if facts.registration != 200 or facts.listed is not True:
                return "PENDING_PUBLIC_INDEX"
            required = required | {"repository-signature", "owner", "timestamp", "revocation-check"}
        else:
            if step.main is None or step.main != mains.get(step.item[:2]):
                return "MAIN_IDENTITY_MISMATCH"
            required = required | {"pdb", "source-link", "public-dll"}
    missing = required - step.checks
    return "MISSING_" + sorted(missing)[0] if missing else None


def replay_daily(items, steps, *, prefix=()):
    """按给定顺序回放模拟事件。遇到第一处缺证或跳步即停止，不产生任何后续动作。"""
    rows = [row for row in items if row["sourceRole"] != "reuse"]
    base = simulate(rows, prefix=prefix)
    result = dict(scope=base["scope"], actionsAllowed=False, writeOperations=False, history=[], firstBlock=None)
    if base["verifiedPrefix"] != len(prefix):
        return result | {"firstBlock": base["firstBlock"]}
    mains = {key[:2]: key for key in prefix if key[2] == "main"}
    events = iter(steps)
    last_time = None
    for position, row in enumerate(rows[len(prefix):], len(prefix) + 1):
        key = identity(row)
        if row["sourceRole"] != "final" or row["sequence"] != position:
            return result | {"firstBlock": dict(position=position, reason="SEQUENCE_OR_REVISION")}
        for state in DAILY:
            step = next(events, None)
            if step is None:
                error = "MISSING_STEP"
            elif step.item != key or step.state != state:
                error = "IDENTITY_OR_ORDER"
            elif step.at.utcoffset() is None or (last_time is not None and step.at < last_time):
                error = "INVALID_TIME"
            elif not re.fullmatch("[a-f0-9]{64}", step.evidence_sha256):
                error = "INVALID_EVIDENCE"
            else:
                error = _check_step(step, mains)
            if error:
                return result | {"firstBlock": dict(position=position, state=state, reason=error)}
            last_time = step.at
            result["history"].append(dict(identity=key, state=state, at=step.at.isoformat(), evidence=step.evidence_sha256))
        if key[2] == "main":
            mains[key[:2]] = key
    if next(events, None) is not None:
        result["firstBlock"] = dict(position=len(rows) + 1, reason="EXTRA_STEP")
    return result
