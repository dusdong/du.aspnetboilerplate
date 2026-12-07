"""用冻结现场回执核对进程探针与宿主跟踪。"""

from pathlib import Path, PurePosixPath
import re
import runpy

from replay_r5_window_sources import ReplayError, read_bytes, read_json, require


SITE = Path("docs/maintenance/r5-site-runtime-evidence")
ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (SITE / "receipt.json").as_posix()
SUPPLEMENT = (SITE / "receipt-supplement.json").as_posix()
SUMS = (SITE / "SHA256SUMS").as_posix()
CUSTODIAN = "12 月 7 日 Samples 现场材料保管人"
OPERATOR = "本次复核执行者"
PREFIXES = {
    "source-host": "p2/run-2/source-host",
    "source-migrator": "p2/run-2/source-migrator",
    "target-host": "p3/target/target-host",
    "target-migrator": "p3/migration/target-migrator",
}
ANCHORS = {
    "Web.Host": "Microsoft.AspNetCore.Hosting",
    "Migrator": "Microsoft.AspNetCore.Identity",
}
CORE = "Microsoft.NETCore.App"
ASPNET = "Microsoft.AspNetCore.App"
SUMMARY = re.compile(
    r"^ +framework:'([^']+)', lowest requested version='([^']+)', found version='([^']+)', .*? folder=(.+)$",
    re.M,
)


def load_receipts():
    checker = runpy.run_path(str(ROOT / SITE / "verify.py"))
    checker["verify_checksums"]()
    receipt = checker["read"](ROOT / RECEIPT)
    supplement = checker["read"](ROOT / SUPPLEMENT)
    require(receipt["schemaVersion"] == supplement["schemaVersion"] == 1, SUMS, "现场回执版本不符")
    return receipt, supplement, checker["PROCESSES"]


def evidence(value, *references):
    return {"value": value, "references": list(references)}


def attempt(issues, field, action, custodian=CUSTODIAN):
    try:
        return action()
    except ReplayError as error:
        issues.append({"kind": error.kind, "field": field, "reference": error.reference,
                       "diagnostic": str(error), "custodian": custodian})
        return None


def build_identity(label, entry, receipt, supplement):
    label_ref = f"{RECEIPT}#processes.{label}"
    build_ref = f"{RECEIPT}#builds.{entry}"
    original_ref = f"{SUPPLEMENT}#builds.{entry}"
    process = receipt["processes"][label]
    build = receipt["builds"][entry]
    original = supplement["builds"][entry]
    tfm, role = entry.split("-", 1)
    require((process["tfm"], process["role"], process["exitCode"]) == (tfm, role, 0),
            label_ref, "进程角色、TFM 或退出回执不符")
    require(original["assets"]["target"] == tfm and
            original["deps"]["target"] == f".NETCoreApp,Version=v{tfm.removeprefix('net')}" and
            original["assets"]["sha256"] == build["assetsSha256"] and
            original["deps"]["sha256"] == build["depsSha256"],
            original_ref, "构建还原目标或发布依赖目标不符")

    stem = f"SimpleTaskSystem.{role}"
    dll = stem + ".dll"
    config = stem + ".runtimeconfig.json"
    require(PurePosixPath(original["entryDll"]["path"]).name == dll and
            original["entryDll"]["sha256"] == build["dllSha256"] == process["entrySha256"],
            original_ref + ".entryDll", "入口发布 DLL 或摘要不符")
    require(PurePosixPath(original["runtimeConfig"]["path"]).name == config and
            original["runtimeConfig"]["sha256"] == build["runtimeConfigSha256"],
            original_ref + ".runtimeConfig", "发布运行配置或摘要不符")
    require(original["publishManifest"]["sha256"] ==
            build["publishManifestSha256"] == process["publishManifestSha256"],
            original_ref + ".publishManifest", "发布清单摘要不符")
    baseline = f"{tfm.removeprefix('net')}.0"
    require(len(build["runtimeFrameworks"]) == 2 and
            {row["name"]: row["version"] for row in build["runtimeFrameworks"]} == {CORE: baseline, ASPNET: baseline},
            build_ref + ".runtimeFrameworks", "登记的两套框架请求基线不符")
    return {
        "tfm": evidence(tfm, label_ref + ".tfm", original_ref + ".assets", original_ref + ".deps"),
        "entryDll": evidence(dll, original_ref + ".entryDll"),
        "entrySha256": evidence(build["dllSha256"], label_ref + ".entrySha256", original_ref + ".entryDll"),
        "runtimeConfig": evidence(config, original_ref + ".runtimeConfig"),
        "runtimeConfigSha256": evidence(build["runtimeConfigSha256"], original_ref + ".runtimeConfig"),
        "publishManifestSha256": evidence(build["publishManifestSha256"], label_ref + ".publishManifestSha256",
                                          original_ref + ".publishManifest"),
        "requestedFrameworks": evidence({CORE: baseline, ASPNET: baseline}, build_ref + ".runtimeFrameworks"),
    }


