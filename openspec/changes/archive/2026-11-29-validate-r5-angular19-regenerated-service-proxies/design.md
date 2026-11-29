# Design

## Context

固定模板的 `angular/nswag/refresh.bat` 调用本地 NSwag；配置指向开发机的 Swagger 地址，并把 TypeScript 写入 `src/shared/service-proxies/service-proxies.ts`。模板的注册模块和页面直接引用该文件。Yarn 锁和已提交文件头均指向 NSwag `14.2.0`。现有公开安装验收已核对 Swagger 版本，CONF-01 已验证提交中的代理能完成正常业务。两份记录给出了本轮可复用的后端和页面入口。[生成配置](../../../../module-zero-core-template/angular/nswag/service.config.nswag) · [锁文件](../../../../module-zero-core-template/angular/yarn.lock) · [代理注册](../../../../module-zero-core-template/angular/src/shared/service-proxies/service-proxy.module.ts) · [已提交代理](../../../../module-zero-core-template/angular/src/shared/service-proxies/service-proxies.ts)

## Goals / Non-Goals

验证消费者沿用模板工具刷新代理后，原有页面能完成租户登录和用户查询。两侧均使用公开 npm 组合，应用源码和生效构建配置以固定模板为准，候选唯一允许的差异是本轮生成的 TypeScript 文件。正式结果限于实跑的工具、平台和业务调用；本地双包组合继续使用其原有验收记录。

## Decisions

1. **从实际运行的后端取契约。** 沿公开模板准备入口固定 Web.Host、Migrator、包图和专用 SQL 库。保存本次 `GET /swagger/v1/swagger.json` 的原始字节、摘要和监听实例。检查 `POST /api/services/app/Account/IsTenantAvailable`、`POST /api/TokenAuth/Authenticate`、`GET /api/services/app/Session/GetCurrentLoginInformations` 和 `GET /api/services/app/User/GetAll` 的定义。SQL 只读核对 `Default`、有效的租户 `admin` 与列表权限，按用户服务筛选语义确认两个搜索词分别命中零行和唯一目标行。[公开后端准备](../../../../docs/maintenance/r5-public-install.md) · [SQL 核对入口](../../../../eng/r3_template_sql.py)
2. **固定生成器和模板选项。** 从冻结锁实装本地 NSwag `14.2.0`，核对包版本、锁定完整性及实际启动器所用的 .NET 运行时。macOS 调用安装目录内的 CLI，将临时配置放在生产构建输入之外，仅设置 `fromDocument.url` 和 TypeScript `output` 以定位所存原始 JSON 和生成目标，保留 Angular 模板、HttpClient、RxJS、Moment 和命名等生成选项。生成前候选目标为空缺，生成后校验退出码和新文件，保存与 Git 原件的差异，注明导出或 DTO 签名变化及其对模板调用的影响。生成器运行时依赖按锁定版本实际要求记录。工具不可用时在该步报告受阻。[模板刷新入口](../../../../module-zero-core-template/angular/nswag/refresh.bat) · [生成配置](../../../../module-zero-core-template/angular/nswag/service.config.nswag)
3. **核对构建输入和浏览器实收脚本。** 每侧在实际 production 构建前，以固定模板的 `angular/` Git 树为基准，按相对路径和文件内容核对完整应用源码和生效构建配置，包括 `angular.json`、生效的 TypeScript 配置、`package.json` 和公开 `yarn.lock`。比较实际输入中的新增、删除和修改，涵盖会进入构建的未跟踪源码或配置。对照侧零差异；候选只允许 `src/shared/service-proxies/service-proxies.ts` 不同，且须逐字节匹配本轮独立 NSwag 输出。若与 Git 原件相同，候选也可零差异，仍须保留独立生成证据。保留输入比对结果及构建后代理和锁的摘要。

   两侧使用空输出和空构建缓存执行相同的 production 命令，分别记录实际环回服务及同次构建产物清单。仅在构建后为静态服务目录中的 `assets/appconfig.production.json` 设置本轮环回 URL，单独登记，保留源码同名文件和脚本产物的原字节。从加载登录页起连续观察到 Users 两次搜索结束，按本侧服务来源、资源相对路径和浏览器实收内容摘要逐项匹配本侧清单，覆盖实际收到并加载的全部应用 JS，包括按需、共享脚本和进入 Users 时的懒加载。按实际加载发现脚本，固定的 `main`、`scripts` 或预设 chunk 名称不作为范围。即使入口正常，仅 Users 懒加载响应的来源或内容错配也须失败。两侧可以产出相同字节，此时按可观察服务来源判定，同源、同路径且同字节的响应无需额外区分。[公开前端准备](../../../../docs/maintenance/r5-public-angular-rebuild.md#准备和离线核验) · [构建入口](../../../../eng/r5_angular_prepare.py) · [模板 Users 路由](../../../../module-zero-core-template/angular/src/app/app-routing.module.ts)
4. **用实际页面核对契约。** 两侧各使用独立环回前端地址和 Chrome 上下文，共用同一 Host 和数据库。租户弹窗验证请求体与租户响应，登录后 Session 验证身份。分开初始自动查询和两次真实筛选，每次筛选都关联页面操作、实发请求和对应成功响应。响应后读取真实 DOM 数据行以及 Users `p-paginator` 当前可见总记录数。模板将 `items` 绑定到表格，将 `totalCount` 绑定到分页器的总数及可见的 `TotalRecordsCount`。独立记录两项页面观察，禁止从 HTTP 字段、组件内部状态或行数推算分页器读数。零命中须有零条真实数据行且分页器显示总数 `0`；搜索 `admin` 须由 SQL 确认 `Default` 中唯一匹配，响应 ID 和用户名、唯一 DOM 行与预期一致，且分页器显示总数 `1`。凭据、原始登录报文和令牌不写入证据。[原业务浏览器入口](../../../../eng/r5_angular_anonymous_user_configuration.py) · [模板 Users 调用](../../../../module-zero-core-template/angular/src/app/users/users.component.ts) · [模板分页显示](../../../../module-zero-core-template/angular/src/app/users/users.component.html) · [原业务验收](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置)

## Risks / Trade-offs

冻结 `dist`、目录里已有的代理或上一次请求的结果都可能使页面看似正常。以空目标生成、空目录构建、本侧实收脚本及筛选后的逐次页面读数逐一排除。报告分别给出契约、生成、编译及页面消费的结果；若签名差异造成编译失败，保留差异和首条有效诊断，作为后续兼容决策的依据。
