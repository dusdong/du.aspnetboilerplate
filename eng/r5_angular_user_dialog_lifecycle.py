#!/usr/bin/env python3
"""在两套冻结 Angular 19 前端对照验收新建用户、取消与确认删除。"""

import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from r3_template_browser import USERS
from r3_web_host import artifact
from r5_angular_anonymous_bootstrap import LABELS, TEMPLATE, endpoint, parse_arguments
from r5_angular_anonymous_user_configuration import ConfigurationRun, check_exchange
from r5_angular_service_proxies import PROXY, ProxyTraffic, browser_workflow, check_search
from r5_conf01_test_browser import VERSION, verify_browser
from verify import ROOT, VerificationError, require

CREATE = "/api/services/app/User/Create"
DELETE = "/api/services/app/User/Delete"
WRITES = {CREATE: "POST", DELETE: "DELETE"}
SAVED = "Saved successfully"
DELETED = "Successfully deleted"
WORKFLOW = "angular19-user-dialog-lifecycle"
ACTIONS = ("save", "openCancel", "cancel", "openConfirm", "yes")
PHASES = ("beforeCreate", "afterCreate", "afterCancel", "afterDelete")
FOOTER_STATES = {"empty": (True, False), "ready": (False, False), "pending": (True, True)}
REQUIRED_CREATE_FIELDS = ("name", "surname", "userName", "password", "confirmPassword", "emailAddress")
CLICK_TAG = "ui01:trusted-click"
TOAST_TAG = "ui01:visible-toast"

FOOTER_SAMPLE = """({form, fields, stage}) => {
    const visible = element => element?.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
    const modal = form.closest('modal-container.show');
    const dialog = form.closest('.modal-dialog');
    if (!modal || !dialog || !visible(form)) return false;
    // 读取布局，确保打开弹窗引起的 CSS 过渡已纳入动画列表。
    dialog.getBoundingClientRect();
    if ([...modal.getAnimations(), ...dialog.getAnimations()]
        .some(animation => animation.pending || animation.playState === 'running')) return false;

    const controls = fields.map(name => form.querySelector(`input[name="${name}"][required]`));
    const angularStatus = element => {
        for (const state of ['pending', 'valid', 'invalid']) {
            if (element?.classList.contains(`ng-${state}`)) return state;
        }
        return null;
    };
    const formStatus = angularStatus(form);
    const controlStatuses = controls.map(angularStatus);
    if (!formStatus || controlStatuses.some(status => !status || status === 'pending')) return false;
    const empty = stage === 'empty';
    if (empty ? controls.some(control => control.value !== '') :
        controls.some((control, index) => !control.value || controlStatuses[index] !== 'valid')) return false;

    const save = form.querySelector('abp-modal-footer button[type=submit]');
    const cancel = form.querySelector('abp-modal-footer button[type=button]');
    return {
        readiness: {modalShown: true, dialogAnimating: false, formStatus,
                    registeredRequiredControls: controlStatuses.length, requiredValues: empty ? 'empty' : 'filled'},
        buttons: {
            saveLabel: visible(save) ? save.innerText.trim() : null,
            cancelLabel: visible(cancel) ? cancel.innerText.trim() : null,
            saveDisabled: save?.matches(':disabled') ?? null,
            cancelDisabled: cancel?.matches(':disabled') ?? null
        }
    };
}"""

TOAST_OBSERVER = """({tag, messages}) => {
    const seen = new WeakMap();
    const sample = () => {
        for (const toast of document.querySelectorAll('.swal2-popup.swal2-toast')) {
            const body = toast.querySelector('.swal2-html-container');
            const message = body?.innerText.trim();
            if (!messages.includes(message) ||
                !body.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) continue;
            if (!seen.has(toast)) seen.set(toast, new Set());
            if (seen.get(toast).has(message)) continue;
            seen.get(toast).add(message);
            console.debug(tag, message);
        }
    };
    new MutationObserver(sample).observe(document.body, {
        childList: true, subtree: true, attributes: true, characterData: true
    });
    document.addEventListener('animationend', sample, true);
    sample();
}"""


