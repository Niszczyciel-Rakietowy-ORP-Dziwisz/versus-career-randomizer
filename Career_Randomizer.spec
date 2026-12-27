# -*- mode: python ; coding: utf-8 -*-

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files


project_dir = Path(SPECPATH).resolve()
icon_path = project_dir / "icons" / "Career_Randomizer.ico"

datas = collect_data_files("customtkinter")
datas.extend(
    (str(path), "icons")
    for path in (project_dir / "icons").glob("*.png")
)
datas.append((str(icon_path), "icons"))
datas.extend(
    (str(path), "fallens_gallery")
    for path in (project_dir / "fallens_gallery").glob("*.png")
)

a = Analysis(
    [str(project_dir / "versus_randomizer_gui_new.py")],
    pathex=[str(project_dir)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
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
    [],
    exclude_binaries=True,
    name="Vermintide2CareerRandomizer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_path) if os.name == "nt" else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Vermintide2CareerRandomizer",
)
