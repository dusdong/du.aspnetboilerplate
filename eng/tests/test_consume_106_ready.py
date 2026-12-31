"""本地消费回执的离线拒绝用例。实物复核只在显式指定独立输入时运行。"""

from copy import deepcopy
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consume_106_ready as ready
from verify import VerificationError, sha256


class ConsumptionTests(unittest.TestCase):
    def test_assertions_run_before_supplemental_loads(self):
        source = ready.probe_source()
        self.assertLess(source.index("await Scenarios.Run(mapper)"), source.index("var natural ="))
        self.assertLess(source.index("var natural ="), source.index("Assembly.Load("))
        self.assertIn("jobSpans, scenarios, pid = Environment.ProcessId, loaded", source)

    def test_missing_or_untrusted_receipt(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            with self.assertRaisesRegex(VerificationError, "普通文件"):
                ready.verify_report(path, "0" * 64, {})
            path.write_text('{"scope":"local"}')
            with self.assertRaisesRegex(VerificationError, "独立摘要"):
                ready.verify_report(path, "0" * 64, {})
            with self.assertRaisesRegex(VerificationError, "字段缺失"):
                ready.verify_report(path, sha256(path), {})

    def test_empty_program_and_print_only_are_insufficient(self):
        for value in ({}, {"text": "OK"}, {"loaded": ["Abp"]}, {"job": True, "mapped": 3, "Id": 2}):
            with self.subTest(value=value), self.assertRaisesRegex(VerificationError, "扩展调用"):
                ready.check_behavior(value)

    def test_behavior_needs_real_outputs(self):
        value = dict(Id=2, mapped=3, job=True, jobSpans=1, cleaned=["<b>ok</b>child", "<b>ok</b>"],
                     sql="ORDER BY [r].[Name], [r].[Id] DESC OFFSET @p ROWS FETCH NEXT @p ROWS ONLY",
                     scenarios=dict(completed=1, tenants=[1, 2], adapted=7, cache="n:Local,c:probe-key",
                                    output=["INFO probe", "INFO HttpRequestCompleted"], rounded=1.24, job=42,
                                    extensions=dict(ldap=7, pageSize="20", mime="probe", year=2026, identity=False),
                                    web=dict(state="active", tokens=[302, 200, 200], connections=2)))
        ready.check_behavior(value)
        for change in (dict(jobSpans=True), dict(jobSpans=0), dict(job=False), dict(sql="SELECT 1"),
                       dict(mapped=0), dict(cleaned=[])):
            with self.subTest(change=change), self.assertRaises(VerificationError):
                ready.check_behavior(value | change)
        for change in (dict(output=[]), dict(tenants=[1, 1]), dict(completed=True),
                       dict(web=dict(state="active", tokens=[302, 200, 400], connections=2)),
                       dict(web=dict(state="active", tokens=[302, 200, 200], connections=1))):
            with self.subTest(change=change), self.assertRaises(VerificationError):
                ready.check_behavior(value | {"scenarios": value["scenarios"] | change})

    def test_wrong_source_version_archive_and_edge(self):
        key = "Du.Abp/10.6.0"
        row = dict(version="10.6.0", nupkg={"sha256": "a" * 64}, dependencies={})
        item = dict(source="feed", sha256="a" * 64, dependencies={})
        for graph, reason in (({}, "缺少实包"), ({"Du.Abp/10.5.4": item}, "缺少实包"),
                              ({key: item | {"source": "external"}}, "来源"),
                              ({key: item | {"sha256": "b" * 64}}, "摘要"),
                              ({key: item | {"dependencies": {"Abp": "10.5.4"}}}, "实际依赖")):
            with self.subTest(graph=graph), self.assertRaisesRegex(VerificationError, reason):
                ready.check_graph_record(graph, {"Du.Abp": row})

    def test_reject_reused_directory(self):
        with TemporaryDirectory() as folder:
            with self.assertRaises(FileExistsError):
                ready.run(SimpleNamespace(work=Path(folder)))

    def test_public_graph_distinguishes_frozen_and_downloaded_bytes(self):
        key = "Du.Abp/10.6.0"
        rows = {"Du.Abp": dict(version="10.6.0", nupkg={"sha256": "a" * 64}, dependencies={})}
        downloaded = {"Du.Abp": "b" * 64}
        actual = dict(source=ready.NUGET, sha256="b" * 64, dependencies={})
        for change in (dict(source="feed"), dict(sha256="a" * 64)):
            with self.subTest(change=change), self.assertRaisesRegex(VerificationError, "来源或归档"):
                ready.check_graph_record({key: actual | change}, rows, downloaded)
        with self.assertRaisesRegex(VerificationError, "受控包"):
            ready.check_graph_record({key: actual}, rows, downloaded)
        self.assertEqual(actual["sha256"], downloaded["Du.Abp"])

    @unittest.skipUnless(os.getenv("LOCAL106_REPORT"), "未提供显式本地回执与修订目录")
    def test_actual_report_and_negative_replays(self):
        path = Path(os.environ["LOCAL106_REPORT"])
        revision = Path(os.environ["LOCAL106_REVISION"])
        data = ready.signed.receive(revision, ready.REVISION)
        rows = data["packages"]
        report = ready.verify_report(path, os.environ["LOCAL106_SHA256"], rows)
        self.assertEqual(report, ready.inspect_run(path.parent, rows, data["inputs"]["external"]))
        self.assertEqual((27, 40, 187), (len(report["packages"]), report["controlledEdges"], len(report["graph"])))
        # 仅在内存替换签后值，检验两种报告共用的依赖约束。不会落盘或登记为公开消费。
        projected = deepcopy(report)
        projected.update(schema="public-consumption-106/v1", scope="public", limits=ready.PUBLIC_LIMITS)
        projected["inputs"]["scopeSha256"] = "a" * 64
        downloads = {name: f"{n:064x}" for n, name in enumerate(rows, 1)}
        for key, item in projected["graph"].items():
            item["source"] = ready.NUGET
            name = key.split("/")[0]
            if name in rows:
                item["sha256"] = projected["packages"][name]["sha256"] = downloads[name]
        ready.validate(projected, rows, downloads, "a" * 64)
        with self.assertRaisesRegex(VerificationError, "公开结果摘要"):
            ready.validate(projected, rows, downloads, "b" * 64)
        projected["graph"]["Hangfire.Core/1.8.25"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(VerificationError, "实际解析图"):
            ready.validate(projected, rows, downloads, "a" * 64)
        for keys, replacement in [
            (("scope",), "public"), (("controlledEdges",), 39), (("steps", "build", "exitCode"), 1),
            (("inputs", "project", "Probe.cs"), "0" * 64), (("inputs", "revision"), ready.FINAL_MANIFEST_SHA),
            (("packages", "Du.Abp", "natural"), False), (("packages", "Du.Abp", "dllSha256"), "0" * 64),
            (("packages", "Du.Abp", "context"), "Other"), (("behavior",), {}),
            (("probes", "OpenTelemetry.Instrumentation.Hangfire"), "0" * 64),
            (("graph", "Hangfire.Core/1.8.25", "source"), "feed"),
        ]:
            altered = deepcopy(report)
            node = altered
            for key in keys[:-1]:
                node = node[key]
            node[keys[-1]] = replacement
            with self.subTest(keys=keys), self.assertRaises(VerificationError):
                ready.validate(altered, rows)


if __name__ == "__main__":
    unittest.main()
