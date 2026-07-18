# -*- mode: python ; coding: utf-8 -*-

import sys
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Путь к проекту
PROJECT_PATH = os.path.dirname(os.path.abspath(__file__))

# Собираем все необходимые модули PyQt5
pyqt5_modules = collect_submodules('PyQt5')

# Дополнительные бинарные файлы PyQt5
binaries = []
datas = []

# Добавляем платформы Qt
if sys.platform == 'win32':
    qt_platform_path = os.path.join(sys.prefix, 'Lib', 'site-packages', 'PyQt5', 'Qt5', 'plugins', 'platforms')
    if os.path.exists(qt_platform_path):
        binaries.append((os.path.join(qt_platform_path, 'qwindows.dll'), 'platforms'))

a = Analysis(
    ['crosshair_overlay.py'],
    pathex=[PROJECT_PATH],
    binaries=binaries,
    datas=[
        ('crosshair_config.json', '.'),
        ('crosshair.ico', '.'),
    ],
    hiddenimports=[
        'PyQt5',
        'PyQt5.QtCore',
        'PyQt5.QtGui',
        'PyQt5.QtWidgets',
        'PyQt5.sip',
        'json',
        'ctypes',
        'dataclasses',
    ] + pyqt5_modules,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'numpy',
        'pandas',
        'scipy',
        'IPython',
        'jupyter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='CrosshairOverlay',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Без консоли
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='crosshair.ico',  # Иконка приложения
)