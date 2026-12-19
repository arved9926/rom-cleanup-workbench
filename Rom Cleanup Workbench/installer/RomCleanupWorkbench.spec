# PyInstaller: RomCleanupWorkbench.exe, the window of Rom Cleanup Workbench for Windows (Merkliste 114).
# A folder with the exe, Python, tkinter and Pillow; no console window. The terminal version is not in it.
# Built by build_windows.ps1: python -m PyInstaller installer\RomCleanupWorkbench.spec
import sys
from pathlib import Path

program = Path(SPECPATH).parent

sys.path.insert(0, SPECPATH)
import developer_access  # noqa: E402

access_path, access_module = developer_access.module(workpath)  # ScreenScraper (Merkliste 163, 172)

a = Analysis(
    [str(program / "rom_cleanup_workbench.py")],
    pathex=[str(program)] + access_path,
    # loaded only when needed (import inside a function): named, so that the exe has them
    hiddenimports=access_module + [
        "rom_cleanup_workbench_window", "workbench_db", "workbench_view", "workbench_golden", "workbench_menu", "workbench_export",
        "workbench_profiles", "workbench_gamelist", "workbench_gameview", "workbench_genres", "workbench_platforms", "workbench_enrich",
        "workbench_distribute", "workbench_extension_table", "workbench_extensions", "workbench_keys",
        "workbench_numbers", "workbench_ports", "workbench_regions", "workbench_scrape", "workbench_scrape_run", "workbench_screenscraper", "workbench_state", "translations", "make_tutorial_collection", "PIL.Image",
    ],
    # the terminal version and the tests stay out (the window does not need Textual)
    excludes=["rom_cleanup_workbench_tui", "textual", "rich", "test_rom_cleanup_workbench", "run_tests"],
    datas=[(str(program / "icon.ico"), ".")],  # the window's icon (Merkliste 117)
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RomCleanupWorkbench",
    console=False,
    icon=str(program / "icon.ico"),
    upx=False,  # packed exes trip virus scanners more often
)
coll = COLLECT(exe, a.binaries, a.datas, name="RomCleanupWorkbench", upx=False)
