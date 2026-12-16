# Rom Cleanup Workbench
# Copyright (C) 2026 M. Kärcher
#
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with this program.
# If not, see <https://www.gnu.org/licenses/>.

"""Creates the practice collection of the tutorial: a small roms folder of fake ROMs to try everything on.

    python make_tutorial_collection.py [folder] [--language de] [--replace]

The program makes it itself with --tutorial, also from the Windows and Linux packages (start_tutorial).

The folder (default: RCW-Tutorial in your home folder) gets:
    Game-Repository/       the game repository of the practice collection:
        Originals/         the collection: nes, famicom, snes, megadrive (only ever read)
        Database/          the database of the workbench
    other_roms/            an older scraped collection, included for information and media in lesson 8;
                           it lies next to the game repository, for an included collection may not lie in it
    tutorial_config.json   the settings of the tutorial, so that yours stay as they are
Golden Copy/ and Targets/ appear in the game repository when the tutorial builds the golden copy and exports it.

The ROMs are a few KB of random bytes: no emulator can start them, and nothing real is at risk.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import zlib
from pathlib import Path

MARKER = ".rcw-tutorial"  # only a folder with this file is ever replaced
REPOSITORY = "Game-Repository"  # the game repository inside the practice folder
ORIGINALS = "Originals"  # the collection inside the game repository
LANGUAGES = ("en", "de", "it", "es", "fr", "ja")


def _png() -> bytes:
    """A real one-pixel PNG, so that the pictures open in every viewer."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return len(data).to_bytes(4, "big") + kind + data + (zlib.crc32(kind + data) & 0xFFFFFFFF).to_bytes(4, "big")
    header = (1).to_bytes(4, "big") * 2 + bytes([8, 2, 0, 0, 0])
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\x00\x20\x60\x20"))
            + chunk(b"IEND", b""))


PNG = _png()


def rom(name: str, size_kb: int = 32) -> bytes:
    """The fake content of a ROM: the same name always gives the same bytes."""
    return random.Random(name).randbytes(size_kb * 1024)


# The collection. Each line: file name -> the name whose bytes it has (None: its own).
NES = {
    "Contra (USA).nes": None,
    "Contra (Japan).nes": None,
    "Contra (Europe).nes": None,
    "Zelda (USA).nes": None,
    "Zelda (Germany).nes": None,
    "Mega Man 2 (USA).nes": None,
    "Mega Man 2 (USA) (Beta).nes": None,
    "057 Robocop (USA).nes": None,
    "Tetris (USA).nes": None,
    "Pac-Man (USA).nes": None,
    "PacMan (Japan).nes": None,
    "Gradius (Japan).nes": "nes/Gradius (Japan).nes",
    "Super Mario Bros. (World).nes": None,
}
FAMICOM = {
    "Contra (Japan).nes": "nes/Contra (Japan).nes",  # the same file as in nes: deleted when merging
    "Gradius (Japan).nes": "famicom/Gradius (Japan).nes",  # same name, other content: gets [famicom]
    "Ganbare Goemon (Japan).nes": None,
    "Super Mario Bros. 3 (Japan).nes": None,
}
SNES = {
    "Super Mario World (USA).sfc": None,
    "Super Mario World (Europe).sfc": None,
    "Super Mario World (Japan).sfc": None,
    "F-Zero (USA).sfc": None,
    "Street Fighter II (USA).sfc": None,
    "Street Fighter II (USA) (Hack).sfc": None,
}
MEGADRIVE = {
    "Sonic the Hedgehog (USA, Europe).md": None,
    "Sonic the Hedgehog (Japan).md": None,
    "Streets of Rage (World).md": None,
    "Golden Axe (USA).md": None,
}


