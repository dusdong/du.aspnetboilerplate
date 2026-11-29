#!/usr/bin/env python3
"""用公开 R5 Host 重新生成固定模板 Angular 代理并对照实际消费。"""

import argparse
import base64
from difflib import unified_diff
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, build_opener

from r3_template_browser import AUTH, SESSION, TENANT_API, USER_CONFIG, USERS
from r3_template_runtime import ANGULAR_PACKAGES, available, check_lock, inventory
from r3_template_sql import ADMIN
from r3_web_host import artifact, write_json
from r5_angular_anonymous_bootstrap import APP_CONFIG, BROWSER_OPTIONS, LOGIN, TEMPLATE, BootstrapRun, digest, endpoint
from r5_angular_anonymous_tenant_switch import read_dialog, read_tenant_ui
from r5_angular_anonymous_user_configuration import ConfigurationRun, ConfigurationTraffic, ZERO, check_exchange
from r5_angular_prepare import NODE_VERSION, YARN_VERSION
from r5_template_role_prepare import verify_prepared
from r5_template_role_update import CHECK_ERRORS, NoRedirect
from verify import ROOT, read_json, require, sha256


SIDES = ("control", "generated")
PROXY = "src/shared/service-proxies/service-proxies.ts"
NSWAG_CONFIG = "nswag/service.config.nswag"
NSWAG = "14.2.0"
SWAGGER = "/swagger/v1/swagger.json"
OPERATIONS = {TENANT_API: "post", AUTH: "post", SESSION: "get", USERS: "get"}
USERS_ROUTE = "/app/users"
TEMPLATE_REPO = ROOT / "module-zero-core-template"


def check_swagger(receipt, data, host, pid):
    require(receipt["source"] == host + SWAGGER and receipt["hostPid"] == pid
            and receipt["status"] == 200, "Swagger 响应来源、进程或 HTTP 状态不符")
    require(receipt["sha256"] == digest(data), "Swagger 原始字节摘要不符")
    document = json.loads(data)
    require(re.fullmatch(r"3\.\d+\.\d+", document.get("openapi", "")), "Swagger 不是 OpenAPI 3")
    paths = document.get("paths", {})
    missing = [f"{method.upper()} {path}" for path, method in OPERATIONS.items()
               if not isinstance(paths.get(path, {}).get(method), dict)]
    require(not missing, "Swagger 缺少操作 " + ", ".join(missing))
    return {path: {"method": method.upper(), "operationId": paths[path][method].get("operationId")}
            for path, method in OPERATIONS.items()}


def require_absent(target):
    require(not (target.exists() or target.is_symlink()), "NSwag 运行前输出目标已存在")


def check_new_proxy(target, exit_code):
    require(exit_code == 0, f"NSwag 退出 {exit_code}")
    require(target.is_file() and not target.is_symlink() and target.stat().st_size > 0,
            "NSwag 未写出新的 TypeScript 代理")
    require(f"NSwag toolchain v{NSWAG}" in target.read_text(encoding="utf-8-sig"), "代理缺少锁定 NSwag 版本标识")
    return sha256(target)


def source_hashes(angular):
    files = {}
    # node_modules 另按冻结锁验收。构建前，其他所有路径都必须来自 Git 树。
    for root, directories, names in os.walk(angular):
        base = Path(root)
        if base == angular and "node_modules" in directories:
            directories.remove("node_modules")
        for name in (*directories, *names):
            path = base / name
            require(not path.is_symlink(), f"Angular 输入包含符号链接 {path.relative_to(angular)}")
        for name in names:
            path = base / name
            require(path.is_file(), f"Angular 输入不是普通文件 {path.relative_to(angular)}")
            files[path.relative_to(angular).as_posix()] = sha256(path)
    return files


def compare_source(expected, actual, generated=None):
    report = {
        "added": sorted(actual.keys() - expected.keys()),
        "deleted": sorted(expected.keys() - actual.keys()),
        "modified": sorted(path for path in actual.keys() & expected.keys() if actual[path] != expected[path]),
    }
    permitted = [] if generated is None or expected[PROXY] == generated else [PROXY]
    report["matches"] = (not report["added"] and not report["deleted"] and report["modified"] == permitted
                         and (generated is None or actual.get(PROXY) == generated))
    return report


