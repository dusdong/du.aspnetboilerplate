"""日常隔离事件的只读重放。只信固定输入和逐条原件，不为正式或恢复路径授权。"""

from release_contract import API_VERSION, Blocked, InvalidInput, checked_inputs, encode
import release_daily as daily
from release_mapping import COMMIT, ID, SHA, VERSION, _json, digest, fields, match, read, require, valid
from release_selection import CHECKS, ROLES, _pdb, _policy

VIEW = {"manifest", "plan", "policy"}


def frozen(docs, pins):
    manifest, plan, policy = (docs[k] for k in ("manifest", "plan", "policy"))
    fields(plan, "schemaVersion bindings upload reuse excluded checks", "plan")
    fields(plan["bindings"], " ".join(ROLES), "plan.bindings")
    for pin in plan["bindings"].values():
        match(pin, SHA, "plan.bindings")
    fields(manifest, "schemaVersion batchId mode product releaseLine createdAt source toolchain sourcePolicy "
           "packages policies", "manifest")
    names = _policy(policy, dict(schemaVersion=1, product=manifest["product"], releaseLine=manifest["releaseLine"],
                                 baselineId="view", target="isolated", versions={}, scenarios=[]),
                    dict(schemaVersion=1, baselineId="view", manifestSha256="0" * 64, packages=[]))
    require(manifest["mode"] == "daily" and manifest["batchId"] == "local-" + pins["plan"]
            and manifest["sourcePolicy"] == dict(target="isolated", repositories=policy["repositories"])
            and manifest["policies"] == dict(policyId=policy["policyId"], policySha256=pins["policy"],
                                              symbols="independent"), "manifest.scope")
    daily.timestamp(manifest["createdAt"])
    fields(manifest["source"], "schemaVersion releaseCommit executionCommit gitlinks productionCommits "
           "lockSha256 feedSha256 candidateSha256 planSha256", "manifest.source")
    fields(manifest["toolchain"], "schemaVersion dotnet python openspec tools", "manifest.toolchain")
    source = dict(manifest["source"])
    match(source.pop("candidateSha256"), SHA, "candidate")
    require(source.pop("planSha256") == pins["plan"] and pins["policy"] == plan["bindings"]["policy"]
            and digest(encode(source)) == plan["bindings"]["source"]
            and digest(encode(manifest["toolchain"])) == plan["bindings"]["toolchain"], "plan.binding")
    match(source["executionCommit"], COMMIT, "executionCommit")
    fields(plan["checks"], "required scenarios emptyReason", "plan.checks")
    require(plan["checks"]["required"] == sorted(CHECKS), "plan.required")
    rows = manifest["packages"]
    valid(isinstance(rows, list) and rows and len(rows) % 2 == 0 and len(rows) == len(plan["upload"]),
          "manifest.packages")
    previous, seen = None, set()
    for n, (item, ref) in enumerate(zip(rows, plan["upload"]), 1):
        symbol = n % 2 == 0
        fields(ref, "packageId version kind prerequisites dependencies sequence reason", "plan.upload")
        fields(item, "sequence packageId version kind sourceRole fileName bytes sha256 repository sourceCommit "
               "dependencies prerequisites predecessor status evidence mainPackage" + (" pdb" if symbol else ""),
               "manifest.item")
        name = match(item["packageId"], ID, "packageId")
        version = match(item["version"], VERSION, "version")
        kind = "symbols" if symbol else "main"
        valid(type(item["bytes"]) is int and item["bytes"] > 0, "bytes")
        match(item["sha256"], SHA, "sha256")
        require(name in names and (name.lower(), kind) not in seen and item["kind"] == kind
                and item["fileName"] == f"{name}.{version}." + ("snupkg" if symbol else "nupkg")
                and item["sourceRole"] == "build" and item["predecessor"] == previous
                and item["status"] == "PLANNED" and type(item["sequence"]) is int and item["sequence"] == n
                and item["evidence"] == dict(preflight="evidence/preflight.json", authorization=None,
                                             cliReceipt=None, acceptance=None, consumer=None, closure=None)
                and item["mainPackage"] == (previous if symbol else None), "manifest.order")
        require(any(item["repository"] == url and item["sourceCommit"] == source["productionCommits"][repo]
                    for repo, url in policy["repositories"].items()), "manifest.source")
        daily.same({k: item[k] for k in ref if k != "reason"}, {k: v for k, v in ref.items() if k != "reason"},
                   "manifest.key")
        if symbol:
            require(previous == daily.key(item) | {"kind": "main"} and item["prerequisites"] == [previous]
                    and item["dependencies"] == rows[n-2]["dependencies"], "manifest.symbols")
            _pdb(item["pdb"], dict(assemblyName=name.removeprefix("Du."), frameworks=["net10.0"]), "pdb")
        seen.add((name.lower(), kind))
        previous = daily.key(item)
    return manifest


def empty(manifest, pins):
    return daily.binding(manifest, pins) | dict(planSha256=pins["plan"], events=[])


