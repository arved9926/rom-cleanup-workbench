# File extensions of all systems → target folder

As of 2026-12-11. This table is what the Rom Cleanup Workbench uses to spread mixed folders (a collection of many systems such as `shmups` or `collections`) over their platforms (Merkliste 68, in the program since 2026-12). It is useful without the program too, as a reference: which extension belongs to one system for sure, and which are shared by several? The folder names of the target systems are in [target-systems-research.md](target-systems-research.md).

## Sources

- **RetroPie** (`platforms.cfg` of RetroPie-Setup, read 2026-12-11): the extensions RetroPie accepts per system; 85 systems, arcade, ports and engines left out here.
- **ES-DE** (`workbench_extensions.py`, Merkliste 47) for systems RetroPie does not know (such as PS3, Switch, 3DS, Wii U, Xbox, many home computers); of them only extensions no RetroPie system uses, because ES-DE has very broad lists per emulator.
- Regional and technical variants are combined under the folder name of the golden copy (Batocera/Knulli): `genesis`, `megadrivejp` → `megadrive`; `tg16` → `pcengine`; `famicom` → `nes`; `wonderswancolor` → `wonderswan`; `msx2` → `msx` and so on.
- Containers and helper files are not distributed: `.zip`, `.7z`, `.gz`, `.m3u`, `.sh`, `.txt`, `.cfg`, `.png`, `.wav` (for a ZIP, the file inside counts).
- **Ours**: the number of game files in the author's golden copy (as of 2026-12-11), only as an example; ✓ = that folder exists there.

## Part 1: extensions unique to one system

Only this one system uses these extensions. A game with such an extension can be assigned safely.

| Maker | Folder | System | Unique extensions | Ours |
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
| Microsoft / ASCII (MSX) | `msx1` | MSX | `.mx1` `.mx2` | ✓ (there 19 as `.rom`) |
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
| Sony | `psx` | PlayStation | `.cbn` `.toc` `.znx` | ✓ (there 218 as `.pbp`/`.chd`/`.img`) |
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

## Part 2: extensions of several systems

By the basic rule, games with these extensions stay out. The column “Assignment” shows the cases where the extension belongs to one console by nature and the other systems accept it only because one emulator starts several systems (such as Genesis Plus GX: Master System, Game Gear, Mega Drive). These are assigned anyway (see Decisions).

