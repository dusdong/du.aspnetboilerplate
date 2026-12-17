# GitHub JS/TS 项目发布 npm 包：自动化与 Codex 实施指南

> 文档版本：1.0  
> 整理日期：2026-11-28（北京时间）  
> 官方资料核对日期：2026-11-27  
> 适用对象：GitHub 上的 JavaScript / TypeScript 库、npm 多包仓库、Angular 库，以及维护型 fork。  
> 默认目标：发布到 npm 官方 registry（https://registry.npmjs.org/）。  
> 文档性质：根据本轮讨论与官方资料整理的实施指南。示例尚未针对某个实际仓库执行；它们的前置条件、待实现部分和适用范围在文中单独说明。

本仓经典前端的实际安排见[独立发行准备](npm-package-release.md)。下文的工作流、示例包名和发布命令仅作通用参考，不能据此认定已配置发布权限或已批准首发。

## 1. 推荐方案与职责划分

**推荐采用 GitHub Actions + npm Trusted Publishing（OIDC）。Codex 负责把发布能力落地到仓库、维护规则并处理发布任务，GitHub Actions 负责执行确定的构建、验证和发布步骤。**

npm 原生支持基于 OIDC 的可信发布，符合条件的 GitHub Actions 工作流可以直接使用 npm CLI 发布，无须为常规发布长期保存 npm 发布 token。具体要求与支持边界见 [npm Trusted Publishing 官方文档][npm-trusted]。

JS/TS 发布需要同时解决两类问题：

1. **发布授权正确**：指定仓库、指定工作流可以发布指定 npm 包。
2. **发布内容正确**：消费者实际安装的包包含正确的 JavaScript、类型声明、资源和依赖信息。

仓库中的测试通过，只能证明被测试的代码行为；包能否被外部用户使用，还需要验证真实的打包结果。

### 1.1 按项目类型选择工具

| 项目情况 | 建议方案 | 说明 |
|---|---|---|
| 一个普通 JS/TS 库 | GitHub Actions + 仓库脚本 + npm OIDC | 简单直接，容易维护 |
| 多个互相依赖的 npm 包 | GitHub Actions + Changesets + npm OIDC | 统一处理版本、变更说明和多包发布 |
| Angular 组件库或工具库 | 与 Angular 版本匹配的库构建流程 + 消费验证 + npm OIDC | 需要遵循 Angular 库格式和编译约定 |
| 已有成熟发布工具 | 保留现有工具，补齐 OIDC 和产物验证 | 避免重复建设版本体系 |
| 使用自托管 runner 构建 | 构建按现有环境执行，OIDC 发布 job 使用受支持的 GitHub 托管 runner | 明确传递已验证产物及其来源 |

Changesets 的现行打包与发布能力见 [官方 CLI 指南][changesets-cli]；Angular 的要求见 [创建与发布库指南][angular-library]。

### 1.2 日常发布流程

建议将流程固定为：

1. Codex 完成功能修改、版本调整与发布说明。
2. PR 执行安装、静态检查、测试、构建及打包验证。
3. 合并明确的发布提交。
4. 发布 GitHub Release，触发发布工作流。
5. 工作流校验提交、包名、版本和发布渠道，生成并验证真实 tarball。
6. 通过 OIDC 发布同一份已经验证的 tarball。
7. 查询 npm registry，并在消费项目中安装精确版本做最终验证。

发布流程通常不需要调用 Codex 或 OpenAI API。将固定逻辑写进脚本后，Codex 的工作集中在代码修改、失败诊断、流程维护和本次发布决策上。

---

## 2. npm 包的身份与发布边界

### 2.1 GitHub 仓库、npm 包和 npm scope 是三个对象

| 对象 | 示例 | 作用 |
|---|---|---|
| GitHub 仓库 | `OWNER/REPO` | 保存源码、工作流和发布记录 |
| npm 包 | `@your-scope/my-lib` | 消费者安装和导入的分发单位 |
| npm scope | `@your-scope` | npm 用户或组织拥有的命名范围 |

一个 GitHub 仓库可以发布一个或多个 npm 包。GitHub 用户名与 npm scope 的归属不能互相推导；发布前应验证 npm 用户或组织权限。

对外公开的 scoped 包，建议显式声明或传入 `access: public`。不要依靠不同 CLI 版本、账号或历史配置下的默认值。参考 [scoped public package 指南][npm-public]。

### 2.2 package.json 决定包名、版本和入口

以下是一个**仅支持 ESM 的 TypeScript 库**的元数据示例：

~~~json
{
  "name": "@your-scope/my-lib",
  "version": "0.1.0",
  "description": "A reusable JavaScript library",
  "type": "module",
  "files": [
    "dist",
    "README.md",
    "LICENSE"
  ],
  "types": "./dist/index.d.ts",
  "exports": {
    ".": {
      "types": "./dist/index.d.ts",
      "import": "./dist/index.js"
    }
  },
  "repository": {
    "type": "git",
    "url": "git+https://github.com/OWNER/REPO.git"
  },
  "publishConfig": {
    "access": "public",
    "registry": "https://registry.npmjs.org/"
  }
}
~~~

**适用前提：**

- 构建实际生成 `dist/index.js` 与 `dist/index.d.ts`。
- `@your-scope` 已由实际 npm 用户或组织授权。
- `repository.url` 指向实际发布的源码仓库。
- 项目选择 ESM；现有 CommonJS 或双模块项目不能直接照搬。
- README、LICENSE、description 等内容按真实项目填写；许可证声明必须与项目现有授权一致。
- 示例仅说明发布元数据，不包含构建工具和完整 scripts。

