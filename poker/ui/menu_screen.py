"""开局配置界面。"""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pygame

from ..config import APP_NAME, APP_VERSION, GameSettings
from .theme import (
    DIM,
    GOLD,
    GOLD_DARK,
    GOLD_LIGHT,
    GREEN,
    MUTED,
    PANEL,
    PANEL_2,
    PANEL_BORDER,
    RED,
    TEXT,
    TEXT_SOFT,
    FontBook,
    draw_suit_mark,
    draw_text,
    glow_rect,
    rounded_panel,
)
from .widgets import Button, SegmentedControl, Stepper, Toggle, draw_background

if TYPE_CHECKING:
    from .app import App


CANVAS_W = 1280
CANVAS_H = 800


class MenuScreen:
    def __init__(self, app: "App", settings: GameSettings | None = None) -> None:
        self.app = app
        self.settings = settings or GameSettings()
        # 初始大盲始终跟随小盲，避免两个输入框出现不一致。
        self.settings.big_blind = self.settings.small_blind * 2
        self._error = ""
        self._valid = True

        self.start_button = Button(
            pygame.Rect(490, 716, 300, 56),
            "开始游戏",
            self._start,
            style="primary",
            font_size=23,
            shortcut="ENTER",
        )
        self.quit_button = Button(
            pygame.Rect(1150, 24, 92, 36),
            "退出",
            self.app.quit,
            style="ghost",
            font_size=14,
        )

        x_left = 110
        x_right = 650
        row_x = x_left + 30
        row_w = 460
        self.stepper_stack = Stepper(
            pygame.Rect(row_x, 214, row_w, 56),
            "初始筹码",
            lambda: f"{self.settings.starting_stack:,}",
            lambda: self._change_stack(-100),
            lambda: self._change_stack(100),
            hint="所有玩家相同初始筹码 · 点击数字输入",
            on_submit=self._set_stack,
        )
        self.stepper_ai = Stepper(
            pygame.Rect(row_x, 292, row_w, 56),
            "电脑玩家",
            lambda: f"{self.settings.ai_players} 名",
            lambda: self._change_ai(-1),
            lambda: self._change_ai(1),
            hint="总座位 2-8 人",
        )
        self.stepper_sb = Stepper(
            pygame.Rect(row_x, 370, row_w, 56),
            "小盲注",
            lambda: f"{self.settings.small_blind:,}",
            lambda: self._change_sb(-5),
            lambda: self._change_sb(5),
            hint="点击数字输入",
            on_submit=self._set_sb,
        )
        self.stepper_bb = Stepper(
            pygame.Rect(row_x, 448, row_w, 56),
            "大盲注",
            lambda: f"{self.settings.big_blind:,}",
            lambda: None,
            lambda: None,
            hint="自动 = 小盲 × 2",
            show_buttons=False,
        )

        self.toggle_blind = Toggle(
            pygame.Rect(1108, 155, 54, 28),
            self.settings.enable_blind_increase,
            self._toggle_blind,
            label="启用",
        )
        self.seg_mode = SegmentedControl(
            pygame.Rect(x_right + 170, 208, 320, 40),
            [("按时间", "time"), ("按手数", "hands"), ("两者", "both")],
            self.settings.blind_mode,
            self._set_mode,
            enabled=self.settings.enable_blind_increase,
        )
        self.stepper_minutes = Stepper(
            pygame.Rect(x_right + 30, 262, 460, 54),
            "时间间隔",
            lambda: f"{self.settings.minutes_per_level} 分钟",
            lambda: self._change_minutes(-1),
            lambda: self._change_minutes(1),
            enabled=self.settings.enable_blind_increase
            and self.settings.blind_mode in ("time", "both"),
        )
        self.stepper_hands = Stepper(
            pygame.Rect(x_right + 30, 324, 460, 54),
            "手数间隔",
            lambda: f"{self.settings.hands_per_level} 手",
            lambda: self._change_hands(-5),
            lambda: self._change_hands(5),
            enabled=self.settings.enable_blind_increase
            and self.settings.blind_mode in ("hands", "both"),
        )
        self.seg_increase = SegmentedControl(
            pygame.Rect(x_right + 170, 392, 320, 40),
            [("倍率", "multiply"), ("固定增量", "add")],
            self.settings.increase_kind,
            self._set_increase_kind,
            enabled=self.settings.enable_blind_increase,
        )
        self.stepper_multiplier = Stepper(
            pygame.Rect(x_right + 30, 450, 460, 54),
            "升盲倍率",
            lambda: f"{self.settings.blind_multiplier:.2f}×",
            lambda: self._change_multiplier(-0.25),
            lambda: self._change_multiplier(0.25),
            enabled=self.settings.enable_blind_increase
            and self.settings.increase_kind == "multiply",
        )
        self.stepper_add_sb = Stepper(
            pygame.Rect(x_right + 30, 450, 460, 54),
            "小盲增量",
            lambda: f"+{self.settings.add_small_blind}",
            lambda: self._change_add_sb(-5),
            lambda: self._change_add_sb(5),
            enabled=self.settings.enable_blind_increase
            and self.settings.increase_kind == "add",
        )
        self.stepper_add_bb = Stepper(
            pygame.Rect(x_right + 30, 506, 460, 54),
            "大盲增量",
            lambda: f"+{self.settings.add_big_blind}",
            lambda: self._change_add_bb(-5),
            lambda: self._change_add_bb(5),
            enabled=self.settings.enable_blind_increase
            and self.settings.increase_kind == "add",
        )
        self._refresh_enabled()

    # ------------------------------------------------------------------ 修改配置
    def _change_stack(self, delta: int) -> None:
        self.settings.starting_stack = max(100, min(100000, self.settings.starting_stack + delta))

    def _set_stack(self, value: int) -> None:
        self.settings.starting_stack = max(100, min(100000, int(value)))

    def _change_ai(self, delta: int) -> None:
        self.settings.ai_players = max(1, min(7, self.settings.ai_players + delta))

    def _change_sb(self, delta: int) -> None:
        self._set_sb(self.settings.small_blind + delta)

    def _set_sb(self, value: int) -> None:
        value = max(5, min(1000, int(value)))
        self.settings.small_blind = value
        self.settings.big_blind = value * 2

    def _toggle_blind(self, value: bool) -> None:
        self.settings.enable_blind_increase = value
        self._refresh_enabled()

    def _set_mode(self, value: str) -> None:
        self.settings.blind_mode = value  # type: ignore[assignment]
        self.seg_mode.selected = value
        self._refresh_enabled()

    def _set_increase_kind(self, value: str) -> None:
        self.settings.increase_kind = value  # type: ignore[assignment]
        self.seg_increase.selected = value
        self._refresh_enabled()

    def _change_minutes(self, delta: int) -> None:
        self.settings.minutes_per_level = max(1, min(120, self.settings.minutes_per_level + delta))

    def _change_hands(self, delta: int) -> None:
        self.settings.hands_per_level = max(5, min(200, self.settings.hands_per_level + delta))

    def _change_multiplier(self, delta: float) -> None:
        self.settings.blind_multiplier = round(
            max(1.25, min(10.0, self.settings.blind_multiplier + delta)), 2
        )

    def _change_add_sb(self, delta: int) -> None:
        self.settings.add_small_blind = max(5, min(500, self.settings.add_small_blind + delta))

    def _change_add_bb(self, delta: int) -> None:
        self.settings.add_big_blind = max(5, min(1000, self.settings.add_big_blind + delta))

    def _refresh_enabled(self) -> None:
        enabled = self.settings.enable_blind_increase
        self.seg_mode.enabled = enabled
        self.toggle_blind.value = enabled
        self.stepper_minutes.enabled = enabled and self.settings.blind_mode in ("time", "both")
        self.stepper_hands.enabled = enabled and self.settings.blind_mode in ("hands", "both")
        self.seg_increase.enabled = enabled
        self.stepper_multiplier.enabled = enabled and self.settings.increase_kind == "multiply"
        self.stepper_add_sb.enabled = enabled and self.settings.increase_kind == "add"
        self.stepper_add_bb.enabled = enabled and self.settings.increase_kind == "add"

    # ------------------------------------------------------------------ 校验与开始
    def _validate(self) -> bool:
        try:
            self.settings.validate()
        except ValueError as exc:
            self._error = str(exc)
            self._valid = False
            return False
        self._error = ""
        self._valid = True
        return True

    def _start(self) -> None:
        self.settings.big_blind = self.settings.small_blind * 2
        if not self._validate():
            return
        # 复制一份，防止后续界面修改影响正在运行的游戏。
        settings = replace(self.settings, ai=replace(self.settings.ai))
        self.app.start_game(settings)

    # ------------------------------------------------------------------ 事件
    def update(self, dt: float) -> None:
        """菜单没有动画状态，保留统一屏幕接口。"""

    def handle_event(self, event: pygame.event.Event, mouse_pos: tuple[int, int]) -> None:
        # 手动输入优先：编辑期间的 Enter/Esc/数字键不能被菜单快捷键抢走。
        for editor in (self.stepper_stack, self.stepper_sb):
            if editor.editing and editor.handle_event(event, mouse_pos):
                return

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._start()
                return
            if event.key == pygame.K_ESCAPE:
                self.app.quit()
                return

        if self.quit_button.handle_event(event, mouse_pos):
            return
        if self.start_button.handle_event(event, mouse_pos):
            return

        for component in (
            self.stepper_stack,
            self.stepper_ai,
            self.stepper_sb,
            self.toggle_blind,
            self.seg_mode,
            self.stepper_minutes,
            self.stepper_hands,
            self.seg_increase,
            self.stepper_multiplier,
            self.stepper_add_sb,
            self.stepper_add_bb,
        ):
            if component.handle_event(event, mouse_pos):
                self._refresh_enabled()
                return

    # ------------------------------------------------------------------ 绘制
    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse_pos: tuple[int, int]) -> None:
        self._validate()
        self.start_button.enabled = self._valid
        draw_background(surface, fonts)
        self._draw_header(surface, fonts)
        self._draw_panels(surface, fonts, mouse_pos)
        self._draw_footer(surface, fonts, mouse_pos)

        # 抬起鼠标的瞬间需要重绘按钮状态；Pygame 的按钮在下一帧显示即可。
        self.start_button.draw(surface, fonts, mouse_pos)
        self.quit_button.draw(surface, fonts, mouse_pos)

    def _draw_header(self, surface: pygame.Surface, fonts: FontBook) -> None:
        draw_suit_mark(surface, fonts, "♠", (520, 56), 30, (41, 83, 65), 160)
        draw_suit_mark(surface, fonts, "♥", (760, 56), 30, (94, 48, 42), 160)
        draw_text(
            surface,
            fonts,
            APP_NAME,
            (CANVAS_W // 2, 48),
            50,
            GOLD_LIGHT,
            bold=True,
            anchor="center",
        )
        draw_text(
            surface,
            fonts,
            "TEXAS HOLD'EM  ·  SINGLE PLAYER PRACTICE",
            (CANVAS_W // 2, 92),
            13,
            MUTED,
            anchor="center",
        )
        pygame.draw.line(surface, (58, 88, 72), (470, 112), (810, 112), 1)
        pygame.draw.circle(surface, GOLD, (640, 112), 3)

    def _draw_panels(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        mouse_pos: tuple[int, int],
    ) -> None:
        left = pygame.Rect(110, 130, 520, 530)
        right = pygame.Rect(650, 130, 520, 530)
        rounded_panel(surface, left, color=PANEL, border=(48, 80, 64), radius=20)
        rounded_panel(surface, right, color=PANEL, border=(48, 80, 64), radius=20)

        draw_text(surface, fonts, "牌桌设置", (left.x + 30, left.y + 24), 25, TEXT, bold=True)
        draw_text(
            surface,
            fonts,
            "TABLE SETUP",
            (left.right - 30, left.y + 34),
            11,
            DIM,
            anchor="midright",
        )
        pygame.draw.line(
            surface, (49, 79, 64), (left.x + 30, left.y + 66), (left.right - 30, left.y + 66)
        )

        draw_text(surface, fonts, "盲注升级", (right.x + 30, right.y + 24), 25, TEXT, bold=True)
        self.toggle_blind.label = "启用"
        self.toggle_blind.draw(surface, fonts, mouse_pos)
        pygame.draw.line(
            surface, (49, 79, 64), (right.x + 30, right.y + 66), (right.right - 30, right.y + 66)
        )

        self.stepper_stack.draw(surface, fonts, mouse_pos)
        self.stepper_ai.draw(surface, fonts, mouse_pos)
        self.stepper_sb.draw(surface, fonts, mouse_pos)
        self.stepper_bb.draw(surface, fonts, mouse_pos)

        note_y = left.bottom - 86
        pygame.draw.line(
            surface, (42, 69, 57), (left.x + 30, note_y - 12), (left.right - 30, note_y - 12)
        )
        draw_text(
            surface,
            fonts,
            "所有玩家使用相同初始筹码；电脑出局后不会重新买入。",
            (left.x + 30, note_y),
            13,
            MUTED,
        )
        draw_text(
            surface,
            fonts,
            "无限注德州扑克 · 2-8 人 · 盲注升级可选",
            (left.x + 30, note_y + 26),
            13,
            (114, 139, 125),
        )

        enabled = self.settings.enable_blind_increase
        draw_text(
            surface,
            fonts,
            "触发方式",
            (right.x + 30, 228),
            15,
            TEXT_SOFT if enabled else DIM,
            anchor="midleft",
        )
        self.seg_mode.draw(surface, fonts, mouse_pos)
        self.stepper_minutes.draw(surface, fonts, mouse_pos)
        self.stepper_hands.draw(surface, fonts, mouse_pos)

        draw_text(
            surface,
            fonts,
            "升盲方式",
            (right.x + 30, 412),
            15,
            TEXT_SOFT if enabled else DIM,
            anchor="midleft",
        )
        self.seg_increase.draw(surface, fonts, mouse_pos)
        if self.settings.increase_kind == "multiply":
            self.stepper_multiplier.draw(surface, fonts, mouse_pos)
        else:
            self.stepper_add_sb.draw(surface, fonts, mouse_pos)
            self.stepper_add_bb.draw(surface, fonts, mouse_pos)

        preview_y = right.bottom - 84
        pygame.draw.line(
            surface, (42, 69, 57), (right.x + 30, preview_y - 18), (right.right - 30, preview_y - 18)
        )
        if enabled:
            ns, nb = self._preview_blinds()
            draw_text(
                surface,
                fonts,
                f"下一级预览：{self.settings.small_blind}/{self.settings.big_blind} → {ns}/{nb}",
                (right.x + 30, preview_y),
                14,
                GOLD_LIGHT,
            )
            draw_text(
                surface,
                fonts,
                "升级只在两手牌之间生效，不会打断当前手牌。",
                (right.x + 30, preview_y + 24),
                12,
                MUTED,
            )
        else:
            draw_text(
                surface,
                fonts,
                "当前：固定盲注，不自动升级。",
                (right.x + 30, preview_y),
                14,
                MUTED,
            )
            draw_text(
                surface,
                fonts,
                "打开右侧开关后，可按时间或手数提升盲注。",
                (right.x + 30, preview_y + 24),
                12,
                DIM,
            )

    def _preview_blinds(self) -> tuple[int, int]:
        sb = self.settings.small_blind
        bb = self.settings.big_blind
        if self.settings.increase_kind == "multiply":
            ns = max(sb + 1, int(round(sb * self.settings.blind_multiplier)))
            nb = max(ns, int(round(bb * self.settings.blind_multiplier)))
        else:
            ns = sb + self.settings.add_small_blind
            nb = max(ns, bb + self.settings.add_big_blind)
        return ns, nb

    def _draw_footer(
        self,
        surface: pygame.Surface,
        fonts: FontBook,
        mouse_pos: tuple[int, int],
    ) -> None:
        if self._error:
            draw_text(
                surface,
                fonts,
                self._error,
                (CANVAS_W // 2, 697),
                13,
                (236, 122, 110),
                anchor="center",
            )
        elif not self._valid:
            draw_text(
                surface,
                fonts,
                "请调整配置后再开始。",
                (CANVAS_W // 2, 697),
                13,
                (236, 122, 110),
                anchor="center",
            )

        draw_text(
            surface,
            fonts,
            f"v{APP_VERSION}  ·  纯单机  ·  无需联网",
            (32, CANVAS_H - 18),
            11,
            (82, 101, 89),
        )
        draw_text(
            surface,
            fonts,
            "点击数字可直接输入  ·  Enter 开始  ·  Esc 退出",
            (CANVAS_W - 32, CANVAS_H - 18),
            11,
            (82, 101, 89),
            anchor="bottomright",
        )
