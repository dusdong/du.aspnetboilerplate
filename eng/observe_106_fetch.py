"""显式联网取证。只读取登记的 nuget.org 资源，每轮使用新目录。"""

import json
from http.client import HTTPException
from pathlib import Path
from time import monotonic
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from next_major_public import GLOBAL_NUGET_CDN, package_url
from r4_public_release import NuGet, NuGetRedirect, NUGET_SOURCE, timestamp
from verify import VerificationError, require, sha256
from verify_106_signed_consumption import write_json

INDEX_SHA = "66467da7e61d964a5541d2363a3cc0d6e549bafeb284f0179ff53d60d2b01f1d"
RESOURCES = {"service.json": NUGET_SOURCE,
             "certificates.json": "https://api.nuget.org/v3-index/repository-signatures/5.0.0/index.json"}


def targets():
    index = Path(__file__).with_name("stable_106_inventory.json")
    require(sha256(index) == INDEX_SHA, "稳定索引摘要不符")
    return {row["id"]: row["version"] for row in json.loads(index.read_bytes())["archives"]
            if row["kind"] == "nupkg"}


def urls(name, version):
    key = f"{name}.{version}"
    return {"registration.json": f"https://api.nuget.org/v3/registration5-gz-semver2/{name.lower()}/{version}.json",
            f"{key}.nupkg": package_url(name, version),
            f"{key}.snupkg": f"https://www.nuget.org/api/v2/symbolpackage/{name.lower()}/{version}"}


def endpoint(url):
    # 与 next_major_public.OfficialNuGet 一致，保留原始服务地址及实际请求地址。
    return url.replace("https://api.nuget.org/", GLOBAL_NUGET_CDN + "/")


def observe(client, url, path):
    started = monotonic()
    record = {"method": "GET", "source": url, "startedAt": timestamp(), "url": endpoint(url)}
    try:
        response, data = client.get(record["url"])
    except (HTTPException, OSError, VerificationError) as error:
        cause = error.reason if isinstance(error, URLError) else error
        record.update(httpStatus=None, error=type(cause).__name__)
    else:
        record.update(response)
        if data is not None and response["httpStatus"] == 200:
            with path.open("xb") as stream:
                stream.write(data)
            record.update(bytes=len(data), sha256=sha256(path))
    record.update(observedAt=timestamp(), elapsedMs=round(1000 * (monotonic() - started)))
    write_json(path.with_name(path.name + ".get.json"), record)
    return record


def capture(output):
    output.mkdir(mode=0o700)
    client = NuGet(timeout=20)
    client.public = build_opener(ProxyHandler({}), NuGetRedirect())
    result = {"indexSha256": INDEX_SHA, "resources": {}, "packages": {}}
    for filename, url in RESOURCES.items():
        result["resources"][filename] = observe(client, url, output / filename)
    for name, version in targets().items():
        folder = output / f"{name}.{version}"
        folder.mkdir()
        observations = {key: observe(client, url, folder / key) for key, url in urls(name, version).items()}
        result["packages"][name] = observations
        print(timestamp(), name, version, *(event["httpStatus"] for event in observations.values()), flush=True)
    write_json(output / "capture.json", result)
    return sha256(output / "capture.json")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    print(capture(parser.parse_args().output.resolve()))
