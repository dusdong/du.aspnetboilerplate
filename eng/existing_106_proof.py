"""10.6 单件原件、历史请求与覆盖窗口。摘要不能代替维护者独立核实官方来源。"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
import re

from observe_106 import unique
import r5_oidc
from verify import require

CHANNELS = {"local-cli", "other-cli", "web", "actions-oidc", "automation", "other", "nuget"}
# 仅固定已核外部历史下限，不替维护者推断不存在其他尝试。
KNOWN = {3: [(201, 0)], 4: [(403, 1), (201, 0)], 13: [(201, 0)]}


def now():
    return datetime.now(timezone.utc)


def utc(value):
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value),
            "须指定完整 UTC 时间")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def exact(data, keys):
    require(type(data) is dict and data.keys() == set(keys.split()), "证明字段缺失或多余，预期 " + keys)


def same(actual, expected, message):
    # JSON 的 true、1、1.0 必须区分。
    require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), message)


def text(value):
    require(isinstance(value, str) and value.strip() == value and value, "原件定位或标识缺失")
    return value


def digest(raw):
    return sha256(raw).hexdigest()


def regular(path):
    require(path.absolute() == path.resolve(strict=True) and path.is_file() and path.stat().st_nlink == 1,
            "原件必须为无链接的普通文件")
    return path


def read(path, expected):
    raw = regular(path).read_bytes()
    require(raw.strip() and digest(raw) == expected, "原件为空或独立摘要不符")
    return raw


def json_bytes(raw):
    return json.loads(raw, object_pairs_hook=unique)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    return digest(raw)


def ref(name, data):
    return {"reference": name, "bytes": len(data), "sha256": digest(data)}


class Originals:
    """逐项读、校验并按需封存。只保留索引引用的文件，不复制 HOME 或构建目录。"""

    def __init__(self, root, destination=None):
        self.root = root
        self.destination = destination
        self.used = set()

    def get(self, item, *, allow_empty=False):
        exact(item, "reference bytes sha256")
        name = item["reference"]
        require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*(?:/[a-zA-Z0-9][a-zA-Z0-9._-]*)*", name)
                and name.casefold() not in self.used, "原件路径越界、重复或含别名")
        self.used.add(name.casefold())
        path = self.root / name
        raw = regular(path).read_bytes() if allow_empty else read(path, item["sha256"])
        same(item, ref(name, raw), "原件长度或摘要不符")
        if self.destination:
            path = self.destination / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write(path, raw)
            parent = path.parent
            while parent != self.destination:
                parent = parent.parent
                sync_dir(parent)
        return raw


def cli_events(subject, output, code):
    symbol = subject["kind"] == "snupkg"
    target = "symbol-push" if symbol else "package-push"
    endpoint = "https://www.nuget.org/api/v2/" + ("symbolpackage" if symbol else "package")
    expected = f"Pushing {subject['fileName']} to '{endpoint}'..."
    # HTTP 分类只区分目标种类，不能证明该进程实际选择的文件名。
    identities = [line.strip() for line in output.splitlines()
                  if re.search(r"\bPushing\b|\.s?nupkg\b", line, re.I)]
    require(identities == [expected] and output.index(expected) < output.find("PUT "),
            "外部 CLI 缺唯一归档身份、目标不符或混入其他件")
    parsed, result = r5_oidc.cli_result(output, symbol, code)
    events = [e["status"] for e in parsed if e["phase"] == target]
    return events, result


def history(store, subject, attempts, window):
    """每次进程和每个 PUT 分列，409、错目标、缺响应等不能被后续成功掩盖。"""
    require(type(attempts) is list and attempts, "缺外部尝试及请求原件")
    requests = {}
    operations, known = set(), []
    previous = utc(window["historyFrom"])
    for index, item in enumerate(attempts):
        exact(item, "channel operation at sha256 stdout exitCode exitFile requests")
        moment = utc(item["at"])
        require(previous < moment <= utc(window["exclusiveFrom"]), "外部尝试时间或顺序不符")
        previous = moment
        key = text(item["operation"])
        require(key not in operations and item["channel"] in CHANNELS - {"nuget"}
                and item["sha256"] == subject["sha256"], "重复尝试、未知渠道或错件")
        operations.add(key)
        code = item["exitCode"]
        require(type(code) is int and store.get(item["exitFile"]).decode().strip() in
                (str(code), "exit_code=" + str(code)), "进程退出原件不符")
        output = store.get(item["stdout"]).decode()
        events, result = cli_events(subject, output, code)
        require(result == ("success" if index == len(attempts) - 1 else "failed")
                and type(item["requests"]) is list and len(events) == len(item["requests"]) > 0,
                "外部 CLI 请求、退出结果或冲突未核清")
        for request, status in zip(item["requests"], events):
            exact(request, "id status")
            rid = text(request["id"])
            require(rid not in requests and type(request["status"]) is int and status == request["status"],
                    "外部目标请求缺失、重复或响应不符")
            requests[rid] = (item["channel"], status)
        require(not any(status in (201, 202) for status in events[:-1]) and
                (result == "success" or events[-1] not in (201, 202)), "历史受理响应与失败结果冲突")
        known.append((events[-1], code))
    expected = KNOWN.get(subject["sequence"], [])
    require(not expected or known[-len(expected):] == expected, "已知首次失败或后次 201 未完整保留")
    return requests


def sources(store, subject, record, requests, start, end, refreshed_after):
    official = record["official"]
    exact(official, "source locator obtainedAt subject publisher events original")
    same(official["subject"], subject, "官方原件错绑")
    require(official["source"] in ("nuget.org-publisher", "nuget.org-support")
            and official["publisher"] == r5_oidc.OWNER and text(official["locator"])
            and refreshed_after <= utc(official["obtainedAt"]) <= end, "官方来源、发布者或复查时间不符")
    store.get(official["original"])
    events = official["events"]
    require(type(events) is list and len(events) == len(requests), "缺官方请求处理记录")
    for (rid, (_, status)), event in zip(requests.items(), events):
        outcome = "current" if rid == next(reversed(requests)) else "closed-no-conflict"
        same(event, {"id": rid, "status": status, "outcome": outcome}, "官方历史未终结、存在冲突或缺当前件")
    channels = record["channels"]
    exact(channels, " ".join(sorted(CHANNELS)))
    for channel, check in channels.items():
        exact(check, "subjects locator from through pages totalPages complete pending conflicts requestIds original")
        actors = check["subjects"]
        require(type(actors) is list and actors and all(text(a) for a in actors) and len(actors) == len(set(actors))
                and text(check["locator"]) and utc(check["from"]) <= start and utc(check["through"]) == end
                and type(check["totalPages"]) is int and check["totalPages"] > 0 and check["complete"] is True
                and check["pending"] == [] and check["conflicts"] == [], "渠道覆盖、权限或在途未核清 " + channel)
        pages = check["pages"]
        require(type(pages) is list and len(pages) == check["totalPages"]
                and all(type(v) is int and v == i for i, v in enumerate(pages, 1)), "渠道分页不完整")
        same(check["requestIds"], [key for key, (source, _) in requests.items() if channel in ("nuget", source)],
             "渠道与官方历史请求不符 " + channel)
        store.get(check["original"])


def verify_proof(proof, store, binding, first, at):
    init = binding["action"] == "seal" and binding["subject"]["sequence"] == 13
    exact(proof, "schemaVersion action subject operator window first official channels attempts consumption" +
          (" initialization" if init else ""))
    same(proof["schemaVersion"], 1, "不支持的证明版本")
    subject = binding["subject"]
    same(proof["subject"], subject, "证明错件")
    require(proof["action"] == binding["action"] and text(proof["operator"]), "操作或核准人不符")
    if init:
        store.get(proof["initialization"])
    window = proof["window"]
    exact(window, "historyFrom exclusiveFrom checkedThrough expiresAt")
    start, exclusive, end, expires = [utc(window[k]) for k in ("historyFrom", "exclusiveFrom", "checkedThrough", "expiresAt")]
    require(start < exclusive <= utc(first["startedAt"]) <= utc(first["finishedAt"]) <= end <= at < expires,
            "首轮证明已过期、时间倒置或不在独占窗口")
    requests = history(store, subject, proof["attempts"], window)
    sources(store, subject, proof, requests, start, end, utc(first["finishedAt"]))
    consumption = proof["consumption"]
    exact(consumption, "subject checks original")
    same(consumption["subject"], subject, "消费证据错件")
    checks = ["official-cold-restore", "graph", "loaded", "behavior"]
    if subject["sequence"] in (13, 14):
        checks += ["hangfire", "otlp"]
    same(consumption["checks"], checks, "缺实际消费或调用证明")
    store.get(consumption["original"])
    return requests


def verify_recheck(store, raw, plan_sha, second_sha, second, proof, requests, at):
    check = json_bytes(raw)
    exact(check, "schemaVersion planSha256 secondSha256 checkedThrough official channels")
    same(check["schemaVersion"], 1, "末次版本不符")
    window = proof["window"]
    end = utc(check["checkedThrough"])
    require(check["planSha256"] == plan_sha and check["secondSha256"] == second_sha and
            utc(window["checkedThrough"]) < utc(second["startedAt"]) <= utc(second["finishedAt"]) <= end <= at
            < utc(window["expiresAt"]), "末次核查错绑、超时或未覆盖第二轮")
    sources(store, proof["subject"], check, requests, utc(window["historyFrom"]), end, utc(second["finishedAt"]))
    same(check["official"]["events"], proof["official"]["events"], "提交前官方处理状态变化")
    for name, channel in check["channels"].items():
        same(channel["subjects"], proof["channels"][name]["subjects"], "提交前渠道主体变化")
