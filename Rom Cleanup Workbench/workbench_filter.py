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

"""The filters above every list (P6, step 3, in docs/projekte.md): platform, genre, rating, year and state, for the
window and for the terminal. They only change what is shown, never what is kept or discarded, and nothing of them is
remembered: every page opens with all it has.

A game without a genre, a rating or a year falls out of that filter; the status line says how many did.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace

from translations import tr

PLATFORM, GENRE, RATING, YEAR, STATE = KINDS = ("platform", "genre", "rating", "year", "state")
GAME_KINDS = (GENRE, RATING, YEAR)

# States of the games of a platform's list; the first two are what the views on 1 and 2 were.
MARKED, REMOVED = "marked", "removed"
PROBLEM, DIFFERS, MOVED = "problem", "differs", "moved"
# What the lists of known games say (P1); offered only where there is a list.
CHECKED, KNOWN_NAME, UNLISTED, KNOWN_BAD = CHECK_STATES = ("checked", "known_name", "unlisted", "known_bad")
_RESULTS = {CHECKED: ("good", "renamed"), KNOWN_NAME: ("known_name",), UNLISTED: ("unknown",), KNOWN_BAD: ("bad",)}
LIST_STATES = (MARKED, REMOVED, PROBLEM, DIFFERS, MOVED, *CHECK_STATES)
# The overview: two of its platforms, two of the games in them.
NOT_SCANNED, CHANGED = "not_scanned", "changed"
OVERVIEW_STATES = (NOT_SCANNED, CHANGED, PROBLEM, MOVED)
# The golden copy: one of its folders, three of the games in them.
OUTDATED, NO_PICTURE, NO_DESCRIPTION, LOCKED = "outdated", "no_picture", "no_description", "locked"
GOLDEN_STATES = (OUTDATED, NO_PICTURE, NO_DESCRIPTION, LOCKED)
GAMES_STATES = (NO_PICTURE, NO_DESCRIPTION, LOCKED)  # the games of one folder of the golden copy
# The games of a device: what its profile does with them.
GOING, NEW, LEFT_OUT, BY_HAND = "going", "new", "left_out", "by_hand"
DEVICE_STATES = (GOING, NEW, LEFT_OUT, BY_HAND, NO_PICTURE, NO_DESCRIPTION, LOCKED)
GAME_STATES = (PROBLEM, MOVED, NO_PICTURE, NO_DESCRIPTION, LOCKED, GOING, NEW, LEFT_OUT, BY_HAND)
STATES = {"list": LIST_STATES, "overview": OVERVIEW_STATES, "golden": GOLDEN_STATES, "games": GAMES_STATES,
          "device": DEVICE_STATES}

STARS = (5, 4, 3, 2, 1)  # at least so many


@dataclass(frozen=True)
class Facts:
    """What the filters look at in one game; None where nobody knows it."""

    genre: int | None = None  # Recalbox's number (workbench_genres)
    rating: float | None = None  # 0 to 1
    year: int | None = None
    states: tuple = ()  # those of GAME_STATES that hold
    listed: bool = False  # a list of known games belongs to it


@dataclass
class Filters:
    """What is chosen on a page; None: everything."""

    platform: str | None = None  # a manufacturer, as the pages with platforms group them
    genre: int | None = None  # a main genre: all of its sub genres
    rating: int | None = None  # at least so many stars
    year: int | None = None  # the first year of a decade
    state: str | None = None

    def __bool__(self) -> bool:
        return any(getattr(self, item.name) is not None for item in fields(self))

    def of_games(self) -> bool:
        """Whether something is chosen that single games have, not platforms."""
        return any(getattr(self, kind) is not None for kind in GAME_KINDS) or self.state in GAME_STATES

    def set(self, kind: str, value) -> None:
        setattr(self, kind, value)

    def clear(self) -> None:
        for item in fields(self):
            setattr(self, item.name, None)

    def copy(self) -> "Filters":
        return replace(self)

    def key(self) -> tuple:
        return tuple(getattr(self, item.name) for item in fields(self))

    def knows(self, facts: Facts) -> bool:
        """False for a game that lacks what a filter asks for."""
        return not ((self.genre is not None and facts.genre is None)
                    or (self.rating is not None and facts.rating is None)
                    or (self.year is not None and facts.year is None))

    def fits(self, facts: Facts) -> bool:
        """Genre, rating and year; and a state single games have on the pages with platforms."""
        if not self.knows(facts):
            return False
        return ((self.genre is None or main(facts.genre) == self.genre)
                and (self.rating is None or facts.rating * 5 >= self.rating)
                and (self.year is None or self.year <= facts.year < self.year + 10)
                and (self.state not in GAME_STATES or self.state in facts.states))


def main(genre: int) -> int:
    return genre & 0xFF00


def decade(year: int) -> int:
    return year - year % 10


# The games of a platform's list ----------------------------------------------------------------------

def facts_of(result, info) -> Facts:
    """Of one game of a platform: its genre from the first file that has one, rating and year as its row shows them."""
    from workbench_profiles import genre_number
    from workbench_view import fact_values, info_of

    values = fact_values(result, info)
    genre = next((number for entry in (*result.keep, *result.marked)
                  if (number := genre_number(info_of(info, entry.path) or {}))), None)
    states = [state for state in (PROBLEM, MOVED) if holds_state(result, state)]
    return Facts(genre, values["rating"], values["year"], tuple(states),
                 any(entry.checked is not None for entry in (*result.keep, *result.marked)))


def holds_state(result, state: str) -> bool:
    """Problematic, other content than the kept file, or changed by hand; the views on 1 and 2 are the Review's.
    What the lists say counts for the files that stay, for a game of which nothing stays for those that go."""
    if state in CHECK_STATES:
        return any(entry.checked is not None and entry.checked.result in _RESULTS[state]
                   for entry in result.keep or result.marked)
    if state == PROBLEM:
        return bool(result.problems)
    if state == DIFFERS:
        from rom_cleanup_workbench import content_differs

        return content_differs(result)
    return any(entry.moved for entry in (*result.keep, *result.marked))


class ListFilter:
    """The filters of a platform's list, with the facts of its games read once per analysis."""

    def __init__(self, filters: Filters):
        self.filters = filters
        self._facts = {}
        self.unknown = 0  # so many games lacked what the filters ask for

    def read(self, results, info) -> None:
        """After an analysis; what k, x and t change is looked at anew each time (holds_state)."""
        self._facts = {id(result): facts_of(result, info) for result in results}

    def facts(self) -> list[Facts]:
        return list(self._facts.values())

    def visible(self, review, pattern: str) -> list:
        """The games shown: what the text finds, the state and the other filters leave."""
        filters, self.unknown = self.filters, 0
        state = filters.state
        shown = []
        for result in review.results:
            if not review.is_visible(result, state not in (MARKED,), pattern, state == REMOVED):
                continue
            if state in (PROBLEM, DIFFERS, MOVED, *CHECK_STATES) and not holds_state(result, state):
                continue
            facts = self._facts.get(id(result), Facts())
            if not filters.knows(facts):
                self.unknown += 1
            elif replace(filters, state=None).fits(facts):
                shown.append(result)
        return shown


