"""离线核验 SimpleTaskSystem 的单侧脱敏原件和同次构建输入。"""

import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

from r5_angular_anonymous_bootstrap import PACKAGES
from r5_angular_auth_refresh_evidence import PUBLIC_ARCHIVES
from r5_conf01_test_browser import VERSION, browser_identity
from verify import VerificationError, require, sha256

FORMAT = "simple-task-system-auth-refresh-v1"
PUBLIC_LOCK = "12ecdbe838bfd7b3fe715cadae48cee3cf1231a87229f4615f3e6f00db70078b"
PAIR_LOCK = "c973ec25e9ad068694a802741671e29a726559028e8c0bbe7c6fe93c21886619"
PAIR_MANIFEST = "2c45e65ee13a93d9642b315c9f71703c693bcc96b5639b06d1e7cf3304419619"
VERSIONS = {"abp-ng2-module": "12.1.0", "abp-web-resources": "6.1.0"}
PAIR_ARCHIVES = {name: PACKAGES[name][3] for name in VERSIONS}
LOCKS = {"public": PUBLIC_LOCK, "pair": PAIR_LOCK}
ARCHIVES = {"public": PUBLIC_ARCHIVES, "pair": PAIR_ARCHIVES}
UNOBSERVED = ("shared-false", "shared-error", "same-instance-cross-round-recovery")
CLEANUP = {"hostStopped", "browserContextClosed", "browserStopped", "staticThreadStopped",
           "sqlRemoved", "portsReleased", "tempRemoved"}
REQUIRED_STEPS = {
    "node-version", "yarn-version", "yarn-frozen", "yarn-production", "dotnet-sdk", "dotnet-runtimes",
    "dotnet-build", "sql-run", "sql-port", "sql-image-id", "sample-migrator", "sql-seed", "certificate",
    "certificate-export", "sql-final", "sql-remove", "sql-remaining",
}
TASKS = "/api/services/app/Task/GetTasks"
REFRESH = "/api/TokenAuth/Session/Refresh"
READINGS = {"loginStatus": 200, "queryStatus": 200, "sameAccount": True, "expectedTask": True,
            "pageTask": True, "completedTaskHidden": True}
EXPECTED_EVENTS = (
    ("filter-change",),
    ("query-subscribe",),
    ("request", "r1", "GET", TASKS, "old", True),
    ("response", "r1", 401),
    ("refresh-call",),
    ("request", "r2", "POST", REFRESH, "none", False),
    ("response", "r2", 200),
    ("refresh-true",),
    ("request", "r3", "GET", TASKS, "different", True),
    ("response", "r3", 200),
    ("query-next",),
    ("query-complete",),
    ("observation-end",),
)
COUNTS = {"taskRequests": 2, "refreshRequests": 1, "refreshCalls": 1, "next": 1, "complete": 1, "error": 0}


def sample_untracked_source(name):
    path = PurePosixPath(name)
    if not name or path.as_posix() != name or any(part.startswith(".") for part in path.parts):
        return False
    return (
        (path.parts[:3] == ("SimpleTaskSystem", "angular", "src")
         and path.suffix in {".ts", ".html", ".css", ".scss", ".sass", ".less"}
         and not path.name.endswith(".spec.ts"))
        or (path.suffix == ".cs" and (path.parts[:3] == ("SimpleTaskSystem", "aspnet-core", "src")
            or path.parts[:4] == ("SimpleTaskSystem", "aspnet-core", "test", "SimpleTaskSystem.Tests")))
    )


def untracked_source_inputs(candidate):
    return {
        "main": {path: digest for path, digest in candidate["collectorSources"].items()
                 if path in candidate["main"]["untracked"]},
        "samples": {path: digest for path, digest in candidate["usedSources"].items()
                    if path in candidate["samples"]["untracked"] and sample_untracked_source(path)},
    }


def file_hashes(folder, *, omit_nested_dependencies=False):
    require(folder.is_dir() and not folder.is_symlink(), "manifest-directory")
    result = {}
    for file in sorted(folder.rglob("*")):
        relative = file.relative_to(folder)
        if omit_nested_dependencies and relative.parts[0] == "node_modules":
            continue
        require(not file.is_symlink(), "manifest-file-symlink")
        if file.is_file():
            result[relative.as_posix()] = sha256(file)
    return result


