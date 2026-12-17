"""核对消费锁与安装树，从实际消费者编译、链接、运行同一份候选。"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from browser import exercise

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from npm_candidate import NAME, VERSION, tarball, require, verify, parse

OLD = "abp-ng2-module"
RESOURCES = "node_modules/abp-web-resources/Abp/Framework/scripts"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def copies(modules):
    for package in [*modules.glob("[!@.]*"), *modules.glob("@*/*")]:
        if not (package / "package.json").is_file():
            continue
        if read(package / "package.json")["name"] in (NAME, OLD):
            yield package
        if (package / "node_modules").is_dir():
            yield from copies(package / "node_modules")


def check_lock(app, index, inputs, version=VERSION):
    name = inputs["name"]
    alias = inputs["mode"] == "alias"
    require(name == (OLD if alias else NAME), "导入名称不符")
    lock = parse((app / "package-lock.json").read_bytes())["packages"]
    spec = f"npm:{NAME}@{version}" if alias else version
    require(lock[""]["dependencies"][name] == spec, "精确依赖不符")
    package = lock["node_modules/" + name]
    require(package["version"] == version and package["integrity"] == index["integrity"]
            and package["resolved"] == inputs["registry"] + tarball(version), "锁未指向本次归档")
    adapters = [key for key, value in lock.items()
                if key.endswith(("/node_modules/" + NAME, "/node_modules/" + OLD))
                or key in ("node_modules/" + NAME, "node_modules/" + OLD) or value.get("name") in (NAME, OLD)]
    require(adapters == ["node_modules/" + name], "锁内适配器副本不唯一")
    return lock


def check_install(app, index, inputs, version=VERSION):
    name = inputs["name"]
    target = app / "node_modules" / name
    lock = check_lock(app, index, inputs, version)
    package = lock["node_modules/" + name]
    peer = {name: "^13.0.0"}
    require(lock["node_modules/adapter-peer"]["peerDependencies"] == peer
            and read(app / "node_modules/adapter-peer/package.json")["peerDependencies"] == peer,
            "最小消费库 peer 未生效")
    paths = list(copies(app / "node_modules"))
    require(paths == [target] and target.resolve() == target, f"实装副本不唯一或路径错误 {paths}")
    files = {p.relative_to(target).as_posix(): digest(p) for p in target.rglob("*") if p.is_file()}
    require(files == index["files"], "实装文件与冻结清单不一致")
    manifest = read(target / "package.json")
    for key, version in (("@angular/core", inputs["angular"]), ("@angular/common", inputs["angular"]),
                         ("rxjs", "7.8.2"), ("tslib", "2.8.1"), ("abp-web-resources", "6.1.0")):
        require(read(app / "node_modules" / key / "package.json")["version"] == version, key + " 实装版本不符")
    resource = lock["node_modules/abp-web-resources"]
    require(resource["resolved"] == "https://registry.npmjs.org/abp-web-resources/-/abp-web-resources-6.1.0.tgz",
            "资源来源不符")
    print("锁 SHA-256", digest(app / "package-lock.json"), package, files, resource, flush=True)
    scripts = app / RESOURCES
    require(digest(scripts / "abp.js") == "27ea4ad0225d084335ba6164d70ff2023c19d41a247e66741759141ece9beaa3"
            and digest(scripts / "abp.d.ts") == "e7e32ca93124f720e7632ab3de57cf4bc888ca116ecb2b35f528b9091cedf56a",
            "经典脚本或声明不符")
    return (target / manifest["exports"]["."]["default"]).relative_to(app).as_posix()


def build(app, inputs, entry, run=subprocess.run, env=None):
    source = (HERE / "main.ts").read_text(encoding="utf-8").replace(NAME, inputs["name"])
    (app / "src/main.ts").write_text(source, encoding="utf-8")
    for cmd in (["tsc", "-p", "tsconfig.json", "--noEmit"], ["ng", "build", "sample", "--configuration", "production"]):
        cmd[0] = str(app / "node_modules/.bin" / cmd[0])
        print(app, cmd, flush=True)
        run(cmd, cwd=app, check=True, env=env)
    stats, = (app / "dist").glob("*stats.json")
    outputs = read(stats)["outputs"]
    used = [(file, key, item["bytesInOutput"]) for file, value in outputs.items() if file.endswith(".js")
            for key, item in value["inputs"].items() if OLD in key and key.endswith(".mjs")]
    print(stats, used, flush=True)
    require(len(used) == 1 and used[0][1] == entry and used[0][2] > 0, "未链接唯一候选 FESM")
    return used[0][0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("digest")
    parser.add_argument("app", type=Path)
    parser.add_argument("chrome")
    args = parser.parse_args()
    app = args.app.resolve()
    inputs = read(app / "input.json")
    require(inputs["sha256"] == args.digest, "消费输入摘要不符")
    index, _ = verify(args.trial, args.digest)
    entry = check_install(app, index, inputs)
    script = build(app, inputs, entry)
    exercise(app, args.chrome, app / RESOURCES / "abp.js", script, inputs["angular"])


if __name__ == "__main__":
    main()
