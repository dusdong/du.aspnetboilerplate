#!/usr/bin/env python3
"""在固定公开模板上关联一次 Users 筛选的实发 Bearer、响应与 SQL。"""

import argparse
import base64
from contextlib import contextmanager
from functools import partial
from http.server import ThreadingHTTPServer
from importlib.metadata import version
from itertools import count
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from r3_template_browser import SESSION, USERS, browser_session, check_query, check_session, keyword_for
from r3_template_runtime import SpaHandler, available, inventory
from r3_web_host import artifact, write_json
from r5_angular_edit_user_error import CHROME, EditRun, candidate
from r5_angular_realtime_reconnect import TEMPLATE, TREE, wait_for
from r5_angular_role_edit import serve_copy
from r5_angular_user_error_candidate import git
from r5_template_role_update import CHECK_ERRORS, LiveSide
from verify import ROOT, require

PRODUCTION = "29548975f05bc9bb8b68a69b6d46fd39cba33618a183ba1ea0ec27db1afbbacd"
USERS_ROUTE = "/app/users"


def check_field(report, host):
    baseline = report["sqlBefore"]["baseline"]
    require(report["sqlBefore"] == report["sqlAfter"], "筛选前后专用库、账号或目标不同")
    session, action, page = (report[key] for key in ("session", "action", "page"))
    check_session(session["identity"], baseline)
    requests = report["requests"]
    initial = [row for row in requests if row["sent"] < action["sequence"]]
    filtered = [row for row in requests if row["sent"] > action["sequence"]]
    require(len(initial) == len(filtered) == 1, "初始和主动筛选各须有一次 Users 请求")
    before, request = initial[0], filtered[0]
    reply, wire = request["reply"], request["wire"]
    require(bool(request["id"]) and before["id"] != request["id"] == reply["id"] == wire["id"] == page["requestId"],
            "筛选、实发头、响应及页面读数的请求 ID 不一致")
    require(bool(session["requestId"]) and session["requestId"] not in (before["id"], request["id"])
            and session["status"] == 200 and bool(session["loader"])
            and session["loader"] == before["loader"] == request["loader"] == action["loader"] == page["loader"]
            and page["route"] == USERS_ROUTE, "筛选与 Session 未关联同一登录文档")
    require(before["keyword"] in ([], [""]) and all(
        (row["origin"], row["path"], row["method"], row["redirected"]) == (host, USERS, "GET", False)
        for row in (before, request)) and request["isActiveSpecified"] is False, "初始列表或筛选请求来源或参数不符")
    require(before["reply"]["status"] == 200 and before["sent"] < before["finished"] < action["sequence"],
            "主动筛选开始前初始列表尚未成功完成")
    require(wire["scheme"] == "Bearer" and wire["nonemptyBearer"] is True, "筛选实发请求缺少非空 Bearer")
    require(reply["status"] == 200 and reply["sameUrl"] is True and reply["cors"] is True
            and reply["success"] is True and request["sent"] < reply["received"] < request["finished"] < page["sampled"],
            "筛选未取得同一请求的完整成功业务响应")
    require(type(reply["totalCount"]) is int and all(type(item["id"]) is int for item in reply["items"]),
            "筛选总数或目标 ID 类型不符")
    check_query(request["keyword"], reply["totalCount"], reply["items"], baseline)
    require(page["visibleRowCount"] == 1 and page["userNames"] == [baseline["matches"][0]["userName"]],
            "Users 页面未显示同一目标的唯一可见数据行")


