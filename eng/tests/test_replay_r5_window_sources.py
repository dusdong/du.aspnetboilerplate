from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


VERIFIER = Path(__file__).resolve().parents[1] / "replay_r5_window_sources.py"
API = "https://api.github.com/"
ABP = "aspnetboilerplate/aspnetboilerplate"
MAPPER = "LuckyPennySoftware/AutoMapper"
COLLECTION = "AutoMapper/AutoMapper.Collection"
DEV = "745e79287802f9f6ad30ec5b462ce2b935fd03f1"
BRANCHES = (
    ("abp", ABP, "dev", DEV),
    ("abp", ABP, "master", "30ab93abccf6b69475bd834e41c8291637f040c9"),
    ("am", MAPPER, "main", "6fb123e235695267d63355a5871773c206db200b"),
    ("am", MAPPER, "release/15.x", "c73acdd92eb1b57a4a152ed678bea68321aac895"),
    ("am", MAPPER, "release/16.x", "c121622bb1644728ea50e8f35ff1488145db187a"),
    ("collection", COLLECTION, "master", "5301edbc689a9696bdd7c396452669434e75989a"),
)
MAIN = "repos/dusdong/du.aspnetboilerplate"
SINCE = "2026-12-06T01:40:13Z"
FEEDBACK_START = "2026-12-07T06:12:22Z"
FEEDBACK_OVERLAP = "2026-12-07T06:12:21Z"
UPSTREAM_START = "2026-12-07T06:05:02Z"
UPSTREAM_END = "2026-12-07T06:05:03Z"
COMPARE_STEM = "upstream/raw/abp-compare-dev.page-001.try-1"
COMMENTS_STEM = "feedback/raw/comments.page-001.try-1"
HISTORICAL_REQUEST = ["gh", "api", "--hostname", "github.com", "--method", "GET", "--include", "-H",
                      "Cache-Control: no-cache"]
FIXTURE_ENTRY = """
from pathlib import Path
import runpy
import sys
verifier, index, manifest, *args = sys.argv[1:]
main = runpy.run_path(verifier)["main"]
main.__globals__.update(INDEX=Path(index), WINDOW_SUMS=manifest)
sys.argv = [verifier, *args]
raise SystemExit(main())
"""


def save_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def identify(path, root):
    data = path.read_bytes()
    return {"path": path.relative_to(root).as_posix(), "bytes": len(data), "sha256": sha256(data).hexdigest()}


class WindowSourcesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.materials = self.root / "window"
        self.index_path = self.root / "window-index.json"
        self.baseline_path = self.root / "upstream-delta.json"
        self.index = {
            "schemaVersion": 1,
            "window": {"groupBounds": {
                "upstream": {"startedUtc": UPSTREAM_START, "endedUtc": UPSTREAM_END},
                "feedback": {"startedUtc": FEEDBACK_START, "endedUtc": "2026-12-07T06:12:24Z"},
            }},
            "sources": {"upstream": {}, "feedback": {}},
            "upstreamOverview": {"repos": {}},
            "watermarks": {},
        }
        baseline = {"repositories": {}}
        for key, repo, branch, commit in BRANCHES:
            source = baseline["repositories"].setdefault(key, {"canonical": repo, "branches": {}})
            source["branches"][branch] = {"nextStart": commit}
            self.add_branch(key, repo, branch, commit)
        for label, route, watermark, end in (
            ("issues", f"{MAIN}/issues", "mainIssues", "2026-12-07T06:12:23Z"),
            ("comments", f"{MAIN}/issues/comments", "mainComments", "2026-12-07T06:12:24Z"),
        ):
            query = f"sort=updated&direction=asc&since={SINCE}&per_page=100"
            if label == "issues":
                query = "state=all&" + query
            self.add_endpoint("feedback", label, f"{route}?{query}", [], FEEDBACK_START, end, FEEDBACK_OVERLAP)
            self.index["watermarks"][watermark] = {"previous": SINCE, "next": FEEDBACK_OVERLAP}
        save_json(self.baseline_path, baseline)
        self.baseline_digest = sha256(self.baseline_path.read_bytes()).hexdigest()
        self.manifest_digest = self.seal_manifest()

    def add_branch(self, key, repo, branch, commit):
        base = f"repos/{repo}"
        suffix = branch.replace("/", "-")
        ref, compare = f"{key}-branch-{suffix}", f"{key}-compare-{suffix}"
        fixed_compare = f"{base}/compare/{commit}...{commit}"
        commit_obj = {"sha": commit, "url": f"{API}{base}/commits/{commit}"}
        sources = (
            (ref, f"{base}/git/ref/heads/{branch}", {
                "url": f"{API}{base}/git/refs/heads/{branch}", "ref": f"refs/heads/{branch}",
                "object": {"sha": commit, "type": "commit", "url": f"{API}{base}/git/commits/{commit}"},
            }),
            (f"{key}-commit-{commit}", f"{base}/commits/{commit}", commit_obj),
            (compare, fixed_compare + "?per_page=100", {
                "url": API + fixed_compare, "status": "identical", "base_commit": commit_obj,
                "merge_base_commit": commit_obj, "ahead_by": 0, "behind_by": 0, "total_commits": 0,
                "commits": [], "files": [],
            }),
        )
        for label, route, body in sources:
            self.add_endpoint("upstream", label, route, body, UPSTREAM_START, UPSTREAM_END, "2026-12-07T06:05:01Z")
        entry = self.index["upstreamOverview"]["repos"].setdefault(key, {"repository": repo, "branches": {}})
        entry["branches"][branch] = {"before": commit, "after": commit, "ref": ref, "compare": compare,
                                     "status": "identical", "ahead": 0, "behind": 0, "commits": 0, "fileCount": 0}

    def add_endpoint(self, group, label, route, body, start, end, overlap):
        directory = self.materials / group / "raw"
        directory.mkdir(parents=True, exist_ok=True)
        response = f"{label}.page-001.try-1"
        raw, headers = directory / f"{response}.body", directory / f"{response}.headers"
        payload, receipt = directory / f"{label}.json", directory / f"{label}.run.json"
        save_json(raw, body)
        headers.write_text("HTTP/2.0 200 OK\n", encoding="ascii")
        save_json(payload, [body])
        save_json(receipt, {"started": start, "finished": end, "pages": 1, "complete": True, "attempts": [{
            "accepted": True, "started": start, "finished": end, "exit": 0, "status": 200,
            "command": [*HISTORICAL_REQUEST, route], "response": response, "next": None,
            "bodySha256": sha256(raw.read_bytes()).hexdigest(),
        }]})
        self.index["sources"][group][label] = {"route": route, "startedUtc": start, "endedUtc": end,
            "complete": True, "lastHasNext": False, "pages": 1, "pageRows": [len(body) if isinstance(body, list) else 1],
            "statuses": [200], "nextOverlap": overlap, "payload": identify(payload, self.materials),
            "receipt": identify(receipt, self.materials)}

    def seal_manifest(self):
        manifest = self.materials / "SHA256SUMS"
        entries = [identify(path, self.materials) for path in sorted(self.materials.glob("*/raw/*"))]
        manifest.write_text("".join(f"{entry['sha256']}  {entry['path']}\n" for entry in entries), encoding="ascii")
        return sha256(manifest.read_bytes()).hexdigest()

    def replace_request(self, group, label, change):
        record = self.index["sources"][group][label]
        receipt = self.materials / record["receipt"]["path"]
        value = json.loads(receipt.read_bytes())
        attempt = value["attempts"][0]
        attempt["command"] = change(attempt["command"])
        save_json(receipt, value)
        record["route"], record["receipt"] = attempt["command"][-1], identify(receipt, self.materials)
        self.manifest_digest = self.seal_manifest()

    def run_replay(self, expected):
        save_json(self.index_path, self.index)
        result = subprocess.run([sys.executable, "-I", "-B", "-c", FIXTURE_ENTRY, str(VERIFIER), str(self.index_path),
                                 self.manifest_digest, "--window-materials", str(self.materials), "--upstream-baseline",
                                 str(self.baseline_path), "--baseline-sha256", self.baseline_digest],
                                cwd=self.root, text=True, capture_output=True)
        self.assertEqual(result.returncode, expected, (result.stdout, result.stderr))
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual(report["complete"], expected == 0)
        return report

    def assert_single_failure(self, scope, identity, kind, reference, diagnostic):
        report = self.run_replay(1)
        self.assertEqual((len(report["branches"]), len(report["feedback"])), (6, 2))
        failures = [item for item in report["branches"] + report["feedback"] if item["status"] != "verified"]
        self.assertEqual(len(failures), 1)
        failure = failures[0]
        self.assertIn(failure, report[scope])
        self.assertTrue(identity.items() <= failure.items())
        self.assertEqual((failure["kind"], failure["reference"], failure["diagnostic"], failure["custodian"]),
                         (kind, reference, diagnostic, "12 月 7 日维护窗口材料保管人"))
        return report

    def test_complete_six_branches_and_two_independent_empty_feedback_routes(self):
        report = self.run_replay(0)
        self.assertEqual([(row["repository"], row["branch"], row["fromSha"], row["toSha"], row["comparison"],
                           row["newCommits"]) for row in report["branches"]],
                         [(repo, branch, sha, sha, "identical", 0) for _, repo, branch, sha in BRANCHES])
        for row in report["branches"]:
            self.assertEqual(set(row["endpoints"]), {"ref", "commit", "compare"})
            for endpoint in row["endpoints"].values():
                self.assertEqual((endpoint["startedUtc"], endpoint["endedUtc"]), (UPSTREAM_START, UPSTREAM_END))
                self.assertEqual([(page["http"], page["hasNext"]) for page in endpoint["pages"]], [(200, False)])
        self.assertEqual([(row["source"], row["route"], row["rows"], row["endpoint"]["endedUtc"])
                          for row in report["feedback"]],
                         [("issues", f"{MAIN}/issues", 0, "2026-12-07T06:12:23Z"),
                          ("comments", f"{MAIN}/issues/comments", 0, "2026-12-07T06:12:24Z")])
        for row in report["feedback"]:
            endpoint = row["endpoint"]
            self.assertEqual((endpoint["client"], endpoint["host"], endpoint["method"]), ("gh api", "github.com", "GET"))
            self.assertEqual((endpoint["startedUtc"], endpoint["nextOverlapUtc"]), (FEEDBACK_START, FEEDBACK_OVERLAP))
            self.assertEqual([(page["http"], page["hasNext"]) for page in endpoint["pages"]], [(200, False)])
            self.assertEqual(row["query"]["since"], SINCE)

    def test_missing_compare_body_preserves_other_results(self):
        reference = COMPARE_STEM + ".body"
        (self.materials / reference).unlink()
        self.assert_single_failure("branches", {"repository": ABP, "branch": "dev"}, "missing", reference, "缺少原件")

    def test_wrong_fixed_sha_with_consistent_digests_is_semantic_failure(self):
        self.replace_request("upstream", "abp-compare-dev",
                             lambda command: [*command[:-1], command[-1].replace(DEV, "f" * 40, 1)])
        self.assert_single_failure("branches", {"repository": ABP, "branch": "dev"}, "semantic",
                                   "upstream/raw/abp-compare-dev.run.json", "Compare 请求固定起止 SHA 不符")

    def test_wrong_issues_state_with_consistent_digests_keeps_comments_verified(self):
        self.replace_request("feedback", "issues",
                             lambda command: [*command[:-1], command[-1].replace("state=all", "state=open")])
        report = self.assert_single_failure("feedback", {"source": "issues"}, "semantic", "feedback/raw/issues.run.json",
                                            "查询参数 state 不符")
        self.assertEqual(report["feedback"][1]["status"], "verified")

    def test_wrong_issues_client_with_consistent_digests_keeps_comments_verified(self):
        self.replace_request("feedback", "issues", lambda command: ["alternate-client", *command[1:]])
        self.assert_single_failure("feedback", {"source": "issues"}, "semantic", "feedback/raw/issues.run.json",
                                   "原请求客户端须为 gh api")

    def test_wrong_issues_host_with_consistent_digests_keeps_comments_verified(self):
        self.replace_request("feedback", "issues", lambda command: [*command[:3], "elsewhere.invalid", *command[4:]])
        self.assert_single_failure("feedback", {"source": "issues"}, "semantic", "feedback/raw/issues.run.json",
                                   "原请求主机须为 github.com")

    def test_wrong_issues_method_with_consistent_digests_keeps_comments_verified(self):
        self.replace_request("feedback", "issues", lambda command: [*command[:5], "POST", *command[6:]])
        self.assert_single_failure("feedback", {"source": "issues"}, "semantic", "feedback/raw/issues.run.json",
                                   "原请求方法须为 GET")

    def test_issues_override_option_with_consistent_digests_is_rejected(self):
        self.replace_request("feedback", "issues", lambda command: [*command[:-1], "-X", "POST", command[-1]])
        self.assert_single_failure("feedback", {"source": "issues"}, "semantic", "feedback/raw/issues.run.json",
                                   "原请求选项与历史采集命令不符")

    def test_comments_next_link_with_consistent_digests_keeps_issues_verified(self):
        reference = COMMENTS_STEM + ".headers"
        path = self.materials / reference
        path.write_text(f'HTTP/2.0 200 OK\nLink: <{API}{MAIN}/issues/comments?page=2>; rel="next"\n', encoding="ascii")
        self.manifest_digest = self.seal_manifest()
        report = self.assert_single_failure("feedback", {"source": "comments"}, "semantic", reference,
                                            "末页页链未闭合，原页头仍有下一页")
        self.assertEqual(report["feedback"][0]["status"], "verified")

    def test_missing_comments_receipt_keeps_issues_verified(self):
        reference = "feedback/raw/comments.run.json"
        (self.materials / reference).unlink()
        report = self.assert_single_failure("feedback", {"source": "comments"}, "missing", reference, "缺少原件")
        issues = report["feedback"][0]
        self.assertEqual((issues["status"], issues["rows"], issues["endpoint"]["nextOverlapUtc"]),
                         ("verified", 0, FEEDBACK_OVERLAP))

    def test_changed_receipt_without_resealing_is_digest_failure(self):
        reference = "feedback/raw/issues.run.json"
        path = self.materials / reference
        path.write_bytes(path.read_bytes().replace(b"state=all", b"state=open"))
        self.assert_single_failure("feedback", {"source": "issues"}, "digest", reference, "SHA-256 不符")

    def test_changed_body_without_resealing_is_digest_failure(self):
        reference = COMPARE_STEM + ".body"
        path = self.materials / reference
        path.write_bytes(path.read_bytes() + b"\n")
        self.assert_single_failure("branches", {"repository": ABP, "branch": "dev"}, "digest", reference, "SHA-256 不符")

    def test_missing_baseline_preserves_both_feedback_routes(self):
        self.baseline_path.unlink()
        report = self.run_replay(1)
        self.assertEqual([(row["kind"], row["reference"], row["custodian"]) for row in report["branches"]],
                         [("missing", "upstream-delta.json", "12 月 6 日维护审查 B 批材料保管人")] * 6)
        self.assertEqual([row["status"] for row in report["feedback"]], ["verified", "verified"])


if __name__ == "__main__":
    unittest.main()
