# 单份适配器归档的隔离核验

[发行指南](npm-package-release.md)中的工作副本与固定来源核验。工具只接受正式包身份 `@du-abp/abp-ng2-module@13.1.0`，不证明 scope 权限、发布状态或消费者兼容性。工具没有上传入口。实际发布与下载结果见[首发回执](npm-13.1.0.md#首发回执)。

## 区分同名同版的两批归档

当前工具要求生产包显式声明完整的 `publishConfig`，仅含 `registry=https://registry.npmjs.org/`、`access=public`、`tag=latest`。清单须有非空描述，描述和包内 README 均不得保留“隔离候选”字样。未指定发行仓提交时按 `working-copy` 冻结，不能据此推断已有固定提交或发布授权。

旧隔离包与本批同名同版。复核旧记录时使用当时留存的工具、独立登记的旧 SHA-256 和原冻结目录执行 `verify`，同时核对原清单摘要。旧工具或证据缺失时注明复核受限。当前工具应拒绝旧包，禁止修改旧件、重签摘要或沿用其消费结论。新批另建目录，独立登记摘要并重新验收。

## 固定来源

本版已验输入、归档及清单的外部摘要见[13.1.0 发行清单](npm-13.1.0.md#固定输入和归档)。

正式制包前，从登记来源独立核对发行仓与组件提交，使用相应的干净检出及原锁，单独保存生产命令、工具版本、源文件核对结果和原始归档摘要。运行核验工具的发行仓和 `abp-ng2-module` 子目录都须有对应的本地 Git 对象。用独立登记的发行仓完整提交 SHA 设置 `RELEASE`，将 `TGZ` 指向制成的原件，`OUT` 指向未使用的批次目录，`SHA` 为制包方独立登记的归档 SHA-256。

```sh
python3 -B eng/npm_candidate.py freeze "$TGZ" "$OUT" --release-commit "$RELEASE"
python3 -B eng/npm_candidate.py verify "$OUT" "$SHA" --release-commit "$RELEASE"
```

- 固定模式读取指定发行仓提交中的 `abp-ng2-module` gitlink，确认组件提交对象和该提交内 `yarn.lock` 的原始字节摘要符合[本版输入](npm-package-release.md#先选对输入)。清单使用 `source=fixed-commit`，在 `provenance` 记录 `releaseCommit`、`adapterCommit` 与 `yarnLockSha256`。不从当前分支、暂存区或工作目录推断来源。
- `verify`、`serve`、`readback` 和[消费检查](npm-consumer.md)读取固定清单时均重新核对 Git 对象。前三个命令可显式追加 `--release-commit "$RELEASE"`，拒绝工作副本或其他提交。正式验收先用此参数核验，再将清单与归档的 SHA-256 分别同外部记录核对，消费前后均需复查。
- Git 对象能证明登记的输入关系，不能证明某一归档由谁、以何种环境从该源码制成。即使包名、版本或摘要相同，也须独立核对交付记录、制包记录与验收结果。不得给工作副本更换来源标记或复用其结果。核验成功不授权上传。

## 冻结和试装

以下为工作副本示例，固定来源按上节执行。请在发行仓运行。用 Python 3.9+ 标准库，`TGZ` 指向已制好的单份生产归档，`OUT` 指向尚不存在的批次目录，`SHA` 取自交接方独立登记的原件 SHA-256。

```sh
python3 -B eng/tests/test_npm_candidate.py -v
python3 -B eng/npm_candidate.py freeze "$TGZ" "$OUT"
python3 -B eng/npm_candidate.py verify "$OUT" "$SHA"
python3 -B eng/npm_candidate.py serve "$OUT" "$SHA"
```

- `freeze` 打印摘要，保留原字节 `candidate.tgz` 和 `index.json`。清单记录来源类型、上游对照、公开目标、实包清单、逐文件摘要、大小、SHA-256 和 SHA-512 完整性。复验重算整份清单。失败时保留原目录，换新目录重新登记。任何重制均重新验收。
- 按 `exports["."]` 核对声明、FESM 与对应映射，要求另有 README.md、LICENSE 和 package.json。检查清单身份、Angular peer、RxJS peer 精确声明为 `^7.8.2`及 tslib 声明。许可全文、映射内容、实际导出、RxJS 实际兼容性与运行行为仍需组件及消费者验证。
- `serve` 首行打印临时地址。在每个独立宿主的临时 `.npmrc` 加入 `@du-abp:registry=http://127.0.0.1:<实际端口>/`，使用独立缓存，无需凭据。服务只返回此包的元数据和同一内存快照的归档，其他依赖仍由宿主提供。分别在两个干净应用以全名精确版本、旧名映射 `npm:@du-abp/abp-ng2-module@13.1.0` 安装。检查锁内 URL、完整性、实装副本和运行结果。按 Ctrl+C 停服。临时锁仅作本批证据，换端口须重新核对地址。
- 正式输入须另附发行仓提交、已交付组件 gitlink、原锁摘要、工具版本、生产命令和实包消费证据。还需独立核对发布者、scope、目标、版本占用和具体授权。包内字段、工具退出码均不能放行上传。

## 离线回读比对

已有独立取得的 npmjs 匿名完整包元数据、访问范围和按 `dist.tarball` 下载的原件时，可检查材料是否相符。保留取得时间、来源及原始回执。工具不联网，不判断这些材料的真实性或时效。

```sh
python3 -B eng/npm_candidate.py readback "$OUT" "$SHA" "$METADATA" "$ACCESS" "$DOWNLOAD"
```

`METADATA` 为包含 `versions` 和 `dist-tags` 的 JSON 文件，`ACCESS` 是另行核实的访问范围值，`DOWNLOAD` 是下载文件。要求公开访问 `public`、目标版本与 `latest` 一致、npmjs 精确下载地址、SHA-512 完整性和冻结 SHA-256 一致。安装器依据版本元数据解析依赖，因此还逐项核对该版本的 `dependencies`、`peerDependencies`、`optionalDependencies` 和 `peerDependenciesMeta`，字段缺省与空对象等价。即使归档摘要一致，元数据若只允许 Angular 21 也会中止。通过仅说明已有版本材料匹配，继续尚缺的公开消费验证。

中断、未见版本、权限不明或回读失败时停止，保留首次结果再查证。已有版本不得覆盖，同版异物需核对来源，修正内容使用新版本。上传记录、匿名回读与公开干净消费分别登记。消费者按上一份已验清单、原锁和归档恢复。

## 不联网演练中断恢复

在发行仓根运行下列合成用例。它们只比较本地快照，不启动 registry。两种中断都没有本地成功回执，必须为精确版本重新取得独立证据。

```sh
python3 -B eng/tests/test_npm_candidate.py -v \
  CandidateTests.test_no_upload_even_if_manifest_claims_authorization \
  CandidateTests.test_interrupted_readback_cli \
  CandidateTests.test_offline_recovery
```

| 演练状态 | 复核和下一步 |
| --- | --- |
| 未授权 | 停止。包内自称已授权无效，`public` 仅表示可见性。 |
| 落盘前中断 | 样本无版本和下载文件，命令失败。实际未见版本也可能是索引延迟，不能据此重传。保留原始记录，等待查证。 |
| 已落盘但成功回执丢失 | 回读同版同内容时只补尚缺的核验，禁止重传。保留回执缺失事实，单列回读和消费结果。 |
| 同版异物或回读失败 | 摘要冲突、材料缺失或不可读时均停止。核实来源并重新回读，不覆盖已有版本，不用本地原件代替下载证据。 |

重新执行前后核对原始归档和冻结清单。切换失败时，消费者恢复上一份已验依赖声明、锁、精确来源和配套运行资源，在空目录重建并复验实际加载、登录及权限。仅改标签不能恢复已锁定的安装。这组用例不证明真实服务已受理、未受理或允许发布。
