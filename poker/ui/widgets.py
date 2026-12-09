"""可复用的 Pygame 控件。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pygame

from .theme import (
    BG_BOTTOM,
    BG_TOP,
    DIM,
    GOLD,
    GOLD_DARK,
    GOLD_LIGHT,
    MUTED,
    PANEL,
    PANEL_2,
    PANEL_BORDER,
    RED,
    TEXT,
    TEXT_SOFT,
    WHITE,
    FontBook,
    draw_suit_shape,
    draw_text,
    rounded_panel,
)


def _blend(
    color: tuple[int, int, int],
    other: tuple[int, int, int],
    amount: float,
) -> tuple[int, int, int]:
    return (
        int(color[0] + (other[0] - color[0]) * amount),
        int(color[1] + (other[1] - color[1]) * amount),
        int(color[2] + (other[2] - color[2]) * amount),
    )


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    on_click: Callable[[], None] | None = None
    style: str = "secondary"
    font_size: int = 20
    enabled: bool = True
    visible: bool = True
    pressed: bool = False
    shortcut: str = ""
    _hover: bool = False
    _last_click: bool = False

    def contains(self, pos: tuple[int, int]) -> bool:
        return self.visible and self.rect.collidepoint(pos)

    def handle_event(self, event: pygame.event.Event, pos: tuple[int, int]) -> bool:
        if not self.visible or not self.enabled:
            self.pressed = False
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(pos):
                self.pressed = True
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was_pressed = self.pressed
            self.pressed = False
            if was_pressed and self.rect.collidepoint(pos):
                if self.on_click:
                    self.on_click()
                return True
        elif event.type == pygame.MOUSEMOTION:
            self._hover = self.rect.collidepoint(pos)
        return False

    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse_pos: tuple[int, int]) -> None:
        if not self.visible:
            return
        hovered = self.rect.collidepoint(mouse_pos) and self.enabled
        self._hover = hovered
        base = {
            "primary": GOLD,
            "secondary": PANEL_2,
            "danger": (91, 36, 35),
            "ghost": PANEL,
            "gold_outline": (31, 61, 50),
            "dark": (10, 28, 24),
        }.get(self.style, PANEL_2)

        if not self.enabled:
            fill = _blend(base, PANEL, 0.62)
            text_color = DIM
            border = _blend(PANEL_BORDER, PANEL, 0.5)
        else:
            fill = _blend(base, WHITE, 0.10) if hovered else base
            if self.pressed:
                fill = _blend(fill, (0, 0, 0), 0.14)
            if self.style == "primary":
                text_color = (35, 31, 18)
                border = GOLD_LIGHT
            elif self.style == "danger":
                text_color = (255, 217, 209)
                border = (139, 65, 58)
            else:
                text_color = TEXT
                border = GOLD_DARK if self.style == "gold_outline" else PANEL_BORDER

        shadow = self.rect.move(0, 3)
        pygame.draw.rect(surface, (0, 0, 0), shadow, border_radius=12)
        pygame.draw.rect(surface, fill, self.rect, border_radius=12)
        pygame.draw.rect(surface, border, self.rect, width=1, border_radius=12)
        draw_text(
            surface,
            fonts,
            self.label,
            self.rect.center,
            self.font_size,
            text_color,
            bold=self.style == "primary",
            anchor="center",
        )
        if self.shortcut and self.enabled:
            draw_text(
                surface,
                fonts,
                self.shortcut,
                (self.rect.right - 8, self.rect.y + 4),
                10,
                _blend(text_color, fill, 0.35),
                anchor="topright",
            )


@dataclass
class Stepper:
    """一行“标签 + 数值 + -/+”控件。"""

    rect: pygame.Rect
    label: str
    value_provider: Callable[[], str]
    on_minus: Callable[[], None]
    on_plus: Callable[[], None]
    enabled: bool = True
    font_size: int = 18
    hint: str = ""
    on_submit: Callable[[int], None] | None = None
    show_buttons: bool = True
    editing: bool = False
    buffer: str = ""
    _fresh_edit: bool = True
    _minus_rect: pygame.Rect = field(init=False)
    _plus_rect: pygame.Rect = field(init=False)
    _value_rect: pygame.Rect = field(init=False)

    def __post_init__(self) -> None:
        button = 40
        if self.show_buttons:
            self._minus_rect = pygame.Rect(self.rect.right - 198, self.rect.y + 8, button, button)
            self._plus_rect = pygame.Rect(self.rect.right - 48, self.rect.y + 8, button, button)
            self._value_rect = pygame.Rect(self._minus_rect.right + 6, self.rect.y + 7, 100, 42)
        else:
            self._minus_rect = pygame.Rect(0, 0, 0, 0)
            self._plus_rect = pygame.Rect(0, 0, 0, 0)
            self._value_rect = pygame.Rect(self.rect.right - 172, self.rect.y + 7, 142, 42)

    @property
    def editable(self) -> bool:
        return self.on_submit is not None

    def _current_digits(self) -> str:
        return "".join(ch for ch in self.value_provider() if ch.isdigit())

    def begin_edit(self) -> None:
        if not self.editable or not self.enabled:
            return
        self.editing = True
        self.buffer = self._current_digits()
        self._fresh_edit = True

    def cancel_edit(self) -> None:
        self.editing = False
        self.buffer = ""
        self._fresh_edit = True

    def commit_edit(self) -> None:
        if not self.editing:
            return
        digits = "".join(ch for ch in self.buffer if ch.isdigit())
        self.editing = False
        self.buffer = ""
        self._fresh_edit = True
        if not digits:
            return
        try:
            value = int(digits)
        except ValueError:
            return
        if self.on_submit is not None:
            self.on_submit(value)

    def handle_event(self, event: pygame.event.Event, pos: tuple[int, int]) -> bool:
        if not self.enabled:
            return False

        if self.editing:
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_TAB):
                    self.commit_edit()
                    return True
                if event.key == pygame.K_ESCAPE:
                    self.cancel_edit()
                    return True
                if event.key == pygame.K_BACKSPACE:
                    self._fresh_edit = False
                    self.buffer = self.buffer[:-1]
                    return True
                char = getattr(event, "unicode", "")
                if char.isdigit() and len(self.buffer) < 9:
                    if self._fresh_edit:
                        self.buffer = char
                        self._fresh_edit = False
                    else:
                        self.buffer += char
                    return True
                # 编辑时吞掉其他按键，避免 Enter/Esc 之外的快捷键误触。
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self._value_rect.collidepoint(pos):
                    return True
                self.commit_edit()
                return False
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                return True
            return False

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.editable and self._value_rect.collidepoint(pos):
                self.begin_edit()
                return True
            if self.show_buttons and self._minus_rect.collidepoint(pos):
                self.on_minus()
                return True
            if self.show_buttons and self._plus_rect.collidepoint(pos):
                self.on_plus()
                return True
        return False

    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse_pos: tuple[int, int]) -> None:
        color = TEXT if self.enabled else DIM
        label_color = TEXT_SOFT if self.enabled else DIM
        draw_text(
            surface,
            fonts,
            self.label,
            (self.rect.x, self.rect.centery),
            self.font_size,
            label_color,
            anchor="midleft",
        )
        if self.hint:
            draw_text(
                surface,
                fonts,
                self.hint,
                (self.rect.x, self.rect.centery + 24),
                12,
                DIM,
                anchor="midleft",
            )

        value_rect = self._value_rect
        pygame.draw.rect(
            surface,
            (14, 41, 33) if self.editing else (10, 31, 26),
            value_rect,
            border_radius=9,
        )
        pygame.draw.rect(
            surface,
            GOLD_LIGHT if self.editing else PANEL_BORDER,
            value_rect,
            width=2 if self.editing else 1,
            border_radius=9,
        )
        if self.editing:
            shown = self.buffer if self.buffer else "输入"
            text_color = GOLD_LIGHT if self.buffer else MUTED
        else:
            shown = self.value_provider()
            text_color = color
        draw_text(
            surface,
            fonts,
            shown,
            value_rect.center,
            17,
            text_color,
            bold=True,
            anchor="center",
        )

        if self.show_buttons:
            for rect, label in ((self._minus_rect, "−"), (self._plus_rect, "+")):
                hover = rect.collidepoint(mouse_pos) and self.enabled
                fill = _blend(PANEL_2, WHITE, 0.12) if hover else (13, 45, 37)
                if not self.enabled:
                    fill = (13, 30, 27)
                pygame.draw.rect(surface, fill, rect, border_radius=9)
                pygame.draw.rect(
                    surface,
                    PANEL_BORDER if self.enabled else (45, 58, 53),
                    rect,
                    width=1,
                    border_radius=9,
                )
                draw_text(
                    surface,
                    fonts,
                    label,
                    rect.center,
                    24,
                    color if self.enabled else DIM,
                    bold=True,
                    anchor="center",
                )


@dataclass
class SegmentedControl:
    rect: pygame.Rect
    options: list[tuple[str, str]]
    selected: str
    on_change: Callable[[str], None]
    enabled: bool = True
    font_size: int = 15

    def option_rect(self, index: int) -> pygame.Rect:
        width = self.rect.width // len(self.options)
        return pygame.Rect(
            self.rect.x + index * width,
            self.rect.y,
            width if index < len(self.options) - 1 else self.rect.width - width * (len(self.options) - 1),
            self.rect.height,
        )

    def handle_event(self, event: pygame.event.Event, pos: tuple[int, int]) -> bool:
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for index, (_, value) in enumerate(self.options):
                if self.option_rect(index).collidepoint(pos):
                    self.on_change(value)
                    return True
        return False

    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse_pos: tuple[int, int]) -> None:
        pygame.draw.rect(surface, (9, 30, 25), self.rect, border_radius=10)
        pygame.draw.rect(surface, PANEL_BORDER, self.rect, width=1, border_radius=10)
        for index, (label, value) in enumerate(self.options):
            rect = self.option_rect(index).inflate(-4, -4)
            is_selected = value == self.selected
            hover = rect.collidepoint(mouse_pos) and self.enabled and not is_selected
            if not self.enabled:
                fill = (21, 43, 35) if is_selected else (14, 31, 27)
            elif is_selected:
                fill = GOLD
            elif hover:
                fill = (25, 62, 52)
            else:
                fill = None
            if fill:
                pygame.draw.rect(surface, fill, rect, border_radius=7)
            if not self.enabled:
                color = MUTED if is_selected else DIM
            else:
                color = (34, 30, 18) if is_selected else TEXT_SOFT
            draw_text(
                surface,
                fonts,
                label,
                rect.center,
                self.font_size,
                color,
                bold=is_selected,
                anchor="center",
            )


@dataclass
class Toggle:
    rect: pygame.Rect
    value: bool
    on_change: Callable[[bool], None]
    label: str = ""
    enabled: bool = True

    def handle_event(self, event: pygame.event.Event, pos: tuple[int, int]) -> bool:
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.rect.collidepoint(pos) or (
                self.label and pygame.Rect(self.rect.x - 150, self.rect.y, 150, self.rect.height).collidepoint(pos)
            ):
                self.value = not self.value
                self.on_change(self.value)
                return True
        return False

    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse_pos: tuple[int, int]) -> None:
        if self.label:
            draw_text(
                surface,
                fonts,
                self.label,
                (self.rect.x - 14, self.rect.centery),
                15,
                TEXT_SOFT if self.enabled else DIM,
                anchor="midright",
            )
        track = self.rect
        pygame.draw.rect(
            surface,
            GOLD if self.value else (46, 64, 57),
            track,
            border_radius=track.height // 2,
        )
        knob_radius = track.height // 2 - 4
        knob_x = track.right - track.height // 2 if self.value else track.left + track.height // 2
        pygame.draw.circle(surface, WHITE, (knob_x, track.centery), knob_radius)
        if not self.enabled:
            pygame.draw.rect(surface, DIM, track, width=1, border_radius=track.height // 2)


@dataclass
class Toast:
    text: str
    expires_at: float
    color: tuple[int, int, int] = GOLD_LIGHT

    def alive(self, now: float) -> bool:
        return now < self.expires_at


def draw_background(surface: pygame.Surface, fonts: FontBook) -> None:
    """深色渐变 + 淡花色水印，预渲染一次后由屏幕缓存。"""
    if not hasattr(draw_background, "_cache"):
        bg = pygame.Surface(surface.get_size())
        for y in range(surface.get_height()):
            t = y / max(1, surface.get_height() - 1)
            color = (
                int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t),
                int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t),
                int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t),
            )
            pygame.draw.line(bg, color, (0, y), (surface.get_width(), y))
        for suit, pos, tint in (
            ("♠", (130, 710), (28, 65, 52)),
            ("♥", (1180, 660), (50, 35, 33)),
            ("♣", (1120, 120), (28, 65, 52)),
            ("♦", (180, 120), (50, 35, 33)),
        ):
            layer = pygame.Surface((190, 190), pygame.SRCALPHA)
            draw_suit_shape(layer, suit, (95, 95), 120, tint)
            layer.set_alpha(55)
            bg.blit(layer, (pos[0] - 95, pos[1] - 95))
        draw_background._cache = bg  # type: ignore[attr-defined]
    surface.blit(draw_background._cache, (0, 0))  # type: ignore[attr-defined]


__all__ = [
    "Button",
    "Stepper",
    "SegmentedControl",
    "Toggle",
    "Toast",
    "draw_background",
    "rounded_panel",
]
