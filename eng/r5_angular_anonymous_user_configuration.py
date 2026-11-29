#!/usr/bin/env python3
"""固定 Angular 19 模板 CONF-01 正常消费路径与证据判定。"""

import argparse
import base64
from itertools import count
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import parse_qs, urlsplit

from r3_template_browser import AUTH, SESSION, TENANT_API, USER_CONFIG, USERS
from r3_template_sql import ADMIN, PERMISSION
from r3_web_host import artifact
from r5_angular_anonymous_bootstrap import (
    ANGULAR_INVENTORY, APP_CONFIG, BROWSER_OPTIONS, LABELS, LOGIN, PACKAGES, PAIR_FILES, TEMPLATE,
    EntryScripts, digest, endpoint, parse_arguments,
)
from r5_angular_anonymous_tenant_switch import TenantSwitchRun, check_host_target, read_dialog, read_tenant_ui
from r5_conf01_test_browser import (
    COLLECTOR_FILES, browser_identity, install_collector, launch_options, open_collector, prepare_collector,
    sample_storage, verify_browser,
)
from verify import ROOT, VerificationError, require

PHASES = ("initialHost", "tenant", "login", "initialList", "emptySearch", "adminSearch", "logout")
DOCUMENT_PHASES = ("initialHost", "tenant", "login", "logout")
LIST_PHASES = ("initialList", "emptySearch", "adminSearch")
THEME = "App.UiTheme"
ZERO = "conf01-no-match-74b89e231"
USERS_ROUTE = "/app/users"
AUTH_COOKIES = ("Abp.AuthToken", "enc_auth_token")
METHODS = {APP_CONFIG: "GET", USER_CONFIG: "GET", SESSION: "GET", TENANT_API: "POST", AUTH: "POST", USERS: "GET"}
WORKFLOW = "angular19-anonymous-user-configuration"
LOGOUT_REQUESTS = (USER_CONFIG, SESSION)
LAZY_SCRIPT = re.compile(r"/chunk-[A-Za-z0-9_-]+\.js")


def require_sealed(packages):
    errors = []
    for package in PACKAGES:
        item = packages.get(package, {})
        if item.get("matchesSealedArchive") is not True:
            sha = item.get("sha256")
            actual = sha if isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha) else "未知"
            errors.append(f"{package} 的实物 SHA-256 {actual} 未通过封存匹配")
    require(not errors, "；".join(errors))


def check_database(state, identity):
    require(state["identity"] == identity, "SQL 实际库与专用新库身份不符")
    tenant, account = state["tenant"], state["account"]
    require(type(tenant["tenantId"]) is int and tenant["tenantId"] > 0 and tenant["tenancyName"] == "Default"
            and type(account["userId"]) is int and account["userId"] > 0 and account["userName"] == ADMIN
            and type(account["roleId"]) is int and account["roleId"] > 0 and account["roleName"] == "Admin"
            and account["permission"] == PERMISSION, "SQL 缺少有效的 Default/admin 种子或 Pages.Users 授权")
    require(type(state["themeOverrides"]) is int and state["themeOverrides"] == 0, "SQL 存在宿主题覆盖")
    require(state["matches"] == {ZERO: [], ADMIN: [{"id": account["userId"], "userName": ADMIN}]},
            "SQL 搜索未给出零命中与唯一租户管理员")


class LogoutEvidenceError(VerificationError):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def cookie_states(rows, allowed_states):
    if not isinstance(rows, list) or not all(
        isinstance(row, dict) and set(row) == {"name", "path", "state"}
        and row["name"] in AUTH_COOKIES and isinstance(row["path"], str) and row["path"].startswith("/")
        and row["state"] in allowed_states for row in rows
    ):
        raise LogoutEvidenceError("nonconforming", "认证 Cookie 状态字段无效")
    # 状态投影不保留分区。同名同路径只要有一条非空，归并结果就为非空。
    priority = {"absent": 0, "empty": 1, "nonempty": 2}
    states = {}
    for row in rows:
        key, state = (row["name"], row["path"]), row["state"]
        if priority[state] > priority.get(states.get(key), -1):
            states[key] = state
    return states


def associated_cookie_states(rows):
    return cookie_states([{key: item[key] for key in ("name", "path", "state")} for item in rows],
                         ("empty", "nonempty"))


def check_request_receipt(receipt, expected):
    if receipt is None:
        raise LogoutEvidenceError("missing", "未采集新初始化请求的实发认证状态")
    if not isinstance(receipt, dict) or set(receipt) - {"scope", "before", "after", "requests"}:
        raise LogoutEvidenceError("nonconforming", "认证 Cookie 观测字段无效")
    if receipt.get("scope") != expected:
        raise LogoutEvidenceError("wrong_scope", "认证 Cookie 观测的运行、侧或主文档归属不符")
    before, after = receipt.get("before"), receipt.get("after")
    for rows in (before, after):
        if rows is not None:
            cookie_states(rows, ("absent", "empty", "nonempty"))
    requests = receipt.get("requests")
    if requests is None or (isinstance(requests, dict) and set(requests) < set(LOGOUT_REQUESTS)):
        raise LogoutEvidenceError("missing", "缺少退出后新初始化请求的实发认证状态")
    if not isinstance(requests, dict) or set(requests) != set(LOGOUT_REQUESTS):
        raise LogoutEvidenceError("nonconforming", "新初始化请求的实发认证状态字段无效")
    for path, row in requests.items():
        if not isinstance(row, dict) or set(row) != {"requestId", "bearer", "nonemptyAuthCookie"}:
            raise LogoutEvidenceError("nonconforming", "新初始化请求的实发认证状态字段无效")
        if row["requestId"] != expected["requests"][path]:
            raise LogoutEvidenceError("wrong_scope", "退出后新初始化请求的认证状态归属不符")
        if row["bearer"] is not False or row["nonemptyAuthCookie"] is not False:
            raise LogoutEvidenceError("nonconforming", "退出后新初始化请求的实发认证状态不符")


