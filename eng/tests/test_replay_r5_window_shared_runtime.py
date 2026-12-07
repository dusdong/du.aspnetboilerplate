from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import r5_window_shared_runtime_advisories as advisories
import r5_window_shared_runtime_identity as identity


# 现场原件只在真实交接验收使用。定向用例构造可重复的独立字节。
CASES = {
    "source-host": ("p2/run-2/source-host", "net9.0-Web.Host", 37009, "9.0.0", "9.0.10"),
    "source-migrator": ("p2/run-2/source-migrator", "net9.0-Migrator", 36906, "9.0.0", "9.0.10"),
    "target-host": ("p3/target/target-host", "net10.0-Web.Host", 52326, "10.0.0", "10.0.15"),
    "target-migrator": ("p3/migration/target-migrator", "net10.0-Migrator", 50194, "10.0.0", "10.0.15"),
}
CORE = "Microsoft.NETCore.App"
ASPNET = "Microsoft.AspNetCore.App"
HOST_ANCHOR = "Microsoft.AspNetCore.Hosting"
MIGRATOR_ANCHOR = "Microsoft.AspNetCore.Identity"
TARGET_SITE = "p3/target/target-host"
PRIVATE = "/private-fixture-root"


class R5SharedRuntimeIdentityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.materials = Path(temporary.name)
        self.receipt, self.supplement, self.process_specs = identity.load_receipts()
        for label, (prefix, entry, pid, baseline, version) in CASES.items():
            frozen = self.receipt["processes"][label]
            role = entry.split("-", 1)[1]
            stem = "SimpleTaskSystem." + role
            dll = f"{PRIVATE}/{prefix}-process/{stem}.dll"
            config = f"{PRIVATE}/{prefix}-process/{stem}.runtimeconfig.json"
            anchors = {CORE: "System.Private.CoreLib", ASPNET: HOST_ANCHOR if role == "Web.Host" else MIGRATOR_ANCHOR}
            assemblies = [self.assembly(stem, dll, frozen["entrySha256"])]
            lines = [f"App runtimeconfig.json from [{dll}]", f"Runtime config [{config}] is valid=[1]"]
            summaries = ["--- Summary of all frameworks:"]
            for framework, anchor in anchors.items():
                family_dir = f"{PRIVATE}/dotnet/shared/{framework}"
                folder = f"{family_dir}/{version}"
                assemblies.append(self.assembly(anchor, f"{folder}/{anchor}.dll",
                                                frozen["shared"][framework]["loaded"]["sha256"]))
                lines.extend([f"Chose FX version [{family_dir}/{baseline[:-1]}1]", f"Chose FX version [{folder}]"])
                summaries.append(f"     framework:'{framework}', lowest requested version='{baseline}', "
                                 f"found version='{version}', effective reference version='{baseline}' folder={folder}")
            lines.extend(summaries)
            lines.extend([f"Executing as a framework-dependent app as per config file [{config}]",
                          "Host RID list = [", "  osx-arm64,", "  osx,", "  any,", "]"])
            probe, trace = self.paths(label)
            probe.parent.mkdir(parents=True, exist_ok=True)
            probe.write_text(json.dumps({"pid": pid, "assemblies": assemblies}), encoding="utf-8")
            trace.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.trust_fixture_files(label)

    @staticmethod
    def assembly(name, path, digest):
        return {"name": name, "context": "Default", "isDefaultContext": True, "path": path, "sha256": digest}

    def paths(self, label="target-host"):
        prefix = CASES[label][0]
        return self.materials / f"{prefix}-loaded.json", self.materials / f"{prefix}-framework.log"

    def trust_fixture_files(self, label="target-host"):
        probe, trace = self.paths(label)
        frozen = self.receipt["processes"][label]
        frozen["loadedEvidenceSha256"] = sha256(probe.read_bytes()).hexdigest()
        frozen["sourceEvidenceSha256"][trace.name] = sha256(trace.read_bytes()).hexdigest()

    def replay(self):
        # 语义测试更新夹具回执的原件摘要，文件仍经正式摘要校验。
        with patch.object(identity, "load_receipts", return_value=(self.receipt, self.supplement, self.process_specs)):
            return identity.replay_identity(self.materials)

    def replace_probe(self, change):
        probe, _ = self.paths()
        payload = json.loads(probe.read_bytes())
        change(payload)
        probe.write_text(json.dumps(payload), encoding="utf-8")
        self.trust_fixture_files()

    def replace_trace(self, old, new, *, count=-1):
        _, trace = self.paths()
        text = trace.read_text(encoding="utf-8")
        self.assertIn(old, text)
        trace.write_text(text.replace(old, new, count), encoding="utf-8")
        self.trust_fixture_files()

    def assert_target_issue(self, kind, field, reference):
        report = self.replay()
        self.assertEqual("unverified", report["status"])
        self.assertEqual(set(CASES), set(report["entries"]))
        self.assertNotIn(PRIVATE, json.dumps(report))
        for label in ("source-host", "source-migrator", "target-migrator"):
            result = report["entries"][label]
            self.assertEqual("verified", result["status"], result["issues"])
            self.assertEqual([CASES[label][4]] * 2, [result["shared"][key]["loaded"]["version"] for key in (CORE, ASPNET)])
        target = report["entries"]["target-host"]
        self.assertEqual("unverified", target["status"])
        self.assertEqual([(kind, field, reference, "12 月 7 日 Samples 现场材料保管人")],
                         [(row["kind"], row["field"], row["reference"], row["custodian"]) for row in target["issues"]])
        return target

    def test_identity_reads_four_processes_and_uses_final_repeated_framework_selection(self):
        report = self.replay()
        self.assertEqual("verified", report["status"])
        self.assertEqual(set(CASES), set(report["entries"]))
        self.assertEqual("macOS-27.2.1-arm64-arm-64bit-Mach-O", report["environment"]["os"]["value"])
        self.assertEqual("10.0.404", report["environment"]["buildSdk"]["value"])
        self.assertNotIn(PRIVATE, json.dumps(report))
        for label, (prefix, entry, pid, baseline, version) in CASES.items():
            with self.subTest(label=label):
                result = report["entries"][label]
                self.assertEqual(("site-" + entry, "verified", pid, "osx-arm64"),
                                 (result["entry"], result["status"], result["pid"]["value"], result["rid"]["value"]))
                self.assertEqual(entry.split("-", 1)[0], result["build"]["tfm"]["value"])
                self.assertEqual("framework-dependent", result["traceApplication"]["deployment"])
                self.assertEqual("verified", result["entryBinding"]["status"])
                for framework, anchor in ((CORE, "System.Private.CoreLib"),
                                          (ASPNET, HOST_ANCHOR if label.endswith("-host") else MIGRATOR_ANCHOR)):
                    row = result["shared"][framework]
                    self.assertEqual(baseline, row["requestedVersion"]["value"])
                    self.assertEqual(version, row["selected"]["version"])
                    self.assertTrue(row["selected"]["references"][0].startswith(f"{prefix}-framework.log#"))
                    self.assertEqual((version, anchor, "Default", "verified"),
                                     (row["loaded"]["version"], row["loaded"]["assembly"],
                                      row["loaded"]["context"], row["binding"]["status"]))

    def test_identity_missing_probe_retains_host_trace(self):
        probe, _ = self.paths()
        probe.unlink()
        result = self.assert_target_issue("missing", "probe", f"{TARGET_SITE}-loaded.json")
        self.assertNotIn("pid", result)
        self.assertNotIn("loaded", result["shared"][CORE])
        self.assertEqual("verified", result["materials"]["trace"]["status"])
        self.assertEqual("10.0.15", result["shared"][CORE]["selected"]["version"])

    def test_identity_trace_digest_rejects_changed_bytes_and_retains_probe(self):
        _, trace = self.paths()
        with trace.open("ab") as stream:
            stream.write(b"\n")
        result = self.assert_target_issue("digest", "trace", f"{TARGET_SITE}-framework.log")
        self.assertEqual(52326, result["pid"]["value"])
        self.assertEqual("10.0.15", result["shared"][ASPNET]["loaded"]["version"])
        self.assertNotIn("selected", result["shared"][ASPNET])

    def test_identity_trusted_trace_wrong_entry_reaches_entry_check(self):
        self.replace_trace("SimpleTaskSystem.Web.Host.dll]", "SimpleTaskSystem.Migrator.dll]", count=1)
        result = self.assert_target_issue("semantic", "trace.app", f"{TARGET_SITE}-framework.log#app.entryDll")
        self.assertEqual("verified", result["materials"]["trace"]["status"])
        self.assertEqual("SimpleTaskSystem.Web.Host.dll", result["loadedEntry"]["name"])
        self.assertEqual("10.0.15", result["shared"][CORE]["selected"]["version"])

    def test_identity_trusted_trace_wrong_config_reaches_config_check(self):
        self.replace_trace("SimpleTaskSystem.Web.Host.runtimeconfig.json]", "Other.runtimeconfig.json]", count=1)
        result = self.assert_target_issue("semantic", "trace.app", f"{TARGET_SITE}-framework.log#app.runtimeConfig")
        self.assertEqual("verified", result["materials"]["trace"]["status"])
        self.assertEqual("SimpleTaskSystem.Web.Host.dll", result["loadedEntry"]["name"])
        self.assertEqual("10.0.15", result["shared"][ASPNET]["selected"]["version"])

    def test_identity_trusted_probe_wrong_entry_digest_reaches_entry_check(self):
        self.replace_probe(lambda payload: payload["assemblies"][0].update(sha256="a" * 64))
        result = self.assert_target_issue("semantic", "entryDll.loaded",
                                          f"{TARGET_SITE}-loaded.json#assemblies.SimpleTaskSystem.Web.Host.sha256")
        self.assertEqual("verified", result["materials"]["probe"]["status"])
        self.assertEqual("SimpleTaskSystem.Web.Host.dll", result["traceApplication"]["entryDll"])

    def test_identity_trusted_probe_wrong_pid_retains_independent_assembly_and_trace_evidence(self):
        self.replace_probe(lambda payload: payload.update(pid=52327))
        result = self.assert_target_issue("semantic", "pid", f"{TARGET_SITE}-loaded.json#pid")
        self.assertEqual("verified", result["materials"]["probe"]["status"])
        self.assertNotIn("pid", result)
        self.assertEqual("10.0.15", result["shared"][ASPNET]["loaded"]["version"])

    def test_identity_trusted_trace_wrong_rid_reaches_rid_check(self):
        self.replace_trace("  osx-arm64,", "  osx-x64,")
        result = self.assert_target_issue("semantic", "rid", f"{TARGET_SITE}-framework.log#hostRid")
        self.assertEqual("verified", result["materials"]["trace"]["status"])
        self.assertNotIn("rid", result)
        self.assertEqual("10.0.15", result["shared"][CORE]["selected"]["version"])

    def test_identity_trusted_trace_wrong_requested_baseline_retains_selection_and_load(self):
        self.replace_trace("lowest requested version='10.0.0'", "lowest requested version='10.1.0'", count=1)
        field = f"shared.{CORE}.requestedVersion"
        result = self.assert_target_issue("semantic", field, f"{TARGET_SITE}-framework.log#frameworks.{CORE}.requestedVersion")
        self.assertNotIn("requestedVersion", result["shared"][CORE])
        self.assertEqual("verified", result["shared"][CORE]["binding"]["status"])

    def test_identity_trusted_trace_inconsistent_final_choice_reaches_selection_check(self):
        self.replace_trace(f"/shared/{CORE}/10.0.15]", f"/shared/{CORE}/10.0.16]")
        result = self.assert_target_issue("semantic", f"shared.{CORE}.selected",
                                          f"{TARGET_SITE}-framework.log#frameworks.{CORE}.selectedVersion")
        self.assertEqual("verified", result["materials"]["trace"]["status"])
        self.assertEqual("10.0.15", result["shared"][CORE]["loaded"]["version"])
        self.assertNotIn("selected", result["shared"][CORE])
        self.assertEqual("verified", result["shared"][ASPNET]["binding"]["status"])

    def test_identity_trusted_trace_choice_must_agree_with_actual_load(self):
        self.replace_trace(f"/shared/{CORE}/10.0.15", f"/shared/{CORE}/10.0.16")
        self.replace_trace("found version='10.0.15'", "found version='10.0.16'", count=1)
        result = self.assert_target_issue("semantic", f"shared.{CORE}.binding",
                                          f"{TARGET_SITE}-framework.log#frameworks.{CORE}.binding")
        row = result["shared"][CORE]
        self.assertEqual(("10.0.16", "10.0.15", "unverified"),
                         (row["selected"]["version"], row["loaded"]["version"], row["binding"]["status"]))

    def test_identity_trusted_probe_anchor_outside_default_context_reaches_context_check(self):
        self.replace_probe(lambda payload: payload["assemblies"][2].update(isDefaultContext=False))
        result = self.assert_target_issue("semantic", f"shared.{ASPNET}.loaded",
                                          f"{TARGET_SITE}-loaded.json#assemblies.{HOST_ANCHOR}.context")
        self.assertEqual("verified", result["materials"]["probe"]["status"])
        self.assertNotIn("loaded", result["shared"][ASPNET])
        self.assertEqual("verified", result["shared"][CORE]["binding"]["status"])

    def test_identity_trusted_probe_anchor_wrong_runtime_path_reaches_asset_check(self):
        def replace_path(payload):
            assembly = payload["assemblies"][1]
            assembly["path"] = assembly["path"].replace("/10.0.15/", "/10.0.16/")

        self.replace_probe(replace_path)
        result = self.assert_target_issue("semantic", f"shared.{CORE}.loaded",
                                          f"{TARGET_SITE}-loaded.json#assemblies.System.Private.CoreLib.path")
        self.assertEqual("verified", result["materials"]["probe"]["status"])
        self.assertEqual("10.0.15", result["shared"][CORE]["selected"]["version"])
        self.assertNotIn("loaded", result["shared"][CORE])


