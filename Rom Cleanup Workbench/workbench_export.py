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

"""Export: the collection, laid out anew for a target system in another folder (an SD card, say).

The collection itself (the golden copy) is only read. Each platform goes into the folder the target
system expects for its system (snes -> SFC on Anbernic's stock Linux); systems the target does not know
are left out. Where the target keeps several systems in one folder (nes and famicom in FC), a file of
the same name and other content gets the source folder's name added, as when merging. A file the target
holds already, with the same size and time, is not copied again, so a second export copies only what
changed. Files in the target that the export does not name stay. On the same drive the files are hard
links: no space is used twice.

Game information and media go along in the form of the target: Knulli and Batocera get the gamelist.xml
and the media in the platform folder, as in the collection; Anbernic's stock Linux one picture per game,
Imgs/<ROM name>.png, and no gamelist; Android (ES-DE) ES-DE/gamelists/<system>/gamelist.xml and the media
in ES-DE/downloaded_media/<system>/<covers, screenshots ...>, named like the ROM.
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from workbench_platforms import ANBERNIC_ANDROID, ANBERNIC_LINUX, BATOCERA, BACKENDS, target_name

# The folder below the target that holds the platform folders.
ROOT_FOLDERS = {BATOCERA: "roms", ANBERNIC_LINUX: "Roms", ANBERNIC_ANDROID: "ROMs"}
# Folders of a platform that hold media, not games: the games' media go along by the database instead.
_MEDIA_FOLDERS = {"media", "downloaded_images", "downloaded_media", "imgs", "art", "artwork"}
# Anbernic's stock Linux shows one picture per game: the first category a game has, in this order.
_PICTURE_ORDER = ("boxart", "box", "cover", "3dbox", "image", "screenshot", "thumbnail", "mix", "miximage",
                  "titlescreen", "titleshot", "marquee", "wheel", "logo")
# ES-DE's media folders by our categories; a game gets the first of its categories for each folder.
_ESDE_FOLDERS = {
    "boxart": "covers", "box": "covers", "cover": "covers", "thumbnail": "covers", "3dbox": "3dboxes",
    "backcover": "backcovers", "boxback": "backcovers", "image": "screenshots", "screenshot": "screenshots",
    "titlescreen": "titlescreens", "titleshot": "titlescreens", "marquee": "marquees", "wheel": "marquees",
    "logo": "marquees", "video": "videos", "manual": "manuals", "fanart": "fanart", "mix": "miximages",
    "miximage": "miximages", "physicalmedia": "physicalmedia", "cartridge": "physicalmedia",
}
# Where a medium from outside the platform folder (ES-DE's downloaded_media) goes for Knulli and Batocera.
_BATOCERA_FOLDERS = {"video": "videos", "manual": "manuals"}


def backend_label(backend: str) -> str:
    from translations import tr

    return tr(f"export.backend.{backend}")


@dataclass
class ExportPlatform:
    """One platform of the export: where it goes and what is copied."""

    folder: str
    system: str
    target: str  # the folder name in the target system
    copies: list = field(default_factory=list)  # [(relative source path, relative target path)], with "/"
    current: int = 0  # files the target holds already, unchanged
    renamed: list = field(default_factory=list)  # the copies whose name gets "[folder]": same name, other content
    size: int = 0  # bytes to copy
    names: dict = field(default_factory=dict)  # every game file's relative path -> its path in the target
    media: list = field(default_factory=list)  # [(source path, target path, convert to PNG)]
    media_current: int = 0  # media the target holds already
    no_png: int = 0  # pictures for Anbernic Linux that are no PNG and cannot be converted here


@dataclass
class ExportPlan:
    root: Path
    backend: str
    target: Path  # the folder the platform folders go into (…/Roms)
    platforms: list
    skipped: list  # [(folder, reason)]
    problem: str | None = None
    gamelists: list = field(default_factory=list)  # [(path, text)]: new or changed gamelist.xml files

    @property
    def files(self) -> int:
        """Everything to write: games, media and gamelists."""
        return sum(len(platform.copies) + len(platform.media) for platform in self.platforms) + len(self.gamelists)

    @property
    def size(self) -> int:
        return sum(platform.size for platform in self.platforms)

    def message(self) -> str:
        from translations import tr

        lines = [tr("export.question", backend=backend_label(self.backend), target=str(self.target),
                    files=sum(len(platform.copies) for platform in self.platforms), size=_megabytes(self.size),
                    current=sum(platform.current for platform in self.platforms))]
        media = sum(len(platform.media) for platform in self.platforms)
        lines.append(tr("export.media", media=media,
                        current=sum(platform.media_current for platform in self.platforms),
                        gamelists=len(self.gamelists)))
        no_png = sum(platform.no_png for platform in self.platforms)
        if no_png:
            lines.append(tr("export.no_png", count=no_png))
        shared: dict[str, list[str]] = {}
        for platform in self.platforms:
            shared.setdefault(platform.target, []).append(platform.folder)
        lines.append("\n".join(
            f"{platform.folder} → {platform.target}"
            + (f"  ({tr('export.files', count=len(platform.copies) + len(platform.media))})"
               if platform.copies or platform.media else f"  ({tr('export.unchanged')})")
            for platform in self.platforms))
        together = [f"{target}: {', '.join(folders)}" for target, folders in shared.items() if len(folders) > 1]
        if together:
            lines.append(tr("export.together", folders="\n".join(together)))
        renamed = [(platform.folder, new) for platform in self.platforms for _old, new in platform.renamed]
        if renamed:
            lines.append(tr("export.renamed", count=len(renamed), example=PurePosixPath(renamed[0][1]).name))
        if self.skipped:
            lines.append(tr("export.skipped", folders="\n".join(f"{folder}: {reason}" for folder, reason in self.skipped)))
        lines.append(tr("export.rules"))
        return "\n\n".join(lines)


def _megabytes(size: int) -> str:
    return f"{size / 1024 / 1024:,.0f} MB" if size >= 1024 * 1024 else f"{size / 1024:,.0f} KB"


def target_folder(chosen: Path, backend: str) -> Path:
    """The folder that receives the platform folders: the chosen one if it is a roms folder already
    (roms, Roms, ROMs), else that folder below it which the target system expects."""
    chosen = Path(chosen)
    if chosen.name.casefold() == "roms":
        return chosen
    return chosen / ROOT_FOLDERS[backend]


def _inside(path: Path, folder: Path) -> bool:
    try:
        Path(os.path.abspath(path)).relative_to(os.path.abspath(folder))
        return True
    except ValueError:
        return False


def _game_files(directory: Path) -> list[str]:
    """What a platform's export copies: its game files and game folders (DOS, ScummVM, multi-disc
    folders), without the gamelist.xml, side files, hidden files and media folders."""
    from workbench_db import PLATFORM_SIDE_EXTENSIONS
    from workbench_gamelist import category_of

    found = []
    for current, folders, names in os.walk(directory):
        here = Path(current)
        top = here == directory
        folders[:] = sorted(name for name in folders if not name.startswith(".") and not (
            top and (category_of(name) or name.casefold() in _MEDIA_FOLDERS)))
        for name in sorted(names):
            if name.startswith(".") or (top and (name.casefold().startswith("gamelist")
                                                 or Path(name).suffix.casefold() in PLATFORM_SIDE_EXTENSIONS)):
                continue
            found.append((here / name).relative_to(directory).as_posix())
    return found


def _unchanged(source: Path, target: Path) -> bool:
    """The target holds the file already: the same size and, to the second, the same time (copy2 and hard
    links keep the time; FAT keeps it to two seconds)."""
    try:
        first, second = source.stat(), target.stat()
    except OSError:
        return False
    return first.st_size == second.st_size and abs(first.st_mtime - second.st_mtime) <= 2


def export_plan(root: Path, backend: str, chosen: Path, config, progress=None) -> ExportPlan:
    """Plans the export of every platform with a known system; reads, changes nothing.
    progress(text, done, total) counts the platforms."""
    from translations import tr
    from workbench_db import NO_GAMES, _same_content, overview

    root = Path(root)
    target = target_folder(chosen, backend)
    plan = ExportPlan(root, backend, target, [], [])
    if backend not in BACKENDS:
        plan.problem = tr("export.unknown_backend", backend=backend)
        return plan
    if _inside(target, root) or _inside(root, target):
        plan.problem = tr("export.inside", target=str(target), root=str(root))
        return plan
    from workbench_platforms import system_of

    rows = [row for row in overview(root, config) if row.state != NO_GAMES]
    for row in rows:
        if row.system is None and not row.has_games:
            row.system = system_of(row.folder)  # only game folders (DOS, ScummVM): recognized by the name
    planned: dict[str, dict[str, str]] = {}  # target folder -> {relative path casefolded: source folder}
    # The folder of the standard name first: its files keep their names where two share a target folder.
    rows.sort(key=lambda row: (row.folder != row.system, row.folder.casefold()))
    for number, row in enumerate(rows, 1):
        if progress:
            progress(tr("export.checking", platform=row.folder), number, len(rows))
        if not row.has_games and (row.system is None or not _game_files(root / row.folder)):
            continue  # bios, themes and the like
        if row.system is None:
            plan.skipped.append((row.folder, tr("export.no_system")))
            continue
        name = target_name(row.system, backend)
        if name is None:
            plan.skipped.append((row.folder, tr("export.not_known", system=row.system,
                                                backend=backend_label(backend))))
            continue
        platform = ExportPlatform(row.folder, row.system, name)
        taken = planned.setdefault(name.casefold(), {})
        source_dir = root / row.folder
        for relative in _game_files(source_dir):
            destination = relative
            owner = taken.get(relative.casefold())
            if owner is not None and owner != row.folder:
                if _same_content(source_dir / relative, root / owner / relative):
                    continue  # the other platform brings the very same file
                path = PurePosixPath(relative)
                destination = str(path.with_name(f"{path.stem} [{row.folder}]{path.suffix}"))
                platform.renamed.append((relative, destination))
            taken[destination.casefold()] = row.folder
            platform.names[relative] = destination
            if _unchanged(source_dir / relative, target / name / destination):
                platform.current += 1
                continue
            platform.copies.append((relative, destination))
            try:
                platform.size += (source_dir / relative).stat().st_size
            except OSError:
                pass
        plan.platforms.append(platform)
    _plan_information(plan)
    return plan


def can_convert() -> bool:
    """Whether pictures can be turned into PNG here (Pillow installed)."""
    try:
        import PIL.Image  # noqa: F401
    except ImportError:
        return False
    return True


def _source_of(root: Path, folder: str, path: str) -> Path:
    path = Path(path)
    return path if path.is_absolute() else root / folder / path


def _plan_information(plan: ExportPlan) -> None:
    """The game information and media of every platform, in the target's form (see the module's text)."""
    from workbench_db import Collection
    from workbench_gamelist import build_gamelist

    converting = can_convert()
    gamelists: dict[Path, list] = {}  # target gamelist.xml -> entries
    used: dict[Path, Path] = {}  # target medium -> its source: two sources for one name get the folder's name
    with Collection(plan.root) as collection:
        for platform in plan.platforms:
            names = {relative.casefold(): destination for relative, destination in platform.names.items()}
            for item in collection.game_info(platform.folder).values():
                if item["kind"] not in ("game", "folder"):
                    continue
                rom = names.get(item["rom"].removeprefix("./").casefold())
                if rom is None:
                    continue  # its file is not exported (deleted since, say)
                media = {category: [path for path in paths if _source_of(plan.root, platform.folder, path).is_file()]
                         for category, paths in (item.get("media") or {}).items()}
                media = {category: paths for category, paths in media.items() if paths}
                entry = dict(item, rom=rom, media={})
                if plan.backend == BATOCERA:
                    for category, paths in media.items():
                        for path in paths:
                            target = _batocera_medium(plan, platform, category, path, used)
                            entry["media"].setdefault(category, []).append(
                                target.relative_to(plan.target / platform.target).as_posix())
                    gamelists.setdefault(plan.target / platform.target / "gamelist.xml", []).append(entry)
                elif plan.backend == ANBERNIC_LINUX:
                    _anbernic_picture(plan, platform, rom, media, converting)
                else:
                    _esde_media(plan, platform, rom, media, used)
                    gamelists.setdefault(plan.target.parent / "ES-DE" / "gamelists" / platform.target / "gamelist.xml",
                                         []).append(entry)
    for path, entries in sorted(gamelists.items()):
        text = build_gamelist(entries, None, path.parent.name)
        try:
            if path.read_text(encoding="utf-8") == text:
                continue
        except OSError:
            pass
        plan.gamelists.append((path, text))


def _add_medium(platform: ExportPlatform, source: Path, target: Path, used: dict, convert: bool = False) -> Path:
    """Plans one medium; a target name another source has taken gets the platform folder's name."""
    if used.get(target) not in (None, source):
        target = target.with_name(f"{target.stem} [{platform.folder}]{target.suffix}")
    used[target] = source
    if not convert and _unchanged(source, target):
        platform.media_current += 1
        return target
    if convert and target.exists():
        platform.media_current += 1  # a converted picture: kept once written
        return target
    platform.media.append((source, target, convert))
    try:
        platform.size += source.stat().st_size
    except OSError:
        pass
    return target


