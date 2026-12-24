# 10.6 剩余标准包发行准备（离线）

- 发行仓基线 HEAD：`a256e47624531161680315588ae0a90da9ee1924`（本轮只读准备，不提交、不推送）。
- 冻结索引：`eng/stable_106_inventory.json`，SHA-256 `66467da7e61d964a5541d2363a3cc0d6e549bafeb284f0179ff53d60d2b01f1d`。
- 定稿 manifest 摘要：`40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41`。
- 目标：序号 3–12、15–52，共 24 对、48 件。序号 1–2（Du.Abp 首件）和 13–14（Du.Abp.OpenTelemetry）排除。

## 结论

冻结索引完整提供目标件的顺序、ID、版本、相对路径、字节数、SHA-256 和主包直接依赖。当前发行仓没有 `feed/`、`symbols/` 原件，也没有独立 `versions.json`、`selected/manifest.json` 交接目录，因此逐件实物预检全部阻断，不能生成可上传队列，也没有执行任何 NuGet 上传。

## 标准包队列

| 队列 | 序号 | 包 | 版本 | 主包摘要 | 符号摘要 | 实物 |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | 3–4 | `Du.Abp.AspNetCore.SignalR` | `10.6.0` | `237f8feca5c3b85fb78891ae35675c4235d732e79219adf9c7782daff44e60ec` | `e7de83e0445ceac148729ee37c10d1b517754b6c8b3f67e7317e550daaa1151f` | 阻断：当前仓缺失 |
| 2 | 5–6 | `Du.Abp.Castle.Log4Net` | `10.6.0` | `a03cd83642ac065ceab016b2f8e888d88019cc59ccd9fcea1e187e9f1331a9b0` | `deb110c4801f7e6e6af7603674515a978474f22a4860a4f4771ec3c357c21863` | 阻断：当前仓缺失 |
| 3 | 7–8 | `Du.Abp.EntityFramework.Common` | `10.6.0` | `a7be3692d0f190b406bc4312b48e932b99fd9450592ffdcf33b574665908e2a6` | `1943f54fec14f1747bfb816fb853797711bedf0752bc99a599b3a6a684c7fa6a` | 阻断：当前仓缺失 |
| 4 | 9–10 | `Du.Abp.HangFire.AspNetCore` | `0.2.0` | `eef8eb72c3d4f70a4531467975a48b87091ed4494bdc56a616121eea23b523af` | `53d76348d50b7e505e26ff1c4c1de86e2f9b4723d92701e74435e77586a8f8ac` | 阻断：当前仓缺失 |
| 5 | 11–12 | `Du.Abp.MailKit` | `0.2.0` | `197fb7103b2ace5c36c9019b42087fbb737a885173e33586dee69ed58849ddd2` | `ed91e291237d05fad652bb384d2d320b0bfbdbb73fff2816cfeac7875eaf2664` | 阻断：当前仓缺失 |
| 6 | 15–16 | `Du.Abp.RedisCache` | `0.2.0` | `73d45eee55ec59cfa83edc10076f25dcb31df705b11f8bb0e817d9c9b518da11` | `6eefb7864e00e2a800acff866f58199653e92c086d2f1832404a0af190176646` | 阻断：当前仓缺失 |
| 7 | 17–18 | `Du.Abp.Web.Common` | `10.6.0` | `69cf9b2a4f918135d96bf1b50225820b81a0b2816694eabaae7f53590b5c47d5` | `b48b26dfc3df4f14acd2e0c9d763a379848feaef32337fa41e48c1a56dbe1608` | 阻断：当前仓缺失 |
| 8 | 19–20 | `Du.Abp.Zero.Common` | `10.6.0` | `b69d0d0677e120acc41ab73eef8cadc18411b2517fbb3bdf9c0f0187e1607d06` | `ce78ac383847ec770a11c35ef2c9e1b11778c12688a836a665afd5e477abcebf` | 阻断：当前仓缺失 |
| 9 | 21–22 | `Du.AutoMapper.Collection` | `11.0.2` | `0c2cee3d0c133d439f4d26d4b491751f2483219e4147bee1b0c2b06f7bb0dfbf` | `56bc994564d931a4b2a66a7e4207a78a127a192ed28fcafd0041b5840183baca` | 阻断：当前仓缺失 |
| 10 | 23–24 | `Du.Abp.AspNetCore` | `10.6.0` | `357b6b18f41d87702068ca1b15c3eb0a01263921a8fbf9638b7cd6f71ed1e539` | `cb939910afd3f88a358ccc5fba8dfbed9bdb8e1a4546683b25cd2e6a4f7e87f9` | 阻断：当前仓缺失 |
| 11 | 25–26 | `Du.Abp.AutoMapper` | `10.6.0` | `a40a1321598b40a09ecfae62167bc999bf530490bd361deb042133419ce50505` | `2678c5baaef562c1a263244d3e1528ad0611745ce0125428e80e61aa5fa8b935` | 阻断：当前仓缺失 |
| 12 | 27–28 | `Du.Abp.EntityFrameworkCore` | `10.6.0` | `80464a014fe87aff306520eae74779a4f6f8ddfdabf5bf2e8d9b9ce110d09cff` | `f664233770f0eb480ffc2d4758d899e32faf4390782fbb10856b41d48d5e82d8` | 阻断：当前仓缺失 |
| 13 | 29–30 | `Du.Abp.Zero.Ldap` | `0.2.0` | `c0e0790c37ad9fc515e6a6dc754f2608524d5ad1d0e1b8c336bcdf103685507a` | `ecd959e6f2f0cf9b6aaf5f53353c74b06c6ceb7a6944fe0a92949da606d9871b` | 阻断：当前仓缺失 |
| 14 | 31–32 | `Du.Abp.ZeroCore` | `10.6.0` | `b0cf32f0a982991afb1e6a7ed281fcba3f0db18c04c235761d4971b5f2dbc0a0` | `95bd0f413d6c0b24bccb0aad56d2d0cd7f68f50e0c2f98dc55fd2eabc47bc1ef` | 阻断：当前仓缺失 |
| 15 | 33–34 | `Du.Abp.Extension` | `0.2.0` | `17656705d796ba2824d26c3f6f71231732c6a345d67d5b07b2764d0d385dcf73` | `13d858d2797739310bce0ea9b704836e30183102e1c2e0d3d1911b366d6dc876` | 阻断：当前仓缺失 |
| 16 | 35–36 | `Du.Abp.HtmlSanitizer` | `0.2.0` | `cbd253094776dd3d435da2946c9860ee62f7f0ea7e60cff33171b55c416afa65` | `2d7ac1beac6a3274ddf7e92baa7169c4403af2e2cb99c4d052040df401b0a295` | 阻断：当前仓缺失 |
| 17 | 37–38 | `Du.Abp.Serilog` | `0.2.0` | `29d5cb5ee2eeff86186261edb5b3392401403d5d9aba714b1815646642271a84` | `e49f8dda4111e50e8f816ec3f516a2f4529e8bf29504ea8335312dbc0b4789ee` | 阻断：当前仓缺失 |
| 18 | 39–40 | `Du.Abp.ZeroCore.EntityFrameworkCore` | `10.6.0` | `5b3214eca3bf815ef333f2c4d7eabdf8f20bd2b01bd969fb3247b51c0b0222b8` | `dbbe5a9662c8a5f92ef2aba9c7fc77fdc5d033f4e8bf8515b8a72aea4347c256` | 阻断：当前仓缺失 |
| 19 | 41–42 | `Du.Abp.ZeroCore.OpenIddict` | `0.2.0` | `2c75d5d25a0aff5f8c2758fc0da8818347b606806cce9491c9abf0c5e96c2241` | `ea3af3fb6d63f1073edbc6d7e330d333533c337655ff1cd0cc339ff4813a560f` | 阻断：当前仓缺失 |
| 20 | 43–44 | `Du.Abp.AspNetCore.OpenIddict` | `0.2.0` | `d5c2b88bc3b36f44bf54b926ea2370997ffcff610a3c6568dae37eee010fde0e` | `d9a2b058f6ad73e9c630dc7e17a306e1f6a6e64c295d83adf833fb890a06f441` | 阻断：当前仓缺失 |
| 21 | 45–46 | `Du.Abp.SqlSugar` | `0.2.0` | `d6af8024253cd01b5b771fa8f79607913bc8b8429c75db2944cfda73270bafa5` | `0668206ee2a56806b2117894ae20a57a259a818dfd6ed95d830afcbe81953c89` | 阻断：当前仓缺失 |
| 22 | 47–48 | `Du.Abp.Web.Extension` | `0.2.0` | `3adca3db91d94863b5497649b7fb77dd2108290070b5750bd1e2d962c8239516` | `34f331041ee3e0938b1b33296b29a27fe100f2eb9205d7cbf810f58ee601142e` | 阻断：当前仓缺失 |
| 23 | 49–50 | `Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore` | `0.2.0` | `20905935317bc93d99fb0a2d4991010911b34a17cf962be6d310e716f3a6e22e` | `67be5afc2c73288b5a9dd674273a46a980f1bb0e52d8032b49b0d074d7928a8b` | 阻断：当前仓缺失 |
| 24 | 51–52 | `Du.Abp.Infrastructure` | `0.2.0` | `f651ca2b805e34d9d975eb9d38f934c0323d80ea04ea84cba561bdcf0abad43f` | `3993876259fde2def4be64381ad4bba04ace228c0b7b14d6b93e5c15d9c47b99` | 阻断：当前仓缺失 |

