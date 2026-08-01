# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

project_root = Path(SPEC).resolve().parent.parent

analysis = Analysis(
    [str(project_root / "poker_equity_assistant.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[],
    hiddenimports=["PIL.ImageQt"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tensorflow",
        "fastapi",
        "uvicorn",
        "pymongo",
        "tesserocr",
        "matplotlib",
        "pandas",
    ],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="DeeperMindEquityAssistant",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(project_root / "poker" / "icon.ico"),
)
collect = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="DeeperMindEquityAssistant",
)
