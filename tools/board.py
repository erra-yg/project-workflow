"""从正式票据重建任务关系。所有修改由调用端持有同一项目锁。"""

import re
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

from document import encode, parse, read, save
import routing

IDENTITY = re.compile(r"([A-Z][A-Z0-9_-]*)-I([0-9]+)")
STATES = ("unassigned", "claimed", "paused", "resolved", "cancelled")
MODES = ("single", "split", "prewalk")
MARKDOWN = MarkdownIt()


def require(test: object, message: str) -> None:
    """给出可定位到输入的错误信息。"""
    if not test:
        raise ValueError(message)


def inside(root: Path, value: str) -> Path:
    """只接受根目录内的相对路径，拒绝跳转和符号链接。"""
    require(isinstance(value, str) and bool(value.strip()), "路径不能为空")
    path = root / value
    require(not Path(value).is_absolute() and ".." not in Path(value).parts
            and path.resolve() == path and path != root, f"不安全的项目路径 {value}")
    return path


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def strings(values: object, field: str) -> list[str]:
    require(isinstance(values, list) and all(nonempty(i) for i in values)
            and len(values) == len(set(values)), f"{field} 应为无重复的字符串列表")
    return values


def validate(fields: dict, path: Path) -> None:
    """检查票据字段、负责人及暂停信息。"""
    for key in ("id", "title", "execution"):
        require(nonempty(fields.get(key)), f"{path} 缺少 {key}")
    match = IDENTITY.fullmatch(fields["id"])
    require(match and int(match[2]) > 0, f"{path} 的 id 格式错误")
    state = fields["execution"]
    require(state in STATES, f"{path} 的 execution 无效")
    strings(fields.get("depends_on"), f"{path} depends_on")
    strings(fields.get("conditions", []), f"{path} conditions")
    executor = fields.get("executor")
    require(isinstance(executor, dict) and nonempty(executor.get("model"))
            and nonempty(executor.get("reasoning")) and executor.get("mode") in MODES,
            f"{path} 需要 executor.model、reasoning 和 mode (single/split/prewalk)")
    routing.validate(executor)
    if "flow" in fields:
        flow = fields["flow"]
        stages = ("analysis", "supplement", "implementation", "review") if executor["mode"] == "prewalk" else ("implementation",)
        require(isinstance(flow, dict) and flow.get("stage") in stages
                and flow.get("status") in ("ready", "running", "interrupted", "returned", "delivered")
                and isinstance(flow.get("sessions"), dict)
                and all(k in ("analysis", "implementation") and nonempty(v)
                        for k, v in flow["sessions"].items()), f"{path} 阶段或会话记录无效")
    if state in ("claimed", "paused"):
        require(nonempty(fields.get("owner")) and nonempty(fields.get("authority")),
                f"{path} 缺少 owner 或 authority")
    if state == "unassigned":
        require(not fields.get("owner"), f"{path} 未认领却已有负责人")
    if state == "paused":
        require(nonempty(fields.get("resume")), f"{path} 缺少 resume")
    if state == "cancelled":
        require(nonempty(fields.get("cancel_reason")), f"{path} 缺少 cancel_reason")
    if "priority" in fields:
        require(type(fields["priority"]) is int, f"{path} priority 应为整数")
    if "run" in fields:
        require(nonempty(fields["run"]), f"{path} 的 run 无效")


@dataclass
class Ticket:
    path: Path
    fields: dict

    @property
    def identifier(self) -> str:
        return self.fields["id"]

    @property
    def state(self) -> str:
        return self.fields["execution"]

    @property
    def series(self) -> str:
        return IDENTITY.fullmatch(self.identifier)[1]

    @property
    def number(self) -> int:
        return int(IDENTITY.fullmatch(self.identifier)[2])

    def summary(self, root: Path) -> dict:
        """给执行者返回选票所需的少量字段。"""
        return dict(path=self.path.relative_to(root).as_posix(), **{
            key: self.fields[key] for key in (
                "id", "title", "execution", "owner", "conditions", "resume", "run"
            ) if self.fields.get(key)
        })


