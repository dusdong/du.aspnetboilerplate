"""只核实既有独立修订的主包。匿名验收与本地封存、关联分别核准。"""

from pathlib import Path

import existing_106 as existing
import existing_106_public as public
from existing_106_proof import (Originals, cli_events, digest, exact, json_bytes, now, read, ref, regular,
                                same, text, utc, write)
import otel_probe as probe
from publish_106_stable import INDEX_SHA, MANIFEST_SHA, encoded, load
import release_readiness as readiness
from signalr_delivery import window
from verify import require

# 原进程只保留这三份原件。没有独立 stderr，不虚构空文件或推断请求终态。
CLI = {
    "push.log": "3ab8df4bc098bc52c2a27eda4b65650f0e4916568aef72cef4e447a43373b6db",
    "push.exit": "9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa",
    "push.meta": "4022ff692107b61ed30b6b7339441aa6ce795fc97624ba9c00f4a67a875bb216",
}


def target(release):
    item = list(release.items.values())[12]
    size, sha = existing.REVISION[13]
    subject = dict(sequence=13, packageId=probe.OTEL, version="0.2.0", kind="nupkg",
                   fileName=probe.MAIN + ".nupkg", bytes=size, sha256=sha, manifestSha256=readiness.REVISION_SHA)
    require(item["fileName"] == subject["fileName"] and item["sha256"] != sha, "原件身份不符")
    return dict(subject=subject, prerequisites=item["dependencies"], localPair=probe.MAIN,
                batchId=existing.BATCH, ledgerId=existing.LEDGER, entryKey=existing.KEYS[13],
                inventorySha256=INDEX_SHA, parentManifestSha256=MANIFEST_SHA, lockSha256=readiness.LOCK_SHA,
                versionsSha256=readiness.stable.VERSIONS_SHA, productionCommit=release.packages[probe.OTEL]["baseCommit"])


def cli(store, subject, files):
    exact(files, "push.log push.exit push.meta")
    raw = {}
    for name, expected in CLI.items():
        item = files[name]
        require(item["reference"] == "cli/" + name and item["sha256"] == expected, "不是已核主包 CLI 原件")
        raw[name] = store.get(item)
    meta = json_bytes(raw["push.meta"])
    exact(meta, "timestamp keyPresent package sha256 symbols retry")
    require(utc(meta["timestamp"]) < now() and Path(meta["package"]).name == subject["fileName"]
            and meta["sha256"] == subject["sha256"] and meta["symbols"] is False and meta["retry"] is False
            and raw["push.exit"].strip() == b"0"
            and cli_events(subject, raw["push.log"].decode(), 0) == ([201], "success"), "主包 CLI 请求或提交物不符")
    return dict(httpStatus=201, exitCode=0, symbols=False, stderr="notSeparatelyRecorded", originals=CLI)


def import_cli(folder, root, subject):
    existing.directory(folder)
    require({p.name for p in folder.glob("push*")} == CLI.keys(), "主包 CLI 原件缺失或混入其他尝试")
    files = {}
    (root / "cli").mkdir()
    for name, expected in CLI.items():
        raw = read(folder / name, expected)
        write(root / "cli" / name, raw)
        files[name] = ref("cli/" + name, raw)
    cli(Originals(root), subject, files)
    return files


def materials(root, args=None):
    """按两份固定清单保存并复读原件。只在首次接收时由 audit_materials 另核本地 Git 对象。"""
    if args:
        existing.check_materials(args)
        root.mkdir()
        write(root / "versions.json", read(args.versions, readiness.stable.VERSIONS_SHA))
    read(root / "versions.json", readiness.stable.VERSIONS_SHA)
    packages = {}
    for key, sha in (("bundle", MANIFEST_SHA), ("revision", readiness.REVISION_SHA)):
        folder = root / key
        if args:
            folder.mkdir()
            source = getattr(args, key)
            write(folder / "manifest.json", read(source / "manifest.json", sha))
        data = json_bytes(read(folder / "manifest.json", sha))
        packages[key] = data["packages"]
        if args:
            for row in packages[key].values():
                for kind in ("nupkg", "snupkg"):
                    archive = row[kind]
                    if archive:
                        path = folder / archive["path"]
                        path.parent.mkdir(exist_ok=True)
                        write(path, read(source / archive["path"], archive["sha256"]))
        readiness.check_archives(folder, key, packages[key])
    readiness.check_revision(packages["bundle"], packages["revision"])
    require(data["inputs"]["revision"]["lockSha256"] == readiness.LOCK_SHA, "独立修订依赖锁不符")


