#!/usr/bin/env python3
"""在公开 R5 Host 和固定模板原页面验证实时通知重连。"""

import argparse
from contextlib import contextmanager, suppress
from functools import partial
from hashlib import sha256 as hash_bytes
from http.server import ThreadingHTTPServer
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import select
import shutil
import socket
from socketserver import BaseRequestHandler, ThreadingTCPServer
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import monotonic, sleep, time_ns
from urllib.parse import urlsplit

from r3_template_browser import AUTH, SESSION, browser_session, matches
from r3_template_runtime import SpaHandler, available, inventory
from r3_web_host import artifact, write_json
from r5_angular_edit_user_error import CHROME, EditRun, candidate
from r5_angular_role_edit import AngularRun, serve_copy
from r5_angular_user_error_candidate import git
from r5_template_role_update import CHECK_ERRORS, LiveSide, process_env
from verify import ROOT, read_json, require, sha256

ENG = ROOT / "eng"
TEMPLATE = "870828ac916c8a7e56e320777a904232f9d64aca"
TREE = "f3b8451b1f0084c37543a810c5ac2f2ab420ff07"
SIGNALR_VERSION = "8.0.7"
HUB = "/signalr"
ASSETS = ("/assets/abp/abp.signalr-client.js", "/assets/abp/abp.signalr.js")
DATA = "Abp.Notifications.MessageNotificationData"
NOTIFIER = "Abp.AspNetCore.SignalR.Notifications.SignalRRealTimeNotifier"
OBSERVATION_MS = 3000
DESKTOP_DECLINED = "permission request declined"


def now():
    return time_ns() / 1_000_000


def alias(run_id, value):
    return hash_bytes(f"{run_id}:{value}".encode()).hexdigest() if value else None


def identity(record):
    return {key: record[key] for key in ("tenantId", "userId")}


def wait_for(probe, pause, seconds, message):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        if actual := probe():
            return actual
        pause()
    require(False, message)


def check_reconnect(report):
    target, initial, final = (report[key] for key in ("identity", "initial", "final"))
    old, new = initial["connection"], final["connection"]
    first, rejoined, closing, released = (report[key] for key in ("first", "rejoined", "closing", "released"))
    require(all(type(value) is int and value > 0 for value in target.values())
            and len(report["identityReads"]) == 4
            and all(row == target for row in report["identityReads"])
            and initial["session"] == final["session"] == target, "租户用户身份不一致")
    require(old and new and old != new and initial["initialConnection"] == final["initialConnection"] == old,
            "新旧连接 ID 缺失、相同或原始连接变更")
    require(all(row["sameDocument"] and row["sameHub"] and row["sameEntryPoints"]
                for row in (initial, final)) and report["navigation"] == report["logins"] == 0
            and final["initialConnectEvents"] == 0 and report["pagesBeforeClose"] == 1
            and report["pagesAfterClose"] == 0, "原文档、HubConnection 或登录连续性不符")
    require(initial["state"] == final["state"] == "Connected" and initial["transport"] == final["transport"] == 1,
            "前后均须使用模板自行建立的 WebSocket")
    events = final["lifecycle"]
    require([row["kind"] for row in events] == ["reconnecting", "reconnected"]
            and all(row["sameDocument"] and row["sameHub"] for row in events)
            and events[1]["connection"] == new, "缺少原连接按序发生的自动重连回调")
    down, up = report["outage"]
    require(down <= events[0]["at"] <= up <= events[1]["at"], "重连与实际传输中断时序不符")
    require(all(row["pid"] == report["hostPid"] and row["manager"] == first["manager"]
                for row in (first, rejoined, closing, released)), "在线登记未来自同一 Host")
    expected_old, expected_new = ({"connection": value, **target} for value in (old, new))
    require(first["clients"] == [expected_old] and expected_new in rejoined["clients"]
            and all(row in (expected_old, expected_new) for row in rejoined["clients"]),
            "首条或重连登记与浏览器及 Session 不符")
    require(closing["clients"] == [expected_new], "关页前旧登记残留或新登记缺失")
    require(released["clients"] == [] and released["at"] >= report["closedAt"],
            "关页后在线登记仍有残留")
    require(initial["armedAt"] == final["armedAt"] and initial["sampledAt"] < down
            and up < closing["at"] <= final["sampledAt"] <= report["closedAt"], "连续采样窗口不符")
    for key in ("sends", "wire", "notifications", "toasts"):
        events_ = closing["sends"] if key == "sends" else final[key]
        require([row["marker"] for row in events_] == report["markers"],
                f"{key} 标记缺失或重复")
    for send, wire, notice, toast, receipt in zip(
            closing["sends"], final["wire"], final["notifications"], final["toasts"],
            (report["firstDelivery"], report["secondDelivery"]), strict=True):
        require(send["configuredNotifier"] == send["resolvedNotifier"] == NOTIFIER
                and all(row["dataType"] == DATA and identity(row) == target and
                        row["notificationId"] == send["notificationId"] for row in (send, notice, wire)),
                "发送器、消息载荷或租户用户定向不符")
        require(initial["armedAt"] <= send["started"] <= send["completed"] <= final["sampledAt"]
                and send["started"] <= min(wire["at"], notice["at"])
                and max(wire["at"], notice["at"]) <= toast["at"] <= receipt["sampledAt"]
                <= final["sampledAt"], "Host 出站、页面事件或可见提示时序不符")
    require(report["firstDelivery"]["sampledAt"] <= down
            and initial["sampledAt"] <= first["at"] <= closing["sends"][0]["started"]
            and events[1]["at"] <= rejoined["at"] <= closing["sends"][1]["started"]
            and report["secondDelivery"]["sampledAt"] + OBSERVATION_MS <= final["sampledAt"],
            "发送、重连或末段持续观测时序不符")
    require(final["wire"][0]["socket"] == report["initialSocket"]
            and final["wire"][1]["socket"] == report["reconnectedSocket"]
            and report["initialSocket"] != report["reconnectedSocket"], "消息未经过各自的真实 WebSocket")


