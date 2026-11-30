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

This stage copies the games (files and game folders); pictures, videos and the gamelist.xml follow.
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from workbench_platforms import ANBERNIC_ANDROID, ANBERNIC_LINUX, BATOCERA, BACKENDS, target_name

# The folder below the target that holds the platform folders.
ROOT_FOLDERS = {BATOCERA: "roms", ANBERNIC_LINUX: "Roms", ANBERNIC_ANDROID: "ROMs"}
# Folders of a platform that hold media, not games: left out in this stage.
_MEDIA_FOLDERS = {"media", "downloaded_images", "downloaded_media", "imgs", "art", "artwork"}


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


@dataclass
class ExportPlan:
    root: Path
    backend: str
    target: Path  # the folder the platform folders go into (…/Roms)
    platforms: list
    skipped: list  # [(folder, reason)]
    problem: str | None = None

    @property
    def files(self) -> int:
        return sum(len(platform.copies) for platform in self.platforms)

    @property
    def size(self) -> int:
        return sum(platform.size for platform in self.platforms)

    def message(self) -> str:
        from translations import tr

        lines = [tr("export.question", backend=backend_label(self.backend), target=str(self.target),
                    files=self.files, size=_megabytes(self.size),
                    current=sum(platform.current for platform in self.platforms))]
        shared: dict[str, list[str]] = {}
        for platform in self.platforms:
            shared.setdefault(platform.target, []).append(platform.folder)
        lines.append("\n".join(
            f"{platform.folder} → {platform.target}"
            + (f"  ({tr('export.files', count=len(platform.copies))})" if platform.copies else
               f"  ({tr('export.unchanged')})")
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
    from workbench_db import SIDE_FILE_EXTENSIONS
    from workbench_gamelist import category_of

    found = []
    for current, folders, names in os.walk(directory):
        here = Path(current)
        top = here == directory
        folders[:] = sorted(name for name in folders if not name.startswith(".") and not (
            top and (category_of(name) or name.casefold() in _MEDIA_FOLDERS)))
        for name in sorted(names):
            if name.startswith(".") or (top and (name.casefold().startswith("gamelist")
                                                 or Path(name).suffix.casefold() in SIDE_FILE_EXTENSIONS)):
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
            if _unchanged(source_dir / relative, target / name / destination):
                platform.current += 1
                continue
            platform.copies.append((relative, destination))
            try:
                platform.size += (source_dir / relative).stat().st_size
            except OSError:
                pass
        plan.platforms.append(platform)
    return plan


@dataclass
class ExportOutcome:
    copied: int = 0
    linked: int = 0
    errors: list = field(default_factory=list)

    def message(self, plan: ExportPlan) -> str:
        from translations import tr

        text = tr("export.done", files=self.copied + self.linked, linked=self.linked, target=str(plan.target))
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
        for relative, destination in platform.copies:
            done += 1
            if progress:
                progress(tr("export.copying", platform=platform.folder, done=done, total=total), done, total)
            source, target = source_dir / relative, target_dir / destination
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                if same_drive is None:
                    same_drive = os.stat(plan.root).st_dev == os.stat(plan.target).st_dev
                if target.exists():
                    target.unlink()  # an older copy: replaced, never written into (it may be a hard link)
                if same_drive:
                    try:
                        os.link(source, target)
                        outcome.linked += 1
                        continue
                    except OSError:
                        same_drive = False  # the file system has no hard links: copy from now on
                shutil.copy2(source, target)
                outcome.copied += 1
            except OSError as error:
                outcome.errors.append(f"{platform.folder}/{relative}: {error}")
    return outcome