def verify_inputs(store, subject, inputs, verified):
    exact(inputs, "cli probe")
    return dict(localCli=cli(store, subject, inputs["cli"]), officialAttribution="unknown",
                officialProcessing="unknown", originalSha256=subject["sha256"],
                publicMainSha256=verified[probe.MAIN]["downloadSha256"],
                consumption=probe.verify(store, inputs["probe"], verified))


def replay(release, root):
    existing.directory(root)
    binding = target(release)
    document = load(regular(root / "delivery.json"))
    exact(document, "binding inputs observation")
    same(document["binding"], binding, "独立修订验收身份不符")
    materials(root / "materials")
    folder = root / "public"
    store = Originals(folder)
    require(document["observation"]["reference"] == "observation.json", "匿名观察索引错位")
    data = json_bytes(store.get(document["observation"]))
    exact(data, "binding startedAt finishedAt draft files")
    same(data["binding"], binding, "公开观察目标不符")
    require(data["draft"] is None and utc(data["startedAt"]) <= utc(data["finishedAt"]) <= now(),
            "匿名观察窗口或草稿不符")
    for item in data["files"]:
        store.get(item)
    verified = public.verify_downloads(folder, binding, data)
    inputs = document["inputs"]
    report = verify_inputs(Originals(root), binding["subject"], inputs, verified)
    return inputs, report | dict(binding=binding, verified=verified, actionsAllowed=False, publicSymbols="unchecked")


def add_command(commands):
    cmd = commands.add_parser("verify-otel-main", allow_abbrev=False, help="只验独立修订主包及实际作业，不登记或发送")
    mode = cmd.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="匿名验收的新目录")
    mode.add_argument("--replay", type=Path, help="离线复验目录")
    for option in ("bundle", "revision", "versions", "cli"):
        cmd.add_argument("--" + option, type=Path)


def execute(release, args):
    values = (args.bundle, args.revision, args.versions, args.cli)
    if args.replay:
        require(not any(values), "离线复验只接受 --replay")
        root = args.replay.absolute()
    else:
        require(all(values), "须给出原定稿、独立修订、版本表和主包 CLI 目录")
        root = args.output.absolute()
        existing.directory(root.parent)
        require(not any(root.is_relative_to(p.resolve()) for p in values), "验收输出须独立于输入")
        root.mkdir(mode=0o700)
        binding = target(release)
        cli_files = import_cli(args.cli, root, binding["subject"])
        materials(root / "materials", args)
        args.sequence = 13
        raw = public.capture(None, args, binding, root / "public")
        inputs = dict(cli=cli_files, probe=probe.run(root / "probe"))
        write(root / "delivery.json", encoded(dict(binding=binding, inputs=inputs,
                                                    observation=ref("observation.json", raw))))
    print(encoded(replay(release, root)[1]).decode(), end="")
    return 0


def initialization(book, raw, ledger_sha):
    data = json_bytes(raw)
    expected = dict(action="seal", batchId=existing.BATCH, ledgerId=existing.LEDGER, entryKey=existing.KEYS[13],
                    originalRoot=str(book.work), operator=book.release.identity["publisher"], ledgerSha256=ledger_sha,
                    parentManifestSha256=MANIFEST_SHA, revisionManifestSha256=readiness.REVISION_SHA,
                    toolsCommit=readiness.REVISION_TOOLS, publicMainSha256=probe.PACKAGES[probe.OTEL][1],
                    neverCreated=True, noIntent=True, authorizeCreation=True, reviewed=text(data["reviewed"]))
    same(data, expected, "首次建账须另核原位置、无意向、未曾建账的依据及授权")


