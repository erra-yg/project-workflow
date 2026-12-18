"""读取有明确会话编号的计数记录，不复制提示词、工具输出或账户信息。"""

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

from board import inside, require
from document import save


def logs():
    return Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "sessions"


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
    def __init__(self, since, thresholds, executor, previous, resume=None):
        self.since = since
        self.t = thresholds
        self.executor = executor
        self.previous = previous
        self.seen = set()
        self.offset = self.long = self.empty = 0
        self.session = resume
        self.path = self.find(resume) if resume else None
        if self.path:
            self.offset = self.path.stat().st_size
        self.data = dict(requests=0, input=0, cached=0, output=0, reasoning_tokens=0,
                         max_context=0, compressions=0, empty_waits=0, alerts=[], observed=[])

    def alert(self, message):
        if message not in self.data["alerts"]:
            self.data["alerts"].append(message)

    @staticmethod
    def find(sid):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
            return
        return next(logs().glob(f"*/*/*/rollout-*-{sid}.jsonl"), None)

    def update(self, sid):
        self.path = path = self.path or self.find(sid)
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
                    stamp = datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00")).timestamp()
                    if self.session or stamp >= self.since-10:
                        self.event(item)
                except (KeyError, ValueError, TypeError, AttributeError):
                    self.alert("部分记录无法识别")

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
            d["requests"] += 1
            d["input"] += u["input_tokens"]
            d["cached"] += u.get("cached_input_tokens", 0)
            d["output"] += u["output_tokens"]
            d["reasoning_tokens"] += u.get("reasoning_output_tokens", 0)
            d["max_context"] = max(d["max_context"], u["input_tokens"])
            self.long = self.long+1 if u["input_tokens"] > self.t["context"] else 0
            if self.long >= self.t["consecutive"]:
                self.alert("持续长上下文")
            n = d["requests"] + self.previous
            if n >= self.t["requests"] or n > self.executor.get("requests", n):
                self.alert("审查工作量与交接机会")
            if n >= self.executor.get("request_limit", n+1):
                self.alert("已达到批准的请求上限")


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
