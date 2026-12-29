"""第二版隔离入口。复用受控构建、消费与本地账本，不提供正式路由。"""

from datetime import timedelta
import os
from time import monotonic_ns, sleep

import release_daily as daily
import release_local as local
import release_prepare as prepare
import release_progress as progress
import release_publish as publisher
import release_topology as topology
import release_verify as verifier
from release_contract import API_VERSION, Blocked, InvalidInput, encode
from release_mapping import SHA, _json, checked_roots, digest, fields, match, read, require, valid
from release_publish import subset

PLAN = topology.ROLES | {"plan"}
FROZEN = PLAN | {"candidate", "manifest"}
TOOLS = topology.TOOLS | local.LOCAL_TOOLS | daily.DAILY_TOOLS | {"eng/release_version.py", verifier.VERSION_PROBE}


def _preflight(inputs, pins, roots, *, candidate=False):
    docs = topology.checked_inputs(inputs, pins, required=PLAN | ({"candidate"} if candidate else set()))
    checked_roots(roots, candidate=candidate)
    plan = topology.confirmed_plan(subset(inputs, PLAN), subset(pins, PLAN),
                                   roots={k: v for k, v in roots.items() if k != "candidate"})
    require(TOOLS <= docs["toolchain"]["tools"].keys(), "toolchain.version")
    if not candidate and not plan["upload"]:
        return docs, {}
    selected = local.check_scope(docs, plan)
    return docs, {r["packageId"]: r for r in docs["versions"]["packages"] if r["packageId"] in selected}


def build(inputs, pins, *, roots, work):
    docs, rows = _preflight(inputs, pins, roots)
    if not rows:
        return dict(schemaVersion=1, bindings=pins, blocked=False, blockers=[], writeOperations=False,
                    externalReads=False, externalWrites=False, unchanged=True)
    return prepare._build(docs, rows, pins, roots, work)


def verify(inputs, pins, *, roots, work):
    docs, rows = _preflight(inputs, pins, roots, candidate=True)
    return verifier._verify(inputs, pins, roots, work, docs, rows, topology.check_frozen_scope)


AUTHORITY = {"approval", "authorization", "verification"}
REQUIRED = FROZEN | {"evidence"} | AUTHORITY
ROOTS = publisher.ROOTS | {"authority"}


def _originals(docs, pins, roots):
    for name in AUTHORITY:
        raw = read(roots["authority"], name + ".json", name)
        require(raw == encode(docs[name]) and digest(raw) == pins[name], name)
    folder = roots["evidence"]
    batch = docs["manifest"]["batchId"]
    for role, path in (("manifest", batch + "-manifest.json"), ("evidence", "evidence/preflight.json")):
        require(digest(read(folder, path, role)) == pins[role], role)


def _limits(policy):
    for name, cap in (("maxRounds", 3), ("waitSeconds", 300)):
        valid(type(policy[name]) is int and 1 <= policy[name] <= cap, "verification." + name)


def _validate(inputs, pins, roots, state):
    docs = topology.checked_inputs(inputs, pins, required=REQUIRED)
    valid(isinstance(roots, dict) and roots.keys() == ROOTS, "version.roots")
    daily.directories(roots | {"ledger": state})
    require(all(roots[k].parent == state.parent for k in ("authority", "candidate", "evidence")),
            "version.state.location")
    base = subset(roots, publisher.ROOTS - {"evidence"})
    topology.check_frozen_scope(subset(inputs, FROZEN), subset(pins, FROZEN), roots=base)
    require(TOOLS <= docs["toolchain"]["tools"].keys() and docs["toolchain"]["dotnet"] == daily.oidc.SDK,
            "version.tools")
    require(state.name == docs["manifest"]["batchId"] == "local-" + pins["plan"], "version.batch")
    _originals(docs, pins, roots)
    publisher._local_proof(inputs, pins, docs, roots, base, PLAN)
    policy = docs["verification"]
    fields(policy, "schemaVersion items maxRounds waitSeconds", "verification")
    _limits(policy)
    grants = policy["items"]
    valid(isinstance(grants, list) and 0 < len(grants) <= len(docs["manifest"]["packages"]), "verification.items")
    return docs


