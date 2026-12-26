"""新批隔离恢复。原意向由日常读者重放，查证和准备均不写入。"""

import os
import secrets
from uuid import uuid4
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

import release_daily as daily
import release_progress as progress
import release_publish as writer
import release_recovery_log as log
from release_contract import API_VERSION, Blocked, checked_inputs, encode
from release_mapping import digest, fields, read, require, valid
from verify import VerificationError

VIEW = progress.VIEW | {"ledger", "evidence"}
OPTIONAL = {"ledger", "evidence", "reconciliation", "recoveryLedger"}
REQUIRED = writer.REQUIRED | {"ledger", "reconciliation", "recoveryPlan"}
VERIFY = writer.REQUIRED | {"ledger", "recoveryLedger"}


def _origin(manifest, pins, attempt):
    failed = next((e for e in attempt["events"] if e["stage"] == "cliReceipt"), None)
    require(failed is not None, "recover.failure")
    return daily.binding(manifest, pins) | dict(
        item=daily.scope(attempt), ledgerSha256=pins["ledger"], intentId=attempt["intentId"],
        runId=attempt["facts"]["dispatch"]["runId"], failure=failed["evidence"],
        approvalSha256=digest(encode(attempt["facts"]["preflight"]["approval"])))


def _assess(docs, pins, attempt, at):
    """只有独立查证逐笔排除了受理，才可生成拟核准计划。CLI 非零本身不证明未受理。"""
    facts = attempt["facts"]
    if "closure" in facts:
        return "CLOSED"
    if "acceptance" in facts:
        return "PENDING_PUBLIC_INDEX" if "pending" in facts and "observation" not in facts else "ACCEPTED"
    if attempt.get("outcome") == "conflict":
        return "CONFLICT"
    if attempt.get("outcome") != "failed" or "revoked" not in facts:
        return "UNKNOWN"
    proof = docs.get("reconciliation")
    if proof is None:
        return "MISSING_RECONCILIATION"
    origin = _origin(docs["manifest"], pins, attempt)
    fields(proof, " ".join(origin) + " requests registration download inFlight conflict observedAt", "reconciliation")
    daily.same({k: proof[k] for k in origin}, origin, "reconciliation.origin")
    valid(type(proof["inFlight"]) is bool and type(proof["conflict"]) is bool, "reconciliation.target")
    if proof["conflict"]:
        return "CONFLICT"
    if proof["inFlight"]:
        return "IN_FLIGHT"
    if proof["registration"] != "vacant" or proof["download"] != "vacant":
        return "OCCUPIED_OR_UNKNOWN"
    observed = daily.timestamp(proof["observedAt"])
    age = (daily.timestamp(at) - observed).total_seconds()
    if (observed < daily.timestamp(attempt["events"][-1]["at"])
            or not 0 <= age <= docs["policy"]["maxEvidenceAgeSeconds"]):
        return "STALE_RECONCILIATION"
    targets = [r for r in facts["cliReceipt"]["requests"] if r["phase"] != "service-index"]
    if not targets or any(r["status"] < 400 for r in targets):
        return "CONFLICT"
    expected = [r | dict(ordinal=i, outcome="not-accepted") for i, r in enumerate(targets, 1)]
    if encode(proof["requests"]) != encode(expected):
        return "UNPROVEN_REQUESTS"
    return "RECOVERY_REQUIRED"


def _folder(state):
    # 同一原批只认一个恢复位置，不能通过另换意向、许可或工作目录绕过。
    return state.with_name("recovery-" + state.name.removeprefix("local-"))


def _plan(docs, pins, attempt):
    return _origin(docs["manifest"], pins, attempt) | dict(
        mode="recovery", planSha256=pins["plan"], reconciliationSha256=pins["reconciliation"],
        maximumStarts=1)


