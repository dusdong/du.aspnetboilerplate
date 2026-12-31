"""由当前已核回执生成 10.6 公开候选。仅做本地比对，无外查或发布入口。"""

from hashlib import sha256
import re

import publish_106_stable as stable
import release_scope as scope
from existing_106 import REVISION


_, TAG, OBJECT, COMMIT = stable.ISSUER_TAG
ACCEPTANCE = ("install", "consumer", "upgrade1054", "rollback1054", "upgradePreview", "rollbackPreview")
CHECKSUMS = "SHA256SUMS.txt"


def digest(value):
    return sha256(value).hexdigest()


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def target_identity(target, *, published=False):
    """两份已取得的 Release 观察，原附件来自完整分页。禁止在原草稿上直接发布。"""
    scope.require((target["tagObject"], target["tagCommit"]) == (OBJECT, COMMIT), "附注标签或目标不符")
    original, public = target["original"], target["public"]
    old_id, new_id = str(original["id"]), str(public["id"])
    scope.require(old_id == str(target["draftId"]) and new_id != old_id, "原草稿错绑或未隔离")
    for release, draft in ((original, True), (public, not published)):
        identifier = str(release["id"])
        scope.require(identifier.isdecimal() and release["url"] == f"https://api.github.com/repos/{stable.oidc.REPO}/releases/{identifier}"
                and release["tag_name"] == TAG and release["target_commitish"] == COMMIT
                and release["draft"] is draft and release["prerelease"] is False, "目标仓、草稿、版本或提交不符")
    expected = stable.Release().items
    assets = {a["name"]: a for a in original["assets"]}
    ids = {name: str(row["id"]) for name, row in assets.items()}
    scope.require(len(original["assets"]) == len(expected) == len(set(ids.values())) and assets.keys() == expected.keys()
            and digest(stable.encoded(ids)) == target["assetsSha256"], "原附件集合或 ID 有变")
    for name, row in assets.items():
        scope.require(row["state"] == "uploaded" and row["size"] == expected[name]["bytes"]
                and row["digest"] == "sha256:" + expected[name]["sha256"], "原草稿附件错件")
    if not published:
        scope.require(public["assets"] == [] and public["body"] in (None, ""), "独立目标已含附件或正文，先查原操作")
    labels = {name: row.get("label") for name, row in assets.items()}
    return dict(releaseId=new_id, draftId=old_id, assetsSha256=target["assetsSha256"],
                labelsSha256=digest(stable.encoded(labels)))