字段定义见 [npm package.json 文档][npm-package-json]；模块与入口解析见 [Node.js Packages][node-packages]；类型声明发布见 [TypeScript Publishing][ts-publishing]。

### 2.3 Codex 应检查哪些字段？

| 字段或内容 | 检查重点 |
|---|---|
| `name` | 包名正确、scope 权限正确、没有误用上游包名 |
| `version` | 与本次版本规则一致，registry 中没有已占用的同名同版本 |
| `files` | 必要产物被包含，临时文件和内部资料没有误入包 |
| `type`、`exports`、`main` | 与真实模块格式和兼容约定一致 |
| `types`、声明文件 | 路径有效，消费项目能够解析 |
| `dependencies` | 运行时确实需要的依赖正确声明 |
| `devDependencies` | 构建或开发工具未被误当成运行时依赖 |
| `peerDependencies` | 框架和共享依赖范围与实际兼容性测试一致 |
| `repository` | 与 fork 后的实际发布仓库一致 |
| `engines` | 与承诺支持的运行时及验证范围一致 |
| `publishConfig` | registry、访问级别和已有渠道配置没有冲突 |
| 资源、次级入口 | CSS、Sass、图片、模板和公开子路径没有遗漏 |

以上是实施检查建议。字段行为以 [package.json 参考][npm-package-json] 为准。

### 2.4 private、ESM/CJS 和兼容性的几个边界

**`"private": true` 表示禁止发布。** 它不是“发布为私有 npm 包”。多包仓库根目录通常可以保留这个标志，真正的可发布子包则需要单独检查。见 [private / publishConfig 定义][npm-package-json]。

如果已有项目同时支持 ESM 和 CommonJS，要分别核对运行时代码入口和类型声明入口。不要假设新增一个 `type: module` 或一组 `exports` 就能保持全部旧行为。公开的子路径和既有 deep import 也应纳入兼容性判断。见 [Node.js Packages][node-packages]。

不要为了减小包体就统一设置 `sideEffects: false`。若包通过导入注册全局行为或加载样式，应先确认构建工具如何处理这些副作用。

---

## 3. 使用现有工具链，验证真实 tarball

### 3.1 保留包管理器与锁文件

| 现有工具链 | 接入发布时的原则 |
|---|---|
| npm + package-lock.json | 按仓库要求固定 Node/npm，CI 使用 npm ci |
| pnpm + pnpm-lock.yaml | 保留 pnpm 安装、workspace 和打包语义 |
| Yarn + yarn.lock | 沿用当前 Yarn 版本与不可变安装约定 |
| 已有构建工具 | 继续使用现有工具，不为发布额外迁移工具链 |

npm 项目可使用：

~~~bash
npm ci
~~~

`npm ci` 按锁文件安装，发现锁文件与 package.json 不一致时失败，并且不会主动改写锁文件。参考 [npm ci][npm-ci]。

锁文件帮助复现维护者的构建环境，但不意味着所有消费者都会得到与维护者完全相同的传递依赖解析结果。消费验证仍然必要。

### 3.2 推荐的验证顺序

1. 按锁文件安装。
2. 执行仓库现有的 lint、类型检查和必要测试。
3. 执行正式构建。
4. 检查预计打包内容。
5. 生成真实 tarball。
6. 在独立消费项目中安装并验证该 tarball。
7. 固化本次产物和发布元数据。

检查与打包命令示例：

~~~bash
npm pack --dry-run --json

npm pack --json
~~~

`npm pack` 生成 tarball；JSON 结果提供生成文件的信息。脚本应读取实际返回的文件名，而不是猜测包名转换后的文件路径。参考 [npm pack][npm-pack]。

`--dry-run` 可以帮助检查文件清单，但不能替代真实安装和消费测试。还应检查仓库已有的 `prepare`、`prepack` 等脚本，避免重复构建或误解脚本生命周期。

### 3.3 消费验证的设计

消费项目应位于与源码依赖链接隔离的位置，安装真实 tarball，避免 workspace symlink 或源码路径映射掩盖打包问题。

| 项目承诺 | 推荐验证 | 典型发现 |
|---|---|---|
| 普通 JS/TS API | 从公开包入口导入并执行关键 API | 缺少导出、运行时文件缺失 |
| ESM | 使用支持范围内的 ESM 环境 | type/exports 与产物不一致 |
| CommonJS | 如承诺支持，使用 require 消费 | require 路径无效、格式错误 |
| TypeScript | 使用声明支持范围内的 TS 配置编译 | 声明缺失、声明依赖不可解析 |
| 浏览器库 | 执行代表性 bundler 或应用构建 | Node 专用依赖混入、资源遗漏 |
| Angular 库 | 安装到独立 Angular 应用并进行生产构建 | APF、peerDependencies、次级入口错误 |
| 样式和静态资源 | 验证约定的引用方式 | CSS、Sass、图片未打包 |
| 多包协作 | 验证相关包组合使用 | 内部版本或依赖范围错误 |

不要机械地让所有库都在纯 Node 环境运行。浏览器库和框架组件应使用符合其承诺的消费环境。

### 3.4 固化同一份发布产物

建议记录：

