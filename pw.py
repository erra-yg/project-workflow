"""按项目指定版本运行本地工具。入口不执行项目中的脚本。"""

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "lib"))


def main() -> int:
    """在指定的项目根目录中调用对应版本，返回退出状态。"""
    bootstrap = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    bootstrap.add_argument("--root", type=Path, default=Path.cwd())
    raw = sys.argv[1:]
    split = raw.index("--") if "--" in raw else len(raw)
    opts, head = bootstrap.parse_known_args(raw[:split])
    args = [*head, *raw[split:]]
    root = opts.root.resolve(strict=True)
    release = (BASE / "VERSION").read_text(encoding="utf-8").strip()
    rules = root / "workflow" / "PROJECT_RULES.md"
    if rules.is_file():
        if rules.resolve() != rules:
            raise ValueError(f"{rules} 必须是项目内的普通文件")
        from document import read
        config, _ = read(rules)
        release = config.get("version")
    if not isinstance(release, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", release):
        raise ValueError(f"{rules} 中的 version 无效")
    source = BASE if (BASE / "tools").is_dir() else BASE / "releases" / release
    if not (source / "VERSION").is_file() or (
        source / "VERSION"
    ).read_text(encoding="utf-8").strip() != release:
        raise ValueError(f"未安装项目指定的版本 {release}，请使用对应发行包或明确升级项目")
    sys.path.insert(0, str(source / "tools"))
    from workflow import run
    return run(root, source, release, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, ImportError, TimeoutError) as error:
        sys.exit(f"Project Workflow — {error}")
