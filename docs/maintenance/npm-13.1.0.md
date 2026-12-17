# Angular 适配器 13.1.0 固定来源发行清单

**2026-12-17 · 上传前验收完成，待单独授权。** 唯一拟提交的包为 `@du-abp/abp-ng2-module@13.1.0`。目标 `https://registry.npmjs.org/`，访问范围 `public`，标签 `latest`。没有上传、匿名回读或公开源消费结果。应用未正式切换依赖。资源继续使用上游 `abp-web-resources 6.1.0`，不随本批发布。

## 固定输入和归档

| 项目 | 登记值 |
| --- | --- |
| 发行仓制包基线 | [`52cb4406c3da8d6dad6289968563d78a12ddf1fc`](https://github.com/dusdong/du.aspnetboilerplate/commit/52cb4406c3da8d6dad6289968563d78a12ddf1fc) |
| `abp-ng2-module` gitlink | [`d1008124dc43669428c6d4ccc5e68e858a702195`](https://github.com/dusdong/abp-ng2-module/commit/d1008124dc43669428c6d4ccc5e68e858a702195) |
| 组件 `yarn.lock` SHA-256 | `3d192aea7f8bb7049fdcc45e8a11a92986b57bcffeba745a9683919369284a19` |
| 上游对照 | [abp-ng2-module 13.0.0](https://registry.npmjs.org/abp-ng2-module/13.0.0) |
| 生产归档 | `du-abp-abp-ng2-module-13.1.0.tgz`，15,180 字节，冻结副本名 `candidate.tgz` |
| 归档 SHA-256 | `670fca9c84ea370ed09962b5e1d6b59655f30062dd64dc376ad93718add463e6` |
| 归档 SRI | `sha512-ujwdGiXZr7dkZtcRzbPzpETYgwtIv4yvCamwLbhRr//RXL3d+WceOhdMZQjtVXDOJ9SDeXjuC1vjNFWoUahYwQ==` |
| 固定来源 `index.json` SHA-256 | `34be80b1039ff7f8e46e434aee363b4cfc13bbd74c0599e16af12cfb47342371` |

发行仓与组件均已从登记源回读。按组件 Git 对象提取到空目录，核对 61 件输入与执行位，冻结原锁安装后构建 production partial 库，只打包一次。环境为 macOS ARM64、Node.js 24.22.3、npm 11.21.2、Yarn Classic 1.22.22、Angular 21.2.4、CLI 21.2.2、TypeScript 5.9.3、ng-packagr 21.2.0、Chrome 159.0.8154.59。组件回归 68/68、归档契约 6/6、类型检查和包内拦截器浏览器测试 8/8 通过。缓存准备时日志与目录重名，改用独立日志名后准备成功。保留已有 `defaultProject` 提示。

包根 `exports["."]` 的 `default` 与 `types` 分别指向下表的 FESM 和声明，另导出 `./package.json`。Angular common、core peer 均为 `^21.2.4 || ^22.0.0`，RxJS peer 为 `^7.8.2`，依赖 `tslib ^2.8.1`。保留 MIT 许可及原作者归属。

| 包内文件（相对 package/） | SHA-256 |
| --- | --- |
| `LICENSE` | `7e6928049061b18f93b8d04e3de314853c654d289ead23fa2f53b0481e5adb32` |
| `README.md` | `639a1d70b0b64e2b31c8f4510196f68e27ef9e3b0f363ba5e065466d989402bd` |
| `fesm2022/du-abp-abp-ng2-module.mjs` | `d57d064762a2b92bb6312465edb32b199afde86c282d029334a6f4f8bf28757c` |
| `fesm2022/du-abp-abp-ng2-module.mjs.map` | `2a39e290a05272868160f7274d4af56df80c7e51a5089d4dca87fa2d4b478a8d` |
| `package.json` | `67bb1e9376f97d675f9aa80d34e86c7abe5a799551e595b3a95bf5ea50b86e3f` |
| `types/du-abp-abp-ng2-module.d.ts` | `53584fab86bf50a3b38e7ed840c89421b36c2da3395db5dfcc205c25cad29dde` |

**同摘要也要核对来源。** 本批独立重制的归档与[正式命名工作副本](npm-package-release.md#本次工作副本归档)逐字节相同。明确指定本次发行提交时，工作副本清单被拒绝。指定旧发行提交时，gitlink 不符。更早的[隔离候选](npm-package-release.md#旧隔离候选)也不得使用。保留独立制包记录和外部指纹，禁止改写旧清单或以复跑产物替换原件。

## 六组独立消费

三版各以全名及旧名别名从隔离 registry 独立取件。严格安装、依赖去重、实装六件、类型、生产构建及 Chrome 共 42 个场景通过。每组只链接一份适配器，前两版各贡献 7,307 字节，后一版 7,309 字节。额外的 21.2.4 别名反例安装第二份副本后在构建前被拒绝。沿用[各组工具版本与运行场景](npm-package-release.md#兼容矩阵)，保留传递依赖弃用和安装脚本提示。

以下均为本轮 SHA-256。消费锁包含各自的随机回环端口，复跑须另存新锁并核对实际来源。两种入口的主脚本字节相同，锁内依赖版本与上一轮工作副本一致。

| Angular | 全名消费锁 | 别名消费锁 | 两侧主脚本 |
| --- | --- | --- | --- |
| 21.2.4 | `b9e15b180bfbf02425e49f8ae18f8454aa37b89a5571c329c767d5f6a02a9f97` | `3897b9bafadd7c583d894c406483bd0edb1910dcb14fd508ac1a97116ce40b52` | `12c9b09715a4d45dc9e235365b2cf140da6f00deb4073dda88445d43d321c9b8` |
| 22.0.0 | `1759237f273468fa2c678adb9f0c4c42e5c65703d30b777bb90a363b5d5395cd` | `dfd0ab3794790c1ba525634106b8c782e58b0d83ae3877b4def37af05f29aff4` | `318108213f517fa1141f2fe83dade2e90b4297842f1eb9abddfea0bf5bbdeb98` |
| 22.3.3 | `27aa76a12bdc0a8c2559e8f1447fce5bcadf26f1cb7d743bdedc8757a7b2218d` | `105cbe2743f32728943207b89e54cd786bb4cb8a02d25b61768876827f122720` | `ecb3e81b23be2342f6dea2b60a024ff201f897284e4023fc743253dac02c3db5` |

## 代表性应用与恢复

使用 Yarn 4.10.2 将旧导入名映射到同一归档。Angular 21.2.11 和 22.3.3 各自核对冻结安装、唯一入口与共享依赖、开发和生产构建。另将 22 恢复到原锁、原来源及支持 Angular 22 的本地 `13.0.0` 归档，离线重建两种站点。上游同版只声明 Angular 21，不能用于此回退。

- 八轮生产站点连接隔离的真实后端，覆盖登录、身份切换、权限、续期、注销、通知和管理操作。22 试装与恢复分别复验身份、窄屏、管理和排序，各有 20 件资源、540 次实收摘要匹配。两轮开发站点仅检查试装版本匿名首开及刷新。未验 21 回退、恢复后的全部扩展流程或开发登录后行为。
- 与早期隔离候选相比，22 生产分包配对后仍有 11 件 JS 内容不同，开发仍有 2 件不同。未证明所有差异等价。既有 peer 提示仍在。部分窄屏即时截图出现重复标识，账户页静置后消失。控制台记录了连接协商错误，部分请求被取消。尚未查明全部原因，也未证实相关问题已修复。
- Angular 22 的九个联合启动场景均取得通过记录，包括纯后端、默认联合、显式启用与禁用、缺少 Node、站点缺件、补齐重启、端口冲突及开发环境迁移失败。默认场景首次达到 12 分钟时限后超时，22 次通知请求中有 2 次未取得正文，缺少最终数据库计数。应用、参数、时限及断言不变，整轮复验通过，20 次通知正文与数据库计数均已核对。无法确定首次超时的唯一原因，未验证持续高负载稳定性。

## 独立复跑

从上述发行仓提交的干净检出开始，按 gitlink 取得组件，在发行仓根依次运行。需使用上述工具链和独立缓存，预设 `CHROME` 和 `CHROME_BIN` 为 Chrome 可执行文件的绝对路径。以下采用[组件公开入口](../../abp-ng2-module/README.MD)，原制包使用已备缓存离线单并发安装和动态回环端口。复跑仅作独立比对，保留原批次。

```sh
RELEASE=52cb4406c3da8d6dad6289968563d78a12ddf1fc
SHA=670fca9c84ea370ed09962b5e1d6b59655f30062dd64dc376ad93718add463e6
test "$(git rev-parse HEAD)" = "$RELEASE" || exit 1
git ls-tree "$RELEASE" -- abp-ng2-module
test "$(git -C abp-ng2-module rev-parse HEAD)" = "d1008124dc43669428c6d4ccc5e68e858a702195" || exit 1
cd abp-ng2-module || exit 1
set -e
export CHROME_BIN
printf '%s  %s\n' '3d192aea7f8bb7049fdcc45e8a11a92986b57bcffeba745a9683919369284a19' yarn.lock | shasum -a 256 -c -
yarn install --frozen-lockfile --non-interactive
node_modules/.bin/ng test abp-ng2-module --watch=false --browsers=ChromeHeadless
node_modules/.bin/ng build abp-ng2-module --configuration production
work=$(mktemp -d)
mkdir "$work/tarballs"
npm pack ./dist/abp-ng2-module --ignore-scripts --pack-destination "$work/tarballs"
export ADAPTER_TGZ="$work/tarballs/du-abp-abp-ng2-module-13.1.0.tgz"
shasum -a 256 "$ADAPTER_TGZ"

mkdir -p node_modules/@du-abp
mkdir node_modules/@du-abp/abp-ng2-module
tar -xzf "$ADAPTER_TGZ" --strip-components=1 -C node_modules/@du-abp/abp-ng2-module
node --test tests/package.test.mjs
node_modules/.bin/tsc -p projects/abp-ng2-module/tsconfig.package.json --noEmit
node_modules/.bin/ng test abp-ng2-module --watch=false --browsers=ChromeHeadless \
  --include=abp-http-interceptor.package.ts --ts-config=projects/abp-ng2-module/tsconfig.package.json
cd ..
TRIAL="$work/trial"
python3 -B eng/npm_candidate.py freeze "$ADAPTER_TGZ" "$TRIAL" --release-commit "$RELEASE"
python3 -B eng/npm_candidate.py verify "$TRIAL" "$SHA" --release-commit "$RELEASE"
printf '%s  %s\n' '34be80b1039ff7f8e46e434aee363b4cfc13bbd74c0599e16af12cfb47342371' "$TRIAL/index.json" | shasum -a 256 -c -
```

在同一 shell 按[六组命令与重复副本反例](npm-consumer.md#复跑六组消费)执行，随后重新核对归档和清单。公开夹具可以独立复跑，代表性应用仅记录验收范围。任何来源、清单或内容不符均停止，另立批次核查。

## 上传与异常处理

上传仍须复查组织权限、版本占用、目标和两个外部摘要，另获具体授权后才可手动提交本批原件。遇到版本占用或结果不明，先按[回读流程](npm-candidate.md#离线回读比对)核对公开元数据、标签、访问范围、完整性和下载内容。同版同内容仅接续剩余核验，冲突时禁止覆盖。待匿名回读和公开源干净消费通过后再评估切换。应用恢复须使用原清单、锁、来源和配套资源。
