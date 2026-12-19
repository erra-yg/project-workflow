# 文件与模板

默认位置均相对于项目根目录。根目录下的 `PROJECT.md` 简述项目目标、受益人、成功条件和长期边界，仅由操作者或按其明确裁决的会话修改。平台入口文件（`AGENTS.md`、`CLAUDE.md`）指向 `workflow/PROJECT_RULES.md`。规则头部 YAML 的 `version` 为已安装的工作流版本字符串，可选 `tickets`、`runs`、`discussions`、`loop` 为项目内相对路径，`adopted` 为原位保留路径的已接入正式票列表。规则正文首节保留 **「硬红线速查（≤15 行）」**（仅浓缩最致命的访问禁令、版本与冻结项、保留裁决权，不另建文件，降低冷启动与压缩恢复成本），再写项目差异、文件归属、角色与默认派工约定、以及按任务按需读取的专业指导；启用 `project-loop` 时由工具维护 `workflow/loop.md`；所有执行代理均受同一套限制约束。

## 票据

草案置于 `workflow/discussions/<主题>/`，正式发布后写入 `workflow/tickets/<系列>/`。以下为票据骨架（替换占位内容，发布前可预填 `id` 由工具核对，完成后在原票追加实际交付与后续裁决）：

```markdown
---
title: "任务名称"
depends_on: []
executor:
  model: "推荐模型或平台默认"
  reasoning: "推荐强度或平台默认"
  mode: single
---
# 任务名称
## 目标与依据
## 验收条件
## 适用边界与交付
## 执行记录
## Outcome
```

正式票 id 由大写系列代号、-I 和正整数组成。depends_on 填直接前置票号，conditions 列认领前核实的条件，priority 为整数，products 指向现有交付入口。单票模式为 single、split、prewalk。连贯推进按运行记录组织多票。以下为 Prewalk 的 executor 替换示例，模型占位名按个人配置替换。

```yaml
executor:
  mode: prewalk
  model: worker
  reasoning: medium
  analysis: {model: planner, reasoning: high}
  design: workflow/discussions/topic/implementation-plan.md
  supplement: true
  review: false
  requests: 180
```

每票单独使用一份设计稿。requests 表示预计请求上限，特大型单票加 size_reason。仅在明确批准硬上限且计数与停止通道可用时填 request_limit。supplement 和 review 默认关闭。正式票的 flow 由工具维护。正文写明以下内容。
- `目标与依据` 用两三句通顺的话说清本票解决什么具体问题、交付给谁使用，引用共享依据而不重复抄写通用项目规则；
- `验收条件` 聚焦 3 至 5 条决定成败的核心判据（常规防错检查归入自动化测试）；
- `适用边界与交付` 明确交付入口、真实适用限制，并指明采用 `Outcome` 直接收口还是撰写精炼独立报告；
- `执行记录` 保留足以跨会话恢复的当前现场，详细日志留在独立运行目录。

## 讨论与知识

新讨论入口为 `workflow/discussions/<主题>/README.md`，首三行固定为 `---`、`reviewed: {}`、`---`，正文简记讨论目标、审查范围、已达成共识与依据、待决问题及依赖、操作者想法、当前等待事项和文稿链接（`reviewed` 映射仅记录已审阅的内容）。票面草案与独立审查意见单独成篇保存。

`wiki/index.md` 每个主题仅写一两行导航；`wiki/topics/` 按核心问题动态改写当前认识，链接决定性证据、反例及条件性暂缓事项；`wiki/decisions/` 记录长期有效的重要决定、日期、依据、适用范围及被替代的旧决定；`wiki/ideas.md` 仅收录操作者点名的想法与采用去向；`results/` 保存可复核的研究成果。各文件避免重复抄写完整数表、实时票据状态或逐日流水，深度专业推导可在项目内单列知识目录维护。

参考篇幅触发线：`PROJECT.md` 约 1500 字符，必读 `workflow/PROJECT_RULES.md` 约 2000 至 4000 字符（首节「硬红线速查」≤15 行），讨论 `README.md` 约 1500 字符，单个主题页约 3000 至 6000 字符。超出时及时归并或外移细节，保留关键约束与证据入口。

## 交接短卡与负面知识

- **Prewalk 设计稿与单票 `handoff` 交接文件**须单列 **「已排除路径与已知坑（3–5 条）」**，简述已证伪的假设、报错诱因或易踩反直觉陷阱，防止干净新会话重复踩坑。
- **管理会话换班短卡**（`workflow/loop-handoff.md`，≤40 行，仅在管理会话换班时写入，新窗口接班推进后清理或归档）：

```markdown
# 管理会话换班短卡
- 当前轮次与停车点：round N / phase / active_run（若有）
- 操作者口头偏好与未入库关注点：...
- 已排除路径与已知坑（3–5 条）：...
- 新窗口接班后的第一动作：...
```
