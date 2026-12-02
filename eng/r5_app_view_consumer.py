"""以实际签后下载登记验证 R5 应用视图单包的四个公开模板入口。"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from r2_packages import NUGET_SOURCE
from r3_leaf_packages import checked_file
from r3_template_net9_packages import CandidateRun, TOPOLOGY, selected_archive
from r3_template_net10_upgrade import UpgradeBuildRun
from r3_web_host import INPUTS, TEMPLATE, artifact, expected_projects, project_path, write_json
from r4_public_release import Dotnet, NuGet, compare_packages, normalized_owners
from r4_template_assets import ENTRY_LABELS, WEB_ONLY, verify_build_entry
from r4_template_consumer import FrozenPackages
from r5_app_view_batch import PACKAGE, TARGETS
from r5_oidc import APP_VIEW_BATCH_SHA, APP_VIEW_GITLINKS, OWNER
from r5_public_release import load_release, verified_downloads
from r5_template_consumer import R5_RUNTIME_PATCH_PREIMAGES
from verify import ROOT, VerificationError, make_run_directory, read_json, require, sha256


PROFILE = "r5-app-view-public"
MATRIX = tuple((tfm, entry) for tfm in TARGETS for entry in ENTRY_LABELS)
RUNTIME_PATCH_PREIMAGES = R5_RUNTIME_PATCH_PREIMAGES | {"Web.Core": "d0394cfc76773a4e1f502eda76f0ca3d99e19524"}
HISTORICAL_RUNNER = ".git/prepare-r5-aspnetcore-app-view-release/package-3/runner"
VIEW_FIXTURES = {
    "AppViewFixture.cs": "624ed2a803f34f006a63726beec8e25d0aa59db5797dabc98a14bbdb5fa8cff8",
    "Allowed.cshtml": "1d0801bada6c604ea52747bfa4795c0a39b28cf1595ece461208105e083ced75",
    "Other.cshtml": "64468b2e76e66b126c8af366db2a09fa2857df3afaf62c17fecf21bfcab2fc9b",
}
CACHE_ENV = ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH", "NUGET_PLUGINS_CACHE_PATH", "NUGET_SCRATCH")


def qualify(args):
    manifest, batch, _ = load_release(args.batch_root, APP_VIEW_BATCH_SHA, args.release_manifest,
                                      args.manifest_sha256, app_view=True)
    downloads = verified_downloads(args.verified_downloads, args.downloads_sha256, manifest,
                                   args.manifest_sha256, APP_VIEW_BATCH_SHA)
    return batch, downloads


def package_rows(batch, tfm):
    records = batch["carriedPackages"] | {PACKAGE: batch["candidate"]["main"]}
    for name, archive in records.items():
        groups = archive["dependencies"]
        compatible = (tfm,) if name == PACKAGE else (tfm, "net9.0", "net8.0")
        target = next((group for group in compatible if group in groups), None)
        require(target is not None, f"{name} 缺少 {tfm} 可用的归档目标")
        assets = [member for member in archive["members"] if member.startswith(f"lib/{target}/")
                  and member.endswith(".dll")]
        require(len(assets) == 1, f"{name} {target} 维护 DLL 不唯一：{assets}")
        asset, = assets
        digest = archive["members"][asset]
        if name == PACKAGE:
            require(batch["targets"][tfm]["dll"] == {"asset": asset, "sha256": digest},
                    f"{tfm} 主包 DLL 与双目标登记不符")
        dependencies = {key: row["version"] for key, row in groups[target].items()}
        yield name, archive, {"id": name, "version": archive["version"], "repository": archive["repository"]["url"],
                              "archive": archive["file"], "archiveSha256": archive["sha256"], "asset": asset,
                              "assetSha256": digest}, dependencies


def install_view_fixture(template, fixture_root):
    paths = {name: checked_file(fixture_root, name, digest) for name, digest in VIEW_FIXTURES.items()}
    host = template / project_path("Web.Host").parent
    startup = host / "Startup/Startup.cs"
    text = startup.read_text(encoding="utf-8")
    for old, new in (("            //MVC", "            AppViewFixture.Configure(services);\n            //MVC"),
                     ("            app.UseRouting();", "            app.UseRouting();\n            AppViewFixture.Use(app);")):
        require(text.count(old) == 1, f"固定宿主的观测挂载点不唯一：{old}")
        text = text.replace(old, new)
    startup.write_text(text, encoding="utf-8")
    fixture = host / "Startup/AppViewFixture.cs"
    fixture.write_bytes(b"#define APPVIEW_CANDIDATE\n" + paths["AppViewFixture.cs"].read_bytes())
    views = []
    for name in ("Allowed", "Other"):
        path = host / "Views/AppViewAcceptance" / name / "Index.cshtml"
        path.parent.mkdir(parents=True)
        shutil.copyfile(paths[f"{name}.cshtml"], path)
        views.append(path)
    return {str(path.relative_to(host)): sha256(path) for path in (startup, fixture, *views)}


def web_assemblies():
    return {name.removeprefix("Du.") for name in WEB_ONLY}


def check_migrator_output(files):
    forbidden = {name.casefold() + ".dll" for name in web_assemblies()}
    leaked = [path for path in files if Path(path).name.casefold() in forbidden]
    require(not leaked, f"Migrator 输出包含 Web 组件：{leaked}")


class AppViewEntry(FrozenPackages):
    profile = "r5-app-view"
    runtime_patch_preimages = RUNTIME_PATCH_PREIMAGES

    def __init__(self, args, directory, entry, batch, downloads):
        self.args = args
        self.entry_name = entry
        self.batch = batch
        super().__init__(ROOT, directory, args.frozen_root, args.batch_root, public_inputs=downloads)
        self.downloads = downloads
        inputs = self.report["inputs"]
        inputs.pop("planningCommit")
        inputs.pop("planningTree")
        inputs.update(entry=entry, entryProject=f"aspnet-core/{project_path(entry)}",
                      manifestSha256=args.manifest_sha256, downloadsSha256=args.downloads_sha256)
        self.save()

    @property
    def entries(self):
        return (self.entry_name,)

    @property
    def topology(self):
        projects = expected_projects(self.entry_name, TOPOLOGY) | {project_path(self.entry_name).as_posix()}
        return {name: edges for name, edges in TOPOLOGY.items() if project_path(name).as_posix() in projects}

    def preflight(self):
        template, tree = INPUTS[TEMPLATE]
        self.git_tree(self.repo / TEMPLATE, "frozen-template", template, tree)
        inputs = self.report["inputs"]
        inputs.update(templateCommit=template, templateTree=tree,
                      executionCommit=self.git(self.repo, "main-head.log", "rev-parse", "HEAD"),
                      executionTree=self.git(self.repo, "main-tree.log", "rev-parse", "HEAD^{tree}"))
        for name, commit in APP_VIEW_GITLINKS.items():
            require(self.git(self.repo, f"{name}-gitlink.log", "ls-tree", "HEAD", "--", name).split()
                    == ["160000", "commit", commit, name], f"{name} 主仓生产 gitlink 不符")
        require(self.dotnet is not None, "找不到 dotnet")
        self.dotnet = Path(self.dotnet).resolve()

    def packages(self):
        self.original_assets = read_json(self.repo / "eng/r3_template_net9_reference.json")["originalAssets"]
        self.registered = {"packages": {}}
        self.inspection = {}
        inputs = self.report["inputs"]
        inputs["r5Batch"] = artifact(self.batch_root / "manifest.json", self.batch_root)
        for name, archive, row, dependencies in package_rows(self.batch, self.tfm):
            source, row, actual = selected_archive(row, self.batch_root)
            require(actual == dependencies, f"{name} 的实际 nuspec 依赖与冻结登记不符")
            assembly = Path(row["asset"]).stem
            self.frozen[name] = row | {"original": str(source), "dependencies": actual, "assembly": assembly}
            if name in self.downloads:
                self.frozen[name]["publicDownloadSha256"] = self.downloads[name]["downloadSha256"]
            self.registered["packages"][name] = {"version": row["version"],
                                                "archive": {"path": archive["file"], "sha256": archive["sha256"]}}
            self.inspection[name] = {"targets": {self.tfm: {"asset": row["asset"], "assetSha256": row["assetSha256"],
                                                          "assembly": {"name": assembly}}}}
        write_json(self.evidence_file("frozen-packages.json"), self.frozen)

    def materialize(self):
        super().materialize()
        if self.entry_name == "Web.Host":
            records = install_view_fixture(self.root, self.args.fixture_root / "fixture")
            write_json(self.evidence_file("host-fixture.json"), records)

    def restore(self):
        caches = {}
        for key in CACHE_ENV:
            path = Path(self.env[key])
            require(path == path.resolve() and path.is_dir() and not any(path.iterdir()), f"{key} 缓存初态不为空")
            stat = path.stat()
            caches[key] = {"path": str(path), "device": stat.st_dev, "inode": stat.st_ino, "initialEntries": []}
        record = self.evidence_file("cold-caches.json")
        write_json(record, caches)
        self.report["inputs"]["coldCacheObservation"] = artifact(record, self.evidence)
        super().restore()

    def inspect_output(self):
        CandidateRun.inspect_output(self)
        entry = self.entry_name
        graph = read_json(self.evidence / "assets-inventory.json")[entry]
        launch = read_json(self.evidence / "launch-manifest.json")[entry]
        result = verify_build_entry(self.evidence, self.report["inputs"], entry, self.batch_root, self.registered,
                                    self.inspection, graph, launch, downloads=self.downloads, local_ids=self.local_package_ids,
                                    batch_manifest="manifest.json")
        result["dependencies"] = {row["id"]: row["dependencies"] for row in graph["packages"].values()
                                  if row["id"] in result["packages"]}
        if entry == "Migrator":
            check_migrator_output(read_json(self.evidence / "Migrator-output.json")["files"]["files"])
        else:
            result["verifiedMain"] = self.verify_main_archive(graph)
        record = self.evidence_file("build-assets.json")
        write_json(record, result)
        self.report["inputs"]["buildAssets"] = artifact(record, self.evidence)

    def verify_main_archive(self, graph):
        row = self.frozen[PACKAGE]
        restored = graph["packages"][f"{PACKAGE}/{row['version']}"]["archive"]
        cached = checked_file(self.cache, restored["path"], row["publicDownloadSha256"])
        proof = self.evidence_file("cached-main-verification")
        proof.mkdir()
        write_json(proof / "members.json", compare_packages(Path(row["original"]), cached))
        signature = Dotnet(proof).signature(cached, NuGet(30).certificates(proof), proof)
        require(normalized_owners(signature["owners"]) == {OWNER}, "缓存主包的仓库签名所有者不符")
        return {"archive": restored, "signature": signature, "members": artifact(proof / "members.json", self.evidence)}

    def inputs_after(self):
        super().inputs_after()
        qualify(self.args)
        inputs = self.report["inputs"]
        require(artifact(self.config, self.evidence) == inputs["nuget"]["effective"], "NuGet 配置已改变")


class Net9Entry(AppViewEntry, CandidateRun):
    pass


class Net10Entry(AppViewEntry, UpgradeBuildRun):
    pass


def matrix_build(args, work, batch, downloads):
    rows = {}
    for tfm, entry in MATRIX:
        directory = work / f"{tfm}-{entry}"
        directory.mkdir()
        build_type = Net9Entry if tfm == "net9.0" else Net10Entry
        run = build_type(args, directory, entry, batch, downloads)
        result = run.execute_build()
        rows[directory.name] = artifact(run.report_path, work) | {"exitCode": result}
    write_json(work / "matrix.json", {"profile": PROFILE, "batchSha256": APP_VIEW_BATCH_SHA,
                                     "manifestSha256": args.manifest_sha256, "downloadsSha256": args.downloads_sha256,
                                     "entries": rows})
    return int(any(row["exitCode"] for row in rows.values()))


def verified_matrix(args, batch, downloads):
    work = args.build_root
    matrix = read_json(work / "matrix.json")
    require((matrix.get("profile"), matrix.get("batchSha256"), matrix.get("manifestSha256"),
             matrix.get("downloadsSha256")) == (PROFILE, APP_VIEW_BATCH_SHA, args.manifest_sha256,
                                                args.downloads_sha256), "构建矩阵与本批签后输入不符")
    rows = matrix["entries"]
    require(set(rows) == {f"{tfm}-{entry}" for tfm, entry in MATRIX}, "构建矩阵缺少登记入口")
    directories, bindings, entities, paths = {}, {}, set(), set()
    for tfm, entry in MATRIX:
        label = f"{tfm}-{entry}"
        directory = work / label
        report_path = checked_file(work, f"{label}/report.json", rows[label]["sha256"])
        report = read_json(report_path)
        inputs = report["inputs"]
        require(report["profile"] == PROFILE and report["status"] == "build_verified"
                and report["exitCode"] == rows[label]["exitCode"] == 0
                and (inputs["entry"], inputs["targetFramework"]) == (entry, tfm)
                and (inputs["templateCommit"], inputs["templateTree"]) == INPUTS[TEMPLATE]
                and (inputs["manifestSha256"], inputs["downloadsSha256"]) ==
                (args.manifest_sha256, args.downloads_sha256)
                and inputs["packageSourceMode"] == "public"
                and inputs["nuget"]["effectiveSources"] == [NUGET_SOURCE],
                f"{label} 缺少签后公开构建回执")
        origin = inputs["buildAssets"]
        binding = read_json(checked_file(directory, origin["path"], origin["sha256"]))
        expected = set(downloads) if entry == "Web.Host" else set(downloads) - WEB_ONLY
        require((binding["tfm"], binding["entry"], binding["packageSourceMode"]) == (tfm, entry, "public")
                and binding["packages"].keys() == expected, f"{label} 维护包闭包不符")
        config = inputs["nuget"]["effective"]
        checked_file(directory, config["path"], config["sha256"])
        for name, _, asset, _ in package_rows(batch, tfm):
            if name not in expected:
                continue
            package = binding["packages"][name]
            cached = package["restoredArchive"]
            require(package["asset"] == asset["asset"] and package["assetSha256"] == asset["assetSha256"]
                    and cached["sha256"] == downloads[name]["downloadSha256"]
                    and cached["source"] == inputs["nuget"]["effectiveSources"][0],
                    f"{label} {name} 签后来源或目标资产不符")
            checked_file(directory / "packages", cached["path"], cached["sha256"])
        if entry == "Web.Host":
            proof = binding["verifiedMain"]
            require(proof["archive"]["sha256"] == downloads[PACKAGE]["downloadSha256"]
                    and normalized_owners(proof["signature"]["owners"]) == {OWNER}
                    and proof["signature"]["repository"] == inputs["nuget"]["effectiveSources"][0],
                    f"{label} 缺少本轮主包验签证据")
            checked_file(directory / "cached-main-verification", "signature.log", proof["signature"]["logSha256"])
            checked_file(directory, proof["members"]["path"], proof["members"]["sha256"])
        origin = inputs["coldCacheObservation"]
        caches = read_json(checked_file(directory, origin["path"], origin["sha256"]))
        require(caches.keys() == set(CACHE_ENV), f"{label} 缺少空缓存初态登记")
        restore, = report["stages"]["restore"]["commands"]
        build, = report["stages"]["build"]["commands"]
        for record, command in ((restore, "restore"), (build, "build")):
            require(record["exitCode"] == 0
                    and record["argv"][record["argv"].index(command) + 1] == str(project_path(entry)),
                    f"{label} 未执行单入口 {command}")
        restore_args = restore["argv"]
        require("--no-http-cache" in restore_args and restore_args.count("--source") == 1
                and restore_args[restore_args.index("--source") + 1] == NUGET_SOURCE
                and restore_args[restore_args.index("--packages") + 1] == caches["NUGET_PACKAGES"]["path"]
                and "--no-restore" in build["argv"], f"{label} 还原或离线构建参数不符")
        for key, cache in caches.items():
            path = Path(cache["path"])
            entity = cache["device"], cache["inode"]
            stat = path.stat()
            require(cache["initialEntries"] == [] and path.parent == directory and path.resolve() == path and
                    entity == (stat.st_dev, stat.st_ino) and path not in paths and entity not in entities
                    and restore["environmentOverrides"][key] == str(path), f"{label} {key} 缓存路径或实体不符")
            paths.add(path)
            entities.add(entity)
        directories[tfm, entry] = directory
        bindings[tfm, entry] = binding
    return directories, bindings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "install", "upgrade"))
    for name in ("batch-root", "release-manifest", "verified-downloads", "evidence-root"):
        parser.add_argument(f"--{name}", type=lambda p: Path(p).resolve(), required=True)
    for name in ("manifest-sha256", "downloads-sha256"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--build-root", type=lambda p: Path(p).resolve())
    parser.add_argument("--frozen-root", type=lambda p: Path(p).resolve(), default=ROOT / ".git")
    parser.add_argument("--fixture-root", type=lambda p: Path(p).resolve(), default=ROOT / HISTORICAL_RUNNER)
    args = parser.parse_args()
    if (args.action == "build") == bool(args.build_root):
        parser.error("install 和 upgrade 需要 --build-root 指向本批四入口构建，build 单独运行")
    for name in ("DEBUG", "PWDEBUG"):
        os.environ.pop(name, None)
    try:
        batch, downloads = qualify(args)
        work = make_run_directory(args.evidence_root, f"{PROFILE}-{args.action}-")
        for name, source, digest in (("release-input.json", args.release_manifest, args.manifest_sha256),
                                     ("verified-downloads.json", args.verified_downloads, args.downloads_sha256)):
            shutil.copyfile(source, work / name)
            checked_file(work, name, digest)
        print(f"{PROFILE} {args.action}: {work}", flush=True)
        if args.action == "build":
            return matrix_build(args, work, batch, downloads)
        from r5_app_view_runtime import runtime

        return runtime(args, work, batch, downloads)
    except (VerificationError, OSError, KeyError, ValueError, TypeError, BadZipFile, ET.ParseError,
            subprocess.TimeoutExpired) as error:
        print(f"{PROFILE}：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
