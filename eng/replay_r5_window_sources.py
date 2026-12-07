#!/usr/bin/env python3
"""离线复核 2026-12-07 人工窗口的六分支与两路反馈。"""

import argparse
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit


INDEX = Path(__file__).resolve().parents[1] / "docs/maintenance/r5-manual-window-2026-12-07-evidence.json"
# 摘要由 12 月 7 日公开回执登记，六条 SHA 来自 12 月 6 日公开分支表。
WINDOW_SUMS = "66b0d2a89d4560f10e184d2ab945f4a89d0d52142d13ff7f7da8ae0e5ec1e76d"
BRANCHES = {
    "abp": ("aspnetboilerplate/aspnetboilerplate", {
        "dev": "745e79287802f9f6ad30ec5b462ce2b935fd03f1",
        "master": "30ab93abccf6b69475bd834e41c8291637f040c9",
    }),
    "am": ("LuckyPennySoftware/AutoMapper", {
        "main": "6fb123e235695267d63355a5871773c206db200b",
        "release/15.x": "c73acdd92eb1b57a4a152ed678bea68321aac895",
        "release/16.x": "c121622bb1644728ea50e8f35ff1488145db187a",
    }),
    "collection": ("AutoMapper/AutoMapper.Collection", {
        "master": "5301edbc689a9696bdd7c396452669434e75989a",
    }),
}
MAIN = "dusdong/du.aspnetboilerplate"
SINCE = "2026-12-06T01:40:13Z"
FEEDBACK_START = "2026-12-07T06:12:22Z"
FEEDBACK = {
    "issues": (f"repos/{MAIN}/issues", "mainIssues", "2026-12-07T06:12:23Z"),
    "comments": (f"repos/{MAIN}/issues/comments", "mainComments", "2026-12-07T06:12:24Z"),
}
WINDOW_CUSTODIAN = "12 月 7 日维护窗口材料保管人"
BASELINE_CUSTODIAN = "12 月 6 日维护审查 B 批材料保管人"
API = "https://api.github.com/"
REQUEST_HOST = "github.com"
REQUEST_METHOD = "GET"


class ReplayError(ValueError):
    def __init__(self, kind, reference, message):
        super().__init__(message)
        self.kind = kind
        self.reference = reference


def require(condition, reference, message):
    if not condition:
        raise ReplayError("semantic", reference, message)


def read_bytes(path, reference, digest=None, size=None):
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise ReplayError("missing", reference, "缺少原件") from None
    except OSError:
        raise ReplayError("unreadable", reference, "无法读取原件") from None
    if digest is not None and sha256(data).hexdigest() != digest:
        raise ReplayError("digest", reference, "SHA-256 不符")
    if size is not None and len(data) != size:
        raise ReplayError("digest", reference, "字节数不符")
    return data


def read_json(data, reference):
    try:
        return json.loads(data)
    except ValueError:
        raise ReplayError("semantic", reference, "JSON 格式无效") from None


def utc(value, reference):
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        raise ReplayError("semantic", reference, "请求时间须为 UTC 秒值") from None