class RelayHandler(BaseRequestHandler):
    def handle(self):
        try:
            with socket.create_connection(("127.0.0.1", self.server.host_port), timeout=5) as upstream:
                upstream.settimeout(None)
                self.forward(upstream)
        except (ConnectionError, TimeoutError):
            # 浏览器关闭连接或人为断开本轮 WebSocket 后，结束该转发。
            return

    def forward(self, upstream):
        peer = self.request
        peer.settimeout(10)
        header = bytearray()
        while b"\r\n\r\n" not in header and len(header) < 65536:
            received = peer.recv(4096)
            if not received:
                return
            header.extend(received)
        peer.settimeout(None)
        start, _, fields = header.partition(b"\r\n")
        parts = start.split()
        websocket = (len(parts) == 3 and parts[1].split(b"?", 1)[0] == HUB.encode()
                     and b"\r\nupgrade: websocket\r\n" in b"\r\n" + fields.lower())
        with self.server.lock:
            if websocket:
                if self.server.blocked:
                    return
                self.server.websockets.add((peer, upstream))
        try:
            upstream.sendall(header)
            for_source = {peer: upstream, upstream: peer}
            while readable := select.select(tuple(for_source), [], [], 90)[0]:
                for source in readable:
                    if not (data := source.recv(65536)):
                        return
                    for_source[source].sendall(data)
        finally:
            with self.server.lock:
                self.server.websockets.discard((peer, upstream))


class Relay(ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, host_port):
        super().__init__(("127.0.0.1", 0), RelayHandler)
        self.host_port = host_port
        self.lock = Lock()
        self.websockets = set()
        self.blocked = False

    @contextmanager
    def interruption(self, timeline):
        with self.lock:
            require(len(self.websockets) == 1, "短断前须有唯一的目标 WebSocket")
            self.blocked = True
            timeline.append(now())
            for peer in next(iter(self.websockets)):
                with suppress(OSError):
                    peer.shutdown(socket.SHUT_RDWR)
        try:
            yield
        finally:
            with self.lock:
                timeline.append(now())
                self.blocked = False


