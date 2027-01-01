"""第三版按冻结键复读。查证无写入，显式重跑仍交给原推送器。"""

from dataclasses import dataclass

import release_main_hosted as hosted
import release_main_push as push
from release_contract import API_VERSION, encode
from release_mapping import SHA, digest, fields, match, require, valid

_COMMON = "target publisher manifestSha256 batchId authorizationSha256 runId at event "
_FIELDS = {
    "open": "selected rerun",
    "inspection": "selected rerun stage",
    "wait": "sequence until",
    "exchange": "expiresAt",
    "blocked": "sequence prerequisites",
    "start": "sequence attempt packageId version kind sha256",
    "result": "sequence attempt started exitCode outcome requests httpCount retryAfter resumeAt",
    "stop": "outcome reason",
}


@dataclass(frozen=True)
class Review:
    """仅由独立验收读者从已核证据投影。新制件按原序号，复用件按原 ID。"""
    manifest_sha256: str
    evidence_sha256: str
    verified: tuple = ()
    conflicts: tuple = ()
    reuse_verified: tuple = ()
    reuse_conflicts: tuple = ()
    consumed: bool = False

    def check(self, scope):
        match(self.evidence_sha256, SHA, "review.evidence")
        push.Selection(self.manifest_sha256, (), self.verified, self.conflicts).check(scope)
        names = {p["packageId"] for p in scope["reuse"]}
        for values in (self.reuse_verified, self.reuse_conflicts):
            valid(isinstance(values, tuple) and all(isinstance(v, str) and v in names for v in values)
                  and len(set(values)) == len(values), "review.reuse")
        require(not set(self.reuse_verified).intersection(self.reuse_conflicts), "review.reuse")
        valid(type(self.consumed) is bool, "review.consumed")


def _number(value):
    return type(value) is int and value >= 0


def _result(row):
    outcome, requests = row["outcome"], row["requests"]
    valid(outcome in ("accepted", "unknown", "duplicate", "failed", "denied", "launch", *push.TRANSIENT)
          and row["started"] is (outcome != "launch") and isinstance(requests, list)
          and (type(row["exitCode"]) is int or row["exitCode"] is None)
          and _number(row["resumeAt"]) and (row["retryAfter"] is None or _number(row["retryAfter"])),
          "progress.result")
    for request in requests:
        fields(request, "phase status", "progress.request")
        code = request["status"]
        valid(request["phase"] in ("service-index", "package-push")
              and (code is None or _number(code) and 100 <= code <= 599), "progress.request")
    count = row["httpCount"]
    valid(count is None or _number(count) and count == len(requests) > 0
          and all(r["status"] for r in requests), "progress.count")
    if outcome == "accepted":
        codes = [r["status"] for r in requests if r["phase"] == "package-push"]
        require(count and row["exitCode"] == 0 and codes and codes[-1] in (201, 202)
                and all(c in (408, 429) or 500 <= c <= 599 for c in codes[:-1])
                and not any(r["status"] in (401, 403, 409) for r in requests), "progress.accepted")
    if outcome == "duplicate":
        require(any(r["status"] == 409 for r in requests), "progress.duplicate")
    if outcome == "launch":
        require(not requests and row["exitCode"] is None, "progress.launch")


