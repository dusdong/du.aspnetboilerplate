"""普通范围的冻结选择及首个就绪件。控制端和托管作业共用，无外部读写。"""

from hashlib import sha256

from release_contract import Blocked, encode

MODE = "batch-v1"
RETRY = {"not-started", "rejected"}
METRICS = ("dispatches", "permits", "exchanges", "uploadAttempts", "targetRequests")


def require(condition, message):
    if not condition:
        raise Blocked(message)


def missing(item, available):
    """available 只包含已核签后身份的主包，键为小写 ID，值为精确版本。"""
    dependencies = item["prerequisites"]
    if item["kind"] == "symbols":
        require(dependencies == {item["packageId"]: "[" + item["version"] + "]"}, "符号缺少同版主包前置")
    return [name for name, version in dependencies.items()
            if "[" + available.get(name.lower(), "") + "]" != version]


def ready(pending, available):
    """按冻结顺序选一件。调用方只传未尝试件，不能把 HTTP 受理计入 available。"""
    return next((item for item in pending if not missing(item, available)), None)


def selection(approval, positions):
    """仅含可由受信登记及工作流输入复算的字段，不传本机路径或进度。"""
    targets = {row["sequence"]: row for row in approval["targets"]}
    require(positions and positions == sorted(set(positions)) and set(positions) <= targets.keys(),
            "待发集合与核准范围不符")
    fields = ("mode", "source", "workflow", "workflowCommit", "productionCommit", "manifestSha256",
              "revisionManifestSha256", "draftId", "expires", "actions", "isolated")
    return {k: approval[k] for k in fields} | dict(targets=[targets[n] for n in positions])


def checksum(approval, positions):
    return sha256(encode(selection(approval, positions))).hexdigest()


def item_intent(intent, sequence):
    return sha256(f"{intent}/{sequence}".encode()).hexdigest()[:32]


def receipt_key(batch, sequence):
    """绑定原范围、件意向和冻结字节。回执还必须由通道核实原首次运行及真实请求。"""
    require(sequence in batch["positions"], "回执超出派发范围")
    row = next(t for t in batch["approval"]["targets"] if t["sequence"] == sequence)
    return dict(sequence=sequence, key=row["key"], sha256=row["sha256"],
                intent=item_intent(batch["intent"], sequence), batchIntent=batch["intent"],
                selectionSha256=batch["selectionSha256"])


def validate_receipt(batch, receipt):
    key = receipt_key(batch, receipt["sequence"])
    require(all(receipt.get(k) == v for k, v in key.items()) and receipt.get("runId")
            and receipt["status"] in RETRY | {"accepted"}, "回执与原运行或意向不符")
