"""只读复核原账本副本与观测修订实物。没有派发、放行或写账本入口。"""

import argparse
import json
import os
from pathlib import Path

import publish_106_stable as hosted
from rehearse_106_stable_release import BATCHES, SCOPE
from stable_106_inventory import inventory
from verify import require


def compare(old, revised):
    require(old["manifestSha256"] == revised["revision"]["parentManifestSha256"] == BATCHES["final"]
            and revised["manifestSha256"] == BATCHES["revised"], "母本或修订批次不符")
    for key in ("gitlinks", "versionsSha256", "sourceManifestSha256", "edges", "reuse", "releaseCommit", "tools"):
        require(old[key] == revised[key], "母本身份变化 " + key)
    require(old["packages"].keys() == revised["packages"].keys(), "包集合变化")
    for name, package in old["packages"].items():
        current = revised["packages"][name]
        if name == "Du.Abp.OpenTelemetry":
            require(all(current[key] == package[key] for key in ("version", "repository", "baseCommit")),
                    "观测生产身份变化")
        else:
            require(package == current, "非观测包或复用引擎变化 " + name)
    before, after = old["archives"], revised["archives"]
    require(len(before) == len(after) == 52, "序列长度不符")
    for index, (a, b) in enumerate(zip(before, after), 1):
        require(a["sequence"] == index, "归档乱序")
        if index in (13, 14):
            require(a["id"] == "Du.Abp.OpenTelemetry" and a["kind"] == ("nupkg" if index == 13 else "snupkg")
                    and a["sha256"] != b["sha256"] and a | {"bytes": b["bytes"], "sha256": b["sha256"]} == b,
                    "观测修订件错位或未修订")
        else:
            require(a == b, "复用件漂移 " + str(index))


def checkpoint(old, revised, records):
    """未决项没有下一件，已验证的连续前缀仅能沿用相同字节。"""
    compare(old, revised)
    book = records if isinstance(records, hosted.Ledger) else None
    if book is not None:
        records = book.records
    require(1 <= len(records) <= 52, "缺少原账本或条目超限")
    archives = revised["archives"]
    result = SCOPE | {"parent": old["manifestSha256"], "revision": revised["manifestSha256"],
                      "changed": [13, 14], "unchanged": 50, "next": None}
    for index, entry in enumerate(records):
        item = old["archives"][index]
        if "recordType" in entry:
            require(book is not None and entry["recordType"] in ("existingEvidence", "pairReference")
                    and item == archives[index],
                    "新凭据须经完整账本复核，独立修订不兼容内置演练批")
            continue
        binding = entry["binding"]
        require(binding["manifestSha256"] == old["manifestSha256"] and binding["sequence"] == index + 1
                and binding["fileName"] == Path(item["path"]).name and binding["uploadSha256"] == item["sha256"],
                "旧批绑定、次序或摘要不符")
        if entry["status"] != "verified":
            require(index == len(records) - 1, "未决后存在后续条目")
            return result | {"verified": index, "blocked": index + 1, "status": entry["status"]}
        require(item == archives[index], "已核件与修订件不同，禁止沿用")
    if book and book.pair and len(records) + 1 in hosted.PAIR_POSITIONS:
        return result | {"verified": len(records), "blocked": len(records) + 1, "status": "pair-reference-required"}
    return result | {"verified": len(records), "status": "simulation-only",
                     "next": archives[len(records)] if len(records) < len(archives) else None}


def inspect(parent, revised, versions, ledger):
    old = inventory(parent, versions)
    require(old == hosted.load(hosted.INDEX, hosted.INDEX_SHA), "原定稿与托管索引不符")
    records = hosted.Ledger(hosted.Release(), ledger.resolve())
    return checkpoint(old, inventory(revised, versions, batch="revised"), records)


if __name__ == "__main__":
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in ("parent", "revised", "versions", "ledger"):
        parser.add_argument("--" + option, required=True, type=Path)
    print(json.dumps(inspect(**vars(parser.parse_args())), ensure_ascii=False, indent=2))
