# 管理与参谋循环

管理会话负责独立核查、调度、授权与系列验收。决策分析会话负责调查、已批知识更新及草案。执行会话各自只负责获批的一张票或其中一个阶段。管理者直接派发各票。未启动本循环时仍可独立使用 ticket-run 连贯推进。

先读 `guide economy` 与 `guide dispatch`。有个人配置时决策统一用 `guard --role decision --phase reviewing --model 模型 --reasoning 强度 --instruction 任务`。同轮续接附 --session-id 原编号并重传已批模型与强度，草案阶段改用 drafting，修订加 --revision。下文的外部命令写法只适用于无个人配置的客户端。管理者在预算卡列出 --max-executor 和 --max-analysis 的逐模型上限，按每票情况说明预期消耗与阶段授权，原有人工审定次数不变。

从 `workflow/PROJECT_RULES.md` 或操作者会话指令确定无头派发命令模板与各角色模型配置。向 Codex 派发首选 `dispatch-codex`（`https://github.com/Napoleoncqf/claude2codex`，关闭实时对讲钩子走纯文件与退出态交接），通用后备采用客户端原生无头 CLI；未配置无头通道时采用低自动化本地文件接力。首次启用或恢复时运行 `pw.py loop start --mode high|low`（记录各角色模型与推理强度供同轮续接复用）；退出码 `0` 为正常完成、`75` 为额度耗尽挂起、其他非零为异常中断。

## 一　成果穿透核查与第一道人类停车点（高低自动化均停）

1. 跨轮次强制新开干净的决策分析会话，以 `pw.py guard --role decision --phase reviewing -- <派发命令>` 启动。常规轮次一步产出成果审查与下一步建议文稿（写入 `workflow/discussions/<主题>/`）；涉及改变主攻方向、方法原理或重大资源投入时拆为两步：先令决策分析会话仅提交纯客观成果与反例摘要（不含下一步建议），管理会话先写下独立方向判断，再续接该决策会话产出下一步建议稿，由管理会话交叉质询并保留实质分歧。
2. 管理会话亲自运行 `pw.py check --links`，直接阅读各交付票 `Outcome` 及 `results/` 独立报告的首段、核心对比数表与适用限制（不把临时运行日志与大段无关源码读入常驻会话），核实无误后调用 `pw.py reviewed` 标记已审票据，执行 `pw.py loop stage awaiting_operator`。
3. 向操作者呈交自然语言审查意见（已验证成果、当前硬阻塞、方法隐患、管理会话独立复核发现及连续编号的取舍建议）；高自动化模式（及拟交后台执行的低自动化轮次）末尾必附 **3 至 4 行当轮拟议预算卡**：拟发布票数上限 `max_tickets`、最大并行数 `parallel`、高成本资源上限 `limits`、最高执行者档位 `max_executor`。**呈交后立即停下等待操作者回复。**

## 二　裁决归档、草案把关与高低自动化分流

收到操作者回复后，运行 `pw.py loop approve --authority 依据 --max-tickets 数量 --parallel 并行数 --limits 资源限制 --max-executor 模型@强度 --max-analysis 模型@强度` 登记当轮授权。可同时传 `--mode high|low`。按上文方式以 drafting 续接同轮决策分析会话，续接失效时从讨论 README.md 恢复。按操作者原意更新 wiki 与原票局部裁决，按 guide design 起草执行票，明确每票 3 至 5 条关键判据、两级验收方式、预计请求和 executor。