def _grant(docs, item):
    grants = docs["verification"]["items"]
    index = item["sequence"] - 1
    if len(grants) != len(docs["manifest"]["packages"]):
        # 主包单独获批、或另批连续后缀时，可以只提供对应的逐件查验许可。
        allowed = docs["authorization"]["items"]
        require(len(grants) == len(allowed) and daily.scope(item) in allowed, "verification.scope")
        index = allowed.index(daily.scope(item))
    return grants[index]


def _freshness(ledger, at):
    created = ledger.manifest["createdAt"]
    previous = ledger.data["events"][-1]["at"] if ledger.attempts else created
    if at < previous:
        return "version.clock"
    age = daily.timestamp(at) - daily.timestamp(created)
    if age.total_seconds() > ledger.docs["policy"]["maxEvidenceAgeSeconds"]:
        return "version.preflight.age"
    return None


def _permission(ledger, roots, item):
    docs, pins = ledger.docs, ledger.pins
    _originals(docs, pins, roots)
    require(not os.path.lexists(roots["authority"] / "revoked"), "version.revoked")
    raw = publisher.check_current(docs, pins, roots, item, "publish")
    grant = _grant(docs, item)
    at = daily.now()
    reason = _freshness(ledger, at)
    require(reason is None, reason)
    daily.permission(ledger.manifest, pins, docs["approval"], docs["authorization"], item, at, "publish")
    daily.permission(ledger.manifest, pins, docs["approval"], grant, item, at, "verify")
    return raw


def _recover_acceptance(ledger, item, guard):
    # 只有完整成功回执、已撤销凭据、注册及实物同时存在，才可补记受理。
    attempt = ledger.attempts[-1]
    if attempt.get("outcome") != "success" or attempt["events"][-1]["stage"] != "revoked":
        return False
    ledger.folder = attempt["directory"]
    receipt = attempt["events"][-2]
    require(receipt["stage"] == "cliReceipt", "version.receipt")
    guard("acceptance")
    daily.archive(ledger.state, ledger.folder, item)
    bound = attempt["facts"]["dispatch"]
    stamp = daily.registered(ledger.state, ledger.folder, bound)
    ledger.record(item, attempt["intentId"], "acceptance",
                  dict(runId=bound["runId"], cliSha256=receipt["evidence"]["sha256"],
                       registrationSha256=stamp, archiveSha256=item["sha256"]))
    ledger.reload()
    return True


