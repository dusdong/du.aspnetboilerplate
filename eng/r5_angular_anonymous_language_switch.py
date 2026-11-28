"""对照固定 Angular 19 双包前端和全公开前端的匿名宿主语言切换。"""

import re
import sys

from r5_angular_anonymous_bootstrap import (
    APP_CONFIG, BROWSER_OPTIONS, CHUNK, GLOBAL, INIT, LOGIN, SESSION, USER_CONFIG,
    EntryScripts, check_asset, observed_session, observed_user_config, parse_arguments, read_form,
)
from r5_angular_anonymous_tenant_switch import (
    EMPTY, TenantSwitchRun, TenantTraffic, check_business, check_headers, check_scope, finish_switch,
    has_auth_cookie, one_request, response_for,
)
from r3_web_host import artifact
from verify import ROOT, require


PHASES = ("initialEnglish", "french", "returnEnglish")
CULTURES = (None, "fr", "en")
DISPLAY = {"en": "English", "fr": "Français"}
# 固定模板 2e95368 的英语与法语 AbpProjectName.xml 资源。
LOGIN_TEXT = {"en": "Log in", "fr": "Se connecter"}
LANGUAGE_COOKIE = "Abp.Localization.CultureName"
TENANT_COOKIE = "Abp-TenantId"
CULTURE_VALUES = ("fr", "en", "c=null|uic=null", "c=fr|uic=fr", "c=en|uic=en")
COMMON_CHROME_LANGUAGE = re.compile(r"en-US(?:,\s*en;q=0\.\d{1,3})?", re.I)


def require_sealed(packages):
    mismatches = [f"{name}：实际 SHA-256 {entry['sha256']} 与封存摘要不匹配"
                  for name, entry in packages.items() if entry["matchesSealedArchive"] is not True]
    require(not mismatches, "；".join(mismatches))


class LanguageTraffic(TenantTraffic):
    phases = PHASES
    selection_path = None

    def wire_headers(self, headers):
        result = super().wire_headers(headers)
        items = {key.lower(): str(value) for key, value in headers.items()}
        names = {part.partition("=")[0].strip().lower() for part in items.get("cookie", "").split(";")}
        culture = items.get(".aspnetcore.culture")
        accept = items.get("accept-language")
        return result | {
            "tenantCookiePresent": TENANT_COOKIE.lower() in names,
            "culture": culture if culture in (None, *CULTURE_VALUES) else "other",
            "acceptLanguage": accept if accept in (None, "en", "fr") or COMMON_CHROME_LANGUAGE.fullmatch(accept)
            else "other",
        }

    def user_config(self, payload):
        user = observed_user_config(payload)
        user["side"] = 2 if user["side"] == "Host" else "unexpected"
        languages = payload["localization"]["languages"]
        require(isinstance(languages, list) and all(
            isinstance(row["name"], str) and re.fullmatch(r"[a-zA-Z0-9-]+", row["name"])
            and isinstance(row["displayName"], str) and bool(row["displayName"].strip())
            and type(row["isDisabled"]) is bool for row in languages
        ), "GetAll 的可用语言列表无效")
        user["languages"] = [{key: row[key] for key in ("name", "displayName", "isDisabled")} for row in languages]
        return user

    def session_config(self, payload):
        return observed_session(payload)


def check_language_headers(row, culture):
    check_headers(row, tenant=False)
    headers = row["headers"]
    require(headers.get("tenantCookiePresent") is False, f"{row['path']} 实发租户 Cookie 未确认缺省")
    compound = f"c={culture or 'null'}|uic={culture or 'null'}"
    require(headers.get("culture", "missing") == (compound if row["path"] == USER_CONFIG else culture),
            f"{row['path']} 的实发 .AspNetCore.Culture 不符")
    require("acceptLanguage" in headers, f"{row['path']} 缺少实发 Accept-Language 状态")
    accept = headers["acceptLanguage"]
    if culture is not None:
        require(accept == culture, f"{row['path']} 的实发 Accept-Language 不符")
    elif accept is not None:
        # 首文档的浏览器偏好独立核对，跨侧比较只区分浏览器默认头是否实发。
        accept = "present"
    return {key: headers[key] for key in ("culture", "tenantCookiePresent", "dot", "dash")} | {
        "acceptLanguage": accept}