def _view(inputs, pins, roots, item, planning):
    fields(item, "packageId version kind", "recover.item")
    docs = checked_inputs(inputs, pins, required=progress.VIEW, optional=OPTIONAL)
    if "reconciliation" in docs:
        require(encode(docs["reconciliation"]) == inputs["reconciliation"], "recover.reconciliation")
    chosen = {k: inputs[k] for k in inputs.keys() & VIEW}
    report = progress.status(chosen, {k: pins[k] for k in chosen}, roots=roots)
    manifest = docs["manifest"]
    valid(item in [daily.key(row) for row in manifest["packages"]], "recover.item")
    attempts = report["attempts"]
    attempt = next((a for a in attempts if daily.key(a) == item), None)
    report["dailyBlocked"] = report["blocked"]
    if "recoveryLedger" in docs:
        require("ledger" in docs, "recover.original")
        return _restart(report, docs, pins, roots["ledger"], inputs["recoveryLedger"], item, planning)
    plan = None
    reason = "NOT_STARTED" if "ledger" in docs else "UNPROVEN"
    if attempt:
        reason = _assess(docs, pins, attempt, daily.now())
        if reason == "RECOVERY_REQUIRED":
            require(attempt == attempts[-1] and report["simulatedPrefix"] == attempt["sequence"] - 1,
                    "recover.prefix")
            if planning:
                plan = _plan(docs, pins, attempt)
    if "ledger" in docs and os.path.lexists(_folder(roots["ledger"])):
        raise Blocked("已有恢复目录，须核对原恢复账本及引用，禁止重试")
    action = {"ACCEPTED": "verify", "PENDING_PUBLIC_INDEX": "verify", "CLOSED": None,
              "RECOVERY_REQUIRED": "authorize" if planning else "prepare"}.get(reason, "inspect")
    missing = [] if reason == "RECOVERY_REQUIRED" else [reason]
    report.update(bindings=dict(pins), disposition=reason, nextAction=action, actionsAllowed=False,
                  blocked=bool(missing), blockers=missing, item=dict(item))
    if reason == "CLOSED" and not planning:
        report.update(blocked=False, blockers=[])
    if planning:
        report.update(missing=missing, recoveryPlan=plan, recoveryPlanSha256=digest(encode(plan)) if plan else None)
    return report


def inspect(inputs, pins, *, roots, item):
    return _view(inputs, pins, roots, item, False)


def prepare(inputs, pins, *, roots, item):
    return _view(inputs, pins, roots, item, True)


def _restart(report, docs, pins, state, raw, item, planning):
    ledger = docs["recoveryLedger"]
    root = _folder(state)
    try:
        fields(ledger, "schemaVersion batchId recoveryPlan reconciliation authorization intentId runId events",
               "recover.ledger")
        require(root.name == ledger["batchId"] and root.resolve() == root
                and read(root, root.name + "-ledger.json", "recover.snapshot") == raw == encode(ledger),
                "recover.snapshot")
        attempts = report["attempts"]
        prior = attempts[-1]
        require(item == daily.key(prior) and report["simulatedPrefix"] == prior["sequence"] - 1,
                "recover.prior")
        proof = ledger["reconciliation"]
        proof_sha = digest(encode(proof))
        require(pins.get("reconciliation", proof_sha) == proof_sha, "recover.proof")
        plan = _plan(docs, pins | {"reconciliation": proof_sha}, prior)
        daily.same(ledger["recoveryPlan"], plan, "recover.plan")
        stages = ledger["events"]
        for row in stages:
            if row["stage"] in ("preflight", "permit", "start"):
                require(_assess(docs | dict(reconciliation=proof), pins, prior, row["at"]) == "RECOVERY_REQUIRED",
                        "recover.origin")
        recovered = log.replay(docs["manifest"], pins, attempts, state, root, ledger, docs["policy"])
    except (KeyError, TypeError, IndexError, AttributeError, OSError) as error:
        raise Blocked("恢复账本或原始引用不完整，禁止再次申请") from error
    facts = recovered["facts"]
    disposition = {"conflict": "CONFLICT", "failed": "RECOVERY_FAILED"}.get(recovered["outcome"], "UNKNOWN")
    if "acceptance" in facts:
        disposition = "PENDING_PUBLIC_INDEX" if "pending" in facts and "observation" not in facts else "ACCEPTED"
    closed = "closure" in facts
    if closed:
        disposition = "CLOSED"
    action = "review-remaining" if closed else ("verify" if "acceptance" in facts else "inspect")
    report.update(bindings=dict(pins), recoveryAttempt=recovered, disposition=disposition,
                  nextAction=action, actionsAllowed=False, item=dict(item), recoveryClosed=closed,
                  recoveryLedgerSha256=digest(raw), blocked=planning or not closed,
                  blockers=["RECOVERY_ALREADY_RECORDED"] if planning else ([] if closed else [disposition]))
    if planning:
        report.update(missing=report["blockers"], recoveryPlan=None, recoveryPlanSha256=None)
    return report