class SearchTraffic:
    def __init__(self, page, host, frontend, keyword, evidence):
        self.host, self.frontend = host, frontend
        self.keyword = keyword
        self.cdp = page.context.new_cdp_session(page)
        self.frame = self.cdp.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
        self.sequence = count(1)
        self.users, self.sessions, self.urls, self.wire = {}, {}, {}, {}
        self.requests = evidence["requests"] = []
        self.search_started = False
        for event, handler in (("requestWillBeSent", self.request), ("requestWillBeSentExtraInfo", self.extra),
                               ("responseReceived", self.response), ("loadingFinished", self.finished)):
            self.cdp.on("Network." + event, handler)
        self.cdp.send("Network.enable")
        self.cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})

    def loader(self):
        return self.cdp.send("Page.getFrameTree")["frameTree"]["frame"]["loaderId"]

    def request(self, event):
        request = event["request"]
        url = urlsplit(request["url"])
        origin = f"{url.scheme}://{url.netloc}"
        if event.get("frameId") != self.frame or origin != self.host or request["method"] == "OPTIONS":
            return
        key, loader = event["requestId"], event["loaderId"]
        if url.path == SESSION:
            self.sessions[key] = {"requestId": key, "loader": loader}
        if url.path != USERS:
            return
        if key in self.users:
            self.users[key]["redirected"] = True
            return
        keyword = keyword_for(request["url"])
        row = {"id": key, "loader": loader, "origin": origin, "path": url.path, "method": request["method"],
               "keyword": keyword if keyword in ([], [""], [self.keyword]) else "invalid", "sent": next(self.sequence),
               "redirected": "redirectResponse" in event,
               "isActiveSpecified": any(name.lower() == "isactive" for name in parse_qs(url.query, keep_blank_values=True))}
        self.urls[key] = request["url"]
        self.users[key] = row
        self.requests.append(row)

    def extra(self, event):
        if not self.search_started:
            return
        # 此事件可先于 requestWillBeSent。只暂存布尔值，以 Chrome 请求 ID 关联。
        authorization = next((value for name, value in event["headers"].items()
                              if name.lower() == "authorization"), "")
        bearer = bool(re.fullmatch(r"Bearer[ \t]+\S+", authorization, re.I))
        key = event["requestId"]
        self.wire[key] = {"id": key, "scheme": "Bearer" if bearer else None, "nonemptyBearer": bearer}

    def response(self, event):
        key, response = event["requestId"], event["response"]
        if key in self.sessions and urlsplit(response["url"]).path == SESSION:
            self.sessions[key]["status"] = response["status"]
        if row := self.users.get(key):
            headers = {name.lower(): value for name, value in response["headers"].items()}
            row["reply"] = {"id": key, "status": response["status"], "received": next(self.sequence),
                            "sameUrl": response["url"] == self.urls[key],
                            "cors": headers.get("access-control-allow-origin") == self.frontend}

    def finished(self, event):
        if row := self.users.get(event["requestId"]):
            row["finished"] = next(self.sequence)

    def search_reply(self, action):
        rows = [row for row in self.requests if row["sent"] > action["sequence"]]
        require(len(rows) <= 1, "主动筛选发出了重复请求")
        if not rows or not rows[0].get("finished") or rows[0]["id"] not in self.wire:
            return None
        row, = rows
        row["wire"] = self.wire[row["id"]]
        payload = self.cdp.send("Network.getResponseBody", {"requestId": row["id"]})
        data = json.loads(base64.b64decode(payload["body"]) if payload["base64Encoded"] else payload["body"])
        result = data.get("result")
        success = (data.get("success") is True and data.get("error") is None
                   and data.get("unAuthorizedRequest") is not True and isinstance(result, dict))
        row["reply"]["success"] = success
        if success:
            row["reply"].update(totalCount=result["totalCount"],
                                items=[{key: item[key] for key in ("id", "userName")} for item in result["items"]])
        return row


class AuthorizationSide(LiveSide):
    @contextmanager
    def host(self, port, frontend=None, **overrides):
        # SignalR 同页正常启动。禁止 Hosting.Diagnostics 持久化包含令牌的查询串。
        with super().host(port, frontend, **overrides,
                          **{"Logging__LogLevel__Microsoft.AspNetCore.Hosting.Diagnostics": "Warning"}):
            yield

    def read_sql(self):
        identity = self.db.identify(self.name)
        require(identity == self.identity, "现场专用数据库身份改变")
        keyword = self.seed_fields["userName"]
        baseline = self.db.business(self.name, self.run.migration_ids, keyword,
                                    {"id": self.user_id, "userName": keyword})
        return {"identity": identity, "baseline": baseline}

    @contextmanager
    def browser(self, driver, frontend_port):
        from playwright.sync_api import expect

        frontend = f"http://127.0.0.1:{frontend_port}"
        runtime = {"host": self.base, "frontend": frontend, "chrome": str(self.run.args.chrome)}
        self.record["addresses"] = runtime
        session = self.record["browserSession"] = {}
        field = self.record["field"] = {"sqlBefore": self.read_sql()}
        baseline = field["sqlBefore"]["baseline"]
        starts = self.db.successful_logins(self.name, baseline)

        def on_page(page, browser):
            nonlocal traffic
            cdp = browser.new_browser_cdp_session()
            processes = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
            cdp.detach()
            session["pid"], = [item["id"] for item in processes if item["type"] == "browser"]
            traffic = SearchTraffic(page, self.base, frontend, baseline["keyword"], field)

        traffic = None
        with TemporaryDirectory(prefix="angular-", dir=self.root) as temporary:
            output = Path(temporary) / "browser"
            files, changes = serve_copy(self.run.original, self.run.files, output, frontend, self.base)
            manifest = self.root / "angular-served-files.json"
            write_json(manifest, files)
            self.record["frontend"] = {"manifest": artifact(manifest, self.root), "configChanges": changes}
            with ThreadingHTTPServer(("127.0.0.1", frontend_port), partial(SpaHandler, directory=str(output))) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with browser_session(runtime, output, baseline, self.admin_password, session,
                                         driver=driver, on_page=on_page, searches={}) as (page, rows):
                        observed = self.db.successful_logins(self.name, baseline)
                        session["loginRows"] = {"before": starts, "after": observed}
                        require(observed[:-1] == starts and len(observed) == len(starts) + 1,
                                "专用库未新增唯一浏览器成功登录记录")
                        require(session["browser"]["version"] == CHROME, "Chrome 实际进程版本不符")
                        loader = traffic.loader()
                        login_session, = [row for row in traffic.sessions.values() if row["loader"] == loader]
                        identity = session["steps"]["session"]
                        field["session"] = {**login_session, "identity": {key: identity[key] for key in
                                            ("tenantId", "userId", "userName")}}
                        search = page.locator("input[name=keyword]")
                        search.fill(baseline["keyword"])
                        action = field["action"] = {"loader": loader, "sequence": next(traffic.sequence)}
                        traffic.search_started = True
                        search.press("Enter")
                        row = wait_for(lambda: traffic.search_reply(action), lambda: page.wait_for_timeout(30), 12,
                                       "筛选缺少网络完成事件或实发头观测")
                        cells = rows.locator("td:first-child")
                        try:
                            expect(rows).to_have_count(1, timeout=5000)
                            expect(cells).to_have_text([baseline["matches"][0]["userName"]], timeout=5000)
                        finally:
                            field["page"] = {"requestId": row["id"], "loader": traffic.loader(),
                                             "route": urlsplit(page.url).path, "sampled": next(traffic.sequence),
                                             "visibleRowCount": rows.filter(visible=True).count(),
                                             "userNames": [name.strip() for name in cells.all_inner_texts()]}
                        field["sqlAfter"] = self.read_sql()
                        require(self.db.successful_logins(self.name, baseline) == observed,
                                "筛选期间新增登录记录")
                        require(inventory(output, include_app_data=True) == files, "现场服务副本运行期间改变")
                        yield
                finally:
                    server.shutdown()
                    thread.join()