def _replay(manifest, scope, rows):
    packages = manifest["packages"]
    indexes = {p["packageId"]: p["sequence"] for p in packages}
    attempts, runs, seen = [], [], set()
    blocked = {}
    binding = {k: scope[k] for k in ("target", "publisher", "manifestSha256", "batchId")}
    public = binding["target"] == push.PUBLIC
    pending, run, first_failure = None, None, None
    for index, row in enumerate(rows):
        event = row.get("event")
        valid(isinstance(event, str) and event in _FIELDS, "progress.event")
        fields(row, _COMMON + _FIELDS[event] + (" index executionCommit" if public else ""), "progress.event")
        require(all(row[k] == v for k, v in binding.items()), "progress.binding")
        valid(_number(row["at"]), "progress.at")
        if event in ("open", "inspection"):
            if run and run["stopped"] is None and first_failure is None:
                first_failure = pending or dict(runId=run["runId"], at=rows[index-1]["at"], evidence=index-1,
                                                outcome="interrupted", reason="missing-stop")
            run_id = match(row["runId"], r"[1-9][0-9]{0,19}" if public else "[0-9a-f]{32}", "progress.run")
            require(run_id not in seen, "progress.run")
            seen.add(run_id)
            valid(isinstance(row["selected"], (list, tuple)), "progress.selected")
            selected = tuple(row["selected"])
            push.Selection(scope["manifestSha256"], selected, rerun=row["rerun"]).check(scope)
            auth = match(row["authorizationSha256"], SHA, "progress.authorization")
            run = dict(runId=run_id, selected=list(selected), rerun=row["rerun"], authorizationSha256=auth,
                       opened=row["at"], stopped=None, outcome=None, reason=None)
            runs.append(run)
            first, last, pending, starts, closed = index, 0, None, {}, set()
        require(run and run["stopped"] is None and row["runId"] == run["runId"]
                and row["authorizationSha256"] == run["authorizationSha256"]
                and (index == first or row["at"] >= rows[index-1]["at"]), "progress.order")
        if public:
            require(_number(row["index"]) and row["index"] == index - first
                    and row["executionCommit"] == scope["executionCommit"], "progress.hosted")
        if event == "inspection":
            stage = row["stage"]
            require(public and stage in ("step-skipped", "step-missing", "events-missing", "log-unavailable"),
                    "progress.inspection")
            outcome = "notStarted" if stage == "step-skipped" else "unknown"
            run.update(opened=None, stopped=row["at"], outcome=outcome, reason=stage)
            if first_failure is None:
                first_failure = dict(runId=run_id, at=row["at"], evidence=index, outcome=outcome, reason=stage)
            continue
        if pending is not None:
            require(event in ("result", "stop"), "progress.missingResult")
        if "sequence" in row:
            n = row["sequence"]
            valid(_number(n) and n in run["selected"] and n >= last and n not in closed, "progress.sequence")
            item = packages[n-1]
            last = n
        if "attempt" in row:
            valid(_number(row["attempt"]) and row["attempt"] >= 1, "progress.attempt")
        if event == "start":
            push.daily.same({k: row[k] for k in scope["packages"][n-1]}, scope["packages"][n-1], "progress.key")
            require(row["attempt"] == starts.get(n, 0) + 1, "progress.attempt")
            starts[n] = row["attempt"]
            pending = dict(runId=run["runId"], sequence=n, attempt=row["attempt"], at=row["at"],
                           started=None, outcome="unknown", httpCount=None, evidence=index)
            attempts.append(pending)
        elif event == "result":
            require(pending and pending["sequence"] == n and pending["attempt"] == row["attempt"], "progress.result")
            _result(row)
            pending.update(started=row["started"], outcome=row["outcome"], httpCount=row["httpCount"],
                           result=index, finished=row["at"])
            if row["outcome"] not in push.TRANSIENT:
                closed.add(n)
            if row["outcome"] != "accepted" and first_failure is None:
                first_failure = pending
            pending = None
        elif event == "blocked":
            refs = row["prerequisites"]
            direct = [indexes.get(q["packageId"]) for q in item["prerequisites"]]
            valid(isinstance(refs, list) and refs and all(_number(i) and i in direct for i in refs)
                  and len(set(refs)) == len(refs), "progress.blocked")
            require(n not in starts, "progress.blocked")
            closed.add(n)
            blocked[n] = index
        elif event in ("exchange", "wait"):
            valid(_number(row["until" if event == "wait" else "expiresAt"]), "progress.time")
        elif event == "stop":
            valid(row["outcome"] in ("finished", "incomplete", "interrupted"), "progress.stop")
            if row["outcome"] == "interrupted":
                valid(row["reason"] in (*push.STOP_REASONS, "interrupted", "blocked"), "progress.reason")
                if first_failure is None:
                    first_failure = pending or dict(runId=run["runId"], at=row["at"], evidence=index,
                                                    outcome="interrupted", reason=row["reason"])
            else:
                require(pending is None and row["reason"] is None, "progress.stop")
            run.update(stopped=row["at"], outcome=row["outcome"], reason=row["reason"])
    if run and run["stopped"] is None and first_failure is None:
        first_failure = pending or dict(runId=run["runId"], at=rows[-1]["at"], evidence=len(rows)-1,
                                        outcome="interrupted", reason="missing-stop")
    return runs, attempts, blocked, first_failure


