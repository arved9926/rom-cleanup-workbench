# Dateiendungen aller Systeme → Zielordner (Entwurf für Merkliste 68)

Stand 2026-12-11. Zum Prüfen; noch nicht im Programm.

## Quellen

- **RetroPie** (`platforms.cfg` von RetroPie-Setup, gelesen 2026-12-11): je System die Endungen, die RetroPie annimmt; 85 Systeme, davon Arcade, Ports und Engines hier ausgelassen.
- **ES-DE** (`workbench_extensions.py`, Merkliste 47) für Systeme, die RetroPie nicht kennt (etwa PS3, Switch, 3DS, Wii U, Xbox, viele Heimcomputer); von ihnen nur Endungen, die kein RetroPie-System nutzt, weil ES-DE je Emulator sehr breite Listen hat.
- Regionale und technische Varianten sind zusammengefasst unter dem Ordnernamen der Golden Copy (Batocera/Knulli): `genesis`, `megadrivejp` → `megadrive`; `tg16` → `pcengine`; `famicom` → `nes`; `wonderswancolor` → `wonderswan`; `msx2` → `msx` usw.
- Nicht verteilt werden Container und Hilfsdateien: `.zip`, `.7z`, `.gz`, `.m3u`, `.sh`, `.txt`, `.cfg`, `.png`, `.wav` (bei einer ZIP zählt die Datei darin).
- **Bei uns**: Anzahl Spieldateien in deiner Golden Copy (Datenbank-Kopie vom 2026-12-11); ✓ = du hast diesen Ordner.

## Teil 1: Eindeutige Endungen je System

Diese Endungen nutzt nur dieses eine System. Ein Spiel mit so einer Endung kann sicher zugeordnet werden.

