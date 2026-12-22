"""从公开 Git 对象制备、登记或只读复验 Angular 适配器批次。"""
import argparse
from contextlib import closing, contextmanager
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from threading import Thread
from types import ModuleType

import npm_candidate as npm
from npm_candidate import Batch, git, index_bytes, require

ROOT = npm.ROOT
ADAPTER = "abp-ng2-module"
FIRST_RELEASE = "52cb4406c3da8d6dad6289968563d78a12ddf1fc"
FIRST_TAR = "670fca9c84ea370ed09962b5e1d6b59655f30062dd64dc376ad93718add463e6"
FIRST_INDEX = "34be80b1039ff7f8e46e434aee363b4cfc13bbd74c0599e16af12cfb47342371"
RECORDS = "docs/maintenance/npm"
CANDIDATE = {"index.json", "candidate.tgz", "checks.json"}
ATTACHMENTS = {"permit.json", "index.json", "checks.json", "acceptance.json"}
TOOLS = ("eng/npm_candidate.py", "eng/npm_batch.py", "eng/npm-consumer/install.py",
         "eng/npm-consumer/check.py", "eng/npm-consumer/browser.py", "eng/npm-consumer/main.ts")
GROUPS = [(angular, mode) for angular in ("21.2.4", "22.0.0", "22.3.3") for mode in ("direct", "alias")]


def digest(raw):
    return sha256(raw).hexdigest()


def regular(file):
    require(file.is_file() and not file.is_symlink(), f"需要普通文件 {file}")
    return file.read_bytes()


def blob(repo, commit, path):
    listing = git(repo, "ls-tree", commit, "--", path)
    require(re.fullmatch(rb"100(644|755) blob [0-9a-f]{40}\t" + re.escape(path.encode()) + rb"\n", listing),
            f"{commit} 未登记普通文件 {path}")
    return git(repo, "cat-file", "blob", f"{commit}:{path}")


def commit_id(repo, commit):
    require(re.fullmatch("[0-9a-f]{40}", commit), "需要完整提交 SHA")
    require(git(repo, "cat-file", "-t", commit) == b"commit\n", f"{commit} 不是提交")


def checkout(repo, expected, name):
    require(not repo.is_symlink(), f"{name} 检出路径不能是链接")
    origin = git(repo, "remote", "get-url", "--all", "origin").decode().splitlines()
    require(len(origin) == 1 and origin[0].removesuffix(".git") == f"https://github.com/dusdong/{name}",
            f"{name} origin 不符")
    commit_id(repo, expected)
    require(git(repo, "rev-parse", "HEAD").decode().strip() == expected, f"{name} HEAD 不符，预期 {expected}")


def gitlink(commit):
    link = git(ROOT, "ls-tree", commit, "--", ADAPTER)
    match = re.fullmatch(rb"160000 commit ([0-9a-f]{40})\tabp-ng2-module\n", link)
    require(match, f"{commit} 缺少适配器 gitlink")
    for field, expected in (("path", ADAPTER), ("url", f"https://github.com/dusdong/{ADAPTER}")):
        value = git(ROOT, "config", "--blob", commit + ":.gitmodules",
                    "--get-all", f"submodule.{ADAPTER}.{field}").decode().splitlines()
        require(value == [expected] or (field == "url" and value == [expected + ".git"]),
                f"{commit} 适配器 {field} 不符")
    return match[1].decode()


def ancestor(earlier, later):
    try:
        git(ROOT, "merge-base", "--is-ancestor", earlier, later)
    except ValueError as error:
        raise ValueError(f"无法确认 {later} 包含 {earlier}") from error


