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

"""The keys of the program, for the short line above the list and the key overview (F1 or ?).

The window and the terminal version show the same keys; only a few differ (the font size exists
only in the window, o only in the terminal version).
"""
from __future__ import annotations

from translations import tr

LIST = "list"
OVERVIEW = "overview"
GAME = "game"  # the game view (Enter) and the gamelist report (g)
GOLDEN = "golden"  # the golden copy's page, one row per folder
DEVICES = "devices"  # the devices, one row each
GAMES = "games"  # the games of one of its folders
GAMES_PROFILE = "games_profile"  # the games of a device

ALL_KEYS = "F1 / ?"


def short_keys(context: str) -> list[tuple[str, str]]:
    """The few keys of the short line: (key, what it does); the help is always the last one."""
    help_key = (ALL_KEYS, tr("keys.short.all"))
    if context == GAME:  # the page names its own keys
        return [help_key]
    if context in (GOLDEN, DEVICES):  # "Enter files · o open the folder": the key, then what it does
        hint = tr("golden.overview.hint" if context == GOLDEN else "profile.hint")
        return [*(tuple(part.split(" ", 1)) for part in hint.split(" · ")), help_key]
    if context in (GAMES, GAMES_PROFILE):
        hint = tr("golden.games.hint" if context == GAMES else "golden.games.hint_profile")
        return [*(tuple(part.split(" ", 1)) for part in hint.split(" · ")), help_key]
    if context == OVERVIEW:
        keys = [("Enter", "keys.short.open"), ("r", "keys.short.scan"), ("a", "keys.short.scan_all"),
                ("F12", "keys.short.cleanup_all")]
    else:
        keys = [("t", "keys.short.swap"), ("x", "keys.short.delete"), ("k", "keys.short.keep"), ("Enter", "keys.short.game_info"),
                ("F12", "keys.run_cleanup")]
    return [*((key, tr(text)) for key, text in keys), help_key]


