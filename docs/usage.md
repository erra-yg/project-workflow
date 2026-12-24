# 安装、派发配置与维护

[English](usage.en.md) · [返回首页](../README.md) · [接入已有项目](#接入已有项目) · [模型与派发](#模型与派发) · [接续旧票](#接续旧票)

使用 Python 3.10 或更新版本。在[发行包](https://github.com/erra-yg/project-workflow/releases)解压目录或仓库根目录运行 `python3 install.py --platform all`。安装完成后，在目标项目中新开会话，确认能找到首页列出的五个技能。下文以安装入口 `python3 ~/.local/share/project-workflow/pw.py` 为例。

安装入口默认对应 Codex 的 `~/.agents/skills`。`--platform` 可选 `codex`、`claude`（`~/.claude/skills`）、`gemini`（`~/.gemini/config/skills`）、`both`（Codex 与 Claude Code）或 `all`（全部三个目录）。指向同一真实物理目录的软链接路径只处理一次。安装器将版本副本、备份、锁目录与工具入口放在 `~/.local/share/project-workflow/`。Windows 请将 `python3` 换成可用的 Python 3 命令并使用安装输出的绝对路径；目标文件系统需支持同目录硬链接与文件锁。

发现已有同名技能时，安装器会先停止并提示差异。兼容的 `grilling` 可传 `--reuse-grilling` 直接复用；确认覆盖时按技能逐项传入 `--replace 技能名`，安装器自动保留原件备份。传 `--offline` 仅使用本机已有依赖（依赖范围见 [requirements.txt](../requirements.txt)）。安装命令可重复执行。

安装新发行目录不会自动改写已接入项目。各项目由 `workflow/PROJECT_RULES.md` 头部 `version` 指定所用版本；运行 `project-setup` 核对版本差异与在途工作，取得明确批准后再更新项目版本号。未安装项目指定的版本时工具会直接提示，不会越权混用其他版本。

卸载已托管入口可执行 `python3 install.py --uninstall --platform all`，附加 `--keep-grilling` 可单独保留独立讨论技能。用户自行修改过的技能目录受冲突保护不会被直接删除；项目文件、历史版本副本与备份保留，初次安装前已有同名副本会自动恢复。

## 接入已有项目

请管理者使用 project-setup 阅读原入口与访问限制，核对目标、授权、现有任务、待决事项及仍在写入的进程。保留原有管理文件和专业规则，在独立目录准备变更和可恢复副本。已存在的入口由管理者合并，不能直接覆盖。确认升级范围后，仅对已交还写入权的文件进行迁移。请参阅[接入指导](../core/setup.md)。

在目标项目根目录执行以下查询，核对固定版本对应的指导、未完成任务和依赖条件。候选清单只核验直接依赖，开工前还要查看原票条件和授权。

```sh
python3 ~/.local/share/project-workflow/pw.py check --links
python3 ~/.local/share/project-workflow/pw.py list --ready
python3 ~/.local/share/project-workflow/pw.py loop status
```

其中 loop status 适用于 1.2.0 及更新版本。1.3.0 的管理者用 guide dispatch 和 guide economy 读取当前规则。

## 模型与派发

在项目目录运行安装入口加 `models --template`，参照[示例](../core/models.example.yaml)在个人目录 `~/.config/project-workflow/models.yaml` 设置允许的模型、强度和客户端。设置 XDG_CONFIG_HOME 时使用该目录代替 ~/.config。命令只来自个人文件。渠道须能接收 -m、-e、-p、--resume，并在标准错误中报告 SESSION=编号。`telemetry` 支持 `codex`（解析 `rollout-*.jsonl`）与 `agy`（解析 `transcript.jsonl`，含 `PLANNER_RESPONSE` 与 `CHECKPOINT`）。选用支持及早报告编号和读取 PW_LIMIT_FILE 的客户端才可在运行期间监测并请求中止。请核实本机版本的实际能力。

1.3.1 起，`loop status` 同时返回当前管理会话的只读上下文状态 `manager_context`（`agy` 下自动读取 `transcript.jsonl` 的压缩次数与上下文长度）和 `workflow/loop-handoff.md` 状态；管理会话在自然停车点触发压缩时落盘换班短卡，由操作者按需换新窗口接班。Prewalk 设计稿与交接文件新增「已排除路径与已知坑（3–5 条）」，`workflow/PROJECT_RULES.md` 首节建议保留 ≤15 行的「硬红线速查」。

1.3.2 起，常规波次默认按完整阶段打包 **2–4 张关联/互补票**同波推进（单票须证反常，否则管理会话直接打回），默认保持 `low` 档人审草案（但先由管理会话打回废话与凑数项，审定清单硬限 2–4 个真权衡）；常规波次收尾由管理会话亲自穿透核查直评，跳过冗余 `reviewing` 子会话；明确红绿灯边界（波内顺滑接续、脚本笔误重试、预算微调与同类已知边界噪声归绿灯自主兜底，方向/容差/高代价实验/不可逆操作归红灯），并强化工程票仅在 `Outcome` 直收、全绿后台核查静默不报菜名（可选维护 `workflow/OPERATOR_VIEW.md` 作内部短账）。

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

## 接续旧票

升级到 1.3.0 时，已认领和暂停的旧票可能没有 flow。resume 保留原状态记录，只有新认领才会初始化 flow。需要转入 dispatch 的旧票请在隔离副本中核实以下事项。

1. 保留原 id、owner、run、execution、executor、授权、验收标准和等待条件。确认原模型会话已停止写入，盘点仍在运行的外部作业。暂停票在恢复条件满足并获批前保持暂停。
2. 对已经中断的普通实施票，可在票头补入如下字段。确认原会话编号时才在 sessions 中登记 implementation。未核实的记录保留为空。

   ```yaml
   flow:
     stage: implementation
     status: interrupted
     sessions: {}
   ```

3. 运行仍为 active 时无需 continue。管理循环已接管运行时，核对 active_run、预算与阶段。不要用 loop start 或 launch 重建已有运行。独立票可继续独立接续。
4. 按原负责人恢复暂停票。核实会话编号后用 advance retry 续接，或用 advance handoff 指向项目内非空交接文件，随后按票 dispatch。具体参数见[阶段指导](../core/dispatch.md)。先在副本中排练状态变化，避免启动真实任务。
5. 比较迁移前后的清单、依赖和原始证据。使用 `usage --run 运行名 --summary` 汇总可读记录。旧会话未采集的用量不会自动补回。

## 恢复、平台边界与验证

中断恢复依托原票据、`workflow/runs/` 运行记录与 `workflow/loop.md` 断点记录。代理按[接续规则](../core/recovery.md)先在沙箱外核查宿主机仍在运行的进程、队列与共享锁占用，绝不重复提交在途计算。单机多会话共享同一份本地项目文件；跨网络磁盘、同步副本与手工并发编辑需由使用者自行确保写入互斥。

在发行目录运行以下命令可执行离线自检（测试仅操作临时目录，不触碰真实项目）：

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tests/scale.py
```

`tests/scale.py` 对比 0 张与 1,000 张无关历史票下的候选查询耗时与输出字符数。输入字符数是上下文开销的近似度量，不能代替模型服务的实际计费记录。
