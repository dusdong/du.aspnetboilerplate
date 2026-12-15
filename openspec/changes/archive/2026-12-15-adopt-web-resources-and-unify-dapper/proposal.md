## Why

现有 Web Resources 发行元数据未由仓库指针固定。经典 Dapper 的独立试制开关仍能产生与新线重名的包。

## What Changes

- 以 abp-web-resources 路径接入 dusdong/bower-abp-resources，和经典仓共同提供可核验的 npm 本地制包输入。
- 将业务仓储、独立映射、SQL 辅助代码及两组消费者移入经典仓，替换原有实现。10.6 由经典仓统一提供 Du.Abp.Dapper 和 Du.DapperExtensions。
- 独立维护历史复验，未变更旧候选和已发布包。

## Capabilities

### Modified Capabilities

- abpcore-module-ownership
- maintenance-release-review

## Impact

发行仓及经典仓、公开递归检出与前端包消费者。交付 Git 源码与固定指针，NuGet 和 npm 候选仅在本地验收。
