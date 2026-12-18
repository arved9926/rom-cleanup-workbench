# PyInstaller: rom-cleanup-workbench, the Linux program of Rom Cleanup Workbench (Merkliste 116).
# A folder with the program, Python, tkinter, Textual and Pillow: with a graphical display it opens the window,
# over SSH or on the console the terminal version, as the script does.
# Built by build_linux.sh: python -m PyInstaller installer/rom-cleanup-workbench-linux.spec
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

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
    # loaded only when needed (import inside a function): named, so that the program has them;
    # Textual and Rich load their widgets and tables by name, so all of their modules come along
    hiddenimports=[
        "rom_cleanup_workbench_window", "rom_cleanup_workbench_tui", "workbench_db", "workbench_view",
        "workbench_golden", "workbench_export", "workbench_profiles", "workbench_gamelist", "workbench_gameview", "workbench_genres",
        "workbench_platforms", "workbench_enrich", "workbench_distribute", "workbench_extension_table",
        "workbench_extensions", "workbench_keys", "workbench_numbers", "workbench_ports", "workbench_regions", "workbench_scrape", "workbench_scrape_run", "workbench_screenscraper", "workbench_state", "translations", "make_tutorial_collection",
        "PIL.Image",
    ] + collect_submodules("textual") + collect_submodules("rich"),
    datas=developer_file() + collect_data_files("textual") + [(str(program / "icon.png"), ".")],
    excludes=["test_rom_cleanup_workbench", "run_tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="rom-cleanup-workbench",
    console=True,  # the terminal version needs its terminal; the window opens beside it
    strip=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="rom-cleanup-workbench", strip=False, upx=False)
