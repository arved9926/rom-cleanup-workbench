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

"""Enriching the collection from the gamelist.xml files of another roms folder (the donor).

The donor and the collection are only read: empty fields are filled in the database, and media of a
category the ROM has none of are noted there with their place in the donor; the golden copy copies them.
Nothing is overwritten. Favorite, play time and the like describe how someone played elsewhere and are
not taken. Enriching from the same donor again can first discard what it gave (discard_enrichment).

A donor game belongs to one of ours (most certain first): same content (checksum), same file name,
or the same game in the same region, if exactly one donor game fits.
"""
from __future__ import annotations

import hashlib
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from translations import tr

# How someone played elsewhere: never taken.
PERSONAL = frozenset({"favorite", "hidden", "playcount", "playtime", "last_played"})

# Folder names that stand for the same system; a donor folder is paired by name, else by one of these.
ALIASES = [
    {"atari2600", "a2600", "2600"}, {"atari5200", "a5200", "5200"}, {"atari7800", "a7800", "7800"},
    {"megadrive", "genesis", "md"}, {"mastersystem", "sms"}, {"gamegear", "gg"},
    {"pcengine", "tg16", "turbografx16", "turbografx", "pce"}, {"snes", "sfc", "superfamicom", "supernintendo"},
    {"n64", "nintendo64"}, {"gb", "gameboy"}, {"gbc", "gameboycolor"}, {"gba", "gameboyadvance"},
    {"psx", "ps1", "playstation"}, {"segacd", "megacd"}, {"sega32x", "32x"}, {"neogeo", "neo-geo"},
    {"colecovision", "coleco"}, {"intellivision", "intv"}, {"c64", "commodore64"},
]

STEPS = (1, 2, 3)  # 1 same content, 2 same file name, 3 same game and region
DONOR = "donor"  # the origin of a medium noted by enriching: a file in the donor, copied by the golden copy


def _same_system(first: str, second: str) -> bool:
    first, second = first.casefold(), second.casefold()
    return first == second or any(first in group and second in group for group in ALIASES)


def pair_platforms(root: Path, donor: Path) -> tuple[list[tuple[Path, Path]], list[str]]:
    """(our platform folder, donor folder) for every donor folder with a gamelist.xml, or without one but with
    subfolders (only media, as a scraper keeps them: downloaded_images, manuals; Merkliste 70); and the donor
    folders without a partner."""
    from workbench_db import Collection, folder_path
    from workbench_gamelist import GAMELIST_NAME

    root = Path(root)
    with Collection(root) as collection:
        ours = [directory for directory in collection.platform_folders() if not collection.is_no_games(directory.name)]
        merges = collection.merges()
        no_games = {key for key in merges if collection.is_no_games(key)}
    try:
        donors = sorted((folder for folder in Path(donor).iterdir()
                         if folder.is_dir() and ((folder / GAMELIST_NAME).is_file() or _media_only(folder))),
                        key=lambda folder: folder.name.casefold())
    except OSError:
        donors = []

    def group(directory: Path) -> list[Path]:
        """The folder with those it goes into or that go into it (j, v, Merkliste 51): pspminis and psp/PSP-
        go into psp, so the donor's psp fills them too."""
        head = merges.get(directory.name, directory.name)
        keys = [head, *sorted((key for key, target in merges.items() if target == head and key not in no_games),
                              key=str.casefold)]
        return [directory] + [folder_path(root, key) for key in keys
                              if key != directory.name and folder_path(root, key).is_dir()]

    paired, unpaired, taken = [], [], set()
    for folder in donors:
        exact = [directory for directory in ours if directory.name.casefold() == folder.name.casefold()]
        partner = exact or [directory for directory in ours if _same_system(directory.name, folder.name)]
        if partner:
            paired.append((folder, partner))
            taken.add(partner[0])
        else:
            unpaired.append(folder.name)
    # Each of ours takes from one donor folder: the one paired with it by name first, then the one paired
    # with a folder of its group.
    pairs = []
    for folder, partner in paired:
        pairs.append((partner[0], folder))
        for directory in [*partner[1:], *(item for directory in partner for item in group(directory))]:
            if directory not in taken:
                taken.add(directory)
                pairs.append((directory, folder))
    return pairs, unpaired


