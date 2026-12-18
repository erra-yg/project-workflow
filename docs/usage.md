# 安装、派发配置与维护

安装入口默认对应 Codex 的 `~/.agents/skills`。`--platform` 可选 `codex`、`claude`（`~/.claude/skills`）、`gemini`（`~/.gemini/config/skills`）、`both`（Codex 与 Claude Code）或 `all`（全部三个目录）。指向同一真实物理目录的软链接路径只处理一次。安装器将版本副本、备份、锁目录与工具入口放在 `~/.local/share/project-workflow/`。Windows 请将 `python3` 换成可用的 Python 3 命令并使用安装输出的绝对路径；目标文件系统需支持同目录硬链接与文件锁。

发现已有同名技能时，安装器会先停止并提示差异。兼容的 `grilling` 可传 `--reuse-grilling` 直接复用；确认覆盖时按技能逐项传入 `--replace 技能名`，安装器自动保留原件备份。传 `--offline` 仅使用本机已有依赖（依赖范围见 [requirements.txt](../requirements.txt)）。安装命令可重复执行。

安装新发行目录不会自动改写已接入项目。各项目由 `workflow/PROJECT_RULES.md` 头部 `version` 指定所用版本；运行 `project-setup` 核对版本差异与在途工作，取得明确批准后再更新项目版本号。未安装项目指定的版本时工具会直接提示，不会越权混用其他版本。

卸载已托管入口可执行 `python3 install.py --uninstall --platform all`，附加 `--keep-grilling` 可单独保留独立讨论技能。用户自行修改过的技能目录受冲突保护不会被直接删除；项目文件、历史版本副本与备份保留，初次安装前已有同名副本会自动恢复。

## 配置 `project-loop` 跨会话派发通道

在项目目录运行安装入口加 `models --template`，参照[示例](../core/models.example.yaml)在个人目录 `~/.config/project-workflow/models.yaml` 设置允许的模型、强度和客户端。设置 XDG_CONFIG_HOME 时使用该目录代替 ~/.config。命令只来自个人文件。渠道须能接收 -m、-e、-p、--resume，并在标准错误中报告 SESSION=编号。选用支持及早报告编号和读取 PW_LIMIT_FILE 的客户端才可在运行期间监测并请求中止。请核实本机版本的实际能力。

管理者运行 `models --quota` 了解近期可读记录，再用 `guard --role decision --phase reviewing --model planner --reasoning high --instruction 审查本轮证据` 派发决策。示例中的模型名须替换为实际名称。高自动化在 loop approve 登记票数、并行数、资源及 `--max-executor worker@medium --max-analysis planner@high`。每项可用逗号列出多个模型，省略分析上限时继承执行上限。

管理者立项、逐票认领后执行 `dispatch A-I01`。并行票一次提交。按[阶段规则](../core/dispatch.md)核查后调用 advance，再派下一阶段。客户端退出码 0 仅表示正常退出，75 与 76 分别表示额度耗尽和触发请求上限。用 `usage --id A-I01 --detail` 查看用量及缺失记录。详见[工作量与消耗](../core/economy.md)。

### 无个人模型配置时的兼容方式

下列带外部命令的 guard 示例限于无个人模型配置的项目。执行角色还须满足运行仅含一张 single 票且没有模型预算。Prewalk 可通过文件人工交接。

1. **派发给 Codex 的首选推荐通道（`dispatch-codex`）**：推荐安装开源技能 [`Napoleoncqf/claude2codex`](https://github.com/Napoleoncqf/claude2codex)（克隆后放入客户端技能目录并命名为 `dispatch-codex`）。该工具无需常驻守护进程或外部服务，自带交稿终点防挂起看门狗、服务端容量满载自动退避续跑及显式会话续接。配合 `project-loop` 时建议附加 `--no-channel` 参数关闭实时钩子注入，完全通过本地项目文件、`pw.py pause` 与进程退出状态交接，避免修改业务项目的 `.codex/hooks.json`：

   ```sh
   # 新建决策或执行子会话（示例参数以本机已安装脚本 --help 为准）
   python3 ~/.local/share/project-workflow/pw.py guard --role decision --phase reviewing -- \
     bash ~/.agents/skills/dispatch-codex/scripts/codex_task.sh -f brief.md -m <模型> -e <推理强度> --no-channel

   # 同一轮内按记录的会话编号显式续接
   python3 ~/.local/share/project-workflow/pw.py guard --role decision --phase drafting --session-id <会话编号> -- \
     bash ~/.agents/skills/dispatch-codex/scripts/codex_task.sh --resume <会话编号> -m <模型> -e <推理强度> -f brief.md --no-channel
   ```

2. **通用后备通道（客户端官方原生无头 CLI）**：未安装 `dispatch-codex` 或派发至其他客户端时，可直接由 `pw.py guard` 包裹官方原生无头命令行（以下仅作命令结构示范，具体参数以本机所装客户端版本的 `--help` 为准）：

   ```sh
   # 原生 Codex CLI 无头启动与显式会话续接示范
   python3 ~/.local/share/project-workflow/pw.py guard --role execution --phase executing -- \
     codex exec -s workspace-write -m <模型> "按 ticket-run 执行已立项运行"

   python3 ~/.local/share/project-workflow/pw.py guard --role decision --phase drafting -- \
     codex exec resume <会话编号> "按已确认裁决更新知识记录并起草执行票草案"

   # 原生 Claude Code 无头启动与续接示范
   python3 ~/.local/share/project-workflow/pw.py guard --role decision --phase reviewing -- \
     claude -p "按 decision-session 审查未覆盖成果并写入讨论目录"
   ```

3. **无外部派发器时的本地文件接力**：若当前环境不支持跨进程调用其他客户端，直接以 `project-loop` 低自动化模式运行。管理会话在每道停车点将审查意见写入 `workflow/discussions/`，由使用者在交互式决策或执行窗口发令，完成后回到管理会话通知“查收”，管理会话即扫描本地最新文件并运行 `pw.py check --links` 接续。

## 恢复、平台边界与验证

中断恢复依托原票据、`workflow/runs/` 运行记录与 `workflow/loop.md` 断点记录。代理按[接续规则](../core/recovery.md)先在沙箱外核查宿主机仍在运行的进程、队列与共享锁占用，绝不重复提交在途计算。单机多会话共享同一份本地项目文件；跨网络磁盘、同步副本与手工并发编辑需由使用者自行确保写入互斥。

在发行目录运行以下命令可执行离线自检（测试仅操作临时目录，不触碰真实项目）：

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tests/scale.py
```

`tests/scale.py` 对比 0 张与 1,000 张无关历史票下的候选查询耗时与输出字符数。输入字符数是上下文开销的近似度量，不能代替模型服务的实际计费记录。
