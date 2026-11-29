#!/usr/bin/env python3
"""在固定 Angular 前端验收同租户重名后的 Users 表单恢复。"""

import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from types import SimpleNamespace
import xml.etree.ElementTree as ET

from r3_template_browser import USERS
from r3_template_runtime import available
from r3_web_host import artifact, write_json
from r5_angular_anonymous_bootstrap import LABELS, endpoint, parse_arguments
from r5_angular_anonymous_tenant_switch import TenantStaticServer
from r5_angular_anonymous_user_configuration import check_exchange
from r5_angular_service_proxies import browser_workflow
from r5_angular_user_dialog_lifecycle import (
    CLICK_TAG, CREATE, REQUIRED_CREATE_FIELDS, SAVED, TOAST_OBSERVER, TOAST_TAG,
    DialogTraffic, UserDialogRun, check_footer, check_fresh_search, check_row, check_toasts, dto_identity, sample_footer,
)
from r5_angular_user_error_fixture import run_fixture
from r5_conf01_test_browser import VERSION, verify_browser
from verify import ROOT, VerificationError, read_json, require, sha256

STAGES = ("prepare", "conflict", "retry")
ACTIONS = ("prepare", "conflict", "dismiss", "retry")
FRAMEWORK = "7933e71f5646d2447af3502ecbea9a3f1aba8184"
DICTIONARY = "src/Abp.ZeroCore/Zero/Localization/SourceExt/AbpZero.xml"
ERROR_POPUP = ".swal2-popup.swal2-modal:visible"
USER_ROLES = "/api/services/app/User/GetRoles"


def english_message():
    source = subprocess.run(["git", "-C", str(ROOT / "aspnetboilerplate"), "show", f"{FRAMEWORK}:{DICTIONARY}"],
                            capture_output=True, check=True).stdout
    dictionary = ET.fromstring(source)
    rows = dictionary.findall(".//text[@name='Identity.DuplicateUserName']")
    require(dictionary.attrib["culture"] == "en" and len(rows) == 1, "固定英语字典缺少唯一用户名冲突模板")
    pattern = rows[0].text or ""
    require(pattern.count("{0}") == 1, "固定英语重名模板缺少唯一用户名格式项")
    return pattern


def targets_for(run_id, label):
    return {stage: {"userName": f"e01-{stage}-{label}-{run_id}", "name": "Error01",
                    "surname": f"{stage}-{label}-{run_id}",
                    "emailAddress": f"e01-{stage}-{label}-{run_id}@example.invalid"}
            for stage in ("prepare", "retry")}


def check_preflight(targets, matches):
    expected = {(label, stage) for label in LABELS for stage in ("prepare", "retry")}
    require({(label, stage) for label, side in targets.items() for stage in side} == expected
            and {(label, stage) for label, side in matches.items() for stage in side} == expected,
            "两侧目标 SQL 预读缺项")
    for field in ("userName", "emailAddress"):
        require(len({targets[label][stage][field].casefold() for label, stage in expected}) == len(expected),
                f"本轮目标的 {field} 重复")
    require(all(matches[label][stage] == [] for label, stage in expected), "本轮目标在 SQL 中已存在")


def check_receipt(row, stage, loader, after, before, message):
    reply = row.get("reply") or {}
    require(row.get("loader") == loader and row.get("forwarded") is True
            and not row.get("redirected") and not row.get("failed")
            and reply.get("id") == row["id"] and reply.get("sameEndpoint") is True and reply.get("cors") is True
            and after < row["sent"] < reply["sequence"] <= row["finished"] < before,
            f"{stage} 缺少与真实点击及当前文档对应的创建回执")
    if stage == "conflict":
        payload = reply.get("body") or {}
        error = payload.get("error") or {}
        require(reply.get("status") == 500
                and (reply.get("contentType") or "").split(";")[0].strip().lower() == "application/json"
                and payload.get("__abp") is True and payload.get("success") is False
                and payload.get("unAuthorizedRequest") is False and payload.get("result") is None
                and (payload.get("targetUrl") in ("", None)) and error.get("message") == message
                and error.get("details") is None and error.get("validationErrors") is None,
                "HTTP 500 回执与锁定英语字典的重名 ABP 失败不符")
    else:
        require(reply.get("status") == 200 and reply.get("success") is True and "identity" in reply,
                f"{stage} 缺少 HTTP 200 ABP 成功回执")
    return reply


