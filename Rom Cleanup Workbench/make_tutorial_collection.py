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

"""Creates the practice collection of the tutorial: four small roms folders of fake ROMs to try everything on.

    python make_tutorial_collection.py [folder] [--language de] [--replace]

The program makes it itself with --tutorial, also from the Windows and Linux packages.

The folder (default: RCW-Tutorial in your home folder) gets:
    my_roms/               the own collection: nes, famicom, snes, megadrive (only ever read)
    handheld_roms/         the SD card of a handheld, included whole in lesson 2: FC, SFC, GB
    old_roms/              an older scraped collection, included for information and media only in lesson 7
    scrape_roms/           one file for the practice with ScreenScraper, included whole at the end of lesson 7: gba
    tutorial_config.json   the settings of the tutorial, so that yours stay as they are
The game repository comes in lesson 1, when the first collection is chosen: that is part of the exercise.

The ROMs are random bytes: no emulator can start them, and nothing real is at risk. The games are made up, and so
are their covers: simple drawings the program makes. Only the file in scrape_roms has the name and the size of a real
game, since ScreenScraper has nothing for made-up ones; its content is random too, not the game.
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
SETTINGS = "tutorial_config.json"
FOLDER = "RCW-Tutorial"
OWN, HANDHELD, OLD, SCRAPE = "my_roms", "handheld_roms", "old_roms", "scrape_roms"
LANGUAGES = ("en", "de", "it", "es", "fr", "ja")


def cover(name: str, width: int = 240, height: int = 320) -> bytes:
    """A drawn cover as a PNG: a sky of stripes, a sun and hills, colored and placed by the game's name."""
    dice = random.Random(name)
    sky = dice.sample([(236, 122, 48), (245, 178, 66), (214, 84, 58), (60, 130, 140), (88, 72, 140), (44, 94, 150),
                       (150, 60, 100), (70, 140, 90)], 4)
    palette = [(52, 32, 24), (250, 236, 206), *sky, (250, 220, 120), (40, 60, 50)]
    sun_x, sun_y, radius = dice.randint(70, 170), dice.randint(80, 140), dice.randint(34, 58)
    peaks = [(dice.randint(0, width), dice.randint(170, 230), dice.uniform(0.5, 1.1)) for _ in range(4)]
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # no filter
        for x in range(width):
            if x < 8 or y < 8 or x >= width - 8 or y >= height - 8:
                color = 0
            elif x < 14 or y < 14 or x >= width - 14 or y >= height - 14:
                color = 1
            elif any(y > top + abs(x - middle) * slope for middle, top, slope in peaks) or y > 270:
                color = 7 if y < 285 else 0
            elif (x - sun_x) ** 2 + (y - sun_y) ** 2 < radius ** 2 and not (y > sun_y and (y - sun_y) % 12 < 3):
                color = 6
            else:
                color = 2 + min(3, y * 4 // 280)
            rows.append(color)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return len(data).to_bytes(4, "big") + kind + data + (zlib.crc32(kind + data) & 0xFFFFFFFF).to_bytes(4, "big")
    header = width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes([8, 3, 0, 0, 0])
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"PLTE", bytes(sum(palette, ())))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


def rom(name: str, size_kb: int = 32) -> bytes:
    """The fake content of a ROM: the same name always gives the same bytes."""
    return random.Random(name).randbytes(size_kb * 1024)


