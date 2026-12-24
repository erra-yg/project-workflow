"""读取有明确会话编号的计数记录，不复制提示词、工具输出或账户信息。"""

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

from board import inside, require
from document import save
from routing import LEVELS


def logs():
    return Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "sessions"


def agy_brain():
    return Path(os.getenv("ANTIGRAVITY_APP_DATA_DIR") or Path.home() / ".gemini/antigravity-cli") / "brain"


def split_agy_model(name):
    if not isinstance(name, str) or not name:
        return None
    base, sep, suffix = name.rpartition("-")
    if sep and suffix in LEVELS:
        return [base, suffix]
    return [name, None]


def manager_health(thresholds):
    """只读检查当前管理会话的上下文与压缩状态，缺日志时安全降级。"""
    sid = os.getenv("ANTIGRAVITY_CONVERSATION_ID")
    if not sid or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        return dict(client="unknown", available=False, recommend_handoff=False, reasons=[],
                    note="当前客户端未暴露管理会话日志，请结合连续轮数与是否出现上下文摘要自行判断换班")
    path = agy_brain() / sid / ".system_generated/logs/transcript.jsonl"
    if not path.is_file():
        return dict(client="agy", session=sid, available=False, recommend_handoff=False, reasons=[])
    seen_req, seen_chk = set(), set()
    requests = compressions = last_context = max_context = 0
    try:
        with path.open("rb") as stream:
            for line in stream:
                if not line.endswith(b"\n"):
                    break
                try:
                    item = json.loads(line)
                except (ValueError, TypeError):
                    continue
                kind, step = item.get("type"), item.get("step_index")
                if kind == "CHECKPOINT":
                    key = step if step is not None else ("chk", compressions)
                    if key not in seen_chk:
                        seen_chk.add(key)
                        compressions += 1
                elif kind == "PLANNER_RESPONSE":
                    key = step if step is not None else ("req", requests)
                    if key not in seen_req:
                        seen_req.add(key)
                        requests += 1
                        total = int(item.get("input_tokens") or 0) + int(item.get("cache_read_tokens") or 0)
                        last_context = total
                        max_context = max(max_context, total)
    except OSError:
        return dict(client="agy", session=sid, available=False, recommend_handoff=False, reasons=[])
    reasons = []
    if compressions >= 1:
        reasons.append(f"管理会话已发生 {compressions} 次上下文压缩")
    limit = thresholds["manager_context"] if "manager_context" in thresholds else 320000
    if isinstance(limit, int) and limit > 0 and last_context >= limit:
        reasons.append(f"当前上下文 {last_context} 已达压缩前换班阈值 {limit}")
    return dict(client="agy", session=sid, available=True, requests=requests,
                compressions=compressions, last_context=last_context,
                max_context=max_context, recommend_handoff=bool(reasons), reasons=reasons)


def quota():
    latest = None
    samples = {}
    for path in sorted(logs().glob("*/*/*/rollout-*.jsonl"),
                       key=lambda p: p.stat().st_mtime, reverse=True)[:10]:
        with path.open("rb") as stream:
            stream.seek(max(0, path.stat().st_size - 4 * 1024**2))
            for line in stream:
                try:
                    item = json.loads(line)
                    rate = item.get("payload", {}).get("rate_limits") or {}
                    if rate.get("limit_id") != "codex":
                        continue
                    stamp = datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00")).timestamp()
                    for key in ("primary", "secondary"):
                        window = rate.get(key) or {}
                        reset = window.get("resets_at")
                        if reset and reset > time.time() and window.get("used_percent") is not None:
                            samples.setdefault(window["window_minutes"], []).append(
                                (stamp, reset, window["used_percent"]))
                    latest = max(stamp, latest or stamp)
                except (KeyError, ValueError, TypeError, AttributeError):
                    continue
    result = []
    for minutes, points in samples.items():
        end, reset, used = max(points)
        if latest - end > 300:
            continue
        start, _, prior = min(x for x in points if abs(x[1]-reset) < 10 and end-x[0] <= 21600)
        speed = (used-prior)*3600/(end-start) if end-start >= 600 and used >= prior else None
        hours = (reset-time.time())/3600
        result.append(dict(minutes=minutes, remaining_percent=100-used, resets_at=reset,
                           sample_age_seconds=round(time.time()-end), recent_points_per_hour=speed,
                           projected_shortfall=(speed*hours > 100-used if speed is not None else None)))
    return result