| Hersteller | Ordner | System | Eindeutige Endungen | Bei uns |
|---|---|---|---|---|
| Amstrad | `amstradcpc` | Amstrad CPC | `.cdt` `.cpc` `.cpr` |  |
| Amstrad | `gx4000` | gx4000 | `.kcr` `.tar` `.voc` |  |
| Atari | `atari2600` | Atari 2600 | `.a26` | ✓ 49 |
| Atari | `atari5200` | Atari 5200 | `.a52` |  |
| Atari | `atari7800` | Atari 7800 ProSystem | `.a78` | ✓ 50 |
| Atari | `atari800` | Atari 800 | `.atr` `.atr.gz` `.atx` `.dcm` `.xex` `.xfd` `.xfd.gz` |  |
| Atari | `atarijaguarcd` | atarijaguarcd | `.abs` `.cof` |  |
| Atari | `atarist` | Atari ST | `.ctr` `.raw` `.st` `.stx` |  |
| Atari | `jaguar` | Atari Jaguar | `.j64` `.jag` |  |
| Atari | `lynx` | Atari Lynx | `.lnx` | ✓ 40 |
| Bandai | `wswan` | Wonderswan | `.ws` `.wsc` | ✓ 2 |
| Commodore | `amiga500` | Commodore Amiga | `.adf` `.adz` `.dms` `.hdz` `.lha` `.uae` |  |
| Commodore | `amigacd32` | amigacd32 | `.mds` `.nrg` `.rp9` |  |
| Commodore | `c20` | vic20 | `.a0` `.b0` |  |
| Commodore | `c64` | Commodore 64 | `.crt` `.d64` `.d71` `.d80` `.d81` `.g64` `.prg` `.t64` `.vsf` `.x64` |  |
| Engines and ports | `j2me` | j2me | `.jar` |  |
| Engines and ports | `lutro` | lutro | `.lua` `.lutro` |  |
| Fantasy consoles | `arduboy` | arduboy | `.arduboy` `.hex` |  |
| Fantasy consoles | `lowresnx` | lowresnx | `.nx` |  |
| Fantasy consoles | `tic80` | TIC-80 | `.tic` |  |
| Fantasy consoles | `uzebox` | uzebox | `.uze` |  |
| Fantasy consoles | `wasm4` | wasm4 | `.wasm` |  |
| Fujitsu | `fm7` | Fujitsu FM-7 Series | `.d77` `.t77` |  |
| Fujitsu | `fmtowns` | fmtowns | `.cdr` |  |
| GCE | `vectrex` | Vectrex | `.gam` `.vec` |  |
| Mattel | `intellivision` | Intellivision | `.int` `.itv` |  |
| Microsoft | `xbox` | xbox | `.xiso` |  |
| Microsoft | `xbox360` | xbox360 | `.zar` |  |
| Microsoft / ASCII (MSX) | `msx1` | MSX | `.mx1` `.mx2` | ✓ (deine 19 sind `.rom`) |
| NEC | `pc88` | NEC PC-8801 | `.cmt` `.t88` |  |
| NEC | `pc98` | NEC PC-9801 | `.98d` `.d98` `.fdd` `.fdi` `.hdd` `.hdi` `.nhd` `.thd` |  |
| Nintendo | `3ds` | n3ds | `.3ds` `.3dsx` `.axf` `.cci` `.cxi` `.z3dsx` `.zcci` `.zcxi` |  |
| Nintendo | `fds` | Famicom Disk System | `.fds` |  |
| Nintendo | `gameandwatch` | Game and Watch | `.mgw` | ✓ 62 |
| Nintendo | `gb` | Game Boy | `.gb` | ✓ 803 |
| Nintendo | `gba` | Game Boy Advance | `.gba` | ✓ 1062 |
| Nintendo | `gbc` | Game Boy Color | `.gbc` | ✓ 442 |
| Nintendo | `n64` | Nintendo 64 | `.n64` `.v64` `.z64` | ✓ 207 |
| Nintendo | `n64dd` | n64dd | `.ndd` `.u1` |  |
| Nintendo | `nds` | Nintendo DS | `.nds` | ✓ 86 |
| Nintendo | `pokemini` | Pokemon Mini | `.min` |  |
| Nintendo | `snes` | Super Nintendo | `.bs` `.fig` `.mgd` `.sfc` `.smc` `.swc` | ✓ 1375 |
| Nintendo | `switch` | switch | `.nca` `.nro` `.nso` `.nsp` `.xci` |  |
| Nintendo | `virtualboy` | Virtual Boy | `.vb` | ✓ 8 |
| Nintendo | `wii` | Nintendo Wii | `.wad` `.wbfs` |  |
| Nintendo | `wiiu` | wiiu | `.rpx` `.tmd` `.wua` `.wud` `.wuhb` `.wux` |  |
| Sega | `dreamcast` | Dreamcast | `.cdi` `.gdi` | ✓ 24 |
| Sega | `gamegear` | Sega Gamegear | `.gg` | ✓ 285 |
| Sega | `megadrive` | Sega Mega Drive | `.gen` | ✓ 2 |
| Sega | `sega32x` | Sega 32X | `.32x` | ✓ 21 |
| Sharp | `x1` | Sharp X1 | `.dx1` |  |
| Sharp | `x68000` | X68000 | `.dim` |  |
| Sinclair | `zx81` | ZX81 | `.p` `.t81` |  |
| Sinclair | `zxspectrum` | ZX Spectrum | `.rzx` `.scl` `.szx` `.trd` `.udi` `.z80` |  |
| SNK | `ngp` | Neo Geo Pocket | `.ngp` |  |
| SNK | `ngpc` | Neo Geo Pocket Color | `.ngc` |  |
| Sony | `ps2` | PlayStation 2 | `.dump` `.ima` `.z2` |  |
| Sony | `ps3` | ps3 | `.ps3` |  |
| Sony | `psvita` | psvita | `.psvita` |  |
| Sony | `psx` | PlayStation | `.cbn` `.toc` `.znx` | ✓ (deine 218 sind `.pbp`/`.chd`/`.img`) |
| Texas Instruments | `ti99` | TI99 | `.ctg` |  |
| Watara | `supervision` | supervision | `.sv` |  |
| – | `adam` | adam | `.ddp` |  |
| – | `apple2` | Apple II | `.nib` `.po` |  |
| – | `apple2gs` | apple2gs | `.2mg` |  |
| – | `archimedes` | archimedes | `.360` `.apd` `.jfd` `.msa` `.ufi` |  |
| – | `chailove` | chailove | `.chai` `.chailove` |  |
| – | `electron` | electron | `.csw` `.uef` |  |
| – | `enterprise` | Enterprise 128 | `.128` `.dtf` `.trn` |  |
| – | `flash` | flash | `.ruf` `.swf` |  |
| – | `gamecom` | gamecom | `.tgc` |  |
| – | `moto` | Thomson MO/TO | `.fd` `.k7` `.m5` `.m7` `.sap` |  |
| – | `ps4` | ps4 | `.ps4` |  |
| – | `samcoupe` | SAM Coupe | `.sad` `.sbt` |  |
| – | `scv` | scv | `.0` |  |
| – | `spectravideo` | spectravideo | `.ri` `.sc` |  |
| – | `tvc` | Videoton TV-Computer | `.tvcwav` |  |
| – | `vircon32` | vircon32 | `.v32` |  |
| – | `vpinball` | vpinball | `.vpinball` `.vpt` `.vpx` |  |