class Board:
    def __init__(self, root: Path, config: dict):
        self.root = root
        self.directory = inside(root, config.get("tickets", "workflow/tickets"))
        self.runs = inside(root, config.get("runs", "workflow/runs"))
        self.discussions = inside(root, config.get("discussions", "workflow/discussions"))
        self.loop_file = inside(root, config.get("loop", "workflow/loop.md"))
        self.tickets: dict[str, Ticket] = {}
        self.designs = set()
        self.reserved = config.get("reserved_through", {})
        require(isinstance(self.reserved, dict) and all(type(n) is int and n >= 0
                for n in self.reserved.values()), "reserved_through 需要系列与非负整数")
        paths = list(self.directory.rglob("*.md"))
        # 接入旧项目时仅显式选入转换过的原票，避免扫描不属于本轮的资料。
        for entry in strings(config.get("adopted", []), "adopted"):
            paths.append(inside(root, entry))
        for path in sorted(paths):
            require(path.resolve() == path and path.suffix == ".md", f"无效票据路径 {path}")
            data, _ = read(path)
            self.add(Ticket(path, data))
        self.check_graph()

    def add(self, ticket: Ticket) -> None:
        validate(ticket.fields, ticket.path)
        executor = ticket.fields["executor"]
        if executor["mode"] == "prewalk":
            design = inside(self.root, executor["design"])
            require(design.suffix == ".md" and not design.is_relative_to(self.directory)
                    and not design.is_relative_to(self.runs) and design not in (
                        self.loop_file, self.root / "PROJECT.md", self.root / "AGENTS.md",
                        self.root / "workflow/PROJECT_RULES.md"),
                    "设计稿不得覆盖项目规则、入口、票据或运行记录")
            require(design not in self.designs, "每张 Prewalk 票须有独立的设计稿")
            self.designs.add(design)
        require(ticket.identifier not in self.tickets, f"重复票号 {ticket.identifier}")
        self.tickets[ticket.identifier] = ticket

    def check_graph(self) -> None:
        """拒绝未知依赖、重复数值编号和循环依赖。"""
        numbered = set()
        graph = TopologicalSorter()
        for key, ticket in self.tickets.items():
            index = (ticket.series, ticket.number)
            require(index not in numbered, f"同一序号存在多种写法 {key}")
            numbered.add(index)
            deps = ticket.fields["depends_on"]
            for dep in deps:
                require(dep in self.tickets, f"{key} 引用了未知依赖 {dep}")
            graph.add(key, *deps)
        try:
            graph.prepare()
        except CycleError as error:
            raise ValueError(f"票据循环依赖 {error.args[1]}") from error

    def get(self, key: str) -> Ticket:
        require(key in self.tickets, f"找不到正式票据 {key}")
        return self.tickets[key]

    def blockers(self, ticket: Ticket) -> list[str]:
        return [key for key in ticket.fields["depends_on"] if self.get(key).state != "resolved"]

    def select(self, series: str | None, ids: list[str] | None) -> list[Ticket]:
        candidates = [self.get(key) for key in ids] if ids else self.tickets.values()
        return sorted((t for t in candidates if not series or t.series == series),
                      key=lambda t: (-t.fields.get("priority", 0), t.series, t.number))

    def publish(self, draft: str, series: str, approval: str) -> dict:
        """在锁内分配永久编号。原草案保留在讨论目录。"""
        return self.publish_many([draft], series, approval)[0]

    def publish_many(self, drafts: list[str], series: str, approval: str,
                     check_links: bool = False) -> list[dict]:
        """在锁内批量分配永久编号，全部校验通过后才写入正式目录。"""
        strings(drafts, "draft")
        require(drafts, "请至少提供一份草案")
        require(re.fullmatch(r"[A-Z][A-Z0-9_-]*", series), "系列代号使用大写字母、数字、_ 或 -")
        staged: list[tuple[Ticket, bytes]] = []
        for draft in drafts:
            path = inside(self.root, draft)
            require(path.is_relative_to(self.discussions) and path.suffix == ".md",
                    "草案必须位于讨论目录")
            fields, body = read(path)
            require(nonempty(approval) and body.strip(), "请填写发布裁决出处和草案正文")
            require(not any(k in fields for k in ("execution", "owner", "run", "authority", "flow")),
                    "草案不能预设状态、认领或执行授权")
            origin = path.relative_to(self.root).as_posix()
            for existing in self.tickets.values():
                require(existing.fields.get("draft") != origin, f"此草案已发布为 {existing.identifier}")
            number = max([self.reserved.get(series, 0)] +
                         [t.number for t in self.select(series, None)]) + 1
            key = f"{series}-I{number:02d}"
            require(fields.get("id", key) == key, f"下一个票号已变为 {key}，请核实草案引用")
            target = self.directory / series / f"{key}.md"
            ticket = Ticket(target, dict(fields, id=key, execution="unassigned",
                                         publication=approval, draft=origin))
            self.add(ticket)
            staged.append((ticket, body))
        self.check_graph()
        planned = {ticket.path.resolve() for ticket, _ in staged}
        problems = []
        for ticket, body in staged:
            self.check_products(ticket)
            if check_links:
                problems.extend(self.links(ticket.path, body, planned))
        require(not problems, "失效引用 " + ", ".join(problems))
        for ticket, body in staged:
            save(ticket.path, encode(ticket.fields, body))
        return [ticket.summary(self.root) for ticket, _ in staged]

    def check_products(self, ticket: Ticket) -> None:
        """只检查项目内列明的交付入口，不打开外部文件。"""
        for value in strings(ticket.fields.get("products", []), f"{ticket.identifier} products"):
            require(inside(self.root, value).exists(), f"{ticket.identifier} 交付入口失效 {value}")

    def issues(self, ticket: Ticket) -> list[str]:
        """使用 Markdown 语法树检查项目内链接。"""
        self.check_products(ticket)
        _, body = read(ticket.path)
        return self.links(ticket.path, body)

    def links(self, path: Path, body: bytes,
              planned: set[Path] | frozenset[Path] = frozenset()) -> list[str]:
        """检查 Markdown 中可定位的文件引用，保留原路径供纠正。"""
        problems = []
        for token in MARKDOWN.parse(body.decode("utf-8")):
            for child in token.children or []:
                href = child.attrGet("href") or child.attrGet("src")
                if not href:
                    continue
                url = urlsplit(href)
                if url.scheme or url.netloc or not url.path:
                    continue
                name = unquote(url.path)
                target = (path.parent / name).resolve()
                filename, sep, line = name.rpartition(":")
                if sep and line.isdigit() and not target.exists() and target not in planned:
                    target = (path.parent / filename).resolve()
                if target.is_relative_to(self.root) and not target.exists() and target not in planned:
                    problems.append(f"{path.relative_to(self.root)} {href}")
        return problems

    def change(self, opts, run: dict | None) -> dict:
        """仅执行已授权的状态变更，复核实际持有人和条件。"""
        ticket = self.get(opts.id)
        old = ticket.path.read_bytes()
        fields, body = parse(old, ticket.path)
        require(fields == ticket.fields, f"{ticket.identifier} 在查询后已改变")
        action = opts.command
        allowed = {"claim": ["unassigned"], "pause": ["claimed"], "resume": ["paused"],
                   "resolve": ["claimed"], "cancel": ["unassigned", "paused", "claimed"]}
        require(ticket.state in allowed[action], f"{ticket.identifier} 现为 {ticket.state}，不能 {action}")
        require(nonempty(opts.authority), "缺少本次操作的授权出处")
        if ticket.state != "unassigned":
            require(fields["owner"] == opts.owner, f"{ticket.identifier} 负责人不符")
            require(fields.get("run") == opts.run, "请指定原运行记录")
        if run is not None:
            require(ticket.identifier in run["scope"], "超出本次运行范围")
            if action in ("claim", "resume"):
                require(run["status"] == "active", "本次运行已停止派工")
                count = sum(t.state == "claimed" and t.fields.get("run") == opts.run
                            for t in self.tickets.values())
                require(count < run["parallel"], "已达本次并行上限")
        if action in ("claim", "resume"):
            require(nonempty(opts.owner), "请给出执行者")
            blockers = self.blockers(ticket)
            require(not blockers, f"仍有依赖 {blockers}")
            if fields.get("conditions") or action == "resume":
                require(nonempty(opts.evidence), "须给出执行条件已经满足的证据")
                fields["condition_evidence"] = opts.evidence
            fields.update(execution="claimed", owner=opts.owner, authority=opts.authority)
            if action == "claim":
                fields["flow"] = dict(stage="analysis" if fields["executor"]["mode"] == "prewalk"
                                      else "implementation", sessions={}, status="ready")
            fields.pop("resume", None)
            if opts.run:
                fields["run"] = opts.run
        elif action == "pause":
            require(nonempty(opts.reason), "请给出等待事项、进展与恢复条件")
            fields.update(execution="paused", resume=opts.reason)
        elif action == "resolve":
            flow = fields.get("flow", {})
            if fields["executor"]["mode"] == "prewalk" or flow.get("managed"):
                require(flow.get("status") == "delivered", "尚未完成阶段交付或设计复核")
            require(not flow.get("waiting"), "仍有待核查作业")
            require(nonempty(opts.evidence), "请给出验收证据和 Outcome 位置")
            self.check_products(ticket)
            fields.update(execution="resolved", acceptance=opts.evidence)
        else:
            require(nonempty(opts.reason), "请给出取消原因")
            fields.update(execution="cancelled", cancel_reason=opts.reason,
                          cancellation=opts.authority)
            fields.pop("resume", None)
        validate(fields, ticket.path)
        save(ticket.path, encode(fields, body), old)
        return Ticket(ticket.path, fields).summary(self.root)
