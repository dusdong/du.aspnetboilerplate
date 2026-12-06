"""离线复核 2026-12-06 两版 R5 适配器的还原回执。"""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


RECEIPTS = Path("validation/automapper/adapter-receipts")
ROOT = Path(__file__).resolve().parents[1]
VERSIONS = {"10.5.4": ("10.5.4", 14), "10.5.2": ("10.5.1", 1)}
# A 批独立登记的索引摘要，同时固定两版轮次输入和已登记的脱敏诊断。
INDEX_SHA256 = "d5e7c5fdd2273c0733c3fe424288d5c30f95b64082529ee3f4b1b4eb7608cf3f"
PACKAGE = "Du.Abp.AutoMapper"
HOST = "macos-arm64-maintenance"
SIGNATURE = "DOTNET_NUGET_SIGNATURE_VERIFICATION"
SOURCE = "https://api.nuget.org/v3/index.json"
STAGES = ("restore", "build", "map")
CODES = {"warning NU3028", "error NU3037"}

# 索引固定四份已独立验读的摘录及其取证轮次和原件摘要。
TARGET_INDEX = "target-host/index.json"
TARGET_INDEX_SHA256 = "4e97e368db7e4f1440597eee23eb9b1e9e88325a6f09bff00a88bd9a8aefdb06"
TARGET_ROLES = ("repository primary signature", "repository countersignature", "author primary signature")
TARGET_STAGES = {"verify": "四维护包逐件验签", "build": "Release 构建", "load": "DLL 实载", "business": "业务"}
TARGET_CODES = ("NU3028", "NU3037")
TARGET_SOURCE_FILES = {"restoreLog": "restore.log", "details": "details.json", "command": "restore.command.json"}
TIMESTAMP_GENERATIONS = {
    "cf7ac17ad047ecd5fdc36822031b12d4ef078b6f2b4c5e6ba41f8ff2cf4bad67": "G2",
    "c474ce76007d02394e0da5e4de7c14c680f9e282013cfef653ef5db71fdf61f8": "G3",
}
EXPECTED_G2_ROLES = {
    ("Castle.Windsor 4.1.0", "repository primary signature"),
    ("Microsoft.Extensions.DependencyInjection.Abstractions 2.0.0", "repository primary signature"),
    ("Microsoft.Extensions.Logging.Abstractions 2.0.0", "repository primary signature"),
    ("System.Security.Cryptography.ProtectedData 4.5.0", "repository countersignature"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_receipt(name, digest):
    path = RECEIPTS / name
    try:
        content = (ROOT / path).read_bytes()
        actual = sha256(content).hexdigest()
        require(actual == digest, f"SHA-256 不符，预期 {digest}，实得 {actual}")
        return json.loads(content)
    except (OSError, ValueError) as error:
        raise ValueError(f"{path.as_posix()}：{error}") from error


def graph_rejections(graph, version, kernel):
    root = f"{PACKAGE}/{version}"
    reasons = []
    if root not in graph:
        reasons.append("root")
    dependencies = graph.get(root, {}).get("dependencies", {})
    if f"Du.Abp/{kernel}" not in graph or dependencies.get("Du.Abp") != f"[{kernel}]":
        reasons.append("kernel")
    return reasons


def assess(candidate, version, kernel, target):
    reasons = graph_rejections(candidate["graph"], version, kernel)
    if not target or candidate["host"] != target or candidate["role"] != "target":
        reasons.append("host")
    if candidate["config"][SIGNATURE] != "true":
        reasons.append("signature-mode")
    for stage in STAGES:
        exit_code = candidate[stage]
        if type(exit_code) is not int or exit_code != 0:
            reasons.append(f"{stage}-exit")
    return reasons


def verify_runs(inputs, diagnostics, version, kernel, residual_count):
    observed, history = inputs["observed"], inputs["historical"]
    require((inputs["version"], inputs["kernel"]) == (version, kernel), "输入版本或内核不符")
    for run, role, strict, exits in (
        (observed, "maintenance-comparison", True, (1, None, None)),
        (history, "historical-business", False, (0, 0, 0)),
    ):
        require(run["host"] == HOST and run["role"] == role, f"{role} 宿主标识或角色不符")
        require(run["strict"] is strict and run["config"][SIGNATURE] == str(strict).lower(),
                f"{role} 签名开关不符")
        require(tuple(run[stage] for stage in STAGES) == exits, f"{role} 阶段退出码不符")
        config = run["config"]
        require((config["rootPackage"], config["rootVersionConstraint"]) == (PACKAGE, f"[{version}]"),
                f"{role} 消费者根包不符")
        require(run["assetsSha256"] == run["sources"]["assets"]["sha256"], f"{role} 原图摘要不符")

    require(observed["targetHost"] is None and observed["cacheSuccess"] is False
            and observed["restoreStage"] == "package-signature-verification", "严格轮次状态不符")
    require(observed["originalLogSha256"] == observed["sources"]["restoreLog"]["sha256"], "严格轮次原日志摘要不符")
    require(history["originalLogSha256"] == history["stages"]["restore"]["stdout"]["sha256"], "历史业务原日志摘要不符")
    for stage in STAGES:
        require(history["stages"][stage]["exit"] == history[stage], f"历史业务 {stage} 退出记录不符")

    bindings = {key: observed[key] for key in (
        "run", "host", "targetHost", "platform", "restoreStartUtc", "restoreEndUtc", "originalLogSha256"
    )}
    bindings.update(restoreExit=observed["restore"], failedAssetsSha256=observed["assetsSha256"],
                    historicalBusinessAssetsSha256=history["assetsSha256"])
    for key, value in bindings.items():
        require(diagnostics[key] == value, f"脱敏诊断与阶段输入的 {key} 不符")
    require(observed["run"].startswith(f"{version}/"), "严格轮次版本不符")

    maintained = {f"{PACKAGE}/{version}", f"Du.Abp/{kernel}",
                  "Du.AutoMapper.Collection/11.0.1", "Du.AutoMapper/14.0.1"}
    require(maintained == set(inputs["maintainedPackages"]) == set(diagnostics["expectedMaintainedPackages"]),
            "预期维护包身份不符")
    for run, expected_packages, expected_count, recorded_count in (
        (observed, maintained if version == "10.5.4" else set(),
         residual_count, diagnostics["failedAssetsPackageCount"]),
        (history, maintained, 30, diagnostics["historicalBusinessPackageCount"]),
    ):
        graph = run["graph"]
        require(len(graph) == expected_count == recorded_count, f"{run['run']} 包图数量不符")
        require(maintained & graph.keys() == expected_packages, f"{run['run']} 包图维护包成员不符")
        if expected_packages:
            require(not graph_rejections(graph, version, kernel), f"{run['run']} 根包或内核边不符")
            require(graph["Du.AutoMapper.Collection/11.0.1"]["dependencies"].get("Du.AutoMapper") == "[14.0.1]",
                    f"{run['run']} Collection 到引擎的依赖边不符")
    require(maintained & observed["graph"].keys() == set(diagnostics["maintainedPackagesInFailedAssets"]),
            "脱敏诊断记录的残图维护包成员不符")


def verify_diagnostics(rows):
    # 按包版本和签名类型归组，每个组合只保留原日志中的明细。
    groups = defaultdict(dict)
    log_lines = set()
    for row in rows:
        package, signature = row["package"], row["signatureType"]
        code, line = row["code"], row["logLine"]
        require(not package.lower().startswith("du.") and row["source"] == SOURCE,
                f"非预期的第三方包或来源，原日志行 {line}")
        require(line > 0 and line not in log_lines and code in CODES and code not in groups[package, signature],
                f"重复或未知诊断，{package}／{signature}，原日志行 {line}")
        log_lines.add(line)
        groups[package, signature][code] = row

    package_count = len({package for package, signature in groups})
    counts = Counter(code for diagnostics in groups.values() for code in diagnostics)
    require(package_count == 11 and counts == {code: 14 for code in CODES}
            and all(set(diagnostics) == CODES for diagnostics in groups.values()), "第三方包或成对诊断数量不符")
    return groups, package_count, counts


def replay_cases(version, kernel, inputs, other_kernel, other_history):
    observed, history = inputs["observed"], inputs["historical"]
    target = f"offline-target-placeholder-{version}"
    history_as_target = {**history, "role": "target", "host": target}
    positive = {**history_as_target, "config": {**history["config"], SIGNATURE: "true"}}
    wrong_kernel = deepcopy(positive)
    graph = wrong_kernel["graph"]
    del graph[f"Du.Abp/{kernel}"]
    graph[f"Du.Abp/{other_kernel}"] = other_history["graph"][f"Du.Abp/{other_kernel}"]
    graph[f"{PACKAGE}/{version}"]["dependencies"]["Du.Abp"] = f"[{other_kernel}]"
    wrong_host = {**positive, "host": observed["host"], "role": observed["role"]}
    failure = (["root", "kernel"] if version == "10.5.2" else []) + ["host", "restore-exit", "build-exit", "map-exit"]

    return [
        ("模拟正例", f"{history['run']} 业务图及退出码，模拟目标宿主与开启验签", positive, target, []),
        ("模拟错内核", f"模拟正例的图替入 {other_history['run']} 的内核及约束 [{other_kernel}]",
         wrong_kernel, target, ["kernel"]),
        ("模拟错宿主", f"模拟正例保留成功字段，宿主和角色取自 {observed['run']}",
         wrong_host, target, ["host"]),
        ("历史非严格业务", f"{history['run']} 原图、关闭验签及原退出码，仅模拟匹配的目标宿主",
         history_as_target, target, ["signature-mode"]),
        ("真实维护机失败", f"{observed['run']} 实际宿主、验签及阶段记录，目标宿主待指定",
         observed, observed["targetHost"], failure),
    ]


def print_run(run, log_source, label):
    print(f"  {label} {run['run']}，{run['host']} ({run['role']})，"
          f"{run['restoreStartUtc']} 至 {run['restoreEndUtc']}")
    assets = run["sources"]["assets"]
    print(f"    原日志 {log_source['path']}，SHA-256 {run['originalLogSha256']}")
    print(f"    原图 {assets['path']}，SHA-256 {run['assetsSha256']}，重算 {len(run['graph'])} 包")
    stages = "/".join("未运行" if run[stage] is None else str(run[stage]) for stage in STAGES)
    print(f"    {SIGNATURE}={run['config'][SIGNATURE]}，原还原/构建/映射退出 {stages}")


def report(version, kernel, entry, inputs, diagnostic, other_kernel, other_history):
    groups, package_count, counts = verify_diagnostics(diagnostic["diagnostics"])
    observed, history = inputs["observed"], inputs["historical"]
    print(f"{PACKAGE} {version} → Du.Abp [{kernel}]")
    for key in ("inputs", "diagnostics"):
        print(f"  资料 {entry[key]['path']}，SHA-256 {entry[key]['sha256']}")

    print_run(observed, observed["sources"]["restoreLog"], "严格维护机轮次")
    print(f"    残图包成员 {', '.join(sorted(observed['graph']))}")
    print(f"    原还原退出 {observed['restore']}，后续构建与映射业务未运行，目标宿主待指定")
    print_run(history, history["stages"]["restore"]["stdout"], "历史非严格业务轮次")
    print(f"  {package_count} 个第三方包版本，NU3028 {counts['warning NU3028']} 条，"
          f"NU3037 {counts['error NU3037']} 条")
    for (package, signature), pair in sorted(groups.items()):
        print(f"    {package} ({signature})")
        for code, row in sorted(pair.items()):
            certificate = "时间戳证书" if code == "warning NU3028" else "包签名证书"
            print(f"      {code} 原日志第 {row['logLine']} 行，{certificate} SHA-256 {row['certificateSha256']}")

    for name, source, candidate, target, expected in replay_cases(version, kernel, inputs, other_kernel, other_history):
        actual = assess(candidate, version, kernel, target)
        require(actual == expected, f"{name} 判定不符，预期 {expected}，实得 {actual}")
        root = candidate["graph"].get(f"{PACKAGE}/{version}")
        edge = root["dependencies"].get("Du.Abp") if root else None
        exits = "/".join("未运行" if candidate[stage] is None else str(candidate[stage]) for stage in STAGES)
        verdict = "模拟字段通过判据" if not actual else f"拒绝（{', '.join(actual)}）"
        print(f"  {name}，{verdict}。来源 {source}。"
              f"内核边 {edge or '缺失'}，宿主 {candidate['host']} ({candidate['role']})，"
              f"验签 {candidate['config'][SIGNATURE]}，还原/构建/映射 {exits}。")


def main():
    index = load_receipt("index.json", INDEX_SHA256)
    require(index["schemaVersion"] == 1 and set(index["versions"]) == set(VERSIONS), "index.json 版本集合不符")
    checked = {}
    for version, (kernel, residual_count) in VERSIONS.items():
        entry = index["versions"][version]
        try:
            require(entry["kernel"] == kernel, "index.json 内核不符")
            inputs = load_receipt(entry["inputs"]["path"], entry["inputs"]["sha256"])
            diagnostic = load_receipt(entry["diagnostics"]["path"], entry["diagnostics"]["sha256"])
            verify_runs(inputs, diagnostic, version, kernel, residual_count)
            checked[version] = (entry, inputs, diagnostic)
        except ValueError as error:
            print(f"离线核验失败，{version}（{entry['inputs']['path']} / {entry['diagnostics']['path']}）：{error}",
                  file=sys.stderr)
    if len(checked) != len(VERSIONS):
        return 1
    print(f"独立索引 {RECEIPTS.as_posix()}/index.json，SHA-256 {INDEX_SHA256}")
    for version, (entry, inputs, diagnostic) in checked.items():
        other = next(candidate for candidate in checked if candidate != version)
        try:
            report(version, VERSIONS[version][0], entry, inputs, diagnostic, VERSIONS[other][0], checked[other][1]["historical"])
        except ValueError as error:
            raise ValueError(f"{version}（{entry['inputs']['path']} / {entry['diagnostics']['path']}）：{error}") from error
    print("两版离线核验通过，10 项判据符合预期。离线核验退出 0。")
    return 0


def verify_target_run(run, adapter, kernel, entry, host, expected):
    identity = {
        "adapter": adapter, "kernel": kernel, "entry": entry, "host": host,
        "run": expected["run"], "sourceCommit": expected["sourceCommit"], "project": expected["project"],
        "platform": {"os": "macOS 27.2.1 (26B131)", "arch": "arm64", "tfm": "net10.0"},
        "sdk": "10.0.404", "source": SOURCE,
    }
    for key, value in identity.items():
        require(run[key] == value, f"{key} 不符，预期 {value}，实得 {run[key]}")
    for key, filename in TARGET_SOURCE_FILES.items():
        original = {"path": f"{run['run']}/{filename}", "sha256": expected["sourceSha256"][key]}
        require(run["sources"][key] == original, f"{filename} 原件路径或 SHA-256 不符")
    start, end = (datetime.fromisoformat(run[key]) for key in ("startUtc", "endUtc"))
    require(start.utcoffset() == end.utcoffset() == timedelta(0) and start < end, "UTC 起止不符")
    require(run["signatureVerification"] is True, "还原验签开关不符")
    require(type(run["restoreExit"]) is int and run["restoreExit"] == 1, "原生还原退出码不符")
    require(run["stages"] == dict.fromkeys(TARGET_STAGES), "还原失败后的阶段状态不符")


def verify_target_graphs(run, project_names):
    graphs = run["residualGraphs"]
    require({f"{project}.csproj" for project in graphs} == set(project_names), "失败残图项目不符")
    expected_tfm = {"net10.0"} if run["entry"] == "consumer" else {"net10.0", "net10.0/osx-arm64"}
    root_projects = set()
    for project, graph in graphs.items():
        cache = graph["nugetCache"]
        require(cache["success"] is False and graph.get("source", SOURCE) == SOURCE,
                f"{project} 缓存或还原源不符")
        require(set(graph["targets"]) == expected_tfm, f"{project} 失败残图的 TFM／RID 不符")
        root = graph.get("direct", graph.get("directDependencies", {})).get(PACKAGE)
        if root is not None:
            version = run["adapter"]
            require(root == {"target": "Package", "version": f"[{version}, {version}]"},
                    f"{project} 适配器根包约束不符")
            root_projects.add(project)
        for tfm, target in graph["targets"].items():
            packages = target["packages"]
            require(len(packages) == len(set(packages)) == target.get("packageCount", len(packages)),
                    f"{project} {tfm} 残图包版本重复或数量不符")
            require(not any(package.lower().startswith("du.") for package in packages)
                    and not target.get("maintenancePackageAssets", target.get("maintainedAssets")),
                    f"{project} {tfm} 失败残图含维护包")
    require(len(root_projects) == 1, "失败残图的适配器根包声明归属不符")
    return root_projects.pop()


def verify_target_diagnostics(run, expected):
    by_diagnostic = defaultdict(list)
    originals = []
    reprints = set()
    by_project = defaultdict(Counter)
    codes_by_project_role = defaultdict(set)
    boundary = expected["failureSummaryLine"]
    for row in run["diagnostics"]:
        project, package, role, code, certificate, line, reprint = (
            row[key] for key in ("project", "package", "signatureType", "code", "certificateSha256",
                                 "logLine", "reprintLine")
        )
        require(project in expected["perProjectPerCode"] and role in TARGET_ROLES and code in TARGET_CODES
                and re.fullmatch(r"[A-Za-z0-9_.-]+ [^\s]+", package) and not package.lower().startswith("du.")
                and re.fullmatch(r"[a-f0-9]{64}", certificate),
                f"第三方包、项目、签名角色、诊断码或指纹不符，原日志第 {line} 行")
        require(0 < line < boundary < reprint and (not originals or line > originals[-1])
                and reprint not in reprints, f"正式进程行或末尾重印行不符，原日志第 {line}／{reprint} 行")
        pair = codes_by_project_role[project, package, role]
        require(code not in pair, f"{project} 重复的项目内诊断 {package}／{role}／{code}，原日志第 {line} 行")
        pair.add(code)
        originals.append(line)
        reprints.add(reprint)
        by_project[project][code] += 1
        by_diagnostic[package, role, code, certificate].append((project, line, reprint))

    require(all(pair == set(TARGET_CODES) for pair in codes_by_project_role.values()), "同项目包签名的成对诊断缺失")
    require(by_project == {project: dict.fromkeys(TARGET_CODES, count)
                           for project, count in expected["perProjectPerCode"].items()}, "各项目原始诊断计数不符")
    counts = Counter(code for _, _, code, _ in by_diagnostic)
    packages = {package for package, _, _, _ in by_diagnostic}
    require(counts == dict.fromkeys(TARGET_CODES, expected["deduplicatedPerCode"])
            and len(packages) == expected["packages"], "去重诊断或第三方包版本数不符")
    timestamps = [(package, role, certificate) for package, role, code, certificate in by_diagnostic if code == "NU3028"]
    require(all(cert in TIMESTAMP_GENERATIONS for _, _, cert in timestamps), "NU3028 的时间戳响应者指纹不符")
    g2 = {(package, role) for package, role, cert in timestamps if TIMESTAMP_GENERATIONS[cert] == "G2"}
    require(g2 == (EXPECTED_G2_ROLES if run["entry"] == "host" else set()), "G2 包版本或签名角色集合不符")
    return by_diagnostic, packages, by_project


def print_target_run(run, path, expected, version_info, root_project, diagnostics, packages, by_project):
    version, kernel, entry = run["adapter"], run["kernel"], run["entry"]
    print(f"{PACKAGE} {version} → Du.Abp [{kernel}]，入口 {entry}（{run['project']}）")
    print(f"  源码提交 {run['sourceCommit']}，原轮 {run['run']}，{run['startUtc']} 至 {run['endUtc']}")
    platform = run["platform"]
    print(f"  指定宿主 {run['host']}，{platform['os']} {platform['arch']}／{platform['tfm']}，SDK {run['sdk']}")
    print(f"  唯一包源 {run['source']}，{SIGNATURE}={str(run['signatureVerification']).lower()}")
    print(f"  仓内摘录 {RECEIPTS.as_posix()}/{path}，SHA-256 {expected['sha256']}")
    for source in run["sources"].values():
        print(f"  原件 {source['path']}，SHA-256 {source['sha256']}")
    edge = version_info["kernelSource"]
    print(f"  {root_project} 声明 {PACKAGE} [{version}]，配套内核边依据 {edge['path']}，SHA-256 {edge['sha256']}")
    print(f"  原还原退出 {run['restoreExit']}，失败阶段为包签名校验。")
    stages = "，".join(f"{label} {'未运行' if run['stages'][stage] is None else run['stages'][stage]}"
                      for stage, label in TARGET_STAGES.items())
    print(f"  后续阶段 {stages}。")
    for project, graph in sorted(run["residualGraphs"].items()):
        print(f"  失败残图 {project}，{run['run']}/{graph['path']}，SHA-256 {graph['sha256']}")
        cache = graph["nugetCache"]
        print(f"    失败缓存 {run['run']}/{cache['path']}，SHA-256 {cache['sha256']}，"
              f"success={str(cache['success']).lower()}")
        for tfm, target in sorted(graph["targets"].items()):
            print(f"    {tfm}，{len(target['packages'])} 个残留包版本 {'、'.join(target['packages'])}，"
                  f"项目引用 {'、'.join(target['projects']) or '无'}")

    raw = sum(by_project.values(), Counter())
    reprints = {code: len({reprint for key, rows in diagnostics.items() if key[2] == code
                         for _, _, reprint in rows}) for code in TARGET_CODES}
    dedup = Counter(code for _, _, code, _ in diagnostics)
    print(f"  {len(packages)} 个第三方报错包版本。")
    for code in TARGET_CODES:
        print(f"  {code} 原始 {raw[code]} 条，末尾重印 {reprints[code]} 条，去重 {dedup[code]} 条。")
    timestamps = Counter(TIMESTAMP_GENERATIONS[certificate]
                         for _, _, code, certificate in diagnostics if code == "NU3028")
    roles = Counter(role for _, role, code, _ in diagnostics if code == "NU3028")
    print(f"  NU3028 时间戳角色 G2 {timestamps['G2']}、G3 {timestamps['G3']}。")
    print(f"  按签名角色去重 {'、'.join(f'{role} {roles[role]}' for role in TARGET_ROLES)}。")
    for project, counts in sorted(by_project.items()):
        print(f"    {project} 原始和重印均为 NU3028 {counts['NU3028']}、NU3037 {counts['NU3037']}。")
    print(f"  包版本、角色、证书及原行／重印（原日志第 {expected['failureSummaryLine']} 行 Build FAILED.）")
    for (package, role, code, certificate), positions in sorted(diagnostics.items()):
        certificate_kind = (f"{TIMESTAMP_GENERATIONS[certificate]} 时间戳响应证书"
                            if code == "NU3028" else "包签名证书")
        lines = "、".join(f"{project} {line}／{reprint}" for project, line, reprint in positions)
        print(f"    {package} ({role}) {code}，{certificate_kind} SHA-256 {certificate}，{lines}")


def compare_target_entries(adapter, version_info, consumer, application):
    consumer_diagnostics, consumer_packages = consumer
    application_diagnostics, application_packages = application
    shared_packages = consumer_packages & application_packages
    consumer_only_packages = consumer_packages - application_packages
    new_packages = application_packages - consumer_packages
    shared_diagnostics = consumer_diagnostics & application_diagnostics
    consumer_only_diagnostics = consumer_diagnostics - application_diagnostics
    new_diagnostics = application_diagnostics - consumer_diagnostics
    require(not consumer_only_packages and not consumer_only_diagnostics
            and len(new_packages) == version_info["applicationOnlyPackages"]
            and len(new_diagnostics) == version_info["applicationOnlyDiagnostics"],
            f"{adapter} 的单根与样例诊断差集或交集不符")
    summary = [
        f"{adapter} 版本内集合，交集 {len(shared_packages)} 个包版本、{len(shared_diagnostics)} 项去重诊断，"
        f"仅单根 {len(consumer_only_packages)} 个包版本、{len(consumer_only_diagnostics)} 项去重诊断，"
        f"仅样例 {len(new_packages)} 个包版本、{len(new_diagnostics)} 项去重诊断。"
    ]
    if new_packages:
        summary.append(f"  样例独有包版本 {'、'.join(sorted(new_packages))}")
        summary.append("  样例独有签名角色和对应诊断码")
        by_role = defaultdict(list)
        for package, role, code, _ in sorted(new_diagnostics):
            by_role[package, role].append(code)
        summary.extend(f"    {package} ({role}) {'、'.join(codes)}" for (package, role), codes in by_role.items())
    return summary


def print_target_follow_up():
    print("后续代表包旁证。2026-12-06 指定 macOS ARM64 宿主、SDK 10.0.404、正常信任和在线吊销，"
          "以下留存实物的 dotnet nuget verify --all 各原生退出 1。")
    for package, digest, roles, source in (
        ("Castle.Windsor 4.1.0", "934a245d021d0fcd7656fb237712bd0ed85e1bf969ec4b97f94793af77fbebdd",
         "G2 仓库主签名", "同期观察版留存"),
        ("System.Security.Cryptography.ProtectedData 4.5.0",
         "67e5f5676944acb2fb627b768c5b3392eebf220ae780edd5d5b49f6530621487", "G2 仓库副署、G3 作者主签名",
         "同期观察版留存"),
        ("Castle.Core.AsyncInterceptor 2.1.0", "02251fdec50044fbaae19ea661f184681115b41e51240a9201ac60e3a46f5bf0",
         "G3 仓库主签名", "先前跨平台同字节对照冻结原件"),
    ):
        print(f"  {package}，{source}，{roles}，整包 SHA-256 {digest}")
    print("  两类链探针均定位到 Symantec SHA256 TimeStamping CA 中间证书的拒绝，"
          "SHA-256 f3516ddcc8afc808788bd8b0e840bda2b5e23c6244252ca3000bb6c87170402a，"
          ".NET 报 ExplicitDistrust，macOS 报 BlackListedLeaf=0 和 -67820。")
    print("  原件在取证机 Git 目录 r5-adapter-chain-followthrough-20261206/specimens。"
          "四次正式失败轮缺少这三件归档的原轮整包 SHA-256，原轮全字节身份未知。")
    print("  后续证据详见 docs/maintenance/r5-adapter-target-follow-through.md#三件代表包的逐件验签与链节点。")
    print("10.5.4 与 10.5.2 包侧决定均为暂不能判定。宿主、SDK 或新签名实物有可核实变化，"
          "或采用方确认具体依赖边与业务影响时，由宿主和 NuGet 维护者先严格核对代表件，"
          "用本版新空缓存复跑受影响入口。还原成功后再验同轮四包、Release、实载以及对应映射、GetTasks 或拦截业务。")
    print("  分版承接条件详见 docs/maintenance/r5-adapter-strict-restore.md#指定目标的分版维护决定。")


def replay_target_host():
    index = load_receipt(TARGET_INDEX, TARGET_INDEX_SHA256)
    require(index["schemaVersion"] == 1 and set(index["versions"]) == set(VERSIONS),
            f"{TARGET_INDEX} 版本集合或格式不符")
    checked = []
    comparisons = []
    for adapter, app_entry in (("10.5.4", "host"), ("10.5.2", "sample")):
        version_info = index["versions"][adapter]
        kernel, entries = version_info["kernel"], version_info["entries"]
        require(kernel == VERSIONS[adapter][0] and set(entries) == {"consumer", app_entry},
                f"{TARGET_INDEX} {adapter} 内核或入口不符")
        by_entry = {}
        for entry in ("consumer", app_entry):
            expected = entries[entry]
            path = f"target-host/{adapter}-{entry}.json"
            run = load_receipt(path, expected["sha256"])
            try:
                verify_target_run(run, adapter, kernel, entry, version_info["host"], expected)
                root_project = verify_target_graphs(run, expected["perProjectPerCode"])
                diagnostics, packages, by_project = verify_target_diagnostics(run, expected)
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{RECEIPTS.as_posix()}/{path}：{error}") from error
            checked.append((run, path, expected, version_info, root_project, diagnostics, packages, by_project))
            by_entry[entry] = diagnostics.keys(), packages
        comparisons.extend(compare_target_entries(adapter, version_info, by_entry["consumer"], by_entry[app_entry]))

    print(f"指定目标宿主离线回放，索引 {RECEIPTS.as_posix()}/{TARGET_INDEX}，SHA-256 {TARGET_INDEX_SHA256}")
    print("原件路径相对于取证机 Git 目录，原件摘要来自取证登记。此次读验仓内摘录与冻结索引。")
    for receipt in checked:
        print_target_run(*receipt)
    print("\n".join(comparisons))
    print_target_follow_up()
    print("四份指定目标宿主回执离线核验通过。离线核验退出 0。")
    return 0


if __name__ == "__main__":
    try:
        arguments = sys.argv[1:]
        if arguments == ["--target-host"]:
            sys.exit(replay_target_host())
        require(not arguments, f"未知参数或参数组合 {' '.join(arguments)}。"
                "用法 python3 -I -B eng/replay_r5_adapter_receipts.py [--target-host]")
        sys.exit(main())
    except ValueError as error:
        print(f"离线核验失败：{error}", file=sys.stderr)
        sys.exit(1)
