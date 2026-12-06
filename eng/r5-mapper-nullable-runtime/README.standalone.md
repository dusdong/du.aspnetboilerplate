# #4604 独立引擎验收

## 仅用 nuget.org 验收公开签后包

从包含本目录的普通克隆根目录执行。公开模式只需 Python 3、.NET SDK `10.0.404`、`Microsoft.NETCore.App 10.0.15`、系统证书信任、nuget.org 访问和独立可信记录中的签后 SHA-256。每段使用独立空缓存、仅含 nuget.org 的配置及精确包引用。脚本核对还原配置、包图、每个包的实际来源以及引擎仓库签名，再将签后主包、缓存选中资产、两个 Release 输出与探针进程的唯一实载 DLL 对账。

用已公开的 `14.0.1` 核验旧版基线。签后 SHA-256 取自 `packages["Du.AutoMapper"].downloadSha256`。[固定公开包证据](../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json)

```sh
mapper_evidence="$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-public.XXXXXX")"
python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py \
  --public --version 14.0.1 \
  --signed-package-sha256 e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4 \
  --output "$mapper_evidence/baseline"
```

入口退出 `0` 时，`report.json` 的 `stage` 为「公开旧版基线」。两例在构造 #4604 配置时观察到 `System.ArgumentException`，探针退出 `1`。另一进程使用正常旧配置，原地写入订单 `4604 / 1 / dispatch-confirmed`。

公开稳定版 `14.0.2` 的签后 SHA-256 已核对。下列命令使用 nuget.org 仓库加签后的整件摘要。[正式说明](../../docs/maintenance/r5-mapper-4604-release-notes.md#独立复跑公开包) · [校验附件](../../docs/maintenance/r5-mapper-4604-release-checksums.json)

```sh
mapper_evidence="$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-public.XXXXXX")"
python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py \
  --public --version 14.0.2 \
  --signed-package-sha256 1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180 \
  --output "$mapper_evidence/upgrade"
```

命令执行完整的 `14.0.1 → 14.0.2 → 14.0.1`。候选阶段应由同一 Mapper 得到两份目的实例，成员值为 `1` 和 `null`，并原地把订单数量从 `1` 更新为 `2`。回退阶段核对完整旧版闭包和预期的配置异常，新进程用正常旧配置读回 `4604 / 2 / dispatch-confirmed`。三段全部核对后才生成「签后稳定版三段验收」总报告。来源、摘要、实载、业务结果或包可用性有差异时退出 `2`，可查相应阶段的原始日志。准备阶段的公开 `14.0.1` 与 D 批本地结果分别按其阶段登记。

## 本地候选实包

主仓普通克隆可用候选主包、本地 NuGet 源、精确版号及独立取得的主包 SHA-256 演练直接引用。需要 Python 3、.NET SDK `10.0.404`、`Microsoft.NETCore.App 10.0.15`、系统证书信任与 nuget.org 访问。已在 macOS ARM64 验证。[子仓制包步骤](../../AutoMapper/src/AutoMapper/ApiCompat/README.r5.md#独立引擎预发行演练)

`14.0.2` 稳定版也在发行前用冻结主包通过同一入口。复验冻结实物时先核对独立交接的校验清单，再传入 `--version 14.0.2`、该批主包、专用源及清单中的摘要。[稳定包复验命令](../../docs/maintenance/r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) · [直接消费者安装和回退](../../docs/maintenance/r5-mapper-4604-standalone-release-plan.md#直接消费者安装与回退)

下面以冻结的 `14.0.2-local.1` 为例。将 `CANDIDATE_SOURCE` 指向含候选实物的本地源目录。该批主包 SHA-256 来自已验证的候选清单，清单独立摘要为 `23780212b9478d1fa2aca1400c7943e19476d4d1f2832159cc92e36b7b079eee`。改用其他预发行批次时，显式传入该批精确版本、主包、源和独立交接的摘要。

```sh
candidate_pkg="$CANDIDATE_SOURCE/Du.AutoMapper.14.0.2-local.1.nupkg"
candidate_sha=6036418ac0603f7c7620c732f973f8b6584ac05907238fe0f33b0cd703c9d63a
evidence="$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-direct.XXXXXX")"

python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py \
  --version 14.0.2-local.1 --package "$candidate_pkg" --source "$CANDIDATE_SOURCE" \
  --package-sha256 "$candidate_sha" --output "$evidence/upgrade"

python3 -B eng/r5-mapper-nullable-runtime/verify.py --repeat "$evidence/public"
```

三段各从独立空缓存还原，再以 Release 启动 #4604 和订单两个新进程。公开版 `14.0.1` 和回退仅用 nuget.org，候选阶段将 `Du.AutoMapper` 映射到本地源，三个 Microsoft.Extensions 依赖仍来自 nuget.org。每段核对实际来源、归档、包图、Release DLL 和进程唯一实载的引擎。#4604 在候选段用同一 Mapper 生成两个目的实例，记录成员值 `1` 和 `null`。订单 `4604` 从旧配置的数量 `1` 原地更新到 `2`，完整旧闭包在新进程读回 `4604 / 2 / dispatch-confirmed`。两个旧版 #4604 进程均应在配置构造阶段观察到 `System.ArgumentException`。

独立验收通过时退出 `0` 并产生 `report.json`。各段保留还原图、所用引擎主包、命令、UTC 时间、实际退出和原始输出。输入或执行有差异时退出 `2`，标准错误指出位置，开始演练后的失败另见 `failure.txt`。公开双轮入口及冻结断言见[基线说明](README.md)。

用已校验的公开旧主包复跑三项拒绝验证。测试在独立目录编译候选后，实际启动加载旧 DLL 的候选探针，从原始进程回执核对加载身份并检查验收拒绝原因。

```sh
python3 -B eng/r5-mapper-nullable-runtime/test_standalone.py \
  --version 14.0.2-local.1 --package "$candidate_pkg" --source "$CANDIDATE_SOURCE" \
  --package-sha256 "$candidate_sha" \
  --public-archive "$evidence/upgrade/baseline/du.automapper.14.0.1.nupkg" \
  --output "$evidence/rejections"
```

以已核对的 D 批主包作为换载测试输入，从新的输出目录复跑公开入口的拒绝路径。测试覆盖显式本地源、回退环境、配置中的额外源与回退目录、错误签后摘要和实载 DLL 错位。在 `14.0.2` 尚未公开时加上 `--unavailable`，也会真实还原并核对缺失精确版本的 `NU1102`。

```sh
mapper_evidence="$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-rejections.XXXXXX")"
python3 -B eng/r5-mapper-nullable-runtime/test_public.py \
  --replacement "${D_FROZEN_FEED:?请指定已校验的 D 批 feed 目录}/Du.AutoMapper.14.0.2.nupkg" \
  --replacement-sha256 d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9 \
  --output "$mapper_evidence/rejections"
```