def check_scripts(scripts, files, frontend, users_action, users_request):
    require(scripts, "浏览器没有实际接收应用脚本")
    for script in scripts:
        origin, path = endpoint(script["url"])
        require(origin == frontend and endpoint(script["requestUrl"]) == (frontend, path)
                and script.get("redirected") is False and script.get("status") == 200
                and script.get("finished") and not script.get("cached") and not script.get("loadingFailed"),
                f"应用脚本来源或响应不符 {path}")
        received = script.get("sha256")
        require(received and received == files.get(path.lstrip("/")), f"应用脚本实收内容不符 {path}")
    previous = {endpoint(script["url"])[1] for script in scripts if script["sent"] < users_action}
    lazy = sorted({endpoint(script["url"])[1] for script in scripts
                   if users_action < script["sent"] < script["finished"] < users_request} - previous)
    require(lazy, "进入 Users 时未观察到新加载的应用模块")
    return lazy


def check_search(search, keyword, matches):
    require(search["keyword"] == [keyword] and search["isActiveSpecified"] is False,
            "实发用户筛选条件与页面操作不符")
    total = len(matches)
    require(type(search["totalCount"]) is int and search["totalCount"] == total and search["items"] == matches,
            "用户筛选响应总数或 SQL 用户 ID 不符")
    require(search["userNameCells"] == [item["userName"] for item in matches], "页面用户数据行不符")
    require(search["paginatorVisible"] is True and type(search["paginatorTotal"]) is int
            and search["paginatorTotal"] == total, "可见分页器总记录数不符")


class ProxyTraffic(ConfigurationTraffic):
    """用同一 Chrome 序列关联全部应用脚本、页面动作和业务回执。"""

    def __init__(self, page, frontend, host, label, evidence, seed):
        super().__init__(page, frontend, host, label, evidence, seed, ())
        self.script_requests = {}
        self.script_rows = {}
        self.cdp.on("Network.loadingFailed", self.script_failed)
        self.cdp.on("Network.requestServedFromCache", self.script_cached)
        evidence["scripts"] = []

    def request(self, event):
        super().request(event)
        key = event["requestId"]
        request = event["request"]
        if key in self.requests and self.requests[key]["path"] == TENANT_API:
            try:
                posted = json.loads(request.get("postData", "null"))
            except ValueError:
                posted = None
            self.requests[key]["submittedDefault"] = posted == {"tenancyName": "Default"}
        origin, path = endpoint(request["url"])
        if key in self.script_requests:
            self.script_requests[key]["redirected"] = True
        else:
            self.script_requests[key] = {
                "id": key, "requestUrl": origin + path, "url": origin + path, "loader": event.get("loaderId"),
                "sent": next(self.sequence), "redirected": "redirectResponse" in event,
            }
        if event.get("type") == "Script":
            self.track_script(key)

    def track_script(self, key):
        if key not in self.script_rows:
            row = self.script_requests[key]
            self.script_rows[key] = row
            self.evidence["scripts"].append(row)

    def response(self, event):
        super().response(event)
        key = event["requestId"]
        if event.get("type") == "Script":
            self.track_script(key)
        if row := self.script_rows.get(key):
            response = event["response"]
            origin, path = endpoint(response["url"])
            row.update(url=origin + path, status=response["status"],
                       cached=row.get("cached", False) or any(response.get(field) for field in
                           ("fromDiskCache", "fromServiceWorker", "fromPrefetchCache")))

    def finished(self, event):
        super().finished(event)
        if row := self.script_rows.get(event["requestId"]):
            row["finished"] = next(self.sequence)

    def script_failed(self, event):
        if row := self.script_rows.get(event["requestId"]):
            row["loadingFailed"] = True

    def script_cached(self, event):
        if row := self.script_requests.get(event["requestId"]):
            row["cached"] = True

    def receive_scripts(self):
        for row in self.script_rows.values():
            if row.get("finished") and "sha256" not in row:
                data = self.cdp.send("Network.getResponseBody", {"requestId": row["id"]})
                raw = base64.b64decode(data["body"]) if data["base64Encoded"] else data["body"].encode()
                row["sha256"] = digest(raw)
                row["bytes"] = len(raw)