def _media_only(folder: Path) -> bool:
    """A donor folder without a gamelist.xml whose subfolders may hold media (Merkliste 70)."""
    try:
        with os.scandir(folder) as found:
            return any(entry.is_dir() and not entry.name.startswith(".") for entry in found)
    except OSError:
        return False


def _sha256(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def _game_and_regions(name: str, config) -> tuple[str, frozenset]:
    from rom_cleanup_workbench import game_key, parse_tag_groups
    from workbench_regions import with_letters

    name = Path(name).name
    game, groups = parse_tag_groups(name)
    tags = [tag for group in with_letters(name, groups) for tag in group]
    regions = frozenset(config.canonical(tag) for tag in tags if config.is_region(config.canonical(tag)))
    return game_key(game), regions


def _media_folder(category: str, info: dict | None, donor_path: str) -> str:
    """Where a copied medium goes: the folder our platform already uses for the category, else the
    donor's own folder if it is a media folder, else the category's plural (images, videos ...)."""
    from workbench_gamelist import category_of

    for paths in ((info or {}).get("media") or {}).values():
        for path in paths:
            parent = PurePosixPath(path).parent
            if not Path(path).is_absolute() and str(parent) != "." and category_of(parent.name) == category:
                return str(parent)
    parent = PurePosixPath(donor_path).parent
    if not Path(donor_path).is_absolute() and str(parent) != "." and category_of(parent.name) == category:
        return str(parent)
    return category if category.endswith("s") else category + "s"


@dataclass
class Match:
    rom: str  # ours
    donor_rom: str
    step: int
    values: dict = field(default_factory=dict)  # column -> value to fill
    genreid: str | None = None
    # (category, source file, path in our platform folder, found only by the rules' name comparison)
    media: list = field(default_factory=list)
    replaces: dict = field(default_factory=dict)  # column -> our shorter value the donor's longer one replaces

    def gives(self) -> bool:
        return bool(self.values or self.genreid is not None or self.media)


@dataclass
class PlatformPlan:
    directory: Path
    donor: Path
    matches: list = field(default_factory=list)  # only those that give something
    entries: int = 0  # donor entries read
    unmatched: int = 0  # donor entries no ROM of ours matched
    problem: str | None = None
    key: str | None = None  # the folder as the database names it, where it is a subfolder (mame/MAME)
    donor_key: str | None = None

    @property
    def name(self) -> str:
        return self.key or self.directory.name

    @property
    def donor_name(self) -> str:
        return self.donor_key or self.donor.name

    def steps(self) -> dict[int, int]:
        return {step: sum(1 for match in self.matches if match.step == step) for step in STEPS}


@dataclass
class EnrichPlan:
    root: Path
    donor: Path
    platforms: list = field(default_factory=list)
    unpaired: list = field(default_factory=list)

    def longer(self) -> int:
        """Descriptions of ours a longer one of the donor replaces."""
        return sum(len(match.replaces) for platform in self.platforms for match in platform.matches)

    def fields(self) -> int:
        return sum(len(match.values) + (match.genreid is not None)
                   for platform in self.platforms for match in platform.matches)

    def media(self) -> int:
        return sum(len(match.media) for platform in self.platforms for match in platform.matches)

    def media_by_name(self) -> int:
        return sum(1 for platform in self.platforms for match in platform.matches
                   for item in match.media if item[3])

    def games(self) -> int:
        return sum(len(platform.matches) for platform in self.platforms)

    def message(self) -> str:
        """The dry run: per platform what would be filled, the matches by name to look at, what is left out."""
        within = Path(self.donor) == Path(self.root)  # the collection itself (its arcade folders, Merkliste 22)
        lines = [tr("enrich.question_within" if within else "enrich.question", donor=self.donor, games=self.games(),
                    fields=self.fields(), media=self.media())]
        if within:
            lines.append(tr("enrich.within"))
        if self.longer():
            lines.append(tr("enrich.longer", count=self.longer()))
        if self.media_by_name():
            lines.append(tr("enrich.media_by_name", count=self.media_by_name()))
        empty = []
        for platform in self.platforms:
            if platform.problem:
                lines.append(tr("enrich.platform_skipped", platform=platform.name, reason=platform.problem))
                continue
            if not platform.matches:
                empty.append(platform.name)  # one line for all of these, at the end
                continue
            steps = platform.steps()
            if within:  # only the same content counts, and there is no other collection's entries to miss
                lines.append(tr("enrich.platform_within", platform=platform.name, donor=platform.donor_name,
                                games=len(platform.matches)))
                continue
            lines.append(tr("enrich.platform", platform=platform.name, donor=platform.donor_name,
                            games=len(platform.matches), content=steps[1], file_name=steps[2], name=steps[3],
                            unmatched=platform.unmatched))
        by_name = [(platform.name, match) for platform in self.platforms for match in platform.matches
                   if match.step == 3]
        if by_name:
            shown = [f"{platform}: {match.rom} ← {match.donor_rom}" for platform, match in by_name[:40]]
            if len(by_name) > 40:
                shown.append(tr("enrich.more", count=len(by_name) - 40))
            lines.append(tr("enrich.by_name") + "\n" + "\n".join(shown))
        if empty:
            lines.append(tr("enrich.no_match", names=", ".join(empty)))
        if self.unpaired:
            lines.append(tr("enrich.unpaired", names=", ".join(self.unpaired)))
        return "\n\n".join(lines)


def _plan_platform(root: Path, directory: Path, donor: Path, config, report=None) -> PlatformPlan:
    from rom_cleanup_workbench import save_file_stem
    from workbench_db import Collection
    from workbench_gamelist import COLUMNS, GAMELIST_NAME, find_media, read_gamelist

    plan = PlatformPlan(directory, donor)
    with Collection(root) as collection:
        key = collection.key(directory)
        if key != directory.name:  # a collection subfolder (psp/PSP-)
            plan.key = key
        facts = collection.load_facts(key)
        info = collection.game_info(key)
    if facts is None:
        plan.problem = tr("enrich.not_scanned")
        return plan
    try:  # one listing gives size and time of every file (no question per file on a network drive)
        with os.scandir(donor) as listing:
            donor_stamps = {item.name: (item.stat().st_size, item.stat().st_mtime_ns)
                            for item in listing if item.is_file()}
    except OSError as error:
        plan.problem = str(error)
        return plan
    if not (donor / GAMELIST_NAME).is_file():
        _plan_media_only(plan, root, donor, facts, info)
        return plan
    donor_roms = {name: donor / name for name in donor_stamps}
    gamelist = read_gamelist(donor / GAMELIST_NAME, donor, donor_roms, any_rom=True)
    if gamelist.unreadable:
        plan.problem = tr("enrich.unreadable")
        return plan
    entries = [entry for entry in gamelist.entries if entry.kind == "game"]
    plan.entries = len(entries)
    # Media in the donor's folders that its gamelist.xml does not link: by the exact name, or strictly by
    # the rules' name comparison (same game, same brackets, exactly one entry).
    linked = {path for entry in entries for _category, path in entry.media}
    found = find_media(donor, [entry.rom for entry in entries], linked, strict=True)
    unlinked: dict[str, list] = {}
    for rom, category, path, _stamp in found.assigned:
        unlinked.setdefault(rom, []).append((category, path, False))
    for rom, category, path, _stamp in found.equivalent:
        unlinked.setdefault(rom, []).append((category, path, True))

    ours = [item for item in facts if save_file_stem(Path(item.name)) is None
            and (info.get(item.name) or {}).get("kind") != "no_game"]
    sizes = {item.size for item in ours if not item.is_zip and item.size is not None}
    sizes |= {member.size for item in ours if item.members for member in item.members}

    # Step 1: the donor's ROM contents, read only where a size matches one of ours. What was read once is kept
    # in the database (Merkliste 53): the next run, and the next of our folders paired with the same donor
    # folder (psp, psp/PSP-, pspminis), read only files that are new or changed.
    by_content: dict[str, list] = {}  # checksum -> the donor entries holding such a file
    content_sizes: set[int] = set()  # sizes of the donor contents read: only ours of these sizes are hashed
    cache_key = os.path.normcase(os.path.abspath(donor))
    with Collection(root) as collection:
        known = collection.donor_checksums(cache_key)
    learned: dict[str, tuple[tuple[int, int], dict[str, tuple]]] = {}
    for number, entry in enumerate(entries, 1):
        if report:
            report(plan.name, number, len(entries), "reading")
        path = donor / entry.rom
        if "/" in entry.rom or entry.rom not in donor_roms:
            continue
        stamp = donor_stamps[entry.rom]
        old = known.get(entry.rom)
        members = dict(old[1]) if old is not None and old[0] == stamp else None
        try:
            if path.suffix.casefold() == ".zip":
                archive = None
                try:
                    if members is None:
                        archive = zipfile.ZipFile(path)
                        members = {info_.filename: (info_.file_size, None) for info_ in archive.infolist()
                                   if not info_.is_dir()}
                        learned[entry.rom] = (stamp, members)
                    for member, (size, digest) in members.items():
                        if size not in sizes:
                            continue
                        if digest is None:
                            if archive is None:
                                archive = zipfile.ZipFile(path)
                            digest = hashlib.sha256(archive.read(member)).hexdigest()
                            members[member] = (size, digest)
                            learned[entry.rom] = (stamp, members)
                        _add_content(by_content, digest, entry)
                        content_sizes.add(size)
                finally:
                    if archive is not None:
                        archive.close()
            elif stamp[0] in sizes:
                digest = (members or {}).get("", (None, None))[1]
                if digest is None:
                    digest = _sha256(path)
                    if digest:
                        learned[entry.rom] = (stamp, {"": (stamp[0], digest)})
                if digest:
                    _add_content(by_content, digest, entry)
                    content_sizes.add(stamp[0])
        except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, KeyError):
            continue
    if learned:
        with Collection(root) as collection:
            collection.save_donor_checksums(cache_key, learned)
    by_name = {}
    by_game: dict[tuple, list] = {}
    for entry in entries:
        by_name.setdefault(PurePosixPath(entry.rom).name.casefold(), entry)
        by_game.setdefault(_game_and_regions(entry.rom, config), []).append(entry)

    # Our plain files of these sizes whose checksum the scan did not need: read now (with progress,
    # CD images are large) and kept in the database, so that the next run does not read them again.
    unknown = [item for item in ours if not item.is_zip and item.size in content_sizes and not item.sha256]
    computed: dict[str, str] = {}
    for number, item in enumerate(unknown, 1):
        if report:
            report(plan.name, number, len(unknown), "comparing")
        path = directory / item.name
        try:
            before = path.stat()
        except OSError:
            continue
        digest = _sha256(path)
        if digest is None:
            continue
        item.sha256 = digest
        if (before.st_size, before.st_mtime_ns) == (item.size, item.mtime_ns):
            computed[item.name] = digest  # the file the scan saw, unchanged: worth keeping
    if computed:
        with Collection(root) as collection:
            collection.update_checksums(plan.name, computed)

    # A plain file whose content two of our games share (the same audio track in Crazy Taxi 2 and Dead or Alive
    # 2) says nothing about which game it belongs to: it is matched by name only.
    games_of: dict[str, set] = {}
    for item in ours:
        if not item.is_zip and item.sha256:
            games_of.setdefault(item.sha256, set()).add(_game_and_regions(item.name, config)[0])
    shared = {digest for digest, games in games_of.items() if len(games) > 1}

    used = set()
    for item in ours:
        match, step = None, None
        contents = [member.sha256 for member in item.members or [] if member.size in content_sizes]
        if not item.is_zip and item.size in content_sizes and item.sha256 and item.sha256 not in shared:
            contents.append(item.sha256)
        match = _same_content(contents, len(item.members or []) if item.is_zip else 1, by_content)
        step = 1 if match is not None else None
        if match is None:
            match = by_name.get(item.name.casefold())
            step = 2 if match is not None else None
        if match is None:
            candidates = by_game.get(_game_and_regions(item.name, config), [])
            if len(candidates) == 1:
                match, step = candidates[0], 3
        if match is None:
            continue
        used.add(id(match))
        found = _fill(item.name, match, step, info.get(item.name), donor, directory, COLUMNS,
                      unlinked.get(match.rom, []))
        if found.gives():
            plan.matches.append(found)
    plan.unmatched = sum(1 for entry in entries if id(entry) not in used)
    return plan


