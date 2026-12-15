#!/usr/bin/env python3
"""预检本地统一批次的版本与输入，按消费入口复核受控包。只读，不制包。"""

import argparse
from hashlib import sha256 as digest
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from r2_assets import check_internal_edges
from verify import VerificationError, read_json, require, sha256
from verify_next_major_consumer import exact_range


def checked(path, expected):
    data = path.read_bytes()
    require(digest(data).hexdigest() == expected, f"{path} SHA-256 不符")
    return json.loads(data)


def identity(name, version):
    # 本地预发布采用三段核心版本。NuGet 忽略构建元数据及尾随的第四段零。
    core, _, label = version.split("+", 1)[0].partition("-")
    parts = [int(value) for value in core.split(".")]
    require(1 <= len(parts) <= 4 and min(parts) >= 0, f"{name} 版本无效 {version}")
    return name.casefold(), tuple(parts + [0] * (4 - len(parts))), label.casefold()


def metadata(archive):
    specs = [name for name in archive.namelist() if name.lower().endswith(".nuspec")]
    require(len(specs) == 1, f"{archive.filename} 必须只有一份 nuspec")
    node = ET.fromstring(archive.read(specs[0])).find("{*}metadata")
    require(node is not None, f"{archive.filename} 缺 metadata")
    return node


def preflight(plan, source, ledger, feeds):
    versions = plan["versions"]
    require(versions and len({name.casefold() for name in versions}) == len(versions), "缺少包或 ID 重复")
    proposed = {}
    for name, version in versions.items():
        require(re.fullmatch(r"Du\.[A-Za-z0-9_.-]+", name) and re.fullmatch(
            r"[0-9]+\.[0-9]+\.[0-9]+-(?:preview(?:\.1)?\.)?unified\.[0-9]{8}\.[1-9][0-9]*", version),
            f"不接受新线以外的版本 {name}/{version}")
        proposed[identity(name, version)] = f"{name}/{version}"

    def reject_used(name, version, where):
        key = identity(name, version)
        if key in proposed:
            raise VerificationError(f"{proposed[key]} 版本已占用，见 {where}")

    for name, versions_used in read_json(ledger).items():
        require(isinstance(versions_used, list), f"{ledger} 中 {name} 应提供版本数组")
        for version in versions_used:
            reject_used(name, version, ledger)
    for feed in feeds:
        require(feed.is_dir(), f"本地源不存在 {feed}")
        for path in feed.rglob("*"):
            if path.suffix.lower() in (".nupkg", ".snupkg"):
                with ZipFile(path) as archive:
                    meta = metadata(archive)
                    reject_used(meta.findtext("{*}id"), meta.findtext("{*}version"), path)
    require(plan["inputs"], "未提供生产输入")
    for name, expected in plan["inputs"].items():
        path = source / name
        require(not Path(name).is_absolute() and path.resolve().is_relative_to(source.resolve())
                and path.is_file() and sha256(path) == expected, f"生产输入缺失或漂移 {name}")
    return {"packages": len(proposed), "inputs": len(plan["inputs"])}


def controlled(name):
    return name.casefold().split(".")[0] in {"du", "abp", "automapper", "plastic"}


def closure(rows, roots):
    require(roots, "入口缺少受控依赖")
    found = set()
    pending = list(roots)
    while pending:
        name = pending.pop()
        require(name in rows, f"未核准的包 {name}")
        if name in found:
            continue
        found.add(name)
        for dep, value in rows[name]["dependencies"].items():
            if controlled(dep):
                require(dep in rows and value == f"[{rows[dep]['version']}]", f"{name} -> {dep} {value} 未精确锁定")
                pending.append(dep)
    return found


