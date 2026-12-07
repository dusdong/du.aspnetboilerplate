# R5 公开补丁后的首轮维护审查

**发行后状态（2026-12-06，审查 6/6 已本地归档）**　直接引用 `Du.AutoMapper 14.0.2` 的入口无需再发补丁，完整框架继续以 `v10.5.4` 为公开基线。本轮十个入口中，八个按已验配置无需补丁，两版适配器因严格还原缺口暂不能判定。主仓公开反馈没有新增联动需求。.NET 9 的两个固定部署入口仍需迁移，CVE-2026-56158 的现代 .NET 范围待补证。[本轮逐入口决定](#2026-12-06-独立引擎发行后首轮决定) · [本轮来源及下轮检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) · [上一轮签后事件](#2026-12-05-签后映射事件复审)

2026-11-27，公开 `v10.5.2` 的四个入口均选用三份新映射包，十份沿用包与 R4 签后实物逐字节一致。与 `v10.5.1` 相比，每个入口有三个解析版本、四条精确版本约束和三个所选 DLL 的摘要变化。**本轮维护包无需补丁。** 存量 .NET 9 部署仍需迁移到受支持的 .NET 10 组合，CVE-2026-56158 的精确组件和版本范围待核实。[R5 发行验收](r5-public-release.md) · [上轮审查及续查位置](r5-runtime-migration-review.md)

## 公开发行与源码

2026-11-27 02:52–02:53 UTC，从 `dusdong/du.aspnetboilerplate` 的 Git 引用及匿名 GitHub API 回读标签、发行记录和源码树。附注 tag 和解引用对象与本地 Git 一致。R5 Release `460000507` 于 `2026-11-27T01:31:09Z` 公开，唯一上传附件 `R5-PACKAGE-CHECKSUMS.json` 的实际字节与 Release API 摘要一致。R4 的 Release `458933029` 及其校验附件也重新读回。固定安装指南的提交为 `ab4957bb0326a3754ffc5b50cdbdf1244f411dfd`，文件 SHA-256 为 `6d2ede2a0cfa55040319cee9a31740d9b0c7e3cab07eaeb17d50b9fd9920265d`。R5 的主仓收尾提交为 `0d42db5eb4ff620863b5f58c7eb9c675c2f67d87`。[R5 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.2) · [R5 公开附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.2/R5-PACKAGE-CHECKSUMS.json) · [R4 公开附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.1/R4-PACKAGE-CHECKSUMS.json) · [固定安装指南](https://github.com/dusdong/du.aspnetboilerplate/blob/ab4957bb0326a3754ffc5b50cdbdf1244f411dfd/docs/maintenance/r5-public-install.md)

| 发行 | 附注 tag 对象 | 解引用提交 | 校验附件 SHA-256 |
| --- | --- | --- | --- |
| `v10.5.1` | `338cc2c83bc61c06047f4f98298aec629c8ca781` | `5758c8186b68dcc42ecc90164cf9d3f53cf3345e` | `c3a905b6a6373a59236214f94fce953abb530fc61c80a7fe94ff99f028f534b0` |
| `v10.5.2` | `b08cd8ae03cb47bc6f01fa0a0d0065efc3c78b43` | `cebc3e38a511783092963893bf5ad3161d0f0a19` | `be08d2d354d71dcb09802f8161496f213ebdd257826ed5adbf6af77fe9000dd5` |

发行树中三个生产 gitlink 和固定模板均与公开附件一致。R5 的四个远端源对象与本地相同提交的 Git 树对账通过。三仓 R5 源码均包含表中的原上游基点。包公告按清单中的发行 ID/版本和原上游 ID/版本分别匹配。[上游基点登记](release-baseline.json) · [原包 ID 说明](r5-first-maintenance-review.md#发行版本和上游基点)

| 组件 | R4 gitlink | R5 gitlink | R5 Git 树 | 原上游版本和基点 |
| --- | --- | --- | --- | --- |
| `aspnetboilerplate` | `bed57726b56f6f9de5c2d82e8dbe55e0130bddd0` | `7933e71f5646d2447af3502ecbea9a3f1aba8184` | `8b93fc58f7a8a4ba3d8f79870af270dba0707bc9` | `v10.5.1` · `6c4580c5e7ea41154696c071a53fd200059a768b` |
| `AutoMapper` | `f646d492df918d27b9ac96c086933570965efef3` | `54f6277af80783e5d07e896f75df0dcc0c4b4502` | `fd695a05ec9f7039ecddebc8f18875dd5c57f795` | `v14.0.0` · `bf76a5819e1bad7af7db5382bf0f3a0178048a15` |
| `AutoMapper.Collection` | `306b49d7a59b7335a61d8116e1ab2f623a04740e` | `d22aaf58469d760502864fbb6f575b6505dd8334` | `0131ed22f1de1fbd8f05115e6e7da8cc1a3d59ed` | `v11.0.0` · `eafbf005becf73f989e1b1c0d52e8699439f837c` |
| `module-zero-core-template` | `2e9536872673a7ff1986a19e798c51684d16afe5` | `2e9536872673a7ff1986a19e798c51684d16afe5` | `b6a9e7386e3073e820eed83fe418d6c6096468bc` | 固定消费提交 |

## 主包与签后实物

按公开附件列出的精确 ID 和版本，从 nuget.org V3 匿名下载两版合计 16 个不同主包，验证网络将内容请求转到 `nuget.azure.cn`。签后 SHA-256 与公开附件、原下载登记及各入口缓存一致。实包 nuspec 的 ID、版本、仓库和提交逐项对账。原仓库签名与时间戳验签证据通过相同归档摘要沿用，本轮回读签名成员并比对已登记的成员摘要。三份新主包与冻结上传件的逐成员差异仅为仓库签名成员。三个公开 PDB 的验收沿用发行记录。[发行实物与符号验收](r5-public-release.md) · [冻结批次及生产来源](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/source-and-engine-validation.md#三包待发批次)

| 发行 ID | R4 → R5 | R5 签后 SHA-256 | R4 签后 SHA-256 |
| --- | --- | --- | --- |
| `Du.Abp` | `10.5.1`（沿用） | `25f28a24f254242062dd2f3832137fc32c4196237a22e693afb987af578d3141` | 同 R5 |
| `Du.Abp.AspNetCore` | `10.5.1`（沿用） | `3d96f4a90472e9f627b761a99f1ef38a84c14cf20a33432d362aabafb2226a22` | 同 R5 |
| `Du.Abp.AspNetCore.SignalR` | `10.5.1`（沿用） | `37cc883ba582f327dc9e8b0c1038a5ce72b847da99ca9fcdc546be16dbcf3ac5` | 同 R5 |
| `Du.Abp.AutoMapper` | `10.5.1` → `10.5.2` | `0dff890160a7d7acfdea7a45fb642fdb8f753185810abd28f5c53599b33a660a` | `e66ee4cf3dd053c478ddbdb5bf227b7ee55d43bcc67694d5ed245ab9d4842a24` |
| `Du.Abp.Castle.Log4Net` | `10.5.1`（沿用） | `c39cc82003dad710176a3a11d550e6f7243787b6e4486ca04f0507952e24b114` | 同 R5 |
| `Du.Abp.EntityFramework.Common` | `10.5.1`（沿用） | `14c3269f6151cc795290beb8d94b0e781d47c9621f5850049ca5f78b6db748c6` | 同 R5 |
| `Du.Abp.EntityFrameworkCore` | `10.5.1`（沿用） | `4c5d0d45bd2b32d364463942e077013f6cdc54c078d075edfda947fb5ea493d8` | 同 R5 |
| `Du.Abp.Web.Common` | `10.5.1`（沿用） | `355b22c605d4cc425a3971286e210885d46a2f581e6f9b64d6cd0e49c915f587` | 同 R5 |
| `Du.Abp.Zero.Common` | `10.5.1`（沿用） | `33b2293af780bcaa2184c7fd7e6d49efd0f614be74ce82fbe5f69ba6d2ba3d8e` | 同 R5 |
| `Du.Abp.ZeroCore` | `10.5.1`（沿用） | `9d6813a02d146f7e8606b706fb5ee27904a29ea8f983accccab149e194257742` | 同 R5 |
| `Du.Abp.ZeroCore.EntityFrameworkCore` | `10.5.1`（沿用） | `f7cd57d79039cd4f07368bbde08afd7efa7be1adc1e1a042628790c71e4c7285` | 同 R5 |
| `Du.AutoMapper` | `14.0.0` → `14.0.1` | `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4` | `9edf3c6163f6d27c7a7c2805c1915a3762bf44ad2ab186ab9a406d7e9925b253` |
| `Du.AutoMapper.Collection` | `11.0.0` → `11.0.1` | `1a18668579da5051d6df46d7c7b00afd3186ab50a41df3bd5a91a64db2532004` | `e7428f19a8960806c39fe624601ebb7ebb7462c9a1c7e2de6801af7aa59e8d19` |

在 R5 的三份新实物中，引擎 nuspec 直接登记生产提交 `54f6277a`。Collection 和适配器的 nuspec 分别登记编译基点 `306b49d7` 和 `bed57726`，归档中的可重放补丁与其生产 gitlink 树相同，冻结批次复核通过。十个沿用包继续绑定 R4 的 `bed57726`。相对 R4，引擎的 `CollectionMapper.CheckContext` 优先尝试成员 `TypeMap` 的上下文，再回落至元素映射。Collection 和适配器的源码差异在打包属性、清单说明及精确依赖约束。适配器对 `Du.Abp [10.5.1]` 的边保持原版本。[引擎生产代码](https://github.com/dusdong/AutoMapper/blob/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper/Mappers/CollectionMapper.cs) · [Collection 生产项目](https://github.com/dusdong/AutoMapper.Collection/blob/d22aaf58469d760502864fbb6f575b6505dd8334/src/AutoMapper.Collection/AutoMapper.Collection.csproj) · [适配器打包属性](https://github.com/dusdong/aspnetboilerplate/blob/7933e71f5646d2447af3502ecbea9a3f1aba8184/nupkg/r4-candidate.props) · [冻结补丁与编译基点](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/source-and-engine-validation.md#三包待发批次)

## 四入口的原始还原图

R5 四张图取自 2026-11-27 `01:11:09–01:13:50Z` 同一次公开源同库升级。原始目录为验证机主仓的 `.git/publish-r5-mapping-patch/publisher-consumption/runs/r5-template-upgrade-h1h2hp6e/`。父 `report.json` 的 SHA-256 为 `52d456199c6baf76a6ed27941a5b6bdd24ffe58eeeef868bc7e94f24bd339de8`，与公开附件及消费归档一致，26 个阶段通过且退出 0。它引用的 `net9-build/report.json` 的 SHA-256 为 `747664b613d6885f69cb4ad3c39836d08070c0405a579fe5bc02f26b1faf6256`，9 个阶段通过且退出 0。两代均使用固定模板、SDK `10.0.404`、macOS ARM64、SQL Server 2022 Developer `16.0.4236.2` 与同一套冻结 Angular production 产物。发布者新装和独立新装的报告也与公开附件对账，四入口差异以同库升级的原图计算。[R5 发布者与独立消费者验收](../../openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/consumption-validation.md)

R4 对照使用 2026-11-26 `03:42:45–03:45:36Z` 的原公开升级，验证机主仓的 `.git/publish-r4-first-public-release/package-6/upgrade/runs/r4-template-upgrade-public-vjc1kvc3/`。其 `report.json` 的 SHA-256 为 `ef4a2787d6cc840d25584ea2232415289a3d1eeb625db776db98f5e5187287f9`，26 个阶段通过且退出 0。表中原图位置相对各自通过轮目录。八张原图均匹配各自原报告登记的摘要。[R4 原图及历史实测](r5-runtime-migration-review.md#公开发行和历史证据)

| TFM / 入口 | 原图相对路径 | R4 SHA-256 | R5 SHA-256 |
| --- | --- | --- | --- |
| `net9.0` Web.Host | `net9-build/raw-assets/Web.Host.project.assets.json` | `f5f82d02bd0aa299355492c98c34bda407197ac1ef94bb1f247bb7441d705b1f` | `91148034cf51ceb01517f2c50d12a4ed973d93a78dcbd5492837de0264b53b72` |
| `net9.0` Migrator | `net9-build/raw-assets/Migrator.project.assets.json` | `e6bd8aa48ea2b0fdabb25ee0d73a5bbddcb45212c2def80e6f59d31ab1fc1f53` | `2c755b7c853bdcc8079b54e1f3c69075f3509a71aafe1db1f243ca159f0abafb` |
| `net10.0` Web.Host | `raw-assets/Web.Host.project.assets.json` | `cca797926ef2ed31631d7d10f07e9b52d74e7c84042191681d2d1c45a8bd9321` | `7f6a2423465beca5de2fe2176509c0c04d245e49fc18ba42a238184e3dc22a54` |
| `net10.0` Migrator | `raw-assets/Migrator.project.assets.json` | `ebd39927a4102e1ccaf0fa4c1c3073c96182bad68733d49136d7da9b827e7b86` | `fb01882114f88ca0f4f3ba32217ab24bb8defb854258c839fb2eca4f3db45c69` |

### 解析版本、依赖边和所选资产

R5 清单共 357 条入口记录及 194 个不同的发行 ID/解析版本组合，维护包各行也包含原上游 ID、版本和完整基点 SHA。按 `tfm`、`entry`、`reference` 可分别列出每个入口的直接和传递依赖。每包给出应用或 EF Core Design 工具链的最短引入路径，并标出所选 analyzer 和 Release 输出是否含该包资产。直接依赖取入口工程的 `project.frameworks[TFM].dependencies`，跨项目引入属于入口的传递依赖。[R5 四入口清单](r5-public-patch-dependencies.tsv) · [R4 四入口清单](r5-first-maintenance-dependencies.tsv)

| TFM / 入口 | 包数（直接 / 传递，其中维护包） | 图的边数 | R4 → R5 变化（包版本 / 边 / 编译 DLL / 输出 DLL） |
| --- | --- | ---: | --- |
| `net9.0` Web.Host | 116（2 / 114，其中 13） | 216 | 3 / 4 / 3 / 3 |
| `net9.0` Migrator | 81（1 / 80，其中 10） | 148 | 3 / 4 / 3 / 3 |
| `net10.0` Web.Host | 94（2 / 92，其中 13） | 163 | 3 / 4 / 3 / 3 |
| `net10.0` Migrator | 66（1 / 65，其中 10） | 115 | 3 / 4 / 3 / 3 |

复算时分别读取各图的 `targets[TFM]`，按 ID 忽略大小写关联已解析键。边按父节点 ID、子节点 ID 对齐，比较声明区间和解析版本，包含入口的直接包及项目引用边。用 `assets-inventory.json` 与各入口的 `*-output.json` 比较实际编译引用、analyzer 及输出资产的归属包 ID、包内路径和 SHA-256。R4 提取结果与既有清单逐行一致。四个入口的包 ID 集和边的父子关系均相同，新增、移除各为 0。其余包解析版本及图中内容 SHA-512 均一致。构建所选 analyzer、项目所需共享框架声明和 SDK 编译包相同。`net9.0` 的 targeting packs 和 macOS ARM64 apphost 的 `9.0.23` 只用于构建，R4、R5 的缓存路径不同而版本与摘要一致。[资产与构建核对实现](../../eng/r3_web_host.py) · [维护包输出及进程核对实现](../../eng/r4_template_assets.py)

三份新包在两代两入口都经 `Core` 进入，属于入口的传递依赖。最短路径分别经 `Web.Host > Web.Core > Application > Core` 和 `Migrator > Core` 到达适配器。引擎可由适配器直接引入，也可经 Collection 引入。四张图的精确声明与解析变化如下。

| 父节点 → 子包 | R4 请求 / 解析 | R5 请求 / 解析 |
| --- | --- | --- |
| `Core` → `Du.Abp.AutoMapper` | `[10.5.1]` / `10.5.1` | `[10.5.2]` / `10.5.2` |
| `Du.Abp.AutoMapper` → `Du.AutoMapper` | `[14.0.0]` / `14.0.0` | `[14.0.1]` / `14.0.1` |
| `Du.Abp.AutoMapper` → `Du.AutoMapper.Collection` | `[11.0.0]` / `11.0.0` | `[11.0.1]` / `11.0.1` |
| `Du.AutoMapper.Collection` → `Du.AutoMapper` | `[14.0.0]` / `14.0.0` | `[14.0.1]` / `14.0.1` |

引擎 nuspec 继续声明 `Microsoft.Extensions.Options 8.0.0`。两代的对应处理与 R4 一致。`net9.0` 由现有包图解析该依赖，`net10.0` 的 NuGet 裁剪后由 `Microsoft.AspNetCore.App.Ref` 提供同名编译引用。两代四入口中的映射包资产路径和角色一致，下表列出编译引用与 Release 输出中改变的全部包 DLL。新摘要以签后主包成员、冻结成员、构建记录和 Release 文件对账。

| 两代四入口的编译 / 输出 DLL | 选择的包内路径 | R4 SHA-256 | R5 SHA-256 |
| --- | --- | --- | --- |
| `Abp.AutoMapper.dll` | `lib/net9.0/Abp.AutoMapper.dll` | `87e3cbbe1a600adb8b4cd51feb638ef0271d75a7126b6d7f7a85c8f96cadf07f` | `82bb376e405ba42dbbe2bd7caab4590691a0374bb4e0772797cbf3e24cb95137` |
| `AutoMapper.Collection.dll` | `lib/net8.0/AutoMapper.Collection.dll` | `8f64b1194121a7dd5be23d6bffa7456765590905f2ae5dff5414bcc9f5adfd58` | `0d942343005bb358f381fb9d09543a04d66affd7a90029cb4a8ef33ad457ca2e` |
| `AutoMapper.dll` | `lib/net8.0/AutoMapper.dll` | `12fcba523f7f7199215764b29c5d330aa363c433fa14d4e72257ce835a87e5e1` | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` |

### 历史进程实际加载

本节取原运行的启动选择、`*-loaded.json` 与进程资产回执。共享框架分别用 `System.Private.CoreLib` 与 Web.Host 的 `Microsoft.AspNetCore.Hosting`、Migrator 的 `Microsoft.AspNetCore.Identity` 核对实际加载路径。EF Core 和 SQL Server Provider 则按各入口加载 DLL 与其 Release 包资产对账。四入口所用共享框架及这两项应用资产版本均与各自 R4 进程一致。[R4 历史进程](r5-runtime-migration-review.md#公开发行和历史证据) · [R5 消费报告](../../openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/consumption-validation.md)

| TFM / 入口 | R5 历史 PID / 退出码 | 实际 .NET / ASP.NET Core | 实际 EF Core / SQL Server Provider | 三个映射 DLL 的实际证据 |
| --- | --- | --- | --- | --- |
| `net9.0` Web.Host | 75217 / 0 | `9.0.10 / 9.0.10` | `9.0.18 / 9.0.5` | 加载引擎及适配器，Collection 出现在输出中 |
| `net9.0` Migrator | 75158 / 0 | `9.0.10 / 9.0.10` | `9.0.18 / 9.0.5` | 三份均出现在输出中 |
| `net10.0` Web.Host | 75529 / 0 | `10.0.15 / 10.0.15` | `10.0.15 / 10.0.15` | 加载引擎及适配器，Collection 出现在输出中 |
| `net10.0` Migrator | 75503 / 0 | `10.0.15 / 10.0.15` | `10.0.15 / 10.0.15` | 三份均出现在输出中 |

本轮依据同输入的历史通过轮核对资产与进程证据。两代各自的支持范围、同库迁移和恢复点适用条件见发行验收。校验附件、公开主包、报告摘要、八张原图、按入口的可复算差异和实际命令记录保存在验证机主仓的 `.git/review-r5-public-patch-baseline/package-1/`。

## 三仓六分支与上轮未决项

2026-11-27 `03:08:32–03:09:27Z` 回读公开 GitHub API，起点为上轮六个完整 SHA。Git HTTPS 查询连接超时，已通过官方精确 Git 引用接口和完整标签分页补足。六条分支均新增 0 个提交。相关标签与上轮登记的解引用对象一致。三仓 Release 页分别返回 `100+100+51 / 58 / 15` 条，发行时间、说明和记录无新增、移除或修订。标签页分别为 `100+100+55 / 72 / 29` 条。仓库公告页分别为 `0 / 3 / 0` 条，三条 AutoMapper 公告的范围、修订和撤回状态均与上轮一致。[上轮截止](r5-runtime-migration-review.md#三仓六分支续查) · [经典框架发行与标签](https://github.com/aspnetboilerplate/aspnetboilerplate/releases) · [AutoMapper 发行与标签](https://github.com/LuckyPennySoftware/AutoMapper/releases) · [Collection 发行与标签](https://github.com/AutoMapper/AutoMapper.Collection/releases)

| 官方仓库 / 分支 | 上轮完整 SHA | 本轮完整 SHA | 相关发行 |
| --- | --- | --- | --- |
| aspnetboilerplate/aspnetboilerplate · `master` | `6c4580c5e7ea41154696c071a53fd200059a768b` | `6c4580c5e7ea41154696c071a53fd200059a768b` | `v10.5.1` |
| aspnetboilerplate/aspnetboilerplate · `dev` | `21f57d282f542aa4221fc5cd5a4ac76346d8f5c7` | `21f57d282f542aa4221fc5cd5a4ac76346d8f5c7` | 相对 `v10.5.1` 的 #7219 |
| LuckyPennySoftware/AutoMapper · `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `v15.1.4` |
| LuckyPennySoftware/AutoMapper · `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` | `c121622bb1644728ea50e8f35ff1488145db187a` | `v16.3.0` · `9c31182a3eb99d5191ccc71ee90105846830917f` |
| LuckyPennySoftware/AutoMapper · `main` | `79d10deec5881a617c38e7373f354694044bf83d` | `79d10deec5881a617c38e7373f354694044bf83d` | `v17.0.0` · `d14380da2e1a6f39395aa9816c73479ec6863162` |
| AutoMapper/AutoMapper.Collection · `master` | `5301edbc689a9696bdd7c396452669434e75989a` | `5301edbc689a9696bdd7c396452669434e75989a` | `v13.0.0`，前一版 `v12.0.0` · `a35cd38fe6c3db44b3a70fc67b7bc6bf9c0e2051` |

- **集合映射上下文已有修复。** #4651、#4676 及 #4675 的问题由引擎生产树 `54f6277a` 的 `CollectionMapper.CheckContext` 处理，成员映射的上下文优先，随后仍可检查元素映射。候选验收加载的引擎 DLL 与四入口使用的公开件同摘要，冷态注册和暖态预热四组各 6/6，12 次预热通过。旧公开引擎的相关顺序中观察到缺口。适配器与 Collection 的精确依赖同时接续至新引擎。该项已随 `v10.5.2` 发行。[#4651](https://github.com/LuckyPennySoftware/AutoMapper/pull/4651) · [#4676](https://github.com/LuckyPennySoftware/AutoMapper/pull/4676) · [#4675](https://github.com/LuckyPennySoftware/AutoMapper/pull/4675) · [本版引擎同实物验收](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎)
- **经典框架 #7219 已有修复。** 回补 `d08617b51bb7c7e5d0bea942e7e10b2677240c35` 仍是 `7933e71f` 的祖先，R5 与 R4 的框架运行和测试源码一致。两代四入口使用的 `Du.Abp.EntityFrameworkCore 10.5.1` 是 R4 的同一签后实物。原 .NET 9 / SQLite 隔离作用域回归 4 项通过，R5 SQL Server 升级报告用于固定业务验收。更换 Provider、EF Core 或查询编译路径后复验对应行为。[#7219](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7219) · [R5 生产源码](https://github.com/dusdong/aspnetboilerplate/blob/7933e71f5646d2447af3502ecbea9a3f1aba8184/src/Abp.EntityFrameworkCore/EntityFrameworkCore/AbpEfCoreDatabase.cs) · [R1 回归](r1-efcore-query-filter.md#回归结果)
- 较新引擎的许可依赖修订 #4576、#4582、#4606、#4645 仍不适用于 14 基线。#4681 与 Collection #192、#196 对应后续 TFM 和引擎大版本，本版仍选用固定的 14/11。其适用条件随以后采用的引擎、Collection 与消费 TFM 重查。[上轮源码归类](r5-first-maintenance-review.md#较新映射维护线的其他修复)

| 上轮事项 | 原触发条件与本轮证据 | 本轮处置及后续触发 |
| --- | --- | --- |
| #4604 | 固定 14 基线需证明可空扩展方法与 `MapAtRuntime` 的组合。条件尚未满足，`ExpressionBuilder.ContextMap` 仍传原源表达式，既有实包验收未覆盖该组合。 | **待核实。** 出现该组合的消费者故障或得到固定 14 的定向回归时复查，现有证据未建立本轮补丁需求。[#4604](https://github.com/LuckyPennySoftware/AutoMapper/pull/4604) · [本版源码](https://github.com/dusdong/AutoMapper/blob/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper/Execution/ExpressionBuilder.cs#L168) |
| #4607 / #4567 | 固定 14 组合需证明失败，并覆盖旧开放泛型注册顺序与继承。条件尚未满足，`ProfileMap.Configure` 仍读 `typeMapConfiguration.TypeMap`。本版集合注册顺序验收覆盖 #4651，开放泛型继承待单独验收。 | **暂缓，单独评估。** 上游已报告 14.0.0 的案例，取得本版的定向结果及旧注册兼容对照后再决定回补。当前发行决定沿用已验配置。[#4607](https://github.com/LuckyPennySoftware/AutoMapper/pull/4607) · [#4567](https://github.com/LuckyPennySoftware/AutoMapper/issues/4567) · [本版源码](https://github.com/dusdong/AutoMapper/blob/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper/ProfileMap.cs#L169) |
| #4605 | 需要实际消费者故障及旧命名配置对照。条件尚未满足，R5 仍按单个大写字母切分，改变切分会影响既有成员匹配。 | **暂缓。** 出现消费者故障并可同时验证旧命名配置时复查，本轮继续保留现行匹配行为。[#4605](https://github.com/LuckyPennySoftware/AutoMapper/pull/4605) · [本版源码](https://github.com/dusdong/AutoMapper/blob/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper/Configuration/INamingConvention.cs#L27) |
| #4655 | 需要 14 版旧条件委托的具体场景和兼容对照。条件尚未满足，`TypeMapPlanBuilder` 仍把映射后值传给旧条件委托。 | **暂缓。** 取得场景及兼容对照后复查，后续的 DI 条件 API 在本版不适用。本轮继续保留旧委托行为。[#4655](https://github.com/LuckyPennySoftware/AutoMapper/pull/4655) · [本版源码](https://github.com/dusdong/AutoMapper/blob/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper/Execution/TypeMapPlanBuilder.cs#L346) |

## 四入口包公告复核

2026-11-27 `03:08:30–03:12:54Z` 从 nuget.org 服务索引发现 `VulnerabilityInfo`。环境将默认地址重定向至返回 2023 年索引的地区镜像，索引中全球页的原域名路径也经重定向后返回 404。用 NuGet 全球 CDN 读回当前索引及所列全部两页，HTTP 均为 200。新索引推进了 `update` 的路径和时间，两页的实际解压字节均与上轮一致，内容集合无新增、修订或清除。匹配采用两页合并后的有效范围。[NuGet VulnerabilityInfo](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) · [全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json)

| NuGet 数据 | 本轮水位 | 解压内容 SHA-256 |
| --- | --- | --- |
| 全球索引 | 2026-11-27 读取，完整列出以下两页 | `a403b43cfeb7661933d2e6365f9e1d0f5378e7b746fc1979f188f8fd61af0f3a` |
| `base`（666 个 ID） | `2026-11-20T05:34:20.7684268Z` | `1eb8e70c6f384340d6033fc3c48fd9e5dbc5750d1dcd00d1463df4385637ae9a` |
| `update`（1 个 ID） | `2026-11-26T23:35:03.9791635Z` | `4bea167a58dcd05bff4210a96618a9b284267c77f9159655582fb6879ee8d302` |

GitHub Advisory Database 于 `03:08:35–03:09:09Z` 按 `ecosystem=nuget` 对 140 个 ID 分 12 批查存量。每批按已审查、未审查、恶意包分类全量查询，并各自显式补查已撤回，共 72 个查询。每个查询均成功读到分页终点，单页返回，允许空页。去重后 35 条已审查公告与上轮相同，未审查和恶意包两类均为空。已撤回的历史记录为 `GHSA-8g9c-28fc-mcx2` 和 `GHSA-8rfx-6mr3-5jh3`，均无区间匹配。从上轮 `2026-11-26T10:08:06Z` 起重叠查 `modified`，三个分类各含独立撤回查询，六个分页结果均为空。上述两源及分页范围成功覆盖，组件范围缺证的 Microsoft 单独条目见下一节。[GitHub Advisory API](https://docs.github.com/en/rest/security-advisories/global-advisories) · [历史撤回一](https://github.com/advisories/GHSA-8g9c-28fc-mcx2) · [历史撤回二](https://github.com/advisories/GHSA-8rfx-6mr3-5jh3)

按四图 357 条实际 ID 与解析版本，另对 46 条维护包记录取 TSV 的 `upstreamId`、`upstreamVersion`、`upstreamCommit`。逐入口共比较 403 行，去重为 194 个实际身份/版本加 13 个原上游身份/基点版本，即 207 个组合。按 ID 忽略大小写，用 SDK `10.0.404` 的 `NuGet.Versioning` 处理 NuGet 区间及 GitHub 比较符。两源各只有原 `AutoMapper 14.0.0` 命中三条，有效结果覆盖全部 194 个实际身份/版本的零命中，其余 12 个原身份/版本也为零。包身份、引入链、所选资产和上游完整基点逐行见 TSV。应用修改 JWT、SQL Server、EF Core Design 或其他依赖时用实际图重算。[四入口依赖 TSV](r5-public-patch-dependencies.tsv)

| 入口 | 实际身份检查 / 原身份检查 | 三条原名命中的对应实物 |
| --- | --- | --- |
| `net9.0` Web.Host | 116 / 13 | `Du.AutoMapper 14.0.1`，经 `Web.Core > Application > Core > Du.Abp.AutoMapper 10.5.2` 引入并加载 |
| `net9.0` Migrator | 81 / 10 | 同 ID 和版本，经 `Core > Du.Abp.AutoMapper 10.5.2` 引入，进入输出 |
| `net10.0` Web.Host | 94 / 13 | 同 ID、版本和 Web.Host 路径，实际加载 |
| `net10.0` Migrator | 66 / 10 | 同 ID、版本和 Migrator 路径，进入输出 |

四个入口均以上游 tag `v14.0.0`（`bf76a5819e1bad7af7db5382bf0f3a0178048a15`）匹配原 ID，回读实际发行源码 `54f6277af80783e5d07e896f75df0dcc0c4b4502`，确认防护实现仍在。相对 R4，运行时源码新增集合上下文处理，深度、计划和运行时调用防护所在文件与 R4 相同。签后主包内 DLL、发行前专项实际加载 DLL、两代公开 Web.Host 加载与两代 Migrator 输出均为上文登记的 `1d752c32…75bd0`。引擎专项报告 SHA-256 为 `a43b1a3d1a4321e93be1bb6997ba1b041d71ec20651ba8576aba0dfc4cd3ba69`，四个防护用例均退出 0。以下处置针对该生产树及公开实物。[本版生产源码](https://github.com/dusdong/AutoMapper/tree/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper) · [防护来源](r3-automapper-engine.md#公告处置与行为证据) · [同摘要实包报告](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎)

| 原名命中（NuGet 区间 / GitHub 约束） | 本版防护证据和处置 |
| --- | --- |
| CVE-2026-32933 · `(,15.1.1)` / `< 15.1.1` | **已有修复。** 默认深度与引用身份路径在 `TypeMap`、`TypeMapPlanBuilder` 及 `ResolutionContext` 保留。同 DLL 的 `reference-graph` 验证深度有界、自引用身份和既有对象更新。上游原版另说明 15.1.1、15.1.2 发版分支有误，15.x 应用参照上游 15.1.3 或以上的处置。[原仓公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-rvv3-g6hj-g44x) · [上游 v15.1.3](https://github.com/LuckyPennySoftware/AutoMapper/releases/tag/v15.1.3) |
| CVE-2026-128082 · `(,15.1.4)` / `< 15.1.4` | **已有修复。** `TypeMapPlanBuilder` 保留构造路径的深度保护及异常恢复。同 DLL 的 `constructor-depth` 验证显式与默认深度和常规异常后的恢复。[原仓公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-6vhm-j9h7-f9gh) |
| CVE-2026-128081 · `(,15.1.4)` / `< 15.1.4` | **已有修复。** 运行时分派的深度计算与 `Mapper.MapCore` 的运行栈检查仍在。同 DLL 通过 `runtime-dispatch` 和 `application-exception`，后者验证受控异常传播及恢复。运行栈的保护证据为同 DLL 的 IL 与官方 API 契约，实际 CLR 低栈触发未观测。[原仓公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-gpwp-5797-mjff) · [.NET API 契约](https://learn.microsoft.com/en-us/dotnet/api/system.runtime.compilerservices.runtimehelpers.ensuresufficientexecutionstack?view=net-9.0) |

## 共享运行时与 CVE-2026-56158

按上轮的 `2026-11-26T10:08:04Z` 重叠续查，2026-11-27 `03:08:30–03:12:54Z` 读回 Microsoft 支持政策、正式索引、两代发行元数据与 CVE 页。两代发行明细与 CVE 页均同上轮。110 个已登记原公告逐条回读，范围、发布时间、修订与撤回状态无变化。公告仓的 `since` 查询到空页。Runtime、ASP.NET Core、SDK、EF Core 的仓库公告分页分别返回 96、56、14、0 条，重叠窗口内均无新发表或修订项。两代最新 SDK 分别是 `9.0.321`、`10.0.404`。原 .NET 9 两个共享框架末版均为 `9.0.23`，已于 2026-11-10 结束支持。.NET 10 LTS 两套服务基线均为 `10.0.15`，支持期限登记至 2028-11-14。[支持政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [正式发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) · [.NET 9 明细](https://builds.dotnet.microsoft.com/dotnet/release-metadata/9.0/releases.json) · [.NET 10 明细](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json) · [既有服务公告逐条清单](r5-first-maintenance-runtime-servicing.tsv)

| macOS ARM64 实测入口 | 本轮适用性及责任 |
| --- | --- |
| `net9.0` Web.Host、Migrator（两套均为 `9.0.10`） | 两个入口的 `Microsoft.NETCore.App` 已知落入运行时 CVE-2026-109475 所列版本范围，`Microsoft.AspNetCore.App` 已知落入 CVE-2026-70175 和 11 月 ASP.NET Core 公告的受影响版本范围。具体功能暴露要按入口使用路径判断。部署方与应用维护者迁向受支持的 `net10.0`，并分别核对两个进程实际加载的 .NET 与 ASP.NET Core 补丁。`9.0.23` 是末版及历史迁移参考，9.0 线已结束服务。[运行时原公告](https://github.com/dotnet/runtime/security/advisories/GHSA-3g4v-f5gv-c7xf) · [ASP.NET Core 10 月公告](https://github.com/dotnet/announcements/issues/457) · [ASP.NET Core 11 月公告](https://github.com/dotnet/announcements/issues/504) |
| `net10.0` Web.Host、Migrator（两套均为 `10.0.15`） | 两个入口实际加载的两套共享框架均达到本轮服务基线，覆盖截至该版已明确的同期修复。部署方维持两套受支持补丁，更新后核验实际进程版本。已看过的 Windows 和 Linux 带外项范围与历史 macOS ARM64 组合不同，其他部署按当地平台查公告。[.NET 10.0.15 发行](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.15/10.0.15.md) · [上轮分组件判断](r5-first-maintenance-review.md#microsoft-共享运行时服务公告) |
| 四入口的工具、独立包和生成代码 | CVE-2026-105544 对应 SDK/VSTest，实测 SDK `10.0.404` 已达公告修复版本。CVE-2026-118747 对应独立 Cbor 包，图中无此包。CVE-2026-118741 对应 Identity 生成工具及生成代码，图中无该工具包，固定模板使用自己的 `UserAppService.ResetPassword`。派生应用按实际工具、包图和生成代码分别判断。[VSTest 公告](https://github.com/dotnet/announcements/issues/517) · [Cbor 公告](https://github.com/dotnet/runtime/security/advisories/GHSA-vmv3-wvjp-wqpj) · [Identity 公告](https://github.com/dotnet/announcements/issues/525) |

**CVE-2026-56158 的精确组件与版本区间仍待核实。** 于 `03:13:32–03:13:33Z` 补查 Framework 文档修订。Microsoft 的发行元数据和正式发行说明同时把该 ID 列在 2026-07-14 的 `.NET 9.0.18` 和 `.NET 10.0.10` 的安全修复清单，标题只给出 .NET 远程代码执行。两份说明的 Git 历史均登记于 `2026-07-14T18:03:03Z`。Microsoft 在 `2026-08-14T20:45:56Z` 合并 #55445，从 **Windows .NET Framework** 的 7 月累积更新说明移除此条，PR 说明事件曾降级。该英文文档标明修订于 2026-08-17。此证据确认的是 Framework 文档的更正日期。现代 .NET 两代发行说明仍保留该 ID。[.NET 9.0.18](https://github.com/dotnet/core/blob/main/release-notes/9.0/9.0.18/9.0.18.md) · [.NET 10.0.10](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md) · [Microsoft 文档修订 PR](https://github.com/dotnet/docs/pull/55445) · [修订后的 Microsoft Learn 公告](https://learn.microsoft.com/en-us/dotnet/framework/release-notes/2026/07-14-july-cumulative-update)

MSRC 单条 UI 返回前端壳，MSRC API、CVE Program API、官方 CVEProject 文件及其内容 API 均返回 404。7 月和 11 月 CVRF 均 HTTP 200，未列此 ID。NVD 精确查询成功返回 0 条，GitHub 的 NuGet 分类六个精确查询亦均为空。缺少按子组件、版本区间和 RID 表述的官方范围，单条公告的修订日期及现代 .NET 是否另有撤回也缺直接证据。两套 `9.0.10` 早于 7 月登记版本，两套 `10.0.15` 晚于同期登记版本，现有材料只允许按发行时间排序。四入口对该 ID 的精确适用性待 MSRC、CVRF 或 CVE Program 提供产品矩阵后复核。此缺项落在服务公告的组件映射，已确认的 9.0 停止支持、10.0 服务基线及两源维护包核查各有独立依据。应用按已确认的服务基线行动，若后续公告指向独立包，再按四图精确匹配。[MSRC 单条](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [7 月 CVRF](https://api.msrc.microsoft.com/cvrf/v3.0/cvrf/2026-Jul) · [11 月 CVRF](https://api.msrc.microsoft.com/cvrf/v3.0/cvrf/2026-Nov) · [CVE Program 单条](https://www.cve.org/CVERecord?id=CVE-2026-56158) · [NVD 精确查询](https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2026-56158)

## 本轮维护决定

**维护包无需补丁。** 本轮审查以公开 `v10.5.2` 的固定输入为限。上轮要求补丁的内建集合映射问题已随本版引擎修复，三个原名命中项都有本版同摘要 DLL 和对应生产源码的回补证据。四入口的实际包身份无有效公告匹配。未决的 14 基线兼容项尚未达到各自回补条件。CVE-2026-56158 缺现代 .NET 的组件矩阵，影响该 ID 的部署适用性判断，目前没有指向四图中维护包的独立证据。[上游处置](#三仓六分支与上轮未决项) · [两源匹配及实包](#四入口包公告复核) · [共享运行时](#共享运行时与-cve-2026-56158)

| 负责方 | 行动 | 下次启动条件 |
| --- | --- | --- |
| 维护包 | 继续采用公开组合中的三份精确映射版本及十份沿用包。收到表内具体兼容场景或已确认适用的上游修复后，再确定负责子仓和定向实包验收。 | 三仓六分支、标签、发行或仓库公告变化，或收到本版复现。重新制包时以实际 DLL 重验三项防护与集合顺序。 |
| 模板 | 继续以 `2e953687` 和四份公开消费图为基线，保持现有包约束。模板派生、更换依赖或 Identity 相关代码后，以实际入口重新还原并检查生成代码。 | 新模板提交、包更新或收到工具链公告。分别复核 Web.Host、Migrator 的图及新库安装与同库接续。 |
| 运行环境 | 把仍运行两套 `.NET 9.0.10` 的部署迁至支持中的 .NET 10 LTS。本轮目标为两套 `10.0.15`，上线时按官方最新服务版确认实际加载路径和版本。 | 官方服务版、配置或部署平台变化，或 MSRC、CVRF、CVE Program 给出 CVE-2026-56158 的组件范围。 |
| 应用 | 在公开版本上按自身配置复验内建及按键集合、`MaxDepth` 和已有对象更新。存量应用先将自己的备份恢复到隔离库，验证迁移与回退点，并检查两个入口的部署运行时。R4 迁移指南的源端和目标端均固定为同一批 `v10.5.1` 公开包。采用 `v10.5.2` 时，按 R5 四图核对三份新映射包，参照 R5 同一公开包组合从 `net9.0` 到 `net10.0` 的同库接续，以及升级前后两份备份实际恢复的验收记录。[R4 迁移指南及版本](r5-r4-net10-migration.md#核对源与目标) · [R4 恢复点操作](r5-r4-net10-migration.md#创建恢复点并用目标版回读) · [R5 公开同库升级及双恢复点](../../openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/consumption-validation.md#sql-server-与租户业务) | 切换维护组合、调整映射配置、升级数据库 Provider 或 Angular，或遇到上表列出的兼容条件。按实际组合核对包图、进程、生成的 Identity 代码和平台。 |

## 下轮检查点与验证边界

- 上游按本轮六条完整 SHA、Release、标签及仓库公告的分页终点接续，逐个保留四项兼容问题的触发条件。
- NuGet 用本轮 `base` 和 `update` 水位做对照，读取新索引中的全部页。GitHub 包公告从本轮最早读取 `2026-11-27T03:08:35Z` 起重叠检查，版本图变化时重做存量匹配。
- Microsoft 从 `2026-11-27T03:08:30Z` 起重叠读服务源，按 `9.0.23` 末版、`10.0.15` 服务版和已读公告接续。CVE-2026-56158 另保留 7 月两代发行记录、8 月 Framework 文档修订及 MSRC/CVE 单条入口。
- 回读了公开附件、生产 gitlink、R5 新引擎专项、四入口原图、历史进程回执和依赖清单。OpenSpec 严格验证 16 项通过。原始命令、UTC 时间、分页响应、退出码、匹配清单和候选摘要保存在验证机主仓的 `.git/review-r5-public-patch-baseline/package-2/`。
- 业务与加载结论取同一签后实物或同 DLL 摘要的既有通过轮。本轮未重新运行 SQL Server、浏览器或专项进程。精确 CVE 组件和现代 .NET 单条修订、CLR 实际低栈，以及 Windows、Linux、其他数据库 Provider 和 Angular 组合均保留为未验证范围。

## 2026-11-28 公告与消费者反馈检查点

2026-11-28 `15:39:30–15:40:27Z` 续查。仍沿用公开 `v10.5.2`、模板 `2e953687` 和 macOS ARM64 上 `net9.0`、`net10.0` 各自的 Web.Host 与 Migrator。四张历史还原图及两份报告摘要重新核对，包 ID 与解析版本逐入口与清单一致。**维护包无需新补丁，已查渠道无新增升级或回退阻塞。** 运行时和业务适用性沿用原进程与隔离库证据，本次只做公开来源读回和包区间重算。[四入口原始图](#四入口的原始还原图) · [固定组合回退实测](r5-automapper-template.md#公开-r4r5-同库回退实测)

| 来源 | 增量及适用性 |
| --- | --- |
| 三仓上游 | [六分支表](#三仓六分支与上轮未决项)中的全部完整 SHA 均继续作为起点和终点。经典框架、AutoMapper、Collection 的 Release 分页仍为 `100+100+51 / 58 / 15`，标签 `100+100+55 / 72 / 29`，仓库公告 `0 / 3 / 0`。发行记录、标签解引用及公告范围和状态无变更。#4604、#4607 / #4567、#4605、#4655 的固定 14 基线复查条件仍未满足。[经典框架](https://github.com/aspnetboilerplate/aspnetboilerplate/releases) · [AutoMapper](https://github.com/LuckyPennySoftware/AutoMapper/releases) · [Collection](https://github.com/AutoMapper/AutoMapper.Collection/releases) |
| NuGet 与 GitHub 包公告 | 由 NuGet 全球索引下载全部两页。`base` 为 `2026-11-20T05:34:20.7684268Z`，`update` 推进至 `2026-11-28T11:35:14.2415459Z`，两页实际字节均与上轮相同。GitHub REST 从 `2026-11-27T03:08:35Z` 按 NuGet 的已审查、未审查和恶意包查 `modified`，每类另查撤回，六个查询均到空页。沿用上轮 140 个 ID 的存量结果并重算 403 个逐入口组合。194 个实际 ID／版本无命中，13 个原名／基点版本仍只有 `AutoMapper 14.0.0` 命中原三条，继续适用 `Du.AutoMapper 14.0.1` 的[同 DLL 回补证据](#四入口包公告复核)。[NuGet 全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [GitHub 公告接口](https://docs.github.com/en/rest/security-advisories/global-advisories) |
| Microsoft 运行时服务 | 自 `2026-11-27T03:08:30Z` 重叠续查，公告仓更新列表为空。Runtime、ASP.NET Core、SDK、EF Core 公告分页仍为 `96 / 56 / 14 / 0`，另逐条回读的 110 条既有公告无变化。9.0 末版仍为两套 `9.0.23`，2026-11-10 已结束支持。两个历史 9.0 入口加载的两套 `9.0.10` 仍落入[上文已确认版本范围](#共享运行时与-cve-2026-56158)。部署方继续按指南迁移至受支持的 .NET 10，核对进程实际加载。两个历史 10.0 入口加载的 .NET 与 ASP.NET Core `10.0.15` 仍达到服务基线。[支持政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [正式发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) · [服务公告仓](https://github.com/dotnet/announcements/issues) |
| CVE-2026-56158 | 两代 7 月发行元数据和说明仍列该 ID。8 月 Framework 文档修订仍属于 Windows .NET Framework。MSRC 单条页仍仅返回页面壳，MSRC 单条 API、CVE Program API 和 CVEProject 内容 API 返回 404，后者补足了原始文件端点的连接超时。7 月及 11 月 CVRF 无该 ID，NVD 和 GitHub NuGet 精确查询无记录。仍待官方明确现代 .NET 的子组件、版本区间和 RID，四入口的精确适用性保持待核实。[.NET 9.0.18](https://github.com/dotnet/core/blob/main/release-notes/9.0/9.0.18/9.0.18.md) · [.NET 10.0.10](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md) · [Framework 文档修订](https://github.com/dotnet/docs/pull/55445) · [MSRC](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CVE Program](https://www.cve.org/CVERecord?id=CVE-2026-56158) |
| 消费者反馈 | 从 R5 公开时刻 `2026-11-27T01:31:09Z` 查主仓全部状态的新增或更新 Issues 及评论，查询结束于 `2026-11-28T15:39:39Z`，均为 0，仓库 Discussions 未启用。同时核对本仓维护计划及已登记的升级、回退记录，无新增外部反馈。已有记录仍区分原库切回与按备份恢复，切回 R4 会恢复既有集合映射限制。[主仓 Issues](https://github.com/dusdong/du.aspnetboilerplate/issues) · [维护计划](du-abp-maintenance-plan.md#82-angular-组合) · [消费者回退指南](r5-consumer-package-rollback.md) |

下轮用上表的六条相同完整 SHA、三个分页终点及两页 NuGet 水位接续。GitHub 包公告从 `2026-11-28T15:39:34Z`、Microsoft 服务公告从 `2026-11-28T15:39:30Z`、消费者 Issues 与评论从 `2026-11-28T15:39:38Z` 起重叠查询。CVE-2026-56158 保留上述独立入口，官方范围可读时优先与实际加载组件对账。原始命令、UTC 水位、响应、固定图校验和区间结果保存在验证机主仓 `.git/plan-r5-angular19-language-switch/r5-checkpoint/`。

## 2026-12-01 公告与消费者反馈检查点

**本轮在固定 `v10.5.2` 的四个已验消费入口中，未发现需要追加维护包补丁的依据。** 北京时间 12 月 1 日 06:30:31–06:30:45 读回公开来源。四张历史还原图和两份消费报告的摘要与上轮一致。对 194 个实际包身份及版本、13 个原上游身份及基点版本重新匹配，共比较 403 条逐入口记录。实际身份均无命中，原名仍仅 `AutoMapper 14.0.0` 命中三条，继续适用公开 `Du.AutoMapper 14.0.1` 的同 DLL 回补结论。[四入口依赖清单](r5-public-patch-dependencies.tsv) · [原名命中与实际发行 DLL](#四入口包公告复核)

| 来源 | 本次变化与维护决定 |
| --- | --- |
| 三仓上游 | 六条分支中，仅 AutoMapper `main` 从 `79d10dee` 前进至 `586532c6`。两笔提交分别改文档徽章和测试项目的 xUnit v3、测试运行器及构建命令，未改映射引擎生产源码。三仓发行、标签及仓库公告清单与前次一致。维护分支沿用当前版本。[上游两笔提交](https://github.com/LuckyPennySoftware/AutoMapper/compare/79d10deec5881a617c38e7373f354694044bf83d...586532c663fb48393f38b35664b3f446fa455c42) |
| NuGet 与 GitHub 包公告 | NuGet 的 `base` 和 `update` 两页内容摘要均与上轮一致，`update` 时间推进至 `2026-11-30T11:35:26.8615154Z`。GitHub 增量返回 1 条已审查公告修订、4 条恶意包公告，其余分类与补查撤回的查询均为空。五条均未命中固定包图。另核对 Brotli 公告对 `Microsoft.NETCore.App.Runtime.osx-arm64` 所列区间为 `>= 6.0.0, < 6.0.3`，四入口历史加载的 `9.0.10` 和 `10.0.15` 均在该区间外。[NuGet 公告索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [Brotli 公告](https://github.com/advisories/GHSA-5v8v-66v8-mwm7) |
| Microsoft 服务公告 | 公告仓增量为空，Runtime、ASP.NET Core、SDK、EF Core 四仓公告清单及逐条回读的 110 项既有公告均无变化。.NET 9 末版为 `9.0.23`，已结束支持。.NET 10 服务版为 `10.0.15`。保留存量 .NET 9 应用迁移安排。CVE-2026-56158 仍见于两代 7 月发行记录，单条来源仍未给出现代 .NET 的精确组件与版本范围，适用性继续待核实。[官方发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) · [既有运行时判定](#共享运行时与-cve-2026-56158) |
| 消费者反馈 | 从北京时间 11 月 29 日 09:20 起与上次查询重叠，查到 12 月 1 日 06:30:39。主仓新增或更新的 Issues 为 0，Issue 评论为 0，Discussions 未启用。已查渠道未报告新的升级或回退阻塞。[主仓 Issues](https://github.com/dusdong/du.aspnetboilerplate/issues) · [同库回退指南](r5-consumer-package-rollback.md) |

**06:30 查询起点交接。** 上游以本次六分支终点为起点。GitHub 包公告、Microsoft 服务公告、主仓 Issues 与评论分别从 `2026-11-30T22:30:35Z`、`22:30:31Z`、`22:30:38Z` 起重叠查。出现命中时对照实际还原图与进程加载记录决定是否需补丁。AUTH-02 另按可信采集运行或实包原件到件恢复。[AUTH-02 恢复条件](r5-angular19-auth-refresh-plan.md#下一轮从哪一步开始)

验收机 `.git/r5-checkpoint-20261201/pass-01/` 保留各次读取的命令、起止时间、退出码及原始响应，`summary.json` 记录逐来源差异和固定图摘要，`match.json` 记录区间重算结果。本次使用既有消费者实测，未重启浏览器、SQL Server 或应用进程。

### 07:05 增量复核

12 月 1 日北京时间 07:05:28 至 07:05:51，从 06:30 的各来源起点续查。经典 ABP 的 `master`、`dev` 停在 `6c4580c5`、`21f57d28`，AutoMapper 的 `release/15.x`、`release/16.x`、`main` 停在 `c73acdd9`、`c121622b`、`586532c6`，Collection 的 `master` 停在 `5301edbc`。三仓的发行、标签及仓库公告清单一致。

NuGet 两页内容摘要与 06:30 相同，GitHub 包公告六项增量查询均为空。核对原始四张还原图后重算 403 条逐入口记录，匹配结果与 06:30 逐项一致。Microsoft 公告仓无更新，四仓服务公告清单及逐项回读的 110 项既有公告均无变化。CVE-2026-56158 在现代 .NET 的精确适用范围继续待核实。主仓 Issues 和评论增量均为零。维持本日四入口的维护包决定。

下轮沿用上述六条分支提交，按 UTC 从 GitHub 包公告 `2026-11-30T23:05:31Z`、Microsoft 服务公告 `2026-11-30T23:05:28Z`、主仓 Issues 与评论 `2026-11-30T23:05:33Z` 重叠查询。验收机本轮原始响应和汇总位于 `.git/r5-checkpoint-20261201/pass-02.NprnQPAa/`，区间匹配文件 `match.json` 的 SHA-256 为 `c709c28a6be754c0d955061f46fcc2fa2017aa247c786f084955b8282f025d4a`。

### 18:16 增量复核

**维护包需补丁。** 2026-12-01 从 07:05 检查点接续。经典 ABP 的 `dev` 新增 3 个提交，包含当天合入的 #7223，默认禁用旧版应用视图加载控制器，并在显式启用时限制视图路径。公开 R5 `v10.5.2` 沿用的 `Du.Abp.AspNetCore 10.5.1` 尚无这两层保护。三仓的发行、标签和仓库公告页均已读到末页，清单与 07:05 一致。该项依据上游提交与 R5 实包判定，公告区间结果仍与早间一致。[经典 ABP #7223](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7223) · [维护审查规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-首轮有可交接的补丁决定)

| 上游 | 07:05 完整 SHA | 本轮完整 SHA |
| --- | --- | --- |
| 经典 ABP `master` | `6c4580c5e7ea41154696c071a53fd200059a768b` | `6c4580c5e7ea41154696c071a53fd200059a768b` |
| 经典 ABP `dev` | `21f57d282f542aa4221fc5cd5a4ac76346d8f5c7` | `a03ffc894799715ac87ef42140ec9014084c7dee` |
| AutoMapper `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `c73acdd92eb1b57a4a152ed678bea68321aac895` |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` | `c121622bb1644728ea50e8f35ff1488145db187a` |
| AutoMapper `main` | `586532c663fb48393f38b35664b3f446fa455c42` | `586532c663fb48393f38b35664b3f446fa455c42` |
| Collection `master` | `5301edbc689a9696bdd7c396452669434e75989a` | `5301edbc689a9696bdd7c396452669434e75989a` |

固定模板 `2e9536872673a7ff1986a19e798c51684d16afe5` 的父子报告及四图摘要均通过核对。两代 Web.Host 经 Web.Core 精确引用 `Du.Abp.AspNetCore [10.5.1]`，所选 `lib/net9.0`、`lib/net10.0` DLL 分别与签后包成员、Release 输出和历史进程加载摘要一致。签后包所登记的 `bed57726` 源码与 R5 生产树的控制器、MVC 部件注册及相关配置源码一致。控制器为公开 MVC action，模板启动会注册框架 MVC 部件和约定路由，固定源码无使用该控制器的引用。两代 Web.Host 历史回执均记录加载 Razor 运行时编译组件，运行时编译的有效启用状态和现场暴露程度仍需应用按其部署配置核实。本轮依据静态注册与历史实物，无现场请求。两代 Migrator 的实际图均无该包。R4 同样包含这一沿用包。[公开组合及原图](#四入口的原始还原图) · [沿用包生产源码](https://github.com/dusdong/aspnetboilerplate/tree/bed57726b56f6f9de5c2d82e8dbe55e0130bddd0/src/Abp.AspNetCore) · [固定模板](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5)

四图按实际 ID、解析版本与原上游身份重算 403 条逐入口记录，`match.json` 与 07:05 逐字节一致。194 个实际包与版本组合无命中，唯一命中的原上游组合仍为 `AutoMapper 14.0.0` 的三个公告。重新对账签后包、四入口资产、两代 Web.Host 历史加载、两代 Migrator 输出、生产防护源码和同 DLL 的四项历史专项，维持已有修复的处置。旧上游 #4604、#4607 / #4567、#4605、#4655 的原条目及相关评论均无达成回补条件的新证据。主仓公开 Issues 和评论也无新的 R5 升级或回退反馈。历史同库回退与双恢复点证据仍按原组合适用。[四入口包公告](#四入口包公告复核) · [旧事项触发条件](#三仓六分支与上轮未决项) · [回退实测范围](r5-consumer-package-rollback.md)

以下时刻均为 UTC。以本轮查询开始作为下一轮重叠起点，从上表的完整分支 SHA 接续。逐请求状态、时间、分页及响应在本节末尾的证据目录。

| 来源 | 本轮范围及结果 | 下轮接续 |
| --- | --- | --- |
| 上游三仓 | `10:16:32–10:16:47Z`。发行页 `100+100+51 / 58 / 15`，标签页 `100+100+55 / 72 / 29`，仓库公告页 `0 / 3 / 0`。经典 ABP 比较页共 3 个提交，`10:21:01–10:21:02Z` 读回 #7223 的 PR、提交和文件。 | 六条本轮 SHA 与完整分页。各库继续检查新提交、标签、发行和公告。 |
| NuGet VulnerabilityInfo | `10:16:31–10:16:46Z`。原域名返回地区旧索引，新索引列出的两个原域名页面均经地区重定向返回 404。全球 CDN 的索引及同路径两页均 HTTP 200。新 `base` 为 `2026-11-30T23:39:07.7194407Z`，`update` 为 `2026-12-01T05:39:09.3447037Z`。原更新页的 Refitter 区间已并入 base，新 update 为空，合并后的有效区间无新增、移除或修订。 | 以两页新水位、索引和内容摘要对照，重新读取全球索引所列全部页。 |
| GitHub NuGet | 自 `2026-11-30T23:05:31Z` 到本轮 `10:16:35–10:16:37Z` 的实际采集，三个分类及其撤回查询均为空；`10:17:41–10:17:45Z` 按 ID 回读 35 条历史记录，有效 33 条，剔除的两条历史撤回及有效区间均无变化。 | `2026-12-01T10:16:35Z`。 |
| Microsoft 服务 | 自 `2026-11-30T23:05:28Z`，本轮 `10:16:31–10:16:46Z`。公告仓增量为空，Runtime、ASP.NET Core、SDK、EF Core 分别 `96 / 56 / 14 / 0`，逐项回读的 110 条既有公告无变化。两套 .NET 9 末版 `9.0.23` 已结束服务，.NET 10 两套仍为 `10.0.15`。 | `2026-12-01T10:16:31Z`。CVE 单项缺口继续单独补查。 |
| 主仓消费者 | 自 `2026-11-30T23:05:33Z`，Issues 与评论各在 `10:16:39–10:16:40Z` 成功读到空页，各 0 条。范围限当前公开接口可见记录，仓库未启用 Discussions。 | Issues 与评论均从 `2026-12-01T10:16:39Z` 重叠。 |

CVE-2026-56158 的具体组件、版本区间及 RID 仍待核实。单项回读 `10:16:31–10:17:47Z`，微软现代 .NET `9.0.18` 和 `10.0.10` 的发行明细仍列该 ID，微软 7 月服务博客未列它。Windows .NET Framework 的 8 月文档更正范围仍限该资料。MSRC 和 CVE Program 的可读产品矩阵仍缺，单项 API 与官方 CVE 文件均 404，7 月、11 月 CVRF 没有该条，12 月 CVRF 返回 404。NVD 及 GitHub 精确查询无记录。该缺口影响四入口对该 ID 的精确环境判定，保留该单项上次完整服务查询参考 `2026-11-30T23:05:28Z`，继续按 MSRC、CVRF、CVE Program 的固定入口检查。出现官方组件矩阵时对账实际加载，出现独立包范围时重算四图。[现代 .NET 9.0.18](https://github.com/dotnet/core/blob/main/release-notes/9.0/9.0.18/9.0.18.md) · [现代 .NET 10.0.10](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md) · [微软 7 月服务更新](https://devblogs.microsoft.com/dotnet/dotnet-and-dotnet-framework-july-2026-servicing-updates/) · [Framework 文档更正](https://github.com/dotnet/docs/pull/55445) · [MSRC 单项](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158)

| 负责方 | 行动及定向验收 |
| --- | --- |
| 维护包 | 由经典框架子仓 `aspnetboilerplate` 负责将 #7223 回补至 `Du.Abp.AspNetCore`，覆盖默认关闭、显式启用的路径边界及旧 AngularJS 兼容。梳理精确依赖及包闭包。经 `Abp.AspNetCore.Tests` 做定向配置与视图行为回归，使用候选实包验证两代 Web.Host 的默认配置及显式启用时的合法视图，核对两个实际加载 DLL 和正常登录、授权查询。记录沿用包兼容，核对 Migrator 仍能正常同库接续。 |
| 模板 | 固定 Angular 模板以默认关闭验收。候选产生后更新 Web.Core 的精确包约束，复算两代 Web.Host 和 Migrator 的四图，回归新装、同库升级。同样使用旧 AngularJS 视图加载的派生模板需单独验收显式启用和允许目录。 |
| 运行环境 | 继续将仍加载两套 `9.0.10` 的部署迁移至受支持的 .NET 10 LTS，核对两个实际进程的共享框架版本。候选可用前核对应用实际 MVC 暴露及 Razor 编译配置，按业务需要在宿主或反向代理停用或限制旧视图加载入口。 |
| 消费者 | 核对是否使用旧 AngularJS 视图加载，评估宿主屏蔽或访问限制，并用正常业务确认影响范围。R4 和 R5 共用该旧 DLL，回退演练保留宿主保护。候选可用时按实际依赖图和隔离库验证升级、同库业务及恢复点。 |

验收机证据位于主仓 `.git/r5-checkpoint-20261201/pass-03/`。查询起止、HTTP 状态、真实分页和响应见 `raw/`，首次 GitHub 响应头解析失败的回执保存在 `first-attempt/`，重新读取成功。汇总 `summary.json` 的 SHA-256 为 `08b8e9e106db21c988d8824a54930bfb1effb22b9adbb3ec0ae754136a0b36cf`，四图和实物回执 `consumption.json` 为 `36dd375a06d530842d499df9e93c62ee7117a252a735cb34af927920af2e6ec0`，`match.json` 为 `c709c28a6be754c0d955061f46fcc2fa2017aa247c786f084955b8282f025d4a`。本轮为公开资料、固定消费原图和历史实包回读，候选补丁、现场业务及其他部署组合仍待验收。

## 2026-12-02 公开应用视图保护版审查

### 发行身份和签后主包

公开 `v10.5.3` 在固定模板的两代 Web.Host 中将 `Du.Abp.AspNetCore` 从 `10.5.1` 换为 `10.5.2`。十二个沿用包与 `v10.5.2` 的签后归档逐件一致。两版 Release、附注 tag、解引用提交和附件相互对应，三个生产 gitlink 已与公开树及本机 Git 对账。[v10.5.2 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.2) · [v10.5.3 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.3)

| 发行与 Release ID | 附注 tag 对象 | 解引用提交 | 校验附件 SHA-256 |
| --- | --- | --- | --- |
| `v10.5.2` · `460000507` | `b08cd8ae03cb47bc6f01fa0a0d0065efc3c78b43` | `cebc3e38a511783092963893bf5ad3161d0f0a19` | [旧版附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.2/R5-PACKAGE-CHECKSUMS.json) · `be08d2d354d71dcb09802f8161496f213ebdd257826ed5adbf6af77fe9000dd5` |
| `v10.5.3` · `465909963` | `7a8ada8d12b2bcbdc7f8e3bd968d9deb8bd913f9` | `791a6d46ff82c5de304ff132a396f456f82fd998` | [本版附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json) · `f9d7ec13ade1b74d8463b6d179b304c30040507da176258860b5d06948d566e4` |

框架 gitlink 从 `7933e71f5646d2447af3502ecbea9a3f1aba8184` 变为 `7d9a9d88e491567bc36c7e8d14c5ed930574e69b`。AutoMapper 和 AutoMapper.Collection 两个 gitlink 在两版分别为 `54f6277af80783e5d07e896f75df0dcc0c4b4502` 和 `d22aaf58469d760502864fbb6f575b6505dd8334`。四入口仍以模板 `2e9536872673a7ff1986a19e798c51684d16afe5` 构建。新发行提交登记的模板 gitlink 为 `870828ac916c8a7e56e320777a904232f9d64aca`，收尾归档提交为 `71dd590ad888c453f87bdc53d234864e897ff4eb`。[旧发行树](https://github.com/dusdong/du.aspnetboilerplate/tree/cebc3e38a511783092963893bf5ad3161d0f0a19) · [新发行树](https://github.com/dusdong/du.aspnetboilerplate/tree/791a6d46ff82c5de304ff132a396f456f82fd998) · [固定消费树](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5)

从 nuget.org V3 匿名重读两版共 14 个不同归档，本机请求由 `nuget.azure.cn` 提供内容。逐件核对 ID、精确版本、签后 SHA-256、nuspec 仓库和提交、仓库签名成员及已验下载登记。新发 `Du.Abp.AspNetCore 10.5.2` 的冻结主包 SHA-256 为 `891f8b2b0b3bb4f5dc8769180afe0a993ccc0dc77e5cc42955397caf8eedbe83`，签后为 `5f252be5452f7e20a416c29d5b52556b87077cea5f276b8b24686b1ab44681d1`，包含同样的 11 个冻结成员及新增的仓库签名成员。nuspec 的提交直接指向框架 `7d9a9d88`。两个已验 PDB 分别与附件记载的目标 DLL 和 PDB 摘要对账。[公开签后主包](https://www.nuget.org/packages/Du.Abp.AspNetCore/10.5.2) · [符号及验签复核入口](r5-public-release.md#应用视图保护单包公开发行结果)

沿用项包括 `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1` 及九个 `10.5.1` 包。两版对这十二项的上传摘要、签后摘要、签名成员和 nuspec 来源一致。引擎登记的编译提交为 `54f6277a`，Collection 为 `306b49d7`，适配器与九个框架包为 `bed57726`。Collection 和适配器沿用已有冻结批次的可重放源码证据。十二项完整签后摘要沿用历史主包表中 `v10.5.2` 的对应行。[上一版签后实物](#主包与签后实物) · [冻结提交与编译基点](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/source-and-engine-validation.md#三包待发批次)

### 两版四入口的原图和资产差异

下表八项均为发布者原图，核对了报告、对应图摘要、资产和输出回执、固定模板、入口、TFM 与唯一还原源 `https://api.nuget.org/v3/index.json`。两版构建均为 macOS ARM64、`osx-arm64`、SDK `10.0.404`，从原报告登记的空缓存还原。八项原图均可核验，本轮补图为 0。

| TFM / 入口 | v10.5.2 原图 SHA-256 | v10.5.3 原图 SHA-256 | 两版包数（直接 / 传递，其中维护包） | 两版依赖边数 |
| --- | --- | --- | --- | ---: |
| `net9.0` Web.Host | `91148034cf51ceb01517f2c50d12a4ed973d93a78dcbd5492837de0264b53b72` | `4f965a04a7572663b2c65ed3551a95ca01b85d0c27539de87d4c6f8b0b400696` | 116（2 / 114，13） | 216 |
| `net9.0` Migrator | `2c755b7c853bdcc8079b54e1f3c69075f3509a71aafe1db1f243ca159f0abafb` | `e529bbd9f9b2b0af7985021280ea12c131d5334f235fba7a9998adde87220611` | 81（1 / 80，10） | 148 |
| `net10.0` Web.Host | `7f6a2423465beca5de2fe2176509c0c04d245e49fc18ba42a238184e3dc22a54` | `4a0b59b8e8341734fe94e0511b38c6c2ac5b41c4d5af04218af27caed1d2419b` | 94（2 / 92，13） | 163 |
| `net10.0` Migrator | `fb01882114f88ca0f4f3ba32217ab24bb8defb854258c839fb2eca4f3db45c69` | `1c94353a3481846846211ed95313d8b9e532ce52b5bd7f0510ca10c5a7df618a` | 66（1 / 65，10） | 115 |

旧版取[上次审查登记的原同库升级](#四入口的原始还原图)及其 `net9-build` 子报告。新版取验收机 Git 目录 `publish-r5-aspnetcore-app-view-release/package-4/formal.xaXJps3z/publisher/r5-app-view-public-build-pzlsu2k0/`。用 `matrix.json` 定位每个 `<TFM>-<入口>/report.json`，并与校验附件、`publisher-verified.json` 对账。报告的 `rawAssets[入口]` 指向还原原图，`build-assets.json`、`assets-inventory.json` 和 `<入口>-output.json` 记录实际构建选择。普通克隆需要补图时，从固定模板归档按两版相应的 Web.Core 引用和 TFM 还原目标入口，用独立空缓存并记录新图身份。[原构建复核入口](r5-public-release.md#应用视图保护单包的公开消费) · [定向补图条件](../../openspec/changes/archive/2026-12-02-review-r5-app-view-public-baseline/design.md#工作包-3--原图运行回执和定向补图)

四入口的包 ID 集与边的父子关系相同。两代 Web.Host 中，经 `Web.Host → Web.Core → Du.Abp.AspNetCore` 传递引入的约束及解析版本由 `[10.5.1] / 10.5.1` 变为 `[10.5.2] / 10.5.2`，这是两代各自唯一改变的约束和解析边。分别有 21 和 17 条最短引入路径包含新的中间包版本，路径的节点关系和下游包自身的解析值一致。包内容 SHA-512、签后包摘要、编译包资产及 Release 包资产均只改变对应的 `Abp.AspNetCore.dll` 所属包。其他直接及传递包、所选包内资产路径、分析器、SDK 引用包及共享框架声明一致。两代 Migrator 的包闭包、约束、路径和编译、输出的包资产逐项一致。

各 Host 的 Release 总文件另有 13 项项目生成文件的摘要变化，包含模板 DLL、PDB、Host 的 `.deps.json` 和两份静态资源清单。各 Migrator 有 6 项项目 DLL、PDB 摘要变化。两版编译选用的项目引用 DLL 摘要一致。完整差异保留原先和当前的记录值，供核对两次构建的项目产物。

### 签后 DLL 与历史进程实载

各 Host 的 13 个维护包全部有 Release DLL，其中 12 个在采样进程中实载，`Du.AutoMapper.Collection` 有输出。各 Migrator 的 10 个维护包全部有 Release DLL，其中 7 个实载，三份映射包有输出。两个版本的两代 Migrator 对 `Abp.AspNetCore`、`Abp.AspNetCore.SignalR`、`Abp.Web.Common` 的包图、实际 Release 目录及进程采样均为缺席，三层证据分别复核。

| TFM | 旧版 Host / Migrator PID | 新版同库升级 Host / Migrator PID | 两版实际 .NET / ASP.NET Core | 两版实际 EF Core / SQL Server Provider |
| --- | --- | --- | --- | --- |
| `net9.0` | `75217 / 75158` | `61631 / 61388` | `9.0.10 / 9.0.10` | `9.0.18 / 9.0.5` |
| `net10.0` | `75529 / 75503` | `62241 / 61923` | `10.0.15 / 10.0.15` | `10.0.15 / 10.0.15` |

两版表内进程均退出 0。新版新装和同库升级的报告分别对应运行 `8b5435c28092e2b9`、`4c19b20eb6c4042c`，11 个原进程的报告、加载清单、PID 及 Release 输出均对账。新旧 Host 中实际加载的 `Abp.AspNetCore.dll` 与对应签后包成员、编译及 Release 输出一致。两个目标的新摘要分别为 `b30b89ed8802d539bc414acf3353e8872c632c1c7c4e2ac054137a41648f1622` 和 `17780eff479cda99acabe950b2b06a7338bd7242d6fca62712da67c25f3456be`，包身份以签后归档和还原记录为准。[公开运行验收及恢复点](r5-public-release.md#应用视图保护单包的公开消费)

历史新装和同库升级使用隔离 SQL Server 2022 `16.0.4236.2`。新版两代 Host 的默认及隔离启用情形记录了正常视图的允许或拒绝、选取和渲染计数，另有租户登录、授权查询、迁移接续与双恢复点证据。两版两代 Host 都采到 Razor 运行时编译程序集。现场的有效 Razor 编译配置、部署暴露及部署进程仍按现场证据判断。本轮复读已通过的原件，运行证据的范围沿用原验收。[保护版发行验收](../../openspec/changes/archive/2026-12-02-publish-r5-aspnetcore-app-view-release/tasks.md#4-公开源消费与发行收尾)

验收机 Git 目录的 `review-r5-app-view-public-baseline/package-3/` 保存匿名请求和结果、来源与独立摘要、审计命令和退出码。用 `graph-sources.json` 找到原报告、图与资产回执，用 `dependency-closures.json`、`dependency-differences.json` 复算边、版本、路径与资产，用 `runtime-evidence.json` 核对实际加载。新版四图 `v10.5.3-dependencies.json` 和 `v10.5.3-dependencies.tsv` 共 357 条逐入口包记录、194 个去重的实际 ID／解析版本，另有 46 条维护包原名记录、13 个去重的上游 ID／基点版本，供后续公告重算。

### 三仓六分支与本轮源码处置

**本轮维护包需补丁。** 经典 ABP 上游新增 #7221，生产签后 `Du.Abp 10.5.1` 和 `Du.Abp.AspNetCore 10.5.2` 的两条 Webhook 发送实现缺少该防护。需要处理可由租户或其他不受信任来源设置目的地的应用。固定模板四入口核查确认了包及加载身份，部署是否启用 Webhook、权限边界和实际出站策略由各应用核对。已公开的应用视图保护 #7223 有独立的签后包及行为回执。[上游 #7221](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7221) · [上游 #7223](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7223) · [公开消费](r5-public-release.md#应用视图保护单包的公开消费)

2026-12-02 UTC，按 [18:16 检查点](#1816-增量复核) 六个完整 SHA 读回精确 Git 引用并做六次比较。四条一致，另两条分别前进三和一个提交，均无落后。六次比较均完整读到末页，四个新增提交逐项读回。三仓 Release 分页为 `100+100+51 / 58 / 15`，标签为 `100+100+55 / 72 / 29`，仓库公告为 `0 / 3 / 0`，与上轮相比无新增、移除或修订。精确回读经典 ABP `v10.5.1`、引擎 `v14.0.0`、`v15.1.3`、`v15.1.4`、`v16.3.0`、`v17.0.0`，及 Collection `v11.0.0`、`v12.0.0`、`v13.0.0`，各标签对象同分页清单记录的提交。[经典 ABP 发行](https://github.com/aspnetboilerplate/aspnetboilerplate/releases) · [AutoMapper 发行](https://github.com/LuckyPennySoftware/AutoMapper/releases) · [Collection 发行](https://github.com/AutoMapper/AutoMapper.Collection/releases)

| 官方仓库和分支 | 18:16 完整 SHA | 本轮完整 SHA（下轮起点） |
| --- | --- | --- |
| 经典 ABP `master` | `6c4580c5e7ea41154696c071a53fd200059a768b` | `6c4580c5e7ea41154696c071a53fd200059a768b` |
| 经典 ABP `dev` | `a03ffc894799715ac87ef42140ec9014084c7dee` | `b40404cc6e7a9fa836acb691684c7156c0f9e2c3`（#7221） |
| AutoMapper `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `c73acdd92eb1b57a4a152ed678bea68321aac895` |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` | `c121622bb1644728ea50e8f35ff1488145db187a` |
| AutoMapper `main` | `586532c663fb48393f38b35664b3f446fa455c42` | `6fb123e235695267d63355a5871773c206db200b`（#4688） |
| Collection `master` | `5301edbc689a9696bdd7c396452669434e75989a` | `5301edbc689a9696bdd7c396452669434e75989a` |

| 事项 | 适用证据和本轮处置 |
| --- | --- |
| 经典 ABP #7221 | **需处理。** 上游要求 Webhook 连接默认限制非公开目的地。固定组合的 `Du.Abp 10.5.1` 签后包指向 `bed57726`，其 Webhook 源码与 `7d9a9d88` 相同。公开 `Du.Abp.AspNetCore 10.5.2` 指向 `7d9a9d88`，ASP.NET Core 的具名 HTTP 客户端仍沿用原注册。两份签后包各目标 DLL 经源码标识和 SHA-256 联到历史实载，两个 Host 带有核心和 ASP.NET Core 两份实现，两个 Migrator 实载核心 DLL，图、输出与进程均无 ASP.NET Core 包。固定模板业务源码未见调用 Webhook 发布或配置入口，架构迁移含相关表定义。历史进程证明 DLL 加载，业务回执未覆盖 Webhook 外发，现场使用、订阅权限和出站控制仍需核实。[上游修复](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7221) · [核心生产源码](https://github.com/dusdong/aspnetboilerplate/blob/bed57726b56f6f9de5c2d82e8dbe55e0130bddd0/src/Abp/Webhooks/DefaultWebhookSender.cs) · [ASP.NET Core 生产注册](https://github.com/dusdong/aspnetboilerplate/blob/7d9a9d88e491567bc36c7e8d14c5ed930574e69b/src/Abp.AspNetCore/AspNetCore/AbpServiceCollectionExtensions.cs) |
| 经典 ABP #7223 | **已有修复。** 官方 PR 合入提交为 `a03ffc89`，仍在 `dev` 终点历史。回补 `24eabea21ad51a7393a02d15ad3fa2218a727545` 是 `7d9a9d88` 的祖先。两代 Host 实载签后包各自目标 DLL，历史公开回执每代默认两次 404、选取和渲染各零，明确启用后目录内 200、各一次选取和渲染，目录外 404、各零。旧 AngularJS 使用方按自身目录和正常业务验收显式启用。Razor RuntimeCompilation DLL 实载只证明组件加载，现场有效编译、MVC 注册及代理可达性继续独立核对。[官方 PR](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7223) · [生产回补](https://github.com/dusdong/aspnetboilerplate/commit/24eabea21ad51a7393a02d15ad3fa2218a727545) · [签后实载](#签后-dll-与历史进程实载) |
| 经典 ABP #7219 | **已有修复。** `d08617b51bb7c7e5d0bea942e7e10b2677240c35` 仍是框架生产树祖先，四入口沿用 `Du.Abp.EntityFrameworkCore 10.5.1` 同一签后包。更换 Provider、EF Core 或查询编译路径后重验隔离作用域。[#7219](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7219) · [历史回归](r1-efcore-query-filter.md#回归结果) |
| AutoMapper #4688 | **待核实。** 上游修正了循环映射规划中内层移除外层路径记录造成的成员声明顺序差异。签后引擎生产树 `54f6277a` 仍有无条件移除路径的逻辑，同时已叠加 14 版深度和引用处理的回补。原集合顺序和深度相关报告覆盖各自既有用例。以实际 14 版对照成员顺序和 `MaxExecutionPlanDepth`，同时复核引用保持和已有深度防护，再决定引擎回补。[#4688](https://github.com/LuckyPennySoftware/AutoMapper/pull/4688) · [14 版生产源码](https://github.com/dusdong/AutoMapper/blob/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper/Execution/TypeMapPlanBuilder.cs#L84) |
| AutoMapper #4651、#4676、#4675 | **已有修复。** 本版继续使用 `54f6277a` 的同摘要映射 DLL，原冷态注册、暖态预热及普通订单的行为回执适用。引擎或 Collection 更换时重验集合上下文优先和旧注册顺序。[同实物验收](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎) |
| AutoMapper #4604 | **待核实。** 原 PR 及评论无满足条件的新证据。固定 14 仍使用原源表达式，等可空扩展方法与 `MapAtRuntime` 的实际消费者场景或定向回归。[#4604](https://github.com/LuckyPennySoftware/AutoMapper/pull/4604) |
| AutoMapper #4607 / #4567 | **暂缓。** 原 PR、Issue 和评论无满足条件的新证据。上游 14.0.0 案例仍需与本版旧开放泛型注册顺序和继承一起作兼容对照。[#4607](https://github.com/LuckyPennySoftware/AutoMapper/pull/4607) · [#4567](https://github.com/LuckyPennySoftware/AutoMapper/issues/4567) |
| AutoMapper #4605 | **暂缓。** 原 PR 及评论无满足条件的新证据。继续用现有命名切分规则，收到消费者实例后同时复核旧命名配置。[#4605](https://github.com/LuckyPennySoftware/AutoMapper/pull/4605) |
| AutoMapper #4655 | **暂缓。** 原 PR 及评论无满足条件的新证据。继续保持 14 版旧条件委托行为，取得场景后复核传给委托的值及兼容结果。[#4655](https://github.com/LuckyPennySoftware/AutoMapper/pull/4655) |
| AutoMapper #4576、#4582、#4606、#4645、#4681 与 Collection #192、#196 | **本组合不适用。** 本轮复读原 PR。前组许可修改针对较新引擎，后组涉及后续 TFM 与引擎大版本。采用对应大版本时重查。[原处置及条件](r5-first-maintenance-review.md#较新映射维护线的其他修复) |

### 四入口包公告与服务适用性

从 [NuGet 服务索引](https://api.nuget.org/v3/index.json) 发现 VulnerabilityInfo。默认路径返回地区旧索引，全球索引列出的原域名两页也经地区重定向返回 404。官方全球 CDN 的索引和实际两页均 HTTP 200。解压 `base` 仍有 666 个 ID，水位 `2026-11-30T23:39:07.7194407Z`，SHA-256 `58a2402857b69c9032e26fb75dcac4ee6d7cbeb06c6fca5c9d4e5bfd6115dce6`。空 `update` 水位推进为 `2026-12-02T05:39:15.8582954Z`，SHA-256 `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a`。按官方规则合并全部页，有效区间无新增、修订或撤回。[全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [NuGet 合并规则](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info)

GitHub NuGet 覆盖当前四图实际名和上游名共 140 个 ID，12 批按审查、未审查、恶意包三类各读常规和撤回查询，72 次均到末页。35 条按 GHSA 精确回读，33 条有效，历史撤回仍为 `GHSA-8g9c-28fc-mcx2`、`GHSA-8rfx-6mr3-5jh3`。从上轮起点重叠查询更新与撤回，六次均为空，逐项范围、发布、修订、撤回信息无变化。[GitHub 公告查询规范](https://docs.github.com/en/rest/security-advisories/global-advisories) · [历史撤回一](https://github.com/advisories/GHSA-8g9c-28fc-mcx2) · [历史撤回二](https://github.com/advisories/GHSA-8rfx-6mr3-5jh3)

从本版四张原图重算，按 `NuGet.Versioning` 对 **357 条实际入口记录、46 条上游原名记录** 比较，分别去重为 194、13 种 ID／版本组合。每行保留依赖路径、所选资产、实际身份与原名／基点，以及命中的两源版本区间。两源均无实际发布身份命中，各入口唯一命中的原名组合均为 `AutoMapper 14.0.0`（`bf76a5819e1bad7af7db5382bf0f3a0178048a15`）的三条公告，两源各得到 12 条入口与公告匹配。#7221 的补丁决定来自新上游修复与生产源码实物对账。[原图和资产](#两版四入口的原图和资产差异) · [签后附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json)

| 入口 | 实际身份／原身份 | 原名命中的本版资产 |
| --- | --- | --- |
| `net9.0` Web.Host | 116 / 13 | 通过 `Web.Core > Application > Core > Du.Abp.AutoMapper` 使用 `Du.AutoMapper 14.0.1`，进程实载 |
| `net9.0` Migrator | 81 / 10 | 通过 `Core > Du.Abp.AutoMapper` 使用同一引擎，进入输出 |
| `net10.0` Web.Host | 94 / 13 | 同 Web.Host 路径和版本，进程实载 |
| `net10.0` Migrator | 66 / 10 | 同 Migrator 路径和版本，进入输出 |

| 公告及范围（NuGet／GitHub） | 本版处置 |
| --- | --- |
| CVE-2026-32933，`(,15.1.1)`／`<15.1.1` | **已有修复。** 同摘要 DLL 的 `reference-graph` 证明默认深度有界、保留自引用和现有对象更新。上游 15.x 的发布说明仍指向 15.1.3 及以上。[公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-rvv3-g6hj-g44x) · [v15.1.3](https://github.com/LuckyPennySoftware/AutoMapper/releases/tag/v15.1.3) |
| CVE-2026-128082，`(,15.1.4)`／`<15.1.4` | **已有修复。** 同摘要 DLL 的 `constructor-depth` 覆盖构造路径的显式及默认深度，以及常规异常后的恢复。[公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-6vhm-j9h7-f9gh) |
| CVE-2026-128081，`(,15.1.4)`／`<15.1.4` | **已有修复。** 同摘要 DLL 的 `runtime-dispatch`、`application-exception` 覆盖运行时分派和受控异常恢复。运行栈保护由同 DLL 的 IL 与官方契约佐证，CLR 实际低栈触发待观察。[公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-gpwp-5797-mjff) · [同摘要 DLL 和回执](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎) |

Microsoft 公告仓重叠查询到空页，Runtime、ASP.NET Core、SDK、EF Core 仓库公告分别为 `96 / 56 / 14 / 0`，110 条历史公告逐项回读无新增修订或撤回。两代发行时的两个共享框架及现行服务元数据分别对账。固定消费实测在 macOS ARM64（`osx-arm64`）和 SDK `10.0.404` 上进行，其他操作系统及 RID 按各自的实际资产判断。[服务公告仓](https://github.com/dotnet/announcements/issues) · [支持政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [正式发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json)

| 实测入口或产品边界 | 处置 |
| --- | --- |
| 两个 `net9.0` 入口的 `Microsoft.NETCore.App`、`Microsoft.AspNetCore.App` 各 `9.0.10` | 两个共享框架均命中官方已知版本范围。运行时包括 CVE-2026-111497、CVE-2026-109475，ASP.NET Core 包括 CVE-2026-70175 及 11 月 CVE-2026-109476、114146、114147、114149。功能暴露按实际应用路径核对。两套 `9.0.23` 为末版，.NET 9 已于 2026-11-10 结束支持，继续迁移至 .NET 10 LTS。[Runtime 公告](https://github.com/dotnet/runtime/security/advisories/GHSA-3g4v-f5gv-c7xf) · [Brotli 10 月带外](https://github.com/dotnet/announcements/issues/494) · [ASP.NET Core 10 月](https://github.com/dotnet/announcements/issues/457) · [ASP.NET Core 11 月](https://github.com/dotnet/announcements/issues/504) |
| 两个 `net10.0` 入口的两个共享框架各 `10.0.15` | 达到当前 .NET 10 两个共享框架服务版，LTS 支持至 2028-11-14。维护最新受支持服务版并复核进程实载。历史 Windows 和 Linux 带外项分别按 Windows 产品和 Linux tarball／源构建范围，均不适用此次 macOS 实测。[.NET 10 正式明细](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json) · [Windows 公告](https://github.com/dotnet/announcements/issues/493) · [Linux 公告](https://github.com/dotnet/announcements/issues/495) |
| SDK、独立包与生成代码 | CVE-2026-105544 指向 SDK／VSTest，SDK `10.0.404` 已达到修复版。CVE-2026-118747 指向 Cbor 独立包，四图均无此资产。CVE-2026-118741 指向 Identity 生成工具和生成代码，四图均无相应生成工具，固定模板用自己的 `UserAppService.ResetPassword`，派生应用查自己的生成代码和功能路径。四图的 EF Core 与 SQL Server Provider 按 NuGet 及进程资产单独登记，9 代实载分别为 `9.0.18 / 9.0.5`，10 代均 `10.0.15`。[VSTest 公告](https://github.com/dotnet/announcements/issues/517) · [Cbor 公告](https://github.com/dotnet/runtime/security/advisories/GHSA-vmv3-wvjp-wqpj) · [Identity 公告](https://github.com/dotnet/announcements/issues/525) |

**CVE-2026-56158 的组件、版本区间及 RID 仍待核实。** 本轮两代 7 月正式说明及元数据仍列该 ID，Windows .NET Framework 8 月文档修订的范围仍限该产品线。微软 7 月服务博客未列，MSRC 与 CVE 页面未给可读矩阵，单条 API 和 GitHub 官方 CVE 文件内容 API 404，原始文件域读取超时；7 月与 11 月 CVRF 返回 200 且缺此条，12 月 CVRF 404。NVD 及 GitHub 公告精确查询均无条目。两代实载版本与 7 月发行记录只能比较时间先后，四入口的确切适用性仍须可读产品矩阵。服务来源的增量查询已完成，单项最后完整服务查询参考仍为 `2026-11-30T23:05:28Z`。若官方矩阵出现，按组件、版本与 RID 复核；若指向独立包，再按四图重配。当前维护包决定依据 #7221 的独立证据。[.NET 9.0.18](https://github.com/dotnet/core/blob/main/release-notes/9.0/9.0.18/9.0.18.md) · [.NET 10.0.10](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md) · [Framework 文档修订](https://github.com/dotnet/docs/pull/55445) · [MSRC 单条](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CVE Program](https://www.cve.org/CVERecord?id=CVE-2026-56158)

### 责任与下轮续查

| 负责方 | 行动和复查条件 |
| --- | --- |
| 维护包 | 由经典框架子仓单独评估并回补 #7221，覆盖核心发送器及 ASP.NET Core 具名 HTTP 客户端，保留 #7223 及现有 Webhook 公网正常业务。梳理自定义 HTTP 处理程序、代理、原有内网业务、配置扩展接口的兼容影响，确定两包精确依赖和发行范围。以隔离、受控的正常业务与拒绝行为、实际签后包、两代 Host 及 Migrator 隔离库接续作验收。后续若取到 AutoMapper #4688 的固定 14 版行为对照，再独立作引擎决定。 |
| 模板 | 固定在 `2e953687` 沿用现有审查身份，候选确定后调整确切依赖并复算四图。查 Host 自定义 Webhook 注册及正常出站通知，复验两代视图默认关闭和旧 AngularJS 显式使用场景、两代隔离库业务及回退。 |
| 运行环境 | 对使用 Webhook 的现有部署收紧出站范围和目的地策略，核对自定义客户端、代理与配置；继续将 `9.0.10` 迁至受支持的 .NET 10 服务版。核对 Host 和 Migrator 的实际加载路径。部署配置、OS／RID 或官方范围变动时复查。 |
| 消费者 | 复核由谁可创建或修改订阅、实际启用的 Webhook 和出站规则，按业务限制到受信任目标。核对旧应用视图的部署暴露及有效 Razor 编译。若仍须运行旧组合，保留已验宿主保护并验证隔离库恢复点和同租户业务。公开反馈新增或应用配置改变后按实际图复查。[公开安装](r5-public-install.md#应用视图保护单包安装) · [回退指南](r5-consumer-package-rollback.md) |

下表时刻均为 UTC。对完成的来源使用本轮开始作为下一轮重叠起点，六分支按表内完整终点接续。主仓公开 Issues 和评论分别成功读到空页，观察期内无新的公开升级、回退或使用反馈，仓库未启用 Discussions。[主仓公开反馈](https://github.com/dusdong/du.aspnetboilerplate/issues)

| 来源 | 上轮起点与本轮完成范围 | 下次重叠起点 |
| --- | --- | --- |
| 三仓源码、发行、标签与公告 | 六个上轮 SHA；本轮主要分页 `2026-12-02T09:11:52Z–09:12:44Z`，补读 #7223、#7221、#4688 及相关原议题和评论至 `09:15:30Z`。 | 上表六个终点，继续对账发行、标签与仓库公告完整分页。 |
| NuGet VulnerabilityInfo | 对照上轮全部页，`2026-12-02T09:11:51Z–09:12:44Z`，两页完整。 | 本轮两个页水位与索引 SHA-256 `5676af8676a9898eed38c1668e4e21a981a198da61ae8567b63f390c020769e3`，重读届时索引与全部页。 |
| GitHub NuGet | 自 `2026-12-01T10:16:35Z`，本轮 `2026-12-02T09:11:55Z–09:12:31Z`，覆盖增量、完整存量及精确记录。 | `2026-12-02T09:11:55Z`。 |
| Microsoft 服务 | 自 `2026-12-01T10:16:31Z`，本轮 `2026-12-02T09:11:51Z–09:12:09Z`，已到分页终点。 | `2026-12-02T09:11:51Z`；CVE-2026-56158 按上文单项参考和固定入口补查。 |
| 主仓 Issues | 自 `2026-12-01T10:16:39Z`，本轮 `2026-12-02T09:11:59Z–09:12:00Z`，0 条。 | `2026-12-02T09:11:59Z`。 |
| 主仓 Issue 评论 | 自 `2026-12-01T10:16:39Z`，本轮 `2026-12-02T09:11:59Z–09:12:00Z`，0 条。 | `2026-12-02T09:11:59Z`。 |

验收机 Git 目录 `.git/review-r5-app-view-public-baseline/package-4/` 保留原请求与分页 `raw/`、区间比较 `summary.json`、逐入口的 `entry-matches.json`、源码与签后包和历史行为的 `source-package-behavior.json`、运行退出码及 `SHA256SUMS`。公开核查使用 GitHub REST、NuGet CDN、Microsoft 及 CVE 官方发布入口；本轮使用已核验的签后包、原图及历史进程回执。普通克隆可用上述公开链接和固定入口复查，四图缺失时按 [公开消费入口](r5-public-release.md#应用视图保护单包的公开消费) 定向重建。现场部署与新补丁行为仍需对应验收。

## 2026-12-03 公开 Webhook 保护版审查

**维护包决定：无需补丁。** 本轮限于公开签后 `v10.5.4`、固定模板 `2e9536872673a7ff1986a19e798c51684d16afe5` 的 `net9.0` 和 `net10.0` Web.Host／Migrator 四入口，以及下文列明的实包专项。#7221 已在本版两份源码包回补，#7223 与三则映射旧公告均有当前实载或同 DLL 的修复证据。重算四入口两源公告后无实际发行包命中。#4688 确认样本中的执行计划差异，四格正常业务观测一致。CVE-2026-56158 仍影响部署适用性判断，现有官方资料只将该 ID 关联到服务发行记录，四图、签后产物和独立包公告均无证据将它归到固定维护包。部署继续按受支持的 .NET 服务基线执行，下文列出补证条件。[维护决定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-首轮有可交接的补丁决定) · [公开发行及运行验收](r5-public-release.md#webhook-1054-公开发行与运行验收)

### 双版发行和签后实物

| 公开版本 | Release ID／附注标签对象 | 解引用发行提交 | 协调收尾 |
| --- | --- | --- | --- |
| [`v10.5.3`](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.3) | 465909963 · `7a8ada8d12b2bcbdc7f8e3bd968d9deb8bd913f9` | `791a6d46ff82c5de304ff132a396f456f82fd998` | `71dd590ad888c453f87bdc53d234864e897ff4eb` |
| [`v10.5.4`](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) | 467126422 · `d8334a3b5edc218e45e0f7918c02ba7b0e680709` | `777277030de32d2de02d9d71642cc1b8c957fc31` | `57781671ab46c5610ecf0049b5230310763e4ab1` |

匿名下载唯一公开附件并与 GitHub 资产摘要及独立登记比对。旧版 17,844 字节，SHA-256 为 `f9d7ec13ade1b74d8463b6d179b304c30040507da176258860b5d06948d566e4`。新版 77,898 字节，SHA-256 为 `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68`。[旧版附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json) · [新版附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.4/R5-WEBHOOK-PACKAGE-CHECKSUMS.json)

公开 Git 引用与本机解引用和发行树一致。经典 ABP 生产 gitlink 从 `7d9a9d88e491567bc36c7e8d14c5ed930574e69b` 到 `4ee958b9747dbff17030aa470a15750d5b513d2c`。AutoMapper 为 `54f6277af80783e5d07e896f75df0dcc0c4b4502`，Collection 为 `d22aaf58469d760502864fbb6f575b6505dd8334`，两版相同。两版固定消费模板为 `2e9536872673a7ff1986a19e798c51684d16afe5`，其树为 `b6a9e7386e3073e820eed83fe418d6c6096468bc`。两版发行树的模板 gitlink 为 `870828ac916c8a7e56e320777a904232f9d64aca`，新版协调收尾的模板文档 gitlink 为 `91dffff659ce485207874b7f74af7e726d79d412`。[固定模板](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5) · [新版收尾](https://github.com/dusdong/du.aspnetboilerplate/commit/57781671ab46c5610ecf0049b5230310763e4ab1)

两版 26 条包记录对应 21 份不同的签后归档。旧版 13 件用 SDK `10.0.404` 对留存签后字节重新验签。新版复用 2026-12-03 03:18 UTC 的 Gallery／CDN 匿名取件、nuget.org 仓库验签和所有者回执，复算归档、签名成员、nuspec、依赖组、DLL 和 PDB，与公开清单逐件对账。[旧版签后主包](#发行身份和签后主包) · [新版逐包签后证据](r5-webhook-public-evidence/README.md)

| 新版实物 | 版本和来源 |
| --- | --- |
| 两份源码包 | `Du.Abp 10.5.4`（原 `10.5.1`）与 `Du.Abp.AspNetCore 10.5.4`（原 `10.5.2`）均从 `4ee958b9` 编译，两代目标 DLL 均换为新字节。 |
| 六份依赖派生包 | `Du.Abp.AspNetCore.SignalR`、`Du.Abp.AutoMapper`、`Du.Abp.Castle.Log4Net`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore` 均升至 `10.5.4`。旧版 `Du.Abp.AutoMapper` 为 `10.5.2`，其余五份为 `10.5.1`。新旧签后归档、依赖与打包成员有差异，沿用 `bed57726` 的同字节 DLL。 |
| 五份沿用包 | `Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Web.Common` 各 `10.5.1`，编译来源为 `bed57726`，另有 `Du.AutoMapper 14.0.1`（`54f6277a`）和 `Du.AutoMapper.Collection 11.0.1`（`306b49d7`，为生产 gitlink `d22aaf58` 的祖先）。整件签后归档与旧版相同。 |

### 八份原图、四入口差异和历史实载

以下 SHA-256 针对原始 `project.assets.json`。八份均通过独立登记核对，补图 0 份。旧版原报告摘要对应公开附件的发布者回执。新版四份 `build.json` 本轮复算，历史发行未为这四份报告另行公布独立摘要。新版原图与固定摘要及报告相符，Release 清单由留存文件复算并对账四入口回执与业务库存。新版业务 `business/report.json` SHA-256 为 `8ad7cf83f21fc62782c7ee49228ae981499de2e71bc517e14ef66a0c94485376`。普通克隆可用两个公开固定入口按相应版本定向冷还原，生成的新图应登记为重建并保留与历史原图的差异。[旧版公开消费](r5-public-release.md#应用视图保护单包的公开消费) · [新版固定安装](r5-public-install.md#webhook-出站保护安装) · [跨版重建规则](../../openspec/specs/maintenance-release-review/spec.md#scenario-跨版对照缺少原图或原件校验失败)

| 入口 | `v10.5.3` 原图 SHA-256 | `v10.5.4` 原图 SHA-256 |
| --- | --- | --- |
| `net9.0` Web.Host | `4f965a04a7572663b2c65ed3551a95ca01b85d0c27539de87d4c6f8b0b400696` | `963d0fa2963a35e0214b97ceff5b8219fa3477259c043957395513182e21860c` |
| `net9.0` Migrator | `e529bbd9f9b2b0af7985021280ea12c131d5334f235fba7a9998adde87220611` | `ba91c99ed42b28b181cf0586d0780731daf4f00a0518b04dfda9693f2b09fca0` |
| `net10.0` Web.Host | `4a0b59b8e8341734fe94e0511b38c6c2ac5b41c4d5af04218af27caed1d2419b` | `08aa7c23753134727f28b2fd79fd250d5cdbaf6c189546ae991ffaddb5300caa` |
| `net10.0` Migrator | `1c94353a3481846846211ed95313d8b9e532ce52b5bd7f0510ca10c5a7df618a` | `1394940fb6a0151112f6bd9b0d7469062c7e250e42e695f9d3fb85f35fe80526` |

| 入口 | 每版直接＋传递包 | 旧→新依赖边总数／变化边 | 每版维护包解析／实载 | 代表 PID 旧→新／新版业务 |
| --- | ---: | ---: | ---: | --- |
| `net9.0` Web.Host | 2＋114 | 216→217／15 | 13／12 | 61631→64287／73049 |
| `net9.0` Migrator | 1＋80 | 148→148／9 | 10／7 | 61388→64212／72905 |
| `net10.0` Web.Host | 2＋92 | 163→164／15 | 13／12 | 62241→64420／74114 |
| `net10.0` Migrator | 1＋65 | 115→115／9 | 10／7 | 61923→64324／73955 |

各 Host 升级 8 件，新增 `Web.Core` 所引 `Du.Abp.AspNetCore` 到 `Du.Abp [10.5.4]` 的一条包间依赖，另有 14 条边的约束或解析值变化。各 Migrator 升级其中 6 件，升级范围排除 ASP.NET Core 与 SignalR 两包，9 条边的约束或解析值变化。全部包 ID、第三方版本、所选资产角色与路径、SDK 目标图的框架引用和包清单中的分析器路径均一致。旧新版完整直接／传递路径、入边约束和选定资产保存在逐入口清单。[固定引用](r5-public-install.md#固定模板及引用)

各入口 Release 文件集合一致。两个 Host 各有 15 项文件变字节，包 DLL 为 `Abp.dll` 和 `Abp.AspNetCore.dll`。两个 Migrator 各有 8 项文件变字节，包 DLL 为 `Abp.dll`。Host 的 `Du.AutoMapper.Collection` 有 Release 输出，历史进程未实载。Migrator 的 `Du.Abp.AutoMapper`、`Du.AutoMapper`、`Du.AutoMapper.Collection` 有输出，历史进程未实载。两代 Migrator 的包图、输出与进程均排除 `Du.Abp.AspNetCore`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.Web.Common`。

两版固定模板四入口为 macOS 27.2.1 ARM64、`osx-arm64`、SDK `10.0.404`、SQL Server Developer `16.0.4236.2`。两代 .NET 与 ASP.NET Core 分别实载 `9.0.10`、`10.0.15`。两代 EF Core／SQL Server Provider／SqlClient 分别为 `9.0.18 / 9.0.5 / 5.1.6` 和 `10.0.15 / 10.0.15 / 6.1.7`。旧版 11 个、新版四入口 4 个、新版历史业务 13 个进程（含受保护回退）均有退出 0 的原回执。新版进程的临时运行副本已清理，实载按原 PID、路径、摘要及留存同字节 Release 文件对账。独立 Linux ARM64 上的核心单包、默认发送、订阅与回退按各原镜像及 `9.0.23` 或 `10.0.12` 的实际组合引用。[两版历史运行](r5-public-release.md#webhook-1054-公开发行与运行验收)

新版源码包对应的签后归档成员、Release 输出与各实际加载入口使用同一 DLL 摘要。两代 Migrator 只加载下表的核心 DLL。

| TFM | `Abp.dll` SHA-256 | `Abp.AspNetCore.dll` SHA-256 |
| --- | --- | --- |
| `net9.0` | `d99357f34bbe87a004de7614b52a50ee6cc6975509fede6c8db4e4e2c555e32f` | `3cc13fcadb9f3559944838d0e4bbdb3bf0715ca973e1ab9801d52d61d6e1b0dc` |
| `net10.0` | `0a022e3afeb761df0009356d29ed9c45cccb341eca5fe916f503ea999c47f02a` | `caa2cdbb2d77492fd395251481ad45ad0775b6dc5a8aa56c82c42c1f6d2bcbfb` |

### 上游、公告和反馈的覆盖与下轮检查点

2026-12-03 UTC，从上轮终点逐条读回公开 Git 引用和比较页。六次比较各一页，领先、落后和新增提交均为 0。对账三仓完整发行和标签分页后，发行无新增、编辑或删除，标签无新增、移动或删除。仓库公告仍为经典 ABP 0、AutoMapper 3、Collection 0，三条公告无新增、修订、删除或撤回。精确查回上轮登记的九个相关标签及所指对象。三仓发行各页依次为 `100+100+51 / 58 / 15`，标签各页为 `100+100+55 / 72 / 29`。[经典 ABP 发行](https://github.com/aspnetboilerplate/aspnetboilerplate/releases) · [AutoMapper 发行](https://github.com/LuckyPennySoftware/AutoMapper/releases) · [Collection 发行](https://github.com/AutoMapper/AutoMapper.Collection/releases)

| 官方分支 | 12 月 2 日起点＝本轮终点＝下轮起点 |
| --- | --- |
| 经典 ABP `master` | `6c4580c5e7ea41154696c071a53fd200059a768b` |
| 经典 ABP `dev` | `b40404cc6e7a9fa836acb691684c7156c0f9e2c3` |
| AutoMapper `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` |
| AutoMapper `main` | `6fb123e235695267d63355a5871773c206db200b` |
| Collection `master` | `5301edbc689a9696bdd7c396452669434e75989a` |

下表本轮窗口均为 2026-12-03 UTC。公告存量与增量的新增、修订和撤回已按各来源对账。主仓 Issues 已启用，Discussions 未启用，观察窗口内无新的公开升级、回退或正常使用反馈。

| 来源 | 上轮重叠起点与本轮完成范围 | 下轮接续 |
| --- | --- | --- |
| 三仓源码、发行、标签和公告 | 从上表六个完整 SHA 接续，`06:18:04–06:21:36Z`，含比较、分页终点、相关议题和合并提交补读。 | 上表六个终点，继续比对完整快照。 |
| NuGet VulnerabilityInfo | 从旧索引 `5676af8676a9898eed38c1668e4e21a981a198da61ae8567b63f390c020769e3` 及 base `2026-11-30T23:39:07.7194407Z`、update `2026-12-02T05:39:15.8582954Z` 接续。`06:18:01–06:21:06Z`。地区重定向返回 2023 年旧索引或 404。以官方全球 CDN 重新取索引及全部两页，均 200，按 ID／URL／区间／严重度合并为 666 个 ID 和 8,021 条有效记录，区间无变化。 | 新索引 SHA-256 `77322a41f0449021911ed215e024ebe7c7a8793d6710943993912781f9e247c3`。base `2026-11-30T23:39:07.7194407Z`，update `2026-12-03T05:39:24.9911488Z` 为空页。再次发现索引并读取全部页。[全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [合并规则](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) |
| GitHub NuGet 公告 | 从 `2026-12-02T09:11:55Z` 重叠，`06:18:08–06:19:23Z`。两组身份并集 140 个 ID，分 12 批做 72 次存量查询，已审查、未审查、恶意类各含撤回查询，均一页到末页。6 次 `modified` 增量均为空页。将当前列表和上轮记录按 ID 合并精确回读 35 条，撤回项仍为 `GHSA-8g9c-28fc-mcx2`、`GHSA-8rfx-6mr3-5jh3`。去重后有效 33 条、68 个包区间，无新增、修订、撤回或脱离相关身份。 | `2026-12-03T06:18:08Z`。[公开公告接口](https://docs.github.com/en/rest/security-advisories/global-advisories) |
| Microsoft 服务 | 从 `2026-12-02T09:11:51Z` 重叠，`06:18:01–06:19:07Z`。公告 Issues 和评论各一空页。Runtime、ASP.NET Core、SDK、EF Core 仓库公告各到末页（96／56／14／0 条），另精确回读 110 条。正式发行元数据、两代 CVE 索引和既有公告均无变化。 | `2026-12-03T06:18:01Z`。CVE-2026-56158 沿单项检查点。[服务公告](https://github.com/dotnet/announcements/issues) · [正式发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) |
| CVE-2026-56158 单项 | 最后完整服务参考 `2026-11-30T23:05:28Z`。本轮 `06:18:01–06:21:37Z`，具体产品范围仍待核实。 | 保留单项最后完整参考。用 MSRC 单条及产品矩阵、CVE Program CNA 记录和微软正式产品范围续查。[MSRC](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CVE Program](https://www.cve.org/CVERecord?id=CVE-2026-56158) |
| 主仓 Issues | 从 `2026-12-02T09:11:59Z` 重叠，`06:19:13–06:19:13Z`，到末页，0 条。 | `2026-12-03T06:19:13Z`。[主仓 Issues](https://github.com/dusdong/du.aspnetboilerplate/issues) |
| 主仓 Issue 评论 | 从 `2026-12-02T09:11:59Z` 独立接续，`06:19:13–06:19:14Z`，到末页，0 条。 | `2026-12-03T06:19:13Z`，独立查询评论分页。[评论接口](https://docs.github.com/en/rest/issues/comments#list-issue-comments-for-a-repository) |

### 逐项处置与四入口公告匹配

重配本轮 NuGet 和 GitHub 完整有效区间。按实际包 ID 和解析版本重算 357 条，按维护包原名及签后实物的上游源码基点重算 46 条，分别去重为 194 和 13 个 ID／版本组合。经典 ABP、AutoMapper、Collection 基点分别是 `10.5.1`、`14.0.0`、`11.0.0`。两版各 403 条比较记录，28 条实际包改版，另 28 条上游原名行的维护包解析版本相应变化，上游比较基点一致。两源各有 0 条实际发行身份命中、12 条原名入口×公告命中，均为每入口的同三则 `AutoMapper 14.0.0` 旧公告，匹配区间与旧图逐项一致。

各 Host 经 `Web.Core → Application → Core → Du.Abp.AutoMapper 10.5.4`，各 Migrator 经 `Core → Du.Abp.AutoMapper 10.5.4`。四图均选择 `Du.AutoMapper 14.0.1` 的 `lib/net8.0/AutoMapper.dll`，SHA-256 为 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。该 DLL 在四入口 Release 对账通过，两个 Host 与既有专项均有同字节实载回执。两个 Migrator 按已验流程未加载该 DLL。[同 DLL 专项](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎)

| 事项 | 本轮处置及后续条件 |
| --- | --- |
| CVE-2026-32933 | **已有修复。** NuGet 区间 `(, 15.1.1)`，GitHub `< 15.1.1`，命中上游基点。同 DLL 既有 `reference-graph` 对照覆盖默认深度有界、引用保持和既有目标更新。[公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-rvv3-g6hj-g44x) |
| CVE-2026-128082 | **已有修复。** NuGet 区间 `(, 15.1.4)`，GitHub `< 15.1.4`，命中上游基点。同 DLL `constructor-depth` 覆盖显式和默认构造深度及常规异常恢复。[公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-6vhm-j9h7-f9gh) |
| CVE-2026-128081 | **已有修复。** 区间同上一项，命中上游基点。同 DLL `runtime-dispatch` 与 `application-exception` 覆盖分派和受控异常恢复。栈防护以同 DLL 的 IL 和契约为依据，实际 CLR 低栈触发未观测。[公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-gpwp-5797-mjff) |
| 经典 ABP #7219 | **已有修复。** `d08617b51bb7c7e5d0bea942e7e10b2677240c35` 是生产树及沿用签后 EF Core 包编译来源的祖先。更换 Provider、EF Core 或查询编译路径时重验租户隔离作用域。[#7219](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7219) · [历史回归](r1-efcore-query-filter.md#回归结果) |
| AutoMapper #4651、#4676、#4675 | **已有修复。** 引擎与集合继续沿用签后实物，既有冷态、暖态及普通订单证据仍适用。引擎或集合版本变更时重验原注册顺序和集合映射上下文。[映射实包验收](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎) |
| AutoMapper #4604 | **待核实。** 固定 14 版仍沿用原源表达式处理，PR 和评论未提供满足条件的新增证据。收到可空扩展方法与 `MapAtRuntime` 在签后固定包上的实际案例或定向回归时复查。[#4604](https://github.com/LuckyPennySoftware/AutoMapper/pull/4604) |
| AutoMapper #4607／#4567 | **暂缓。** 既有评论无新增消费证据，维持开放泛型注册顺序。收到固定 14 版差异后对照旧顺序及继承配置。[#4607](https://github.com/LuckyPennySoftware/AutoMapper/pull/4607) · [#4567](https://github.com/LuckyPennySoftware/AutoMapper/issues/4567) |
| AutoMapper #4605 | **暂缓。** 无满足条件的新增证据，维持原命名切分。收到连续大写命名的实际故障后复查，含旧命名配置。[#4605](https://github.com/LuckyPennySoftware/AutoMapper/pull/4605) |
| AutoMapper #4655 | **暂缓。** 无满足条件的新增证据，沿用旧条件委托接收映射后值的行为。收到实际场景后对照源值与映射后值的兼容效果。[#4655](https://github.com/LuckyPennySoftware/AutoMapper/pull/4655) |
| AutoMapper #4576、#4582、#4606、#4645、#4681 与 Collection #192、#196 | **本组合不适用。** 前四项针对较新许可线，其余涉及后续 TFM 或引擎大版本。采用对应组合时再查。[前次处置及条件](r5-first-maintenance-review.md#较新映射维护线的其他修复) |

**#7221 已有修复。** 官方合入 `b40404cc6e7a9fa836acb691684c7156c0f9e2c3`，生产回补 `4ee958b9747dbff17030aa470a15750d5b513d2c`。当前两份签后源码包的 nuspec、DLL 目标成员摘要、Release 和实载对账。固定模板 Host 覆盖 `AspNetCoreWebhookSender` 与 `WebhookSenderHttpClient` 的默认传输，独立核心单包覆盖 `DefaultWebhookSender`，两种路径的允许端均有一次签名正确的送达，拒绝端均未收件。固定 Migrator 的业务回执覆盖迁移，实载核心 DLL。隔离租户签后回执记录正常首送、503 后约 60 秒重试成功且两次签名有效、停用后原订阅无新尝试、任务或收件，活跃对照收件 1。两份恢复介质均有实际恢复回执。受保护回退到签后 `v10.5.3` 在承接事件前核对视图保护及独立出站控制，回读候选的四次通知尝试，并通过允许端、拒绝端、签名和待处理任务对账。[官方修复](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7221) · [生产回补](https://github.com/dusdong/aspnetboilerplate/commit/4ee958b9747dbff17030aa470a15750d5b513d2c) · [订阅和回退回执](r5-public-release.md#隔离租户订阅验收)

**#7223 已有修复。** 官方合入 `a03ffc894799715ac87ef42140ec9014084c7dee`，生产回补 `24eabea21ad51a7393a02d15ad3fa2218a727545` 仍在本版，保护控制器和配置对象与上版一致。两代 Host 的业务 PID 与新版签后 `Abp.AspNetCore.dll` 对账。默认各两次 404、无选取和渲染，显式启用时目录内各 200、选取和渲染各一次，目录外各 404、无选取和渲染。两代 Host 实载 Razor RuntimeCompilation。两代 Migrator 的三个 Web 包均被包图、输出和进程排除，其 ASP.NET Core 共享框架按实际加载记录。[官方修复](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7223) · [生产回补](https://github.com/dusdong/aspnetboilerplate/commit/24eabea21ad51a7393a02d15ad3fa2218a727545) · [固定模板正常视图验收](r5-public-release.md#webhook-1054-公开发行与运行验收)

**#4688 已确认执行计划差异，所验业务观测一致。** 独立空缓存用 nuget.org 还原唯一直接包 `Du.AutoMapper [14.0.1]` 并完成仓库验签。归档 SHA-256 为 `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4`，Release 和 PID 4123 实载的唯一 `AutoMapper.dll` 均与上文同一摘要。原图 SHA-256 为 `ccfd705c51e44a33dfad37e1ed9169a0ca9b16354b62ef465abfe62d837a9e40`。环境为 macOS ARM64、`osx-arm64`、SDK `10.0.404`、`net10.0` Release、实载 .NET `10.0.15`。每格独立配置和输入，默认组保留默认设置。以成员元数据、实际规划成员顺序、`Inline`、`PreserveReferences` 及原始执行计划核对覆盖。[上游 #4688](https://github.com/LuckyPennySoftware/AutoMapper/pull/4688) · [签后引擎固定树](https://github.com/dusdong/AutoMapper/tree/54f6277af80783e5d07e896f75df0dcc0c4b4502)

| 声明及实际规划顺序 | `MaxExecutionPlanDepth` | 实测 `Details`／`Phase` 计划 | 字段、共享目标、回指、就地更新及深度 |
| --- | ---: | --- | --- |
| `Primary → Secondary → Details` | 默认 1 | 内联／运行时映射 | 符合预期 |
| `Details → Primary → Secondary` | 默认 1 | 运行时映射／运行时映射 | 符合预期 |
| `Primary → Secondary → Details` | 显式 2 | 内联／内联 | 符合预期 |
| `Details → Primary → Secondary` | 显式 2 | 内联／运行时映射 | 符合预期 |

有限样本以项目、共享联系人及项目回指验证字段、共用目标与根对象身份，新建和就地更新均通过。四节工作项链显式 `MaxDepth(2)`，两种操作均保留前两节并在第三节截断，就地更新保留前两节对象身份。固定树深度、计划生成和引用用例用于对照覆盖，同 DLL 的旧专项继续提供其原用例证据。当前决定限于所验对象和设置。若收到样本外字段、共享引用或原地更新的可观察差异，须以消费者的实际模型、注册与声明顺序、配置、解析图和实载 DLL 建立有限对照，确认适用差异及兼容验收后独立评估回补。[同 DLL 历史回执](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎)

### 运行环境适用性与现场行动

| 组件与事项 | 处置 |
| --- | --- |
| .NET 9 内含服务修复 | **需处理。** 固定 macOS 两入口的 `9.0.10` 各有 20 条 Runtime、16 条 ASP.NET Core 仓库公告版本范围命中，具体功能暴露按入口确定。共享框架末版均为 `9.0.23`，SDK 末版为 `9.0.321`，支持已于 2026-11-10 结束。将存量迁入受支持的 .NET 10 LTS，隔离库重验接续与恢复。历史 Linux `9.0.23` 按所用发行件核对带外项。[.NET 支持周期](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) |
| .NET 10 当期服务 | **维持服务版。** 2026-12-03 查得 .NET 与 ASP.NET Core 共享框架当期为 `10.0.15`，SDK 为 `10.0.404`，.NET 10 LTS 支持至 2028-11-14。所查官方仓库区间未命中两个固定 macOS `10.0.15` 入口。历史 Linux `10.0.12` 对应 Runtime 和 ASP.NET Core 公告版本区间中仍有命中，升级目标镜像时核对实际资产和用途，定向复验业务。[正式发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) |
| OS／RID 和发行件 | **固定 macOS 四入口不适用。** Windows 带外 CVE-2026-70197、Linux tarball／源构建 CVE-2026-114148 按各自平台与发行形式判断。Linux 的独立历史回执保留其镜像和版本，现场镜像更换时按发行件范围复查。[Windows 公告](https://github.com/dotnet/announcements/issues/493) · [Linux 公告](https://github.com/dotnet/announcements/issues/495) |
| SDK、工具、生成码及应用包 | **已达到所查 SDK 修复或固定组合不适用。** SDK `10.0.404` 达到 VSTest CVE-2026-105544 与 dotnet-watch CVE-2026-114155 修复。四图无独立 TestPlatform CLI、Aspire watch、Cbor 包或 CVE-2026-118741 涉及的 Identity 生成工具。固定模板使用自己的重置密码实现，派生应用须核对自己已生成的代码与实际工具。EF Core、SQL Server Provider 和 SqlClient 按独立图与实载资产判断。[VSTest](https://github.com/dotnet/announcements/issues/517) · [dotnet-watch](https://github.com/dotnet/announcements/issues/502) · [Cbor](https://github.com/dotnet/runtime/security/advisories/GHSA-vmv3-wvjp-wqpj) · [Identity](https://github.com/dotnet/announcements/issues/525) |
| CVE-2024-21319 | **固定入口不适用。** ASP.NET Core 仓库单一阈值会命中 `net9.0` Migrator 的两个 `6.35.0` 令牌库，两个包公告来源的 6.x 有效范围止于 `6.34.0` 之前。官方正文指向相关 Web 生成项目的联合身份验证。固定控制台迁移的这两个输出来自 SqlClient 依赖，PID 64212 未加载，图中无 ASP.NET JwtBearer／OpenIdConnect 集成包。派生应用按其身份入口和实际组件复查。[Microsoft 原公告](https://github.com/dotnet/aspnetcore/security/advisories/GHSA-59j7-ghrg-fj52) |

**CVE-2026-56158 部署适用性待核实。** 2026-07-14 的现代 .NET 发行记录和两代 `9.0.18`、`10.0.10` 说明均列此 ID，Windows .NET Framework 的文档更正只覆盖该产品。MSRC 和 CVE Program 的网页未提供可读产品矩阵，单项 API 与官方 CVE 文件 Contents API 为 404，MSRC 受影响产品查询为空，7 月和 11 月 CVRF 无此 ID，12 月 CVRF 为 404。NVD 与 GitHub 精确查询均为空，官方 CVE 原始文件域读取超时。现有证据可排列四入口实载与服务发行时间，具体组件、受影响及修复版本、OS／RID 仍缺，固定 macOS、隔离 Linux 及生产部署均保留该单项待核实。若官方范围指向共享框架或工具，按各入口实际加载或工具版本、用途、RID 和发行件复核。若指向独立包，按四图重配实际身份和上游基点，并重新评估维护包责任。[.NET 9.0.18](https://github.com/dotnet/core/blob/main/release-notes/9.0/9.0.18/9.0.18.md) · [.NET 10.0.10](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md) · [Framework 文档修订](https://github.com/dotnet/docs/pull/55445) · [MSRC 单项](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158)

| 责任 | 行动与重查触发 |
| --- | --- |
| 维护包 | 沿用已验签的 `v10.5.4` 精确包组。新公告或官方范围修订、上游提交／发行／标签变化、签后字节或四图变化、实际正常业务差异均触发定向复查。确认有适用的维护包缺陷后，由负责子仓单独立项，明确影响、兼容与回退条件、定向回归和签后验收。[四入口规划](../../openspec/changes/archive/2026-12-03-review-r5-webhook-public-baseline/design.md#工作包-1--固定两版签后实物及四入口) |
| 模板 | 以 `2e953687` 和固定公开引用为复查输入，新装走 `net10.0`。更改包、模板或传输配置时重算图，复验正常通知、受控启用视图、租户登录与授权查询、迁移及恢复。Windows、Linux 扩展原生应用组合及其他数据库 Provider 在明确消费需求或纳入支持时实跑。[固定安装](r5-public-install.md#webhook-出站保护安装) |
| 运行环境 | 迁出 .NET 9，部署受支持的 .NET 10 服务版，核对 Host 与 Migrator 实际加载的两套共享框架及数据库资产。代理与出口负责人确认最终连接控制和允许目的地，映像、RID、授权或网络策略变化时重查。[运行时迁移](r5-runtime-migration-review.md) |
| 消费者与部署方 | 核对 Webhook 实际启用、创建或修改订阅的权限、租户归属、定制发送器和主处理程序。核对有效 Razor 编译、MVC 注册、允许目录及反向代理路由暴露，按实际旧视图配置验收正常业务。接续前验证隔离库恢复点、同库迁移及同租户授权查询，受保护回退在接收事件前实证视图保护和独立出站约束。生产部署、订阅迁移、回退及新发行分别以对应授权和实测签后或现场回执交付。[存量接续和受保护回退](r5-public-install.md#存量接续和受保护回退) · [定制传输与现场责任](r5-webhook-stable-handoff.md#定制客户端代理与内网订阅) |

AUTH-02 维持 2/4。可信自然采集的任一侧完整脱敏原件及独立 SHA-256 到齐后，按 2.2 先核验该侧并登记可判定的组，四组均可判定后进入 3.1。冻结 ERROR-01 维持 4/5，原组合的页脚失败继续按冻结输入复核，模板修复沿其独立交付记录。[AUTH-02 单侧复核](r5-angular19-auth-refresh.md#先核验一份单侧原件) · [AUTH-02 任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [冻结 ERROR-01 任务](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

### 本机取证入口

本轮于 2026-12-03 UTC 只读查询 GitHub REST、NuGet 官方全球 CDN、Microsoft 服务及 CVE 官方入口，范围为上述公开发行、三仓六分支、两源包公告、运行时范围与主仓反馈。发布者历史回执和签后实物另在本机按摘要核对。以下路径以主仓根为基准。

- `.git/review-r5-webhook-public-baseline/package-1/` 的 `releases.json`、`package-identity.json`、`graph-sources.json`、`new-report-sources.json`、`dependency-closures.json`、`dependency-differences.json`、`release-output-differences.json`、`runtime-evidence.json` 关联双版包、八份原图、Release 和进程原件。新版原图与业务回执位于 `.local-release/prepare-r5-webhook-outbound-release/public-7/`。旧版原图、图摘要及实际加载也可从 `.git/review-r5-app-view-public-baseline/package-3/` 追溯。
- `.git/review-r5-webhook-public-baseline/package-2/` 的 `raw/`、`summary.json`、`nuget-effective.json`、`github-input.json`、`service-evidence.json` 与 `next-checkpoints.json` 记录精确命令、响应、分页终点、区间、水位和单项缺口。
- `.git/review-r5-webhook-public-baseline/package-3/` 的 `entry-matches.json`、`match-comparison.json`、`followup-dispositions.json`、`application-dispositions.json` 与 `service-dispositions.json` 记录逐入口匹配、运行范围、签后 DLL、正常验收和待办处置。
- `.git/review-r5-webhook-public-baseline/package-4/` 的 `expected.md`、`runs/verified/evidence/identity.json`、`matrix.out`、同目录四份原始执行计划及 `process-state.json` 记录签后引擎对照的预期、实载、逐格结果与退出状态。

## 2026-12-03 SimpleTaskSystem 消费与维护复核

**已核对的 SimpleTaskSystem `net10.0` 两入口和固定模板四入口继续使用公开签后 `v10.5.4` 包组合，本批无需新增 Du 维护包补丁。** 两源实际公开包身份均无有效命中；原名 AutoMapper 的三个命中有同一签后 DLL 的回补证据；经典 ABP 官方新发行包含已回补的三项。CVE-2026-56158 的现场适用性待官方范围，当前来源尚无指向实际维护包的证据。已交付的 Samples `d501429f0552440ffd12f50c6fb3a4db77097119` 指南补足 SDK 和 Host 端点两步，独立复跑的业务结论见验收页。[已交付修订指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/d501429f0552440ffd12f50c6fb3a4db77097119/SimpleTaskSystem/README.md#r5-公开包入口) · [样例公开指南独立复跑](../validation/samples.md#simpletasksystem-公开指南独立复跑) · [维护计划](du-abp-maintenance-plan.md#simpletasksystem-公开指南复跑与维护审查)

### 样例与固定模板逐入口对照

以主仓 `dc6e32c6464a482dc12db155a5487b60ef14c647` 对应的 Samples `2e7a9f6cf84373cf25002a84e83f9528448f08c7` 为样例，模板固定到 `2e9536872673a7ff1986a19e798c51684d16afe5`，公开发行解引用为 `777277030de32d2de02d9d71642cc1b8c957fc31`。以 Git blob 核对交付源码的 225 个 `src` 文件与两份样例精确复修输入。使用交付原冷还原、原签后包与原进程回执和模板四份原图，补图及缺图各 0。样例和模板各入口均以 SDK `10.0.404`、各自独立空缓存及公开 nuget.org 还原、Release 构建，原回执均退出 0。对同名同版包核对归档 SHA-256、NuGet 内容 SHA-512 和所选成员；原签名由既存验签原件与归档摘要复核。[固定样例源码](https://github.com/dusdong/aspnetboilerplate-samples/tree/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem) · [公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [固定模板四入口原图与实载](#八份原图四入口差异和历史实载)

| 入口 | 样例／模板最终包图 | 所选与实载 | 适用性 |
| --- | --- | --- | --- |
| `net10.0` Web.Host | 双侧均 2 直接＋92 传递，共有 89 同版、5 异版，样例与模板独有均为 0。 | 双侧选 13、观测实载 12 个 Du 包；样例 3 个进程各观测 50 个 Release DLL，模板各历史进程 49–54 个。两边都实际加载 .NET 与 ASP.NET Core `10.0.15`。 | 五个异版本须用样例实际区间独立判断。已记录的进程并集中 `Azure.Core`、`Microsoft.CodeAnalysis.CSharp`、`Microsoft.Identity.Client`、`System.Linq.Dynamic.Core` 仅模板见实载，样例仍有图与输出。 |
| `net10.0` Migrator | 双侧均 1 直接＋65 传递，66 共有同版，异版及双侧独有均为 0。 | 双侧选 10、观测实载 7 个 Du 包；样例两个及模板代表进程各观测 25 个 Release DLL，两边观测实载包集合相同。两套共享框架实际均为 `10.0.15`。 | 同版依赖和迁移场景可沿用。顶层图直接列 .NET，共享 ASP.NET Core 另由运行配置和实载对账。图无 JwtBearer、`Du.Abp.AspNetCore`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.Web.Common`。 |
| 模板历史 `net9.0` Web.Host／Migrator | 继续各用自己的原图及所选 13／10 个 Du 包。 | 原进程实载两套 `9.0.10`。 | 保留模板各自的运行、依赖和服务结论。现有 .NET 9 应用继续按迁往 .NET 10 LTS 的历史行动处理。 |

| 事项 | 样例 Web.Host | 样例 Migrator | 处置与触发条件 |
| --- | --- | --- | --- |
| Swagger／OpenAPI | `Web.Core → Swashbuckle.AspNetCore → Swagger / SwaggerGen / SwaggerUI` 均为 `6.5.0`，Swagger 再引入 `Microsoft.OpenApi 1.2.3`。总包是聚合包，其余四项实载。样例源码注册文档和 UI。 | 五件均未进入最终图。 | 模板 Host 对应 `8.1.2 / 1.6.23`。精确版本在两源均无命中。消费者升级包、部署方变更反代或访问策略时，按依赖边及文档和 UI 的实际暴露复查。[样例 Startup](https://github.com/dusdong/aspnetboilerplate-samples/blob/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem/aspnet-core/src/SimpleTaskSystem.Web.Host/Startup/Startup.cs) |
| EF Core、SqlClient、Castle、日志 | EF Core 和 SQL Server Provider `10.0.15`、Unix SqlClient `6.1.7`；直接 `Du.Abp.Castle.Log4Net 10.5.4` 引入实载的 `log4net 3.3.2` 与 Castle Core `5.2.1`、Windsor `6.0.0`。 | 同版同资产实载，正常迁移回执成立。 | 两个同 TFM 模板入口的资产与包区间判断适用。数据库 Provider、认证方式、平台、RID 或日志适配器变更时由消费者与运行环境负责人复查，Windows SNI 闭包资产按对应现场检查。[SqlClient 官方发行](https://github.com/dotnet/SqlClient/releases) |
| JWT／IdentityModel、SignalR | `Web.Core → JwtBearer 10.0.15 → JWT/IdentityModel 8.19.2` 实载，另有 SqlClient 和 Azure 入边。经 Web.Core 引入并实载 SignalR 和 Razor RuntimeCompilation，源码配置了 JWT 与 `/signalr`。 | SqlClient 引入的 JWT/IdentityModel `7.7.1`、Abstractions `8.14.0` 有输出，受测迁移未实载。 | 两入口的同 TFM 对照没有 CVE-2024-21319 区间命中。调整身份配置、Hub 授权、代理或外部路由时按真实认证与实时路径复验。任务业务、SignalR 重连与生产身份各有对应实测范围。[Microsoft 原公告](https://github.com/dotnet/aspnetcore/security/advisories/GHSA-59j7-ghrg-fj52) |
| 映射 | `Web.Core → Application → Core → Du.Abp.AutoMapper 10.5.4 → Du.AutoMapper 14.0.1`；`AutoMapper.dll` 实载，集合包有输出。 | 经 `Core` 选择同一 DLL，适配器、引擎及 `Du.AutoMapper.Collection 11.0.1` 有输出，受测迁移均未实载。 | 两个同 TFM 模板入口和样例所选 `lib/net8.0/AutoMapper.dll` 均为同一签后 SHA-256 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。变更 DLL、映射配置、对象图或启用迁移映射时由维护包与消费者按实际路径复验。 |
| 构建工具与子图 | 直接 `Microsoft.EntityFrameworkCore.Design 10.0.15` 有输出，未见实载。Razor RuntimeCompilation 引入的三个列明 Roslyn 组合只在 Web.Core 子图，最终入口存在其他解析版本。 | 最终图无 Design／Tools，EF 子项目私有 Design／Tools `10.0.15` 保留在该层。 | 同 TFM 入口之外的子图组合双侧一致，Host 各 22、Migrator 各 20。Tools 未进入最终入口。消费者更换设计期工具、子项目依赖时按实际作用域重查。[EF Core 工具](https://learn.microsoft.com/en-us/ef/core/cli/powershell) |

同批快照复配样例 134 个身份／版本／用途行及 1,130 条作用域记录，固定模板原四入口 403 行，合计 537 行、216 个唯一 ID／版本组合、141 个包 ID。实际公开身份无有效命中。两源均命中的原名是签后 `Du.AutoMapper 14.0.1` 的上游 `AutoMapper 14.0.0`。CVE-2026-32933 的原名区间为 `<15.1.1`，同 DLL 的 `reference-graph` 通过。CVE-2026-128082、CVE-2026-128081 的原名区间均为 `<15.1.4`，同 DLL 的 `constructor-depth`、`runtime-dispatch` 和 `application-exception` 通过，实际低栈仍未观测。ABP 原名基点 `10.5.1`、Collection 原名基点 `11.0.0` 及各资产生产提交由 13 件包的身份核验记录关联。沿用 #4651／#4676／#4675 与 #4688 专项，#4688 四格执行计划有差异、所验业务一致。#4604、#4607／#4567、#4605、#4655 继续等待可复验的消费输入，较新许可线和大版本在采用时复查。[32933](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-rvv3-g6hj-g44x) · [128082](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-6vhm-j9h7-f9gh) · [128081](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories/GHSA-gpwp-5797-mjff) · [既有逐项处置](#逐项处置与四入口公告匹配)

**新增九个精确组合。** 两源存量、修订及撤回均已复查，九项无有效区间命中。EF Tools 是唯一新增包 ID；GitHub 六类存量查询均为空页，NuGet 全页无该 ID。

| 作用域 | 精确组合 |
| --- | --- |
| 样例 Host 最终图 | `Swashbuckle.AspNetCore 6.5.0`、`Swashbuckle.AspNetCore.Swagger 6.5.0`、`Swashbuckle.AspNetCore.SwaggerGen 6.5.0`、`Swashbuckle.AspNetCore.SwaggerUI 6.5.0`、`Microsoft.OpenApi 1.2.3` |
| 样例及模板 Host 的 Web.Core 子图 | `Microsoft.CodeAnalysis.Analyzers 3.3.2`、`Microsoft.CodeAnalysis.Common 4.0.0`、`Microsoft.CodeAnalysis.CSharp 4.0.0` |
| 样例及模板两入口的 EF Core 子项目私有工具 | `Microsoft.EntityFrameworkCore.Tools 10.0.15` |

### 官方 ABP v10.5.2 与三项已有回补

官方 `v10.5.2` 是指向本轮 `master` 终点的轻量标签，Release ID `467554644`，发布于 `2026-12-03T10:08:47Z`，资产清单为空。官方对照 33 个文件的产品代码差异归于下表三项，另有文档、测试和版本变更；`dev` 本轮多出的一个提交更新 `common.props`。原回补及相同签后资产支持沿用现有包；若选用官方新基点，按独立兼容评估处理。[官方发行](https://github.com/aspnetboilerplate/aspnetboilerplate/releases/tag/v10.5.2) · [官方源码对照](https://github.com/aspnetboilerplate/aspnetboilerplate/compare/v10.5.1...v10.5.2)

| 原回补 | 样例入口关联与依据 | 重查条件 |
| --- | --- | --- |
| #7219 EF 编译查询作用域 | 两入口经 `Core → Du.Abp.ZeroCore.EntityFrameworkCore 10.5.4 → Du.Abp.EntityFrameworkCore 10.5.1` 实载同签后 DLL，回补 `d08617b5` 是该 DLL 编译提交 `bed57726` 的祖先。 | EF Core、Provider、租户隔离或编译查询路径变更时走嵌套作用域专项。[上游 #7219](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7219) · [生产回补](https://github.com/dusdong/aspnetboilerplate/commit/d08617b51bb7c7e5d0bea942e7e10b2677240c35) |
| #7221 Webhook 出站及具名客户端 | Host 实载回补 `4ee958b9` 的核心与 ASP.NET Core 签后 DLL，Migrator 仅有核心实载。正常送达和回退证据来自固定模板及核心消费者专项。 | 样例或现场启用 Webhook、定制客户端和处理器、变更代理、订阅权限或出口策略时，以实际应用复验正常送达及有效出口限制。[上游 #7221](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7221) · [生产回补](https://github.com/dusdong/aspnetboilerplate/commit/4ee958b9747dbff17030aa470a15750d5b513d2c) |
| #7223 旧应用视图 | Host 经 Web.Core 实载同签后 ASP.NET Core DLL 和 Razor RuntimeCompilation；回补 `24eabea2` 在生产祖先链中。Migrator 没有 Web 包图、输出或实载。默认禁用及显式启用的正常视图证据来自固定模板。 | 消费者启用旧视图或改变 MVC、Razor、允许目录及反代路由后，以实际生效配置复验。[上游 #7223](https://github.com/aspnetboilerplate/aspnetboilerplate/pull/7223) · [生产回补](https://github.com/dusdong/aspnetboilerplate/commit/24eabea21ad51a7393a02d15ad3fa2218a727545) |

### 本批各来源的下轮检查点

2026-12-03 使用 GitHub REST／Git 引用、NuGet 官方全球 CDN、Microsoft 正式服务和安全来源、CVE Program 做只读采集，由样例与模板共同使用。上游窗口为 `11:29:44–11:32:37 UTC`，下轮分别从以下完整终点开始。

| 官方仓与分支 | 上轮完整 SHA | 本轮完整 SHA／下轮起点 | 差异提交数 |
| --- | --- | --- | ---: |
| 经典 ABP `master` | `6c4580c5e7ea41154696c071a53fd200059a768b` | `30ab93abccf6b69475bd834e41c8291637f040c9` | 11 |
| 经典 ABP `dev` | `b40404cc6e7a9fa836acb691684c7156c0f9e2c3` | `745e79287802f9f6ad30ec5b462ce2b935fd03f1` | 1 |
| AutoMapper `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | 0 |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` | `c121622bb1644728ea50e8f35ff1488145db187a` | 0 |
| AutoMapper `main` | `6fb123e235695267d63355a5871773c206db200b` | `6fb123e235695267d63355a5871773c206db200b` | 0 |
| Collection `master` | `5301edbc689a9696bdd7c396452669434e75989a` | `5301edbc689a9696bdd7c396452669434e75989a` | 0 |

三仓按表顺序的 Release 页为 `100+100+52 / 58 / 15`、标签页为 `100+100+56 / 72 / 29`、仓库公告为 `0 / 3 / 0`，均到末页。独立 Git transport 对经典 ABP 成功，AutoMapper 与 Collection 超时后通过 REST 标签引用 `256 / 72 / 29`、相关对象与解引用提交对账完成。下轮基于本批分页和引用对比，含仅标签对象发生变化的情形。[经典 ABP](https://github.com/aspnetboilerplate/aspnetboilerplate/releases) · [AutoMapper](https://github.com/LuckyPennySoftware/AutoMapper/releases) · [Collection](https://github.com/AutoMapper/AutoMapper.Collection/releases)

| 来源 | 本轮范围与结果 | 下轮独立起点 |
| --- | --- | --- |
| NuGet VulnerabilityInfo | `11:29:40–11:31:53 UTC`。地区索引回退到 2023 年；官方全球索引所指的两个页面在 api.nuget.org 返回 404，同路径官方全球 CDN 均为 200。base 与空 update 合并得到 666 个 ID／8,021 条，新增、修订、消失均为 0。[全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [合并规则](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) | 索引 SHA-256 `77322a41f0449021911ed215e024ebe7c7a8793d6710943993912781f9e247c3`；base `2026-11-30T23:39:07.7194407Z`／`58a2402857b69c9032e26fb75dcac4ee6d7cbeb06c6fca5c9d4e5bfd6115dce6`；update `2026-12-03T05:39:24.9911488Z`／`44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a`。 |
| GitHub NuGet | 从 `2026-12-03T06:18:08Z` 重叠，`11:29:48–11:34:22 UTC`。141 ID 分 13 批，已审查、未审查、恶意三类分别查在效及仅撤回，78 次存量和两轮 12 次 modified 均一页至末。回读 35 条，在效 33 条／68 区间；无新增、修订、脱离相关身份或新撤回，两条既有撤回 `GHSA-8g9c-28fc-mcx2`、`GHSA-8rfx-6mr3-5jh3` 保留。[公告接口](https://docs.github.com/en/rest/security-advisories/global-advisories) | `2026-12-03T11:29:48Z`。 |
| Microsoft 服务 | 从 `2026-12-03T06:18:01Z` 重叠，`11:29:40–11:30:48 UTC`。公告议题与评论各到末页 0；Runtime／ASP.NET Core／SDK／EF Core 仓库公告分别 `96 / 56 / 14 / 0`，精确复查既有 110 条，无相关范围变化，发行历史与 CVE 索引同摘要。[服务公告](https://github.com/dotnet/announcements/issues) · [正式服务索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) | `2026-12-03T11:29:40Z`。 |
| 主仓 Issues | 从 `2026-12-03T06:19:13Z` 重叠，`11:30:47–11:30:48 UTC`。已启用的公开 Issues 到末页为 0，Discussions 未启用。[主仓 Issues](https://github.com/dusdong/du.aspnetboilerplate/issues) | `2026-12-03T11:30:47Z`。 |
| 主仓 Issue 评论 | 从 `2026-12-03T06:19:13Z` 重叠，`11:30:47–11:30:48 UTC`。独立接口到末页为 0。[评论接口](https://docs.github.com/en/rest/issues/comments#list-issue-comments-for-a-repository) | `2026-12-03T11:30:47Z`。 |
| CVE-2026-56158 | `11:29:40–11:35:20 UTC`，本次单项补证仍缺产品范围。 | 最后完整服务参考 `2026-11-30T23:05:28Z`。 |

### 运行环境与部署待核实项

固定样例及模板 `net10.0` 实际加载两套共享框架 `10.0.15`。按 `osx-arm64`、SDK `10.0.404` 和各自独立应用资产，Host／Migrator 分别核对 265／267 条 Microsoft 官方仓库范围，零命中。Windows 带外、Linux tarball／源构建事项按对应平台与发行形态判定。SDK 已达到所查 VSTest 与 dotnet-watch 服务修复，固定组合的包图未引入对应独立 TestPlatform CLI、Aspire watch 或 Identity 生成器。模板历史两个 `net9.0` 入口实载 `9.0.10`，共享框架末版 `9.0.23` 已于 2026-11-10 结束支持，部署侧继续迁往受支持的 .NET 10 服务版。环境负责人核对实际镜像、运行时、工具和 RID，消费者按启用的功能与路由验收。[.NET 支持政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [Windows 带外](https://github.com/dotnet/announcements/issues/493) · [Linux 范围](https://github.com/dotnet/announcements/issues/495) · [VSTest](https://github.com/dotnet/announcements/issues/517) · [dotnet-watch](https://github.com/dotnet/announcements/issues/502) · [Identity 生成](https://github.com/dotnet/announcements/issues/525)

**CVE-2026-56158。** 官方现代 .NET `8.0.29`、`9.0.18`、`10.0.10` 发行记录均列此 ID；Windows .NET Framework 更正文档只说明该产品的文档状态。MSRC 与 CVE Program 单项 API 和官方 CVE 文件接口为 404，原始文件域超时。受影响产品查询为 0，同接口阳性对照为 6；CVE Program 对照返回 200。7、11、12 月 CVRF 当前均可读，12 月由前次 404 转为 200，三批均无此 ID；NVD 和 GitHub NuGet 精确查询亦无匹配。现代 .NET 受影响组件、受影响与修复区间、OS／RID 仍缺，固定样例、模板、历史 macOS／Linux 与实际部署的单项判断继续待核实。运行环境与部署方从独立参考复查 MSRC 产品表、微软正式公告、CVE Program CNA；取得范围后按实载共享框架、SDK 工具、发行形态或独立包分别对账。若范围指向独立包或维护源码，按各入口包图与原名基点重开补丁决定。[.NET 8.0.29](https://github.com/dotnet/core/blob/main/release-notes/8.0/8.0.29/8.0.29.md) · [.NET 9.0.18](https://github.com/dotnet/core/blob/main/release-notes/9.0/9.0.18/9.0.18.md) · [.NET 10.0.10](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md) · [Framework 文档修订](https://github.com/dotnet/docs/pull/55445) · [MSRC](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CVE Program](https://www.cve.org/CVERecord?id=CVE-2026-56158)

### 复核原件与重建入口

普通克隆从上述固定源码、公开源和签后清单按各自指南冷还原，生成自己的图与实载记录。样例原图 Host／Migrator 的 SHA-256 分别为 `e91201c9f4a78e204bad8aab54a702b6b710cc6308402be9f6fd2966fdac237e`、`fa7310627f85e799925dabc54abb4ee438df72cf41266b071617c9ecbeb437b9`。模板四图摘要、历史进程范围及公开包身份在本页原审查与签后清单。生成的新图带本次输入与摘要独立登记。[样例公开命令](https://github.com/dusdong/aspnetboilerplate-samples/blob/d501429f0552440ffd12f50c6fb3a4db77097119/SimpleTaskSystem/README.md#r5-公开包入口) · [固定模板安装](r5-public-install.md#webhook-出站保护安装) · [签后清单](r5-webhook-public-evidence/README.md) · [模板原图](#八份原图四入口差异和历史实载)

验收机脱敏材料位于主仓 `.git/verify-r5-simpletasksystem-consumer-and-maintenance-review/`。其中 `b/dependency-review.json`（SHA-256 `e226618217bdefd15694f854456e369df3220f5bff2ec120e529eaff8523dbef`）与 `b/inputs-sha256.json` 关联六图、选择、归档、上游身份及原实载。`b/stage-2/applicability.json`（`a6ef126faffe44890e170d68dddda7059e92dcf3908d426308afa4afb379b6cc`）逐行登记公告区间、依赖路径、作用域、实载及官方原件。B 的正式包清单 `b/advisory-input.json`（`49d2ae0df438de023c3527400bf6f45024200e5bc403327aa22cbb580afc73c1`）与 C 固定副本一致。

B、C 共用封存于 `2026-12-03T11:37:02Z` 的 `c/snapshot.json`，SHA-256 `eea1d2aaeeec5279d65156ad98c9f6b615d707965f13d7f8c215c20f93d106c4`。`c/official-sources.json`（`0b111d27f003e082c2e69da0214a0c97ff464a3bbe6a0d67cf1b3339bc18e980`）索引 398 个查询、356 个 HTTP 分页回执，含 URL、UTC、原响应和响应头摘要。`c/next-checkpoints.json`（`614fab162dbb02788fce2d93d47034b4b7655e667cb00f4bde06d465dc004598`）保留各来源水位、包索引及完整分支和分页。在验收机核验封存原件时，从主仓执行 `python3 -B .git/verify-r5-simpletasksystem-consumer-and-maintenance-review/c/verify-snapshot.py`，再进入本轮 `b/stage-2/` 目录执行 `shasum -a 256 -c SHA256SUMS`。如需重新计算适用性，`check-snapshot.py` 会在脚本所在目录重写 `applicability.json` 和 `inputs-sha256.json`，应在保留相同相对目录结构的证据副本中执行。

三类公告的脱敏派生原件为 `c/nuget-effective.json`（SHA-256 `372f6d2d004c2643cc6b7bff3943364d7a61e47685f9b550fcf3b72b75e67c16`）、`c/github-intervals-all-states.json`（`e66e695e91cf9297acbc23dd7ab9869847a7d0f320747584acda996d2049ad9a`）和 `c/service-evidence.json`（`1a3fbec965e0beb23250673d10708476a8abeaed4a5541379f76a5d8a115adc6`）。

## 2026-12-05 公开维护窗口决定

**固定模板四入口和 SimpleTaskSystem 两入口的维护包均无需补丁。** 本轮沿用签后 `v10.5.4` 的发行标签对象 `d8334a3b5edc218e45e0f7918c02ba7b0e680709`、解引用提交 `777277030de32d2de02d9d71642cc1b8c957fc31` 和两份源码包、六份依赖派生包、五份沿用包。受审输入为固定模板 `2e9536872673a7ff1986a19e798c51684d16afe5` 与 SimpleTaskSystem `2e7a9f6cf84373cf25002a84e83f9528448f08c7`。两侧六份还原图及二十份进程回执均按原摘要复核。实载范围限于原构建选项和 macOS ARM64 历史进程。当前模板和样例输入差异已核对，带审计观察器的 Host 组合须按实际编译和加载补证。[发行树与签后实物](#双版发行和签后实物) · [签后清单](r5-webhook-public-evidence/README.md) · [消费图、版本与实载范围](r5-maintenance-window-2026-12-05.md#包公告与运行环境)

| 固定入口 | 维护包决定 | 与该入口相关的依据和部署动作 |
| --- | --- | --- |
| 模板 `net9.0` Web.Host | 无需补丁 | 116 个正式解析包名、13 个上游原名。Host 实载 Web 回补及映射引擎。两套历史共享框架 `9.0.10` 有服务范围命中，部署方复验 Host 后迁往 .NET 10 LTS。 |
| 模板 `net9.0` Migrator | 无需补丁 | 81 个正式解析包名、10 个上游原名。EF 编译查询和核心回补同签后实物，映射 DLL 有输出。两套历史 `9.0.10` 有服务范围命中，部署方复验迁移与同库读回后切换至 .NET 10 LTS。 |
| 模板 `net10.0` Web.Host | 无需补丁 | 94 个正式解析包名、13 个上游原名。实载 Web 回补及映射引擎。按两套历史 `10.0.15` 查 265 个 Microsoft 范围，命中为零。 |
| 模板 `net10.0` Migrator | 无需补丁 | 66 个正式解析包名、10 个上游原名。核心和 EF 回补同签后实物，映射 DLL 有输出。按两套历史 `10.0.15` 查 267 个 Microsoft 范围，命中为零。 |
| SimpleTaskSystem `net10.0` Web.Host | 无需补丁 | 94 个正式解析包名、13 个上游原名。实载 Web 回补及映射引擎，样例 Swagger 等五件异版本按实际图核对。按两套历史 `10.0.15` 查 265 个 Microsoft 范围，命中为零。 |
| SimpleTaskSystem `net10.0` Migrator | 无需补丁 | 66 个正式解析包名、10 个上游原名。核心和 EF 回补同签后实物，映射 DLL 有输出。按两套历史 `10.0.15` 查 267 个 Microsoft 范围，命中为零。 |

三仓六分支无新增提交，325 件 Release 无实质变化，357 个标签的对象及解引用提交均未变化，三条仓库公告继续沿既有处置。经典 ABP #7219、#7221、#7223 与映射三条旧公告均有本版回补证据。#4688 沿用执行计划有差异、所验正常业务观测一致的四格结果。窗口审查时 #4604 待固定签后包证据，随后独立验收已确认所测成员配置的偏差。#4607／#4567、#4605、#4655 分别在出现开放泛型注册或继承、连续大写命名、条件委托接收值的实际兼容差异时复查。[上游原件、回补与未决条件](r5-maintenance-window-2026-12-05.md#上游源码与发行) · [#4604 后续实包复核](#automapper-4604-签后实包复核)

从 NuGet 两轮完整索引所列各页重算，666 个 ID／8,021 条变为 667 个 ID／8,022 条。唯一新增为 `ajaxpro.2`（`(, 6.10.6.2]`，严重度原值 `3`），修订和消失均为零，执行时快照与触发快照相同。复查 GitHub 对应公告，`AjaxPro.2` 和 `AjaxNetProfessional` 在六个最终入口及各自子图的正式解析名、上游原名均无匹配。六个最终入口的有效匹配仍只见于 `Du.AutoMapper 14.0.1` 的上游基点 `AutoMapper 14.0.0`，适用三个已回补区间。三个 Host 实载引擎，三个 Migrator 有同一 DLL 输出。模板 `net9.0` 子图的 `System.Text.Json 6.0.0` 存量命中留在 Core／Application 子图，两个最终入口解析 `9.0.5`，如独立消费相应子项目须按实际还原和实载重查。从 12 月 3 日各自的检查点起，主仓所有状态的 Issues 与仓库级 Issue 评论分别查至末页，两个查询在本窗口均返回零条记录。[NuGet 原页与摘要](r5-maintenance-window-2026-12-05.md#触发依据) · [应用与工具差异](r5-maintenance-window-2026-12-05.md#包公告与运行环境) · [反馈查询](r5-maintenance-window-2026-12-05.md#消费者反馈)

### 12 月 5 日的维护与现场行动

| 承接方 | 行动及复查条件 |
| --- | --- |
| 维护包 | 沿用现有签后包组合。新源码差异、公告范围或可验证反馈能落到某个实际包、上游基点或维护源码时，按对应入口重新判定。确认需要修复时由相应组件仓分别落实兼容、回退及签后实包验证。 |
| 模板 | 继续用各自的固定入口和现有配置。采用不同包、宿主选项或生成工具时，比较实际还原图、选中资产和进程。存量 `net9.0` 迁移按 Host 与 Migrator 分别验收，在隔离库核对迁移记录、同租户授权查询和恢复点。[迁移与验收入口](r5-runtime-migration-review.md) |
| 运行环境与部署 | 两个 .NET 9 入口退出支持后的迁移继续由部署负责人落实。.NET 10 按受支持服务基线核对 Host、Migrator 分别加载的两个共享框架。RID、镜像、SDK、数据库 Provider 或部署形态变化时，以现场组件和组合复验。CVE-2026-56158 由部署负责人独立续查产品矩阵。[官方支持政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [单项产品范围](r5-maintenance-window-2026-12-05.md#cve-2026-56158-产品范围) |
| 消费者 | 报告组合变化或异常时提供实际包版本、TFM、入口、依赖路径、运行环境和可复验材料。启用旧视图、Webhook 或定制发送器，变更出口、反代和认证时，核对现场权限、实际有效配置及正常业务。样例启用审计观察器时补足对应构建和进程证据。[固定样例与模板复跑](#复核原件与重建入口) · [Webhook 现场条件](r5-webhook-stable-handoff.md#定制客户端代理与内网订阅) |

**CVE-2026-56158 单项待核实。** 现代 .NET 三个服务发行批次登记该编号，组件、受影响与修复区间、OS／RID 及发行形态仍缺。官方证据现仅能关联服务发行，六份应用图、包公告和维护源码核对均未发现该编号的包级关联，部署适用性缺口当前不改变六入口维护包决定。出现可读的官方产品范围时，部署方先按实际资产逐项匹配。若范围关联应用包、上游原名或维护源码，交包维护者重开对应入口判断。[本轮矩阵、失败端点与阳性对照](r5-maintenance-window-2026-12-05.md#cve-2026-56158-产品范围)

### 12 月 5 日各来源的下轮检查点

| 来源 | 下轮重叠起点或比较基线 | 重查条件与入口 |
| --- | --- | --- |
| 上游三仓六分支 | 各分支保持 12 月 3 日与本轮共同的完整 SHA。 | 按各分支对照末页，核对新增差异、相应发行和回补。[六个完整终点](r5-maintenance-window-2026-12-05.md#上游源码与发行) |
| 上游 Release、标签与仓库公告 | 经典 ABP 各 `2026-12-05T01:06:26Z`。AutoMapper Release／标签 `01:06:27Z`、公告 `01:06:28Z`。Collection Release／标签 `01:06:28Z`、公告 `01:06:29Z`，同日 UTC。 | 重读三仓各自全部分页，分别对照 Release 资产、标签对象、解引用目标、公告修订和撤回。[分仓分页与证据摘要](r5-maintenance-window-2026-12-05.md#上游源码与发行) |
| NuGet VulnerabilityInfo | 全球索引 SHA-256 `c8c8a46976e315ef516a35b7597421f6dd6a7b479f77ab7d47bab947ed255a31`，base `2026-12-03T23:44:28.7672802Z`，update `2026-12-04T23:44:34.922811Z`。 | 取齐新索引所列页并重算。仍缺页或索引回退时沿用本轮完整位置，并登记输入差异与官方 CDN 补证情况。[完整两页](r5-maintenance-window-2026-12-05.md#触发依据) |
| GitHub NuGet | `2026-12-05T01:18:02Z`。 | 分页追新增、修订及撤回，按实际解析身份和上游原名重配。[两源明细](r5-maintenance-window-2026-12-05.md#包公告与运行环境) |
| Microsoft 服务 | `2026-12-05T01:18:02Z`。 | 分别续查服务议题、评论、组件公告及发行记录，按实载组件、工具、平台和发行形态复配。[服务范围](r5-maintenance-window-2026-12-05.md#包公告与运行环境) |
| 主仓 Issues | `2026-12-05T01:31:19Z`。 | `state=all` 按更新时间查到末页，定位实际消费组合及承接方。[独立查询](r5-maintenance-window-2026-12-05.md#消费者反馈) |
| 主仓 Issue 评论 | `2026-12-05T01:31:20Z`。 | 使用整仓评论接口查到末页，纳入旧议题的新评论。[独立查询](r5-maintenance-window-2026-12-05.md#消费者反馈) |
| CVE-2026-56158 | 最后完整服务参考仍为 `2026-11-30T23:05:28Z`。 | 重读 MSRC、Microsoft 服务记录及 CVE Program CNA，待组件、版本、OS／RID 及发行形态完整后判定现场范围。[单项缺口](r5-maintenance-window-2026-12-05.md#cve-2026-56158-产品范围) |

逐来源查询和 4.2 独立复算的本机交接位于 `.git/r5-window-1205-session/`。复核脚本与输出在 `p4/`，原件按批次页分别定位。普通克隆可用固定消费源码、公开源与签后清单重建，并按实际生成的包图和进程独立登记。[重建入口](#复核原件与重建入口) · [归档任务与验收条件](../../openspec/changes/archive/2026-12-05-review-r5-public-maintenance-window/tasks.md)

## AutoMapper #4604 签后实包复核

**已确认独立引擎的兼容偏差。** 2026-12-05 UTC，两次从空缓存用 nuget.org 精确还原 `Du.AutoMapper [14.0.1]`，核对签后归档、十个成员、仓库签名、所选资产、Release DLL 和唯一进程实载 DLL。保留上游返回 `int` 的扩展方法、`MapFrom`、`MapAtRuntime()` 和 `int?` 目的成员。两种输入分别尝试相同的配置，均在 `MapperConfiguration` 密封执行计划时抛出 `System.ArgumentException`，无目标值。`ContextMap` 构造调用时，`Nullable<int>` 表达式与 `MapInternal` 的 `int` 源参数不匹配。固定树直接传源表达式，上游 #4604 先转换到该调用的源参数类型。[回执与两次复跑命令](../../eng/r5-mapper-nullable-runtime/README.md) · [固定源码](https://github.com/dusdong/AutoMapper/blob/54f6277af80783e5d07e896f75df0dcc0c4b4502/src/AutoMapper/Execution/ExpressionBuilder.cs#L168) · [上游变更](https://github.com/LuckyPennySoftware/AutoMapper/commit/d9c1fbb26af062520f06d5072b692e0497db6e06)

| 复查范围 | 触发条件及验收 |
| --- | --- |
| AutoMapper 子仓 | 本专项已满足启动独立回补评估的证据条件。评估 `ContextMap` 运行时转发的源类型转换与上游补丁的许可和可移植性。候选以公开 `14.0.1` 为对照，验证两例得到 `1`、`null`，覆盖普通内联成员、已有对象更新及既有运行时分派、引用与深度行为。单独确认 API 兼容、候选包实际加载、签后复验和回退条件。 |
| 实际消费者 | 优先核查加载同一 DLL 且启用同类成员配置的独立引擎消费者，以及经 `Du.Abp.AutoMapper` 或 Collection 取得该引擎的应用。收到实际成员配置、正常启动或映射失败回执，或者更改映射配置、TFM、引擎/适配器/Collection 版本时，按自身包图、进程实载和输入复验。若计划采用候选，另验相关适配器启动、按键集合更新及查询投影。 |
| 固定模板和 SimpleTaskSystem 六入口 | 公开窗口的历史决定仍以当时实际运行的路径为依据。固定及当前模板、样例的应用源码中未搜到显式 `MapAtRuntime` 调用或特性。六入口的既有回执未覆盖该成员配置。派生 Host 或 Migrator 在注册同类配置，或变更引擎资产并采用候选时，按实际入口补充对应业务回执。[历史六入口](#2026-12-05-公开维护窗口决定) |

## 2026-12-05 签后映射事件复审

**本轮整轮决定为需补丁。** 公开 `Du.AutoMapper 14.0.1` 在已证实的 #4604 成员配置中无法生成映射执行计划。实际加载该签后引擎并启用同类成员配置的消费组合需补丁，由 AutoMapper 子仓承接独立引擎修复。候选、签后验收和发行待办。此前 NuGet 换页批次的六入口结论继续按原业务及配置引用。[早间窗口及归档](#2026-12-05-公开维护窗口决定) · [三态判定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-首轮有可交接的补丁决定)

### 发行身份与消费范围

本轮以早间已完整审查的公开 `v10.5.4` 为基线。Release `467126422`，附注标签对象 `d8334a3b5edc218e45e0f7918c02ba7b0e680709`，解引用 `777277030de32d2de02d9d71642cc1b8c957fc31`。复核发行树的经典 ABP、AutoMapper、Collection 生产指针及五件留存签后包，均与早间清单一致。两次事件实测分别于 `03:19:32Z`、`03:20:02Z` 结束。独立 `net10.0` 消费者从 nuget.org 冷还原，SDK `10.0.404`，macOS ARM64／`osx-arm64`，实载 `Microsoft.NETCore.App 10.0.15`。两次进程选中并实际加载公开包同一 `lib/net8.0/AutoMapper.dll`，SHA-256 为 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。保留返回 `int` 的扩展方法、`MapFrom`、`MapAtRuntime()` 和 `int?` 目标成员后，输入 `"1"` 和空值在两次运行均分别于密封配置时抛 `System.ArgumentException`，无目标值，预期分别为 `1`、`null`。[发行树与生产指针](#双版发行和签后实物) · [签后清单](r5-webhook-public-evidence/README.md) · [实包原理与复跑](#automapper-4604-签后实包复核)

重新对账模板 `2e953687`、SimpleTaskSystem `2e7a9f6c` 的六份原图与二十份历史进程回执。下表的「无需补丁」限各入口此前验过的路径。三个 Host 实载同一签后引擎。三个 Migrator 原图选中且 Release 含同一引擎，历史进程未观察到加载。六入口的回执都未执行 #4604 成员配置，固定及当前应用树的文本扫描未找到显式 `MapAtRuntime`。派生项目按注册配置和实载复查。六份最终应用图的实际包名有效命中均为零。原名 `AutoMapper 14.0.0` 的三条既有公告仍由同 DLL 的既有回补覆盖。GitHub NuGet 和 Microsoft 差异见下表。工具和项目子图继续按各自还原或实载判断，包括模板 .NET 9 子图的 `System.Text.Json 6.0.0`，两个最终入口解析 `9.0.5`。[原图与工具范围](r5-maintenance-window-2026-12-05.md#包公告与运行环境)

| 固定入口 | 本轮入口判定 | 证据与行动 |
| --- | --- | --- |
| 模板 `net9.0` Web.Host | 无需补丁 | 116 个实际包名、13 个上游原名。四个历史进程实载引擎。两套共享框架 `9.0.10` 命中 36 个服务范围，部署迁往 .NET 10 LTS。 |
| 模板 `net9.0` Migrator | 无需补丁 | 81／10。两个历史进程未观察到加载引擎。两套 `9.0.10` 命中 36 个服务范围，部署复验同库迁移与读回。 |
| 模板 `net10.0` Web.Host | 无需补丁 | 94／13。六个历史进程实载引擎。两套 `10.0.15` 对 265 个服务范围命中 0。 |
| 模板 `net10.0` Migrator | 无需补丁 | 66／10。三个历史进程未观察到加载引擎。两套 `10.0.15` 对 267 个服务范围命中 0。 |
| SimpleTaskSystem `net10.0` Web.Host | 无需补丁 | 94／13。三个历史进程实载引擎。两套 `10.0.15` 对 265 个服务范围命中 0。 |
| SimpleTaskSystem `net10.0` Migrator | 无需补丁 | 66／10。两个历史进程未观察到加载引擎。两套 `10.0.15` 对 267 个服务范围命中 0。 |

当前固定模板 `91dffff6` 与历史输入的后端树一致。当前 Samples `ca9eb2e9` 启用 `R5Sample=true` 与 `ObserveTaskAudit=true` 时，另验 Host 构建、实载与审计读回。固定模板另有一次 `03:09:25–03:10:16Z` 的 SQL Server 2022 隔离演练。两代四入口的包 ID、版本、依赖边、选中资产及包摘要与本轮引用的原图一致，同库 Migrator 接续和两代 Host 同租户读回通过，独立恢复验证了升级前后的写入边界。截至本次 12 月 5 日审查，采用方迁移仅完成准备清单。12 月 7 日的 Samples 自维护部署另有完整的现场回执。生产切流、应用包回切及跨实例恢复均待各自验收。[模板演练](r5-site-runtime-migration.md#固定模板隔离演练) · [Samples 现场回执](r5-site-runtime-migration.md)

### 承接方与补丁验收

| 承接方 | 责任、验收与复查条件 |
| --- | --- |
| 维护包 | AutoMapper 子仓优先评估上游许可和旧维护线可移植性，将变更限在 `ExpressionBuilder.ContextMap` 的运行时源参数转换。保留公开 API、程序集身份和现有集合上下文行为。先对照公开 `14.0.1` 跑同一配置两例，候选须得到 `1`、`null`，并复验普通内联、已有对象更新、运行时分派、引用和深度。主仓按候选实际采用范围核对精确依赖闭包、适配器启动、按键集合更新和 `ProjectTo`。现有适配器或 Collection 的精确依赖如需调整，凭新包图独立决定。发行准备按稳定规范独立登记清单 SHA-256，保留 R4 固定批次复验，从公开源冷还原验证签后包和实载 DLL。[复跑入口](../../eng/r5-mapper-nullable-runtime/README.md) · [补丁验收要求](../../openspec/specs/maintenance-release-review/spec.md#scenario-存在需要修复的事项) |
| 模板 | 维持已验配置的现行引用。引入候选、改变映射注册或模板工具时，逐个受影响的 Host 与 Migrator 冷还原、核对实载并重跑实际业务，确认候选适用组合。固定样例审计观察器补证独立推进。 |
| 运行环境与部署 | 存量 .NET 9 两入口迁往受支持的 .NET 10 LTS。此次查得 SDK `10.0.404`、两套 `10.0.15`；.NET 9 最终两套为 `9.0.23`，支持已于 2026-11-10 结束。部署时核对实际共享框架、工具、OS／RID、镜像发行形态、Provider 与迁移现场。由部署方续查 CVE 单项范围。Windows 带外项、Linux tarball／源构建和 CLI 工具按现场资产另判。[支持政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [双入口准备与演练](r5-site-runtime-migration.md) |
| 消费者 | 优先复查直接引用引擎，或经 `Du.Abp.AutoMapper`、Collection 获取同一引擎且含同类配置的应用。提供包图、配置、TFM、实载与启动或正常业务回执。候选回退须以完整的旧包闭包和相同业务验收确认。回到 `14.0.1` 会恢复已证实的配置失败，需确认旧配置可启动并保留实际业务读回；如回退涉及数据库恢复，先确认备份点和该点后的写入。候选及回退均待实际验收。[现行包回退记录](r5-consumer-package-rollback.md) |

经典 ABP #7219／#7221／#7223、映射三条旧公告与 #4651／#4676／#4675 继续引用同一签后源码与实包的已有回补。#4688 的现有四格正常业务结果一致，收到可观察差异时重验。#4607／#4567、#4605、#4655 继续分别等待开放泛型注册或继承、连续大写命名、条件委托接收值的定向证据。新 Provider、定制传输或出站策略、旧视图配置、映射引擎及 Collection 组合变化时，按实际路径复验。[原处置与复查条件](r5-maintenance-window-2026-12-05.md#上游源码与发行)

### 签后映射事件各来源的下轮检查点

三仓六分支在 `03:28:12–03:28:23Z` 读回，六次固定比较各一页且相同，提交及文件差异为 0。以下完整 SHA 分别是早间终点、本轮起止点和下轮比较基线，时间均为 2026-12-05 UTC。

| 官方仓与分支 | 完整 SHA | 读取引用／发起比较 |
| --- | --- | --- |
| 经典 ABP `master` | `30ab93abccf6b69475bd834e41c8291637f040c9` | `03:28:12Z`／`03:28:16Z` |
| 经典 ABP `dev` | `745e79287802f9f6ad30ec5b462ce2b935fd03f1` | `03:28:12Z`／`03:28:16Z` |
| AutoMapper `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `03:28:13Z`／`03:28:16Z` |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` | `03:28:13Z`／`03:28:16Z` |
| AutoMapper `main` | `6fb123e235695267d63355a5871773c206db200b` | `03:28:13Z`／`03:28:16Z` |
| Collection `master` | `5301edbc689a9696bdd7c396452669434e75989a` | `03:28:14Z`／`03:28:17Z` |

| 来源 | 实际查询及与早间完整快照的差异 | 下轮基线、重叠起点与重查条件 |
| --- | --- | --- |
| 经典 ABP Release、标签、仓库公告 | `03:28:12–03:28:16Z`。Release 三页各 100／100／52，标签三页各 100／100／56，原始引用一页 256，仓库公告一空页。无新增、修订、移除、对象或解引用变化。 | `2026-12-05T03:28:12Z`，与本轮完整列表比较，复查发行资产、标签对象与公告撤回。 |
| AutoMapper Release、标签、仓库公告、映射议题 | `03:28:13–03:28:14Z`，Release、标签、原始引用、公告各一页至末，为 58／72／72／3，均无变化。八项关联 Issue／PR 及十四条评论各以单页查询，无变化。三仓含逐一回读的 17 个附注对象和关联议题共 58 个 GET、62 页，HTTP 200。 | 发行、标签、公告 `2026-12-05T03:28:13Z`。重读原对象和公告。映射事项从 `03:28:19Z` 重叠回读所列原议题和评论（各查询起点为 `03:28:19–03:28:21Z`），并按实际映射差异判断。 |
| Collection Release、标签、仓库公告 | `03:28:14–03:28:15Z`。Release、标签、原始引用各一页，15／29／29；公告一空页。无新增、修订、移除、对象或解引用变化。 | `2026-12-05T03:28:14Z`，按完整清单复查。 |
| NuGet VulnerabilityInfo | 全球索引 `03:36:27–03:36:30Z`，索引及两页与今晨相同。索引直列两页 HTTP 404，由官方全球 CDN 两页 HTTP 200 补齐。地区页为 2023 年数据。按包 ID、公告 URL、区间及严重度复算有效集合 667 个 ID／8,022 条，更新页 0 条，新增、修订、消失各 0。`AjaxPro.2`／`AjaxNetProfessional` 在六个实际包名、上游原名和工具子图仍是 0 命中。[全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) | 观察起点 `2026-12-05T03:36:27Z`。全球索引 SHA-256 `c8c8a46976e315ef516a35b7597421f6dd6a7b479f77ab7d47bab947ed255a31`。base `2026-12-03T23:44:28.7672802Z`，SHA-256 `32668daca7db933a1d566ebf21d4c131287f64886ffb22d75dd837620f1405eb`。update `2026-12-04T23:44:34.922811Z`，SHA-256 `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a`。新索引到齐后按有效集合复算，缺页或回退时保留本轮完整位置。 |
| GitHub NuGet | 从 `01:18:02Z` 重叠，实查 `03:36:27–03:36:44Z`，119 页均 HTTP 200 至末。141 个相关身份的存量与撤回 72 页，首尾 modified 共 12 空页，原条 35 页。33 条有效／68 区间，新增、修订、脱离身份、新撤回各 0，两条既有撤回仍保留。[公告 API](https://docs.github.com/en/rest/security-advisories/global-advisories) | `2026-12-05T03:36:27Z`。以当前实图、原始身份续查存量、modified、撤回及原条。 |
| Microsoft 服务 | 从 `01:18:02Z` 重叠，实查 `03:36:27–03:36:45Z`。议题和评论各一空页，各组件仓公告一页至末，共 96／56／14／0；110 条历史原条回读，新增、修订、撤回各 0，正式发行和支持基线与早间一致。[服务公告](https://github.com/dotnet/announcements/issues) · [发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) | `2026-12-05T03:36:27Z`。分别追服务议题、评论、组件公告及发行记录，按实载工具、框架、平台及发行形态匹配。 |
| 主仓 Issues | 从 `01:31:19Z` 重叠，实查 `03:46:00–03:46:01Z`。全部状态单页 HTTP 200 至末，Issues 和 PR 条目各 0。[仓库接口](https://docs.github.com/en/rest/issues/issues#list-repository-issues) | `2026-12-05T03:46:00Z`。续查全部状态至末，出现反馈后按包图与配置定位承接方。 |
| 主仓 Issue 评论 | 从 `01:31:20Z` 重叠，实查 `03:46:01–03:46:02Z`。全仓评论单页 HTTP 200 至末，Issue 评论、PR 会话评论及旧议题新评论各 0。此次两路无可行动外部反馈，范围为主仓公开议题与会话。[整仓评论接口](https://docs.github.com/en/rest/issues/comments#list-issue-comments-for-a-repository) | `2026-12-05T03:46:01Z`。使用整仓评论接口追旧议题新增评论，按父议题分类。 |
| CVE-2026-56158 单项 | `03:36:27–03:37:18Z`。现代 .NET 的 `8.0.29`、`9.0.18`、`10.0.10` 发行列此编号。MSRC 与 CNA 单条接口仍为 404，MSRC 产品表 0 条，阳性对照 6 条。7／11／12 月 CVRF、NVD、GitHub 精确公告均无目标；可读的 Windows .NET Framework 更正范围限该产品。缺现代 .NET 组件、受影响和修复版本、OS／RID、发行形态，现场适用性待核实。本轮独立引擎缺陷已有实包证据。[MSRC](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CNA 记录](https://www.cve.org/CVERecord?id=CVE-2026-56158) · [Framework 更正](https://github.com/dotnet/docs/pull/55445) | 保留最后完整单项参考 `2026-11-30T23:05:28Z`。部署负责人按 MSRC 产品表、Microsoft 服务记录、CNA 补查完整范围。能落到实际应用包、上游名或维护源码时，由维护包负责人复查对应入口。 |

复核 D1、D2、D3 的本机原件、页头及摘要分别位于 `.git/r5-window-1205-session/{D1,D2,D3}/`，本轮独立回算及交接位于 `D4/`。普通克隆可按固定公开来源重查并登记新查询时间，按现行模板、样例及独立消费者入口复建。[上轮原件入口](r5-maintenance-window-2026-12-05.md) · [固定消费者重建](#复核原件与重建入口)

## 2026-12-06 独立引擎发行后首轮决定

本轮复核了直接引擎的新公开图、三条锁定旧引擎的下游图、六个固定应用入口及其项目子图。十二份最终图（含直接消费的基线、升级和回退）按实际包 ID 的有效公告命中均为 0。原名 `AutoMapper 14.0.0` 仍命中三个已回补公告。三仓六分支无新增提交，公开采用方的全部状态议题和整仓会话评论均查至末页，没有新增可行动反馈。本轮没有确认需要发行的新维护包。[本轮归档任务](../../openspec/changes/archive/2026-12-06-review-r5-standalone-mapper-public-baseline/tasks.md) · [维护审查稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-独立组件公开后按实际消费入口分别作出维护决定) · [六分支、公告和反馈覆盖](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) · [独立抽查及原件摘要](r5-post-release-review-2026-12-06.md#独立抽查与公开复跑)

独立发行 `v10.5.5` 的标签对象为 `7316d833c3d8664068316ae15dd3c30430131336`，目标为 `dbde3ccc2438bc69be512fc902fd2c501db20feb`。该目标与发行归档主仓提交 `f2b016207aa3fe8238bbdae72909de39fce4e919` 的 AutoMapper gitlink 均为生产提交 `c83883c944a898cbaca4a86f1da5a9312dbadddf`。匿名读回的 Release 为 `470744021`，GitHub Latest 仍为完整框架 `v10.5.4`（`467126422`，解引用 `777277030de32d2de02d9d71642cc1b8c957fc31`）。[独立引擎发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [完整框架发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [归档交付](r5-public-release.md#归档交付与同提交-ci)

### 十个入口的维护包判定

12 月 7 日人工维护窗口在下列历史十入口之外复配现场 Samples 两代四入口，7 项任务已归档。两版适配器的指定宿主判断仍沿原证据。[本轮逐入口决定](r5-manual-window-2026-12-07.md#入口决定与承接) · [各来源 UTC 接续点](r5-manual-window-2026-12-07.md#来源与接续) · [归档任务](../../openspec/changes/archive/2026-12-07-review-r5-next-maintenance-window/tasks.md#5-逐入口决定和独立复核)

**12 月 6 日后续取证。** 原目标宿主专项 4/4 按失败路径完成并本地归档。指定 macOS ARM64／SDK `10.0.404` 上，`10.5.4` 单根与常规 SimpleTaskSystem.Web.Host、`10.5.2` 单根与真实 InterceptionProbe 均在签名阶段退出 1。两版包侧仍为**暂不能判定**。当前版代表 G2、G3 实物的拒绝落在同一 Symantec 中间证书。诊断专项 4/4 已同步稳定规范并本地归档。两版仍缺可验证处置或必须调整的维护包依赖边。观察版 Host 实载和业务、历史拦截业务按各自回执使用。下表保留首轮复审时点的依据。[分版决定与承接](r5-adapter-strict-restore.md#指定目标的分版维护决定) · [节点与规则复核](r5-adapter-target-follow-through.md) · [观察版回执](r5-sample-observed-host.md)

应用中的直接 NuGet 根包见下表。六个固定应用入口均经项目引用到 Core，再到 `Du.Abp.AutoMapper [10.5.4]`，继而选择 `Du.AutoMapper.Collection [11.0.1]` 及 `Du.AutoMapper [14.0.1]`，内核为 `Du.Abp [10.5.4]`。旧引擎选中成员均为 `lib/net8.0/AutoMapper.dll`，SHA-256 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。三条下游和六个固定应用沿用原还原、产物及进程证据。直接消费为本轮重新执行。[历史六入口](#2026-12-05-签后映射事件复审) · [公开包约束与下游验收条件](r5-mapper-4604-release-scope.md#各下游入口的最少变更)

| 入口 | 判定 | 公开根包、实载、影响及重审条件 |
| --- | --- | --- |
| 直接引擎 | **无需补丁** | `Du.AutoMapper [14.0.2]`，四包，两个新进程仅在 `Default` 各实载一份新引擎。#4604 的同一 Mapper 两例得 `1`、`null`。完整旧闭包可用可启动配置读回订单 `4604 / 2 / dispatch-confirmed`。继续使用 `14.0.2`。若引擎、成员配置或宿主有变化，由 AutoMapper 维护者按实际组合复验。 |
| Collection | **无需补丁** | `Du.AutoMapper.Collection [11.0.1]` 精确依赖 `Du.AutoMapper [14.0.1]`。五包严格还原，两件维护 DLL 唯一实载。原按键业务保留集合与键 10、移除 20、加入 30。旧引擎的 #4604 缺陷仍在。本轮无具体采用反馈；收到实际触发配置和业务影响后由 Collection 维护者评估联动并复验按键更新、投影和回退。 |
| 当前适配器 | **暂不能判定** | `Du.Abp.AutoMapper [10.5.4]` 锁定内核 `10.5.4`、Collection `11.0.1`、引擎 `14.0.1`。30 包的旧业务回执中四件维护 DLL 唯一实载，Castle、`IObjectMapper`、静态映射及按键更新通过。旧引擎仍有 #4604，当前无具体采用需求。该闭包的严格还原曾失败，先由对应适配器维护者在目标宿主补严验。若证实需改依赖或收到可复核的 #4604 使用需求，再评估内核和派生包联动。 |
| 历史适配器 | **暂不能判定** | `Du.Abp.AutoMapper [10.5.2]` 锁定内核 `10.5.1`、Collection `11.0.1`、引擎 `14.0.1`。30 包的历史业务回执中四件维护 DLL 唯一实载。旧引擎仍有 #4604，这一版的严格还原亦曾失败。对应版本维护者需在目标宿主补严验，并按实际历史版本采用需求判断更新路径和回退。 |
| 模板 `net9.0` Web.Host | **无需补丁** | 直接根包 `Du.Abp.Castle.Log4Net 10.5.4`、`Microsoft.EntityFrameworkCore.Design 9.0.5`。116 包，4 个历史进程均实载旧引擎，未执行 #4604 配置。两套共享框架实载 `9.0.10`，匹配 36 项服务范围。部署方迁往 .NET 10 LTS，模板方按影响复验 Host、同租户业务及工具。 |
| 模板 `net9.0` Migrator | **无需补丁** | 直接根包 `Du.Abp.Castle.Log4Net 10.5.4`。81 包，旧引擎见于图与 Release 输出，2 个历史进程未观察到加载。两套实载 `9.0.10`，匹配 36 项服务范围。随部署迁移，迁移入口变更时复验同库迁移及读回。 |
| 模板 `net10.0` Web.Host | **无需补丁** | 直接根包 `Du.Abp.Castle.Log4Net 10.5.4`、`Microsoft.EntityFrameworkCore.Design 10.0.15`。94 包，6 个历史进程均实载旧引擎，未执行 #4604 配置。两套 `10.0.15` 服务范围命中 0。包图、映射注册或宿主变化时由模板维护者复验 Host。 |
| 模板 `net10.0` Migrator | **无需补丁** | 直接根包 `Du.Abp.Castle.Log4Net 10.5.4`。66 包，旧引擎见于图与 Release 输出，3 个历史进程未观察到加载。两套 `10.0.15` 服务范围命中 0。迁移入口、工具或闭包变化时由模板维护者复验实载和同库迁移。 |
| SimpleTaskSystem `net10.0` Web.Host | **无需补丁** | `R5Sample=true` 下直接根包 `Du.Abp.Castle.Log4Net 10.5.4`、`Microsoft.EntityFrameworkCore.Design 10.0.15`。94 包，3 个历史进程均实载旧引擎，未执行 #4604 配置。两套 `10.0.15` 服务范围命中 0。条件启用 `ObserveTaskAudit=true` 的 Host 由样例维护者另核构建、实载及审计读回。 |
| SimpleTaskSystem `net10.0` Migrator | **无需补丁** | `R5Sample=true` 下直接根包 `Du.Abp.Castle.Log4Net 10.5.4`。66 包，旧引擎见于图与 Release 输出，2 个历史进程未观察到加载。两套 `10.0.15` 服务范围命中 0。样例维护者在迁移入口、数据库 Provider、工具或闭包变化时复验。 |

两版适配器以空缓存、仅 nuget.org、启用自动验签的历史还原分别退出 1，各 14 条 `NU3028` 和 14 条 `NU3037`，涉及宿主时间戳链 `ExplicitDistrust` 及签名有效期诊断。求解期间下载过 Castle.Core `4.4.0/5.1.0`、System.Diagnostics.EventLog `6.0.0`，两版最终运行图对应解析 `5.2.1`、`9.0.18`。历史业务还原批次仅在该还原进程停用自动验签，各维护主包另逐件验签均退出 0。该例外只适用于已记录的两份历史业务回执。确认是否需要包侧变更须取得目标宿主严格还原结果及失败依赖根因。[两版严验回执摘要](r5-post-release-review-2026-12-06.md#消费证据与可复跑输入)

已验三条下游及固定应用的业务结果不能覆盖派生项目新增的映射注册。已知条件是在旧引擎用返回 `int` 的 `MapFrom`、`MapAtRuntime()` 和 `int?` 目标成员时，`MapperConfiguration` 抛 `System.ArgumentException`。收到采用反馈时应取得实际根包、约束、版本、实载、TFM、成员配置及可复核的业务影响。按具体入口由 AutoMapper、Collection 或对应适配器维护者承接，验证严格还原、启动、原地更新、按键集合、关系型投影及旧闭包回退。上游公告、实载或组件范围变化亦可重启对应行的判断。[反馈查询与触发条件](r5-post-release-review-2026-12-06.md#有触发条件的工作)

### 构建、部署与范围待核实项

- 模板 `.NET 9` 的三个项目子图解析 `System.Text.Json 6.0.0`，经 Castle.Windsor、Microsoft.Extensions.DependencyModel 引入，落入 `GHSA-8g4q-xg66-9fp4` 的 `[6.0.0, 6.0.9]`。两个最终入口均解析 `9.0.5`，历史进程未观察到载入 `6.0.0`。由模板维护者在工具链或构建执行形态改变时复核实际资产。两个 `.NET 10` Host 图含 EF Core Design `10.0.15` 及其输出，历史进程未观察到加载。对应 Migrator 最终图无 Design／Tools，EF Core 项目子图保留私有 Design／Tools `10.0.15`。Roslyn、SDK 及共享运行时各按实际路径判断。[STJ 公告](https://github.com/advisories/GHSA-8g4q-xg66-9fp4) · [工具与子图历史证据](r5-maintenance-window-2026-12-05.md#包公告与运行环境)
- `.NET 9` 于 2026-11-10 退出支持，最终 `9.0.23`。模板两个 `.NET 9` 的实载 `9.0.10` 各匹配 36 个部署服务范围，部署负责人按受支持 `.NET 10` 组合与实际 Provider 验两代 Host／Migrator、备份恢复和同租户业务。已验的两套 `.NET 10` 共享框架为 `10.0.15`，代表环境为 macOS ARM64、`osx-arm64` 和框架依赖型进程。Windows、Linux、其他 RID、自包含或容器按其实际资产复核。[微软支持策略](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [迁移与现场输入](r5-site-runtime-migration.md)
- **CVE-2026-56158 单项仍待补证。** 现代 .NET 的 `8.0.29`、`9.0.18`、`10.0.10` 发行索引列出此编号，缺官方的具体组件、受影响与修复版本、OS／RID 和发行形态。Windows .NET Framework 的更正仅覆盖该文档。部署方沿单项检查点补官方范围并匹配对应宿主和产物。若范围落在维护包或其上游源码，再交组件维护者重审。[单项缺口及原件](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)
