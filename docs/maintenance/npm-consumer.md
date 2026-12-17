# 维护版 Angular 适配器安装与隔离消费

## 从 npmjs 安装

[13.1.0 公开源验证](npm-13.1.0.md#公开源消费记录)覆盖 Angular 21.2.4、22.0.0 和 22.3.3。先保存应用原依赖声明、锁文件、来源配置和已有本地归档。应用需提供匹配的 Angular common、core 与 RxJS，保留经典资源脚本及声明。参见[版本与加载要求](npm-package-release.md#兼容矩阵)。

在使用 npm 的应用根目录选择一种接法。安装前确认 `@du-abp` 未映射到隔离 registry。新应用使用全名，导入路径为 `@du-abp/abp-ng2-module`。

```sh
npm install --save-exact --strict-peer-deps --registry=https://registry.npmjs.org/ @du-abp/abp-ng2-module@13.1.0
```

存量应用保留 `abp-ng2-module` 导入与旧名 peer 时，改用以下别名命令。不要同时安装两个入口。

```sh
npm install --save-exact --strict-peer-deps --registry=https://registry.npmjs.org/ abp-ng2-module@npm:@du-abp/abp-ng2-module@13.1.0
```

核对锁内精确版本、公开归档地址和[完整性](npm-13.1.0.md#固定输入和归档)，用新缓存执行 `npm ci --strict-peer-deps`，再用 `npm ls --all` 核对单份依赖。按应用原入口检查类型、生产构建和运行行为。切换失败时，恢复上述原件和配套资源，在空安装目录按原锁重建并复验登录、权限及续期。Angular 22 若原用本地维护的 `13.0.0`，须恢复原归档，不能替换为仅声明 Angular 21 的上游同版。

## 上传前隔离试装

以下步骤从发行仓根运行，先按[固定来源核验](npm-candidate.md#固定来源)冻结单份归档。使用[本版固定来源归档](npm-13.1.0.md#固定输入和归档)，旧同名同版归档的[历史锁](../compatibility/angular-ecosystem.md#旧隔离候选)单列。下方脚本启动回环服务，只适用于隔离验证。

## 复跑六组消费

使用已包含[适配器夹具](../../abp-ng2-module/tests/consumer)的检出、Python 3.9+、Node.js 24.22.3、npm 11.21.2、Chrome 和 POSIX shell。固定来源另须按[固定来源核验](npm-candidate.md#固定来源)保留发行仓及组件 Git 对象，消费前后用已登记的发行提交与外部摘要复核。将 `TRIAL` 设为冻结目录的绝对路径，`SHA` 取独立登记的 SHA-256，`CHROME` 指向 Chrome 可执行文件。需能匿名读取 npmjs 上的工具与资源。以下命令为每组新建目录和缓存，注意保留打印出的目录。

```sh
set -e
work=$(mktemp -d)
echo "$work"
export NG_BUILD_MAX_WORKERS=1 NG_CLI_ANALYTICS=false
for angular in 21.2.4 22.0.0 22.3.3; do
  for mode in direct alias; do
    app="$work/$angular-$mode"
    export npm_config_cache="$app-cache"
    python3 -B eng/npm-consumer/install.py "$TRIAL" "$SHA" "$angular" "$mode" "$app"
    python3 -B eng/npm-consumer/check.py "$TRIAL" "$SHA" "$app" "$CHROME"
  done
done
```

- 每组单独调用 `npm_candidate.py serve`，由该临时回环 registry 提供同一份候选。全名依赖精确指定 `13.1.0`。别名依赖 `"abp-ng2-module": "npm:@du-abp/abp-ng2-module@13.1.0"`，应用保留旧导入。最小消费库 `adapter-peer` 按对应的导入名声明 `^13.0.0` peer，单独打成测试包参与严格解算。仅对最小消费库制包，不重制适配器。
- `install.py` 生成独立消费锁，执行 `npm ci`、`npm ls` 并停止 registry。保留 `input.json`、清单、锁和安装结果。新端口对应新的 URL 和锁，旧锁仅用于核对原始批次。21.2.4 与 22.3.3 使用各自夹具的工具和覆盖。22.0.0 单独固定全部 Angular 工具为 22.0.0，TypeScript 6.0.3，不沿用 22.3.3 的可选依赖覆盖。
- `check.py` 复验冻结清单、锁指向和完整性、实装文件、单份模块及资源输入，执行严格类型检查和 production 构建。统计中只能有一份实包 `exports["."].default` 对浏览器脚本贡献正数字节。保留构建统计和浏览器观测日志。
- 无头 Chrome 以独立配置目录请求生产脚本。应用启动前只加载一次 `abp-web-resources 6.1.0` 的 `Abp/Framework/scripts/abp.js`，编译使用同目录 `abp.d.ts`。应用和消费库的 `TokenService` 类与实例须一致。真实 Cookie 经包内拦截器写入租户、语言及认证请求头。回环 HTTP 服务验证这些值，响应正常、普通错误、Blob 错误及四种单次续期请求。仅接管错误弹窗。超时、重复请求、错误类型或顺序不符均失败。此夹具不验证生产后端、并发续期或跨轮恢复。

## 重复副本反例

在另一个新目录按上面的 `install.py` 步骤安装别名组合，不要覆盖已验目录。将 `app` 指向这个新目录，故意给消费库增加一份副本。

```sh
mkdir -p "$app/node_modules/adapter-peer/node_modules"
cp -R "$app/node_modules/abp-ng2-module" "$app/node_modules/adapter-peer/node_modules/"
python3 -B eng/npm-consumer/check.py "$TRIAL" "$SHA" "$app" "$CHROME"
```

最后一条必须在构建前失败，提示“实装副本不唯一或路径错误”，并列出两份路径。若安装或工具本身失败，不能计为重复拒绝通过。
