"""冻结并核验单份适配器候选，仅提供本机只读试装。"""
import argparse
from base64 import b64encode
from dataclasses import dataclass
from hashlib import sha256, sha512
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tarfile
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
ADAPTER_COMMIT = "d1008124dc43669428c6d4ccc5e68e858a702195"
LOCK_SHA256 = "3d192aea7f8bb7049fdcc45e8a11a92986b57bcffeba745a9683919369284a19"
NAME = "@du-abp/abp-ng2-module"
VERSION = "13.1.0"
REGISTRY = "https://registry.npmjs.org/"
TARGET = {"registry": REGISTRY, "access": "public", "tag": "latest"}
ANGULAR = "^21.2.4 || ^22.0.0"


def tarball(version):
    return f"{NAME}/-/abp-ng2-module-{version}.tgz"


TARBALL = tarball(VERSION)


@dataclass(frozen=True)
class Batch:
    """仅由发行仓工具根据已核实的两仓 Git 对象构造。"""
    release: str
    adapter: str
    lock: str
    version: str

    def provenance(self):
        return {"releaseCommit": self.release, "adapterCommit": self.adapter, "yarnLockSha256": self.lock}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"重复 JSON 字段 {key}")
        result[key] = value
    return result


def parse(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


def integrity(data):
    return "sha512-" + b64encode(sha512(data).digest()).decode()


def git(repo, *args):
    result = subprocess.run(["git", "--no-replace-objects", f"--git-dir={repo / '.git'}", *args],
                            capture_output=True)
    require(result.returncode == 0, f"无法核对 {repo.name} 的 Git 对象：{result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def fixed_source(release):
    require(isinstance(release, str) and re.fullmatch("[0-9a-f]{40}", release), "需要发行仓完整提交 SHA")
    require(git(ROOT, "cat-file", "-t", release).strip() == b"commit", "发行仓对象不是提交")
    link = git(ROOT, "ls-tree", release, "--", "abp-ng2-module")
    require(link == f"160000 commit {ADAPTER_COMMIT}\tabp-ng2-module\n".encode(), "适配器 gitlink 不符")
    adapter = ROOT / "abp-ng2-module"
    require(git(adapter, "cat-file", "-t", ADAPTER_COMMIT).strip() == b"commit", "适配器对象不是提交")
    lock = git(adapter, "cat-file", "blob", f"{ADAPTER_COMMIT}:yarn.lock")
    require(sha256(lock).hexdigest() == LOCK_SHA256, "适配器 yarn.lock 摘要不符")
    return {"releaseCommit": release, "adapterCommit": ADAPTER_COMMIT, "yarnLockSha256": LOCK_SHA256}


def inspect(data, version=VERSION):
    files = {}
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as package:
        for item in package:
            require(item.isfile() and item.name.startswith("package/"), f"归档成员不符 {item.name}")
            key = item.name[len("package/"):]
            require(key not in files, f"重复文件 {key}")
            content = package.extractfile(item).read()
            require(content.strip(), f"文件为空 {key}")
            files[key] = sha256(content).hexdigest()
            if key == "package.json":
                manifest = parse(content)
            elif key == "README.md":
                readme = content.decode("utf-8")

    required = {"package.json", "README.md", "LICENSE"}
    require(required <= files.keys(), f"缺少 {sorted(required - files.keys())}")
    for field, expected in (("name", NAME), ("version", version), ("license", "MIT"),
                            ("dependencies", {"tslib": "^2.8.1"})):
        require(manifest.get(field) == expected, f"清单 {field} 不符")
    require(manifest.get("private", False) is False and not manifest.get("scripts"), "误选开发根或含脚本")
    description = manifest.get("description")
    require(isinstance(description, str) and description.strip() and "隔离候选" not in description,
            "description 缺失或仍为隔离候选")
    require("隔离候选" not in readme, "README 仍为隔离候选")
    require(manifest.get("publishConfig") == TARGET, "publishConfig 必须与正式目标完全一致")
    peers = manifest["peerDependencies"]
    for name in ("@angular/core", "@angular/common"):
        require(peers.get(name) == ANGULAR, f"{name} peer 不符")
    require(peers.get("rxjs") == "^7.8.2", "RxJS peer 必须为 ^7.8.2")
    exports = manifest["exports"]
    root = exports["."]
    require(set(root) == {"types", "default"} and set(exports) <= {".", "./package.json"},
            "exports 入口集合不符")
    if "./package.json" in exports:
        require(exports["./package.json"] in ("./package.json", {"default": "./package.json"}),
                "package.json 入口不符")
    for field, pattern in (("types", r"\./types/[\w.-]+\.d\.ts"),
                           ("default", r"\./fesm2022/[\w.-]+\.mjs")):
        path = root[field]
        require(re.fullmatch(pattern, path), f"exports {field} 入口越界或格式不符")
        required.add(path[2:])
    required.add(root["default"][2:] + ".map")
    for key, field in (("module", "default"), ("main", "default"), ("typings", "types"), ("types", "types")):
        if key in manifest:
            require(manifest[key].removeprefix("./") == root[field][2:], f"{key} 与 exports 不符")
    require(required == files.keys(), f"缺少 {sorted(required - files.keys())}，多出 {sorted(files.keys() - required)}")
    return {"source": "working-copy", "upstream": "abp-ng2-module@13.0.0",
            "target": TARGET.copy(),
            "archive": "candidate.tgz", "size": len(data), "sha256": sha256(data).hexdigest(),
            "integrity": integrity(data), "manifest": manifest, "files": files}


def index_bytes(index):
    return (json.dumps(index, indent=2, sort_keys=True) + "\n").encode()


def candidate_index(data, release):
    batch = isinstance(release, Batch)
    index = inspect(data, release.version if batch else VERSION)
    if release is not None:
        index["provenance"] = release.provenance() if batch else fixed_source(release)
        index["source"] = "fixed-commit"
    return index


def freeze(archive, directory, release=None):
    data = archive.read_bytes()
    index = candidate_index(data, release)
    directory.mkdir(mode=0o700, parents=True)
    (directory / "candidate.tgz").write_bytes(data)
    (directory / "index.json").write_bytes(index_bytes(index))
    return index["sha256"]


def verify(directory, digest, release=None):
    data = (directory / "candidate.tgz").read_bytes()
    require(sha256(data).hexdigest() == digest, "归档 SHA-256 与外部登记值不符")
    raw = (directory / "index.json").read_bytes()
    recorded = parse(raw)
    require(isinstance(recorded, dict), "交接清单格式不符")
    if release is None and recorded.get("source") == "fixed-commit":
        release = recorded.get("provenance", {}).get("releaseCommit")
        require(release is not None, "交接清单缺少发行仓提交")
    index = candidate_index(data, release)
    require(raw == index_bytes(index), "交接清单与归档或指定来源不符")
    return index, data


def public_record(version, expected):
    require(isinstance(version, dict) and version.get("name") == NAME and version.get("version") == expected,
            "回读包身份不符")
    require(version.get("private", False) is False and version.get("access", "public") == "public"
            and version.get("stub", False) is False, "版本访问范围不符或仅占位")


def verify_record(index, version, download, expected):
    public_record(version, expected)
    dist = version["dist"]
    require(dist["tarball"] == REGISTRY + tarball(expected), "公开下载地址不符")
    require(sha256(download).hexdigest() == index["sha256"], "同版归档 SHA-256 冲突，禁止覆盖")
    require(integrity(download) == dist["integrity"], "dist.integrity 不符")
    for field in ("dependencies", "peerDependencies", "optionalDependencies", "peerDependenciesMeta"):
        require(version.get(field, {}) == index["manifest"].get(field, {}), f"回读 {field} 与冻结清单不符")


def verify_package(metadata, access, expected, *, allow_newer_latest=False):
    require(metadata["name"] == NAME, "回读包名不符")
    require(access == "public" and metadata.get("access", "public") == "public"
            and metadata.get("private", False) is False, "访问范围不符")
    versions = metadata["versions"]
    require(isinstance(versions, dict) and expected in versions, "未看到目标版本，可能中断或索引延迟，停止等待查证")
    latest = metadata.get("dist-tags", {}).get("latest")
    if latest != expected:
        require(allow_newer_latest and isinstance(latest, str)
                and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", latest)
                and tuple(map(int, latest.split("."))) > tuple(map(int, expected.split(".")))
                and latest in versions, "latest 标签不符")
        public_record(versions[latest], latest)
    return versions[expected]


def readback(index, metadata, access, download, expected=VERSION):
    version = verify_package(metadata, access, expected)
    verify_record(index, version, download, expected)
    return "已有同版同内容，仅接续未完成的核验，禁止重复上传"


def registry(index, data, expected=VERSION):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            path = unquote(self.path.split("?", 1)[0])
            if path == "/" + NAME:
                dist = {"integrity": index["integrity"],
                        "tarball": f"http://127.0.0.1:{self.server.server_port}/{tarball(expected)}"}
                version = {**index["manifest"], "dist": dist}
                body = json.dumps({"name": NAME, "dist-tags": {"latest": expected},
                                   "versions": {expected: version}}).encode()
                mime = "application/json"
            elif path == "/" + tarball(expected):
                body, mime = data, "application/octet-stream"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("freeze")
    create.add_argument("--release-commit", help="按发行仓完整提交 SHA 核验固定来源")
    create.add_argument("archive", type=Path)
    create.add_argument("directory", type=Path)
    for name in ("verify", "serve", "readback"):
        command = commands.add_parser(name)
        command.add_argument("--release-commit", help="仅接受指定发行仓完整提交的固定来源清单")
        command.add_argument("directory", type=Path)
        command.add_argument("sha256")
        if name == "readback":
            command.add_argument("metadata", type=Path)
            command.add_argument("access", help="另行回读的访问范围")
            command.add_argument("download", type=Path)
    args = parser.parse_args()
    if args.action == "freeze":
        print(freeze(args.archive, args.directory, args.release_commit))
        return
    index, data = verify(args.directory, args.sha256, args.release_commit)
    if args.action == "serve":
        with registry(index, data) as server:
            print(f"http://127.0.0.1:{server.server_port}/", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    elif args.action == "readback":
        print(readback(index, parse(args.metadata.read_bytes()), args.access, args.download.read_bytes()))
    else:
        print(f"归档与清单核对一致（{index['source']}），未证明制包过程和发布授权，禁止上传")


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, tarfile.TarError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"停止核验，禁止上传：{error}") from error