def check_language_phase(index, evidence, files, scripts, config, frontend, host):
    phase = evidence["phases"][index]
    name, loader = PHASES[index], phase["loaderId"]
    culture = CULTURES[index]
    language = culture or "en"
    require(phase["name"] == name and phase["route"] == frontend + LOGIN, f"{name} 未到达登录路由")
    expected_navigation = "reload" if index else "navigate"
    require(phase.get("navigationLoaderId") == loader and phase.get("navigationType") == expected_navigation,
            f"{name} 的实际主文档导航类型须为 {expected_navigation}")
    require(phase["browserLanguage"] == BROWSER_OPTIONS["locale"], f"{name} 浏览器首选语言不符")
    rows = [row for row in evidence["requests"] if row["loaderId"] == loader]
    documents = [row for row in rows if row["kind"] == "Document"]
    require(len(documents) == 1, f"{name} 主文档缺失或重复")
    document, = documents
    path = LOGIN if index else "/"
    require(document["path"] == path, f"{name} 主文档路径不符")
    doc_reply = response_for(document)
    check_asset(doc_reply, files["index.html"], frontend, path)
    assets = [row for row in rows if row["kind"] == "Script"]
    require(set(scripts) <= {row["path"] for row in assets}, f"{name} 缺少 production 入口或候选 chunk")
    for row in assets:
        check_asset(response_for(row), files.get(row["path"].lstrip("/")), frontend, row["path"])

    calls = [one_request(rows, target, "GET") for target in INIT]
    replies = [response_for(row) for row in calls]
    sequence = [doc_reply["sequence"]]
    headers = {}
    for row, reply in zip(calls, replies):
        headers[row["path"]] = check_language_headers(row, culture)
        sequence.extend((row["sequence"], reply["sequence"]))
    require(all(a < b for a, b in zip(sequence, sequence[1:])), f"{name} 初始化实收顺序不符")
    check_asset(replies[0], files[APP_CONFIG.lstrip("/")], frontend, APP_CONFIG)
    require(replies[0]["config"] == config, f"{name} 应用配置与服务副本不符")
    for reply in replies[1:]:
        check_business(reply, frontend, host)

    user, session = replies[1]["userConfig"], replies[2]["session"]
    require(user["side"] == 2 and user["identity"]["tenantId"] in EMPTY
            and session["identity"]["tenant"] in EMPTY and not phase["tenantCookiePresent"],
            f"{name} 仍有租户上下文")
    require(all(user["identity"][key] in EMPTY for key in ("userId", "impersonatorUserId", "impersonatorTenantId"))
            and session["identity"]["user"] in EMPTY and not phase["authCookie"], f"{name} 带有认证身份")
    require(phase["languageCookie"] == culture, f"{name} 的前端语言 Cookie 不符")
    require(user["language"] == language, f"{name} 的 GetAll 当前语言不符")
    require(user["texts"]["LogIn"] == LOGIN_TEXT[language], f"{name} 的 GetAll LogIn 与固定资源不符")
    form = phase["form"]
    require(form["visible"] == dict.fromkeys(("title", "button", "username", "password"), True) and form["empty"]
            and form["texts"] == {"title": LOGIN_TEXT[language], "button": LOGIN_TEXT[language],
                                 "username": user["texts"]["UserNameOrEmail"], "password": user["texts"]["Password"]},
            f"{name} 的可见空表单或译文不符")

    languages = user["languages"]
    enabled = {row["name"]: row["displayName"] for row in languages if not row["isDisabled"]}
    visible = phase["visibleLanguages"]
    require(len({row["name"] for row in languages}) == len(languages) and enabled.get(language) == DISPLAY[language]
            and enabled.get("en" if language == "fr" else "fr") == DISPLAY["en" if language == "fr" else "fr"]
            and DISPLAY[language] not in visible
            and sorted(visible) == sorted(label for key, label in enabled.items() if key != language),
            f"{name} 的可见语言入口与 GetAll 或固定英法语言不符")
    phase["semantics"] = {
        "navigationType": phase["navigationType"], "browserLanguage": phase["browserLanguage"],
        "side": user["side"], "anonymous": True, "tenantCookiePresent": False, "language": language,
        "languageCookie": phase["languageCookie"], "headers": headers, "visibleLanguages": sorted(visible),
        "texts": user["texts"], "form": form, "application": session["application"],
        "clockProvider": user["clockProvider"], "ianaTimeZone": user.get("ianaTimeZone"),
        "localeMappings": config["localeMappings"],
    }