def archive_files(path):
    files = {}
    with tarfile.open(path, "r:gz") as archive:
        for item in archive:
            member = PurePosixPath(item.name)
            require(member.parts[:1] == ("package",) and ".." not in member.parts
                    and (item.isfile() or item.isdir()), "package-archive-member")
            if item.isfile():
                name = PurePosixPath(*member.parts[1:]).as_posix()
                require(name != "." and name not in files, "package-archive-duplicate")
                files[name] = hashlib.sha256(archive.extractfile(item).read()).hexdigest()
    return files


def package_location(name, version):
    return f"file:../archives/{name}-{version}.tgz"


def package_integrity(lock, side, name, version, data):
    sha1 = hashlib.sha1(data).hexdigest()
    sri = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if side == "pair":
        location = package_location(name, version)
        entry = f'"{name}@{location}":\n  version "{version}"\n  resolved "{location}#{sha1}"'
    else:
        resolution = f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz#{sha1}"
        entry = f'{name}@{version}:\n  version "{version}"\n  resolved "{resolution}"\n  integrity {sri}'
    require(re.search(rf"(?m)^{re.escape(entry)}$", lock) is not None,
            f"包归档与冻结锁定位不符：{name}")
    return sri


def compare_pair_inputs(public_lock, pair_lock, public_manifest, pair_manifest):
    def other_entries(lock):
        packages = tuple(f"{name}@" for name in VERSIONS)
        return [block for block in lock.strip().split("\n\n")
                if not block.startswith("#") and not block.lstrip('"').startswith(packages)]

    other = other_entries(public_lock)
    require(other == other_entries(pair_lock), "封存侧与公开侧的其他锁记录不符")
    expected = json.loads(public_manifest)
    require(all(expected["dependencies"].get(name) == version for name, version in VERSIONS.items()),
            "样例公开包声明不符")
    for name, version in VERSIONS.items():
        expected["dependencies"][name] = package_location(name, version)
    require(json.loads(pair_manifest) == expected, "封存侧 manifest 与公开样例不符")
    return len(other)


def hex_string(value, length=64):
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is not None


def attachment(inputs, name, expected):
    path = inputs / name
    try:
        data = path.read_bytes()
    except OSError:
        raise VerificationError(f"关联输入缺失：{name}") from None
    require(hex_string(expected), f"关联输入摘要缺失或无效：{name}")
    require(hashlib.sha256(data).hexdigest() == expected, f"关联输入摘要失配：{name}")
    return data


def read_manifest(inputs, name, original, field):
    data = json.loads(attachment(inputs, name, original.get(field)))
    require(data.get("runId") == original["runId"], f"关联输入运行编号不符：{name}")
    return data


def verify_candidates(inputs, original):
    candidate = read_manifest(inputs, "candidate.json", original, "candidateSha256")
    patches = {}
    for name in ("main", "samples"):
        repository = candidate.get(name, {})
        require(hex_string(repository.get("head"), 40) and repository.get("branch")
                and isinstance(repository.get("files"), dict)
                and all(isinstance(path, str) and (digest is None or hex_string(digest))
                        for path, digest in repository["files"].items()), f"候选清单缺失：{name}")
        patches[name] = attachment(inputs, f"{name}.patch", repository.get("patchSha256"))
        untracked = repository.get("untracked")
        require(isinstance(untracked, list) and all(path in repository["files"]
                and hex_string(repository["files"][path]) for path in untracked)
                and len(set(untracked)) == len(untracked), f"未跟踪候选清单缺失或无效：{name}")
    require(candidate.get("gitlink") == candidate.get("indexGitlink") == candidate["samples"]["head"],
            "Samples HEAD 与主仓 gitlink 不符")
    sources = candidate.get("usedSources", {})
    collectors = candidate.get("collectorSources", {})
    require(set(collectors) == {"eng/r5_sample_auth_refresh_browser.py", "eng/r5_sample_auth_refresh_capture.py",
                               "eng/r5_sample_auth_refresh_evidence.py"}
            and all(hex_string(digest) and candidate["main"]["files"].get(path, digest) == digest
                    for path, digest in collectors.items()), "实际采集源码清单缺失")
    require(sources.get("SimpleTaskSystem/angular/yarn.lock") == PUBLIC_LOCK
            and all(hex_string(digest) for digest in sources.values())
            and any(path.startswith("SimpleTaskSystem/aspnet-core/src/") for path in sources)
            and any(path.startswith("SimpleTaskSystem/angular/src/") for path in sources),
            "实际构建源码清单缺失")
    for path, digest in candidate["samples"]["files"].items():
        if path.startswith(("SimpleTaskSystem/angular/", "SimpleTaskSystem/aspnet-core/")):
            if path not in candidate["samples"]["untracked"] or sample_untracked_source(path):
                require(sources.get(path) == digest, "实际构建源码与 Samples 候选不符")
    for repo, executed in (("main", collectors), ("samples", sources)):
        repository = candidate[repo]
        for path in (executed.keys() & repository["files"].keys()) - set(repository["untracked"]):
            header = f"diff --git a/{path} b/{path}\n".encode()
            require(patches[repo].startswith(header) or b"\n" + header in patches[repo],
                    f"实际源码缺少可复核差异或未跟踪副本：{repo}/{path}")
    for repo, paths in untracked_source_inputs(candidate).items():
        for path, digest in paths.items():
            name = f"untracked-sources/{repo}/{path}"
            source = inputs / name
            require(source.resolve().is_relative_to(inputs.resolve()), "未跟踪源码路径越界")
            attachment(inputs, name, digest)
    require(original.get("inputsUnchanged") is True, "运行前后候选一致性缺证")
    return sources


