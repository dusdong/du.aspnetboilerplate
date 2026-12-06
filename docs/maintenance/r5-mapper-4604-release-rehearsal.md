# R5 AutoMapper #4604 独立发行演练

离线演练使用前序冻结的 `Du.AutoMapper 14.0.2-local.1`。实际主包和符号包各一件，逐件核对 nuspec、文件名、长度、SHA-256 和包内 DLL 或 PDB。演练输入登记候选清单 SHA-256 `23780212b9478d1fa2aca1400c7943e19476d4d1f2832159cc92e36b7b079eee`，以及制包基点和补丁。仓库中的演练输入有独立 SHA-256。[演练输入](../../eng/tests/r5_standalone_mapper_rehearsal.json)

| 实际冻结归档 | SHA-256 |
| --- | --- |
| `Du.AutoMapper.14.0.2-local.1.nupkg` | `6036418ac0603f7c7620c732f973f8b6584ac05907238fe0f33b0cd703c9d63a` |
| `Du.AutoMapper.14.0.2-local.1.snupkg` | `d6e1b5033a93bbe0e76eef6071ac93136349edf69f7893e0ddadecf710c64dab` |

演练以实际主仓基点 `112db068704c4b2747cab4e3d46719f68e314270` 和提交中记录的 AutoMapper 基点 `54f6277af80783e5d07e896f75df0dcc0c4b4502` 模拟协调和生产提交。候选实物还包含演练输入所列补丁，生产提交待正式制备时确认。`.github/workflows/publish-r5-standalone-mapper.yml`、`main`、`nuget-r5`、附注标签 `r5-mapper-4604-local-rehearsal`、草稿 `7100` 及对应登录、附件、单件运行 ID 均用于本地协议替身。真实发行使用另行核定的工作流、Git 交付、授权和正式冻结输入。[发行与签后验收任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)

## 离线复跑

从包含演练源码的主仓根目录执行，使用 Python 3.10 或更新版本。`--candidate-root` 指向冻结候选清单所在目录，保留清单、两件归档、来源补丁和 `portablePdbBinding` 证据登记的相对路径。原始验收机上的冻结根目录为 `.git/r5-4604-local-candidate/B`。`--output` 须是候选目录之外尚未存在的路径。

```sh
python3 -B eng/tests/rehearse_r5_standalone_mapper.py \
  --candidate-root .git/r5-4604-local-candidate/B \
  --inputs-sha256 f490d20f4cdbec283ec342d1be9e6444f6a692f5d0894678e4a566e6054e0d28 \
  --output .git/r5-4604-standalone/C/rehearsal-replay -v
```

入口复用既有意向持久化、仅登录回读、草稿附件放行、运行身份、托管准备及受理收据机制。只在本地替身中模拟 GitHub、OIDC 和 NuGet，仓库签名为模拟标记，符号身份来自前序冻结的 DLL/PDB 调试标识，并核对实际回读字节。独立输入仅在此演练入口使用。

`rehearsal-queue.json` 记录绑定的目标、独立候选清单摘要和两件文件。每种情形单独保留 `progress.json`、模拟运行、模拟受理与 `counts.json`。`receive-attempts.jsonl` 从替身接收入口记录实际调用次数，`transfers.json` 记录已受理实物和索引状态。中断续查在每次操作前重新载入持久记录，主包和符号均随原运行续查。

## 验收结果

2026-12-05 在 macOS ARM64 上的离线演练通过 9 项。主包在模拟签后下载和冻结成员逐项一致后，符号才获放行。主包与符号分别在模拟远端受理而本地收据缺失时继续等待读回，索引恢复后复验通过。正常和中断续查各受理主包 1 次、符号包 1 次，重复上传为 0。错误批次、摘要或多余附件阻止放行。上传步骤跳过时须先取得未开始的回执并完成查证。证据不明、冲突收据、签后成员或 PDB 不符时保持冻结并禁止重传。历史 `v10.5.2` 六件批次离线核验通过，原发行回归另通过 23 项。