def check_context_cookie_storage(receipt, expected, request_projection):
    if receipt is None:
        raise LogoutEvidenceError("missing", "缺少同一浏览器上下文的退出前后完整认证 Cookie 存储清单")
    if not isinstance(receipt, dict) or set(receipt) - {"scope", "before", "after"}:
        raise LogoutEvidenceError("nonconforming", "完整认证 Cookie 存储清单字段无效")
    scope = {key: expected[key] for key in ("side", "runId", "beforeLoader", "loader")}
    if receipt.get("scope") != scope:
        raise LogoutEvidenceError("wrong_scope", "完整认证 Cookie 存储清单的运行、侧或主文档归属不符")
    snapshots = {}
    for phase in ("before", "after"):
        snapshot = receipt.get(phase)
        if snapshot is None or isinstance(snapshot, dict) and (
            snapshot.get("complete") is None or snapshot["complete"] is False
        ):
            raise LogoutEvidenceError("missing", "退出前或退出后的认证 Cookie 存储清单未覆盖整个浏览器上下文")
        if not isinstance(snapshot, dict) or set(snapshot) != {"complete", "entries"} or snapshot["complete"] is not True:
            raise LogoutEvidenceError("nonconforming", "完整认证 Cookie 存储快照字段无效")
        snapshots[phase] = cookie_states(snapshot["entries"], ("empty", "nonempty"))
    if {name for (name, _), state in snapshots["before"].items() if state == "nonempty"} != set(AUTH_COOKIES):
        raise LogoutEvidenceError("nonconforming", "全上下文存储中退出前两种认证 Cookie 的非空基线不符")
    if "nonempty" in snapshots["after"].values():
        raise LogoutEvidenceError("nonconforming", "退出后全上下文存储仍有非空认证 Cookie")
    projected_before = request_projection.get("before") if isinstance(request_projection, dict) else None
    if isinstance(projected_before, list) and any(
        isinstance(row, dict) and row.get("state") == "nonempty"
        and isinstance(row.get("path"), str) and row.get("name") in AUTH_COOKIES
        and snapshots["before"].get((row["name"], row["path"])) != "nonempty"
        for row in projected_before
    ):
        raise LogoutEvidenceError("nonconforming", "完整存储清单与退出前的非空 Cookie 关联状态冲突")
    projected_after = request_projection.get("after") if isinstance(request_projection, dict) else None
    if isinstance(projected_after, list) and any(
        isinstance(row, dict) and row.get("state") == "nonempty" for row in projected_after
    ):
        raise LogoutEvidenceError("nonconforming", "完整存储清单与退出后的非空 Cookie 关联状态冲突")


def known_value(mapping, key, expected):
    if key not in mapping:
        return "omitted"
    value = mapping[key]
    if value is None:
        return None
    return value if type(value) is type(expected) and value == expected else "invalid"


def permission_table(mapping):
    return ({"object": True, "permission": known_value(mapping, PERMISSION, "true")}
            if isinstance(mapping, dict) else {"object": False})


def config_fields(payload, seed):
    session = payload.get("session") or {}
    auth = payload.get("auth") or {}
    values = (payload.get("setting") or {}).get("values") or {}
    language = ((payload.get("localization") or {}).get("currentLanguage") or {})
    return {
        "tenantId": known_value(session, "tenantId", seed["tenant"]["tenantId"]),
        "userId": known_value(session, "userId", seed["account"]["userId"]),
        "defined": permission_table(auth.get("allPermissions")),
        "granted": permission_table(auth.get("grantedPermissions")),
        "theme": known_value(values, THEME, "red"), "language": known_value(language, "name", "en"),
    }


def session_fields(payload, seed):
    session = {}
    for name, expected in (("tenant", {"id": seed["tenant"]["tenantId"], "tenancyName": "Default"}),
                           ("user", {"id": seed["account"]["userId"], "userName": ADMIN})):
        entity = payload.get(name)
        session[name] = ({field: known_value(entity, field, value) for field, value in expected.items()}
                         if isinstance(entity, dict) else (None if entity is None else "invalid"))
    return session


def associated_session_cookies(event):
    associated = event.get("associatedCookies")
    if not isinstance(associated, list):
        return None
    cookies = []
    for association in associated:
        cookie = association["cookie"]
        name = cookie.get("name")
        if name not in AUTH_COOKIES:
            continue
        path, blocked, size = cookie.get("path"), association.get("blockedReasons"), cookie.get("size")
        name_size = len(name.encode("ascii"))
        if (not isinstance(path, str) or not path.startswith("/") or not isinstance(blocked, list)
                or type(size) is not int or size < name_size):
            return None
        # Chromium 的 size 是名称和值的字节数之和。只保留空或非空状态。
        state = "nonempty" if size > name_size else "empty"
        cookies.append({"name": name, "path": path, "state": state, "sent": not blocked})
    return cookies


