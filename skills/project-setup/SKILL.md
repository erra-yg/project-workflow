---
name: project-setup
description: 初始化、接入、检查或升级本地 Project Workflow，保留已有项目约束、文件、版本和正在执行的工作。
---

# 项目接入

先读当前目录已经生效的入口和资料限制，确定项目根目录。禁止访问的材料对所有代理生效。进入项目根目录后运行 `python3 ~/.local/share/project-workflow/pw.py guide setup`，按任务选择初始化、迁移、检查或升级。已有项目先读 `workflow/PROJECT_RULES.md`。Windows 使用安装时显示的 Python 入口绝对路径。

使用同目录上一级的 [grilling](../grilling/SKILL.md) 处理未明确的决定。能从允许的材料核实的事实自行查清。项目特有的访问、执行与外部操作权限仅凭明确授权变更。检查请求只读。安装不完整时指出缺少的文件，在原发行包中读取 `core/setup.md`。
