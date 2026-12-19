"""管理者持有项目治理锁。票内的阶段变化只在短暂文件锁中提交。"""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

from filelock import FileLock

from board import Board, inside, nonempty, require, strings
from document import encode, parse, save
import routing
import usage


def update(ticket, fields):
    old = ticket.path.read_bytes()
    previous, body = parse(old, ticket.path)
    require(previous == ticket.fields, "票头已发生变化，请重新核实")
    save(ticket.path, encode(fields, body), old)


def current(ticket):
    require(ticket.state == "claimed" and "flow" in ticket.fields, "须先认领本票或按原负责人恢复")
    return dict(ticket.fields["flow"])


def role(stage):
    return "analysis" if stage in ("analysis", "supplement", "review") else "implementation"


def design_hash(board, executor):
    path = inside(board.root, executor["design"])
    require(path.is_file() and path.read_bytes().strip(), "缺少非空的实施设计稿")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def advance(board, opts):
    ticket = board.get(opts.id)
    flow = current(ticket)
    fields, action = ticket.fields, opts.action
    executor = fields["executor"]
    require(fields["owner"] == opts.owner and nonempty(opts.evidence), "须提供原负责人与核查证据")
    state, stage = flow["status"], flow["stage"]
    entry = dict(time=time.time(), transition=action, stage=stage, evidence=opts.evidence)
    for name in ("wait_seconds", "compute_seconds"):
        value = getattr(opts, name)
        if value is not None:
            require(value >= 0, "计时须为非负数")
            entry[name] = value
    if action == "measure":
        require("compute_seconds" in entry or "wait_seconds" in entry, "请提供实测时间")
        entry.pop("transition")
    elif action == "manual":
        require(state == "ready", "当前阶段不可重复登记")
        flow.update(status="returned", managed=True)
        if opts.session_id:
            flow["sessions"] = {**flow["sessions"], role(stage): opts.session_id}
        entry.update(unmeasured=True, session=opts.session_id)
    elif action == "accept":
        require(stage in ("analysis", "supplement") and state == "returned", "分析尚未交付")
        flow.update(stage="implementation", status="ready", digest=design_hash(board, executor))
    elif action == "supplement":
        require(stage == "implementation" and state in ("returned", "interrupted")
                and executor.get("supplement") and not flow.get("supplemented"),
                "未授权补充分析或已用完一次机会，请交操作者裁决")
        flow.update(stage="supplement", status="ready", supplemented=True)
    elif action == "finish":
        require(stage in ("implementation", "review") and state == "returned", "须先核查本阶段交付")
        if stage == "implementation" and executor.get("review"):
            flow.update(stage="review", status="ready")
        else:
            flow["status"] = "delivered"
    elif action in ("retry", "handoff"):
        require(state in ("running", "interrupted", "returned"), "无须接续")
        sessions = dict(flow["sessions"])
        if action == "handoff":
            path = inside(board.root, opts.handoff)
            require(path.is_file() and path.read_bytes().strip(), "交接文件为空")
            flow["handoff"] = opts.handoff
            sessions.pop(role(stage), None)
        else:
            if opts.session_id:
                require(sessions.get(role(stage), opts.session_id) == opts.session_id, "原会话编号不符")
                sessions[role(stage)] = opts.session_id
            require(sessions.get(role(stage)), "请核实原会话编号或使用文件交接")
        flow.update(sessions=sessions, status="ready")
    flow["note"] = opts.evidence
    update(ticket, dict(fields, flow=flow))
    usage.record(board, opts.id, entry)
    return flow


def prepare(board, key, policy, opts):
    from workflow import active_loop, read_run
    ticket = board.get(key)
    flow = current(ticket)
    fields = ticket.fields
    executor = fields["executor"]
    require(flow["status"] == "ready", f"{key} 须先核查上一阶段结果或中断现场")
    require(not board.blockers(ticket), "依赖未满足")
    run = fields.get("run")
    if run:
        info = read_run(board, run)[0]
        require(info["status"] == "active" and key in info["scope"], "运行已暂停或超出范围")
    loop = active_loop(board)
    if loop:
        require(run and loop[0].get("active_run") == run and loop[0]["phase"] == "executing",
                "不在当前获批运行中")
        routing.check_budget(executor, loop[0]["budget"])
    stage = flow["stage"]
    part = role(stage)
    spec = executor["analysis"] if part == "analysis" else executor
    sid = flow["sessions"].get(part)
    if stage in ("supplement", "review") and not flow.get("handoff"):
        require(sid, "缺少分析会话编号，请人工接续")
    if stage == "implementation" and executor["mode"] == "prewalk":
        require(flow.get("digest") == design_hash(board, executor), "设计稿已改变，请重新核查")
    prompt = (f"按 ticket-run 仅处理 {key}，已认领，负责人 {fields['owner']}。读取项目入口、"
              f"项目规则和 {ticket.path.relative_to(board.root)}。当前阶段 {stage}，"
              "不派生会话，不改变授权和票头，不执行治理、认领或结票命令。"
              "遇到保留判断、权限或验收变化时停止并报告。\n")
    if stage in ("analysis", "supplement"):
        prompt += (f"仅调查推导与轻量核验，写入 {executor['design']}。说明方法选择、"
                   "证据位置、已排除路径与已知坑、实施顺序、验证和异常停止条件。完成即停止，禁止正式实施。")
    elif stage == "review":
        prompt += "仅复核设计符合性和关键证据，给出可否交付及理由，禁止继续实施。"
    else:
        if executor["mode"] == "prewalk":
            prompt += f"先读已批准的 {executor['design']}，仅按此设计实施。"
        prompt += "完成实施、验证并填写 Outcome，由管理会话核查后结票。"
    if flow.get("handoff"):
        prompt += f"先读当前交接记录 {flow['handoff']} 并核实在途作业。"
    prompt += "\n" + flow.get("note", "") + "\n" + opts.instruction
    args, telemetry = routing.command(policy, spec, prompt, sid, opts.permit)
    previous = usage.report(board, key)["totals"]
    if "request_limit" in executor:
        require(telemetry and not previous["missing"] and previous["requests"] < executor["request_limit"],
                "缺少可核实的计数或额度已到上限")
    return dict(key=key, run=run, flow=flow, executor=executor, spec=spec, args=args,
                sid=sid, telemetry=telemetry, previous=previous["requests"], permit=opts.permit)