# The collections: platform folder -> {file name: the name whose bytes it has (None: its own)}.
MY_ROMS = {
    "nes": {
        "Jungle Lynx (USA).nes": None,
        "Jungle Lynx (Japan).nes": None,
        "Jungle Lynx (Europe).nes": None,
        "Lantern Quest (USA).nes": None,
        "Lantern Quest (Germany).nes": None,
        "Robo Gardener 2 (USA).nes": None,
        "Robo Gardener 2 (USA) (Beta).nes": None,
        "057 Harbor Hound (USA).nes": None,
        "Brick Bakery (USA).nes": None,
        "Snack-Rat (USA).nes": None,
        "SnackRat (Japan).nes": None,
        "Comet Goose (Japan).nes": None,
        "Pogo Pelican (World).nes": None,
    },
    "famicom": {
        "Jungle Lynx (Japan).nes": "nes/Jungle Lynx (Japan).nes",  # the same file as in nes
        "Comet Goose (Japan).nes": None,  # same name, other content: gets [famicom]
        "Noodle Ninja Nori (Japan).nes": None,
        "Pogo Pelican 3 (Japan).nes": None,
    },
    "snes": {
        "Cloud Otter World (USA).sfc": None,
        "Cloud Otter World (Europe).sfc": None,
        "Cloud Otter World (Japan).sfc": None,
        "Velvet Racer (USA).sfc": None,
        "Dojo Badgers II (USA).sfc": None,
        "Dojo Badgers II (USA) (Hack).sfc": None,
    },
    "megadrive": {
        "Marble Mole (USA, Europe).md": None,
        "Marble Mole (Japan).md": None,
        "Midnight Janitors (World).md": None,
        "Iron Acorn (USA).md": None,
    },
}
HANDHELD_ROMS = {  # folder names of a handheld: FC is nes, SFC is snes
    "FC": {
        "Jungle Lynx (USA).nes": "nes/Jungle Lynx (USA).nes",  # there already
        "Kite Courier (USA).nes": None,
        "Lantern Quest (Europe).nes": None,
    },
    "SFC": {
        "Velvet Racer (Europe).sfc": None,
        "Teapot Tactics (USA).sfc": None,
    },
    "GB": {
        "Pocket Beetle (World).gb": None,
        "Brick Bakery (World).gb": None,
    },
}
# A free homebrew game ScreenScraper finds by its name: (folder, file name, size of the real file in bytes).
SCRAPE_ROM = ("gba", "Anguna - Warriors of Virtue (World).gba", 1_710_888)
# game -> (name, description, rating, year, studio, genre, players)
INFORMATION = {
    "Jungle Lynx": ("Two lynxes fight their way through the jungle to the base of an invader.", "0.8", 1988,
                    "Pinecone Soft", "Shooter", "1-2"),
    "Lantern Quest": ("A lamplighter searches eight caves for the pieces of a broken lantern.", "0.9", 1987,
                      "Harbor Lane", "Adventure", "1"),
    "Kite Courier": ("Deliver the mail by kite before the storm arrives.", "0.7", 1990, "Pinecone Soft", "Action", "1"),
    "Teapot Tactics": ("Two kitchens fight over the last sugar cube, turn by turn.", "0.85", 1994, "Harbor Lane",
                       "Strategy", "1-2"),
    "Velvet Racer": ("Hovering sofas race through the city at night.", "0.7", 1992, "Copper Kettle", "Racing", "1-2"),
    "Pocket Beetle": ("A beetle digs its way home below the garden.", "0.65", 1991, "Copper Kettle", "Puzzle", "1"),
    "Brick Bakery": ("Falling loaves must be stacked without a gap.", "0.95", 1989, "Copper Kettle", "Puzzle", "1-2"),
    "Cloud Otter World": ("An otter jumps from cloud to cloud to free the rain.", "0.95", 1991, "Harbor Lane",
                          "Platform", "1-2"),
    "Marble Mole": ("A mole rolls through loops and tunnels to stop a drilling machine.", "0.9", 1991, "Tin Robot",
                    "Platform", "1"),
    "Midnight Janitors": ("Three janitors clean up a city full of crooks in one night.", "0.8", 1992, "Tin Robot",
                          "Beat 'em up", "1-2"),
    "Iron Acorn": ("A squirrel, an owl and a hedgehog set out to win back the oldest oak.", None, 1989, "Tin Robot",
                   None, "1-2"),
}


def _write(collection: Path, platforms: dict) -> None:
    for platform, files in platforms.items():
        (collection / platform).mkdir(parents=True, exist_ok=True)
        for name, source in files.items():
            (collection / platform / name).write_bytes(rom(source or f"{platform}/{name}"))