class AuthorizationRun(EditRun):
    def redact(self, message):
        return re.sub(r"""(?i)(/signalr(?:/negotiate)?)\?[^\s\"'<>]*""", r"\1", super().redact(message))

    def verify_frontend(self):
        args = self.args
        require(git("rev-parse", f"{TEMPLATE}^{{tree}}").decode().strip() == TREE
                and json.loads(args.candidate_report.read_bytes())["tree"] == TREE, "固定模板树不符")
        self.original, self.files, frontend = candidate(args.candidate_report, args.candidate_report_sha256)
        require(self.files["sha256"] == PRODUCTION, "已验收公开 production 清单摘要不符")
        self.report["angular"] = {"template": TEMPLATE, "tree": TREE, "frontend": frontend,
                                  "report": str(args.candidate_report), "reportSha256": args.candidate_report_sha256,
                                  "production": {"sha256": PRODUCTION, "files": len(self.files["files"])}}
        return self.original, self.files, frontend

    def execute(self):
        from playwright.sync_api import Error, sync_playwright

        args = self.args
        record = self.report["sides"]["r5"]
        try:
            require(os.uname().sysname == "Darwin" and os.uname().machine == "arm64", "现场要求 macOS ARM64")
            self.report.update(workflow="auth-01-users", cwd=str(Path.cwd()), argv=sys.argv,
                               python=sys.version.split()[0], playwright=version("playwright"), system=list(os.uname()))
            self.report["chrome"] = artifact(args.chrome, args.chrome.parent)
            _, chrome = self.command([args.chrome, "--version"])
            require(chrome.strip().endswith(CHROME), "固定 Chrome for Testing 可执行文件版本不符")
            frontend = self.verify_frontend()
            launches = self.verify_backend()
            self.report["profileSources"] = [artifact(ROOT / "eng" / name, ROOT) for name in (
                Path(__file__).name, "r5_angular_edit_user_error.py", "r5_angular_realtime_reconnect.py",
                "r5_angular_role_edit.py", "r5_template_role_update.py", "r5_template_role_prepare.py",
                "r3_template_browser.py", "r3_template_sql.py", "r3-template-observer/StartupHook.cs",
                "r3-template-observer/RoleRequestObserver.cs", "r3-template-observer/Observer.csproj")]
            self.build_observer()
            with self.sql_server():
                side = AuthorizationSide(self, "r5", launches, record)
                try:
                    with sync_playwright() as driver, self.side_resources(side, (args.host_port, args.frontend_port), driver):
                        pass
                    check_field(record["field"], side.base)
                    record["status"] = "passed"
                except (Error, AssertionError, self.database.client.Error, *CHECK_ERRORS) as failure:
                    record.update(status="failed", reason=self.redact(str(failure)))
            require(self.verify_backend() == launches and self.verify_frontend() == frontend, "现场前后准备实物不同")
            self.report["sealedOutputsUnchanged"] = True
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
    for key in ("prepared", "candidate-report", "output", "chrome"):
        parser.add_argument(f"--{key}", type=lambda value: Path(value).resolve(), required=True)
    for key in ("report-sha256", "candidate-report-sha256"):
        parser.add_argument(f"--{key}", required=True)
    for key in ("host-port", "frontend-port"):
        parser.add_argument(f"--{key}", type=int, required=True)
    args = parser.parse_args()
    ports = (args.host_port, args.frontend_port)
    require(len(set(ports)) == 2 and all(1024 <= port <= 65535 and available(port) for port in ports),
            "需要两个不同的空闲环回端口")
    require(not args.output.exists() and not any(args.output.is_relative_to(path)
                for path in (args.candidate_report.parent, args.prepared)), "现场输出须为准备目录之外尚不存在的目录")
    return AuthorizationRun(args).execute()


if __name__ == "__main__":
    raise SystemExit(main())