def invoke(root, config, lock, policy, job):
    from workflow import SESSION_PATTERN, manage_run, now_iso
    from argparse import Namespace
    key, flow = job["key"], job["flow"]
    stage = flow["stage"]
    sid = job["sid"]
    flag = usage.path_for(Board(root, config), key).with_suffix(".limit")
    require(not flag.exists(), "须核查上一阶段额度告警")
    with FileLock(str(lock), timeout=10):
        board = Board(root, config)
        ticket = board.get(key)
        require(current(ticket) == flow and ticket.fields["executor"] == job["executor"],
                "票据已变更，请重新确认")
        flow.update(status="running", managed=True, started=now_iso())
        update(ticket, dict(ticket.fields, flow=flow))
    start = time.time()
    meter = usage.Meter(start, policy["thresholds"], job["executor"], job["previous"], sid, job["telemetry"])
    entry = dict(stage=stage, model=job["spec"]["model"], reasoning=job["spec"]["reasoning"],
                 start=start, permit=job["permit"], resumed=bool(sid))
    stop = threading.Event()
    def monitor():
        reported = set()
        while True:
            if sid and job["telemetry"]:
                meter.update(sid)
                for msg in set(meter.data["alerts"]) - reported:
                    print(f"{key} {msg}", file=sys.stderr, flush=True)
                    reported.add(msg)
                if "已达到批准的请求上限" in reported and not flag.exists():
                    save(flag, b"limit")
            if stop.is_set():
                return
            stop.wait(2)
    env = dict(os.environ, PW_ROLE="worker", PW_TICKET=key, PW_LIMIT_FILE=str(flag),
               CODEX_TASK_PROJECT=str(root), CODEX_TASK_CAPACITY_RETRIES="0")
    rc = 1
    try:
        with subprocess.Popen(job["args"], cwd=root, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, errors="replace") as proc:
            thread = threading.Thread(target=monitor, daemon=True)
            thread.start()
            def relay():
                for line in proc.stdout:
                    print(f"[{key}] {line}", end="", flush=True)
            output = threading.Thread(target=relay)
            output.start()
            for line in proc.stderr:
                print(f"[{key}] {line}", end="", file=sys.stderr, flush=True)
                match = SESSION_PATTERN.search(line)
                if match and match[1] != "unknown" and not sid:
                    sid = match[1]
                    with FileLock(str(lock), timeout=10):
                        ticket = Board(root, config).get(key)
                        flow["sessions"] = {**flow["sessions"], role(stage): sid}
                        update(ticket, dict(ticket.fields, flow=flow))
                elif match and match[1] not in ("unknown", sid):
                    entry["session_mismatch"] = True
            output.join()
            rc = proc.wait()
            stop.set()
            thread.join()
    except OSError as error:
        entry["error"] = str(error)
    if sid and job["telemetry"]:
        meter.update(sid)
    if flag.exists():
        flag.unlink()
        if rc != 75:
            rc = 76
    if entry.get("session_mismatch") or (not sid and rc == 0):
        rc = 1
    if meter.data["observed"] and any(x != [entry["model"], entry["reasoning"]]
                                      for x in meter.data["observed"]):
        meter.alert("会话模型或思考强度与授权不符，请检查")
        rc = rc or 1
    entry.update(meter.data, session=sid, exit=rc, elapsed_seconds=round(time.time()-start, 2),
                 unmeasured=not bool(meter.data["requests"]))
    with FileLock(str(lock), timeout=10):
        board = Board(root, config)
        ticket = board.get(key)
        flow.update(status="returned" if rc == 0 else "interrupted", exit=rc)
        flow.pop("handoff", None)
        usage.record(board, key, entry)
        update(ticket, dict(ticket.fields, flow=flow))
        if rc in (75, 76) and job["run"]:
            from workflow import read_run
            if read_run(board, job["run"])[0]["status"] == "active":
                manage_run(board, Namespace(command="hold", name=job["run"],
                                            reason=f"{key} 额度或批准上限触发，退出码 {rc}"))
    return rc


def batch(root, config, lock, opts):
    policy = routing.profile()
    keys = strings(opts.ids, "票号")
    with FileLock(str(lock), timeout=10):
        board = Board(root, config)
        jobs = [prepare(board, key, policy, opts) for key in keys]
        if len(jobs) > 1:
            from workflow import read_run
            run = jobs[0]["run"]
            require(run and all(j["run"] == run for j in jobs)
                    and len(jobs) <= read_run(board, run)[0]["parallel"], "并行派发须属于同一获批运行")
            sessions = [j["sid"] for j in jobs if j["sid"]]
            require(len(sessions) == len(set(sessions)), "禁止同时续接同一会话")
    with ThreadPoolExecutor(max_workers=len(keys)) as pool:
        results = list(pool.map(lambda j: invoke(root, config, lock, policy, j), jobs))
    return 75 if 75 in results else next((v for v in results if v), 0)
