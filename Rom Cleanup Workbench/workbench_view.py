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

"""What the game view (i) and the gamelist report (g) show, the same in the window and the terminal.

Both are a list of blocks; each user interface draws them in its own way:
("heading", text), ("field", label, value), ("line", text), ("note", text).
"""
from __future__ import annotations

import re
from pathlib import Path

from translations import tr

# The fields of the game view in their order: column -> translation key of the label.
FIELD_LABELS = [
    ("name", "game.field.name"), ("sortname", "game.field.sortname"), ("description", "game.field.description"),
    ("rating", "game.field.rating"), ("release_date", "game.field.release_date"),
    ("developer", "game.field.developer"), ("publisher", "game.field.publisher"), ("genre", "game.field.genre"),
    ("players", "game.field.players"), ("region", "game.field.region"), ("lang", "game.field.lang"),
    ("favorite", "game.field.favorite"), ("hidden", "game.field.hidden"), ("kidgame", "game.field.kidgame"),
    ("playcount", "game.field.playcount"), ("playtime", "game.field.playtime"),
    ("last_played", "game.field.last_played"), ("xml_id", "game.field.xml_id"),
]
_FLAGS = {"favorite", "hidden", "kidgame"}


def shows_info(info: dict | None) -> bool:
    """A ROM whose information is worth a name in the list: from the gamelist, or an empty entry with media."""
    return bool(info) and info.get("kind") == "game" and (not info.get("created") or bool(info.get("media")))


def list_title(info: dict | None, ascii: bool = False) -> str:
    """The name column of the list: the name, with a star for a favorite; "no game" for a BIOS file."""
    if not info:
        return ""
    if info.get("kind") == "no_game":
        return tr("game.no_game_short")
    if not shows_info(info):
        return ""
    star = ("* " if ascii else "★ ") if info.get("favorite") else ""
    return star + (info.get("name") or "")


def _value(column: str, value) -> str | None:
    if value is None or value == "":
        return None
    if column in _FLAGS:
        return tr("game.yes") if value else None
    if column == "rating":
        return f"{value * 5:g} / 5  ({value:g})"
    if column == "playtime":
        hours, rest = divmod(int(value), 3600)
        return f"{hours}:{rest // 60:02d} h"
    if column == "last_played" and len(str(value)) >= 15 and str(value)[8] == "T":
        text = str(value)
        return f"{text[:4]}-{text[4:6]}-{text[6:8]} {text[9:11]}:{text[11:13]}"
    return str(value)


def shown_name(entry, directory=None) -> str:
    """A file's name in the list; a file of another folder of a planned merge with that folder after it."""
    import os

    from workbench_db import origin_label

    name = entry.path.name
    folder = entry.path.parent
    if directory is not None and os.path.normcase(os.path.abspath(folder)) != os.path.normcase(os.path.abspath(directory)):
        return f"{name}  [{origin_label(folder)}]"
    return name


def game_blocks(result, entry, info_by_rom: dict, size_text, directory=None) -> tuple[str, str, list]:
    """(title, file name, blocks) of the game view for a file of the list.

    result: the game (its files to keep and to delete); entry: the highlighted file;
    info_by_rom: what the database knows (workbench_db.game_info); size_text(entry): its size as shown.
    """
    name = entry.path.name
    info = info_of(info_by_rom, entry.path)
    title = (info or {}).get("name") or result.title
    blocks: list = [("heading", tr("game.section.files"))]
    for sign, key, entries in (("+", "game.keep", result.keep), ("-", "game.marked", result.marked)):
        for item in entries:
            mark = "  ◀" if item is entry else ""
            blocks.append(("line", f"{sign} {shown_name(item, directory)}   {size_text(item)}   {tr(key)}{mark}"))
    once, donor = golden_twins(result, entry, info_by_rom)
    if once is not None:
        blocks.append(("note", tr("game.golden_once", name=shown_name(once, directory))))
    blocks.append(("heading", tr("game.section.info")))
    if donor is not None:
        blocks.append(("note", tr("game.golden_info_from", origin=_origin(donor.path.parent))))
    if info is None:
        blocks.append(("note", tr("game.no_info")))
    elif info.get("kind") == "no_game":
        blocks.append(("note", tr("game.no_game")))
    else:
        if info.get("created"):
            blocks.append(("note", tr("game.empty_entry")))
        edited = info.get("edited") or set()
        donor = info.get("donor") or {}
        for column, label in FIELD_LABELS:
            value = _value(column, info.get(column))
            if value is not None and not (info.get("created") and column == "name"):
                mark = "  ✎" if column in edited else "  ⇐" if column in donor else ""
                blocks.append(("field", tr(label), value + mark))
        if edited:
            blocks.append(("note", tr("game.edited_note")))
        if donor:
            blocks.append(("note", tr("game.donor_note", sources=", ".join(sorted(set(donor.values()))))))
        blocks.append(("note", tr("game.edit_hint")))
    extra = (info or {}).get("extra") or []
    if extra:
        blocks.append(("heading", tr("game.section.extra")))
        from workbench_genres import describe

        for tag, text, _attributes in extra:
            value = " ".join(str(text).split())
            blocks.append(("field", tag, describe(value) if tag == "genreid" else value))
    blocks.append(("heading", tr("game.section.media")))
    media = (info or {}).get("media") or {}
    if not media:
        blocks.append(("note", tr("game.no_media")))
    for category in sorted(media):
        for path in media[category]:
            blocks.append(("field", category, path))
    return title, name, blocks


