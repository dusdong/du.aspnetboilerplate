#!/usr/bin/env python3
"""制备并核验 R5 Webhook 正式冻结批次。"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from r2_packages import metadata_groups, nuspec_metadata, write_json
from r3_web_host import inside
from r4_candidate_inspection import ATTRIBUTION, check_readme
from r5_webhook_candidate import MATRIX_PATH, NUGET, digest, package_record
from r5_webhook_release_source import REPOSITORY, VERSION, readme
from verify import VerificationError, read_json, require, sha256

CONTRACT_SHA = "5c4d4079efc572202b85d9b3d1b5e6d12252f3cc0d82e6c7f37731d4f688b714"
PREPARATION_SHA = "97c354ab90e247745eb2edf908878bf72b7627a57663ded64c17a2816870eff8"
SIGNATURE = ".signature.p7s"
CORE_PROPERTIES = "package/services/metadata/core-properties/nuget.psmdcp"
SOURCE = "source-backport"
DERIVED = "dependency-only"
CARRY = "public-carry"
SOURCE_PACKAGE = "publish-same-version-symbol-package"
REUSE_SYMBOLS = "reuse-public-symbols"
MANIFEST = "manifest.json"
PROJECT_URL = REPOSITORY.removesuffix(".git")
EVIDENCE = "evidence"
PUBLIC_CHECKSUMS = "R5-APP-VIEW-PACKAGE-CHECKSUMS.json"
PACKAGE_2_PINS = {
    "symbol-decisions.json": "33f2fe25a4bfda9894ffde29c8fde01f4f675f985973fbc5592c2e16e5e74181",
    "source-and-trial-comparison.json": "43b39c84dcd6e30fc53d8888900ddfe0853a77fa70f90a960c1b25f7ef2310a7",
    "repository-signatures.json": "5f45cbf2d7f8a4b57fea6e43bb603d29a0682058a71eb61d900db74860d210b0",
}

PACKAGE_2_EVIDENCE = {
    "formal-preparation.json": "formal-preparation.json",
    "source-final/source-build.json": "source-build.json",
    "source-final/verification/source-inspection.json": "source-inspection.json",
    "derived/symbol-decisions.json": "symbol-decisions.json",
    "derived/member-comparison.json": "source-and-trial-comparison.json",
    "remote/public-receipts.json": "public-receipts.json",
    f"remote/{PUBLIC_CHECKSUMS}": PUBLIC_CHECKSUMS,
    "remote/repository-signatures.json": "repository-signatures.json",
    "signatures/NuGet.Config": "NuGet.Config",
}


def file_record(root, path):
    return {"file": path.relative_to(root).as_posix(), "length": path.stat().st_size, "sha256": sha256(path)}


def check_sha(path, expected):
    require(sha256(path) == expected, f"{path} 的 SHA-256 与登记值 {expected} 不符")


def copy_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as input_file, target.open("xb") as output_file:
        shutil.copyfileobj(input_file, output_file)


def public_filename(name, version):
    return f"{name.lower()}.{version}.nupkg"


def public_path(root, name, row, old_version):
    folder = "carry" if row["kind"] == CARRY else "public"
    return root / folder / public_filename(name, old_version)


def signing_logs(root, name, version):
    return root / EVIDENCE / "signatures" / public_filename(name, version).removesuffix(".nupkg")


def replace_once(data, old, new, context):
    old = old.encode()
    require(data.count(old) == 1, f"{context} 的字节前像不符")
    return data.replace(old, new.encode())


def derived_members(public, name, old_version, version, groups):
    with ZipFile(public) as archive:
        metadata = nuspec_metadata(archive)
        nuspec = next(member for member in archive.namelist() if member.endswith(".nuspec"))
        previous = metadata_groups(metadata, "dependencies", "id")
        require(previous.keys() == groups.keys(), f"{name} 的派生依赖目标变化")
        members = {member: archive.read(member) for member in archive.namelist() if member != SIGNATURE}
        previous_tag, version_tag = f"<version>{old_version}</version>", f"<version>{version}</version>"
        properties = members[CORE_PROPERTIES]
        members[CORE_PROPERTIES] = replace_once(properties, previous_tag, version_tag, f"{name}/{CORE_PROPERTIES}")
        payload = replace_once(members[nuspec], previous_tag, version_tag, f"{name}/{nuspec}")
        for tfm, dependencies in previous.items():
            require(dependencies.keys() == groups[tfm].keys(), f"{name}/{tfm} 的派生依赖集合变化")
            for dependency, attributes in dependencies.items():
                old, new = attributes["version"], groups[tfm][dependency]
                if old != new:
                    require(re.fullmatch(r"\[\d+\.\d+\.\d+\]", old) and new == f"[{version}]"
                            and dependency.startswith("Du."), f"{name}/{tfm}/{dependency} 非核准精确依赖")
                    prefix = f'<dependency id="{dependency}" version="'
                    payload = replace_once(payload, f'{prefix}{old}"', f'{prefix}{new}"', f"{name}/{tfm}")
        members[nuspec] = payload
        readme_path = metadata.findtext("readme")
        instructions = members[readme_path]
        for command in (f"dotnet add package {name} --version", f"Install-Package {name} -Version"):
            instructions = replace_once(instructions, f"{command} {old_version}", f"{command} {version}",
                                        f"{name}/{readme_path}/{command}")
        members[readme_path] = instructions
        return members, {nuspec: "nuspec", CORE_PROPERTIES: "core-properties-version", readme_path: "install-version"}


def inspect_archive(root, path, name, version, groups):
    record = package_record(path, name, version, groups) | file_record(root, path) | {"id": name}
    with ZipFile(path) as archive:
        metadata = nuspec_metadata(archive)
        attributes = metadata_groups(metadata, "dependencies", "id")
        require(all(node.tag == "group" for node in metadata.findall("dependencies/*")),
                f"{path} 含未分组依赖")
        require({tfm: {key: row["version"] for key, row in edges.items()} for tfm, edges in attributes.items()}
                == groups, f"{path} 依赖目标或包 ID 重复")
        require(len(archive.namelist()) == len({p.casefold() for p in archive.namelist()}),
                f"{path} 含大小写重名成员")
        record["dependencyAttributes"] = attributes
        record["projectUrl"] = metadata.findtext("projectUrl")
    record["targetAssets"] = {
        tfm: {path: value for path, value in record["members"].items() if path.startswith(f"lib/{tfm}/")}
        for tfm in groups
    }
    return record


def inspect_public(root, name, row, contract, baseline, published):
    version = contract["publicBaseline"]["version"]
    path = public_path(root, name, row, version)
    expected = baseline["publicBaseline"]
    observed = inspect_archive(root, path, name, version, baseline["publicNuspecDependencyGroups"])
    require(observed["sha256"] == contract["publicBaseline"]["sha256"] == expected["sha256"]
            == published["downloadSha256"], f"{name} 公开签后归档摘要不符")
    require(observed["members"][SIGNATURE] == expected["signatureMemberSha256"] == published["signatureMemberSha256"]
            and observed["members"][observed["nuspec"]] == expected["nuspecSha256"]
            and all(observed["members"].get(asset) == value for asset, value in expected["assetSha256"].items())
            and observed["repository"]["commit"] == expected["sourceCommit"]
            and observed["repository"]["url"] == expected["sourceRepository"]
            and observed["version"] == published["version"], f"{name} 公开签后身份不符")
    url = f"https://api.nuget.org/v3-flatcontainer/{name.lower()}/{version}/{path.name}"
    return observed | {
        "role": "reuse-signed-main" if row["kind"] == CARRY else "public-baseline-main",
        "sourceUrl": url, "baselineUrl": expected["publicUrl"], "checksumAttachmentEntry": published,
    }


def inspect_signature(root, name, public, certificates, expected=None):
    stem = signing_logs(root, name, public["version"])
    log = stem.parent / f"{stem.name}.log"
    status = stem.parent / f"{stem.name}.exit"
    report = log.read_text(encoding="utf-8")
    identity = f"{name}.{public['version']}"
    fingerprints = re.findall(r"^  SHA256 hash: ([A-Fa-f0-9]{64})\s*$", report, flags=re.M)
    require(status.read_text().strip() == "0" and f"Successfully verified package '{identity}'." in report
            and f"Service index: {NUGET}" in report and "Signature type: Repository" in report
            and not re.search(r"^\s*(warning|error):", report, re.M | re.I) and len(fingerprints) >= 2
            and fingerprints[0].lower() in certificates, f"{name} 缺少成功且无警告的仓库验签")
    receipt = {}
    if expected is not None:
        require(sha256(log) == expected["logSha256"] and fingerprints[0].lower() == expected["certificateSha256"],
                f"{name} 包二验签回执不符")
    else:
        receipt_path = stem.parent / f"{stem.name}.json"
        receipt = read_json(receipt_path)
        require(receipt["id"] == name and receipt["version"] == public["version"]
                and receipt["archiveSha256"] == public["sha256"] and receipt["archiveLength"] == public["length"]
                and receipt["configSha256"] == sha256(root / EVIDENCE / "NuGet.Config")
                and receipt["logSha256"] == sha256(log) and receipt["exitCode"] == 0,
                f"{name} 验签回执未绑定至冻结沿用归档")
        receipt = {"verificationReceipt": file_record(root, receipt_path)}
    return {
        "exitCode": 0, "repository": NUGET, "certificateSha256": fingerprints[0].lower(),
        "timestampCertificateSha256": fingerprints[1].lower(),
        "owners": re.search(r"^Owners: (.+)$", report, re.M)[1].split(", "),
        "timestamp": re.search(r"^Timestamp: (.+)$", report, re.M)[1],
        "log": file_record(root, log), "exit": file_record(root, status),
    } | receipt


def inspect_source(root, name, row, main, prep, inspection):
    archives = row["archives"]
    symbol = inspect_archive(root, root / "symbols" / Path(archives["symbols"]["path"]).name,
                             name, row["version"], row["dependencyGroups"])
    for kind, record in (("main", main), ("symbols", symbol)):
        expected = archives[kind]
        require(all(record[key] == expected[key] for key in ("length", "sha256"))
                and inspection["archives"][kind]["sha256"] == expected["sha256"]
                and record["repository"]["commit"] == prep["framework"]["commit"]
                and record["repository"]["url"] == prep["framework"]["repository"]
                and SIGNATURE not in record["members"], f"{name}/{kind} 与包二受验归档或生产来源不符")
    targets = {}
    for tfm, result in inspection["targets"].items():
        pdb_name = result["binding"]["name"]
        dll = f"lib/{tfm}/{Path(pdb_name).stem}.dll"
        pdb = f"lib/{tfm}/{pdb_name}"
        require(main["members"].get(dll) == result["dllSha256"]
                and symbol["members"].get(pdb) == result["pdbSha256"],
                f"{name}/{tfm} DLL 与符号未匹配包二证据")
        targets[tfm] = {
            "dll": dll, "dllSha256": result["dllSha256"], "pdb": pdb, "pdbSha256": result["pdbSha256"],
            "debug": result["binding"], "identity": result["identity"], "sourceDocumentCount": len(result["sources"]),
        }
    require(targets.keys() == main["dependencies"].keys(), f"{name} 源码符号 TFM 不完整")
    return {"disposition": SOURCE_PACKAGE, "upload": symbol | {"role": "upload-symbols"}, "targets": targets,
            "evidence": f"{EVIDENCE}/source-inspection.json"}


def inspect_derived(root, name, row, main, public, decision):
    expected_members, changes = derived_members(root / public["file"], name, public["version"],
                                               row["version"], row["dependencyGroups"])
    hashes = {path: digest(value) for path, value in expected_members.items()}
    require(main["members"] == hashes, f"{name} 派生归档有未经登记的成员差异")
    require(public["sha256"] == row["reference"]["sha256"]
            and public["repository"]["commit"] == decision["production"]["commit"] == row["producer"]["commit"]
            and public["members"]["LICENSE.md"] == decision["licenseSha256"]
            and decision["status"] == row["symbolDecision"] == REUSE_SYMBOLS, f"{name} 派生来源或许可不符")
    targets = {}
    for tfm, result in decision["targets"].items():
        symbol_file = inside(root, root / EVIDENCE / result["pdb"])
        check_sha(symbol_file, result["pdbSha256"])
        request = result["dereferencedFrom"]
        require(main["members"].get(result["asset"]) == public["members"].get(result["asset"]) == result["dllSha256"]
                and request["sha256"] == result["pdbSha256"] and request["httpStatus"] == 200
                and request["url"].startswith("https://symbols.nuget.org/"), f"{name}/{tfm} 公开符号证据不符")
        targets[tfm] = {
            "dll": result["asset"], "dllSha256": result["dllSha256"], "pdb": file_record(root, symbol_file),
            "debug": result["debug"], "url": request["url"], "headers": request["headers"],
            "observedUtc": request["observedUtc"], "sourceDocumentCount": len(result["sources"]),
        }
    require(targets.keys() == main["dependencies"].keys(), f"{name} 派生符号 TFM 不完整")
    packaging = [{"path": member, "change": reason, "beforeSha256": public["members"][member],
                  "afterSha256": hashes[member]} for member, reason in changes.items()]
    packaging.append({"path": SIGNATURE, "change": "removed-invalidated-repository-signature",
                      "beforeSha256": public["members"][SIGNATURE]})
    symbols = {"disposition": REUSE_SYMBOLS, "targets": targets, "sourceTree": decision["production"]["tree"],
               "evidence": f"{EVIDENCE}/symbol-decisions.json"}
    return symbols, packaging


def check_install(root, path, name, version, kind):
    with ZipFile(root / path) as archive:
        metadata = nuspec_metadata(archive)
        require(metadata.findtext("projectUrl") == PROJECT_URL, f"{name} 维护主页不符")
        if kind == SOURCE:
            require(metadata.findtext("readme") == "README.md" and archive.read("README.md") == readme(name).encode(),
                    f"{name} 源码包安装说明不符")
        else:
            check_readme(archive, metadata, name, version, PROJECT_URL, ATTRIBUTION["framework"])


def read_plan(root):
    contract_path, prep_path = root / "contract.json", root / "formal-preparation.json"
    check_sha(contract_path, CONTRACT_SHA)
    check_sha(prep_path, PREPARATION_SHA)
    contract, prep = read_json(contract_path), read_json(prep_path)
    require(prep["contract"]["sha256"] == CONTRACT_SHA and contract["candidateVersion"] == VERSION
            and prep["packages"].keys() == contract["packages"].keys(), "包一契约与包二制备方案不一致")
    return contract, prep


def verify_carry(release_root, output):
    first, second = release_root / "package-1", release_root / "package-2"
    check_sha(first / "contract.json", CONTRACT_SHA)
    check_sha(second / "formal-preparation.json", PREPARATION_SHA)
    plan = read_json(second / "formal-preparation.json")
    config = second / "signatures/NuGet.Config"
    env = os.environ | {"DOTNET_CLI_UI_LANGUAGE": "en-US", "LC_ALL": "C"}
    output.mkdir()
    failed = []
    for name, row in plan["packages"].items():
        if row["kind"] != CARRY:
            continue
        version = row["version"]
        package = first / "inputs/signed-public" / public_filename(name, version)
        check_sha(package, row["reference"]["sha256"])
        log = output / f"{package.stem}.log"
        with log.open("xb") as stream:
            response = subprocess.run(["dotnet", "nuget", "verify", str(package), "--verbosity", "detailed",
                                       "--configfile", str(config)], stdout=stream, stderr=subprocess.STDOUT, env=env)
        check_sha(package, row["reference"]["sha256"])
        (output / f"{package.stem}.exit").write_text(f"{response.returncode}\n", encoding="utf-8")
        write_json(output / f"{package.stem}.json", {
            "id": name, "version": version, "archiveLength": package.stat().st_size, "archiveSha256": sha256(package),
            "configSha256": sha256(config), "logSha256": sha256(log), "exitCode": response.returncode,
            "observedUtc": datetime.now(timezone.utc).isoformat(),
        })
        print(f"{name} {version} 验签退出 {response.returncode}", flush=True)
        if response.returncode:
            failed.append(name)
    require(not failed, f"公开沿用包验签失败：{', '.join(failed)}")


def inspect_batch(root):
    evidence = root / EVIDENCE
    contract, prep = read_plan(evidence)
    for file, key in (("source-build.json", "reportSha256"), ("source-inspection.json", "inspectionSha256")):
        check_sha(evidence / file, prep["sourceBuild"][key])
    for path, expected in PACKAGE_2_PINS.items():
        check_sha(evidence / path, expected)
    baseline = contract["publicBaseline"]
    check_sha(evidence / PUBLIC_CHECKSUMS, baseline["publicChecksumAttachment"]["sha256"])
    published = read_json(evidence / PUBLIC_CHECKSUMS)
    require((published["tag"], published["commit"], published["tagObject"], published["nugetSource"])
            == (baseline["tag"], baseline["tagCommit"], baseline["tagObject"], baseline["packageSource"]),
            "公开基线身份不符")
    public_rows = published["packages"] | published["carriedPackages"]
    matrix = read_json(MATRIX_PATH)["packages"]
    inspection = read_json(evidence / "source-inspection.json")
    decisions = read_json(evidence / "symbol-decisions.json")
    certificates = {row["fingerprints"]["2.16.840.1.101.3.4.2.1"]
                    for row in read_json(evidence / "repository-signatures.json")["signingCertificates"]}
    packages = {}
    for name, row in prep["packages"].items():
        agreed = contract["packages"][name]
        require(row["dependencyGroups"] == agreed["dependencyGroups"] and row["version"] == agreed["candidateVersion"]
                and row["kind"] == agreed["kind"], f"{name} 两份前置契约不符")
        kind, version = row["kind"], row["version"]
        public = inspect_public(root, name, row, agreed, matrix[name], public_rows[name])
        symbols, metadata_changes = {"disposition": "existing-public-baseline"}, []
        main = public
        if kind == CARRY:
            require(public["dependencies"] == agreed["dependencyGroups"]
                    and public["frameworkReferences"] == agreed["frameworkReferences"], f"{name} 沿用依赖不符")
            public["signature"] = inspect_signature(root, name, public, certificates)
        else:
            main = inspect_archive(root, root / "candidates" / f"{name}.{version}.nupkg", name, version,
                                   row["dependencyGroups"]) | {"role": "upload-main"}
            require(main["frameworkReferences"] == agreed["frameworkReferences"], f"{name} 框架引用不符")
            check_install(root, main["file"], name, version, kind)
            if kind == SOURCE:
                symbols = inspect_source(root, name, row, main, prep, inspection["packages"][name])
            else:
                decision = decisions[name]
                public["signature"] = inspect_signature(root, name, public, certificates, decision["signature"])
                symbols, metadata_changes = inspect_derived(root, name, row, main, public, decision)
        packages[name] = {
            "kind": kind, "main": main, "symbols": symbols, "publicBaseline": public,
            "packagingChanges": metadata_changes,
        }
        if kind != CARRY:
            packages[name]["versionObservation"] = agreed["versionAvailability"]
    require(Counter(row["kind"] for row in packages.values()) == {SOURCE: 2, DERIVED: 6, CARRY: 5},
            "正式批次角色和计数不符")
    order = contract["mainPackageTopologicalOrder"]
    require(set(order) == {name for name, row in packages.items() if row["kind"] != CARRY} and len(order) == 8,
            "主包上传队列成员不符")
    for name, row in packages.items():
        internal = {}
        for tfm, edges in row["main"]["dependencies"].items():
            internal[tfm] = {}
            for dep, declared in edges.items():
                if dep not in packages:
                    continue
                selected = packages[dep]["main"]["version"]
                require(declared == f"[{selected}]" or re.fullmatch(r"\d+\.\d+\.\d+", declared)
                        and tuple(map(int, selected.split("."))) >= tuple(map(int, declared.split("."))),
                        f"{name}/{tfm}/{dep} {declared} 不接受 {selected}")
                require(name not in order or dep not in order or order.index(dep) < order.index(name),
                        f"上传顺序未遵循 {name} 对 {dep} 的直接依赖")
                internal[tfm][dep] = {"declared": declared, "batchVersion": selected,
                                      "role": packages[dep]["main"]["role"]}
        declared = {tfm: {dep: edge["declared"] for dep, edge in edges.items()} for tfm, edges in internal.items()}
        require(declared == contract["packages"][name]["internalDependencyGroups"]
                == prep["packages"][name]["internalDependencyGroups"], f"{name} 实际内部依赖不符")
        row["internalDependencies"] = internal
    queue = {
        "main": [packages[name]["main"]["file"] for name in order],
        "symbols": [packages[name]["symbols"]["upload"]["file"] for name in order if packages[name]["kind"] == SOURCE],
    }
    inventory = {path.relative_to(root).as_posix(): file_record(root, path)
                 for path in sorted(root.rglob("*")) if path.is_file() and path != root / MANIFEST}
    require(not any(path.is_symlink() for path in root.rglob("*")), "冻结包包含符号链接")
    return {
        "schemaVersion": 1, "kind": "r5-webhook-stable-frozen", "version": VERSION,
        "entry": "eng/r5_webhook_release_batch.py", "coordinatorCommit": prep["coordinatorCommit"],
        "framework": prep["framework"], "publicBaseline": baseline, "packages": packages,
        "mainPackageTopologicalOrder": order, "upload": queue, "files": inventory,
    }


def freeze(release_root, signatures, output, checksum):
    first, second = release_root / "package-1", release_root / "package-2"
    contract_path, prep_path = first / "contract.json", second / "formal-preparation.json"
    check_sha(contract_path, CONTRACT_SHA)
    check_sha(prep_path, PREPARATION_SHA)
    contract, prep = read_json(contract_path), read_json(prep_path)
    require(not checksum.is_relative_to(output) and not checksum.exists(), "独立摘要必须位于新冻结目录之外")
    output.mkdir()
    evidence = output / EVIDENCE
    copy_file(contract_path, evidence / "contract.json")
    for source, target in PACKAGE_2_EVIDENCE.items():
        copy_file(second / source, evidence / target)
    decisions = read_json(evidence / "symbol-decisions.json")
    for name, row in prep["packages"].items():
        kind, version = row["kind"], row["version"]
        old = contract["packages"][name]["publicBaseline"]["version"]
        public = public_path(output, name, row, old)
        source = second / row["reference"]["path"] if kind == DERIVED else first / "inputs/signed-public" / public.name
        copy_file(source, public)
        if kind in (DERIVED, CARRY):
            logs = second / "signatures/mac-online" if kind == DERIVED else signatures
            stem = signing_logs(output, name, old)
            for suffix in (".log", ".exit", ".json") if kind == CARRY else (".log", ".exit"):
                copy_file(logs / f"{stem.name}{suffix}", stem.parent / f"{stem.name}{suffix}")
        if kind == SOURCE:
            for role, folder in (("main", "candidates"), ("symbols", "symbols")):
                archive = second / row["archives"][role]["path"]
                copy_file(archive, output / folder / archive.name)
        if kind == DERIVED:
            members, _ = derived_members(public, name, old, version, row["dependencyGroups"])
            output_file = output / "candidates" / f"{name}.{version}.nupkg"
            output_file.parent.mkdir(exist_ok=True)
            with ZipFile(output_file, "x", compression=ZIP_DEFLATED) as archive:
                for member, data in members.items():
                    archive.writestr(member, data)
            for target in decisions[name]["targets"].values():
                name_in_evidence = target["pdb"]
                copy_file(second / name_in_evidence, evidence / name_in_evidence)
    output_manifest = output / MANIFEST
    write_json(output_manifest, inspect_batch(output))
    value = sha256(output_manifest)
    with checksum.open("x", encoding="utf-8") as stream:
        stream.write(f"{value}  {MANIFEST}\n")
    return value


def verify_batch(root, expected_digest):
    require(re.fullmatch(r"[a-f0-9]{64}", expected_digest) is not None, "须提供独立的清单 SHA-256")
    manifest = root / MANIFEST
    check_sha(manifest, expected_digest)
    expected = read_json(manifest)
    for relative, row in expected["files"].items():
        artifact = inside(root, relative)
        require(file_record(root, artifact) == row, f"{relative} 长度、位置或 SHA-256 不符")
    actual = inspect_batch(root)
    require(actual == expected, "冻结成员、归档身份、依赖、上传队列或证据索引不符")
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("freeze", help="根据已验收的包一、包二输入和五份验签回执创建新批次")
    for option in ("release-root", "carry-signatures", "output", "checksum"):
        prepare.add_argument(f"--{option}", required=True, type=Path)
    carry = commands.add_parser("verify-carry", help="逐件验签五份沿用签后公开包并绑定归档 SHA-256")
    carry.add_argument("--release-root", required=True, type=Path)
    carry.add_argument("--output", required=True, type=Path)
    verify = commands.add_parser("verify", help="从独立摘要核验移交副本")
    verify.add_argument("batch", type=Path)
    verify.add_argument("--expected-manifest-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "freeze":
            value = freeze(args.release_root.resolve(), args.carry_signatures.resolve(), args.output.resolve(),
                           args.checksum.resolve())
            print(f"已登记冻结清单 SHA-256 {value}")
        elif args.command == "verify-carry":
            verify_carry(args.release_root.resolve(), args.output.resolve())
        else:
            batch = verify_batch(args.batch.resolve(), args.expected_manifest_sha256)
            print(f"已核验 {len(batch['upload']['main'])} 个待发主包、{len(batch['upload']['symbols'])} 个符号归档、"
                  f"{sum(row['kind'] == CARRY for row in batch['packages'].values())} 个沿用主包")
    except (VerificationError, OSError, ValueError, KeyError, ParseError, BadZipFile) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
