# 10.6 签前说明定稿与逐件演练

定稿批来自[签前原批](prepare-106-stable-packages.md)，保留原批制备提交 `5b5ff94e47972f9ed437152d36a6977805a24ab7`、生产指针和全部受控版本。框架 11 件为 10.6.0，组件 14 件为 0.2.0，集合为 11.0.2。已签 Du.AutoMapper 14.0.2 原样复用，原符号证据单独保管。定稿不代表正式发行、默认切换或生产验收。

| 文件 | SHA-256 |
| --- | --- |
| 原批 manifest.json | `ad6d2586ed273f8401ffa010732ea2938a4302bee94efc13f8955948c84f72f0` |
| 两批共用的 versions.json | `03950c3955bf3ef74f7a5c7274676af374fec47c1309a7dfcf9e40c4a4e1994e` |
| 定稿批 manifest.json | `40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41` |

[三处用语调整](../../openspec/changes/archive/2026-12-23-finalize-106-package-materials/design.md#最小差异)仅影响 26 份 README、52 份 nuspec 的 releaseNotes 和 3 份 COMPONENT.md。Du.Abp.Web.Extension 的组件说明保持不变。安装版本、源码、DLL、PDB、许可、通知、主包的 40 条受控依赖均不变。清单保留原制备工具身份，另记定稿工具摘要，详见[定稿验证记录](../../openspec/changes/archive/2026-12-23-finalize-106-package-materials/tasks.md)。

## 离线复现或只读接收

在发行仓根运行，需 Python 3.12+ 和原批制备与生产提交的本地 Git 对象。两次复现使用 Python 3.12.14、zlib 1.2.12。压缩结果不同也会导致摘要不符，须保留现场并停止使用该输出。

`ORIGINAL` 为原批签前目录，`VERSIONS` 为上表版本文件。复现时 `FINAL` 必须是原批目录外尚不存在的新路径。已持有定稿批时跳过第一条 Python 命令，仅执行 verify。两批都只含 manifest.json、feed/ 和 symbols/，各 54 份文件。日志、回执和测试件均放在其他目录。

```sh
set -eu
export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL="" GIT_TERMINAL_PROMPT=0
tool=eng/prepare_106_stable_packages.py
python3 -B "$tool" finalize --source "$ORIGINAL" --versions "$VERSIONS" --output "$FINAL"
python3 -B "$tool" verify --versions "$VERSIONS" --output "$FINAL" \
  --sha256 40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41
```

## 定稿批演练

省略 `--batch` 或指定 `original` 时沿用[原批演练](106-stable-rehearsal.md)。定稿批每次都须指定 `--batch final`。在两个签前目录之外选择全新目录 `RECORDS`，续演时跳过建目录。先查看，仅当下一件与独立核对的路径和摘要相符时才执行单件命令。

```sh
mkdir "$RECORDS"
tool=eng/rehearse_106_stable_release.py
python3 -B "$tool" --batch final --versions "$VERSIONS" --selected "$FINAL" --records "$RECORDS"
```

首件示例只增加一份本机记录。

```sh
python3 -B "$tool" --batch final --versions "$VERSIONS" --selected "$FINAL" --records "$RECORDS" \
  --archive feed/Du.Abp.10.6.0.nupkg \
  --sha256 f76a1a0df194fc489631614997fd25abb893fd9543bc4a3288749b804762c472
```

每次按 `manifestSha256` 复核本批。主包后紧跟同版符号，复用引擎不占序号。中断后先查看，再显式选择下一件。第 52 件后 `next` 为空。跨批、错件、断号、截断或混入历史回执时停止，保留现场，另建空目录重演。演练始终为 `actionsAllowed=false`，不读取凭据、不登录、不上传。正式账本从零开始。原批的登录、演练、[测试签名与消费](106-signed-consumption.md)不能替代定稿批验收。测试签名件禁止上传。