def read_trace(data, reference):
    try:
        return data.decode("utf-8")
    except UnicodeError:
        raise ReplayError("semantic", reference, "宿主跟踪不是 UTF-8 文本") from None


def read_probe(data, reference):
    payload = read_json(data, reference)
    require(isinstance(payload, dict), reference, "探针须为 JSON 对象")
    return payload


def trace_application(trace, dll, config, reference):
    paths = re.findall(r"^App runtimeconfig\.json from \[([^\]\n]+)\]$", trace, re.M)
    field = reference + "#app"
    require(len(paths) == 1 and PurePosixPath(paths[0]).is_absolute() and PurePosixPath(paths[0]).name == dll,
            field + ".entryDll", "宿主跟踪中的入口 DLL 与发布入口不符")
    entry_path = PurePosixPath(paths[0])
    config_path = str(entry_path.with_name(config))
    lines = trace.splitlines()
    require(f"Runtime config [{config_path}] is valid=[1]" in lines and
            f"Executing as a framework-dependent app as per config file [{config_path}]" in lines,
            field + ".runtimeConfig", "跟踪未确认对应的框架依赖运行配置")
    return (entry_path, {"entryDll": dll, "runtimeConfig": config, "deployment": "framework-dependent",
                         "references": [field]})


def trace_rid(trace, expected, reference):
    rid_lists = re.findall(r"^Host RID list = \[\n\s+([^,\s]+),", trace, re.M)
    require(rid_lists and all(rid == expected for rid in rid_lists),
            reference, "宿主 RID 首选项与现场登记的 osx-arm64 不符")
    return rid_lists[0]


def trace_selection(trace, framework, summary, reference):
    rows = re.findall(r"^Chose FX version \[([^\]\n]+)\]$", trace, re.M)
    choices = [PurePosixPath(row) for row in rows if PurePosixPath(row).parent.name == framework]
    require(choices and summary[2] == choices[-1].name and PurePosixPath(summary[3]) == choices[-1] and
            choices[-1].parent.parent.name == "shared" and choices[-1].is_absolute(),
            reference, "最后一次框架选择与宿主跟踪汇总不符")
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", choices[-1].name) is not None,
            reference, "宿主所选共享框架版本无效")
    return choices[-1]


def trace_summary(trace, framework, reference):
    summaries = [row for row in SUMMARY.findall(trace) if row[0] == framework]
    require(len(summaries) == 1, reference, "缺少唯一的框架最终汇总")
    return summaries[0]


def checked_value(value, expected, reference, diagnostic):
    require(value == expected, reference, diagnostic)
    return value


def probe_pid(probe, expected, reference):
    pid = probe.get("pid")
    require(type(pid) is int and pid > 0 and pid == expected, reference, "探针 PID 与现场进程回执不符")
    return pid


