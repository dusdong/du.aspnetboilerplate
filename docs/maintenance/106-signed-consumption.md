# 10.6 本地签名与实包消费

[原批实测](../../openspec/changes/archive/2026-12-23-prepare-106-stable-packages/tasks.md#32-签后交接复核)只归属于原制备清单。原件只读，禁止重签。后续[未签正式候选输入](prepare-106-stable-packages.md)不沿用原批验收结论，以下测试签名入口不能用于正式签发。二十六个新主包使用临时 NuGet 作者签名，`Du.AutoMapper 14.0.2` 原样保留 nuget.org 仓库签名。运行结果单列本地技术验证、各平台实际覆盖、来源与许可待核事项。新件公开仓库签名及公开符号读回仍需正式发行后另验。

## 隔离条件

- 使用 Python 3.12 以上和本机 Docker 的 Linux 环境。核对本机镜像完整 ID 及同架构 Linux SDK 10.0.405 解压目录。工具只读挂载 SDK，禁联网、禁拉镜像和 MSBuild 节点复用。所有工作目录都应为独立新目录，HOME、临时目录与缓存也应独占。确认宿主与容器时钟同步。
- 准备制备清单及**独立取得**的 SHA-256、历史公开签后主包目录和当前有效的 .NET Linux 吊销缓存。引擎在原信任下通过 NuGet 验签并核仓库来源、所有者、证书指纹和时间戳。若离线缓存缺件或过期，先在独立环境仅按公开证书的分发点补齐有效 CRL，保留失败记录再验证。不得跳过检查。
- 另备平面第三方源，仅放经核准的小写 `id.version.nupkg`。受控 ID 都走独占的签后源。除产品依赖，工程还使用 Hangfire.InMemory 1.0.0 和 Microsoft.EntityFrameworkCore.SqlServer 10.0.16。查询只检查翻译，作业使用进程内存。

## 使用步骤

从发行仓根运行。设置下列变量为本批已核实的目录、镜像 ID 及清单摘要。先用虚构包运行专测。未设置测试环境的普通单元测试会跳过实际签名。须在真实环境确认虚构包双证书验签、独立时间戳检查、异常拒绝、冷还原和缓存归档比对均通过。

```sh
export SIGNED106_IMAGE="$IMAGE_ID" SIGNED106_SDK="$LINUX_SDK" SIGNED106_TRIAL="$NEW_TRIAL"
python3 -B eng/tests/test_verify_106_signed_consumption.py -v
```

确认本批获准隔离验证且尚未签过，再执行以下命令。只给每件新主包的独立副本签一次。

```sh
python3 -B eng/verify_106_signed_consumption.py sign \
  --source "$BUILD_SELECTED" --sha256 "$BUILD_SHA256" --work "$NEW_SIGN" \
  --previous "$PREVIEW_FEED" --crls "$CRLS" --sdk "$LINUX_SDK" --image "$IMAGE_ID"
```

签名前复用制备方检查，核 API 和参数名、DLL 与符号配对。先在原信任下独立验引擎。签名进程临时生成独立的代码签名和时间戳证书，两把私钥仅存在内存。每个作者签名附加一个包内 RFC 3161 时间戳。隔离时间戳机构（TSA）使用本机 UTC，只验证协议、签名绑定和临时信任，不能证明外部授时。

新进程分别在临时代码签名根包和时间戳根包中追加本批作者和 TSA 公证书，保留 SDK 原始根。前者放在容器临时文件系统，后者以只读挂载覆盖本容器的 `trustedroots/timestampctl.pem`。逐件运行 `dotnet nuget verify --all` 核对两个指纹，拒绝任何验签警告，包括无时间戳的 NU3027。另读实包，在 `timestamps.jsonl` 中核令牌摘要、TSA、作者签名绑定、时间和有效期。对照 `window.json`、`verification/`、`engine.log` 和签名前后成员。两证书约 48 小时有效，任一过期即停止使用。中途失败时保留原件和首败，不得重签、拼批或将中间目录作为交接源。首次无时间戳的历史记录仅按原提交只读复核。

成功后独立核对输出的 `selected/manifest.json` 摘要，再按该摘要接收 `selected` 目录。签后清单保留原件摘要、实际主包摘要、原始制备清单摘要和验证记录。平面源 `feed` 只含主包，另有 `symbols`、`author.pem`、`tsa.pem` 和 `portable`。清单 `evidence` 登记两份 PEM 文件摘要和签名窗口。新件 `signature` 登记两张 DER 证书的 SHA-256、原始令牌 SHA-256、UTC 时间、有效截止时间以及签名成员、实物和日志摘要。

```sh
python3 -B eng/verify_106_signed_consumption.py consume \
  --source "$SIGNED_SELECTED" --sha256 "$SIGNED_SHA256" --work "$NEW_CONSUME" \
  --external "$THIRD_PARTY" --sdk "$LINUX_SDK" --image "$IMAGE_ID"
```

在隔离 Linux 容器内开启签名验证，限定两源和空缓存，禁回退。离线还原不请求在线公告，公告核验另列。核对 `consume.log`、`graph.json`、`receipt.json` 及工程还原图，检查 27 件、40 条精确边、第三方来源、依赖图、DLL 输出与实载。引擎的 Microsoft.Extensions.Options 8.0.0 低版本边只按既有 Web 框架裁剪证据处理。回执中 `natural=false` 表示显式补载。动态查询、清洗、对象和集合更新、投影及后台作业需要实际执行。

观测修订的消费探针使用回环 OTLP/HTTP 接收器。启用追踪，执行带合成参数的内存作业，核对 `jobSpans=1`、名称 Hangfire、无参数标记、无导出错误。核实插桩及 Hangfire.Core 的版本、缓存、输出和实际加载。另按[源码验证](../../aspnetboilerplate/nupkg/README.source106.md)核对关闭时无外发及三信号，不将显式补载计作业务调用。若仅需修正消费探针，在独立目录保留原签后包、符号、证书和回执的字节，记录来源签后清单摘要、独立消费输入及新摘要，重新复验和消费。禁止为此重签。

## 冻结后新批的本机结果

2026-12-23，[签后清单、证书及验证记录](../../openspec/changes/archive/2026-12-23-verify-106-signed-consumption/tasks.md#冻结后新批结果)对应制备清单 `ad6d2586…84f72f0`。26 份测试签名均含已核验的包内时间戳，临时证书于 2026-12-25 02:13:10 UTC 到期。Ubuntu ARM64 容器从空缓存还原签后清单 `e922207b…0aa3282`，184 件与来源、40 条受控边及程序集摘要一致，Release 编译和行为验证通过。该结果限隔离测试信任。

即使 NuGet 命令返回成功也要检查签名警告。虚构包缺时间戳时验签只报 NU3027，缺 TSA 信任时冷还原只报 NU3042。遇到这些情况应保留原日志并停止交接。

## 其他平台复跑

核对相同清单和 `portable` 文件摘要，把工程复制到独占目录。先放入限定源的 `NuGet.Config`，再复制 `Probe.csproj.in` 为 `Probe.csproj`，避免工作区自动还原。配置须清空继承源和回退目录，将 27 个 ID 精确映射到签后源，通配符映射到第三方源。工程默认在同目录使用 `cache`，更换位置需在 restore 和 build 同时指定 `-p:RestorePackagesPath`。从工程目录执行以下命令。

```sh
dotnet restore Probe.csproj --configfile NuGet.Config -nr:false -p:NuGetAudit=false
dotnet build Probe.csproj -c Release --no-restore -nr:false
dotnet bin/Release/net10.0/Probe.dll receipt.json
```

按[平台的 NuGet 验签支持范围](https://learn.microsoft.com/en-us/dotnet/core/tools/nuget-signed-package-verification)记录实际检查。仅允许在一次性环境临时信任核准公证书，不修改系统持久信任。macOS 默认还原不提供签名验证证据。Windows 默认信任结果与进程内限定信任复核分列。未能验证的环境按未验或受阻登记。停止使用时退出隔离环境并取消显式源选择，保持现有组合不变。

测试签名件禁止上传。后续获独立授权后，正式发行只从冻结的未签新件开始。沿用 NuGet.org 仓库签名，匿名取回后逐件核官方签名、来源、证书、时间戳、载荷和符号，再用公开实物验证实际消费。
