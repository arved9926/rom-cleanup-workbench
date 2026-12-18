<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

**English** · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

Turns several ROM collections into one clean copy, the golden copy, and that into the right version for each device. What it is about, and the way as a picture: [front page of the project](../README.md).

> **Alpha version:** The program only reads your collections. Keep a backup anyway, and check an export before you rely on it.

**On this page:** [Installation](#installation) · [First steps](#first-steps) · [What the program can do](#what-the-program-can-do) · [Target systems](#target-systems) · [Important keys](#important-keys) · [Help](#help)

**Further reading:** tutorial ([PDF](<docs/Rom Cleanup Workbench - Tutorial.pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial.docx>)) · user guide ([PDF](<docs/Rom Cleanup Workbench - User Guide.pdf>) · [Word](<docs/Rom Cleanup Workbench - User Guide.docx>)) · [reference](docs/reference.md) with all rules, keys and settings

## Installation

The finished packages are with the [latest release](https://github.com/arved9926/rom-cleanup-workbench/releases/latest) under **Assets**. You do not need Python for them. `<Version>` stands for the number, such as `0.50`.

### Windows

1. Download `RomCleanupWorkbench-<Version>-Setup.exe` and double-click it.
2. Windows warns the first time, because the program is not signed: **More info**, then **Run anyway**.
3. Start Rom Cleanup Workbench from the start menu.

You need no administrator rights. It also works without the setup: unpack `RomCleanupWorkbench-<Version>.zip` and start `RomCleanupWorkbench.exe`.

### Linux

The packages run on x86_64 PCs, under the common distributions from about 2022 on. The window and the terminal version are both included.

**AppImage, a single file:**

```bash
chmod +x RomCleanupWorkbench-*.AppImage
./RomCleanupWorkbench-*.AppImage
```

If `libfuse.so.2` is missing, install `libfuse2` (on Ubuntu from 24.04 on `libfuse2t64`) or start with `--appimage-extract-and-run`.

**tar.gz, with a menu entry:**

```bash
tar -xzf rom-cleanup-workbench-*.tar.gz
./rom-cleanup-workbench/install.sh
```

Over SSH the terminal version starts by itself, otherwise with `--tui`.

### Docker on a NAS

The terminal version runs in the container. There is no finished image yet; you build it from the source code:

```bash
cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
sudo docker build -t rom-cleanup-workbench .
sudo sh workbench-docker.sh -m /volume1/games/Test /volume1/games/Test/Game-Repository
```

- `-m` names the folder that holds the collections and the game repository. The container sees only the folders you give it.
- **ScreenScraper** works here only with developer credentials of your own, because only the finished packages hold the program's access.
- The program does not open a game repository in the container that was created under Windows. Create one of its own there.

### New version

On Windows run the new setup, on Linux replace the old file or folder. Settings and game repositories stay.

## First steps

The best way to get to know the program is the **tutorial**: the start menu entry `Rom Cleanup Workbench - Tutorial` (on Linux `--tutorial`) creates practice collections with made-up games. Then with your own games:

1. **Open:** Choose the folder with your platform folders (`nes`, `snes`, `psx` …). Beside it the program creates a *game repository*; everything it writes goes there.
2. **Include further collections:** with `Collections...`, for example the card of a device.
3. **Scan:** with `Scan ▾` → `All`. The first time takes longest; after that the program reads only what is new or has changed.
4. **Check:** `Enter` opens a platform and shows what is discarded. `k` keeps a game, `x` discards it.
5. **Build the golden copy:** `F12`. Your collections stay unchanged.
6. **Load pictures and descriptions:** `g` shows the golden copy; click `Scrape...` there. After that `F12` brings the new data into the golden copy.
7. **Export:** `Export...` on the same page. A trial run shows beforehand what is copied and how much space it takes.

## What the program can do

### Duplicate games

- It recognizes the same game in spite of different spellings: `Pac-Man` and `Pac Man`, `Final Fantasy VII` and `Final Fantasy 7`.
- It chooses by region, language and version number. You set the order; the preset is USA, Europe, no region, Japan, Beta.
- If you like, it also discards files with certain words in the name, such as `Hack` or `Proto`.
- What belongs together stays together: several discs of a game, or `.cue` and `.bin`.

It does not check sets against DAT files; programs such as RomVault or clrmamepro are for that.

### Golden copy

- Platforms that lie in several folders (`genesis` and `megadrive`) go into one.
- Game information and media from several collections complete each other.
- Another run copies only what is new or has changed.

### Pictures and descriptions

- **ScreenScraper.fr:** You need a free account of your own; enter it under `Settings...` → `ScreenScraper...`. Only gaps are filled, your own information stays. You can stop at any time, continue later and take everything back.
- **Other sources** are not supported at present. For those, point a scraper of your own such as Skraper or ARRM at the folder `Golden Copy`. The next `F12` takes over what it added there.

### Profiles for your devices

- A profile chooses what goes to a device: by platform, genre, year of the console, stars or maximum size, for example *consoles before 2000, at most 32 GB*.
- BIOS files and the parent sets of arcade clones go along by themselves.
- You leave out single games in the game view with `Exclude from export`.
- The export does not overwrite saved games on the device.

## Target systems

| System | Folder names | Pictures and game information |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` and `Media` |
| **RetroPie** | as Batocera, with RetroPie's own names | `gamelist.xml` and `Media` |
| **muOS** | `snes`, `wsc` | catalogue of muOS: box, preview, manual, text |
| **Onion (Miyoo Mini)** | `FC`, `PS` | one picture per game in `Imgs`; no ports, no ScummVM |
| **Anbernic Linux** (stock firmware) | `SFC`, `MD`, `PS` | one picture per game in `Imgs` |
| **Anbernic Android** | names of ES-DE: `snes`, `genesis` | `gamelists` and `downloaded_media` of ES-DE |

Daijišhō and the RGLauncher take the folders of Anbernic Android too. The details are in the [research on the target systems](docs/target-systems-research.md) and in the [table of file extensions](docs/extensions-table.md).

## Important keys

| Where | Key | Effect |
| :--- | :--- | :--- |
| everywhere | `F1` or `?` | show all keys |
| overview | `Enter` | open the platform |
| overview | `r` / `a` / `d` | scan one platform / scan all / deep scan |
| overview | `F12` | build or update the golden copy |
| overview | `g` | view the golden copy |
| platform | `k` / `x` | keep / discard |
| platform | `1` / `2` / `3` | discarded alternatives / games not included / all games |
| golden copy | `p` / `+` / `e` | switch profile / new / edit |
| golden copy | `b` | export |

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

- Idea: M. Kärcher
- Programming: Claude Code
- Game information and media on request - from [ScreenScraper.fr](https://www.screenscraper.fr) and its users
