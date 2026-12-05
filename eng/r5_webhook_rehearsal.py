"""对固定 Webhook 待发批次执行无网络发布演练。"""

import argparse
import fcntl
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import r5_webhook_release_batch as frozen
from r3_leaf_packages import checked_file
from r4_public_release import Dotnet, GALLERY, SIGNATURE, SYMBOLS, write_json
from r5_public_release import READBACK_ERRORS, ReleaseProgress, write_durable_json
from verify import read_json, require, sha256


BATCH_SHA = "6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6"
OWNER = "webhook-rehearsal"
MOCK_SIGNATURE = b"local webhook rehearsal, simulated repository signature"
INTERRUPTED = 76
REJECTED = 75


def archive_row(row):
    return {"path": row["file"], "sha256": row["sha256"]}


def release_manifest(batch, digest):
    order = batch["mainPackageTopologicalOrder"]
    packages, carried = {}, {}
    for name, row in batch["packages"].items():
        main = row["main"]
        if row["kind"] == frozen.CARRY:
            carried[name] = main
            continue
        dependencies = row["internalDependencies"]
        packages[name] = {
            "version": main["version"], "archive": archive_row(main), "targets": main["targetAssets"],
            "targetDependencies": dependencies,
            "directInternalDependencies": {dep: edge["batchVersion"] for group in dependencies.values()
                                           for dep, edge in group.items()},
        }
        symbols = row["symbols"]
        if "upload" in symbols:
            packages[name]["symbols"] = archive_row(symbols["upload"])
    return {
        "schemaVersion": 1, "batchKind": "webhook-local-rehearsal", "batchSha256": digest,
        "release": {"kind": "webhook-local-rehearsal", "version": batch["version"]},
        "publishOrder": order, "upload": batch["upload"], "packages": packages, "carried": carried,
        "symbolDisposition": {name: batch["packages"][name]["symbols"] for name in order},
    }


class LocalGallery:
    """观察与接收保存在独立于发布者记账的目录。"""

    owner = OWNER
    signature = MOCK_SIGNATURE

    def __init__(self, root, manifest):
        self.directory = root / "gallery"
        self.directory.mkdir(exist_ok=True)
        self.path = self.directory / "transfers.json"
        self.records = read_json(self.path) if self.path.is_file() else []
        self.manifest = manifest
        self.symbols = {}
        for name, disposition in manifest["symbolDisposition"].items():
            if "upload" in disposition:
                for asset in disposition["targets"].values():
                    debug = asset["debug"]
                    self.symbols[debug["name"].lower(), debug["guid"].lower()] = (name, asset)

    def owners(self, name):
        return {"owners": [self.owner], "source": "local-gallery"}

    def certificates(self, work):
        return set()

    def get(self, url, headers=None):
        if url.startswith(GALLERY + "/"):
            name, version = url.removeprefix(GALLERY + "/").split("/")
            require(self.manifest["packages"][name]["version"] == version, "替身收到其他版本的查询")
            kind = "main"
        else:
            require(url.startswith(SYMBOLS + "/"), f"替身不支持该查询 {url}")
            pdb, identity, leaf = url.removeprefix(SYMBOLS + "/").split("/")
            require(pdb == leaf and identity.endswith("FFFFFFFF"), "替身收到无效的符号查询")
            name, asset = self.symbols[pdb, identity[:-8].lower()]
            require(headers == {"SymbolChecksum": asset["debug"]["checksum"],
                                "SymbolChecksumValidationSupported": "1"}, "符号查询校验和请求头不符")
            kind = "symbols"
        accepted = self.accepted(kind, name)
        result = {"source": "local-gallery", "url": url, "httpStatus": 404}
        if not accepted or accepted["index"] == "missing":
            return result, b""
        intent = accepted["intent"]
        source = checked_file(self.directory, intent["receipt"] + ".archive", intent["uploadSha256"])
        mismatch = accepted["index"] == "mismatch"
        with ZipFile(source) as archive:
            if kind == "symbols":
                data = archive.read(asset["pdb"])
                data = data + b"wrong PDB" if mismatch else data
            else:
                output = BytesIO()
                with ZipFile(output, "w") as signed:
                    for file in archive.infolist():
                        content = archive.read(file)
                        if mismatch and file.filename.endswith(".nuspec"):
                            content += b"\n"
                        signed.writestr(file, content)
                    signed.writestr(SIGNATURE, self.signature)
                data = output.getvalue()
        return result | {"httpStatus": 200, "mode": accepted["index"]}, data

    def accepted(self, kind, name):
        return next((row for row in self.records if row["accepted"]
                     and (row["intent"]["kind"], row["intent"]["package"]) == (kind, name)), None)

    def receive(self, source, intent, fault):
        require(not self.accepted(intent["kind"], intent["package"]), "替身已受理该归档")
        accepted = fault != "reject"
        if accepted:
            target = self.directory / (intent["receipt"] + ".archive")
            with target.open("xb") as output:
                output.write(source.read_bytes())
                output.flush()
                os.fsync(output.fileno())
            require(sha256(target) == intent["uploadSha256"], "替身实际收到的归档摘要不符")
        receipt = ({"exitCode": 0} if accepted else {"started": False, "reason": "local pre-admission rejection"})
        self.records.append({"intent": intent.copy(), "accepted": accepted, "index": "missing",
                             "receipt": intent | receipt | {"source": "local-gallery"}})
        write_durable_json(self.path, self.records)

    def index(self, kind, name, mode):
        accepted = self.accepted(kind, name)
        require(accepted, f"{kind}/{name} 缺少替身受理记录")
        require(accepted["index"] != "matching" or mode == "matching", "替身已完成该件的索引核对流程")
        accepted["index"] = mode
        write_durable_json(self.path, self.records)

    def receipt(self, intent):
        matches = [row["receipt"] for row in self.records if row["intent"]["receipt"] == intent["receipt"]]
        require(len(matches) == 1 and all(matches[0].get(k) == v for k, v in intent.items()),
                "替身收据缺失或与本次意向不符")
        return matches[0]


