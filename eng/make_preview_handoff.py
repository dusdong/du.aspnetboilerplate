#!/usr/bin/env python3
"""从已经完成的验收原件制备脱敏离线交接目录。"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

import verify_preview_handoff as handoff


def read(path):
    return json.loads(path.read_bytes())


def selected(document, *names):
    return {name: document[name] for name in names}


def minimal(independent, http_evidence):
    report = read(independent)
    raw = read(http_evidence)
    post, get = (json.loads(raw[method]["rawBody"]) for method in ("post", "get"))
    observed = {f"Du.{row['fullName'].split(',')[0]}": row["sha256"]
                for row in get["frameworkAssemblies"]}
    comparison = {name: row["dllSha256"] for name, row in report["frameworkAssemblies"].items()}
    if observed != comparison or len(get["frameworkAssemblies"]) != len(observed):
        raise ValueError("最小后端 HTTP 实载清单与独立回执不符")
    if (raw["post"]["status"], raw["get"]["status"]) != (report["postStatus"], report["getStatus"]):
        raise ValueError("最小后端 HTTP 状态与独立回执不符")
    common = ("request", "scope", "unitId", "contextId")
    result = selected(report, "commit", "tree", "record", "postStatus", "getStatus", "directDatabaseRow")
    result["frameworkAssemblies"] = {
        name: selected(row, "archiveSha256", "dllSha256") for name, row in report["frameworkAssemblies"].items()
    }
    transaction = ("request", "unitId", "transactionId")
    result["httpObservation"] = {
        "post": selected(post, *common) | {
            "active": selected(post["active"], *transaction, "transactional", "connectionOpen"),
            "committed": selected(post["committed"], *transaction, "eventName", "transactionCleared"),
        },
        "get": selected(get, *common, "records", "moduleInitialized"),
    }
    negative = report["negativeCases"]
    result["negativeCases"] = {
        "net9": {"restoreExitCode": negative["net9"]["restoreExitCode"],
                 "reasons": [selected(row, "code", "libraryId") for row in negative["net9"]["reasons"]]},
        "missingEdge": selected(negative["missingEdge"], "restoreExitCode") | {
            "restoreGraph": selected(negative["missingEdge"]["restoreGraph"], "exitCode")
        }
    }
    return result


def mapping(folder):
    business = read(folder / "business.json")
    projection = business["projection"]
    sql = projection["executed"]["Sql"]
    if not sql.strip():
        raise ValueError("映射 SQLite 回执缺少已执行的 SQL")
    return {
        "source": selected(read(folder / "source.json"), "commit", "tree", "mappingSha256"),
        "consumed": {name: selected(row, "version", "sha256")
                     for name, row in read(folder / "consumed.json").items()},
        "business": {
            "scenarios": business["scenarios"],
            "configuration": selected(business["configuration"], "bootstrapped"),
            "user": selected(business["user"], "targetRetained", "rolesRetained", "roleMemberRetained"),
            "collection": selected(business["collection"], "targetRetained", "matchingItemRetained",
                                   "newItemCreated", "oldItemRemoved"),
            "projection": {"provider": projection["provider"], "sqlSha256": hashlib.sha256(sql.encode()).hexdigest(),
                           "rowCount": len(projection["result"])},
            "assemblies": [selected(row, "Name", "Sha256") for row in business["assemblies"]],
        },
    }


def samples(path):
    report = read(path)
    return selected(report, "framework", "samples", "version", "backupSha256", "schema", "resources") | {
        "migrationHistory": [selected(row, "migrationId", "productVersion") for row in report["migrationHistory"]],
        "hosts": {
            role: {"database": selected(value["database"], "databaseGuid"),
                   "actions": [selected(row, "action", "status", "key", *(
                       ("id", "tenantId") if row["action"] == "read" else ()
                   )) for row in value["actions"]]}
            for role, value in report["hosts"].items()
        },
        "entries": {
            role: {"packages": {name: selected(row, "version", "dllSha256", "status", *(
                ("nupkgSha256",) if name.startswith("Du.") else ()
            )) for name, row in value["packages"].items()}}
            for role, value in report["entries"].items()
        },
    }


def write(path, data):
    content = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.write_text(content, encoding="utf-8")
    return hashlib.sha256(content.encode()).hexdigest()


def build(args):
    if not handoff.hex_digest(args.main_commit, 40) or not handoff.hex_digest(args.framework_commit, 40):
        raise handoff.HandoffError("主仓和框架生产提交须为完整 SHA")
    if handoff.git(args.framework_repo, "cat-file", "-t", args.framework_commit) != b"commit\n":
        raise handoff.HandoffError("框架生产 SHA 应为 Git 提交")
    tree = handoff.git(args.framework_repo, "rev-parse", f"{args.framework_commit}^{{tree}}").decode().strip()
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError("输出目录必须尚不存在")
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        root = Path(scratch) / "bundle"
        for folder in ("feed", "symbols", "evidence"):
            (root / folder).mkdir(parents=True)
        mapping_path = root / "mapping.json"
        mapping_path.write_bytes(handoff.archived_mapping(args.repo, args.main_commit))
        manifest = {
            "schema": 1, "version": handoff.VERSION, "mainCommit": args.main_commit,
            "frameworkCommit": args.framework_commit, "frameworkTree": tree,
            "mapping": {"gitPath": handoff.MAPPING_PATH, "file": handoff.descriptor(mapping_path)},
            "archives": {}, "receipts": {},
        }
        archives = args.archives.resolve()
        for name in sorted(handoff.PACKAGES):
            for kind in handoff.KINDS:
                relative = handoff.archive_path(name, kind)
                path = root / relative
                shutil.copyfile(handoff.bundle_file(archives, relative), path)
                manifest["archives"][relative] = handoff.descriptor(path)
        reports = {
            "minimal-backend": minimal(args.minimal, args.minimal_http),
            "mapping": mapping(args.mapping_run),
            "samples": samples(args.samples),
            "source-link": read(args.source_link),
        }
        for role, report in reports.items():
            path = root / "evidence" / f"{role}.json"
            write(path, report)
            manifest["receipts"][role] = handoff.descriptor(path)
        approved = write(root / "manifest.json", manifest)
        handoff.verify(args.repo, root, approved)
        os.rename(root, output)
    print(approved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--main-commit", required=True)
    parser.add_argument("--framework-repo", type=Path, required=True)
    parser.add_argument("--framework-commit", required=True)
    parser.add_argument("--archives", type=Path, required=True, help="含 feed/ 与 symbols/ 的生产归档目录")
    parser.add_argument("--minimal", type=Path, required=True, help="最小后端本轮独立复算回执")
    parser.add_argument("--minimal-http", type=Path, required=True, help="同次最小后端 net10.0-http.json")
    parser.add_argument("--mapping-run", type=Path, required=True, help="本批映射 source、consumed、business 目录")
    parser.add_argument("--samples", type=Path, required=True, help="Samples 本轮独立复算回执")
    parser.add_argument("--source-link", type=Path, required=True, help="本批 B2 独立远端取件回执")
    parser.add_argument("--output", type=Path, required=True, help="尚不存在的交接目录，其父目录须已创建")
    args = parser.parse_args()
    try:
        build(args)
    except (ValueError, OSError, KeyError, RuntimeError, TypeError) as error:
        print(f"交接生成失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
