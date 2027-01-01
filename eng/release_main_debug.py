"""通过已登记的 netcoredbg 核实消费者实际命中。只使用已核源文件和包内符号。"""
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
from time import monotonic

from release_mapping import require, valid
from verify import sha256


def tool(directory, pins):
    valid(isinstance(directory, Path) and directory.is_absolute() and isinstance(pins, dict), "debugger")
    require(directory.is_dir() and directory == directory.resolve() and "netcoredbg" in pins and
            {p.name: sha256(p) for p in directory.iterdir() if p.is_file() and not p.is_symlink()} == pins
            and all(p.is_file() and not p.is_symlink() for p in directory.iterdir()), "debugger.files")
    return directory / "netcoredbg"


def _modules(app, events, points, hits, explicit):
    """按实际路径核模块事件，显式或默认已复制符号的模块都要命中。"""
    modules = [event["body"]["module"] for event in events if event.get("event") == "module"
               and event["body"].get("reason") != "removed"]
    require(points and len(hits) == len(set(hits)) and set(hits) <= points.keys(), "debug.hits")
    records = {}
    for name, point in points.items():
        dll = app / (name + ".dll")
        loaded = [m for m in modules if m.get("path") == str(dll)]
        require(loaded and len({m["id"] for m in loaded}) == 1, "debug.module." + name)
        module = loaded[-1]
        copied = dll.with_suffix(".pdb").is_file()
        hit = name in hits
        symbols = module["symbolStatus"] == "Symbols loaded."
        require((not explicit or copied) and (not copied or hit) and symbols == hit, "debug.hits." + name)
        records[name] = dict(moduleId=module["id"], path="app/" + dll.name, copied=copied,
                             symbolStatus=module["symbolStatus"], hit=hit, document=point["document"],
                             line=point["line"], sha256=point["sha256"])
    return records


def _session(proc, log, dotnet, work, points, *, explicit=None):
    """单次 DAP 会话。将原始消息留在私有工作目录，结果只列包、命中位置和进程。"""
    buf, events, replies = bytearray(), [], {}
    deadline = monotonic() + 90
    seq = 0

    def send(command, **args):
        nonlocal seq
        seq += 1
        msg = dict(seq=seq, type="request", command=command, arguments=args)
        raw = json.dumps(msg).encode()
        log.write(raw + b"\n")
        proc.stdin.write(f"Content-Length: {len(raw)}\r\n\r\n".encode() + raw)
        proc.stdin.flush()
        return seq

    def receive():
        while monotonic() < deadline:
            pos = buf.find(b"\r\n\r\n")
            if pos >= 0:
                size = int(buf[:pos].split(b":")[1].strip())
                if len(buf) >= pos + 4 + size:
                    raw = bytes(buf[pos + 4:pos + 4 + size])
                    del buf[:pos + 4 + size]
                    log.write(raw + b"\n")
                    msg = json.loads(raw)
                    if msg["type"] == "response":
                        replies[msg["request_seq"]] = msg
                    else:
                        events.append(msg)
                    return msg
            require(select.select([proc.stdout], [], [], max(0, deadline - monotonic()))[0], "debug.timeout")
            part = os.read(proc.stdout.fileno(), 65536)
            require(part, "debug.response")
            buf.extend(part)
        raise TimeoutError("DAP")

    def response(n):
        while n not in replies:
            receive()
        reply = replies[n]
        require(reply["success"], "debug." + reply["command"])
        return reply.get("body", {})

    def event(name):
        while not any(e.get("event") == name for e in events):
            require(not any(e.get("event") == "terminated" for e in events), "debug." + name)
            receive()
        return next(e.get("body", {}) for e in events if e.get("event") == name)

    response(send("initialize", clientID="probe", adapterID="coreclr", pathFormat="path",
                  linesStartAt1=True, columnsStartAt1=True, supportsRunInTerminalRequest=False))
    launch = send("launch", name="probe", type="coreclr", request="launch", program=dotnet,
                  args=[str(work / "app/Probe.dll")], cwd=str(work), justMyCode=False, stopAtEntry=False)
    event("initialized")
    for point in points.values():
        path = point["document"]
        response(send("setBreakpoints", source={"path": path, "name": Path(path).name},
                      breakpoints=[{"line": point["line"]}], sourceModified=False))
    response(send("setExceptionBreakpoints", filters=[]))
    response(send("configurationDone"))
    response(launch)
    hits = []
    while not any(e.get("event") == "terminated" for e in events):
        message = receive()
        if message.get("event") != "stopped":
            continue
        stop = message["body"]
        thread = stop["threadId"]
        frame = response(send("stackTrace", threadId=thread, startFrame=0, levels=1))["stackFrames"][0]
        matches = [name for name, point in points.items()
                   if point["document"] == frame["source"]["path"] and point["line"] == frame["line"]]
        require(stop["reason"] == "breakpoint" and len(matches) == 1, "debug.breakpoint")
        name, = matches
        modules = [e["body"]["module"] for e in events if e.get("event") == "module"]
        require(any(m["id"] == frame["moduleId"] and m["symbolStatus"] == "Symbols loaded."
                    and m["path"] == str(work / "app" / (name + ".dll")) for m in modules), "debug.module")
        hits.append(name)
        response(send("setBreakpoints", source=frame["source"], breakpoints=[], sourceModified=False))
        response(send("continue", threadId=thread))
    require(event("exited")["exitCode"] == 0, "debug.exit")
    response(send("disconnect", terminateDebuggee=False))
    result = dict(pid=event("process")["systemProcessId"], hits=hits)
    if explicit is not None:
        result["modules"] = _modules(work / "app", events, points, hits, explicit)
    return result


