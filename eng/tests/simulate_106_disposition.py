"""仅供隔离测试的逐运行 B/C 规则。正式读者没有此模块的导入或策略开关。"""

from existing_106_proof import digest, exact, same, utc
from publish_106_stable import encoded
from verify import require


def pin(value):
    return digest(encoded(value))


def subject(report, consumption_sha):
    binding = report["binding"]
    require(binding["scope"] == "offline-106-simulation", "只接受合成批次")
    return dict(binding=binding, reportSha256=pin(report), consumptionSha256=consumption_sha)


def exchange(report, role):
    run = report[role]
    return dict(role=role, runId=run["runId"], jobId=run["jobId"], attempt=1, credential=run["credential"],
                workflowCommit=report["binding"]["workflowCommit"])


def simulate(report, consumption_sha, proof, *, rules, approved_rules, decision, approved_decision,
             close, approved_close, review_utc, trusted):
    target = subject(report, consumption_sha)
    require(trusted is True and approved_rules == pin(rules), "时钟或规则未经核实")
    now = utc(review_utc)
    exact(rules, "version issuer historical")
    require(rules["version"] == "simulation-v1", "规则版本不符")
    exact(proof, "login upload")
    historical = []
    facts = {}
    for role in ("login", "upload"):
        data = proof[role]
        source = data["source"]
        same(data["exchange"], exchange(report, role), "运行或角色不符")
        credential = report[role]["credential"]
        end = utc(credential.get("uploadCompletedAt", credential["exchangeCompletedAt"]))
        require(now >= end and data["conflict"] is False, "复核时点或证据冲突")
        if source == "issuer":
            exact(data, "exchange source conflict expiresAt")
            expiry = utc(data["expiresAt"])
            require(expiry > end, "签发时点与交换或上传结束矛盾")
            facts[role] = dict(evidence="B", elapsed=now >= expiry,
                               eligible=rules["issuer"] is True and now >= expiry)
        else:
            exact(data, "exchange source conflict policy checked unknown")
            policy = credential["policyUpperBound"]
            same(data["policy"], policy, "政策或上界不符")
            require(source == "policy" and data["checked"] and data["unknown"] == ["expiresAt", "observation"],
                    "缺少已查来源或未知事实")
            historical.append(role)
            facts[role] = dict(evidence="C", elapsed=now >= utc(policy["latestExpiry"]), eligible=False)
    record = dict(subject=target, rules=approved_rules, proof=pin(proof), reviewUtc=review_utc)
    if historical and decision:
        exact(decision, "record roles reason validThrough revoked")
        require(approved_decision == pin(decision) and rules["historical"] is True
                and report["binding"]["sequence"] == 9 and decision["revoked"] is False
                and decision["reason"].strip() and now <= utc(decision["validThrough"])
                and set(decision["roles"]) <= set(historical), "历史例外越界、未核准或撤销")
        same(decision["record"], record, "原件、政策或适用时点已变")
        for role in decision["roles"]:
            facts[role]["eligible"] = facts[role]["elapsed"]
    closed = False
    if close:
        require(approved_close == pin(close), "缺少独立关闭摘要")
        same(close, dict(record=record, decision=pin(decision), authorized=True, outsideWrites=0,
                         historyUnchanged=True, applicable=True), "关闭依据不符")
        closed = all(fact["eligible"] for fact in facts.values())
    return dict(record=record, roles=facts, simulatedClosed=closed, actionsAllowed=False)
