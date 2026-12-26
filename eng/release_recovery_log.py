"""隔离恢复的单件原件和有序索引。原日常意向保持原位，恢复核准只用于该新意向。"""

import release_daily as daily
from release_contract import encode
from release_mapping import SHA, _json, digest, match, read, require, valid

TOOLS = {"eng/release_recovery.py", "eng/release_recovery_log.py"}
GATED = ("preflight", "intent", "dispatch", "credential", "permit", "start", *daily.VERIFY)


def permission(manifest, pins, approval, authorization, plan, item, at, *,
               action="recover", accepted=None, continuation=None):
    extra = {"recoveryPlanSha256", "priorIntentId", "failureSha256", "tools"}
    links = {}
    if action != "recover":
        links.update(recoveryIntentId=accepted["intentId"], acceptanceSha256=accepted["evidence"]["sha256"])
        if action == "resume-recovery":
            links.update(continuationSha256=digest(encode(continuation)))
        extra.update(links)
    valid(isinstance(authorization, dict) and extra <= authorization.keys(), "recover.authorization")
    tools = authorization["tools"]
    valid(isinstance(tools, dict) and tools.keys() == TOOLS, "recover.tools")
    for pin in tools.values():
        match(pin, SHA, "recover.tool")
    scoped = {k: v for k, v in authorization.items() if k not in extra}
    daily.permission(manifest, pins, approval, scoped, item, at, action)
    daily.same(authorization, scoped | links | dict(recoveryPlanSha256=digest(encode(plan)),
                                             priorIntentId=plan["intentId"], failureSha256=plan["failure"]["sha256"],
                                             tools=tools), "recover.authorization")
    return scoped


def event(item, intent, stage, at, fact, folder):
    status = daily.STAGES[stage]
    if stage in ("preflight", "intent", "dispatch", "credential", "permit"):
        status = "RECOVERY_AUTHORIZED"
    elif stage in ("start", "cliReceipt", "revoked"):
        status = "UPLOADING_ONCE"
    row = daily.scope(item) | dict(intentId=intent, stage=stage, status=status, at=at)
    raw = encode(dict(schemaVersion=1, target="isolated", event=row, facts=fact))
    return row | dict(evidence=dict(path=folder + "/" + stage + ".json", sha256=digest(raw))), raw


def observation(item, raw, manifest, attempts, state):
    main = raw
    if item["kind"] == "symbols":
        main = daily.archive(state, attempts[-2]["directory"], manifest["packages"][item["sequence"] - 2])
    return daily.observation(item, raw, main, "lib/net10.0/" + item["packageId"].removeprefix("Du.") + ".dll")


def continuation(authorization, observed, at, preflight):
    return dict(schemaVersion=1, target="isolated", authorization=authorization, observed=observed,
                observedAt=at, **daily.conclusions(observed, preflight))


def check_continuation(manifest, pins, approval, plan, item, accepted, proof, observed, at, policy):
    when = proof["observedAt"]
    permission(manifest, pins, approval, proof["authorization"], plan, item, when,
               action="verify-recovery", accepted=accepted)
    age = (daily.timestamp(at) - daily.timestamp(when)).total_seconds()
    require(accepted["at"] <= when and 0 <= age <= policy["maxEvidenceAgeSeconds"], "recover.continuation.time")
    daily.same(proof, continuation(proof["authorization"], observed, when, approval["preflightSha256"]),
               "recover.continuation")


