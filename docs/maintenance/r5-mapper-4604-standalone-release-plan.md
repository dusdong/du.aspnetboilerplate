# R5 AutoMapper #4604 独立引擎发行计划

**`Du.AutoMapper 14.0.2` 已公开，正式发行 8/8。** 首批覆盖直接引用引擎的消费者。公开 Collection `11.0.1` 及两版适配器 `10.5.4`、`10.5.2` 均精确依赖 `14.0.1`。[公开 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [四个入口的包图](r5-mapper-4604-release-scope.md#各入口能取得什么) · [安装与回退](#直接消费者安装与回退)

## 批次与依赖

12 月 6 日发行后复审已完成。直接引擎的公开验收通过，当前和历史适配器仍精确依赖旧引擎 `14.0.1`。适配器专项完成双版公开输入准备（1/4），两版维护机严格还原均因第三方签名链诊断退出 `1`，包侧各自暂不能判定。采用方可独立指定本版目标宿主，由该环境负责人接续复验。[两版适配器的回执与分工](r5-adapter-strict-restore.md#2026-12-06-维护机对照及分版决定) · [十个入口的原决定](r5-public-patch-review.md#十个入口的维护包判定)

| 批次 | 何时可做 | 负责人交付与验收 |
| --- | --- | --- |
| A · 评估归档与 Git 清单 | 本地完成 | 主仓已将 4/4 评估的一项需求、三个场景同步至 `maintenance-release-review`，归档并核对双向链接。以评估轮和本轮初态为基线的逐仓清单见主仓 Git 目录下 `r5-4604-standalone/A/handoff.md`，Git 交付前按当时工作树复跑。[评估归档](../../openspec/changes/archive/2026-12-05-assess-r5-mapper-patch-release-scope/tasks.md) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-映射补丁的发行建议可追溯到各消费路径) |
| B · 本地制包与消费演练 | 本地通过，制备 1.1–1.2 | 普通克隆制备了 `14.0.2-local.2` 主包及符号包，历史 `--r5` 仍生成 `14.0.1`，两次 ApiCompat 均为零项差异。冻结候选与新制候选分别通过三段冷还原。同一 Mapper 得到目的实例和值 `1`、`null`，回退读回原订单。错版、错摘要和真实换载旧 DLL 均被拒绝。原项目直接构建及公开双轮回执也已复验。[普通克隆复跑](../../eng/r5-mapper-nullable-runtime/README.standalone.md) · [制备任务](../../openspec/changes/archive/2026-12-05-prepare-r5-standalone-mapper-release/tasks.md) |
| C · 发行流程离线演练 | 离线通过，当时发行 2/8 | 冻结候选的实际主包和符号包通过 9 项离线检查，历史六件批次通过 23 项回归。模拟远端已受理但本地无回执、主包或符号索引延迟时，各件只受理一次，续查期间重复上传为零。真实 OIDC、上传和公开读回在 E 批执行。[离线复跑与回执](r5-mapper-4604-release-rehearsal.md) · [发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md) |
| D · 正式制包与待发验收 | 发行前冻结，制备 6/6 已归档 | 从干净的 AutoMapper 生产提交制备主包、符号包并冻结。独立重建的 DLL/PDB 字节相同，普通 Release 和制包 Release 对签后 `14.0.1` 的双向 ApiCompat 均为 0 项。正式主包通过三阶段严格冷还原，已从独立目录回读归档和证据。[待发实物及复验](#稳定包待发清单与复验) · [制备任务 2.1–3.2](../../openspec/changes/archive/2026-12-05-prepare-r5-standalone-mapper-release/tasks.md) · [候选验收稳定规范](../../openspec/specs/release-candidate-verification/spec.md#requirement-独立映射引擎的待发归档可由直接消费者验证) |
| E · 公开发行与签后回读 | 正式发行 8/8 已本地归档。两仓协调提交已交付，R0 同提交复跑通过，首轮原因未定。 | 主包签后验签及成员对账、官方 PDB 核对、公开三段消费和 GitHub Release 匿名读回均通过。[公开 Release 回执](r5-mapper-4604-public-handoff.md#公开-release-回执) · [协调提交复核](r0-coordinator-ci-2026-12-05.md) · [正式发行归档](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md) · [归档后的待交付范围](r5-mapper-4604-publication-readiness.md#归档后的待交付范围) |

2026-12-05，主仓 Git 目录下的 `r5-4604-standalone/{A,B,C,D}/handoff.md` 分别登记各批原始证据。生产提交 `c83883c9` 和主仓协调提交 `dbde3ccc` 的推送、远端检出、gitlink 与三项 CI 回执登记在同目录的 `git-delivery/handoff.md`。[两仓交付结果](r5-mapper-4604-public-handoff.md#两仓交付与公开发行的顺序)

## 稳定包待发清单与复验

2026-12-05 07:13 UTC 核查 NuGet `Du.AutoMapper 14.0.2`。V3 索引及注册记录经 CDN 重定向回读，索引列出 `14.0.0`、`14.0.1`，新版本注册和归档均未找到。独立 V2 版本查询为 HTTP 404，对照 `14.0.1` 为 HTTP 200。拟用主仓标签 `v10.5.5` 在本地与 GitHub 引用查询均未找到。主仓 GitHub `main` 与本地 `112db068704c4b2747cab4e3d46719f68e314270` 一致，该提交及索引的 AutoMapper gitlink 仍是旧版 `54f6277af80783e5d07e896f75df0dcc0c4b4502`。这是制包时的预检结果。协调提交后来已交付，正式标签和工作流目标已复核。[正式标签与草稿回执](r5-mapper-4604-public-handoff.md#附注标签与双包草稿回执) · [NuGet V3](https://api.nuget.org/v3-flatcontainer/du.automapper/index.json) · [NuGet 14.0.1 对照](https://www.nuget.org/packages/Du.AutoMapper/14.0.1) · [GitHub 标签引用](https://api.github.com/repos/dusdong/du.aspnetboilerplate/git/ref/tags/v10.5.5)

生产提交为 `c83883c944a898cbaca4a86f1da5a9312dbadddf`，树为 `4a2272b0066b30acd445efd52936854db54bd27b`。本次实际环境为 macOS 27.2.1 ARM64、SDK `10.0.404`。引擎为 `net8.0`，单元测试为 `net9.0`，独立消费者为 `net10.0` 且实载运行时 `10.0.15`。交付目录为主仓 Git 目录下 `r5-4604-standalone/D/delivery`，独立清单 SHA-256 为 `bd0d9de80a5bee328cd56e82c0ca8a62bd3c8d57bfcd1cf977a1418d66ca203c`，另存于相邻的 `manifest.sha256` 及交接回执。

| 待发归档 | 字节数 | SHA-256 |
| --- | ---: | --- |
| `Du.AutoMapper.14.0.2.nupkg` | 136524 | `d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9` |
| `Du.AutoMapper.14.0.2.snupkg` | 148606 | `619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9` |

在主仓根目录复制运行整个代码块。它先用独立摘要核对清单，再以清单记录校验验证器和主包。只有通过校验的验证器副本才会执行。任一步失败都会停止，消费回执保存在输出目录。

```sh
# DU_MAPPER_DELIVERY 指向收到的交付目录。DU_MAPPER_MANIFEST_SHA256 由独立回执提供。
(
  set -eu
  bundle=${DU_MAPPER_DELIVERY:?请指定交付目录}
  manifest_sha=${DU_MAPPER_MANIFEST_SHA256:?请提供独立取得的清单 SHA-256}
  evidence=$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-14.0.2.XXXXXX")
  main_package=feed/Du.AutoMapper.14.0.2.nupkg
  main_sha=$(python3 -I -B - "$bundle" "$manifest_sha" "$main_package" "$evidence/verify.py" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

bundle, manifest_sha, main_package, verifier_copy = sys.argv[1:]
bundle = Path(bundle)
raw = (bundle / "manifest.json").read_bytes()
if hashlib.sha256(raw).hexdigest() != manifest_sha:
    sys.exit("manifest.json 的独立 SHA-256 不符")
manifest = json.loads(raw)

def read_checked(path, entry):
    data = (bundle / path).read_bytes()
    if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        sys.exit(f"{path} 的长度或 SHA-256 与清单不符")
    return data

verified_script = read_checked("verify.py", manifest["evidence"]["verify.py"])
main_entry = manifest["archives"]["main"]
if main_entry["path"] != main_package:
    sys.exit("待发主包路径与清单不符")
read_checked(main_package, main_entry)
Path(verifier_copy).write_bytes(verified_script)
print(main_entry["sha256"])
PY
  )
  python3 -I -B "$evidence/verify.py" "$bundle" "$manifest_sha"
  python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py \
    --version 14.0.2 --package "$bundle/$main_package" \
    --source "$bundle/feed" --package-sha256 "$main_sha" --output "$evidence/upgrade"
  printf '复验证据目录 %s\n' "$evidence"
)
```

从同一生产提交重建，须使用普通克隆且 `origin` 为 `https://github.com/dusdong/AutoMapper.git`。从该维护仓库检出 `c83883c944a898cbaca4a86f1da5a9312dbadddf`，核对工作树干净后再执行重建。`REFERENCE_NUPKG` 为固定 AutoMapper 13.0.0 主包的绝对路径，SHA-256 为 `8ac567aa1ef2ecb44d02583432754e1a57cb64ac2bea3ef01966d25c27c7d621`。进入所检出的子仓根目录执行 `sh src/AutoMapper/ApiCompat/pack-r3-engine.sh --r5-stable 14.0.2 "$REFERENCE_NUPKG" "$BUILD_ROOT/stable"`，其中 `BUILD_ROOT` 是工作树外的新目录。普通 Release、重建和 ApiCompat 入口见[子仓制包说明](../../AutoMapper/src/AutoMapper/ApiCompat/README.r5.md#独立引擎稳定版制备)。独立重建实物用于核对 DLL/PDB，发行方沿用交接清单指定的归档字节。

## 直接消费者安装与回退

从已工作的 `Du.AutoMapper [14.0.1]` 项目开始。留存升级前的项目引用、`NuGet.Config`、`packages.lock.json`（如使用锁文件）、可启动映射配置和已部署版本。将直接引用或中央 `PackageVersion` 改为精确 `[14.0.2]`。

本地验收使用收到的冻结主包。为本地 `feed/` 配置一个专用源，并用 `packageSourceMapping` 将 `Du.AutoMapper` 只分配给该源。将其余依赖留在原来的可信源。代表性消费者使用 nuget.org `https://api.nuget.org/v3/index.json` 提供全部三个 Microsoft.Extensions 依赖。留存映射后，以新的缓存还原、构建和启动。

直接探针的最小源配置如下。将路径替换为交付目录下 `feed/` 的绝对路径。实际项目有更多依赖时，在现有配置保留它们的源和包映射。

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" protocolVersion="3" />
    <add key="mapper-stable" value="/absolute/path/to/delivery/feed" />
  </packageSources>
  <fallbackPackageFolders><clear /></fallbackPackageFolders>
  <packageSourceMapping>
    <packageSource key="nuget.org">
      <package pattern="Microsoft.Extensions.Options" />
      <package pattern="Microsoft.Extensions.DependencyInjection.Abstractions" />
      <package pattern="Microsoft.Extensions.Primitives" />
    </packageSource>
    <packageSource key="mapper-stable">
      <package pattern="Du.AutoMapper" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

```sh
cache=$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-cache.XXXXXX")
export NUGET_PACKAGES="$cache/packages" NUGET_HTTP_CACHE_PATH="$cache/http"
export DOTNET_NUGET_SIGNATURE_VERIFICATION=true
dotnet restore "$DU_MAPPER_PROJECT" --configfile "$DU_MAPPER_NUGET_CONFIG" --force --no-http-cache
dotnet build "$DU_MAPPER_PROJECT" -c Release --no-restore
```

采用已公开的签后包时，从项目的 nuget.org 源还原同一精确引用。[公开安装与签后校验](r5-mapper-4604-release-notes.md#直接引用者升级) 采用方项目若还有专用源，保留原有来源和包映射。升级前核对实际依赖图是否直接采用新引擎。验证使用 #4604 的同一 Mapper 对 `"1"`、`null` 各得到目的实例及值 `1`、`null`，并检查既有对象更新和业务持久化。

回退时先停止新版进程。恢复升级前的可启动映射配置、`Du.AutoMapper [14.0.1]` 精确引用、源与锁文件，移除本次专用本地源。重新执行上述还原和构建命令，让 `mktemp` 创建新的缓存，并让 `DU_MAPPER_NUGET_CONFIG` 指向恢复的配置。有锁文件时在还原命令加 `--locked-mode`。代表性旧闭包为 `Du.AutoMapper [14.0.1]` 加 `Microsoft.Extensions.Options`、`Microsoft.Extensions.DependencyInjection.Abstractions`、`Microsoft.Extensions.Primitives` 各 `8.0.0`，均来自 nuget.org。随后启动新进程，使用同一数据源读回升级期间更新的既有业务记录。代表性订单回执为 `4604 / 2 / dispatch-confirmed`。旧版重新启用 #4604 时两例均在构造 `MapperConfiguration` 抛出 `System.ArgumentException`，业务回退应使用先前已能启动的配置。

## 验收读数与范围变更

- **修复与回退。** 正式实物和签后实物各验一次。对同一 Mapper 的输入 `"1"` 和 `null`，均须生成目的实例，值分别为整数 `1` 和 `null`。旧配置恢复后在新进程读回同一订单 `4604 / 2 / dispatch-confirmed`。在旧闭包重新启用 #4604，两例均应在构造配置时抛出 `System.ArgumentException`。[原始消费与回退结果](r5-mapper-4604-patch-plan.md#2026-12-05-本地候选验收)
- **联动或暂缓。** 如选联动，先取得实际根包、宿主、精确包图和业务基线。直接 Collection 至少需要两个包 ID，每条适配器路径至少需要三个，并按对应内核实测严格还原、启动、集合更新、投影和回退。两版旧适配器的时间戳链异常保留原宿主条件。如选暂缓，保留本地候选、摘要及回退证据，待具体采用需求或新证据出现再续。[联动成本](r5-mapper-4604-release-scope.md#各下游入口的最少变更) · [验签记录](r5-mapper-4604-release-scope.md#两版适配器的严格还原)
- **独立维护事项。** 实际采用方迁移当前为 1/5，收到应用修订或发布物、两代 Host/Migrator 资料、已确认隔离库、可恢复备份及同租户业务键后从 1.2 接续。维护窗口、运行环境公告与其他条件事项沿各自检查点推进。[现场准备](r5-site-runtime-migration.md#实际采用方的准备记录) · [维护总计划](du-abp-maintenance-plan.md#可批量下达的-r5-工作)
