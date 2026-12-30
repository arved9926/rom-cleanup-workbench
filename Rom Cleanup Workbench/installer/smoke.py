"""A short trial of a finished package with the practice collection (container.yml).

python smoke.py prepare FOLDER   makes the practice collection and its game repository
python smoke.py check FOLDER     after the package has scanned and built the golden copy: is it there?
python smoke.py container        inside the image only: the access, the rule about folders not given
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("RCW_PROGRAM", str(Path(__file__).resolve().parent.parent)))


def prepare(base: Path) -> None:
    from make_tutorial_collection import open_practice
    from workbench_db import create_repository

    base.mkdir(parents=True, exist_ok=True)
    practice = open_practice(base / "Practice", "en")
    roms = next(folder for folder in sorted(practice.iterdir()) if (folder / "nes").is_dir() and folder.name != "Golden Copy")
    create_repository(base / "Repository", roms, "Smoke")
    print("prepared", roms)


def check(base: Path) -> None:
    files = [path for path in (base / "Repository" / "Golden Copy").rglob("*") if path.is_file()]
    if len(files) < 10:
        raise SystemExit(f"the golden copy holds {len(files)} files only")
    print("golden copy:", len(files), "files")


def container(_base: Path) -> None:
    from workbench_devices import not_mounted
    from workbench_scrape_run import developer_login

    if not developer_login():  # says only whether, never what
        raise SystemExit("the image has no access to ScreenScraper")
    if not not_mounted(Path("/volume1/Card")) or not_mounted(Path("/config")):
        raise SystemExit("the rule about folders not given does not work")
    print("container: fine")


if __name__ == "__main__":
    {"prepare": prepare, "check": check, "container": container}[sys.argv[1]](Path((sys.argv + ["."])[2]).resolve())
