"""界面主题、字体与通用绘制工具。"""
from __future__ import annotations

import os
from pathlib import Path

import pygame

from ..cards import Card, RANK_LABELS, SUITS
from ..resources import asset_path, resource_path


# --------------------------------------------------------------------------- 颜色
BG_TOP = (9, 35, 30)
BG_BOTTOM = (3, 14, 13)
FELT = (20, 101, 72)
FELT_LIGHT = (27, 122, 87)
FELT_DARK = (9, 57, 41)
WOOD = (62, 38, 24)
WOOD_LIGHT = (112, 73, 42)
GOLD = (223, 184, 95)
GOLD_LIGHT = (248, 218, 142)
GOLD_DARK = (145, 109, 42)
TEXT = (241, 246, 238)
TEXT_SOFT = (202, 217, 205)
MUTED = (143, 164, 151)
DIM = (91, 110, 100)
PANEL = (14, 43, 37)
PANEL_2 = (19, 55, 47)
PANEL_BORDER = (57, 93, 74)
BLACK_CARD = (27, 31, 30)
RED = (205, 65, 58)
GREEN = (72, 190, 127)
BLUE = (77, 143, 214)
ORANGE = (230, 144, 62)
PURPLE = (154, 107, 214)
WHITE = (255, 255, 255)
BLACK = (18, 22, 20)
SHADOW = (0, 0, 0)


# --------------------------------------------------------------------------- 字体
class FontBook:
    """优先使用 Windows 中文字体；也支持 assets/fonts 下自带字体。"""

    def __init__(self) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.regular_path, self.bold_path = self._locate_fonts()
        self._cache: dict[tuple[int, bool], pygame.font.Font] = {}

    @staticmethod
    def _locate_fonts() -> tuple[str | None, str | None]:
        bundled = [
            resource_path("assets", "fonts", "NotoSansSC-Regular.otf"),
            resource_path("assets", "fonts", "NotoSansSC-Regular.ttf"),
            resource_path("assets", "fonts", "SourceHanSansCN-Regular.otf"),
        ]
        bundled_bold = [
            resource_path("assets", "fonts", "NotoSansSC-Bold.otf"),
            resource_path("assets", "fonts", "SourceHanSansCN-Bold.otf"),
        ]
        for path in bundled:
            if path.exists():
                bold = next((p for p in bundled_bold if p.exists()), path)
                return str(path), str(bold)

        windir = os.environ.get("WINDIR", r"C:\Windows")
        font_dir = Path(windir) / "Fonts"
        candidates = [
            ("msyh.ttc", "msyhbd.ttc"),
            ("msyhbd.ttc", "msyhbd.ttc"),
            ("simhei.ttf", "simhei.ttf"),
            ("Deng.ttf", "Dengb.ttf"),
            ("simsun.ttc", "simsun.ttc"),
        ]
        for regular, bold in candidates:
            regular_path = font_dir / regular
            if regular_path.exists():
                bold_path = font_dir / bold
                return str(regular_path), str(bold_path if bold_path.exists() else regular_path)

        matched = pygame.font.match_font(
            "microsoftyahei,simhei,notosanscjk,arialunicode,dejavusans"
        )
        return matched, matched

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (int(size), bold)
        if key not in self._cache:
            path = self.bold_path if bold else self.regular_path
            if path:
                font = pygame.font.Font(path, int(size))
            else:
                font = pygame.font.SysFont("arial", int(size), bold=bold)
            self._cache[key] = font
        return self._cache[key]


def text_surface(
    fonts: FontBook,
    text: str,
    size: int,
    color: tuple[int, int, int],
    bold: bool = False,
) -> pygame.Surface:
    return fonts.get(size, bold).render(str(text), True, color)


def draw_text(
    surface: pygame.Surface,
    fonts: FontBook,
    text: str,
    pos: tuple[int, int],
    size: int,
    color: tuple[int, int, int] = TEXT,
    *,
    bold: bool = False,
    anchor: str = "topleft",
) -> pygame.Rect:
    image = text_surface(fonts, text, size, color, bold)
    rect = image.get_rect()
    setattr(rect, anchor, pos)
    surface.blit(image, rect)
    return rect


def wrap_text(
    fonts: FontBook,
    text: str,
    size: int,
    color: tuple[int, int, int],
    max_width: int,
    *,
    bold: bool = False,
    line_gap: int = 5,
) -> list[pygame.Surface]:
    """简单的中英文按字符换行，用于说明文字。"""
    font = fonts.get(size, bold)
    lines: list[str] = []
    current = ""
    for char in text:
        if char == "\n":
            lines.append(current)
            current = ""
            continue
        trial = current + char
        if current and font.size(trial)[0] > max_width:
            lines.append(current)
            current = char
        else:
            current = trial
    if current:
        lines.append(current)
    return [font.render(line, True, color) for line in lines]


