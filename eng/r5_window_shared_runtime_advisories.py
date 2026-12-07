"""从九组件仓原页复算现场共享框架产品范围，并与窗口留存分析对账。"""

from collections import Counter
from operator import eq, ge, gt, le, lt
import re

from r5_window_shared_runtime_identity import ASPNET, CORE, OPERATOR, replay_identity
from replay_r5_window_sources import INDEX, WINDOW_CUSTODIAN, WINDOW_SUMS, ReplayError, load_window, require


SOURCES = {
    "dotnet-security-runtime": "dotnet/runtime",
    "dotnet-security-aspnetcore": "dotnet/aspnetcore",
    "dotnet-security-sdk": "dotnet/sdk",
    "dotnet-security-efcore": "dotnet/efcore",
    "dotnet-security-wpf": "dotnet/wpf",
    "dotnet-security-winforms": "dotnet/winforms",
    "dotnet-security-docker": "dotnet/dotnet-docker",
    "dotnet-security-powershell": "PowerShell/PowerShell",
    "dotnet-security-nuget": "NuGet/NuGet.Client",
}
PRODUCTS = {f"{framework}.Runtime.osx-arm64".lower(): framework for framework in (CORE, ASPNET)}
ANALYSIS = "deployment/analysis.json"
GHSA = re.compile(r"GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}")
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
COMPARISON = re.compile(rf"(?:(<\s*=|>\s*=|[<>=])\s*)?({VERSION})")
OPERATORS = {">=": ge, ">": gt, "<=": le, "<": lt, "=": eq}


def issue(error, stage, custodian=WINDOW_CUSTODIAN):
    return {"stage": stage, "kind": error.kind, "reference": error.reference,
            "diagnostic": str(error), "custodian": custodian}


def version_key(raw):
    core, separator, suffix = raw.partition("-")
    # 正式版排在同一主版本号的预发行之后，数字标识按数值且排在文字标识前。
    prerelease = tuple((0, int(part)) if part.isdigit() else (1, part.lower()) for part in suffix.split("."))
    return tuple(map(int, core.split("."))), not separator, prerelease


def constraints(expression):
    comparisons = []
    for term in expression.split(","):
        match = COMPARISON.fullmatch(term.strip())
        if match is None:
            return None
        operator, version = match.groups()
        comparisons.append((OPERATORS["".join((operator or "=").split())], version_key(version)))
    return comparisons


def affected_table_ranges(description, product):
    """只取公告正文中表头明确为受影响范围的同产品行。"""
    in_affected_table = False
    header_pending = False
    for line_number, line in enumerate(description.splitlines(), 1):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 3:
            in_affected_table = header_pending = False
            continue
        if header_pending:
            in_affected_table = all(re.fullmatch(r":?-+:?", cell) for cell in cells)
            header_pending = False
            continue
        if [cell.lower() for cell in cells] == ["package name", "affected version", "patched version"]:
            header_pending = True
            continue
        if in_affected_table:
            link = re.fullmatch(r"\[([^\]]+)\]\([^)]+\)", cells[0])
            if (link[1] if link else cells[0]).strip().lower() == product:
                yield cells[1], line_number


def explain_range(raw, description, product):
    if not isinstance(raw, str) or len(raw) > 512:
        return [], [], []
    parsed = constraints(raw)
    if parsed is not None:
        return [raw], [parsed], []

    # 连写区间只有在同产品正文表可完整还原原字段时才采用。其他产品或额外分支不参与。
    candidates = [(expression, line) for expression, line in affected_table_ranges(description, product)
                  if constraints(expression) is not None]
    parts = raw.split()
    solutions = []

    def find_split(start, selected):
        if start == len(parts):
            if len(selected) > 1:
                solutions.append(selected)
            return
        for expression, line in candidates:
            tokens = expression.split()
            end = start + len(tokens)
            if parts[start:end] == tokens and len(solutions) < 2:
                find_split(end, [*selected, (expression, line)])

    find_split(0, [])
    if len(solutions) == 1:
        ranges, lines = zip(*solutions[0])
        return list(ranges), [constraints(value) for value in ranges], list(lines)
    return [], [], []


