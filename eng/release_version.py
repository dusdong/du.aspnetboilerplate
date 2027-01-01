"""第二版隔离入口与显式第三版候选接口。制备和消费不授予发送权。"""

from datetime import timedelta
from io import BytesIO
import os
from pathlib import Path
from time import monotonic_ns, sleep
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

import release_daily as daily
import release_local as local
import release_mapping as mapping
import release_prepare as prepare
import release_progress as progress
import release_publish as publisher
import release_selection as selection
import release_topology as topology
import release_verify as verifier
from release_contract import API_VERSION, Blocked, InvalidInput, encode
from release_mapping import SHA, _json, checked_roots, digest, fields, match, read, require, valid
from release_publish import subset

PLAN = topology.ROLES | {"plan"}
FROZEN = PLAN | {"candidate", "manifest"}
TOOLS = topology.TOOLS | local.LOCAL_TOOLS | daily.DAILY_TOOLS | {"eng/release_version.py", verifier.VERSION_PROBE}
EVALUATED_TOOLS = TOOLS | {"eng/release_evaluated.py"}
FREEZE_TOOLS = {"eng/release_freeze.py"}


def main_tools():
    """仅求值拓扑的制备与复验加载扩展工具，旧入口仍用原工具集。"""
    from release_scenarios import SCENARIO_TOOLS
    return EVALUATED_TOOLS | prepare.PACK_TOOLS | SCENARIO_TOOLS | FREEZE_TOOLS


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


def _main_rows(docs, pins, roots, *, candidate=False):
    """仅接收调用方已独立确认的计划。这里核制备边界，不做选件或签发。"""
    roles = PLAN | ({"candidate"} if candidate else set())
    require(docs.keys() == pins.keys() == roles, "main.roles")
    for role in roles:
        require(digest(encode(docs[role])) == pins[role], "main." + role)
    plan = docs["plan"]
    require(type(plan["schemaVersion"]) is int and plan["schemaVersion"] == prepare.MAIN_VERSION
            and docs["policy"]["symbols"] == prepare.MAIN_SYMBOLS
            and plan["bindings"] == subset(pins, topology.ROLES), "main.contract")
    checked_roots(roots, candidate=candidate)
    mapping.check_sources(roots["source"], docs["source"], docs["policy"]["repositories"],
                          production_releases=docs["topology"].get("productionReleases"))
    mapping.check_tools(roots["source"], docs["toolchain"])
    tools = EVALUATED_TOOLS if docs["topology"]["schemaVersion"] == topology.MAIN_VERSION else TOOLS
    require(tools <= docs["toolchain"]["tools"].keys(), "toolchain.version")
    selected = local.check_scope(docs, plan)
    rows = {r["packageId"]: r for r in docs["versions"]["packages"] if r["packageId"] in selected}
    scope = plan["upload"] + plan["reuse"]
    require(rows.keys() == selected and len(scope) == len(selected), "main.scope")
    previous = {r["packageId"]: r for r in docs["baseline"]["packages"]}
    for index, ref in enumerate(scope):
        row = rows[ref["packageId"]]
        old = previous.get(ref["packageId"])
        if index < len(plan["upload"]):
            require(ref["sequence"] == index + 1 and (old is None or row["version"] != old["version"]),
                    "main.new")
        else:
            require("sequence" not in ref and old and old["version"] == row["version"]
                    and all(ref[k] == old["main"][k] for k in ("path", "bytes", "sha256")), "main.reuse")
        require(ref["kind"] == "main" and ref["version"] == row["version"]
                and ref["dependencies"] == row["dependencies"]
                and all(p["kind"] == "main" for p in ref["prerequisites"]), "main.key")
    require(digest(read(roots["baseline"], "manifest.json", "baseline")) == docs["baseline"]["manifestSha256"],
            "main.baseline")
    return rows


def _check_build_topology(docs):
    if docs["topology"]["schemaVersion"] == topology.VERSION_2:
        return
    require(docs["topology"]["schemaVersion"] == topology.MAIN_VERSION
            and main_tools() <= docs["toolchain"]["tools"].keys(), "main.preparation.scenarios.tools")
    import release_scenarios
    release_scenarios.select(docs["plan"])


def build_main(docs, pins, *, roots, work):
    rows = _main_rows(docs, pins, roots)
    _check_build_topology(docs)
    return prepare._build(docs, rows, pins, roots, work, main=True)


def verify_main(docs, pins, *, roots, work):
    rows = _main_rows(docs, pins, roots, candidate=True)
    _check_build_topology(docs)
    return verifier._verify({"candidate": encode(docs["candidate"])}, pins, roots, work, docs, rows,
                            freeze=None, main=True)


