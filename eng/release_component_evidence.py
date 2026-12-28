"""普通叶对的离线原件复核。只认隔离采集器，绝不把替身观察当作在线处置。"""

from types import SimpleNamespace

import release_daily as daily
import release_local as local
import release_publish as publisher
from release_contract import encode
from release_mapping import SHA, _json, digest, match, read, relative, require


def original(root, name, pin=None):
    raw = read(root, name, name)
    if pin is not None:
        require(digest(raw) == pin, name)
    doc = _json(raw, name)
    require(encode(doc) == raw, name)
    return doc


def save(root, name, doc):
    require(root.resolve() == root and root.is_dir(), "evidence.root")
    raw = encode(doc)
    publisher.durable(root / name, raw)
    return digest(raw)


def cold(docs, roots):
    """在原位置复算两份完整图及来源，含第三方缓存。实载、日志、命令和归档另由 local_proof 复核。"""
    root = roots["evidence"]
    lock = _json(read(roots["feed"], "external-lock.json", "feed"), "feed")
    log = docs["evidence"]["checks"]["packages"][local.LOG]
    pdb = docs["manifest"]["packages"][1]["pdb"]
    debug = log["debug"]
    require(debug["name"] == "Abp.Castle.Log4Net.pdb" and debug["age"] == pdb["age"]
            and debug["stamp"] == pdb["stamp"] and debug["guid"] == pdb["guid"].replace("-", "").upper()
            and log["pdb"] == pdb, "debug.identity")
    result = dict(pdbSha256=pdb["sha256"], dllSha256=log["dllSha256"])
    for label, role in (("candidate", "versions"), ("rollback", "baseline")):
        work = root / label
        rows = {r["packageId"]: r for r in docs[role]["packages"] if r["packageId"] in (local.CORE, local.LOG)}
        proof = docs["evidence"]["consumption"][label]
        sources = dict(feed=work / "feed", external=root / "external")
        cli = SimpleNamespace(work=work, cache=work / "cache", sources=sources, config=work / "NuGet.Config")
        approved = dict(lock)
        for name, row in rows.items():
            file = f"{name}.{row['version']}.nupkg"
            approved[file] = proof["graph"][name + "/" + row["version"]]["sha256"]
        deps = _json(read(work, "bin/Release/net10.0/Probe.deps.json", "deps"), "deps")
        for key in proof["graph"]:
            name, version = relative(key, "graph.key").split("/")
            file = f"{name}.{version}.nupkg"
            base = "cache/" + key.lower() + "/"
            read(work, base + file.lower(), "cache")
            metadata = work / base / ".nupkg.metadata"
            require(metadata.resolve() == metadata and metadata.is_file(), "metadata")
            read(sources["feed" if name in rows else "external"], file if name in rows else file.lower(), "source")
        actual = local.graph(cli, work / "obj/project.assets.json", rows, [local.LOG], approved, deps=deps["libraries"])
        daily.same(actual, proof["graph"], "consumer.graph")
        result[label] = dict(graphSha256=digest(encode(actual)), packages=len(actual),
                             runtimeSha256=match(proof["runtimeSha256"], SHA, "runtime"),
                             log="INFO probe", unitOfWork="completed", loaded=True)
    return result


def upload(attempt, manifest):
    events = {e["stage"]: e for e in attempt["events"]}
    bound = attempt["facts"]["dispatch"]
    return dict(role="upload", item=daily.scope(attempt), workflowCommit=manifest["source"]["executionCommit"],
                intent=attempt["intentId"], runId=bound["runId"], job="isolated-upload", attempt=1,
                startedAt=events["credential"]["at"], completedAt=events["credential"]["at"],
                uploadEndedAt=events.get("cliReceipt", events["revoked"])["at"])


def capture(root, subject, process):
    """采集器只观察一次性替身的清空状态。独存原件，外层另行固定原字节摘要。"""
    require(process.credential is None, "audit.credential")
    receipt = dict(schemaVersion=1, target="isolated", source="isolated-audit-A", subject=subject,
                   observedAt=daily.now(), result="cleared", conflict=False)
    return save(root, "audit.json", receipt)


