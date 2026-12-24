# 版本历史 · Changelog

[中文首页](README.md) · [English](README.en.md) · [GitHub Releases](https://github.com/erra-yg/project-workflow/releases)

这里按版本记录使用方式和迁移要求。日期取自对应版本的源码提交。1.0.0 至 1.2.0 的标签和发布说明为事后补建，GitHub 显示的发布日期可能较晚。

Dates below refer to the source history. Tags and release notes for versions 1.0.0 through 1.2.0 were added retrospectively. GitHub publication dates can differ.

## [1.3.2](https://github.com/erra-yg/project-workflow/releases/tag/v1.3.2) · 2026-12-24

### 多票同波规划、批判性干货沟通与红绿灯边界

- **告别 1 轮 1 票**：围绕完整阶段目标默认打包 **2–4 张关联或互补票**同波推进（纵向 `depends_on` 顺滑衔接 + 横向无冲突双线并行），无充分例外理由的缩水单票由管理会话直接打回重写；默认保持 `low` 档人审草案，但由管理会话先打回废话与凑数项再呈审，审定清单硬限 **2–4 个实质权衡**。
- **分级波次复盘与批判性沟通**：常规波次收官由管理会话亲自穿透核心数表与 `Outcome` 直接评述并开启下波 `grilling`，跳过冗余 `reviewing` 子会话（仅重型跨运行深挖或重大转折启用独立 `reviewing`）；前后台分离——链接、哈希、磁盘与治理流转等后台核查全绿时前台零字播报，新增可选内部进度短账 `workflow/OPERATOR_VIEW.md`（≤35 行）。
- **红绿灯自主边界**：明确绿灯事务（波内前票全绿顺滑衔接下票、未污染结果的脚本编码笔误重试、已批上限内预算/经济档微调、压缩换班及与既有正式裁决完全同类的已知边界噪声放行）由管理会话自主留痕处置，红灯事务（改方向/解锁冻结范围、改验收容差/新超线/方法取舍、新增高代价实验、不可逆操作、草案审定与波次收尾）必停交操作者裁决。
- **强力精简交付**：工程类票（合入、发布、重构、接口、常规回归）强制仅在票尾 `Outcome` 直收，研究类票独立报告压至 1–2 屏干货（全量明细留 CSV），全面去除免责套话与机械表后逐行复述。完全向后兼容 1.3.1 票据、运行记录与 CLI 工具。
- **管理会话上下文节流与压缩前自动预警**：核查脚本要求在脚本内聚合且 stdout 控 ≤40 行，长文档切片读，重型运维另开窗；`usage.py` 新增默认压缩前预换班阈值 `manager_context=320000`（可设 `null` 关闭），所有自然停车命令（`loop stage` 停车态、`loop escalate`、`hold`、`end`）自动附带 `manager_context` 与 `handoff_file`，确保压缩前趁完整记忆写出高保真 `loop-handoff.md`。

Introduces wave-based planning (2–4 related/complementary tickets per wave with anti-fragmentation review and 2–4 real decision trade-offs), tiered post-wave review (skipping redundant `reviewing` sub-sessions for straightforward waves), explicit red/green manager autonomy boundaries, front/back communication separation (silent all-green background checks, critical peer-review commentary, optional concise `workflow/OPERATOR_VIEW.md`), leaner two-tier reporting (Outcome-only closeout for engineering tickets, 1–2 screen concise reports for research tickets), and pre-compaction manager handoff alerts (default `manager_context=320000` attached to all parking commands `loop stage`/`escalate`/`hold`/`end`, plus manager context-throttling rules). Fully backward-compatible with 1.3.1 projects.

[与 1.3.1 比较 · Compare](https://github.com/erra-yg/project-workflow/compare/v1.3.1...v1.3.2)

## [1.3.1](https://github.com/erra-yg/project-workflow/releases/tag/v1.3.1) · 2026-12-19

### 抗上下文压缩加固与 agy 遥测支持

- 新增 `telemetry: agy` 遥测解析，支持读取 Antigravity CLI 的 `transcript.jsonl`（统一按 `input_tokens + cache_read_tokens` 核算总上下文与新鲜输入，拆分 `model-effort`，并跟踪 `CHECKPOINT` 压缩告警）。
- `loop status` 新增只读字段 `manager_context` 与 `handoff_file`，支持在自然停车点配合 `workflow/loop-handoff.md` 进行管理会话半自动换班；`check --links` 同步核验换班短卡链接。
- Prewalk 设计稿与 `handoff` 交接规范新增「已排除路径与已知坑（3–5 条）」短栏，防止干净新会话重走已证伪死路；`workflow/PROJECT_RULES.md` 规范首节加入 ≤15 行「硬红线速查」约定，降低冷启动与压缩恢复开销。
- 完全向后兼容 1.3.0 的票据、`loop.md` 与个人配置；在 `~/.config/project-workflow/models.yaml` 中为 `agy` 客户端添加 `telemetry: agy` 即可启用遥测。

Added `telemetry: agy` parsing for Antigravity CLI `transcript.jsonl` (`PLANNER_RESPONSE` token accounting and `CHECKPOINT` compaction tracking), read-only `manager_context` / `workflow/loop-handoff.md` shift-handoff checks in `loop status`, an excluded-paths/pitfalls section for Prewalk and handoff files, and a concise hard-redline header convention for `workflow/PROJECT_RULES.md`. Fully backward-compatible with 1.3.0 projects.

[与 1.3.0 比较 · Compare](https://github.com/erra-yg/project-workflow/compare/v1.3.0...v1.3.1)

## [1.3.0](https://github.com/erra-yg/project-workflow/releases/tag/v1.3.0) · 2026-12-18

### 逐票派发、Prewalk 与用量管理

- 管理者按票启动独立执行会话。Prewalk 在同一张票内完成设计、核查与实施交接，支持一次获批的补充分析和可选复核。
- 个人配置分别声明角色偏好、客户端与自动派发权限。可分别限制分析和实施使用的模型及推理强度。
- 新增工作量分级、按进程号等待、可读额度查询和分阶段消耗记录。客户端支持决定可采集范围，采样可能延迟。
- **升级前**核对仍在写入的会话。旧版暂停票可能缺少阶段记录，按[接续旧票](docs/usage.md#接续旧票)核实后迁移。安装新版本保留各项目的版本选择。

The manager now dispatches tickets to separate sessions. Prewalk hands a reviewed design to a fresh implementation session. Personal profiles define dispatch permissions and per-model ceilings. The CLI adds workload estimates, local process waiting, and usage reports where telemetry is available. [Check in-flight tickets before upgrading](docs/usage.en.md#upgrade-an-existing-project).

[与 1.2.0 比较 · Compare](https://github.com/erra-yg/project-workflow/compare/v1.2.0...v1.3.0)

## [1.2.0](https://github.com/erra-yg/project-workflow/releases/tag/v1.2.0) · 2026-12-16

### Project Loop 与自动化程度

- 新增常驻管理技能 `project-loop`。高自动化通常集中审定方向和预算，低自动化增加任务草案审阅。
- 新增循环状态、项目外治理锁、批量发布与运行登记。保留独立决策、执行和文件交接。
- 安装器增加 Gemini CLI 技能目录和 `--platform all`。接入前核对客户端派发能力。

The new manager skill coordinates rounds with one or two routine approval points. Project locks, recorded loop state, and batch launch support managed execution. The installer adds Gemini CLI and the `all` target.

[与 1.1.0 比较 · Compare](https://github.com/erra-yg/project-workflow/compare/v1.1.0...v1.2.0)

## [1.1.0](https://github.com/erra-yg/project-workflow/releases/tag/v1.1.0) · 2026-12-14

### 执行票审定与分级交付

- 审定草案时逐票说明执行者建议和理由，聚焦决定成败的 3 至 5 条验收条件。
- 常规交付在原票记录结论和证据，复杂分析单独撰写报告。
- 标签包含当天补充的逐票审定说明。若本地已有内容不同的同号发行副本，请保留原件，先核实差异。

Ticket review now covers the proposed executor and rationale. Acceptance focuses on three to five decisive checks. Routine results stay on the ticket and substantial analyses get separate reports. This tag includes the same-day review clarification.

[与 1.0.0 比较 · Compare](https://github.com/erra-yg/project-workflow/compare/v1.0.0...v1.1.0)

## [1.0.0](https://github.com/erra-yg/project-workflow/releases/tag/v1.0.0) · 2026-12-12

### 本地项目记录与跨会话接续

首次发布 `project-setup`、`decision-session`、`ticket-run` 与 `grilling`。本地工具管理票据依赖、授权、运行和恢复。安装器支持 Codex 与 Claude Code。

The initial release includes four skills, local project records, ticket dependencies, resumable runs, and an installer for Codex and Claude Code.

## 版本约定 · Version policy

需要不兼容迁移时提升主版本，增加兼容功能时提升次版本，修复兼容问题时提升修订版本。仅调整介绍或示例可直接更新文档。正式发布时使 `VERSION`、本页、固定的 `vX.Y.Z` 标签与 GitHub Release 相互对应。每个项目通过自己的 `workflow/PROJECT_RULES.md` 选择安装过的发行版本。

Major versions identify incompatible migrations, minor versions add compatible features, and patch versions deliver compatible fixes. Documentation-only changes can ship independently. Published tags stay fixed. Each project selects an installed release independently.