class _VersionLedger(publisher.Ledger):
    # 已有意向、结果明确且可逐项重放的记录才允许补引用。派发和放行不在此列。
    RECONCILE = {"revoked", "acceptance", "pending", *daily.VERIFY}

    def record(self, item, intent, stage, fact):
        require(self.pending is None, "version.pending")
        if stage == "preflight":
            folder = _control(self, start=not self.attempts)
            policy = self.docs["verification"]
            decision = dict(item=daily.scope(item), intentId=intent, verificationSha256=self.pins["verification"],
                            grant=_grant(self.docs, item), maxRounds=policy["maxRounds"],
                            waitSeconds=policy["waitSeconds"])
            publisher.durable(folder / f"intent-{item['sequence']}.json", encode(decision))
        return super().record(item, intent, stage, fact)

    def _stage(self, updated, entry, raw):
        if entry["stage"] not in self.RECONCILE:
            return super()._stage(updated, entry, raw)
        if entry["stage"] in daily.VERIFY:
            # 验权后还要重放原账。以本次事件的实际时点作最后核对。
            attempt = self.attempts[-1]
            wait = _wait(self, attempt, _decision(self, attempt))
            require(wait["reason"] == "READY" and entry["at"] < wait["deadline"], "version.wait.deadline")
        # 先固定原账前缀和本次回执摘要。中断后两份均完整才可沿用，缺件不重造。
        publisher.durable(self.state / (self.name + ".pending"), encode(updated))
        publisher.durable(self.state / entry["evidence"]["path"], raw)

    def _replay(self):
        self.pending = None
        name = self.name + ".pending"
        if not os.path.lexists(self.state / name):
            return super()._replay()
        staged = _json(read(self.state, name, "version.pending"), "version.pending")
        require(isinstance(staged.get("events"), list) and staged["events"]
                and isinstance(staged["events"][-1], dict), "version.pending")
        entry = staged["events"][-1]
        require(entry["stage"] in self.RECONCILE and entry["intentId"] == self.data["events"][-1]["intentId"],
                "version.pending.stage")
        daily.same(staged, self.data | dict(events=self.data["events"] + [entry]), "version.pending.prefix")
        attempts = progress.replay(self.manifest, self.pins, staged, self.state, pending_snapshot=True)
        # 用同一读者验证拟登记项，返回值只计原账。待登记原件不能解锁后件。
        last = attempts[-1]
        last["events"].pop()
        last["facts"].pop(entry["stage"])
        # 原件所用授权也必须是首派时登记的那一份，不能用另一份仍有效的许可补记。
        if entry["stage"] in daily.VERIFY:
            document = _json(read(self.state, entry["evidence"]["path"], "version.receipt"), "version.receipt")
            daily.same(document["facts"]["authorization"], last["facts"]["preflight"]["authorization"],
                       "version.pending.authorization")
            if entry["stage"] == "observation":
                proof = document["facts"]["result"]["continuation"]
                require(proof and proof["authorization"] == _decision(self, last)["grant"],
                        "version.pending.grant")
        self.pending = entry
        return attempts

    def reconcile(self, item, guard):
        entry = self.pending
        guard(entry["stage"])
        self.reload()
        daily.same(self.pending, entry, "version.pending.changed")
        require(entry["at"] <= daily.now() and entry["sequence"] == item["sequence"], "version.pending.clock")
        self._commit(self.data | dict(events=self.data["events"] + [entry]))
        self.reload()


def _control(ledger, *, start=False):
    """控制目录与账本分存。清空其中一边后禁止重新从第一件开始。"""
    folder = ledger.state.with_name(ledger.state.name + "-control")
    marker = encode(subset(ledger.pins, {"plan", "manifest", "approval"}))
    if start:
        require(not os.path.lexists(folder), "version.started")
        folder.mkdir(mode=0o700)
        publisher.sync(folder.parent)
        publisher.durable(folder / "started.json", marker)
    elif ledger.attempts:
        require(read(folder, "started.json", "version.started") == marker, "version.started")
        expected = {f"intent-{a['sequence']}.json" for a in ledger.attempts}
        require({p.name for p in folder.glob("intent-*.json")} == expected, "version.intent.prefix")
    else:
        require(not os.path.lexists(folder), "version.ledger.missing")
    return folder


def _decision(ledger, attempt):
    name = f"intent-{attempt['sequence']}.json"
    folder = ledger.state.with_name(ledger.state.name + "-control")
    raw = read(folder, name, "version.intent")
    decision = _json(raw, "version.intent")
    fields(decision, "item intentId verificationSha256 grant maxRounds waitSeconds", "version.intent")
    require(raw == encode(decision) and decision["intentId"] == attempt["intentId"]
            and decision["item"] == daily.scope(attempt), "version.intent")
    match(decision["verificationSha256"], SHA, "version.verification")
    _limits(decision)
    daily.permission(ledger.manifest, ledger.pins, ledger.docs["approval"], decision["grant"], attempt,
                     attempt["events"][0]["at"], "verify")
    if "observation" in attempt["facts"]:
        proof = attempt["facts"]["observation"]["continuation"]
        require(proof and proof["authorization"] == decision["grant"], "version.continuation")
    return decision


def _unchanged(ledger, attempt, decision):
    policy = ledger.docs["verification"]
    return (attempt["facts"]["preflight"]["authorization"] == ledger.docs["authorization"]
            and decision["verificationSha256"] == ledger.pins["verification"]
            and decision["grant"] == _grant(ledger.docs, attempt)
            and decision["maxRounds"] == policy["maxRounds"] and decision["waitSeconds"] == policy["waitSeconds"])