class Recovery:
    """恢复意向只建一次。已受理的意向另批续验，只补缺失回执。"""

    def __init__(self, inputs, pins, roots, state, docs, item, attempts):
        self.inputs, self.pins, self.roots, self.state = inputs, pins, roots, state
        self.docs, self.item, self.attempts = docs, item, attempts
        self.manifest = docs["manifest"]
        self.root = _folder(state)
        self.path = self.root / (self.root.name + "-ledger.json")
        if "recoveryLedger" in docs:
            self.ledger = docs["recoveryLedger"]
            self.plan, self.intent = self.ledger["recoveryPlan"], self.ledger["intentId"]
            attempt = self.reload()
            require("acceptance" in attempt["facts"], "recover.accepted")
            self.folder = attempt["directory"]
            self.accepted = writer.accepted_event(attempt)
            return
        self.plan = docs["recoveryPlan"]
        self.intent, self.run = uuid4().hex, str(uuid4().int)
        require(all(a["intentId"] != self.intent and a["facts"]["dispatch"]["runId"] != self.run
                    for a in attempts), "recover.identity")
        self.ledger = dict(schemaVersion=1, batchId=self.root.name, intentId=self.intent, runId=self.run, events=[],
                           **writer.subset(docs, {"reconciliation", "authorization", "recoveryPlan"}))

    def current(self, action="recover"):
        docs, pins, item = self.docs, self.pins, self.item
        report = progress.status(writer.subset(self.inputs, VIEW), writer.subset(pins, VIEW),
                                 roots=dict(ledger=self.state, evidence=self.roots["evidence"]))
        prior = report["attempts"][-1]
        daily.same(prior, self.attempts[-1], "recover.prior")
        if action == "recover":
            daily.same(self.plan, _plan(docs, pins, prior), "recover.plan")
        daily.same(docs["approval"], prior["facts"]["preflight"]["approval"], "recover.approval")
        auth = docs["authorization"]
        for name, pin in auth["tools"].items():
            require(digest(read(self.roots["source"], name, "recover.tools")) == pin, "recover.tools")
        scoped = log.permission(self.manifest, pins, docs["approval"], auth, self.plan, item, daily.now(),
                                action=action, accepted=getattr(self, "accepted", None),
                                continuation=docs.get("continuation"))
        raw = writer.check_current(docs | dict(authorization=scoped), pins, self.roots, item, action)
        if action == "recover":
            require(_assess(docs, pins, prior, daily.now()) == "RECOVERY_REQUIRED", "recover.reconciliation")
        else:
            self.reload()
            require(writer.indexed(self.root / self.folder, item), "recover.index")
        return raw

    def reload(self):
        require(self.root.is_dir() and self.root.resolve() == self.root
                and read(self.root, self.path.name, "recover.ledger") == encode(self.ledger), "recover.ledger")
        return log.replay(self.manifest, self.pins, self.attempts, self.state, self.root, self.ledger,
                          self.docs["policy"])

    def record(self, stage, fact):
        at = daily.now()
        if "continuation" in self.docs:
            require(stage in daily.VERIFY, "recover.resume.stage")
            proof, auth = self.docs["continuation"], self.docs["authorization"]
            log.check_continuation(self.manifest, self.pins, self.docs["approval"], self.plan, self.item,
                                   self.accepted, proof, self.observed, at, self.docs["policy"])
            log.permission(self.manifest, self.pins, self.docs["approval"], auth, self.plan, self.item, at,
                           action="resume-recovery", accepted=self.accepted, continuation=proof)
            fact = dict(authorization=auth, continuation=proof, result=fact)
        elif stage in log.GATED:
            log.permission(self.manifest, self.pins, self.docs["approval"], self.docs["authorization"],
                           self.plan, self.item, at)
        if stage in ("preflight", "permit", "start"):
            require(_assess(self.docs, self.pins, self.attempts[-1], at) == "RECOVERY_REQUIRED",
                    "recover.reconciliation")
        if stage == "preflight":
            self.folder = daily.location({"batchId": self.root.name}, self.item, at)
            (self.root / self.folder).mkdir(mode=0o700)
            writer.sync(self.root)
        row, raw = log.event(self.item, self.intent, stage, at, fact, self.folder)
        writer.durable(self.root / row["evidence"]["path"], raw)
        updated = self.ledger | dict(events=self.ledger["events"] + [row])
        pending = self.path.with_suffix(".pending")
        writer.durable(pending, encode(updated))
        if self.ledger["events"]:
            require(read(self.root, self.path.name, "recover.ledger") == encode(self.ledger), "recover.drift")
        else:
            require(not os.path.lexists(self.path), "recover.drift")
        os.replace(pending, self.path)
        writer.sync(self.root)
        self.ledger = updated
        return row

    def execute(self, work, raw):
        self.record("preflight", dict(recoveryPlanSha256=self.pins["recoveryPlan"],
                                      authorizationSha256=self.pins["authorization"]))
        self.record("intent", dict(priorIntentId=self.plan["intentId"], receipt=self.folder + "/cliReceipt.json"))
        self.reload()
        item = self.item
        bound = daily.cli_binding(self.manifest, item, self.intent, self.run)
        run = dict(runId=self.run, runAttempt=1, kind=item["kind"])
        self.record("dispatch", bound)
        path = work / self.folder / item["fileName"]
        path.parent.mkdir()
        writer.durable(path, raw)

        def admit():
            self.reload()
            self.current()
            self.record("start", run)

        target = self.root / self.folder / item["fileName"]
        process = writer.OfflineProcess(path, item, target, bound, secrets.token_hex(32), admit)
        try:
            self.record("credential", run)
            self.reload()
            self.current()
            self.record("permit", run)
            receipt = writer.simulate_cli(path, item, bound, process)
            event = self.record("cliReceipt", receipt)
        finally:
            process.credential = None
            if "credential" in self.reload()["facts"]:
                self.record("revoked", run)
        if daily.cli_outcome(receipt, bound) != "success":
            return
        daily.archive(self.root, self.folder, item)
        registration = daily.registered(self.root, self.folder, bound)
        self.record("acceptance", dict(runId=self.run, cliSha256=event["evidence"]["sha256"],
                                       registrationSha256=registration, archiveSha256=item["sha256"]))
        if not writer.indexed(target.parent, item):
            self.record("pending", dict(index="unavailable"))
            return
        observed = self.observe()
        self.record("observation", observed)
        for stage, fact in daily.conclusions(observed, self.pins["evidence"]).items():
            self.record(stage, fact)

    def observe(self):
        raw = daily.archive(self.root, self.folder, self.item)
        observed = log.observation(self.item, raw, self.manifest, self.attempts, self.state)
        check = self.docs["evidence"]["checks"]["packages"][self.item["packageId"]]
        require(check["dllSha256"] == observed["dllSha256"] and check["main"] == observed["mainSha256"]
                and check[self.item["kind"]] == observed["downloadSha256"], "recover.readback")
        return observed

    def result(self, start=0):
        view = writer.subset(self.inputs, VIEW) | dict(recoveryLedger=encode(self.ledger))
        pins = writer.subset(self.pins, VIEW) | dict(recoveryLedger=digest(view["recoveryLedger"]))
        report = inspect(view, pins, roots=dict(ledger=self.state, evidence=self.roots["evidence"]),
                         item=daily.key(self.item))
        return report | dict(bindings=dict(self.pins), events=self.ledger["events"][start:], writeOperations=True)


