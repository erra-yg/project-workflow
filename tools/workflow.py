"""离线命令。项目数据限定在 --root，发行材料由已安装版本提供。"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from filelock import FileLock, Timeout

from board import Board, STATES, inside, nonempty, require, strings
from document import encode, parse, read, save
import dispatch
import routing
import usage

GUIDES = ("setup", "loop", "decision", "design", "execution", "report", "recovery", "templates", "tool", "dispatch", "economy")
PLATFORMS = ("codex", "claude", "gemini", "both", "all")
LOOP_MODES = ("high", "low")
LOOP_PHASES = (
    "reviewing",
    "awaiting_operator",
    "drafting",
    "awaiting_draft_review",
    "publishing",
    "executing",
    "escalated",
    "paused",
    "stopped",
)
GOVERNANCE = ("loop", "guard", "launch", "publish", "begin", "hold", "continue", "end", "reviewed", "cancel")
SESSION_PATTERN = re.compile(r"\bSESSION=([^\s]+)")


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pw.py [--root PROJECT]", allow_abbrev=False)
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("guide").add_argument("topic", choices=GUIDES)
    init = commands.add_parser("init")
    for field in ("goal", "success", "boundary"):
        init.add_argument("--" + field, required=True)
    init.add_argument("--platform", choices=PLATFORMS, default="codex")
    commands.add_parser("check").add_argument("--links", action="store_true")
    commands.add_parser("show").add_argument("id")
    publish = commands.add_parser("publish")
    for field in ("series", "draft", "approval"):
        publish.add_argument("--" + field, required=True)
    launch = commands.add_parser("launch")
    launch.add_argument("name")
    launch.add_argument("--series", required=True)
    launch.add_argument("--draft", action="append", required=True)
    launch.add_argument("--id", action="append", default=[])
    launch.add_argument("--approval", required=True)
    launch.add_argument("--parallel", type=int)
    launch.add_argument("--limits")
    for name in ("list", "begin"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--series")
        cmd.add_argument("--id", action="append")
        if name == "list":
            cmd.add_argument("--run")
            cmd.add_argument("--state", choices=STATES)
            cmd.add_argument("--ready", action="store_true")
            cmd.add_argument("--unreviewed", action="store_true")
            cmd.add_argument("--limit", type=int, default=15)
            cmd.add_argument("--offset", type=int, default=0)
        else:
            cmd.add_argument("name")
            cmd.add_argument("--exclude", action="append", default=[])
            cmd.add_argument("--authority", required=True)
            cmd.add_argument("--limits", required=True)
            cmd.add_argument("--parallel", type=int, default=1)
    for name in ("hold", "continue", "end"):
        cmd = commands.add_parser(name)
        cmd.add_argument("name")
        cmd.add_argument("--reason", required=True)
    for name in ("claim", "pause", "resume", "resolve", "cancel"):
        cmd = commands.add_parser(name)
        cmd.add_argument("id")
        cmd.add_argument("--owner", required=name != "cancel")
        cmd.add_argument("--authority", required=True)
        cmd.add_argument("--run")
        cmd.add_argument("--reason")
        cmd.add_argument("--evidence")
    mark = commands.add_parser("reviewed")
    mark.add_argument("discussion")
    mark.add_argument("ids", nargs="+")
    loop = commands.add_parser("loop")
    loop.add_argument("action", choices=["status", "start", "approve", "stage", "escalate", "stop"])
    loop.add_argument("phase_value", nargs="?", choices=LOOP_PHASES)
    loop.add_argument("--mode", choices=LOOP_MODES)
    loop.add_argument("--phase", choices=LOOP_PHASES)
    loop.add_argument("--discussion")
    loop.add_argument("--authority")
    loop.add_argument("--max-tickets", type=int)
    loop.add_argument("--parallel", type=int)
    loop.add_argument("--limits")
    loop.add_argument("--max-executor")
    loop.add_argument("--max-analysis")
    loop.add_argument("--max-revisions", type=int)
    loop.add_argument("--next", dest="next_phase", choices=("drafting", "publishing", "executing"))
    loop.add_argument("--next-round", action="store_true")
    loop.add_argument("--decision-model")
    loop.add_argument("--decision-reasoning")
    loop.add_argument("--execution-model")
    loop.add_argument("--execution-reasoning")
    loop.add_argument("--reason")
    guard = commands.add_parser("guard")
    guard.add_argument("--role", choices=["decision", "execution"], required=True)
    guard.add_argument("--phase", choices=("reviewing", "drafting", "executing"))
    guard.add_argument("--revision", action="store_true")
    guard.add_argument("--session-id")
    guard.add_argument("--model")
    guard.add_argument("--reasoning")
    guard.add_argument("--instruction")
    guard.add_argument("--permit")
    models = commands.add_parser("models")
    models.add_argument("--role")
    models.add_argument("--requests", type=int)
    models.add_argument("--quota", action="store_true")
    models.add_argument("--template", action="store_true")
    jobs = commands.add_parser("dispatch")
    jobs.add_argument("ids", nargs="+")
    jobs.add_argument("--instruction", default="")
    jobs.add_argument("--permit")
    step = commands.add_parser("advance")
    step.add_argument("id")
    step.add_argument("action", choices=("manual", "accept", "supplement", "finish", "retry", "handoff", "measure"))
    step.add_argument("--owner", required=True)
    step.add_argument("--evidence", required=True)
    step.add_argument("--handoff")
    step.add_argument("--session-id")
    step.add_argument("--wait-seconds", type=int)
    step.add_argument("--compute-seconds", type=int)
    report = commands.add_parser("usage")
    scope = report.add_mutually_exclusive_group(required=True)
    scope.add_argument("--run")
    scope.add_argument("--id")
    report.add_argument("--detail", action="store_true")
    report.add_argument("--summary", action="store_true")
    wait = commands.add_parser("wait-job")
    wait.add_argument("--pid", type=int, required=True)
    wait.add_argument("--timeout", type=int, required=True)
    return p


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def guard_lock_path(root: Path, source: Path) -> Path:
    """在项目目录外持有派发期内核锁，防止沙箱内子会话删除或覆盖锁文件。"""
    digest = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:24]
    if source.parent.name == "releases":
        folder = source.parent.parent / "locks"
    else:
        uid = getattr(os, "getuid", lambda: "user")()
        folder = Path(tempfile.gettempdir()) / f"project-workflow-locks-{uid}"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{digest}.lock"


def initialize(root: Path, release: str, opts) -> list[str]:
    """新项目初始化采用只增不改的方式。遇到已有入口则由主持者人工合并。"""
    for value in (opts.goal, opts.success, opts.boundary):
        require(nonempty(value), "项目目标、成功条件与边界均须明确")
    project = (f"# 项目目标\n\n{opts.goal}\n\n## 成功条件\n\n{opts.success}\n\n"
               f"## 长期边界\n\n{opts.boundary}\n")
    rules = ("# 项目规则\n\n先读 [项目目标](../PROJECT.md)。核心技能按当前版本读取对应指导。"
             "采用默认目录。执行前取得明确范围、资源和权限。\n\n"
             "## 访问与判断\n\n" + opts.boundary + "\n")
    entry = ("# 项目入口\n\n工作前阅读 [项目规则](workflow/PROJECT_RULES.md)，"
             "先确定允许访问的材料。以项目文件和操作者授权接续任务。\n")
    files = {"PROJECT.md": project.encode(),
             "workflow/PROJECT_RULES.md": encode({"version": release}, rules.encode())}
    if opts.platform != "claude":
        files["AGENTS.md"] = entry.encode()
    if opts.platform in ("claude", "both", "all"):
        files["CLAUDE.md"] = entry.encode()
    for key in files:
        path = inside(root, key)
        if path.exists():
            require(path.is_file() and path.read_bytes() == files[key],
                    f"请按接入指导保留并合并已有文件 {key}")
    created = []
    for key, content in files.items():
        if not (root / key).exists():
            save(root / key, content)
            created.append(key)
    return created


def run_file(board: Board, name: str) -> Path:
    require(bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", name)), "运行名格式错误")
    return inside(board.root, (board.runs / f"{name}.md").relative_to(board.root).as_posix())


def read_run(board: Board, name: str) -> tuple[dict, bytes, bytes]:
    path = run_file(board, name)
    old = path.read_bytes()
    info, body = parse(old, path)
    scope = strings(info.get("scope"), f"{path} scope")
    require(info.get("status") in ("active", "hold", "ended") and scope
            and type(info.get("parallel")) is int and info["parallel"] > 0
            and nonempty(info.get("authority")) and nonempty(info.get("limits")), f"{path} 运行字段不全")
    for key in scope:
        board.get(key)
    return info, body, old


def validate_loop(board: Board, fields: dict, path: Path) -> None:
    require(fields.get("mode") in LOOP_MODES, f"{path} mode 须为 high 或 low")
    require(fields.get("phase") in LOOP_PHASES, f"{path} phase 无效")
    require(type(fields.get("round")) is int and fields["round"] > 0, f"{path} round 须为正整数")
    revs = fields.get("draft_revisions", 0)
    max_revs = fields.get("max_revisions", 2)
    require(type(revs) is int and revs >= 0 and type(max_revs) is int and max_revs >= 0,
            f"{path} 修订计数须为非负整数")
    if fields.get("discussion") is not None:
        disc = inside(board.root, fields["discussion"])
        require(disc.is_relative_to(board.discussions) and disc.name == "README.md",
                f"{path} discussion 须指向讨论目录 README.md")
    if fields.get("active_run") is not None:
        require(run_file(board, fields["active_run"]).is_file(),
                f"{path} active_run 找不到运行记录 {fields['active_run']}")
    budget = fields.get("budget", {})
    require(isinstance(budget, dict), f"{path} budget 须为映射")
    if "max_tickets" in budget:
        require(type(budget["max_tickets"]) is int and budget["max_tickets"] > 0,
                f"{path} budget.max_tickets 须为正整数")
    if "published" in budget:
        require(type(budget["published"]) is int and budget["published"] >= 0,
                f"{path} budget.published 须为非负整数")
    if "parallel" in budget:
        require(type(budget["parallel"]) is int and budget["parallel"] > 0,
                f"{path} budget.parallel 须为正整数")
    if "limits" in budget:
        require(nonempty(budget["limits"]), f"{path} budget.limits 不能为空")
    if "authority" in budget:
        require(nonempty(budget["authority"]), f"{path} budget.authority 不能为空")
    sessions = fields.get("sessions", {})
    require(isinstance(sessions, dict), f"{path} sessions 须为映射")
    for role, item in sessions.items():
        require(role in ("decision", "execution") and isinstance(item, dict),
                f"{path} sessions.{role} 无效")


def read_loop(board: Board) -> tuple[dict, bytes, bytes]:
    path = board.loop_file
    raw = path.read_bytes()
    fields, body = parse(raw, path)
    validate_loop(board, fields, path)
    return fields, body, raw


def active_loop(board: Board) -> tuple[dict, bytes, bytes] | None:
    if not board.loop_file.is_file():
        return None
    fields, body, raw = read_loop(board)
    return None if fields["phase"] == "stopped" else (fields, body, raw)


PARKING_PHASES = ("awaiting_operator", "awaiting_draft_review", "paused", "escalated")


def _handoff_status(board: Board) -> dict:
    handoff = inside(board.root, "workflow/loop-handoff.md")
    return {
        "manager_context": usage.manager_health(routing.profile()["thresholds"]),
        "handoff_file": {"path": "workflow/loop-handoff.md", "exists": handoff.is_file()},
    }


def write_loop(board: Board, fields: dict, body: bytes, raw: bytes | None, note: str | None = None) -> dict:
    validate_loop(board, fields, board.loop_file)
    if note:
        body += f"\n- {now_iso()} [round {fields['round']}] {fields['mode']}/{fields['phase']} — {note}\n".encode()
    save(board.loop_file, encode(fields, body), raw)
    result = {"active": fields["phase"] != "stopped", "path": str(board.loop_file), **fields}
    if fields["phase"] in PARKING_PHASES:
        result.update(_handoff_status(board))
    return result


def require_high_budget(fields: dict) -> dict:
    budget = fields.get("budget", {})
    require(type(budget.get("max_tickets")) is int and type(budget.get("parallel")) is int
            and nonempty(budget.get("limits")) and nonempty(budget.get("authority")),
            "高自动化推进前须先通过 loop approve 登记本轮预算卡（max_tickets、parallel、limits）")
    if routing.profile()["models"]:
        require(nonempty(budget.get("max_executor")), "自动派发前须明确 --max-executor")
    return budget


def manage_loop(board: Board, opts) -> dict:
    action = opts.action
    exists = board.loop_file.is_file()
    if action == "status":
        extra = _handoff_status(board)
        if not exists:
            return {"active": False, "path": str(board.loop_file), **extra}
        fields, _, _ = read_loop(board)
        return {"active": fields["phase"] != "stopped", "path": str(board.loop_file), **fields, **extra}
    if action == "start":
        if exists:
            fields, body, raw = read_loop(board)
            was_stopped = fields["phase"] == "stopped"
            if opts.mode:
                fields["mode"] = opts.mode
            if was_stopped:
                fields["round"] += 1
                fields["draft_revisions"] = 0
                fields["budget"] = {}
                fields["sessions"] = {}
            fields["phase"] = opts.phase or ("reviewing" if was_stopped else fields["phase"])
        else:
            require(opts.mode in LOOP_MODES, "首次启动须通过 --mode 指定 high 或 low")
            fields = {
                "mode": opts.mode,
                "phase": opts.phase or "reviewing",
                "round": 1,
                "draft_revisions": 0,
                "max_revisions": opts.max_revisions if opts.max_revisions is not None else 2,
                "budget": {},
                "sessions": {},
            }
            body = b"# Project Loop\n"
            raw = None
        if opts.max_revisions is not None:
            fields["max_revisions"] = opts.max_revisions
        if opts.discussion:
            fields["discussion"] = opts.discussion
        sessions = fields.setdefault("sessions", {})
        if opts.decision_model or opts.decision_reasoning:
            dec = sessions.setdefault("decision", {})
            if opts.decision_model:
                dec["model"] = opts.decision_model
            if opts.decision_reasoning:
                dec["reasoning"] = opts.decision_reasoning
        if opts.execution_model or opts.execution_reasoning:
            exe = sessions.setdefault("execution", {})
            if opts.execution_model:
                exe["model"] = opts.execution_model
            if opts.execution_reasoning:
                exe["reasoning"] = opts.execution_reasoning
        return write_loop(board, fields, body, raw, opts.reason or "启动或更新 project-loop")
    require(exists, "尚未启动 project-loop，请先运行 loop start")
    fields, body, raw = read_loop(board)
    if action == "stop":
        require(nonempty(opts.reason), "请提供停止原因 --reason")
        fields["phase"] = "stopped"
        return write_loop(board, fields, body, raw, opts.reason)
    require(fields["phase"] != "stopped", "project-loop 已停止，请先运行 loop start 重新启用")
    if action == "escalate":
        require(nonempty(opts.reason), "请提供升级停车原因 --reason")
        fields["phase"] = "escalated"
        return write_loop(board, fields, body, raw, opts.reason)
    if action == "approve":
        require(nonempty(opts.authority), "请通过 --authority 记录操作者确认依据")
        if opts.mode:
            fields["mode"] = opts.mode
        if opts.discussion:
            fields["discussion"] = opts.discussion
        from_draft_stop = fields["phase"] == "awaiting_draft_review"
        target = opts.next_phase or ("publishing" if from_draft_stop else "drafting")
        budget = dict(fields.get("budget", {}))
        if not from_draft_stop and target == "drafting":
            budget = {"authority": opts.authority, "published": 0}
            fields["draft_revisions"] = 0
        else:
            budget["authority"] = opts.authority
            budget.setdefault("published", 0)
            budget["draft_approved"] = True
        if opts.max_tickets is not None:
            budget["max_tickets"] = opts.max_tickets
        if opts.parallel is not None:
            budget["parallel"] = opts.parallel
        if opts.limits is not None:
            budget["limits"] = opts.limits
        if opts.max_executor is not None:
            routing.caps(opts.max_executor)
            budget["max_executor"] = opts.max_executor
        if opts.max_analysis is not None:
            routing.caps(opts.max_analysis)
            budget["max_analysis"] = opts.max_analysis
        fields["budget"] = budget
        fields["phase"] = target
        if fields["mode"] == "high" and target in ("drafting", "publishing", "executing"):
            require_high_budget(fields)
        return write_loop(board, fields, body, raw, opts.reason or f"记录操作者授权：{opts.authority}")
    target = opts.phase_value or opts.phase or fields["phase"]
    if opts.mode:
        fields["mode"] = opts.mode
    if opts.discussion:
        fields["discussion"] = opts.discussion
    if opts.next_round:
        require(not fields.get("active_run"), "仍有未结束的 active_run，请先 end 运行记录")
        fields["round"] += 1
        fields["draft_revisions"] = 0
        fields["budget"] = {}
        fields["sessions"] = {}
        target = opts.phase_value or opts.phase or "reviewing"
    if target in ("publishing", "executing") and target != fields["phase"]:
        require(fields["phase"] not in ("reviewing", "awaiting_operator", "escalated"),
                f"不能从 {fields['phase']} 直接跳至 {target}，须先经 loop approve")
        if fields["mode"] == "high":
            require_high_budget(fields)
            require(fields.get("draft_revisions", 0) <= fields.get("max_revisions", 2),
                    "草案修订次数超限，请先升级由操作者裁决")
        else:
            require(fields.get("budget", {}).get("draft_approved"),
                    "低自动化须先停在 awaiting_draft_review 并经 loop approve 确认后再进入发布或执行")
    fields["phase"] = target
    return write_loop(board, fields, body, raw, opts.reason or "更新循环阶段")


def board_issues(board: Board, check_links: bool) -> list[str]:
    issues = []
    for ticket in board.tickets.values():
        board.check_products(ticket)
        if ticket.fields.get("run"):
            info = read_run(board, ticket.fields["run"])[0]
            require(ticket.identifier in info["scope"], f"{ticket.identifier} 不在运行范围内")
        if check_links:
            issues.extend(board.issues(ticket))
    for path in board.runs.glob("*.md"):
        _, body, _ = read_run(board, path.stem)
        if check_links:
            issues.extend(board.links(path, body))
    if board.loop_file.is_file():
        _, loop_body, _ = read_loop(board)
        if check_links:
            issues.extend(board.links(board.loop_file, loop_body))
    handoff = inside(board.root, "workflow/loop-handoff.md")
    if check_links and handoff.is_file():
        issues.extend(board.links(handoff, handoff.read_bytes()))
    if check_links:
        for filename in ("AGENTS.md", "CLAUDE.md", "PROJECT.md", "workflow/PROJECT_RULES.md"):
            path = inside(board.root, filename)
            if path.is_file():
                body = read(path)[1] if filename.startswith("workflow/") else path.read_bytes()
                issues.extend(board.links(path, body))
            elif filename == "PROJECT.md":
                issues.append(filename)
    return issues


def check_overlap(board: Board, scope: list[str]) -> None:
    for previous in board.runs.glob("*.md"):
        prior = read_run(board, previous.stem)[0]
        if prior["status"] != "ended":
            overlap = set(prior["scope"]).intersection(scope)
            require(not overlap, f"与已有运行 {previous.stem} 重复 {sorted(overlap)}")


def check_models(board, budget, drafts, ids):
    for key in ids:
        routing.check_budget(board.get(key).fields["executor"], budget)
    for name in drafts:
        path = inside(board.root, name)
        require(path.is_relative_to(board.discussions), "草案须在讨论目录")
        fields, _ = read(path)
        executor = fields.get("executor")
        require(isinstance(executor, dict) and nonempty(executor.get("model"))
                and nonempty(executor.get("reasoning")), "草案缺少执行模型或档位")
        routing.validate(executor)
        routing.check_budget(executor, budget)
        if executor.get("requests", 0) > routing.profile()["thresholds"]["boundaries"][-1]:
            require(nonempty(executor.get("size_reason")), "保留特大型单票须说明 size_reason")


def launch_batch(board: Board, opts) -> dict:
    """在单把锁内原子完成预算校验、批量发布、链接检查、运行立项与阶段推进。"""
    rpath = run_file(board, opts.name)
    require(not rpath.exists(), f"运行记录已存在 {opts.name}")
    strings(opts.draft, "draft")
    strings(opts.id, "id")
    for extra in opts.id:
        require(board.get(extra).state == "unassigned", f"{extra} 非未认领状态")
    loop_state = active_loop(board)
    parallel = opts.parallel
    limits = opts.limits
    if loop_state is not None:
        lfields, lbody, lraw = loop_state
        mode, phase = lfields["mode"], lfields["phase"]
        require(not lfields.get("active_run"), "仍有活跃运行")
        budget = lfields.get("budget", {})
        if mode == "high":
            require(phase in ("drafting", "publishing"),
                    f"高自动化阶段 {phase} 不能执行 launch，须处于 drafting 或 publishing")
            require_high_budget(lfields)
            require(lfields.get("draft_revisions", 0) <= lfields.get("max_revisions", 2),
                    "草案修订次数超限，请升级等待操作者裁决")
        else:
            require(phase in ("publishing", "drafting", "awaiting_draft_review")
                    and budget.get("draft_approved"),
                    "低自动化执行 launch 前须先在 awaiting_draft_review 经 loop approve 确认")
        if "max_tickets" in budget:
            require(budget.get("published", 0) + len(opts.draft) <= budget["max_tickets"],
                    "超出本轮预算卡允许的票数上限")
        if parallel is None:
            parallel = budget.get("parallel", 1)
        if "parallel" in budget:
            require(parallel <= budget["parallel"], "并行数超出本轮预算卡上限")
        if limits is None:
            limits = budget.get("limits")
    else:
        if parallel is None:
            parallel = 1
    require(nonempty(opts.approval) and nonempty(limits) and type(parallel) is int and parallel > 0,
            "授权出处、运行限制 limits 和正整数 parallel 必须明确")
    existing_issues = board_issues(board, check_links=True)
    require(not existing_issues, "失效引用 " + ", ".join(existing_issues))
    check_overlap(board, opts.id)
    check_models(board, loop_state[0]["budget"] if loop_state else {}, opts.draft, opts.id)
    published = board.publish_many(opts.draft, opts.series, opts.approval, check_links=True)
    pub_ids = [item["id"] for item in published]
    scope = pub_ids + [item for item in opts.id if item not in pub_ids]
    check_overlap(board, scope)
    rfields = dict(scope=scope, status="active", parallel=parallel,
                   authority=opts.approval, limits=limits)
    rbody = f"# {opts.name}\n\n## 授权变化与跨票决定\n\n## 系列验收与交付入口\n".encode()
    save(rpath, encode(rfields, rbody))
    if loop_state is not None:
        lfields["phase"] = "executing"
        lfields["active_run"] = opts.name
        budget = lfields.setdefault("budget", {})
        budget["published"] = budget.get("published", 0) + len(published)
        write_loop(board, lfields, lbody, lraw, f"批量发布 {pub_ids} 并建立运行 {opts.name}")
    return {"published": pub_ids, "run": opts.name, "path": str(rpath),
            "scope_count": len(scope), "status": "active"}


def manage_run(board: Board, opts) -> dict:
    path = run_file(board, opts.name)
    loop_state = active_loop(board)
    if opts.command == "begin":
        require(bool(opts.id) != bool(opts.series), "请指定一个系列或明确列出票号")
        strings(opts.id or [], "id")
        strings(opts.exclude, "exclude")
        require(nonempty(opts.authority) and nonempty(opts.limits) and opts.parallel > 0,
                "授权、上限和并行数必须明确")
        if loop_state is not None:
            lfields, lbody, lraw = loop_state
            require(lfields["phase"] not in ("reviewing", "awaiting_operator", "escalated"),
                    f"当前循环阶段 {lfields['phase']} 不能直接启动运行")
            if lfields["mode"] == "low":
                require(lfields.get("budget", {}).get("draft_approved"),
                        "低自动化须先经草案审查确认后再启动运行")
            else:
                require_high_budget(lfields)
            budget = lfields.get("budget", {})
            if "parallel" in budget:
                require(opts.parallel <= budget["parallel"], "并行数超出本轮预算卡上限")
        for key in opts.exclude:
            board.get(key)
        scope = [t.identifier for t in board.select(opts.series, opts.id)
                 if t.state == "unassigned" and t.identifier not in opts.exclude]
        require(scope, "范围内没有未认领的票，已有运行请直接接续")
        if loop_state:
            require(not lfields.get("active_run"), "仍有活跃运行")
            check_models(board, budget, [], scope)
        check_overlap(board, scope)
        fields = dict(scope=scope, status="active", parallel=opts.parallel,
                      authority=opts.authority, limits=opts.limits)
        body = f"# {opts.name}\n\n## 授权变化与跨票决定\n\n## 系列验收与交付入口\n".encode()
        save(path, encode(fields, body))
        if loop_state is not None:
            lfields["phase"] = "executing"
            lfields["active_run"] = opts.name
            write_loop(board, lfields, lbody, lraw, f"建立运行 {opts.name}")
    else:
        fields, body, original = read_run(board, opts.name)
        status = fields["status"]
        require(nonempty(opts.reason), "请说明本次变更的依据")
        valid = {"hold": ("active",), "continue": ("hold",), "end": ("active", "hold")}
        require(status in valid[opts.command], f"{status} 不能执行 {opts.command}")
        if opts.command == "continue" and loop_state is not None:
            require(loop_state[0]["phase"] != "escalated",
                    "循环处于 escalated 升级停车态，须先经 loop approve 确认后再恢复运行")
        if opts.command == "end":
            require(not any(t.fields.get("run") == opts.name and t.state in ("claimed", "paused")
                            for t in board.tickets.values()), "仍有在途票，请使用 hold 保留接续条件")
        fields["status"] = {"hold": "hold", "continue": "active", "end": "ended"}[opts.command]
        body += f"\n- {now_iso()} {fields['status']} — {opts.reason}\n".encode()
        save(path, encode(fields, body), original)
        if loop_state is not None and loop_state[0].get("active_run") == opts.name:
            lfields, lbody, lraw = loop_state
            if opts.command == "hold" and lfields["phase"] != "escalated":
                lfields["phase"] = "paused"
                write_loop(board, lfields, lbody, lraw, f"挂起运行 {opts.name}：{opts.reason}")
            elif opts.command == "continue":
                lfields["phase"] = "executing"
                write_loop(board, lfields, lbody, lraw, f"恢复运行 {opts.name}：{opts.reason}")
            elif opts.command == "end":
                lfields["round"] += 1
                lfields["phase"] = "reviewing"
                lfields.pop("active_run", None)
                lfields["draft_revisions"] = 0
                lfields["budget"] = {}
                lfields["sessions"] = {}
                write_loop(board, lfields, lbody, lraw, f"结束运行 {opts.name}，进入下一轮审查")
    result = {"path": str(path), "scope_count": len(fields["scope"]), "status": fields["status"]}
    if opts.command in ("hold", "end"):
        result.update(_handoff_status(board))
    return result


def run_guarded(root: Path, config: dict, pw_lock: Path, glock: Path, opts, cmd: list[str]) -> int:
    """在内核文件锁保护下运行子会话，禁止其调用治理命令并自动同步会话编号与额度中断。"""
    if opts.instruction:
        require(not cmd and opts.role == "decision" and opts.model and opts.reasoning,
                "配置派发需要决策角色、模型和强度")
        cmd, _ = routing.command(routing.profile(), vars(opts), opts.instruction, opts.session_id, opts.permit)
    require(cmd, "请在 -- 之后提供要派发的子会话命令")
    try:
        with FileLock(str(glock), timeout=0):
            with FileLock(str(pw_lock), timeout=10):
                board = Board(root, config)
                loop_state = active_loop(board)
                require(loop_state is not None, "请先运行 loop start 启动 project-loop")
                lfields, lbody, lraw = loop_state
                if opts.role == "execution":
                    require(lfields["phase"] == "executing" and lfields.get("active_run"),
                            "执行须先获批立项")
                    info = read_run(board, lfields["active_run"])[0]
                    require(info["status"] == "active" and len(info["scope"]) == 1
                            and not lfields["budget"].get("max_executor")
                            and not lfields["budget"].get("max_analysis")
                            and board.get(info["scope"][0]).fields["executor"]["mode"] == "single"
                            and not routing.profile()["models"],
                            "托管执行请使用 dispatch 按票派发")
                else:
                    require(opts.phase != "executing" and lfields["phase"] not in ("executing", "paused"),
                            "决策角色不可进入执行阶段")
                    if routing.profile()["models"]:
                        require(opts.instruction, "有个人模型配置时请用 --instruction 派发决策")
                require(lfields["phase"] != "escalated",
                        "当前处于 escalated 升级停车态，须先经操作者确认调用 loop approve")
                if opts.revision:
                    revs = lfields.get("draft_revisions", 0) + 1
                    limit = lfields.get("max_revisions", 2)
                    if revs > limit:
                        lfields["phase"] = "escalated"
                        write_loop(board, lfields, lbody, lraw,
                                   f"草案退回次数超过上限 {limit}，自动升级等待操作者裁决")
                        raise ValueError(f"草案退回修改已超上限 {limit} 次，已自动切换为 escalated")
                    lfields["draft_revisions"] = revs
                if opts.phase:
                    if lfields["mode"] == "high" and opts.phase in ("drafting", "executing"):
                        require_high_budget(lfields)
                    lfields["phase"] = opts.phase
                entry = lfields.setdefault("sessions", {}).setdefault(opts.role, {})
                if opts.instruction and opts.session_id:
                    require((entry.get("id"), entry.get("model"), entry.get("reasoning")) ==
                            (opts.session_id, opts.model, opts.reasoning),
                            "续接须使用本轮登记的会话编号、模型和思考强度")
                elif opts.instruction:
                    entry.pop("id", None)
                if opts.session_id:
                    entry["id"] = opts.session_id
                if opts.model:
                    entry["model"] = opts.model
                if opts.reasoning:
                    entry["reasoning"] = opts.reasoning
                write_loop(board, lfields, lbody, lraw, f"派发 {opts.role} 子会话")
            env = os.environ.copy()
            env["PW_ROLE"] = "worker"
            env["CODEX_TASK_PROJECT"] = str(root)
            detected_sid = None
            proc = subprocess.Popen(cmd, cwd=str(root), env=env, stderr=subprocess.PIPE)
            assert proc.stderr is not None
            for line in iter(proc.stderr.readline, b""):
                sys.stderr.buffer.write(line)
                sys.stderr.buffer.flush()
                match = SESSION_PATTERN.search(line.decode("utf-8", errors="replace"))
                if match and match[1] != "unknown":
                    detected_sid = match[1]
            rc = proc.wait()
            with FileLock(str(pw_lock), timeout=10):
                board = Board(root, config)
                latest = active_loop(board)
                if latest is not None:
                    lfields, lbody, lraw = latest
                    if opts.instruction and (not detected_sid or (opts.session_id and detected_sid != opts.session_id)):
                        rc = rc or 1
                    elif detected_sid:
                        lfields.setdefault("sessions", {}).setdefault(opts.role, {})["id"] = detected_sid
                    tag = "ok" if rc == 0 else "quota_exhausted" if rc == 75 else "error"
                    lfields["last_exit"] = {"role": opts.role, "code": rc, "status": tag}
                    note = f"{opts.role} 子会话退出（code={rc}）"
                    if rc == 75:
                        lfields["phase"] = "paused"
                        run_name = lfields.get("active_run")
                        if run_name and run_file(board, run_name).is_file():
                            rfields, rbody, rraw = read_run(board, run_name)
                            if rfields["status"] == "active":
                                rfields["status"] = "hold"
                                rbody += f"\n- {now_iso()} hold — 子会话退出码 75（额度耗尽），自动挂起\n".encode()
                                save(run_file(board, run_name), encode(rfields, rbody), rraw)
                        note = f"{opts.role} 子会话触发额度耗尽（退出码 75），已自动挂起等待恢复"
                    write_loop(board, lfields, lbody, lraw, note)
            return rc
    except Timeout as error:
        raise ValueError("受托管子会话运行期间禁止嵌套或并发调用治理命令") from error


def stamp(board: Board, key: str) -> int:
    ticket = board.get(key)
    files = [ticket.path] + [inside(board.root, item) for item in ticket.fields.get("products", [])]
    return max(p.stat().st_mtime_ns for p in files)


def mark_reviewed(board: Board, opts) -> list[str]:
    path = inside(board.root, opts.discussion)
    require(path.is_relative_to(board.discussions) and path.name == "README.md",
            "请指定讨论目录下的 README.md")
    old = path.read_bytes()
    fields, body = parse(old, path)
    coverage = fields.setdefault("reviewed", {})
    require(isinstance(coverage, dict), f"{path} reviewed 字段应为映射")
    for key in opts.ids:
        coverage[key] = stamp(board, key)
    save(path, encode(fields, body), old)
    return opts.ids


def listing(board: Board, opts) -> dict:
    require(0 < opts.limit <= 200 and opts.offset >= 0, "limit 为 1 至 200，offset 非负")
    scope = set(read_run(board, opts.run)[0]["scope"]) if opts.run else None
    covered = {}
    if opts.unreviewed:
        for path in board.discussions.glob("*/README.md"):
            require(path.resolve() == path, f"讨论入口包含符号链接 {path}")
            fields, _ = read(path)
            notes = fields.get("reviewed", {})
            require(isinstance(notes, dict), f"{path} reviewed 字段应为映射")
            for key, value in notes.items():
                require(type(value) is int, f"{path} 的 {key} 缺少审查时间依据")
                covered[key] = max(value, covered.get(key, 0))
    found = []
    for ticket in board.select(opts.series, opts.id):
        key = ticket.identifier
        if scope is not None and key not in scope:
            continue
        if opts.state and ticket.state != opts.state:
            continue
        if opts.ready and (ticket.state != "unassigned" or board.blockers(ticket)):
            continue
        if opts.unreviewed and (ticket.state == "unassigned" or covered.get(key) == stamp(board, key)):
            continue
        found.append(ticket)
    return {"matches": len(found), "items": [
        dict(ticket.summary(board.root), blocked_by=board.blockers(ticket))
        for ticket in found[opts.offset:opts.offset + opts.limit]
    ]}


def operate(board: Board, opts):
    command = opts.command
    if command == "advance":
        return dispatch.advance(board, opts)
    if command == "usage":
        ids = read_run(board, opts.run)[0]["scope"] if opts.run else [opts.id]
        reports = [usage.report(board, key) for key in ids]
        if opts.summary:
            require(not opts.detail, "请分别查询汇总或明细")
            return usage.summary(reports)
        if not opts.detail:
            for item in reports:
                records = item.pop("records")
                item["models"] = sorted({r["model"]+"@"+r["reasoning"] for r in records if "model" in r})
        return reports
    if command == "check":
        issues = board_issues(board, opts.links)
        require(not issues, "失效引用 " + ", ".join(issues))
        return {"count": len(board.tickets), "states": {
            state: sum(t.state == state for t in board.tickets.values()) for state in STATES}}
    if command == "list":
        return listing(board, opts)
    if command == "show":
        ticket = board.get(opts.id)
        return {"path": str(ticket.path), "fields": ticket.fields, "blocked_by": board.blockers(ticket)}
    if command == "loop":
        return manage_loop(board, opts)
    if command == "launch":
        return launch_batch(board, opts)
    if command == "publish":
        loop_state = active_loop(board)
        if loop_state is not None:
            lfields, lbody, lraw = loop_state
            require(lfields["phase"] == "publishing",
                    f"托管激活时阶段 {lfields['phase']} 不能直接 publish，请使用 launch 或先经 loop approve 进入 publishing")
            budget = lfields.get("budget", {})
            if lfields["mode"] == "high" or "max_tickets" in budget:
                require(type(budget.get("max_tickets")) is int, "发布前须先登记本轮 max_tickets 预算")
                require(budget.get("published", 0) + 1 <= budget["max_tickets"],
                        "超出本轮预算卡允许的票数上限")
        check_models(board, loop_state[0]["budget"] if loop_state else {}, [opts.draft], [])
        summary = board.publish(opts.draft, opts.series, opts.approval)
        if loop_state is not None:
            budget = lfields.setdefault("budget", {})
            budget["published"] = budget.get("published", 0) + 1
            write_loop(board, lfields, lbody, lraw, f"发布执行票 {summary['id']}")
        return summary
    if command == "reviewed":
        return mark_reviewed(board, opts)
    if command in ("begin", "hold", "continue", "end"):
        return manage_run(board, opts)
    if command in ("claim", "resume"):
        loop_state = active_loop(board)
        if loop_state:
            require(loop_state[0]["phase"] == "executing" and opts.run and
                    opts.run == loop_state[0].get("active_run"), "请核查当前授权运行")
            routing.check_budget(board.get(opts.id).fields["executor"], loop_state[0]["budget"])
    if command == "claim":
        for path in board.runs.glob("*.md"):
            previous = read_run(board, path.stem)[0]
            if previous["status"] != "ended" and opts.id in previous["scope"]:
                require(opts.run == path.stem, f"{opts.id} 已在运行范围内，请使用 --run {path.stem}")
    return board.change(opts, read_run(board, opts.run)[0] if opts.run else None)


def run(root: Path, source: Path, release: str, args: list[str]) -> int:
    """读取安装包指导或对指定项目执行一项操作。"""
    split = args.index("--") if "--" in args else len(args)
    head, tail = args[:split], args[split + 1:] if split < len(args) else []
    opts = parser().parse_args(head)
    require(not tail or opts.command == "guard", "仅 guard 子命令支持在 -- 之后传入外部命令")
    require(root.is_dir(), f"找不到项目目录 {root}")
    if opts.command == "models":
        if opts.template:
            print((source / "core/models.example.yaml").read_text(encoding="utf-8"))
            return 0
        profile = routing.profile()
        profile.pop("clients")
        if opts.role:
            require(opts.role in profile["roles"], "个人配置未定义此角色")
            profile["roles"] = {opts.role: profile["roles"][opts.role]}
        profile["workload"] = routing.workload(opts.requests, profile)
        if opts.quota:
            profile["codex"] = usage.quota()
        print(json.dumps(profile, ensure_ascii=False))
        return 0
    if opts.command == "wait-job":
        require(opts.pid > 0 and opts.timeout > 0, "进程号与超时须为正整数")
        os.kill(opts.pid, 0)
        return subprocess.run(["timeout", str(opts.timeout), "tail", f"--pid={opts.pid}",
                               "-s", "60", "-f", os.devnull]).returncode
    if opts.command == "guide":
        print((source / "core" / f"{opts.topic}.md").read_text(encoding="utf-8"))
        return 0
    rules = inside(root, "workflow/PROJECT_RULES.md")
    if opts.command != "init":
        require(rules.is_file(), "尚未接入本项目，请使用 project-setup")
    is_governance = (opts.command in (*GOVERNANCE, "advance", "dispatch")
                     and not (opts.command == "loop" and opts.action == "status"))
    if is_governance:
        require(os.environ.get("PW_ROLE") != "worker", "受托管子会话禁止调用治理命令")
    pw_lock = inside(root, "workflow/.pw.lock")
    if os.getenv("PW_TICKET") and opts.command in ("claim", "pause", "resume", "resolve"):
        require(opts.command == "pause" and opts.id == os.environ["PW_TICKET"],
                "受托执行者仅可暂停本票，交付后由管理者核查")
    if opts.command == "dispatch":
        try:
            with FileLock(str(guard_lock_path(root, source)), timeout=0):
                return dispatch.batch(root, read(rules)[0], pw_lock, opts)
        except Timeout as error:
            raise ValueError("当前已有派发，请一次指定本批并行票号") from error
    if opts.command == "guard":
        config, _ = read(rules)
        require(config.get("version") == release, "工作流版本已改变")
        return run_guarded(root, config, pw_lock, guard_lock_path(root, source), opts, tail)

    def execute():
        if opts.command == "init":
            return {"created": initialize(root, release, opts)}
        config, _ = read(rules)
        require(config.get("version") == release, "工作流版本已改变")
        return operate(Board(root, config), opts)

    read_only = (opts.command in ("list", "show", "check", "init", "usage")
                 or (opts.command == "loop" and opts.action == "status"))
    if read_only:
        result = execute()
    elif is_governance:
        try:
            with FileLock(str(guard_lock_path(root, source)), timeout=0):
                with FileLock(str(pw_lock), timeout=10):
                    result = execute()
        except Timeout as error:
            raise ValueError("受托管子会话运行期间禁止调用治理命令") from error
    else:
        with FileLock(str(pw_lock), timeout=10):
            result = execute()
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0
