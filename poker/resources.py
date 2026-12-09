"""开发环境 / PyInstaller 单文件 exe 的资源路径适配。"""
from __future__ import annotations

import sys
from pathlib import Path


def resource_path(*parts: str) -> Path:
    """只读资源路径。

    开发时以项目根目录为基准；PyInstaller 单文件打包后以 sys._MEIPASS
    （解压出的临时资源目录）为基准。
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base = Path(__file__).resolve().parent.parent
    return base.joinpath(*parts)


def writable_path(*parts: str) -> Path:
    """可写文件路径（存档、日志等）。

    单文件 exe 运行时应写到 exe 所在目录，而不是临时解压目录，否则退出即丢失。
    """
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent.parent
    path = base.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def asset_path(*parts: str) -> Path:
    return resource_path("assets", *parts)