def _game(path: str, title: str, picture: str | None = None, extra: str = "") -> str:
    """The game's entry of a gamelist.xml with all that INFORMATION knows about it."""
    desc, rating, year, studio, genre, players = INFORMATION[title]
    return (f"<game><path>./{path}</path><name>{title}</name><desc>{desc}</desc>"
            + (f"<rating>{rating}</rating>" if rating else "") + f"<releasedate>{year}0101T000000</releasedate>"
            f"<developer>{studio}</developer><publisher>{studio}</publisher>"
            + (f"<genre>{genre}</genre>" if genre else "") + f"<players>{players}</players>"
            + (f"<image>./{picture}</image>" if picture else "") + extra + "</game>\n")


def _gamelist(folder: Path, games: list[str]) -> None:
    text = '<?xml version="1.0" encoding="utf-8"?>\n<gameList>\n' + "".join(games) + "</gameList>\n"
    (folder / "gamelist.xml").write_text(text, encoding="utf-8")


def _media(folder: Path, names: list[str]) -> None:
    for name in names:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(cover(path.name.partition(" (")[0]))  # every picture of a game is the same cover


def build(target: Path, language: str) -> None:
    own = target / OWN
    _write(own, MY_ROMS)
    (own / "nes" / "Brick Bakery (USA).srm").write_bytes(rom("nes/Brick Bakery (USA).srm", 8))  # a save that stays
    _media(own / "nes", ["images/Jungle Lynx (USA)-image.png", "images/Jungle Lynx (Japan)-image.png",
                         "images/Lantern Quest (Germany)-image.png"])
    _gamelist(own / "nes", [
        _game("Jungle Lynx (USA).nes", "Jungle Lynx", "images/Jungle Lynx (USA)-image.png"),
        "<game><path>./Jungle Lynx (Japan).nes</path><name>Jungle Lynx</name><favorite>true</favorite>"
        "<playcount>3</playcount><image>./images/Jungle Lynx (Japan)-image.png</image></game>\n",
        "<game><path>./Lantern Quest (Germany).nes</path><name>Lantern Quest</name>"
        "<image>./images/Lantern Quest (Germany)-image.png</image></game>\n",
    ])
    # Linked by no gamelist.xml and named a little differently: found by the rules' name comparison.
    _media(own / "snes", ["images/Velvet Racer (USA) (Copper Kettle)-image.png"])

    # The second collection, with games and information of its own.
    handheld = target / HANDHELD
    _write(handheld, HANDHELD_ROMS)
    for platform, files in HANDHELD_ROMS.items():
        pictures = {name: f"images/{Path(name).stem}-image.png" for name in files}
        _media(handheld / platform, list(pictures.values()))
        _gamelist(handheld / platform, [_game(name, name.partition(" (")[0], picture)
                                        for name, picture in pictures.items()])

    # The donor: an older scraped collection with other folder names (genesis = megadrive).
    old = target / OLD
    for platform, names in {"genesis": ("Marble Mole (USA, Europe)", "Midnight Janitors (W) [!]", "Iron Acorn (USA) (Tin Robot)"),
                            "snes": ("Cloud Otter World (USA)",), "nes": ("Lantern Quest (USA)",)}.items():
        folder, extension = old / platform, {"genesis": "md", "snes": "sfc", "nes": "nes"}[platform]
        folder.mkdir(parents=True)
        _media(folder, [f"images/{name}-image.png" for name in names])
        _gamelist(folder, [_game(f"{name}.{extension}", name.partition(" (")[0], f"images/{name}-image.png",
                                 "<favorite>true</favorite><playtime>5400</playtime>" if "Mole" in name else "")
                           for name in names])
    (old / "genesis" / "Marble Mole (USA, Europe).md").write_bytes(rom("megadrive/Marble Mole (USA, Europe).md"))
    (old / "genesis" / "Midnight Janitors (W) [!].md").write_bytes(rom("megadrive/Midnight Janitors (World).md"))
    (old / "nes" / "Lantern Quest (USA).nes").write_bytes(rom("old/Lantern Quest (USA).nes"))
    (old / "snes" / "Cloud Otter World (USA).sfc").write_bytes(rom("snes/Cloud Otter World (USA).sfc"))

    # For ScreenScraper: a real game's name and size, but random bytes.
    platform, name, size = SCRAPE_ROM
    (target / SCRAPE / platform).mkdir(parents=True)
    (target / SCRAPE / platform / name).write_bytes(random.Random(name).randbytes(size))

    config = {"region_priority": ["USA", "Europe", "none", "Japan", "Beta"], "delete_tags": [],
              "prefer_zip": False, "prefer_played": False, "language": language}
    (target / SETTINGS).write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (target / MARKER).write_text("Practice collection of the Rom Cleanup Workbench tutorial.\n", encoding="utf-8")