| 记录项 | 内容 |
|---|---|
| 源码提交 | 实际构建的完整 commit SHA |
| 包名 | 从 tarball 内 package.json 读取 |
| 包版本 | 从 tarball 内 package.json 读取 |
| tarball | 明确的文件路径 |
| 校验信息 | 实际 tarball 的摘要或 integrity |
| 发布渠道 | 通过版本规则校验的 latest / next 等 |
| 验证结果 | 消费项目、环境与命令结果 |

**发布 job 使用这份已经验证的文件，避免重新 pack。**

仅检查源码目录的 package.json 不够。构建工具可能重写输出目录中的元数据，最终身份应以 tarball 内的 package.json 为准。

发布 tarball 时，不应依赖目录发布的 `prepublishOnly`、`publish`、`postpublish` 钩子来补做门禁。CI 应显式完成必要验证。npm CLI 也只接受一个发布 package-spec，不能用会展开为多个文件的通配符代替多包发布逻辑。参考 [npm CLI publish 实现][npm-publish-source]。

---

## 4. 一次性建立 npm 发布授权

### 4.1 推荐使用 Trusted Publishing / OIDC

当前 npm Trusted Publishing 的基本要求包括：

- npm CLI 11.5.1 或更高。
- Node.js 22.14.0 或更高。
- GitHub 场景使用 GitHub 托管 runner；当前不支持自托管 runner。
- 工作流取得 `id-token: write` 权限。

以上是 OIDC 能力的最低要求，不是所有 Node/npm 大版本组合都兼容的承诺。选择 CLI 时还要满足该 CLI 自身的 engines 要求。见 [npm Trusted Publishing][npm-trusted]。

如果仓库使用群晖或其他自托管 runner 构建，可以将最终 OIDC 发布 job 放到 GitHub 托管 runner。应保留构建来源、产物摘要和验证记录，不在发布阶段重新生成包。

### 4.2 npm 端需要匹配的配置

在目标 npm 包的 Trusted Publisher 配置中确认：

| 字段 | 示例 | 说明 |
|---|---|---|
| GitHub Owner | OWNER | 实际仓库所有者 |
| Repository | REPO | 实际仓库名称 |
| Workflow filename | publish-npm.yml | 文件名，不是整个 .github/workflows 路径 |
| Environment，可选 | npm | 与发布 job 的 environment 一致 |
| 允许的操作 | Direct publish 或 stage | 与实际调用命令一致 |

配置的大小写和实际身份应准确匹配。多包仓库需要逐个包建立信任；一个仓库配置完成不等于所有 npm 包自动获得授权。见 [npm Trusted Publishing][npm-trusted]。

### 4.3 直接发布与暂存发布

当前新配置默认允许暂存发布；直接 `npm publish` 需要明确启用对应权限。两种方案的区别是：

| 模式 | 执行方式 | 适合的目标 |
|---|---|---|
| 直接发布 | 工作流使用 npm publish，具备直接发布权限 | Release 后自动发布 |
| 暂存发布 | 工作流暂存包，维护者完成批准后对外可用 | 希望保留 npm 端批准步骤 |

不要为了采用 OIDC 就默认增加人工批准环节。按项目已经确定的发布政策选择即可。参考 [2026-09-03 GitHub/npm 更新][npm-multiple-trust] 与 [Staged Publishing][npm-staged]。

### 4.4 全新的包如何首次建立？

npm 的信任配置要求包已经存在。对于全新的包，直观做法是：

1. 确认 npm 包名和 scope 权限。
2. 准备并验证第一个真实版本。
3. 使用有权限的 npm 账号登录并首次发布。
4. 为该包配置 Trusted Publisher。
5. 后续版本改由 GitHub Actions 使用 OIDC 发布。

以下命令假设验证通过的 tarball 已保存为 `./artifacts/package.tgz`：

~~~bash
npm login

npm publish ./artifacts/package.tgz \
  --access public \
  --tag latest \
  --registry https://registry.npmjs.org/
~~~

这不是在要求发布空壳占位包。首个版本应当可用，并且经过必要验证。首版 `0.1.0` 发布完成后，后续自动化使用下一个准备好的新版本。

npm 当前也支持通过暂存新包先建立占位记录，再批准首版。该路径仍需要有效账号授权，不代表尚未建立信任的新包可以直接通过 OIDC 完成全部引导。见 [npm trust 前提][npm-trust-command] 和 [scoped public package 指南][npm-public]。

### 4.5 可以使用 CLI 配置信任

当前 `npm trust` 命令提供网站配置的命令行等价入口。使用前需要：

- npm 11.15.0 或更高。
- 对目标包具有写入权限。
- 账号启用 2FA。
- 包已经存在。
- 使用受支持的认证方式；不能假设具有 bypass 2FA 的 granular token 可以配置 trust。

配置示例：

~~~bash
npm trust github @your-scope/my-lib \
  --repo OWNER/REPO \
  --file publish-npm.yml \
  --environment npm \
  --allow-publish
~~~

此示例明确要求直接发布权限。没有使用 GitHub Environment 时，移除命令中的 environment 参数，并同步调整工作流。执行时应以仓库采用的 CLI 帮助和实际账户权限为准。见 [npm trust][npm-trust-command]。

### 4.6 几个认证边界

- `npm whoami` 不能用来证明 OIDC 发布权限配置正确。
- OIDC 发布认证不负责安装私有依赖。确有需要时，为依赖安装步骤单独配置读取认证。
- 不必在 OIDC 方案中另外保存发布用的 `NODE_AUTH_TOKEN`。
- 复用工作流时要根据 npm 对调用工作流身份的规则配置，不要直接套用其他 registry 的信任语义。

