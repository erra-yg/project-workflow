"""离线命令。项目数据限定在 --root，发行材料由已安装版本提供。"""

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from filelock import FileLock

from board import Board, STATES, inside, nonempty, require, strings
from document import encode, parse, read, save


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pw.py [--root PROJECT]", allow_abbrev=False)
    commands = p.add_subparsers(dest="command", required=True)
    guide = commands.add_parser("guide")
    guide.add_argument("topic", choices=["setup", "decision", "design", "execution", "report",
                                          "recovery", "templates", "tool"])
    init = commands.add_parser("init")
    for field in ("goal", "success", "boundary"):
        init.add_argument("--" + field, required=True)
    init.add_argument("--platform", choices=["codex", "claude", "both"], default="codex")
    commands.add_parser("check").add_argument("--links", action="store_true")
    commands.add_parser("show").add_argument("id")
    publish = commands.add_parser("publish")
    for field in ("series", "draft", "approval"):
        publish.add_argument("--" + field, required=True)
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
    return p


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
    if opts.platform != "codex":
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


def manage_run(board: Board, opts) -> dict:
    path = run_file(board, opts.name)
    if opts.command == "begin":
        require(bool(opts.id) != bool(opts.series), "请指定一个系列或明确列出票号")
        strings(opts.id or [], "id")
        strings(opts.exclude, "exclude")
        require(nonempty(opts.authority) and nonempty(opts.limits) and opts.parallel > 0,
                "授权、上限和并行数必须明确")
        for key in opts.exclude:
            board.get(key)
        scope = [t.identifier for t in board.select(opts.series, opts.id)
                 if t.state == "unassigned" and t.identifier not in opts.exclude]
        require(scope, "范围内没有未认领的票，已有运行请直接接续")
        for previous in board.runs.glob("*.md"):
            prior = read_run(board, previous.stem)[0]
            if prior["status"] != "ended":
                overlap = set(prior["scope"]).intersection(scope)
                require(not overlap, f"与已有运行 {previous.stem} 重复 {sorted(overlap)}")
        fields = dict(scope=scope, status="active", parallel=opts.parallel,
                      authority=opts.authority, limits=opts.limits)
        body = f"# {opts.name}\n\n## 授权变化与跨票决定\n\n## 系列验收与交付入口\n".encode()
        save(path, encode(fields, body))
    else:
        fields, body, original = read_run(board, opts.name)
        status = fields["status"]
        require(nonempty(opts.reason), "请说明本次变更的依据")
        valid = {"hold": ("active",), "continue": ("hold",), "end": ("active", "hold")}
        require(status in valid[opts.command], f"{status} 不能执行 {opts.command}")
        if opts.command == "end":
            require(not any(t.fields.get("run") == opts.name and t.state in ("claimed", "paused")
                            for t in board.tickets.values()), "仍有在途票，请使用 hold 保留接续条件")
        fields["status"] = {"hold": "hold", "continue": "active", "end": "ended"}[opts.command]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        body += f"\n- {now} {fields['status']} — {opts.reason}\n".encode()
        save(path, encode(fields, body), original)
    return {"path": str(path), "scope_count": len(fields["scope"]), "status": fields["status"]}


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
    if command == "check":
        issues = []
        for ticket in board.tickets.values():
            board.check_products(ticket)
            if ticket.fields.get("run"):
                info = read_run(board, ticket.fields["run"])[0]
                require(ticket.identifier in info["scope"], f"{ticket.identifier} 不在运行范围内")
            if opts.links:
                issues.extend(board.issues(ticket))
        for path in board.runs.glob("*.md"):
            _, body, _ = read_run(board, path.stem)
            if opts.links:
                issues.extend(board.links(path, body))
        if opts.links:
            for filename in ("AGENTS.md", "CLAUDE.md", "PROJECT.md", "workflow/PROJECT_RULES.md"):
                path = inside(board.root, filename)
                if path.is_file():
                    body = read(path)[1] if filename.startswith("workflow/") else path.read_bytes()
                    issues.extend(board.links(path, body))
                elif filename == "PROJECT.md":
                    issues.append(filename)
        require(not issues, "失效引用 " + ", ".join(issues))
        return {"count": len(board.tickets), "states": {
            state: sum(t.state == state for t in board.tickets.values()) for state in STATES}}
    if command == "list":
        return listing(board, opts)
    if command == "show":
        ticket = board.get(opts.id)
        return {"path": str(ticket.path), "fields": ticket.fields, "blocked_by": board.blockers(ticket)}
    if command == "publish":
        return board.publish(opts.draft, opts.series, opts.approval)
    if command == "reviewed":
        return mark_reviewed(board, opts)
    if command in ("begin", "hold", "continue", "end"):
        return manage_run(board, opts)
    if command == "claim":
        for path in board.runs.glob("*.md"):
            previous = read_run(board, path.stem)[0]
            if previous["status"] != "ended" and opts.id in previous["scope"]:
                require(opts.run == path.stem, f"{opts.id} 已在运行范围内，请使用 --run {path.stem}")
    return board.change(opts, read_run(board, opts.run)[0] if opts.run else None)


def run(root: Path, source: Path, release: str, args: list[str]) -> int:
    """读取安装包指导或对指定项目执行一项操作。"""
    opts = parser().parse_args(args)
    require(root.is_dir(), f"找不到项目目录 {root}")
    if opts.command == "guide":
        print((source / "core" / f"{opts.topic}.md").read_text(encoding="utf-8"))
        return 0
    rules = inside(root, "workflow/PROJECT_RULES.md")
    if opts.command != "init":
        require(rules.is_file(), "尚未接入本项目，请使用 project-setup")
    def execute():
        if opts.command == "init":
            return {"created": initialize(root, release, opts)}
        config, _ = read(rules)
        require(config.get("version") == release, "工作流版本已改变")
        return operate(Board(root, config), opts)
    if opts.command in ("list", "show", "check", "init"):
        result = execute()
    else:
        with FileLock(str(inside(root, "workflow/.pw.lock")), timeout=10):
            result = execute()
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0
