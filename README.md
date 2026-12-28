<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="Rom%20Cleanup%20Workbench/docs/logo/logo-banner-dark.jpg">
  <img src="Rom%20Cleanup%20Workbench/docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

<h1 align="center">Rom Cleanup Workbench</h1>

<h3 align="center"><em>Clean up once, scrape once, export everywhere.</em></h3>

Turns several ROM collections into one clean collection, and that into the right version for each of your devices. Free software for Windows and Linux, in six languages.

[Download](https://github.com/arved9926/rom-cleanup-workbench/releases/latest) · [Questions and ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions) · [Report a bug](https://github.com/arved9926/rom-cleanup-workbench/issues)

> **Beta version:** The program only reads your collections. Keep a backup anyway, and check an export before you rely on it.

## Does this sound familiar?

- The same game is on three cards, in four versions and under five names.
- One device wants `snes`, the next one `SFC`, and the pictures belong somewhere else each time.
- You scrape the same games again for every new card.
- The new card is smaller than the collection, and you pick by hand what goes along.

Rom Cleanup Workbench takes care of this in one place, and your collections stay as they are.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="Rom%20Cleanup%20Workbench/docs/logo/overview-dark.jpg">
  <img src="Rom%20Cleanup%20Workbench/docs/logo/overview.jpg" alt="The way at a glance: several collections come together in one view; from it the program builds one golden copy, and from the golden copy a version for each target platform">
</picture>

1. **Include your collections:** game folders and SD cards. The program only reads them.
2. **Decide:** Your rules decide which version of a game stays, for example USA before Japan. You can change every decision by hand.
3. **Build the golden copy:** one clean collection as a copy of its own, without the discarded duplicates and with uniform names. Missing pictures, videos and descriptions come from [ScreenScraper.fr](https://www.screenscraper.fr) or from a scraper of your choice.
4. **Export:** a version of its own for each device, with the right folders and media, tailored to your device's storage. You choose by platform, genre, stars or size.

If another collection comes along later, you go the same way again. Only what is new or has changed is added.

## For these systems

**Knulli / Batocera · muOS · Onion (Miyoo Mini) · RetroPie · Anbernic Linux (stock firmware) · Anbernic Android (folders for ES-DE)**

Is yours missing? Suggest it under [Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas).

## Getting started

1. Download the package from the [latest release](https://github.com/arved9926/rom-cleanup-workbench/releases/latest): `Setup.exe` or ZIP for Windows, AppImage for Linux. You do not need Python.
2. Windows warns at the first start, because the program is not signed: **More info**, then **Run anyway**.
3. Want to practise first? The start menu entry `Rom Cleanup Workbench - Tutorial` creates small collections with made-up games (on Linux with `--tutorial`).

| Language | Installation and first steps | Tutorial | User guide | Cheat sheet |
| :--- | :--- | :--- | :--- | :--- |
| English | [README](<Rom Cleanup Workbench/README.md>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Tutorial.pdf>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - User Guide.pdf>) | [PDF](<Rom Cleanup Workbench/docs/cheat-sheet.en.pdf>) |
| Deutsch | [README](<Rom Cleanup Workbench/README.de.md>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Tutorial (Deutsch).pdf>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Benutzerhandbuch.pdf>) | [PDF](<Rom Cleanup Workbench/docs/cheat-sheet.de.pdf>) |
| Italiano | [README](<Rom Cleanup Workbench/README.it.md>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Tutorial (Italiano).pdf>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Guida utente.pdf>) | [PDF](<Rom Cleanup Workbench/docs/cheat-sheet.it.pdf>) |
| Español | [README](<Rom Cleanup Workbench/README.es.md>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Tutorial (Español).pdf>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Guía del usuario.pdf>) | [PDF](<Rom Cleanup Workbench/docs/cheat-sheet.es.pdf>) |
| Français | [README](<Rom Cleanup Workbench/README.fr.md>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Tutoriel.pdf>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Guide utilisateur.pdf>) | [PDF](<Rom Cleanup Workbench/docs/cheat-sheet.fr.pdf>) |
| 日本語 | [README](<Rom Cleanup Workbench/README.ja.md>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - チュートリアル.pdf>) | [PDF](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - ユーザーガイド.pdf>) | [PDF](<Rom Cleanup Workbench/docs/cheat-sheet.ja.pdf>) |

## Good to know

- The program contains no games and downloads none.
- What do `[!]`, `(Rev A)` or a folder such as `fbneo` mean? A list explains the names of ROMs and folders: [English](<Rom Cleanup Workbench/docs/rom-names.md>) · [Deutsch](<Rom Cleanup Workbench/docs/rom-names.de.md>) · [Italiano](<Rom Cleanup Workbench/docs/rom-names.it.md>) · [Español](<Rom Cleanup Workbench/docs/rom-names.es.md>) · [Français](<Rom Cleanup Workbench/docs/rom-names.fr.md>) · [日本語](<Rom Cleanup Workbench/docs/rom-names.ja.md>)
- For ScreenScraper.fr you need a free account of your own there. Other sources are not supported at present; for those, point a scraper of your own at the golden copy.
- It chooses by your rules and does not check sets against DAT files yet, as RomVault or clrmamepro do. That is on the roadmap for the next major release, 0.60.
- It was programmed with [Claude Code](https://claude.com/claude-code).

## License

Copyright (C) 2026 M. Kärcher. Free software under the GNU General Public License, version 3 or later; see [LICENSE](LICENSE). Use at your own risk, without any warranty.