def replay(manifest, pins, attempts, state, root, ledger, policy):
    """依据已验证的原尝试和恢复计划逐条重构原件，未闭合状态不能续发。"""
    prior = attempts[-1]
    item = manifest["packages"][prior["sequence"] - 1]
    plan, authorization = ledger["recoveryPlan"], ledger["authorization"]
    approval = prior["facts"]["preflight"]["approval"]
    intent = match(ledger["intentId"], "[0-9a-f]{32}", "recover.intent")
    run = match(ledger["runId"], "[1-9][0-9]*", "recover.run")
    require(all(a["intentId"] != intent and a["facts"]["dispatch"]["runId"] != run for a in attempts),
            "recover.reusedIdentity")
    bound = daily.cli_binding(manifest, item, intent, run)
    operation = dict(runId=run, runAttempt=1, kind=item["kind"])
    events = ledger["events"]
    valid(isinstance(events, list) and events, "recover.events")
    previous = ledger["reconciliation"]["observedAt"]
    folder = daily.location({"batchId": root.name}, item, events[0]["at"])
    allowed = {folder, root.name + "-ledger.json"}
    expected, outcome = "preflight", None
    facts = {}
    resumed = False
    for entry in events:
        stage, at = entry["stage"], entry["at"]
        require(isinstance(stage, str) and stage in daily.STAGES and (
            stage == expected or (expected == "pending" and stage == "observation")
            or (stage == "revoked" and expected in ("permit", "start", "cliReceipt"))), "recover.order")
        require(daily.timestamp(at) >= daily.timestamp(previous), "recover.time")
        previous = at
        if stage in GATED and stage not in daily.VERIFY:
            permission(manifest, pins, approval, authorization, plan, item, at)
        if stage == "preflight":
            fact = dict(recoveryPlanSha256=digest(encode(plan)), authorizationSha256=digest(encode(authorization)))
        elif stage == "intent":
            fact = dict(priorIntentId=prior["intentId"], receipt=folder + "/cliReceipt.json")
        elif stage == "dispatch":
            fact = bound
        elif stage in ("credential", "permit", "start", "revoked"):
            fact = operation
        elif stage == "cliReceipt":
            raw = read(root, folder + "/cliReceipt.json", "recover.cli")
            fact = _json(raw, "recover.cli")["facts"]
            outcome = daily.cli_outcome(fact, bound)
            cli_sha = digest(raw)
        elif stage == "acceptance":
            accepted = entry
            fact = dict(runId=run, cliSha256=cli_sha, registrationSha256=daily.registered(root, folder, bound),
                        archiveSha256=item["sha256"])
            daily.archive(root, folder, item)
        elif stage == "pending":
            fact = dict(index="unavailable")
        elif stage == "observation":
            fact = observation(item, daily.archive(root, folder, item), manifest, attempts, state)
        else:
            fact = daily.conclusions(facts["observation"], approval["preflightSha256"])[stage]
        stored = fact
        if stage in daily.VERIFY:
            raw = read(root, folder + "/" + stage + ".json", "recover.verification")
            evidence = _json(raw, "recover.verification")["facts"]
            if "continuation" in evidence:
                resumed = True
                proof, auth = evidence["continuation"], evidence["authorization"]
                observed = fact if stage == "observation" else facts["observation"]
                check_continuation(manifest, pins, approval, plan, item, accepted, proof, observed, at, policy)
                permission(manifest, pins, approval, auth, plan, item, at, action="resume-recovery",
                           accepted=accepted, continuation=proof)
                stored = dict(result=fact, continuation=proof, authorization=auth)
            else:
                require(not resumed and "pending" not in facts, "recover.continuation.required")
                permission(manifest, pins, approval, authorization, plan, item, at)
        row, original = event(item, intent, stage, at, stored, folder)
        daily.same(entry, row, "recover.event")
        path = row["evidence"]["path"]
        require(read(root, path, "recover.receipt") == original, "recover.receipt")
        allowed.add(path)
        facts[stage] = fact
        expected = None if stage == "revoked" and outcome != "success" else daily.NEXT_STAGE.get(stage)
    if "start" in facts and (root / folder / item["fileName"]).exists():
        require(outcome in (None, "success"), "recover.target")
        daily.archive(root, folder, item)
        allowed.add(folder + "/" + item["fileName"])
        if (root / folder / "registration.json").exists():
            daily.registered(root, folder, bound)
            allowed.add(folder + "/registration.json")
    require(all(not path.is_symlink() and str(path.relative_to(root)) in allowed
                for path in root.rglob("*")), "recover.orphan")
    return daily.scope(item) | dict(intentId=intent, runId=run, priorIntentId=prior["intentId"], directory=folder,
                                    events=events, facts=facts, outcome=outcome)
