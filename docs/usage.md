# 安装、迁移与恢复

安装入口默认为 Codex 的 `~/.agents/skills`。Claude Code 使用 `~/.claude/skills`。同一物理目录仅处理一次。安装器把版本、备份和管理入口放在 `~/.local/share/project-workflow/`。Windows 请将 python3 换成可用的 Python 3 命令，并使用安装输出的绝对路径。Windows 文件系统需要支持同目录硬链接与文件锁。

已有同名技能时，先核对差异。兼容的 grilling 可用 `--reuse-grilling` 保留。确认替换时按技能逐个指定 `--replace 技能名`，安装器保留备份。用 `--offline` 要求仅使用已有依赖，依赖范围见 requirements.txt。安装命令可重复执行。只在验证过的平台上依赖自动派工能力。

新版本从新发行目录安装。项目由 `workflow/PROJECT_RULES.md` 头部 version 选择对应版本。用 project-setup 检查变更和在途工作，明确批准后切换项目版本。未安装指定版本会提示，不会自行使用其他版本。

恢复使用原票和原运行记录。新会话说明项目、范围和执行授权。代理按[接续规则](../core/recovery.md)核对已有进程与提交过的任务。单机多会话使用同一份本地文件。网络磁盘、同步副本和手工编辑需自行保证写入互斥。

卸载已托管的入口使用 `python3 install.py --uninstall --platform both`，选项 `--keep-grilling` 留下独立讨论入口。用户自行修改过的技能受到保护。项目内容、版本和备份保留。技能初次安装前已有的副本会恢复。

## 平台能力

支持直接调用技能的客户端可按其界面选取。没有工具调用时可从本地发行包按需阅读指导，但执行文件操作须有相应权限。缺少派遣能力时串行执行；缺少模型选择能力时说明限制。重大方向的独立审查需要隔离上下文，缺失时交给使用者决定。

## 验证

在发行目录运行 `python3 -m unittest discover -s tests -v`。测试只操作临时目录。使用 `python3 tests/scale.py` 比较早期与千票项目的检索用时和返回字符数。输入字符数是上下文成本的近似指标，不能代替模型计费记录。
