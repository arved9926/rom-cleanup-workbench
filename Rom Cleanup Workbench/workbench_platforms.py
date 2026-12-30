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

import re
from dataclasses import dataclass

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
    "Commodore": ("amiga", "amiga500", "amiga600", "amiga1200", "amigacd32", "cd32", "amigacdtv", "cdtv", "c64", "c128",
                  "c16", "plus4", "vic20", "c20", "pet"),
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
             "fbneo", "finalburn", "hbmame", "daphne", "laserdisc", "alg"),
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
    name = folder.strip().casefold()
    if name not in MANUFACTURERS:
        name = system_of(folder) or name  # a stock or MinUI name: FC, Super Nintendo (SFC)
    return MANUFACTURERS.get(name)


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
    1980: ("vic20", "c20", "gameandwatch", "gw"),
    1981: ("ti99", "ti994a", "zx81", "pc88"),
    1982: ("atari5200", "a5200", "coleco", "colecovision", "c64", "vectrex", "x1", "zxspectrum", "spectrum", "pc98",
           "fm7"),
    1983: ("nes", "nesh", "famicom", "sg-1000", "sg1000", "sc-3000", "sc3000", "msx", "msx1", "videopac2",
           "videopacplus"),
    1984: ("c16", "plus4", "amstradcpc"),
    1985: ("markiii", "amiga", "amiga500", "atarist", "c128", "msx2"),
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
    name = folder.strip().casefold()
    if name not in YEARS:
        name = system_of(folder) or name
    return YEARS.get(name)


# The platform catalog -------------------------------------------------------------------------------
#
# Every system once, under its Batocera folder name (the standard, also that of Knulli, RetroBat and
# REG-Linux), with the folder name other backends expect and the further spellings met when reading a
# collection. Columns: standard; Anbernic stock Linux (upper case, as on the RG35XX Pro image); Anbernic
# Android (ES-DE names, as the common folder packs use them); further names. "" in a backend column: that
# backend does not know the system. Hacks and variants (snesh, megadrive-japan ...) are systems of their
# own: they are not in here and keep their own name.
BATOCERA = "batocera"
ANBERNIC_LINUX = "anbernic_linux"
ANBERNIC_ANDROID = "anbernic_android"
MUOS = "muos"
# Anbernic's own launcher on its Android devices (Merkliste 311): Android's folder names, list and pictures in them.
RGLAUNCHER = "rglauncher"
# Variants (Merkliste 83): the form of a base, games, media and game information, with folder names of their own.
RETROPIE = "retropie"
ONION = "onion"
BASES = {RETROPIE: BATOCERA, ONION: ANBERNIC_LINUX}
BACKENDS = (BATOCERA, RETROPIE, ANBERNIC_LINUX, ONION, ANBERNIC_ANDROID, RGLAUNCHER,
            MUOS)  # a variant under its base


def base_backend(backend: str) -> str:
    """The backend whose form a variant takes: RetroPie that of Knulli and Batocera, Onion that of Anbernic
    Linux; any other backend is its own."""
    return BASES.get(backend, backend)


def media_root(backend: str) -> str:
    """The folder beside the games that takes the information and media: MUOS for muOS, ES-DE for Android."""
    return "MUOS" if backend == MUOS else "ES-DE"