def check_recovery(life, targets, message):
    clicks, writes, end = life["clicks"], life["writes"], life["terminal"]
    require(tuple(row["action"] for row in clicks) == ACTIONS, "准备、冲突、关闭及重试缺少唯一真实点击")
    marks = {row["action"]: row["sequence"] for row in clicks}
    require(len(writes) == 3 and [row["path"] for row in writes] == [CREATE] * 3
            and len({row["id"] for row in writes}) == 3,
            "从准备前到终态须恰有三次唯一的 Create POST")
    require(life["start"] < marks["prepare"], "准备点击发生于开始观察之前")
    for stage in ("prepare", "conflict"):
        roles = life["roleReadiness"][stage]
        require(roles["status"] == 200 and type(roles["roleControls"]) is int and roles["roleControls"] >= 0
                and life["start"] < roles["sampled"] < marks[stage], "角色选项尚未完成独立就绪取样")
    require(life["roleReadiness"]["conflict"]["sampled"] < life["originalFormHeld"] < marks["conflict"],
            "持有原表单节点的时点与角色就绪或首次冲突保存不符")
    replies = {stage: check_receipt(row, stage, life["loader"], marks[stage], limit, message)
               for stage, row, limit in zip(STAGES, writes, (marks["conflict"], marks["dismiss"], end), strict=True)}
    recovery, dialog = life["recovery"], life["dialog"]
    require(dialog["oldVisible"] is False and dialog["sameNodeAsOld"] is False
            and dialog["message"] == message and dialog["icon"] == "error"
            and replies["conflict"]["sequence"] < dialog["sampled"] < marks["dismiss"],
            "未看到本次冲突产生的新错误提示")
    require(marks["dismiss"] < recovery["sampled"] < marks["retry"]
            and all(recovery.get(key) is True for key in ("sameDocument", "sameForm", "connected", "inputsPreserved",
                                                         "errorClosed"))
            and recovery["controlCountBefore"] == recovery["controlCountAfter"]
            and recovery["controlCountBefore"] >= len(REQUIRED_CREATE_FIELDS)
            and life.get("closed") is True and life.get("sameRouteThroughTerminal") is True,
            "关闭错误后原表单、已填字段、就绪页脚或导航证据不符")
    require(marks["dismiss"] < life["footer"]["recovered"]["sampled"] < recovery["sampled"],
            "恢复后的独立页脚采样时序不符")
    require(life["changedPostKeys"] == ["userName"], "冲突和重试的完整实发载荷须只改用户名")
    check_toasts(life["toasts"], SAVED, replies["prepare"]["sequence"], marks["conflict"], 1)
    check_toasts(life["toasts"], SAVED, marks["conflict"], replies["retry"]["sequence"], 0)
    check_toasts(life["toasts"], SAVED, replies["retry"]["sequence"], end, 1)
    check_toasts(life["toasts"], SAVED, life["start"], end, 2)
    sql, session = life["sql"], life["session"]
    control, created = (replies[key]["identity"] for key in ("prepare", "retry"))
    for row in sql.values():
        check_row(row["control"], targets["prepare"], control, session)
    require(sql["prepare"]["retry"] == sql["conflict"]["retry"] == [], "失败前后预留目标 SQL 已有记录")
    check_row(sql["retry"]["retry"], targets["retry"], created, session)
    baseline, failed, final = [set(sql[stage]["allIds"]) for stage in STAGES]
    require(control["id"] in baseline and baseline == failed, "冲突后本租户全量 ID 集合改变")
    require(created["id"] not in baseline and final == baseline | {created["id"]},
            "重试终态全量 ID 须恰增加成功回执 ID")
    require(life.get("adminStillValid") is True, "专用库的种子管理员身份或授权改变")
    search = life["search"]
    check_fresh_search(search, search["action"], set(life["priorSearches"]), targets["retry"]["userName"], created)
    target = targets["retry"]
    require(search["fullNameCells"] == [f"{target['name']} {target['surname']}"]
            and search["emailCells"] == [target["emailAddress"]], "同侧列表 DOM 全名或邮箱与 SQL 行不符")
    require(replies["retry"]["sequence"] < search["action"] < search["sampled"] < sql["retry"]["sampled"] < end,
            "筛选与 SQL 缺少当次重试后的读回顺序")
    return {"postCount": len(writes), "statuses": [replies[stage]["status"] for stage in STAGES],
            "paginatorTotal": search["paginatorTotal"], "addedIdCount": len(final - baseline)}


