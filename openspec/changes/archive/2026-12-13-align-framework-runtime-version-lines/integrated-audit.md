# P3b 集成四图公告核对

2026-12-13 上海，沿用[集成制包](integrated-packages.md)的 `d557e857`、`10.6.0-preview.1`，生产清单 SHA-256 为 `bd20ca868d69609fde23256828e05609da9a07cc824168b74b01f2b8c8108cf2`。逐张匹配[集成消费原件](integrated-consumption.md#复核与取件)，无未处置命中。结论限当次公告水位和四个 macOS ARM64 候选进程。

## 数据与处置

08:38:36 取齐 [NuGet 全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json)及 base、update 全页，均 HTTP 200。索引 SHA-256 为 `863eddb169aa05d82c596a28d3bb9be2b26da5aeeb1006b3cebe4926a8446e7d`，两页水位均为 `2026-12-12T05:31:20.5555232Z`。按[接口定义](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info)保留原始地址及 CDN 取件地址。四图实际包 ID 命中均为 0。

| 入口 | 包数 | Mvc.NewtonsoftJson | Bcl.Cryptography | Du.AutoMapper 14.0.1 |
| --- | ---: | --- | --- | --- |
| 最小后端 | 48 | 10.0.16 | 无 | 无 |
| 映射探针 | 46 | 无 | 无 | 实载 |
| Web.Host | 94 | 10.0.16 | 10.0.16 仅发布 | 实载 |
| Migrator | 66 | 无 | 无 | 仅发布 |

- 成品 Du.Abp.AspNetCore nuspec 下限为 10.0.16，两个入口按此解析。[NewtonsoftJson](https://github.com/advisories/GHSA-ffhp-5cmr-mj35) 与 [Bcl.Cryptography](https://github.com/advisories/GHSA-jhxf-6qff-p2jg) 在 10 线均影响 10.0.0 至 10.0.15。Web.Host 经 Web.Core、JwtBearer 10.0.15、OpenIdConnect、Protocols、Tokens 8.19.2 引入 Bcl.Cryptography，传递下限仍为 10.0.2，Host 直接声明提高到 10.0.16。对照[稳定线差异](dependency-baseline.md)，本轮不覆盖稳定线修复。
- 三张含映射的图按原名 AutoMapper 14.0.0 各命中 GHSA-rvv3-g6hj-g44x、GHSA-6vhm-j9h7-f9gh、GHSA-gpwp-5797-mjff。实际引擎 SHA-256 均为 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`，复用[同字节回补证据](../../../../docs/maintenance/r5-public-patch-review.md)。受控低栈异常由测试注入，实际 CLR 低栈触发未观测。
- 顺着分页链接取齐 [.NET Runtime](https://github.com/dotnet/runtime/security/advisories) 两页 107 条和 [ASP.NET Core](https://github.com/dotnet/aspnetcore/security/advisories) 一页 70 条。按未撤回的两个 Runtime.osx-arm64 产品筛出 94、97 条区间。四进程两套共享框架均实载 10.0.16，全部在区间外。SDK、其他 RID 和旧版基线进程未纳入结论。

## 复算与交接

在主仓根目录运行。首次读取压缩索引遇到 UnicodeDecodeError，原件和退出 1 保留在 A/first，curl 加 `--compressed` 后成功。A/run.sh 含联网取件命令，重取应另存，复算使用留存快照。D 下同名 command、stderr、exit 记录命令和退出。仅交接 D/review.json，SHA-256 为 `946dc8a2ee1e0589642e00e5e66ce63606aa701228ba804425fad2b3373f0729`，不随附含本机路径的 assets 与日志。

```sh
A=.git/align-10.6.kO2GBz6O/audit
D=$A/advisories
export PYTHONPATH=$PWD/eng
python3 -B "$A/match-graphs.py"
python3 -B eng/match_r5_nuget_consumer_graphs.py --graphs "$D/graphs.json" --snapshot "$D/snapshot.json" > "$D/match.json"
python3 -B "$A/review.py" > "$D/rechecked.json"
cmp "$D/review.json" "$D/rechecked.json"
bash "$A/check.sh"
```

修复前 check_advisories 接受首轮同号 `1d0df7d3` 原回执（A/before.log）。现从最小后端、映射和唯一成功升级的原件提取消费图摘要，离线核对生产清单与逐入口摘要。本批通过，旧原件、仅补本批清单摘要的旧件、四个逐图替换均拒绝。复算、真实正反例及两组 unittest 共 33 项测试均通过。历史 11 入口沿用原流程。完整交接目录、接入提交及断网托管另验。
