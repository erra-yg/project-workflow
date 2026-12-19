# 本地工具

项目根目录中运行 `python3 ~/.local/share/project-workflow/pw.py` 加下列参数。也可以在命令后、子命令前加 `--root 路径`。用子命令的 --help 查看参数。返回 JSON 或非零退出状态。工具核对格式与状态；输入的授权、证据、剩余额度和真实运行情况由调用者核实。

- `check --links` 重建依赖图，核实字段、票号、依赖、循环、运行记录、产品及项目内相对链接（含已存在的 `workflow/loop-handoff.md`）。普通查询每次从正式票重建内存索引。程序不打开外部链接或校验研究内容。
- `list --series 系列 --ready` 仅列直接依赖已完成的未认领候选。核实 conditions、原票限制和资源后决定能否派工。可用 --state、--run、重复 --id、--offset 和 --limit；默认只回传 15 项。用 `show 票号` 定位原票。正式目录下仅放票据。
- `publish --draft 相对路径 --series 系列 --approval 依据` 取得操作者明确发布授权后使用。一份草案一个固定路径，重复提交同一路径会提示原票号。按已有最大编号分配，编号至少两位，以返回的完整票号为准。已归档的系列可以用规则头 reserved_through 映射保留历史最大编号。已取消票号永久保留。不要把草案放进正式目录。
- `begin 运行名 --series 系列 --authority 授权出处 --limits 限制 --parallel 并行上限` 固定现有未认领票的范围。也可改用重复 --id 指定票集，--exclude 逐票排除。主会话补充正文。运行名仅用字母、数字、下划线和连字符。退出前核实 `list --run 运行名` 和运行记录，已结束用 `end 运行名 --reason 依据`，在途或临时停止用 `hold 运行名 --reason 依据`，获准恢复用 `continue 运行名 --reason 依据`。
- `claim 票号 --owner 负责人 --authority 依据` 认领。连贯推进时所有变更都带 `--run 运行名`。有开工条件须给 `--evidence 条件满足的依据`。重读最新文件后追加正文。更新正文和状态同一时间只交一人维护。
- pause、resume、resolve、cancel 同样给出票号、owner、authority 及对应运行名。pause 另给 `--reason 等待事项和恢复条件`，resume 另给 `--evidence 恢复条件已满足的依据`。resolve 须先完成验收、Outcome 和必需的报告，再给 `--evidence 交付依据`。cancel 须有明确取消批准和 `--reason 原因`，有认领时先确认原负责人交还。取消不会解除下游依赖。
- `reviewed 讨论入口相对路径 票号 ...` 仅在实际审查后使用。由讨论 README 的 reviewed 映射记录票据与产品的最新修改时间，用 `list --unreviewed` 查找未经覆盖的新交付和变化。时间只供筛选，手工保留时间戳或遗漏 products 可能漏报，另核对运行记录与后续裁决。
- `loop status|start|approve|stage|escalate|stop` 维护 `workflow/loop.md` 中的 `project-loop` 模式（high 或 low）、阶段、轮次、当轮预算卡、草案修订次数和子会话编号。`status` 同时回报管理会话只读上下文状态 `manager_context` 与换班短卡状态 `handoff_file`；`approve` 记录人类停车点裁决与预算上限，`escalate` 标记越界升级停车，`stop` 停用托管循环退回直连模式。
- `guard --role decision` 派发决策会话。个人配置启用时传 --instruction、--model、--reasoning，外部命令只供未配置时使用。托管执行用 `dispatch 票号 ...`，详见 guide dispatch。两者持有项目外的独占治理锁，记录会话编号，退出码 75 时挂起运行。
- `models --quota` 查看个人推荐及额度，`usage --run 运行名` 查看分票消耗。工作量分级及 wait-job 见 guide economy。advance 负责阶段交接和计时登记，见 guide dispatch。
- `launch 运行名 --series 系列 --draft 草案 ... --approval 依据` 在单把锁内原子完成当轮预算卡核对、多份草案批量发布、项目链接检查、运行记录创建与循环阶段切换。

锁只协调共享同一目录且文件锁生效的客户端。各自持有副本、手工并发改写或缺少锁支持时，串行处理。只以票据记载认领和交付状态。拒绝写入时重读原件，处理冲突后再试。