这些边界见 [npm Trusted Publishing][npm-trusted]。

---

## 5. GitHub Actions 的推荐结构

### 5.1 两个工作流

| 工作流 | 触发时机 | 主要责任 |
|---|---|---|
| ci.yml | PR、按需主分支变更 | 检查、测试、构建、打包、消费验证 |
| publish-npm.yml | 明确的 Release 发布事件 | 校验发布身份和渠道，验证产物，发布并核验结果 |

这里选择 GitHub Release 的 `published` 事件作为入口。该事件适用于正式版和预发布版的发布；如果仓库已有标签触发或其他机制，应沿用经过验证的规则，而不是并行增加第二条可能重复发布的入口。见 [GitHub workflow events][github-events]。

### 5.2 发布工作流内的前置 job 契约

本文发布示例依赖一个名为 `build_and_verify` 的前置 job。它必须由 Codex 根据实际仓库实现，至少完成：

1. 检出与本次发布一致的 commit。
2. 按锁文件安装，完成必要检查、测试和构建。
3. 生成真实 tarball。
4. 读取 tarball 内的包名、版本和入口信息。
5. 校验 tag、tarball 版本和发布渠道。
6. 对该 tarball 执行独立消费验证。
7. 将通过验证的单包产物保存为 `package.tgz`。
8. 上传名为 `npm-package` 的 workflow artifact。
9. 输出经过校验的 `dist_tag`，本例限定为 `latest` 或 `next`。

建议同时记录 commit 和 tarball 摘要，便于发布后追溯。

### 5.3 发布 job 示例：不是完整可直接运行的工作流

**本节只展示发布部分。缺失的 build_and_verify job 必须先实现；不要将以下内容直接作为完整工作流使用。**

示例选择 Node 24、npm 11.21.3 和资料核对时的 Action 大版本。Node 24 是发布运行时示例，不要求仓库构建或所有消费测试也迁移到 Node 24。

~~~yaml
name: Publish npm

on:
  release:
    types: [published]

jobs:
  # 必须在此实现 build_and_verify：
  # - 构建并验证真实 tarball
  # - 上传 npm-package artifact，内含 package.tgz
  # - 输出经过校验的 dist_tag

  publish:
    needs: build_and_verify
    runs-on: ubuntu-latest
    environment: npm

    permissions:
      contents: read
      id-token: write

    steps:
      - name: Checkout release commit
        uses: actions/checkout@v7
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - name: Set up publishing runtime
        uses: actions/setup-node@v7
        with:
          node-version: "24"
          registry-url: "https://registry.npmjs.org/"
          package-manager-cache: false

      - name: Install pinned npm CLI
        run: npm install --global npm@11.21.3

      - name: Download verified package
        uses: actions/download-artifact@v8
        with:
          name: npm-package
          path: artifacts

      - name: Publish verified tarball
        env:
          NPM_DIST_TAG: ${{ needs.build_and_verify.outputs.dist_tag }}
        run: |
          set -euo pipefail

          case "$NPM_DIST_TAG" in
            latest|next) ;;
            *) echo "Unexpected npm dist-tag"; exit 1 ;;
          esac

          npm publish ./artifacts/package.tgz \
            --access public \
            --tag "$NPM_DIST_TAG" \
            --registry https://registry.npmjs.org/
~~~

Action 与工具参考：[checkout][checkout]、[setup-node][setup-node]、[download-artifact][download-artifact]、[npm 11.21.3 发布记录][npm-version]。

### 5.4 示例的实现约束

- 发布 job 使用明确的 tarball，不运行项目的依赖安装、构建或重新 pack。
- 安装固定 npm CLI 是准备发布工具，不是重新安装项目依赖。
- `environment: npm` 必须与 npm 端配置一致；不用 Environment 时同步移除。
- 发布 job 的 OIDC 权限不应扩散到不需要发布身份的普通验证 job。
- `node-version: "24"` 只固定大版本；需要精确复现时按项目策略固定并维护精确版本。
- 不无条件安装 `npm@latest`。npm 大版本升级可能改变 engines 和脚本行为。
- Action 示例为便于阅读使用大版本标签；正式仓库可按既有供应链策略固定经过核对的 commit SHA，并安排更新。
- 单包示例不能直接扩展成 `npm publish *.tgz`；多包使用明确计划和发布工具。

权限与版本固定参考 [GitHub Actions 安全使用指南][github-security]；setup-node 的缓存配置参考 [官方 README][setup-node]。

### 5.5 发布后验证

发布命令成功后，工作流或 Codex 应继续确认：

1. 目标 registry 中精确版本已存在。
2. `latest` / `next` 指向预期版本。
3. 发布元数据与预期包名、版本和仓库一致。
4. 可在独立消费项目安装该精确版本。
5. 必要运行、类型检查或框架构建通过。

查询示例，包名和版本均为占位示例：

~~~bash
npm view @your-scope/my-lib@1.3.0-rc.1 \
  version dist.integrity repository.url \
  --registry https://registry.npmjs.org/

npm view @your-scope/my-lib dist-tags --json \
  --registry https://registry.npmjs.org/

npm install @your-scope/my-lib@1.3.0-rc.1 \
  --registry https://registry.npmjs.org/
~~~

最后一条应在准备好的消费项目中执行，不应为验证随意改动生产应用的依赖文件。

