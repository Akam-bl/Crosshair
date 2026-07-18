# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['crosshair_overlay.py'],
    pathex=[],
    binaries=[],
    datas=[('crosshair_config.json', '.')],
    hiddenimports=['PyQt5', 'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'ctypes', 'json', 'dataclasses'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'numpy', 'pandas'],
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
    name='CrosshairOverlay',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version_info.txt',
    uac_admin=True,
    icon=['C:\\Users\\petro\\OneDrive\\Рабочий стол\\Клавиатура на отдыхе\\crosshair_project\\crosshair.ico'],
)