def list_status(review, list_filter: ListFilter, pattern: str, shown: int) -> str:
    """The line below a platform's list; with filters it says how many games lack what they ask for."""
    filters = list_filter.filters
    if filters and not shown and not pattern.strip():
        text = tr("filter.nothing")
    else:
        text = review.status(filters.state not in (MARKED, REMOVED), visible=shown)
    return with_unknown(text, list_filter.unknown)


def shown_count(shown: int, total: int) -> str:
    """Beside the platform: "1,706 games", or "312 of 1,706 games"."""
    from workbench_way import count, counted

    return counted("way.games", total) if shown == total else tr("filter.count", shown=count(shown), total=count(total))


# What the menus offer ----------------------------------------------------------------------------------

def choices(kind: str, place: str, facts=(), platforms=()) -> list[tuple]:
    """(value, text) of a filter's menu: only genres and decades there are games of. facts: of the page's games;
    platforms: the manufacturers shown."""
    if kind == PLATFORM:
        # not "for label in": Python 3.12 then no longer finds the function label below (Merkliste 258)
        return [(maker, maker) for maker in platforms]
    if kind == GENRE:
        found = {main(item.genre) for item in facts if item.genre}
        return sorted(((number, label(GENRE, number)) for number in found), key=lambda item: item[1].casefold())
    if kind == RATING:
        return [(stars, label(RATING, stars)) for stars in STARS]
    if kind == YEAR:
        found = {decade(item.year) for item in facts if item.year}
        return [(first, label(YEAR, first)) for first in sorted(found)]
    listed = any(item.listed for item in facts)
    return [(state, label(STATE, state)) for state in STATES[place] if listed or state not in CHECK_STATES]


VIEW_KEYS = {MARKED: "1", REMOVED: "2", None: "3"}  # the views of a platform's list


def menu_groups(kind: str, place: str, offered: list[tuple]) -> list[tuple]:
    """(heading, [(value, text, key)]) for a filter's menu, "All" among them. The states of a platform's list stand
    in groups: what the priorities made of the games, what No-Intro's lists say, the rest. The others: one group
    without a heading."""
    everything = (None, tr("filter.all"))
    if kind != STATE or place != "list":
        return [("", [(value, text, "") for value, text in (everything, *offered)])]
    views = [item for item in offered if item[0] in VIEW_KEYS]
    listed = [item for item in offered if item[0] in CHECK_STATES]
    rest = [item for item in offered if item not in views and item not in listed]
    groups = (("filter.group.priorities", [*views, everything]), ("dat.title", listed), ("filter.group.more", rest))
    return [(tr(heading), [(value, text, VIEW_KEYS.get(value, "")) for value, text in items])
            for heading, items in groups if items]


def label(kind: str, value) -> str:
    if kind == GENRE:
        from workbench_genres import short_name

        return short_name(value)
    if kind == RATING:
        return tr("filter.stars_one" if value == 1 else "filter.stars", number=value)
    if kind == YEAR:
        return f"{value}–{value + 9}"
    if kind == STATE:
        return tr({MARKED: "window.scope.marked", REMOVED: "window.scope.removed", NOT_SCANNED: "overview.state.not_scanned",
                   CHANGED: "overview.state.changed", OUTDATED: "overview.golden.outdated"}.get(value, f"filter.state.{value}"))
    return str(value)


def button_text(kind: str, value) -> str:
    """"Genre", or what is chosen: "Genre: Action"."""
    name = tr(f"filter.{kind}")
    return name if value is None else f"{name}: {label(kind, value)}"


def chosen_text(filters: Filters) -> str:
    """All that is chosen, in one line."""
    return " · ".join(button_text(kind, getattr(filters, kind)) for kind in KINDS if getattr(filters, kind) is not None)


def with_unknown(text: str, unknown: int) -> str:
    """The status line, with how many games no filter could judge."""
    if not unknown:
        return text
    return f"{text} · " + tr("filter.unknown_one" if unknown == 1 else "filter.unknown", count=f"{unknown:,}".replace(",", " "))
