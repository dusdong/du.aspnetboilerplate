"""从真实页面读取只读任务操作、订阅通知及页面实收字节。"""

import base64
from functools import partial
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import ssl
from threading import Thread
import time
from urllib.parse import parse_qs, urlsplit

from r5_angular_anonymous_bootstrap import digest
from verify import require

AUTH = "/api/TokenAuth/Authenticate"
TASKS = "/api/services/app/Task/GetTasks"
REFRESH = "/api/TokenAuth/Session/Refresh"
OPERATIONS = {("GET", TASKS), ("POST", REFRESH)}
SIGNALS = {"query-subscribe", "query-next", "query-complete", "query-error",
           "refresh-call", "refresh-true", "refresh-false"}


class SampleSite(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        if urlsplit(self.path).path in ("/", "/app/tasks", "/account/login"):
            self.path = "/index.html"
        return super().do_GET()


def task_result(response, task):
    return any(item["id"] == task["id"] and item["assignedUserId"] == task["owner"]
               and item["description"] == task["label"] for item in response.json()["result"]["tasks"])


def token_claims(authorization):
    require(isinstance(authorization, str) and authorization.startswith("Bearer "), "login-bearer-missing")
    payload = authorization.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def observe(page, cdp, front, host, scripts, tasks, password, report):
    results = report["observation"]
    events = results["events"]
    script_urls = {f"{front}/{name}": name for name in scripts}
    received = {}
    request_rows = {}
    requests = {}
    responses = {}
    active = False
    old = None
    task, completed_task = tasks

    def script_response(event):
        response = event["response"]
        name = script_urls.get(response["url"])
        if name is not None and event["type"] == "Script":
            received[name] = (event["requestId"], response["status"],
                              not response.get("fromDiskCache") and not response.get("fromServiceWorker"))

    def network(response):
        request = response.request
        if active and request in requests:
            marker = requests[request]
            responses[marker] = response
            events.append({"kind": "response", "request": marker, "status": response.status})

    def outgoing(request):
        address = urlsplit(request.url)
        if not active or not request.url.startswith(host + "/"):
            return
        if (request.method, address.path) not in OPERATIONS:
            if address.path.startswith("/api/services/app/Task/") and request.method != "OPTIONS":
                results["otherTaskRequests"] += 1
            return
        marker = f"r{len(requests) + 1}"
        requests[request] = marker
        request_rows[request] = {
            "kind": "request", "request": marker, "method": request.method, "path": address.path,
            "allTasksFilter": parse_qs(address.query) == {"State": ["0"]},
        }
        events.append(request_rows[request])

    def browser_signal(_source, value):
        if active and isinstance(value, str) and value in SIGNALS:
            events.append({"kind": value})

    def page_error(_error):
        results["pageErrors"] += 1

    def matches(response, method, path):
        return response.request.method == method and urlsplit(response.url).path == path and response.url.startswith(host + "/")

    page.expose_binding("recordSampleSessionObservation", browser_signal)
    # 登录后会导航到新文档，保留同一页面网络会话接收的资源字节。
    cdp.send("Network.enable", {"maxTotalBufferSize": 32 * 1024 * 1024,
                                "maxResourceBufferSize": 8 * 1024 * 1024, "enableDurableMessages": True})
    cdp.on("Network.responseReceived", script_response)
    page.add_init_script("""
        document.addEventListener('simple-task-session-observation', event => {
            void window.recordSampleSessionObservation(event.detail);
        });
    """)
    page.on("request", outgoing)
    page.on("response", network)
    page.on("pageerror", page_error)
    page.set_default_timeout(12000)
    require(page.goto(front + "/app/tasks").status == 200, "sample-document-http")
    username = page.locator('input[name="userNameOrEmailAddress"]')
    username.fill("admin")
    page.locator('input[name="password"]').fill(password)
    with page.expect_response(lambda r: matches(r, "POST", AUTH)) as login, \
            page.expect_response(lambda r: matches(r, "GET", TASKS)) as query:
        page.locator('button[type="submit"]').click()

    initial = query.value
    row = page.locator("li.list-group-item").filter(has_text=task["label"])
    completed_row = page.locator("li.list-group-item").filter(has_text=completed_task["label"])
    row.wait_for(state="visible")
    old = initial.request.header_value("authorization")
    claims = token_claims(old)
    results["initial"] = {
        "loginStatus": login.value.status, "queryStatus": initial.status,
        "sameAccount": str(task["owner"]) == str(claims["sub"]) == str(page.evaluate("abp.session.userId")),
        "expectedTask": task_result(initial, task), "pageTask": row.is_visible(),
        "completedTaskHidden": not completed_row.is_visible(),
    }
    for name, (request_id, status, network_delivery) in received.items():
        require(network_delivery, "sample-script-not-delivered-over-network")
        body = cdp.send("Network.getResponseBody", {"requestId": request_id})
        script_bytes = base64.b64decode(body["body"]) if body["base64Encoded"] else body["body"].encode("utf-8")
        results["receivedScripts"][name] = {"status": status, "sha256": digest(script_bytes)}

    expiry = claims["exp"]
    require(time.time() < expiry, "bootstrap-exceeded-access-token-lifetime")
    time.sleep(max(0, expiry + 1 - time.time()))
    selector = page.locator(".content-header select.form-control")
    require(selector.input_value() == "1", "initial-task-filter")
    page.evaluate("document.documentElement.setAttribute('data-identity-session-observation', '')")
    active = True
    started = time.monotonic()
    results["expiredBeforeQuery"] = time.time() >= expiry
    events.append({"kind": "filter-change"})
    try:
        selector.select_option("0")
        # 错误也属于自然终态。没有通知时保留截止时仍待决的读数。
        while time.monotonic() - started < 12 and not any(
            row["kind"] in ("query-complete", "query-error") for row in events
        ):
            page.wait_for_timeout(50)
        if any(event["kind"] == "query-complete" for event in events):
            completed_row.wait_for(state="visible", timeout=2000)
        # 保留终态后短时间内到达的额外请求或通知。
        page.wait_for_timeout(300)
    finally:
        active = False
        events.append({"kind": "observation-end"})
        page.evaluate("document.documentElement.removeAttribute('data-identity-session-observation')")
        for request, event in request_rows.items():
            header = request.header_value("authorization")
            event["authorization"] = "none" if not header else "old" if header == old else "different"
        results["observationMilliseconds"] = round((time.monotonic() - started) * 1000)
        results["counts"] = {
            "taskRequests": sum(entry.get("path") == TASKS for entry in events),
            "refreshRequests": sum(entry.get("path") == REFRESH for entry in events),
            "refreshCalls": sum(entry["kind"] == "refresh-call" for entry in events),
            "next": sum(entry["kind"] == "query-next" for entry in events),
            "complete": sum(entry["kind"] == "query-complete" for entry in events),
            "error": sum(entry["kind"] == "query-error" for entry in events),
        }
        results["terminal"] = ("complete" if results["counts"]["complete"] else
                               "error" if results["counts"]["error"] else "pending")
        results["pageTask"] = (page.evaluate("abp.session.userId") == task["owner"]
                               and row.is_visible() and completed_row.is_visible())
        refresh = next((response for response in responses.values() if matches(response, "POST", REFRESH)), None)
        retry = responses.get("r3")
        if refresh is not None and refresh.status == 200:
            new = "Bearer " + refresh.json()["accessToken"]
            renewed = token_claims(new)
            results["refresh"] = {"sameAccount": renewed["sub"] == claims["sub"],
                                  "newBearer": new != old and renewed["exp"] > expiry}
            if retry is not None and matches(retry, "GET", TASKS):
                results["retry"] = {
                    "status": retry.status, "refreshedBearer": retry.request.header_value("authorization") == new,
                    "expectedTask": retry.status == 200 and all(task_result(retry, seeded) for seeded in tasks),
                }
    results["filterApplied"] = selector.input_value() == "0"


def process_gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def run_browser(chrome, work, dist, site, host, port, scripts, tasks, password, report):
    from playwright.sync_api import sync_playwright

    context_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context_tls.load_cert_chain(work / "cert.pem", work / "key.pem")
    with ThreadingHTTPServer(("127.0.0.1", port), partial(SampleSite, directory=str(dist))) as server:
        server.socket = context_tls.wrap_socket(server.socket, server_side=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=str(chrome), headless=True)
                pid = None
                try:
                    report["browser"]["version"] = browser.version
                    cdp = browser.new_browser_cdp_session()
                    try:
                        pid, = (entry["id"] for entry in cdp.send("SystemInfo.getProcessInfo")["processInfo"]
                                if entry["type"] == "browser")
                        report["browser"]["pid"] = pid
                    finally:
                        cdp.detach()
                    with browser.new_context(ignore_https_errors=True, service_workers="block") as context:
                        context.route("**/*", lambda route: route.continue_()
                                      if urlsplit(route.request.url).netloc in {urlsplit(site).netloc, urlsplit(host).netloc}
                                      else route.abort())
                        report["observation"] = {"events": [], "receivedScripts": {},
                                                 "pageErrors": 0, "otherTaskRequests": 0}
                        page = context.new_page()
                        observer = context.new_cdp_session(page)
                        try:
                            observe(page, observer, site, host, scripts, tasks, password, report)
                        finally:
                            observer.detach()
                finally:
                    report["cleanup"]["browserContextClosed"] = not browser.contexts
                    browser.close()
                    report["cleanup"]["browserStopped"] = pid is not None and process_gone(pid)
        finally:
            server.shutdown()
            thread.join()
            report["cleanup"]["staticThreadStopped"] = not thread.is_alive()
