"""生成项目图标（可重复执行）。

用法：
    python tools/make_icon.py

输出 assets/icon.png（256x256，窗口图标）和 assets/icon.ico（多尺寸，exe 图标）。
图标完全由几何图形绘制，不依赖任何外部素材。
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SCALE = 4
SIZE = 512 * SCALE


def s(value: float) -> int:
    return int(round(value * SCALE))


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # 深绿色圆角底 + 金色描边
    margin = s(34)
    draw.rounded_rectangle(
        (margin, margin, SIZE - margin, SIZE - margin),
        radius=s(98),
        fill=(10, 33, 27, 255),
        outline=(201, 162, 94, 255),
        width=s(11),
    )
    # 内部细线，增加层次
    inset = s(58)
    draw.rounded_rectangle(
        (inset, inset, SIZE - inset, SIZE - inset),
        radius=s(78),
        outline=(67, 104, 83, 255),
        width=s(3),
    )

    # 扑克筹码外环
    center = (SIZE // 2, SIZE // 2)
    outer = s(168)
    draw.ellipse(
        (center[0] - outer, center[1] - outer, center[0] + outer, center[1] + outer),
        fill=(201, 162, 94, 255),
    )
    inner = s(148)
    draw.ellipse(
        (center[0] - inner, center[1] - inner, center[0] + inner, center[1] + inner),
        fill=(16, 55, 44, 255),
    )
    ring = s(128)
    draw.ellipse(
        (center[0] - ring, center[1] - ring, center[0] + ring, center[1] + ring),
        outline=(86, 130, 101, 255),
        width=s(4),
    )
    # 筹码边缘的八个缺口
    for index in range(8):
        angle = math.radians(index * 45 + 22.5)
        cx = center[0] + int(math.cos(angle) * outer)
        cy = center[1] + int(math.sin(angle) * outer)
        radius = s(18)
        draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            fill=(16, 55, 44, 255),
        )

    # 大黑桃（几何绘制，避免字体缺字）
    cream = (244, 219, 163, 255)
    spade_cx = center[0]
    top = center[1] - s(118)
    lobe_y = center[1] + s(36)
    lobe_r = s(58)
    left_lobe = (spade_cx - s(58), lobe_y)
    right_lobe = (spade_cx + s(58), lobe_y)
    draw.polygon(
        [
            (spade_cx - s(108), lobe_y + s(2)),
            (spade_cx + s(108), lobe_y + s(2)),
            (spade_cx, top),
        ],
        fill=cream,
    )
    for cx, cy in (left_lobe, right_lobe):
        draw.ellipse(
            (cx - lobe_r, cy - lobe_r, cx + lobe_r, cy + lobe_r),
            fill=cream,
        )
    draw.polygon(
        [
            (spade_cx - s(26), lobe_y + s(24)),
            (spade_cx + s(26), lobe_y + s(24)),
            (spade_cx + s(42), center[1] + s(130)),
            (spade_cx, center[1] + s(151)),
            (spade_cx - s(42), center[1] + s(130)),
        ],
        fill=cream,
    )

    icon = image.resize((512, 512), Image.LANCZOS)
    icon.save(ASSETS / "icon.png")
    icon.save(
        ASSETS / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("saved", ASSETS / "icon.png")
    print("saved", ASSETS / "icon.ico")


if __name__ == "__main__":
    main()