def path_for(board, key):
    board.get(key)
    return inside(board.root, f"workflow/usage/{key}.json")


def history(board, key):
    path = path_for(board, key)
    return json.loads(path.read_bytes()) if path.exists() else []


def record(board, key, entry):
    path = path_for(board, key)
    old = path.read_bytes() if path.exists() else None
    items = json.loads(old) if old else []
    items.append(entry)
    save(path, json.dumps(items, ensure_ascii=False, indent=2).encode(), old)


class Meter:
    def __init__(self, since, thresholds, executor, previous, resume=None, telemetry="codex"):
        self.since = since
        self.t = thresholds
        self.executor = executor
        self.previous = previous
        self.telemetry = telemetry or "codex"
        self.seen = set()
        self.seen_checkpoints = set()
        self.offset = self.long = self.empty = 0
        self.session = resume
        self.path = self.find(resume, self.telemetry) if resume else None
        if self.path:
            self.offset = self.path.stat().st_size
        self.data = dict(requests=0, input=0, cached=0, output=0, reasoning_tokens=0,
                         max_context=0, compressions=0, empty_waits=0, alerts=[], observed=[])

    def alert(self, message):
        if message not in self.data["alerts"]:
            self.data["alerts"].append(message)

    @staticmethod
    def find(sid, telemetry="codex"):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
            return
        if telemetry == "agy":
            path = agy_brain() / sid / ".system_generated/logs/transcript.jsonl"
            return path if path.is_file() else None
        return next(logs().glob(f"*/*/*/rollout-*-{sid}.jsonl"), None)

    def update(self, sid):
        self.path = path = self.path or self.find(sid, self.telemetry)
        if not path:
            return
        with path.open("rb") as stream:
            stream.seek(self.offset)
            while line := stream.readline():
                if not line.endswith(b"\n"):
                    break
                self.offset = stream.tell()
                try:
                    item = json.loads(line)
                    raw_ts = item["created_at"] if self.telemetry == "agy" else item["timestamp"]
                    stamp = datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).timestamp()
                    if self.session or stamp >= self.since-10:
                        if self.telemetry == "agy":
                            self.event_agy(item)
                        else:
                            self.event(item)
                except (KeyError, ValueError, TypeError, AttributeError):
                    self.alert("部分记录无法识别")

    def record_usage(self, total_in, cached_in, output_tokens, reasoning_tokens=0):
        d = self.data
        d["requests"] += 1
        d["input"] += total_in
        d["cached"] += cached_in
        d["output"] += output_tokens
        d["reasoning_tokens"] += reasoning_tokens
        d["max_context"] = max(d["max_context"], total_in)
        self.long = self.long+1 if total_in > self.t["context"] else 0
        if self.long >= self.t["consecutive"]:
            self.alert("持续长上下文")
        n = d["requests"] + self.previous
        if n >= self.t["requests"] or n > self.executor.get("requests", n):
            self.alert("审查工作量与交接机会")
        if n >= self.executor.get("request_limit", n+1):
            self.alert("已达到批准的请求上限")

    def event_agy(self, item):
        kind, d = item.get("type"), self.data
        step = item.get("step_index")
        if kind == "CHECKPOINT":
            key = step if step is not None else ("chk", d["compressions"])
            if key not in self.seen_checkpoints:
                self.seen_checkpoints.add(key)
                d["compressions"] += 1
                if d["compressions"] >= self.t["compressions"]:
                    self.alert("反复压缩上下文")
        elif kind == "PLANNER_RESPONSE":
            key = step if step is not None else ("req", d["requests"])
            if key in self.seen:
                return
            self.seen.add(key)
            pair = split_agy_model(item.get("model"))
            if pair and pair not in d["observed"]:
                d["observed"].append(pair)
            fresh = int(item.get("input_tokens") or 0)
            cached = int(item.get("cache_read_tokens") or 0)
            out = int(item.get("output_tokens") or 0)
            self.record_usage(fresh + cached, cached, out)

    def event(self, item):
        kind, p = item["type"], item.get("payload") or {}
        d = self.data
        if kind == "turn_context":
            model = [p.get("model"), p.get("effort")]
            if model not in d["observed"]:
                d["observed"].append(model)
        elif kind == "compacted":
            d["compressions"] += 1
            if d["compressions"] >= self.t["compressions"]:
                self.alert("反复压缩上下文")
        elif kind == "response_item" and p.get("type") == "custom_tool_call_output":
            output = p.get("output")
            details = None
            if isinstance(output, list) and len(output) == 2:
                try:
                    details = json.loads(output[1].get("text", ""))
                except (ValueError, TypeError):
                    pass
            if isinstance(details, dict) and details.get("session_id") and details.get("output") == "":
                d["empty_waits"] += 1
                self.empty += 1
                if self.empty >= self.t["empty_waits"]:
                    self.alert("连续等待未返回新内容")
            else:
                self.empty = 0
        elif kind == "token_usage_record" and p["response_id"] not in self.seen:
            u = p["usage"]
            self.seen.add(p["response_id"])
            self.record_usage(u["input_tokens"], u.get("cached_input_tokens", 0),
                              u["output_tokens"], u.get("reasoning_output_tokens", 0))