class ConfigurationTraffic:
    """将阶段证据绑定到主框架、Chrome loader 和实际请求标识。"""

    def __init__(self, page, frontend, host, label, evidence, seed, scripts):
        self.page, self.frontend, self.host, self.label = page, frontend, host, label
        self.evidence, self.seed, self.scripts = evidence, seed, scripts
        self.sequence = count(1)
        self.requests = {}
        self.wire = {}
        self.auth_observation = True
        self.cdp = page.context.new_cdp_session(page)
        evidence.update(requests=[], actions=[], phases={}, pageErrors=0)
        page.on("pageerror", lambda _error: evidence.update(pageErrors=evidence["pageErrors"] + 1))
        self.frame = self.cdp.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
        self.cdp.on("Network.requestWillBeSent", self.request)
        self.cdp.on("Network.requestWillBeSentExtraInfo", self.extra)
        self.cdp.on("Network.responseReceived", self.response)
        self.cdp.on("Network.loadingFinished", self.finished)
        self.cdp.send("Network.enable", {"maxTotalBufferSize": 32 * 1024 * 1024,
                                      "maxResourceBufferSize": 8 * 1024 * 1024, "enableDurableMessages": True})
        self.cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})

    def document(self):
        return self.cdp.send("Page.getFrameTree")["frameTree"]["frame"]["loaderId"]

    def request(self, event):
        if event.get("frameId") != self.frame:
            return
        request = event["request"]
        origin, path = endpoint(request["url"])
        kind, method = event.get("type"), request["method"]
        document = kind == "Document" and origin == self.frontend
        lazy_script = kind == "Script" and origin == self.frontend and LAZY_SCRIPT.fullmatch(path) is not None
        tracked = ((origin == self.host and path in (USER_CONFIG, SESSION, TENANT_API, AUTH, USERS))
                   or (origin == self.frontend and path in (APP_CONFIG, *self.scripts)))
        if not (document or tracked or lazy_script) or method == "OPTIONS":
            return
        key = event["requestId"]
        if key in self.requests:
            self.requests[key]["redirected"] = True
            return
        row = {"side": self.label, "id": key, "loader": event["loaderId"], "origin": origin, "path": path,
               "method": method, "document": document, "sent": next(self.sequence), "redirected": "redirectResponse" in event}
        if path == USERS:
            query = parse_qs(urlsplit(request["url"]).query, keep_blank_values=True)
            fields = {key.lower(): value for key, value in query.items()}
            keyword = fields.get("keyword", [])
            row["keyword"] = keyword if keyword in ([], [""], [ZERO], [ADMIN]) else "invalid"
            row["isActiveSpecified"] = "isactive" in fields
        self.requests[key] = row
        self.evidence["requests"].append(row)
        prior = self.wire.pop(key, None)
        if prior is not None and self.tracks_session(row):
            row["wire"] = prior

    def tracks_session(self, row):
        return (row["document"]
                or row["origin"] == self.frontend and LAZY_SCRIPT.fullmatch(row["path"]) is not None
                or row["origin"] == self.host and row["path"] in (*LOGOUT_REQUESTS, USERS))

    def extra(self, event):
        key = event["requestId"]
        row = self.requests.get(key)
        if row and not self.tracks_session(row):
            return
        names = {name.lower() for name in event["headers"]}
        cookies = associated_session_cookies(event)
        if self.auth_observation:
            authorization = next((event["headers"][name] for name in event["headers"]
                                  if name.lower() == "authorization"), "")
            wire = {"bearer": bool(re.fullmatch(r"Bearer\s+\S+", authorization, re.I)),
                    "authorization": bool(authorization),
                    "nonemptyAuthCookie": None if cookies is None else
                    any(cookie["sent"] and cookie["state"] == "nonempty" for cookie in cookies)}
        else:
            # 正常退出后的新初始化只观察实发头名，无需访问其值。
            wire = {"authorizationHeaderPresent": "authorization" in names}
        if cookies is not None:
            wire["sessionCookies"] = cookies
            wire["sessionCookiesConflict"] = "cookie" not in names and any(cookie["sent"] for cookie in cookies)
        if row:
            row["wire"] = wire
        else:
            # Chrome 可先交付实发头事件，挂接到后到的同一请求 ID。
            self.wire[key] = wire

    def response(self, event):
        row = self.requests.get(event["requestId"])
        if row:
            response = event["response"]
            headers = {key.lower(): value for key, value in response["headers"].items()}
            row["reply"] = {"id": event["requestId"], "loader": event["loaderId"], "side": self.label,
                            "sequence": next(self.sequence), "status": response["status"],
                            "sameEndpoint": endpoint(response["url"]) == (row["origin"], row["path"]),
                            "cors": headers.get("access-control-allow-origin") == self.frontend}

    def finished(self, event):
        if row := self.requests.get(event["requestId"]):
            row["finished"] = next(self.sequence)

    def action(self, phase):
        loader = self.document()
        self.evidence["actions"].append({"phase": phase, "side": self.label,
                                         "loader": loader, "sequence": next(self.sequence)})
        return self.evidence["actions"][-1]

    def read(self, loader, path, action, *, document=False):
        deadline = time.monotonic() + 16
        while time.monotonic() < deadline:
            rows = [row for row in self.requests.values() if row["loader"] == loader and row["sent"] > action["sequence"]
                    and (row["document"] if document else row["path"] == path)]
            if len(rows) == 1 and rows[0].get("finished"):
                row, = rows
                return row
            require(len(rows) < 2, f"{action['phase']} 有重复的 {path} 请求")
            self.page.wait_for_timeout(30)
        require(False, f"{action['phase']} 缺少完整的 {path} 请求")

    def body(self, row):
        require(row["path"] != AUTH, "认证回包只记录状态")
        body = self.cdp.send("Network.getResponseBody", {"requestId": row["id"]})
        return base64.b64decode(body["body"]) if body["base64Encoded"] else body["body"].encode()

    def wait_document(self, action):
        deadline = time.monotonic() + 16
        while time.monotonic() < deadline:
            loader = self.document()
            if any(row["document"] and row["loader"] == loader and row["sent"] > action["sequence"]
                   for row in self.requests.values()):
                return
            self.page.wait_for_timeout(30)
        require(False, f"{action['phase']} 没有提交新主文档")

    def business(self, row):
        payload = json.loads(self.body(row))
        result = payload.get("result") if isinstance(payload, dict) else None
        row["reply"]["success"] = (isinstance(result, dict) and payload.get("success") is True
                                   and payload.get("error") is None and payload.get("unAuthorizedRequest") is not True)
        require(row["reply"]["success"], f"{row['path']} 未返回成功的业务结果")
        return result

    def record_document(self, action, route, phase):
        page = self.page
        loader = self.document()
        phase.update(loader=loader, route=urlsplit(page.url).path)
        row = self.read(loader, "Document", action, document=True)
        phase["document"] = row["id"]
        row["reply"]["sha256"] = digest(self.body(row))
        phase["initialization"] = {}
        for path in (APP_CONFIG, *self.scripts, USER_CONFIG, SESSION):
            row = self.read(loader, path, action)
            phase["initialization"][path] = row["id"]
            if path == USER_CONFIG:
                phase["getAll"] = config_fields(self.business(row), self.seed)
            elif path == SESSION:
                phase["session"] = session_fields(self.business(row), self.seed)
            else:
                row["reply"]["sha256"] = digest(self.body(row))
        phase["page"] = page.evaluate("""({permission, theme}) => {
            const own = (values, key, expected) => {
                if (!values || !Object.hasOwn(values, key)) return 'omitted';
                return values[key] === expected ? expected : 'invalid';
            };
            const table = values => values && typeof values === 'object' && !Array.isArray(values)
                ? {object: true, permission: own(values, permission, 'true')} : {object: false};
            const granted = abp.auth.isGranted(permission);
            const currentTheme = abp.setting.get(theme);
            const tenantId = abp.multiTenancy.getTenantIdCookie();
            const language = abp.localization.currentLanguage.name;
            return {defined: table(abp.auth.allPermissions), granted: table(abp.auth.grantedPermissions),
                    isGranted: typeof granted === 'boolean' ? granted : 'invalid',
                    theme: own(abp.setting.values, theme, 'red'),
                    themeApi: currentTheme === 'red' ? 'red' : 'invalid',
                    tenantCookie: Number.isSafeInteger(tenantId) ? tenantId : tenantId == null ? null : 'invalid',
                    language: language === 'en' ? 'en' : 'invalid',
                    navigation: performance.getEntriesByType('navigation')[0]?.type};
        }""", {"permission": PERMISSION, "theme": THEME})
        phase["sampleLoader"] = self.document()
        phase["sampled"] = next(self.sequence)
        phase["route"] = route if page.url == self.frontend + route else "invalid"


def check_exchange(row, side, origin, path, loader, *, action, before, business=False):
    reply = row["reply"]
    require(row["side"] == reply["side"] == side and row["loader"] == reply["loader"] == loader
            and row["id"] == reply["id"] and row["origin"] == origin and row["path"] == path
            and row["method"] == METHODS.get(path, "GET")
            and action < row["sent"] < reply["sequence"] < row["finished"] < before
            and row["redirected"] is False and reply["sameEndpoint"] is True
            and reply["status"] == 200, f"{path} 的请求或回包归属、顺序或状态不符")
    if business:
        require(reply["cors"] is True and (path == AUTH or reply["success"] is True),
                f"{path} 跨源或业务成功回执不符")