class RecoveryTraffic(DialogTraffic):
    def __init__(self, page, frontend, host, label, evidence, seed, target):
        self.expected_post = None
        self.post_values = {}
        self.post_stage = None
        super().__init__(page, frontend, host, label, evidence, seed, target)

    def request(self, event):
        request = event["request"]
        origin, path = endpoint(request["url"])
        if request["method"] == "POST" and path.casefold() == CREATE.casefold():
            key = event["requestId"]
            existing = len(self.life["writes"])
            super().request(event)
            if len(self.life["writes"]) == existing:
                # 任意大小写或目的地的同一业务路径也占用总次数。
                row = {"id": key, "path": CREATE, "sent": next(self.sequence), "unexpectedEndpoint": True}
                self.active_writes[key] = row
                self.life["writes"].append(row)
            self.active_writes[key]["loader"] = event["loaderId"]
        else:
            super().request(event)

    def console(self, event):
        super().console(event)
        args = [item.get("value") for item in event["args"]]
        if event["type"] == "debug" and len(args) == 2 and args[0] == CLICK_TAG and args[1] in ACTIONS:
            self.life["clicks"].append({"action": args[1], "sequence": next(self.sequence)})

    def request_paused(self, event):
        fetch_id = event["requestId"]
        request = event["request"]
        _, path = endpoint(request["url"])
        if request["method"] == "OPTIONS":
            self.cdp.send("Fetch.continueRequest", {"requestId": fetch_id})
            return
        row = self.active_writes.get(event.get("networkId"))
        try:
            fields = json.loads(request.get("postData", "null"))
        except ValueError:
            fields = None
        stage = self.post_stage
        if (row and path == CREATE and stage and self.clicked(stage)
                and stage not in self.post_values and fields == self.expected_post):
            self.post_values[stage] = fields
            row["forwarded"] = True
            self.cdp.send("Fetch.continueRequest", {"requestId": fetch_id})
        else:
            self.cdp.send("Fetch.failRequest", {"requestId": fetch_id, "errorReason": "Aborted"})

    def response(self, event):
        super().response(event)
        if row := self.active_writes.get(event["requestId"]):
            headers = event["response"]["headers"]
            row["reply"]["contentType"] = next((value for name, value in headers.items()
                                                if name.lower() == "content-type"), None)

    def read_write_replies(self):
        super().read_write_replies()
        for row in self.life["writes"]:
            reply = row.get("reply")
            if not reply or reply["status"] != 500 or not row.get("finished") or "body" in reply:
                continue
            payload = json.loads(self.body(row))
            error = payload.get("error")
            # 先以独立英语预期核对可见业务正文，避免持久化意外错误的任意文本。
            expected = self.life["expectedError"]
            sanitized = None
            if (isinstance(error, dict) and error.get("message") == expected
                    and type(error.get("code")) is int
                    and error.get("details") is None and error.get("validationErrors") is None
                    and payload.get("result") is None and payload.get("targetUrl") in (None, "")):
                sanitized = {key: payload[key] for key in ("__abp", "success", "unAuthorizedRequest", "result", "targetUrl")
                             if key in payload and (type(payload[key]) is bool or payload[key] in (None, ""))}
                sanitized["error"] = {key: error[key] for key in ("code", "message", "details", "validationErrors")
                                      if key in error}
            reply["body"] = sanitized

    def submit(self, stage, save, fields):
        self.post_stage = stage
        self.expected_post = {key: value for key, value in fields.items() if key != "confirmPassword"}
        self.expected_post.update(isActive=True, roleNames=[])
        try:
            self.click(save, stage)
            after = next(mark["sequence"] for mark in self.life["clicks"] if mark["action"] == stage)
            def finished():
                return any(row["sent"] > after and (row.get("finished") or row.get("failed"))
                           for row in self.life["writes"])
            self.wait_until(finished, f"{stage} 未收到实际 Host 回执", 16)
            self.read_write_replies()
            found = [row for row in self.life["writes"] if row["sent"] > after]
            require(len(found) == 1, f"{stage} 未取得唯一实发请求")
            return check_receipt(found[0], stage, self.life["loader"], after, next(self.sequence),
                                 self.life["expectedError"])
        finally:
            self.expected_post = self.post_stage = None


