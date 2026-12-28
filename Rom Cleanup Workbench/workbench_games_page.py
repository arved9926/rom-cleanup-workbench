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

"""The games of a folder of the golden copy (P6, step 4, in docs/projekte.md), for the window and for the terminal:
search and filters, locking several games at once, another version of a game, and where the cards of the picture view
stand. Nothing here draws.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from pathlib import Path

from translations import tr
from workbench_filter import BY_HAND, GOING, LEFT_OUT, LOCKED, NEW, Facts, Filters

PICTURES, LIST = "pictures", "list"  # the two views; the program remembers the last one (workbench_state)


# Search and filters ------------------------------------------------------------------------------------

def facts_of(game) -> Facts:
    """What the filters look at in one game."""
    from workbench_golden import _filter_facts

    facts = _filter_facts(game.info, game.media)
    states = [LOCKED] if game.locked else []
    if game.choice is not None:
        going = game.choice.reason is None and not game.locked
        states += [GOING if going else LEFT_OUT, *([NEW] if going and game.on_device == "new" else []),
                   *([BY_HAND] if game.choice.by_hand is not None else [])]
    return replace(facts, states=(*facts.states, *states)) if states else facts


def visible_games(games, pattern: str, filters: Filters, device: bool = False) -> tuple[list, int]:
    """(the games shown, how many no filter could judge). device: the page of a device; the games of platforms it
    does not take are only there if one asks for the platform or for what is left out."""
    from workbench_search import matcher

    fits, shown, unknown = matcher(pattern), [], 0
    for game in games:
        if fits is not None and not fits((game.name, game.file)):
            continue
        if device:
            if filters.platform is not None:
                if game.folder != filters.platform:
                    continue
            elif filters.state != LEFT_OUT and game.reason == "platform":
                continue
        if filters:
            facts = facts_of(game)
            if not filters.knows(facts):
                unknown += 1
                continue
            if not filters.fits(facts):
                continue
        shown.append(game)
    return shown, unknown


def neighbour(order: list, before: list, chosen) -> str | None:
    """Where the cursor goes when the chosen rows are no longer shown: the next one that is, else the one before.
    order: the rows shown now; before: those shown until now."""
    if chosen not in before:
        return order[0] if order else None
    at, there = before.index(chosen), set(order)
    return next((row for row in (*before[at:], *reversed(before[:at])) if row in there), order[0] if order else None)


# Several games at once ---------------------------------------------------------------------------------

def take_games(root: Path, page, games: list, take: bool) -> tuple[bool, str]:
    """x (take False) and k (True) on the chosen games: without a profile the lock for every export, with one they
    are left out of it or brought into it. Returns whether anything changed, and the line for the status."""
    from workbench_db import Collection
    from workbench_golden import take_game
    from workbench_profiles import choose_by_hand
    from workbench_way import counted

    if len(games) == 1:
        return take_game(root, page, games[0], take)
    if page.selection is None:
        changed = [game for game in games if game.locked == take]
        with Collection(root) as collection:
            collection.set_locked_games([game.path for game in changed], not take)
        for game in changed:
            game.locked = not take
        key, words = "golden.unlocked_games" if take else "golden.locked_games", {}
    else:
        changed = [game for game in games
                   if not game.locked and game.choice is not None and take != (game.choice.reason is None)]
        choices = list({id(game.choice): game.choice for game in changed}.values())
        if choices:
            choose_by_hand(root, page.selection, choices, take)
            for game in page.games:
                if any(game.choice is choice for choice in choices):
                    game.reason = game.choice.reason
        key = "profile.hand_in_games" if take else "profile.hand_out_games"
        words = {"profile": page.selection.profile.name}
    if not changed:
        return False, tr("golden.games.nothing")
    return True, tr(key, games=counted("way.games", len(changed)), **words)


# Another version ---------------------------------------------------------------------------------------

@dataclass
class Version:
    """A file of a game in the collection that the golden copy can hold."""

    entry: object  # rom_cleanup_workbench.Entry
    name: str
    size: str
    kept: bool  # what the next F12 puts into the golden copy


def game_versions(root: Path, game, by_file: dict | None) -> tuple[list[Version], str | None]:
    """The versions of a game of the golden copy, the kept one first, or why there is nothing to choose: "none" (the
    game has only this file, or its file is gone from the collection), "several" (several of its files are kept:
    which of them would go is chosen in the platform's list). by_file: workbench_gameview.versions_by_file."""
    from workbench_db import folder_path
    from workbench_gameview import _key
    from workbench_state import format_kb
    from workbench_view import shown_name

    path = folder_path(root, game.source_folder) / game.source_rom
    result, _entry = (by_file or {}).get(_key(path), (None, None))
    if result is None or len(result.keep) + len(result.marked) < 2:
        return [], "none"
    if len(result.keep) > 1:
        return [], "several"
    return [Version(entry, shown_name(entry, path.parent), format_kb(entry.size()), entry in result.keep)
            for entry in (*result.keep, *result.marked)], None


def choose_version(root: Path, game, by_file: dict, version: Version, config) -> bool:
    """The collection keeps this file of the game instead of the one so far, as t does in a platform's list; the
    golden copy gets it at the next F12. False if it is the kept one already."""
    from rom_cleanup_workbench import Review
    from workbench_db import folder_path
    from workbench_gameview import _key

    path = folder_path(root, game.source_folder) / game.source_rom
    result, shown = by_file[_key(path)]
    if version.entry in result.keep:
        return False
    review = Review([result], config)
    review.collection_root, review.directory = Path(root), folder_path(root, game.source_folder)
    swapped = review.swap(result, version.entry)
    if isinstance(swapped, str):
        return False
    game.leaving = shown not in result.keep
    return True


# The picture view --------------------------------------------------------------------------------------

def card_picture(game, golden: Path | None) -> Path | None:
    """The picture on a game's card, the one its view opens with: the box art, else the screenshot, else the next
    picture there is."""
    from workbench_gameview import tiles_of

    tiles = tiles_of(game.media, golden / game.folder if golden is not None else None, (), game.boxes)
    return next((tile.path for tile in tiles if tile.is_picture), None)


def card_facts(game) -> tuple[str, str]:
    """The line below the name: year and rating, and at its right end the number of players. What sets the game
    apart from the others stands there instead: locked, left out by the profile, changed at the next F12."""
    if game.locked:
        return tr("filter.state.locked"), ""
    if game.reason:
        return tr(f"profile.reason.{game.reason}"), ""
    if game.leaving:
        return tr("golden.card.leaving"), ""
    facts = game.facts()
    return "  ".join(text for text in (facts["year"], facts["rating"]) if text), facts["players"]


@dataclass
class Cards:
    """Where the cards stand: as many side by side as fit, their width stretched so that a row fills the page.
    groups: [(heading or None, [items])]."""

    width: int
    card: int  # the wanted width of a card
    height: int  # of a card
    heading: int  # height of a heading
    gap: int

    def __post_init__(self) -> None:
        self.columns = max(1, (self.width - self.gap) // (self.card + self.gap))
        self.wide = max(1, (self.width - self.gap) // self.columns - self.gap)
        self.rows: list = []  # (top, heading or None, [items])
        self.total = self.gap
        self.places: dict = {}  # item -> (row, column)

    def fill(self, groups) -> "Cards":
        for heading, items in groups:
            if heading is not None:
                self.rows.append((self.total, heading, []))
                self.total += self.heading
            for start in range(0, len(items), self.columns):
                line = items[start:start + self.columns]
                for column, item in enumerate(line):
                    self.places[item] = len(self.rows), column
                self.rows.append((self.total, None, line))
                self.total += self.height + self.gap
        self._tops = [row[0] for row in self.rows]
        return self

    def left(self, column: int) -> int:
        return self.gap + column * (self.wide + self.gap)

    def between(self, top: float, bottom: float) -> list:
        """The rows of which something is seen between these heights."""
        first = max(bisect_right(self._tops, top) - 1, 0)
        return self.rows[first:bisect_left(self._tops, bottom)]

    def at(self, x: float, y: float):
        """The card at this place, or None."""
        row = bisect_right(self._tops, y) - 1
        if row < 0 or y > self.rows[row][0] + self.height:
            return None
        column = int((x - self.gap) // (self.wide + self.gap))
        line = self.rows[row][2]
        inside = 0 <= column < len(line) and x <= self.left(column) + self.wide
        return line[column] if inside else None

    def step(self, item, columns: int = 0, rows: int = 0):
        """The card so many columns or rows away; at the edges the first or the last one, in a shorter row its last."""
        if item not in self.places:
            return next(iter(self.places), None)
        if columns:
            order = list(self.places)
            return order[max(0, min(len(order) - 1, order.index(item) + columns))]
        row, column = self.places[item]
        lines = [number for number, line in enumerate(self.rows) if line[2]]
        at = lines.index(row) + rows
        if not 0 <= at < len(lines) and abs(rows) == 1:
            return item
        line = self.rows[lines[max(0, min(len(lines) - 1, at))]][2]
        return line[min(column, len(line) - 1)]
