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

"""Who made a platform: the manufacturer behind a platform folder's name, for the collection overview.

The folder names are those of EmulationStation, RetroPie, Batocera, ES-DE and ARRM, including their
variants (gbh, snesh, megadrive-japan, msumd ...). Hardware has its manufacturer as a proper name, which
stays the same in every language. Folders that stand for many makers or for no hardware at all get a
group instead, named by a translation key: arcade emulators running many makers' boards, fantasy
consoles, the PC, and game engines and ports. Folders that hold no games (bios, themes, videos ...)
and unknown names have none.
"""
from __future__ import annotations

# Groups that are no manufacturer: shown through translations.tr(key).
ARCADE = "maker.arcade"  # emulators for the boards of many makers (MAME, FinalBurn)
FANTASY = "maker.fantasy"  # fantasy consoles: virtual machines with made-up limits (PICO-8, TIC-80)
PC = "maker.pc"  # DOS and Windows games
ENGINES = "maker.engines"  # game engines and ports that run one game or one family (Doom, ScummVM)
GROUPS = (ARCADE, FANTASY, PC, ENGINES)

_MAKERS = {
    "Amstrad": ("amstradcpc", "amstradgx4000", "gx4000"),
    "Atari": ("atari2600", "atari5200", "atari7800", "atari800", "atarixegs", "atarijaguar", "atarijaguarcd",
              "jaguar", "jaguarcd", "atarist", "atarifalcon", "lynx", "a2600", "a5200", "a7800", "a800", "xegs"),
    "Bally": ("astrocde", "astrocade"),
    "Bandai": ("wonderswan", "wonderswancolor", "wswan", "wswanc", "playdia"),
    "Capcom": ("capcom", "cps1", "cps2", "cps3", "cps"),
    "Coleco": ("coleco", "colecovision"),
    "Commodore": ("amiga", "amiga600", "amiga1200", "amigacd32", "cd32", "amigacdtv", "cdtv", "c64", "c128",
                  "c16", "plus4", "vic20", "pet"),
    "Fairchild": ("channelf",),
    "Fujitsu": ("fmtowns", "fmtownsux", "fm7"),
    "GCE": ("vectrex",),
    "IGS": ("pgm", "pgm2"),
    "Magnavox / Philips": ("odyssey", "odyssey2", "oddyse", "videopac", "videopac2", "videopacplus"),
    "Mattel": ("intellivision",),
    "Microsoft": ("xbox", "xbox360"),
    "Microsoft / ASCII (MSX)": ("msx", "msx1", "msx2", "msx2+", "msxturbor"),
    "NEC": ("pcengine", "pcenginecd", "pce-cd", "pcfx", "supergrafx", "sgfx", "tg16", "tg16cd", "tg-cd",
            "turbografx", "turbografx16", "turbografxcd", "pc88", "pc98"),
    "Nintendo": ("nes", "nesh", "famicom", "fds", "snes", "snesh", "snes-hacks", "snesmsu1", "sfc", "satellaview",
                 "sufami", "n64", "n64dd", "gc", "gamecube", "wii", "wiiu", "switch", "gb", "gbh", "gbc", "gbch",
                 "gba", "gbah", "sgb", "nds", "3ds", "n3ds", "virtualboy", "gameandwatch", "gw", "pokemini",
                 "pokemonmini"),
    "Panasonic (3DO)": ("3do",),
    "Philips": ("cdimono1", "cdi"),
    "Sammy": ("atomiswave",),
    "Sega": ("sg-1000", "sg1000", "sc-3000", "sc3000", "markiii", "mastersystem", "sms", "megadrive", "genesis",
             "genh", "megadrive-japan", "megadrivemsu", "msumd", "megadrivecd", "megacd", "segacd", "sega32x",
             "32x", "saturn", "dreamcast", "gamegear", "gamegearh", "pico", "naomi", "naomi2", "naomigd",
             "model2", "model3", "vmu", "chihiro", "triforce"),
    "Sharp": ("x1", "x68000", "zaurus"),
    "Sinclair": ("zx81", "zxspectrum", "spectrum"),
    "SNK": ("neogeo", "neocd", "neogeocd", "ngp", "ngpc", "neogeopocket", "neogeopocketcolor"),
    "Sony": ("psx", "ps1", "ps2", "ps3", "psp", "psvita", "vita"),
    "Texas Instruments": ("ti99", "ti994a"),
    "Watara": ("supervision",),
    "Welback": ("megaduck",),
    ARCADE: ("arcade", "mame", "mame-advmame", "mame-libretro", "mame-mame4all", "mame2003", "mame2010", "fba",
             "fbneo", "finalburn", "daphne", "laserdisc", "alg"),
    FANTASY: ("pico-8", "pico8", "tic-80", "tic80", "lowresnx", "uzebox", "wasm4", "arduboy"),
    PC: ("pc", "dos", "windows", "win3x"),
    ENGINES: ("doom", "prboom", "wolf", "wolf3d", "quake", "openbor", "scummvm", "easyrpg", "solarus", "stratagus",
              "ports", "ons", "zmachine", "java", "freej2me", "j2me", "love", "lutro", "mugen", "cavestory"),
}

