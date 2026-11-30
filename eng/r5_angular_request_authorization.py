"""在公开锁和封存双包上验收普通 Angular GET 的认证头。"""

import argparse
from dataclasses import asdict, dataclass
from functools import partial
from http.server import ThreadingHTTPServer
from importlib.metadata import version
import os
from pathlib import Path
import platform
import shutil
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from r3_template_runtime import available
from r3_web_host import artifact, write_json
from r5_angular_anonymous_bootstrap import PAIR_LOCK, digest
from r5_angular_user_error_fixture import FixtureHttp, archive_identity, build_fixture
from r5_conf01_test_browser import VERSION, verify_browser
from verify import VerificationError, require, sha256

FIXTURE = Path(__file__).with_suffix(".ts")
STORAGE_TOKEN = "fixture-storage"
STORAGE_BEARER = f"Bearer {STORAGE_TOKEN}"
CALLER_BEARER = "Bearer fixture-caller"
CALLER_CUSTOM = "TestAuth fixture-custom"
CONTROL_FAILURE = "authorization:missing"
ANGULAR_VERSION = "19.2.1"


@dataclass(frozen=True)
class Case:
    name: str
    stored: str | None
    caller: str | None
    expected: str | None
    registered: bool = True

    @property
    def url(self):
        return f"/controlled/{self.name}"


CASES = (
    Case("omitted-empty", None, None, None),
    Case("omitted-stored", STORAGE_TOKEN, None, STORAGE_BEARER),
    Case("bearer-empty", None, CALLER_BEARER, CALLER_BEARER),
    Case("bearer-stored", STORAGE_TOKEN, CALLER_BEARER, CALLER_BEARER),
    Case("custom-empty", None, CALLER_CUSTOM, CALLER_CUSTOM),
    Case("custom-stored", STORAGE_TOKEN, CALLER_CUSTOM, STORAGE_BEARER),
    Case("omitted-stored-without-interceptor", STORAGE_TOKEN, None, STORAGE_BEARER, registered=False),
)


def expected_subscriber(case):
    return {"responses": [{"status": 200, "body": {"request": case.url, "result": "received"}}],
            "errors": 0, "completions": 1}


def value_category(value):
    return {
        STORAGE_BEARER: "storage-bearer", CALLER_BEARER: "caller-bearer",
        CALLER_CUSTOM: "caller-custom",
    }.get(value, "other") if isinstance(value, str) else "invalid"


def authorization_evidence(row, expected):
    if "authorization" not in row:
        return {"state": "unobserved", "count": None, "categories": [], "matchesExpected": False}
    values = row["authorization"]
    if values is None:
        return {"state": "missing", "count": 0, "categories": [], "matchesExpected": expected is None}
    if not isinstance(values, list) or not values:
        return {"state": "invalid", "count": None, "categories": [], "matchesExpected": False}
    return {"state": "present", "count": len(values), "categories": [value_category(value) for value in values],
            "matchesExpected": expected is not None and values == [expected]}


def assess(case, observed):
    failures = []
    expected_values = None if case.expected is None else [case.expected]
    expected_authorization = authorization_evidence({"authorization": expected_values}, case.expected)
    expected_authorization.pop("matchesExpected")
    storage = {"before": None, "active": case.stored, "after": None}
    subscriber = expected_subscriber(case)
    requests = observed.get("requests")
    rows = []
    if not isinstance(requests, list) or len(requests) != 1:
        failures.append("request:count")
    if isinstance(requests, list):
        for row in requests:
            if not isinstance(row, dict) or row.get("method") != "GET" or row.get("url") != case.url:
                failures.append("request:target")
            header = authorization_evidence(row if isinstance(row, dict) else {}, case.expected)
            rows.append(header)
            if not header["matchesExpected"]:
                state = header["state"]
                if state != "present":
                    failures.append(f"authorization:{state}")
                elif header["count"] > 1:
                    failures.append("authorization:count")
                else:
                    failures.append("authorization:value")
    if observed.get("storage") != storage:
        failures.append("storage")
    if observed.get("subscriber") != subscriber:
        failures.append("subscriber")
    if observed.get("angularVersion") != ANGULAR_VERSION:
        failures.append("angular:version")
    verdict = "failed"
    if case.registered and not failures:
        verdict = "passed"
    elif not case.registered and failures == [CONTROL_FAILURE]:
        verdict = "detected"
    return {
        "input": asdict(case),
        "expected": {
            "requestCount": 1, "method": "GET", "url": case.url,
            "authorization": {"values": expected_values, **expected_authorization},
            "storage": storage, "subscriber": subscriber,
        },
        "observed": observed, "requestCount": len(requests) if isinstance(requests, list) else None,
        "authorization": rows, "failures": failures, "verdict": verdict,
    }


