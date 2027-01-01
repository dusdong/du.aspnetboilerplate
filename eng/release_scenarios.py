"""第三版受信消费场景。只接受已复核的计划、生产文档和工具目录。"""

import json
from pathlib import Path
import re

from release_mapping import ID, SHA, VERSION, _json, fields, match, read, require
from verify import read_json, sha256


_VERSION = "eng/release-probe/Version.cs"
_SIGNED = "eng/signed-106/Probe.cs"
_READY = "eng/ready-106/Scenarios.cs"
_TEMPLATE = "eng/release-probe/Consumer.cs.in"
_DRIVERS = "eng/release-probe/driver-lock.json"
_REGISTRY = "eng/release-probe/scenarios.json"
SCENARIO_TOOLS = {_REGISTRY, "eng/release_scenarios.py", _VERSION, _SIGNED, _READY, _TEMPLATE, _DRIVERS}


def _registry():
    """登记与工具共同核准，批次只提供已核工程身份，无权提供代码或选择登记路径。"""
    raw = read(Path(__file__).resolve().parents[1], _REGISTRY, "scenarios.registry")
    data = _json(raw, "scenarios.registry")
    fields(data, "schemaVersion profiles assemblies", "scenarios.registry")
    require(type(data["schemaVersion"]) is int and data["schemaVersion"] == 1, "scenarios.registry")
    fields(data["profiles"], "basic integration", "scenarios.profiles")
    for name, group in data["profiles"].items():
        fields(group, "required optional", "scenarios." + name)
        require(all(isinstance(values, list) and all(isinstance(b, str) and b for b in values)
                    for values in group.values()) and group["required"], "scenarios." + name)
    require(isinstance(data["assemblies"], dict), "scenarios.assemblies")
    for assembly, item in data["assemblies"].items():
        match(assembly, ID, "scenarios.assembly")
        fields(item, "repository behavior frameworks", assembly + ".scenario")
        require(assembly != "Probe" and isinstance(item["frameworks"], dict) and isinstance(item["behavior"], str),
                assembly + ".scenario")
    return data


def _capabilities(names, registry):
    """同一调用可覆盖多个程序集，实载和断点仍须分别比对。"""
    entries = registry["assemblies"]
    require(names and names <= entries.keys(), "consumer.coverage")
    behaviors = {entries[name]["behavior"] for name in names}
    profiles = [name for name, group in registry["profiles"].items()
                if set(group["required"]) <= behaviors <= set(group["required"] + group["optional"])]
    require(len(profiles) == 1, "scenarios 缺少或无法唯一确定调用组合 " + ", ".join(sorted(behaviors)))
    # 这两种入口都会调用工作单元，整线还直接依赖日志及作业插桩。
    require("unit-of-work" in behaviors and (profiles[0] != "integration"
            or {"file-log", "hangfire-span"} <= behaviors), "scenarios.probe")
    return profiles[0], behaviors


def select(plan):
    """按已验选件闭包逐目标登记，每个目标须有适用行为，新制目标还须有独立断点。"""
    topology = plan["topology"]
    require(plan["schemaVersion"] == topology["schemaVersion"] == 3, "scenarios.schema")
    if not plan["upload"]:
        return []
    registry = _registry()
    targets = []
    for action in ("upload", "reuse"):
        for row in plan[action]:
            name = row["packageId"]
            entry = topology["projects"][name]
            assembly = entry["assemblyName"]
            require(entry["frameworks"], name + ".frameworks")
            for tfm in entry["frameworks"]:
                key = f"{name}/{tfm}/{assembly}"
                require(topology["probes"].get(name) == "consumer", key + ".consumer")
                item = registry["assemblies"].get(assembly)
                require(item and entry["repository"] == item["repository"] and tfm in item["frameworks"]
                        and item["behavior"] and any(item["behavior"] in group["required"] + group["optional"]
                                                     for group in registry["profiles"].values()), key + ".scenario")
                if action == "upload":
                    point = item["frameworks"][tfm]
                    require(isinstance(point, dict) and point.keys() == {"document", "line"}
                            and type(point["line"]) is int and point["line"] > 0
                            and isinstance(point["document"], str)
                            and re.fullmatch(rf"/_/(?:{ID}/)*{ID}\.cs", point["document"]), key + ".breakpoint")
                else:
                    require(row["delivery"] == "independent", key + ".reuse")
                    point = None
                targets.append(dict(packageId=name, tfm=tfm, assembly=assembly, behavior=item["behavior"], point=point))
    names = {r["assembly"] for r in targets}
    require(len(names) == len(targets), "scenarios.duplicate")
    # 现有调试器给每份文档设置一个断点，禁止后写覆盖先前模块的登记。
    documents = [r["point"]["document"] for r in targets if r["point"]]
    require(len(documents) == len(set(documents)), "scenarios.duplicate-document")
    _capabilities(names, registry)
    return targets


