"""SimpleTaskSystem 本地候选实测，原发布副本与回切副本逐文件比对。"""

import json
import shlex
import shutil
import sys

from build import servicing_builds
from replay import ROOT, Upgrade, SDK, RUNTIME, r5, require, same_state, read, write


sys.path.insert(0, str(ROOT / "aspnetboilerplate-samples"))
from samples_validation.servicing import build
from samples_validation.servicing_sql import instance


class Local(Upgrade):
    def host_role(self, publish, providers, *, actions, old):
        return super().host_role(publish, providers, actions=actions, old=old, local=True)

    def run(self, name, command, **kwargs):
        if name == "observer-build":
            command = [*command, "-m:1", "-p:UseSharedCompilation=false"]
        return super().run(name, command, **kwargs)

    def capture(self, label, args, *, data=None, input_label=None):
        result = self.run(label, args, data=data, private_input=input_label == "<private>")
        return result.returncode, result.stdout

    def snapshot(self, label):
        result = super().snapshot(label)
        sql = self.sql(label + "-tasks", self.database, r5.SQL_IDENTITY + """
SELECT Id,Description,State,AssignedUserId,CONVERT(varchar(33),CreationTime,126) FROM dbo.AppTasks ORDER BY Id;
""")
        db, *tasks = r5.sql_rows(sql.stdout)
        require(r5.same_database(r5.identity(db), self.initial), "任务快照不在预期库")
        result["tasks"] = tasks
        write(self.evidence / (label + "-snapshot.json"), result)
        return result

    def user_operation(self, folder, label, action, key, marker, token):
        outcome = super().user_operation(folder, label, action, key, marker, token)
        prefix = "/api/services/app/Task/"
        if action == "create":
            code, raw = self.request("POST", prefix + "CreateTask", label=label + "-task", token=token,
                                     body={"description": key, "assignedUserId": 2})
            require(code == 200 and json.loads(raw)["result"] is None, f"{key} 创建任务失败 {code}")
        code, raw = self.request("GET", prefix + "GetTasks?State=0", label=label + "-tasks",
                                 token=None if action == "anonymous" else token)
        (folder / (label + "-tasks.body")).write_bytes(raw)
        if action == "anonymous":
            require(code == 401 and (not raw or json.loads(raw).get("result") is None), "匿名任务未拒绝")
            return outcome | {"taskStatus": code}
        require(code == 200, f"{key} 查询任务失败 {code}")
        task, = [row for row in json.loads(raw)["result"]["tasks"] if row["description"] == key]
        sql = self.sql(label + "-task", self.database, r5.SQL_IDENTITY + f"""
SELECT Id,Description,State,AssignedUserId FROM dbo.AppTasks WHERE Description=N'{key}';
""")
        db, row = r5.sql_rows(sql.stdout)
        require(r5.same_database(r5.identity(db), self.initial) and row == [str(task["id"]), key, "1", "2"]
                and task["state"] == 1 and task["assignedUserId"] == 2, "任务与独立 SQL 不符")
        return outcome | {"taskStatus": code, "taskId": task["id"]}


def copy_entry(build, path):
    source, providers = build
    shutil.copytree(source, path)
    require(r5.published_files(path) == read(source.parent / "published.json"), "发布副本与封存输入不同")
    return path, providers


def baseline_host(replay, builds):
    # --fx-version 只锁第一个框架。通过额外启动配置同时锁定两个共享框架，不改封存文件。
    launcher = replay.work / "baseline-dotnet"
    commands = ["#!/bin/sh", 'case "$4" in']
    for role, (publish, _) in builds["old"].items():
        name = f"SimpleTaskSystem.{role}"
        target = replay.work / (name + ".runtimeconfig.json")
        config = read(publish / target.name)
        frameworks = config["runtimeOptions"]["frameworks"]
        require({row["name"] for row in frameworks} == {"Microsoft.NETCore.App", "Microsoft.AspNetCore.App"},
                "旧入口共享框架不符")
        for row in frameworks:
            row.update(version=r5.RUNTIME, rollForward="Disable")
        write(target, config)
        commands.append(f"  {name}.dll) config={shlex.quote(str(target))} ;;")
    commands.extend(["  *) exit 2 ;;", "esac", "shift 3",
                     f'exec {shlex.quote(replay.dotnet)} exec --runtimeconfig "$config" "$@"'])
    launcher.write_text("\n".join(commands) + "\n")
    launcher.chmod(0o700)
    return str(launcher)