def browser_workflow(browser, frontend, host, files, label, evidence, seed, password, *,
                     traffic_factory=ProxyTraffic, users_workflow=None):
    from playwright.sync_api import expect

    require(not browser.contexts, "本侧启动前仍存在其他 Chrome 上下文")
    with browser.new_context(**BROWSER_OPTIONS, service_workers="block") as context:
        page = context.new_page()
        page.set_default_timeout(16000)
        traffic = traffic_factory(page, frontend, host, label, evidence, seed)

        def begin(name):
            evidence["phase"] = name
            phase = evidence["phases"][name] = {}
            return traffic.action(name), phase

        def exchange(action, path, *, document=False, business=False, new_document=False):
            loader = traffic.document() if new_document else action["loader"]
            row = traffic.read(loader, path, action, document=document)
            payload = traffic.business(row) if business and path != AUTH else None
            check_exchange(row, label, frontend if document or path == APP_CONFIG else host,
                           row["path"] if document else path, loader, action=action["sequence"],
                           before=next(traffic.sequence), business=business)
            return row, payload

        def check_document(action, route):
            traffic.wait_document(action)
            page.wait_for_url(frontend + route, wait_until="domcontentloaded")
            document, _ = exchange(action, "Document", document=True, new_document=True)
            config, _ = exchange(action, APP_CONFIG, new_document=True)
            for row, path in ((document, "index.html"), (config, APP_CONFIG.lstrip("/"))):
                row["reply"]["sha256"] = digest(traffic.body(row))
                require(row["reply"]["sha256"] == files[path], f"主文档或配置实收摘要不符 {path}")
            urls = json.loads(traffic.body(config))
            require(urls["remoteServiceBaseUrl"] == host and urls["appBaseUrl"] == frontend, "实收配置未指向本轮服务")
            return exchange(action, SESSION, business=True, new_document=True)[1]

        def identity(session):
            tenant, user = session.get("tenant") or {}, session.get("user") or {}
            return {"tenantId": tenant.get("id"), "userId": user.get("id"), "userName": user.get("userName")}

        action, phase = begin("loginPage")
        page.goto(frontend + "/", wait_until="domcontentloaded")
        phase["session"] = identity(check_document(action, LOGIN))
        require(all(value is None for value in phase["session"].values()), "初始页面不是匿名宿主")
        ui, link = read_tenant_ui(page)
        require(ui["strong"] in ("", None), "初始页面不应已选择租户")
        _, field, submit = read_dialog(page, link, "")
        field.fill("Default")
        traffic.receive_scripts()
        action, phase = begin("tenant")
        submit.click()
        row, choice = exchange(action, TENANT_API, business=True)
        phase["request"] = row["id"]
        tenant_id = seed["tenant"]["tenantId"]
        phase["selection"] = {"state": choice.get("state"), "tenantId": choice.get("tenantId")}
        phase["session"] = identity(check_document(action, LOGIN))
        require(row.get("submittedDefault") is True and phase["selection"] == {"state": 1, "tenantId": tenant_id}
                and phase["session"] == {"tenantId": tenant_id, "userId": None, "userName": None},
                "租户弹窗未选择 SQL 确认的 Default")
        expect(page.locator("tenant-change strong")).to_have_text("Default")

        page.locator("input[name=userNameOrEmailAddress]").fill(ADMIN)
        password_input = page.locator("input[name=password]")
        password_input.fill(password)
        traffic.receive_scripts()
        action, phase = begin("authenticate")
        password_input.locator("xpath=ancestor::form").locator("button[type=submit]").click()
        auth, _ = exchange(action, AUTH, business=True)
        phase["request"] = auth["id"]
        phase["session"] = identity(check_document(action, "/app/about"))
        require(phase["session"] == {"tenantId": tenant_id, "userId": seed["account"]["userId"], "userName": ADMIN},
                "登录后 Session 与 SQL 预读不符")
        _, config = exchange(action, USER_CONFIG, business=True, new_document=True)
        require(config["auth"]["grantedPermissions"].get("Pages.Users") in (True, "true"),
                "登录身份未获得 Pages.Users 权限")
        users = page.locator("a[href='/app/users']:visible")
        users.wait_for(state="visible")
        traffic.receive_scripts()
        action, phase = begin("users")
        users.click()
        page.wait_for_url(frontend + USERS_ROUTE)
        initial, initial_body = exchange(action, USERS, business=True)
        require(initial["keyword"] in ([], [""]) and type(initial_body["totalCount"]) is int,
                "Users 初始列表请求有筛选条件或缺少总数")
        phase.update(request=initial["id"], totalCount=initial_body["totalCount"])
        users_action, users_request = action["sequence"], initial["sent"]
        rows = page.locator("p-table tbody tr:visible").filter(has=page.locator("td:nth-child(2)"))
        expect(rows).to_have_count(len(initial_body["items"]))
        pager = page.locator("p-paginator .p-paginator-current:visible")
        keyword_input = page.locator("input[name=keyword]")
        searches = (("empty", ZERO), ("admin", ADMIN)) if users_workflow is None else ()
        for name, keyword in searches:
            keyword_input.fill(keyword)
            action, phase = begin(name)
            phase.update(action="Enter", input=keyword_input.input_value())
            keyword_input.press("Enter")
            row, body = exchange(action, USERS, business=True)
            phase.update(request=row["id"], keyword=row["keyword"], isActiveSpecified=row["isActiveSpecified"],
                         totalCount=body.get("totalCount"),
                         items=[{key: item.get(key) for key in ("id", "userName")} for item in body["items"]])
            matches = seed["matches"][keyword]
            try:
                expect(rows).to_have_count(len(matches), timeout=4000)
                expect(pager).to_have_text(f"Total: {len(matches)}", timeout=4000)
            except AssertionError:
                # 页面超时后保留实际读数，由同一个判定器给出失败原因。
                pass
            text = pager.inner_text().strip() if pager.count() == 1 else None
            total = re.fullmatch(r"Total:\s*(\d+)", text or "")
            phase.update(userNameCells=[value.strip() for value in rows.locator("td:first-child").all_text_contents()],
                         paginatorVisible=pager.count() == 1, paginatorText=text,
                         paginatorTotal=int(total[1]) if total else None, sampled=next(traffic.sequence))
            require(phase["input"] == keyword and page.url == frontend + USERS_ROUTE
                    and traffic.document() == action["loader"], "筛选操作和页面读数不属于同一 Users 主文档")
            check_search(phase, keyword, matches)

        if users_workflow is not None:
            users_workflow(traffic, phase)
        evidence["phase"] = "scripts"
        traffic.receive_scripts()
        evidence["usersLazyScripts"] = check_scripts(evidence["scripts"], files, frontend, users_action, users_request)
        require(evidence["pageErrors"] == 0, "应用页面出现未处理的 JavaScript 错误")
        evidence["phase"] = "complete"


