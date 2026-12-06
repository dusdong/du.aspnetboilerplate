# R5 公开发行验收

## 映射补丁 `v10.5.2`

GitHub Release `460000507` 于 2026-11-27 09:31:09（北京时间）公开，沿用原草稿。附注标签 `v10.5.2` 的对象为 `b08cd8ae03cb47bc6f01fa0a0d0065efc3c78b43`，指向协调提交 `cebc3e38a511783092963893bf5ad3161d0f0a19`。该提交的 R0 基线复验通过。[发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.2) · [协调提交](https://github.com/dusdong/du.aspnetboilerplate/commit/cebc3e38a511783092963893bf5ad3161d0f0a19) · [R0 基线运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/45846709281)

发行前移除了六份暂存归档。公开 Release 的唯一上传附件为 `R5-PACKAGE-CHECKSUMS.json`，匿名下载的 SHA-256 为 `be08d2d354d71dcb09802f8161496f213ebdd257826ed5adbf6af77fe9000dd5`。匿名回读确认标签、Release 正文和附件与已核定输入一致。[公开校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.2/R5-PACKAGE-CHECKSUMS.json)

2026-11-27，公开发行规范已同步，发行的六项任务全部完成并归档。[公开发行稳定规范](../../openspec/specs/public-package-release/spec.md) · [归档任务清单](../../openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/tasks.md) · [归档消费验收记录](../../openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/consumption-validation.md)

| 新包 | 精确版本 | 生产提交 |
| --- | --- | --- |
| `Du.AutoMapper` | `[14.0.1]` | `54f6277af80783e5d07e896f75df0dcc0c4b4502` |
| `Du.AutoMapper.Collection` | `[11.0.1]` | `d22aaf58469d760502864fbb6f575b6505dd8334` |
| `Du.Abp.AutoMapper` | `[10.5.2]` | `7933e71f5646d2447af3502ecbea9a3f1aba8184` |

三个主包通过匿名下载、nuget.org 仓库验签和冻结成员对账，公开包新增仓库签名成员。三个符号归档分别获受理，公开符号服务读回的三个 Portable PDB 与签后 DLL 的调试标识和冻结符号实物一致。十个沿用包均为 R4 的 `10.5.1`，签后摘要逐项与 R4 公开清单一致。[R4 校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.1/R4-PACKAGE-CHECKSUMS.json) · [冻结批次与来源](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/source-and-engine-validation.md#三包待发批次)

## NuGet 受信任发布

发行时，NuGet 策略 `r5-mapping-patch` 将 `dusdong/du.aspnetboilerplate` 的 `publish-r5-mapping.yml` 绑定到 `nuget-r5`，授权范围为上表三个已有包的新版本。GitHub 环境仅允许 `main` 分支。工作流使用 OIDC 兑换短期凭据。运行 `45916029211` 的凭据交换和登录核对均成功，上传步骤按仅登录模式跳过。正式上传另有各包的成功运行和公开实物回读。[固定工作流](https://github.com/dusdong/du.aspnetboilerplate/blob/f5d708cc30e30369a4e8a6b5a7be4ebbfb5c2751/.github/workflows/publish-r5-mapping.yml) · [仅登录运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/45916029211) · [引擎主包上传](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/45913056384) · [适配器符号上传](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/45916320721)

引擎主包与符号包各有一次运行因 GitHub 运行信息延迟而中止。两次均从原运行读到实际上传步骤为 `skipped`，并与本地收据 `started: false` 对账后，才重新放行该件。最终收据覆盖三个主包和三个符号包。[主包中止运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/45911951268) · [符号中止运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/45914895430)

## 公开消费与回退证据

R5 在 macOS ARM64、SQL Server 2022 Developer `16.0.4236.2` 与固定模板上通过三项公开源消费。发布者新装验证 `net10.0` 新库迁移和冻结 Angular 的业务登录及授权查询。同库接续实测 `net9.0` 到 `net10.0` 的 Web.Host 和 Migrator 四入口，以及升级前后两个恢复点。.NET 与 ASP.NET Core 实测运行时分别为 `9.0.10` 和 `10.0.15`。微软已于 2026-11-10 结束 .NET 9 支持。独立消费者使用已实跑的固定公开指南安装 `net10.0`，Migrator 退出 0，写入 30 条迁移记录，Swagger 返回 HTTP 200。[三项消费验收汇总](https://github.com/dusdong/du.aspnetboilerplate/blob/91ca2348261ab5050d6f5e913896f35853f75cb9/openspec/changes/publish-r5-mapping-patch/consumption-validation.md) · [已实跑的固定指南](https://github.com/dusdong/du.aspnetboilerplate/blob/ab4957bb0326a3754ffc5b50cdbdf1244f411dfd/docs/maintenance/r5-public-install.md) · [.NET 支持周期](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)

公开 `v10.5.1 → v10.5.2 → v10.5.1` 已在固定模板的 `net10.0`、两项 `10.0.15` 共享运行时和上述 SQL Server、Angular 组合完成同库实测。独立空缓存的两个入口均对账公开签后包、完整包图和实际加载。回退后，管理员在同一浏览器会话查回 R4 创建的 A 和 R5 创建的 B。两人的创建回执、授权响应、页面和 SQL 连接对应。30 条迁移历史保持一致，成功登录行依次为 0 → 2 → 5 → 6。[正式三阶段结果与复跑](r5-automapper-template.md#公开-r4r5-同库回退实测) · [同库回退归档任务](../../openspec/changes/archive/2026-11-27-validate-r5-public-package-rollback/tasks.md)

同库换包保留本轮业务和登录写入，选择更早的备份恢复点会舍弃其后的写入。发行前本地候选切换只用首段 R4 创建的一个用户复验。备份恢复和原版回退各有独立实测。[R4 首发公开源验收](r4-release-candidate.md#公开源模板消费) · [R5 历史候选切换](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#固定运行时的公开-r4-同库切换) · [原版双恢复点实测](r3-original-template-rollback.md#正式运行结果)

## 应用视图保护单包的本地冻结核验

`Du.Abp.AspNetCore` 正式单包核验使用公开 R5 发行的签后包组作为对照。批次根目录中的 `archives/` 保存同 ID 同版的待发主包及符号包，`public/` 保存公开 R5 全组的十三个签后主包，根目录保存公开 R4、R5 的两份 `*-PACKAGE-CHECKSUMS.json`。`evidence/inspection.json` 保存制包还原、双目标程序集和符号、原始源码比对及公开归档验签结果。[应用视图保护指南](r5-app-view-protection.md)

在批次目录中备齐上述实物和核验记录后，用正式版号、生产提交和树生成冻结清单。将 `freeze` 输出的清单 SHA-256 独立登记到交接回执。接收方从交接回执取得摘要后，对实际归档重放核验。

```sh
python3 -B eng/r5_app_view_batch.py freeze "$APP_VIEW_BATCH" \
  --version 10.5.2 --commit "$PRODUCTION_COMMIT" --tree "$PRODUCTION_TREE"
python3 -B eng/r5_app_view_batch.py verify "$APP_VIEW_BATCH" \
  --expected-sha256 "$APP_VIEW_MANIFEST_SHA256"
```

重放对照实际归档长度、SHA-256、nuspec 和成员字节，并复核双目标 DLL/PDB 与检查记录绑定的摘要。核验还逐包比较沿用归档的 nuget.org 签后字节、包内签名成员、版本及生产来源。重新制备使用新的批次目录并单独登记其摘要。

## 应用视图保护单包的发行入口

本批用 `publish-r5-app-view.yml` 分别提交 `Du.Abp.AspNetCore 10.5.2` 的一份主包和一份符号包。仅登录及两次提交均在获准的主仓 `791a6d46ff82c5de304ff132a396f456f82fd998` 执行，使用 `nuget-r5` 环境和绑定该工作流的 NuGet Trusted Publishing 策略。该提交也是附注 tag `v10.5.3` 的目标。以下命令记录当时的队列、草稿和逐件提交顺序。已发布实物可直接从公开发行和 nuget.org 核对。[本批发行设计](../../openspec/changes/archive/2026-12-02-publish-r5-aspnetcore-app-view-release/design.md) · [公开发行结果](#应用视图保护单包公开发行结果)

从验收交接取得冻结目录及其独立摘要。以下函数生成发行清单并查看队列。把 `manifest` 输出的发行清单摘要另行登记，后续作为 `APP_VIEW_RELEASE_SHA256` 提供。进度目录用于整批的运行、收据和实物，重启时沿用原目录。

```sh
app_view_input() {
  python3 -B eng/r5_public_release.py --app-view \
    --batch-root "$APP_VIEW_BATCH" --batch-sha256 "$APP_VIEW_MANIFEST_SHA256" \
    --manifest "$APP_VIEW_RELEASE_MANIFEST" "$@"
}
app_view_release() {
  app_view_input --manifest-sha256 "$APP_VIEW_RELEASE_SHA256" --work "$APP_VIEW_PROGRESS" "$@"
}
app_view_input manifest
# 从独立登记提供 APP_VIEW_RELEASE_SHA256 后运行。
app_view_release queue
```

配置获批且交付到 `main` 后，使用 GitHub Actions 中该工作流的 `login-only` 模式。取得运行 ID 后回读。该模式先核对实际运行提交的三个生产 gitlink，再用 `NuGet/login@v1` 交换临时凭据并检查上传步骤跳过。工作流作业授予 `id-token: write`。仅登录阶段可以先于 tag 与草稿。

```sh
app_view_release login-receipt --login-run "$APP_VIEW_LOGIN_RUN_ID"
```

经相应批准完成附注 tag 与对应草稿后，以下命令只读核对目标提交、tag 对象、两个资产的 ID、状态和摘要。归档清单及上传放行与本次工作流提交、登录运行、tag 和草稿绑定。更换 `main` 提交时重新核对并取得该提交的仅登录回执。

```sh
app_view_release check-draft --draft-id "$APP_VIEW_DRAFT_ID" --tag-commit "$APP_VIEW_TAG_COMMIT"
```

主包放行核对 `net9.0`、`net10.0` 实际 nuspec 中的 `Du.Abp.Web.Common` 最低版本。两个目标均采用签后证据对应的 `10.5.1`。首次提交前还比较十二份沿用包的归档、签名成员及冻结时的仓库验签记录。获该件上传批准后才执行 `upload`。按下列顺序处理主包并取得公开核验通过结果，再将 `kind` 设为 `symbols` 处理符号包。主包上传独立关闭自动推符号。

```sh
kind=main
app_view_release gate --package Du.Abp.AspNetCore
app_view_release upload --kind "$kind" --package Du.Abp.AspNetCore --owner dusdong \
  --oidc "$APP_VIEW_DRAFT_ID" "$APP_VIEW_LOGIN_RUN_ID" --tag-commit "$APP_VIEW_TAG_COMMIT"
app_view_release workflow-receipt --kind "$kind" --package Du.Abp.AspNetCore
app_view_release verify --package Du.Abp.AspNetCore --main-only

kind=symbols
app_view_release gate --package Du.Abp.AspNetCore --symbols
app_view_release upload --kind "$kind" --package Du.Abp.AspNetCore --owner dusdong \
  --oidc "$APP_VIEW_DRAFT_ID" "$APP_VIEW_LOGIN_RUN_ID" --tag-commit "$APP_VIEW_TAG_COMMIT"
app_view_release workflow-receipt --kind "$kind" --package Du.Abp.AspNetCore
app_view_release verify
shasum -a 256 "$APP_VIEW_PROGRESS/verified-downloads.json"
```

每件登记独立的意向和收据文件名。若 `upload` 中断，先读该次意向与 `workflow-receipt`。只有成功的上传步骤才自动记为已受理。回执不明时继续查证并保留进度。匿名主包 404、尚无 PDB、运行未结束或网络失败均可能延后回读。主包的公开核验包含匿名下载、仓库验签与全成员对账。符号公开核验依据签后 DLL 的调试标识请求两个目标的 Portable PDB，分别核对调试标识及 SHA-256。

确认归属并且对应公开实物能够核对时，使用 `--outcome confirmed`。明确未受理时使用 `--outcome not-accepted`，随后重跑原放行。未受理证据可用已回读的本地收据 `started: false`，或与意向关联的 NuGet 支持回执。外部结构化证据包含意向的 `receipt`、`batchSha256`、`kind`、`uploadSha256`、`workflow`，以及 `outcome`、`source`、`reference`、`referenceSha256`。其中 `workflow` 从原意向原样复制，`reference` 指向独立的脱敏原始文件，`source` 使用 `nuget.org-support`，确认归属也可使用 `nuget.org-publisher`。同一个较早拒绝回执不能用于新尝试。

```sh
app_view_release resolve --kind "$kind" --package Du.Abp.AspNetCore \
  --receipt "$APP_VIEW_RECEIPT_NAME" --outcome "$APP_VIEW_PROVEN_OUTCOME" \
  --evidence "$APP_VIEW_RESOLUTION_EVIDENCE"
```

离线隔离演练复用实际冻结归档，在新证据目录运行。测试以替身模拟 GitHub、NuGet 上传、匿名下载和验签成功与失败，用实际发行入口验证意向与收据。本批正式公开签名、符号和消费的实测见下文。

```sh
python3 -B eng/tests/verify_r5_app_view_release.py --batch "$APP_VIEW_BATCH" \
  --evidence "$APP_VIEW_REHEARSAL_DIR" -v
```
## 应用视图保护单包的公开消费

取得本批真实仓库签后下载登记及独立摘要后，在验收机原主仓执行。构建复用固定模板，需保留本地消费核验原件和正常视图夹具。运行还需要验收登记中的固定 Angular 产物、本机 Docker SQL Server 镜像、Chrome 以及含 Playwright 和 pymssql 的 Python 环境。

```bash
proof="$PWD/.git/publish-r5-aspnetcore-app-view-release"
batch="$PWD/.git/prepare-r5-aspnetcore-app-view-release/package-2/frozen"
runner="${APPVIEW_BROWSER_PYTHON:-$PWD/.git/plan-r5-angular19-anonymous/implementation/tools/bin/python}"
consumer_args=(
  --batch-root "$batch" --release-manifest "$proof/package-1/release-input.json"
  --manifest-sha256 af77e554f85284ffc9911ddcb72fcab5d4927cf7218b31bf80cd5ed98a12de1e
  --verified-downloads "$VERIFIED_DOWNLOADS" --downloads-sha256 "$VERIFIED_DOWNLOADS_SHA256"
  --evidence-root "$proof/package-4/public-runs"
)
python3 -B eng/r5_app_view_consumer.py build "${consumer_args[@]}"
# APP_VIEW_BUILD_ROOT 设为上一步打印且含 matrix.json 的构建目录。
"$runner" -B eng/r5_app_view_consumer.py install "${consumer_args[@]}" --build-root "$APP_VIEW_BUILD_ROOT"
"$runner" -B eng/r5_app_view_consumer.py upgrade "${consumer_args[@]}" --build-root "$APP_VIEW_BUILD_ROOT"
```

`build` 分别还原并构建两代 Host 与 Migrator。每个入口均使用独立空缓存和仅 nuget.org 的配置。两个 Host 重新核对缓存主包的仓库签名及冻结成员。运行入口基于同一构建矩阵，以独立 Release 副本分别执行空库新装和两代同库接续，记录 PID、程序集、正常视图、业务和数据库恢复点。保留构建目录及缓存供安装和接续回读。普通消费者的独立新装使用实际可匿名取得的固定指南版本和独立测试库，登记指南提交、文件摘要、迁移退出及 Swagger 结果。[公开新装指南](r5-public-install.md#应用视图保护单包安装)

## 应用视图保护单包公开发行结果

GitHub Release `465909963` 于 2026-12-02 07:24:16 UTC 公开。附注 tag `v10.5.3` 对象为 `7a8ada8d12b2bcbdc7f8e3bd968d9deb8bd913f9`，解引用主仓 `791a6d46ff82c5de304ff132a396f456f82fd998`。主仓树实际登记框架 `7d9a9d88e491567bc36c7e8d14c5ed930574e69b`、AutoMapper `54f6277af80783e5d07e896f75df0dcc0c4b4502` 和 AutoMapper.Collection `d22aaf58469d760502864fbb6f575b6505dd8334`。[公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.3) · [发行归档](../../openspec/changes/archive/2026-12-02-publish-r5-aspnetcore-app-view-release/tasks.md) · [固定主仓提交](https://github.com/dusdong/du.aspnetboilerplate/commit/791a6d46ff82c5de304ff132a396f456f82fd998)

发行后的 OpenSpec 同步与归档进入主仓提交 `71dd590ad888c453f87bdc53d234864e897ff4eb`，该提交的维护工具 Python 回归通过。`v10.5.3` 仍指向上述发行提交。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/71dd590ad888c453f87bdc53d234864e897ff4eb) · [归档提交 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46835736554)

新发 [Du.Abp.AspNetCore 10.5.2](https://www.nuget.org/packages/Du.Abp.AspNetCore/10.5.2)，签后主包 SHA-256 为 `5f252be5452f7e20a416c29d5b52556b87077cea5f276b8b24686b1ab44681d1`。新主包和符号归档分别受理，主包仓库验签与全部冻结成员通过核对，两个目标的公开 PDB 均匹配相应签后 DLL 的调试标识和冻结 PDB 字节。十二个沿用包逐件核对签后身份。两份暂存归档已移除，公开 Release 的唯一校验附件为 `R5-APP-VIEW-PACKAGE-CHECKSUMS.json`，匿名下载字节的 SHA-256 为 `f9d7ec13ade1b74d8463b6d179b304c30040507da176258860b5d06948d566e4`。正文、tag、目标和附件字节均已匿名复核。[公开校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json)

本批两个目标最早的常规小写 GUID 请求均返回 HTTP 404。`net9.0` 随后在该目标的同一路径首次成功读回，`net10.0` 当时在其常规路径仍返回 HTTP 404。在同一 NuGet 官方符号服务保留相同调试校验头，对 `net10.0` 分别只改用大写 GUID、只采用 DLL 中的原始 PDB 文件名大小写，两种请求均返回 HTTP 200，所得字节一致并通过签后 DLL 与冻结 PDB 的核验。附件记录了实际通过的 `net10.0` 大写 GUID 路径。常规发行入口随后复跑退出 0，复用了两个目标已核验且摘要一致的文件。这是本批当时的请求观测，独立复核以附件登记的路径和实际下载实物为准。

独立复核时，先对照上文摘要核验公开附件。用 `packages["Du.Abp.AspNetCore"]` 的 `publicUrl` 下载主包，对照 `downloadSha256`，再用 `dotnet nuget verify --verbosity detailed <NUPKG>` 验证 nuget.org 仓库签名。将占位符替换为主包文件路径，并与同一条目的 `signature` 对照签名来源和证书。逐项读取 `packages["Du.Abp.AspNetCore"].symbols["net9.0"]` 和 `packages["Du.Abp.AspNetCore"].symbols["net10.0"]`，从已验签的主包提取各自的 `dllAsset`，核对 `dllSha256`。

按各目标的 `publicUrl` 原样请求 PDB，跟随下载重定向并将 `debug.checksum` 的完整值作为 `SymbolChecksum` 请求头。对 `net10.0` 同时发送 `SymbolChecksumValidationSupported: 1`。将下载字节的 SHA-256 与 `publicPdbSha256` 比对。从主仓根目录用 `dotnet run --project eng/r4-inspection/InspectDll.csproj -- --symbol <DLL> <PDB>` 核对 Portable PDB 与签后 DLL，将占位符替换为同一目标的文件路径，并将输出的文件名、GUID、Stamp、Age 和调试校验和与 `debug` 对账。两个目标都通过方可登记本批符号复核通过。[检查器入口](../../eng/r4-inspection/InspectDll.csproj) · [调试标识与 PDB 校验实现](../../eng/r4-inspection/Program.cs)

发布者用四组独立空缓存仅从 nuget.org 构建两代 Host 和 Migrator，分别核对 13／10 个维护包。两个 Host 实载各自目标的冻结 DLL。两个 Migrator 的包图、输出和进程均无三个 Web 组件。隔离 SQL Server 与冻结 Angular 实跑空库新装、两代同库升级、正常视图及业务。两代默认视图均为 HTTP 404 且未选取或渲染；受控启用时，允许目录内 HTTP 200 并各选取、渲染一次，范围外为 HTTP 404 且未选取或渲染。两条路径共完成三次迁移、三次 Swagger HTTP 200、三次 `Default` 浏览器会话和四次 `Pages.Users` 授权关键词查询。升级前后两份恢复介质均实恢复并成功对账。

独立消费者按提交 `791a6d46ff82c5de304ff132a396f456f82fd998` 的固定指南，用独立空缓存、nuget.org 与固定模板从空库迁移，核对两入口签后包图和 Release 资产。Migrator 退出 0，SQL 库有 30 条迁移记录，Swagger HTTP 200。指南文件 SHA-256 为 `60d6f8192b2257fa055bd243d8566a82e2e5f603e45014a52db8a7a16645ce87`。[实际验收的公开固定指南](https://github.com/dusdong/du.aspnetboilerplate/blob/791a6d46ff82c5de304ff132a396f456f82fd998/docs/maintenance/r5-public-install.md#应用视图保护单包安装草案)

本批实测为 macOS 27.2.1 ARM64、SDK 10.0.404、SQL Server 2022 Developer 16.0.4236.2、Angular 19.2.1 固定产物和 Chrome 158.0.8127.89。两代 .NET 与 ASP.NET Core 共享运行时为 9.0.10 和 10.0.15，SQL Server Provider 为 9.0.5 和 10.0.15。`net9.0` 用于存量兼容性与接续验证。微软已于 2026-11-10 结束 .NET 9 支持。先前本地待发阶段分别在恢复点 `7c9dd1a0-34f8-4b2e-9110-3f201fce2d86` 和 `ba3cfb66-84e1-4115-a2c8-b6d894f37ee2` 同库回退至公开 R4 和 R5 映射补丁组合。两个回退宿主均在接收请求前启用宿主保护，并在新登录会话查回两个候选阶段的业务记录。[.NET 支持周期](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [本地实测回退](r5-app-view-protection.md#正式候选的本地消费验收)

## Webhook 10.5.4 公开发行与运行验收

`v10.5.4` 于 2026-12-03 12:58:24（北京时间）公开，包含 #7221 的默认 Webhook 出站防护并沿用 #7223 的宿主视图保护。附注标签对象为 `d8334a3b5edc218e45e0f7918c02ba7b0e680709`，解引用至发行提交 `777277030de32d2de02d9d71642cc1b8c957fc31`，框架生产提交为 `4ee958b9`。同一 Release 在公开前移除十件暂存归档，公开后按标签匿名读回正文和唯一上传的校验附件。附件为 77,898 字节，SHA-256 为 `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68`。逐件比对两份源码主包、六份派生主包、五份沿用主包的签后内容，并按实际 DLL 调试身份取得两份同版符号归档对应的四份 PDB 和六份派生包使用的公开 PDB。[公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [公开校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.4/R5-WEBHOOK-PACKAGE-CHECKSUMS.json) · [逐包签后证据](r5-webhook-public-evidence/README.md) · [发行任务 22/22](../../openspec/changes/archive/2026-12-03-publish-r5-webhook-outbound-release/tasks.md)

发行与样例采用的规范同步、归档及文档收尾随主仓 `main` 的 `57781671ab46c5610ecf0049b5230310763e4ab1` 交付。该提交的推送触发维护工具 Python 回归，作业实际检出该提交，CONF-01 49/49、全套 405/405，零失败、错误和跳过，退出 `0`。[主仓收尾提交](https://github.com/dusdong/du.aspnetboilerplate/commit/57781671ab46c5610ecf0049b5230310763e4ab1) · [收尾 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47041683785/job/144031316082) · [收尾版订阅运行验收](https://github.com/dusdong/du.aspnetboilerplate/blob/57781671ab46c5610ecf0049b5230310763e4ab1/docs/maintenance/r5-public-install.md#订阅运行验收)

| 公开消费路径 | 实际结果 |
| --- | --- |
| 固定模板两代四入口 | macOS ARM64 上用 .NET 和 ASP.NET Core `9.0.10`、`10.0.15` 及 SQL Server Developer `16.0.4236.2`。两个 Web.Host 各核对 8 个新包和 5 个沿用包，两个 Migrator 各核对 6 个新包和 4 个沿用包。空库新装和 `net9.0 → net10.0` 同库接续均核对迁移、租户登录、授权查询、正常视图和现有数据。 |
| 两代核心单包与两代固定模板默认发送 | 核心单包在 Linux ARM64 的 .NET `9.0.23`、`10.0.12` 验证 `DefaultWebhookSender`，固定模板验证 `AspNetCoreWebhookSender` 及 `WebhookSenderHttpClient`。四组均实测允许端独立收件 1、原正文签名正确、拒绝端收件 0。 |
| 独立 `net10.0` 新装 | 在 macOS ARM64 用固定指南及模板、两个空缓存和专用 SQL Server 新库复验。Migrator 退出 `0`，记录 30 条迁移，Web.Host Swagger 返回 HTTP 200。 |
| 同批受保护回退 | 升级前后两个恢复点均实际还原并可读。使用升级后恢复点切回已验签的 `v10.5.3`，承接事件前分别验证宿主视图保护和独立出站控制。读回两条新用户数据与四条通知尝试，复验允许端 1、拒绝端 0、原正文验签通过和待处理任务 0。 |

新装使用 `net10.0`。`net9.0` 仅用于存量兼容和迁移接续验证，微软于 2026-11-10 结束支持。固定安装指南的实跑提交为 `cfb78d3f6dda8b209ad1f86193cfabb06c227a0f`，模板消费对象为 `2e9536872673a7ff1986a19e798c51684d16afe5`。免费模板用户可从模板仓文档进入固定指南。[固定安装指南](https://github.com/dusdong/du.aspnetboilerplate/blob/cfb78d3f6dda8b209ad1f86193cfabb06c227a0f/docs/maintenance/r5-public-install.md#webhook-出站保护安装) · [免费模板文档入口](https://github.com/dusdong/module-zero-core-template/blob/91dffff659ce485207874b7f74af7e726d79d412/README.md#documentation) · [.NET 支持周期](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core#out-of-support-versions)

### 隔离租户订阅验收

验收使用同批签后包及固定模板，Linux ARM64 容器实载 .NET 和 ASP.NET Core `10.0.12`。针对自有隔离租户，在正常订阅管理和事件发布路径中核对实际发送器、按事件和订阅区分的发送尝试、独立收件与任务终态。

| 场景 | 接收端和任务读回 |
| --- | --- |
| 正常首送 | 允许端收件 1，原正文签名有效。拒绝端收件 0，发送端有策略拒绝记录，待处理任务 0。 |
| 首次 HTTP 503 后重试 | 同一订阅实际尝试两次，约 60 秒后返回 HTTP 200。两次原正文签名均有效，最终成功 1 次，待处理任务 0。 |
| 停用后发布新事件 | 原订阅新尝试、任务和收件均为 0。保持启用的同类对照订阅收件 1，签名有效。 |

回退采用上表同批实测回执并复核两份恢复介质。订阅配置、恢复点、按事件对账等原件留在维护方受控位置。定制发送器、代理与现场采用由相应应用和出口责任方实证。该轮实测覆盖隔离条件下的固定模板默认传输，生产部署、其他 Provider 与 Windows 和 Linux 扩展原生应用验证另行验收。[当前订阅运行验收](r5-public-install.md#订阅运行验收) · [定制传输与回退责任](r5-webhook-stable-handoff.md#定制客户端代理与内网订阅)

Samples `84181428` 已完成独立公开源复跑，拦截原版和维护入口各通过十例，双库首迁分别通过 29 条与 1 条迁移，分库写入、新上下文读回及同库重跑通过。后续 SimpleTaskSystem 的公开指南复跑与维护审查已随主仓 `9fd75f6` 归档。[Samples 实测与复跑](../validation/samples.md#r5-webhook-1054-样例采用) · [样例采用任务 10/10](../../openspec/changes/archive/2026-12-03-adopt-r5-webhook-packages-in-samples/tasks.md) · [当前维护审查续查起点](r5-public-patch-review.md#签后映射事件各来源的下轮检查点)

## AutoMapper #4604 独立引擎公开发行

`Du.AutoMapper 14.0.2` 已通过 nuget.org 签后验签、官方 PDB 核对和仅使用 nuget.org 的三段消费与旧闭包回退。主仓标签 `v10.5.5` 指向协调提交 `dbde3ccc`，公开 Release 的正文及三件附件已匿名核验。发行材料准备 4/4、正式发行 8/8 已同步规范并本地归档，归档已随主仓 `f2b01620` 交付。[公开 Release 回执](r5-mapper-4604-public-handoff.md#公开-release-回执) · [稳定归档待发交接](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) · [公开发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)

### 归档交付与同提交 CI

2026-12-06 01:08 UTC，主仓 `main` 从标签 `v10.5.5` 解引用的协调提交 `dbde3ccc2438bc69be512fc902fd2c501db20feb` 快进至归档提交 `f2b016207aa3fe8238bbdae72909de39fce4e919`。该提交交付 48 个路径（26 个新增、12 个修改、10 个删除），AutoMapper gitlink 为生产提交 `c83883c944a898cbaca4a86f1da5a9312dbadddf`。完整框架的 GitHub Latest 保留为 `v10.5.4`。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/f2b016207aa3fe8238bbdae72909de39fce4e919) · [独立引擎发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5)

归档提交的两项推送 CI 均首轮通过。维护工具 Python 全套 418/418，包含 CONF-01 的 49 项。R5 匿名回归 54/54。R0 的同提交复跑属于较早的协调提交 `dbde3ccc`。[维护工具 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47591524928) · [R5 匿名回归 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47591524871) · [协调提交的 R0 回执](r0-coordinator-ci-2026-12-05.md#同提交托管复跑)
