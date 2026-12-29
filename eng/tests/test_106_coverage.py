"""离线核对 15–52 的准备范围。直接运行时只读取独立固定的整线候选报告。"""

import argparse
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest

ENG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENG))
try:
    import consume_106_ready as ready
    import publish_106_stable as stable
    import stable_106_acceptance as gate
    from verify import VerificationError, require, sha256
finally:
    del sys.path[0]

DOCS = ENG.parent / "docs/maintenance"
ENDS = (20, 28, 38, 50, 52)
# 只定位调用和断言。共享数据库、HTTP 等场景不能拆成独立运行结果。
ASSERTIONS = {
    15: ('(int)value == 42', 'storage.Values.Count == 0'),
    17: ('new AjaxResponse<string>', 'response.GetProperty("success").GetBoolean()'),
    19: ('new Tenant { Id = id', 'db.Tenants.Count() == 2'),
    21: ('cfg.AddCollectionMappers()', 'list.Single(x => x.Id == 2) != target', 'list.Any(x => x.Id == 99)'),
    23: ('host.UseUnitOfWork(', 'state == "active"'),
    25: ('ReferenceEquals(view, adapter.Map(', 'ProjectTo<View>(config).ToQueryString()', '!sql.Contains("OFFSET ")'),
    27: ('tx.Rollback()', 'seen.SequenceEqual([1, 2])'),
    29: ('LdapSettingNames.IsEnabled).DefaultValue == "false"',),
    31: ('user.NormalizedUserName == "READER"', 'permission.IsGranted == (id == 1)'),
    33: ('DecimalExtension.Round(1.235m, 2)', 'rounded == 1.24m'),
    35: ('KeepChildNodes = keep', 'dto.Raw != Content.Input'),
    37: ('Abp.Serilog.AbpSerilogMiddleware', 'output.SequenceEqual(["INFO probe", "INFO HttpRequestCompleted"])'),
    39: ('session.Tenant == id', '!db.Users.Any() && db.Users.IgnoreQueryFilters().Count() == 2'),
    41: ('new(Guid.NewGuid()) { ClientId = "local" }', 'Single().ClientId == "local"'),
    43: ('["code_challenge_method"] = "S256"', 'Contains(Destinations.AccessToken)', 'access != next'),
    45: ('Check(!table.IsIdentitySet', 'table.IsIdentitySet && !table.IsIdentity'),
    47: ('bound == new DateTime(2026, 12, 26)',),
    49: ('builder.ConfigureOpenIddict()', 'db.Set<OpenIddictApplication>().Single().ClientId == "local"'),
    51: ('InfrastructureSettingName.User.PageSize', 'pageSize == "20"'),
}


def inputs():
    return ((DOCS / "106-standard-batch-plan.md").read_text(),
            (DOCS / "106-next-release-preparation.md").read_text(),
            ready.probe_source() + "\n" + (ENG / "ready-106/Scenarios.cs").read_text())


def coverage(plan, guide, source):
    groups = re.findall(r"^\| (C\d+) 到 (\d+) \| (.+?) \|$", guide, re.M)
    members = [(g, int(end), re.findall(r"(?:^|。)(\d+) ", line)) for g, end, line in groups]
    expected = [(f"C{i}", end, list(map(str, range(start + 1, end, 2))))
                for i, (start, end) in enumerate(zip((14, *ENDS[:-1]), ENDS), 1)]
    require(members == expected, "分组缺件、重复或错位")
    rows = re.findall(r"^\| (\d+)–(\d+) \| `([^`]+)` \| (\S+) \| (\S+) \|", plan, re.M)
    rows = [row for row in rows if int(row[0]) >= 15]
    require([int(row[0]) for row in rows] == list(range(15, 53, 2)), "逐件对照不连续")
    items = list(stable.Release().items.values())
    numbers = {row["id"]: str(row["sequence"]) for row in items[::2]}
    numbers[ready.ENGINE] = "复用引擎"
    for first, last, name, version, direct in rows:
        n = int(first)
        main, symbol = items[n - 1:n + 1]
        for row, seq, kind in ((main, n, "nupkg"), (symbol, n + 1, "snupkg")):
            require((row["sequence"], row["id"], row["version"], row["kind"]) == (seq, name, version, kind),
                    f"{seq} 身份漂移")
        require(int(last) == n + 1 and symbol["dependencies"] == {name: f"[{version}]"}, f"{n} 符号错绑")
        require(sorted(direct.split("、")) == sorted(numbers[k] for k in main["dependencies"]), f"{n} 前置漂移")
        require(ASSERTIONS.get(n) and all(token in source for token in ASSERTIONS[n]), f"{n} 缺场景断言")
    return items[14::2]


