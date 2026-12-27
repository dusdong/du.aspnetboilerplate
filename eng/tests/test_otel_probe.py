"""验证冷还原和固定 OTLP 结构。替身不用网络、外部 SDK 或历史私有目录。"""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import otel_probe as probe
    from verify import VerificationError
finally:
    sys.path.pop(0)


def message(tag, value):
    return bytes([tag, len(value)]) + value


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.job = dict(id="1", traceId="a1" * 16, spanId="b2" * 8, marker="PrivateJobMarker-" + "a" * 32,
                        utcTicks=621355968015000000, source=probe.INSTRUMENTATION)
        self.runtime = dict(id="1", marker=self.job["marker"], state="Succeeded",
                            endpoint="http://127.0.0.1:42819/health/otlp")
        self.receipt = dict(startedAt="1970-01-01T00:00:00Z", finishedAt="1970-01-01T00:00:03Z")
        self.scope = message(10, probe.INSTRUMENTATION.encode()) + message(18, b"1.22.0-beta.1")
        self.span = (message(10, bytes.fromhex(self.job["traceId"])) + message(18, bytes.fromhex(self.job["spanId"]))
                     + message(42, b"Hangfire") + b"\x39" + (10**9).to_bytes(8, "little")
                     + b"\x41" + (2 * 10**9).to_bytes(8, "little"))

    def wire(self):
        return message(10, message(18, message(10, self.scope) + message(18, self.span)))

    def test_completed_job_required(self):
        wire = self.wire()
        result = probe.verify_job(self.runtime, self.job, wire, self.receipt)
        self.assertEqual(result["traceId"], self.job["traceId"])
        for raw in (b"", wire[:-1], wire + wire, wire + self.job["marker"].encode(),
                    wire.replace(b"Hangfire", b"unlinked"), wire.replace(bytes.fromhex("b2"), b"x")):
            with self.assertRaises((VerificationError, KeyError)):
                probe.verify_job(self.runtime, self.job, raw, self.receipt)
        for change in (dict(id="2"), dict(utcTicks=0), dict(spanId="00" * 8), dict(source="other")):
            with self.assertRaises(VerificationError):
                probe.verify_job(self.runtime, self.job | change, wire, self.receipt)
        for change in (dict(state="Failed"), dict(endpoint="http://example.invalid/health/otlp")):
            with self.assertRaises(VerificationError):
                probe.verify_job(self.runtime | change, self.job, wire, self.receipt)

    def test_cold_assets_and_signed_archive(self):
        cwd = Path("/isolated")
        key = probe.OTEL + "/0.2.0"
        restore = dict(sources={probe.SOURCE: {}}, configFilePaths=[str(cwd / "NuGet.Config")],
                       packagesPath=str(cwd / "cache"), frameworks={"net10.0": dict(projectReferences={})})
        graph = {"net10.0": {key: {"type": "package"}}}
        assets = dict(project=dict(restore=restore), targets=graph, libraries={key: dict(sha512="test")})
        lock = dict(dependencies={"net10.0": {probe.OTEL: dict(resolved="0.2.0", contentHash="test")}})
        path = probe.archive(probe.OTEL, "0.2.0")
        files = {"obj/project.assets.json": probe.encoded(assets), "packages.lock.json": probe.encoded(lock),
                 path: b"signed"}
        self.enterContext(patch.object(probe, "GRAPH", probe.digest(probe.encoded(graph))))
        self.enterContext(patch.object(probe, "LOCK", probe.digest(probe.encoded(lock))))
        self.enterContext(patch.object(probe, "PACKAGES", {probe.OTEL: ("0.2.0", probe.digest(b"signed"))}))
        url = "https://api.nuget.org/v3-flatcontainer/" + path[6:]
        log = "GET " + url + "\nOK " + url
        self.assertEqual(probe.verify_graph(files.__getitem__, cwd, log), graph["net10.0"])
        for altered, text in ((files, "CACHE " + url), (files | {path: b"original"}, log),
                              (files | {"packages.lock.json": b"{}"}, log)):
            with self.assertRaises(VerificationError):
                probe.verify_graph(altered.__getitem__, cwd, text)

    def test_wrong_assembly_rejected(self):
        loaded = dict(name="Abp.OpenTelemetry", standard=True, path="/tmp/fake.dll", sha256="0" * 64)
        with self.assertRaisesRegex(VerificationError, "实载错位"):
            probe.verify_loaded([loaded], {"Abp.OpenTelemetry": "1" * 64}, Path("/isolated"))
