# -*- mode: python ; coding: utf-8 -*-
#
# UPX is deliberately OFF. Compressing a PyInstaller executable with UPX is
# the single biggest cause of antivirus false positives, and a friend whose
# Defender deletes the file on download will never run it. The exe is a few
# MB larger without it. That is a good trade.

from PyInstaller.utils.hooks import collect_all

datas = [('cyberping.ico', '.')]
binaries = []
# Arabic needs no extra library: i18n.py does the line breaking itself and
# Windows handles the joining and the right-to-left order.
hiddenimports = []
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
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
    name='CyberPing',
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
    uac_admin=True,
    icon='cyberping.ico',
    version='version.txt',
)