class BrowserEvidence:
    def __init__(self, side, page, browser):
        self.side, self.page = side, page
        self.session = browser.new_browser_cdp_session()
        rows = self.session.send("SystemInfo.getProcessInfo")["processInfo"]
        side.record["browserSession"]["pid"], = [row["id"] for row in rows if row["type"] == "browser"]
        self.session.detach()
        self.session = page.context.new_cdp_session(page)
        self.session.send("Network.enable")
        self.sockets, self.handshake_clocks = {}, {}
        self.upgrades, self.wire, self.assets, self.errors = [], [], [], []
        self.armed = False
        self.navigation = self.logins = 0
        for event, observe in (("webSocketCreated", self.socket_created),
                               ("webSocketWillSendHandshakeRequest", self.handshake_clock),
                               ("webSocketHandshakeResponseReceived", self.upgraded),
                               ("webSocketFrameReceived", self.frame)):
            self.session.on("Network." + event, observe)
        page.on("response", self.response)
        page.on("request", self.request)
        page.on("pageerror", self.page_error)

    def page_error(self, error):
        message = error.message
        desktop = re.search(r"\bpermission request declined\b", message) is not None
        self.errors.append({
            "kind": "desktopPermissionDeclined" if desktop else "unexpected",
            "message": DESKTOP_DECLINED if desktop else "[未记录页面异常正文]",
            "terms": re.findall(r"\b(?:permission|PushError|TypeError|ReferenceError|denied|declined|"
                                r"ServiceWorker|Notification|registration|Promise|Uncaught)\b", message),
            "at": now(),
        })

    def socket_created(self, event):
        url = urlsplit(event["url"])
        if url.path == HUB and url.scheme == "ws" and url.netloc == urlsplit(self.side.browser_host).netloc:
            self.sockets[event["requestId"]] = len(self.sockets) + 1

    def handshake_clock(self, event):
        if event["requestId"] in self.sockets:
            self.handshake_clocks[event["requestId"]] = (event["wallTime"] - event["timestamp"]) * 1000

    def upgraded(self, event):
        if event["requestId"] in self.sockets and event["response"]["status"] == 101:
            self.upgrades.append(self.sockets[event["requestId"]])

    def frame(self, event):
        if not self.armed or event["requestId"] not in self.sockets:
            return
        frame = event["response"]
        if frame["opcode"] != 1:
            return
        for item in frame["payloadData"].split("\x1e"):
            if not item:
                continue
            parsed = json.loads(item)
            if parsed.get("target") != "getNotification":
                continue
            payload, = parsed["arguments"]
            data = payload["notification"]["data"]
            marker = data.get("message") or data.get("properties", {}).get("Message")
            if marker in self.side.markers:
                self.wire.append({"socket": self.sockets[event["requestId"]], "marker": marker,
                                  "dataType": data.get("type"), "notificationId": payload.get("id"),
                                  "tenantId": payload.get("tenantId"), "userId": payload.get("userId"),
                                  "at": self.handshake_clocks[event["requestId"]] + event["timestamp"] * 1000})

    def response(self, response):
        if any(matches(response, self.side.frontend, path) for path in ASSETS):
            self.assets.append(response)

    def request(self, request):
        if self.armed:
            if request.is_navigation_request() and request.frame == self.page.main_frame:
                self.navigation += 1
            if request.method == "POST" and urlsplit(request.url).path == AUTH:
                self.logins += 1

    def arm(self):
        self.page.evaluate((ENG / "r5_realtime_page_observer.js").read_text(), self.side.markers)
        self.armed = True

    def snapshot(self):
        view = self.page.evaluate("() => window.__r5RealtimeSnapshot?.() ?? null")
        require(view, "原 document 上的实时观察已丢失")
        for row in (view, *view["lifecycle"]):
            row["connection"] = alias(self.side.run.run_id, row["connection"])
        view["initialConnection"] = alias(self.side.run.run_id, view["initialConnection"])
        return view | {"wire": list(self.wire)}


