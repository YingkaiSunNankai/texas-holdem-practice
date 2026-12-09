"""开发期截图脚本（不参与打包）。

用法：
    python tools/render_screens.py
生成 docs/screenshot-menu.png、docs/screenshot-table.png、docs/screenshot-pause.png
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame  # noqa: E402

from poker.config import GameSettings  # noqa: E402
from poker.ui.app import App  # noqa: E402


def main() -> None:
    pygame.init()
    pygame.mouse.set_visible(False)
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)
    app = App(window_size=(1280, 800), headless=True)
    pygame.event.pump()
    app.screen.draw(app.canvas, app.fonts, (0, 0))
    pygame.image.save(app.canvas, str(out / "screenshot-menu.png"))

    settings = GameSettings(
        starting_stack=1500,
        ai_players=7,
        small_blind=10,
        big_blind=20,
        enable_blind_increase=True,
        blind_mode="both",
        minutes_per_level=10,
        hands_per_level=8,
        blind_multiplier=2.0,
    )
    app.start_game(settings)
    screen = app.screen
    screen.auto_ai = False
    screen.update(0.016)
    screen.draw(app.canvas, app.fonts, (640, 700))
    pygame.image.save(app.canvas, str(out / "screenshot-table.png"))

    screen.pause()
    screen.draw(app.canvas, app.fonts, (500, 460))
    pygame.image.save(app.canvas, str(out / "screenshot-pause.png"))

    # 5 人桌单独来一张，验证非固定人数布局。
    settings_5 = GameSettings(
        starting_stack=1500,
        ai_players=4,
        small_blind=10,
        big_blind=20,
    )
    app.start_game(settings_5)
    screen_5 = app.screen
    screen_5.auto_ai = False
    screen_5.update(0.016)
    screen_5.draw(app.canvas, app.fonts, (640, 700))
    pygame.image.save(app.canvas, str(out / "layout-5.png"))
    print("saved to", out)


if __name__ == "__main__":
    main()
