<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

**English** · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

**User guide with screenshots:** [PDF](<docs/Rom Cleanup Workbench - User Guide.pdf>) · [Word](<docs/Rom Cleanup Workbench - User Guide.docx>)

**Tutorial to get started** (eleven lessons on a practice collection created by `make_tutorial_collection.py`): [PDF](<docs/Rom Cleanup Workbench - Tutorial.pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial.docx>)


Finds duplicate ROM files in a directory by game name and puts everything that should stay into a clean copy, the golden copy. Your collection is only read.
Requires Python 3.10 or newer. The window needs no additional packages; the terminal version for Linux needs Textual (see [Terminal version (Linux)](#terminal-version-linux)).
The program speaks English, German, Italian, Spanish, French and Japanese (see [Language](#language)).

**Important:** The program only reads your collection; what it writes goes into the game repository beside it (database, golden copy). Merging (`j`), renaming (`F2`) and normalizing (`v`) are only planned and carried out in the golden copy; enriching from other collections notes information and media in the database. The export (`b`) reads the golden copy. The program writes nothing into the collection.

## Installation

You do not need a GitHub account. Every command stands in a box of its own; type it as shown and press Enter.

### Windows

**Easiest: the installer.** A release has `RomCleanupWorkbench-<version>-Setup.exe` next to the source code. A double click installs the window without Python and without administrator rights into `%LOCALAPPDATA%\Programs`, with an entry in the Start menu, a desktop shortcut if you like and an entry under “Installed apps”; the setup speaks the program's six languages. The settings then lie in `%APPDATA%\Rom Cleanup Workbench`; uninstalling leaves them and every game repository in place. Without the setup it also works with `RomCleanupWorkbench-<version>.zip`: unpack it and start `RomCleanupWorkbench.exe`. Windows warns at the first start because the program is not signed (“Windows protected your PC”): More info, then Run anyway. The terminal version is not included; if you want it on Windows, install as described below.

Type all commands in PowerShell.

1. **Check whether Python is installed:**

   ```powershell
   python --version
   ```

   - **It shows `Python 3.10` or higher:** Python is there, go on with step 2.

   - **It shows an error or an older version:** Download Python 3.10 or newer from [python.org/downloads](https://www.python.org/downloads/) and install it. If the installer offers “Add python.exe to PATH”, tick that option. `tkinter` for the window comes with it. Then open a new PowerShell window and check again.

2. **Check whether Git is installed:**

   ```powershell
   git --version
   ```

   - **It shows a version number, for example `git version 2.47.0`:** Download the program with Git:

     ```powershell
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **It shows an error:** Download the program as a ZIP file. In the browser, on the [GitHub page](https://github.com/arved9926/rom-cleanup-workbench), choose **Code** and then **Download ZIP**; then unpack the file with the right mouse button (**Extract All...**) and rename the folder `rom-cleanup-workbench-main` to `rom-cleanup-workbench`. Or in PowerShell, command by command:

     ```powershell
     Invoke-WebRequest https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -OutFile rom-cleanup-workbench.zip
     ```

     ```powershell
     Expand-Archive rom-cleanup-workbench.zip -DestinationPath .
     ```

     ```powershell
     Rename-Item rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **Change to the program folder:**

   ```powershell
   cd "rom-cleanup-workbench\Rom Cleanup Workbench"
   ```

   The window needs no further packages. Only if you want the terminal version on Windows, also install Textual:

   ```powershell
   python -m pip install textual==8.2.8
   ```

### Linux

**Easiest: the installation package.** A release has two packages for PCs with x86_64 (the usual PCs and laptops) next to the source code; they run on the common distributions from about 2022 on (Ubuntu, Mint, Debian, Fedora, openSUSE, Arch …) and need neither Python nor Textual. With a graphical display the program opens the window, over SSH or on the console the terminal version. The settings lie in `~/.config/rom-cleanup-workbench`.
- `RomCleanupWorkbench-<version>-x86_64.AppImage`: one single file. Make it executable with `chmod +x RomCleanupWorkbench-*.AppImage`, then start it. If the system lacks FUSE (a message with “libfuse.so.2”), either install the package `libfuse2` (on Ubuntu from 24.04 on `libfuse2t64`) or start it with `--appimage-extract-and-run`.
- `rom-cleanup-workbench-<version>-linux-x86_64.tar.gz`: unpack it with `tar -xzf rom-cleanup-workbench-*.tar.gz`, then start `./rom-cleanup-workbench` in the unpacked folder. `./install.sh` sets up an entry in the desktop's menu and the command `rom-cleanup-workbench`, only for you and without sudo; `./install.sh --remove` takes both away again.

If you prefer to work with the source code, install as follows.

Type all commands in a terminal. The examples are for Debian and Ubuntu.

1. **Check whether Python is installed:**

   ```bash
   python3 --version
   ```

   - **It shows `Python 3.10` or higher:** Python is there, go on with step 2.

   - **It shows an error or an older version:** Install Python:

     ```bash
     sudo apt install python3 python3-venv
     ```

   The package `python3-tk` is only needed if you want the window instead of the terminal version on Linux with a graphical display.

2. **Check whether Git is installed:**

   ```bash
   git --version
   ```

   - **It shows a version number:** Download the program with Git:

     ```bash
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **It shows an error:** Download the program as a ZIP file and unpack it, command by command:

     ```bash
     sudo apt install wget unzip
     ```

     ```bash
     wget https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -O rom-cleanup-workbench.zip
     ```

     ```bash
     unzip rom-cleanup-workbench.zip
     ```

     ```bash
     mv rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **Change to the program folder:**

   ```bash
   cd "rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

4. **Install Textual in a virtual environment:**

   ```bash
   python3 -m venv ~/venvs/rom-cleanup-workbench
   ```

   ```bash
   ~/venvs/rom-cleanup-workbench/bin/pip install textual==8.2.8
   ```

### Docker (for example on a Synology)

On a NAS with Docker, on a Synology the Container Manager, the terminal version runs in a container of its own. Then you need neither Python nor Textual on the NAS; the container brings both and sees only the folders you give it. You type the commands over SSH; Docker needs `sudo` there.

1. **Bring the program to the NAS,** with `git clone` as under Linux or as a ZIP file, unpacked under Windows and copied into a share. Then change into the program folder, for example:

   ```bash
   cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

2. **Build the image** (once, and after every new version of the program); shorter with `sh rebuild-container.sh`, which builds in the program folder from anywhere, asks for `sudo` and clears away the old image afterwards:

   ```bash
   sudo docker build -t rom-cleanup-workbench .
   ```

3. **Start** with the script `workbench-docker.sh` and the folder the program is to open (a game repository or a collection). `-m` gives the container further folders, such as the folder in which collections and game repository lie side by side. Shorter: `sh start-container.sh` with the same arguments; without arguments it takes them from `start-container.conf` next to it (one argument per line, such as `-m` and below it the folder), which lies only on the NAS and does not belong in the repository:

   ```bash
   sudo sh workbench-docker.sh -m /volume1/games/Test /volume1/games/Test/Game-Repository
   ```

The script mounts every folder under its own path, because the database remembers paths that have to fit again at the next start. Without a folder the program opens the one opened last; it must then be given with `-m`. The settings and `redundanz_config.json` lie in `~/.rom-cleanup-workbench` of the user who calls `sudo` (another place with `WORKBENCH_CONFIG=…`), because the program itself lies in the image. The program runs with this user's user ID, so golden copy and exports belong to that user and not to `root`. Without the script the same holds: `docker run -it` with `--user`, a folder for `/config` and every folder under its own path.

A game repository created under Windows does not belong in the container: it knows the collection under a Windows path (`O:\…`), and the program does not open it there. Create one of its own for the container by opening the collection in the container.

## Usage

### Windows

Open a terminal (for example PowerShell) in the folder `Rom Cleanup Workbench` and start the program with the folder of your games:

```powershell
cd "rom-cleanup-workbench\Rom Cleanup Workbench"
```

```powershell
python rom_cleanup_workbench.py "D:\Games"
```

Without a folder the program opens the folder chosen last again, a `roms` folder with its overview, any other directly; the first time the window asks for one. For the terminal version, add `--tui`.

### Linux

Change to the folder `Rom Cleanup Workbench` and start the program with the Python of the virtual environment and the folder of your games:

```bash
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
```

```bash
~/venvs/rom-cleanup-workbench/bin/python rom_cleanup_workbench.py ~/roms
```

Without a graphical display, for example over SSH, the terminal version starts by itself. With a graphical display, the window opens (this needs `python3-tk`); with `--tui`, the terminal version starts anyway. More under [Terminal version (Linux)](#terminal-version-linux).

### What happens then

The program opens the analysis window and shows everything there; it prints nothing in the terminal and asks nothing there. Questions, messages and the folder choice also appear inside the window, in the language of the program, never as Windows popups; Enter chooses the preselected button and Esc answers No. Without a directory, the window asks for the folder. Files are only deleted after the confirmation in the window. **Deleted files do not go to the Recycle Bin.**

| Option | Effect |
| --- | --- |
| `--review all` | opens the window with `To delete` for this start |
| `--priority USA Europe Japan none` | set the priority for this run |
| `--delete-tag Hack Hacks Proto` | set the delete keywords for this run |
| `--config file.json` | use a different configuration |
| `--report-only` | without window: only print the report in the terminal |
| `--yes` | without window: update the golden copy of the game repository without asking; the collection is only read. A folder without a game repository gets a message |
| `--scan-all` | without window: scan every platform folder of the collection into the database of its game repository (give the game repository or the `roms` folder); deletes nothing |
| `--deep-scan` | with `--scan-all`: deep scan, read every file again instead of only new and changed ones (`--full` still works) |
| `--all` | with `--report-only`: also show games without marked files |
| `--tui` | use the terminal version instead of the window (automatic on Linux without a graphical display) |
| `--ascii` | terminal version with ASCII characters only (automatic on the Linux console); implies `--tui` |

The command line options and their help (`--help`) are always in English.

The tests run with `python -m unittest`.

## The collection: many platforms and the database

Usually the games lie in one common folder, split by platform, such as `roms/nes`, `roms/snes`, `roms/n64`. If you choose this `roms` folder or its game repository (see below), the program shows the **overview** of all platforms. From then on it starts without a folder always with the overview of the game repository used last, even if a platform was open last or you chose a platform folder directly; it is remembered when choosing and at every close. A `roms` folder is a folder that already has a game repository or a database of version 0.24, or that holds no ROM files itself but subfolders. Side files such as `info.txt`, pictures or PDFs do not count as ROM files. The program opens a platform folder only as part of its collection. Any other folder it turns down with a message: it no longer analyzes a single folder without a collection.

**The game repository.** The program writes nothing into your collection. Everything it writes lies in a folder of its own beside it, the game repository:

```
Game-Repository/
+--- Originals/     your collection (the roms folder); only read, may also lie somewhere else
+--- Database/      repository.json (where the collection lies) and the database with scans, marks and plan
+--- Golden Copy/   built by the program (F12): only what is kept, standard names, a new gamelist.xml
+--- Targets/       only on request (b): Batocera/roms, Anbernic Linux/Roms, Anbernic Android/ROMs
```

**The plan.** What you decide is kept as a plan in the database and takes effect only in the golden copy: marks (`x`, `k`), merges (`j`, `v`), names (`F2`), systems (`t`), edited (`e`) and enriched game information. Every part can be taken back: `x`/`k` again, `j` on the folder that goes into another, `F2` with an empty field, `t` with an empty field, `Collections...` → `Remove` with *Take back*. `F12` builds the golden copy from it, `b` the exports from the golden copy.

If you choose a `roms` folder that has no game repository yet, the program asks whether to create one and suggests a folder next to the collection: `Game-Repository` (or `Game-Repository <name>` if that exists already). If the `roms` folder is called `Originals`, it is the folder around it. `Create` takes the suggestion, `Elsewhere...` chooses another folder, `Cancel` creates nothing. Then it asks for a name for the game repository; suggested is the name of the `roms` folder (or of the folder around it if it is called `roms` or `Originals`). The name is kept in `repository.json` and shown in the title row and in the menu for switching. The game repository must not lie inside the collection itself. If the collection lies in the game repository, its path is kept relative in `repository.json`, otherwise in full; so it can also lie on another drive. The title row of the overview names both folders: `Game repository: …   Collection: …`.

**A game repository stays on its operating system.** `repository.json` notes whether it was created under Windows or under Linux; for older ones it follows from the path of the collection (`O:\…` or `\\NAS\…` means Windows, `/volume1/…` means Linux). The paths in it fit only on their own system, and the program does not translate them. If you open a game repository of the other system, the program refuses it with a message, in the window, in the terminal version and on the command line. It does not create a new one in its place either, and `repository.json` stays unchanged. If the collection lies in the game repository, so that its path is stored relative, it works on both systems. To test under Linux, copy the collection and create a game repository of its own there.

**Several game repositories.** The program remembers every game repository it has opened. Once at least two are known, `f` (or `Folder...`) in the overview first shows a small menu with their names; a click opens the chosen one, `Other...` chooses a folder as before. A game repository that no longer exists is left out of the menu. In a platform `Esc` leads to the overview first; switching happens there.

**Moving on from 0.24.** Up to version 0.24 the database lay in the hidden folder `.rom_cleanup_workbench` of the `roms` folder. When the game repository is created it is copied completely into `Database`, with all scans, changes by hand and own settings; no new scan is needed. The old one stays and is no longer used; a message says you may delete it.

**The database.** The SQLite database in the folder `Database` stores the results of every scan: files, sizes, change times, the contents of ZIPs with checksums. From these the program works out the decisions again in a moment when a platform is opened. Changed settings therefore take effect at once, without a new scan. Besides, it holds the changes by hand (`k`/`x`), the own settings of single platforms and the plan. The folder is what counts: if a platform folder no longer exists, the overview drops everything the database knew about it when it opens, own settings and `no games` included. A new folder of the same name then starts from scratch. A folder renamed in Explorer starts from scratch as well; `F2` sets the name in the golden copy without renaming the folder. If the `roms` folder itself cannot be reached, a network drive without connection say, nothing is dropped.

**The overview** shows for each platform: files and games; under `Delete` the additional ROMs marked for deletion (`addl. ROMs`) and the games of which no file would be left (`full game`); under `Metadata` how complete the game information is (`complete`) and the entries of the `gamelist.xml` that were not taken over (`orphaned`); then the last scan and the state (`not scanned`, `current` or `changed` if files were added, removed or changed since), with the total below. A line separates the total from the platforms; the state `changed` is shown in yellow (in the window the whole row). A click on the heading `Platform`, `Files`, `Games`, `addl. ROMs`, `full game`, `complete` or `orphaned` sorts by it, a second click the other way round; an arrow shows the direction, the total stays at the bottom, platforms without numbers come last, and the choice is remembered. The platforms are grouped by manufacturer: a green heading row names the manufacturer, for example Nintendo, Sega or Sony, with the sums of its platforms, and its platforms stand indented below it. The manufacturers follow the alphabet; arcade emulators for many makers (MAME, FinalBurn), fantasy consoles, PC, and engines and ports form groups of their own, and folders of no known manufacturer come last under `Other`. Sorted by platform, a manufacturer's platforms follow the year their console came out, the oldest first (`nes`, `gb`, `snes`, `n64`); a second click turns this round, and engines and ports without a year follow by name. Sorted by a number column, the number applies within each manufacturer. In the window a manufacturer can be closed with the arrow in front of its name.

**Every platform as a group.** Every platform stands as a heading row with the name it gets in the golden copy and its numbers; below it, indented, stand its folders, first its own with the name of its collection, then those that go into it, such as `tg16cd`, below it `BUDZ71: tg16cd  → tg16cd`, or `pcenginecd`, below it `BUDZ71: pcenginecd  → pcenginecd` and `35XXPro: PCECD  → pcenginecd`. An own folder stands with the name of the `roms` folder, one of an included collection with that collection's short name. The row of the own folder shows, like the folders that go into the platform, its own files, its last scan and its state; games, deletions and metadata are decided by the rules across all folders of the platform, they stand in the heading row, as does the sum of the files. Keys such as `Enter`, `j`, `n` or `t` work on it as on the heading row.

| Button | Key | Effect |
| --- | --- | --- |
| `Open` | `Enter` | open the highlighted platform in the usual list (also a double click) |
| `Scan` | `r` or `F5` | scan the highlighted platform (with the folders that go into it); the overview stays open, `Enter` opens the platform |
| `Scan all` | `a` | scan all platforms one after the other; each is saved at once and its numbers appear in the overview right away; `Cancel` keeps the finished ones; deletes nothing |
| `Deep Scan` | `d` | switch (red dot) for Scan and Scan all: read every file again instead of only new and changed ones |
| `Golden Copy...` | `F12` | make or update the golden copy of all scanned platforms, after a single question (see below) |
| `Merge...` | `j` | plan that the highlighted platform goes into another one in the golden copy: `j` on the source, then `j` on the target; `Esc` cancels; `j` on a platform that goes into another takes it back (see below) |
| `Rename...` | `F2` | plan the name a folder without a known system gets in the golden copy (see below) |
| | `t` | set which system the highlighted platform holds (see below) |
| | `v` | let folders of one system that `j` keeps apart go into one again, after a question (see below) |
| `Export...` | `b` | copy the golden copy for a target system into `Targets` in the game repository (see below); greyed out as long as there is no golden copy yet |
| `View golden copy` | `g` | view the golden copy, in yellow: one row per folder (see below); `Enter` shows a folder's games in sortable columns and in it every game, `o` opens it in Explorer; the target profiles are there too (`p`, `+`, `e`, `Delete`, `b`) |
| `Collections...` | | include another `roms` folder with its games in your own collection or take it out again, only in the database (see below) |
| `Hide empty` | `h` | switch (red dot): hide folders without a game file, for example `bios` or a folder with only `info.txt`; side files do not count as game files; the choice is remembered |
| `Folder...` | `f` | choose another game repository or another `roms` folder; once at least two game repositories are known, first a menu with their names |
| | `n` | mark the highlighted folder as `no games`, the second time as `left out`, the third time normal again (see below) |
| | `q` or `Esc` | close the program |

The keys are the same in the window and in the terminal version. The line above the table names the main ones; `F1` or `?` shows all.

**Scanning.** A scan is normally quick: it reads only new and changed files (recognized by name, size and change time) and takes everything else from the database. With `Deep Scan` every file is read again. `F5` in the list scans the open platform quickly. `Golden Copy...` records deleted and renamed files at once; no new scan is needed afterwards.

**Back to the overview** leads `Esc`, `q` or the button `Overview` in the list, in the terminal version also `o`. `Esc` or `q` in the overview ends the program; to leave completely, press it twice. This also holds if you choose a platform folder directly: it belongs to its collection, and `Esc` leads to its overview.

**The gamelist.xml.** If a platform folder holds a `gamelist.xml` (EmulationStation, RetroPie, Batocera, ES-DE, ARRM), the scan reads it and takes what can be checked into the database: name, description, rating, date, developer, publisher, genre, players, region, favorite, play time and the links to media such as pictures and videos, by category (`wheel` and `logo` stay apart even if they point to the same file). All other fields are carried along unchanged. The number in `<genreid>` (for example `1538`) comes from the genre list of Recalbox: main genre × 256 plus subgenre, so `1538` = `0x0602` = Sports, subgenre 2 “Sports simulation”; tools such as ARRM write it when scraping. The game view shows the number with its name, for example “1538 – Sports simulation (Sports)”. It has nothing to do with the genre numbers of ScreenScraper. If a platform has genre numbers, the list shows a column `Genre`. A click on its heading sorts the games by genre (in the order of the Recalbox list, games without a genre last, by name within a genre), a second click or a click on `File` by name again; the choice is remembered. In the edit form, `Genre (Recalbox list)` chooses the number from all Recalbox genres; the text field `Genre` stays free beside it. A number chosen by hand stays at a new import. Entries whose ROM is not in the platform folder and links to files that do not exist are not taken over and are counted as problems. Paths of another computer such as `/home/pi/RetroPie/roms/nes/…` are rewritten to the platform folder and counted as notes. The file is only read when it has changed; a changed `gamelist.xml` sets the state to `changed`. The file itself is not changed. The database is the store, not the `gamelist.xml`: if the file is deleted, the information stays; if a ROM or a medium disappears from the folder, it disappears from the database too, and a deleted ROM takes its information with it. Under `Metadata` the overview shows in `complete` how complete the information of the games is, and in `orphaned` what was not taken over. For `complete` every game gets points: description and picture 3 each, rating, date, developer, publisher, genre, players, video and boxart 1 each, 14 together. `image`, `screenshot`, `snap`, `mix` and title pictures count as a picture, `boxart`, `box`, `cover`, `3dbox` and `thumbnail` as boxart. The file of the game with the most points counts; the platform shows its points in proportion to all possible ones, rounded down, so 100 % only if every game has everything. A game with only a name and a picture gets 3 of 14 points, 21 %; after the platform name, gray text says how many entries were taken over. If the file is broken, nothing is taken over and the previous state stays.

**gamelist.xml and media outside the platform folder.** If the platform folder has no `gamelist.xml` of its own, the Workbench looks where the frontends keep it, in this order: `~/ES-DE/gamelists/<platform>/` (ES-DE), `~/.emulationstation/gamelists/<platform>/` (EmulationStation, RetroPie) and on Linux `/etc/emulationstation/gamelists/<platform>/`. The name of the platform folder counts as the system name. Paths such as `%ROMPATH%/nes/…` are taken to mean the platform folder. The gray line and the report name the place. Media the Workbench also looks for in `~/ES-DE/downloaded_media/<platform>/` (or the media folder chosen in the ES-DE settings) and in `~/.emulationstation/downloaded_media/` and `downloaded_images/`. Such media outside the collection are shown and copied into the golden copy, but never changed.

**Media in the subfolders.** At every scan the Workbench also searches all subfolders of a platform for pictures, videos and manuals that the `gamelist.xml` does not already name. Only what the name says clearly is assigned: one folder per category with the name of the ROM (`wheel/10yard.png`, `marquees/10yard.png`) or ROM name, separator (`-`, `.` or `_`) and category in any folder (`downloaded_images/10yard-wheel.png`, `game.image.jpg`). The folders of the target systems count as a folder per category too: `Imgs` (Anbernic's own Linux, Onion) as picture, `preview` (muOS) as screenshot; so a folder without a `gamelist.xml`, such as an export to Anbernic Linux, also brings its pictures when it is included. If several ROMs fit, the longest name wins (`sf2ce-image.png` belongs to `sf2ce.zip`, not to `sf2.zip`); there is no matching by similarity. What is not clear stays without a ROM. Every game ROM without an entry in the `gamelist.xml` gets an empty entry with the name before the first bracket; BIOS files (`BIOS` in a bracket or known names such as `neogeo`, `pgm`, `skns`), helper files of the frontends (`Scan_for_new_games.alg` of Batocera and Knulli, `Scan_for_new_games.easyrpg` of ArkOS), the start scripts of RetroPie (`+Start Amiberry.sh`, `+Start DOSBox.sh`: they start the emulator without a game; unlike the others they do not go into the golden copy themselves either), empty files (0 bytes, such as `menu.ldb` of ArkOS) and save games and settings of the emulators (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` and the like; also those that counted as a game before, at the next scan) count as no game and get no media. They do not go into the `gamelist.xml` of the golden copy, but the file itself does, because the frontend expects it there. A folder that holds no game besides such helper and empty files and files of an emulator (`easyrpg` with only `Scan_for_new_games.easyrpg`, an empty `menu.ldb` and a log file; `astrocde` with only `mame/cfg/astrocde.cfg`) is not a game folder: it does not go into the golden copy, and what an earlier `F12` copied from it, the next one removes. After the platform name, gray text says how many media are assigned and how many stayed without a ROM; Media found count for `complete` just as those from the `gamelist.xml`.

**Media by comparing names.** If no file name fits exactly, the Workbench assigns a medium by the same name comparison as the ROMs (rule 1): `images/PacMan (USA) (Namco)-image.png` belongs to `Pac-Man (USA).nes`, `Bard's Tale, The (USA)-image.png` to `Bard's Tale  The (USA).nes`. If a file of the game has exactly the same brackets, the medium belongs to it, otherwise to all files of the game. An ending such as `-video` sets the category also in a category folder. Such media never count as unused when cleaning up, and the report `g` lists them under `Media assigned by comparing names` for checking.

**Making the golden copy.** `Golden Copy...` in the overview or `F12` (in the overview as in a platform) no longer deletes anything in your collection. Instead it puts everything the rules keep into the folder `Golden Copy` of the game repository, as real copies:

- Marked files are not copied; kept ones lose the number in front of the name (`057 Robocop (USA).nes` arrives as `Robocop (USA).nes`, rule 10). If the game has no entry in a `gamelist.xml` and none from a donor, it is named after the new file: "Robocop" instead of "057 Robocop". A name you changed with `e` stays.
- Files named only with a number (`000501.chd`, as in some packs for handhelds) get the name of their game from the `gamelist.xml` in the golden copy, as it stands there, with the region if it is there: `Speed Racer.chd`, `Spider-Man 2 - Enter - Electro (USA).chd`. `:` becomes ` -`, the other characters Windows does not allow (`? * " < > | /`) are dropped. Files of the same number (`000501.cue` and `000501.bin`, a save game `000501.srm`) get the new name together, and a `.cue` or `.m3u` file names the new file names inside. If such a file has no name in the `gamelist.xml`, it stays as it is; in arcade folders (`mame`, `fbneo` …) the number always stays, because there `1942.zip` is the game's name for the emulator. If two files would get the same name, the second one gets its origin added, as described below.
- Save games and settings of the emulators (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` and the like) go into the golden copy too, but are no games: they are not in the `gamelist.xml` and not in the games table; a folder's page counts them under "Other files". If the same save or setting (same name, same subfolder) comes from several folders of the collection, the golden copy takes the newest instead of a second copy with `[folder]` beside it; the emulator reads only one anyway.
- Every platform gets the standard name of its system as in Knulli and Batocera (`genesis` becomes `megadrive`). Folders of the same system end up in one; the same file goes in only once, the same name with other content gets the source folder added (`Sonic (USA) [md].gen`). Folders without a known system keep their name, folders marked `no games` (`bios`, say) are copied whole.
- Every platform gets a new `gamelist.xml` from the database, with your changes (`e`), and one medium per game and category. All media of a platform lie in a single folder `Media`, wherever they lay in the collection (`images`, `downloaded_images`, `wheel`, `videos`, ES-DE …); if two have the same name, the second gets ` [2]`. If the kept file of a game has no medium in a category, it takes that of a marked file of the same game.

Beforehand the program plans in the background and asks once: where to, how many files are to be written, how many are up to date already, how many of its own are no longer needed, the space needed and free, and which platforms are left out. If there is not enough space, nothing is written. Platforms never scanned or changed since the last scan are scanned first (quickly, only what changed, as with `Scan all`); the row at the bottom then shows `Scanning …`. This also holds for `--yes` and for the update before an export.

**Updating.** The database keeps a list of every file the program wrote into the golden copy. A further run copies only what is new or changed; a new mark removes just that file from the golden copy (and its entry from the `gamelist.xml`). Only what is on the list is ever deleted there: files you put into the golden copy yourself stay untouched, even where the program would like to write; the question names them. The overview shows in the column `Golden copy` for every scanned platform `missing`, `current` or `outdated` (outdated means: files, marks, settings or game information have changed since it was last built).

**Viewing the golden copy.** `g` in the overview shows the whole golden copy in place of the overview, in yellow: one row per folder of the golden copy with the folders of the collection it comes from (`From`, say `famicom, nes` or `35XXPro: A2600, atari2600`, written as in the overview), the number of games, the size, the media in `Media`, how complete the game information is (`complete`, see below), whether it has a `gamelist.xml`, and the state (`current`, `outdated`, `scraped`, see below); the total at the bottom. As in the overview, the folders stand below their manufacturer (a heading with the group's totals), within it by the console's release year, the oldest first. Header and status row are yellow instead of green on this page; the status row gives the number of folders and games of the golden copy. `complete` counts as in the overview of the collection (description and picture 3 points each, rating, date, developer, publisher, genre, players, video and box art 1 each, 14 in all), but from what really is in the golden copy's `gamelist.xml`, so with enriching and scraper data; the manufacturer rows and the total show the share of their games together. A game is what the folder's `gamelist.xml` names, one file per game; so the total fits the games the collection keeps. Tracks of a game, data and settings of the emulators, save games and BIOS files are copied into the golden copy too, but do not count as games (see below); folders without a `gamelist.xml` such as `themes`, `ports` or `bezels` hold no games. `Enter` (or a double-click) shows the games of the highlighted folder: at the top, in a yellow row, games, other files (tracks, data, saves, settings, BIOS), size, media, entries of the `gamelist.xml` and state; below a table with the columns `Name` (the name from the golden copy's `gamelist.xml`, else the file with its subfolder), `Media` (how many), `Desc` (✓ if there is a description), `Size`, `Rating` (stars), `Players` and `Year`. A click on a column heading sorts by it (name and year ascending, the others the most or best first; games without a value always come last), a second click the other way round. If a platform has several folders in the golden copy, its games stand below the folder. `Enter` or a double-click on a game opens it like the game view of a platform: the file in the golden copy, where it comes from (`snes/057 Game (USA).sfc`, also for renamed files or files from another folder), its size, everything the golden copy's `gamelist.xml` says about the game, and its media; `Enter`, `g` or `Esc` lead back to the games. `x` locks a game for all exports, `k` frees it (see *Locking games*). `e` opens, in the list of games and in the game view, the form for the game information of the highlighted game, the same as `e` in the game view of a platform. It is saved in the database, for the file in the folder of the collection the game comes from; the collection itself stays unchanged, and what was changed by hand stays through later imports too. The page shows the change at once, with `✎` at the changed fields; it goes into the golden copy's `gamelist.xml` at the next `F12`. On the page with the folders of the golden copy, `e` edits the chosen profile as before. `o` opens the highlighted folder in Explorer (under Linux in the file manager); `g`, `q` or `Esc` go back one level, up to the overview. The button `Back to the collection` at the bottom of the page leads straight back to the overview of the collection, as `View golden copy` in the overview leads to this page. If the golden copy is still empty, the status row says so. The same holds in the terminal version.

**Scrapers in the golden copy.** Your collection stays untouched, so you load pictures, videos and descriptions with a scraper such as ARRM or Skraper into the golden copy. The Workbench takes them over instead of overwriting them at the next build: if the `gamelist.xml` of a folder of the golden copy changed since the build, the folder shows as `scraped` on its page. `F12` then first reads this `gamelist.xml` and enters into the database what is new, as enriching does: only empty fields, never what you changed by hand (`e`), no favorites, play times or play counts, media only of a category the game does not have yet. It also puts these media into the folder `Scraped` of the game repository, so that even a golden copy built from scratch has them. Then `F12` writes the `gamelist.xml` anew, with your collection and what was added; the exports get it too. The question of `F12` says what was taken over. In the game view such fields carry a ⇐.

**Target profiles.** On the golden copy's page (`g`) you set up profiles for a device, such as *Consoles before 2000 for the handheld* or *Racing games only, 32 GB at most*. A profile names what goes in; it cannot exclude anything. It has a name (its folder below `Targets`), a device and these settings, each empty for *all*:

- **Platforms:** ticked folders of the golden copy.
- **Year of the console from – to:** the release year of the console, not of the game; so it takes whole platforms (the NES came out in 1983).
- **Genres:** by the list of Recalbox; a main genre takes its sub genres along. The genre's id in the `gamelist.xml` counts, else the genre's text (also in other languages and with synonyms such as *Shoot'em up* for *Shooter*). Games without a genre stay out as soon as a genre is ticked.
- **Only games with:** description, picture, video, manual, rating, players; when ticked, a game must have each of them in the golden copy's `gamelist.xml`. If nothing is ticked, there is no condition: every game qualifies, also one without a description or picture. The same categories as for `complete` count as a picture (`image`, `screenshot`, `snap`, `mix`, title pictures), only one above 0 as a rating.
- **Stars at least:** from 0.5 to 5 (also `3.5`); a game needs at least as many stars as the game view shows (the rating 0 to 1 of the `gamelist.xml` times 5). Games without a rating stay out as soon as something is entered here.
- **Size at most in GB:** filled platform by platform in turn: each platform gives its next best game in turn (by rating, then name) until none has one left; games without a rating (or with 0) come last. If a game no longer fits, it stays out, and its platform goes on with the next one. So a platform with many top marks does not take the whole limit. Only what the target system gets counts: with Knulli / Batocera all media, with Anbernic Linux one picture per game, with Android one per ES-DE folder.

**Where a profile exports to.** The form has two folders. `Folder for the games` takes the platform folders, for example `E:\ROMs` on an inserted SD card; `Choose...` behind the field opens the program's own folder choice, in the window as in the terminal, at the folder typed in or the nearest one of it that already exists; typing still works. `ES-DE folder` holds only for Anbernic Android and takes `gamelists` and `downloaded_media`, for example the folder `ES-DE` on the card if ES-DE keeps its data there. Left empty, everything stays as before: `Targets/<device>/<profile>/<ROMs>` and `.../ES-DE` in the game repository. The program does not look for a card by itself. It always copies, and the collection is only read.

- In each of these folders the export notes in `.rcw-export.json` what it wrote. Only that is cleared away by a later export when the profile no longer takes it or a game is locked; foreign files on the card stay.
- **Foreign games:** If the platform folders the profile writes to already hold games that no export of this profile put there, the dry run names the folders and the number. A file that exactly matches the export's (same size and time, say a copy by hand from `Targets`) counts as its own. Then there are three buttons: `Empty the folders...` deletes, after a second question, everything in these platform folders, save games too, and then exports anew (only these folders, never the whole card); `Copy anyway` leaves what is there and overwrites only files of the same name; `Cancel`.
- **gamelist.xml:** The export merges its entries into an existing `gamelist.xml` instead of replacing it. Entries of foreign games stay unchanged, its own are replaced or added, its own of games the profile no longer takes are dropped; with the same file name the export's entry wins. What the device wrote into an entry (favorite, hidden, play count, last played, play time and further fields of ES-DE and Batocera) is kept. Before every change the previous version lies next to it as `gamelist.xml.bak` (only the last one). After `Empty the folders` the `gamelist.xml` is written anew. If no entry is left in a `gamelist.xml`, it is deleted.
- Pictures and videos of the export go to their places; foreign ones stay.

The list `Profile:` above the rows (or `p`, which switches to the next profile) chooses a profile; the rows then show in the column `In the profile` how many games it takes from each folder (`2 of 5`), the size counts only these, folders without a game of the profile are gray, and below stands the total (`Profile Up to 1990 (Anbernic Linux): 412 games, 18,230 MB of 32,768 MB`). `Enter` on a folder shows its games; what the profile does not take is gray, and the game view gives the reason (`not in the profile: platform`, `console year`, `genre`, `metadata missing`, `too few stars` or `no longer fits the size`, for a locked game `locked: goes into no export`). To choose, the program reads every `gamelist.xml` of the golden copy; with a large collection this takes a few seconds, and meanwhile a red row `Choosing the games for <target system> according to the profile <name> ...` stands at the top, and at the bottom the status row counts the platforms read (`Platform 12 of 119: nes`) with a bar, yellow like the golden copy's bar; the same after `Edit...` and when exporting with a profile; the list `Profile:` shows the new profile at once, and the status row names the running work instead of the message before. In the terminal the note stands red in the status row. When exporting, the program reads only the folders of the platforms the profile takes; the progress row counts only these. While the program works (a profile is being chosen, a dry run or an export), the controls at the top are greyed out, and `Esc`, `g`, `q` and `Back to the collection` do nothing; the page stays until the work is done. With a profile, the column `In the profile` is added; for it the column `From` gives up room, so that `gamelist` and `State` stay visible. `+` (or `Insert`, `New...`) sets up a profile, `e` (`Edit...`) changes the chosen one, `Delete` (`Delete`) deletes it after a question; its folder below `Targets` stays. In the form a click or the space bar ticks platforms, genres and the metadata; the lists of platforms and genres stand side by side, each as wide as its longest entry. In the terminal every label stands in one row with its field, all fields begin in the same column; years, size and stars are short fields, each as wide as its content and, when empty, with a grey word in it (`from`, `to`, `GB`, `stars`), grey behind them stands what an empty field means (for name and folders grey in the empty field); empty lines separate name and device, the conditions and the folders; the lists below are smaller, begin in the same row, and the form scrolls when the terminal is low; `Ctrl+S` saves, `Esc` cancels. `b` (`Export...`) exports the chosen profile to its folders (otherwise to `Targets/<device>/<profile>`) like a normal export, with a dry run and a question; without a profile `b` asks for the target system as in the overview. A further export of the same profile removes there what the profile no longer takes, but only files it wrote itself.

**Locking games.** In the list of games of a golden copy folder (`Enter` on the folder, with or without a chosen profile), `x` locks the highlighted game and `k` frees it again. A locked game stands light gray and in italics in the list and stays in the golden copy, but no export takes it any more: no profile, and not the export of the whole golden copy either (`b` in the overview). What an earlier export already put on the device is removed by the next export there (`b`); `F12` changes nothing at the targets. The column `In the profile` counts anew after going back. The locks are kept in the database and hold for all profiles. The profiles are kept in the database. The same holds in the terminal version; there `b` exports from the overview, which shows the progress. Below the table it has the same buttons as the window: `Profile: <name> (p)` (switches to the next profile), `New...`, `Edit...`, `Delete`, `Export...` and `Back to the collection (g)`; in a narrow terminal they wrap onto a further line. The keys stay.

**Game view, name and report.** The name from the `gamelist.xml` belongs to the whole game, not to one file: the heading of a game shows the name of the kept file and our title in brackets after it, for example `10-Yard Fight (10yard)`; if both are the same or there is none, only our title is shown. In the row with a game's name, columns of their own show the rating as stars side by side, in half steps (`★★★★½` for 4.5 of 5, with `--ascii` `****+`), the players (`1-2`) and the release year, right-aligned one below the other; a column only appears if the platform has such information, and without it the cell stays empty. A click on `Rating`, `Players` or `Year` sorts the games by it (best rating, most players, oldest year first; games without it last, equal ones by name), a second click or a click on `File` by name again; the choice is remembered, as with the genre. “By name” means by the name the list shows, not by the file name: a file `000501.chd` that the `gamelist.xml` calls “Speed Racer” stands under S and not before `007 - …`. The values come from the kept file or, if it has none, from another file of the game; if files of the same name lie in several folders of a platform (such as `Berzerk (USA).zip` in the own folder, at Anbernic and at Batocera), list and game view show the information of the file from its own folder. For a kept file the game view also says what F12 makes of it: “Comes into the golden copy only once: the same content as …” when a file of the same name and content from another folder is kept as well (F12 copies it only once), and “In the golden copy the information and media come from …” when the file has no entry of its own and another file of the game brings one. BIOS files and files marked with `n` show `no game` in the column `Note`. `Enter` (in the window also a double click on a file) shows, in place of the list, everything that is known about the game: its files with their decision, the fields such as description, rating (as x / 5), date, developer, play time and favorite, the other fields of the `gamelist.xml` and the media by category; there are no preview pictures on purpose. `g` shows the gamelist report: what was not taken over and why, the notes, ROMs without information, media without a ROM and the files that are no game. `n` marks the selected files as `no game` or undoes that; a later `gamelist.xml` does not change it. Whether a file is kept or deleted is still decided by the rules. The summary of `gamelist.xml` and media is shown in gray on a line of its own below the platform line.

**Media in the golden copy.** Media reach the golden copy through the `gamelist.xml` and the database: only those of the kept games, one per category. Unused and duplicate media simply stay out, without anything being deleted in the collection.

**Editing game information.** In the game view, `e` opens a form for the file: name, sort name, description, rating (0 to 5 stars, also 3.5), release date (`YYYY`, `YYYY-MM` or `YYYY-MM-DD`), developer, publisher, genre, players, region, languages as well as favorite, hidden and for children. Play time, play count and the id stay as the frontend and the scraper keep them. `Ctrl+S` or `Save` saves, `Esc` or `Cancel` returns to the game view without saving; a wrong value is named and the form stays open. Changed fields carry a `✎` in the game view; a new import of the `gamelist.xml` leaves them as they are. Editing turns an empty entry into a real one. When the `gamelist.xml` is written, the changes go into it.

**Renaming files.** In the golden copy's list of games (`g`, then `Enter` on a folder) `F2` plans the name the highlighted game's file gets in the golden copy, such as `Captain Saver` for `210 Captain Saver.nes`; the extension may be left out. Planned means: the name is kept in the database, the collection stays as it is, and only the next `F12` renames the file in the golden copy, together with its entry in the `gamelist.xml`. A name the folder has already is refused. An empty name takes the plan back. This matters most for devices without a `gamelist.xml` (Anbernic Linux, Onion), which show the file name.

**The gamelist.xml of the golden copy.** The `gamelist.xml` of every platform of the golden copy is made anew from the database at every update; the `gamelist.xml` of your collection stays as it is. It holds every kept game, also those with an empty entry, but no BIOS files and other non-games; besides, every known field with your changes (`e`) and what was enriched, one medium per category, the id and all other fields as they were read. Values that are the default are left out, as EmulationStation does. The `<provider>` block names `RCW` (Rom Cleanup Workbench) as the software, with our GitHub page. If several kept games of a platform bear the same name because a scraper or another collection gave different files one name (four times “Angry Birds 2” for `Angry Birds`, `Angry Bird 2`, `Angry bird 3` and `Angry Bird 4`; five times “Destiny of an Emperor” for the original and its hacks), each one whose file name says something else gets the name from its file name in the golden copy, such as “Destiny of an Emperor - Rise of Lu Bu V2”. These stay: a name changed by hand (`e`), a name that differs from the file name only in punctuation, file names of bare digits (`000592.chd`) and the arcade folders, where the file name is a short name. Likewise a name that consists only of the initial letter and the file name loses the letter: a `gamelist.xml` sorted by letters (say from `Combined_R1.1`) calls `AETHER FIGHTER.NES` “A AETHER FIGHTER”, the golden copy “AETHER FIGHTER”; a name changed by hand stays, and so does “A Boy and His Blob”, because the file name has the “A” itself. The database keeps the names as they are.

**Cleaning up all platforms.** `F12` in the overview and `F12` in a platform do the same: they update the golden copy of all scanned platforms. The settings of each platform apply, and your changes by hand (`k`/`x`), which are in the database at once. An error with one file does not stop the others; at the end the program names what did not work.

**Name in the golden copy.** In the golden copy every platform gets the standard name of its system, as Batocera and Knulli expect it (`SFC` → `snes`, `genesis` → `megadrive`); you assign another system with `t`. Only for folders without a known system, `My games` say, does `F2` (or `Rename...`) set the name: the present one is proposed; `Enter` takes it, `Esc` cancels, an empty field lets the folder keep its own name again. The folder in the collection keeps its name; the planned one stands after an arrow behind it in the overview, `My games  → handheld` say, and applies at the next update of the golden copy.

- The name must not contain any of the characters `< > : " / \ | ? *`, must not end with a dot or a space and must not begin with a dot or with `gamelist`.
- If another platform has this name in the golden copy already, nothing is planned; to join the two, there is `j`.
- For a folder with a known system, `F2` only names the name it gets.

**The system behind the folder name.** The overview recognizes from a folder's name which system a platform holds. The yardstick is the folder names of Batocera, which Knulli uses as well. Other names are traced back to these standard names: the capitals of the Anbernic and Miyoo firmware (`FC` → `nes`, `SFC` → `snes`, `MD` → `megadrive`, `PS` → `psx`), other frontends (`genesis` → `megadrive`, `sms` → `mastersystem`) and MinUI names with the short name in brackets (`Super Nintendo (SFC)` → `snes`). Upper and lower case do not count. If the folder's name differs from the standard name, the standard name follows the folder after an arrow, grey in the terminal: `SFC  → snes`. Manufacturer, release year and sorting follow the recognized system, so `SFC` too stands under Nintendo in the year 1990.

- Hacks and variants such as `snesh`, `gbh` or `megadrive-japan` are systems of their own; they are not assigned to the main system.
- `PICO` means PICO-8 on Anbernic and Miyoo, and Sega's Pico in EmulationStation. The majority of the other folders decides: if most of them are named as in the stock firmware (`FC`, `SFC`, `MD` …), PICO-8 applies.
- `amiga` counts as `amiga500`, `msx` as `msx1`, `pspminis` as `psp` (at Sony) and `VARCADE` as `arcade`.
- `t` asks which system the highlighted platform holds, for a folder such as `My games`, say. Any known name counts, `SFC` as well as `snes`; an empty field lets the folder's name decide again. The assignment stays in the database.
- Folders are neither renamed nor moved by this; in the golden copy the platform gets the system's standard name.

**Folders of one system.** If a system lies in several folders, such as `ATOMISWAVE` and `atomiswave`, `sms` and `mastersystem` or `genesis` and `md`, they go into one by themselves, as with `j`: the overview shows one row with the other folders indented below it, and they are analyzed as one platform (duplicates across the folders). In the golden copy they end up in the folder with the standard name. The folder with the standard name takes the others in even when it holds no games itself, only a `gamelist.xml`, say: `PCECD` then stands below `pcenginecd`, and `pcenginecd` stays visible despite `Hide empty`. Other folders without games (such as `tg16cd` with only a `gamelist.xml`) stay as they are. The collection stays as it is. `arcade` (and `varcade`) also counts as `mame` and joins `mame` by itself: on the devices both run with the same MAME core, and the golden copy has each set only once, each BIOS file only once. If a set lies in both folders with different content (different MAME versions), the one that fits MAME 2003-Plus better stays: the Workbench compares the ROM files in the ZIP (name and size) with the DAT the collection brings along (`mame2003-plus.dat` or `mame2003.dat` in a folder `clrmamepro`, `dat` or `dats` of `mame` or `arcade`, say `mame/clrmamepro/mame2003/mame2003.dat`). If both fit equally well or there is no DAT, the rules decide as usual; the game view of the other one names the set that fits better. A target profile that names `arcade` takes `mame`.

- The others are taken in by the folder that has the standard name (also in another spelling); if there is none, the first in alphabetical order.
- Variants such as `snesh`, folders without a recognized system, folders with a name of their own (`F2`) and folders you integrated elsewhere by hand stay out. Where the recognized system is wrong (such as `amiga`, which counts as `amiga500`), assign it with `t`.
- If a folder is to stay a platform of its own, `j` on it takes the merge back; this stays saved. `v` (or a new `j`) lets it go in again: one question names every folder kept apart with a check box.

**Copying collections together: on Windows through Windows.** If you want to join several collections on the NAS into one (such as your own and that of an Anbernic card), copy them with Windows Explorer through the network share, not on the NAS itself (Linux, File Station, SSH). The reason: Windows treats `MAME` and `mame` as the same folder and joins them while copying. Linux takes them for two folders and creates both side by side. The NAS then holds folders and files that differ only in upper and lower case, and Windows can no longer tell them apart (see below). If Windows asks while copying whether an existing file should be replaced, that is exactly such a case; when in doubt choose `Let me decide for each file` and tick both sides there. Then Windows keeps both (the copied one with a number in its name), and the program decides later by its rules which one stays. Copying over the network takes longer but saves the tidying up. Exception: if the share on the NAS is set to tell upper and lower case apart (in Samba `case sensitive = yes`), the twins arise through Windows too. Whoever already has them and knows their way around a shell on the NAS can resolve them with `fix_case_twins.sh` from the program folder.

**Folders in another spelling.** If the NAS holds two folders that differ only in upper and lower case (such as `mame` and `MAME`), Windows does not keep them apart on the network drive: it shows the files of one with the size or date of the other. Such folders therefore count as changed (yellow) after every scan, and games of one can turn up in the other. The same holds for files in one folder, such as `Qix (USA).zip` and `QIX (USA).zip`: Windows reads one in place of the other, so their content cannot be told apart. The scan takes size and date from the folder listing, which names both correctly; so such a platform does not stay yellow after the scan. On Windows the overview points this out once per program start and names the folders and files; on Linux, where such names are two, it does not. The golden copy holds no names that differ only in spelling: folders go into one, equal files are copied once, and a file with different content gets ` [2]` before the extension (`Qix (USA) [2].nes`), with its own game information and pictures. So the golden copy and the exports can also be used on Windows and on SD cards (FAT32, exFAT). The only remedy is on the NAS: rename or delete one of each, or for folders move their games there into one. The program does not change the collection.

**Export.** `b` (or `Export...`) lays the golden copy out anew for a target system, as a copy in the folder `Targets` of the game repository. The golden copy and the collection are only read. You choose only the target system; a dry run then names what is copied, how much space that needs and how much is free, and only `Export` copies. While the dry run is working, the red note says: `Dry run: nothing is copied yet.` For a large profile this can take minutes. If there is not enough space, nothing is copied. From there you copy the target system's folder onto the SD card. As long as there is no golden copy yet, `Export...` is greyed out, and `b` only says that the golden copy is needed first.

| Target system | Folder in `Targets` | Platform folders |
| --- | --- | --- |
| Knulli / Batocera | `Batocera/roms` | standard names (`snes`, `megadrive`) |
| RetroPie | `RetroPie/roms` | as Knulli / Batocera, with the names from RetroPie's `platforms.cfg` (`amiga`, `pc`, `wonderswancolor`; CPS and HBMAME in `arcade`, PC Engine CD and SuperGrafx in `pcengine`) |
| Anbernic Linux | `Anbernic Linux/Roms` | capitals of the stock firmware (`SFC`, `MD`, `PS`) |
| Onion (Miyoo Mini) | `Onion/Roms` | as Anbernic Linux (one picture per game in `Imgs`), with Onion's folders (`FC`, `PS`, `SEVENTYEIGHTHUNDRED`); not ports and ScummVM, which need Onion's own shortcuts |
| Anbernic Android | `Anbernic Android/ROMs` and `Anbernic Android/ES-DE` | ES-DE names (`snes`, `genesis`), which Daijišhō and the RGLauncher take too |
| muOS | `muOS/ROMS` and `muOS/MUOS/info/catalogue` | names muOS itself gives a core to (`snes`, `wsc`); box, preview, manual and description in the catalogue `<system>/box`, `preview`, `manual`, `text` |

- If the golden copy of a platform is missing or out of date, `b` asks first: *Update first* (as `F12`, then the export), *Export as it is* or *Cancel*. Without any golden copy there is nothing to export.
- RetroPie and Onion are variants: they take the layout, media and game information of Knulli / Batocera or Anbernic Linux and have only their own folder names. In the choice they stand below their base.
- Systems the target does not know (such as `ps2` on Anbernic Linux) are left out and named in the dry run, as are folders without a recognized system.
- Looking it up: how the target systems name their folders and where they keep information and media is in the [target systems research](docs/target-systems-research.md); which file extension belongs to which system, in the [extensions table](docs/extensions-table.md).
- If the target puts several systems into one folder (Anbernic Linux: `nes` and `famicom` into `FC`, `ngp` and `ngpc` into `NGP`), they are put together there. The same file goes in only once; the same name with other content gets the source folder's name added, such as `A (USA) [famicom].nes`. The folder with the standard name comes first.
- Copied are the games, that is the files and game folders of every platform (such as `Game.pc` for DOS), and their game information and media from the database, in the target's form:
  - **Knulli / Batocera:** `gamelist.xml` and media in the platform folder, as in the golden copy (media in `Media`).
  - **Anbernic Linux:** no `gamelist.xml`, but one picture per game as `Imgs/<ROM name>.png`, the way the stock firmware and its Tiny Scraper store them. The first one present of box art, cover, 3D box, image, screenshot, thumbnail, mix, title screen, marquee and logo is taken. The firmware shows only PNG; a JPG is converted if Pillow is installed (`pip install pillow`), otherwise left out and counted in the dry run. The stock firmware shows no videos.
  - **Anbernic Android:** `ES-DE/gamelists/<system>/gamelist.xml` and the media in `ES-DE/downloaded_media/<system>/covers`, `screenshots`, `titlescreens`, `marquees`, `videos`, `manuals` and so on, each named like the ROM, as ES-DE looks for them.
- A `gamelist.xml` in the target is replaced when something has changed.
- `snap`, `title` and `thumb` from the `gamelist.xml` also go along as media; the `gamelist.xml` in the target never names a file that is missing there.
- **Only the subfolders the target system provides:** the export itself creates the subfolders in the target's platform folder (`Media`, `Imgs`, the catalogue of muOS). A collection in a subfolder that has no entry in the `gamelist.xml` (such as `nes/HACKS` in an older golden copy) does not go along, with or without a profile; the dry run names it. A game that is a folder itself (DOS `Game.pc`, several discs) goes along. A profile does not count such subfolders as companion files of its platform either.
- Not copied are the DAT folders of a ROM manager (`clrmamepro`, `dat`, `dats`) and no `gamelist.xml` from subfolders; ES-DE does not read them there and warns at every start.
- **Emulator files** (save games such as `.srm` and `.state`, `.nv`, `.hi`, `.cfg`, FinalBurn's `.fs`, everything in folders such as `cfg`, `hi`, `nvram`, `saves`, `ppsspp` or `SAVEDATA`) never go along, with or without a profile: they come from a collection, not from the device. The device's own stay in the target; an export never overwrites or deletes them.
- **Extensions the target does not start:** ES-DE (Anbernic Android) starts only certain extensions per system and skips other games with the message `extension is not configured in es_systems.xml`; OpenBOR for example only as `.openbor`, not as `.pak`. Such games stay out of the export for Anbernic Android, with their entry in the `gamelist.xml` and their media; the question before the export names them. The list comes from the `es_systems.xml` of ES-DE for Android. For Knulli/Batocera and Anbernic Linux nothing is checked.
- **BIOS files** such as `neogeo.zip` or `pgm.zip` always go along with a target profile as soon as it takes a game of their folder, no matter what the profile asks for (metadata, stars, genre); they do not count as games.
- **Parent sets of arcade clones** go along too: a clone such as `mspacman.zip` does not start without its parent set (`puckman.zip`). If a profile takes a clone, it takes its parent set from the same folder along, even if the profile's conditions or size would otherwise leave it out; one locked with `x` stays locked. Which set is whose clone is in the DAT files (clrmamepro, Logiqx XML) in the arcade folders of the golden copy, such as `mame/clrmamepro/mame2003/mame2003.dat`; if different MAME versions name different parents, the one in the folder counts. The question before the export says how many parent sets go along this way, and names the clones taken whose parent set is not in the golden copy: they will probably not start.
- Always real copies, also on the same drive: a change to a file in the target never reaches the golden copy.
- A further export into the same folder copies only what is new or has changed (size or time). Files in the target that the export does not name stay where they are.


**Merging platforms.** If the same platform lies in two folders, for example `A2600` and `atari2600` or `famicom` and `nes`, `j` plans that they go into one in the golden copy: `j` (or `Merge...`) on the platform that goes into the other, then `j` on the target; `Esc` cancels. Nothing is moved, deleted or renamed in the collection; `j` on the platform that goes into the other takes the merge back.

- From then on both are one platform: the overview shows one row with the numbers of both folders, the folder that goes into the other indented below it. `Enter` on either opens both together in one list.
- The rules compare across both folders: if the same file lies in both, the copy in the folder that goes into the other is marked. If a file has the same name but other content, it counts as `Zelda (USA) [famicom].nes` and ties with the other. In the list the files of the folder that goes into the other have its name in brackets after them, `Zelda (USA).nes  [famicom]` say.
- `k`, `x`, `e` and `n` apply to the file in its own folder; they stay even if you take the merge back.
- In the golden copy both end up in one folder with the target's standard name and one shared `gamelist.xml`. A file both folders keep gets the folder's name added on the side of the folder that goes into the other: `Zelda (USA) [famicom].nes`. From a marked copy of the same file the entry takes missing information and media; of favorite, play time and play count the larger value counts.
- The own settings of the target apply.

**List numbers.** Some collections number their games through, also right in the platform folder: R36Ultra `nes` has `001 Super Mario Bros.nes` to `500 Shatterhand.nes` among some 7,000 files without a number. Such numbers are dropped in the golden copy, in a platform folder as in a subfolder, if three conditions hold: at least 15 files carry a number of the same width in front (`001` to `500`), no number occurs twice, and the numbers cover at least 90 % of their range; now and then one may be missing (R36Ultra `nes`: 497 of 500). Other numbers stay: `3-D WorldRunner`, `3 in 1 Supergun` or `1942` are not part of the sequence. In arcade folders every number stays; there it is the name of the set. The name in the `gamelist.xml` also loses a number that the file name in the golden copy no longer has: `001 Super Mario Bros` becomes `Super Mario Bros`. A name you changed with `e` the program leaves as it is. Small numbered folders (fewer than 15 files) keep their numbers; rename them by hand if needed (see **Renaming files**).

**List files of games.** A `.cue`, `.gdi` or `.m3u` names the other files of a game (`track01.bin`); the program reads it so that these files go with the game. It reads it only if it is at most 1 MB and holds text. A larger one is an image under the wrong extension (such as a 770 MB `Daytona USA (USA).gdi`): it names no files and is copied like any other file.

**Collections in subfolders.** Some platform folders hold subfolders with a game collection of their own, such as `famicom/# PT-BR #` (translated games) or `famicom/top100` (`001 - Super Mario Bros. 3 (USA).zip` …). Such a subfolder holds at least two different games and nothing but ROMs, of whatever kind: `gb/Featured Games` with `.gb` files is one, even if `gb` itself holds only ZIPs. Media folders such as `images`, game folders such as `Game.pc`, a game on several discs, folders with program files (`.exe`, `.dat`, `.hi`, `.nv` …) and folders of an emulator such as `hi`, `nvram`, `cfg`, `saves` or `snap` do not count; the last ones do not go into the golden copy either. Settings of an emulator for the whole folder (`sfc.cfg` and `smc.cfg` in `sfc/Featured Games`) and save games beside the ROMs (`.srm`, `.rtc` in `gbc/Featured Games`, an `.srm` in `nes/HACKS`) do not get in the way: the subfolder still counts as a collection, and these files do not come along into the platform when it is joined. A subfolder that itself holds only letter folders (`A` to `Z`, `0-9`, `#`) counts as one collection with the games of all letters, such as `gb/GB official game ROM complete works/A/…`.

- The overview shows them indented below their platform, at first with `(not integrated)`, in yellow and italics so that you see them. So they stay out of the golden copy until you integrate them on purpose. They are scanned only when integrated; but the column `Files` shows already before how many game files they hold (`sfc/GAMES` with 3,406), and `Enter` shows their game files by name without integrating anything: a `✓` in front of every file whose name the platform already has (all three for `mame/# MK #`).
- `j` on such a subfolder integrates it into its platform and scans it at once; the row then shows `top100  → famicom`. A second `j` leaves it out again. Integrated means: its games merge into the platform, not into a subfolder of their own in the golden copy; the rules keep one version per game across all folders, so a subfolder adds only the games the platform does not have in a better version yet. If the platform itself goes into another (`sfc` into `snes`), the row names its folder too: `sfc/Featured Games  → snes` beside `Featured Games  → snes` from `snes`; both can be integrated one by one. `Enter` on an integrated subfolder opens the platform; `n`, `t` and `F2` do not apply to subfolders.
- A subfolder named after an emulator (`fba`, `fbneo`, `mame2003-plus` and the like) goes into its platform by itself if it holds ROMs. If it holds only save games, NVRAM and settings of the emulator (`aburner.fs`, `sf2.nv`), it stays out; `j` decides as for any other subfolder.
- A subfolder named like its platform, only in another spelling (such as `mame/MAME` or `gb/GB`, after moving one folder into the other), is no collection of its own: it goes into its platform by itself. The platform then shows `not scanned` until you open it or scan it with `r`. `j` takes it out, and it stays out until a new `j` integrates it again.
- Once integrated, its games are analyzed together with those of the platform, as with `j` between two platforms: the same file in the subfolder and in the platform is marked in the subfolder. In the golden copy they end up flat in the platform's folder, without the subfolder and without letter folders; if the platform itself goes into another, its subfolders go along. Subfolders with only accessories such as `backup/gamelist.xml` or logs do not go into the golden copy.
- If the files of a subfolder are numbered in sequence, the number is dropped in the golden copy: `001 - Super Mario Bros. 3 (USA).zip` becomes `Super Mario Bros. 3 (USA).zip`, and it does not count when comparing. Otherwise it stays, as with `1943 - The Battle of Midway (U) (PT-BR).zip`. When a numbering counts as a sequence is under **List numbers** further down.

**Enriching from another collection.** A collection you include under `Collections...` as “Only information and media” (see below), for example a second collection or an old scraped set, fills in what is missing here by itself at every `F12`. It is only read, never changed. The button `Enrich...` and the key `i` for a one-time enriching are gone; what an earlier one-time enriching gave stays. This is how enriching matches:

- **Platforms** belong together if their folders have the same name (upper and lower case do not count) or common other names of the same system, for example `genesis` and `megadrive`, `a2600` and `atari2600`, `tg16` and `pcengine`. A folder of the other collection also enriches your own folders that go into its partner with `j` or `v`: `psp` of the other collection thus also fills `pspminis` and `psp/PSP-`. Each own folder takes from only one folder of the other collection, first from the one of the same name. The question names folders without a partner.
- **Games** belong together, in this order: 1. same content (checksum; for a ZIP more than half of its files must be in exactly one game of the other collection, because arcade games of the same board share chips, such as the same PROMs in Pac-Man, Ms. Pac-Man and Pengo; a single file that two games of your collection share, such as the same audio track in `Crazy Taxi 2.A1.bin` and `Dead or Alive 2 (USA).A1.bin`, does not count by its content, only by its name; nor does one that is in different games of the other collection, though copies of the same game there do; only files of a matching size are read; the database keeps the checksums of our own files that the scan did not know yet, so a further run does not read them again), 2. same file name, 3. the same game in the same region, by the same name comparison as the rules (`Pac-Man (USA)` = `PacMan (USA) (Namco)`), but only if exactly one entry fits. Another region (`Contra (Japan)` for `Contra (USA)`) does not count. An entry without a ROM in the other folder can still fit by its name (steps 2 and 3).
- Only empty fields are **filled**: name, sort name, description, rating, date, developer, publisher, genre, genre number, players, region, languages, kid game. Only for the description the longer one wins: if the other collection's is longer than yours, it replaces yours; Take back brings yours back. Fields you changed by hand (`✎`) stay. Favorite, hidden, play time, play count and last played are never taken over: they describe how someone played elsewhere.
- **Media** (pictures, videos, manuals) are noted if the ROM here has none of that category yet, not even by the name comparison. In the other folder, media its `gamelist.xml` does not link count too, if their name fits exactly or by the name comparison (then only the same game, the same brackets, exactly one match); the dry run counts these apart. Nothing is copied: the database notes where the file lies in the other collection, and only the golden copy copies it (to `images`, `videos` or `manuals`). If the other collection cannot be reached then (a missing drive, say), the golden copy's question names the missing media; a new scan does not forget them.
- In the **game view** fields taken over carry a `⇐`, and a line names where they come from. A new import of the own `gamelist.xml` leaves them as they are as long as it has no value for the field; if it has one, that one counts.
- **Arcade folders among themselves:** `F12` lets the arcade folders of your collection enrich each other, by itself and only if their files or information changed since the last time (`mame`, `fbneo`, `neogeo`, `cps1` …, everything the overview lists under Arcade): the same game often lies in several of them, and what one knows, the other lacks. Files of the same name whose content matches by more than half belong together; nothing is read for it, the checksums are in the database already. If there are several partners, the one with the longest description gives, then the one with the most fields and media. The same rules as above hold (empty fields, the longer description). The question of `F12` names it: `Filled from the own arcade folders among themselves: 12 game(s) …`.
- Both collections stay as they are.

For the origin of the fields the database gets a new column (version 6); older versions of the program no longer open it afterwards.

**Including more collections.** `Collections...` in the overview takes from another collection its games too (`Whole`) or only information and media. A new ROM pack on the NAS thus becomes part of your collection without copying it: only in the database, both folders are only read. Only the golden copy takes the best game of all collections.

- **Adding:** choose the folder with the program's usual folder choice and give it a short name (the folder name is suggested, such as `Paket2`). The folder must lie outside your own collection and its game repository; a game repository of the other collection is ignored.
- **Overview:** its folders are scanned like your own and go into the folder of the same system by themselves; indented below it they stand as `Paket2: SFC`. A system only the included collection has stands as a row of its own and is added without a question. The folder names of every collection are read on their own (`SFC`, `FC` of the stock firmware as well as `snes`, `nes`).
- **Doubles:** your rules (region, version, `delete_tags`) apply across all collections. If they see no difference, your own collection wins, then the included ones in their order. In the game view a file of an included collection stands as `Zelda (USA).sfc  [Paket2: SFC]`.
- **Golden copy:** if a file of the included collection wins, it takes the information of your own along, by the rules of enriching: empty fields are filled, the longer description wins, what was changed by hand (✎) wins. If you keep (with `k`) two different files of the same name, the one of the included collection gets its name added: `Zelda (USA) [Paket2].sfc`. A folder you marked with `n` as “no games” (`bios`, `bezels`) goes whole into the golden copy, as with your own collection, under its own name: `Paket2: bios` lands in `bios`, and a file your own `bios` folder has too stays your own.
- **Not reachable** (NAS off, drive missing): its folders vanish from the overview, but nothing is forgotten, and `F12` leaves its games in the golden copy; the question before `F12` names the collection.
- **Upper and lower case:** folders of an included collection that differ only in that (`MAME` and `mame` on the NAS) stay out until they are fixed on the NAS; the overview's note names them.
- **Removing:** `Collections...` → `Remove`, short name, question. Its platforms leave the database, the next `F12` takes its games out of the golden copy; where your own game wins again, it has its information. Nothing changes in the folder itself.
- **Only information and media:** after the short name the program asks what the collection is to bring: `Whole` (its games too, as above) or `Only information and media`. A collection for information only, such as an old scraped set like `Combined_R1.1` or the saved golden copy, brings no games and no rows in the overview. By the rules of enriching (above) it fills empty fields, the longer description wins, media are added, what was changed by hand stays. `F12` does this by itself before it plans, but only if a `gamelist.xml` of the collection or the files of your own collection changed since the last time; otherwise it costs only a look at the folders. The question of `F12` says how many games got something (`Filled from R11: 12 game(s) …`). The list under `Collections...` shows it with `(only information and media)`. For it, `Remove` asks whether what it filled stays (`Keep`: descriptions and saved media stay, its folder may go afterwards) or is taken back (`Take back`).
- **Saving media taken over:** media that enriching (a collection “Only information and media” or an earlier one-time enriching) takes over from another collection are copied by `F12`, after writing the golden copy, into the game repository, into the folder `Donor Media` (below it the path without the drive, such as `Donor Media\Software\ArcadeImages\Sicherung\Golden Copy\nes\Media\…`). The question of `F12` says how many there are, the message afterwards how many were saved. The golden copy is not written anew for it and stays current. After that the program no longer needs the other collection; it may go. `Remove` with `Take back` deletes its saved media too. The first run can take a while with many pictures and videos and needs the room for them; the database is committed in blocks of 500 media, an interruption repeats one block at most.
- **Folders with only media:** if a system folder of the other collection has no `gamelist.xml` but subfolders, like the cache of a scraper (Skraper: `downloaded_images` with `Contra (USA)-boxart.png`, `-video.mp4` …, `manuals` with `Contra (USA)_(us).pdf`), enriching assigns its media to your own games by name: exactly or strictly by the name comparison of the rules, only kinds a game does not have yet. Manuals (PDF) are added as the kind `manual`. Whether something changed, `F12` tells by the time of the subfolders.
- **Terminal version:** the same button `Collections...`; you choose the folder in the folder choice and type the short name.

The database keeps the collections in a new table (version 15, with the kind of collection version 16, with the saved media version 17, with the state of the arcade matching version 18); older program versions no longer open it afterwards.

**Progress.** `F12` for all platforms and enriching work in the background: the row at the bottom shows what is happening (for example when enriching `Reading psx: 131 of 131 entries`, then `Comparing content in psx: 47 of 131 files`; when cleaning up first `Planning the golden copy: psx (3 of 40)`, then `Comparing with the golden copy: 40000 of 108000 files`, then `Updating the golden copy: 120 of 900 files`; for the planning (whether a medium is there, how big a file is) and the comparison the program reads size and time folder by folder, on a network drive much faster than file by file; with CD images on a network drive this comparison can take many minutes the first time), next to it a progress bar. When writing the golden copy and when exporting, after the first 20 seconds it also says about how long it will take (`…, about 2 h 10 min left`); this is reckoned from the bytes already written and the time for them, not from the number of files, because a CD image is a hundred times as large as an NES ROM. During `Scan all`, the golden copy, exporting and enriching a red row at the top says that it can take some minutes to hours, as it does while `j` integrates and scans a subfolder. If you press a key of the overview meanwhile (such as `n`, `j`, `F12`), a yellow row says for a few seconds that it only works once the work is done; in the terminal version the same message appears at the bottom right. The window stays usable meanwhile, but the overview is locked. While files are being written, the window cannot be closed; the row at the bottom then says `Please wait`. In the terminal version the bar is below the overview's status row. If you come back from a platform with `Esc` or `Overview`, the program computes only this platform anew, with the folders that belong to it; the other rows stay as they were (one second instead of 20 on a NAS with 390 folders). Whether something changed for the others on the drive, the overview shows at the next full load, such as after `Scan all`, `F12` or opening the collection. The full load of the overview too reads the platform folders side by side rather than one after the other, in the background; the window keeps drawing, but takes no keys and clicks for these seconds. Meanwhile a blue row at the top shows `Reading the overview from the database …` and a running bar at the bottom; in the terminal version the text stands in the status row at the start. So it no longer appears as "Not responding", white or shrunk.

**Folders without games.** A folder such as `bios` or `saves` holds no games. `n` marks the highlighted folder as `no games`: it is neither scanned (not by `Scan all` and `--scan-all` either) nor opened, does not count in the total, and `Hide empty` hides it; if that switch is on, the status row says after `n` that the folder is hidden now and `h` shows it. If the folder went into another (such as `sms` into `mastersystem`), it leaves this merge. What the database knew about it is deleted. A folder `no games` goes whole into the golden copy, as it is (`bios`, `bezels`). So does a folder with laserdisc games for Daphne (`daphne`): a game there is a folder `ace.daphne` with its ROM in `roms/ace.zip`, and the `gamelist.xml` names the `.daphne` folders. It goes into the golden copy with `roms/`, media folders and `gamelist.xml`; its page counts every `.daphne` folder as one game, and the export takes the entries along. If it should not go in at all, such as a folder with programs (`kodi`, `teamzt`) or a genre collection of many systems (`shmups`), press `n` a second time: the state is then `left out`, the folder stays out of the golden copy, and the next `F12` removes what an earlier one copied from it. A third `n` makes it a normal folder again; it is then `not scanned` and can go into a merge again. There is no button for it on purpose. A `left out` folder stands in yellow and italics, like a subfolder that is not integrated.

**Spreading mixed folders.** A collection by genre or series such as `Retropie32: shmups` or `Retropie32: collections` holds games of many systems. `j` on a folder without a known system looks at which platforms its games belong to; on a NAS this takes a few seconds, because the program looks into the ZIPs for it. If games belong to a platform, it asks whether to spread them and first gives the numbers: how many games go where (such as `pcengine 41, megadrive 29, snes 24`), how many files stay out and why (`arcade set 312, CD image 13, .bin 3`) and where the list of the files not assigned will be. Otherwise `j` chooses the first folder of a merge as always.
- The platform is recognized by the file extension, for a ZIP by the extension of the game file inside; the whole ZIP then goes into the folder unchanged. The basis is a table of all consoles and home computers after RetroPie and ES-DE ([extensions table](docs/extensions-table.md)): extensions only one system uses (`.gba`, `.nds`, `.a26`, `.d64`, `.adf` …), and those a console uses by nature and others only through a shared emulator (`.sms` Master System, `.md` and `.smd` Mega Drive, `.nes` NES, `.pce` PC Engine).
- A subfolder named after a platform or an emulator (`neogeo`, `fba`, `mame2003`) gives its ZIPs and the files of this platform to it. Media folders (`downloaded_images`, `snap`, `wheel`) and save games (`.srm`, `.hi`, `.nv`, `.fs`) do not count.
- What cannot be assigned clearly stays out: `.bin`, CD images (`.chd`, `.cue`, `.iso`, `.img`, `.pbp`), extensions of several systems (`.rom`, `.dsk` …) and arcade sets (ZIPs with many chip files; you cannot tell which system they are for).
- A subfolder of a folder without a system whose files can none of them be assigned (`collections/pacman` with only MAME sets) stands grey and in italics with the note `pacman  (assignment not possible, see Not distributed.txt)` and the state `left out`. `j` would only integrate it into the folder without a system, which no export takes; so nothing can be changed on it: `j`, `Enter` and the other keys only give the reason and the list. Its files are in the list of the files not distributed, even if the folder above it is not spread. At the top of this list it says what to do: move the files in the collection by hand into the folder of the right platform (MAME arcade sets for example to `mame`) and scan that platform; the program itself moves nothing.
- After `Yes` the folder itself becomes `left out`, and per platform a folder appears with only its files, such as `Retropie32: shmups [pcengine]`. It goes into the folder of this platform by itself, like an integrated subfolder; the rules decide there about doubles as always. If the golden copy has no folder for a platform yet (such as `x68000`), the new folder becomes this platform itself. In the golden copy the games land flat in the folder of the platform, also from subfolders (`megaman/Mega Man.nes` becomes `nes/Mega Man.nes`). `Scan all` or `F12` scan the new folders.
- What stays out is listed in the game repository in `Not distributed.txt`, per line the full path, the reason and, where known, the possible platform; so you can copy it by hand into the right folders. The file is for all spread folders together and is written anew at every spreading.
- `j` on a spread folder asks whether to take the spreading back. Then the folders per platform vanish, and the folder gets its state from before.

**Changes by hand** (`k`/`x`) are in the database at once in a collection; `Esc` back to the overview, another folder or closing therefore no longer ask whether to discard them. Only for a single folder without a collection does the program still ask. They stay saved, also after closing, until you proceed or scan the platform again. A file you kept with `k` stays kept after that too: after proceeding it no longer counts as an open change, loses its brown background and carries the note `Kept by hand (stays until x)`, also after a new scan and when proceeding removed the number in front of its name. Only `x` hands it back to the rules. If a file changes, its change by hand is dropped.

**Settings for one platform.** While a platform is open, the settings show `General settings` or `NES platform-specific settings` at the top. With the platform-specific choice, the priority, the delete keywords and the choice between plain file and ZIP apply only to this platform; they are stored in the database, and `redundanz_config.json` stays the default for all others. New platform-specific settings start with the default values; going back to `General settings` drops them. The line below the heading of the settings names where they are saved: `redundanz_config.json` or, with the platform-specific choice, the collection's database (the language stays in `redundanz_config.json`). The language always applies to everything. In the overview, such platforms have a `*` after their name.

**Without a window**, `--scan-all` scans all platforms, for example overnight:

```powershell
python rom_cleanup_workbench.py "D:\Game-Repository" --scan-all
```

You can give the game repository or the `roms` folder if it lies in the game repository. If the collection lies elsewhere, give the game repository. If a `roms` folder has no game repository yet, `--scan-all` says so and does nothing; it is created in the window or the terminal version. With `--deep-scan` every file is read again (deep scan). Nothing is ever deleted that way.

## Analysis window

Since the ZIP files have to be unpacked to get the size, SHA-256 checksum and name of their contents, it can take a moment after choosing a directory until the results are shown.

The green row at the top says `Rom Cleanup Workbench` on the left and names the folder on the right; below it `Platform:` in green with the name of the open folder in bold, followed by `*` as in the overview if the platform has its own settings; then comes an empty line. To the right are the main keys of the view, in the list `x Delete`, `k Keep`, `Enter Game info`, `F12 Run the cleanup` and `F1 / ? Help: more keys`, in the overview `Enter Open`, `r Scan`, `a Scan all`, `F1 / ? Help: more keys` and after them `F12 Clean up all`. `F1` or `?` shows all keys, sorted by topic, in place of the list; `Esc`, `F1` or `?` closes them again. In the overview both show the keys of the overview and below them, under `Good to know`, what the states, scanning and Deep Scan mean. The settings show the priority in force. In the overview the word `Collection` is also green. The green second-to-last row shows the status, during the analysis for example `Analyzing: 120 of 2007 files`. Meanwhile a progress bar appears in the middle as well. The window also shows errors, for example in the configuration, and as long as the analysis fails, nothing can be deleted. While deleting, the progress bar appears in the middle and the green row shows for example `Deleting: 120 of 500 files`; the window takes no input until the deletion is finished. Then it reports the result and removes the deleted files from the list without analyzing the folder again; files that could not be deleted stay marked. `F5` analyzes the folder again if you want that. At the bottom right are `Settings...`, in a platform of the collection `Overview` (in the overview `Folder...`) and `Analyze again`; you make the golden copy in the overview with `Golden Copy...`. There is no button to close: `Esc` or `q` leads from a platform to the overview, a second time it closes the program (as does the window's `X`).

If nothing is marked in the whole folder and no file is suspected to be a status or save file, `Nothing to do.` blinks in the middle of the window.

The three option buttons set what the list shows:

- `To delete`: the games of which files are deleted and at least one stays (the default at the first start). Games of which nothing would be left are only in `Removed completely`; the cleanup still deletes their marked files, and the status row counts them. For a problematic game its title row names the reasons in the column `Note`, for example `Different spellings of the name`; the status row counts the problematic games of the view.
- `Removed completely`: the games of which no file would be left, mostly because delete keywords hit all their files (for example `Ikaruga (Japan).cdi` with the delete keyword `Japan`). It is worth a look whether the delete keywords catch too much. The confirmation names these games separately: those removed by delete keywords, as requested, and the others.
- `All games`: all games, for example to look through the game information or to sort by genre. Their files can then also be marked with `x`, and problematic cases without a marked file, such as an unreadable ZIP, appear as well.

**Only game names.** The switch `Only game names` (in the window beside the views, in the terminal to the right of the filter field) or `z` folds the list to the rows with the game names, without dividing lines: so you see at a glance which games the platform has, with rating, players and year in their columns. The filter, the views and sorting by genre still apply. `Tab` jumps from game to game, `Enter` shows the game view of the kept file. `x` and `k` only act on files; in the window a double click or the right arrow opens a single game. A second `z` shows the files again; the choice is remembered.

The window remembers the most recently chosen view and the confirmed status or save files (rule 9) in `rom_cleanup_workbench_settings.json` next to the program.

| Key | Effect |
| --- | --- |
| Arrow keys | select a row, with Shift several (for example all discs of a game) |
| `Tab` / `Shift+Tab` | go to the next / previous game; the first file of the game is selected |
| `x` | mark the file for deletion; it moves to the end of its game |
| `k` | keep the file; it moves to the position the rules give it |
| `1` `2` `3` | the views `To delete`, `Removed completely`, `All games` |
| `z` | show only the game names or the files again (like the switch `Only game names`) |
| `Ctrl` + mouse wheel | enlarge or shrink the font (8 to 32 pt, applies until the window is closed) |
| `s` | same as the button `Settings...`: show or hide the settings for language, priority, delete keywords and ZIP or plain file (see [Settings](#settings)) |
| `/` | go to the filter field |
| `F12` | same as the overview's button `Golden Copy...`: make or update the golden copy, after a question (see [Making the golden copy](#the-collection-many-platforms-and-the-database)); nothing in the collection is deleted |
| `f` | in a platform only a hint: you choose another game repository in the overview (`Esc`, then `f`) |
| `r` or `F5` | analyze again, also reads the configuration again |
| `c` | show the credits |
| `Enter` | in a platform of the collection: everything that is known about the highlighted game (also a double click in the window); `Enter`, `Esc` or `q` closes |
| `n` | in a platform of the collection: mark the selected files as `no game` (for example a BIOS file) or undo that |
| `g` | in a platform of the collection: the gamelist report of the platform |
| `e` | in the game view: edit the information of the game; `Ctrl+S` saves, `Esc` goes back |
| `F1` or `?` | show or hide all keys |
| `q` or `Esc` | close without deleting anything; in a platform of a collection both first go back to the overview; after changes by hand the program asks first |

Horizontal lines separate the games, and every second game has a dark gray background. The column `Size` shows the size of every file in KB, rounded up as in Windows Explorer (`1,234 KB`); `?` means the size could not be read. The size is read during the analysis. Kept files are shown in bold green under `Keep:`, files to be deleted in red under `Marked for deletion`. The window shows white text in Lucida Sans Typewriter 11 pt on a black background. If the font is not installed, Windows silently picks a substitute. Files moved by hand have a brown background and carry the note `By hand`; while the row is selected, it appears blue. The program's notes stay unchanged, even if they refer to a file you have moved.

`Removed completely` hides all games of which something is left, the filter the games that do not match. **Their marked files still do not reach the golden copy.** Games you changed by hand always stay visible, unless the filter hides them.

### Filter

The filter field on the left of the bottom row narrows the current view to games with a file name that contains the pattern. A game stays complete if one of its files matches. The list updates shortly after typing; the file contents are not read.

- `*` stands for any number of characters, `?` for exactly one. All other characters, including `[` and `]`, count literally, and case does not count. Spaces at the start and the end count only in quotation marks: `" by "` finds `Mario by Mick` but not `Moby Dick`; without quotation marks `by` finds both.
- The pattern may appear anywhere in the name: `Beta`, `*Beta*` and `Mario?2` all also find `Super Mario 2 (Beta).nes`. Accordingly, `S*` finds every name containing an `S`, not only names starting with it.
- `Enter`, `Tab` and the down arrow return to the list; `Esc` clears the filter and returns to the list.
- While the cursor is in the field, keys only write there: `x`, `k`, `Enter`, `f`, `r`, `F5` and `Esc` do not perform their list functions.
- The filter stays active after `F5`, after deleting and after choosing another folder. It is not saved.

**The filter only changes the display. Marked files hidden by the filter still do not reach the golden copy.**

### Settings

The button `Settings...` in the bottom row, or `s`, shows the most frequent changes to `redundanz_config.json` in the main window, in place of the file list. On the left are the delete keywords and below them the priority, because the delete keywords decide before the region; on the right the UI language, the choice between plain file and ZIP file, and the favorites. `Save` or `Cancel`, `Esc`, `Ctrl+E` or another click on `Settings...` bring the list back. In the overview of the collection `s` opens the general settings for all platforms; `Save` or `Cancel` lead back to the overview, and changed rules count the states of the platforms anew. Meanwhile the filter, the views, `Analyze again` and `Folder...` are locked, and `x`, `k`, `Enter` and `F12` do nothing, so that nothing can change in the hidden list.

- **Delete keywords:** set which versions of a game are always deleted. Separated by commas, for example `Hack, Hacks`. Files with them are marked for deletion (rule 2).
- **Priority:** sets which regional versions take precedence over others. The best region at the top; extra info such as `Beta` or `Proto` goes after `none`, so that such files come last (rule 6). Select an entry and move it with `Up` and `Down`, remove it with `Remove` or the `Delete` key, and add a new one with the field below the list and `Add` (or `Enter`).
- **UI language:** sets which language the program speaks. Choose one of the six languages. A new language applies from the next start of the program.
- **Same game as a plain file and as a ZIP file:** sets which of the two remains when both are of the same version. `Keep the plain file` (default) marks the ZIP file, `Keep the ZIP file` marks the plain files (see [ZIP files](#zip-files)).
- **Should a mark as favorite or as played (gamelist.xml) override the calculated priority?** `No, only a note in the list` (the default) lets the rules decide; a file that is to be deleted and is a favorite or has play time according to the `gamelist.xml` gets the note `Favorite or played – it will be deleted`. `Yes, keep them first` keeps, within a game, the file that is a favorite, otherwise the one with the most play time; if the rules had kept another single file, that one gives way, and the save files follow the kept file. Applies in general or per platform (`prefer_played` in the configuration).

`Save` writes the file and analyzes the folder again if the priority, the tags or the choice between plain file and ZIP file have changed; if you have changed marks by hand, the program asks first, because these changes are lost. All other entries of the file stay as they are. Wrong values, such as an empty region list or the same region twice, are reported, nothing is written, and the settings stay open. If the file cannot be read, the settings do not open, so that they cannot overwrite entries they do not know. With `--config`, the settings edit that file; with `--priority`, the priority given there still applies to this run.

Only what may get lost unintentionally is problematic. What the delete keywords ask for is intended, and a file whose content is in a kept file (`Content identical to …`) does not get lost. A game counts as problematic if

- none of its files would be kept without delete keywords asking for it (a game that goes entirely because of delete keywords or as a save file without a ROM is shown in `Removed completely`, but is not problematic),
- the content of a marked ZIP does not appear anywhere else (`Game content deviates from the kept version`),
- a ZIP is defective, encrypted or unreadable,
- a file is kept as a suspected status or save file (rule 9),
- the rules only decided by a `Tie` and the marked file has a different content,
- several ZIPs of the same version have different content,
- the file names spell the game differently (`Title 1-2` and `Title 12`) and a marked file of a spelling other than every kept one has a different content,
- a marked file has a different file type than the kept ones (`.nes` and `.sfc`) and its content is in no kept file.

If a delete keyword marks a file, it makes the game problematic in none of these cases.

The window uses `tkinter`, which is part of the usual Python installation on Windows. If it is missing, the program reports this and deletes nothing.

## After the automatic cleanup

Even after the automatic cleanup, redundant game versions may remain. The easiest way to find them is the filter (key `/` and then the name of the game). Then you can mark the files that still need to be deleted.

## Terminal version (Linux)

The same program also runs in a text terminal, for example over SSH (PuTTY, MobaXterm), in `tmux` or on the Linux console. It shows the same list, applies the same rules, and shares `redundanz_config.json`, `rom_cleanup_workbench_settings.json` and `translations.py` with the window.

It starts by itself on Linux when there is no graphical display (neither `DISPLAY` nor `WAYLAND_DISPLAY` is set, as over SSH). `--tui` starts it everywhere else, also on Windows; use it where a graphical display exists but you want the terminal, for example in MobaXterm or under WSL.

It needs [Textual](https://textual.textualize.io/) (tested with 8.2.8). How to install it and start the program is described under [Installation](#installation) and [Usage](#usage).

Without Textual the program says so and deletes nothing. The screen has the rows of the window from top to bottom: the green title row with the folder (in the overview of the collection too, as on every page), the platform with the main keys, the list, the filter field with the switch `Only game names`, the three views and the green status row. In the list every game begins with its name in bold, followed by dashes to the right edge; a note such as `Different spellings of the name` stands in this row. In a narrow terminal, for example the 80 columns of PuTTY, long file names and notes wrap in their column instead of leaving the screen. `Nothing to do.` blinks with the terminal's own blinking; in PuTTY blinking text may have to be switched on first. Questions and messages appear in a frame above the list, with buttons in the language of the program; `No` is preselected.

To the right of the platform are the main keys; `F1` or `?` shows all, grouped by topic. The window and the terminal version have the same keys.

| Key | Effect |
| --- | --- |
| Arrow keys | select a row, with Shift several |
| `Tab` / `Shift+Tab` | next / previous game; its first file is selected |
| `x` / `k` | mark the selected files for deletion / keep them |
| `1` `2` `3` | the views `To delete`, `Removed completely`, `All games` |
| `z` | show only the game names or the files again (like the switch `Only game names`) |
| `/` | go to the filter field (`Enter`, `Tab` or the down arrow return, `Esc` clears) |
| `F12` | make or update the golden copy, after a question (as `Golden Copy...` in the overview; from a platform it goes to the overview for this) |
| `f` | in a platform only a hint: you choose another game repository in the overview (`Esc`, then `f`) |
| `s` | settings (in the overview the general ones for all platforms; afterwards the overview again): `Shift+Up`/`Shift+Down` move a region, `Delete` removes it, `Ctrl+S` saves, `Esc` cancels |
| `r` or `F5` | analyze again |
| `c` | show the credits |
| `Enter` | in a platform of the collection: everything that is known about the highlighted game (also a double click in the window); `Enter`, `Esc` or `q` closes |
| `n` | in a platform of the collection: mark the selected files as `no game` (for example a BIOS file) or undo that |
| `g` | in a platform of the collection: the gamelist report of the platform |
| `e` | in the game view: edit the information of the game; `Ctrl+S` saves, `Esc` goes back |
| `F1` or `?` | show or hide all keys (`?` too, because some terminals keep `F1` for their own help) |
| `q` or `Esc` | close without deleting anything; in a platform of a collection both first go back to the overview; after changes by hand the program asks first |
| In a question | `Left`/`Right` choose a button, `Enter` presses it, `Esc` answers `No`; a question with long lines (a path, the dry run of an export) grows wider, up to 110 columns and never wider than the terminal, and leaves a column of space before the scroll bar |

The mouse works too: a click selects a row, the wheel scrolls, and the views and buttons can be clicked. Letters typed in a field stay in the field, also when typed fast or pasted: an `x` in the filter never marks a file.

**Colors and characters.** With 256 colors or more, the terminal version uses the colors of the window, but black behind every game (no stripes). Where the terminal only has 16 colors (`TERM=xterm`, `TERM=linux`), it switches to plain ANSI colors: blue selection, green title and status rows, green kept and red marked files, brown rows with black text changed by hand. On the Linux console, in terminals such as `vt100`, and when the locale names a charset other than UTF-8 (for example `en_US` or `de_DE.ISO-8859-1`), it draws only ASCII characters: views as `(*)`, frames from `+`, `-` and `|`. `--ascii` forces this. If the terminal shows only gray and black, `echo $TERM` tells how the terminal reports itself. PuTTY reports itself as `xterm` (16 colors); for the window's colors, set *Connection → Data → Terminal-type string* to `xterm-256color`. MobaXterm reports itself as `xterm-r6` (an old xterm with 8 colors); there choose `xterm-256color` in the session under *Edit session → Terminal settings → Terminal type*, or for new sessions under *Settings → Configuration → Terminal*, and open the session again. With any terminal, `export TERM=xterm-256color` in the `~/.bashrc` of the computer the Workbench runs on works too. File names and texts in other scripts, such as Japanese, still need a terminal and font that can show them.

Differences from the window: no font zoom of its own, because the font belongs to the terminal; some terminals zoom themselves, MobaXterm for example with `Ctrl` and the mouse wheel, in PuTTY it is done under *Window → Appearance*; and the games are not striped but start with a dashed line. With 16 colors, the green rows have black text, which stays readable on a light green. While deleting, the terminal version deletes in the background and shows the progress bar; all keys are locked until it is finished. The window and the terminal version keep their view and the confirmed save files in the same `rom_cleanup_workbench_settings.json`.

## Configuration: `redundanz_config.json`

The file is next to the program and is read again for every analysis. Language, priority, delete keywords and the choice between plain file and ZIP file are easiest to change in the window with `Settings...` (see [Settings](#settings)). In the file itself, it is enough to rearrange the order in `region_priority` and save the file:

```json
"region_priority": ["USA", "Europe", "none", "Japan", "Beta"],
"delete_tags": [],
"prefer_zip": false,
"prefer_played": false,
```

If the file contains an error, such as a misspelled entry, no analysis takes place and nothing is deleted. This is the file as shipped: the language is English, the priority USA, Europe, none, Japan, Beta, there are no delete keywords, the plain file remains next to a ZIP file, and favorites and played games only get a note. Files without a region therefore come before Japanese ones. If the file or an entry is missing, the same defaults apply.

- `language`: the language of the window, the notes and the terminal output (see below).
- `region_priority`: regions and extra info, the best first. `none` stands for files without a known region; the words of the other languages (`keine`, `nessuna`, `ninguna`, `aucune`, `なし`) work as well. Extra info such as `Beta` after `none` puts such files last (rule 6); `Beta` also matches `Beta 2`.
- `region_aliases`: other spellings of a region, for example `Europa` for `Europe`. The short forms `U`, `E` and `J` of GoodTools names such as `Title (J) [o1].nes` are included.
- `delete_tags`: the delete keywords, extra info that always leads to deletion (rule 2). The list is empty by default. A delete keyword counts as a whole word anywhere inside a bracket: `Hack` matches `(Hack)`, `(Hack 2)`, `(Hack by Someone)` and `(Micks Hack)`, but not `(Hacks)` or `(Hackers)`, nor a word outside the brackets as in `Hack Attack (USA)`; if you want to delete hacks, enter both `Hack` and `Hacks`.
- `part_tags`: parts of a version, for example `Disc 1`.
- `prefer_zip`: `false` (default) keeps the plain file when a game exists as a plain file and as a ZIP file of the same version, `true` keeps the ZIP file.
- `prefer_played`: `false` (default) lets the rules decide for favorites and played games and only gives a note, `true` prefers to keep the file that is a favorite or has the most play time (see [Settings](#settings)).

Older files may still contain `low_priority_tags`, extra info with the lowest priority. The program reads its entries as if they stood at the end of `region_priority`, after `none`; the settings move them there when they save, and the entry disappears.

### Language

```json
"language": "de",
```

| Value | Language |
| --- | --- |
| `en` | English (default) |
| `de` | German |
| `it` | Italian |
| `es` | Spanish |
| `fr` | French |
| `ja` | Japanese |

The language applies to the window, the notes and the terminal output, and the program reads it at the start: after changing it, close the program and start it again. `F5` does not switch the language. An unknown value counts as an error in the configuration, as described above. The rules decide the same way in every language. The texts are in `translations.py`.

For Japanese, Windows shows the characters in a substitute font, because Lucida Sans Typewriter has no Japanese characters.

## Rules

Some files the program skips entirely: they appear nowhere and are never deleted. Brackets are `( )`, `[ ]` and `{ }`, the same everywhere: for the game name, the priority, the versions and the delete keywords.

- Files whose name starts with `gamelist`, regardless of case. They are no ROM files.
- Hidden files: names starting with a dot, such as `.xxx` or `.DS_Store`, and files with the Windows attribute "hidden".

1. Files belong together if the text before the first bracket is the same. Case, spaces, hyphens and underscores do not count, so `Pac-Man` = `Pac Man` = `Pac_Man` = `PacMan`. So `Title 1-2` = `Title 12` as well. Also `und` = `and` = `&` = `&&`, `Sullivan's` = ``Sullivan`s`` = `Sullivan´s` = `Sullivans` (apostrophes do not count), the Roman numerals `I` to `IX` as a whole word equal to `1` to `9` (`Final Fantasy VII` = `Final Fantasy 7`; from `X` on they stay as they are, because `Mega Man X` and `Mega Man 10` are two games) and `The Title` = `Title The` = `Title, The` = `Title` count as the same. A `The` in the middle of the name does count, however. Likewise `vs` = `vs.` = `versus`. A number in front of the name, for example from a numbered collection, does not count: `057 Robocop vs Terminator` = `057 - Robocop vs Terminator` = `Robocop vs Terminator`. If the name consists only of the number (`1942`) or the number is attached to the word (`2Fast`), it stays part of the name; `4 in 1` and `3 in 1` stay different games. Because the names then match only through the comparison, the game counts as problematic (`Different spellings of the name`) if a marked file of the other spelling has a different content than the kept ones. Files also belong together if they have the same name in the `gamelist.xml` (from your own, from another collection, a scraper or changed by hand; the brackets do not count) and their unpacked ROM has the same size, unless their file names carry different numbers (`Angry Birds` and `Angry Bird 2` stay apart; a list number at the front such as `085` does not count): `Adventure Island Classic (Europe).zip` and `Hudson's Adventure Island (USA).zip` are the same game under two titles. The other rules then decide as usual, mostly by the region. The name alone is not enough, because scrapers often give different games the same name. Excepted are arcade folders (`mame`, `fbneo` …), where clones are named like their original, and the name `ZZZ(notgame)`, with which Skraper marks files that are not games.
2. Files with a delete keyword (`delete_tags`, none by default, for example `Hack` and `Hacks`) are always marked, even if it is the only file of the game. `k` keeps such a file nevertheless. The note then says `Deleted according to delete keyword (Hack) - as requested`; there is no warning about the content for such files, since their content is meant to go. Exception: if a bracket names several regions and one of them is exactly the delete keyword, but another is a region from your priority list, the delete keyword does not apply to that bracket. `(Japan, USA)` is also the USA version: with the delete keyword `Japan` and `USA` in the list it stays and is sorted in as the USA version; `(Japan)` alone is still marked. Files that a scraper marks in the `gamelist.xml` as not a game are marked as well: Skraper calls them `ZZZ(notgame):#NONGAME`, such as test cartridges, demos and cheat cartridges. The note then says `Not a game according to the scraper (ZZZ(notgame) in the gamelist.xml)`, and `k` keeps such a file anyway, because the mark also hits some real games. Never marked here are BIOS files (a known BIOS or “BIOS” in the file or scraper name) and the arcade folders. What the program itself treats as no game, that is BIOS, helper files of Batocera, save games and settings, still goes into the golden copy.
3. Of the remaining files, the one with the best entry in `region_priority` is kept. Within one bracket the best entry counts: with `(USA, Japan)`, the better of the two. Across brackets the worst counts: `(USA) (Beta)` counts as `Beta` (rule 6).
4. All files of the same version are kept together, for example `(Disc 1)` and `(Disc 2)` or `.cue` and `.bin`. Everything else is marked. Exception: if only some of these files have a number in front of the name (`073 Batman (USA).sfc` and `Batman (USA).sfc`), those with the number are kept and the others are marked (`Name with number preferred`). Second exception: if two plain files with the same extension and the same brackets have the same content, for example `Bard's Tale, The (USA).nes` and `Bard's Tale  The (USA).nes`, only one stays; the other is marked (`Content identical to …`). The one that stays is the one with a save file, in a collection otherwise the one with favorite, play time, play count or game information from the `gamelist.xml`, otherwise the one without double spaces in its name, otherwise the first by rule 8. `(Disc 1)` and `(Disc 2)` or `.cue` and `.bin` never count as copies of each other.
5. A region that is not in `region_priority` counts as `none`. This also applies to information such as `(Rev 1)`.
6. Extra info such as `Beta`, `Proto` or `Alpha` is written into `region_priority` after `none`. Files with it come after all others, even after files without a region, and in the order of the list: with `none, Beta, Proto`, a Beta comes before a Proto. They are only kept if there is no better file of the game. Among themselves, the region counts again, then the version from rule 7, then the number after the extra info: `Beta 2` wins over `Beta 1`, and `Beta 1` over `Beta` without a number. The numbers are compared numerically (`Beta 10` before `Beta 9`). The losing file gets the note `Older beta`.
7. With equal priority, the highest version number wins, compared numerically (`v1.10` before `v1.9`). Recognized in brackets are `v1.1`, `Ver 1.1`, `Version 1.1`, `Rev 1` and `Rev A`; in the game name only the form `Title v1.1`, also with `-` or `_` instead of a space. A file without a version loses to one with a version. The region counts before the version.
8. After that, the file with a number in front of the name wins (`073 Batman` before `Batman`), then the one with less extra information, then a file without ZIP (with `prefer_zip`: a ZIP file), then the alphabet. The report then shows `Tie`.
9. A file that is smaller than 1/4 of the largest file of the game is set aside before rules 3 to 8 and kept: it may be a status or save file. It therefore can neither be deleted nor push out the real ROM, for example `1941.state` the file `1941.zip`. The note column then shows `Suspected status or save file`, and the game counts as problematic. Such a game appears in `To delete` and `All games`, even if none of its files is marked. When deleting, the program confirms all other suspected files as legitimate: they stay where they are, are still never deleted and no longer appear in `To delete`, also after `F5` or a restart. The confirmation names their number. The program remembers them with path and size in `rom_cleanup_workbench_settings.json`; if the size changes, the file is suspected again. If nothing is marked, `F12` offers to confirm them without deleting anything. ZIPs count with their unpacked size. This does not apply to a small normal file next to a large normal file of its own version, for example a `.cue` next to its `.bin`, not to a file with the same extension as the largest file (a small `.nes` next to a large `.nes` is a ROM that rules 3 to 8 decide on) and not to files marked because of `delete_tags` or a defective ZIP. With `x` you can still mark the file by hand. Save files with a typical extension (`.srm`, `.sav`, `.eep`, `.mpk`, `.fla`, `.sra`, `.rtc`, `.dsv`, `.mcr`, `.state`, `.state1` …, `.state.auto`, `.st0` …, `.ss0` …) do not fall under this rule: an emulator loads a save file only if it is named exactly like the ROM (without extension). A save file is therefore only kept if a kept file has exactly this name, for example `Mario Kart 64 (USA).srm` next to `Mario Kart 64 (USA).n64`. Every other one is marked, also one of another region or another version such as `Mario Kart 64 (U) [!].mpk`, with the note `Save file without a ROM file of the same name`. Delete keywords apply to save files too.
10. In the golden copy every kept file loses the number in front of the name, with the spaces, dots, hyphens or underscores after it: `073 Batman (USA).sfc` becomes `Batman (USA).sfc`, `057 - Robocop.md` becomes `Robocop.md`. In the collection the name stays as it is. The number stays if a `.cue`, `.gdi`, `.m3u`, `.mds`, `.toc` or `.ccd` file belongs to the game (it names the file names in its content) or if the name without the number is taken already. The contents of ZIPs are not renamed. The title row of a game shows the name as the first kept file spells it (`Street Fighter II` or `Street Fighter 2`), always without number; if you move files with `k` or `x`, the title follows. A number counts as a list number only where that is certain: with a leading zero (`057`), with a separator after it (`057 - `, `283. `) or if the same game is there without a number too (`283 Dynamite Bowl` beside `Dynamite Bowl (J)`); if one number of a game is certain, all its numbers count as list numbers. Otherwise the number belongs to the title and stays, in the file name as in the title row: `1080 Snowboarding`, `720 Degrees`.

## ZIP files

Every ZIP file is read completely, even if it is the only file of a game. Its content is compared with the other files of the game using SHA-256.

- **Same content as a kept file:** The ZIP file is marked, and the report names the file with the same content.
- **If a ZIP and a plain file remain after the selection:** The ZIP is always marked, even with different content, if it is the only file containing a part such as `(Disc 1)` or if it is unreadable.
- **With `Keep the ZIP file` (`prefer_zip`):** It is the other way round: next to a readable ZIP file of the same version, the plain files are marked (`ZIP file preferred`). If the content of such a file does not appear in a kept ZIP, the report shows `Game content deviates from the kept ZIP file` and the game counts as problematic (`Content of a marked plain file is not kept`). An unreadable ZIP pushes out no plain file. The priority still comes first: a plain `(USA)` file wins over a `(Japan)` ZIP.
- **Several ZIPs of the same version with different content:** All are kept, and the report points this out.
- **Marked, but content does not appear in any kept file:** The report shows `Game content deviates from the kept version`. The file stays marked.
- **No region or version in the ZIP name:** The information is taken from the files in the ZIP, provided they have the same game name.
- **Defective or encrypted ZIP:** The file is always marked, even if it is the only file of the game. The content of an encrypted ZIP is not checked.
- **Locked ZIP or unknown method (for example Deflate64):** This says nothing about the condition of the file. Without a plain file of the game, it is kept and named in the report.

## Developing it further with Claude Code

The program is free software: you can clone the repository and develop it further with [Claude Code](https://claude.com/claude-code), without programming yourself. That is also how it was written.

1. Install Claude Code. It needs a Claude subscription or an account for the Claude API. On Windows in PowerShell:

   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```

   On Linux:

   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   ```

2. Clone the repository and start Claude Code in it:

   ```bash
   git clone https://github.com/arved9926/rom-cleanup-workbench.git
   cd rom-cleanup-workbench
   claude
   ```

3. Describe in your own words what should change, for example "Add an option that only shows ZIP files". Claude Code reads the code, suggests changes and asks before it changes files or runs commands. Then let it run the tests (`python -m unittest` in the folder `Rom Cleanup Workbench`) and try the change on a copy of your collection.

The plans of earlier changes are in `docs/`. If you pass on your changes, you must publish them under the GPL as well.

**Building the installation packages.** `installer\build_windows.ps1` builds `RomCleanupWorkbench.exe` (only the window) with PyInstaller and from it, with Inno Setup 6, the Setup.exe and a ZIP file, into `installer\Output`; the version comes from the last Git tag or from `-Version`. It needs `python -m pip install pyinstaller pillow` and `winget install JRSoftware.InnoSetup`. For Linux, `sh installer/build_linux.sh [version]` builds the AppImage and the `.tar.gz`, also into `installer/Output`, with window and terminal version. Build it best on Ubuntu 22.04 (for example as a second system in WSL: `wsl --install Ubuntu-22.04`), so that the package also runs on older distributions; there it needs `sudo apt install python3-venv python3-tk binutils` and, in a virtual environment, `pip install pyinstaller textual==8.2.8 pillow`, whose Python `PYTHON=…` names. The script fetches appimagetool by itself the first time.

## License and disclaimer

Copyright (C) 2026 M. Kärcher

Rom Cleanup Workbench is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. The full text is in [LICENSE](<../LICENSE>).

**Use at your own risk.** The program writes and deletes files in the golden copy and in Targets; it only reads your collection, and there is no warranty of any kind; whoever uses it bears all risks connected with it. We strongly recommend having a backup of your own ROM collection.

## Credits

- Idea: M. Kärcher
- Programming: Claude Code