def dto_identity(dto):
    return {key: dto.get(key) for key in ("id", "userName")}


def target_for(run_id, side):
    name = f"ui01-{side}-{run_id}"
    return {"userName": name, "name": "UI01", "surname": f"{side}-{run_id}",
            "emailAddress": f"{name}@example.invalid"}


def check_preflight(targets, matches):
    require(set(targets) == set(LABELS) == set(matches), "两个本轮目标的 SQL 预读缺项")
    for key in ("userName", "emailAddress", "surname"):
        require(len({targets[side][key].casefold() for side in LABELS}) == len(LABELS),
                f"两侧目标的 {key} 重复")
    for side in LABELS:
        require(matches[side] == [], f"{side} 的本轮目标在 SQL 中已存在，写入前受阻")


def check_row(rows, target, identity, session, *, deleted=False):
    require(type(identity["id"]) is int and identity["id"] > 0 and identity["id"] != session["userId"]
            and identity["userName"] == target["userName"], "创建或列表用户不是本侧新普通用户")
    require(len(rows) == 1, "没有找到唯一的本轮 SQL 用户行")
    expected = target | {"id": identity["id"], "tenantId": session["tenantId"],
                         "isDeleted": deleted, "roleCount": 0}
    require(rows[0] == expected, "SQL 用户 ID、用户名、租户、角色或软删除状态不符")


def check_footer(sample, stage):
    empty = stage == "empty"
    require(sample["readiness"] == {
        "modalShown": True, "dialogAnimating": False, "formStatus": "invalid" if empty else "valid",
        "registeredRequiredControls": len(REQUIRED_CREATE_FIELDS), "requiredValues": "empty" if empty else "filled",
    }, f"创建表单 {stage} 阶段的可见就绪证据不符")
    save, cancel = FOOTER_STATES[stage]
    require(sample["buttons"] == {"saveLabel": "Save", "cancelLabel": "Cancel",
                                 "saveDisabled": save, "cancelDisabled": cancel},
            f"创建页脚 {stage} 阶段的可见按钮状态不符")


def sample_footer(page, form, samples, sequence, stage, *, pending_request=None):
    element = form.element_handle(timeout=2000)
    try:
        # 浏览器在首次就绪时同一次 DOM 读取中返回两个按钮的实际状态。
        handle = page.wait_for_function(FOOTER_SAMPLE, arg={
            "form": element, "stage": stage, "fields": REQUIRED_CREATE_FIELDS,
        }, timeout=2000)
        try:
            sample = handle.json_value()
        finally:
            handle.dispose()
    finally:
        element.dispose()
    sample["sampled"] = next(sequence)
    if pending_request is not None:
        sample["pendingRequest"] = pending_request
    samples[stage] = sample
    check_footer(sample, stage)


def check_toasts(toasts, message, after, before, count):
    observed = [row for row in toasts if row["message"] == message and after < row["sequence"] < before]
    require(len(observed) == count, f"{message} 阶段内新出现的可见通知数量不符")
    return observed


def check_confirmation(dialog, target):
    require(dialog == {"title": "Are you sure?", "text": f"User {target['name']} {target['surname']} will be deleted.",
                       "cancel": "Cancel", "confirm": "Yes", "cancelEnabled": True, "confirmEnabled": True},
            "英语确认框的标题、用户全名或可操作按钮不符")