def check_delivery(book, binding, args):
    if args.initialization:
        initialization(book, regular(args.initialization).read_bytes(), book.ledger_sha)
    inputs, report = replay(book.release, args.delivery)
    same(report["binding"]["subject"], binding["subject"], "匿名验收修订件错绑")
    return inputs, report["publicMainSha256"]


def proof_for(book, binding, args, raw, snapshots, delivery):
    inputs, main_sha = delivery
    first = json_bytes(raw)
    verified = public.verify_downloads(args.output, binding, first)
    root = args.output.parent
    require(verified[probe.MAIN]["downloadSha256"] == main_sha, "首次取件与独立验收不符")
    verify_inputs(Originals(args.delivery, root), binding["subject"], inputs, verified)
    proof = dict(schemaVersion=2, action=binding["action"], operator=book.release.identity["publisher"],
                 bindingSha256=digest(encoded(binding)), subject=binding["subject"], snapshots=snapshots,
                 first=ref("first/observation.json", raw), window=window(first), inputs=inputs)
    if args.initialization:
        data = regular(args.initialization).read_bytes()
        initialization(book, data, snapshots["ledgerSha256"])
        proof["initialization"] = ref("initialization.json", data)
        write(root / "initialization.json", data)
    return write(root / "proof.json", encoded(proof))


def verify_proof(book, proof, store, binding, first, verified, at, snapshots):
    seal = binding["action"] == "seal"
    exact(proof, "schemaVersion action subject operator bindingSha256 snapshots window first inputs"
          + (" initialization" if seal else ""))
    same(proof["schemaVersion"], 2, "修订证明版本不符")
    expected = target(book.release)
    for key in ("subject", "batchId", "ledgerId", "entryKey", "parentManifestSha256",
                "lockSha256", "inventorySha256", "versionsSha256", "productionCommit", "prerequisites"):
        same(binding[key], expected[key], "非固定修订主包 " + key)
    same(proof["subject"], binding["subject"], "修订证明错件")
    same(proof["snapshots"], snapshots, "首轮未绑定当前两账及前次索引")
    require(binding["action"] == proof["action"] and proof["action"] in ("seal", "link")
            and proof["bindingSha256"] == digest(encoded(binding))
            and proof["operator"] == book.release.identity["publisher"], "修订操作或维护者错绑")
    if book.release.identity["scope"] == "stable-106-publishing":
        require(book.pair is not None and len(snapshots["pairRefs"]) == 2, "须复核独立记录和标记")
    same(proof["window"], window(first), "独占窗口错绑")
    require(utc(first["finishedAt"]) <= at < utc(proof["window"]["expiresAt"]), "修订证明已过期")
    if seal:
        require(snapshots["revisionSha256"] is None and proof["initialization"]["reference"] == "initialization.json",
                "修订账已存在或缺初始化原件")
        initialization(book, store.get(proof["initialization"]), snapshots["ledgerSha256"])
    else:
        entry = existing.revision_state(book.work)[0]
        same(binding["sealed"], existing.reference(13, entry), "关联未绑定既有封存")
        root = existing.folder(existing.revision_root(book.work), entry["evidenceRef"])
        evidence = load(root / "evidence.json", entry["evidenceSha256"])
        plan = load(root / "plan.json", evidence["planSha256"])
        require(utc(evidence["checkedAt"]) <= utc(first["startedAt"])
                and plan["verified"][probe.MAIN]["downloadSha256"] == verified[probe.MAIN]["downloadSha256"],
                "关联首轮早于封存或签后实物不同")
    return verify_inputs(store, proof["subject"], proof["inputs"], verified)