def event(item, intent, stage, at, facts, folder):
    """纯函数。回执绑定事件身份，账本只引用该事件原件的相对路径和原字节摘要。"""
    row = daily.scope(item) | dict(intentId=intent, stage=stage, status=daily.STAGES[stage], at=at)
    raw = encode(dict(schemaVersion=1, target="isolated", event=row, facts=facts))
    return row | dict(evidence=dict(path=folder + "/" + stage + ".json", sha256=digest(raw))), raw


def replay(manifest, pins, ledger, state, *, pending_snapshot=False):
    fields(ledger, " ".join(empty(manifest, pins)), "ledger")
    events = ledger["events"]
    valid(isinstance(events, list), "ledger.events")
    daily.same(ledger, empty(manifest, pins) | dict(events=events), "ledger.binding")
    rows = manifest["packages"]
    attempts, runs, intents, files = [], set(), set(), set()
    completed = 0
    previous = manifest["createdAt"]
    expected = "preflight"
    by_id = {}
    for row in events:
        valid(isinstance(row, dict) and completed < len(rows), "ledger.event")
        item = rows[completed]
        stage = row["stage"]
        valid(isinstance(stage, str) and stage in daily.STAGES, "ledger.stage")
        require(stage == expected or (expected == "pending" and stage == "observation")
                or (stage == "revoked" and expected in ("permit", "start", "cliReceipt")), "ledger.order")
        intent = match(row["intentId"], "[0-9a-f]{32}", "ledger.intent")
        at = row["at"]
        require(daily.timestamp(at) >= daily.timestamp(previous), "ledger.at")
        previous = at
        if stage == "preflight":
            require(intent not in intents, "ledger.intent")
            intents.add(intent)
            folder = daily.location(manifest, item, at)
            attempt = daily.scope(item) | dict(intentId=intent, directory=folder, facts={}, events=[])
            attempts.append(attempt)
        require(intent == attempt["intentId"], "ledger.intent")
        facts = attempt["facts"]
        raw = read(state, folder + "/" + stage + ".json", "ledger.receipt")
        fact = _json(raw, "ledger.receipt")["facts"]
        entry, original = event(item, intent, stage, at, fact, folder)
        daily.same(row, entry, "ledger.event")
        require(original == raw, "ledger.receipt")
        files.add(entry["evidence"]["path"])
        if stage == "preflight":
            fields(fact, "approval authorization", "preflight")
            approval, auth = fact["approval"], fact["authorization"]
            require(all(a["facts"]["preflight"]["approval"] == approval for a in attempts[:-1]),
                    "ledger.approval")
        if stage in ("preflight", "intent", "dispatch", "credential", "permit", "start"):
            daily.permission(manifest, pins, approval, auth, item, at, "publish")
        if stage in daily.VERIFY:
            fields(fact, "authorization result", "ledger.verification")
            daily.permission(manifest, pins, approval, fact["authorization"], item, at, "publish")
            fact = fact["result"]
        if stage == "intent":
            daily.same(fact, dict(receipt=folder + "/cliReceipt.json"), "intent.receipt")
        elif stage == "dispatch":
            run = match(fact["runId"], "[1-9][0-9]*", "dispatch.runId")
            require(run not in runs, "dispatch.runId")
            runs.add(run)
            bound = daily.cli_binding(manifest, item, intent, run)
            daily.same(fact, bound, "dispatch")
        elif stage in ("credential", "permit", "start", "revoked"):
            daily.same(fact, dict(runId=run, runAttempt=1, kind=item["kind"]), "ledger.run")
        elif stage == "cliReceipt":
            attempt["outcome"] = daily.cli_outcome(fact, bound)
        elif stage == "acceptance":
            daily.same(fact, dict(runId=run, cliSha256=attempt["events"][-2]["evidence"]["sha256"],
                                  registrationSha256=daily.registered(state, folder, bound),
                                  archiveSha256=item["sha256"]), "acceptance")
            daily.archive(state, folder, item)
        elif stage == "pending":
            daily.same(fact, dict(index="unavailable"), "pending")
        elif stage == "observation":
            symbol = item["kind"] == "symbols"
            raw = daily.archive(state, folder, item)
            main = daily.archive(state, by_id[item["packageId"]], rows[completed-1]) if symbol else raw
            dll = "lib/net10.0/" + item["packageId"].removeprefix("Du.") + ".dll"
            observed = daily.observation(item, raw, main, dll)
            daily.same(fact["observed"], observed, "observation")
            fields(fact, "observed continuation", "observation")
            if fact["continuation"] is not None:
                continuation = fact["continuation"]
                accepted = next(e for e in attempt["events"] if e["stage"] == "acceptance")
                check_continuation(manifest, pins, approval, item, accepted, observed, continuation, at)
            else:
                require("pending" not in facts, "continuation")
        elif stage in ("signature", "consumer", "closure"):
            proof = daily.conclusions(observed, approval["preflightSha256"])
            daily.same(fact, proof[stage], stage)
        facts[stage] = fact
        attempt["events"].append(entry)
        if stage == "closure":
            completed += 1
            if item["kind"] == "main":
                by_id[item["packageId"]] = folder
            expected = "preflight"
        elif stage == "revoked" and attempt.get("outcome") != "success":
            expected = None
        else:
            expected = daily.NEXT_STAGE[stage]
    if state is not None:
        for attempt in attempts:
            folder = attempt["directory"]
            item = rows[attempt["sequence"] - 1]
            file = folder + "/" + item["fileName"]
            if "start" in attempt["facts"] and (state / file).exists():
                require(attempt.get("outcome") in (None, "success"), "ledger.target")
                daily.archive(state, folder, item)
                files.add(file)
                if (state / folder / "registration.json").exists():
                    daily.registered(state, folder, attempt["facts"]["dispatch"])
                    files.add(folder + "/registration.json")
        allowed = files | {a["directory"] for a in attempts} | {daily.ledger_name(manifest)}
        if pending_snapshot:
            name = daily.ledger_name(manifest) + ".pending"
            require(read(state, name, "ledger.pending") == encode(ledger), "ledger.pending")
            allowed.add(name)
        require(all(not path.is_symlink() and str(path.relative_to(state)) in allowed
                    for path in state.rglob("*")), "ledger.orphan")
    return attempts


