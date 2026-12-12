# Project Workflow

[English](README.en.md)

用本地文件协调跨会话的 AI 项目工作。你决定做什么、允许做到哪里。AI 把计划整理成执行票，按依赖持续工作，再带着结果和待决定的问题回来。

## 安装一次

取得本仓库并进入目录。需要 Python 3.10 或更新版本。使用 Codex 时执行

```sh
python3 install.py
```

Claude Code 使用 `python3 install.py --platform claude`。两者都用时指定 `--platform both`。安装程序检查同名技能，遇到冲突会停止并给出选择。缺少依赖时通过 pip 安装到用户目录。重启客户端或新开会话，确认能看到四个技能。

## 开始一个项目

在目标项目根目录打开会话。以下使用 Codex 的调用写法。使用其他客户端时选择同名技能即可。

**第一次使用**，告诉 AI 你的项目想做什么。已有项目也可以接入，先核对规则和仍在进行的工作。

```text
$project-setup
```

**讨论下一步**。没有前期成果也可以直接开始。确认工作内容后，审阅草案并明确要求发布。

```text
$decision-session 帮我梳理当前项目，讨论下一步工作。
```

**授权执行**。给出本次允许的票据范围、资源和停止条件。若项目已经规定默认范围，可以直接说

```text
$ticket-run 连贯推进。
```

**回来审查结果**。换一个会话也能从项目文件接续。

```text
$decision-session 提取最近的重要成果，列出需要我决定的问题，再讨论下一步。
```

日常在最后两个技能之间交替使用。计划发布后仍需单独授权执行。中断时告诉 ticket-run 恢复哪次运行，它会先检查已有产物、负责人和仍在运行的任务。

## 随时讨论一个想法

第四个技能可以在任何目录直接使用，无需创建项目。

```text
$grilling 我有一个想法，帮我把它考虑周全。
```

## 文件在哪里

项目目标见 `PROJECT.md`，工作安排和讨论材料见 `workflow/`，长期认识与决定见 `wiki/`，证据见 `results/`。目录按需创建。卸载后这些 Markdown 仍可直接阅读。工具在本地运行，模型服务的数据处理由所用平台决定。

[安装、恢复与升级](docs/usage.md) · [票据工具](core/tool.md) · [模板](core/templates.md)

感谢 Matt Pocock 的 [Skills for Real Engineers](https://github.com/mattpocock/skills) 对逐轮讨论、执行票和长期项目管理的启发。详见[致谢](ACKNOWLEDGEMENTS.md)和 [MIT 许可证](LICENSE)。