class ProxyRun(ConfigurationRun):
    def __init__(self, args):
        super().__init__(args)
        self.frontends = {"control": args.control_port, "generated": args.generated_port}
        self.report.update(workflow="angular19-regenerated-service-proxies", sides={
            label: {"status": "not_run", "phase": "input"} for label in SIDES})
        self.owned_ports = []

    def browser_launch_options(self):
        return BootstrapRun.browser_launch_options(self)

    def shared_runtime(self, launches, sources):
        # 复用迁移、Host 与 Chrome 生命周期。此场景无需退出会话的存储扩展。
        return BootstrapRun.shared_runtime(self, launches, sources)

    def backend_input(self):
        launches = super().backend_input()
        self.report["profileSources"].append(artifact(Path(__file__), ROOT))
        return launches

    def prepare_tree(self, workspace):
        archive = workspace / "angular.tar"
        self.command(["git", "archive", "--format=tar", f"--output={archive}", TEMPLATE, "angular"], cwd=TEMPLATE_REPO)
        _, tree = self.command(["git", "ls-tree", "-r", TEMPLATE, "angular"], cwd=TEMPLATE_REPO, log="template-git-tree.txt")
        self.git_blobs = {}
        for line in tree.splitlines():
            meta, path = line.split("\t")
            mode, kind, oid = meta.split()
            require(mode == "100644" and kind == "blob", "固定 Angular 树出现未支持的文件模式")
            self.git_blobs[path.removeprefix("angular/")] = oid
        self.report["templateArchiveSha256"] = sha256(archive)
        for label in SIDES:
            folder = workspace / label
            folder.mkdir()
            self.command(["tar", "-xf", archive, "-C", folder], cwd=workspace)
        angular = workspace / "control/angular"
        original = source_hashes(angular)
        require(original.keys() == self.git_blobs.keys(), "模板导出路径与 Git 树不符")
        for path, oid in self.git_blobs.items():
            content = (angular / path).read_bytes()
            require(hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest() == oid,
                    f"模板导出内容与 Git blob 不符 {path}")
        self.git_files = original
        write_json(self.root / "template-git-files.json", original)
        check_lock(angular / "yarn.lock")

    def prepare_tools(self, workspace):
        args = self.args
        for name in ("home", "tmp", "yarn-cache"):
            (workspace / name).mkdir()
        self.env = {
            "HOME": str(workspace / "home"), "TMPDIR": str(workspace / "tmp"),
            "PATH": f"{args.node.parent}:/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "YARN_IGNORE_PATH": "1", "npm_config_userconfig": os.devnull, "npm_config_globalconfig": os.devnull,
            "YARN_CACHE_FOLDER": str(workspace / "yarn-cache"),
        }
        self.yarn = [args.node, args.yarn, "--no-default-rc"]
        _, node = self.command([args.node, "-p", "process.version + ' ' + process.platform + '/' + process.arch"],
                               cwd=workspace, env=self.env)
        _, yarn = self.command([*self.yarn, "--version"], cwd=workspace, env=self.env)
        require(node == f"{NODE_VERSION} darwin/arm64" and yarn == YARN_VERSION,
                f"固定 Node/Yarn 版本不符 {node} / {yarn}")
        self.report["frontendToolchain"] = {
            "node": node, "yarn": yarn, "nodeExecutableSha256": sha256(args.node), "yarnScriptSha256": sha256(args.yarn),
        }

    def install(self, angular, label, record):
        check_lock(angular / "yarn.lock")
        require_absent(angular / "node_modules")
        self.command([*self.yarn, "install", "--frozen-lockfile", "--non-interactive", "--no-progress",
                      "--cache-folder", self.env["YARN_CACHE_FOLDER"]],
                     cwd=angular, env=self.env, log=f"{label}-install.log", timeout=750)
        check_lock(angular / "yarn.lock")
        expected = ANGULAR_PACKAGES | {"nswag": NSWAG}
        versions = {name: read_json(angular / "node_modules" / name / "package.json")["version"] for name in expected}
        require(versions == expected, f"实装 Angular 依赖与公开锁不符 {versions}")
        record["packages"] = versions
        record["lockSha256"] = sha256(angular / "yarn.lock")

    def swagger(self, side):
        url = side.base + SWAGGER
        self.report["swagger"] = receipt = {"requested": url, "method": "GET", "hostPid": side.pid,
                                           "databaseIdentity": side.identity}
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(url, timeout=30) as response:
            receipt.update(source=response.geturl(), status=response.status, contentType=response.headers.get_content_type())
            data = response.read()
        raw = self.root / "swagger.json"
        raw.write_bytes(data)
        receipt.update(file=raw.name, bytes=len(data), sha256=digest(data))
        receipt["operations"] = check_swagger(receipt, data, side.base, side.pid)
        return raw

    def generate(self, angular, workspace, raw, side):
        record = self.report["generation"] = {"status": "running"}
        receipt = self.report["swagger"]
        check_swagger(receipt, raw.read_bytes(), side.base, side.pid)
        target = workspace / "generated-proxy.ts"
        require_absent(target)
        record.update(targetWasAbsent=True, swaggerSha256=receipt["sha256"])
        config = read_json(angular / NSWAG_CONFIG)
        original = sha256(angular / NSWAG_CONFIG)
        config["documentGenerator"]["fromDocument"]["url"] = str(raw)
        config["codeGenerators"]["openApiToTypeScriptClient"]["output"] = str(target)
        effective = self.root / "effective.nswag"
        write_json(effective, config)
        package = angular / "node_modules/nswag"
        lock = (angular / "yarn.lock").read_text()
        stanza = re.search(r"(?m)^nswag@\^14\.2\.0:\n(?:  .*\n)+", lock)
        integrity = re.search(r"integrity sha512-(\S+)", stanza[0]) if stanza else None
        require(stanza and 'version "14.2.0"' in stanza[0] and integrity,
                "冻结锁未登记 NSwag 版本和完整性")
        cli = package / "bin/binaries/Net80/dotnet-nswag.dll"
        trace = self.root / "nswag-runtime-trace.log"
        runtime_config = cli.with_suffix(".runtimeconfig.json")
        archives = list(Path(self.env["YARN_CACHE_FOLDER"]).glob(
            f"v6/npm-nswag-{NSWAG}-*/node_modules/nswag/.yarn-tarball.tgz"))
        require(len(archives) == 1, "本轮 Yarn 缓存缺少唯一的 NSwag 归档")
        encoded = base64.b64encode(hashlib.sha512(archives[0].read_bytes()).digest()).decode("ascii")
        require(encoded == integrity[1], "实装 NSwag 的归档完整性与冻结锁不符")
        launcher = package / "bin/nswag.js"
        with tarfile.open(archives[0], "r:gz") as bundle:
            for installed in (launcher, cli, runtime_config):
                member = "package/" + installed.relative_to(package).as_posix()
                with bundle.extractfile(member) as source:
                    require(source.read() == installed.read_bytes(), f"已安装 NSwag 文件与锁定归档不符 {member}")
        record.update(version=NSWAG, templateConfigSha256=original, effectiveConfig=artifact(effective, self.root),
                      yarnLockEntry=stanza[0].strip(), tarballIntegrity="sha512-" + encoded,
                      launcher=artifact(launcher, package),
                      cli=artifact(cli, package), runtimeConfig=read_json(runtime_config)["runtimeOptions"])
        env = self.env | {"COREHOST_TRACE": "1", "COREHOST_TRACEFILE": str(trace),
                          "DOTNET_ROOT": str(self.args.nswag_dotnet.parent),
                          "DOTNET_CLI_TELEMETRY_OPTOUT": "1"}
        code, _ = self.command([self.args.nswag_dotnet, cli, "run", effective], cwd=angular / "nswag", env=env,
                               log="nswag-generate.log", timeout=90, must_pass=False)
        record["exitCode"] = code
        generated = check_new_proxy(target, code)
        require(sha256(raw) == receipt["sha256"] and sha256(effective) == record["effectiveConfig"]["sha256"],
                "生成期间的 Swagger 或生效配置发生变化")
        observed = re.findall(r"Chose FX version \[([^\]]+/shared/(Microsoft\.(?:NETCore|AspNetCore)\.App)/([^\]]+))\]",
                              trace.read_text())
        runtimes = {name: {"path": path, "version": version} for path, name, version in observed}
        record["runtime"] = runtimes
        require(runtimes.keys() == {"Microsoft.NETCore.App", "Microsoft.AspNetCore.App"}
                and all(item["version"].startswith("8.0.") for item in runtimes.values()),
                "NSwag 未实测加载两个 .NET 8 共享运行时")
        source = angular / PROXY
        old = source.read_bytes()
        new = target.read_bytes()
        retained = self.root / "generated-proxy.ts"
        shutil.copyfile(target, retained)
        changes = self.root / "service-proxies.diff"
        changes.write_text("".join(unified_diff(
            old.decode("utf-8-sig").splitlines(keepends=True), new.decode("utf-8-sig").splitlines(keepends=True),
            fromfile="template/" + PROXY, tofile="generated/" + PROXY)), encoding="utf-8")
        record.update(status="passed", generated=artifact(retained, self.root),
                      originalSha256=digest(old), identical=old == new, diff=artifact(changes, self.root))
        require(sha256(retained) == generated, "证据目录的新代理摘要不符")
        return target, generated

    def build(self, angular, label, record, generated=None):
        require(not (angular / "dist").exists(), "production 输出目录必须为空缺")
        cache = angular / ".angular"
        require(not cache.exists(), "Angular 构建缓存必须为空缺")
        if generated:
            path, content = generated
            require(sha256(path) == content, "独立生成文件在构建前发生变化")
            shutil.copyfile(path, angular / PROXY)
        actual = source_hashes(angular)
        check_lock(angular / "yarn.lock")
        record["sourceCheck"] = compare_source(self.git_files, actual, generated[1] if generated else None)
        record["sourceCheck"].update(files=len(actual), prebuildOutputAbsent=True, prebuildCacheAbsent=True)
        write_json(self.root / f"{label}-source-files.json", actual)
        require(record["sourceCheck"]["matches"], f"{label} 完整 Angular 源码与生效配置偏离固定 Git 树")
        build_log = f"{label}-build.log"
        self.command([*self.yarn, "ng", "build", "--configuration", "production"], cwd=angular, env=self.env,
                     log=build_log, timeout=300)
        inputs = (PROXY, "yarn.lock", "src/" + APP_CONFIG.lstrip("/"))
        for path in inputs:
            require(sha256(angular / path) == actual[path], f"production 构建改变源文件 {path}")
        record["postBuildSource"] = {path: sha256(angular / path) for path in inputs}
        browser = angular / "dist/browser"
        files = inventory(browser, include_app_data=True)
        manifest = self.root / f"{label}-production-files.json"
        write_json(manifest, files)
        record["production"] = {"manifest": artifact(manifest, self.root), "files": len(files["files"]),
                                "inventorySha256": files["sha256"]}
        return browser, files, record["production"]

    def sources_for_host(self, side, sources):
        from urllib.error import HTTPError, URLError

        generated = None
        try:
            self.report["phase"] = "swagger"
            raw = self.swagger(side)
            self.report["phase"] = "generation"
            if "generated" in sources:
                generated = self.generate(sources["generated"], self.workspace, raw, side)
        except (*CHECK_ERRORS, HTTPError, URLError, subprocess.TimeoutExpired) as failure:
            phase = self.report["phase"]
            self.report["contractOrGenerationError"] = {"phase": phase, "reason": self.redact(str(failure))}
            if "generation" in self.report:
                self.report["generation"]["status"] = "blocked"
            if "generated" in sources:
                self.report["sides"]["generated"].update(status="blocked", phase=phase,
                                                         reason=self.redact(str(failure)))
        outputs = {}
        for label, angular in sources.items():
            if label == "generated" and generated is None:
                continue
            record = self.report["sides"][label]
            record["phase"] = "build"
            try:
                outputs[label] = self.build(angular, label, record, generated if label == "generated" else None)
                record.update(status="ready", phase="serve")
            except (*CHECK_ERRORS, subprocess.TimeoutExpired) as failure:
                record.update(status="failed", reason=self.redact(str(failure)))
            self.save()
        if outputs:
            self.report["phase"] = "browser"
        return outputs

    def observe_browser(self, browser, frontend, host, original, files, config, label, evidence):
        try:
            browser_workflow(browser, frontend, host, files, label, evidence,
                             self.report["shared"]["databaseBeforeBrowser"], self.seed_password)
        finally:
            evidence["contextClosed"] = not browser.contexts
        require(evidence["contextClosed"], "本侧 Chrome 上下文仍存在")

    def execute(self):
        import pymssql
        from playwright.sync_api import Error

        try:
            require(all(available(port) for port in (self.args.host_port, *self.frontends.values())),
                    "本轮前后端环回端口已被占用")
            self.report["phase"] = "prepared"
            launches = self.backend_input()
            with TemporaryDirectory(prefix="proxy01-", dir=self.root.parent) as temp:
                self.workspace = Path(temp)
                self.report["workspace"] = temp
                self.report["phase"] = "template"
                self.prepare_tree(self.workspace)
                self.prepare_tools(self.workspace)
                self.report["phase"] = "install"
                sources = {}
                for label, record in self.report["sides"].items():
                    angular = self.workspace / label / "angular"
                    record["phase"] = "install"
                    self.save()
                    try:
                        self.install(angular, label, record)
                        sources[label] = angular
                    except (*CHECK_ERRORS, subprocess.TimeoutExpired) as failure:
                        record.update(status="blocked", phase="install", reason=self.redact(str(failure)))
                    self.save()
                if sources:
                    self.report["phase"] = "shared"
                    self.build_observer()
                    with self.dedicated_sql():
                        self.shared_runtime(launches, sources)
                    require(self.report["sqlResource"]["databaseBeforeRemoval"] ==
                            [{"name": self.report["shared"]["database"]}], "专用实例应只包含本轮测试库")
            require(verify_prepared(self.prepared, self.args.report_sha256, only_release="r5")["r5"] == launches,
                    "本轮执行后封存 R5 入口改变")
            self.report["sealedOutputsUnchanged"] = True
        except (Error, pymssql.Error, *CHECK_ERRORS, subprocess.TimeoutExpired) as failure:
            self.report["inputError"] = {"phase": self.report["phase"],
                                         "reason": type(failure).__name__ if isinstance(failure, Error)
                                         else self.redact(str(failure))}
        finally:
            try:
                self.cleanup()
            except CHECK_ERRORS as failure:
                self.report["cleanupError"] = self.redact(str(failure))
            remaining = "workspace" in self.report and Path(self.report["workspace"]).exists()
            self.report["cleanup"]["templateWorkspaceRemoved"] = not remaining
            both = all(row["status"] == "passed" for row in self.report["sides"].values())
            if both:
                self.report["businessEquivalent"] = comparable(self.report)
            failed = any(row["status"] == "failed" for row in self.report["sides"].values())
            problems = any(key in self.report for key in ("inputError", "cleanupError", "contractOrGenerationError"))
            passed = both and self.report.get("businessEquivalent") and not (remaining or problems)
            self.report.update(status="passed" if passed else "failed" if failed or both else "blocked",
                               exitCode=0 if passed else 1)
            if passed:
                self.report["phase"] = "complete"
            self.save()
        print(f"{self.report['status']} · {self.root / 'report.json'}")
        return self.report["exitCode"]


