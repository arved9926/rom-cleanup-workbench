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

"""One game as its view shows it (Enter), the same for the collection and the golden copy (Merkliste 165).

What is known about it as blocks of workbench_view, its media as tiles, what it lacks by the choice in the
ScreenScraper settings, and its discarded versions. The window and the terminal draw this in their own way.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from translations import tr

# In the order of the view; the rest (sort name, play time, ...) stands further down.
_FIRST = ("genre", "rating", "release_date", "players", "publisher", "developer", "region", "lang")
_LAST = ("sortname", "favorite", "hidden", "kidgame", "playcount", "playtime", "last_played", "xml_id")
# The tiles that are always there, with the media that serve them, the best first.
_TILES = (("boxart", ("boxart", "box", "cover")),
          ("image", ("screenshot", "snap", "image", "titleshot", "titlescreen", "title", "mix", "miximage")),
          ("wheel", ("wheel", "logo", "marquee")), ("video", ("video",)), ("manual", ("manual",)))
PICTURES = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"})
_OPENS = PICTURES | {".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v", ".pdf", ".cbz", ".svg"}


@dataclass
class Tile:
    """A medium of the view, or the place of one that is not there (path None)."""

    category: str
    label: str
    path: Path | None = None
    lacking: bool = False  # chosen in the ScreenScraper settings, and not there

    @property
    def is_picture(self) -> bool:
        return self.path is not None and self.path.suffix.casefold() in PICTURES


@dataclass
class GameView:
    title: str
    file: str
    size: str = ""
    rating: float | None = None
    marks: dict = field(default_factory=dict)  # column -> "✎" or "⇐"
    gaps: list = field(default_factory=list)  # the fields and media it lacks, as ScreenScraper would fill them
    tiles: list = field(default_factory=list)
    blocks: list = field(default_factory=list)  # ("heading" | "field" | "line" | "note" | "text", ...)

    def first_tile(self) -> int | None:
        """The medium shown first: the box art, else the screenshot, else the next picture there is."""
        there = [index for index, tile in enumerate(self.tiles) if tile.path is not None]
        return next((index for index in there if self.tiles[index].is_picture), there[0] if there else None)


def _medium_path(base: Path | None, path: str) -> Path:
    return Path(path) if base is None or Path(path).is_absolute() else Path(base) / path.removeprefix("./")


def tiles_of(media: dict, base: Path | None, gaps, boxes=None) -> list[Tile]:
    """The tiles: box art, screenshot, logo, video and manual always, every other medium if it is there. A file
    that serves two of them (the box art as the picture of the list) is shown once. boxes: the pictures named as
    <image> that are box art; None: their folders tell."""
    from workbench_gamelist import is_box_art
    from workbench_scrape_run import shown_name

    tiles, used = [], set()
    boxes = {path for path in media.get("image", ()) if (is_box_art(path) if boxes is None else path in boxes)}
    for name, categories in _TILES:
        found = next(((category, path) for category in categories for path in media.get(category, ())
                      if path not in used and (category != "image" or path not in boxes)), None)
        if found is None and name == "boxart":
            found = next((("image", path) for path in media.get("image", ()) if path in boxes), None)
        if found is not None:
            used.add(found[1])
        tiles.append(Tile(name, shown_name(name), _medium_path(base, found[1]) if found else None, name in gaps))
    for category in sorted(media):
        for path in media[category]:
            if path not in used:
                used.add(path)
                tiles.append(Tile(category, category, _medium_path(base, path)))
    return tiles


def _gaps(info: dict | None, wanted) -> list[str]:
    from workbench_scrape import missing

    return missing(info, wanted) if wanted else []


def _facts(info: dict, marks: dict, columns, created: bool = False) -> list:
    from workbench_genres import view_label
    from workbench_view import FIELD_LABELS, _value, genre_of

    labels, blocks = dict(FIELD_LABELS), []
    for column in columns:
        value = _value(column, info.get(column))
        if column == "genre":  # with the genre of Recalbox's list, above the description, which may be long
            value = view_label(value, genre_of(info))
            if column not in marks and "genreid" in marks:
                marks = dict(marks, genre=marks["genreid"])
        if value is not None and not (created and column == "name"):
            blocks.append(("field", tr(labels[column]), value + (f"  {marks[column]}" if column in marks else "")))
    return blocks


def _described(info: dict, marks: dict, gaps: list) -> list:
    """The description and what is missing."""
    from workbench_scrape_run import shown_name

    blocks = []
    if info.get("description"):
        mark = f"  {marks['description']}" if "description" in marks else ""
        blocks += [("heading", tr("game.field.description") + mark), ("text", str(info["description"]))]
    if gaps:
        blocks += [("heading", tr("game.section.missing")), ("text", ", ".join(map(shown_name, gaps)))]
    return blocks


def file_lines(result, entry, size_text, directory=None) -> list:
    """The files of a game, kept and discarded; ◀ marks the one shown."""
    from workbench_view import shown_name

    return [("line", f"{sign} {shown_name(item, directory)}   {size_text(item)}   {tr(key)}"
                     + ("  ◀" if item is entry else ""))
            for sign, key, entries in (("+", "game.keep", result.keep), ("-", "game.marked", result.marked))
            for item in entries]


def list_lines(result, entry, directory=None) -> list:
    """What the lists of known games say about each of the game's files (P1), a line for each, with what is compared
    before and what the results mean below; nothing where no list belongs to the platform."""
    from workbench_dat import BAD, KNOWN_NAME, UNKNOWN, is_verified, verdict_text
    from workbench_view import shown_name

    files = [item for item in (*result.keep, *result.marked) if item.checked is not None]
    if not files:
        return []
    blocks = [("heading", tr("dat.view_title")), ("note", tr("dat.view_intro"))]
    blocks += [("field", shown_name(item, directory), verdict_text(item.checked),
                *(("verified",) if is_verified(item) else ())) for item in files]
    found = {item.checked.result for item in files}
    return blocks + [("note", tr(f"dat.hint.{result}")) for result in (KNOWN_NAME, UNKNOWN, BAD) if result in found]


def _media_lines(media: dict, origin) -> list:
    """The paths of the media with where they come from; origin(path): the name of the collection, if known."""
    blocks = [("heading", tr("game.section.media"))]
    if not media:
        blocks.append(("note", tr("game.no_media")))
    return blocks + [("field", category, path + (f"  ({tr('game.media_from', name=name)})" if name else ""))
                     for category in sorted(media) for path in media[category] for name in [origin(path)]]


def scraped_from(extra, screenscraper: str | None = None) -> str:
    """What the scrapers noted in <scrap name="HfsDB" date="20250117T032837"/>: "HfsDB, 2025-01-17", the newest
    first. The element itself has no text (Merkliste 279). screenscraper: when this program fetched something
    there ("": not known), None if it did not."""
    notes = {(str(attributes.get("date") or ""), str(attributes.get("name") or "").strip())
             for tag, _text, attributes in extra or [] if tag == "scrap" and attributes}
    if screenscraper is not None:
        notes.add((screenscraper[:10].replace("-", ""), "ScreenScraper"))
    lines = []
    for date, name in sorted(notes, reverse=True):
        try:
            day = datetime.strptime(date[:8], "%Y%m%d").strftime(tr("game.scraped_day"))
        except ValueError:
            day = date
        lines.append(", ".join(part for part in (name, day) if part))
    return " · ".join(line for line in lines if line)


def game_view(result, entry, info_by_rom: dict, size_text, directory=None, wanted=()) -> GameView:
    """The view of a file of the list. result: the game; entry: the highlighted file; info_by_rom: what the
    database knows (workbench_db.game_info); size_text(entry): its size as shown; wanted: what counts as a gap."""
    from workbench_genres import genre_name
    from workbench_db import collection_of, media_origin
    from workbench_view import _origin, golden_twins, info_of, shown_name

    info = info_of(info_by_rom, entry.path)
    known = info or {}
    view = GameView(known.get("name") or result.title, entry.path.name, size_text(entry), known.get("rating"))
    edited, donor = known.get("edited") or set(), known.get("donor") or {}
    view.marks = {**dict.fromkeys(donor, "⇐"), **dict.fromkeys(edited, "✎")}
    once, twin = golden_twins(result, entry, info_by_rom)
    is_game = known.get("kind", "game") == "game"
    if is_game and entry in result.keep:
        view.gaps = _gaps(info if twin is None else info_of(info_by_rom, twin.path), wanted)
    media = known.get("media") or {}
    base = entry.path.parent
    if known.get("rom"):  # "F/Game.gbc": its media are told from the platform's folder
        for _part in PurePosixPath(known["rom"]).parts[1:]:
            base = base.parent
    view.tiles = tiles_of(media, base, view.gaps)

    blocks = view.blocks = [("heading", tr("game.section.info"))]
    if twin is not None:
        blocks.append(("note", tr("game.golden_info_from", origin=_origin(twin.path.parent))))
    if info is None:
        blocks.append(("note", tr("game.no_info")))
    elif not is_game:
        blocks.append(("note", tr("game.no_game")))
    else:
        created = bool(info.get("created"))
        if created:
            blocks.append(("note", tr("game.empty_entry")))
        blocks += [*_facts(info, view.marks, ("name", *_FIRST), created), ("note", tr("game.edit_hint"))]
    blocks += _described(known if is_game else {}, view.marks, view.gaps)
    blocks.append(("heading", tr("game.section.files")))
    blocks += file_lines(result, entry, size_text, directory)
    if once is not None:
        blocks.append(("note", tr("game.golden_once", name=shown_name(once, directory))))
    blocks += list_lines(result, entry, directory)
    further = _facts(known, view.marks, _LAST) if is_game else []
    scraped = scraped_from(known.get("extra"), known.get("scraped"))
    if scraped:
        further.append(("field", tr("game.scraped"), scraped))
    for tag, text, _attributes in known.get("extra") or []:
        value = " ".join(str(text).split())
        if tag == "scrap" and not value:
            continue
        if tag != "genreid" or genre_name(value) is None:  # a genre of the list stands at the top
            if tag.startswith("@"):  # an attribute of <game>
                tag = tr("game.field.source") if tag == "@source" else tag[1:]
            further.append(("field", tag, value))
    if further:
        blocks += [("heading", tr("game.section.extra")), *further]
    blocks += _media_lines(media, lambda path: media_origin(path) or collection_of(entry.path))
    if is_game and (edited or donor):
        blocks.append(("heading", tr("game.section.origin")))
        if edited:
            blocks.append(("note", tr("game.edited_note")))
        if donor:
            blocks.append(("note", tr("game.donor_note", sources=", ".join(sorted(set(donor.values()))))))
    return view


def golden_game_view(game, golden: Path | None = None, wanted=(), versions=None) -> GameView:
    """The view of a game of the golden copy: what its gamelist.xml says, its media, its file and where it came
    from. versions: its files in the collection (file_lines), once they are known."""
    from workbench_db import media_origin
    from workbench_state import format_kb

    view = GameView(game.name, game.file, format_kb(game.size), game.info.get("rating"))
    view.marks = dict.fromkeys(game.edited, "✎")
    view.gaps = [gap for gap in _gaps(dict(game.info, media=game.media, edited=game.edited), wanted)
                 if gap != "boxart" or not game.boxes]
    view.tiles = tiles_of(game.media, golden / game.folder if golden is not None else None, view.gaps, game.boxes)
    blocks = view.blocks = [("heading", tr("game.section.info"))]
    facts = _facts(game.info, view.marks, ("name", *_FIRST))
    blocks += facts or [("note", tr("golden.game.no_entry"))]
    blocks.append(("note", tr("game.edit_hint")))  # as in a platform's game view (Merkliste 145)
    blocks += _described(game.info, view.marks, view.gaps)
    where = golden / game.folder / game.file if golden is not None else PurePosixPath(game.folder) / game.file
    blocks += [("heading", tr("golden.game.section_file")), ("field", tr("golden.game.file"), str(where)),
               ("field", tr("golden.game.source"), game.source),
               ("field", tr("golden.view.size"), format_kb(game.size))]
    if game.reason:
        blocks.append(("note", tr(f"profile.reason.{game.reason}")))
    if game.locked and game.reason != "locked":
        blocks.append(("note", tr("golden.game.locked")))
    if game.choice is not None and game.choice.by_hand and not game.reason:
        blocks.append(("note", tr("profile.reason.hand_in")))
    if versions:
        blocks += [("heading", tr("game.section.versions")), *versions]
    further = _facts(game.info, view.marks, _LAST)
    scraped = scraped_from(game.info.get("extra"), game.scraped)
    if scraped:
        further.append(("field", tr("game.scraped"), scraped))
    if further:
        blocks += [("heading", tr("game.section.extra")), *further]
    blocks += _media_lines(game.media, lambda path: game.origins.get(path) or media_origin(path))
    if game.edited:
        blocks += [("heading", tr("game.section.origin")), ("note", tr("golden.game.edited_note"))]
    return view


# The versions of a golden copy's game in the collection ------------------------------------------------------

def versions_by_file(root: Path, platform: str, config) -> dict:
    """The platform's files in the collection -> (game, file), as the database decides them: what the golden
    copy's view shows besides the one file it holds. Reads only the database of a platform scanned before."""
    from workbench_db import Collection, folder_path, open_platform, with_own_settings

    with Collection(root) as collection:
        own = with_own_settings(config, collection.own_config(platform))
    results = open_platform(root, folder_path(root, platform), own)
    return {_key(entry.path): (result, entry) for result in results for entry in result.keep + result.marked}


