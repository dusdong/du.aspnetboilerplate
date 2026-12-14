#!/usr/bin/env python3
"""从独立离线源复验本地补丁，不用于正式制包或发布。"""

import argparse
from pathlib import Path
import shutil

from next_major_public_consumer import MAPPING_NAMES, mapping_acceptance, mapping_direct
from r2_assets import check_reachable
from r2_packages import NUGET_SOURCE, write_json
from verify import read_json, require, sha256
from verify_next_major_consumer import NextMajorRun


class ServicingRun(NextMajorRun):
    profile = "local-servicing"
    version = "10.6.0-preview.1.servicing.20261214.2"
    sqlite_version = "10.0.16"

    def isolated_consumer(self, tfm, feed, versions, label):
        root, env, restore, build = super().isolated_consumer(tfm, feed, versions, label)
        config = root / "NuGet.Config"
        config.write_text(config.read_text().replace(NUGET_SOURCE, self.public_source))
        for command in (restore, build):
            command.extend(["-m:1", "-p:UseSharedCompilation=false", "-p:LocalServicing=true"])
        return root, env, restore, build

    def mapping(self, root, manifest):
        work = root / "mapping"
        require(read_json(work / "source.json") == manifest["source"], "映射输入混批")
        proof = read_json(work / "probe-inputs.json")
        require(proof["sqlite"] == self.sqlite_version, "映射 SQLite 覆盖与本批不符")
        project = work / "consumer"
        assets = read_json(project / "obj/project.assets.json")
        direct = assets["project"]["frameworks"]["net10.0"]["dependencies"]
        expected = mapping_direct(self.version, self.sqlite_version)
        require({k: v["version"] for k, v in direct.items()} ==
                {k: f"[{v}, {v}]" for k, v in expected.items()}, "映射探针直接依赖不符")
        graph = assets["targets"]["net10.0"]
        check_reachable(graph, direct, "net10.0")
        packages = {}
        reuse = read_json(work / "candidate-mapping.json")["independentReuse"]
        for identity, node in graph.items():
            name, version = identity.split("/")
            folder = work / "packages" / identity.lower()
            archive = folder / f"{name.lower()}.{version}.nupkg"
            source = str(root / "feed") if name in manifest["packages"] else self.public_source
            require(read_json(folder / ".nupkg.metadata")["source"] == source, f"{identity} 来源不符")
            if name in MAPPING_NAMES:
                digest = (reuse[name]["archiveSha256"] if name in reuse
                          else manifest["packages"][name]["nupkg"]["sha256"])
                require(sha256(archive) == digest, f"{identity} 映射归档漂移")
            packages[name] = {"archive": str(archive), "runtime": node.get("runtime", {})}
        managed = {name for name in packages if name.startswith(("Du.", "Abp", "AutoMapper"))}
        require(managed == set(MAPPING_NAMES), f"映射闭包不符：{managed}")
        loaded, scenarios = mapping_acceptance(read_json(work / "business.json"),
                                               read_json(project / "projection-columns.json"), packages,
                                               project / "bin/Release/net10.0", self.dotnet, self.sqlite_version)
        write_json(self.evidence_file("mapping.json"), {"assemblies": loaded, "business": scenarios})

    def load_input(self, args):
        root = args.result
        manifest = root / "modules/manifest.json"
        require(sha256(manifest) == args.manifest_sha256, "本地制包清单摘要不符")
        data = read_json(manifest)
        source = data["source"]
        require(source["mode"] == self.profile and source["version"] == self.version and
                source["commit"] == "311742f31181f4f18630df0d4f2e8d767572b1b8", "制包模式、版本或基线不符")
        feed = root / "feed"
        checksums = root / "nupkg.sha256"
        for folder, kind in (("feed", "nupkg"), ("symbols", "snupkg")):
            directory = root / folder
            files = {f"{name}.{self.version}.{kind}": row[kind] for name, row in data["packages"].items()}
            require(len(files) == 11 and set(files) == {p.name for p in directory.iterdir()}, "混批或缺件")
            for name, row in files.items():
                path = directory / name
                require(path.resolve() == path and name == row["name"] and sha256(path) == row["sha256"],
                        f"{name} 来源或摘要不符")
        self.mapping(root, data)
        paths, baseline = self.candidate_input(feed, checksums, source["commit"], version=self.version)
        return feed, paths, baseline, source["commit"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("result", "old-feed", "mirror", "evidence"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    for path in (args.result, args.old_feed, args.mirror, args.evidence):
        require(path.resolve() == path, "请使用不经链接的绝对路径")
    args.evidence.mkdir()
    run = ServicingRun(args.evidence, Path(shutil.which("dotnet")))
    run.old_feed = args.old_feed
    run.public_source = str(args.mirror)
    args.old_only = False
    return run.execute(args)


if __name__ == "__main__":
    raise SystemExit(main())
