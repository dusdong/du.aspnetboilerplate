"""由 D 批冻结双包派生独立 AutoMapper 发行清单。"""

from zipfile import ZipFile

import r5_oidc
from r2_packages import metadata_groups, nuspec_metadata, package_archive
from r3_leaf_packages import bytes_sha256, checked_file
from r4_public_release import SIGNATURE
from verify import read_json, require


def standalone_mapper_manifest(root, batch_sha, *, verify_carried=True):
    inputs = r5_oidc.STANDALONE_MAPPER_INPUTS
    hosted = r5_oidc.STANDALONE_MAPPER
    require(batch_sha == inputs["batchSha256"], "独立引擎只接受已登记的 D 批冻结清单摘要")
    batch = read_json(checked_file(root, "manifest.json", batch_sha))
    name, version = batch["packageId"], batch["version"]
    engine, coordination = batch["source"], batch["coordination"]
    commit = inputs["productionGitlinks"]["AutoMapper"]
    require(batch["schema"] == "du.r5.standalone-mapper-stable/1" and batch["status"] == "local-ready"
            and (name, version) == ("Du.AutoMapper", "14.0.2") and engine["commit"] == commit
            and coordination["proposedTag"] == hosted.tag and coordination["tagCommit"] is None
            and coordination["requiredProductionGitlink"] == commit
            and coordination["repository"] == f"https://github.com/{r5_oidc.REPO}",
            "D 批包身份、生产提交或拟用标签有差异")
    require(list(batch["archives"]) == ["main", "symbols"], "发行需要主包和符号包，按此顺序登记")
    require({row["name"]: {"sha256": row["sha256"], "length": row["size"]} for row in batch["archives"].values()}
            == inputs["archives"], "D 批归档身份与托管工作流不符")
    tfm = batch["build"]["packageFramework"]
    archives = {}
    for kind, extension, member_extension in (("main", "nupkg", "dll"), ("symbols", "snupkg", "pdb")):
        row, asset = batch["archives"][kind], batch["assets"][kind]
        path = checked_file(root, row["path"], row["sha256"])
        require(path.name == row["name"] == f"{name}.{version}.{extension}" and path.stat().st_size == row["size"],
                f"D 批 {kind} 归档名或长度不符")
        member = f"lib/{tfm}/AutoMapper.{member_extension}"
        with ZipFile(path) as archive:
            package_archive(archive, {member})
            metadata = nuspec_metadata(archive)
            require((metadata.findtext("id"), metadata.findtext("version")) == (name, version)
                    and metadata.find("repository").attrib.get("commit") == commit
                    and metadata.find("repository").attrib.get("url") == engine["engineRepository"]
                    and SIGNATURE not in archive.namelist(), f"D 批 {kind} 包身份、来源或签名状态不同")
            require(not any(dep.get("id", "").casefold().startswith("du.")
                            for dep in metadata.findall(".//dependency")),
                    "独立引擎归档含须核验的内部依赖")
            if kind == "main":
                dependencies = metadata_groups(metadata, "dependencies", "id")
                require(dependencies.keys() == {tfm} and dependencies[tfm].keys() == {"Microsoft.Extensions.Options"}
                        and dependencies[tfm]["Microsoft.Extensions.Options"]["version"] == "8.0.0",
                        "主包的目标框架或外部依赖与 D 批登记不同")
            payload = archive.read(member)
            require(asset["path"] == member and asset["size"] == len(payload)
                    and asset["sha256"] == bytes_sha256(payload), f"D 批 {member} 的内容不同")
        archives[kind] = {"path": row["path"], "sha256": row["sha256"], "length": row["size"]}

    inspection = "evidence/inspection-summary.json"
    debug = read_json(checked_file(root, inspection, batch["evidence"][inspection]["sha256"]))["debug"]
    return {
        "schemaVersion": 2, "batchKind": "standalone-mapper",
        "release": {"repository": r5_oidc.REPO, "tag": hosted.tag,
                    "workflow": hosted.workflow, "productionGitlinks": inputs["productionGitlinks"]},
        "nugetSource": r5_oidc.NUGET_SOURCE, "batchSha256": batch_sha, "publishOrder": [name],
        "packages": {name: {"version": version, "archive": archives["main"], "symbols": archives["symbols"],
                            "directInternalDependencies": {}, "targetDependencies": {tfm: {}},
                            "targets": {tfm: {"dll": batch["assets"]["main"]["path"],
                                              "pdb": batch["assets"]["symbols"]["path"], "debug": debug}}}},
    }, batch
