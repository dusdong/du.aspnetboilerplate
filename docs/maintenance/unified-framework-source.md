# 10.6 新线的框架源码与 Du 包

仓储、独立映射与浏览器资源的后续接入见 [10.6 Dapper 与 Web Resources](dapper-web-resources.md)。历史验收按各节固定的提交复查。

## 今天如何选取输入

**2026-12-22，[Mit14 公开预览 10.6.0-preview.2](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0-preview.2) 已发布。** 仅供 .NET 10 隔离试用。按[安装与回退指南](mit14-preview-release.md#安装与回退)从 nuget.org 取件，核对[27 件版本和来源](../../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/inventory.md)及[签后验收](../../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/evidence.md#公开验收)。稳定组合仍为 [v10.5.4](r5-public-install.md)。下述本机批次独立保留，不得与公开版本混用。

**2026-12-21，.NET 10 [二十七件正式选用于内部](../../openspec/changes/archive/2026-12-22-prepare-unified-mit-components/evidence.md#组件内部正式选用)。** 按[二十七件本机复核](../../openspec/changes/archive/2026-12-22-prepare-unified-mit-components/evidence.md#内部用途二十七件本机复核)的独立索引和摘要取件。显式选择 `Mit14` 和 `internal-production`，基础及适配器用 `10.6.0-preview.1.unified.20261221.4`，集合用 `11.0.2-preview.local.20261221.4`，签后引擎仍为 `14.0.2`，集成、观测与扩展用 `0.2.0-preview.unified.20261221.4`。仅限已核本机组合，主包与符号分开，内部标识不改变已有开源许可。下文首批、三库批及固定历史十三件的命令保留原验收语义。新批须另核基础和组合索引，向 `verify_role` 显式传入已验的 `foundation`，禁止改写旧锁或混用旧号。

内部批的 `mapperLine=Mit14` 与 `purpose=internal-production` 取自组合计划。源码对照显式传 `DuUnified=true`、`DuUnifiedMapperLine=Mit14`，按上段版本分别设置 `DuUnifiedFrameworkVersion`、`DuUnifiedEngineVersion`、`DuUnifiedCollectionVersion` 和 `DuUnifiedExtensionVersion`。实包复核直接取已有主包，按 ID 分开受控源和已核外部镜像，禁回落。普通 SDK 组合由 13 个精确根展开 27 件，独立空缓存还原、编译实调，核实际来源与装载摘要。预览号、默认线与生产 `v10.5.4` 不变。该本机批次未内发、公开发行、稳定晋级、部署或切换。源码交付与登记源新检出另验。

**历史记录。2026-12-21，首批 [Mit14 十三件本机验收](../../openspec/changes/archive/2026-12-22-prepare-unified-mit-foundation/evidence.md)通过。** 十件基础包与唯一适配器同版，搭配公开签后引擎和新集合包。只按本批清单本地验证，未形成正式待发批次，未改默认组合和生产 v10.5.4。安装与回退按[支持政策](r5-runtime-support-policy.md)选择整批版本。

经典框架只维护一个 [Abp.AutoMapper 工程](../../aspnetboilerplate/src/Abp.AutoMapper/Abp.AutoMapper.csproj)。普通构建、显式 Mit14 和历史统一 16/13 共用源码，制包只用 [Du.Abp.AutoMapper](../../aspnetboilerplate/nupkg/README.adapter.md)。三种选择的依赖不同。

- **历史 Mit14 首批（.3 / .2）** 同时指定 `DuUnified=true`、`DuUnifiedMapperLine=Mit14`，并以 `DuUnifiedFrameworkVersion`、`DuUnifiedEngineVersion`、`DuUnifiedCollectionVersion` 分别指定 `10.6.0-preview.1.unified.20261221.3`、`14.0.2`、`11.0.2-preview.local.20261221.2`。Source 引用经典仓同树 Abp 工程和两件精确 Du 映射包。制包时启用 `DuUnifiedPack=true`，改用同版 Du.Abp。Du 消费只从已核清单取件。参阅[基础十包](../../aspnetboilerplate/nupkg/README.base.md)、[集合](../../AutoMapper.Collection/local-mit/README.md)和[直接引擎兼容限制](../compatibility/automapper.md)。
- **普通源码** 仍使用上游 14/11。普通与显式 Mit14 采用新的基础依赖。关闭统一构建无法接收统一候选。
- **历史统一入口** 启用 DuUnified 且省略 DuUnifiedMapperLine 时沿用同日的 16/13 组合。历史 Source 保留旧依赖图，仅限原有本地研究与复验。不得混用两批的清单或产物。

| 场景 | 有效依据 |
| --- | --- |
| 已发行框架 | 保留 10.5.x 承诺的目标和已发 [10.6.0-preview.1](framework-10.6-preview-public.md) 十一包。新生产与常规维护最低 .NET 10，11.x 预留给 .NET 11 |
| 新开发根的默认 Source | 五项扩展均由经典仓提供。新线制包和源码开发使用同一组生产源码，按[源码交接](#106-源码交接)核对固定输入 |
| 历史十一仓 | 旧 Source 从 AbpCore 引用五项扩展。旧制包从经典仓取产品适配器、Web.Extension、SqlSugar 和 Infrastructure，另导出私有 Abp.Extension。按旧锁独立恢复 |
| 已有包与回退 | [历史组合](zero-workspace.md)中的 independent.2 和原厂对照 z106.1 使用各自锁定的包和签后底座。[本地服务补丁](../validation/dotnet10-nuget-servicing.md)的 independent.4 及配套 Source 只按本地清单复验，不能据此宣称已公开或已替换默认组合 |
| 映射 | [既有自维护版](../compatibility/automapper.md)沿用 14/11。[历史五包组合](abpcore-zero-nuget-run.md)用产品适配器及官方 AutoMapper 16.2.0、AutoMapper.Collection 13.0.0，单独恢复 |

## Mit14 组件组合校验

**历史三库批**沿用十三件和集成观测十件，四扩展取 `0.2.0-preview.unified.20261221.3`。按[三库扩展新批](../../openspec/changes/archive/2026-12-22-prepare-unified-mit-components/evidence.md#三库扩展新批)核索引和提供程序。仅显式 Mit14 改用同号 SqlSugarCoreNoDrive 5.1.4.222，保留 SQL Server、PostgreSQL、SQLite。共享仓储修复对各线重编可见。复验首批须取当时源码、工具与锁。

**首批**于 2026-12-21 完成[二十七件本机验收](../../openspec/changes/archive/2026-12-22-prepare-unified-mit-components/evidence.md)。冻结十三件原样取用，新增十件和四件均为 `0.2.0-preview.unified.20261221.2`。组合索引 SHA-256 为 `b6399ef91c98bf17c0c5c7a09f36f7e0c23934a4fc990a316c869813b2abd01f`。复验适配器与新增十件时按证据分别取两代制包脚本，禁止互换。

- **Source** 按上文显式选择 Mit14。按[集成与观测说明](../../aspnetboilerplate/nupkg/README.integrations.md)在工程声明之后导入已核的 `integrations.mit14.targets`，观测按 Source 替换为同树工程，勿导入制包专用 `integrations.targets`。按[扩展说明](../../aspnetboilerplate/nupkg/README.unified-extensions.md)指定 `DuUnifiedExtensionVersion`，仅扩展制包另启 `DuUnifiedPack=true`。
- **纯包** 不导入上述 targets 或统一源码属性。以下单根示例的 `--foundation` 取原十三件索引，`--index` 取组合索引，按实际直接引用逐个重复 `--root`。本次组合的 13 个根均加 `Du.Abp.` 前缀，分别为 AspNetCore.OpenIddict、AspNetCore.SignalR、Castle.Log4Net、HangFire.AspNetCore、HtmlSanitizer、Infrastructure、MailKit、OpenTelemetry、RedisCache、Serilog、Web.Extension、Zero.Ldap、ZeroCore.OpenIddict.EntityFrameworkCore。首批常规入口空缓存还原 204 件，提供 27 件受控程序集，显式补载前已装入 15 件。同根通用 `Microsoft.NET.Sdk.Web` 入口冷还原 188 件，受控角色一致。

**Web SDK 裁剪复核**。沿用下方 `role --foundation` 命令。保留本次还原生成的 `project.assets.json` 及同目录 `<工程名>.csproj.nuget.dgspec.json`，提供对应缓存与实际构建输出。仅允许本批签后 Du.AutoMapper 的 Microsoft.Extensions.Options 8.0.0 传递边在还原图中缺失。须同时证明平台裁剪、Du.Abp 保留 11.0.1 和实物唯一，详见[校验条件和反例](../../openspec/changes/archive/2026-12-22-prepare-unified-mit-components/evidence.md#web-sdk-裁剪复验)。原清单和 nuspec 保持不变。缺证时从已核输入重新还原，禁止改边或重算摘要放行。

在发行仓根使用[统一校验器](../../eng/verify_unified_consumer.py)。集成与观测十件、扩展四件可分别用下文的 `preflight` 命令预检。计划须声明 `"mapperLine": "Mit14"`，`reused` 仅列签后引擎（沿用十三件计划），源中保留该主包。每组在 `versions` 中列齐并同版，采用 `0.2.0-preview.unified.20261221.N`，两组可分别换号。

组合索引沿用[十三件索引](../../openspec/changes/archive/2026-12-22-prepare-unified-mit-foundation/evidence.md)的 `mapperLine` 和 `packages` 结构，追加两组完整记录。保留原件的来源、清单摘要、版本、依赖、目标、DLL、PDB 和归档摘要，主包与符号包目录可移动。工具按已登记的 SHA-256 读取原索引。组合索引与下述附加清单的摘要均从独立交接取得。

```sh
python3 -B eng/verify_unified_consumer.py role \
  --foundation "$foundation" --index "$index" --sha256 "$index_sha" \
  --root Du.Abp.MailKit --assets "$assets" --feed "$feed" --cache "$cache" --output "$output"
```

按入口实际直接依赖重复传 `--root`。索引始终核全组，缓存归档、来源和输出按可达闭包检查。纯包入口禁止工程引用。另验符号实物、进程装载、调用行为与兼容性。

消费方需要追加受控包时，保留组合索引原件，另传 `--overlay "$overlay" --overlay-sha256 "$overlay_sha" --role "$role"`。JSON 中 `indexSha256` 绑定组合索引，`roles` 将角色名映射到本入口完整的根包 ID 数组，须与 `--root` 一致。`packages` 只列经消费方逐件核准的新增 Du 包，每行含 `version`、`dependencies`（全部 nuspec 依赖，内部采用 `[版本]`）、`nupkg.sha256`、`dll.path`、`dll.sha256` 与程序集简名 `assembly`。DLL 路径为 `lib/net10.0/<简名>.dll`。新增包使用消费方核准的三段版本与统一的 `-preview.unified.20261221.N` 后缀。不得重定义已有 ID 或重复提供程序集。

## 历史批次的适用范围

以下各节保留原批固定输入及回执。原基础十包、16/13 映射组合、集成、扩展、观测和应用的验收均不覆盖新 Mit14 候选。

## 基础包的本地交接

2026-12-15 在经典仓 `798463786` 的生产源码上，按[基础清单与复验步骤](../../aspnetboilerplate/nupkg/README.base.md)使用另行核定的 [pack_base.py](../../aspnetboilerplate/nupkg/pack_base.py)。SDK 10.0.405，运行时 10.0.16。十个 net10.0 基础包和配套符号的本地候选为 `10.6.0-preview.1.unified.20261215.1`。交接清单 `frozen.json` 的 SHA-256 为 `741c9589f0297fa3dfb17658f77c43cfd64894e109d972ac32514e2ee8568bde`。接收方另取原清单逐件核对。

普通构建和候选构建均对照签后 10.6 十件与 10.5 同目标五件的 API 清单，十件另过 10.6 严格兼容检查。已核精确内部依赖、858 条符号文档记录和十次单根空缓存还原。最小消费者及两组旧调用方分别实载一、五、十件。24 项工具测试通过，缺件、错源与摘要漂移均按预期被拒。此项只覆盖基础子集，完整十一包的本地消费另见下文。登记源复建和公开发行仍待分别验证或授权。

## 引擎与集合的本地交接

历史 16/13 批次只验证 net10.0。两包交接清单的 SHA-256 为 `a70ffd4103a1efd704176108c7cdc08f59c56f4accc1d140e2211112ed605ee1`。保留原许可逻辑、作者及修改说明。

| 本地候选 | 来源与改动 |
| --- | --- |
| `Du.AutoMapper 16.2.0-unified.20261215.2` | 以 16.2.0 的 `dfa6dd58` 为基线，从 [16.3.0 发布说明](https://github.com/LuckyPennySoftware/AutoMapper/releases/tag/v16.3.0)对应的修复链选取三个连续提交的生产差异。改动五个生产文件，将新增的 TryWrapException 限为内部方法，保持原公开 API |
| `Du.AutoMapper.Collection 13.0.0-unified.20261215.1` | 以 13.0.0 的 `5301edbc` 为基线，保留 MIT 声明，生产 C# 未改。仅精确引用上行引擎。实际编译引用的引擎程序集主版本由 15 改为 16 |

上游 `4d51a4b8` 明示对应 GHSA-6vhm-j9h7-f9gh，`bdbbf596` 与 GHSA-gpwp-5797-mjff 的关联依据发布说明及修改主题。`7fe7de29` 处理表达式编译兼容。已验当前平台的有限层级构造、继承和运行时类型映射。未覆盖其他运行平台的编译回退路径，未整体升级至 16.3.0。

两包均通过同目标严格 ApiCompat、符号与独立空缓存消费。已验对象原位更新、LINQ 投影、集合按键增删改，以及用官方 16.2.0 和 13.0.0 编译的调用方换用本批程序集。旧 14/11 调用方的 `MapperConfiguration` 单参数构造直接迁移会报 CS1729，新调用须显式传入日志工厂。适配器兼容性另在下节按完整包图验证。

[引擎](../../AutoMapper/unified/README.md)与[集合](../../AutoMapper.Collection/unified/README.md)的导出工具已另行修订，拒绝旧号与跨日期混批。复验分别导出 91 和 25 份输入，与制包时逐字节相同。保留原实物及制作时工具记录，修后工具未重新制包。

## 统一适配器的本地交接

[Du.Abp.AutoMapper](../../aspnetboilerplate/nupkg/README.adapter.md) 与十件基础包同版，交接清单 SHA-256 为 `8d72dc485cff06b06c2f5f2d42dd3f165c0704c09693624a5735291a44acf6e5`。仅直连精确的 Du.Abp、Du.AutoMapper 和 Du.AutoMapper.Collection。保留 Abp.AutoMapper.dll 10.5.1.0 和根命名空间 Abp。源码及制包构建分别对照同目标旧公共适配器与旧产品适配器，四组严格 ApiCompat 含参数名检查均通过。

- 空缓存单根消费核对 4 件受控包，Castle、静态映射、对象更新和按键集合通过。独立映射测试 6/6，固定模板探针的用户更新、集合与 SQLite 关系投影均通过。完整十一包连同两件引擎共 13 件，归档、构建输出和唯一实载一致。
- 在旧公共 14/11 和旧产品 16/13 组合分别编译最小调用方，先在各自旧图运行，再保持调用方 DLL 不变，整批换用新图运行通过。此结果仅覆盖调用到的适配器契约。旧引擎构造器、未测应用和不同目标另验。
- 缺引擎时还原失败。向实际还原图副本注入原厂引擎、原厂集合、旧专用适配器或其他版本时，既有资产检查均拒绝并定位路径。额外加载同一 DLL 的进程也按预期非零退出。

## 集成与观测的本地交接

[八件集成与两件观测](../../aspnetboilerplate/nupkg/README.integrations.md)使用上述基础子集，版本为 `0.2.0-preview.unified.20261215.3`。交接清单的 SHA-256 为 `c8f36abf2e391d3324eae4c01f370766db6b74096983551aa80e01e53ada3aa5`。十对主包和符号均已核验，严格 API 对照、十次单根冷还原与实载通过。缺包、错源、依赖和摘要漂移均被拒绝。

三件 OpenIddict 验至模块及依赖发现，其余五件集成完成最小初始化。LDAP 使用合成租户、用户和角色，关闭后台作业，真实目录连接和身份运行待验。Redis 使用模拟数据库，未连接实际服务。观测分别以工程和实包验证两种单装及双装，共六组。该批不含其余四个扩展，未验完整模板。

## 四项扩展的本地交接

[四项扩展](../../aspnetboilerplate/nupkg/README.unified-extensions.md)使用 `0.2.0-preview.unified.20261215.6`，交接清单 SHA-256 为 `0e823002d8c9bdab5c02ab9986827622886d5784ea28567884a212b33a404bf8`。只在本地验证 macOS ARM64、.NET SDK 10.0.405、运行时 10.0.16。四项直接引用框架时锁定本批基础或适配器版本，扩展之间锁定 .6。集成和观测保持上节的 .3。

维护方确认移交后，先在独立环境验证设置转换、有效编译项和严格 API，再将 98 份 C# 文件移入经典仓。CommonHelper 保持原始字节，11 处来源链接全部保留。新线从经典仓直接构建，不调用旧导出脚本。

- .4 的生成文件名带有符号检查器拒绝的字符。统一使用稳定名称后，.5 的实际后台任务成功，服务端已登记，池指标却仍为 0。Hangfire 在池名后追加进程号和实例 GUID。修正后 .6 兼容两种登记名，真实服务端计数为 1。两批旧件不交付。
- .6 从新源码副本分别构建 Infrastructure 与 Web.Extension，复用 .5 的隔离包缓存。已核 11 个工程、1,338 个源码编译项、23 个生成项和 215 个包版本。两入口各有 92、17 个警告，含重复的 SourceLink 包声明、裁剪、过时 API、XML 注释和可空类型警告。
- 独立制备的四对归档均通过严格 API 对照。171 条 PDB 文档记录全部嵌入并与输入字节核对。本地工作树不提供远程 SourceLink。四件各自从空缓存单根安装，核对实际加载与模块启动。Infrastructure 最小宿主缺少 ASP.NET Core 模块时初始化失败，按宿主要求启用模块和注册服务后通过。
- Hangfire 进程内存储 7/7，覆盖队列、Cron、重复启动、锁与指标。两个实包消费者验证设置、SqlSugar 事务及回滚、超时、资源、HTTP 500 JSON 和日期绑定。另用新旧进程交换合成 SQLite 数据库，六行记录及跨区域读回符合预期。旧工程引用、漏边、混批和同名旧 DLL 的隔离反例均被拒绝。未覆盖真实应用的身份、发布和恢复。

## 经典 HangFire 与 TestBase 的独立候选

2026-12-15，从经典仓 `7f0e896ee` 的 net10.0 工程及本轮新增的[制包入口](../../aspnetboilerplate/nupkg/README.test-support.md)单独制备两件测试依赖。版本均为 `0.2.0-preview.unified.20261215.9`，精确引用基础包 `Du.Abp [10.6.0-preview.1.unified.20261215.1]`。保留原 27 件组合及 ASP.NET Core 宿主入口。范围为 macOS ARM64、SDK 10.0.405、.NET 10.0.16，本地验证，未发行。

制包工具和测试消费者随经典仓 `527c2453f` 交付，生产源码未变。按[归档任务](../../openspec/changes/archive/2026-12-15-add-unified-test-support-packages/tasks.md)核对首次制备、两种单包及组合测试。原 27 件的锁与本轮两件分别保管。

| 组件 | 主包 SHA-256 | 符号包 SHA-256 |
| --- | --- | --- |
| Du.Abp.HangFire | `12541aa52692c69638850ac455caf95e0167181b6449609821971c872b5a7c42` | `f12884be664196cf8f645ebe07b0432a718bcf3cae45451ab0d0963dc8467f8d` |
| Du.Abp.TestBase | `530e9499bf947ecc0d18b7f3154625b2503a81f8702e0b6570d718779531e972` | `74ad0ece5be4c1f8324e5288b0d9ba88d0b947ee5f961888364226f100e586ae` |

- 生产输入清单 SHA-256 为 `69f40b5f46367f7b54fee73d17c210f26fd4173ed59c91d9eb670c05b5d1c958`，交接清单 `base/manifest.json` 的 SHA-256 为 `5e1833aa818b51a15f485f48b0eb0b9de6195efcf575daa73b108c9da39b9e4b`。核对 11 份符号文档。两包制备保留既有 SourceLink 重复声明警告 NU1504。
- 同提交普通 Release 实包与候选的程序集身份、API 清单、资源和严格 ApiCompat 均通过。另核原版 10.5.0 的 net9.0 资产，9 个及 3 个可见类型的成员清单与资源相同，程序集版本从 10.5.0.0 升至 10.5.1.0，未实测旧目标进程。
- 两包分别作为唯一直接依赖时，从独立空缓存还原 29 件和 28 件，逐一核对来源与字节。HangFire 通过作业激活与释放验证，TestBase 通过测试会话验证。
- 两包共同使用时，独立消费者从空缓存还原 30 件，逐一核来源与字节。测试模块正常启动，两种作业激活路径均取得测试用户并各释放一次。实载 Abp、Abp.HangFire、Abp.TestBase 和 Hangfire.Core 的 DLL 摘要与实包及输出一致。四项输入反例均被拒绝。实际服务队列、产品宿主与生产数据未纳入验证。

## 27 件框架包的组合验证

按五份本地清单核对主包、符号包、DLL 和 PDB，逐项读取 nuspec，核实 40 条内部依赖都精确指向本批版本。选出未被其他包引用的 13 件作为直接依赖，其余 14 件通过传递依赖引入。在空缓存中离线还原，共解析 201 件包。Release 构建无警告、无错误。单进程按程序集名主动加载 27 件，均只有一个实例，实际路径和字节摘要与候选相符。

组合索引 `index.json` 的 SHA-256 为 `f072728a5ce373f0501cd0bce2677f4802e46984db5be02b2ee28d31a54f6d73`。实际入口只交接其可达的部分。随发布提供的 DLL 和进程实际装载分别计数。

## 本地预检与公开应用复验

2026-12-15 在 macOS ARM64 的无凭据副本验证。用五组生产输入的 1,817 个文件和 339 份外部包执行 56 条还原与构建命令，核查 4,087 条导入记录。首次复编 27 个 PDB 一致，20 个 DLL 有差异。按原调试路径的字节长度另外建立隔离目录后，27 个 DLL、27 个 PDB 均与原件逐字节相同。未用原版本重新打包。

[核验工具](../../eng/verify_unified_consumer.py)在发行仓根运行。计划 JSON 的 `versions` 按包 ID 给出拟用版本，`inputs` 按相对路径给出 SHA-256。已用记录按 ID 列版本数组，含撤回版本。另传全部本地源，工具读取主包和符号包内的 nuspec。计划与索引的摘要由交接方独立提供。

```sh
python3 -B eng/verify_unified_consumer.py preflight \
  --plan "$plan" --sha256 "$plan_sha" --source "$source" \
  --ledger "$ledger" --feed "$feed" --feed "$symbols"
python3 -B eng/verify_unified_consumer.py role \
  --index "$index" --sha256 "$index_sha" \
  --root Du.Abp.AspNetCore --root Du.Abp.EntityFrameworkCore \
  --assets "$assets" --feed "$feed" --cache "$cache" --output "$output"
```

- 预检只说明所给账目和本地源的占用情况，不预留版本。27 个现有版本逐项拒绝，含撤回、同号归档、缺件和输入漂移等共 33 项反例。空号只作预检，未制包。
- 第二条示例为最小后端。按入口重复 `--root` 指定各应用工程直引的受控包。引擎单列来源时加 `--engine-feed`。核对单目标 net10.0 还原图、精确边、缓存来源、归档、解压和输出 DLL。共复核 15 组，涵盖组合、单装、扩展消费者及以下应用。实际装载另按进程核对。
- `role` 从入口直引和应用工程追溯还原图。按索引核对受控包的依赖，拒绝额外边与不可达的包。索引可含其他角色的纯数据包。当前入口选中的受控包必须声明 DLL，运行资产路径须与索引一致。第三方包保留原身份，不能在 `compile`、`runtime` 或 `runtimeTargets` 夹带受控 DLL。映射三件各自绑定唯一提供方，即使当前入口未选择映射也检查冲突。
- 原签后与服务补丁两套旧图分别从原锁恢复。各自的公开图装载 13 件，历史产品图装载 27 件。服务补丁原导出的 11 件框架和 15 件支撑重新编译后，1,561 个类型及 API、82 项资源名、13,614 段方法 IL 一致。DLL 字节不同，观察到调试路径及版本元数据差异。回切仍用封存实物。

| 入口 | 实测结果 |
| --- | --- |
| 最小后端 | 五包共解析 48 件，SQLite 独立上下文写 201、读 200。补齐离线目标包后，net9.0 仅因 NU1202 被拒。漏边在归档和图中均可定位。 |
| 公开 Zero 后端 `91dffff6` | 只在副本调整目标及包引用。SDK 10.0.405、运行时 10.0.16，Release 输出在 Development 使用 SQL Server。30 项迁移，旧补丁升级、同库切回、两份备份异库恢复通过。宿主提供 13 件、实载 12 件，迁移器提供 10 件、实载 7 件。58 次 HTTP 包括 42 次 200、6 次 401、9 次 403 和一次预期 500，SQL 确认失败行回滚。 |
| SimpleTaskSystem 双入口 | 候选使用 `9ef7bdb5` 的隔离副本，29 项迁移。签后 10.5 组合写 K1、备份异库恢复，新组合原库读 K1 并写 K2，旧组合重登读回两项，匿名访问被拒。 |
| MultipleDbContextEfCoreDemo db05 | 两库分别 29 和 1 项迁移，各验事务提交与回滚，反向访问表失败，重复迁移后快照一致。 |

公开 Zero 初次以 Production 启动被自带的 DefaultPassPhrase 检查拒绝，保留该检查。按既有验收使用 Development，修正驱动的租户头为 `Abp-TenantId` 后从新库重跑。以上仅覆盖公开后端和所列场景。

## 授权应用本地复验

2026-12-15 收到 10.6 统一源码线的脱敏结果。候选在不含 AbpCore 和 Utilities 的隔离副本分别使用 Source 工程与精确 Du 包。两种模式均独立发布 Web.Host 和 Migrator，核对工程、归档、还原图、发布和托管装载。预验时显式启用 Source。下文的 Git 交付已将其设为新开发根的默认入口。Application.Client 与 Maui 已实际编译，另验 WebClient 与 WebService 独立还原，不含设备运行。

- macOS ARM64 上使用 Linux x64 运行时 10.0.16、SQL Server Developer 与 Redis。两组各执行新装、复迁和三次宿主业务验证。两组各完成 53 项迁移，核对登录、跨租户隔离、套餐、功能及越权拒绝。隔离 OIDC 各验两次登录、四次会话查询和四次预期拒绝。映射、关系投影、模块和异常语义共 12 组夹具通过。
- Aspire Isolated 以本轮适配的 AppHost 编排两套已验发布副本，日志、追踪、指标及 SQL 关联通过。另从新根实编 Source，经原生工程引用启动两入口并正常退出。跨根构建的工程 DLL 摘要及调试路径有差异，公开 API、方法 IL 和资源名一致。额外健康请求未增加业务统计。启动超时、取消、安装中断和重复认领均未启动业务宿主。
- Source 另在新实例还原。常规和应急分别从原锁起步，在候选迁移前后各写入一个业务键，停写并整批切回 10.0.15。旧版在未还原原库读回两个键。四个独立恢复点均通过旧版迁移、重登、按时点读回和越权拒绝。四组数据库运行按 Du、Source、常规、应急分别命中 5、6、10、10 个阶段，运行与联合复验均退出 0。
- 首次取件定位错索引，在服务启动前被拒绝。改按角色索引核生产回执后另开批次通过。反查时分开工程路径、包名和实际运行时文件，第三方另按完整归档核验。命令和原始回执留在授权环境。仅覆盖合成数据和本轮隔离编排，未验浏览器交互、持久开发实例和生产环境。

## 源码移交和发行边界

1. 历史统一组合的 `Du.AutoMapper` 以引擎 16.2.0 为基线。该批仅按 RPL 1.5 在本地研发，禁止外发导出的引擎源码、补丁及产物。按[引擎固定版本许可](https://github.com/LuckyPennySoftware/AutoMapper/blob/v16.2.0/LICENSE.md)核对所选路径，涉及商业条款时逐项核对[第 4.2 节](https://luckypennysoftware.com/license)对修改、框架包装与再分发的限制。源码派生、改包、公开源码与公开发行分别确认。未明确的操作暂停，未授权商业采购、付费或发行。引擎 16.2.0 落在 [GHSA-6vhm-j9h7-f9gh](https://github.com/advisories/GHSA-6vhm-j9h7-f9gh) 和 [GHSA-gpwp-5797-mjff](https://github.com/advisories/GHSA-gpwp-5797-mjff) 公告范围内。已获准公开的自写工具见下表。引擎衍生物仍限本地使用。
2. [官方 Collection 13.0.0](https://www.nuget.org/packages/AutoMapper.Collection/13.0.0) 包页标注 MIT，依赖官方引擎 `[15.0.1,17.0.0)`。原 16/13 候选使用上表的精确 Du 依赖。
3. 维护方确认 Abp.Extension 全部 98 份 C# 源码可移交，含既定 CommonHelper。已保留来源说明。此次确认限源码归属，组件对外提供与正式发行仍按各自范围另行决定。

## 10.6 源码交接

| 仓库 | 维护分支 | 固定提交 | 交接内容 |
| --- | --- | --- | --- |
| aspnetboilerplate | dev | `7f0e896eeba4a387948d5332bab1417f81d34ddf` | 经典扩展、唯一映射适配器及制备和回归入口 |
| AutoMapper | maintenance/v14 | `a8884f38ee2550b2f7d58cff6d108b6fa538c61b` | unified 下的引擎制备脚本、探针、说明和测试 |
| AutoMapper.Collection | maintenance/v11 | `0d1a673b69b946f6faf5c9d9854da5333c227d5a` | unified 下的集合制备脚本、探针、说明和测试 |

三个维护分支保留旧入口。映射两仓本轮只交付十份自写工具文件，导出树、补丁和制品不在交付范围。完整检出后，在两个映射仓分别运行 `python3 -B -m unittest discover -s unified`。如采用浅检出，先按各仓 README 补齐固定上游 Git 对象。经典仓运行 `python3 -B -m unittest discover -s nupkg/tests -p 'test_pack_*.py'`，发行仓运行 `python3 -B -m unittest discover -s eng/tests -p 'test_unified_consumer.py'`。本轮本地分别通过 1、1、18、12 项。首次匿名浅检出中，Git 的补丁对象缩写从八位变为七位，原摘要校验按预期拒绝。两份完整对象一致。制备工具显式使用原八位格式，摘要和补丁内容不变。浅检出和自定义缩写两种环境均已复验。

五个可选模块在新线统一取自经典仓 `src`，唯一适配器为 `Abp.AutoMapper`。只给受控 NuGet 身份加 `Du.`，保留程序集与类型身份。模板、样例、客户端和选装组件须各自验证工程来源或精确实包。

2026-12-15 从登记地址匿名递归检出发行仓 `ad83565c6cdfd89989b9c61c78ab41a496418949` 及其六个固定子模块，逐仓核对提交与 Git 树。临时连接超时后仍从原地址重试。经典仓 1,668 项源码构建输入和 124 份变更文件与受测清单相符。以无私有凭据的空目录执行以下命令可复核本次取件，映射工具测试还需按各自说明取得上游对象。

```sh
git init
git remote add origin https://github.com/dusdong/du.aspnetboilerplate.git
git fetch --no-tags --depth=1 origin ad83565c6cdfd89989b9c61c78ab41a496418949
git checkout --detach FETCH_HEAD
git submodule update --init --recursive --depth=1
git ls-tree HEAD | grep '^160000 '
git submodule status --recursive
```

授权侧分别从登记源独立检出默认九仓和全选十仓，重复初始化及离线核对均通过。新线未向 AbpCore 取件。旧十一仓另从保留的 Git 对象复原，通过原锁检查。此前已验的两个旧起点和四个恢复点按原批次复核。

默认 Source 和精确 Du 包各自重新生成两个入口，在隔离数据库执行安装、重复迁移及业务验证。两种方式分别核对 53 项迁移，Source 另验异库恢复。两项选装组件各自还原和运行通过。入口跨目录复编存在调试路径与静态资源时间戳差异，已对照受控输入、依赖、公开 API、方法 IL 和资源名。上述结果仅覆盖已验组合。未发布候选包或部署，旧组合与原件继续保留。

[变更提案](../../openspec/changes/archive/2026-12-15-unify-framework-source-and-du-dependencies/proposal.md) · [调用链与验证设计](../../openspec/changes/archive/2026-12-15-unify-framework-source-and-du-dependencies/design.md) · [验收记录](../../openspec/changes/archive/2026-12-15-unify-framework-source-and-du-dependencies/tasks.md)
