"""CONF-01 官方测试浏览器身份与隐私上下文状态收集器。"""

import json
from pathlib import Path
import plistlib
import shutil

from verify import require, sha256


VERSION = "158.0.8127.88"
PRODUCT = "Google Chrome for Testing"
BROWSER_SHA256 = "61c256bd09e73a6a17198764d8c1965b58bc8de140c264f4175e798a087f2d97"
FRAMEWORK_SHA256 = "bcd72e130baede29e66b60f6fcdad5b69aeafa8432ab410f61edb51b138acde1"
ARCHIVE_SHA256 = "6caf16b007aafaf6d4a4db252262be8ebbf0d91a2af005257e388996dbe463d6"
RELEASE = f"https://googlechromelabs.github.io/chrome-for-testing/{VERSION}.json"
COLLECTOR_FILES = tuple(Path(__file__).with_name("r5-conf01-storage") / name
                        for name in ("snapshot.html", "snapshot.js"))


def browser_identity():
    return {"product": PRODUCT, "version": VERSION, "platform": "mac-arm64", "release": RELEASE,
            "archiveSha256": ARCHIVE_SHA256, "executableSha256": BROWSER_SHA256,
            "frameworkSha256": FRAMEWORK_SHA256}


def verify_browser(executable):
    contents = executable.parent.parent
    require(executable.name == PRODUCT and contents.parent.name == PRODUCT + ".app",
            "需要已登记的 macOS ARM64 Chrome for Testing")
    plist = plistlib.loads((contents / "Info.plist").read_bytes())
    framework_name = PRODUCT + " Framework"
    framework = (contents / "Frameworks" / (framework_name + ".framework")
                 / "Versions" / VERSION / framework_name)
    require(plist["CFBundleIdentifier"] == "com.google.chrome.for.testing"
            and plist["CFBundleShortVersionString"] == VERSION
            and sha256(executable) == BROWSER_SHA256 and sha256(framework) == FRAMEWORK_SHA256,
            "Chrome for Testing 版本或已登记的二进制摘要不符")
    return browser_identity()


def prepare_collector(directory, run_id, origins):
    manifest = {
        "manifest_version": 3, "name": "CONF-01 会话状态", "version": "1.0",
        "incognito": "split", "permissions": ["cookies", "webNavigation"],
        "host_permissions": ["http://127.0.0.1/*", "https://127.0.0.1/*"],
        "content_security_policy": {
            "extension_pages": "default-src 'none'; script-src 'self'; connect-src 'none'; object-src 'none'",
        },
    }
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False))
    (directory / "run-config.js").write_text(
        "const conf01Run = " + json.dumps({"runId": run_id, "origins": origins}) + ";\n")
    for source in COLLECTOR_FILES:
        shutil.copyfile(source, directory / source.name)


def launch_options(options):
    return options | {"ignore_default_args": ["--disable-extensions"],
                      "args": ["--enable-unsafe-extension-debugging"]}


def install_collector(browser, directory):
    require(browser.version == VERSION, "实际 Chrome for Testing 进程版本不符")
    session = browser.new_browser_cdp_session()
    try:
        extension = session.send("Extensions.loadUnpacked", {
            "path": str(directory), "enableInIncognito": True,
        })
        return extension["id"]
    finally:
        session.detach()


def open_collector(context, extension_id):
    page = context.new_page()
    page.goto(f"chrome-extension://{extension_id}/snapshot.html")
    require(page.evaluate("chrome.extension.inIncognitoContext") is True,
            "状态收集器须在临时隐私上下文运行")
    return page


def sample_storage(page, traffic, side, phase):
    from playwright.sync_api import Error

    loader = traffic.document()
    app_context = traffic.cdp.send("Target.getTargetInfo")["targetInfo"].get("browserContextId")
    session = page.context.new_cdp_session(page)
    try:
        observer_context = session.send("Target.getTargetInfo")["targetInfo"].get("browserContextId")
        if not app_context or observer_context != app_context:
            return None
        sample = page.evaluate("([side, phase]) => captureConf01Storage(side, phase)", [side, phase])
    except Error:
        return None
    finally:
        session.detach()
    if sample is None or loader != traffic.document():
        return None
    return sample | {"loader": loader, "contextId": app_context}