class RealtimeSide(LiveSide):
    @contextmanager
    def host(self, port, frontend=None, **overrides):
        self.mailbox = self.root / "mailbox"
        self.mailbox.mkdir(mode=0o700)
        self.sequence = 0
        self.markers = [f"REALTIME-01-{self.run.run_id}-{ordinal}" for ordinal in (1, 2)]
        previous = self.run.observer
        self.run.observer = f"{previous}{os.pathsep}{self.run.realtime_observer}"
        try:
            with super().host(port, frontend, R5_REALTIME_MAILBOX=str(self.mailbox),
                              R5_REALTIME_RUN=self.run.run_id,
                              **{"Logging__LogLevel__Microsoft.AspNetCore.Hosting.Diagnostics": "Warning"},
                              **overrides):
                yield
        finally:
            self.run.observer = previous
            # 指令和临时回执仅含白名单字段，正式证据已经复制进报告。
            shutil.rmtree(self.mailbox)

    def host_snapshot(self, marker=None):
        self.sequence += 1
        request = self.mailbox / "request.json"
        reply = self.mailbox / "reply.json"
        temporary = self.mailbox / "request.tmp"
        write_json(temporary, {"sequence": self.sequence, "operation": "send" if marker else "snapshot",
                               **self.session_identity, "marker": marker})
        temporary.replace(request)
        wait_for(reply.is_file, lambda: sleep(0.04), 5, "专用 Host 观测指令超时")
        value = read_json(reply)
        reply.unlink()
        require(value.get("sequence") == self.sequence and value.get("pid") == self.pid and "error" not in value,
                f"专用 Host 观测回执不符 {value}")
        self.live["lastHostSnapshot"] = value
        return value

    def on_page(self, page, browser):
        self.evidence = BrowserEvidence(self, page, browser)

    @contextmanager
    def loopback_relay(self, host_port):
        relay = Relay(host_port)
        port = relay.server_address[1]
        try:
            with relay:
                yield relay
        finally:
            self.record["relayPortReleased"] = available(port)
            if not self.record["relayPortReleased"]:
                self.run.report["cleanupError"] = "本轮转发环回端口仍占用"

    @contextmanager
    def browser(self, driver, frontend_port):
        self.frontend = f"http://127.0.0.1:{frontend_port}"
        host_port = urlsplit(self.base).port
        self.live = self.record["realtime"] = {"markers": self.markers, "hostPid": self.pid}
        session = self.record["browserSession"] = {}
        starts = self.db.successful_logins(self.name, self.seed)
        with self.loopback_relay(host_port) as relay, TemporaryDirectory(prefix="angular-", dir=self.root) as temporary:
            self.relay = relay
            relay_port = relay.server_address[1]
            self.browser_host = f"http://127.0.0.1:{relay_port}"
            self.record["addresses"] = {"host": self.base, "frontend": self.frontend, "relay": self.browser_host}
            output = Path(temporary) / "browser"
            files, changes = serve_copy(self.run.original, self.run.files, output, self.frontend, self.browser_host)
            manifest = self.root / "angular-served-files.json"
            write_json(manifest, files)
            self.record["frontend"] = {"manifest": artifact(manifest, self.root), "configChanges": changes}
            with ThreadingHTTPServer(("127.0.0.1", frontend_port),
                                     partial(SpaHandler, directory=str(output))) as frontend:
                servers = (relay, frontend)
                threads = [Thread(target=server.serve_forever, daemon=True) for server in servers]
                for thread in threads:
                    thread.start()
                try:
                    runtime = {"host": self.browser_host, "frontend": self.frontend, "chrome": str(self.run.args.chrome)}
                    with browser_session(runtime, output, self.seed, self.admin_password, session, driver=driver,
                                         on_page=self.on_page, searches={}) as (self.page, _):
                        require(session["browser"]["version"] == CHROME, "Chrome 实际进程版本不符")
                        self.session_identity = identity(session["steps"]["session"])
                        self.live["identity"] = self.session_identity
                        observed = self.db.successful_logins(self.name, self.seed)
                        session["loginRows"] = {"before": starts, "after": observed}
                        require(observed[:-1] == starts and len(observed) == len(starts) + 1,
                                "专用库未新增唯一浏览器成功登录记录")
                        self.live["identityReads"] = [self.sql_identity(), self.session_identity]
                        self.verify_assets(files)
                        yield
                        require(self.db.successful_logins(self.name, self.seed) == observed,
                                "观察期间新增登录记录")
                        require(inventory(output, include_app_data=True) == files, "现场服务副本运行期间改变")
                finally:
                    for server in servers:
                        server.shutdown()
                    for thread in threads:
                        thread.join()

    def sql_identity(self):
        require(self.db.identify(self.name) == self.identity, "专用库身份改变")
        expected = {"tenantId": self.seed["tenant"]["tenantId"], "userId": self.seed["account"]["userId"]}
        rows = self.db.query(self.name, """
SELECT t.Id AS tenantId, u.Id AS userId FROM dbo.AbpTenants AS t
JOIN dbo.AbpUsers AS u ON u.TenantId = t.Id
WHERE t.TenancyName = N'Default' AND t.IsDeleted = 0
AND u.Id = %s AND u.IsActive = 1 AND u.IsDeleted = 0
""", (expected["userId"],))
        require(rows == [expected] and expected == self.session_identity, "专用库 Default 会话账号不符")
        return expected

    def verify_assets(self, files):
        client = ASSETS[0]
        self.page.wait_for_function("() => window.abp?.signalr?.hubs?.common?.state === 'Connected'")
        # Chrome 调试协议可能把 fetch 的文本响应转码。页面 ArrayBuffer 保留原字节和 BOM。
        legacy = bytes(self.page.evaluate("""async path =>
            [...new Uint8Array(await (await fetch(path)).arrayBuffer())]""", ASSETS[1]))
        evidence = self.record["frontend"]["realtimeAssets"] = []
        for path in ASSETS:
            responses = [response for response in self.evidence.assets if matches(response, self.frontend, path)]
            require(len(responses) == 1, f"Chrome 未实收唯一 {path}")
            response, = responses
            data = response.body() if path == client else legacy
            received = self.root / Path(path).name
            received.write_bytes(data)
            evidence.append({**artifact(received, self.root), "urlPath": path, "status": response.status})
            require(response.status == 200 and sha256(received) == files["files"][path.lstrip("/")],
                    f"实收实时脚本与 production 不一致 {path}")
        require(len(self.evidence.upgrades) == 1, f"首连应为唯一成功的 WebSocket {client}")

    def delivery(self, marker):
        def observed():
            sample = self.evidence.snapshot()
            self.live["lastPageSnapshot"] = sample
            return sample if all(any(row["marker"] == marker for row in sample[key])
                                 for key in ("wire", "notifications", "toasts")) else None
        return wait_for(observed, lambda: self.page.wait_for_timeout(80), 8,
                        "消息缺少 Host 出站、ABP 事件或可见站内提示")

    def exercise(self):
        page, evidence, live = self.page, self.evidence, self.live
        live["stage"] = "first"
        evidence.arm()
        live["initial"] = evidence.snapshot()
        live["initialSocket"], = evidence.upgrades
        live["first"] = self.host_snapshot()
        require(live["first"]["clients"] == [{"connection": live["initial"]["connection"], **self.session_identity}],
                "首条在线登记与浏览器或 Default Session 不符")
        self.host_snapshot(self.markers[0])
        live["firstDelivery"] = self.delivery(self.markers[0])
        live["stage"] = "reconnect"
        outage = live["outage"] = []
        with self.relay.interruption(outage):
            def reconnecting():
                live["lastPageSnapshot"] = sample = evidence.snapshot()
                return any(row["kind"] == "reconnecting" for row in sample["lifecycle"])
            wait_for(reconnecting, lambda: page.wait_for_timeout(30), 5, "短断未触发 onreconnecting")
            page.wait_for_timeout(250)

        def connected():
            live["lastPageSnapshot"] = sample = evidence.snapshot()
            return sample if any(row["kind"] == "reconnected" for row in sample["lifecycle"]) else None

        reconnected = wait_for(connected, lambda: page.wait_for_timeout(80), 20, "自动重连未恢复")
        require(len(evidence.upgrades) == 2, "恢复未取得唯一新 WebSocket")
        live["reconnectedSocket"] = evidence.upgrades[-1]
        new = reconnected["connection"]
        def online(predicate):
            row = self.host_snapshot()
            return row if predicate([item["connection"] for item in row["clients"]]) else None

        live["rejoined"] = wait_for(lambda: online(lambda rows: new in rows),
                                     lambda: page.wait_for_timeout(80), 10, "重连后无新登记")
        live["stage"] = "second"
        self.host_snapshot(self.markers[1])
        live["secondDelivery"] = self.delivery(self.markers[1])

        def close_ready():
            row = online(lambda rows: rows == [new])
            live["lastPageSnapshot"] = evidence.snapshot()
            return row if now() - live["secondDelivery"]["sampledAt"] >= OBSERVATION_MS else None

        live["stage"] = "closing"
        wait_for(close_ready, lambda: page.wait_for_timeout(120), 35, "关页前旧登记未释放或新登记已丢失")
        live["identityReads"].append(self.sql_identity())
        live["identityReads"].append(page.evaluate("""async ({host, path}) => {
            const response = await fetch(host + path, {headers: {
                Authorization: 'Bearer ' + abp.auth.getToken(), 'Abp-TenantId': String(abp.session.tenantId)
            }});
            if (!response.ok) return null;
            const {result} = await response.json();
            return {tenantId: result.tenant?.id, userId: result.user?.id};
        }""", {"host": self.browser_host, "path": SESSION}))
        live["closing"] = self.host_snapshot()
        live["final"] = evidence.snapshot()
        context = page.context
        live.update(navigation=evidence.navigation, logins=evidence.logins, pagesBeforeClose=len(context.pages),
                    desktopPermission=live["final"]["desktopPermission"], pageErrors=evidence.errors)
        page.close()
        live.update(closedAt=now(), pagesAfterClose=len(context.pages))
        live["stage"] = "released"
        live["released"] = wait_for(lambda: online(lambda rows: not rows), lambda: sleep(0.12), 35,
                                    "关页后在线登记未在截止前释放")
        require(all(row["kind"] == "desktopPermissionDeclined" for row in evidence.errors),
                "观察到实时场景之外未能定位的页面异常")
        check_reconnect(live)
        live["stage"] = "passed"


