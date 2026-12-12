"""固定当前工作，增加无关历史量。输出为检索用时与返回字符数。"""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from test_workflow import SRC, sample


def measure(count: int) -> tuple[float, str]:
    """返回一次进程启动加候选查询的秒数和标准输出。"""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cmd = [sys.executable, "-B", str(SRC / "pw.py"), "--root", str(root)]
        subprocess.run([*cmd, "init", "--goal", "test", "--success", "ok",
                        "--boundary", "local"], check=True, stdout=subprocess.DEVNULL)
        folder = root / "workflow/tickets"
        folder.mkdir()
        for i in range(1, count + 1):
            (folder / f"{i}.md").write_bytes(sample(id=f"H-I{i}", execution="resolved"))
        (folder / "current.md").write_bytes(sample(id="A-I01", execution="unassigned"))
        start = time.perf_counter()
        text = subprocess.check_output([*cmd, "list", "--ready"], text=True)
        return time.perf_counter() - start, text


if __name__ == "__main__":
    baseline = None
    for n in (0, 1000):
        elapsed, answer = measure(n)
        if json.loads(answer)["matches"] != 1 or (baseline is not None and baseline != answer):
            raise RuntimeError("历史数量改变了候选输出")
        baseline = answer
        print(f"历史票 {n}，候选查询 {elapsed:.3f} 秒，返回 {len(answer)} 字符")
