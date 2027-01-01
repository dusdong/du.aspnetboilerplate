"""只读计算新批次的唯一选件和发行顺序，复算已确认范围。"""

from datetime import datetime
import json

from release_contract import API_VERSION, Blocked, InvalidInput, checked_inputs, encode
from release_mapping import (COMMIT, ID, NUMBER, SHA, VERSION, check_tools, checked_roots, digest,
                             fields, match, project_tables, read, relative, require, valid)


ROLES = frozenset({"request", "versions", "baseline", "source", "toolchain", "policy", "scenarios"})
CHECKS = {"source", "archives", "symbols", "signature", "consumption"}
MAIN_CHECKS = CHECKS - {"symbols"} | {"in-package"}
MAIN_TARGETS = ("isolated", "https://api.nuget.org/v3/index.json")
SCENARIOS = {"consumer": {"restore", "build", "load", "invoke"}}
PACKAGE = "packageId version repository project assemblyName rootNamespace frameworks dependencies inputSha256"
BASELINE = PACKAGE + " sourceCommit acceptanceSha256 main symbols"


def _names(items, field):
    valid(isinstance(items, list) and items, field)
    for name in items:
        match(name, ID, field)
    valid(len(set(x.lower() for x in items)) == len(items), field)
    return set(items)


def _policy(policy, request, baseline, *, main=False):
    names = _policy_scope(policy, request, main=main)
    fields(baseline, "schemaVersion baselineId manifestSha256 packages", "baseline")
    match(baseline["baselineId"], ID, "baseline.baselineId")
    match(baseline["manifestSha256"], SHA, "baseline.manifestSha256")
    require(request["baselineId"] == baseline["baselineId"], "request.baselineId")
    return names


def _policy_scope(policy, request, *, main):
    fields(policy, "schemaVersion policyId product releaseLine targets repositories packageIds symbols "
           "requiredScenarios trust maxEvidenceAgeSeconds requiredChecks acceptanceSha256", "policy")
    fields(request, "schemaVersion product releaseLine baselineId target versions scenarios", "request")
    match(policy["policyId"], ID, "policy.policyId")
    match(policy["product"], ID, "policy.product")
    match(policy["releaseLine"], rf"{NUMBER}\.{NUMBER}", "policy.releaseLine")
    match(policy["acceptanceSha256"], SHA, "policy.acceptanceSha256")
    for key in ("product", "releaseLine"):
        require(request[key] == policy[key], "request." + key)
    require(policy["symbols"] == ("in-package" if main else "independent"), "policy.symbols")
    targets = MAIN_TARGETS if main else ("isolated",)
    require(request["target"] in targets and policy["targets"] == [request["target"]], "request.target")
    require(policy["trust"] == "offline-pinned", "policy.trust")
    age = policy["maxEvidenceAgeSeconds"]
    valid(type(age) is int and age > 0, "policy.maxEvidenceAgeSeconds")
    require(_names(policy["requiredChecks"], "policy.requiredChecks") == (MAIN_CHECKS if main else CHECKS),
            "policy.requiredChecks")
    valid(isinstance(policy["repositories"], dict) and policy["repositories"], "policy.repositories")
    _names(list(policy["repositories"]), "policy.repositories")
    names = _names(policy["packageIds"], "policy.packageIds")
    proposals = request["versions"]
    valid(isinstance(proposals, dict), "request.versions")
    require(proposals.keys() <= names, "request.versions.packageId")
    for version in proposals.values():
        match(version, VERSION, "request.versions.version")
    return names


def _scenarios(doc, request, policy, packages):
    fields(doc, "schemaVersion entries", "scenarios")
    required = _names(policy["requiredScenarios"], "policy.requiredScenarios")
    selected = _names(request["scenarios"], "request.scenarios")
    require(required <= selected, "request.scenarios")
    entries = doc["entries"]
    valid(isinstance(entries, list), "scenarios.entries")
    results = {}
    for row in entries:
        fields(row, "id packages framework assertions", "scenarios.entries")
        key = match(row["id"], ID, "scenarios.id")
        valid(key in SCENARIOS and key not in results, "scenarios.id")
        require(_names(row["assertions"], "scenarios.assertions") == SCENARIOS[key], "scenarios.assertions")
        names = _names(row["packages"], "scenarios.packages")
        require(names <= packages.keys(), "scenarios.packages")
        for name in names:
            require(row["framework"] in packages[name]["frameworks"], name + ".scenarios.framework")
        results[key] = row
    require(selected <= results.keys(), "request.scenarios")
    return [results[k] for k in sorted(selected)]


