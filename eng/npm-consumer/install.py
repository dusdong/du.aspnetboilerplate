"""从已冻结的单份维护候选制备严格安装的独立消费目录。"""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent / "npm_candidate.py"
SAMPLE = HERE.parents[1] / "abp-ng2-module/tests/consumer"
sys.path.insert(0, str(HERE.parent))
from npm_candidate import NAME, VERSION, REGISTRY
OLD = "abp-ng2-module"


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def prepare(app, angular, mode, registry, version=VERSION, sample=SAMPLE):
    major = angular.split(".")[0]
    package = json.loads((sample / f"package-{major}.json").read_text())
    deps = package["dependencies"]
    dev = package["devDependencies"]
    if angular == "22.0.0":
        del package["overrides"]
        for group in (deps, dev):
            for key in group:
                if key.startswith("@angular/"):
                    group[key] = angular
    if deps["@angular/core"] != angular:
        raise ValueError("消费夹具版本不符")
    name = OLD if mode == "alias" else NAME
    deps.pop(NAME, None)
    deps[name] = f"npm:{NAME}@{version}" if mode == "alias" else version
    deps["adapter-peer"] = "file:adapter-peer.tgz"
    write(app / "package.json", package)
    (app / ".npmrc").write_text(f"@du-abp:registry={registry}\nstrict-peer-deps=true\n")
    peer = app / "peer"
    peer.mkdir()
    write(peer / "package.json", {"name": "adapter-peer", "version": "1.0.0", "private": True,
                                  "type": "module", "peerDependencies": {name: "^13.0.0"}})
    for file in ("index.js", "index.d.ts"):
        (peer / file).write_text(f"export {{ TokenService }} from '{name}';\n")
    # 消费库以实包参与 peer 解算，避免 file: 目录链接绕开安装路径。
    with tarfile.open(app / "adapter-peer.tgz", "w:gz") as archive:
        archive.add(peer, arcname="package")
    shutil.copy(sample / "tsconfig.json", app)
    shutil.copy(sample / "angular.json", app)
    (app / "src").mkdir()
    html = (sample / "src/index.html").read_text()
    (app / "src/index.html").write_text(html.replace("</head>", '<script src="/abp.js"></script></head>'))
    return name


def dependencies(app, name, env, run, *, fresh=False, validate_lock=None):
    preference = [] if fresh else ["--prefer-offline"]
    for cmd in (["install", "--package-lock-only", "--ignore-scripts", *preference],
                ["ci", *preference], ["ls", name, "adapter-peer", "rxjs", "@angular/core",
                                      "@angular/common", "abp-web-resources", "tslib"]):
        if fresh:
            cache = app / ("lock-cache" if cmd[0] == "install" else "ci-cache")
            if cmd[0] != "ls":
                cache.mkdir()
            env = {**env, "npm_config_cache": str(cache)}
        command = ["npm", *cmd, "--strict-peer-deps", "--no-fund", "--no-audit"]
        print(app, command, flush=True)
        run(command, cwd=app, env=env, check=True)
        if cmd[0] == "install" and validate_lock:
            validate_lock()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("digest")
    parser.add_argument("angular", choices=["21.2.4", "22.0.0", "22.3.3"])
    parser.add_argument("mode", choices=["direct", "alias"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    app = args.out.resolve()
    app.mkdir(mode=0o700)
    trial = args.trial.resolve()
    command = [sys.executable, "-B", str(TOOL), "serve", str(trial), args.digest]
    print(command, flush=True)
    server = subprocess.Popen(command, text=True, stdout=subprocess.PIPE)
    try:
        url = server.stdout.readline().strip()
        if not url.startswith("http://127.0.0.1:"):
            raise RuntimeError("未启动隔离 registry")
        print(url, "PID", server.pid, flush=True)
        name = prepare(app, args.angular, args.mode, url)
        write(app / "input.json", {"registry": url, "angular": args.angular, "mode": args.mode,
                                   "sha256": args.digest, "name": name})
        env = {**os.environ, "npm_config_userconfig": os.devnull, "npm_config_registry": REGISTRY}
        dependencies(app, name, env, subprocess.run)
    finally:
        if server.poll() is None:
            server.send_signal(signal.SIGINT)
        print("registry 已退出", server.wait(timeout=10), flush=True)


if __name__ == "__main__":
    main()
