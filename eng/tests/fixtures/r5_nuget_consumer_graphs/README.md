# NuGet 公告与消费图人工样本

从仓库根目录运行本页命令。两次使用同一份快照清单，公告和映射完全相同。只切换消费图清单，`Fixture.Consumer` 的传递包 `Fixture.MultiRange` 从 `2.0.0` 换成 `3.0.0`。SDK `10.0.404` 使用同一个本地包源和两份锁文件生成这两张图。直接包 `Fixture.Parent 1.0.0` 两次使用相同的包字节，依赖范围均为 `[2.0.0, 4.0.0)`。

`Fixture.Host` 和 `Fixture.Job` 引用同一个 `Fixture.Core` 项目。Core 的直接依赖允许 `Fixture.Shared >= 6.0.0`，其子图解析 `6.0.0`，两个最终项目直接约束为 `[9.0.0]`。图为 SDK 生成的 `project.assets.json`，仅替换本机路径字符串。版本号、公告、包名和源码身份均为人工样本。上游对应关系由独立的 [source-mappings.json](graphs/source-mappings.json) 登记，其中提交 ID 是为样本构造的固定值。所有图均验证 `net10.0` 目标，无 RID 或运行阶段。

## 正例

```sh
fixtures=eng/tests/fixtures/r5_nuget_consumer_graphs
for variant in old new; do
  python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
    --snapshot "$fixtures/snapshot/manifest.json" \
    --graphs "$fixtures/graphs/$variant.json"
done
```

两次预期退出 0，各覆盖五个图引用。逐项核对 [expected.md](expected.md)。将样本目录整体复制到其他位置仍可按同一方式复跑。

## 反例

以下命令在临时目录准备独立的反例副本。调换图时同时更新字节数与 SHA-256，原入口、声明项目、目标键和文件路径保持原值。

```sh
fixtures=eng/tests/fixtures/r5_nuget_consumer_graphs
cases_dir="$(mktemp -d)"
python3 -I -B - "$fixtures" "$cases_dir" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

fixtures, cases_dir = map(Path, sys.argv[1:])
for case in ("missing-graph", "swapped-graph", "missing-source", "missing-mapping"):
    case_dir = cases_dir / case
    shutil.copytree(fixtures, case_dir)
    graphs_dir = case_dir / "graphs"
    manifest_path = graphs_dir / "new.json"
    manifest = json.loads(manifest_path.read_bytes())
    if case == "missing-source":
        (graphs_dir / manifest["mappings"][0]["source"]["path"]).unlink()
    elif case == "missing-mapping":
        manifest["mappings"] = []
    else:
        host = next(row for row in manifest["graphs"] if row["entry"] == "host" and row["kind"] == "final")
        path = graphs_dir / host["path"]
        if case == "missing-graph":
            path.unlink()
        else:
            swapped = (graphs_dir / "job/project.assets.json").read_bytes()
            path.write_bytes(swapped)
            host.update(bytes=len(swapped), sha256=sha256(swapped).hexdigest())
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
PY

for case in missing-graph swapped-graph missing-source missing-mapping; do
  python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
    --snapshot "$cases_dir/$case/snapshot/manifest.json" \
    --graphs "$cases_dir/$case/graphs/new.json"
  printf '%s %s\n' "$case" "$?"
done
```

四次均预期非零退出。按 [缺件与换图的逐项预期](expected.md#缺件与换图) 核对定位和仍有证据支持的结果。
