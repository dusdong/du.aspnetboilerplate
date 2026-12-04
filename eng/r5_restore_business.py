"""从已核对的不同 ID 批次原件推导任务事实，再比对归档报告。"""
import json


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def task_values(rows, keys):
    return sorted(tuple(row[key] for key in keys) for row in rows)


def derive(sql):
    def read(name):
        return json.loads((sql / (name + ".json")).read_bytes())

    env, media, backup = read("environment"), read("media"), read("backup")
    run = env["run"]
    db = "STS_" + run
    target = db + "_restore"
    src_identity, = backup["database"]
    dest_identity, = read("before")["database"]
    operator, = backup["operator"]
    owner = operator["Id"]
    backup_set = media["backupSet"]
    require(run == "restorebfaba65d7d79" and db == env["database"] == src_identity["name"] == backup_set["database_name"]
            and backup_set["is_copy_only"] and backup_set["has_backup_checksums"] and media["verifyOnly"].endswith("is valid."),
            "运行、升级库与备份集不对应")
    require(dest_identity["name"] == target and dest_identity["guid"] != src_identity["guid"]
            and dest_identity["family"] == src_identity["family"], "恢复库身份与备份不符")
    old, new = run + "-old", run + "-new"

    def tasks(name, identity, markers):
        snapshot = read(name)
        rows = snapshot["tasks"]
        require(snapshot["database"] == [identity] and snapshot["operator"] == [operator], name + " 库或账号不符")
        require(sorted(r["Description"] for r in rows) == sorted(markers)
                and all(r["AssignedUserId"] == owner for r in rows), name + " 任务标记、行数或指派人不符")
        return {r["Description"]: r for r in rows}

    seed = tasks("backup", src_identity, [old])[old]
    source = tasks("source", src_identity, [old, new])
    require((seed["Id"], seed["State"], source[old]["State"], source[new]["State"]) == (1, 1, 2, 1),
            "备份或升级任务状态不符")
    before = tasks("before", dest_identity, [old])
    middle = tasks("target-resumed", dest_identity, [old])
    final = tasks("after", dest_identity, [old, new])
    require(before[old] == seed and tasks("update-committed", dest_identity, [old]) == middle
            and middle[old] == final[old] and middle[old]["State"] == 2, "更新中断点或接续任务行不符")
    require(all(source == tasks(n, src_identity, [old, new]) for n in ("source-resumed", "source-final")),
            "升级侧停写任务已改变")
    gap = read("id-gap")
    require(gap["database"] == dest_identity and gap["sourceNewId"] == source[new]["Id"]
            and gap["before"] == dict(currentId=1, taskCount=1, tasks=[seed])
            and gap["after"] == dict(currentId=3, taskCount=1, tasks=[seed]) and gap["requestedSeed"] == 3,
            "自增准备前后计数、任务行或目标库不符")
    pairs = [dict(marker=m, sourceId=source[m]["Id"], restoredId=final[m]["Id"]) for m in (old, new)]
    for pair, expected in zip(pairs, [(1, 1), (2, 4)]):
        require((pair["sourceId"], pair["restoredId"]) == expected, f"{pair['marker']} SQL 实得 ID 不符 {pair}")
    pending = [sum(m not in rows or rows[m]["State"] != source[m]["State"] for m in (old, new))
               for rows in (before, middle, final)]
    require(pending == [2, 1, 0], f"SQL 重算待办不符 {pending}")

    http = [h for h in read("http") if h["database"] == target]
    hosts = [p for p in env["processes"] if p["database"] == target and p["entry"] == "Web.Host"]
    require(len(hosts) == 2 and hosts[0]["hostPid"] != hosts[1]["hostPid"]
            and all(p["exit"] == 0 and p["mode"] == "original" for p in hosts), "恢复侧两段 Host 身份不符")
    task = "/api/services/app/Task/"
    auth, session = "/api/TokenAuth/Authenticate", "/api/services/app/Session/GetCurrentLoginInformations"
    get = task + "GetTasks?State=0"
    require(http and http[-1]["path"] == get and http[-1]["method"] == "GET", "缺少创建后最终新会话 GetTasks 回执")
    traces = [
        [("POST", auth), ("GET", session), ("GET", get), ("PUT", task + "UpdateTask")],
        [("POST", auth), ("GET", session), ("POST", task + "CreateTask"), ("POST", auth), ("GET", session), ("GET", get)],
    ]
    require(len(http) == sum(map(len, traces)), "恢复侧 HTTP 次数不符")
    offset = 0
    for host, trace in zip(hosts, traces):
        rows = http[offset:offset + len(trace)]
        offset += len(trace)
        require([(r["method"], r["path"]) for r in rows] == trace and all(r["mode"] == "original" and r["status"] == 200
                and r["hostPid"] == host["hostPid"] for r in rows), "恢复侧 HTTP、创建后新登录或 Host 次序不符")
        for row in rows:
            if row["path"] in (session, auth):
                require(row["userId"] == owner, "新会话账号不符")
            if row["path"] == session:
                require((row["userName"], row["tenantId"]) == (operator["UserName"], operator["TenantId"]), "会话身份不符")
    writes = [r for r in http if r["path"].startswith(task) and r["method"] != "GET"]
    require([r["request"] for r in writes] == [{"id": seed["Id"], "state": 2}, {"description": new, "assignedUserId": owner}],
            "任务写入参数不符")
    actual = task_values(http[-1]["result"]["tasks"], ["description", "id", "state", "assignedUserId"])
    require(actual == task_values(final.values(), ["Description", "Id", "State", "AssignedUserId"]), "最终 GetTasks 与 SQL 不符")

    mapping = dict(backupId=seed["Id"], pairs=pairs)
    report = json.loads((sql.parent / "business.json").read_bytes())
    for recorded in (read("task-ids"), report["taskIds"]):
        require(recorded == mapping, f"{new} ID 映射不符，SQL {mapping}，归档 {recorded}")
    handoff = read("handoff")
    compact = [{k:r[k] for k in ("hostPid", "method", "path", "status")} for r in writes]
    require(handoff == dict(database=target, operatorId=owner, writes=writes, pending=pending)
            and report["restoreWrites"] == compact and report["pending"] == pending and report["operatorId"] == owner
            and report["sourceFrozen"] is True and report["freshGetTasksMatchesSQL"] is True
            and report["run"] == run and report["backupSet"] == backup_set["backup_set_uuid"], "原件推导与业务汇总不符")
    return dict(run=run, backupSet=report["backupSet"], pairs=pairs, identityBefore=1, identityAfter=3,
                pending=pending, restoreWrites=compact, freshGetTasksMatchesSQL=True, sourceFrozen=True)