MANUFACTURERS = {folder: maker for maker, folders in _MAKERS.items() for folder in folders}
assert len(MANUFACTURERS) == sum(len(folders) for folders in _MAKERS.values()), "a folder named twice"


def manufacturer(folder: str) -> str | None:
    """The manufacturer (or group key, see GROUPS) of a platform folder; None for unknown names and folders
    without games. Upper and lower case do not matter."""
    return MANUFACTURERS.get(folder.strip().casefold())


def manufacturer_label(folder: str) -> str | None:
    """As shown: a manufacturer as it is, a group in the program's language."""
    maker = manufacturer(folder)
    if maker in GROUPS:
        from translations import tr

        return tr(maker)
    return maker


# The year a console, computer or arcade board first came out, anywhere; variants share their system's year.
# Engines, ports and fantasy consoles have none: they are software.
_YEARS = {
    1972: ("odyssey",),
    1976: ("channelf",),
    1977: ("atari2600", "a2600", "pet"),
    1978: ("astrocde", "astrocade", "odyssey2", "oddyse", "videopac"),
    1979: ("atari800", "a800", "intellivision"),
    1980: ("vic20", "gameandwatch", "gw"),
    1981: ("ti99", "ti994a", "zx81", "pc88"),
    1982: ("atari5200", "a5200", "coleco", "colecovision", "c64", "vectrex", "x1", "zxspectrum", "spectrum", "pc98",
           "fm7"),
    1983: ("nes", "nesh", "famicom", "sg-1000", "sg1000", "sc-3000", "sc3000", "msx", "msx1", "videopac2",
           "videopacplus"),
    1984: ("c16", "plus4", "amstradcpc"),
    1985: ("markiii", "amiga", "atarist", "c128", "msx2"),
    1986: ("atari7800", "a7800", "mastersystem", "sms", "fds"),
    1987: ("atarixegs", "xegs", "pcengine", "tg16", "turbografx", "turbografx16", "x68000"),
    1988: ("megadrive", "genesis", "genh", "megadrive-japan", "megadrivemsu", "msumd", "pcenginecd", "pce-cd",
           "tg16cd", "tg-cd", "turbografxcd", "msx2+", "capcom", "cps", "cps1"),
    1989: ("gb", "gbh", "lynx", "supergrafx", "sgfx", "fmtowns"),
    1990: ("snes", "snesh", "snes-hacks", "snesmsu1", "sfc", "gamegear", "gamegearh", "neogeo", "amstradgx4000",
           "gx4000", "msxturbor"),
    1991: ("megadrivecd", "megacd", "segacd", "cdtv", "amigacdtv", "cdimono1", "cdi", "fmtownsux"),
    1992: ("supervision", "amiga600", "amiga1200", "atarifalcon"),
    1993: ("3do", "atarijaguar", "jaguar", "amigacd32", "cd32", "pico", "megaduck", "cps2", "model2"),
    1994: ("psx", "ps1", "saturn", "sega32x", "32x", "neocd", "neogeocd", "pcfx", "sgb", "playdia"),
    1995: ("virtualboy", "satellaview", "atarijaguarcd", "jaguarcd"),
    1996: ("n64", "sufami", "cps3", "model3"),
    1997: ("pgm",),
    1998: ("dreamcast", "gbc", "gbch", "ngp", "neogeopocket", "naomi", "vmu"),
    1999: ("wonderswan", "wswan", "ngpc", "neogeopocketcolor", "n64dd"),
    2000: ("ps2", "wonderswancolor", "wswanc", "naomi2"),
    2001: ("gba", "gbah", "gc", "gamecube", "xbox", "pokemini", "pokemonmini", "naomigd"),
    2002: ("chihiro", "triforce"),
    2003: ("atomiswave",),
    2004: ("nds", "psp"),
    2005: ("xbox360",),
    2006: ("ps3", "wii"),
    2011: ("3ds", "n3ds", "psvita", "vita"),
    2012: ("wiiu", "pgm2"),
    2017: ("switch",),
}
YEARS = {folder: year for year, folders in _YEARS.items() for folder in folders}
assert len(YEARS) == sum(len(folders) for folders in _YEARS.values()), "a folder dated twice"


def release_year(folder: str) -> int | None:
    """The year the platform's system first came out; None for software and unknown names."""
    return YEARS.get(folder.strip().casefold())


OTHER = "maker.other"  # the group of folders without a known manufacturer, shown last


def group_rows(rows, by_year: bool = False, descending: bool = False) -> list[tuple[str, list]]:
    """The overview's rows by manufacturer: [(label, rows)], the groups in alphabetical order with the
    folders of no known manufacturer last. Within a group the rows keep the order given (the sort chosen);
    by_year: oldest system first instead (newest with descending), undated ones after them by name."""
    from translations import tr

    groups: dict[str, list] = {}
    for row in rows:
        groups.setdefault(manufacturer_label(row.folder) or tr(OTHER), []).append(row)
    if by_year:
        for label, members in groups.items():
            dated = sorted((row for row in members if release_year(row.folder) is not None),
                           key=lambda row: (release_year(row.folder), row.folder.casefold()), reverse=descending)
            undated = [row for row in members if release_year(row.folder) is None]  # already by name
            groups[label] = dated + undated
    other = tr(OTHER)
    return sorted(groups.items(), key=lambda item: (item[0] == other, item[0].casefold()))
