## Context

10.6 固定 .NET 10 和经典框架。历史发行及恢复指针保持原样，消费方按实际使用的映射入口更新 NuGet 引用。

## Decisions

使用第七个公开子模块固定 npm 分发元数据和 LICENSE，路径沿用 npm 名，来源保持已登记的 GitHub fork。首个分发提交为 8084a3756221b966693d17458faca7f8e8ebdcd0。脚本从两份 gitlink 指定的提交取件。资源正文只用经典仓 src/Abp.Web.Resources/Abp/Framework，避免历史分发副本覆盖实现。不运行旧 Gulp、发布或推送步骤。

经典仓 src/Abp.Dapper 直接替换为业务实现，src/DapperExtensions 单独制包。保留 Abp.Dapper_Extensions 的公开入口和过滤器签名，经典映射转入独立引擎。仓储只传递映射运行时资产，避免全局命名空间遮蔽原静态类。使用独立映射 API 的项目直接引用两个包。保留原提交供历史回归。包依赖固定为同批 Du.Abp、Du.Abp.Extension 和 Du.DapperExtensions。默认源码构建可还原 Abp.Extension，制包仍需显式选择并核对版本。业务仓储的 API 以实际调用验收，保留 Abp.Dapper.dll 和命名空间不意味着可任意更换实现。

## Risks / Trade-offs

新旧同名程序集不能混用。历史恢复须连同工具、指针及包源整批切回。匿名源码交接只覆盖公开组件。本轮交付 Git 提交，保留历史检出，未向包源发布。