class RealtimeRun(AngularRun):
    verify_backend = EditRun.verify_backend

    def __init__(self, args):
        super().__init__(args, sides={"r5": {"status": "not_run"}})

    def redact(self, message):
        return re.sub(r"""(?i)(/signalr(?:/negotiate)?)\?[^\s"'<>]*""", r"\1", super().redact(message))

    def verify_inputs(self):
        args = self.args
        require(os.uname().sysname == "Darwin" and os.uname().machine == "arm64", "现场要求 macOS ARM64")
        self.report.update(workflow="realtime-01", playwright=version("playwright"), python=sys.version.split()[0])
        self.report["chrome"] = artifact(args.chrome, args.chrome.parent)
        _, chrome = self.command([args.chrome, "--version"])
        require(chrome.strip().endswith(CHROME), "固定 Chrome for Testing 可执行文件版本不符")
        require(git("rev-parse", f"{TEMPLATE}^{{tree}}").decode().strip() == TREE
                and read_json(args.candidate_report)["tree"] == TREE, "固定模板提交与候选树不符")
        self.original, self.files, frontend = candidate(args.candidate_report, args.candidate_report_sha256)
        modules = args.candidate_report.parent / "angular/node_modules"
        signalr = read_json(modules / "@microsoft/signalr/package.json")["version"]
        require(signalr == SIGNALR_VERSION, "固定 SignalR 客户端实装版本不符")
        scripts = modules / "abp-web-resources/Abp/Framework/scripts/libs"
        for path in ASSETS:
            require(sha256(scripts / Path(path).name) == self.files["files"][path.lstrip("/")],
                    f"固定公开资源与 production 资产不同 {path}")
        self.report["angular"] = {"template": TEMPLATE, "tree": TREE, "frontend": frontend, "signalr": signalr,
                                  "reportSha256": args.candidate_report_sha256,
                                  "production": {"sha256": self.files["sha256"], "files": len(self.files["files"])}}
        sources = ("r5_angular_realtime_reconnect.py", "r5_realtime_page_observer.js",
                   "r5-realtime-observer/StartupHook.cs", "r5-realtime-observer/Observer.csproj",
                   "r5_angular_edit_user_error.py", "r5_angular_role_edit.py", "r5_template_role_update.py",
                   "r3_template_browser.py", "r3-template-observer/StartupHook.cs")
        self.report["profileSources"] = [artifact(ENG / name, ROOT) for name in sources]
        return self.verify_backend()

    def build_realtime_observer(self, host_output):
        build = self.root / "realtime-observer"
        shutil.copytree(ENG / "r5-realtime-observer", build)
        shutil.copyfile(self.root / "observer/global.json", build / "global.json")
        self.command([self.dotnet, "build", "Observer.csproj", "-c", "Release", "--disable-build-servers",
                      "-p:NuGetAudit=false", "-p:UseSharedCompilation=false", f"-p:RealtimeHostOutput={host_output}"],
                     cwd=build, env=process_env(self.root), log="realtime-observer-build.log")
        self.realtime_observer = build / "bin/Release/net10.0/R5RealtimeObserver.dll"
        self.report["realtimeObserver"] = artifact(self.realtime_observer, self.root)

    def execute(self):
        from playwright.sync_api import Error, sync_playwright

        record = self.report["sides"]["r5"]
        try:
            launches = self.verify_inputs()
            self.build_observer()
            self.build_realtime_observer(launches["Web.Host"]["cwd"])
            with self.sql_server():
                try:
                    side = RealtimeSide(self, "r5", launches, record)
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
    require(not args.output.exists()
            and not any(args.output.is_relative_to(path) for path in (args.candidate_report.parent, args.prepared)),
            "现场输出须为准备目录之外尚不存在的目录")
    return RealtimeRun(args).execute()


if __name__ == "__main__":
    raise SystemExit(main())