def _table(doc, names, *, baseline, main=False, signed=False):
    if not baseline:
        fields(doc, "schemaVersion packages", "versions")
    rows = doc["packages"]
    valid(isinstance(rows, list), "packages")
    table = {}
    for row in rows:
        embedded = baseline and main and isinstance(row, dict) and row.get("delivery") == "in-package"
        expected = PACKAGE + " sourceCommit acceptanceSha256 main delivery frozenSha256" if embedded else BASELINE
        if signed:
            expected = PACKAGE + " sourceCommit acceptanceSha256 main delivery"
            require(baseline and main and isinstance(row, dict) and row.get("delivery") == "independent",
                    "baseline.delivery")
        fields(row, expected if baseline else PACKAGE, "packages")
        name = match(row["packageId"], ID, "packageId")
        require(name in names, "packages.packageId")
        valid(name not in table, name + ".packageId")
        match(row["version"], VERSION, name + ".version")
        for key in ("repository", "assemblyName", "rootNamespace"):
            match(row[key], ID, name + "." + key)
        relative(row["project"], name + ".project")
        match(row["inputSha256"], SHA, name + ".inputSha256")
        frameworks = _names(row["frameworks"], name + ".frameworks")
        valid(isinstance(row["dependencies"], list), name + ".dependencies")
        seen = set()
        for edge in row["dependencies"]:
            fields(edge, "tfm id range include exclude", name + ".dependencies")
            dep = match(edge["id"], ID, name + ".dependencies.id")
            location = name + ".dependencies." + dep
            valid(isinstance(edge["tfm"], str) and edge["tfm"] in frameworks, location + ".tfm")
            key = edge["tfm"], dep.lower()
            valid(key not in seen, location)
            seen.add(key)
            for asset in ("include", "exclude"):
                match(edge[asset], r"(?:[A-Za-z]+(?:,[A-Za-z]+)*)?", location + "." + asset)
            if dep.lower().startswith("du.") or dep in names:
                require(dep in names, location + ".packageId")
                match(edge["range"], rf"\[{VERSION}\]", location + ".range")
            else:
                match(edge["range"], r"[0-9]+(?:\.[0-9]+){1,3}(?:-[a-zA-Z0-9.]+)?", location + ".range")
        if baseline:
            match(row["sourceCommit"], COMMIT, name + ".sourceCommit")
            match(row["acceptanceSha256"], SHA, name + ".acceptanceSha256")
            if embedded:
                match(row["frozenSha256"], SHA, name + ".frozenSha256")
            for kind in (("main",) if embedded or signed else ("main", "symbols")):
                item = row[kind]
                fields(item, "path bytes sha256", name + "." + kind)
                relative(item["path"], name + "." + kind + ".path")
                match(item["sha256"], SHA, name + "." + kind + ".sha256")
                valid(type(item["bytes"]) is int and item["bytes"] > 0, name + "." + kind + ".bytes")
        table[name] = row
    if missing := sorted(names - table.keys()):
        raise Blocked("plan " + missing[0] + ".packages 缺少版本或已验基线")
    return table


def _graph(packages):
    graph = {}
    for name, row in packages.items():
        graph[name] = set()
        for edge in row["dependencies"]:
            dep = edge["id"]
            if dep in packages:
                version = packages[dep]["version"]
                require(edge["range"] == f"[{version}]", name + ".dependencies." + dep + ".range")
                require("-" in row["version"] or "-" not in version, name + ".dependencies." + dep + ".preview")
                graph[name].add(dep)
    return graph


def _order(graph):
    done = set()
    while pending := graph.keys() - done:
        ready = sorted((p for p in pending if graph[p] <= done), key=str.lower)
        require(ready, min(pending) + ".dependencies.cycle")
        yield from ready
        done.update(ready)


def _version(version):
    core, _, preview = version.partition("-preview.")
    return (*map(int, core.split(".")), not preview, int(preview or 0))


def _key(row, kind="main"):
    return dict(packageId=row["packageId"], version=row["version"], kind=kind)


def _select(previous, packages, request, scenarios, pins):
    before = _graph(previous)
    graph = _graph(packages)
    ordered = list(_order(graph))
    changed = {}
    for name in ordered:
        row, old = packages[name], previous[name]
        require(before[name] == graph[name], name + ".dependencies")
        for key in ("repository", "project", "assemblyName", "rootNamespace", "frameworks"):
            require(row[key] == old[key], name + "." + key)
        proposed = request["versions"].get(name)
        require(not proposed or proposed == row["version"], name + ".request.version")
        causes = graph[name] & changed.keys()
        if row["version"] == old["version"]:
            require(not causes, name + ".version")
            for key in ("inputSha256", "dependencies"):
                require(row[key] == old[key], name + "." + key)
            continue
        require(proposed or causes, name + ".request.versions")
        require(_version(row["version"]) > _version(old["version"]), name + ".version")
        changed[name] = "requested" if proposed else "exact-dependency"

    return _partition(previous, packages, graph, ordered, changed, scenarios, pins)