# RetroPie's system folders: the systems of its platforms.cfg (RetroPie-Setup, platforms.cfg, 85 systems).
RETROPIE_FOLDERS = frozenset("""
3do ags amiga amstradcpc apple2 arcade arcadia atari2600 atari5200 atari7800 atari800 atarijaguar atarilynx
atarist c64 channelf coco coleco crvision daphne dragon32 dreamcast enterprise fba fds fm7 gameandwatch gamegear
gb gba gbc gc intellivision love macintosh mame mame-advmame mame-libretro mame-mame4all mastersystem megadrive
moto msx n64 nds neogeo nes ngp ngpc np2pi oric pc pc88 pc98 pcengine pcfx pico8 pokemini ports ps2 psp psx
samcoupe saturn scummvm sega32x segacd sg-1000 snes solarus ti99 tic80 trs-80 tvc vectrex videopac virtualboy
wii wonderswan wonderswancolor x1 x68000 zmachine zx81 zxspectrum
""".split())
# Where RetroPie's name is not the standard one. CPS, HBMAME and the CD and SuperGrafx variants of the PC Engine
# have no folder of their own in RetroPie: they go where its emulators for them look (arcade, pcengine).
RETROPIE_NAMES = {
    "sg1000": "sg-1000", "wswan": "wonderswan", "wswanc": "wonderswancolor", "fbneo": "fba", "lynx": "atarilynx",
    "jaguar": "atarijaguar", "amiga500": "amiga", "msx1": "msx", "dos": "pc", "colecovision": "coleco",
    "cps1": "arcade", "cps2": "arcade", "cps3": "arcade", "hbmame": "arcade", "pcenginecd": "pcengine",
    "supergrafx": "pcengine", "odyssey2": "videopac",
}
# Onion (Miyoo Mini): its folder under Roms for each system, from the rompath of each emulator's config.json
# (OnionUI/Onion, static/packages/Emu); the pictures go into Imgs as for Anbernic Linux. Ports and ScummVM
# need shortcut files of Onion's own and are left out.
ONION_SYSTEMS = {
    "amstradcpc": "CPC", "mame": "ARCADE", "atari2600": "ATARI", "atari5200": "FIFTYTWOHUNDRED",
    "atari7800": "SEVENTYEIGHTHUNDRED", "lynx": "LYNX", "sufami": "SUFAMI", "wswan": "WS", "wswanc": "WS",
    "cps1": "CPS1", "cps2": "CPS2", "cps3": "CPS3", "colecovision": "COLECO", "amiga500": "AMIGA", "c64": "COMMODORE",
    "c20": "VIC20", "channelf": "FAIRCHILD", "vectrex": "VECTREX", "odyssey2": "ODYSSEY",
    "videopacplus": "VIDEOPAC", "intellivision": "INTELLIVISION", "megaduck": "MEGADUCK", "dos": "DOS",
    "msx1": "MSX", "msx2": "MSX", "supergrafx": "SGFX", "pcenginecd": "PCECD", "pcengine": "PCE", "nds": "NDS",
    "fds": "FDS", "gba": "GBA", "gameandwatch": "GW", "gb": "GB", "gbc": "GBC", "nes": "FC", "pokemini": "POKE",
    "snes": "SFC", "satellaview": "SATELLAVIEW", "sgb": "SGB", "virtualboy": "VB", "pico8": "PICO",
    "neogeo": "NEOGEO", "neogeocd": "NEOCD", "ngp": "NGP", "ngpc": "NGP", "sega32x": "THIRTYTWOX",
    "segacd": "SEGACD", "gamegear": "GG", "megadrive": "MD", "mastersystem": "MS", "sg1000": "SEGASGONE",
    "zxspectrum": "ZXS", "psx": "PS", "tic80": "TIC", "supervision": "SUPERVISION",
}

