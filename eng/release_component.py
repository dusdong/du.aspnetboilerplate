"""普通日志补丁的隔离入口。固定装载原候选、单件许可和替身，无真实发送通道。"""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
from types import SimpleNamespace
from uuid import uuid4
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

import release_component_evidence as evidence
import release_daily as daily
import release_local as local
import release_progress as progress
import release_publish as publisher
from release_contract import API_VERSION, Blocked, checked_inputs, encode
from release_mapping import SHA, digest, fields, match, read, relative, require
from verify import VerificationError

TOOLS = daily.DAILY_TOOLS | {"eng/release_component.py", "eng/release_component_evidence.py",
                            "eng/r5_webhook_hosted.json", "eng/r5_standalone_mapper_hosted.json"}
SEND = ("send", "audit")
VERIFY = ("verify", "wait", "observe", "consume", "audit")
APPEND = ("append", "close")
ACTIONS = ("send", *VERIFY, *APPEND)
ERRORS = (Blocked, VerificationError, ValueError, OSError, KeyError, TypeError, IndexError,
          AttributeError, BadZipFile, ET.ParseError, OverflowError, RecursionError)
WORKFLOW = ".github/workflows/publish-next-major-preview.yml"
# 只绑定此次隔离对照的身份和权限，工作流变化须另审。
IDENTITY = dict(repository=daily.oidc.REPO, publisher=daily.PUBLISHER, environment="nuget-r5",
                subject="repo:" + daily.oidc.REPO + ":environment:nuget-r5", permissions=["contents:read", "id-token:write"],
                workflow=WORKFLOW, login="8d196754b4036150537f80ac539e15c2f1028841",
                workflowSha256="2ebe65b58f0b7cd309db9ed934866612800f12eb211e379ed497a51ad2e954e2",
                destination=daily.oidc.NUGET_SOURCE, trust="offline-pinned", exclusive=True, inFlight=0)
WINDOW = "schemaVersion registrationSha256 validFrom validUntil exclusiveUntil"


def load(entry, batch, runs, home):
    """批号和两份独立摘要确定输入。候选目录仅取锁和读取，不在其中登记新许可。"""
    source = Path(__file__).resolve().parents[1]
    daily.directories(dict(runs=runs, source=source, home=home))
    base = runs / batch
    review = evidence.original(base, "review.json", entry["reviewSha256"])
    locator = evidence.original(base, "request.json")
    request = evidence.original(runs / "release-inputs", locator["request"], entry["requestSha256"])
    require(review["batchId"] == batch and review["scope"] == "isolated"
            and batch == "local-" + locator["planSha256"], "component.batch")
    roots = dict(source=source, candidate=base / "build", evidence=base / "verify")
    for role in ("baseline", "feed"):
        roots[role] = runs / relative(request["roots"][role], role)
    inputs = {k: read(runs, v["path"], k) for k, v in request["roles"].items()}
    inputs.update(plan=read(base, "plan.json", "plan"), candidate=read(base, "build/candidate.json", "candidate"),
                  manifest=read(base, "verify/" + batch + "-manifest.json", "manifest"),
                  evidence=read(base, "verify/evidence/preflight.json", "evidence"))
    pins = review["bindings"] | dict(manifest=review["manifestSha256"], evidence=review["preflightSha256"])
    daily.same({k: v["sha256"] for k, v in request["roles"].items()},
               publisher.subset(pins, local.ROLES), "component.inputs")
    return inputs, pins, roots


def leaf(docs):
    main, symbol = docs["manifest"]["packages"]
    prior, debug = docs["plan"]["reuse"]
    require(main["packageId"] == symbol["packageId"] == local.LOG and prior["packageId"] == local.CORE
            and prior["kind"] == "main" and daily.key(debug) == daily.key(prior) | dict(kind="symbols")
            and main["prerequisites"] == [daily.key(prior)] and symbol["mainPackage"] == daily.key(main)
            and all(i["reason"] == "requested" for i in docs["plan"]["upload"])
            and all(i["reason"] == "verified-baseline" for i in (prior, debug))
            and docs["plan"]["checks"]["scenarios"] == [dict(id="consumer", framework="net10.0",
                packages=[local.LOG], assertions=["restore", "build", "load", "invoke"])], "component.leaf")


def row(docs, item):
    candidate = docs["candidate"]["packages"][item["sequence"] - 1]
    require(candidate["path"] == ("feed/" if item["kind"] == "main" else "symbols/") + item["fileName"],
            "candidate.path")
    return daily.scope(item) | dict(path=candidate["path"], bytes=item["bytes"],
                                    prerequisites=item["prerequisites"])