# Merkliste 113: what the golden copy makes of a game's files ---------------------------------------------

_COMPARE_LIMIT = 64 * 1024 * 1024  # larger files only when their checksums are known already (no waiting)


def _origin(folder) -> str:
    from workbench_db import origin_label

    return origin_label(folder)


def _same_file(first, second) -> bool:
    """The same content, as F12 compares it; a large file only if both checksums are known already."""
    size = first.size()
    if size is None or size != second.size():
        return False
    if first._sha256 is None or second._sha256 is None:
        if size > _COMPARE_LIMIT:
            return False
    digest = first.sha256()
    return digest is not None and digest == second.sha256()


def _real(info) -> bool:
    return bool(info) and info.get("kind", "game") == "game" and not info.get("created")


def golden_twins(result, entry, info_by_rom: dict):
    """(once, donor) for a kept file in the golden copy.

    once: another kept file of the same name and content in another folder: F12 copies the two only once.
    donor: the file whose information the golden copy takes where this one has none of its own: such a twin
    with an entry of its own (F12 puts a real entry before an empty one), else a marked copy that hands over
    its entry to the first kept file (the same name in another folder, or any copy in another collection)."""
    import os

    from workbench_db import collection_of

    if entry not in result.keep:
        return None, None
    name = entry.path.name.casefold()
    folder = os.path.normcase(os.path.abspath(entry.path.parent))

    def elsewhere(item) -> bool:
        return os.path.normcase(os.path.abspath(item.path.parent)) != folder

    twins = [item for item in result.keep if item is not entry and elsewhere(item)
             and item.path.name.casefold() == name and _same_file(entry, item)]
    once = twins[0] if twins else None
    if _real(info_of(info_by_rom, entry.path)):
        return once, None
    donor = next((item for item in twins if _real(info_of(info_by_rom, item.path))), None)
    if donor is None and entry is result.keep[0]:
        own = collection_of(entry.path.parent)
        donor = next((item for item in result.marked if elsewhere(item)
                      and (item.path.name.casefold() == name or collection_of(item.path.parent) != own)
                      and _real(info_of(info_by_rom, item.path))), None)
    return once, donor


def report_blocks(report: dict) -> list:
    """The blocks of the gamelist report (workbench_db.gamelist_report)."""
    blocks: list = []
    sections = [
        ("report.problems", [f"{tr('problem.' + item['kind'])}: {item.get('path', '')}"
                             + (f" ({tr('report.line', line=item['line'])})" if item.get("line") else "")
                             for item in report["problems"]]),
        ("report.notes", [f"{tr('problem.' + item['kind'])}: {item.get('path', '')}" for item in report["notes"]]),
        ("report.without_info", report["without_info"]),
        ("report.unassigned", [f"{category}: {path}" for category, path in report["unassigned"]]),
        ("report.equivalent", [f"{rom} \u2190 {path}" for rom, path in report.get("equivalent", [])]),
        ("report.no_games", report["no_games"]),
    ]
    if not report["has_gamelist"]:
        blocks.append(("note", tr("report.no_gamelist")))
    elif report.get("source"):
        blocks.append(("note", tr("gamelist.from", path=report["source"])))
    for key, lines in sections:
        blocks.append(("heading", f"{tr(key)} ({len(lines)})"))
        if not lines:
            blocks.append(("note", tr("report.none")))
        blocks.extend(("line", line) for line in lines)
    return blocks