def check_continuation(manifest, pins, approval, item, accepted, observed, proof, at):
    fields(proof, "schemaVersion target manifestSha256 item intentId acceptanceSha256 observed observedAt "
           "authorization signature consumer closure", "continuation")
    when = proof["observedAt"]
    daily.permission(manifest, pins, approval, proof["authorization"], item, when, "verify")
    require(accepted["at"] <= when <= at, "continuation.time")
    daily.same(proof, dict(schemaVersion=1, target="isolated", manifestSha256=pins["manifest"],
                           item=daily.scope(item), intentId=accepted["intentId"],
                           acceptanceSha256=accepted["evidence"]["sha256"], observed=observed, observedAt=when,
                           authorization=proof["authorization"], **daily.conclusions(observed, approval["preflightSha256"])),
               "continuation.binding")


def report(manifest, pins, attempts):
    rows = manifest["packages"]
    done = sum("closure" in a["facts"] for a in attempts)
    active = attempts[-1] if len(attempts) > done else None
    reason, action = "NOT_STARTED", "publish"
    if active:
        facts = active["facts"]
        reason, action = "UNKNOWN", "inspect"
        if active.get("outcome") == "conflict":
            reason = "CONFLICT"
        elif active.get("outcome") == "failed":
            reason = "BLOCKED"
        elif "acceptance" in facts:
            reason, action = ("PENDING_PUBLIC_INDEX" if "pending" in facts else "ACCEPTED"), "verify"
            if "observation" in facts:
                reason, action = active["events"][-1]["status"], "publish"
    first = daily.scope(rows[done]) | dict(reason=reason) if done < len(rows) else None

    def coverage(stage):
        hits = [e for a in attempts for e in a["events"] if e["stage"] == stage]
        return dict(source="isolated", numerator=len(hits), denominator=len(rows),
                    observedAt=hits[-1]["at"] if hits else None, items=[daily.key(e) for e in hits])

    return dict(schemaVersion=API_VERSION, bindings=dict(pins), blocked=bool(first),
                blockers=[reason] if first else [], target="isolated", writeOperations=False,
                externalReads=False, externalWrites=False, verifiedPrefix=None,
                simulatedPrefix=done if "ledger" in pins or attempts else None,
                firstBlock=first, nextAction=action if first else None, attempts=attempts,
                availability=coverage("observation"), consumption=coverage("consumer"),
                acceptance=coverage("acceptance"), repositorySignature="unchecked", publicConsumption="unchecked")


def status(inputs, pins, *, roots):
    docs = checked_inputs(inputs, pins, required=VIEW, optional={"ledger", "evidence"})
    try:
        manifest = frozen(docs, pins)
        valid(isinstance(roots, dict) and roots.keys() <= {"ledger", "evidence"}, "status.roots")
        daily.directories(roots)
        if "evidence" in docs:
            require(docs["evidence"]["manifestSha256"] == pins["manifest"]
                    and read(roots["evidence"], "evidence/preflight.json", "preflight") == inputs["evidence"],
                    "preflight")
        if "ledger" not in docs:
            require("ledger" not in roots, "ledger.pin")
            result = report(manifest, pins, [])
            result["firstBlock"]["reason"] = result["blockers"][0] = "UNPROVEN"
            result["nextAction"] = "inspect"
            return result
        state = roots["ledger"]
        require(state.name == manifest["batchId"] and docs["ledger"]["events"]
                and read(state, daily.ledger_name(manifest), "ledger") == inputs["ledger"], "ledger.snapshot")
        return report(manifest, pins, replay(manifest, pins, docs["ledger"], state))
    except (KeyError, TypeError, OSError, IndexError, AttributeError) as error:
        raise Blocked("日常进度缺少绑定、原件或有效顺序") from error
