#!/usr/bin/env python3
"""从同一修复模板树构建并独立验收 ERROR-01 的两套前端。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from r3_web_host import artifact, write_json
from r5_angular_anonymous_bootstrap import FESM, LABELS, PACKAGES, PAIR_LOCK, TEMPLATE, endpoint, file_rows, manifest_digest
from r5_angular_prepare import ANGULAR_PACKAGES, FONT_URL, NODE_VERSION, YARN_VERSION, command
from r5_angular_user_error_fixture import PUBLIC_LOCK, archive_identity
from r5_angular_user_error_recovery import UserErrorRun
from r5_template_role_update import CHECK_ERRORS
from verify import ROOT, VerificationError, read_json, require, sha256

REPO = ROOT / "module-zero-core-template"
COMPONENT = "src/app/users/create-user/create-user-dialog.component.ts"
TEMPLATE_PATH = f"angular/{COMPONENT}"
PAIR_MANIFEST = "790d231431c8f1f9b52fc3213a1d3dc7251fc75485c4b19bad813442173f719f"
PAIR_OVERRIDES = {"package.json": PAIR_MANIFEST, "yarn.lock": PAIR_LOCK}
BUILD_ARTIFACTS = ("dist", ".angular", "node_modules")
WORKFLOW = "angular19-user-error-fixed-template"


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, check=True).stdout


def template_identity(tree):
    require(re.fullmatch(r"[0-9a-f]{40}", tree) is not None
            and git("cat-file", "-t", tree).strip() == b"tree", "候选应为完整模板 Git 树")
    diff = git("diff", "--name-status", "--no-renames", TEMPLATE, tree).decode().splitlines()
    require(diff == [f"M\t{TEMPLATE_PATH}"], "候选完整模板树包含范围外改动")
    old_entry = git("ls-tree", TEMPLATE, TEMPLATE_PATH).decode().split()
    new_entry = git("ls-tree", tree, TEMPLATE_PATH).decode().split()
    require(old_entry[:2] == new_entry[:2] == ["100644", "blob"], "候选组件文件类型改变")
    original = git("show", f"{TEMPLATE}:{TEMPLATE_PATH}")
    patched = git("show", f"{tree}:{TEMPLATE_PATH}")
    require(original != patched and (REPO / TEMPLATE_PATH).read_bytes() == patched,
            "候选组件原件与验收树不符")
    blobs = {}
    for record in git("ls-tree", "-r", "-z", tree, "angular").split(b"\0"):
        if record:
            meta, path = record.decode().split("\t", 1)
            mode, kind, oid = meta.split()
            require(mode == "100644" and kind == "blob", "候选 Angular 源码含未知文件类型")
            blobs[path.removeprefix("angular/")] = oid
    identity = {"baseCommit": TEMPLATE, "tree": tree, "component": TEMPLATE_PATH, "baseBlob": old_entry[2],
                "candidateBlob": new_entry[2], "baseSha256": hashlib.sha256(original).hexdigest(),
                "candidateSha256": hashlib.sha256(patched).hexdigest(), "sourceFiles": len(blobs)}
    return identity, blobs


def source_inventory(angular, blobs, label, *, built=False):
    result = {}
    for root, directories, names in os.walk(angular):
        base = Path(root)
        require(not any((base / path).is_symlink() for path in (*directories, *names)),
                "候选源码含符号链接")
        if base == angular:
            directories[:] = [name for name in directories if name not in BUILD_ARTIFACTS[:2] or not built]
            if "node_modules" in directories:
                directories.remove("node_modules")
        for name in names:
            path = base / name
            relative = path.relative_to(angular).as_posix()
            require(path.is_file() and relative in blobs, f"候选源码出现未知路径 {relative}")
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if label == "pair" and relative in PAIR_OVERRIDES:
                require(digest == PAIR_OVERRIDES[relative], f"双包冻结构建配置与登记值不符 {relative}")
            else:
                oid = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
                require(oid == blobs[relative], f"候选源码与模板 Git 树不符 {relative}")
            result[relative] = digest
    require(result.keys() == blobs.keys(), "候选 Angular 源码路径与模板 Git 树不符")
    require(result["yarn.lock"] == (PUBLIC_LOCK if label == "public" else PAIR_LOCK), "候选锁摘要不符")
    return result


def stats_outputs(angular, rows):
    stats = read_json(angular / "dist/stats.json")["outputs"]
    chunks = {}
    for label, source in (("component", COMPONENT), ("adapter", FESM)):
        found = {}
        for output, record in stats.items():
            filename = Path(output).name
            size = record.get("inputs", {}).get(source, {}).get("bytesInOutput", 0)
            if filename.endswith(".js") and size > 0:
                require(filename in rows and rows[filename][0] == record["bytes"] and filename not in found,
                        f"{label} 构建统计与脚本实物不符")
                found[filename] = {"sha256": rows[filename][1], "bytesInOutput": size}
        require(found, f"生产构建没有 {label} 的非零代码贡献")
        chunks[label] = found
    return chunks


def side_inputs(root, label):
    return root / label / "source/angular", root / ("inputs" if label == "pair" else "public-archives")


def side_identity(root, label, blobs):
    angular, archives = side_inputs(root, label)
    source = source_inventory(angular, blobs, label, built=True)
    identity = archive_identity(angular, archives, label)
    versions = {name: read_json(angular / "node_modules" / name / "package.json")["version"]
                for name in ANGULAR_PACKAGES}
    require(versions == ANGULAR_PACKAGES, f"{label} Angular 构建依赖版本与冻结组合不符")
    stats = angular / "dist/stats.json"
    rows = file_rows(angular / "dist/browser")
    require(len(rows) == 1193, f"{label} production 文件数不符")
    evidence = {"source": source, "npm": identity, "angularPackages": versions, "buildStats": artifact(stats, root),
                "productionSha256": manifest_digest(rows), "productionFiles": len(rows),
                "chunks": stats_outputs(angular, rows)}
    return angular / "dist/browser", {"files": {path: row[1] for path, row in rows.items()}}, evidence


def candidate_side(path, expected_sha, label):
    require(sha256(path) == expected_sha, "候选准备报告摘要不符")
    report = read_json(path)
    require(report["workflow"] == WORKFLOW and report["status"] == "passed", "候选准备报告未通过")
    expected, blobs = template_identity(report["template"]["tree"])
    require(report["template"] == expected, "候选准备报告中的模板身份不符")
    require(report["sides"][label]["status"] == "passed", f"{label} 候选未完成生产构建")
    original, files, evidence = side_identity(path.parent, label, blobs)
    require(report["sides"][label]["input"] == evidence, f"{label} 实物、源码或构建统计与准备报告不符")
    require([report["sides"][label]["commands"][stage]["exitCode"] for stage in
             ("extract", "node", "yarn", "install", "build")] == [0] * 5, f"{label} 候选缺少完整成功执行回执")
    require(sha256(path.parent / "angular-source.tar") == report["sourceArchive"]["sha256"],
            "候选源码导出归档摘要不符")
    require(read_json(path.parent / f"{label}-production-files.json") == files,
            f"{label} 完整产物清单与实物不符")
    return original, files, evidence


def build_side(args, label, root, blobs, archive):
    work = root / label
    angular, archives = side_inputs(root, label)
    angular.parent.mkdir(parents=True)
    record = {"status": "failed", "commands": {}}
    try:
        source = args.public_archives if label == "public" else args.pair_archives
        archives.mkdir()
        for name, (version, _, _, _) in PACKAGES.items():
            filename = f"{name}-{version}.tgz"
            shutil.copyfile(source / filename, archives / filename)
        for name in ("home", "tmp", "cache"):
            (work / name).mkdir()
        env = {"HOME": str(work / "home"), "TMPDIR": str(work / "tmp"),
               "PATH": f"{args.node.parent}:/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8",
               "YARN_IGNORE_PATH": "1", "npm_config_userconfig": os.devnull,
               "npm_config_globalconfig": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        command(record, root, f"{label}-extract", ["tar", "-xf", archive, "-C", angular.parent], root, env)
        if label == "pair":
            for name in PAIR_OVERRIDES:
                shutil.copyfile(args.pair_baseline / name, angular / name)
        source_files = source_inventory(angular, blobs, label)
        require(FONT_URL in (angular / "src/index.html").read_text(), "模板字体 URL 与冻结输入不符")
        yarn = [args.node, args.yarn, "--no-default-rc"]
        for item, argv, version in (
                ("node", [args.node, "-p", "process.version + ' ' + process.platform + '/' + process.arch"],
                 f"{NODE_VERSION} darwin/arm64"), ("yarn", [*yarn, "--version"], YARN_VERSION)):
            log = command(record, root, f"{label}-{item}", argv, angular, env)
            require(log.read_text().strip() == version, f"{label} {item} 工具版本不符")
        command(record, root, f"{label}-install", [*yarn, "install", "--frozen-lockfile", "--non-interactive",
                                                  "--no-progress", "--cache-folder", work / "cache"], angular, env)
        require(source_inventory(angular, blobs, label) == source_files, f"{label} 安装后候选源码改变")
        archive_identity(angular, archives, label)
        require(all(not (angular / name).exists() for name in ("dist", ".angular")), "需要干净 Angular 构建输出和缓存")
        command(record, root, f"{label}-build",
                [*yarn, "ng", "build", "--configuration", "production", "--stats-json"], angular, env)
        original, files, identity = side_identity(root, label, blobs)
        require(identity["source"] == source_files, f"{label} 构建后候选源码改变")
        write_json(root / f"{label}-production-files.json", files)
        record.update(status="passed", input=identity, browser=str(original))
    except (*CHECK_ERRORS, subprocess.TimeoutExpired) as failure:
        record["reason"] = str(failure)
    finally:
        record["commands"] = {key.removeprefix(f"{label}-"): item for key, item in record["commands"].items()}
        write_json(root / f"{label}-build-report.json", record)
    return record


def prepare(args):
    output = args.output
    output.mkdir(mode=0o700)
    report = {"workflow": WORKFLOW, "status": "failed", "cwd": str(Path.cwd()), "argv": sys.argv, "commands": {}}
    try:
        report["template"], blobs = template_identity(args.tree)
        archive = output / "angular-source.tar"
        command(report, output, "archive", ["git", "archive", "--format=tar", f"--output={archive}", args.tree, "angular"],
                REPO, {"PATH": os.defpath})
        report["sourceArchive"] = artifact(archive, output)
        with ThreadPoolExecutor(max_workers=len(LABELS)) as pool:
            futures = {label: pool.submit(build_side, args, label, output, blobs, archive) for label in LABELS}
            report["sides"] = {label: future.result() for label, future in futures.items()}
        if all(side["status"] == "passed" for side in report["sides"].values()):
            report["status"] = "passed"
    except (*CHECK_ERRORS, subprocess.TimeoutExpired, subprocess.CalledProcessError) as failure:
        report["reason"] = str(failure)
    finally:
        write_json(output / "report.json", report)
    print(f"{report['status']} · {output / 'report.json'}")
    return int(report["status"] != "passed")


class FixedTemplateRun(UserErrorRun):
    def __init__(self, args):
        paths = args.candidate_report.parent
        args.pair_build, args.pair_inputs = side_inputs(paths, "pair")
        args.public_install, args.public_archives = side_inputs(paths, "public")
        super().__init__(args)
        self.report.update(candidateReport=str(args.candidate_report), candidateReportSha256=args.candidate_report_sha256)

    def frontend_input(self, label):
        return candidate_side(self.args.candidate_report, self.args.candidate_report_sha256, label)

    def backend_input(self):
        result = super().backend_input()
        self.report["frontendCandidate"] = read_json(self.args.candidate_report)["template"]
        self.report["profileSources"].append(artifact(Path(__file__), ROOT))
        return result

    def observe_browser(self, browser, frontend, host, original, files, config, label, evidence):
        super().observe_browser(browser, frontend, host, original, files, config, label, evidence)
        chunks = self.report["sides"][label]["input"]["chunks"]["component"]
        expected = {"/" + name: data["sha256"] for name, data in chunks.items()}
        actual = {path: item["sha256"] for item in evidence["scripts"]
                  if (path := endpoint(item["url"])[1]) in expected}
        lazy = evidence["usersLazyScripts"]
        evidence["candidateComponentScripts"] = actual
        if actual != expected or not set(expected) <= set(lazy):
            reason = "Chrome 未在进入 Users 时实收同次构建的修复组件脚本"
            evidence.update(pageStatus="failed", pageFailurePhase="candidateScripts", pageFailure=reason)
            raise VerificationError(reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    build = modes.add_parser("prepare")
    build.add_argument("--tree", required=True)
    for name in ("output", "node", "yarn", "pair-baseline", "pair-archives", "public-archives"):
        build.add_argument(f"--{name}", type=Path, required=True)
    run = modes.add_parser("run")
    for name in ("output", "node", "chrome", "prepared", "candidate-report"):
        run.add_argument(f"--{name}", type=Path, required=True)
    for name in ("report-sha256", "candidate-report-sha256"):
        run.add_argument(f"--{name}", required=True)
    for name in ("host-port", "public-port", "pair-port"):
        run.add_argument(f"--{name}", type=int, required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, name, value.resolve())
    require(not args.output.exists(), "候选证据目录必须尚不存在")
    if args.mode == "prepare":
        return prepare(args)
    ports = (args.host_port, args.public_port, args.pair_port)
    require(len(set(ports)) == 3 and all(1024 <= port <= 65535 for port in ports), "需要三个不同的环回端口")
    for source in (args.prepared, args.candidate_report.parent, args.chrome):
        require(not args.output.is_relative_to(source), "正式输出须位于输入目录之外")
    return FixedTemplateRun(args).execute()


if __name__ == "__main__":
    raise SystemExit(main())