def check_documents(evidence, label, frontend, host, expected, seed, phases, actions, requests):
    initial = actions["initialHost"]["loader"]
    loaders = [phases[name]["loader"] for name in DOCUMENT_PHASES]
    require(len(set(loaders)) == 4 and initial not in loaders, "需要四份各自独立的新主文档")
    documents = [row["id"] for row in evidence["requests"] if row["document"]]
    require(documents == [phases[name]["document"] for name in DOCUMENT_PHASES], "实际主文档数量或顺序不符")
    for index, name in enumerate(DOCUMENT_PHASES):
        evidence["checkingPhase"] = name
        phase, action = phases[name], actions[name]
        loader, sampled = phase["loader"], phase["sampled"]
        logged, selected = name == "login", index > 0
        document = requests[phase["document"]]
        route = "/app/about" if logged else LOGIN
        document_path = LOGIN if name == "tenant" else "/"
        require(action["loader"] == (loaders[index - 1] if index else initial)
                and phase["sampleLoader"] == loader and phase["route"] == route
                and phase["page"]["navigation"] == ("reload" if name == "tenant" else "navigate"),
                f"{name} 页面采样归属、路由或导航不符")
        if name in ("tenant", "login"):
            path = TENANT_API if name == "tenant" else AUTH
            transition = requests[phase["transition"]]
            require([row["id"] for row in evidence["requests"] if row["path"] == path] == [transition["id"]],
                    f"{name} 必须只有一次实际业务 POST")
            check_exchange(transition, label, host, path, action["loader"],
                           action=action["sequence"], before=document["sent"], business=True)
            if name == "tenant":
                require(phase["tenantPost"] == {"state": 1, "tenantId": seed["tenant"]["tenantId"]}
                        and phase["submittedDefault"] is True, "租户弹窗提交或租户可用性回包不符")
        check_exchange(document, label, frontend, document_path, loader, action=action["sequence"], before=sampled)
        require(document["reply"]["sha256"] == expected["index.html"], f"{name} 主文档摘要不符")
        require(set(phase["initialization"]) == set(expected) - {"index.html"} | {USER_CONFIG, SESSION},
                f"{name} 初始化证据缺失")
        for path, request_id in phase["initialization"].items():
            row = requests[request_id]
            require([other["id"] for other in evidence["requests"] if other["loader"] == loader and other["path"] == path]
                    == [request_id], f"{name} 初始化请求缺失或重复")
            business = path in (USER_CONFIG, SESSION)
            check_exchange(row, label, host if business else frontend, path, loader,
                           action=document["sent"], before=sampled, business=business)
            if not business:
                require(row["reply"]["sha256"] == expected[path], f"{name} 静态响应摘要不符")
            elif name != "logout":
                wire = row.get("wire", {})
                require(wire.get("authorization") is logged and wire.get("bearer") is logged
                        and (logged or wire.get("nonemptyAuthCookie") is False),
                        f"{name} {path} 实发身份状态不符")
        tenant_id = seed["tenant"]["tenantId"] if selected else None
        user_id = seed["account"]["userId"] if logged else None
        get_all, session, page = (phase[key] for key in ("getAll", "session", "page"))
        require(get_all["tenantId"] == tenant_id and get_all["userId"] == user_id and session == {
            "tenant": {"id": tenant_id, "tenancyName": "Default"} if selected else None,
            "user": {"id": user_id, "userName": ADMIN} if logged else None,
        }, f"{name} GetAll 或 Session 与 SQL 身份不符")
        for source in (get_all, page):
            require(source["defined"] == {"object": True, "permission": "true"},
                    f"{name} Pages.Users 定义不符")
            require(source["granted"] == {"object": True, "permission": "true" if logged else "omitted"},
                    f"{name} Pages.Users 授予不符")
        require(page["isGranted"] is logged and page["tenantCookie"] == tenant_id
                and get_all["language"] == page["language"] == "en", f"{name} 页面权限、租户或语言不符")
        if not selected:
            require(get_all["theme"] == page["theme"] == page["themeApi"] == "red", "宿主 App.UiTheme 不符")
        if not logged:
            require(phase["formVisible"] is True and phase["formEmpty"] is True
                    and phase["tenantLabel"] == ("Default" if selected else None), f"{name} 空登录表单或租户显示不符")


def check_lists(evidence, label, host, seed, phases, actions, requests):
    loader = phases["login"]["loader"]
    require([row["id"] for row in evidence["requests"] if row["path"] == USERS]
            == [phases[name]["request"] for name in LIST_PHASES], "初始和两次筛选的列表请求数量或顺序不符")
    for name, keyword in zip(LIST_PHASES, (None, ZERO, ADMIN)):
        evidence["checkingPhase"] = name
        phase, action = phases[name], actions[name]
        row = requests[phase["request"]]
        check_exchange(row, label, host, USERS, loader, action=action["sequence"],
                       before=phase["sampled"], business=True)
        require(row["isActiveSpecified"] is False
                and (row["keyword"] == [keyword] if keyword else row["keyword"] in ([], [""])),
                f"{name} Keyword 或 IsActive 请求参数不符")
        require(row.get("wire", {}).get("bearer") is True, f"{name} 列表实发请求缺少 Bearer")
        require(phase["loader"] == action["loader"] == loader and phase["route"] == USERS_ROUTE,
                f"{name} 列表 DOM 不属于同一登录文档上的 Users 路由")
        total, items = phase["totalCount"], phase["items"]
        require(type(total) is int and total >= len(items) and all(type(item["id"]) is int for item in items),
                f"{name} 列表响应结构不符")
        if keyword:
            require(items == seed["matches"][keyword] and total == len(items), f"{name} 列表响应与 SQL 不符")
        require(phase["userNameCells"] == [item["userName"] for item in items], f"{name} 列表真实数据行与响应不符")
    require(phases["emptySearch"]["userNameCells"] == [] and phases["adminSearch"]["userNameCells"] == [ADMIN],
            "同页筛选数据行未从零变一")


def check_normal_workflow(evidence, label, frontend, host, expected, seed):
    evidence.pop("normalPathPassed", None)
    evidence["checkingPhase"] = "scope"
    phases, action_rows = evidence["phases"], evidence["actions"]
    actions = {action["phase"]: action for action in action_rows}
    requests = {row["id"]: row for row in evidence["requests"]}
    require(tuple(actions) == PHASES and len(action_rows) == len(PHASES)
            and all(action["side"] == label for action in action_rows)
            and all(a["sequence"] < b["sequence"] for a, b in zip(action_rows, action_rows[1:]))
            and len(requests) == len(evidence["requests"]) and evidence["pageErrors"] == 0,
            "侧、阶段、请求标识或页面错误不符")
    for name, next_name in zip(PHASES, PHASES[1:]):
        require(phases[name]["sampled"] < actions[next_name]["sequence"], "阶段的页面证据陈旧或越界")
    check_documents(evidence, label, frontend, host, expected, seed, phases, actions, requests)
    check_lists(evidence, label, host, seed, phases, actions, requests)
    evidence["normalPathPassed"] = True
    evidence.pop("checkingPhase")


