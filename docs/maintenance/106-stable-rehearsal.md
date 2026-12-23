# 10.6 稳定候选逐件离线演练

[本机入口](../../eng/rehearse_106_stable_release.py)只检查 10.6 签前原件和本次演练进度。它不读取凭据、不登录、不上传，也不提供切换为真实发行的选项。即便 52 件全部演练，`actionsAllowed` 仍为 `false`。实际身份见[独立的仅登录检查](106-stable-login.md)，正式发行另外审批。

## 准备与查看

在发行仓根使用 Python 3.12+ 和本地 Git。确保本地具有[制备提交及经典仓生产对象](../../openspec/changes/archive/2026-12-23-prepare-106-stable-packages/tasks.md#2026-12-23-正式候选签前冻结)。入口固定该节的版本表、签前清单 SHA-256，每次调用均执行[完整签前复验](prepare-106-stable-packages.md#签前复验与冻结)。缺少对象即停止。

- `SELECTED` 指向交接目录，内含原始 `manifest.json`、`feed/` 和 `symbols/`。`VERSIONS` 指向本批原始 `versions.json`。历史件、预览和临时签名件均不得替代。
- `RECORDS` 指向交接目录外、本次演练专用的新空目录。续演时沿用同一目录。不要放入日志、旧账本或正式回执，命令输出也应保存在别处。

首次演练先建独立目录，再只读查看。续演时跳过建目录。

```sh
set -eu
mkdir "$RECORDS"
tool=eng/rehearse_106_stable_release.py
python3 -B "$tool" --selected "$SELECTED" --versions "$VERSIONS" --records "$RECORDS"
```

`archives` 按前置顺序列出 26 对实物。主包的 `dependencies` 共 40 条精确受控依赖，符号的前置是同版主包。已签 Du.AutoMapper 14.0.2 计入 27 个主包的核对范围，原符号证据单独保留，两件均只复用。空目录应显示 `completed: 0`，`next` 指向 Du.Abp 10.6.0 主包。

## 显式演练一件

核对 `next` 与独立留存的路径、种类和 SHA-256。首件示例只会新增 `01.json`。

```sh
python3 -B "$tool" --selected "$SELECTED" --versions "$VERSIONS" --records "$RECORDS" \
  --archive feed/Du.Abp.10.6.0.nupkg \
  --sha256 7be6d20ca0adba4b76bfa036e4999a452820cac26a44c65a42b7f4acf277dc0a
```

首件成功后，`completed` 为 1，下一件应为 `symbols/Du.Abp.10.6.0.snupkg`。每次都要单独指定相对路径与摘要。第 52 件成功后 `next` 为 `null`，不再接受选择。

## 中断或失败

- 中断后先用查看命令复核连续记录。若已写完，按新的 `next` 接续。禁止自动重试。
- 错批、错序、摘要不符、重复选择或参数错误时非零退出。检查原件与输入，不得改写历史证据。记录损坏、断号或混入其他文件时保留现场，另取空目录重新演练。
- 演练目录只用于单人本机接续，无法证明末尾记录未被人为删除。它不替代正式授权、上传意向、受理回读、公开验签和消费验收。既有[隔离签名与实包消费](106-signed-consumption.md)的适用范围保持不变。