def verify_install(inputs, original, sources):
    side = original["side"]
    lock_sha = LOCKS[side]
    install = read_manifest(inputs, "install.json", original, "installSha256")
    lock = attachment(inputs, "yarn.lock", lock_sha).decode()
    manifest_sha = sources.get("SimpleTaskSystem/angular/package.json")
    if side == "pair":
        public_lock = attachment(inputs, "public-yarn.lock", PUBLIC_LOCK).decode()
        public_manifest = attachment(inputs, "public-package.json", manifest_sha)
        pair_manifest = attachment(inputs, "package.json", PAIR_MANIFEST)
        require(install.get("pair") == {
            "publicLockSha256": PUBLIC_LOCK, "publicPackageJsonSha256": manifest_sha,
            "unchangedLockEntries": compare_pair_inputs(public_lock, lock, public_manifest, pair_manifest),
            "afterInstallLockSha256": lock_sha, "afterProductionLockSha256": lock_sha,
        }, "封存侧冻结锁或公开对照证据不符")
        manifest_sha = PAIR_MANIFEST
    require(install.get("lockSha256") == lock_sha and install.get("clean") is True
            and install.get("packageJsonSha256") == manifest_sha, "样例冻结安装身份不符")
    require(install.get("angular") == dict.fromkeys(
        ("@angular/core", "@angular/cli", "@angular-devkit/build-angular"), "19.2.1"),
        "Angular 实装版本缺失或不符")
    require(set(install.get("packages", {})) == set(VERSIONS), "包归档及实装证据缺失")
    for name, version in VERSIONS.items():
        package = install["packages"][name]
        filename = f"{name}-{version}.tgz"
        expected = ARCHIVES[side][name]
        data = attachment(inputs, filename, expected)
        sri = package_integrity(lock, side, name, version, data)
        require(package == {"version": version, "sha256": expected, "integrity": sri,
                            "files": archive_files(inputs / filename)}, f"包归档与实装不符：{name}")


def verify_production(inputs, original):
    build = read_manifest(inputs, "production.json", original, "buildSha256")
    require(build.get("configuration") == "production" and build.get("installSha256") == original["installSha256"],
            "production 构建与本轮实装不符")
    scripts = build.get("scripts", {})
    files = build.get("files", {})
    require(len(scripts) == 2 and all(re.fullmatch(r"(main|scripts)\.[a-z0-9]+\.js", name)
            for name in scripts) and {name.split(".")[0] for name in scripts} == {"main", "scripts"}
            and all(files.get(name) == digest for name, digest in scripts.items()), "production 脚本清单缺失")
    for name, digest in scripts.items():
        attachment(inputs, name, digest)
    ports = original.get("ports", {})
    cfg = build.get("servedConfig", {})
    require(hex_string(cfg.get("sha256")) and cfg.get("overrides") == {
        "identitySessionRefreshEnabled": True, "appBaseUrl": f"https://localhost:{ports.get('static')}",
        "remoteServiceBaseUrl": f"https://localhost:{ports.get('host')}",
    }, "实收站点运行配置缺失或不符")
    received = original.get("observation", {}).get("receivedScripts")
    require(received is not None, "缺少浏览器实收脚本")
    require(received == {name: {"status": 200, "sha256": digest} for name, digest in scripts.items()},
            "实收脚本与该轮构建不一致")


