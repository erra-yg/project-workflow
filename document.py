"""使用 YAML 事件定位文档头，保留正文、换行和原文件权限。"""

import os
import stat
import tempfile
from pathlib import Path

import yaml


class UniqueLoader(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value) or any(type(key) is not str for key in result):
            raise ValueError("YAML 存在重复键或非字符串键")
        return result


def parse(data: bytes, path: Path) -> tuple[dict, bytes]:
    """读取 YAML 头和未改动的 Markdown 正文。"""
    try:
        text = data.decode("utf-8")
        events = yaml.parse(text, Loader=UniqueLoader)
        next(events)
        first = next(events)
        if not isinstance(first, yaml.DocumentStartEvent) or not first.explicit or first.start_mark.index:
            raise ValueError("文件需以 YAML 文档头开始")
        end = next(e for e in events if isinstance(e, yaml.DocumentEndEvent))
        delimiter = next(events)
        if end.explicit or not isinstance(delimiter, yaml.DocumentStartEvent):
            raise ValueError("缺少第二个 ---")
        pos = delimiter.end_mark.index
        size = 2 if text.startswith("\r\n", pos) else 1
        if pos < len(text) and text[pos:pos + size] not in ("\n", "\r\n"):
            raise ValueError("结束标记 --- 需独占一行")
        fields = yaml.load(text[:end.start_mark.index], Loader=UniqueLoader)
        if not isinstance(fields, dict):
            raise ValueError("文档头必须是映射")
        return fields, text[pos + size:].encode("utf-8")
    except (yaml.YAMLError, ValueError, StopIteration, RecursionError) as error:
        raise ValueError(f"{path} 的文档头无效，{error}") from error


def read(path: Path) -> tuple[dict, bytes]:
    """读取 UTF-8 Markdown 文件。"""
    return parse(path.read_bytes(), path)


def encode(fields: dict, body: bytes) -> bytes:
    """构造新票头。正文逐字节保留。"""
    header = yaml.safe_dump(fields, allow_unicode=True, sort_keys=False, width=120)
    return f"---\n{header}---\n".encode("utf-8") + body


def save(path: Path, data: bytes, original: bytes | None = None) -> None:
    """在同目录写入文件，拒绝覆盖创建后出现的文件及并发修改。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".pw-")
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        if original is None:
            os.link(temp, path)
        else:
            if path.is_symlink() or path.read_bytes() != original:
                raise ValueError(f"{path} 已改变，请重新核实后再操作")
            os.chmod(temp, stat.S_IMODE(path.stat().st_mode))
            os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)
