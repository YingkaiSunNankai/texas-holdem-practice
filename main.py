"""程序入口。

开发运行：
    python main.py

PyInstaller 打包后同样从这里启动；资源路径和可写目录由 poker.resources 统一处理。
"""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def _report_fatal(exc: BaseException) -> None:
    from poker.resources import writable_path

    log_path = writable_path("error.log")
    try:
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("=" * 70 + "\n")
            handle.write(traceback.format_exc())
    except OSError:
        log_path = Path("error.log")

    message = (
        f"德州练习启动失败：{type(exc).__name__}: {exc}\n\n"
        f"详细信息已写入：\n{log_path}"
    )
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "德州练习", 0x10)
    except Exception:
        print(message, file=sys.stderr)
        traceback.print_exc()


def _smoke_test() -> int:
    """无窗口自检：验证打包后的 pygame、字体、资源和一张牌桌能初始化。"""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import pygame

        from poker.config import GameSettings
        from poker.ui.app import App

        app = App(window_size=(960, 600), headless=True)
        app.start_game(GameSettings(ai_players=1))
        app.screen.update(1 / 60)
        app.screen.draw(app.canvas, app.fonts, (0, 0))
        app._present()
        pygame.quit()
        return 0
    except BaseException:
        traceback.print_exc()
        return 1


def main() -> int:
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    if "--smoke-test" in sys.argv[1:]:
        return _smoke_test()
    _enable_dpi_awareness()
    try:
        from poker.ui.app import App

        app = App()
        app.run()
        return 0
    except BaseException as exc:  # 无控制台的 exe 也要留下可诊断信息
        _report_fatal(exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
