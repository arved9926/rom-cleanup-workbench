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

"""The search over all platforms (P4 in docs/projekte.md): which games hold what someone typed, for the page of the
collection and for the page of the golden copy, in the window and in the terminal.

The games come from the database, from what the last scan and the rules made of them (Collection.found_games), or
from the gamelist.xml files of the golden copy, which its page has read anyway. Nothing here reads a folder.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from workbench_filter import Facts, Filters, facts_of, with_unknown

SHOWN = 500  # so many games stand in the list at once; more than that, and each platform shows its first EACH
EACH = 20
_ROW = "*game*"  # + platform, folder and file: a found game's row; * is not allowed in Windows names
PACKED = 2  # the form pack writes; the database reads no other (Collection.found_games)
_MORE = "*more*"  # + platform: the row that says how many more there are


def matcher(pattern: str):
    """texts -> bool as rom_cleanup_workbench.text_matches, made once for many games; None without a pattern."""
    pattern = pattern.strip()
    if len(pattern) >= 2 and pattern[0] == pattern[-1] == '"':
        pattern = pattern[1:-1]
    if not pattern:
        return None
    parts = (".*" if char == "*" else "." if char == "?" else re.escape(char) for char in pattern)
    search = re.compile("".join(parts), re.IGNORECASE | re.DOTALL).search
    return lambda texts: any(search(text) for text in texts)


@dataclass(frozen=True)
class FoundGame:
    """A game the search found, for one row."""

    platform: str  # the row of the page it stands below: a platform's key, or a folder of the golden copy
    folder: str  # the folder its file lies in (in a planned merge maybe another one)
    file: str  # the file that was found: the first one that matches, else the game's first
    title: str  # as the game's heading in the list
    files: int = 1
    marked: int = 0
    size: int = 0  # golden copy only

    @property
    def discarded(self) -> bool:
        """Nothing of the game remains (removes_whole_game)."""
        return self.marked >= self.files

    @property
    def row(self) -> str:
        return f"{_ROW}{self.platform}\n{self.folder}\n{self.file}"


def is_game_row(row: str) -> bool:
    return row.startswith(_ROW)


def is_more_row(row: str) -> bool:
    return row.startswith(_MORE)


def is_search_row(row: str) -> bool:
    return row.startswith((_ROW, _MORE))


def more_row(platform: str) -> str:
    return _MORE + platform


def more_platform(row: str) -> str:
    return row[len(_MORE):]


@dataclass
class Found:
    """What a search shows: platform -> its games, and how many more it holds."""

    games: dict = field(default_factory=dict)
    more: dict = field(default_factory=dict)
    total: int = 0
    unknown: int = 0  # games without what a filter asks for
    files: int = 0  # of all games found, as total: also of those not shown
    marked: int = 0
    size: int = 0

    def rows(self) -> dict[str, FoundGame]:
        return {game.row: game for games in self.games.values() for game in games}


def limited(hits: dict) -> Found:
    """All games found, or the first ones of each platform where there are too many for one list."""
    every = [game for games in hits.values() for game in games]
    found = Found(total=len(every), files=sum(game.files for game in every),
                  marked=sum(game.marked for game in every), size=sum(game.size for game in every))
    for platform, games in hits.items():
        shown = games if found.total <= SHOWN else games[:EACH]
        found.games[platform] = shown
        if len(games) > len(shown):
            found.more[platform] = len(games) - len(shown)
    return found


def pack(results, info, name_of) -> str:
    """The games of a platform as the database keeps them for the search: per game its heading, the files (kept
    ones first, each with its folder), how many of them are kept, the names the gamelist.xml gives them, and
    what the filters look at.
    name_of: path -> (folder's key, file name in it), None for a file of no folder known."""
    from workbench_db import info_of
    from workbench_view import game_heading

    folders: list[str] = []
    games = []
    for result in results:
        files, names, kept = [], set(), 0
        title = game_heading(result, info)
        for number, entry in enumerate((*result.keep, *result.marked)):
            place = name_of(entry.path)
            if place is None:
                continue
            if place[0] not in folders:
                folders.append(place[0])
            files.append([folders.index(place[0]), place[1]])
            kept += number < len(result.keep)
            known = info_of(info, entry.path) or {}
            name = known.get("name")
            if name and known.get("kind") == "game" and not known.get("created") and not name.startswith("ZZZ(notgame)"):
                names.add(name)
        if files:
            facts = facts_of(result, info)
            games.append([title, files, kept, sorted(name for name in names if name not in title),
                          facts.genre, facts.rating, facts.year, facts.states])
    games.sort(key=lambda game: game[0].casefold())
    return json.dumps([folders, games, PACKED], ensure_ascii=False, separators=(",", ":"))


class CollectionSearch:
    """The games of the collection, read once per page; the last search is kept, as a page asks several times."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self._games = None  # platform -> (its folders, its games) as pack made them
        self._last = (None, {}, 0)

    def forget(self) -> None:
        """A platform was scanned: the next search reads anew."""
        self._games, self._last = None, (None, {}, 0)

    def _read(self) -> dict:
        if self._games is None:
            from workbench_db import Collection

            with Collection(self.root) as collection:
                self._games = {platform: json.loads(text) for platform, text in collection.found_games().items()}
        return self._games

    def facts(self) -> list[Facts]:
        """Of every game, for the filters' menus."""
        return [Facts(*game[4:]) for _folders, games, _form in self._read().values() for game in games]

    def _all(self, pattern: str, filters: Filters, platforms: frozenset, named: frozenset) -> tuple[dict, int]:
        key = (pattern, filters.key(), platforms, named)
        if self._last[0] == key:
            return self._last[1:]
        fits = matcher(pattern)
        hits: dict[str, list] = {}
        unknown = 0
        asked = filters.of_games()
        for platform, (folders, games, _form) in self._read().items():
            if platform not in platforms:
                continue
            all_of_it = fits is None or (asked and platform in named)
            for title, files, kept, names, *facts in games:
                first = files[0]
                if not all_of_it:
                    first = next((item for item in files if fits((item[1],))), None)
                    if first is None:
                        if not fits((title, *names)):
                            continue
                        first = files[0]
                if asked:
                    facts = Facts(*facts)
                    if not filters.knows(facts):
                        unknown += 1
                        continue
                    if not filters.fits(facts):
                        continue
                hits.setdefault(platform, []).append(FoundGame(
                    platform, folders[first[0]], first[1], title, len(files), len(files) - kept))
        self._last = key, hits, unknown
        return hits, unknown

    def find(self, pattern: str, rows, filters: Filters | None = None, named=()) -> Found:
        """The games of these overview rows that match what is typed and the filters; nothing without either. A
        folder left out or without games has none, and one that goes into another shows its games there. named: the
        platforms whose own name was typed: with a filter for games all of theirs count ("nes" and Sports)."""
        filters = filters or Filters()
        if not pattern.strip() and not filters.of_games():
            return Found()
        names = frozenset(row.folder for row in rows if row.state not in ("no_games", "omitted")
                          and not row.merged_into and not row.parent)
        hits, unknown = self._all(pattern, filters, names, frozenset(named))
        found = limited(hits)
        found.unknown = unknown
        return found


def golden_facts(rows) -> list[Facts]:
    """Of every game of the golden copy's folders, for the filters' menus."""
    return [facts for row in rows for _title, _file, _size, *rest in row.found for facts in rest]


def find_golden(rows, pattern: str, filters: Filters | None = None, named=()) -> Found:
    """The same for the golden copy's page: its folders with the games their gamelist.xml names (GoldenRow.found)."""
    filters = filters or Filters()
    fits, asked = matcher(pattern), filters.of_games()
    hits: dict[str, list] = {}
    unknown = 0
    for row in rows if fits is not None or asked else ():
        games = []
        for title, file, size, *rest in row.found:
            if fits is not None and not (asked and row.name in named) and not fits((title, file)):
                continue
            if asked:
                facts = rest[0] if rest else Facts()
                if not filters.knows(facts):
                    unknown += 1
                    continue
                if not filters.fits(facts):
                    continue
            games.append(FoundGame(row.name, row.name, file, title, size=size))
        if games:
            hits[row.name] = sorted(games, key=lambda game: game.title.casefold())
    found = limited(hits)
    found.unknown = unknown
    return found


def shown_platforms(search: CollectionSearch, rows: dict, pattern: str, filters: Filters) -> tuple[Found, set, set]:
    """For the overview: the games found, the platforms to show, and those of them that are there only for their
    games (nobody typed their name, or a filter asks for games)."""
    from workbench_db import platform_matches

    typed = {folder for folder, row in rows.items() if platform_matches(row, rows, pattern)}
    found = search.find(pattern, rows.values(), filters, typed if pattern.strip() else ())
    named = set() if filters.of_games() else typed
    shown = {folder for folder in named | found.games.keys() if _platform_fits(rows[folder], filters)}
    return _only(found, shown), shown, shown - named


def shown_golden(rows: dict, pattern: str, filters: Filters) -> tuple[Found, set]:
    """The same for the golden copy's page: the games found and the folders to show."""
    from workbench_golden import folder_matches

    typed = {name for name, row in rows.items() if folder_matches(row, pattern)}
    found = find_golden(rows.values(), pattern, filters, typed if pattern.strip() else ())
    shown = {name for name in (set() if filters.of_games() else typed) | found.games.keys()
             if _platform_fits(rows[name], filters)}
    return _only(found, shown), shown


def _only(found: Found, shown: set) -> Found:
    """Without the games of platforms a filter leaves out."""
    if found.games.keys() <= shown:
        return found
    games = {platform: games for platform, games in found.games.items() if platform in shown}
    more = {platform: number for platform, number in found.more.items() if platform in shown}
    return Found(games, more, sum(map(len, games.values())) + sum(more.values()), found.unknown)


def _platform_fits(row, filters: Filters) -> bool:
    """The manufacturer and the states a platform or a folder of the golden copy has as a whole."""
    from workbench_filter import CHANGED, NOT_SCANNED, OUTDATED

    if filters.platform is not None and maker(row) != filters.platform:
        return False
    if filters.state in (NOT_SCANNED, CHANGED):
        return row.state == filters.state
    return filters.state != OUTDATED or row.state in ("outdated", "scraped", "missing")


def maker(row) -> str:
    """The heading a platform stands below (workbench_platforms.group_rows)."""
    from translations import tr
    from workbench_platforms import OTHER, manufacturer_label

    return manufacturer_label(getattr(row, "system", None) or row.folder) or tr(OTHER)


def makers(rows) -> list[str]:
    from workbench_platforms import group_rows

    return [label for label, _rows in group_rows(rows)]


def other_platforms(rows) -> list[tuple[str, list]]:
    """For the platform filter of a list: the platforms with games by manufacturer, oldest console first."""
    from workbench_platforms import group_rows

    return group_rows([row for row in rows if row.games and not row.merged_into and not row.parent], by_year=True)


def first_row(found: Found, platforms, fits_name) -> str | None:
    """Where the cursor goes after a search: the first platform whose own name or maker was typed, wherever it
    stands ("sega" is not the game Sega Ninja further up, Merkliste 250), else the first game.
    platforms: those shown, in their order; fits_name: platform -> whether its name holds what was typed."""
    platforms = list(platforms)
    named = next((platform for platform in platforms if fits_name(platform)), None)
    if named is not None:
        return named
    return next((found.games[platform][0].row for platform in platforms if found.games.get(platform)), None)


def place_of(root: Path, results, game: FoundGame) -> tuple:
    """(the game of the list, its file) the search found; (None, None) if it is gone since."""
    from workbench_db import file_key, folder_path

    wanted = file_key(folder_path(Path(root), game.folder) / game.file)
    return next(((result, entry) for result in results for entry in result.keep + result.marked
                 if entry.path.name == game.file.rsplit("/", 1)[-1] and file_key(entry.path) == wanted), (None, None))


def not_scanned(rows) -> int:
    """Platforms whose games nobody knows yet: the search says so."""
    return sum(row.state == "not_scanned" and row.has_games and not row.merged_into and not row.parent
               for row in rows)


def found_totals(found: Found, columns) -> list | None:
    """The numbers of the overview's last line while something is searched: of the games found (Merkliste 273),
    None for a column that says nothing about them. None as a whole: no game found, the platforms count."""
    if not found.total:
        return None
    numbers = {"files": found.files, "games": found.total, "marked": found.marked}
    return [numbers.get(column) for column in columns]


def status(found: Found, platforms: int, unknown: int = 0) -> str:
    """The line below the list while something is searched."""
    from translations import tr

    text = tr("search.status", games=found.total, platforms=platforms)
    text = with_unknown(text, found.unknown)
    return f"{text} · {tr('search.not_scanned', number=unknown)}" if unknown else text
