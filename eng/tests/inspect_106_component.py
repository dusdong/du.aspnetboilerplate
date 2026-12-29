"""隔离主符对。inspect 只在新目录编译固定检查器，replay 仅复读原件和本地 Git 对象。"""

import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import observe_106 as check
    import observe_106_inspect as tools
    import stable_106_consume as consume
    from existing_106_proof import digest, json_bytes, read, same, write
    from verify import require
finally:
    del sys.path[0]

stable = consume.stable


def frozen(bundle, sequence):
    release = stable.Release()
    name = consume.component(release, sequence)
    manifest = json_bytes(read(bundle / "manifest.json", stable.MANIFEST_SHA))
    row = manifest["packages"][name]
    main, symbol = list(release.items.values())[sequence - 1:sequence + 1]
    require(consume.component(release, sequence + 1) == name and main["version"] == row["version"]
            and main["dependencies"] == {consume.probe.CORE: "[10.6.0]"}
            and symbol["dependencies"] == {name: f"[{row['version']}]"}, "主符或核心前置不符")
    paths = []
    for item in (main, symbol):
        asset = row[item["kind"]]
        same(asset, {k: item[k] for k in ("path", "bytes", "sha256")}, "冻结归档与分件索引不符")
        path = check.checked(bundle / asset["path"])
        release.check_file(path, item)
        check.metadata(path, name, row)
        paths.append(path)
    return name, (name + "." + row["version"], row, *paths, manifest["inputs"])


def inspect(work, pair, receipt_sha):
    key, row, main, symbols, inputs = pair
    work.mkdir(mode=0o700)
    env = tools.environment(work) | dict(NUGET_CERT_REVOCATION_MODE="offline", DOTNET_EnableDiagnostics="0")
    write(work / "global.json", stable.encoded(dict(sdk=dict(version=tools.SDK, rollForward="disable"))))
    write(work / "NuGet.Config", tools.CONFIG.encode())
    builds = tools.build(work, env, inputs["tools"]["Program.cs"])
    require(all(result["exitCode"] == 0 for result in builds.values()), "符号检查器构建失败，见 build.log")
    folder = work / key
    folder.mkdir()
    for archive, kind in ((main, "dll"), (symbols, "pdb")):
        asset = row[kind]
        with ZipFile(archive) as handle:
            pin = write(folder / Path(asset["path"]).name, handle.read(asset["path"]))
        require(pin == asset["sha256"], "归档内资产与定稿不符")
    result = dict(symbolsSha256=row["snupkg"]["sha256"])
    for tool in builds:
        result[tool] = tools.execute(work, env, folder / f"{tool}.log", tools.inspect_args(tool, key, row))
    proof = dict(receiptSha256=receipt_sha, tools=builds, inspection=result)
    return write(work / "proof.json", stable.encoded(proof))


def sources(name, pair):
    # 只从独立固定的定稿映射取路径。命令不接受检查日志提供的路径、地址或提交。
    _, row, _, _, inputs = pair
    commit = row["baseCommit"]
    repo = tools.ROOT / tools.CLASSIC
    mapping = {p: pin for p, pin in inputs["files"][tools.CLASSIC].items()
               if p.startswith(f"src/{name[3:]}/") and p.endswith(".cs")}
    require(mapping, "定稿缺本组件源码")
    for path, pin in mapping.items():
        raw = subprocess.check_output(["git", "--no-replace-objects", "cat-file", "blob", f"{commit}:{path}"],
                                      cwd=repo, env=dict(PATH=os.environ["PATH"], GIT_NO_LAZY_FETCH="1",
                                                         GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0"))
        require(digest(raw) == pin, "生产提交源码与定稿不符")
    return len(mapping)


def execute(args):
    name, pair = frozen(args.bundle, args.sequence)
    receipt = consume.consumption(SimpleNamespace(command="replay", bundle=args.bundle, receipt=args.receipt,
                                                  receipt_sha256=args.receipt_sha256), name, None)
    if args.command == "inspect":
        work = consume.report.output_path(args.output, args.bundle)
        require(not work.is_relative_to(args.receipt.resolve()), "输出不能位于消费原件内")
        pin = inspect(work, pair, args.receipt_sha256)
    else:
        work = consume.directory(args.proof.absolute())
        pin = args.proof_sha256
    proof = json_bytes(read(work / "proof.json", pin))
    require(proof["receiptSha256"] == args.receipt_sha256, "配对检查引用了其他消费回执")
    result = check.pairing(work, name, pair, proof, proof["inspection"])
    loaded = json_bytes(read(args.receipt / "receipt.json", args.receipt_sha256))["loaded"]
    require(result["dllSha256"] == loaded[Path(pair[1]["dll"]["path"]).name]["sha256"], "实载与符号对应 DLL 不符")
    return receipt | dict(pair=result, gitSources=sources(name, pair), proofSha256=pin, symbolService="unchecked")


def main(argv=None):
    parser = stable.Parser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("inspect", "replay"):
        cmd = sub.add_parser(command, allow_abbrev=False)
        cmd.add_argument("--sequence", required=True, type=int, choices=(9, 11))
        cmd.add_argument("--bundle", type=Path, required=True)
        cmd.add_argument("--receipt", type=Path, required=True)
        cmd.add_argument("--receipt-sha256", required=True)
        if command == "inspect":
            cmd.add_argument("--output", type=Path, required=True)
        else:
            cmd.add_argument("--proof", type=Path, required=True)
            cmd.add_argument("--proof-sha256", required=True)
    try:
        args = stable.parse_args(parser, argv)
    except (stable.Invalid, consume.VerificationError):
        print("隔离主符参数不符", file=sys.stderr)
        return 2
    try:
        print(stable.encoded(execute(args)).decode(), end="")
        return 0
    except consume.ERRORS as error:
        print("隔离主符复核停止，" + consume.failure(error)["reason"], file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