### 5.6 Provenance 的作用

符合条件的 GitHub OIDC 发布，在公开源码仓库发布公开 npm 包时可以自动生成 provenance。它有助于关联包、源码和构建来源；私有仓库场景不能直接假设具有同样结果。来源证明不能替代正确性和兼容性测试。参考 [npm Provenance][npm-provenance]。

---

## 6. 版本号、Git 标签和 npm 渠道

### 6.1 三种信息分别管理

| 信息 | 示例 | 作用 |
|---|---|---|
| 包版本 | 1.3.0-rc.1 | npm 包不可覆盖的具体版本 |
| Git 标签 | v1.3.0-rc.1 | 关联源码发布提交 |
| npm dist-tag | next | 指向某个版本的分发渠道 |

GitHub Release 标题和“预发布”勾选项不会替你修改 package.json 或选择 npm 渠道。

### 6.2 推荐映射

| 发布类型 | 版本示例 | npm 渠道 | 消费方式 |
|---|---|---|---|
| 稳定版 | 1.2.0 | latest | npm install @your-scope/my-lib |
| 候选版 | 1.3.0-rc.1 | next | npm install @your-scope/my-lib@next |
| 精确验收 | 1.3.0-rc.1 | 不依赖渠道 | npm install @your-scope/my-lib@1.3.0-rc.1 |

发布显式传入 `--tag`。预发布使用明确的非稳定渠道，不依靠 prerelease 字符串自动获得 `next`。见 [npm dist-tags 指南][npm-dist-tags]。

### 6.3 建议的发布校验规则

- Git 标签符合仓库命名规则。
- 标签对应提交与构建提交一致。
- tarball 内包名属于本次允许发布的清单。
- tarball 内版本与本次发布版本一致。
- 稳定版本与预发布版本使用相应渠道。
- 旧主版本维护分支不意外移动最新主版本的 `latest`。
- 目标包名、版本如果已存在，先核对已有发布状态，不盲目跳过。

同一包名、同一版本不能覆盖，即使 unpublish 后也不能重新使用。修复已发布版本通常需要新版本。见 [npm publish][npm-publish]。

独立执行 `npm dist-tag` 管理渠道时，OIDC 需要另外允许该操作；它与直接发布权限分开，并有对应 CLI 版本要求。见 [dist-tags 与 OIDC][npm-dist-tags]。

---

## 7. 多包仓库与 Changesets

### 7.1 Workspaces 不等于完整发布体系

Workspaces 主要解决本地依赖、安装与项目组织。以下规则仍需要明确：

- 哪些包可发布。
- 统一版本还是独立版本。
- 内部依赖如何随版本调整。
- 预发布渠道如何统一。
- 哪些产物已经发布，失败后如何恢复。
- 每个包的 npm Trusted Publisher 是否已经配置。

小规模仓库可以使用简单脚本；多个紧密关联的包可以采用 Changesets。已有成熟方案时优先复用。

### 7.2 Changesets 的产物复用方式

当前 Changesets v3 提供先打包、再从同一目录发布的能力：

~~~bash
changeset pack --out-dir <目录>

changeset publish --from-pack-dir <同一目录>
~~~

这里的尖括号是占位说明，不能原样执行。应通过仓库已经安装并锁定的 Changesets 命令入口调用，且确认版本支持这些参数。

推荐安排：

1. 根据 changesets 准备版本与变更说明。
2. 完成相关包构建。
3. 生成一批明确的 tarball。
4. 验证每个包及必要的包组合。
5. 使用同一版本的发布工具发布这批文件。
6. 逐包确认 registry 结果。

参考 [Changesets CLI][changesets-cli]。不应假设旧版 Changesets 具有这些命令，也不应将标记为实验性的发布计划格式当作长期稳定协议。

### 7.3 pnpm workspace 的特别注意事项

pnpm 会在自己的 pack / publish 流程中将 `workspace:` 依赖转换为可分发的版本声明。例如 workspace 范围最终需要变成消费者能解析的版本范围。

因此，采用 pnpm 的仓库应保留对应打包流程，再由合适的发布命令上传已经生成的 tarball。不要未经验证直接改为对源码目录运行另一套打包命令。见 [pnpm Workspaces][pnpm-workspaces]。

### 7.4 多包失败恢复

建议维护每包记录：

| 包 | 目标版本 | 产物摘要 | npm 当前状态 | 后续动作 |
|---|---|---|---|---|
| core | 本次版本 | 实际摘要 | 已发布 / 未发布 | 核验或继续 |
| http | 本次版本 | 实际摘要 | 已发布 / 未发布 | 核验或继续 |
| angular | 本次版本 | 实际摘要 | 已发布 / 未发布 | 核验或继续 |

不要把多包发布当成一个整体原子事务。部分成功后，恢复应基于 registry 实际状态和已验证产物；不要试图覆盖已占用版本。

---

## 8. Angular 与维护型 fork 的实施边界

### 8.1 Angular 库从正式库产物打包

Angular 应使用与其版本对应的 library builder 和发布格式。旧项目可能正确使用 ng-packagr；新版本构建器可能不同。不要为了接入发布而统一更换构建工具。

构建命令可能类似：

~~~bash
ng build my-library --configuration production
~~~

随后针对 `dist/my-library` 等真实库输出目录打包，而不是发布整个 Angular 应用根目录。

对外分发还要符合 Angular 的库编译要求，例如与版本相符的 partial compilation。见 [Angular 库指南][angular-library]。