def _after(at, seconds):
    return (daily.timestamp(at) + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _revoked(attempt):
    return next(e for e in attempt["events"] if e["stage"] == "revoked")


def _disposition(attempt):
    """仅隔离替身的同运行释放记录可作观察依据。可见时点可在测试中延迟。"""
    return _revoked(attempt)["at"]


def _wait(ledger, attempt, decision):
    """从原意向的独占轮次与另存观察重算进度，读者不查询探针或刷新时间。"""
    if "acceptance" not in attempt["facts"]:
        return None
    accepted = publisher.accepted_event(attempt)
    start = accepted["at"]
    deadline = min(_after(start, decision["waitSeconds"]), decision["grant"]["validUntil"],
                   attempt["facts"]["preflight"]["authorization"]["validUntil"])
    folder = _control(ledger)
    prefix = attempt["intentId"] + "-"
    files = {p.name for p in folder.glob(prefix + "*")}
    wait = dict(startedAt=start, deadline=deadline, rounds=0, queries=0, dispositionChecks=0, observations=[],
                object="index", nextCheckAt=start, reason="NOT_CHECKED", elapsedSeconds=0)
    prior, tick = start, 0
    for n in range(1, decision["maxRounds"] + 1):
        name = f"{prefix}{n}.json"
        if name not in files:
            break
        files.remove(name)
        raw = read(folder, name, "version.round")
        row = _json(raw, "version.round")
        at, ns = row["at"], row["tick"]
        expected = dict(intentId=attempt["intentId"], acceptanceSha256=accepted["evidence"]["sha256"],
                        decisionSha256=digest(encode(decision)), round=n, at=at, tick=ns)
        require(wait["nextCheckAt"] is not None and wait["nextCheckAt"] <= at < deadline
                and type(ns) is int and ns >= tick
                and raw == encode(expected), "version.wait.round")
        wait["rounds"] = n
        observation = dict(round=n, at=at, tick=ns, roundSha256=digest(raw))
        wait["observations"].append(observation)
        name = f"{prefix}{n}-result.json"
        if name not in files:
            wait.update(reason="UNKNOWN", nextCheckAt=None)
            break
        files.remove(name)
        raw = read(folder, name, "version.observation")
        result = _json(raw, "version.observation")
        fields(result, "roundSha256 checkedAt checkedTick checks dispositionAt", "version.observation")
        prior, tick, checks = result["checkedAt"], result["checkedTick"], result["checks"]
        require(result["roundSha256"] == observation["roundSha256"] and raw == encode(result)
                and at <= prior < deadline and type(tick) is int and tick >= ns, "version.wait.result")
        order = ["index"] + (["servicePdb"] if attempt["kind"] == "symbols" else []) + ["credential"]
        missing = next((key for key in order if checks.get(key) is not True), None)
        keys = order if not missing else order[:order.index(missing) + 1]
        require(checks == {k: k != missing for k in keys} and all(type(v) is bool for v in checks.values()),
                "version.wait.checks")
        if "credential" in checks:
            available = result["dispositionAt"]
            daily.timestamp(available)
            require(_revoked(attempt)["at"] <= available and checks["credential"] == (prior >= available),
                    "version.disposition")
            wait["dispositionChecks"] += 1
        else:
            require(result["dispositionAt"] is None, "version.disposition")
        observation.update(result, sha256=digest(raw))
        wait["queries"] += len(checks) - int("credential" in checks)
        elapsed = (daily.timestamp(prior) - daily.timestamp(start)).total_seconds()
        wait.update(object=missing, reason="PENDING" if missing else "READY", nextCheckAt=None,
                    elapsedSeconds=int(elapsed))
        if missing:
            due = _after(prior, 2 ** (n - 1))
            if n == decision["maxRounds"]:
                wait["reason"] = "version.wait.rounds"
            elif due >= deadline:
                wait["reason"] = "version.wait.deadline"
            else:
                wait["nextCheckAt"] = due
    require(not files, "version.wait.sequence")
    pending = ledger.pending if ledger.pending and ledger.pending["intentId"] == attempt["intentId"] else None
    if "observation" in attempt["facts"] or pending and pending["stage"] == "observation":
        require(wait["reason"] == "READY", "version.wait.observation")
        tail = pending or attempt["events"][-1]
        require(prior <= tail["at"] < deadline, "version.wait.binding")
    return wait


def _budget(ledger, wait):
    records = wait["observations"]
    now, tick = daily.now(), monotonic_ns()
    last = records[-1] if records else None
    if last:
        require(last.get("checkedAt", last["at"]) <= now and last.get("checkedTick", last["tick"]) <= tick,
                "version.wait.clock")
    at = records[0]["at"] if records else now
    started = records[0]["tick"] if records else tick
    require(wait["startedAt"] <= now < wait["deadline"], "version.wait.deadline")
    budget = publisher._Budget(dict(validUntil=wait["deadline"]), at, started,
                               ledger.docs["verification"]["waitSeconds"])
    budget.check()
    return budget


def _probe(ledger, item, guard, wait, decision, budget):
    """查验受理后的可见性和处置。无明确结果的轮次不再自动查询。"""
    if wait["reason"] == "READY":
        return None
    if wait["nextCheckAt"] is None:
        raise Blocked(wait["reason"])
    attempt = ledger.attempts[-1]
    n = wait["rounds"] + 1
    path = _control(ledger) / f"{attempt['intentId']}-{n}.json"
    accepted = publisher.accepted_event(attempt)
    budget.check()
    raw = encode(dict(intentId=attempt["intentId"], acceptanceSha256=accepted["evidence"]["sha256"],
                      decisionSha256=digest(encode(decision)), round=n, at=budget.at, tick=budget.tick))
    publisher.durable(path, raw)
    checks, available = {}, None
    if publisher._visible(ledger, item, checks, budget, accepted_http=True):
        available = _disposition(attempt)
        daily.timestamp(available)
        require(available >= _revoked(attempt)["at"], "version.disposition")
    guard("readback")
    remaining = budget.check()
    if available is not None:
        checks["credential"] = budget.at >= available
    result = dict(roundSha256=digest(raw), checkedAt=budget.at, checkedTick=budget.tick, checks=checks,
                  dispositionAt=available)
    publisher.durable(path.with_name(path.stem + "-result.json"), encode(result))
    if all(checks.values()):
        return None
    if available is None and "pending" not in attempt["facts"]:
        ledger.record(item, attempt["intentId"], "pending", dict(index="unavailable"))
    require(n < decision["maxRounds"], "version.wait.rounds")
    delay = 2 ** (n - 1)
    require(remaining > delay, "version.wait.deadline")
    return delay


def _finish(ledger, item, guard, wait, decision, budget):
    attempt = ledger.attempts[-1]
    facts = attempt["facts"]
    ledger.folder = attempt["directory"]
    guard("verify")
    if "observation" not in facts:
        delay = _probe(ledger, item, guard, wait, decision, budget)
        if delay is not None:
            return delay
    observed = publisher.observe(ledger, item)
    results = daily.conclusions(observed, ledger.pins["evidence"])
    accepted = publisher.accepted_event(attempt)
    if "observation" in facts:
        proof = facts["observation"]["continuation"]
        require(proof is not None, "version.continuation")
    else:
        proof = dict(schemaVersion=1, target="isolated", manifestSha256=ledger.pins["manifest"],
                     item=daily.scope(item), intentId=attempt["intentId"],
                     acceptanceSha256=accepted["evidence"]["sha256"], observed=observed, observedAt=daily.now(),
                     authorization=decision["grant"], **results)
    progress.check_continuation(ledger.manifest, ledger.pins, ledger.docs["approval"], item,
                                accepted, observed, proof, daily.now())
    results = dict(observation=dict(observed=observed, continuation=proof), **results)
    publisher.append_verified(ledger, item, results, guard=guard)


def _execute(ledger, roots, work, inputs, recheck, *, restarted):
    for item in ledger.manifest["packages"]:
        ledger.reload()
        index = item["sequence"] - 1
        resumed = index < len(ledger.attempts)
        budget = None
        if resumed:
            attempt = ledger.attempts[index]
            decision = _decision(ledger, attempt)
            wait = _wait(ledger, attempt, decision)
            if "closure" in attempt["facts"]:
                continue
            require(_unchanged(ledger, attempt, decision), "version.authority.changed")
            if wait:
                budget = _budget(ledger, wait)

        def guard(stage):
            ledger.reload()
            _control(ledger)
            if stage in ("preflight", "start"):
                for prior in ledger.attempts[:index]:
                    require("closure" in prior["facts"], "version.predecessor")
                    _wait(ledger, prior, _decision(ledger, prior))
            if stage in ("preflight", "consumer", "closure"):
                publisher._local_proof(inputs, ledger.pins, ledger.docs, roots,
                                       subset(roots, publisher.ROOTS - {"evidence"}), PLAN)
            _writable(recheck)
            raw = _permission(ledger, roots, item)
            if budget:
                budget.check()
            return raw

        if resumed:
            if ledger.pending:
                ledger.reconcile(item, guard)
                if "closure" in ledger.attempts[index]["facts"]:
                    continue
            if "acceptance" not in ledger.attempts[index]["facts"] and not _recover_acceptance(ledger, item, guard):
                break
        else:
            raw = guard("before")
            if not publisher.dispatch(ledger, roots, work, item, raw, guard=guard):
                break
        attempt = ledger.attempts[index]
        decision = _decision(ledger, attempt)
        wait = _wait(ledger, attempt, decision)
        budget = _budget(ledger, wait)
        if wait["nextCheckAt"] and wait["rounds"]:
            guard("resume")
            delay = (daily.timestamp(wait["nextCheckAt"]) - daily.timestamp(budget.at)).total_seconds()
            if delay > 0:
                require(restarted, "version.wait.clock")
                return delay
        delay = _finish(ledger, item, guard, wait, decision, budget)
        if delay is not None:
            return delay


def _current_blockers(ledger, item, at):
    """只检查首阻件的当前限制。已有账面事实不因当前授权失效而丢失。"""
    docs = ledger.docs
    reason = _freshness(ledger, at)
    if reason:
        yield reason
    allowed = docs["authorization"].get("items")
    if not isinstance(allowed, list) or not allowed:
        yield "authorization.invalid"
        return
    if daily.scope(item) not in allowed:
        yield "authorization.scope"
        return
    for role, action in (("authorization", "publish"), ("verification", "verify")):
        try:
            grant = docs[role] if action == "publish" else _grant(docs, item)
        except Blocked:
            yield "verification.scope"
            continue
        try:
            daily.permission(ledger.manifest, ledger.pins, docs["approval"], grant, item, at, action)
        except InvalidInput:
            yield role + ".invalid"
        except Blocked:
            # 先验批准可能早于许可字段检查就被拒绝。
            window = (isinstance(grant, dict) and isinstance(grant.get("validFrom"), str)
                      and isinstance(grant.get("validUntil"), str) and not grant["validFrom"] <= at < grant["validUntil"])
            yield role + (".window" if window else ".invalid")


def _report(ledger, roots):
    ledger.reload()
    docs, plan = ledger.docs, ledger.docs["plan"]
    result = progress.report(ledger.manifest, ledger.pins, ledger.attempts)
    revoked = os.path.lexists(roots["authority"] / "revoked")
    if result["firstBlock"] and revoked:
        result["blockers"].append("REVOKED")
        result["nextAction"] = "inspect"
    items = []
    for ref, item in zip(plan["upload"], ledger.manifest["packages"]):
        index = item["sequence"] - 1
        attempt = ledger.attempts[index] if index < len(ledger.attempts) else None
        events = attempt["events"] if attempt else []
        decision = _decision(ledger, attempt) if attempt else None
        wait = _wait(ledger, attempt, decision) if attempt else None
        if result["firstBlock"] and result["firstBlock"]["sequence"] == item["sequence"]:
            result["wait"] = wait
            if attempt and not _unchanged(ledger, attempt, decision):
                result["blockers"].append("version.authority.changed")
            at = daily.now()
            if wait and at >= wait["deadline"]:
                result["blockers"].append("version.wait.deadline")
            elif wait and wait["nextCheckAt"] is None and wait["reason"] != "READY":
                result["blockers"].append(wait["reason"])
            result["blockers"].extend(_current_blockers(ledger, item, at))
            if len(result["blockers"]) > 1:
                result["nextAction"] = "inspect"
        items.append(daily.scope(item) | dict(reason=ref["reason"], prerequisites=item["prerequisites"], wait=wait,
                     sourceCommit=item["sourceCommit"], dependencies=item["dependencies"],
                     latest=events[-1]["stage"] if events else None,
                     receipts={e["stage"]: e["evidence"] for e in events},
                     missing=[k for k in ("acceptance", *daily.VERIFY) if not attempt or k not in attempt["facts"]]))
    return result | dict(batchId=ledger.manifest["batchId"],
                         ledgerSha256=digest(encode(ledger.data)) if ledger.attempts else None,
                         items=items, reuse=plan["reuse"], excluded=plan["excluded"], topology=plan["topology"],
                         tools=docs["toolchain"], checks=docs["evidence"]["checks"],
                         consumptionProof=docs["evidence"]["consumption"],
                         revoked=revoked, actionsAllowed=False, pendingReference=ledger.pending,
                         wait=result.get("wait"),
                         servicePdb="unchecked", remoteSource="unchecked")


def status(inputs, pins, *, roots, state):
    """按原件重建。本地读回不需要仍有派发许可，也不补写。"""
    docs = _validate(inputs, pins, roots, state)
    with publisher.exclusive(state):
        ledger = _VersionLedger(docs, pins, state)
        _control(ledger)
        return _report(ledger, roots)


def _writable(recheck):
    disabled = set(os.environ.get("DU_RELEASE_DISABLE_WRITES", "").split(",")) - {""}
    require(disabled <= {"candidate", "recovery"}, "version.disabled")
    if recheck is not None:
        # 调用方只能额外阻止动作，返回值不提供许可。
        recheck()


def _snapshot(ledger):
    folder = _control(ledger)
    records = {p.name: digest(read(folder, p.name, "version.control")) for p in folder.iterdir()}
    return dict(ledger=digest(encode(ledger.data)), pending=ledger.pending, records=records)


def publish(inputs, pins, *, roots, work, state, recheck=None):
    """只对原隔离目录推进。轮间放锁，重入时同核登记、原账、逐件范围和停写。"""
    _writable(recheck)
    docs = _validate(inputs, pins, roots, state)
    snapshot = None
    while True:
        with publisher.exclusive(state.parent), publisher.exclusive(state):
            _writable(recheck)
            ledger = _VersionLedger(docs, pins, state)
            _control(ledger)
            if snapshot is None:
                local.reserve(work, roots | {"ledger": state})
            else:
                _originals(docs, pins, roots)
                current = _snapshot(ledger)
                if snapshot != current:
                    # 另一调用可能已补齐；返回重读的事实，不再用旧观察启动任何动作。
                    report = _report(ledger, roots)
                    if report["blocked"]:
                        report["blockers"].append("version.wait.changed")
                        report["nextAction"] = "inspect"
                    break
            try:
                delay = _execute(ledger, roots, work, inputs, recheck, restarted=snapshot is None)
            except Blocked as error:
                report = _report(ledger, roots)
                report.update(blocked=True, blockers=[str(error)], nextAction="inspect")
                break
            if not delay:
                report = _report(ledger, roots)
                break
            snapshot = _snapshot(ledger)
        sleep(delay)
    report["writeOperations"] = True
    publisher.durable(work / "result.json", encode(report))
    return report