MAIN_FROZEN = FROZEN | {"evidence"}
MAIN_RESULT = MAIN_FROZEN - PLAN
_MAIN_PLAN_FIELDS = {"reuse", "excluded", "topology", "checks", "consumption"}
_MAIN_REF = "packageId version kind sequence prerequisites dependencies reason"


def plan_main(inputs, pins, *, roots):
    """显式第三版只读选件。登记包含整个制备工具集，计划本身不产生批准。"""
    report = topology._plan(inputs, pins, roots=roots, main=True)
    toolchain = _json(inputs["toolchain"], "toolchain")
    require(TOOLS <= toolchain["tools"].keys() and toolchain["dotnet"] == daily.oidc.SDK, "toolchain.version")
    return report


def _confirmed_main(inputs, pins, roots):
    docs = topology.checked_inputs(inputs, pins, required=PLAN, main=True)
    roles = topology.ROLES
    report = plan_main(subset(inputs, roles), subset(pins, roles), roots=roots)
    require(report["planSha256"] == pins["plan"] and encode(report["plan"]) == inputs["plan"], "planSha256")
    return docs


def _manifest_main(docs, pins):
    plan, policy = docs["plan"], docs["policy"]
    packages = [ref | item for ref, item in zip(plan["upload"], docs["candidate"]["packages"])]
    return dict(schemaVersion=prepare.MAIN_VERSION, batchId="main-" + pins["plan"],
                target=docs["request"]["target"], product=policy["product"], releaseLine=policy["releaseLine"],
                createdAt=docs["evidence"]["observedAt"], bindings=subset(pins, MAIN_FROZEN - {"manifest"}),
                packages=packages, **subset(plan, _MAIN_PLAN_FIELDS),
                **subset(docs, {"request", "policy", "source", "toolchain", "versions"}))


def _main_assets(raw, row, item, *, evaluated=False):
    name = row["packageId"]
    expected = {(tfm, row["assemblyName"]) for tfm in row["frameworks"]}
    assets = verifier.main_payload(raw, row, item["sourceCommit"], item["repository"], expected, evaluated=evaluated)
    targets = item["targets"]
    valid(isinstance(targets, list) and len(targets) == len(expected), name + ".targets")
    for (tfm, assembly), target in zip(sorted(expected), targets):
        fields(target, "assembly tfm dll pdb codeView documentCount documentsSha256 embedded sourceLinkSha256",
               name + ".target")
        fields(target["assembly"], "culture name publicKeyToken version", name + ".assembly")
        require(target["tfm"] == tfm and target["assembly"]["name"] == assembly and target["embedded"] is True
                and type(target["documentCount"]) is int and target["documentCount"] > 0, name + ".target")
        for key in ("documentsSha256", "sourceLinkSha256"):
            match(target[key], SHA, name + "." + key)
        code = target["codeView"]
        fields(code, "age stamp guid checksum name", name + ".debug")
        match(code["guid"], "[A-F0-9]{32}", name + ".guid")
        match(code["checksum"], "SHA256:[A-F0-9]{64}", name + ".checksum")
        require(code["name"] == assembly + ".pdb" and type(code["age"]) is int and code["age"] == 1
                and type(code["stamp"]) is int and 0 <= code["stamp"] < 2**32, name + ".debug")
        for kind, data in zip(("dll", "pdb"), assets[tfm, assembly]):
            daily.same(target[kind], dict(path=f"lib/{tfm}/{assembly}.{kind}", bytes=len(data), sha256=digest(data)),
                       name + "." + kind)


def read_main(raw, manifest_sha256, *, candidate):
    """受信作业只从独立批准的冻结摘要取件。作业仍须另核执行身份、目标和授权。"""
    docs = topology.checked_inputs({"manifest": raw}, {"manifest": manifest_sha256}, required={"manifest"}, main=True)
    daily.directories(dict(candidate=candidate))
    manifest = docs["manifest"]
    fields(manifest, "schemaVersion batchId target product releaseLine createdAt bindings packages reuse excluded "
           "topology checks consumption request policy source toolchain versions", "manifest")
    try:
        _read_main(manifest, candidate)
    except (KeyError, TypeError, AttributeError, BadZipFile, ET.ParseError, UnicodeError) as error:
        raise InvalidInput("第三版清单或归档结构不完整") from error
    return manifest