def logout_scope(evidence, label, run_id):
    logout = evidence["phases"]["logout"]
    return {
        "side": label, "runId": run_id, "beforeLoader": evidence["phases"]["login"]["loader"],
        "loader": logout["loader"], "requests": {path: logout["initialization"][path] for path in LOGOUT_REQUESTS},
    }


def browser_logout_observation(evidence, scope):
    """用同一次正常导航和初始化的关联事件填入可证状态。"""
    phases = evidence["phases"]
    rows = {row["id"]: row for row in evidence["requests"]}
    logged_in = rows[phases["login"]["document"]]
    actions = {row["phase"]: row["sequence"] for row in evidence["actions"]}
    candidates_before = [
        row for row in rows.values()
        if row["loader"] == scope["beforeLoader"] and row["origin"] == logged_in["origin"]
        and LAZY_SCRIPT.fullmatch(row["path"])
        and actions["initialList"] < row["sent"] < row.get("finished", 0) < actions["logout"]
        and row["method"] == "GET" and row["redirected"] is False and row["reply"]["status"] == 200
    ]
    before_row = max(candidates_before, key=lambda row: row["sent"], default=None)
    document_id = phases["logout"]["document"]
    document = rows[document_id]
    request_rows = {path: rows[request_id] for path, request_id in scope["requests"].items()}
    after_rows = [document, *request_rows.values()]
    if (not all(row["loader"] == scope["loader"] and row["side"] == scope["side"] for row in after_rows)
            or before_row is not None and before_row["side"] != scope["side"]):
        raise LogoutEvidenceError("wrong_scope", "浏览器 Cookie 关联事件归属不符")

    before_id = before_row["id"] if before_row else None
    observed_rows = [before_row, *after_rows] if before_row else after_rows
    snapshots = {row["id"]: row.get("wire", {}).get("sessionCookies") for row in observed_rows}
    conflicts = any(row.get("wire", {}).get("sessionCookiesConflict") is True for row in observed_rows)
    before = snapshots.get(before_id)
    states_before = associated_cookie_states(before or [])
    observed_before = None if before is None else [
        {"name": name, "path": path, "state": state} for (name, path), state in states_before.items()]
    states_after = associated_cookie_states([item for row in after_rows for item in snapshots[row["id"]] or []])
    after = []
    for name, path in sorted(states_after.keys() | states_before.keys()):
        if state := states_after.get((name, path)):
            after.append({"name": name, "path": path, "state": state})
        else:
            candidates = [snapshots[row["id"]] for row in after_rows
                          if row["path"] == path or row["path"].startswith(path.rstrip("/") + "/")]
            if candidates and all(snapshot is not None for snapshot in candidates):
                after.append({"name": name, "path": path, "state": "absent"})

    requests = {}
    for path, row in request_rows.items():
        wire = row.get("wire", {})
        session = snapshots[row["id"]]
        authorization = wire.get("authorizationHeaderPresent")
        if session is not None and type(authorization) is bool:
            # 实发状态逐项判断，避免把不同分区的发送状态和值状态混在一起。
            requests[path] = {"requestId": row["id"], "bearer": authorization,
                              "nonemptyAuthCookie": any(item["sent"] and item["state"] == "nonempty" for item in session)}
    return {"scope": scope, "before": observed_before, "after": after, "requests": requests,
            "basis": {"beforeRequestId": before_id, "documentRequestId": document_id, "conflict": conflicts}}


def check_logout_requests(evidence, scope):
    receipt = evidence.get("logoutAuth")
    if isinstance(receipt, dict) and "basis" in receipt:
        if receipt.get("scope") != scope:
            raise LogoutEvidenceError("wrong_scope", "浏览器 Cookie 关联事件归属不符")
        observed = browser_logout_observation(evidence, scope)
        if receipt != observed:
            raise LogoutEvidenceError("nonconforming", "退出 Cookie 状态与所归属的浏览器事件不一致")
        if observed["basis"]["conflict"]:
            raise LogoutEvidenceError("nonconforming", "关联 Cookie 与浏览器实发头名不一致")
        receipt = {key: value for key, value in receipt.items() if key != "basis"}
    if "present" in logout_authorization(evidence).values():
        raise LogoutEvidenceError("nonconforming", "退出后新初始化请求仍有 Authorization 头")
    check_request_receipt(receipt, scope)


def check_logout_observation(evidence, label, run_id, summary=None):
    scope = logout_scope(evidence, label, run_id)
    results = summary if summary is not None else {}
    errors = []
    for kind, check in (
        ("requestAuthentication", lambda: check_logout_requests(evidence, scope)),
        ("contextStorage", lambda: check_browser_storage(evidence, scope)),
    ):
        try:
            check()
        except LogoutEvidenceError as failure:
            results[kind] = {"status": failure.status, "reason": str(failure)}
            errors.append(failure)
        else:
            results[kind] = {"status": "passed"}
    if errors:
        raise errors[0]


def browser_storage_receipt(evidence, scope):
    samples = evidence.get("testBrowserSnapshots", {})
    if not isinstance(samples, dict) or set(samples) - {"initial", "before", "after"}:
        raise LogoutEvidenceError("nonconforming", "测试浏览器存储快照字段无效")
    required = {"runId", "side", "phase", "tabId", "contextId", "documentId", "complete", "entries", "loader"}
    loaders = {"initial": evidence["phases"]["initialHost"]["loader"],
               "before": scope["beforeLoader"], "after": scope["loader"]}
    anchors = []
    for phase, loader in loaders.items():
        sample = samples.get(phase)
        if sample is None:
            return None
        if (not isinstance(sample, dict) or set(sample) != required
                or type(sample["tabId"]) is not int or sample["tabId"] < 0
                or not isinstance(sample["contextId"], str) or not sample["contextId"]
                or not isinstance(sample["documentId"], str) or not sample["documentId"]
                or sample["complete"] is not True):
            raise LogoutEvidenceError("nonconforming", "测试浏览器存储快照字段无效")
        if (sample["runId"], sample["side"], sample["phase"], sample["loader"]) != (
            scope["runId"], scope["side"], phase, loader
        ):
            raise LogoutEvidenceError("wrong_scope", "测试浏览器存储快照的运行、侧或主文档归属不符")
        cookie_states(sample["entries"], ("empty", "nonempty"))
        anchors.append((sample["tabId"], sample["contextId"], sample["documentId"]))
    if len({item[:2] for item in anchors}) != 1 or len({item[2] for item in anchors}) != len(anchors):
        raise LogoutEvidenceError("wrong_scope", "测试浏览器存储快照须来自同一标签页及存储的三份主文档")
    if samples["initial"]["entries"]:
        raise LogoutEvidenceError("nonconforming", "测试浏览器的新匿名上下文已有认证 Cookie")
    return {"scope": {key: scope[key] for key in ("side", "runId", "beforeLoader", "loader")},
            **{name: {key: samples[name][key] for key in ("complete", "entries")} for name in ("before", "after")}}


