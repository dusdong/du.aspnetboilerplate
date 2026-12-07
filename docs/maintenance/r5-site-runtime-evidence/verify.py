"""复算普通克隆内的 Samples R5 同库演练回执。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
RECEIPT = HERE / "receipt.json"
SUPPLEMENT = HERE / "receipt-supplement.json"
PATCH = HERE / "samples-build-input.patch"
PUBLISHED_SAMPLES = "19de4d9f0c2caaeb69af31a52fe3633d37750c15"
SOURCES = ("SimpleTaskSystem/aspnet-core/", "SimpleTaskSystem/validation/ObserveTaskAudit.cs")
FRAMEWORKS = {"Microsoft.NETCore.App", "Microsoft.AspNetCore.App"}
PROVIDER_VERSIONS = {"net9.0": ("9.0.18", "5.1.6"), "net10.0": ("10.0.15", "6.1.7")}
SQL_CONNECTION_FIELDS = ("serverName", "database", "databaseId", "databaseGuid")
SQL_IDENTITY_FIELDS = (*SQL_CONNECTION_FIELDS, "familyGuid")
SQL_ROW_FIELDS = ("matches", "targetUsers", "loginRows", "auditRows")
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
    digest = canonical_sha(index)
    require(len(index) == expected["sourceFileCount"] and digest == expected["sourceFileIndexSha256"],
            "Samples 构建输入文件摘要不符")
    route = "已发布固定提交" if commit == PUBLISHED_SAMPLES else "现场基点加补丁"
    print(f"Samples {route} {commit}，{len(index)} 份输入文件通过，sourceFileIndexSha256={digest}")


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


def component_rows(entry, build, original):
    tfm, role = entry.split("-", 1)
    for source, field in (("assets", "assetsSha256"), ("deps", "depsSha256"), ("runtimeConfig", "runtimeConfigSha256"),
                          ("publishManifest", "publishManifestSha256"), ("entryDll", "dllSha256")):
        require(original[source]["sha256"] == build[field], f"{entry} 原件摘要 {field} 不符")
    require(original["assets"]["target"] == tfm and
            original["deps"]["target"] == f".NETCoreApp,Version=v{tfm.removeprefix('net')}" and
            Path(original["entryDll"]["path"]).name == f"SimpleTaskSystem.{role}.dll" and
            len(build["runtimeFrameworks"]) == len(FRAMEWORKS) and
            {row["name"]: row["version"] for row in build["runtimeFrameworks"]} ==
            dict.fromkeys(FRAMEWORKS, f"{tfm.removeprefix('net')}.0"),
            f"{entry} 原图目标、发布依赖目标或入口 DLL 不符")
    ef, client = PROVIDER_VERSIONS[tfm]
    packages = {
        f"Microsoft.EntityFrameworkCore/{ef}": ("runtime", None),
        f"Microsoft.EntityFrameworkCore.SqlServer/{ef}": ("runtime", None),
        f"Microsoft.Data.SqlClient/{client}": ("runtimeTargets", "unix"),
    }
    components = original["components"]
    expected = {}
    for key, (section, rid) in packages.items():
        require(key in components and key in build["selected"] and key in build["resolvedPackages"],
                f"{entry} 缺少所选包 {key}")
        component = components[key]
        selected = build["selected"][key]
        asset = component["assetPath"]
        digest = component["memberSha256"]
        name = key.split("/")[0]
        dll = name + ".dll"
        published = asset if rid else dll
        require((component["section"], component["rid"]) == (section, rid) and
                Path(asset).name == dll and component["archive"]["sha256"] == selected["archiveSha256"] and
                (asset.startswith("runtimes/unix/lib/") if rid else asset.startswith("lib/")),
                f"{entry} {key} 所选包归档或运行资产不符")
        if rid is None:
            require(selected["runtime"].get(asset) == digest, f"{entry} {key} 通用运行资产摘要不符")
        require(component["publishPath"] == published and build["publishedProviderFiles"].get(published) == digest,
                f"{entry} {key} 包成员与发布文件不符")
        expected[key] = {"name": name, "publishPath": published, "sha256": digest}
    require(components.keys() == expected.keys(), f"{entry} 含额外组件")
    return expected


def match_identity(observed, expected, label, fields=SQL_IDENTITY_FIELDS):
    for field in fields:
        require(field in expected and observed.get(field) == expected[field], f"{label}.{field} 与已对账身份不符")


def verify_processes(processes, builds, originals, sql, independent_sql):
    require(processes.keys() == PROCESSES.keys(), "实载进程缺项")
    require(originals.keys() == builds.keys(), "四入口补充材料缺项")
    providers = {entry: component_rows(entry, build, originals[entry]) for entry, build in builds.items()}
    source_baseline = ("sql.sourceBaseline.identity", sql["sourceBaseline"]["identity"])
    independent = {
        "source-migrator": source_baseline,
        "source-host": source_baseline,
        "target-migrator": ("sql.targetMigrator.identity", sql["targetMigrator"]["identity"]),
        "target-host": ("sql.retained.candidate.identity", sql["retained"]["candidate"]["identity"]),
        "before-restored-host": ("sql.retained.preProbe.identity", sql["retained"]["preProbe"]["identity"]),
        "after-restored-host": ("sql.retained.postRestore.identity", sql["retained"]["postRestore"]["identity"]),
    }
    for name, (entry, version, database) in PROCESSES.items():
        loaded = processes[name]
        events = loaded["sql"]
        commands = [row for row in events if "serverName" in row]
        identity = loaded["connectedDatabase"]
        tfm, role = entry.split("-", 1)
        aspnet_anchor = "Microsoft.AspNetCore.Hosting" if role == "Web.Host" else "Microsoft.AspNetCore.Identity"
        anchors = {"Microsoft.NETCore.App": "System.Private.CoreLib", "Microsoft.AspNetCore.App": aspnet_anchor}
        require((loaded["tfm"], loaded["role"], loaded["exitCode"]) == (tfm, role, 0) and
                loaded["entrySha256"] == builds[entry]["dllSha256"] and
                loaded["publishManifestSha256"] == builds[entry]["publishManifestSha256"] and
                loaded["shared"].keys() == anchors.keys() and
                all(row["version"] == version and row["loaded"]["name"] == anchors[key]
                    for key, row in loaded["shared"].items()), f"{name} 与入口发布或实载共享框架不符")
        provider = loaded.get("provider")
        provider_field = f"processes.{name}.provider"
        require(isinstance(provider, dict), f"{provider_field} 缺失或不是实载对象")
        for package, expected in providers[entry].items():
            require(package in provider, f"{provider_field} 缺少实载 {package}")
            require(provider[package] == expected, f"{name} 实载 {package} 与所选发布文件不符")
        require(provider.keys() == providers[entry].keys(), f"{name} 含额外实载项")
        sql_label, sql_identity = independent[name]
        match_identity(sql_identity, identity, f"{name} {sql_label}")
        if name == "target-host":
            match_identity(independent_sql["targetAfter"]["identity"], identity, "target-host 独立 SQL")
        expected_commands = 2 if role == "Web.Host" else 3
        require(len(commands) == loaded["connectionCount"] == expected_commands and identity["databaseId"] == database and
                len({row["commandId"] for row in commands}) == expected_commands and
                all(row["pid"] == loaded["pid"] for row in events), f"{name} 实际 SQL PID、库 ID 或命令数不符")
        for row in commands:
            match_identity(row, identity, f"{name} 实际 SQL", SQL_CONNECTION_FIELDS)
        if role == "Web.Host":
            completed = [(row["commandId"], row["step"], row["requestId"]) for row in events if row["kind"] == "completed"]
            require({row["step"] for row in commands} == {"count", "list"} and
                    all(row["kind"] == "connection" for row in commands) and
                    sorted(completed) == sorted((row["commandId"], row["step"], row["requestId"]) for row in commands),
                    f"{name} 缺少匹配成功的取数和计数命令")
        else:
            require(all(row["eventName"] == "Microsoft.EntityFrameworkCore.Database.Command.CommandExecuting" and
                        row["migrator"].startswith("Microsoft.EntityFrameworkCore.Migrations.Internal.Migrator.Migrate")
                        for row in commands), f"{name} 缺少实际迁移 SQL 命令")


def check_sql_snapshot(snapshot, state, history, label, fields=SQL_ROW_FIELDS):
    match_identity(snapshot["identity"], state["identity"], label)
    require(snapshot["historySha256"] == history and
            snapshot["rowsSha256"] == canonical_sha({field: state[field] for field in fields}),
            f"{label} 迁移历史或业务写入与独立 SQL 不符")


def verify_database(receipt, independent):
    sql = receipt["sql"]
    baseline = sql["sourceBaseline"]
    migrator = sql["targetMigrator"]
    history = canonical_sha(baseline["migrations"])
    require(len(baseline["migrations"]) == 29 and migrator["history"] == baseline["migrations"] and
            migrator["beforeMigrationHistorySha256"] == history == migrator["afterMigrationHistorySha256"] and
            migrator["beforeSnapshotSha256"] == migrator["afterSnapshotSha256"] and
            sql["catalogBefore"] == sql["catalogAfter"], "同库迁移、目录或业务快照不符")
    require(all(row["productVersion"] == "9.0.18" for row in baseline["migrations"]), "现有 EF 历史版本不符")
    retained = sql["retained"]
    candidate, control, before, after = [retained[key] for key in ("candidate", "preControl", "preProbe", "postRestore")]
    match_identity(migrator["identity"], baseline["identity"], "sql.targetMigrator.identity")
    match_identity(candidate["identity"], baseline["identity"], "sql.retained.candidate.identity")
    identities = [state["identity"] for state in (candidate, control, before, after)]
    for field in ("database", "databaseId", "databaseGuid"):
        require(len({identity[field] for identity in identities}) == 4, f"候选及三份恢复库须各自具备独立 {field}")
    require([identity["databaseId"] for identity in identities] == [6, 7, 9, 8] and
            all((identity["serverName"], identity["familyGuid"]) ==
                (baseline["identity"]["serverName"], baseline["identity"]["familyGuid"]) for identity in identities),
            "候选及恢复库的实例、家族或库 ID 不符")
    for key, state in retained.items():
        check_sql_snapshot(independent["retained"][key], state, history, f"sql.retained.{key}.identity")
    check_sql_snapshot(independent["preControlOriginal"], control, history, "升级前控制库独立 SQL", ("matches", "loginRows"))
    check_sql_snapshot(independent["targetBefore"], before | {"identity": candidate["identity"]}, history, "目标 Host 前独立 SQL")
    check_sql_snapshot(independent["targetAfter"], candidate, history, "目标 Host 后独立 SQL")
    target = sql["targetWrites"]
    require(before["matches"] == after["matches"] == baseline["matches"] and
            before["targetUsers"] == [] and after["targetUsers"] == [target["targetUser"]] and
            before["loginRows"] + [target["targetLogin"]] == after["loginRows"] and
            before["auditRows"] + target["auditWrites"] == after["auditRows"], "介质恢复写入边界不符")
    require(all(control[field] == before[field] and candidate[field] == after[field] for field in SQL_ROW_FIELDS),
            "控制库或候选库与各自恢复介质读数不符")
    for label, media_key in (("candidate", "deployment-baseline"), ("preControl", "before-upgrade"),
                             ("preProbe", "before-upgrade"), ("postRestore", "after-upgrade")):
        identity = retained[label]["identity"]
        restored = receipt["restores"][identity["database"]]
        media = receipt["backups"][media_key]
        require(media["copyOnly"] and media["checksums"] and media["verifyOnly"] and
                restored["backupSetId"] == media["backupSetId"] and restored["sha256"] == media["sha256"] and
                (label == "candidate" or media["database"] == candidate["identity"]["database"]),
                f"{label} 恢复回执和介质身份不符")
        match_identity(restored["identity"], identity, f"{label} 恢复回执")
    for phase, saved in (("before", before), ("after", after)):
        writes = sql["verificationWrites"][phase]
        require(writes["verificationLogin"] != target["targetLogin"],
                f"{phase} 的复验登录与候选目标登录归属混淆")
        require(writes["verificationTableDeltas"] ==
                {"dbo.AbpAuditLogs": len(writes["verificationAudit"]), "dbo.AbpUserLoginAttempts": 1},
                f"{phase} 复验新增写入计数不符")
        written = saved | {"loginRows": saved["loginRows"] + [writes["verificationLogin"]],
                           "auditRows": saved["auditRows"] + writes["verificationAudit"]}
        check_sql_snapshot(independent["afterRecoveryHost"][phase], written, history, f"{phase} 复验后独立 SQL")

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


def verify_receipt(receipt, supplement):
    require(receipt["schemaVersion"] == supplement["schemaVersion"] == 1, "回执版本不符")
    verify_builds(receipt["builds"])
    verify_processes(receipt["processes"], receipt["builds"], supplement["builds"], receipt["sql"], supplement["sql"])
    verify_database(receipt, supplement["sql"])


def verify_checksums():
    lines = (HERE / "SHA256SUMS").read_text().splitlines()
    entries = {name: digest for digest, name in (line.split(maxsplit=1) for line in lines)}
    for name in (RECEIPT.name, SUPPLEMENT.name, PATCH.name, Path(__file__).name):
        require(sha(HERE / name) == entries.get(name), f"{name} SHA-256 摘要不符")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample-source", type=Path)
    args = parser.parse_args()
    try:
        verify_checksums()
        receipt = read(RECEIPT)
        require(sha(PATCH) == receipt["input"]["inputPatchSha256"], "构建补丁与回执摘要不符")
        verify_receipt(receipt, read(SUPPLEMENT))
        if args.sample_source:
            verify_source(args.sample_source.resolve(), receipt["input"])
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print("脱敏回执通过，四入口、六进程各三项实载、29 条历史、两代 HTTP/SQL 和恢复写入已对账")


if __name__ == "__main__":
    main()