# Stage 6: editing the game information ------------------------------------------------------------


def genre_of(info: dict | None):
    """The <genreid> of a ROM's information (a further field), or None."""
    for tag, text, _attributes in (info or {}).get("extra") or []:
        if tag == "genreid":
            return str(text).strip()
    return None


def info_of(info_by_rom: dict, path):
    """The information of the file at path, its own also where several folders hold its name (Merkliste 109)."""
    from workbench_db import info_of as lookup

    return lookup(info_by_rom, path)


def game_genre(result, info_by_rom: dict):
    """A game's genre number: that of its first kept file with one, else of any of its files."""
    for entry in result.keep + result.marked:
        value = genre_of(info_of(info_by_rom, entry.path))
        if value:
            return value
    return None

# The fields the form edits, in its order: (column, kind). The statistics (play count, play time,
# last played) and the id stay as the frontend and the scraper keep them.
EDIT_FIELDS = [
    ("name", "text"), ("sortname", "text"), ("description", "multiline"), ("rating", "stars"),
    ("release_date", "date"), ("developer", "text"), ("publisher", "text"), ("genre", "text"),
    ("genreid", "genre"), ("players", "text"), ("region", "text"), ("lang", "text"), ("favorite", "flag"),
    ("hidden", "flag"), ("kidgame", "flag"),
]
_DATE_FORMS = (r"^(\d{4})$", r"^(\d{4})-(\d{1,2})$", r"^(\d{4})-(\d{1,2})-(\d{1,2})$")


def edit_label(column: str) -> str:
    """The label of a field in the form."""
    if column == "rating":
        return tr("game.edit.rating")
    if column == "release_date":
        return tr("game.edit.release_date")
    if column == "genreid":
        return tr("game.edit.genreid")
    return tr(dict(FIELD_LABELS)[column])


def form_values(info: dict | None) -> dict:
    """What the form shows at first: text for the text fields, True/False for the switches."""
    info = info or {}
    values = {}
    for column, kind in EDIT_FIELDS:
        value = info.get(column)
        if kind == "genre":
            number = genre_of(info)
            values[column] = int(number) if number and number.isdigit() else None
        elif kind == "flag":
            values[column] = bool(value)
        elif kind == "stars":
            values[column] = "" if value is None else f"{value * 5:g}"
        elif column == "name" and info.get("created") and not info.get("edited"):
            values[column] = value or ""  # the name of an empty entry, to be confirmed or changed
        else:
            values[column] = "" if value is None else str(value)
    return values


def parse_form(values: dict) -> dict:
    """The column values of a filled-in form; ValueError with a message for the user if one is wrong.

    Rating: 0 to 5 stars, halves and other fractions allowed (stored as 0 to 1, as the gamelist has it).
    Date: year, year-month or year-month-day; missing parts become 01.
    """
    import re

    result = {}
    for column, kind in EDIT_FIELDS:
        value = values.get(column)
        if kind == "flag":
            result[column] = 1 if value else 0
            continue
        if kind == "genre":  # a number of Recalbox's list, or none
            result[column] = int(value) if value not in (None, "") else None
            continue
        text = " ".join(str(value or "").split()) if kind != "multiline" else str(value or "").strip()
        if not text:
            result[column] = None
        elif kind == "stars":
            try:
                stars = float(text.replace(",", "."))
            except ValueError:
                raise ValueError(tr("game.edit.bad_rating", value=text)) from None
            if not 0 <= stars <= 5:
                raise ValueError(tr("game.edit.bad_rating", value=text))
            result[column] = round(stars / 5, 4)
        elif kind == "date":
            for form in _DATE_FORMS:
                match = re.match(form, text)
                if match:
                    parts = [int(part) for part in match.groups()] + [1, 1]
                    year, month, day = parts[0], parts[1], parts[2]
                    try:
                        import datetime

                        datetime.date(year, month, day)
                    except ValueError:
                        raise ValueError(tr("game.edit.bad_date", value=text)) from None
                    result[column] = f"{year:04d}-{month:02d}-{day:02d}"
                    break
            else:
                raise ValueError(tr("game.edit.bad_date", value=text))
        else:
            result[column] = text
    return result


