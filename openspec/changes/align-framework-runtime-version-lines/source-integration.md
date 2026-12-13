# 经典仓 10.6 源码整合回执

2026-12-13，主仓基线 `a2d5d547`。经典仓从 gitlink 及远端 dev 的 `161aa6d1e7571c53e266f5e023b75fd26cf33ceb` 前进一个[提交](https://github.com/dusdong/aspnetboilerplate/commit/d557e85701b4570b96ac25cd262fb4a79ea5beb9) `d557e85701b4570b96ac25cd262fb4a79ea5beb9`，树 `a9190553243f3e533fb2c09b1d4420afa3bb986c`。仅迁入 `42f4ecca..1d0df7d3` 的六个制包及说明文件，与旧候选对应文件逐件一致。两处独立文档差异的 diff 摘要未变。首次推送时 zsh 展开 refspec 出错（退出 1），改用明确变量边界后单独推送新分支 `codex/10-6-integrated-preview` 成功，按 .gitmodules URL 执行 `git ls-remote` 核实分支与 dev。[草稿 PR #4](https://github.com/dusdong/aspnetboilerplate/pull/4) 向 dev 提交，未合并。此步未更新主仓 gitlink 或发包。

[草稿 PR 的后续合并与取件](zero-integration.md#41-后的源码取件)。

## macOS ARM64

按[构建说明](https://github.com/dusdong/aspnetboilerplate/blob/d557e85701b4570b96ac25cd262fb4a79ea5beb9/doc/next-major-build.md)在该提交的 `git archive` 导出目录执行，沿用本机 NuGet 缓存。SDK 10.0.405，两套共享运行时均有 10.0.16。默认布局还原、Release 构建均退出 0。整解构建有 236 条警告，含无 Git 元数据导致的 Source Link 警告，包符号另验。`python3 -B -m unittest discover -s nupkg/tests` 11 项通过。

整解首轮退出 1，1745 通过、7 跳过，唯一失败为 FileSystemBlobContainer 的 `Should_Delete_Saved_Blobs("test-blob-1.txt")`，FakeServiceProvider 解析 IServiceScopeFactory 时抛出 ComponentNotFoundException。该测试替身使用静态容器，未证实根因。相同构建按 `FullyQualifiedName~Should_Delete_Saved_Blobs` 在文件系统项目复测 3/3，再跑原整解命令退出 0，1746 通过、7 跳过，仅上述结果改变。未修改测试或禁用并发。

另跑 Module Zero 的 BatchUpdate 定向 4/4，覆盖过滤开关、租户范围、条件更新及工作单元 CompleteAsync。EF Core 的 Repository_Filtering 与 SoftDeleteValueConverter 用例通过。解外 `Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore` 还原、Release 构建均退出 0，assets 确认经 Abp.ZeroCore.EntityFrameworkCore 引到 net10.0 的 Abp.EntityFrameworkCore。可观测性工程使用独立包引用，未计入该闭包。

## Windows x64 与两端对账

[build-and-test.yml 第 49044182147 次运行，尝试 1](https://github.com/dusdong/aspnetboilerplate/actions/runs/49044182147) 的 build 作业及各步骤成功。用 `gh run download 49044182147 -n windows-release-1` 取回工件。input.log 的 PR head 为上列提交，实际检出 `953f7c368f82478accfaed5995eb46d6e26ae453` 与远端 refs/pull/4/merge 一致，树与 PR head 相同。SDK、共享运行时与本机一致。还原、Release 构建及测试成功，构建 231 条警告。还原含 NU1901 至 NU1903，包括 AutoMapper 14.0.0 等既有依赖，未做依赖升级或发行安全判定。

五核心均只求值到 net10.0。两端 DLL SHA-256 如下。Git 元数据、平台与路径条件不同，未证明二进制可复现性。

| 项目 | macOS ARM64 | Windows x64 |
| --- | --- | --- |
| Abp | `6A5E9E6F7F57CDCE3550EF2FCF5A91503374CF0C7EFA7F5E033032410EE798F4` | `7EAC31E2A79152CFD43FE38E40295F81D56740032DBDBAA73B72E14E1180BD98` |
| Abp.AspNetCore | `F4557ADF2D0080637DE66E3161140E50C5A496DC2422BF80059A7153918CFD3B` | `95C7EC08A1AE70EF5838ACBEA3AB965383D390EF2AD572A77C8BBDE41A867775` |
| Abp.EntityFramework.Common | `3EECB12D696842BC2C0AA9316491109F5AB1CF8A2E8970C1A05A4991D2B05F21` | `7BCE74AF2900D685BE4CA165B14E094FF5BEDD5803B0EECBD9CD70920B649684` |
| Abp.EntityFrameworkCore | `E8D735582713D46D55682E16D6FFE1B925F3B35A78082416C6FC43A8ABADA89F` | `99D9D49F8E1D4E8923C598B07E8E9D42FBF2B65EB0A703FADF5CD5FCDAC1291F` |
| Abp.Web.Common | `98147980BCC70AEB5DD4788D0A39EDA6BB44146E75935B614419D91B71C181B0` | `1E06541FBFE23D2341FDF17C2F2B6A9A881278FADDE6610172CB3919B41667F9` |

逐项目比较 UnitTestResult 的完整名称、参数、出现次数及结果，Windows 与 macOS 重跑一致，1746 通过、0 失败、7 跳过。下表按项目目录列出两端共同结果。核心跳过 Castle Unicode 注册及本地化资源 #1995，Demo 跳过五个不支持 System.Text.Json 的 OData 用例。MailKit 的四个 Fact 均已注释，两端均无用例。

| 项目 | 通过 | 跳过 |
| --- | ---: | ---: |
| Abp.AspNetCore.Tests | 171 | 0 |
| Abp.AutoMapper.Tests | 16 | 0 |
| Abp.BlobStoring.Azure.Tests | 8 | 0 |
| Abp.BlobStoring.FileSystem.Tests | 24 | 0 |
| Abp.BlobStoring.Tests | 9 | 0 |
| Abp.Castle.Log4Net.Tests | 1 | 0 |
| Abp.Dapper.Tests | 13 | 0 |
| Abp.EntityFrameworkCore.Dapper.Tests | 18 | 0 |
| Abp.EntityFrameworkCore.Tests | 85 | 0 |
| Abp.MemoryDb.Tests | 2 | 0 |
| Abp.Quartz.Tests | 1 | 0 |
| Abp.RedisCache.Tests | 8 | 0 |
| Abp.TestBase.Tests | 18 | 0 |
| Abp.Tests | 1121 | 2 |
| Abp.Web.Common.Tests | 15 | 0 |
| Abp.ZeroCore.Tests | 168 | 0 |
| AbpAspNetCoreDemo.Tests | 68 | 5 |
| Abp.MailKit.Tests | 0 | 0 |

本机证据位于主仓 `.git/align-10.6.kO2GBz6O/source/`。见 commands.log、test.sh、retry.sh、check.py、first/、target/、local/、windows/、final.json 及 compare.log。已核对并保留 TRX 和日志，清理本轮约 1.3 GiB 导出副本，卷剩余约 10 GiB。经典仓维持 detached HEAD，未创建工作树。本次未跑 Linux、Windows 独立解外构建或独立过滤命令，Windows 的四项 BatchUpdate 由整解覆盖。