def check_browser_storage(evidence, scope):
    receipt = evidence.get("logoutStorage")
    if "testBrowserSnapshots" in evidence and receipt != browser_storage_receipt(evidence, scope):
        raise LogoutEvidenceError("nonconforming", "完整存储清单与测试浏览器快照不一致")
    check_context_cookie_storage(receipt, scope, evidence.get("logoutAuth"))


def logout_authorization(evidence):
    initialization = evidence["phases"]["logout"]["initialization"]
    requests = {row["id"]: row for row in evidence["requests"]}
    states = {}
    for path in LOGOUT_REQUESTS:
        state = requests[initialization[path]].get("wire", {}).get("authorizationHeaderPresent")
        states[path] = "present" if state is True else "absent" if state is False else "unobserved"
    return states


def read_list(traffic, action, phase, rows):
    from playwright.sync_api import expect

    row = traffic.read(action["loader"], USERS, action)
    phase["request"] = row["id"]
    payload = traffic.business(row)
    phase["totalCount"] = payload.get("totalCount") if type(payload.get("totalCount")) is int else "invalid"
    phase["items"] = [{"id": item.get("id") if type(item.get("id")) is int else "invalid",
                       "userName": known_value(item, "userName", ADMIN)} for item in payload["items"]]
    try:
        expect(rows).to_have_count(len(phase["items"]), timeout=4000)
        if phase["items"] and all(item["userName"] == ADMIN for item in phase["items"]):
            expect(rows.locator("td:first-child").first).to_have_text(ADMIN, timeout=4000)
    except AssertionError:
        # 保留实际数据行并继续后续 UI 动作，由同一判定器给出失败。
        pass
    phase["userNameCells"] = [name.strip() if name.strip() == ADMIN else "invalid"
                              for name in rows.locator("td:first-child").all_text_contents()]
    phase.update(loader=traffic.document(), sampled=next(traffic.sequence), route=urlsplit(traffic.page.url).path)


def browser_workflow(browser, frontend, host, root, files, label, evidence, seed, run_id, password, extension_id=None):
    entry = EntryScripts()
    entry.feed((root / "index.html").read_text())
    scripts = [script for script in entry.paths if script.startswith(("/main-", "/scripts-"))]
    require(len(scripts) == 2, "冻结入口须引用主脚本和全局脚本")
    expected = {path: files[path.lstrip("/")] for path in ("index.html", APP_CONFIG, *scripts)}
    require(not browser.contexts, "启动新侧前存在其他浏览器上下文")
    with browser.new_context(**BROWSER_OPTIONS) as context:
        page = context.new_page()
        sampler = open_collector(context, extension_id) if extension_id else None
        if sampler:
            evidence["testBrowserSnapshots"] = {}
        page.set_default_timeout(16000)
        traffic = ConfigurationTraffic(page, frontend, host, label, evidence, seed, scripts)

        def begin(name):
            evidence["activePhase"] = name
            evidence["phases"][name] = phase = {}
            return traffic.action(name), phase

        def login_page(action, phase):
            traffic.wait_document(action)
            page.wait_for_url(frontend + LOGIN, wait_until="domcontentloaded")
            fields = page.locator(".login-card-body")
            locators = [fields.locator(selector) for selector in
                        ("h4", "[name=userNameOrEmailAddress]", "input[type=password]", "button[type=submit]")]
            for locator in locators:
                locator.wait_for(state="visible")
            phase["formVisible"] = all(locator.is_visible() for locator in locators)
            phase["formEmpty"] = all(locator.input_value() == "" for locator in locators[1:3])
            ui, link = read_tenant_ui(page)
            phase["tenantLabel"] = ui["strong"] if ui["strong"] in (None, "Default") else "invalid"
            traffic.record_document(action, LOGIN, phase)
            return link

        action, phase = begin("initialHost")
        page.goto(frontend + "/", wait_until="domcontentloaded")
        link = login_page(action, phase)
        if sampler:
            evidence["testBrowserSnapshots"]["initial"] = sample_storage(sampler, traffic, label, "initial")
        _, field, save = read_dialog(page, link, "")
        field.fill("Default")
        action, phase = begin("tenant")
        phase["submittedDefault"] = field.input_value() == "Default"
        save.click()
        post = traffic.read(action["loader"], TENANT_API, action)
        tenant_post = traffic.business(post)
        phase["transition"] = post["id"]
        phase["tenantPost"] = {"state": known_value(tenant_post, "state", 1),
                               "tenantId": known_value(tenant_post, "tenantId", seed["tenant"]["tenantId"])}
        login_page(action, phase)

        page.locator("input[name=userNameOrEmailAddress]").fill(ADMIN)
        password_input = page.locator("input[name=password]")
        password_input.fill(password)
        action, phase = begin("login")
        password_input.locator("xpath=ancestor::form").locator("button[type=submit]").click()
        authenticate = traffic.read(action["loader"], AUTH, action)
        phase["transition"] = authenticate["id"]
        page.wait_for_url(frontend + "/app/about", wait_until="domcontentloaded")
        users_link = page.locator("a[href='/app/users']:visible")
        users_link.wait_for(state="visible")
        traffic.record_document(action, "/app/about", phase)

        rows = page.locator("p-table tbody tr:visible").filter(has=page.locator("td:nth-child(2)"))
        action, phase = begin("initialList")
        users_link.click()
        page.wait_for_url(frontend + USERS_ROUTE)
        read_list(traffic, action, phase, rows)
        keyword_input = page.locator("input[name=keyword]")
        for name, keyword in zip(LIST_PHASES[1:], (ZERO, ADMIN)):
            keyword_input.fill(keyword)
            action, phase = begin(name)
            keyword_input.press("Enter")
            read_list(traffic, action, phase, rows)

        menu = page.locator(".nav-user-menu")
        menu.locator("a.nav-link").click()
        logout = menu.get_by_text("Logout", exact=True)
        logout.wait_for(state="visible")
        if sampler:
            evidence["testBrowserSnapshots"]["before"] = sample_storage(sampler, traffic, label, "before")
        action, phase = begin("logout")
        traffic.auth_observation = False
        traffic.wire.clear()
        logout.click()
        login_page(action, phase)
        if sampler:
            evidence["testBrowserSnapshots"]["after"] = sample_storage(sampler, traffic, label, "after")

        check_normal_workflow(evidence, label, frontend, host, expected, seed)
        scope = logout_scope(evidence, label, run_id)
        evidence["logoutAuth"] = browser_logout_observation(evidence, scope)
        if sampler:
            evidence["logoutStorage"] = browser_storage_receipt(evidence, scope)


