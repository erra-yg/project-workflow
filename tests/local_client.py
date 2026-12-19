"""隔离客户端，模拟工具的派发参数和计数事件。"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

parser = argparse.ArgumentParser()
parser.add_argument("-m")
parser.add_argument("-e")
parser.add_argument("-p")
parser.add_argument("--resume")
parser.add_argument("--pw")
parser.add_argument("--telemetry", default="codex")
args = parser.parse_args()
sid = args.resume or str(uuid.uuid4())
print("SESSION=" + sid, file=sys.stderr, flush=True)
if "PW_TICKET" not in os.environ:
    sys.exit(0)
key = os.environ["PW_TICKET"]
if args.telemetry == "agy":
    app = Path(os.environ["ANTIGRAVITY_APP_DATA_DIR"])
    log_path = app / "brain" / sid / ".system_generated/logs/transcript.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as log:
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        for step in (1, 2, 3):
            for _ in range(2):  # 重复 step_index 验证去重
                print(json.dumps(dict(
                    step_index=step, source="MODEL", type="PLANNER_RESPONSE",
                    status="DONE", created_at=now, model=f"{args.m}-{args.e}",
                    input_tokens=10000, cache_read_tokens=200000, output_tokens=300,
                )), file=log)
        for chk in (4, 5):
            print(json.dumps(dict(
                step_index=chk, source="SYSTEM", type="CHECKPOINT",
                status="DONE", created_at=now, input_tokens=5000,
                cache_read_tokens=210000, output_tokens=400,
            )), file=log)
else:
    directory = Path(os.environ["CODEX_HOME"]) / "sessions/2000/01/01"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / f"rollout-test-{sid}.jsonl").open("a", encoding="utf-8") as log:
        def emit(kind, **fields):
            print(json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(),
                                  type=kind, payload=fields)), file=log)
        emit("turn_context", model=args.m, effort=args.e)
        emit("compacted")
        emit("compacted")
        for _ in range(3):
            usage = dict(input_tokens=210000, cached_input_tokens=200000, output_tokens=300)
            rid = str(uuid.uuid4())
            for duplicate in range(2):
                emit("token_usage_record", response_id=rid, usage=usage)
            emit("response_item", type="custom_tool_call_output", output=[
                {}, {"text": json.dumps(dict(session_id=1, output=""))}])
if "测试额度" in args.p:
    sys.exit(75)
if "测试中断" in args.p:
    sys.exit(2)
if "测试并发" in args.p:
    env = dict(os.environ)
    env.pop("PW_ROLE")
    bad = subprocess.run([sys.executable, args.pw, "loop", "stop", "--reason", "test"], env=env)
    if bad.returncode == 0:
        sys.exit(3)
if args.m == "planner":
    Path(key + ".md").write_text("方法、证据、步骤和验证依据", encoding="utf-8")
else:
    Path(key + ".txt").write_text(args.p, encoding="utf-8")