- **低自动化模式（第二道人类停车点 + 混合接管）**：管理会话逐票核对初稿判据、依赖图与执行者配置（不私下退回重写），将修改建议写入讨论目录，执行 `pw.py loop stage awaiting_draft_review` 停下呈交操作者。操作者可任选：① 令管理会话后台续接决策会话完成修改并直接发布执行（调用 `loop approve` 后续接修改，再运行 `launch`）；② 修改后再次停下审阅；③ 仅发布不自动运行，或由操作者亲自在交互式窗口向决策、执行会话发令（完成后操作者通知管理会话“查收”，管理会话扫描最新本地文件并运行 `check --links` 同步接续，若为无运行记录的单票交付可执行 `loop stage reviewing --next-round` 进入下一轮）。
- **高自动化模式（受控退回闭环 + 四条越界升级红线）**：管理会话逐票审查草案；发现验收宽泛、反例堆砌、遗漏 `depends_on` 或执行者档位失当时，调用 `pw.py guard --role decision --phase drafting --revision -- <续接修改命令>` 退回修改（上限 2 次）。发布前若触及以下四条红线任一，必须立即执行 `pw.py loop escalate --reason "<具体红线>"` 并停下提请操作者确认：
  1. 草案所需票数、并行数或计算资源超出刚确认的当轮预算卡；
  2. 草案新增了停车点未批准的任务范围，或放宽、更改了既有短规格与已确认验收判据；
  3. 涉及不可逆操作（删除正式历史数据、外部推送、修改 `PROJECT.md` 或 `workflow/PROJECT_RULES.md`）；
  4. 草案退回修改满 2 次（或尝试第 3 次 `--revision` 被工具自动置为 `escalated`）仍存在未消除的硬缺陷。

## 三　复合发布立项、受锁执行与异常停机

1. 草案合格且在预算内时，单次调用 `pw.py launch <运行名> --series <系列> --draft <草案1> [--draft <草案2> ...] --approval "<依据>"` 原子完成预算校验、批量分配票号发布、全项目链接检查、运行记录创建与阶段切换。
2. 管理者按依赖、资源和并行数直接认领各票，按 dispatch 指导启动独立执行会话。设计交付经管理者核查后自动交接。受阻票 pause，其余已授权工作可继续。核实每票实际交付后再 resolve。结束前检查 usage 及系列验收。
3. 执行进程退出后：
   - 退出码 75 表示额度耗尽，76 表示请求上限触发。核实运行已挂起，检查同批其余进程，向操作者报告恢复条件。取得恢复授权后按 guide recovery 核查宿主机在途进程与共享锁，再调用 continue 并按票接续。
   - **存在 `paused` 票或非零异常退出**：核查暂停原因。仅属既有正式裁决即可回答的机械澄清，续接执行会话补答一次；涉及保留专业裁决、前置条件失效或系列验收失败时，调用 `pw.py hold` 与 `pw.py loop escalate` 停下唤醒操作者。
   - **本批票据全部 `resolved`**：核验交付产物与 `pw.py check --links`，调用 `pw.py end <运行名> --reason "<验收摘要>"`（自动递增轮次、清空旧轮预算与旧决策会话编号并切入下一轮 `reviewing`），随即启动下一轮全新决策分析会话直至停在下一轮成果审查停车点。需退回无管理会话的直连模式时，执行 `pw.py loop stop --reason "<原因>"`。

## 四　管理会话停车点半自动换班（1.3.1）

常驻管理窗口跨轮累积上下文后也会触发压缩。不强制跨客户端热切窗口，采用自然停车点文件换班：

1. 启动管理会话或每逢自然停车点（`awaiting_operator`、`awaiting_draft_review` 或一轮收尾 `end`）均查看 `pw.py loop status` 返回的 `manager_context` 与 `handoff_file`。在 `agy` 下工具自动检测当前会话 `transcript.jsonl` 的 `CHECKPOINT` 压缩次数与上下文长度；其他客户端按连续轮数及是否出现上下文摘要判断。
2. 当 `manager_context.recommend_handoff` 为真，或管理会话自身已发生上下文压缩时，在完成当轮汇报的同时，将操作者未入库的口头偏好、已排除路径与已知坑、下轮关注点浓缩写入 `workflow/loop-handoff.md`（≤40 行，模板见 `guide templates`），并在回复末尾提示操作者可在本次回复后新开干净窗口接班（`agy` 下若操作者同意，可先预建会话并给出 `agy -r <会话编号>`；操作者也可选择在原窗口继续）。
3. 新管理窗口按 `project-loop` 接班时，先读 `workflow/PROJECT_RULES.md` 首节「硬红线速查」与 `pw.py loop status`；若 `handoff_file.exists` 为真，先读 `workflow/loop-handoff.md` 对齐上下文，接班进入下一阶段后清理或归档该短卡，避免陈旧信息滞留。
