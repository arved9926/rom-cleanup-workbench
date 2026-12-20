# Target systems: folder names and media layout

Research of 2026-12-11, state of the program: 0.50.1 (2026-12-20). This adds to the research of 2026-11-30, which split only the **folder names** into four families. It adds **how game information and media are stored**. A target system is defined by both.

## Axis 1: folder names (research of 2026-11-30)

| Family | Example | Used by |
|---|---|---|
| N1 Short lower-case names | `snes`, `megadrive` | Batocera, Knulli, RetroBat, REG-Linux, RetroPie, ES-DE, EmuDeck, RetroDECK, Recalbox, ArkOS, AmberELEC, ROCKNIX |
| N2 Upper-case short codes | `SFC`, `MD`, `PS` | Anbernic stock Linux, Miyoo stock, Onion, GarlicOS, TrimUI stock, CrossMix |
| N3 Display name with code | `Super Nintendo (SFC)` | MinUI, NextUI |
| N4 Free names | anything | muOS, Daijišhō, Pegasus, LaunchBox, Beacon |

## Axis 2: how information and media are stored

| Kind | How | Used by |
|---|---|---|
| M1 `gamelist.xml` in the platform folder, media in subfolders beside it, paths in the XML | `snes/gamelist.xml`, `snes/images/…`, `snes/videos/…`, `snes/manuals/…` | Batocera, Knulli, RetroBat, REG-Linux, ArkOS, AmberELEC, ROCKNIX; Recalbox (subfolder `media/`); RetroPie optionally |
| M2 Central store apart from the ROMs, by system and media type, matched by file name | `ES-DE/gamelists/snes/gamelist.xml`, `ES-DE/downloaded_media/snes/covers/<ROM>.png` | ES-DE (desktop and Android), EmuDeck, RetroDECK; RetroPie (`~/.emulationstation/gamelists`) |
| M3 One picture per game in a subfolder of the platform folder, matched by file name, no texts | `SFC/Imgs/<ROM>.png` | Anbernic stock Linux, GarlicOS, Onion (optionally with `miyoogamelist.xml`), MinUI (`.res/<ROM with extension>.png`), NextUI (`.media/`) |
| M4 Central catalogue per system, split into box art, preview and text | `MUOS/info/catalogue/<system>/box/<ROM>.png`, `…/preview/`, `…/text/<ROM>.txt` | muOS |
| M5 Own text file plus a media folder per game | `metadata.pegasus.txt`, `media/<game>/boxFront.png`, `video.mp4` | Pegasus |
| M6 Database inside the app, no file layout we can write | import per platform in the menu | Daijišhō, LaunchBox, Beacon |

The details for MinUI (`.res`) and NextUI (`.media`) come from user reports, not from official documentation.

## What the workbench covers today

| Target system in the program | Names | Media |
|---|---|---|
| Knulli / Batocera | N1 | M1 |
| RetroPie | N1 (names from RetroPie's `platforms.cfg`) | M1 |
| Anbernic Linux | N2 | M3 |
| Onion (Miyoo Mini) | N2 (Onion's own folders) | M3 |
| Anbernic Android (ES-DE) | N1 (ES-DE names) | M2 |
| muOS | N4 (names muOS itself maps to a core) | M4 (`box`, `preview`, `text`, `manual`) |

RetroPie and Onion are variants of Knulli / Batocera and Anbernic Linux: the same layout, folder names of their own. What exactly the export writes for each target system is in the [reference](reference.md) under "Exporting".

## What is still missing, most useful first

1. **MinUI / NextUI** (N3 + M3): one picture per game, like Anbernic Linux, but folder names `Display name (CODE)` and a different picture folder. Doable as a variant of Anbernic Linux.
2. **GarlicOS / Miyoo stock** (N2 + M3): like Anbernic Linux and Onion, with their own codes. Probably just another name table.
3. **ArkOS, Recalbox** (N1 + M1): close to Knulli / Batocera. Differences: some folder names; Recalbox puts the media into `media/`. The name lists of these two have not been checked yet.
4. **Pegasus** (N4 + M5): own text format. Only if needed.
5. **Daijišhō, LaunchBox, Beacon** (M6): a target system of their own is not worth it, their database is inside the app. Daijišhō takes the folders of the export for Anbernic Android.

## Result

The four families of folder names hold. For storing media there are six kinds, two of which (M5, M6) hardly matter for us. The workbench covers the other four (M1 to M4) with six target systems. What is still missing are, apart from Pegasus, variants of the ones we have.

## Sources

- [muOS: Artwork](https://muos.dev/help/artwork), [muOS: Structure](https://muos.dev/help/structure)
- [muOS: Catalogue](https://muos.dev/installation/catalogue)
- [Onion: Scraping](https://onionui.github.io/docs/advanced/scraping), [Onion: FAQ](https://onionui.github.io/docs/faq)
- [MinUI Starter Guide](https://retrogamecorps.com/2025/10/24/minui-starter-guide/)
- [ES-DE General Guide (RetroDECK)](https://retrodeck.readthedocs.io/en/latest/wiki_frontend_guides/es-de/esde-guide/), [RetroDECK folders](https://retrodeck.readthedocs.io/en/latest/wiki_management/retrodeck-folders/)
- [Pegasus: Asset searching](https://pegasus-frontend.org/docs/user-guide/meta-assets/), [Pegasus: Metadata file format](https://pegasus-frontend.org/docs/dev/meta-syntax/)
- [Garlic/Onion Skraper mix](https://github.com/ebzero/garlic-onion-skraper-mix)
- Research of 2026-11-30 (folder names) with its sources
