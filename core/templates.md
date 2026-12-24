# 文件与模板（1.3.2）

默认路径相对于项目根目录。`PROJECT.md` 简述长期目标与边界（仅凭操作者裁决修改）。平台入口（`AGENTS.md`/`CLAUDE.md`）指向 `workflow/PROJECT_RULES.md`，其头部 YAML 的 `version` 指定工作流版本，首节保留 **「硬红线速查（≤15 行）」**。启用 `project-loop` 时由工具维护 `workflow/loop.md`。

## 票据骨架

草案置于 `workflow/discussions/<主题>/`，发布后写入 `workflow/tickets/<系列>/`：

```markdown
---
title: "任务名称"
depends_on: []
executor:
  model: "推荐模型"
  reasoning: "推荐强度"
  mode: single
  requests: 120
  request_limit: 160
---
# 任务名称
## 目标与依据
## 验收条件
## 适用边界与交付
## 执行记录
## Outcome
```

正式票 `id` 为 `<系列>-I<正整数>`；`depends_on` 填直接前置票；`conditions` 只列认领前必查的关键前置；`mode` 取 `single`/`prewalk`/`split`（Prewalk 另含 `analysis`、`design`、`supplement`、`review`）。正文精炼：
- `目标与依据`：2–3 句讲清解决什么问题、下游怎么用，直接引用共享依据不复抄通用规则；
- `验收条件`：3–5 条决定成败的硬判据（常规防错留单测）；
- `适用边界与交付`：写明真实适用限制，并强制标明走 **票尾 `Outcome` 直接收口**（工程类默认）还是 **1–2 屏精炼独立报告**（研究类）；
- `执行记录`：仅留足以跨会话恢复的现场要点，详细日志放运行目录。

## 讨论、知识与短卡

- 讨论入口 `workflow/discussions/<主题>/README.md` 首三行固定 `---` / `reviewed: {}` / `---`，正文简记共识、当前波次与文稿链接（约 1500 字内）。
- `wiki/index.md` 每项 1–2 行；`wiki/topics/` 动态维护现行认识与反例；`wiki/decisions/` 存长期决定；`wiki/ideas.md` 仅记操作者点名想法；`results/` 存研究报告与核心 CSV。
- **Prewalk 设计稿与 `handoff` 交接件**单列「已排除路径与已知坑（3–5 条）」，防新会话重踩死路。
- **操作者视角短账**（`workflow/OPERATOR_VIEW.md`，可选，≤35 行，永远覆写不追加流水）：仅留当前主线、大白话进度总账与沟通铁律，供管理会话跨班对齐，不向前台照抄。
- **管理会话换班短卡**（`workflow/loop-handoff.md`，≤40 行）：仅换班时写入，新窗口接班后删除：

```markdown
# 管理会话换班短卡
- 当前轮次与停车点：round N / phase / active_run（若有）
- 操作者口头偏好与未入库关注点：...
- 已排除路径与已知坑（3–5 条）：...
- 新窗口接班后的第一动作：...
```
