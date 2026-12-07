#!/usr/bin/env python3
"""离线核对并比较两轮完整的 NuGet 公告快照。"""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


NUGET_HOSTS = {"api.nuget.org", "apiprod-mscdn.azureedge.net"}
TIMESTAMP = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(\.\d+)?(Z|[+-]\d{2}:[0-5]\d)")


@dataclass
class Snapshot:
    identity: dict
    collected: tuple
    latest_page_time: tuple
    latest_page: dict
    advisories: dict


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"JSON 属性重复 {key!r}")
        result[key] = value
    return result


class MaterialReadError(ValueError):
    def __init__(self, path, message):
        super().__init__(message)
        self.path = path


def read_json(path, expected_digest=None, expected_bytes=None):
    try:
        content = path.read_bytes()
        digest = sha256(content).hexdigest()
        if expected_digest is not None:
            require(digest == expected_digest, f"SHA-256 不符，预期 {expected_digest}，实际 {digest}")
        if expected_bytes is not None:
            require(len(content) == expected_bytes, f"字节数不符，预期 {expected_bytes}，实际 {len(content)}")
        return json.loads(content, object_pairs_hook=unique_object), digest
    except FileNotFoundError as error:
        raise MaterialReadError(path, f"缺少文件 {path}") from error
    except (OSError, ValueError, RecursionError) as error:
        raise MaterialReadError(path, f"文件 {path}（{error}）") from error


def field_text(entry, key):
    value = entry.get(key)
    require(isinstance(value, str) and bool(value.strip()), f"{key} 须为非空字符串")
    return value


def parse_timestamp(value, field, require_utc=False):
    parts = TIMESTAMP.fullmatch(value)
    require(parts, f"{field} 须为带时区的 ISO 8601 时间，实际 {value!r}")
    seconds, fraction, offset = parts.groups()
    try:
        instant = datetime.fromisoformat(seconds + ("+00:00" if offset == "Z" else offset))
        require(not require_utc or instant.utcoffset() == timedelta(0), f"{field} 须使用 UTC")
        # NuGet 的 @updated 可含七位小数，保留同一微秒内的先后。
        return instant.astimezone(timezone.utc), Decimal(fraction or "0")
    except (ValueError, OverflowError) as error:
        raise ValueError(f"{field}（{value!r}）时间无效，{error}") from error


def official_path(value, field):
    require(not any(character.isspace() for character in value) and not re.search(r"[\\?#\x00-\x1f\x7f]", value),
            f"{field} URL 有非法字符、查询参数或片段 {value!r}")
    parsed = urlsplit(value)
    require(parsed.scheme == "https" and parsed.netloc.lower() in NUGET_HOSTS and parsed.path.startswith("/"),
            f"{field} 须为 NuGet 官方 HTTPS URL，实际 {value!r}")
    return parsed.path


def read_artifact(root, entry):
    require(isinstance(entry, dict), "清单项须为 JSON 对象")
    url = field_text(entry, "url")
    fetched = field_text(entry, "fetchedUrl")
    require(official_path(url, "url") == official_path(fetched, "fetchedUrl"),
            f"fetchedUrl 与登记 URL 的官方路径不符（{fetched}，{url}）")
    status = entry.get("status")
    require(type(status) is int and status == 200, f"HTTP 状态须为整数 200，实际 {status!r}")
    path = field_text(entry, "path")
    require(not Path(path).is_absolute(), f"实物路径须相对于清单，实际 {path!r}")
    digest = field_text(entry, "sha256")
    require(re.fullmatch(r"[a-fA-F0-9]{64}", digest), "sha256 须为 64 位十六进制摘要")
    data, actual_digest = read_json(root / path, digest.lower())
    return data, {"url": url, "fetchedUrl": fetched, "status": status, "path": path, "sha256": actual_digest}


def pages_by_name(entries, name_field, location):
    require(isinstance(entries, list), f"{location}须为数组")
    pages = {}
    for position, entry in enumerate(entries, start=1):
        try:
            require(isinstance(entry, dict), "页条目须为 JSON 对象")
            name = field_text(entry, name_field)
            require(re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name), f"页名无效 {name!r}")
            require(name not in pages, f"页名重复 {name!r}")
            pages[name] = entry
        except ValueError as error:
            raise ValueError(f"{location}第 {position} 项（{error}）") from error
    return pages