def exercise_users(traffic, initial, targets, message, read_sql, read_admin):
    from playwright.sync_api import expect

    page, life = traffic.page, traffic.life
    control, retry = targets["prepare"], targets["retry"]
    life.update(start=next(traffic.sequence), session=traffic.evidence["phases"]["authenticate"]["session"],
                loader=traffic.document(), expectedError=message)
    require(not life["writes"] and initial["totalCount"] >= 1, "开始前出现用户写请求或缺少 Users 种子")
    require(page.evaluate("abp.localization.currentLanguage.name") == "en", "Users 页面语言不是英语")
    page.evaluate(TOAST_OBSERVER, {"tag": TOAST_TAG, "messages": [SAVED]})
    form = page.locator("form:visible").filter(has=page.locator("input[name=confirmPassword]"))
    save = form.locator("abp-modal-footer").get_by_role("button", name="Save", exact=True)
    popup = page.locator(ERROR_POPUP)

    def phase(name):
        traffic.evidence["phase"] = name

    def open_dialog(target, stage):
        trigger = page.locator("section.content-header a.bg-blue:visible")
        require(trigger.count() == 1 and trigger.inner_text().strip() == "Create", "缺少英语 Create 入口")
        with page.expect_response(lambda response: endpoint(response.url) == (traffic.host, USER_ROLES)
                                  and response.request.method == "GET") as pending_roles:
            trigger.click()
        response = pending_roles.value
        require(response.status == 200, "创建弹窗角色请求未成功")
        body = response.json()
        roles = (body.get("result") or {}).get("items")
        require(body.get("success") is True and isinstance(roles, list), "创建弹窗角色业务回执不符")
        form.wait_for(state="visible")
        # 等待本次角色响应已经渲染，角色加载不能被误判为关闭错误后输入改变。
        controls = form.locator('input[type=checkbox][id^="role_"]')
        expect(controls).to_have_count(len(roles))
        life.setdefault("roleReadiness", {})[stage] = {
            "status": response.status, "roleControls": controls.count(), "sampled": next(traffic.sequence),
        }
        password = "ER01!" + secrets.token_hex(8)
        fields = target | {"password": password, "confirmPassword": password}
        for name, value in fields.items():
            form.locator(f"input[name={name}]").fill(value)
        return fields

    def record_footer(name):
        try:
            sample_footer(page, form, life["footer"], traffic.sequence, "ready")
        except VerificationError:
            # 保留首次已就绪的实际按钮读数，终态检查仍据首次样本判定。
            if "ready" not in life["footer"]:
                raise
        life["footer"][name] = life["footer"].pop("ready")

    def sql(stage, control_id, retry_id=None):
        life["sql"][stage] = read_sql(control_id, retry_id) | {"sampled": next(traffic.sequence)}

    phase("prepare")
    fields = open_dialog(control, "prepare")
    prepared = traffic.submit("prepare", save, fields)
    control_identity = prepared["identity"]
    form.wait_for(state="hidden", timeout=5000)
    traffic.wait_until(lambda: any(t["sequence"] > prepared["sequence"] for t in life["toasts"]), "缺少准备成功通知")
    sql("prepare", control_identity["id"])
    check_row(life["sql"]["prepare"]["control"], control, control_identity, life["session"])
    require(life["sql"]["prepare"]["retry"] == [], "准备后预留目标已经存在")
    # 等待准备通知离场后再提交冲突。
    page.locator(".swal2-popup.swal2-toast:visible").wait_for(state="hidden", timeout=10000)

    phase("conflict")
    conflict = open_dialog(retry | {"userName": control["userName"]}, "conflict")
    original = form.element_handle()
    snapshot = original.evaluate_handle("""form => Array.from(form.elements)
        .filter(input => input.matches('input, select, textarea'))
        .map(input => [input.name, input.id, input.type, input.value, input.checked])""")
    life["originalFormHeld"] = next(traffic.sequence)
    old_popup = page.locator(".swal2-popup.swal2-modal").element_handles()
    old_visible = popup.count() > 0
    navigation = []
    page.on("framenavigated", lambda frame: navigation.append(True) if frame == page.main_frame else None)
    try:
        sample_footer(page, form, life["footer"], traffic.sequence, "ready")
        life["footer"]["beforeConflict"] = life["footer"].pop("ready")
        reply = traffic.submit("conflict", save, conflict)
        life["fixtureInput"] = {key: reply[key] for key in ("status", "contentType", "body")}
        life["fixtureInputRequest"] = reply["id"]
        phase("conflictPopup")
        popup.wait_for(state="visible", timeout=5000)
        # SweetAlert 将无详情的 ABP 错误放在可见标题。
        text = popup.locator(".swal2-title:visible").inner_text(timeout=4000).strip()
        life["dialog"] = {"oldVisible": old_visible, "message": text if text == message else None,
                          "sameNodeAsOld": popup.evaluate("(node, old) => old.includes(node)", old_popup),
                          "icon": "error" if popup.locator(".swal2-icon.swal2-error:visible").count() == 1 else None,
                          "sampled": next(traffic.sequence)}
        sql("conflict", control_identity["id"])
        require(life["dialog"]["message"] == message and life["dialog"]["icon"] == "error"
                and not life["dialog"]["sameNodeAsOld"] and not old_visible, "未看到本次冲突产生的新错误提示")
        require(life["sql"]["prepare"]["allIds"] == life["sql"]["conflict"]["allIds"]
                and life["sql"]["conflict"]["retry"] == []
                and life["sql"]["prepare"]["control"] == life["sql"]["conflict"]["control"],
                "冲突改变本租户 SQL 用户记录")

        phase("recover")
        traffic.click(popup.locator("button.swal2-confirm:visible"), "dismiss")
        popup.wait_for(state="hidden", timeout=5000)
        record_footer("recovered")
        # 保留前一节点及全部输入的内存快照，报告仅保留比较结果。
        current = form.element_handle()
        try:
            state = original.evaluate("""(original, {current, snapshot}) => {
                const inputs = Array.from(original.elements)
                    .filter(input => input.matches('input, select, textarea'))
                    .map(input => [input.name, input.id, input.type, input.value, input.checked]);
                return {
                    sameForm: original === current,
                    connected: original.isConnected,
                    inputsPreserved: JSON.stringify(inputs) === JSON.stringify(snapshot),
                    controlCountBefore: snapshot.length,
                    controlCountAfter: inputs.length
                };
            }""", {"current": current, "snapshot": snapshot})
        finally:
            current.dispose()
        life["recovery"] = state | {"sameDocument": traffic.document() == life["loader"],
                                    "errorClosed": popup.count() == 0, "sampled": next(traffic.sequence)}
        require(all(state[key] is True for key in ("sameForm", "connected", "inputsPreserved"))
                and life["recovery"]["sameDocument"],
                "原输入或持有的原表单节点丢失")
        first_buttons = life["footer"]["recovered"]["buttons"]
        stranded = first_buttons["saveDisabled"] or first_buttons["cancelDisabled"]
        if stranded:
            life["firstFailurePhase"] = "recover"
            phase("recoveryIdle")
            # 固定时点静置复测。等候条件与按钮是否恢复无关。
            page.wait_for_timeout(750)
            life["recovery"]["idleMilliseconds"] = 750
            record_footer("idle")
        phase("retry")
        form.locator("input[name=userName]").fill(retry["userName"])
        if stranded:
            record_footer("afterNameEdit")
        created = traffic.submit("retry", save, conflict | {"userName": retry["userName"]})
        failed_body, retry_body = [traffic.post_values[stage] for stage in ("conflict", "retry")]
        life["changedPostKeys"] = sorted(key for key in failed_body.keys() | retry_body.keys()
                                         if key not in failed_body or key not in retry_body
                                         or failed_body[key] != retry_body[key])
        form.wait_for(state="hidden", timeout=5000)
        life["closed"] = True
        traffic.wait_until(lambda: any(t["sequence"] > created["sequence"] for t in life["toasts"]), "缺少重试成功通知")
    finally:
        snapshot.dispose()
        original.dispose()
        for node in old_popup:
            node.dispose()
        traffic.post_values.clear()

    phase("search")
    keyword = page.locator("input[name=keyword]")
    keyword.fill(retry["userName"])
    life["priorSearches"] = [row["id"] for row in traffic.requests.values() if row["path"] == USERS]
    action = next(traffic.sequence)
    keyword.press("Enter")
    row = traffic.read(life["loader"], USERS, {"phase": "search", "sequence": action})
    body = traffic.business(row)
    check_exchange(row, traffic.label, traffic.host, USERS, life["loader"], action=action,
                   before=next(traffic.sequence), business=True)
    rows = page.locator("p-table tbody tr:visible").filter(has=page.locator("td:nth-child(2)"))
    pager = page.locator("p-paginator .p-paginator-current:visible")
    try:
        expect(rows).to_have_count(1, timeout=4000)
        expect(pager).to_have_text("Total: 1", timeout=4000)
    except AssertionError:
        pass
    text = pager.inner_text(timeout=1000).strip() if pager.count() == 1 else None
    life["search"] = dict(action=action, request=row["id"], sent=row["sent"], finished=row["finished"],
                          keyword=row["keyword"], isActiveSpecified=row["isActiveSpecified"],
                          totalCount=body.get("totalCount"), items=[dto_identity(item) for item in body["items"]],
                          userNameCells=[cell.strip() for cell in rows.locator("td:first-child").all_text_contents()],
                          fullNameCells=[cell.strip() for cell in rows.locator("td:nth-child(2)").all_text_contents()],
                          emailCells=[cell.strip() for cell in rows.locator("td:nth-child(3)").all_text_contents()],
                          paginatorVisible=pager.count() == 1, paginatorText=text,
                          paginatorTotal=int(text[7:]) if text and text.startswith("Total: ") and text[7:].isdigit()
                          else None, sampled=next(traffic.sequence))
    sql("retry", control_identity["id"], created["identity"]["id"])
    life["adminStillValid"] = read_admin()
    life["sameRouteThroughTerminal"] = (traffic.document() == life["loader"] and not navigation
                                        and page.url == traffic.frontend + "/app/users")
    life["terminal"] = next(traffic.sequence)
    phase("terminal")
    life["comparison"] = check_recovery(life, targets, message)