def _counts(attempts, uncertain):
    sent = [a for a in attempts if a["started"]]
    unknown = uncertain or any(a["started"] is None for a in attempts)
    distinct = len({a["sequence"] for a in sent})
    return dict(cliStarts=None if unknown else len(sent), confirmedStarts=len(sent),
                repeatedStarts=None if unknown else len(sent) - distinct,
                httpCount=None if unknown or any(a["httpCount"] is None for a in sent)
                else sum(a["httpCount"] for a in sent))


def status(raw, manifest_sha256, *, candidate, history, history_sha256, review=None):
    """只读全部原件。history 是已保全的事件，摘要按本批事件顺序独立固定。"""
    manifest = push.version.read_main(raw, manifest_sha256, candidate=candidate)
    scope = push.scope(manifest, manifest_sha256)
    rows = push.batch_history(history, manifest_sha256)
    require(digest(encode(rows)) == match(history_sha256, SHA, "progress.history"), "progress.history")
    runs, attempts, blocked, first_failure = _replay(manifest, scope, rows)
    tails = push.unobserved(rows) if scope["target"] == push.PUBLIC else {}
    uncertain = {n: run for run, remaining in tails.items() for n in remaining}
    last_event = {row["runId"]: index for index, row in enumerate(rows)}
    observed = {n: index for index, row in enumerate(rows) if row["event"] == "inspection" for n in row["selected"]}
    valid(review is None or isinstance(review, Review), "progress.review")
    if review is not None:
        review.check(scope)
    summary, reuse, ready, conflicts = [], [], set(), set()
    for item in manifest["reuse"]:
        name = item["packageId"]
        conflict = review and name in review.reuse_conflicts
        if conflict or any(p["packageId"] in conflicts for p in item["prerequisites"]):
            conflicts.add(name)
            state = "conflict" if conflict else "blocked"
        else:
            ready.add(name)
            state = "reused" if review and name in review.reuse_verified else "pending"
        reuse.append(push.daily.key(item) | dict(sha256=item["sha256"], status=state))
    grouped = {p["sequence"]: [] for p in manifest["packages"]}
    for attempt in attempts:
        grouped[attempt["sequence"]].append(attempt)
    for item in manifest["packages"]:
        n, name = item["sequence"], item["packageId"]
        tried = grouped[n]
        last = tried[-1] if tried else None
        outcome = last["outcome"] if last else None
        missing = [p["packageId"] for p in item["prerequisites"] if p["packageId"] not in ready]
        conflict = review and n in review.conflicts
        verified = review and n in review.verified
        accepted = any(a["outcome"] == "accepted" for a in tried)
        if conflict or conflicts.intersection(missing):
            conflicts.add(name)
            state, action = ("conflict" if conflict else "blocked"), "investigate"
        elif missing:
            state, action = "blocked", "prerequisites"
        elif verified or accepted:
            ready.add(name)
            state, action = ("verified", "reuse") if verified else ("accepted", "verify")
        elif n in uncertain:
            state, action = "unknown", "inspect"
        elif not tried:
            state, action = "notStarted", "rerun"
        elif outcome in ("duplicate", "unknown"):
            state, action = outcome, "inspect"
        else:
            state, action = "failed", "rerun"
        ref = last.get("result", last["evidence"]) if last else None
        if n in blocked and (ref is None or blocked[n] > ref):
            ref = blocked[n]
        stage = rows[ref]["event"] if ref is not None else "plan"
        if n in uncertain and (ref is None or last_event[uncertain[n]] > ref):
            ref = last_event[uncertain[n]]
            stage = rows[ref].get("stage", "missing-stop")
        elif ref is None and n in observed:
            ref = observed[n]
            stage = rows[ref]["stage"]
        summary.append(push.daily.scope(item) | dict(status=state, nextAction=action, prerequisites=missing,
                       stage=stage, evidence=ref,
                       attemptCount=None if n in uncertain else len(tried), outcome=outcome,
                       firstFailure=next((a for a in tried if a["outcome"] != "accepted"), None)))
    failed = [p for p in summary if p["status"] != "verified"]
    consumed = review is not None and review.consumed
    complete = consumed and not failed and all(r["status"] == "reused" for r in reuse)
    failures = dict(schemaVersion=3, batchId=scope["batchId"], target=scope["target"],
                    manifestSha256=manifest_sha256, historySha256=history_sha256,
                    reviewSha256=review.evidence_sha256 if review else None, packages=failed)
    return dict(schemaVersion=3, manifestSha256=manifest_sha256, target=scope["target"], batchId=scope["batchId"],
                total=len(summary), packages=summary,
                reuse=reuse, attempts=attempts, runs=runs, failures=failures, consumed=consumed,
                firstFailure=first_failure,
                **_counts(attempts, bool(uncertain)), exitCode=0 if complete else 1,
                writeOperations=False, externalReads=False, externalWrites=False)