def _plan_media_only(plan: PlatformPlan, root: Path, donor: Path, facts, info: dict) -> None:
    """A donor folder of only media, as a scraper keeps them (Skraper: downloaded_images/<name>-boxart.png,
    manuals/<name>_(us).pdf; Merkliste 70): they go to our ROMs by the name, exactly or strictly by the rules'
    name comparison, as the media a donor's gamelist.xml does not link. Only a category our game lacks."""
    from rom_cleanup_workbench import save_file_stem
    from workbench_gamelist import find_media

    ours = [item.name for item in facts if save_file_stem(Path(item.name)) is None
            and (info.get(item.name) or {}).get("kind") != "no_game"]
    found = find_media(donor, ours, strict=True)
    media: dict[str, list] = {}
    for rom, category, path, _stamp in found.assigned:
        media.setdefault(rom, []).append((category, path, False))
    for rom, category, path, _stamp in found.equivalent:
        media.setdefault(rom, []).append((category, path, True))
    plan.entries = len(media)
    for rom in sorted(media):
        mine = info.get(rom) or {}
        have = set((mine.get("media") or {}).keys())
        match = Match(rom, rom, 2)
        stem = Path(rom).stem
        for category, path, by_name in sorted(media[rom], key=lambda item: (item[2], item[1])):
            if category is None or category in have:
                continue
            source = donor / path
            target = f"{_media_folder(category, mine, path)}/{stem}-{category}{source.suffix.casefold()}"
            have.add(category)
            match.media.append((category, source, target, by_name))
        if match.gives():
            plan.matches.append(match)


