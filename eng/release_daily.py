"""隔离日常路径的共同身份、许可和原件约定。不会产生批准、许可或凭据。"""

from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import r5_oidc as oidc
from release_contract import API_VERSION, Blocked, InvalidInput, encode
from release_mapping import SHA, digest, fields, match, read, require, valid

DAILY_TOOLS = {"eng/" + name + ".py" for name in
               ("release_progress", "release_publish", "release_daily", "r5_oidc")}
KEY = ("packageId", "version", "kind")
STAGES = {
    "preflight": "PREFLIGHTED", "intent": "PREFLIGHTED", "dispatch": "PREFLIGHTED",
    "credential": "AUTHORIZED", "permit": "AUTHORIZED", "start": "UPLOADING",
    "cliReceipt": "UPLOADING", "revoked": "UPLOADING", "acceptance": "ACCEPTED",
    "pending": "PENDING_PUBLIC_INDEX", "observation": "ACCEPTED", "signature": "PUBLIC_VERIFIED",
    "consumer": "CONSUMER_VERIFIED", "closure": "CLOSED",
}
NEXT_STAGE = dict(zip(STAGES, list(STAGES)[1:]))
VERIFY = ("observation", "signature", "consumer", "closure")
PUBLISHER = "isolated-maintainer"


def same(value, expected, field):
    require(encode(value) == encode(expected), field)