def check_write(writes, path, after, before, *, user_id=None):
    rows = [row for row in writes if row["path"] == path and row["sent"] < before]
    require(not any(row["sent"] <= after for row in rows), f"{path} 在按钮点击前已发起")
    require(len(rows) == 1, f"{path} 须恰好发起一次，实际 {len(rows)} 次")
    row, = rows
    if user_id is not None:
        require(row.get("ids") == [str(user_id)], "删除查询参数 Id 不是本侧本轮用户")
    reply = row.get("reply") or {}
    statuses = (200,) if path == CREATE else (200, 204)
    require(row.get("forwarded") is True and not row.get("redirected") and not row.get("failed")
            and reply.get("id") == row["id"] and reply.get("sameEndpoint") is True
            and reply.get("cors") is True and reply.get("status") in statuses and reply.get("success") is True
            and row["sent"] < reply["sequence"] <= row["finished"] < before,
            f"{path} 缺少同一实际请求的成功业务回执")
    return row


def check_fresh_search(search, action, prior_requests, keyword, identity=None):
    require(search["request"] not in prior_requests and action < search["sent"] < search["finished"] < search["sampled"],
            "筛选记录复用了旧请求或旧页面采样")
    check_search(search, keyword, [identity] if identity else [])


def check_lifecycle(evidence, target):
    life = evidence["lifecycle"]
    clicks, writes, toasts = life["clicks"], life["writes"], life["toasts"]
    require(tuple(row["action"] for row in clicks) == ACTIONS, "缺少连续且唯一的真实按钮点击证据")
    marks = {row["action"]: row["sequence"] for row in clicks}
    end = life["terminal"]
    create = check_write(writes, CREATE, marks["save"], end)
    identity = create["reply"]["identity"]
    delete = check_write(writes, DELETE, marks["yes"], end, user_id=identity["id"])
    footer = life["footer"]
    for stage in ("empty", "ready", "pending"):
        check_footer(footer[stage], stage)
    require(footer["pending"].get("pendingRequest") == create["id"]
            and footer["empty"]["sampled"] < footer["ready"]["sampled"] < marks["save"] < create["sent"]
            < footer["pending"]["sampled"] < create["released"] < create["reply"]["sequence"],
            "待提交及真实待完成的页脚读数时序不符")
    require(life["createClosed"] and life["cancelClosed"] and life["confirmClosed"], "操作后弹窗没有关闭")
    for dialog in ("cancelDialog", "confirmDialog"):
        check_confirmation(life[dialog], target)
    check_toasts(toasts, SAVED, create["reply"]["sequence"], marks["openCancel"], 1)
    check_toasts(toasts, DELETED, marks["openCancel"], marks["openConfirm"], 0)
    check_toasts(toasts, DELETED, delete["reply"]["sequence"], end, 1)
    searches = life["searches"]
    stages = (("beforeCreate", life["initialSearch"], marks["save"], None),
              ("afterCreate", create["reply"]["sequence"], marks["openCancel"], identity),
              ("afterCancel", life["cancelSearch"], marks["openConfirm"], identity),
              ("afterDelete", delete["reply"]["sequence"], end, None))
    seen = set()
    for stage, action, limit, match in stages:
        search = searches[stage]
        check_fresh_search(search, action, seen, target["userName"], match)
        require(search["sampled"] < limit, f"{stage} 的请求或可见列表不属于当前操作")
        seen.add(search["request"])
    require(marks["cancel"] < life["cancelSearch"] < marks["openConfirm"], "取消后的重新筛选时序不符")
    session = life["session"]
    for phase in ("afterCreate", "afterCancel", "afterDelete"):
        row = life["sql"][phase]
        require(searches[phase]["sampled"] < row["sampled"] < end, "SQL 读回没有对应当次列表")
        check_row(row["rows"], target, identity, session, deleted=phase == "afterDelete")
    require(life["adminStillValid"] is True, "终态 SQL 无有效的 Default 管理员")
    return {"pagination": [searches[phase]["paginatorTotal"] for phase in PHASES],
            "buttons": {phase: item["buttons"] for phase, item in footer.items()},
            "writeCounts": {"create": 1, "deleteBeforeYes": 0, "deleteAfterYes": 1},
            "notifications": [SAVED, DELETED], "softDeleted": True, "adminStillValid": True}


