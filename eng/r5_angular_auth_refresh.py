"""在固定 Angular 实包上验收 AUTH-02，或只读判定完整的既有回执。"""

import argparse
from functools import partial
from http.server import ThreadingHTTPServer
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from r3_template_runtime import available
from r3_web_host import artifact, write_json
from r5_angular_anonymous_bootstrap import digest
from r5_angular_auth_refresh_evidence import ADAPTER, FULL_FAILURE_CASES, LIVE_CASES, TEMPLATE, assess, fixed_input
from r5_angular_user_error_fixture import FixtureHttp, archive_identity, build_fixture
from r5_conf01_test_browser import VERSION, verify_browser
from verify import ROOT, VerificationError, require, sha256

FIXTURE = Path(__file__).with_suffix(".ts")
MODE = "real-browser-controlled-backend"
WORKFLOW = "angular19-auth-refresh"
SIDES = ("public", "pair")
CONTRACT_CASES = ("default", "shared-success", *FULL_FAILURE_CASES)
INDEX_FORMAT = "auth02-report-index-v1"
BEHAVIOR_EXIT_CODES = {"passed": 0, "nonconforming": 1, "unverified": 2}


def summarize_behavior(behaviors):
    outcomes = set(behaviors)
    if "nonconforming" in outcomes:
        return "nonconforming"
    return "passed" if outcomes == {"passed"} else "unverified"


def template_input():
    adapter = ROOT / "abp-ng2-module"
    template = ROOT / "module-zero-core-template"
    for repo, commit in ((adapter, ADAPTER), (template, TEMPLATE)):
        actual = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
        require(actual == commit, f"{repo.name} 当前提交与固定输入不同")
    entry = "angular/src/main.ts"
    source = subprocess.check_output(["git", "-C", template, "show", f"{TEMPLATE}:{entry}"])
    require(b"{ provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true }" in source,
            "固定模板入口的拦截器注册不符")
    argv = ["git", "-C", str(template), "grep", "-l", "-e", "RefreshTokenService", TEMPLATE, "--", "angular/src"]
    search = subprocess.run(argv, capture_output=True)
    require(search.returncode == 1 and not search.stdout and not search.stderr, "固定模板刷新服务注册检查未通过")
    return {"templateCommit": TEMPLATE, "adapterCommit": ADAPTER, "entry": entry,
            "entrySha256": digest(source), "defaultInterceptorRegistered": True,
            "defaultRefreshServiceRegistered": False, "registrationSearch": {"argv": argv, "exitCode": 1}}


def type_check(args, work, evidence, side):
    log = args.output / f"{side}-types.log"
    argv = [str(args.node), "node_modules/typescript/bin/tsc", "--noEmit", "--strict", "--skipLibCheck",
            "--target", "ES2022", "--module", "ESNext", "--moduleResolution", "Bundler", "fixture.ts"]
    result = subprocess.run(argv, cwd=work, capture_output=True)
    log.write_bytes(result.stdout + result.stderr)
    evidence["types"] = {"argv": argv, "cwd": str(work), "exitCode": result.returncode,
                         "log": artifact(log, args.output)}
    require(result.returncode == 0, "受控夹具 TypeScript 类型检查失败")


def observe_browser(browser, address, evidence):
    evidence["cases"] = {}
    expected = {name: {"status": 200, "sha256": evidence["build"][key]["sha256"]}
                for name, key in (("fixture.js", "bundle"), ("abp.js", "resourceScript"))}
    for scenario in LIVE_CASES:
        with browser.new_context(service_workers="block") as context:
            resources = {}
            errors = []
            allowed = {f"{address}/{path}" for path in ("index.html", "fixture.js", "abp.js")}
            context.route("**/*", lambda route: route.continue_() if route.request.method == "GET"
                          and route.request.url in allowed else route.abort())
            page = context.new_page()
            page.on("pageerror", lambda _error: errors.append("uncaught-page-error"))

            def script_response(response):
                if response.url in allowed and response.url != f"{address}/index.html":
                    resources[response.url.rsplit("/", 1)[1]] = response

            page.on("response", script_response)
            document = page.goto(f"{address}/index.html", timeout=10000)
            require(document is not None and document.status == 200, "夹具主文档加载失败")
            page.wait_for_function("typeof window.observeAuthRefresh === 'function'", timeout=10000)
            received = {name: {"status": item.status, "sha256": digest(item.body())}
                        for name, item in resources.items()}
            require(received == expected, "Chrome 实收脚本与本侧构建不符")
            observed = page.evaluate("""async scenario => {
                let deadline;
                try {
                    return await Promise.race([
                        window.observeAuthRefresh(scenario),
                        new Promise((_, reject) => {
                            deadline = setTimeout(() => reject(Error('AUTH-02 browser harness deadline')), 8000);
                        }),
                    ]);
                } finally {
                    clearTimeout(deadline);
                }
            }""", scenario)
            evidence["cases"][scenario] = {"observed": observed, "receivedScripts": received,
                                           "pageErrors": errors, "assessment": assess(scenario, observed)}
            require(not errors, "夹具有未捕获的页面异常")
    require(not browser.contexts, "夹具 Chrome 上下文仍存在")