def exercise(replay, builds, fresh):
    stage = replay.evidence
    replay.env.update(DOTNET_PROCESSOR_COUNT="2", DOTNET_CLI_HOME=str(replay.work / "cli"),
                      DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", DOTNET_CLI_USE_MSBUILD_SERVER="0")
    if not fresh:
        replay.baseline_dotnet = baseline_host(replay, builds)
    replay.build_observer(sdk=SDK, dotnet=replay.dotnet)
    with instance(replay.capture, r5.IMAGE, replay.name, r5.LABEL, replay.run_id, replay.password) as replay.cid:
        try:
            listen = replay.run("port", ["docker", "port", replay.cid, "1433/tcp"]).stdout.strip()
            require(listen.startswith("127.0.0.1:") and listen[10:].isdigit(), "SQL 端口未限定环回")
            replay.sql_port = int(listen[10:])
            r5.wait_until(lambda: replay.sql("sql-ready", "master", "SELECT 1;", check=False).returncode == 0,
                          "SQL Server")
            replay.create_database()
            candidate, old = builds["candidate"], builds["old"]
            current = candidate if fresh else old
            replay.migrate_role(*copy_entry(current["Migrator"], replay.work / "start-migrator"),
                                old=False, runtime=RUNTIME if fresh else r5.RUNTIME)
            replay.host_role(*copy_entry(current["Web.Host"], replay.work / "start-host"),
                             actions=[("create", 0), ("anonymous", 0), ("read", 0)], old=not fresh)
            before = replay.snapshot("installed" if fresh else "pre-upgrade")
            require({r["productVersion"] for r in before["migrations"]} == {"10.0.16" if fresh else "10.0.15"}
                    and [row[1] for row in before["tasks"]] == replay.keys[:1], "初始历史或 K1 错误")
            if fresh:
                write(stage / "result.json", before)
                return
            replay.recovery_probe(*copy_entry(old["Web.Host"], replay.work / "recovery-host"))
            restored = read(replay.directory / "restored/recovered-snapshot.json")
            require(restored["tasks"] == before["tasks"], "备份库任务不符")
            replay.reset_evidence(replay.directory / "upgrade")
            fields = ("migrations", "catalogSha256", "business", "tasks")
            require(same_state(before, replay.snapshot("before-migration"), fields), "还原验证改变了源库")
            replay.migrate_role(*copy_entry(candidate["Migrator"], replay.work / "candidate-migrator"), old=False)
            require(same_state(before, replay.snapshot("after-migration"), fields), "迁移改变了已有历史、结构或 K1")
            replay.host_role(*copy_entry(candidate["Web.Host"], replay.work / "candidate-host"),
                             actions=[("anonymous", 0), ("read", 0), ("create", 1), ("read", 1)], old=False)
            after = replay.snapshot("after-write")
            require(same_state(before, after, fields[:2]) and after["tasks"][:1] == before["tasks"]
                    and [row[1] for row in after["tasks"]] == replay.keys and after["business"][:1] == before["business"]
                    and len(after["business"]) == 2, "候选写入后结构、历史或双键不符")
            replay.reset_evidence(replay.directory / "rollback")
            replay.host_role(*copy_entry(old["Web.Host"], replay.work / "rollback-host"),
                             actions=[("read", 0), ("read", 1)], old=True)
            rollback = replay.snapshot("after-rollback")
            require(same_state(after, rollback, fields), "同库回切丢失任务或结构变化")
            write(replay.directory / "result.json", {"before": before, "after": after, "rollback": rollback})
        finally:
            replay.stop_host()


def run_local(args):
    directory = args.run.resolve()
    directory.mkdir(mode=0o700)
    dotnet = str(args.dotnet.resolve())
    builds = servicing_builds(directory / "build", args.servicing.resolve(), args.servicing_sha256, dotnet, build)
    for fresh, stage in ((True, "install"), (False, "baseline")):
        folder = directory / ("fresh" if fresh else "transition")
        folder.mkdir()
        exercise(Local(folder, stage, dotnet), builds, fresh)
    from verify_preview_handoff import check_servicing_runs
    check_servicing_runs(directory)
    return 0