def occupancy(root, item):
    """模拟精确归档和同版 PDB 查询。其他状态一律不视为空位。"""
    paths = [root / item["fileName"]]
    if item["kind"] == "symbols":
        paths.append(root / (item["pdb"]["guid"] + ".pdb"))
    return tuple(200 if os.path.lexists(path) else 404 for path in paths)


def snapshot(ledger):
    return digest(encode(ledger.data)) if ledger.data["events"] else None


class Component:
    def __init__(self, directory, runs, registration_sha256, answer_sha256, batch, diagnose):
        self.home, self.runs = directory, runs
        self.registration = registration_sha256
        self.answer_pin = answer_sha256
        self.batch = match(batch, "local-" + SHA, "batch")
        self.state = directory / batch
        self.entry = evidence.original(directory, "registration.json", registration_sha256)
        fields(self.entry, "schemaVersion batchId target tools directorySha256 runsSha256 requestSha256 reviewSha256 "
               "source allowEquivalent identity", "registration")
        daily.same(self.entry["identity"], IDENTITY, "identity")
        for pin in self.entry["tools"].values():
            match(pin, SHA, "tool.sha256")
        require(type(self.entry["schemaVersion"]) is int and self.entry["target"] == "isolated" and self.entry["batchId"] == batch
                and self.entry["directorySha256"] == digest(bytes(directory))
                and self.entry["runsSha256"] == digest(bytes(runs)) and self.entry["tools"].keys() == TOOLS
                and self.entry["schemaVersion"] == API_VERSION, "registration")
        inputs, pins, self.roots = load(self.entry, batch, runs, directory)
        self.inputs, self.pins = dict(inputs), dict(pins)
        daily.directories(self.roots | dict(ledger=self.state))
        self.docs = checked_inputs(self.inputs, self.pins, required=publisher.FROZEN | {"evidence"})
        self.manifest = progress.frozen(self.docs, self.pins)
        require(self.manifest["batchId"] == self.batch and len(self.manifest["packages"]) == 2 and self.docs["toolchain"]["dotnet"] == daily.oidc.SDK,
                "registration.identity")
        leaf(self.docs)
        self.items = self.manifest["packages"]
        self.approval = daily.binding(self.manifest, self.pins) | dict(preflightSha256=self.pins["evidence"],
                                tools=publisher.subset(self.entry["tools"], daily.DAILY_TOOLS))
        self.inputs["approval"] = encode(self.approval)
        self.pins["approval"] = digest(self.inputs["approval"])
        self.docs["approval"] = self.approval
        self.answer_file = "diagnose.json" if diagnose else "answer.json"
        self.answer = evidence.original(directory, self.answer_file, answer_sha256)
        fields(self.answer, WINDOW + (" action" if diagnose else " diagnosticSha256 items"), "answer")
        require(type(self.answer["schemaVersion"]) is int and self.answer["schemaVersion"] == API_VERSION
                and self.answer["registrationSha256"] == self.registration, "answer.registration")
        self.start = self.answer["validFrom"]
        self.until = min(self.answer["validUntil"], self.answer["exclusiveUntil"])
        for key in ("validFrom", "validUntil", "exclusiveUntil"):
            daily.timestamp(self.answer[key])
        self.last = self.manifest["createdAt"]
        if diagnose:
            require(self.answer["action"] == "diagnose", "diagnose")
        else:
            require(isinstance(self.answer["items"], list) and len(self.answer["items"]) == 2, "answer.rows")
            for item, approved in zip(self.items, self.answer["items"]):
                details = publisher.subset(approved, ("actions", "seconds", "rounds", "skipDiagnostic"))
                daily.same(approved, row(self.docs, item) | details, "answer.item")
                require(isinstance(approved["actions"], list)
                        and len(set(approved["actions"])) == len(approved["actions"])
                        and set(approved["actions"]) <= set(ACTIONS)
                        and type(approved["skipDiagnostic"]) is bool
                        and all(type(approved[k]) is int and approved[k] > 0 for k in ("seconds", "rounds")),
                        "answer.actions")
        self.binding = dict(schemaVersion=1, registrationSha256=self.registration,
                            answerSha256=self.answer_pin, bindings=self.pins)
        self.wrote = False
        self.reason = None

    def check(self, condition, reason):
        if not condition:
            self.reason = reason
            raise Blocked(reason)

    def source(self):
        self.check(self.entry["source"] == "isolated-audit-A", "NO_AUDIT_SOURCE")
        self.check(self.home.resolve() == self.home and self.state.resolve() == self.state, "DIRECTORY_CHANGED")
        workflow = self.roots["source"] / WORKFLOW
        self.check(workflow.resolve() == workflow and digest(workflow.read_bytes()) == IDENTITY["workflowSha256"],
                   "WORKFLOW_CHANGED")
        for name, pin in self.entry["tools"].items():
            self.check(digest(read(self.roots["source"], name, "tool")) == pin, "TOOL_CHANGED")
        self.check(load(self.entry, self.batch, self.runs, self.home) == (publisher.subset(self.inputs, publisher.FROZEN | {"evidence"}),
                   publisher.subset(self.pins, publisher.FROZEN | {"evidence"}), self.roots), "INPUT_CHANGED")
        evidence.original(self.home, "registration.json", self.registration)
        evidence.original(self.home, self.answer_file, self.answer_pin)

    def current(self):
        self.check(not os.getenv("DU_RELEASE_DISABLE_COMPONENT"), "DISABLED")
        self.check(not any(os.path.lexists(self.home / name) for name in ("revoked", "conflict", "disabled")),
                   "REVOKED_OR_CONFLICT")
        for path, fd in publisher._locks.get():
            self.check(path.resolve() == path and os.path.samestat(path.stat(), os.fstat(fd)), "LOCK_CHANGED")
        self.source()
        self.check(os.access(self.home, os.W_OK | os.R_OK | os.X_OK), "NO_AUDIT_SOURCE")
        at = daily.now()
        self.check(at >= self.last and self.start <= at < self.until, "WINDOW")
        self.last = at

    def local(self):
        self.reason = "LOCAL_EVIDENCE"
        publisher.local_proof(self.inputs, self.pins, self.docs, self.roots)
        result = evidence.cold(self.docs, self.roots)
        self.reason = None
        return result

    def book(self, item=None, action="publish"):
        docs, pins = dict(self.docs), dict(self.pins)
        if item:
            # 从本行原文投影旧事件格式。行级动作始终由 guard 在实际边界重核。
            auth = daily.binding(self.manifest, pins) | dict(approvalSha256=pins["approval"],
                action=action, items=[daily.scope(item)], validFrom=self.start, validUntil=self.until)
            docs["authorization"] = auth
            pins["authorization"] = digest(encode(auth))
        return publisher.Ledger(docs, pins, self.state)

    @contextmanager
    def locked(self, snapshot_before):
        self.current()
        batch_root = self.roots["candidate"].parent
        with publisher.exclusive(batch_root), publisher.exclusive(self.state):
            self.current()
            self.check(snapshot(self.book()) == snapshot_before, "LEDGER_CHANGED")
            yield

    def diagnose(self):
        with self.locked(None):
            self.local()
            self.current()
            directory = self.home / "diagnostic"
            directory.mkdir(mode=0o700)
            self.wrote = True
            start = daily.now()
            process = SimpleNamespace(credential=secrets.token_hex(32))
            subject = dict(role="diagnostic", batchId=self.batch, registrationSha256=self.registration,
                           workflowCommit=self.manifest["source"]["executionCommit"], runId=str(uuid4().int),
                           attempt=1, job="isolated-diagnostic", startedAt=start, completedAt=daily.now())
            process.credential = None
            audit = evidence.capture(directory, subject, process)
            evidence.audit(directory, subject, audit, daily.now())
            self.current()
            pin = evidence.save(directory, "receipt.json", self.binding | dict(subject=subject, auditSha256=audit,
                                                                              uploads=0))
            return dict(diagnosticSha256=pin, blocked=False, writeOperations=True, uploads=0)

    def diagnostic(self, at=None):
        """发送前核当前诊断。复读闭合事件时，只按原上传启动时点核其适用性。"""
        self.reason = "DIAGNOSTIC_REQUIRED"
        root = self.home / "diagnostic"
        prior = evidence.original(root, "receipt.json", self.answer["diagnosticSha256"])
        grant = evidence.original(self.home, "diagnose.json", prior["answerSha256"])
        fields(grant, WINDOW + " action", "diagnostic")
        subject = prior["subject"]
        expected = dict(role="diagnostic", batchId=self.batch, registrationSha256=self.registration,
                        workflowCommit=self.manifest["source"]["executionCommit"], attempt=1,
                        job="isolated-diagnostic", runId=match(subject["runId"], "[1-9][0-9]*", "diagnostic"),
                        startedAt=subject["startedAt"], completedAt=subject["completedAt"])
        daily.same(prior, self.binding | dict(subject=expected, auditSha256=prior["auditSha256"],
                                              answerSha256=digest(encode(grant)), uploads=0), "diagnostic")
        when = daily.now() if at is None else at
        audit = evidence.audit(root, subject, prior["auditSha256"], when)
        age = daily.timestamp(when) - daily.timestamp(audit["observedAt"])
        require(grant["action"] == "diagnose" and grant["registrationSha256"] == self.registration
                and grant["validFrom"] <= subject["startedAt"]
                and audit["observedAt"] < min(grant["validUntil"], grant["exclusiveUntil"])
                and self.entry["allowEquivalent"] is True, "diagnostic.equivalent")
        self.check(0 <= age.total_seconds() <= self.docs["policy"]["maxEvidenceAgeSeconds"], "DIAGNOSTIC_EXPIRED")
        self.reason = None
        return audit

    def permission(self, item, *actions):
        approved = self.answer["items"][item["sequence"] - 1]
        self.check(set(actions) <= set(approved["actions"]), "NOT_APPROVED")
        self.check(approved["skipDiagnostic"], "DIAGNOSTIC_REQUIRED")
        return approved

    def send_permission(self, item):
        self.permission(item, *SEND)
        self.diagnostic()

    def continuation(self, item, attempt, *, append_only=False):
        """检查本次续验实际需要的许可及已有的证明边界。不能用旧建议重开缺口。"""
        self.diagnostic()
        approved = self.permission(item, *VERIFY)
        kind = item["kind"]
        work = self.home / kind
        wait_dir = self.home / (kind + "-wait")
        proof_dir = self.home / (kind + "-proof")
        pair = os.path.lexists(proof_dir), os.path.lexists(work / "proof.json")
        recorded = "observation" in attempt["facts"]
        if recorded or any(pair):
            self.check(all(pair) and (proof_dir / "continuation.json").is_file()
                       and (wait_dir / "index.json").is_file(), "PROOF_ORPHAN")
            self.reason = "PROOF_ORPHAN"
            ref = evidence.original(work, "proof.json")
            evidence.original(proof_dir, "continuation.json", match(ref["sha256"], SHA, "proof"))
            self.reason = None
        if os.path.lexists(wait_dir):
            self.check((wait_dir / "index.json").is_file(), "WAIT_ORPHAN")
        if append_only:
            self.check(all(pair), "PROOF_REQUIRED")
        if all(pair):
            self.permission(item, *APPEND)
        return approved

    def check_start(self):
        daily.same(evidence.original(self.home, "component-start.json"), self.binding, "component.start")

    def send(self, item):
        index = item["sequence"] - 1
        self.send_permission(item)
        before = self.book()
        self.check(len(before.attempts) == index, "INSPECT_OR_RESUME")
        with self.locked(snapshot(before)):
            self.diagnostic()
            self.check(not os.path.lexists(self.home / (item["kind"] + "-audit.json"))
                       and not os.path.lexists(self.home / (item["kind"] + "-acceptance.json")), "INSPECT_OR_RESUME")
            self.local()
            if index:
                self.check_start()
                self.closed(self.items[0], before.attempts[0])
            else:
                self.check(not any(os.path.lexists(self.home / name) for name in
                    ("component-start.json", "main", "symbols", "main-wait", "main-proof")), "INSPECT_OR_RESUME")
            ledger = self.book(item)
            work = self.home / item["kind"]
            raw = publisher.check_current(ledger.docs, ledger.pins, self.roots, item, "publish")

            def guard(stage):
                ledger.reload()
                if index:
                    self.closed(self.items[0], ledger.attempts[0])
                self.diagnostic()
                if stage in ("dispatch", "credential", "start"):
                    publisher.check_current(ledger.docs, ledger.pins, self.roots, item, "publish")
                self.check(occupancy(self.home, item) == ((404, 404) if index else (404,)), "OCCUPIED")
                if stage != "prepare":
                    self.check_start()
                self.current()

            guard("prepare")
            self.wrote = True
            if not index:
                evidence.save(self.home, "component-start.json", self.binding)
            local.reserve(work, self.roots | dict(ledger=self.state))
            audit = None

            def disposed(process):
                nonlocal audit
                ledger.reload()
                subject = evidence.upload(ledger.attempts[-1], self.manifest)
                try:
                    audit = evidence.capture(work, subject, process)
                    if audit:
                        evidence.save(self.home, item["kind"] + "-audit.json", dict(subject=subject, sha256=audit))
                except ERRORS:
                    # 采集失败不能抹去 CLI 与本地服务已返回的受理。另存未知，关闭时强制核原件。
                    audit = None

            ok = publisher.dispatch(ledger, self.roots, work, item, raw, guard=guard, disposed=disposed)
            self.check(ok, "INSPECT_ORIGINAL")
            # 先固定单调时钟，再核原账和受理。缺该起点的中断不得换根重发或刷新预算。
            tick, at = publisher.monotonic_ns(), daily.now()
            verify = self.book(item, "verify")
            identity = publisher._identity(verify, item, verify.attempts[-1])
            pin = evidence.save(work, "accepted.json", dict(identity=identity, at=at, tick=tick, auditSha256=audit))
            evidence.save(self.home, item["kind"] + "-acceptance.json", dict(sha256=pin))

    def acceptance(self, item, attempt):
        self.check_start()
        kind = item["kind"]
        book = self.book(item, "verify")
        accepted = publisher.accepted_event(attempt)
        events = book.data["events"]
        ledger = book.data | dict(events=events[:events.index(accepted) + 1])
        identity = publisher._identity(book, item, attempt) | dict(ledgerSha256=digest(encode(ledger)))
        ref = evidence.original(self.home, kind + "-acceptance.json")
        fields(ref, "sha256", "acceptance")
        record = evidence.original(self.home / kind, "accepted.json", match(ref["sha256"], SHA, "acceptance"))
        daily.same(record, dict(identity=identity, at=record["at"], tick=record["tick"],
                                auditSha256=record["auditSha256"]), "acceptance.binding")
        require(accepted["at"] <= record["at"] <= daily.now() and type(record["tick"]) is int,
                "acceptance.time")
        expected = self.book(item).docs["authorization"]
        daily.same(attempt["facts"]["preflight"], dict(approval=self.approval, authorization=expected), "grant")
        return record

    def disposition(self, item, attempt, accepted):
        self.reason = "AUDIT_MISSING"
        subject = evidence.upload(attempt, self.manifest)
        require(subject["runId"] != evidence.original(self.home / "diagnostic", "receipt.json",
                self.answer["diagnosticSha256"])["subject"]["runId"], "audit.run")
        daily.same(evidence.original(self.home, item["kind"] + "-audit.json"),
                   dict(subject=subject, sha256=accepted["auditSha256"]), "audit.reference")
        audit = evidence.audit(self.home / item["kind"], subject, accepted["auditSha256"], daily.now())
        require(audit["observedAt"] <= accepted["at"], "audit.late")
        self.reason = None
        return audit

    def reports(self, item, attempt):
        """重算单件交付、实载及独立处置依据。既有隔离 closure 值本身不给后件准入。"""
        kind = item["kind"]
        work = self.home / kind
        accepted = self.acceptance(item, attempt)
        audit = self.disposition(item, attempt, accepted)
        approved = self.answer["items"][item["sequence"] - 1]
        wait = evidence.observations(self.home, kind, accepted, approved, self.until)
        reference = evidence.original(work, "proof.json")
        proof = evidence.original(self.home / (kind + "-proof"), "continuation.json", reference["sha256"])
        daily.same(reference, dict(sha256=digest(encode(proof)), acceptedSha256=digest(encode(accepted)),
                                   indexSha256=wait["wait"]["indexSha256"],
                                   checks=dict(index=True, servicePdb=True) if kind == "symbols" else dict(index=True)),
                   "proof")
        daily.same(proof["authorization"], self.book(item, "verify").docs["authorization"], "proof.scope")
        at = daily.now()
        progress.check_continuation(self.manifest, self.pins, self.approval, item, publisher.accepted_event(attempt),
                                    proof["observed"], proof, at)
        raw = daily.archive(self.state, attempt["directory"], item)
        main = self.items[0]
        primary = self.book().attempts[0]
        observed = daily.observation(item, raw, daily.archive(self.state, primary["directory"], main),
                                     "lib/net10.0/" + item["packageId"].removeprefix("Du.") + ".dll")
        daily.same(proof["observed"], observed, "observation")
        if "observation" in attempt["facts"]:
            daily.same(attempt["facts"]["observation"]["continuation"], proof, "proof.observation")
        report = dict(binding=self.binding, item=daily.scope(item), intentId=attempt["intentId"],
                      accepted=accepted, proof=reference, observed=observed,
                      run=attempt["facts"]["dispatch"], publicSignature="unchecked", remoteSources="unchecked")
        consumption = dict(preflightSha256=self.pins["evidence"], local=evidence.cold(self.docs, self.roots),
                           mainSha256=main["sha256"], publicConsumption="unchecked")
        if kind == "symbols":
            consumption["reuse"] = digest(read(self.home, "main/consumer.json", "reuse"))
        close = dict(target="isolated", reportSha256=digest(encode(report)), consumerSha256=digest(encode(consumption)),
                     audit=audit, externalWrites=False, changed=[item["fileName"]])
        return dict(report=report, consumer=consumption, close=close), proof

    def closed(self, item, attempt):
        self.check("closure" in attempt["facts"], "NOT_CLOSED")
        self.permission(item, *ACTIONS)
        start = next(e for e in attempt["events"] if e["stage"] == "start")
        self.diagnostic(start["at"])
        reports, _ = self.reports(item, attempt)
        for name, expected in reports.items():
            daily.same(evidence.original(self.home / item["kind"], name + ".json"), expected, name)
        return reports

    def complete(self, item, *, append_only=False):
        """不含派发分支。首验和显式重入均只处理指定件。"""
        kind = item["kind"]
        work = self.home / kind
        wait_dir = self.home / (kind + "-wait")
        proof_dir = self.home / (kind + "-proof")
        ledger = self.book(item)
        i = item["sequence"] - 1
        self.check(len(ledger.attempts) > i, "NO_INTENT")
        attempt = ledger.attempts[i]
        self.check("acceptance" in attempt["facts"], "INSPECT_ORIGINAL")
        if "closure" in attempt["facts"]:
            self.closed(item, attempt)
            return
        self.check(len(ledger.attempts) == i + 1, "LEDGER_CHANGED")
        approved = self.continuation(item, attempt, append_only=append_only)
        accepted = self.acceptance(item, attempt)
        self.disposition(item, attempt, accepted)
        before = snapshot(ledger)
        view = self.book(item, "verify")
        inputs = self.inputs | dict(authorization=encode(view.docs["authorization"]))
        roots = self.roots | dict(ledger=self.state)
        budget = publisher._Budget(view.docs["authorization"], accepted["at"], accepted["tick"], approved["seconds"])

        def guard(stage):
            ledger.reload()
            if i:
                self.closed(self.items[0], ledger.attempts[0])
            daily.same(self.acceptance(item, ledger.attempts[i]), accepted, "acceptance.changed")
            self.disposition(item, ledger.attempts[i], accepted)
            self.current()
            self.diagnostic()
            budget.check()
            # 单调时钟跨重启不一定连续，UTC 也只允许缩短预算。
            self.check((daily.timestamp(budget.at) - daily.timestamp(accepted["at"])).total_seconds()
                       < approved["seconds"], "WAIT_EXPIRED")

        guard("start")
        if not os.path.lexists(wait_dir):
            self.check(accepted["identity"]["ledgerSha256"] == before and not os.path.lexists(proof_dir)
                       and not os.path.lexists(work / "proof.json"), "WAIT_ORPHAN")
            self.wrote = True
            wait = publisher.wait_for_index(inputs, view.pins, roots=roots, work=wait_dir, scope="isolated",
                wait_seconds=approved["seconds"], max_rounds=approved["rounds"], ledger_sha256=before,
                started_ns=accepted["tick"], started_at=accepted["at"], guard=guard)
            self.check(not wait["blocked"], self.reason or "WAIT_STOPPED")
        wait = evidence.observations(self.home, kind, accepted, approved, self.until, inspect=True)
        self.check(not wait["blocked"], "WAIT_STOPPED")
        with self.locked(before):
            guard("locked")
            if not os.path.lexists(proof_dir):
                self.check(not os.path.lexists(work / "proof.json") and before == accepted["identity"]["ledgerSha256"],
                           "PROOF_ORPHAN")
                self.wrote = True
                verified = publisher.verify(inputs, view.pins, roots=roots, work=proof_dir,
                                             scope="isolated", wait=wait, guard=guard)
                guard("reference")
                evidence.save(work, "proof.json", dict(sha256=verified["continuationSha256"],
                    acceptedSha256=digest(encode(accepted)), indexSha256=wait["wait"]["indexSha256"],
                    checks=verified["checks"]))
            self.permission(item, *APPEND)
            self.local()
            reports, proof = self.reports(item, attempt)
            age = daily.timestamp(daily.now()) - daily.timestamp(proof["observedAt"])
            require(0 <= age.total_seconds() <= self.docs["policy"]["maxEvidenceAgeSeconds"], "proof.age")
            for name, doc in reports.items():
                path = name + ".json"
                if not os.path.lexists(work / path):
                    self.check("observation" not in attempt["facts"], "REPORT_MISSING")
                    guard(name)
                    self.wrote = True
                    evidence.save(work, path, doc)
                daily.same(evidence.original(work, path), doc, name)

            def append(stage):
                if stage == "closure":
                    self.local()
                    current, _ = self.reports(item, ledger.attempts[i])
                    for name, expected in current.items():
                        daily.same(evidence.original(work, name + ".json"), expected, name)
                guard(stage)

            facts = dict(observation=dict(observed=proof["observed"], continuation=proof),
                         **daily.conclusions(proof["observed"], self.pins["evidence"]))
            self.wrote = True
            publisher.append_verified(ledger, item, facts, guard=append)
            self.closed(item, ledger.attempts[i])

    def execute(self, action, interrupt):
        self.current()
        if action == "diagnose":
            return self.diagnose()
        if action == "run":
            self.send(self.items[0])
            self.check(not interrupt, "INTERRUPTED_AFTER_ACCEPTANCE")
            self.complete(self.items[0])
        if action in ("run", "symbols"):
            # 单件已经返回。独立复读原进度和关闭材料，准入仍由后续写前及锁内复核决定。
            view = self.status()
            self.check(view["reviewCandidate"] == daily.scope(self.items[1]), view["reason"] or "NOT_CLOSED")
            self.send(self.items[1])
            self.complete(self.items[1])
        elif action in ("resume-main", "resume-symbols", "append-main", "append-symbols"):
            self.complete(self.items[0 if action.endswith("-main") else 1], append_only=action.startswith("append-"))
        else:
            self.check(False, "INVALID_ACTION")

    def status(self):
        ledger = self.book()
        pin = snapshot(ledger)
        roles = progress.VIEW | {"evidence"}
        raw, pins = publisher.subset(self.inputs, roles), publisher.subset(self.pins, roles)
        roots = dict(evidence=self.roots["evidence"])
        if pin:
            raw["ledger"], pins["ledger"], roots["ledger"] = encode(ledger.data), pin, self.state
        view = progress.status(raw, pins, roots=roots)
        result = dict(batchId=self.batch, manifestSha256=self.pins["manifest"], ledgerSha256=pin,
                      registrationSha256=self.registration, answerSha256=self.answer_pin,
                      executionCommit=self.manifest["source"]["executionCommit"], tools=self.entry["tools"],
                      simulatedPrefix=view["simulatedPrefix"], firstBlock=view["firstBlock"], items=[],
                      publicConsumption="unchecked", repositorySignature="unchecked", writeOperations=self.wrote,
                      validUntil=self.until, replies=1, identity=IDENTITY,
                      source="isolated-audit-A" if self.entry["source"] == "isolated-audit-A" else None,
                      remainingWindowSeconds=max(0, int((daily.timestamp(self.until)
                                                    - daily.timestamp(daily.now())).total_seconds())))
        problem = self.reason
        if not pin and os.path.lexists(self.home / "component-start.json"):
            problem = problem or "UNPROVEN_LEDGER"
        try:
            self.source()
            self.local()
            valid = True
        except ERRORS:
            valid = False
            problem = problem or self.reason or "UNPROVEN_INPUT"
        for i, item in enumerate(self.items):
            kind = item["kind"]
            attempt = view["attempts"][i] if i < len(view["attempts"]) else None
            facts = attempt["facts"] if attempt else {}
            events = attempt["events"] if attempt else []
            cost = {stage: int(stage in facts) for stage in ("preflight", "intent", "dispatch", "permit", "credential", "start")}
            cost.update(requests=len(facts["cliReceipt"]["requests"]) if "cliReceipt" in facts
                        else (None if "start" in facts else 0), humanSeconds=None, rounds=None, queries=None,
                        decisions=1, exchanges=int("credential" in facts), lockedQueries=None, waitElapsedNs=None)
            item_view = dict(item=daily.scope(item), intentId=attempt["intentId"] if attempt else None,
                runId=facts.get("dispatch", {}).get("runId"), accepted="acceptance" in facts,
                outcome=attempt.get("outcome") if attempt else None, closed=False, disposition=None, cost=cost,
                refs=[dict(path=self.batch + "/" + e["evidence"]["path"], sha256=e["evidence"]["sha256"])
                      for e in events], approved=self.answer["items"][i], consumption=None,
                requests=facts.get("cliReceipt", {}).get("requests"), missing=[], budget=None,
                status=events[-1]["status"] if events else "NOT_STARTED")
            result["items"].append(item_view)
            if "acceptance" not in facts:
                item_view["missing"] = ["acceptance"] if facts else ["intent"]
                if "revoked" in facts:
                    try:
                        subject = evidence.upload(attempt, self.manifest)
                        ref = evidence.original(self.home, kind + "-audit.json")
                        item_view["disposition"] = evidence.audit(self.home / kind, subject, ref["sha256"], daily.now())
                    except ERRORS:
                        item_view["missing"].append("audit")
                continue
            try:
                accepted = self.acceptance(item, attempt)
                approved = self.answer["items"][i]
                item_view["budget"] = dict(remainingRounds=approved["rounds"], remainingSeconds=None)
                if "closure" not in facts:
                    elapsed = max((daily.timestamp(daily.now()) - daily.timestamp(accepted["at"])).total_seconds(),
                                  (publisher.monotonic_ns() - accepted["tick"]) / 10**9)
                    item_view["budget"]["remainingSeconds"] = max(0, int(approved["seconds"] - elapsed))
                item_view["disposition"] = self.disposition(item, attempt, accepted)
                if os.path.lexists(self.home / (kind + "-wait")):
                    index = evidence.observations(self.home, kind, accepted, approved, self.until, inspect=True)["wait"]
                    cost.update(rounds=index["rounds"], queries=index["queries"], waitElapsedNs=index["elapsedNs"])
                    item_view["budget"]["remainingRounds"] -= index["rounds"]
                    item_view["wait"] = index["status"]
                    item_view["refs"].append(dict(path=kind + "-wait/index.json", sha256=index["indexSha256"]))
                    if index["status"] != "ready":
                        problem = problem or "WAIT_STOPPED"
                if "closure" in facts and valid and (not i or result["items"][0]["closed"]):
                    reports = self.closed(item, attempt)
                    cost["lockedQueries"] = len(reports["report"]["proof"]["checks"])
                    item_view["refs"].append(dict(path=kind + "-proof/continuation.json",
                                                  sha256=reports["report"]["proof"]["sha256"]))
                    item_view.update(closed=True, consumption=reports["consumer"], observed=reports["report"]["observed"])
                    item_view["refs"].extend(dict(path=kind + "/" + k + ".json", sha256=digest(encode(v)))
                                             for k, v in reports.items())
            except ERRORS:
                problem = problem or self.reason or "INCOMPLETE_EVIDENCE"
            if not item_view["disposition"]:
                item_view["missing"].append("audit")
            if not item_view["closed"]:
                item_view["missing"].extend([stage for stage in daily.VERIFY if stage not in facts] or ["closeEvidence"])
        ledger.reload()
        first = next((r for r in result["items"] if not r["closed"]), None)
        result["diagnosticCurrent"] = False
        try:
            result["diagnostic"] = self.diagnostic()
            result["diagnosticCurrent"] = True
        except ERRORS:
            if first:
                problem = problem or self.reason or "DIAGNOSTIC_REQUIRED"
        try:
            self.current()
        except ERRORS:
            # 写端首先检查停用、撤销、来源和窗口。读端同时看到多个缺口时按同一顺序报告。
            problem = self.reason or problem or "UNPROVEN_INPUT"
        if first and not problem:
            index = first["item"]["sequence"] - 1
            item = self.items[index]
            try:
                if first["accepted"]:
                    self.continuation(item, view["attempts"][index])
                    self.check(first["budget"]["remainingSeconds"] > 0, "WAIT_EXPIRED")
                    if os.path.lexists(self.home / item["kind"] / "proof.json"):
                        self.reports(item, view["attempts"][index])
                elif not first["intentId"]:
                    self.send_permission(item)
            except ERRORS:
                problem = self.reason or "INCOMPLETE_EVIDENCE"
        result["firstUnclosed"] = first["item"] if first else None
        result["blocked"] = bool(problem or first)
        result["reason"] = problem or (view["firstBlock"]["reason"] if view["firstBlock"] else None)
        result["nextAction"] = None
        if first:
            if problem == "NOT_APPROVED":
                result["nextAction"] = "request-approval"
            elif first["accepted"] and not problem:
                result["nextAction"] = "resume-" + first["item"]["kind"]
            elif first["intentId"] or problem:
                result["nextAction"] = "inspect"
            else:
                result["nextAction"] = "review-" + first["item"]["kind"]
        result["reviewCandidate"] = first["item"] if first and not problem and not first["intentId"] else None
        return result


