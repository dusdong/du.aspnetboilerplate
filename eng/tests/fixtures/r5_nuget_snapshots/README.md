# NuGet 公告快照人工样本

三个目录各有一份 `manifest.json`，从清单所在位置读取索引和数据页。复制整个目录即可离线复算。包名、公告和采集时点均为人工构造。NuGet 主机名用于验证索引与页来源的绑定，其中 `after` 的 `extra` 页模拟同路径官方 CDN 回退。样本空页包含历史原件的 `{}` 和协议所列的 `[]`。[NuGet 页格式](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info)

## 正例

在仓库根目录运行。命令由 2.1 提供。

```sh
fixtures=eng/tests/fixtures/r5_nuget_snapshots
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/before/manifest.json" --after "$fixtures/after/manifest.json"
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/after/manifest.json" --after "$fixtures/reordered/manifest.json"
```

两次均预期退出 0，各轮均有 2 个包 ID、3 条去重记录。

| 对照 | 新增 | 修订 | 消失 |
| --- | ---: | ---: | ---: |
| `before` → `after` | 1 | 1 | 1 |
| `after` → `reordered` | 0 | 0 | 0 |

第一次对照的公告 URL 均以 `https://advisories.example.invalid/` 为前缀。新增的 `fixture.new` 只在后轮索引所列第三页 `extra.json` 中。

| 差异 | 包 ID | 公告 URL 路径 | 前轮区间与严重度 | 后轮区间与严重度 |
| --- | --- | --- | --- | --- |
| 新增 | `fixture.new` | `/new` | 无 | `[4.0.0, 4.1.0)`，2 |
| 修订 | `fixture.multirange` | `/multi` | `[1.0.0, 2.0.0)`，1<br>`[3.0.0, 3.5.0)`，2 | `[1.0.0, 2.0.0)`，3<br>`[3.0.0, 3.5.0)`，2 |
| 消失 | `fixture.gone` | `/gone` | `(, 2.0.0]`，0 | 无 |

第二次对照的索引页序从 `base, update, extra` 变为 `extra, update, base`，`reordered` 清单内的页序与索引相反。`fixture.new` 移到 `update` 页，`/multi` 的同一区间在 `extra` 与 `update` 页各出现一次，另一段区间仍在 `base` 页。

## 反例

从正例拷出各自独立的副本。以下命令在仓库根目录用同一个 shell 执行。

```sh
fixtures=eng/tests/fixtures/r5_nuget_snapshots
cases_dir="$(mktemp -d)"
cp -R "$fixtures/after" "$cases_dir/missing"
cp -R "$fixtures/after" "$cases_dir/changed"
cp -R "$fixtures/after" "$cases_dir/wrong-round"
cp -R "$fixtures/before" "$cases_dir/stale"
mv "$cases_dir/missing/extra.json" "$cases_dir/missing/extra.saved"
printf '[]\n' > "$cases_dir/changed/base.json"
cp "$fixtures/before/base.json" "$cases_dir/wrong-round/base.json"

python3 -I -B - "$fixtures" "$cases_dir" <<'PY'
import json
from pathlib import Path
import sys

fixtures, cases = map(Path, sys.argv[1:])
before = json.loads((fixtures / "before/manifest.json").read_text(encoding="utf-8"))
wrong_path = cases / "wrong-round/manifest.json"
wrong = json.loads(wrong_path.read_text(encoding="utf-8"))
before_base = next(page for page in before["pages"] if page["name"] == "base")
wrong["pages"] = [before_base if page["name"] == "base" else page for page in wrong["pages"]]
wrong_path.write_text(json.dumps(wrong, indent=2) + "\n", encoding="utf-8")

stale_path = cases / "stale/manifest.json"
stale = json.loads(stale_path.read_text(encoding="utf-8"))
stale["round"] = "stale"
stale["collectedUtc"] = "2026-01-04T02:00:00Z"
stale_path.write_text(json.dumps(stale, indent=2) + "\n", encoding="utf-8")
PY
```

```sh
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/before/manifest.json" --after "$cases_dir/missing/manifest.json"
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/before/manifest.json" --after "$cases_dir/changed/manifest.json"
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/before/manifest.json" --after "$cases_dir/wrong-round/manifest.json"
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/after/manifest.json" --after "$cases_dir/stale/manifest.json"
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/after/manifest.json" --after "$fixtures/before/manifest.json"
```

每条命令均预期非零退出，并定位后轮失效原因。

| 后轮输入 | 可独立核对的预期错误 |
| --- | --- |
| `missing` | 索引及清单仍列 `extra`，该页文件缺失。 |
| `changed` | `base.json` 仍是合法 JSON，实物 SHA-256 与后轮清单不同。 |
| `wrong-round` | `base.json` 沿用同名路径，换入了前轮实物和对应的页清单项，实物摘要相符。后轮索引中的 `base` URL 与 `@updated` 均和该项不符。 |
| `stale` | 后轮声称采集于 1 月 4 日，摘要和页绑定均有效，但它是 1 月 1 日的索引与全套数据页，早于前轮使用的 1 月 2 日内容。 |
| `before`（倒序） | 两套材料均完整，后轮采集于 1 月 1 日，早于前轮的 1 月 2 日。 |
