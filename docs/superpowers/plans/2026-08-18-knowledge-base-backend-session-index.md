# Knowledge Base Backend Session Execution Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans`. Execute exactly one session card and stop. Do not continue to the next card.

**Goal:** Complete the existing knowledge-base backend plan through small, separately runnable Codex sessions.

**Architecture:** This document does not redesign the system. It decomposes `2026-08-17-knowledge-base-backend.md` into a dependency-ordered queue. Detailed behavior remains authoritative in the architecture and original plan; each stage file narrows one session to one observable result.

**Tech Stack:** Python 3.11, FastAPI, uv, SQLAlchemy 2.x typed ORM, Alembic, SQLite, LlamaIndex 0.14.x, pytest, Ruff, basedpyright.

---

## How to start one new session

Paste this prompt, replacing the card ID:

```text
请在仓库 D:\code2026\cyber-xianren 中只执行知识库后端会话卡 <CARD-ID>。
先阅读：
1. docs/superpowers/plans/2026-08-18-knowledge-base-backend-session-index.md
2. 包含 <CARD-ID> 的 stage 文件中该卡片
3. 该卡片引用的原计划 Task/Step
4. docs/architecture/knowledge-base.md、CONTEXT.md、项目规则

使用 superpowers:executing-plans 和 TDD。只完成这一张卡；达到 Stop 条件后立即停止，不开始下一卡。保留他人改动，不推送远程。
```

## Session contract

Every session must:

1. Inspect `git status --short`, current branch, and the prerequisite card/commit.
2. Touch only the files named by its card.
3. For behavior changes, capture RED before production edits, then GREEN.
4. Run only the card's verification commands.
5. Commit only when the card says `Commit`; review/gate cards never commit.
6. Report changed files, commands, results, commit SHA, and residual risk.
7. Stop at the card's `Stop` line.

If prerequisite work is missing or unrelated dirty changes overlap the card, report `BLOCKED` and stop. External relay credentials are required only by the explicitly marked real-QA cards.

## Queue

| Order | Cards | File |
|---|---|---|
| 1 | `S2-01`–`S2-07` | [Stage 2 sessions](knowledge-base-backend-sessions/stage-2.md) |
| 2 | `S3-01`–`S3-16` | [Stage 3 sessions](knowledge-base-backend-sessions/stage-3.md) |
| 3 | `S4-01`–`S4-18` | [Stage 4 sessions](knowledge-base-backend-sessions/stage-4.md) |
| 4 | `S5-01`–`S5-13` | [Stage 5 sessions](knowledge-base-backend-sessions/stage-5.md) |
| 5 | `S6-01`–`S6-22` | [Stage 6 sessions](knowledge-base-backend-sessions/stage-6.md) |

Run cards in order unless a card explicitly says it is review-only. A failed review creates one new defect card containing only that finding; fix and re-review before advancing.
