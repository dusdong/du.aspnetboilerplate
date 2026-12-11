# `11.0.0-preview.1` 公开预发布回执

2026-12-11 20:40:06（北京时间），由原草稿 ID `477979244` 公开 `v11.0.0-preview.1`。GitHub 匿名读取 ID 和 tag 均为 HTTP 200，`draft=false`、`prerelease=true`。公开请求使用 `make_latest=false`，匿名 Latest 仍为完整框架稳定版 `v10.5.4`（ID `467126422`）。[发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v11.0.0-preview.1) · [固定安装与核验](https://github.com/dusdong/du.aspnetboilerplate/blob/v11.0.0-preview.1/docs/maintenance/next-major-preview-public.md) · [稳定版安装](https://github.com/dusdong/du.aspnetboilerplate/blob/v10.5.4/docs/maintenance/r5-public-install.md)

| 公开回读项 | 实际结果 |
| --- | --- |
| 附注 tag 对象 | `26ff4153e93a532564f7ce5c2f632fc2ad5e79a0`，剥离目标 `ba05ec3d68cf5bba66db9b72a087303b14271794` |
| 正式工作流和框架 | 工作流在同一 tag 目标，blob `f8bdaa594f29f320f7d4bbf9d1d76afc05a6e7c7`，框架生产提交 `42f4ecca481971d0d76009064ab235b77ed48ee2` |
| GitHub Release 正文 | API 的 `body` 字符串按 UTF-8 计算 SHA-256 `4df03556d078d9b8716bc86177ce91e56f009f1b0de763e669a5848a44a92201` |
| 校验附件 | ID `865344376`，95322 字节，匿名实际下载的 SHA-256 `507d08df075383747594f33f7582ab08aab19f5c86245d96dc94d7c3675dc792`。[下载附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v11.0.0-preview.1/next-major-preview-public-checks.json) · [仓内同字节副本](next-major-preview-public-checks.json) |
| 暂存件 | 逐个核对同一草稿上的 22 个 ID、文件名、大小、摘要、归属和发行意向后移除。上传账目、原件及对应托管运行按批次保管。[逐件上传与匿名回读](next-major-preview-package-readback.json) |

## 公开安装与复验

正式发行前独立对账 22 次真实上传、原件和托管运行，从普通克隆重新取回十一主包和十一份 PDB，核对仓库签名、冻结成员、DLL 与 PDB 摘要及 Source Link。发行公开后再次核对十一组结果。按公开正文中的精确版本命令冷还原 Web、EF Core 与映射适配器，并核对八个实际解析的维护包及官方源。最小后端、旧目标、映射以及 Samples 新装和回切的实际试验见公开指南。[固定指南](https://github.com/dusdong/du.aspnetboilerplate/blob/v11.0.0-preview.1/docs/maintenance/next-major-preview-public.md) · [公开实测与对账](next-major-preview-public.md#校验附件)

附件记录组装时草稿状态、获准公开参数和独立审阅读数。本页登记其后实际匿名观测，含正文和附件的字节摘要。普通克隆可按逐件表和固定工具重新验证公开包与符号。采用范围以 macOS ARM64、SDK `10.0.405`、.NET 与 ASP.NET Core `10.0.16` 的实际场景为准。Samples 使用 SQL Server 2022 Developer linux/amd64，旧 Host 在独立 `10.0.15` 宿主上实际回切原隔离库。
