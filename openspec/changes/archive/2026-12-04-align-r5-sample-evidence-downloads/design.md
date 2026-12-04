# Design

## Context

同一 Samples 基线 `948320f5` 中，`InterceptionDemo/aspnet-core/validation/run-public.py` 已从固定提交直接取原始文件，双库 `verify-r5.py` 的 `prepare_packages` 仍调用 Contents API。两入口都使用双库 `verify_packages.py` 中的固定提交、文件名、原 SHA-256 及冻结批次约束。历史 403 出现在拦截器首次托管运行，双库上一次公开 SQL 实测已经通过。

## Goals / Non-Goals

本次调整公开签后材料的取得方式。NuGet 公开源、包身份、签后验证和既有冻结输入的责任仍由对应入口承担。验收只涉及两个样例。

## Decisions

1. 将 `raw.githubusercontent.com/dusdong/du.aspnetboilerplate/<固定提交>/docs/maintenance/r5-webhook-public-evidence/<文件名>` 这一地址规则放在已有共享 Python 模块附近，复用 `PUBLIC_EVIDENCE_REF`（`cfb78d3f6dda8b209ad1f86193cfabb06c227a0f`）。保留各入口已有的命令日志和错误传播。可只共享地址构造，毋须改造各自的执行器。
2. 对两个入口分别取得 `verified-downloads.json` 和 `package-evidence.json`。用现有 `PUBLIC_MANIFEST_SHA`、`PUBLIC_EVIDENCE_SHA` 核对文件，并由 `prepare_public` 核对同批次、版本和签后包成员。保留各自消费的包集合。双库 `--manifest` 仅替换清单的输入位置，逐包证据仍按固定地址下载。双库 `--batch` 和拦截器 `--local-batch` 走原冻结路径。
3. 在临时副本通过实际输入准备函数注入改变一个字节的文件，预期摘要保持原值。可分别在双库清单和拦截器逐包证据上取反例，覆盖两个文件和入口。记录失败发生在目标 R5 输入阶段及实际退出码。正常双库验收与 A 共用一次正式 SQL 运行，拦截器的输入检查直接复用其公开准备路径。

## Risks / Trade-offs

R5 命令可能先完成原版的还原。拒绝时机只针对材料所属的 R5 侧。记录实际取件 URL 和摘要即可追溯来源，网络失败与摘要不符分别保留原诊断。