def publish(inputs, pins, *, roots, work, state, item):
    """显式核准的单件恢复。复用日常原件验证和隔离进程边界，不调用日常批次循环。"""
    try:
        if isinstance(inputs, dict) and ("continuation" in inputs or "recoveryLedger" in inputs):
            return _continue(inputs, pins, roots, work, state, item, "resume-recovery")
        docs = checked_inputs(inputs, pins, required=REQUIRED)
        for role in ("recoveryPlan", "reconciliation", "authorization", "approval"):
            require(inputs[role] == encode(docs[role]), "recover." + role)
        writer.validate(writer.subset(inputs, writer.REQUIRED), writer.subset(pins, writer.REQUIRED),
                        roots, state, "recover")
        with writer.exclusive(state):
            view = VIEW | {"reconciliation"}
            report = prepare(writer.subset(inputs, view), writer.subset(pins, view),
                             roots=dict(ledger=state, evidence=roots["evidence"]), item=item)
            require(report["recoveryPlanSha256"] == pins["recoveryPlan"], "recover.plan")
            row = docs["manifest"]["packages"][report["simulatedPrefix"]]
            log.permission(docs["manifest"], pins, docs["approval"], docs["authorization"],
                           docs["recoveryPlan"], row, daily.now())
            writer.local_proof(inputs, pins, docs, roots)
            job = Recovery(inputs, pins, roots, state, docs, row, report["attempts"])
            raw = job.current()
            writer.reserve(work, roots | dict(ledger=state, recovery=job.root))
            job.root.mkdir(mode=0o700)
            writer.sync(job.root.parent)
            try:
                job.execute(work, raw)
            except (Blocked, VerificationError, OSError) as error:
                result = job.result()
                detail = str(error) if isinstance(error, Blocked) else type(error).__name__
                result.update(blocked=True, blockers=["RECOVERY_INTERRUPTED", detail])
            else:
                result = job.result()
            writer.durable(work / ("failure.json" if result["blocked"] else "result.json"), encode(result))
            return result
    except (OSError, KeyError, TypeError, IndexError, AttributeError, BadZipFile, ET.ParseError, VerificationError) as error:
        raise Blocked("隔离恢复未完成或落盘状态不明，保留原件，禁止重试") from error