def check(cli, output, expected, points, debugger, *, explicit, runtime=None):
    """原样复制默认或显式输出，在同一目录、缓存与环境中运行两次。"""
    if runtime is None:
        from release_verify import runtime as legacy_runtime
    else:
        require(points and points.keys() <= expected.keys(), "debug.coverage")

    work = cli.work / "debug"
    work.mkdir()
    (work / "ipc").mkdir()
    app = work / "app"
    shutil.copytree(output, app, ignore=shutil.ignore_patterns("probe.log"))
    env = cli.env | dict(TMPDIR="./ipc/", TMP="./ipc/", TEMP="./ipc/", DOTNET_EnableDiagnostics="1",
                         DOTNET_ROOT=str(Path(cli.dotnet).parent))
    results = []
    for label in ("cold", "warm"):
        if (app / "probe.log").exists():
            # 保留旧回执布局。新场景把应用日志与调试器的首轮标准错误分开保存。
            (app / "probe.log").rename(work / ("cold-probe.log" if runtime is not None else "cold.log"))
        if (work / "runtime.json").exists():
            (work / "runtime.json").rename(work / "cold.json")
        with (work / (label + ".log")).open("xb") as err, (work / (label + ".jsonl")).open("xb") as log:
            with subprocess.Popen([tool(*debugger), "--interpreter=vscode"], cwd=work, env=env,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, start_new_session=True) as proc:
                try:
                    result = _session(proc, log, cli.dotnet, work, points,
                                      explicit=explicit if runtime is not None else None)
                    proc.stdin.close()
                    require(proc.wait(timeout=10) == 0, "debug.adapter")
                finally:
                    if proc.poll() is None:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            proc.wait()
        if runtime is None:
            actual = legacy_runtime(work, app, expected, "Abp.AspNetCore.SignalR" in expected,
                                    logging="Abp.Castle.Log4Net" in expected)
        else:
            actual = runtime(work, app, expected)
            result.update(session=label, traceSha256=sha256(work / (label + ".jsonl")),
                          runtimeSha256=sha256(work / "runtime.json"))
        require(actual["pid"] == result["pid"] and (not explicit or set(result["hits"]) == points.keys()),
                "debug.hits")
        results.append(result)
    return results
