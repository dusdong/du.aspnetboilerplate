# Design

## Context

模板以 Angular DI 注册 `AbpHttpInterceptor`。固定适配器在 `addAuthorizationHeaders` 中用区分大小写的 `Bearer ` 前缀识别已有值。遇到未匹配的头且存储中有令牌时，`HttpHeaders.set` 把认证头设为单个新 Bearer 值。下列矩阵据此给出预期，两个实际安装组合的输出待测。[模板启动入口](../../../../module-zero-core-template/angular/src/main.ts) · [固定适配器源码](../../../../abp-ng2-module/projects/abp-ng2-module/src/lib/interceptors/abpHttpInterceptor.ts)

历史 CONF-01 的公开 production 清单摘要为 `59203802dd274be9c00c041d1529238d72bd7ddc914a8f84224fbd84923bce37`，其 `admin` 筛选请求 `6684.250` 记录了实发 Bearer 和 HTTP 200。本轮使用模板 `870828ac` 已验收的公开 production，清单摘要为 `29548975f05bc9bb8b68a69b6d46fd39cba33618a183ba1ea0ec27db1afbbacd`。同一模板树的编辑取消回执记录了筛选结果和 `authMatchesSearch`，缺少该筛选请求实发非空 Bearer 的布尔观测。旧请求的头观测归属旧构建，当前构建的验收需要在本轮新请求上取得完整证据。[CONF-01 历史回执](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置) · [编辑取消回执](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#编辑用户重名后取消并重开) · [REALTIME-01 产物核对](../../../../docs/maintenance/r5-angular19-realtime-reconnect.md#现场结果)

## Goals / Non-Goals

两侧包级验收采用同一夹具、Angular 版本和成功响应，唯一改变的是安装来源。公开模板现场使用 macOS ARM64 Chrome for Testing、公开 R5 Host 和专用 SQL 库。本轮核对普通 GET 的 Bearer 规则，以及一个非 Bearer 方案的兼容边界。AUTH-02 的并发、401 和刷新有独立判据。

## Decisions

1. **通过 HttpClient 观察最后一个请求处理环节。** 复用 ERROR-01 的归档身份校验、真实包加载和 DI 注册方式，使用返回预期业务体的内存 `HttpBackend`。通过实装的 ABP 令牌接口写入或清空存储。每例独立准备和清除状态，S、C 及自定义头均为无认证能力的合成值，S 与 C 不同。[归档身份与构建](../../../../eng/r5_angular_user_error_fixture.py) · [既有 HttpClient 夹具](../../../../eng/r5_angular_user_error_fixture.ts)
2. **按六格逐例比对。** 每侧独立执行下表六格。在接收点读取 `Authorization` 的全部值，按该格要求核对缺失状态或唯一完整值，并核对只收到一次请求且调用方取得预期业务结果。报告分别登记预期和实测的值类别、数量、完整值相等性及判定。若实测符合预期的 `Bearer S` 替换，仍单列业务原头未保留的兼容偏差。每侧另对“S 存在、调用方未设头”移除拦截器运行一次，验证判定会检出 Bearer 缺失。

   | 调用方 `Authorization` | 存储为空的预期 | 存储含 S 的预期 |
   | --- | --- | --- |
   | 省略 | 缺失 | 唯一 `Bearer S` |
   | `Bearer C` | 唯一 `Bearer C` | 唯一 `Bearer C` |
   | `TestAuth fixture-custom` | 唯一完整原值 `TestAuth fixture-custom` | 唯一 `Bearer S` |

3. **在已验收的 production 上新做一次 Users 筛选。** 按编辑取消和 REALTIME-01 的准备流程核对公开前端、Host 与 Migrator，复用 CONF-01 的筛选关联和请求脱敏方法。先从专用库预读已授权的 `Default` 登录用户和过滤词唯一命中的目标，使用实际页面登录。从自动加载的列表请求中区分出本轮唯一一次主动筛选，以同一新请求 ID 对应浏览器实发的非空 Bearer 布尔读数和成功业务响应，再核对该响应的唯一结果与页面唯一行。用同一运行的 Session 核对登录租户和用户，用同一专用库读数核对筛选目标。回执只保留必要业务字段、请求标识、认证方案和布尔判定，真实凭据及 Cookie 值不入报告。[公开前端准备](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#复跑重名后取消) · [公开后端准备](../../../../docs/maintenance/r5-template-user-role-update-plan.md#复跑公开模板准备) · [CONF-01 列表判定](../../../../eng/r5_angular_anonymous_user_configuration.py)

## Risks / Trade-offs

- 两侧 npm 包的版本号相同。公开侧按冻结锁与公开归档完整性核对，双包侧按两份封存归档摘要核对，各自记录实际安装的适配器 FESM。