def observe_browser(browser, address, evidence):
    with browser.new_context(service_workers="block") as context:
        page = context.new_page()
        scripts = {}
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))

        def record_script(response):
            if response.url in (f"{address}/fixture.js", f"{address}/abp.js"):
                scripts[response.url.rsplit("/", 1)[-1]] = response

        page.on("response", record_script)
        document = page.goto(f"{address}/index.html", timeout=10000)
        require(document is not None and document.status == 200, "夹具主文档未成功加载")
        page.wait_for_function("typeof window.observeRequestAuthorization === 'function'", timeout=10000)
        evidence["receivedScripts"] = {name: {"status": item.status, "sha256": digest(item.body())}
                                       for name, item in scripts.items()}
        expected_scripts = {"fixture.js": evidence["build"]["bundle"]["sha256"],
                            "abp.js": evidence["build"]["resourceScript"]["sha256"]}
        require(evidence["receivedScripts"] == {name: {"status": 200, "sha256": sha}
                                                for name, sha in expected_scripts.items()},
                "浏览器实收脚本与夹具构建不符")
        evidence["pageErrors"] = page_errors
        evidence["cases"] = []
        for case in CASES:
            observed = page.evaluate("""async (input) => {
                let timer;
                try {
                    return await Promise.race([
                        window.observeRequestAuthorization(input),
                        new Promise((_, reject) => {
                            timer = setTimeout(() => reject(new Error('AUTH-01 fixture timeout')), 8000);
                        }),
                    ]);
                } finally {
                    clearTimeout(timer);
                }
            }""", {"url": case.url, "stored": case.stored, "caller": case.caller, "registered": case.registered})
            evidence["cases"].append(assess(case, observed))
    require(not browser.contexts, "夹具 Chrome 上下文未释放")
    require(not page_errors, "夹具发生未捕获的页面错误")


def run_side(args, browser, side, evidence, ports):
    install = getattr(args, f"{side}_install")
    archives = getattr(args, f"{side}_archives")
    evidence.update(status="failed", phase="input", install=str(install), archives=str(archives))
    evidence["input"] = archive_identity(install, archives, side)
    if side == "pair":
        require(evidence["input"]["lock"]["sha256"] == PAIR_LOCK, "双包冻结锁与登记值不符")
    with TemporaryDirectory(prefix=f"serve-{side}-", dir=args.output) as workspace:
        work = Path(workspace)
        evidence["phase"] = "build"
        assets = build_fixture(args.node, install, work, evidence, args.output / f"{side}-build.log", fixture=FIXTURE)
        stats = args.output / f"{side}-stats.json"
        shutil.copyfile(work / "stats.json", stats)
        evidence["build"]["stats"] = artifact(stats, args.output)
        evidence["phase"] = "browser"
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(FixtureHttp, directory=str(assets))) as server:
            port = server.server_address[1]
            ports.append(port)
            evidence["port"] = port
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                observe_browser(browser, f"http://127.0.0.1:{port}", evidence)
            finally:
                server.shutdown()
                thread.join()
    evidence["phase"] = "verdict"
    custom_empty, custom_stored = (row for row in evidence["cases"]
                                   if row["input"]["name"] in ("custom-empty", "custom-stored"))
    empty_categories = [item["categories"] for item in custom_empty["authorization"]]
    stored_categories = [item["categories"] for item in custom_stored["authorization"]]
    evidence["nonBearerCompatibility"] = {
        "preservedWithEmptyStorage": empty_categories == [["caller-custom"]],
        "preservedWithStoredToken": stored_categories == [["caller-custom"]],
        "replacedByStorageBearer": stored_categories == [["storage-bearer"]],
    }
    require([row["verdict"] for row in evidence["cases"]] == ["passed"] * 6 + ["detected"],
            "六格或移除注册的对照未取得预期结果")
    evidence.update(status="passed", phase="complete")


def run(args):
    from playwright.sync_api import Error, sync_playwright

    report = {"workflow": "angular19-request-authorization", "mode": "real-browser-controlled-backend",
              "argv": sys.orig_argv, "cwd": str(Path.cwd()),
              "environment": {"platform": platform.platform(), "python": platform.python_version(),
                              "playwright": version("playwright")},
              "fixture": {"path": str(FIXTURE), "sha256": sha256(FIXTURE)}, "sides": {}}
    ports = []
    pid = None
    try:
        report["browserInput"] = verify_browser(args.chrome)
        with sync_playwright() as driver:
            browser = driver.chromium.launch(executable_path=str(args.chrome), headless=True)
            try:
                require(browser.version == VERSION, "实际 Chrome 版本与登记值不符")
                cdp = browser.new_browser_cdp_session()
                try:
                    processes = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
                    pid, = [item["id"] for item in processes if item["type"] == "browser"]
                finally:
                    cdp.detach()
                report["browser"] = {"version": browser.version, "pid": pid, "executable": str(args.chrome)}
                for side in ("public", "pair"):
                    evidence = report["sides"].setdefault(side, {})
                    try:
                        run_side(args, browser, side, evidence, ports)
                    except (Error, VerificationError, OSError, KeyError, ValueError) as failure:
                        evidence["error"] = str(failure)
            finally:
                browser.close()
    except (Error, VerificationError, OSError, KeyError, ValueError) as failure:
        report["error"] = str(failure)
    finally:
        stopped = False
        if pid is not None:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                stopped = True
        released = {port: available(port) for port in ports}
        remaining = sorted(path.name for path in args.output.glob("serve-*"))
        report["cleanup"] = {"chromeStopped": stopped, "portsReleased": released,
                             "temporaryDirectoriesRemaining": remaining}
        passed = ("error" not in report and len(report["sides"]) == 2
                  and all(side["status"] == "passed" for side in report["sides"].values())
                  and stopped and len(ports) == 2 and all(released.values()) and not remaining)
        report.update(status="passed" if passed else "failed", exitCode=int(not passed))
        write_json(args.output / "report.json", report)
    print(f"{report['status']} · {args.output / 'report.json'}", flush=True)
    return report["exitCode"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("node", "chrome", "public-install", "public-archives", "pair-install", "pair-archives", "output"):
        parser.add_argument(f"--{key}", type=lambda arg: Path(arg).resolve(), required=True)
    args = parser.parse_args()
    require(not any(args.output.is_relative_to(tree) for tree in
                    (args.public_install, args.public_archives, args.pair_install, args.pair_archives)),
            "输出须位于输入目录之外")
    args.output.mkdir(mode=0o700)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