def key_sections(context: str, window: bool, collection: bool, ascii: bool = False) -> list[tuple[str, list]]:
    """The key overview: [(section title, [(key, what it does), ...]), ...].

    window: the window (font size with the mouse wheel) or the terminal version (o for the overview);
    collection: a platform of a collection is open, so q and Esc go back to the overview first.
    """
    up_down = "Up Down" if ascii else "↑ ↓"
    esc = tr("keys.esc")
    zoom = [(tr("keys.zoom_key"), "keys.font_size")] if window else []
    if context == GAME:
        # The window shows the media; the terminal version has keys for what are buttons there.
        left_right = "Left Right" if ascii else "← →"
        medium = [(left_right, "keys.choose_medium"), ("Enter", "keys.open_medium")] if window else []
        search = [] if window else [("s", "scrape.search.button"), ("Enter", "keys.close_game_view")]
        sections = [
            ("keys.section.game", [("e", "keys.edit_game_here"), ("F2", "keys.rename_file"),
                                   ("x", "keys.exclude_game"), ("k", "keys.allow_game"),
                                   ("#", "keys.number"), ("t", "keys.other_version"), *medium, (tr("keys.page_keys"), "keys.other_game"),
                                   ("o", "keys.game_folder"), ("p", "keys.show_in_list"), *search,
                                   ("g", "keys.to_golden"), (f"q  {esc}", "keys.back_to_list"),
                                   *zoom, ("F1  ?", "keys.this_overview")]),
        ]
        return [(tr(title), [(key, tr(text)) for key, text in rows]) for title, rows in sections]
    if context == DEVICES:
        sections = [
            ("keys.section.devices", [(up_down, "keys.select_device"), ("p", "keys.next_device"),
                                      ("Enter", "devices.games"), ("+", "keys.new_device"), ("e", "keys.edit_device"),
                                      (tr("way.key_delete"), "profile.delete"), ("b", "keys.update_device")]),
            ("keys.section.view", [("/", "way.search_devices"), *([] if window else [("r", "devices.check")]),
                                   ("o", "way.open_folder"), ("g", "keys.to_golden"), (f"q  {esc}", "keys.device_back"),
                                   *zoom, ("F1  ?", "keys.this_overview")]),
        ]
        return [(tr(title), [(key, tr(text)) for key, text in rows]) for title, rows in sections]
    if context in (GAMES, GAMES_PROFILE):
        device = context == GAMES_PROFILE
        pictures = [("z", "keys.pictures_list"), ("+  -", "keys.picture_size"),
                    (tr("golden.select_all_key"), "keys.all_games")] if window else []
        sections = [
            ("keys.section.decide", [("x", "keys.leave_games" if device else "keys.lock_games"),
                                     ("k", "keys.take_games" if device else "keys.free_games"),
                                     *([("r", "devices.as_rules")] if device and not window else []),
                                     ("t", "keys.other_version"),
                                     (f"Shift+{up_down}", "keys.select_games"),
                                     *(pictures[2:]), ("F12", "keys.cleanup_all"), ("b", "keys.update_device" if device else "keys.export")]),
            ("keys.section.game", [("Enter", "keys.view_game"), ("e", "keys.edit_game_here"), ("F2", "keys.rename_file"),
                                   ("#", "keys.number")]),
            ("keys.section.view", [("/", "keys.search_games"), ("L", "keys.filters"), *pictures[:2], *zoom,
                                   ("o", "keys.game_folder"), (f"g  q  {esc}", "keys.back_to_devices" if device else "keys.back_to_folders"),
                                   ("F1  ?", "keys.this_overview")]),
        ]
        return [(tr(title), [(key, tr(text)) for key, text in rows]) for title, rows in sections]
    if context == OVERVIEW:
        sections = [
            ("keys.section.platforms", [(up_down, "keys.select_platform"), ("Enter", "keys.open_platform"),
                                        ("r  F5", "keys.scan"), ("a", "keys.scan_all"),
                                        ("F12", "keys.cleanup_all"), ("j", "keys.merge"),
                                        ("F2", "keys.rename"), ("t", "keys.system"), ("v", "keys.normalize"),
                                        ("b", "keys.export"), ("g", "keys.golden_view"),
                                        ("/", "keys.filter_platforms"), ("L", "keys.filters")]),
            ("keys.section.switches", [("d", "keys.deep_scan"), ("h", "keys.hide_empty"), ("n", "keys.no_games")]),
            ("keys.section.program", [("s", "keys.general_settings"), ("f", "keys.other_roms_folder"), *zoom,
                                      ("c", "keys.credits"),
                                      (f"q  {esc}", "keys.close"), ("F1  ?", "keys.this_overview")]),
        ]
    else:
        back = [("o", "keys.to_overview")] if collection and not window else []
        sections = [
            ("keys.section.decide", [("x", "keys.delete_file"), ("k", "keys.keep_file"), ("t", "keys.swap"),
                                     ("F12", "keys.run_cleanup")]),
            ("keys.section.navigate", [(up_down, "keys.select_row"), (f"Shift+{up_down}", "keys.select_several"),
                                       ("Tab", "keys.next_game"), ("Shift+Tab", "keys.previous_game"),
                                       ("/", "keys.filter")]),
            ("keys.section.view", [("1", "window.scope.marked"), ("2", "window.scope.removed"),
                                   ("3", "window.scope.all"),
                                   ("L", "keys.filters"), ("z", "keys.compact"), *zoom]),
            *([("keys.section.game", [("Enter", "keys.game_view_window" if window else "keys.game_view"),
                                      ("e", "keys.edit_game"), ("n", "keys.no_game"), ("g", "keys.to_golden")])]
              if collection else []),
            ("keys.section.program", [("r  F5", "keys.analyze_again"), ("s", "keys.settings"),
                                      *back, (f"q  {esc}", "keys.back_or_close" if collection else "keys.close"),
                                      ("c", "keys.credits"), ("F1  ?", "keys.this_overview")]),
        ]
    return [(tr(title), [(key, tr(text)) for key, text in rows]) for title, rows in sections]


def key_notes(context: str) -> list[str]:
    """Explanations below the keys, one point each: in the overview what its states and switches mean."""
    if context == OVERVIEW:
        return [tr("keys.note.open"), tr("keys.note.state", changed=tr("overview.state.changed")),
                tr("keys.note.scan"), tr("keys.note.scan_all"), tr("keys.note.scan_outdated"),
                tr("keys.note.filter_platforms"),
                tr("keys.note.no_games", no_games=tr("overview.state.no_games"), omitted=tr("overview.state.omitted"))]
    return []


def keys_title(context: str) -> str:
    where = {OVERVIEW: "keys.where.overview", GAME: "keys.where.game", GAMES: "keys.where.games",
             GAMES_PROFILE: "keys.where.device", DEVICES: "keys.where.devices"}.get(context, "keys.where.list")
    return tr("keys.title", where=tr(where))