# muOS (Merkliste 80): standard name -> (folder name muOS assigns a core to by itself, its catalogue). Read from
# /opt/muos/share/info/manifest/core.json of MustardOS 2606.0 (Andromeda): each system's "friendly" folder names
# and "catalogue". The folder is the standard name where muOS knows it. Systems not in here: muOS has no core
# (ps2, pgm2).
MUOS_SYSTEMS = {
    "nes": ("nes", "Nintendo NES - Famicom"), "fds": ("fds", "Nintendo Famicom Disk System"),
    "snes": ("snes", "Nintendo SNES - SFC"), "n64": ("n64", "Nintendo N64"), "gb": ("gb", "Nintendo Game Boy"),
    "gbc": ("gbc", "Nintendo Game Boy Color"), "gba": ("gba", "Nintendo Game Boy Advance"),
    "nds": ("nds", "Nintendo DS"), "3ds": ("3ds", "Nintendo 3DS"), "virtualboy": ("virtualboy", "Nintendo Virtual Boy"),
    "gameandwatch": ("gameandwatch", "Handheld Electronic - Game and Watch"),
    "pokemini": ("pokemini", "Nintendo Pokemon Mini"), "mastersystem": ("mastersystem", "Sega Master System"),
    "megadrive": ("megadrive", "Sega Mega Drive - Genesis"), "segacd": ("segacd", "Sega Mega CD - Sega CD"),
    "sega32x": ("sega32x", "Sega 32X"), "gamegear": ("gamegear", "Sega Game Gear"),
    "sg1000": ("sg1000", "Sega SG-1000"), "saturn": ("saturn", "Sega Saturn"),
    "dreamcast": ("dreamcast", "Sega Dreamcast"), "psx": ("psx", "Sony PlayStation"),
    "psp": ("psp", "Sony PlayStation Portable"), "pcengine": ("pcengine", "NEC PC Engine"),
    "pcenginecd": ("pcenginecd", "NEC PC Engine CD"), "supergrafx": ("supergrafx", "NEC PC Engine SuperGrafx"),
    "neogeo": ("neogeo", "SNK Neo Geo"), "neogeocd": ("neogeocd", "SNK Neo Geo CD"),
    "ngp": ("ngp", "SNK Neo Geo Pocket - Color"), "ngpc": ("ngpc", "SNK Neo Geo Pocket - Color"),
    "wswan": ("ws", "Bandai WonderSwan Color"), "wswanc": ("wsc", "Bandai WonderSwan Color"),
    "mame": ("mame", "Arcade"), "fbneo": ("fbneo", "Arcade"), "cps1": ("cps1", "Arcade"), "cps2": ("cps2", "Arcade"),
    "cps3": ("cps3", "Arcade"), "hbmame": ("hbmame", "Arcade"), "naomi": ("naomi", "Sega Atomiswave Naomi"),
    "atomiswave": ("atomiswave", "Sega Atomiswave Naomi"), "atari2600": ("atari2600", "Atari 2600"),
    "atari5200": ("atari5200", "Atari 5200"), "atari7800": ("atari7800", "Atari 7800"),
    "atari800": ("atari800", "Atari 800"), "lynx": ("lynx", "Atari Lynx"), "jaguar": ("jaguar", "Atari Jaguar"),
    "atarist": ("atarist", "Atari ST-STE-TT-Falcon"), "amiga500": ("amiga500", "Commodore Amiga"),
    "c64": ("c64", "Commodore C64"), "c20": ("vic20", "Commodore VIC-20"), "msx1": ("msx1", "Microsoft MSX"),
    "dos": ("dos", "PC DOS"), "pico8": ("pico8", "PICO-8"), "colecovision": ("colecovision", "ColecoVision"),
    "intellivision": ("intellivision", "Mattel Intellivision"), "openbor": ("openbor", "OpenBOR"),
    "scummvm": ("scummvm", "ScummVM"), "easyrpg": ("easyrpg", "RPG Maker 2000 - 2003"),
    "ports": ("ports", "External - Ports"),
}