def run_side(args, browser, side, evidence, ports):
    install, archives = (getattr(args, f"{side}_{name}") for name in ("install", "archives"))
    evidence.update(execution="failed", phase="input", input=archive_identity(install, archives, side))
    with TemporaryDirectory(prefix=f"serve-{side}-", dir=args.output) as directory:
        work = Path(directory)
        evidence["phase"] = "build"
        assets = build_fixture(args.node, install, work, evidence, args.output / f"{side}-build.log", fixture=FIXTURE)
        require(fixed_input(evidence, side), "夹具实包身份与固定输入不符")
        type_check(args, work, evidence, side)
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
    require(archive_identity(install, archives, side) == evidence["input"], "运行前后实包输入有变化")
    evidence["inputUnchanged"] = True
    evidence["requiredFailureCases"] = {case: assess(case, None) for case in FULL_FAILURE_CASES}
    evidence.update(execution="completed", phase="complete")


def run(args):
    from playwright.sync_api import Error, sync_playwright

    require(not any(args.output.is_relative_to(tree) for tree in
                    (args.public_install, args.public_archives, args.pair_install, args.pair_archives)),
            "输出须位于实装与归档目录之外")
    args.output.mkdir(mode=0o700)
    report = {"workflow": WORKFLOW, "mode": MODE, "purpose": "live-scope",
              "argv": sys.orig_argv, "cwd": str(Path.cwd()),
              "environment": {"platform": platform.platform(), "python": platform.python_version(),
                              "playwright": version("playwright")},
              "fixture": {"path": str(FIXTURE), "sha256": sha256(FIXTURE)}, "sides": {}}
    ports = []
    pid = None
    errors = (Error, VerificationError, OSError, KeyError, ValueError, subprocess.SubprocessError)
    try:
        report["sourceInput"] = template_input()
        report["browserInput"] = verify_browser(args.chrome)
        with sync_playwright() as driver:
            browser = driver.chromium.launch(executable_path=str(args.chrome), headless=True)
            try:
                require(browser.version == VERSION, "实际 Chrome 版本与登记值不同")
                cdp = browser.new_browser_cdp_session()
                try:
                    processes = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
                    pid, = [item["id"] for item in processes if item["type"] == "browser"]
                finally:
                    cdp.detach()
                report["browser"] = {"version": browser.version, "pid": pid, "executable": str(args.chrome)}
                for side in SIDES:
                    evidence = report["sides"].setdefault(side, {"execution": "failed"})
                    try:
                        run_side(args, browser, side, evidence, ports)
                    except errors as failure:
                        evidence["error"] = str(failure)
            finally:
                browser.close()
    except errors as failure:
        report["error"] = str(failure)
    stopped = pid is not None
    if stopped:
        try:
            os.kill(pid, 0)
            stopped = False
        except ProcessLookupError:
            pass
    released = {port: available(port) for port in ports}
    remaining = sorted(path.name for path in args.output.glob("serve-*"))
    report["cleanup"] = {"chromeStopped": stopped, "portsReleased": released,
                         "temporaryDirectoriesRemaining": remaining}
    completed = ("error" not in report and set(report["sides"]) == set(SIDES)
                 and all(side["execution"] == "completed" for side in report["sides"].values())
                 and stopped and len(released) == 2 and all(released.values()) and not remaining)
    behavior = "unverified"
    if completed:
        behavior = summarize_behavior(row["assessment"]["behavior"] for side in report["sides"].values()
                                      for row in side["cases"].values())
    report.update(execution="completed" if completed else "failed",
                  liveBehavior=behavior, fullContract="unverified", exitCode=BEHAVIOR_EXIT_CODES[behavior])
    write_json(args.output / "report.json", report)
    print(f"{report['execution']} · {report['liveBehavior']} · {args.output / 'report.json'}", flush=True)
    return report["exitCode"]