def source(release, approval=None):
    checkout(ROOT, release, "du.aspnetboilerplate")
    adapter = gitlink(release)
    if approval is not None:
        commit_id(ROOT, approval)
        require(approval != release and gitlink(approval) == adapter, "许可提交与制包批次 gitlink 不符")
        ancestor(release, approval)
    ancestor(approval or release, "refs/remotes/origin/main")
    repo = ROOT / ADAPTER
    checkout(repo, adapter, ADAPTER)
    for path in TOOLS:
        require(regular(ROOT / path) == blob(ROOT, release, path), f"发行工具与 R 不符 {path}")

    # 只运行已核实 gitlink 对应的模块原字节，忽略工作副本与 Python 字节码缓存。
    path = "scripts/npm_contract.py"
    contract = ModuleType("npm_contract")
    contract.__file__ = str(repo / path)
    sys.modules[contract.__name__] = contract
    exec(compile(blob(repo, adapter, path), contract.__file__, "exec"), vars(contract))
    manifest = contract.parse(blob(repo, adapter, f"projects/{ADAPTER}/package.json"))
    version = manifest["version"]
    require(re.fullmatch(r"13\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version)
            and tuple(map(int, version.split("."))) > (13, 1, 0), "仅适用于高于 13.1.0 的 13 系稳定版")
    require(manifest["name"] == npm.NAME and manifest["publishConfig"] == npm.TARGET, "生产清单目标不符")
    batch = Batch(release, adapter, digest(blob(repo, adapter, "yarn.lock")), version)
    print("批次", batch, "许可提交", approval, flush=True)
    return batch, manifest, contract


def records(batch, approval):
    # 不从待验文件定位目录，使用 A 的生产版本，拒绝目录内额外文件或链接。
    prefix = f"{RECORDS}/{batch.version}"
    names = git(ROOT, "ls-tree", "-z", "--name-only", f"{approval}:{prefix}").split(b"\0")
    require(set(names) == {name.encode() for name in ATTACHMENTS} | {b""}, "许可目录文件集合不符")
    return {"current.json": blob(ROOT, approval, RECORDS + "/current.json"),
            **{name: blob(ROOT, approval, f"{prefix}/{name}") for name in ATTACHMENTS}}


def bindings(batch, index, raw):
    return {"schema": 1, "releaseSha": batch.release, "adapterSha": batch.adapter,
            "tarSha256": index["sha256"], "indexSha256": digest(raw)}


def record(batch, manifest, contract, candidate, review, out):
    require(not candidate.is_symlink() and {p.name for p in candidate.iterdir()} == CANDIDATE,
            "候选文件集合不符")
    files = {name: regular(candidate / name) for name in CANDIDATE}
    inputs = (batch.release, batch.adapter, batch.lock, manifest)
    index = contract.validate_candidate(files, *inputs)
    require(index_bytes(npm.candidate_index(files["candidate.tgz"], batch)) == files["index.json"],
            "交接清单与归档或指定来源不符")
    # 验收必须由复核者给出两提交和两摘要，不能替旧验收补填新来源。
    reviewed = contract.parse(regular(review))
    require(set(reviewed) == {"acceptance", "prepareRunId", "prepareAttempt", "stageRunId",
                              "artifactId", "pendingReview"}, "复核材料字段不符")
    acceptance = index_bytes(reviewed.pop("acceptance"))
    permit = {**bindings(batch, index, files["index.json"]), "lockSha256": batch.lock,
              "name": npm.NAME, "version": batch.version, **npm.TARGET, **reviewed,
              "integrity": index["integrity"], "checksSha256": digest(files["checks.json"]),
              "acceptanceSha256": digest(acceptance)}
    raw = index_bytes(permit)
    evidence = {"permit.json": raw, "acceptance.json": acceptance, "index.json": files["index.json"],
                "checks.json": files["checks.json"], "current.json": index_bytes(
                    {"schema": 1, "version": batch.version, "permitSha256": digest(raw)})}
    contract.validate_permit(evidence, *inputs)
    out.mkdir(mode=0o700, parents=True)
    (out / batch.version).mkdir()
    for name, data in evidence.items():
        (out if name == "current.json" else out / batch.version).joinpath(name).write_bytes(data)
    print("已生成本地复核草稿，未取得暂存或发布权限", digest(raw))


def anonymous(path, destination, *, status=None):
    # 固定主机，直接发起无身份 GET，拒绝重定向，不读取代理、npmrc 或用户凭据。
    with closing(HTTPSConnection("registry.npmjs.org", timeout=60)) as client:
        client.request("GET", "/" + path)
        with client.getresponse() as response:
            if status is not None:
                status[destination.name] = response.status
            print("匿名 GET", npm.REGISTRY + path, response.status, flush=True)
            require(response.status == 200, f"匿名回读 {path} HTTP {response.status}")
            data = response.read()
    destination.write_bytes(data)
    return data


def public(batch, raw, out, *, allow_newer_latest=False, report=None):
    index = npm.parse(raw)
    name = npm.NAME.replace("/", "%2f")
    if report is None:
        report = {}
    http = {}
    receipt = report["readback"] = {"http": http, "target": batch.version, "downloadMatches": None}
    report["stage"] = "metadata"
    metadata = npm.parse(anonymous(name, out / "metadata.json", status=http))
    latest = metadata.get("dist-tags", {}).get("latest")
    safe_tag = isinstance(latest, str) and re.fullmatch(r"[0-9]+(?:[.][0-9]+){2}", latest)
    receipt.update(latest=latest if safe_tag else None, latestMatches=latest == batch.version)
    report["stage"] = "version"
    exact = npm.parse(anonymous(name + "/" + batch.version, out / "version.json", status=http))
    report["stage"] = "download"
    data = anonymous(npm.tarball(batch.version), out / "download.tgz", status=http)
    receipt["downloadMatches"] = digest(data) == index["sha256"] and npm.integrity(data) == index["integrity"]
    # 标签只来自完整版本表。精确响应单独验证，不用它重建标签指向的记录。
    report["stage"] = "package-check"
    target = npm.verify_package(metadata, "public", batch.version, allow_newer_latest=allow_newer_latest)
    npm.verify_record(index, target, data, batch.version)
    report["stage"] = "version-check"
    npm.verify_record(index, exact, data, batch.version)
    report["stage"] = "archive-check"
    require(index_bytes(npm.candidate_index(data, batch)) == raw, "下载件与冻结清单或来源不符")
    print("匿名回读一致", bindings(batch, index, raw), flush=True)
    return index, data


@contextmanager
def registry(index, data, version, online):
    if online:
        yield npm.REGISTRY
        return
    with npm.registry(index, data, version) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


def environment(app):
    home = app / "home"
    home.mkdir()
    return {"PATH": os.environ["PATH"], "HOME": str(home), "CI": "true", "NG_CLI_ANALYTICS": "false",
            "npm_config_userconfig": os.devnull, "npm_config_globalconfig": str(home / "global.npmrc"),
            "npm_config_registry": npm.REGISTRY}


def consume(batch, index, data, group, app, sample, online):
    previous = sys.path[:]
    sys.path.insert(0, str(ROOT / "eng/npm-consumer"))
    try:
        import install
        import check
    finally:
        sys.path[:] = previous

    def run(command, **kwargs):
        group["step"] = command[1] if command[0] == "npm" else Path(command[0]).name
        entry = {"step": group["step"], "exitCode": None}
        group["commands"].append(entry)
        try:
            entry["exitCode"] = subprocess.run(command, timeout=900, **kwargs).returncode
        except subprocess.CalledProcessError as error:
            entry["exitCode"] = error.returncode
            raise

    app.mkdir()
    env = environment(app)
    chrome = os.environ["CHROME"]
    require(Path(chrome).is_absolute() and os.environ["CHROME_BIN"] == chrome, "Chrome 路径不符")
    with registry(index, data, batch.version, online) as url:
        name = install.prepare(app, group["angular"], group["mode"], url, batch.version, sample)
        inputs = {"angular": group["angular"], "mode": group["mode"], "name": name,
                  "registry": url, "sha256": index["sha256"]}
        install.write(app / "input.json", inputs)

        def validate_lock():
            group["step"] = "lock"
            check.check_lock(app, index, inputs, batch.version)
            group["lockSha256"] = check.digest(app / "package-lock.json")

        install.dependencies(app, name, env, run, fresh=True, validate_lock=validate_lock)
    group["step"] = "installed"
    entry = check.check_install(app, index, inputs, batch.version)
    require(group["lockSha256"] == check.digest(app / "package-lock.json"), "消费锁已变化")
    script = check.build(app, inputs, entry, run, env)
    group["step"] = "browser"
    check.exercise(app, chrome, app / check.RESOURCES / "abp.js", script, group["angular"], env)


def matrix(batch, index, data, out, groups, online):
    sample = out / "sample"
    for name in ("package-21.json", "package-22.json", "tsconfig.json", "angular.json", "src/index.html"):
        (sample / name).parent.mkdir(parents=True, exist_ok=True)
        (sample / name).write_bytes(blob(ROOT / ADAPTER, batch.adapter, "tests/consumer/" + name))
    results = []
    for group in groups:
        label = group["angular"] + "-" + group["mode"]
        print("开始", label, flush=True)
        group.update(result="failed", step="setup")
        consume(batch, index, data, group, out / label, sample, online)
        group["result"] = "passed"
        results.append({k: group[k] for k in ("angular", "mode", "result", "lockSha256")})
        print("通过", label, flush=True)
    return results


def execute(args, work, report):
    groups = report["matrix"]
    report["stage"] = "source"
    if args.action == "historical":
        require((args.release, args.tar_sha, args.index_sha) == (FIRST_RELEASE, FIRST_TAR, FIRST_INDEX),
                "首发提交或外部双摘要不符")
        head = git(ROOT, "rev-parse", "HEAD").decode().strip()
        tools = {p: digest(regular(ROOT / p)) for p in TOOLS}
        report.update(toolCommit=head, toolSha256=tools,
                      toolsMatchHead=all(tools[p] == digest(blob(ROOT, head, p)) for p in TOOLS))
        require(not args.candidate.is_symlink() and not (args.candidate / "candidate.tgz").is_symlink(),
                "首发目录或归档不能是链接")
        raw = regular(args.candidate / "index.json")
        require(digest(raw) == args.index_sha, "历史清单摘要不符")
        npm.verify(args.candidate, args.tar_sha, args.release)
        batch = Batch(args.release, npm.ADAPTER_COMMIT, npm.LOCK_SHA256, npm.VERSION)
    else:
        release = git(ROOT, "rev-parse", "HEAD").decode().strip() if hasattr(args, "approval") else args.release
        batch, manifest, contract = source(release, getattr(args, "approval", None))
        inputs = (batch.release, batch.adapter, batch.lock, manifest)
        report.update(releaseSha=batch.release, adapterSha=batch.adapter, lockSha256=batch.lock, version=batch.version)
        if args.action == "prepare":
            report["stage"] = "freeze"
            require(args.archive.name == f"du-abp-abp-ng2-module-{batch.version}.tgz", "组件归档名称不符")
            component = contract.validate_component(regular(args.archive.with_name("component.json")),
                                                    batch.adapter, batch.lock, digest(regular(args.archive)))
            frozen = work / "frozen"
            checksum = npm.freeze(args.archive, frozen, batch)
            index, data = npm.verify(frozen, checksum, batch)
            raw = regular(frozen / "index.json")
            require(component["tarSha256"] == checksum, "冻结时组件归档已变化")
            report.update(bindings(batch, index, raw), integrity=index["integrity"], stage="matrix")
            checks = {**bindings(batch, index, raw), "component": component,
                      "matrix": matrix(batch, index, data, work, groups, False)}
            files = {"candidate.tgz": data, "index.json": raw, "checks.json": index_bytes(checks)}
            report.update(stage="candidate", checksSha256=digest(files["checks.json"]))
            contract.validate_candidate(files, *inputs)
            args.out.mkdir(mode=0o700)
            for filename, content in files.items():
                (args.out / filename).write_bytes(content)
            return
        report["stage"] = "permit"
        evidence = records(batch, args.approval)
        contract.validate_permit(evidence, *inputs)
        report.update(permitSha256=digest(evidence["permit.json"]), checksSha256=digest(evidence["checks.json"]))
        raw = evidence["index.json"]
    index = npm.parse(raw)
    report.update(bindings(batch, index, raw), integrity=index["integrity"], lockSha256=batch.lock,
                  version=batch.version)
    index, data = public(batch, raw, work, allow_newer_latest=report["allowNewerLatest"], report=report)
    report["stage"] = "matrix"
    matrix(batch, index, data, work, groups, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "verify", "record", "historical", "historical-permit"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("approval" if name in ("verify", "historical-permit") else "release")
        if name == "prepare":
            cmd.add_argument("archive", type=Path)
        if name in ("record", "historical"):
            cmd.add_argument("candidate", type=Path)
            if name == "record":
                cmd.add_argument("review", type=Path)
            else:
                cmd.add_argument("tar_sha")
                cmd.add_argument("index_sha")
                cmd.add_argument("--allow-newer-latest", action="store_true")
        cmd.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out = args.out.parent.resolve() / args.out.name
    require(not args.out.exists() and not args.out.is_symlink(), "输出目录已存在")
    if args.action == "historical":
        require(not args.out.is_relative_to(args.candidate.resolve()), "输出目录不得写入首发冻结目录")
    if args.action == "record":
        record(*source(args.release), args.candidate, args.review, args.out)
        return
    work = args.out.with_name(args.out.name + ".work") if args.action == "prepare" else args.out
    work.mkdir(mode=0o700, parents=True)
    commit = args.approval if hasattr(args, "approval") else args.release
    report = {"action": args.action, "commit": commit if re.fullmatch("[0-9a-f]{40}", commit) else None,
              "allowNewerLatest": args.action == "historical-permit" or getattr(args, "allow_newer_latest", False),
              "result": "failed",
              "matrix": [{"angular": a, "mode": m, "result": "not-run", "commands": []} for a, m in GROUPS]}
    try:
        execute(args, work, report)
        report["result"] = "passed"
    except (Exception, KeyboardInterrupt) as error:
        kinds = ((TimeoutError, "timeout"), (subprocess.TimeoutExpired, "timeout"),
                 (KeyboardInterrupt, "interrupted"), (subprocess.CalledProcessError, "command"),
                 (HTTPException, "http"), (OSError, "io"))
        report["firstFailure"] = next((v for k, v in kinds if isinstance(error, k)), "validation")
        raise
    finally:
        (work / "report.json").write_bytes(index_bytes(report))
        print(report, flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, KeyError, ValueError, TypeError, AttributeError, HTTPException,
            tarfile.TarError, subprocess.SubprocessError) as error:
        raise SystemExit(f"批次核验停止：{error}") from error
