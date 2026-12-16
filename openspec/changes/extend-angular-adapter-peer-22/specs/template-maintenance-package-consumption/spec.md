# Spec Delta

## ADDED Requirements

### Requirement: Angular 21 与 22 可分别从同一经典适配器候选构建

维护者 SHALL 以适配器原 Angular 21 根锁冻结安装、执行组件回归并从 production 的 partial 输出制作一份本地候选。保留 `abp-ng2-module 13.0.0` 的经典导出及运行依赖，common 和 core 的 peer 均接受 21 和 22。

#### Scenario: 两代独立应用从同一实包生产构建

- **WHEN** 两个干净的应用分别使用锁定的 Angular 21 和 22 工具链，严格校验 peer 并冻结安装同一份本地 tarball
- **THEN** 两侧安装文件匹配记录的归档，能从包根引用经典模块、服务和 HTTP 拦截器并完成生产构建，构建统计确认候选 FESM 参与浏览器脚本输出
- **AND** 验收记录输入源码、锁、工具、包摘要和逐侧结果，将消费结论限定于实测组合

#### Scenario: 同名包误用或任一侧失败

- **WHEN** 实装来自公开同名包、摘要不符、跳过 peer 检查或某一侧缺少成功构建及来源证据
- **THEN** 保留各侧结果并标明受阻阶段，不能判定双版本消费通过