def summarize(items, report):
    """候选身份和公开下载值分列。仅在相同有效键及实物上复用已核结论。"""
    expected = {tuple(scope.identity(item)): item for item in items}
    rows = {}
    for row in report["items"]:
        key = tuple(row["key"])
        scope.require(key in expected and key not in rows, "未知或重复的公开结果键")
        item = expected[key]
        scope.require((row["sequence"], row["role"], row["sha256"]) ==
                (item["referenceSequence"], item["sourceRole"], item["sha256"]), "位置、来源或有效实物错绑")
        rows[key] = row
    verified, missing, mains = [], [], {}
    forbidden = {i["parentSha256"] for i in items if i["sourceRole"] == "revision"}
    for item in items:
        name, n = item["packageId"], item["referenceSequence"]
        row = rows.get(tuple(scope.identity(item)))
        if n == 14 and "waivedSymbol14" in report:
            # 仅本次独立修订。原始行仍为 unknown，不计入已验实物或公开校验清单。
            scope.require(report["isolated"] is False and report["waivedSymbol14"] == REVISION[14][1]
                    and items[13]["sha256"] == REVISION[13][1]
                    and row == dict(sequence=14, role="revision", state="unknown", missing=[],
                                    key=[scope.SOURCE, "du.abp.opentelemetry", "0.2.0", "symbols"],
                                    sha256=REVISION[14][1]), "修订符号 14 不符合本次豁免范围")
            continue
        if report["isolated"] is not False or not row or row["state"] not in scope.DONE or row["missing"]:
            missing.append(dict(sequence=n, packageId=name, need="verified"))
            continue
        signed = row.get("signedMainSha256")
        result = dict(sequence=n, packageId=name, version=item["version"], kind=item["kind"],
                      candidateSha256=item["sha256"], signedMainSha256=signed)
        if not signed:
            missing.append(dict(sequence=n, packageId=name, need="signedMainSha256"))
            continue
        scope.require(valid_hash(signed) and signed not in forbidden, "签后摘要无效或混入禁发原件")
        if item["kind"] == "main":
            if n is None:
                scope.require(signed == item["sha256"] == stable.public.OLD_SIGNED, "复用引擎签后件不符")
            else:
                scope.require(signed != item["sha256"], "签前值不能代替签后摘要")
            mains[name] = signed
        else:
            if name not in mains or not row.get("archiveSha256") or not row.get("pdbSha256"):
                missing.append(dict(sequence=n, packageId=name, need="main/archive/pdb"))
                continue
            scope.require(signed == mains[name] and row["archiveSha256"] == item["sha256"]
                    and row["pdbSha256"] == item["asset"]["sha256"], "符号归档、服务 PDB 或同版主包不符")
            result.update(archiveSha256=row["archiveSha256"], pdbSha256=row["pdbSha256"])
        verified.append(result)
    return verified, missing


def prepare(audit, report, *, target=None, acceptance=None):
    """调用方提供已核的实物、当前结果及适用验收回执摘要。候选永不授予发布权限。"""
    items = scope.candidate(audit)
    verified, missing = summarize(items, report)
    evidence = acceptance or {}
    for step in ACCEPTANCE:
        if not valid_hash(evidence.get(step)):
            missing.append(dict(need=step))
    destination = target_identity(target) if target else None
    if not destination:
        missing.append(dict(need="independentTarget"))
    checksums, attachments = "", []
    if not missing:
        for result in verified:
            extension = "nupkg" if result["kind"] == "main" else "snupkg"
            download = result.get("archiveSha256", result["signedMainSha256"])
            checksums += f'{download}  {result["packageId"]}.{result["version"]}.{extension}\n'
        raw = checksums.encode()
        attachments.append(dict(name=CHECKSUMS, bytes=len(raw), sha256=digest(raw)))
    notes = scope.notes(items, not missing)
    if "waivedSymbol14" in report:
        notes += ("\n## 校验与调试\n\n"
                  "本次校验范围为 27 个主包和 25 个独立符号包。"
                  "`Du.Abp.OpenTelemetry 0.2.0` 主包不含 PDB，公开调试符号未核验。"
                  "该独立符号包不在 `SHA256SUMS.txt` 中。\n")
    return dict(status="draft" if missing else "candidate", releaseReady=False, verified=verified, missing=missing,
                notes=notes, checksums=checksums, attachments=attachments, target=destination)


def readback(prepared, target, download):
    """获准发布后，比对调用方匿名回读的发布对象与校验文件字节。"""
    scope.require(prepared["status"] == "candidate" and prepared["target"] == target_identity(target, published=True),
            "发布对象或原草稿发生变化")
    release = target["public"]
    scope.require(release["published_at"] and release["body"] == prepared["notes"] and len(release["assets"]) == 1,
            "缺发布时间或公开正文、链接、附件集合不符")
    asset = release["assets"][0]
    expected, = prepared["attachments"]
    scope.require(asset["name"] == expected["name"] and asset["state"] == "uploaded"
            and asset["size"] == len(download) == expected["bytes"]
            and asset["digest"] == "sha256:" + expected["sha256"] and digest(download) == expected["sha256"],
            "公开附件或下载摘要不符")
    return dict(status="verified", releaseId=release["id"], publishedAt=release["published_at"])
