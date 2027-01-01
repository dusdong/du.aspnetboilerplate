# 10.6 稳定候选的签前输入

[制备入口](../../eng/prepare_106_stable_packages.py)从真实生产提交隔离制备 26 对未签归档，另行复用已签引擎。独立复验后冻结签前实物，保留制备时的 10.5.4 基线和已发预览。现行选版见[生产默认组合](106-stable-guide.md#生产默认组合)。此入口不签名、不上传、不触发发行。

## 输入

在发行仓根运行。需要 Python 3.12 以上、Git、.NET SDK 10.0.405 和已初始化的经典仓及 AutoMapper.Collection。使用 UTF-8 JSON。提前确定以下独立输入，摘要均取 SHA-256 小写十六进制。

- `RUN` 指向本批独占空目录，所有工作目录和交接目录都须是新路径。保留失败原件，重试换目录。先设置独立的 HOME 和临时目录。
- `REFERENCE` 指向与[原清单](../../eng/mit14-preview/inventory.json)和[引擎复用记录](../../eng/mit14-preview/reuse.json)匹配的 `feed/` 与 `symbols/` 的父目录。用原始未签预览核对身份、资源和通知。引擎使用已签 14.0.2 和原符号。
- `VERSIONS` 是包 ID 到稳定版本的完整对象。按原 27 件对照表去掉各预览后缀，保留引擎版本，维护者逐项核准。框架 10.6.0、十四组件 0.2.0、集合 11.0.2。映射双包为 net8.0，其余为 net10.0。
- `EXTERNAL` 仅放小写文件名的第三方 nupkg，含 .NET 8 引用包和构建工具。以独立核准的 `LOCK` 文件（文件名到摘要的对象）和 `LOCK_SHA` 核对。查询与清洗要求 System.Linq.Dynamic.Core 1.8.2、HtmlSanitizer 11.0.103、AngleSharp 1.11.3 和 AngleSharp.Css 1.6.1。沿用 Mit14 声明的 OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1 与 Hangfire.Core 1.8.25。NuGet 的 NU5104 提示按原日志保留。
- `OVERLAY` 和 `OVERLAY_SHA` 是已审的后台工作者文件表及独立摘要。以经典仓相对路径为键，值为文件摘要。沿用参数名，仅用于核对[五份源码与模块注册文件](../../aspnetboilerplate/nupkg/README.unified-extensions.md#106-同步工作者的产品决定)。键含 `src/Abp.Extension/` 前缀，按键排序、两空格缩进、LF 结尾，文件 SHA-256 固定为 `ae981c19c51a650e511d5c60c3d5f4654323205ca41f027c4de8c8c65c079033`。禁止由待验源码自行批准新摘要。
- 按登记来源取得发行仓工具提交及其实际 gitlink 指向的经典仓、集合仓提交，核对各自完整提交和树。经典仓 `src/Abp.OpenTelemetry/Setup.cs` 已包含原补丁的精确结果，SHA-256 应为 `f9be46734dc9c2fad77d967f9b271a527ddac6223a2cb5bc989ac15e282ee344`。源码默认路径包含作业插桩。两个阶段均从提交导出，不应用补丁或从工作树补文件。

## 从定稿派生观测修订

本次实物以发行仓 `24ca5bafa6327c5c4968adcd195cc1a66e38da57`、经典仓 `9ef84628b87b93579accc0766de9cf542bc49cd8` 和 `inputs.revision.tools` 登记的工具制备。复验已有实物直接用下方 `verify`。如需复现制备，应在独立检出中恢复上述基线和对应工具并核对摘要。当前开发指针已更新，直接在新提交执行 `revise` 会因生产提交不同而停止。

已持有[定稿原件](106-final-materials.md)时使用这一入口。将 `PARENT` 指向签前定稿目录。版本表不变，离线源补齐声明的第三方件。`LOCK` 使用文件名排序、两空格缩进、LF 结尾的 JSON，核对独立摘要后执行。

```sh
python3 -B eng/prepare_106_stable_packages.py revise \
  --source "$PARENT" --versions "$VERSIONS" --reference "$REFERENCE" \
  --external "$EXTERNAL" --lock "$LOCK" --lock-sha256 "$LOCK_SHA" \
  --work "$RUN/build" --output "$RUN/revised"
```

先完整复验母本，再从相同生产提交导出源码，调用原构建和说明定稿步骤。仅重制 Du.Abp.OpenTelemetry 0.2.0 主包和符号包。第 13、14 件摘要必须变化，另 50 件与复用引擎逐字节一致。`inputs.releaseCommit` 和 `tools` 对应母本，`inputs.revision` 单列母本摘要、包名、修订时发行仓基线、实际制备工具摘要和新锁摘要。修订工具须与该次实际文件逐字节一致。生产源码不使用工作树副本。

用下面的 `verify` 命令将目录换为 `$RUN/revised` 并传入独立核准的新清单摘要。复核后进行[隔离测试签名与消费](106-signed-consumption.md)和[换批离线核对](106-stable-rehearsal.md#观测修订与接续)。旧清单仅按固定摘要复核原依赖和原用语。修订批没有正式发行身份。

## 制备与接收

以下按顺序运行。每阶段都隔离还原和构建，日志与退出码在对应工作目录内的 `logs/` 和 `commands.jsonl`。预先定义上述变量，并在任一步失败时停止。

```sh
set -eu
mkdir "$RUN/home" "$RUN/tmp"
export HOME="$RUN/home" TMPDIR="$RUN/tmp"
tool=eng/prepare_106_stable_packages.py
python3 -B "$tool" prepare --versions "$VERSIONS" --reference "$REFERENCE" \
  --external "$EXTERNAL" --lock "$LOCK" --lock-sha256 "$LOCK_SHA" \
  --work "$RUN/first" --output "$RUN/base"
```

先核 22 对、复用引擎与末行清单摘要，独立交接为 `BASE_SHA`。工作者输入未经核准时停在这里。

```sh
python3 -B "$tool" complete --versions "$VERSIONS" --reference "$REFERENCE" \
  --external "$EXTERNAL" --lock "$LOCK" --lock-sha256 "$LOCK_SHA" \
  --base "$RUN/base" --base-sha256 "$BASE_SHA" \
  --overlay "$OVERLAY" --overlay-sha256 "$OVERLAY_SHA" \
  --work "$RUN/extensions" --output "$RUN/selected"
```

接收者使用制备方独立传递的末行摘要 `MANIFEST_SHA`。只读复核不执行制包命令。

```sh
python3 -B "$tool" verify --versions "$VERSIONS" \
  --output "$RUN/selected" --sha256 "$MANIFEST_SHA"
```

## 签前复验与冻结

1. 按独立摘要核 `manifest.json`、27 个主包、26 个新符号和 40 条精确边。引擎原符号另核。确认 `inputs.releaseCommit` 对应制备提交，`base` 对应其两个生产指针，`changes` 为空。比对两阶段的工具、目标表、离线锁和提交，另核生成配置、还原图、缓存与资源。
2. 每对主包和符号包均须指向实际生产提交。核 DLL 和 Portable PDB、嵌源与生成文档、Source Link 和严格 API。独立复验时对需远端定位的文档匿名取件并核对字节。检查 README、组件说明、nuspec、署名、许可与第三方通知，标明候选状态与实际功能。
3. 核对[专项决定](../../openspec/changes/archive/2026-12-23-resolve-106-worker-provenance/tasks.md)。只有获准的六份独立实现可按现有 MIT 和原通知纳入本批。历史引文及对应旧实现未获新增分发或重新许可批准。签发前复查来源、材料和随包用语。遇输入或通知变化、旧实现回流、新争议或实质相似证据时停止沿用并重审。
4. 通过后独立留存 52 份新归档及其签前摘要、引擎复用凭据和复验结果。后续补记验收时复核制备工具和生产指针未变，继续引用原工具提交。若有不符，保留该批原件和首败，停止选用。冻结后新批已在 Ubuntu ARM64 隔离容器完成[测试签名、包内时间戳和实包消费](106-signed-consumption.md#冻结后新批的本机结果)。各平台按实测范围单列。正式发行须另获授权，届时仍须逐件核对公开仓库签名、时间戳和符号，并用公开实物验证消费。

[原本机候选](../../openspec/changes/archive/2026-12-23-prepare-106-stable-packages/tasks.md#本机制备记录)仅按原清单 SHA-256 `87d1807cee90ae94dc985bc49c3b52169b5245fba0dd73a782bbb77b69478dfa` 执行上述 `verify`。保留七份历史源码差异和扩展、观测包原始来源声明。不得重签、重新制备或沿用其[测试签名回执](106-signed-consumption.md)替代本批验收。
