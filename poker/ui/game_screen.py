"""牌桌界面与游戏循环控制。"""
from __future__ import annotations

import math
import queue
import threading
import time
from typing import TYPE_CHECKING

import pygame

from ..ai import AIConfig, AIDecision, decide as ai_decide
from ..config import GameSettings
from ..engine import IllegalAction, STREET_NAMES
from ..session import GameSession
from .theme import (
    BLUE,
    DIM,
    FELT,
    FELT_DARK,
    GOLD,
    GOLD_LIGHT,
    GREEN,
    MUTED,
    ORANGE,
    PANEL_BORDER,
    PURPLE,
    RED,
    TEXT,
    TEXT_SOFT,
    WHITE,
    WOOD,
    WOOD_LIGHT,
    FontBook,
    chip_color,
    draw_card,
    draw_chip,
    draw_text,
    format_chips,
    glow_rect,
    rounded_panel,
    vertical_gradient,
)
from .widgets import Button, draw_background

if TYPE_CHECKING:
    from .app import App


CANVAS_W = 1280
CANVAS_H = 800
TABLE_CENTER = (640, 346)


class GameScreen:
    def __init__(
        self,
        app: "App",
        settings: GameSettings,
        *,
        session: GameSession | None = None,
        auto_ai: bool = True,
        begin: bool = True,
    ) -> None:
        self.app = app
        self.settings = settings
        self.session = session or GameSession(settings)
        self.auto_ai = auto_ai

        self.paused = False
        self._now = time.monotonic()
        self._error_message = ""
        self._error_until = 0.0
        self._blind_events_seen = 0
        self._blind_toast = ""
        self._blind_toast_until = 0.0
        self._raise_turn_key: tuple[int, ...] | None = None
        self.raise_to = 0

        self._ai_thread: threading.Thread | None = None
        self._ai_queue: queue.Queue[tuple[str, object]] | None = None
        self._ai_pending_seat: int | None = None
        self._ai_ready_at = 0.0
        self._ai_result: AIDecision | None = None
        self._ai_error: str | None = None
        self._post_fold_ai = False

        # 每换一条街短暂停顿，让新公共牌先被看到，再继续 AI 行动。
        self._table_key: tuple[str, int] | None = None
        self._table_pause_until = 0.0

        self._seat_cache: dict[int, list[tuple[int, int]]] = {}
        self._action_text: dict[int, str] = {}

        self._build_buttons()
        if self.session.hand is None and begin and not self.session.game_over:
            self.session.begin()
        self._now = time.monotonic()

    # ------------------------------------------------------------------ 按钮
    def _build_buttons(self) -> None:
        self.btn_pause = Button(
            pygame.Rect(1164, 16, 88, 40),
            "暂停",
            self.pause,
            style="secondary",
            font_size=14,
            shortcut="P",
        )
        self.btn_fold = Button(
            pygame.Rect(330, 642, 112, 52),
            "弃牌",
            self._human_fold,
            style="danger",
            font_size=18,
        )
        self.btn_call = Button(
            pygame.Rect(452, 642, 190, 52),
            "过牌",
            self._human_check_call,
            style="secondary",
            font_size=18,
        )
        self.btn_minus = Button(
            pygame.Rect(656, 642, 44, 52),
            "−",
            self._decrease_raise,
            style="ghost",
            font_size=24,
        )
        self.btn_plus = Button(
            pygame.Rect(812, 642, 44, 52),
            "+",
            self._increase_raise,
            style="ghost",
            font_size=24,
        )
        self.btn_raise = Button(
            pygame.Rect(868, 642, 130, 52),
            "加注",
            self._human_raise,
            style="primary",
            font_size=18,
        )
        self.btn_allin = Button(
            pygame.Rect(1008, 642, 160, 52),
            "全下",
            self._human_all_in,
            style="gold_outline",
            font_size=18,
            shortcut="A",
        )
        quick_style = "ghost"
        self.btn_half_pot = Button(
            pygame.Rect(656, 704, 58, 30),
            "½池",
            lambda: self._quick_raise(0.5),
            style=quick_style,
            font_size=12,
        )
        self.btn_pot = Button(
            pygame.Rect(720, 704, 58, 30),
            "底池",
            lambda: self._quick_raise(1.0),
            style=quick_style,
            font_size=12,
        )
        self.btn_min_raise = Button(
            pygame.Rect(784, 704, 58, 30),
            "最小",
            self._raise_to_min,
            style=quick_style,
            font_size=12,
        )
        self.btn_max_raise = Button(
            pygame.Rect(848, 704, 58, 30),
            "最大",
            self._raise_to_max,
            style=quick_style,
            font_size=12,
        )
        self.btn_next = Button(
            pygame.Rect(1010, 650, 200, 52),
            "下一手",
            self.next_hand,
            style="primary",
            font_size=19,
            shortcut="ENTER",
        )

        self.btn_resume = Button(
            pygame.Rect(400, 440, 150, 48),
            "继续",
            self.resume,
            style="primary",
            font_size=17,
        )
        self.btn_pause_menu = Button(
            pygame.Rect(565, 440, 150, 48),
            "返回菜单",
            self._back_to_menu,
            style="secondary",
            font_size=16,
        )
        self.btn_pause_quit = Button(
            pygame.Rect(730, 440, 150, 48),
            "退出程序",
            self.app.quit,
            style="danger",
            font_size=16,
        )

        self.btn_restart = Button(
            pygame.Rect(410, 505, 210, 52),
            "再来一局",
            self._restart,
            style="primary",
            font_size=18,
        )
        self.btn_gameover_menu = Button(
            pygame.Rect(660, 505, 210, 52),
            "返回主菜单",
            self._back_to_menu,
            style="secondary",
            font_size=17,
        )

    # ------------------------------------------------------------------ 生命周期
    def pause(self) -> None:
        if self.paused or self.session.game_over:
            return
        self.paused = True
        self.session.pause()

    def resume(self) -> None:
        if not self.paused:
            return
        self.paused = False
        self.session.resume()
        self._now = time.monotonic()

    def on_focus_lost(self) -> None:
        if not self.session.game_over:
            self.pause()

    def _back_to_menu(self) -> None:
        self.session.pause()
        self.app.show_menu(self.session.settings)

    def _restart(self) -> None:
        self.app.start_game(self.session.settings)

    # ------------------------------------------------------------------ 更新
    def update(self, dt: float) -> None:
        self._now = time.monotonic()
        self._sync_blind_events()
        if self.session.game_over:
            self._clear_ai()
            return
        if self.paused:
            return
        hand = self.session.hand
        if hand is None:
            return
        if hand.complete:
            self._clear_ai()
            self.session.finalize_hand()
            self._sync_blind_events()
            return

        table_key = (hand.street, len(hand.community))
        if table_key != self._table_key:
            if self._table_key is not None:
                self._table_pause_until = max(self._table_pause_until, self._now + 0.45)
            self._table_key = table_key

        player = self.session.current_player
        if player is None or player.is_human:
            return
        if not self.auto_ai:
            return
        if self._now < self._table_pause_until:
            return
        self._update_ai(player.seat)

    def _sync_blind_events(self) -> None:
        events = self.session.blind_events
        while self._blind_events_seen < len(events):
            event = events[self._blind_events_seen]
            self._blind_events_seen += 1
            self._blind_toast = (
                f"盲注已升级至 {event.new_small} / {event.new_big}"
                f"（{event.reason}触发，下一手生效）"
            )
            self._blind_toast_until = self._now + 5.0

    # ------------------------------------------------------------------ AI
    def _clear_ai(self) -> None:
        self._ai_thread = None
        self._ai_queue = None
        self._ai_pending_seat = None
        self._ai_ready_at = 0.0
        self._ai_result = None
        self._ai_error = None

    def _update_ai(self, seat: int) -> None:
        if self._ai_pending_seat is None:
            self._start_ai(seat)
        if self._ai_pending_seat != seat:
            self._clear_ai()
            self._start_ai(seat)
        if self._ai_queue is not None and self._ai_result is None:
            try:
                kind, payload = self._ai_queue.get_nowait()
            except queue.Empty:
                pass
            else:
                if kind == "ok":
                    self._ai_result = payload  # type: ignore[assignment]
                else:
                    self._ai_error = str(payload)
                    self._ai_result = None

        if self._now < self._ai_ready_at:
            return
        if self._ai_error is not None:
            self._apply_ai_fallback(seat, self._ai_error)
            return
        if self._ai_result is None:
            return
        if self.session.current_player is None or self.session.current_player.seat != seat:
            self._clear_ai()
            return

        decision = self._ai_result
        self._clear_ai()
        try:
            self.session.apply_ai_decision(seat, decision)
        except IllegalAction as exc:
            self._set_error(f"电脑行动异常：{exc}")

    def _start_ai(self, seat: int) -> None:
        hand = self.session.hand
        if hand is None:
            return
        try:
            context = self.session.build_ai_context(seat)
        except Exception as exc:  # 防御性兜底
            self._apply_ai_fallback(seat, str(exc))
            return
        rng = self.session.new_ai_rng()
        delay = rng.uniform(
            self.settings.ai.thinking_delay_min,
            self.settings.ai.thinking_delay_max,
        )
        if self._post_fold_ai:
            delay += self.settings.ai.post_fold_delay_bonus
        self._ai_pending_seat = seat
        self._ai_ready_at = self._now + delay
        self._ai_result = None
        self._ai_error = None
        q: queue.Queue[tuple[str, object]] = queue.Queue()
        self._ai_queue = q

        def worker() -> None:
            try:
                decision = ai_decide(context, self.settings.ai, rng)
                q.put(("ok", decision))
            except BaseException as exc:  # 后台线程错误不能吞掉
                q.put(("error", f"{type(exc).__name__}: {exc}"))

        self._ai_thread = threading.Thread(
            target=worker,
            name=f"texas-ai-{seat}",
            daemon=True,
        )
        self._ai_thread.start()

    def _apply_ai_fallback(self, seat: int, reason: str) -> None:
        self._clear_ai()
        self._set_error(f"AI 计算失败，使用安全动作：{reason}")
        hand = self.session.hand
        if hand is None or hand.current_seat != seat:
            return
        legal = hand.legal_actions()
        try:
            if legal.can_check or legal.can_call:
                self.session.act_check_call(seat)
            elif legal.can_fold:
                self.session.act_fold(seat)
        except IllegalAction:
            pass

    # ------------------------------------------------------------------ 人类行动
    def _set_error(self, message: str, seconds: float = 3.0) -> None:
        self._error_message = message
        self._error_until = time.monotonic() + seconds

    def _legal_human(self):
        hand = self.session.hand
        if hand is None or hand.complete or not self.session.is_human_turn():
            return None
        return hand.legal_actions()

    def _human_fold(self) -> None:
        if self._legal_human() is None:
            return
        try:
            self.session.act_fold(0)
            self._post_fold_ai = True
        except IllegalAction as exc:
            self._set_error(str(exc))
        self._raise_turn_key = None

    def _human_check_call(self) -> None:
        if self._legal_human() is None:
            return
        try:
            self.session.act_check_call(0)
        except IllegalAction as exc:
            self._set_error(str(exc))
        self._raise_turn_key = None

    def _human_raise(self) -> None:
        legal = self._legal_human()
        if legal is None or not legal.can_raise:
            return
        target = max(legal.min_raise_to, min(int(self.raise_to), legal.max_raise_to))
        try:
            self.session.act_raise_to(0, target)
        except IllegalAction as exc:
            self._set_error(str(exc))
        self._raise_turn_key = None

    def _human_all_in(self) -> None:
        legal = self._legal_human()
        if legal is None or not legal.can_all_in:
            return
        try:
            self.session.act_all_in(0)
        except IllegalAction as exc:
            self._set_error(str(exc))
        self._raise_turn_key = None

    def _decrease_raise(self) -> None:
        legal = self._legal_human()
        if legal is None or not legal.can_raise:
            return
        self.raise_to = max(legal.min_raise_to, self.raise_to - max(1, self.session.big_blind))

    def _increase_raise(self) -> None:
        legal = self._legal_human()
        if legal is None or not legal.can_raise:
            return
        self.raise_to = min(legal.max_raise_to, self.raise_to + max(1, self.session.big_blind))

    def _quick_raise(self, fraction: float) -> None:
        legal = self._legal_human()
        hand = self.session.hand
        if legal is None or hand is None or not legal.can_raise:
            return
        if fraction <= 0.0:
            target = legal.min_raise_to
        elif fraction >= 1.0:
            target = hand.current_bet + hand.pot_size + hand.to_call
        else:
            target = hand.current_bet + int((hand.pot_size + hand.to_call) * fraction)
        self.raise_to = max(legal.min_raise_to, min(target, legal.max_raise_to))

    def _raise_to_min(self) -> None:
        legal = self._legal_human()
        if legal is not None and legal.can_raise:
            self.raise_to = legal.min_raise_to

    def _raise_to_max(self) -> None:
        legal = self._legal_human()
        if legal is not None and legal.can_raise:
            self.raise_to = legal.max_raise_to

    # ------------------------------------------------------------------ 下一手
    def next_hand(self) -> None:
        if self.session.game_over:
            return
        if self.session.hand is None or not self.session.hand.complete:
            return
        self._clear_ai()
        self._raise_turn_key = None
        self._post_fold_ai = False
        self._table_key = None
        self._table_pause_until = 0.0
        if self.session.next_hand(self._now):
            self._blind_events_seen = min(
                self._blind_events_seen, len(self.session.blind_events)
            )
            self._sync_blind_events()

    # ------------------------------------------------------------------ 输入
    def handle_event(self, event: pygame.event.Event, mouse_pos: tuple[int, int]) -> None:
        if self.session.game_over:
            self._handle_gameover_event(event, mouse_pos)
            return
        if self.paused:
            self._handle_pause_event(event, mouse_pos)
            return

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_p):
                self.pause()
                return
            hand = self.session.hand
            if hand is not None and hand.complete:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.next_hand()
                    return
            elif self.session.is_human_turn():
                if event.key == pygame.K_f:
                    self._human_fold()
                    return
                if event.key == pygame.K_c:
                    self._human_check_call()
                    return
                if event.key == pygame.K_r:
                    self._human_raise()
                    return
                if event.key == pygame.K_a:
                    self._human_all_in()
                    return
                if event.key in (pygame.K_UP, pygame.K_RIGHT):
                    self._increase_raise()
                    return
                if event.key in (pygame.K_DOWN, pygame.K_LEFT):
                    self._decrease_raise()
                    return

        if self.btn_pause.handle_event(event, mouse_pos):
            return

        hand = self.session.hand
        if hand is None:
            return
        if hand.complete:
            self.btn_next.handle_event(event, mouse_pos)
            return
        if not self.session.is_human_turn():
            return

        for button in (
            self.btn_fold,
            self.btn_call,
            self.btn_minus,
            self.btn_plus,
            self.btn_raise,
            self.btn_allin,
            self.btn_half_pot,
            self.btn_pot,
            self.btn_min_raise,
            self.btn_max_raise,
        ):
            if button.handle_event(event, mouse_pos):
                return

    def _handle_pause_event(
        self,
        event: pygame.event.Event,
        mouse_pos: tuple[int, int],
    ) -> None:
        if event.type == pygame.KEYDOWN and event.key in (
            pygame.K_ESCAPE,
            pygame.K_p,
            pygame.K_RETURN,
        ):
            self.resume()
            return
        for button in (self.btn_resume, self.btn_pause_menu, self.btn_pause_quit):
            if button.handle_event(event, mouse_pos):
                return

    def _handle_gameover_event(
        self,
        event: pygame.event.Event,
        mouse_pos: tuple[int, int],
    ) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._restart()
                return
            if event.key == pygame.K_ESCAPE:
                self._back_to_menu()
                return
        for button in (self.btn_restart, self.btn_gameover_menu):
            if button.handle_event(event, mouse_pos):
                return

    # ------------------------------------------------------------------ 座次
    def _seat_positions(self, count: int) -> list[tuple[int, int]]:
        if count in self._seat_cache:
            return self._seat_cache[count]
        positions: list[tuple[int, int]] = []
        rx = 442 if count <= 6 else 452
        ry = 205 if count >= 4 else 204
        for index in range(count):
            angle = math.radians(90 + index * (360.0 / count))
            x = int(TABLE_CENTER[0] + rx * math.cos(angle))
            y = int(TABLE_CENTER[1] + ry * math.sin(angle))
            positions.append((x, y))
        if count == 5:
            # 5 人桌的两个上角座位会压到公共牌；向左右外移，保持对称。
            positions[2] = (TABLE_CENTER[0] - 312, 180)
            positions[3] = (TABLE_CENTER[0] + 312, 180)
        self._seat_cache[count] = positions
        return positions

    # ------------------------------------------------------------------ 绘制
    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse_pos: tuple[int, int]) -> None:
        self._now = time.monotonic()
        self._sync_human_controls()
        draw_background(surface, fonts)
        self._draw_table(surface)
        self._draw_topbar(surface, fonts, mouse_pos)
        self._draw_seats(surface, fonts)
        self._draw_center(surface, fonts)
        self._draw_controls(surface, fonts, mouse_pos)
        if self._error_message and self._now < self._error_until:
            draw_text(
                surface,
                fonts,
                self._error_message,
                (CANVAS_W // 2, 596),
                12,
                (246, 142, 123),
                anchor="center",
            )
        if self.paused:
            self._draw_pause_overlay(surface, fonts, mouse_pos)
        if self.session.game_over:
            self._draw_gameover_overlay(surface, fonts, mouse_pos)

    def _draw_table(self, surface: pygame.Surface) -> None:
        outer = pygame.Rect(28, 84, 1224, 522)
        pygame.draw.ellipse(surface, (0, 0, 0), outer.move(0, 5))
        pygame.draw.ellipse(surface, WOOD, outer)
        pygame.draw.ellipse(surface, WOOD_LIGHT, outer, width=4)
        inner = outer.inflate(-22, -22)
        pygame.draw.ellipse(surface, (38, 24, 16), inner)
        felt = inner.inflate(-15, -15)
        pygame.draw.ellipse(surface, FELT_DARK, felt)
        pygame.draw.ellipse(surface, FELT, felt.inflate(-8, -8))
        # 细同心线，制造绒布层次
        for inset, color in ((18, (16, 91, 65)), (38, (17, 95, 67)), (58, (19, 99, 70))):
            rect = felt.inflate(-inset * 2, -inset * 2)
            if rect.width > 0 and rect.height > 0:
                pygame.draw.ellipse(surface, color, rect, width=1)
        pygame.draw.ellipse(surface, (9, 48, 35), felt, width=2)

    def _draw_topbar(self, surface: pygame.Surface, fonts: FontBook, mouse_pos: tuple[int, int]) -> None:
        pygame.draw.rect(surface, (7, 25, 22), pygame.Rect(0, 0, CANVAS_W, 76))
        pygame.draw.line(surface, (50, 83, 67), (0, 75), (CANVAS_W, 75), 1)
        pygame.draw.circle(surface, GOLD, (640, 75), 2)

        draw_text(surface, fonts, "德州练习", (28, 18), 22, GOLD_LIGHT, bold=True)
        draw_text(
            surface,
            fonts,
            f"第 {self.session.hand_number} 手 · {self.session.settings.total_players} 人桌",
            (28, 46),
            11,
            MUTED,
        )

        blind_text = f"{self.session.small_blind} / {self.session.big_blind}"
        draw_text(surface, fonts, "盲注", (640, 11), 11, MUTED, anchor="midtop")
        draw_text(surface, fonts, blind_text, (640, 27), 24, GOLD_LIGHT, bold=True, anchor="midtop")

        if self._blind_toast and self._now < self._blind_toast_until:
            subtitle = self._blind_toast
            color = GOLD
        elif self.paused:
            subtitle = "已暂停 · 升盲计时停止"
            color = ORANGE
        elif self.session.game_over:
            subtitle = "牌局结束"
            color = MUTED
        else:
            level = self.session.blind_manager.level_number
            countdown = self.session.blind_countdown(self._now)
            subtitle = f"第 {level} 级 · {countdown}"
            color = TEXT_SOFT
        draw_text(
            surface,
            fonts,
            subtitle,
            (640, 54),
            12,
            color,
            anchor="midtop",
        )

        if self.session.settings.enable_blind_increase:
            remaining = self.session.blind_manager.seconds_until_next(self._now)
            if remaining is not None and remaining <= 0:
                draw_text(
                    surface,
                    fonts,
                    "本手结束后升级",
                    (640, 68),
                    9,
                    GOLD,
                    anchor="midtop",
                )

        self.btn_pause.enabled = not self.session.game_over
        self.btn_pause.draw(surface, fonts, mouse_pos)

    def _draw_seats(self, surface: pygame.Surface, fonts: FontBook) -> None:
        hand = self.session.hand
        if hand is None:
            return
        positions = self._seat_positions(len(self.session.players))
        result = hand.result
        winners = set(result.winners) if result else set()
        showdown = bool(result and result.showdown)
        dealer = self.session.hand.button_seat if self.session.hand else self.session.button_seat
        pulse = (math.sin(self._now * 4.0) + 1.0) / 2.0

        for player, (cx, cy) in zip(self.session.players, positions):
            rect = pygame.Rect(cx - 92, cy - 52, 184, 104)
            is_current = bool(
                hand.current_player
                and hand.current_player.seat == player.seat
                and not hand.complete
            )
            is_winner = player.seat in winners
            if is_current:
                glow_rect(
                    surface,
                    rect,
                    GOLD,
                    spread=4 + int(pulse * 4),
                    radius=17,
                    alpha=40 + int(pulse * 55),
                )
            fill = (12, 35, 30) if not player.is_busted else (9, 24, 21)
            if player.folded:
                fill = (10, 28, 24)
            if is_winner:
                fill = (37, 51, 28)
            rounded_panel(
                surface,
                rect,
                color=fill,
                border=GOLD if is_winner else PANEL_BORDER,
                radius=16,
                width=2 if is_winner else 1,
                shadow=True,
            )
            if player.folded:
                overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
                overlay.fill((5, 12, 10, 70))
                surface.blit(overlay, rect.topleft)

            avatar_colors = (GREEN, BLUE, PURPLE, ORANGE, RED, (90, 184, 183), (214, 112, 162), (167, 183, 74))
            avatar = avatar_colors[player.seat % len(avatar_colors)]
            pygame.draw.circle(surface, avatar, (rect.x + 24, rect.y + 23), 15)
            pygame.draw.circle(surface, (240, 247, 238), (rect.x + 24, rect.y + 23), 15, 1)
            avatar_text = "你" if player.is_human else str(player.seat)
            draw_text(
                surface,
                fonts,
                avatar_text,
                (rect.x + 24, rect.y + 23),
                14,
                (18, 29, 24),
                bold=True,
                anchor="center",
            )

            name_color = TEXT if not player.folded else MUTED
            draw_text(
                surface,
                fonts,
                player.name,
                (rect.x + 46, rect.y + 9),
                14,
                name_color,
                bold=True,
            )
            if player.is_busted:
                draw_text(surface, fonts, "已淘汰", (rect.x + 46, rect.y + 30), 11, MUTED)
            else:
                # 筹码与本轮下注合并成一行，给下方手牌留出空间
                if hand.complete:
                    detail = f"本手投入 {format_chips(player.total_bet)}"
                else:
                    detail = f"本轮 {format_chips(player.street_bet)}"
                draw_text(
                    surface,
                    fonts,
                    f"筹码 {format_chips(player.stack)} · {detail}",
                    (rect.x + 46, rect.y + 29),
                    10,
                    GOLD_LIGHT if not player.folded else MUTED,
                )

            # 手牌（摊牌时只亮出未弃牌玩家，弃牌玩家的底牌必须保密）
            if player.in_hand and player.hole_cards:
                reveal = player.is_human or (showdown and not player.folded)
                if not (hand.complete and player.folded):
                    for card_index, card in enumerate(player.hole_cards[:2]):
                        card_rect = pygame.Rect(rect.x + 9 + card_index * 44, rect.y + 44, 40, 56)
                        draw_card(
                            surface,
                            fonts,
                            card_rect,
                            card if reveal else None,
                            face_down=not reveal,
                            dim=player.folded,
                            highlight=is_winner,
                        )

            status = self._seat_status(player)
            status_color = GOLD if is_current else (GREEN if is_winner else MUTED)
            if player.is_busted:
                status_color = DIM
            draw_text(
                surface,
                fonts,
                status,
                (rect.right - 10, rect.bottom - 9),
                10,
                status_color,
                bold=is_current or is_winner,
                anchor="midright",
            )

            self._draw_badges(surface, fonts, rect, player.seat, dealer)

        self._draw_bets(surface, fonts, positions)

    def _seat_status(self, player) -> str:
        hand = self.session.hand
        if hand is None:
            return ""
        if player.is_busted:
            return "OUT"
        if player.folded:
            return "已弃牌"
        if hand.complete and hand.result and hand.result.showdown:
            return hand.result.hand_names.get(player.seat, player.last_action or "")
        if hand.current_player and hand.current_player.seat == player.seat and not hand.complete:
            return "思考中…" if not player.is_human else "轮到你行动"
        if player.all_in:
            return "全下"
        text = player.last_action or ("在局" if player.in_hand else "")
        return text[:14]

    def _draw_badges(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        rect: pygame.Rect,
        seat: int,
        dealer: int,
    ) -> None:
        if seat == dealer:
            pygame.draw.circle(surface, (243, 243, 232), (rect.right - 17, rect.y + 17), 10)
            draw_text(
                surface,
                fonts,
                "D",
                (rect.right - 17, rect.y + 17),
                11,
                (20, 26, 22),
                bold=True,
                anchor="center",
            )
        hand = self.session.hand
        if hand is None:
            return
        tag = ""
        color = GOLD
        if seat == hand.sb_seat:
            tag = "SB"
        if seat == hand.bb_seat:
            tag = "BB"
            color = (230, 132, 74)
        if tag:
            tag_rect = pygame.Rect(rect.right - 60, rect.y + 8, 30, 18)
            pygame.draw.rect(surface, (39, 58, 42), tag_rect, border_radius=6)
            pygame.draw.rect(surface, color, tag_rect, width=1, border_radius=6)
            draw_text(
                surface,
                fonts,
                tag,
                tag_rect.center,
                9,
                color,
                bold=True,
                anchor="center",
            )

    def _draw_bets(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        positions: list[tuple[int, int]],
    ) -> None:
        hand = self.session.hand
        if hand is None or hand.complete:
            return
        for player, (sx, sy) in zip(self.session.players, positions):
            if player.street_bet <= 0:
                continue
            bx = int(sx + (TABLE_CENTER[0] - sx) * 0.34)
            by = int(sy + (TABLE_CENTER[1] - sy) * 0.34)
            draw_chip(surface, fonts, (bx, by), 9, player.street_bet, show_amount=False)
            label = format_chips(player.street_bet)
            text_size = 10
            tw = fonts.get(text_size, True).size(label)[0]
            pill = pygame.Rect(bx + 12, by - 10, tw + 14, 20)
            pygame.draw.rect(surface, (8, 25, 21), pill, border_radius=7)
            pygame.draw.rect(surface, (67, 94, 76), pill, width=1, border_radius=7)
            draw_text(
                surface,
                fonts,
                label,
                pill.center,
                text_size,
                WHITE,
                bold=True,
                anchor="center",
            )

    def _draw_center(self, surface: pygame.Surface, fonts: FontBook) -> None:
        hand = self.session.hand
        if hand is None:
            return
        card_w, card_h, gap = 66, 92, 10
        total = card_w * 5 + gap * 4
        start_x = (CANVAS_W - total) // 2
        y = 224
        for index in range(5):
            rect = pygame.Rect(start_x + index * (card_w + gap), y, card_w, card_h)
            if index < len(hand.community):
                draw_card(surface, fonts, rect, hand.community[index])
            else:
                pygame.draw.rect(surface, (13, 75, 54), rect, border_radius=8)
                pygame.draw.rect(surface, (44, 109, 81), rect, width=1, border_radius=8)
                draw_text(
                    surface,
                    fonts,
                    "·",
                    rect.center,
                    18,
                    (54, 122, 92),
                    anchor="center",
                )

        # 底池
        pot = hand.pot_size
        pot_rect = pygame.Rect(540, 330, 200, 38)
        pygame.draw.rect(surface, (7, 35, 27), pot_rect, border_radius=19)
        pygame.draw.rect(surface, (56, 97, 74), pot_rect, width=1, border_radius=19)
        draw_chip(surface, fonts, (pot_rect.x + 22, pot_rect.centery), 13, max(1, pot), show_amount=False)
        draw_text(
            surface,
            fonts,
            f"底池 {format_chips(pot)}",
            (pot_rect.x + 42, pot_rect.centery),
            17,
            GOLD_LIGHT,
            bold=True,
            anchor="midleft",
        )
        if hand.complete and hand.result:
            draw_text(
                surface,
                fonts,
                "本手已结束",
                (pot_rect.right + 12, pot_rect.centery),
                11,
                MUTED,
                anchor="midleft",
            )

        phase = STREET_NAMES.get(hand.street, "")
        if hand.complete:
            phase = "摊牌" if hand.result and hand.result.showdown else "本手结束"
            detail = "等待下一手"
        else:
            detail = f"当前下注 {format_chips(hand.current_bet)}"
        draw_text(
            surface,
            fonts,
            f"{phase}  ·  {detail}",
            (CANVAS_W // 2, 382),
            12,
            TEXT_SOFT,
            anchor="center",
        )

        logs = hand.log[-2:]
        for index, line in enumerate(logs):
            draw_text(
                surface,
                fonts,
                line,
                (CANVAS_W // 2, 405 + index * 19),
                11,
                MUTED if index == 0 else DIM,
                anchor="center",
            )

    # ------------------------------------------------------------------ 控制面板
    def _sync_human_controls(self) -> None:
        hand = self.session.hand
        human_turn = self.session.is_human_turn() and hand is not None and not hand.complete
        if not human_turn:
            for button in (
                self.btn_fold,
                self.btn_call,
                self.btn_minus,
                self.btn_plus,
                self.btn_raise,
                self.btn_allin,
                self.btn_half_pot,
                self.btn_pot,
                self.btn_min_raise,
                self.btn_max_raise,
            ):
                button.enabled = False
            return

        assert hand is not None
        legal = hand.legal_actions()
        player = self.session.human
        key = (
            self.session.hand_number,
            int(hand.street),
            player.street_bet,
            hand.current_bet,
            len(hand.log),
        )
        if key != self._raise_turn_key:
            self.raise_to = legal.min_raise_to if legal.can_raise else legal.max_raise_to
            self._raise_turn_key = key
        if legal.can_raise:
            self.raise_to = max(legal.min_raise_to, min(self.raise_to, legal.max_raise_to))
        else:
            self.raise_to = min(self.raise_to, legal.max_raise_to)

        self.btn_fold.enabled = legal.can_fold
        self.btn_call.enabled = legal.can_check or legal.can_call
        if legal.can_check:
            self.btn_call.label = "过牌"
        elif legal.call_amount >= player.stack and hand.to_call > player.stack:
            self.btn_call.label = "全下跟注"
        else:
            self.btn_call.label = f"跟注 {format_chips(legal.call_amount)}"
        self.btn_minus.enabled = legal.can_raise
        self.btn_plus.enabled = legal.can_raise
        self.btn_raise.enabled = legal.can_raise
        self.btn_allin.enabled = legal.can_all_in
        self.btn_half_pot.enabled = legal.can_raise
        self.btn_pot.enabled = legal.can_raise
        self.btn_min_raise.enabled = legal.can_raise
        self.btn_max_raise.enabled = legal.can_raise

    def _draw_controls(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        mouse_pos: tuple[int, int],
    ) -> None:
        panel = pygame.Rect(28, 610, 1224, 164)
        pygame.draw.rect(surface, (0, 0, 0), panel.move(0, 3), border_radius=18)
        pygame.draw.rect(surface, (12, 35, 30), panel, border_radius=18)
        pygame.draw.rect(surface, (48, 78, 63), panel, width=1, border_radius=18)
        pygame.draw.line(surface, (43, 70, 57), (310, 624), (310, 758), 1)

        hand = self.session.hand
        if hand is None:
            return
        if hand.complete:
            self._draw_result_controls(surface, fonts, mouse_pos)
            return

        player = self.session.current_player
        if player is None:
            title, subtitle = "等待中", "牌局状态同步中"
        elif player.is_human:
            amount = hand.to_call
            title, subtitle = (
                "轮到你行动",
                "可以过牌" if amount == 0 else f"跟注需要 {format_chips(amount)}",
            )
        else:
            dots = "." * (1 + int(self._now * 2) % 3)
            title = f"{player.name} 思考中{dots}"
            subtitle = f"底池 {format_chips(hand.pot_size)} · 筹码 {format_chips(player.stack)}"

        draw_text(surface, fonts, title, (52, 625), 19, GOLD_LIGHT if player and player.is_human else TEXT, bold=True)
        draw_text(surface, fonts, subtitle, (52, 652), 12, MUTED)
        draw_text(
            surface,
            fonts,
            f"你的筹码 {format_chips(self.session.human.stack)}  ·  大盲 {format_chips(self.session.big_blind)}",
            (52, 678),
            12,
            TEXT_SOFT,
        )
        draw_text(surface, fonts, "P / ESC 暂停", (52, 720), 10, DIM)

        self.btn_fold.draw(surface, fonts, mouse_pos)
        self.btn_call.draw(surface, fonts, mouse_pos)
        self.btn_minus.draw(surface, fonts, mouse_pos)
        self.btn_plus.draw(surface, fonts, mouse_pos)
        self.btn_raise.draw(surface, fonts, mouse_pos)
        self.btn_allin.draw(surface, fonts, mouse_pos)

        legal = self._legal_human()
        amount_rect = pygame.Rect(706, 642, 100, 52)
        pygame.draw.rect(surface, (8, 26, 22), amount_rect, border_radius=10)
        pygame.draw.rect(
            surface,
            (66, 94, 77) if legal and legal.can_raise else (36, 52, 44),
            amount_rect,
            width=1,
            border_radius=10,
        )
        draw_text(surface, fonts, "加注到", (amount_rect.centerx, amount_rect.y + 7), 9, DIM, anchor="midtop")
        amount_color = GOLD_LIGHT if legal and legal.can_raise else DIM
        amount_label = format_chips(self.raise_to) if legal and legal.can_raise else "—"
        draw_text(
            surface,
            fonts,
            amount_label,
            (amount_rect.centerx, amount_rect.y + 29),
            16,
            amount_color,
            bold=True,
            anchor="midtop",
        )

        for button in (
            self.btn_half_pot,
            self.btn_pot,
            self.btn_min_raise,
            self.btn_max_raise,
        ):
            button.draw(surface, fonts, mouse_pos)

        if legal and legal.can_raise:
            hint = "点击 +/− 或快捷按钮调整；R 加注，A 全下"
        elif legal and legal.can_all_in:
            hint = "当前只能短码全下或跟注"
        else:
            hint = "等待其他玩家行动"
        draw_text(surface, fonts, hint, (656, 744), 10, DIM)

    def _draw_result_controls(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        mouse_pos: tuple[int, int],
    ) -> None:
        hand = self.session.hand
        assert hand is not None and hand.result is not None
        result = hand.result
        winners = result.payouts
        winner_parts = [
            f"{self.session.players[seat].name} +{format_chips(amount)}"
            for seat, amount in sorted(winners.items(), key=lambda item: -item[1])
        ]
        draw_text(surface, fonts, "本手结束", (52, 624), 19, GOLD_LIGHT, bold=True)
        draw_text(
            surface,
            fonts,
            "摊牌" if result.showdown else result.reason,
            (52, 651),
            12,
            MUTED,
        )
        draw_text(
            surface,
            fonts,
            "赢得底池：" + "  ·  ".join(winner_parts),
            (52, 676),
            15,
            TEXT,
            bold=True,
        )
        if result.showdown:
            details = []
            for player in self.session.players:
                if player.seat in result.hand_names:
                    details.append(f"{player.name} {result.hand_names[player.seat]}")
            draw_text(surface, fonts, "  |  ".join(details[:2]), (52, 701), 11, TEXT_SOFT)
            if len(details) > 2:
                draw_text(surface, fonts, "  |  ".join(details[2:4]), (52, 718), 11, TEXT_SOFT)
        else:
            draw_text(
                surface,
                fonts,
                f"底池 {format_chips(result.total_pot)} · 下一手继续",
                (52, 703),
                11,
                TEXT_SOFT,
            )
        draw_text(surface, fonts, "Enter 下一手  ·  P 暂停", (52, 742), 10, DIM)
        self.btn_next.draw(surface, fonts, mouse_pos)

    # ------------------------------------------------------------------ 覆盖层
    def _draw_pause_overlay(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        mouse_pos: tuple[int, int],
    ) -> None:
        shade = pygame.Surface((CANVAS_W, CANVAS_H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 165))
        surface.blit(shade, (0, 0))
        panel = pygame.Rect(360, 245, 560, 285)
        rounded_panel(surface, panel, color=(14, 42, 36), border=(74, 103, 84), radius=22)
        draw_text(surface, fonts, "已暂停", (640, 282), 31, GOLD_LIGHT, bold=True, anchor="center")
        draw_text(
            surface,
            fonts,
            "牌局和盲注计时都已暂停。",
            (640, 330),
            14,
            TEXT_SOFT,
            anchor="center",
        )
        draw_text(
            surface,
            fonts,
            "Esc / P / Enter 继续",
            (640, 354),
            11,
            MUTED,
            anchor="center",
        )
        self.btn_resume.draw(surface, fonts, mouse_pos)
        self.btn_pause_menu.draw(surface, fonts, mouse_pos)
        self.btn_pause_quit.draw(surface, fonts, mouse_pos)
        draw_text(
            surface,
            fonts,
            f"第 {self.session.hand_number} 手 · 底池 {format_chips(self.session.hand.pot_size if self.session.hand else 0)}",
            (640, 510),
            11,
            DIM,
            anchor="center",
        )

    def _draw_gameover_overlay(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        mouse_pos: tuple[int, int],
    ) -> None:
        shade = pygame.Surface((CANVAS_W, CANVAS_H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 185))
        surface.blit(shade, (0, 0))
        panel = pygame.Rect(330, 185, 620, 410)
        rounded_panel(surface, panel, color=(13, 39, 33), border=(78, 108, 87), radius=24)
        draw_text(
            surface,
            fonts,
            self.session.game_over_title or "牌局结束",
            (640, 235),
            34,
            GOLD_LIGHT,
            bold=True,
            anchor="center",
        )
        draw_text(
            surface,
            fonts,
            self.session.game_over_reason,
            (640, 280),
            14,
            TEXT_SOFT,
            anchor="center",
        )
        human = self.session.human
        alive = [p.name for p in self.session.players if p.stack > 0]
        stats = [
            ("最终筹码", format_chips(human.stack)),
            ("已打手数", f"{self.session.hand_number} 手"),
            ("剩余玩家", "、".join(alive) if alive else "无"),
        ]
        for index, (label, value) in enumerate(stats):
            y = 330 + index * 40
            draw_text(surface, fonts, label, (440, y), 14, MUTED, anchor="midleft")
            draw_text(surface, fonts, value, (840, y), 16, TEXT, bold=True, anchor="midright")
        pygame.draw.line(surface, (65, 92, 76), (420, 462), (860, 462), 1)
        self.btn_restart.draw(surface, fonts, mouse_pos)
        self.btn_gameover_menu.draw(surface, fonts, mouse_pos)
        draw_text(
            surface,
            fonts,
            "Enter 再来一局  ·  Esc 返回主菜单",
            (640, 574),
            10,
            DIM,
            anchor="center",
        )
