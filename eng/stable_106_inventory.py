"""从完整定稿离线复算托管索引。只输出公开字段，调用者独立核定摘要。"""

import json
import os
from pathlib import Path
import sys

import check_106_stable_login as login
import next_major_public as public
import rehearse_106_stable_release as rehearsal
from verify import read_json, require, sha256


def inventory(selected, versions, *, batch="final"):
    require(batch in ("final", "revised"), "该索引仅支持定稿及观测修订")
    plan = rehearsal.inventory(selected, versions, batch=batch)
    path = selected / "manifest.json"
    require(not path.is_symlink() and sha256(path) == rehearsal.BATCHES[batch], "定稿清单不符")
    manifest = read_json(path)
    inputs = manifest["inputs"]
    packages = {}
    for name, package in manifest["packages"].items():
        row = {key: package[key] for key in ("version", "repository", "baseCommit", "dll", "pdb")}
        if name == public.OLD_NAME:
            require(package["nupkg"]["sha256"] == public.OLD_SIGNED and package["pdb"]["sha256"] == public.OLD_PDB
                    and inputs["engineSymbolsSha256"] == public.OLD_SYMBOL, "复用引擎身份不符")
            row.update(signedSha256=public.OLD_SIGNED, symbolsSha256=public.OLD_SYMBOL)
        else:
            row["members"] = public.member_digests(selected / package["nupkg"]["path"])
        packages[name] = row
    if batch == "revised":
        plan["revision"] = inputs["revision"]
    return plan | {"packages": packages, "gitlinks": login.GITLINKS, "releaseCommit": inputs["releaseCommit"],
                   "sourceManifestSha256": rehearsal.MANIFEST_SHA, "manifestSha256": rehearsal.BATCHES[batch],
                   "versionsSha256": rehearsal.VERSIONS_SHA, "tools": inputs["tools"]}


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    if len(sys.argv) != 3:
        sys.exit("请提供定稿目录、版本表")
    print(json.dumps(inventory(Path(sys.argv[1]).resolve(), Path(sys.argv[2])), ensure_ascii=False, indent=2))