def _add_content(by_content: dict, digest: str, entry) -> None:
    entries = by_content.setdefault(digest, [])
    if not any(other is entry for other in entries):
        entries.append(entry)


def _same_content(contents: list, total: int, by_content: dict):
    """The donor entry with our file's content: for a ZIP the one that holds more than half of its files, and
    more of them than any other. Games of one arcade board share chips (the same PROMs in Pac-Man, Ms. Pac-Man
    and Pengo): one file in common makes no match."""
    from workbench_gamelist import title_of

    scores: dict[int, list] = {}
    for digest in set(contents):
        for entry in by_content.get(digest, []):
            scores.setdefault(id(entry), [entry, 0])[1] += 1
    if not scores:
        return None
    ranked = sorted(scores.values(), key=lambda pair: -pair[1])
    best, count = ranked[0]
    if count * 2 <= max(total, 1):
        return None
    tied = [entry for entry, number in ranked if number == count]
    # Several donor entries with the same content: no match for a ZIP; for a plain file only if they are
    # copies of one game (the same name before the brackets), not different games sharing a file.
    if len(tied) > 1 and (total > 1 or len({title_of(entry.rom).casefold() for entry in tied}) > 1):
        return None
    return best


# Fields where the donor's longer text replaces ours (a short arcade-history note by the full history).
LONGER_WINS = ("description",)


