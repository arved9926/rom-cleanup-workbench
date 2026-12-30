# PyInstaller: RomCleanupWorkbench.exe, the window of Rom Cleanup Workbench for Windows (Merkliste 114).
# A folder with the exe, Python, tkinter and Pillow; no console window. The terminal version is not in it.
# Built by build_windows.ps1: python -m PyInstaller installer\RomCleanupWorkbench.spec
import sys
from pathlib import Path

program = Path(SPECPATH).parent

sys.path.insert(0, SPECPATH)
import developer_access  # noqa: E402

sys.path.insert(0, str(program))
import workbench_version  # noqa: E402

build_file = Path(workpath) / "build.txt"  # the build number, shown on the collection's page (Merkliste 254)
build_file.parent.mkdir(parents=True, exist_ok=True)
build_file.write_text(workbench_version.describe(program), encoding="utf-8")

access_path, access_module = developer_access.module(workpath)  # ScreenScraper (Merkliste 163, 172)

# a release may come without the network that looks at pictures (workbench_picture.py)
picture_net = [(str(program / "picture_net.bin"), ".")] if (program / "picture_net.bin").is_file() else []

a = Analysis(
    [str(program / "rom_cleanup_workbench.py")],
    pathex=[str(program)] + access_path,
    # loaded only when needed (import inside a function): named, so that the exe has them
    hiddenimports=access_module + [
        "rom_cleanup_workbench_window", "workbench_db", "workbench_dat", "workbench_setup", "workbench_view", "workbench_golden", "workbench_menu", "workbench_export",
        "workbench_profiles", "workbench_gamelist", "workbench_gameview", "workbench_genres", "workbench_platforms", "workbench_enrich",
        "workbench_distribute", "workbench_extension_table", "workbench_extensions", "workbench_keys",
        "workbench_names", "workbench_names_texts", "workbench_numbers", "workbench_picture", "workbench_ports", "workbench_regions", "workbench_scrape", "workbench_scrape_run", "workbench_screenscraper", "workbench_lock", "workbench_state", "workbench_font", "workbench_way", "workbench_tooltip", "workbench_games_page", "workbench_devices", "workbench_cards", "workbench_composed", "workbench_version", "workbench_filter", "workbench_search", "translations", "make_tutorial_collection", "PIL.Image", "PIL.ImageDraw", "PIL.ImageFont",
    ],
    # the terminal version and the tests stay out (the window does not need Textual)
    excludes=["rom_cleanup_workbench_tui", "textual", "rich", "test_rom_cleanup_workbench", "run_tests"],
    datas=[(str(program / "icon.ico"), "."),  # the window's icon (Merkliste 117)
           (str(program / "fonts"), "fonts"), *picture_net, (str(build_file), ".")],  # the program's own font (Merkliste 202)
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
