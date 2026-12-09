"""Pygame 界面冒烟测试（SDL dummy，不打开真实窗口）。"""
from __future__ import annotations

import os
from collections.abc import Iterator

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame
import pytest

from poker.config import GameSettings
from poker.session import GameSession
from poker.ui.app import App
from poker.ui.game_screen import GameScreen
from poker.ui.menu_screen import MenuScreen
from poker.ui.widgets import Stepper

CANVAS = (1280, 800)


@pytest.fixture()
def app() -> Iterator[App]:
    pygame.quit()
    application = App(window_size=CANVAS, headless=True)
    try:
        yield application
    finally:
        pygame.quit()


def click(screen, point: tuple[int, int]) -> None:
    """模拟一次完整的左键按下/抬起。"""
    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point)
    up = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=point)
    screen.handle_event(down, point)
    screen.handle_event(up, point)


def draw_once(screen, app: App) -> None:
    screen.draw(app.canvas, app.fonts, (0, 0))


def human_first_screen(app: App, ai_players: int = 1) -> GameScreen:
    settings = GameSettings(ai_players=ai_players, starting_stack=1000)
    session = GameSession(settings, seed=7)
    session.button_seat = len(session.players) - 1
    screen = GameScreen(app, settings, session=session, auto_ai=False)
    assert screen.session.is_human_turn()
    draw_once(screen, app)
    return screen


def test_menu_controls_and_start(app: App) -> None:
    menu = app.screen
    assert isinstance(menu, MenuScreen)

    click(menu, menu.stepper_ai._plus_rect.center)
    assert menu.settings.ai_players == 4

    click(menu, menu.stepper_sb._plus_rect.center)
    assert menu.settings.small_blind == 10
    assert menu.settings.big_blind == 20

    click(menu, menu.toggle_blind.rect.center)
    assert menu.settings.enable_blind_increase is True
    assert menu.seg_mode.enabled

    click(menu, menu.seg_mode.option_rect(1).center)
    assert menu.settings.blind_mode == "hands"

    click(menu, menu.start_button.rect.center)
    assert isinstance(app.screen, GameScreen)
    assert app.screen.session.settings.ai_players == 4


def type_digits(screen, text: str) -> None:
    for char in text:
        event = pygame.event.Event(pygame.KEYDOWN, key=ord(char), unicode=char)
        screen.handle_event(event, (0, 0))
    screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r"),
        (0, 0),
    )


def test_stepper_accepts_typed_number() -> None:
    submitted: list[int] = []
    stepper = Stepper(
        pygame.Rect(40, 40, 460, 56),
        "初始筹码",
        lambda: "1,000",
        lambda: None,
        lambda: None,
        on_submit=submitted.append,
    )
    stepper.begin_edit()
    for char in "2500":
        stepper.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=ord(char), unicode=char),
            (0, 0),
        )
    stepper.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r"),
        (0, 0),
    )
    assert submitted == [2500]
    assert not stepper.editing


def test_menu_manual_stack_and_small_blind(app: App) -> None:
    menu = app.screen
    assert isinstance(menu, MenuScreen)

    click(menu, menu.stepper_stack._value_rect.center)
    assert menu.stepper_stack.editing
    type_digits(menu, "4321")
    assert menu.settings.starting_stack == 4321

    click(menu, menu.stepper_sb._value_rect.center)
    type_digits(menu, "25")
    assert menu.settings.small_blind == 25
    assert menu.settings.big_blind == 50


def test_game_settings_big_blind_is_double_small() -> None:
    settings = GameSettings(small_blind=25, big_blind=99)
    assert settings.big_blind == 50


def test_human_check_button(app: App) -> None:
    screen = human_first_screen(app)
    hand = screen.session.hand
    assert hand is not None and hand.current_seat == 0
    assert hand.to_call == 5  # 人类是 SB，需要补 5

    click(screen, screen.btn_call.rect.center)
    assert hand.log[-1].startswith("你 跟注")
    assert hand.current_seat == 1
    assert not hand.complete


def test_human_fold_and_next_hand(app: App) -> None:
    screen = human_first_screen(app)
    hand = screen.session.hand
    assert hand is not None

    click(screen, screen.btn_fold.rect.center)
    assert hand.complete
    assert hand.result is not None
    assert hand.result.payouts
    assert screen.session.hand_number == 1

    draw_once(screen, app)
    click(screen, screen.btn_next.rect.center)
    assert screen.session.hand_number == 2
    assert screen.session.hand is not None
    assert not screen.session.hand.complete


def test_human_raise_amount(app: App) -> None:
    screen = human_first_screen(app)
    hand = screen.session.hand
    assert hand is not None

    click(screen, screen.btn_plus.rect.center)
    assert screen.raise_to == 30  # 初始最小加注到 20，再 +1BB
    click(screen, screen.btn_raise.rect.center)

    assert hand.current_bet == 30
    assert screen.session.human.street_bet == 30
    assert hand.current_seat == 1
    assert not hand.complete


def test_human_all_in(app: App) -> None:
    screen = human_first_screen(app)
    hand = screen.session.hand
    assert hand is not None

    click(screen, screen.btn_allin.rect.center)
    human = screen.session.human
    assert human.all_in
    assert human.stack == 0
    assert human.street_bet == 1000
    assert hand.current_seat == 1


def test_pause_and_resume(app: App) -> None:
    screen = human_first_screen(app)
    draw_once(screen, app)
    click(screen, screen.btn_pause.rect.center)
    assert screen.paused
    assert screen.session.paused

    click(screen, screen.btn_resume.rect.center)
    assert not screen.paused
    assert not screen.session.paused


@pytest.mark.parametrize("players", range(2, 9))
def test_seat_layout_fits_table(app: App, players: int) -> None:
    settings = GameSettings(ai_players=players - 1, starting_stack=1000)
    session = GameSession(settings, seed=11)
    screen = GameScreen(app, settings, session=session, auto_ai=False, begin=False)
    session.begin()
    draw_once(screen, app)

    positions = screen._seat_positions(players)
    assert len(positions) == players
    seat_rects = [
        pygame.Rect(cx - 92, cy - 52, 184, 104) for cx, cy in positions
    ]
    board = pygame.Rect(430, 214, 420, 112)
    control_panel = pygame.Rect(28, 610, 1224, 164)
    for rect in seat_rects:
        assert rect.left >= 0 and rect.right <= CANVAS[0]
        assert rect.top >= 76 and rect.bottom <= 610
        assert not rect.colliderect(board), f"{players} 人桌座位压住公共牌：{rect}"
        assert not rect.colliderect(control_panel)
        for index in range(2):
            card_rect = pygame.Rect(rect.x + 9 + index * 44, rect.y + 44, 40, 56)
            assert rect.contains(card_rect), f"{players} 人桌手牌超出座位：{card_rect}"
    for index, rect in enumerate(seat_rects):
        for other in seat_rects[index + 1 :]:
            assert not rect.colliderect(other), f"{players} 人桌座位重叠：{rect} / {other}"
