"""离线复核 2026-12-06 两版 R5 适配器的维护机失败回执。"""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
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


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValueError as error:
        print(f"离线核验失败：{error}", file=sys.stderr)
        sys.exit(1)
