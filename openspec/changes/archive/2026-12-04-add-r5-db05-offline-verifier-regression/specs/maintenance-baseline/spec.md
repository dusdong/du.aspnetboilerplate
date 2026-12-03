# Spec Delta

## ADDED Requirements

### Requirement: 普通 Samples 克隆可离线复验 DB-05 的回执判定

维护者 SHALL 能在只有 Samples 跟踪文件和 Python 标准库的环境中从文档入口运行四个用例。测试 SHALL 调用 SQL 实跑所用的同一核验逻辑，并在任一判定偏离预期时以非零状态结束。离线结果登记为核验器回归，现场事务结果引用独立 SQL 记录。

#### Scenario: 有效回执返回四个场景

- **WHEN** 输入有效的 Person、Course 探针事件及两库构造快照
- **THEN** 核验结果包含两库各自的成功与回滚，成功行的终读数为一，回滚行的事务内读数为一、终读数为零

#### Scenario: 缺失 Course 的事务内观测

- **WHEN** 在有效输入中仅删除 Course 的事务内观测
- **THEN** 核验器拒绝该输入，诊断定位到 Second/Course 的该观测，实际条数为零

#### Scenario: 重复 Course 的事务内观测

- **WHEN** 在有效输入中仅重复一次 Course 的事务内观测
- **THEN** 核验器拒绝该输入，诊断定位到 Second/Course 的该观测，实际条数为二

#### Scenario: Course 的事务内观测指向错误数据库

- **WHEN** 仅将 Course 事务内观测的库名从 Second 的实际库名改为 Default 的实际库名，两库终态快照保持有效
- **THEN** 核验器因事务内观测的目标库与 Second 不符拒绝该输入，诊断可区分预期库和实际库