def _batocera_medium(plan: ExportPlan, platform: ExportPlatform, category: str, path: str, used: dict) -> Path:
    """Knulli and Batocera: a medium keeps its place in the platform folder; one from outside it goes to
    images, videos or manuals, under its own name."""
    source = _source_of(plan.root, platform.folder, path)
    relative = PurePosixPath(path)
    if Path(path).is_absolute() or ".." in relative.parts:
        relative = PurePosixPath(_BATOCERA_FOLDERS.get(category, "images"), source.name)
    return _add_medium(platform, source, plan.target / platform.target / relative, used)


def _anbernic_picture(plan: ExportPlan, platform: ExportPlatform, rom: str, media: dict, converting: bool) -> None:
    """Anbernic's stock Linux: one picture per game, Imgs/<ROM name>.png; a picture in another format is
    converted if Pillow is there, else counted as left out."""
    for category in _PICTURE_ORDER:
        for path in media.get(category, []):
            source = _source_of(plan.root, platform.folder, path)
            if source.suffix.casefold() not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"):
                continue
            target = plan.target / platform.target / "Imgs" / (PurePosixPath(rom).stem + ".png")
            if source.suffix.casefold() == ".png":
                _add_medium(platform, source, target, {})
            elif converting:
                _add_medium(platform, source, target, {}, convert=True)
            else:
                platform.no_png += 1
            return