def breakpoints(targets, documents):
    """用检查器已核嵌源、Source Link 与提交的文档逐目标绑定，不借用其他包的文档。"""
    points = {}
    for row in targets:
        if row["point"] is None:
            continue
        key = (row["packageId"], row["tfm"], row["assembly"])
        label = "/".join(key) + ".breakpoint"
        matches = [d for d in documents.get(key, []) if d["document"] == row["point"]["document"]]
        require(len(matches) == 1 and row["assembly"] not in points, label)
        doc, = matches
        match(doc["sha256"], SHA, label)
        points[row["assembly"]] = doc | row["point"]
    return points


def drivers(root, targets, external):
    """返回探针专用追加锁和直接引用。制包锁中的 SqlServer 只增加直接引用。"""
    names = {r["assembly"] for r in targets}
    profile, behaviors = _capabilities(names, _registry())
    if "hangfire-span" not in behaviors:
        return {}, {}
    lock = json.loads(read(root, _DRIVERS, "drivers"))
    required = ["Hangfire.InMemory"]
    if profile == "integration":
        required.extend(["Microsoft.EntityFrameworkCore.Sqlite", "Microsoft.EntityFrameworkCore.SqlServer"])
    else:
        lock = {f: pin for f, pin in lock.items() if f.startswith("hangfire.inmemory.")}
    for filename, pin in lock.items():
        require(external.get(filename, pin) == pin, filename + ".driver")
        match(pin, SHA, filename + ".driver")
    refs = {}
    for name in required:
        pattern = re.escape(name.lower()) + rf"\.({VERSION})\.nupkg"
        versions = [m[1] for f in external | lock if (m := re.fullmatch(pattern, f))]
        require(len(versions) == 1, name + ".driver")
        refs[name] = versions[0]
    return lock, refs


def _part(text, start, end):
    require(text.count(start) == 1 and text.count(end) == 1 and text.index(start) < text.index(end),
            "probe.fragment." + start)
    return text[text.index(start):text.index(end)]


def _text(root, name):
    return read(root, name, "probe." + name).decode("utf-8-sig").replace("\r\n", "\n")