### 8.2 Angular 消费验证

建议覆盖：

- 包中实际声明的 Angular peerDependencies 范围。
- 主入口与公开次级入口。
- 服务、组件和模块的代表性用法。
- CSS、Sass 与静态资源路径。
- 类型声明。
- 独立 Angular 消费应用的生产构建。

一次最低版本构建通过，不足以据此声明任意更高版本都兼容。支持范围应以项目承诺和必要验证为依据。

### 8.3 npm 包改名不能直接类比 NuGet 包改名

例如，将：

~~~text
abp-ng2-module
~~~

改成：

~~~text
@your-scope/abp-ng2-module
~~~

消费者原来的代码：

~~~ts
import { AbpModule } from "abp-ng2-module";
~~~

通常需要对应调整为：

~~~ts
import { AbpModule } from "@your-scope/abp-ng2-module";
~~~

npm 包名参与模块解析，因此依赖声明、import 路径、包间引用与公开子路径都要验证。见 [Node.js 包解析][node-packages]。

对 ABP / Angular 维护型 fork，建议逐项检查：

1. package.json 中的包名与内部依赖引用。
2. 源码、示例、模板和文档中的 import。
3. 消费项目是否仍指向原 npm 包。
4. 次级入口是否保持原有组织方式。
5. CSS、资源与全局行为是否保留。
6. 类型声明是否泄漏旧包名或失效路径。
7. 真实 Angular 消费项目是否能够完成生产构建。

如果希望保留旧导入方式，可以评估 npm alias 或兼容包，但应明确设计与验证，不承诺改名后自动无缝兼容。

---

## 9. Codex 第一次接入时的执行方式

### 9.1 先建立仓库事实

Codex 应先读取：

- AGENTS.md。
- 根目录及可发布子包的 package.json。
- 锁文件、workspace 配置、Node/npm 版本约束。
- tsconfig 和现有构建配置。
- 测试、示例和消费项目。
- 现有 GitHub Actions。
- 现有版本、标签和发布文档。

读取后给出实际包清单和已有命令，不凭目录名称猜测发布范围。

### 9.2 完成必要的仓库资产

建议组织方式如下，已有等价实现时直接复用：

| 文件或能力 | 用途 |
|---|---|
| .github/workflows/ci.yml | PR 与主分支验证 |
| .github/workflows/publish-npm.yml | 发布入口及发布 job |
| scripts/verify-package.mjs | 验证 tarball 与消费方式 |
| scripts/check-release.mjs | 校验包名、版本、提交和渠道 |
| docs/releasing.md | 账号配置、命令、恢复步骤与验收规则 |
| AGENTS.md | Codex 每次工作的入口与约束 |

这些名称是建议，不要求为了匹配目录而新增重复脚本。

### 9.3 让脚本成为长期约定

建议将以下内容记录到 AGENTS.md，实际命令由仓库实现后再填写：

- 包管理器及版本策略。
- 标准安装与验证命令。
- 可发布包清单或其权威来源。
- 版本与渠道映射。
- tarball 生成和消费验证入口。
- 发布说明位置。
- 必须保留的兼容性约束。
- 如何判断本次任务已经完成。

OpenAI 的 Codex 指南建议使用 AGENTS.md 保存项目约定，并在任务中提供清楚的目标、上下文、限制和完成标准。参考 [AGENTS.md][codex-agents] 与 [Codex 最佳实践][codex-practices]。

### 9.4 效率原则

- 保留现有工具链，避免把发布接入变成无关的大规模迁移。
- 先打通一个代表性包，再复用已验证的模式。
- 本地与 CI 使用相同的核心脚本，减少两套逻辑。
- 只对明确的兼容性承诺增加消费测试。
- CI 失败后读取具体日志，定位失败步骤后再调整。
- 复用当前 run 的正确产物，不反复安装和重新构建。
- 不把“已触发工作流”当作完成。
- 账号侧缺失配置应指出具体包名、字段和阻塞原因，不笼统要求用户重新配置一切。

---

## 10. 可以直接交给 Codex 的任务提示词

### 10.1 首次接入自动发布

~~~text
请为当前 GitHub JS/TS 仓库实施 npm 自动发布流程。

先读取 AGENTS.md、package.json、锁文件、workspace 配置、
构建配置和现有 GitHub Actions，再做修改。

目标：
1. 保留现有包管理器、构建工具和兼容性约定。
2. 明确可发布包清单，检查 name、version、files、exports、
   types、dependencies 和 peerDependencies。
3. 使用 npm Trusted Publishing / OIDC。
4. 增加或完善 CI 与发布工作流。
5. 生成真实 tarball，并在独立消费项目中验证。
6. 从 tarball 内读取真实包名和版本。
7. 发布时使用同一份已经验证的 tarball。
8. 校验 Git 标签、提交、包内版本与 npm dist-tag。
9. 正式版本使用 latest，预发布使用 next。
10. 发布后查询 npm，并安装精确版本验证。
11. 将命令和发布规则记录到 docs/releasing.md 与 AGENTS.md。

本次授权完成仓库接入和验证，形成可审阅的修改。
如果账户侧配置缺失，列出具体包名、需要填写的字段和真实阻塞项。

交付时说明：
- 修改了哪些文件；
- 实际执行了哪些验证及其结果；
- 产物包含哪些必要文件；
- 哪些检查尚未执行及原因；
- 是否还有阻止正式发布的问题。
~~~