def replay_report(report, *, only_side=None):
    require(report["workflow"] == WORKFLOW and report["mode"] == MODE and report["execution"] == "completed",
            "回执不属于已执行的 AUTH-02 实包观察")
    purpose = report["purpose"]
    allowed_purposes = ("full-contract",) if only_side else ("live-scope", "full-contract")
    require(purpose in allowed_purposes, "回执覆盖与要求的实测范围不符")
    require(type(report.get("syntheticRegression", False)) is bool, "构造回归标记无效")
    source = report["sourceInput"]
    require(source["templateCommit"] == TEMPLATE and source["adapterCommit"] == ADAPTER
            and source["defaultInterceptorRegistered"] is True and source["defaultRefreshServiceRegistered"] is False
            and report["browser"]["version"] == VERSION, "回执源码或浏览器输入与固定条件不同")
    cleanup = report["cleanup"]
    ports = cleanup["portsReleased"]
    require(cleanup["chromeStopped"] is True and isinstance(ports, dict)
            and (bool(ports) if only_side else len(ports) == len(SIDES))
            and all(value is True for value in ports.values())
            and cleanup["temporaryDirectoriesRemaining"] == [], "回执缺少已释放的运行环境")
    require(all(re.fullmatch(r"[1-9][0-9]{0,4}", port) and int(port) <= 65535 for port in ports),
            "回执清理记录 portsReleased 含无效 TCP 端口号")
    if only_side:
        require(set(report["sides"]) == {only_side}, f"原件须仅包含 {only_side} 单侧")
    else:
        require(set(report["sides"]) == set(SIDES), "回执缺少固定组合")
    verdict = {}
    for label, side in report["sides"].items():
        require(side["execution"] == "completed" and side["inputUnchanged"] is True and fixed_input(side, label)
                and side["types"]["exitCode"] == 0 and side["build"]["exitCode"] == 0,
                f"{label} 执行记录或固定实包条件不符")
        scripts = {name: {"status": 200, "sha256": side["build"][key]["sha256"]}
                   for name, key in (("fixture.js", "bundle"), ("abp.js", "resourceScript"))}
        require(all(re.fullmatch(r"[0-9a-f]{64}", info["sha256"]) for info in scripts.values()),
                f"{label} 缺少有效的构建脚本摘要")
        cases = side["cases"]
        allowed = LIVE_CASES if purpose == "live-scope" else LIVE_CASES + FULL_FAILURE_CASES
        require(isinstance(cases, dict) and set(cases) <= set(allowed), f"{label} 场景标签与回执范围不符")
        if purpose == "full-contract":
            require("requiredFailureCases" not in side, f"{label} 完整回执包含局部实跑的缺项登记")
        verdict[label] = {}
        for case in LIVE_CASES + FULL_FAILURE_CASES:
            if case not in cases:
                verdict[label][case] = assess(case, None)
            else:
                row = cases[case]
                group = f"sides.{label}.cases.{case}"
                require(isinstance(row, dict), f"{group} 须为 JSON 对象")
                missing = {"observed", "receivedScripts", "pageErrors"} - row.keys()
                require(not missing, f"{group} 缺少字段：{', '.join(sorted(missing))}")
                require(row["receivedScripts"] == scripts and row["pageErrors"] == [],
                        f"{label} {case} 缺少本侧脚本或页面观测")
                verdict[label][case] = assess(case, row["observed"])
        if only_side:
            for case in CONTRACT_CASES:
                assessment = verdict[label][case]
                reasons = ", ".join(assessment["failures"])
                require(assessment["execution"] == "observed", f"{label} {case} 缺完整观测（{reasons}）")
    return verdict


def verified_report(path, expected, label=None):
    prefix = f"{label} " if label else ""
    try:
        data = path.read_bytes()
    except OSError as failure:
        raise VerificationError(f"{prefix}无法读取原件（{type(failure).__name__}）") from failure
    require(digest(data) == expected, f"{prefix}回执与提供的 SHA-256 不符")
    return json.loads(data)


