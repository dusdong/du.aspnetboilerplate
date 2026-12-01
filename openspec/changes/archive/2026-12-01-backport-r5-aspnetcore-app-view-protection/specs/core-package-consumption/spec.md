# Spec Delta

## ADDED Requirements

### Requirement: 旧 AngularJS 应用视图加载由宿主显式开启

`AbpAppViewController.Load` SHALL 默认关闭。宿主可用 `IsAppViewLoadingEnabled` 开启正规本地 Razor 应用视图的加载，并用 `AppViewAllowedPathPrefixes` 限定允许的目录。关闭或拒绝的请求 SHALL 返回 HTTP 404，且不启动视图选取或渲染。

#### Scenario: 默认或主动关闭

- **WHEN** 宿主未启用该功能或明确关闭，客户端请求一个已登记的正规本地应用视图
- **THEN** 返回 HTTP 404，受控视图选取和渲染组件均未收到调用

#### Scenario: 显式开启且前缀列表为空

- **WHEN** 宿主显式开启，前缀列表没有元素，旧 AngularJS 请求一个正规本地应用视图
- **THEN** 路径仍按本地 Razor 应用视图规则处理，不再附加目录限制，已登记的对应视图正常渲染

#### Scenario: 显式开启且配置目录前缀

- **WHEN** 宿主显式开启，列表含有效目录前缀，可同时含空白项，客户端请求已登记的本地应用视图
- **THEN** 空白项被忽略，按目录边界和区分大小写比较有效前缀，允许目录内的视图正常渲染
- **AND** 其他目录中的正规视图返回 HTTP 404，且不启动视图选取或渲染

#### Scenario: 配置后仅余空白项

- **WHEN** 宿主显式开启，前缀列表有元素但所有元素均为空白，客户端请求已登记的正规本地应用视图
- **THEN** 没有可用前缀，请求返回 HTTP 404，且不启动视图选取或渲染

#### Scenario: 请求不符合本地 Razor 应用视图规则

- **WHEN** 宿主显式开启，请求缺少视图值或指向正常的本地非 Razor 夹具
- **THEN** 返回 HTTP 404，且不启动视图选取或渲染

### Requirement: 既有 MVC 扩展可继续使用配置和控制器公开契约

补丁 SHALL 保留 `IAbpAspNetCoreConfiguration` 既有实现的使用方式，以及 `AbpAppViewController` 的公开无参构造和 `Load` 的现有签名。无法取得显式启用配置时 SHALL 维持默认关闭。

#### Scenario: 现有实现和构造调用方只替换程序集

- **WHEN** 代表性既有配置实现及控制器构造或继承用法切换到补丁程序集
- **THEN** 既有源代码和已编译调用可继续装载、创建并执行原有配置功能
- **AND** 缺少显式启用配置时，应用视图加载保持 HTTP 404，且不启动视图选取或渲染

### Requirement: 应用视图保护经独立双目标维护候选交付

框架 SHALL 提供显式的本地 `Du.Abp.AspNetCore` 单包候选入口。用于消费的候选包含 `net9.0` 和 `net10.0` 资产，并使用已登记的 R5 沿用依赖。

#### Scenario: 按目标核对候选实物

- **WHEN** 维护者从可追溯框架源码生成单包候选并检查实际归档
- **THEN** 两目标组各有唯一对应的 `Abp.AspNetCore.dll`，程序集身份、根命名空间及既有公开类型全名与基线兼容
- **AND** 两个目标的 nuspec 各自保留公开基线的依赖和版本范围，`Du.Abp.Web.Common` 保持裸版本 `10.5.1` 的最低版本约束，报告记录实际声明、资产和摘要

#### Scenario: 普通构建和既有打包入口

- **WHEN** 维护者使用普通源码构建、原有项目引用或已登记打包模式
- **THEN** 沿用其既有目标框架、包身份、依赖方式及产物集合
