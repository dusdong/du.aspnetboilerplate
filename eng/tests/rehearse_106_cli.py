#!/usr/bin/env python3
"""显式离线演练。仅使用合成包和一次性占位值，逐例比较服务端实收与入口回执。"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from email.parser import BytesParser
from email.policy import default
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
import json
import os
import re
from pathlib import Path
import secrets
import subprocess
import sys
from threading import Thread
import time
from unittest.mock import patch
from zipfile import ZipFile

SDK = "10.0.405"
CASES = ("201", "202", "400", "403", "409", "429", "500", "503", "timeout", "disconnect",
         "503-201", "disconnect-409", "index-403", "interrupt")
INDEX = "/v3/index.json"
MAIN = "/api/v2/package"
SYMBOL = "/api/v2/symbolpackage"


class Receiver(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, status, body=b""):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        status = 403 if self.server.case == "index-403" else 200
        self.server.gets.append([self.path, status])
        resources = [{"@id": self.server.url + path, "@type": kind} for path, kind in
                     ((MAIN, "PackagePublish/2.0.0"), (SYMBOL, "SymbolPackagePublish/4.9.0"))]
        self.reply(status, json.dumps({"version": "3.0.0", "resources": resources}).encode())

    def do_PUT(self):
        server = self.server
        transfer = self.headers.get("Transfer-Encoding")
        if transfer == "chunked":
            body = bytearray()
            while size := int(self.rfile.readline(), 16):
                body.extend(self.rfile.read(size))
                if self.rfile.read(2) != b"\r\n":
                    raise ValueError("分块终止符缺失")
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers["Content-Length"]))
        message = BytesParser(policy=default).parsebytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + bytes(body))
        part, = message.iter_parts()
        data = part.get_payload(decode=True)
        step = server.case.split("-")[min(len(server.puts), server.case.count("-"))]
        server.puts.append(dict(path=self.path, status=step, protocol=self.headers.get_all("X-NuGet-Protocol-Version"),
                                client=self.headers.get_all("X-NuGet-Client-Version"), agent=self.headers.get("User-Agent"),
                                transfer=transfer, bodyBytes=len(body), http=self.request_version,
                                credentialMatched=self.headers.get_all("X-NuGet-ApiKey") == [server.key],
                                field=part.get_param("name", header="content-disposition"), file=part.get_filename(),
                                contentType=part.get_content_type(), bytes=len(data), sha256=sha256(data).hexdigest()))
        if step in ("timeout", "disconnect"):
            if step == "timeout":
                time.sleep(5)
            self.close_connection = True
        else:
            self.reply(int(step), b"" if step.startswith("2") else b'{"message":"synthetic rejection"}')


def exercise(pair):
    import r5_oidc as oidc
    from verify import VerificationError, require

    kind, case = pair
    directory = Path("/work") / f"{kind}-{case}"
    directory.mkdir()
    # HOME 只能位于容器 tmpfs，避免将 SDK 首次使用的缓存或证书带出容器。
    home = Path("/tmp") / directory.name
    home.mkdir(mode=0o700)
    os.environ["HOME"] = os.environ["DOTNET_CLI_HOME"] = str(home)
    name = "Example.Loopback"
    for suffix in ("nupkg", "snupkg"):
        with ZipFile(directory / f"{name}.1.0.0.{suffix}", "x") as archive:
            archive.writestr(f"{name}.nuspec", f"<package><metadata><id>{name}</id><version>1.0.0</version>"
                             "<authors>Test</authors><description>Local</description></metadata></package>")
            archive.writestr("lib/net10.0/example." + ("dll" if suffix == "nupkg" else "pdb"), suffix)
    path = directory / f"{name}.1.0.0.{kind}"
    digest = sha256(path.read_bytes()).hexdigest()
    binding = dict(intent=secrets.token_hex(16), workflowCommit="a" * 40, runId="123", packageId=name,
                   packageVersion="1.0.0", fileName=path.name, kind=kind, uploadSha256=digest, bytes=path.stat().st_size)
    key = secrets.token_hex(32)
    output = StringIO()
    run = subprocess.run
    processes = []
    os.environ["GH_TOKEN"] = "synthetic-github-marker"
    with ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as server:
        server.url = "http://127.0.0.1:" + str(server.server_port)
        server.case, server.gets, server.puts, server.key = case, [], [], key
        Thread(target=server.serve_forever, daemon=True).start()
        endpoints = {server.url + INDEX: ("GET", "service-index"), server.url + MAIN: ("PUT", "package-push"),
                     server.url + SYMBOL: ("PUT", "symbol-push")}

        def command(args, **kwargs):
            if args == ["dotnet", "--version"]:
                require(key not in kwargs["env"].values() and "GH_TOKEN" not in kwargs["env"], "版本检查不应传入临时凭据")
                return run(args, **kwargs)
            require(args[:3] == ["dotnet", "nuget", "push"] and Path(args[3]) == path
                    and args[args.index("--source") + 1] == server.url + INDEX and "--skip-duplicate" not in args
                    and ("--no-symbols" in args) == (kind == "nupkg") and key not in str(args)
                    and "GH_TOKEN" not in kwargs["env"] and kwargs["env"]["NUGET_API_KEY"] == key
                    and kwargs["env"].get("NUGET_SYMBOL_API_KEY") == (key if kind == "snupkg" else None),
                    "进程参数或环境不符")
            # 仅为容器内的明文回环和限时用例追加参数。
            extra = ["--allow-insecure-connections"]
            if case == "timeout":
                extra += ["--timeout", "1"]
            if case == "interrupt":
                kwargs["timeout"] = 0.05
            processes.append({"exit": None, "args": [*map(str, args), *extra]})
            result = run([*args, *extra], **kwargs)
            require(key not in result.stdout, "CLI 输出泄漏占位值")
            processes[-1].update(exit=result.returncode, output=result.stdout)
            return result

        def invoke():
            try:
                return oidc.push_archive(path, digest, once=True, binding=binding, api_key=key)
            except (OSError, VerificationError, subprocess.TimeoutExpired) as exc:
                return type(exc).__name__

        with patch.object(oidc, "NUGET_SOURCE", server.url + INDEX), patch.object(oidc, "NUGET_REQUESTS", endpoints), \
                patch.object(subprocess, "run", command), redirect_stdout(output):
            first = invoke()
            first_output = output.getvalue()
            before = len(processes)
            second = invoke()
        server.shutdown()
    text = output.getvalue()
    require(key not in text and key not in (directory / "NuGet.Config").read_text()
            and json.loads((directory / "global.json").read_bytes()) == {"sdk": {"version": SDK, "rollForward": "disable"}},
            "占位值外泄或 SDK 配置偏离")
    record = dict(kind=kind, case=case, sha256=digest, processes=processes, gets=server.gets, puts=server.puts,
                  first=first, second=second, output=text)
    (directory / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    require(not any(home.rglob("*.pfx")), "SDK 生成了意外的开发证书")
    require(before == len(processes) == 1 and second != 0, "同一放行重复启动")
    if case != "interrupt":
        require(server.gets and all(url == INDEX and status == (403 if case == "index-403" else 200)
                                    for url, status in server.gets), "服务索引偏离")
    require(bool(server.puts) == (case not in ("interrupt", "index-403")), "实际 PUT 与场景不符")
    target = MAIN if kind == "nupkg" else SYMBOL
    for request in server.puts:
        require(request["path"].rstrip("/") == target and request["sha256"] == digest
                and request["credentialMatched"] and request["client"] == ["7.9.1"]
                and request["agent"].startswith("NuGet xplat/7.9.1 ") and request["field"] == "package"
                and request["contentType"] == "application/octet-stream", "请求内容或端点偏离")
    # 以实际请求序列核 CLI 回执。退出 0 的符号 202 也必须被入口拦截。
    lines = [line.removeprefix("NUGET_CLI ") for line in first_output.splitlines() if line.startswith("NUGET_CLI ")]
    require(len(lines) == 1, "缺少唯一进程回执")
    event = json.loads(lines[0])
    raw = json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
    require(event["bindingSha256"] == sha256(raw).hexdigest() and event["runAttempt"] == 1
            and all(event[k] == v for k, v in binding.items() if k != "bytes")
            and event["started"] and event["exitCode"] == processes[0]["exit"] and event["sdk"] == SDK,
            "回执与进程不一致")
    observed = [int(r["status"]) if r["status"].isdigit() else None for r in server.puts]
    phase = endpoints[server.url + target][1]
    expected = [{"phase": phase, "status": code} for code in observed]
    require([r for r in event["requests"] if r["phase"] != "service-index"] == expected, "目标回执与实收不一致")
    success = case in ("201", "503-201") or case == "202" and kind == "nupkg"
    if success:
        category = "success"
    elif 409 in observed or (case == "202" and kind == "snupkg"):
        category = "conflict"
    elif case in ("timeout", "disconnect", "index-403", "interrupt"):
        category = "unknown"
    else:
        category = "failed"
    require(event["result"] == category and (first == 0) == success, "回执分类偏离")
    return [kind, case, first, processes[0]["exit"], [r["status"] for r in server.puts]]


def guest():
    active = {p.parent.name for p in Path("/sys/class/net").glob("*/flags") if int(p.read_text(), 16) & 1}
    if active != {"lo"} or subprocess.check_output(["dotnet", "--version"], text=True).strip() != SDK:
        sys.exit("必须使用断网容器和固定 SDK")
    sys.path.insert(0, "/src/eng")
    with ProcessPoolExecutor(max_workers=3) as pool:
        for row in pool.map(exercise, [(kind, case) for kind in ("nupkg", "snupkg") for case in CASES]):
            print(json.dumps(row), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path)
    parser.add_argument("--image", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch("sha256:[a-f0-9]{64}", args.image) or not (args.sdk / "dotnet").is_file():
        parser.error("请提供本机 Python 3.12 镜像完整 ID 与容器同架构 Linux SDK 解压目录")
    args.output.mkdir(mode=0o700)
    root = Path(__file__).resolve().parents[2]
    files = ["eng/" + name for name in ("r5_oidc.py", "verify.py", "r1_restore_inventory.py", "next_major_runtime.py",
             "r5_webhook_hosted.json", "r5_standalone_mapper_hosted.json", "tests/rehearse_106_cli.py")]
    files.append("docs/maintenance/baseline-tools/inventory.py")
    subprocess.run(["docker", "--host", "unix:///var/run/docker.sock", "run", "--rm", "--pull=never",
                    "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                    "--tmpfs", "/tmp:exec,size=512m", "-v", f"{args.sdk.resolve()}:/sdk:ro",
                    "-v", f"{args.output.resolve()}:/work", "-w", "/work",
                    *(arg for name in files for arg in ("-v", f"{root/name}:/src/{name}:ro")),
                    "-e", "PATH=/sdk:/usr/local/bin:/usr/bin:/bin", "-e", "DOTNET_ROOT=/sdk", "-e", "HOME=/tmp",
                    "-e", "DOTNET_CLI_TELEMETRY_OPTOUT=1", "-e", "DOTNET_GENERATE_ASPNET_CERTIFICATE=false",
                    "-e", "DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1", "-e", "DOTNET_NOLOGO=1",
                    args.image, "python", "-IB", "/src/eng/tests/rehearse_106_cli.py", "--guest"], check=True)


if __name__ == "__main__":
    guest() if sys.argv[1:] == ["--guest"] else main()