def overlap(start, reference):
    return (utc(start, reference) - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def request_route(command, reference):
    require(isinstance(command, list) and command[:2] == ["gh", "api"],
            reference, "原请求客户端须为 gh api")
    require(command[2:4] == ["--hostname", REQUEST_HOST], reference, "原请求主机须为 github.com")
    require(command[4:6] == ["--method", REQUEST_METHOD], reference, "原请求方法须为 GET")
    # 采集器使用固定参数，其他选项可能改变实际请求。
    require(command[6:-1] == ["--include", "-H", "Cache-Control: no-cache"],
            reference, "原请求选项与历史采集命令不符")
    return command[-1]


def route_parts(route, reference):
    require(isinstance(route, str), reference, "请求路由格式无效")
    try:
        parts = urlsplit(route)
        query = parse_qs(parts.query, keep_blank_values=True, strict_parsing=True)
    except (TypeError, ValueError):
        raise ReplayError("semantic", reference, "请求路由或查询格式无效") from None
    require(not parts.scheme and not parts.netloc and not parts.fragment,
            reference, "请求须为 GitHub 相对 API 路由")
    return parts.path, query


def check_route(route, path, query, reference):
    actual_path, actual_query = route_parts(route, reference)
    if "/compare/" in path and actual_path.rsplit("/", 1)[0] == path.rsplit("/", 1)[0]:
        require(actual_path == path, reference, "Compare 请求固定起止 SHA 不符")
    require(actual_path == path, reference, "请求 API 路由或仓库归属不符")
    for name, expected in query.items():
        require(actual_query.get(name) == [expected], reference, f"查询参数 {name} 不符")
    require(actual_query.keys() == query.keys(), reference, "含有未登记的查询参数")


def header_next(data, reference):
    lines = data.decode("latin-1").splitlines()
    require(lines and re.fullmatch(r"HTTP/\S+ 200(?: .*)?", lines[0]),
            reference, "原页头未返回 HTTP 200")
    next_routes = []
    for line in lines[1:]:
        name, _, value = line.partition(":")
        if name.lower() != "link":
            continue
        for link in re.split(r",\s*(?=<)", value.strip()):
            part = re.fullmatch(r'<([^>]+)>;\s*rel="([^"]+)"', link, re.IGNORECASE)
            require(part is not None, reference, "原页头 Link 格式无效")
            if "next" in part[2].lower().split():
                require(part[1].startswith(API), reference, "下一页不属于 GitHub API")
                next_routes.append(part[1])
    require(len(next_routes) <= 1, reference, "原页头含多个下一页")
    return next_routes[0] if next_routes else None


class WindowEvidence:
    def __init__(self, materials, index, manifest_sha256):
        self.materials = materials
        self.index = index
        manifest = read_bytes(materials / "SHA256SUMS", "SHA256SUMS", manifest_sha256)
        self.hashes = {}
        try:
            lines = manifest.decode("utf-8").splitlines()
        except UnicodeError:
            raise ReplayError("semantic", "SHA256SUMS", "清单编码无效") from None
        for line in lines:
            entry = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line)
            require(entry and entry[2] not in self.hashes, "SHA256SUMS", "清单格式无效或路径重复")
            self.hashes[entry[2]] = entry[1]

    def indexed_json(self, record, reference):
        require(record.get("path") == reference, reference, "索引登记路径不符")
        digest, size = record["sha256"], record["bytes"]
        require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
                and type(size) is int and size >= 0, reference, "索引登记摘要或字节数无效")
        data = read_bytes(self.materials / reference, reference, digest, size)
        return read_json(data, reference)

    def endpoint(self, group, label, path, query):
        stem = f"{group}/raw/{label}"
        receipt_ref, payload_ref = f"{stem}.run.json", f"{stem}.json"
        try:
            record = self.index["sources"][group][label]
            receipt = self.indexed_json(record["receipt"], receipt_ref)
            aggregate = self.indexed_json(record["payload"], payload_ref)
            return self.read_pages(stem, group, record, receipt, aggregate, path, query)
        except (KeyError, TypeError, IndexError, AttributeError):
            raise ReplayError("semantic", receipt_ref, "索引或回执缺少必要字段或格式无效") from None

    def read_pages(self, stem, group, record, receipt, aggregate, path, query):
        reference = f"{stem}.run.json"
        start, end = receipt["started"], receipt["finished"]
        group_bounds = self.index["window"]["groupBounds"][group]
        lower, upper = group_bounds["startedUtc"], group_bounds["endedUtc"]
        require(utc(lower, reference) <= utc(start, reference) <= utc(end, reference) <= utc(upper, reference),
                reference, "回执 UTC 超出该组历史上下界")
        require((start, end) == (record["startedUtc"], record["endedUtc"]), reference, "回执 UTC 与索引不符")
        next_overlap = overlap(start, reference)
        require(record["nextOverlap"] == next_overlap, reference, "索引重叠接续点不符")

        accepted = [attempt for attempt in receipt["attempts"] if attempt["accepted"] is True]
        require(accepted, reference, "缺少已接受的原页")
        routes = [request_route(attempt["command"], reference) for attempt in accepted]
        check_route(routes[0], path, query, reference)
        require(routes[0] == record["route"], reference, "原始路由与索引不符")
        canonical_routes = [API + routes[0], *routes[1:]]
        require(all(isinstance(route, str) and route.startswith(API) for route in canonical_routes),
                reference, "后续原请求不属于 GitHub API")
        require(len(set(canonical_routes)) == len(routes), reference, "页链重复请求同一路由")

        pages, bodies, counts = [], [], []
        last_finished = start
        for ordinal, attempt in enumerate(accepted, 1):
            suffix = f".page-{ordinal:03d}.try-"
            response = attempt["response"]
            require(re.fullmatch(re.escape(Path(stem).name + suffix) + r"[1-9][0-9]*", response),
                    reference, f"第 {ordinal} 页响应归属不符")
            body_ref = f"{group}/raw/{response}.body"
            header_ref = body_ref.removesuffix(".body") + ".headers"
            require(attempt["status"] == 200 and attempt["exit"] == 0, reference, f"第 {ordinal} 页请求未成功")
            page_start, page_end = attempt["started"], attempt["finished"]
            require(utc(last_finished, reference) <= utc(page_start, reference) <= utc(page_end, reference) <= utc(end, reference),
                    reference, f"第 {ordinal} 页 UTC 与回执上下界或页序不符")
            last_finished = page_end
            require(header_ref in self.hashes, header_ref, "保管清单缺少该页头摘要")
            header = read_bytes(self.materials / header_ref, header_ref, self.hashes[header_ref])
            next_route = header_next(header, header_ref)
            expected_next = routes[ordinal] if ordinal < len(routes) else None
            require(next_route == expected_next, header_ref,
                    "末页页链未闭合，原页头仍有下一页" if expected_next is None else "下一页与后续原请求不符")
            require(attempt["next"] == next_route, header_ref, "原页头下一页与回执不符")
            digest = attempt["bodySha256"]
            require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest), reference, "原页体摘要无效")
            raw = read_bytes(self.materials / body_ref, body_ref, digest)
            body = read_json(raw, body_ref)
            require(isinstance(body, (dict, list)), body_ref, "原页体须为对象或数组")
            bodies.append(body)
            counts.append(len(body) if isinstance(body, list) else 1)
            pages.append({"body": body_ref, "bodySha256": digest, "headers": header_ref,
                          "headersSha256": self.hashes[header_ref], "http": 200,
                          "startedUtc": page_start, "endedUtc": page_end, "hasNext": next_route is not None})

        require(receipt["complete"] is True and record["complete"] is True and record["lastHasNext"] is False,
                reference, "回执或索引未登记为完整末页")
        require(len(pages) == receipt["pages"] == record["pages"] and record["statuses"] == [200] * len(pages)
                and record["pageRows"] == counts, reference, "实际页数、状态或页内计数与索引不符")
        require(aggregate == bodies, record["payload"]["path"], "聚合件与逐页原对象不符")
        return bodies, {"route": routes[0], "client": "gh api", "host": REQUEST_HOST, "method": REQUEST_METHOD,
                        "startedUtc": start, "endedUtc": end,
                        "nextOverlapUtc": next_overlap, "pages": pages, "lastHasNext": False,
                        "payload": record["payload"], "receipt": record["receipt"]}


