<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="Rom%20Cleanup%20Workbench/docs/logo/logo-banner-dark.jpg">
  <img src="Rom%20Cleanup%20Workbench/docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

Turns one or several unsorted or partly overlapping ROM collections into one clean collection, the golden copy, and from it a version of its own for each device. Your collections are only read. A window for Windows and Linux, a terminal version for Linux, a UI in English, German, Italian, Spanish, French and Japanese.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="Rom%20Cleanup%20Workbench/docs/logo/overview-dark.jpg">
  <img src="Rom%20Cleanup%20Workbench/docs/logo/overview.jpg" alt="The way at a glance: several unsorted repositories come together in the Collections View; from it the program builds one golden copy, and from the golden copy a version for each target platform">
</picture>

- **Repositories:** You begin with your collections, for example one of your own, the card of a device and a ROM pack. They are often unsorted and hold many games several times. You include them; the program only reads them and changes nothing in them.
- **Collections View:** Here you see all collections in one view, ordered by platform. Your rules decide which version of a game stays, for example USA before Japan, and you can change every decision by hand. Up to here everything is only a plan.
- **Golden copy:** `F12` builds the one clean collection from the plan, as a copy of its own in the game repository: without the discarded duplicates, with uniform names, game information and media. Missing pictures and descriptions are fetched here from [ScreenScraper.fr](https://www.screenscraper.fr), the only source supported at present, or added with a dedicated scraper of your own that you point at the golden copy.
- **Target platforms:** The export (`b`) makes a version of its own from the golden copy for each device, with the folder names and media the device expects. If you like, a target profile chooses what goes along, for example only certain platforms, genres or a maximum size.

If another collection comes along later, you go the same way again: include, check, `F12`, export. Golden copy and export then only copy what is new or has changed.

**Important:** This is still an alpha version. The program does not write into your collections, but keep a backup of them, and check the golden copy and the exports before you put them on a device.

The documentation is the user guide (PDF): [English](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - User Guide.pdf>) · [Deutsch](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Benutzerhandbuch.pdf>) · [Italiano](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Guida utente.pdf>) · [Español](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Guía del usuario.pdf>) · [Français](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - Guide utilisateur.pdf>) · [日本語](<Rom Cleanup Workbench/docs/Rom Cleanup Workbench - ユーザーガイド.pdf>)

## Quick start

Take an installation package from the [latest release](https://github.com/arved9926/rom-cleanup-workbench/releases/latest), no Python needed: `RomCleanupWorkbench-<version>-Setup.exe` for Windows (the window), the AppImage or the `.tar.gz` for Linux (window and terminal version). The user guide explains the installation step by step in chapter 6. Then start the program and choose the folder with your games.

### From the source code

Install Python 3.10 or newer, then download this repository (**Code → Download ZIP**, unpack it and rename the folder `rom-cleanup-workbench-main` to `rom-cleanup-workbench`) or clone it with Git.

On Windows, the window needs no further packages:

```powershell
cd "rom-cleanup-workbench\Rom Cleanup Workbench"
python rom_cleanup_workbench.py "D:\Games"
```

On Linux, the terminal version needs Textual in a virtual environment:

```bash
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
python3 -m venv ~/venvs/rom-cleanup-workbench
~/venvs/rom-cleanup-workbench/bin/pip install textual==8.2.8
~/venvs/rom-cleanup-workbench/bin/python rom_cleanup_workbench.py ~/roms
```

The shipped settings: English, priority USA > Europe > none > Japan > Beta, no delete keywords. Change them in the program with `s`. The user guide explains the keys and all rules.

## License

Copyright (C) 2026 M. Kärcher. Free software under the GNU General Public License, version 3 or later; see [LICENSE](LICENSE). Use at your own risk: there is no warranty. Keep a backup of your ROM collection.

Programming: Claude Code. You can develop the program further with Claude Code yourself; the user guide shows how.