def default_assembly(probe, name, digest, reference):
    rows = [row for row in probe["assemblies"] if isinstance(row, dict) and row.get("name") == name and
            row.get("context") == "Default" and row.get("isDefaultContext") is True]
    require(len(rows) == 1, reference + ".context", "默认加载上下文中未找到唯一的指定程序集")
    row = rows[0]
    path = PurePosixPath(row["path"]) if isinstance(row.get("path"), str) else PurePosixPath()
    require(path.is_absolute() and path.name == name + ".dll", reference + ".path", "探针程序集 DLL 路径不符")
    require(row.get("sha256") == digest, reference + ".sha256", "实载程序集摘要与现场回执不符")
    return path


def probe_assembly(probe, reference):
    require(isinstance(probe.get("assemblies"), list), reference,
            "探针缺少程序集数组")
    return probe


def loaded_anchor(probe, framework, anchor, receipt_row, expected_version, reference):
    recorded = receipt_row["loaded"]
    require(recorded["name"] == anchor and receipt_row["version"] == expected_version, reference,
            "现场回执所登记实载锚点或版本不符")
    path = default_assembly(probe, anchor, recorded["sha256"], reference)
    require(path.parts[-4:-1] == ("shared", framework, expected_version),
            reference + ".path", "探针共享框架路径与现场实载版本不符")
    return path


def check_framework(result, framework, anchor, expected, process, build, probe, probe_ref, trace, trace_ref):
    issues = result["issues"]
    field = f"shared.{framework}"
    loaded_ref = f"{probe_ref}#assemblies.{anchor}"
    selected_ref = f"{trace_ref}#frameworks.{framework}"
    data = {}
    result["shared"][framework] = data
    load_path = select_path = None
    if probe is not None:
        row = process["shared"][framework]
        load_path = attempt(issues, field + ".loaded", lambda: loaded_anchor(
            probe, framework, anchor, row, expected, loaded_ref))
        if load_path is not None:
            data["loaded"] = {
                "version": load_path.parent.name, "assembly": anchor, "sha256": row["loaded"]["sha256"],
                "context": "Default", "references": [loaded_ref, result["processReference"] + "." + field],
            }
    if trace is not None:
        summary = attempt(issues, field + ".summary", lambda: trace_summary(trace, framework, selected_ref))
        if summary is not None:
            baseline_ref = selected_ref + ".requestedVersion"
            requested = attempt(issues, field + ".requestedVersion", lambda: checked_value(
                summary[1], build["requestedFrameworks"]["value"][framework], baseline_ref,
                "跟踪请求基线与发布回执不符"))
            if requested is not None:
                data["requestedVersion"] = evidence(requested, baseline_ref, *build["requestedFrameworks"]["references"])
            select_path = attempt(issues, field + ".selected", lambda: trace_selection(
                trace, framework, summary, selected_ref + ".selectedVersion"))
            if select_path is not None:
                data["selected"] = {"version": select_path.name, "references": [selected_ref]}
    if load_path is not None and select_path is not None:
        match = attempt(issues, field + ".binding", lambda: checked_value(
            load_path.parent, select_path, selected_ref + ".binding", "框架最终选择与探针实载路径不符"))
        data["binding"] = {"status": "verified" if match is not None else "unverified",
                           "references": [loaded_ref, selected_ref]}