def check_graph(data, rows, roots):
    require(set(data["targets"]) == {"net10.0"}, "仅接受单目标 net10.0 还原图")
    graph = data["targets"]["net10.0"]
    direct = data["project"]["frameworks"]["net10.0"].get("dependencies", {})
    actual = set()

    def check_edge(parent, dep, value):
        require(dep in rows and exact_range(value, rows[dep]["version"]),
                f"{parent} -> {dep} {value} 非核准的精确依赖")

    for name, item in direct.items():
        if controlled(name):
            check_edge("入口", name, item["version"])
            actual.add(name)
    seen = set()
    for key, item in graph.items():
        name, version = key.split("/")
        deps = {k: v for k, v in item.get("dependencies", {}).items() if controlled(k)}
        if controlled(name):
            require(name in rows and version == rows[name]["version"] and item["type"] == "package",
                    f"出现旧包、工程或版本不符 {key}")
            expected = {k for k in rows[name]["dependencies"] if controlled(k)}
            check_internal_edges(set(deps), expected, key)
            require(name not in seen, f"{key} 重复")
            seen.add(name)
        elif item["type"] == "project":
            actual.update(deps)
        else:
            require(not deps, f"{key} 引入意外框架依赖 {deps}")
        for dep, value in deps.items():
            check_edge(key, dep, value)
    check_internal_edges(actual, set(roots), "入口及其引用工程")
    check_internal_edges(seen, closure(rows, roots), "受控包集合")
    return sorted(seen)


def verify_role(index, assets, roots, feed, cache, output, engine_feed=None):
    rows = index["packages"]
    data = read_json(assets)
    names = check_graph(data, rows, roots)
    require([Path(p) for p in data["packageFolders"]] == [cache], f"{assets} 缓存目录不符")
    result = {}
    for name in names:
        row = rows[name]
        version = row["version"]
        key = f"{name}/{version}"
        package = data["libraries"][key]
        require(package["type"] == "package" and package["path"] == key.lower(), f"{key} 缓存路径不符")
        folder = cache / key.lower()
        meta = read_json(folder / ".nupkg.metadata")
        source = engine_feed if engine_feed and name in ("Du.AutoMapper", "Du.AutoMapper.Collection") else feed
        require(meta["source"] == str(source), f"{key} 实际源 {meta['source']}，预期 {source}")
        archive_path = folder / f"{name}.{version}.nupkg".lower()
        require(sha256(archive_path) == row["nupkg"]["sha256"], f"{key} 缓存归档摘要不符")
        with ZipFile(archive_path) as archive:
            spec = metadata(archive)
            require(spec.findtext("{*}id") == name and spec.findtext("{*}version") == version, f"{key} 身份不符")
            deps = spec.findall("{*}dependencies/{*}group/{*}dependency")
            require(len(deps) == len(row["dependencies"]) and
                    {d.get("id"): d.get("version") for d in deps} == row["dependencies"], f"{key} nuspec 依赖漂移")
            dll = row["dll"]["path"]
            require(dll in data["targets"]["net10.0"][key]["runtime"], f"{key} 缺少运行资产 {dll}")
            expected = row["dll"]["sha256"]
            require(digest(archive.read(dll)).hexdigest() == expected and sha256(folder / dll) == expected
                    and sha256(output / Path(dll).name) == expected, f"{key} 归档、解压或输出 DLL 不符")
        result[key] = expected
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("preflight", help="在制包前核对版本、已占用记录与源码清单")
    for option in ("plan", "source", "ledger"):
        prepare.add_argument("--" + option, type=Path, required=True)
    prepare.add_argument("--feed", type=Path, action="append", required=True)
    verify = commands.add_parser("role", help="复核独立入口的 project.assets.json 和输出")
    for option in ("index", "assets", "feed", "cache", "output"):
        verify.add_argument("--" + option, type=Path, required=True)
    verify.add_argument("--engine-feed", type=Path, help="仅在映射引擎及集合使用独立源时指定")
    verify.add_argument("--root", action="append", required=True, help="入口及其应用工程直接引用的受控包，可重复")
    for command in (prepare, verify):
        command.add_argument("--sha256", required=True, help="另行取得的计划或组合索引摘要")
    args = parser.parse_args()
    if args.action == "preflight":
        result = preflight(checked(args.plan, args.sha256), args.source, args.ledger, args.feed)
    else:
        result = verify_role(checked(args.index, args.sha256), args.assets, args.root,
                             args.feed.resolve(), args.cache.resolve(), args.output,
                             args.engine_feed.resolve() if args.engine_feed else None)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (VerificationError, OSError, ValueError, KeyError, TypeError, BadZipFile, ET.ParseError) as exc:
        print(f"统一批次核验失败，{exc}", file=sys.stderr)
        sys.exit(1)