def check_language_switch(evidence, files, scripts, config, frontend, host):
    check_scope(evidence)
    require(evidence["initialCookieCount"] == 0, "新上下文带有 Cookie")
    rows, phases = evidence["requests"], evidence["phases"]
    require(len({row["requestId"] for row in rows}) == len(rows), "请求 ID 重复")
    docs = [row for row in rows if row["kind"] == "Document"]
    loaders = [doc["loaderId"] for doc in docs]
    commits = evidence["commits"]
    paths = ["/", LOGIN, LOGIN]
    require(len(loaders) == len(set(loaders)) == 3 and all(loaders)
            and [row["loaderId"] for row in phases] == loaders
            and [row["loaderId"] for row in commits] == loaders
            and [(row["origin"], row["path"]) for row in commits] == [(frontend, path) for path in paths]
            and all(doc["sequence"] < commit["sequence"] for doc, commit in zip(docs, commits)),
            "缺少三个独立且已提交的主文档")
    require(any(row["loaderId"] == loaders[0] and row["route"] == frontend + LOGIN
                and commits[0]["sequence"] < row["sequence"] < docs[1]["sequence"]
                for row in evidence["sameDocumentRoutes"]), "首次登录路由未在根文档内完成")
    require(all(row["loaderId"] in loaders for row in rows if row["path"] in INIT or row["kind"] == "Script"),
            "存在无法关联验收文档的初始化或脚本请求")
    actions = evidence["actions"]
    require(len(actions) == 2, "缺少两次语言链接动作")
    for index, action in enumerate(actions):
        session = one_request([row for row in rows if row["loaderId"] == loaders[index]], SESSION, "GET")
        require(action["kind"] == CULTURES[index + 1] and action["loaderId"] == loaders[index]
                and session["finishedSequence"] < action["sequence"] < docs[index + 1]["sequence"],
                "语言链接动作、所属文档或重载顺序不符")
    for row in evidence["preflight"]:
        require(row["origin"] == host and row["path"] in INIT[1:] and row["status"] == 204,
                "CORS 预检来源、路径或状态不符")
    for index in range(len(PHASES)):
        check_language_phase(index, evidence, files, scripts, config, frontend, host)


def read_language_links(page):
    links = page.locator("account-languages a:visible")
    titles = []
    for link in links.all():
        title = link.locator("span[title]").get_attribute("title")
        require(isinstance(title, str) and bool(title.strip()), "可见语言链接缺少显示名")
        titles.append(title)
    require(len(set(titles)) == len(titles), "可见语言链接显示名重复")
    return titles, links