def _fill(rom: str, entry, step: int, ours: dict | None, donor: Path, directory: Path, columns,
          unlinked=()) -> Match:
    """What the donor entry gives our ROM: empty fields, a genre number, media of a missing category."""
    match = Match(rom, entry.rom, step)
    ours = ours or {}
    edited = ours.get("edited") or set()
    for column in columns:
        if column in PERSONAL or column in edited:
            continue
        value = entry.values.get(column)
        mine = ours.get(column)
        if column == "name" and ours.get("created"):
            mine = None  # an empty entry's name is only the file name
        if value not in (None, "") and mine in (None, ""):
            match.values[column] = value
        elif column in LONGER_WINS and value not in (None, "") and len(str(value).strip()) > len(str(mine).strip()):
            match.values[column] = value  # the longer description wins (Merkliste 21); discarding brings ours back
            match.replaces[column] = mine
    has_genreid = any(item[0] == "genreid" for item in ours.get("extra") or [])
    donor_genreid = next((item[1] for item in entry.extra if item[0] == "genreid" and item[1]), None)
    if donor_genreid and not has_genreid and "genreid" not in edited:
        match.genreid = donor_genreid
    have = set((ours.get("media") or {}).keys())  # also media our files have by the name comparison
    stem = Path(rom).stem
    for category, path, by_name in [*((category, path, False) for category, path in entry.media), *unlinked]:
        if category in have:
            continue
        source = Path(path) if Path(path).is_absolute() else donor / path
        if not source.is_file():
            continue
        target = f"{_media_folder(category, ours, path)}/{stem}-{category}{source.suffix.casefold()}"
        have.add(category)
        match.media.append((category, source, target, by_name))
    return match


