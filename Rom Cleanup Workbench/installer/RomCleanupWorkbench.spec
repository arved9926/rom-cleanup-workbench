# PyInstaller: RomCleanupWorkbench.exe, the window of Rom Cleanup Workbench for Windows (Merkliste 114).
# A folder with the exe, Python, tkinter and Pillow; no console window. The terminal version is not in it.
# Built by build_windows.ps1: python -m PyInstaller installer\RomCleanupWorkbench.spec
import os
from pathlib import Path

program = Path(SPECPATH).parent


def developer_file():
    """The program's own access to ScreenScraper (Merkliste 163), from the file the environment variable
    ROM_CLEANUP_WORKBENCH_SCREENSCRAPER names, outside the repository: only devid and devpassword go into the
    package, nothing else that file may hold. Without it the package is built without ScreenScraper."""
    named = os.environ.get("ROM_CLEANUP_WORKBENCH_SCREENSCRAPER", "").strip()
    if not named:
        print("No ROM_CLEANUP_WORKBENCH_SCREENSCRAPER: this package cannot use ScreenScraper")
        return []
    lines = [line.strip() for line in Path(named).read_text(encoding="utf-8-sig").splitlines()
             if line.partition("=")[0].strip() in ("devid", "devpassword")]
    if len(lines) != 2:
        raise SystemExit("devid and devpassword are missing in the file of ROM_CLEANUP_WORKBENCH_SCREENSCRAPER")
    target = Path(workpath) / "screenscraper.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [(str(target), ".")]


a = Analysis(
    [str(program / "rom_cleanup_workbench.py")],
    pathex=[str(program)],
    # loaded only when needed (import inside a function): named, so that the exe has them
    hiddenimports=[
        "rom_cleanup_workbench_window", "workbench_db", "workbench_view", "workbench_golden", "workbench_export",
        "workbench_profiles", "workbench_gamelist", "workbench_gameview", "workbench_genres", "workbench_platforms", "workbench_enrich",
        "workbench_distribute", "workbench_extension_table", "workbench_extensions", "workbench_keys",
        "workbench_numbers", "workbench_ports", "workbench_regions", "workbench_scrape", "workbench_scrape_run", "workbench_screenscraper", "workbench_state", "translations", "make_tutorial_collection", "PIL.Image",
    ],
    # the terminal version and the tests stay out (the window does not need Textual)
    excludes=["rom_cleanup_workbench_tui", "textual", "rich", "test_rom_cleanup_workbench", "run_tests"],
    datas=developer_file() + [(str(program / "icon.ico"), ".")],  # the window's icon (Merkliste 117)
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
