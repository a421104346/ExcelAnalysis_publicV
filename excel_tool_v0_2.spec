# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller build spec file for version 0.2 release.
Usage: pyinstaller excel_tool_v0_2.spec
"""
import os
import importlib
from PyInstaller.utils.hooks import copy_metadata

block_cipher = None

streamlit_pkg = importlib.import_module("streamlit")
streamlit_dir = os.path.dirname(streamlit_pkg.__file__)

PROJECT_ROOT = os.path.abspath(".")
APP_NAME = "WorkRecordsTool_v0_2"

metadata_packages = [
    "streamlit", "altair", "pandas", "numpy", "plotly",
    "pyarrow", "pydeck", "Pillow", "packaging", "importlib-metadata",
]
extra_datas = []
for pkg in metadata_packages:
    try:
        extra_datas += copy_metadata(pkg)
    except Exception:
        pass

a = Analysis(
    ["launcher.py"],
    pathex=[PROJECT_ROOT],
    binaries=[],
    datas=[
        ("app.py", "."),
        ("config.py", "."),
        ("pages", "pages"),
        ("utils", "utils"),
        (".streamlit", ".streamlit"),
        (os.path.join(streamlit_dir, "static"), os.path.join("streamlit", "static")),
        (os.path.join(streamlit_dir, "runtime"), os.path.join("streamlit", "runtime")),
    ]
    + extra_datas
    + (
        [("env.example", ".")]
        if os.path.exists(os.path.join(PROJECT_ROOT, "env.example"))
        else []
    )
    + (
        [(".env", ".")]
        if os.path.exists(os.path.join(PROJECT_ROOT, ".env"))
        else []
    ),
    hiddenimports=[
        "streamlit",
        "streamlit.web.cli",
        "streamlit.web.bootstrap",
        "streamlit.web.server",
        "streamlit.runtime",
        "streamlit.runtime.scriptrunner",
        "streamlit.runtime.scriptrunner.magic_funcs",
        "streamlit.runtime.caching",
        "streamlit.runtime.legacy_caching",
        "streamlit.components.v1",
        "streamlit.delta_generator",
        "streamlit.commands.page_config",
        "pandas",
        "pandas._libs.tslibs.base",
        "numpy",
        "openpyxl",
        "xlrd",
        "plotly",
        "plotly.express",
        "plotly.graph_objects",
        "plotly.io",
        "dotenv",
        "altair",
        "altair.vegalite.v5",
        "pyarrow",
        "PIL",
        "PIL._tkinter_finder",
        "pydeck",
        "tornado",
        "tornado.web",
        "tornado.websocket",
        "tornado.ioloop",
        "packaging",
        "packaging.version",
        "packaging.specifiers",
        "packaging.requirements",
        "importlib_metadata",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "IPython",
        "jupyter",
        "notebook",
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
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=APP_NAME,
)