def check_entry(materials, label, prefix, result, receipt, supplement, process_specs):
    issues = result["issues"]
    entry, expected_version, _ = process_specs[label]
    process = receipt["processes"][label]
    process_ref = result["processReference"] = f"{RECEIPT}#processes.{label}"
    build = attempt(issues, "build", lambda: build_identity(label, entry, receipt, supplement), OPERATOR)
    result["build"] = build
    probe_ref = prefix + "-loaded.json"
    trace_ref = prefix + "-framework.log"
    probe_digest = process["loadedEvidenceSha256"]
    trace_digest = process["sourceEvidenceSha256"][PurePosixPath(trace_ref).name]
    result["materials"] = {
        "probe": {"reference": probe_ref, "expectedSha256": probe_digest,
                  "sha256Reference": process_ref + ".loadedEvidenceSha256"},
        "trace": {"reference": trace_ref, "expectedSha256": trace_digest,
                  "sha256Reference": process_ref + ".sourceEvidenceSha256." + PurePosixPath(trace_ref).name},
    }
    probe_data = attempt(issues, "probe", lambda: read_bytes(materials / probe_ref, probe_ref, probe_digest))
    trace_data = attempt(issues, "trace", lambda: read_bytes(materials / trace_ref, trace_ref, trace_digest))
    for name, data in (("probe", probe_data), ("trace", trace_data)):
        result["materials"][name]["status"] = "verified" if data is not None else "unverified"

    probe = trace = None
    probe_entry = trace_entry = None
    if probe_data is not None:
        # PID 与程序集数组的核对相互独立。
        payload = attempt(issues, "probe", lambda: read_probe(probe_data, probe_ref))
        if payload is not None:
            pid = attempt(issues, "pid", lambda: probe_pid(payload, process["pid"], probe_ref + "#pid"))
            if pid is not None:
                result["pid"] = evidence(pid, probe_ref + "#pid", process_ref + ".pid")
            probe = attempt(issues, "probe.assemblies", lambda: probe_assembly(payload, probe_ref + "#assemblies"))
    if trace_data is not None:
        trace = attempt(issues, "trace", lambda: read_trace(trace_data, trace_ref))
        if trace is not None:
            rid_ref = trace_ref + "#hostRid"
            rid = attempt(issues, "rid", lambda: trace_rid(trace, receipt["hostRid"], rid_ref))
            if rid is not None:
                result["rid"] = evidence(rid, rid_ref, RECEIPT + "#hostRid")

    if build is not None:
        dll = build["entryDll"]["value"]
        assembly = dll.removesuffix(".dll")
        dll_ref = probe_ref + "#assemblies." + assembly
        if probe is not None:
            digest = build["entrySha256"]["value"]
            probe_entry = attempt(issues, "entryDll.loaded", lambda: default_assembly(probe, assembly, digest, dll_ref))
            if probe_entry is not None:
                result["loadedEntry"] = {"name": dll, "sha256": digest, "context": "Default",
                                         "references": [dll_ref, *build["entrySha256"]["references"]]}
        if trace is not None:
            app = attempt(issues, "trace.app", lambda: trace_application(
                trace, dll, build["runtimeConfig"]["value"], trace_ref))
            if app is not None:
                trace_entry, result["traceApplication"] = app
        if probe_entry is not None and trace_entry is not None:
            same = attempt(issues, "entryDll.binding", lambda: checked_value(
                probe_entry, trace_entry, trace_ref + "#app.entryDll", "入口实载路径与宿主跟踪不符"))
            result["entryBinding"] = {"status": "verified" if same is not None else "unverified",
                                      "references": [dll_ref, trace_ref + "#app"]}
        for framework, anchor in ((CORE, "System.Private.CoreLib"), (ASPNET, ANCHORS[process["role"]])):
            check_framework(result, framework, anchor, expected_version, process, build, probe, probe_ref,
                            trace, trace_ref)
    if not issues:
        result["status"] = "verified"


def replay_identity(materials):
    entries = {
        label: {"entry": "site-" + ("net9.0" if label.startswith("source-") else "net10.0") +
                ("-Web.Host" if label.endswith("-host") else "-Migrator"),
                "status": "unverified", "shared": {}, "issues": []}
        for label in PREFIXES
    }
    result = {"scope": "2026-12-07 Samples", "status": "unverified", "entries": entries, "issues": []}
    try:
        receipt, supplement, process_specs = load_receipts()
    except (OSError, ValueError, KeyError, TypeError):
        result["issues"].append({"kind": "receipt", "field": "receipts", "reference": SUMS,
                                 "diagnostic": "无法校验仓内冻结现场回执与清单", "custodian": OPERATOR})
        return result

    platform = receipt["input"]
    result["environment"] = {
        "os": evidence(platform["os"], RECEIPT + "#input.os"),
        "buildSdk": evidence(platform["sdk"], RECEIPT + "#input.sdk"),
    }
    for label, prefix in PREFIXES.items():
        check_entry(materials, label, prefix, entries[label], receipt, supplement, process_specs)
    if all(entry["status"] == "verified" for entry in entries.values()):
        result["status"] = "verified"
    return result
