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

"""The way through the program, shown on top of every page: Collection, Golden Copy, Devices (projekte.md, P6).

Each station names its most important number and what is open there. The window and the terminal version share
the texts.
"""
from __future__ import annotations

from pathlib import Path

from translations import tr

COLLECTION = "collection"
GOLDEN = "golden"
DEVICES = "devices"
STATIONS = (COLLECTION, GOLDEN, DEVICES)
_TITLES = {COLLECTION: "overview.title", GOLDEN: "golden.overview.title", DEVICES: "way.devices"}


def title(station: str) -> str:
    return tr(_TITLES[station])


def way_facts(root: Path) -> tuple[int, int, bool]:
    """(collections: the own one and the included ones, profiles, whether F12 has yet to fill from a collection
    included only for its information and media: Merkliste 307), from the database."""
    from workbench_db import Collection, listed_sources
    from workbench_profiles import load_profiles

    with Collection(root) as collection:
        sources, _listed = listed_sources(collection)
        unfilled = any(collection.donor_stamp(name) is None and folder.is_dir()  # away: F12 passes it over
                       for name, folder in collection.donors())
    return 1 + len(sources), len(load_profiles(root)), unfilled


def waiting(facts) -> bool:
    """Whether a collection included for its information and media waits for its first F12 (Merkliste 307)."""
    return bool(facts and len(facts) > 2 and facts[2])


def count(value: int) -> str:
    return f"{value:,}".replace(",", "\u202f")


def counted(key: str, number: int) -> str:
    """A text with its number, in the singular for one."""
    return tr(key + "_one" if number == 1 else key, count=count(number))


def _platforms(rows) -> list:
    """The rows that stand for a platform of their own: with games, and not going into another one."""
    return [row for row in rows if row.holds_games and not row.merged_into and not row.parent
            and row.state not in ("no_games", "omitted")]


def to_scan(rows) -> int:
    """How many platforms changed since their scan or were never scanned."""
    return sum(row.state in ("not_scanned", "changed") for row in _platforms(rows))


def to_update(rows) -> int:
    """How many platforms have no golden copy yet or one that is not up to date."""
    return sum(row.golden in ("missing", "outdated", "scraped") for row in _platforms(rows))


def next_step(rows, facts: tuple | None = None) -> tuple[str, int]:
    """What the colored button of the overview offers (Merkliste 215): COLLECTION: scan so many platforms; GOLDEN:
    sync; DEVICES: all is up to date, on to the export. Without a single scanned game it stays with syncing, as it
    does while a collection included for its information and media waits for F12 (facts: way_facts)."""
    rows = list(rows)
    if number := to_scan(rows):
        return COLLECTION, number
    if number := to_update(rows):
        return GOLDEN, number
    return (DEVICES if any(row.golden for row in _platforms(rows)) and not waiting(facts) else GOLDEN), 0


def details(rows, facts: tuple | None, stale: int = 0) -> dict[str, str]:
    """What stands below each station's name; empty while nothing is known (a platform opened directly). stale: so many
    devices an export would change, as far as the page Devices found out."""
    result = dict.fromkeys(STATIONS, "")
    if rows is None:
        return result
    platforms = _platforms(rows)
    sources, profiles = (facts or (1, 0))[:2]
    games = sum(row.games or 0 for row in platforms)
    result[COLLECTION] = f'{counted("way.sources", sources)} · {counted("way.games", games)}'
    states = [row.golden for row in platforms if row.golden]
    if not states or all(state == "missing" for state in states):
        result[GOLDEN] = tr("way.golden_none")
    elif to_update(rows):
        result[GOLDEN] = tr("way.golden_outdated", count=count(to_update(rows)))
    elif waiting(facts):  # how many platforms get something only F12 finds out
        result[GOLDEN] = tr("overview.golden.outdated")
    else:
        result[GOLDEN] = tr("way.golden_current")
    result[DEVICES] = counted("way.profiles", profiles) if profiles else tr("way.profiles_none")
    if profiles and stale:
        result[DEVICES] = tr("way.devices_stale", devices=result[DEVICES], count=count(stale))
    return result