def _read_main(manifest, candidate):
    pins, policy, source = manifest["bindings"], manifest["policy"], manifest["source"]
    daily.timestamp(manifest["createdAt"])
    fields(pins, " ".join(MAIN_FROZEN - {"manifest"}), "manifest.bindings")
    for role, pin in pins.items():
        match(pin, SHA, "manifest." + role)
        if role in ("request", "policy", "source", "toolchain", "versions"):
            require(digest(encode(manifest[role])) == pin, "manifest." + role)
    names = selection._policy_scope(policy, manifest["request"], main=True)
    require(manifest["batchId"] == "main-" + pins["plan"] and manifest["target"] == manifest["request"]["target"]
            and manifest["product"] == policy["product"] and manifest["releaseLine"] == policy["releaseLine"],
            "manifest.identity")
    for role in ("releaseCommit", "executionCommit"):
        match(source[role], mapping.COMMIT, "manifest." + role)
    fields(source, "schemaVersion releaseCommit executionCommit gitlinks productionCommits lockSha256 feedSha256",
           "manifest.source")
    fields(manifest["toolchain"], "schemaVersion dotnet python openspec tools", "manifest.toolchain")
    require(TOOLS <= manifest["toolchain"]["tools"].keys() and manifest["toolchain"]["dotnet"] == daily.oidc.SDK,
            "manifest.tools")
    rows = selection._table(manifest["versions"], names, baseline=False)
    schema = manifest["topology"].get("schemaVersion")
    valid(type(schema) is int and schema in (topology.VERSION_2, topology.MAIN_VERSION), "manifest.topology.version")
    signed = schema == topology.MAIN_VERSION
    if signed:
        registration = {k: v for k, v in manifest["topology"].items() if k != "propagated"}
        require(digest(encode(registration)) == pins["topology"]
                and main_tools() <= manifest["toolchain"]["tools"].keys(), "manifest.topology")
        releases = registration["productionReleases"]
        require(source["productionCommits"] == source["gitlinks"]
                and releases.keys() == source["gitlinks"].keys() == policy["repositories"].keys()
                and source["releaseCommit"] in releases.values(), "manifest.production")
        for repo, release in releases.items():
            match(release, mapping.COMMIT, repo + ".productionRelease")
            match(source["productionCommits"][repo], mapping.COMMIT, repo + ".productionCommit")
        import release_evaluated as evaluated
        topology._registration(registration, names, main=True)
        for name, row in rows.items():
            evaluated.check_identity(row, registration["projects"][name])
    graph = selection._graph(rows)
    ordered = list(selection._order(graph))
    packages = manifest["packages"]
    valid(isinstance(packages, list) and packages, "manifest.packages")
    upload = [subset(p, _MAIN_REF.split()) for p in packages]
    plan = dict(schemaVersion=prepare.MAIN_VERSION, bindings=subset(pins, topology.ROLES), upload=upload,
                **subset(manifest, _MAIN_PLAN_FIELDS))
    require(digest(encode(plan)) == pins["plan"], "manifest.plan")
    if signed:
        _check_build_topology(dict(topology=registration, toolchain=manifest["toolchain"], plan=plan))
    selected = {p["packageId"] for p in packages}
    require([p["packageId"] for p in packages] == [n for n in ordered if n in selected], "manifest.order")
    available = set()
    for item in plan["reuse"]:
        name = item["packageId"]
        require(item["delivery"] in ("independent", "in-package") and item["reason"] == "verified-baseline"
                and item["path"] == f"feed/{name}.{item['version']}.nupkg"
                and item["acceptanceSha256"] == policy["acceptanceSha256"] and graph[name] <= available,
                name + ".reuse")
        match(item["sourceCommit"], mapping.COMMIT, name + ".sourceCommit")
        match(item["sha256"], SHA, name + ".sha256")
        if signed:
            require(item["sourceCommit"] == source["productionCommits"][rows[name]["repository"]],
                    name + ".reuse.production")
        if item["delivery"] == "in-package":
            match(item["frozenSha256"], SHA, name + ".frozenSha256")
        available.add(name)
    for name in (item["packageId"] for item in packages):
        require(graph[name] <= available, name + ".prerequisites")
        available.add(name)
    daily.same(plan["consumption"], [selection._key(rows[n]) for n in ordered if n in available], "consumption")
    scope = packages + plan["reuse"] + plan["excluded"]
    require(len(scope) == len(names) and {p["packageId"] for p in scope} == names, "manifest.scope")
    for item in scope:
        name = item["packageId"]
        row = rows[name]
        require(item["kind"] == "main" and item["version"] == row["version"]
                and item["dependencies"] == row["dependencies"]
                and item["prerequisites"] == [selection._key(rows[n]) for n in sorted(graph[name], key=str.lower)],
                name + ".scope")
    for i, item in enumerate(packages, 1):
        name = item["packageId"]
        row = rows[name]
        repo = row["repository"]
        fields(item, _MAIN_REF + " path bytes sha256 sourceRole repository sourceCommit signature targets", name)
        require(type(item["sequence"]) is int and item["sequence"] == i and item["signature"] == "unsigned"
                and item["sourceRole"] == "build" and item["repository"] == policy["repositories"][repo]
                and item["sourceCommit"] == source["productionCommits"][repo] == source["gitlinks"][repo]
                and item["path"] == f"feed/{name}.{row['version']}.nupkg", name + ".identity")
        match(item["sourceCommit"], mapping.COMMIT, name + ".sourceCommit")
        data = read(candidate, item["path"], name)
        require(type(item["bytes"]) is int and len(data) == item["bytes"] and digest(data) == item["sha256"],
                name + ".archive")
        _main_assets(data, row, item, evaluated=signed)


