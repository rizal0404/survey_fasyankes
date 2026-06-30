# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

block_cipher = None

# PyInstaller does not set __file__ for spec; use SPEC provided by PyInstaller.
base = Path(SPEC).parent
driver_bin = base / "drivers" / "chromedriver.exe"

extra_datas = []
extra_binaries = []
extra_hiddenimports = []

if driver_bin.exists():
    # Bundle chromedriver if you place it under drivers/chromedriver.exe
    extra_datas.append((str(driver_bin), "drivers"))

# Collect all numpy files (data, binaries, hidden imports)
numpy_datas, numpy_binaries, numpy_hiddenimports = collect_all('numpy')
extra_datas += numpy_datas
extra_binaries += numpy_binaries
extra_hiddenimports += numpy_hiddenimports

# Collect all pandas files
pandas_datas, pandas_binaries, pandas_hiddenimports = collect_all('pandas')
extra_datas += pandas_datas
extra_binaries += pandas_binaries
extra_hiddenimports += pandas_hiddenimports

# Include local automation modules that are imported lazily by engine.
automation_hiddenimports = collect_submodules('automation')
extra_hiddenimports += automation_hiddenimports

datas = [(str(base / ".env.example"), ".")] + extra_datas
binaries = extra_binaries
hidden_imports = extra_hiddenimports + collect_submodules('numpy') + collect_submodules('pandas')

a = Analysis(
    ["ui/app.py"],
    pathex=[str(base)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SurveyFasyankes",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="SurveyFasyankes",
)