def _default_language() -> str:
    """The language of the program's own settings, so that the tutorial speaks it too."""
    try:
        value = json.loads(Path(__file__).with_name("redundanz_config.json").read_text(encoding="utf-8")).get("language")
    except (OSError, ValueError, AttributeError):
        return "en"
    return value if value in LANGUAGES else "en"


def default_folder() -> Path:
    """The folder --tutorial proposes: RCW-Tutorial in the user's own folder (Merkliste 159)."""
    return Path.home() / FOLDER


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


def is_practice(folder: Path) -> bool:
    """A practice folder of this tutorial; the one of 0.43 and older (a game repository ready made) is none."""
    return (Path(folder) / MARKER).is_file() and (Path(folder) / OWN).is_dir()


def practice_settings(folder: Path | None) -> Path | None:
    """The tutorial's settings if the folder lies in a practice folder, also in one of 0.43 (Merkliste 157)."""
    if folder is None:
        return None
    for parent in (Path(folder), *Path(folder).parents):
        if (parent / MARKER).is_file():
            return parent / SETTINGS if (parent / SETTINGS).is_file() else None
    return None


def place_below(folder: Path) -> Path:
    """Where the practice collection goes in a folder: RCW-Tutorial in it, with a number where that holds something
    else (the practice of 0.43, say); a folder chosen with that name, or a practice folder, is taken itself."""
    folder = Path(folder)
    if is_practice(folder) or (folder.name.casefold() == FOLDER.casefold() and not any(folder.iterdir())):
        return folder
    number, target = 1, folder / FOLDER
    while target.exists() and not is_practice(target) and (not target.is_dir() or any(target.iterdir())):
        number += 1
        target = folder / f"{FOLDER} {number}"
    return target


def find_practice(settings_path: Path) -> Path | None:
    """The practice folder to go on with: the one remembered, else one in the home folder; None: it has to be made."""
    from workbench_state import load_practice

    for folder in (load_practice(settings_path), default_folder()):
        if folder is not None and is_practice(folder):
            return folder
    return None


def open_practice(folder: Path, language: str | None) -> Path:
    """The practice folder, made unless it is there already (then the tutorial goes on where it was left).
    ValueError with the folder if that holds something else: nothing is changed then."""
    target = Path(folder).expanduser().resolve()
    if not is_practice(target):
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise ValueError(str(target))
        build(target, language or system_language())
    return target


def practice_repository(practice: Path, known=()) -> Path | None:
    """The game repository made in lesson 1, None before it: below the practice folder, or one of the known ones
    (workbench_db.Repository) of a collection there."""
    from workbench_db import read_repository

    found = [read_repository(child) for child in sorted(practice.iterdir()) if child.is_dir()]
    for repository in [*(entry for entry in found if entry is not None), *known]:
        if Path(repository.originals).resolve().is_relative_to(practice):
            return Path(repository.folder)
    return None


def _in_use(practice: Path) -> str | None:
    """The message if the practice collection's game repository is open in the program (Merkliste 313)."""
    import workbench_lock
    from workbench_db import in_use_message

    repository = practice_repository(practice)
    try:
        return in_use_message(repository) if repository is not None else None
    finally:
        workbench_lock.release()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the practice collection of the tutorial.")
    parser.add_argument("folder", type=Path, nargs="?", default=default_folder(),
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
        in_use = _in_use(target)
        if in_use is not None:  # half of it would be gone before Windows refuses the open files
            print(in_use, file=sys.stderr)
            return 1
        shutil.rmtree(target)
    build(target, args.language or _default_language())
    print(f"Practice collection created in {target}")
    print("Start the tutorial with:")
    print(f'  python rom_cleanup_workbench.py --tutorial "{target}"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
