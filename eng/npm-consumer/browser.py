"""用回环服务提供生产页面、真实经典脚本和可重复的 HTTP 响应。"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import subprocess
import threading


def exercise(app, chrome, abp, script, angular, env=None):
    dist = app / "dist/browser"
    files = {"/": dist / "index.html", "/abp.js": abp, "/" + script: dist / script}
    loaded, requests, reports = [], [], []
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, mime, body):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in files:
                loaded.append(self.path)
                mime = "text/html" if self.path == "/" else "text/javascript"
                self.reply(200, mime, files[self.path].read_bytes())
            elif self.path.startswith("/api/"):
                kind = self.path[5:]
                renewed = kind == "renew" and kind in requests
                requests.append(kind)
                # 全部字段只比较预设的测试值，不记录请求凭据。
                expected = {"Abp-TenantId": "42", ".AspNetCore.Culture": "zh-CN", "Accept-Language": "zh-CN",
                            "Authorization": "Bearer renewed" if renewed else "Bearer initial"}
                if any(self.headers.get(k) != v for k, v in expected.items()):
                    self.send_error(412, "Context mismatch")
                    return
                status = 200 if kind == "ok" or renewed else 400 if kind in ("ordinary", "blob") else 401
                result = {"result": kind} if status == 200 else {"__abp": True, "success": False,
                                                                "error": {"message": kind}}
                self.reply(status, "application/json", json.dumps(result).encode())
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/result":
                self.send_error(404)
                return
            reports.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.reply(200, "application/json", b"{}")
            done.set()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        profile = app / "chrome"
        profile.mkdir()
        command = [chrome, "--headless", "--user-data-dir=" + str(profile), "--no-first-run",
                   "--disable-background-networking", "--disable-sync", "--disable-component-update",
                   "--use-mock-keychain", "--password-store=basic", "--no-default-browser-check", url]
        print(command, flush=True)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            with subprocess.Popen(command, env=env) as process:
                print("Chrome PID", process.pid, flush=True)
                try:
                    if not done.wait(60):
                        raise TimeoutError("Chrome 未交付测试结果")
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    print("Chrome 已退出", process.returncode, flush=True)
        finally:
            server.shutdown()
            thread.join()
            print("浏览器观测", loaded, requests, reports, flush=True)

    kinds = ["ok", "ordinary", "blob", "absent", "renew", "failed", "error"]
    scenarios = [{"kind": k, "calls": int(k in ("renew", "failed", "error")),
                  "terminal": "NC" if k in ("ok", "renew") else "E"} for k in kinds]
    if sorted(loaded) != sorted(files) or requests != kinds[:5] + kinds[4:]:
        raise ValueError("浏览器资源或请求次数不符")
    if reports != [{"angular": angular, "sameService": True, "scenarios": scenarios}]:
        raise ValueError("拦截器、Angular 版本或服务身份不符")