def comparable(report):
    fields = ("keyword", "totalCount", "items", "userNameCells", "paginatorTotal")
    return all(
        all(report["sides"]["control"]["observation"]["phases"][phase][field]
            == report["sides"]["generated"]["observation"]["phases"][phase][field] for field in fields)
        for phase in ("empty", "admin")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "prepared", "chrome", "node", "yarn", "nswag-dotnet"):
        parser.add_argument(f"--{name}", type=lambda value: Path(value).resolve(), required=True)
    for name in ("host-port", "control-port", "generated-port"):
        parser.add_argument(f"--{name}", type=int, required=True)
    parser.add_argument("--report-sha256", required=True)
    args = parser.parse_args()
    ports = (args.host_port, args.control_port, args.generated_port)
    if len(set(ports)) != 3 or not all(1024 <= port <= 65535 for port in ports):
        parser.error("需要三个不同的非系统环回端口")
    inputs = (args.prepared, args.chrome, args.node, args.yarn, args.nswag_dotnet, TEMPLATE_REPO)
    if args.output.exists() or args.output.is_symlink() or any(args.output.is_relative_to(path) for path in inputs):
        parser.error("证据目录必须尚不存在且位于固定输入目录之外")
    args.public_port, args.pair_port = args.control_port, args.generated_port
    args.test_browser = True
    return ProxyRun(args).execute()


if __name__ == "__main__":
    raise SystemExit(main())
