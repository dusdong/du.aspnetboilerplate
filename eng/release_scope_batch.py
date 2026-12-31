"""普通范围的冻结选择及首个就绪件。控制端和托管作业共用，无外部读写。"""

from hashlib import sha256

from release_contract import Blocked, encode

MODE = "batch-v1"
# 仅限 10.6 普通范围首次终止。原派发对象固定了 38 件、原意向和执行提交。
REVIEW_RUN = "52880396448"
REVIEW_JOB = "163707421231"
REVIEW_GROUP = "8cd3f515e7cec582e05b406a35b094c83820ba8dee917d39f8e7d674ca6f3260"
REVIEW_BINDING = "2864084846ffc13269ed38f57bc5e5ffc2c325fb8af2c6e63ed81bd87ac8ad56"
REVIEW_LOG = "1089e69833b86074bf12dcc6105040a65ed2bee69391f6d111bfa709a490826c"
# 仅限 f22b460 的恢复作业。已核原日志定位在 Runner 构造期间，未进入 run()。
INIT_RUN = "52957975954"
INIT_JOB = "163963590129"
INIT_GROUP = "e4459a48498d808d5e1fc6c3e7ced7d2dc3a7f6e440ff8865f65193a16e3ddf7"
INIT_BINDING = "eb9719ac065601da6ccc6d92a6d07a69ac19a6b10cc5b25e75c3e5ef4d9f5ac8"
INIT_LOG = "75169d6e10fcda992407ef5d0b15545fb7c01b582b8d8dc54eff5e7d5f160e77"
RISK = "risk-accepted"
RETRY = {"not-started", "rejected", RISK}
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


def review_outcome(group, sequence):
    """只记录维护者决定。原请求和受理情况仍然未知。"""
    require(sha256(encode(group)).hexdigest() == REVIEW_GROUP, "非原始 38 件派发")
    return receipt_key(group, sequence) | dict(
        status=RISK, runId=REVIEW_RUN, runAttempt=1, jobId=REVIEW_JOB, priorLabel="",
        originalStatus="unknown", bindingSha256=REVIEW_BINDING, logSha256=REVIEW_LOG,
        maintainerConfirmedNoOtherSubmissionsOrInflight=True)


def init_outcome(group, sequence):
    require(sha256(encode(group)).hexdigest() == INIT_GROUP, "非初始化中止的原派发")
    return receipt_key(group, sequence) | dict(
        status="not-started", runId=INIT_RUN, runAttempt=1, jobId=INIT_JOB, priorLabel="",
        failurePhase="initialization", bindingSha256=INIT_BINDING, logSha256=INIT_LOG)


def validate_receipt(batch, receipt):
    key = receipt_key(batch, receipt["sequence"])
    require(all(receipt.get(k) == v for k, v in key.items()) and receipt.get("runId")
            and receipt["status"] in RETRY | {"accepted"}, "回执与原运行或意向不符")
    if receipt["runId"] == INIT_RUN or "failurePhase" in receipt or sha256(encode(batch)).hexdigest() == INIT_GROUP:
        require(encode(receipt) == encode(init_outcome(batch, receipt["sequence"])), "初始化中止回执不符")
    elif receipt["status"] == RISK or "originalStatus" in receipt:
        require(encode(receipt) == encode(review_outcome(batch, receipt["sequence"])), "首次运行风险决定不符")