def verify(inputs, pins, *, roots, work, item, scope):
    """只核已受理恢复件。别存隔离回执，不追加日常账本或恢复账本。"""
    require(scope == "isolated", "recover.verify.scope")
    valid(isinstance(roots, dict) and "ledger" in roots, "recover.verify.ledger")
    state = roots["ledger"]
    try:
        return _continue(inputs, pins, {k: v for k, v in roots.items() if k != "ledger"},
                         work, state, item, "verify-recovery")
    except (OSError, KeyError, TypeError, IndexError, AttributeError, BadZipFile, ET.ParseError, VerificationError) as error:
        raise Blocked("隔离恢复续验未完成，保留现场") from error


def _continue(inputs, pins, roots, work, state, item, action):
    """两次明确调用，分别核准分存和补记。即使无恢复账本也不能回落至派发路径。"""
    resume = action == "resume-recovery"
    extra = {"continuation"} if resume else set()
    docs = checked_inputs(inputs, pins, required=VERIFY | extra)
    roles = writer.REQUIRED | extra
    writer.validate(writer.subset(inputs, roles), writer.subset(pins, roles),
                    roots, state, "publish" if resume else "verify")
    with writer.exclusive(state):
        view = VIEW | {"recoveryLedger"}
        report = inspect(writer.subset(inputs, view), writer.subset(pins, view),
                         roots=dict(ledger=state, evidence=roots["evidence"]), item=item)
        recovered = report["recoveryAttempt"]
        require("acceptance" in recovered["facts"], "recover.accepted")
        row = docs["manifest"]["packages"][recovered["sequence"] - 1]
        job = Recovery(inputs, pins, roots, state, docs, row, report["attempts"])
        writer.local_proof(inputs, pins, docs, roots)
        job.current(action)
        job.observed = job.observe()
        now = daily.now()
        proof = docs.get("continuation") if resume else log.continuation(
            docs["authorization"], job.observed, now, pins["evidence"])
        log.check_continuation(job.manifest, pins, docs["approval"], job.plan, row, job.accepted, proof,
                               job.observed, now, docs["policy"])
        if not resume:
            require(not report["recoveryClosed"], "recover.verify.closed")
            writer.reserve(work, roots | dict(ledger=state, recovery=job.root))
            writer.durable(work / "continuation.json", encode(proof))
            return report | dict(bindings=dict(pins), blocked=False, blockers=[], writeOperations=True,
                                 nextAction="publish", continuation=proof, continuationSha256=digest(encode(proof)))
        writer.reserve(work, roots | dict(ledger=state, recovery=job.root))
        for stage in daily.VERIFY:
            if stage not in recovered["facts"]:
                job.current(action)
                job.record(stage, job.observed if stage == "observation" else proof[stage])
        result = job.result(len(recovered["events"]))
        writer.durable(work / "result.json", encode(result))
        return result
