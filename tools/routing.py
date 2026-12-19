"""用户级模型配置、授权与工作量估计。项目文件不能指定可执行程序。"""

import os
import re
from pathlib import Path

import yaml

from document import UniqueLoader

LEVELS = ("minimal", "low", "medium", "high", "xhigh", "max", "ultra", "persistent")
TELEMETRY = ("codex", "agy")
DEFAULTS = dict(context=200000, consecutive=3, compressions=2, requests=250,
                empty_waits=3, boundaries=[50, 150, 250, 400])
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]*")


def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)


def profile():
    directory = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    path = directory / "project-workflow/models.yaml"
    ensure(path.is_absolute(), "个人配置目录必须为绝对路径")
    data = {}
    if path.is_file():
        try:
            data = yaml.load(path.read_bytes(), Loader=UniqueLoader)
        except yaml.YAMLError as error:
            raise ValueError(f"请检查个人配置 {path}") from error
    ensure(isinstance(data, dict), "个人配置应为映射")
    for key in ("models", "clients", "roles", "thresholds"):
        ensure(isinstance(data.setdefault(key, {}), dict), f"{key} 应为映射")
    data["path"] = str(path)
    data["thresholds"] = t = {**DEFAULTS, **data["thresholds"]}
    limits = t["boundaries"]
    ensure(isinstance(limits, list) and len(limits) == 4
           and all(type(i) is int and i > 0 for i in limits)
           and sorted(set(limits)) == limits, "工作量阈值须为四个递增正整数")
    for key in DEFAULTS.keys() - {"boundaries"}:
        ensure(type(t[key]) is int and t[key] > 0, f"{key} 必须为正整数")
    if "manager_context" in t and t["manager_context"] is not None:
        ensure(type(t["manager_context"]) is int and t["manager_context"] > 0,
               "manager_context 必须为正整数")
    return data


def workload(requests, policy):
    if requests is None:
        return "待估计"
    ensure(type(requests) is int and requests > 0, "预计请求次数须为正整数")
    index = sum(requests > n for n in policy["thresholds"]["boundaries"])
    return ("小型", "常规", "较大，审查拆票与 Prewalk", "大型，优先拆票或分阶段",
            "特大型，保留单票须说明原因")[index]


def caps(value):
    """按模型分别给出最高档位，避免跨厂商隐式排序。"""
    result = {}
    for spec in value.split(","):
        name, sep, level = spec.strip().rpartition("@")
        ensure(sep and NAME.fullmatch(name) and name not in result and level in LEVELS,
               "预算格式为 模型@最高强度，多种模型用逗号分隔")
        result[name] = level
    return result


def check_budget(executor, budget):
    for key, spec in [("max_executor", executor), ("max_analysis", executor.get("analysis"))]:
        if spec is None:
            continue
        limit = budget.get(key) or budget.get("max_executor")
        if limit:
            levels = caps(limit)
            model, level = spec["model"], spec["reasoning"]
            ensure(model in levels and level in LEVELS and
                   LEVELS.index(level) <= LEVELS.index(levels[model]),
                   f"{model}@{level} 超出 {key} 预算，须交操作者确认")


def validate(executor):
    mode = executor.get("mode")
    if mode == "prewalk":
        plan = executor.get("analysis")
        ensure(isinstance(plan, dict) and all(isinstance(plan.get(k), str) and plan[k].strip()
               for k in ("model", "reasoning")), "Prewalk 需要 analysis.model 和 reasoning")
        ensure(isinstance(executor.get("design"), str) and executor["design"].strip(),
               "Prewalk 需要 design 相对路径")
        for key in ("supplement", "review"):
            ensure(type(executor.get(key, False)) is bool, f"{key} 应为布尔值")
    else:
        ensure(not any(k in executor for k in ("analysis", "design", "review", "supplement")),
               "分析阶段字段仅用于 Prewalk")
    for key in ("requests", "request_limit"):
        if key in executor:
            ensure(type(executor[key]) is int and executor[key] > 0, f"{key} 应为正整数")


def command(policy, spec, prompt, session=None, permit=None):
    """仅使用操作者目录声明的参数列表，保持任务说明为单个参数。"""
    model, level = spec["model"], spec["reasoning"]
    item = policy["models"].get(model)
    ensure(isinstance(item, dict) and NAME.fullmatch(model) and level in LEVELS,
           f"{model}@{level} 缺少本机派发配置")
    allowed = item.get("auto", [])
    manual = item.get("explicit", [])
    ensure(isinstance(allowed, list) and isinstance(manual, list), "auto 与 explicit 需要列表")
    ensure(level in allowed or (level in manual and permit and permit.strip()),
           f"{model}@{level} 未获自动派发权限，需人工决定或手动接管")
    client = policy["clients"].get(item.get("client"))
    ensure(isinstance(client, dict), f"{model} 无可用通道，请人工接管")
    argv = client.get("command")
    ensure(isinstance(argv, list) and argv and all(isinstance(v, str) and v for v in argv),
           "command 需要参数列表")
    program = Path(argv[0]).expanduser()
    ensure(program.is_absolute() and program.is_file(), f"派发程序不可用 {program}")
    result = [str(program), *argv[1:], "-m", model, "-e", level]
    if session:
        ensure(NAME.fullmatch(session) and "/" not in session, "会话编号无效")
        result.extend(["--resume", session])
    telemetry = client.get("telemetry")
    if telemetry is not None:
        ensure(telemetry in TELEMETRY, "telemetry 须为 codex 或 agy")
    return [*result, "-p", prompt], telemetry