## 逐件预检与依赖

逐件 JSON 记录见 [`106-standard-batch-plan.json`](106-standard-batch-plan.json)。每对均已检查以下字段。

- 主包序号先于同版符号包。
- 冻结索引中的字节数和 SHA-256 为可核元数据。
- 目标主包的直接依赖已展开，依赖序号、复用引擎或排除项已标记。
- 由于实物不存在，原件摘要不能在本地复算，依赖还原、签名/PDB、nuspec 成员和发布前占用检查均未执行。

## 阻塞证据

- 期望目录检查：发行仓根目录下 `feed/` 与 `symbols/` 均不存在。
- `docs/maintenance/106-final-materials.md` 明确要求从外部定稿目录取得 `manifest.json`、`feed/` 和 `symbols/`，本文件没有把文档中的摘要当作实物。
- `eng/prepare_106_stable_packages.py verify` 需要外部 `selected` 目录和独立 manifest 摘要，当前没有可安全传入的目录，因此未运行制包或验证命令。
- 首件和 OpenTelemetry 排除是既有发布约束，不因本准备队列改变。

## 可复核输入与后续条件

1. 取得与上述 `manifestSha256`、`versionsSha256` 匹配的独立定稿交接目录。
2. 在新独占目录运行 `python3 -B eng/prepare_106_stable_packages.py verify --versions <versions.json> --output <selected> --sha256 40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41`，退出 0 后才可把本队列转为逐件实物预检。
3. 重新核对工作树、候选身份和账本，再由另行授权的流程决定发行。本文不授权上传、标签、版本切换或生产变更。

## 本轮验证记录

- `git rev-parse HEAD`：退出码 0，结果为 `a256e47624531161680315588ae0a90da9ee1924`。
- `git branch --show-current`：退出码 0，结果为 `main`。
- 开始核对时发行仓 `git status --short --branch`：干净。
- `shasum -a 256`：退出码 0，已核对冻结索引、准备脚本、发行计划脚本与维护指南摘要。
- 本轮未运行制包、上传、登录、标签、版本或生产命令。
