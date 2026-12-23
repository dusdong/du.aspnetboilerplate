#!/usr/bin/env python3
"""离线复核 10.6 稳定签前原件。默认只读，显式选择仅记录本机演练，不授权或执行发行。"""

import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile
from zlib import error as DeflateError

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")

import prepare_106_stable_packages as stable
from release_plan import Invalid, Parser, baseline, check
from verify import VerificationError
from verify_preview_handoff import HandoffError

MANIFEST_SHA = stable.SOURCE_MANIFEST_SHA
VERSIONS_SHA = stable.VERSIONS_SHA
BATCHES = {"original": MANIFEST_SHA, "final": stable.FINAL_MANIFEST_SHA,
           "revised": "b3f7063cce833d4e7030f5d34d2d0f833c46e85d89a47ab3ec25bbbe029dc105"}
SCOPE = {"scope": "offline-rehearsal", "actionsAllowed": False}


def inventory(selected, versions_file, *, batch="original"):
    check(batch in BATCHES, "未知签前批次")
    try:
        versions = stable.load(stable.checked(versions_file, VERSIONS_SHA))
    except (HandoffError, OSError) as error:
        raise Invalid("冻结版本表读取或摘要核对失败") from error
    try:
        packages = stable.verify(selected, BATCHES[batch], versions)["packages"]
        graph, _ = baseline()
    except subprocess.CalledProcessError as error:
        raise Invalid("无法读取制备提交或生产源码，请核对本地 Git 对象") from error
    except (VerificationError, OSError, ValueError, KeyError, RuntimeError,
            ParseError, BadZipFile, DeflateError, EOFError) as error:
        raise Invalid("签前清单、生产来源或归档复验失败") from error

    archives = []
    for row in graph["packages"]:
        name = row["id"]
        package = packages[name]
        deps = {key: value for key, value in package["dependencies"].items() if key in versions}
        check(deps == {key: f"[{versions[key]}]" for key in row["requires"]}, "稳定版受控前置不符")
        if name == stable.ENGINE:
            continue
        for kind in ("nupkg", "snupkg"):
            requires = deps if kind == "nupkg" else {name: f"[{versions[name]}]"}
            archives.append({"sequence": len(archives) + 1, "id": name, "version": versions[name],
                             "kind": kind, "dependencies": requires, **package[kind]})
    return {"archives": archives, "edges": graph["edges"], "reuse": {stable.ENGINE: versions[stable.ENGINE]}}


def record(archive, batch="original"):
    data = SCOPE | {"manifestSha256": BATCHES[batch], "archive": archive}
    return (json.dumps(data, sort_keys=True) + "\n").encode()


def rehearse(selected, versions, records, archive=None, sha256=None, *, batch="original"):
    check((archive is None) == (sha256 is None), "请选择一件归档并同时指定摘要")
    check(records.is_dir() and not records.is_symlink() and not records.resolve().is_relative_to(selected.resolve()),
          "请在签前目录外指定独立的演练目录")
    report = inventory(selected, versions, batch=batch)
    archives = report["archives"]
    files = sorted(records.iterdir())
    done = len(files)
    check(done <= len(archives), "演练记录过多")
    for index, path in enumerate(files):
        check(path.name == f"{index + 1:02d}.json" and not path.is_symlink() and path.is_file()
              and path.stat().st_nlink == 1 and path.read_bytes() == record(archives[index], batch),
              f"第 {index + 1} 条演练记录缺失或内容不符")
    if archive is not None:
        check(done < len(archives), "本批已全部演练")
        item = archives[done]
        check(archive == item["path"], "只能选择下一件尚未演练的归档")
        check(sha256 == item["sha256"], "所选归档的 SHA-256 不符")
        with (records / f"{done + 1:02d}.json").open("xb") as stream:
            stream.write(record(item, batch))
        done += 1
    return SCOPE | report | {"manifestSha256": BATCHES[batch], "completed": done,
                             "next": archives[done] if done < len(archives) else None}


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    for name in ("selected", "versions", "records"):
        parser.add_argument("--" + name, type=Path, action="append", required=True)
    parser.add_argument("--batch", choices=BATCHES, action="append", help="默认原批，定稿与观测修订批分别指定 final 和 revised")
    parser.add_argument("--archive", action="append", help="清单中的下一件相对路径")
    parser.add_argument("--sha256", action="append", help="该件的签前 SHA-256")
    scope = SCOPE
    try:
        check(sys.version_info >= (3, 12), "需要 Python 3.12+")
        options = vars(parser.parse_args(argv))
        check(all(len(values) == 1 for values in options.values() if values), "禁止重复参数")
        args = {key: values[0] for key, values in options.items() if values}
        scope = SCOPE | {"manifestSha256": BATCHES[args.get("batch", "original")]}
        result = rehearse(**args)
    except (Invalid, OSError) as error:
        reason = str(error) if isinstance(error, Invalid) else "演练目录读取或独占写入失败，请先查看现场"
        print(json.dumps(scope | {"error": reason}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