def verify_branch(window, baseline, key, repo, branch, public_sha):
    try:
        prior = baseline["repositories"][key]
        start = prior["branches"][branch]["nextStart"]
        overview = window.index["upstreamOverview"]["repos"][key]
        recorded = overview["branches"][branch]
        require(prior["canonical"] == repo and start == public_sha, "upstream-delta.json",
                "基线的仓库归属或起点与 12 月 6 日公开分支表不符")
        require(overview["repository"] == repo and recorded["before"] == start, INDEX.name,
                "索引的仓库归属或起点与前轮不符")
    except (KeyError, TypeError):
        raise ReplayError("semantic", "upstream-delta.json / 窗口索引", "缺少该分支基线或索引登记") from None

    suffix = branch.replace("/", "-")
    repo_path = f"repos/{repo}"
    ref_label, compare_label = f"{key}-branch-{suffix}", f"{key}-compare-{suffix}"
    bodies, ref = window.endpoint("upstream", ref_label, f"{repo_path}/git/ref/heads/{branch}", {})
    reference = ref["pages"][0]["body"]
    require(len(bodies) == 1 and isinstance(bodies[0], dict), reference, "ref 须为单页对象")
    obj = bodies[0]
    target = obj.get("object")
    require(obj.get("ref") == f"refs/heads/{branch}" and obj.get("url") == f"{API}{repo_path}/git/refs/heads/{branch}",
            reference, "ref 仓库或分支归属不符")
    require(isinstance(target, dict) and target.get("type") == "commit" and target.get("sha") == start
            and target.get("url") == f"{API}{repo_path}/git/commits/{start}", reference, "ref 指向的提交 SHA 或归属不符")
    end = target["sha"]

    commit_path = f"{repo_path}/commits/{end}"
    bodies, commit = window.endpoint("upstream", f"{key}-commit-{end}", commit_path, {})
    reference = commit["pages"][0]["body"]
    require(len(bodies) == 1 and isinstance(bodies[0], dict), reference, "提交须为单页对象")
    require(bodies[0].get("sha") == end and bodies[0].get("url") == API + commit_path,
            reference, "提交对象的 SHA 或仓库归属不符")

    compare_path = f"{repo_path}/compare/{start}...{end}"
    bodies, compare = window.endpoint("upstream", compare_label, compare_path, {"per_page": "100"})
    reference = compare["pages"][0]["body"]
    require(len(bodies) == 1 and isinstance(bodies[0], dict), reference, "固定 Compare 须为单页对象")
    obj = bodies[0]
    require(obj.get("url") == API + compare_path, reference, "Compare 对象的固定起止 SHA 或仓库归属不符")
    for field in ("base_commit", "merge_base_commit"):
        base = obj.get(field)
        require(isinstance(base, dict) and base.get("sha") == start and base.get("url") == API + commit_path,
                reference, f"Compare {field} 的 SHA 或仓库归属不符")
    expected = {"status": "identical", "ahead_by": 0, "behind_by": 0, "total_commits": 0, "commits": [], "files": []}
    for field, value in expected.items():
        require(type(obj.get(field)) is type(value) and obj[field] == value, reference, f"Compare {field} 不符")
    expected_summary = {"before": start, "after": end, "ref": ref_label, "compare": compare_label,
                        "status": "identical", "ahead": 0, "behind": 0, "commits": 0, "fileCount": 0}
    require(recorded == expected_summary, INDEX.name, "上游索引结果与原页复核不符")
    return {"fromSha": start, "toSha": end, "comparison": "identical", "newCommits": 0,
            "endpoints": {"ref": ref, "commit": commit, "compare": compare}}