# --------------------------------------------------------------------------- 背景
def vertical_gradient(
    size: tuple[int, int],
    top: tuple[int, int, int],
    bottom: tuple[int, int, int],
) -> pygame.Surface:
    width, height = size
    surf = pygame.Surface(size)
    for y in range(height):
        t = y / max(1, height - 1)
        color = (
            int(top[0] + (bottom[0] - top[0]) * t),
            int(top[1] + (bottom[1] - top[1]) * t),
            int(top[2] + (bottom[2] - top[2]) * t),
        )
        pygame.draw.line(surf, color, (0, y), (width, y))
    return surf


def rounded_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    color: tuple[int, int, int] = PANEL,
    border: tuple[int, int, int] = PANEL_BORDER,
    radius: int = 18,
    width: int = 1,
    shadow: bool = True,
) -> None:
    if shadow:
        shadow_surf = pygame.Surface((rect.width + 16, rect.height + 18), pygame.SRCALPHA)
        pygame.draw.rect(
            shadow_surf,
            (0, 0, 0, 80),
            pygame.Rect(8, 10, rect.width, rect.height),
            border_radius=radius,
        )
        surface.blit(shadow_surf, (rect.x - 8, rect.y - 8))
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    if width:
        pygame.draw.rect(surface, border, rect, width=width, border_radius=radius)


def glow_rect(
    surface: pygame.Surface,
    rect: pygame.Rect,
    color: tuple[int, int, int],
    spread: int = 6,
    radius: int = 16,
    alpha: int = 100,
) -> None:
    layer = pygame.Surface((rect.width + spread * 2, rect.height + spread * 2), pygame.SRCALPHA)
    pygame.draw.rect(
        layer,
        (*color, alpha),
        pygame.Rect(0, 0, layer.get_width(), layer.get_height()),
        border_radius=radius + spread,
    )
    surface.blit(layer, (rect.x - spread, rect.y - spread))


# --------------------------------------------------------------------------- 牌与筹码
def draw_suit_shape(
    surface: pygame.Surface,
    suit: int | str,
    center: tuple[int, int],
    size: int,
    color: tuple[int, int, int],
) -> None:
    """用矢量图形绘制花色。

    不依赖字体是否包含 ♠♥♦♣，打包到任何 Windows 环境都能稳定显示。
    """
    if isinstance(suit, str):
        suit = SUITS.index(suit) if suit in SUITS else 0
    suit = int(suit) % 4
    cx, cy = center
    s = float(size)
    if s <= 0:
        return

    def pt(x: float, y: float) -> tuple[int, int]:
        return (int(round(cx + x * s)), int(round(cy + y * s)))

    if suit == 2:  # ♦
        pygame.draw.polygon(
            surface,
            color,
            [pt(0, -0.50), pt(0.36, 0), pt(0, 0.50), pt(-0.36, 0)],
        )
        return

    if suit == 1:  # ♥
        pygame.draw.polygon(
            surface,
            color,
            [pt(-0.49, -0.11), pt(0.49, -0.11), pt(0, 0.47)],
        )
        radius = max(1, int(round(s * 0.26)))
        pygame.draw.circle(surface, color, pt(-0.23, -0.14), radius)
        pygame.draw.circle(surface, color, pt(0.23, -0.14), radius)
        return

    if suit == 0:  # ♠ 尖顶、宽肩、长柄，和圆头三叶的梅花拉开差异
        pygame.draw.polygon(
            surface,
            color,
            [pt(0, -0.54), pt(0.48, 0.04), pt(-0.48, 0.04)],
        )
        radius = max(1, int(round(s * 0.24)))
        pygame.draw.circle(surface, color, pt(-0.23, 0.06), radius)
        pygame.draw.circle(surface, color, pt(0.23, 0.06), radius)
        pygame.draw.polygon(
            surface,
            color,
            [pt(-0.075, 0.04), pt(0.075, 0.04), pt(0.17, 0.48), pt(-0.17, 0.48)],
        )
        return

    # ♣ 三个明显的圆瓣 + 窄柄；顶部是圆的，不能用尖顶。
    radius = max(1, int(round(s * 0.20)))
    pygame.draw.circle(surface, color, pt(0, -0.28), radius)
    pygame.draw.circle(surface, color, pt(-0.29, 0.03), radius)
    pygame.draw.circle(surface, color, pt(0.29, 0.03), radius)
    pygame.draw.polygon(
        surface,
        color,
        [pt(-0.065, 0.06), pt(0.065, 0.06), pt(0.16, 0.48), pt(-0.16, 0.48)],
    )