def finish_configuration(report):
    sides = report["sides"]
    normal = {}
    for label, side in sides.items():
        observation = side.get("observation", {})
        observation.pop("cleanupPassed", None)
        if side["status"] == "passed":
            if "testBrowser" in report:
                observation.setdefault("testBrowserSnapshots", {})
            normal_wire = logout_authorization(observation)
            side["logoutEvidence"] = {"authorizationHeader": normal_wire}
            try:
                check_logout_observation(observation, label, report["runId"], side["logoutEvidence"])
            except LogoutEvidenceError as failure:
                side["logoutEvidence"]["status"] = failure.status
                side.update(status="failed", phase="browser", reason=str(failure))
                observation["checkingPhase"] = "logoutCookieEvidence"
            else:
                side["logoutEvidence"]["status"] = "passed"
        side["notRun"] = [name for name in PHASES if name not in observation.get("phases", {})]
        if side["status"] == "failed":
            side["failedStage"] = (side.get("failedStage") or observation.get("checkingPhase")
                                   or observation.get("activePhase") or side.get("phase"))
        if observation.get("normalPathPassed") is True:
            phases = observation["phases"]
            normal[label] = {
                "configuration": [{key: phases[name][key] for key in ("getAll", "session", "page")}
                                  for name in DOCUMENT_PHASES],
                "lists": [{key: phases[name][key] for key in ("totalCount", "items", "userNameCells")}
                          for name in LIST_PHASES],
            }
    both_passed = all(sides[label]["status"] == "passed" for label in LABELS)
    if both_passed and "testBrowser" in report:
        context_ids = {sides[label]["observation"]["testBrowserSnapshots"]["initial"]["contextId"] for label in LABELS}
        if len(context_ids) != len(LABELS):
            reason = "双侧复用了同一测试浏览器上下文"
            for side in sides.values():
                side.update(status="failed", phase="browser", reason=reason, failedStage="logoutCookieEvidence")
                side["logoutEvidence"].update(status="wrong_scope", contextStorage={"status": "wrong_scope", "reason": reason})
            both_passed = False
    comparison = "not_run"
    if len(normal) == len(LABELS):
        comparison = "equal" if normal["public"] == normal["pair"] else "different"
    report["normalPathComparison"] = comparison
    report["comparison"] = {"status": comparison if both_passed else "not_run"}
    if report.get("cleanupError"):
        status = "cleanup_failed"
    elif report.get("inputError") or any(sides[label]["status"] == "input_incomparable" for label in LABELS):
        status = "input_incomparable"
    elif both_passed:
        status = "passed" if comparison == "equal" else "cross_side_difference"
    else:
        status = "both_failed" if all(sides[label]["status"] == "failed" for label in LABELS) else "one_side_failed"
    report.update(status=status, exitCode=0 if status == "passed" else 1)
    return report["exitCode"]


def review_side(directory, report, label, seed):
    side = report["sides"][label]
    source, frontend = side["input"], side["frontend"]
    inventory = PAIR_FILES if label == "pair" else ANGULAR_INVENTORY
    require(source["productionSha256"] == inventory and source["productionFiles"] == 1193
            and side["originalUnchanged"] is True, "前端冻结输入身份不符")
    if label == "pair":
        require_sealed(source["packages"])
        require(all(source["packages"][name]["sha256"] == values[-1] for name, values in PACKAGES.items()),
                "双包侧的归档摘要不符")
    pid = report["shared"]["processes"]["Web.Host"]["pid"]
    require(side["hostPid"] == pid and side["databaseIdentity"] == seed["identity"], "分侧 Host 或 SQL 身份不符")
    check_host_target(side["hostSqlSessions"], pid, seed["identity"])
    manifest = frontend["served"]
    require(manifest["path"] == f"{label}-served-files.json", "分侧服务清单标识不符")
    data = (directory / manifest["path"]).read_bytes()
    require(digest(data) == manifest["sha256"], "分侧服务清单摘要不符")
    served = json.loads(data)
    files = served["files"]
    require(len(files) == 1193 and served["sha256"] == frontend["inventorySha256"], "分侧服务清单身份不符")
    entries = ["/" + path for path in files if re.fullmatch(r"(?:main|scripts)-[A-Za-z0-9_-]+\.js", path)]
    require(len(entries) == 2, "分侧服务清单的入口脚本不符")
    expected = {path: files[path.lstrip("/")] for path in ("index.html", APP_CONFIG, *entries)}
    host = frontend["configChanges"]["remoteServiceBaseUrl"]["after"]
    require(side["observation"]["contextClosed"] is True, "分侧 Chrome 上下文终态缺失")
    return frontend["address"], host, expected


def check_review_cleanup(report):
    cleanup = report.get("cleanup")
    require(isinstance(cleanup, dict), "正式报告缺少资源终态")
    require(cleanup.get("temporaryDirectoriesRemaining") == [], "临时目录终态缺失或仍有残留")
    require(all(cleanup.get(key) is True for key in ("chromeStopped", "sqlRemoved", "sqlVolumesRemoved", "sqlPortReleased")),
            "Chrome 或专用 SQL 资源终态缺失或未清理")

    processes = report["shared"]["processes"]
    backend = ("Web.Host", "Migrator")
    codes = {name: processes[name].get("exitCode") for name in backend}
    stopped = cleanup.get("backendPidsStopped")
    require(all(type(code) is int for code in codes.values()) and cleanup.get("processExitCodes") == codes
            and isinstance(stopped, dict) and all(stopped.get(name) is True for name in backend),
            "Host 或 Migrator 终态缺失或未停止")

    addresses = [processes["Web.Host"]["address"], *(
        side["frontend"]["address"] for side in report["sides"].values() if "observation" in side)]
    expected_ports = {str(urlsplit(address).port) for address in addresses}
    ports = cleanup.get("portsReleased")
    require(isinstance(ports, dict) and expected_ports <= ports.keys() and all(value is True for value in ports.values()),
            "前后端监听终态缺失或未释放")