def verify_runtime(inputs, original):
    tools = original.get("tools", {})
    host = original.get("host", {})
    sql = original.get("sql", {})
    browser = original.get("browser", {})
    steps = original.get("steps", [])
    ports = original.get("ports", {})
    require(len(steps) == len(REQUIRED_STEPS) and {item.get("name") for item in steps} == REQUIRED_STEPS
            and all(item.get("exitCode") == 0 and item.get("argv") and item.get("cwd")
                    for item in steps), "运行步骤缺失或未成功")
    require(tools.get("node") == "22.22.0" and tools.get("yarn") == "1.22.22"
            and tools.get("dotnetRuntime") == "8.0.22"
            and all(hex_string(tools.get(key)) for key in ("nodeSha256", "yarnEntrySha256")),
            "运行工具身份缺失或不符")
    require(all(browser.get(key) == value for key, value in browser_identity().items())
            and browser.get("version") == VERSION and type(browser.get("pid")) is int and browser["pid"] > 0,
            "Chrome 进程或输入身份缺失或不符")
    require(hex_string(host.get("assemblySha256")) and host.get("readyStatus") == 200
            and host.get("runtimeHomeIsolated") is True
            and type(host.get("pid")) is int and host["pid"] > 0 and host.get("accessLifetimeSeconds", 0) > 0,
            "实际 Web.Host 身份缺失")
    attachment(inputs, "SimpleTaskSystem.Web.Host.dll", host.get("assemblySha256"))
    require(re.fullmatch(r"mcr\.microsoft\.com/mssql/server@sha256:[0-9a-f]{64}", sql.get("image", ""))
            and re.fullmatch(r"sha256:[0-9a-f]{64}", sql.get("imageId", ""))
            and sql.get("container") == f"du-sts-{original['runId']}" and sql.get("database") == "SimpleTaskSystemEvidence"
            and sql.get("seededOwnTasks") == 2 and sql.get("sameTasksAfterRead") is True,
            "隔离 SQL Server 或只读任务佐证缺失")
    require(set(ports) == {"static", "host", "sql"} and len(set(ports.values())) == 3
            and all(type(port) is int and 0 < port <= 65535 for port in ports.values())
            and ports["sql"] == sql.get("port"), "运行端口关联缺失")
    require(original.get("cleanup") == dict.fromkeys(CLEANUP, True), "资源终态缺失或未释放")


def observation_rows(events):
    rows = []
    for event in events:
        kind = event.get("kind")
        if kind == "request":
            keys = ("kind", "request", "method", "path", "authorization", "allTasksFilter")
        elif kind == "response":
            keys = ("kind", "request", "status")
        else:
            keys = ("kind",)
        require(set(event) == set(keys), "请求或订阅记录含未知字段")
        rows.append(tuple(event[key] for key in keys))
    return tuple(rows)


def verify_error_cause(observation, events):
    missing = "自然报错已观察，缺少请求与续期因果证据"
    require(events[:6] == EXPECTED_EVENTS[:6] and len(events) >= 10, missing)
    refresh, outcome = events[6:8]
    require(len(refresh) == 3 and refresh[:2] == ("response", "r2")
            and type(refresh[2]) is int and 100 <= refresh[2] <= 599, missing)
    require(outcome in (("refresh-true",), ("refresh-false",)), missing)
    expected_counts = COUNTS | {"next": 0, "complete": 0, "error": 1}
    remaining = events[8:]
    if outcome == ("refresh-false",):
        expected_counts["taskRequests"] = 1
    else:
        require(refresh[2] == 200 and remaining and remaining[0] == EXPECTED_EVENTS[8]
                and len(remaining) >= 4, missing)
        status = observation.get("retry", {}).get("status")
        require(type(status) is int and 100 <= status <= 599
                and remaining[1] == ("response", "r3", status)
                and observation["retry"].get("refreshedBearer") is True
                and observation.get("refresh") == {"sameAccount": True, "newBearer": True}, missing)
        remaining = remaining[2:]
    require(remaining == (("query-error",), ("observation-end",))
            and observation.get("otherTaskRequests") == 0 and observation.get("counts") == expected_counts, missing)


