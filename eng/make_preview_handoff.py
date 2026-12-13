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
from verify import VerificationError
from verify_next_major_consumer import read_production_candidate


def read(path):
    return json.loads(path.read_bytes())


def selected(document, *names):
    return {name: document[name] for name in names}


def minimal(report, http_evidence):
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


def samples(report):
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


def production_minimal(run, report, http_evidence):
    raw = read(http_evidence)
    report_data = read(run)
    inputs = read(run.with_name("candidate-consumer-input.json"))
    assemblies = {f"Du.{row['fullName'].split(',')[0]}": row["sha256"]
                  for row in json.loads(raw["get"]["rawBody"])["frameworkAssemblies"]}
    require = handoff.require
    require(report_data["exitCode"] == 0 and set(assemblies) == handoff.CORE, "正式最小后端验收未通过")
    sqlite = read(report)["sqlite"]
    require(report_data["targets"]["candidate-net10"]["pid"] == json.loads(raw["get"]["rawBody"])["runtime"]["pid"]
            and handoff.descriptor(run.parent / "candidate-net10/consumer.sqlite")["sha256"] == sqlite["sha256"],
            "最小后端 HTTP 或 SQLite 原件与正式运行不符")
    row, = sqlite["rows"]
    source = report_data["inputs"]["productionCandidate"]["source"]
    return {
        "commit": source["commit"], "tree": source["tree"], "record": row,
        "postStatus": raw["post"]["status"], "getStatus": raw["get"]["status"],
        "directDatabaseRow": [row["id"], row["value"]], "negativeCases": report_data["negativeCases"],
        "frameworkAssemblies": {
            name: {"archiveSha256": inputs["packages"][name]["package"]["sha256"], "dllSha256": digest}
            for name, digest in assemblies.items()
        }
    }


