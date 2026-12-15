# Tasks

- [x] 1. 核对来源、程序集和现有批次，新增[独立制包入口](../../../../aspnetboilerplate/nupkg/README.test-support.md)及输入拒绝回归。
- [x] 2. 以经典仓 `7f0e896ee` 的生产源码和工作树工具制备两对主包、符号包，核精确边、程序集及 API。两次严格 ApiCompat 通过。
- [x] 3. 从独立空缓存运行[纯包测试](../../../../aspnetboilerplate/test/Unified.TestSupport.PackageConsumer/Program.cs)，核 30 件依赖、四份实载、测试会话及直接和作用域两种释放。再分别单独安装，两份还原图 29 件与 28 件均通过来源和字节核对，作业激活及测试会话分别通过。
- [x] 4. 记录[交接结果及未验项](../../../../docs/maintenance/unified-framework-source.md#经典-hangfire-与-testbase-的独立候选)，发行仓全量严格校验 23/23，检查工作树。

## 本地验证

- 在经典仓执行 `python3 -B -m unittest discover -s nupkg/tests -p 'test_*.py' -v`，52 项通过。初次新增用例错误地按包 ID 匹配工程名诊断，修正断言后复验通过。
- 缺少基础包、同号换件、第三方离线源缺失及基础清单摘要漂移均返回 1，未生成成功清单。生产输入和交接摘要见上述记录。未执行产品接入或真实队列验证，未发行包。
