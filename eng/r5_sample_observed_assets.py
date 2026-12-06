"""从实际还原图、包和 Release 文件重算观察版 Host 的程序集对账。"""
import argparse
import base64
import hashlib
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile

from r5_sample_observed_host import HOST, check_identity, digest, read, require, write

SOURCE = "https://api.nuget.org/v3/index.json"
TFM = "net10.0"
HOST_DIR = Path("observed-Web.Host/aspnet-core/src") / HOST
ASSET_TYPES = ("compile", "runtime", "native", "runtimeTargets", "build", "buildTransitive")


def inventory(build, evidence):
    identity = check_identity(evidence, evidence / "assemblies.json")
    release = build / HOST_DIR / "bin/Release" / TFM
    assets = build / HOST_DIR / "obj/project.assets.json"
    graph = read(assets)
    require(list(graph["project"]["restore"]["sources"]) == [SOURCE], "观察版包源不符")
    require(digest(release / (HOST + ".dll")) == identity["releaseInputSha256"], "Release 入口摘要不符")
    files = {p.relative_to(release).as_posix(): digest(p) for p in sorted(release.rglob("*.dll"))}
    libraries = read(release / (HOST + ".deps.json"))["libraries"]
    loaded = read(evidence / "assemblies.json")["assemblies"]
    from_release = {}
    runtime_base = Path(identity["expectedEntryPath"]).parent
    collector_path = identity["collector"]["path"]
    for row in loaded:
        raw_path = row.pop("path")
        path = Path(raw_path)
        if raw_path == collector_path:
            normalized = "$HOOK/" + path.name
        elif raw_path and path.is_relative_to(runtime_base):
            name = path.relative_to(runtime_base).as_posix()
            require(row["sha256"] == files.get(name), f"实载 Release 文件缺失或摘要不符 {name}")
            from_release[name] = row["sha256"]
            normalized = "$RELEASE/" + name
        elif raw_path and path.parents[2].name == "shared":
            require(path.parents[1].name in identity["sharedFrameworks"]
                    and identity["sharedFrameworks"][path.parents[1].name]["version"] == path.parent.name,
                    f"实载共享框架版本不符 {path.name}")
            normalized = "$DOTNET/" + "/".join(path.parts[-4:])
        else:
            require(not raw_path and not row.get("sha256"), f"无法关联实载程序集 {row['name']}")
            normalized = ""
        row["path"] = normalized

    packages = {}
    copy_owners = {}
    for key, selection in sorted(graph["targets"][TFM].items()):
        if selection["type"] != "package":
            continue
        lib = graph["libraries"][key]
        base, = [Path(folder) / lib["path"] for folder in graph["packageFolders"]
                 if (Path(folder) / lib["path"] / ".nupkg.metadata").is_file()]
        metadata = read(base / ".nupkg.metadata")
        require(metadata["source"] == SOURCE and metadata["contentHash"] == lib["sha512"], f"包源或内容散列不符 {key}")
        if key in libraries:
            require(libraries[key]["sha512"] == "sha512-" + lib["sha512"], f"Release 包散列不符 {key}")
        package, version = key.lower().split("/")
        archive = base / f"{package}.{version}.nupkg"
        with archive.open("rb") as stream:
            archive_hash = base64.b64encode(hashlib.file_digest(stream, "sha512").digest()).decode()
        reference = archive.with_suffix(".nupkg.sha512").read_text(encoding="utf-8-sig").strip()
        require(archive_hash == reference, f"缓存归档原始散列不符 {key}")
        members = []
        with ZipFile(archive) as zip_file:
            for role in ASSET_TYPES:
                for member in selection.get(role, {}):
                    if not member.lower().endswith(".dll"):
                        continue
                    member_sha = hashlib.sha256(zip_file.read(member)).hexdigest()
                    require(digest(base / member) == member_sha, f"归档 DLL 与缓存不符 {key} {member}")
                    row = {"role": role, "member": member, "sha256": member_sha}
                    copy = None
                    if role == "runtimeTargets":
                        copy = member
                    if role in ("runtime", "native"):
                        copy = Path(member).name
                    if copy in files:
                        require(files[copy] == member_sha, f"归档 DLL 与 Release 文件不符 {key} {member}")
                        row["release"] = copy
                        copy_owners.setdefault(copy, set()).add(key)
                    members.append(row)
        packages[key] = {"contentSha512": lib["sha512"], "archiveSha256": digest(archive), "members": members,
                         "dependencies": selection.get("dependencies", {})}

    for key, package in packages.items():
        copies = [m["release"] for m in package["members"] if "release" in m]
        package["state"] = ("loaded" if any(p in from_release for p in copies)
                            else "copied" if copies else "restored")
    release_rows = [{"path": p, "sha256": sha, "packages": sorted(copy_owners.get(p, ())), "loaded": p in from_release}
                    for p, sha in files.items()]
    return {"assetsSha256": digest(assets), "releaseEntrySha256": identity["releaseInputSha256"],
            "releaseEntryMvid": identity["releaseEntry"]["moduleVersionId"], "packages": packages,
            "releaseDlls": release_rows, "assemblies": loaded}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        write(args.report, inventory(args.build.resolve(), args.evidence.resolve()))
    except (BadZipFile, KeyError, OSError, ValueError) as exc:
        sys.exit(str(exc))
