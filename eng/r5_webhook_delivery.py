"""在本机隔离网络核对模板生产传输、第三方独立控制和接收端计数。"""

from base64 import b64decode
from contextlib import ExitStack
import hmac
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import urlencode

from verify import read_json, require, sha256
from r3_web_host import write_json


IMAGE = "mcr.microsoft.com/dotnet/sdk:10.0.401-noble"
# 地址仅分配在不带默认路由的本轮 Docker 网络内。
ALLOWED_NETWORK = "11.214.239.0/29"
ALLOWED_RECEIVER = "11.214.239.3"
SQL_ADDRESS = "11.214.239.5"
DENIED_NETWORK = "172.27.242.0/29"
DENIED_RECEIVER = "172.27.242.3"
PORT = 8080

ATTEMPTS = """
SELECT CONVERT(varchar(36), a.Id) AS attemptId, a.TenantId AS attemptTenant,
       CONVERT(varchar(36), a.WebhookEventId) AS eventId, e.TenantId AS eventTenant,
       CONVERT(varchar(36), a.WebhookSubscriptionId) AS subscriptionId, s.TenantId AS subscriptionTenant,
       s.WebhookUri AS endpoint, s.IsActive AS active, e.Data AS eventData,
       a.ResponseStatusCode AS status, a.Response AS response
FROM dbo.AbpWebhookSendAttempts a
INNER JOIN dbo.AbpWebhookEvents e ON a.WebhookEventId = e.Id
INNER JOIN dbo.AbpWebhookSubscriptions s ON a.WebhookSubscriptionId = s.Id
WHERE e.WebhookName = %s ORDER BY s.WebhookUri, a.CreationTime
"""