def browser_language_switch(browser, frontend, host, original, files, config, label, evidence):
    entry = EntryScripts()
    html = (original / "index.html").read_text()
    entry.feed(html)
    fonts = set(re.findall(r"https://fonts\.gstatic\.com/s/sourcesanspro/[A-Za-z0-9_./-]+\.woff2", html))
    require(sum(path.startswith("/main-") for path in entry.paths) == 1
            and sum(path.startswith("/scripts-") for path in entry.paths) == 1,
            "每侧 index 须引用一个主入口和一个全局脚本")
    if label == "pair":
        require("/" + GLOBAL in entry.paths, "双包 index 缺少候选全局脚本")
        entry.paths.append("/" + CHUNK)
    with browser.new_context(**BROWSER_OPTIONS) as context:
        evidence["activePhase"] = PHASES[0]
        evidence["initialCookieCount"] = len(context.cookies())
        require(evidence["initialCookieCount"] == 0, "新匿名上下文存在 Cookie")
        page = context.new_page()
        page.set_default_timeout(16000)
        traffic = LanguageTraffic(page, evidence, frontend, host, files, {"id": None}, fonts)
        page.goto(frontend + "/", wait_until="domcontentloaded")
        for index, name in enumerate(PHASES):
            evidence["activePhase"] = name
            loader = traffic.wait_for_phase(index, entry.paths)
            page.wait_for_url(frontend + LOGIN, wait_until="domcontentloaded")
            phase = {"name": name, "loaderId": loader, "route": page.url if page.url == frontend + LOGIN else "other"}
            evidence["phases"].append(phase)
            traffic.read_phase(name, loader)
            phase["form"] = read_form(page)
            phase["visibleLanguages"], links = read_language_links(page)
            phase.update(traffic.navigation_timing())
            browser_language = page.evaluate("navigator.language")
            phase["browserLanguage"] = browser_language if browser_language == BROWSER_OPTIONS["locale"] else "other"
            cookies = context.cookies(frontend + LOGIN)
            cultures = [cookie["value"] for cookie in cookies if cookie["name"] == LANGUAGE_COOKIE]
            phase["languageCookie"] = (None if not cultures else
                                       cultures[0] if len(cultures) == 1 and cultures[0] in ("fr", "en") else "other")
            phase["tenantCookiePresent"] = any(cookie["name"].lower() == TENANT_COOKIE.lower() for cookie in cookies)
            phase["authCookie"] = has_auth_cookie(cookie["name"] for cookie in cookies)
            check_scope(evidence)
            check_language_phase(index, evidence, files, entry.paths, config, frontend, host)
            if index + 1 < len(PHASES):
                target = CULTURES[index + 1]
                link = links.filter(has=page.get_by_title(DISPLAY[target], exact=True))
                require(link.count() == 1, "目标语言链接缺失或重复")
                traffic.action(target, loaderId=loader)
                link.click()
        check_language_switch(evidence, files, entry.paths, config, frontend, host)
        evidence["activePhase"] = "complete"


def check_language_database(state, identity, migrations):
    require(state["identity"] == identity, "SQL 实际库与专用新库身份不符")
    require([row["migrationId"] for row in state["migrations"]] == migrations, "SQL 迁移历史不符")
    rows = state["languageRows"]
    require(rows == [{"name": name, "displayName": title, "tenantId": None, "isDisabled": False, "isDeleted": False}
                     for name, title in DISPLAY.items()], "SQL 缺少唯一启用且未删除的宿主 en、fr 语言种子")


class LanguageSwitchRun(TenantSwitchRun):
    @staticmethod
    def finish_report(report):
        return finish_switch(report, PHASES)

    def __init__(self, args):
        super().__init__(args)
        self.report.update(workflow="angular19-anonymous-language-switch", interpreter=sys.executable)
        self.report["notRun"] = ["登录提交", "已鉴权语言切换", "租户语言配置", "其他文化", "其他平台", "发行"]

    def backend_input(self):
        launches = super().backend_input()
        self.report["profileSources"].extend(artifact(ROOT / "eng" / name, ROOT) for name in (
            "r5_angular_anonymous_language_switch.py", "r5_angular_anonymous_tenant_switch.py"))
        return launches

    def frontend_input(self, label):
        source = super().frontend_input(label)
        if label == "pair":
            self.report["sides"][label]["input"] = source[2]
            require_sealed(source[2]["packages"])
        return source

    def observe_browser(self, browser, frontend, host, original, files, config, label, evidence):
        try:
            browser_language_switch(browser, frontend, host, original, files, config, label, evidence)
        finally:
            evidence["contextClosed"] = not browser.contexts
        require(evidence["contextClosed"], "本侧 Chrome 上下文仍存在")

    def database_state(self, side):
        state = {
            "identity": self.database.identify(side.name),
            "migrations": self.database.query(side.name, """
SELECT MigrationId AS migrationId, ProductVersion AS productVersion
FROM dbo.__EFMigrationsHistory ORDER BY MigrationId
"""),
            "languageRows": self.database.query(side.name, """
SELECT Name AS name, DisplayName AS displayName, TenantId AS tenantId,
       IsDisabled AS isDisabled, IsDeleted AS isDeleted
FROM dbo.AbpLanguages
WHERE TenantId IS NULL AND Name IN (N'en', N'fr')
ORDER BY Name
"""),
        }
        check_language_database(state, side.identity, self.migration_ids)
        return state


if __name__ == "__main__":
    raise SystemExit(LanguageSwitchRun(parse_arguments(__doc__)).execute())