class UserErrorRun(UserDialogRun):
    def __init__(self, args):
        super().__init__(args)
        self.targets = {label: targets_for(self.run_id, label) for label in LABELS}
        self.report["workflow"] = "angular19-user-error-recovery"
        for label, targets in self.targets.items():
            self.report["sides"][label]["target"] = targets

    def backend_input(self):
        result = super().backend_input()
        self.message = english_message()
        self.report["dictionary"] = {"commit": FRAMEWORK, "path": DICTIONARY, "pattern": self.message}
        self.report["profileSources"].extend(artifact(Path(__file__).with_name(name), ROOT) for name in (
            "r5_angular_user_error_recovery.py", "r5_angular_user_error_fixture.py", "r5_angular_user_error_fixture.ts"))
        return result

    def sources_for_host(self, side, sources):
        self.side = side
        found = {label: {stage: self.sql_target(side, target, None) for stage, target in targets.items()}
                 for label, targets in self.targets.items()}
        self.report["shared"]["targetPreflight"] = found
        check_preflight(self.targets, found)
        return sources

    def sql_state(self, targets, tenant, control_id, retry_id):
        return {"control": self.sql_target(self.side, targets["prepare"], control_id),
                "retry": self.sql_target(self.side, targets["retry"], retry_id),
                "allIds": [row["id"] for row in self.database.query(self.side.name,
                    "SELECT Id AS id FROM dbo.AbpUsers WHERE TenantId = %s ORDER BY Id", (tenant,))]}

    def observe_browser(self, browser, frontend, host, original, files, config, label, evidence):
        from playwright.sync_api import Error
        from pymssql import Error as SqlError

        require(browser.version == VERSION, "Chrome 进程版本与已核验的浏览器不符")
        seed = self.report["shared"]["databaseBeforeBrowser"]
        targets = self.targets[label]
        record = self.report["sides"][label]
        message = self.message.replace("{0}", targets["prepare"]["userName"])

        def users_workflow(traffic, phase):
            self.verify_host_database(self.side, record)
            exercise_users(traffic, phase, targets, message,
                           lambda control, retry: self.sql_state(targets, seed["tenant"]["tenantId"], control, retry),
                           lambda: self.database_state(self.side) == seed)

        try:
            browser_workflow(browser, frontend, host, files, label, evidence, seed, self.seed_password,
                             traffic_factory=lambda *args: RecoveryTraffic(*args, targets["retry"]),
                             users_workflow=users_workflow)
            check_footer(evidence["lifecycle"]["footer"]["recovered"], "ready")
            evidence["pageStatus"] = "passed"
        except (Error, SqlError, AssertionError, VerificationError) as failure:
            evidence["pageStatus"] = "failed"
            evidence["pageFailure"] = str(failure) if isinstance(failure, VerificationError) else type(failure).__name__
        finally:
            evidence["contextClosed"] = not browser.contexts
        require(evidence["contextClosed"], "本侧 Users Chrome 上下文仍存在")
        life = evidence.get("lifecycle", {})
        if evidence["pageStatus"] == "failed":
            evidence["pageFailurePhase"] = life.get("firstFailurePhase", evidence.get("phase"))
        if "fixtureInput" in life:
            run_fixture(self, browser, label, life["fixtureInput"], life["fixtureInputRequest"],
                        evidence.setdefault("fixture", {}))
        require(evidence["pageStatus"] == "passed", evidence.get("pageFailure", "Users 验收失败"))
        require(evidence["fixture"]["status"] == "passed", "受控 Angular 夹具验收失败")

    @staticmethod
    def finish_report(report):
        sides = report["sides"]
        observed = {label: row.get("observation", {}) for label, row in sides.items()}
        contexts = {label: observed[label].get("contextId") for label in LABELS}
        independent = all(contexts.values()) and len(set(contexts.values())) == len(LABELS)
        comparison = {label: {"page": observed[label].get("pageStatus", "not_run"),
                             "fixture": observed[label].get("fixture", {}).get("status", "not_run"),
                             "summary": observed[label].get("lifecycle", {}).get("comparison")}
                      for label in LABELS}
        passed = (independent and all(row["status"] == "passed" for row in sides.values())
                  and comparison["public"] == comparison["pair"]
                  and not report.get("cleanupError") and not report.get("inputError"))
        report["comparison"] = {"independentContexts": independent, "sides": comparison}
        report.update(status="passed" if passed else "failed", exitCode=0 if passed else 1)