class DialogTraffic(ProxyTraffic):
    def __init__(self, page, frontend, host, label, evidence, seed, target):
        self.target = target
        self.life = evidence["lifecycle"] = {
            "writes": [], "clicks": [], "toasts": [], "footer": {}, "searches": {}, "sql": {},
        }
        self.active_writes = {}
        self.paused = None
        self.delete_id = None
        super().__init__(page, frontend, host, label, evidence, seed)
        evidence["contextId"] = self.cdp.send("Target.getTargetInfo")["targetInfo"].get("browserContextId")
        require(evidence["contextId"], "Chrome 未返回本侧隐私上下文标识")
        self.cdp.on("Network.loadingFailed", self.failed_write)
        self.cdp.on("Runtime.consoleAPICalled", self.console)
        self.cdp.on("Fetch.requestPaused", self.request_paused)
        self.cdp.send("Runtime.enable")
        # 对实际写接口加保护；只有合法的创建请求会保持暂停到页脚采样。
        self.cdp.send("Fetch.enable", {"patterns": [{"urlPattern": host + path + "*"} for path in WRITES]})

    def request(self, event):
        super().request(event)
        request = event["request"]
        origin, path = endpoint(request["url"])
        key = event["requestId"]
        if origin == self.host and path == USERS and key in self.requests and request["method"] == "GET":
            fields = parse_qs(urlsplit(request["url"]).query, keep_blank_values=True)
            keyword = next((value for name, value in fields.items() if name.lower() == "keyword"), [])
            if keyword == [self.target["userName"]]:
                self.requests[key]["keyword"] = keyword
        if origin != self.host or request["method"] != WRITES.get(path):
            return
        row = {"id": key, "path": path, "sent": next(self.sequence),
               "redirected": "redirectResponse" in event}
        if path == DELETE:
            row["ids"] = parse_qs(urlsplit(request["url"]).query, keep_blank_values=True).get("Id", [])
        if key in self.active_writes:
            self.active_writes[key]["redirected"] = True
        self.active_writes[key] = row
        self.life["writes"].append(row)

    def response(self, event):
        super().response(event)
        key = event["requestId"]
        if row := self.active_writes.get(key):
            response = event["response"]
            headers = {name.lower(): value for name, value in response["headers"].items()}
            row["reply"] = {"id": key, "sequence": next(self.sequence), "status": response["status"],
                            "sameEndpoint": endpoint(response["url"]) == (self.host, row["path"]),
                            "cors": headers.get("access-control-allow-origin") == self.frontend}

    def finished(self, event):
        super().finished(event)
        if row := self.active_writes.get(event["requestId"]):
            row["finished"] = next(self.sequence)

    def failed_write(self, event):
        if row := self.active_writes.get(event["requestId"]):
            row["failed"] = True

    def console(self, event):
        args = [item.get("value") for item in event["args"]]
        if len(args) != 2 or event["type"] != "debug":
            return
        tag, message = args
        if tag == CLICK_TAG and message in ACTIONS:
            self.life["clicks"].append({"action": message, "sequence": next(self.sequence)})
        if tag == TOAST_TAG and message in (SAVED, DELETED):
            self.life["toasts"].append({"message": message, "sequence": next(self.sequence)})

    def clicked(self, action):
        return any(row["action"] == action for row in self.life["clicks"])

    def request_paused(self, event):
        request = event["request"]
        origin, path = endpoint(request["url"])
        fetch_id = event["requestId"]
        if origin != self.host or request["method"] != WRITES.get(path):
            self.cdp.send("Fetch.continueRequest", {"requestId": fetch_id})
            return
        row = self.active_writes.get(event.get("networkId"))
        if row and path == CREATE and self.clicked("save") and self.paused is None:
            try:
                submitted = json.loads(request.get("postData", "null"))
            except ValueError:
                submitted = None
            expected = self.target | {"isActive": True, "roleNames": []}
            if isinstance(submitted, dict) and all(submitted.get(key) == value for key, value in expected.items()):
                self.paused = fetch_id, row, monotonic()
                return
        if (row and path == DELETE and self.clicked("yes") and self.delete_id is not None
                and row["ids"] == [str(self.delete_id)]):
            row["forwarded"] = True
            self.cdp.send("Fetch.continueRequest", {"requestId": fetch_id})
            return
        if row:
            row["forwarded"] = False
        self.cdp.send("Fetch.failRequest", {"requestId": fetch_id, "errorReason": "Aborted"})

    def click(self, selector, action):
        selector.evaluate("""(element, [tag, action]) => {
            element.addEventListener('click', event => {
                if (event.isTrusted) console.debug(tag, action);
            }, {capture: true, once: true});
        }""", [CLICK_TAG, action], timeout=4000)
        selector.click(timeout=4000)
        self.wait_until(lambda: self.clicked(action), f"缺少真实按钮点击 {action}", 2)

    def wait_until(self, condition, message, seconds=6):
        deadline = monotonic() + seconds
        while monotonic() < deadline:
            if condition():
                return
            self.page.wait_for_timeout(25)
        require(False, message)

    def release_create(self, read_pending):
        self.wait_until(lambda: self.paused is not None, "未收到可放行的本侧真实创建请求")
        fetch_id, row, paused_at = self.paused
        try:
            read_pending(row["id"])
            require(monotonic() - paused_at < 5, "创建请求暂停超过 5 秒")
        except Exception:
            self.cdp.send("Fetch.failRequest", {"requestId": fetch_id, "errorReason": "Aborted"})
            raise
        row.update(forwarded=True, released=next(self.sequence))
        self.cdp.send("Fetch.continueRequest", {"requestId": fetch_id})

    def receipt(self, path, after, user_id=None):
        def finished():
            found = [row for row in self.life["writes"] if row["path"] == path and row["sent"] > after]
            return found and all(row.get("finished") or row.get("failed") for row in found)

        self.wait_until(finished, f"{path} 未收到实际 Host 回执", 16)
        self.read_write_replies()
        return check_write(self.life["writes"], path, after, next(self.sequence), user_id=user_id)

    def read_write_replies(self):
        for row in self.life["writes"]:
            reply = row.get("reply")
            if not reply or not row.get("finished") or "success" in reply:
                continue
            path = row["path"]
            if path == DELETE and reply["status"] == 204:
                reply.update(success=True, empty=True)
                continue
            reply["success"] = False
            if reply["status"] == 200:
                # 只保留业务结果状态及创建返回的目标 ID 和用户名。
                payload = json.loads(self.body(row))
                dto = payload.get("result")
                reply["success"] = (payload.get("success") is True and payload.get("error") is None
                                    and payload.get("unAuthorizedRequest") is not True
                                    and (isinstance(dto, dict) if path == CREATE else dto is None))
                if path == CREATE and isinstance(dto, dict):
                    reply["identity"] = dto_identity(dto)


