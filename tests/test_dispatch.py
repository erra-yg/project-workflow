"""验证独立会话、票内阶段、预算和中断恢复。"""

import os
from pathlib import Path
import subprocess
import sys
import unittest
import yaml

import test_workflow as base


class Stages(unittest.TestCase):
    setUp = base.Sandbox.setUp
    cli = base.Sandbox.cli
    publish = base.Sandbox.publish

    def profile(self):
        config = Path(os.environ["XDG_CONFIG_HOME"]) / "project-workflow/models.yaml"
        config.parent.mkdir(parents=True)
        client = Path(__file__).with_name("local_client.py")
        profile = yaml.safe_load((base.SRC / "core/models.example.yaml").read_text())
        profile["clients"]["local"]["command"] = [sys.executable, str(client), "--pw", self.prefix[2]]
        config.write_text(yaml.safe_dump(profile))

    def plan(self, **fields):
        executor = dict(mode="prewalk", model="worker", reasoning="medium",
                        analysis=dict(model="planner", reasoning="high"),
                        design="A-I01.md", review=True, supplement=True)
        return {**executor, **fields}

    def step(self, action, *args, fail=False):
        return self.cli("advance", "A-I01", action, "--owner", "one",
                        "--evidence", "verified", *args, fail=fail)

    def send(self, *args, code=0):
        proc = subprocess.run([*self.prefix, "dispatch", "A-I01", *args],
                              capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, code, proc.stderr)

    def claim(self, key="A-I01", *args):
        self.cli("claim", key, "--owner", "one", "--authority", "confirmed", *args)

    def test_design_supplement_review_and_meter(self):
        self.profile()
        self.publish(executor=self.plan())
        self.claim()
        self.step("accept", fail=True)
        self.send()
        self.send(code=1)
        self.step("accept")
        plan = self.root / "A-I01.md"
        content = plan.read_bytes()
        plan.write_text("changed")
        self.send(code=1)
        plan.write_bytes(content)
        self.send()
        self.step("supplement")
        self.send()
        sessions = self.step("accept")["sessions"]
        self.assertNotEqual(sessions["analysis"], sessions["implementation"])
        self.send()
        self.step("supplement", fail=True)
        self.assertEqual(self.step("finish")["stage"], "review")
        finish = ("resolve", "A-I01", "--owner", "one", "--authority", "ok", "--evidence", "ok")
        self.cli(*finish, fail=True)
        self.send()
        self.assertEqual(self.step("finish")["sessions"], sessions)
        self.step("measure", "--compute-seconds", "100")
        self.cli(*finish)
        data = self.cli("usage", "--id", "A-I01", "--detail")[0]
        self.assertEqual(data["totals"]["requests"], 15)
        self.assertEqual(data["totals"]["compute_seconds"], 100)
        self.assertEqual(data["totals"]["fresh"], 150000)
        self.assertEqual(data["totals"]["compressions"], 10)
        self.assertEqual(data["totals"]["empty_waits"], 15)
        self.assertEqual(len(data["alerts"]), 3)

    def test_auth_and_budget(self):
        self.profile()
        self.cli("loop", "start", "--mode", "high")
        budget = ("loop", "approve", "--authority", "given", "--parallel", "1",
                  "--max-tickets", "1", "--limits", "test")
        self.cli(*budget, fail=True)
        self.cli(*budget, "--max-executor", "worker@medium", "--max-analysis", "planner@medium")
        draft = self.discussion / "draft.md"
        draft.write_bytes(base.sample(executor=self.plan()))
        command = ("launch", "r", "--series", "A", "--draft", str(draft.relative_to(self.root)),
                   "--approval", "approved")
        self.cli(*command, fail=True)
        self.assertEqual(self.cli("check")["count"], 0)
        self.cli(*budget, "--max-executor", "worker@medium", "--max-analysis", "planner@high")
        self.cli(*command)
        self.claim("A-I01", "--run", "r")
        self.send("--instruction", "测试额度", code=75)
        self.assertEqual(self.cli("loop", "status")["phase"], "paused")
        self.cli("continue", "r", "--reason", "ok")
        self.step("retry")
        self.send()

    def test_decision_resume(self):
        self.profile()
        self.cli("loop", "start", "--mode", "low")
        args = ("guard", "--role", "decision", "--phase", "reviewing", "--instruction", "test")
        proc = subprocess.run([*self.prefix, *args, "--model", "planner", "--reasoning", "high"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        sid = self.cli("loop", "status")["sessions"]["decision"]["id"]
        self.assertIn("续接须使用", self.cli(*args, "--model", "worker", "--reasoning", "medium",
                                         "--session-id", sid, fail=True))

    def test_separate_designs(self):
        self.publish(executor=self.plan())
        path = self.discussion / "duplicate.md"
        path.write_bytes(base.sample(executor=self.plan()))
        error = self.cli("publish", "--draft", str(path.relative_to(self.root)),
                         "--series", "A", "--approval", "approved", fail=True)
        self.assertIn("独立的设计稿", error)

    def test_parallel_and_recovery(self):
        self.profile()
        for _ in range(2):
            self.publish(executor=dict(mode="single", model="worker", reasoning="medium"))
        self.cli("begin", "r", "--series", "A", "--parallel", "2", "--limits", "two",
                 "--authority", "approved")
        for key in ("A-I01", "A-I02"):
            self.claim(key, "--run", "r")
        self.send("A-I02", "--instruction", "测试并发")
        self.assertEqual(len(self.cli("usage", "--run", "r")), 2)
        totals = self.cli("usage", "--run", "r", "--summary")
        self.assertEqual(totals["requests"], 6)
        self.assertEqual(totals["by_model"]["worker@medium"]["implementation"], 6)
        self.step("handoff", "--handoff", "../invalid", fail=True)
        self.step("handoff", "--handoff", "A-I01.txt")
        self.send("--instruction", "测试中断", code=2)
        self.step("retry")
        self.send()
        records = self.cli("usage", "--id", "A-I01", "--detail")[0]["records"]
        self.assertNotEqual(records[0]["session"], records[2]["session"])
        self.assertEqual(records[2]["session"], records[4]["session"])

    def test_permissions_and_size(self):
        self.profile()
        self.assertEqual(self.cli("models", "--requests", "50")["workload"], "小型")
        draft = self.discussion / "draft.md"
        draft.write_bytes(base.sample(executor=self.plan(requests=401)))
        self.cli("publish", "--draft", str(draft.relative_to(self.root)), "--series", "A",
                 "--approval", "yes", fail=True)
        self.publish(executor=self.plan(analysis=dict(model="advisor", reasoning="high")))
        self.claim()
        self.send("--permit", "test", code=1)

    def test_limit_and_pending(self):
        self.profile()
        self.publish(executor=self.plan(request_limit=3))
        self.claim()
        self.send(code=76)
        self.step("retry")
        self.send(code=1)

    def test_manual(self):
        self.publish(executor=self.plan(review=False))
        self.claim()
        self.step("manual")
        self.step("accept", fail=True)
        (self.root / "A-I01.md").write_text("设计")
        self.step("accept")
        self.step("manual")
        self.assertEqual(self.step("finish")["status"], "delivered")
        self.assertEqual(self.cli("usage", "--id", "A-I01")[0]["totals"]["missing"], 2)
        self.assertIsNone(self.cli("usage", "--id", "A-I01", "--summary")["requests"])

    def test_agy_telemetry_and_validation(self):
        config = Path(os.environ["XDG_CONFIG_HOME"]) / "project-workflow/models.yaml"
        config.parent.mkdir(parents=True)
        client = Path(__file__).with_name("local_client.py")
        profile = yaml.safe_load((base.SRC / "core/models.example.yaml").read_text())
        profile["clients"]["agy"] = dict(
            command=[sys.executable, str(client), "--pw", self.prefix[2], "--telemetry", "agy"],
            telemetry="agy",
        )
        profile["models"]["gemini-4-neon"] = dict(client="agy", auto=["xhigh"])
        config.write_text(yaml.safe_dump(profile))
        self.publish(executor=dict(mode="single", model="gemini-4-neon", reasoning="xhigh"))
        self.claim()
        self.send()
        data = self.cli("usage", "--id", "A-I01", "--detail")[0]
        self.assertEqual(data["totals"]["coverage"], "已采集")
        self.assertEqual(data["totals"]["requests"], 3)
        self.assertEqual(data["totals"]["input"], 630000)
        self.assertEqual(data["totals"]["cached"], 600000)
        self.assertEqual(data["totals"]["fresh"], 30000)
        self.assertEqual(data["totals"]["max_context"], 210000)
        self.assertEqual(data["totals"]["compressions"], 2)
        self.assertIn("持续长上下文", data["alerts"])
        self.assertIn("反复压缩上下文", data["alerts"])
        self.assertEqual(data["records"][0]["observed"], [["gemini-4-neon", "xhigh"]])
        # 非法 telemetry 拒绝派发
        profile["clients"]["agy"]["telemetry"] = "invalid"
        config.write_text(yaml.safe_dump(profile))
        self.step("retry")
        self.send(code=1)
