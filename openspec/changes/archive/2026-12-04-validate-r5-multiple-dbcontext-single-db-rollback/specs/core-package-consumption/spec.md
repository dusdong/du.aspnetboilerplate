# Spec Delta

## ADDED Requirements

### Requirement: R5 双库样例可逐库验证单个工作单元的提交与异常回滚

公开 R5 样例 SHALL 在两个独立 SQL Server 测试库中分别验证普通仓储的单库事务。每个场景使用独立工作单元和本轮唯一的业务标记。回滚验收 SHALL 同时取得抛错前的事务内 SQL 读数、预期异常和工作单元释放后的独立 SQL 读数。缺失任一必需观察或数据库身份不符时，验收 SHALL 报告失败。

#### Scenario: Default 正常提交 Person

- **WHEN** 普通 Person 仓储在仅使用 Default 的事务工作单元内插入带成功标记的 Person 并正常完成
- **THEN** 工作单元释放后，独立连接核对实际库为 Default 对应的数据库，并从 Persons 读到唯一一条 ID 与成功标记均匹配的记录

#### Scenario: Default 在 Person 写入后发生异常

- **WHEN** 普通 Person 仓储在新的单库事务中写入另一标记，同一事务的 SQL 在 Default 的 Persons 中读到该 ID 与标记，随后在完成工作单元前抛出预期异常
- **THEN** 异常退出并释放该工作单元后，独立连接在同一目标库查得异常标记为零条，上一场景的成功记录仍按原 ID 和标记唯一可读

#### Scenario: Second 正常提交 Course

- **WHEN** 普通 Course 仓储在仅使用 Second 的事务工作单元内插入带成功标记的 Course 并正常完成
- **THEN** 工作单元释放后，独立连接核对实际库为 Second 对应的数据库，并从 Courses 读到唯一一条 ID 与成功标记均匹配的记录

#### Scenario: Second 在 Course 写入后发生异常

- **WHEN** 普通 Course 仓储在新的单库事务中写入另一标记，同一事务的 SQL 在 Second 的 Courses 中读到该 ID 与标记，随后在完成工作单元前抛出预期异常
- **THEN** 异常退出并释放该工作单元后，独立连接在同一目标库查得异常标记为零条，先前的 Course 成功记录仍按原 ID 和标记唯一可读
