# 7.1 分仓取件与公开检出

2026-12-13，macOS 27.2.1 ARM64。以下为 GitHub 三仓专用分支 `codex/zero-10-6-trial` 的实际验收输入。本文与任务勾选在验收后补记。三仓默认分支未变。

| 仓库 | 提交 | 树 |
| --- | --- | --- |
| 公开主仓 | `c85a05dac04ac993fd453a9c9e1ced7bb04018c5` | `b0372ce5f853aeed419b1e67d49592f6bc7946b0` |
| 公开经典仓 | `311742f31181f4f18630df0d4f2e8d767572b1b8` | `221e6a2d909667ee6f3ed2834eef13bf612c81b1` |
| 私有模板 | `70c84baab9e80a99274f4923fd52525c2361838b` | `f0fca788a840f4f6fb8350ae84c6004afec04b74` |
| AbpCore 源码 | `8b8cef1ba7cbb37f6e648e1d95be82a0a435cad1` | `72a3bb1f1db645a6ab693fe6ad5d4ac41d5ff221` |

## 源码和两批实物

- 经典仓相对发布锚点 `d557e857` 只变更八个制包工具、测试和说明文件。两份已有说明差异留在原工作区。模板 `af4764b9` 接入试用批次，至 `70c84baa` 只新增信号验证脚本并更新操作文档。主仓 `b1a9e5f8` 接入经典指针，至本轮仅变动模板指针和文档。
- 主仓执行 `python3 -B eng/zero_workspace.py`，复用既有私有检出并核对来源、清洁度、固定提交和制包对象。模板清单与 `aec35f3b` 相比仅变动 `classic`、`trialCandidate` 和 `trialSha256`。按新旧清单分别读取对应经典提交中的 17 件，与现有源码和锁内摘要逐一比较一致。实际 `observability_source.py` 的 `collect` 在 committed 模式核对主仓 HEAD 的 gitlink 和 17 件，源码测试 15 项通过。
- 对照[旧批](baseline.md)和[试用批](template-packages.md)的封存索引，两批各 21 包通过 SHA-256 校验。分别用模板 `AbpZeroTemplate.AppHost/du.py` 携原路径和核准指纹复算，试用批显式指定 `--version=0.2.0-preview.z106.1`。两批原指纹匹配。对两批分别执行 `scripts/test_obs_batch.py`，副本缺件、同号篡改、残留项目引用、错源、重复提供方和发布文件不符均被拒绝。

## 主仓回归

主仓运行 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py`，CONF-01 定向 49/49，全套 689/689，失败、错误、跳过和加载错误均为 0，退出码 0。两个组分别计数。使用 Python 3.14.7、Git 2.55.0。根目录 SDK 为 11.0.100，NuGet 区间工具目录按 global.json 选定 10.0.404。OpenSpec 2.0.0 执行 `openspec-cn validate --all --strict --no-interactive`，23/23 通过。

本地复用了[维护工作流](../../../../.github/workflows/verify-maintenance-python.yml)的 Python 命令。工作流针对 main 推送，使用 macos-26、Python 3.12 和 .NET SDK 10.0.404。本轮为专用分支本机回归，未运行该 GitHub Actions 作业。

## 匿名递归检出

先核对六项登记路径、GitHub 公开属性和 HTTPS 地址，逐仓匿名查询 HEAD。使用独立空 HOME、空全局配置，禁用系统 Git 配置、凭据助手、交互与 HTTPS 以外的协议。以下命令中的目标目录仅供验收。

```sh
git clone --branch codex/zero-10-6-trial --single-branch --depth=1 \
  --recurse-submodules --shallow-submodules --jobs 2 --no-tags \
  https://github.com/dusdong/du.aspnetboilerplate.git public
git -C public ls-tree HEAD
git -C public submodule status --recursive
```

主仓提交与树均匹配。下表各项的 gitlink、匿名副本对应仓库的 HEAD 和递归状态一致，六项中只有经典仓相对 `44ef0ab8` 推进。七仓均无已跟踪差异或未跟踪文件，未引入 `.private` 或 `.local-release` 目录。

| 公开子模块 | 实际提交 |
| --- | --- |
| AutoMapper | `c83883c944a898cbaca4a86f1da5a9312dbadddf` |
| AutoMapper.Collection | `d22aaf58469d760502864fbb6f575b6505dd8334` |
| abp-ng2-module | `24adbe2222c0965c3957cc6b45a59f8eb1dd6001` |
| aspnetboilerplate | `311742f31181f4f18630df0d4f2e8d767572b1b8` |
| aspnetboilerplate-samples | `19de4d9f0c2caaeb69af31a52fe3633d37750c15` |
| module-zero-core-template | `91dffff659ce485207874b7f74af7e726d79d412` |

## 验收边界

首次公开浅克隆和按固定 SHA 补取子模块均成功。本次验证覆盖公开分支的当前组合，不覆盖完整历史克隆或私仓全新检出。初次接入后又由 P5 更新的三份文件按各自提交核验。原批未重制，原 19 包沿用[既有对照](baseline.md)。业务入口、源码锁内容和消费包未变，本阶段沿用[独立消费](template-packages.md)、[新装](install.md)、[跨代回切](rollback.md)及[编排](aspire.md)实测，未重启数据库或宿主。本文不作版本选择或发布决定。