def summary(reports):
    """仅累计已知计数，避免重复计算复用的分析稿和并行经过时间。"""
    rows = [item["totals"] for item in reports]
    known = [r for r in rows if r["coverage"] != "未采集"]
    result = dict(tickets=len(rows), incomplete=[item["id"] for item in reports
                  if item["totals"]["coverage"] != "已采集"])
    for k in ("requests", "input", "cached", "fresh", "output", "compressions", "empty_waits"):
        result[k] = sum(row[k] for row in known) if known else None
    for k in ("compute_seconds", "wait_seconds", "retries", "handoffs"):
        values = [r[k] for r in rows if r[k] is not None]
        result[k] = sum(values) if values else None
    result["by_model"] = {}
    for item in reports:
        for record_item in item["records"]:
            if record_item.get("requests"):
                name = record_item["model"] + "@" + record_item["reasoning"]
                group = result["by_model"].setdefault(name, {})
                stage = record_item["stage"]
                group[stage] = group.get(stage, 0) + record_item["requests"]
    return result


def report(board, key):
    items = history(board, key)
    totals = {k: sum(item.get(k, 0) for item in items) for k in
              ("requests", "input", "cached", "output", "compressions", "empty_waits",
               "elapsed_seconds", "compute_seconds", "wait_seconds")}
    totals["fresh"] = totals["input"]-totals["cached"]
    totals["max_context"] = max((i.get("max_context", 0) for i in items), default=0)
    totals["handoffs"] = sum(i.get("transition") in ("accept", "handoff", "supplement") for i in items)
    totals["retries"] = sum(i.get("transition") == "retry" for i in items)
    for name in ("compute_seconds", "wait_seconds"):
        if not any(name in i for i in items):
            totals[name] = None
    totals["missing"] = sum(bool(i.get("unmeasured")) for i in items)
    totals["coverage"] = ("未采集" if not any(i.get("requests") for i in items) else
                          "部分" if totals["missing"] else "已采集")
    return dict(id=key, state=board.get(key).state, totals=totals,
                alerts=sorted({v for i in items for v in i.get("alerts", [])}),
                records=items)