def exercise_users(traffic, phase, read_target, read_admin):
    from playwright.sync_api import expect

    page, life, target = traffic.page, traffic.life, traffic.target
    user_name = target["userName"]
    life["session"] = traffic.evidence["phases"]["authenticate"]["session"]
    require(page.evaluate("abp.localization.currentLanguage.name") == "en", "当前 Users 页面语言不是英语")
    life["language"] = "en"
    page.evaluate(TOAST_OBSERVER, {"tag": TOAST_TAG, "messages": [SAVED, DELETED]})
    rows = page.locator("p-table tbody tr:visible").filter(has=page.locator("td:nth-child(2)"))
    pager = page.locator("p-paginator .p-paginator-current:visible")
    keyword = page.locator("input[name=keyword]")
    loader = traffic.document()

    def phase_start(name):
        traffic.evidence["phase"] = name

    def search(stage, after, identity=None):
        action = {"phase": stage, "sequence": after}
        row = traffic.read(loader, USERS, action)
        body = traffic.business(row)
        check_exchange(row, traffic.label, traffic.host, USERS, loader, action=after,
                       before=next(traffic.sequence), business=True)
        sample = life["searches"][stage] = dict(
            request=row["id"], sent=row["sent"], finished=row["finished"], keyword=row["keyword"],
            isActiveSpecified=row["isActiveSpecified"], totalCount=body.get("totalCount"),
            items=[dto_identity(item) for item in body["items"]],
        )
        total = int(identity is not None)
        try:
            expect(rows).to_have_count(total, timeout=4000)
            expect(pager).to_have_text(f"Total: {total}", timeout=4000)
        except AssertionError:
            # 保留页面实际读数，供现场和离线反例使用同一判定。
            pass
        text = pager.inner_text(timeout=1000).strip() if pager.count() == 1 else None
        match = re.fullmatch(r"Total:\s*(\d+)", text or "")
        sample.update(userNameCells=[value.strip() for value in rows.locator("td:first-child").all_text_contents()],
                      paginatorVisible=pager.count() == 1, paginatorText=text,
                      paginatorTotal=int(match[1]) if match else None, sampled=next(traffic.sequence))
        require(keyword.input_value() == user_name and traffic.document() == loader
                and page.url == traffic.frontend + "/app/users", "列表读数不属于本侧当前筛选页面")
        prior = {item["request"] for key, item in life["searches"].items() if key != stage}
        check_fresh_search(sample, after, prior, user_name, identity)

    def read_sql(name, identity, deleted=False):
        found = read_target(identity["id"])
        life["sql"][name] = {"rows": found, "sampled": next(traffic.sequence)}
        check_row(found, target, identity, life["session"], deleted=deleted)

    def net_mark(name):
        return next(row["sequence"] for row in life["clicks"] if row["action"] == name)

    def no_delete():
        require(not any(row["path"] == DELETE for row in life["writes"]), "点击 Yes 前出现删除请求")

    def no_write():
        require(not life["writes"], "保存前出现用户写请求")

    phase_start("beforeCreate")
    require(phase["totalCount"] >= 1, "Users 初始列表未出现种子")
    life["sql"]["beforeCreate"] = {"rows": read_target(None), "sampled": next(traffic.sequence)}
    require(life["sql"]["beforeCreate"]["rows"] == [], "本侧用户创建前 SQL 已存在目标")
    keyword.fill(user_name)
    life["initialSearch"] = next(traffic.sequence)
    keyword.press("Enter")
    search("beforeCreate", life["initialSearch"])
    no_write()

    phase_start("createDialog")
    trigger = page.locator("section.content-header a.bg-blue:visible")
    require(trigger.count() == 1, "Users 页面缺少唯一可见的 Create 入口")
    life["createTrigger"] = trigger.inner_text(timeout=1000).strip()
    require(life["createTrigger"] == "Create", "新建入口英语文字不符")
    trigger.click(timeout=4000)
    form = page.locator("form:visible").filter(has=page.locator("input[name=confirmPassword]"))
    require(form.count() == 1, "新建入口未打开唯一可见用户创建表单")
    save = form.locator("abp-modal-footer").get_by_role("button", name="Save", exact=True)
    sample_footer(page, form, life["footer"], traffic.sequence, "empty")
    password = "Ui01!" + secrets.token_hex(8)
    for name, value in (target | {"password": password, "confirmPassword": password}).items():
        form.locator(f"input[name={name}]").fill(value)
    sample_footer(page, form, life["footer"], traffic.sequence, "ready")
    no_write()
    phase_start("createSubmit")
    traffic.click(save, "save")
    traffic.release_create(lambda request_id: sample_footer(
        page, form, life["footer"], traffic.sequence, "pending", pending_request=request_id))
    create = traffic.receipt(CREATE, net_mark("save"))
    identity = create["reply"]["identity"]
    form.wait_for(state="hidden", timeout=5000)
    life["createClosed"] = True
    traffic.wait_until(lambda: any(row["message"] == SAVED and row["sequence"] > create["reply"]["sequence"]
                                   for row in life["toasts"]), "缺少新显示的保存通知")
    phase_start("afterCreate")
    search("afterCreate", create["reply"]["sequence"], identity)
    read_sql("afterCreate", identity)
    no_delete()

    modal = page.locator(".swal2-popup.swal2-modal:visible")

    def open_dialog(click_name, dialog_name):
        row = rows.filter(has=page.get_by_text(user_name, exact=True))
        expect(row.locator("td").nth(1)).to_have_text(f"{target['name']} {target['surname']}")
        expect(row.locator("td").nth(2)).to_have_text(target["emailAddress"])
        delete_button = row.locator("button.bg-danger:visible")
        require(delete_button.count() == 1 and delete_button.inner_text(timeout=1000).strip() == "Delete",
                "本侧行缺少唯一可见的英语删除按钮")
        traffic.click(delete_button, click_name)
        modal.wait_for(state="visible", timeout=4000)
        cancel_button = modal.locator("button.swal2-cancel:visible")
        yes_button = modal.locator("button.swal2-confirm:visible")
        life[dialog_name] = {
            "title": modal.locator(".swal2-title:visible").inner_text(timeout=3000).strip(),
            "text": modal.locator(".swal2-html-container:visible").inner_text(timeout=3000).strip(),
            "cancel": cancel_button.inner_text(timeout=3000).strip(),
            "confirm": yes_button.inner_text(timeout=3000).strip(),
            "cancelEnabled": cancel_button.is_enabled(timeout=3000),
            "confirmEnabled": yes_button.is_enabled(timeout=3000),
        }
        check_confirmation(life[dialog_name], target)
        no_delete()
        return cancel_button, yes_button

    phase_start("cancelDialog")
    cancel_button, _ = open_dialog("openCancel", "cancelDialog")
    traffic.click(cancel_button, "cancel")
    modal.wait_for(state="hidden", timeout=5000)
    life["cancelClosed"] = True
    phase_start("afterCancel")
    life["cancelSearch"] = next(traffic.sequence)
    keyword.press("Enter")
    search("afterCancel", life["cancelSearch"], identity)
    read_sql("afterCancel", identity)
    no_delete()
    check_toasts(life["toasts"], DELETED, net_mark("openCancel"), next(traffic.sequence), 0)

    phase_start("confirmDialog")
    _, yes_button = open_dialog("openConfirm", "confirmDialog")
    traffic.delete_id = identity["id"]
    traffic.click(yes_button, "yes")
    delete = traffic.receipt(DELETE, net_mark("yes"), identity["id"])
    modal.wait_for(state="hidden", timeout=5000)
    life["confirmClosed"] = True
    traffic.wait_until(lambda: any(row["message"] == DELETED and row["sequence"] > delete["reply"]["sequence"]
                                   for row in life["toasts"]), "缺少新显示的删除通知")
    phase_start("afterDelete")
    search("afterDelete", delete["reply"]["sequence"], None)
    read_sql("afterDelete", identity, deleted=True)
    life["adminStillValid"] = read_admin()
    # 询问活的主文档，处理终态 SQL 查询期间排队的 Chrome 事件。
    require(traffic.document() == loader, "Users 终态的主文档改变")
    traffic.read_write_replies()
    life["terminal"] = next(traffic.sequence)
    life["comparison"] = check_lifecycle(traffic.evidence, target)