def audit(root, subject, pin, now):
    match(pin, SHA, "audit")
    receipt = original(root, "audit.json", pin)
    at = receipt["observedAt"]
    daily.same(receipt, dict(schemaVersion=1, target="isolated", source="isolated-audit-A", subject=subject,
                             observedAt=at, result="cleared", conflict=False), "audit.binding")
    time = daily.timestamp
    require(time(subject["startedAt"]) <= time(subject["completedAt"])
            <= time(subject.get("uploadEndedAt", subject["completedAt"])) <= time(at) <= time(now), "audit.time")
    return dict(source="isolated-audit-A", observedAt=at, result="cleared", measuredPublic=None,
                sha256=pin, subject=subject)


def observations(root, kind, accepted, row, until, *, inspect=False):
    """复核每轮而非只信 ready 摘要。返回旧 verify 可复核的原始等待索引。"""
    folder = root / (kind + "-wait")
    start = original(folder, "start.json")
    index = original(folder, "index.json")
    refs = index.pop("observations")
    budget = publisher._Budget(dict(validUntil=until), accepted["at"], accepted["tick"], row["seconds"])
    expected = accepted["identity"] | dict(directory=folder.name, startedAt=accepted["at"],
        startedNs=accepted["tick"], waitSeconds=row["seconds"], validUntil=until, deadlineNs=budget.deadline,
        maxRounds=row["rounds"])
    daily.same(start, expected, "wait.start")
    pin = digest(encode(start))
    if inspect and index["status"] in ("timeout", "blocked"):
        # 失败目录仅供展示。拒绝由失败摘要恢复或暴露自由文本。
        require(len(refs) == index["rounds"] <= row["rounds"] and index["startSha256"] == pin
                and all(type(index[k]) is int and index[k] >= 0 for k in ("rounds", "queries", "elapsedNs")),
                "wait.count")
        count = 0
        for n, ref in enumerate(refs, 1):
            name = f"round-{n:08d}.json"
            record = original(folder, name, ref["sha256"])
            require(record["sequence"] == n and ref["path"] == name and record["startSha256"] == pin
                    and record["checks"].keys() <= {"index", "servicePdb"}, "wait.failed")
            count += len(record["checks"])
        require(count == index["queries"], "wait.queries")
        return dict(blocked=True, wait=index | dict(indexSha256=digest(encode(index | dict(observations=refs)))))
    require(0 < len(refs) <= row["rounds"], "wait.count")
    elapsed, previous, queries = 0, accepted["at"], 0
    for n, ref in enumerate(refs, 1):
        name = f"round-{n:08d}.json"
        record = original(folder, name, ref["sha256"])
        values = record["checks"]
        daily.same(ref, dict(path=name, sha256=digest(encode(record))), "wait.ref")
        require(isinstance(values, dict) and all(type(v) is bool for v in values.values())
                and values.keys() == ({"index", "servicePdb"} if kind == "symbols" and values["index"]
                                       else {"index"}), "wait.checks")
        ready = all(values.values())
        require(type(record["elapsedNs"]) is int and elapsed <= record["elapsedNs"]
                and daily.timestamp(previous) <= daily.timestamp(record["at"]) < daily.timestamp(until)
                and ready == (n == len(refs)), "wait.clock")
        elapsed, previous = record["elapsedNs"], record["at"]
        queries += len(values)
        daily.same(record, dict(sequence=n, at=previous, elapsedNs=elapsed, checks=values,
                                 result="ready" if ready else "pending", reason=None, startSha256=pin), "wait.round")
    require(elapsed <= index["elapsedNs"] < budget.deadline - budget.start
            and daily.timestamp(previous) <= daily.timestamp(index["endedAt"]) < daily.timestamp(until), "wait.end")
    daily.same(index, start | dict(startSha256=pin, status="ready", stage="visibility-complete", reason="ready",
                                  rounds=len(refs), queries=queries, elapsedNs=index["elapsedNs"],
                                  endedAt=index["endedAt"]), "wait.index")
    return dict(blocked=False, wait=index | dict(index="index.json",
                indexSha256=digest(encode(index | dict(observations=refs)))))