def _esde_media(plan: ExportPlan, platform: ExportPlatform, rom: str, media: dict, used: dict) -> None:
    """Android with ES-DE: ES-DE/downloaded_media/<system>/<folder>/<ROM name>.<ext>, the first fitting
    category per folder."""
    base = plan.target.parent / "ES-DE" / "downloaded_media" / platform.target
    done = set()
    for category in sorted(media, key=lambda name: (_PICTURE_ORDER + (name,)).index(name)):
        folder = _ESDE_FOLDERS.get(category)
        if folder is None or folder in done:
            continue
        done.add(folder)
        source = _source_of(plan.root, platform.folder, media[category][0])
        stem = PurePosixPath(rom).stem
        _add_medium(platform, source, base / folder / (stem + source.suffix.casefold()), used)


@dataclass
class ExportOutcome:
    copied: int = 0
    linked: int = 0
    converted: int = 0
    gamelists: int = 0
    errors: list = field(default_factory=list)

    def message(self, plan: ExportPlan) -> str:
        from translations import tr

        text = tr("export.done", files=self.copied + self.linked + self.converted, linked=self.linked,
                  target=str(plan.target))
        if self.gamelists or self.converted:
            text += "\n" + tr("export.done_information", gamelists=self.gamelists, converted=self.converted)
        if self.errors:
            text += "\n\n" + tr("export.errors", errors="\n".join(self.errors[:20]))
        return text


