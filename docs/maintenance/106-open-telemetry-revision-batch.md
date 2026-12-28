# 10.6 OpenTelemetry 独立修订批

修订的封存与关联须另核原账及修订账。正式进度以[原账只读状态入口](106-next-release-preparation.md)复核结果为准。

**2026-12-27 关联完成时的历史快照**　原账连续核至 6/52。第 3、4 件 SignalR 已逐件登记两条 `existingEvidence`，第 5、6 件 Log4Net 已逐件关联两条 `pairReference`。新进程复核通过，四件均未重发。当时首阻为第 7 件，只可重评，未获操作许可。

**2026-12-27 02:07 UTC**　[Du.Abp.OpenTelemetry 0.2.0](https://www.nuget.org/packages/Du.Abp.OpenTelemetry/0.2.0) 主包已 Listed。公开下载与独立修订件逐成员一致，仅新增仓库签名。主包 HTTP 200。符号归档及三条服务 PDB 路径均返回 404，不能据此推断从未发送。主包只续验，符号须独立核对。详见[整线观察](106-standard-batch-plan.md)。

## 先核主包，再核符号

| 位置 | 现行规则 | 开发边界 |
| --- | --- | --- |
| 13，`otel-main` | 主包已有公开实物。原账至 12 且两账无对应意向后，可用版本 1，或显式选择版本 2 独立核准封存，再另批关联。仅封存时前缀仍为 12 | [主包交付证明](../../openspec/changes/archive/2026-12-28-verify-106-otel-main-delivery/design.md)按本次公开件和实际作业核查。保留双锁、实物复取、初始化证明和修订身份 |
| 14，`otel-symbols` | 只在 13 已关联后核同批符号。原 13、14 禁发。已有意向查原链，已公开无意向走适用的既存登记，缺证停止 | [独立符号专项](../../openspec/changes/prepare-106-independent-symbol-release/design.md)仅设计确需发送时的处理。主包证明不能替代符号回执、服务 PDB 或发送条件 |

可在第 10 件验收后先按[第 14 位的条件分支](106-next-release-preparation.md#第-14-位的条件分支)盘点历史和独立取件可行性。正式封存、关联和发送仍受上述次序约束。重启复核两份 `revisionReference` 后只可重评 15。

## 独立匿名验收与复读

在发行仓根准备原定稿目录 `BUNDLE`、修订目录 `REVISION` 及 `VERSIONS`，按下表固定摘要核实。另需包含原 `push.log`、`push.exit`、`push.meta` 三件的 `CLI` 目录和不存在的输出目录 `D13`。均使用绝对路径，不经链接。需要七个子模块及历史 Git 对象、SDK 10.0.405、官方 NuGet 匿名读取及动态回环端口。证据目录包含原始私有路径，应独立保管。

```bash
tool=(python3 -ESB eng/publish_106_stable.py verify-otel-main)
"${tool[@]}" --bundle "$BUNDLE" --revision "$REVISION" --versions "$VERSIONS" --cli "$CLI" --output "$D13"
"${tool[@]}" --replay "$D13"
```

[核验器](../../eng/otel_delivery.py)固定三件独立指纹，核一次主包 201、退出 0、目标、文件名、提交摘要、未附送符号及无重试标记。原件没有独立错误流，不推断其为空，不得补造。额外尝试、异物或缺件均停止。主包及前置独立核 Listed、仓库签名、时间戳、所有者、来源与冻结成员。本地修订 PDB 另核配对。[实际消费](106-release-readiness.md#opentelemetry-修订主包验收)只使用 nuget.org 冷还原。匿名验收无需账户、草稿或账本，不会触发上传。

复读只读同一目录内的材料、CLI、下载、签名日志、依赖图、锁、进程及 OTLP 原件，按固定身份重算。不会联网、启动工具或执行证据内的代码，也不会重新检查证书当前信任。失败保留首轮，复验另起新目录。正式封存和关联另按[两次单件操作](106-stable-publishing.md#修订主包的版本-2-证明)独立核准。

## 选择正确的材料

| 角色 | manifest.json 的 SHA-256 | 用途 |
| --- | --- | --- |
| 原定稿 | `40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41` | 修订母本，原序号 13–14 不得直接申请 |
| 工具内置的 `--batch revised` | `b3f7063cce833d4e7030f5d34d2d0f833c46e85d89a47ab3ec25bbbe029dc105` | [历史离线演练](106-stable-rehearsal.md#观测修订与接续)，不能代替下行 |
| 本次公开主包对应的独立修订 | `1fa3f456226e3dd3f65dfc2cda59e22affe184128f7bdf58baef6d44d04466ae` | 核对公开主包及同批待验符号，未授予新的写入许可 |

独立修订的依赖锁 SHA-256 为 `845ebfe710d5ad9c9d30924470aca6e9c5048ae0516b4c4c9356a8e4ac566299`。与定稿相比，仅此主符两件变更，其余 50 件和复用引擎逐字节一致。原标签、正式索引、附件和账本不变。

## 包与依赖登记

以下键来自 `106-open-telemetry-revision-20261224` 的[父清单](106-open-telemetry-revision-parent-manifest.draft.json)、[修订清单](106-open-telemetry-revision-manifest.draft.json)和[账本](106-open-telemetry-revision-ledger.draft.json)草案。草案只保存设计时状态，不作为实物或权限来源，不分配新正式序号。

| 账本键 | 类型 | 包 ID | 版本 | 文件名 | 原序号只读参考 |
| --- | --- | --- | --- | --- | --- |
| `otel-main` | `nupkg` | `Du.Abp.OpenTelemetry` | `0.2.0` | `Du.Abp.OpenTelemetry.0.2.0.nupkg` | 13 |
| `otel-symbols` | `snupkg` | `Du.Abp.OpenTelemetry` | `0.2.0` | `Du.Abp.OpenTelemetry.0.2.0.snupkg` | 14 |

生产来源为 [aspnetboilerplate 的固定提交](https://github.com/dusdong/aspnetboilerplate/commit/9ef84628b87b93579accc0766de9cf542bc49cd8)。以下版本来自独立修订主符两份 nuspec。

- `AspectInjector` `2.9.0`
- `Du.Abp` `[10.6.0]`
- `Hangfire.Core` `1.8.25`
- `Microsoft.Bcl.Cryptography` `11.0.1`
- `Microsoft.Data.SqlClient` `8.0.0`
- `OpenTelemetry.Exporter.OpenTelemetryProtocol` `1.22.0`
- `OpenTelemetry.Extensions.Hosting` `1.22.0`
- `OpenTelemetry.Instrumentation.AspNetCore` `1.22.0`
- `OpenTelemetry.Instrumentation.Hangfire` `1.22.0-beta.1`
- `OpenTelemetry.Instrumentation.Http` `1.22.0`
- `OpenTelemetry.Instrumentation.SqlClient` `1.22.0`

`OpenTelemetry.Instrumentation.Hangfire` 保留 `1.22.0-beta.1` 及原来源与许可说明。核验时同时比对实际还原和插桩运行，不允许移除依赖以换取通过。

## 只读复核

在发行仓根使用[定稿版本表](106-final-materials.md) `VERSIONS`。`OBSERVED` 为独立修订交接目录。先独立核准输入与摘要，再执行下列命令。禁止用刚算出的任意清单摘要替换固定值。

```sh
GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL="" GIT_TERMINAL_PROMPT=0 \
python3 -E -S -B eng/prepare_106_stable_packages.py verify \
  --versions "$VERSIONS" --output "$OBSERVED" \
  --sha256 1fa3f456226e3dd3f65dfc2cda59e22affe184128f7bdf58baef6d44d04466ae
```

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| 未签主包 | 32876 | `ea04461f571cf9ff0f8acbd24af004a6066e7768fad803ed2598a580dcc7497c` |
| 符号包 | 27284 | `1ac8f58c4abf172bc4f5c00fc474446b20c8633839fdbd0e49039c2f972a6ce5` |
| `lib/net10.0/Abp.OpenTelemetry.pdb` | 见归档 | `43ba876b4232ba2b8f53ac68835ba55d95e85fef14a4a2f9c6315747fc4fee05` |

初次只读复验通过，未重新制包、签名或上传。当时待核公开主包的可信签名和实际消费，按公开 DLL 读取 CodeView、校验和及调试标识，匹配修订 PDB 和 Source Link。另查符号是否在途、目标是否占用、现有工具能否绑定独立修订。任何缺证均不得推定可补传。需要调整单件写入路径时另提变更，不建立特殊上传分支。

## 2026-12-26 后续验收

[三件公开联合消费](106-release-readiness.md)中，观测主包已通过仓库验签，实载 DLL 的 SHA-256 为 `6652db1492a7dfeb59c18b096082025fc0b88818da7f80c05cb54e4174524586`，与本地 27 包组合一致。实测 Hangfire 插桩与回环 OTLP 作业跨度。公开 DLL 的调试标识、校验和、嵌源及 Source Link 映射与**本地修订 PDB** 匹配。公开符号仍未取得，未实测远程调试和源码下载。

[接续设计](../../openspec/changes/archive/2026-12-26-enable-106-release-continuation/design.md)只处理已有实物的登记条件。符号若仍未公开，按[第 14 位的条件分支](106-next-release-preparation.md)先查在途与归属。任何新取件与发送设计须另案核准，原附件不得替换或重发。
