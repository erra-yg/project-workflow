---
name: decision-session
description: 跨票审查执行成果、提出待裁决事项、讨论下一步方向、起草和发布已审定的工作。可从已有讨论接续。
---

# 决策讨论

1.3.0 起，拟定研究方向或起草执行票前读取 `guide economy` 与 `models --quota`。先划分能独立验收的工作，逐票说明模型请求量与机器耗时、Prewalk 适用性、推荐理由和权限。按原版项目规则接续旧任务。

从当前项目入口读取权限、`workflow/PROJECT_RULES.md` 和 `PROJECT.md`；尚未接入的项目先按 `project-setup` 摸清既有边界。使用 [grilling](../grilling/SKILL.md) 组织问答与裁决，在项目根目录运行 `python3 ~/.local/share/project-workflow/pw.py guide decision` 读取当前项目所选版本的审查与讨论规范（Windows 使用安装输出的入口绝对路径）。

严格只执行操作者或 `project-loop` 管理会话指定的阶段：作为被派发的决策分析子会话运行时只写讨论文稿、已获批知识记录与票面草案，不自行调用 `reviewed` 或 `publish`；直连模式下成果审查与裁决建议交出后停下等待审阅，下一步方向明确确认后才读取 `guide design` 起草票面，草案经审定并获得明确发布指令后才 `publish`（发布不授权执行）。面向操作者的所有审查、讨论与票面文稿须使用通顺直白的自然语言，开篇先讲清做成了什么、受阻在哪里、哪里有方法隐患及需要裁决的取舍，禁止零碎电报体、反例堆砌与免责套话。未获委派权限时亲自完成力所能及的查证；重大路线变更需独立审查，条件不具备时如实说明缺口。工具不可用时直接阅读对应发行包的 `core/decision.md` 与项目原件。
