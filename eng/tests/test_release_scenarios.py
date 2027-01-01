"""第三版探针选取、逐目标断点和消费回执的只读回归。"""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_scenarios as scenarios
    from release_contract import Blocked, InvalidInput
finally:
    sys.path.pop(0)


ROOT = Path(__file__).resolve().parents[2]
LOG = "Abp.Castle.Log4Net"
OTEL = "Abp.OpenTelemetry"
ASSEMBLIES = scenarios._registry()["assemblies"]
MAPPINGS = {a for a, item in ASSEMBLIES.items() if "net8.0" in item["frameworks"]}
CLASSIC = ASSEMBLIES.keys() - MAPPINGS


def plan(*new, reuse=("Abp",)):
    projects = {}
    for assembly in (*new, *reuse):
        mapping = assembly in MAPPINGS
        projects["Du." + assembly] = dict(assemblyName=assembly, frameworks=["net8.0" if mapping else "net10.0"],
                                          repository=assembly if mapping else "aspnetboilerplate")
    return dict(schemaVersion=3, upload=[dict(packageId="Du." + n) for n in new],
                reuse=[dict(packageId="Du." + n, delivery="independent") for n in reuse],
                topology=dict(schemaVersion=3, projects=projects, probes=dict.fromkeys(projects, "consumer")))


