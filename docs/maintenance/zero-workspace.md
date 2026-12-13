# 在主仓中运行私有 Zero 后端

授权维护者可以在主仓根目录直接浏览、搜索和运行三个独立私仓的源码。主仓保留[六个公开子模块](../README.md#子模块分工)和匿名递归检出。普通克隆、公开构建和 CI 都无需私有访问权。

| 用途 | 从哪里开始 | 当前状态 |
| --- | --- | --- |
| 在 Rider 调试登录和用户查询 | [启动本机候选](#可观测性本机候选) · [核对日志、追踪与指标](framework-observability.md#从请求查三种信号) | [历史调试组合](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p8b-固定组合与交付)为模板 `1c24e41b` 和经典仓 `161aa6d1`。在主仓 `47f7fd6d` 可复核该组合 |
| 复验源码、Du 包与恢复 | [候选独立发布与回退](#候选独立发布与回退) | [旧观测批三种编排模式](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p6-第二次返修后复验)沿用验收批次，21 包仅供本机验证 |
| 旧版对照与恢复 | [源码验证](#从源码验证真实宿主) · [原 19 包](#重建并切换至-du-包) · [Aspire 开发](#aspire-开发) | [早期工作区验收](../../openspec/changes/archive/2026-12-12-integrate-private-zero-workspace/receipt.md)初验模板 `cb3bceee`，后固定 `71281965`。回退主仓 `dc74a391` 对应模板 `a1f3c66b`，见[旧版 Aspire 源码调试记录](../../openspec/changes/archive/2026-12-12-add-zero-aspire-development/receipt.md) |

下方 Du 命令沿用 10.5.x 底座。公开预发布后的[私有模板 10.6 试用](zero-framework-10.6-trial.md)在 macOS ARM64 通过，见[应用验收回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)。按模板 `packaging/README.md` 的 10.6 段选择 `trialCandidate`，显式传 `ZERO_DU_VERSION=0.2.0-preview.z106.1`、`ZERO_DU_BATCH` 和封存的 `ZERO_DU_SHA256`，编排另设批次外空目录 `ZERO_DU_RECEIPTS`。切回旧批先取消试用版本和回执目录变量，恢复旧目录与指纹。新装和 21→21 回切按模板 `validation/runtime/README.md` 的 `trial.py` 和 `crossover.py` 执行。下文的 `rollback-du` 只回原 19 包。

## 查看各仓进度

在主仓根目录执行。第一行查看主仓、六个公开子模块与三个私仓的分支、改动项数和文件列表。后两行查看模板工作树和暂存区的具体差异。

```sh
python3 -B eng/zero_workspace.py --status
git -C abpzero.template diff
git -C abpzero.template diff --cached
```

查询不会取件或重置文件。每仓独立计数，子模块在主仓可另占一项。新增文件看 `??` 行。主仓自身的 Git 面板只显示其负责的文件，私仓的提交与推送在各自仓内进行。分仓清单仅供本地使用。

- VS Code 打开主仓目录。[工作区配置](../../.vscode/settings.json)显式扫描三个私仓，使用[搜索规则](../../.rgignore)进入源码目录，保留各仓内部忽略项。
- Rider 打开 `abpzero.template/AbpZeroTemplate.slnx`。在版本控制目录映射中可分别查看 Git 根。本机已配置主仓目录和模板解决方案，其他设备按实际检出添加根目录。迁移后先重新还原并构建，避免沿用含旧路径的生成文件。
- 新批次、缓存和验证输出放在主仓 `.local-runs/` 下的独占目录。历史 `.private/runs/` 的批次指纹和回执依赖原绝对路径，保留原位，禁止重签或覆盖。

## 从旧目录迁移

从旧版本升级时先结束使用旧路径的进程，检查三仓的 HEAD、暂存和未提交文件。确认主仓已采用新的忽略规则且目标不存在。把 `.private/` 下的 `abpzero.template`、`AbpCore` 和已选装的 `abpzero.utilities` 连同各自的 `.git` 原样移至主仓根目录，保留原权限。用上面的状态命令复查。如需回退，在目标空闲时将完整仓库移回原位，配套恢复相应脚本及配置。保留新旧两处运行材料。

初始化脚本检测到旧检出时会停止。已迁移且有本地修改时直接开发，勿重跑初始化。新检出固定模板 `9785de6c`，配套的观测校验、源码导出和 Du 批次脚本支持根目录布局。旧模板 `70c84baa` 的历史复验请使用当时的主仓版本和指南。

## 可观测性本机候选

下文初始化固定模板 `9785de6c`，其清单按 `committed` 校验经典子模块 `311742f3` 与主仓 gitlink。此前模板 `aec35f3b` 与经典仓 `d557e857` 的 17 项源码摘要保持不变。取件与验证见私有模板 `docs/observability-source.md`、`packaging/README.md` 和[候选回执](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md)。主树源码直接校验并引用协调仓经典子模块的两个工程，独立导出需另备同级经典源码，均用上游底座 10.5.1。缺件会失败。Du 的 `0.2.0-preview.obs1` 使用 21 个本机包，只有 Web.Host 引用新增两包。编排使用本轮 Dashboard 认证与动态回环 gRPC。独立运行可用 `ZeroLogging=Log4Net`、`OpenTelemetry__IsEnabled=false` 回退。原 19 包入口和旧配置保留。

已有本地候选差异时不要重跑初始化。按私有模板 `docs/aspire-development.md` 核对开发前提后，选择一种启动方式。隔离 Source 在协调仓根目录执行下列命令，已启动时直接[查询信号](framework-observability.md#从请求查三种信号)。开发 Source 用 Rider 打开 `abpzero.template/AbpZeroTemplate.slnx`，使用 Debug、AppHost 的 http 配置。旧组合请另在主仓 `dc74a391` 的干净目录运行当时的初始化脚本，取得模板 `a1f3c66b`，经典仓为 `17724930`。

```sh
cd abpzero.template && dotnet build AbpZeroTemplate.AppHost -c Debug && ZERO_MODE=Isolated python3 -B AbpZeroTemplate.AppHost/run.py
```

[本轮接入范围](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/zero-integration.md)与历史运行结果分别记录。2026-12-12 已在 macOS ARM64 分别验证开发 Source、隔离 Source 和隔离 Du。开发模式在 Rider 命中两处断点后，以同一实例重启复查原账号和遥测。复验时按模板 `docs/observability-source.md` 的 Dashboard 步骤验收。七步中健康和 Swagger 不计入业务量，新实例预期新增五次请求和五个耗时样本。只轮询健康端点后两项应保持不变。还需用登录和授权查询各自的 TraceId 核对唯一完成日志及服务端到 SQL 的父子关系。

## 初始化

从协调仓根目录执行，事先为 GitHub 和 Forgejo 配置 Git 访问权限。默认路径需要 GitHub 模板读取权及原 Forgejo AbpCore 的 SSH 读取权。选装时另需 Utilities 读取权。使用本机 Git 凭据管理，不把凭据放入 URL 或工作区文件。

```sh
git submodule update --init -- aspnetboilerplate
python3 -B eng/zero_workspace.py
python3 -B eng/zero_workspace.py --utilities
```

在干净主仓只跑新版源码时执行前两行即可，最后一行仅供选装。新检出固定在指定提交，开发时可从相应私仓创建工作分支。[初始化入口](../../eng/zero_workspace.py)锁定模板提交，模板内的 `eng/zero-workspace.json` 锁定其余输入。版本更新须先验证子仓提交可取和实际宿主，再更新对应上层记录。

| 本地独立仓 | 来源和用途 |
| --- | --- |
| `abpzero.template` | [模板私仓](https://github.com/dusdong/abpzero.template) 的维护提交，含 Web.Host、Migrator、六层制包及运行验证 |
| `AbpCore` | 原私有仓，和模板同级。源码对照取清单的 `source`，制包按 `pack` 读取独立 Git 对象 |
| `abpzero.utilities` | [Utilities 私仓](https://github.com/dusdong/abpzero.utilities) 的按需组件，只在选装时取得 |

只复用来源、推送目标、提交都正确且未修改的独立仓。拒绝符号链接、来源不符、不同版本、未提交和未跟踪的文件。失败时保留已完成的仓和本地文件。缺权或缺对象时先核对访问身份和上层锁定值，再重试。若目录被占用，在该仓查看 `git status --short`、`git remote -v` 和 `git rev-parse HEAD`，将需要保留的目录完整移到另一处受保护路径后重试。不要强制检出或清理产品工作树。

## Aspire 开发

本机候选的编排入口通过 Castle 使用 Serilog，独立运行默认保留 Log4Net。参见[三信号排查](framework-observability.md#从请求查三种信号)。以下是旧线对照。2026-12-12 在模板 `a1f3c66b` 的 Development/Source 检查中，控制台能查到 Web.Host PID 和启动输出，Dashboard 与未限定资源的 `aspire otel` 均查到 0 条结构化日志、0 条追踪，面板无指标。

完成初始化后，先阅读私有模板内的 `docs/aspire-development.md`，核对本机 Docker Unix socket、SQL Server Developer 许可、已有镜像和端口。实测环境为 macOS ARM64、SDK 11.0.100、目标 `net10.0`、Aspire 17.0.0。下方独立发布使用另一套 SDK。

在主仓根目录运行以下命令构建模板。子 Shell 结束后，当前终端仍在主仓根目录。

```sh
(
  set -eu
  cd abpzero.template
  dotnet build AbpZeroTemplate.slnx -c Debug -m:1 -nr:false
)
```

在 Rider 打开该解决方案，选择 `AbpZeroTemplate.AppHost` 的 `http` 配置并 Debug。七步脚本每次都会在开发库新增并保留合成租户管理员账号。只需验证 API 时优先用下文隔离模式。需要调试默认开发实例时，等待迁移成功和宿主健康后，在模板根执行 `python3 -uB validation/aspire/web.py zero-dev-local --debug` 触发登录和用户查询断点。

也可在模板根用 `aspire run --apphost AbpZeroTemplate.AppHost/AbpZeroTemplate.AppHost.csproj` 启动。默认 API 使用回环端口 48371。同路径已有实例时再次调用 CLI 可能停止原会话。并行验收请在模板根用 `ZERO_MODE=Isolated python3 -B AbpZeroTemplate.AppHost/run.py`。按模板指南核对本次运行标识后再定向清理。Du 模式另需已验证的双入口发布批次及预先保存的可信摘要。

初始化脚本只用于准备或复核固定版本，会拒绝本地改动或其他提交。日常调试直接使用当前模板。复核锁定组合请另用干净目录。详见[稳定规范](../../openspec/specs/zero-template-runtime/spec.md)、[技术设计](../../openspec/changes/archive/2026-12-12-add-zero-aspire-development/design.md)与[实测范围和回退](../../openspec/changes/archive/2026-12-12-add-zero-aspire-development/receipt.md)。

## 从源码验证真实宿主

下方两节仅在主仓 `dc74a391` 初始化后的独立旧版目录执行，保留当时的 `.private/` 路径。当前目录请使用[可观测性本机候选](#可观测性本机候选)中的入口。新版沿用源码验证命令，包与恢复按[候选独立发布与回退](#候选独立发布与回退)执行。

本轮环境为 macOS ARM64、Python 3.11 以上、.NET SDK 10.0.103、Docker 本地运行时。先查阅模板仓 `MIGRATION.md` 和 `validation/runtime/README.md`，确认允许使用相关组件和本机的 SQL Server Developer、Redis 镜像。请从主仓根目录执行下列命令，每次使用新的受限目录。脚本会短暂启动独立的 SQL Server、Redis 和真实后端，完成验证后停止，备份和回执留在该目录。

```sh
umask 077
root="$PWD"
mkdir -p "$root/.private/runs"
run="$(mktemp -d "$root/.private/runs/zero.XXXXXXXX")"
template="$root/.private/abpzero.template"
(
  set -eu
  cd "$template"
  python3 -B validation/runtime/build-source.py "$run/runtime" --template "$(git rev-parse HEAD)"
  project="$PWD/scripts/ZeroLoadedAssemblies/ZeroLoadedAssemblies.csproj"
  (cd "$run/runtime" && dotnet build "$project" -c Release -o "$run/du/hook" --artifacts-path "$run/du/build-hook")
  python3 -B validation/runtime/verify.py "$run/runtime" source --hook "$run/du/hook/ZeroLoadedAssemblies.dll"
)
```

验收使用专用新库和合成账号，只开放本机回环访问。实际部署要重新注入环境配置、许可与密钥。令牌加密口令改从 `ZERO_TOKEN_PASSPHRASE` 获取，原常量可能已被内联，旧消费方需要重新编译。轮换后按应用流程重新签发相关令牌。

## 重建并切换至 Du 包

从主仓根目录完成子模块初始化。模板清单中的 `candidate` 指定本轮独立批次。下列命令沿用上一步的 `root`、`template` 和 `run`，配置后在同一终端执行经典仓制包命令。复建时使用新的验收目录。

```sh
git submodule update --init --recursive
classic="$root/aspnetboilerplate"
abpcore="$root/.private/AbpCore"
manifest="$template/eng/zero-workspace.json"
version="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["candidate"])' "$manifest")"
(
  set -eu
  cd "$classic"
  expected="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["classic"])' "$manifest")"
  test "$(git rev-parse HEAD)" = "$expected"
  integrations="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["integrations"])' "$manifest")"
  git cat-file -e "$integrations^{commit}" 2>/dev/null || git fetch --no-tags --depth=1 origin "$integrations"
  mkdir -p "$run/tmp" "$run/feed"
  export TMPDIR="$run/tmp"
  python3 -B nupkg/pack-zero-extensions.py --abpcore "$abpcore" --artifacts "$run/framework" --output "$run/feed" --version "$version" --test
  python3 -B nupkg/pack-zero-integrations.py --output "$run/feed"
)
```

1. 在干净的经典框架输入上按 `aspnetboilerplate/nupkg/zero-extensions.md` 备齐五个扩展与八个集成包。经典仓使用 SDK 10.0.405。主仓已固定清单中 `classic` 对应的完整提交。使用上方命令核对实际检出，并在浅克隆缺少历史对象时按完整 SHA 补取。不要将其他开发中的框架版本混入构建。
2. 从模板仓按 `packaging/README.md` 使用该批独立的 `$run/feed` 制备六层，分别发布并校验两个入口。使用同一新候选版本贯穿五项扩展、六层和选装组件。八个集成包保留原版本。不得混合旧批次、覆盖已有包或把私有包上传公共源。
3. 保留源码备份并使用同一个 `run` 执行下列两次验证。最后一步把源码备份恢复到另一个独立实例，复查相同用户与迁移清单。按模板说明把装载记录和包内 DLL 摘要关联。

```sh
python3 -B "$template/validation/runtime/verify.py" "$run/runtime" du --hook "$run/du/hook/ZeroLoadedAssemblies.dll"
python3 -B "$template/validation/runtime/verify.py" "$run/runtime" recovery --hook "$run/du/hook/ZeroLoadedAssemblies.dll"
```

选装时先完成带 `--utilities` 的初始化，按 Utilities 仓 README 的选装段落执行。若要保持原 19 包源不变，先将它们复制到该批独立目录。以下命令中的 `version` 由本批五项扩展与模板实际版本确定。

```sh
mkdir "$run/optional-feed"
cp "$run"/feed/*.nupkg "$run/optional-feed/"
python3 -B "$root/.private/abpzero.utilities/validation/Optional/verify.py" \
  "$template" "$run/optional-feed" "$run/optional" --version "$version"
```

所有构建输入、包、缓存、运行回执和备份均按私有材料管理。仅源码验证需要原 AbpCore 检出参与模板编译。纯包消费时，真实入口从专用缓存和包源独立还原。

## 候选独立发布与回退

沿用源码验证的准备条件和新目录变量。下方为上文构建行，在新版模板根目录执行一次即可。脚本从协调仓经典子模块按摘要提取白名单，单独检出的模板需追加 `--classic "$classic"` 指定真实绝对路径。

```sh
python3 -B validation/runtime/build-source.py "$run/runtime" --template "$(git rev-parse HEAD)"
```

新版 Source 的 Web.Host 和 Migrator 分别还原 16 和 8 个工程。按私有模板 `packaging/README.md` 的可观测性候选流程，将版本换成 `observabilityCandidate`，核实两份新增归档并使用独立 21 包目录发布。准备装载钩子，按上文执行 source、du、recovery 三轮。第三轮将源码备份恢复到新实例，保留 Du 备份。

切回旧线时另建空目录，按模板 `validation/runtime/README.md` 从原提交和原清单重建 14 和 8 个工程，并在空缓存用原 19 包和原配置重新发布。用新版验证脚本的 `rollback-source` 和 `rollback-du` 分别恢复两份候选备份，复核旧迁移器、Log4Net、七步和原业务键。见[模板恢复回执](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p7b-模板独立发布和回退)。
