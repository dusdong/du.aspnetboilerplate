"""复算普通克隆内的 Samples R5 同库演练回执。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
RECEIPT = HERE / "receipt.json"
PATCH = HERE / "samples-build-input.patch"
PUBLISHED_SAMPLES = "19de4d9f0c2caaeb69af31a52fe3633d37750c15"
SOURCES = ("SimpleTaskSystem/aspnet-core/", "SimpleTaskSystem/validation/ObserveTaskAudit.cs")
FRAMEWORKS = {"Microsoft.NETCore.App", "Microsoft.AspNetCore.App"}
PROCESSES = {
    "source-migrator": ("net9.0-Migrator", "9.0.10", 6),
    "source-host": ("net9.0-Web.Host", "9.0.10", 6),
    "target-migrator": ("net10.0-Migrator", "10.0.15", 6),
    "target-host": ("net10.0-Web.Host", "10.0.15", 6),
    "before-restored-host": ("net9.0-Web.Host", "9.0.10", 9),
    "after-restored-host": ("net10.0-Web.Host", "10.0.15", 8),
}


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha(data):
    serialized = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(serialized).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def verify_source(checkout, expected):
    commit = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    require(commit in (expected["samplesCommit"], PUBLISHED_SAMPLES), "Samples 提交与登记输入不符")
    paths = subprocess.check_output(["git", "-C", checkout, "ls-files", "-z", "--cached",
                                     "--others", "--exclude-standard", "--", *SOURCES], text=True).split("\0")
    index = {path: sha(checkout / path) for path in paths if path}
    require(len(index) == expected["sourceFileCount"] and canonical_sha(index) == expected["sourceFileIndexSha256"],
            "Samples 构建输入文件摘要不符")
    route = "已发布固定提交" if commit == PUBLISHED_SAMPLES else "现场基点加补丁"
    print(f"Samples {route} {commit}，{len(index)} 份输入文件通过")


def verify_builds(builds):
    signed = read(HERE.parent / "r5-webhook-public-evidence/verified-downloads.json")["packages"]
    expected_counts = {"net9.0-Migrator": (81, 10), "net9.0-Web.Host": (116, 13),
                       "net10.0-Migrator": (66, 10), "net10.0-Web.Host": (94, 13)}
    require(builds.keys() == expected_counts.keys(), "构建入口缺项")
    for name, build in builds.items():
        graph = build["resolvedPackages"]
        maintained = {key for key in graph if key.startswith("Du.")}
        require((len(graph), len(maintained)) == expected_counts[name] == (build["packages"], build["maintenancePackages"])
                and build["commandExits"] == dict(restore=0, build=0, publish=0), f"{name} 构建与包图不符")
        for key in maintained:
            package, version = key.split("/")
            selected = build["selected"][key]
            require(signed[package]["version"] == version and
                    signed[package]["downloadSha256"] == selected["archiveSha256"] and selected["runtime"],
                    f"{name} {key} 签后摘要或所选资产不符")


def verify_processes(processes, builds):
    require(processes.keys() == PROCESSES.keys(), "实载进程缺项")
    for name, (entry, version, database) in PROCESSES.items():
        loaded = processes[name]
        sql = loaded["sql"]
        commands = [row for row in sql if "serverName" in row]
        identity = loaded["connectedDatabase"]
        require(loaded["exitCode"] == 0 and loaded["entrySha256"] == builds[entry]["dllSha256"] and
                loaded["publishManifestSha256"] == builds[entry]["publishManifestSha256"] and
                set(loaded["shared"]) == FRAMEWORKS and all(row["version"] == version for row in loaded["shared"].values()),
                f"{name} 与发布或共享框架不符")
        require(bool(commands) and len(commands) == loaded["connectionCount"] and identity["databaseId"] == database and
                all(row["pid"] == loaded["pid"] and all(row[field] == identity[field] for field in
                    ("database", "databaseId", "databaseGuid", "serverName")) for row in commands),
                f"{name} 实际 SQL 身份不符")
        for package, row in loaded["provider"].items():
            require(package in builds[entry]["resolvedPackages"] and
                    Path(row["publishPath"]).stem == row["name"] and
                    row["sha256"] == builds[entry]["publishedProviderFiles"][row["publishPath"]],
                    f"{name} 实载 {package} 与所选发布文件不符")
        if loaded["role"] == "Web.Host":
            require({row["step"] for row in commands} == {"count", "list"} and
                    {row["commandId"] for row in commands} == {row["commandId"] for row in sql if row["kind"] == "completed"},
                    f"{name} 缺少匹配成功的取数和计数命令")


def verify_database(receipt):
    sql = receipt["sql"]
    baseline = sql["sourceBaseline"]
    migrator = sql["targetMigrator"]
    history = canonical_sha(baseline["migrations"])
    require(len(baseline["migrations"]) == 29 and migrator["history"] == baseline["migrations"] and
            migrator["beforeMigrationHistorySha256"] == history == migrator["afterMigrationHistorySha256"] and
            migrator["beforeSnapshotSha256"] == migrator["afterSnapshotSha256"] and
            sql["catalogBefore"] == sql["catalogAfter"], "同库迁移、目录或业务快照不符")
    require(all(row["productVersion"] == "9.0.18" for row in baseline["migrations"]), "现有 EF 历史版本不符")
    before, after = [sql["retained"][key] for key in ("preProbe", "postRestore")]
    target = sql["targetWrites"]
    require(before["matches"] == after["matches"] == baseline["matches"] and
            before["targetUsers"] == [] and after["targetUsers"] == [target["targetUser"]] and
            before["loginRows"] + [target["targetLogin"]] == after["loginRows"] and
            before["auditRows"] + target["auditWrites"] == after["auditRows"], "介质恢复写入边界不符")
    for phase, saved in (("before", before), ("after", after)):
        restored = receipt["restores"][saved["identity"]["database"]]
        media = receipt["backups"][phase + "-upgrade"]
        require(media["copyOnly"] and media["checksums"] and
                restored["backupSetId"] == media["backupSetId"] and restored["sha256"] == media["sha256"] and
                restored["identity"] == saved["identity"], f"{phase} 恢复回执和介质身份不符")
        require(sql["verificationWrites"][phase]["verificationLogin"] != target["targetLogin"],
                f"{phase} 的复验登录与候选目标登录归属混淆")

    initial, added = baseline["matches"][0], target["targetUser"]
    for label, observed in (("source-host", [initial]), ("target-host", [initial, added]),
                            ("after-restored-host", [initial, added]), ("before-restored-host", [initial, added])):
        rows = [row for row in receipt["http"] if row["label"] == label]
        require(any(row["result"] == {"Pages.Users": "true"} or row["result"] == {"Pages.Users": True}
                    for row in rows), f"{label} 授权回执不符")
        for record in observed:
            items = [{"id": record["id"], "userName": record["userName"]}]
            if label == "before-restored-host" and record == added:
                items = []
            results = [row for row in rows if row["method"] == "GET" and row["path"] == receipt["client"]["path"] and
                       parse_qs(row["query"]).get("Keyword") == [record["userName"]]]
            require(len(results) == 1 and results[0]["status"] == 200 and results[0]["bearerSent"] and
                    results[0]["tenantId"] == 1 and results[0]["result"] == {"totalCount": len(items), "items": items},
                    f"{label} HTTP 与独立 SQL 不符")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample-source", type=Path)
    args = parser.parse_args()
    receipt = read(RECEIPT)
    require(receipt["schemaVersion"] == 1 and sha(PATCH) == receipt["input"]["inputPatchSha256"], "回执或构建补丁不符")
    verify_builds(receipt["builds"])
    verify_processes(receipt["processes"], receipt["builds"])
    verify_database(receipt)
    if args.sample_source:
        verify_source(args.sample_source.resolve(), receipt["input"])
    print("脱敏回执通过，四入口、29 条历史、两代 HTTP/SQL 和恢复写入已对账")


if __name__ == "__main__":
    main()
