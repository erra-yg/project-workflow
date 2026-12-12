---
name: decision-session
description: 跨票审查执行成果、提出待裁决事项、讨论下一步方向、起草和发布已审定的工作。可从已有讨论接续。
---

# 决策讨论

从当前项目入口读取权限、`workflow/PROJECT_RULES.md` 和 `PROJECT.md`。尚未接入时按 project-setup 了解旧项目边界。用 [grilling](../grilling/SKILL.md) 组织决定，在项目根目录运行 `python3 ~/.local/share/project-workflow/pw.py guide decision` 取得本项目版本的审查与讨论要求。Windows 可用安装输出的入口路径。

只处理操作者指定阶段。成果与裁决建议交付后等审查，下一步内容明确确认后才起草，草案审定并明确批准发布后才发布。发布不授权执行。未获明确委派权限时亲自做可完成的查证。重大路线需要独立判断，无法取得时说明缺口。工具不可用时阅读对应发行包 `core/decision.md` 和项目原件。