def enrich_plan(root: Path, donor: Path, config, progress=None) -> EnrichPlan:
    """The dry run: reads the donor and decides what would be filled; changes nothing.

    progress(platform, done, total, phase) reports per platform the donor entries read (phase
    "reading") and then our files whose content is compared for the first time ("comparing").
    """
    root, donor = Path(root), Path(donor)
    if donor.resolve() == root.resolve():
        return _plan_within(root, config, progress)
    pairs, unpaired = pair_platforms(root, donor)
    plan = EnrichPlan(root, donor, unpaired=unpaired)
    for directory, folder in pairs:
        plan.platforms.append(_plan_platform(root, directory, folder, config, progress))
    return plan


@dataclass
class EnrichOutcome:
    games: int = 0
    fields: int = 0
    media: int = 0
    errors: list = field(default_factory=list)
    changed: list = field(default_factory=list)  # platform folders whose information changed

    def message(self) -> str:
        text = tr("enrich.done", games=self.games, fields=self.fields, media=self.media)
        if self.errors:
            text += "\n\n" + tr("enrich.errors", errors="\n".join(self.errors[:20]))
        return text


def apply_enrich(plan: EnrichPlan, progress=None) -> EnrichOutcome:
    """Carries out the dry run: fills the database, with the media's places in the donor. Copies nothing.

    progress(done, total) counts the games.
    """
    from workbench_db import Collection

    outcome = EnrichOutcome()
    total = plan.games()
    done = 0
    with Collection(plan.root) as collection:
        for platform in plan.platforms:
            if platform.problem or not platform.matches:
                continue
            source = f"{plan.donor.name}/{platform.donor_name}"
            with collection._db:  # one transaction per platform
                _apply_platform(collection, platform, source, outcome, progress, total, done)
            done += len(platform.matches)
            if platform.directory not in outcome.changed:
                outcome.changed.append(platform.directory)
    return outcome


def _apply_platform(collection, platform, source: str, outcome, progress, total: int, done: int) -> None:
    """One platform of the enrichment: fills its entries and notes its media in the donor."""
    for match in platform.matches:
        copied = [(category, str(Path(file).absolute())) for category, file, _target, _by_name in match.media]
        if match.values or match.genreid is not None or copied:
            collection.enrich(platform.name, match.rom, match.values, match.genreid, copied,
                              f"{source}/{match.donor_rom}", origin=DONOR, replaces=match.replaces)
            outcome.games += 1
            outcome.fields += len(match.values) + (match.genreid is not None)
            outcome.media += len(copied)
        done += 1
        if progress:
            progress(done, total)


def donor_stamp(collection, donor: Path) -> str:
    """What a donor and the own collection look like now, in short: the size and time of every gamelist.xml
    of the donor and the own files' number and size. Equal to the stamp of the last enrichment: nothing
    new to fill (Merkliste 54)."""
    from workbench_gamelist import GAMELIST_NAME

    parts = []
    try:
        folders = sorted((folder for folder in Path(donor).iterdir() if folder.is_dir()),
                         key=lambda folder: folder.name.casefold())
    except OSError:
        folders = []
    for folder in folders:
        try:
            stat = (folder / GAMELIST_NAME).stat()
        except OSError:
            try:  # only media (Merkliste 70): a file added or taken away changes its folder's time
                with os.scandir(folder) as found:
                    times = sorted(f"{entry.name}:{entry.stat().st_mtime_ns}" for entry in found if entry.is_dir())
            except OSError:
                continue
            if times:
                parts.append(f"{folder.name}=" + ",".join(times))
            continue
        parts.append(f"{folder.name}={stat.st_size}:{stat.st_mtime_ns}")
    return collection.files_stamp() + "|" + ";".join(parts)