def verify_feedback(window, label, path, watermark, end):
    query = {"sort": "updated", "direction": "asc", "per_page": "100", "since": SINCE}
    if label == "issues":
        query["state"] = "all"
    bodies, endpoint = window.endpoint("feedback", label, path, query)
    reference = endpoint["receipt"]["path"]
    require((endpoint["startedUtc"], endpoint["endedUtc"]) == (FEEDBACK_START, end), reference,
            "反馈路由的实际 UTC 上下界不符")
    require(bodies == [[]], endpoint["pages"][0]["body"], "反馈须为一个 HTTP 200 空数组末页")
    expected = {"previous": SINCE, "next": endpoint["nextOverlapUtc"]}
    require(window.index.get("watermarks", {}).get(watermark) == expected, INDEX.name, "反馈前次或下次接续点不符")
    return {"query": query, "rows": 0, "endpoint": endpoint}


def load_window(materials, index_path, manifest_sha256):
    raw = read_bytes(index_path, INDEX.name)
    index = read_json(raw, INDEX.name)
    require(isinstance(index, dict) and index.get("schemaVersion") == 1, INDEX.name, "窗口索引版本不符")
    return WindowEvidence(materials, index, manifest_sha256), sha256(raw).hexdigest()


def replay(materials, baseline_path, baseline_sha256, index_path, manifest_sha256):
    report = {"window": "2026-12-07", "inputs": {"windowManifestSha256": manifest_sha256,
              "baselineSha256": baseline_sha256}, "branches": [], "feedback": []}
    window_error = baseline_error = None
    try:
        window, index_digest = load_window(materials, index_path, manifest_sha256)
        report["inputs"]["windowIndexSha256"] = index_digest
    except ReplayError as error:
        window_error = error
    try:
        raw = read_bytes(baseline_path, "upstream-delta.json", baseline_sha256)
        baseline = read_json(raw, "upstream-delta.json")
    except ReplayError as error:
        baseline_error = error

    def row(identity, shared_error, check):
        try:
            if shared_error:
                raise shared_error
            return {**identity, "status": "verified", **check()}
        except ReplayError as error:
            custodian = BASELINE_CUSTODIAN if error.reference.startswith("upstream-delta.json") else WINDOW_CUSTODIAN
            return {**identity, "status": "unverified", "kind": error.kind, "reference": error.reference,
                    "diagnostic": str(error), "custodian": custodian}

    for key, (repo, branches) in BRANCHES.items():
        for branch, public_sha in branches.items():
            report["branches"].append(row({"repository": repo, "branch": branch}, window_error or baseline_error,
                                          lambda: verify_branch(window, baseline, key, repo, branch, public_sha)))
    for label, (path, watermark, end) in FEEDBACK.items():
        report["feedback"].append(row({"source": label, "route": path}, window_error,
                                      lambda: verify_feedback(window, label, path, watermark, end)))
    report["complete"] = all(item["status"] == "verified" for item in report["branches"] + report["feedback"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--window-materials", type=Path, required=True, help="12 月 7 日材料根目录")
    parser.add_argument("--upstream-baseline", type=Path, required=True, help="12 月 6 日 upstream-delta.json")
    parser.add_argument("--baseline-sha256", required=True, help="保管人交接的前轮文件 SHA-256")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.baseline_sha256):
        parser.error("--baseline-sha256 须为 64 位十六进制摘要")
    report = replay(args.window_materials, args.upstream_baseline, args.baseline_sha256.lower(), INDEX, WINDOW_SUMS)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