def _proof_main(inputs, docs, pins, roots):
    plan, proof, root = docs["plan"], docs["evidence"], roots["evidence"]
    selected = local.check_scope(docs, plan)
    candidate = subset(pins, PLAN | {"candidate"})
    pairs, build = verifier.candidate_files(roots, inputs, docs, candidate, main=True)
    fields(proof, "schemaVersion bindings checks consumption observedAt", "preflight")
    require(proof["bindings"] == candidate, "preflight.binding")
    if docs["topology"]["schemaVersion"] == topology.MAIN_VERSION:
        import release_freeze
        rows = {p["packageId"]: p for p in docs["versions"]["packages"] if p["packageId"] in selected}
        release_freeze.replay(roots, docs, rows, pairs, build)
        return
    checks, consumption = proof["checks"], proof["consumption"]
    fields(checks, "packages commands signature publicSignature accountPolicy remoteSource authorized", "checks")
    require(checks["packages"].keys() == selected and checks["signature"] == "unsigned-local"
            and checks["publicSignature"] == checks["remoteSource"] == "unchecked"
            and checks["authorized"] is False and checks["accountPolicy"] == "unknown", "preflight.scope")
    rows = {p["packageId"]: p for p in docs["versions"]["packages"] if p["packageId"] in selected}
    old = local.rollback_rows(docs, selected)
    built = {p["packageId"]: p for p in docs["manifest"]["packages"]}
    commands = {"sdk", "debug", "inspect"}
    mains, dlls = {}, {}
    for name, row in rows.items():
        check = checks["packages"][name]
        mains[name] = pairs[name]["main"]
        origin = built.get(name) or old[name]
        require(check["sourceCommit"] == origin["sourceCommit"] and check["sourceLink"] == "git-and-embedded"
                and check["version"] == row["version"] and check["main"] == digest(mains[name]), name + ".check")
        if name in built or origin.get("delivery") == "in-package":
            targets = check["targets"]
            if name in built:
                daily.same(targets, origin["targets"], name + ".targets")
            label = f"{name}-{local.TFM}-{row['assemblyName']}"
            api = "reuse" if name not in built else "strict" if name in old else "first-release"
            require(check["api"] == api, name + ".api")
            if api == "strict":
                commands.add(label + "-api")
            dlls[name] = targets[0]["dll"]["sha256"]
        else:
            label = name
            require(check["symbols"] == origin["symbols"]["sha256"], name + ".symbols")
            dlls[name] = check["dllSha256"]
        commands.update((label + "-debug", label + "-source"))
    publisher.receipts(root / "inspection", checks["commands"], commands)
    fields(consumption, "scope candidate rollback explicit", "consumption")
    require(consumption["scope"] == "local" and consumption["candidate"]["graph"] == consumption["explicit"]["graph"],
            "consumption.scope")
    probe = digest(verifier.probe_source(roots["source"], docs))
    for scenario in ("candidate", "explicit", "rollback"):
        if scenario == "rollback":
            rows = old
            mains = {n: read(roots["baseline"], p["main"]["path"], n) for n, p in old.items()}
            dlls = {}
            for name, row in old.items():
                require(digest(mains[name]) == row["main"]["sha256"], name + ".rollback")
                with ZipFile(BytesIO(mains[name])) as archive:
                    dlls[name] = digest(archive.read(local.asset(row, "dll")))
        folder = root / scenario
        publisher.consumed(folder, consumption[scenario], rows, mains, dlls, probe, logging=local.LOG in rows)
        for name, row in rows.items():
            if name not in built or scenario == "rollback":
                continue
            pdb = built[name]["targets"][0]["pdb"]
            cached = f"cache/{name}/{row['version']}/".lower() + pdb["path"]
            require(digest(read(folder, cached, name)) == pdb["sha256"], name + ".cache")
            copied = consumption[scenario]["symbols"][name]
            require(copied["sha256"] == pdb["sha256"] and type(copied["copied"]) is bool
                    and (scenario != "explicit" or copied["copied"]), name + ".symbols")
            if copied["copied"]:
                output = f"bin/Release/{local.TFM}/{row['assemblyName']}.pdb"
                require(digest(read(folder, output, name)) == pdb["sha256"], name + ".copy")


