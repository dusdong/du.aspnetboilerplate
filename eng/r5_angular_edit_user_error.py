#!/usr/bin/env python3
"""以公开锁 production 和专用 R5 SQL 库验证编辑用户重名后的恢复。"""

import argparse
from contextlib import contextmanager
from functools import partial
from http.server import ThreadingHTTPServer
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic
from urllib.parse import urlsplit

from r3_template_browser import APP_CONFIG, USERS, browser_session, keyword_for, matches
from r3_template_runtime import SpaHandler, available, inventory
from r3_web_host import artifact, write_json
from r5_angular_anonymous_bootstrap import PACKAGES, file_rows, manifest_digest
from r5_angular_prepare import ANGULAR_PACKAGES, NODE_VERSION, YARN_VERSION, command
from r5_angular_role_edit import (
    GET, PUT, ROLES, AngularRun, BrowserTraffic, browser_result, check_user, role_state, serve_copy,
)
from r5_angular_user_dialog_lifecycle import SAVED, TOAST_OBSERVER, TOAST_TAG
from r5_angular_user_error_candidate import REPO, git, source_inventory
from r5_angular_user_error_fixture import archive_identity
from r5_angular_user_error_recovery import ERROR_POPUP, english_message
from r5_template_role_prepare import verify_prepared
from r5_template_role_update import (
    APP, CHECK_ERRORS, RUNTIME, SDK, SEED_FIELDS, LiveRun, LiveSide, check_fields, check_sql, fields, result,
)
from verify import ROOT, VerificationError, read_json, require, sha256

WORKFLOW = "angular19-edit-user-error-recovery"
BASE = "048cb5401a409979f5ac2fca532a486a61b66ec8"
CHROME = "158.0.8127.88"
EDIT = "src/app/users/edit-user/edit-user-dialog.component.ts"
CONTROL = fields("durecoverycontrol", "Control", "User", True)
RETRY = "durecoveryrenamed"
CANCEL_TARGET = fields("ducanceltarget", "Cancel", "Target", True)
CANCEL_CONTROL = fields("ducancelcontrol", "Cancel", "Control", True)


def template_identity(tree):
    require(re.fullmatch(r"[0-9a-f]{40}", tree) and git("cat-file", "-t", tree).strip() == b"tree",
            "验收输入须为完整模板 Git 树")
    changes = git("diff", "--name-status", "--no-renames", BASE, tree).decode().splitlines()
    angular = {}
    files = {}
    for entry in git("ls-tree", "-r", "-z", tree).split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.decode().split("\t", 1)
        mode, kind, digest = metadata.split()
        files[path] = {"mode": mode, "kind": kind, "object": digest}
        if path.startswith("angular/"):
            require(mode == "100644" and kind == "blob", f"Angular 输入文件类型不符 {path}")
            angular[path.removeprefix("angular/")] = digest
    return {"baseCommit": BASE, "tree": tree, "files": files, "changes": changes}, angular


def build_identity(root, blobs):
    angular = root / "angular"
    actual_sources = source_inventory(angular, blobs, "public", built=True)
    packages = {name: read_json(angular / "node_modules" / name / "package.json")["version"]
                for name in ANGULAR_PACKAGES}
    require(packages == ANGULAR_PACKAGES, "Angular 实装版本不符")
    npm = archive_identity(angular, root / "archives", "public")
    browser = angular / "dist/browser"
    rows = file_rows(browser)
    stats = angular / "dist/stats.json"
    chunks = {}
    for output, metadata in read_json(stats)["outputs"].items():
        name = Path(output).name
        contribution = metadata.get("inputs", {}).get(EDIT, {}).get("bytesInOutput", 0)
        if name.endswith(".js") and contribution:
            require(name.startswith("chunk-") and rows[name][0] == metadata["bytes"], "Users 脚本与构建统计不符")
            chunks[name] = {"bytesInOutput": contribution, "sha256": rows[name][1]}
    require(len(chunks) == 1, "构建须有一份包含编辑组件的 Users 懒加载脚本")
    return browser, {"sha256": manifest_digest(rows), "files": {path: row[1] for path, row in rows.items()}}, {
        "source": actual_sources, "packages": packages, "npm": npm, "stats": artifact(stats, root), "chunks": chunks,
    }


