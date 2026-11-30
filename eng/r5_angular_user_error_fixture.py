"""用各侧实际适配器运行同侧脱敏 ABP 错误回执。"""

import base64
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from threading import Thread

from r3_web_host import artifact, write_json
from r5_angular_anonymous_bootstrap import ADAPTER, FESM, PACKAGES, RESOURCES, digest, verify_archive
from verify import read_json, require, sha256

PUBLIC_LOCK = "3e55c44022c5c15bf2c474eb483f8161945151261f06d00218fffbdb86c0d14f"
ABP_SCRIPT = "Abp/Framework/scripts/abp.js"
FIXTURE = Path(__file__).with_suffix(".ts")


class FixtureHttp(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def archive_identity(install, archives, label):
    lock = install / "yarn.lock"
    packages = {}
    if label == "public":
        require(sha256(lock) == PUBLIC_LOCK, "公开夹具冻结锁不符")
    for name, (version, _, content_sha, sealed_sha) in PACKAGES.items():
        filename = f"{name}-{version}.tgz"
        archive = archives / filename
        installed = install / "node_modules" / name
        actual = sha256(archive)
        integrity = "sha512-" + base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode()
        if label == "pair":
            require(actual == sealed_sha, "夹具输入并非封存双包原件")
            members = verify_archive(archive, installed, content_sha)
        else:
            pattern = (rf"(?m)^{re.escape(name)}@[^\n]+:\n  version \"{re.escape(version)}\"\n"
                       rf'  resolved "https://registry\.npmjs\.org/{re.escape(name)}/-/{re.escape(filename)}"\n'
                       rf"  integrity {re.escape(integrity)}$")
            require(re.search(pattern, lock.read_text()) is not None, "公开归档 SRI 与冻结锁不符")
            # 避免旧的 node_modules 副本替换同版本的运行文件。
            with tarfile.open(archive, "r:gz") as package:
                members = {member.name.removeprefix("package/"): digest(package.extractfile(member).read())
                           for member in package.getmembers() if member.isfile()}
            require(all((installed / path).is_file() and sha256(installed / path) == expected
                        for path, expected in members.items()), "公开实装与锁定归档文件不符")
        require(read_json(installed / "package.json")["version"] == version, "夹具实装包版本不符")
        packages[name] = {"archive": str(archive), "installed": str(installed), "sha256": actual,
                          "version": version, "integrity": integrity, "files": len(members)}
    return {"packages": packages, "lock": artifact(lock, install)}


def fixture_failures(observed, receipt):
    failures = []
    for kind in ("json", "blob"):
        row = observed[kind]
        url = f"/controlled/{kind}"
        request = row["requests"]
        expected_request = {"url": url, "method": "GET", "responseType": kind, "requestedWith": "XMLHttpRequest"}
        if row["callerHeader"] is not None or request != [expected_request]:
            failures.append(f"{kind}:interceptor-request")
        expected_messages = [] if kind == "json" else [receipt["body"]["error"]["message"]]
        if row["messages"] != expected_messages:
            failures.append(f"{kind}:messages")
        if (row["subscriber"] != {"errors": 1, "next": 0, "complete": 0} or row["httpErrorResponse"] is not True
                or row["status"] != receipt["status"] or row["contentType"] != receipt["contentType"]
                or row["url"] != url or row["body"] != receipt["body"]
                or row["shape"] != ("object" if kind == "json" else "blob")
                or row["blobType"] != (None if kind == "json" else receipt["contentType"].lower())):
            failures.append(f"{kind}:subscriber")
    if observed["navigation"] != 0 or observed["sameDocument"] is not True or observed["pageErrors"] != 0:
        failures.append("fixture:document")
    return failures


def build_fixture(node, install, work, evidence, log, *, fixture=FIXTURE):
    (work / "node_modules").symlink_to(install / "node_modules", target_is_directory=True)
    shutil.copyfile(fixture, work / "fixture.ts")
    executable = install / "node_modules/esbuild/bin/esbuild"
    argv = [str(node), str(executable), "fixture.ts", "--bundle", "--format=esm", "--platform=browser",
            "--metafile=stats.json", "--outfile=fixture.js"]
    env = {"PATH": os.defpath, "HOME": str(work)}
    node_argv = [str(node), "-p", "process.version + ' ' + process.platform + '/' + process.arch"]
    runtime = subprocess.run(node_argv, cwd=work, env=env, capture_output=True, text=True)
    evidence["node"] = {"argv": node_argv, "cwd": str(work), "exitCode": runtime.returncode,
                        "version": runtime.stdout.strip()}
    require(runtime.returncode == 0 and runtime.stdout.strip() == "v22.22.0 darwin/arm64",
            "夹具 Node.js 版本或架构与登记值不符")
    process = subprocess.run(argv, cwd=work, env=env, capture_output=True)
    log.write_bytes(process.stdout + process.stderr)
    evidence["build"] = {"argv": argv, "cwd": str(work), "exitCode": process.returncode,
                         "log": artifact(log, log.parent)}
    require(process.returncode == 0, "实包装载的受控 Angular 夹具构建失败")
    stats = read_json(work / "stats.json")["outputs"]["fixture.js"]["inputs"]
    matching = {path: value["bytesInOutput"] for path, value in stats.items()
                if path.endswith(FESM) and value["bytesInOutput"] > 0}
    require(len(matching) == 1, "构建统计未证明实际适配器进入夹具")
    actual = (work / next(iter(matching))).resolve()
    require(actual == (install / FESM).resolve(), "构建使用的适配器与本侧实装不同")
    module = install / "node_modules/@angular/core/package.json"
    require(read_json(module)["version"] == "19.2.1", "夹具 Angular Core 版本不符")
    evidence["build"].update(adapter=artifact(actual, install), adapterStats=matching,
                             angularCore=artifact(module, install),
                             bundle=artifact(work / "fixture.js", work), stats=artifact(work / "stats.json", work))
    assets = work / "serve"
    assets.mkdir()
    shutil.move(work / "fixture.js", assets / "fixture.js")
    resource = install / "node_modules" / RESOURCES / ABP_SCRIPT
    shutil.copyfile(resource, assets / "abp.js")
    evidence["build"]["resourceScript"] = artifact(resource, install)
    (assets / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><div id="messages"></div>'
        '<script src="abp.js"></script><script type="module" src="fixture.js"></script>\n')
    return assets


def run_fixture(run, browser, label, receipt, request_id, evidence):
    from playwright.sync_api import Error
    from verify import VerificationError

    evidence.update(status="failed", phase="input", sourceRequest=request_id, receipt=receipt)
    args = run.args
    install, archives = ((args.pair_build, args.pair_inputs) if label == "pair"
                         else (args.public_install.resolve(), args.public_archives.resolve()))
    try:
        evidence["input"] = archive_identity(install, archives, label)
        with TemporaryDirectory(prefix="serve-error01-fixture-", dir=run.root) as workspace:
            root = Path(workspace)
            evidence["phase"] = "build"
            assets = build_fixture(args.node.resolve(), install, root, evidence, run.root / f"{label}-fixture-build.log")
            stats = run.root / f"{label}-fixture-stats.json"
            shutil.copyfile(root / "stats.json", stats)
            evidence["build"]["stats"] = artifact(stats, run.root)
            evidence["phase"] = "browser"
            with run.static_server(("127.0.0.1", 0), partial(FixtureHttp, directory=str(assets))) as server:
                port = server.server_address[1]
                run.owned_ports.append(port)
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    for name, installed in (("registered", True), ("removed", False)):
                        with browser.new_context(service_workers="block") as context:
                            page = context.new_page()
                            page.set_default_timeout(10000)
                            counts = {"pageErrors": 0, "navigation": 0}
                            address = f"http://127.0.0.1:{port}/index.html"
                            assets_received = {}
                            def response(event):
                                path = event.url.removeprefix(f"http://127.0.0.1:{port}/")
                                if path in ("fixture.js", "abp.js"):
                                    assets_received[path] = event
                            def increment(key):
                                counts[key] += 1
                            page.on("pageerror", lambda _: increment("pageErrors"))
                            page.on("response", response)
                            page.goto(address)
                            page.wait_for_function("typeof window.observeAngularError === 'function'")
                            page.on("framenavigated", lambda frame: increment("navigation")
                                    if frame == page.main_frame else None)
                            page.evaluate("window.error01Document = document")
                            result = page.evaluate("""([receipt, installed]) => Promise.race([
                                window.observeAngularError(receipt, installed),
                                new Promise((_, reject) => setTimeout(() => reject(Error('fixture timeout')), 6000))
                            ])""", [receipt, installed])
                            expected_assets = {"fixture.js": evidence["build"]["bundle"]["sha256"],
                                               "abp.js": evidence["build"]["resourceScript"]["sha256"]}
                            received = {key: {"status": value.status, "sha256": digest(value.body())}
                                        for key, value in assets_received.items()}
                            require(received == {key: {"status": 200, "sha256": sha}
                                                 for key, sha in expected_assets.items()}, "夹具实收脚本与已验构建不符")
                            result.update(sameDocument=page.url == address
                                          and page.evaluate("window.error01Document === document"), **counts)
                            evidence[name] = {"observed": result, "receivedScripts": received,
                                              "failures": fixture_failures(result, receipt)}
                finally:
                    server.shutdown()
                    thread.join()
        require(not evidence["registered"]["failures"], "已注册夹具的拦截、传播、提示或导航证据不符")
        require(evidence["removed"]["failures"] == ["json:interceptor-request", "blob:interceptor-request",
                                                    "blob:messages"], "移除注册的实包对照未检出预期差异")
        require(not browser.contexts, "夹具 Chrome 上下文未释放")
        evidence.update(status="passed", phase="complete")
    except (Error, OSError, VerificationError, ValueError, KeyError) as failure:
        evidence["reason"] = str(failure) if isinstance(failure, VerificationError) else type(failure).__name__
    finally:
        write_json(run.root / f"{label}-fixture.json", evidence)