class ScenariosTests(unittest.TestCase):
    def setUp(self):
        self.full = plan(*CLASSIC, reuse=MAPPINGS)

    def test_empty(self):
        self.assertEqual(scenarios.select(plan()), [])
        with self.assertRaises(Blocked):
            scenarios.probe(ROOT, [])

    def test_leaf(self):
        for leaf in (LOG, OTEL):
            targets = scenarios.select(plan(leaf))
            self.assertEqual([r["assembly"] for r in targets if r["point"]], [leaf])
            code = scenarios.probe(ROOT, targets)
            self.assertEqual(b"services.AddOpenTelemetrySetup(" in code, leaf == OTEL)
            self.assertNotIn(b"#define FULL", code)
            self.assertNotIn(b"\n    Assembly.Load(", code)
            self.assertNotIn(b"mapper.Map(page, target)", code)
            self.assertNotIn(b"106.test", code)
            lock, refs = scenarios.drivers(ROOT, targets, {})
            self.assertEqual(len(lock), int(leaf == OTEL))
            self.assertEqual(set(refs), {"Hangfire.InMemory"} if leaf == OTEL else set())

    def test_core(self):
        targets = scenarios.select(self.full)
        self.assertEqual({r["assembly"] for r in targets if r["point"]}, CLASSIC)
        self.assertEqual({r["tfm"] for r in targets if not r["point"]}, {"net8.0"})
        code = scenarios.probe(ROOT, targets)
        for token in (b"mapper.Map(page, target)", b"mapper.Map(rows.ToList(), list)", b".ProjectTo<View>(config)",
                      b"var scenarios = await Scenarios.Run(mapper)", b"matcher.GetConcreteType(",
                      b"services.AddOpenTelemetrySetup(", b"socket.Options.Proxy = null;"):
            self.assertIn(token, code)
        self.assertNotIn(b"\n    Assembly.Load(", code)
        with self.assertRaisesRegex(Blocked, "SqlServer"):
            scenarios.drivers(ROOT, targets, {})
        lock, refs = scenarios.drivers(ROOT, targets, {"microsoft.entityframeworkcore.sqlserver.1.2.3.nupkg": "a" * 64})
        self.assertEqual(len(lock), 3)
        self.assertEqual(refs["Microsoft.EntityFrameworkCore.SqlServer"], "1.2.3")

    def test_driver_pin_conflict(self):
        targets = scenarios.select(plan(OTEL))
        lock, _ = scenarios.drivers(ROOT, targets, {})
        with self.assertRaisesRegex(Blocked, "driver"):
            scenarios.drivers(ROOT, targets, dict.fromkeys(lock, "a" * 64))

    def registry_patch(self, data):
        original = scenarios.read

        def read(root, name, field):
            if name == scenarios._REGISTRY:
                return json.dumps(data).encode()
            return original(root, name, field)

        return patch.object(scenarios, "read", read)

    def test_registered_adapter_uses_existing_call(self):
        # 原日志行为由新程序集提供，工程、NuGet 名和源文档均与程序集名不同。
        registry = scenarios._registry()
        old = scenarios.probe(ROOT, scenarios.select(plan(LOG)))
        assembly = "Abp.Logging.Adapter"
        point = dict(document="/_/src/shared/Logging/Adapter.cs", line=72)
        registry["assemblies"][assembly] = dict(repository="aspnetboilerplate", behavior="file-log",
                                                frameworks={"net10.0": point})
        data = plan("Renamed")
        data["topology"]["projects"]["Du.Renamed"].update(assemblyName=assembly, project="src/log/Moved.csproj")
        with self.registry_patch(registry):
            targets = scenarios.select(data)
            self.assertEqual(targets[0]["point"], point)
            self.assertEqual(scenarios.probe(ROOT, targets), old)
            self.assertEqual(scenarios.drivers(ROOT, targets, {}), ({}, {}))
            with self.assertRaisesRegex(Blocked, "Du.Renamed/net10.0"):
                scenarios.breakpoints(targets, {})
            # 不能把原日志包的加载证据记到新组件。
            with patch.object(scenarios, "read_json", return_value={"loaded": [{"name": LOG}]}):
                with self.assertRaisesRegex(Blocked, "consumer.loaded"):
                    scenarios.runtime(ROOT, ROOT / "app", dict.fromkeys(("Probe", "Abp", assembly)))

    def test_distinct_assemblies_cannot_share_a_breakpoint(self):
        registry = scenarios._registry()
        registry["assemblies"]["Abp.Adapter"] = registry["assemblies"][LOG]
        with self.registry_patch(registry), self.assertRaisesRegex(Blocked, "duplicate-document"):
            scenarios.select(plan(LOG, "Abp.Adapter"))

    def test_registry_gaps(self):
        for mutation in (dict(behavior=""), dict(behavior="unknown"), dict(frameworks={"net10.0": None}),
                         dict(frameworks={"net10.0": dict(document="/_/src/../Other.cs", line=1)}),
                         dict(frameworks={"net10.0": dict(document="/_/src/Log.cs", line=True)})):
            registry = scenarios._registry()
            registry["assemblies"][LOG].update(mutation)
            with self.subTest(mutation=mutation), self.registry_patch(registry), self.assertRaises(Blocked):
                scenarios.select(plan(LOG))
        registry = scenarios._registry()
        registry["assemblies"][LOG]["command"] = "ignored"
        with self.registry_patch(registry), self.assertRaises(InvalidInput):
            scenarios.select(plan(LOG))

    def test_required_profile_behavior_cannot_be_omitted(self):
        registry = scenarios._registry()
        registry["profiles"]["integration"]["required"].remove("context-matcher")
        with self.registry_patch(registry), self.assertRaises(Blocked):
            scenarios.select(self.full)

    def test_missing_behavior(self):
        with self.assertRaisesRegex(Blocked, "Du.Unknown/net10.0/Unknown.scenario"):
            scenarios.select(plan("Unknown"))
        with self.assertRaisesRegex(Blocked, "缺少或无法唯一确定调用组合"):
            scenarios.select(plan("Abp.AutoMapper"))

    def test_multi_target(self):
        for assembly in (OTEL, "AutoMapper"):
            with self.subTest(assembly=assembly):
                data = plan(*CLASSIC, reuse=MAPPINGS)
                data["topology"]["projects"]["Du." + assembly]["frameworks"].append("net9.0")
                with self.assertRaisesRegex(Blocked, "Du." + assembly + "/net9.0"):
                    scenarios.select(data)

    def test_mapping_cannot_reuse_old_debug_for_new_package(self):
        with self.assertRaisesRegex(Blocked, "Du.AutoMapper/net8.0/AutoMapper.breakpoint"):
            scenarios.select(plan("AutoMapper"))

    def test_separate_documents(self):
        targets = scenarios.select(plan(OTEL))
        key = ("Du." + OTEL, "net10.0", OTEL)
        doc = dict(document="/_/src/Abp.OpenTelemetry/Setup.cs", sha256="a" * 64)
        for missing in ({}, {("Du.Abp", "net10.0", "Abp"): [doc]}, {key: [doc, doc]},
                        {key: [doc | dict(document="/_/src/Abp/Check.cs")]}):
            with self.assertRaisesRegex(Blocked, "Du.Abp.OpenTelemetry/net10.0"):
                scenarios.breakpoints(targets, missing)
        self.assertEqual(scenarios.breakpoints(targets, {key: [doc]}), {OTEL: doc | dict(line=23)})

    def test_actual_load_and_span(self):
        expected = dict.fromkeys(("Probe", "Abp", OTEL), "a" * 64)
        output = ROOT / "app"
        loaded = [dict(name=n, standard=True, path=str(output / (n + ".dll")), sha256=pin)
                  for n, pin in expected.items()]
        receipt = dict(completed=1, lines=[], pid=17, loaded=loaded, job=True, jobSpans=1)
        with patch.object(scenarios, "sha256", return_value="a" * 64):
            for bad in (dict(loaded=loaded[:-1]), dict(jobSpans=0), dict(job=False),
                        dict(loaded=loaded[:-1] + [loaded[-1] | dict(standard=False)])):
                with patch.object(scenarios, "read_json", return_value=json.loads(json.dumps(receipt | bad))):
                    with self.assertRaises(Blocked):
                        scenarios.runtime(ROOT, output, expected)
            with patch.object(scenarios, "read_json", return_value=receipt):
                self.assertEqual(scenarios.runtime(ROOT, output, expected)["pid"], 17)
