# Design

## 约束输入

`eng/prepare_106_stable_packages.py finalize --source DIR --versions FILE --output DIR` 只读接收下表输入，禁用 Git 按需获取和交互。原 `prepare`、`complete`、`verify` 保持各自职责。缺少本地对象即停止。

| 输入 | 固定 SHA-256 |
| --- | --- |
| 签前原批 manifest.json | `ad6d2586ed273f8401ffa010732ea2938a4302bee94efc13f8955948c84f72f0` |
| versions.json | `03950c3955bf3ef74f7a5c7274676af374fec47c1309a7dfcf9e40c4a4e1994e` |

先调用原 `verify`，核对完整清单、制备提交 `5b5ff94e47972f9ed437152d36a6977805a24ab7`、经典仓 `9ef84628b`、集合仓 `90e6ec340`、工作者批准、来源、许可和依赖。输出须在源外独占新建，禁止覆盖和原地处理。保留原目录结构 `manifest.json`、`feed/`、`symbols/`，引擎主包独立复制，原符号证据仍另存。

## 最小差异

逐件按 ZIP 成员原序读取，保留成员名、时间及压缩方式。只对下表指定位置做一次 UTF-8 字节替换，保留原换行和其他字节，不重新序列化 XML，不编译。原文缺失、重复或位置错误即停止。

| 范围 | 原文 | 定稿 |
| --- | --- | --- |
| 26 个主包 README.md | 稳定版本候选。请从同批包源整组升级受控依赖。 | 请按兼容版本清单整组升级相关依赖。 |
| 52 个 nuspec 的 releaseNotes | 10.6 稳定版本候选。安装方法、源码和许可见随包说明。 | 安装方法、源码和许可见随包说明。 |
| Du.Abp.Extension、Du.Abp.Infrastructure、Du.Abp.SqlSugar 的 COMPONENT.md | 本候选 | 本组件 |

Du.Abp.Web.Extension 的 COMPONENT.md 原样保留。清单只更新 `inputs.materials` 中 26 个 README 和 3 个 COMPONENT.md 摘要及 52 件归档的长度和摘要。保留原工具、生产来源、DLL、PDB、依赖、版本、安装命令和引擎记录。交接目录外另记原批摘要、定稿工具文件 SHA-256、Python 与压缩库版本、输出摘要，避免工具摘要与它将固定的清单摘要相互依赖。

## 独立认可和接收

两次在独立新目录生成并比较全部 54 个文件。主审独立逆向还原 81 处文字，按成员顺序比对原始字节、清单差异、40 条精确受控边及引擎，复核原件未变。通过后才在制备工具固定 `FINAL_MANIFEST_SHA` 并复验。生成阶段复用逐件检查，不能通过参数或自报字段使任意清单进入定稿验收。

保留 `verify(folder, expected, versions)` 接口。只有独立固定的完整定稿摘要允许新文案，其余分支仍执行各自原规则。共享来源、随包说明、工作者、观测、安装、许可等检查。以原 `verify_106_signed_consumption.receive` 直接复核新目录和新摘要，不修改签名入口。签后副本、空缓存还原、构建与代表性消费另按[签后规范](../../../specs/release-candidate-verification/spec.md)核验，未实测范围明确列出。

## 本机续演和退出

`eng/rehearse_106_stable_release.py` 省略批次时保持原批和原记录格式。显式 `--batch final` 仅用固定新摘要。沿用 `inventory`、依赖顺序和单件核对，报告与每一条记录用所选 `manifestSha256` 绑定批次。禁止自填清单摘要、自动猜批、跨批续演、复用登录或正式账本。仅按下一件路径和摘要独占新增记录。记录截断、断号或混入异物即停止，保留现场。

不引入新服务、通用重打包流程或第二套验收工具。若定稿有差异，停止交接，保留失败现场。原批可继续按原命令只读复核，不迁移任何进度或授权。