def _partition(previous, packages, graph, ordered, changed, scenarios, pins, *, main=False):
    # 受影响的下游已在前置之后逐层处理，再从场景入口逆序补齐全部消费前置。
    closure = {name for scenario in scenarios for name in scenario["packages"]}
    for name in reversed(ordered):
        if name in closure:
            closure.update(graph[name])
    if missing := sorted(changed.keys() - closure):
        raise Blocked("plan " + missing[0] + ".scenarios 缺少消费覆盖")
    upload, reuse, excluded = [], [], []
    for name in ordered:
        row = packages[name]
        requires = [_key(packages[dep]) for dep in sorted(graph[name], key=str.lower)]
        for kind in (("main",) if main else ("main", "symbols")):
            item = _key(row, kind) | dict(prerequisites=requires if kind == "main" else [_key(row)],
                                           dependencies=row["dependencies"])
            if name in changed:
                upload.append(item | dict(reason=changed[name], sequence=len(upload) + 1))
            elif name in closure:
                old = previous[name]
                item.update(reason="verified-baseline", **old[kind])
                if main:
                    item.update(sourceCommit=old["sourceCommit"], acceptanceSha256=old["acceptanceSha256"],
                                delivery=old.get("delivery", "independent"))
                    if "frozenSha256" in old:
                        item["frozenSha256"] = old["frozenSha256"]
                reuse.append(item)
            else:
                excluded.append(item | dict(reason="outside-closure"))
    checks = dict(required=sorted(MAIN_CHECKS if main else CHECKS), scenarios=scenarios,
                  emptyReason=None if upload else "unchanged")
    plan = dict(schemaVersion=API_VERSION, bindings=dict(pins), upload=upload, reuse=reuse, excluded=excluded,
                checks=checks)
    if main:
        plan["consumption"] = [_key(packages[n]) for n in ordered if n in closure]
    return plan


def plan(inputs, pins, *, roots):
    """独立原字节绑定和实际基线一致后，生成仅供确认的计划。"""
    docs = checked_inputs(inputs, pins, required=ROLES)
    checked_roots(roots)
    policy, request, baseline = docs["policy"], docs["request"], docs["baseline"]
    names = _policy(policy, request, baseline)
    previous = _table(baseline, names, baseline=True)
    packages = _table(docs["versions"], names, baseline=False)
    scenarios = _scenarios(docs["scenarios"], request, policy, packages)
    if policy["product"] in packages:
        require(packages[policy["product"]]["version"].startswith(policy["releaseLine"] + "."), "versions.releaseLine")
    check_tools(roots["source"], docs["toolchain"])
    projects = {name: (row["repository"], row["project"]) for name, row in packages.items()}
    require({repo for repo, _ in projects.values()} == policy["repositories"].keys(), "policy.repositories")
    expected = project_tables(roots=roots, source=docs["source"], policy=policy, baseline_id=baseline["baselineId"],
                              manifest_sha256=baseline["manifestSha256"], projects=projects,
                              targets={name: row["version"] for name, row in packages.items()})
    for table, actual in zip((previous, packages), expected):
        for item in actual["packages"]:
            name = item["packageId"]
            for field, value in item.items():
                require(table[name][field] == value, name + "." + field)
    result = _select(previous, packages, request, scenarios, pins)
    return dict(schemaVersion=API_VERSION, bindings=dict(pins), blocked=False, blockers=[], writeOperations=False,
                externalReads=False, externalWrites=False, plan=result, planSha256=digest(encode(result)))


def confirmed_plan(inputs, pins, *, roots):
    """制备或核验前，复核独立确认的原始计划字节。"""
    checked_inputs(inputs, pins, required=ROLES | {"plan"})
    report = plan({k: inputs[k] for k in ROLES}, {k: pins[k] for k in ROLES}, roots=roots)
    require(report["planSha256"] == pins["plan"] and encode(report["plan"]) == inputs["plan"], "planSha256")
    return report["plan"]


