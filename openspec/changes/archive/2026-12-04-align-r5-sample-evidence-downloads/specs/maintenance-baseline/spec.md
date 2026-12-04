# Spec Delta

## ADDED Requirements

### Requirement: 两个 R5 样例入口从固定提交读取并校验公开签后材料

双库样例和 InterceptionDemo 的公开 R5 入口 SHALL 直接读取同一固定提交的两份签后原始文件，并按既有独立摘要校验。公开模式的 NuGet 包源和已有本地输入方式继续按各入口约定生效。

#### Scenario: 公开入口从固定原始文件取得相同材料

- **WHEN** 分别运行双库和拦截器的公开 R5 输入准备
- **THEN** 两侧直接从固定提交的原始文件地址取得 `verified-downloads.json` 与 `package-evidence.json`，两份文件分别符合原固定 SHA-256，关联同一冻结批次，生成的公开还原配置仅指向 nuget.org

#### Scenario: 任一材料改变一字节时拒绝 R5 还原

- **WHEN** 在隔离副本将其中一份材料改变一字节，另一份和预期摘要保持原值
- **THEN** 受测入口在 R5 输入阶段以非零结果拒绝该材料，诊断可识别是哪份材料的摘要不符，该侧 NuGet 还原尚未开始

#### Scenario: 既有本地输入按原方式解析

- **WHEN** 双库入口提供已下载的公开清单，或任一样例选择本地冻结批次
- **THEN** 双库 `--manifest` 核对所给清单的固定摘要，仍从固定提交读取逐包证据。双库 `--batch` 与拦截器 `--local-batch` 使用对应冻结材料和源映射，均无需下载两份公开签后材料