class RehearsalInspector(Dotnet):
    def __init__(self, work):
        super().__init__(work)
        self.built = self.tool.is_file()

    def signature(self, package, fingerprints, directory):
        with ZipFile(package) as signed:
            require(signed.read(SIGNATURE) == MOCK_SIGNATURE, "缺少本地模拟签名")
        log = directory / "signature.log"
        log.write_bytes(MOCK_SIGNATURE + b"\n")
        return {"owners": [OWNER], "logSha256": sha256(log), "source": "local-gallery"}


class RehearsalProgress(ReleaseProgress):
    def load_carried_records(self):
        # verify_batch 已核实归档、签名成员、来源和各份验签回执。
        return self.carried

    def carried_evidence(self, name):
        main = self.carried_records[name]
        try:
            checked_file(self.handoff, main["file"], main["sha256"])
            signature = main["signature"]
            for key in ("log", "exit", "verificationReceipt"):
                record = signature[key]
                checked_file(self.handoff, record["file"], record["sha256"])
            return {"status": "verified", "version": main["version"], "downloadSha256": main["sha256"],
                    "uploadSha256": main["checksumAttachmentEntry"]["uploadSha256"],
                    "reason": "签后沿用归档和原验签凭证匹配"}
        except READBACK_ERRORS as error:
            return {"status": "failed", "version": main["version"], "reason": str(error)}

    def check_state(self):
        super().check_state()
        require(self.state.get("schemaVersion") == 1 and not self.state["external"],
                "本地演练只接受逐件上传意向")
        receipts = set()
        for key, attempts in self.state.get("uploadIntents", {}).items():
            kind, name = key.split("/")
            require(attempts and kind in ("main", "symbols") and name in self.manifest["packages"],
                    "无效的本地演练意向")
            row = self.manifest["packages"][name]
            expected = {"kind": kind, "package": name, "version": row["version"], "batchSha256": self.batch_sha,
                        "uploadSha256": row["archive" if kind == "main" else kind]["sha256"], "owners": [OWNER]}
            for index, intent in enumerate(attempts):
                receipt = intent["receipt"]
                require(all(intent.get(field) == value for field, value in expected.items())
                        and re.fullmatch(r"push-[a-f0-9]{32}\.json", receipt) and receipt not in receipts,
                        "意向的归档、批次、所有者或收据不符")
                receipts.add(receipt)
                result = intent.get("result", {})
                if result:
                    require(all(result.get(field) == intent[field] for field in ("version", "uploadSha256", "owners"))
                            and result.get("evidence") and result.get("outcome") in ("accepted", "confirmed", "retry"),
                            "上传结果与意向不符")
                require(index == len(attempts) - 1 or result.get("outcome") == "retry", "较早意向仍待查证")

    def submit_archive(self, source, intent, receipt, lock):
        self.nuget.receive(source, intent, self.fault)
        if self.fault == "interrupt":
            print("替身已受理，本地收据与结果尚未写入", flush=True)
            return INTERRUPTED
        proof = self.nuget.receipt(intent)
        write_durable_json(receipt, proof)
        if "exitCode" not in proof:
            print("替身在受理前拒绝，需凭收据确定是否重试", flush=True)
            return REJECTED
        self.record_accepted(intent, receipt)
        return 0

    def recover(self, kind, name):
        attempts = self.attempts(kind, name)
        require(attempts and not attempts[-1].get("result"), "没有待查证的本地演练意向")
        intent = attempts[-1]
        proof = self.nuget.receipt(intent)
        receipt = self.work / intent["receipt"]
        if receipt.exists():
            require(read_json(receipt) == proof, "本地收据与替身收据不同")
        else:
            write_durable_json(receipt, proof)
        outcome = "confirmed" if proof.get("exitCode") == 0 else "not-accepted"
        self.resolve(kind, name, outcome, receipt.name, receipt)

    def verify_one(self, kind, name):
        main = self.check_main(name)
        statuses = [main["status"]]
        if kind == "symbols" and main["status"] == "verified":
            statuses.extend([self.symbol_upload_status(name), *self.check_symbols(name, main)])
        if {"failed", "conflict"}.intersection(statuses):
            return 1
        return 0 if set(statuses) == {"verified"} else 2


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-root", required=True, type=Path)
    parser.add_argument("--batch-sha256", required=True)
    parser.add_argument("--work", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("queue", help="核对并显示固定批次的完整队列和符号去向")
    for action in ("gate", "upload", "verify", "index", "recover"):
        command = commands.add_parser(action)
        command.add_argument("--kind", required=True, choices=("main", "symbols"))
        command.add_argument("--package", required=True)
        if action == "upload":
            command.add_argument("--fault", choices=("reject", "interrupt"))
        if action == "index":
            command.add_argument("--mode", required=True, choices=("missing", "mismatch", "matching"))
    args = parser.parse_args(argv)
    try:
        require(args.batch_sha256 == BATCH_SHA, "本地演练仅接受独立登记的正式冻结清单 SHA-256")
        root = args.batch_root.resolve()
        manifest = release_manifest(frozen.verify_batch(root, args.batch_sha256), args.batch_sha256)
        if args.command == "queue":
            print(json.dumps(manifest, indent=2, ensure_ascii=False))
            return 0
        row = manifest["packages"].get(args.package)
        require((row and (args.kind == "main" or "symbols" in row))
                or (args.command == "verify" and args.kind == "main" and args.package in manifest["carried"]),
                "所选主包或符号不在该命令的适用清单中")
        require(args.work and not args.work.resolve().is_relative_to(root), "需要冻结目录之外的独立 --work")
        work = args.work.resolve()
        work.mkdir(parents=True, exist_ok=True)
        with (work / "progress.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            queue = work / "rehearsal-queue.json"
            if queue.exists():
                require(read_json(queue) == manifest, "演练工作目录的冻结身份不符")
            else:
                write_json(queue, manifest)
            gallery = LocalGallery(work, manifest)
            progress = RehearsalProgress(manifest, sha256(queue), root, args.batch_sha256,
                                         root, work, gallery, RehearsalInspector(work))
            name, kind = args.package, args.kind
            if args.command == "index":
                gallery.index(kind, name, args.mode)
                return 0
            if args.command == "gate":
                return progress.gate(name) if kind == "main" else progress.symbol_gate(name)
            if args.command == "upload":
                progress.fault = args.fault
                return progress.upload(kind, name, [OWNER], lock)
            if args.command == "recover":
                progress.recover(kind, name)
                return 0
            return progress.verify_one(kind, name)
    except READBACK_ERRORS as error:
        print(f"本地演练核验失败：{error}", file=sys.stderr)
        return 1