def finish_report(report):
    sides = report["sides"]
    completed = {side: row["observation"]["lifecycle"]["comparison"]
                 for side, row in sides.items() if row["status"] == "passed"}
    contexts = {side: sides[side]["observation"].get("contextId") for side in completed}
    independent = all(contexts.values()) and len(set(contexts.values())) == len(LABELS)
    report["comparison"] = {"equal": len(completed) == len(LABELS)
                            and completed["public"] == completed["pair"],
                            "independentContexts": independent, "sides": completed}
    passed = independent and report["comparison"]["equal"] and not report.get("cleanupError") and not report.get("inputError")
    report.update(status="passed" if passed else "failed", exitCode=0 if passed else 1)


class UserDialogRun(ConfigurationRun):
    finish_report = staticmethod(finish_report)

    def __init__(self, args):
        args.test_browser = False
        super().__init__(args)
        self.targets = {label: target_for(self.run_id, label) for label in LABELS}
        for label, target in self.targets.items():
            self.report["sides"][label]["target"] = target
        self.report["workflow"] = WORKFLOW

    def backend_input(self):
        launches = super().backend_input()
        self.report["testBrowser"] = verify_browser(self.args.chrome)
        template = ROOT / "module-zero-core-template"
        proxy = subprocess.run(["git", "-C", str(template), "rev-parse", f"{TEMPLATE}:angular/{PROXY}"],
                               capture_output=True, text=True, check=True).stdout.strip()
        self.report["fixedProxy"] = {"commit": TEMPLATE, "path": PROXY, "gitBlob": proxy}
        self.report["profileSources"].extend(artifact(Path(__file__).with_name(name), ROOT) for name in (
            "r5_angular_user_dialog_lifecycle.py", "r5_angular_service_proxies.py", "r5_conf01_test_browser.py"))
        return launches

    def database_state(self, side):
        require(self.database.identify(side.name) == side.identity, "SQL 实际库与专用新库身份不符")
        return {"identity": side.identity, **self.database.seed(side.name, self.migration_ids)}

    def sql_target(self, side, target, user_id):
        require(self.database.identify(side.name) == side.identity, "SQL 读回的实际库与专用新库不符")
        return self.database.query(side.name, """
SELECT u.Id AS id, u.UserName AS userName, u.TenantId AS tenantId,
       u.Name AS name, u.Surname AS surname, u.EmailAddress AS emailAddress,
       u.IsDeleted AS isDeleted,
       (SELECT COUNT(*) FROM dbo.AbpUserRoles AS r WHERE r.UserId = u.Id) AS roleCount
FROM dbo.AbpUsers AS u
WHERE u.UserName = %s OR u.NormalizedUserName = UPPER(%s)
   OR u.EmailAddress = %s OR u.NormalizedEmailAddress = UPPER(%s) OR u.Id = %s
ORDER BY u.Id
""", (target["userName"], target["userName"], target["emailAddress"], target["emailAddress"], user_id))

    def sources_for_host(self, side, sources):
        self.side = side
        self.report["shared"]["targetPreflight"] = found = {
            label: self.sql_target(side, target, None) for label, target in self.targets.items()}
        check_preflight(self.targets, found)
        return sources

    def observe_browser(self, browser, frontend, host, original, files, config, label, evidence):
        from pymssql import Error as SqlError

        require(browser.version == VERSION, "Chrome 进程版本与已核验的浏览器不符")
        seed = self.report["shared"]["databaseBeforeBrowser"]
        target = self.targets[label]
        record = self.report["sides"][label]

        def users_workflow(traffic, phase):
            try:
                self.verify_host_database(self.side, record)
                exercise_users(traffic, phase, lambda user_id: self.sql_target(self.side, target, user_id),
                               lambda: self.database_state(self.side) == seed)
            except SqlError as exc:
                raise VerificationError(f"本侧专用 SQL 读回失败 {type(exc).__name__}") from None

        try:
            browser_workflow(browser, frontend, host, files, label, evidence, seed, self.seed_password,
                             traffic_factory=lambda *args: DialogTraffic(*args, target), users_workflow=users_workflow)
        except AssertionError:
            # Playwright 断言正文可能包含现场表单内容，只保留已登记的阶段。
            raise VerificationError("当前页面的可见条件在时限内未成立") from None
        finally:
            evidence["contextClosed"] = not browser.contexts
        require(evidence["contextClosed"], "本侧 Chrome 上下文仍存在")


if __name__ == "__main__":
    raise SystemExit(UserDialogRun(parse_arguments(__doc__)).execute())