def run_export(plan: ExportPlan, progress=None) -> ExportOutcome:
    """Copies the planned files; on the same drive as hard links. The collection is only read. A file that
    cannot be copied is named and the others go on. progress(text, done, total) counts the files."""
    from translations import tr

    outcome = ExportOutcome()
    total, done = plan.files, 0
    same_drive = None
    for platform in plan.platforms:
        source_dir, target_dir = plan.root / platform.folder, plan.target / platform.target
        jobs = [(source_dir / relative, target_dir / destination, False) for relative, destination in platform.copies]
        for source, target, convert in jobs + platform.media:
            done += 1
            if progress:
                progress(tr("export.copying", platform=platform.folder, done=done, total=total), done, total)
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                if same_drive is None:
                    same_drive = os.stat(plan.root).st_dev == os.stat(target.parent).st_dev
                if target.exists():
                    target.unlink()  # an older copy: replaced, never written into (it may be a hard link)
                if convert:
                    from PIL import Image

                    with Image.open(source) as picture:
                        picture.save(target, "PNG")
                    outcome.converted += 1
                    continue
                if same_drive:
                    try:
                        os.link(source, target)
                        outcome.linked += 1
                        continue
                    except OSError:
                        same_drive = False  # the file system has no hard links: copy from now on
                shutil.copy2(source, target)
                outcome.copied += 1
            except Exception as error:  # OSError, or a picture Pillow cannot read
                outcome.errors.append(f"{platform.folder}: {source.name}: {error}")
    for path, text in plan.gamelists:
        done += 1
        if progress:
            progress(tr("export.copying", platform=path.parent.name, done=done, total=total), done, total)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(path.name + ".tmp")
            temporary.write_bytes(text.encode("utf-8"))
            os.replace(temporary, path)
            outcome.gamelists += 1
        except OSError as error:
            outcome.errors.append(f"{path}: {error}")
    return outcome