_PAIRED: dict[tuple, frozenset] = {}  # what waiting_platforms found out: listing a donor on a NAS takes a while


def waiting_platforms(collection) -> frozenset:
    """Our platform folders with a partner in a collection that was included only for its information and media and
    waits for its first F12 (Merkliste 307): which of their games get something, only F12 finds out."""
    waiting = set()
    for name, folder in collection.donors():
        if collection.donor_stamp(name) is not None:
            continue
        try:
            key = (str(collection.root), str(folder), folder.stat().st_mtime_ns)
        except OSError:  # away: F12 passes it over
            continue
        if key not in _PAIRED:
            _PAIRED[key] = frozenset(collection.key(ours) for ours, _donor in pair_platforms(collection.root, folder)[0])
        waiting |= _PAIRED[key]
    return frozenset(waiting)


def enrich_from_donors(root: Path, config, progress=None) -> list[tuple[str, int]]:
    """F12 enriches from every collection included only for its information and media (Merkliste 54),
    where it or the own collection changed since the last time: [(name, games enriched)]. One that cannot
    be reached is left for the next time. progress(text, done, total) per platform read."""
    from workbench_db import Collection

    with Collection(root) as collection:
        donors = [(name, folder, collection.donor_stamp(name)) for name, folder in collection.donors()]
    done = []
    for name, folder, before in donors:
        if not folder.is_dir():
            continue
        with Collection(root) as collection:
            stamp = donor_stamp(collection, folder)
        if stamp == before:
            continue
        plan = enrich_plan(root, folder, config, None if progress is None else (
            lambda platform, number, total, _phase, name=name: progress(f"{name}: {platform}", number, total)))
        outcome = apply_enrich(plan) if plan.games() else EnrichOutcome()
        with Collection(root) as collection:
            collection.set_donor_stamp(name, donor_stamp(collection, folder))
        done.append((name, outcome.games))
    return done


WITHIN = "within"  # the stamp of the arcade folders among themselves


def enrich_within(root: Path, config, progress=None) -> int:
    """F12 lets the own arcade folders fill each other (Merkliste 21, by itself since Merkliste 69), where
    their files or information changed since the last time. Only the database changes. Returns the games
    that got something."""
    from workbench_db import Collection

    def stamp() -> str:
        with Collection(root) as collection:
            folders = [folder for (folder,) in collection._db.execute("SELECT folder FROM platforms")
                       if is_arcade_folder(folder)]
            return collection.files_stamp() + "|" + collection.info_stamp(folders)

    now = stamp()
    with Collection(root) as collection:
        if collection.stamp(WITHIN) == now:
            return 0
    plan = _plan_within(Path(root), config, None if progress is None else (
        lambda platform, number, total, _phase: progress(platform, number, total)))
    games = apply_enrich(plan).games if plan.games() else 0
    with Collection(root) as collection:
        collection.set_stamp(WITHIN, stamp())
    return games


def enriched_from(root: Path, donor: Path) -> tuple[int, int]:
    """What an earlier enrichment from donor left in the database: (games with its fields, its media)."""
    from workbench_db import Collection

    with Collection(root) as collection:
        return collection.enrichment_of(Path(donor).name, str(Path(donor).absolute()))


def discard_enrichment(root: Path, donor: Path) -> tuple[int, int]:
    """Drops what enriching from donor gave: its fields (an entry it created gets its file name again) and
    its media. Fields edited by hand since stay. Returns (games, media) changed."""
    from workbench_db import Collection

    with Collection(root) as collection:
        return collection.discard_enrichment(Path(donor).name, str(Path(donor).absolute()))


