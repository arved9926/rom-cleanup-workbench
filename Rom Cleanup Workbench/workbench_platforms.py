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