def options(parser):
    for name in ("node", "public-install", "public-archives"):
        parser.add_argument(f"--{name}", type=Path, required=True)


def replay_fixture(argv):
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description="按正式报告的同侧回执独立重放实包夹具")
    for name in ("report", "output", "chrome", "pair-build", "pair-inputs"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--report-sha256", required=True)
    options(parser)
    args = parser.parse_args(argv)
    for name, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, name, value.resolve())
    require(sha256(args.report) == args.report_sha256, "用于独立复跑的报告摘要不符")
    report = read_json(args.report)
    require(report["workflow"] == "angular19-user-error-recovery", "报告类型不是 ERROR-01")
    require(all(not args.output.is_relative_to(tree) for tree in
                (args.pair_build, args.pair_inputs, args.public_install, args.public_archives)),
            "复跑输出须位于输入目录之外")
    browser_input = verify_browser(args.chrome)
    sources = {}
    for label in LABELS:
        side = report["sides"][label]
        life = side["observation"]["lifecycle"]
        expected = english_message().replace("{0}", side["target"]["prepare"]["userName"])
        request_id = life["fixtureInputRequest"]
        rows = [row for row in life["writes"] if row["id"] == request_id]
        marks = {mark["action"]: mark["sequence"] for mark in life["clicks"]}
        require(len(rows) == 1, "独立复跑的回执未对应本侧唯一实发冲突请求")
        row, = rows
        reply = check_receipt(row, "conflict", life["loader"], marks["conflict"], row["finished"] + 1, expected)
        receipt = {key: reply[key] for key in ("status", "contentType", "body")}
        require(receipt == life["fixtureInput"], "独立复跑的脱敏回执与同侧实发请求不符")
        sources[label] = (receipt, request_id)
    args.output.mkdir(mode=0o700)
    run = SimpleNamespace(args=args, root=args.output, static_server=TenantStaticServer, owned_ports=[])
    evidence = {"sourceReportSha256": args.report_sha256, "browserInput": browser_input, "sides": {}}
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=str(args.chrome), headless=True)
        try:
            require(browser.version == VERSION, "夹具 Chrome 与已核验的浏览器版本不同")
            cdp = browser.new_browser_cdp_session()
            processes = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
            pid, = [item["id"] for item in processes if item["type"] == "browser"]
            cdp.detach()
            evidence["browser"] = {"version": browser.version, "pid": pid}
            for label, (receipt, request_id) in sources.items():
                run_fixture(run, browser, label, receipt, request_id, evidence["sides"].setdefault(label, {}))
        finally:
            browser.close()
    try:
        os.kill(pid, 0)
        stopped = False
    except ProcessLookupError:
        stopped = True
    released = {port: available(port) for port in run.owned_ports}
    evidence["cleanup"] = {"chromeStopped": stopped, "portsReleased": released,
                           "temporaryDirectoriesRemaining": sorted(path.name for path in args.output.glob("serve-*"))}
    passed = (all(row["status"] == "passed" for row in evidence["sides"].values()) and stopped
              and len(released) == len(LABELS) and all(released.values())
              and not evidence["cleanup"]["temporaryDirectoriesRemaining"])
    evidence.update(status="passed" if passed else "failed", exitCode=0 if passed else 1)
    write_json(args.output / "report.json", evidence)
    return evidence["exitCode"]


if __name__ == "__main__":
    if sys.argv[1:2] == ["replay-fixture"]:
        raise SystemExit(replay_fixture(sys.argv[2:]))
    raise SystemExit(UserErrorRun(parse_arguments(__doc__, add_options=options)).execute())
