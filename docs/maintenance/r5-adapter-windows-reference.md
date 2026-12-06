# 两版适配器的 Windows 参考机验收

2026 年 12 月 6 日，两版公开适配器均在 UTM Windows 11 专业版 26H2（`26300.9974`）ARM64 参考机完成严格冷还原和最小映射验证。随后指定的 `10.5.4` macOS ARM64 目标严格还原退出 1，`10.5.2` 待指定宿主。两版包侧决定均为暂不能判定。关系型投影和 #4604 应用配置另有入口。[三平台代表包对照](r5-adapter-follow-up.md#b--macos-同字节验签结果) · [采用方专项](r5-adapter-strict-restore.md) · [归档任务](../../openspec/changes/archive/2026-12-06-verify-r5-adapter-windows-reference/tasks.md)

## 参考机分版结果

两版输入都来自普通公开克隆 `03b934b9876041d6ba1632913461c5f93fce4fd3`，使用原生 `win-arm64` SDK `10.0.404`、实际共享运行时 `10.0.15`，目标为 `net10.0`。各版独立使用空缓存、显式开启进程级 NuGet 验签，唯一源为 nuget.org，清除回退目录。还原和详细验签日志显示 .NET 选用 Windows 默认签名及时间戳信任库，吊销沿用正常在线校验，告警规则保持默认。

| 唯一根包 | 实际内核 | 2026-12-06 正式 UTC | 参考机阶段退出码 | 采用方目标宿主 |
| --- | --- | --- | --- | --- |
| `Du.Abp.AutoMapper [10.5.4]` | `Du.Abp 10.5.4` | 06:36:49–06:37:58 | 严格还原 0，适配器／内核／Collection／引擎验签各 0，Release 构建 0，业务探针 0 | 待指定，包侧暂不能判定 |
| `Du.Abp.AutoMapper [10.5.2]` | `Du.Abp 10.5.1` | 06:32:29–06:36:55 | 严格还原 0，适配器／内核／Collection／引擎验签各 0，Release 构建 0，业务探针 0 | 待指定，包侧暂不能判定 |