def game_heading(result, info_by_rom: dict) -> str:
    """The heading of a game in the list: the name the scraper gave the kept file, our title in
    brackets ("10-Yard Fight (10yard)"); our title alone if there is no such name or it is the same."""
    for entry in result.keep:
        info = info_of(info_by_rom, entry.path)
        name = (info or {}).get("name")
        if info and info.get("kind") == "game" and name and not info.get("created"):
            return name if name.casefold() == result.title.casefold() else f"{name} ({result.title})"
    return result.title


def name_sort_key(result, info_by_rom: dict) -> str:
    """The list's order by name: the name it shows, not the file name (Merkliste 59). 000501.chd that the
    gamelist.xml calls "Speed Racer" stands under S, not before "007 - ..."."""
    return game_heading(result, info_by_rom or {}).casefold()


FACT_COLUMNS = ("rating", "players", "year")  # columns of their own in the list, where a platform has them


def stars(rating, ascii: bool = False) -> str:
    """The rating (0 to 1) as stars side by side, in half steps: 0.9 is "★★★★½"; "" without one."""
    if not isinstance(rating, (int, float)) or rating <= 0:
        return ""
    halves = max(1, min(10, int(rating * 10 + 0.5)))  # any rating is at least half a star
    full, half = divmod(halves, 2)
    return ("*" if ascii else "★") * full + (("+" if ascii else "½") if half else "")


def game_facts(result, info_by_rom: dict, ascii: bool = False) -> dict[str, str]:
    """Rating (as stars), players and release year of a game, for its heading row: from the first of
    its files (kept ones first) that has any; empty texts where nothing is known."""
    for entry in result.keep + result.marked:
        info = info_of(info_by_rom, entry.path)
        if not info or info.get("kind") != "game":
            continue
        year = str(info.get("release_date") or "")[:4]
        facts = {"rating": stars(info.get("rating"), ascii),
                 "players": " ".join(str(info.get("players") or "").split()),
                 "year": year if len(year) == 4 and year.isdigit() else ""}
        if any(facts.values()):
            return facts
    return dict.fromkeys(FACT_COLUMNS, "")


LIST_ORDERS = ("name", "genre", *FACT_COLUMNS)  # how the list may be sorted: a click on a heading


def _fact_values(result, info_by_rom: dict) -> dict:
    """Rating (0 to 1), most players and year as numbers, from the same file as game_facts; None if unknown."""
    for entry in result.keep + result.marked:
        info = info_of(info_by_rom, entry.path)
        if not info or info.get("kind") != "game":
            continue
        rating = info.get("rating")
        numbers = [int(number) for number in re.findall(r"\d+", str(info.get("players") or ""))]
        year = str(info.get("release_date") or "")[:4]
        values = {"rating": rating if isinstance(rating, (int, float)) and rating > 0 else None,
                  "players": max(numbers) if numbers else None,
                  "year": int(year) if len(year) == 4 and year.isdigit() else None}
        if any(value is not None for value in values.values()):
            return values
    return dict.fromkeys(FACT_COLUMNS)


def fact_sort_key(column: str, result, info_by_rom: dict) -> tuple:
    """The sort key for a click on Rating (best first), Players (most first) or Year (oldest first);
    games without a value come last. Sorting is stable, so equal games stay in the order of names."""
    value = _fact_values(result, info_by_rom)[column]
    if value is None:
        return (1, 0)
    return (0, value if column == "year" else -value)


def fact_columns(info_by_rom: dict) -> list[str]:
    """The fact columns the list shows: those for which at least one game of the platform has a value."""
    shown = []
    for column in FACT_COLUMNS:
        for info in info_by_rom.values():
            if info.get("kind") != "game":
                continue
            if column == "rating" and stars(info.get("rating")):
                break
            if column == "players" and str(info.get("players") or "").strip():
                break
            if column == "year" and str(info.get("release_date") or "")[:4].isdigit():
                break
        else:
            continue
        shown.append(column)
    return shown


def heading_note(result, info_by_rom: dict | None = None, ascii: bool = False) -> str:
    """The note of a game's heading row: its problems (rating, players and year have columns of their own)."""
    return "; ".join(result.problems)


def file_notes(entry, info_by_rom: dict) -> list:
    """Notes of a file in the list from the database: "no game" for a BIOS file or one marked with n."""
    info = info_of(info_by_rom, entry.path)
    return [tr("game.no_game_short")] if info and info.get("kind") == "no_game" else []