def verify_observation(original, result):
    observation = original.get("observation", {})
    terminal = observation.get("terminal")
    require(terminal in ("complete", "error", "pending"), "缺少调用方终态")
    result["callerTerminal"] = terminal
    events = observation_rows(observation.get("events", []))
    require(events and events[-1] == ("observation-end",) and ("query-subscribe",) in events,
            "缺少原订阅或观察截止记录")
    require(terminal == "pending" or (f"query-{terminal}",) in events, "缺少调用方终态")
    require(observation.get("expiredBeforeQuery") is True and observation.get("filterApplied") is True
            and type(observation.get("observationMilliseconds")) is int, "缺少自然到期或筛选动作证据")
    require(observation.get("initial") == READINGS, "缺少同账号登录及首次页面任务证据")
    result["retryHttpStatus"] = observation.get("retry", {}).get("status")
    result["pageShowsExpectedTasks"] = observation.get("pageTask")
    require(terminal != "pending", "观察截止时调用方仍待决")
    if terminal == "error":
        verify_error_cause(observation, events)
        return "原查询订阅自然报错"
    require(events == EXPECTED_EVENTS and observation.get("counts") == COUNTS
            and observation.get("otherTaskRequests") == 0, "请求关联、续期结果或实际次数不符")
    require(observation.get("refresh") == {"sameAccount": True, "newBearer": True}, "缺少同账号更新凭据证据")
    require(observation.get("retry") == {"status": 200, "refreshedBearer": True, "expectedTask": True},
            "缺少重试 HTTP 200、新凭据或预期任务证据")
    require(result["pageShowsExpectedTasks"] is True and observation.get("pageErrors") == 0,
            "缺少页面预期任务证据或出现页面错误")
    return None


def replay(report, side, inputs, *, expected=None, log=None):
    result = {"side": side, "sample": "incomplete", "proof": "rejected", "sha256Verified": False,
              "sha256Source": "run-log" if log else "expected-argument"}
    try:
        data = report.read_bytes()
        if log:
            receipt = json.loads(log.read_bytes())
            expected = receipt.get("originalSha256")
        require(hex_string(expected) and hashlib.sha256(data).hexdigest() == expected, "原件摘要失配")
        result["sha256Verified"] = True
        original = json.loads(data)
        require(original.get("format") == FORMAT, "样例原件格式不符")
        require(original.get("side") == side, "所选侧与原件的包来源不符")
        run_id = original.get("runId")
        require(isinstance(run_id, str) and re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{8}", run_id), "运行编号缺失或无效")
        result["runId"] = run_id
        if log:
            require(receipt.get("runId") == run_id and receipt.get("side") == side
                    and receipt.get("original") == "original.json", "同次采集日志与原件归属不符")
        require(original.get("unobserved") == list(UNOBSERVED) and original.get("runtimeFailureResult") == "false",
                "样例的缺项或续期运行故障语义缺失")
        result["unobserved"] = list(UNOBSERVED)
        require(side in LOCKS, "所选侧不受支持")
        require(original.get("execution") == "observed", "本轮采集未完成")
        sources = verify_candidates(inputs, original)
        verify_install(inputs, original, sources)
        verify_production(inputs, original)
        deviation = verify_observation(original, result)
        verify_runtime(inputs, original)
        if deviation:
            result["sample"] = "observed-nonconforming"
            raise VerificationError(deviation)
    except VerificationError as error:
        result["reason"] = str(error)
    except (AttributeError, KeyError, OSError, TypeError, ValueError, tarfile.TarError):
        result["reason"] = "原件或关联输入格式无效"
    else:
        result.update(sample="observed-passed", proof="passed", resourceCleanup="released")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--side", choices=("public", "pair"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--inputs", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--log", type=Path)
    source.add_argument("--sha256")
    args = parser.parse_args()
    result = replay(args.report, args.side, args.inputs or args.report.parent,
                    expected=args.sha256, log=args.log)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result["proof"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