def prepare(args):
    root = args.output
    root.mkdir(mode=0o700)
    report = {"workflow": WORKFLOW, "status": "failed", "commands": {}}
    try:
        template, blobs = template_identity(args.tree)
        write_json(root / "template-tree.json", template)
        report["template"] = artifact(root / "template-tree.json", root)
        archive = root / "angular-source.tar"
        report["tree"] = args.tree
        (root / "archives").mkdir()
        for name, (version_, *_rest) in PACKAGES.items():
            filename = f"{name}-{version_}.tgz"
            shutil.copyfile(args.archives / filename, root / "archives" / filename)
        for name in ("home", "tmp", "cache"):
            (root / name).mkdir()
        env = {"HOME": str(root / "home"), "TMPDIR": str(root / "tmp"),
               "PATH": f"{args.node.parent}:/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8",
               "YARN_IGNORE_PATH": "1", "npm_config_userconfig": os.devnull,
               "npm_config_globalconfig": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        command(report, root, "archive", ["git", "archive", "--format=tar", f"--output={archive}", args.tree, "angular"],
                REPO, env)
        report["sourceArchive"] = artifact(archive, root)
        command(report, root, "extract", ["tar", "-xf", archive, "-C", root], root, env)
        angular = root / "angular"
        before = source_inventory(angular, blobs, "public")
        yarn = [args.node, args.yarn, "--no-default-rc"]
        for label, argv, expected in (
                ("node", [args.node, "-p", "process.version + ' ' + process.platform + '/' + process.arch"],
                 f"{NODE_VERSION} darwin/arm64"), ("yarn", [*yarn, "--version"], YARN_VERSION)):
            log = command(report, root, label, argv, angular, env)
            require(log.read_text().strip() == expected, f"{label} 实际工具版本不符")
        command(report, root, "install", [*yarn, "install", "--frozen-lockfile", "--non-interactive",
                                         "--no-progress", "--cache-folder", args.cache or root / "cache"], angular, env)
        require(before == source_inventory(angular, blobs, "public"), "冻结安装改变候选源码")
        archive_identity(angular, root / "archives", "public")
        command(report, root, "build", [*yarn, "ng", "build", "--configuration", "production", "--stats-json"],
                angular, env)
        _, files, identity = build_identity(root, blobs)
        require(identity["source"] == before, "生产构建改变候选源码")
        write_json(root / "production-files.json", files)
        report.update(status="passed", production=artifact(root / "production-files.json", root), input=identity)
    except CHECK_ERRORS as failure:
        report["reason"] = str(failure)
    finally:
        write_json(root / "report.json", report)
    print(f"{report['status']} · {root / 'report.json'}", flush=True)
    return int(report["status"] != "passed")


def candidate(report_path, digest):
    require(sha256(report_path) == digest, "前端准备报告摘要不符")
    record = read_json(report_path)
    require(record["workflow"] == WORKFLOW and record["status"] == "passed", "前端准备未通过")
    require(all(record["commands"][stage]["exitCode"] == 0
                for stage in ("archive", "extract", "node", "yarn", "install", "build")), "缺少通过的构建回执")
    root = report_path.parent
    template, blobs = template_identity(record["tree"])
    require(template == read_json(root / "template-tree.json")
            and artifact(root / "template-tree.json", root) == record["template"]
            and artifact(root / "angular-source.tar", root) == record["sourceArchive"], "前端模板实物与准备报告不符")
    browser, files, identity = build_identity(root, blobs)
    manifest = root / "production-files.json"
    require(artifact(manifest, root) == record["production"] and files == read_json(manifest)
            and identity == record["input"], "production 实物与准备报告不符")
    return browser, files, identity


FORM = "modal-container form:has(input[name=userName]):not(:has(input[name=password]))"
FORM_SAMPLE = """original => {
    const current = document.querySelector('modal-container form:has(input[name=userName]):not(:has(input[name=password]))');
    const dialog = current?.closest('.modal-dialog');
    const modal = current?.closest('modal-container.show');
    const visible = element => element?.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
    if (!modal || !dialog || !visible(current)) return false;
    dialog.getBoundingClientRect();
    if ([...modal.getAnimations(), ...dialog.getAnimations()]
        .some(animation => animation.pending || animation.playState === 'running')) return false;
    const required = ['name', 'surname', 'userName', 'emailAddress'];
    if (!current.classList.contains('ng-valid') ||
        required.some(name => !current.querySelector(`input[name="${name}"][required].ng-valid`))) return false;

    const form = original ?? current;
    const fields = Object.fromEntries(required.map(name => [name, form.elements.namedItem(name)?.value ?? null]));
    fields.isActive = form.elements.namedItem('isActive')?.checked ?? null;
    const footer = form.querySelector('abp-modal-footer');
    const button = type => {
        const element = footer?.querySelector(`button[type="${type}"]`);
        return {label: visible(element) ? element.innerText.trim() : null,
                disabled: element?.matches(':disabled') ?? null};
    };
    const options = Array.from(form.querySelectorAll('input[id^="role_"][type=checkbox]'), box => ({
        name: box.labels[0]?.textContent.trim(), checked: box.checked
    }));
    return {sameForm: form === current, connected: form.isConnected,
            readiness: {modalShown: true, dialogAnimating: false, formStatus: 'valid',
                        registeredRequiredControls: required.length},
            fields, options, save: button('submit'), cancel: button('button'),
            activeTab: form.querySelector('tabset .nav-link.active')?.innerText.trim()};
}"""


def check_sample(sample, values, names, selected, *, pending=False):
    check_fields(sample, {"sameForm": True, "connected": True, "fields": values})
    check_fields(sample["save"], {"label": "Save", "disabled": pending})
    check_fields(sample["cancel"], {"label": "Cancel", "disabled": pending})
    role_state(sample["options"], names, [selected])


def check_put_pair(first, second, user_id, role, old, retry):
    require(first.keys() == second.keys(), "两次 PUT 的字段集合不同")
    changed = sorted(key for key in first if first[key] != second[key])
    require(changed == ["userName"], f"两次 PUT 须仅更改用户名，实际变化 {changed}")
    for payload, name in ((first, old), (second, retry)):
        check_fields(payload, {"id": user_id, "roleNames": [role], "userName": name})
    return changed


def check_sql_continuity(samples):
    before, failed, final = (samples[key] for key in ("before", "conflict", "final"))
    require(before["target"] == failed["target"], "重名失败改变了目标用户或直接角色")
    require(before["control"] == failed["control"] == final["control"], "对照用户或直接角色改变")
    require(before["tenantUsers"] == failed["tenantUsers"] == final["tenantUsers"], "租户用户 ID 或软删除状态改变")


def check_final_state(samples, expected, identity):
    check_sql_continuity(samples)
    check_sql(samples["final"]["target"], expected, identity)


def check_filtered_result(call, binding, values):
    require(keyword_for(call["request"]["url"]) == [values["emailAddress"]], "列表筛选未保持目标邮箱")
    payload = browser_result(call, binding, "GET")
    check_fields(payload, {"totalCount": 1})
    require(len(payload["items"]) == 1, "邮箱筛选响应并非唯一行")
    row, = payload["items"]
    check_fields(row, {"id": binding["expected"]["id"], "userName": values["userName"],
                       "fullName": f"{values['name']} {values['surname']}", "emailAddress": values["emailAddress"]})
    return row


def check_cancel(life, expected, role_b, duplicate, catalog, identity):
    calls = life["fromFirstOpen"]
    require(len(calls["put"]) == 1, "首次打开至重开须恰有一笔 PUT")
    failed, = calls["put"]
    check_fields(failed["request"]["json"], {"id": expected["id"], "userName": duplicate,
                                             "roleNames": [role_b["normalizedName"]]})
    check_conflict(failed, life["binding"], english_message().format(duplicate))
    require(not life["toasts"] and not life["unexpectedWrites"], "取消路径发生额外写入或保存成功提示")
    require(len(calls["get"]) == len(calls["roles"]) == 2, "取消前后的详情及角色请求须分别独立")
    initial, reopened = calls["get"]
    for detail in (initial, reopened):
        check_fields(detail["request"], {"query": {"Id": [str(expected["id"])]}})
    require(initial["request"]["id"] != reopened["request"]["id"]
            and reopened == life["reopen"]["get"][0], "重开须使用新发的详情请求")
    check_user(browser_result(reopened, life["binding"], "GET"), expected)
    samples, sql = life["samples"], life["sql"]
    values = expected["fields"]
    check_sample(samples["recoveredFirstReady"], values | {"userName": duplicate}, catalog, role_b["name"])
    check_sample(samples["reopen"], values, catalog, expected["roles"][0]["name"])
    action = life["cancel"]
    lists = [life["initialList"], *calls["list"]]
    for call in lists:
        check_filtered_result(call, life["binding"], values)
    require(any(call["responseSequence"] == action["listResponseSequence"] < action["listSampled"]
                for call in lists), "当前行须关联采样前原邮箱筛选的真实响应")
    check_fields(action, {"clicks": [{"trusted": True}], "originalConnected": False,
                          "distinctReopenedForm": True, "visibleRowCount": 1,
                          "keyword": values["emailAddress"], "rowId": expected["id"],
                          "displayedRow": [values["userName"], f"{values['name']} {values['surname']}",
                                           values["emailAddress"]]})
    pending = samples["conflictPending"]
    require(initial["request"]["sequence"] < pending["requestSequence"] == failed["request"]["sequence"]
            < pending["sampled"] < pending["released"] < failed["responseSequence"]
            < life["error"]["sampled"] < life["error"]["dismissed"] < samples["recoveredFirstReady"]["sampled"]
            < sql["conflict"]["sampled"] < action["clickStarted"] < action["closed"]
            < action["listSampled"] < reopened["request"]["sequence"] < reopened["responseSequence"]
            < samples["reopen"]["sampled"] < sql["final"]["sampled"]
            and sql["before"]["sampled"] < initial["request"]["sequence"], "取消路径的页面、HTTP 和 SQL 时序不符")
    check_final_state(sql, expected, identity)
    require(sql["before"]["target"] == sql["final"]["target"], "取消后目标 SQL 原值或直接角色关联改变")


def check_conflict(call, expected, message):
    request = call["request"]
    url = urlsplit(request["url"])
    check_fields(request, {"method": "PUT", "authMatchesSearch": True,
                           "tenant": str(expected["expected"]["tenantId"])})
    require((f"{url.scheme}://{url.netloc}", url.path) == (expected["host"], PUT)
            and call.get("responseUrl") == request.get("wireUrl") and call.get("cors") == expected["frontend"],
            "重名 PUT 的 Host、响应地址或 CORS 不符")
    require(call.get("error") is None, "重名 PUT 缺少完整响应")
    check_fields(call, {"status": 500, "contentType": "application/json"})
    payload = call["body"]
    check_fields(payload, {"__abp": True, "success": False, "unAuthorizedRequest": False, "result": None})
    check_fields(payload["error"], {"message": message, "details": None, "validationErrors": None})


class EditTraffic(BrowserTraffic):
    def __init__(self, page, host, frontend, user_id, redact, chunk, life):
        super().__init__(page, host, frontend, user_id, redact)
        self.page, self.life, self.chunk = page, life, chunk
        self.expected_update = None
        self.paused = None
        page.on("console", self.on_console)
        page.on("pageerror", lambda error: life["pageErrors"].append(redact(str(error))))
        page.route(lambda url: urlsplit(url).path in (APP + "User/Create", APP + "User/Delete"), self.reject_write)

    def on_console(self, message):
        if message.type == "debug" and message.text == f"{TOAST_TAG} {SAVED}":
            self.life["toasts"].append({"message": SAVED, "sequence": next(self.network_order)})

    def tag(self, route):
        request = route.request
        path = urlsplit(request.url)
        if path.path != PUT or request.method == "OPTIONS":
            super().tag(route)
            return
        expected = self.expected_update
        self.expected_update = None
        body = json.loads(request.post_data or "null")
        if (expected and self.paused is None and request.method == "PUT"
                and (f"{path.scheme}://{path.netloc}" == self.host) and isinstance(body, dict)
                and all(body.get(key) == value for key, value in expected.items())
                and not {"password", "confirmPassword"} & body.keys()):
            self.paused = route, request, monotonic()
            return
        self.reject_write(route)

    def reject_write(self, route):
        if route.request.method == "OPTIONS":
            route.continue_()
            return
        self.life["unexpectedWrites"].append({"method": route.request.method, "url": route.request.url})
        route.abort()

    def guard_writes(self, route):
        if route.request.method in ("GET", "HEAD", "OPTIONS"):
            route.fallback()
        else:
            self.reject_write(route)

    def on_response(self, response):
        super().on_response(response)
        if matches(response, self.frontend, "/" + self.chunk):
            self.life.setdefault("chunkResponses", []).append(response)

    def submit(self, save, expected, capture):
        self.expected_update = expected
        save.click(timeout=4000)
        self.wait(lambda: self.paused is not None, "没有收到由保存提交的合法 PUT")
        route, request, started = self.paused
        released = False
        try:
            # 保持原请求暂停，让点击调度的 zoneless 渲染运行。等待不依赖按钮状态。
            self.page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
            pending = capture(self.original_request[request][1])
            require(request not in self.responses and monotonic() - started < 5,
                    "页脚采样时没有待放行的本次真实 PUT")
            pending["released"] = next(self.network_order)
            super().tag(route)
            released = True
        finally:
            if not released:
                route.abort()
            self.paused = None
        self.wait(lambda: request in self.finished, "真实 PUT 未取得完整回执", seconds=18)
        return request

    def wait(self, condition, error, *, seconds=5):
        deadline = monotonic() + seconds
        while monotonic() < deadline:
            if condition():
                return
            self.page.wait_for_timeout(25)
        raise VerificationError(error)

    def wait_for_lists(self, start):
        self.wait(lambda: all(request in self.finished for request in self.requests[start:]
                              if urlsplit(request.url).path == USERS), "原邮箱筛选列表回执未完成")

    def read(self, start, stop=None):
        observed = super().read(start, stop)
        put_requests = [request for request in self.requests[start:stop] if request.method == "PUT"]
        for request, row in zip(put_requests, observed["put"], strict=True):
            if request in self.responses:
                response, _ = self.responses[request]
                row["contentType"] = (response.header_value("content-type") or "").split(";", 1)[0].lower()
        return observed


class EditSide(LiveSide):
    control_fields = CONTROL
    retry_name = RETRY

    def seed_business(self):
        super().seed_business()
        evidence = self.record["seed"]
        control = self.control_fields
        remaining = self.db.query(self.name, """
SELECT Id AS id FROM dbo.AbpUsers
WHERE TenantId = %s AND (NormalizedUserName IN (%s, %s) OR NormalizedEmailAddress = %s)
""", (self.tenant_id, control["userName"].upper(), self.retry_name and self.retry_name.upper(),
      control["emailAddress"].upper()))
        require(remaining == [], "对照账号的用户名、邮箱或重试名在本轮库已占用")
        # 仅准备阶段使用 API 写入。编辑阶段的 PUT 均由页面点击发出。
        password = "DuA!" + os.urandom(12).hex()
        self.run.secrets.append(password)
        evidence["controlCreate"] = self.http(APP + "User/Create",
                                              body=control | {"roleNames": [], "password": password})[0]
        created = result(evidence["controlCreate"])
        self.control_id = created["id"]
        check_fields(created, control | {"roleNames": []})
        require(len({self.admin_id, self.user_id, self.control_id}) == 3, "对照用户 ID 重复")
        self.record["setupWrites"] = {"roleCreate": 2, "userCreate": 2, "userUpdate": 0}

    def read_state(self, label, values, role):
        state = self.life["sql"][label] = {"target": self.sql()}
        state["control"] = self.db.snapshot(self.name, self.tenant_id, self.control_id,
                                            [item["id"] for item in self.roles.values()])
        state["tenantUsers"] = self.db.query(self.name, """
SELECT Id AS id, IsDeleted AS isDeleted FROM dbo.AbpUsers WHERE TenantId = %s ORDER BY Id
""", (self.tenant_id,))
        state["emailOwners"] = self.db.query(self.name, """
SELECT Id AS id FROM dbo.AbpUsers WHERE TenantId = %s AND NormalizedEmailAddress = %s ORDER BY Id
""", (self.tenant_id, self.seed_fields["emailAddress"].upper()))
        state["sampled"] = next(self.traffic.network_order)
        check_sql(state["target"], self.expected(values, role), self.identity)
        expected_control = self.expected(self.control_fields, None) | {
            "id": self.control_id, "creationTime": state["control"]["users"][0]["creationTime"]}
        check_sql(state["control"], expected_control, self.identity)
        require(state["emailOwners"] == [{"id": self.user_id}], "目标完整邮箱在租户内不唯一")
        require({self.admin_id, self.user_id, self.control_id} <= {row["id"] for row in state["tenantUsers"]},
                "租户用户 ID 集合缺少本轮账号")
        return state

    def on_page(self, page, browser):
        # 使用模板语言菜单写入的同一 Cookie，使实际 Host 返回固定英语资源。
        page.context.add_cookies([{"name": "Abp.Localization.CultureName", "value": "en", "url": self.frontend}])
        cdp = browser.new_browser_cdp_session()
        processes = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
        cdp.detach()
        self.record["browserSession"]["pid"], = [item["id"] for item in processes if item["type"] == "browser"]
        chunk, = self.run.input["chunks"]
        self.traffic = EditTraffic(page, self.base, self.frontend, self.user_id, self.run.redact, chunk, self.life)

    @contextmanager
    def browser(self, driver, frontend_port):
        self.frontend = f"http://127.0.0.1:{frontend_port}"
        runtime = {"host": self.base, "frontend": self.frontend, "chrome": str(self.run.args.chrome)}
        self.record["addresses"] = runtime
        self.life = self.record["edit"] = {
            "sql": {}, "samples": {}, "toasts": [], "pageErrors": [], "unexpectedWrites": [],
        }
        evidence = self.record["browserSession"] = {}
        starts = self.db.successful_logins(self.name, self.seed)
        with TemporaryDirectory(prefix="angular-", dir=self.root) as temporary:
            output = Path(temporary) / "browser"
            files, overrides = serve_copy(self.run.original, self.run.files, output, self.frontend, self.base)
            manifest = self.root / "angular-served-files.json"
            write_json(manifest, files)
            self.record["frontend"] = {"manifest": artifact(manifest, self.root), "configChanges": overrides}
            require(available(frontend_port), "前端环回端口已被使用")
            with ThreadingHTTPServer(("127.0.0.1", frontend_port), partial(SpaHandler, directory=str(output))) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with browser_session(runtime, output, self.seed, self.admin_password, evidence,
                                         driver=driver, on_page=self.on_page, searches={}) as (self.page, self.rows):
                        observed = self.db.successful_logins(self.name, self.seed)
                        evidence["loginRows"] = {"before": starts, "after": observed}
                        require(observed[:-1] == starts and len(observed) == len(starts) + 1
                                and self.db.identify(self.name) == self.identity,
                                "浏览器登录未在当前专用库新增唯一成功记录")
                        require(evidence["browser"]["version"] == CHROME, "Chrome 实际进程版本不符")
                        responses = self.life.pop("chunkResponses", [])
                        actual = evidence["actualUsersScripts"] = []
                        chunk = self.traffic.chunk
                        require(len(responses) == 1, "Chrome 未实收唯一的本轮 Users 脚本")
                        response, = responses
                        received = self.root / chunk
                        received.write_bytes(response.body())
                        actual.append({"url": response.url, "status": response.status,
                                       **artifact(received, self.root)})
                        require(response.status == 200 and actual[0]["sha256"] == files["files"][chunk],
                                "Chrome 实收 Users 脚本与 production 清单不同")
                        try:
                            yield
                        finally:
                            self.life.pop("chunkResponses", None)
                        require(inventory(output, include_app_data=True) == files, "现场服务副本运行期间改变")
                finally:
                    self.life.pop("chunkResponses", None)
                    server.shutdown()
                    thread.join()

    def sample(self, label, original=None):
        handle = self.page.wait_for_function(FORM_SAMPLE, arg=original, timeout=4000)
        try:
            snap = handle.json_value()
        finally:
            handle.dispose()
        snap["sampled"] = next(self.traffic.network_order)
        self.life["samples"][label] = snap
        return snap

    def bind_exchange(self, call, *, complete=True):
        proof = call["connection"] = {}
        self.bind(call, proof, complete)
        require([row["status"] for row in proof["events"] if row["kind"] == "response"] == [call["status"]],
                "业务观测与浏览器状态不属同一请求")

    def get_list(self, call, values, *, rows=None):
        from playwright.sync_api import expect

        expected = check_filtered_result(call, self.life["binding"], values)
        if rows is None:
            rows = self.rows
        expect(rows).to_have_count(1)
        cells = rows.locator("td")
        for index, text in enumerate((expected["userName"], expected["fullName"], expected["emailAddress"])):
            expect(cells.nth(index)).to_have_text(text)
        call["displayedRow"] = [item.strip() for item in cells.all_text_contents()[:3]]
        return expected

    def open_editor(self, label, expected, *, edit_button=None, allow_list=False):
        start = len(self.traffic.requests)
        if edit_button is None:
            edit_button = self.rows.locator("button:has(.fa-pencil-alt)")
        with self.page.expect_response(lambda response: matches(response, self.base, ROLES)) as roles_response:
            edit_button.click()
        self.traffic.wait(lambda: roles_response.value.request in self.traffic.finished, "角色加载回执未完成")
        observations = self.life[label] = self.traffic.read(start)
        require(len(observations["get"]) == len(observations["roles"]) == 1
                and not observations["put"] and (allow_list or not observations["list"]),
                "编辑弹窗须发出本次独立的详情和角色请求")
        detail, = observations["get"]
        roles, = observations["roles"]
        require(detail["request"]["sequence"] < detail["responseSequence"] < roles["request"]["sequence"],
                "详情和角色加载次序不符")
        check_fields(detail["request"], {"query": {"Id": [str(self.user_id)]}})
        check_user(browser_result(detail, self.life["binding"], "GET"), expected)
        self.bind_exchange(detail)
        catalog = browser_result(roles, self.life["binding"], "GET")["items"]
        require(len(catalog) == len({role["name"] for role in catalog})
                and all(item in [{key: role[key] for key in item} for role in catalog] for item in self.roles.values()),
                "实际角色目录缺少本轮测试角色或存在重名")
        names = [role["name"] for role in catalog]
        self.page.locator(FORM + ' input[id^="role_"]').last.wait_for(state="attached")
        snap = self.sample(label)
        check_sample(snap, expected["fields"], names, expected["roles"][0]["name"])
        return detail, names

    def exercise(self):
        from playwright.sync_api import expect

        page, traffic, life = self.page, self.traffic, self.life
        values = self.seed_fields
        expected = self.expected(values, "A")
        email = values["emailAddress"]
        life["binding"] = {"expected": expected, "host": self.base, "frontend": self.frontend}
        self.read_state("before", values, "A")
        life["language"] = page.evaluate("abp.localization.currentLanguage.name")
        require(life["language"] == "en", f"Users 页面实际语言为 {life['language']!r}")
        page.evaluate(TOAST_OBSERVER, {"tag": TOAST_TAG, "messages": [SAVED]})
        start = len(traffic.requests)
        keyword = page.locator("input[name=keyword]")
        keyword.fill(email)
        with page.expect_response(lambda response: matches(response, self.base, USERS)
                                  and keyword_for(response.url) == [email]) as searched:
            keyword.press("Enter")
        traffic.wait(lambda: searched.value.request in traffic.finished, "初次邮箱筛选回执未完成")
        traffic.search_auth = searched.value.request.header_value("authorization")
        require(traffic.search_auth and traffic.search_auth.startswith("Bearer "), "筛选请求缺少会话授权")
        first_search, = traffic.read(start)["list"]
        life["initialList"] = first_search
        self.get_list(first_search, values)
        cancelling = self.run.args.after_error == "cancel"
        if cancelling:
            page.route(lambda url: urlsplit(url).path.startswith(APP) and urlsplit(url).path != PUT,
                       traffic.guard_writes)
        open_start = len(traffic.requests)
        initial, names = self.open_editor("initial", expected, allow_list=cancelling)
        form = page.locator(FORM)
        original = form.element_handle()
        require(original is not None, "缺少可持有的原编辑表单")
        username = form.locator("input[name=userName]")
        tab = form.locator("tabset .nav-link")
        save = form.locator("abp-modal-footer button[type=submit]")
        popup = page.locator(ERROR_POPUP)
        a, b = self.roles["A"]["name"], self.roles["B"]["name"]
        role_names = [self.roles["B"]["normalizedName"]]
        duplicate = self.control_fields["userName"]
        conflict = values | {"userName": duplicate}
        message = english_message().format(duplicate)
        try:
            username.fill(conflict["userName"])
            tab.nth(1).click()
            for role in (a, b):
                form.locator('label[for^="role_"]').filter(has_text=re.compile(rf"^\s*{re.escape(role)}\s*$")).click()
            ready = self.sample("beforeConflict", original)
            check_sample(ready, conflict, names, b)
            require(popup.count() == 0 and not life["toasts"], "提交前已有可见错误或成功通知")
            edit_start = len(traffic.requests)
            life["edits"] = traffic.read(edit_start)

            def capture_pending(label, values, request_sequence):
                snap = self.sample(label, original)
                snap["requestSequence"] = request_sequence
                check_sample(snap, values, names, b, pending=True)
                return snap

            first = traffic.submit(save, conflict | {"id": self.user_id, "roleNames": role_names},
                                   partial(capture_pending, "conflictPending", conflict))
            life["edits"] = traffic.read(edit_start)
            failure, = life["edits"]["put"]
            check_conflict(failure, life["binding"], message)
            self.bind_exchange(failure, complete=False)
            popup.wait_for(state="visible", timeout=5000)
            life["error"] = {"message": popup.locator(".swal2-title").inner_text().strip(),
                             "icon": popup.locator(".swal2-icon.swal2-error:visible").count() == 1,
                             "sampled": next(traffic.network_order)}
            check_fields(life["error"], {"message": message, "icon": True})
            popup.locator("button.swal2-confirm:visible").click()
            popup.wait_for(state="hidden", timeout=5000)
            life["error"]["dismissed"] = next(traffic.network_order)
            # 就绪只看可见性、动画及 Angular 表单绑定。返回首份样本后才判定页脚。
            recovered = self.sample("recoveredFirstReady", original)
            check_sample(recovered, conflict, names, b)
            check_fields(recovered, {"activeTab": ready["activeTab"]})
            self.read_state("conflict", values, "A")
            require(life["sql"]["before"] | {"sampled": life["sql"]["conflict"]["sampled"]} == life["sql"]["conflict"],
                    "重名拒绝后 SQL 状态已改变")
            if cancelling:
                require(not life["toasts"] and not life["unexpectedWrites"], "重名失败后发生意外写入或成功通知")
                self.cancel(form, original, keyword, initial, failure, open_start, names)
                return
            require(traffic.requests[edit_start:] == [first] and not life["toasts"],
                    "重名失败后发生额外请求、列表刷新或成功通知")
            retry = values | {"userName": self.retry_name}
            tab.first.click()
            username.fill(self.retry_name)
            require(traffic.requests[edit_start:] == [first] and not life["toasts"],
                    "只改用户名已触发额外请求或成功通知")
            life["retryNameEntered"] = next(traffic.network_order)
            retry_start = len(traffic.requests)
            second = traffic.submit(save, retry | {"id": self.user_id, "roleNames": role_names},
                                    partial(capture_pending, "retryPending", retry))
            traffic.wait(lambda: any(request in traffic.finished and urlsplit(request.url).path == USERS
                                     for request in traffic.requests[retry_start:]),
                         "保存成功后没有自动刷新的列表回执", seconds=12)
            life["edits"] = traffic.read(edit_start)
            life["edits"]["put"][0]["connection"] = failure["connection"]
            require(len(life["edits"]["put"]) == 2 and len(life["edits"]["list"]) == 1
                    and not life["edits"]["get"] and not life["edits"]["roles"]
                    and traffic.requests[edit_start:retry_start] == [first]
                    and traffic.requests[retry_start] == second, "编辑阶段须仅两笔 PUT 与一次保存后自动列表请求")
            _, success = life["edits"]["put"]
            refreshed, = life["edits"]["list"]
            expected = self.expected(retry, "B")
            check_user(browser_result(success, life["binding"], "PUT"), expected)
            self.bind_exchange(success)
            life["changedPutKeys"] = check_put_pair(failure["request"]["json"], success["request"]["json"],
                                                   self.user_id, role_names[0], duplicate, self.retry_name)
            require(life["retryNameEntered"] < success["request"]["sequence"] < success["responseSequence"]
                    < refreshed["request"]["sequence"], "列表刷新未归属本次保存成功")
            for label, call in (("conflictPending", failure), ("retryPending", success)):
                snap = life["samples"][label]
                require(snap["requestSequence"] == call["request"]["sequence"]
                        < snap["sampled"] < snap["released"] < call["responseSequence"],
                        "待完成采样与本次实际 PUT 时序不符")
            self.get_list(refreshed, retry)
            expect(form).to_have_count(0)
            life["closed"] = True
            traffic.wait(lambda: bool(life["toasts"]), "缺少真实保存成功提示")
            detail, reopened_names = self.open_editor("reopen", expected)
            require(names == reopened_names and refreshed["responseSequence"] < detail["request"]["sequence"]
                    and keyword.input_value() == email, "重开未使用自动刷新出的同一邮箱结果行")
            self.read_state("final", retry, "B")
            check_final_state(life["sql"], expected, self.identity)
            toast, = life["toasts"]
            require(success["responseSequence"] < toast["sequence"] < life["sql"]["final"]["sampled"],
                    "成功提示不属于本次重试")
            require(len(traffic.read(edit_start)["put"]) == 2 and not life["unexpectedWrites"]
                    and not life["pageErrors"] and page.url == self.frontend + "/app/users", "现场出现额外写入、错误或导航")
        finally:
            original.dispose()

    def cancel(self, form, original, keyword, initial, failure, open_start, names):
        from playwright.sync_api import expect

        traffic, life = self.traffic, self.life
        action = life["cancel"] = {}
        cancel = form.locator("abp-modal-footer button[type=button]")
        listener = cancel.evaluate_handle("""button => {
            const clicks = [];
            button.addEventListener('click', event => clicks.push({trusted: event.isTrusted}), {capture: true});
            return clicks;
        }""")
        try:
            action["clickStarted"] = next(traffic.network_order)
            cancel.click(timeout=4000)
            expect(form).to_have_count(0)
            action["closed"] = next(traffic.network_order)
            action["clicks"] = listener.json_value()
        finally:
            listener.dispose()
        action["originalConnected"] = original.evaluate("form => form.isConnected")
        values = self.seed_fields
        # 按原邮箱筛选的最新回执核对当前行，表格重绘后仍可从当前行打开。
        traffic.wait_for_lists(open_start)
        filtered = max([life["initialList"], *traffic.read(open_start)["list"]],
                       key=lambda call: call["responseSequence"]).copy()
        current = self.rows.filter(visible=True)
        row = self.get_list(filtered, values, rows=current)
        action["visibleRowCount"] = current.count()
        action["keyword"] = keyword.input_value()
        action["rowId"] = row["id"]
        action["displayedRow"] = filtered["displayedRow"]
        action["listResponseSequence"] = filtered["responseSequence"]
        action["listSampled"] = next(traffic.network_order)
        edit_button = current.filter(has=self.page.get_by_text(values["emailAddress"], exact=True)).locator(
            "button:has(.fa-pencil-alt)")
        expected = self.expected(values, "A")
        reopened, catalog = self.open_editor("reopen", expected, edit_button=edit_button, allow_list=True)
        require(names == catalog, "重开后的角色目录与首次打开不同")
        action["distinctReopenedForm"] = form.evaluate("(form, original) => form !== original", original)
        self.read_state("final", values, "A")
        require(not life["pageErrors"] and self.page.url == self.frontend + "/app/users", "现场出现页面错误或导航")
        traffic.wait_for_lists(open_start)
        calls = life["fromFirstOpen"] = traffic.read(open_start)
        connections = {call["request"]["id"]: call["connection"] for call in (initial, failure, reopened)}
        for call in calls["get"] + calls["put"]:
            if call["request"].get("id") in connections:
                call["connection"] = connections[call["request"]["id"]]
        check_cancel(life, expected, self.roles["B"], self.control_fields["userName"], catalog, self.identity)


class CancelSide(EditSide):
    seed_fields = CANCEL_TARGET
    control_fields = CANCEL_CONTROL
    retry_name = None


class EditRun(AngularRun):
    def __init__(self, args):
        LiveRun.__init__(self, args, sides={"r5": {"status": "not_run"}})

    def verify_inputs(self):
        args = self.args
        require(os.uname().sysname == "Darwin" and os.uname().machine == "arm64", "现场要求 macOS ARM64")
        self.report.update(workflow=WORKFLOW, argv=sys.argv, playwright=version("playwright"),
                           afterError=args.after_error,
                           python=sys.version.split()[0], system=list(os.uname()))
        self.report["chrome"] = artifact(args.chrome, args.chrome.parent)
        _, chrome = self.command([args.chrome, "--version"])
        require(chrome.strip().endswith(CHROME), "Chrome for Testing 可执行文件版本不符")
        self.original, self.files, self.input = candidate(args.candidate_report, args.candidate_report_sha256)
        self.report["angular"] = {"report": str(args.candidate_report), "sha256": args.candidate_report_sha256,
                                  "tree": read_json(args.candidate_report)["tree"], "input": self.input,
                                  "productionSha256": self.files["sha256"], "productionFiles": len(self.files["files"])}
        launches = self.verify_backend()
        self.report["profileSources"] = [artifact(ROOT / "eng" / name, ROOT) for name in (
            "r5_angular_edit_user_error.py", "r5_angular_role_edit.py", "r5_template_role_update.py",
            "r5_template_role_prepare.py", "r3_template_browser.py", "r5_angular_user_dialog_lifecycle.py",
            "r5_angular_user_error_recovery.py", "r3-template-observer/StartupHook.cs",
            "r3-template-observer/RoleRequestObserver.cs",
        )]
        return launches

    def verify_backend(self):
        launches = verify_prepared(self.prepared, self.args.report_sha256, only_release="r5")["r5"]
        sealed = read_json(self.prepared / "report.json")
        toolchain = sealed["toolchain"]
        check_fields(toolchain, {"sdk": SDK, "runtimeConfigVersion": RUNTIME, "targetFramework": "net10.0"})
        check_fields(sealed["template"], {"commit": "2e9536872673a7ff1986a19e798c51684d16afe5"})
        self.dotnet = toolchain["dotnet"]
        self.migration_ids = sealed["template"]["migrationIds"]
        self.report.update(toolchain=toolchain, preparations=launches, backendTemplate=sealed["template"])
        return launches

    def execute(self):
        from playwright.sync_api import Error, sync_playwright

        record = self.report["sides"]["r5"]
        try:
            launches = self.verify_inputs()
            self.build_observer()
            with self.sql_server():
                try:
                    side_class = CancelSide if self.args.after_error == "cancel" else EditSide
                    side = side_class(self, "r5", launches, record)
                    with sync_playwright() as driver, self.side_resources(
                            side, (self.args.host_port, self.args.frontend_port), driver):
                        side.exercise()
                    record["status"] = "passed"
                except (Error, AssertionError, self.database.client.Error, *CHECK_ERRORS) as failure:
                    record.update(status="failed", reason=self.redact(str(failure)))
            require(self.verify_backend() == launches, "现场前后的封存后端实物不同")
            self.report["sealedOutputsUnchanged"] = ["r5"]
        except (ImportError, *CHECK_ERRORS) as failure:
            self.report["inputError"] = self.redact(str(failure))
        finally:
            resource = self.report.get("sqlResource", {})
            if endpoint := resource.get("endpoint"):
                resource["portReleased"] = available(int(endpoint.rsplit(":", 1)[1]))
                if not all(resource.get(key) for key in ("removed", "volumesRemoved", "portReleased")):
                    self.report["cleanupError"] = "专用 SQL 容器、卷或环回端口未释放"
            passed = record["status"] == "passed" and not {"inputError", "cleanupError"} & self.report.keys()
            self.report.update(status="passed" if passed else "failed", exitCode=int(not passed))
            self.save()
        print(f"{self.report['status']} · {self.root / 'report.json'}", flush=True)
        return self.report["exitCode"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    build = modes.add_parser("prepare")
    build.add_argument("--tree", required=True)
    for key in ("output", "node", "yarn", "archives"):
        build.add_argument(f"--{key}", type=lambda value: Path(value).resolve(), required=True)
    build.add_argument("--cache", type=lambda value: Path(value).resolve())
    run = modes.add_parser("run")
    for key in ("prepared", "candidate-report", "output", "chrome"):
        run.add_argument(f"--{key}", type=lambda value: Path(value).resolve(), required=True)
    for key in ("report-sha256", "candidate-report-sha256"):
        run.add_argument(f"--{key}", required=True)
    for key in ("host-port", "frontend-port"):
        run.add_argument(f"--{key}", type=int, required=True)
    run.add_argument("--after-error", choices=("retry", "cancel"), default="retry")
    args = parser.parse_args()
    require(not args.output.exists(), "证据目录必须尚不存在")
    if args.mode == "prepare":
        return prepare(args)
    ports = (args.host_port, args.frontend_port)
    require(len(set(ports)) == 2 and all(1024 <= port <= 65535 and available(port) for port in ports),
            "需要两个不同的空闲环回端口")
    require(not any(args.output.is_relative_to(path) for path in (args.candidate_report.parent, args.prepared)),
            "现场输出须位于准备目录之外")
    return EditRun(args).execute()


if __name__ == "__main__":
    raise SystemExit(main())
