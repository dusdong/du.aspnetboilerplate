# 公开预发布 `11.0.0-preview.1` 安装与核验

本批 `11.0.0-preview.1` 已公开。框架生产提交为 `42f4ecca481971d0d76009064ab235b77ed48ee2`，SimpleTaskSystem 固定在 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。采用方从公开附注 tag 取得固定指南，从 nuget.org 下载精确版本。当前常规安装使用 R5 指南。[发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v11.0.0-preview.1) · [固定安装与核验](https://github.com/dusdong/du.aspnetboilerplate/blob/v11.0.0-preview.1/docs/maintenance/next-major-preview-public.md) · [修订批次](next-major-preview-revision/receipt.md) · [冻结逐件清单](next-major-preview-inventory.md) · [现行稳定安装](r5-public-install.md)

## 精确引用和普通克隆

准备 Python 3.11 或以上。修订批次最小后端、映射和 Samples 使用 macOS ARM64、SDK `10.0.405` 与 .NET、ASP.NET Core `10.0.16`。令本批 SDK 的绝对路径所在目录位于 PATH 首位。Samples 同库回切另外沿用旧版取件记录的 SDK `10.0.404` 与共享框架 `10.0.15`，并使用可运行 Linux/amd64 容器的 Docker 与固定摘要的 SQL Server 2022 Developer 镜像。按实际宿主记录还原、验签与运行结果。若出现第三方依赖时间戳链失败，保留原始日志，分别登记维护包验签和第三方依赖的严格还原。[适配器分宿主证据](r5-adapter-strict-restore.md)

从公开附注 tag 取已验收的指南与工具。符号源码核验、固定模板映射和 Samples 分别使用相应子模块的 Git 对象。

```sh
git -c core.autocrlf=false clone https://github.com/dusdong/du.aspnetboilerplate.git
cd du.aspnetboilerplate
git -c core.autocrlf=false checkout --detach v11.0.0-preview.1
git -c core.autocrlf=false submodule update --init aspnetboilerplate aspnetboilerplate-samples module-zero-core-template
mkdir -m 700 preview-evidence
```

应用的框架直接引用使用带方括号的精确版本。以下是最小后端的 Web 和 EF Core 两个入口；依赖闭包解析五个本批核心包。使用集中 NuGet 版本管理的应用，把相同范围写入生效的 `Directory.Packages.props`。如果应用还直接引用其他本批框架包，按逐件清单调整其精确版本。经典适配器固定 `Du.Abp.AutoMapper [11.0.0-preview.1]`，沿用 `Du.AutoMapper [14.0.1]` 与 `Du.AutoMapper.Collection [11.0.1]`。[全部框架包与固定依赖](next-major-preview-inventory.md)

```xml
<TargetFramework>net10.0</TargetFramework>

<PackageReference Include="Du.Abp.AspNetCore" Version="[11.0.0-preview.1]" />
<PackageReference Include="Du.Abp.EntityFrameworkCore" Version="[11.0.0-preview.1]" />
```

## 主包与调试符号

主包公开后可单独运行；公开 PDB 可用后加 `--symbols`。工具经官方 V3 包地址、服务及仓库签名索引取件，检查 nuget.org 可信仓库主签名、时间戳、签名内所有者、生产提交和每个冻结成员。符号请求取签后 DLL 的 CodeView 标识，由官方符号服务返回实际 PDB。校验冻结 PDB SHA-256、GUID、stamp 与调试校验和，再对照本次 PDB 解析出的生产提交链接和冻结时真实取件的源码记录。

```sh
python3 -B eng/next_major_public.py verify --package Du.Abp --work preview-evidence/abp-main
python3 -B eng/next_major_public.py verify --package Du.Abp --symbols --work preview-evidence/abp-symbols
python3 -B eng/next_major_public.py check-receipt --package Du.Abp --symbols \
  --receipt preview-evidence/abp-symbols/receipt.json --work preview-evidence/abp-recheck

python3 -B eng/next_major_public.py verify-reuse --package Du.AutoMapper --work preview-evidence/engine
python3 -B eng/next_major_public.py verify-reuse --package Du.AutoMapper.Collection --work preview-evidence/collection
```

其余十包的 ID 见清单。每次为 `--work` 指定一个新目录，保留 `receipt.json`、验签日志、实物、请求状态和 PDB 检查结果。退出 `0` 为通过，`1` 为差异或执行失败，`2` 为官方端点暂不可用。在另一个新目录重新取件，既有回执用于对账。符号 Blob 地址的短时查询参数不会写入回执。逐件表的 `items[].anonymousReceipt` 可以单独保存为 JSON 并传给 `check-receipt`。对账时使用同一官方源重新实际取件。公开安装只需要普通克隆、官方 NuGet 与符号服务，无需冻结 ZIP。保管人可用原 ZIP 复算冻结成员表。[逐件回执](next-major-preview-package-readback.json) · [冻结成员表](next-major-preview-frozen-members.json)

验收全部十一包时，从当前主仓保存[逐件表](next-major-preview-package-readback.json)，或用固定 tag 本身的库存执行 `verify --symbols`。逐件表可以从当前主仓工作树复制到示例的 `preview-evidence/package-readback.json`。从固定 tag 的工作树根目录运行以下对账。

```sh
python3 -B - <<'PYCODE'
import json
from pathlib import Path
import subprocess

evidence = Path("preview-evidence")
table = json.loads((evidence / "package-readback.json").read_text())
for item in table["items"]:
    if item["kind"] != "snupkg":
        continue
    name = item["packageId"]
    receipt = evidence / f"{name}.json"
    receipt.write_text(json.dumps(item["anonymousReceipt"]))
    subprocess.run([
        "python3", "-B", "eng/next_major_public.py", "check-receipt", "--package", name,
        "--symbols", "--receipt", str(receipt), "--work", str(evidence / f"{name}-recheck"),
    ], check=True)
PYCODE
```

## 最小后端和映射

```sh
python3 -B eng/next_major_public_consumer.py backend --work preview-evidence/backend
python3 -B eng/next_major_public_consumer.py mapping --work preview-evidence/mapping
```

每个入口使用新的全局包缓存、HTTP 缓存及独立 `NuGet.Config`。还原只从 `https://api.nuget.org/v3/index.json` 取件。框架维护包以匿名验签的签后摘要核对后才进入构建及业务验证。执行机应能直达官方 V3 地址，遇到地区镜像重定向时使用保留域名及 TLS 验证的官方连接。

五核心签后件齐备后即可运行最小后端，记录 SQLite 写入 HTTP 201、另一作用域 HTTP 200、唯一行及五份实载 DLL。两组独立 `net9.0` 还原用于对照，旧公开组合 `Du.Abp.AspNetCore [10.5.4]` 与 `Du.Abp.EntityFrameworkCore [10.5.1]` 应成功，精确请求两个 `[11.0.0-preview.1]` 应各报 `NU1202`。仅复核旧公开对照可将 `backend` 换成 `old-backend`。映射等 `Du.Abp.AutoMapper`、三个框架依赖和两个沿用映射包均通过公开核验后运行。入口使用固定模板 DTO，检查配置启动、在位对象更新、集合键 10/20/30 的保留或增删、SQLite 查询筛选排序及三行投影。查看报告及实载程序集证据，并登记实际解析包和实载运行时涉及的已知公告。[最小后端的业务判据](../../validation/minimal-backend/README.md) · [映射探针](../../validation/automapper/README.md) · [冻结批次依赖审计](next-major-preview-inventory.md#相关依赖审计)

## Samples 空库安装与隔离 SQL 升级回切

按固定摘要取得演练使用的 SQL Server 镜像。本工具接受 Developer 版许可并为每轮创建专属本机容器、数据卷和测试库。

```sh
docker pull --platform linux/amd64 mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c
mkdir -m 700 preview-evidence/install
python3 -B eng/next-major-samples/replay.py install-public --run preview-evidence/install
```

固定源码分别导出到两个新目录。Migrator 和 Web.Host 各用独立空缓存，仅从 nuget.org 还原。Migrator 对新库应退出 0，独立 SQL 应读到 29 条固定迁移。Host 绑定环回地址，其 Swagger JSON 应返回 200。随后验证默认租户的合成用户写入、匿名 401 与同查询授权 200。两入口分别核对 8 件与 11 件框架包、两件独立映射包、签后缓存、发布 DLL 和实载或仅发布状态。成功或失败后的资源终态见 `install-public/cleanup/resources.json`。空库安装所需材料均可从公开入口或本机环境取得。

升级演练另需保管方提供两份固定旧版 .NET 10 发布原件及取件索引。按旧版交接说明填入本机绝对路径，确认与当轮独立摘要一致。将 `baseline_dotnet` 指向独立旧版安装根的 `dotnet`。用 `"$baseline_dotnet" --list-runtimes` 确认该根的 .NET 和 ASP.NET Core 都为 `10.0.15`。混装 `10.0.16` 的系统根可能在旧进程启动时因共享框架版本冲突退出 156。候选仍使用 PATH 首位的 `10.0.405`。从成功基线保留的同一隔离 SQL 实例继续。

```sh
mkdir -m 700 preview-evidence/upgrade
python3 -B eng/next-major-samples/replay.py baseline --run preview-evidence/upgrade --dotnet "$baseline_dotnet" \
  --old-index "$old_pickup_index"
python3 -B eng/next-major-samples/replay.py upgrade --run preview-evidence/upgrade --public
```

基线以旧 Host 写入 K1，另库实际恢复备份并以旧 Host 和独立 SQL 读回。公开版 Migrator 接管原隔离库，公开版 Host 复验 K1 的匿名 401、授权 200，创建 K2 后在新请求读回。回切用原旧 Host 在同库核对 K1、K2，以及独立 SQL 的数据库身份、29 条迁移历史和库结构。若恢复升级前备份，恢复点只含 K1，K2 需由采用方处置。包还原准备失败时，确认原基线可继续后用新的 `--attempt 2` 重试。取消此轮时执行 `python3 -B eng/next-major-samples/replay.py cleanup --run preview-evidence/upgrade`。[旧发布物取件格式](../../eng/r5-samples-runtime/README.md) · [本地冻结批次的升级与回切实测](next-major-samples.md)

## 校验附件

[下载公开校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v11.0.0-preview.1/next-major-preview-public-checks.json)。匿名下载 SHA-256 为 `507d08df075383747594f33f7582ab08aab19f5c86245d96dc94d7c3675dc792`。可与[仓内同字节副本](next-major-preview-public-checks.json)对比。十一份签后主包与十一份公开 PDB 已完成实际下载、验签和冻结对账，消费证据与独立复核均已登记。[发行回执](next-major-preview-release.md) · [逐件上传与匿名回读](next-major-preview-package-readback.json)

本轮 macOS ARM64 使用 `10.0.405`，四个候选入口实际解析 48、46、94、66 包，按 NuGet 全球公告水位 `2026-12-11T05:33:20.636857Z` 均无匹配项。最小后端与 Samples Web.Host 选择 `Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.16`，后者同时选择并发布 `Microsoft.Bcl.Cryptography 10.0.16`，本轮 Host 探针未触发该程序集的实载。四入口分别实载 .NET 与 ASP.NET Core `10.0.16`。本机默认 V3 地址曾重定向到尚未同步的区域镜像，本轮通过官方全球端点完成原域名与 TLS 校验，还原源仍为 `https://api.nuget.org/v3/index.json`。[依赖修订结果](next-major-preview-inventory.md#依赖修订结果)

最小后端返回 201/200，另一作用域与独立只读 SQLite 均读出唯一记录，五个框架 DLL 实载。旧目标两个精确预发布引用均返回 `NU1202`，旧公开组合成功还原。映射检查配置启动、在位对象、集合键 10/20/30 的更新和三行 SQLite 投影。空库安装得到一条业务记录，升级回切得到 K1 和 K2。隔离 SQL Server 的应用请求和独立 SQL 对账 29 条迁移及同库身份，升级前备份在不同数据库身份实际恢复。旧 Host 用专属 `10.0.15` 宿主回切原库，读回两条记录。两轮专属 SQL 容器、数据卷与运行副本均已清理。

2026-12-11 的旧版入口正例使用两件冻结原件。复跑时另取该版本的两件原件，按历史交接记录核验摘要，令 `old_frozen` 指向该目录。旧版核验在 macOS ARM64、SDK `10.0.404` 的官方 HTTPS 路线上实跑，签后摘要为 `1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180`，PDB 摘要为 `fff1f3b8265ee1553034ff40aab19d5269d29cc004d66069c5fb25f0716ce603`。[旧版沿用的冻结原件与签后证据](r5-mapper-4604-public-handoff.md#主包受理与签后回执) · [旧版符号回执](r5-mapper-4604-public-handoff.md#符号包回执)

```sh
python3 -B eng/next_major_public.py old-control --work preview-evidence/old-mapper \
  --frozen-main "$old_frozen/Du.AutoMapper.14.0.2.nupkg" \
  --frozen-symbols "$old_frozen/Du.AutoMapper.14.0.2.snupkg"
```
