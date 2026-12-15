# 10.6 Dapper 与 Web Resources

2026-12-15，发行仓将[经典框架](https://github.com/dusdong/aspnetboilerplate/commit/6a779a1c75a65e007abe611064e2d3b1bbcf23f5)固定在 `6a779a1c75a65e007abe611064e2d3b1bbcf23f5`，新增第七个公开子模块 [abp-web-resources](https://github.com/dusdong/bower-abp-resources/tree/8084a3756221b966693d17458faca7f8e8ebdcd0)。本次交付 Git 源码。以下 NuGet 和 npm 结果来自本地候选，线上版本未变。

## 仓储和映射

以 `527c2453f740bda76df9d253248af20c92315b44` 为原经典基线。按[经典仓说明](../../aspnetboilerplate/src/Abp.Dapper/README.md)编译或制包。用 `Du.Abp.Dapper` 替换原包，继续使用 `Abp.Dapper.dll` 和 `Abp.Dapper` 命名空间。保留 `Abp.Dapper_Extensions` 经典映射接口。直接使用独立映射 API 时，另引同批 `Du.DapperExtensions`。本轮两包版本为 `0.2.0-preview.business.20261215.7`。

| 验证 | 结果 |
| --- | --- |
| macOS 上的 .NET 10 默认源码构建 | Release 构建覆盖解决方案 63 个项目，101 条警告，0 个错误。默认编译包含分页扩展，统一制包仍校验版本 |
| 经典源码与 EF 集成 | 两个原测试目录共 35 份受控文件未改。默认和统一模式各通过 13 项仓储测试及 18 项 EF Core 集成测试 |
| 经典二进制 | 原测试程序集加载候选包解出的实现，分别通过 13 和 18 项。ApiCompat 含参数名对照未发现经典公开 API 中断 |
| 独立实包消费 | 19 项回归通过。隔离 SQL Server 2022 验证标识列异常恢复、动态表、数组、分页、存储过程和回滚 |
| 限制 | 未实测 Oracle。自行实现非经典接口或过滤器的项目需核对返回类型和抽象成员，重编并验证 |

## 浏览器资源

在发行仓根按[分发维护登记](../compatibility/angular-ecosystem.md#web-resources-分发维护登记)制备。分发提交 `8084a3756221b966693d17458faca7f8e8ebdcd0` 提供清单和许可，经典仓提供 40 份脚本、声明及资源。脚本验证登记源、实际检出与索引中的两个 gitlink。

`abp-web-resources-6.1.0.tgz` 的 SHA-256 为 `3f914bed1b67d3febc2582bb346c13c8bd127883aae8f17272736e0a7a3fe763`。重复制备结果相同。离线安装并逐项比较 42 份文件，全部一致。资源脚本的三项测试通过。下游定制脚本、租户 Cookie 和浏览器行为须按应用另验。

[实施记录](../../openspec/changes/archive/2026-12-15-adopt-web-resources-and-unify-dapper/tasks.md) · [组件归属](../../openspec/specs/abpcore-module-ownership/spec.md) · [交付规范](../../openspec/specs/maintenance-release-review/spec.md)