## Teil 2: Endungen mehrerer Systeme

Nach der Grundregel bleiben Spiele mit diesen Endungen draußen. In der Spalte „Vorschlag“ stehen Fälle, in denen die Endung zu einer Konsole von Haus aus gehört und die anderen Systeme sie nur annehmen, weil ein Emulator mehrere Systeme startet (etwa Genesis Plus GX: Master System, Game Gear, Mega Drive). Dort schlage ich vor, sie trotzdem zuzuordnen; du entscheidest.

| Endung | Systeme | Vorschlag | Bei uns |
|---|---|---|---|
| `.1dd` | adam, archimedes, electron | draußen |  |
| `.2d` | fm7, x1 | draußen |  |
| `.2hd` | pc98, x1, x68000 | draußen |  |
| `.88d` | pc98, x1 | draußen |  |
| `.adl` | archimedes, electron | draußen |  |
| `.adm` | archimedes, electron | draußen |  |
| `.ads` | archimedes, electron | draußen |  |
| `.asc` | coco, dragon32 | draußen |  |
| `.bas` | atari800, coco, dragon32, enterprise | draußen |  |
| `.bbc` | archimedes, electron | draußen |  |
| `.bin` | arcadia, atari2600, atari5200, atari7800, atari800, channelf, coco, colecovision, dragon32, gamegear, intellivision, mastersystem, megadrive, ps2, sega32x, sg1000, snes, vectrex, videopac | draußen | atari2600 300, megadrive 311, snes 7 |
| `.bml` | satellaview, sufami | draußen |  |
| `.car` | atari5200, atari800 | → `atari800` |  |
| `.cas` | atari800, coco, dragon32, msx1, tvc | draußen |  |
| `.ccc` | coco, dragon32 | draußen |  |
| `.ccd` | pcengine, pcfx | draußen |  |
| `.chd` | 3do, amiga500, dreamcast, pcengine, pcfx, ps2, psp, psx, saturn, segacd | draußen | dreamcast 14, psx 84, saturn 4, segacd 50 |
| `.ciso` | gc, wii | draußen |  |
| `.cmd` | c64, pc98, x1 | draußen |  |
| `.col` | colecovision, msx1 | → `colecovision` |  |
| `.com` | atari800, enterprise | draußen |  |
| `.cqi` | adam, archimedes, electron | draußen |  |
| `.cqm` | adam, archimedes, electron | draußen |  |
| `.cso` | ps2, psp | → `psp` | psp 96 |
| `.cue` | 3do, amiga500, dreamcast, pcengine, pcfx, psx, saturn, segacd | draußen | segacd 4 |
| `.d2m` | c20, plus4 | draußen |  |
| `.d4m` | c20, plus4 | draußen |  |
| `.d6z` | c20, plus4 | draußen |  |
| `.d7z` | c20, plus4 | draußen |  |
| `.d82` | c20, plus4 | draußen |  |
| `.d88` | fm7, pc88, pc98, x1, x68000 | draußen |  |
| `.d8z` | c20, plus4 | draußen |  |
| `.dfi` | adam, archimedes, electron | draußen |  |
| `.dmk` | coco, dragon32 | draußen |  |
| `.dsd` | archimedes, bbcmicro, electron | draußen |  |
| `.dsk` | amstradcpc, apple2, coco, dragon32, enterprise, macintosh, msx1, oric, samcoupe, trs-80, tvc, zxspectrum | draußen | oric 5 |
| `.dup` | pc98, x1 | draußen |  |
| `.elf` | 3ds, wiiu | draußen |  |
| `.g41` | c20, plus4 | draußen |  |
| `.g4z` | c20, plus4 | draußen |  |
| `.g6z` | c20, plus4 | draußen |  |
| `.gcm` | gc, wii | draußen |  |
| `.gcz` | gc, wii | draußen |  |
| `.hdf` | amiga500, x68000 | draußen |  |
| `.hdm` | pc98, x1, x68000 | draußen |  |
| `.hfe` | adam, archimedes, electron | draußen |  |
| `.imd` | adam, archimedes, electron | draußen |  |
| `.img` | atarist, enterprise, ps2, psx, tvc, zxspectrum | draußen | psx 3 |
| `.ipf` | amiga500, atarist | draußen |  |
| `.iso` | 3do, gc, pcfx, ps2, psp, psx, segacd, wii | draußen | psp 16 |
| `.jvc` | coco, dragon32 | draußen |  |
| `.md` | megadrive, sega32x | → `megadrive` | megadrive 417 |
| `.mdf` | ps2, psx, saturn | draußen |  |
| `.mfi` | adam, archimedes, electron | draußen |  |
| `.mfm` | adam, archimedes, electron | draußen |  |
| `.mgt` | samcoupe, zxspectrum | → `samcoupe` |  |
| `.nbz` | c20, plus4 | draußen |  |
| `.nes` | fds, nes | → `nes` | nes 1991 |
| `.os9` | coco, dragon32 | draußen |  |
| `.p00` | c20, plus4 | draußen |  |
| `.pbp` | psp, psx | draußen | psp 1, psx 131 |
| `.pce` | pcengine, pcfx | → `pcengine` | pcengine 123 |
| `.rom` | atari2600, atari800, atarist, channelf, coco, colecovision, crvision, dragon32, intellivision, moto, msx1 | draußen | msx1 19 |
| `.rvz` | gc, wii | draußen |  |
| `.sg` | megadrive, sg1000 | → `sg1000` |  |
| `.sgx` | pcenginecd, supergrafx | → `supergrafx` |  |
| `.smd` | megadrive, sega32x | → `megadrive` | megadrive 370 |
| `.sms` | gamegear, mastersystem | → `mastersystem` | gamegear 8, mastersystem 334 |
| `.sna` | coco, dragon32, zxspectrum | draußen |  |
| `.ssd` | archimedes, bbcmicro, electron | draußen |  |
| `.tap` | amstradcpc, c64, enterprise, oric, zxspectrum | draußen |  |
| `.td0` | adam, archimedes, electron | draußen |  |
| `.tfd` | pc98, x1 | draußen |  |
| `.tzx` | zx81, zxspectrum | → `zxspectrum` |  |
| `.vdk` | coco, dragon32 | draußen |  |
| `.vfl` | c20, plus4 | draußen |  |
| `.x6z` | c20, plus4 | draußen |  |
| `.xdf` | pc98, x1, x68000 | draußen |  |