def check_main(inputs, pins, *, roots):
    """从原件只读重算本地冻结范围，检查候选、证明、签前归档与已登记清单。"""
    docs = topology.checked_inputs(inputs, pins, required=MAIN_FROZEN, main=True)
    valid(isinstance(roots, dict) and roots.keys() == publisher.ROOTS, "main.roots")
    daily.directories(roots)
    _confirmed_main(subset(inputs, PLAN), subset(pins, PLAN), subset(roots, {"source", "baseline", "feed"}))
    require(read(roots["evidence"], "manifest.json", "manifest") == inputs["manifest"], "manifest.original")
    return _checked_main(inputs, pins, docs, roots)


def _checked_main(inputs, pins, docs, roots):
    require(read(roots["evidence"], "evidence/preflight.json", "preflight") == inputs["evidence"], "proof.original")
    manifest = read_main(inputs["manifest"], pins["manifest"], candidate=roots["candidate"])
    try:
        _proof_main(inputs, docs, pins, roots)
        daily.same(manifest, _manifest_main(docs, pins), "manifest")
    except (KeyError, TypeError, AttributeError, IndexError, BadZipFile, OSError, ValueError, ET.ParseError) as error:
        raise Blocked("第三版冻结依据或原件不完整") from error
    return manifest


def prepare_main(inputs, pins, *, roots, work, confirm_plan, existing=None):
    """重算已确认计划，独占制备及核验。重入只读已登记原件，既有目录不覆盖。"""
    docs = _confirmed_main(inputs, pins, roots)
    require(match(confirm_plan, SHA, "confirmPlan") == pins["plan"], "confirmPlan")
    if not docs["plan"]["upload"]:
        require(existing is None, "main.unchanged")
        return local.report(pins, unchanged=True) | dict(writeOperations=False)
    valid(isinstance(work, Path) and work.is_absolute(), "main.work")
    folders = roots | {"candidate": work / "candidate", "evidence": work / "verify"}
    if existing is None:
        _check_build_topology(docs)
        local.reserve(work, roots)
        prepared = build_main(docs, pins, roots=roots, work=folders["candidate"])
        docs = docs | dict(candidate=prepared["candidate"])
        pins = pins | dict(candidate=prepared["candidateSha256"])
        result = verify_main(docs, pins, roots=roots | {"candidate": folders["candidate"]}, work=folders["evidence"])
        evidence = read(folders["evidence"], "evidence/preflight.json", "preflight")
        require(digest(evidence) == result["evidence"]["sha256"], "preflight.sha256")
        docs = docs | dict(evidence=_json(evidence, "preflight"))
        pins = pins | dict(evidence=digest(evidence))
        manifest = _manifest_main(docs, pins)
        raw = encode(manifest)
        pins = pins | dict(manifest=digest(raw))
        originals = inputs | dict(candidate=encode(docs["candidate"]), evidence=evidence, manifest=raw)
        _confirmed_main(inputs, subset(pins, PLAN), roots)
        verified = _checked_main(originals, pins, docs | dict(manifest=manifest), folders)
        local.save(folders["evidence"] / "manifest.json", verified)
    else:
        valid(isinstance(existing, dict) and existing.keys() == MAIN_RESULT, "main.existing")
        pins = pins | existing
        daily.directories(folders)
        frozen = dict(candidate=read(folders["candidate"], "candidate.json", "candidate"),
                      evidence=read(folders["evidence"], "evidence/preflight.json", "preflight"),
                      manifest=read(folders["evidence"], "manifest.json", "manifest"))
        verified = check_main(inputs | frozen, pins, roots=folders)
    return local.report(pins, unchanged=False, manifest=verified, manifestSha256=pins["manifest"]) | dict(
        writeOperations=existing is None)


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
