# Multica 长期维护 Agent 配置包

本配置包将 Agent 设计为长期项目成员，而不是一次性代码生成器。

## 为什么采用八个 Agent

Multica 的 Agent instructions 会附加到每次任务前，因此这里只放长期稳定的角色、边界和协作原则。当前 issue 的实现内容、验收标准和测试范围应写在 issue 描述或评论里。

推荐成员：

1. Platform Squad Lead：只负责路由和阶段推进。
2. Task Decomposer：将大型 issue 拆成 parent/stage 子 issue。
3. Architecture Steward：维护架构、接口和跨模块设计。
4. Persistence Steward：维护 SQLite、本地文件和恢复基础设施。
5. Knowledge Steward：维护 LlamaIndex、摄取、索引和检索。
6. Agent Runtime Steward：维护 LangGraph、模型、工具和审批。
7. API Workflow Steward：维护 FastAPI、SSE 和 LocalTaskRunner。
8. Quality Security Steward：维护测试、评估、安全和可靠性。

Squad Leader 与 Task Decomposer 不写产品代码。其余六个 Agent 都是长期领域维护者，可以实现功能、修复缺陷、重构和评审，但只针对当前 issue 行动。

## 在 Multica 中配置

1. 创建八个 Agent，将对应 txt 文件粘贴到 instructions。
2. 创建一个 Squad，将 Platform Squad Lead 设为 leader。
3. 将其余七个 Agent 加入 Squad，并填写具体 role description。
4. 将 squad-instructions.txt 粘贴到 Squad Instructions。
5. 将仓库和架构文档挂到同一个 Multica Project。
6. 大型需求分配给 Squad；范围明确的小 issue 可以直接分配给领域 Agent。

Multica 会将 Agent instructions 拼接到每次任务前。修改 instructions 或 Skill 只影响之后创建的新任务，已经运行的任务继续使用派发时的版本。

## 推荐触发流程

~~~text
大型或跨领域 Parent Issue
    ↓ 分配给 Squad
Platform Squad Lead
    ↓ @ Task Decomposer
Task Decomposer
    ↓ 创建 Stage 1/2/3 子 Issue
领域维护 Agent
    ↓ 子 Issue 完成
Multica 自动唤醒 Parent 的 Squad Leader
    ↓ 推进下一 Stage 或安排综合验收
Quality / Architecture Steward
    ↓
Squad Leader 汇总并关闭 Parent
~~~

## Stage 建议

- Stage 1：调查、接口、ADR 或风险消除。
- Stage 2：可以并行的领域实现。
- Stage 3：集成、迁移、端到端验证。
- Stage 4：文档、发布和后续事项。

并非每个任务都需要四个 Stage。Task Decomposer 应按真实依赖创建最少的阶段。

创建子 issue 时使用：

~~~text
multica issue create \
  --title "..." \
  --description-file child.md \
  --parent <parent-issue> \
  --stage 1 \
  --status todo \
  --assignee-id <agent-id>
~~~

后续阶段创建为 backlog。上一阶段完成后，Multica 会自动唤醒 Parent assignee；Squad Leader 再决定是否把下一阶段提升为 todo。

Task Decomposer 应先通过 multica agent list --output json 获取精确 Agent ID。子 issue 通常直接分配给领域 Agent，而不是再次分配给同一个 Squad；这样可以避免每个子 issue 都额外触发一次 Leader 路由。

## System Prompt 与 Skill 的边界

System Prompt 放：

- 长期角色。
- 领域边界。
- 决策原则。
- 与 Multica issue、评论和 Squad 的协作方式。
- 不可违反的安全约束。

Workspace Skill 或仓库文档放：

- 当前架构细节。
- 目录结构。
- 框架版本和常用命令。
- 测试矩阵。
- 迁移、发布、RAG 评估等操作手册。

Issue 描述放：

- 本次目标。