_CATALOG = """
nes            FC          nes              famicom fc
fds            FDS         fds
snes           SFC         snes             sfc superfamicom supernintendo
n64            N64         n64              nintendo64
gb             GB          gb               gameboy
gbc            GBC         gbc              gameboycolor
gba            GBA         gba              gameboyadvance
nds            NDS         nds
3ds            -           n3ds             n3ds
virtualboy     VB          virtualboy       vb
gameandwatch   GW          gameandwatch     gw
pokemini       POKE        pokemini         pokemonmini poke
mastersystem   SMS         mastersystem     sms
megadrive      MD          genesis          md genesis
segacd         MDCD        segacd           megacd mdcd
sega32x        SEGA32X     sega32x          32x
gamegear       GG          gamegear         gg
sg1000         -           sg-1000          sg-1000
saturn         SATURN      saturn
dreamcast      DREAMCAST   dreamcast        dc
psx            PS          psx              ps1 ps playstation
ps2            -           ps2
psp            PSP         psp              pspminis
pcengine       PCE         pcengine         pce tg16 turbografx turbografx16
pcenginecd     PCECD       pcenginecd       pcecd tg16cd turbografxcd pce-cd
supergrafx     PCE         supergrafx       sgfx
neogeo         NEOGEO      neogeo           neo-geo
neogeocd       NEOCD       neogeocd         neocd
ngp            NGP         ngp              neogeopocket
ngpc           NGP         ngpc             neogeopocketcolor
wswan          WS          wonderswan       wonderswan ws
wswanc         WS          wonderswancolor  wonderswancolor
mame           MAME        mame             arcade varcade
fbneo          FBNEO       fbneo            fba finalburn
cps1           CPS1        cps1
cps2           CPS2        cps2
cps3           CPS3        cps3
naomi          NAOMI       naomi
atomiswave     ATOMISWAVE  atomiswave
pgm2           PGM2        -
hbmame         HBMAME      -
atari2600      A2600       atari2600        a2600 2600
atari5200      A5200       atari5200        a5200 5200
atari7800      A7800       atari7800        a7800 7800
atari800       A800        atari800         a800
lynx           LYNX        atarilynx        atarilynx
jaguar         -           atarijaguar      atarijaguar
atarist        ATARIST     atarist
amiga500       AMIGA       amiga            amiga
c64            C64         c64              commodore64
c20            VIC20       vic20            vic20
msx1           MSX         msx              msx
dos            DOS         dos              pc
pico8          PICO        pico8            pico-8
colecovision   -           colecovision     coleco
intellivision  -           intellivision    intv
openbor        OPENBOR     openbor
scummvm        SCUMMVM     scummvm
easyrpg        EASYRPG     easyrpg
ports          PORTS       ports
"""
# Names that stand for two systems, depending on the family of the collection: in the stock firmware of
# Anbernic and Miyoo PICO is PICO-8, in EmulationStation and its kin pico is Sega's Pico.
_TWO_MEANINGS = {"pico": {"stock": "pico8", "es": "pico"}}


@dataclass(frozen=True)
class System:
    """One system of the catalog: its standard (Batocera) folder name and its name in each backend;
    None where a backend does not know it."""

    standard: str
    names: dict
    aliases: tuple = ()

    def name_in(self, backend: str) -> str | None:
        return self.standard if backend == BATOCERA else self.names.get(backend)


def _read_catalog() -> dict[str, System]:
    systems = {}
    for line in _CATALOG.strip().splitlines():
        standard, linux, android, *aliases = line.split()
        names = {ANBERNIC_LINUX: None if linux == "-" else linux, ANBERNIC_ANDROID: None if android == "-" else android}
        systems[standard] = System(standard, names, tuple(aliases))
    return systems


CATALOG = _read_catalog()


def _known_names() -> dict[str, str]:
    """Every name met when reading → its standard name; a name may not stand for two systems."""
    known: dict[str, str] = {}
    for system in CATALOG.values():
        for name in (system.standard, *system.names.values(), *system.aliases):
            if not name:
                continue
            name = name.casefold()
            if known.get(name, system.standard) != system.standard:
                continue  # a shared stock folder (PCE, NGP, WS): read as the first system that names it
            known.setdefault(name, system.standard)
    return known


_KNOWN = _known_names()
# Names only the stock firmware uses: they decide which family a collection belongs to.
_STOCK_ONLY = {system.names[ANBERNIC_LINUX].casefold() for system in CATALOG.values()
               if system.names[ANBERNIC_LINUX]} - {system.standard for system in CATALOG.values()} - {
    (system.names[ANBERNIC_ANDROID] or "").casefold() for system in CATALOG.values()}


