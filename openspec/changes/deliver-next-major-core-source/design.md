# 单目标核心的归档与跨仓接入

## Context

主仓 `1b470dd823cc10b1dd905abc63fbf953ea56a86f` 记录框架 `4ee958b9747dbff17030aa470a15750d5b513d2c` 和 Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。本地框架 `codex/net10-next11` 在旧提交之后有三个提交，C3 的生产提交是 `5bdb422883a63aed919891085c4962d29868be1c`，树为 `89228ba17dc188a37c2c6159df55cb201d9eaec1`。工作树另有一行 README 许可链接修正。完整输入见[本地验收](../archive/2026-12-11-target-next-major-core-net10-only/receipt.md)。

## Goals / Non-Goals

**目标**是让接收者从主仓重建当次接入的源码，并在活动变更移走后复用原批次。**范围外**包括公开发包、改变其他五个 gitlink、迁移真实采用方或长期双线发布承诺。PDB 修正和重制由[预发布包准备](../prepare-next-major-preview-packages/proposal.md)负责。

## Decisions

1. **归档与路径修复同批提交。** 先登记原件摘要，按 OpenSpec 实际归档目录一次改齐 [API 基线引用](../../../eng/verify_next_major_consumer.py)、[映射引用](../../../eng/next-major-samples/replay.py)、[构建入口](../../../eng/next-major-samples/build.py)、测试及文档相对链接，包括本次新增提案。使用唯一、明确的归档目录定位这两份输入，保留 `api-net10/` 和映射的相对关系。多份复制或按最新日期猜目录都会使旧批次失去确定性。用归档前独立登记的摘要识别错放。
2. **保留旧线的实际恢复入口。** 先用历史主仓提交检出旧框架，核实原目标和旧源码消费。沿用仓库的一条主发行线，记录可创建补丁分支的精确点。若已有维护分支则核实其用途，确有补丁需求再从核准的旧提交切分支。旧提交只代表框架源码基点，旧版实际发行包仍逐件追溯[生产来源](../archive/2026-12-11-target-next-major-core-net10-only/inventory.md#源码与制包身份)。
3. **框架先行，主仓随后。** 本地跟踪关系为框架 `origin/dev`、主仓 `origin/main`。执行时核对远端、默认分支、实际差异和可合入条件。保留原三提交历史，另行处理 README。制包路径修正若已就绪可随框架 PR 交付，单独记录其变更与验证。若稍后再合入，则对新提交重新完成对应交付检查。
4. **分别核对 PR 与接入提交。** 框架工作流 `.github/workflows/build-and-test.yml` 仅对匹配路径的 PR 触发，单纯推送分支不足以获得 x64 结果。核实运行 ID、尝试号、架构、PR head、实际 checkout、树、五 DLL 和 TRX。与 [ARM64 明细](../archive/2026-12-11-target-next-major-core-net10-only/candidate-tests.json)比较项目、逐例结果及跳过原因。合并带来差异时，先验证受影响部分，再推进 gitlink。树相同也分别登记提交，制包仍绑定实际生产 SHA。
5. **普通克隆验收。** 在无本机 `.git/next11-20261211` 的克隆复核仓内输入，另行提供带摘要的包源及所需外部材料。旧目录移除后执行两条真实取件路径，原件缺失或错配的反例只改副本。复用 C3 验证路径迁移，重制批次的完整业务演练归入包准备。

## Risks / Trade-offs

- **引用提前失效** → 先在隔离副本演练迁移，归档、同步稳定规范、工具修复和引用修订一起验收。保留现行 `10.5.x`、R1、R2 的既有契约。
- **原候选仅在本机或被合并策略丢失** → 独立获取原 SHA 和最终接入 SHA，必要时保留可达的候选分支。分支名称不能代替取件证据。
- **远端暂不可用** → 先完成本地归档演练和独立验证，缺件按环节列出。实际接入前保留旧 gitlink。

## Migration Plan

取得 Git 交付授权后先验证框架仓 `dusdong/aspnetboilerplate` 的接入结果，再在 `dusdong/du.aspnetboilerplate` 更新框架指针。用 `git ls-tree` 核实六项，推送后由独立克隆按 `.gitmodules` 取件，核实主仓对应 CI。归档修复与指针接入可分开提交。若接入后发现问题，按授权以新提交退回已验证的框架指针并复核旧线。保留原件、未交付提交和所需工作树，直至另有可验证的恢复来源。