def _pdb(item, package, field):
    fields(item, "path sha256 guid stamp age", field)
    path = relative(item["path"], field + ".path")
    require(path in {f"lib/{tfm}/{package['assemblyName']}.pdb" for tfm in package["frameworks"]}, field + ".path")
    match(item["sha256"], SHA, field + ".sha256")
    match(item["guid"], r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", field + ".guid")
    valid(type(item["stamp"]) is int and 0 <= item["stamp"] < 2**32, field + ".stamp")
    valid(type(item["age"]) is int and item["age"] == 1, field + ".age")


def _same(left, right):
    # JSON 布尔值不能冒用整数序号，包括嵌套对象中的 schemaVersion。
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def check_frozen_scope(inputs, pins, *, roots):
    """仅核日常冻结范围与候选原件。调试身份、验收回执及许可须由各阶段独立核实。"""
    roles = ROLES | {"plan", "candidate", "manifest"}
    docs = checked_inputs(inputs, pins, required=roles)
    checked_roots(roots, candidate=True)
    plan_roles = ROLES | {"plan"}
    result = confirmed_plan({k: inputs[k] for k in plan_roles}, {k: pins[k] for k in plan_roles},
                            roots={k: v for k, v in roots.items() if k != "candidate"})
    return _frozen(docs, pins, roots, result)


def _frozen(docs, pins, roots, result):
    """两个入口各自核过计划、版本和来源后，共用同一份冻结范围检查。"""
    require(result["upload"], "manifest.upload")
    candidate, manifest = docs["candidate"], docs["manifest"]
    source, policy = docs["source"], docs["policy"]
    fields(candidate, "schemaVersion batchId planSha256 packages evidence", "candidate")
    match(candidate["batchId"], ID, "candidate.batchId")
    require(candidate["planSha256"] == pins["plan"], "candidate.planSha256")
    match(candidate["evidence"], SHA, "candidate.evidence")
    fields(manifest, "schemaVersion batchId mode product releaseLine createdAt source toolchain sourcePolicy "
           "packages policies", "manifest")
    expected = dict(batchId=candidate["batchId"], mode="daily", product=policy["product"],
                    releaseLine=policy["releaseLine"], toolchain=docs["toolchain"],
                    source=source | {"planSha256": pins["plan"], "candidateSha256": pins["candidate"]},
                    sourcePolicy=dict(target=docs["request"]["target"], repositories=policy["repositories"]),
                    policies=dict(policyId=policy["policyId"], policySha256=pins["policy"], symbols=policy["symbols"]))
    for key, value in expected.items():
        require(_same(manifest[key], value), "manifest." + key)
    timestamp = match(manifest["createdAt"], r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                      "manifest.createdAt")
    try:
        datetime.fromisoformat(timestamp)
    except ValueError:
        raise InvalidInput("manifest.createdAt 无效") from None

    versions = {row["packageId"]: row for row in docs["versions"]["packages"]}
    scope = result["upload"] + result["reuse"]
    for doc, size in ((candidate, len(scope)), (manifest, len(result["upload"]))):
        valid(isinstance(doc["packages"], list), "packages")
        require(len(doc["packages"]) == size, "packages.count")
    predecessor = None
    for item, actual in zip(scope, candidate["packages"]):
        name, kind = item["packageId"], item["kind"]
        package, key = versions[name], _key(item, kind)
        symbol = kind == "symbols"
        location = name + "." + kind
        reuse = "sequence" not in item
        role = "reuse" if reuse else "build"
        fields(actual, "packageId version kind path bytes sha256 sourceRole" + (" pdb" if symbol and not reuse else ""),
               location + ".candidate")
        require(all(actual[k] == v for k, v in key.items()) and actual["sourceRole"] == role,
                location + ".sourceRole")
        if reuse:
            require(all(_same(item[k], actual[k]) for k in ("path", "bytes", "sha256")), location + ".reuse")
            continue
        ext, sub = ("snupkg", "symbols") if symbol else ("nupkg", "feed")
        filename = f"{name}.{item['version']}.{ext}"
        require(actual["path"] == sub + "/" + filename, location + ".path")
        data = read(roots["candidate"], actual["path"], location)
        require(data and type(actual["bytes"]) is int and len(data) == actual["bytes"]
                and digest(data) == actual["sha256"], location + ".sha256")
        evidence = dict(preflight="evidence/preflight.json", authorization=None, cliReceipt=None,
                        acceptance=None, consumer=None, closure=None)
        repo = package["repository"]
        row = key | dict(sequence=item["sequence"], sourceRole=role, fileName=filename,
                         bytes=len(data), sha256=actual["sha256"], repository=policy["repositories"][repo],
                         sourceCommit=source["productionCommits"][repo], dependencies=item["dependencies"],
                         prerequisites=item["prerequisites"], predecessor=predecessor, status="PLANNED",
                         evidence=evidence, mainPackage=_key(package) if symbol else None)
        if symbol:
            _pdb(actual["pdb"], package, location + ".pdb")
            row["pdb"] = actual["pdb"]
        frozen = manifest["packages"][item["sequence"] - 1]
        valid(isinstance(frozen, dict), location + ".manifest")
        require(all(frozen.get(k) == v for k, v in key.items()), location + ".manifest.packageKey")
        fields(frozen, " ".join(row), location + ".manifest")
        for field, value in row.items():
            require(_same(frozen[field], value), location + ".manifest." + field)
        predecessor = key
    return result