## Hinweise

- Einige Endungen in Teil 1 sind allgemeine Dateitypen (`.hex`, `.jar`, `.lua`, `.tar`, `.voc`, `.swf`). Sie sind nur unter den Spielesystemen eindeutig; in einer gemischten Sammlung könnten sie auch etwas anderes sein. Vorschlag: nicht verteilen.
- Laserdisc/Daphne zählt zu Arcade und steht nicht in der Tabelle.

## Entscheidungen (2026-12-11)

1. Teil 1 passt.
2. Die Vorschläge aus Teil 2 werden zugeordnet.
3. `.bin` wird nicht zugeordnet (zu komplex und fehleranfällig); solche Spiele bleiben draußen und stehen in der Info-Datei.
4. Das Programm darf Ordner neu anlegen, die die Golden Copy noch nicht hat (ändert Regel 6 von Merkliste 68).

## Fragen an dich

1. **Teil 1**: Passt die Liste? Fehlt dir ein System?
2. **Vorschläge in Teil 2** (`.md`/`.smd` → megadrive, `.sms` → mastersystem, `.nes` → nes, `.pce` → pcengine, `.sg` → sg1000, `.col` → colecovision, `.sgx` → supergrafx, `.tzx` → zxspectrum, `.cso` → psp, `.mgt` → samcoupe, `.car` → atari800): zuordnen oder draußen lassen?
3. **`.bin`** steht bei 19 Systemen. Nach der Grundregel draußen; bei dir liegen 300 in atari2600 und 311 in megadrive. Größe als Hilfe (Atari 2600 bis 32 KB, Mega Drive ab 128 KB) oder ganz draußen?
4. **Ordner, die du nicht hast**: Ein Spiel geht nach Regel 6 nur in einen Ordner, den deine Golden Copy hat. Soll das Programm stattdessen einen neuen Ordner anlegen dürfen (etwa `wonderswan` aus einer gemischten Sammlung)?