### 10.2 已明确授权的版本发布

~~~text
请将 @your-scope/my-lib 发布为 1.3.0-rc.1，npm 渠道为 next。

本次已授权发布。遵循仓库 AGENTS.md 和发布文档，完成：
1. 检查工作区、目标提交和版本基线。
2. 准备版本与变更说明。
3. 执行必要测试、构建和真实 tarball 消费验证。
4. 按仓库规则创建发布入口并执行 GitHub Actions。
5. 跟踪工作流到结束；失败时读取日志并定位处理。
6. 查询 npm 精确版本和 dist-tags。
7. 安装 registry 上的精确版本完成消费验证。
8. 给出包地址、提交、工作流结果和验收结论。

不要停在“已经触发 Actions”。
如果存在无法自主解决的真实阻塞，给出具体原因和已完成部分。
~~~

包名、版本和渠道均应替换为真实任务值。本模板中的授权描述只在实际用户明确授予相应发布权限时使用。

### 10.3 针对 ABP / Angular fork 的补充约束

~~~text
本项目属于维护型 fork，兼容性是硬约束。

接入 npm 自动发布时：
- 保留现有 Angular 版本对应的构建流程。
- 不擅自改为另一种模块格式或升级整套框架。
- 明确 npm 包改名涉及的 imports、内部依赖与次级入口。
- 验证样式、资源、全局注册行为和类型声明。
- 在独立 Angular 消费项目中安装实际 tarball 并做生产构建。
- 若存在无法无缝迁移的差异，给出准确的迁移说明。
~~~

---

## 11. 常见故障与排查顺序

| 现象 | 优先检查 | 处理原则 |
|---|---|---|
| OIDC 发布未授权 | owner、repo、workflow 文件名、Environment、操作权限 | 按实际身份核对 |
| 能暂存，不能直接 publish | 该信任配置是否允许直接发布 | 与所选发布模式匹配 |
| npm whoami 失败 | 是否误把它当成 OIDC 权限探测 | 使用正确的发布配置和日志判断 |
| 私有依赖无法安装 | 安装步骤的读取认证 | 与发布身份分开配置 |
| 自托管 runner 无法 OIDC 发布 | 是否使用当前不支持的 runner 类型 | 发布 job 移至受支持环境 |
| 发布同版本失败 | registry 是否已有该版本 | 核对结果，必要时准备新版本 |
| 包安装后找不到入口 | tarball 内文件及 exports/main | 使用消费项目复现 |
| JS 可用，TS 不可用 | types 与声明文件引用 | 验证声明完整性和解析模式 |
| pnpm 内部依赖无法解析 | workspace 协议是否正确转换 | 恢复正确打包流程 |
| Angular 生产构建失败 | APF、编译形式、peerDependencies、次级入口 | 按对应 Angular 版本排查 |
| Release 创建后工作流未运行 | 事件类型、工作流位置和触发凭据 | 检查 GitHub 事件规则 |
| 发布成功但默认安装版本错误 | dist-tags 是否正确 | 核对渠道和精确版本 |
| 重跑时部分包已存在 | 每包实际发布状态和产物记录 | 按清单恢复，不盲目重复上传 |

认证边界见 [npm Trusted Publishing][npm-trusted]；版本不可复用见 [npm publish][npm-publish]；GitHub 事件限制见 [触发工作流][github-triggering]。

如果由另一个 workflow 使用 GITHUB_TOKEN 创建 tag 或 Release，应特别检查后续 workflow 是否会被触发。GitHub 为避免递归，对该 token 产生的多数事件有限制。可在同一已授权发布流程内直接执行后续工作，或按明确的权限与仓库策略设计其他触发方式；不要默认工作流必然链式启动。见 [GitHub 触发规则][github-triggering]。

---

## 12. 完成标准与验收清单

### 12.1 一次性接入验收

- [ ] 发布包清单准确。
- [ ] 包管理器和锁文件保持一致。
- [ ] 构建、测试和类型检查入口明确。
- [ ] 包入口、声明、依赖和资源配置正确。
- [ ] CI 实际生成并验证 tarball。
- [ ] 发布工作流与 npm trust 字段对应。
- [ ] 新包首次建包路径明确。
- [ ] 稳定版、预发布版渠道规则明确。
- [ ] 发布后验证和失败恢复步骤明确。
- [ ] docs/releasing.md 与 AGENTS.md 已记录实际规则。
- [ ] 未执行的检查与原因已如实列出。

### 12.2 每次发布验收

- [ ] 版本、标签与构建提交一致。
- [ ] tarball 内包名和版本符合发布计划。
- [ ] 真实产物消费验证通过。
- [ ] 发布使用同一份已验证 tarball。
- [ ] GitHub Actions 实际完成。
- [ ] npm 精确版本可查询。
- [ ] dist-tag 指向正确。
- [ ] registry 精确版本可安装、可消费。
- [ ] 提交、包地址、工作流地址和验证结论已记录。

只有在相应步骤确实执行后才能勾选。文档存在、YAML 可以解析、命令已提交，都不能代替真实发布验收。

---

## 13. 本文示例的使用说明

