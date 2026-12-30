<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

<h1 align="center">Rom Cleanup Workbench</h1>

<h3 align="center"><em>Clean up once, scrape once, export everywhere.</em></h3>

**English** · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

Turns several ROM collections into one clean copy, the golden copy, and that into the right version for each device. What it is about, and the way as a picture: [front page of the project](../README.md).

> **Beta version:** The program only reads your collections, but it is still being tested. So keep a backup, and check an export before you rely on it.

**On this page:** [Installation](#installation) · [First steps](#first-steps) · [What the program can do](#what-the-program-can-do) · [Target systems](#target-systems) · [Important keys](#important-keys) · [Help](#help)

**Further reading:** tutorial ([PDF](<docs/Rom Cleanup Workbench - Tutorial.pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial.docx>)) · user guide ([PDF](<docs/Rom Cleanup Workbench - User Guide.pdf>) · [Word](<docs/Rom Cleanup Workbench - User Guide.docx>)) · [Cheat sheet](docs/cheat-sheet.en.pdf) · [reference](docs/reference.md) with all rules, keys and settings

## Installation

The finished packages are with the [latest release](https://github.com/arved9926/rom-cleanup-workbench/releases/latest) under **Assets**. You do not need Python for them. `<Version>` stands for the number, such as `0.55.1`.

### Windows

1. Download `RomCleanupWorkbench-<Version>-Setup.exe` and double-click it.
2. Windows warns the first time, because the program is not signed: **More info**, then **Run anyway**.
3. Start Rom Cleanup Workbench from the start menu.

You need no administrator rights. It also works without the setup: unpack `RomCleanupWorkbench-<Version>.zip` and start `RomCleanupWorkbench.exe`.

### Linux

The AppImage is a single file and runs on x86_64 PCs, under the common distributions from about 2022 on ([which ones exactly](docs/reference.md#installation)). The window and the terminal version are both included. Put the file into a folder where it can stay, open a terminal there and start it, here for version 0.55.1:

```bash
chmod +x RomCleanupWorkbench-0.55.1-x86_64.AppImage
./RomCleanupWorkbench-0.55.1-x86_64.AppImage
```

On the first start the program asks whether it should add itself to the desktop menu.

Over SSH the terminal version starts by itself, otherwise with `--tui`.

### Docker on a NAS

On a NAS the terminal version runs in a container that you build from the source code. ScreenScraper.fr is not supported in the container at present, because only the finished packages hold the access for it. The steps are in the [user guide](<docs/Rom Cleanup Workbench - User Guide.pdf>), section 6.3, and in the [reference](docs/reference.md#docker-for-example-on-a-synology).

### New version

On Windows run the new setup, on Linux start the new file once: the menu entry follows by itself. Settings and game repositories stay.

## First steps

The best way to get to know the program is the **tutorial**: the start menu entry `Rom Cleanup Workbench - Tutorial` (on Linux `--tutorial`) creates practice collections with made-up games. Then with your own games:

1. **Open:** Choose the folder with your platform folders (`nes`, `snes`, `psx` …). On the same page you decide where the *game repository* goes; it holds everything the program writes.
2. **Include further collections:** with `Include more collections...`, for example the card of a device.
3. **Scan:** with `Scan ▾` → `All`. The first time takes longest; after that the program reads only what is new or has changed.
4. **Check:** `Enter` opens a platform and shows what is discarded. `k` keeps a game, `x` discards it.
5. **Build the golden copy:** `F12`. Your collections stay unchanged.
6. **Load pictures and descriptions:** `g` shows the golden copy; click `Scrape...` there. After that `F12` brings the new data into the golden copy.
7. **Export:** On the third page, `Devices` (`b`), create a device with `New device`, then click `Update`. Preparing the export shows beforehand what is copied and how much space it takes.

## What the program can do

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/overview-dark.jpg">
  <img src="docs/logo/overview.jpg" alt="The way at a glance: several collections come together in one view; from it the program builds one golden copy, and from the golden copy a version for each target platform">
</picture>

### Duplicate games

- It recognizes the same game in spite of different spellings: `Pac-Man` and `Pac Man`, `Final Fantasy VII` and `Final Fantasy 7`, `The Simpsons` and `Simpsons, The`.
- It chooses by region, language and version number. You set the priority; the preset is USA > Europe > no region > Japan > Beta. Version 2.1 of a game wins over version 1.0.
- If you like, it also discards files with certain words in the name, such as `Hack`, `Chinese` or `Proto`, and with them sometimes a whole game.
- What belongs together stays together: several discs of a game, or `.cue` and `.bin`.

### Golden copy

- Platforms that lie in several folders (`genesis` and `megadrive`) go into one.
- Game information and media from several collections complete each other.
- Another run copies only what is new or has changed.

### Pictures and descriptions

- **ScreenScraper.fr:** You need a free account of your own with the provider; enter it under `Settings...` → `ScreenScraper...`. Only gaps are filled, your own information stays. You can stop at any time, continue later and take everything back.
- **Other scraping sources** are not supported at present. For those, point a scraper of your own such as Skraper or ARRM at the folder `Golden Copy`. The next `F12` takes over what it added there.

### Your devices

- Each of your devices, a card or a console, has its own rules for what it gets from the golden copy: by platform, genre, year of the console, stars or maximum size, for example *consoles before 2000, genre adventure, at least 3 stars, at most 32 GB*.
- The page `Devices` shows for each device whether it is connected, how much space is left and what changes with the next export.
- The program recognizes a card by an ID in the folder `.rcw`, even at another drive letter. It writes nothing on the card of another device.
- BIOS files and the parent sets of arcade clones go along by themselves.
- `x` in the golden copy locks a game for all devices; `x` in the games of a device leaves it out only there.
- The export does not overwrite saved games on the device.

## Target systems

| System | Folder names | Pictures and game information |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` and `Media` |
| **RetroPie** | as Batocera, with RetroPie's own names | `gamelist.xml` and `Media` |
| **muOS** | `snes`, `wsc` | catalogue of muOS: box, preview, text |
| **Onion (Miyoo Mini)** | `FC`, `PS` | one picture per game in `Imgs`; no ports, no ScummVM |
| **Anbernic Linux** (stock firmware) | `SFC`, `MD`, `PS` | one picture per game in `Imgs` |
| **Anbernic Android** | names of ES-DE: `snes`, `genesis` | `gamelists` and `downloaded_media` of ES-DE |
| **Anbernic Android (RGLauncher)** | as Anbernic Android | `gamelist.xml` and `images` in the platform folder |

Daijišhō takes the folders of Anbernic Android too. The details are in the [research on the target systems](docs/target-systems-research.md) and in the [table of file extensions](docs/extensions-table.md).

What `[!]`, `(Rev A)` or a folder such as `fbneo` mean is explained in [What the names of ROMs and folders mean](docs/rom-names.md).

## Important keys

| Where | Key | Effect |
| :--- | :--- | :--- |
| everywhere | `F1` or `?` | show all keys |
| collection | `Enter` | open the platform |
| collection | `r` / `a` / `d` | scan one platform / scan all / deep scan |
| collection | `F12` | sync the golden copy |
| collection | `g` | view the golden copy |
| collection | `/` / `L` | search games on all platforms / filters |
| platform | `k` / `x` | keep / discard |
| platform | `t` | swap version: the marked file instead of the one kept |
| platform | `1` / `2` / `3` | discarded alternatives / games not included / all games |
| golden copy | `x` / `k` | lock a game for every export / free it |
| golden copy | `z` | pictures or list |
| devices | `+` / `e` / `b` | new / edit / update |

All keys, command line options and rules are in the [reference](docs/reference.md).

## Help

- **Questions:** [Discussions, Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a)
- **Ideas and missing systems:** [Discussions, Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas)
- **Bugs:** [open an issue](https://github.com/arved9926/rom-cleanup-workbench/issues), please with your system, the version, the target device and the steps that led to the bug

Please do not share ROMs or BIOS files there, or links to them.

## Developing it further

The program was written with [Claude Code](https://claude.com/claude-code), and you can develop it further the same way: clone the repository, start `claude` in it and describe what should change. The tests run with `python -m unittest` in the folder `Rom Cleanup Workbench`. How to start from the source code and build the packages is described in the [reference](docs/reference.md).

## License and credits

Copyright (C) 2026 M. Kärcher. Free software under the GNU General Public License, version 3 or later; see [LICENSE](../LICENSE). Use at your own risk, without any warranty. Keep a backup of your collection.

- Idea and concept: M. Kärcher
- Programming: Claude Code
- Game information and media on request - from [ScreenScraper.fr](https://www.screenscraper.fr) and its users