def add_advisories(data, advisories):
    if data == []:
        return
    require(isinstance(data, dict), "数据页须为包字典或空数组 []")
    for package, records in data.items():
        require(bool(package.strip()) and isinstance(records, list), f"包 {package!r} 须有包 ID 和记录数组")
        for position, record in enumerate(records, start=1):
            try:
                require(isinstance(record, dict), "记录须为 JSON 对象")
                url = field_text(record, "url")
                versions = field_text(record, "versions")
                severity = record.get("severity")
                require(type(severity) is int and 0 <= severity <= 3, "severity 须为 0 至 3 的整数")
                advisories[package.lower(), url].add((versions, severity))
            except ValueError as error:
                raise ValueError(f"包 {package!r} 第 {position} 条记录（{error}）") from error


def read_snapshot(path, role):
    location = f"{role}清单 {path}"
    try:
        manifest, digest = read_json(path)
        require(isinstance(manifest, dict), "清单须为 JSON 对象")
        name = field_text(manifest, "round")
        location = f"{role} {name!r} 清单 {path}"
        collected_text = field_text(manifest, "collectedUtc")
        collected = parse_timestamp(collected_text, "collectedUtc", require_utc=True)

        location = f"{role} {name!r} 索引（清单 {path}）"
        index, index_identity = read_artifact(path.parent, manifest.get("index"))
        listed = pages_by_name(index, "@name", "索引")
        require(1 <= len(listed) <= 16, f"索引须列出 1 至 16 页，实际 {len(listed)} 页")
        recorded = pages_by_name(manifest.get("pages"), "name", "清单 pages ")
        missing = sorted(listed.keys() - recorded.keys())
        extra = sorted(recorded.keys() - listed.keys())
        require(not (missing or extra), f"清单与索引页身份不符，缺页 {missing}，多列页 {extra}")

        advisories = defaultdict(set)
        identities = []
        page_times = []
        for page_name, entry in sorted(listed.items()):
            location = f"{role} {name!r} 页 {page_name!r}（清单 {path}）"
            url = field_text(entry, "@id")
            updated = field_text(entry, "@updated")
            page = recorded[page_name]
            require(page.get("url") == url and page.get("updated") == updated,
                    f"页 URL 或 @updated 与本轮索引不符，索引为 {url}（{updated}），"
                    f"清单为 {page.get('url')!r}（{page.get('updated')!r}）")
            page_time = parse_timestamp(updated, "@updated")
            require(page_time <= collected, f"@updated（{updated}）晚于本轮采集时间（{collected_text}）")
            data, identity = read_artifact(path.parent, page)
            add_advisories(data, advisories)
            identities.append({"name": page_name, "updated": updated, **identity})
            page_times.append(page_time)
    except ValueError as error:
        material = error.path if isinstance(error, MaterialReadError) else path
        raise MaterialReadError(material, f"{location}（{error}）") from error

    latest_time, latest_page = max(zip(page_times, identities), key=lambda item: item[0])
    return Snapshot({
        "round": name,
        "collectedUtc": collected_text,
        "manifest": path.name,
        "manifestSha256": digest,
        "index": index_identity,
        "latestPage": latest_page["name"],
        "pages": identities,
        "packageIds": len({package for package, _ in advisories}),
        "records": sum(map(len, advisories.values())),
    }, collected, latest_time, latest_page, advisories)


def compare(before, after):
    previous, current = before.identity, after.identity
    require(after.collected > before.collected,
            f"后轮 {current['round']!r} 清单采集时间 {current['collectedUtc']} 须晚于"
            f"前轮 {previous['round']!r} 的 {previous['collectedUtc']}")
    # 内容水位来自索引全部页。拆页、重排或复用旧页时，页名并非跨轮水位。
    if after.latest_page_time < before.latest_page_time:
        old_page = before.latest_page
        new_page = after.latest_page
        raise ValueError(f"后轮 {current['round']!r} 索引内容水位倒退，最新页 {new_page['name']!r}"
                         f"（{new_page['updated']}）早于前轮 {previous['round']!r} 的"
                         f"最新页 {old_page['name']!r}（{old_page['updated']}）")

    changes = {"added": [], "revised": [], "removed": []}
    old, new = before.advisories, after.advisories
    for package, url in sorted(old.keys() | new.keys()):
        key = package, url
        previous_records, current_records = old.get(key), new.get(key)
        if previous_records == current_records:
            continue
        category = "revised"
        if previous_records is None:
            category = "added"
        elif current_records is None:
            category = "removed"
        changes[category].append({"packageId": package, "url": url,
                                  "before": sorted(previous_records or ()), "after": sorted(current_records or ())})
    return {"before": previous, "after": current, "counts": {key: len(rows) for key, rows in changes.items()}, **changes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path, help="前轮本地清单")
    parser.add_argument("--after", required=True, type=Path, help="后轮本地清单")
    args = parser.parse_args()
    try:
        before = read_snapshot(args.before, "前轮")
        after = read_snapshot(args.after, "后轮")
        report = compare(before, after)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
