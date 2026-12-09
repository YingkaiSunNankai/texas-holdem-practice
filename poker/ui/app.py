"""应用窗口、逻辑分辨率缩放和主循环。"""
from __future__ import annotations

import time
from typing import Any

import pygame

from ..config import APP_NAME, APP_VERSION, GameSettings
from ..resources import asset_path
from .game_screen import GameScreen
from .menu_screen import MenuScreen
from .theme import FontBook


CANVAS_SIZE = (1280, 800)
MIN_WINDOW = (960, 600)


class App:
    """固定 1280x800 逻辑画布，按窗口尺寸等比缩放并留黑边。"""

    def __init__(
        self,
        *,
        window_size: tuple[int, int] | None = None,
        headless: bool = False,
    ) -> None:
        pygame.init()
        pygame.key.set_repeat(280, 45)
        self.headless = headless
        self.running = True
        self.clock = pygame.time.Clock()
        self.display = self._create_window(window_size)
        self.canvas = pygame.Surface(CANVAS_SIZE).convert()
        self.fonts = FontBook()
        self._set_caption()
        self._set_icon()
        self.last_settings: GameSettings | None = None
        self.screen: Any = MenuScreen(self)
        self._last_active = time.monotonic()

    # ------------------------------------------------------------------ 窗口
    @staticmethod
    def _default_window_size() -> tuple[int, int]:
        try:
            info = pygame.display.Info()
            width = max(MIN_WINDOW[0], min(1280, int(info.current_w * 0.86)))
            height = int(width * 5 / 8)
            if height > int(info.current_h * 0.86):
                height = int(info.current_h * 0.86)
                width = int(height * 8 / 5)
            return max(MIN_WINDOW[0], width), max(MIN_WINDOW[1], height)
        except Exception:
            return 1200, 750

    def _create_window(self, window_size: tuple[int, int] | None) -> pygame.Surface:
        width, height = window_size or self._default_window_size()
        width = max(MIN_WINDOW[0], int(width))
        height = max(MIN_WINDOW[1], int(height))
        return pygame.display.set_mode((width, height), pygame.RESIZABLE)

    def _set_caption(self) -> None:
        pygame.display.set_caption(f"{APP_NAME}  v{APP_VERSION}")

    def _set_icon(self) -> None:
        for name in ("icon.png", "icon.bmp"):
            path = asset_path(name)
            if path.exists():
                try:
                    pygame.display.set_icon(pygame.image.load(str(path)))
                    return
                except pygame.error:
                    pass

    # ------------------------------------------------------------------ 坐标
    def _scale(self) -> tuple[float, int, int]:
        win_w, win_h = self.display.get_size()
        scale = min(win_w / CANVAS_SIZE[0], win_h / CANVAS_SIZE[1])
        dest_w = int(CANVAS_SIZE[0] * scale)
        dest_h = int(CANVAS_SIZE[1] * scale)
        return scale, (win_w - dest_w) // 2, (win_h - dest_h) // 2

    def to_canvas(self, pos: tuple[int, int]) -> tuple[int, int]:
        scale, offset_x, offset_y = self._scale()
        if scale <= 0:
            return (0, 0)
        return (
            int((pos[0] - offset_x) / scale),
            int((pos[1] - offset_y) / scale),
        )

    def _map_event(self, event: pygame.event.Event) -> pygame.event.Event:
        if event.type not in (
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
            pygame.MOUSEMOTION,
        ):
            return event
        pos = getattr(event, "pos", None)
        if pos is None:
            return event
        data = event.dict.copy()
        data["pos"] = self.to_canvas(pos)
        return pygame.event.Event(event.type, data)

    # ------------------------------------------------------------------ 画面切换
    def start_game(self, settings: GameSettings) -> None:
        self.last_settings = settings
        self.screen = GameScreen(self, settings)
        pygame.event.clear(pygame.MOUSEBUTTONDOWN)
        pygame.event.clear(pygame.MOUSEBUTTONUP)

    def show_menu(self, settings: GameSettings | None = None) -> None:
        if settings is not None:
            self.last_settings = settings
        self.screen = MenuScreen(self, settings or self.last_settings)
        pygame.event.clear(pygame.MOUSEBUTTONDOWN)
        pygame.event.clear(pygame.MOUSEBUTTONUP)

    def quit(self) -> None:
        self.running = False

    # ------------------------------------------------------------------ 主循环
    def _handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.quit()
            return
        if event.type == pygame.VIDEORESIZE:
            self.display = pygame.display.set_mode(
                (max(MIN_WINDOW[0], event.w), max(MIN_WINDOW[1], event.h)),
                pygame.RESIZABLE,
            )
            return
        if event.type == pygame.WINDOWFOCUSLOST:
            callback = getattr(self.screen, "on_focus_lost", None)
            if callback is not None:
                callback()
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            # 简单全屏切换；Esc 仍由界面处理。
            if self.display.get_flags() & pygame.FULLSCREEN:
                self.display = pygame.display.set_mode(MIN_WINDOW, pygame.RESIZABLE)
            else:
                self.display = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            return

        mapped = self._map_event(event)
        mouse_pos = self.to_canvas(pygame.mouse.get_pos())
        old_screen = self.screen
        self.screen.handle_event(mapped, mouse_pos)
        if self.screen is not old_screen:
            pygame.event.clear(pygame.MOUSEBUTTONDOWN)
            pygame.event.clear(pygame.MOUSEBUTTONUP)

    def _present(self) -> None:
        win_w, win_h = self.display.get_size()
        scale, offset_x, offset_y = self._scale()
        dest_w = int(CANVAS_SIZE[0] * scale)
        dest_h = int(CANVAS_SIZE[1] * scale)
        if (win_w, win_h) != (CANVAS_SIZE[0], CANVAS_SIZE[1]):
            self.display.fill((0, 0, 0))
            scaled = pygame.transform.smoothscale(self.canvas, (dest_w, dest_h))
            self.display.blit(scaled, (offset_x, offset_y))
        else:
            self.display.blit(self.canvas, (0, 0))
        pygame.display.flip()

    def run(self) -> None:
        try:
            while self.running:
                dt = min(0.1, self.clock.tick(60) / 1000.0)
                for event in pygame.event.get():
                    if not self.running:
                        break
                    self._handle_event(event)
                if not self.running:
                    break
                mouse_pos = self.to_canvas(pygame.mouse.get_pos())
                self.screen.update(dt)
                self.screen.draw(self.canvas, self.fonts, mouse_pos)
                self._present()
        finally:
            pygame.quit()
