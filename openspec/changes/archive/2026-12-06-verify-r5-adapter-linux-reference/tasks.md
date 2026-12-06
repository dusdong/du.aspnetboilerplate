# Tasks

## 1. Barn 客体和固定输入

- [x] 1.1 按[Linux 验收页](../../../../docs/maintenance/r5-adapter-linux-reference.md)准备任务专用的 Ubuntu ARM64 客体。记录实际 OS、架构、UTC、SDK、运行时；从指定公开提交重建两套五件文件，在客体核对摘要。每版在独立目录取证，正式还原前记录六处空缓存或临时目录、唯一包源及启用验签的环境。

## 2. 分版实包消费

- [x] 2.1 对 `Du.Abp.AutoMapper [10.5.4]` 做严格冷还原，核对内核 `10.5.4`。按[分版收件标准](../../../../docs/maintenance/r5-adapter-linux-reference.md#分版收件标准)交付下载与选包记录、四包验签、同轮构建、四件 DLL 和业务回执，或实际停止阶段的诊断及原生退出码。
- [x] 2.2 对 `Du.Abp.AutoMapper [10.5.2]` 独立执行同一流程，核对内核 `10.5.1`。使用本版输入、缓存和证据目录，按本版成功或失败的实际结果交付。1.1 就绪后两版均可开始。

## 3. 分版对照与交接

- [x] 3.1 复核每版命令、退出码和原件摘要，将 Linux 结果与同版 Windows 回执按信任来源、最终包及依赖边、选中资产、实载和业务逐项对照。在 Linux 验收页回填结果、差异或阻塞及可从普通克隆复跑的步骤。先收回证据再核对专用客体退场；复核维护入口、文档链接、Git 差异和定向及全仓严格 OpenSpec 校验。

## 实测结果

- 2026-12-06 在专用 Barn Ubuntu ARM64 客体执行，两版输入均命中 Windows 五件摘要。各版严格还原、四包验签、Release 构建和探针的原生退出码均为 0。各版与同版 Windows 的 34 件下载归档、30 个最终包、40 条依赖边和选中资产逐项匹配。历史版构建依赖清单的 EventLog 资源版本元数据差异、当前版 Windows 构建依赖清单留存范围见[同版对照](../../../../docs/maintenance/r5-adapter-linux-reference.md#同版-windows-对照)。
- 原件回收及逐件复算完成后，专用客体于 07:42 UTC 销毁，原生退出 0。私有状态查询报告无部署，共享客体前后状态一致。[取证异常与撤场](../../../../docs/maintenance/r5-adapter-linux-reference.md#取证异常和撤场) · [原件与复核入口](../../../../docs/maintenance/r5-adapter-linux-reference.md#原件与复核入口)

## Workflow follow-up

- 两版实际取证并完成复核后同步增量、归档。Windows 参考验收已随主仓 `b44dd6a7` 独立交付。采用方任一版本的目标资料到齐即可启动[原专项](../2026-12-06-verify-r5-adapter-strict-restore/tasks.md)。
