"""用发行仓索引固定的经典资源及分发清单制备本地 npm 归档。"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
CLASSIC = "aspnetboilerplate"
PACKAGE = "abp-web-resources"
SOURCE = "src/Abp.Web.Resources/"
ENTRY = "Abp/Framework/scripts/abp.js"
REQUIRED = {ENTRY, "Abp/Framework/scripts/abp.d.ts", "Abp/Framework/scripts/libs/abp.jquery.d.ts",
            "Abp/Framework/scripts/libs/abp.signalr.d.ts", "Abp/Framework/scripts/libs/abp.signalr-client.js"}


def git(repo, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", repo, *args])


def revision(name):
    repo = ROOT / name
    upstream = "bower-abp-resources" if name == PACKAGE else name
    url = f"https://github.com/dusdong/{upstream}.git"
    recorded = git(ROOT, "config", "--blob", ":.gitmodules", "--get", f"submodule.{name}.url")
    if (recorded.decode().strip() != url or
            git(repo, "remote", "get-url", "--all", "origin").decode().strip() != url):
        raise ValueError(f"{name} 来源不符")
    pin = git(repo, "rev-parse", "HEAD").decode().strip()
    if git(ROOT, "ls-files", "--stage", "--", name).decode().strip() != f"160000 {pin} 0\t{name}":
        raise ValueError(f"{name} 实际检出与发行仓 gitlink 不符")
    paths = ("package.json", "LICENSE") if name == PACKAGE else (SOURCE + "Abp/Framework",)
    if git(repo, "status", "--porcelain", "--", *paths):
        raise ValueError(f"{name} 的制包输入有本地变更")
    return pin


def inputs(pins):
    files = {name: git(ROOT / PACKAGE, "cat-file", "blob", f"{pins[PACKAGE]}:{name}")
             for name in ("package.json", "LICENSE")}
    manifest = json.loads(files["package.json"])
    if manifest["name"] != PACKAGE or manifest["main"] != ENTRY or manifest.get("dependencies"):
        raise ValueError("分发包名称、入口或运行时依赖不符")
    tree = git(ROOT / CLASSIC, "ls-tree", "-rz", pins[CLASSIC], "--", SOURCE + "Abp/Framework")
    if not tree:
        raise ValueError("经典仓缺少资源目录")
    for row in tree.decode().rstrip("\0").split("\0"):
        metadata, path = row.split("\t")
        mode, kind, sha = metadata.split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError(f"仅接受普通资源文件 {path}")
        files[path.removeprefix(SOURCE)] = git(ROOT / CLASSIC, "cat-file", "blob", sha)
    if missing := REQUIRED - files.keys():
        raise ValueError(f"缺少资源 {sorted(missing)}")
    return files


def verify(archive, files):
    with tarfile.open(archive, "r:gz") as package:
        expected = sorted("package/" + key for key in files)
        if sorted(package.getnames()) != expected:
            raise ValueError("归档文件清单不符")
        for item in package:
            key = item.name.removeprefix("package/")
            if not item.isfile() or package.extractfile(item).read() != files[key]:
                raise ValueError(f"归档内容不符 {key}")


def pack(output):
    pins = {name: revision(name) for name in (CLASSIC, PACKAGE)}
    files = inputs(pins)
    output = output.resolve()
    output.mkdir(mode=0o700, parents=True)
    staging = output / "input"
    for name, data in files.items():
        path = staging / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    subprocess.run(["npm", "pack", "--ignore-scripts", "--offline", "--silent", "--cache", str(output / "cache"),
                    "--pack-destination", str(output)], check=True, cwd=staging)
    archive, = output.glob("*.tgz")
    verify(archive, files)
    index = {"revisions": pins, "archive": archive.name, "sha256": sha256(archive.read_bytes()).hexdigest(),
             "files": {key: sha256(data).hexdigest() for key, data in files.items()}}
    (output / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    print(f"已核对 {len(files)} 个文件，归档 SHA-256 {index['sha256']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="新建的独占目录")
    pack(parser.parse_args().output)