def draw_card(
    surface: pygame.Surface,
    fonts: FontBook,
    rect: pygame.Rect,
    card: Card | None = None,
    *,
    face_down: bool = False,
    dim: bool = False,
    highlight: bool = False,
) -> None:
    radius = max(4, rect.height // 14)
    shadow = rect.move(0, 3)
    pygame.draw.rect(surface, (0, 0, 0, 80), shadow, border_radius=radius)

    if face_down or card is None:
        pygame.draw.rect(surface, (35, 55, 76), rect, border_radius=radius)
        pygame.draw.rect(surface, GOLD_DARK, rect, width=2, border_radius=radius)
        inner = rect.inflate(-8, -8)
        pygame.draw.rect(surface, (24, 38, 56), inner, border_radius=max(2, radius - 2))
        step = max(7, rect.width // 5)
        line_color = (69, 95, 116)
        for x in range(inner.left - inner.height, inner.right, step):
            pygame.draw.line(
                surface,
                line_color,
                (max(inner.left, x), inner.bottom),
                (min(inner.right, x + inner.height), inner.top),
                1,
            )
        pygame.draw.rect(surface, GOLD_DARK, inner, width=1, border_radius=max(2, radius - 2))
        return

    pygame.draw.rect(surface, (248, 247, 241), rect, border_radius=radius)
    border = GOLD if highlight else (198, 201, 190)
    pygame.draw.rect(surface, border, rect, width=3 if highlight else 1, border_radius=radius)
    color = RED if card.is_red else BLACK_CARD

    if rect.height >= 70:
        rank_size = max(14, int(rect.height * 0.26))
        suit_size = max(12, int(rect.height * 0.20))
        draw_text(
            surface,
            fonts,
            RANK_LABELS[card.rank],
            (rect.x + 7, rect.y + 4),
            rank_size,
            color,
            bold=True,
        )
        draw_suit_shape(
            surface,
            card.suit,
            (rect.x + 15, rect.y + rank_size + suit_size // 2 + 7),
            suit_size,
            color,
        )
        # 中间偏右的大花色，避免和左上角的点数重叠。
        draw_suit_shape(
            surface,
            card.suit,
            (rect.right - rect.width // 3, rect.centery + 9),
            max(22, int(rect.height * 0.42)),
            color,
        )
    else:
        # 座位上的手牌尺寸较小：点数放左上，花色放大到牌面中下部。
        rank_size = max(14, int(rect.height * 0.33))
        draw_text(
            surface,
            fonts,
            RANK_LABELS[card.rank],
            (rect.x + 4, rect.y + 1),
            rank_size,
            color,
            bold=True,
        )
        suit_size = max(14, int(rect.height * 0.36))
        draw_suit_shape(
            surface,
            card.suit,
            (rect.centerx + 1, rect.bottom - suit_size // 2 - 3),
            suit_size,
            color,
        )

    if dim:
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        overlay.fill((8, 15, 13, 150))
        surface.blit(overlay, rect.topleft)


def chip_color(amount: int) -> tuple[int, int, int]:
    if amount >= 1000:
        return PURPLE
    if amount >= 200:
        return (50, 50, 56)
    if amount >= 50:
        return BLUE
    if amount >= 10:
        return RED
    return (218, 218, 210)


def draw_chip(
    surface: pygame.Surface,
    fonts: FontBook,
    center: tuple[int, int],
    radius: int,
    amount: int,
    *,
    show_amount: bool = True,
) -> None:
    color = chip_color(int(amount))
    pygame.draw.circle(surface, (15, 18, 17), (center[0], center[1] + 2), radius + 1)
    pygame.draw.circle(surface, color, center, radius)
    pygame.draw.circle(surface, (245, 244, 232), center, radius, max(1, radius // 8))
    inner = max(2, radius - max(3, radius // 4))
    pygame.draw.circle(surface, color, center, inner)
    if show_amount:
        label = f"{int(amount)}"
        size = max(9, int(radius * 0.78))
        if len(label) > 3:
            size = max(8, int(radius * 0.58))
        draw_text(
            surface,
            fonts,
            label,
            center,
            size,
            WHITE,
            bold=True,
            anchor="center",
        )


def format_chips(amount: int) -> str:
    return f"{amount:,}"


def draw_suit_mark(
    surface: pygame.Surface,
    fonts: FontBook,
    suit: str,
    pos: tuple[int, int],
    size: int,
    color: tuple[int, int, int],
    alpha: int = 255,
) -> None:
    if alpha >= 255:
        draw_suit_shape(surface, suit, pos, size, color)
        return
    layer = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
    draw_suit_shape(layer, suit, (size, size), size, color)
    layer.set_alpha(alpha)
    surface.blit(layer, layer.get_rect(center=pos))


def game_icon_path() -> Path:
    return asset_path("icon.ico")
