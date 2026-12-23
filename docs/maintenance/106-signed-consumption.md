# 10.6 本地签名与实包消费

[原批实测](../../openspec/changes/prepare-106-stable-packages/tasks.md#32-签后交接复核)只归属于原制备清单。原件只读，禁止重签。后续[未签正式候选输入](prepare-106-stable-packages.md)不沿用原批验收结论，以下测试签名入口不能用于正式签发。二十六个新主包使用临时 NuGet 作者签名，`Du.AutoMapper 14.0.2` 原样保留 nuget.org 仓库签名。运行结果单列本地技术验证、各平台实际覆盖、来源与许可待核事项。新件公开仓库签名及公开符号读回仍需正式发行后另验。

## 隔离条件

- 使用 Python 3.12 以上和本机 Docker 的 Linux 环境。核对本机镜像完整 ID 及同架构 Linux SDK 10.0.405 解压目录。工具只读挂载 SDK，禁联网、禁拉镜像和 MSBuild 节点复用。所有工作目录都应为独立新目录，HOME、临时目录与缓存也应独占。
- 准备制备清单及**独立取得**的 SHA-256、历史公开签后主包目录和当前有效的 .NET Linux 吊销缓存。引擎在原信任下通过 NuGet 验签并核仓库来源、所有者、证书指纹和时间戳。若离线缓存缺件或过期，先在独立环境仅按公开证书的分发点补齐有效 CRL，保留失败记录再验证。不得跳过检查。
- 另备平面第三方源，仅放经核准的小写 `id.version.nupkg`。受控 ID 都走独占的签后源。除产品依赖，工程还使用 Hangfire.InMemory 1.0.0 和 Microsoft.EntityFrameworkCore.SqlServer 10.0.16。查询只检查翻译，作业使用进程内存。

## 使用步骤

从发行仓根运行。设置下列变量为本批已核实的目录、镜像 ID 及清单摘要。先用虚构包运行专测。未设置测试环境的普通单元测试会跳过实际签名。

```sh
export SIGNED106_IMAGE="$IMAGE_ID" SIGNED106_SDK="$LINUX_SDK" SIGNED106_TRIAL="$NEW_TRIAL"
python3 -B eng/tests/test_verify_106_signed_consumption.py -v
python3 -B eng/verify_106_signed_consumption.py sign \
  --source "$BUILD_SELECTED" --sha256 "$BUILD_SHA256" --work "$NEW_SIGN" \
  --previous "$PREVIEW_FEED" --crls "$CRLS" --sdk "$LINUX_SDK" --image "$IMAGE_ID"
```

签名前复用制备方检查，核 API 和参数名、DLL 与符号配对。签名进程临时生成代码签名证书，私钥只存在内存。新进程在容器临时证书库加本批公证书，逐件运行 `dotnet nuget verify --all` 并核指纹。只接受临时作者签名未加时间戳的 NU3027 提示。证书有效期约 48 小时，过期后保留原记录并停止使用，不覆盖或重签同一批。逐项核对签名前后内容和原件。失败时查工作目录内的阶段日志和单包验签日志，不能把中间目录当作交接源。

成功后独立核对输出的 `selected/manifest.json` 摘要，再按该摘要接收 `selected` 目录。签后清单保留原件摘要、实际主包摘要、原始制备清单摘要和验证记录。平面源 `feed` 只含主包，另有 `symbols`、`author.pem` 和 `portable`。

```sh
python3 -B eng/verify_106_signed_consumption.py consume \
  --source "$SIGNED_SELECTED" --sha256 "$SIGNED_SHA256" --work "$NEW_CONSUME" \
  --external "$THIRD_PARTY" --sdk "$LINUX_SDK" --image "$IMAGE_ID"
```

在隔离 Linux 容器内开启签名验证，限定两源和空缓存，禁回退。离线还原不请求在线公告，公告核验另列。核对 `consume.log`、`graph.json`、`receipt.json` 及工程还原图，检查 27 件、40 条精确边、第三方来源、依赖图、DLL 输出与实载。引擎的 Microsoft.Extensions.Options 8.0.0 低版本边只按既有 Web 框架裁剪证据处理。回执中 `natural=false` 表示显式补载。动态查询、清洗、对象和集合更新、投影及后台作业需要实际执行。

## 其他平台复跑

核对相同清单和 `portable` 文件摘要，把工程复制到独占目录。先放入限定源的 `NuGet.Config`，再复制 `Probe.csproj.in` 为 `Probe.csproj`，避免工作区自动还原。配置须清空继承源和回退目录，将 27 个 ID 精确映射到签后源，通配符映射到第三方源。工程默认在同目录使用 `cache`，更换位置需在 restore 和 build 同时指定 `-p:RestorePackagesPath`。从工程目录执行以下命令。

```sh
dotnet restore Probe.csproj --configfile NuGet.Config -nr:false -p:NuGetAudit=false
dotnet build Probe.csproj -c Release --no-restore -nr:false
dotnet bin/Release/net10.0/Probe.dll receipt.json
```

按[平台的 NuGet 验签支持范围](https://learn.microsoft.com/en-us/dotnet/core/tools/nuget-signed-package-verification)记录实际检查。仅允许在一次性环境临时信任核准公证书，不修改系统持久信任。macOS 默认还原不提供签名验证证据。未能验证的环境按未验或受阻登记。停止使用时退出隔离环境并取消显式源选择，保持现有组合不变。
