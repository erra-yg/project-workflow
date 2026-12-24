"""在隔离目录中验证对外命令。"""

import json
import os
from unittest.mock import patch
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

SRC = Path(__file__).resolve().parents[1]


def sample(deps=None, **fields) -> bytes:
    data = dict(title="检查文档", executor=dict(model="default", reasoning="default", mode="single"),
                depends_on=deps or [])
    data.update(fields)
    return ("---\n" + yaml.safe_dump(data, allow_unicode=True) +
            "---\n\r\n# 内容\r\n\r\n---\r\n正文\r\n").encode()


class Sandbox(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "user"
        config = patch.dict(os.environ, XDG_CONFIG_HOME=str(self.home / ".config"),
                            CODEX_HOME=str(self.home / ".codex"),
                            ANTIGRAVITY_APP_DATA_DIR=str(self.home / ".agy"),
                            ANTIGRAVITY_CONVERSATION_ID="")
        config.start()
        self.addCleanup(config.stop)
        self.root = Path(temp.name) / "文件 空格"
        self.root.mkdir()
        self.prefix = [sys.executable, "-B", str(SRC / "pw.py"), "--root", str(self.root)]
        self.setup_args = ("init", "--goal", "目标", "--success", "完成", "--boundary", "限本地")
        self.cli(*self.setup_args)
        self.discussion = self.root / "workflow/discussions/topic"
        self.discussion.mkdir(parents=True)
        self.draft = self.discussion / "draft.md"

    def cli(self, *args, fail=False):
        output = subprocess.run([*self.prefix, *args], capture_output=True, text=True)
        self.assertEqual(output.returncode != 0, fail, (args, output.stderr, output.stdout))
        if fail:
            return output.stderr
        return json.loads(output.stdout)

    def publish(self, deps=None, **fields):
        self.draft = self.discussion / f"draft-{len(list(self.discussion.glob('draft-*.md')))}.md"
        self.draft.write_bytes(sample(deps, **fields))
        return self.cli("publish", "--draft", str(self.draft.relative_to(self.root)),
                        "--series", "A", "--approval", "测试")

    def install(self, *args, source=SRC, fail=False):
        call = [sys.executable, "-B", str(source / "install.py"), "--home",
                str(self.home), "--offline", "--platform", "both", *args]
        output = subprocess.run(call, text=True, capture_output=True)
        self.assertEqual(output.returncode != 0, fail, output.stderr)

    def test_stable_scope_and_condition(self):
        ticket = self.publish(conditions=["需要通知"])
        self.publish(["A-I01"])
        self.cli("begin", "r1", "--series", "A", "--authority", "test", "--limits", "one")
        self.publish()
        who = ("--owner", "a", "--authority", "test", "--run", "r1")
        self.cli("claim", "A-I03", *who, fail=True)
        self.cli("claim", "A-I02", *who, fail=True)
        self.cli("claim", "A-I01", *who, fail=True)
        self.cli("claim", "A-I01", *who, "--evidence", "entry")
        self.cli("pause", "A-I01", *who, "--reason", "pending")
        self.cli("hold", "r1", "--reason", "maintenance")
        self.cli("resume", "A-I01", *who, "--evidence", "ok", fail=True)
        self.cli("end", "r1", "--reason", "test", fail=True)
        self.cli("continue", "r1", "--reason", "approved")
        self.cli("resume", "A-I01", *who, "--evidence", "ready")
        self.cli("resolve", "A-I01", *who, "--evidence", "verified")
        self.assertEqual(self.cli("list", "--run", "r1", "--ready")["matches"], 1)
        self.assertTrue((self.root / ticket["path"]).read_bytes().endswith(
            "\r\n# 内容\r\n\r\n---\r\n正文\r\n".encode()))
        self.cli("end", "r1", "--reason", "limit")
        self.cli("claim", "A-I02", *who, fail=True)
        self.cli("check")

    def test_concurrent_claim_and_wrong_owner(self):
        self.publish()
        commands = [[*self.prefix, "claim", "A-I01", "--owner", who, "--authority", "given"]
                    for who in ("one", "two")]
        children = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for cmd in commands]
        for proc in children:
            proc.communicate(timeout=30)
        self.assertEqual(sorted(child.returncode for child in children), [0, 1])
        self.assertIn("负责人", self.cli("pause", "A-I01", "--owner", "other",
                                     "--authority", "x", "--reason", "test", fail=True))

    def test_graph_and_legacy_path(self):
        a = self.root / self.publish()["path"]
        b = self.root / self.publish()["path"]
        a.write_bytes(sample(["A-I02"], id="A-I01", execution="unassigned"))
        self.assertEqual(self.cli("list", "--ready")["items"][0]["id"], "A-I02")
        b.write_bytes(sample(["A-I01"], id="A-I02", execution="unassigned"))
        self.assertIn("循环", self.cli("check", fail=True))
        b.write_bytes(sample(id="A-I01", execution="unassigned"))
        self.assertIn("重复", self.cli("check", fail=True))
        b.write_bytes(sample(["A-I32"], id="A-I02", execution="unassigned"))
        self.assertIn("未知", self.cli("check", fail=True))

    def test_cancel_does_not_release_dependents(self):
        self.publish()
        self.publish(["A-I01"])
        self.cli("cancel", "A-I01", "--authority", "approved", "--reason", "change")
        self.assertEqual(self.cli("list", "--ready")["matches"], 0)
        self.assertEqual(self.publish()["id"], "A-I03")

    def test_review_and_updates(self):
        product = self.root / "result.md"
        product.write_text("complete")
        ticket = self.publish(products=["result.md"])
        index = self.discussion / "README.md"
        index.write_text("---\nreviewed: {}\n---\nNotes")
        who = ("--owner", "one", "--authority", "given")
        self.cli("claim", "A-I01", *who)
        self.cli("resolve", "A-I01", *who, "--evidence", "result")
        self.assertEqual(self.cli("list", "--unreviewed")["matches"], 1)
        self.cli("reviewed", str(index.relative_to(self.root)), "A-I01")
        self.assertEqual(self.cli("list", "--unreviewed")["matches"], 0)
        product.write_text("updated")
        self.assertEqual(self.cli("list", "--unreviewed")["matches"], 1)
        with (self.root / ticket["path"]).open("a") as out:
            out.write("\n[missing](unknown.md)")
        self.assertIn("失效", self.cli("check", "--links", fail=True))

    def test_malformed(self):
        path = self.root / self.publish()["path"]
        path.write_text("---\nid: 1\nid: 2\n---\nbody")
        self.assertIn("重复", self.cli("check", fail=True))
        path.write_text("---\nid: 1")
        self.assertIn("文档头", self.cli("check", fail=True))
        self.cli("publish", "--draft", "../input.md", "--series", "A", "--approval", "x", fail=True)

    def test_repeat_publish_scope_and_entry_links(self):
        self.publish()
        self.assertIn("已发布", self.cli("publish", "--draft", str(self.draft.relative_to(self.root)),
                                    "--series", "A", "--approval", "test", fail=True))
        self.cli("begin", "r1", "--id", "A-I01", "--id", "A-I01",
                 "--authority", "test", "--limits", "one", fail=True)
        self.cli("check")
        with (self.root / "AGENTS.md").open("a") as out:
            out.write("\n[missing](missing.md)")
        self.assertIn("missing.md", self.cli("check", "--links", fail=True))

    def test_install_conflicts_and_restore(self):
        path = self.home / ".agents/skills/grilling"
        path.mkdir(parents=True)
        local = path / "SKILL.md"
        local.write_text("user")
        self.install(fail=True)
        self.install("--reuse-grilling")
        self.assertEqual(local.read_text(), "user")
        self.install("--replace", "grilling")
        self.install()
        self.assertNotEqual(local.read_text(), "user")
        self.install("--uninstall")
        self.assertEqual(local.read_text(), "user")
        self.assertFalse((path.parent / "ticket-run").exists())

    def test_alias_and_version_pinning(self):
        base = self.home / ".local/share/project-workflow"
        self.home.mkdir()
        if sys.platform != "win32":
            (self.home / ".claude").symlink_to(".agents", target_is_directory=True)
        self.install()
        self.prefix[2] = str(base / "pw.py")
        self.assertEqual(self.cli(*self.setup_args)["created"], [])
        next_source = self.home.parent / "upgrade"
        shutil.copytree(SRC, next_source, ignore=shutil.ignore_patterns("__pycache__"))
        (next_source / "VERSION").write_text("9.9.9")
        self.install(source=next_source)
        self.assertEqual(self.cli("check")["count"], 0)
        self.assertEqual((base / "VERSION").read_text(), "9.9.9")
        self.assertTrue((base / "releases" / (SRC / "VERSION").read_text().strip()).exists())
        self.install("--uninstall", "--keep-grilling")
        self.assertTrue((self.home / ".agents/skills/grilling/SKILL.md").exists())
        self.assertTrue((self.root / "PROJECT.md").exists())

    def test_high_automation_loop_launch_and_revision_cap(self):
        index = self.discussion / "README.md"
        index.write_text("---\nreviewed: {}\n---\n讨论入口\n", encoding="utf-8")
        rel_index = str(index.relative_to(self.root))
        self.assertFalse(self.cli("loop", "status")["active"])
        self.cli("loop", "start", "--mode", "high", "--discussion", rel_index,
                 "--decision-model", "dec-m", "--decision-reasoning", "high")
        d1 = self.discussion / "d1.md"
        d2 = self.discussion / "d2.md"
        d3 = self.discussion / "d3.md"
        d1.write_bytes(sample(id="A-I01") + b"\nSee [next](A-I02.md)\n")
        d2.write_bytes(sample(["A-I01"], id="A-I02"))
        d3.write_bytes(sample(id="A-I03"))
        self.cli("publish", "--draft", str(d1.relative_to(self.root)),
                 "--series", "A", "--approval", "premature", fail=True)
        self.cli("launch", "r1", "--series", "A", "--draft", str(d1.relative_to(self.root)),
                 "--approval", "premature", "--limits", "one", fail=True)
        self.cli("loop", "stage", "awaiting_operator")
        self.cli("loop", "approve", "--authority", "op-1", fail=True)
        self.cli("loop", "approve", "--authority", "op-1", "--max-tickets", "2",
                 "--parallel", "1", "--limits", "1 job")
        noop = [sys.executable, "-B", "-c", "import sys; sys.stderr.write('SESSION=dec-s1\\n')"]
        for _ in range(2):
            rc = subprocess.run([*self.prefix, "guard", "--role", "decision", "--phase", "drafting",
                                 "--revision", "--", *noop], capture_output=True, text=True)
            self.assertEqual(rc.returncode, 0, rc.stderr)
        over = subprocess.run([*self.prefix, "guard", "--role", "decision", "--phase", "drafting",
                               "--revision", "--", *noop], capture_output=True, text=True)
        self.assertNotEqual(over.returncode, 0)
        state = self.cli("loop", "status")
        self.assertEqual(state["phase"], "escalated")
        self.assertEqual(state["sessions"]["decision"]["id"], "dec-s1")
        self.cli("loop", "approve", "--authority", "op-1b", "--max-tickets", "2",
                 "--parallel", "1", "--limits", "1 job")
        self.cli("launch", "r1", "--series", "A",
                 "--draft", str(d1.relative_to(self.root)),
                 "--draft", str(d2.relative_to(self.root)),
                 "--draft", str(d3.relative_to(self.root)),
                 "--approval", "op-1b", fail=True)
        self.assertEqual(self.cli("check")["count"], 0)
        launched = self.cli("launch", "r1", "--series", "A",
                            "--draft", str(d1.relative_to(self.root)),
                            "--draft", str(d2.relative_to(self.root)),
                            "--approval", "op-1b")
        self.assertEqual(launched["published"], ["A-I01", "A-I02"])
        self.assertEqual(self.cli("loop", "status")["phase"], "executing")
        self.cli("check", "--links")

    def test_guard_kernel_lock_and_quota_75_hold(self):
        d1 = self.discussion / "q1.md"
        d1.write_bytes(sample())
        self.cli("loop", "start", "--mode", "high")
        self.cli("loop", "approve", "--authority", "op-q", "--max-tickets", "1",
                 "--parallel", "1", "--limits", "1 job")
        self.cli("launch", "rq", "--series", "A",
                 "--draft", str(d1.relative_to(self.root)), "--approval", "op-q")
        worker_script = self.home.parent / "worker.py"
        worker_script.write_text(
            "import os, subprocess, sys\n"
            "os.environ.pop('PW_ROLE', None)\n"
            "pw = sys.argv[1:]\n"
            "bad = subprocess.run([*pw, 'loop', 'stop', '--reason', 'hijack'], capture_output=True)\n"
            "assert bad.returncode != 0, 'kernel lock failed to block governance'\n"
            "ok = subprocess.run([*pw, 'claim', 'A-I01', '--owner', 'w1', '--authority', 'op-q', '--run', 'rq'], capture_output=True)\n"
            "assert ok.returncode == 0, ok.stderr.decode()\n"
            "sys.stderr.write('SESSION=exec-75 LOG=tmp EXIT=75\\n')\n"
            "sys.exit(75)\n",
            encoding="utf-8",
        )
        proc = subprocess.run([*self.prefix, "guard", "--role", "execution", "--phase", "executing",
                               "--", sys.executable, "-B", str(worker_script), *self.prefix],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 75, proc.stderr)
        status = self.cli("loop", "status")
        self.assertEqual(status["phase"], "paused")
        self.assertEqual(status["last_exit"]["status"], "quota_exhausted")
        self.assertEqual(status["sessions"]["execution"]["id"], "exec-75")
        self.cli("claim", "A-I01", "--owner", "w2", "--authority", "op-q", "--run", "rq", fail=True)
        self.cli("continue", "rq", "--reason", "quota reset")
        self.cli("resolve", "A-I01", "--owner", "w1", "--authority", "op-q",
                 "--run", "rq", "--evidence", "done")
        self.cli("end", "rq", "--reason", "batch finished")
        after = self.cli("loop", "status")
        self.assertEqual(after["round"], 2)
        self.assertEqual(after["phase"], "reviewing")
        self.assertEqual(after["budget"], {})
        self.assertEqual(after["sessions"], {})

    def test_low_automation_two_stops_and_gemini_install(self):
        d1 = self.discussion / "low1.md"
        d1.write_bytes(sample())
        self.cli("loop", "start", "--mode", "low")
        self.cli("loop", "approve", "--authority", "dir-ok")
        self.cli("launch", "rlow", "--series", "A",
                 "--draft", str(d1.relative_to(self.root)),
                 "--approval", "dir-ok", "--limits", "one", fail=True)
        self.cli("loop", "stage", "awaiting_draft_review")
        self.cli("loop", "approve", "--authority", "draft-ok", "--limits", "one")
        self.cli("launch", "rlow", "--series", "A",
                 "--draft", str(d1.relative_to(self.root)), "--approval", "draft-ok")
        self.cli("end", "rlow", "--reason", "no claimed work")
        self.cli("loop", "stop", "--reason", "manual mode")
        self.assertFalse(self.cli("loop", "status")["active"])
        d2 = self.discussion / "low2.md"
        d2.write_bytes(sample())
        self.assertEqual(self.cli("publish", "--draft", str(d2.relative_to(self.root)),
                                  "--series", "A", "--approval", "direct")["id"], "A-I02")
        call = [sys.executable, "-B", str(SRC / "install.py"), "--home",
                str(self.home), "--offline", "--platform", "all"]
        res = subprocess.run(call, text=True, capture_output=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        for rel in (".agents/skills", ".claude/skills", ".gemini/config/skills"):
            self.assertTrue((self.home / rel / "project-loop/SKILL.md").is_file())
        guide = subprocess.run([*self.prefix, "guide", "loop"], capture_output=True, text=True)
        self.assertEqual(guide.returncode, 0)
        self.assertIn("管理与参谋循环", guide.stdout)
        un = subprocess.run([*call, "--uninstall", "--keep-grilling"], text=True, capture_output=True)
        self.assertEqual(un.returncode, 0, un.stderr)
        self.assertFalse((self.home / ".gemini/config/skills/project-loop").exists())
        self.assertTrue((self.home / ".gemini/config/skills/grilling/SKILL.md").is_file())

    def test_manager_health_and_loop_handoff(self):
        # 默认无 agy 会话编号时安全降级
        st0 = self.cli("loop", "status")
        self.assertEqual(st0["manager_context"]["client"], "unknown")
        self.assertFalse(st0["manager_context"]["recommend_handoff"])
        self.assertEqual(st0["handoff_file"], {"path": "workflow/loop-handoff.md", "exists": False})
        # 模拟 agy 管理会话 transcript.jsonl
        sid = "mgr-conv-123"
        tpath = self.home / ".agy/brain" / sid / ".system_generated/logs/transcript.jsonl"
        tpath.parent.mkdir(parents=True)
        tpath.write_text(
            json.dumps(dict(step_index=1, type="PLANNER_RESPONSE", model="gemini-4-neon-xhigh",
                            input_tokens=20000, cache_read_tokens=100000, output_tokens=500)) + "\n",
            encoding="utf-8",
        )
        with patch.dict(os.environ, ANTIGRAVITY_CONVERSATION_ID=sid):
            st1 = self.cli("loop", "status")
            mc1 = st1["manager_context"]
            self.assertEqual(mc1["client"], "agy")
            self.assertEqual(mc1["requests"], 1)
            self.assertEqual(mc1["compressions"], 0)
            self.assertEqual(mc1["last_context"], 120000)
            self.assertFalse(mc1["recommend_handoff"])
            # 自定义 manager_context 阈值可触发提醒
            cfg = self.home / ".config/project-workflow/models.yaml"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text(yaml.safe_dump(dict(thresholds=dict(manager_context=100000))), encoding="utf-8")
            self.assertTrue(self.cli("loop", "status")["manager_context"]["recommend_handoff"])
            cfg.unlink()
            # 发生 CHECKPOINT 压缩后默认触发换班建议
            with tpath.open("a", encoding="utf-8") as out:
                out.write(json.dumps(dict(step_index=2, type="CHECKPOINT",
                                          input_tokens=5000, cache_read_tokens=120000, output_tokens=800)) + "\n")
            mc2 = self.cli("loop", "status")["manager_context"]
            self.assertEqual(mc2["compressions"], 1)
            self.assertTrue(mc2["recommend_handoff"])
        # 压缩前默认 320000 阈值与全部停车命令自动附带 manager_context（及 null 显式关闭）
        sid2 = "mgr-conv-precompact"
        tpath2 = self.home / ".agy/brain" / sid2 / ".system_generated/logs/transcript.jsonl"
        tpath2.parent.mkdir(parents=True)
        tpath2.write_text(
            json.dumps(dict(step_index=1, type="PLANNER_RESPONSE", model="gemini-4-neon-xhigh",
                            input_tokens=30000, cache_read_tokens=300000, output_tokens=500)) + "\n",
            encoding="utf-8",
        )
        with patch.dict(os.environ, ANTIGRAVITY_CONVERSATION_ID=sid2):
            st_op = self.cli("loop", "start", "--mode", "low", "--phase", "awaiting_operator")
            self.assertTrue(st_op["manager_context"]["recommend_handoff"])
            self.assertEqual(st_op["manager_context"]["compressions"], 0)
            st_dr = self.cli("loop", "stage", "awaiting_draft_review")
            self.assertTrue(st_dr["manager_context"]["recommend_handoff"])
            st_es = self.cli("loop", "escalate", "--reason", "测试红灯")
            self.assertTrue(st_es["manager_context"]["recommend_handoff"])
            st_ap = self.cli("loop", "approve", "--authority", "通过", "--next", "drafting")
            self.assertNotIn("manager_context", st_ap)
            cfg.write_text(yaml.safe_dump(dict(thresholds=dict(manager_context=None))), encoding="utf-8")
            self.assertFalse(self.cli("loop", "status")["manager_context"]["recommend_handoff"])
            cfg.unlink()
        # loop-handoff.md 存在探测与链接检查
        handoff = self.root / "workflow/loop-handoff.md"
        handoff.write_text("# 换班\n[断链](missing.md)\n", encoding="utf-8")
        self.assertTrue(self.cli("loop", "status")["handoff_file"]["exists"])
        self.assertIn("missing.md", self.cli("check", "--links", fail=True))
        handoff.write_text("# 换班\n[项目目标](../PROJECT.md)\n", encoding="utf-8")
        self.cli("check", "--links")


if __name__ == "__main__":
    unittest.main()