def family_of(folders) -> str:
    """"stock" if the collection mostly uses the upper-case names of the stock firmware (FC, SFC, MD ...),
    else "es" (EmulationStation, Batocera, ES-DE and their kin)."""
    stock = sum(1 for folder in folders if folder.strip().casefold() in _STOCK_ONLY)
    standard = sum(1 for folder in folders if folder.strip().casefold() in CATALOG)
    return "stock" if stock > standard else "es"


def system_of(folder: str, family: str = "es") -> str | None:
    """The standard name of the system a platform folder holds: its own name if that is the standard or a
    variant, the standard name for a known other spelling, through a tag in brackets (MinUI's "Super
    Nintendo (SFC)"); None for folders not known. Upper and lower case do not matter."""
    name = folder.strip().casefold()
    if name in _TWO_MEANINGS:
        return _TWO_MEANINGS[name].get(family, _TWO_MEANINGS[name]["es"])
    if name in _KNOWN:
        return _KNOWN[name]
    if name in MANUFACTURERS:
        return name  # a variant or a system the catalog leaves out: a system of its own
    tag = re.search(r"\(([^()]+)\)\s*$", name)
    if tag and tag.group(1).strip() != name:
        return system_of(tag.group(1), "stock")
    return None


def target_name(system: str, backend: str) -> str | None:
    """The folder name a backend expects for a system; None if it does not know it. Systems outside the
    catalog keep their name in Batocera and are unknown elsewhere."""
    if backend == MUOS:
        return MUOS_SYSTEMS[system][0] if system in MUOS_SYSTEMS else None
    if backend == ONION:
        return ONION_SYSTEMS.get(system)
    if backend == RGLAUNCHER:
        return target_name(system, ANBERNIC_ANDROID)
    if backend == RETROPIE:
        name = RETROPIE_NAMES.get(system, system)
        return name if name in RETROPIE_FOLDERS else None
    if system in CATALOG:
        return CATALOG[system].name_in(backend)
    return system if backend == BATOCERA else None


def muos_catalogue(system: str) -> str | None:
    """The folder of muOS's catalogue (box art, preview, text, manual) for a system; None if muOS has none."""
    return MUOS_SYSTEMS[system][1] if system in MUOS_SYSTEMS else None


def all_systems() -> list[str]:
    """Every system a platform can be assigned to by hand, by name."""
    own = {folder for folder in MANUFACTURERS if folder not in _KNOWN}  # variants and the rest
    pairs = {value for meanings in _TWO_MEANINGS.values() for value in meanings.values()}
    return sorted(set(CATALOG) | own | pairs, key=str.casefold)


OTHER = "maker.other"  # the group of folders without a known manufacturer, shown last


def group_rows(rows, by_year: bool = False, descending: bool = False) -> list[tuple[str, list]]:
    """The overview's rows by manufacturer: [(label, rows)], the groups in alphabetical order with the
    folders of no known manufacturer last. Within a group the rows keep the order given (the sort chosen);
    by_year: oldest system first instead (newest with descending), undated ones after them by name."""
    from translations import tr

    def key(row) -> str:
        return getattr(row, "system", None) or row.folder

    groups: dict[str, list] = {}
    for row in rows:
        groups.setdefault(manufacturer_label(key(row)) or tr(OTHER), []).append(row)
    if by_year:
        for label, members in groups.items():
            dated = sorted((row for row in members if release_year(key(row)) is not None),
                           key=lambda row: (release_year(key(row)), row.folder.casefold()), reverse=descending)
            undated = [row for row in members if release_year(key(row)) is None]  # already by name
            groups[label] = dated + undated
    other = tr(OTHER)
    return sorted(groups.items(), key=lambda item: (item[0] == other, item[0].casefold()))
