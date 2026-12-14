#!/usr/bin/env python3
"""从普通主仓克隆离线核对下一主版本预发布批次及实测回执。"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

VERSION = "11.0.0-preview.1"
FRAMEWORK_10_6 = "10.6.0-preview.1"
FRAMEWORK_10_6_MAPPING = (
    "openspec/changes/align-framework-runtime-version-lines/candidate-mapping.json"
)
TARGET = "net10.0"
REPOSITORY = "https://github.com/dusdong/aspnetboilerplate.git"
SAMPLES = "19de4d9f0c2caaeb69af31a52fe3633d37750c15"
CORE = {"Du.Abp", "Du.Abp.Web.Common", "Du.Abp.AspNetCore",
        "Du.Abp.EntityFramework.Common", "Du.Abp.EntityFrameworkCore"}
PACKAGES = CORE | {"Du.Abp.AutoMapper", "Du.Abp.AspNetCore.SignalR", "Du.Abp.Castle.Log4Net",
                   "Du.Abp.Zero.Common", "Du.Abp.ZeroCore", "Du.Abp.ZeroCore.EntityFrameworkCore"}
MAPPING_PROBE = {"Du.Abp", "Du.Abp.AutoMapper", "Du.Abp.Zero.Common", "Du.Abp.ZeroCore"}
REUSE = {"Du.AutoMapper": "14.0.1", "Du.AutoMapper.Collection": "11.0.1"}
RECEIPTS = {"minimal-backend", "mapping", "samples", "source-link"}
AUDIT_ENTRIES = {"minimal-backend", "mapping", "Web.Host", "Migrator"}
MAPPING_PATH = ("openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/"
                "candidate-mapping.json")
KINDS = {"nupkg": ("feed", "dll"), "snupkg": ("symbols", "pdb")}


class HandoffError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise HandoffError(message)


def hex_digest(value, length):
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value)


def exact_keys(data, keys, label):
    require(isinstance(data, dict), f"{label} 应为对象")
    missing, unexpected = keys - data.keys(), data.keys() - keys
    require(not missing and not unexpected,
            f"{label} 集合不符，缺少 {sorted(missing)}，额外 {sorted(unexpected)}")


def read_json(data, label):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), f"{label} 存在重复 JSON 键")
        return result

    try:
        document = json.loads(data, object_pairs_hook=unique)
    except (ValueError, UnicodeError) as error:
        raise HandoffError(f"{label} 无法解析 JSON") from error
    require(isinstance(document, dict), f"{label} 应为 JSON 对象")
    return document


def bundle_file(root, relative):
    path = root / relative
    require(path.is_file() and path.resolve() == path, f"{relative} 文件缺失、失效或使用符号链接")
    return path


def descriptor(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"bytes": path.stat().st_size, "sha256": digest}


def check_file(root, relative, expected):
    path = bundle_file(root, relative)
    exact_keys(expected, {"bytes", "sha256"}, relative)
    actual = descriptor(path)
    require(type(expected["bytes"]) is int and expected["bytes"] > 0 and hex_digest(expected["sha256"], 64),
            f"{relative} 清单长度或 SHA-256 无效")
    require(actual["bytes"] == expected["bytes"], f"{relative} 长度不符")
    require(actual["sha256"] == expected["sha256"], f"{relative} SHA-256 不符")
    return path


def git(repo, *args):
    result = subprocess.run(["git", "--no-replace-objects", "-C", str(repo), *args],
                            capture_output=True, check=False)
    require(result.returncode == 0, f"Git 对象无法读取（{args[0]}）")
    return result.stdout


def archived_mapping(repo, commit, mapping_path=MAPPING_PATH):
    try:
        return git(repo, "show", f"{commit}:{mapping_path}")
    except HandoffError as error:
        raise HandoffError(f"主仓提交缺少归档映射 {mapping_path}") from error


def archive_path(name, kind, version=VERSION):
    folder, _ = KINDS[kind]
    return f"{folder}/{name}.{version}.{kind}"


def archive_member_path(name, kind):
    return f"lib/{TARGET}/{name.removeprefix('Du.')}.{KINDS[kind][1]}"


def check_archive(path, name, kind, commit, dependencies, *, version=VERSION):
    label = path.name
    member = archive_member_path(name, kind)
    try:
        with ZipFile(path) as package:
            names = package.namelist()
            require(len(names) == len({entry.casefold() for entry in names}), f"{label} ZIP 成员重名")
            specs = [entry for entry in names if entry.lower().endswith(".nuspec")]
            require(specs == [f"{name}.nuspec"], f"{label} nuspec 文件不符")
            metadata = ElementTree.fromstring(package.read(specs[0])).find("{*}metadata")
            require(metadata is not None, f"{label} 缺少 nuspec metadata")
            for key, expected in (("id", name), ("version", version)):
                nodes = metadata.findall(f"{{*}}{key}")
                require(len(nodes) == 1 and nodes[0].text == expected, f"{label} nuspec {key} 不符")
            repositories = metadata.findall("{*}repository")
            require(len(repositories) == 1 and repositories[0].get("type") == "git"
                    and repositories[0].get("url") == REPOSITORY
                    and repositories[0].get("commit") == commit, f"{label} nuspec 生产仓库或提交不符")
            groups = metadata.findall("{*}dependencies/{*}group")
            require(len(groups) == 1 and groups[0].get("targetFramework") == TARGET,
                    f"{label} nuspec 依赖目标不符")
            selected = {}
            for dependency in groups[0]:
                identity = dependency.get("id", "").casefold()
                require(identity and identity not in selected, f"{label} nuspec 依赖重复或缺少 ID")
                selected[identity] = dependency.get("version")
            managed = {key: value for key, value in selected.items()
                       if key.startswith(("du.abp", "abp", "du.automapper", "automapper"))}
            require(managed == {key.casefold(): value for key, value in dependencies.items()},
                    f"{label} nuspec 框架或映射依赖与固定映射不符")
            binaries = {entry for entry in names if entry.lower().endswith((".dll", ".pdb"))}
            require(binaries == {member}, f"{label} 目标成员不符，预期 {member}")
            return hashlib.sha256(package.read(member)).hexdigest()
    except HandoffError:
        raise
    except (BadZipFile, ElementTree.ParseError, RuntimeError, OSError) as error:
        raise HandoffError(f"{label} 无法读取实包身份") from error


def check_source_link(report, commit, archives, members, *, version=VERSION):
    require(type(report.get("schema")) is int and report["schema"] == 1
            and report.get("commit") == commit and report.get("version") == version,
            "Source Link 回执版本或生产提交不符")
    exact_keys(report.get("packages"), PACKAGES, "Source Link 包覆盖")
    total = Counter()
    for name, proof in report["packages"].items():
        label = f"Source Link {name}"
        for kind, (_, asset) in KINDS.items():
            require(proof[kind]["sha256"] == archives[archive_path(name, kind, version)]["sha256"]
                    and proof[kind]["name"] == Path(archive_path(name, kind, version)).name,
                    f"{label} {kind} 与本批归档不符")
            require(proof[asset].get("path") == archive_member_path(name, kind)
                    and proof[asset]["sha256"] == members[name][kind], f"{label} {asset} 成员路径或摘要不符")
        require(proof["issues"] == [], f"{label} 仍有问题")
        documents = proof["documents"]
        require(isinstance(documents, list) and documents, f"{label} 缺少逐文档回执")
        observed = Counter()
        rows = set()
        for document in documents:
            row = document["row"]
            require(type(row) is int and row > 0 and row not in rows
                    and document.get("source") in {"sourceLink", "embedded", "generated"}
                    and document.get("status") == "verified", f"{label} 文档行 {row!r} 无有效核实结果")
            hash_length = {"sha1": 40, "sha256": 64}.get(document.get("algorithm"), 0)
            require(hash_length and hex_digest(document.get("hash"), hash_length),
                    f"{label} 文档行 {row} 源文件摘要无效")
            source = document["source"]
            logical_name = document.get("name")
            prefix = f"/_generated/{name.removeprefix('Du.')}/" if source == "generated" else "/_/src/"
            require(isinstance(logical_name, str) and logical_name.startswith(prefix)
                    and all(segment not in (".", "..") and re.fullmatch(r"[A-Za-z0-9._ -]+", segment)
                            for segment in logical_name.removeprefix(prefix).split("/")),
                    f"{label} 文档行 {row} 逻辑路径无效")
            if source == "sourceLink":
                path = quote(logical_name.removeprefix("/_/"), safe="/")
                expected = f"https://raw.githubusercontent.com/dusdong/aspnetboilerplate/{commit}/{path}"
                require(document.get("url") == expected and document.get("verifiedBy") in {"https", "httpsCache"},
                        f"{label} 文档行 {row} URL 与该文档的生产提交路径或远端核实方式不符")
            else:
                require("url" not in document and "verifiedBy" not in document,
                        f"{label} 文档行 {row} 非远端来源携带远端核实字段")
            rows.add(row)
            observed[document["source"]] += 1
        require(rows == set(range(1, len(documents) + 1)), f"{label} 文档行不连续")
        counts = {source: observed[source] for source in ("sourceLink", "embedded", "generated")}
        counts.update(documents=len(documents), verified=len(documents), failed=0, pending=0)
        require(proof["counts"] == counts, f"{label} 文档总数不符")
        total.update(counts)
    require(report["counts"] == dict(total) and total["sourceLink"] > 0, "Source Link 批次文档总数不符")


def check_minimal(report, commit, tree, archives, members, *, version=VERSION):
    require(report.get("commit") == commit and report.get("tree") == tree, "最小后端回执生产身份不符")
    exact_keys(report.get("frameworkAssemblies"), CORE, "最小后端实载覆盖")
    for name, entry in report["frameworkAssemblies"].items():
        require(entry["archiveSha256"] == archives[archive_path(name, "nupkg", version)]["sha256"]
                and entry["dllSha256"] == members[name]["nupkg"], f"最小后端 {name} 实耗包或实载摘要不符")
    record = report["record"]
    post, get = (report["httpObservation"][key] for key in ("post", "get"))
    active, committed = post["active"], post["committed"]
    identity = ("request", "unitId", "transactionId")
    require(active["transactional"] is True and active["connectionOpen"] is True
            and committed["transactionCleared"] is True and committed["eventName"] == "Completed"
            and all(active[key] and active[key] == committed[key] for key in identity)
            and all(post[key] and get[key] and post[key] != get[key]
                    for key in ("request", "scope", "unitId", "contextId"))
            and get["records"] == [record] and get["moduleInitialized"] is True,
            "最小后端 SQLite 事务或跨请求唯一读回不符")
    negative = report["negativeCases"]
    require(report["postStatus"] == 201 and report["getStatus"] == 200
            and len(report["directDatabaseRow"]) == 2
            and report["directDatabaseRow"][0].casefold() == record["id"].casefold()
            and report["directDatabaseRow"][1] == record["value"]
            and negative["net9"]["restoreExitCode"] == 1
            and {value["libraryId"] for value in negative["net9"]["reasons"] if value["code"] == "NU1202"}
            == {"Du.Abp.AspNetCore", "Du.Abp.EntityFrameworkCore"}
            and negative["missingEdge"]["restoreExitCode"] == 0
            and negative["missingEdge"]["restoreGraph"]["exitCode"] == 1,
            "最小后端缺少 HTTP、独立 SQLite 读回或目标及缺边负例结果")


def check_mapping(report, commit, tree, mapping_digest, archives, members, reuse, *, version=VERSION):
    source, business, consumed = (report[key] for key in ("source", "business", "consumed"))
    require(source["commit"] == commit and source["tree"] == tree and source["mappingSha256"] == mapping_digest,
            "映射回执生产身份或输入映射不符")
    require(business["scenarios"] == dict.fromkeys(("user", "collection", "projection"), "passed")
            and business["configuration"]["bootstrapped"] is True
            and business["user"] == dict.fromkeys(("targetRetained", "rolesRetained", "roleMemberRetained"), True)
            and business["collection"] == dict.fromkeys(
                ("targetRetained", "matchingItemRetained", "newItemCreated", "oldItemRemoved"), True)
            and business["projection"]["provider"] == "Microsoft.EntityFrameworkCore.Sqlite"
            and hex_digest(business["projection"]["sqlSha256"], 64) and business["projection"]["rowCount"] == 3,
            "映射业务回执缺少配置、对象、集合或 SQLite 投影")
    exact_keys(consumed, MAPPING_PROBE | REUSE.keys(), "映射实耗包覆盖")
    loaded = {entry["Name"]: entry["Sha256"] for entry in business["assemblies"]}
    reused_dlls = {}
    for name, entry in consumed.items():
        expected = (version, archives[archive_path(name, "nupkg", version)]["sha256"]) if name in MAPPING_PROBE else (
            REUSE[name], reuse[name]["archiveSha256"])
        require((entry["version"], entry["sha256"]) == expected, f"映射 {name} 实耗包不符")
        digest = loaded.get(name.removeprefix("Du."))
        if name in MAPPING_PROBE:
            require(digest == members[name]["nupkg"], f"映射 {name} 实载程序集摘要不符")
        else:
            require(hex_digest(digest, 64), f"映射 {name} 缺少实载程序集摘要")
            reused_dlls[name] = digest
    return reused_dlls


def check_servicing_samples(directory, manifest, expected):
    """独立本地预验，禁止将其作为历史移交输入。"""
    require(hashlib.sha256(manifest.read_bytes()).hexdigest() == expected, "本地清单摘要不符")
    config = json.loads(manifest.read_bytes())
    require(config["mode"] == "local-servicing" and config["samplesCommit"] == SAMPLES, "Samples 预验身份不符")
    for batch in ("old", "candidate"):
        for role in ("simple-host", "simple-migrator"):
            folder = directory / batch / role
            exported = json.loads((folder / "export.json").read_bytes())
            rows = json.loads((folder / "assets.json").read_bytes())
            wanted = PACKAGES if role == "simple-host" else PACKAGES - {
                "Du.Abp.Web.Common", "Du.Abp.AspNetCore", "Du.Abp.AspNetCore.SignalR"}
            require(exported["base"] == SAMPLES and exported["old"] == (batch == "old")
                    and bool(exported["overlay"]) == (batch == "candidate")
                    and {n for n in rows if n.startswith("Du.")} == wanted | REUSE.keys(), "本地导出或角色集合不符")
            for name in wanted | REUSE.keys():
                version = REUSE.get(name, config["version"])
                if batch == "old" and name not in REUSE:
                    version = "10.5.1" if name in {"Du.Abp.Web.Common", "Du.Abp.EntityFramework.Common",
                                                  "Du.Abp.EntityFrameworkCore"} else "10.5.4"
                require(rows[name]["identity"] == f"{name}/{version}", f"{name} 入口混批")
            for path, digest in json.loads((folder / "published.json").read_bytes()).items():
                require(hashlib.sha256((folder / "publish" / path).read_bytes()).hexdigest() == digest,
                        f"{role} 发布文件变化 {path}")


def check_servicing_runs(directory):
    """复核本地预验的独立回执，旧批历史始终按写入时的版本解释。"""
    def load(relative):
        return json.loads((directory / relative).read_bytes())

    fresh = load("fresh/install/result.json")
    transition = load("transition/result.json")
    backup = load("transition/restored/backup.json")
    require(backup["backupSha256"] == hashlib.sha256((directory / "transition/baseline/pre-upgrade.bak").read_bytes()).hexdigest(),
            "还原文件摘要漂移")
    before, after, rollback = (transition[key] for key in ("before", "after", "rollback"))
    source = before["database"]["databaseGuid"]
    require(source == after["database"]["databaseGuid"] == rollback["database"]["databaseGuid"]
            == backup["source"]["databaseGuid"] and backup["database"]["databaseGuid"] != source,
            "回切或恢复库身份不符")
    require(len(fresh["migrations"]) == len(before["migrations"]) == 29
            and {m["productVersion"] for m in fresh["migrations"]} == {"10.0.16"}
            and {m["productVersion"] for m in before["migrations"]} == {"10.0.15"}
            and [m["migrationId"] for m in fresh["migrations"]] == [m["migrationId"] for m in before["migrations"]]
            and all(before[key] == after[key] == rollback[key] for key in ("migrations", "catalogSha256")),
            "历史迁移或库结构变化")
    require(len(before["tasks"]) == 1 and len(after["tasks"]) == 2 and after["tasks"][:1] == before["tasks"]
            and after["tasks"] == rollback["tasks"], "任务回切不符")
    for stage, codes in {"fresh/install": [200, 401, 200], "transition/baseline": [200, 401, 200],
                         "transition/restored": [200], "transition/upgrade": [401, 200, 200, 200],
                         "transition/rollback": [200, 200]}.items():
        actions = load(f"{stage}/Web.Host/result.json")["actions"]
        require([a["status"] for a in actions] == [a["taskStatus"] for a in actions] == codes,
                f"{stage} 匿名或授权回执不符")
        expected = fresh if stage == "fresh/install" else after if stage in ("transition/upgrade", "transition/rollback") else before
        require([(str(a["taskId"]), a["key"]) for a in actions if a["action"] == "read"]
                == [(r[0], r[1]) for r in expected["tasks"]], f"{stage} HTTP 读回的任务与 SQL 不符")
        local = stage in ("fresh/install", "transition/upgrade")
        runtime = "10.0.16" if local else "10.0.15"
        for role in (["Migrator", "Web.Host"] if local or stage == "transition/baseline" else ["Web.Host"]):
            result = load(f"{stage}/{role}/load-reconciliation.json")
            require(all(Path(row["path"]).parent.name == runtime for row in result["shared"].values()),
                    f"{stage} {role} 共享框架路径不符")
            required = {"Microsoft.Data.SqlClient", "Microsoft.EntityFrameworkCore.SqlServer"}
            if role == "Web.Host":
                required.add("Microsoft.AspNetCore.Authentication.JwtBearer")
            require(all(result["assemblies"][name]["status"] == "loaded" for name in required),
                    f"{stage} {role} Provider 未加载")


def check_samples(report, commit, archives, members, reuse, reused_dlls, *, require_bcl=False, version=VERSION):
    require(report["framework"] == commit and report["samples"] == SAMPLES and report["version"] == version,
            "Samples 回执框架或样本源码身份不符")
    hosts = report["hosts"]
    exact_keys(hosts, {"old", "restored", "candidate", "rollback"}, "Samples 业务入口")
    actions = {role: [(row["action"], row["status"]) for row in result["actions"]]
               for role, result in hosts.items()}
    require(actions == {"old": [("create", 200), ("read", 200)], "restored": [("read", 200)],
                        "candidate": [("anonymous", 401), ("read", 200), ("create", 200), ("read", 200)],
                        "rollback": [("read", 200), ("read", 200)]}, "Samples K1、K2 或 401/200 回执缺失")
    keys = {role: [(row["key"], row["id"], row["tenantId"])
                   for row in result["actions"] if row["action"] == "read"]
            for role, result in hosts.items()}
    original = hosts["old"]["database"]["databaseGuid"]
    require(keys["old"] == keys["restored"] == keys["candidate"][:1]
            and keys["candidate"] == keys["rollback"] and len(set(keys["rollback"])) == 2
            and hosts["candidate"]["database"]["databaseGuid"] == hosts["rollback"]["database"]["databaseGuid"]
            == original and hosts["restored"]["database"]["databaseGuid"] != original
            and hex_digest(report["backupSha256"], 64) and len(report["migrationHistory"]) == 29,
            "Samples 恢复点、原库或业务键对账不符")
    exact_keys(report["schema"], {"columns", "keys", "indexes", "foreignKeys"}, "Samples SQL 目录结构")
    require(all(hex_digest(digest, 64) for digest in report["schema"].values())
            and len({row["migrationId"] for row in report["migrationHistory"]}) == 29
            and {row["productVersion"] for row in report["migrationHistory"]} == {"10.0.15"},
            "Samples SQL 目录结构摘要或迁移记录不符")
    resource_names = {"hostExited", "migratorExited", "containerRemoved", "volumeRemoved", "privateWorkRemoved"}
    require(report["resources"] == dict.fromkeys(resource_names, True), "Samples 隔离资源回收回执不完整")
    exact_keys(report["entries"], {"Web.Host", "Migrator"}, "Samples 发布入口")
    for role, names in (("Web.Host", PACKAGES), ("Migrator", PACKAGES - {
            "Du.Abp.AspNetCore", "Du.Abp.AspNetCore.SignalR", "Du.Abp.Web.Common"})):
        entries = report["entries"][role]["packages"]
        providers = {"Microsoft.Data.SqlClient": "6.1.7"}
        if role == "Web.Host":
            providers["Microsoft.AspNetCore.Authentication.JwtBearer"] = "10.0.15"
            if require_bcl:
                providers["Microsoft.Bcl.Cryptography"] = "10.0.16"
        exact_keys(entries, names | REUSE.keys() | providers.keys(), f"Samples {role} 实耗包覆盖")
        for name, provider_version in providers.items():
            entry = entries[name]
            load_state = "published-only" if name == "Microsoft.Bcl.Cryptography" else "loaded"
            require(entry["version"] == provider_version and entry["status"] == load_state
                    and hex_digest(entry["dllSha256"], 64), f"Samples {role} {name} 实载证据不符")
        published_only = {"Du.AutoMapper.Collection"}
        if role == "Migrator":
            published_only.update(("Du.AutoMapper", "Du.Abp.AutoMapper"))
        for name in names | REUSE.keys():
            entry = entries[name]
            if name in names:
                expected = version, archives[archive_path(name, "nupkg", version)]["sha256"], members[name]["nupkg"]
            else:
                expected = REUSE[name], reuse[name]["archiveSha256"], reused_dlls[name]
            require((entry["version"], entry["nupkgSha256"], entry["dllSha256"]) == expected,
                    f"Samples {role} {name} 实耗包或程序集摘要不符")
            expected_status = "published-only" if name in published_only else "loaded"
            require(entry["status"] == expected_status, f"Samples {role} {name} 加载状态不符")


def check_production(repo, manifest, mapping, version):
    from verify_next_major_consumer import PRODUCTION_MANIFEST_SHA256

    source = manifest["production"]
    commit, tree = manifest["frameworkCommit"], manifest["frameworkTree"]
    require(manifest["productionManifestSha256"] == PRODUCTION_MANIFEST_SHA256,
            "交接清单与正式制包清单的独立摘要不符")
    require((source["mode"], source["version"], source["tfm"], source["repository"],
             source["commit"], source["toolCommit"], source["tree"], source["mappingSha256"],
             source["coreBaselineSha256"]) ==
            ("production", version, TARGET, REPOSITORY, commit, commit, tree,
             manifest["mapping"]["file"]["sha256"], mapping["coreBaselineSha256"]),
            "正式制包来源与候选清单不符")
    for path, digest in source["inputs"].items():
        require(hashlib.sha256(git(repo, "show", f"{commit}:{path}")).hexdigest() == digest,
                f"制包输入 {path} 与生产源码树不符")


def check_advisories(reports, version, reused_dlls, production_digest):
    report = reports["advisories"]
    require(report.get("productionManifestSha256") == production_digest, "公告回执与正式制包清单不符")
    require(report["version"] == version and report["target"] == TARGET, "四入口公告回执版本不符")
    exact_keys(report["entries"], AUDIT_ENTRIES, "公告回执四入口")
    for role, entry in report["entries"].items():
        consumer = reports["samples"]["entries"][role] if role in ("Web.Host", "Migrator") else reports[role]
        require(hex_digest(entry["assetsSha256"], 64) and entry["assetsSha256"] == consumer["assetsSha256"],
                f"{role} 公告回执与消费图摘要不符")
        require(entry["actualMatches"] == [],
                f"{role} 仍有实际包 ID 公告命中")
        shared = {"Microsoft.NETCore.App", "Microsoft.AspNetCore.App"}
        exact_keys(entry["shared"], shared, f"{role} 实载共享框架")
        require(all(row["version"] == "10.0.16" and hex_digest(row["sha256"], 64)
                    for row in entry["shared"].values()), f"{role} 实载共享框架补丁与回执不符")
    require(report["engineDllSha256"] == reused_dlls["Du.AutoMapper"] and report["unresolved"] == [],
            "公告处置未绑定实际映射引擎或存在待判定项")


def verify(repo, root, approved, *, version=VERSION, framework_repo=None):
    from inventory_next_major_preview import FRAMEWORK

    require(hex_digest(approved, 64), "须提供独立取得的 64 位小写清单 SHA-256")
    release_10_6 = version == FRAMEWORK_10_6
    require(release_10_6 or version == VERSION, "未登记的候选版本")
    mapping_path = FRAMEWORK_10_6_MAPPING if release_10_6 else MAPPING_PATH
    root = root.resolve()
    manifest_bytes = bundle_file(root, "manifest.json").read_bytes()
    require(hashlib.sha256(manifest_bytes).hexdigest() == approved, "manifest.json 独立 SHA-256 不符")
    manifest = read_json(manifest_bytes, "manifest.json")
    require(type(manifest.get("schema")) is int and manifest["schema"] == 1
            and manifest.get("version") == version, "清单格式或候选版本不符")
    main, commit, tree = (manifest[key] for key in ("mainCommit", "frameworkCommit", "frameworkTree"))
    require(all(hex_digest(value, 40) for value in (main, commit, tree)), "清单 Git 身份须为完整 SHA")
    require(git(repo, "cat-file", "-t", main) == b"commit\n", "主仓 SHA 应为 Git 提交")
    for path, expected in (("aspnetboilerplate", commit), ("aspnetboilerplate-samples", SAMPLES)):
        entry = f"160000 commit {expected}\t{path}\n".encode()
        require(git(repo, "ls-tree", main, "--", path) == entry, f"主仓 {path} 实际 gitlink 不符")
    if release_10_6:
        framework_repo = framework_repo or repo / "aspnetboilerplate"
        require(git(framework_repo, "rev-parse", f"{commit}^{{tree}}").decode().strip() == tree,
                "框架提交的实际源码树不符")
    mapping_ref = manifest["mapping"]
    require(mapping_ref["gitPath"] == mapping_path, f"清单映射 Git 路径应为 {mapping_path}")
    mapping_file = check_file(root, "mapping.json", mapping_ref["file"])
    mapping_bytes = mapping_file.read_bytes()
    require(mapping_bytes == archived_mapping(repo, main, mapping_path), "交接映射与主仓提交实际内容不符")
    mapping = read_json(mapping_bytes, "mapping.json")
    require(mapping["plannedVersion"] == version and (release_10_6 or mapping["baseSamplesCommit"] == SAMPLES), "固定映射身份不符")
    if release_10_6:
        check_production(framework_repo, manifest, mapping, version)
    packages, reuse = mapping["candidatePackages"], mapping["independentReuse"]
    exact_keys(packages, PACKAGES, "固定映射框架包")
    exact_keys(reuse, REUSE.keys(), "固定映射独立包")
    for name, reused_version in REUSE.items():
        require(reuse[name]["version"] == reused_version and hex_digest(reuse[name]["archiveSha256"], 64),
                f"固定映射独立包 {name} 版本或摘要无效")
    archives = manifest["archives"]
    exact_keys(archives, {archive_path(name, kind, version) for name in PACKAGES for kind in KINDS}, "归档清单")
    for kind, (folder, _) in KINDS.items():
        directory = root / folder
        if directory.is_dir():
            unexpected = {entry.name for entry in directory.iterdir()
                          if entry.suffix.lower() in {".nupkg", ".snupkg"}
                          and f"{folder}/{entry.name}" not in archives}
            require(not unexpected, f"{folder} 多出归档 {sorted(unexpected)}")
    members = {}
    for name in sorted(PACKAGES):
        members[name] = {}
        row = packages[name]
        require(row["version"] == version and row["target"] == TARGET, f"固定映射 {name} 版本或目标不符")
        for kind in KINDS:
            relative = archive_path(name, kind, version)
            path = check_file(root, relative, archives[relative])
            members[name][kind] = check_archive(path, name, kind, commit, row["dependencies"], version=version)
    exact_keys(manifest["receipts"], RECEIPTS | ({"advisories"} if release_10_6 else set()), "交接回执")
    reports = {}
    for role, expected in manifest["receipts"].items():
        path = check_file(root, f"evidence/{role}.json", expected)
        reports[role] = read_json(path.read_bytes(), f"{role} 回执")
    role = "source-link"
    try:
        check_source_link(reports[role], commit, archives, members, version=version)
        role = "minimal-backend"
        check_minimal(reports[role], commit, tree, archives, members, version=version)
        role = "mapping"
        reused_dlls = check_mapping(reports[role], commit, tree, mapping_ref["file"]["sha256"],
                                    archives, members, reuse, version=version)
        role = "samples"
        check_samples(reports[role], commit, archives, members, reuse, reused_dlls, require_bcl=release_10_6 or commit == FRAMEWORK,
                      version=version)
        if release_10_6:
            role = "advisories"
            check_advisories(reports, version, reused_dlls, manifest["productionManifestSha256"])
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise HandoffError(f"{role} 回执字段缺失或类型无效 {error}") from error
    return commit


def main():
    from inventory_next_major_preview import FRAMEWORK, MANIFEST_SHA256

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="可读取清单所列主仓提交的普通克隆")
    parser.add_argument("--bundle", type=Path, required=True, help="包含 manifest.json 的交接目录")
    parser.add_argument("--manifest-sha256", required=True, help="从独立渠道取得的 manifest.json SHA-256")
    parser.add_argument("--version", choices=(VERSION, FRAMEWORK_10_6), default=VERSION)
    parser.add_argument("--framework-repo", type=Path, help="包含生产提交的框架克隆")
    args = parser.parse_args()
    try:
        if args.version == VERSION:
            require(args.manifest_sha256 == MANIFEST_SHA256, "manifest.json 独立 SHA-256 与历史批次不符")
        commit = verify(args.repo, args.bundle, args.manifest_sha256,
                        version=args.version, framework_repo=args.framework_repo)
        if args.version == VERSION:
            require(commit == FRAMEWORK, "框架生产提交与历史批次不符")
    except (HandoffError, OSError, KeyError, TypeError, AttributeError) as error:
        print(f"交接核对失败：{error}", file=sys.stderr)
        return 1
    print(f"交接核对通过：{commit}，11 份主包、11 份符号包、{4 if args.version == VERSION else 5} 类回执")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
