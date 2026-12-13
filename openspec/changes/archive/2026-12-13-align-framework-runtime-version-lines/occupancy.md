# P1a 同号占用核查

2026-12-13（上海），主仓 `a2d5d547`，经典仓 `161aa6d1`。按[设计](design.md)与[稳定规范](../../../specs/release-candidate-verification/spec.md)，**十一包可在本地沿用 `10.6.0-preview.1` 重制**。本次核查不构成发布授权。

- 所有者确认。维护者于当日在本次对话中明确回复“我已核实所有者记录，十一包均未提交、无待处理，旧件未外发”。核查人员未独立登录 NuGet 所有者后台。
- 只读实测。下列 NuGet 公开查询、GitHub 管理员可见记录和本地交付账目均未发现同号占用或旧件外发记录。

## NuGet 逐包回读

以 [candidatePackages](candidate-mapping.json) 为准。初查 `api.nuget.org` 的 Du.Abp 索引返回 302，跟随至 `nuget.azure.cn` 返回 200。改用 `curl -sS` 直接读取 [全球 CDN](https://globalcdn.nuget.org/v3-flatcontainer/du.abp/index.json) 的 `/v3-flatcontainer/{小写ID}/index.json` 和 `/packages/{小写ID}.10.6.0-preview.1.nupkg`，以及官网 `/packages/{ID}/10.6.0-preview.1`。请求均退出 0。官网均为 HTTP 200，正文明确目标版本未找到并显示下表版本。

| ID | 索引 HTTP / 目标 | 主包 HTTP | 官网回退 |
| --- | --- | --- | --- |
| Du.Abp | 200 / 无 | 404 | 10.5.4 |
| Du.Abp.AspNetCore | 200 / 无 | 404 | 10.5.4 |
| Du.Abp.AspNetCore.SignalR | 200 / 无 | 404 | 10.5.4 |
| Du.Abp.AutoMapper | 200 / 无 | 404 | 10.5.4 |
| Du.Abp.Castle.Log4Net | 200 / 无 | 404 | 10.5.4 |
| Du.Abp.EntityFramework.Common | 200 / 无 | 404 | 10.5.1 |
| Du.Abp.EntityFrameworkCore | 200 / 无 | 404 | 10.5.1 |
| Du.Abp.Web.Common | 200 / 无 | 404 | 10.5.1 |
| Du.Abp.Zero.Common | 200 / 无 | 404 | 10.5.4 |
| Du.Abp.ZeroCore | 200 / 无 | 404 | 10.5.4 |
| Du.Abp.ZeroCore.EntityFrameworkCore | 200 / 无 | 404 | 10.5.4 |

## GitHub 与交付账目

- `gh auth status --hostname github.com` 当前账号 dusdong。以 `gh api repos/dusdong/du.aspnetboilerplate` 确认 admin，随后用 `gh api --paginate` 查询该仓，均退出 0。`git/matching-refs/tags/v10.6.0-preview.1` 为空。[Release](https://github.com/dusdong/du.aspnetboilerplate/releases) 共 5 条，均为 10.5 稳定线，草稿 0，附件无目标件。`actions/artifacts` 名称未命中 10.6 或 preview。
- [托管工作流](https://github.com/dusdong/du.aspnetboilerplate/actions/workflows/publish-next-major-preview.yml) 的 26 次运行含 4 次仅登录和 22 次成功发布。按运行号、工作流提交和意向逐一匹配 `.git/preview-publish-session/b/ledger/ledger.json`，22 件全属 `ba05ec3d` 的 `11.0.0-preview.1`，每 ID 两件。该批[修订记录](../../../../docs/maintenance/next-major-preview-revision/receipt.md)和[撤回记录](../../../../docs/maintenance/framework-preview-withdrawal.md)仅证明历史状态。
- 用 `rg --files --hidden --no-ignore .git ../.duabp-10.6-* -g ledger.json` 排除测试目录后仅上述账本。[旧冻结回执](freeze-receipt.md)记录本机取件和断网模拟。[实施记录](implementation-log.md)中的制包源码推送不包含发包授权。`shasum -a 256` 复算旧取件 ZIP 与回执一致（`317cd51f…aa95183`），未改旧件。

本机证据目录为主仓 `.git/align-10.6.kO2GBz6O/occupancy/`。初查见 `first`、`retry`，逐包读数见 `probe.log`、各 ID 的 JSON 和 `check.log`，GitHub 摘要见 `repo`、`github.log`、`tag`、`releases`、`runs`、`artifacts`。查询和交叉核验脚本为 `probe.py`、`read.sh`、`check.py`，账目路径与摘要见 `ledgers`、`zip`。本轮未派发、未上传。
