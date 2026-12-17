# Design

## Context

[兼容指南](../../../../docs/compatibility/angular-ecosystem.md)区分三组输入。Angular 19 模板固定适配器 `12.1.0`，上游 `13.0.0` 的 peer 仅接受 21，维护仓 `9706fd327` 已纳入本地候选的 peer 变更，沿用 `13.0.0` 并扩展到 22。[既有变更](../2026-12-17-extend-angular-adapter-peer-22/proposal.md)只约束本地候选。现有 [NuGet 公开发行规范](../../../specs/public-package-release/spec.md)包含符号包和框架批次要求，npm 采用单独的 `npm-package-release` 能力。

## Goals / Non-Goals

- 目标是让维护者从公开检出制备候选，使用者能通过精确包身份消费并验证。首批只发适配器，保留原 TypeScript 导出与经典全局资源契约。
- 不统一三个仓的工具链，不改 Angular 19 封存包或历史验收，不迁移免费模板，不改变 .NET 或资源版本。历史认证续期、错误恢复工作各自保留结论。

## Decisions

### 1. 开发根、生产库与发行记录分开

适配器仓库仍公开。仅在[构建工程根清单](../../../../abp-ng2-module/package.json)设置 `private: true` 并移除直接发布脚本。[生产库清单](../../../../abp-ng2-module/projects/abp-ng2-module/package.json)声明确认后的 scope、版本、维护仓、问题入口和运行依赖，保留原作者并核对完整许可。对照上游 `13.0.0` 的声明和公开导出，核对 README、源码映射及归档文件范围。发行仓根据固定 gitlink 汇集结果。一次制包之后，验收、交接与上传均以同一归档摘要为准。

沿用 13 系兼容预期，首个正式目标为 `@du-abp/abp-ng2-module@13.1.0`。原名用于消费者别名。将来若移除 Angular 21 或公开导出，再评估主版本升级。scope 的核实结果、发布前检查项和兼容矩阵见[发行准备指南](../../../../docs/maintenance/npm-package-release.md)。

### 2. 以较低 Angular 版本生产 partial 库

保持组件 Yarn Classic 锁、Angular 21.2.4、TypeScript 5.9.3 与 ng-packagr 21.2.0 作为生产起点。对照 `tslib ^2.8.1` 及源码对 `rxjs` 和 `rxjs/operators` 的直接导入，由应用提供 RxJS 并显式约束可用 peer。验证声明中 `abp.*` 类型的来源，避免将运行脚本捆进库。应用各自提供 Angular、资源声明和全局脚本。

将 Angular 21 起点与编译器对齐。分别验证 21.2.4、22.0.0 和 22.3.3。保持两代应用各自的 TypeScript、构建器及消费锁。已有 22.3.3 夹具的可选 WASM 依赖覆盖只在原组合复用。旧版编译结果不能证明新包可运行。

### 3. 分开验证包内行为与包名迁移

- 从包根导入并真正启用 `AbpHttpInterceptor`。分别观察正常响应、普通与 Blob 错误，以及单次请求在无刷新服务、成功、返回 `false` 和报错时的调用结果。记录是否完成、错误种类和重发次数。计时截止单列为未完成。历史 Angular 19 的并发续期与跨轮回执不从本批推断。
- 新应用直接引用全名。另建保留旧导入的消费者，在隔离 registry 以真实 `npm:` 解析，加入声明旧名 peer 的最小消费库。核对包身份和服务类引用，不同时安装两个入口。生产入口从 `exports` 解析，评估 `lib.flatModuleFile` 保留旧文件名的收益，避免把构建工具默认命名当成公共 API。
- 公开测试用例与说明仅使用可公开的输入。实际接入方可在上传前核验相同归档，交接使用包身份、摘要和脱敏结论。通用验收可独立复跑。

### 4. 先验证最终版本，后公开

候选可另标预发布号。原名 peer `^13.0.0` 默认不接受 `13.1.0-rc.1`，因此正式归档按最终版本在隔离 registry 重验。`file:` 无法覆盖别名解析，公开 `next` 标签仍会产生公开版本。首发采用手动方式。复核实际发布权限和版本占用并取得具体授权后，由维护者向 npmjs 发布同一份已验归档，使用 `public` 和 `latest`。后续自动化可独立采用[通用发布指南](../../../../docs/maintenance/github-npm-publishing-guide.md)中的可信发布方案。

## Risks / Trade-offs

- [ng-packagr 21.2.0](https://github.com/ng-packagr/ng-packagr/blob/21.2.0/src/lib/ng-package/entry-point/entry-point.ts#L127-L155) 默认从包名派生 FESM 与声明文件名。沿用[现有配置](../../../../abp-ng2-module/projects/abp-ng2-module/ng-package.json)时，增加 scope 后文件名也会变化。按包入口检查实际输出和导出，增加错包、双副本、漏装声明和损坏文件的失败用例。
- 标签或安装缓存可能掩盖错误来源。固定版本、独立缓存、下载字节与运行证据分别核对。发布后如需修正，另发版本。
- 资源制包工具当前以同一常量表示子模块目录和旧包名。将来启用独立资源身份时再拆分两者，继续从两仓 Git 原字节制包。

## Migration Plan

1. 先交付适配器变更，确认登记源可取，再由发行仓固定 gitlink。核对 scope 后冻结实包和[验收输入](../../../../docs/maintenance/npm-package-release.md#候选交接清单)。
2. 同一归档完成两代验证、真实别名试装和代表性应用验收。未通过时保留旧组合，修订候选重新验证。
3. 获得具体发布授权后上传，回读并复跑公开源消费。上传与验证状态分别记录。回退以各消费者自己的已验版本、锁及必要归档为准，Angular 22 不能直接退到只声明 21 的上游包。
