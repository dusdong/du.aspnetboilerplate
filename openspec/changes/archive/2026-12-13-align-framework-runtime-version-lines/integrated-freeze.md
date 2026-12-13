# P5 10.6 集成批本地冻结与断网验收

2026-12-13 上海，macOS ARM64，Python 3.14.7。签前候选 `10.6.0-preview.1` 仅供隔离验收。生产仍用 [`v10.5.4` 逐包组合](../../../../docs/maintenance/r5-public-install.md#webhook-出站保护安装)。[首轮同号取件](freeze-receipt.md)与[历史 11](../../../../docs/maintenance/next-major-preview-revision/receipt.md)保留原貌，均不得替代本批。

## 输入与移交

- ZIP 内固定主仓[接入提交](zero-integration.md) `bd0fea6cd4ec4724dc45858b3192003f613a4986`，其父为 `a2d5d547c0893a36a3905e3b081a037aeece9816`。六个 gitlink 与父提交相比仅经典仓变化，经典仓为 `d557e85701b4570b96ac25cd262fb4a79ea5beb9`，树 `a9190553243f3e533fb2c09b1d4420afa3bb986c`。映射与制包器来自对应 Git 对象。私有模板 `aec35f3b` 的[独立发布与恢复](zero-runtime.md)、[Aspire 与遥测](zero-aspire.md)另验，21 包与私有输入不入 ZIP。
- [正式制包](integrated-packages.md)的生产清单 SHA-256 为 `bd20ca868d69609fde23256828e05609da9a07cc824168b74b01f2b8c8108cf2`。五核心与六模块各一对，主包按依赖分 1、6、3、1 四轮，符号等待各自主包核实。沿用签后引擎 14.0.1 和 Collection 11.0.1。五份回执分别覆盖[最小后端、映射、Samples](integrated-consumption.md)、[Source Link](integrated-packages.md)、[当日公告](integrated-audit.md)。
- [接收方复算命令与适用范围](../../../../docs/maintenance/r5-runtime-support-policy.md#复核本地候选)。本机证据根为主仓 `.git/align-10.6.kO2GBz6O/freeze/`，下称 `F`。保管方保留 `F/final/` 的 ZIP 与 `independent-checksums.json`，分别交接。外置摘要由本次封装产生，另用独立脚本和接收方入口复核。仓内只登记以下四个核验文件。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| `Du.Abp-10.6.0-preview.1-d557e857.zip` | 1438656 | `2bb259a4a8c0bd675fe04b68bf5189185f2d4afdb607255581bb1455348be20d` |
| [manifest.json](../../../../docs/maintenance/framework-10.6-preview/manifest.json) | 6523 | `88c7935e0fb9578d2c0d409d3830caeda11816f883482c71d1f1d51e29f1cc99` |
| [inventory.json](../../../../docs/maintenance/framework-10.6-preview/inventory.json) | 33757 | `b04290aaa3cb11f4cedc76d7f7ce7f1bc54aa41d5a7906c936168f808cc038cd` |
| [members.json](../../../../docs/maintenance/framework-10.6-preview/members.json) | 11975 | `a34a4a3580d9bec271d94e2cb4943089661c9552999487c63913116efc7d0ae9` |
| [source-link-summary.json](../../../../docs/maintenance/framework-10.6-preview/source-link-summary.json) | 2427 | `8e5351d317d20944287cdb14a19df571db3e64b6dcf0f36388d0403f149b1d1d` |

## 封装和独立复算

从主仓根执行。脚本和各命令的 `.command`、`.log`、`.exit` 均在 F。封装脚本由首轮保管脚本另存后改用本轮路径，SHA-256 为 `05a042927823c6127579510f7cacad3127903e7e42be7acf0808640a3a66d60f`。以下记录当次命令，制备与演练目录均须全新，复算已封存原件直接使用接收方命令。

```sh
E=$PWD/.git/align-10.6.kO2GBz6O
F=$E/freeze
H=.git/preview-revision-session/c
main=bd0fea6cd4ec4724dc45858b3192003f613a4986
bash "$F/run.sh" seal-final env PYTHONPATH=eng python3 -B "$F/seal.py" "$main"
bash "$F/run.sh" independent python3 -B "$F/independent.py"
bash "$F/negative.sh"
bash "$F/reject-inventory.sh"
bash "$F/replay.sh" final
```

`run.sh` 用 `/usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)'` 包裹命令。封装调用 `eng/make_preview_handoff.py`，从 E 读取 `packages/official` 及其 `mapping`、`consumer/reconciled.json`、`consumer/next-major-s8w_ail0/{report,net10.0-http}.json`、`samples/reconciled.json`、`packages/official-independent-symbols/report-first.json`、`audit/advisories/review.json`。按固定成员名、顺序、时间和权限压缩，加入三份校验表。初次封装发现库存沿用 11 的主仓基线且 CLI 缺少成员与源码汇总摘要，改为按版本取基线、从 ZIP 复算两项。首次 `first/` 与最终 `final/` 的 ZIP 同字节，只有外置逐件清单和相应校验记录改变。

`independent.py` 仅用 Python 标准库和 Git 核对 32 个 ZIP 成员、22 件正式原件及内部成员、六个指针、映射、五份回执、871 条 HTTPS 记录的路径与 Git 源码内容、核验文件和外置摘要。检查回执、包内文件的本机路径和工作目录标记，无命中。`final-verify.log` 从另一目录解压核验通过，`final-inventory.log` 与仓内逐件清单逐字节一致，指南代码块 `guide.sh` 退出 0。`negative.sh` 依次拒绝 11 原清单及配套摘要、错误独立摘要、11 与同号首轮的主包及符号包替换，六次各退出 1。`reject-inventory.sh` 用正式外置摘要校验历史 ZIP 和首轮同号取件 ZIP，再用错摘要校验正式清单，三次各退出 1。

历史 ZIP 为 `H/pickup/Du.Abp-11.0.0-preview.1-42f4ecca.zip`。用 `git archive ba05ec3d68cf5bba66db9b72a087303b14271794` 导出原版库存、交接脚本及历史逐件清单到 F/historical。在根目录运行 `python3 -B "$F/historical/eng/inventory_next_major_preview.py" --repo "$PWD" --zip "$H"/pickup/*.zip`，对照当前脚本默认入口。两次输出 `history-original.log` 与 `final-history.log` 均与原提交及当前历史清单同字节，SHA-256 为 `06b005f0655d1f2b3776c3de047da12c78257f7842b6c7b124f5e56ceba0cda2`。

## 托管与维护验证

`replay.sh` 从 ZIP 解压后按当前工作流入口运行以下命令。复跑时给脚本换一个全新标签即可，例如 `bash "$F/replay.sh" postcommit`。包内接入提交固定不变，演练的工作流 SHA 取当时的主仓 HEAD，提交前为 `bd0fea6c` 加本次本地核验文件和工具差异。后续如获发行授权，须另核定包含四个文件和相应工具的实际工作流提交。

```sh
/usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)' \
  python3 -B eng/tests/rehearse_next_major_hosted.py --release-version 10.6.0-preview.1 \
  --bundle "$F/final-extracted/preview-d557e857" \
  --c3 ../.duabp-10.6-packages.1YCvMa/official/feed/Du.Abp.10.6.0-preview.1.nupkg \
  --reuse "$H"/reuse/*.nupkg --evidence "$F/final-hosted" -v
```

首轮 `check-hosted.log` 11/12，已索引 PDB 的回执为 `d557e857`，断言仍要求 `42f4ecca`。更正为所选批次的经典指针，沿用包按所选清单读取。检查器也从所选生产提交读取，避免浅检出要求旧提交，两个版本的检查器 Git blob 同为 `ad137eb97cfd8ac8df6c63301037cecc24d176c6`。库存与检查器各补一条定向回归。

`final-hosted.log` 12/12，覆盖实际文件的计划、模拟派发、许可、写入和回读，拒绝跨版本文件名、同号错批、错误摘要、依赖未满足、提前符号、指针与工作流漂移，处理响应丢失、索引延迟和已存在项。历史入口另用 `11.0.0-preview.1`、`H/pickup/preview-42f4ecca`、从 `377d7acc` 旧 ZIP 取出的反例主包和同两份沿用包，`hosted-history.log` 12/12。GitHub、签名验收和 NuGet 服务均为模拟，日志中的运行、上传记录不对应任何线上操作。未执行真实登录、上传跳过核对、公开派发、签后下载、公开源冷还原或具名应用试用。

### 本地维护回归

`python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 首轮 `maintenance.log` 在系统全禁网下执行 681 项，R3 回环端口预检三项未通过，R5 回环 HTTP 服务三项报 `PermissionError: [Errno 1] Operation not permitted`。只放行本机绑定后 R3 定向 16 项通过，发现 R5 还须监听与连接，主动中止仅放行绑定的复跑（`maintenance-final.log` 退出 130）。只对维护回归使用 `loopback.sh`，在禁网规则后允许 localhost 绑定、监听及回环连接，R5 定向 8 项通过。托管演练始终全禁网。

最终 `bash "$F/loopback.sh" maintenance-local python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 通过 CONF-01 49/49、全套 681/681，零失败、错误、跳过和加载错误。见 `maintenance-local.log`。`openspec-cn validate --all --strict --no-interactive` 通过 22/22，`git diff --check` 通过，新增文件另做空白和相对链接检查。
