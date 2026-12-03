# v10.5.4 NuGet 主包和公开符号校验

这一批包含八个新发主包、五个沿用主包和十份可匿名取得的 Portable PDB。公开复验于 2026-12-03 03:18 UTC 完成。使用已列明的包版本、签后归档摘要、仓库签名、目标框架和 PDB 校验值复核自己的下载结果。

| 校验材料 | SHA-256 |
| --- | --- |
| [逐包及符号证据](package-evidence.json) | `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68` |
| [签后消费清单](verified-downloads.json) | `ed808d98bde4e4933b361932e486ce1ceeb1f5d31cf082b40abe84ad194c6911` |
| [匿名复验入口](verify-package-evidence.py) | `10d87b0f7cd0cdbd8ae7603da0a16aadb142884a26553be7ddeb0ffdab4fcf6e` |

先按固定发行指南登记的独立 SHA-256 核对证据清单和脚本。复验需要 Python 3、.NET SDK `10.0.404`、系统证书信任及到 nuget.org 的网络。将上表三个文件保存到当前目录，用以下命令从固定版本取得校验工具所依赖的代码，并在新目录写入复验结果。

```bash
git clone --depth 1 --branch v10.5.4 https://github.com/dusdong/du.aspnetboilerplate.git r5-verification
test "$(git -C r5-verification rev-parse HEAD)" = 777277030de32d2de02d9d71642cc1b8c957fc31 &&
PYTHONPATH="$PWD/r5-verification/eng" python3 -B verify-package-evidence.py \
  package-evidence.json "$PWD/nuget-verification-output" \
  --sha256 c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68
```

入口从官方源逐包核对签后归档、证书指纹、签名所有者、公开所有者、依赖组和成员。对六个派生包，入口另取原版签后主包并核对版本、依赖、打包信息和安装说明的改动，以及 DLL、许可和其余载荷的摘要。证据清单保留八个新发主包和两个同版符号包的上传摘要与公开 Actions 运行链接。五个沿用包的上传摘要来自其原版本。 [NuGet 仓库签名](https://learn.microsoft.com/en-us/nuget/api/repository-signatures-resource) · [NuGet 包验签](https://learn.microsoft.com/en-us/nuget/reference/signed-packages-reference)

两份同版符号包提供 `Du.Abp` 与 `Du.Abp.AspNetCore` 各自的 `net9.0`、`net10.0` PDB。六个派生包沿用清单对应原签后 DLL 的 `net9.0` PDB。入口从签后 DLL 读取 CodeView 调试信息，用清单记录的官方 URL 和相应校验头取得 PDB，检查 GUID、时间戳、调试校验和以及整件 SHA-256。每个 PDB 的 URL 和摘要见 `symbols.targets`。 [NuGet 符号服务](https://learn.microsoft.com/en-us/nuget/create-packages/symbol-packages-snupkg)