def index_sources(index, directory):
    require(index["workflow"] == WORKFLOW and set(index["sources"]) == set(SIDES), "索引缺少双侧原件")
    verdict, sources = {}, {}
    for label in SIDES:
        entry = index["sources"][label]
        require(isinstance(entry, dict) and set(entry) == {"path", "sha256", "group"}, f"{label} 原件条目无效")
        path = Path(entry["path"])
        group = f"sides.{label}.cases"
        require(path.parts and not path.is_absolute() and entry["group"] == group, f"{label} 原件定位无效")
        report = verified_report(directory / path, entry["sha256"], label)
        verdict.update(replay_report(report, only_side=label))
        sources[label] = {**entry, "browser": report["browser"], "cleanup": report["cleanup"],
                          "syntheticRegression": report.get("syntheticRegression", False)}
    return verdict, sources


def export_index(args):
    output = args.output.absolute()
    parent = output.parent.resolve()
    entries = {
        label: {"path": os.path.relpath(getattr(args, f"{label}_report"), parent),
                "sha256": getattr(args, f"{label}_sha256"), "group": f"sides.{label}.cases"}
        for label in SIDES
    }
    index = {"workflow": WORKFLOW, "format": INDEX_FORMAT, "sources": entries}
    _, sources = index_sources(index, parent)
    if any(source["syntheticRegression"] for source in sources.values()):
        index["syntheticRegression"] = True
    payload = (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    try:
        with output.open("xb") as stream:
            stream.write(payload)
    except FileExistsError as failure:
        raise VerificationError("输出已存在，索引须写入新文件") from failure
    print(json.dumps({"path": str(output), "sha256": digest(payload),
                      "syntheticRegression": index.get("syntheticRegression", False)}, ensure_ascii=False))
    return 0


def replay(args):
    side = args.side
    report = verified_report(args.report, args.sha256, side)
    indexed = report.get("format") == INDEX_FORMAT
    sources = None
    if indexed:
        require(side is None, "单侧重放须使用原件，不能使用双侧索引")
        verdict, sources = index_sources(report, args.report.parent)
        synthetic = any(source["syntheticRegression"] for source in sources.values())
        require(report.get("syntheticRegression", False) is synthetic, "索引的构造回归标记与原件不符")
    else:
        verdict = replay_report(report, only_side=side)
        synthetic = report.get("syntheticRegression", False)
    status = summarize_behavior(cases[case]["behavior"] for cases in verdict.values()
                                for case in CONTRACT_CASES)
    exit_behavior = "unverified" if synthetic else status
    result = {"sha256": args.sha256, "behavior": "unverified" if side else exit_behavior, "sides": verdict}
    if sources is not None:
        result["format"] = INDEX_FORMAT
        result["sources"] = sources
    if side:
        result.update(side=side, sideBehavior=exit_behavior,
                      source={"path": str(args.report), "group": f"sides.{side}.cases",
                              "browser": report["browser"], "cleanup": report["cleanup"]})
    if synthetic:
        result["syntheticRegression"] = True
        result["syntheticBehavior"] = status
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return BEHAVIOR_EXIT_CODES[exit_behavior]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    live = commands.add_parser("run", help="在固定实包运行四项已提供的实包夹具")
    path = lambda arg: Path(arg).resolve()
    for key in ("node", "chrome", "public-install", "public-archives", "pair-install", "pair-archives", "output"):
        live.add_argument(f"--{key}", type=path, required=True)
    offline = commands.add_parser("replay", help="离线判定原始回执或两份原件的双侧索引")
    offline.add_argument("--report", type=path, required=True)
    offline.add_argument("--sha256", required=True, help="独立取得的回执 SHA-256")
    offline.add_argument("--side", choices=SIDES, help="仅判定指定包来源的单侧完整原件")
    exporter = commands.add_parser("export-index", help="核对两份单侧完整原件并导出双侧索引")
    for label in SIDES:
        exporter.add_argument(f"--{label}-report", type=path, required=True)
        exporter.add_argument(f"--{label}-sha256", required=True)
    exporter.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        return run(args)
    try:
        return export_index(args) if args.command == "export-index" else replay(args)
    except VerificationError as failure:
        print(f"AUTH-02 离线回执拒绝：{failure}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, AttributeError, OSError) as failure:
        print(f"AUTH-02 离线回执拒绝（{type(failure).__name__}）", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