1. 本文中的 `OWNER/REPO`、`@your-scope/my-lib`、版本和目录均为示例，不代表已经检查或拥有对应资源。
2. GitHub Actions 片段明确省略 build_and_verify；需要按实际仓库补齐。
3. 示例代码未在用户的实际项目中执行，本次任务只生成指导文档。
4. 资料核对日期为 2026-11-27。接入时重新核对支持的 CLI、Action 版本和 npm 账户设置。
5. 文档中的实施建议用于组织工作；平台支持范围、命令语义与授权条件以对应官方文档为依据。
6. 参考资料中部分 npm CLI 链接为 v12 文档。本文固定 npm 11.21.3 的发布示例使用明确参数，避免依赖不同版本的默认行为；实际项目仍应使用已选版本进行验证。

---

## 14. 官方资料与参考链接

以下参考链接均为本轮研究使用的官方文档、官方仓库或项目自身发布资料。链接保留在本文内，便于仓库维护时再次核对。

| 编号 | 资料 | 主要用途 |
|---|---|---|
| 1 | [npm Trusted Publishing][npm-trusted] | OIDC、runner、工作流身份和认证边界 |
| 2 | [npm trust 命令][npm-trust-command] | 信任配置前提、CLI 参数和权限 |
| 3 | [Multiple trusted publishing configurations for npm][npm-multiple-trust] | 多连接与直接发布/暂存发布权限 |
| 4 | [npm Staged Publishing][npm-staged] | 暂存和批准模式 |
| 5 | [Creating and publishing scoped public packages][npm-public] | scoped 包与首次发布 |
| 6 | [npm package.json][npm-package-json] | 包元数据、private、files 和 publishConfig |
| 7 | [Node.js Packages][node-packages] | 模块格式、exports 和包解析 |
| 8 | [TypeScript: Publishing declaration files][ts-publishing] | 类型声明随包发布 |
| 9 | [npm ci][npm-ci] | 锁文件安装行为 |
| 10 | [npm pack][npm-pack] | tarball 与打包检查 |
| 11 | [npm publish][npm-publish] | 发布语义、版本不可复用 |
| 12 | [npm CLI publish 实现][npm-publish-source] | 参数数量与目录/文件发布生命周期差异 |
| 13 | [Adding dist-tags to packages][npm-dist-tags] | 渠道与 OIDC dist-tag 权限 |
| 14 | [Generating provenance statements][npm-provenance] | 来源证明及适用条件 |
| 15 | [GitHub: Events that trigger workflows][github-events] | Release published 事件 |
| 16 | [GitHub: Triggering a workflow][github-triggering] | GITHUB_TOKEN 与后续工作流触发 |
| 17 | [actions/checkout][checkout] | 检出操作 |
| 18 | [actions/setup-node][setup-node] | Node 环境、registry 与缓存配置 |
| 19 | [actions/download-artifact][download-artifact] | 工作流产物下载 |
| 20 | [npm CLI v11.21.3][npm-version] | 本文固定 npm 版本的发布记录 |
| 21 | [GitHub Actions: Secure use reference][github-security] | 权限与 Action 固定版本 |
| 22 | [Changesets CLI][changesets-cli] | 多包版本、pack 与 from-pack-dir |
| 23 | [pnpm Workspaces][pnpm-workspaces] | workspace 依赖的打包转换 |
| 24 | [Angular: Creating libraries][angular-library] | 库构建、产物与发布约定 |
| 25 | [Codex AGENTS.md][codex-agents] | 仓库指令与项目约定 |
| 26 | [Codex Best Practices][codex-practices] | 任务上下文、约束和完成标准 |

[npm-trusted]: https://docs.npmjs.com/trusted-publishers/
[npm-trust-command]: https://docs.npmjs.com/cli/v12/commands/npm-trust/
[npm-multiple-trust]: https://github.blog/changelog/2026-09-03-multiple-trusted-publishing-configurations-for-npm/
[npm-staged]: https://docs.npmjs.com/staged-publishing/
[npm-public]: https://docs.npmjs.com/creating-and-publishing-scoped-public-packages/
[npm-package-json]: https://docs.npmjs.com/cli/v12/configuring-npm/package-json/
[node-packages]: https://nodejs.org/api/packages.html
[ts-publishing]: https://www.typescriptlang.org/docs/handbook/declaration-files/publishing.html
[npm-ci]: https://docs.npmjs.com/cli/v12/commands/npm-ci/
[npm-pack]: https://docs.npmjs.com/cli/v12/commands/npm-pack/
[npm-publish]: https://docs.npmjs.com/cli/v12/commands/npm-publish/
[npm-publish-source]: https://github.com/npm/cli/blob/latest/lib/commands/publish.js
[npm-dist-tags]: https://docs.npmjs.com/adding-dist-tags-to-packages/
[npm-provenance]: https://docs.npmjs.com/generating-provenance-statements/
[github-events]: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#release
[github-triggering]: https://docs.github.com/en/actions/how-tos/writing-workflows/choosing-when-your-workflow-runs/triggering-a-workflow
[checkout]: https://github.com/actions/checkout
[setup-node]: https://github.com/actions/setup-node
[download-artifact]: https://github.com/actions/download-artifact
[npm-version]: https://github.com/npm/cli/releases/tag/v11.21.3
[github-security]: https://docs.github.com/en/actions/reference/security/secure-use
[changesets-cli]: https://changesets.dev/guide/cli
[pnpm-workspaces]: https://pnpm.io/workspaces
[angular-library]: https://angular.dev/tools/libraries/creating-libraries
[codex-agents]: https://learn.chatgpt.com/docs/agent-configuration/agents-md
[codex-practices]: https://learn.chatgpt.com/guides/best-practices

