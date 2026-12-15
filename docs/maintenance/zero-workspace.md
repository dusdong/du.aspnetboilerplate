# 在开发仓中运行私有 Zero 后端

[统一源码线](unified-framework-source.md#106-源码交接)从开发仓初始化。接入 Web Resources 后默认十仓，选装 Utilities 后十一仓，Source 直接引用经典框架。保留旧十一仓目录供原锁恢复。当前公开组合为[发行仓和七个子模块](dapper-web-resources.md)。下述命令和路径只用于其对应的历史版本。

旧组合中发行仓与三个私有组件同级，发行仓保留六个公开子模块和匿名递归检出。普通克隆、公开构建和 CI 都无需私有访问权。

| 用途 | 从哪里开始 | 当前状态 |
| --- | --- | --- |
| 复验已接入的自研组件 | [源码覆盖复核](#源码覆盖复核) · [正式接入验收](../../openspec/changes/archive/2026-12-14-ensure-zero-abp-source-coverage/adoption.md) | 当前 `independent.2` 有 23 件私包，另用 10 件公开签后包。原厂对照 `z106.1` 有 21 件私包 |
| 复核本地服务补丁 | [两条回退路径](../../openspec/changes/archive/2026-12-14-update-dotnet10-servicing-packages/design.md#两条独立回退路径) · [运行要求](../../openspec/specs/zero-template-runtime/spec.md#requirement-同一服务补丁候选须分别回到两个封存起点) | [本地候选](../validation/dotnet10-nuget-servicing.md)仅用 `independent.4` 及对应 Source，须显式传入同批清单和独立摘要。下方旧命令只适用于各自已登记的组合 |
| 在 Rider 调试登录和用户查询 | [启动本机候选](#可观测性本机候选) · [核对日志、追踪与指标](framework-observability.md#从请求查三种信号) | [历史调试组合](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p8b-固定组合与交付)含经典仓 `161aa6d1`。在主仓 `47f7fd6d` 可复核该组合 |
| 复验源码、Du 包与恢复 | [候选独立发布与回退](#候选独立发布与回退) | [旧观测批三种编排模式](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p6-第二次返修后复验)沿用验收批次，21 包仅供本机验证 |
| 旧版对照与恢复 | [源码验证](#从源码验证真实宿主) · [原 19 包](#重建并切换至-du-包) · [Aspire 开发](#aspire-开发) | [早期工作区验收](../../openspec/changes/archive/2026-12-12-integrate-private-zero-workspace/receipt.md)保留初验和后续固定版本。回退使用主仓 `dc74a391` 对应的模板，见[旧版 Aspire 源码调试记录](../../openspec/changes/archive/2026-12-12-add-zero-aspire-development/receipt.md) |

下方旧版与可观测性候选的 Du 命令沿用 10.5.x 底座。公开预发布后的[私有模板 10.6 试用](zero-framework-10.6-trial.md)在 macOS ARM64 通过，见[应用验收回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)。按模板 `packaging/README.md` 的 10.6 段选择 `trialCandidate`，显式传 `ZERO_DU_VERSION=0.2.0-preview.z106.1`、`ZERO_DU_BATCH` 和封存的 `ZERO_DU_SHA256`，编排另设批次外空目录 `ZERO_DU_RECEIPTS`。当前工作树切回任何历史批次均须显式指定对应版本、原目录与原指纹，不可省略版本让工具猜测。新装和 21→21 回切按模板 `validation/runtime/README.md` 的 `trial.py` 和 `crossover.py` 执行。下文的 `rollback-du` 只回原 19 包。

## 查看各仓进度

在私有开发仓根目录执行。第一条命令只读列出开发仓、三个私有子模块、发行仓及其六个子模块，按仓显示分支、提交与改动。第二条核对版本和来源，不重置工作树。发行仓内的同名脚本用 `--status` 查看本层进度和已有旧检出，独立初始化仍使用[旧版锁](#旧版独立检出)。下列 `--check` 只在开发仓根使用。

```sh
python3 -B eng/zero_workspace.py --status
python3 -B eng/zero_workspace.py --check
git -C abpzero.template diff
git -C abpzero.template diff --cached
```

VS Code 打开开发仓，Rider 打开模板解决方案并映射各 Git 根。新批次写入开发仓的 `.local-runs/`。已封存的历史批次只按原绝对路径和原指纹复验，不得重签或覆盖。

## 从旧目录迁移

先停止使用旧路径的进程，备份各仓本地改动、未跟踪文件与历史材料。保留发行仓的六个原有子模块，把三个私仓连同各自 Git 历史移至与发行仓同级的空闲位置，按开发仓的版本组合核对。已迁移工作树有改动时只查看状态和校验版本，先重新还原构建。回退使用迁移前保留的组合，避免覆盖在途工作。

## 源码覆盖复核

开发仓固定发行仓和三个私有组件，发行仓固定六个公开子模块。开发仓校验两层 gitlink、实际来源及模板提交里的消费清单。发行仓的独立初始化锁只服务于旧版。校验版本和来源不证明工作树改动已交付，勿重新初始化已有改动的检出。

具备访问权和原件的维护者从原开发仓的模板根运行第一组。从已交付组合的新模板检出根运行第二组，需完整干净的两层检出和 Utilities，先将 `ORIGINAL` 设为原开发仓的物理绝对路径。Python 3.11 以上，输出均用原开发仓下的新目录。

```sh
runs=$(cd ../.local-runs && pwd -P) || exit 1
python3 -B scripts/verify_current_coverage.py --output "$runs/current-recheck"
```

```sh
python3 -B scripts/verify_current_coverage.py --evidence-workspace "${ORIGINAL:?}" \
  --output "$ORIGINAL/.local-runs/checkout-recheck"
```

复算只核留存材料。新检出模式还核两边提交、来源、工具和实际输入，从新检出运行 Source 核对，原位置复核 Du 和选装证据。退出 1 表示缺证或待交付，2 表示异常。须单独核对未决项和远端取件。

- **Source** 默认直接引用独立 Core 和 Web。按模板复验指南核对冻结输入。指定模板历史提交的导出只证明相应版本。
- **Du** 六层选 `0.2.0-preview.independent.2`，两库选 `0.1.0-preview.independent.2`，仅显式本机制包。独立发布和隔离编排使用同一清单。编排设置 `ZERO_MODE=Isolated`、`ZERO_INPUT=Du`、`ZERO_DU_VERSION=0.2.0-preview.independent.2`、核准的 `ZERO_DU_BATCH` 和 `ZERO_DU_SHA256`，另设批次外的空目录 `ZERO_DU_RECEIPTS`。
- **回退** 停写后按原清单、指纹与配置整批切回含原厂 5.1.0 的 `0.2.0-preview.z106.1`，保留其适用许可。分别核对新装和回退，不单换 DLL、不降库、不以旧备份覆盖原库。

**裁定前的交付记录。** 第二批两个客户端均完成 .NET 10 还原与编译，两组真实宿主的八次确定身份拒绝均为 HTTP 401。独立业务、隔离编排、原厂同库回切和异库恢复均按本批复验。该组合交付后，远端全新检出 11 仓及公开匿名检出 7 仓均通过复核，17 项工作区回归与 133 项专项测试全部通过，无跳过。联合复算退出 1，无工具错误或待交付输入，仅旧 19 件与 obs1 仍缺历史证据。首批两张失败图和八次 500 单独保留。

**本次独立检出满足服务补丁的源码前提。** 复核两层指针和来源，17 项工作区回归与 135 项专项测试通过，无跳过。留存的实测记录及当期消费、选装、复用、原厂对照与实际回退均已核对，未重跑业务。仅 aspire1 原 19 件双入口原清单、图、包和发布物及 obs1 原制包前后完整导出永久缺证，均未验证。保留 Du 分项退出 1，联合入口另列两项历史例外，独立检出退出 0，无其他缺口或待交付输入。普通模式退出 1。发现原件或输入、用途变化须复核。该结论只适用于补丁前基线。新组合另见[本地综合验收](../validation/dotnet10-nuget-servicing.md#组合复核与下游试用)。详见[接入证据与验收边界](../../openspec/changes/archive/2026-12-14-ensure-zero-abp-source-coverage/adoption.md)。

后续候选需要新清单、独立输入和本批实测记录。当前联合工具绑定 `independent.2`，新候选须另核。继续由开发仓四个直属指针、发行仓六个公开指针和模板消费清单确定组合，保留发行仓 `eng/zero_workspace.py` 中旧版初始化的 `REVISION`。

## 可观测性本机候选

旧版独立初始化按发行仓脚本的 `REVISION` 固定模板。当前版本由开发仓 gitlink 指定，模板清单按 `committed` 校验经典子模块 `311742f3` 与主仓 gitlink。此前模板与经典仓 `d557e857` 的 17 项源码摘要保持不变。取件与验证见私有模板 `docs/observability-source.md`、`packaging/README.md` 和[候选回执](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md)。开发仓从发行仓的经典子模块引用并校验两个工程，独立导出需另备同级经典源码，均用上游底座 10.5.1。缺件会失败。Du 的 `0.2.0-preview.obs1` 使用 21 个本机包，只有 Web.Host 引用新增两包。编排使用本轮 Dashboard 认证与动态回环 gRPC。独立运行可用 `ZeroLogging=Log4Net`、`OpenTelemetry__IsEnabled=false` 回退。原 19 包入口和旧配置保留。

已有本地候选差异时不要重跑初始化。按私有模板 `docs/aspire-development.md` 核对开发前提后，选择一种启动方式。隔离 Source 在私有开发仓根目录执行下列命令，已启动时直接[查询信号](framework-observability.md#从请求查三种信号)。开发 Source 用 Rider 打开 `abpzero.template/AbpZeroTemplate.slnx`，使用 Debug、AppHost 的 http 配置。旧组合请另在主仓 `dc74a391` 的干净目录运行当时的初始化脚本，取得模板 `a1f3c66b`，经典仓为 `17724930`。

```sh
cd abpzero.template && dotnet build AbpZeroTemplate.AppHost -c Debug && ZERO_MODE=Isolated python3 -B AbpZeroTemplate.AppHost/run.py
```

[本轮接入范围](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/zero-integration.md)与历史运行结果分别记录。2026-12-12 已在 macOS ARM64 分别验证开发 Source、隔离 Source 和隔离 Du。开发模式在 Rider 命中两处断点后，以同一实例重启复查原账号和遥测。复验时按模板 `docs/observability-source.md` 的 Dashboard 步骤验收。七步中健康和 Swagger 不计入业务量，新实例预期新增五次请求和五个耗时样本。只轮询健康端点后两项应保持不变。还需用登录和授权查询各自的 TraceId 核对唯一完成日志及服务端到 SQL 的父子关系。

## 初始化

从干净的私有开发仓根目录运行 `python3 -B eng/zero_workspace.py`，选装 Utilities 时追加 `--utilities`。也可通过 Git 递归克隆整个开发仓。开发仓固定发行仓及私有子模块的提交，发行仓固定七个公开组件。模板位于 `abpzero.template/`，经典源码位于 `du.aspnetboilerplate/aspnetboilerplate/`。缺少私仓权限时仍可独立使用发行仓。

### 旧版独立检出

以下用法仅供尚未接入外层开发仓的旧工作区。嵌套的发行仓拒绝重复初始化。

从独立发行仓根目录执行，事先为 GitHub 和 Forgejo 配置 Git 访问权限。默认路径需要 GitHub 模板读取权及原 Forgejo AbpCore 的 SSH 读取权。选装时另需 Utilities 读取权。使用本机 Git 凭据管理，不把凭据放入 URL 或工作区文件。

```sh
git submodule update --init -- aspnetboilerplate
python3 -B eng/zero_workspace.py
python3 -B eng/zero_workspace.py --utilities
```

在干净主仓只取锁定源码时执行前两行即可，最后一行仅供选装。新检出固定在指定提交，开发时可从相应私仓创建工作分支。[初始化入口](../../eng/zero_workspace.py)锁定模板提交，模板内的 `eng/zero-workspace.json` 锁定其余输入。版本更新须先验证子仓提交可取和实际宿主，再更新对应上层记录。

| 本地独立仓 | 来源和用途 |
| --- | --- |
| `abpzero.template` | 模板私仓的维护提交，含 Web.Host、Migrator、六层制包及运行验证 |
| `AbpCore` | 原私有仓，和模板同级。源码对照取清单的 `source`，制包按 `pack` 读取独立 Git 对象 |
| `abpzero.utilities` | Utilities 私仓的按需组件，只在选装时取得 |

只复用来源、推送目标、提交都正确且未修改的独立仓。拒绝符号链接、来源不符、不同版本、未提交和未跟踪的文件。失败时保留已完成的仓和本地文件。缺权或缺对象时先核对访问身份和上层锁定值，再重试。若目录被占用，在该仓查看 `git status --short`、`git remote -v` 和 `git rev-parse HEAD`，将需要保留的目录完整移到另一处受保护路径后重试。不要强制检出或清理产品工作树。

## Aspire 开发

本机候选的编排入口通过 Castle 使用 Serilog，独立运行默认保留 Log4Net。参见[三信号排查](framework-observability.md#从请求查三种信号)。以下是旧线对照。2026-12-12 在回退模板的 Development/Source 检查中，控制台能查到 Web.Host PID 和启动输出，Dashboard 与未限定资源的 `aspire otel` 均查到 0 条结构化日志、0 条追踪，面板无指标。

完成初始化后，先阅读私有模板内的 `docs/aspire-development.md`，核对本机 Docker Unix socket、SQL Server Developer 许可、已有镜像和端口。实测环境为 macOS ARM64、SDK 11.0.100、目标 `net10.0`、Aspire 17.0.0。下方独立发布使用另一套 SDK。

在私有开发仓根目录运行以下命令构建模板。子 Shell 结束后仍在开发仓根目录。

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

先从发行仓用 `git show dc74a391:eng/zero_workspace.py` 查出 `REVISION` 完整值，赋给 `LEGACY_TEMPLATE`。下方两节仅在主仓 `dc74a391` 初始化后的独立旧版目录执行，保留当时的 `.private/` 路径。须使用独立的新环境，禁止在迁移前封存的目录写入。当前目录请使用[可观测性本机候选](#可观测性本机候选)中的入口。历史观测批沿用源码验证命令，包与恢复按[候选独立发布与回退](#候选独立发布与回退)执行。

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
  python3 -B validation/runtime/build-source.py "$run/runtime" --template "${LEGACY_TEMPLATE:?}"
  project="$PWD/scripts/ZeroLoadedAssemblies/ZeroLoadedAssemblies.csproj"
  (cd "$run/runtime" && dotnet build "$project" -c Release -o "$run/du/hook" --artifacts-path "$run/du/build-hook")
  python3 -B validation/runtime/verify.py "$run/runtime" source --hook "$run/du/hook/ZeroLoadedAssemblies.dll"
)
```

验收使用专用新库和合成账号，只开放本机回环访问。实际部署要重新注入环境配置、许可与密钥。令牌加密口令改从 `ZERO_TOKEN_PASSPHRASE` 获取，原常量可能已被内联，旧消费方需要重新编译。轮换后按应用流程重新签发相关令牌。

## 重建并切换至 Du 包

本节只复验原 19 包批次。在该批锁定的历史主仓提交中初始化子模块，经典仓源码和脚本均取模板清单指定的 `classic` 提交。当前工作树不制备旧五包。模板清单中的 `candidate` 指定旧版本。下列命令沿用上一步的 `root`、`template` 和 `run`，配置后在同一终端执行经典仓制包命令。复建时使用新的验收目录。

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

沿用源码验证的准备条件和新目录变量。此处从发行仓用 `git show 47f7fd6d:eng/zero_workspace.py` 查出 `REVISION` 完整值，赋给 `OBS_TEMPLATE`。下方为上文构建行，仅在已配套经典仓 `161aa6d1` 的历史环境运行。当前发行仓锁定 `311742f3`，无法直接验证下列旧观测批。使用带 `--template` 的导出脚本，从发行仓经典子模块按摘要提取白名单，单独检出的模板需另备同级 AbpCore 并追加 `--classic "$classic"` 指定真实绝对路径。

```sh
python3 -B validation/runtime/build-source.py "$run/runtime" --template "${OBS_TEMPLATE:?}"
```

历史观测批 Source 的 Web.Host 和 Migrator 分别还原 16 和 8 个工程。按私有模板 `packaging/README.md` 的可观测性候选流程，将版本换成 `observabilityCandidate`，核实两份新增归档并使用独立 21 包目录发布。准备装载钩子，按上文执行 source、du、recovery 三轮。第三轮将源码备份恢复到新实例，保留 Du 备份。

切回旧线时另建空目录，按模板 `validation/runtime/README.md` 从原提交和原清单重建 14 和 8 个工程，并在空缓存用原 19 包和原配置重新发布。用新版验证脚本的 `rollback-source` 和 `rollback-du` 分别恢复两份候选备份，复核旧迁移器、Log4Net、七步和原业务键。见[模板恢复回执](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p7b-模板独立发布和回退)。