class R5SharedRuntimeAdvisoryTests(unittest.TestCase):
    REPOS = {
        "runtime": "dotnet/runtime", "aspnetcore": "dotnet/aspnetcore", "sdk": "dotnet/sdk",
        "efcore": "dotnet/efcore", "wpf": "dotnet/wpf", "winforms": "dotnet/winforms",
        "docker": "dotnet/dotnet-docker", "powershell": "PowerShell/PowerShell", "nuget": "NuGet/NuGet.Client",
    }
    PROD_CORE = "Microsoft.NETCore.App.Runtime.osx-arm64"
    PROD_ASPNET = "Microsoft.AspNetCore.App.Runtime.osx-arm64"
    GHSA = "GHSA-1234-5678-9abc"
    ALTERNATIVE = ">= 8.0.0, < 8.1.0 >= 9.0.9, <= 9.0.10"
    PAST = "< 8.0.0"
    FUTURE = "> 9.0.10"
    START = "2026-12-07T06:09:32Z"
    END = "2026-12-07T06:09:33Z"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.materials = Path(temporary.name)
        (self.materials / "deployment/raw").mkdir(parents=True)
        self.index_path = self.materials / "index.json"
        self.index = {"schemaVersion": 1, "window": {"groupBounds": {"deployment": {
            "startedUtc": "2026-12-07T06:09:01Z", "endedUtc": "2026-12-07T06:11:50Z"
        }}}, "sources": {"deployment": {}}, "replayEvidence": {}}
        self.identity = {"status": "verified", "environment": {"buildSdk": {"value": "10.0.404"}}, "entries": {}}
        self.retained = {"entries": {}}
        for label, (_, key, _, _, version) in CASES.items():
            key = f"site-{key}"
            self.identity["entries"][label] = {"entry": key, "status": "verified", "rid": {"value": "osx-arm64"},
                "traceApplication": {"deployment": "framework-dependent"},
                "shared": {name: {"loaded": {"version": version}} for name in (CORE, ASPNET)}}
            self.retained["entries"][key] = {"rid": "osx-arm64", "os": "macOS ARM64", "sdk": "10.0.404",
                "delivery": "framework-dependent", "shared": {CORE: version, ASPNET: version}, "findings": [
                    self.retained_row("runtime", self.PROD_CORE, ">= 8.0.0, < 8.1.0 或 >= 9.0.9, <= 9.0.10",
                                      version, label.startswith("source")),
                    self.retained_row("runtime", self.PROD_CORE, self.PAST, version, False),
                    self.retained_row("runtime", self.PROD_CORE, self.PAST, version, False),
                    self.retained_row("aspnetcore", self.PROD_ASPNET, self.FUTURE, version, label.startswith("target")),
                ]}
        for source in self.REPOS:
            self.write_source(source, [])
        core = self.product(f" {self.PROD_CORE.upper()}\t", self.ALTERNATIVE)
        core_other = self.product(self.PROD_CORE, self.PAST)
        aspcore = self.product(f"\t{self.PROD_ASPNET.lower()} ", self.FUTURE)
        self.write_source("runtime", [
            self.advisory([core, core_other, core_other, self.product("Microsoft.NETCore.App.Runtime.linux-arm64",
                                                                      ">= 0.0.0")], self.description()),
            self.advisory([self.product(self.PROD_CORE, ">= 0.0.0")], withdrawn=self.START),
        ])
        self.write_source("aspnetcore", [self.advisory([aspcore])])
        self.write_retained()

    @classmethod
    def product(cls, name, version_range):
        return {"package": {"name": name, "ecosystem": "nuget"}, "vulnerable_version_range": version_range}

    @classmethod
    def advisory(cls, products, description="", withdrawn=None):
        return {"ghsa_id": cls.GHSA, "withdrawn_at": withdrawn, "description": description, "vulnerabilities": products}

    def description(self, product=PROD_CORE):
        return ("Package name | Affected version | Patched version\n"
                "--- | --- | ---\n"
                f"[{product}](https://example.test) | >= 8.0.0, < 8.1.0 | 8.1.0\n"
                f"{product} | >= 9.0.9, <= 9.0.10 | 9.0.11\n"
                f"{self.PROD_ASPNET} | >= 10.0.0 | 11.0.0\n"
                f"\n{PRIVATE}")

    @classmethod
    def retained_row(cls, source, product, version_range, selected, matched):
        return {"ghsa": cls.GHSA, "source": "dotnet-security-" + source, "package": product,
                "range": version_range, "selectedVersion": selected, "matched": matched,
                "rawThresholdMatched": matched, "origin": "framework-or-sdk"}

    def write_json(self, reference, payload):
        data = json.dumps(payload).encode()
        (self.materials / reference).write_bytes(data)
        return {"path": reference, "bytes": len(data), "sha256": sha256(data).hexdigest()}

    def write_source(self, source, page, *, route=None, header=None, page_finished=None, aggregate=None):
        name = "dotnet-security-" + source
        stem = "deployment/raw/" + name
        response = name + ".page-001.try-1"
        route = route or f"repos/{self.REPOS[source]}/security-advisories?per_page=100"
        page_ref = f"deployment/raw/{response}"
        (self.materials / (page_ref + ".headers")).write_bytes(header or b"HTTP/2 200\r\n\r\n")
        body = self.write_json(page_ref + ".body", page)
        receipt = self.write_json(stem + ".run.json", {
            "started": self.START, "finished": self.END, "complete": True, "pages": 1, "attempts": [{
                "command": ["gh", "api", "--hostname", "github.com", "--method", "GET",
                            "--include", "-H", "Cache-Control: no-cache", route],
                "status": 200, "exit": 0, "started": self.START, "finished": page_finished or self.END,
                "next": None, "accepted": True, "response": response, "bodySha256": body["sha256"],
            }],
        })
        self.index["sources"]["deployment"][name] = {
            "route": route, "receipt": receipt, "payload": self.write_json(stem + ".json", [page] if aggregate is None else aggregate),
            "startedUtc": self.START, "endedUtc": self.END, "nextOverlap": "2026-12-07T06:09:31Z",
            "statuses": [200], "pageRows": [len(page)], "pages": 1, "complete": True, "lastHasNext": False
        }

    def write_retained(self):
        self.index["replayEvidence"]["deployment/analysis.json"] = self.write_json("deployment/analysis.json", self.retained)

    def trust_fixture(self):
        self.index_path.write_text(json.dumps(self.index), encoding="utf-8")
        manifest = "".join(f"{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(self.materials)}\n"
                           for path in sorted((self.materials / "deployment").rglob("*")) if path.is_file())
        (self.materials / "SHA256SUMS").write_text(manifest, encoding="ascii")
        return sha256(manifest.encode()).hexdigest()

    def replay(self, trust=None):
        with patch.object(advisories, "INDEX", self.index_path), patch.object(advisories, "WINDOW_SUMS", trust or self.trust_fixture()):
            with patch.object(advisories, "replay_identity", return_value=self.identity) as replay_identity:
                result = advisories.replay_advisories(self.materials / "site", self.materials)
                replay_identity.assert_called_once_with(self.materials / "site")
                return result

    def test_nine_exact_sources_include_empty_last_pages_and_preserve_range_records(self):
        result = self.replay()
        self.assertEqual("verified", result["status"])
        self.assertNotIn(PRIVATE, json.dumps(result))
        self.assertEqual(set(self.REPOS.values()), {row["repo"] for row in result["sources"].values()})
        for source, repo in self.REPOS.items():
            coverage = result["sources"]["dotnet-security-" + source]
            self.assertEqual(f"repos/{repo}/security-advisories?per_page=100", coverage["route"])
            self.assertEqual((1, 200, False), (len(coverage["pages"]), coverage["pages"][0]["http"], coverage["lastHasNext"]))
            if source not in ("runtime", "aspnetcore"):
                self.assertEqual(0, coverage["advisories"])
        self.assertEqual(1, result["sources"]["dotnet-security-runtime"]["withdrawn"])
        for label, entry in result["entries"].items():
            rows = entry["replay"]["rows"]
            expected = [label.startswith("source"), False, False, label.startswith("target")]
            self.assertEqual((4, 4, 1), (entry["replay"]["rangeRows"], entry["replay"]["evaluatedRows"],
                                         entry["replay"]["totalMatches"]))
            self.assertEqual(expected, [row["matched"] for row in rows])
            self.assertEqual(4, len({row["reference"] for row in rows}))
            self.assertEqual([self.GHSA] * 4, [row["ghsa"] for row in rows])
            self.assertEqual([self.ALTERNATIVE, self.PAST, self.PAST, self.FUTURE], [row["rawRange"] for row in rows])
            self.assertEqual(2, len(rows[0]["descriptionReferences"]))
            self.assertEqual(f" {self.PROD_CORE.upper()}\t", rows[0]["package"])
            self.assertEqual(f"\t{self.PROD_ASPNET.lower()} ", rows[3]["package"])
            self.assertEqual((4, "verified"), (entry["comparison"]["agreedRows"], entry["comparison"]["status"]))

    def test_trusted_sources_reject_wrong_route_unclosed_page_http_time_and_aggregate(self):
        fixtures = [
            ("route", {"route": "repos/dotnet/sdk/security-advisories?per_page=100"}, "run.json", "路由"),
            ("query", {"route": "repos/dotnet/efcore/security-advisories?per_page=99"}, "run.json", "per_page"),
            ("last-page", {"header": b'HTTP/2 200\r\nLink: <https://api.github.com/repos/dotnet/efcore/security-advisories?per_page=100&page=2>; rel="next"\r\n'}, ".headers", "末页"),
            ("http", {"header": b"HTTP/2 500\r\n"}, ".headers", "HTTP 200"),
            ("time", {"page_finished": "2026-12-07T06:09:34Z"}, "run.json", "UTC"),
            ("aggregate", {"aggregate": [[{}]]}, "efcore.json", "聚合件"),
        ]
        for case, changes, reference, diagnostic in fixtures:
            with self.subTest(case=case):
                self.write_source("efcore", [], **changes)
                result = self.replay()
                failure = result["sources"]["dotnet-security-efcore"]["issue"]
                self.assertEqual("semantic", failure["kind"])
                self.assertTrue(failure["reference"].endswith(reference))
                self.assertIn(diagnostic, failure["diagnostic"])
                source_host = result["entries"]["source-host"]
                self.assertEqual((4, 4, None, 1), (source_host["replay"]["rangeRows"], source_host["replay"]["evaluatedRows"],
                                                      source_host["replay"]["totalMatches"], source_host["replay"]["observedMatches"]))
                self.assertEqual((4, "unverified"), (source_host["comparison"]["agreedRows"], source_host["comparison"]["status"]))

    def test_version_boundaries_and_prerelease_comparisons(self):
        cases = [
            ("inclusive", ">= 9.0.0, < =9.0.10", "9.0.10", True),
            ("exclusive-upper", ">= 9.0.0, < 9.0.10", "9.0.10", False),
            ("exclusive-lower", "> 9.0.10", "9.0.10", False),
            ("inclusive-lower", ">= 9.0.10", "9.0.10", True),
            ("empty", ">= 9.0.0, < 9.0.0", "9.0.0", False),
            ("numeric-prerelease", "> 9.0.0-preview.9, < 9.0.0", "9.0.0-preview.10", True),
            ("stable-after-preview", "< 9.0.0", "9.0.0-rc.1", True),
            ("numeric-before-alpha", ">= 9.0.0-0, < 9.0.0-preview.1", "9.0.0-1", True),
            ("different-stable-patch", "= 9.0.0-preview.2.24128.4", "9.0.0", False),
            ("explicit-equality", "= 9.0.0-preview.2.24128.4", "9.0.0-preview.2.24128.4", True),
            ("bare-equality", "9.0.0-rc.1", "9.0.0-rc.1", True),
        ]
        for case, raw, version, expected in cases:
            with self.subTest(case=case):
                expressions, parsed, references = advisories.explain_range(raw, "", self.PROD_CORE.lower())
                self.assertEqual(([raw], []), (expressions, references))
                self.assertEqual(1, len(parsed))
                key = advisories.version_key(version)
                self.assertIs(expected, all(op(key, boundary) for op, boundary in parsed[0]))

    def test_non_product_body_table_and_unsupported_range_are_pending(self):
        self.write_source("runtime", [self.advisory(
            [self.product(self.PROD_CORE, self.ALTERNATIVE), self.product(self.PROD_CORE, "9.x"),
             self.product(self.PROD_CORE, self.PAST)], self.description(self.PROD_ASPNET))])
        result = self.replay()
        entry = result["entries"]["source-host"]
        self.assertEqual([None, None, False, False], [row["matched"] for row in entry["replay"]["rows"]])
        self.assertEqual((2, "unverified", None), (entry["replay"]["evaluatedRows"], entry["replay"]["status"],
                                                    entry["replay"]["totalMatches"]))
        self.assertEqual(["range", "range"], [item["stage"] for item in result["issues"]])
        self.assertEqual("verified", entry["replay"]["bySource"]["dotnet-security-aspnetcore"]["status"])

    def test_missing_one_verified_identity_keeps_three_independent_entries(self):
        self.identity["entries"]["target-host"]["status"] = "unverified"
        result = self.replay()
        self.assertEqual("unverified", result["status"])
        affected = result["entries"]["target-host"]
        self.assertEqual((4, 0, None), (affected["replay"]["rangeRows"], affected["replay"]["evaluatedRows"],
                                         affected["replay"]["totalMatches"]))
        self.assertEqual([None] * 4, [row["selectedVersion"] for row in affected["replay"]["rows"]])
        self.assertEqual(("unverified", 4), (affected["comparison"]["status"], affected["comparison"]["retainedRows"]))
        for label in ("source-host", "source-migrator", "target-migrator"):
            self.assertEqual("verified", result["entries"][label]["comparison"]["status"])

    def test_trusted_retained_identity_and_range_product_version_match_and_multiplicity(self):
        key = "site-net9.0-Web.Host"
        originals = json.dumps(self.retained)
        cases = [
            ("scope", lambda item: item.update(rid="linux-arm64"), None),
            ("range", lambda item: item["findings"][0].update(range="< 8.0.0"), (1, 1)),
            ("product", lambda item: item["findings"][0].update(package=self.PROD_ASPNET), (1, 1)),
            ("selected", lambda item: item["findings"][0].update(selectedVersion="9.0.9"), (1, 1)),
            ("match", lambda item: item["findings"][0].update(matched=False, rawThresholdMatched=False), (1, 1)),
            ("duplicate", lambda item: item["findings"].pop(2), (1, 0)),
            ("doubled", lambda item: item["findings"].extend([item["findings"][2]] * 2), (0, 2)),
        ]
        for case, change, counts in cases:
            with self.subTest(case=case):
                self.retained = json.loads(originals)
                change(self.retained["entries"][key])
                self.write_retained()
                result = self.replay()
                self.assertEqual("unverified", result["status"])
                self.assertEqual("verified", result["retainedAnalysis"]["status"])
                affected = result["entries"]["source-host"]
                self.assertEqual(1, affected["replay"]["totalMatches"])
                comparison = affected["comparison"]
                self.assertEqual("semantic", comparison["issue"]["kind"])
                self.assertTrue(comparison["reference"].endswith(key))
                self.assertEqual("verified", result["entries"]["source-migrator"]["comparison"]["status"])
                if counts is not None:
                    self.assertEqual(counts, tuple(sum(row["count"] for row in comparison[field])
                                                   for field in ("replayOnly", "retainedOnly")))

    def test_retained_bytes_changed_or_missing_keep_all_independent_replays(self):
        trust = self.trust_fixture()
        path = self.materials / "deployment/analysis.json"
        for case in ("changed", "missing"):
            with self.subTest(case=case):
                if case == "changed":
                    path.write_bytes(path.read_bytes() + b"\n")
                else:
                    path.unlink()
                result = self.replay(trust)
                self.assertEqual("unverified", result["status"])
                self.assertEqual("digest" if case == "changed" else "missing", result["retainedAnalysis"]["issue"]["kind"])
                self.assertEqual([1] * 4, [entry["replay"]["totalMatches"] for entry in result["entries"].values()])
                self.assertEqual(["unverified"] * 4, [entry["comparison"]["status"] for entry in result["entries"].values()])

    def test_one_missing_original_page_keeps_verified_products_from_other_repositories(self):
        trust = self.trust_fixture()
        path = self.materials / "deployment/raw/dotnet-security-runtime.page-001.try-1.body"
        path.unlink()
        result = self.replay(trust)
        issue = result["sources"]["dotnet-security-runtime"]["issue"]
        self.assertEqual(("missing", str(path.relative_to(self.materials))), (issue["kind"], issue["reference"]))
        for label, entry in result["entries"].items():
            self.assertEqual((1, 1, None), (entry["replay"]["rangeRows"], entry["replay"]["evaluatedRows"],
                                             entry["replay"]["totalMatches"]))
            self.assertEqual(int(label.startswith("target")), entry["replay"]["observedMatches"])
            self.assertEqual((4, 1, "unverified"), (entry["comparison"]["retainedRows"], entry["comparison"]["agreedRows"],
                                                     entry["comparison"]["status"]))


if __name__ == "__main__":
    unittest.main()