def candidate(report, mains):
    require(report["scope"] == "local" and report["schema"] == "local-consumption-106/v1"
            and report["limits"] == ready.LIMITS, "仅核本地整线候选")
    data = report["inputs"]
    require(data["baseline"] == ready.FINAL_MANIFEST_SHA and data["revision"] == ready.REVISION
            and data["lock"] == ready.LOCK and data["drivers"] == ready.TEST_INPUTS
            and data["project"]["Scenarios.cs"] == sha256(ENG / "ready-106/Scenarios.cs")
            and data["project"]["Probe.cs"] == ready.digest(ready.probe_source().encode()).hexdigest(),
            "候选版本或探针不符")
    steps = report["steps"]
    require(steps.keys() == {"sdk", "restore", "build", "run"}
            and all(type(s["exitCode"]) is int and s["exitCode"] == 0 for s in steps.values()), "消费步骤未成功")
    ready.check_behavior(report["behavior"])
    graph = report["graph"]
    require(ready.digest(ready.canonical(graph).encode()).hexdigest() == ready.GRAPH_SHA256
            and report["controlledEdges"] == 40, "候选还原图漂移")
    packages = stable.Release().packages
    gaps = []
    for main in mains:
        name, version = main["id"], main["version"]
        node = graph[f"{name}/{version}"]
        loaded = report["packages"].get(name, {})
        dll = packages[name]["dll"]
        require(node["source"] == "feed" and node["sha256"] == main["sha256"]
                and {k: v for k, v in node["dependencies"].items() if ready.controlled(k)} == main["dependencies"],
                f"{name} 候选前置或归档不符")
        require(loaded.get("natural") is True and loaded["context"] == "Default" and loaded["version"] == version
                and loaded["sha256"] == main["sha256"] and loaded["asset"] == dll["path"]
                and loaded["dllSha256"] == dll["sha256"], f"{name} 缺候选实载")
        n = main["sequence"]
        gaps.append(dict(main=n, symbols=n + 1, id=name, version=version, dependencies=main["dependencies"],
                         missing=["signedPackage", "coldConsumption", "servicePdb", "remoteSource", "independentClose"]))
    return dict(scope="local", pairs=len(mains), gaps=gaps,
                reviewCandidate=None, actionsAllowed=False)


class CoverageTests(unittest.TestCase):
    def test_pairs_and_edges(self):
        mains = coverage(*inputs())
        self.assertEqual(len(mains), 19)
        self.assertEqual(sum(len(m["dependencies"]) for m in mains), 34)
        self.assertEqual(sum(len(m["dependencies"]) > 1 for m in mains), 10)

    def test_gaps_and_misgrouping(self):
        plan, guide, source = inputs()
        for bad in (guide.replace("17 AjaxResponse", "AjaxResponse"), guide.replace("C2 到 28", "C3 到 28"),
                    guide.replace("19 租户", "21 租户").replace("21 集合", "19 集合")):
            with self.assertRaisesRegex(VerificationError, "分组"):
                coverage(plan, bad, source)
        with self.assertRaisesRegex(VerificationError, "不连续"):
            coverage(plan.replace("51–52", "51"), guide, source)
        with self.assertRaisesRegex(VerificationError, "51 前置漂移"):
            coverage(plan.replace("23、27、33、45", "23、27、33、43"), guide, source)
        with self.assertRaisesRegex(VerificationError, "21 前置漂移"):
            coverage(plan.replace("复用引擎", "1"), guide, source)

    def test_missing_assertion(self):
        plan, guide, source = inputs()
        for n, tokens in ASSERTIONS.items():
            with self.subTest(sequence=n), self.assertRaisesRegex(VerificationError, "缺场景断言"):
                coverage(plan, guide, source.replace(tokens[-1], ""))

    def test_local_report_cannot_be_relabelled_or_used_for_prerequisite(self):
        local = dict(schema="local-consumption-106/v1", scope="local", limits=ready.LIMITS)
        with self.assertRaisesRegex(VerificationError, "仅核本地整线候选"):
            candidate(local | dict(scope="public"), coverage(*inputs()))
        for n in range(15, 53):
            with self.subTest(sequence=n), self.assertRaisesRegex(VerificationError, "未定义后续件验收规则"):
                gate.prerequisite(None, n, local)

    def test_verified_prefix_does_not_close_items(self):
        # 只给旧汇总函数模拟事实，不构造新账。先以范围内的第 10 件验证反例确由缺关闭触发。
        book = SimpleNamespace(release=stable.Release(), complete_prefix=lambda: True)
        for n in (10, *range(14, 53)):
            book.verified_prefix = lambda: n
            verified = dict(status="verified")
            row = dict(sequence=n, report=verified, consumption=verified, close=dict(status="missing"), missing=["close"])
            result = gate.assess(book, {str(n): row})
            self.assertEqual(result["firstUnclosed"]["sequence"], n)
            self.assertIsNone(result["reviewCandidate"])
            self.assertFalse(result["complete"])
            row.update(close=verified, missing=[])
            review = gate.assess(book, {str(n): row})["reviewCandidate"]
            self.assertEqual(review["sequence"] if review else None, 11 if n == 10 else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        result = candidate(stable.load(args.report, args.sha256), coverage(*inputs()))
    except (VerificationError, OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        reason = str(error) if isinstance(error, VerificationError) else type(error).__name__
        parser.exit(1, f"候选报告核对失败 ({reason})\n")
    print(ready.canonical(result))
