# Design

## Context

固定入口 `eng/replay_r5_window_samples.py` 先复算四份输出，再独立核验 Core。现场两代清单按既有索引验读，历史组目前只确认图清单可读。匹配器把图清单摘要写入输出，因此输入字节的变化即使不影响图的解析，也会在后续 `cmp` 触发失配。三次匹配子进程和 Core 共用 SDK 的区间判断，快照差异比较只用 Python。四组的字节对照均调用 `cmp`。Core 在 `field9` 未通过逐字节对照时仍可从原件复核公告并对照历史分析。[窗口入口](../../../../eng/replay_r5_window_samples.py) · [图匹配器](../../../../eng/match_r5_nuget_consumer_graphs.py) · [已交付的普通克隆验收](../../../../docs/maintenance/r5-window-source-replay.md#普通克隆验收记录)

## Goals / Non-Goals

- 两包各自交付复跑说明与定向回归，以普通克隆和外置保管材料核对基线、受影响行及独立通过的结果。
- 实施范围止于既有复核流程的输入核验与失败报告。历史材料、归档回执、区间计算规则与公开发行均沿用已交付版本。维护决定和来源检查点仍以原人工窗口为准。[原窗口各来源与接续点](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#来源与接续)

## Decisions

### 第一包 · 历史清单身份

在历史组的输入核验处，复用现有字节验读能力，按已发布的独立 SHA-256 核对 `materials/graphs/manifest.json`。该摘要来自历史图指南的 A 批独立摘要表，可复用为仓内受控值并就地注明出处。A 批移交的 `SHA256SUMS` 仍可用于验读该批全部原件。单个清单的判定直接使用已发布摘要，并且不依赖任何窗口留存输出可读或可比对。[A 批独立摘要](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)

原件为 34,098 字节，SHA-256 为 `eecca266492044734baa06a1866ac5bbce307faae26d1274194b3014097976c7`。副本在末尾只增加一个 LF，解析值相同，SHA-256 为 `0a65987b949af9045710768d730efb6e64307117da705d6278f70758258efd06`。验收要求在 `old` 匹配前阻止这一副本，留下 `stage=input`、历史清单引用、历史 A 批保管人和两项 `null` 退出码。原清单通过时仍逐项核对留存件。对真实留存输出缺件或失配，沿用 `stage=comparison`、窗口文件引用和窗口保管人。

### 第二包 · 本机缺工具

在实际依赖该工具的环节识别 `PATH` 中缺失的命令。保留脚本间的调用和真实子进程退出信息。匹配子进程正常启动后因缺 `dotnet` 返回 `1`，其 `commandExit` 仍为 `1`。未执行的 `cmp` 保留 `null`。Core 要说明未核实的是依赖要求与两源公告的版本区间，保留已经取得的图、映射或快照证据，未完成的公告核验不得登记成零命中或已验证。快照差异可以独立完成。对 `cmp` 的缺失在比较环节报告，四份复算和 Core 独立核验照常进行。

报告保留原有 `status`、三个输出行阶段和两个退出码字段。已确认的本机缺工具情况可增加 `tool`，使用既有 `custodian` 值 `本次复核执行者`，输出行继续标示 `stage=replay` 或 `stage=comparison`。Core 在缺 `dotnet` 时可用 `stage=versioning` 表示受阻环节。诊断写明命令及具体的下一步，例如在复核进程的 `PATH` 提供 `dotnet` 并核对 SDK。成功和真实材料错误的报告沿原有结构，匹配器的报告和 CLI 参数继续对现有调用者适用。全局工具前置会阻断快照差异、未比对的复算输出或独立 Core 核验，因此按环节处理。

### 复现与独立验收

新建普通克隆，分别核对开工基线和两包候选的提交或候选文件摘要。在仓根使用 Python 3.12、SDK `10.0.404` 和 `cmp`，按公开指南向四个来源取得同批材料，把 `window_materials`、`samples_materials`、`history_materials` 和 `site_materials` 设为外置目录的绝对路径。原件先按公开指南核查摘要。运行在断网环境，并限制读取原实施工作树。[取件和原命令](../../../../docs/maintenance/r5-window-source-replay.md#现场-core-子图与四份-nuget-输出)

下面在同一个 `sh` 会话执行。若 Python 3.12 未加入 `PATH`，先将 `R5_REPLAY_PYTHON` 设为其可执行文件的绝对路径，每次调用生成新的独立空目录。第一次运行原件作为正例。第一包另跑两个材料副本，第二包再以原件分别限制两个工具。保留每次生成的 JSON、输出文件和进程退出码。

```sh
python=${R5_REPLAY_PYTHON:-$(command -v python3.12)}
"$python" --version
scratch=$(mktemp -d)
run_replay() {
  output=$(mktemp -d "$scratch/output.XXXXXX") || return
  if "$@" -I -B eng/replay_r5_window_samples.py \
    --window-materials "$window_materials" \
    --samples-materials "$samples_materials" \
    --history-materials "$history_materials" \
    --site-materials "$site_materials" \
    --output "$output" > "$output.samples-replay.json"; then
    status=0
  else
    status=$?
  fi
  printf '%s %s\n' "$status" "$output.samples-replay.json"
}
run_replay "$python"
```

第一包将历史图目录和窗口目录各复制一份，每次只改其中一件。历史反例只调用窗口工具所需的 A 批图目录，留存对照反例保留窗口原目录布局和原 `SHA256SUMS`，用同批另一份留存输出替换 `nuget-old.json`。两次调用只切换对应输入根。

```sh
mkdir -p "$scratch/history/materials"
cp -R "$history_materials/materials/graphs" "$scratch/history/materials/graphs"
printf '\n' >> "$scratch/history/materials/graphs/manifest.json"
history_materials="$scratch/history" run_replay "$python"

cp -R "$window_materials" "$scratch/window"
cp "$scratch/window/packages/nuget-field9.json" "$scratch/window/packages/nuget-old.json"
window_materials="$scratch/window" run_replay "$python"
```

第二包为每次对照用独立的 `PATH` 目录，保留原 `PATH` 上其余可执行文件的查找顺序和目标。将所选 Python 的绝对路径传给同一公开命令。正常调用先确认本机能找到两个工具。针对上述目录的 `PATH` 赋值只作用于单次调用。

```sh
command -v dotnet
command -v cmp
"$python" -I -B - "$scratch" <<'PY' || exit
from pathlib import Path
import os
import shutil
import sys

scratch = Path(sys.argv[1])
for tool in ("dotnet", "cmp"):
    assert shutil.which(tool), f"基线 PATH 中缺少 {tool}"
    target = scratch / f"no-{tool}"
    target.mkdir()
    for directory in map(Path, os.get_exec_path()):
        if not directory.is_dir():
            continue
        for source in directory.absolute().iterdir():
            link = target / source.name
            if (source.name != tool and os.access(source, os.X_OK) and source.is_file()
                    and not link.is_symlink()):
                link.symlink_to(source)
    assert shutil.which(tool, path=str(target)) is None
    sibling = "cmp" if tool == "dotnet" else "dotnet"
    assert shutil.which(sibling, path=str(target))
PY
PATH="$scratch/no-dotnet" run_replay "$python"
PATH="$scratch/no-cmp" run_replay "$python"
```

| 对照 | 对应候选应取得的结果 |
| --- | --- |
| 正常材料和工具 | 退出 `0`，四组 `status=verified` 且退出码均为 `0/0`，逐份核对原字节数和 SHA-256。Core 保留 48 个包、76 条边及公告命中 `1+3`，且原历史分析和本次现场匹配可对账。 |
| 历史清单加 LF | 第一包可验。退出 `1`，`old` 为 `input`，两码均为 `null`，指向历史清单、摘要失配及 A 批保管人。其余三组和 Core 仍通过。 |
| 窗口留存 `nuget-old.json` 被替换 | 第一包可验。退出 `1`，`old` 为 `comparison`，退出码 `0/1`，指向留存件及窗口保管人。其余三组和 Core 仍通过。 |
| 仅缺 `dotnet` | 第二包可验。退出 `1`，`diff` 保留 `0/0` 并通过。三组匹配记 `1/null`，Core 区间待核实。相关诊断指出工具、环节和执行者。 |
| 仅缺 `cmp` | 第二包可验。退出 `1`，四份复算都保留 `0/null`，明确待字节对照及执行者。Core 的 `1+3` 及原历史分析对账仍可通过。`recomputedField9Matches` 为 `null`。 |

## Risks / Trade-offs

- 第一包的信任输入是已发布的 A 批摘要。对照材料缺损仍应独立报错，不能用替换后的留存输出确认所用历史清单身份。
- 第二包针对已证实的工具缺失路径。SDK 构建失败、无效区间、原件缺失和字节失配仍使用各自诊断，需要时保留底层错误。失败行的责任人可能改变，公开指南需同时解释本机问题和取件问题。
- 既有全套 `479/479` 是上轮交付证据。最新基线对照在本机原工作树断网取得，尚无本变更的普通克隆候选结果。每包随验收记录输入提交或候选摘要、环境、实际命令、原始结果、退出码及待核范围。[已交付证据](../2026-12-07-verify-r5-window-source-replay/tasks.md#实施验收与原件交接) · [本次基线观察](../../../../docs/maintenance/r0-r5-review-findings-2026-12-07.md#窗口原件复核的两项诊断问题)