def probe(root, targets):
    """生成单份 Program.cs，复用既有断言。按场景组合受信片段，不接受批次代码。"""
    names = {r["assembly"] for r in targets}
    registry = _registry()
    profile, behaviors = _capabilities(names, registry)
    version = _text(root, _VERSION)
    template = _text(root, _TEMPLATE)
    # 保留 Abp.* 整族的额外实载检查，其他受控程序集一律从工具登记取名。
    exact = sorted(a for a in registry["assemblies"] if not a.lower().startswith("abp."))
    template = template.replace("/* ASSEMBLIES */", "".join(" or " + json.dumps(a) for a in exact))
    defines = ["MAIN_PDB"]
    imports = ["using Abp.Dependency;", "using Abp.Domain.Uow;", "using Abp.Modules;"]
    if "file-log" in behaviors:
        imports.append("using Abp.Castle.Logging.Log4Net;")
    else:
        defines.append("NO_LOG")
    core = _part(version, "#if MAIN_PDB", "#if DB_CONTEXT_MATCHER\nvar matcher")
    types = version[version.index("static void Check("):]
    query = telemetry = ""
    if "hangfire-span" in behaviors:
        defines.append("OTEL")
        signed = _text(root, _SIGNED)
        imports.append(_part(signed, "using Hangfire;", "using Microsoft.EntityFrameworkCore;"))
        telemetry = _part(signed, "var receiver =", "var natural =")
        telemetry, changes = re.subn(
            r'(?m)^settings\["OpenTelemetry:Service:Version"\] = .*;$',
            'settings["OpenTelemetry:Service:Version"] = typeof(OpenTelemetrySetup).Assembly.GetName().Version.ToString();',
            telemetry)
        require(changes == 1, "probe.telemetry.version")
        types += _part(signed, "public static class CheckJob", "class Row :")
        if profile == "integration":
            defines.extend(["FULL", "DB_CONTEXT_MATCHER"])
            imports.extend([_part(signed, "using Abp.Application.Services;", "using Hangfire;"),
                            "using System.Linq.Dynamic.Core.Exceptions;", "using Microsoft.EntityFrameworkCore;"])
            core = _part(version, "#if MAIN_PDB", "using var ioc =") + _part(
                version, "#if DB_CONTEXT_MATCHER\nvar matcher", "var connections =")
            query = _part(signed, "var service =", "var receiver =")
            scenarios = _text(root, _READY)
            socket = "using var socket = new ClientWebSocket();"
            require(scenarios.count(socket) == 1, "probe.ready.socket")
            scenarios = scenarios.replace(socket, socket + "\n        socket.Options.Proxy = null;")
            types += signed[signed.index("class Row :"):] + "\nnamespace Integration {\n" + scenarios + "\n}\n"
            imports.append("using Integration;")
    for marker, body in (("IMPORTS", "\n".join(imports)), ("CORE", core), ("QUERY", query),
                         ("TELEMETRY", telemetry), ("TYPES", types)):
        require(template.count("// " + marker) == 1, "probe.template." + marker)
        template = template.replace("// " + marker, body)
    return ("".join("#define " + flag + "\n" for flag in defines) + template).encode()


def runtime(work, output, expected):
    """校验常规消费或断点会话的原始回执。expected 为归档与输出独立核得的程序集摘要，含 Probe。"""
    receipt = read_json(work / "runtime.json")
    names = expected.keys() - {"Probe"}
    require("Probe" in expected, "consumer.coverage")
    profile, behaviors = _capabilities(names, _registry())
    loaded = receipt["loaded"]
    require(len(loaded) == len(expected) and {a["name"] for a in loaded} == expected.keys(), "consumer.loaded")
    for entry in loaded:
        name = entry["name"]
        path = output / (name + ".dll")
        require(entry["standard"] is True and entry["path"] == str(path)
                and entry["sha256"] == sha256(path) == expected[name], name + ".runtime")
        entry["path"] = str(path.relative_to(work))
    require(type(receipt["pid"]) is int and receipt["pid"] > 0, "consumer.pid")
    if "hangfire-span" in behaviors:
        require(receipt.get("job") is True and type(receipt.get("jobSpans")) is int
                and receipt["jobSpans"] == 1, "consumer.hangfire-span")
    if profile == "integration":
        behavior = {
            "completed": 1, "tenants": [1, 2], "adapted": 7, "cache": "n:Local,c:probe-key",
            "output": ["INFO probe", "INFO HttpRequestCompleted"], "rounded": 1.24, "job": 42,
            "extensions": {"ldap": 7, "pageSize": "20", "mime": "probe", "year": 2026, "identity": False},
            "web": {"state": "active", "tokens": [302, 200, 200], "connections": 2},
        }
        require(json.dumps(receipt.get("scenarios"), sort_keys=True) == json.dumps(behavior, sort_keys=True)
                and receipt.get("matched") == "ProbeContext", "consumer.integration")
        require(receipt.get("Id") == 2 and receipt.get("mapped") == 3
                and receipt.get("cleaned") == ["<b>ok</b>child", "<b>ok</b>"]
                and all(s in receipt.get("sql", "") for s in ("ORDER BY [r].[Name], [r].[Id] DESC", "OFFSET ", "FETCH NEXT ")),
                "consumer.mapping")
        lines = behavior["output"]
    else:
        lines = ["INFO probe"] if "file-log" in behaviors else []
        require(receipt.get("completed") == 1 and receipt.get("lines") == lines, "consumer.unit-of-work")
    if lines:
        require((output / "probe.log").read_text().splitlines() == lines, "consumer.logging")
    return receipt