def timestamp(value):
    match(value, r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", "daily.utc")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise InvalidInput("日常记录时间无效") from None


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def directories(roots):
    valid(isinstance(roots, dict), "daily.roots")
    for name, folder in roots.items():
        valid(isinstance(folder, Path) and folder.is_absolute(), "daily.root")
        require(folder.is_dir() and folder.resolve() == folder
                and all(not folder.is_relative_to(other) for k, other in roots.items() if k != name),
                "daily.root")


def key(item):
    return {k: item[k] for k in KEY}


def scope(item):
    return key(item) | dict(sequence=item["sequence"], sha256=item["sha256"])


def binding(manifest, pins):
    return dict(schemaVersion=API_VERSION, target="isolated", batchId=manifest["batchId"],
                manifestSha256=pins["manifest"], policySha256=pins["policy"],
                publisher=PUBLISHER, executionCommit=manifest["source"]["executionCommit"])


def permission(manifest, pins, approval, authorization, item, at, action):
    common = binding(manifest, pins)
    fields(approval, " ".join(common) + " preflightSha256 tools", "approval")
    match(approval["preflightSha256"], SHA, "approval.preflightSha256")
    tools = approval["tools"]
    valid(isinstance(tools, dict) and tools.keys() == DAILY_TOOLS, "approval.tools")
    for pin in tools.values():
        match(pin, SHA, "approval.tools")
    same(approval, common | dict(preflightSha256=pins.get("evidence", approval["preflightSha256"]),
                                 tools=tools), "approval")
    fields(authorization, " ".join(common) + " approvalSha256 items action validFrom validUntil", "authorization")
    start, end = authorization["validFrom"], authorization["validUntil"]
    require(timestamp(start) <= timestamp(at) < timestamp(end) and at >= manifest["createdAt"],
            "authorization.window")
    items = authorization["items"]
    valid(isinstance(items, list) and items and isinstance(items[0], dict), "authorization.items")
    first = items[0].get("sequence")
    valid(type(first) is int and first > 0, "authorization.sequence")
    allowed = manifest["packages"][first - 1:first - 1 + len(items)] if action == "publish" else [item]
    expected = [scope(r) for r in allowed]
    require(scope(item) in expected, "authorization.scope")
    same(authorization, common | dict(approvalSha256=digest(encode(approval)), action=action, items=expected,
                                      validFrom=start, validUntil=end), "authorization")


def location(manifest, item, created):
    return "-".join((manifest["batchId"], item["packageId"], item["kind"],
                     created.replace("-", "").replace(":", "")))


def ledger_name(manifest):
    return manifest["batchId"] + "-ledger.json"


def cli_binding(manifest, item, intent, run):
    return dict(intent=intent, workflowCommit=manifest["source"]["executionCommit"], runId=run,
                runAttempt=1, packageId=item["packageId"], packageVersion=item["version"],
                kind="snupkg" if item["kind"] == "symbols" else "nupkg", fileName=item["fileName"],
                uploadSha256=item["sha256"], bytes=item["bytes"])


def transcript(requests):
    """仅从固定阶段和状态码重建隔离传输输出，不保存自由文本。"""
    valid(isinstance(requests, list), "cli.requests")
    lines = []
    endpoints = {phase: (method, url) for url, (method, phase) in oidc.NUGET_REQUESTS.items()}
    for row in requests:
        fields(row, "phase status", "cli.request")
        phase, status = row["phase"], row["status"]
        valid(isinstance(phase, str) and phase in endpoints, "cli.target")
        method, url = endpoints[phase]
        lines.append(f"{method} {url}")
        if status is not None:
            valid(type(status) is int and 100 <= status <= 599, "cli.status")
            lines.append(f"{status} {url} 1ms")
    return "\n".join(lines)


def cli_outcome(record, bound):
    fields(record, "intent workflowCommit runId runAttempt packageId packageVersion kind fileName uploadSha256 "
           "bindingSha256 sdk started exitCode requests result", "cli.receipt")
    code, requests = record["exitCode"], record["requests"]
    valid(type(code) is int, "cli.exit")
    parsed, result = oidc.cli_result(transcript(requests), bound["kind"] == "snupkg", code)
    checksum = digest(json.dumps(bound, sort_keys=True, separators=(",", ":")).encode())
    expected = {k: v for k, v in bound.items() if k != "bytes"}
    same(record, expected | dict(bindingSha256=checksum, sdk=oidc.SDK, started=True, exitCode=code,
                                 requests=parsed, result=result), "cli.receipt")
    return result


def archive(state, folder, item):
    raw = read(state, folder + "/" + item["fileName"], "isolated.archive")
    require(len(raw) == item["bytes"] and digest(raw) == item["sha256"], "isolated.archive")
    return raw


def registered(state, folder, bound):
    raw = read(state, folder + "/registration.json", "isolated.registration")
    require(raw == encode(dict(schemaVersion=1, target="isolated", owner=PUBLISHER,
                               binding=bound, listed=True)), "isolated.registration")
    return digest(raw)


def member(raw, path, kind):
    try:
        with ZipFile(BytesIO(raw)) as z:
            names = z.namelist()
            require(len(names) == len({n.lower() for n in names})
                    and ".signature.p7s" not in {n.lower() for n in names}
                    and [n for n in names if n.endswith((".dll", ".pdb"))] == [path], "isolated." + kind)
            return digest(z.read(path))
    except (BadZipFile, KeyError, OSError) as error:
        raise Blocked("隔离回读归档或成员不完整") from error


def observation(item, raw, main, dll):
    """传输替身的逐字节回读。主符仍须与同一份本地实测原件对应。"""
    symbol = item["kind"] == "symbols"
    result = dict(source="isolated", downloadSha256=digest(raw), mainSha256=digest(main),
                  dllSha256=member(main, dll, "dll"), registration="isolated-listed")
    if symbol:
        pdb = item["pdb"]
        require(member(raw, pdb["path"], "pdb") == pdb["sha256"], "isolated.pdb")
        result["pdb"] = pdb
    require(result["downloadSha256"] == item["sha256"], "isolated.download")
    return result


def conclusions(observed, preflight):
    return dict(signature=dict(repositorySignature="unchecked", servicePdb="unchecked",
                                trust="offline-pinned", downloadSha256=observed["downloadSha256"]),
                consumer=dict(scope="local", preflightSha256=preflight, mainSha256=observed["mainSha256"],
                              dllSha256=observed["dllSha256"], publicConsumption="unchecked"),
                closure=dict(externalWrites=False, credential="revoked", scope="isolated"))
