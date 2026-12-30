"""The program's own access to ScreenScraper for the packages (Merkliste 163 and 172).

Both spec files call module(): from the file the environment variable ROM_CLEANUP_WORKBENCH_SCREENSCRAPER names,
outside the repository, it makes a small Python module in the build folder, and PyInstaller packs that into the
program like the rest of the code. Only devid and devpassword go in, nothing else that file may hold.

The values are masked so that neither the package nor the module shows them as text. That is no encryption:
whoever takes the program apart can still get at them, as with every program that has to send them.
"""
import os
import secrets
from pathlib import Path

VARIABLE = "ROM_CLEANUP_WORKBENCH_SCREENSCRAPER"
REQUIRED = "ROM_CLEANUP_WORKBENCH_REQUIRE_ACCESS"  # 1: a build without the access fails (container.yml)
NAME = "workbench_access"  # imported by workbench_scrape_run.developer_login


def module(folder):
    """Writes the module into the folder. Returns (more pathex, more hiddenimports); both empty without the
    variable: the package is then built without ScreenScraper."""
    named = os.environ.get(VARIABLE, "").strip()
    if not named:
        if os.environ.get(REQUIRED, "").strip() == "1":
            raise SystemExit(f"{VARIABLE} is missing: no release without access to ScreenScraper")
        print(f"No {VARIABLE}: this package cannot use ScreenScraper")
        return [], []
    values = {}
    for line in Path(named).read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        if key.strip() in ("devid", "devpassword"):
            values[key.strip()] = value.strip()
    if not values.get("devid") or not values.get("devpassword"):
        raise SystemExit(f"devid and devpassword are missing in the file of {VARIABLE}")
    text = f"{values['devid']}\n{values['devpassword']}".encode("utf-8")
    mask = secrets.token_bytes(len(text))
    target = Path(folder) / "access"
    target.mkdir(parents=True, exist_ok=True)
    (target / f"{NAME}.py").write_text(
        f"MASK = {mask.hex()!r}\nDATA = {bytes(a ^ b for a, b in zip(text, mask)).hex()!r}\n", encoding="utf-8")
    return [str(target)], [NAME]
