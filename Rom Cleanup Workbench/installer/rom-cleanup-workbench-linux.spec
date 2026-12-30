# PyInstaller: rom-cleanup-workbench, the Linux program of Rom Cleanup Workbench (Merkliste 116).
# A folder with the program, Python, tkinter, Textual and Pillow: with a graphical display it opens the window,
# over SSH or on the console the terminal version, as the script does.
# Built by build_linux.sh: python -m PyInstaller installer/rom-cleanup-workbench-linux.spec
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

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
    # loaded only when needed (import inside a function): named, so that the program has them;
    # Textual and Rich load their widgets and tables by name, so all of their modules come along
    hiddenimports=access_module + [
        "rom_cleanup_workbench_window", "rom_cleanup_workbench_tui", "workbench_db", "workbench_dat", "workbench_setup", "workbench_view",
        "workbench_golden", "workbench_menu", "workbench_export", "workbench_profiles", "workbench_gamelist", "workbench_gameview", "workbench_genres",
        "workbench_platforms", "workbench_enrich", "workbench_distribute", "workbench_extension_table",
        "workbench_extensions", "workbench_keys", "workbench_names", "workbench_names_texts", "workbench_numbers", "workbench_picture", "workbench_ports", "workbench_regions", "workbench_scrape", "workbench_scrape_run", "workbench_screenscraper", "workbench_lock", "workbench_state", "workbench_font", "workbench_way", "workbench_tooltip", "workbench_games_page", "workbench_devices", "workbench_cards", "workbench_composed", "workbench_version", "workbench_filter", "workbench_search", "translations", "make_tutorial_collection",
        "PIL.Image", "PIL.ImageDraw", "PIL.ImageFont",
    ] + collect_submodules("textual") + collect_submodules("rich"),
    datas=collect_data_files("textual") + [(str(program / "icon.png"), "."), (str(program / "fonts"), "fonts"), *picture_net, (str(build_file), ".")],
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