def source_rows(window, source, repo):
    bodies, evidence = window.endpoint("deployment", source, f"repos/{repo}/security-advisories", {"per_page": "100"})
    for key in ("receipt", "payload"):
        record = evidence[key]
        require(window.hashes.get(record["path"]) == record["sha256"], record["path"], "窗口索引与保管清单摘要不符")

    rows = []
    withdrawn = 0
    for page, page_evidence in zip(bodies, evidence["pages"]):
        body_ref = page_evidence["body"]
        require(window.hashes.get(body_ref) == page_evidence["bodySha256"], body_ref, "页体回执与保管清单摘要不符")
        require(isinstance(page, list), body_ref, "公告原页须为数组")
        for advisory_index, advisory in enumerate(page):
            reference = f"{body_ref}#/{advisory_index}"
            require(isinstance(advisory, dict) and "withdrawn_at" in advisory, reference, "缺少公告撤回状态字段")
            if advisory["withdrawn_at"] is not None:
                require(isinstance(advisory["withdrawn_at"], str) and advisory["withdrawn_at"].strip(),
                        reference, "公告撤回状态字段无效")
                withdrawn += 1
                continue
            ghsa = advisory.get("ghsa_id")
            vulnerabilities = advisory.get("vulnerabilities")
            require(isinstance(ghsa, str) and GHSA.fullmatch(ghsa) and isinstance(vulnerabilities, list),
                    reference, "公告身份或产品明细无效")
            for vulnerability_index, vulnerability in enumerate(vulnerabilities):
                row_ref = f"{reference}/vulnerabilities/{vulnerability_index}"
                package = vulnerability.get("package") if isinstance(vulnerability, dict) else None
                name = package.get("name") if isinstance(package, dict) else None
                require(isinstance(name, str), row_ref, "公告产品名称无效")
                product = name.strip().lower()
                if product not in PRODUCTS:
                    continue
                require(package.get("ecosystem") == "nuget", row_ref, "运行时产品须来自 NuGet")
                raw = vulnerability.get("vulnerable_version_range")
                description = advisory.get("description")
                ranges, parsed, lines = explain_range(raw, description if isinstance(description, str) else "", product)
                # 原件范围可定位任意格式。报告仅交接可安全显示的范围文字。
                safe_raw = raw if isinstance(raw, str) and re.fullmatch(r"[<>=.,+0-9A-Za-z\t |\-]{1,512}", raw) else None
                rows.append(({
                    "source": source, "ghsa": ghsa, "package": name, "product": product,
                    "rawRange": safe_raw, "reference": row_ref,
                    "ranges": ranges, "descriptionReferences": [
                        f"{reference}/description:line-{line}" for line in lines
                    ],
                }, parsed))
    return rows, {**evidence, "withdrawn": withdrawn, "advisories": sum(map(len, bodies))}


def read_analysis(window):
    record = window.index.get("replayEvidence", {}).get(ANALYSIS)
    require(isinstance(record, dict) and window.hashes.get(ANALYSIS) == record.get("sha256")
            and record.get("sha256") is not None and type(record.get("bytes")) is int, ANALYSIS,
            "留存分析的索引与保管清单登记不符")
    payload = window.indexed_json(record, ANALYSIS)
    require(isinstance(payload, dict) and isinstance(payload.get("entries"), dict), ANALYSIS, "留存分析缺少入口对象")
    return payload["entries"], record


def retained_rows(entries, entry_key):
    reference = f"{ANALYSIS}#/entries/{entry_key}"
    entry = entries.get(entry_key)
    require(isinstance(entry, dict) and isinstance(entry.get("findings"), list)
            and isinstance(entry.get("shared"), dict), reference, "留存分析缺少精确入口、实载或明细")
    rows = Counter()
    for ordinal, raw in enumerate(entry["findings"]):
        row_ref = f"{reference}/findings/{ordinal}"
        name = raw.get("package") if isinstance(raw, dict) else None
        if not isinstance(name, str) or name.strip().lower() not in PRODUCTS:
            continue
        product = name.strip().lower()
        source, ghsa = raw.get("source"), raw.get("ghsa")
        value, matched, selected = raw.get("range"), raw.get("matched"), raw.get("selectedVersion")
        require(isinstance(source, str) and source in SOURCES and isinstance(ghsa, str) and GHSA.fullmatch(ghsa)
                and isinstance(value, str) and isinstance(selected, str) and re.fullmatch(VERSION, selected)
                and type(matched) is bool and raw.get("rawThresholdMatched") is matched
                and raw.get("origin") == "framework-or-sdk", row_ref, "留存运行时产品行的来源、身份或判定无效")
        rows[source, ghsa, product, value, selected, matched] += 1
    return entry, rows


def row_differences(counts):
    return [{"source": source, "ghsa": ghsa, "product": product,
             "range": value if re.fullmatch(r"[<>=.,+0-9A-Za-z\t |或\-]{1,512}", value) else None,
             "selectedVersion": selected, "matched": matched, "count": count}
            for (source, ghsa, product, value, selected, matched), count in counts.items()]