def versions_of(root: Path, game, by_file: dict | None) -> list:
    """The lines of a game's files; none if it has only the one."""
    from workbench_db import folder_path
    from workbench_state import format_kb

    path = folder_path(root, game.source_folder) / game.source_rom
    result, entry = (by_file or {}).get(_key(path), (None, None))
    if result is None or len(result.keep) + len(result.marked) < 2:
        return []
    return file_lines(result, entry, lambda item: format_kb(item.size()), path.parent)


def _key(path) -> str:
    import os

    return os.path.normcase(os.path.abspath(path))


# Pictures and opening -----------------------------------------------------------------------------------------

_LARGEST = 64 * 1024 * 1024  # bytes of a picture's file


def load_picture(path: Path, width: int, height: int, dim: bool = False) -> bytes | None:
    """A picture as PNG that fits into width x height (small ones grow, up to three times); None if it cannot be
    shown: not there, broken, or a format that needs Pillow where there is none. dim: dark, for a game left out.
    Safe in a thread."""
    import io

    try:
        if Path(path).stat().st_size > _LARGEST:
            return None
        try:
            from PIL import Image
        except ImportError:
            data = Path(path).read_bytes()
            return data if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:4] == b"GIF8" else None
        with Image.open(path) as picture:
            picture.draft("RGB", (width, height))  # a large JPEG is read smaller at once
            picture.load()
            scale = min(width / picture.width, height / picture.height, 3)
            size = max(1, round(picture.width * scale)), max(1, round(picture.height * scale))
            mode = "RGBA" if picture.mode in ("RGBA", "LA", "PA") or "transparency" in picture.info else "RGB"
            small = picture.convert(mode).resize(size, Image.Resampling.LANCZOS)
        if dim:
            from PIL import ImageEnhance

            small = ImageEnhance.Brightness(small).enhance(0.35)
        out = io.BytesIO()
        small.save(out, "PNG", compress_level=1)
        return out.getvalue()
    except Exception:  # noqa: BLE001 - whatever a broken file makes Pillow raise: it is not shown
        return None


def open_medium(tile: Tile) -> str | None:
    """Opens a medium in the program the system has for it; returns what to say if that fails. Only pictures,
    videos and manuals: a gamelist.xml could name a program."""
    from workbench_golden import open_in_file_manager

    if tile.path is None:
        return tr("game.medium.none", medium=tile.label)
    if tile.path.suffix.casefold() not in _OPENS or not tile.path.is_file():
        return tr("game.medium.failed", name=tile.path.name)
    error = open_in_file_manager(tile.path)
    return tr("game.medium.failed", name=f"{tile.path.name}: {error}") if error else None
