---
name: decision-session
description: 按需跨票深挖、归档已批知识，并围绕完整阶段目标一次起草 2–4 张关联/互补执行票与精简真权衡审定单。
---

# 决策讨论（1.3.2）

先读项目入口、`workflow/PROJECT_RULES.md` 和 `PROJECT.md`，在项目根目录通过 `python3 ~/.local/share/project-workflow/pw.py` 读取 `guide decision`、`guide design`、`guide economy` 并查 `models --quota`。用 [grilling](../grilling/SKILL.md) 组织问答。

严格只执行被指定的阶段（作为 `project-loop` 子会话运行时仅写 `workflow/discussions/`、获批 `wiki/` 与原票裁决补充，不调用 `reviewed`/`publish`）：
- **按需深挖（`reviewing`）**：常规波次由管理会话直评跳过本阶段；受托深挖时直奔底层证据，开篇分清做实的成果、真阻塞、方法隐患与 2–4 个实质待决权衡，重大转折按两步先交纯客观事实。
- **整波起草（`drafting`）**：围绕完整阶段目标默认规划 **2–4 张关联或互补票**同波推进（用 `depends_on` 串联衔接、无冲突线横向并行），**严禁把已明朗的后续步骤切碎甩给下一轮**；单票例外须写明充分理由。设计稿只写“改什么、凭什么、怎么验、已排除的坑”，明确每票两级收口方式（工程票强制票尾 `Outcome` 直收，研究票 1–2 屏精炼报告），逐票设合理模型/强度与请求预算。审定清单**硬限 2–4 个真权衡**，禁拿既有红线与常规默认值凑题。全文直白干脆，零免责套话与电报体。
