"""按用户安装。复用本机依赖，缺失时仅安装到独立目录。"""

import argparse
import importlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
NAMES = ("project-setup", "project-loop", "decision-session", "ticket-run", "grilling")
GUIDES = ("setup", "loop", "decision", "design", "execution", "report", "recovery", "templates", "tool", "dispatch", "economy")
ENGINE = ("pw.py", "document.py", "requirements.txt", "LICENSE", "ACKNOWLEDGEMENTS.md", "VERSION")


def skill_files(path: Path) -> dict[str, bytes]:
    """按文件名和内容比较技能，保留任何未由安装器管理的变化。"""
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError(f"请先处理同名文件或符号链接 {path}")
    result = {}
    for item in path.rglob("*"):
        if item.is_symlink():
            raise ValueError(f"技能含符号链接，请先检查 {item}")
        if item.is_file():
            result[item.relative_to(path).as_posix()] = item.read_bytes()
    return result


def copy_release(base: Path, version: str) -> Path:
    """安装只读用的版本副本，拒绝以同一版本覆盖不同内容。"""
    releases = base / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    final = releases / version
    files = [*ENGINE, "tools/board.py", "tools/workflow.py", "tools/routing.py",
             "tools/dispatch.py", "tools/usage.py", "core/models.example.yaml"]
    files.extend(f"core/{name}.md" for name in GUIDES)
    files.extend(f"skills/{name}/{part}" for name in NAMES
                 for part in ("SKILL.md", "agents/openai.yaml"))
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        stage = Path(tmp) / "package"
        for name in files:
            src, dst = SOURCE / name, stage / name
            if src.resolve() != src:
                raise ValueError(f"发行目录内出现符号链接 {name}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        if final.exists():
            if skill_files(stage) != skill_files(final):
                raise ValueError(f"{final} 已有不同内容，需使用独立的新版本号")
        else:
            stage.rename(final)
    return final


def dependencies(base: Path, offline: bool) -> None:
    """依赖安装与用户环境隔离。"""
    lib = base / "lib"
    sys.path.insert(0, str(lib))
    try:
        for name in ("yaml", "filelock", "markdown_it"):
            importlib.import_module(name)
    except ImportError as error:
        if offline:
            raise ValueError(f"缺少依赖 {error}，请准备 requirements.txt 中的包") from error
        subprocess.run([sys.executable, "-m", "pip", "install", "--target", str(lib),
                        "-r", str(SOURCE / "requirements.txt")], check=True)


def install(args) -> None:
    """同一用户目录内共享版本，不改写已接入项目。"""
    home = args.home.resolve()
    base = home / ".local" / "share" / "project-workflow"
    paths = {
        "codex": home / ".agents" / "skills",
        "claude": home / ".claude" / "skills",
        "gemini": home / ".gemini" / "config" / "skills",
    }
    selected = (("codex", "claude") if args.platform == "both"
                else tuple(paths) if args.platform == "all"
                else (args.platform,))
    roots = {paths[key].resolve() for key in selected}
    state = base / "install.json"
    managed = json.loads(state.read_text(encoding="utf-8")) if state.is_file() else {}
    version = (SOURCE / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("发行版本格式无效")
    changes = []
    for root in sorted(roots):
        for name in NAMES:
            path = root / name
            record = managed.get(str(path))
            if args.uninstall and (not record or (args.keep_grilling and name == "grilling")):
                continue
            if name == "grilling" and args.reuse_grilling and not args.uninstall and path.exists():
                if not (path / "SKILL.md").is_file():
                    raise ValueError(f"{path} 缺少 SKILL.md")
                print("复用", path)
                continue
            current = skill_files(path)
            if not args.uninstall and current == skill_files(SOURCE / "skills" / name):
                print("已存在", path)
                continue
            intact = record and current == skill_files(
                base / "releases" / record["version"] / "skills" / name)
            if path.exists() and not intact and (args.uninstall or name not in args.replace):
                raise ValueError(f"同名或已修改的技能受保护 {path}。核实后使用 --replace {name}"
                                 + (" 或 --reuse-grilling" if name == "grilling" else ""))
            changes.append((path, record))
    if args.uninstall and not changes:
        print("没有可卸载的托管入口")
        return
    base.mkdir(parents=True, exist_ok=True)
    if not args.uninstall:
        dependencies(base, args.offline)
        release = copy_release(base, version)
        for name in ENGINE:
            dest = base / name
            if dest.is_symlink():
                raise ValueError(f"安装文件不能为符号链接 {dest}")
            if dest.is_file() and not state.exists() and dest.read_bytes() != (release / name).read_bytes():
                raise ValueError(f"已有未托管文件 {dest}")
        for name in ENGINE:
            shutil.copyfile(release / name, base / name)
    history = base / "backups" / uuid.uuid4().hex
    for index, (path, record) in enumerate(changes):
        path.parent.mkdir(parents=True, exist_ok=True)
        old = None
        if path.exists():
            old = history / str(index) / path.name
            old.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), old)
        try:
            if args.uninstall:
                if record.get("backup"):
                    shutil.copytree(record["backup"], path)
                managed.pop(str(path))
                print("已移除托管入口并保留备份", path)
            else:
                shutil.copytree(release / "skills" / path.name, path)
                backup = record.get("backup") if record else str(old) if old else None
                managed[str(path)] = {"version": version, "backup": backup}
                print("已安装", path)
        except OSError:
            if path.exists():
                failed = history / f"failed-{index}"
                failed.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), failed)
            if old:
                shutil.move(str(old), path)
            raise
        state.write_text(json.dumps(managed, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.uninstall:
        print("保留项目文件、版本副本及备份", base)
    else:
        if not state.exists():
            state.write_text("{}", encoding="utf-8")
        print("Project Workflow", version, base / "pw.py")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--platform", choices=["codex", "claude", "gemini", "both", "all"], default="codex")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--replace", choices=NAMES, action="append", default=[])
    parser.add_argument("--reuse-grilling", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--keep-grilling", action="store_true")
    install(parser.parse_args())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Project Workflow — {error}")
