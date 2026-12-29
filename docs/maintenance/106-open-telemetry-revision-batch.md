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

## 修订前置复核

2026-12-29 在发行仓 `850a154e746020e5929507a5fe57e0d4131a48ee` 的既有入口离线复核。仅复读历史原件和测试隔离副本。未查当前服务、账户或正式账本，未重新构建、执行作业或验签。

### 母本与取件

在发行仓根沿用上文的 `BUNDLE`、`REVISION`、`VERSIONS`、`D13`。按[公开证据和本地消费复读步骤](106-release-readiness.md#在发行仓根复跑)分别核原件，报告摘要从独立留存的记录取得。

```sh
python3 -ESB eng/release_readiness.py --final "$BUNDLE" --revision "$REVISION" --versions "$VERSIONS"
python3 -ESB eng/publish_106_stable.py verify-otel-main --replay "$D13"
```

[材料核验器](../../eng/release_readiness.py)复算生产提交、工具、版本表与[定稿索引](106-stable-publishing.md#定稿与离线复核)，核对两份 nuspec、还原图和锁。27 主包、26 新符号、40 条受控边通过。直接比较原序列 52 件，只有下列两件发生变化。报告的 `revisionUnchangedCount=51` 包含其余 50 件及单独复用的 `Du.AutoMapper 14.0.2` 主包。复用件未进入原序列。

| 只读位置 | 原件字节数 | 原件 SHA-256 | 独立修订字节数 |
| --- | ---: | --- | ---: |
| 13 | 32614 | `9ae1003e9745d2caf4e0285c2b48cdd44a4e76fa425700cca1b5dc655c2c6e07` | 32876 |
| 14 | 27202 | `63bc4d87df2f09df0e51b5837d82e815dcbf16d5fb0c324f6d8b5b6a35dab0b7` | 27284 |

修订摘要见[只读复核](#只读复核)。另核 nuget.org 来源记录、锁内插桩包及其 nuspec，`OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1` 为 Apache-2.0，归档 SHA-256 为 `f60628ba2f1f4fb86abc603f510301a78fafe17f9004feae9a7738faeb106a62`。

[原入口](../../eng/publish_106_stable.py)的 `historical_approval` 按文件名取回上表原摘要，即使传入修订长度和摘要也不会改绑。`approval` 和 runner 在放行前拒绝这两个位置。[账本读者](../../eng/existing_106.py)重读封存、关联索引及原件，[过渡演练](../../eng/rehearse_106_transition.py)拒绝将独立引用带入内置修订批。[既存登记测试](../../eng/tests/test_existing_106.py)和[主包测试](../../eng/tests/test_otel_delivery.py)在隔离目录验证了原意向阻断、封存不推进、重读关联、索引中断及证据篡改拒绝。测试重建账本对象，不代表正式双账复验。

### 分开判定主包与符号

- **13 的历史交付。** 本地 27 包消费原件和[官方源主包历史验收](106-release-readiness.md#opentelemetry-修订主包验收)分别复读通过。后者的探针锁与制包锁分开，52 个还原包、50 个运行包与实载程序集通过。公开 DLL 与本地 PDB 的 GUID、stamp、age、校验和、8 份嵌源和生产提交映射匹配。当前信任和远端源码未重验。原 CLI 仅证明该次主包请求，官方归属和处理均为 `unknown`。
- **13 的后续实测。** 另批使用[独立匿名验收](#独立匿名验收与复读)的新输出目录，空缓存仅从官方源还原，核签后成员、锁、依赖图和实载。按[作业核验器](../../eng/otel_probe.py)核真实 Hangfire 作业成功、回环 OTLP 唯一完成跨度的插桩版本、作业与 trace/span 标识、核心时钟调用落在跨度内且未导出参数标记。保留首败及原始字节。连续至 12 且两账无对应意向后，仍须核初始化依据、当次独占窗口及在途冲突，分别核准封存和关联。版本 2 只适用于此修订主包。
- **14 的历史观察。** 复读 12 月 26 日符号归档 404。12 月 27 日 02:07 UTC 归档重定向后仍为 404，按公开 DLL 的调试标识和校验头核对三条服务 PDB 请求，均为 404。主包复读的 `publicSymbols=unchecked` 与这些独立观察分列。尚缺符号回执、公开归档、服务 PDB、实际源码下载及远程断点验证。以后须逐项核同版符号字节与调试身份，分别实测归档和服务取符号、源码与断点。
- **14 的决策。** 按[条件分支](106-next-release-preparation.md#第-14-位的条件分支)另批核双账、恢复与所有发送通道的完整窗口、官方归属、处理、占用、冲突和在途。已有意向只查原绑定，已受理只续验。已公开且无意向时，须具备官方依据、两次实物核验及无在途无冲突证明才可另批既存登记。只有 13 已关联、确需提供且已证实无意向、无历史发送、无在途、无冲突、目标未占用，才可评估独立发送设计。独立草稿隔离、取件身份和权限均未证实。404 或 409 均不授权发送。两份引用未复验前停止推进 15。
