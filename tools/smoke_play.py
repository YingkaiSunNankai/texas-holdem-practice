"""无窗口冒烟测试：自动打到翻牌并点击/执行人类动作，再截取结算页。"""
from __future__ import annotations

import os
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame  # noqa: E402

from poker.config import AIConfig, GameSettings  # noqa: E402
from poker.engine import Street  # noqa: E402
from poker.ui.app import App  # noqa: E402


def main() -> None:
    pygame.init()
    pygame.mouse.set_visible(False)
    settings = GameSettings(
        starting_stack=1500,
        ai_players=3,
        small_blind=5,
        big_blind=10,
        enable_blind_increase=False,
        ai=replace(
            AIConfig(),
            simulations=1000,
            thinking_delay_min=0.01,
            thinking_delay_max=0.02,
        ),
    )
    app = App(window_size=(1280, 800), headless=True)
    app.start_game(settings)
    screen = app.screen
    screen.auto_ai = True

    flop_shot = False
    pause_shot = False
    result_shot = False
    for step in range(4000):
        app.screen.update(1 / 60)
        app.screen.draw(app.canvas, app.fonts, (0, 0))
        if screen.session.game_over:
            print("game over:", screen.session.game_over_title, screen.session.game_over_reason)
            break
        hand = screen.session.hand
        if hand is None:
            break
        if hand.complete:
            if hand.street != Street.PREFLOP and not result_shot:
                pygame.image.save(app.canvas, str(ROOT / "docs" / "screenshot-result.png"))
                result_shot = True
                break
            screen.next_hand()
            continue
        if screen.session.is_human_turn():
            if hand.street != Street.PREFLOP and not flop_shot:
                pygame.image.save(app.canvas, str(ROOT / "docs" / "screenshot-flop.png"))
                flop_shot = True
                screen.pause()
                app.screen.draw(app.canvas, app.fonts, (0, 0))
                pygame.image.save(app.canvas, str(ROOT / "docs" / "screenshot-pause.png"))
                pause_shot = True
                screen.resume()
            legal = hand.legal_actions()
            if legal.can_check or legal.can_call:
                screen._human_check_call()
            else:
                screen._human_fold()
        time.sleep(0.001)
    else:
        print("did not finish; state:", screen.session.hand.street, screen.session.hand.current_player)

    print(
        "hands:",
        screen.session.hand_number,
        "chips:",
        [p.stack for p in screen.session.players],
        "flop_shot:",
        flop_shot,
        "pause_shot:",
        pause_shot,
        "result_shot:",
        result_shot,
    )
    pygame.quit()


if __name__ == "__main__":
    main()
