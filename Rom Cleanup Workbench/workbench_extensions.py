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

"""The file extensions a frontend starts per system (Merkliste 47): a game of another extension is skipped by
the frontend ("extension is not configured in es_systems.xml"), so the export leaves it out and names it.

ES_DE_ANDROID: ES-DE for Android, from its es_systems.xml (resources/systems/android/es_systems.xml of
https://gitlab.com/es-de/emulationstation-de, read 2026-12-09; ES-DE: Copyright (c) 2024-2026 Northwestern
Software AB, MIT license), in lower case. A system not listed here is not checked.
"""

ES_DE_ANDROID: dict[str, frozenset] = {
    "3do": frozenset(".7z .bin .chd .cue .iso .zip".split()),
    "adam": frozenset((
        ".1dd .7z .bin .col .cqi .cqm .d77 .d88 .ddp .dfi .dsk .hfe .imd .mfi "
        ".mfm .rom .td0 .wav .zip"
    ).split()),
    "ags": frozenset(".7z .zip".split()),
    "amiga": frozenset((
        ".7z .adf .adz .ccd .chd .cue .dms .fdi .hdf .hdz .ipf .iso .lha .m3u "
        ".mds .nrg .rp9 .uae .zip"
    ).split()),
    "amiga1200": frozenset((
        ".7z .adf .adz .ccd .chd .cue .dms .fdi .hdf .hdz .ipf .iso .lha .m3u "
        ".mds .nrg .rp9 .uae .zip"
    ).split()),
    "amiga600": frozenset((
        ".7z .adf .adz .ccd .chd .cue .dms .fdi .hdf .hdz .ipf .iso .lha .m3u "
        ".mds .nrg .rp9 .uae .zip"
    ).split()),
    "amigacd32": frozenset((
        ".7z .adf .adz .ccd .chd .cue .dms .fdi .hdf .hdz .ipf .iso .lha .m3u "
        ".mds .nrg .rp9 .uae .zip"
    ).split()),
    "amstradcpc": frozenset(".7z .cdt .cpr .dsk .kcr .m3u .sna .tap .tar .voc .zip".split()),
    "android": frozenset(".7z .zip".split()),
    "androidapps": frozenset(".app".split()),
    "androidgames": frozenset(".app".split()),
    "apple2": frozenset(".7z .do .dsk .nib .po .zip".split()),
    "apple2gs": frozenset(".2mg .7z .zip".split()),
    "arcade": frozenset(".7z .cmd .neo .zip".split()),
    "arcadia": frozenset(".7z .bin .tvc .zip".split()),
    "archimedes": frozenset((
        ".1dd .360 .7z .adf .adl .adm .ads .apd .bbc .chd .cqi .cqm .d77 .d88 "
        ".dfi .dsd .dsk .hfe .ima .imd .img .ipf .jfd .mfi .mfm .msa .ssd .st "
        ".td0 .ufi .zip"
    ).split()),
    "arduboy": frozenset(".7z .arduboy .hex .zip".split()),
    "astrocde": frozenset(".7z .zip".split()),
    "atari2600": frozenset(".7z .a26 .bin .zip".split()),
    "atari5200": frozenset(".7z .a52 .atr .atx .bin .car .cas .cdm .com .rom .xex .xfd .zip".split()),
    "atari7800": frozenset(".7z .a78 .bin .zip".split()),
    "atari800": frozenset(".7z .a52 .atr .atx .bin .car .cas .cdm .com .rom .xex .xfd .zip".split()),
    "atarijaguar": frozenset(".7z .abs .bin .cdi .cof .cue .j64 .jag .prg .rom .zip".split()),
    "atarijaguarcd": frozenset(".abs .bin .cdi .cof .cue .j64 .jag .prg .rom".split()),
    "atarilynx": frozenset(".7z .lnx .lyx .o .zip".split()),
    "atarist": frozenset(".7z .dim .ipf .m3u .msa .st .stx .zip".split()),
    "atarixe": frozenset(".7z .a52 .atr .atx .bin .car .cas .cdm .com .rom .xex .xfd .zip".split()),
    "atomiswave": frozenset(".7z .bin .dat .elf .lst .zip".split()),
    "bbcmicro": frozenset(".7z .dsd .img .ssd .zip".split()),
    "c64": frozenset((
        ".7z .bin .cmd .crt .d2m .d4m .d64 .d6z .d71 .d7z .d80 .d81 .d82 .d8z "
        ".g41 .g4z .g64 .g6z .gz .lnx .m3u .nbz .nib .p00 .prg .t64 .tap .vfl "
        ".vsf .x64 .x6z .zip"
    ).split()),
    "cdimono1": frozenset(".chd .cue .iso".split()),
    "cdtv": frozenset((
        ".7z .adf .adz .ccd .chd .cue .dms .fdi .hdf .hdz .ipf .iso .lha .m3u "
        ".mds .nrg .rp9 .uae .zip"
    ).split()),
    "chailove": frozenset(".7z .chai .chailove .zip".split()),
    "channelf": frozenset(".7z .bin .chf .zip".split()),
    "coco": frozenset(".cas .ccc .dsk .rom".split()),
    "colecovision": frozenset(".7z .bin .cas .col .cv .dsk .m3u .mx1 .mx2 .myv .ri .rom .sc .sg .zip".split()),
    "consolearcade": frozenset(".7z .arcadedef .iso .ps3 .zip".split()),
    "cps": frozenset(".7z .zip".split()),
    "cps1": frozenset(".7z .zip".split()),
    "cps2": frozenset(".7z .zip".split()),
    "cps3": frozenset(".7z .zip".split()),
    "crvision": frozenset(".7z .bin .rom .zip".split()),
    "daphne": frozenset(".7z .dirksimple .ogv .zip".split()),
    "desktop": frozenset(".7z .zip".split()),
    "doom": frozenset(".idtech .iwad .pk4 .pwad .wad".split()),
    "dos": frozenset(".7z .bat .com .conf .cue .dosz .exe .img .iso .zip".split()),
    "dragon32": frozenset(".7z .cas .ccc .dsk .rom .zip".split()),
    "dreamcast": frozenset(".7z .cdi .chd .cue .dat .elf .gdi .iso .lst .m3u .zip".split()),
    "easyrpg": frozenset(".easyrpg .zip".split()),
    "electron": frozenset((
        ".1dd .7z .adf .adl .adm .ads .bbc .bin .cqi .cqm .csw .d77 .d88 .dfi "
        ".dsd .dsk .hfe .imd .img .mfi .mfm .rom .ssd .td0 .uef .wav .zip"
    ).split()),
    "emulators": frozenset(".app".split()),
    "epic": frozenset(".app .desktop .epic .pcgame".split()),
    "famicom": frozenset(".3dsen .7z .fds .nes .unf .unif .zip".split()),
    "fba": frozenset(".7z .iso .zip".split()),
    "fbneo": frozenset(".7z .zip".split()),
    "fds": frozenset(".7z .fds .nes .unf .unif .zip".split()),
    "flash": frozenset(".ruf .swf".split()),
    "fm7": frozenset((
        ".1dd .7z .cqi .cqm .d77 .d88 .dfi .dsk .hfe .imd .mfi .mfm .t77 .td0 "
        ".wav .zip"
    ).split()),
    "fmtowns": frozenset(".cdr .chd .cue .gdi .iso".split()),
    "fpinball": frozenset(".7z .zip".split()),
    "gamate": frozenset(".7z .bin .zip".split()),
    "gameandwatch": frozenset(".7z .mgw .zip".split()),
    "gamecom": frozenset(".7z .tgc .zip".split()),
    "gamegear": frozenset((
        ".68k .7z .bin .bms .chd .col .cue .gen .gg .iso .m3u .md .mdx .rom .sg "
        ".sgd .smd .sms .zip"
    ).split()),
    "gb": frozenset(".7z .bs .cgb .dmg .gb .gbc .gbx .sfc .sgb .smc .zip".split()),
    "gba": frozenset(".7z .agb .bin .cgb .dmg .gb .gba .gbc .gbx .sgb .zip".split()),
    "gbc": frozenset(".7z .bs .cgb .dmg .gb .gbc .gbx .sfc .sgb .smc .zip".split()),
    "gc": frozenset((
        ".7z .ciso .dff .dol .elf .gcm .gcz .iso .json .m3u .rvz .tgc .wad "
        ".wbfs .wia .zip"
    ).split()),
    "genesis": frozenset((
        ".32x .68k .7z .bin .bms .chd .cue .gen .gg .iso .m3u .md .mdx .sg .sgd "
        ".smd .sms .zip"
    ).split()),
    "gmaster": frozenset(".7z .bin .zip".split()),
    "gx4000": frozenset(".7z .bin .cdt .cpr .dsk .kcr .m3u .sna .tap .tar .voc .zip".split()),
    "intellivision": frozenset(".7z .bin .int .rom .zip".split()),
    "j2me": frozenset(".7z .jar .zip".split()),
    "kodi": frozenset(".7z .zip".split()),
    "laserdisc": frozenset(".7z .dirksimple .ogv .zip".split()),
    "lcdgames": frozenset(".7z .mgw .zip".split()),
    "lowresnx": frozenset(".nx".split()),
    "lutris": frozenset(".7z .zip".split()),
    "lutro": frozenset(".7z .lua .lutro .zip".split()),
    "macintosh": frozenset(".dsk .img".split()),
    "mame": frozenset(".7z .cmd .neo .zip".split()),
    "mame-advmame": frozenset(".7z .zip".split()),
    "mark3": frozenset((
        ".68k .7z .bin .bms .chd .col .cue .gen .gg .iso .m3u .md .mdx .rom .sg "
        ".sgd .smd .sms .zip"
    ).split()),
    "mastersystem": frozenset((
        ".68k .7z .bin .bms .chd .col .cue .gen .gg .iso .m3u .md .mdx .rom .sg "
        ".sgd .smd .sms .zip"
    ).split()),
    "megacd": frozenset((
        ".68k .7z .bin .bms .chd .cue .gen .gg .iso .m3u .md .mdx .sg .sgd .smd "
        ".sms .zip"
    ).split()),
    "megacdjp": frozenset((
        ".68k .7z .bin .bms .chd .cue .gen .gg .iso .m3u .md .mdx .sg .sgd .smd "
        ".sms .zip"
    ).split()),
    "megadrive": frozenset((
        ".32x .68k .7z .bin .bms .chd .cue .gen .gg .iso .m3u .md .mdx .sg .sgd "
        ".smd .sms .zip"
    ).split()),
    "megadrivejp": frozenset((
        ".32x .68k .7z .bin .bms .chd .cue .gen .gg .iso .m3u .md .mdx .sg .sgd "
        ".smd .sms .zip"
    ).split()),
    "megaduck": frozenset(".7z .bin .zip".split()),
    "mess": frozenset(".7z .chd .zip".split()),
    "model2": frozenset(".7z .zip".split()),
    "model3": frozenset(".7z .zip".split()),
    "moto": frozenset(".7z .fd .k7 .m5 .m7 .rom .sap .zip".split()),
    "msx": frozenset((
        ".7z .cas .col .di1 .di2 .dmk .dsk .fd1 .fd2 .m3u .mx1 .mx2 .ogv .ri "
        ".rom .sc .sg .wav .xsa .zip"
    ).split()),
    "msx1": frozenset((
        ".7z .cas .col .di1 .di2 .dmk .dsk .fd1 .fd2 .m3u .mx1 .mx2 .ogv .ri "
        ".rom .sc .sg .wav .xsa .zip"
    ).split()),
    "msx2": frozenset((
        ".7z .cas .col .di1 .di2 .dmk .dsk .fd1 .fd2 .m3u .mx1 .mx2 .ogv .ri "
        ".rom .sc .sg .wav .xsa .zip"
    ).split()),
    "msxturbor": frozenset((
        ".7z .cas .col .di1 .di2 .dmk .dsk .fd1 .fd2 .m3u .mx1 .mx2 .ogv .ri "
        ".rom .sc .sg .wav .xsa .zip"
    ).split()),
    "mugen": frozenset(".7z .zip".split()),
    "multivision": frozenset(".7z .bin .gg .rom .sg .sms .zip".split()),
    "n3ds": frozenset(".3ds .3dsx .7z .app .axf .cci .cxi .elf .z3dsx .zcci .zcxi .zip".split()),
    "n64": frozenset(".7z .app .bin .d64 .n64 .ndd .u1 .v64 .z64 .zip".split()),
    "n64dd": frozenset(".7z .bin .d64 .n64 .ndd .u1 .v64 .z64 .zip".split()),
    "naomi": frozenset(".7z .bin .dat .elf .lst .zip".split()),
    "naomi2": frozenset(".7z .bin .dat .elf .lst .zip".split()),
    "naomigd": frozenset(".7z .bin .dat .elf .lst .zip".split()),
    "nds": frozenset(".7z .app .bin .dsi .ids .nds .zip".split()),
    "neogeo": frozenset(".7z .neo .zip".split()),
    "neogeocd": frozenset(".chd .cue".split()),
    "neogeocdjp": frozenset(".chd .cue".split()),
    "nes": frozenset(".3dsen .7z .fds .nes .unf .unif .zip".split()),
    "ngage": frozenset(".json".split()),
    "ngp": frozenset(".7z .ngc .ngp .ngpc .npc .zip".split()),
    "ngpc": frozenset(".7z .ngc .ngp .ngpc .npc .zip".split()),
    "odyssey2": frozenset(".7z .bin .zip".split()),
    "openbor": frozenset(".openbor".split()),
    "oric": frozenset(".dsk .ort .tap .wav".split()),
    "palm": frozenset(".7z .img .pqa .prc .zip".split()),
    "pc": frozenset(".7z .bat .com .conf .cue .dosz .exe .img .iso .zip".split()),
    "pc88": frozenset(".88d .cmt .d88 .m3u .t88 .u88".split()),
    "pc98": frozenset((
        ".2hd .7z .88d .98d .cmd .d88 .d98 .dup .fdd .fdi .hdd .hdi .hdm .hdn "
        ".m3u .nhd .tfd .thd .xdf .zip"
    ).split()),
    "pcarcade": frozenset(".desktop".split()),
    "pcengine": frozenset(".7z .ccd .chd .cue .img .iso .m3u .pce .rom .sgx .toc .zip".split()),
    "pcenginecd": frozenset(".7z .ccd .chd .cue .img .iso .m3u .pce .sgx .toc .zip".split()),
    "pcfx": frozenset(".7z .ccd .chd .cue .m3u .toc .zip cue".split()),
    "pico8": frozenset(".p8 .png".split()),
    "plus4": frozenset((
        ".7z .bin .cmd .crt .d2m .d4m .d64 .d6z .d71 .d7z .d80 .d81 .d82 .d8z "
        ".g41 .g4z .g64 .g6z .gz .lnx .m3u .nbz .nib .p00 .prg .t64 .tap .vfl "
        ".vsf .x64 .x6z .zip"
    ).split()),
    "pokemini": frozenset(".7z .min .zip".split()),
    "ports": frozenset(".app .exe .game .idtech .phd .port .psx".split()),
    "ps2": frozenset(".bin .chd .ciso .cso .dump .elf .gz .img .iso .isz .m3u .mdf .ngr .nrg".split()),
    "ps3": frozenset(".iso .ps3".split()),
    "ps4": frozenset(".ps4".split()),
    "psp": frozenset(".7z .chd .cso .elf .iso .pbp .prx .zip".split()),
    "psvita": frozenset(".psvita".split()),
    "psx": frozenset((
        ".7z .bin .cbn .ccd .chd .cue .ecm .exe .img .iso .m3u .mdf .mds "
        ".minipsf .pbp .psexe .psf .toc .z .zip .znx"
    ).split()),
    "pv1000": frozenset(".7z .bin .zip".split()),
    "quake": frozenset(".idtech .pak .pk3".split()),
    "samcoupe": frozenset(".7z .dsk .mgt .sad .sbt .zip".split()),
    "satellaview": frozenset(".7z .bml .bs .fig .sfc .smc .st .swc .zip".split()),
    "saturn": frozenset(".7z .bin .ccd .chd .cue .iso .m3u .mds .toc .zip".split()),
    "saturnjp": frozenset(".7z .bin .ccd .chd .cue .iso .m3u .mds .toc .zip".split()),
    "scummvm": frozenset(".scummvm .svm".split()),
    "scv": frozenset(".0 .7z .bin .zip".split()),
    "sega32x": frozenset(".32x .68k .7z .bin .chd .cue .gen .iso .m3u .md .smd .sms .zip".split()),
    "sega32xjp": frozenset(".32x .68k .7z .bin .chd .cue .gen .iso .m3u .md .smd .sms .zip".split()),
    "sega32xna": frozenset(".32x .68k .7z .bin .chd .cue .gen .iso .m3u .md .smd .sms .zip".split()),
    "segacd": frozenset((
        ".68k .7z .bin .bms .chd .cue .gen .gg .iso .m3u .md .mdx .sg .sgd .smd "
        ".sms .zip"
    ).split()),
    "sfc": frozenset((
        ".7z .bin .bml .bs .bsx .dx2 .fig .gd3 .gd7 .mgd .sfc .smc .st .swc "
        ".zip"
    ).split()),
    "sg-1000": frozenset((
        ".68k .7z .bin .bms .chd .cue .gen .gg .iso .m3u .md .mdx .ri .rom .sg "
        ".sgd .smd .sms .zip"
    ).split()),
    "sgb": frozenset(".7z .gb .gbc .sgb .zip".split()),
    "snes": frozenset((
        ".7z .bin .bml .bs .bsx .dx2 .fig .gd3 .gd7 .mgd .sfc .smc .st .swc "
        ".zip"
    ).split()),
    "snesna": frozenset((
        ".7z .bin .bml .bs .bsx .dx2 .fig .gd3 .gd7 .mgd .sfc .smc .st .swc "
        ".zip"
    ).split()),
    "solarus": frozenset(".7z .zip".split()),
    "spectravideo": frozenset(".7z .cas .col .dsk .m3u .mx1 .mx2 .ri .rom .sc .sg .zip".split()),
    "steam": frozenset(".desktop .pcgame .steam".split()),
    "stv": frozenset(".7z .zip".split()),
    "sufami": frozenset(".7z .bml .bs .fig .sfc .smc .st .zip".split()),
    "supergrafx": frozenset(".7z .ccd .chd .cue .pce .rom .sgx .zip".split()),
    "supervision": frozenset(".7z .bin .sv .zip".split()),
    "supracan": frozenset(".7z .bin .zip".split()),
    "switch": frozenset(".nca .nro .nso .nsp .xci".split()),
    "symbian": frozenset(".json".split()),
    "tanodragon": frozenset(".7z .cas .ccc .dsk .rom .zip".split()),
    "tg-cd": frozenset(".7z .ccd .chd .cue .img .iso .m3u .pce .sgx .toc .zip".split()),
    "tg16": frozenset(".7z .ccd .chd .cue .img .iso .m3u .pce .rom .sgx .toc .zip".split()),
    "ti99": frozenset(".7z .rpk .zip".split()),
    "tic80": frozenset(".tic".split()),
    "to8": frozenset(".7z .fd .k7 .m5 .m7 .rom .sap .zip".split()),
    "triforce": frozenset((
        ".7z .ciso .dff .dol .elf .gcm .gcz .iso .json .m3u .rvz .tgc .wad "
        ".wbfs .wia .zip"
    ).split()),
    "trs-80": frozenset(".7z .zip".split()),
    "type-x": frozenset(".desktop".split()),
    "uzebox": frozenset(".7z .uze .zip".split()),
    "vectrex": frozenset(".7z .bin .gam .vc .vec .zip".split()),
    "vic20": frozenset((
        ".7z .a0 .b0 .bin .cmd .crt .d2m .d4m .d64 .d6z .d71 .d7z .d80 .d81 "
        ".d82 .d8z .g41 .g4z .g64 .g6z .gz .lnx .m3u .nbz .nib .p00 .prg .rom "
        ".t64 .tap .vfl .vsf .x64 .x6z .zip"
    ).split()),
    "videopac": frozenset(".7z .bin .zip".split()),
    "vircon32": frozenset(".7z .v32 .zip".split()),
    "virtualboy": frozenset(".7z .bin .vb .vboy .zip".split()),
    "vpinball": frozenset(".vpinball .vpt .vpx".split()),
    "vsmile": frozenset(".7z .bin .zip".split()),
    "wasm4": frozenset(".7z .wasm .zip".split()),
    "wii": frozenset((
        ".7z .ciso .dff .dol .elf .gcm .gcz .iso .json .m3u .rvz .tgc .wad "
        ".wbfs .wia .zip"
    ).split()),
    "wiiu": frozenset(".elf .rpx .tmd .wua .wud .wuhb .wux".split()),
    "windows": frozenset(".amazon .desktop .epic .gog .pcgame .steam".split()),
    "windows3x": frozenset(".7z .bat .dosz .zip".split()),
    "windows9x": frozenset(".7z .bat .dosz .zip".split()),
    "wonderswan": frozenset(".7z .pc2 .ws .zip".split()),
    "wonderswancolor": frozenset(".7z .pc2 .ws .wsc .zip".split()),
    "x1": frozenset(".2d .2hd .7z .88d .cmd .d88 .dup .dx1 .hdm .tap .tfd .xdf .zip".split()),
    "x68000": frozenset(".2hd .7z .88d .cmd .d88 .dim .dup .hdf .hdm .img .m3u .xdf .zip".split()),
    "xbox": frozenset(".iso .xiso".split()),
    "xbox360": frozenset(". .iso .xex .zar".split()),
    "xboxone": frozenset(".7z .zip".split()),
    "zmachine": frozenset(".dat .z1 .z2 .z3 .z4 .z5 .z6 .z7 .z8 .zblorb .zlb".split()),
    "zx81": frozenset(".7z .p .tzx .zip".split()),
    "zxnext": frozenset(".7z .zip".split()),
    "zxspectrum": frozenset((
        ".7z .dsk .gz .img .mgt .rzx .scl .sh .sna .szx .tap .trd .tzx .udi "
        ".z80 .zip"
    ).split()),
}


def unsupported(extensions: dict | None, system: str, path: str) -> bool:
    """Whether the frontend of extensions does not start a game of this file name in its system folder."""
    if not extensions:
        return False
    known = extensions.get(system.casefold())
    if known is None:
        return False
    dot = path.rfind(".")
    return dot <= path.rfind("/") or path[dot:].casefold() not in known