def _write(folder: Path, files: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    platform = folder.name
    for name, source in files.items():
        (folder / name).write_bytes(rom(source or f"{platform}/{name}"))


def _gamelist(folder: Path, games: list[str]) -> None:
    text = '<?xml version="1.0" encoding="utf-8"?>\n<gameList>\n' + "".join(games) + "</gameList>\n"
    (folder / "gamelist.xml").write_text(text, encoding="utf-8")


def _media(folder: Path, names: list[str]) -> None:
    for name in names:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(PNG)


def build(target: Path, language: str) -> None:
    roms = target / REPOSITORY / ORIGINALS
    _write(roms / "nes", NES)
    (roms / "nes" / "Tetris (USA).srm").write_bytes(rom("nes/Tetris (USA).srm", 8))  # a save that stays
    _media(roms / "nes", ["images/Contra (USA)-image.png", "images/Contra (Japan)-image.png",
                          "images/Zelda (Germany)-image.png"])
    _gamelist(roms / "nes", [
        "<game><path>./Contra (USA).nes</path><name>Contra</name><desc>Two soldiers fight through the jungle "
        "base of an alien invader.</desc><rating>0.8</rating><releasedate>19880201T000000</releasedate>"
        "<developer>Konami</developer><publisher>Konami</publisher><genre>Shooter</genre><players>1-2</players>"
        "<image>./images/Contra (USA)-image.png</image></game>\n",
        "<game><path>./Contra (Japan).nes</path><name>Contra</name><favorite>true</favorite>"
        "<playcount>3</playcount><image>./images/Contra (Japan)-image.png</image></game>\n",
        "<game><path>./Zelda (Germany).nes</path><name>The Legend of Zelda</name>"
        "<image>./images/Zelda (Germany)-image.png</image></game>\n",
    ])
    _write(roms / "famicom", FAMICOM)
    _write(roms / "snes", SNES)
    # Linked by no gamelist.xml and named a little differently: found by the rules' name comparison.
    _media(roms / "snes", ["images/F-Zero (USA) (Nintendo)-image.png"])
    _write(roms / "megadrive", MEGADRIVE)

    # The donor: an older scraped collection with other folder names (genesis = megadrive).
    other = target / "other_roms"
    genesis = other / "genesis"
    genesis.mkdir(parents=True)
    (genesis / "Sonic the Hedgehog (USA, Europe).md").write_bytes(rom("megadrive/Sonic the Hedgehog (USA, Europe).md"))
    (genesis / "Streets of Rage (W) [!].md").write_bytes(rom("megadrive/Streets of Rage (World).md"))
    _media(genesis, ["images/Sonic the Hedgehog (USA, Europe)-image.png", "images/Streets of Rage (W) [!]-image.png",
                     "images/Golden Axe (USA) (Sega)-image.png"])
    _gamelist(genesis, [
        "<game><path>./Sonic the Hedgehog (USA, Europe).md</path><name>Sonic the Hedgehog</name>"
        "<desc>A blue hedgehog races through loops to stop Dr. Robotnik.</desc><rating>0.9</rating>"
        "<releasedate>19910623T000000</releasedate><developer>Sonic Team</developer><publisher>Sega</publisher>"
        "<genre>Platform</genre><players>1</players><favorite>true</favorite><playtime>5400</playtime>"
        "<image>./images/Sonic the Hedgehog (USA, Europe)-image.png</image></game>\n",
        "<game><path>./Streets of Rage (W) [!].md</path><name>Streets of Rage</name>"
        "<desc>Three former police officers clean up a city run by a crime syndicate.</desc>"
        "<developer>Sega</developer><genre>Beat 'em up</genre><players>1-2</players>"
        "<image>./images/Streets of Rage (W) [!]-image.png</image></game>\n",
        "<game><path>./Golden Axe (USA) (Sega).md</path><name>Golden Axe</name>"
        "<desc>A barbarian, an amazon and a dwarf set out against Death Adder.</desc><players>1-2</players></game>\n",
    ])
    nes = other / "nes"
    nes.mkdir(parents=True)
    _gamelist(nes, [
        "<game><path>./Zelda (USA).nes</path><name>The Legend of Zelda</name><desc>Link searches the eight "
        "pieces of the Triforce of Wisdom.</desc><developer>Nintendo</developer><genre>Adventure</genre></game>\n",
    ])
    (other / "nes" / "Zelda (USA).nes").write_bytes(rom("other/Zelda (USA).nes"))

    config = {"region_priority": ["USA", "Europe", "none", "Japan", "Beta"], "delete_tags": [],
              "prefer_zip": False, "prefer_played": False, "language": language}
    (target / "tutorial_config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
    (target / MARKER).write_text("Practice collection of the Rom Cleanup Workbench tutorial.\n", encoding="utf-8")


def _default_language() -> str:
    """The language of the program's own settings, so that the tutorial speaks it too."""
    try:
        value = json.loads(Path(__file__).with_name("redundanz_config.json").read_text(encoding="utf-8")).get("language")
    except (OSError, ValueError, AttributeError):
        return "en"
    return value if value in LANGUAGES else "en"


def create(target: Path, language: str) -> Path:
    """Makes the practice collection in target and its game repository, whose folder it returns."""
    from workbench_db import create_repository

    build(target, language)
    repository = target / REPOSITORY
    create_repository(repository, repository / ORIGINALS)
    return repository


def default_folder() -> Path:
    """Where --tutorial puts it: C:\\RCW-Tutorial on Windows, as the tutorial shows it, else in the home folder."""
    if sys.platform == "win32":
        return Path(os.environ.get("SystemDrive", "C:") + "\\") / "RCW-Tutorial"
    return Path.home() / "RCW-Tutorial"


def system_language() -> str:
    """The language of the operating system if the program speaks it, else English."""
    import locale

    name = ""
    if sys.platform == "win32":
        import ctypes

        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
    else:
        for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
            name = name or os.environ.get(variable, "")
    return name[:2].lower() if name[:2].lower() in LANGUAGES else "en"


def start_tutorial(folder: Path | None, language: str | None) -> tuple[Path, Path]:
    """--tutorial: makes the practice collection unless it is there already (then the tutorial goes on where it
    was left). Returns its game repository and its settings. ValueError with the folder if that holds
    something else: nothing is changed then."""
    target = (folder or default_folder()).expanduser().resolve()
    for attempt in (target, Path.home() / "RCW-Tutorial"):
        if not (attempt / MARKER).is_file():
            if attempt.exists() and (not attempt.is_dir() or any(attempt.iterdir())):
                raise ValueError(str(attempt))
            try:
                create(attempt, language or system_language())
            except PermissionError:  # no new folder allowed on C:\\, say: then in the home folder
                if folder is not None or attempt != target or attempt.exists():
                    raise
                continue
        return attempt / REPOSITORY, attempt / "tutorial_config.json"
    raise ValueError(str(target))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the practice collection of the tutorial.")
    parser.add_argument("folder", type=Path, nargs="?", default=Path.home() / "RCW-Tutorial",
                        help="where to create it (default: RCW-Tutorial in your home folder)")
    parser.add_argument("--language", choices=LANGUAGES, help="language of the tutorial settings "
                        "(default: the language of redundanz_config.json)")
    parser.add_argument("--replace", action="store_true",
                        help="start again: replace a practice collection created earlier in this folder")
    args = parser.parse_args(argv)
    target = args.folder.expanduser().resolve()
    if target.exists() and any(target.iterdir()):
        if not (target / MARKER).is_file():
            print(f"{target} is not empty and no practice collection: nothing was changed.", file=sys.stderr)
            return 1
        if not args.replace:
            print(f"{target} already holds a practice collection. Use --replace to start again.", file=sys.stderr)
            return 1
        shutil.rmtree(target)
    repository = create(target, args.language or _default_language())
    print(f"Practice collection created in {target}")
    print("Start the tutorial with:")
    print(f'  python rom_cleanup_workbench.py "{repository}" --config "{target / "tutorial_config.json"}"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
