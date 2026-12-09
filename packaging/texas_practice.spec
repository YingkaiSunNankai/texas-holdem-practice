# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 单文件打包配置。

在项目根目录执行：
    python -m PyInstaller packaging/texas_practice.spec --noconfirm --clean

说明：
* onefile：最终只生成 dist/德州练习.exe；
* console=False：GUI 程序不弹控制台窗口；
* collect_all("pygame")：把 pygame 的字体、SDL 动态库、子模块等内部资源全部收集；
* assets -> assets：运行时的图标等资源通过 poker.resources.resource_path 读取。
"""
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

project_root = Path(SPECPATH).resolve().parent
assets_dir = project_root / "assets"
icon_file = assets_dir / "icon.ico"

if not assets_dir.is_dir():
    raise SystemExit(f"资源目录不存在：{assets_dir}")
if not icon_file.is_file():
    raise SystemExit(f"exe 图标不存在：{icon_file}（运行 python tools/make_icon.py 生成）")

pygame_datas, pygame_binaries, pygame_hiddenimports = collect_all("pygame")

datas = [(str(assets_dir), "assets"), *pygame_datas]
binaries = pygame_binaries
hiddenimports = pygame_hiddenimports

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="德州练习",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_file),
)