各版最终均为 30 包、40 条依赖边，与历史同版成功业务图逐项一致。适配器精确依赖表中内核、`Du.AutoMapper.Collection [11.0.1]` 和 `Du.AutoMapper [14.0.1]`，Collection 同样精确依赖该引擎。两轮各有 34 件下载归档，其中 `Castle.Core 4.4.0/5.1.0`、`Microsoft.Extensions.Options 8.0.0`、`System.Diagnostics.EventLog 6.0.0` 未进入最终图。四包签后摘要命中历史实物，所选 DLL 在包中、缓存、Release 输出及进程中的 SHA-256 一致，各自在 `Default` 唯一实载。Castle 解析、实例和静态映射通过。集合和键 10 的原对象保持引用，键 10 更新、30 插入、20 移除。[历史签后摘要与选中资产](r5-mapper-4604-release-scope.md#两版适配器的严格还原)

取证路径均相对于维护机 Git 目录的 `r5-adapter-windows-reference-20261206`。可按下列身份向维护方取得原件或脱敏副本。普通克隆可按本页步骤独立复跑。

| 版本 | 原件位置 | SHA-256 |
| --- | --- | --- |
| 10.5.4 | `C-10.5.4/evidence-index.json`，正式轮在 `C-10.5.4/retry2/guest/` | 索引 `fff66987ec2ae1ff72628441b5497327e92c4a3cb1aeb9e1a2da841040e34887`，资产图 `5146a5f793a52a41797739e796feac2ba53cccb1d59d99da68cba26fbc2127fa`，探针 `e2bd9e1e97535c5a32304df84c69982a6b13449acb197a9bb311ef4387e40cdc` |
| 10.5.2 | `C-10.5.2/evidence.sha256`，正式轮在 `C-10.5.2/guest/` | 索引 `7bc34d4f18f3280bcf8059906b3b3748c6e3954a3ef4df4e1560df34f3c83446`，资产图 `6f1b9fa73ab25420cade4acec41457f280b3cb26ab8fa638b4c13d39284b413d`，探针 `3873c8b8f8e94b0f8087a058cb88a5d3cf626ddc27832aa5268873b835ac0cca` |

10.5.4 首次还原日志显示成功，采集脚本漏记原生退出码。验证采集能区分退出 0 和 17 后，用新的消费者目录和全空缓存开始正式轮。正式轮还原退出 0。随后修正归档定位和摘要封存，继续使用正式轮同一资产图和缓存。10.5.2 首次仅在写入完成标志时遇到包装脚本转换错误，从已存的原生命令回执恢复标志，再沿用该轮资产和缓存完成后续阶段。10.5.2 严格还原只执行一次。

## 分阶段收件标准

1. **还原前。** 逐版保存五件文件和摘要，记录 OS／进程架构、实际 SDK 和运行时、包源、签名信任、吊销和告警设置。预检和正式轮使用独立缓存。
2. **严格还原及验签。** 从全空缓存还原，保存日志、原生退出和当轮资产图。成功图应核对四条精确边、每包实选版本及 DLL 资产。对四件签后归档核对 SHA-256、仓库签名、时间戳及所选成员。失败轮保留实际尝试下载的包、留下的归档或残图、原始诊断及未执行的阶段。
3. **同轮构建及业务。** 用同一还原资产执行 Release 构建及探针。逐件核对包内、缓存、输出与实载文件的路径和 SHA-256。探针先写 JSON 再检查实例数，验收须同时核对真实退出码、四件程序集在 `Default` 唯一实载、实际运行时和业务结果。[探针断言](../../validation/automapper-minimal/Program.cs)

## 从普通克隆复跑 Windows 参考轮

在普通公开主仓克隆的根目录使用 PowerShell 7.4 或更新版。先使 `dotnet` 指向原生 Windows ARM64 SDK `10.0.404`，确认其安装提供 `Microsoft.NETCore.App 10.0.15`。记录 `Get-CimInstance Win32_OperatingSystem`、`Get-CimInstance Win32_Processor`、`dotnet --info` 和 `dotnet --list-runtimes`，另存预检日志。还原前确认进程级环境没有额外源、回退目录、信任、告警或吊销覆盖。

每版打开独立 PowerShell 进程，执行以下片段。第二版只需将首行改为 `$version = '10.5.2'`。PowerShell 7.4 起，原生命令直接重定向到文件时保留字节。通过 Git 对象取文件可避免检出时的行尾转换。若本地普通克隆尚无指定提交，先执行 `git fetch origin`。

```powershell
$version = '10.5.4'
$commit = '03b934b9876041d6ba1632913461c5f93fce4fd3'
$root = Join-Path ([IO.Path]::GetTempPath()) ('DuR5Win-' + $version + '-' + [guid]::NewGuid())
$consumer = (New-Item -ItemType Directory (Join-Path $root consumer) -ErrorAction Stop).FullName
$template = 'eng/r5-mapper-nullable-runtime'
$inputs = [ordered]@{
    'Consumer.csproj' = "$template/Consumer.csproj"
    'global.json' = "$template/global.json"
    'NuGet.Config' = "$template/NuGet.Config"
    'Program.cs' = 'validation/automapper-minimal/Program.cs'
    'ProbeModule.cs' = 'validation/automapper/ProbeModule.cs'
}
foreach ($file in $inputs.Keys) {
    $output = Join-Path $consumer $file
    & git cat-file blob "${commit}:$($inputs[$file])" > $output
    if ($LASTEXITCODE -ne 0) { throw "无法读取 Git 对象 $file" }
}
$project = Join-Path $consumer 'Consumer.csproj'
$text = [IO.File]::ReadAllText($project).
    Replace('<Nullable>enable</Nullable>', '<Nullable>annotations</Nullable>').
    Replace('Include="Du.AutoMapper" Version="[14.0.1]"', ('Include="Du.Abp.AutoMapper" Version="[{0}]"' -f $version))
[IO.File]::WriteAllText($project, $text, [Text.UTF8Encoding]::new($false))
Get-ChildItem -LiteralPath $consumer -File | Get-FileHash -Algorithm SHA256 |
    Format-Table -AutoSize | Out-String -Width 4096 | Tee-Object (Join-Path $root inputs.log)
```

先对照五件输入的 SHA-256。表中项目文件需匹配本版。其余四件两版共用，五件均为 LF、无 BOM。

| 文件 | SHA-256 |
| --- | --- |
| `Consumer.csproj` 10.5.4 | `e7ea6afa05db74e6e676a69433d62c3ddc51ac7a00634c4ac52128dc31ea2350` |
| `Consumer.csproj` 10.5.2 | `7cd4fa8f8dfa19e1249a3931c3c87c98a024623387ed897f25233162ac8c83ee` |
| `global.json` | `1611fd8a78391a91ae11893b73f5eb4ab1ba64787a6d492d025a2ca5767de380` |
| `NuGet.Config` | `8e15dc51d7cb8145c214d2a9e0800d4a02979f3d0fca2bf10e860814387c116b` |
| `Program.cs` | `d61b0de3e16b035fb97d3e9c232c5d02a2970f33ab40bc9d02226596b4566c8e` |
| `ProbeModule.cs` | `d01ec5750d53c8a6cbd24a43e49976b0b6cabc1ab992598399e1695d54849ccd` |

五件吻合后继续。每个原生命令结束时立即记录 `$LASTEXITCODE`。日志、命令、工作目录、UTC 与退出值在 `$root`，正式阶段开始前记录空目录和唯一配置。

```powershell
Set-Location -LiteralPath $consumer
$dotnet = (Get-Command dotnet.exe -CommandType Application -ErrorAction Stop).Source
$cache = [ordered]@{
    NUGET_PACKAGES = 'packages'
    NUGET_HTTP_CACHE_PATH = 'http'
    NUGET_SCRATCH = 'scratch'
    NUGET_PLUGINS_CACHE_PATH = 'plugins'
    DOTNET_CLI_HOME = 'cli'
    TEMP = 'tmp'
}
$empty = foreach ($key in $cache.Keys) {
    $path = (New-Item -ItemType Directory (Join-Path $root $cache[$key]) -ErrorAction Stop).FullName
    [Environment]::SetEnvironmentVariable($key, $path, 'Process')
    [pscustomobject]@{ variable = $key; path = $path; count = @(Get-ChildItem -LiteralPath $path -Force).Count }
}
$empty | ConvertTo-Json | Set-Content (Join-Path $root 'cache-before.json')
if (@($empty | Where-Object { $_.count -ne 0 }).Count -ne 0) {
    throw '正式缓存必须为空'
}
$env:TMP = $env:TEMP
$env:DOTNET_NUGET_SIGNATURE_VERIFICATION = 'true'

function Invoke-Receipt([string]$name, [string[]]$arguments) {
    $PSNativeCommandUseErrorActionPreference = $false
    $start = [datetime]::UtcNow
    & $dotnet @arguments > (Join-Path $root "$name.stdout") 2> (Join-Path $root "$name.stderr")
    $code = $LASTEXITCODE
    @{
        command = $dotnet; arguments = $arguments; cwd = (Get-Location).Path
        startUtc = $start.ToString('o'); endUtc = [datetime]::UtcNow.ToString('o'); exitCode = $code
    } | ConvertTo-Json | Set-Content (Join-Path $root "$name.command.json")
    if ($code -ne 0) { throw "$name 退出 $code，诊断见 $root" }
}
Invoke-Receipt restore @('restore', 'Consumer.csproj', '--configfile', 'NuGet.Config',
    '--no-http-cache', '--force', '--disable-build-servers', '--verbosity', 'normal')
```

从 `obj/project.assets.json` 的 `project.restore.sources` 读回唯一源 `https://api.nuget.org/v3/index.json`，确认为本轮还原。以下片段读取实选版本、统计包与边并打印四个包的资产。图有差异时保留完整图，列出实际增减的包、边和资产。

```powershell
$assetPath = 'obj/project.assets.json'
$assetHash = (Get-FileHash $assetPath).Hash
$assets = Get-Content -Raw $assetPath | ConvertFrom-Json -AsHashtable
$sources = @($assets.project.restore.sources.Keys)
if ($sources.Count -ne 1 -or $sources[0] -ne 'https://api.nuget.org/v3/index.json') {
    throw '实际还原包源与预期不符'
}
$graph = $assets.targets['net10.0']
$kernel = if ($version -eq '10.5.4') { '10.5.4' } else { '10.5.1' }
$adapterKey = "Du.Abp.AutoMapper/$version"
$collectionKey = 'Du.AutoMapper.Collection/11.0.1'
$engineKey = 'Du.AutoMapper/14.0.1'
$files = [ordered]@{
    $adapterKey = 'lib/net9.0/Abp.AutoMapper.dll'
    "Du.Abp/$kernel" = 'lib/net10.0/Abp.dll'
    $collectionKey = 'lib/net8.0/AutoMapper.Collection.dll'
    $engineKey = 'lib/net8.0/AutoMapper.dll'
}
$deps = $graph[$adapterKey].dependencies
if ($deps['Du.Abp'] -ne "[$kernel]" -or $deps['Du.AutoMapper.Collection'] -ne '[11.0.1]' -or
    $deps['Du.AutoMapper'] -ne '[14.0.1]' -or $graph[$collectionKey].dependencies['Du.AutoMapper'] -ne '[14.0.1]') {
    throw '四条精确依赖边与预期不符'
}
$edges = ($graph.Values | ForEach-Object { $_.dependencies.Count } | Measure-Object -Sum).Sum
"包数 $($graph.Count)，依赖边数 $edges"
foreach ($key in $files.Keys) {
    $member = $files[$key]
    if ($member -notin $graph[$key].compile.Keys -or $member -notin $graph[$key].runtime.Keys) {
        throw "$key 选中资产失配"
    }
    $packagePath = Join-Path $env:NUGET_PACKAGES $assets.libraries[$key].path
    $id, $v = $key.ToLowerInvariant().Split('/')
    $archive = Join-Path $packagePath "$id.$v.nupkg"
    Invoke-Receipt "verify-$id" @('nuget', 'verify', $archive, '--all', '--verbosity', 'detailed',
        '--configfile', 'NuGet.Config')
    Get-FileHash -LiteralPath $archive
}
```

从验签输出核对四件 nuget.org 仓库主签名和时间戳。将四件 nupkg 的 SHA-256 与历史签后表逐件对照，通过后继续。下面使用同一资产构建、运行并核对 DLL。包内成员直接从 nupkg 读取，避免将缓存文件当作包内证据。[历史签后摘要与选中资产](r5-mapper-4604-release-scope.md#两版适配器的严格还原)

```powershell
Invoke-Receipt build @('build', 'Consumer.csproj', '-c', 'Release', '--no-restore')
Invoke-Receipt probe @('bin/Release/net10.0/Consumer.dll', 'probe.json')
if ((Get-FileHash $assetPath).Hash -ne $assetHash) { throw '消费资产图已变化' }
$report = Get-Content -Raw probe.json | ConvertFrom-Json
foreach ($key in $files.Keys) {
    $member = $files[$key]
    $id, $v = $key.ToLowerInvariant().Split('/')
    $name = [IO.Path]::GetFileNameWithoutExtension($member)
    $packagePath = Join-Path $env:NUGET_PACKAGES $assets.libraries[$key].path
    $zip = [IO.Compression.ZipFile]::OpenRead((Join-Path $packagePath "$id.$v.nupkg"))
    try {
        $stream = $zip.GetEntry($member).Open()
        try { $zipHash = (Get-FileHash -InputStream $stream).Hash }
        finally { $stream.Dispose() }
    }
    finally { $zip.Dispose() }
    $cacheHash = (Get-FileHash (Join-Path $packagePath $member)).Hash
    $release = Get-FileHash "bin/Release/net10.0/$name.dll"
    $loaded = @($report.assemblies | Where-Object Name -eq $name)
    if ($loaded.Count -ne 1 -or $loaded[0].LoadContext -ne 'Default' -or
        $loaded[0].Path -ne $release.Path -or $loaded[0].Sha256 -ne $release.Hash -or
        $zipHash -ne $cacheHash -or $zipHash -ne $release.Hash) {
        throw "$name 包内、缓存、Release 或进程资产失配"
    }
    $release
}
$report.environment
$report.mapping | ConvertTo-Json -Depth 5
```

保存原始资产图、验签日志、`probe.json` 和四件归档及所选资产的摘要。探针应报告 `.NET 10.0.15`、`win-arm64` 和 `Abp.AutoMapper.AutoMapperObjectMapper`。集合为 `10:updated`、`30:inserted`，静态结果为 `10:updated`。实例和引用保留由探针本身断言。失败时以本轮已采集的原生命令和原件填写本版状态。

## 同期维护工作

| 负责人 | 启动条件和交付结果 |
| --- | --- |
| Git 交付负责人 | 上一轮回执回归归档已随 `7ab557108c6cfebba1c1c1b1229ccb8c672fcb00` 推送。该 SHA 仅触发维护工具 Python 回归，CONF-01 49/49、FULL 422/422 均通过。本轮 Windows 参考验收已本地归档，Git 交付待办理。[上轮归档台账](../../openspec/changes/archive/2026-12-06-cover-r5-adapter-receipt-replay/tasks.md) · [GitHub Actions 47617795763](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47617795763) |
| 采用方和宿主负责人 | 任一版提供版本、用途、负责人及脱敏宿主标识或资料路径，即可从原专项 2.1 或 2.2 开始；参考机试验与现场验收可以同时进行。[按版本收件](r5-adapter-follow-up.md#采用方到件后按版本执行) |
| 部署与维护负责人 | 实际应用、两代 Host/Migrator、隔离库、可恢复备份及同租户业务键到齐，启动迁移 1.2。AUTH-02 按单侧可信到件办理。下次维护窗口或实质事件从各来源独立检查点续查；下游发包、跨实例恢复 D 和冻结 ERROR-01 沿既有条件排期。[现场准备](r5-site-runtime-migration.md#实际采用方的准备记录) · [条件事项](r5-post-release-review-2026-12-06.md#有触发条件的工作) · [来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) |