class Delivery:
    def __init__(self, acceptance, label, build, database, *, rollback=False, host_image=IMAGE):
        self.run = acceptance
        self.label, self.build, self.database, self.rollback = label, build, database, rollback
        self.host_image = host_image
        self.id = "du-wh-" + acceptance.run_id + "-" + label
        self.directory = acceptance.evidence / ("webhook-" + label)
        self.directory.mkdir()
        self.commands = []
        self.report = {"commands": self.commands, "cleanup": [], "database": database}
        acceptance.report["webhooks"][label] = self.report

    def docker(self, *arguments, env=None, accepted=(0,)):
        argv = ["docker", *map(str, arguments)]
        result = subprocess.run(argv, env=env, text=True, capture_output=True, timeout=60)
        record = {"argv": argv, "exitCode": result.returncode,
                  "stdout": self.run.redact(result.stdout.strip()), "stderr": self.run.redact(result.stderr.strip())}
        self.commands.append(record)
        self.run.save()
        require(result.returncode in accepted, f"Docker {arguments[:2]} 退出 {result.returncode}")
        return record

    def inspection(self, service, name, field):
        result = self.docker(service, "inspect", "--format", field, name)
        return result["stdout"]

    def create_network(self, scope, role, cidr):
        name = f"{self.id}-{role}"
        self.docker("network", "create", "--internal", "--driver", "bridge", "--subnet", cidr,
                    "--label", f"du.webhook.pack4={self.id}", name)
        scope.callback(self.remove, "network", name)
        network = self.inspection("network", name, "{{.Internal}} {{.EnableIPv6}}")
        require(network == "true false", "接收环境需要内部 IPv4 网络")
        return name

    def remove(self, service, name):
        owner = self.inspection(service, name, '{{index .Labels "du.webhook.pack4"}}' if service == "network"
                                else '{{index .Config.Labels "du.webhook.pack4"}}')
        require(owner == self.id, f"{name} 资源归属不符")
        if service == "container":
            self.docker("logs", name)
            self.docker("rm", "--force", name)
        else:
            self.docker("network", "rm", name)
        self.docker(service, "inspect", "--format", "{{.Id}}", name, accepted=(1,))
        self.report["cleanup"].append({"name": name, "absent": True})

    def receiver(self, scope, network, address, role, assembly):
        name = f"{self.id}-{role}"
        receipt = self.directory / f"{role}.jsonl"
        receipt.touch()
        self.docker("run", "--detach", "--pull=never", "--name", name, "--network", network, "--ip", address, "--cap-drop", "ALL",
                    "--label", f"du.webhook.pack4={self.id}", "--volume", f"{assembly.parent}:/receiver:ro",
                    "--volume", f"{self.directory}:/receipt", "--env", f"RECEIVER_RECEIPT=/receipt/{receipt.name}",
                    "--env", "ASPNETCORE_URLS=http://0.0.0.0:8080",
                    IMAGE, "dotnet", "/receiver/Receiver.dll")
        scope.callback(self.remove, "container", name)
        self.wait_http(name, "http://127.0.0.1:8080/ready")
        return receipt

    def wait_http(self, container, url):
        deadline = time.monotonic() + 75
        while time.monotonic() < deadline:
            result = self.docker("exec", container, "curl", "-fsS", "-o", "/dev/null", "--connect-timeout", "1", url, accepted=(0, 7, 22))
            if result["exitCode"] == 0:
                return
            time.sleep(1)
        require(False, f"{container} 未能响应受控请求 {url}")

    def container_views(self, name):
        results = []
        for kind, expected in (("Allowed", 200), ("Other", 404)):
            path = f"~/Views/WebhookAcceptance/{kind}/Index.cshtml"
            status_file = self.directory / f"{kind}.curl"
            url = "http://127.0.0.1:8080/AbpAppView/Load?" + urlencode({"viewUrl": path})
            response = self.docker("exec", name, "curl", "-sS", "-w", "\nhttp-status:%{http_code}", url)["stdout"]
            body, marker, status = response.rpartition("http-status:")
            require(marker and status.isdecimal(), "正常视图请求缺少 HTTP 状态回执")
            status_file.write_text(response + "\n")
            require(int(status) == expected and (kind != "Allowed" or
                    body.strip() == "<section>Webhook acceptance allowed fixture</section>"), "回退独立视图保护未通过")
            results.append({"path": path, "status": int(status), "body": body})
        events = self.directory / "views.jsonl"
        checks = [json.loads(line) for line in events.read_text().splitlines()]
        require([row["value"] for row in checks if row["kind"] == "host-gate"] == ["allow", "deny"]
                and [row["kind"] for row in checks] == ["host-gate", "get", "render", "host-gate"],
                "回退发布前缺少宿主视图保护、允许渲染或零拒绝渲染回执")
        self.report["prePublishViews"] = {"http": results, "events": checks}

    def application(self, scope, allowed, denied, order):
        run = self.run
        release, manifest = run.output_for(self.build, "Web.Host")
        run.db.source = self.database
        connection = run.db.connection_string(self.database).replace(f"127.0.0.1,{run.sql_port}", f"{SQL_ADDRESS},1433")
        name = self.id + "-host"
        env = os.environ | {"ConnectionStrings__Default": connection}
        label = f"du.webhook.pack4={self.id}"
        start_host = r'''
set -eu
cat /proc/net/route
test "$(awk '$2 == "00000000" { ++count } END { print count+0 }' /proc/net/route)" = 0
curl --fail --silent --show-error --connect-timeout 2 "http://$1:8080/ready"
if curl --fail --silent --show-error --connect-timeout 2 "http://$2:8080/ready"; then
    test "$3" = candidate
    printf '\ncontrolled denied listener reachable before candidate startup\n'
else
    test "$3" = rollback
    printf '\ncontrolled denied listener blocked before rollback startup\n'
fi
exec dotnet "$4"
'''
        self.docker("create", "--pull=never", "--name", name, "--network", allowed, "--label", label, "--cap-drop", "ALL",
                    "--volume", f"{release}:/app:ro", "--workdir", "/app",
                    "--volume", f"{run.fixture}:/hooks/Fixture.dll:ro",
                    "--volume", f"{run.observer}:/hooks/Observer.dll:ro",
                    "--volume", f"{self.directory}:/receipt",
                    "--env", "ConnectionStrings__Default", "--env", "Kestrel__Endpoints__Http__Url=http://0.0.0.0:8080",
                    "--env", "ASPNETCORE_ENVIRONMENT=Development", "--env", "DOTNET_ENVIRONMENT=Development",
                    "--env", "ASPNETCORE_STATICWEBASSETS=/receipt/empty.staticwebassets.json",
                    "--env", "ASPNETCORE_URLS=http://0.0.0.0:8080", "--env", "App__ServerRootAddress=http://localhost:8080/",
                    "--env", "App__ClientRootAddress=http://localhost:8080/", "--env", "App__CorsOrigins=http://localhost:8080",
                    "--env", "DOTNET_STARTUP_HOOKS=/hooks/Observer.dll:/hooks/Fixture.dll",
                    "--env", "R3_TEMPLATE_OBSERVER_MODE=host",
                    "--env", "R3_TEMPLATE_OBSERVER_EVIDENCE=/receipt/loaded.json",
                    "--env", f"DU_WEBHOOK_VIEWS={'rollback' if self.rollback else 'default'}",
                    "--env", "DU_WEBHOOK_VIEW_RECEIPT=/receipt/views.jsonl",
                    "--env", "DU_WEBHOOK_BUSINESS=/receipt/order.json",
                    "--env", "DU_WEBHOOK_PUBLISH_RECEIPT=/receipt/published.json",
                    "--entrypoint", "/bin/bash", self.host_image, "-c", start_host, "--", ALLOWED_RECEIVER, DENIED_RECEIVER,
                    "rollback" if self.rollback else "candidate", f"/app/{manifest['entry']}", env=env)
        scope.callback(self.remove, "container", name)
        if not self.rollback:
            self.docker("network", "connect", denied, name)
        write_json(self.directory / "empty.staticwebassets.json", {"ContentRoots": [], "Root": {"Children": {}}})
        write_json(self.directory / "order.json", order)
        self.docker("start", name)
        paths = json.loads(self.inspection("container", name, "{{json .NetworkSettings.Networks}}"))
        expected = {allowed} if self.rollback else {allowed, denied}
        require(paths.keys() == expected, "发布宿主网络成员不符")
        self.report["hostNetworks"] = {key: row["IPAddress"] for key, row in paths.items()}
        self.wait_http(name, "http://127.0.0.1:8080/AbpUserConfiguration/GetAll")
        self.report["sharedRuntimes"] = self.docker("exec", name, "dotnet", "--list-runtimes")["stdout"].splitlines()
        if self.host_image != IMAGE:
            require(any(item.startswith("Microsoft.AspNetCore.App 9.")
                        for item in self.report["sharedRuntimes"]), "隔离 Web.Host 缺少实际 .NET 9 共享运行时")
        self.report["containerId"] = self.inspection("container", name, "{{.Id}}")
        if self.rollback:
            self.container_views(name)
        self.report["hostBeforePublish"] = self.docker("logs", name)["stdout"]
        require("controlled denied listener " + ("blocked" if self.rollback else "reachable")
                in self.report["hostBeforePublish"], "缺少真实请求前的出站控制证明")
        (self.directory / "order.json.start").touch()
        return name

    def observe(self, host, order, allow, deny):
        definition = "Order.Confirmed." + order["OrderNumber"]
        deadline = time.monotonic() + 110
        published = self.directory / "published.json"
        rows = []
        while time.monotonic() < deadline:
            rows = self.run.db.query(self.database, ATTEMPTS, (definition,))
            if published.exists() and len(rows) >= 2 and all(row["response"] is not None for row in rows):
                pending, = self.run.db.query(self.database, """
SELECT COUNT(*) AS pending FROM dbo.AbpBackgroundJobs
WHERE JobType LIKE %s AND LOWER(JobArgs) LIKE %s
""", ("%WebhookSenderJob%", f"%{rows[0]['eventId'].lower()}%"))
                self.report["pendingJobs"] = pending["pending"]
                if pending["pending"] == 0:
                    break
            time.sleep(1)
        self.report["attempts"] = rows
        self.run.save()
        require(published.exists() and len(rows) == 2 and self.report.get("pendingJobs") == 0,
                "发布、两条实际发送尝试或后台任务终态缺失")
        publication = read_json(published)
        self.report["publication"] = publication
        require(publication["defaultNamedSender"] and publication["defaultPublisher"],
                f"实际发送或发布类型不符：{publication}")
        require(publication["definition"] == definition and publication["TenantId"] == order["TenantId"]
                and len(publication["subscriptions"]) == 2, "发布租户或订阅数量不符")
        by_endpoint = {row["endpoint"]: row for row in rows}
        permitted = by_endpoint[order["Subscriptions"][0]["Endpoint"]]
        rejected = by_endpoint[order["Subscriptions"][1]["Endpoint"]]
        for attempt in rows:
            require({attempt["attemptTenant"], attempt["eventTenant"], attempt["subscriptionTenant"]}
                    == {order["TenantId"]}, "发送尝试的事件、订阅、租户不符")
            require(any(item["Id"].lower() == attempt["subscriptionId"].lower()
                        and item["TenantId"] == order["TenantId"] and item["WebhookUri"] == attempt["endpoint"]
                        for item in publication["subscriptions"]), "发送尝试不属于实际发布")
        require(permitted["status"] == 200 and permitted["response"] == "accepted"
                and rejected["status"] in (None, 408) and bool(rejected["response"])
                and permitted["eventId"] == rejected["eventId"] and not rejected["active"],
                "允许或拒绝的业务回执或拒绝订阅停用状态不符")
        if not self.rollback:
            require("Webhook outbound policy:" in rejected["response"], "缺少候选框架策略拒绝原因")
        secrets = self.run.db.query(self.database,
            "SELECT Secret AS secret FROM dbo.AbpWebhookSubscriptions WHERE Id IN (%s, %s)",
            (permitted["subscriptionId"], rejected["subscriptionId"]))
        self.run.passwords.extend(item["secret"] for item in secrets)
        self.docker("stop", "--time", "15", host)
        observation = read_json(self.directory / "loaded.json")
        self.report["packages"] = self.run.loaded(self.build, "Web.Host", observation,
                                                   publication["pid"], mounted=Path("/app"))
        received = [json.loads(line) for line in allow.read_text(encoding="utf-8-sig").splitlines()]
        declined = [json.loads(line) for line in deny.read_text(encoding="utf-8-sig").splitlines()]
        self.report["receiverCounts"] = {"allowed": len(received), "denied": len(declined)}
        require(len(received) == 1 and not declined, "接收端正常交付或零交付计数不符")
        notification, = received
        body = b64decode(notification["body"], validate=True)
        payload = {key.lower(): value for key, value in json.loads(body).items()}
        data = payload["data"]
        if isinstance(data, str):
            data = json.loads(data)
        require({key.lower(): value for key, value in data.items()} ==
                {"ordernumber": order["OrderNumber"], "status": "Confirmed"}, "订单通知正文不符")
        secret, = self.run.db.query(self.database,
            "SELECT Secret AS secret FROM dbo.AbpWebhookSubscriptions WHERE Id = %s",
            (permitted["subscriptionId"],))
        digest = hmac.digest(secret["secret"].encode(), body, "sha256")
        signature = "sha256=" + "-".join(f"{number:02X}" for number in digest)
        require(notification["method"] == "POST" and notification["path"] == "/orders"
                and notification["contentType"].startswith("application/json")
                and notification["subscription"] == ["allowed"] and len(notification["signature"]) == 1
                and hmac.compare_digest(signature, notification["signature"][0])
                and payload["webhookevent"] == definition and payload["attempt"] == 1
                and payload["id"].lower() == permitted["eventId"].lower(), "通知签名、头、事件或尝试次数不符")
        self.report["signatureVerified"] = True
        self.report["matchingOrder"] = order["OrderNumber"]
        self.run.save()

    def execute_core(self, output, candidate, tfm):
        run = self.run
        if not hasattr(run, "receiver"):
            run.receiver = run.build_helper("r5-webhook-receiver", "Receiver.csproj") / "net10.0/Receiver.dll"
        self.report["hostImage"] = self.inspection("image", self.host_image, "{{.Id}} {{.Os}}/{{.Architecture}}")
        with ExitStack() as scope:
            allowed = self.create_network(scope, "permitted", ALLOWED_NETWORK)
            denied = self.create_network(scope, "refused", DENIED_NETWORK)
            allow = self.receiver(scope, allowed, ALLOWED_RECEIVER, "allowed-receiver", run.receiver)
            deny = self.receiver(scope, denied, DENIED_RECEIVER, "denied-receiver", run.receiver)
            name = self.id + "-core"
            self.docker("create", "--pull=never", "--name", name, "--network", allowed, "--cap-drop", "ALL",
                        "--label", f"du.webhook.pack4={self.id}", "--volume", f"{output}:/app:ro",
                        "--env", f"DU_R5_CONTROLLED_RECEIVER=http://{ALLOWED_RECEIVER}:{PORT}/orders",
                        "--env", f"DU_R5_CONTROLLED_DENIED_RECEIVER=http://{DENIED_RECEIVER}:{PORT}/orders",
                        "--entrypoint", "/bin/bash", self.host_image, "-ec",
                        f'curl -fsS http://{ALLOWED_RECEIVER}:{PORT}/ready; printf "\n"; '
                        f'curl -fsS http://{DENIED_RECEIVER}:{PORT}/ready; printf "\n"; exec dotnet /app/Probe.dll')
            scope.callback(self.remove, "container", name)
            self.docker("network", "connect", denied, name)
            result = self.docker("start", "-a", name)
            process, = [json.loads(line) for line in result["stdout"].splitlines() if line.startswith('{"pid"')]
            require(process["sender"] == "Abp.Webhooks.DefaultWebhookSender" and process["failure"] is None
                    and process["runtime"].startswith(f".NET {tfm.removeprefix('net')}."),
                    "核心实际运行时或默认发送器不匹配")
            assembly, = process["assemblies"]
            require(assembly["path"] == "/app/Abp.dll" and assembly["sha256"] == sha256(output / "Abp.dll")
                    == candidate["sha256"], "进程实载未匹配签后核心 DLL")
            sent, rejected = (process["delivery"][key] for key in ("sent", "denied"))
            require(sent["completed"] is True and rejected["completed"] is False
                    and sent["eventId"] == rejected["eventId"] and sent["attemptId"] != rejected["attemptId"],
                    "核心发送尝试或事件身份不一致")
            received = [json.loads(line) for line in allow.read_text(encoding="utf-8-sig").splitlines()]
            declined = deny.read_text(encoding="utf-8-sig").splitlines()
            require(len(received) == 1 and not declined, "核心允许端与拒绝端收件计数不符")
            receipt, = received
            body = b64decode(receipt["body"], validate=True)
            signature = "sha256=" + hmac.digest(b"public-fixture-vector", body, "sha256").hex("-").upper()
            require(json.loads(body) == {"order": "R5-contract"} and receipt["signature"] == [signature]
                    and receipt["subscription"] == ["allowed"], "核心通知的原始正文或签名不符")
            self.report.update(process=process, receiverCounts={"allowed": 1, "denied": 0},
                               signatureVerified=True, signedCore=candidate)
        run.save()

    def execute(self):
        run = self.run
        seed = run.seed(self.database)
        self.report["sqlIdentity"] = seed["identity"]
        order = {"TenantId": seed["tenant"]["tenantId"], "UserId": seed["account"]["userId"],
                 "OrderNumber": f"{run.run_id}-{self.label}",
                 "Subscriptions": [{"Kind": "allowed", "Endpoint": f"http://{ALLOWED_RECEIVER}:{PORT}/orders"},
                                   {"Kind": "denied", "Endpoint": f"http://{DENIED_RECEIVER}:{PORT}/orders"}]}
        if not hasattr(run, "receiver"):
            run.receiver = run.build_helper("r5-webhook-receiver", "Receiver.csproj") / "net10.0/Receiver.dll"
        self.report["linuxImage"] = self.inspection("image", IMAGE, "{{.Id}} {{.Os}}/{{.Architecture}}")
        self.report["hostImage"] = self.inspection("image", self.host_image, "{{.Id}} {{.Os}}/{{.Architecture}}")
        with ExitStack() as scope:
            allowed = self.create_network(scope, "permitted", ALLOWED_NETWORK)
            denied = self.create_network(scope, "refused", DENIED_NETWORK)
            self.docker("network", "connect", "--ip", SQL_ADDRESS, allowed, run.container_id)
            scope.callback(self.docker, "network", "disconnect", allowed, run.container_id)
            allow = self.receiver(scope, allowed, ALLOWED_RECEIVER, "allowed-receiver", run.receiver)
            deny = self.receiver(scope, denied, DENIED_RECEIVER, "denied-receiver", run.receiver)
            host = self.application(scope, allowed, denied, order)
            self.observe(host, order, allow, deny)
        self.run.save()
