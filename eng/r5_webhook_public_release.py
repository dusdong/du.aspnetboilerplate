"""从正式 Webhook 冻结归档派生托管发行清单。"""

from pathlib import Path

import r5_oidc
from r3_leaf_packages import checked_file
from r5_webhook_release_batch import CARRY, verify_batch
from verify import require


def archive_identity(row):
    return {"path": row["file"], "sha256": row["sha256"], "length": row["length"]}


def webhook_manifest(root, batch_sha, *, verify_carried=True):
    require(batch_sha == r5_oidc.WEBHOOK_BATCH_SHA, "Webhook 发行只接受登记的正式冻结批次")
    # 每个入口复核冻结库存、实际 nuspec、派生来源及符号登记。
    frozen = verify_batch(root, batch_sha)
    hosted = r5_oidc.WEBHOOK
    inputs = r5_oidc.WEBHOOK_INPUTS
    gitlinks = inputs["productionGitlinks"]
    require(frozen["framework"]["commit"] == gitlinks["aspnetboilerplate"], "Webhook 框架生产提交不匹配")
    packages, carried, archives = {}, {}, {}
    for name, row in frozen["packages"].items():
        main = row["main"]
        if row["kind"] == CARRY:
            evidence = main["checksumAttachmentEntry"]
            carried[name] = {"version": main["version"], "role": main["role"], "archive": archive_identity(main),
                             "publicEvidence": {"uploadSha256": evidence["uploadSha256"],
                                                "downloadSha256": main["sha256"], "downloadUrl": main["baselineUrl"],
                                                "evidenceTag": evidence["evidenceTag"]}}
            continue
        symbols = row["symbols"].get("upload")
        for item in [main, *([symbols] if symbols else [])]:
            archives[Path(item["file"]).name] = {"sha256": item["sha256"], "length": item["length"]}
        packages[name] = {
            "version": main["version"], "role": row["kind"], "archive": archive_identity(main),
            "targets": row["symbols"]["targets"], "targetDependencies": row["internalDependencies"],
            "symbols": archive_identity(symbols) if symbols else None,
        }
    require(archives == inputs["archives"], "Webhook 托管归档集合或身份不匹配")
    for kind, suffix in (("main", ".nupkg"), ("symbols", ".snupkg")):
        require({Path(path).name for path in frozen["upload"][kind]} ==
                {name for name in archives if name.endswith(suffix)}, f"Webhook {kind} 队列不匹配")
    return {
        "schemaVersion": 2, "batchKind": "webhook",
        "release": {"repository": r5_oidc.REPO, "tag": hosted.tag, "workflow": hosted.workflow,
                    "productionGitlinks": gitlinks, "qualificationCommit": frozen["coordinatorCommit"]},
        "nugetSource": r5_oidc.NUGET_SOURCE, "batchSha256": batch_sha,
        "publishOrder": frozen["mainPackageTopologicalOrder"], "packages": packages, "carried": carried,
    }, frozen


def upload_approval(path, digest, expected):
    from verify import read_json

    record = read_json(checked_file(path.parent, path.name, digest))
    require(all(record.get(key) == value for key, value in expected.items())
            and all(isinstance(record.get(key), str) and record[key].strip() for key in ("approvedBy", "reference")),
            "单件上传授权须覆盖当前操作、发布者、目标、草稿、登录与冻结归档")
    return {"approvedBy": record["approvedBy"], "reference": record["reference"], "sha256": digest}