def assess_entry(identity, sdk, sources, findings, archive):
    entry_key = identity["entry"]
    version_checks = {"status": "unverified", "rangeRows": len(findings), "evaluatedRows": 0,
                      "observedMatches": 0, "totalMatches": None, "bySource": {}, "rows": []}
    comparison = {"status": "unverified", "reference": f"{ANALYSIS}#/entries/{entry_key}"}
    result = {"entry": entry_key, "replay": version_checks, "comparison": comparison}
    versions = {}
    if identity["status"] == "verified":
        versions = {framework: identity["shared"][framework]["loaded"]["version"] for framework in PRODUCTS.values()}

    calculated = Counter()
    by_source = version_checks["bySource"]
    for source, source_result in sources.items():
        by_source[source] = {"status": source_result["status"], "rangeRows": source_result.get("rangeRows", 0),
                             "evaluatedRows": 0, "observedMatches": 0}
    unsupported = set()
    for row, parsed in findings:
        source, product = row["source"], row["product"]
        selected = versions.get(PRODUCTS[product])
        matched = None
        if not parsed:
            unsupported.add(source)
            by_source[source]["status"] = "unverified"
        elif selected is not None:
            key = version_key(selected)
            matched = any(all(op(key, boundary) for op, boundary in branch) for branch in parsed)
            by_source[source]["evaluatedRows"] += 1
            by_source[source]["observedMatches"] += matched
            computed_range = " 或 ".join(row["ranges"])
            calculated[source, row["ghsa"], product, computed_range, selected, matched] += 1
        version_checks["rows"].append({**row, "selectedVersion": selected, "matched": matched})
    for item in by_source.values():
        if not versions:
            item["status"] = "unverified"
        item["totalMatches"] = item["observedMatches"] if item["status"] == "verified" else None
    for count in ("evaluatedRows", "observedMatches"):
        version_checks[count] = sum(item[count] for item in by_source.values())
    complete = all(item["status"] == "verified" for item in by_source.values())
    if complete:
        version_checks.update(status="verified", totalMatches=version_checks["observedMatches"])

    if archive is None:
        return result
    ref = comparison["reference"]
    try:
        historical, retained = retained_rows(archive, entry_key)
        comparison["retainedRows"] = sum(retained.values())
        if not versions:
            return result
        require(historical["shared"] == versions and historical.get("rid") == identity["rid"]["value"]
                and historical.get("delivery") == identity["traceApplication"]["deployment"]
                and historical.get("sdk") == sdk and historical.get("os") == "macOS ARM64",
                ref, "留存入口的宿主、交付方式或共享框架实载与现场证据不符")
        eligible_sources = {source for source, item in sources.items() if item["status"] == "verified"}
        retained = Counter({row: count for row, count in retained.items() if row[0] in eligible_sources})
        # 未知范围的来源仍能确认已经复算且完全相同的行。完整来源才能判定额外留存行。
        expected_only = calculated - retained
        retained_only = Counter({row: count for row, count in (retained - calculated).items()
                                 if row[0] not in unsupported})
        comparison.update(comparedSources=sorted(eligible_sources), agreedRows=sum((calculated & retained).values()),
                          replayOnly=row_differences(expected_only), retainedOnly=row_differences(retained_only))
        if expected_only or retained_only:
            comparison["issue"] = issue(ReplayError("semantic", ref, "逐行区间、版本或命中与留存分析不一致"),
                                        "comparison", OPERATOR)
        elif complete:
            comparison["status"] = "verified"
    except ReplayError as error:
        comparison["issue"] = issue(error, "comparison", OPERATOR)
    return result


def replay_advisories(site_materials, window_materials):
    identity = replay_identity(site_materials)
    result = {"scope": "2026-12-07 Samples runtime RID", "status": "unverified", "identity": identity,
              "sources": {}, "retainedAnalysis": {"status": "unverified", "reference": ANALYSIS}, "entries": {},
              "issues": []}
    window, archive = None, None
    try:
        window, index_digest = load_window(window_materials, INDEX, WINDOW_SUMS)
        result["window"] = {"index": INDEX.name, "indexSha256": index_digest, "manifestSha256": WINDOW_SUMS}
    except ReplayError as error:
        result["issues"].append(issue(error, "sources", OPERATOR if error.reference == INDEX.name else WINDOW_CUSTODIAN))

    findings = []
    for source, repo in SOURCES.items():
        source_result = {"repo": repo, "status": "unverified"}
        result["sources"][source] = source_result
        if window is not None:
            try:
                rows, evidence = source_rows(window, source, repo)
                findings.extend(rows)
                source_result.update(evidence, status="verified", rangeRows=len(rows))
            except ReplayError as error:
                source_result["issue"] = issue(error, "sources")
    for row, parsed in findings:
        if not parsed:
            result["issues"].append(issue(ReplayError("semantic", row["reference"], "无法从原公告确定产品范围"),
                                         "range", OPERATOR))

    if window is not None:
        try:
            archive, record = read_analysis(window)
            result["retainedAnalysis"].update(record, status="verified")
        except ReplayError as error:
            result["retainedAnalysis"]["issue"] = issue(error, "comparison")

    sdk = identity.get("environment", {}).get("buildSdk", {}).get("value")
    for label, entry in identity["entries"].items():
        result["entries"][label] = assess_entry(entry, sdk, result["sources"], findings, archive)
    if all(entry["comparison"]["status"] == "verified" for entry in result["entries"].values()):
        result["status"] = "verified"
    return result
