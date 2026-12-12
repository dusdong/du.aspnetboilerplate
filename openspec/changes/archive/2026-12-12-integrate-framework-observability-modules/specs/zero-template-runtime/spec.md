# Spec Delta

## ADDED Requirements

### Requirement: 真实模板请求可跨信号核对

本机开发源码、隔离源码和隔离 Du 的 Web.Host SHALL 分别在本轮 Dashboard 提供结构化日志、追踪和低基数指标。编排导出 MUST 限于本轮认证的回环接收端。

#### Scenario: 登录和授权查询各自关联

- **WHEN** 每种模式完成七步 API，分别查看登录和授权查询
- **THEN** 每个请求的结构化日志与服务端跨度共享该请求的 TraceId，实际 SQL 子跨度可沿父链回到该请求，业务指标相对请求前增加，单独健康轮询不计入业务量

#### Scenario: 错误目标

- **WHEN** 目标非本轮回环、缺认证或与独立导出设置冲突
- **THEN** 拒绝启动该导出配置，不向备用地址发送，不把资源健康当作遥测验收成功

### Requirement: 模板可切回原日志路径

模板 SHALL 支持在启动前显式切回 Log4Net，保留独立发布与调试能力。

#### Scenario: 回退后运行

- **WHEN** 切回原日志路径并关闭导出，在无 Aspire 环境运行
- **THEN** 同一宿主只写原日志文件，迁移与七步 API 通过，无 Dashboard 依赖