def run(action, *, directory, runs, registration_sha256, answer_sha256, batch, interrupt_after_acceptance=False):
    """只返回白名单投影，任何输出均不授予权限。"""
    base = dict(schemaVersion=API_VERSION, target="isolated", verifiedPrefix=None, actionsAllowed=False,
                externalReads=False, externalWrites=False, writeOperations=False, blocked=True)
    try:
        match(registration_sha256, SHA, "registration")
        match(answer_sha256, SHA, "answer")
        daily.directories(dict(home=directory, runs=runs))
        job = Component(directory, runs, registration_sha256, answer_sha256, batch, action == "diagnose")
    except ERRORS:
        return base | dict(reason="UNPROVEN_REGISTRATION", nextAction="inspect")
    if action != "status":
        try:
            answer = job.execute(action, interrupt_after_acceptance)
            if answer:
                return base | answer
        except ERRORS:
            job.reason = job.reason or "INSPECT_ORIGINAL"
            if action == "diagnose":
                return base | dict(reason=job.reason, writeOperations=job.wrote)
    try:
        result = base | job.status()
        result["summary"] = [f"{r['item']['kind']} {r['item']['packageId']} {r['item']['version']} "
                             f"受理={r['accepted']} 隔离关闭={r['closed']} 缺项={','.join(r['missing']) or '无'}"
                             for r in result["items"]]
        return result
    except ERRORS:
        return base | dict(reason="UNPROVEN_LEDGER", nextAction="inspect", writeOperations=job.wrote)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("diagnose", "status", "run", "resume-main", "symbols", "resume-symbols",
                                        "append-main", "append-symbols"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--registration-sha256", required=True)
    parser.add_argument("--answer-sha256", required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--interrupt-after-acceptance", action="store_true")
    result = run(**vars(parser.parse_args()))
    print(encode(result).decode(), end="")
    return int(result["blocked"])


if __name__ == "__main__":
    raise SystemExit(main())