def review_configuration(path, expected_sha):
    raw = path.read_bytes()
    require(digest(raw) == expected_sha, "正式报告 SHA-256 不符")
    report = json.loads(raw)
    require(report["source"] == "live" and report["workflow"] == WORKFLOW and report["schemaVersion"] == 1
            and report["template"]["commit"] == TEMPLATE and report["sealedOutputsUnchanged"] is True,
            "正式 CONF-01 报告身份不符")
    if "testBrowser" in report:
        require(report["testBrowser"] == browser_identity()
                and report["browser"]["version"] == report["testBrowser"]["version"], "测试浏览器报告身份不符")
    shared = report["shared"]
    seed = shared["databaseBeforeBrowser"]
    require(shared["databaseAfterBrowser"] == seed and shared["finalIdentity"] == shared["migrationIdentity"],
            "共享专用 SQL 前后读回不符")
    check_database(seed, shared["migrationIdentity"])
    if not report.get("cleanupError"):
        try:
            check_review_cleanup(report)
        except (VerificationError, KeyError, TypeError, ValueError) as failure:
            report["cleanupError"] = str(failure)
    for label in LABELS:
        side = report["sides"][label]
        evidence = side.get("observation", {})
        evidence.pop("normalPathPassed", None)
        evidence.pop("cleanupPassed", None)
        side.pop("logoutEvidence", None)
        if side["status"] == "input_incomparable":
            continue
        # 现场浏览器断言失败时，后续分侧 SQL 会话核验尚未执行。
        if side["status"] == "failed" and side.get("failedStage") != "logoutCookieEvidence":
            continue
        try:
            frontend, host, expected = review_side(path.parent, report, label, seed)
        except (VerificationError, OSError, ValueError, KeyError, TypeError) as failure:
            side.update(status="input_incomparable", phase="reviewInput", reason=str(failure))
            continue
        try:
            check_normal_workflow(evidence, label, frontend, host, expected, seed)
        except (VerificationError, KeyError, TypeError) as failure:
            side.update(status="failed", phase="reviewBrowser", reason=str(failure))
        else:
            side.pop("reason", None)
            side.pop("failedStage", None)
            side.update(status="passed", phase="reviewBrowser")
    finish_configuration(report)
    summary = {"reviewedReportSha256": expected_sha, "runId": report["runId"], "status": report["status"],
               "exitCode": report["exitCode"], "comparison": report["comparison"],
               "normalPathComparison": report["normalPathComparison"],
               "sides": {label: {key: side[key] for key in ("status", "reason", "failedStage", "logoutEvidence", "notRun")
                                 if key in side} for label, side in report["sides"].items()}}
    if report.get("cleanupError"):
        summary["cleanupError"] = report["cleanupError"]
    return summary


class ConfigurationRun(TenantSwitchRun):
    finish_report = staticmethod(finish_configuration)

    def __init__(self, args):
        super().__init__(args)
        self.report.update(workflow=WORKFLOW, interpreter=sys.executable)
        self.report.pop("notRun")
        self.extension_id = None

    def backend_input(self):
        launches = super().backend_input()
        if self.args.test_browser:
            self.report["testBrowser"] = verify_browser(self.args.chrome)
            self.report["profileSources"].extend(artifact(path, ROOT) for path in (
                Path(__file__).with_name("r5_conf01_test_browser.py"), *COLLECTOR_FILES))
        # 从固定模板提交读取本轮新库的种子值，运行记录不保存源码内容。
        user_path = ("aspnet-core/src/AbpCompanyName.AbpProjectName.Core/"
                     "Authorization/Users/User.cs")
        seed_source = subprocess.run(
            ["git", "-C", str(ROOT / "module-zero-core-template"), "show", f"{TEMPLATE}:{user_path}"],
            capture_output=True, text=True, check=True,
        ).stdout
        matches = re.findall(r'const string DefaultPassword = "([^"\\]+)";', seed_source)
        require(len(matches) == 1, "固定模板的默认种子定义缺失")
        self.seed_password, = matches
        self.secrets.append(self.seed_password)
        self.report["seedSource"] = {"commit": TEMPLATE, "path": user_path}
        self.report["profileSources"].extend(artifact(ROOT / "eng" / name, ROOT) for name in (
            "r5_angular_anonymous_user_configuration.py", "r5_angular_anonymous_tenant_switch.py", "r3_template_sql.py"))
        return launches

    def browser_launch_options(self):
        options = super().browser_launch_options()
        return launch_options(options) if self.args.test_browser else options

    def shared_runtime(self, launches, sources):
        if not self.args.test_browser:
            return super().shared_runtime(launches, sources)
        with TemporaryDirectory(prefix="home-storage-", dir=self.root) as workspace:
            self.storage_collector = Path(workspace)
            prepare_collector(self.storage_collector, self.run_id,
                              {side: f"http://127.0.0.1:{port}" for side, port in self.frontends.items()})
            return super().shared_runtime(launches, sources)

    def frontend_input(self, label):
        source = super().frontend_input(label)
        if label == "pair":
            self.report["sides"][label]["input"] = source[2]
            require_sealed(source[2]["packages"])
        return source

    def database_state(self, side):
        identity = self.database.identify(side.name)
        require(identity == side.identity, "SQL 实际库与专用新库身份不符")
        state = {"identity": identity, **self.database.seed(side.name, self.migration_ids)}
        overrides, = self.database.query(side.name, """
SELECT COUNT_BIG(*) AS [count] FROM dbo.AbpSettings
WHERE Name = %s AND TenantId IS NULL AND UserId IS NULL
""", (THEME,))
        state["themeOverrides"] = overrides["count"]
        state["matches"] = {keyword: self.database.query(side.name, """
SELECT Id AS id, UserName AS userName FROM dbo.AbpUsers
WHERE TenantId = %s AND IsDeleted = 0
  AND (CHARINDEX(%s, UserName) > 0 OR CHARINDEX(%s, Name) > 0 OR CHARINDEX(%s, EmailAddress) > 0)
ORDER BY Id
""", (state["tenant"]["tenantId"], keyword, keyword, keyword)) for keyword in (ZERO, ADMIN)}
        check_database(state, side.identity)
        return state

    def observe_browser(self, browser, frontend, host, original, files, config, label, evidence):
        seed = self.report["shared"]["databaseBeforeBrowser"]
        if self.args.test_browser and self.extension_id is None:
            self.extension_id = install_collector(browser, self.storage_collector)
        try:
            browser_workflow(browser, frontend, host, original, files, label, evidence, seed, self.run_id,
                             self.seed_password, self.extension_id)
        finally:
            evidence["contextClosed"] = not browser.contexts
        require(evidence["contextClosed"], "本侧 Chrome 上下文仍存在")


def main():
    if sys.argv[1:2] != ["review"]:
        return ConfigurationRun(parse_arguments(
            __doc__, add_options=lambda parser: parser.add_argument("--test-browser", action="store_true")
        )).execute()
    parser = argparse.ArgumentParser(description="按独立登记的摘要只读复核既有 CONF-01 正式报告")
    parser.add_argument("review", choices=("review",))
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--report-sha256", required=True)
    args = parser.parse_args()
    try:
        summary = review_configuration(args.report, args.report_sha256)
    except (VerificationError, OSError, ValueError, KeyError, TypeError) as failure:
        summary = {"status": "input_incomparable", "exitCode": 1, "reason": str(failure)}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary["exitCode"]


if __name__ == "__main__":
    raise SystemExit(main())