# Arcade boards whose games keep one short name in every emulator (joust.zip in arcade, mame and fbneo).
ARCADE_BOARDS = frozenset({"cps1", "cps2", "cps3", "neogeo", "naomi", "naomi2", "atomiswave", "model2", "model3"})


def is_arcade_folder(folder: str) -> bool:
    """A folder of arcade games (mame, fbneo, arcade, cps1 ..., also mame/MAME)."""
    from workbench_platforms import ARCADE, manufacturer, system_of

    for name in reversed(PurePosixPath(folder).parts):
        if manufacturer(name) == ARCADE or (system_of(name) or name.strip().casefold()) in ARCADE_BOARDS:
            return True
    return False


def _plan_within(root: Path, config, report=None) -> EnrichPlan:
    """Enriching the collection from itself (Merkliste 21): its arcade folders among themselves. A game takes
    from the same file in another arcade folder, the same short name and the same content (more than half of
    its ZIP's files), what that one knows: empty fields, missing media, the longer description. Information
    that folder got from another collection counts too. Reads only the database, no files."""
    from types import SimpleNamespace

    from rom_cleanup_workbench import save_file_stem
    from workbench_db import Collection, folder_path
    from workbench_gamelist import COLUMNS

    plan = EnrichPlan(root, root)
    with Collection(root) as collection:
        folders = [folder for (folder,) in collection._db.execute("SELECT folder FROM platforms ORDER BY folder")
                   if is_arcade_folder(folder)]
        facts, infos = {}, {}
        for folder in folders:
            loaded = collection.load_facts(folder)
            if loaded is not None:
                facts[folder], infos[folder] = loaded, collection.game_info(folder)
    folders = [folder for folder in folders if folder in facts]

    def contents(item) -> set:
        if item.members:
            return {member.sha256 for member in item.members if member.sha256}
        return {item.sha256} if item.sha256 else set()

    by_name: dict[str, list] = {}  # file name -> (folder, item) in every arcade folder
    for folder in folders:
        for item in facts[folder]:
            by_name.setdefault(item.name.casefold(), []).append((folder, item))
    for number, folder in enumerate(folders, 1):
        if report:
            report(folder, number, len(folders), "reading")
        info = infos[folder]
        chosen: dict[str, list] = {}  # donor folder -> its matches
        for item in facts[folder]:
            ours = info.get(item.name) or {}
            if save_file_stem(Path(item.name)) is not None or ours.get("kind") == "no_game":
                continue
            mine = contents(item)
            if not mine:
                continue
            best = None
            for other, twin in by_name.get(item.name.casefold(), []):
                if other == folder:
                    continue
                theirs = infos[other].get(twin.name) or {}
                if theirs.get("kind") == "no_game" or len(mine & contents(twin)) * 2 <= len(mine):
                    continue
                values = {column: theirs.get(column) for column in COLUMNS
                          if theirs.get(column) not in (None, "") and not (column == "name" and theirs.get("created"))}
                media = [(category, path if Path(path).is_absolute() else str(folder_path(root, other) / path))
                         for category, paths in (theirs.get("media") or {}).items() for path in paths]
                entry = SimpleNamespace(rom=twin.name, values=values, extra=theirs.get("extra") or [], media=media)
                found = _fill(item.name, entry, 1, ours, folder_path(root, other), folder_path(root, folder), COLUMNS)
                if found.gives() and (best is None or _richer(found, best[1])):
                    best = (other, found)
            if best is not None:
                chosen.setdefault(best[0], []).append(best[1])
        for other, matches in sorted(chosen.items()):
            platform = PlatformPlan(folder_path(root, folder), folder_path(root, other), matches=matches, entries=len(facts[other]),
                                    key=folder, donor_key=other)
            plan.platforms.append(platform)
    return plan


def _richer(match: Match, other: Match) -> bool:
    """Which twin gives more: the longer description first, then the more fields and media."""
    def weight(item: Match) -> tuple:
        return (len(str(item.values.get("description") or "")), len(item.values) + len(item.media))
    return weight(match) > weight(other)