| Extension | Systems | Assignment | Ours |
|---|---|---|---|
| `.1dd` | adam, archimedes, electron | out |  |
| `.2d` | fm7, x1 | out |  |
| `.2hd` | pc98, x1, x68000 | out |  |
| `.88d` | pc98, x1 | out |  |
| `.adl` | archimedes, electron | out |  |
| `.adm` | archimedes, electron | out |  |
| `.ads` | archimedes, electron | out |  |
| `.asc` | coco, dragon32 | out |  |
| `.bas` | atari800, coco, dragon32, enterprise | out |  |
| `.bbc` | archimedes, electron | out |  |
| `.bin` | arcadia, atari2600, atari5200, atari7800, atari800, channelf, coco, colecovision, dragon32, gamegear, intellivision, mastersystem, megadrive, ps2, sega32x, sg1000, snes, vectrex, videopac | out | atari2600 300, megadrive 311, snes 7 |
| `.bml` | satellaview, sufami | out |  |
| `.car` | atari5200, atari800 | → `atari800` |  |
| `.cas` | atari800, coco, dragon32, msx1, tvc | out |  |
| `.ccc` | coco, dragon32 | out |  |
| `.ccd` | pcengine, pcfx | out |  |
| `.chd` | 3do, amiga500, dreamcast, pcengine, pcfx, ps2, psp, psx, saturn, segacd | out | dreamcast 14, psx 84, saturn 4, segacd 50 |
| `.ciso` | gc, wii | out |  |
| `.cmd` | c64, pc98, x1 | out |  |
| `.col` | colecovision, msx1 | → `colecovision` |  |
| `.com` | atari800, enterprise | out |  |
| `.cqi` | adam, archimedes, electron | out |  |
| `.cqm` | adam, archimedes, electron | out |  |
| `.cso` | ps2, psp | → `psp` | psp 96 |
| `.cue` | 3do, amiga500, dreamcast, pcengine, pcfx, psx, saturn, segacd | out | segacd 4 |
| `.d2m` | c20, plus4 | out |  |
| `.d4m` | c20, plus4 | out |  |
| `.d6z` | c20, plus4 | out |  |
| `.d7z` | c20, plus4 | out |  |
| `.d82` | c20, plus4 | out |  |
| `.d88` | fm7, pc88, pc98, x1, x68000 | out |  |
| `.d8z` | c20, plus4 | out |  |
| `.dfi` | adam, archimedes, electron | out |  |
| `.dmk` | coco, dragon32 | out |  |
| `.dsd` | archimedes, bbcmicro, electron | out |  |
| `.dsk` | amstradcpc, apple2, coco, dragon32, enterprise, macintosh, msx1, oric, samcoupe, trs-80, tvc, zxspectrum | out | oric 5 |
| `.dup` | pc98, x1 | out |  |
| `.elf` | 3ds, wiiu | out |  |
| `.g41` | c20, plus4 | out |  |
| `.g4z` | c20, plus4 | out |  |
| `.g6z` | c20, plus4 | out |  |
| `.gcm` | gc, wii | out |  |
| `.gcz` | gc, wii | out |  |
| `.hdf` | amiga500, x68000 | out |  |
| `.hdm` | pc98, x1, x68000 | out |  |
| `.hfe` | adam, archimedes, electron | out |  |
| `.imd` | adam, archimedes, electron | out |  |
| `.img` | atarist, enterprise, ps2, psx, tvc, zxspectrum | out | psx 3 |
| `.ipf` | amiga500, atarist | out |  |
| `.iso` | 3do, gc, pcfx, ps2, psp, psx, segacd, wii | out | psp 16 |
| `.jvc` | coco, dragon32 | out |  |
| `.md` | megadrive, sega32x | → `megadrive` | megadrive 417 |
| `.mdf` | ps2, psx, saturn | out |  |
| `.mfi` | adam, archimedes, electron | out |  |
| `.mfm` | adam, archimedes, electron | out |  |
| `.mgt` | samcoupe, zxspectrum | → `samcoupe` |  |
| `.nbz` | c20, plus4 | out |  |
| `.nes` | fds, nes | → `nes` | nes 1991 |
| `.os9` | coco, dragon32 | out |  |
| `.p00` | c20, plus4 | out |  |
| `.pbp` | psp, psx | out | psp 1, psx 131 |
| `.pce` | pcengine, pcfx | → `pcengine` | pcengine 123 |
| `.rom` | atari2600, atari800, atarist, channelf, coco, colecovision, crvision, dragon32, intellivision, moto, msx1 | out | msx1 19 |
| `.rvz` | gc, wii | out |  |
| `.sg` | megadrive, sg1000 | → `sg1000` |  |
| `.sgx` | pcenginecd, supergrafx | → `supergrafx` |  |
| `.smd` | megadrive, sega32x | → `megadrive` | megadrive 370 |
| `.sms` | gamegear, mastersystem | → `mastersystem` | gamegear 8, mastersystem 334 |
| `.sna` | coco, dragon32, zxspectrum | out |  |
| `.ssd` | archimedes, bbcmicro, electron | out |  |
| `.tap` | amstradcpc, c64, enterprise, oric, zxspectrum | out |  |
| `.td0` | adam, archimedes, electron | out |  |
| `.tfd` | pc98, x1 | out |  |
| `.tzx` | zx81, zxspectrum | → `zxspectrum` |  |
| `.vdk` | coco, dragon32 | out |  |
| `.vfl` | c20, plus4 | out |  |
| `.x6z` | c20, plus4 | out |  |
| `.xdf` | pc98, x1, x68000 | out |  |

## Notes

- Some extensions in part 1 are general file types (`.hex`, `.jar`, `.lua`, `.tar`, `.voc`, `.swf`). They are unique only among the game systems; in a mixed collection they could be something else. They are not distributed.
- Laserdisc/Daphne counts as arcade and is not in the table.

## Decisions (2026-12-11)

1. Part 1 fits.
2. The cases of part 2 marked with → are assigned.
3. `.bin` is not assigned (too complex and error-prone); such games stay out and are listed in the info file.
4. The program may create folders the golden copy does not have yet (changes rule 6 of Merkliste 68).