def production_samples(path, production):
    report = read(path)
    directory = path.parent / "upgrade"
    attempts = [stage for stage in directory.glob("upgrade-*")
                if (stage / "exit").is_file() and (stage / "exit").read_text().strip() == "0"]
    handoff.require(len(attempts) == 1, "Samples 必须有且仅有一次成功升级")
    stage, = attempts
    build = stage / "build"
    source = production["source"]
    candidate = read(build / "candidate.json")
    result = read(stage / "result.json")
    baseline = read(directory / "baseline/registration.json")
    recorded = read(build / "production-input.json")
    handoff.require(report["manifestSha256"] == production["manifestSha256"]
                    and recorded["manifestSha256"] == production["manifestSha256"] and recorded["source"] == source
                    and report["framework"] == result["candidateCommit"] == candidate["frameworkCommit"] == source["commit"]
                    and candidate["samplesCommit"] == handoff.SAMPLES
                    and report["version"] == candidate["version"] == source["version"],
                    "Samples 升级输入与正式制包批次不符")
    handoff.require(result["runId"] == baseline["runId"]
                    and result["database"]["databaseGuid"] == baseline["database"]["databaseGuid"]
                    == report["upgrade"]["database"]["databaseGuid"]
                    and handoff.descriptor(directory / "baseline/pre-upgrade.bak")["sha256"] == report["backupSha256"],
                    "Samples 升级与原库基线不符")
    for role in ("Web.Host", "Migrator"):
        receipt = report["roles"][f"upgrade-{role}"]
        for key, original in (("assetsSha256", build / role / "project.assets.json"),
                              ("loadedSha256", stage / role / "loaded.json"),
                              ("resultSha256", stage / role / "result.json")):
            handoff.require(handoff.descriptor(original)["sha256"] == receipt[key],
                            f"Samples {role} 升级原件与回执不符：{original.name}")
    locations = {
        "old": "baseline", "restored": "restored", "candidate": stage.name, "rollback": f"{stage.name}/rollback",
    }
    return {
        "framework": report["framework"], "samples": handoff.SAMPLES, "version": report["version"],
        "backupSha256": report["backupSha256"], "schema": report["upgrade"]["catalogSha256"],
        "migrationHistory": report["upgrade"]["migrations"],
        "resources": read(stage / "cleanup/resources.json"),
        "hosts": {name: read(directory / relative / "Web.Host/result.json") for name, relative in locations.items()},
        "entries": {
            role: {"assetsSha256": report["roles"][f"upgrade-{role}"]["assetsSha256"],
                   "packages": {name: row | {"dllSha256": row["sha256"]}
                                for name, row in report["roles"][f"upgrade-{role}"]["packages"].items()}}
            for role in ("Web.Host", "Migrator")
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
        version = args.version
        production = version == handoff.FRAMEWORK_10_6
        git_path = handoff.FRAMEWORK_10_6_MAPPING if production else handoff.MAPPING_PATH
        mapping_path.write_bytes(handoff.archived_mapping(args.repo, args.main_commit, git_path))
        archives = args.archives.resolve()
        production_input = read_production_candidate(archives) if production else None
        manifest = {
            "schema": 1, "version": version, "mainCommit": args.main_commit,
            "frameworkCommit": args.framework_commit, "frameworkTree": tree,
            "mapping": {"gitPath": git_path, "file": handoff.descriptor(mapping_path)},
            "archives": {}, "receipts": {},
        }
        for name in sorted(handoff.PACKAGES):
            for kind in handoff.KINDS:
                relative = handoff.archive_path(name, kind, version)
                path = root / relative
                shutil.copyfile(handoff.bundle_file(archives, relative), path)
                manifest["archives"][relative] = handoff.descriptor(path)
                if production_input:
                    expected = production_input[kind]["files"][path.name]
                    handoff.require(manifest["archives"][relative]["sha256"] == expected,
                                    f"{relative} 与正式制包摘要不符")
        if production:
            handoff.require(args.minimal_run and args.audit, "10.6 交接须提供正式最小后端报告及四入口审查回执")
            minimal_input = production_minimal(args.minimal_run, args.minimal, args.minimal_http)
            samples_input = production_samples(args.samples, production_input)
            manifest["production"] = production_input["source"]
            manifest["productionManifestSha256"] = production_input["manifestSha256"]
        else:
            minimal_input = read(args.minimal)
            samples_input = read(args.samples)
        reports = {
            "minimal-backend": minimal(minimal_input, args.minimal_http),
            "mapping": mapping(args.mapping_run),
            "samples": samples(samples_input),
            "source-link": read(args.source_link),
        }
        if production:
            reports["minimal-backend"]["assetsSha256"] = handoff.descriptor(
                args.minimal_run.parent / "candidate-net10/obj/project.assets.json")["sha256"]
            reports["mapping"]["assetsSha256"] = handoff.descriptor(
                args.mapping_run / "consumer/obj/project.assets.json")["sha256"]
            for role, entry in samples_input["entries"].items():
                reports["samples"]["entries"][role]["assetsSha256"] = entry["assetsSha256"]
            reports["advisories"] = read(args.audit)
        for role, report in reports.items():
            path = root / "evidence" / f"{role}.json"
            write(path, report)
            manifest["receipts"][role] = handoff.descriptor(path)
        approved = write(root / "manifest.json", manifest)
        handoff.verify(args.repo, root, approved, version=version, framework_repo=args.framework_repo)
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
    parser.add_argument("--version", choices=(handoff.VERSION, handoff.FRAMEWORK_10_6), default=handoff.VERSION)
    parser.add_argument("--minimal-run", type=Path, help="10.6 最小后端正式消费报告")
    parser.add_argument("--audit", type=Path, help="10.6 四入口公告回执")
    parser.add_argument("--minimal-http", type=Path, required=True, help="同次最小后端 net10.0-http.json")
    parser.add_argument("--mapping-run", type=Path, required=True, help="本批映射 source、consumed、business 目录")
    parser.add_argument("--samples", type=Path, required=True, help="Samples 本轮独立复算回执")
    parser.add_argument("--source-link", type=Path, required=True, help="本批 B2 独立远端取件回执")
    parser.add_argument("--output", type=Path, required=True, help="尚不存在的交接目录，其父目录须已创建")
    args = parser.parse_args()
    try:
        build(args)
    except (ValueError, OSError, KeyError, RuntimeError, TypeError, VerificationError) as error:
        print(f"交接生成失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