def rerun(raw, manifest_sha256, *, candidate, history, history_sha256, failures, state, authorization,
          authorization_sha256, selected=None, review=None, port=None, draft=None, recheck=None):
    """清单只作筛选，按当前证据重算。返回原调度器本轮事件或受信派发绑定。"""
    report = status(raw, manifest_sha256, candidate=candidate, history=history, history_sha256=history_sha256,
                    review=review)
    valid(isinstance(failures, bytes) and encode(report["failures"]) == failures, "progress.filter")
    packages = report["packages"]
    verified = review.verified if review else ()
    conflicts = tuple(p["sequence"] for p in packages if p["nextAction"] == "investigate")
    verified = tuple(n for n in verified if n not in conflicts)
    eligible = tuple(p["sequence"] for p in packages if p["status"] not in ("verified", "accepted")
                     and p["sequence"] not in conflicts + verified and p["outcome"] != "accepted")
    if selected is None:
        selected = eligible
    valid(isinstance(selected, tuple) and all(n in eligible for n in selected), "progress.filter")
    # 作业只能复读上传事件。控制端的跳过证明另由派发和首次作业从平台再核。
    known = push.batch_history(history, manifest_sha256)
    dispatch_pin = digest(encode([row for row in known if row["event"] != "inspection"]))
    selection = push.Selection(manifest_sha256, selected, verified, conflicts, True, dispatch_pin)
    if not selected:
        return [] if report["failures"]["target"] == "isolated" else None
    require(report["runs"] and all(r["authorizationSha256"] == authorization_sha256 for r in report["runs"]),
            "progress.authorization")
    require(all(row["stage"] == "step-skipped" for row in known if row["event"] == "inspection"),
            "progress.unknownBudget")
    batch = push.Batch(raw, manifest_sha256, candidate=candidate, authorization=authorization,
                       authorization_sha256=authorization_sha256, selection=selection)
    if batch.scope["target"] == "isolated":
        valid(draft is None and recheck is None, "progress.isolated")
        return push.simulate(batch, state=state, port=port)
    valid(port is None and draft is not None and callable(recheck), "progress.hosted")
    return hosted.dispatch(batch, state=state, draft=draft, recheck=recheck)
